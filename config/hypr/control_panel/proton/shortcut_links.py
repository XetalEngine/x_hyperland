#!/usr/bin/env python3
"""Publish Proton launchers by shortcut ID; commands stay in Proton's config."""
from __future__ import annotations
import fcntl
import json
from pathlib import Path
import re
import sys

from desktop_bridge import atomic_write, desktop_quote, json_bytes

MARKER = 'X-XetalProton-Launcher='


def entry_id(ident):
    if not isinstance(ident, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,128}', ident):
        raise ValueError('Invalid Proton shortcut identifier.')
    return 'xetal-proton-launch-' + ident + '.desktop'


def field(value):
    return str(value).replace('\\', '\\\\').replace('\n', '\\n').replace('\r', '')


def entry(root, app):
    command = [sys.executable, str(root/'control_panel/launch.py'), '--proton-launch', app['id']]
    return ('[Desktop Entry]\nType=Application\nName=' + field(app['name']) + '\n'
            'Comment=Launch with the current settings from Control Panel — Proton\n'
            'Exec=' + ' '.join(desktop_quote(v) for v in command) + '\n'
            'Icon=' + field(app.get('icon') or 'application-x-executable') + '\n'
            'Terminal=false\nCategories=Game;\n' + MARKER + app['id'] + '\n').encode()


def owned(path, ident):
    return not path.is_symlink() and path.is_file() and (MARKER + ident + '\n') in path.read_text()


def pin(root, ident, enabled):
    # Use the Start Menu's own locking/merge rules, including inherited pins.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'launcher'))
    import catalog
    previous = catalog.LOCAL
    try:
        catalog.LOCAL = root/'launcher/favorites.json'
        catalog.pin(entry_id(ident), enabled)
    finally:
        catalog.LOCAL = previous


def sync(request):
    root, config = Path(request['root']), Path(request['config'])
    if not root.is_absolute() or not config.is_absolute():
        raise ValueError('Proton launcher folders must be absolute paths.')
    registry = config.parent/'shortcut-links.json'
    send = request.get('send')
    if not registry.exists() and not send:
        return
    apps = {}
    for app in request['apps']:
        entry_id(app['id'])
        if app['id'] in apps:
            raise ValueError('Duplicate Proton shortcut identifiers.')
        apps[app['id']] = app
    config.parent.mkdir(parents=True, exist_ok=True)
    with (config.parent/'.shortcut-links.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = json.loads(registry.read_text()) if registry.exists() else {'version': 1, 'links': {}}
        if data.get('version') != 1 or not isinstance(data.get('links'), dict):
            raise ValueError('Unrecognized Proton launcher records; existing launchers were kept.')
        links = data['links']
        if send:
            ident, destination = send['id'], send['destination']
            if ident not in apps or destination not in ('desktop', 'favorite'):
                raise ValueError('Choose an existing Proton shortcut and destination.')
            record = links.setdefault(ident, {})
            if destination == 'desktop':
                directory = Path(send['directory'])
                if not directory.is_absolute():
                    raise ValueError('The desktop folder must be an absolute path.')
                record['desktop'] = str(directory/entry_id(ident))
            else:
                record['favorite'] = True
        writes, removals = [], []
        for ident, record in list(links.items()):
            canonical = root/'desktop/data/applications'/entry_id(ident)
            desktop = Path(record['desktop']) if record.get('desktop') else None
            if desktop is not None and not desktop.is_absolute():
                raise ValueError('Invalid saved desktop launcher path.')
            if ident not in apps:
                for path in (canonical, desktop):
                    if path is not None and owned(path, ident):
                        removals.append(path)
                if record.get('favorite'):
                    pin(root, ident, False)
                del links[ident]
                continue
            content = entry(root, apps[ident])
            destinations = [(canonical, 0o644)]
            exporting = send and send['id'] == ident and send['destination'] == 'desktop'
            if desktop is not None and (desktop.exists() or desktop.is_symlink() or exporting):
                destinations.append((desktop, 0o755))
            for path, mode in destinations:
                if (path.exists() or path.is_symlink()) and not owned(path, ident):
                    raise ValueError('A launcher at this destination belongs to another application: ' + str(path))
                writes.append((path, content, mode))
        for path, content, mode in writes:
            atomic_write(path, content, mode)
        for path in removals:
            path.unlink()
        if send and send['destination'] == 'favorite':
            pin(root, send['id'], True)
        atomic_write(registry, json_bytes(data))


def main():
    try:
        sync(json.load(sys.stdin))
        return 0
    except (OSError, ValueError, KeyError, TypeError) as error:
        print('Proton shortcuts: ' + str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
