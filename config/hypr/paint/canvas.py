import math

from PyQt6.QtCore import QEvent, QPoint, QRect, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (QAbstractTextDocumentLayout, QBrush, QColor, QFont, QImage, QPainter,
                         QPalette, QPen, QPixmap, QPolygon, QRegion, QTextDocument)
from PyQt6.QtWidgets import QApplication, QFrame, QPlainTextEdit, QWidget

from language.fusion_language import tr
from .document import flood_fill
from .drawing import SELECT, SHAPES, STROKES, constrained, pixel_rect, shape, stroke


class Canvas(QWidget):
    toolChanged = pyqtSignal(str)
    colorChanged = pyqtSignal()
    textEditingChanged = pyqtSignal()
    pointerMoved = pyqtSignal(QPoint)
    measurement = pyqtSignal(QSize)
    zoomRequested = pyqtSignal(int, QPoint)
    reveal = pyqtSignal(QPoint)
    problem = pyqtSignal(str)
    margin = 12

    def __init__(self, document):
        super().__init__()
        self.doc = document
        self.tool = 'pencil'
        self.zoom = 1.0
        self.foreground, self.background = QColor('black'), QColor('white')
        self.widths = {'brush': 5, 'eraser': 12, 'spray': 16}
        self.fill_style = 'outline'
        self.text_size = 18
        self.gesture = None
        self.working = None
        self.vertices = []
        self.curve = []
        self.text_edit = None
        self.point = self.start = QPoint()
        self.ink, self.secondary = self.foreground, self.background
        self.sprayer = QTimer(self, interval=45)
        self.sprayer.timeout.connect(lambda: self.draw_segment(self.point, self.point))
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(tr('Drawing canvas'))
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        tile = QPixmap(16, 16)
        tile.fill(QColor('#f0f0f0'))
        with QPainter(tile) as p:
            for x, y in ((0, 0), (8, 8)):
                p.fillRect(x, y, 8, 8, QColor('#c8c8c8'))
        self.checker = QBrush(tile)
        self.doc.changed.connect(self.refresh)
        self.refresh()

    @property
    def width_px(self):
        return self.widths.get(self.tool, 1)

    def refresh(self):
        size = self.doc.image.size()
        if self.gesture == 'paper':
            size = size.expandedTo(self.preview.size())
        self.setMinimumSize(min(16_777_215, math.ceil(size.width()*self.zoom) + 2*self.margin),
                            min(16_777_215, math.ceil(size.height()*self.zoom) + 2*self.margin))
        self.measurement.emit(self.doc.selection.rect.size() if self.doc.selection else self.doc.image.size())
        self.update()

    def at_pixel(self, pos):
        return QPoint(math.floor((pos.x()-self.margin)/self.zoom), math.floor((pos.y()-self.margin)/self.zoom))

    def on_screen(self, pos):
        return QPoint(round(self.margin + pos.x()*self.zoom), round(self.margin + pos.y()*self.zoom))

    def screen_rect(self, rect):
        pos = self.on_screen(rect.topLeft())
        end = self.on_screen(rect.topLeft() + QPoint(rect.width(), rect.height()))
        return QRect(pos, QSize(max(1, end.x()-pos.x()), max(1, end.y()-pos.y())))

    def handle_points(self, rect, selection):
        box = self.screen_rect(rect)
        x, y, w, h = box.x(), box.y(), box.width(), box.height()
        # Canvas handles sit just outside the paper so its last row and column are drawable.
        right, bottom = x+w+(0 if selection else 4), y+h+(0 if selection else 4)
        mid_x, mid_y = x+w//2, y+h//2
        points = {'e': QPoint(right, mid_y), 's': QPoint(mid_x, bottom), 'se': QPoint(right, bottom)}
        if selection:
            points.update(nw=QPoint(x,y), n=QPoint(mid_x,y), ne=QPoint(right,y),
                          w=QPoint(x,mid_y), sw=QPoint(x,bottom))
        return points

    def handle_at(self, pos):
        s = self.doc.selection
        points = self.handle_points(s.rect if s else self.doc.image.rect(), bool(s))
        candidates = [(abs(p.x()-pos.x())+abs(p.y()-pos.y()), key) for key, p in points.items()
                      if abs(p.x()-pos.x()) <= 4 and abs(p.y()-pos.y()) <= 4]
        return min(candidates)[1] if candidates else ''

    def cursor_at(self, pos):
        handle = self.handle_at(pos)
        cursors = {'nw': 'SizeFDiagCursor', 'se': 'SizeFDiagCursor', 'ne': 'SizeBDiagCursor', 'sw': 'SizeBDiagCursor',
                   'w': 'SizeHorCursor', 'e': 'SizeHorCursor', 'n': 'SizeVerCursor', 's': 'SizeVerCursor'}
        if handle:
            self.setCursor(getattr(Qt.CursorShape, cursors[handle]))
        elif self.tool in SELECT and self.doc.selection and self.doc.selection.rect.contains(self.at_pixel(pos)):
            self.setCursor(Qt.CursorShape.SizeAllCursor)
        elif not self.doc.image.rect().contains(self.at_pixel(pos)):
            self.unsetCursor()
        else:
            self.setCursor(Qt.CursorShape.IBeamCursor if self.tool == 'text' else Qt.CursorShape.CrossCursor)

    def set_tool(self, tool):
        if tool == self.tool:
            return
        self.finish_input()
        if tool not in SELECT:
            self.doc.clear_selection()
        self.tool = tool
        self.toolChanged.emit(tool)
        self.update()

    def set_colors(self, primary=None, secondary=None):
        if primary is not None:
            self.foreground = QColor(primary)
        if secondary is not None:
            self.background = QColor(secondary)
        if self.text_edit is not None:
            self.style_text()
        self.colorChanged.emit()

    def select_all(self):
        self.finish_input()
        self.set_tool('select')
        self.doc.select(QRegion(self.doc.image.rect()), self.background)

    def outline(self, p, box):
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(Qt.GlobalColor.white, 1))
        p.drawRect(box)
        p.setPen(QPen(Qt.GlobalColor.black, 1, Qt.PenStyle.DashLine))
        p.drawRect(box)

    def paintEvent(self, event):
        image = self.doc.image
        page = self.screen_rect(self.preview if self.gesture == 'paper' else image.rect())
        s = self.doc.selection
        with QPainter(self) as p:
            p.fillRect(event.rect(), self.palette().mid())
            p.fillRect(page.adjusted(-1, -1, 1, 1), self.palette().shadow())
            p.fillRect(page, self.checker if self.doc.transparent else self.background)
            p.save()
            p.setClipRect(page)
            p.translate(self.margin, self.margin)
            p.scale(self.zoom, self.zoom)
            if self.gesture in ('move', 'scale') and self.preview != s.rect:
                p.drawImage(0, 0, self.doc.selection_backdrop())
                p.drawImage(self.preview, s.pixels)
            else:
                p.drawImage(0, 0, self.working if self.working is not None else image)
            points = self.shape_points()
            if points:
                shape(p, self.tool, points, self.width_px, self.ink, self.secondary, self.fill_style)
            p.restore()
            box = None
            if self.gesture in ('marquee', 'text'):
                box = self.drag_rect()
            elif self.gesture in ('move', 'scale', 'paper'):
                box = self.preview
            elif s:
                box = s.rect
            if box and not box.isEmpty():
                self.outline(p, self.screen_rect(box).adjusted(0, 0, -1, -1))
            if self.gesture == 'lasso' and len(self.lasso) > 1:
                line = QPolygon([self.on_screen(pt) for pt in self.lasso])
                p.setPen(QPen(Qt.GlobalColor.white, 1))
                p.drawPolyline(line)
                p.setPen(QPen(Qt.GlobalColor.black, 1, Qt.PenStyle.DashLine))
                p.drawPolyline(line)
            if self.gesture not in ('marquee', 'lasso', 'text'):
                bounds = box if box is not None else image.rect()
                p.setPen(self.palette().color(QPalette.ColorRole.WindowText))
                p.setBrush(self.palette().highlight())
                for pt in self.handle_points(bounds, bool(s)).values():
                    p.drawRect(QRect(pt.x()-3, pt.y()-3, 6, 6))

    def drag_rect(self):
        return pixel_rect(self.start, self.point).intersected(self.doc.image.rect())

    def shape_points(self):
        if self.curve:
            bends = self.curve[2:]
            if self.gesture == 'bend':
                bends = [*bends, self.point]
            return [self.curve[0], *bends, self.curve[1]]
        if self.vertices:
            return [*self.vertices, self.point]
        if self.gesture in ('shape', 'curve'):
            return [self.start, self.point]
        return []

    def draw_segment(self, start, end):
        if self.working is None:
            return
        stroke(self.working, self.tool, start, end, self.width_px, self.ink)
        pad = self.width_px + 2
        self.update(self.screen_rect(pixel_rect(start, end).adjusted(-pad, -pad, pad, pad)))

    def set_inks(self, button):
        self.ink, self.secondary = self.foreground, self.background
        if button == Qt.MouseButton.RightButton:
            self.ink, self.secondary = self.secondary, self.ink

    def mousePressEvent(self, event):
        if self.gesture or event.button() not in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            return
        self.setFocus()
        self.finish_text()
        pos = event.position().toPoint()
        self.start = self.point = self.at_pixel(pos)
        self.button = event.button()
        handle = self.handle_at(pos)
        s = self.doc.selection
        if handle and self.button == Qt.MouseButton.LeftButton and not (self.vertices or self.curve):
            self.handle = handle
            self.original = QRect(s.rect if s else self.doc.image.rect())
            self.preview = QRect(self.original)
            self.gesture = 'scale' if s else 'paper'
            return
        if not self.doc.image.rect().contains(self.point):
            self.doc.clear_selection()
            return
        if not self.curve and not self.vertices:
            self.set_inks(self.button)
        if self.tool in SELECT:
            if s and s.rect.contains(self.point):
                self.original = QRect(s.rect)
                self.preview = QRect(s.rect)
                self.gesture = 'move'
            else:
                self.doc.clear_selection()
                self.gesture = 'marquee' if self.tool == 'select' else 'lasso'
                self.lasso = [QPoint(self.start)]
        elif self.tool in STROKES:
            self.gesture = 'stroke'
            self.working = QImage(self.doc.image)
            if self.tool == 'eraser':
                self.ink = self.doc.paper(self.background)
            self.draw_segment(self.start, self.start)
            if self.tool == 'spray':
                self.sprayer.start()
        elif self.tool == 'fill':
            image = QImage(self.doc.image)
            flood_fill(image, self.point, self.ink)
            self.doc.record(image)
        elif self.tool == 'picker':
            color = self.doc.image.pixelColor(self.point)
            if self.button == Qt.MouseButton.RightButton:
                self.set_colors(secondary=color)
            else:
                self.set_colors(primary=color)
        elif self.tool == 'zoom':
            self.zoomRequested.emit(-1 if self.button == Qt.MouseButton.RightButton else 1, self.point)
        elif self.tool == 'polygon':
            self.vertices.append(QPoint(self.point))
        elif self.tool == 'curve':
            self.gesture = 'bend' if self.curve else 'curve'
        elif self.tool == 'text':
            self.gesture = 'text'
        elif self.tool in SHAPES:
            self.gesture = 'shape'
        self.update()

    def resized_rect(self, delta):
        box = self.original
        x, y = box.x(), box.y()
        right, bottom = x + box.width(), y + box.height()
        if 'w' in self.handle:
            x = min(right - 1, x + delta.x())
        if 'e' in self.handle:
            right = max(x + 1, right + delta.x())
        if 'n' in self.handle:
            y = min(bottom - 1, y + delta.y())
        if 's' in self.handle:
            bottom = max(y + 1, bottom + delta.y())
        return QRect(x, y, right-x, bottom-y)

    def drag_to(self, pos, modifiers):
        pt = self.at_pixel(pos)
        previous, self.point = self.point, pt
        if self.gesture == 'stroke':
            if previous != pt:
                self.draw_segment(previous, pt)
            return
        if self.gesture == 'move':
            box = self.original.translated(pt-self.start)
            # Leave at least one pixel on the canvas so the selection stays reachable.
            box.moveLeft(max(1-box.width(), min(box.x(), self.doc.image.width()-1)))
            box.moveTop(max(1-box.height(), min(box.y(), self.doc.image.height()-1)))
            self.preview = box
        elif self.gesture in ('scale', 'paper'):
            self.preview = self.resized_rect(pt-self.start)
            if self.gesture == 'paper':
                self.refresh()
            self.measurement.emit(self.preview.size())
        elif self.gesture == 'lasso':
            if pt != self.lasso[-1]:
                self.lasso.append(pt)
        elif self.gesture == 'shape' and modifiers & Qt.KeyboardModifier.ShiftModifier:
            self.point = constrained(self.tool, self.start, pt)
        elif self.gesture == 'marquee':
            self.measurement.emit(self.drag_rect().size())
        if self.gesture:
            self.reveal.emit(pos)
        self.update()

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        self.pointerMoved.emit(self.at_pixel(pos))
        if self.gesture or self.vertices:
            self.drag_to(pos, event.modifiers())
        else:
            self.cursor_at(pos)

    def mouseReleaseEvent(self, event):
        if not self.gesture or event.button() != self.button:
            return
        self.drag_to(event.position().toPoint(), event.modifiers())
        self.end_gesture()

    def event(self, event):
        if event.type() == QEvent.Type.WindowDeactivate and self.gesture == 'stroke':
            self.end_gesture()
        return super().event(event)

    def end_gesture(self):
        gesture, self.gesture = self.gesture, None
        self.sprayer.stop()
        try:
            if gesture == 'stroke':
                image, self.working = self.working, None
                self.doc.record(image)
            elif gesture == 'shape':
                self.commit_shape([self.start, self.point])
            elif gesture == 'curve':
                self.curve = [self.start, self.point]
            elif gesture == 'bend':
                self.curve.append(self.point)
                if len(self.curve) == 4:
                    self.finish_path()
            elif gesture == 'marquee' and self.start != self.point:
                self.doc.select(QRegion(self.drag_rect()), self.background)
            elif gesture == 'lasso' and len(self.lasso) >= 3:
                self.doc.select(QRegion(QPolygon(self.lasso)), self.background)
            elif gesture in ('move', 'scale'):
                self.doc.position_selection(self.preview)
            elif gesture == 'paper':
                self.doc.resize_canvas(self.preview.size(), self.background)
            elif gesture == 'text':
                self.begin_text(self.drag_rect())
        except (ValueError, MemoryError) as error:
            self.problem.emit(str(error))
        self.refresh()

    def mouseDoubleClickEvent(self, event):
        if self.tool == 'polygon' and self.vertices:
            pt = self.at_pixel(event.position().toPoint())
            if self.vertices[-1] != pt:
                self.vertices.append(pt)
            self.finish_path()
        else:
            self.mousePressEvent(event)

    def commit_shape(self, points):
        image = QImage(self.doc.image)
        with QPainter(image) as p:
            shape(p, self.tool, points, self.width_px, self.ink, self.secondary, self.fill_style)
        self.doc.record(image)

    def finish_path(self):
        points = self.shape_points() if self.curve else self.vertices
        self.curve, self.vertices = [], []
        if len(points) >= 2:
            self.commit_shape(points)
        self.update()

    def begin_text(self, rect):
        if rect.isEmpty():
            return
        if (self.point-self.start).manhattanLength() < 4:
            rect = QRect(self.start, QSize(min(360, self.doc.image.width()-self.start.x()),
                                           min(150, self.doc.image.height()-self.start.y())))
        self.text_rect = rect
        edit = QPlainTextEdit(self)
        self.text_edit = edit
        edit.setAccessibleName(tr('Text'))
        edit.setFrameShape(QFrame.Shape.NoFrame)
        edit.document().setDocumentMargin(0)
        edit.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        edit.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        edit.setGeometry(self.screen_rect(rect))
        self.style_text()
        edit.viewport().setAutoFillBackground(False)
        edit.installEventFilter(self)
        edit.selectionChanged.connect(self.textEditingChanged)
        edit.undoAvailable.connect(lambda _: self.textEditingChanged.emit())
        edit.redoAvailable.connect(lambda _: self.textEditingChanged.emit())
        edit.show()
        edit.setFocus()
        self.textEditingChanged.emit()

    def style_text(self):
        self.text_ink = self.background if self.button == Qt.MouseButton.RightButton else self.foreground
        self.text_font = QFont(QApplication.font())
        self.text_font.setPixelSize(self.text_size)
        display_font = QFont(self.text_font)
        display_font.setPixelSize(max(1, round(self.text_size*self.zoom)))
        self.text_edit.setFont(display_font)
        color = self.text_ink.name(QColor.NameFormat.HexArgb)
        self.text_edit.setStyleSheet(f'QPlainTextEdit {{ background: transparent; color: {color}; border: 1px dashed palette(highlight); padding: 0; }}')

    def finish_text(self, commit=True):
        edit = self.text_edit
        if edit is None:
            return
        self.text_edit = None
        edit.hide()
        edit.deleteLater()
        if commit and edit.toPlainText():
            layout = QTextDocument()
            layout.setDocumentMargin(0)
            layout.setDefaultFont(self.text_font)
            layout.setDefaultTextOption(edit.document().defaultTextOption())
            layout.setPlainText(edit.toPlainText())
            layout.setTextWidth(self.text_rect.width())
            context = QAbstractTextDocumentLayout.PaintContext()
            context.palette.setColor(QPalette.ColorRole.Text, self.text_ink)
            image = QImage(self.doc.image)
            with QPainter(image) as p:
                p.setClipRect(self.text_rect)
                p.translate(self.text_rect.topLeft())
                layout.documentLayout().draw(p, context)
            self.doc.record(image)
        self.textEditingChanged.emit()

    def eventFilter(self, watched, event):
        if watched is self.text_edit and event.type() == QEvent.Type.KeyPress:
            if event.key() == Qt.Key.Key_Escape:
                self.finish_text(False)
            elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                self.finish_text()
            else:
                return False
            self.setFocus()
            return True
        return super().eventFilter(watched, event)

    def finish_input(self):
        if self.gesture:
            self.end_gesture()
        if self.vertices or self.curve:
            self.finish_path()
        self.finish_text()

    def cancel_input(self):
        active = bool(self.gesture or self.vertices or self.curve or self.text_edit is not None)
        self.sprayer.stop()
        self.gesture = self.working = None
        self.vertices, self.curve = [], []
        self.finish_text(False)
        self.refresh()
        return active

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            if not self.cancel_input():
                self.doc.clear_selection()
        elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and (self.vertices or self.curve):
            self.finish_input()
        else:
            return super().keyPressEvent(event)
        event.accept()

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y() or event.pixelDelta().y()
            if delta:
                self.zoomRequested.emit(1 if delta > 0 else -1, self.at_pixel(event.position().toPoint()))
            event.accept()
        else:
            event.ignore()
