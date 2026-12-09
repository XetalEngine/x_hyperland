"""Exercise ISO Burner on regular files and synthetic disk inventories only."""
import hashlib
import io
import itertools
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/hypr/control_panel'))
import grub_editor
import iso_burner as burner
import iso_devices as devices
import iso_progress as progress
import iso_recovery as recovery
import iso_windows_usb as windows_usb

MIB = devices.MIB


class TargetTests(unittest.TestCase):
    def setUp(self):
        self.disk = {'type': 'disk', 'path': '/dev/sdz', 'maj:min': '8:240', 'size': 10**9,
                     'log-sec': 512, 'tran': 'sata'}
        self.part = {'type': 'part', 'path': '/dev/sdz1', 'maj:min': '8:241', 'size': 8*10**8,
                     'parttype': '0fc63daf-8483-4772-8e79-3d69d8477de4', 'fstype': 'ext4'}

    def test_recovery_spare_disk_partition_and_system_sibling(self):
        self.assertEqual(devices.eligible(self.disk, self.disk, set()), ['recovery'])
        self.disk['children'] = [dict(self.part, path='/dev/sdz2', mountpoints=['/'], **{'maj:min': '8:242'}), self.part]
        self.assertEqual(devices.eligible(self.disk, self.disk, set()), [])
        self.assertEqual(devices.eligible(self.disk, self.part, {'8:242'}), ['recovery'])
        self.assertEqual(devices.eligible(self.disk, self.part, {'8:241'}), [])
        self.assertEqual(devices.eligible(self.disk, self.part, {'8:240'}), [])
        self.part['start'] = 2048
        sibling = dict(self.part, path='/dev/sdz2', start=4096)
        self.disk['children'] = [self.part, sibling]
        self.assertEqual(devices.eligible(self.disk, self.part, set()), [])
        self.disk['children'] = [self.part]
        for key, value in [('ro', True), ('mountpoints', ['/boot']), ('holders', ['dm-0']),
                           ('fstype', 'swap'), ('parttype', 'c12a7328-f81f-11d2-ba4b-00a0c93ec93b')]:
            with self.subTest(key=key):
                self.assertEqual(devices.eligible(self.disk, dict(self.part, **{key: value}), set()), [])

    def test_usb_raw_can_replace_existing_data_only_on_selected_removable_drive(self):
        self.disk['children'] = [self.part]
        self.assertEqual(devices.eligible(self.disk, self.disk, set()), [])
        self.disk['tran'] = 'usb'
        self.assertEqual(devices.eligible(self.disk, self.disk, set()), ['usb'])
        self.assertEqual(devices.eligible(self.disk, self.disk, {'8:241'}), [])
        self.part['mountpoints'] = ['/home']
        self.assertEqual(devices.eligible(self.disk, self.disk, set()), [])

    def test_selection_must_match_current_disk_and_partition_layout(self):
        self.disk['children'] = [self.part]
        before = devices.media_layout(self.disk)
        self.part['uuid'] = 'replacement'
        self.assertNotEqual(before, devices.media_layout(self.disk))
        target = {'path': self.part['path'], 'token': 'current', 'dev': '8:241', 'modes': ['recovery']}
        with patch.object(devices, 'inventory', return_value=[target]), patch.object(os, 'stat') as dev:
            dev.return_value.st_mode = stat.S_IFBLK
            dev.return_value.st_rdev = os.makedev(8, 241)
            request = dict(path=target['path'], token='current', mode='recovery')
            self.assertEqual(devices.selected(request, set()), target)
            for change in ({'path': '/dev/sdy1'}, {'token': 'old'}, {'mode': 'usb'}):
                with self.assertRaises(ValueError):
                    devices.selected({**request, **change}, set())

    def test_boot_method_and_size_are_checked_before_writing(self):
        dvd = dict(hybrid=False, optical_boot=True, usb_efi=False, usb_bios=False)
        hybrid = dict(dvd, hybrid=True)
        win = dict(dvd, usb_efi=True)
        self.assertEqual(burner.method('usb', hybrid, 'direct'), 'raw')
        self.assertEqual(burner.method('usb', win, 'direct'), 'windows-usb')
        for image in (dvd, hybrid, win):
            self.assertEqual(burner.method('usb', image, 'ventoy'), 'ventoy')
            with self.assertRaisesRegex(ValueError, 'Reopen ISO Burner'):
                burner.method('usb', image)  # A stale confirmation promised to preserve Ventoy files.
        with self.assertRaisesRegex(ValueError, 'Choose Ventoy USB'):
            burner.method('usb', dvd, 'direct')
        self.assertEqual(burner.method('optical', {'optical_boot': True}), 'optical')
        with self.assertRaises(ValueError):
            burner.method('optical', {'optical_boot': False})
        with self.assertRaises(ValueError):
            burner.method('usb', dict(dvd, optical_boot=False), 'direct')
        with self.assertRaises(ValueError):
            burner.method('recovery', {'recipe': ''})
        with self.assertRaises(ValueError):
            burner.check_size({'kind':'disk','size':72*MIB}, 72*MIB, 'recovery')
        burner.check_size({'kind':'part','size':72*MIB}, 72*MIB, 'recovery')


class MediaTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def run_tool(self, *args):
        return subprocess.run(list(map(str, args)), check=True, capture_output=True).stdout

    def test_verification_fails_if_any_written_byte_differs(self):
        content = b'installer media' * 200
        sha = hashlib.sha256(content).hexdigest()
        with tempfile.TemporaryFile() as out, patch.object(burner, 'emit'):
            burner.write_bytes(io.BytesIO(content), out, len(content), sha)
            burner.verify(out, len(content), sha)
            out.seek(0)
            out.write(b'X')
            out.flush()
            with self.assertRaisesRegex(OSError, 'Verification failed'):
                burner.verify(out, len(content), sha)

    def test_write_counts_only_synced_bytes_and_verify_has_its_own_counter(self):
        content = bytes(range(40))
        expected = hashlib.sha256(content).hexdigest()
        events, flushes = [], []
        with tempfile.TemporaryFile() as out:
            def synced(fd):
                self.assertEqual(fd, out.fileno())
                flushes.append(out.tell())
            def record(event):
                if event.get('step') == progress.WRITE and event.get('done'):
                    self.assertLessEqual(event['done'], flushes[-1])
                events.append(event)
            with (patch.object(burner, 'emit', record), patch.object(os, 'fsync', synced),
                  patch.object(recovery, 'CHUNK', 4), patch.object(burner, 'SYNC_BATCH', 16),
                  patch.object(progress.time, 'monotonic', side_effect=itertools.count(1))):
                burner.write_bytes(io.BytesIO(content), out, len(content), expected)
                burner.verify(out, len(content), expected)
        self.assertEqual(flushes, [16, 32, 40])
        for name in (progress.WRITE, progress.VERIFY):
            measured = [e for e in events if e['step'] == name and 'done' in e]
            self.assertTrue(any(0 < e['done'] < len(content) for e in measured))
            self.assertEqual(measured[-1], dict(step=name, state='complete', done=40, total=40, unit='bytes'))

    def test_flush_failure_or_checksum_mismatch_cannot_report_completion(self):
        contents = b'some data'
        expected = hashlib.sha256(contents).hexdigest()
        events = []
        with (tempfile.TemporaryFile() as out, patch.object(burner, 'emit', events.append),
              patch.object(os, 'fsync', side_effect=OSError('flush failed'))):
            with self.assertRaisesRegex(OSError, 'flush failed'):
                burner.write_bytes(io.BytesIO(contents), out, len(contents), expected)
            with self.assertRaisesRegex(OSError, 'Verification failed'):
                burner.verify(out, len(contents), '0'*64)
        self.assertFalse(any(e.get('state') == 'complete' or e.get('done') == len(contents) for e in events))

    def test_step_plan_tracks_only_the_work_this_image_requires(self):
        raw = burner.phase_plan('raw', {}, {}, {})
        self.assertEqual(raw, [progress.CHECK, progress.WRITE, progress.SYNC, progress.VERIFY])
        plan = burner.phase_plan('windows-usb', {}, {'Sources/INSTALL.WIM': {'Size': 2**32}}, {})
        self.assertEqual(plan, [progress.EXTRACT, progress.SPLIT, progress.BUILD, *raw])
        plan = burner.phase_plan('recovery', {'recipe': 'loopback'}, {}, {'kind': 'disk'})
        self.assertEqual(plan, [progress.BUILD, progress.CHECK, progress.PARTITION, *raw[1:], progress.GRUB])

    @unittest.skipUnless(shutil.which('sfdisk'), 'requires util-linux')
    def test_blank_disk_allocates_only_sized_gpt_partition(self):
        disk = self.root/'disk.img'
        with disk.open('wb') as stream:
            stream.truncate(200 * MIB)
        for windows in (True, False):
            partuuid = str(uuid.uuid4())
            subprocess.run(['sfdisk',disk], input=burner.partition_script(72*MIB,512,partuuid,windows),
                           capture_output=True, text=True, check=True)
            table = json.loads(self.run_tool('sfdisk', '--json', disk))['partitiontable']
            part, = table['partitions']
            self.assertEqual((part['start'], part['size'], part['uuid'].lower()), (2048, 72*MIB//512, partuuid))
            self.assertGreater(table['lastlba'] - part['start'] - part['size'], 125*MIB//512)

    def make_iso(self, files):
        if not shutil.which('xorriso'):
            self.skipTest('requires xorriso')
        tree = self.root/'iso'
        for name, contents in files.items():
            path = tree/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(contents)
        image = self.root/'test media.ISO'
        self.run_tool('xorriso', '-as', 'mkisofs', '-quiet', '-R', '-J', '-o', image, tree)
        return image

    @unittest.skipUnless(shutil.which('mkfs.ext2') and shutil.which('grub-fstest'), 'requires ext2 and GRUB tools')
    def test_linux_installer_can_be_found_by_the_persistent_grub_entry(self):
        image = self.make_iso({'boot/grub/loopback.cfg': b"echo 'Linux installer'\n"})
        with burner.open_iso(str(image)) as stream:
            info, entries = recovery.inspect(stream)
            self.assertEqual(info['recipe'], 'loopback')
            fs_image = recovery.build(stream, info, entries, self.root)
        fs = burner.probe_fs(fs_image)
        config = self.run_tool('grub-fstest', fs_image, 'cat', recovery.CONFIG)
        inner = config.splitlines()[0].decode().removeprefix('set iso_path=')
        self.run_tool('grub-fstest', fs_image, 'cmp', inner, image)
        self.assertIn(b'configfile (loop)/boot/grub/loopback.cfg', config)
        boot = self.root/'host/boot/grub/grub.cfg'
        boot.parent.mkdir(parents=True)
        boot.write_text("menuentry 'Existing Linux' { echo original; }\n")
        store = grub_editor.Store(self.root/'host')
        store.generator.parent.mkdir(parents=True)
        part = dict(path='/dev/sdz2', partuuid=str(uuid.uuid4()))
        for _ in range(2):
            burner.publish_recovery(store, part, fs, image.name, config)
        self.assertIn("menuentry 'Existing Linux'", boot.read_text())
        self.assertEqual(len(store.entries()), 1)
        self.assertIn(fs['UUID'], store.generator.read_text())
        self.run_tool('grub-script-check', boot)

    @unittest.skipUnless(shutil.which('mkfs.fat') and shutil.which('mcopy'), 'requires FAT and mtools')
    def test_windows_recovery_uses_real_boot_files_on_fat(self):
        image = self.make_iso({'bootmgr': b'BIOS', 'efi/boot/bootx64.efi': b'EFI', 'sources/boot.wim': b'WinPE'})
        with burner.open_iso(str(image)) as stream:
            info, entries = recovery.inspect(stream)
            self.assertEqual(info['recipe'], 'windows')
            fs_image = recovery.build(stream, info, entries, self.root)
        self.assertEqual(burner.probe_fs(fs_image)['TYPE'], 'vfat')
        self.assertEqual(self.run_tool('mtype', '-i', fs_image, '::/sources/boot.wim'), b'WinPE')
        grub = self.run_tool('mtype', '-i', fs_image, '::'+recovery.CONFIG)
        self.assertIn(b'chainloader /efi/boot/bootx64.efi', grub)
        self.assertIn(b'linux16 /hyperfusion-recovery/wimboot', grub)
        self.assertIn(b'newc:boot.wim:/sources/boot.wim', grub)
        self.assertGreater(len(self.run_tool('mtype', '-i', fs_image, '::/hyperfusion-recovery/wimboot')), 16384)

    @unittest.skipUnless(all(shutil.which(t) for t in ('sfdisk', 'mkfs.fat', 'mcopy', 'mtype')), 'requires FAT tools')
    def test_direct_windows_usb_uses_full_target_and_preserves_efi_loader(self):
        # Media detection must work regardless of the host architecture or its current firmware.
        image = self.make_iso({'EFI/Boot/bootaa64.efi': b'original ARM loader', 'sources/boot.wim': b'WinPE',
                               'sources/install.swm': b'edition 1', 'sources/install2.swm': b'edition 2'})
        for sector in (512, 4096):
            with self.subTest(sector=sector), burner.open_iso(str(image)) as stream:
                work = self.root/str(sector)
                work.mkdir()
                info, entries = recovery.inspect(stream)
                self.assertTrue(info['usb_efi'])
                self.assertFalse(info['usb_bios'])
                capacity = 384*MIB
                disk = windows_usb.build(stream, info, entries, work, dict(size=capacity, sector=sector))
                self.assertLess(disk.stat().st_size, capacity)
                with disk.open('r+b') as out:
                    out.truncate(capacity)  # A real target already has its full size.
                args = ('--sector-size', str(sector)) if sector != 512 else ()
                table = json.loads(self.run_tool('sfdisk', *args, '--json', disk))['partitiontable']
                part, = table['partitions']
                self.assertEqual((table['label'], part['type'], part['bootable']), ('dos', 'c', True))
                self.assertEqual(part['start'] * sector, MIB)
                self.assertEqual((part['start'] + part['size'])*sector, capacity)
                fat = f'{disk}@@{MIB}'
                for path, content in [('EFI/Boot/bootaa64.efi', b'original ARM loader'),
                                      ('sources/install2.swm', b'edition 2')]:
                    self.assertEqual(self.run_tool('mtype', '-i', fat, '::/'+path), content)

    def test_windows_split_retries_solid_compression_and_keeps_all_editions(self):
        source = self.root/'install.wim'
        source.write_bytes(b'solid')
        def convert(args, line_received):
            if args[1] == 'split' and args[2] == source:
                raise progress.ToolError(68, 'Splitting of WIM containing solid resources is not supported')
            if args[1] == 'export':
                self.assertEqual(args[2:4], [source, 'all'])
                line_received('Archiving file data: 1 GiB of 4 GiB (25%) done')
                args[4].write_bytes(b'ordinary WIM')
            else:
                line_received('Splitting WIM: 1 MiB of 2 MiB (50%) written, part 1 of 2')
                self.assertEqual(args[2].read_bytes(), b'ordinary WIM')
                args[3].write_bytes(b'part 1')
                args[3].with_name('install2.swm').write_bytes(b'part 2')
        events = []
        with patch.object(progress, 'run_tool', side_effect=convert):
            recovery.split_windows_install('wimlib-imagex', source, self.root, events.append)
        self.assertEqual([(e['step'], e['done']) for e in events if 'state' not in e],
                         [(progress.CONVERT, 25), (progress.SPLIT, 50)])
        self.assertEqual([e['step'] for e in events if e.get('state') == 'complete'], [progress.CONVERT, progress.SPLIT])
        self.assertFalse(source.exists())
        self.assertEqual((self.root/'install2.swm').read_bytes(), b'part 2')

    @unittest.skipUnless(windows_usb.syslinux_tools() and shutil.which('mcopy') and shutil.which('sfdisk'),
                         'requires the Syslinux BIOS tools')
    def test_legacy_windows_usb_starts_winpe_and_preserves_existing_directories(self):
        iso = self.make_iso({'BootMgr': b'loader', 'Boot/BCD': b'bcd', 'Boot/boot.sdi': b'sdi',
                             'Sources/boot.wim': b'WinPE', 'hfboot00/oem.txt': b'OEM'})
        with burner.open_iso(str(iso)) as source:
            info, entries = recovery.inspect(source)
            self.assertFalse(info['usb_efi'])
            self.assertTrue(info['usb_bios'])
            disk = windows_usb.build(source, info, entries, self.root, dict(size=128*MIB, sector=512))
        with disk.open('r+b') as stream:
            self.assertEqual(stream.read(440), windows_usb.syslinux_tools()[2].read_bytes())
            stream.truncate(128*MIB)
        fat = f'{disk}@@{MIB}'
        self.assertEqual(self.run_tool('mtype', '-i', fat, '::/hfboot00/oem.txt'), b'OEM')
        config = self.run_tool('mtype', '-i', fat, '::/HFBOOT01/syslinux.cfg')
        self.assertIn(b'DEFAULT windows\nPROMPT 0', config)
        self.assertIn(b'/HFBOOT01/wimboot quiet', config)
        self.assertIn(b'/Sources/boot.wim@boot.wim', config)
        self.assertGreater(len(self.run_tool('mtype', '-i', fat, '::/HFBOOT01/wimboot')), 16384)


if __name__ == '__main__':
    unittest.main()
