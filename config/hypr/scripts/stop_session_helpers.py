"""Give this session launcher's own helpers a shared deadline to finish logout."""
from contextlib import contextmanager, ExitStack
import math
import os
from pathlib import Path
import select
import signal
import sys
import syslog
import time


@contextmanager
def owned_helpers(parent, children):
    helpers = {}
    with ExitStack() as descriptors:
        for pid in set(children):
            if pid == os.getpid():
                continue
            try:
                fd = os.pidfd_open(pid)
                descriptors.callback(os.close, fd)
                # Pin the identity first. A helper may have exited hours ago and
                # its numeric PID may now name another login's application.
                status = Path(f'/proc/{pid}/stat').read_bytes().rsplit(b')', 1)[1].split()
                if int(status[1]) == parent:
                    helpers[fd] = pid
            except (FileNotFoundError, ProcessLookupError, PermissionError):
                continue
        yield helpers


def helper_name(pid):
    try:
        args = Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')
        profile = os.fsencode(Path.home()/'.config/hypr') + b'/'
        for arg in args[:2]:
            if arg.startswith(profile):
                return arg[len(profile):].decode(errors='replace')
        if args[1:2] == [b'-m'] and len(args) > 2:
            return args[2].decode(errors='replace')
        return os.path.basename(args[0]).decode(errors='replace')
    except OSError:
        return 'unknown'


def stop_helpers(helpers, grace=8):
    pending = {}
    poll = select.poll()
    for fd, pid in helpers.items():
        try:
            signal.pidfd_send_signal(fd, signal.SIGTERM)
        except ProcessLookupError:
            continue
        poll.register(fd, select.POLLIN)
        pending[fd] = pid

    deadline = time.monotonic() + grace
    while pending:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        for fd, _ in poll.poll(math.ceil(remaining * 1000)):
            poll.unregister(fd)
            pending.pop(fd)
    for fd, pid in pending.items():
        try:
            name = helper_name(pid)
            signal.pidfd_send_signal(fd, signal.SIGKILL)
            syslog.syslog(syslog.LOG_WARNING, f'Fusion session helper {name} (PID {pid}) exceeded its {grace}s logout deadline')
        except ProcessLookupError:
            pass


if __name__ == '__main__':
    with owned_helpers(os.getppid(), map(int, sys.argv[1:])) as helpers:
        stop_helpers(helpers)
