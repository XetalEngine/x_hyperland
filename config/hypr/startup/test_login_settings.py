import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import launch
import login_settings


class LoginScreenTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        environment = patch.dict(os.environ, XETAL_HYPR_ROOT=str(self.root),
                                 HYPRLAND_INSTANCE_SIGNATURE='fixture', XDG_RUNTIME_DIR=str(self.root))
        environment.start()
        self.addCleanup(environment.stop)

    def test_default_and_save_preserve_unknown_settings(self):
        self.assertTrue(login_settings.enabled())
        login_settings.save(False)
        path = login_settings.settings_path()
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        path.write_text(json.dumps({'show_on_login': False, 'other': 'keep'}))
        login_settings.save(True)
        self.assertEqual(login_settings.load(), {'show_on_login': True, 'other': 'keep'})

    def test_bad_values_do_not_overwrite_the_file(self):
        login_settings.save(False)
        for value in ('false', 0, None):
            with self.assertRaises(ValueError): login_settings.save(value)
        self.assertFalse(login_settings.enabled())

    def test_upgrade_from_dashboard_opt_out_and_later_updates(self):
        legacy = self.root/'control_panel/state/startup-screen.json'
        legacy.parent.mkdir(parents=True)
        legacy.write_text('{"show_on_login":false}\n')
        self.assertTrue(login_settings.enabled())
        with patch.object(sys, 'argv', ['launch.py', '--login']), patch.object(
                launch, 'wait_for_login', return_value=False) as wait:
            launch.main()
        wait.assert_called_once()
        login_settings.save(False)
        self.assertFalse(login_settings.enabled())
        self.assertEqual(legacy.read_text(), '{"show_on_login":false}\n')
        legacy.unlink()
        self.assertFalse(login_settings.enabled())
        login_settings.save(True)
        self.assertTrue(login_settings.enabled())

    def test_disabled_login_never_touches_compositor_or_launches_panes(self):
        login_settings.save(False)
        with patch.object(sys, 'argv', ['launch.py', '--login']), patch.object(launch, 'ctl') as ctl, \
             patch.object(launch, 'wait_for_login') as wait:
            launch.main()
            wait.assert_not_called()
            ctl.assert_not_called()

    def test_disabling_during_the_login_delay_also_skips_startup(self):
        def wait(*_):
            login_settings.save(False)
            return True
        with patch.object(sys, 'argv', ['launch.py', '--login']), patch.object(launch, 'ctl') as ctl, \
             patch.object(launch, 'wait_for_login', side_effect=wait):
            launch.main()
            ctl.assert_not_called()

    def test_manual_hotkey_closes_only_the_focused_welcome_even_if_login_disabled(self):
        login_settings.save(False)
        (self.root/'hypr/fixture').mkdir(parents=True)
        welcome = {'class': launch.APP_ID, 'address': '0xa', 'mapped': True}
        with patch.object(sys, 'argv', ['launch.py', '--toggle']), patch.object(
                launch, 'ctl', side_effect=[[welcome], {'address':'0xa'}, 'ok']) as ctl:
            launch.main()
            self.assertEqual(ctl.call_args.args, ('dispatch','closewindow','address:0xa'))

    def test_manual_open_focuses_existing_welcome_without_launching_another(self):
        login_settings.save(False)
        (self.root/'hypr/fixture').mkdir(parents=True)
        clients = [{'class':'browser','address':'0xb','mapped':True},
                   {'class':launch.APP_ID,'address':'0xa','mapped':True}]
        with patch.object(sys, 'argv', ['launch.py']), patch.object(launch, 'ctl', side_effect=[clients,'ok']) as ctl:
            launch.main()
            self.assertEqual(ctl.call_args.args, ('dispatch','focuswindow','address:0xa'))

    def test_first_workspace_is_the_primary_outputs_first_cube_face(self):
        monitors = [{'name':'left','x':0,'focused':True}, {'name':'right','x':1600}]
        workspaces = [{'id':1,'monitor':'left'}, {'id':5,'monitor':'right'}, {'id':9,'monitor':'right'},
                      {'name':'special:stash','monitor':'right'}]
        with patch('monitor_preferences.primary_name', return_value='right'), patch.object(
                launch, 'display_number', side_effect=lambda n:{5:'2',9:'1'}[n]):
            self.assertEqual(launch.first_workspace(monitors, workspaces), (monitors[1],9))

    def test_named_workspaces_do_not_claim_the_first_number(self):
        monitors = [{'name':'main','x':0}]
        workspaces = [{'name':'special:stash','monitor':'main'}, {'name':'work','monitor':'main'}]
        self.assertEqual(launch.first_workspace(monitors, workspaces), (monitors[0],1))


if __name__ == '__main__': unittest.main()
