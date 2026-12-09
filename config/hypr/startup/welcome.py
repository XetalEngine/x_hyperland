#!/usr/bin/env python3
"""The first-login Welcome window and its desktop entry points."""
import os
from pathlib import Path
import subprocess
import sys

from PyQt6.QtCore import QEvent, Qt, QSignalBlocker
from PyQt6.QtGui import QIcon, QKeySequence, QShortcut
from PyQt6.QtWidgets import (QApplication, QBoxLayout, QCheckBox, QFrame, QGridLayout, QHBoxLayout,
                             QLabel, QPushButton, QScrollArea, QStyle, QVBoxLayout, QWidget)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT/'theme'))
from language.fusion_language import tr
from startup import login_settings
from tour.launch import guide_url
import runtime as theme

TOPICS = {
    'fusion-files': ('Fusion Files', 'This PC · Network · Preview · 7-Zip', 'system-file-manager',
                     QStyle.StandardPixmap.SP_DirOpenIcon, 'Open Fusion Files',
                     [ROOT/'scripts/files.sh', '--this-pc']),
    'start-menu': ('Know your Start menu', 'Find and launch your apps', 'start-here',
                   QStyle.StandardPixmap.SP_DesktopIcon, 'Open Apps', [ROOT/'scripts/launcher.sh']),
    'displays': ('Refresh rate', 'Choose a refresh rate for a connected display', 'video-display',
                 QStyle.StandardPixmap.SP_ComputerIcon, 'Open Settings', [ROOT/'scripts/control-center.sh', '--tab', 'refresh-rate']),
    'window-modes': ('Window mode', 'KDE · Individual · Force tiling · Force floating', 'preferences-system-windows',
                     QStyle.StandardPixmap.SP_TitleBarNormalButton, 'Open Settings',
                     [sys.executable, ROOT/'effects/window_close/window_settings.py', '--workspace-mode']),
    'minimize': ('Choose your minimize style', 'Animated dock · Inside Waybar · Classic edge stack', 'user-desktop',
                 QStyle.StandardPixmap.SP_DesktopIcon, 'Open Settings',
                 [ROOT/'scripts/control-center.sh', '--tab', 'theme', '--theme-section', 'minimize']),
    'cube': ('Turn the desktop cube', 'Ctrl + Alt + left mouse drag', 'preferences-desktop-virtual',
             QStyle.StandardPixmap.SP_DesktopIcon, 'Open Settings',
             [ROOT/'scripts/control-center.sh', '--tab', 'theme', '--theme-section', 'cube']),
    'media-download': ('YouTube MP3 / MP4', 'Highlight a YouTube URL, then press Super + Ctrl + P.', 'multimedia-player',
                       QStyle.StandardPixmap.SP_MediaPlay, 'Open downloader', [ROOT/'scripts/media-download.sh']),
    'wallpapers-themes': ('Theme & wallpaper', 'Wallpaper selector and theme presets', 'preferences-desktop-wallpaper',
                          QStyle.StandardPixmap.SP_DesktopIcon, 'Choose wallpaper', [ROOT/'scripts/wallpaper-browser.sh']),
    'control-panel': ('Control Panel', 'System ISO · Ventoy USB · ISO Burner', 'preferences-system',
                      QStyle.StandardPixmap.SP_ComputerIcon, 'Open Control Panel', [ROOT/'scripts/control-panel.sh']),
}
SUPPORT = {'Download Echo': 'https://www.xetal.net/community/site/?p=echo#download',
           'Download Discord': 'https://discord.com/download'}

