#!/usr/bin/python3
"""Finish an existing wallet login after the compositor has its display socket.

Only service ownership and wallet filenames are inspected. Never read secrets,
change browser flags, migrate wallets, or replace an active Secret Service.
"""
from __future__ import annotations
import argparse
import configparser
import fcntl
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
import time

SECRETS = 'org.freedesktop.secrets'
KSECRET = 'org.kde.secretservicecompat'
WALLETS = {'kwalletd6': 'org.kde.kwalletd6', 'kwalletd5': 'org.kde.kwalletd5'}
PAM_HELPERS = ('/usr/lib/pam_kwallet_init', '/usr/libexec/pam_kwallet_init',
               '/usr/share/libpam-kwallet-common/pam_kwallet_init',
               '/usr/lib/x86_64-linux-gnu/libexec/pam_kwallet_init')
WAIT_SECONDS = 3


def owner(name, environment):
    # Ask D-Bus itself: this must not activate a keyring as a side effect.
    result = subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.freedesktop.DBus',
        '--object-path', '/org/freedesktop/DBus', '--method',
        'org.freedesktop.DBus.GetConnectionUnixProcessID', name], env=environment,
        capture_output=True, text=True, timeout=WAIT_SECONDS)
    if result.returncode and 'org.freedesktop.DBus.Error.NameHasNoOwner' in result.stderr:
        return None
    match = re.fullmatch(r'\(uint32 (\d+),\)\s*', result.stdout)
    if result.returncode or not match:
        raise RuntimeError('Wallet service ownership could not be checked.')
    return int(match[1])


def wallet_owner(pid):
    try:
        process = Path('/proc')/str(pid)
        return process.stat().st_uid == os.getuid() and (process/'exe').resolve().name in (*WALLETS, 'ksecretd')
    except OSError:
        return False


def external_owner(environment):
    pid = owner(SECRETS, environment)
    return pid is not None and not wallet_owner(pid)


def wallet_enabled(environment):
    home = Path(environment['HOME'])
    folders = [Path(environment.get('XDG_CONFIG_HOME') or home/'.config'),
               *(Path(p) for p in (environment.get('XDG_CONFIG_DIRS') or '/etc/xdg').split(':') if p)]
    for folder in folders:
        path = folder/'kwalletrc'
        parser = configparser.ConfigParser(interpolation=None, strict=False)
        try:
            if not path.is_file():
                continue
            parser.read_string(path.read_text())
            if parser.has_section('Wallet'):
                for key, value in parser.items('Wallet'):
                    if key.split('[', 1)[0] == 'enabled':
                        return value.strip().lower() not in ('false', '0', 'no', 'off')
        except (OSError, UnicodeError, configparser.Error):
            # An unreadable preference must not authorize a different provider.
            raise RuntimeError('KWallet preferences could not be checked.') from None
    return True


def pam_socket(environment):
    path = environment.get('PAM_KWALLET5_LOGIN', '')
    if not path or not Path(path).is_absolute():
        return None
    try:
        info = Path(path).lstat()
        return path if stat.S_ISSOCK(info.st_mode) and info.st_uid == os.getuid() else None
    except OSError:
        return None


def existing_wallet(environment):
    home = Path(environment['HOME'])
    data = Path(environment.get('XDG_DATA_HOME') or home/'.local/share')
    # KWallet 5/6 and the older KDE data locations. Inspect filenames only.
    return any(any(folder.glob('*.kwl')) for folder in
               (data/'kwalletd', home/'.kde/share/apps/kwallet', home/'.kde4/share/apps/kwallet'))


def wallet_program(environment):
    if not wallet_enabled(environment):
        return None
    return next((path for name in WALLETS if (path := shutil.which(name, path=environment.get('PATH')))), None)


def finish_pam(environment):
    if not pam_socket(environment):
        return False
    helper = shutil.which('pam_kwallet_init', path=environment.get('PATH')) or next(
        (p for p in PAM_HELPERS if Path(p).is_file() and os.access(p, os.X_OK)), None)
    if not helper:
        print('KWallet login helper is unavailable; the wallet may ask to be unlocked.', flush=True)
        return False
    # The distribution helper can wait on socat. Bound the whole process group
    # and discard its output: the environment handoff is not diagnostic data.
    with subprocess.Popen([helper], env=environment, stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                          start_new_session=True) as child:
        try:
            success = child.wait(timeout=WAIT_SECONDS) == 0
        except subprocess.TimeoutExpired:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            child.wait()
            success = False
    if not success:
        print('KWallet login handoff did not finish; continuing desktop startup.', flush=True)
    return success


