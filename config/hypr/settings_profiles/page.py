"""Native Fusion Settings page; expensive reads and authentication stay off UI."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from language.fusion_language import tr as tr_ui
import json
import time

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QTabWidget, QLabel,
    QPushButton, QCheckBox, QLineEdit, QTreeWidget, QTreeWidgetItem, QScrollArea, QFileDialog,
    QFrame, QProgressBar, QAbstractItemView)

from . import archive, backend, catalog


def caption(text, name=None):
    label = QLabel(text); label.setWordWrap(True)
    label.setTextFormat(Qt.TextFormat.PlainText)
    if name: label.setObjectName(name)
    return label


class Selection(QWidget):
    def __init__(self, changed):
        super().__init__(); layout = QVBoxLayout(self); layout.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout(); all_button = QPushButton(tr_ui('Select All')); none = QPushButton(tr_ui('Clear selection'))
        row.addWidget(all_button); row.addWidget(none); layout.addLayout(row)
        self.checks = {}
        scroller = QScrollArea(); scroller.setWidgetResizable(True); scroller.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget(); items = QVBoxLayout(content); items.setContentsMargins(0, 6, 8, 6); items.setSpacing(12)
        for group in catalog.CATEGORIES:
            check = QCheckBox(tr_ui(group.title).replace('&', '&&')); check.setChecked(True); check.setToolTip(tr_ui(group.description))
            check.setAccessibleDescription(tr_ui(group.description)); check.toggled.connect(changed)
            self.checks[group.id] = check; items.addWidget(check)
            hint = caption(tr_ui(group.description) + (tr_ui('  ·  Administrator') if group.administrator else ''), 'muted')
            hint.setIndent(23); items.addWidget(hint)
        items.addStretch(); scroller.setWidget(content); layout.addWidget(scroller)
        all_button.clicked.connect(lambda: self.select(True)); none.clicked.connect(lambda: self.select(False))

    def select(self, enabled):
        for check in self.checks.values():
            if check.isEnabled(): check.setChecked(enabled)

    def groups(self): return [key for key, check in self.checks.items() if check.isChecked() and check.isEnabled()]

    def available(self, groups):
        for key, check in self.checks.items():
            check.setEnabled(key in groups); check.setChecked(key in groups)


class Inventory(QWidget):
    def __init__(self):
        super().__init__(); box = QVBoxLayout(self); box.setContentsMargins(0, 0, 0, 0)
        self.search = QLineEdit(); self.search.setPlaceholderText(tr_ui('Find any saved file, setting or value…'))
        self.search.setClearButtonEnabled(True); self.search.setAccessibleName(tr_ui('Search saved settings'))
        box.addWidget(self.search)
        self.tree = QTreeWidget(); self.tree.setColumnCount(2); self.tree.setHeaderLabels([tr_ui('Setting / file'), tr_ui('Saved value')])
        self.tree.setAlternatingRowColors(True); self.tree.setUniformRowHeights(True)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.tree.header().setStretchLastSection(True); self.tree.setColumnWidth(0, 370)
        box.addWidget(self.tree, 1); self.summary = caption(tr_ui('Choose Refresh inventory to list current values.'), 'muted'); box.addWidget(self.summary)
        self.search.textChanged.connect(self.filter)
        self.groups = {}; self.data = None
        self.selected = set(catalog.BY_ID)

    def populate(self, document, blobs):
        self.data = (document, blobs); self.tree.clear(); self.groups = {}
        count = 0; files = 0
        for key, path, rows in archive.values(document, blobs):
            if key not in self.groups:
                self.groups[key] = QTreeWidgetItem(self.tree, [catalog.BY_ID[key].title, ''])
            node = QTreeWidgetItem(self.groups[key], [path, f'{len(rows):,} values'])
            node.setToolTip(0, path)
            # Lazy expansion keeps large inventories responsive; filtering still
            # searches every stored value, not merely visible tree items.
            node.setData(0, Qt.ItemDataRole.UserRole, rows)
            node.setChildIndicatorPolicy(QTreeWidgetItem.ChildIndicatorPolicy.ShowIndicator)
            count += len(rows); files += 1
        for key, value in (('packages', document.get('packages')), ('system', document.get('hardware'))):
            if value is None: continue
            if key not in self.groups: self.groups[key] = QTreeWidgetItem(self.tree, [catalog.BY_ID[key].title, ''])
            if key == 'packages':
                for package in value:
                    QTreeWidgetItem(self.groups[key], [package['name'], package['version'] + ' · ' + package['source'] + (' · explicit' if package['explicit'] else ' · dependency')])
                count += len(value)
            else:
                for name, saved in value.items(): QTreeWidgetItem(self.groups[key], [name, str(saved)])
                count += len(value)
        self.tree.itemExpanded.connect(self.expand, Qt.ConnectionType.UniqueConnection) if not getattr(self, '_connected', False) else None
        self._connected = True
        self.summary.setText(tr_ui('{files:,} files · {count:,} values. Private values are included and hidden in this list.').format(files=files, count=count))
        self.filter(self.search.text())

    def expand(self, node):
        rows = node.data(0, Qt.ItemDataRole.UserRole)
        if rows is not None and node.childCount() == 0:
            for key, value in rows:
                child = QTreeWidgetItem(node, [key, value]); child.setToolTip(1, value)

    def filter(self, query):
        query = query.casefold().strip()
        for key, group in self.groups.items():
            visible = False
            for index in range(group.childCount()):
                item = group.child(index); rows = item.data(0, Qt.ItemDataRole.UserRole) or []
                match = (not query or query in (group.text(0) + ' ' + item.text(0) + ' ' + item.text(1)).casefold()
                         or any(query in (str(k) + ' ' + str(v)).casefold() for k,v in rows))
                item.setHidden(not match); visible |= match
            group.setHidden(not visible or key not in self.selected)
            if query and visible: group.setExpanded(True)


class DefaultSettingsPage(QWidget):
    def __init__(self, async_run):
        super().__init__(); self.async_run = async_run; self.busy = False; self.dirty = False
        self.loaded = None; self.inventory_started = False
        layout = QVBoxLayout(self); layout.setContentsMargins(16, 12, 16, 12); layout.setSpacing(12)
        layout.addWidget(caption(tr_ui('Your setup. Saved, restored, or fresh again.'), 'brand'))
        layout.addWidget(caption(tr_ui('Keep the details that make Hyper Fusion yours—from individual window controls to system-wide preferences.'), 'muted'))
        self.tabs = QTabWidget(); layout.addWidget(self.tabs, 1)
        self.save_tab = QWidget(); self.load_tab = QWidget(); self.reset_tab = QWidget()
        self.tabs.addTab(self.save_tab, tr_ui('Save System Settings')); self.tabs.addTab(self.load_tab, tr_ui('Load')); self.tabs.addTab(self.reset_tab, tr_ui('Reset Defaults'))
        self.save_selection, self.save_inventory, save_box = self.selection_tab(self.save_tab)
        save_buttons = QHBoxLayout(); self.refresh_button = QPushButton(tr_ui('Refresh inventory')); self.inspect_system = QPushButton(tr_ui('Inspect system values…'))
        self.save_button = QPushButton(tr_ui('Save System Settings…')); self.save_button.setObjectName('primary')
        save_buttons.addWidget(self.refresh_button); save_buttons.addWidget(self.inspect_system); save_buttons.addStretch(); save_buttons.addWidget(self.save_button)
        save_box.addLayout(save_buttons)
        save_box.addWidget(caption(tr_ui('The archive includes selected credentials and private preferences. Save it somewhere private. Apps are recorded as a package list; personal documents and VM disks stay in place.'), 'muted'))
        load_box = QVBoxLayout(self.load_tab)
        file_row = QHBoxLayout(); self.file_label = caption(tr_ui('Choose a Hyper Fusion settings archive (.hfsettings).'), 'muted')
        self.open_button = QPushButton(tr_ui('Choose archive…')); file_row.addWidget(self.file_label, 1); file_row.addWidget(self.open_button); load_box.addLayout(file_row)
        self.load_selection, self.load_inventory, _ = self.selection_tab(self.load_tab, load_box)
        self.load_selection.available([])
        self.plan_label = caption(tr_ui('Select what to restore. Everything else keeps its current settings.'), 'muted'); load_box.addWidget(self.plan_label)
        load_buttons = QHBoxLayout(); self.review_button = QPushButton(tr_ui('Review package changes')); load_buttons.addWidget(self.review_button)
        load_buttons.addStretch(); self.load_button = QPushButton(tr_ui('Load selected settings')); self.load_button.setObjectName('primary'); load_buttons.addWidget(self.load_button); load_box.addLayout(load_buttons)
        load_box.addWidget(caption(tr_ui('A recovery archive is saved first. Desktop settings apply at your next sign-in; system changes may require a restart. Missing apps use available Pacman/AUR versions. AUR review opens in a terminal.'), 'muted'))
        reset_box = QVBoxLayout(self.reset_tab); reset_box.setContentsMargins(26, 24, 26, 24); reset_box.setSpacing(18)
        reset_box.addWidget(caption(tr_ui('Return to your fresh-install setup.'), 'brand'))
        reset_box.addWidget(caption(tr_ui('Restore the theme, wallpaper, Waybar, hotkeys, mouse and keyboard settings, workspaces and window effects such as Cube.')))
        self.factory_label = caption('', 'status'); reset_box.addWidget(self.factory_label)
        reset_box.addWidget(caption(tr_ui('Fusion saves a recovery copy first. Sign out and back in to apply the defaults.'), 'muted'))
        reset_box.addStretch()
        self.reset_button = QPushButton(tr_ui('Reset to defaults')); self.reset_button.setObjectName('danger'); self.reset_button.setMinimumHeight(46)
        reset_box.addWidget(self.reset_button)
        self.progress = QProgressBar(); self.progress.setRange(0, 0); self.progress.setVisible(False); layout.addWidget(self.progress)
        self.status = caption(tr_ui('Select the categories you want to keep.'), 'status'); layout.addWidget(self.status)
        self.status_tab = self.save_tab
        self.tabs.currentChanged.connect(self.update_status_visibility)
        recovery = QHBoxLayout(); self.open_recovery = QPushButton(tr_ui('Open recovery folder')); self.cancel_button = QPushButton(tr_ui('Cancel pending desktop load'))
        recovery.addWidget(self.open_recovery); recovery.addWidget(self.cancel_button); recovery.addStretch(); layout.addLayout(recovery)
        self.refresh_button.clicked.connect(self.refresh_inventory)
        self.inspect_system.clicked.connect(self.system_inventory)
        self.save_button.clicked.connect(self.save)
        self.open_button.clicked.connect(self.choose)
        self.load_button.clicked.connect(self.load)
        self.review_button.clicked.connect(self.review)
        self.reset_button.clicked.connect(self.reset)
        self.tabs.currentChanged.connect(self.refresh_visible_inventory)
        self.open_recovery.clicked.connect(self.recovery)
        self.cancel_button.clicked.connect(lambda: self.work(backend.cancel_pending, lambda message:self.status.setText(message), 'Cancelling the pending desktop change…'))
        self.refresh()

    def selection_tab(self, parent, box=None):
        box = box or QVBoxLayout(parent)
        split = QSplitter(); selection = Selection(self.changed); selection.setMinimumWidth(280)
        inventory = Inventory(); split.addWidget(selection); split.addWidget(inventory)
        split.setStretchFactor(0, 0); split.setStretchFactor(1, 1); split.setSizes([330, 650]); box.addWidget(split, 1)
        return selection, inventory, box

    def changed(self, *_):
        if not hasattr(self, 'review_button'): return
        self.save_button.setEnabled(not self.busy and bool(self.save_selection.groups()))
        self.load_button.setEnabled(not self.busy and self.loaded is not None and bool(self.load_selection.groups()))
        self.review_button.setEnabled(not self.busy and self.loaded is not None and 'packages' in self.load_selection.groups())
        for selection, inventory in ((self.save_selection, self.save_inventory), (self.load_selection, self.load_inventory)):
            inventory.selected = set(selection.groups()); inventory.filter(inventory.search.text())

    def refresh(self):
        if self.busy: return
        state = backend.factory_status()
        pending = (backend.STATE/'pending.json').exists()
        self.factory_label.setText(tr_ui('Your desktop settings are ready for your next sign-in.') if pending else tr_ui(state['detail']))
        self.reset_button.setEnabled(state['desktop'] and not pending)
        self.cancel_button.setEnabled(pending)
        result = backend.STATE/'last-result.json'
        if result.exists() and not pending:
            try:
                data = json.loads(result.read_text())
                self.status_tab = None; self.update_status_visibility()
                self.status.setText((tr_ui('Settings loaded. ') if data.get('status') == 'complete' else tr_ui('Load stopped: ') + data.get('error', '') + ' ') + tr_ui('Recovery: ') + data.get('recovery', ''))
            except (OSError, ValueError): pass
        self.changed()
        self.refresh_visible_inventory()

    def refresh_visible_inventory(self):
        if not self.busy and not self.inventory_started and self.isVisible() and self.tabs.currentWidget() is self.save_tab:
            self.refresh_inventory()

    def update_status_visibility(self):
        self.status.setVisible(self.status_tab is None or self.status_tab is self.tabs.currentWidget())

    def work(self, action, success, text):
        if self.busy: return
        self.status_tab = None; self.update_status_visibility()
        self.busy = True; self.status.setText(text); self.progress.show(); self.tabs.setEnabled(False)
        self.open_recovery.setEnabled(False); self.cancel_button.setEnabled(False)
        def finish():
            self.busy = False; self.progress.hide(); self.tabs.setEnabled(True); self.open_recovery.setEnabled(True); self.refresh()
        def done(value): finish(); success(value)
        def failed(error): finish(); self.status.setText(str(error))
        self.async_run(action, done, failed)

    def refresh_inventory(self):
        self.inventory_started = True
        groups = self.save_selection.groups()
        if not groups: return
        self.work(lambda: backend.preview(groups), lambda data:self.show_inventory(data), 'Reading selected desktop preferences…')

    def show_inventory(self, data):
        self.save_inventory.populate(*data)
        self.status_tab = self.save_tab; self.update_status_visibility()
        self.status.setText(tr_ui('Desktop values listed. Use Inspect system values for the administrator-protected inventory; Save always reads every selected category again.'))

    def system_inventory(self):
        self.inventory_started = True
        groups = self.save_selection.groups()
        if not groups: return
        self.work(lambda: backend.snapshot(groups, live=False), lambda data:self.show_inventory(data), 'Reading the selected system and desktop settings…')

    def save(self):
        groups = self.save_selection.groups()
        path, _ = QFileDialog.getSaveFileName(self, tr_ui('Save System Settings'), str(Path.home()/('HyperFusion-' + time.strftime('%Y-%m-%d') + '.hfsettings')),
                                             'Hyper Fusion settings (*.hfsettings)', options=QFileDialog.Option.DontUseNativeDialog)
        if not path: return
        if not path.endswith('.hfsettings'): path += '.hfsettings'
        def done(data):
            self.save_inventory.populate(*data); self.status.setText(tr_ui('Settings saved to ') + path)
        self.work(lambda: backend.save(Path(path), groups), done, 'Saving your selected settings and application inventory…')

    def choose(self):
        path, _ = QFileDialog.getOpenFileName(self, tr_ui('Load System Settings'), str(Path.home()), 'Hyper Fusion settings (*.hfsettings)', options=QFileDialog.Option.DontUseNativeDialog)
        if not path: return
        # A failed second choice must not leave the previous archive actionable.
        self.loaded = None; self.load_selection.available([]); self.changed()
        def done(data):
            self.loaded = data; self.file_label.setText(path); self.load_selection.available(data[0]['categories'])
            self.load_inventory.populate(*data); self.changed(); self.status.setText(tr_ui('Archive verified. Select the categories to load.'))
        self.work(lambda: archive.read(path), done, 'Checking the archive and every file checksum…')

    def review(self):
        if not self.loaded: return
        document, blobs = self.loaded; groups = self.load_selection.groups()
        def done(plan):
            items = ['Install: ' + (', '.join(plan['pacman'] + plan['foreign']) or 'none'), 'Remove: ' + (', '.join(plan['remove']) or 'none')]
            if plan['different_versions']: items.append(f"{len(plan['different_versions'])} installed versions differ; existing packages are not silently downgraded.")
            self.plan_label.setText('\n'.join(items))
        self.work(lambda: backend.validate_load(document, blobs, groups), done, 'Comparing the saved and installed package sets…')

    def load(self):
        if not self.loaded: return
        document, blobs = self.loaded; groups = self.load_selection.groups()
        self.work(lambda: backend.load(document, blobs, groups), self.loaded_result, 'Creating a recovery archive, then restoring the selected settings…')

    def reset(self):
        def action():
            document, blobs = backend.factory_snapshot()
            return backend.load(document, blobs, document['categories'])
        self.work(action, self.loaded_result, tr_ui('Saving a recovery copy and preparing your desktop defaults…'))

    def loaded_result(self, result):
        if not set(result['categories']) & catalog.SYSTEM_IDS:
            message = tr_ui('Your desktop settings are ready for your next sign-in.')
        else:
            message = 'Ready for your next sign-in. Restart afterward for system changes.' if result['status'] == 'pending-sign-in' else 'System settings restored. Restart to finish applying them.'
        self.status.setText(message + tr_ui('\nRecovery archive: ') + result['recovery'])

    def recovery(self):
        import subprocess
        folder = backend.STATE/'recovery'; folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        subprocess.Popen([str(backend.ROOT/'scripts/files.sh'), str(folder)], start_new_session=True)
