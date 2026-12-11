#!/usr/bin/python3
"""Reveal the receiving browser for external web links in this HyperFusion session."""
from base64 import urlsafe_b64decode, urlsafe_b64encode
from fcntl import flock, LOCK_EX, LOCK_NB
import os
from pathlib import Path
import select
import socket
import sys
from threading import Thread
import time

from gi.repository import Gio, GLib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from launcher.floating import Hypr, activate, runtime
from compat.hypr_compat import running_uses_lua
from monitor_preferences import select as select_monitor


def web_scheme(value):
    scheme, separator, rest = value.partition('://')
    if separator and rest and scheme.lower() in ('http', 'https'):
        return scheme.lower()
    return None


def window_classes(app):
    # .desktop IDs cover Wayland/Flatpak; StartupWMClass also covers XWayland.
    desktop_id = (app.get_id() or '').removesuffix('.desktop')
    names = [desktop_id, app.get_startup_wm_class(), app.get_string('X-Flatpak')]
    if '.' in desktop_id:
        names.append(desktop_id.rsplit('.', 1)[-1])
    executable = Path(app.get_executable() or '').name
    if executable not in ('env', 'sh', 'bash', 'python', 'python3', 'flatpak', 'snap', 'gio', 'xdg-open'):
        names.append(executable)
    return {name.casefold() for name in names if name}


def preferred_window(clients, classes, primary):
    def priority(window):
        recent = window.get('focusHistoryID', -1)
        minimized = window.get('workspace', {}).get('name', '').startswith('special:xetal-minimized-')
        return (window.get('monitor') != primary, minimized,
                recent if recent >= 0 else float('inf'), window['address'])

    return min(browser_windows(clients, classes), key=priority, default=None)


def browser_windows(clients, classes):
    return [w for w in clients if w.get('mapped') and w.get('address')
            and any((w.get(key) or '').casefold() in classes for key in ('class', 'initialClass'))]


def reveal(hypr, app, primary_name=None):
    monitors = hypr.query('monitors')
    primary = select_monitor(monitors, 'primary', primary=primary_name)
    if not primary:
        return
    chosen = preferred_window(hypr.query('clients'), window_classes(app), primary['id'])
    if chosen:
        activate(hypr, chosen['address'])
        return chosen['address']
    elif not primary.get('focused'):
        hypr.dispatch('focusmonitor', primary['name'])


def session_hypr():
    desktop = os.environ.get('XDG_CURRENT_DESKTOP', '').lower().split(':')
    if (not os.environ.get('HYPRLAND_INSTANCE_SIGNATURE')
            or (desktop != [''] and 'hyprland' not in desktop)):
        return None
    path = runtime()
    if not (path/'.socket.sock').is_socket():
        return None
    hypr = Hypr(path)
    if 'XETAL_HYPRLAND_LUA' not in os.environ:
        # Portal launches need not inherit the private exec-command adapter.
        hypr.lua = running_uses_lua(hypr.query('version'))
    return hypr


# Keep the actual browser's desktop ID (and therefore Default Apps, icons and
# desktop actions). Only HyperFusion puts this applications directory on XDG_DATA_DIRS.
APPLICATIONS = ROOT/'desktop/data/applications'
SOURCE = 'X-HyperFusion-WebLink-Source'
GROUP = 'Desktop Entry'


def desktop_file(path):
    entry = GLib.KeyFile()
    entry.load_from_file(str(path), GLib.KeyFileFlags.KEEP_TRANSLATIONS | GLib.KeyFileFlags.KEEP_COMMENTS)
    return entry


def source_of(entry):
    return entry.get_string(GROUP, SOURCE) if SOURCE in entry.get_keys(GROUP)[0] else None


