"""Shared device cards and labeled sliders for native Settings pages."""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (QWidget, QFrame, QLabel, QSlider, QVBoxLayout,
                            QHBoxLayout, QFormLayout, QSizePolicy)


def caption(value, name='muted'):
    label = QLabel(value)
    label.setObjectName(name)
    label.setWordWrap(True)
    label.setTextFormat(Qt.TextFormat.PlainText)
    return label


class SettingsCard(QFrame):
    def __init__(self, title, description, icon_name, parent=None):
        super().__init__(parent)
        self.setObjectName('settingsDeviceCard')
        self.setStyleSheet('''
            QFrame#settingsDeviceCard {background:palette(alternate-base); border:1px solid palette(mid); border-radius:12px;}
            QFrame#settingsDeviceCard QLabel {background:transparent; border:none;}
            QLabel#deviceCardTitle {font-size:16px; font-weight:600; background:transparent; border:none;}
            QLabel#deviceCardIcon {background:transparent; border:none;}
        ''')
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(20, 18, 20, 18)
        self.body.setSpacing(14)
        header = QHBoxLayout()
        header.setSpacing(14)
        self.icon_label = QLabel()
        self.icon_label.setObjectName('deviceCardIcon')
        self.icon_label.setFixedSize(46, 46)
        self.icon_name = icon_name
        self.refresh_icon()
        header.addWidget(self.icon_label, 0, Qt.AlignmentFlag.AlignTop)
        titles = QVBoxLayout()
        titles.setSpacing(4)
        titles.addWidget(caption(title, 'deviceCardTitle'))
        titles.addWidget(caption(description))
        header.addLayout(titles, 1)
        self.body.addLayout(header)
        self.form = QFormLayout()
        self.form.setHorizontalSpacing(24)
        self.form.setVerticalSpacing(14)
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.body.addLayout(self.form)

    def refresh_icon(self):
        self.icon_label.setPixmap(QIcon.fromTheme(self.icon_name, QIcon.fromTheme('preferences-system')).pixmap(42, 42))

    def showEvent(self, event):
        self.refresh_icon()
        super().showEvent(event)


class ValueSlider(QWidget):
    """A slider with units and endpoint hints; integer ticks preserve decimals."""
    valueChanged = pyqtSignal(object)

    def __init__(self, minimum, maximum, *, step=1, decimals=0, suffix='',
                 lower='', upper='', accessible_name='', parent=None):
        super().__init__(parent)
        self.scale = 10 ** decimals
        self.decimals = decimals
        self.suffix = suffix
        self.setObjectName('settingsValueSlider')
        self.setStyleSheet('QWidget#settingsValueSlider, QWidget#settingsValueSlider QLabel, QWidget#settingsValueSlider QSlider {background:transparent;}')
        self.setMinimumWidth(240)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        row = QHBoxLayout()
        row.setSpacing(14)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(round(minimum*self.scale), round(maximum*self.scale))
        self.slider.setSingleStep(max(1, round(step*self.scale)))
        self.slider.setPageStep(max(self.slider.singleStep(), (self.slider.maximum()-self.slider.minimum())//10))
        self.slider.setAccessibleName(accessible_name)
        self.slider.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.slider.valueChanged.connect(self.changed)
        row.addWidget(self.slider, 1)
        self.readout = QLabel()
        self.readout.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.readout.setMinimumWidth(88)
        row.addWidget(self.readout)
        layout.addLayout(row)
        endpoints = QHBoxLayout()
        endpoints.addWidget(caption(lower))
        endpoints.addStretch()
        endpoints.addWidget(caption(upper))
        endpoints.setContentsMargins(0, 0, 102, 0)
        layout.addLayout(endpoints)
        self.changed()

    def value(self):
        return self.slider.value() if not self.decimals else self.slider.value()/self.scale

    def setValue(self, value):
        self.slider.setValue(round(value*self.scale))

    def changed(self, *_):
        value = self.value()
        self.readout.setText((f'{value:.{self.decimals}f}' if self.decimals else str(value))+self.suffix)
        self.slider.setAccessibleDescription(self.readout.text())
        self.valueChanged.emit(value)
