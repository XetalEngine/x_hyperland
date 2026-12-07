"""Display language for the Hyper Fusion desktop and its offline installer."""
from __future__ import annotations

from functools import lru_cache
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

DIRECTORY = Path(__file__).resolve().parent
LANGUAGES = json.loads((DIRECTORY / 'languages.json').read_text(encoding='utf-8'))
DEFAULT = 'en_US'


def preference_path():
    config = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
    return config / 'hypr/control_center/state/language'


def system_language(environment=None):
    env = os.environ if environment is None else environment
    candidates = [*env.get('LANGUAGE', '').split(':'), env.get('LC_ALL') or env.get('LC_MESSAGES') or env.get('LANG', '')]
    for candidate in candidates:
        code = candidate.split('.')[0].split('@')[0].replace('-', '_')
        if code in LANGUAGES:
            return code
        language = code.partition('_')[0]
        for supported in LANGUAGES:
            if supported.partition('_')[0] == language:
                return supported
    return DEFAULT


def sign_in_language(paths=(Path('/etc/locale.conf'), Path('/etc/default/locale'))):
    """greetd starts the sign-in compositor with a minimal environment."""
    for path in paths:
        try:
            lines = path.read_text(encoding='utf-8').splitlines()
        except (OSError, UnicodeError):
            continue
        settings = {}
        for line in lines:
            try:
                words = shlex.split(line, comments=True)
            except ValueError:
                continue
            if words[:1] == ['export']:
                words = words[1:]
            if len(words) == 1:
                key, _, value = words[0].partition('=')
                if key in ('LANG', 'LANGUAGE', 'LC_MESSAGES', 'LC_ALL') and value:
                    settings[key] = value
        if settings:
            return system_language(settings)
    return system_language()


def saved_language():
    try:
        code = preference_path().read_text(encoding='utf-8').strip()
    except (OSError, UnicodeError):
        return None
    return code if code in LANGUAGES else None


def current_language():
    return saved_language() or system_language()


@lru_cache(maxsize=None)
def installed_locale(code):
    name = LANGUAGES[code]['locale']
    try:
        available = subprocess.check_output(['/usr/bin/locale', '-a'], text=True, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    locales = {item.casefold().replace('-', '') for item in available.splitlines()}
    return name if name.casefold().replace('-', '') in locales else None


def apply_session_language(environment, code):
    environment['LANGUAGE'] = code
    name = installed_locale(code)
    if name:
        environment['LC_MESSAGES'] = name
        if not environment.get('LANG'):
            environment['LANG'] = name


def save_language(code):
    if code not in LANGUAGES:
        raise ValueError('Unsupported display language')
    path = preference_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        try:
            file.write(code + '\n')
            file.flush()
            os.fsync(file.fileno())
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


@lru_cache(maxsize=None)
def catalog(code):
    if code == DEFAULT or code not in LANGUAGES:
        return {}
    try:
        return json.loads((DIRECTORY / (code + '.json')).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


# Construct each window in one language. A preview or the ISO picker can choose
# a language for this process without changing the signed-in user's preference.
_active = None


def activate(code):
    global _active
    if code not in LANGUAGES:
        raise ValueError('Unsupported display language')
    _active = code


def tr(source, *, code=None):
    global _active
    if code is None and _active is None:
        _active = current_language()
    return catalog(code or _active).get(source, source)


def pgettext(context, source, *, code=None):
    """Match the original label and its owner before translating an editable default."""
    key = context + '\x04' + source
    value = tr(key, code=code)
    return source if value == key else value


def install_qt(app, code=None):
    from PyQt6.QtCore import QLibraryInfo, QLocale, QTranslator
    code = code or current_language()
    activate(code)
    QLocale.setDefault(QLocale(code))
    old = getattr(app, '_fusion_qt_translator', None)
    if old is not None:
        app.removeTranslator(old)
        old.deleteLater()
    translator = QTranslator(app)
    if translator.load(QLocale(code), 'qtbase', '_', QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(translator)
    app._fusion_qt_translator = translator
