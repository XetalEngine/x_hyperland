#!/usr/bin/env python3
"""Toggle an existing browser before importing Qt or starting a second window."""
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from session_ui.ipc import send


def main():
    if '--preview' not in sys.argv:
        runtime=os.environ.get('XDG_RUNTIME_DIR'); signature=os.environ.get('HYPRLAND_INSTANCE_SIGNATURE')
        if runtime and signature:
            message = b'preload\n' if '--preload' in sys.argv else b'show\n' if '--show' in sys.argv else b'toggle\n'
            if send(Path(runtime)/'hypr'/signature/'wallpaper.sock', message, confirm=True): return 0
    os.execv(sys.executable,[sys.executable,str(ROOT/'theme/run.py'),sys.executable,str(ROOT/'wallpaper/browser.py'),*sys.argv[1:]])


if __name__=='__main__': raise SystemExit(main())
