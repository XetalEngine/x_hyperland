"""Inspect installer media and build a bootable recovery filesystem as the desktop user."""
import errno
import fcntl
import hashlib
import lzma
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import stat
import subprocess
import tempfile
import time
import uuid

from iso_devices import MIB, token
import iso_progress as progress
import ventoy
from ventoy import ENV

CONFIG = '/hyperfusion-recovery/boot.cfg'
CHUNK = 4 * MIB


def cmd(args, *, fds=(), cwd=None):
    p = subprocess.run(list(map(str, args)), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, env=ENV, cwd=cwd, pass_fds=fds)
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout).decode(errors='replace')[-1200:].strip() or f'{args[0]} failed.')
    return p.stdout


def archiver():
    for name in ('7zz', '7z'):
        if path := shutil.which(name, path=ENV['PATH']):
            return path
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from archive_manager.engine import binary
    return str(binary())


def source_token(stream):
    st = os.fstat(stream.fileno())
    return token([st.st_dev, st.st_ino, st.st_size, st.st_ctime_ns, st.st_mtime_ns])


def digest(stream, size, update=None):
    stream.seek(0)
    total = size
    result = hashlib.sha256()
    while total:
        block = stream.read(min(CHUNK, total))
        if not block:
            raise OSError('The image or destination ended before verification finished.')
        result.update(block)
        total -= len(block)
        if update:
            update(size - total, size)
    stream.seek(0)
    return result.hexdigest()


def archive_entries(stream, archive_type):
    fd = stream.fileno()
    records = {}
    with subprocess.Popen([archiver(), 'l', '-slt', '-ba', '-t'+archive_type, '--', f'/proc/self/fd/{fd}'],
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors='replace',
                          env=ENV, pass_fds=(fd,)) as proc:
        row = {}
        for line in proc.stdout:
            line = line.rstrip('\r\n')
            if not line:
                if 'Path' in row:
                    name = row['Path']
                    if name in records or len(records) >= 250000:
                        proc.kill()
                        raise ValueError('The image contains conflicting or excessive file entries.')
                    records[name] = row
                row = {}
            elif ' = ' in line:
                key, value = line.split(' = ', 1)
                row[key] = value
        if 'Path' in row:
            records[row['Path']] = row
        if proc.wait():
            raise ValueError('The selected file is not a readable ISO image.')
    return records


