#!/usr/bin/env python3
"""Remember ordinary window modes/sizes, without moving existing windows at startup."""
import fcntl
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import select
import signal
import socket
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from effects.session import initialize
from window_rules.window_types import geometry_managed, window_metadata
from settings_profiles.windows import Restore as SettingsWindowRestore
sys.path.insert(0, str(ROOT/'launcher'))
from floating import (Hypr, position_for_monitor, relative_position, valid_monitor_positions,
                      valid_size, valid_position, window_key, workarea)


def identity(client, metadata):
    app = client.get('initialClass') or client.get('class')
    if not app:
        try: app = os.readlink(f"/proc/{int(client.get('pid', 0))}/exe")
        except (OSError, ValueError, TypeError): return None
    # A transfer and its popup can outlive the browser that started it. Keep
    # the same independent geometry key after that transient parent closes.
    if is_transfer_queue(client):
        return hashlib.sha256((app.casefold() + ':transfer-queue').encode()).hexdigest()[:32]
    role = metadata.get('role', 'main')
    value = app.casefold() + (':picker' if is_picker(client) else ':' + ('dialog:' if metadata.get('dialog') else 'window:') + str(role))
    return hashlib.sha256(value.encode()).hexdigest()[:32]


def is_picker(client):
    return client.get('class', '').startswith('xetal-file-picker')


def is_transfer_queue(client):
    return (client.get('class') in ('xetal-files', 'xetal-files-external')
            and (client.get('initialTitle') or client.get('title')) == 'Transfer queue — Fusion Files')


def eligible(client, meta):
    return (geometry_managed(client, meta) and client.get('mapped') and not client.get('hidden') and valid_size(client.get('size'))
            and not client.get('workspace', {}).get('name', '').startswith('special:xetal-minimized'))


def explicit_mode(client, meta):
    """Launch/workspace choices own mode; they do not opt out of geometry memory."""
    return (meta.get('workspace_layout', 'off') != 'off' or window_key(client)
            or any(tag.removesuffix('*') == 'fusion-managed-rule' for tag in client.get('tags', []))
            or is_picker(client) or is_transfer_queue(client)
            or (client.get('class') in ('xetal-files', 'xetal-files-external') and not meta.get('dialog')))


def normal_size(saved):
    if not saved: return None
    if 'floating_size' in saved: return saved['floating_size']
    # Old records can contain a maximized/tiled rectangle but no normal size.
    if saved['floating'] and not saved['fullscreen'] and not saved['client_fullscreen']:
        return saved['size']
    return None


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.data = {}
        self.positions = {}
        if self.path.exists():
            document = json.loads(self.path.read_text())
            if document.get('version') != 1 or not isinstance(document.get('windows'), dict):
                raise ValueError('Invalid window memory file; existing state was left untouched.')
            for key, value in document['windows'].items():
                if not re.fullmatch('[a-f0-9]{32}', key) or not isinstance(value, dict):
                    raise ValueError('Invalid window memory entry')
                if not all(valid_size(value[name]) for name in ('size', 'area')):
                    raise ValueError('Invalid saved window size')
                for name in ('floating_size', 'tiled_size'):
                    if name in value and not valid_size(value[name]): raise ValueError('Invalid saved window size')
                if 'floating_position' in value and not valid_position(value['floating_position']):
                    raise ValueError('Invalid saved floating position')
                if 'mode_saved' in value and type(value['mode_saved']) is not bool:
                    raise ValueError('Invalid saved window mode')
                if (type(value.get('floating')) is not bool or value.get('fullscreen') not in (0, 1, 2)
                        or value.get('client_fullscreen') not in (0, 1, 2)):
                    raise ValueError('Invalid saved window mode')
            self.data = document['windows']
            self.positions = document.get('positions_by_monitor', {})
            if not isinstance(self.positions, dict) or any(not re.fullmatch('[a-f0-9]{32}', key)
                    or not valid_monitor_positions(places) for key, places in self.positions.items()):
                raise ValueError('Invalid saved per-monitor positions')
        self.dirty = False

    def put(self, key, value):
        if self.data.get(key) != value:
            self.data[key] = value
            self.dirty = True

    def put_position(self, key, name, offset):
        positions = self.positions.setdefault(key, {})
        if positions.get(name) != offset:
            positions[name] = offset
            self.dirty = True

    def save(self):
        if not self.dirty: return
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd, temporary = tempfile.mkstemp(prefix='.windows-', dir=self.path.parent)
        try:
            with os.fdopen(fd, 'w') as stream:
                json.dump({'version': 1, 'windows': self.data, 'positions_by_monitor': self.positions}, stream, indent=2)
                stream.write('\n'); stream.flush(); os.fsync(stream.fileno())
            os.replace(temporary, self.path)
            self.dirty = False
        finally:
            Path(temporary).unlink(missing_ok=True)


