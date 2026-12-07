"""A month grid with compact headers and directly editable day notes."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from language.fusion_language import tr as tr_ui
from datetime import date, timedelta
import sqlite3

from PyQt6.QtCore import (QAbstractTableModel, QDate, QLocale, QEvent, QModelIndex,
                         QPersistentModelIndex, QRect, Qt, QTimer, pyqtSignal)
from PyQt6.QtGui import QColor, QFont, QPalette, QPen, QTextOption
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QHBoxLayout, QHeaderView,
    QPlainTextEdit, QPushButton, QSpinBox, QStyledItemDelegate, QStyle,
    QTableView, QVBoxLayout, QWidget)

from .store import Store

EDIT = Qt.ItemDataRole.EditRole
DAY = Qt.ItemDataRole.UserRole


class MonthModel(QAbstractTableModel):
    saved = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, store):
        super().__init__()
        self.store = store
        self.notes = {}
        self.days = []
        self.year, self.month = date.today().year, date.today().month
        self.set_month(self.year, self.month)

    def rowCount(self, parent=QModelIndex()): return 0 if parent.isValid() else 6
    def columnCount(self, parent=QModelIndex()): return 0 if parent.isValid() else 7

    def set_month(self, year, month):
        first = date(year, month, 1)
        start = first - timedelta(days=first.weekday())
        self.beginResetModel()
        self.year, self.month = year, month
        self.days = []
        for index in range(42):
            try: self.days.append(start+timedelta(days=index))
            except OverflowError: self.days.append(None)
        self.endResetModel()

    def reload(self):
        try:
            notes = self.store.all()
        except (OSError, ValueError, sqlite3.Error) as error:
            self.failed.emit('Could not read calendar notes: '+str(error)); return False
        if notes != self.notes:
            self.notes = notes
            self.dataChanged.emit(self.index(0, 0), self.index(5, 6))
        return True

    def day(self, index):
        return self.days[index.row()*7+index.column()] if index.isValid() else None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        day = self.day(index)
        if day is None: return None
        note = self.notes.get(day.isoformat())
        text = note.text if note else ''
        if role == DAY: return day
        if role in (Qt.ItemDataRole.DisplayRole, EDIT): return text
        if role in (Qt.ItemDataRole.ToolTipRole, Qt.ItemDataRole.AccessibleTextRole):
            return QLocale().toString(QDate(day.year, day.month, day.day), QLocale.FormatType.LongFormat)+'\n'+(text or tr_ui('Double-click or start typing to add a note.'))

    def flags(self, index):
        if self.day(index) is None: return Qt.ItemFlag.NoItemFlags
        return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEditable

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole:
            if orientation == Qt.Orientation.Horizontal:
                return tr_ui(('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')[section])
            return str(self.days[section*7].isocalendar().week) if self.days[section*7] else ''
        if role == Qt.ItemDataRole.ToolTipRole and orientation == Qt.Orientation.Vertical:
            return tr_ui('Week {number}').format(number=self.headerData(section, orientation))

    def save(self, index, text, revision):
        day = self.day(index)
        if day is None: return False
        try:
            self.store.save(day, text, expected=revision)
        except (OSError, ValueError, sqlite3.Error) as error:
            self.failed.emit('Note not saved: '+str(error)); return False
        self.reload()
        self.saved.emit(day.isoformat())
        return True

    def setData(self, index, value, role=EDIT):
        if role != EDIT or self.day(index) is None: return False
        note = self.notes.get(self.day(index).isoformat())
        return self.save(index, value, note.revision if note else '')


class NoteDelegate(QStyledItemDelegate):
    editing = pyqtSignal(bool)

    def __init__(self, parent):
        super().__init__(parent)
        self.editor = None
        self.index = QPersistentModelIndex()

    def paint(self, painter, option, index):
        day = index.data(DAY)
        if day is None: return
        palette = option.palette
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        outside = day.month != index.model().month
        painter.save()
        painter.setClipRect(option.rect)
        background = palette.color(QPalette.ColorRole.Base)
        if selected:
            background = palette.color(QPalette.ColorRole.Highlight); background.setAlpha(60)
        painter.fillRect(option.rect, palette.brush(QPalette.ColorRole.Base))
        painter.fillRect(option.rect.adjusted(1, 1, -1, -1), background)
        border = palette.color(QPalette.ColorRole.Mid); border.setAlpha(65)
        painter.setPen(QPen(border, 1))
        painter.drawLine(option.rect.bottomLeft(), option.rect.bottomRight())
        painter.drawLine(option.rect.topRight(), option.rect.bottomRight())
        number = QRect(option.rect.right()-34, option.rect.top()+6, 26, 24)
        color = palette.color(QPalette.ColorRole.PlaceholderText if outside else
                              QPalette.ColorRole.Link if day.weekday() >= 5 else QPalette.ColorRole.Text)
        if day == date.today():
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(palette.brush(QPalette.ColorRole.Highlight))
            painter.drawRoundedRect(number, 8, 8)
            color = palette.color(QPalette.ColorRole.HighlightedText)
        font = QFont(option.font); font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font); painter.setPen(color)
        painter.drawText(number, Qt.AlignmentFlag.AlignCenter, str(day.day))
        font.setWeight(QFont.Weight.Normal); painter.setFont(font)
        painter.setPen(palette.color(QPalette.ColorRole.PlaceholderText if outside else QPalette.ColorRole.Text))
        area = option.rect.adjusted(10, 34, -10, -6)
        text_option = QTextOption(); text_option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        painter.drawText(area.toRectF(), index.data(EDIT) or '', text_option)
        if selected:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(palette.color(QPalette.ColorRole.Highlight), 1.5))
            painter.drawRect(option.rect.adjusted(1, 1, -2, -2))
        painter.restore()

    def createEditor(self, parent, option, index):
        editor = QPlainTextEdit(parent)
        editor.setObjectName('calendarNoteEditor')
        editor.setPlaceholderText(tr_ui('Write a note…'))
        editor.setAccessibleName(tr_ui('Note for ')+QLocale().toString(QDate(index.data(DAY)), QLocale.FormatType.LongFormat))
        editor.setTabChangesFocus(True)
        editor.setStyleSheet('QPlainTextEdit { padding: 4px; border: 1px solid palette(highlight); }')
        note = index.model().notes.get(index.data(DAY).isoformat())
        editor.setProperty('revision', note.revision if note else '')
        self.editor, self.index = editor, QPersistentModelIndex(index)
        editor.textChanged.connect(lambda: self.editing.emit(True))
        return editor

    def setEditorData(self, editor, index):
        editor.setPlainText(index.data(EDIT) or '')
        cursor = editor.textCursor(); cursor.movePosition(cursor.MoveOperation.End); editor.setTextCursor(cursor)

    def updateEditorGeometry(self, editor, option, index):
        editor.setGeometry(option.rect.adjusted(3, 32, -3, -3))

    def finish(self, cancel=False):
        editor = self.editor
        if editor is None: return True
        if not cancel and self.index.isValid():
            if not self.index.model().save(QModelIndex(self.index), editor.toPlainText(), editor.property('revision')):
                return False
        self.editor = None
        self.closeEditor.emit(editor, self.EndEditHint.RevertModelCache if cancel else self.EndEditHint.NoHint)
        self.editing.emit(False)
        return True

    def eventFilter(self, editor, event):
        if editor is self.editor:
            if event.type() == QEvent.Type.KeyPress:
                if event.key() == Qt.Key.Key_Escape:
                    self.finish(cancel=True); return True
                if event.key() in (Qt.Key.Key_Enter, Qt.Key.Key_Return) and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                    self.finish(); return True
                if event.key() in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab):
                    self.finish(); return True
                # Enter inserts a new line instead of committing the delegate.
                if event.key() in (Qt.Key.Key_Enter, Qt.Key.Key_Return): return False
            if event.type() == QEvent.Type.FocusOut:
                self.finish(); return False
        return super().eventFilter(editor, event)


class DayTable(QTableView):
    def mousePressEvent(self, event):
        delegate = self.itemDelegate()
        if delegate.editor is not None and self.indexAt(event.pos()) != QModelIndex(delegate.index):
            if not delegate.finish():
                event.ignore(); return
        super().mousePressEvent(event)


class NoteCalendar(QWidget):
    selectionChanged = pyqtSignal()
    saved = pyqtSignal(str)
    failed = pyqtSignal(str)
    editing = pyqtSignal(bool)

    def __init__(self, store=None):
        super().__init__()
        self.model = MonthModel(store or Store())
        self.model.saved.connect(self.saved)
        self.model.failed.connect(self.failed)
        self.selected = date.today()
        layout = QVBoxLayout(self); layout.setContentsMargins(0, 0, 0, 0); layout.setSpacing(8)
        controls = QHBoxLayout()
        previous = QPushButton('‹'); previous.setAccessibleName(tr_ui('Previous month')); previous.setFixedWidth(38)
        previous.clicked.connect(lambda: self.shift(-1)); controls.addWidget(previous); controls.addStretch()
        self.month = QComboBox(); self.month.setAccessibleName(tr_ui('Month'))
        self.month.addItems([QLocale().monthName(m) for m in range(1, 13)])
        self.month.setMinimumWidth(140); self.month.setCurrentIndex(self.selected.month-1)
        controls.addWidget(self.month)
        self.year = QSpinBox(); self.year.setRange(1, 9999); self.year.setValue(self.selected.year)
        self.year.setAccessibleName(tr_ui('Year')); self.year.setFixedWidth(88); controls.addWidget(self.year)
        controls.addStretch()
        following = QPushButton('›'); following.setAccessibleName(tr_ui('Next month')); following.setFixedWidth(38)
        following.clicked.connect(lambda: self.shift(1)); controls.addWidget(following)
        layout.addLayout(controls)
        self.table = DayTable(); self.table.setObjectName('calendarDays')
        self.table.setModel(self.model)
        self.delegate = NoteDelegate(self.table); self.table.setItemDelegate(self.delegate)
        self.delegate.editing.connect(self.editing)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed |
                                   QAbstractItemView.EditTrigger.AnyKeyPressed)
        self.table.setShowGrid(False); self.table.setWordWrap(True)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setFixedHeight(28)
        self.table.verticalHeader().setFixedWidth(36)
        for header in (self.table.horizontalHeader(), self.table.verticalHeader()):
            header.setMinimumSectionSize(20)
            header.setStyleSheet('QHeaderView::section { padding: 2px 4px; font-weight: 400; }')
            header.setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        self.table.selectionModel().currentChanged.connect(self.selection)
        layout.addWidget(self.table, 1)
        self.month.currentIndexChanged.connect(lambda _: self.navigate(self.year.value(), self.month.currentIndex()+1))
        self.year.valueChanged.connect(lambda _: self.navigate(self.year.value(), self.month.currentIndex()+1))
        self.setMinimumSize(360, 340)
        self.setSelectedDate(QDate.currentDate())

    def refresh(self):
        if self.delegate.editor is None: self.model.reload()
        self.table.viewport().update()

    def finish(self): return self.delegate.finish()

    def selection(self, index, previous):
        day = index.data(DAY)
        if day is not None:
            self.selected = day
            self.selectionChanged.emit()

    def selectedDate(self): return QDate(self.selected.year, self.selected.month, self.selected.day)

    def setSelectedDate(self, value):
        if not value.isValid() or not 1 <= value.year() <= 9999: return False
        if not self.navigate(value.year(), value.month()): return False
        self.selected = date(value.year(), value.month(), value.day())
        number = self.model.days.index(self.selected)
        self.table.setCurrentIndex(self.model.index(number//7, number%7))
        return True

    def navigate(self, year, month):
        if not self.finish():
            self.sync_controls(); return False
        self.model.set_month(year, month)
        self.sync_controls(); self.refresh()
        return True

    def sync_controls(self):
        for widget, value, setter in ((self.month, self.model.month-1, self.month.setCurrentIndex),
                                      (self.year, self.model.year, self.year.setValue)):
            blocked = widget.blockSignals(True); setter(value); widget.blockSignals(blocked)

    def shift(self, delta):
        index = max(0, min(9999*12-1, (self.model.year-1)*12+self.model.month-1+delta))
        year, month = divmod(index, 12)
        self.navigate(year+1, month+1)

    def showToday(self): self.setSelectedDate(QDate.currentDate())

    def hideEvent(self, event):
        self.finish()
        super().hideEvent(event)
