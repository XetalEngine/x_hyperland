"""Build a single-installer Windows USB image as the desktop user."""
from pathlib import Path
import os
import shutil
import struct
import subprocess

from iso_devices import MIB
import iso_progress as progress
from iso_recovery import cmd, copy_to_fat, install_wimboot, windows_files
from ventoy import ENV


def syslinux_tools():
    """Find a matching legacy boot installer and its BIOS modules."""
    for prefix in (Path('/usr'), Path(__file__).resolve().parent/'.build/syslinux/usr'):
        installer = prefix/'bin/syslinux'
        if not os.access(installer, os.X_OK):
            continue
        for directory in ('lib/syslinux/bios', 'lib/syslinux/modules/bios', 'lib/syslinux', 'share/syslinux'):
            modules = prefix/directory
            if not all((modules/name).is_file() for name in ('linux.c32', 'libcom32.c32')):
                continue
            for mbr in (modules/'mbr.bin', prefix/'lib/syslinux/mbr/mbr.bin', prefix/'lib/SYSLINUX/mbr.bin'):
                if mbr.is_file() and mbr.stat().st_size == 440:
                    return installer, modules, mbr
    return None


def add_bios_files(tree, modules, info):
    # Keep the ISO's own root and boot directories intact, including on custom WinPE media.
    existing = {p.name.casefold() for p in tree.iterdir()}
    index = 0
    while f'hfboot{index:02d}' in existing:
        index += 1
    name = f'HFBOOT{index:02d}'
    directory = tree/name
    directory.mkdir()
    for filename in ('linux.c32', 'libcom32.c32'):
        shutil.copyfile(modules/filename, directory/filename)
    install_wimboot(tree.parent, directory)
    files = {'bootmgr': info['win_bios'], **info['bios_files']}
    initrd = ','.join(f'/{path}@{alias}' for alias, path in files.items())
    (directory/'syslinux.cfg').write_text(
        'DEFAULT windows\nPROMPT 0\nLABEL windows\n  COM32 linux.c32\n'
        f'  APPEND /{name}/wimboot quiet initrdfile={initrd}\n')
    return name


def occupied_bytes(stream):
    """Find the end of all allocated FAT32 clusters, including both allocation tables."""
    stream.seek(MIB)
    bpb = stream.read(512)
    sector, cluster, reserved, tables = struct.unpack_from('<HBHB', bpb, 11)
    total, fat_size = struct.unpack_from('<II', bpb, 32)
    data = reserved + tables*fat_size
    if sector not in (512, 1024, 2048, 4096) or not cluster or not fat_size or total <= data:
        raise ValueError('Invalid FAT32 layout in the prepared USB image.')
    end = 2 + (total-data)//cluster
    while end > 2:
        start = max(2, end - 16384)
        stream.seek(MIB + reserved*sector + start*4)
        entries = stream.read((end-start)*4)
        for i in range(end-start-1, -1, -1):
            if struct.unpack_from('<I', entries, i*4)[0] & 0x0fffffff:
                return MIB + (data + (start+i-1)*cluster)*sector
        end = start
    raise ValueError('The prepared Windows USB filesystem is empty.')


def build(source, info, entries, work, target, report=None):
    sector = target['sector']
    bios = syslinux_tools() if info['usb_bios'] and sector == 512 else None
    if not (info['usb_efi'] or bios):
        raise ValueError('This installer has no compatible direct USB boot method for this drive.')
    # An MBR entry and the FAT32 BPB both use 32-bit sector counts.
    sectors = min(target['size']//sector, 0xffffffff)
    if sectors*sector < max(info['windows_usb_bytes'], MIB + 66560*sector):
        raise ValueError('The destination is too small for this image.')
    tree = work/'files'
    tree.mkdir()
    payload = windows_files(source, entries, tree, info['archive_type'], report)
    if payload >= sectors*sector - MIB:
        raise ValueError('The destination is too small for this image.')
    building = progress.Step(progress.BUILD, report).start()
    if bios:
        installer, modules, mbr = bios
        directory = add_bios_files(tree, modules, info)
    image = work/'windows-usb.img'
    with image.open('xb') as stream:
        stream.truncate(sectors*sector)
    start = MIB//sector
    args = ['sfdisk', '--no-reread', '--wipe', 'never', '--wipe-partitions', 'never']
    if sector != 512:
        args += ['--sector-size', str(sector)]
    layout = f'label: dos\nunit: sectors\n\nstart={start}, size={sectors-start}, type=c, bootable\n'
    result = subprocess.run([*args, image], input=layout, capture_output=True, text=True, env=ENV)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or 'Could not prepare the USB partition table.')
    cmd(['mkfs.fat', '-I', '--mbr=n', '--offset', str(start), '-F', '32', '-S', str(sector),
         '-h', str(start), '-D', '128', '-n', 'WIN_INSTALL', image])
    copy_to_fat(tree, f'{image}@@{MIB}', building)
    if bios:
        cmd([installer, '--install', '--offset', str(MIB), '--directory', '/'+directory, image])
        with image.open('r+b') as stream:
            stream.write(mbr.read_bytes())  # Leave the disk ID, active flag and partition table intact.
    with image.open('r+b') as stream:
        # The partition spans the USB. Only allocated data needs to be written and read back.
        stream.truncate(occupied_bytes(stream))
    building.complete()
    return image
