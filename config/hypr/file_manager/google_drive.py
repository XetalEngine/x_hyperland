#!/usr/bin/env python3
"""Private Google Drive account and FUSE mount used by the Network view."""
import configparser
import contextlib
import errno
import fcntl
import io
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time
import urllib.request
from urllib.parse import urlsplit
from uuid import uuid4
from google_drive_sharing import DriveSharing, NoRedirect, SharingError


class DriveError(Exception):
    pass


class MissingTools(DriveError):
    pass


class RegistrationUnavailable(DriveError):
    pass


CLIENT_FILES = (Path('/etc/hyperfusion/google-drive-client.json'),
                Path(__file__).with_name('google-drive-client.json'))


def install_tools():
    managers = {
        '/usr/bin/pacman': ['-S', '--needed', '--noconfirm'],
        '/usr/bin/dnf': ['install', '-y'],
        '/usr/bin/apt-get': ['install', '-y'],
    }
    for manager, args in managers.items():
        if Path(manager).is_file() and Path('/usr/bin/pkexec').is_file():
            code, _ = run(['/usr/bin/pkexec', manager, *args, 'rclone', 'fuse3'], timeout=None)
            if code:
                raise DriveError('Drive support was not installed. Retry or install rclone and fuse3 in your package manager.')
            return {'installed': True}
    raise DriveError('Install rclone and fuse3 using your distribution’s package manager, then reopen My Google Drive.')


def private_dir(path):
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise DriveError('Google Drive needs a private folder owned by your desktop account.')
    return path


def run(args, *, env=None, data=None, timeout=30, capture=None):
    """Never forward provider output. It can contain OAuth tokens or callback URLs."""
    process = subprocess.Popen(args, env=env, stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE if capture == 'stdout' else subprocess.DEVNULL,
                               stderr=subprocess.PIPE if capture == 'stderr' else subprocess.DEVNULL)
    try:
        output, errors = process.communicate(data, timeout=timeout)
        return process.returncode, (errors if capture == 'stderr' else output) or b''
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()


def client_credentials(app):
    if not isinstance(app, dict):
        raise DriveError('Enter the client ID and client secret from a Google Desktop app.')
    client_id = app.get('client_id')
    secret = app.get('client_secret')
    if (not isinstance(client_id, str) or len(client_id) > 512 or
            not re.fullmatch(r'[A-Za-z0-9_-]+\.apps\.googleusercontent\.com', client_id.strip())):
        raise DriveError('Enter the full OAuth client ID ending in .apps.googleusercontent.com.')
    if not isinstance(secret, str) or not re.fullmatch(r'[!-~]{1,1024}', secret.strip()):
        raise DriveError('Enter the client secret shown for your Desktop app in Google Cloud.')
    return {'client_id': client_id.strip(), 'client_secret': secret.strip()}


def personal_client(stream):
    # Read a single bounded request on the private helper pipe. Only these two
    # validated settings go into rclone's config, which fixes the OAuth endpoints.
    raw = stream.read(8193)
    try:
        if len(raw) > 8192:
            raise ValueError
        data = json.loads(raw)
    except (ValueError, RecursionError):
        raise DriveError('Could not read the Google app details. Enter them again.') from None
    registration = client_credentials(data)
    name = data.get('app_name', '')
    if not isinstance(name, str) or len(name) > 120:
        raise DriveError('Use an app name of up to 120 characters.')
    return registration, ' '.join(name.split())


def google_client():
    # A distributor can deploy one desktop registration for everyone.
    for path in CLIENT_FILES:
        try:
            app = json.loads(path.read_text(encoding='utf-8'))['installed']
            return client_credentials(app)
        except FileNotFoundError:
            continue
        except (DriveError, ValueError, KeyError, TypeError, OSError):
            raise RegistrationUnavailable('Set up your own Google app to connect this Drive.') from None
    raise RegistrationUnavailable('Set up your own Google app to connect this Drive.')


