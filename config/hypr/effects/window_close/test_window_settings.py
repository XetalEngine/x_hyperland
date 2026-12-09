from contextlib import ExitStack
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QColor
import window_settings as ui


class SearchDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.app=QApplication.instance() or QApplication([])

    def test_workspace_chooser_displays_local_face_and_saves_real_id_only_on_confirmation(self):
        monitors = [dict(name='left', x=-1920, y=0, width=1920, height=1080, focused=True, activeWorkspace={'id': 1}),
                    dict(name='center', x=0, y=0, width=2560, height=1440, scale=1.5, activeWorkspace={'id': 203})]
        replies = {'cursorpos': {'x': 512, 'y': 50}, 'monitors': monitors}
        data = {'version': 1, 'default_layout': 'kde', 'workspaces': {}}
        with patch.object(ui.controller, 'hypr', side_effect=lambda _, key: json.dumps(replies[key])), \
             patch.object(ui.workspace_controller, 'display_number', return_value='3'), \
             patch.object(ui.workspace_model, 'load', return_value=(data, 'token')), \
             patch.object(ui.workspace_controller, 'save') as save:
            dialog = ui.WorkspaceModeDialog()
            self.assertIn('Workspace 3 · center', [label.text() for label in dialog.findChildren(ui.QLabel)])
            self.assertEqual(dialog.choices.currentData(), 'kde')
            dialog.choices.setCurrentIndex(dialog.choices.findData('tile'))
            dialog.reject()
            save.assert_not_called()
            dialog = ui.WorkspaceModeDialog()
            dialog.choices.setCurrentIndex(dialog.choices.findData('floating'))
            dialog.apply()
            save.assert_called_once_with('203', layout='floating', token='token')

    def test_snap_search_opens_the_existing_settings_without_writing(self):
        from effects.window_close import snap_settings
        with patch.object(snap_settings, 'load', return_value=(True, 'token')), patch.object(snap_settings, 'save') as save:
            dialog = ui.snap_dialog()
            self.assertTrue(dialog.findChild(ui.SnapSettings).enabled.isChecked())
            dialog.reject()
            save.assert_not_called()


class EditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.stack=ExitStack();self.addCleanup(self.stack.close)
        root=Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.files={'app':(root/'apps.json','apps'),'window':(root/'windows.json','windows')}
        self.app_rule=dict(ui.rules.DEFAULTS,mode='always',size=42)
        self.window_rule=dict(ui.rules.DEFAULTS,mode='off',size=54,x=80,y=36)
        for scope,key,value in [('app','fixture',self.app_rule),('window','12',self.window_rule)]:
            path,section=self.files[scope];path.write_text(ui.rules.encode({'version':1,section:{key:value}},section))
        info={'app':'fixture','id':'12','rule':self.window_rule,'window_override':True,'app_override':True,'size':[900,600]}
        self.stack.enter_context(patch.object(ui.controller,'window_info',return_value=info))
        self.stack.enter_context(patch.object(ui.controller,'rule_file',side_effect=lambda scope:self.files[scope]))
        self.stack.enter_context(patch.object(ui.model,'load',return_value=(dict(ui.model.DEFAULTS,size=36,inset=10),'global')))
        self.save=self.stack.enter_context(patch.object(ui.controller,'save_rule'))
        self.end=self.stack.enter_context(patch.object(ui.controller,'end_preview'))
        self.dialog=ui.RuleDialog('12');self.addCleanup(self.dialog.reject)

    def test_app_scope_starts_with_this_windows_effective_settings(self):
        self.assertTrue(self.dialog.valid,self.dialog.status.text())
        self.assertEqual(self.dialog.scope.currentData(),'app')
        self.assertEqual(self.dialog.values(),self.window_rule)
        self.dialog.x.slider.setValue(126);self.dialog.size.slider.setValue(46)
        self.assertEqual(self.dialog.values()['x'],126);self.assertEqual(self.dialog.values()['size'],46)
        self.dialog.scope.setCurrentIndex(self.dialog.scope.findData('window'))
        self.assertEqual(self.dialog.values()['x'],126)
        self.dialog.scope.setCurrentIndex(self.dialog.scope.findData('app'))
        expected=self.dialog.values();self.dialog.apply()
        self.save.assert_called_once_with('12','app',expected,self.dialog.tokens['app'],window_token=self.dialog.tokens['window'])

    def test_reset_is_window_only_and_draft_until_applied(self):
        self.dialog.reset.click()
        self.assertEqual(self.dialog.scope.currentData(),'window')
        expected=dict(ui.rules.DEFAULTS,size=36,x=10,y=10)
        self.assertEqual(self.dialog.values(),expected);self.save.assert_not_called()
        self.dialog.apply()
        self.save.assert_called_once_with('12','window',expected,self.dialog.tokens['window'],window_token=None)

    def test_close_discards_draft_and_releases_preview_once(self):
        self.dialog.y.slider.setValue(121);self.dialog.reject();self.dialog.end_preview()
        self.save.assert_not_called();self.end.assert_called_once_with('12',self.dialog.preview_token)
        self.assertFalse(self.dialog.heartbeat.isActive())

    def test_inheritance_and_reload_show_current_values(self):
        self.dialog.scope.setCurrentIndex(self.dialog.scope.findData('window'));self.dialog.use_inherited()
        self.assertEqual(self.dialog.values(),self.app_rule);self.assertTrue(self.dialog.remove_override)
        self.dialog.load();self.assertEqual(self.dialog.values(),self.window_rule);self.assertFalse(self.dialog.remove_override)

    def test_manual_color_preview_cancel_and_reset(self):
        self.assertFalse(self.dialog.color_button.isEnabled())
        self.dialog.background.setCurrentIndex(self.dialog.background.findData('manual'))
        self.assertTrue(self.dialog.color_button.isEnabled())
        self.dialog.set_color(QColor('#375a80'))
        self.dialog.choose_color();picker=self.dialog.color_dialog
        picker.setCurrentColor(QColor('#c85b42'))
        self.assertEqual(self.dialog.values()['background_color'],'#c85b42')
        picker.reject();self.assertEqual(self.dialog.values()['background_color'],'#375a80')
        self.save.assert_not_called()
        self.dialog.reset.click();self.assertEqual(self.dialog.values()['background'],'auto')
        self.assertEqual(self.dialog.values()['background_color'],ui.rules.DEFAULTS['background_color'])

    def test_workspace_on_edits_shared_settings_and_restores_individual_scope(self):
        self.dialog.info.update(workspace=3,workspace_controls='on',rule=dict(self.window_rule,mode='always'))
        document={'version':1,'workspaces':{'3':dict(ui.workspace_model.DEFAULT)}}
        with patch.object(ui.workspace_model,'load',return_value=(document,'workspace-token')), \
             patch.object(ui.workspace_controller,'save') as save:
            self.dialog.load()
            self.assertTrue(self.dialog.valid,self.dialog.status.text())
            self.assertEqual(self.dialog.scope.currentData(),'workspace')
            self.assertEqual(self.dialog.scope.count(),1)
            self.assertFalse(self.dialog.mode.isEnabled())
            self.dialog.size.slider.setValue(10);self.dialog.x.slider.setValue(125)
            value=self.dialog.values();self.dialog.apply()
            save.assert_called_once_with(3,rule=value,token='workspace-token',window_id='12')
            self.save.assert_not_called()
            self.dialog.reset.click()
            self.assertEqual(self.dialog.values()['mode'],'always')
            self.assertEqual(self.dialog.scope.currentData(),'workspace')
        self.dialog.info.update(workspace_controls='individual',rule=self.window_rule)
        self.dialog.load()
        self.assertEqual(self.dialog.scope.currentData(),'app')
        self.assertEqual(self.dialog.values(),self.window_rule)
        self.assertTrue(self.dialog.mode.isEnabled())

    def test_workspace_off_invalidates_an_open_editor(self):
        self.dialog.info.update(workspace=3,workspace_controls='off')
        self.dialog.load()
        self.assertFalse(self.dialog.valid)
        self.assertFalse(self.dialog.buttons.button(ui.QDialogButtonBox.StandardButton.Apply).isEnabled())
        self.assertIn('forced Off',self.dialog.status.text())

    def test_kde_editor_has_auto_and_saves_only_kde_profile(self):
        self.dialog.info.update(control_profile='kde',workspace_controls='individual',rule=dict(self.window_rule,mode='auto'))
        with patch.object(ui.controller,'rule_file',side_effect=lambda scope,profile:self.files[scope]) as files:
            self.dialog.load()
            self.assertTrue(self.dialog.valid,self.dialog.status.text())
            self.assertEqual(self.dialog.values()['mode'],'auto')
            self.assertIn('KDE mode',self.dialog.app_label.text())
            self.assertIn('no tile button',self.dialog.hint.text())
            files.assert_any_call('app','kde');files.assert_any_call('window','kde')
            self.dialog.reset.click()
            self.assertEqual(self.dialog.values()['mode'],'off')
            expected=self.dialog.values();self.dialog.apply()
            self.save.assert_called_once_with('12','window',expected,self.dialog.tokens['window'],window_token=None,profile='kde')
        self.dialog.info.update(control_profile='standard',rule=self.window_rule)
        self.dialog.load()
        self.assertTrue(self.dialog.valid,self.dialog.status.text())
        self.assertEqual(self.dialog.mode.findData('auto'),-1)

    def test_kde_titlebar_preview_opt_out_reset_and_mode_switch(self):
        self.dialog.info.update(control_profile='kde',workspace_controls='individual',kde_titlebar_supported=True,
                                rule=dict(self.window_rule,mode='auto'))
        with patch.object(ui.controller,'rule_file',side_effect=lambda scope,profile:self.files[scope]):
            self.dialog.load()
            self.assertTrue(self.dialog.titlebar.isChecked())
            self.assertTrue(self.dialog.titlebar.isEnabled())
            self.assertTrue(self.dialog.mode.isEnabled())
            self.assertTrue(self.dialog.anchor.isEnabled())
            for control in (self.dialog.mode,self.dialog.anchor,self.dialog.x,self.dialog.y,
                            self.dialog.proximity,self.dialog.drag_controls):
                self.assertTrue(self.dialog.controls_form.isRowVisible(control))
            self.assertTrue(self.dialog.size.isEnabled())
            self.dialog.scope.setCurrentIndex(self.dialog.scope.findData('window'))
            self.dialog.titlebar.setChecked(False)
            self.assertTrue(self.dialog.mode.isEnabled())
            self.assertTrue(self.dialog.anchor.isEnabled())
            self.assertFalse(self.dialog.values()['titlebar'])
            self.dialog.apply()
            saved=self.save.call_args
            self.assertEqual(saved.args[:2],('12','window'))
            self.assertFalse(saved.args[2]['titlebar'])
            self.assertEqual(saved.kwargs['profile'],'kde')
            self.dialog.reset.click();self.assertTrue(self.dialog.values()['titlebar'])
            self.assertEqual(self.dialog.values()['mode'],'off')
        self.dialog.info.update(control_profile='standard',rule=self.window_rule)
        self.dialog.load()
        self.assertTrue(self.dialog.controls_form.isRowVisible(self.dialog.titlebar))
        self.assertFalse(self.dialog.titlebar.isEnabled())
        self.assertNotIn('titlebar',self.dialog.values())
        self.dialog.info['titlebar_all_modes']=True
        self.dialog.load()
        self.assertTrue(self.dialog.titlebar.isEnabled())
        self.assertFalse(self.dialog.titlebar.isChecked())
        self.dialog.titlebar.setChecked(True)
        self.assertTrue(self.dialog.values()['titlebar'])
        self.assertTrue(self.dialog.mode.isEnabled())

    def test_fresh_kde_app_can_edit_and_save_overlays_with_titlebar_checked(self):
        for path,section in self.files.values():
            path.write_text(ui.rules.encode({'version':1,section:{}},section))
        defaults=ui.rules.effective(dict(ui.model.DEFAULTS,size=36,inset=10),profile='kde')
        self.dialog.info.update(app='hypr-control',control_profile='kde',workspace_controls='individual',
                                kde_titlebar_supported=True,rule=defaults,window_override=False,app_override=False)
        with patch.object(ui.controller,'rule_file',side_effect=lambda scope,profile:self.files[scope]):
            self.dialog.load()
            self.assertTrue(self.dialog.valid,self.dialog.status.text())
            self.assertTrue(self.dialog.titlebar.isChecked())
            self.assertEqual(self.dialog.values(),defaults)
            self.assertTrue(self.dialog.mode.isEnabled())
            self.assertTrue(self.dialog.controls_form.isRowVisible(self.dialog.mode))
            self.dialog.mode.setCurrentIndex(self.dialog.mode.findData('nearby'))
            self.assertTrue(self.dialog.proximity.isEnabled())
            self.dialog.proximity.slider.setValue(120)
            self.dialog.x.slider.setValue(48)
            self.dialog.anchor.setCurrentIndex(self.dialog.anchor.findData('bottom-left'))
            draft=self.dialog.values()
            self.dialog.titlebar.setChecked(False)
            self.assertEqual(self.dialog.values(),dict(draft,titlebar=False))
            self.dialog.titlebar.setChecked(True)
            self.assertEqual(self.dialog.values(),draft)
            self.dialog.mode.setCurrentIndex(self.dialog.mode.findData('off'))
            self.assertFalse(self.dialog.proximity.isEnabled())
            expected=dict(draft,mode='off')
            self.dialog.apply()
            self.save.assert_called_once_with('12','app',expected,self.dialog.tokens['app'],
                                              window_token=self.dialog.tokens['window'],profile='kde')

    def test_old_loaded_adapter_does_not_receive_new_fields(self):
        self.dialog.info.update(control_profile='kde',workspace_controls='individual',rule=dict(self.window_rule,mode='auto'))
        with patch.object(ui.controller,'rule_file',side_effect=lambda scope,profile:self.files[scope]):
            self.dialog.load()
            self.assertFalse(self.dialog.titlebar.isEnabled())
            self.assertNotIn('titlebar',self.dialog.values())
            self.assertIn('Log out',self.dialog.hint.text())

    def test_workspace_menu_settings_can_edit_an_empty_or_disabled_workspace(self):
        for mode in ('individual','off','on'):
            value=dict(self.window_rule,mode='always',size=18)
            document={'version':1,'workspaces':{'203':dict(layout='tile',controls=mode,rule=value)}}
            with self.subTest(mode=mode), \
                 patch.object(ui.workspace_model,'load',return_value=(document,'workspace-token')), \
                 patch.object(ui.workspace_controller,'display_number',return_value='3'), \
                 patch.object(ui.workspace_controller,'preview_window',return_value=None) as preview, \
                 patch.object(ui.workspace_controller,'save') as save:
                dialog=ui.RuleDialog(workspace=203)
                try:
                    dialog.show()
                    self.assertTrue(dialog.valid,dialog.status.text())
                    self.assertEqual(dialog.scope.currentData(),'workspace')
                    self.assertIn('Workspace 3',dialog.app_label.text())
                    self.assertEqual(dialog.values(),value)
                    dialog.send_preview()
                    if mode=='on':preview.assert_called_once_with('203')
                    else:preview.assert_not_called()
                    self.assertEqual(dialog.window_id,'')
                    dialog.size.slider.setValue(20);changed=dialog.values();dialog.apply()
                    save.assert_called_once_with(203,rule=changed,token='workspace-token',window_id=None)
                    self.save.assert_not_called()
                finally:dialog.reject()

    def test_new_workspace_uses_current_global_settings_without_a_window(self):
        with patch.object(ui.workspace_model,'load',return_value=({'version':1,'workspaces':{}},'empty')), \
             patch.object(ui.workspace_controller,'save') as save:
            dialog=ui.RuleDialog(workspace=204)
            try:
                self.assertEqual(dialog.values(),dict(ui.rules.DEFAULTS,mode='always',size=36,x=10,y=10))
                dialog.size.slider.setValue(18)
                dialog.reset.click()
                self.assertEqual(dialog.size.value(),36)
                save.assert_not_called()
            finally:dialog.reject()

    def test_screen_picker_is_async_and_editor_owns_its_lifetime(self):
        self.dialog.background.setCurrentIndex(self.dialog.background.findData('manual'))
        with patch.object(self.dialog.picker,'start') as start:
            self.dialog.pick_color();start.assert_called_once()
            self.assertFalse(self.dialog.pick_button.isEnabled())
            self.dialog.picker.picked.emit(QColor('#123456'))
            self.dialog.picker.finished.emit('Color previewed.')
        self.assertEqual(self.dialog.values()['background_color'],'#123456')
        self.assertTrue(self.dialog.pick_button.isEnabled());self.save.assert_not_called()
        with patch.object(self.dialog.picker,'cancel') as cancel:
            self.dialog.reject();cancel.assert_called_once()


if __name__=='__main__':unittest.main()
