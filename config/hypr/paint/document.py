"""Raster edits, floating selections and file I/O for Fusion Paint."""
from array import array
from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtCore import QIODevice, QObject, QPoint, QRect, QSaveFile, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QImage, QImageReader, QImageWriter, QPainter, QRegion, QTransform, qPremultiply


RGBA = QImage.Format.Format_ARGB32_Premultiplied
FORMATS = {'.png': b'png', '.bmp': b'bmp', '.jpg': b'jpeg', '.jpeg': b'jpeg'}
DEFAULT_SIZE = QSize(640, 480)


def check_size(size):
    limit = QImageReader.allocationLimit()
    if size.isEmpty():
        raise ValueError('Width and height must both be at least one pixel.')
    if limit > 0 and size.width() * size.height() * 4 > limit * 1024 * 1024:
        raise ValueError('This canvas exceeds the image memory limit.')


def blank(size, color, image_format=RGBA):
    check_size(size)
    image = QImage(size, image_format)
    if image.isNull():
        raise ValueError('There is not enough memory for this canvas.')
    image.fill(color)
    return image


def read_image(path):
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    fmt = bytes(reader.format()).lower()
    if fmt not in (b'png', b'bmp', b'jpeg', b'jpg'):
        raise ValueError('Choose a PNG, BMP or JPEG image.')
    if reader.size().isValid():
        check_size(reader.size())
    image = reader.read()
    if image.isNull():
        raise ValueError(reader.errorString())
    # An RGB PNG can gain transparent pixels when the user erases part of it.
    return image.convertToFormat(RGBA) if fmt == b'png' else image


def write_image(path, image, *, opaque=False):
    fmt = FORMATS.get(Path(path).suffix.lower())
    if fmt is None:
        raise ValueError('Use a .png, .bmp, .jpg or .jpeg file extension.')
    if fmt != b'png' or opaque:
        flat = blank(image.size(), Qt.GlobalColor.white, QImage.Format.Format_RGB32)
        if image.colorSpace().isValid():
            flat.setColorSpace(image.colorSpace())
        with QPainter(flat) as painter:
            painter.drawImage(0, 0, image)
        image = flat
    output = QSaveFile(str(path))
    if not output.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(output.errorString())
    writer = QImageWriter(output, fmt)
    if fmt == b'jpeg':
        writer.setQuality(94)
    if not writer.write(image):
        output.cancelWriting()
        raise OSError(writer.errorString())
    if not output.commit():
        raise OSError(output.errorString())


def flood_fill(image, point, color):
    """Fill connected scanline spans without recursing or storing every visited pixel."""
    width, height = image.width(), image.height()
    if not image.rect().contains(point):
        return
    old = image.pixel(point)
    new = qPremultiply(color.rgba())
    if old == new:
        return
    ptr = image.bits()
    ptr.setsize(image.sizeInBytes())
    pixels = memoryview(ptr).cast('I')
    stride = image.bytesPerLine() // 4
    ink = memoryview(array('I', [new]) * width)
    target = memoryview(array('I', [old]) * width)
    pending = [(point.x(), point.y())]
    while pending:
        x, y = pending.pop()
        row = y * stride
        if pixels[row + x] != old:
            continue
        if x == 0 and pixels[row:row + width] == target:
            left, right = 0, width - 1
        else:
            left = right = x
            while left and pixels[row + left - 1] == old:
                left -= 1
            while right + 1 < width and pixels[row + right + 1] == old:
                right += 1
        length = right - left + 1
        pixels[row + left:row + right + 1] = ink[:length]
        for ny in (y - 1, y + 1):
            if 0 <= ny < height:
                neighbor = ny * stride
                span = pixels[neighbor + left:neighbor + right + 1]
                if span == target[:length]:
                    pending.append((left, ny))
                    continue
                if span == ink[:length]:
                    continue
                in_span = False
                for nx in range(left, right + 1):
                    matches = pixels[neighbor + nx] == old
                    if matches and not in_span:
                        pending.append((nx, ny))
                    in_span = matches


@dataclass
class Selection:
    pixels: QImage
    rect: QRect
    source: QRegion
    background: QColor
    backdrop: QImage | None = None


