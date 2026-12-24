"""Edit and launch one desktop shortcut using the Apps launcher's command and placement rules."""
import argparse
import contextlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

from gi.repository import Gio, GLib

import execute

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'launcher'))
import shortcuts

OPTIONS = ('command', 'directory', 'description', 'terminal', 'keep_open', 'administrator', 'placement')


def command_line(argv):
    return shlex.join([str(arg) for arg in argv]).replace('%', '%%')


def desktop_defaults(target):
    try:
        base = Gio.DesktopAppInfo.new_from_filename(str(target))
    except (TypeError, GLib.Error):
        base = None
    if base:
        return shortcuts.fields_for(base), base
    # GIO cannot construct an AppInfo for URL shortcuts or missing executables.
    entry = GLib.KeyFile()
    fields = {'command': ''}
    try:
        entry.load_from_file(str(target), GLib.KeyFileFlags.NONE)
        keys, _ = entry.get_keys('Desktop Entry')
        for key, field in [('Name', 'name'), ('Comment', 'description'), ('Path', 'directory'), ('Icon', 'icon')]:
            if key in keys:
                fields[field] = entry.get_string('Desktop Entry', key)
        kind = entry.get_string('Desktop Entry', 'Type')
        if kind == 'Link' and 'URL' in keys:
            fields['link_url'] = entry.get_string('Desktop Entry', 'URL')
            fields['command'] = command_line(['gio', 'open', fields['link_url']])
        elif kind == 'Application':
            if 'Exec' in keys:
                fields['command'] = entry.get_string('Desktop Entry', 'Exec')
            if 'Terminal' in keys:
                fields['terminal'] = entry.get_boolean('Desktop Entry', 'Terminal')
    except GLib.Error:
        pass
    return fields, None


def original(path, profile):
    target = path.resolve(strict=False)
    base = None
    managed = None
    fields = dict(name=path.name, directory=str(target.parent), description='', terminal=False,
                  keep_open=True, administrator=False, placement='default', icon='application-x-executable')
    if target.suffix.lower() == '.desktop' and target.is_file():
        native, base = desktop_defaults(target)
        fields.update(native)
        if base:
            ident = base.get_string('X-HyperFusion-Shortcut')
            if ident:
                import catalog
                favorite = catalog.applications().get(ident)
                if favorite:
                    fields.update(favorite.fields)
                    fields['placement'] = 'floating' if favorite.fields['floating'] else 'tiled'
                    base = favorite.base
    else:
        argv = ['gio', 'open', target]
        if target.is_dir():
            argv = [ROOT/'scripts/files.sh', '--external', '--new-window', '--', target]
        elif target.is_file():
            suffix = execute.execution_suffix(path, target)
            executable = os.access(target, os.X_OK)
            with target.open('rb') as source:
                header = source.read(11)
            appimage = suffix == '.appimage' or (header.startswith(b'\x7fELF') and header[8:11] in (b'AI\x01', b'AI\x02'))
            if appimage or (executable and suffix in execute.SCRIPT_SUFFIXES):
                managed = dict(path=str(path), target=str(target), kind='appimage' if appimage else 'script')
                argv = execute.target_command(managed)
                fields['terminal'] = not appimage
            elif suffix == '.deb':
                package = target if target.suffix.lower() == '.deb' else path
                argv = [sys.executable, ROOT/'session_ui/client.py', 'panel', '--section', 'deb', '--deb-file', package]
            elif executable and header.startswith((b'#!', b'\x7fELF')):
                argv = [target]
                fields['terminal'] = header.startswith(b'#!')
        fields['command'] = command_line(argv)
    icon = profile.parent.parent/'shortcut-icons'/(profile.stem+'.png')
    if icon.is_file():
        fields['icon'] = str(icon)
    return target, fields, base, managed


def read_overrides(profile):
    if not profile.exists():
        return {}
    data = json.loads(profile.read_text())
    if not isinstance(data, dict) or data.get('version') != 1 or not isinstance(data.get('overrides'), dict):
        raise ValueError('Could not read the saved shortcut settings.')
    options = {key: value for key, value in data['overrides'].items() if key in OPTIONS}
    for key, value in options.items():
        expected = bool if key in ('terminal', 'keep_open', 'administrator') else str
        if not isinstance(value, expected):
            raise ValueError('Invalid saved shortcut setting: '+key)
    return options


