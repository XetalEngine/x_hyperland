#!/usr/bin/env python3
"""Managed launcher files and native launches use the latest Proton settings."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import shortcut_links as links


class ShortcutLinkTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='fusion-proton-links-')
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.root = self.base/'hypr'
        self.config = self.base/'portable/config/config.json'
        self.desktop = self.base/'Desktop with spaces'
        self.app = {'id': 'fixture_one', 'name': 'First name', 'icon': '/a custom icon.png'}
        self.request = {'root': str(self.root), 'config': str(self.config), 'apps': [self.app]}
        self.canonical = self.root/'desktop/data/applications'/links.entry_id(self.app['id'])
        self.desktop_file = self.desktop/self.canonical.name

    def send(self, destination):
        links.sync({**self.request, 'send': {'id': self.app['id'], 'destination': destination, 'directory': str(self.desktop)}})

    def test_desktop_and_favorite_follow_name_icon_and_current_shortcut(self):
        self.send('desktop'); self.send('favorite')
        first = self.desktop_file.read_text()
        self.assertIn('--proton-launch', first)
        self.assertIn('fixture_one', first)
        self.assertIn('Icon=/a custom icon.png', first)
        self.assertTrue(os.access(self.desktop_file, os.X_OK))
        preferences = self.root/'launcher/favorites.json'
        saved = json.loads(preferences.read_text())
        self.assertEqual(saved['add'], [self.canonical.name])
        self.app.update(name='Renamed app', icon='/new icon.png')
        links.sync(self.request)
        self.assertEqual(self.desktop_file.read_bytes(), self.canonical.read_bytes())
        self.assertIn('Name=Renamed app', self.desktop_file.read_text())
        self.assertIn('Icon=/new icon.png', self.desktop_file.read_text())
        self.assertEqual(json.loads(preferences.read_text()), saved)
        self.send('favorite')
        self.assertEqual(json.loads(preferences.read_text())['add'], [self.canonical.name])

    def test_deleting_a_desktop_copy_or_unpinning_does_not_recreate_it_on_save(self):
        self.send('desktop'); self.send('favorite')
        self.desktop_file.unlink(); links.pin(self.root, self.app['id'], False)
        self.app['name'] = 'Changed'
        links.sync(self.request)
        self.assertFalse(self.desktop_file.exists())
        self.assertNotIn(self.canonical.name, json.loads((self.root/'launcher/favorites.json').read_text())['add'])

    def test_removal_cleans_only_owned_links_and_preserves_other_favorites(self):
        self.send('desktop'); self.send('favorite')
        preferences = self.root/'launcher/favorites.json'
        saved = json.loads(preferences.read_text()); saved['add'].append('other.desktop')
        saved['future'] = {'keep': True}; preferences.write_text(json.dumps(saved))
        links.sync({**self.request, 'apps': []})
        self.assertFalse(self.desktop_file.exists()); self.assertFalse(self.canonical.exists())
        self.assertEqual(json.loads(preferences.read_text())['add'], ['other.desktop'])
        self.assertEqual(json.loads(preferences.read_text())['future'], {'keep': True})

    def test_foreign_files_and_symlinks_are_never_overwritten(self):
        self.desktop.mkdir()
        other = self.base/'personal-file'; other.write_text('keep me')
        self.desktop_file.symlink_to(other)
        with self.assertRaisesRegex(ValueError, 'belongs to another'):
            self.send('desktop')
        self.assertEqual(other.read_text(), 'keep me')
        self.assertFalse(self.canonical.exists())

    def test_native_launcher_reloads_arguments_environment_and_working_directory(self):
        binary = Path(__file__).resolve().parents[2]/'.build/xetal-control-panel'
        if not binary.exists():
            self.skipTest('Build the Control Panel first for the native launch check.')
        portable = self.base/'portable'; runner = portable/'tools/Fixture'; runner.mkdir(parents=True)
        prefix = portable/'prefix'; prefix.mkdir()
        event = self.base/'launched.json'
        script = runner/'proton'
        script.write_text('#!'+sys.executable+'\nimport json,os,sys\nfrom pathlib import Path\n'
                          'Path(os.environ["TEST_EVENT"]).write_text(json.dumps({"args":sys.argv[1:],"cwd":os.getcwd(),"value":os.environ.get("TEST_VALUE")}))\n')
        script.chmod(0o755)
        (runner/'version').write_text('0 fixture\n')
        (runner/'.xetalproton-tool.json').write_text(json.dumps({'provider': 'ge', 'name': 'Fixture', 'version': 'fixture', 'entrypoint': 'proton'}))
        executable = self.base/'A game.exe'; executable.touch()
        shortcut = {'id': self.app['id'], 'name': 'Fixture', 'exe': str(executable), 'prefix': str(prefix),
                    'proton': str(runner), 'use_runtime': False, 'args': '--first',
                    'custom_env': 'TEST_VALUE=one\nTEST_EVENT='+str(event)}
        config = {'prefixes': [{'name': 'Fixture', 'path': str(prefix)}], 'last_prefix': str(prefix), 'shortcuts': [shortcut]}
        self.config.parent.mkdir(parents=True)
        environment = {**os.environ, 'XETALPROTON_HOME': str(portable), 'XETALPROTON_OFFLINE': '1', 'XETAL_HYPR_ROOT': str(self.root)}
        for value in ('one', 'two'):
            shortcut.update(args='--value "'+value+' with spaces"', workdir=str(prefix),
                            custom_env='TEST_VALUE='+value+'\nTEST_EVENT='+str(event))
            self.config.write_text(json.dumps(config)); event.unlink(missing_ok=True)
            result = subprocess.run([str(binary), '--proton-launch', self.app['id']], env=environment, capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            deadline = time.monotonic()+5
            while not event.exists() and time.monotonic()<deadline:
                time.sleep(.02)
            recorded = json.loads(event.read_text())
            self.assertEqual(recorded['args'][-2:], ['--value', value+' with spaces'])
            self.assertEqual(recorded['value'], value)
            self.assertEqual(recorded['cwd'], str(prefix))


if __name__ == '__main__':
    unittest.main()
