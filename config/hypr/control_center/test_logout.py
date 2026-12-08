"""Logout confirmation interactions; never dispatch to a real compositor."""
import os
import subprocess
import tempfile
import unittest
from functools import partial
from unittest.mock import Mock, patch

from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QDialog, QLabel

import keys
import logout
import language_page
from language import fusion_language

QT = QApplication.instance() or QApplication([])


class LogoutTests(unittest.TestCase):
    def setUp(self):
        self.runner = Mock(return_value=subprocess.CompletedProcess([], 0, 'ok\n', ''))
        self.window = logout.LogoutDialog(runner=self.runner, exit_sound=lambda parent,done:done())
        self.window.present()
        QTest.qWait(10)

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        QT.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def test_opening_or_repeating_the_shortcut_never_logs_out(self):
        self.window.logout.setFocus()
        self.window.present()
        QTest.keyClick(self.window, Qt.Key.Key_M, Qt.KeyboardModifier.MetaModifier)
        self.assertTrue(self.window.isVisible())
        self.assertTrue(self.window.cancel.hasFocus())
        self.runner.assert_not_called()

    def test_enter_uses_cancel_by_default(self):
        self.assertTrue(self.window.cancel.isDefault())
        self.assertFalse(self.window.logout.autoDefault())
        QTest.keyClick(self.window.cancel, Qt.Key.Key_Return)
        self.assertFalse(self.window.isVisible())
        self.runner.assert_not_called()

    def test_escape_cancels(self):
        QTest.keyClick(self.window, Qt.Key.Key_Escape)
        self.assertFalse(self.window.isVisible())
        self.runner.assert_not_called()

    def test_cancel_and_close_button_leave_the_session_running(self):
        for control in (self.window.cancel, self.window.close_control):
            self.window.present()
            QTest.mouseClick(control, Qt.MouseButton.LeftButton)
            self.assertFalse(self.window.isVisible())
            self.runner.assert_not_called()

    def test_window_manager_close_leaves_the_session_running(self):
        self.window.close()
        self.assertFalse(self.window.isVisible())
        self.runner.assert_not_called()

    def test_only_explicit_logout_dispatches_once(self):
        QTest.mouseClick(self.window.logout, Qt.MouseButton.LeftButton)
        self.window.confirm_logout()
        self.runner.assert_called_once_with(['hyprctl', 'dispatch', 'exit'],
                                            capture_output=True, text=True, timeout=4)
        self.assertEqual(self.window.result(), QDialog.DialogCode.Accepted)
        self.assertFalse(self.window.isVisible())

    def test_logout_waits_for_music_and_cannot_be_submitted_twice(self):
        pending=[]
        self.window.exit_sound=lambda parent,done:pending.append(done)
        self.window.confirm_logout();self.window.confirm_logout()
        self.assertEqual(len(pending),1);self.runner.assert_not_called()
        self.assertFalse(self.window.cancel.isEnabled())
        pending[0]();self.runner.assert_called_once()

    def test_failure_keeps_dialog_open_and_can_be_cancelled(self):
        self.runner.return_value = subprocess.CompletedProcess([], 1, '', 'Session unavailable')
        QTest.mouseClick(self.window.logout, Qt.MouseButton.LeftButton)
        self.assertTrue(self.window.isVisible())
        self.assertIn('Session unavailable', self.window.error.text())
        self.assertTrue(self.window.cancel.hasFocus())
        QTest.keyClick(self.window.cancel, Qt.Key.Key_Return)
        self.assertFalse(self.window.isVisible())
        self.runner.assert_called_once()

    def test_missing_command_and_timeout_do_not_close_or_retry(self):
        for error in (FileNotFoundError('hyprctl unavailable'), subprocess.TimeoutExpired('hyprctl', 4)):
            self.runner.reset_mock()
            self.runner.side_effect = error
            QTest.mouseClick(self.window.logout, Qt.MouseButton.LeftButton)
            self.assertTrue(self.window.isVisible())
            self.assertTrue(self.window.logout.isEnabled())
            self.assertFalse(self.window.submitted)
            self.runner.assert_called_once()

    def test_reset_defaults_keeps_the_confirmation_binding(self):
        records = []
        for path in (logout.ROOT / 'keybindings.conf', logout.ROOT / 'control_center/keybindings-defaults.conf'):
            bindings = keys.parse(path.read_text())
            target = next(b for b in bindings if keys.trigger(b, {'mainMod': 'SUPER'}) ==
                          (('SUPER',), 'm', False, 'reset'))
            self.assertEqual(target.dispatcher, 'exec')
            self.assertTrue(target.args.endswith('/scripts/logout.sh'))
            self.assertEqual(target.category, 'System')
            records.append(target)
        self.assertEqual(*records)


