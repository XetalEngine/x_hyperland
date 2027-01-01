from collections import deque
from pathlib import Path
import sqlite3

from PyQt6.QtCore import QPointF, QRectF, QSize, QStandardPaths, Qt, QTimer, QUrl
from PyQt6.QtGui import (QColor, QDesktopServices, QIcon, QKeySequence, QPainter,
                         QPainterPath, QPalette, QPen, QShortcut)
from PyQt6.QtWidgets import (QAbstractItemView, QApplication, QButtonGroup, QDialog, QDialogButtonBox,
    QFileDialog, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox,
    QProgressBar, QPushButton, QStackedWidget, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget)

from language.fusion_language import tr
from engine import parameters, sources


ICON = Path(__file__).with_name('torrents.svg')
STYLE = """
QWidget#torrentWindow { background: palette(window); }
QLabel#appTitle { font-size: 24px; font-weight: 700; }
QLabel#emptyTitle { font-size: 18px; font-weight: 600; }
QLabel#muted, QLabel#rates { color: palette(placeholder-text); }
QFrame#library, QWidget#empty, QTreeWidget#transfers { background: palette(base); }
QFrame#library { border: 1px solid palette(mid); border-radius: 10px; }
QFrame#library[dropTarget="true"] { border: 2px dashed palette(highlight); }
QTreeWidget#transfers { border: none; outline: none; }
QHeaderView::section { padding: 9px 6px; }
QPushButton#add { background: palette(highlight); color: palette(highlighted-text);
    border: 1px solid palette(highlight); border-radius: 6px; font-weight: 600; padding: 8px 14px; }
QPushButton#filter { padding: 5px 10px; border: 1px solid transparent; border-radius: 6px; background: transparent; }
QPushButton#filter:checked { color: palette(highlighted-text); background: palette(highlight); }
QPushButton#filter:hover:!checked { background: palette(alternate-base); }
QProgressBar#transferProgress { min-height: 5px; max-height: 5px; padding: 0; margin: 0;
    border: none; background: palette(alternate-base); border-radius: 2px; }
QProgressBar#transferProgress::chunk { background: palette(highlight); border-radius: 3px; }
"""

SELECTED_PROGRESS = """
QLabel { color: palette(highlighted-text); }
QProgressBar#transferProgress { background: palette(midlight); }
QProgressBar#transferProgress::chunk { background: palette(highlighted-text); }
"""


def size_text(value):
    value = max(0, value)
    for unit in ('B', 'KiB', 'MiB', 'GiB', 'TiB'):
        if value < 1024 or unit == 'TiB':
            return f'{value:.0f} {unit}' if unit == 'B' else f'{value:.1f} {unit}'
        value /= 1024


def label(text='', name=''):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(name)
    return widget


def button(text, icon, slot):
    widget = QPushButton(QIcon.fromTheme(icon), tr(text))
    widget.clicked.connect(slot)
    return widget


