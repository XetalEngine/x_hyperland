"""Own reminders for this login, even when the calendar and its cache are closed."""
from datetime import date
import fcntl
import html
import os
from pathlib import Path
import signal
import socket
import subprocess
from gi.repository import Gio, GLib

from .store import Store
from .reminders import Reminders, preview

ROOT = Path(__file__).resolve().parents[1]
NAME = 'org.freedesktop.Notifications'
OBJECT = '/org/freedesktop/Notifications'


class Notifications:
    def __init__(self, bus):
        self.bus = bus

    def owner(self):
        try:
            return self.bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus',
                'org.freedesktop.DBus', 'GetNameOwner', GLib.Variant('(s)', (NAME,)),
                GLib.VariantType.new('(s)'), Gio.DBusCallFlags.NONE, 2000, None).unpack()[0]
        except GLib.Error as error:
            if 'NameHasNoOwner' in str(error):
                return ''
            raise

    def show(self, note, replacing=0):
        title = 'Calendar · ' + date.fromisoformat(note.day).strftime('%a, %d %b')
        # Use the same server, width and theme as saved captures. Long notes have
        # a compact preview; the action opens their full editable day.
        return self.bus.call_sync(NAME, OBJECT, NAME, 'Notify',
            GLib.Variant('(susssasa{sv}i)', ('Fusion Calendar', replacing, 'x-office-calendar',
                title, html.escape(preview(note.text)),
                ['default', 'Open calendar', 'calendar-open', '📅  Open calendar', 'dismiss', 'Close'],
                {'category': GLib.Variant('s', 'x-fusion.calendar'),
                 # SwayNC 0.12 uses its normal timeout even when expire_timeout
                 # is zero. Its critical lane is the persistent lane (our
                 # timeout-critical is zero); scope this to calendar reminders.
                 'resident': GLib.Variant('b', True), 'urgency': GLib.Variant('y', 2)}, 0)),
            GLib.VariantType.new('(u)'), Gio.DBusCallFlags.NONE, 5000, None).unpack()[0]

    def close(self, ident):
        self.bus.call_sync(NAME, OBJECT, NAME, 'CloseNotification', GLib.Variant('(u)', (ident,)),
                          None, Gio.DBusCallFlags.NONE, 2000, None)


def open_day(day):
    subprocess.Popen([str(ROOT/'scripts/control-center.sh'), '--tab', 'calendar', '--calendar-date', day],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def main():
    signature, runtime = os.environ.get('HYPRLAND_INSTANCE_SIGNATURE'), os.environ.get('XDG_RUNTIME_DIR')
    if not signature or not runtime:
        return 1
    instance = Path(runtime)/'hypr'/signature
    with (instance/'calendar-notes.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        with socket.socket(socket.AF_UNIX) as session, socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as changes:
            session.connect(str(instance/'.socket2.sock'))
            endpoint = instance/'calendar-notes.sock'
            endpoint.unlink(missing_ok=True)
            changes.bind(str(endpoint)); endpoint.chmod(0o600)
            bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            reminders = Reminders(Store(), Notifications(bus), open_day)
            loop = GLib.MainLoop()

            def refresh(*_):
                try:
                    reminders.refresh()
                except Exception as error:
                    print('Calendar reminders: '+str(error), flush=True)
                return True

            def event(connection, sender, obj, interface, name, values, *_):
                try:
                    reminders.event(sender, name, values.unpack())
                except Exception as error:
                    print('Calendar notification: '+str(error), flush=True)

            def changed(*_):
                changes.recv(64); refresh()
                return True

            def alive(*_):
                try:
                    if session.recv(65536): return True
                except OSError:
                    pass
                loop.quit(); return False

            bus.signal_subscribe(NAME, NAME, None, OBJECT, None, Gio.DBusSignalFlags.NONE, event, None)
            watch = Gio.bus_watch_name_on_connection(bus, NAME, Gio.BusNameWatcherFlags.NONE,
                                                     lambda *_: refresh(), lambda *_: refresh())
            GLib.io_add_watch(changes.fileno(), GLib.IO_IN, changed)
            GLib.io_add_watch(session.fileno(), GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, alive)
            GLib.timeout_add_seconds(30, refresh)  # Midnight, resume, clock/timezone changes.
            for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
                GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, sig, lambda: (loop.quit(), False)[1])
            try:
                refresh(); loop.run()
            finally:
                Gio.bus_unwatch_name(watch)
                endpoint.unlink(missing_ok=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
