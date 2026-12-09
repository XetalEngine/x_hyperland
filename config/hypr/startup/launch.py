#!/usr/bin/env python3
"""Open one Welcome window on the primary display’s first numbered workspace."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import shlex
import socket
import subprocess
import sys
import time
import login_settings

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent/'scripts'))
from session_logging import log_path
sys.path.insert(0, str(ROOT.parent))
from monitor_preferences import select
from workspaces.controller import display_number

APP_ID = 'fusion-welcome'
WELCOME_COMMAND = ['env', 'QT_QPA_PLATFORM=wayland', '/usr/bin/python3', str(ROOT/'welcome.py')]


def wait_for_login(runtime, delay):
    """Wait without surviving a compositor exit, even if stale sockets remain."""
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as stream:
        stream.connect(str(runtime / '.socket2.sock'))
        deadline = time.monotonic() + delay
        while (remaining := deadline - time.monotonic()) > 0:
            stream.settimeout(remaining)
            try:
                if not stream.recv(65536):
                    return False
            except socket.timeout:
                break
    return True


def ctl(*args, json_output=False):
    command=['hyprctl']+(['-j'] if json_output else [])+list(args)
    result=subprocess.run(command,capture_output=True,text=True,timeout=5)
    if result.returncode:
        raise RuntimeError(result.stderr or result.stdout)
    return json.loads(result.stdout) if json_output else result.stdout.strip()


def first_workspace(monitors, workspaces):
    monitor = select(monitors, 'primary')
    if not monitor:
        raise RuntimeError('No active display for Welcome.')
    # Named and special workspaces in 0.57 can omit the numeric id entirely.
    numbered = [ws for ws in workspaces if isinstance(ws.get('id'), int) and ws['id'] > 0]
    local = sorted(ws['id'] for ws in numbered if ws.get('monitor') == monitor['name'])
    first = next((number for number in local if display_number(number) == '1'), None)
    if first is None:
        # Without Cube, Hyprland numbers workspaces globally. Use 1 if it
        # belongs here or is free, otherwise use this output's first workspace.
        occupied = any(ws['id'] == 1 and ws.get('monitor') != monitor['name'] for ws in numbered)
        first = local[0] if occupied and local else 1
    return monitor, first


def mapped_welcome():
    return next((client for client in ctl('clients', json_output=True)
                 if client.get('mapped') and client.get('class') == APP_ID), None)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--toggle', action='store_true')
    parser.add_argument('--login', action='store_true')
    args = parser.parse_args()
    if args.login and not login_settings.enabled():
        return
    signature = os.environ.get('HYPRLAND_INSTANCE_SIGNATURE')
    if not signature:
        return
    runtime = Path(os.environ['XDG_RUNTIME_DIR'])/'hypr'/signature
    if args.login and (not wait_for_login(runtime, 1.25) or not login_settings.enabled()):
        return
    with (runtime/'xetal-startup.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if args.login and not login_settings.enabled():
            return
        existing = mapped_welcome()
        if existing:
            address = 'address:'+existing['address']
            if args.toggle and ctl('activewindow', json_output=True).get('address') == existing['address']:
                ctl('dispatch', 'closewindow', address)
            elif not args.login:
                ctl('dispatch', 'focuswindow', address)
            return
        monitor, number = first_workspace(ctl('monitors', json_output=True), ctl('workspaces', json_output=True))
        ctl('dispatch', 'focusmonitor', monitor['name'])
        ctl('dispatch', 'workspace', str(number))
        destination = log_path(runtime, 'welcome.log')
        command = shlex.join([*WELCOME_COMMAND, monitor['name']]) + ' >> ' + shlex.quote(str(destination)) + ' 2>&1'
        # Keep the placement even if the user changes focus before Qt maps.
        ctl('dispatch', 'exec', f'[workspace {number}] ' + command)
        for _ in range(80):
            time.sleep(.075)
            if mapped_welcome():
                return
        raise RuntimeError('The Welcome window did not open.')


if __name__ == '__main__':
    main()
