"""Check and install the optional host packages used by Proton shortcuts."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys


# Each key is also the native package name. Layer packages have a 32-bit
# counterpart for older games when multilib is enabled.
PACKAGES = {
    'gamescope': None,
    'mangohud': 'lib32-mangohud',
    'gamemode': 'lib32-gamemode',
    'vkbasalt': 'lib32-vkbasalt',
    'obs-vkcapture': 'lib32-obs-vkcapture',
    'steam': None,
}
AUR = {'vkbasalt', 'obs-vkcapture'}


def requirements(names):
    repos = subprocess.check_output(['pacman-conf', '--repo-list'], text=True).splitlines()
    groups = {name: [name] for name in names}
    for name, group in groups.items():
        if PACKAGES[name] and 'multilib' in repos:
            group.append(PACKAGES[name])
    return groups


def missing_packages(packages):
    # Deptest also recognizes alternative builds that provide the package.
    result = subprocess.run(['pacman', '-T', '--', *packages], capture_output=True, text=True)
    missing = set(result.stdout.splitlines())
    if result.returncode == 0 and not missing:
        return set()
    if result.returncode == 127 and missing and missing.issubset(packages):
        return missing
    raise RuntimeError(result.stderr.strip() or 'Could not read the installed package database.')


def status():
    groups = requirements(PACKAGES)
    missing = missing_packages([p for group in groups.values() for p in group])
    return {name: ('missing' if name in missing else
                   'needs32' if missing.intersection(group) else 'installed')
            for name, group in groups.items()}


def install(name):
    packages = requirements([name])[name]
    missing = missing_packages(packages)
    targets = [package for package in packages if package in missing]
    if not targets:
        return 0
    command = ['sudo', 'pacman']
    if name in AUR:
        in_repos = subprocess.run(['pacman', '-Si', '--', *targets],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if in_repos.returncode:
            helper = shutil.which('yay') or shutil.which('paru')
            if not helper:
                print('These packages are in the AUR. Set up Yay to continue with the installation.', flush=True)
                bootstrap = Path(__file__).resolve().parents[1] / 'aur_helper_install.py'
                subprocess.run([sys.executable, str(bootstrap), '--packages-only', 'yay'], check=True)
                helper = 'yay'
            command = [helper]
    return subprocess.call([*command, '-S', '--needed', '--', *targets])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    commands.add_parser('status')
    commands.add_parser('install').add_argument('package', choices=PACKAGES)
    args = parser.parse_args()
    try:
        if args.action == 'status':
            print(json.dumps(status()))
            return 0
        result = install(args.package)
    except (OSError, subprocess.CalledProcessError, RuntimeError) as error:
        print(error, file=sys.stderr)
        result = 1
    if result and args.action == 'install' and sys.stdin.isatty():
        try:
            input('Installation did not complete. Press Enter to close…')
        except (EOFError, KeyboardInterrupt):
            pass
    return result


if __name__ == '__main__':
    sys.exit(main())
