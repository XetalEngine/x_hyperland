import os
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

import memory
import ram_cache


class CacheTests(unittest.TestCase):
    def test_clipboard_opt_in_survives_reopen_and_reset(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ram_cache.APPS:
                self.assertEqual(ram_cache.enabled(name, root), name != 'clipboard')
                ram_cache.set_enabled(name, True, root)
                self.assertTrue(ram_cache.enabled(name, root))
                ram_cache.set_enabled(name, False, root)
                self.assertFalse(ram_cache.enabled(name, root))
            ram_cache.set_enabled('clipboard', True, root)
            self.assertTrue((root/'control_center/state/ram-cache/clipboard.on').exists())
            ram_cache.set_enabled('clipboard', False, root)
            self.assertFalse((root/'control_center/state/ram-cache/clipboard.on').exists())

    def test_pss_counts_shared_memory_proportionally(self):
        self.assertEqual(memory.proportional_bytes('Rss: 4000 kB\nPss: 1234 kB\nPss_Anon: 900 kB\n'), 1234*1024)
        for text in ('Rss: 42 kB', 'Pss: nope kB'):
            with self.assertRaises(ValueError): memory.proportional_bytes(text)

    def test_uncached_files_and_required_service_are_counted_in_this_login_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); proc = root/'proc'; proc.mkdir()
            for pid, signature, amount in [(101, 'test', 100), (102, 'test', 250), (103, 'other', 999)]:
                item = proc/str(pid); item.mkdir()
                (item/'cmdline').write_bytes(str(root/'file_manager/.build/xetal-files').encode()+b'\0')
                (item/'environ').write_bytes(('HYPRLAND_INSTANCE_SIGNATURE='+signature).encode()+b'\0')
                (item/'status').write_text('PPid:\t1\n')
                (item/'smaps_rollup').write_text(f'Pss: {amount} kB\n')
            with patch.object(socket.socket, 'connect', side_effect=FileNotFoundError):
                result = memory.snapshot(root, proc=proc, environment={'HYPRLAND_INSTANCE_SIGNATURE':'test', 'XDG_RUNTIME_DIR':directory})
            self.assertEqual(result['files'], {'bytes':350*1024, 'processes':2})
            self.assertEqual(result['wallpaper']['bytes'], 0)

    def test_missing_session_never_reads_processes(self):
        result = memory.snapshot(proc=Path('/does-not-exist'), environment={})
        self.assertTrue(all(value['bytes'] == 0 for value in result.values()))


if __name__ == '__main__': unittest.main()