class DropGraphic(QWidget):
    """The empty drop target uses the current theme's highlight color."""
    def __init__(self):
        super().__init__()
        self.setFixedSize(168, 78)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        accent = self.palette().color(QPalette.ColorRole.Highlight)
        dim = QColor(accent)
        dim.setAlpha(108)
        tint = QColor(accent)
        tint.setAlpha(24)
        p.setPen(QPen(dim, 1.5))
        for node, edge in [((14, 49), (60, 39)), ((36, 14), (60, 32)),
                           ((140, 16), (108, 35)), ((154, 53), (108, 41))]:
            p.drawLine(QPointF(*node), QPointF(*edge))
            p.setBrush(self.palette().base())
            p.drawEllipse(QPointF(*node), 4, 4)
        p.setBrush(tint)
        p.drawRoundedRect(QRectF(58, 11, 52, 52), 16, 16)
        p.setPen(QPen(accent, 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath(QPointF(84, 23))
        path.lineTo(84, 41)
        path.moveTo(77, 35)
        path.lineTo(84, 42)
        path.lineTo(91, 35)
        path.moveTo(72, 43)
        path.lineTo(72, 48)
        path.lineTo(96, 48)
        path.lineTo(96, 43)
        p.drawPath(path)


class AddDialog(QDialog):
    def __init__(self, parent, inputs, folder, clipboard=''):
        super().__init__(parent)
        self.inputs = inputs
        self.setWindowTitle(tr('Add transfer'))
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)
        self.link = None
        if inputs:
            titles = [tr('Magnet link') if value.lower().startswith('magnet:') else Path(value).name
                      for value in inputs]
            description = label('\n'.join(titles[:4]), 'emptyTitle')
            description.setWordWrap(True)
            layout.addWidget(description)
            if len(inputs) == 1:
                try:
                    kind, source = next(sources(inputs[0]))
                    params = parameters(kind, source)
                    if params.ti:
                        description.setText(params.ti.name())
                        files = params.ti.num_files()
                        count = tr('%1 file' if files == 1 else '%1 files').replace('%1', str(files))
                        layout.addWidget(label(f'{size_text(params.ti.total_size())}  ·  {count}', 'muted'))
                    elif inputs[0].lower().startswith('magnet:'):
                        description.setText(params.name or tr('Magnet link'))
                except (OSError, ValueError, RuntimeError):
                    pass  # Adding the batch reports individual source errors.
            if len(titles) > 4:
                layout.addWidget(label(tr('%1 more').replace('%1', str(len(titles)-4)), 'muted'))
        else:
            layout.addWidget(label(tr('Magnet link')))
            self.link = QLineEdit()
            self.link.setPlaceholderText('magnet:?xt=…')
            if clipboard.strip().lower().startswith('magnet:?'):
                self.link.setText(clipboard.strip())
            layout.addWidget(self.link)
        layout.addWidget(label(tr('Save to')))
        row = QHBoxLayout()
        self.folder = QLineEdit(str(folder))
        row.addWidget(self.folder, 1)
        row.addWidget(button('Browse…', 'folder-open', self.browse))
        layout.addLayout(row)
        self.issue = label()
        self.issue.setWordWrap(True)
        self.issue.hide()
        layout.addWidget(self.issue)
        controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok)
        controls.button(QDialogButtonBox.StandardButton.Ok).setText(tr('Add transfer'))
        controls.accepted.connect(self.accept)
        controls.rejected.connect(self.reject)
        layout.addWidget(controls)

    def browse(self):
        directory = QFileDialog.getExistingDirectory(self, tr('Select download folder'), self.folder.text())
        if directory:
            self.folder.setText(directory)

    def accept(self):
        if not self.folder.text().strip() or not Path(self.folder.text()).expanduser().is_absolute():
            self.issue.setText(tr('Choose an absolute download folder.'))
        elif self.link is not None and not self.link.text().strip().lower().startswith('magnet:?'):
            self.issue.setText(tr('Paste a magnet link beginning with magnet:?.'))
        else:
            if self.link is not None:
                try:
                    parameters('magnet', self.link.text().strip().encode('utf-8'))
                except (ValueError, RuntimeError) as error:
                    self.issue.setText(str(error))
                    self.issue.show()
                    return
            super().accept()
            return
        self.issue.show()


class ProgressCell(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 3, 10, 6)
        layout.setSpacing(2)
        self.caption = label()
        self.bar = QProgressBar()
        self.bar.setObjectName('transferProgress')
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(5)
        layout.addWidget(self.caption)
        layout.addWidget(self.bar)

    def update_progress(self, status):
        progress = status.progress if status and status.has_metadata else 0
        self.bar.setValue(int(progress * 1000))
        self.caption.setText(f'{int(progress * 100)}%' if status and status.has_metadata else '—')
        self.setToolTip(f'{size_text(status.total_wanted_done)} / {size_text(status.total_wanted)}'
                        if status and status.has_metadata else '')


def phase(item, status):
    if item.error or (status and status.errc.value()):
        return 'Error'
    if item.paused:
        return 'Paused'
    if status is None:
        return 'Waiting'
    if str(status.state) in ('checking_files', 'checking_resume_data'):
        return 'Checking files'
    if not status.has_metadata:
        return 'Getting metadata'
    if status.is_seeding or status.is_finished:
        return 'Seeding'
    return 'Downloading' if status.num_peers else 'Finding peers'


