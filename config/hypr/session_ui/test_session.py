"""Exercise UI entry points and session ownership with private local sockets."""
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import ipc
import ram_cache

SOURCE = Path(__file__).resolve().parent


class SessionCacheTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix='ui-cache-')
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.instance = self.root / 'hypr/fixture'
        self.instance.mkdir(parents=True)
        self.env = dict(os.environ, XDG_RUNTIME_DIR=str(self.root),
                        HYPRLAND_INSTANCE_SIGNATURE='fixture')

    def server(self, name):
        server = socket.socket(socket.AF_UNIX)
        self.addCleanup(server.close)
        server.bind(str(self.instance / name))
        server.listen(8)
        server.settimeout(5)
        return server

    def test_open_retries_if_the_idle_listener_retires_before_accepting_it(self):
        path = self.instance / 'retiring.sock'
        server = self.server(path.name)

        def retire():
            peer, _ = server.accept()
            with peer:
                peer.recv(256)
                # The owner's UI thread is still finishing a previous request.
                time.sleep(.3)
                server.close()
                path.unlink()

        worker = threading.Thread(target=retire)
        worker.start()
        self.assertFalse(ipc.send(path, b'toggle\n', confirm=True))
        worker.join(timeout=2)
        self.assertFalse(worker.is_alive())

    def test_theme_and_settings_share_endpoint_and_preserve_arguments(self):
        settings = self.server('control-center.sock')
        panel = self.server('.xpanel.sock')
        kvm = self.server('kvm-settings.sock')
        cases = [
            (['kvm'], kvm, {}),
            (['kvm', '--preload'], kvm, {'preload': True}),
            (['settings', '--tab', 'ram-cache'], settings,
             {'tab': 'ram-cache', 'wallpaper': '', 'preload': False}),
            (['settings', '--tab', 'refresh-rate'], settings,
             {'tab': 'refresh-rate', 'wallpaper': '', 'preload': False}),
            (['settings', '--tab', 'calendar', '--calendar-date', '2026-12-03'], settings,
             {'tab': 'calendar', 'wallpaper': '', 'preload': False, 'calendar_date': '2026-12-03'}),
            (['theme', '/tmp/a wallpaper.png'], settings,
             {'tab': 'theme', 'wallpaper': '/tmp/a wallpaper.png', 'preload': False}),
            (['settings', '--window-hints'], settings,
             {'tab': 'window-hints', 'wallpaper': '', 'preload': False}),
            (['settings', '--preload'], settings,
             {'tab': 'hotkeys', 'wallpaper': '', 'preload': True}),
            (['settings', '--system-audio'], settings,
             {'tab': 'audio', 'wallpaper': '', 'preload': False, 'system_audio': True}),
            (['settings', '--tab', 'theme', '--theme-section', 'minimize'], settings,
             {'tab': 'theme', 'wallpaper': '', 'preload': False, 'theme_section': 'minimize'}),
            (['settings', '--theme-section', 'start-menu'], settings,
             {'tab': 'theme', 'wallpaper': '', 'preload': False, 'theme_section': 'start-menu'}),
            (['panel', '--section', 'cleaner'], panel,
             {'section': 'cleaner', 'preload': False}),
            (['panel', '--section', 'deb', '--deb-file', "/tmp/package's $(literal).deb"], panel,
             {'section': 'deb', 'preload': False, 'deb_file': "/tmp/package's $(literal).deb"}),
        ]
        for arguments, server, expected in cases:
            with self.subTest(arguments=arguments):
                with subprocess.Popen([sys.executable, str(SOURCE / 'client.py'), *arguments],
                                      env=self.env, stderr=subprocess.PIPE, text=True) as client:
                    peer, _ = server.accept()
                    with peer, peer.makefile('rb') as stream:
                        peer.settimeout(2)
                        self.assertEqual(json.loads(stream.readline()), expected)
                        peer.sendall(b'ok\n')
                    _, error = client.communicate(timeout=5)
                    self.assertEqual(client.returncode, 0, error)

    def test_owner_recovers_exited_ui_and_stops_only_owned_children_on_logout(self):
        compositor = self.server('.socket2.sock')
        existing_panel = self.server('.xpanel.sock')
        scripts = self.root / 'scripts'
        scripts.mkdir()
        ram_cache.set_enabled('settings', False, self.root)
        ram_cache.set_enabled('kvm', False, self.root)
        worker = self.root / 'worker.py'
        worker.write_text('''import os, signal, socket, sys, time
from pathlib import Path
root=Path(__file__).parent
name, endpoint=sys.argv[1:3]
path=root/'hypr/fixture'/endpoint
path.unlink(missing_ok=True)
server=socket.socket(socket.AF_UNIX);server.bind(str(path));server.listen(4)
def stop(*_):
    (root/(str(os.getpid())+'.stopped')).write_text('stopped')
    sys.exit(0)
signal.signal(signal.SIGTERM,stop)
(root/(name+'.pid')).write_text(str(os.getpid()))
while True:
    peer,_=server.accept()
    with peer: message=peer.recv(256)
    if b'release' in message:
        (root/(name+'.release')).touch()
        if not (root/(name+'.busy')).exists(): stop()
''')
        for script, name, endpoint in [('launcher.sh', 'apps', 'xetal-launcher.sock'),
                                       ('control-center.sh', 'settings', 'control-center.sock'),
                                       ('control-panel.sh', 'panel', '.xpanel.sock'),
                                       ('kvm-settings.sh', 'kvm', 'kvm-settings.sock'),
                                       ('files.sh', 'files', 'fusion-files.sock'),
                                       ('wallpaper-browser.sh', 'wallpaper', 'wallpaper.sock'),
                                       ('quick-panel.sh', 'quick', 'fusion-quick-panel.sock')]:
            path = scripts / script
            path.write_text('#!' + sys.executable + '\nimport os\nos.execv(' +
                            repr(sys.executable) + ',' +
                            repr([sys.executable, str(worker), name, endpoint]) + ')\n')
            path.chmod(0o700)
        code = 'import preload;from pathlib import Path;preload.ROOT=Path(' + repr(str(self.root)) + ');raise SystemExit(preload.main())'
        owner = subprocess.Popen([sys.executable, '-c', code], cwd=SOURCE, env=self.env,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        def cleanup():
            if owner.poll() is None: owner.terminate()
            try: owner.communicate(timeout=5)
            except subprocess.TimeoutExpired: owner.kill(); owner.communicate()
        self.addCleanup(cleanup)
        lifetime, _ = compositor.accept()
        self.addCleanup(lifetime.close)

        def wait_pid(name, previous=None):
            deadline = time.monotonic() + 8
            while time.monotonic() < deadline:
                try:
                    pid = int((self.root / (name + '.pid')).read_text())
                    if pid != previous: return pid
                except (OSError, ValueError): pass
                time.sleep(.02)
            self.fail(name + ' was not preloaded/recovered')

        apps = wait_pid('apps')
        extra = [wait_pid(name) for name in ('files', 'wallpaper', 'quick')]
        self.assertFalse((self.root / 'kvm.pid').exists(), 'Preloaded an opted-out app at login')
        self.assertFalse((self.root / 'panel.pid').exists(), 'Existing panel was duplicated')
        self.assertFalse((self.root / 'settings.pid').exists(), 'Preloaded Fusion Settings despite its opt-out')
        ram_cache.set_enabled('settings', True, self.root)
        settings = wait_pid('settings')
        ram_cache.set_enabled('kvm', True, self.root)
        kvm = wait_pid('kvm')
        busy = self.root / 'kvm.busy'
        busy.touch()
        ram_cache.set_enabled('kvm', False, self.root)
        def wait_file(path):
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                if path.exists(): return
                time.sleep(.02)
            self.fail(f'Timed out waiting for {path.name}')
        wait_file(self.root / 'kvm.release')
        self.assertFalse((self.root / f'{kvm}.stopped').exists(), 'Stopped a busy app')
        busy.unlink()
        wait_file(self.root / f'{kvm}.stopped')
        os.kill(apps, signal.SIGTERM)
        recovered_apps = wait_pid('apps', apps)
        self.assertEqual(int((self.root / 'kvm.pid').read_text()), kvm, 'Respawned a disabled app')
        ram_cache.set_enabled('kvm', True, self.root)
        recovered_kvm = wait_pid('kvm', kvm)
        lifetime.close()
        stdout, stderr = owner.communicate(timeout=5)
        self.assertEqual(owner.returncode, 0, stderr)
        wait_file(self.root / f'{recovered_kvm}.stopped')
        for pid in (apps, recovered_apps, settings, *extra):
            self.assertTrue((self.root / (str(pid) + '.stopped')).exists(), 'Owned UI survived logout')
        self.assertFalse((self.root / 'panel.pid').exists())
        self.assertGreaterEqual(existing_panel.fileno(), 0, 'Unowned endpoint was closed')


if __name__ == '__main__': unittest.main()