def filesystem_size(payload, entries):
    # Allow for allocation tables/inodes, directory entries and alignment.
    extra = max(40*MIB, payload//25) + entries*512
    return max(72*MIB, ((payload + extra + MIB-1)//MIB)*MIB)


def inspect(stream):
    st = os.fstat(stream.fileno())
    if not stat.S_ISREG(st.st_mode) or st.st_size < 32768:
        raise ValueError('Choose a local ISO image.')
    headers = os.pread(stream.fileno(), 256 * 2048, 0)
    descriptors = [headers[i:i+2048] for i in range(32768, len(headers), 2048)]
    if not any(s[1:6] in (b'CD001', b'NSR02', b'NSR03', b'BEA01') for s in descriptors):
        raise ValueError('The selected file is not a readable ISO image.')
    optical_boot = any(s.startswith(b'\x00CD001\x01EL TORITO SPECIFICATION') for s in descriptors)
    mbr = headers[510:512] == b'\x55\xaa' and any(
        headers[i+4] and int.from_bytes(headers[i+12:i+16], 'little') for i in range(446, 510, 16))
    archive_type = 'udf' if any(s[1:6] in (b'NSR02', b'NSR03') for s in descriptors) else 'iso'
    entries = archive_entries(stream, archive_type)
    names = {name.casefold(): name for name in entries}
    loop = next((path for path in ('boot/grub/loopback.cfg', 'grub/loopback.cfg')
                 if path in names), '')
    efi = {'x86_64': 'x64', 'aarch64': 'aa64', 'i686': 'ia32', 'i386': 'ia32'}.get(platform.machine(), '')
    winloader = names.get('efi/boot/boot' + efi + '.efi', '')
    winbios = names.get('bootmgr', '')
    windows = ('sources/boot.wim' in names and (winloader if Path('/sys/firmware/efi').exists() else winbios))
    recipe = 'loopback' if loop else 'windows' if windows else ''
    bios_files = {name: names[path] for name, path in (('BCD','boot/bcd'), ('boot.sdi','boot/boot.sdi'),
                  ('boot.wim','sources/boot.wim')) if path in names}
    usb_efi = 'sources/boot.wim' in names and any(
        f'efi/boot/boot{arch}.efi' in names for arch in ('x64', 'ia32', 'aa64', 'arm'))
    usb_bios = bool(winbios and len(bios_files) == 3)
    windows_size = sum(int(row.get('Size') or 0) for name, row in entries.items()
                       if not name.startswith('[BOOT]/')) if windows or usb_efi or usb_bios else 0
    recovery_bytes = filesystem_size(windows_size if recipe == 'windows' else st.st_size, len(entries))
    return {'bytes': st.st_size, 'source_token': source_token(stream), 'hybrid': bool(mbr),
            'gpt4k': headers[4096:4104] == b'EFI PART', 'optical_boot': optical_boot,
            'recipe': recipe, 'archive_type': archive_type, 'loop': names.get(loop, ''), 'win_efi': winloader, 'win_bios': winbios,
            'usb_efi': usb_efi, 'usb_bios': usb_bios,
            'windows_usb_bytes': MIB + filesystem_size(windows_size, len(entries)) if usb_efi or usb_bios else 0,
            'bios_files': bios_files, 'recovery_bytes': recovery_bytes}, entries


def loop_config(info, unique):
    image = '/hyperfusion-recovery/'+unique+'/installer.iso'
    # Paths inside the ISO come from a case-insensitive match against fixed loader names.
    return (f'set iso_path={image}\nexport iso_path\nset isofile=$iso_path\nexport isofile\n'
            'insmod loopback\ninsmod iso9660\nloopback loop "$iso_path"\nset root=(loop)\n'
            f'configfile (loop)/{info["loop"]}\n')


def windows_config(info):
    lines = ['if [ "$grub_platform" = efi ]; then']
    if info['win_efi']:
        lines += ['  insmod chain', '  chainloader /' + info['win_efi'], '  boot']
    else:
        lines += ["  echo 'This Windows image requires legacy BIOS.'", '  sleep 5']
    lines.append('else')
    if info['win_bios']:
        files = {'bootmgr': info['win_bios'], **info['bios_files']}
        lines += ['  linux16 /hyperfusion-recovery/wimboot',
                  '  initrd16 ' + ' '.join(f'newc:{name}:/{path}' for name, path in files.items()), '  boot']
    else:
        lines += ["  echo 'This Windows image requires UEFI.'", '  sleep 5']
    return '\n'.join(lines+['fi', ''])


def install_wimboot(work, directory):
    # Reuse the verified offline Ventoy bundle's BIOS WinPE loader.
    # Loading bootmgr as NTLDR directly fails on modern Windows media on GPT disks.
    disk = work/'ventoy-efi.img'
    with ventoy.engine() as engine, lzma.open(engine/'ventoy/ventoy.disk.img.xz') as source, disk.open('xb') as out:
        shutil.copyfileobj(source, out, CHUNK)
    try:
        compressed = cmd(['mtype', '-i', disk, '::/ventoy/wimboot.x86_64.xz'])
        (directory/'wimboot').write_bytes(lzma.decompress(compressed))
    finally:
        disk.unlink()


def split_windows_install(splitter, source, work, report):
    if any(re.fullmatch(r'install\d*\.swm', p.name, re.IGNORECASE) for p in source.parent.iterdir()):
        raise ValueError('The Windows image already contains conflicting split installation files.')
    with tempfile.TemporaryDirectory(dir=work) as temp:
        first = Path(temp)/'install.swm'
        split = progress.Step(progress.SPLIT, report)
        def split_file(path):
            progress.run_tool([splitter, 'split', path, first, '3800'],
                              lambda line: progress.tool_percent(split, line))
        try:
            split_file(source)
        except progress.ToolError as error:
            if error.code != 68 or 'solid' not in str(error).lower():
                split.start()
                raise
            # Some custom installers use solid ESD compression even with an .wim extension.
            # Split WIMs need independent resources. Export all editions and retain their order.
            regular = Path(temp)/'install.wim'
            with progress.Step(progress.CONVERT, report) as convert:
                progress.run_tool([splitter, 'export', source, 'all', regular, '--compress=LZX:35', '--threads=8'],
                                  lambda line: progress.tool_percent(convert, line))
            split.start()
            split_file(regular)
        parts = sorted(Path(temp).glob('*.swm'))
        if not first.is_file() or any(part.stat().st_size >= 2**32 for part in parts):
            raise ValueError('A Windows installation file exceeds the FAT32 file size limit.')
        for part in parts:
            part.rename(source.parent/part.name)
    source.unlink()
    split.complete()


def windows_files(stream, entries, tree, archive_type, report=None, *, reserved_root=None):
    lookup = set()
    oversized = []
    splitter = shutil.which('wimlib-imagex', path=ENV['PATH'])
    if not splitter:
        local = Path(__file__).resolve().parent/'.build/wimlib/bin/wimlib-imagex'
        if local.is_file() and os.access(local, os.X_OK):
            splitter = str(local)
    for name, row in entries.items():
        if name == '[BOOT]' or name.startswith('[BOOT]/'):
            continue
        path = PurePosixPath(name)
        if (path.is_absolute() or str(path) != name or '..' in path.parts or not path.parts
                or any(ord(c) < 32 or c in '\\:*?"<>|' for c in name)
                or name.casefold() in lookup or path.parts[0].casefold() == reserved_root
                or row.get('Symbolic Link') or row.get('Hard Link') or re.search(r'\bl[rwx-]{9}', row.get('Attributes',''))):
            raise ValueError('The Windows image contains a path that cannot be placed on boot media.')
        lookup.add(name.casefold())
        if int(row.get('Size') or 0) >= 2**32:
            if name.casefold() not in ('sources/install.wim', 'sources/install.esd') or not splitter:
                raise ValueError('FAT32 needs wimlib-imagex for large Windows installation files. Other files must be smaller than 4 GiB.')
            oversized.append(path)
    fd = stream.fileno()
    with progress.Step(progress.EXTRACT, report) as extract:
        progress.run_tool([archiver(), 'x', '-t'+archive_type, '-y', '-bsp1', '-bso0', '-bse2', '-bb0',
                           '-x![BOOT]', '-o'+str(tree), '--', f'/proc/self/fd/{fd}'],
                          lambda line: progress.tool_percent(extract, line), fds=(fd,))
        for path in tree.rglob('*'):
            if path.is_symlink() or not (path.is_file() or path.is_dir()):
                raise ValueError('The Windows image contains a link or special file.')
    for path in oversized:
        source = tree/path
        split_windows_install(splitter, source, tree.parent, report)
    sizes = [p.stat().st_size for p in tree.rglob('*') if p.is_file()]
    if any(size >= 2**32 for size in sizes):
        raise ValueError('A Windows installation file exceeds the FAT32 file size limit.')
    return sum(sizes)


def copy_to_fat(tree, image, step):
    total = sum(1 for _ in tree.rglob('*'))
    started = 0
    last_log = 0.
    def copying(line):
        nonlocal started, last_log
        if line.startswith('Copying '):
            # mcopy announces each entry before copying it, including directories.
            step.update(started, total, 'items')
            started += 1
            now = time.monotonic()
            if now - last_log >= 2 or line.lower().endswith(('.wim', '.swm', '.esd')):
                step.log(line)
                last_log = now
    progress.run_tool(['mcopy', '-s', '-v', '-Q', '-i', image, *sorted(tree.iterdir()), '::/'], copying)
    step.update(total, total, 'items')


def build(stream, info, entries, work, *, sector=512, start=0, report=None):
    if not info['recipe']:
        raise ValueError('GRUB recovery needs a loopback-capable Linux installer or compatible Windows setup media.')
    tree = work/'files'
    tree.mkdir()
    unique = uuid.uuid4().hex
    filesystem = work/'recovery.img'
    with filesystem.open('xb') as out:
        out.truncate(info['recovery_bytes'])
    folder = tree/CONFIG.strip('/')
    building = progress.Step(progress.BUILD, report)
    if info['recipe'] == 'loopback':
        building.start()
        folder.parent.mkdir()
        image = folder.parent/unique/'installer.iso'
        image.parent.mkdir()
        with image.open('xb') as out:
            try:
                fcntl.ioctl(out, getattr(fcntl, 'FICLONE', 0x40049409), stream.fileno())
            except OSError as exc:
                if exc.errno not in (errno.EXDEV, errno.EINVAL, errno.ENOTTY, errno.EOPNOTSUPP):
                    raise
                stream.seek(0)
                copied = 0
                while block := stream.read(CHUNK):
                    out.write(block)
                    copied += len(block)
                    building.update(copied, info['bytes'])
        folder.write_text(loop_config(info, unique))
        cmd(['mkfs.ext2', '-q', '-F', '-b', '4096', '-m', '0', '-N', '128', '-L', 'HF_RECOVERY',
             '-U', str(uuid.UUID(unique)), '-d', tree, filesystem])
    else:
        payload = windows_files(stream, entries, tree, info['archive_type'], report, reserved_root='hyperfusion-recovery')
        building.start()
        with filesystem.open('r+b') as out:
            out.truncate(max(info['recovery_bytes'], filesystem_size(payload, len(entries)), 66560*sector))
        folder.parent.mkdir()
        if info['win_bios']:
            install_wimboot(work, folder.parent)
        folder.write_text(windows_config(info))
        cmd(['mkfs.fat', '-F', '32', '-S', str(sector), '-h', str(start), '-n', 'HF_RECOVERY', filesystem])
        copy_to_fat(tree, filesystem, building)
    building.complete()
    return filesystem
