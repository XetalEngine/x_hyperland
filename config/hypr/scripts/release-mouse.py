#!/usr/bin/python3
"""Release a fullscreen app's pointer until the user clicks its surface again."""
import fcntl
import json
import re
import socket
import subprocess
import sys
from pathlib import Path

import cairo
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GtkLayerShell', '0.1')
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from effects.session import instance_path
from language.fusion_language import tr as tr_ui


def snapshot(*commands):
    reply = subprocess.check_output(['/usr/bin/hyprctl', '--batch', '; '.join('j/' + c for c in commands)],
                                    text=True, timeout=2).strip()
    decoder = json.JSONDecoder()
    result = []
    for _ in commands:
        value, end = decoder.raw_decode(reply)
        result.append(value)
        reply = reply[end:].lstrip()
    return result


def logical_size(monitor):
    w, h = monitor['width'], monitor['height']
    if monitor.get('transform', 0) % 2:
        w, h = h, w
    return round(w / monitor['scale']), round(h / monitor['scale'])


def fullscreen(window, monitor):
    if window.get('fullscreen', 0) & 2 or window.get('fullscreenClient', 0) & 2:
        return True
    w, h = logical_size(monitor)
    x, y = window['at']
    width, height = window['size']
    return x <= monitor['x'] + 1 and y <= monitor['y'] + 1 and (
        x + width >= monitor['x'] + w - 1 and y + height >= monitor['y'] + h - 1)


def region_for(window, monitor, clients):
    def rectangle(client):
        x, y = client['at']
        return cairo.RectangleInt(x - monitor['x'], y - monitor['y'], *client['size'])

    visible = monitor.get('specialWorkspace', {}).get('name') or monitor['activeWorkspace']['name']
    region = cairo.Region()
    if window.get('hidden') or not window.get('mapped') or window['workspace']['name'] != visible:
        return region, False
    region.union(rectangle(window))
    region.intersect(cairo.RectangleInt(0, 0, *logical_size(monitor)))
    has_floats = False
    for other in clients:
        if (other['address'] == window['address'] or not other.get('floating') or
                not other.get('mapped') or other.get('hidden') or not other.get('visible', True) or
                other['monitor'] != monitor['id'] or
                not (other.get('pinned') or other['workspace']['name'] == visible)):
            continue
        above = other.get('allowedOverFullscreen', other.get('focusHistoryID', -1) == 0)
        if above or not window.get('fullscreen', 0) & 2:
            region.subtract(rectangle(other))
            has_floats = True
    return region, has_floats