def checked(fields, defaults, managed):
    if fields['placement'] not in ('default', 'floating', 'tiled'):
        raise ValueError('Choose a window mode.')
    directory = fields['directory'].strip()
    if directory:
        directory = str((Path(defaults['directory'] or Path.home())/Path(directory).expanduser()).resolve())
        if not Path(directory).is_dir():
            raise ValueError('Choose an existing working folder.')
    values = dict(fields, directory=directory, floating=fields['placement'] == 'floating')
    with contextlib.chdir(directory or Path.home()):
        # The icon is edited separately on General. A missing theme asset must not block command edits.
        icon = values['icon']
        values.update(shortcuts.validate(dict(values, icon=''), pending_executable=managed['target'] if managed else None))
        values['icon'] = icon
    return values


def location(path, target, fields, overrides):
    if 'command' not in overrides and fields.get('link_url'):
        return Gio.File.new_for_uri(fields['link_url']).get_path() or str(target)
    if not fields['command'] or ('command' not in overrides and (path.is_symlink() or target.suffix.lower() != '.desktop')):
        return str(target)
    argv = shortcuts.command_argv(fields['command'], fields, str(target))
    program = argv[0]
    if '/' in program:
        return str((Path(fields['directory'] or Path.home()).expanduser()/program).resolve())
    return shutil.which(program) or ('' if 'command' in overrides else str(target))


def launch(path, profile, fields, base, managed):
    fields = dict(fields, floating=fields['placement'] == 'floating')
    entry = shortcuts.Entry('desktop-shortcut-'+profile.stem, base, fields,
                            origin=base.get_id() if base else path.name, custom=True)
    entry.source = str(path.resolve())
    argv = entry.argv()
    # A customized launch of the original script or AppImage still uses its existing setup checks.
    original_argv = execute.target_command(managed) if managed else []
    if managed and argv[:len(original_argv)] == original_argv:
        managed = execute.inspect(path)
        if execute.needs_setup(managed):
            if execute.dialog(execute.confirmation_text(managed), question=True):
                subprocess.Popen(['kitty', '--config', str(ROOT/'kitty.conf'), '--hold', '-e', sys.executable,
                                  str(Path(__file__).resolve()), 'prepare', str(path), str(profile),
                                  json.dumps(managed)], start_new_session=True)
            return
        if managed['kind'] == 'appimage':
            entry.fields['command'] = command_line(['env', '-u', 'QT_PLUGIN_PATH', '-u', 'QT_QPA_PLATFORMTHEME',
                                                    '-u', 'QT_STYLE_OVERRIDE', *argv])
    entry.launch(manage_placement=fields['placement'] != 'default')


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('describe', 'validate', 'launch', 'prepare', 'location'))
    parser.add_argument('path', type=Path)
    parser.add_argument('profile', type=Path)
    parser.add_argument('approval', nargs='?')
    args = parser.parse_args(argv)
    try:
        if args.action == 'prepare':
            approved = json.loads(args.approval)
            if approved['path'] != str(args.path):
                raise ValueError('The shortcut changed. Open it again.')
            execute.prepare(approved)
        target, defaults, base, managed = original(args.path, args.profile)
        overrides = read_overrides(args.profile)
        fields = {**defaults, **overrides}
        if args.action == 'describe':
            print(json.dumps(dict(defaults={k: defaults[k] for k in OPTIONS}, overrides=overrides)))
        elif args.action == 'validate':
            edits = json.load(sys.stdin)
            fields = {**defaults, **{key: edits[key] for key in OPTIONS}}
            if any(fields[k] != defaults[k] for k in OPTIONS):
                fields = checked(fields, defaults, managed)
            print(json.dumps({key: fields[key] for key in OPTIONS if fields[key] != defaults[key]}))
        elif args.action == 'location':
            edits = json.load(sys.stdin)
            command = edits.get('command', defaults['command'])
            changed = {'command': command} if command != defaults['command'] else {}
            print(json.dumps({'location': location(args.path, target, {**fields, **edits}, changed)}))
        else:
            launch(args.path, args.profile, checked(fields, defaults, managed), base, managed)
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        if args.action == 'launch':
            execute.dialog(str(error))
        else:
            print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
