#!/usr/bin/env python3
"""Session-owned MRU switcher. Ordered compositor events make fast taps reliable."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from language.fusion_language import tr as tr_ui
import argparse
import fcntl
import json
import os
import re
import shutil
import subprocess
import signal

from functools import lru_cache

from PyQt6.QtCore import Qt, QEvent, QTimer
from PyQt6.QtGui import QIcon
from PyQt6.QtNetwork import QLocalSocket
from PyQt6.QtWidgets import QApplication, QWidget, QVBoxLayout

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'control_center'))
from desktop_settings import command as run_command, ctl as compatibility_ctl
sys.path.insert(0,str(ROOT/'theme'))
import runtime as theme_runtime
sys.path.insert(0, str(ROOT))
from switcher import preferences, overlay, placement
import monitor_preferences
from switcher.scene import Scene, sample_clients, sample_pictures
from switcher.previews import PreviewQueue
from compat.hypr_compat import ipc

EXCLUDED = {'xetal-switcher', 'xetal-launcher', 'hypr-display-id', 'fusion-clipboard'}
LUA_BINDINGS = Path(shutil.which('hyprctl') or '') == ROOT/'compat/bin/hyprctl' or os.environ.get('XETAL_HYPRLAND_LUA') == '1'


def ctl(*args):
    # These calls run during a key gesture. Use the resident compatibility
    # translator and the native client without launching Python for every query.
    if args[0] == 'dispatch' and LUA_BINDINGS:
        args = ipc(' '.join(args)).split(' ', 1)
    elif args[0] == '--batch':
        return compatibility_ctl(*args)
    return run_command(['/usr/bin/hyprctl', *args], timeout=2)


def windows(clients, active=''):
    result = [c for c in clients if c.get('mapped') and c.get('class') not in EXCLUDED
              and re.fullmatch(r'0x[0-9a-fA-F]+', c.get('address', ''))]
    return sorted(result, key=lambda c: (c['address'] != active,
                  c.get('focusHistoryID', -1) if c.get('focusHistoryID', -1) >= 0 else 100000))


def focus(address, *, raise_window=True):
    try:
        # Resolve the live address again: titles, monitors and workspaces may have changed.
        client = next((c for c in json.loads(ctl('-j', 'clients')) if c['address'] == address and c.get('mapped')), None)
        if client is None: return False
        selector = 'address:'+address
        # Reveal the existing workspace/group first, without moving or resizing it.
        if ctl('dispatch', 'focuswindow', selector) != 'ok': return False
        if not raise_window: return True
        # On the pinned compositor, focus can permit drawing over a maximized
        # window without changing the input stack. Raise the addressed window
        # through our existing ordering adapter, just like taskbar activation.
        try:
            reply = ctl('dispatch', 'alterzorder', 'top,'+selector)
        except ValueError as error:
            reply = str(error).strip()
        # focuswindow queues minimized restores. Their native completion raises
        # and focuses the window after unhiding it; do not poll or schedule a
        # delayed raise that could override the user's next switch.
        return reply in ('ok', 'Restore the minimized window first')
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print('Switcher focus:', error, file=sys.stderr, flush=True)
        return False


def window_icon(client):
    return icon_for_class(client.get('class') or client.get('initialClass') or 'application-x-executable')


@lru_cache(maxsize=256)
def icon_for_class(name):
    for candidate in (name, name.lower(), name.replace(' ', '-').lower()):
        icon = QIcon.fromTheme(candidate)
        if not icon.isNull(): return icon
    try:
        from gi.repository import Gio
        for info in Gio.AppInfo.get_all():
            if name.lower() in ((info.get_id() or '').removesuffix('.desktop').lower(),
                                (info.get_startup_wm_class() or '').lower() if hasattr(info, 'get_startup_wm_class') else ''):
                icon = info.get_icon()
                if hasattr(icon, 'get_file'): return QIcon(icon.get_file().get_path())
                if hasattr(icon, 'get_names'):
                    for candidate in icon.get_names():
                        found = QIcon.fromTheme(candidate)
                        if not found.isNull(): return found
    except (ImportError, AttributeError): pass
    return QIcon.fromTheme('application-x-executable')


def scoped(clients, options, active, monitor):
    ordered = windows(clients, active.get('address', ''))
    scope = options['scope']
    if scope == 'monitor':
        return [c for c in ordered if c.get('monitor') == (monitor or {}).get('id')]
    if scope == 'workspace':
        workspace = active.get('workspace') or (monitor or {}).get('activeWorkspace', {})
        return [c for c in ordered if c.get('workspace', {}).get('id') == workspace.get('id')]
    if scope == 'application':
        return [c for c in ordered if c.get('class') == active.get('class')] if active else ordered
    return ordered


class Switcher(QWidget):
    def __init__(self, preview=False):
        super().__init__()
        self.preview = preview; self.original = ''; self.monitor = None; self.clients = []; self.index = 0
        self.options = preferences.current(); self.monitors = {}; self.generation = 0
        self.setWindowTitle(tr_ui('Switch applications'))
        overlay.configure(self)
        self.surface = overlay.layer_surface(self) if not preview else None
        theme_runtime.install(QApplication.instance(),
            'QWidget { color:#e6eef9; font:13px "Noto Sans"; background:transparent; }')
        root = QVBoxLayout(self); root.setContentsMargins(12, 12, 12, 12)
        self.scene = Scene(self); self.scene.activated.connect(self.choose); self.scene.stepped.connect(self.cycle)
        self.scene.dismissed.connect(self.cancel)
        root.addWidget(self.scene, 1)
        self.queue = PreviewQueue(self); self.queue.changed.connect(self.scene.preview_changed)
        self.scene.pictures = self.queue.cache
        self.capture_start = QTimer(self); self.capture_start.setSingleShot(True)
        self.capture_start.timeout.connect(self.start_previews)
        self.position_timer = QTimer(self); self.position_timer.setSingleShot(True)
        self.position_timer.timeout.connect(self.position)
        for obj in (self, self.scene): obj.installEventFilter(self)
        self.resize(1100, 640)

    def begin(self, direction=1):
        if self.isVisible(): self.cycle(direction); return
        self.options = preferences.current()
        clients = json.loads(ctl('-j', 'clients'))
        active = json.loads(ctl('-j', 'activewindow')); self.original = active.get('address', '')
        monitors = json.loads(ctl('-j', 'monitors'))
        self.monitor = next((m for m in monitors if m.get('focused')), monitors[0] if monitors else None)
        self.monitors = {m['id']: (i+1, m['name']) for i, m in enumerate(monitors)}
        chosen = scoped(clients, self.options, active, self.monitor)
        pointer = json.loads(ctl('-j', 'cursorpos')) if self.options['placement'] == 'pointer' else None
        self.monitor = monitor_preferences.select(monitors, self.options['placement'], pointer=pointer)
        self.populate(chosen, self.monitors)
        if not self.clients: return
        # When the active window is excluded, start at the first candidate rather
        # than skipping it. A backwards invocation starts at the last candidate.
        starts_here = self.clients[0]['address'] == self.original
        self.select((direction if starts_here else (0 if direction > 0 else -1)) % len(self.clients), False)
        self.fit_monitor(); self.generation += 1
        if self.surface is not None:
            screen = next((s for s in QApplication.screens() if s.name() == (self.monitor or {}).get('name')), None)
            overlay.set_output(self, self.surface, screen)
        elif self.monitor:
            placement.prepare(self.monitor,self.width(),self.height(),ctl)
        self.scene.prepare_entrance()
        self.show()
        if self.surface is None:
            self.raise_(); self.activateWindow()
            self.position_timer.start(30)
        self.scene.setFocus()
        style = self.options['style']
        if self.options['live_previews'] and style != 'fusion' and not self.options['profiles'][style].get('icon_only'):
            # The cards are immediately interactive. A quick Alt+Tab should
            # finish without starting a screen capture of the user's windows.
            self.capture_start.start(75)

    def populate(self, clients, monitors=None):
        self.clients = [{**client, '_icon': client.get('_icon') or window_icon(client)} for client in clients]
        self.monitors = monitors or self.monitors
        self.scene.configure(self.options, self.clients); self.index = 0
        self.describe()

    def fit_monitor(self):
        if not self.monitor: return
        m = self.monitor; scale = max(.25, m.get('scale', 1))
        width, height = m['width']/scale, m['height']/scale
        if m.get('transform', 0) % 2: width, height = height, width
        left, top, right, bottom = (m.get('reserved') or [0, 0, 0, 0])
        width, height = max(200, width-left-right-24), max(200, height-top-bottom-24)
        size = self.options['size']/100
        self.resize(round(min(width, max(480, width*size))), round(min(height, max(300, height*size))))

    def position(self):
        if not self.isVisible() or self.preview or not self.monitor: return
        try:
            own = next(c for c in json.loads(ctl('-j', 'clients')) if c.get('pid') == os.getpid())
            m = self.monitor; width, height = m['width']/m['scale'], m['height']/m['scale']
            if m.get('transform', 0) % 2: width, height = height, width
            left, top, right, bottom = (m.get('reserved') or [0, 0, 0, 0])
            x = round(m['x']+left+(width-left-right-self.width())/2)
            y = round(m['y']+top+(height-top-bottom-self.height())/2)
            ctl('dispatch', 'movewindowpixel', f'exact {x} {y},address:'+own['address'])
            ctl('dispatch', 'focuswindow', 'address:'+own['address'])
        except (ValueError, StopIteration, KeyError): pass

    def select(self, index, animate=True):
        if not self.clients: return
        self.index = index % len(self.clients); self.scene.select(self.index, animate)
        self.describe(); self.request_previews()

    def cycle(self, direction):
        self.select(self.index+direction)

    def start_previews(self):
        if self.isVisible():
            self.queue.start(self.options['preview_fps'])

    def request_previews(self):
        if self.preview: return
        # Capture the incoming selection immediately, then visible neighbors.
        wanted = ([self.clients[self.index]['address']] if self.clients else [])+self.scene.visible_addresses()
        self.queue.request(wanted)

    def describe(self):
        total = len(self.clients)
        if not total: self.scene.setAccessibleDescription(tr_ui('No windows')); return
        client = self.clients[self.index]
        workspace = str(client.get('workspace', {}).get('name', '?')).removeprefix('special:')
        monitor = self.monitors.get(client.get('monitor'), ('?', '?'))[0]
        text = f'{client.get("title") or client.get("class", "Window")}  ·  Workspace {workspace}  ·  Monitor {monitor}'
        self.scene.setAccessibleDescription(tr_ui('{value} of {total} · {text}. Tab to cycle, release Alt to select, Escape or click empty space to cancel.').format(value=self.index + 1, total=total, text=text))

    def remove_window(self, address):
        if not self.clients: return
        chosen = self.clients[self.index]['address']
        clients = [c for c in self.clients if c['address'] != address]
        if len(clients) == len(self.clients): return
        old_index = self.index
        self.populate(clients)
        if not clients: self.cancel(); return
        self.select(next((i for i, c in enumerate(clients) if c['address'] == chosen), min(old_index, len(clients)-1)), False)

    def choose(self, index):
        self.select(index, False); self.commit()

    def dismiss(self):
        self.hide()
        generation = self.generation
        if self.surface is not None:
            # Hyprland restores the previous keyboard focus when the layer unmaps.
            # Complete that Wayland round trip before dispatching the new focus.
            QApplication.sync()
        return self.generation == generation

    def commit(self):
        if not self.isVisible(): return
        address = self.clients[self.index]['address'] if self.clients else self.original
        if not self.dismiss(): return
        if address and not self.preview:
            if not focus(address) and self.original: focus(self.original)
        if self.preview: QApplication.instance().quit()

    def cancel(self):
        if not self.isVisible() or not self.dismiss(): return
        if self.original and not self.preview: focus(self.original, raise_window=False)
        if self.preview: QApplication.instance().quit()

    def hideEvent(self, event):
        self.generation += 1; self.position_timer.stop(); self.capture_start.stop(); self.queue.stop()
        super().hideEvent(event)

    def closeEvent(self, event):
        event.ignore(); self.cancel()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if key == Qt.Key.Key_Escape: self.cancel(); return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter): self.commit(); return True
            if key in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab, Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down):
                reverse = key in (Qt.Key.Key_Backtab, Qt.Key.Key_Left, Qt.Key.Key_Up) or bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
                self.cycle(-1 if reverse else 1); return True
        return super().eventFilter(obj, event)


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--preview'); parser.add_argument('--demo', action='store_true')
    parser.add_argument('--style', choices=preferences.STYLES); args = parser.parse_args()
    app = QApplication(sys.argv[:1]); app.setApplicationName('xetal-switcher'); app.setDesktopFileName('xetal-switcher')
    app.setQuitOnLastWindowClosed(False); app.setStyle('Fusion')
    theme_runtime.icon_library.apply_qt(ROOT)
    window = Switcher(bool(args.preview or args.demo)); app.aboutToQuit.connect(window.queue.shutdown)
    if args.preview or args.demo:
        if args.style: window.options['style'] = args.style
        window.populate(sample_clients(), {0: (1, 'Left'), 1: (2, 'Center'), 2: (3, 'Right')})
        window.scene.pictures = sample_pictures(window.clients); window.select(1, False)
        window.show(); window.scene.setFocus()
        if args.preview: QTimer.singleShot(150, lambda: (window.grab().save(args.preview), app.quit()))
        return app.exec()
    runtime = Path(os.environ['XDG_RUNTIME_DIR'])/'hypr'/os.environ['HYPRLAND_INSTANCE_SIGNATURE']
    lock = (runtime/'switcher.lock').open('a')
    try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError: return 0
    lifetime = QLocalSocket(app); buffer = bytearray()
    def read():
        buffer.extend(bytes(lifetime.readAll()))
        while b'\n' in buffer:
            line, _, rest = buffer.partition(b'\n'); buffer[:] = rest
            command = line.decode(errors='replace')
            try:
                if command == 'custom>>xetal-switcher:next': window.begin(1)
                elif command == 'custom>>xetal-switcher:previous': window.begin(-1)
                elif command == 'custom>>xetal-switcher:commit': window.commit()
                elif command == 'custom>>xetal-switcher:cancel': window.cancel()
                elif command.startswith('closewindow>>') and window.isVisible():
                    window.remove_window('0x'+command.split('>>', 1)[1].removeprefix('0x'))
            except Exception as error:
                print('Switcher:', error, file=sys.stderr, flush=True); window.cancel()
    lifetime.readyRead.connect(read); lifetime.disconnected.connect(app.quit)
    lifetime.connectToServer(str(runtime/'.socket2.sock'))
    if not lifetime.waitForConnected(2000): return 1
    signal.signal(signal.SIGTERM, lambda *_: app.quit()); signal.signal(signal.SIGINT, lambda *_: app.quit())
    # Give Python's signal handlers a turn even while the resident UI is hidden.
    signal_timer = QTimer(app); signal_timer.timeout.connect(lambda: None); signal_timer.start(500)
    return app.exec()


if __name__ == '__main__': raise SystemExit(main())
