#!/usr/bin/env python3
"""Focus and raise exactly the window clicked in the workspace taskbar."""
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'launcher'))
from floating import Hypr, activate, runtime


if __name__ == '__main__':
    try:
        if len(sys.argv)!=2:raise ValueError('A window address is required')
        activate(Hypr(runtime(os.environ)), sys.argv[1])
    except (OSError,ValueError,KeyError) as error:
        print('Activate window:', error, file=sys.stderr)
        raise SystemExit(1)
