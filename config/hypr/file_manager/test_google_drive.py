"""Isolated Drive lifecycle tests. No test authenticates with a Google account."""
import io
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

from PIL import Image
import google_drive as gd
from google_drive_progress import MountConnection, UploadProgress, file_token, mount_token
from google_drive_cancel import CancelError, cancel_pending


TEST_CLIENT = {'client_id': 'fixture.apps.googleusercontent.com', 'client_secret': 'fixture-value'}


class UploadProgressTests(unittest.TestCase):
    def test_acknowledged_cancellations_do_not_become_unconfirmed(self):
        feed = UploadProgress()
        vfs = {'fs': 'fusion:', 'diskCache': {}}
        queued = dict(name='one', size=12, id=5, tries=0, uploading=False)
        other = dict(queued, id=6, name='two')
        receipt = dict(name='one', id=5, version='v1', time=2, state='canceled', recovered='/saved/one')
        feed.snapshot(vfs, [queued, other], [], [], 1)
        update = feed.snapshot(vfs, [queued, other], [], [], 2, [receipt])
        self.assertEqual([r['id'] for r in update['rows']], [6])
        self.assertEqual(update['last'], receipt)
        history = [dict(name='one', dstFs='fusion:', what='transferring', bytes=2, size=12,
                        started_at='a', completed_at='b', error='context canceled')]
        update = feed.snapshot(vfs, [other], [], history, 7, [receipt])
        self.assertEqual(update['confirming'], '')
        self.assertEqual(update['last'], receipt)
        update = feed.snapshot(vfs, [dict(queued, id=7)], [], history, 8, [receipt])
        self.assertEqual(update['rows'][0]['id'], 7)
        history.append(dict(history[0], bytes=12, started_at='c', completed_at='d', error=''))
        self.assertEqual(feed.snapshot(vfs, [], [], history, 9, [receipt])['last']['state'], 'complete')

    def test_queue_bytes_come_from_uploads_and_completion_requires_a_receipt(self):
        feed = UploadProgress()
        vfs = {'fs': 'fusion:', 'diskCache': {}}
        name = 'folder/report.txt'
        queue = {'id': 1, 'name': name, 'size': 100, 'tries': 0, 'uploading': False}
        upload = {'dstFs': 'fusion:', 'name': name, 'size': 100, 'bytes': 42, 'speedAvg': 10}
        download = dict(upload, dstFs='/tmp/cache', bytes=96)
        old = dict(upload, checked=False, what='transferring', started_at='1', completed_at='2', error='')
        receipt = dict(old, started_at='3', completed_at='4', bytes=100)
        def tick(t, queued=(), active=(), history=(old,)):
            return feed.snapshot(vfs, queued, active, history, t)
        self.assertFalse(tick(0)['recent'])
        self.assertEqual(tick(1, [queue])['rows'][0]['state'], 'waiting')
        queue['uploading'] = True
        item = tick(2, [queue], [upload, download])['rows'][0]
        self.assertEqual((item['bytes'], item['speed'], item['state']), (42, 10, 'uploading'))
        next_sample = tick(2.5, [queue], [dict(upload, bytes=52, speedAvg=0)])['rows'][0]
        self.assertGreater(next_sample['speed'], 0)
        self.assertEqual(tick(3, [queue], [dict(upload, bytes=100)])['rows'][0]['state'], 'finalizing')
        self.assertEqual(tick(4)['confirming'], name)
        self.assertFalse(tick(5, history=[old, dict(receipt, dstFs='/tmp/cache')])['recent'])
        complete = tick(6, history=[old, receipt])
        self.assertEqual((complete['last']['state'], complete['last']['bytes']), ('complete', 100))
        self.assertTrue(complete['recent'])
        self.assertFalse(tick(14, history=[old, receipt])['recent'])
        # A very small file can finish entirely between two polls.
        fast = dict(receipt, name='empty', size=0, bytes=0, started_at='5', completed_at='6')
        self.assertEqual(tick(15, history=[old, receipt, fast])['last']['name'], 'empty')

    def test_overlapping_snapshots_retries_and_missing_or_failed_uploads(self):
        feed = UploadProgress()
        vfs = {'fs': 'fusion:', 'diskCache': {}}
        file = {'id': 1, 'name': 'one', 'size': 10, 'tries': 0, 'uploading': True}
        waiting = dict(file, id=2, name='two', uploading=False)
        def tick(t, queue, history=()):
            return feed.snapshot(vfs, queue, [], history, t)
        receipt = {'name': 'one', 'dstFs': 'fusion:', 'size': 10, 'bytes': 10, 'checked': False,
                   'what': 'transferring', 'started_at': 'a', 'completed_at': 'b', 'error': 'context canceled'}
        tick(0, [file, waiting])
        self.assertEqual(tick(1, [file, waiting], [receipt])['last']['state'], 'canceled')
        retry = dict(file, tries=1, uploading=False)
        self.assertEqual(tick(2, [waiting, retry], [receipt])['rows'][0]['state'], 'retrying')
        success = dict(receipt, started_at='c', completed_at='d', error='')
        tick(3, [dict(retry, uploading=True), waiting], [receipt, success])
        update = tick(4, [waiting], [receipt, success])
        self.assertEqual((update['confirming'], update['last']['state']), ('', 'complete'))
        self.assertEqual(tick(5, [], [receipt, success])['confirming'], 'two')
        update = tick(9, [], [receipt, success])
        self.assertEqual((update['last']['name'], update['last']['state']), ('two', 'unconfirmed'))
        denied = dict(receipt, started_at='e', completed_at='f', error='permission denied')
        self.assertEqual(tick(10, [], [receipt, success, denied])['last']['state'], 'failed')


class DriveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        runtime = self.root / 'runtime'
        runtime.mkdir(mode=0o700)
        env = patch.dict(os.environ, XDG_RUNTIME_DIR=str(runtime), XDG_CONFIG_HOME=str(self.root / 'config'),
                         XDG_DATA_HOME=str(self.root / 'data'), XDG_CACHE_HOME=str(self.root / 'cache'))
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

    def test_private_and_viewer_links_only_change_anyone_grants(self):
        from google_drive_sharing import DriveSharing, SharingError
        sharing = DriveSharing('fixture', 'file-id')
        public = []
        grants = [dict(id='owner', type='user', role='owner'), dict(id='team', type='group', role='writer')]
        calls = []
        def request(suffix='', method='GET', data=None, **params):
            if not suffix:
                return {'capabilities': {'canShare': True}, 'resourceKey': 'fixture-key'}
            if method == 'GET':
                return {'permissions': grants, 'nextPageToken': 'two'} if 'pageToken' not in params else {'permissions': public}
            calls.append((method, suffix, data))
            if method == 'POST':
                public.append(dict(id='anyoneWithLink', **data))
            elif method == 'PATCH':
                public[0].update(data)
            elif method == 'DELETE':
                public.clear()
            return {}
        with patch.object(sharing, 'request', side_effect=request):
            self.assertEqual(sharing.apply('link')['url'], 'https://drive.google.com/open?id=file-id&resourcekey=fixture-key')
            self.assertEqual(public[0]['role'], 'reader')
            self.assertIs(public[0]['allowFileDiscovery'], False)
            sharing.apply('link')
            self.assertEqual(len(calls), 1)
            public[0].update(role='writer', allowFileDiscovery=True)
            sharing.apply('link')
            self.assertEqual(calls[-1][0], 'PATCH')
            public[0]['permissionDetails'] = [{'inherited': True}]
            with self.assertRaisesRegex(SharingError, 'inherits'):
                sharing.apply('private')
            public[0].pop('permissionDetails')
            self.assertEqual(sharing.apply('private'), {'access': 'private'})
            sharing.apply('private')
            self.assertEqual([c[:2] for c in calls], [('POST','/permissions'), ('PATCH','/permissions/anyoneWithLink'),
                                                     ('DELETE','/permissions/anyoneWithLink')])
            self.assertEqual([p['id'] for p in grants], ['owner', 'team'])

    def test_sharing_resolves_one_item_in_the_connected_mount(self):
        identity = 'a' * 32
        folder = self.drive.session
        folder.mkdir(); (folder/'session.key').write_bytes(b'fixture')
        (folder/'profile.json').write_text(json.dumps({'id': identity}))
        path = self.drive.mount_path(identity)
        selection = dict(access='private', path=str(path/'Folder'/'A #1.txt'))
        def rows(*names):
            return (0, json.dumps([dict(Name=n, ID='item-'+str(i)) for i, n in enumerate(names)]).encode())
        with patch.object(gd, 'device_at', return_value=('fuse.rclone', 'fusion-drive-' + identity)), patch.object(gd, 'run') as provider, patch.object(gd, 'DriveSharing') as api:
            for invalid in (path, path.parent/'another', path/'..'/'elsewhere'):
                with self.subTest(path=invalid), self.assertRaises(gd.DriveError):
                    self.drive.share(dict(selection, path=str(invalid)))
            provider.assert_not_called()
            provider.side_effect = [rows('Folder', 'Folder')]
            with self.assertRaisesRegex(gd.DriveError, 'distinct names'):
                self.drive.share(selection)
            provider.side_effect = [rows('Folder'), rows('Other', 'A #1.txt'), (0, b'{"fusion":{"token":"{\\"access_token\\":\\"fixture\\"}"}}')]
            self.drive.share(selection)
            api.assert_called_once_with('fixture', 'item-1')
            api.return_value.apply.assert_called_once_with('private')

    def test_offline_logout_preserves_unsynced_files_and_account(self):
        identity = 'a' * 32
        self.drive.saved.mkdir()
        (self.drive.saved/'profile.json').write_text(json.dumps({'id': identity}))
        meta = self.drive.cache_path(identity)/'vfsMeta'/'fusion'/'folder'
        meta.mkdir(parents=True)
        (meta/'picture.jpg').write_text('{"Dirty": true}')
        with self.assertRaisesRegex(gd.DriveError, 'uploads to finish'):
            self.drive.logout()
        self.assertTrue(self.drive.saved.exists())
        self.assertTrue((meta/'picture.jpg').is_file())

    def test_crashed_daemon_socket_is_recovered_without_removing_other_files(self):
        path = self.drive.control_socket()
        with socket.socket(socket.AF_UNIX) as old:
            old.bind(str(path))
            old.listen()
            self.assertTrue(self.drive.control_running())
        self.assertTrue(path.is_socket())
        self.assertFalse(self.drive.control_running())
        self.drive.release_old_control()
        self.assertFalse(path.exists())
        path.write_text('preserve this file')
        with self.assertRaisesRegex(gd.DriveError, 'Another file'):
            self.drive.release_old_control()
        self.assertEqual(path.read_text(), 'preserve this file')

    @unittest.skipUnless(os.environ.get('FUSION_TEST_DRIVE_FUSE'), 'explicit local FUSE smoke test')
    def test_cancel_one_upload_on_a_real_mount(self):
        remote = self.root/'remote'
        remote.mkdir()
        identity = 'a' * 32
        self.drive.saved.mkdir()
        (self.drive.saved/'profile.json').write_text(json.dumps(dict(id=identity, name='Fixture')))
        config = self.drive.saved/'rclone.conf'
        config.write_text(f'[fusion]\ntype = alias\nremote = {remote}\n')
        mount = self.drive.mount_path(identity)
        mount.mkdir(parents=True)
        cache = self.drive.cache_path(identity)
        sock = self.drive.control_socket()
        recovery = self.root/'downloads'
        (self.root/'config/user-dirs.dirs').write_text(f'XDG_DOWNLOAD_DIR="{recovery}"\n')
        (remote/'existing').write_bytes(b'original version')
        cmd = [self.drive.rclone, 'mount', 'fusion:', str(mount), '--config', str(config), '--daemon',
               '--rc', '--rc-addr', f'unix://{sock}', '--cache-dir', str(cache), '--vfs-cache-mode', 'writes',
               '--vfs-write-back', '2s', '--bwlimit', '1M', '--transfers', '1', '--disable', 'Copy',
               '--devname', f'fusion-drive-{identity}']

        def start():
            subprocess.run(cmd, check=True, timeout=20)

        def stop():
            if gd.device_at(mount):
                subprocess.run(['fusermount3', '-u', str(mount)], check=True)

        def read(method):
            with closing(MountConnection(str(sock))) as client:
                return client.read_stats(method)

        def rows():
            return read('vfs/queue')['queue'] or []

        def wait(check):
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                result = check()
                if result:
                    return result
                time.sleep(.05)
            self.fail('Timed out waiting for the isolated Drive mount')

        def write(name):
            with (mount/name).open('wb') as stream:
                stream.truncate(24 * 1024 * 1024)
                stream.write(b'pending')

        def target(name, active):
            row = wait(lambda: next((r for r in rows() if r['name'] == name and r['uploading'] == active), None))
            data = Path(read('vfs/stats')['diskCache']['path'])/name
            return dict(name=name, id=row['id'], version=file_token(data.stat()), mount=mount_token(sock))

        def cancel(request):
            return cancel_pending(sock, mount, cache, request, recovery)

        start()
        self.addCleanup(stop)
        write('existing')
        current = target('existing', True)
        write('waiting')
        waiting = target('waiting', False)
        for invalid in (dict(waiting, id=999), dict(waiting, mount='old mount'), dict(waiting, version='old file')):
            with self.assertRaises(CancelError):
                cancel(invalid)
        self.assertTrue((mount/'waiting').exists())
        (mount/'unrelated').write_bytes(b'keep me')
        saved = Path(cancel(waiting)['recovered'])
        self.assertEqual(saved.stat().st_size, 24 * 1024 * 1024)
        with saved.open('rb') as stream:
            self.assertEqual(stream.read(7), b'pending')
        self.assertFalse((mount/'waiting').exists())
        self.assertTrue(cancel(current)['canceled'])
        wait(lambda: not rows() and (remote/'unrelated').exists())
        self.assertFalse((remote/'waiting').exists())
        self.assertEqual((remote/'existing').read_bytes(), b'original version')
        self.assertEqual((mount/'existing').read_bytes(), b'original version')
        self.assertEqual((remote/'unrelated').read_bytes(), b'keep me')
        (mount/'waiting').write_bytes(b'finished')
        wait(lambda: (remote/'waiting').exists() and not rows())
        with self.assertRaises(CancelError):
            cancel(waiting)
        stop()
        wait(lambda: not self.drive.control_running())
        start()
        self.assertFalse(rows())
        self.assertEqual((mount/'waiting').read_bytes(), b'finished')
        self.assertEqual((mount/'existing').read_bytes(), b'original version')
        qt = os.environ.get('FUSION_TEST_DRIVE_QT')
        if qt:
            subprocess.run([qt, 'googleDriveCancelControls'], check=True, timeout=45,
                           env=dict(os.environ, QT_QPA_PLATFORM='offscreen', QT_QPA_PLATFORMTHEME='',
                                    FUSION_TEST_GOOGLE_DRIVE_MOUNT=str(mount), FUSION_TEST_GOOGLE_DRIVE_BACKEND=str(remote)))

    @unittest.skipUnless(os.environ.get('FUSION_TEST_DRIVE_FUSE'), 'explicit local FUSE smoke test')
    def test_mount_copy_busy_logout_and_session_fallback(self):
        # rclone serves a disposable local directory. Only OAuth consent and the
        # Google profile response are substituted. Encryption and FUSE are real.
        remote = self.root / 'fixture'
        remote.mkdir()
        (remote/'already.txt').write_text('existing file')
        rclone = shutil.which('rclone')
        self.assertTrue(rclone)
        actual_run = gd.run
        keys = {}
        legacy = True

        def run(args, **kwargs):
            nonlocal legacy
            if 'update' in args:
                self.assertNotIn('RCLONE_CONFIG_PASS', kwargs['env'])
                args = [*args[:args.index('config')], 'config', 'create', 'fusion', 'alias', 'remote=' + str(remote)]
            if 'mount' in args and legacy:
                legacy = False
                args = list(args)
                args[args.index('--vfs-cache-mode') + 1] = 'off'
                args.remove('--rc')
                for option in ('--rc-addr', '--cache-dir', '--vfs-write-back'):
                    index = args.index(option)
                    del args[index:index+2]
            if 'mount' in args and persistent and os.environ.get('FUSION_TEST_DRIVE_QT'):
                args = [*args, '--bwlimit', '32M']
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
                    if persistent:
                        self.assertFalse(self.drive.control_socket().is_socket())
                        with (path/'already.txt').open('rb'), self.assertRaisesRegex(gd.DriveError, 'Drive is in use'):
                            self.drive.prepare_upload(str(path))
                        self.assertEqual(self.drive.prepare_upload(str(path))['path'], str(path))
                        self.assertTrue(self.drive.control_socket().is_socket())
                    self.assertEqual(gd.Drive().open()['path'], str(path))
                    (remote/'sample.txt').unlink(missing_ok=True)
                    (path / 'sample.txt').write_bytes(b'contents')
                    self.assertEqual((path / 'sample.txt').read_bytes(), b'contents')
                    deadline = time.monotonic() + 12
                    while time.monotonic() < deadline:
                        cache = self.drive.upload_status()
                        if not cache['uploadsInProgress'] and not cache['uploadsQueued'] and (remote/'sample.txt').exists():
                            break
                        time.sleep(.1)
                    self.assertEqual((remote / 'sample.txt').read_bytes(), b'contents')
                    self.drive.unmount(path, identity)
                    self.assertEqual(path.stat().st_mode & 0o777, 0o500)
                    self.assertEqual(gd.Drive().open()['path'], str(path))
                    with (path / 'sample.txt').open('rb'), self.assertRaisesRegex(gd.DriveError, 'Drive is in use'):
                        self.drive.logout()
                    self.assertIsNotNone(self.drive.account())
                    if persistent:
                        daemons = []
                        for command in Path('/proc').glob('[0-9]*/cmdline'):
                            try:
                                args = command.read_bytes().split(b'\0')
                            except OSError:
                                continue
                            if b'mount' in args and os.fsencode(path) in args and os.fsencode('fusion-drive-' + identity) in args:
                                daemons.append(int(command.parent.name))
                        self.assertEqual(len(daemons), 1)
                        os.kill(daemons[0], signal.SIGKILL)
                        deadline = time.monotonic() + 4
                        while self.drive.control_running() and time.monotonic() < deadline:
                            time.sleep(.025)
                        self.assertEqual(self.drive.prepare_upload(str(path))['path'], str(path))
                        self.assertEqual((path/'sample.txt').read_bytes(), b'contents')
                    qt_test = os.environ.get('FUSION_TEST_DRIVE_QT')
                    if qt_test and persistent:
                        subprocess.run([qt_test, 'googleDriveTransferRoundTrip'], check=True, timeout=80,
                                       env=dict(os.environ, QT_QPA_PLATFORM='offscreen', QT_QPA_PLATFORMTHEME='',
                                                FUSION_TEST_GOOGLE_DRIVE_MOUNT=str(path), FUSION_TEST_GOOGLE_DRIVE_BACKEND=str(remote)))
                finally:
                    self.drive.logout()
                self.assertFalse(path.exists())
                self.assertFalse(keys)
                self.assertIsNone(self.drive.account())
                self.assertIsNone(gd.device_at(path))
                self.assertEqual((remote / 'sample.txt').read_bytes(), b'contents')


if __name__ == '__main__':
    unittest.main()
