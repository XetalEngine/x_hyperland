#!/usr/bin/env python3
"""Write a reviewed installer destination and verify the bytes before publishing a GRUB entry."""
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent))
import grub_editor
import iso_devices as devices
import iso_progress as progress
import iso_recovery as recovery
import iso_windows_usb as windows_usb
import ventoy

MIB = devices.MIB
SYNC_BATCH = 16 * MIB
emit = ventoy.emit


def stage(message):
    emit({'stage': message})


def require_tools(*names):
    for name in names:
        if not shutil.which(name, path=ventoy.ENV['PATH']):
            raise RuntimeError(f'The required system tool {name} is missing.')


def open_iso(path):
    if not isinstance(path, str) or not Path(path).is_absolute() or Path(path).suffix.lower() != '.iso':
        raise ValueError('Choose a local ISO image.')
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        os.close(fd)
        raise ValueError('Choose a local ISO image.')
    return os.fdopen(fd, 'rb')


def method(mode, image, usb_method=None):
    if mode == 'recovery':
        if not image['recipe']:
            raise ValueError('GRUB recovery needs a loopback-capable Linux installer or compatible Windows setup media.')
        return 'recovery'
    if mode == 'optical':
        if not image['optical_boot']:
            raise ValueError('This ISO has no optical boot record.')
        return 'optical'
    if mode != 'usb':
        raise ValueError('Choose a destination type.')
    if usb_method not in ('direct', 'ventoy'):
        # Older dialogs promised to preserve existing Ventoy files. They cannot authorize a direct write.
        raise ValueError('Reopen ISO Burner and choose a USB boot method.')
    if usb_method == 'ventoy':
        if image['optical_boot'] or image['hybrid']:
            return 'ventoy'
        raise ValueError('This ISO has no detectable USB or optical boot record.')
    if image['hybrid']:
        return 'raw'
    if image['usb_efi'] or image['usb_bios']:
        return 'windows-usb'
    if image['optical_boot']:
        raise ValueError('This ISO supports optical boot. Choose Ventoy USB to boot it from a USB drive.')
    raise ValueError('This ISO has no detectable USB or optical boot record.')


def check_size(target, size, action):
    margin = 2*MIB if action == 'recovery' and target['kind'] == 'disk' else 0
    if action == 'ventoy':
        margin = 64*MIB + size//100
    if action != 'optical' and size + margin > target['size']:
        raise ValueError('The destination is too small for this image.')


def list_targets(request):
    info = {}
    protected = set()
    if request.get('source'):
        with open_iso(request['source']) as source:
            protected = devices.source_devices(source)
            info, _ = recovery.inspect(source)
            info['usb_bios'] = info['usb_bios'] and windows_usb.syslinux_tools() is not None
    return {'ok': True, 'image': info, 'targets': devices.inventory(protected)}


def phase_plan(action, info, entries, target):
    steps = []
    if action == 'windows-usb' or (action == 'recovery' and info['recipe'] == 'windows'):
        steps.append(progress.EXTRACT)
        if any(name.casefold() in ('sources/install.wim', 'sources/install.esd') and
               int(row.get('Size') or 0) >= 2**32 for name, row in entries.items()):
            steps.append(progress.SPLIT)
    if action in ('windows-usb', 'recovery'):
        steps.append(progress.BUILD)
    steps.append(progress.CHECK)
    if action == 'recovery' and target['kind'] == 'disk':
        steps.append(progress.PARTITION)
    steps.append(progress.WRITE)
    if action != 'optical':
        steps.append(progress.SYNC)
    steps.append(progress.VERIFY)
    if action == 'recovery':
        steps.append(progress.GRUB)
    return steps


