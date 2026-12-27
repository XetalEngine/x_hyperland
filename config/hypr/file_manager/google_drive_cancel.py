"""Cancel one pending write to a Fusion-owned rclone mount."""
from contextlib import closing
import errno
import http.client
from itertools import count
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import stat
import struct
import tempfile
import time

from google_drive_progress import MountConnection, file_token, mount_token, relative_name


class CancelError(ValueError):
    pass


CHANGED = 'This upload finished or changed. Check Upload status for the current transfer.'


def keep_file(source, directory):
    """Reserve a recoverable local copy, including when a move consumed the source."""
    for number in count(1):
        name = source.name if number == 1 else f'{source.stem} ({number}){source.suffix}'
        destination = directory/name
        try:
            os.link(source, destination, follow_symlinks=False)
        except FileExistsError:
            continue
        except OSError as error:
            if error.errno not in (errno.EXDEV, errno.EPERM, errno.EOPNOTSUPP):
                raise
            try:
                saved = destination.open('xb')
            except FileExistsError:
                continue
            try:
                with saved, source.open('rb') as original:
                    shutil.copyfileobj(original, saved, 1024*1024)
                    saved.flush()
                    os.fsync(saved.fileno())
            except BaseException:
                destination.unlink()
                raise
        return destination


def cancel_pending(socket_path, mount, cache_root, request, recovery):
    name = request.get('name')
    if not relative_name(name) or type(request.get('id')) is not int:
        raise CancelError(CHANGED)
    token = request.get('mount')
    if mount_token(socket_path) != token:
        raise CancelError(CHANGED)
    with closing(MountConnection(str(socket_path))) as connection:
        def queued():
            queue = connection.read_stats('vfs/queue')['queue'] or []
            return next((row for row in queue if row['id'] == request['id'] and row['name'] == name), None)

        if not queued():
            raise CancelError(CHANGED)
        cache = connection.read_stats('vfs/stats')['diskCache']
        data = Path(cache['path'])/name
        meta = Path(cache['pathMeta'])/name
        path = mount/name
        if (not data.is_relative_to(cache_root/'vfs') or not meta.is_relative_to(cache_root/'vfsMeta')
                or any(p.resolve(strict=True) != p for p in (data, meta, path))):
            raise CancelError(CHANGED)
        original = data.lstat()
        if not stat.S_ISREG(original.st_mode) or file_token(original) != request.get('version'):
            raise CancelError(CHANGED)

        def metadata():
            # rclone rewrites this small JSON record in place.
            for _ in range(5):
                try:
                    return json.loads(meta.read_bytes())
                except ValueError:
                    time.sleep(.02)
            raise CancelError(CHANGED)

        info = metadata()
        if info.get('Dirty') is not True or not isinstance(info.get('Fingerprint'), str):
            raise CancelError(CHANGED)
        recovery.mkdir(mode=0o700, parents=True, exist_ok=True)
        receipts = socket_path.with_name('upload-cancellations')
        receipts.mkdir(mode=0o700, exist_ok=True)
        saved = None
        committed = False
        try:
            with open(os.open(path, os.O_RDWR | os.O_NOFOLLOW), 'r+b', buffering=0) as writer:
                pinned = os.fstat(writer.fileno())
                if (mount_token(socket_path) != token or not queued() or file_token(data.lstat()) != request['version']
                        or not os.path.samestat(pinned, path.lstat()) or pinned.st_size != original.st_size
                        or metadata().get('Dirty') is not True):
                    raise CancelError(CHANGED)
                # A same-byte write asks the VFS to join and cancel this file's
                # writeback. Holding the writer prevents a retry while we discard it.
                byte = writer.read(1)
                if byte:
                    os.pwrite(writer.fileno(), byte, 0)
                elif not info['Fingerprint']:
                    os.ftruncate(writer.fileno(), 0)
                os.fsync(writer.fileno())
                latest = metadata()
                remaining = queued()
                if (mount_token(socket_path) != token or not os.path.samestat(original, data.lstat())
                        or not os.path.samestat(pinned, path.lstat()) or latest.get('Dirty') is not True
                        or latest.get('Fingerprint') != info['Fingerprint']):
                    raise CancelError(CHANGED)
                if remaining and (byte or remaining['uploading']):
                    raise CancelError(CHANGED)
                if not byte and info['Fingerprint'] and not remaining:
                    raise CancelError(CHANGED)
                paused = file_token(data.lstat())
                saved = keep_file(data, recovery)
                if (file_token(data.lstat()) != paused or not os.path.samestat(pinned, path.lstat())
                        or mount_token(socket_path) != token or metadata().get('Dirty') is not True):
                    raise CancelError(CHANGED)
                committed = True  # Retain the recovery copy even on an interrupted filesystem call.
                if info['Fingerprint']:
                    # A mounted unlink would delete the previous cloud object.
                    # With the new bytes held locally, withdraw only the cache
                    # source. rclone settles an absent writeback source without
                    # a provider write and reopens the original remote object.
                    data.unlink()
                else:
                    # This pinned virtual file has no remote object.
                    path.unlink()
        except OSError as error:
            if committed:
                raise CancelError(f'Check Upload status to confirm cancellation. Your local copy is at {saved}.') from error
            raise
        finally:
            if not committed and saved is not None:
                saved.unlink(missing_ok=True)
        receipt = {'mount': token, 'id': request['id'], 'version': request['version'], 'name': name, 'state': 'canceled',
                   'time': time.time(), 'recovered': str(saved)}
        for old in receipts.glob('*.json'):
            try:
                if time.time() - old.stat().st_mtime > 60:
                    old.unlink(missing_ok=True)
            except FileNotFoundError:
                pass
        with tempfile.NamedTemporaryFile(dir=receipts, delete=False, mode='w') as stream:
            json.dump(receipt, stream)
        os.replace(stream.name, receipts/f"{request['id']}.json")
        if info['Fingerprint']:
            # The mount uses a one-second writeback delay. After it releases the
            # withdrawn source, expire its cached directory entry (including size).
            # SIGHUP is rclone's directory-cache refresh and leaves transfers running.
            deadline = time.monotonic() + 6
            try:
                while mount_token(socket_path) == token and time.monotonic() < deadline:
                    if not queued() and (not meta.exists() or metadata().get('Dirty') is False):
                        if connection.sock is None:
                            break
                        peer = connection.sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
                        pid, uid, _ = struct.unpack('3i', peer)
                        if uid == os.getuid():
                            fd = os.pidfd_open(pid)
                            try:
                                signal.pidfd_send_signal(fd, signal.SIGHUP)
                            finally:
                                os.close(fd)
                        break
                    time.sleep(.1)
            except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError):
                # Cancellation is already recorded. A restarted mount rereads the directory itself.
                pass
        return {'canceled': True, 'recovered': str(saved)}
