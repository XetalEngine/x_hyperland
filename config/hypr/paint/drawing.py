import math
import random

from PyQt6.QtCore import QPoint, QPointF, QRect, QRectF, Qt
from PyQt6.QtGui import QBrush, QPainter, QPainterPath, QPen, QPolygon


SHAPES = {'line', 'rect', 'ellipse', 'roundrect'}
STROKES = {'pencil', 'brush', 'eraser', 'spray'}
AREAS = {'rect', 'ellipse', 'roundrect', 'polygon'}
SELECT = {'select', 'lasso'}


def pixel_rect(start, end):
    """Include both pixels in either drag direction, even along a single row."""
    left, right = sorted((start.x(), end.x()))
    top, bottom = sorted((start.y(), end.y()))
    return QRect(left, top, right - left + 1, bottom - top + 1)


def constrained(tool, start, end):
    dx, dy = end.x() - start.x(), end.y() - start.y()
    if tool == 'line':
        angle = round(math.atan2(dy, dx) / (math.pi / 4)) * (math.pi / 4)
        length = math.hypot(dx, dy)
        return start + QPoint(round(length * math.cos(angle)), round(length * math.sin(angle)))
    side = max(abs(dx), abs(dy))
    return start + QPoint(side if dx >= 0 else -side, side if dy >= 0 else -side)


def stroke(image, tool, start, end, width, ink):
    with QPainter(image) as p:
        if tool == 'eraser':
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        if tool == 'spray':
            p.setPen(QPen(ink, 1))
            radius = max(2, width / 2)
            distance = math.hypot(end.x() - start.x(), end.y() - start.y())
            steps = max(1, math.ceil(distance / max(1, radius / 2)))
            for step in range(1, steps + 1):
                x = start.x() + (end.x() - start.x()) * step / steps
                y = start.y() + (end.y() - start.y()) * step / steps
                for _ in range(max(3, round(radius * .9))):
                    angle = random.random() * 2 * math.pi
                    r = radius * math.sqrt(random.random())
                    p.drawPoint(round(x + r * math.cos(angle)), round(y + r * math.sin(angle)))
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing, tool == 'brush')
        p.setPen(QPen(ink, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        if start == end:
            if width == 1:
                p.drawPoint(start)
            else:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(ink)
                p.drawEllipse(QRectF(start.x() + .5 - width/2, start.y() + .5 - width/2, width, width))
        else:
            p.drawLine(QPointF(start) + QPointF(.5, .5), QPointF(end) + QPointF(.5, .5))


def shape(p, tool, points, width, ink, secondary, style):
    if len(points) < 2:
        return
    p.save()
    p.setPen(QPen(ink, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    if tool in AREAS and style != 'outline':
        p.setBrush(QBrush(secondary if style == 'both' else ink))
        if style == 'solid':
            p.setPen(Qt.PenStyle.NoPen)
    first, last = points[0], points[-1]
    if tool == 'line':
        p.drawLine(first, last)
    elif tool == 'curve':
        path = QPainterPath(QPointF(first))
        if len(points) == 2:
            path.lineTo(QPointF(last))
        elif len(points) == 3:
            path.quadTo(QPointF(points[1]), QPointF(last))
        else:
            path.cubicTo(QPointF(points[1]), QPointF(points[2]), QPointF(last))
        p.drawPath(path)
    elif tool == 'polygon':
        p.drawPolygon(QPolygon(points))
    else:
        box = QRectF(pixel_rect(first, last)).adjusted(.5, .5, -.5, -.5)
        if tool == 'ellipse':
            p.drawEllipse(box)
        elif tool == 'roundrect':
            r = min(12, box.width()/4, box.height()/4)
            p.drawRoundedRect(box, r, r)
        else:
            p.drawRect(box)
    p.restore()
