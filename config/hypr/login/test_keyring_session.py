"""Wallet startup uses disposable homes/sockets and never the user's keyring."""
import contextlib
import io
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import keyring_session as wallet


class WalletTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='fusion-wallet-')
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        self.env = {'HOME': str(self.home), 'PATH': str(self.home/'bin'),
                    'XDG_CONFIG_DIRS': str(self.home/'system-config')}
        self.programs = {}
        self.names = {}
        self.launched = []
        self.enterContext(patch.object(wallet.shutil, 'which', side_effect=lambda name, **_: self.programs.get(name)))
        self.enterContext(patch.object(wallet, 'owner', side_effect=lambda name, env: self.names.get(name)))
        self.enterContext(patch.object(wallet, 'wallet_owner', side_effect=lambda pid: pid == 100))
        self.enterContext(patch.object(wallet.subprocess, 'Popen', side_effect=self.launch))
        self.gnome = self.enterContext(patch.object(wallet, 'start_gnome', return_value='gnome'))

    def launch(self, args, **kwargs):
        self.launched.append(args[0])
        name = Path(args[0]).name
        self.names[wallet.KSECRET if name == 'ksecretd' else wallet.WALLETS[name]] = 100
        self.names[wallet.SECRETS] = 100
        self.assertEqual(kwargs['env'], self.env)
        self.assertTrue(kwargs['start_new_session'])
        return Mock(poll=lambda: None)

    def installed(self, *names):
        for name in names:
            self.programs[name] = '/usr/bin/'+name

    def saved(self):
        folder = self.home/'.local/share/kwalletd'
        folder.mkdir(parents=True)
        (folder/'kdewallet.kwl').write_bytes(b'fixture contents must never be read')

    def pending(self):
        server = socket.socket(socket.AF_UNIX)
        self.addCleanup(server.close)
        path = self.home/'pam.socket'
        server.bind(str(path))
        self.env['PAM_KWALLET5_LOGIN'] = str(path)

    def test_no_kwallet_keeps_existing_display_manager_setup(self):
        self.installed('gnome-keyring-daemon')
        self.assertEqual(wallet.initialize(self.env), 'unchanged')
        self.assertEqual(self.launched, [])
        self.gnome.assert_not_called()

    def test_installation_without_wallet_does_not_select_a_new_store(self):
        self.installed('kwalletd6', 'ksecretd')
        self.assertEqual(wallet.initialize(self.env), 'unchanged')
        self.assertEqual(self.launched, [])
        self.env['XETAL_FUSION_SIGNIN'] = '1'
        self.assertEqual(wallet.initialize(self.env), 'gnome')

    def test_existing_kde_wallet_starts_backend_before_compatibility_service(self):
        self.installed('kwalletd6', 'kwalletd5', 'ksecretd')
        self.saved()
        self.assertEqual(wallet.initialize(self.env), 'kwallet')
        self.assertEqual(self.launched, ['/usr/bin/ksecretd', '/usr/bin/kwalletd6'])
        self.gnome.assert_not_called()
        # A second session start must reuse both running services.
        self.assertEqual(wallet.initialize(self.env), 'kwallet')
        self.assertEqual(len(self.launched), 2)

    def test_pam_handoff_precedes_any_new_daemon(self):
        self.installed('kwalletd6', 'ksecretd')
        self.pending()
        def finish(env):
            self.assertFalse(self.launched)
            self.names.update({wallet.SECRETS: 100, wallet.KSECRET: 100})
            return True
        with patch.object(wallet, 'finish_pam', side_effect=finish) as handoff:
            self.assertEqual(wallet.initialize(self.env), 'kwallet')
        handoff.assert_called_once_with(self.env)
        self.assertEqual(self.launched, ['/usr/bin/kwalletd6'])

    def test_legacy_kde_five_and_six_need_no_split_backend(self):
        self.saved()
        for daemon in ('kwalletd5', 'kwalletd6'):
            with self.subTest(daemon=daemon):
                self.programs.clear(); self.names.clear(); self.launched.clear()
                self.installed(daemon)
                self.assertEqual(wallet.initialize(self.env), 'kwallet')
                self.assertEqual(self.launched, ['/usr/bin/'+daemon])

    def test_active_other_provider_is_preserved_even_with_pending_kde_login(self):
        self.installed('kwalletd6', 'ksecretd')
        self.pending(); self.saved()
        self.env['XETAL_FUSION_SIGNIN'] = '1'
        self.names[wallet.SECRETS] = 200
        with patch.object(wallet, 'finish_pam') as handoff:
            self.assertEqual(wallet.initialize(self.env), 'existing')
        handoff.assert_not_called()
        self.assertEqual(self.launched, [])
        self.gnome.assert_not_called()

    def test_running_kde_backend_is_reused_without_repeating_pam(self):
        self.installed('kwalletd6', 'ksecretd')
        self.pending()
        self.names.update({wallet.SECRETS: 100, wallet.KSECRET: 100, wallet.WALLETS['kwalletd6']: 100})
        with patch.object(wallet, 'finish_pam') as handoff:
            self.assertEqual(wallet.initialize(self.env), 'kwallet')
        handoff.assert_not_called()
        self.assertFalse(self.launched)

    def test_provider_appearing_during_startup_is_not_replaced(self):
        self.installed('kwalletd6', 'ksecretd')
        self.saved()
        with patch.object(wallet, 'external_owner', side_effect=[False, True]):
            self.assertEqual(wallet.initialize(self.env), 'pending')
        self.assertEqual(self.launched, [])
        self.gnome.assert_not_called()

    def test_disabled_wallet_is_not_started(self):
        self.installed('kwalletd6', 'ksecretd')
        self.saved()
        folder = self.home/'.config'; folder.mkdir()
        (folder/'kwalletrc').write_text('[Wallet]\nEnabled=false\n')
        with patch.object(wallet, 'finish_pam') as handoff:
            self.assertEqual(wallet.initialize(self.env), 'unchanged')
        handoff.assert_not_called()
        self.assertEqual(self.launched, [])

    def test_backend_failure_does_not_switch_credentials_to_gnome(self):
        self.installed('kwalletd6', 'ksecretd')
        self.saved(); self.env['XETAL_FUSION_SIGNIN'] = '1'
        with patch.object(wallet, 'start_wallet', return_value=False) as start:
            self.assertEqual(wallet.initialize(self.env), 'pending')
        self.assertEqual(start.call_count, 1)
        self.gnome.assert_not_called()

    def test_greeter_defers_hyperfusion_and_plasma_until_the_display_is_ready(self):
        for desktop in ('Hyprland', 'KDE', 'KDE:Plasma'):
            self.assertEqual(wallet.before_desktop(desktop, self.env), 'deferred')
        self.gnome.assert_not_called()
        self.assertEqual(wallet.before_desktop('XFCE', self.env), 'gnome')

    def test_custom_xdg_paths_and_system_disable(self):
        config = self.home/'custom-config'; config.mkdir()
        data = self.home/'custom-data'; (data/'kwalletd').mkdir(parents=True)
        self.env.update(XDG_CONFIG_HOME=str(config), XDG_DATA_HOME=str(data))
        (data/'kwalletd/personal.kwl').touch()
        self.assertTrue(wallet.existing_wallet(self.env))
        system = self.home/'system-config'; system.mkdir()
        (system/'kwalletrc').write_text('[Wallet]\nEnabled=false\n')
        self.assertFalse(wallet.wallet_enabled(self.env))
        (config/'kwalletrc').write_text('[Wallet]\nEnabled=true\n')
        self.assertTrue(wallet.wallet_enabled(self.env))

    def test_malformed_preference_does_not_select_another_credential_store(self):
        folder = self.home/'.config'; folder.mkdir()
        (folder/'kwalletrc').write_text('not a valid configuration')
        self.env['XETAL_FUSION_SIGNIN'] = '1'
        with self.assertRaises(RuntimeError):
            wallet.initialize(self.env)
        self.assertFalse(self.launched)
        self.gnome.assert_not_called()

    def test_missing_regular_and_symlink_pam_paths_are_not_contacted(self):
        path = self.home/'not-a-socket'
        self.env['PAM_KWALLET5_LOGIN'] = str(path)
        self.assertIsNone(wallet.pam_socket(self.env))
        path.touch()
        self.assertIsNone(wallet.pam_socket(self.env))
        path.unlink()
        self.pending()
        path.symlink_to(self.env['PAM_KWALLET5_LOGIN'])
        self.env['PAM_KWALLET5_LOGIN'] = str(path)
        self.assertIsNone(wallet.pam_socket(self.env))


class HandoffTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='fusion-pam-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.server = socket.socket(socket.AF_UNIX)
        self.addCleanup(self.server.close)
        self.path = self.root/'wallet.socket'
        self.server.bind(str(self.path)); self.server.listen(1); self.server.settimeout(5)
        self.env = {'HOME': str(self.root), 'PATH': '/usr/bin:/bin',
                    'PAM_KWALLET5_LOGIN': str(self.path), 'WAYLAND_DISPLAY': 'wayland-fixture'}

    def test_distribution_helper_sends_display_environment_over_private_pam_socket(self):
        helpers = [p for p in wallet.PAM_HELPERS if os.access(p, os.X_OK)]
        if not helpers or not shutil.which('socat'):
            self.skipTest('KWallet PAM helper and socat required for the real handoff fixture')
        data = []
        def receive():
            with self.server.accept()[0] as connection:
                connection.settimeout(5)
                while chunk := connection.recv(4096):
                    data.append(chunk)
        thread = threading.Thread(target=receive, daemon=True); thread.start()
        with patch.object(wallet, 'PAM_HELPERS', tuple(helpers)):
            self.assertTrue(wallet.finish_pam(self.env))
        thread.join(5)
        self.assertFalse(thread.is_alive())
        self.assertIn(b'WAYLAND_DISPLAY=wayland-fixture\n', b''.join(data))

    def test_missing_helper_is_nonfatal_and_does_not_expose_environment(self):
        with patch.object(wallet.shutil, 'which', return_value=None), \
             patch.object(wallet, 'PAM_HELPERS', ()), contextlib.redirect_stdout(io.StringIO()) as log:
            self.assertFalse(wallet.finish_pam(self.env))
        self.assertNotIn(str(self.path), log.getvalue())

    def test_hung_helper_is_bounded_and_reaped(self):
        helper = self.root/'pam_kwallet_init'
        helper.write_text('#!/usr/bin/python3\nimport os,time\nfrom pathlib import Path\n'
                          'Path(os.environ["HOME"],"helper.pid").write_text(str(os.getpid()))\ntime.sleep(30)\n')
        helper.chmod(0o755)
        started = time.monotonic()
        with patch.object(wallet.shutil, 'which', return_value=str(helper)), \
             patch.object(wallet, 'WAIT_SECONDS', .2), contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(wallet.finish_pam(self.env))
        self.assertLess(time.monotonic()-started, 2)
        self.assertFalse(Path('/proc', (self.root/'helper.pid').read_text()).exists())

    def test_bus_probe_does_not_activate_a_service(self):
        with patch.object(wallet.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1, '',
                   'org.freedesktop.DBus.Error.NameHasNoOwner: absent')) as run:
            self.assertIsNone(wallet.owner(wallet.SECRETS, self.env))
        argv = run.call_args.args[0]
        self.assertEqual(argv[argv.index('--dest')+1], 'org.freedesktop.DBus')
        self.assertIn('org.freedesktop.DBus.GetConnectionUnixProcessID', argv)

    def test_gnome_fallback_reuses_existing_secret_service(self):
        with patch.object(wallet, 'owner', return_value=123), \
             patch.object(wallet.subprocess, 'run') as run:
            self.assertEqual(wallet.start_gnome(self.env), 'existing')
        run.assert_not_called()

    def test_optional_wallet_failure_does_not_prevent_greeter_launching_desktop(self):
        import launch
        session = SimpleNamespace(identifier='wayland:xfce.desktop', desktop='XFCE',
                                  kind='wayland', command=('/fixture/desktop',))
        class DesktopStarted(Exception):
            pass
        with patch.dict(os.environ, {**self.env, 'DBUS_SESSION_BUS_ADDRESS': 'unix:path=/fixture/bus'}, clear=True), \
             patch('sys.argv', ['launch.py', '--session', session.identifier]), \
             patch.object(launch, 'sessions', return_value=[session]), \
             patch.object(launch.subprocess, 'run'), \
             patch.object(launch, 'before_desktop', side_effect=RuntimeError('private diagnostic')), \
             patch.object(launch.os, 'execvp', side_effect=DesktopStarted) as execute, \
             contextlib.redirect_stderr(io.StringIO()) as log:
            with self.assertRaises(DesktopStarted):
                launch.main()
        execute.assert_called_once_with('/fixture/desktop', ('/fixture/desktop',))
        self.assertNotIn('private diagnostic', log.getvalue())

    def test_failed_probe_does_not_block_session_or_log_authentication_data(self):
        instance = self.root/'hypr/fixture'; instance.mkdir(parents=True)
        compositor = socket.socket(socket.AF_UNIX); self.addCleanup(compositor.close)
        compositor.bind(str(instance/'.socket.sock'))
        self.env.update(XDG_RUNTIME_DIR=str(self.root), HYPRLAND_INSTANCE_SIGNATURE='fixture')
        with patch.dict(os.environ, self.env, clear=True), patch('sys.argv', ['keyring_session.py', '--session']), \
             patch.object(wallet.os, 'getuid', return_value=1000), \
             patch.object(wallet, 'initialize', side_effect=RuntimeError('private auth fixture')), \
             contextlib.redirect_stdout(io.StringIO()) as log:
            self.assertEqual(wallet.main(), 0)
        self.assertNotIn('private auth fixture', log.getvalue())


if __name__ == '__main__':
    unittest.main()