class MouseRelease(Gtk.Window):
    def __init__(self, target, stream):
        super().__init__()
        self.target = target
        self.stream = stream
        self.pending = b''
        self.refresh_id = self.float_timer = 0
        self.monitor = self.region = None
        self.set_name('fusion-released-mouse')
        self.set_app_paintable(True)
        self.set_visual(self.get_screen().get_rgba_visual())
        css = Gtk.CssProvider()
        css.load_from_data(b'#fusion-released-mouse {background: transparent; box-shadow:none;}'
                           b'label {background:#25232b; color:white; padding:6px 12px; border-radius:6px;}')
        self.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        hint = Gtk.Label(label=tr_ui('Mouse released. Click the app to resume.'))
        hint.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        hint.set_halign(Gtk.Align.CENTER)
        hint.set_valign(Gtk.Align.START)
        hint.set_margin_top(16)
        self.add(hint)
        hint.show()
        GLib.timeout_add(2400, lambda: hint.hide() or False)

        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, 'fusion-released-mouse')
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_exclusive_zone(self, -1)
        for edge in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, edge, True)
        self.connect('focus-in-event', self.focus_received)
        self.connect('realize', self.realized)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
        self.connect('button-press-event', lambda *_: True)
        self.connect('button-release-event', self.resume)
        GLib.io_add_watch(stream.fileno(), GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, self.events)

    def focus_received(self, *_):
        # A keyboard focus transfer unlocks native Wayland and XWayland grabs.
        # Yield exclusive focus immediately so other displays can be used.
        if GtkLayerShell.get_keyboard_mode(self) == GtkLayerShell.KeyboardMode.EXCLUSIVE:
            GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.ON_DEMAND)
        return False

    def realized(self, *_):
        self.get_window().set_cursor(Gdk.Cursor.new_from_name(self.get_display(), 'default'))
        self.input_shape_combine_region(self.region)

    def resume(self, _, event):
        try:
            self.hide()
            self.get_display().sync()
            subprocess.run([str(ROOT / 'compat/bin/hyprctl'), 'dispatch', 'focuswindow', 'address:' + self.target],
                           timeout=2, stdout=subprocess.DEVNULL)
        finally:
            Gtk.main_quit()
        return True

    def update_region(self):
        self.refresh_id = 0
        try:
            monitors, clients, active = snapshot('monitors', 'clients', 'activewindow')
            owner = next(w for w in clients if w['address'] == self.target)
            monitor = next(m for m in monitors if m['id'] == owner['monitor'])
            if not fullscreen(owner, monitor):
                raise StopIteration
            region, floats = region_for(owner, monitor, clients)
        except (StopIteration, OSError, subprocess.SubprocessError, ValueError, KeyError):
            Gtk.main_quit()
            return False
        if floats and not self.float_timer:
            # Hyprland sends no event for every pixel of a floating dialog drag.
            self.float_timer = GLib.timeout_add(180, self.floats_moved)
        elif not floats and self.float_timer:
            GLib.source_remove(self.float_timer)
            self.float_timer = 0
        if region.is_empty():
            self.hide()
            return False
        display = self.get_display()
        output = next((display.get_monitor(i) for i in range(display.get_n_monitors())
                       if self.get_screen().get_monitor_plug_name(i) == monitor['name']), None)
        if output is None:
            output = display.get_monitor_at_point(monitor['x'] + 1, monitor['y'] + 1)
        if output != self.monitor:
            GtkLayerShell.set_monitor(self, output)
            self.monitor = output
        if self.region != region:
            self.region = region
            self.input_shape_combine_region(region)
        if not self.get_visible():
            mode = (GtkLayerShell.KeyboardMode.EXCLUSIVE if active.get('address') == self.target
                    else GtkLayerShell.KeyboardMode.NONE)
            GtkLayerShell.set_keyboard_mode(self, mode)
            self.show()
        return False

    def floats_moved(self):
        self.schedule_update()
        return True

    def schedule_update(self):
        if not self.refresh_id:
            self.refresh_id = GLib.idle_add(self.update_region)

    def events(self, _, condition):
        if condition & (GLib.IO_HUP | GLib.IO_ERR):
            Gtk.main_quit()
            return False
        data = self.stream.recv(65536)
        if not data:
            Gtk.main_quit()
            return False
        lines = (self.pending + data).split(b'\n')
        self.pending = lines.pop()
        for line in lines:
            kind, _, arg = line.partition(b'>>')
            if kind == b'closewindow' and arg.decode() == self.target[2:]:
                Gtk.main_quit()
                return False
            if kind.startswith((b'workspace', b'activespecial', b'monitor', b'movewindow', b'moveworkspace',
                                b'fullscreen', b'activewindow', b'openwindow', b'closewindow', b'changefloatingmode',
                                b'pin', b'configreloaded')):
                self.schedule_update()
        return True


def main():
    instance = instance_path()
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as stream:
        stream.connect(str(instance / '.socket2.sock'))
        owner, monitors = snapshot('activewindow', 'monitors')
        address = owner.get('address', '')
        monitor = next((m for m in monitors if m['id'] == owner.get('monitor')), None)
        if not re.fullmatch(r'0x[0-9a-fA-F]+', address) or not monitor or not fullscreen(owner, monitor):
            return
        with (instance / ('released-mouse-' + address + '.lock')).open('a') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return
            try:
                window = MouseRelease(address, stream)
                window.schedule_update()
                Gtk.main()
                window.destroy()
            finally:
                Path(lock.name).unlink(missing_ok=True)


if __name__ == '__main__':
    main()
