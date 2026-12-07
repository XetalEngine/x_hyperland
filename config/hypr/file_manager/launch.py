#!/usr/bin/env python3
"""Launch using this profile's theme and native executable."""
import os
from pathlib import Path
import sys
import subprocess
import json

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'theme'))
import runtime
sys.path.insert(0, str(ROOT))
from session_ui import ipc, ram_cache


def cache_request(arguments, cwd):
    """Only normal browser windows share the prepared process and window role."""
    paths = []
    computer = preload = literal = False
    for argument in arguments:
        if not literal and argument == '--': literal = True
        elif not literal and argument == '--this-pc': computer = True
        elif not literal and argument == '--new-window': pass
        elif not literal and argument == '--preload': preload = True
        elif not literal and argument.startswith('-'): return None
        else: paths.append(argument)
    return dict(paths=paths, cwd=str(cwd), computer=computer, preload=preload)

def main():
    arguments = sys.argv[1:]
    request = cache_request(arguments, Path.cwd())
    signature = os.environ.get('HYPRLAND_INSTANCE_SIGNATURE', '')
    directory = os.environ.get('XDG_RUNTIME_DIR', '')
    if request is not None and signature and '/' not in signature and directory and not os.environ.get('XETAL_FILES_ISOLATED'):
        name = ram_cache.socket_name('files', ROOT)
        if name and ipc.send(Path(directory)/'hypr'/signature/name, json.dumps(request).encode()+b'\n', confirm=True):
            return 0
        if not request['preload'] and ram_cache.enabled('files', ROOT): arguments = ['--cached', *arguments]
    runtime.icon_library.ensure(ROOT)
    binary = ROOT / 'file_manager/.build/xetal-files'
    if not binary.is_file():
        subprocess.run([sys.executable, str(ROOT / 'file_manager/build.py')], check=True)
    env = runtime.environment()
    env['XETAL_FILES_ROOT'] = str(ROOT)
    # The browser owns placement at opening time, not at login/preload time.
    if '--preload' in arguments or '--cached' in arguments:
        env.pop('HL_INITIAL_WORKSPACE_TOKEN', None)
    os.execve(str(binary), [str(binary), *arguments], env)

if __name__ == '__main__':
    main()
