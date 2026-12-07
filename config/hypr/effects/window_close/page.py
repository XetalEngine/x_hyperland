"""Hotkeys dialog; changing the gesture never rewrites keybindings.conf."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from language.fusion_language import tr as tr_ui
from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QFormLayout, QLabel, QCheckBox,
                            QComboBox, QSpinBox, QDialogButtonBox, QTabWidget, QWidget)
from . import model, controller
from .drag_page import DragSettings
from window_rules.page import RulesPage


class Apply(QThread):
    finishedApply = pyqtSignal(object, str)
    def __init__(self, values, token, parent):
        super().__init__(parent); self.values, self.token = values, token
    def run(self):
        try: self.finishedApply.emit(controller.save(self.values, self.token), '')
        except Exception as error: self.finishedApply.emit(None, str(error))


class Dialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr_ui('Window controls')); self.setMinimumSize(760, 650)
        self.values, self.token = model.load(); self.worker = None
        outer=QVBoxLayout(self);self.tabs=QTabWidget();outer.addWidget(self.tabs)
        controls=QWidget();self.tabs.addTab(controls,tr_ui('Controls'))
        self.rule_page=RulesPage(self);self.tabs.addTab(self.rule_page,tr_ui('Window Rules'))
        layout = QVBoxLayout(controls); layout.setContentsMargins(24,24,24,24); layout.setSpacing(16)
        title = QLabel(tr_ui('Your window controls, one key away'))
        title.setStyleSheet('font-size: 19px; font-weight: 700;'); layout.addWidget(title)
        hint = QLabel(tr_ui('Hold the modifier over a window to tile, minimize, maximize or restore, and close. '
                      'Tile places it alongside the other tiled windows and adjusts the layout. '
                      'Restore turns a tiled window into a floating window at its remembered size, '
                      'fitted to the current screen. Hold Super and click the gear to choose always-on, '
                      'nearby, or hidden controls, size and position for that window or app.'))
        hint.setWordWrap(True); layout.addWidget(hint)
        self.enabled = QCheckBox(tr_ui('Show window buttons')); self.enabled.setChecked(self.values['enabled'])
        layout.addWidget(self.enabled)
        form = QFormLayout(); form.setSpacing(12)
        self.modifier = QComboBox(); self.modifier.addItems(['SUPER', 'ALT', 'SUPER+SHIFT'])
        self.modifier.setCurrentText(self.values['modifier']); form.addRow(tr_ui('Hold to show'), self.modifier)
        self.size = QSpinBox(); self.size.setRange(10,64); self.size.setSuffix(' px'); self.size.setValue(self.values['size'])
        form.addRow(tr_ui('Button size'), self.size)
        self.inset = QSpinBox(); self.inset.setRange(4,32); self.inset.setSuffix(' px'); self.inset.setValue(self.values['inset'])
        form.addRow(tr_ui('Distance from the corner'), self.inset); layout.addLayout(form)
        self.pulse = QCheckBox(tr_ui('Pulse gently in the theme accent')); self.pulse.setChecked(self.values['pulse'])
        layout.addWidget(self.pulse)
        layout.addWidget(DragSettings(self))
        self.status = QLabel(''); self.status.setWordWrap(True); layout.addWidget(self.status)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Apply | QDialogButtonBox.StandardButton.Close)
        self.buttons.button(QDialogButtonBox.StandardButton.Apply).clicked.connect(self.apply)
        self.buttons.rejected.connect(self.reject); layout.addWidget(self.buttons)

    def apply(self):
        self.buttons.setEnabled(False); self.status.setText(tr_ui('Applying…'))
        values = dict(enabled=self.enabled.isChecked(), modifier=self.modifier.currentText(),
                      size=self.size.value(), inset=self.inset.value(), pulse=self.pulse.isChecked())
        self.worker = Apply(values, self.token, self)
        self.worker.finishedApply.connect(self.applied); self.worker.start()

    def applied(self, result, error):
        self.buttons.setEnabled(True)
        if error: self.status.setText(error+tr_ui(' Close and reopen to reload the saved settings.'))
        else:
            self.values, self.token = result; self.status.setText(tr_ui('Applied to this session and future logins.'))

    def reject(self):
        if self.worker and self.worker.isRunning(): return
        if not self.rule_page.can_close(): return
        super().reject()

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning(): event.ignore()
        elif not self.rule_page.can_close(): event.ignore()
        else: event.accept()