def prepare(request):
    if os.geteuid() == 0:
        raise PermissionError('Open ISO Burner from your desktop session.')
    with open_iso(request['source']) as source:
        if recovery.source_token(source) != request['source_token']:
            raise ValueError('The source ISO changed. Select it again.')
        info, entries = recovery.inspect(source)
        protected = devices.source_devices(source)
        target = devices.selected(request, protected)
        action = method(request['mode'], info, request.get('usb_method'))
        if action == 'raw' and target['sector'] != 512 and not info['gpt4k']:
            raise ValueError('The image partition table is incompatible with this drive’s logical sector size.')
        size = {'recovery': info['recovery_bytes'], 'windows-usb': info['windows_usb_bytes']}.get(action, info['bytes'])
        check_size(target, size, action)
        emit({'plan': phase_plan(action, info, entries, target)})
        with tempfile.TemporaryDirectory(prefix='fusion-iso-', dir='/var/tmp') as temp:
            work = Path(temp)
            payload = source
            if action == 'recovery':
                stage('Preparing the recovery filesystem…')
                start = target['start_bytes'] if target['kind'] == 'part' else MIB
                image = recovery.build(source, info, entries, work, sector=target['sector'],
                                       start=start//target['sector'], report=emit)
                size = image.stat().st_size
                check_size(target, size, action)
                payload = image.open('rb')
            elif action == 'windows-usb':
                stage('Preparing the direct-boot Windows USB…')
                image = windows_usb.build(source, info, entries, work, target, emit)
                size = image.stat().st_size
                payload = image.open('rb')
            try:
                with progress.Step(progress.CHECK, emit) as checking:
                    digest = recovery.digest(payload, size, checking.update)
                    if recovery.source_token(source) != request['source_token']:
                        raise ValueError('The source ISO changed. Select it again.')
                job = {**{k:request[k] for k in ('path', 'token', 'mode')}, 'action': action,
                       'size': size, 'digest': digest, 'source_devices': sorted(protected),
                       'name': Path(request['source']).name}
                # Preserve the actual file descriptor opened by the desktop user through pkexec.
                # The privileged writer never opens a user-supplied source path.
                stage('Waiting for administrator authorization…')
                result = subprocess.run(['/usr/bin/pkexec', '--disable-internal-agent', '/usr/bin/python3',
                                         '-I', str(Path(__file__).resolve()), '--write', json.dumps(job)],
                                        stdin=payload)
                if result.returncode in (126, 127):
                    raise PermissionError('Administrator authentication was cancelled or unavailable.')
                return result.returncode
            finally:
                if payload is not source:
                    payload.close()


def write_bytes(source, out, size, expected):
    source.seek(0)
    out.seek(0)
    remaining = size
    digest = hashlib.sha256()
    synced = 0
    with progress.Step(progress.WRITE, emit) as writing:
        writing.update(0, size)
        while remaining:
            block = source.read(min(recovery.CHUNK, remaining))
            if not block:
                raise OSError('The source ended during the write.')
            view = memoryview(block)
            while view:
                count = out.write(view)
                if not count:
                    raise OSError('The destination stopped accepting data.')
                view = view[count:]
            digest.update(block)
            remaining -= len(block)
            copied = size - remaining
            if copied - synced >= SYNC_BATCH or not remaining:
                out.flush()
                os.fsync(out.fileno())
                synced = copied
                writing.update(synced, size)
        if digest.hexdigest() != expected:
            raise OSError('The source image changed during the write.')


def verify(stream, size, expected):
    with progress.Step(progress.VERIFY, emit) as verifying:
        verifying.update(0, size)
        if recovery.digest(stream, size, verifying.update) != expected:
            raise OSError('Verification failed. The written data differs from the source.')


def write_device(target, source, size, digest, whole):
    fd = os.open(target['path'], os.O_RDWR | os.O_EXCL | os.O_CLOEXEC | os.O_NOFOLLOW)
    with os.fdopen(fd, 'r+b') as out:
        devices.check_open_device(fd, target)
        # Remove obsolete backup GPT/filesystem signatures beyond the end of the new image.
        if target['size']-size >= MIB:
            out.seek(target['size']-MIB)
            out.write(bytes(MIB))
        write_bytes(source, out, size, digest)
        with progress.Step(progress.SYNC, emit):
            fcntl.ioctl(fd, 0x1261)  # BLKFLSBUF: discard the block cache before the read-back.
        verify(out, size, digest)
        if whole:
            stage('Refreshing the partition table…')
            fcntl.ioctl(fd, 0x125f)  # BLKRRPART, after the image has been verified.


def partition_script(size, sector, partuuid, windows=False):
    start = MIB // sector
    count = (size + sector-1)//sector
    kind = 'ebd0a0a2-b9e5-4433-87c0-68b6b72699c7' if windows else '0fc63daf-8483-4772-8e79-3d69d8477de4'
    return f'label: gpt\nunit: sectors\n\nstart={start},size={count},type={kind},uuid={partuuid}\n'


def create_partition(target, size, windows, protected):
    partuuid = str(uuid.uuid4())
    script = partition_script(size, target['sector'], partuuid, windows)
    with open(target['path'], 'r+b', buffering=0) as disk:
        fd = disk.fileno()
        devices.check_open_device(fd, target)
        path = f'/proc/self/fd/{fd}'
        signatures = recovery.cmd(['wipefs', '--noheadings', '--output', 'TYPE', path], fds=(fd,)).decode().split()
        if set(signatures)-{'gpt','PMBR','dos'}:
            raise ValueError('A whole recovery drive must be empty. Select an individual partition on this drive.')
        command = ['sfdisk', '--lock=nonblock', '--wipe=never', '--wipe-partitions=never', path]
        result = subprocess.run(command, input=script, text=True, env=ventoy.ENV, capture_output=True, pass_fds=(fd,))
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or 'Could not create the recovery partition.')
    ventoy.run(['udevadm', 'settle', '--timeout=15'])
    for _ in range(20):
        for part in devices.inventory(protected):
            if (part['disk_id'] == target['disk_id'] and part['partuuid'].lower() == partuuid
                    and part['size'] >= size and 'recovery' in part['modes'] and not part['mounts']):
                return part
        time.sleep(.2)
    raise RuntimeError('The new recovery partition could not be identified.')


