#!/usr/bin/env python3
"""Keep selected desktop UIs ready for the lifetime of this compositor."""
import fcntl
import os
from pathlib import Path
import select
import signal
import socket
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))
from scripts.session_logging import log_path
from session_ui import ram_cache
from session_ui.ipc import send

RELEASE_IF_IDLE = b'{"preload":true,"release_if_idle":true}\n'


def main():
    if not os.environ.get('HYPRLAND_INSTANCE_SIGNATURE'): return 1
    instance = Path(os.environ['XDG_RUNTIME_DIR']) / 'hypr' / os.environ['HYPRLAND_INSTANCE_SIGNATURE']
    lock = (instance / 'session-ui-preload.lock').open('a')
    try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError: return 0
    stop = False
    def shutdown(*_):
        nonlocal stop
        stop = True
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP): signal.signal(sig, shutdown)
    # Clipboard collection always belongs to the login. Its existing owner
    # loads/releases only the optional history interface as this choice changes.
    tools = [(name, ROOT/'scripts'/script)
             for name, (_, script) in ram_cache.TOOLS.items() if name != 'clipboard']
    # Hidden windows should first appear on the workspace of the user's click.
    environment = os.environ.copy()
    environment.pop('HL_INITIAL_WORKSPACE_TOKEN', None)
    children, logs, retry = {}, {}, {}
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as lifetime:
            lifetime.connect(str(instance / '.socket2.sock'))
            next_check = 0
            while not stop:
                remaining = next_check - time.monotonic()
                if remaining > 0:
                    readable, _, _ = select.select([lifetime], [], [], remaining)
                    if readable and not lifetime.recv(65536): break
                    continue
                next_check = time.monotonic() + 1
                for name, command in tools:
                    child = children.get(name)
                    if child and child.poll() is not None:
                        del children[name]
                        child = None
                    endpoint = ram_cache.socket_name(name, ROOT)
                    address = instance / endpoint if endpoint else None
                    if not ram_cache.enabled(name, ROOT):
                        retry.pop(name, None)
                        if address and address.is_socket():
                            # The application owns its windows and pending work.
                            message = b'release-if-idle\n' if name in ('apps', 'wallpaper') else RELEASE_IF_IDLE
                            send(address, message)
                        continue
                    if child: continue
                    if time.monotonic() < retry.get(name, 0): continue
                    retry[name] = time.monotonic() + 5
                    if address and send(address): continue
                    if name not in logs: logs[name] = log_path(instance, 'cached-' + name + '.log').open('a')
                    try:
                        children[name] = subprocess.Popen([str(command), '--preload'], env=environment,
                                                          stdout=logs[name], stderr=logs[name])
                    except OSError as error:
                        print(f'Could not preload {name}: {error}', file=sys.stderr, flush=True)
    finally:
        # KVM observes compositor disconnect itself, checkpoints an open editor
        # and may need longer than the watchdog timeout to finish an install.
        kvm = children.pop('kvm', None)
        if kvm and kvm.poll() is None:
            send(instance / 'kvm-settings.sock', RELEASE_IF_IDLE)
        for child in children.values():
            if child.poll() is None: child.terminate()
        for child in children.values():
            try: child.wait(timeout=3)
            except subprocess.TimeoutExpired: child.kill(); child.wait()
        for log in logs.values(): log.close()
    return 0


if __name__ == '__main__': raise SystemExit(main())
