#!/usr/bin/env python3
"""Activate, move or close the window selected in Waybar."""
import os
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'launcher'))
from floating import Hypr, activate, runtime


def valid_workspace(selector):
    if re.fullmatch(r'[1-9][0-9]{0,9}', selector):
        return int(selector) <= 2147483647
    return selector.startswith('name:') and len(selector) > 5 and not any(
        c == ',' or ord(c) < 32 for c in selector)


def mapped_window(hypr, address, pid, stable_id=''):
    if (not re.fullmatch(r'0x[0-9a-fA-F]{1,16}', address) or int(address, 16) == 0
            or (pid <= 0 and not stable_id)):
        raise ValueError('Invalid window identity')
    return next((window for window in hypr.query('clients')
                 if window.get('address') == address and window.get('mapped')
                 and (pid <= 0 or window.get('pid') == pid)
                 and (not stable_id or window.get('stableId') == stable_id)), None)


def close_window(hypr, address, pid, stable_id=''):
    if not mapped_window(hypr, address, pid, stable_id):
        return False
    hypr.dispatch('closewindow', 'address:' + address)
    return True


def move_window(hypr, address, pid, origin, target):
    if not valid_workspace(origin) or not valid_workspace(target):
        raise ValueError('Invalid workspace')
    client = mapped_window(hypr, address, pid)
    if not client:
        return False
    workspace = client.get('workspace') or {}
    name = workspace.get('name', '')
    selectors = {str(workspace.get('id')), 'name:' + name}
    if name == 'special' or name.startswith('special:') or origin not in selectors or target in selectors:
        return False
    # A visible persistent numbered workspace can still be empty and have no
    # entry in j/workspaces. The compositor creates it on the first real drop.
    hypr.dispatch('movetoworkspacesilent', f'{target},address:{address}')
    return True


if __name__ == '__main__':
    try:
        hypr = Hypr(runtime(os.environ))
        if len(sys.argv) == 2:
            activate(hypr, sys.argv[1])
        elif len(sys.argv) in (4, 5) and sys.argv[2] == '--close':
            if not close_window(hypr, sys.argv[1], int(sys.argv[3]), *sys.argv[4:]):
                raise SystemExit(1)
        elif len(sys.argv) == 6 and sys.argv[2] == '--move':
            if not move_window(hypr, sys.argv[1], int(sys.argv[3]), sys.argv[4], sys.argv[5]):
                raise SystemExit(1)
        else:
            raise ValueError('Expected ADDRESS, ADDRESS --close PID [STABLE_ID] or ADDRESS --move PID FROM TO')
    except (OSError,ValueError,KeyError) as error:
        print('Waybar window action:', error, file=sys.stderr)
        raise SystemExit(1)
