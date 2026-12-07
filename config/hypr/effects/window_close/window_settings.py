#!/usr/bin/env python3
"""A themed editor with temporary previews on the actual target window."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from language.fusion_language import tr as tr_ui
import argparse
import json
import os
import secrets
import shutil

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'theme'))
from effects.window_close import model, rules, controller
from workspaces import model as workspace_model, controller as workspace_controller
from effects.window_close.drag_page import DragSettings
from effects.window_close.snap_settings import SnapSettings
import monitor_preferences
from window_rules.page import RulesPage
from PyQt6.QtCore import Qt, QTimer, QProcess, QObject, pyqtSignal
from PyQt6.QtGui import QColor, QIcon, QImage, QPixmap
from PyQt6.QtWidgets import (QApplication,QDialog,QVBoxLayout,QHBoxLayout,QLabel,QComboBox,
                            QSpinBox,QSlider,QFormLayout,QPushButton,QDialogButtonBox,QWidget,
                            QColorDialog,QScrollArea,QFrame,QTabWidget,QCheckBox,QMessageBox)


class DesktopPicker(QObject):
    """Wayland-native eyedropper; no clipboard or persistent screenshot files."""
    picked=pyqtSignal(QColor)
    finished=pyqtSignal(str)

    def __init__(self,parent=None):
        super().__init__(parent)
        self.process=QProcess(self);self.stage='';self.cancelled=False
        self.process.finished.connect(self.complete)
        self.process.errorOccurred.connect(self.error)
        self.timeout=QTimer(self);self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(self.cancel)

    def start(self):
        self.cancelled=False
        if shutil.which('hyprpicker'):
            # --quiet also suppresses the selected color in some hyprpicker
            # releases. Accept only a complete hex-color line from its output.
            self.stage='color';self.process.start('hyprpicker',['--format','hex','--no-fancy'])
        elif shutil.which('slurp') and shutil.which('grim'):
            self.stage='point';self.process.start('slurp',['-p'])
        else:
            self.finished.emit('Screen picking needs hyprpicker, or slurp and grim. You can still choose a color here.');return
        self.timeout.start(120000)

    def error(self,error):
        if error==QProcess.ProcessError.FailedToStart:
            self.timeout.stop();self.finished.emit('Could not start the screen picker: '+self.process.errorString())

    def complete(self,code,*_):
        output=bytes(self.process.readAllStandardOutput())
        self.process.readAllStandardError()
        if self.cancelled:return
        if code!=0:
            self.timeout.stop();self.finished.emit('Screen picking cancelled. Your color is unchanged.');return
        if self.stage=='point':
            # A point request returns only geometry, passed as one argument.
            import re
            geometry=output.decode(errors='replace').strip()
            if not re.fullmatch(r'-?\d+,-?\d+ 1x1',geometry):
                self.timeout.stop();self.finished.emit('The screen picker did not return a pixel.');return
            self.stage='pixel';self.process.start('grim',['-g',geometry,'-s','1','-t','png','-'])
            self.timeout.start(10000);return
        self.timeout.stop()
        color=QColor()
        if self.stage=='color':
            import re
            text=output.decode(errors='replace').strip()
            colors=re.findall(r'^#[0-9a-fA-F]{6}$',text,re.MULTILINE)
            if len(colors)==1:color=QColor(colors[0])
        elif self.stage=='pixel' and len(output)<65536:
            image=QImage.fromData(output)
            if not image.isNull() and image.width()==1 and image.height()==1:color=image.pixelColor(0,0)
        if color.isValid():
            color.setAlpha(255);self.picked.emit(color);self.finished.emit('Color previewed on your window. Apply to save it.')
        else:self.finished.emit('Could not read the selected color. Your color is unchanged.')

    def cancel(self):
        self.cancelled=True;self.timeout.stop()
        if self.process.state()!=QProcess.ProcessState.NotRunning:
            self.process.kill();self.process.waitForFinished(500)
        self.finished.emit('Screen picking cancelled. Your color is unchanged.')


class SliderControl(QWidget):
    valueChanged=pyqtSignal(int)

    def __init__(self,low,high,parent=None):
        super().__init__(parent)
        row=QHBoxLayout(self);row.setContentsMargins(0,0,0,0);row.setSpacing(12)
        self.slider=QSlider(Qt.Orientation.Horizontal);self.slider.setRange(low,high)
        self.spin=QSpinBox();self.spin.setRange(low,high);self.spin.setSuffix(' px')
        self.spin.setKeyboardTracking(False);self.spin.setMinimumWidth(88)
        row.addWidget(self.slider,1);row.addWidget(self.spin)
        self.limit=high
        self.slider.valueChanged.connect(self.spin.setValue)
        self.spin.valueChanged.connect(self._changed)

    def _changed(self,value):
        self.slider.setMaximum(max(self.limit,value));self.slider.setValue(value)
        self.valueChanged.emit(value)

    def setSliderMaximum(self,value):
        self.limit=max(self.spin.minimum(),min(self.spin.maximum(),int(value)))
        self.slider.setMaximum(max(self.limit,self.value()))

    def setValue(self,value):self.spin.setValue(value)
    def value(self):return self.spin.value()


class RuleDialog(QDialog):
    def __init__(self,window_id=None,parent=None,*,workspace=None):
        super().__init__(parent)
        self.workspace_id=workspace_model.identity(workspace) if workspace is not None else None
        self.window_id=str(window_id) if window_id is not None else ''
        self.info=controller.window_info(self.window_id) if self.workspace_id is None else dict(app='',workspace=int(self.workspace_id))
        self.profile='standard'
        self.preview_token=secrets.token_hex(16);self.closing=False;self.loading=True
        self.preview_dirty=False;self.valid=False;self.remove_override=False
        self.color_dialog=None;self.background_color=rules.DEFAULTS['background_color'];self.picking=False
        self.setWindowTitle(tr_ui('Window controls'));self.setMinimumWidth(540);self.resize(640,790)
        self.setSizeGripEnabled(True)
        outer=QVBoxLayout(self);tabs=QTabWidget();outer.addWidget(tabs)
        controls=QWidget();tabs.addTab(controls,tr_ui('Controls'))
        self.rule_page=RulesPage(self);tabs.addTab(self.rule_page,tr_ui('Window Rules'))
        layout=QVBoxLayout(controls);layout.setContentsMargins(24,20,24,20);layout.setSpacing(14)
        title=QLabel(tr_ui('Window controls, your way'));title.setStyleSheet('font-size: 21px; font-weight: 700;');layout.addWidget(title)
        self.app_label=app=QLabel(self.info['app'] or 'This window');app.setTextFormat(Qt.TextFormat.PlainText)
        app.setWordWrap(True);layout.addWidget(app)
        form_widget=QWidget();form=QFormLayout(form_widget);form.setSpacing(12);form.setContentsMargins(0,0,8,0)
        self.scope=QComboBox()
        if self.info['app']:self.scope.addItem(tr_ui('All windows of this app · remembered'),'app')
        self.scope.addItem(tr_ui('Only this window · until it closes'),'window')
        form.addRow(tr_ui('Apply to'),self.scope)
        self.controls_form=form
        self.titlebar=QCheckBox(tr_ui('Add a title bar above the app'))
        self.titlebar.setToolTip(tr_ui('KDE mode only. Reserves space above the content; the bar grows with your button size. '
                                'This also works above Fusion apps’ built-in headers. '
                                'Overlay controls are configured separately below.'))
        form.addRow(tr_ui('KDE title bar'),self.titlebar)
        form.setRowVisible(self.titlebar,False)
        self.mode=QComboBox()
        for key,label in rules.MODES.items():self.mode.addItem(label,key)
        form.addRow(tr_ui('Show controls'),self.mode)
        self.size=SliderControl(10,64);form.addRow(tr_ui('Button size'),self.size)
        self.anchor=QComboBox()
        for key,label in rules.ANCHORS.items():self.anchor.addItem(label,key)
        form.addRow(tr_ui('Position'),self.anchor)
        self.x=SliderControl(0,4000);self.y=SliderControl(0,4000)
        form.addRow(tr_ui('Horizontal inset'),self.x);form.addRow(tr_ui('Vertical inset'),self.y)
        self.proximity=SliderControl(12,400);form.addRow(tr_ui('Nearby distance'),self.proximity)
        self.background=QComboBox()
        for key,label in rules.BACKGROUNDS.items():self.background.addItem(label,key)
        form.addRow(tr_ui('Button background'),self.background)
        colors=QWidget();color_row=QHBoxLayout(colors);color_row.setContentsMargins(0,0,0,0)
        self.color_button=QPushButton();self.color_button.clicked.connect(self.choose_color)
        self.pick_button=QPushButton(tr_ui('Pick from screen…'));self.pick_button.clicked.connect(self.pick_color)
        color_row.addWidget(self.color_button,1);color_row.addWidget(self.pick_button,1)
        form.addRow(tr_ui('Manual color'),colors)
        self.background_hint=background_hint=QLabel(tr_ui('Auto blends the solid background with the window underneath. '
                              'Manual covers it with your chosen color, including the gaps between buttons.'))
        background_hint.setWordWrap(True);form.addRow(background_hint)
        self.drag_controls=DragSettings(self);form.addRow(self.drag_controls)
        self.snap_controls=SnapSettings(self);form.addRow(self.snap_controls)
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(form_widget);scroll.setMinimumHeight(160);layout.addWidget(scroll,1)
        self.picker=DesktopPicker(self);self.picker.picked.connect(self.set_color);self.picker.finished.connect(self.picker_finished)
        self.live=QLabel();self.live.setWordWrap(True);self.live.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.live)
        self.hint=hint=QLabel(tr_ui('All five buttons stay visible on the window while you edit: settings, tile, minimize, restore and close. '
                    'Move the sliders to preview changes; Apply saves them. '
                    'Your chosen visibility takes effect when you close this editor.'))
        hint.setWordWrap(True);layout.addWidget(hint)
        self.reset=QPushButton(tr_ui('Reset this window to defaults'));self.reset.clicked.connect(self.reset_window)
        self.reset.setToolTip(tr_ui('Preview the global window-control defaults for this window only. Apply to keep them.'))
        layout.addWidget(self.reset)
        self.status=QLabel();self.status.setWordWrap(True);self.status.setTextFormat(Qt.TextFormat.PlainText);layout.addWidget(self.status)
        footer=QHBoxLayout();self.inherit=QPushButton(tr_ui('Use inherited settings'));self.inherit.clicked.connect(self.use_inherited);footer.addWidget(self.inherit)
        self.reload=QPushButton(tr_ui('Reload'));self.reload.clicked.connect(self.load);footer.addWidget(self.reload);footer.addStretch()
        self.buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Apply|QDialogButtonBox.StandardButton.Close)
        self.buttons.button(QDialogButtonBox.StandardButton.Apply).setObjectName('primary')
        self.buttons.button(QDialogButtonBox.StandardButton.Apply).clicked.connect(self.apply)
        self.buttons.rejected.connect(self.reject);footer.addWidget(self.buttons);layout.addLayout(footer)
        self.preview_process=QProcess(self)
        self.preview_process.finished.connect(self.preview_finished)
        self.preview_process.errorOccurred.connect(self.preview_failed)
        self.preview_timeout=QTimer(self);self.preview_timeout.setSingleShot(True);self.preview_timeout.setInterval(2000)
        self.preview_timeout.timeout.connect(self.preview_process.kill)
        self.preview_timer=QTimer(self);self.preview_timer.setSingleShot(True);self.preview_timer.setInterval(20)
        self.preview_timer.timeout.connect(self.send_preview)
        self.heartbeat=QTimer(self);self.heartbeat.setInterval(900);self.heartbeat.timeout.connect(self.queue_preview)
        self.scope.currentIndexChanged.connect(self.scope_changed)
        for control in (self.mode,self.anchor,self.background):control.currentIndexChanged.connect(self.changed)
        for control in (self.size,self.x,self.y,self.proximity):control.valueChanged.connect(self.changed)
        self.titlebar.toggled.connect(self.changed)
        self.load();self.heartbeat.start()

    def values(self):
        value=dict(mode=self.mode.currentData(),size=self.size.value(),anchor=self.anchor.currentData(),
                   x=self.x.value(),y=self.y.value(),proximity=self.proximity.value(),
                   background=self.background.currentData(),background_color=self.background_color)
        if self.profile=='kde' and self.info.get('kde_titlebar_supported'):
            value['titlebar']=self.titlebar.isChecked()
        return value

    def set_values(self,value):
        value=rules.validate(value)
        self.loading=True
        try:
            self.mode.setCurrentIndex(self.mode.findData(value['mode']));self.anchor.setCurrentIndex(self.anchor.findData(value['anchor']))
            for key in ('size','x','y','proximity'):getattr(self,key).setValue(value[key])
            self.background.setCurrentIndex(self.background.findData(value['background']))
            self.titlebar.setChecked(value.get('titlebar',True))
            self.background_color=value['background_color'];self.update_color_controls()
        finally:self.loading=False
        self.update_titlebar_controls();self.queue_preview()

    def changed(self,*_):
        if self.loading:return
        self.update_color_controls()
        self.remove_override=False;self.update_titlebar_controls()
        self.status.setText(tr_ui('Previewing changes. Apply to save; Close discards unapplied changes.'))
        self.queue_preview()

    def update_titlebar_controls(self):
        kde=self.profile=='kde'
        supported=bool(self.info.get('kde_titlebar_supported'))
        self.controls_form.setRowVisible(self.titlebar,kde)
        self.controls_form.setRowVisible(self.snap_controls,kde)
        self.titlebar.setEnabled(kde and supported)
        bar=kde and supported and self.titlebar.isChecked()
        self.background.setItemText(self.background.findData('auto'),
                                   tr_ui('Auto · use the current theme') if bar else rules.BACKGROUNDS['auto'])
        self.background_hint.setText(tr_ui('Auto uses the current theme’s title bar colors. Manual uses your chosen color.') if bar else
                                    tr_ui('Auto blends the solid background with the window underneath. '
                                    'Manual covers it with your chosen color, including the gaps between buttons.'))
        self.controls_form.labelForField(self.mode).setText(tr_ui('Show overlay controls') if kde else tr_ui('Show controls'))
        self.mode.setToolTip(tr_ui('Controls shown over the app when the extra title bar is absent. Off by default in KDE mode.') if kde else '')
        self.mode.setEnabled(self.scope.currentData()!='workspace')
        for control in (self.anchor,self.x,self.y):control.setEnabled(True)
        self.proximity.setEnabled(self.mode.currentData()=='nearby')
        for control in (self.mode,self.anchor,self.x,self.y,self.proximity,self.drag_controls):
            self.controls_form.setRowVisible(control,True)

    def update_color_controls(self):
        manual=self.background.currentData()=='manual'
        self.color_button.setEnabled(manual and not self.picking);self.pick_button.setEnabled(manual and not self.picking)
        self.background.setEnabled(not self.picking)
        swatch=QPixmap(20,20);swatch.fill(QColor(self.background_color));self.color_button.setIcon(QIcon(swatch))
        self.color_button.setText(self.background_color.upper()+tr_ui(' · Choose…'))

    def set_color(self,color):
        if not color.isValid():return
        self.background_color=color.name(QColor.NameFormat.HexRgb);self.changed()

    def choose_color(self):
        if self.color_dialog:
            self.color_dialog.raise_();self.color_dialog.activateWindow();return
        previous=self.background_color
        dialog=QColorDialog(QColor(previous),self);self.color_dialog=dialog
        dialog.setWindowTitle(tr_ui('Window controls background'))
        dialog.setOption(QColorDialog.ColorDialogOption.DontUseNativeDialog)
        dialog.currentColorChanged.connect(self.set_color)
        def finish(result):
            if result!=QDialog.DialogCode.Accepted:self.set_color(QColor(previous))
            self.color_dialog=None;dialog.deleteLater()
        dialog.finished.connect(finish);dialog.open()

    def pick_color(self):
        if self.picking:return
        self.picking=True;self.update_color_controls()
        self.status.setText(tr_ui('Click a color anywhere on the desktop. Escape cancels.'))
        self.picker.start()

    def picker_finished(self,message):
        self.picking=False;self.update_color_controls()
        if not self.closing:self.status.setText(message)

    def scope_changed(self,*_):
        if self.loading or not self.valid:return
        self.remove_override=False
        if self.scope.currentData()=='workspace':
            self.inherit.setEnabled(False)
            self.status.setText(tr_ui('Apply will save shared controls for all windows in workspace {workspace_label}, including future logins.').format(workspace_label=self.workspace_label))
            return
        scope=self.scope.currentData();key=self.info['app'] if scope=='app' else self.window_id
        self.inherit.setEnabled(key in self.documents[scope])
        self.status.setText(tr_ui('Apply will save for this app and replace this window’s override.') if scope=='app' and self.info['window_override'] else
                            tr_ui('Apply will save for all windows of this app.') if scope=='app' else tr_ui('Apply will save for this window until it closes.'))

    def load(self,*_):
        if self.picking:self.picker.cancel()
        self.valid=False;self.buttons.button(QDialogButtonBox.StandardButton.Apply).setEnabled(False)
        self.inherit.setEnabled(False);self.reset.setEnabled(False)
        try:
            if self.workspace_id is not None:
                self.load_workspace()
                return
            self.info=controller.window_info(self.window_id)
            self.profile=self.info.get('control_profile','standard')
            kde=self.profile=='kde'
            self.mode.blockSignals(True);self.mode.clear()
            for key,label in (rules.KDE_MODES if kde else rules.MODES).items():self.mode.addItem(label,key)
            self.mode.blockSignals(False)
            self.app_label.setText((tr_ui('KDE mode · ') if kde else '')+(self.info['app'] or 'This window'))
            if self.info.get('workspace_controls')=='off':
                raise ValueError('Controls are forced Off in this workspace. Change its taskbar menu to Individual or On, then Reload.')
            self.settings,_=model.load();self.documents={};self.tokens={}
            for scope in ('app','window'):
                path,section=controller.rule_file(scope,self.profile) if kde else controller.rule_file(scope)
                data,self.tokens[scope]=rules.load(path,section)
                self.documents[scope]=data[section]
            shared=self.info.get('workspace_controls')=='on'
            previous=self.scope.currentData();self.scope.blockSignals(True);self.scope.clear()
            if shared:
                workspace=self.workspace_label=workspace_controller.display_number(self.info['workspace'])
                self.scope.addItem(tr_ui('All windows in workspace {workspace} · remembered').format(workspace=workspace),'workspace')
                document,self.tokens['workspace']=workspace_model.load()
                self.documents['workspace']=document['workspaces']
            else:
                if self.info['app']:self.scope.addItem(tr_ui('All windows of this app · remembered'),'app')
                self.scope.addItem(tr_ui('Only this window · until it closes'),'window')
                if self.scope.findData(previous)>=0:self.scope.setCurrentIndex(self.scope.findData(previous))
            self.scope.blockSignals(False);self.mode.setEnabled(not shared)
            self.reset.setText(tr_ui('Reset workspace controls to defaults') if shared else tr_ui('Reset this window to defaults'))
            self.reset.setToolTip(tr_ui('Preview global defaults for this workspace. Apply to keep them.') if shared else tr_ui('Preview global defaults for this window only. Apply to keep them.'))
            self.hint.setText(tr_ui('Changes preview live on all windows in this workspace. Apply saves the shared size, position and background. '
                              'The gear normally appears while Super is held. Use the workspace menu to change visibility.') if shared else
                              tr_ui('KDE mode has separate saved choices. The title bar sits above the app and fits your button size. '
                              'You can add it above Fusion Files, Fusion Settings, Control Panel and KVM Settings. '
                              'Overlay controls are off by default and apply when the extra title bar is absent. '
                              'Settings, minimize, maximize/restore and close preview here; there is no tile button. '
                              'Hold Super to reach the gear when the bar and controls are off. ')
                              + ('' if self.info.get('kde_titlebar_supported') else
                                 tr_ui('Log out and back in to enable the new title bar adapter.')) if kde else
                              tr_ui('All five buttons stay visible on the window while you edit: settings, tile, minimize, restore and close. '
                              'Move the sliders to preview changes; Apply saves them. Your chosen visibility takes effect when you close this editor.'))
            width,height=self.info.get('size',[1000,700])
            self.x.setSliderMaximum(max(16,width-(4 if kde else 5)*self.info['rule']['size']-32))
            self.y.setSliderMaximum(max(16,height-self.info['rule']['size']-8))
            self.valid=True;self.remove_override=False
            # Apply-to selects the destination, never the source. Always show
            # this window's effective settings, including its own override.
            self.set_values(self.info['rule']);self.scope_changed()
            self.buttons.button(QDialogButtonBox.StandardButton.Apply).setEnabled(True);self.reset.setEnabled(True)
        except Exception as error:self.status.setText(str(error))

    def load_workspace(self):
        self.settings,_=model.load()
        document,token=workspace_model.load()
        entry=workspace_model.effective(document,self.workspace_id)
        if entry['layout']=='kde':
            raise ValueError('KDE mode uses separate app and window controls. Hold Super over a window and click its gear.')
        if self.workspace_id not in document['workspaces']:
            entry['rule']=dict(rules.effective(self.settings),mode='always')
        self.documents={'workspace':document['workspaces']};self.tokens={'workspace':token}
        self.workspace_label=workspace_controller.display_number(self.workspace_id)
        self.app_label.setText(tr_ui('Workspace {workspace_label} · Force modifier buttons: ').format(workspace_label=self.workspace_label)+workspace_model.CONTROLS[entry['controls']])
        self.scope.blockSignals(True);self.scope.clear()
        self.scope.addItem(tr_ui('All windows in workspace {workspace_label} · remembered').format(workspace_label=self.workspace_label),'workspace')
        self.scope.blockSignals(False);self.mode.setEnabled(False)
        self.info=dict(app='',workspace=int(self.workspace_id),workspace_controls=entry['controls'])
        self.reset.setText(tr_ui('Reset workspace controls to defaults'))
        self.reset.setToolTip(tr_ui('Preview global defaults for this workspace. Apply to keep them.'))
        self.hint.setText(tr_ui('These shared settings apply when Force modifier buttons is On. '
                          'Changes preview live on windows in this workspace while On is active. '
                          'Apply saves the size, position and background; use the workspace menu to change visibility.'))
        self.valid=True;self.remove_override=False
        self.set_values(entry['rule']);self.scope_changed()
        self.buttons.button(QDialogButtonBox.StandardButton.Apply).setEnabled(True);self.reset.setEnabled(True)

    def reset_window(self):
        if self.picking:self.picker.cancel()
        if self.scope.currentData()=='workspace':
            self.remove_override=False;self.set_values(dict(rules.effective(self.settings),mode='always'))
            self.status.setText(tr_ui('Default settings previewed for this workspace. Apply to keep them.'))
            return
        self.scope.setCurrentIndex(self.scope.findData('window'))
        self.remove_override=False;self.set_values(rules.effective(self.settings,profile=self.profile))
        self.status.setText(tr_ui('Default settings previewed for this window only. Apply to keep them.'))

    def use_inherited(self):
        if self.picking:self.picker.cancel()
        scope=self.scope.currentData()
        inherited=self.documents['app'].get(self.info['app']) if scope=='window' else None
        self.set_values(rules.effective(self.settings,inherited,profile=self.profile));self.remove_override=True
        self.status.setText(tr_ui('Inherited settings previewed. Apply to remove this override.'))

    def apply(self):
        try:
            scope=self.scope.currentData();value=None if self.remove_override else self.values()
            if scope=='workspace':
                workspace_controller.save(self.info['workspace'],rule=value,token=self.tokens[scope],
                                          window_id=self.window_id if self.workspace_id is None else None)
            else:
                controller.save_rule(self.window_id,scope,value,self.tokens[scope],
                                     window_token=self.tokens['window'] if scope=='app' else None,
                                     **({'profile':self.profile} if self.profile!='standard' else {}))
            self.load()
            self.status.setText(tr_ui('Applied. ')+(tr_ui('Shared workspace controls saved for future logins.') if scope=='workspace' else
                               tr_ui('Saved for this app and future logins.') if scope=='app' else tr_ui('This choice lasts until this window closes.')))
        except Exception as error:self.status.setText(str(error))

    def queue_preview(self):
        if self.closing or not self.valid:return
        self.preview_dirty=True;self.preview_timer.start()

    def send_preview(self):
        if self.closing or not self.valid or not self.isVisible():return
        if self.preview_process.state()!=QProcess.ProcessState.NotRunning:return
        self.preview_dirty=False
        if self.workspace_id is not None:
            if self.info['workspace_controls']!='on':
                self.live.setText(tr_ui('Shared settings take effect when Force modifier buttons is On.'))
                return
            if not self.window_id:
                try:target=workspace_controller.preview_window(self.workspace_id)
                except Exception as error:
                    self.live.setText(tr_ui('Live preview unavailable: ')+str(error));return
                if target is None:
                    self.live.setText(tr_ui('Open a window in this workspace to see the live preview.'))
                    return
                self.window_id=str(target['id'])
                width,height=target.get('size',[1000,700])
                self.x.setSliderMaximum(max(16,width-5*self.size.value()-32))
                self.y.setSliderMaximum(max(16,height-self.size.value()-8))
        workspace=self.info['workspace'] if self.scope.currentData()=='workspace' else None
        payload=controller.preview_payload(self.window_id,self.preview_token,self.values(),workspace=workspace,profile=self.profile)
        self.preview_process.start('hyprctl',['dispatch','xetalwindowclose:preview',payload]);self.preview_timeout.start()

    def preview_finished(self,code,*_):
        self.preview_timeout.stop()
        output=bytes(self.preview_process.readAllStandardOutput()).decode(errors='replace').strip()
        errors=bytes(self.preview_process.readAllStandardError()).decode(errors='replace').strip()
        if self.closing:return
        if code==0 and output=='ok':self.live.setText(tr_ui('● Live preview across this workspace') if self.scope.currentData()=='workspace' else tr_ui('● Live preview on your window'))
        else:self.live.setText(tr_ui('Live preview unavailable: ')+(errors or output or 'The compositor did not respond.')[-240:])
        if 'This window has closed' in output:
            if self.workspace_id is not None:self.window_id=''
            else:
                self.valid=False;self.buttons.button(QDialogButtonBox.StandardButton.Apply).setEnabled(False);self.reset.setEnabled(False);self.inherit.setEnabled(False)
        if self.preview_dirty:self.preview_timer.start(0)

    def preview_failed(self,*_):
        if not self.closing:self.live.setText(tr_ui('Live preview unavailable: ')+self.preview_process.errorString())

    def end_preview(self):
        if self.closing:return
        self.closing=True;self.preview_timer.stop();self.heartbeat.stop();self.preview_timeout.stop()
        self.picker.cancel()
        if self.color_dialog:self.color_dialog.reject()
        if self.preview_process.state()!=QProcess.ProcessState.NotRunning:
            self.preview_process.kill();self.preview_process.waitForFinished(500)
        try:
            if self.window_id:controller.end_preview(self.window_id,self.preview_token)
        except Exception:pass  # Native preview expires if the session/helper ends abruptly.

    def done(self,result):
        if not self.rule_page.can_close():return
        self.end_preview();super().done(result)


class WorkspaceModeDialog(QDialog):
    def __init__(self):
        super().__init__()
        cursor = json.loads(controller.hypr('-j', 'cursorpos'))
        monitors = json.loads(controller.hypr('-j', 'monitors'))
        monitor = monitor_preferences.select(monitors, 'pointer', pointer=cursor)
        if monitor is None: raise ValueError('No connected displays.')
        self.workspace = workspace_model.identity(monitor['activeWorkspace']['id'])
        face = workspace_controller.display_number(self.workspace)
        self.setWindowTitle(tr_ui('Window mode'))
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(tr_ui('Workspace {face} · {value}').format(face=face, value=monitor['name'])))
        self.choices = QComboBox()
        self.choices.setAccessibleName(tr_ui('Window mode'))
        for key, title in workspace_model.LAYOUTS.items(): self.choices.addItem(title, key)
        layout.addWidget(self.choices)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.apply)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.load()

    def load(self):
        document, self.token = workspace_model.load()
        self.current = workspace_model.effective(document, self.workspace)['layout']
        self.choices.setCurrentIndex(self.choices.findData(self.current))

    def apply(self):
        choice = self.choices.currentData()
        if choice != self.current:
            try:
                workspace_controller.save(self.workspace, layout=choice, token=self.token)
            except Exception as error:
                self.status.setText(str(error))
                try: self.load()
                except (OSError, ValueError): pass
                return
        self.accept()


def snap_dialog():
    dialog = QDialog()
    dialog.setWindowTitle(tr_ui('Snap layouts'))
    layout = QVBoxLayout(dialog)
    layout.addWidget(SnapSettings(dialog))
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    return dialog


def main():
    parser=argparse.ArgumentParser();target=parser.add_mutually_exclusive_group(required=True)
    target.add_argument('--window-id');target.add_argument('--workspace')
    target.add_argument('--workspace-mode', action='store_true');target.add_argument('--snap-layouts', action='store_true')
    args=parser.parse_args()
    import runtime as theme_runtime
    os.environ.update(theme_runtime.environment())
    app=QApplication(sys.argv[:1]);app.setDesktopFileName('fusion-window-buttons')
    theme_runtime.install(app,'QLabel { background: transparent; } QDialog { padding: 0; } QPushButton { padding: 7px 10px; }')
    try:
        session=controller.instance_dir()
        from compat.hypr_compat import prepare_session_ipc
        prepare_session_ipc()
        if args.workspace_mode: dialog=WorkspaceModeDialog()
        elif args.snap_layouts: dialog=snap_dialog()
        else:
            dialog=RuleDialog(args.window_id,workspace=args.workspace)
            app.aboutToQuit.connect(dialog.end_preview)
    except Exception as error:
        if args.workspace_mode or args.snap_layouts:
            QMessageBox.warning(None, tr_ui('Window mode') if args.workspace_mode else tr_ui('Snap layouts'), str(error))
        print(str(error),file=sys.stderr);return 1
    timer=QTimer(app);timer.setInterval(1500);timer.timeout.connect(lambda:app.quit() if not (session/'.socket.sock').exists() else None);timer.start()
    dialog.show();return app.exec()


if __name__=='__main__':sys.exit(main())