def refresh_entries(directory=APPLICATIONS):
    desired = {}
    for scheme in ('https', 'http'):
        app = Gio.AppInfo.get_default_for_uri_scheme(scheme)
        if app and app.get_id() and Path(app.get_id()).name == app.get_id():
            desired[app.get_id()] = Path(app.get_filename())
    owned = {}
    for path in directory.glob('*.desktop'):
        try:
            original = source_of(desktop_file(path))
            if original and not path.is_symlink():
                owned[path] = Path(original)
        except (OSError, GLib.Error):
            continue
    keep = set()
    for ident, current in desired.items():
        destination = directory/ident
        if current == destination:
            current = owned.get(destination)
        if (not current or not current.is_file() or destination.is_symlink()
                or (destination.exists() and destination not in owned)):
            continue
        try:
            entry = desktop_file(current)
        except GLib.Error:
            continue
        if source_of(entry) or 'Exec' not in entry.get_keys(GROUP)[0]:
            continue
        # The original entry supplies its field codes, profile flags, Flatpak
        # arguments and D-Bus activation. Keep desktop actions on their own Exec.
        entry.set_string(GROUP, SOURCE, str(current))
        entry.set_boolean(GROUP, 'DBusActivatable', False)
        token = urlsafe_b64encode(os.fsencode(current)).decode('ascii')
        executable = str(Path(__file__).resolve())
        entry.set_string(GROUP, 'Exec', f'{executable} --desktop {token} %U')
        content = entry.to_data()[0].encode()
        if not destination.exists() or destination.read_bytes() != content:
            GLib.file_set_contents(str(destination), content)
        keep.add(destination)
    for path in owned.keys() - keep:
        path.unlink(missing_ok=True)


class Delivery:
    """Track only one explicit link handoff. Browsers can route around a private/profile window."""
    def __init__(self, hypr, app, preferred):
        self.hypr, self.preferred = hypr, preferred
        self.classes = window_classes(app)
        self.origin = hypr.query('activewindow').get('address')
        self.workspace = hypr.query('activeworkspace').get('id')
        self.before = {w['address']: w['title'] for w in browser_windows(hypr.query('clients'), self.classes)}
        self.events = socket.socket(socket.AF_UNIX)
        try:
            self.events.connect(str(hypr.root/'.socket2.sock'))
        except OSError:
            self.events.close()
            raise

    def finish(self):
        pending = b''
        changed = set()
        deadline = time.monotonic() + (1.8 if self.preferred else 6)
        settle = deadline
        while (remaining := min(settle, deadline)-time.monotonic()) > 0:
            if not select.select([self.events], [], [], remaining)[0]:
                break
            data = self.events.recv(65536)
            if not data:
                return
            lines = (pending+data).split(b'\n')
            pending = lines.pop()
            candidates = set()
            for line in lines:
                kind, _, detail = line.partition(b'>>')
                if kind in (b'openwindow', b'windowtitlev2', b'urgent'):
                    candidates.add('0x'+detail.partition(b',')[0].decode('ascii', errors='ignore'))
            if not candidates:
                continue
            for client in browser_windows(self.hypr.query('clients'), self.classes):
                addr = client['address']
                if addr in candidates and client['title'] != self.before.get(addr):
                    changed.add(addr)
            if self.preferred in changed:
                break
            if changed:
                # Give the intended tab time to report its own title if a second
                # browser window happened to update during the same handoff.
                settle = min(settle, time.monotonic()+.15)
        if not changed:
            return
        if self.preferred in changed:
            target = self.preferred
        elif len(changed) == 1:
            target = changed.pop()
        else:
            return
        active = self.hypr.query('activewindow').get('address')
        if active == self.origin and active != target and (
                active or self.hypr.query('activeworkspace').get('id') == self.workspace):
            if any(w['address'] == target for w in browser_windows(self.hypr.query('clients'), self.classes)):
                activate(self.hypr, target)

    def follow(self):
        try:
            self.finish()
        except (OSError, ValueError, KeyError):
            pass
        finally:
            self.events.close()


def prepare(app, track=False):
    try:
        hypr = session_hypr()
        if hypr:
            preferred = reveal(hypr, app)
            if track:
                return Delivery(hypr, app, preferred)
    except (OSError, ValueError, KeyError, GLib.Error):
        # A compositor reload or a disappearing window must still deliver the URL.
        pass


def open_desktop(app, arguments):
    original = app.get_string(SOURCE)
    if original:
        app = Gio.DesktopAppInfo.new_from_filename(original)
        if not app or app.get_string(SOURCE):
            raise ValueError('The selected browser is no longer installed.')
    delivery = prepare(app, track=True) if any(web_scheme(value) for value in arguments) else None
    uris = [value if GLib.uri_parse_scheme(value) else Gio.File.new_for_path(value).get_uri() for value in arguments]
    GLib.set_prgname('hyperfusion-web-link')
    launched = False
    try:
        launched = app.launch_uris(uris, None)
        return launched
    finally:
        if delivery:
            if launched:
                delivery.follow()
            else:
                delivery.events.close()


