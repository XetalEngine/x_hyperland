import importlib.util
import json
from pathlib import Path
import unittest
from unittest import mock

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

    def test_app_icon_uses_the_cache_and_directory_associations_remain_external(self):
        self.assertEqual(launcher.cache_request(['--from-desktop'], '/'),
                         launcher.cache_request([], '/'))
        self.assertIsNone(launcher.cache_request(['--from-desktop', '--', 'a folder'], '/'))
        self.assertIsNone(launcher.cache_request(['a folder', '--from-desktop'], '/'))
        self.assertIsNone(launcher.cache_request(['--from-desktop'], '/', has_placement_rule=True))

    def test_resident_browser_receives_the_clicks_activation_token(self):
        environment = dict(HYPRLAND_INSTANCE_SIGNATURE='session', XDG_RUNTIME_DIR='/fixture',
                           XDG_ACTIVATION_TOKEN='test-click')
        with mock.patch.dict(launcher.os.environ, environment, clear=True), \
             mock.patch.object(launcher.sys, 'argv', ['files.sh', '--from-desktop']), \
             mock.patch.object(launcher.ram_cache, 'socket_name', return_value='cache'), \
             mock.patch.object(launcher.ipc, 'send', return_value=True) as send:
            self.assertEqual(launcher.main(), 0)
        self.assertEqual(json.loads(send.call_args.args[1])['activationToken'], 'test-click')


if __name__ == '__main__': unittest.main()
