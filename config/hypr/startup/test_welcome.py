import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.parse import unquote, urlsplit

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PyQt6.QtCore import QPoint, QRect, QSize
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QApplication, QPushButton, QScrollArea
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

    def show_on_screen(self, width, height):
        self.addCleanup(self.app.setFont, self.app.font())
        self.addCleanup(self.app.setStyleSheet, self.app.styleSheet())
        self.app.setFont(QFont('Inter', 10))
        self.app.setStyleSheet(welcome.theme.stylesheet(welcome.STYLE, 'dark', 'ghostspectre'))
        screen = Mock()
        screen.availableGeometry.return_value = QRect(0, 0, width, height)
        with patch.object(welcome, 'tr', str):
            window = welcome.Welcome(screen)
        self.addCleanup(window.close)
        window.show()
        self.app.processEvents()
        return window

    def test_default_size_shows_all_guides_and_help(self):
        window = self.show_on_screen(1920, 1042)
        self.assertEqual(window.size(), QSize(701, 832))
        area = window.findChild(QScrollArea)
        self.assertEqual(area.verticalScrollBar().maximum(), 0)
        viewport = area.viewport()
        for button in area.findChildren(QPushButton):
            bounds = QRect(button.mapTo(viewport, QPoint()), button.size())
            self.assertTrue(viewport.rect().contains(bounds), button.text())

    def test_short_display_keeps_the_footer_visible_and_help_reachable(self):
        window = self.show_on_screen(640, 480)
        self.assertLessEqual(window.width(), 640)
        self.assertLessEqual(window.height(), 480)
        self.assertTrue(window.rect().contains(window.login.geometry()))
        area = window.findChild(QScrollArea)
        scroll = area.verticalScrollBar()
        self.assertGreater(scroll.maximum(), 0)
        scroll.setValue(scroll.maximum())
        for button in (window.help_row.itemAt(i).widget() for i in (1, 2)):
            bounds = QRect(button.mapTo(area.viewport(), QPoint()), button.size())
            self.assertTrue(area.viewport().rect().contains(bounds), button.text())

    def test_topic_buttons_open_distinct_local_pages_and_real_settings_routes(self):
        self.assertEqual(next(iter(welcome.TOPICS)), 'fusion-files')
        with patch.object(self.window, 'start') as run:
            for topic, args in {
                    'fusion-files': ('files.sh', '--this-pc'),
                    'start-menu': ('launcher.sh',),
                    'media-download': ('media-download.sh',),
                    'wallpapers-themes': ('wallpaper-browser.sh',),
                    'control-panel': ('control-panel.sh',),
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

    def test_long_action_buttons_fit_a_narrow_window(self):
        self.window.resize(360, 520)
        self.window.show()
        self.app.processEvents()
        area = self.window.findChild(QScrollArea)
        for topic in welcome.TOPICS:
            button = self.window.findChild(QPushButton, topic+'-settings')
            area.ensureWidgetVisible(button, 0, 0)
            self.app.processEvents()
            left = button.mapTo(area.viewport(), QPoint()).x()
            self.assertGreaterEqual(left, 0, topic)
            self.assertLessEqual(left + button.width(), area.viewport().width(), topic)
        self.assertTrue(self.window.login.isVisible())