class Document(QObject):
    changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.reset()

    def reset(self, image=None, transparent=None):
        if image is None:
            image = blank(DEFAULT_SIZE, Qt.GlobalColor.transparent)
        check_size(image.size())
        has_alpha = image.hasAlphaChannel() if transparent is None else transparent
        image = image.convertToFormat(RGBA)
        if image.isNull():
            raise ValueError('There is not enough memory to edit this image.')
        image.setDevicePixelRatio(1)
        self.transparent = has_alpha
        self.history = [(0, image)]
        self.index = self.saved = self.serial = 0
        self.selection = None
        self.changed.emit()

    @property
    def image(self):
        return self.history[self.index][1]

    @property
    def dirty(self):
        return self.history[self.index][0] != self.saved

    def mark_saved(self):
        self.saved = self.history[self.index][0]
        self.changed.emit()

    def record(self, image, keep_selection=False):
        if image.isNull():
            raise ValueError('There is not enough memory to finish this edit.')
        if image != self.image:
            del self.history[self.index + 1:]
            self.serial += 1
            self.history.append((self.serial, image))
            total = sum(entry.sizeInBytes() for _, entry in self.history)
            while len(self.history) > 2 and (len(self.history) > 32 or total > 160 * 1024**2):
                total -= self.history.pop(0)[1].sizeInBytes()
            self.index = len(self.history) - 1
        if not keep_selection:
            self.selection = None
        self.changed.emit()

    def undo(self, step=-1):
        index = self.index + step
        if 0 <= index < len(self.history):
            self.index = index
            self.selection = None
            self.changed.emit()

    def paper(self, background):
        return QColor(Qt.GlobalColor.transparent) if self.transparent else QColor(background)

    def clear_selection(self):
        if self.selection is not None:
            self.selection = None
            self.changed.emit()

    def select(self, region, background):
        region = region.intersected(QRegion(self.image.rect()))
        rect = region.boundingRect()
        if rect.isEmpty():
            self.clear_selection()
            return
        if region == QRegion(rect):
            pixels = self.image.copy(rect)
        else:
            pixels = blank(rect.size(), Qt.GlobalColor.transparent)
            with QPainter(pixels) as painter:
                painter.setClipRegion(region.translated(-rect.topLeft()))
                painter.drawImage(-rect.topLeft(), self.image)
        self.selection = Selection(pixels, rect, region, QColor(background))
        self.changed.emit()

    def selection_backdrop(self):
        s = self.selection
        if s.backdrop is None:
            s.backdrop = QImage(self.image)
            with QPainter(s.backdrop) as painter:
                painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
                painter.setClipRegion(s.source)
                painter.fillRect(s.source.boundingRect(), self.paper(s.background))
        return s.backdrop

    def position_selection(self, rect, pixels=None):
        s = self.selection
        if s is None or rect.isEmpty() or (rect == s.rect and pixels is None):
            return
        check_size(rect.size())
        base = QImage(self.selection_backdrop())
        pixels = s.pixels if pixels is None else pixels
        with QPainter(base) as painter:
            painter.drawImage(rect, pixels)
        s.rect, s.pixels = QRect(rect), pixels
        self.record(base, keep_selection=True)

    def selected_pixels(self):
        s = self.selection
        return s.pixels.scaled(s.rect.size()) if s else QImage()

    def delete_selection(self):
        if self.selection:
            self.record(self.selection_backdrop())

    def crop(self):
        if self.selection:
            rect = self.selection.rect.intersected(self.image.rect())
            if not rect.isEmpty():
                self.record(self.image.copy(rect))

    def resized_image(self, size, background):
        result = blank(size, self.paper(background))
        result.setColorSpace(self.image.colorSpace())
        with QPainter(result) as painter:
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
            painter.drawImage(0, 0, self.image)
        return result

    def resize_canvas(self, size, background):
        if size != self.image.size():
            self.record(self.resized_image(size, background))

    def paste(self, pixels, position, background):
        if pixels.isNull():
            return
        check_size(pixels.size())
        size = self.image.size().expandedTo(pixels.size())
        base = self.image if size == self.image.size() else self.resized_image(size, background)
        pixels = pixels.convertToFormat(RGBA)
        pixels.setDevicePixelRatio(1)
        left = max(0, min(position.x(), size.width() - pixels.width()))
        top = max(0, min(position.y(), size.height() - pixels.height()))
        rect = QRect(QPoint(left, top), pixels.size())
        self.selection = Selection(pixels, QRect(), QRegion(), QColor(background), base)
        self.position_selection(rect, pixels)

    def transform(self, operation, background):
        s = self.selection
        whole = s is not None and s.rect == self.image.rect() and s.source == QRegion(s.rect)
        pixels = self.image if s is None or whole else s.pixels
        if operation in ('left', 'right'):
            result = pixels.transformed(QTransform().rotate(90 if operation == 'right' else -90))
        else:
            result = pixels.mirrored(operation == 'horizontal', operation == 'vertical')
        if s is None or whole:
            self.record(result)
            if whole:
                self.select(QRegion(self.image.rect()), background)
        else:
            rect = QRect(s.rect)
            if operation in ('left', 'right'):
                rect.setSize(s.rect.size().transposed())
                rect.moveCenter(s.rect.center())
                rect.moveLeft(max(0, min(rect.x(), self.image.width() - rect.width())))
                rect.moveTop(max(0, min(rect.y(), self.image.height() - rect.height())))
            self.position_selection(rect, result)