def same_session(pid):
    # A user bus may be shared with another graphical login. Prefer the
    # supplied origin PID; the short-lived browser forwarder may already be gone.
    try:
        environment = dict(item.split(b'=', 1) for item in Path(f'/proc/{pid}/environ').read_bytes().split(b'\0') if b'=' in item)
    except OSError:
        return None
    for key in (b'HYPRLAND_INSTANCE_SIGNATURE', b'WAYLAND_DISPLAY', b'DISPLAY'):
        if key in environment:
            return os.environb.get(key) == environment[key]
    return None


def session():
    path = runtime()
    lock = (path/'browser-links.lock').open('a')
    try:
        flock(lock, LOCK_EX | LOCK_NB)
    except BlockingIOError:
        return
    loop = GLib.MainLoop()
    # Also exits on logout when started in an already running session.
    events = socket.socket(socket.AF_UNIX)
    events.connect(str(path/'.socket2.sock'))
    def drain(_fd, condition):
        if condition & (GLib.IO_HUP | GLib.IO_ERR) or not events.recv(65536):
            loop.quit()
            return False
        return True
    GLib.io_add_watch(events.fileno(), GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, drain)
    def refresh(*_):
        try:
            refresh_entries()
        except (OSError, GLib.Error) as error:
            print(f'Browser desktop entry refresh failed: {error}', file=sys.stderr)
    monitor = Gio.AppInfoMonitor.get()
    monitor.connect('changed', refresh)
    refresh()

    # GIO and portal launches may resolve an account-local/Flatpak entry ahead
    # of the profile copy. React to the specific web launch, never title changes
    # or generic urgency. A launch notification must never open the URL twice.
    def launched(_bus, _sender, _path, _iface, _signal, parameters, _data):
        filename, display, pid, uris, details = parameters.unpack()
        schemes = {scheme for uri in uris if (scheme := web_scheme(uri))}
        if not schemes or bytes(details.get('origin-prgname', ())).rstrip(b'\0') == b'hyperfusion-web-link':
            return
        if display and display not in (os.environ.get('WAYLAND_DISPLAY'), os.environ.get('DISPLAY')):
            return
        matches = same_session(details.get('origin-pid', pid))
        if matches is False or (matches is None and not display and same_session(pid) is not True):
            return
        filename = os.fsdecode(bytes(filename).rstrip(b'\0'))
        for scheme in schemes:
            app = Gio.AppInfo.get_default_for_uri_scheme(scheme)
            if app and filename == app.get_filename() and not app.get_string(SOURCE):
                delivery = prepare(app, track=True)
                if delivery:
                    Thread(target=delivery.follow, daemon=True).start()
                break
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    bus.signal_subscribe(None, 'org.gtk.gio.DesktopAppInfo', 'Launched', '/org/gtk/gio/DesktopAppInfo',
                         None, Gio.DBusSignalFlags.NONE, launched, None)
    loop.run()
    events.close()
    lock.close()


if __name__ == '__main__':
    try:
        if sys.argv[1:] == ['--session']:
            session()
        elif len(sys.argv) == 3 and sys.argv[1] == '--xdg-open':
            value = sys.argv[2]
            scheme = web_scheme(value)
            app = Gio.AppInfo.get_default_for_uri_scheme(scheme) if scheme else None
            if not app:
                os.execv('/usr/bin/xdg-open', ['xdg-open', value])
            if not open_desktop(app, [value]):
                raise ValueError('Could not open the selected browser.')
        elif len(sys.argv) >= 3 and sys.argv[1] == '--desktop':
            app = Gio.DesktopAppInfo.new_from_filename(os.fsdecode(urlsafe_b64decode(sys.argv[2])))
            if not app or not open_desktop(app, sys.argv[3:]):
                raise ValueError('Could not open the selected browser.')
        else:
            raise ValueError('Expected a browser desktop entry.')
    except (OSError, ValueError, GLib.Error) as error:
        print(f'Browser links: {error}', file=sys.stderr)
        sys.exit(1)
