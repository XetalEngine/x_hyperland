"""Minimize controls under Theme → Window effects."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from language.fusion_language import tr as tr_ui
from theme.live_edits import LiveSettingsPage
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QIcon, QPixmap
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel,
                            QCheckBox, QSpinBox, QComboBox, QPushButton, QMessageBox, QDialog,
                            QColorDialog, QGroupBox, QTabWidget)
from . import model, controller
from .gallery import DesignList, PreviewDetails, PreviewPanel


class MinimizePage(LiveSettingsPage):
    def __init__(self, async_run):
        super().__init__()
        self.async_run = async_run
        self.busy = self.dirty = self.loading = False
        self.previews = []
        error = ''
        try:
            self.baseline, self.token = model.load()
        except (OSError, ValueError) as exc:
            self.baseline, self.token = dict(model.DEFAULTS), None
            error = f'Cannot read Minimize settings: {exc}. Repair effects/minimize/settings.conf, then Reload.'
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        heading = QHBoxLayout()
        title = QLabel(tr_ui('Minimize')); title.setObjectName('brand'); heading.addWidget(title)
        heading.addStretch()
        self.enabled = QCheckBox(tr_ui('Enable minimizing')); heading.addWidget(self.enabled)
        root.addLayout(heading)
        description = QLabel(tr_ui('Super + Z minimizes a window. Click its icon to restore it. '
                             'Choose a desktop dock, keep apps inside Waybar, or use the classic edge stack.'))
        description.setWordWrap(True); description.setObjectName('muted'); root.addWidget(description)
        workspace = QHBoxLayout(); workspace.setSpacing(14)
        self.dock_style = DesignList(); workspace.addWidget(self.dock_style)
        self.dock_preview = PreviewPanel()
        self.controls = controls = QTabWidget(); controls.setMinimumWidth(330)
        general = QGroupBox(tr_ui('Minimizer')); self.general_form = form = QFormLayout(general); form.setSpacing(12)
        self.presentation = QComboBox()
        for value,title in model.PRESENTATIONS.items():self.presentation.addItem(tr_ui(title),value)
        presentation_row = QHBoxLayout()
        presentation_row.addWidget(QLabel(tr_ui('Dock location')))
        presentation_row.addWidget(self.presentation, 1)
        root.addLayout(presentation_row)
        self.waybar_text = QCheckBox(tr_ui('Show window titles beside icons'))
        form.addRow(self.waybar_text)
        self.waybar_note = QLabel(tr_ui('Open apps stay in Waybar. Click an icon to switch to or restore its window. '
                                 'No effect keeps plain icons; Fireball adds flames to minimized apps. '
                                 'This dock stays visible and follows Waybar’s position and size.'))
        self.waybar_note.setWordWrap(True);self.waybar_note.setObjectName('muted');form.addRow(self.waybar_note)
        self.effect = QComboBox()
        self.effect.addItem(tr_ui('Fireball'), 'fireball')
        self.effect.addItem(tr_ui('No effect'), 'none')
        # self.effect.addItem('Splat', 'splat')  # Parked for a future revision.
        form.addRow(tr_ui('Minimize effect'), self.effect)
        self.edge = QComboBox()
        for value, title in model.EDGES.items(): self.edge.addItem(tr_ui(title), value)
        form.addRow(tr_ui('Screen edge'), self.edge)
        self.order = QComboBox()
        for value, title in model.ORDERS.items(): self.order.addItem(tr_ui(title), value)
        form.addRow(tr_ui('Stack direction'), self.order)
        self.duration = QSpinBox(); self.duration.setRange(*model.RANGES['duration']); self.duration.setSuffix(' ms')
        self.duration.setKeyboardTracking(False); form.addRow(tr_ui('Travel time'), self.duration)
        self.size = QSpinBox(); self.size.setRange(*model.RANGES['size']); self.size.setSuffix(' px')
        self.size.setKeyboardTracking(False); form.addRow(tr_ui('Effect size'), self.size)
        self.speed = QSpinBox(); self.speed.setRange(*model.RANGES['speed']); self.speed.setSuffix('%')
        self.speed.setKeyboardTracking(False); form.addRow(tr_ui('Animation speed'), self.speed)
        self.follow_theme = QCheckBox(tr_ui('Follow the active theme accent')); form.addRow(self.follow_theme)
        self.color = self.baseline['color']
        self.color_button = QPushButton(); self.color_button.clicked.connect(self.choose_color)
        form.addRow(tr_ui('Custom color'), self.color_button)
        controls.addTab(general, tr_ui('Minimizer'))
        self.dock_options = QGroupBox(tr_ui('Animated dock')); dock = QFormLayout(self.dock_options);dock.setSpacing(12)
        self.dock_edge = QComboBox()
        for value,title in model.DOCK_EDGES.items():self.dock_edge.addItem(tr_ui(title),value)
        dock.addRow(tr_ui('Position'),self.dock_edge)
        self.auto_hide = QCheckBox(tr_ui('Automatically hide after use'));dock.addRow(self.auto_hide)
        self.hide_animation=QComboBox()
        for value,title in model.HIDE_ANIMATIONS.items():self.hide_animation.addItem(tr_ui(title),value)
        dock.addRow(tr_ui('Hide animation'),self.hide_animation)
        self.fire_indicator=QCheckBox(tr_ui('Fire indicator'));dock.addRow(self.fire_indicator)
        self.fire_indicator.setToolTip(tr_ui('Keep a low flame along the dock edge while windows are minimized. It disappears when the dock is empty.'))
        self.dock_form=dock
        for key,label,suffix in (('hide_delay','Hide after',' ms'),('dock_duration','Transition and resize time',' ms'),
                                 ('proximity','Edge proximity',' px'),('dock_zoom','Hover zoom','%')):
            field=QSpinBox();field.setRange(*model.RANGES[key]);field.setSuffix(suffix);field.setKeyboardTracking(False)
            setattr(self,key,field);dock.addRow(tr_ui(label),field)
        self.dock_note = QLabel(tr_ui('Each monitor has its own dock. It grows as windows arrive, then slides away or burns away to hide. '
                               'Move near that edge to reveal it; scroll over slots when it fills up. '
                               'Side proximity also works at shared monitor boundaries.'))
        self.dock_note.setWordWrap(True);self.dock_note.setObjectName('muted');dock.addRow(self.dock_note)
        controls.addTab(self.dock_options, tr_ui('Dock behavior'))
        controls.setCurrentWidget(self.dock_options if self.baseline['presentation'] != 'stack' else general)
        for layout in (form, dock):
            layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
            layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
            layout.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        self.details = PreviewDetails(self.dock_preview, controls); workspace.addWidget(self.details, 1)
        root.addLayout(workspace, 1)
        note = QLabel(tr_ui('Your apps stay open. Turning this off restores all minimized windows to their workspaces.'))
        note.setWordWrap(True); note.setObjectName('muted'); root.addWidget(note)
        self.status = QLabel(error or tr_ui('Changes save automatically.'))
        self.status.setWordWrap(True); self.status.setObjectName('muted'); root.addWidget(self.status)
        row = QHBoxLayout()
        self.defaults = QPushButton(tr_ui('Defaults')); self.defaults.clicked.connect(self.use_defaults); row.addWidget(self.defaults)
        self.preview = QPushButton(tr_ui('Try minimizer')); self.preview.clicked.connect(self.show_preview); row.addWidget(self.preview)
        self.restore = QPushButton(tr_ui('Restore all windows')); self.restore.clicked.connect(self.restore_all); row.addWidget(self.restore)
        row.addStretch()
        self.reload = QPushButton(tr_ui('Reload')); self.reload.clicked.connect(lambda: self.refresh(True)); row.addWidget(self.reload)
        self.discard = QPushButton(tr_ui('Discard')); self.discard.clicked.connect(self.reset); row.addWidget(self.discard)
        self.apply = QPushButton(tr_ui('Apply Minimize')); self.apply.setObjectName('primary'); self.apply.clicked.connect(self.save); row.addWidget(self.apply)
        root.addLayout(row)
        self.enabled.toggled.connect(self.edited); self.effect.currentIndexChanged.connect(self.edited)
        self.presentation.currentIndexChanged.connect(self.presentation_changed)
        for field in (self.edge,self.order,self.dock_edge,self.hide_animation):field.currentIndexChanged.connect(self.edited)
        self.dock_style.valueChanged.connect(self.edited)
        for field in (self.duration,self.size,self.speed,self.hide_delay,self.dock_duration,self.proximity,self.dock_zoom):field.valueChanged.connect(self.edited)
        self.follow_theme.toggled.connect(self.edited);self.auto_hide.toggled.connect(self.edited)
        self.fire_indicator.toggled.connect(self.edited)
        self.waybar_text.toggled.connect(self.edited)
        if hasattr(QApplication.instance(), 'hypr_theme'):
            QApplication.instance().hypr_theme.changed.connect(self.desktop_changed)
        self.reset()

    def values(self):
        return model.validate(dict(self.baseline,enabled=self.enabled.isChecked(), effect=self.effect.currentData(),
                                   edge=self.edge.currentData(), order=self.order.currentData(),
                                   presentation=self.presentation.currentData(),dock_edge=self.dock_edge.currentData(),dock_style=self.dock_style.value(),
                                   auto_hide=self.auto_hide.isChecked(),hide_delay=self.hide_delay.value(),dock_duration=self.dock_duration.value(),
                                   hide_animation=self.hide_animation.currentData(),fire_indicator=self.fire_indicator.isChecked(),
                                   waybar_text=self.waybar_text.isChecked(),
                                   proximity=self.proximity.value(),dock_zoom=self.dock_zoom.value(),
                                   duration=self.duration.value(), size=self.size.value(), follow_theme=self.follow_theme.isChecked(),
                                   color=self.color, speed=self.speed.value()))

    def reset(self):
        self.fill(self.baseline)

    def use_defaults(self):
        self.fill(model.defaults(self.presentation.currentData()))

    def presentation_changed(self):
        if self.loading:return
        if self.mode=='waybar':self.waybar_effect=self.effect.currentData()
        self.mode=self.presentation.currentData()
        self.effect.blockSignals(True)
        self.effect.setCurrentIndex(self.effect.findData(self.waybar_effect if self.mode=='waybar' else 'fireball'))
        self.effect.blockSignals(False)
        self.edited()

    def fill(self, values):
        self.loading = True
        self.mode=values['presentation']
        self.waybar_effect=values['effect'] if self.mode=='waybar' else model.defaults('waybar')['effect']
        self.enabled.setChecked(values['enabled'])
        self.effect.setCurrentIndex(self.effect.findData(values['effect']))
        self.edge.setCurrentIndex(self.edge.findData(values['edge'])); self.order.setCurrentIndex(self.order.findData(values['order']))
        self.duration.setValue(values['duration']); self.size.setValue(values['size'])
        self.follow_theme.setChecked(values['follow_theme']); self.color = values['color']
        self.speed.setValue(values['speed'])
        for key in ('presentation','dock_edge','hide_animation'):
            field=getattr(self,key);field.setCurrentIndex(field.findData(values[key]))
        self.dock_style.setValue(values['dock_style'])
        self.auto_hide.setChecked(values['auto_hide'])
        self.fire_indicator.setChecked(values['fire_indicator'])
        self.waybar_text.setChecked(values['waybar_text'])
        for key in ('hide_delay','dock_duration','proximity','dock_zoom'):getattr(self,key).setValue(values[key])
        self.loading = False; self.edited()

    def choose_color(self):
        color = QColorDialog.getColor(QColor(self.color), self, 'Minimize effect color')
        if color.isValid(): self.color = color.name(); self.edited()

    def edited(self, *_):
        if self.loading:
            return
        self.dirty = self.values() != self.baseline
        for field in (self.enabled, self.effect, self.edge, self.order, self.duration, self.size, self.speed, self.follow_theme,
                      self.presentation,self.defaults,self.reload,self.restore):
            field.setEnabled(not self.busy)
        dock=self.presentation.currentData()=='dock'
        bar=self.presentation.currentData()=='waybar'
        self.effect.model().item(self.effect.findData('none')).setEnabled(bar)
        if not bar and self.effect.currentData()=='none':
            self.effect.blockSignals(True);self.effect.setCurrentIndex(0);self.effect.blockSignals(False)
        plain=bar and self.effect.currentData()=='none'
        for field in (self.speed,self.follow_theme):field.setEnabled(not self.busy and not plain)
        self.dock_options.setEnabled(dock and not self.busy)
        if bar:self.controls.setCurrentIndex(0)
        self.controls.setTabVisible(1,not bar);self.controls.tabBar().setVisible(not bar)
        self.dock_style.setEnabled(dock and not self.busy)
        self.dock_style.setVisible(not bar)
        self.general_form.setRowVisible(self.edge,not (dock or bar));self.general_form.setRowVisible(self.order,not (dock or bar))
        self.general_form.setRowVisible(self.size,not bar)
        for field in (self.dock_edge,self.auto_hide,self.hide_animation,self.hide_delay,self.dock_duration,self.proximity,self.dock_zoom):
            self.dock_form.setRowVisible(field,not bar)
        self.general_form.setRowVisible(self.waybar_text,bar)
        self.general_form.setRowVisible(self.waybar_note,bar)
        self.waybar_text.setEnabled(not self.busy)
        self.hide_delay.setEnabled(self.auto_hide.isChecked());self.proximity.setEnabled(self.auto_hide.isChecked())
        self.hide_animation.setEnabled(self.auto_hide.isChecked())
        self.dock_form.setRowVisible(self.fire_indicator,not bar and self.hide_animation.currentData()=='burn')
        self.fire_indicator.setEnabled(self.auto_hide.isChecked())
        self.color_button.setEnabled(not self.busy and not plain and not self.follow_theme.isChecked())
        self.color_button.setText(tr_ui('Choose… ') + self.color)
        swatch = QPixmap(18, 18); swatch.fill(QColor(self.color)); self.color_button.setIcon(QIcon(swatch))
        self.apply.setEnabled(self.dirty and not self.busy and self.token is not None)
        self.discard.setEnabled(self.dirty and not self.busy)
        self.preview.setEnabled(not self.busy and not self.dirty and self.baseline['enabled'] and self.token is not None)
        self.dock_preview.configure(self.values())
        self.live_edit_changed()

    def desktop_changed(self):
        self.dock_style.refresh(); self.dock_preview.configure(self.values()); self.details.arrange()

    def refresh(self, force=False):
        if self.busy or (self.dirty and not force):
            return
        if self.dirty and QMessageBox.question(self, tr_ui('Discard Minimize edits?'), tr_ui('Reload saved settings and discard these edits?'),
                QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel) != QMessageBox.StandardButton.Discard:
            return
        try:
            self.baseline, self.token = model.load(); self.reset()
        except (OSError, ValueError) as exc:
            self.failed(str(exc))

    def save(self):
        if self.busy or not self.dirty:
            return
        values = self.values(); self.busy = True; self.edited(); self.status.setText(tr_ui('Applying Minimize…'))
        self.async_run(lambda: controller.save(values, self.token), self.saved, self.failed)

    def saved(self, result):
        self.baseline, self.token = result; self.busy = False; self.reset()
        self.status.setText(tr_ui('Minimize is on and saved for future logins.') if self.baseline['enabled'] else
                            tr_ui('Minimize is off. Your windows have been restored.'))

    def failed(self, message):
        self.busy = False; self.edited(); self.status.setText(str(message))

    def restore_all(self):
        if self.busy:
            return
        self.busy = True; self.edited()
        def done(_):
            self.busy = False; self.edited(); self.status.setText(tr_ui('All minimized windows returned to their workspaces.'))
        self.async_run(lambda: controller.hypr('dispatch', 'xetalminimize:restoreall'), done, self.failed)

    def show_preview(self):
        if self.busy:
            return
        self.busy = True; self.edited()
        self.async_run(lambda: controller.activate(self.baseline), self.preview_ready, self.failed)

    def preview_ready(self, _):
        self.busy = False; self.edited()
        preview = QDialog(self.window()); preview.setWindowTitle(tr_ui('Minimize preview')); preview.setModal(False)
        preview.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose); preview.resize(520, 300)
        layout = QVBoxLayout(preview); layout.setContentsMargins(28, 24, 28, 24)
        text = QLabel(tr_ui('Minimize this window, then click its icon in Waybar to restore it.') if self.baseline['presentation']=='waybar' else
                      tr_ui('Minimize this window to try your dock or edge stack. Move near the dock’s edge to reveal it, then click its Fireball to restore.')); text.setWordWrap(True)
        layout.addWidget(text); layout.addStretch()
        minimize = QPushButton(tr_ui('Minimize this window')); minimize.setObjectName('primary'); minimize.clicked.connect(preview.showMinimized)
        layout.addWidget(minimize)
        close = QPushButton(tr_ui('Close preview')); close.clicked.connect(preview.close); layout.addWidget(close)
        self.previews.append(preview)
        preview.destroyed.connect(lambda: self.previews.remove(preview) if preview in self.previews else None)
        preview.show()