def probe_fs(path, fds=()):
    text = recovery.cmd(['blkid', '-p', '-o', 'export', path], fds=fds).decode()
    return dict(line.split('=', 1) for line in text.splitlines() if '=' in line)


def publish_recovery(store, target, fs, name, config):
    part = {'uuid': fs['UUID'], 'partuuid': target['partuuid'], 'path': target['path'], 'fstype': fs['TYPE']}
    title = 'Recovery · ' + ''.join(c if c.isprintable() else ' ' for c in Path(name).stem)[:84].strip()
    entry = grub_editor.candidate(part, 'config', recovery.CONFIG, title, config)
    entry['name'] = title
    with store.locked():
        entries = [e for e in store.entries() if e['id'] != entry['id'] and not (
            e.get('loader') == recovery.CONFIG and part['partuuid'] and e.get('partuuid') == part['partuuid'])]
        return store.commit([*entries,entry], store.revision())


def recovery_write(request, target, source, protected):
    require_tools('blkid', 'udevadm', 'sfdisk', 'wipefs')
    store = grub_editor.Store()
    if not store.generator.parent.is_dir():
        raise ValueError('GRUB recovery requires an installed GRUB menu generator.')
    with store.locked():
        store.entries()
        original = store.config.read_text()
        store.check(original)
        if not re.search(r'\b(menuentry|blscfg)\b', original):
            raise ValueError('GRUB recovery requires an existing boot menu.')
        generator = grub_editor.read_optional(store.generator)
        if generator is not None and grub_editor.SIGNATURE.encode() not in generator:
            raise ValueError('Another tool owns the GRUB generator.')
    fd = source.fileno()
    fs = probe_fs(f'/proc/self/fd/{fd}', (fd,))
    if fs.get('TYPE') not in ('ext2', 'vfat') or fs.get('LABEL') != 'HF_RECOVERY' or not fs.get('UUID'):
        raise ValueError('The prepared recovery filesystem is invalid.')
    config = recovery.cmd([grub_editor.executable('grub-fstest', 'grub2-fstest'),
                           f'/proc/self/fd/{fd}', 'cat', recovery.CONFIG], fds=(fd,))
    if not config.strip():
        raise ValueError('The prepared recovery filesystem is invalid.')
    if target['kind'] == 'disk':
        with progress.Step(progress.PARTITION, emit):
            target = create_partition(devices.selected(request, protected), request['size'], fs['TYPE']=='vfat', protected)
    write_device(target, source, request['size'], request['digest'], False)
    written = probe_fs(target['path'])
    if (written.get('UUID'), written.get('TYPE')) != (fs['UUID'],fs['TYPE']):
        raise OSError('The recovery filesystem could not be verified.')
    with progress.Step(progress.GRUB, emit):
        publish_recovery(store, target, written, request['name'], config)