class TorrentWindow(QWidget):
    def __init__(self, engine):
        super().__init__()
        self.engine = engine
        self.rows = {}
        self.pending = deque()
        self.dialog = None
        self.filter = 'All'
        self.setObjectName('torrentWindow')
        self.setWindowTitle(tr('Fusion Torrents'))
        self.setAcceptDrops(True)
        self.setMinimumSize(690, 390)
        self.resize(900, 520)
        self.setStyleSheet(STYLE)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 18, 20, 14)
        outer.setSpacing(13)

        top = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(QIcon(str(ICON)).pixmap(40, 40))
        top.addWidget(logo)
        top.addSpacing(4)
        top.addWidget(label(tr('Fusion Torrents'), 'appTitle'))
        top.addStretch()
        top.addWidget(button('Add magnet…', 'insert-link', lambda: self.offer([])))
        add = button('Open torrent…', 'document-open', self.pick)
        add.setObjectName('add')
        top.addWidget(add)
        outer.addLayout(top)

        filters = QHBoxLayout()
        self.filters = QButtonGroup(self)
        for name in ('All', 'Downloading', 'Seeding', 'Paused'):
            choice = QPushButton(tr(name))
            choice.setObjectName('filter')
            choice.setCheckable(True)
            choice.setChecked(name == self.filter)
            self.filters.addButton(choice)
            choice.clicked.connect(lambda checked=False, value=name: self.set_filter(value))
            filters.addWidget(choice)
        filters.addStretch()
        self.rates = label('', 'rates')
        self.rates.setToolTip(tr('Total download and upload speeds'))
        filters.addWidget(self.rates)
        outer.addLayout(filters)

        library = self.library = QFrame()
        library.setObjectName('library')
        content = QVBoxLayout(library)
        content.setContentsMargins(2, 2, 2, 2)
        self.pages = QStackedWidget()
        content.addWidget(self.pages)
        outer.addWidget(library, 1)
        self.tree = QTreeWidget()
        self.tree.setObjectName('transfers')
        self.tree.setRootIsDecorated(False)
        self.tree.setIndentation(0)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tree.setHeaderLabels([tr(name) for name in ('Transfer', 'Progress', 'Status', 'Down', 'Up', 'Peers')])
        header = self.tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column, width in enumerate((116, 125, 85, 85, 54), 1):
            header.resizeSection(column, width)
        self.tree.itemSelectionChanged.connect(self.selection_changed)
        self.pages.addWidget(self.tree)
        empty = QWidget()
        empty.setObjectName('empty')
        blank = QVBoxLayout(empty)
        blank.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.graphic = DropGraphic()
        blank.addWidget(self.graphic, 0, Qt.AlignmentFlag.AlignHCenter)
        self.empty_title = label('', 'emptyTitle')
        self.empty_hint = label('', 'muted')
        for widget in (self.empty_title, self.empty_hint):
            widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
            blank.addWidget(widget)
        self.pages.addWidget(empty)

        bottom = QHBoxLayout()
        self.count = label('', 'muted')
        bottom.addWidget(self.count, 1)
        self.pause = button('Pause', 'media-playback-pause', self.toggle)
        self.open_folder = button('Open folder', 'folder-open', self.open_destination)
        self.remove_button = button('Remove…', 'list-remove', self.remove)
        for widget in (self.pause, self.open_folder, self.remove_button):
            bottom.addWidget(widget)
        outer.addLayout(bottom)
        self.notice = label()
        self.notice.setWordWrap(True)
        self.notice.hide()
        outer.addWidget(self.notice)
        QShortcut(QKeySequence.StandardKey.Open, self, activated=self.pick)
        QShortcut(QKeySequence('Ctrl+L'), self, activated=lambda: self.offer([]))
        QShortcut(QKeySequence.StandardKey.Delete, self.tree, activated=self.remove)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(750)
        self.refresh()

    def set_filter(self, value):
        self.filter = value
        self.refresh()

    def refresh(self):
        self.engine.poll()
        visible = down = up = 0
        for key, item in self.engine.items.items():
            if key not in self.rows:
                row = QTreeWidgetItem()
                row.setData(0, Qt.ItemDataRole.UserRole, key)
                row.setSizeHint(0, QSize(0, 48))
                self.tree.insertTopLevelItem(0, row)
                progress = ProgressCell()
                self.tree.setItemWidget(row, 1, progress)
                self.rows[key] = row, progress
            row, progress = self.rows[key]
            status = item.handle.status() if item.handle else None
            state = phase(item, status)
            title = (status.name if status else '') or item.name
            row.setText(0, title)
            row.setToolTip(0, title + '\n' + str(item.folder))
            progress.update_progress(status)
            row.setText(2, tr(state))
            row.setToolTip(2, item.error or (status.errc.message() if state == 'Error' and status else ''))
            rx = status.download_payload_rate if status else 0
            tx = status.upload_payload_rate if status else 0
            down += rx
            up += tx
            row.setText(3, size_text(rx)+'/s' if rx else '—')
            row.setText(4, size_text(tx)+'/s' if tx else '—')
            row.setText(5, str(status.num_peers) if status else '—')
            group = state if state in ('Seeding', 'Paused', 'Error') else 'Downloading'
            show = self.filter in ('All', group)
            row.setHidden(not show)
            visible += show
        total = len(self.engine.items)
        self.pages.setCurrentIndex(0 if visible else 1)
        self.graphic.setVisible(not total)
        self.empty_title.setText(tr('Drop a torrent here') if not total else tr('No matching transfers'))
        self.empty_hint.setText(tr('Open a .torrent file or add a magnet link.') if not total else '')
        self.rates.setText(f'↓  {size_text(down)}/s     ↑  {size_text(up)}/s')
        self.count.setText(tr('%1 transfer' if total == 1 else '%1 transfers').replace('%1', str(total)))
        if self.engine.storage_error:
            self.message(tr('Could not save transfer progress.')+' '+self.engine.storage_error)
        self.update_actions()

    def selected(self):
        chosen = self.tree.selectedItems()
        return self.engine.items.get(chosen[0].data(0, Qt.ItemDataRole.UserRole)) if chosen and not chosen[0].isHidden() else None

    def selection_changed(self):
        for row, progress in self.rows.values():
            style = SELECTED_PROGRESS if row.isSelected() else ''
            if progress.styleSheet() != style:
                progress.setStyleSheet(style)
        self.update_actions()

    def update_actions(self):
        item = self.selected()
        resume = item and (item.paused or item.error or (item.handle and item.handle.status().errc.value()))
        self.pause.setText(tr('Resume' if resume else 'Pause'))
        self.pause.setIcon(QIcon.fromTheme('media-playback-start' if resume else 'media-playback-pause'))
        for widget in (self.pause, self.open_folder, self.remove_button):
            widget.setEnabled(item is not None)

    def message(self, text):
        self.notice.setText(text)
        self.notice.setVisible(bool(text))

    def pick(self):
        files, _ = QFileDialog.getOpenFileNames(self, tr('Open torrent'), '',
                                                tr('Torrent and magnet files (*.torrent *.magnet);;All files (*)'))
        if files:
            self.offer(files)

    def offer(self, inputs):
        self.pending.append(inputs)
        self.next_dialog()

    def next_dialog(self):
        if self.dialog is not None or not self.pending:
            return
        inputs = self.pending.popleft()
        default = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation) or str(Path.home()/'Downloads')
        dialog = self.dialog = AddDialog(self, inputs, self.engine.destination(default),
                                         '' if inputs else QApplication.clipboard().text())
        def finish(result):
            if result == QDialog.DialogCode.Accepted:
                self.add(inputs or [dialog.link.text().strip()], Path(dialog.folder.text()).expanduser())
            self.dialog = None
            dialog.deleteLater()
            QTimer.singleShot(0, self.next_dialog)
        dialog.finished.connect(finish)
        dialog.open()

    def add(self, inputs, destination):
        errors = []
        last = None
        duplicate = False
        for value in inputs:
            try:
                for kind, data in sources(value):
                    try:
                        last, added = self.engine.add(kind, data, destination)
                        duplicate |= not added
                    except (OSError, ValueError, RuntimeError, sqlite3.Error) as error:
                        errors.append(str(error))
            except (OSError, ValueError) as error:
                errors.append(str(error))
        if last:
            try:
                self.engine.remember_destination(destination)
            except sqlite3.Error as error:
                errors.append(str(error))
            self.filters.buttons()[0].setChecked(True)
            self.set_filter('All')
            self.tree.setCurrentItem(self.rows[last.key][0])
        if duplicate:
            errors.append(tr('Already in your transfer list.'))
        self.message('\n'.join(dict.fromkeys(errors)))

    def toggle(self):
        item = self.selected()
        if item:
            try:
                self.engine.set_paused(item, not (item.paused or item.error or
                                                  (item.handle and item.handle.status().errc.value())))
                self.message('')
            except (OSError, ValueError, RuntimeError, sqlite3.Error) as error:
                self.message(str(error))
            self.refresh()

    def open_destination(self):
        item = self.selected()
        if item and (not item.folder.is_dir() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(item.folder)))):
            self.message(tr('Could not open the download folder.'))

    def remove(self):
        item = self.selected()
        if not item:
            return
        if QMessageBox.question(self, tr('Remove transfer'), tr('Remove this transfer from the list? Downloaded files will be kept.'),
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                                QMessageBox.StandardButton.Cancel) != QMessageBox.StandardButton.Yes:
            return
        try:
            self.engine.remove(item)
        except (sqlite3.Error, RuntimeError) as error:
            self.message(str(error))
            return
        row, _ = self.rows.pop(item.key)
        self.tree.takeTopLevelItem(self.tree.indexOfTopLevelItem(row))
        self.refresh()

    def drop_highlight(self, active):
        self.library.setProperty('dropTarget', active)
        self.library.style().unpolish(self.library)
        self.library.style().polish(self.library)
        self.library.update()

    def dragEnterEvent(self, event):
        data = event.mimeData()
        if data.hasUrls():
            accept = all(url.scheme().lower() == 'magnet' or
                         (url.isLocalFile() and Path(url.toLocalFile()).suffix.lower() in ('.torrent', '.magnet'))
                         for url in data.urls())
        else:
            accept = data.text().strip().lower().startswith('magnet:?')
        if accept:
            self.drop_highlight(True)
            event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        self.drop_highlight(False)
        event.accept()

    def dropEvent(self, event):
        self.drop_highlight(False)
        data = event.mimeData()
        values = [url.toLocalFile() if url.isLocalFile() else url.toString(QUrl.ComponentFormattingOption.FullyEncoded)
                  for url in data.urls()] or [data.text().strip()]
        self.offer(values)
        event.acceptProposedAction()
