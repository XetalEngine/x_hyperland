"""Isolated Drive lifecycle tests. No test authenticates with a Google account."""
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
import google_drive as gd


TEST_CLIENT = {'client_id': 'fixture.apps.googleusercontent.com', 'client_secret': 'fixture-value'}


class DriveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        runtime = self.root / 'runtime'
        runtime.mkdir(mode=0o700)
        env = patch.dict(os.environ, XDG_RUNTIME_DIR=str(runtime), XDG_CONFIG_HOME=str(self.root / 'config'),
                         XDG_DATA_HOME=str(self.root / 'data'))
        env.start()
        self.addCleanup(env.stop)
        self.system_client = self.root / 'system.json'
        self.profile_client = self.root / 'profile.json'
        client_files = patch.object(gd, 'CLIENT_FILES', (self.system_client, self.profile_client))
        client_files.start()
        self.addCleanup(client_files.stop)
        self.drive = gd.Drive()

    def test_new_account_requires_project_registration_before_install_or_oauth(self):
        self.drive.rclone = None
        with patch.object(gd, 'run') as subprocess_run, patch.object(gd, 'keyring') as wallet:
            for config in (None, {'web': TEST_CLIENT}, {'installed': {}}, {'installed': dict(TEST_CLIENT, client_id='')}):
                if config is not None:
                    self.profile_client.write_text(json.dumps(config))
                with self.subTest(config=config), self.assertRaises(gd.RegistrationUnavailable):
                    self.drive.open()
            subprocess_run.assert_not_called()
            wallet.assert_not_called()
        self.assertIsNone(self.drive.account())
        self.profile_client.write_text(json.dumps({'installed': TEST_CLIENT}))
        with self.assertRaises(gd.MissingTools):
            self.drive.open()
        self.assertEqual(gd.google_client(), TEST_CLIENT)
        self.system_client.write_text('invalid JSON')
        with self.assertRaises(gd.RegistrationUnavailable):
            gd.google_client()

    def test_personal_app_validates_manual_fields_and_ignores_provider_overrides(self):
        fields = dict(TEST_CLIENT, client_secret='  fixture-value  ', app_name='  My   Drive  ',
                      auth_url='https://invalid.example', token='ignore')
        self.assertEqual(gd.personal_client(io.BytesIO(json.dumps(fields).encode())), (TEST_CLIENT, 'My Drive'))
        self.assertEqual(gd.personal_client(io.BytesIO(json.dumps(TEST_CLIENT).encode())), (TEST_CLIENT, ''))
        for changed in ({'client_id': 'an-api-key'}, {'client_id': 1}, {'client_secret': 'abc\ndef'},
                        {'client_secret': ''}, {'app_name': 'x' * 121}):
            request = json.dumps(dict(TEST_CLIENT, **changed)).encode()
            with self.subTest(changed=changed), self.assertRaises(gd.DriveError):
                gd.personal_client(io.BytesIO(request))
        for request in (b'{}', b'[]', b'not JSON', b' ' * 8193):
            with self.assertRaises(gd.DriveError):
                gd.personal_client(io.BytesIO(request))

    def test_personal_app_does_not_overwrite_an_account_connected_in_another_window(self):
        self.drive.saved.mkdir()
        profile = self.drive.saved / 'profile.json'
        profile.write_text(json.dumps({'id': 'a' * 32, 'name': 'Original'}))
        with patch.object(self.drive, 'connect') as consent, self.assertRaisesRegex(gd.DriveError, 'already connected'):
            self.drive.open(TEST_CLIENT, 'Another app')
        consent.assert_not_called()
        self.assertEqual(json.loads(profile.read_text())['name'], 'Original')

    def test_login_denied_leaves_no_account_and_parallel_actions_are_excluded(self):
        self.drive.rclone = '/usr/bin/rclone'
        with patch.object(gd, 'run', side_effect=[(0, b''), (1, b'')]) as provider, patch.object(gd, 'keyring') as wallet:
            with self.assertRaisesRegex(gd.DriveError, 'sign-in did not finish'):
                self.drive.connect(TEST_CLIENT)
            self.assertFalse(any('shared_client_id=true' in arg for arg in provider.call_args.args[0]))
            wallet.assert_not_called()
        self.assertIsNone(self.drive.account())
        with self.drive.lock(), self.assertRaisesRegex(gd.DriveError, 'already in progress'), gd.Drive().lock():
            self.fail('Second connection acquired the same lock')

    def test_rate_limited_callback_reports_the_quota_without_exposing_oauth_output(self):
        self.drive.rclone = '/usr/bin/rclone'
        error_output = b'rate_limit_exceeded state=private-callback-state'
        with patch.object(gd, 'run', side_effect=[(0, b''), (1, error_output)]), patch.object(gd, 'keyring') as wallet:
            with self.assertRaisesRegex(gd.DriveError, 'temporarily limited new sign-ins') as failure:
                self.drive.connect(TEST_CLIENT)
            self.assertNotIn('private-callback-state', str(failure.exception))
            wallet.assert_not_called()
        self.assertIsNone(self.drive.account())

    def test_personal_app_errors_can_be_retried_without_leaking_provider_output(self):
        self.drive.rclone = '/usr/bin/rclone'
        for code, hint in ((b'invalid_client', 'client ID and client secret'), (b'access_denied', 'Test users')):
            with self.subTest(code=code), patch.object(gd, 'run', side_effect=[(0, b''), (1, code + b' private-state')]), \
                    self.assertRaisesRegex(gd.DriveError, hint) as failure:
                self.drive.connect(TEST_CLIENT, 'Personal')
            self.assertNotIn('private-state', str(failure.exception))
            self.assertIsNone(self.drive.account())
            self.assertEqual(list(self.drive.runtime.iterdir()), [])

    def test_signed_in_photo_uses_google_only_and_receives_no_credentials(self):
        config = {'fusion': {'token': json.dumps({'access_token': 'test-access'})}}
        image = io.BytesIO()
        Image.new('RGB', (240, 180)).save(image, 'JPEG')
        about = lambda url: io.BytesIO(json.dumps({'user': {'displayName': 'Drive User', 'photoLink': url}}).encode())
        with patch.object(gd.urllib.request, 'build_opener') as build:
            network = build.return_value
            photo = 'https://lh3.googleusercontent.com/example'
            network.open.side_effect = [about(photo), io.BytesIO(image.getvalue())]
            self.assertEqual(gd.profile_info(config, self.root), 'Drive User')
            calls = network.open.call_args_list
            self.assertEqual(calls[0].args[0].get_header('Authorization'), 'Bearer test-access')
            self.assertEqual(calls[1].args, (photo,))
            with Image.open(self.root / 'avatar.png') as avatar:
                self.assertEqual(avatar.size, (128, 96))
            network.open.reset_mock()
            network.open.side_effect = [about('https://example.org/untrusted')]
            self.assertEqual(gd.profile_info(config, self.root), 'Drive User')
            network.open.assert_called_once()

    @unittest.skipUnless(os.environ.get('FUSION_TEST_DRIVE_FUSE'), 'explicit local FUSE smoke test')
    def test_mount_copy_busy_logout_and_session_fallback(self):
        # rclone serves a disposable local directory. Only OAuth consent and the
        # Google profile response are substituted. Encryption and FUSE are real.
        remote = self.root / 'fixture'
        remote.mkdir()
        rclone = shutil.which('rclone')
        self.assertTrue(rclone)
        actual_run = gd.run
        keys = {}

        def run(args, **kwargs):
            if 'update' in args:
                self.assertNotIn('RCLONE_CONFIG_PASS', kwargs['env'])
                args = [*args[:args.index('config')], 'config', 'create', 'fusion', 'alias', 'remote=' + str(remote)]
            code, output = actual_run(args, **kwargs)
            if 'dump' in args:
                record = json.loads(output)
                record['fusion']['token'] = json.dumps({'refresh_token': 'test-refresh'})
                output = json.dumps(record).encode()
            return code, output

        def wallet(action, identity, key=None):
            if action == 'store':
                if not persistent:
                    return False, b''
                keys[identity] = key
            if action == 'clear':
                del keys[identity]
            return True, keys.get(identity, b'')

        for persistent in (True, False):
            with self.subTest(persistent=persistent), patch.object(gd, 'run', run), patch.object(gd, 'keyring', wallet), \
                    patch.object(gd, 'google_client', return_value=TEST_CLIENT) as registration, patch.object(gd, 'profile_info', return_value='Fixture User'):
                if persistent:
                    label = 'Personal Drive'
                    registration.side_effect = AssertionError('A personal app must use the supplied credentials')
                    path = Path(self.drive.open(TEST_CLIENT, label)['path'])
                else:
                    label = ''
                    path = Path(self.drive.open()['path'])
                    registration.assert_called_once_with()
                try:
                    registration.side_effect = AssertionError('Reopening a saved account must use its original registration')
                    folder, identity = self.drive.account()
                    self.assertEqual(folder, self.drive.saved if persistent else self.drive.session)
                    encrypted = (folder / 'rclone.conf').read_bytes()
                    self.assertIn(b'RCLONE_ENCRYPT_V0', encrypted)
                    self.assertNotIn(TEST_CLIENT['client_secret'].encode(), encrypted)
                    self.assertEqual(json.loads((folder / 'profile.json').read_text()),
                                     {'id': identity, 'name': 'Fixture User', 'app_name': label})
                    self.assertFalse((self.drive.saved / 'session.key').exists())
                    self.assertEqual(gd.device_at(path), ('fuse.rclone', 'fusion-drive-' + identity))
                    self.assertEqual(gd.Drive().open()['path'], str(path))
                    (path / 'sample.txt').write_bytes(b'contents')
                    self.assertEqual((remote / 'sample.txt').read_bytes(), b'contents')
                    self.assertEqual((path / 'sample.txt').read_bytes(), b'contents')
                    self.drive.unmount(path, identity)
                    self.assertEqual(path.stat().st_mode & 0o777, 0o500)
                    self.assertEqual(gd.Drive().open()['path'], str(path))
                    with (path / 'sample.txt').open('rb'), self.assertRaisesRegex(gd.DriveError, 'Drive is in use'):
                        self.drive.logout()
                    self.assertIsNotNone(self.drive.account())
                    qt_test = os.environ.get('FUSION_TEST_DRIVE_QT')
                    if qt_test and persistent:
                        subprocess.run([qt_test, 'googleDriveTransferRoundTrip'], check=True, timeout=45,
                                       env=dict(os.environ, QT_QPA_PLATFORM='offscreen', QT_QPA_PLATFORMTHEME='',
                                                FUSION_TEST_GOOGLE_DRIVE_MOUNT=str(path)))
                finally:
                    self.drive.logout()
                self.assertFalse(path.exists())
                self.assertFalse(keys)
                self.assertIsNone(self.drive.account())
                self.assertIsNone(gd.device_at(path))
                self.assertEqual((remote / 'sample.txt').read_bytes(), b'contents')


if __name__ == '__main__':
    unittest.main()
