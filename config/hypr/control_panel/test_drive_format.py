import tempfile
import unittest
from contextlib import ExitStack
from unittest.mock import patch

import drive_format as formatter


class DriveFormatTests(unittest.TestCase):
    def setUp(self):
        self.runtime = tempfile.TemporaryDirectory()
        self.addCleanup(self.runtime.cleanup)
        runtime = patch.object(formatter.GLib, 'get_user_runtime_dir', return_value=self.runtime.name)
        runtime.start()
        self.addCleanup(runtime.stop)
        self.identity = ['/disk', [['253:7', 'generation']]]
        self.current = dict(identity=self.identity, object='/disk', blocked='', mounts=[])
        self.request = dict(device='/dev/mapper/test-data', identity=self.identity,
                            filesystem='ext4', overwrite=False, mounts=[])

    def test_busy_target_exits_before_unmount_or_format(self):
        with ExitStack() as held, patch.object(formatter, 'available', return_value=(True, '')), \
                patch.object(formatter, 'snapshot', return_value=self.current), patch.object(formatter, 'call') as send:
            formatter.lock_targets(held, ['/parent', [['8:0'], ['253:7']]])
            with self.assertRaisesRegex(ValueError, 'in progress'):
                formatter.format_volume(None, self.request)
            send.assert_not_called()
        # Closing the worker releases all kernel locks.
        with ExitStack() as next_job:
            formatter.lock_targets(next_job, self.identity)

    def test_checks_identity_again_after_unmount(self):
        current = dict(self.current, mounts=['/media/test'])
        changed = dict(self.current, identity=['/disk', [['253:7', 'replacement']]])
        with patch.object(formatter, 'available', return_value=(True, '')), \
                patch.object(formatter, 'snapshot', side_effect=[current, current, changed]), \
                patch.object(formatter, 'call') as send:
            with self.assertRaisesRegex(ValueError, 'changed'):
                formatter.format_volume(None, dict(self.request, mounts=current['mounts']))
            self.assertEqual([call.args[3] for call in send.call_args_list], ['Unmount'])

    def test_mount_change_requires_review_before_writing(self):
        with patch.object(formatter, 'available', return_value=(True, '')), \
                patch.object(formatter, 'snapshot', return_value=dict(self.current, mounts=['/media/other'])), \
                patch.object(formatter, 'call') as send:
            with self.assertRaisesRegex(ValueError, 'mount changed'):
                formatter.format_volume(None, self.request)
            send.assert_not_called()

    def test_target_scope(self):
        lv = dict(path='/dev/mapper/test-data', type='lvm', size=4096, ro=False,
                  mountpoints=[], holders=[], **{'maj:min': '253:7'})
        self.assertFalse(formatter.assess(lv, [lv], {'253:8'}))
        for changes in [dict(ro=True), dict(size=0), dict(type='rom'), dict(holders=['dm-3']),
                        dict(mountpoints=['[SWAP]']), dict(mountpoints=['/']),
                        dict(mountpoints=['/media/test', '/other'])]:
            with self.subTest(changes=changes):
                changed = dict(lv, **changes)
                self.assertTrue(formatter.assess(changed, [changed], set()))
        self.assertTrue(formatter.assess(lv, [lv], {'253:7'}))
        partition = dict(lv, type='part', mountpoints=['/media/child'])
        self.assertTrue(formatter.assess(lv, [lv, partition], set()))


if __name__ == '__main__':
    unittest.main()
