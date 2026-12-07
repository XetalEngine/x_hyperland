"""Translate stock Waybar labels in a per-session copy of the user's config."""
import json
import os
from pathlib import Path
import tempfile

from .fusion_language import DEFAULT, LANGUAGES, current_language, installed_locale, tr


def session_config(source, instance, code=None):
    code = code or current_language()
    if code == DEFAULT or code not in LANGUAGES:
        return source
    target = instance / ('waybar-' + code + '.json')
    try:
        bars = json.loads(source.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return source
    for bar in bars if isinstance(bars, list) else [bars]:
        if not isinstance(bar, dict):
            continue
        for module, settings in bar.items():
            if not isinstance(settings, dict):
                continue
            if module.split('#')[0] == 'clock' and not settings.get('locale'):
                locale_name = installed_locale(code)
                if locale_name:
                    settings['locale'] = locale_name
                elif settings.get('format') == '{:%a %d %b  %I:%M %p}':
                    settings['format'] = tr('{:%d/%m  %H:%M}', code=code)
            if module.split('#')[0] == 'hyprland/workspaces':
                icons = settings.get('format-icons')
                if isinstance(icons, dict):
                    for workspace, original in (('xetal-startup', 'Welcome'), ('magic', 'Stash')):
                        if icons.get(workspace) == original:
                            icons[workspace] = tr(original, code=code)
            for key in ('format', 'tooltip-format'):
                value = settings.get(key)
                if isinstance(value, str):
                    settings[key] = tr(value, code=code)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=instance, delete=False) as file:
        temporary = Path(file.name)
        try:
            json.dump(bars, file, ensure_ascii=False, indent=2)
            file.flush()
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
    return target
