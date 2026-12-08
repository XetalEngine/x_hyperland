"""Display language for the Hyper Fusion desktop and its offline installer."""
from __future__ import annotations

from contextlib import contextmanager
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


def match_locale(candidate):
    tag = candidate.split('.')[0].split('@')[0].replace('-', '_').lower()
    while tag:
        for code, info in LANGUAGES.items():
            names = (code, code.partition('_')[0], *info.get('aliases', ()))
            if any(tag == name.lower() for name in names):
                return code
        tag = tag.rpartition('_')[0]
    return None


def preference_path():
    config = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
    return config / 'hypr/control_center/state/language'


def system_language(environment=None):
    env = os.environ if environment is None else environment
    candidates = [*env.get('LANGUAGE', '').split(':'), env.get('LC_ALL') or env.get('LC_MESSAGES') or env.get('LANG', '')]
    for candidate in candidates:
        code = match_locale(candidate)
        if code:
            return code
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


def gettext_language(code):
    return ':'.join((code, *LANGUAGES[code].get('fallbacks', ())))


def apply_session_language(environment, code):
    environment['LANGUAGE'] = gettext_language(code)
    name = installed_locale(code)
    if name:
        environment['LC_MESSAGES'] = name
        if not environment.get('LANG'):
            environment['LANG'] = name


@contextmanager
def user_directory_config(code, config_dirs, root=Path('/')):
    """Supply missing XDG folder translations when initializing a new account."""
    names = LANGUAGES.get(code, {}).get('user_dirs', {})
    locale_dir = root / 'usr/share/locale'
    if not names or any((locale_dir / tag / 'LC_MESSAGES/xdg-user-dirs.mo').is_file()
                        for tag in gettext_language(code).split(':')):
        yield config_dirs
        return
    candidates = (root / path.lstrip('/') / 'user-dirs.defaults'
                  for path in config_dirs.split(':') if path.startswith('/'))
    defaults = next((path for path in candidates if path.is_file()), None)
    if defaults is None:
        yield config_dirs
        return
    # Replace only stock folder names. Keep disabled entries, custom paths and system opt-outs.
    lines = []
    for line in defaults.read_text(encoding='utf-8').splitlines():
        key, separator, value = line.partition('=')
        if separator and not key.lstrip().startswith('#') and value.strip() in names:
            line = key + '=' + names[value.strip()]
        lines.append(line)
    with tempfile.TemporaryDirectory(prefix='fusion-user-dirs-', dir=root / 'tmp') as temporary:
        folder = Path(temporary)
        config = folder / 'user-dirs.defaults'
        config.write_text('\n'.join(lines) + '\n', encoding='utf-8')
        config.chmod(0o644)
        folder.chmod(0o755)  # The target user reads this root-created directory during installation.
        yield '/' + str(folder.relative_to(root)) + ':' + config_dirs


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


def load_display_font(app, code):
    from PyQt6.QtGui import QFontDatabase, QGuiApplication
    if not isinstance(app, QGuiApplication):
        return
    if not app.property('fusionDisplayFontLoaded'):
        directories = (DIRECTORY.parent / 'assets/fonts', DIRECTORY.parent / 'assets/installer',
                       DIRECTORY.parent / 'fonts')
        for name in dict.fromkeys(info['font_file'] for info in LANGUAGES.values() if 'font_file' in info):
            for directory in directories:
                font = directory / name
                if font.is_file() and QFontDatabase.addApplicationFont(str(font)) >= 0:
                    break
        app.setProperty('fusionDisplayFontLoaded', True)
    if hasattr(QFontDatabase, 'addApplicationFallbackFontFamily'):
        from PyQt6.QtCore import QChar, QLocale
        previous = app.property('fusionFontLanguage')
        if previous == code:
            return
        for language, change in ((previous, QFontDatabase.removeApplicationFallbackFontFamily),
                                 (code, QFontDatabase.addApplicationFallbackFontFamily)):
            info = LANGUAGES.get(language, {})
            if 'font' in info:
                script = QLocale(language).script()
                if script == QLocale.Script.ArabicScript:
                    scripts = (QChar.Script.Script_Arabic,)
                elif script == QLocale.Script.JapaneseScript:
                    scripts = (QChar.Script.Script_Han, QChar.Script.Script_Hiragana, QChar.Script.Script_Katakana)
                elif script == QLocale.Script.KoreanScript:
                    scripts = (QChar.Script.Script_Han, QChar.Script.Script_Hangul)
                else:
                    scripts = (QChar.Script.Script_Han,)
                for writing_system in scripts:
                    change(writing_system, info['font'])
        app.setProperty('fusionFontLanguage', code)


def install_qt(app, code=None):
    from PyQt6.QtCore import QLibraryInfo, QLocale, QTranslator
    from PyQt6.QtGui import QGuiApplication
    code = code or current_language()
    activate(code)
    QLocale.setDefault(QLocale(code))
    load_display_font(app, code)
    old = getattr(app, '_fusion_qt_translator', None)
    if old is not None:
        app.removeTranslator(old)
        old.deleteLater()
    translator = QTranslator(app)
    directory = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    fallback = LANGUAGES[code].get('qt_fallback')
    if (translator.load(QLocale(code), 'qtbase', '_', directory) or
            (fallback and translator.load(QLocale(fallback), 'qtbase', '_', directory)) or
            translator.load(QLocale(code), 'qtbase', '_', str(DIRECTORY))):
        app.installTranslator(translator)
    app._fusion_qt_translator = translator
    if isinstance(app, QGuiApplication):
        app.setLayoutDirection(QLocale(code).textDirection())