def keyring(action, identity, key=None):
    tool = shutil.which('secret-tool')
    if not tool:
        return False, b''
    args = [tool, action]
    if action == 'store':
        args.append('--label=Fusion Files · My Google Drive')
    args += ['application', 'hyperfusion-files', 'service', 'google-drive', 'account', identity]
    try:
        code, value = run(args, data=key, capture='stdout' if action == 'lookup' else None, timeout=45)
        return code == 0, value.strip()
    except (OSError, subprocess.TimeoutExpired):
        return False, b''


def profile_info(config, folder):
    """Profile art is optional. Only the fixed Google API endpoint gets a bearer token."""
    name = ''
    opener = urllib.request.build_opener(NoRedirect())
    try:
        token = json.loads(config['fusion']['token'])['access_token']
        request = urllib.request.Request(
            'https://www.googleapis.com/drive/v3/about?fields=user(displayName,photoLink)',
            headers={'Authorization': 'Bearer ' + token})
        with opener.open(request, timeout=4) as response:
            user = json.loads(response.read(16384))['user']
        name = ' '.join(str(user.get('displayName', '')).split())[:120]
        url = user.get('photoLink', '')
        parsed = urlsplit(url)
        if (parsed.scheme == 'https' and parsed.hostname and not parsed.username and not parsed.password
                and parsed.port in (None, 443) and parsed.hostname.endswith(('.googleusercontent.com', '.ggpht.com'))):
            from PIL import Image
            with opener.open(url, timeout=4) as response:
                image = response.read(1024 * 1024 + 1)
            if len(image) <= 1024 * 1024:
                with Image.open(io.BytesIO(image), formats=('JPEG', 'PNG', 'WEBP')) as photo:
                    if max(photo.size) <= 2048:
                        photo.thumbnail((128, 128))
                        photo.convert('RGBA').save(folder / 'avatar.png', format='PNG')
    except Exception:
        # Artwork is optional, including unsupported or oversized image data.
        pass
    return name


def device_at(path):
    def unescape(value):
        return re.sub(r'\\([0-7]{3})', lambda m: chr(int(m[1], 8)), value)
    for line in Path('/proc/self/mountinfo').read_text().splitlines():
        left, right = line.split(' - ', 1)
        if unescape(left.split()[4]) == str(path):
            return tuple(right.split()[:2])
    return None


