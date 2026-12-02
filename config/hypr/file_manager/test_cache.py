import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('files_launcher', Path(__file__).with_name('launch.py'))
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)


class RequestTests(unittest.TestCase):
    def test_normal_windows_preserve_locations_and_working_directory(self):
        request = launcher.cache_request(['--new-window', 'a folder', 'smb://host/share'], Path('/fixture'))
        self.assertEqual(request, dict(paths=['a folder','smb://host/share'], cwd='/fixture', computer=False, preload=False))
        self.assertTrue(launcher.cache_request(['--this-pc'], '/')['computer'])
        self.assertTrue(launcher.cache_request(['--preload'], '/')['preload'])
        self.assertEqual(launcher.cache_request(['--','--named-folder'], '/')['paths'], ['--named-folder'])

    def test_external_properties_and_file_choosers_keep_their_own_roles(self):
        for flag in ('--external','--from-desktop','--select','--service','--properties','--picker','--help','--unknown'):
            self.assertIsNone(launcher.cache_request([flag, '/fixture'], '/'))


if __name__ == '__main__': unittest.main()
