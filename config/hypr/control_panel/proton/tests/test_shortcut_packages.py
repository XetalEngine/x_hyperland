import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import shortcut_packages as packages


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.missing = set()
        self.repos = ['core', 'extra', 'multilib']
        self.repo_packages = set()
        self.helper = None
        self.run = self.enterContext(patch.object(packages.subprocess, 'run', side_effect=self.query))
        self.enterContext(patch.object(packages.subprocess, 'check_output',
                                     side_effect=lambda *_args, **_kwargs: '\n'.join(self.repos)))
        self.call = self.enterContext(patch.object(packages.subprocess, 'call', return_value=0))
        self.enterContext(patch.object(packages.shutil, 'which',
                                     side_effect=lambda name: self.helper if self.helper == name else None))

    def query(self, command, **kwargs):
        program, operation, separator, *names = command
        self.assertEqual((program, separator), ('pacman', '--'))
        if operation == '-T':
            missing = self.missing.intersection(names)
            return packages.subprocess.CompletedProcess(command, 127 if missing else 0, '\n'.join(missing), '')
        self.assertEqual(operation, '-Si')
        return packages.subprocess.CompletedProcess(command, int(bool(set(names) - self.repo_packages)))

    def test_installed_tools_are_independent_and_need_no_transaction(self):
        self.missing.update(('mangohud', 'lib32-mangohud'))
        state = packages.status()
        self.assertEqual(state['gamescope'], 'installed')
        self.assertEqual(state['mangohud'], 'missing')
        self.assertEqual(packages.install('gamescope'), 0)
        self.call.assert_not_called()
        packages.install('mangohud')
        self.call.assert_called_once_with(['sudo', 'pacman', '-S', '--needed', '--', 'mangohud', 'lib32-mangohud'])

    def test_existing_native_install_only_offers_missing_32_bit_library(self):
        self.missing = {'lib32-mangohud'}
        self.assertEqual(packages.status()['mangohud'], 'needs32')
        packages.install('mangohud')
        self.call.assert_called_once_with(['sudo', 'pacman', '-S', '--needed', '--', 'lib32-mangohud'])
        self.repos.remove('multilib')
        self.assertEqual(packages.status()['mangohud'], 'installed')

    def test_repo_build_precedes_aur_and_helpers_run_as_the_user(self):
        self.missing = {'vkbasalt', 'lib32-vkbasalt'}
        self.repo_packages.update(self.missing)
        packages.install('vkbasalt')
        self.assertEqual(self.call.call_args.args[0][:2], ['sudo', 'pacman'])
        self.repo_packages.clear()
        for self.helper in ('yay', 'paru'):
            packages.install('vkbasalt')
            self.assertEqual(self.call.call_args.args[0], [self.helper, '-S', '--needed', '--', 'vkbasalt', 'lib32-vkbasalt'])
        self.helper = None
        def bootstrap(command, **kwargs):
            if command[0] == sys.executable:
                self.assertEqual(command[2:], ['--packages-only', 'yay'])
                self.assertTrue(kwargs['check'])
                return packages.subprocess.CompletedProcess(command, 0)
            return self.query(command, **kwargs)
        self.run.side_effect = bootstrap
        packages.install('vkbasalt')
        self.assertEqual(self.call.call_args.args[0], ['yay', '-S', '--needed', '--', 'vkbasalt', 'lib32-vkbasalt'])

    def test_failed_query_and_cancel_never_report_installed(self):
        self.run.side_effect = None
        self.run.return_value = packages.subprocess.CompletedProcess([], 1, '', 'database unavailable')
        with self.assertRaisesRegex(RuntimeError, 'database unavailable'):
            packages.status()
        self.run.side_effect = self.query
        self.missing = {'gamescope'}
        self.call.return_value = 1
        self.assertEqual(packages.install('gamescope'), 1)
        self.assertEqual(packages.status()['gamescope'], 'missing')


if __name__ == '__main__':
    unittest.main()
