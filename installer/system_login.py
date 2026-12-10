#!/usr/bin/python3
"""Administrator-only, reversible installation of the opt-in Fusion greeter.

Never starts/stops a desktop or edits another desktop's session configuration.
The selected desktop itself runs only after greetd's PAM authentication.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import pwd
import re
import shutil
import subprocess
import sys
import tempfile

BASE = Path('/var/lib/xetal-fusion-login')
CODE = Path('/usr/local/lib/xetal-fusion-login')
UNIT = 'xetal-fusion-login.service'
STATE = BASE/'installation.json'
POWER_POLICY = Path('/etc/polkit-1/rules.d/49-xetal-fusion-login.rules')
CONFIG = Path('/etc/xetal-fusion-login')
SYSTEM_PATHS = [CODE, Path('/etc/xetal-fusion-login'),
                POWER_POLICY,
                Path('/etc/systemd/system')/UNIT,
                Path('/etc/systemd/system/display-manager.service'),
                Path('/etc/systemd/system/default.target'), Path('/etc/pam.d/greetd'),
                Path('/etc/X11/default-display-manager'),
                Path('/etc/greetd/config.toml'), Path('/run/systemd/system/greetd.service'),
                Path('/etc/systemd/system/getty@tty1.service.d/99-xetal-autologin.conf')]


def run(command, **kwargs):
    return subprocess.run(command, check=True, **kwargs)


def write(path, text, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix='.fusion-', dir=path.parent)
    try:
        with os.fdopen(descriptor, 'wb' if isinstance(text, bytes) else 'w') as stream: stream.write(text)
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary): os.unlink(temporary)


class Backup:
    def __init__(self, destination, root=Path('/')):
        self.destination, self.root = destination, root
        self.entries = {}
        self.ownership = {}

    def save(self, path):
        relative = str(path).lstrip('/')
        if relative in self.entries: return
        actual = self.root/relative
        saved = self.destination/'files'/relative
        if actual.is_symlink(): kind = 'link'
        elif actual.is_dir(): kind = 'directory'
        elif actual.is_file(): kind = 'file'
        else: kind = 'missing'
        if kind != 'missing':
            stat = actual.lstat()
            self.ownership[relative] = [stat.st_uid, stat.st_gid]
            saved.parent.mkdir(parents=True, exist_ok=True)
            if kind == 'directory': shutil.copytree(actual, saved, symlinks=True)
            else: shutil.copy2(actual, saved, follow_symlinks=False)
        self.entries[relative] = kind

    def finish(self, metadata):
        write(self.destination/'manifest.json', json.dumps({'files': self.entries, 'ownership': self.ownership,
                                                          **metadata}, indent=2)+'\n', 0o600)

    @staticmethod
    def restore(destination, root=Path('/'), paths=None):
        manifest = json.loads((destination/'manifest.json').read_text())
        # Trusted administrator-owned manifest, but still reject path traversal.
        for relative, kind in manifest['files'].items():
            if paths is not None and relative not in paths: continue
            if Path(relative).is_absolute() or '..' in Path(relative).parts: raise ValueError('Invalid backup path')
            actual = root/relative
            if actual.is_symlink() or actual.is_file(): actual.unlink()
            elif actual.is_dir(): shutil.rmtree(actual)
            if kind != 'missing':
                saved = destination/'files'/relative
                actual.parent.mkdir(parents=True, exist_ok=True)
                if kind == 'directory': shutil.copytree(saved, actual, symlinks=True)
                else: shutil.copy2(saved, actual, follow_symlinks=False)
                owner = manifest.get('ownership', {}).get(relative)
                if owner is not None: os.chown(actual, *owner, follow_symlinks=False)
        return manifest


def original_additions(previous, destination):
    """Preserve pre-Fusion state for paths first managed by a later release.

    An old original backup will not contain the new power rule. Remember the
    first backup of that path so Restore original removes/restores it as well.
    Do not rewrite the original recovery snapshot.
    """
    additions = dict(previous.get('original_additions', {}))
    if previous.get('original_backup'):
        original = Path(previous['original_backup']).resolve(strict=True)
        if not original.is_relative_to((BASE/'backups').resolve()):
            raise RuntimeError('Invalid original Fusion sign-in backup.')
        original_files = json.loads((original/'manifest.json').read_text())['files']
        current_files = json.loads((destination/'manifest.json').read_text())['files']
        for relative in current_files:
            if relative not in original_files:
                additions.setdefault(relative, str(destination))
    return additions


def package_command(family):
    recipes = {
        'arch': ['pacman', '-S', '--needed', '--noconfirm', 'greetd', 'gnome-keyring', 'xorg-xinit'],
        'fedora': ['dnf', 'install', '-y', 'greetd', 'gnome-keyring', 'gnome-keyring-pam', 'xorg-x11-xinit'],
        'debian': ['apt-get', 'install', '-y', 'greetd', 'gnome-keyring', 'libpam-gnome-keyring', 'xinit'],
    }
    if family not in recipes: raise RuntimeError('Fusion sign-in supports the installer\'s Arch, Fedora and Debian targets.')
    return recipes[family]


def family():
    data = platform.freedesktop_os_release()
    names = [data.get('ID', ''), *data.get('ID_LIKE', '').split()]
    return next((group for group, values in [('arch', ('arch', 'cachyos', 'manjaro')),
                 ('fedora', ('fedora',)), ('debian', ('debian', 'ubuntu'))] if any(n in values for n in names)), None)


def keyring_pam(content, wallet=None, wallet_daemon=None):
    """Keep the distribution stack; add optional hooks, including partially configured cases."""
    for module in ['pam_gnome_keyring.so', *([wallet] if wallet else [])]:
        for kind in ('auth', 'session'):
            options = ['auto_start'] if kind == 'session' else []
            if kind == 'session' and module == wallet and wallet_daemon:
                options.append('kwalletd='+wallet_daemon)
            pattern = re.compile(r'^([ \t]*-?'+kind+r'[ \t]+[^\n#]*\b'+re.escape(module)+r'\b[^\n#]*)(.*)$', re.MULTILINE)
            match = pattern.search(content)
            if not match:
                content += '\n'+' '.join([kind, 'optional', module, *options])+'\n'
            elif kind == 'session':
                existing = match.group(1).split()
                missing = [option for option in options if not any(
                    token.split('=', 1)[0] == option.split('=', 1)[0] for token in existing)]
                if missing:
                    content = content[:match.start()]+match.group(1).rstrip()+' '+' '.join(missing)+' '+match.group(2)+content[match.end():]
    return content


def converter_path():
    source = Path(__file__).resolve().parents[1]/'config/hypr/compat/hypr_compat.py'
    return source if source.is_file() else Path(__file__).with_name('hypr_compat.py')


def greeter_compat():
    spec = importlib.util.spec_from_file_location('fusion_greeter_compat', converter_path())
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def lua_configuration(legacy):
    return greeter_compat().Renderer(CONFIG, {CONFIG/'hyprland.conf': legacy}).render()


def greeter_files(source):
    for name in ('__init__.py', 'app.py', 'keyring_session.py', 'launch.py', 'model.py',
                 'power.py', 'profile.py', 'protocol.py'):
        yield Path(name), source/'login'/name
    registry = json.loads((source/'language/languages.json').read_text())
    for code in registry:
        if not re.fullmatch(r'[a-z]{2,3}(?:_[A-Z]{2})?', code):
            raise ValueError('Invalid language code in the desktop registry.')
    for name in ('__init__.py', 'fusion_language.py', 'languages.json',
                 *(code+'.json' for code in registry if code != 'en_US')):
        path = Path('language')/name
        yield path, source/path
    fonts = set()
    for code, info in registry.items():
        if info.get('qt_catalog'):
            path = Path('language') / ('qtbase_' + code.split('_')[0] + '.qm')
            yield path, source/path
        for field in ('font_file', 'font_license'):
            if name := info.get(field):
                if not re.fullmatch(r'Noto[A-Za-z]+-(?:Regular\.(?:ttf|ttc)|LICENSE\.txt)', name):
                    raise ValueError('Invalid font filename in the desktop registry.')
                fonts.add(name)
    for name in sorted(fonts):
        yield Path('fonts')/name, source/'assets/fonts'/name


def install_greeter_files(source):
    for folder in (CODE/'language', CODE/'fonts'):
        folder.mkdir(exist_ok=True)
        folder.chmod(0o755)
    for relative, original in greeter_files(source):
        write(CODE/relative, original.read_bytes(), 0o755 if relative == Path('launch.py') else 0o644)


def runtime_identity(source):
    version = subprocess.check_output(['/usr/bin/Hyprland', '--version'], text=True)
    match = re.search(r'Hyprland\s+(\d+\.\d+\.\d+).*?at commit ([a-f0-9]{40})', version)
    if not match: raise RuntimeError('Cannot identify the installed greeter compositor.')
    notices = source/'runtime/notices/.build/xetal-startup-notices.so'
    data = notices.read_bytes()
    if match[2].encode() not in data:
        raise RuntimeError('The greeter adapter was not built for the installed Hyprland. Build the matching desktop first.')
    interface = hashlib.sha256()
    for relative, original in greeter_files(source):
        interface.update(relative.as_posix().encode() + b'\0' + hashlib.sha256(original.read_bytes()).digest())
    return {'version': match[1], 'commit': match[2], 'adapter_sha256': hashlib.sha256(data).hexdigest(),
            'interface_sha256': interface.hexdigest(),
            'config_sha256': hashlib.sha256(configuration()[CONFIG/'hyprland.conf'].encode()).hexdigest(),
            'configuration': 'lua' if tuple(map(int, match[1].split('.')[:2])) >= (0, 57) else 'conf'}


def session_script(modern=False):
    exit_command = "'hl.dsp.exit()'" if modern else 'exit'
    return '''#!/bin/sh
/usr/bin/python3 /usr/local/lib/xetal-fusion-login/app.py
result=$?
# A successful start_session takes effect when this greeter compositor exits.
/usr/bin/hyprctl dispatch '''+exit_command+''' >/dev/null 2>&1
exit "$result"
'''


def configuration(greetd_binary='/usr/bin/greetd', modern=False):
    result = {
        Path('/etc/xetal-fusion-login/greetd.toml'): '''[terminal]
vt = 1
switch = true
[general]
source_profile = false
[default_session]
command = "/usr/bin/start-hyprland -- --config /etc/xetal-fusion-login/hyprland.conf"
user = "fusion-greeter"
''',
        Path('/etc/xetal-fusion-login/hyprland.conf'): '''# Dedicated sign-in compositor: no user desktop, terminals or key bindings.
# Same narrowly scoped startup reminder adapter as the pinned desktop runtime.
plugin = /usr/local/lib/xetal-fusion-login/xetal-startup-notices.so
ecosystem:no_update_news = true
ecosystem:no_donation_nag = true
monitor = , preferred, auto, auto
exec-once = /usr/local/lib/xetal-fusion-login/greeter-session.sh
env = QT_QPA_PLATFORM,wayland
env = XDG_CURRENT_DESKTOP,Hyprland
env = XDG_SESSION_TYPE,wayland
general {
    border_size = 0
    gaps_in = 0
    gaps_out = 0
}
decoration {
    rounding = 0
    shadow {
        enabled = false
    }
}
animations {
    enabled = false
}
misc {
    disable_hyprland_logo = true
    disable_splash_rendering = true
    disable_hyprland_guiutils_check = true
    force_default_wallpaper = 0
    background_color = rgb(101820)
}
input {
    kb_layout = us
}
''',
        POWER_POLICY: '''// Power controls for the local, active Fusion sign-in screen only.
// Other sessions and shutdown inhibitors retain logind's normal protections.
polkit.addRule(function(action, subject) {
    if (subject.user === "fusion-greeter" && subject.local && subject.active &&
        (action.id === "org.freedesktop.login1.power-off" ||
         action.id === "org.freedesktop.login1.reboot")) {
        return polkit.Result.YES;
    }
});
''',
        Path('/etc/systemd/system')/UNIT: '''[Unit]
Description=Hyper Fusion sign-in
After=systemd-user-sessions.service plymouth-quit-wait.service
Conflicts=getty@tty1.service
After=getty@tty1.service
[Service]
ExecStart=@GREETD@ --config /etc/xetal-fusion-login/greetd.toml
Restart=on-failure
RestartSec=2
IgnoreSIGPIPE=no
SendSIGHUP=yes
KillMode=mixed
TimeoutStopSec=30
[Install]
WantedBy=graphical.target
Alias=display-manager.service
'''.replace('@GREETD@', greetd_binary)}
    if modern:
        result[CONFIG/'greetd.toml'] = result[CONFIG/'greetd.toml'].replace('hyprland.conf', 'hyprland.lua')
        result[CONFIG/'hyprland.lua'] = lua_configuration(result[CONFIG/'hyprland.conf'])
    return result


def validate_runtime(modern):
    path = CONFIG/('hyprland.lua' if modern else 'hyprland.conf')
    # A sudo/runuser check has no logind runtime directory. Do not borrow the
    # active greeter's sockets or depend on that account already being logged in.
    greeter = pwd.getpwnam('fusion-greeter')
    with tempfile.TemporaryDirectory(prefix='fusion-greeter-verify-') as runtime:
        os.chown(runtime, greeter.pw_uid, greeter.pw_gid)
        try:
            checked = run(['runuser', '-u', 'fusion-greeter', '--', 'env',
                           'XDG_RUNTIME_DIR='+runtime, '/usr/bin/Hyprland',
                           '--verify-config', '--config', str(path)], capture_output=True, text=True, errors='replace')
        except subprocess.CalledProcessError as error:
            diagnostic = ((error.stdout or '') + (error.stderr or '')).strip()
            raise RuntimeError('The greeter configuration did not validate (exit '+str(error.returncode)+'):\n'+
                               (diagnostic or str(error))) from error
    if 'config ok' not in checked.stdout:
        raise RuntimeError('The greeter configuration did not validate:\n'+checked.stdout+checked.stderr)


def refresh_runtime(source):
    """Keep an already enabled greeter paired with its upgraded compositor.

    No accounts, PAM, services, enablement links or default target are changed.
    Retain the administrator's legacy settings as the source for generated Lua.
    """
    source = source.resolve(strict=True)
    previous = json.loads(STATE.read_text())
    if previous.get('enabled') is not True:
        raise RuntimeError('Fusion sign-in is not enabled; runtime refresh will not enable it.')
    identity = runtime_identity(source)
    modern = identity['configuration'] == 'lua'
    import tomllib
    original = (CONFIG/'greetd.toml').read_text()
    config = tomllib.loads(original)
    command = config.get('default_session', {}).get('command', '')
    if config.get('default_session', {}).get('user') != 'fusion-greeter':
        raise RuntimeError('The greeter account was changed externally; keeping its configuration.')
    active = next((str(CONFIG/name) for name in ('hyprland.conf', 'hyprland.lua') if str(CONFIG/name) in command), None)
    if active is None or original.count(active) != 1:
        raise RuntimeError('The greeter startup command was customized; cannot select its runtime configuration.')
    legacy = (CONFIG/'hyprland.conf').read_text()
    rendered = lua_configuration(legacy) if modern else greeter_compat().with_donation_default(legacy)
    backups = BASE/'backups'; backups.mkdir(exist_ok=True, mode=0o700)
    destination = Path(tempfile.mkdtemp(prefix=datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-runtime-'), dir=backups))
    backup = Backup(destination)
    for path in (CODE, CONFIG, STATE): backup.save(path)
    backup.finish({'kind': 'runtime-refresh'})
    print('Fusion sign-in runtime backup: '+str(destination), flush=True)
    try:
        if identity.get('interface_sha256') != previous.get('runtime', {}).get('interface_sha256'):
            install_greeter_files(source)
        write(CODE/'xetal-startup-notices.so', (source/'runtime/notices/.build/xetal-startup-notices.so').read_bytes())
        write(CODE/'greeter-session.sh', session_script(modern), 0o755)
        write(CODE/'hypr_compat.py', converter_path().read_bytes())
        write(CODE/'system_setup.py', Path(__file__).read_bytes(), 0o755)
        target = CONFIG/('hyprland.lua' if modern else 'hyprland.conf')
        write(target, rendered)
        write(CONFIG/'greetd.toml', original.replace(active, str(target)))
        validate_runtime(modern)
        write(STATE, json.dumps({**previous, 'latest_backup': str(destination), 'runtime': identity}, indent=2)+'\n')
    except BaseException:
        Backup.restore(destination)
        print('Greeter refresh failed; its previous files were restored.', file=sys.stderr)
        raise
    print('XETAL_LOGIN_TRANSACTION '+str(destination), flush=True)
    print('Fusion sign-in matches Hyprland '+identity['version']+'. No session was restarted.', flush=True)
    return destination


def install(source, username, skip_packages=False):
    source = source.resolve(strict=True)
    account = pwd.getpwnam(username)
    if account.pw_uid < 1000: raise RuntimeError('Select a regular desktop account.')
    if not (source/'login/app.py').is_file(): raise RuntimeError('Missing Fusion sign-in source files.')
    notices = source/'runtime/notices/.build/xetal-startup-notices.so'
    if not notices.is_file():
        raise RuntimeError('Build the Fusion desktop before installing sign-in; the matching startup adapter is missing.')
    identity = runtime_identity(source)
    modern = identity['configuration'] == 'lua'
    BASE.mkdir(parents=True, exist_ok=True, mode=0o755)
    backups = BASE/'backups'; backups.mkdir(exist_ok=True, mode=0o700)
    backups.chmod(0o700)
    destination = Path(tempfile.mkdtemp(prefix=datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-'), dir=backups))
    previous = json.loads(STATE.read_text()) if STATE.is_file() else {}
    backup = Backup(destination)
    paths = [*SYSTEM_PATHS, STATE, Path(account.pw_dir)/'.zprofile']
    manager = Path('/etc/systemd/system/display-manager.service')
    previous_manager = manager.resolve().name if manager.is_symlink() else None
    # Include every enablement link that disabling the old manager may remove.
    for path in Path('/etc/systemd/system').rglob('*'):
        if path.is_symlink() and path.resolve().name in filter(None, (previous_manager, 'greetd.service', UNIT)):
            paths.append(path)
    # The new enablement link must also be recorded when it did not exist.
    paths.append(Path('/etc/systemd/system/graphical.target.wants')/UNIT)
    for path in paths: backup.save(path)
    metadata = {'previous_target': subprocess.check_output(['systemctl', 'get-default'], text=True).strip(),
                'previous_manager': previous_manager}
    backup.finish(metadata)
    print('Fusion sign-in backup: '+str(destination), flush=True)
    try:
        additions = original_additions(previous, destination)
        if not skip_packages:
            # Package post-install scripts must not start a second greeter in this session.
            run(['systemctl', 'mask', '--runtime', 'greetd.service'])
            try: run(package_command(family()), env={**os.environ, 'DEBIAN_FRONTEND': 'noninteractive'})
            finally:
                runtime_mask = Path('/run/systemd/system/greetd.service')
                if runtime_mask.is_symlink(): runtime_mask.unlink()
                saved_mask = destination/'files/run/systemd/system/greetd.service'
                if saved_mask.is_symlink(): shutil.copy2(saved_mask, runtime_mask, follow_symlinks=False)
                run(['systemctl', 'daemon-reload'])
        greetd_binary = shutil.which('greetd')
        if not greetd_binary or not shutil.which('gnome-keyring-daemon'):
            raise RuntimeError('Fusion sign-in needs greetd and GNOME Keyring. Install them and retry.')
        try: greeter = pwd.getpwnam('fusion-greeter')
        except KeyError:
            run(['useradd', '--system', '--create-home', '--home-dir', str(BASE/'greeter'),
                 '--shell', '/bin/sh', 'fusion-greeter'])
            greeter = pwd.getpwnam('fusion-greeter')
        CODE.mkdir(parents=True, exist_ok=True, mode=0o755)
        CODE.chmod(0o755)
        install_greeter_files(source)
        # Never load a user-writable plugin into the system greeter. Setup has
        # already built this adapter against the selected compositor headers.
        write(CODE/'xetal-startup-notices.so', notices.read_bytes())
        shutil.copy2(__file__, CODE/'system_setup.py'); os.chmod(CODE/'system_setup.py', 0o755)
        write(CODE/'hypr_compat.py', converter_path().read_bytes())
        shutil.copy2(source/'theme/palettes.json', CODE/'palettes.json')
        shutil.copy2(source/'theme/assets/account.gif', CODE/'account.gif')
        (CODE/'palettes.json').chmod(0o644); (CODE/'account.gif').chmod(0o644)
        for item in (source/'assets/fonts').glob('Inter-*'):
            shutil.copy2(item, CODE/'fonts'/item.name)
            (CODE/'fonts'/item.name).chmod(0o644)
        write(CODE/'greeter-session.sh', session_script(modern), 0o755)
        for path, text in configuration(greetd_binary, modern).items(): write(path, text)
        validate_runtime(modern)
        # Catch missing Qt modules and unreadable system-owned code before enabling boot changes.
        run(['runuser', '-u', 'fusion-greeter', '--', '/usr/bin/python3', '-c',
             'import sys; sys.path.insert(0, "/usr/local/lib/xetal-fusion-login"); import app'])
        pam = Path('/etc/pam.d/greetd')
        if not pam.is_file(): raise RuntimeError('The greetd package did not supply its PAM configuration.')
        content = pam.read_text()
        wallet = None
        for module in ('pam_kwallet5.so', 'pam_kwallet6.so'):
            if any((Path(folder)/module).is_file() for folder in
                    ('/usr/lib/security', '/usr/lib64/security', '/usr/lib/x86_64-linux-gnu/security')):
                wallet = module
                break
        # New KDE uses ksecretd for the PAM credential handoff; kwalletd6 is a
        # compatibility frontend. Keep any explicit distribution/admin choice.
        updated = keyring_pam(content, wallet, shutil.which('ksecretd') if wallet else None)
        if updated != content: write(pam, updated)
        profiles = BASE/'profiles'; profiles.mkdir(exist_ok=True, mode=0o755)
        for entry in pwd.getpwall():
            if not 1000 <= entry.pw_uid < 65534 or Path(entry.pw_shell).name in ('false', 'nologin'): continue
            folder = profiles/str(entry.pw_uid)
            folder.mkdir(exist_ok=True, mode=0o755); os.chown(folder, entry.pw_uid, entry.pw_gid)
            # Read/copy each person's artwork with that person's permissions, never root's.
            run(['runuser', '-u', entry.pw_name, '--', '/usr/bin/python3', str(CODE/'profile.py'),
                 '--root', str(Path(entry.pw_dir)/'.config/hypr'), '--destination', str(folder)])
        # Render as the real greeter account: check Qt, fonts, palettes and artwork permissions.
        # This is a non-authenticating offscreen preview; it never opens a login session.
        run(['runuser', '-u', 'fusion-greeter', '--', 'env', 'QT_QPA_PLATFORM=offscreen',
             '/usr/bin/python3', str(CODE/'app.py'), '--preview', '--output',
             str(Path(greeter.pw_dir)/'.cache/fusion-sign-in-preview.png')])
        # Migrate only the exact tty1 autologin files created earlier for this VM.
        old_dropin = Path('/etc/systemd/system/getty@tty1.service.d/99-xetal-autologin.conf')
        old_dropin.unlink(missing_ok=True)
        zprofile = Path(account.pw_dir)/'.zprofile'
        if zprofile.is_file():
            content = zprofile.read_text()
            begin, end = '# BEGIN xetal tty1 Hyprland autostart', '# END xetal tty1 Hyprland autostart'
            if begin in content and end in content:
                before, rest = content.split(begin, 1)
                _, after = rest.split(end, 1)
                write(zprofile, before+after, zprofile.stat().st_mode & 0o777)
                os.chown(zprofile, account.pw_uid, account.pw_gid)
        for unit in dict.fromkeys(filter(None, (previous_manager, 'greetd.service'))):
            if unit != UNIT: run(['systemctl', 'disable', unit])
        run(['systemctl', 'daemon-reload'])
        run(['systemctl', 'enable', UNIT])
        run(['systemctl', 'set-default', 'graphical.target'])
        write(STATE, json.dumps({'enabled': True, 'original_backup': previous.get('original_backup', str(destination)),
                               'original_additions': additions,
                               'latest_backup': str(destination), 'user': username, 'runtime': identity}, indent=2)+'\n')
        print('Fusion sign-in is ready for the next boot. The current desktop was not restarted.', flush=True)
        print('Recovery: sudo /usr/local/lib/xetal-fusion-login/system_setup.py --restore original', flush=True)
    except BaseException:
        Backup.restore(destination)
        run(['systemctl', 'daemon-reload'])
        print('Fusion sign-in setup failed; original configuration restored.', file=sys.stderr)
        raise


def restore(value):
    additions = {}
    if value == 'original':
        state = json.loads(STATE.read_text())
        value = state['original_backup']
        additions = state.get('original_additions', {})
    destination = Path(value).resolve(strict=True)
    if not destination.is_relative_to((BASE/'backups').resolve()): raise RuntimeError('Select a Fusion sign-in backup.')
    # Validate all extra records before restoring any file.
    extra = []
    for relative, saved in additions.items():
        record = Path(saved).resolve(strict=True)
        if not record.is_relative_to((BASE/'backups').resolve()): raise RuntimeError('Invalid Fusion sign-in backup.')
        manifest = json.loads((record/'manifest.json').read_text())
        if relative not in manifest['files']: raise RuntimeError('Incomplete Fusion sign-in backup.')
        extra.append((relative, record))
    for relative, record in extra:
        Backup.restore(record, paths={relative})
    Backup.restore(destination)
    run(['systemctl', 'daemon-reload'])
    print('Previous login configuration restored. Reboot when ready. Backups remain at '+str(destination))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--user')
    parser.add_argument('--skip-packages', action='store_true')
    parser.add_argument('--restore')
    parser.add_argument('--refresh-runtime', action='store_true')
    args = parser.parse_args()
    if os.geteuid() != 0: raise RuntimeError('Run this system configuration step with sudo.')
    os.umask(0o022)
    if not args.restore and not (args.source and (args.user or args.refresh_runtime)):
        parser.error('--source and --user, or --restore, are required')
    BASE.mkdir(parents=True, exist_ok=True, mode=0o755)
    with (BASE/'setup.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.restore: restore(args.restore)
        elif args.refresh_runtime: refresh_runtime(args.source)
        else: install(args.source, args.user, args.skip_packages)


if __name__ == '__main__':
    try: main()
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        print('Fusion sign-in: '+str(error), file=sys.stderr)
        raise SystemExit(1)
