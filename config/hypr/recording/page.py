"""Recording preferences inside Fusion Settings."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from language.fusion_language import tr as tr_ui
import subprocess
from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGroupBox,
    QFormLayout, QComboBox, QLineEdit, QPushButton, QFileDialog, QScrollArea, QFrame, QBoxLayout)
from . import backend, service
from theme.settings_widgets import SettingsCard, ValueSlider, caption


class CapturePage(QWidget):
    def __init__(self, async_run):
        super().__init__()
        self.async_run = async_run
        self.baseline, self.token = dict(backend.DEFAULTS), ''
        self.pending = self.loading = False
        self.state = {'phase': 'idle'}
        outer = QVBoxLayout(self); outer.setContentsMargins(22,18,22,16); outer.setSpacing(10)
        outer.addWidget(caption(tr_ui('Screen recording'), 'brand'))
        outer.addWidget(caption(tr_ui('Capture the display under your pointer. Alt + F9 starts recording and stops to save.')))
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.Shape.NoFrame)
        outer.addWidget(scroll, 1)
        content = QWidget(); scroll.setWidget(content); body = QVBoxLayout(content)
        body.setContentsMargins(0,4,8,0); body.setSpacing(14)
        live = SettingsCard(tr_ui('Record your desktop'), tr_ui('Your recording stays on the same display until you stop it.'), 'media-record')
        body.addWidget(live)
        self.activity = caption(tr_ui('Ready to record'), 'recordingActivity'); live.body.addWidget(self.activity)
        row = QHBoxLayout(); live.body.addLayout(row)
        self.record = QPushButton(tr_ui('Start recording')); self.record.setObjectName('primary'); self.record.clicked.connect(self.toggle)
        self.record.setIcon(QIcon.fromTheme('media-record'))
        open_folder = QPushButton(tr_ui('Open recordings')); open_folder.setIcon(QIcon.fromTheme('folder-videos')); open_folder.clicked.connect(self.browse)
        row.addWidget(self.record); row.addWidget(open_folder); row.addStretch()
        self.options_layout = QBoxLayout(QBoxLayout.Direction.LeftToRight); self.options_layout.setSpacing(14)
        body.addLayout(self.options_layout)
        video = SettingsCard(tr_ui('Video'), tr_ui('Balance smooth playback, detail and file size.'), 'video-display')
        sound = SettingsCard(tr_ui('Audio'), tr_ui('Choose what your recording should hear.'), 'audio-card')
        self.options_layout.addWidget(video, 2); self.options_layout.addWidget(sound, 1)
        self.fps = ValueSlider(1,240,suffix=' FPS',lower=tr_ui('Smaller files'),upper=tr_ui('Smoother motion'),accessible_name=tr_ui('Recording frame rate'))
        video.form.addRow(tr_ui('Frame rate'), self.fps)
        rates = QHBoxLayout()
        for rate in (24,30,60,64,120):
            preset = QPushButton(str(rate)); preset.setToolTip(str(rate)+tr_ui(' frames per second'))
            preset.clicked.connect(lambda checked=False, value=rate: self.fps.setValue(value)); rates.addWidget(preset)
        rates.addStretch(); video.form.addRow('',rates)
        for name, label, choices in [
            ('audio', 'Source', [('Desktop audio', 'desktop'), ('Microphone', 'microphone'), ('No audio', 'off')]),
            ('quality', 'Quality', [('High quality', 'high'), ('Balanced', 'balanced'), ('Smaller files', 'small')]),
            ('encoder', 'Encoding', [('Automatic · GPU when available', 'auto'), ('Software · CPU', 'software')])]:
            combo = QComboBox(); setattr(self, name, combo)
            for title, value in choices: combo.addItem(tr_ui(title), value)
            (sound if name=='audio' else video).form.addRow(tr_ui(label), combo)
        video.form.addRow(tr_ui('Format'), caption(tr_ui('MP4 · ready to play and share')))
        sound.body.addWidget(caption(tr_ui('Desktop audio uses your current output device. Microphone uses your current input.')))
        sound.body.addStretch()
        output = SettingsCard(tr_ui('Save your recordings'), tr_ui('New recordings go to your Videos folder unless you choose another location.'), 'folder-videos')
        body.addWidget(output); form = output.form
        folder = QWidget(); folder_row = QHBoxLayout(folder); folder_row.setContentsMargins(0,0,0,0)
        self.directory = QLineEdit(); self.directory.setPlaceholderText(str(backend.videos_directory()))
        choose = QPushButton(tr_ui('Choose…')); choose.setIcon(QIcon.fromTheme('document-open-folder')); choose.clicked.connect(self.choose_folder)
        default = QPushButton(tr_ui('Use Videos')); default.clicked.connect(self.directory.clear)
        folder_row.addWidget(self.directory,1); folder_row.addWidget(choose); folder_row.addWidget(default)
        form.addRow(tr_ui('Folder'),folder)
        self.destination_note = caption(''); form.addRow('',self.destination_note)
        self.filename = QLineEdit(); form.addRow(tr_ui('Filename'),self.filename)
        self.filename_preview = caption(''); form.addRow(tr_ui('Preview'),self.filename_preview)
        form.addRow(caption(tr_ui('Use {date}, {time} or {monitor} in the name. MP4 is added automatically; existing files are kept.')))
        tokens = caption(tr_ui('More name fields: {year} · {month} · {day} · {hour} · {minute} · {second}'))
        form.addRow(tokens)
        body.addStretch()
        self.status = caption(''); outer.addWidget(self.status)
        footer = QHBoxLayout(); outer.addLayout(footer)
        defaults = QPushButton(tr_ui('Defaults')); defaults.clicked.connect(lambda: self.set_value(backend.DEFAULTS)); footer.addWidget(defaults)
        footer.addStretch()
        reload_button = QPushButton(tr_ui('Reload')); reload_button.clicked.connect(self.reload); footer.addWidget(reload_button)
        self.discard = QPushButton(tr_ui('Discard')); self.discard.clicked.connect(lambda: self.set_value(self.baseline)); footer.addWidget(self.discard)
        self.apply = QPushButton(tr_ui('Apply recording options')); self.apply.setObjectName('primary'); self.apply.clicked.connect(self.save); footer.addWidget(self.apply)
        self.fps.valueChanged.connect(self.changed)
        for combo in (self.audio,self.quality,self.encoder): combo.currentIndexChanged.connect(self.changed)
        self.directory.textChanged.connect(self.changed); self.filename.textChanged.connect(self.changed)
        self.reload()
        self.timer = QTimer(self); self.timer.setInterval(1000); self.timer.timeout.connect(self.poll); self.timer.start()

    def value(self):
        return dict(fps=self.fps.value(), audio=self.audio.currentData(), quality=self.quality.currentData(),
                    encoder=self.encoder.currentData(), directory=self.directory.text().strip(), filename=self.filename.text())

    @property
    def dirty(self): return self.value() != self.baseline

    def set_value(self, value):
        self.loading = True
        self.fps.setValue(value['fps']); self.directory.setText(value['directory'])
        self.filename.setText(value.get('filename', backend.DEFAULTS['filename']))
        for name in ('audio', 'quality', 'encoder'):
            combo = getattr(self, name); combo.setCurrentIndex(combo.findData(value[name]))
        self.loading = False; self.changed()

    def changed(self, *_):
        if self.loading: return
        self.apply.setEnabled(self.dirty); self.discard.setEnabled(self.dirty)
        directory = self.directory.text().strip()
        self.destination_note.setText((tr_ui('Custom folder: ')+str(Path(directory).expanduser())) if directory else tr_ui('Default: ')+str(backend.videos_directory()))
        try:
            self.filename_preview.setText(backend.recording_name(self.filename.text()))
        except ValueError as error:
            self.filename_preview.setText(str(error)); self.apply.setEnabled(False)
        self.update_state(self.state)

    def refresh(self):
        if not self.dirty: self.reload()
        self.poll()

    def reload(self):
        try:
            self.baseline, self.token = backend.load(); self.set_value(self.baseline)
            self.status.setText(tr_ui('64 FPS · MP4 · Videos folder by default. Alt + F9 can be changed in Hotkeys.'))
        except (OSError, ValueError) as error: self.status.setText(str(error))

    def save(self):
        try:
            self.baseline, self.token = backend.save(self.value(), self.token)
            self.changed(); self.status.setText(tr_ui('Saved for your next recording.'))
        except (OSError, ValueError) as error: self.status.setText(str(error))

    def choose_folder(self):
        selected = QFileDialog.getExistingDirectory(self, tr_ui('Save recordings to'), self.directory.text() or str(backend.videos_directory()))
        if selected: self.directory.setText(selected)

    def browse(self):
        try:
            directory = Path(self.baseline['directory']).expanduser() if self.baseline['directory'] else backend.videos_directory()
            directory.mkdir(parents=True, exist_ok=True)
            subprocess.Popen(['xdg-open', str(directory)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as error: self.status.setText(str(error))

    def toggle(self):
        if self.pending: return
        self.pending = True; self.record.setEnabled(False)
        self.async_run(lambda: service.request('toggle'), self.received, self.failed)

    def poll(self):
        if self.pending or not self.isVisible(): return
        self.pending = True
        self.async_run(lambda: service.request('status'), self.received, self.failed)

    def received(self, state):
        self.pending = False; self.update_state(state)

    def failed(self, message):
        self.pending = False; self.status.setText(message); self.update_state(self.state)

    def update_state(self, state):
        self.state = state; phase = state.get('phase', 'idle')
        capturing = phase in ('starting', 'recording')
        self.record.setIcon(QIcon.fromTheme('media-playback-stop' if capturing else 'media-record'))
        self.record.setText(tr_ui('Stop and save') if capturing else tr_ui('Saving…') if phase in ('stopping', 'saving') else tr_ui('Start recording'))
        self.record.setEnabled(not self.pending and phase not in ('stopping', 'saving') and (capturing or not self.dirty))
        messages = {'starting': 'Starting on '+state.get('monitor', '')+'…',
                    'recording': f"Recording {state.get('monitor', '')} · {service.elapsed(state)} · {state.get('fps', 64)} FPS",
                    'stopping': 'Stopping capture…', 'saving': 'Saving your MP4…',
                    'saved': 'Saved: '+state.get('file', ''),
                    'error': state.get('error', '')+'\n'+state.get('recovery', '')}
        self.activity.setText(tr_ui(messages.get(phase, 'Apply your changes before recording.' if self.dirty else 'Ready to record · Alt + F9')))

    def resizeEvent(self, event):
        direction = QBoxLayout.Direction.LeftToRight if self.width() >= 900 else QBoxLayout.Direction.TopToBottom
        if self.options_layout.direction() != direction:
            self.options_layout.setDirection(direction)
        super().resizeEvent(event)
