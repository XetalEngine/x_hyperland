#!/usr/bin/env python3
"""Launch using this profile's theme and native executable."""
import os
from pathlib import Path
import sys
import subprocess
import json

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from session_ui import ipc, ram_cache


def cache_request(arguments, cwd, *, has_placement_rule=False):
    """Only normal browser windows share the prepared process and window role."""
    paths = []
    computer = preload = literal = from_desktop = False
    for argument in arguments:
        if not literal and argument == '--': literal = True
        elif not literal and argument == '--this-pc': computer = True
        elif not literal and argument == '--new-window': pass
        elif not literal and argument == '--from-desktop': from_desktop = True
        elif not literal and argument == '--preload': preload = True
        elif not literal and argument.startswith('-'): return None
        else: paths.append(argument)
    # The desktop entry also serves folder associations. Only an app-icon
    # click without a location has the regular browser role (see main.cpp).
    # Hyprland attaches explicit first-map rules to the launched process.
    if from_desktop and (paths or has_placement_rule):
        return None
    return dict(paths=paths, cwd=str(cwd), computer=computer, preload=preload)

def main():
    arguments = sys.argv[1:]
    request = cache_request(arguments, Path.cwd(), has_placement_rule=bool(os.environ.get('HL_EXEC_RULE_TOKEN')))
    signature = os.environ.get('HYPRLAND_INSTANCE_SIGNATURE', '')
    directory = os.environ.get('XDG_RUNTIME_DIR', '')
    if request is not None and signature and '/' not in signature and directory and not os.environ.get('XETAL_FILES_ISOLATED'):
        if token := os.environ.get('XDG_ACTIVATION_TOKEN'):
            request['activationToken'] = token
        name = ram_cache.socket_name('files', ROOT)
        if name and ipc.send(Path(directory)/'hypr'/signature/name, json.dumps(request).encode()+b'\n', confirm=True):
            return 0
        if not request['preload'] and ram_cache.enabled('files', ROOT): arguments = ['--cached', *arguments]
    # The running browser already owns the theme and its icon library.
    sys.path.insert(0, str(ROOT / 'theme'))
    import runtime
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
