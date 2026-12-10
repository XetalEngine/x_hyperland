"""A resident Theme window must keep explicit choices and recover without reopening."""
from contextlib import ExitStack
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from copy import deepcopy

from PyQt6.QtCore import QEvent, QPoint, Qt, QTimer
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication
import app
import page as theme_page
import runtime

QT=QApplication.instance() or QApplication([])


class ThemeApplyTests(unittest.TestCase):
    def setUp(self):
        self.context=ExitStack();self.addCleanup(self.context.close)
        folder=self.context.enter_context(tempfile.TemporaryDirectory())
        self.state=Path(folder)/'state.json'
        self.write_state(design='ghostbusters',mode='dark',layout='ribbon',avatar='auto')
        self.context.enter_context(patch.object(runtime,'STATE',self.state))
        self.context.enter_context(patch.object(theme_page.backend,'theme_token',side_effect=self.state.read_bytes))
        self.jobs=[]
        self.page=app.ThemePage(lambda fn,done,failed:self.jobs.append((fn,done,failed)))
        self.addCleanup(self.dispose)

    def dispose(self):
        self.page.deleteLater();QT.sendPostedEvents(None,QEvent.Type.DeferredDelete)

    def write_state(self,**changes):
        value=json.loads(self.state.read_text()) if self.state.exists() else {}
        self.state.write_text(json.dumps({**value,**changes}))

    def confirm(self, design, mode=None, skip=()):
        def choose(dialog):
            if mode:
                dialog.mode.setCurrentIndex(dialog.mode.findData(mode))
            for component in skip:
                dialog.checks[component].setChecked(False)
            return 1
        with patch.object(theme_page.ComponentDialog, 'exec', choose):
            self.page.design_page.cards[design].click()

    def commit(self):
        self.assertEqual(len(self.jobs), 1)
        work, done, _ = self.jobs.pop()
        def apply(target, selected, token):
            self.assertEqual(token, self.state.read_bytes())
            self.write_state(**theme_page.presets.merged_theme(runtime.state(), target, selected))
            return self.state.read_bytes()
        with patch.object(theme_page.backend, 'apply_components', side_effect=apply) as store:
            done(work())
        return store.call_args.args[:2]

    def test_clicking_the_card_opens_the_real_dialog_and_cancel_preserves_selection(self):
        self.page.resize(1100, 760)
        self.page.show()
        observed = []
        def cancel():
            dialog = QT.activeModalWidget()
            observed.append((dialog.windowTitle(), [dialog.mode.itemData(i) for i in range(dialog.mode.count())]))
            dialog.mode.setCurrentIndex(dialog.mode.findData('contrast'))
            dialog.reject()
        QTimer.singleShot(0, cancel)
        card = self.page.design_page.cards['modern']
        QTest.mouseClick(card, Qt.MouseButton.LeftButton, pos=QPoint(40, 50))
        self.assertEqual(observed, [('Apply Xetal Modern', ['dark', 'light', 'contrast'])])
        self.assertTrue(self.page.design_page.cards['ghostbusters'].isChecked())
        self.assertFalse(self.page.dirty)
        self.assertFalse(self.jobs)

    def test_reselection_uses_latest_state_and_only_confirmed_parts(self):
        self.write_state(design='facadasexu', mode='light', launcher_background_visibility=63)
        self.confirm('ghostbusters', 'contrast', ('wallpaper',))
        target, selected = self.commit()
        self.assertEqual((target['theme']['design'], target['theme']['mode']), ('ghostbusters', 'contrast'))
        self.assertEqual(target['theme']['launcher_background_visibility'], 63)
        self.assertEqual(selected, set(theme_page.presets.COMPONENTS) - {'icons', 'wallpaper'})
        self.assertEqual(self.page.mode, 'contrast')
        self.confirm('ghostbusters', 'light', ('colors',))
        self.commit()
        self.assertEqual(self.page.mode, 'contrast')

    def test_custom_mode_does_not_change_the_saved_preset(self):
        target = theme_page.presets.builtin('modern', 'light')
        def choose(dialog):
            self.assertEqual(dialog.mode.currentData(), 'light')
            dialog.mode.setCurrentIndex(dialog.mode.findData('contrast'))
            return 1
        with patch.object(theme_page.ComponentDialog, 'exec', choose):
            self.page.apply_custom({'name':'My mix','config':target})
        self.commit()
        self.assertEqual(self.page.mode, 'contrast')
        self.assertEqual(target['theme']['mode'], 'light')

    def test_chooser_opens_during_apply_and_only_confirmed_choices_are_queued(self):
        self.confirm('modern')
        with patch.object(theme_page.ComponentDialog, 'exec', autospec=True, return_value=0) as chooser:
            self.page.select_preset('raw')
            chooser.assert_called_once()
        self.confirm('integra', 'light')
        self.assertEqual(len(self.jobs), 1)
        self.commit()
        QTest.qWait(100)
        target, _ = self.commit()
        self.assertEqual((target['theme']['design'], target['theme']['mode']), ('integra', 'light'))
        self.assertFalse(self.page.busy)

    def test_next_confirmed_preset_recovers_after_dismissing_a_failed_apply(self):
        self.confirm('modern')
        self.confirm('integra')
        with patch('sys.stderr', new_callable=io.StringIO) as log:
            self.jobs.pop()[2]('Compositor reload failed')
        self.assertIn('Xetal Modern', log.getvalue())
        self.assertIn('Compositor reload failed', self.page.apply_error.informativeText())
        QT.processEvents()
        self.assertFalse(self.jobs)
        self.page.apply_error.accept()
        QTest.qWait(100)
        self.commit()
        self.assertEqual(self.page.design, 'integra')

    def test_chooser_opens_immediately_during_component_read_and_writes_only_after_confirmation(self):
        for failed in (False, True):
            self.page.wallpapers.refresh()
            self.assertTrue(self.page.busy)
            with patch.object(theme_page.ComponentDialog, 'exec', return_value=0) as chooser:
                self.page.select_preset('modern')
                chooser.assert_called_once()
                _, done, error = self.jobs.pop()
                if failed: error('Display read failed')
                else: done(([], {}))
                QT.processEvents()
                self.assertFalse(self.jobs)
                self.assertFalse(self.page.busy)

    def test_navigation_flushes_quick_edits_and_sliders_commit_only_the_last_value(self):
        self.page.open_section('start-menu')
        for value in (32, 45, 57):
            self.page.start_menu_page.visibility.setValue(value)
        self.assertFalse(self.jobs)
        QTest.qWait(400)
        target, selected = self.commit()
        self.assertEqual(target['theme']['launcher_background_visibility'], 57)
        self.assertEqual(selected, {'launcher'})
        self.page.layout_page.marker.setCurrentIndex(self.page.layout_page.marker.findData('line'))
        self.page.open_section('minimize')
        self.assertIs(self.page.appearance.tabs.currentWidget(), self.page.appearance.minimize)
        _, selected = self.commit()
        self.assertEqual(selected, {'selection'})

    def test_detailed_editors_save_on_change_and_hide_manual_actions(self):
        from visuals import appearance, model
        theme = self.page
        fx = theme.appearance
        fx.appearance.loaded((appearance.INITIAL, (deepcopy(model.DEFAULTS), 'test')))
        controls = {
            theme.task_switcher: theme.task_switcher.fields['live_previews'],
            theme.file_transfer: theme.file_transfer.fields[('behavior','auto_close')],
            theme.cursors: theme.cursors.fields['click_ripple'],
            fx.mouse: fx.mouse.fields['click_ripple'],
            fx.appearance: fx.appearance.coordinate,
            fx.cube: fx.cube.enabled, fx.burn: fx.burn.enabled, fx.minimize: fx.minimize.enabled,
            fx.wobbly: fx.wobbly.enabled, fx.behavior: fx.behavior.protection,
        }
        for page, control in controls.items():
            with self.subTest(editor=type(page).__name__), patch.object(page, 'save') as save:
                self.assertTrue(page._apply_button.isHidden())
                control.setChecked(not control.isChecked())
                theme.flush_edits()
                save.assert_called_once_with()
                control.setChecked(not control.isChecked())
        with patch.object(theme.icons_page, 'save') as save:
            self.assertTrue(theme.icons_page.apply_button.isHidden())
            theme.icons_page.system_list.setCurrentRow(
                (theme.icons_page.system_list.currentRow() + 1) % theme.icons_page.system_list.count())
            theme.flush_edits()
            save.assert_called_once_with()
        self.assertFalse(self.jobs)

    def test_failed_detail_save_restores_controls_and_accepts_the_next_edit(self):
        page = self.page.cursors
        control = page.fields['click_ripple']
        original = control.isChecked()
        control.setChecked(not original)
        self.page.flush_edits()
        self.jobs.pop()[2]('Could not save cursors')
        self.assertEqual(control.isChecked(), original)
        self.assertIn('Could not save cursors', self.page.status.text())
        self.assertFalse(self.page.busy)
        control.setChecked(not original)
        self.page.flush_edits()
        self.assertEqual(len(self.jobs), 1)

    def test_wallpaper_image_and_fit_apply_only_to_the_chosen_outputs(self):
        wp = self.page.wallpapers
        models = [dict(name='DP-'+str(i), label='Monitor', number=i, enabled=True, mirror='', primary=(i==2)) for i in (1,2)]
        path = str(self.page.design_page.cards['modern'].paths[0])
        baseline = {m['name']:dict(path=path, original=path, fit='cover') for m in models}
        mirror = dict(models[0], name='HDMI-1', mirror='DP-2', number=3)
        wp.loaded(([*models,mirror],baseline))
        self.assertEqual(wp.monitor.findData('HDMI-1'), -1)
        self.assertEqual(wp.monitor.currentData(), 'DP-2')
        wp.stage_image(str(self.page.design_page.cards['raw'].paths[0]))
        wp.fit.setCurrentIndex(wp.fit.findData('contain'))
        wp.fit.activated.emit(wp.fit.currentIndex())
        self.page.flush_edits()
        work, done, _ = self.jobs.pop()
        with patch.object(theme_page.backend,'apply_wallpapers',side_effect=lambda delta, base: {**base, **delta}) as apply:
            done(work())
        delta, expected = apply.call_args.args
        self.assertEqual(set(delta), {'DP-2'})
        self.assertEqual(delta['DP-2']['fit'], 'contain')
        self.assertEqual(expected, baseline)
        wp.select('DP-1')
        self.assertFalse(self.page.busy)
        wp.select('')
        self.assertEqual(wp.fit.currentData(), 'cover')
        # Re-selecting the displayed fit also applies it to the other screen.
        wp.fit.activated.emit(wp.fit.currentIndex())
        self.page.flush_edits()
        with patch.object(theme_page.backend,'apply_wallpapers',return_value={}) as apply:
            work, done, _ = self.jobs.pop(); done(work())
        self.assertEqual(set(apply.call_args.args[0]), {'DP-2'})
        self.assertEqual(apply.call_args.args[0]['DP-2']['fit'], 'cover')

    def test_wallpaper_set_uses_selected_display_and_failure_does_not_retry(self):
        wp = self.page.wallpapers
        models = [dict(name='DP-'+str(i), label='Monitor', number=i, enabled=True, mirror='') for i in (1,2)]
        base = theme_page.wallpaper_sets.bundled(runtime.ROOT.parent/'wallpaper','raw',models)
        wp.loaded((models, base))
        wp.select('DP-2')
        self.assertEqual(wp.set_choice.currentData(), 'raw')
        wp.set_choice.setCurrentIndex(wp.set_choice.findData('modern'))
        wp.set_choice.activated.emit(wp.set_choice.currentIndex())
        self.assertEqual(set(wp.draft), {'DP-2'})
        self.assertEqual(wp.draft['DP-2']['original'], str(self.page.design_page.cards['modern'].paths[1]))
        self.page.flush_edits()
        self.jobs.pop()[2]('Display disconnected')
        self.jobs.pop()[2]('Display read failed')
        self.page.flush_edits()
        self.assertFalse(self.jobs)
        self.assertFalse(self.page.busy)
        self.assertEqual(wp.set_choice.currentData(), 'raw')


if __name__=='__main__':unittest.main()
