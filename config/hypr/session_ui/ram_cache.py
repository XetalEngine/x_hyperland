"""Per-user opt-outs for the desktop UI preloader."""
from pathlib import Path
import hashlib
import os
import subprocess

ROOT = Path(__file__).resolve().parents[1]
APPS = {
    'apps': 'Start Menu',
    'panel': 'Control Panel',
    'kvm': 'KVM Settings',
    'settings': 'Fusion Settings',
    'files': 'Fusion Files',
    'wallpaper': 'Wallpaper Switcher',
    'quick': 'Taskbar Quick Panels',
    'clipboard': 'Clipboard History',
}
TOOLS = {
    'apps': ('xetal-launcher.sock', 'launcher.sh'),
    'settings': ('control-center.sock', 'control-center.sh'),
    'panel': ('.xpanel.sock', 'control-panel.sh'),
    'kvm': ('kvm-settings.sock', 'kvm-settings.sh'),
    'files': (None, 'files.sh'),
    'wallpaper': ('wallpaper.sock', 'wallpaper-browser.sh'),
    'quick': ('fusion-quick-panel.sock', 'quick-panel.sh'),
    'clipboard': ('.clip.sock', 'clipboard-history.sh'),
}


def socket_name(name, root=ROOT):
    if name != 'files':
        return TOOLS[name][0]
    # Match cache.cpp. An updated executable gets its own prepared process
    # while existing windows and transfers finish in the previous one.
    try:
        executable = (root / 'file_manager/.build/xetal-files').stat()
    except FileNotFoundError:
        return None
    identity = f'{executable.st_dev}:{executable.st_ino}'.encode('ascii')
    return 'ff-' + hashlib.sha256(identity).hexdigest()[:14]


def opt_out(name, root):
    if name not in APPS and name != 'artwork':
        raise ValueError(f'Unknown cached application: {name}')
    return root / 'control_center/state/ram-cache' / (name + '.off')


def enabled(name, root=ROOT):
    path = opt_out(name, root)
    if path.exists(): return False
    return path.with_suffix('.on').exists() or name != 'clipboard'


def set_enabled(name, value, root=ROOT):
    # Independent files allow simultaneous changes and make an empty or reset
    # profile use the same defaults as a fresh installation.
    path = opt_out(name, root)
    selected = path.with_suffix('.on') if value else path
    if bool(value) != (name != 'clipboard'):
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        selected.touch(mode=0o600, exist_ok=True)
    else:
        selected.unlink(missing_ok=True)
    (path if value else path.with_suffix('.on')).unlink(missing_ok=True)


def warm(name, root=ROOT):
    """Also honor a checkbox immediately in an already-running login."""
    if not os.environ.get('HYPRLAND_INSTANCE_SIGNATURE'): return
    command = Path(root)/'scripts'/TOOLS[name][1]
    try:
        subprocess.Popen([str(command), '--preload'], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass  # The login supervisor will retry an unavailable app.
