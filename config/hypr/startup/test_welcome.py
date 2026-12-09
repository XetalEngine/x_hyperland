import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import unquote, urlsplit

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PyQt6.QtWidgets import QApplication, QPushButton
import welcome


class WelcomeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        env = patch.dict(os.environ, XETAL_HYPR_ROOT=temporary.name)
        env.start()
        self.addCleanup(env.stop)
        self.window = welcome.Welcome()
        self.addCleanup(self.window.close)

    def test_topic_buttons_open_distinct_local_pages_and_real_settings_routes(self):
        with patch.object(self.window, 'start') as run:
            for topic, args in {
                    'displays': ('control-center.sh', '--tab', 'refresh-rate'),
                    'window-modes': ('window_settings.py', '--workspace-mode'),
                    'minimize': ('control-center.sh', '--tab', 'theme', '--theme-section', 'minimize'),
                    'cube': ('control-center.sh', '--tab', 'theme', '--theme-section', 'cube')}.items():
                self.window.findChild(QPushButton, topic+'-guide').click()
                command, url = run.call_args.args[0]
                self.assertEqual(command, 'xdg-open')
                path = Path(unquote(urlsplit(url).path))
                self.assertTrue(path.is_file())
                self.assertEqual(path.parent.name, 'first-steps')
                self.assertEqual(path.name.split('.')[0], topic)
                self.window.findChild(QPushButton, topic+'-settings').click()
                argv = [Path(s).name for s in run.call_args.args[0]]
                self.assertEqual(tuple(argv[-len(args):]), args)
            self.window.findChild(QPushButton, 'tour').click()
            self.assertEqual(urlsplit(run.call_args.args[0][1]).fragment, 'home')
            for title, url in welcome.SUPPORT.items():
                next(b for b in self.window.findChildren(QPushButton) if b.text()==welcome.tr(title)).click()
                self.assertEqual(run.call_args.args[0], ['xdg-open', url])

    def test_login_checkbox_persists_on_close_and_recovers_from_write_errors(self):
        self.assertTrue(self.window.login.isChecked())
        self.window.login.click()
        self.assertFalse(welcome.login_settings.enabled())
        self.window.close()
        reopened = welcome.Welcome()
        self.addCleanup(reopened.close)
        self.assertFalse(reopened.login.isChecked())
        with patch.object(welcome.login_settings, 'save', side_effect=OSError('read only')):
            reopened.login.click()
        self.assertFalse(reopened.login.isChecked())
        self.assertEqual(reopened.error.text(), 'read only')
