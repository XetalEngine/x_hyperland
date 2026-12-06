"""Pins retain app identity, custom artwork and safe relaunch behavior."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock, call

import bar
import bar_apps
import pins
import search_catalog
import shortcuts


class Entry:
    def __init__(self, name, wm_class):
        self.fields = {'icon': 'utilities-terminal'}
        self.base = Mock(get_startup_wm_class=lambda: wm_class)
        self.get_display_name = lambda: name


class AppTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)
        for target, value in [('bar_apps.STATE', self.root/'bar-apps.json'), ('pins.STATE', self.root/'bar-pins.json')]:
            p = patch(target, value); p.start(); self.addCleanup(p.stop)
        self.apps = {'kitty.desktop': Entry('Terminal', 'kitty'),
                     'xetal-files-computer.desktop': Entry('This PC', 'xetal-files'),
                     'xetal-files.desktop': Entry('Fusion Files', 'xetal-files')}

    def test_exact_identity_wins_over_shared_class_and_titles(self):
        names = bar_apps.identities(self.apps)
        self.assertEqual(names['xetal-files'], 'xetal-files.desktop')
        self.assertEqual(names['kitty'], 'kitty.desktop')
        self.assertNotIn('terminal', names)

    def test_pin_close_icon_and_unpin_keep_customization(self):
        pins.pin('kitty.desktop')
        bar_apps.update('icons', 'kitty.desktop', 'applications-games')
        with patch.object(bar_apps, 'applications', return_value=self.apps):
            self.assertTrue(bar_apps.snapshot()['kitty']['pinned'])
            self.assertEqual(bar_apps.snapshot()['kitty']['icon'], 'applications-games')
        self.assertEqual(pins.entries(self.apps)[0]['icon'], 'applications-games')
        pins.pin('kitty.desktop', False)
        pins.pin('xetal-files.desktop'); pins.pin('kitty.desktop')
        self.assertEqual(pins.pinned(), ['xetal-files.desktop', 'kitty.desktop'])
        self.assertEqual(pins.entries(self.apps)[1]['icon'], 'applications-games')

    def test_mapping_and_icons_merge_without_replacing_unknown_fields(self):
        bar_apps.STATE.write_text(json.dumps({'version': 1, 'icons': {}, 'classes': {}, 'future': 3}))
        bar_apps.update('classes', 'custom-terminal', 'kitty.desktop')
        bar_apps.update('icons', 'kitty.desktop', 'kitty')
        self.assertEqual(bar_apps.identities(self.apps)['custom-terminal'], 'kitty.desktop')
        self.assertEqual(bar_apps.settings()['future'], 3)
        self.assertEqual(bar_apps.STATE.stat().st_mode & 0o777, 0o600)

    def test_invalid_metadata_is_preserved(self):
        bar_apps.STATE.write_text('{bad')
        with self.assertRaises(ValueError): bar_apps.update('icons', 'kitty.desktop', 'kitty')
        self.assertEqual(bar_apps.STATE.read_text(), '{bad')

    def test_system_apps_share_canonical_icons_and_keep_user_artwork(self):
        expected = {'xetal-files.desktop': 'system-file-manager', 'xetal-kvm-settings.desktop': 'xetal-kvm-settings',
                    'xetal-control-panel.desktop': 'preferences-system', 'fusion-settings:home': 'xetal-fusion-settings'}
        apps = {ident: Entry(ident, ident.removesuffix('.desktop')) for ident in expected}
        # Built-in settings destinations store their defaults in Entry.changes;
        # use the real entry so those defaults cannot bypass the shared icon.
        apps['fusion-settings:home'] = search_catalog.entries(self.root, shortcuts.Entry)['fusion-settings:home']
        for ident in apps: pins.pin(ident)
        with patch.object(bar_apps, 'applications', return_value=apps):
            snapshot = bar_apps.snapshot()
            listed = {item['id']: item['icon'] for item in pins.entries(apps)}
            for ident, icon in expected.items():
                self.assertEqual(listed[ident], icon)
                self.assertEqual(next(item['icon'] for item in snapshot.values() if item['id']==ident), icon)
            apps['xetal-files.desktop'].changes = {'icon': 'folder-red'}
            apps['xetal-files.desktop'].fields['icon'] = 'folder-red'
            self.assertEqual(bar_apps.icon_for('xetal-files.desktop', apps['xetal-files.desktop']), 'folder-red')
            bar_apps.update('icons', 'xetal-files.desktop', '/tmp/my-waybar-icon.png')
            self.assertEqual(pins.entries(apps)[0]['icon'], '/tmp/my-waybar-icon.png')

    def test_each_pin_click_launches_even_with_matching_windows(self):
        clients = [{'address': '0x10', 'class': 'kitty', 'mapped': True, 'monitor': 1, 'focusHistoryID': 0},
                   {'address': '0x20', 'class': 'kitty', 'mapped': True, 'monitor': 0, 'focusHistoryID': 2}]
        entry = self.apps['kitty.desktop']; entry.launch = Mock()
        with patch.dict(os.environ, {'HYPRLAND_INSTANCE_SIGNATURE': 'test'}), \
                patch.object(bar_apps, 'applications', return_value=self.apps), \
                patch.object(shortcuts, 'leave_dashboard'), \
                patch('subprocess.check_output', side_effect=lambda args, **kwargs:
                      json.dumps(clients) if args[-1] == 'clients' else '[{"id":0,"focused":true}]'), \
                patch('subprocess.Popen') as focus:
            for action in ('launch', 'launch', 'terminal'):
                with patch('sys.argv', ['bar.py', action, 'kitty.desktop']):
                    self.assertEqual(bar.main(), 0)
        self.assertEqual(entry.launch.call_args_list, [call(terminal=None), call(terminal=None), call(terminal=True)])
        focus.assert_not_called()


if __name__ == '__main__': unittest.main()