def optical_write(request, target, source):
    require_tools('xorriso')
    path = target['path']
    probe = subprocess.run(['xorriso','-outdev',path,'-toc','-tell_media_space'],
                           capture_output=True, text=True, env=ventoy.ENV, timeout=60)
    report = probe.stdout + probe.stderr
    space = re.search(r'Media space\s*:\s*(\d+)s', report)
    if probe.returncode or not re.search(r'Media status\s*:\s*is blank\b',report) or not space:
        raise ValueError('Insert a blank writable disc and refresh the destinations.')
    if int(space[1])*2048 < request['size']:
        raise ValueError('The destination is too small for this image.')
    with os.fdopen(os.open(path, os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW), 'rb', buffering=0) as disc:
        devices.check_open_device(disc.fileno(), target)
    stage('Burning the optical disc…')
    source.seek(0)
    writing = progress.Step(progress.WRITE, emit).start()
    closing = progress.Step(progress.SYNC, emit)
    def recorder_line(line):
        message = re.sub(r'^xorriso\s*:\s*(?:UPDATE|NOTE)\s*:\s*', '', line)
        track = re.match(r'(?:Track\s+\d+\s*:\s*)?(\d+)(?:\s+of\s+\d+)?\s+MB written', message)
        if track:
            if not closing.started:
                writing.update(min(int(track[1])*MIB, request['size']), request['size'])
        else:
            if not closing.started and re.match(r'(?:Fixating|Writing lead[- ]out|Closing (?:track|session))', message, re.I):
                writing.complete()
                closing.start()
            emit({'log': ventoy.clean(line)[:600]})
    progress.run_tool(['xorriso','-as','cdrecord','-v',f'dev={path}','-sao','-data',
                       f'tsize={request["size"]}', '-'], recorder_line, stdin=source)
    (closing if closing.started else writing).complete()
    with open(path,'rb',buffering=0) as disc:
        verify(disc, request['size'], request['digest'])


@contextmanager
def volume(path, filesystem, writable):
    with tempfile.TemporaryDirectory(prefix='fusion-iso-volume-', dir='/run') as directory:
        options = ('rw' if writable else 'ro')+',nodev,nosuid,noexec'
        ventoy.run(['mount','-t',filesystem,'-o',options,path,directory])
        completed = False
        try:
            yield Path(directory)
            completed = True
        finally:
            with progress.Step(progress.SYNC, emit if writable and completed else None):
                ventoy.run(['umount','--',directory],timeout=120)


