"""Fixed-column favorite tiles with native Qt drag/drop and keyboard navigation."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from language.fusion_language import tr as tr_ui
import json
import uuid

from PyQt6.QtCore import Qt, QPoint, QRect, QRectF, QMimeData, QTimer, QPropertyAnimation, pyqtProperty, pyqtSignal
from PyQt6.QtGui import QColor, QDrag, QPainter, QPen, QFont, QCursor, QPalette
from PyQt6.QtWidgets import QApplication, QScrollArea, QWidget, QPushButton, QToolButton

import favorite_layout as layout
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'theme'))
import runtime as theme_runtime
from launcher_surfaces import StripImage, paint_group

MIME = 'application/x-xetal-favorite-layout'
HEADER = 34
GROUP_GAP = 24
STRIDE = layout.COLUMN_WIDTH + layout.COLUMN_GAP


class Draggable(QPushButton):
    def __init__(self, board, kind, ident, parent):
        super().__init__(parent)
        self.board, self.kind, self.ident = board, kind, ident
        self.origin = None
        self.dragged = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self.context)

    def context(self, point):
        signal = self.board.appMenuRequested if self.kind == 'tile' else self.board.groupMenuRequested
        signal.emit(self.ident, self.mapToGlobal(point if point.x() >= 0 else self.rect().center()))

    def mousePressEvent(self, event):
        self.origin = event.position().toPoint() if event.button() == Qt.MouseButton.LeftButton else None
        self.dragged = False
        if self.kind == 'group':
            self.board.selected_group = self.ident
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if (self.origin is not None and event.buttons() & Qt.MouseButton.LeftButton
                and (event.position().toPoint() - self.origin).manhattanLength() >= QApplication.startDragDistance()):
            self.dragged = True
            self.setDown(False)
            drag = QDrag(self.board)
            drag.setMimeData(self.board.mime(self.kind, self.ident))
            drag.setPixmap(self.grab())
            drag.setHotSpot(self.origin)
            self.origin = None
            self.board.begin_drag(self.kind, self.ident)
            try:
                drag.exec(Qt.DropAction.MoveAction)
            finally:
                self.board.end_drag()
                drag.deleteLater()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.dragged:
            self.dragged = False
            self.origin = None
            self.setDown(False)
            event.accept()
            return
        self.origin = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if self.kind == 'group' and event.button() == Qt.MouseButton.LeftButton:
            self.board.renameRequested.emit(self.ident)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class GroupHeader(Draggable):
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        paint_group(p, QRectF(self.rect()), self.board.colors, self.board.design_name,
                    self.board.surfaces['group_opacity'], self.board.strip_image.frame,
                    self.hasFocus(), self.underMouse())
        font = QFont(theme_runtime.ui_font(theme_runtime.launcher_design())); font.setPixelSize(13); font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font); p.setPen(QColor(self.board.colors['Text']))
        text = p.fontMetrics().elidedText(self.text().replace('&&', '&'), Qt.TextElideMode.ElideRight, self.width() - 44)
        p.drawText(self.rect().adjusted(6, 0, -38, 0), Qt.AlignmentFlag.AlignVCenter, text)


class Tile(Draggable):
    def __init__(self, board, ident, size, parent):
        super().__init__(board, 'tile', ident, parent)
        self.size_name = size
        self.amount = 0.0
        self.floating_click = False
        self.animation = QPropertyAnimation(self, b'glow', self)
        self.animation.setDuration(160)
        self.clicked.connect(lambda: board.activated.emit(ident, self.floating_click))
        self.setAccessibleName(board.items[ident]['name'])
        self.setToolTip(board.items[ident]['tooltip'])

    def mouseReleaseEvent(self, event):
        # Keep Qt's normal click/drag handling; the override belongs to this
        # mouse release only, never a later keyboard activation or plain click.
        self.floating_click = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        try:
            super().mouseReleaseEvent(event)
        finally:
            self.floating_click = False

    @pyqtProperty(float)
    def glow(self):
        return self.amount

    @glow.setter
    def glow(self, value):
        self.amount = value
        self.update()

    def enterEvent(self, event):
        self.animation.stop()
        self.animation.setStartValue(self.amount)
        self.animation.setEndValue(1.0)
        self.animation.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.animation.stop()
        self.animation.setStartValue(self.amount)
        self.animation.setEndValue(0.0)
        self.animation.start()
        super().leaveEvent(event)

    def focusInEvent(self, event):
        self.board.select(self.ident)
        super().focusInEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down):
            self.board.navigate(self.ident, event.key())
            event.accept()
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.click()
            event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event):
        data = self.board.items.get(self.ident)
        if data is None:
            return
        painter = QPainter(self)
        self.board.draw_tile(painter, self.rect(), data['icon'], data['name'], data['hotkeys'],
                             self.board.selected == self.ident, self.amount, self.size_name == 'small')


class Canvas(QWidget):
    def __init__(self, board):
        super().__init__()
        self.board = board
        self.setAcceptDrops(True)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda point: board.backgroundMenuRequested.emit(
            max(0, point.x() // STRIDE), self.mapToGlobal(point)))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setFont(QFont(theme_runtime.ui_font(theme_runtime.launcher_design()), 10))
        palette = self.palette()
        outline = palette.color(QPalette.ColorRole.Mid)
        text = palette.color(QPalette.ColorRole.PlaceholderText)
        accent = palette.color(QPalette.ColorRole.Link)
        for column, rect in self.board.empty_columns.items():
            painter.setPen(QPen(outline, 1, Qt.PenStyle.DashLine))
            painter.drawRoundedRect(QRectF(rect).adjusted(5, 4, -5, -4), 10, 10)
            painter.setPen(text)
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, '+  Add a group\nDrop a tile or group here')
        for group in self.board.regions:
            if group['empty']:
                painter.setPen(QPen(outline, 1, Qt.PenStyle.DashLine))
                painter.drawRoundedRect(QRectF(group['body']).adjusted(5, 4, -5, -4), 10, 10)
                painter.setPen(text)
                painter.drawText(group['body'], Qt.AlignmentFlag.AlignCenter, 'Drag favorites here')
        if self.board.drop_hint:
            painter.setPen(QPen(accent, 2))
            tint = QColor(accent)
            tint.setAlpha(24)
            painter.setBrush(tint)
            painter.drawRoundedRect(QRectF(self.board.drop_hint).adjusted(2, 2, -2, -2), 7, 7)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            for column, rect in self.board.empty_columns.items():
                if rect.contains(event.position().toPoint()):
                    self.board.newGroupRequested.emit(column)
                    return
        super().mouseReleaseEvent(event)

    def dragEnterEvent(self, event):
        if self.board.payload(event.mimeData()):
            event.setDropAction(Qt.DropAction.MoveAction)
            event.accept()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        payload = self.board.payload(event.mimeData())
        if payload:
            self.board.hover_drop(payload, event.position().toPoint())
            event.setDropAction(Qt.DropAction.MoveAction)
            event.accept()
        else:
            event.ignore()

    def dragLeaveEvent(self, event):
        self.board.clear_drop()
        event.accept()

    def dropEvent(self, event):
        payload = self.board.payload(event.mimeData())
        target = self.board.drop_target(payload, event.position().toPoint()) if payload else None
        self.board.clear_drop()
        if target:
            event.setDropAction(Qt.DropAction.MoveAction)
            event.accept()
            self.board.pending_drop = (payload, target)
            if not self.board.dragging:
                self.board.flush_drop()
        else:
            event.ignore()


class TrashTarget(QWidget):
    """Unpin a tile from this board; never delete its app or shortcut."""
    def __init__(self, board, parent=None):
        super().__init__(parent)
        self.board = board
        self.highlighted = False
        self.setFixedSize(32, 32)
        self.setAcceptDrops(True)
        self.setAccessibleName(tr_ui('Remove from Favorites'))
        self.setToolTip(tr_ui('Drop here to remove from Favorites'))
        board.dragStateChanged.connect(self.drag_state)
        self.hide()

    def drag_state(self, active):
        self.highlighted = False
        self.setVisible(active and self.board.drag_kind == 'tile')
        self.update()

    def tile(self, event):
        payload = self.board.payload(event.mimeData())
        if (self.board.dragging and self.board.drag_kind == 'tile' and payload
                and payload['kind'] == 'tile' and payload['id'] == self.board.drag_id):
            return payload
        return None

    def dragEnterEvent(self, event):
        self.dragMoveEvent(event)

    def dragMoveEvent(self, event):
        self.highlighted = bool(self.tile(event))
        if self.highlighted:
            self.board.clear_drop()
            event.setDropAction(Qt.DropAction.MoveAction)
            event.accept()
        else:
            event.ignore()
        self.update()

    def dragLeaveEvent(self, event):
        self.highlighted = False
        self.update()
        event.accept()

    def dropEvent(self, event):
        payload = self.tile(event)
        self.highlighted = False
        self.update()
        if not payload:
            event.ignore()
            return
        # Wait until QDrag returns before rebuilding/deleting the source tile.
        self.board.pending_drop = None
        self.board.pending_unpin = payload['id']
        self.board.clear_drop()
        event.setDropAction(Qt.DropAction.MoveAction)
        event.accept()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = self.palette().color(QPalette.ColorRole.Text)
        if self.highlighted:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self.palette().color(QPalette.ColorRole.Highlight))
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 7, 7)
            color = self.palette().color(QPalette.ColorRole.HighlightedText)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(color, 1.6, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawRoundedRect(QRectF(10, 11, 12, 14), 2, 2)
        painter.drawLine(8, 11, 24, 11)
        painter.drawRoundedRect(QRectF(13, 7, 6, 4), 1, 1)
        painter.drawLine(14, 15, 14, 21)
        painter.drawLine(18, 15, 18, 21)


class Board(QScrollArea):
    activated = pyqtSignal(str, bool)
    selectedChanged = pyqtSignal(str)
    appMenuRequested = pyqtSignal(str, QPoint)
    groupMenuRequested = pyqtSignal(str, QPoint)
    backgroundMenuRequested = pyqtSignal(int, QPoint)
    newGroupRequested = pyqtSignal(int)
    renameRequested = pyqtSignal(str)
    dropped = pyqtSignal(object, object)
    dragStateChanged = pyqtSignal(bool)
    unpinRequested = pyqtSignal(str)

    def __init__(self, draw_tile, parent=None):
        super().__init__(parent)
        self.draw_tile = draw_tile
        self.token = uuid.uuid4().hex
        self.data = {'version': 1, 'groups': []}
        self.items, self.tiles, self.headers, self.menus = {}, {}, {}, {}
        self.regions, self.empty_columns = [], {}
        self.selected = self.selected_group = None
        self.dragging = False
        self.drag_kind = self.drag_id = self.pending_unpin = None
        self.pending_drop = self.drop_hint = self.drag_payload = None
        self.visible_columns = 1
        self.column_count = 1
        self.visibility_timer = QTimer(self)
        self.visibility_timer.setSingleShot(True)
        self.visibility_timer.timeout.connect(self.keep_column_visible)
        self.canvas = Canvas(self)
        self.setWidget(self.canvas)
        self.setWidgetResizable(False)
        self.setFrameShape(QScrollArea.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setStyleSheet('QScrollArea {background:transparent; border:0;}')
        self.horizontalScrollBar().setAccessibleName(tr_ui('Favorite group columns'))
        self.horizontalScrollBar().setSingleStep(36)
        self.scroll_timer = QTimer(self)
        self.scroll_timer.setInterval(40)
        self.scroll_timer.timeout.connect(self.auto_scroll)
        self.strip_image = StripImage(self)
        self.strip_image.changed.connect(self.update_headers)
        self.refresh_surfaces()

    def refresh_surfaces(self):
        self.design_name = theme_runtime.launcher_design()
        self.colors = theme_runtime.colors(style=self.design_name)
        self.surfaces = theme_runtime.launcher_surfaces()[self.design_name]
        self.strip_image.load(self.surfaces['group_image'])
        self.strip_image.set_enabled(bool(self.headers) and self.surfaces['group_opacity'] > 0)
        self.update_headers()
        for tile in self.tiles.values(): tile.update()

    def update_headers(self):
        for header in self.headers.values():
            if header.isVisible(): header.update()

    def set_layout(self, data, items, selected=None):
        self.data, self.items = data, items
        for widget in [*self.tiles.values(), *self.headers.values(), *self.menus.values()]:
            widget.hide()
            widget.deleteLater()
        self.tiles, self.headers, self.menus = {}, {}, {}
        for group in data['groups']:
            ident = group['id']
            header = GroupHeader(self, 'group', ident, self.canvas)
            header.setText('⠿  ' + group['title'].replace('&', '&&'))
            header.setAccessibleName(group['title'] + tr_ui(' group; drag to move'))
            header.setToolTip(tr_ui('Drag this title to move the group · Double-click to rename'))
            header.setStyleSheet('QPushButton {padding:4px 38px 4px 6px; font-size:13px; font-weight:600; color:palette(window-text);}')
            self.headers[ident] = header
            menu = QToolButton(header)
            menu.setText('⋯')
            menu.setAccessibleName(tr_ui('Options for ') + group['title'])
            menu.setToolTip(tr_ui('Rename, move or remove group'))
            menu.setStyleSheet('QToolButton {background:transparent; border:0; border-radius:5px; color:palette(placeholder-text); font-size:20px;} QToolButton:hover {background:palette(highlight); color:palette(highlighted-text);}')
            menu.clicked.connect(lambda checked=False, ident=ident, menu=menu: self.groupMenuRequested.emit(ident, menu.mapToGlobal(menu.rect().bottomLeft())))
            self.menus[ident] = menu
            for tile in group['tiles']:
                if tile['app'] in items:
                    self.tiles[tile['app']] = Tile(self, tile['app'], tile['size'], self.canvas)
        self.selected = selected if selected in self.tiles else next(iter(self.tiles), None)
        self.relayout()
        self.strip_image.set_enabled(bool(self.headers) and self.surfaces['group_opacity'] > 0)

    def update_items(self, items):
        self.items = items
        for ident, tile in self.tiles.items():
            if ident in items:
                tile.setToolTip(items[ident]['tooltip'])
                tile.update()
            else:
                tile.hide()

    def select(self, ident):
        old = self.selected
        self.selected = ident
        if old in self.tiles:
            self.tiles[old].update()
        if ident in self.tiles:
            self.tiles[ident].update()
            self.selected_group = layout.find_tile(self.data, ident)[0]['id']
            self.selectedChanged.emit(ident)

    def focus_selected(self):
        choices = [tile for tile in self.tiles.values() if not tile.isHidden()]
        target = self.tiles.get(self.selected)
        if target is None or target.isHidden():
            target = choices[0] if choices else None
        if target:
            target.setFocus()
            self.ensureWidgetVisible(target, 0, 12)

    def reveal_group(self, ident):
        header = self.headers.get(ident)
        if header is not None:
            self.selected_group = ident
            self.ensureWidgetVisible(header, 8, 12)

    def keep_column_visible(self):
        """Recover narrow/reopened layouts without changing saved columns."""
        if self.dragging:
            return
        populated = [region for region in self.regions
                     if not region['empty'] or region['id'] == self.selected_group]
        candidates = populated or self.regions
        if not candidates:
            return
        bar = self.horizontalScrollBar()
        left, width = bar.value(), self.viewport().width()
        if any(region['header'].left() >= left and
               region['header'].left() + min(layout.COLUMN_WIDTH, width) <= left + width
               for region in candidates):
            return
        selected = self.selected_group
        if selected not in {region['id'] for region in candidates} and self.selected in self.tiles:
            selected = layout.find_tile(self.data, self.selected)[0]['id']
        region = next((region for region in candidates if region['id'] == selected),
                      min(candidates, key=lambda region: region['column']))
        # Preserve vertical browsing; only an explicit group move reveals its title.
        bar.setValue(region['header'].left())

    def navigate(self, ident, key):
        origin = self.tiles[ident].geometry().center()
        horizontal = key in (Qt.Key.Key_Left, Qt.Key.Key_Right)
        direction = -1 if key in (Qt.Key.Key_Left, Qt.Key.Key_Up) else 1
        choices = []
        for app, tile in self.tiles.items():
            if app == ident or tile.isHidden():
                continue
            delta = tile.geometry().center() - origin
            forward, cross = (delta.x(), delta.y()) if horizontal else (delta.y(), delta.x())
            if forward * direction > 0:
                choices.append((abs(cross) * 3 + abs(forward), app))
        if choices:
            self.select(min(choices)[1])
            self.focus_selected()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'canvas'):
            self.relayout()

    def relayout(self):
        self.visible_columns = max(1, (self.viewport().width() + layout.COLUMN_GAP) // STRIDE)
        columns = max(self.visible_columns, max((g['column'] + 1 for g in self.data['groups']), default=1))
        self.column_count = columns
        y_positions = [0] * columns
        self.regions, self.empty_columns = [], {}
        for group in self.data['groups']:
            ident, column = group['id'], group['column']
            x, y = column * STRIDE, y_positions[column]
            placed = layout.packed([tile for tile in group['tiles'] if tile['app'] in self.items])
            height = max(layout.MEDIUM_HEIGHT, max((top + height for _, _, top, _, height in placed), default=0))
            header = QRect(x, y, layout.COLUMN_WIDTH, HEADER)
            body = QRect(x, y + HEADER, layout.COLUMN_WIDTH, height)
            self.regions.append({'id': ident, 'column': column, 'header': header, 'body': body, 'empty': not placed})
            self.headers[ident].setGeometry(x, y, layout.COLUMN_WIDTH, HEADER)
            self.menus[ident].setGeometry(layout.COLUMN_WIDTH - 34, 2, 28, HEADER - 4)
            self.headers[ident].show()
            self.menus[ident].show()
            for app, left, top, width, tile_height in placed:
                self.tiles[app].setGeometry(x + left, y + HEADER + top, width, tile_height)
                self.tiles[app].show()
            y_positions[column] = body.bottom() + 1 + GROUP_GAP
        for column in range(columns):
            if y_positions[column] == 0:
                self.empty_columns[column] = QRect(column * STRIDE, 4, layout.COLUMN_WIDTH, HEADER + layout.MEDIUM_HEIGHT)
        height = max(self.viewport().height(), max(y_positions, default=0), HEADER + layout.MEDIUM_HEIGHT)
        self.canvas.resize(max(self.viewport().width(), columns * STRIDE - layout.COLUMN_GAP), height)
        self.canvas.update()
        self.visibility_timer.start(0)

    def mime(self, kind, ident):
        mime = QMimeData()
        mime.setData(MIME, json.dumps({'token': self.token, 'kind': kind, 'id': ident}).encode())
        return mime

    def payload(self, mime):
        try:
            data = json.loads(bytes(mime.data(MIME)))
            if data.get('token') != self.token:
                return None
            valid = self.tiles if data.get('kind') == 'tile' else self.headers if data.get('kind') == 'group' else {}
            return data if data.get('id') in valid else None
        except (ValueError, TypeError, AttributeError):
            return None

    def drop_target(self, payload, point):
        column = point.x() // STRIDE
        if column < 0 or column >= self.column_count or point.y() < 0:
            return None
        groups = [g for g in self.regions if g['column'] == column]
        if payload['kind'] == 'group':
            before = next((g['id'] for g in groups if point.y() < g['body'].center().y()), None)
            return {'column': column, 'before': before}
        group = next((g for i, g in enumerate(groups)
                      if i == len(groups) - 1 or point.y() < groups[i + 1]['header'].top()), None)
        origin = group['body'].topLeft() if group else QPoint(column * STRIDE, HEADER)
        tile = layout.find_tile(self.data, payload['id'])[1]
        span = 1 if tile['size'] == 'small' else 2
        x = max(0, min(6 - span, (point.x() - origin.x()) // (layout.CELL_WIDTH * span) * span))
        y = max(0, min(4096 - span, (point.y() - origin.y()) // (layout.CELL_HEIGHT * span) * span))
        return {'column': column, 'group': group['id'] if group else None, 'cell': [x, y]}

    def hover_drop(self, payload, point):
        self.drag_payload = payload
        target = self.drop_target(payload, point)
        self.drop_hint = None
        if target:
            if payload['kind'] == 'tile':
                region = next((g for g in self.regions if g['id'] == target['group']), None)
                origin = region['body'].topLeft() if region else QPoint(target['column'] * STRIDE, HEADER)
                span = 1 if layout.find_tile(self.data, payload['id'])[1]['size'] == 'small' else 2
                x, y = target['cell']
                self.drop_hint = QRect(origin.x() + x * layout.CELL_WIDTH, origin.y() + y * layout.CELL_HEIGHT,
                                       span * layout.CELL_WIDTH, span * layout.CELL_HEIGHT)
            else:
                ident = target.get('group') or target.get('before')
                region = next((g for g in self.regions if g['id'] == ident), None)
                self.drop_hint = region['header'] if region else QRect(target['column'] * STRIDE, point.y(), layout.COLUMN_WIDTH, HEADER)
        self.canvas.update()

    def clear_drop(self):
        self.drop_hint = self.drag_payload = None
        self.canvas.update()

    def begin_drag(self, kind=None, ident=None):
        self.dragging = True
        self.drag_kind, self.drag_id = kind, ident
        self.pending_unpin = None
        self.pending_drop = None
        self.dragStateChanged.emit(True)
        self.scroll_timer.start()

    def end_drag(self):
        self.scroll_timer.stop()
        self.dragging = False
        self.clear_drop()
        self.flush_drop()
        self.dragStateChanged.emit(False)
        self.drag_kind = self.drag_id = None

    def flush_drop(self):
        if self.pending_unpin:
            ident = self.pending_unpin
            self.pending_unpin = self.pending_drop = None
            self.unpinRequested.emit(ident)
        elif self.pending_drop:
            payload, target = self.pending_drop
            self.pending_drop = None
            self.dropped.emit(payload, target)

    def auto_scroll(self):
        point = self.viewport().mapFromGlobal(QCursor.pos())
        if not self.viewport().rect().contains(point):
            return
        changed = False
        for bar, position, extent in ((self.horizontalScrollBar(), point.x(), self.viewport().width()),
                                      (self.verticalScrollBar(), point.y(), self.viewport().height())):
            delta = -18 if position < 30 else 18 if position > extent - 30 else 0
            previous = bar.value()
            bar.setValue(previous + delta)
            changed |= bar.value() != previous
        if changed and self.drag_payload:
            self.hover_drop(self.drag_payload, self.canvas.mapFromGlobal(QCursor.pos()))
