"""System-wide Network Monitor rules. Only this application's own nftables tables are replaced."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import copy
import fcntl
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile

DIRECTORY = Path('/var/lib/hyperfusion-network-monitor')
HELPER = Path('/usr/local/libexec/hyperfusion-network-monitor')
UNITS = Path('/etc/systemd/system')
SERVICE = 'hyperfusion-network-monitor'
TABLE = 'hyperfusion_monitor'
MAX_RULES = 512
MAX_DOCUMENT = 262144
DIRECTIONS = ('in', 'out', 'both')
LABEL = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?')
EMPTY = {'version': 1, 'rules': []}


def target_name(value):
    if not isinstance(value, str) or len(value) > 254:
        raise ValueError('Enter one IP address or fully qualified hostname.')
    value = value.strip().rstrip('.')
    if '%' not in value:
        try:
            return str(ipaddress.ip_address(value))
        except ValueError:
            pass
    try:
        host = value.encode('idna').decode('ascii').lower()
    except UnicodeError:
        host = ''
    if (not 1 <= len(host) <= 253 or '.' not in host or re.fullmatch(r'[.\d]+', host)
            or not all(LABEL.fullmatch(part) for part in host.split('.'))):
        raise ValueError('Enter one IP address or fully qualified hostname, such as www.example.com.')
    return host


def entries(document):
    if not isinstance(document, dict) or document.get('version') != 1 or not isinstance(document.get('rules'), list):
        raise ValueError('Choose a Network Monitor rules file (version 1).')
    rows = document['rules']
    if len(rows) > MAX_RULES:
        raise ValueError(f'At most {MAX_RULES} rules are supported.')
    result = {}
    for row in rows:
        if not isinstance(row, dict) or row.get('direction') not in DIRECTIONS:
            raise ValueError('Every rule requires a target and an In, Out or Both direction.')
        target = target_name(row.get('target'))
        direction = row['direction']
        result[target] = 'both' if target in result and result[target] != direction else direction
    return result


def resolve(target, previous):
    try:
        return [str(ipaddress.ip_address(target))]
    except ValueError:
        pass
    addresses = set()
    # Preserve last known addresses for a family when its DNS service is temporarily unavailable.
    for family, version in ((socket.AF_INET, 4), (socket.AF_INET6, 6)):
        try:
            answers = socket.getaddrinfo(target+'.', None, family, socket.SOCK_STREAM)
            addresses.update(str(ipaddress.ip_address(answer[4][0])) for answer in answers)
        except socket.gaierror as error:
            if error.errno not in (socket.EAI_NONAME, getattr(socket, 'EAI_NODATA', None)):
                addresses.update(ip for ip in previous if ipaddress.ip_address(ip).version == version)
    if not addresses:
        if previous:
            return previous
        raise ValueError(f'Could not resolve {target}. Check the hostname and your network connection.')
    return sorted(addresses)


def ruleset(rows, bridge=False):
    sets = {(family, direction): set() for family in (4, 6) for direction in ('in', 'out')}
    for row in rows:
        for addr in row['addresses']:
            ip = ipaddress.ip_address(addr)
            for d in ('in', 'out'):
                if row['direction'] in (d, 'both'):
                    sets[ip.version, d].add(str(ip))
    lines = []
    for family in (('inet', 'bridge') if bridge else ('inet',)):
        # add is idempotent. Deletion and replacement are one kernel transaction.
        lines.extend([f'add table {family} {TABLE}', f'delete table {family} {TABLE}'])
        if not rows:
            continue
        lines.append(f'table {family} {TABLE} {{')
        for (version, direction), values in sets.items():
            elements = 'elements = { '+', '.join(sorted(values))+' }; ' if values else ''
            lines.append(f' set {direction}{version} {{ type ipv{version}_addr; {elements}}}')
        for hook in (('input', 'output', 'forward') if family == 'inet' else ('forward',)):
            lines.append(f' chain hf_{hook} {{ type filter hook {hook} priority -10; policy accept;')
            for direction in ('in', 'out'):
                if (hook, direction) in (('input', 'out'), ('output', 'in')):
                    continue
                for version, proto in ((4, 'ip'), (6, 'ip6')):
                    field = 'saddr' if direction == 'in' else 'daddr'
                    match = f'  {proto} {field} @{direction}{version}'
                    # Rate-limit log messages independently of the unconditional drop.
                    lines.append(match+f' limit rate 12/second burst 24 packets log prefix "HFMON_{direction.upper()} "')
                    lines.append(match+' counter drop')
            lines.append(' }')
        lines.append('}')
    return '\n'.join(lines)+'\n'


def command(args, data=None):
    result = subprocess.run(args, input=data, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode:
        detail = (result.stderr or result.stdout).strip()[-1024:]
        raise ValueError(detail or f'{Path(args[0]).name} exited with status {result.returncode}.')
    return result.stdout


def nft(script):
    command(['nft', '-f', '-'], script)


def supports_bridge():
    # A check-only transaction also works on a host without a bridge configured yet.
    check = subprocess.run(['nft', '-c', '-f', '-'], input=f'add table bridge {TABLE}\n', text=True, capture_output=True)
    return check.returncode == 0


def replace_file(path, content, mode=0o644):
    path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix='.'+path.name+'-')
    try:
        with os.fdopen(fd, 'wb') as f:
            os.fchmod(f.fileno(), mode)
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, path)
        sync_directory(path.parent)
    finally:
        Path(name).unlink(missing_ok=True)


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


@contextmanager
def locked():
    DIRECTORY.mkdir(mode=0o755, parents=True, exist_ok=True)
    with (DIRECTORY/'lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def load(path):
    return json.loads(path.read_bytes()) if path.exists() else copy.deepcopy(EMPTY)


def apply(action, request=None):
    state, pending = DIRECTORY/'rules.json', DIRECTORY/'pending.json'
    with locked():
        bridge = supports_bridge()
        if pending.exists():
            # Resume an interrupted commit before accepting more changes.
            nft(ruleset(load(pending)['rules'], bridge))
            os.replace(pending, state)
            sync_directory(DIRECTORY)
        original = load(state)
        rows = {r['target']: dict(r) for r in original['rules']}
        resolve_these = set()
        if action == 'merge':
            for target, direction in entries(request).items():
                old = rows.get(target)
                rows[target] = {'target': target, 'direction': 'both' if old and old['direction'] != direction else direction,
                                'addresses': old['addresses'] if old else []}
                resolve_these.add(target)
        elif action == 'delete':
            for target in entries(request):
                rows.pop(target, None)
        elif action == 'refresh':
            resolve_these.update(rows)
        elif action != 'restore':
            raise ValueError('Unknown rule operation.')
        if len(rows) > MAX_RULES:
            raise ValueError(f'At most {MAX_RULES} rules are supported.')
        if resolve_these:
            targets = sorted(resolve_these)
            with ThreadPoolExecutor(max_workers=8) as pool:
                futures = {t: pool.submit(resolve, t, rows[t]['addresses']) for t in targets}
                for target, job in futures.items():
                    rows[target]['addresses'] = job.result()
        updated = {'version': 1, 'rules': [rows[t] for t in sorted(rows)]}
        changed = original != updated
        if action == 'refresh' and not changed:
            # Restore our tables after an external firewall reload. Avoid resetting counters while healthy.
            if not rows or all(subprocess.run(['nft', 'list', 'chain', family, TABLE, 'hf_forward'],
                                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
                               for family in (('inet', 'bridge') if bridge else ('inet',))):
                return
        if changed:
            replace_file(pending, json.dumps(updated, indent=2).encode()+b'\n')
        try:
            nft(ruleset(updated['rules'], bridge))
        except BaseException:
            if changed:
                pending.unlink(missing_ok=True)
                sync_directory(DIRECTORY)
            raise
        if changed:
            os.replace(pending, state)
            sync_directory(DIRECTORY)


def install(source, digest):
    if hashlib.sha256(source).hexdigest() != digest:
        raise ValueError('Firewall component verification failed.')
    if not shutil.which('nft'):
        if shutil.which('pacman'):
            args = ['pacman', '-S', '--needed', '--noconfirm', 'nftables']
        elif shutil.which('dnf'):
            args = ['dnf', '-y', 'install', 'nftables']
        elif shutil.which('apt-get'):
            os.environ['DEBIAN_FRONTEND'] = 'noninteractive'
            args = ['apt-get', '-y', 'install', 'nftables']
        else:
            raise ValueError('This distribution has no supported nftables package installer.')
        command(args)
    if not shutil.which('nft') or not shutil.which('systemctl'):
        raise ValueError('nftables and systemd are required for persistent blocking.')
    unit = f'''[Unit]
Description=Restore Hyper Fusion Network Monitor block rules
DefaultDependencies=no
After=local-fs.target nftables.service
Wants=network-pre.target
Before=network-pre.target shutdown.target
Conflicts=shutdown.target

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 -I {HELPER} restore
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
'''
    refresh = f'''[Unit]
Description=Refresh IP addresses for Hyper Fusion Network Monitor rules
After=network.target {SERVICE}.service

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 -I {HELPER} refresh
'''
    timer = f'''[Unit]
Description=Refresh Hyper Fusion hostname blocks

[Timer]
OnBootSec=45s
OnUnitActiveSec=60s
AccuracySec=5s
Unit={SERVICE}-refresh.service

[Install]
WantedBy=timers.target
'''
    with locked():
        replace_file(HELPER, source)
        for suffix, content in (('.service', unit), ('-refresh.service', refresh), ('-refresh.timer', timer)):
            replace_file(UNITS/(SERVICE+suffix), content.encode())
    command(['systemctl', 'daemon-reload'])
    command(['systemctl', 'enable', '--now', SERVICE+'.service', SERVICE+'-refresh.timer'])
    apply('restore')


def read_input(limit):
    data = sys.stdin.buffer.read(limit+1)
    if len(data) > limit:
        raise ValueError('The selected file is too large.')
    return data


if __name__ == '__main__':
    os.environ.update(PATH='/usr/sbin:/usr/bin:/sbin:/bin', LC_ALL='C', RES_OPTIONS='attempts:2 timeout:2')
    try:
        if os.geteuid() != 0:
            raise ValueError('Administrator authentication is required.')
        action = sys.argv[1]
        if action == 'install':
            install(read_input(MAX_DOCUMENT), sys.argv[2])
        elif action in ('merge', 'delete'):
            apply(action, json.loads(read_input(MAX_DOCUMENT)))
        elif action in ('restore', 'refresh'):
            apply(action)
        else:
            raise ValueError('Unknown firewall operation.')
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
