"""Exercise logout with disposable processes and synthetic desktop unit metadata."""
import os
from pathlib import Path
import select
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

SCRIPTS = Path(__file__).resolve().parents[1]/'config/hypr/scripts'
sys.path.insert(0, str(SCRIPTS))
from session_shutdown import connect_events, desktop_units
from stop_session_helpers import owned_helpers, stop_helpers
import session_shutdown


class ShutdownTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def test_early_login_waits_for_its_compositor_event_socket(self):
        endpoint = str(self.root/'events')
        with socket.socket(socket.AF_UNIX) as server:
            def listen():
                server.bind(endpoint)
                server.listen()
            later = threading.Timer(.15, listen)
            later.start()
            try:
                with connect_events(endpoint) as stream:
                    peer, _ = server.accept()
                    peer.close()
                    self.assertEqual(stream.recv(1), b'')
            finally:
                later.join()

    def test_logind_preparation_releases_its_lock_even_on_app_timeout(self):
        try:
            from gi.repository import Gio, GLib
        except ImportError:
            self.skipTest('PyGObject is required for logind notifications')
        bus, loop = Mock(), Mock()
        readers = []
        def inhibit(*_):
            reader, writer = os.pipe()
            readers.append(reader)
            self.addCleanup(os.close, reader)
            os.set_blocking(reader, False)
            fds = Mock()
            fds.get.return_value = writer
            return GLib.Variant('(h)', (0,)), fds
        bus.call_with_unix_fd_list_sync.side_effect = inhibit
        def watch_name(_kind, name, _flags, appeared, _vanished):
            appeared(bus, name, ':1.42')
            return 7
        def run():
            prepare = bus.signal_subscribe.call_args.args[-1]
            def notify(pending):
                prepare(bus, ':1.42', None, None, None, GLib.Variant('(b)', (pending,)))
            notify(False)
            stop_apps.assert_not_called()
            self.assertEqual(len(readers), 1)
            with self.assertRaises(BlockingIOError):
                os.read(readers[0], 1)
            notify(True)
            self.assertEqual(os.read(readers[0], 1), b'')
            notify(True)
            stop_apps.assert_called_once()
            notify(False)
            self.assertEqual(len(readers), 2)
        loop.run.side_effect = run
        with (socket.socket(socket.AF_UNIX) as stream,
              patch.object(Gio, 'bus_watch_name', side_effect=watch_name),
              patch.object(Gio, 'bus_unwatch_name'), patch.object(GLib, 'io_add_watch'),
              patch.object(GLib, 'MainLoop', return_value=loop),
              patch.object(session_shutdown, 'prepare_apps',
                           side_effect=subprocess.TimeoutExpired('fixture', 1)) as stop_apps,
              patch.object(session_shutdown.syslog, 'syslog')):
            session_shutdown.watch(stream, 'fixture')
        self.assertEqual(os.read(readers[1], 1), b'')

    def helper(self, handler):
        program = ('import signal, sys\n' + handler +
                   '\nprint("ready", flush=True)\nwhile True: signal.pause()')
        child = subprocess.Popen([sys.executable, '-c', program], stdout=subprocess.PIPE)
        def reap():
            if child.poll() is None:
                child.kill()
            child.wait(timeout=3)
            child.stdout.close()
        self.addCleanup(reap)
        self.assertTrue(select.select([child.stdout], [], [], 3)[0])
        self.assertEqual(child.stdout.readline(), b'ready\n')
        return child

    def test_helpers_can_finish_and_only_stubborn_owned_children_are_killed(self):
        saved = self.root/'saved'
        graceful = self.helper('def end(*_):\n'
                               f'    with open({str(saved)!r}, "w") as output: output.write("done")\n'
                               '    sys.exit(0)\nsignal.signal(signal.SIGTERM, end)')
        stubborn = [self.helper('signal.signal(signal.SIGTERM, signal.SIG_IGN)') for _ in range(2)]
        unlisted = self.helper('')
        started = time.monotonic()
        with (patch('stop_session_helpers.syslog.syslog') as report,
              owned_helpers(os.getpid(), [graceful.pid, *(child.pid for child in stubborn)]) as helpers):
            stop_helpers(helpers, grace=.25)
        self.assertLess(time.monotonic() - started, 2)
        self.assertEqual(graceful.wait(timeout=2), 0)
        self.assertEqual(saved.read_text(), 'done')
        self.assertEqual([child.wait(timeout=2) for child in stubborn], [-signal.SIGKILL] * 2)
        self.assertEqual(report.call_count, len(stubborn))
        for child in stubborn:
            self.assertTrue(any(f'(PID {child.pid})' in call.args[1] for call in report.call_args_list))
        self.assertIsNone(unlisted.poll())

    def test_old_pid_belonging_to_another_parent_is_ignored(self):
        other = self.helper('')
        # The inner launcher owns none of the listed PIDs.
        program = 'import subprocess, sys; subprocess.run(sys.argv[1:], check=True)'
        subprocess.run([sys.executable, '-c', program, sys.executable, str(SCRIPTS/'stop_session_helpers.py'),
                        str(other.pid), str(2**31 - 1)], timeout=3, check=True)
        self.assertIsNone(other.poll())

    def test_only_this_compositors_transient_uninhibited_desktop_apps_are_selected(self):
        records = []
        def app(label, pid, signature='fixture', source='/apps/test.desktop', transient='yes'):
            unit = 'app-' + label + '@abc.service'
            group = '/app.slice/' + unit
            process = self.root/str(pid)
            process.mkdir()
            (process/'cgroup').write_text('0::' + group + '\n')
            (process/'environ').write_bytes(b'OTHER=value\0HYPRLAND_INSTANCE_SIGNATURE=' + signature.encode() + b'\0')
            records.append(f'Id={unit}\nTransient={transient}\nMainPID={pid}\nSourcePath={source}\nControlGroup={group}')
            return unit

        matching = app('Tray', 10)
        other = app('OtherLogin', 11, signature='fixture-elsewhere')
        locked = app('Saving', 12)
        sleeper = app('SleepLock', 13)
        app('NoDesktopFile', 14, source='')
        app('BackgroundService', 15, transient='no')
        app('Exited', 16)
        (self.root/'16/environ').unlink()
        app('ReusedPID', 17)
        (self.root/'17/cgroup').write_text('0::/another-unit\n')
        # The app can hold its shutdown inhibitor through a child in a subgroup.
        (self.root/'18').mkdir()
        (self.root/'18/cgroup').write_text(f'0::/app.slice/{locked}/child\n')
        locks = [('sleep:shutdown', 'saving', '', 'delay', os.getuid(), 18),
                 ('sleep', 'sleep', '', 'delay', os.getuid(), 13)]
        output = '\n\n'.join(records)
        self.assertEqual(desktop_units(output, 'fixture', locks, self.root), [matching, sleeper])
        self.assertEqual(desktop_units(output, 'fixture-elsewhere', locks, self.root), [other])
        self.assertEqual(desktop_units(output, '', locks, self.root), [])


if __name__ == '__main__':
    unittest.main()
