"""Watch this compositor's lifetime and prepare its desktop apps for shutdown."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import syslog
import time


LOGIN = 'org.freedesktop.login1'
MANAGER = LOGIN + '.Manager'
LOGIN_PATH = '/org/freedesktop/login1'


def desktop_units(output, signature, inhibitors, proc=Path('/proc')):
    """Find desktop-entry services from this compositor which do not own a shutdown lock."""
    if not signature:
        return []
    protected = set()
    for what, _who, _why, _mode, uid, pid in inhibitors:
        if 'shutdown' in what.split(':') and uid == os.getuid():
            try:
                for line in (proc/str(pid)/'cgroup').read_text().splitlines():
                    if line.startswith('0::'):
                        protected.add(line[3:])
            except (FileNotFoundError, ProcessLookupError):
                pass
    marker = b'HYPRLAND_INSTANCE_SIGNATURE=' + os.fsencode(signature)
    units = []
    for block in output.strip().split('\n\n'):
        fields = dict(line.split('=', 1) for line in block.splitlines() if '=' in line)
        name = fields.get('Id', '')
        group = fields.get('ControlGroup', '')
        pid = fields.get('MainPID', '0')
        if (not name.startswith('app-') or not name.endswith('.service') or
                fields.get('Transient') != 'yes' or not fields.get('SourcePath', '').endswith('.desktop') or
                not group or not pid.isdecimal() or int(pid) == 0 or
                any(p == group or p.startswith(group + '/') for p in protected)):
            continue
        try:
            process = proc/pid
            if (marker in (process/'environ').read_bytes().split(b'\0') and
                    '0::' + group in (process/'cgroup').read_text().splitlines()):
                units.append(name)
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            pass
    return units


def prepare_apps(bus, owner, signature, Gio, GLib):
    # logind owns the overall deadline. Leave time to release our FD even when
    # the user manager or an app is slow. systemd retains its normal stop policy.
    deadline = time.monotonic() + 3.5
    (inhibitors,) = bus.call_sync(owner, LOGIN_PATH, MANAGER, 'ListInhibitors', None,
                                  GLib.VariantType.new('(a(ssssuu))'), Gio.DBusCallFlags.NONE, 500, None).unpack()
    ctl = ['systemctl', '--user', '--no-ask-password']
    result = subprocess.run([*ctl, 'show', '--property=Id,Transient,SourcePath,MainPID,ControlGroup',
                             '--', 'app-*.service'], capture_output=True, text=True, timeout=1, check=True)
    units = desktop_units(result.stdout, signature, inhibitors)
    if units:
        subprocess.run([*ctl, 'stop', '--', *units], timeout=max(0.01, deadline - time.monotonic()), check=True)


def watch(stream, signature):
    from gi.repository import Gio, GLib

    loop = GLib.MainLoop()
    lock = subscription = None

    def release():
        nonlocal lock
        if lock is not None:
            os.close(lock)
            lock = None

    def acquire(bus, owner):
        nonlocal lock
        if lock is None:
            try:
                result, fds = bus.call_with_unix_fd_list_sync(
                    owner, LOGIN_PATH, MANAGER, 'Inhibit',
                    GLib.Variant('(ssss)', ('shutdown', 'Hyper Fusion', 'Close desktop apps before logout', 'delay')),
                    GLib.VariantType.new('(h)'), Gio.DBusCallFlags.NONE, 1000, None, None)
                lock = fds.get(result.unpack()[0])
            except GLib.Error as error:
                syslog.syslog(syslog.LOG_WARNING, f'Fusion shutdown notification unavailable: {error.message}')

    def prepare(bus, owner, _path, _interface, _signal, args):
        if not args.unpack()[0]:
            acquire(bus, owner)
        elif lock is not None:
            try:
                prepare_apps(bus, owner, signature, Gio, GLib)
            except (GLib.Error, OSError, subprocess.SubprocessError) as error:
                syslog.syslog(syslog.LOG_WARNING, f'Fusion desktop shutdown preparation: {error}')
            finally:
                release()

    def vanished(*_):
        nonlocal subscription
        release()
        if subscription:
            bus, token = subscription
            bus.signal_unsubscribe(token)
            subscription = None

    def appeared(bus, _name, owner):
        nonlocal subscription
        vanished()
        token = bus.signal_subscribe(owner, MANAGER, 'PrepareForShutdown', LOGIN_PATH, None,
                                     Gio.DBusSignalFlags.NONE, prepare)
        subscription = (bus, token)
        acquire(bus, owner)

    def compositor_event(_fd, condition):
        if not (condition & (GLib.IO_HUP | GLib.IO_ERR)):
            try:
                if stream.recv(65536):
                    return GLib.SOURCE_CONTINUE
            except OSError:
                pass
        loop.quit()
        return GLib.SOURCE_REMOVE

    GLib.io_add_watch(stream.fileno(), GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, compositor_event)
    name_watch = Gio.bus_watch_name(Gio.BusType.SYSTEM, LOGIN, Gio.BusNameWatcherFlags.NONE, appeared, vanished)
    try:
        loop.run()
    finally:
        Gio.bus_unwatch_name(name_watch)
        vanished()


def connect_events(path):
    deadline = time.monotonic() + 5
    while True:
        events = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            events.connect(path)
            return events
        except (FileNotFoundError, ConnectionRefusedError):
            events.close()
            if time.monotonic() >= deadline:
                raise
            time.sleep(.1)
        except OSError:
            events.close()
            raise


if __name__ == '__main__':
    with connect_events(sys.argv[1]) as events:
        try:
            watch(events, os.environ['HYPRLAND_INSTANCE_SIGNATURE'])
        except ImportError:
            # A minimal installation can still supervise logout using compositor EOF.
            while events.recv(65536):
                pass
