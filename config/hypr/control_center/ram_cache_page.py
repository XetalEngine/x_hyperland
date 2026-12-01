"""Fusion Settings controls for resident desktop applications."""
from PyQt6.QtCore import QSignalBlocker, Qt
from PyQt6.QtWidgets import QCheckBox, QGridLayout, QGroupBox, QLabel, QVBoxLayout, QWidget

from session_ui import ram_cache


# Median launcher-to-mapped-window times and idle proportional memory.
REFERENCE = {
    'apps': ('200 ms', '500 ms', '65 MiB'),
    'panel': ('50 ms', '650 ms', '71 MiB'),
    'kvm': ('50 ms', '2.1 s', '74 MiB'),
    'settings': ('180 ms', '4.4 s', '348 MiB'),
}


class RamCachePage(QWidget):
    def __init__(self, root=ram_cache.ROOT):
        super().__init__()
        self.root = root
        self.checkboxes = {}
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
        for row, (name, title) in enumerate(ram_cache.APPS.items(), 1):
            checkbox = QCheckBox(title)
            checkbox.setAccessibleName('Keep ' + title + ' in RAM')
            checkbox.toggled.connect(lambda checked, key=name: self.save(key, checked))
            grid.addWidget(checkbox, row, 0)
            self.checkboxes[name] = checkbox
            for column, estimate in enumerate(REFERENCE[name], 1):
                grid.addWidget(QLabel(estimate), row, column)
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

    def save(self, name, checked):
        try:
            ram_cache.set_enabled(name, checked, self.root)
        except OSError as error:
            self.refresh()
            self.status.setText(f'Could not save the cache preference for {ram_cache.APPS[name]}. {error.strerror}')
            self.status.show()
        else:
            self.status.hide()
