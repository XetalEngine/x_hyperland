#!/usr/bin/python3
"""Temporarily use Hyprland software cursors for an opted-in Proton launch.

The detached guard owns the lease and watches the actual launch PID across exec.
It survives a force-stop of the launch's process group, so SIGKILL cannot skip
restoration. Multiple launches share the original per-compositor cursor mode.
"""
from __future__ import annotations

import fcntl
import json
import os
from pathlib import Path
import select
import socket
import subprocess
import sys
import time


class Hyprland:
    def __init__(self):
        self.key = None

    @staticmethod
    def command(*args):
        result = subprocess.run(['hyprctl', *args], capture_output=True, text=True,
                                check=True, timeout=3)
        return result.stdout.strip()

    def mode(self):
        for key in ([self.key] if self.key else ['cursor.no_hardware_cursors', 'cursor:no_hardware_cursors']):
            try:
                value = json.loads(self.command('-j', 'getoption', key)).get('int')
                if type(value) is int and value in (0, 1, 2):
                    self.key = key
                    return value
            except (ValueError, AttributeError, subprocess.SubprocessError):
                continue
        raise ValueError('Hyprland did not report a supported cursor mode')

    def set_mode(self, value):
        if type(value) is not int or value not in (0, 1, 2):
            raise ValueError('Invalid cursor mode')
        # Use the running compositor's API, including exports from a terminal
        # whose PATH does not contain Hyper Fusion's compatibility adapter.
        commands = [('eval', f'hl.config({{cursor = {{no_hardware_cursors = {value}}}}})'),
                    ('keyword', 'cursor:no_hardware_cursors', str(value))]
        for command in commands:
            try:
                if self.command(*command).lower() == 'ok' and self.mode() == value:
                    return
            except (ValueError, subprocess.SubprocessError):
                continue
        raise ValueError('Hyprland did not accept the temporary cursor mode')


class CursorLease:
    def __init__(self, runtime, instance):
        directory = Path(runtime)/'xetal-proton-cursor'
        directory.mkdir(mode=0o700, exist_ok=True)
        # Share the original helper's lock namespace during the transition.
        self.path = directory/(Path(instance).name+'.users')
        self.users = self.path.open('a+')
        os.fchmod(self.users.fileno(), 0o600)
        self.hypr = Hyprland()
        self.joined = False

    def join(self):
        with self.path.with_suffix('.lock').open('a') as gate:
            os.fchmod(gate.fileno(), 0o600)
            fcntl.flock(gate, fcntl.LOCK_EX)
            try:
                fcntl.flock(self.users, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                fcntl.flock(self.users, fcntl.LOCK_SH)
                self.joined = True
                return
            self.joined = True
            current = self.hypr.mode()
            self.users.seek(0)
            saved = self.users.read().strip()
            # Recover a legacy helper killed before its finally block ran.
            # An already-enabled software cursor without stale state stays on.
            if current != 1 or saved not in ('0', '1', '2'):
                self.users.seek(0)
                self.users.truncate()
                self.users.write(str(current))
                self.users.flush()
            if current != 1:
                self.hypr.set_mode(1)
            fcntl.flock(self.users, fcntl.LOCK_SH)

    def close(self):
        try:
            if not self.joined:
                return
            with self.path.with_suffix('.lock').open('a') as gate:
                fcntl.flock(gate, fcntl.LOCK_EX)
                fcntl.flock(self.users, fcntl.LOCK_UN)
                try:
                    fcntl.flock(self.users, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    return
                self.users.seek(0)
                saved = self.users.read().strip()
                # Do not undo a cursor change made by the user while playing.
                if saved in ('0', '2'):
                    for attempt in range(3):
                        try:
                            if self.hypr.mode() == 1:
                                self.hypr.set_mode(int(saved))
                            break
                        except (OSError, ValueError, subprocess.SubprocessError):
                            if attempt == 2:
                                raise
                            time.sleep(.2)
                self.users.seek(0)
                self.users.truncate()
                self.users.flush()
        finally:
            self.users.close()


def process_identity(pid):
    try:
        fields = Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()
        return fields[19] if fields[0] not in ('Z', 'X') else None
    except (OSError, IndexError):
        return None


def guard(fd, parent):
    lease = None
    pidfd = None
    try:
        identity = process_identity(parent)
        if identity is None:
            return
        try:
            pidfd = os.pidfd_open(parent)
        except (AttributeError, OSError):
            pass
        with socket.socket(fileno=fd) as channel:
            channel.settimeout(10)
            lease = CursorLease(os.environ['XDG_RUNTIME_DIR'], os.environ['HYPRLAND_INSTANCE_SIGNATURE'])
            lease.join()
            channel.sendall(b'R')
            if channel.recv(1) != b'G':
                return
        if pidfd is not None:
            select.select([pidfd], [], [])
        else:
            while process_identity(parent) == identity:
                time.sleep(.1)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f'Software cursor unavailable: {error}', file=sys.stderr, flush=True)
    finally:
        if pidfd is not None:
            os.close(pidfd)
        if lease is not None:
            try:
                lease.close()
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                print(f'Software cursor restore unavailable: {error}', file=sys.stderr, flush=True)
                # State stays recorded for recovery on the next launch.


def main(command):
    if not command:
        print('Usage: software_cursor.py -- PROGRAM [ARG ...]', file=sys.stderr)
        return 2
    if os.environ.get('HYPRLAND_INSTANCE_SIGNATURE') and os.environ.get('XDG_RUNTIME_DIR'):
        try:
            parent, child = socket.socketpair()
            with parent, child:
                parent.settimeout(10)
                watcher = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), '--guard',
                                            str(child.fileno()), str(os.getpid())],
                                           pass_fds=(child.fileno(),), start_new_session=True,
                                           stdin=subprocess.DEVNULL)
                child.close()
                if parent.recv(1) == b'R':
                    parent.sendall(b'G')
        except (OSError, subprocess.SubprocessError) as error:
            print(f'Software cursor unavailable: {error}', file=sys.stderr, flush=True)
    try:
        os.execvp(command[0], command)
    except OSError as error:
        print(f'Could not launch {command[0]}: {error}', file=sys.stderr)
        return 127


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == '--guard':
        guard(int(sys.argv[2]), int(sys.argv[3]))
    else:
        sys.exit(main(sys.argv[2:] if sys.argv[1:2] == ['--'] else sys.argv[1:]))
