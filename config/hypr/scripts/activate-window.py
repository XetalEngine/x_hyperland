#!/usr/bin/env python3
"""Activate a taskbar window or move the grabbed window to a workspace."""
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


def move_window(hypr, address, pid, origin, target):
    if not re.fullmatch(r'0x[0-9a-fA-F]{1,16}', address) or pid <= 0:
        raise ValueError('Invalid window identity')
    if not valid_workspace(origin) or not valid_workspace(target):
        raise ValueError('Invalid workspace')
    client = next((window for window in hypr.query('clients')
                   if window.get('address') == address and window.get('pid') == pid
                   and window.get('mapped')), None)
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
        elif len(sys.argv) == 6 and sys.argv[2] == '--move':
            if not move_window(hypr, sys.argv[1], int(sys.argv[3]), sys.argv[4], sys.argv[5]):
                raise SystemExit(1)
        else:
            raise ValueError('Expected a window address or a workspace drop')
    except (OSError,ValueError,KeyError) as error:
        print('Activate window:', error, file=sys.stderr)
        raise SystemExit(1)