class LanguageLogoutTests(unittest.TestCase):
    def setUp(self):
        config = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, {'XDG_CONFIG_HOME': config}))
        self.enterContext(patch.object(fusion_language, '_active', 'en_US'))
        self.runner = Mock(return_value=subprocess.CompletedProcess([], 0, 'ok\n', ''))
        self.enterContext(patch.object(language_page, 'LogoutDialog',
            partial(logout.LogoutDialog, runner=self.runner, exit_sound=lambda parent, done: done())))
        self.page = language_page.LanguagePage()
        self.page.show()
        self.addCleanup(self.page.close)

    def apply(self, code):
        self.page.buttons[code].click()
        self.page.apply.click()
        dialog = QT.activeModalWidget()
        self.assertIsInstance(dialog, logout.LogoutDialog)
        self.assertIs(dialog.parentWidget(), self.page)
        self.assertEqual(fusion_language.saved_language(), code)
        self.runner.assert_not_called()
        return dialog

    def test_later_escape_and_close_keep_the_choice_and_session(self):
        for dismiss in (lambda d: d.cancel.click(), lambda d: QTest.keyClick(d, Qt.Key.Key_Escape),
                        lambda d: d.close(), lambda d: QTest.keyClick(d.cancel, Qt.Key.Key_Return)):
            with self.subTest(dismiss=dismiss):
                dialog = self.apply('pt_BR')
                self.assertEqual(dialog.findChild(QLabel, 'title').text(), 'Sair agora para aplicar o novo idioma?')
                self.assertEqual(dialog.logout.text(), 'Sair agora')
                self.assertEqual(dialog.cancel.text(), 'Sair depois')
                self.assertTrue(dialog.cancel.isDefault())
                dismiss(dialog)
                self.assertIsNone(QT.activeModalWidget())
                self.assertEqual(fusion_language.saved_language(), 'pt_BR')
                self.runner.assert_not_called()

    def test_new_languages_offer_an_explicit_logout_choice(self):
        for code, now, later in [('es_ES', 'Cerrar sesión ahora', 'Cerrar sesión más tarde'),
                                 ('de_DE', 'Jetzt abmelden', 'Später abmelden'),
                                 ('zh_CN', '立即注销', '稍后注销'), ('zh_TW', '立即登出', '稍後登出'),
                                 ('yue_HK', '而家登出', '稍後登出'),
                                 ('hi_IN', 'अभी लॉग आउट करें', 'बाद में लॉग आउट करें'),
                                 ('fr_FR', 'Se déconnecter maintenant', 'Se déconnecter plus tard'),
                                 ('ar_SA', 'تسجيل الخروج الآن', 'تسجيل الخروج لاحقًا'),
                                 ('bn_BD', 'এখনই লগ আউট করুন', 'পরে লগ আউট করুন'),
                                 ('id_ID', 'Keluar sekarang', 'Keluar nanti'),
                                 ('ur_PK', 'ابھی سائن آؤٹ کریں', 'بعد میں سائن آؤٹ کریں'),
                                 ('th_TH', 'ออกจากระบบตอนนี้', 'ออกจากระบบภายหลัง'),
                                 ('ja_JP', '今すぐログアウト', '後でログアウト'),
                                 ('ru_RU', 'Выйти сейчас', 'Выйти позже'),
                                 ('ko_KR', '지금 로그아웃', '나중에 로그아웃'),
                                 ('it_IT', 'Esci adesso', 'Esci più tardi')]:
            with self.subTest(code=code):
                dialog = self.apply(code)
                self.assertEqual((dialog.logout.text(), dialog.cancel.text()), (now, later))
                self.assertTrue(dialog.cancel.isDefault())
                dialog.cancel.click()
                self.assertEqual(fusion_language.saved_language(), code)
                self.runner.assert_not_called()

    def test_now_dispatches_once_after_saving(self):
        dialog = self.apply('en_US')
        self.assertEqual((dialog.logout.text(), dialog.cancel.text()), ('Log out now', 'Log out later'))
        QTest.mouseClick(dialog.logout, Qt.MouseButton.LeftButton)
        dialog.confirm_logout()
        self.runner.assert_called_once_with(['hyprctl', 'dispatch', 'exit'], capture_output=True,
                                            text=True, timeout=4)

    def test_save_failure_keeps_the_session_without_prompting(self):
        with patch.object(language_page, 'save_language', side_effect=OSError('read only')):
            self.page.apply.click()
        self.assertIn('read only', self.page.status.text())
        self.assertIsNone(QT.activeModalWidget())
        self.runner.assert_not_called()


if __name__ == '__main__':
    unittest.main()
