"""Inspect and format exactly one selected block device through UDisks and polkit."""
from contextlib import ExitStack
import fcntl
import json
import os
from pathlib import Path
import stat
import sys

from gi.repository import Gio, GLib
import ventoy

SERVICE = 'org.freedesktop.UDisks2'
MANAGER = '/org/freedesktop/UDisks2/Manager'
FORMATS = {'ext4': 'ext4', 'ext3': 'ext3', 'ext2': 'ext2', 'btrfs': 'Btrfs',
           'xfs': 'XFS', 'ntfs': 'NTFS', 'vfat': 'FAT32', 'exfat': 'exFAT'}
COLUMNS = ventoy.COLUMNS + ',DISK-SEQ,PARTUUID,PTUUID,START'


def call(bus, path, interface, method, signature, args, timeout=15000):
    return bus.call_sync(SERVICE, path, interface, method, GLib.Variant(signature, args), None,
                         Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, timeout, None).unpack()


def block_object(bus, device, number):
    paths, = call(bus, MANAGER, SERVICE + '.Manager', 'ResolveDevice', '(a{sv}a{sv})',
                  ({'path': GLib.Variant('s', device)}, {}))
    if len(paths) != 1:
        raise ValueError('The storage service could not identify this device. Refresh the drive list.')
    props, = call(bus, paths[0], 'org.freedesktop.DBus.Properties', 'GetAll', '(s)', (SERVICE + '.Block',))
    if props.get('DeviceNumber') != number:
        raise ValueError('The selected device changed. Reopen Format.')
    return paths[0], props


def assess(node, entries, protected):
    """Evaluate only this target and its dependents. Sibling LVs are independent."""
    mounts = ventoy.mounts(node)
    for item in entries:
        device = item['path']
        if item['ro'] or not item['size'] or item['type'] == 'rom':
            return f'{device} is read-only or has no writable media.'
        if item['maj:min'] in protected or '[SWAP]' in ventoy.mounts(item):
            return f'{device} is in use by the running system, swap or a mounted storage stack.'
        if item['holders']:
            return f"{device} is in use by {', '.join(item['holders'])}. Release those devices before formatting."
        if item is not node and ventoy.mounts(item):
            return f'Unmount {device} before formatting the whole drive.'
    if mounts and (len(mounts) != 1 or not ventoy.data_mount(mounts[0])):
        return f"Unmount {node['path']} from {', '.join(mounts)} before formatting."
    return ''


def snapshot(bus, device):
    if not os.path.isabs(device) or not os.path.realpath(device).startswith('/dev/'):
        raise ValueError('Select a local block device.')
    info = os.stat(device)
    if not stat.S_ISBLK(info.st_mode):
        raise ValueError('Select a local block device.')
    paths = json.loads(ventoy.run(['lsblk', '--json', '--bytes', '--paths', '--tree', '--output',
                                   COLUMNS, '--', device]))['blockdevices']
    devno = f'{os.major(info.st_rdev)}:{os.minor(info.st_rdev)}'
    if len(paths) != 1 or paths[0]['maj:min'] != devno:
        raise ValueError('The device changed. Refresh the drive list.')
    node = paths[0]
    entries = list(ventoy.descendants(node))
    identity = []
    for item in entries:
        sysdir = Path('/sys/dev/block') / item['maj:min']
        item['holders'] = sorted(p.name for p in (sysdir/'holders').iterdir())
        dm = sysdir/'dm/uuid'
        identity.append([item.get(k) for k in ('maj:min', 'disk-seq', 'size', 'start', 'type', 'fstype',
                                               'uuid', 'label', 'ptuuid', 'partuuid', 'serial', 'wwn')]
                        + [str(sysdir.resolve(strict=True)), dm.read_text().strip() if dm.exists() else ''])
    if not node.get('disk-seq'):
        raise ValueError('The kernel could not confirm the identity of this drive. Refresh the drive list.')
    path, props = block_object(bus, device, info.st_rdev)
    if int(props.get('Size', 0)) != node['size']:
        raise ValueError('The device size changed. Refresh the drive list.')
    blocked = assess(node, entries, ventoy.protected_devices())
    if props.get('ReadOnly', True):
        blocked = 'The storage service reports this device is read-only.'
    return dict(device=device, object=path, identity=[path, sorted(identity, key=lambda row: row[0])],
                size=str(node['size']), sequence=str(node['disk-seq']), uuid=node.get('uuid') or '',
                type=node['type'], filesystem=node.get('fstype') or '', label=node.get('label') or '',
                partitions=sum(item['type'] == 'part' and item is not node for item in entries),
                mounts=ventoy.mounts(node), blocked=blocked)


def available(bus, fs):
    (supported, utility), = call(bus, MANAGER, SERVICE + '.Manager', 'CanFormat', '(s)', (fs,))
    return supported, utility


def lock_targets(stack, identity):
    # Serialize overlapping Fusion Files and Control Panel writes. A whole
    # disk and one of its partitions share a lock. Locks die with the worker.
    runtime = Path(GLib.get_user_runtime_dir())
    for number in sorted({row[0] for row in identity[1]}):
        lock = stack.enter_context((runtime / ('fusion-format-' + number + '.lock')).open('a'))
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('Another format is in progress on this device.') from None


def format_volume(bus, request):
    device, fs = request['device'], request['filesystem']
    if fs not in FORMATS or type(request['overwrite']) is not bool:
        raise ValueError('Choose a supported filesystem and erase mode.')
    supported, utility = available(bus, fs)
    if not supported:
        raise ValueError('The filesystem formatter is unavailable: ' + (utility or fs))

    def checked():
        current = snapshot(bus, device)
        if current['identity'] != request['identity']:
            raise ValueError('The device or its layout changed. Reopen Format and review it again.')
        if current['blocked']:
            raise ValueError(current['blocked'])
        return current
    # Lock kernel identities observed locally, then check again inside the
    # lock before performing either an unmount or a destructive operation.
    with ExitStack() as locks:
        lock_targets(locks, checked()['identity'])
        current = checked()
        if current['mounts'] != request['mounts']:
            raise ValueError('The mount changed. Reopen Format and review it again.')
        if current['mounts']:
            call(bus, current['object'], SERVICE + '.Filesystem', 'Unmount', '(a{sv})', ({},), 2147483647)
            current = checked()
            if current['mounts']:
                raise ValueError('The volume is still mounted.')
        options = {}
        if request['overwrite']:
            options['erase'] = GLib.Variant('s', 'zero')
        if fs == 'vfat':
            options['mkfs-args'] = GLib.Variant('as', ['-F', '32'])
        call(bus, current['object'], SERVICE + '.Block', 'Format', '(sa{sv})', (fs, options), 2147483647)


def main():
    request = json.load(sys.stdin)
    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    if request['action'] == 'format':
        format_volume(bus, request)
        return {}
    if request['action'] != 'inspect':
        raise ValueError('Unknown drive operation.')
    current = snapshot(bus, request['device'])
    if (current['uuid'] != request['uuid'] or current['size'] != request['size']
            or current['sequence'] != request['sequence']):
        raise ValueError('The selected volume changed. Refresh the drive list and reopen Format.')
    current['formats'] = {}
    if not current['blocked']:
        for fs, title in FORMATS.items():
            supported, utility = available(bus, fs)
            current['formats'][fs] = dict(title=title, available=supported, utility=utility)
    return current


if __name__ == '__main__':
    try:
        print(json.dumps(main()))
    except (OSError, RuntimeError, ValueError, KeyError, GLib.Error) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
