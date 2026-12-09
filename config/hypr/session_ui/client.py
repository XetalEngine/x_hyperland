#!/usr/bin/env python3
"""Small IPC clients: a warm UI click must not import Qt or rebuild its theme."""
import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))
from session_ui.ipc import send


def contact(endpoint, request):
    directory, signature = os.environ.get('XDG_RUNTIME_DIR'), os.environ.get('HYPRLAND_INSTANCE_SIGNATURE')
    if not directory or not signature: return False
    return send(Path(directory) / 'hypr' / signature / endpoint,
                json.dumps(request).encode() + b'\n', confirm=True)


def main():
    kind, *arguments = sys.argv[1:]
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--preload', action='store_true'); parser.add_argument('--preview')
    if kind == 'panel':
        parser.add_argument('--section', default='')
        parser.add_argument('--deb-file', default='')
        parser.add_argument('--iso-file', default='')
        args, unknown = parser.parse_known_args(arguments)
        request = {'section': args.section, 'preload': args.preload}
        if args.deb_file: request['deb_file'] = args.deb_file
        if args.iso_file: request['iso_file'] = args.iso_file
        if not args.preview and not unknown and contact('.xpanel.sock', request): return 0
        command = [sys.executable, str(ROOT / 'control_panel/launch.py'), *arguments]
    elif kind == 'kvm':
        if arguments in ([], ['--preload']):
            request = {'preload': True} if arguments else {}
            if contact('kvm-settings.sock', request): return 0
        command = [sys.executable, str(ROOT / 'theme/run.py'), sys.executable, str(ROOT / 'kvm/app.py'), *arguments]
    else:
        if kind == 'theme':
            parser.add_argument('filename', nargs='?', default='')
            args, unknown = parser.parse_known_args(arguments)
            if args.preview or unknown:
                command = [sys.executable, str(ROOT / 'theme/run.py'), sys.executable, str(ROOT / 'wallpaper/app.py'), *arguments]
                os.execv(command[0], command)
            arguments = ['--tab', 'theme'] + (['--wallpaper', args.filename] if args.filename else []) + (['--preload'] if args.preload else [])
        parser = argparse.ArgumentParser(add_help=False)
        parser.add_argument('--tab', default='hotkeys'); parser.add_argument('--wallpaper', default='')
        parser.add_argument('--system-audio', action='store_true')
        parser.add_argument('--theme-section', choices=['minimize', 'start-menu', 'cube'], default='')
        parser.add_argument('--calendar-date', default='')
        parser.add_argument('--window-hints', action='store_true'); parser.add_argument('--preload', action='store_true'); parser.add_argument('--preview')
        args, unknown = parser.parse_known_args(arguments)
        request = {'tab': 'window-hints' if args.window_hints else args.tab, 'wallpaper': args.wallpaper, 'preload': args.preload}
        if args.calendar_date:request.update(tab='calendar',calendar_date=args.calendar_date)
        if args.system_audio:request.update(tab='audio',system_audio=True)
        if args.theme_section:request.update(tab='theme',theme_section=args.theme_section)
        if not args.preview and not unknown and contact('control-center.sock', request): return 0
        command = [sys.executable, str(ROOT / 'theme/run.py'), sys.executable, str(ROOT / 'control_center/app.py'), *arguments]
    os.execv(command[0], command)


if __name__ == '__main__': raise SystemExit(main())