class Tracker:
    def __init__(self, hypr, store):
        self.hypr, self.store = hypr, store
        self.known, self.samples, self.pending = set(), {}, {}
        self.keys, self.owners = {}, set()
        self.last_positions = {}
        self.initialized = False

    def restore(self, client, meta, saved, monitor, phase=0):
        if not geometry_managed(client, meta): return False
        # New adapters apply memory within mapWindow(), before the first frame.
        # Retain this compatibility path only for an older, already-loaded ABI.
        if meta.get('initial_memory') is True: return False
        if meta.get('workspace_layout', 'off') == 'tile': return False
        address = client['address']
        if not saved: return False
        restore_mode = not explicit_mode(client, meta) and saved.get('mode_saved', True)
        floating = saved['floating'] if restore_mode else client.get('floating', False)
        fullscreen = saved['fullscreen'] if restore_mode else client.get('fullscreen', 0)
        client_fs = saved['client_fullscreen'] if restore_mode else client.get('fullscreenClient', 0)
        # In a forced layout / explicit launch, never change mode or unmaximize
        # a window. Restore only an actually normal floating target.
        if not restore_mode and (not floating or fullscreen or client_fs or not normal_size(saved)):
            return False
        if phase == 0:
            current_fs = client.get('fullscreen', 0), client.get('fullscreenClient', 0)
            if restore_mode and current_fs != (0, 0):
                self.hypr.command(f'xetal-window-state {address} 0 0')
            if restore_mode and bool(client.get('floating')) != floating:
                self.hypr.dispatch('setfloating' if floating else 'settiled', 'address:'+address)
            # The layout target changes on the next compositor frame. Resizing
            # in the same turn can otherwise resize the old tiled target.
            return True
        # A tiled window's pixel size describes one position in a shared
        # layout, not a reusable app preference. Restoring it changes sibling
        # splits: reopening two full-area windows can crush one into a strip.
        # Also require the live target to be floating before resizing it.
        if (phase == 1 and floating and client.get('floating') and monitor
                and not client.get('fullscreen') and not client.get('fullscreenClient') and normal_size(saved)):
            x, y, width, height = workarea(monitor)
            size = client['size'] if meta.get('fixed') else normal_size(saved)
            w, h = max(1, min(size[0], width-16)), max(1, min(size[1], height-16))
            if not meta.get('fixed'):
                self.hypr.dispatch('resizewindowpixel', f'exact {w} {h},address:{address}')
            else: w, h = size
            positions = saved.get('positions_by_monitor', {})
            offset = position_for_monitor(positions, monitor, saved.get('floating_position'))
            left, top = client.get('at', [x, y])
            if offset is not None:
                left, top = x + offset[0], y + offset[1]
            elif positions:
                left, top = x + (width - w) // 2, y + (height - h) // 2
            left, top = max(x, min(left, x+width-w)), max(y, min(top, y+height-h))
            self.hypr.dispatch('movewindowpixel', f'exact {left} {top},address:{address}')
        if phase == 2 and restore_mode and (fullscreen or client_fs):
            self.hypr.command(f'xetal-window-state {address} {fullscreen} {client_fs}')
        return True

    def update(self, now):
        clients = self.hypr.query('clients')
        metadata = window_metadata(self.hypr)
        monitors = {m['id']: m for m in self.hypr.query('monitors')}
        if getattr(self, 'settings_restore', None): self.settings_restore.update(clients, metadata, monitors)
        current = {(c['address'], c.get('pid'), c.get('stableId')) for c in clients if c.get('mapped')}
        for client in clients:
            token = client['address'], client.get('pid'), client.get('stableId')
            meta = metadata.get(client['address'], {})
            if not geometry_managed(client, meta):
                # Drop a role that changed or cannot be verified; never flush
                # its sample on close/shutdown or finish a pending restore.
                self.samples.pop(token, None); self.pending.pop(token, None)
                self.last_positions.pop(token, None)
                self.keys.pop(token, None); self.owners.discard(token)
                continue
            if not eligible(client, meta): continue
            if meta.get('workspace_layout', 'off') == 'tile':
                # Ignore temporary floating targets used to drag/reorder tiles.
                previous, _ = self.samples.pop(token, (None, 0))
                if previous: self.store.put(self.keys[token], previous)
                self.pending.pop(token, None); self.owners.discard(token)
                last = self.last_positions.pop(token, None)
                if last: self.store.put_position(self.keys[token], last[0], last[1])
                continue
            key = identity(client, meta)
            if key is None: continue
            if token in self.keys and self.keys[token] != key:
                self.samples.pop(token, None); self.pending.pop(token, None)
                self.last_positions.pop(token, None)
                self.owners.discard(token)
            self.keys[token] = key
            monitor = monitors.get(client.get('monitor'))
            if monitor is None: continue
            if self.initialized and token not in self.known and meta.get('initial_memory') is not True:
                self.pending[token] = {'at': now + .2, 'phase': 0}
            if token in self.pending:
                pending = self.pending[token]
                if now < pending['at']: continue
                if pending['phase'] == 0:
                    saved = self.store.data.get(key)
                    pending['saved'] = dict(saved, positions_by_monitor=self.store.positions.get(key, {})) if saved else None
                try:
                    restoring = self.restore(client, meta, pending['saved'], monitor, pending['phase'])
                except ValueError:
                    # A short-lived dialog can close between enumeration and an
                    # addressed dispatch. Do not stop memory for every other app.
                    self.pending.pop(token, None)
                    self.samples.pop(token, None)
                    continue
                if restoring and pending['phase'] < 2:
                    pending['phase'] += 1
                    pending['at'] = now + .2
                    continue
                self.pending.pop(token)
                self.samples[token] = (None, now + .65)
                continue
            previous, changed = self.samples.get(token, (None, now))
            if previous is None and changed > now: continue
            value = dict(self.store.data.get(key) or previous or {})
            # Keep a resize sampled immediately before maximize/tile, even if
            # it had not reached the disk-write debounce yet.
            if previous:
                for name in ('floating_size', 'floating_position'):
                    if name in previous: value[name] = previous[name]
            fullscreen = min(2, client.get('fullscreen', 0))
            client_fs = min(2, client.get('fullscreenClient', 0))
            floating = bool(client.get('floating'))
            _, _, width, height = workarea(monitor)
            if 'floating' not in value or meta.get('workspace_layout', 'off') == 'off':
                value.update(floating=floating, fullscreen=fullscreen, client_fullscreen=client_fs,
                             size=list(client['size']), area=[width,height],
                             mode_saved=meta.get('workspace_layout', 'off') == 'off')
            position = None
            output = monitor.get('name')
            if not fullscreen and not client_fs:
                value['floating_size' if floating else 'tiled_size'] = list(client['size'])
                if floating:
                    position = relative_position(client, monitor)
                    if position is not None:
                        value['floating_position'] = position
                        if output:
                            last = self.last_positions.get(token)
                            if last and last[0] != output:
                                self.store.put_position(key, last[0], last[1])
                            self.last_positions[token] = output, position, client.get('focusHistoryID', 999)
            if value != previous:
                self.samples[token] = value, now
            # The most recently focused sibling is the app's next-window default.
            siblings = [c for c in clients if eligible(c, metadata.get(c['address'], {}))
                        and identity(c, metadata.get(c['address'], {})) == key]
            # A sibling on another output may own the shared size, but each output owns its position.
            if output and position is not None and value == previous and now-changed >= .45:
                local = (c for c in siblings if c.get('monitor') == client.get('monitor') and c.get('floating')
                         and not c.get('fullscreen') and not c.get('fullscreenClient'))
                if min(local, key=lambda c: c.get('focusHistoryID', 999))['address'] == client['address']:
                    self.store.put_position(key, output, position)
            if min(siblings, key=lambda c: c.get('focusHistoryID', 999))['address'] == client['address']:
                self.owners.add(token)
                if value == previous and now-changed >= .45:
                    self.store.put(key, value)
            else: self.owners.discard(token)
        closed = self.known-current
        # If an app exits several siblings in one batch, prefer the last focused
        # one deterministically. Separate closes still use the last close.
        for token in sorted(closed, key=lambda token: (token in self.owners, -self.last_positions.get(token, ('', (), 999))[2], str(token))):
            previous, _ = self.samples.get(token, (None, 0))
            # Closing a sibling is an explicit final choice, even if it was
            # unfocused. The last closed window supplies the next default.
            if previous: self.store.put(self.keys[token], previous)
            last = self.last_positions.pop(token, None)
            if last: self.store.put_position(self.keys[token], last[0], last[1])
            self.keys.pop(token, None)
            self.owners.discard(token)
            self.pending.pop(token, None)
            self.samples.pop(token, None)
        self.known = current
        self.initialized = True
        # A rapid close/reopen must see the last rectangle in the native reader,
        # not the previous disk snapshot from the two-second write timer.
        if closed: self.store.save()

    def flush(self):
        for token, (output, offset, rank) in sorted(self.last_positions.items(), key=lambda item: -item[1][2]):
            self.store.put_position(self.keys[token], output, offset)
        for token in self.owners:
            previous, _ = self.samples.get(token, (None, 0))
            if previous: self.store.put(self.keys[token], previous)
        self.store.save()
        if getattr(self, 'settings_restore', None): self.settings_restore.flush()


