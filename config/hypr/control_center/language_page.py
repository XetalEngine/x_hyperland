"""Desktop display language, saved for the current account."""
from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (QButtonGroup, QHBoxLayout, QLabel, QPushButton,
                             QFrame, QRadioButton, QScrollArea, QVBoxLayout, QWidget)
from language.fusion_language import DIRECTORY, LANGUAGES, current_language, save_language, tr
from logout import LogoutDialog


class LanguagePage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        heading = QLabel(tr('Display language'))
        heading.setObjectName('brand')
        layout.addWidget(heading)
        hint = QLabel(tr('Choose the language for this account. Sign in again to apply it across the desktop.'))
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.choices = QButtonGroup(self)
        self.buttons = {}
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        options = QWidget()
        choices = QVBoxLayout(options)
        choices.setContentsMargins(0, 0, 0, 0)
        selected = current_language()
        for code, info in LANGUAGES.items():
            choice = QRadioButton(info['name'])
            choice.setIcon(QIcon(str(DIRECTORY / 'flags' / info['flag'])))
            choice.setIconSize(QSize(36, 24))
            self.choices.addButton(choice)
            self.buttons[code] = choice
            if 'font' in info:
                choice.setStyleSheet(f'font-family: "{info["font"]}";')
            choice.setChecked(code == selected)
            choices.addWidget(choice)
        choices.addStretch()
        scroll.setWidget(options)
        layout.addWidget(scroll, 1)
        row = QHBoxLayout()
        self.apply = QPushButton(tr('Apply language'))
        self.apply.setObjectName('primary')
        self.apply.clicked.connect(self.save)
        self.status = QLabel()
        self.status.setWordWrap(True)
        row.addWidget(self.apply)
        row.addWidget(self.status, 1)
        layout.addLayout(row)

    def save(self):
        code = next(key for key, button in self.buttons.items() if button.isChecked())
        try:
            save_language(code)
        except OSError as error:
            self.status.setText(tr('Could not save the language.') + ' ' + str(error))
            return
        self.status.setText(tr('Language saved. Sign in again to use it throughout the desktop.', code=code))
        prompt = LogoutDialog(parent=self, language=code)
        prompt.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        prompt.open()