STYLE = """
QWidget#fusionWelcome { background: palette(window); color: palette(window-text); }
QFrame#welcomeCard, QFrame#topic { background: palette(alternate-base); border: 1px solid palette(midlight); border-radius: 12px; }
QFrame#welcomeCard { border-left: 3px solid palette(highlight); }
QFrame#filesTopic { background: palette(alternate-base); border: 2px solid palette(highlight); border-radius: 12px; }
QLabel { background: transparent; }
QLabel#headline { font-size: 25px; font-weight: 700; }
QLabel#topicName { font-weight: 650; font-size: 15px; }
QLabel#muted { color: palette(placeholder-text); }
QLabel#topicIcon { background: palette(base); border-radius: 8px; }
QPushButton { padding: 6px 12px; min-height: 19px; }
QPushButton#tour { font-weight: 650; background: palette(highlight); color: palette(highlighted-text); border-radius: 7px; }
QScrollArea#topics, QWidget#sheet { border: none; background: transparent; }
"""


class WelcomeHeader(QFrame):
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.window().windowHandle().startSystemMove():
            event.accept()
        else:
            super().mousePressEvent(event)


def label(value, name=''):
    item = QLabel(tr(value))
    item.setObjectName(name)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setWordWrap(True)
    return item


class Welcome(QWidget):
    def __init__(self, screen=None):
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setObjectName('fusionWelcome')
        self.setWindowTitle(tr('Welcome to Hyper Fusion'))
        self.setWindowIcon(QIcon(str(ROOT/'tour/mark.svg')))
        frame = QVBoxLayout(self)
        frame.setContentsMargins(16, 16, 16, 12)
        frame.setSpacing(10)
        area = QScrollArea()
        area.setObjectName('topics')
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        sheet = QWidget()
        sheet.setObjectName('sheet')
        body = QVBoxLayout(sheet)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(8)

        header = WelcomeHeader()
        header.setObjectName('welcomeCard')
        hero = QGridLayout(header)
        hero.setContentsMargins(16, 13, 14, 14)
        hero.setHorizontalSpacing(12)
        hero.addWidget(label('Welcome to Hyper Fusion', 'muted'), 0, 0)
        hero.addWidget(label('Make yourself at home.', 'headline'), 1, 0)
        hero.setColumnStretch(0, 1)
        self.tour_button = self.action('Take the full tour', lambda: self.open_guide('home'), 'tour')
        self.hero = hero
        hero.addWidget(self.tour_button, 0, 1, 2, 1)
        body.addWidget(header)

        self.topic_rows = []
        for key, (title, detail, icon_name, fallback, action_label, command) in TOPICS.items():
            card = QFrame()
            card.setObjectName('filesTopic' if key == 'fusion-files' else 'topic')
            grid = QGridLayout(card)
            grid.setContentsMargins(12, 10, 12, 10)
            grid.setHorizontalSpacing(11)
            grid.setVerticalSpacing(2)
            icon = QLabel()
            icon.setObjectName('topicIcon')
            icon.setFixedSize(38, 38)
            icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon.setPixmap(QIcon.fromTheme(icon_name, self.style().standardIcon(fallback)).pixmap(24, 24))
            grid.addWidget(icon, 0, 0, 2, 1)
            grid.addWidget(label(title, 'topicName'), 0, 1)
            grid.addWidget(label(detail, 'muted'), 1, 1)
            grid.setColumnStretch(1, 1)
            guide = self.action('Read guide', lambda checked=False, k=key: self.open_guide(k), key+'-guide')
            settings = self.action(action_label, lambda checked=False, cmd=command: self.start(cmd), key+'-settings')
            actions = QWidget()
            buttons = QHBoxLayout(actions)
            buttons.setContentsMargins(0, 0, 0, 0)
            buttons.setSpacing(6)
            for button in (guide, settings):
                button.setAccessibleName(tr(title)+' — '+button.text())
                buttons.addWidget(button)
            grid.addWidget(actions, 0, 2, 2, 1)
            self.topic_rows.append((grid, actions))
            body.addWidget(card)

        help_row = QHBoxLayout()
        help_row.setContentsMargins(4, 4, 4, 2)
        help_row.addWidget(label('Need help? Message xetal.', 'topicName'), 1)
        for title, url in SUPPORT.items():
            help_row.addWidget(self.action(title, lambda checked=False, u=url: self.start(['xdg-open', u])))
        body.addLayout(help_row)
        body.addStretch()
        area.setWidget(sheet)
        frame.addWidget(area, 1)
        self.error = label('')
        self.error.setAccessibleName(tr('Error'))
        self.error.hide()
        frame.addWidget(self.error)
        footer = QHBoxLayout()
        self.login = QCheckBox(tr('Show this at login'))
        self.sync_login()
        self.login.toggled.connect(self.save_login)
        footer.addWidget(self.login)
        footer.addStretch()
        footer.addWidget(self.action('Close', self.close))
        frame.addLayout(footer)
        self.help_row = help_row
        self.compact_layout = None
        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, activated=self.close)
        # Leave room for the floating window border at the edges of the screen.
        available = (screen or self.screen()).availableGeometry().adjusted(4, 4, -4, -4)
        self.ensurePolished()
        margins = frame.contentsMargins()
        scroll_border = 2 * area.frameWidth()
        horizontal_padding = margins.left() + margins.right() + scroll_border
        width = min(max(701, sheet.sizeHint().width() + horizontal_padding), 820, available.width())
        self.reflow(width)
        # Qt can reserve scrollbar width during its first layout pass, wrapping longer labels.
        viewport_width = width - horizontal_padding - area.verticalScrollBar().sizeHint().width()
        content_height = body.heightForWidth(viewport_width)
        height = (margins.top() + content_height + scroll_border + frame.spacing()
                  + footer.sizeHint().height() + margins.bottom())
        self.resize(width, min(max(832, height), available.height()))

    def reflow(self, width):
        narrow = width < 570
        stack_buttons = width < 480
        if self.compact_layout == (narrow, stack_buttons):
            return
        self.compact_layout = (narrow, stack_buttons)
        self.hero.removeWidget(self.tour_button)
        if narrow:
            self.hero.addWidget(self.tour_button, 2, 0, 1, 2)
        else:
            self.hero.addWidget(self.tour_button, 0, 1, 2, 1)
        for grid, actions in self.topic_rows:
            grid.removeWidget(actions)
            actions.layout().setDirection(QBoxLayout.Direction.TopToBottom if stack_buttons else QBoxLayout.Direction.LeftToRight)
            if narrow:
                grid.addWidget(actions, 2, 0, 1, 2)
            else:
                grid.addWidget(actions, 0, 2, 2, 1)
        self.help_row.setDirection(QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.reflow(event.size().width())

    def action(self, title, callback, name=''):
        button = QPushButton(tr(title))
        button.setObjectName(name)
        button.clicked.connect(callback)
        return button

    def start(self, command):
        try:
            subprocess.Popen(command, env=theme.environment(), stdin=subprocess.DEVNULL, start_new_session=True)
            self.error.hide()
        except OSError as exc:
            self.error.setText(str(exc))
            self.error.show()

    def open_guide(self, topic):
        try:
            self.start(['xdg-open', guide_url(topic)])
        except OSError as exc:
            self.error.setText(str(exc))
            self.error.show()

    def sync_login(self):
        try:
            with QSignalBlocker(self.login):
                self.login.setChecked(login_settings.enabled())
            self.login.setEnabled(True)
        except (OSError, ValueError) as exc:
            self.login.setEnabled(False)
            self.error.setText(str(exc))
            self.error.show()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange and self.isActiveWindow() and hasattr(self, 'login'):
            self.sync_login()

    def save_login(self, enabled):
        try:
            login_settings.save(enabled)
            self.error.hide()
        except (ValueError, OSError) as exc:
            with QSignalBlocker(self.login):
                self.login.setChecked(not enabled)
            self.error.setText(str(exc))
            self.error.show()


def main():
    os.environ.update(theme.environment())
    app = QApplication(sys.argv[:1])
    app.setDesktopFileName('fusion-welcome')
    theme.install(app, STYLE)
    # The launcher passes the compositor output so sizing also works with
    # mixed scales when Qt's primaryScreen differs from Fusion's preference.
    screen = next((s for s in app.screens() if s.name() in sys.argv[1:2]), app.primaryScreen())
    window = Welcome(screen)
    window.setScreen(screen)
    window.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