def ensure_plugin(hypr):
    if any(plugin.get('name') == 'Xetal Window Memory' for plugin in hypr.query('plugin list')): return
    manifest = json.loads((ROOT/'runtime/manifest.json').read_text())
    if hypr.query('version').get('commit') != manifest['commit']:
        raise RuntimeError('Window memory needs the supported Hyprland runtime.')
    path = runpy.run_path(str(ROOT/'runtime/window_memory/build.py'))['build']()
    response = hypr.command('plugin load '+str(path)).strip()
    if response != 'ok': raise RuntimeError(response)


def main():
    if not os.environ.get('HYPRLAND_INSTANCE_SIGNATURE') or not os.environ.get('XDG_RUNTIME_DIR'): return 1
    instance = Path(os.environ['XDG_RUNTIME_DIR'])/'hypr'/os.environ['HYPRLAND_INSTANCE_SIGNATURE']
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', type=Path, default=ROOT/'runtime/window_memory/state/windows.json')
    state = parser.parse_args().state
    with (instance/'window-memory.lock').open('a') as lock, socket.socket(socket.AF_UNIX) as events:
        try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError: return 0
        events.connect(str(instance/'.socket2.sock'))
        hypr = Hypr(instance)
        def startup_cancel(*_): raise SystemExit(0)
        for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP): signal.signal(number, startup_cancel)
        if not initialize('window_memory', lambda: ensure_plugin(hypr), instance, threading.Event()): return 1
        # The native adapter reads the same file, including private test profiles.
        # An older adapter can remain loaded until logout and uses the legacy path.
        hypr.command('xetal-memory-source '+str(state.resolve()))
        tracker = Tracker(hypr, Store(state))
        try: tracker.settings_restore = SettingsWindowRestore(ROOT, instance, hypr)
        except (OSError, ValueError, KeyError, TypeError) as error:
            print('Saved window settings could not be read: '+str(error), file=sys.stderr, flush=True)
        stopping = False
        def stop(*_):
            nonlocal stopping
            stopping = True
        for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP): signal.signal(number, stop)
        last_save = last_update = last_error = 0
        try:
            while not stopping:
                if select.select([events], [], [], .2)[0] and not events.recv(65536): break
                now = time.monotonic()
                if now-last_update < .15: continue
                try:
                    tracker.update(now)
                    flush_request = instance/'settings-memory-flush'
                    if flush_request.exists():
                        tracker.flush()
                        flush_request.unlink(missing_ok=True)
                except (OSError, ValueError, RuntimeError) as error:
                    # A busy compositor can miss an IPC deadline. Keep observing
                    # this session instead of silently losing all future saves.
                    if now-last_error > 10:
                        print('Window memory: retrying after '+str(error), file=sys.stderr, flush=True)
                        last_error = now
                    last_update = now
                    continue
                last_update = now
                if now-last_save > 2:
                    tracker.store.save(); last_save = now
                    if getattr(tracker, 'settings_restore', None): tracker.settings_restore.flush()
        finally:
            tracker.flush()
    return 0


if __name__ == '__main__':
    try: raise SystemExit(main())
    except (OSError, ValueError, RuntimeError) as error:
        print('Window memory: '+str(error), file=sys.stderr)
        raise SystemExit(1)
