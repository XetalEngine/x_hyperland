"""Fusion Settings controls for resident desktop applications."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from language.fusion_language import tr as tr_ui
import json
from PyQt6.QtCore import QProcess, QSignalBlocker, QTimer, Qt, pyqtSignal
from PyQt6.QtWidgets import (QCheckBox, QFrame, QGridLayout, QGroupBox, QLabel,
                            QLayout, QScrollArea, QVBoxLayout, QWidget)

from session_ui import ram_cache


# Median launcher-to-mapped-window times. Memory is measured live below.
# New rows: docs/benchmarks/ram-cache-2026-12-02.json (rounded to 10 ms).
REFERENCE = {
    'apps': ('200 ms', '500 ms'),
    'panel': ('50 ms', '650 ms'),
    'kvm': ('50 ms', '2.1 s'),
    'settings': ('180 ms', '4.5 s'),
    'files': ('60 ms', '230 ms'),
    'wallpaper': ('150 ms', '300 ms'),
    'quick': ('150 ms', '330 ms'),
    'clipboard': ('140 ms', '160 ms'),
}
SETTINGS_ON_DEMAND_ARTWORK = ('180 ms', '3.1 s')
BENCHMARK_NOTES = {
    'quick': 'Median across all four panels, with five openings each per mode.\n'
             'Cached / on demand:\n'
             'Clock / Calendar: 140 ms / 320 ms\n'
             'Audio: 140 ms / 330 ms\n'
             'Network: 160 ms / 340 ms\n'
             'Power: 150 ms / 320 ms',
    'clipboard': 'The collector stays running in both modes. Caching keeps the popup and previews ready.\n'
                 'Measured with 20 text entries and two 640 × 360 images.',
}


class RamCachePage(QWidget):
    artworkCacheChanged = pyqtSignal(bool)

    def __init__(self, root=ram_cache.ROOT):
        super().__init__()
        self.root = root
        self.checkboxes = {}
        self.artwork_enabled = None
        self.memory_labels = {}
        self.memory_process = QProcess(self)
        self.memory_process.finished.connect(self.memory_ready)
        self.memory_timer = QTimer(self)
        self.memory_timer.setInterval(2000)
        self.memory_timer.timeout.connect(self.sample_memory)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        scroll.setWidget(content)
        outer.addWidget(scroll)
        layout.setContentsMargins(16, 12, 16, 16)
        intro = QLabel(tr_ui('Checked apps preload at login and stay ready in memory. Uncheck an app to release its cached interface after its window closes and pending work finishes.'))
        intro.setWordWrap(True)
        layout.addWidget(intro)

        self.memory_total = QLabel(tr_ui('Live RAM · Measuring…'))
        self.memory_total.setObjectName('sectionTitle')
        layout.addWidget(self.memory_total)
        group = QGroupBox(tr_ui('Applications and memory'))
        grid = QGridLayout(group)
        grid.setHorizontalSpacing(20)
        grid.setVerticalSpacing(16)
        grid.setColumnStretch(0, 2)
        for column, title in enumerate(('Keep in RAM', 'Cached opening', 'On demand', 'Live RAM')):
            heading = QLabel(tr_ui(title))
            heading.setObjectName('muted')
            grid.addWidget(heading, 0, column)
            if column: grid.setColumnStretch(column, 1)
        for name, title in ram_cache.APPS.items():
            row = grid.rowCount()
            if name == 'settings':
                grid.addWidget(QLabel(tr_ui(title)), row, 0, 1, 4)
                row += 1
            checkbox = QCheckBox(tr_ui('Cache Settings') if name == 'settings' else tr_ui(title))
            checkbox.setAccessibleName(tr_ui('Keep ') + tr_ui(title) + tr_ui(' in RAM'))
            checkbox.toggled.connect(lambda checked, key=name: self.save(key, checked))
            grid.addWidget(checkbox, row, 0)
            self.checkboxes[name] = checkbox
            estimates = [QLabel(value) for value in REFERENCE.get(name, ('—', '—'))]
            for column, estimate in enumerate(estimates, 1):
                estimate.setToolTip(BENCHMARK_NOTES.get(name, 'Reference-machine opening time; actual speed depends on your computer and workload.'))
                grid.addWidget(estimate, row, column)
            if name == 'settings':
                self.settings_estimates = estimates
            memory = QLabel('—')
            grid.addWidget(memory, row, 3)
            self.memory_labels[name] = memory
        artwork = QCheckBox(tr_ui('Cache Artwork'))
        artwork.setAccessibleName(tr_ui('Cache Fusion Settings theme preview artwork'))
        artwork.toggled.connect(lambda checked: self.save('artwork', checked))
        self.checkboxes['artwork'] = artwork
        row = grid.rowCount()
        grid.addWidget(artwork, row, 0)
        hint = QLabel(tr_ui('Preload theme covers when Settings starts. Turn off to load artwork as you browse and release it when it leaves view.'))
        hint.setWordWrap(True)
        grid.addWidget(hint, row, 1, 1, 3)
        layout.addWidget(group)

        note = QLabel(tr_ui('Opening benchmarks: five launches per mode on a Ryzen 9 7950X3D, timed until the window appears, with the system file cache warm. '
                      'Quick Panels combines five runs per panel; hover its timings for details. '
                      'On demand starts a fresh app, except Clipboard History, whose collector stays running. '
                      'Live RAM refreshes every two seconds and counts each process’s share of physical memory, including open windows and required background services.'))
        note.setObjectName('muted')
        note.setWordWrap(True)
        layout.addWidget(note)
        clipboard_note = QLabel(tr_ui('Clipboard History caching is off by default. Your clipboard history continues collecting; only its popup and previews are released. Taskbar Quick Panels includes Audio, Network, Clock/Calendar and Power.'))
        clipboard_note.setWordWrap(True)
        clipboard_note.setObjectName('muted')
        layout.addWidget(clipboard_note)
        self.status = QLabel()
        self.status.setObjectName('status')
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.hide()
        layout.addWidget(self.status)
        layout.addStretch()
        self.refresh()

    def refresh(self):
        for name, checkbox in self.checkboxes.items():
            with QSignalBlocker(checkbox):
                checkbox.setChecked(ram_cache.enabled(name, self.root))
        self.update_artwork()

    def update_artwork(self):
        enabled = self.checkboxes['artwork'].isChecked()
        if enabled == self.artwork_enabled: return
        self.artwork_enabled = enabled
        values = REFERENCE['settings'] if enabled else SETTINGS_ON_DEMAND_ARTWORK
        for label, value in zip(self.settings_estimates, values):
            label.setText(value)
        self.artworkCacheChanged.emit(enabled)

    def save(self, name, checked):
        try:
            ram_cache.set_enabled(name, checked, self.root)
        except OSError as error:
            self.refresh()
            title = ram_cache.APPS.get(name, 'theme artwork')
            self.status.setText(tr_ui('Could not save the cache preference for {title}. {strerror}').format(title=title, strerror=error.strerror))
            self.status.show()
        else:
            self.status.hide()
            if name == 'artwork':
                self.update_artwork()
            elif checked:
                ram_cache.warm(name, self.root)

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()
        self.memory_timer.start()
        self.sample_memory()

    def hideEvent(self, event):
        self.memory_timer.stop()
        if self.memory_process.state() != QProcess.ProcessState.NotRunning:
            self.memory_process.kill()
        super().hideEvent(event)

    def sample_memory(self):
        if self.memory_process.state() == QProcess.ProcessState.NotRunning:
            self.memory_process.start(sys.executable, [str(ram_cache.ROOT/'session_ui/memory.py'), '--root', str(self.root)])

    def memory_ready(self, code, *_):
        data = bytes(self.memory_process.readAllStandardOutput())
        self.memory_process.readAllStandardError()
        if code: return
        try:
            values = json.loads(data)
            total = 0
            complete = True
            for name, label in self.memory_labels.items():
                value = values[name]['bytes']
                if value is None:
                    label.setText(tr_ui('Unavailable')); complete = False
                else:
                    total += value
                    label.setText(tr_ui('{value:.1f} MiB').format(value=value / 1048576) if value else tr_ui('Not running'))
            self.memory_total.setText(tr_ui('Live RAM · {value:.1f} MiB').format(value=total / 1048576)+(tr_ui(' measured') if not complete else tr_ui(' total')))
        except (ValueError, KeyError, TypeError):
            self.memory_total.setText(tr_ui('Live RAM · Unavailable'))
