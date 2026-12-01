"""Fusion Settings controls for resident desktop applications."""
from PyQt6.QtCore import QSignalBlocker, Qt, pyqtSignal
from PyQt6.QtWidgets import QCheckBox, QGridLayout, QGroupBox, QLabel, QVBoxLayout, QWidget

from session_ui import ram_cache


# Median launcher-to-mapped-window times and idle proportional memory.
REFERENCE = {
    'apps': ('200 ms', '500 ms', '65 MiB'),
    'panel': ('50 ms', '650 ms', '71 MiB'),
    'kvm': ('50 ms', '2.1 s', '74 MiB'),
    'settings': ('180 ms', '4.5 s', '295 MiB'),
}
SETTINGS_ON_DEMAND_ARTWORK = ('180 ms', '3.1 s', '139 MiB')


class RamCachePage(QWidget):
    artworkCacheChanged = pyqtSignal(bool)

    def __init__(self, root=ram_cache.ROOT):
        super().__init__()
        self.root = root
        self.checkboxes = {}
        self.artwork_enabled = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 16)
        intro = QLabel('Keep the apps you use often ready in memory. Uncheck an app to free its RAM after its window closes and pending work finishes.')
        intro.setWordWrap(True)
        layout.addWidget(intro)

        group = QGroupBox('Estimated opening times')
        grid = QGridLayout(group)
        grid.setHorizontalSpacing(20)
        grid.setVerticalSpacing(16)
        grid.setColumnStretch(0, 2)
        for column, title in enumerate(('Keep in RAM', 'Cached', 'On demand', 'Idle RAM')):
            heading = QLabel(title)
            heading.setObjectName('muted')
            grid.addWidget(heading, 0, column)
            if column: grid.setColumnStretch(column, 1)
        for name, title in ram_cache.APPS.items():
            row = grid.rowCount()
            if name == 'settings':
                grid.addWidget(QLabel(title), row, 0, 1, 4)
                row += 1
            checkbox = QCheckBox('Cache Settings' if name == 'settings' else title)
            checkbox.setAccessibleName('Keep ' + title + ' in RAM')
            checkbox.toggled.connect(lambda checked, key=name: self.save(key, checked))
            grid.addWidget(checkbox, row, 0)
            self.checkboxes[name] = checkbox
            estimates = [QLabel(value) for value in REFERENCE[name]]
            for column, estimate in enumerate(estimates, 1):
                grid.addWidget(estimate, row, column)
            if name == 'settings':
                self.settings_estimates = estimates
        artwork = QCheckBox('Cache Artwork')
        artwork.setAccessibleName('Cache Fusion Settings theme preview artwork')
        artwork.toggled.connect(lambda checked: self.save('artwork', checked))
        self.checkboxes['artwork'] = artwork
        row = grid.rowCount()
        grid.addWidget(artwork, row, 0)
        hint = QLabel('Preload theme covers when Settings starts. Turn off to load artwork as you browse and release it when it leaves view.')
        hint.setWordWrap(True)
        grid.addWidget(hint, row, 1, 1, 3)
        layout.addWidget(group)

        note = QLabel('Rounded medians from five launches per mode on a Ryzen 9 7950X3D, timed until the window appeared. '
                      'On demand starts a fresh app process with the system file cache warm. '
                      'Idle RAM counts each app’s share of physical memory before its first open.')
        note.setObjectName('muted')
        note.setWordWrap(True)
        layout.addWidget(note)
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
            self.status.setText(f'Could not save the cache preference for {title}. {error.strerror}')
            self.status.show()
        else:
            self.status.hide()
            if name == 'artwork':
                self.update_artwork()
