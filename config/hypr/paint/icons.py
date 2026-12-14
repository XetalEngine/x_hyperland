from functools import lru_cache

from PyQt6.QtCore import QByteArray, QPoint, QRect, QRectF, Qt
from PyQt6.QtGui import QIcon, QIconEngine, QPainter, QPalette, QPixmap
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QApplication


SYMBOLS = {
    'select': '<rect x="3" y="5" width="18" height="14" stroke-dasharray="3 2"/>',
    'lasso': '<path d="M6 17c-6-3-3-12 4-13 5-2 11 2 11 7 0 5-7 8-13 6-5-2-5-6-2-7 4-2 5 5 1 10" stroke-dasharray="3 2"/>',
    'pencil': '<path fill="#edc256" d="m4 15 12-12 5 5L9 20l-6 1Z"/><path d="m14 5 5 5M4 15l5 5"/>',
    'brush': '<path fill="#d6985e" d="m10 12 8-10 4 3-9 10Z"/><path fill="#57a1e4" d="M12 12c5 3 0 11-10 8 4-1 2-5 5-7 2-2 3-2 5-1Z"/>',
    'eraser': '<path fill="#ef92a7" d="m3 14 11-12 8 7-11 12H9Z"/><path fill="#faf2df" d="m3 14 4-4 8 7-4 4H9Z"/><path d="M12 21h9"/>',
    'fill': '<path fill="#65b9e3" d="m3 12 9-9 8 8-9 9Z"/><path d="M2 12h18M8 7V3c0-2 4-2 5 2"/><path fill="#558fef" d="M20 13c-1 2-3 4-3 5 0 4 6 4 6 0 0-1-2-4-3-5Z"/>',
    'picker': '<path d="m5 15 9-9 4 4-9 9-6 2Z"/><path fill="#66bcca" d="m12 6 3-3 2 2 3-3 2 2-3 3 2 2-3 3Z"/><path d="m5 15 4 4"/>',
    'zoom': '<circle cx="10" cy="10" r="6.8"/><path d="m15 15 6 6M7 10h6m-3-3v6"/>',
    'spray': '<path fill="#8daede" d="m6 11 6 2-3 9-7-2Zm2-4 6 2-1 4-6-2Z"/><path d="m13 7 2-1"/><g fill="INK" stroke="none"><circle cx="17" cy="4" r="1.2"/><circle cx="19" cy="7" r="1.1"/><circle cx="21" cy="2" r="1"/><circle cx="22" cy="9" r="1.1"/></g>',
    'text': '<path d="m4 20 7-17h2l7 17M7 14h10M2 20h5m10 0h5" stroke-width="2.4"/>',
    'line': '<path d="M3 20 21 4" stroke-width="2.1"/>',
    'curve': '<path d="M3 20C6 1 17 25 21 4" stroke-width="2.1"/>',
    'rect': '<rect x="3" y="5" width="18" height="14"/>',
    'polygon': '<path d="m2 19 5-7 2-8 6 4 7 2-6 10Z"/>',
    'ellipse': '<ellipse cx="12" cy="12" rx="9" ry="7"/>',
    'roundrect': '<rect x="3" y="5" width="18" height="14" rx="4"/>',
    'horizontal': '<path d="M12 2v20" stroke-dasharray="2 3"/><path d="M3 5v14h6Z"/><path fill="#72b6de" d="M21 5v14h-6Z"/>',
    'vertical': '<path d="M2 12h20" stroke-dasharray="2 3"/><path d="M5 3h14v6Z"/><path fill="#72b6de" d="M5 21h14v-6Z"/>',
    'left': '<path d="M4 10a8 8 0 1 1 6 10M4 4v6h6"/><path fill="#88b6de" d="m12 8 6 6-6 4Z"/>',
    'right': '<path d="M20 10a8 8 0 1 0-6 10m6-16v6h-6"/><path fill="#88b6de" d="m12 8-6 6 6 4Z"/>',
    'crop': '<path d="M6 2v16h16M2 6h16v16" stroke-width="2.3"/><path d="m15 9 6-6" stroke-dasharray="2 2"/>',
    'undo': '<path d="m8 3-6 6 6 6M3 9h11a6 6 0 0 1 0 12"/>',
    'redo': '<path d="m16 3 6 6-6 6m5-6H10a6 6 0 0 0 0 12"/>',
}


@lru_cache(maxsize=256)
def renderer(name, ink):
    body = SYMBOLS[name].replace('INK', ink)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
           f'stroke="{ink}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round">{body}</svg>')
    return QSvgRenderer(QByteArray(svg.encode()))


class ToolIcon(QIconEngine):
    def __init__(self, name):
        super().__init__()
        self.name = name

    def clone(self):
        return ToolIcon(self.name)

    def paint(self, painter, rect, mode, state):
        group = QPalette.ColorGroup.Disabled if mode == QIcon.Mode.Disabled else QPalette.ColorGroup.Active
        role = QPalette.ColorRole.HighlightedText if state == QIcon.State.On else QPalette.ColorRole.ButtonText
        color = QApplication.palette().color(group, role)
        painter.save()
        if mode == QIcon.Mode.Disabled:
            painter.setOpacity(.5)
        renderer(self.name, color.name()).render(painter, QRectF(rect))
        painter.restore()

    def scaledPixmap(self, size, mode, state, scale):
        pixmap = QPixmap(size * scale)
        pixmap.setDevicePixelRatio(scale)
        pixmap.fill(Qt.GlobalColor.transparent)
        with QPainter(pixmap) as painter:
            self.paint(painter, QRect(QPoint(), size), mode, state)
        return pixmap

    def pixmap(self, size, mode, state):
        return self.scaledPixmap(size, mode, state, 1.0)


def icon(name):
    return QIcon(ToolIcon(name))