def wait_owner(name, environment, child=None):
    deadline = time.monotonic()+WAIT_SECONDS
    while time.monotonic() < deadline:
        if owner(name, environment) is not None:
            return True
        if child is not None and child.poll() is not None:
            return False
        time.sleep(.1)
    return False


def start_wallet(program, name, environment):
    if owner(name, environment) is not None:
        return True
    if external_owner(environment):
        return False
    # The display is ready here. These are shared user services, not children
    # to terminate in session.sh's cleanup; KWallet owns its own lifetime.
    child = subprocess.Popen([program], env=environment, stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return wait_owner(name, environment, child)


def start_gnome(environment):
    if owner(SECRETS, environment) is not None:
        return 'existing'
    program = shutil.which('gnome-keyring-daemon', path=environment.get('PATH'))
    if not program:
        return 'unavailable'
    result = subprocess.run([program, '--start', '--components=secrets'], env=environment,
        capture_output=True, text=True, timeout=WAIT_SECONDS)
    if result.returncode:
        raise RuntimeError('GNOME Keyring did not start; continuing desktop startup.')
    for line in result.stdout.splitlines():
        key, separator, value = line.partition('=')
        if separator and key == 'GNOME_KEYRING_CONTROL':
            environment[key] = value.rstrip(';')
    return 'gnome'


def before_desktop(desktop, environment):
    # Plasma completes its own PAM handoff; HyperFusion does it below once
    # Wayland is ready. Do not let this launcher preempt either with GNOME.
    if {'kde', 'hyprland'} & set(desktop.lower().split(':')):
        return 'deferred'
    return start_gnome(environment)


def initialize(environment):
    if external_owner(environment):
        return 'existing'
    program = wallet_program(environment)
    if program:
        name = WALLETS[Path(program).name]
        # An installed library alone does not select a new credential store.
        # PAM, an existing wallet, or a running KWallet establishes intent.
        if pam_socket(environment) or existing_wallet(environment) or owner(name, environment) is not None:
            backend = shutil.which('ksecretd', path=environment.get('PATH')) if Path(program).name == 'kwalletd6' else None
            backend_name = KSECRET if backend else name
            # Reuse a running backend, including one owned by another login.
            # A second PAM instance can replace it in recent KDE releases.
            if owner(backend_name, environment) is None and finish_pam(environment):
                wait_owner(backend_name, environment)
            # Modern KDE splits its credential backend from the compatibility
            # daemon. Start that backend first, before anything activates GNOME.
            if backend and not start_wallet(backend, backend_name, environment):
                return 'pending'
            return 'kwallet' if start_wallet(program, name, environment) else 'pending'
    # Preserve the Fusion sign-in fallback for fresh installations. Other
    # display managers continue to own their existing keyring setup.
    if environment.get('XETAL_FUSION_SIGNIN') == '1':
        return start_gnome(environment)
    return 'unchanged'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--session', action='store_true', required=True)
    parser.parse_args()
    environment = dict(os.environ)
    runtime, signature = environment.get('XDG_RUNTIME_DIR', ''), environment.get('HYPRLAND_INSTANCE_SIGNATURE', '')
    if (not Path(runtime).is_absolute() or not re.fullmatch(r'[A-Za-z0-9_-]+', signature)
            or not environment.get('WAYLAND_DISPLAY') or not environment.get('HOME') or os.getuid() == 0):
        return 0
    instance = Path(runtime)/'hypr'/signature
    if not (instance/'.socket.sock').is_socket():
        return 0
    try:
        with (instance/'keyring-session.lock').open('a') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return 0
            print('Wallet startup: '+initialize(environment), flush=True)
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        # Do not print commands, their output, or the authentication environment.
        print('Wallet startup could not complete ('+type(error).__name__+'); continuing desktop startup.', flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