class Drive:
    def __init__(self):
        self.base = private_dir(Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config') / 'hyperfusion/google-drive')
        runtime = os.environ.get('XDG_RUNTIME_DIR') or f'/run/user/{os.getuid()}'
        self.runtime = private_dir(private_dir(Path(runtime)) / 'hyperfusion-google-drive')
        self.saved = self.base / 'account'
        self.session = self.runtime / 'session-account'
        fallback = Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share') / 'hyperfusion/google-drive/bin/rclone'
        self.rclone = shutil.which('rclone') or (str(fallback) if os.access(fallback, os.X_OK) else None)

    @contextlib.contextmanager
    def lock(self):
        with (self.runtime / 'action.lock').open('a') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise DriveError('A Google Drive action is already in progress in another Files window.') from None
            yield

    def account(self):
        for folder in (self.saved, self.session):
            if folder.exists():
                profile = json.loads((folder / 'profile.json').read_text())
                identity = profile['id']
                if not isinstance(identity, str) or not re.fullmatch('[a-f0-9]{32}', identity):
                    raise DriveError('The saved Google Drive account record could not be read.')
                return folder, identity
        return None

    def environment(self, key=None):
        # Isolate this remote from personal rclone remotes, debug logs and overrides.
        env = {k: v for k, v in os.environ.items() if not k.startswith('RCLONE_')}
        env['RCLONE_ASK_PASSWORD'] = 'false'
        if key is not None:
            env['RCLONE_CONFIG_PASS'] = key.decode()
        return env

    def connect(self, registration, app_name=''):
        identity = uuid4().hex
        key = secrets.token_urlsafe(48).encode()
        with tempfile.TemporaryDirectory(dir=self.runtime) as work:
            staging = Path(work)
            config = staging / 'rclone.conf'
            initial = configparser.ConfigParser(interpolation=None)
            initial['fusion'] = {'type': 'drive', **registration}
            with config.open('x') as stream:
                initial.write(stream)
            # A browser launched by rclone inherits its environment. Supply the
            # encryption key through a private, temporary password command instead.
            with tempfile.NamedTemporaryFile(dir=staging) as unlock:
                unlock.write(key)
                unlock.flush()
                quoted = '"' + unlock.name.replace('"', '""') + '"'
                provider = [self.rclone, '--config', str(config), '--password-command', '/usr/bin/cat ' + quoted]
                env = self.environment()
                rc, _ = run([*provider, 'config', 'encryption', 'set'], env=env)
                if rc:
                    raise DriveError('Could not protect the Google Drive sign-in on this computer.')
                try:
                    rc, diagnostic = run([*provider, 'config', 'update', 'fusion', 'scope=drive',
                                          'config_is_local=true', 'config_change_team_drive=false'],
                                         env=env, timeout=300, capture='stderr')
                except subprocess.TimeoutExpired:
                    raise DriveError('Google did not return a sign-in result to Fusion Files. If Google shows a sign-in '
                                     'rate limit, try again later or open Drive on the web.') from None
                if rc:
                    if b'rate_limit_exceeded' in diagnostic:
                        raise DriveError('Google has temporarily limited new sign-ins for this app. Open Drive on the web '
                                         'or try signing in again later.')
                    if b'invalid_client' in diagnostic or b'deleted_client' in diagnostic:
                        raise DriveError('Google could not verify this app. Check the Desktop app client ID and client secret in Google Cloud.')
                    if b'access_denied' in diagnostic:
                        raise DriveError('Google did not grant access. If your app is in Testing, add the Google account you are using '
                                         'under Audience → Test users, then connect again.')
                    raise DriveError('Google sign-in did not finish. Check the message in your browser.')
            rc, result = run([self.rclone, '--config', str(config), 'config', 'dump'],
                             env=self.environment(key), capture='stdout')
            content = json.loads(result) if not rc else {}
            if not json.loads(content.get('fusion', {}).get('token', '{}')).get('refresh_token'):
                raise DriveError('Google did not grant offline Drive access. Sign in again and allow access to your Drive.')
            name = profile_info(content, staging)
            (staging / 'profile.json').write_text(json.dumps({'id': identity, 'name': name, 'app_name': app_name}))
            # Only the encrypted account file is copied to persistent storage.
            stored, _ = keyring('store', identity, key)
            if stored:
                try:
                    with tempfile.TemporaryDirectory(dir=self.base) as tmp:
                        candidate = Path(tmp) / 'account'
                        candidate.mkdir(mode=0o700)
                        for filename in ('rclone.conf', 'profile.json', 'avatar.png'):
                            if (staging / filename).is_file():
                                shutil.copy2(staging / filename, candidate / filename)
                        candidate.rename(self.saved)
                except BaseException:
                    keyring('clear', identity)
                    raise
                return self.saved, identity, key
            (staging / 'session.key').write_bytes(key)
            staging.rename(self.session)
            return self.session, identity, key

    def mount_path(self, identity):
        return self.runtime / identity / 'My Google Drive'

    def prepare_upload(self, destination):
        account = self.account()
        path = Path(destination)
        if not account or not path.is_relative_to(self.mount_path(account[1])) or '..' in path.parts:
            raise DriveError('Connect My Google Drive before uploading to this folder.')
        return self.open()

    def share(self, selection):
        account = self.account()
        if not account:
            raise DriveError('Connect My Google Drive before sharing an item.')
        folder, identity = account
        mount = self.mount_path(identity)
        path = Path(selection.get('path', ''))
        access = selection.get('access')
        if (access not in ('link', 'private') or not path.is_relative_to(mount) or path == mount
                or '..' in path.parts or device_at(mount) != ('fuse.rclone', 'fusion-drive-' + identity)):
            raise DriveError('Choose a file or folder inside your connected Google Drive.')
        provider = [self.rclone, '--config', str(folder/'rclone.conf')]
        env = self.environment(self.account_key(folder, identity))
        item_id = ''
        # Resolve displayed rclone names, including exported Google documents.
        # Drive permits duplicates. Never change an arbitrary same-named item.
        for part in path.relative_to(mount).parts:
            parent = ['--drive-root-folder-id', item_id] if item_id else []
            code, raw = run([*provider, 'lsjson', '--no-mimetype', '--no-modtime', *parent, 'fusion:'],
                            env=env, capture='stdout', timeout=30)
            if code:
                raise DriveError('Could not read this folder on Google Drive. Check your connection and try again.')
            matches = [entry for entry in json.loads(raw) if entry.get('Name') == part]
            if not matches:
                raise DriveError('This item is unavailable on Google Drive. Wait for its upload or refresh the folder.')
            if len(matches) != 1:
                raise DriveError('Multiple items have this name. Give them distinct names in Google Drive before sharing.')
            item_id = matches[0].get('ID', '')
            if not re.fullmatch(r'[A-Za-z0-9_-]+', item_id):
                raise DriveError('Open the original item in Google Drive to change sharing for this shortcut.')
        # The listing lets rclone refresh the token before this short API call.
        code, raw = run([*provider, 'config', 'dump'], env=env, capture='stdout')
        if code:
            raise DriveError('Could not unlock your Google Drive connection.')
        token = json.loads(json.loads(raw)['fusion']['token'])['access_token']
        return DriveSharing(token, item_id).apply(access)

    def account_key(self, folder, identity):
        key = (folder / 'session.key').read_bytes() if folder == self.session else keyring('lookup', identity)[1]
        if not key:
            raise DriveError('Unlock your desktop keyring to open My Google Drive.')
        return key

    def cache_path(self, identity):
        base = Path(os.environ.get('XDG_CACHE_HOME') or Path.home()/'.cache')
        return base/'hyperfusion/google-drive'/identity

    def control_socket(self):
        return self.runtime/'vfs.sock'

    def control_running(self):
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as probe:
            probe.settimeout(1)
            try:
                probe.connect(str(self.control_socket()))
            except (FileNotFoundError, ConnectionRefusedError):
                return False
        return True

    def release_old_control(self):
        # A crashed daemon can leave its socket inode behind. Only remove a
        # refused socket in our private directory after its mount is gone.
        path = self.control_socket()
        for _ in range(12):
            if not self.control_running():
                if path.is_socket():
                    path.unlink(missing_ok=True)
                elif path.exists() or path.is_symlink():
                    raise DriveError('Another file is using the Google Drive control socket.')
                return
            time.sleep(.1)
        raise DriveError('Drive is still disconnecting. Wait a moment and open My Google Drive again.')

    def upload_status(self):
        code, output = run([self.rclone, 'rc', '--unix-socket', str(self.control_socket()), 'vfs/stats'],
                           env=self.environment(), capture='stdout', timeout=8)
        cache = json.loads(output).get('diskCache') if not code else None
        if not isinstance(cache, dict) or 'uploadsQueued' not in cache or 'uploadsInProgress' not in cache:
            raise DriveError('Could not check pending uploads. Reopen My Google Drive and try again.')
        return cache

    def cancel_upload(self, request):
        from google_drive_cancel import CancelError, cancel_pending
        from PyQt6.QtCore import QStandardPaths
        account = self.account()
        if not isinstance(request, dict) or not account:
            raise DriveError('This Google Drive connection is no longer active.')
        mount = self.mount_path(account[1])
        if device_at(mount) != ('fuse.rclone', 'fusion-drive-' + account[1]):
            raise DriveError('This Google Drive connection is no longer active.')
        downloads = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation))
        recovery = downloads/'Canceled Google Drive uploads'
        if recovery.resolve().is_relative_to(self.runtime.resolve()):
            data_home = Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share')
            recovery = data_home/'hyperfusion/google-drive/Canceled Google Drive uploads'
        try:
            return cancel_pending(self.control_socket(), mount, self.cache_path(account[1]), request, recovery)
        except CancelError as error:
            raise DriveError(str(error)) from error
        except OSError as error:
            raise DriveError(f'Could not cancel the upload: {error.strerror or error}') from error

    def check_uploads(self, identity):
        # Offline recovery also matters after a crash. The daemon replays dirty
        # entries only when reopened with this account and this same cache.
        meta = self.cache_path(identity)/'vfsMeta'
        if meta.exists():
            for directory, _, files in os.walk(meta, onerror=self.cache_error):
                for name in files:
                    try:
                        record = json.loads((Path(directory)/name).read_bytes())
                    except (ValueError, OSError):
                        self.cache_error()
                    if not isinstance(record, dict) or record.get('Dirty') is not False:
                        self.cache_error()

    @staticmethod
    def cache_error(_error=None):
        raise DriveError('Drive still has local uploads to finish. Open My Google Drive and let it sync before logging out.')

    def unmount(self, path, identity):
        device = device_at(path)
        if device is None:
            return
        if device != ('fuse.rclone', 'fusion-drive-' + identity):
            raise DriveError('Another filesystem is using the Google Drive mount point.')
        if self.control_running():
            try:
                path.stat()
            except OSError as error:
                if error.errno != errno.ENOTCONN:
                    raise
            else:
                cache = self.upload_status()
                if any(cache.get(field) for field in ('uploadsInProgress', 'uploadsQueued', 'erroredFiles')):
                    self.cache_error()
        tool = shutil.which('fusermount3') or shutil.which('fusermount')
        if not tool or run([tool, '-u', '--', str(path)])[0] or device_at(path):
            raise DriveError('Drive is in use. Finish transfers and close open Drive files, then try again.')

    def open(self, registration=None, app_name=''):
        account = self.account()
        # Existing accounts refresh with the client already saved in their encrypted config.
        if account and registration is not None:
            raise DriveError('A Drive account is already connected. To switch accounts, log out from the Network tile first.')
        if not account and registration is None:
            registration = google_client()
        if not self.rclone or not (shutil.which('fusermount3') or shutil.which('fusermount')):
            raise MissingTools('My Google Drive needs rclone and FUSE. Install Drive support using your distribution’s signed packages?')
        try:
            os.close(os.open('/dev/fuse', os.O_RDWR | os.O_CLOEXEC))
        except OSError:
            raise DriveError('This desktop session needs access to /dev/fuse to open Drive as a disk.') from None
        if account:
            folder, identity = account
            key = None
        else:
            folder, identity, key = self.connect(registration, app_name)
        path = self.mount_path(identity)
        device = device_at(path)
        if device:
            if device != ('fuse.rclone', 'fusion-drive-' + identity):
                raise DriveError('Another filesystem is using the Google Drive mount point.')
            try:
                path.stat()
            except OSError as error:
                if error.errno != errno.ENOTCONN:
                    raise
            else:
                if self.control_running():
                    return {'path': str(path)}
            # An older mount streamed writes and cannot accept seeks or retry
            # failed uploads. Upgrade on open using a normal, busy-safe unmount.
            key = self.account_key(folder, identity)
            self.unmount(path, identity)
        if key is None:
            key = self.account_key(folder, identity)
        self.release_old_control()
        private_dir(path.parent)
        cache = self.cache_path(identity)
        private_dir(cache.parent)
        private_dir(cache)
        path.mkdir(mode=0o700, exist_ok=True)
        if path.is_symlink() or any(path.iterdir()):
            raise DriveError('The Google Drive mount folder is occupied.')
        path.chmod(0o700)
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            rc, _ = run([self.rclone, '--config', str(folder / 'rclone.conf'), 'mount', 'fusion:', str(path),
                         '--daemon', '--daemon-wait', '30s', '--vfs-cache-mode', 'writes', '--umask', '077',
                         '--cache-dir', str(cache), '--vfs-write-back', '1s',
                         '--rc', '--rc-addr', 'unix://' + str(self.control_socket()),
                         '--devname', 'fusion-drive-' + identity], env=self.environment(key), timeout=40)
            if rc or device_at(path) != ('fuse.rclone', 'fusion-drive-' + identity):
                raise DriveError('Drive could not be mounted. Check your connection and retry. If Google revoked access, log out and sign in again.')
        finally:
            # A disconnected mount must never accept uploads into an ordinary local directory.
            os.fchmod(fd, 0o500)
            os.close(fd)
        return {'path': str(path)}

    def logout(self):
        account = self.account()
        if account:
            folder, identity = account
            path = self.mount_path(identity)
            self.unmount(path, identity)
            self.check_uploads(identity)
            cache = self.cache_path(identity)
            if cache.exists():
                shutil.rmtree(cache)
            for stub in (path, path.parent):
                try:
                    stub.rmdir()
                except OSError as error:
                    if error.errno not in (errno.ENOENT, errno.ENOTEMPTY):
                        raise
            shutil.rmtree(folder)
            if folder == self.saved:
                # Erasing the encrypted token also forgets it when the keyring is locked.
                keyring('clear', identity)
        return {'loggedOut': True}


