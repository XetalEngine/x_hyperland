"""Fan the updater's current Waybar line out to this session's displays."""
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import select
import socket
import subprocess
import sys
import time

SOCKET_NAME = 'updates.sock'


def instance_dir():
    signature = os.environ.get('HYPRLAND_INSTANCE_SIGNATURE', '')
    if not signature or signature in ('.', '..') or '/' in signature:
        raise RuntimeError('Desktop updates require a Hyprland session.')
    return Path(os.environ.get('XDG_RUNTIME_DIR', '/tmp'))/'hypr'/signature


class BadgeStream:
    def __init__(self, server):
        self.server = server
        self.readers = set()
        self.badge = None
        self.line = b''

    def send(self, reader):
        try:
            reader.sendall(self.line)
        except OSError:
            self.readers.discard(reader)
            reader.close()

    def publish(self, badge):
        if badge == self.badge:
            return
        self.badge = badge
        self.line = (json.dumps(badge) + '\n').encode()
        for reader in tuple(self.readers):
            self.send(reader)

    def wait(self, session):
        """Serve new displays immediately between the updater's one-second ticks."""
        deadline = time.monotonic() + 1
        while (delay := deadline - time.monotonic()) > 0:
            ready = select.select([session, self.server, *self.readers], [], [], delay)[0]
            if not ready:
                break
            if session in ready and not session.recv(65536):
                return False
            for reader in self.readers.intersection(ready):
                self.readers.remove(reader)
                reader.close()
            if self.server in ready:
                reader, _ = self.server.accept()
                reader.setblocking(False)
                self.readers.add(reader)
                self.send(reader)
        return True


@contextmanager
def listen(instance):
    path = instance/SOCKET_NAME
    with (instance/'update-badge.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield None
            return
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
            path.unlink(missing_ok=True)
            server.bind(str(path))
            stream = BadgeStream(server)
            try:
                path.chmod(0o600)
                server.listen()
                yield stream
            finally:
                path.unlink(missing_ok=True)
                for reader in stream.readers:
                    reader.close()


def snapshot():
    """Serve existing one-shot callers from the daemon when it is available."""
    try:
        path = instance_dir()/SOCKET_NAME
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as reader:
            reader.settimeout(.3)
            reader.connect(str(path))
            with reader.makefile('rb') as stream:
                line = stream.readline()
                if line.endswith(b'\n'):
                    return json.loads(line)
    except (OSError, RuntimeError, ValueError):
        pass
    return None


def watch(service_path):
    instance = instance_dir()
    path = str(instance/SOCKET_NAME)
    deadline = time.monotonic() + 5
    started = False
    while True:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as reader:
            try:
                reader.connect(path)
            except (FileNotFoundError, ConnectionRefusedError):
                if time.monotonic() >= deadline or not (instance/'.socket2.sock').is_socket():
                    raise
            else:
                os.dup2(reader.fileno(), 0)
                os.execv('/usr/bin/cat', ['cat'])
        if not started:
            # The native pipe reader cannot reap a losing daemon after a startup race.
            subprocess.run(['/usr/bin/setsid', '--fork', sys.executable, str(service_path), '--serve'],
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           check=True)
            started = True
        time.sleep(.05)
