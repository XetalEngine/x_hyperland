"""Per-user opt-outs for the desktop UI preloader."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APPS = {
    'apps': 'Start Menu',
    'panel': 'Control Panel',
    'kvm': 'KVM Settings',
    'settings': 'Fusion Settings',
}


def opt_out(name, root):
    if name not in APPS and name != 'artwork':
        raise ValueError(f'Unknown cached application: {name}')
    return root / 'control_center/state/ram-cache' / (name + '.off')


def enabled(name, root=ROOT):
    return not opt_out(name, root).exists()


def set_enabled(name, value, root=ROOT):
    # Independent files allow simultaneous changes and make an empty or reset
    # profile use the same defaults as a fresh installation.
    path = opt_out(name, root)
    if value:
        path.unlink(missing_ok=True)
    else:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        path.touch(mode=0o600, exist_ok=True)
