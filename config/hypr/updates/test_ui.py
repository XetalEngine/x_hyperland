"""Palette, badge CSS and update controls in an isolated offscreen window."""
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parent))
import service
import update_engine as engine
from app import Window, theme_runtime, STYLE


class UpdateUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PyQt6.QtWidgets import QApplication
        cls.application = QApplication.instance() or QApplication([])

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='xetal-update-controls-')
        self.addCleanup(temporary.cleanup)
        self.state = Path(temporary.name)/'updates'
        mock = patch.object(service, 'STATE', self.state); mock.start(); self.addCleanup(mock.stop)
        launch = patch('app.subprocess.Popen'); self.launch = launch.start(); self.addCleanup(launch.stop)
        service.publish(phase='available', current='1'*40, latest='2'*40,
                        title='A tested new desktop version', github={'relation': 'ahead'})

    def window(self, checked=True):
        window = Window(); window.timer.stop(); window.show(); self.application.processEvents()
        self.addCleanup(window.close)
        self.addCleanup(window.deleteLater)
        if checked and not window.check_on_idle: self.finish_check(window)
        return window

    def finish_check(self, window, **changes):
        started = time.time()
        service.publish(check_started=started, checked=started, check_ok=True, retry_at=0, **changes)
        window.refresh(); self.application.processEvents()

    def ready(self):
        stage = self.state/'prepared'; stage.mkdir(exist_ok=True)
        engine.write_json(stage/'plan.json', {'revision': '2'*40})
        engine.write_json(self.state/'pending.json', {'revision': '2'*40, 'stage': str(stage), 'automatic': True})
        service.publish(phase='ready', prepared='2'*40, message=service.READY_MESSAGE)

    def test_release_numbers_are_visible_and_commit_hashes_remain_in_tooltip(self):
        service.publish(current_version='0.0.0.199-alpha',latest_version='0.0.0.200-alpha')
        window=self.window()
        self.assertIn('Installed 0.0.0.199-alpha',window.version.text())
        self.assertIn('Latest 0.0.0.200-alpha',window.version.text())
        self.assertNotIn('1'*8,window.version.text())
        self.assertIn('1'*40,window.version.toolTip())
        self.assertIn('2'*40,window.version.toolTip())

    def test_window_and_floating_rule_share_the_default_reading_size(self):
        window = self.window()
        self.assertEqual((window.width(), window.height()), (772, 758))
        rules = (service.ROOT/'hyprland.conf').read_text()
        self.assertIn('match:class ^(xetal-updates)$, float on, size 772 758, center on', rules)

    def test_all_commit_notes_start_at_the_top_and_keep_the_reading_position(self):
        commits = [{'sha':f'{i:040x}', 'date':'2026-11-19T20:00:00Z',
                    'message':f'Change {i}\n\nDetailed notes for change {i}.\nSecond paragraph.'}
                   for i in range(40, 0, -1)]
        service.publish(current_version='0.0.0.273-alpha', github={
            'base':'1'*40, 'sha':'2'*40, 'relation':'ahead', 'notes_complete':True, 'commits':commits})
        window = self.window(); bar = window.details.verticalScrollBar()
        text = window.details.toPlainText()
        self.assertIn('Changes since 0.0.0.273-alpha', text)
        self.assertIn('40 commits · Newest first', text)
        self.assertLess(text.index('Change 40'), text.index('Change 1\n'))
        for item in commits: self.assertIn(item['message'], text)
        self.assertGreater(bar.maximum(), 0)
        self.assertEqual(bar.value(), 0)
        bar.setValue(bar.maximum()//2); position = bar.value()
        self.finish_check(window)
        self.assertEqual(bar.value(), position)

    def test_incomplete_notes_are_labeled_and_stale_ranges_are_not_shown(self):
        history = {'base':'1'*40, 'sha':'2'*40, 'relation':'ahead', 'notes_complete':False,
                   'commits':[], 'notes_error':'Could not load all commit notes. Choose Check now to try again.'}
        service.publish(github=history)
        window = self.window()
        self.assertIn('Could not load all commit notes', window.details.toPlainText())
        self.assertIn('Latest commit:', window.details.toPlainText())
        history.update(base='3'*40, notes_complete=True, commits=[{'sha':'2'*40,'message':'Already installed old notes'}])
        service.publish(github=history); window.refresh()
        self.assertNotIn('Already installed old notes', window.details.toPlainText())

    def test_current_version_hides_the_update_button_and_updates_can_reappear(self):
        service.publish(phase='current', current='2'*40, latest='2'*40,
                        github={'relation': 'identical'})
        window = self.window()
        self.assertFalse(window.prepare.isVisible())
        self.assertFalse(window.prepare.isEnabled())
        service.publish(phase='available', latest='3'*40, github={'relation': 'ahead'})
        window.refresh()
        self.assertEqual(window.prepare.text(), 'Update!')
        self.assertTrue(window.prepare.isEnabled())

    def test_opening_checks_without_exposing_a_cached_download_or_checkbox(self):
        from PyQt6.QtWidgets import QCheckBox
        service.publish(check_started=time.time()-60, checked=time.time()-50, check_ok=True)
        window = self.window(checked=False)
        self.assertEqual(service.take_request(), 'check')
        self.launch.assert_called_once()
        self.assertFalse(window.findChildren(QCheckBox))
        self.assertFalse(window.prepare.isVisible())
        self.assertIn('Checking', window.message.text())
        self.assertIn('Last seen', window.version.text())
        service.publish(check_started=time.time()-30, checked=time.time(), check_ok=True)
        window.refresh()
        self.assertFalse(window.prepare.isVisible(), 'An older in-flight check cannot unlock the download')
        self.finish_check(window, latest='3'*40)
        self.assertTrue(window.prepare.isVisible())
        self.assertTrue(window.prepare.isEnabled())
        self.assertIn('Latest', window.version.text())
        window.check.click()
        self.assertEqual(service.take_request(), 'check')
        self.assertFalse(window.prepare.isVisible())
        self.finish_check(window)
        window.hide(); window.show(); self.application.processEvents()
        self.assertEqual(service.take_request(), 'check')
        self.assertFalse(window.prepare.isVisible())

    def test_failed_check_or_request_timeout_never_unlocks_the_cached_update(self):
        window = self.window(checked=False)
        service.publish(check_started=time.time(), checked=time.time(), check_ok=False,
                        retry_at=time.time()+900, message='Could not check GitHub: offline')
        window.refresh()
        self.assertFalse(window.prepare.isVisible())
        self.assertIn('offline', window.message.text())
        self.assertTrue(window.check.isEnabled())
        window.check.click()
        self.assertEqual(service.take_request(), 'check')
        window.queued_at -= 11; window.refresh()
        self.assertFalse(window.prepare.isVisible())
        window.primary_action()
        self.assertEqual(service.take_request(), 'prepare')
        self.assertFalse(window.prepare.isEnabled())

    def test_an_opening_during_preparation_checks_after_it_finishes(self):
        service.publish(phase='preparing')
        window = self.window(checked=False)
        self.launch.assert_not_called()
        self.assertEqual(window.prepare.text(), 'Updating…')
        self.ready(); window.refresh()
        self.assertEqual(service.take_request(), 'check')
        self.assertFalse(window.prepare.isVisible())
        self.finish_check(window, phase='available', latest='3'*40, prepared='2'*40)
        self.assertEqual(window.prepare.text(), 'Update!')
        self.assertTrue(window.prepare.isEnabled())
        self.assertFalse(service.restart_ready(service.status(), engine.json_file(self.state/'pending.json')))

    def test_three_themes_and_settings_use_private_state(self):
        from PyQt6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory(prefix='xetal-updates-ui-') as directory:
            state = Path(directory)/'updates'
            with patch.object(service, 'STATE', state):
                service.publish(phase='available', current='1'*40, latest='2'*40,
                                title='A tested new desktop version', message='A new Xetal desktop update is available.',
                                github={'relation':'ahead'})
                for design in ('raw', 'modern', 'breakpoint'):
                    with patch.object(theme_runtime, 'design', return_value=design):
                        app.setPalette(theme_runtime.palette('dark',design)); app.setStyleSheet(STYLE)
                        window = self.window()
                        self.assertTrue(window.prepare.isEnabled()); self.assertFalse(window.progress.isVisible())
                        self.assertEqual(window.prepare.text(), 'Update!')
                        self.assertLess(window.prepare.geometry().bottom(), window.height())
                        self.assertFalse(window.grab().isNull())
                        service.publish(phase='preparing'); window.refresh(); app.processEvents()
                        self.assertFalse(window.prepare.isEnabled()); self.assertTrue(window.progress.isVisible())
                        self.assertEqual(window.prepare.text(), 'Updating…')
                        service.publish(phase='runtime-required',current='2'*40,latest='2'*40)
                        window.refresh(); app.processEvents()
                        self.assertTrue(window.prepare.isEnabled())
                        self.assertEqual(window.prepare.text(),'Update!')
                        with patch('app.subprocess.Popen'):
                            window.prepare.click()
                        self.assertEqual(service.take_request(),'setup')
                        window.close(); window.deleteLater()
                        service.publish(phase='available', current='1'*40, latest='2'*40,
                                        github={'base':'1'*40, 'relation':'ahead'})

    def test_starting_update_after_reading_notes_follows_new_output(self):
        service.publish(title='\n'.join(f'Release note {i}' for i in range(180)))
        window = self.window(); bar = window.details.verticalScrollBar()
        self.assertGreater(bar.maximum(), 0)
        bar.setValue(bar.maximum()//3)
        window.prepare.click()
        self.assertEqual(service.take_request(), 'prepare')
        log = self.state/'update.log'
        log.write_text(''.join(f'Building component {i}\n' for i in range(180)))
        service.publish(phase='preparing'); window.refresh(); self.application.processEvents()
        self.assertEqual(bar.value(), bar.maximum())
        with log.open('a') as stream: stream.write('New compiler output\n'*20)
        window.refresh(); self.application.processEvents()
        self.assertEqual(bar.value(), bar.maximum())

    def test_changed_notes_do_not_interrupt_log_following_or_manual_scroll(self):
        service.publish(phase='preparing')
        log = self.state/'update.log'
        log.write_text(''.join(f'Building component {i}\n' for i in range(180)))
        window = self.window(); bar = window.details.verticalScrollBar()
        service.publish(title='Confirmed newest release')
        with log.open('a') as stream: stream.write('New compiler output\n'*20)
        window.refresh(); self.application.processEvents()
        self.assertEqual(bar.value(), bar.maximum())
        bar.setValue(bar.maximum()//3); position = bar.value()
        service.publish(title='Refreshed release description')
        with log.open('a') as stream: stream.write('More compiler output\n'*20)
        window.refresh(); self.application.processEvents()
        self.assertEqual(bar.value(), position)
        bar.setValue(bar.maximum())
        with log.open('a') as stream: stream.write('Validation finished\n')
        window.refresh(); self.application.processEvents()
        self.assertEqual(bar.value(), bar.maximum())

    def test_log_opens_at_end_follows_growth_and_preserves_manual_scroll(self):
        service.publish(phase='preparing')
        log = self.state/'update.log'
        log.write_text(''.join(f'Building component {i}\n' for i in range(180)))
        window = self.window(); bar = window.details.verticalScrollBar()
        self.assertGreater(bar.maximum(), 0)
        self.assertEqual(bar.value(), bar.maximum())
        with log.open('a') as stream: stream.write('New output at the end\n'*20)
        window.refresh(); self.application.processEvents()
        self.assertEqual(bar.value(), bar.maximum())
        bar.setValue(bar.maximum()//3); position = bar.value()
        with log.open('a') as stream: stream.write('More output while reading earlier lines\n'*10)
        window.refresh(); self.application.processEvents()
        self.assertEqual(bar.value(), position)
        bar.setValue(bar.maximum())
        # Exercise the bounded log tail, not only short output.
        with log.open('a') as stream: stream.write('Compiler output\n'*2500+'Validation finished\n')
        self.ready(); window.refresh(); self.finish_check(window)
        self.assertEqual(bar.value(), bar.maximum())
        self.assertTrue(window.details.toPlainText().endswith('Validation finished\n'))
        self.assertEqual(window.prepare.text(), 'Restart')

    def test_update_button_transitions_from_request_through_build_to_restart(self):
        window = self.window()
        with patch('app.subprocess.Popen'):
            window.prepare.click()
            self.assertEqual(service.take_request(), 'prepare')
        self.assertEqual(window.prepare.text(), 'Updating…')
        self.assertFalse(window.prepare.isEnabled())
        window.refresh()
        self.assertEqual(window.prepare.text(), 'Updating…')
        service.publish(phase='preparing'); window.refresh()
        self.assertFalse(window.prepare.isEnabled())
        self.ready(); self.finish_check(window)
        self.assertEqual(window.prepare.text(), 'Restart')
        self.assertTrue(window.prepare.isEnabled())
        (self.state/'pending.json').unlink()
        service.publish(phase='attention', message='Compiler error'); window.refresh()
        self.assertEqual(window.prepare.text(), 'Update!')
        self.assertTrue(window.prepare.isEnabled())

    def test_click_during_a_background_recheck_keeps_the_download_request(self):
        window = self.window()
        service.publish(phase='checking', check_ok=False)
        # The button was painted just before the daemon changed its status.
        window.prepare.click()
        request = engine.json_file(self.state/'request.json')
        self.assertEqual(request['action'], 'prepare')
        window.refresh()
        self.assertEqual(window.prepare.text(), 'Updating…')
        self.assertTrue(window.prepare.isVisible())
        self.assertFalse(window.prepare.isEnabled())
        window.queued_at -= 20; window.refresh()
        self.assertEqual(window.queued_action, 'prepare', 'A queued update must survive a slow check')

    def test_update_remains_busy_between_check_completion_and_worker_start(self):
        window = self.window(); window.prepare.click()
        request = service.take_request(details=True)
        service.publish(phase='checking', check_ok=False, active_request=request)
        window.refresh()
        self.assertIsNone(window.queued_action)
        self.assertEqual(window.prepare.text(), 'Updating…')
        self.finish_check(window, phase='available')
        self.assertEqual(window.prepare.text(), 'Updating…')
        self.assertTrue(window.prepare.isVisible())
        self.assertFalse(window.prepare.isEnabled())
        self.assertIn('newest release', window.message.text())
        service.publish(phase='preparing'); window.refresh()
        self.assertFalse(window.prepare.isEnabled())
        self.ready(); service.publish(active_request=None, completed_request=request['id'])
        window.refresh()
        self.assertEqual(window.prepare.text(), 'Restart')
        self.assertTrue(window.prepare.isEnabled())

    def test_opening_another_window_cannot_overwrite_a_queued_update(self):
        first = self.window(); first.prepare.click()
        request = engine.json_file(self.state/'request.json')
        second = self.window(checked=False)
        self.assertEqual(engine.json_file(self.state/'request.json'), request)
        self.assertEqual(second.prepare.text(), 'Updating…')
        self.assertFalse(second.prepare.isEnabled())

    def test_restart_cancel_does_not_launch_or_change_pending_update(self):
        from PyQt6.QtWidgets import QMessageBox
        self.ready(); window = self.window()
        before = (self.state/'pending.json').read_bytes()
        with patch('app.QMessageBox.question', return_value=QMessageBox.StandardButton.Cancel), \
             patch('app.QProcess.start') as start:
            window.prepare.click()
        start.assert_not_called()
        self.assertEqual((self.state/'pending.json').read_bytes(), before)
        self.assertEqual(window.prepare.text(), 'Restart')

    def test_restart_uses_normal_reboot_and_recovers_from_inhibitor_failure(self):
        from PyQt6.QtCore import QProcess
        from PyQt6.QtWidgets import QMessageBox
        original_start = QProcess.start
        for exit_code in (1, 0):
            with self.subTest(exit_code=exit_code):
                self.ready(); window = self.window()
                commands = []
                def harmless_start(process, program, arguments):
                    commands.append((program, arguments))
                    # Execute a harmless child instead of invoking a power command.
                    original_start(process, sys.executable,
                                   ['-c', f'print("Restart inhibited by another application"); raise SystemExit({exit_code})'])
                with patch('app.QMessageBox.question', return_value=QMessageBox.StandardButton.Yes), \
                     patch('app.QMessageBox.warning') as warning, patch.object(QProcess, 'start', harmless_start):
                    window.prepare.click()
                    self.assertEqual(window.prepare.text(), 'Restarting…')
                    deadline = time.monotonic()+5
                    while window.restart_process is not None and window.restart_process.state() != QProcess.ProcessState.NotRunning and time.monotonic()<deadline:
                        self.application.processEvents(); time.sleep(.01)
                    self.application.processEvents()
                    self.assertEqual(commands, [('systemctl', ['reboot'])])
                    self.assertFalse(engine.json_file(self.state/'pending.json')['automatic'])
                    if exit_code:
                        self.assertEqual(window.prepare.text(), 'Restart'); self.assertTrue(window.prepare.isEnabled())
                        self.assertIn('inhibited', warning.call_args.args[2])
                    else:
                        warning.assert_not_called()
                        self.assertTrue(window.restarting); self.assertFalse(window.prepare.isEnabled())

    def test_restart_failure_to_start_leaves_retry_available(self):
        from PyQt6.QtCore import QProcess
        from PyQt6.QtWidgets import QMessageBox
        original_start = QProcess.start
        self.ready(); window = self.window()
        def missing_start(process, _program, _arguments):
            original_start(process, str(self.state/'nonexistent-reboot-command'), [])
        with patch('app.QMessageBox.question', return_value=QMessageBox.StandardButton.Yes), \
             patch('app.QMessageBox.warning') as warning, patch.object(QProcess, 'start', missing_start):
            window.prepare.click()
            deadline = time.monotonic()+5
            while window.restarting and time.monotonic()<deadline:
                self.application.processEvents(); time.sleep(.01)
            self.assertFalse(window.restarting)
            self.assertEqual(window.prepare.text(), 'Restart'); self.assertTrue(window.prepare.isEnabled())
            warning.assert_called_once()

    def test_restart_rechecks_readiness_after_confirmation(self):
        from PyQt6.QtWidgets import QMessageBox
        self.ready(); window = self.window()
        def changed(*args):
            service.publish(phase='preparing')
            return QMessageBox.StandardButton.Yes
        with patch('app.QMessageBox.question', side_effect=changed), \
             patch('app.QMessageBox.warning') as warning, patch('app.QProcess.start') as start:
            window.prepare.click()
        start.assert_not_called(); warning.assert_called_once()
        self.assertEqual(window.prepare.text(), 'Updating…')

    def test_gtk_badge_animation_parses_in_all_palettes(self):
        import gi
        gi.require_version('Gtk','3.0')
        from gi.repository import Gtk
        import update_widget
        for design in ('raw','modern','breakpoint'):
            for mode in ('dark','light','contrast'):
                provider = Gtk.CssProvider()
                provider.load_from_data(update_widget.style(theme_runtime.colors(mode,design)).encode())


if __name__ == '__main__': unittest.main()
