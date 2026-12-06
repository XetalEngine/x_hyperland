"""Application identities and icon overrides shared by Waybar's two app strips."""
import fcntl
import json
import os
from pathlib import Path
import subprocess
import tempfile

import catalog
import pins
import shortcuts

STATE = Path(__file__).resolve().parent / 'bar-apps.json'


def settings():
    if not STATE.exists():
        return {'version': 1, 'icons': {}, 'classes': {}}
    data = json.loads(STATE.read_text())
    if (not isinstance(data, dict) or data.get('version') != 1
            or any(not isinstance(data.get(key), dict) or any(
                not isinstance(k, str) or not isinstance(v, str) for k, v in data[key].items())
                for key in ('icons', 'classes'))):
        raise ValueError('Waybar app settings have an unsupported format.')
    return data


def update(section, key, value):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    with STATE.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = settings()
        data[section][key] = value
        fd, name = tempfile.mkstemp(prefix='.bar-apps-', dir=STATE.parent)
        try:
            with os.fdopen(fd, 'w') as stream:
                json.dump(data, stream, indent=2, ensure_ascii=False)
                stream.write('\n'); stream.flush(); os.fsync(stream.fileno())
            os.replace(name, STATE)
        finally:
            if os.path.exists(name):
                os.unlink(name)


def applications():
    apps = catalog.applications()
    # An app can intentionally hide its launcher while still owning a window.
    for info in catalog.Gio.AppInfo.get_all():
        if info.get_id() and info.get_id() not in apps:
            apps[info.get_id()] = shortcuts.Entry(info.get_id(), info)
    return apps


def identities(apps=None):
    apps = applications() if apps is None else apps
    result = {}
    # Exact desktop IDs take precedence over aliases (Files and This PC share
    # one WM_CLASS). Never guess an app from a changing document/window title.
    for ident in sorted(apps):
        if ident.endswith('.desktop'):
            result[ident[:-8].casefold()] = ident
    for ident, entry in sorted(apps.items()):
        if entry.base:
            wm_class = entry.base.get_startup_wm_class()
            if wm_class:
                result.setdefault(wm_class.casefold(), ident)
    for name, ident in {'hypr-control': 'fusion-settings:home',
                        'xetal-control-panel': 'xetal-control-panel.desktop'}.items():
        if ident in apps:
            result[name] = ident
    for name, ident in settings()['classes'].items():
        if ident in apps:
            result[name.casefold()] = ident
    return result


def snapshot():
    apps = applications(); icons = settings()['icons']; pinned = set(pins.pinned())
    return {name: {'id': ident, 'name': apps[ident].get_display_name(),
                   'icon': icon_for(ident, apps[ident], icons),
                   'pinned': ident in pinned}
            for name, ident in identities(apps).items()}


def icon_for(ident, entry, overrides=None):
    overrides = settings()['icons'] if overrides is None else overrides
    if overrides.get(ident):
        return overrides[ident]
    if entry is None:
        return 'dialog-warning'
    original = entry.fields.get('icon', '')
    canonical = shortcuts.theme_runtime.icon_library.application_name(
        ident, original, custom=bool(getattr(entry, 'changes', {}).get('icon')))
    return canonical or original or 'application-x-executable'


def activate_existing(ident, apps):
    try:
        clients = json.loads(subprocess.check_output(['hyprctl', '-j', 'clients'], text=True, timeout=3))
        monitors = json.loads(subprocess.check_output(['hyprctl', '-j', 'monitors'], text=True, timeout=3))
    except (OSError, ValueError, subprocess.SubprocessError):
        return False
    names = identities(apps)
    matches = [c for c in clients if c.get('mapped') and any(
        names.get(c.get(k, '').casefold()) == ident for k in ('class', 'initialClass'))]
    focused = next((m['id'] for m in monitors if m.get('focused')), -1)
    matches.sort(key=lambda c: (c.get('monitor') != focused, c.get('focusHistoryID', 99999)))
    if not matches:
        return False
    subprocess.Popen(['python3', str(catalog.ROOT/'scripts/activate-window.py'), matches[0]['address']],
                     start_new_session=True)
    return True


def customize(action, ident):
    from PyQt6.QtWidgets import QApplication, QDialog, QInputDialog
    from editor import IconPicker
    app = QApplication.instance() or QApplication([])
    app.setApplicationName('xetal-waybar-apps')
    app.setDesktopFileName('xetal-launcher')
    shortcuts.theme_runtime.install(app)
    apps = applications()
    if action == 'pin-class':
        # Apps without a desktop ID can explicitly choose their launcher. Do
        # not save /proc command lines, which can contain documents or secrets.
        choices = sorted(apps, key=lambda key: apps[key].get_display_name().casefold())
        labels = [apps[key].get_display_name()+'  ·  '+key for key in choices]
        label, accepted = QInputDialog.getItem(None, 'Pin to Waybar',
            'Choose the application to open for '+ident+':', labels, 0, False)
        if accepted:
            app_id = choices[labels.index(label)]
            update('classes', ident.casefold(), app_id)
            pins.pin(app_id)
        return
    if ident not in apps:
        raise ValueError('This application is no longer installed.')
    current = icon_for(ident, apps[ident])
    picker = IconPicker(current)
    picker.setWindowTitle('Change Waybar icon · '+apps[ident].get_display_name())
    if picker.exec() == QDialog.DialogCode.Accepted:
        value = shortcuts.cache_icon({'icon': picker.value}, current)['icon']
        update('icons', ident, value)
