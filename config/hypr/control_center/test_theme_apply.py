"""A resident Theme window must keep explicit choices and recover without reopening."""
from contextlib import ExitStack
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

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

    def submitted(self):
        with patch.object(theme_page.ComponentDialog,'exec',return_value=1):
            self.page.save_mode()
        self.assertTrue(self.jobs,'The selected preset did not reach the apply job.')
        with patch.object(theme_page.backend,'apply_components',return_value='saved') as apply:
            self.jobs[-1][0]()
        return apply.call_args.args

    def test_waybar_settings_links_select_the_page_without_losing_a_draft(self):
        self.page.set_background('my-unsaved-background.png')
        choice = self.page.choice()
        for section, target in (('minimize', self.page.appearance),
                                ('start-menu', self.page.start_menu_page)):
            with self.subTest(section=section):
                self.page.open_section(section)
                self.assertIs(self.page.tabs.currentWidget(), target)
                if section == 'minimize':
                    self.assertIs(self.page.appearance.tabs.currentWidget(),
                                  self.page.appearance.minimize)
                self.assertEqual(self.page.choice(), choice)
                self.assertTrue(self.page.dirty)
                self.assertEqual(self.jobs, [], 'Opening settings must not apply a theme.')

    def test_selecting_old_preset_does_not_reapply_current_theme(self):
        self.write_state(design='facadasexu',mode='light',layout='classic',
                         launcher_style='facadasexu',launcher_background_visibility=63)
        self.page.select_preset('ghostbusters')
        # A deferred page refresh must not erase a deliberate re-selection.
        self.page.refresh()
        target,selected,token=self.submitted()
        self.assertEqual(target['theme']['design'],'ghostbusters')
        self.assertEqual(target['theme']['mode'],'dark')
        self.assertEqual(target['theme']['layout'],'sidebar')
        self.assertEqual(target['theme']['launcher_style'],'follow')
        self.assertEqual(target['theme']['launcher_background_visibility'],63)
        self.assertIn('waybar',selected);self.assertIn('wallpaper',selected)
        self.assertEqual(token,self.state.read_bytes())

    def test_third_preset_is_not_blocked_by_stale_desktop_choice(self):
        self.write_state(design='facadasexu',mode='light',layout='classic')
        self.page.select_preset('prisonbreak')
        target,selected,_=self.submitted()
        self.assertEqual(target['theme']['design'],'prisonbreak')
        self.assertIn('colors',selected)
        self.assertTrue(self.page.conflict_actions.isHidden())

    def test_reselecting_active_preset_offers_all_components(self):
        self.page.select_preset('ghostbusters')
        _,selected,_=self.submitted()
        self.assertEqual(selected,set(theme_page.presets.COMPONENTS)-{'icons'})

    def test_choosing_current_combo_entry_is_an_explicit_preset_selection(self):
        self.page.show()
        self.page.design.showPopup()
        QTest.keyClick(self.page.design.view(), Qt.Key.Key_Return)
        self.assertTrue(self.page.preset_selected)
        _, selected, _ = self.submitted()
        self.assertEqual(selected, set(theme_page.presets.COMPONENTS) - {'icons'})

    def test_other_conflicting_edits_still_need_resolution(self):
        self.page.set_background('mine.png')
        self.write_state(design='facadasexu',launcher_background='theirs.png')
        self.page.select_preset('prisonbreak')
        with patch.object(theme_page.ComponentDialog, 'exec', return_value=0) as chooser:
            self.page.save_mode()
            chooser.assert_not_called()
        self.assertEqual(self.jobs,[])
        self.assertFalse(self.page.conflict_actions.isHidden())
        self.assertIn('Apps background',self.page.status.text())
        self.assertEqual(self.page.background,'mine.png')
        self.page.resolve_conflicts('saved')
        target,_,_=self.submitted()
        self.assertEqual(target['theme']['design'],'prisonbreak')
        self.assertEqual(target['theme']['launcher_background'],'theirs.png')
        self.assertEqual(target['theme']['layout'],'sidebar')

    def click_card(self, design):
        card = self.page.design_page.cards[design]
        self.page.design_page.scroll.ensureWidgetVisible(card)
        QTest.mouseClick(card, Qt.MouseButton.LeftButton, pos=QPoint(40, 50))

    def test_rapid_switches_open_each_chooser_and_commit_its_selected_components(self):
        self.page.resize(1100, 760)
        self.page.show()
        dialogs = []
        def confirm():
            dialog = QT.activeModalWidget()
            if isinstance(dialog, theme_page.ComponentDialog):
                dialogs.append(dialog.windowTitle())
                dialog.checks['wallpaper'].setChecked(False)
                QTest.mouseClick(dialog.apply, Qt.MouseButton.LeftButton)
        timer = QTimer(self.page)
        timer.timeout.connect(confirm)
        timer.start(10)

        commits = []
        def commit(target, selected, token):
            self.assertEqual(token, self.state.read_bytes())
            design = target['theme']['design']
            self.assertIn('colors', selected)
            self.assertNotIn('wallpaper', selected)
            commits.append(design)
            self.write_state(**theme_page.presets.merged_theme(runtime.state(), target, selected))
            return self.state.read_bytes()

        sequence = ['raw', 'modern', 'breakpoint', 'integra', 'ghostbusters', 'prisonbreak'] * 2
        self.write_state(wallpaper_theme='ghostbusters')
        self.click_card(sequence[0])
        QTest.mouseClick(self.page.apply, Qt.MouseButton.LeftButton)
        with patch.object(theme_page.backend, 'apply_components', side_effect=commit):
            for index, design in enumerate(sequence):
                self.assertEqual(dialogs[-1], 'Apply ' + runtime.DESIGNS[design])
                self.assertEqual(len(self.jobs), 1)
                fn, done, _ = self.jobs.pop()
                token = fn()  # The desktop changes before the worker delivers completion.
                self.assertEqual(runtime.design(), design)
                if index + 1 < len(sequence):
                    self.click_card(sequence[index + 1])
                    QTest.mouseClick(self.page.apply, Qt.MouseButton.LeftButton)
                    QTest.mouseClick(self.page.apply, Qt.MouseButton.LeftButton)
                    self.assertEqual(len(dialogs), index + 1)
                    self.assertFalse(self.jobs)
                done(token)
                QT.processEvents()
                QT.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                self.assertEqual(self.page.findChildren(theme_page.ComponentDialog), [])
        self.assertEqual(commits, sequence)
        self.assertEqual(len(dialogs), len(sequence))
        self.assertEqual(runtime.state()['wallpaper_theme'], 'ghostbusters')
        self.assertTrue(self.page.apply.isEnabled())
        self.assertFalse(self.page.dirty)

    def test_changing_selection_retracts_an_earlier_chooser_request(self):
        self.page.show()
        self.click_card('modern')
        self.submitted()
        self.click_card('raw')
        self.page.apply.click()
        self.click_card('integra')
        with patch.object(theme_page.ComponentDialog, 'exec', return_value=0) as chooser:
            self.jobs.pop()[1](self.state.read_bytes())
            QT.processEvents()
            chooser.assert_not_called()
            self.assertEqual(self.page.design.currentData(), 'integra')
            self.page.apply.click()
            chooser.assert_called_once()
        self.assertFalse(self.jobs)

    def test_failed_apply_keeps_next_preset_until_error_is_dismissed(self):
        self.page.show()
        self.click_card('modern')
        self.submitted()
        self.click_card('integra')
        self.page.apply.click()
        with patch('sys.stderr', new_callable=io.StringIO), patch.object(theme_page.ComponentDialog, 'exec', return_value=1) as chooser:
            self.jobs.pop()[2]('Reload failed')
            QT.processEvents()
            chooser.assert_not_called()
            self.page.apply_error.accept()
            QT.processEvents()
            chooser.assert_called_once()
        self.assertEqual(len(self.jobs), 1)
        with patch.object(theme_page.backend, 'apply_components') as apply:
            self.jobs.pop()[0]()
        self.assertEqual(apply.call_args.args[0]['theme']['design'], 'integra')

    def test_chooser_waits_for_component_read_on_success_and_failure(self):
        self.page.show()
        for design, failed in [('prisonbreak', False), ('modern', True)]:
            with self.subTest(failed=failed), patch.object(theme_page.ComponentDialog, 'exec', return_value=0) as chooser:
                self.page.wallpapers.refresh()
                self.assertTrue(self.page.busy)
                self.assertEqual(self.page.apply.isEnabled(), self.page.preset_selected)
                self.click_card(design)
                self.page.apply.click()
                self.assertFalse(self.page.apply.isEnabled())
                chooser.assert_not_called()
                _, done, error = self.jobs.pop()
                if failed:error('Display read failed')
                else:done(([], {}))
                QT.processEvents()
                chooser.assert_called_once()
                self.assertFalse(self.jobs)
                self.assertFalse(self.page.busy)
                self.assertTrue(self.page.apply.isEnabled())
                self.assertEqual(self.page.design.currentData(),design)

    def test_apply_failure_is_visible_and_retry_uses_same_window(self):
        self.page.select_preset('prisonbreak')
        self.submitted()
        self.assertFalse(self.page.apply.isEnabled())
        with patch('sys.stderr',new_callable=io.StringIO) as log:
            self.jobs[-1][2]('Compositor reload failed')
        self.assertIn('Prison Break',log.getvalue())
        self.assertIn('Compositor reload failed',log.getvalue())
        self.assertFalse(self.page.busy)
        self.assertTrue(self.page.apply.isEnabled())
        error=self.page.findChild(theme_page.QMessageBox,'themeApplyError')
        self.assertIsNotNone(error)
        self.assertEqual(error.informativeText(),'Compositor reload failed')
        error.close()
        target,selected,_=self.submitted()
        self.assertEqual(target['theme']['design'],'prisonbreak')
        self.state.write_text(json.dumps(theme_page.presets.merged_theme(runtime.state(),target,selected)))
        self.jobs[-1][1](self.state.read_bytes())
        self.assertFalse(self.page.busy)
        self.assertFalse(self.page.dirty)
        self.assertTrue(self.page.apply.isEnabled())
        # Completing a later read must not overwrite the success message.
        status=self.page.status.text()
        self.page.wallpapers.refresh();self.jobs[-1][1](([],{}))
        self.assertEqual(self.page.status.text(),status)
        self.page.select_preset('ghostbusters')
        target,_,_=self.submitted()
        self.assertEqual(target['theme']['design'],'ghostbusters')


if __name__=='__main__':unittest.main()