def ventoy_write(request, target, source):
    # The existing engine supports non-hybrid optical installers (including Windows/WinPE) on USB.
    ventoy.requirements()
    def disk():
        for d in ventoy.disk_inventory():
            if d['path'] == target['path'] and not d['blocked'] and devices.disk_identity(d) == target['disk_id']:
                return d
        raise ValueError('The selected USB disk changed or cannot run Ventoy.')
    drive = disk()
    with ventoy.engine() as root:
        installed = ventoy.probe(root, drive['path'])
        if not installed:
            choice = {'path':drive['path'], 'erase_confirmed':drive['path'],
                      'style':'gpt' if drive['size']>2*1024**4 else 'mbr','secure_boot':True}
            ventoy.validate_operation('install', choice, drive, None)
            with progress.Step(progress.VENTOY, emit):
                devices.selected(request, set(request['source_devices']))
                ventoy.write_engine(root,ventoy.command('install', choice, None))
                ventoy.run(['udevadm','settle','--timeout=15'])
                if not ventoy.probe(root,drive['path']):
                    raise RuntimeError('The Ventoy installation could not be verified.')
    drive = disk()
    ventoy.unmount_disk(drive)
    drive = disk()
    # udev can still have pre-format labels when Ventoy has just finished.
    # Read the two filesystem signatures from the selected disk before mounting.
    for part in drive.get('children', []):
        if part.get('partn') in (1, 2):
            metadata = probe_fs(part['path'])
            part['fstype'] = metadata.get('TYPE', '')
            part['label'] = metadata.get('LABEL', '')
    parts = ventoy.ventoy_partitions(drive)
    if not parts or any(ventoy.mounts(n) for n in ventoy.descendants(drive)):
        raise RuntimeError('The Ventoy data partition is unavailable.')
    part = parts[0]
    fs = {'exfat':'exfat','ntfs':'ntfs3','vfat':'vfat','ext4':'ext4','xfs':'xfs'}.get(part['fstype'])
    if not fs:
        raise RuntimeError('The Ventoy data filesystem is unsupported.')
    if fs == 'vfat' and request['size'] >= 2**32:
        raise ValueError('This ISO exceeds the FAT32 file size limit on this Ventoy drive.')
    grub_editor.private_mounts()
    stem = re.sub(r'[^\w. -]', '_', Path(request['name']).stem)[:64].strip('. ') or 'Installer'
    name = f'{stem}-{request["digest"][:16]}.iso'
    with volume(part['path'],fs,True) as mount:
        dest = mount/name
        if dest.is_symlink() or (dest.exists() and not dest.is_file()):
            raise ValueError('The destination name is already occupied.')
        if not dest.exists():
            if shutil.disk_usage(mount).free < request['size']:
                raise ValueError('The destination is too small for this image.')
            stage('Copying the ISO to Ventoy…')
            with tempfile.NamedTemporaryFile(dir=mount,prefix='.fusion-',delete=False) as out:
                pending = Path(out.name)
                try:
                    write_bytes(source,out,request['size'],request['digest'])
                    os.rename(pending,dest)
                finally:
                    pending.unlink(missing_ok=True)
        else:
            emit({'step': progress.WRITE, 'state': 'skipped'})
    with volume(part['path'],fs,False) as mount, os.fdopen(
            os.open(mount/name, os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW), 'rb') as result:
        found = os.fstat(result.fileno())
        if not stat.S_ISREG(found.st_mode) or found.st_size != request['size']:
            raise OSError('The existing destination file has a different size.')
        verify(result,request['size'],request['digest'])


def write(request, source):
    if os.geteuid() != 0:
        raise PermissionError('Administrator authentication is required.')
    expected = {'usb':('raw','windows-usb','ventoy'),'optical':('optical',),'recovery':('recovery',)}
    st = os.fstat(source.fileno())
    action = request['action']
    if (action not in expected.get(request['mode'], ()) or not stat.S_ISREG(st.st_mode)
            or request['size'] != st.st_size or st.st_size <= 0
            or not re.fullmatch('[0-9a-f]{64}',request['digest'])):
        raise ValueError('Invalid ISO write request.')
    protected = devices.source_devices(source) | set(request['source_devices'])
    lockfd = os.open('/run/hyperfusion-ventoy.lock', os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC, 0o600)
    with os.fdopen(lockfd,'r+') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('Another media operation is in progress.') from None
        target = devices.selected(request, protected)
        check_size(target, request['size'], action)
        stage('Checking the destination…')
        devices.unmount(target)
        target = devices.selected(request, protected)
        if target['mounts']:
            raise ValueError('The destination is still mounted.')
        if action in ('raw', 'windows-usb'):
            write_device(target,source,request['size'],request['digest'],True)
        elif action == 'ventoy':
            ventoy_write(request,target,source)
        elif action == 'optical':
            optical_write(request,target,source)
        else:
            recovery_write(request,target,source,protected)
    return {'ok': True, 'stage':'Write verified. The installer is ready.'}


def main(args):
    try:
        if args == ['list']:
            emit(list_targets(ventoy.read_request()))
        elif args == ['burn']:
            return prepare(ventoy.read_request())
        elif len(args)==2 and args[0]=='--write':
            with os.fdopen(os.dup(sys.stdin.fileno()), 'rb') as payload:
                emit(write(json.loads(args[1]), payload))
        else:
            raise ValueError('Open ISO Burner from Control Panel.')
    except (ValueError, OSError, RuntimeError, KeyError, subprocess.SubprocessError) as error:
        emit({'ok':False, 'error':str(error)})
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
