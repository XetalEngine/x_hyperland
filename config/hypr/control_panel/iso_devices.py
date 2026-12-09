"""Target discovery shared by the ISO Burner's preview and authenticated writer."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

import ventoy

MIB = 1024 ** 2
COLUMNS = ventoy.COLUMNS + ',PTTYPE,PARTTYPE,PARTUUID,PARTFLAGS,PKNAME,RM'
DISK = re.compile(r'/dev/(?:sd[a-z]+|[x]?vd[a-z]+|nvme\d+n\d+|mmcblk\d+)\Z')
DATA_TYPES = {'0x7', '0xb', '0xc', '0xe', '0x83', '0x6', '0x4', '0x1',
              '0fc63daf-8483-4772-8e79-3d69d8477de4', 'ebd0a0a2-b9e5-4433-87c0-68b6b72699c7'}
MODES = ('usb', 'optical', 'recovery')


def devno(dev):
    return f'{os.major(dev)}:{os.minor(dev)}'


def token(values):
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


def disk_identity(disk, sequence=None):
    sysdir = Path('/sys/class/block') / Path(disk['path']).name
    if sequence is None:
        sequence = int((sysdir/'diskseq').read_text())
    return token([disk['maj:min'], disk['size'], disk.get('wwn') or '', ventoy.clean(disk.get('serial')),
                  str(sysdir.resolve(strict=True)), sequence])


def source_devices(source):
    protected = {devno(os.fstat(source.fileno()).st_dev)}
    # FUSE and some multi-device filesystems expose a synthetic st_dev.
    path = os.path.realpath(f'/proc/self/fd/{source.fileno()}')
    backing = ventoy.run(['findmnt', '--first-only', '--noheadings', '--nofsroot', '-o', 'SOURCE', '--target', path]).strip()
    if backing.startswith('/dev/'):
        st = os.stat(backing)
        if stat.S_ISBLK(st.st_mode):
            protected.add(devno(st.st_rdev))
    return protected


def optical_writer(path):
    info = Path('/proc/sys/dev/cdrom/info')
    if not info.exists():
        return True  # xorriso also checks the drive and inserted medium before burning.
    rows = {key.strip(): values.split() for key, _, values in
            (line.partition(':') for line in info.read_text().splitlines() if ':' in line)}
    names = rows.get('drive name', [])
    if Path(path).name not in names:
        return True
    index = names.index(Path(path).name)
    return any(len(values) > index and values[index] == '1' for key, values in rows.items()
               if key.startswith('Can write'))


def fill_partition_identity(node):
    # Immediately after repartitioning, the kernel node can precede udev's database.
    if os.geteuid() or (node.get('parttype') and node.get('partuuid')):
        return
    probe = subprocess.run(['blkid', '-p', '-o', 'export', node['path']], env=ventoy.ENV,
                           capture_output=True, text=True, errors='replace', timeout=5)
    if probe.returncode:
        return
    fields = dict(s.split('=', 1) for s in probe.stdout.splitlines() if '=' in s)
    for key, field in (('parttype','PART_ENTRY_TYPE'), ('partuuid','PART_ENTRY_UUID'),
                       ('fstype','TYPE'), ('uuid','UUID'), ('label','LABEL')):
        if field in fields:
            node[key] = fields[field]


def media_layout(disk):
    return token([[n.get(k) for k in ('path', 'maj:min', 'size', 'pttype', 'parttype', 'partuuid',
                                      'fstype', 'uuid', 'start')] for n in ventoy.descendants(disk)])


def usable(node, protected):
    for child in ventoy.descendants(node):
        if (child.get('ro') or child['maj:min'] in protected or child.get('holders') or
                child['type'] not in ('disk', 'part') or
                any(not ventoy.data_mount(p) for p in ventoy.mounts(child))):
            return False
        if child.get('fstype') in ('swap', 'LVM2_member', 'linux_raid_member', 'zfs_member', 'bcache', 'mpath_member'):
            return False
    return True


def eligible(disk, node, protected):
    if disk['type'] == 'rom':
        return ['optical'] if (disk is node and re.fullmatch(r'/dev/sr\d+', node['path'])
                               and node['maj:min'] not in protected and optical_writer(node['path'])
                               and all(ventoy.data_mount(p) for p in ventoy.mounts(node))) else []
    if not DISK.fullmatch(disk['path']) or disk.get('ro') or not usable(node, protected):
        return []
    if disk is node:
        modes = ['usb'] if disk.get('tran') == 'usb' else []
        if not disk.get('children') and not disk.get('fstype') and disk.get('pttype') in (None, '', 'dos', 'gpt'):
            modes.append('recovery')
        return modes
    if disk['maj:min'] in protected or disk.get('holders') or ventoy.mounts(disk):
        return []
    if node.get('start') is not None:
        start = node['start']*512
        end = start + node['size']
        for other in disk.get('children', []):
            if other is node or other.get('start') is None:
                continue
            other_start = other['start']*512
            if start < other_start + other['size'] and other_start < end:
                return []
    # Do not repurpose an ESP, BIOS embedding area, OEM recovery, RAID/LVM container or extended partition.
    if node['type'] == 'part' and str(node.get('parttype')).lower() in DATA_TYPES and node.get('size'):
        return ['recovery']
    return []


def inventory(extra_protected=()):
    tree = json.loads(ventoy.run(['lsblk', '--all', '--json', '--bytes', '--paths', '--tree', '-o', COLUMNS]))
    protected = ventoy.protected_devices() | set(extra_protected)
    targets = []
    for disk in tree['blockdevices']:
        if disk['type'] not in ('disk', 'rom'):
            continue
        try:
            sequence = int((Path('/sys/class/block')/Path(disk['path']).name/'diskseq').read_text())
            identity = disk_identity(disk, sequence)
            for n in ventoy.descendants(disk):
                sysdir = Path('/sys/class/block')/Path(n['path']).name
                n['holders'] = [p.name for p in (sysdir/'holders').iterdir()]
                if n['type'] == 'part':
                    n['start'] = int((sysdir/'start').read_text())
                    fill_partition_identity(n)
        except (FileNotFoundError, NotADirectoryError):
            continue  # Detached during discovery.
        layout = media_layout(disk)
        for node in [disk, *disk.get('children', [])]:
            modes = eligible(disk, node, protected)
            if not modes:
                continue
            targets.append({'path': node['path'], 'disk': disk['path'], 'kind': node['type'],
                            'model': ventoy.clean(disk.get('model')) or Path(disk['path']).name,
                            'label': node.get('label') or '', 'size': node.get('size') or 0,
                            'sector': int(disk.get('log-sec') or 512), 'start_bytes': int(node.get('start') or 0)*512,
                            'dev': node['maj:min'],
                            'partuuid': node.get('partuuid') or '', 'disk_id': identity, 'layout': layout,
                            'diskseq': sequence,
                            'token': token([identity, layout, node['path'], node['maj:min']]), 'modes': modes,
                            'mounts': [p for child in ventoy.descendants(node) for p in ventoy.mounts(child)]})
    return targets


def selected(request, protected):
    for target in inventory(protected):
        if (target['path'] == request['path'] and target['token'] == request['token']
                and request['mode'] in target['modes']):
            info = os.stat(target['path'], follow_symlinks=False)
            if stat.S_ISBLK(info.st_mode) and devno(info.st_rdev) == target['dev']:
                return target
    raise ValueError('The destination changed or is in use. Refresh and select it again.')


def check_open_device(fd, target):
    st = os.fstat(fd)
    # BLKGETDISKSEQ identifies the physical device even if /dev/sdX was reused.
    if (not stat.S_ISBLK(st.st_mode) or devno(st.st_rdev) != target['dev'] or
            int.from_bytes(fcntl.ioctl(fd, 0x80081280, bytes(8)), sys.byteorder) != target['diskseq']):
        raise ValueError('The destination device changed.')
    if target['kind'] != 'rom' and int.from_bytes(fcntl.ioctl(fd, 0x80081272, bytes(8)), sys.byteorder) != target['size']:
        raise ValueError('The destination device changed.')


def unmount(target):
    for path in sorted(set(target['mounts']), key=len, reverse=True):
        if not ventoy.data_mount(path):
            raise ValueError('A system mount cannot be used as a destination.')
        ventoy.run(['umount', '--', path], timeout=30)