def main():
    os.umask(0o077)
    def cancelled(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, cancelled)
    try:
        drive = Drive()
        with drive.lock():
            if sys.argv[1:] == ['open']:
                result = drive.open()
            elif sys.argv[1:] == ['connect']:
                registration, app_name = personal_client(sys.stdin.buffer)
                result = drive.open(registration, app_name)
            elif sys.argv[1:] == ['install']:
                result = install_tools()
            elif sys.argv[1:] == ['logout']:
                result = drive.logout()
            elif sys.argv[1:] == ['share']:
                request = json.loads(sys.stdin.buffer.read(65537))
                if not isinstance(request, dict) or not isinstance(request.get('path'), str):
                    raise DriveError('Choose a file or folder inside your connected Google Drive.')
                result = drive.share(request)
            elif sys.argv[1:] == ['status']:
                cache = drive.upload_status()
                result = {field: cache.get(field, 0) for field in ('uploadsQueued', 'uploadsInProgress', 'erroredFiles', 'outOfSpace')}
            elif sys.argv[1:] == ['cancel-upload']:
                result = drive.cancel_upload(json.loads(sys.stdin.buffer.read(65537)))
            elif sys.argv[1:] == ['prepare-upload']:
                result = drive.prepare_upload(json.loads(sys.stdin.buffer.read(65537))['path'])
            else:
                return 2
    except RegistrationUnavailable as error:
        result = {'error': str(error), 'registrationUnavailable': True}
    except MissingTools as error:
        result = {'error': str(error), 'missingTools': True}
    except (DriveError, SharingError) as error:
        result = {'error': str(error)}
    except subprocess.TimeoutExpired:
        result = {'error': 'Google Drive timed out. Check your connection and try again.'}
    except KeyboardInterrupt:
        return 1
    except (OSError, ValueError, TypeError, KeyError):
        result = {'error': 'Fusion Files could not read or save its Google Drive connection. Check access to your account storage and try again.'}
    print(json.dumps(result), flush=True)
    return int('error' in result)


if __name__ == '__main__':
    sys.exit(main())
