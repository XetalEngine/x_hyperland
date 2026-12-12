# SPDX-License-Identifier: GPL-2.0-or-later
"""Themed window textures on Compiz's switcher layouts, rendered without X11."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from language.fusion_language import tr as tr_ui
import copy
import math
from collections import OrderedDict

from PyQt6.QtCore import Qt, QRectF, QPointF, QEasingCurve, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPolygonF, QRegion, QTransform, QLinearGradient, QPixmap
from PyQt6.QtWidgets import QApplication, QWidget

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'theme'))
import runtime as theme_runtime
from . import geometry, preferences
from wallpaper.motion import FrameAnimation, WindowFrames


class Scene(QWidget):
    activated = pyqtSignal(int)
    stepped = pyqtSignal(int)
    dismissed = pyqtSignal()

    def __init__(self, parent=None, interactive=True, frame_clock=None):
        super().__init__(parent)
        self.options = preferences.normalize({}); self.clients = []; self.selected = 0; self.position = 0.
        self.pictures = {}; self.hitboxes = []; self.preview_bounds = {}; self.interactive = interactive
        self.cards = OrderedDict()
        self.stack_from = {}; self.stack_progress = 1.
        self.stack_entering = False
        self.stack_rows = []; self.stack_poses = []; self.stack_bounds = []
        self.stack_extent = QRectF(0, 0, 1000, 480)
        self.setMinimumSize(180, 100); self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAutoFillBackground(False)
        self.setStyleSheet('background:transparent; border:none;')
        self.setAccessibleName(tr_ui('Task switcher window previews'))
        frame_clock = frame_clock or WindowFrames(self, recover_missed_frames=True)
        self.animation = FrameAnimation(self, frame_clock); self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animation.valueChanged.connect(self.frame)
        self.stack_animation = FrameAnimation(self, frame_clock, self.update_stack)
        self.stack_animation.setStartValue(0.); self.stack_animation.setEndValue(1.)
        self.stack_animation.setEasingCurve(QEasingCurve.Type.InOutSine)
        self.stack_animation.valueChanged.connect(self.stack_frame)
        self.refresh_theme()
        theme = getattr(QApplication.instance(), 'hypr_theme', None)
        if theme:
            theme.changed.connect(self.refresh_theme)

    def refresh_theme(self):
        self.cards.clear()
        style = theme_runtime.design()
        self.paint_colors = theme_runtime.colors(style=style)
        self.interface_font = theme_runtime.ui_font(style)
        self.corner_radius = {'shadowedge': 3, 'candycloud': 24, 'obsidianforge': 3,
                              'porcelainink': 2, 'tidalglass': 16, 'binaryknife': 3}.get(style, 8)
        self.update()

    def preview_changed(self, address):
        bounds = self.preview_bounds.get(address)
        if bounds is not None:
            self.update(bounds)

    def configure(self, options, clients=None):
        self.cards.clear()
        if options['style'] != self.options['style']:
            self.stack_entering = False
            self.animation.stop(); self.stack_animation.stop(); self.stack_from = {}
        self.options = copy.deepcopy(options)
        if clients is not None:
            self.stack_entering = False
            self.animation.stop(); self.stack_animation.stop(); self.stack_from = {}
            self.clients = clients; self.selected = 0; self.position = 0.
            self.hitboxes = []; self.preview_bounds.clear()
        if options['style'] == 'stack':
            self.prepare_stack()
        self.update()

    def prepare_stack(self):
        cfg = self.options['profiles']['stack']
        self.stack_rows = geometry.stack_rows(self.clients)
        self.stack_poses = []; self.stack_bounds = []
        self.stack_extent = QRectF(0, 0, 1000, 480)
        for base in self.stack_rows:
            low, high = (geometry.stack_pose(base, level, cfg) for level in (0., 1.))
            self.stack_poses.append((low, high))
            bounds = QPolygonF([QPointF(x, y) for pose in (low, high) for x, y in pose.polygon()]).boundingRect()
            if low.rotate_x != high.rotate_x:
                # At an intermediate tilt the near corners can extend past
                # both endpoints. Include that sweep in the paint damage.
                perspective = 1000/(1000-base.height/2)
                envelope = QRectF(-base.width/2, -base.height/2, base.width, base.height)
                envelope = QTransform.fromScale(perspective, perspective).mapRect(envelope)
                bounds = bounds.united(envelope.translated(low.x, low.y)).united(envelope.translated(high.x, high.y))
            self.stack_bounds.append(bounds)
            self.stack_extent = self.stack_extent.united(bounds)

    def select(self, index, animate=True):
        if not self.clients: return
        self.stack_entering = False
        stack = self.options['style'] == 'stack'
        previous = {t.index: t.lift for t in self.tiles()} if stack and animate else {}
        index %= len(self.clients); self.selected = index
        self.animation.stop()
        self.stack_animation.stop(); self.stack_from = {}
        target = self.position+geometry.distance(index, self.position, len(self.clients))
        if animate and self.options['duration'] and self.options['style'] in ('ring', 'cover', 'flip', 'application'):
            self.animation.setStartValue(self.position); self.animation.setEndValue(target)
            self.animation.setDuration(self.options['duration']); self.animation.start()
        else:
            self.position = float(index)
            if stack and animate and self.options['duration']:
                self.stack_from = {i: lift for i, lift in previous.items() if lift != float(i == index)}
            if self.stack_from:
                self.stack_progress = 0.
                self.start_stack_animation()
                self.update_stack()
            else:
                self.stack_progress = 1.
                self.update()

    def prepare_entrance(self):
        if self.options['style'] == 'stack' and self.clients and self.options['duration']:
            self.stack_from = {self.selected: 0.}
            self.stack_progress = 0.
            self.stack_entering = True

    def start_stack_animation(self):
        self.stack_animation.setDuration(self.options['duration'])
        self.stack_animation.start()

    def frame(self, value):
        self.position = float(value); self.update()

    def stack_frame(self, value):
        self.stack_progress = float(value); self.update_stack()

    def update_stack(self):
        if not self.stack_from:
            return
        factor, offset = self.projection(self.stack_extent)
        transform = QTransform.fromTranslate(offset.x(), offset.y())
        transform.scale(factor, factor)
        margin = max(3, math.ceil(10*factor))
        damage = QRegion()
        for i in self.stack_from:
            rect = transform.mapRect(self.stack_bounds[i]).toAlignedRect()
            damage |= QRegion(rect.adjusted(-margin, -margin, margin, margin))
        self.update(damage)

    def tiles(self):
        if self.options['style'] != 'stack':
            return geometry.layout(self.clients, self.position, self.selected, self.options)
        tiles = [raised if i == self.selected else resting
                 for i, (resting, raised) in enumerate(self.stack_poses)]
        if self.stack_progress < 1:
            for i, start in self.stack_from.items():
                lift = start+(float(i == self.selected)-start)*self.stack_progress
                tiles[i] = geometry.stack_pose(self.stack_rows[i], lift, self.options['profiles']['stack'])
        return sorted(tiles, key=lambda t: (t.depth, t.index == self.selected))

    def visible_addresses(self):
        if not self.clients: return []
        tiles = sorted(self.tiles(), key=lambda t: (t.index != self.selected, -t.depth))
        return [self.clients[t.index]['address'] for t in tiles]

    def projection(self, extent):
        factor = max(.05, min((self.width()-20)/extent.width(), (self.height()-16)/extent.height()))
        offset = QPointF((self.width()-extent.width()*factor)/2-extent.left()*factor,
                         (self.height()-extent.height()*factor)/2-extent.top()*factor)
        return factor, offset

    def paintEvent(self, event):
        if self.stack_entering:
            # Start on the first drawable frame, after mapping and sizing the
            # overlay. Keyboard selection already points to the chosen window.
            self.stack_entering = False
            self.start_stack_animation()
        p = QPainter(self); p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.hitboxes = []; self.preview_bounds.clear(); tiles = self.tiles()
        if not tiles: return
        shapes = [(t, QPolygonF([QPointF(x, y) for x, y in t.polygon()])) for t in tiles]
        if self.options['style'] == 'stack':
            extent = self.stack_extent
        else:
            extent = QRectF(0, 0, 1000, 480)
            for tile, poly in shapes: extent = extent.united(poly.boundingRect())
        cfg = self.options['profiles'][self.options['style']]
        reflection = cfg.get('reflection', False)
        if reflection: extent.setBottom(max(extent.bottom(), 400))
        factor, offset = self.projection(extent)
        stage_scale = min((self.width()-20)/1000, (self.height()-16)/480)
        density = max(1., math.ceil(stage_scale*self.devicePixelRatioF()*2)/2)
        for tile, poly in shapes:
            target = QPolygonF([point*factor+offset for point in poly])
            bounds = target.boundingRect()
            if reflection:
                baseline = max(point.y() for point in target)+4
                reflected = QPolygonF([QPointF(point.x(), baseline+(baseline-point.y())*.45) for point in target])
                bounds = bounds.united(reflected.boundingRect())
            # Include the projected shadow and antialiased outline. Keep the hit
            # map complete even when a different card was the only one updated.
            margin = max(3, round(10*factor))
            bounds = bounds.toAlignedRect().adjusted(-margin, -margin, margin, margin)
            self.preview_bounds[self.clients[tile.index]['address']] = bounds
            self.hitboxes.append((tile.index, target))
            if not event.region().intersects(bounds): continue
            if reflection:
                self.paint_tile(p, tile, reflected, density, cfg['reflection_intensity']/100*.55, reflected=True)
            self.paint_tile(p, tile, target, density)

    def paint_tile(self, p, tile, target, density, opacity=1., reflected=False):
        selected = tile.index == self.selected
        w, h = max(1., tile.width), max(1., tile.height)
        style = self.options['style']; cfg = self.options['profiles'][style]
        client = self.clients[tile.index]
        # Keep a stable front-facing texture as a window recedes or turns.
        # Its projected size and orientation are already encoded in target.
        if style in ('cover', 'flip'):
            w, h = geometry.dimensions(client, 1000*cfg['size']/100, 480*cfg['size']/100)
        elif style == 'ring':
            w, h = geometry.dimensions(client, cfg['thumb_width'], cfg['thumb_height'])
        source = QPolygonF([QPointF(0, 0), QPointF(w, 0), QPointF(w, h), QPointF(0, h)])
        transform = QTransform()
        if not QTransform.quadToQuad(source, target, transform): return
        picture = self.pictures.get(client['address'])
        scale = min(density, 1024 / max(w, h+6))
        lift = tile.lift if style == 'stack' else float(selected)
        inactive = self.options['inactive_opacity']/100
        alpha = opacity*tile.opacity*(inactive+(1-inactive)*lift)
        # Stack's outline and title fade in as the card lifts. Keep this
        # small overlay independent of changing window pixels.
        translation_only = style == 'stack' and (cfg['inactive_rotate'] or cfg['tilt'] == 0)
        projection = (transform, target[0]) if translation_only else None
        texture, dest = self.card_texture(tile, w, h, scale, picture, selected and style != 'stack', reflected, projection)
        p.save(); p.setOpacity(alpha)
        if translation_only:
            p.translate(target[0])
        else:
            p.setTransform(transform, True)
        p.drawPixmap(dest, texture, QRectF(texture.rect()))
        if style == 'stack' and lift > 0:
            highlight, dest = self.card_texture(tile, w, h, scale, None, True, False, projection, highlight=True)
            p.setOpacity(alpha*lift)
            p.drawPixmap(dest, highlight, QRectF(highlight.rect()))
        if tile.brightness < 1:
            if self.options['show_titles'] and not reflected:
                p.setClipRect(QRectF(0, 0, w, h-min(30., h*.2)))
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(0, 0, 0, round(255*(1-tile.brightness))))
            p.drawRoundedRect(QRectF(1, 1, w-2, h-2), self.corner_radius, self.corner_radius)
        p.restore()

    def card_texture(self, tile, w, h, scale, picture, selected, reflected, projection, highlight=False):
        key = (tile.index, reflected, highlight)
        signature = (w, h, scale, selected, picture.cacheKey() if picture else 0)
        if projection:
            signature += (self.width(), self.height(), self.devicePixelRatioF())
        cached = self.cards.get(key)
        if cached is None or cached[0] != signature:
            bounds = QRectF(0, 0, w, h+6)
            if projection:
                # A fixed-tilt Stack card only translates. Cache the already
                # projected pixels so a lift never resamples its perspective.
                transform, anchor = projection
                bounds = transform.mapRect(bounds).adjusted(-1, -1, 1, 1)
                scale = min(self.devicePixelRatioF(), 1024/max(bounds.width(), bounds.height()))
            texture = QPixmap(math.ceil(bounds.width()*scale), math.ceil(bounds.height()*scale))
            texture.fill(Qt.GlobalColor.transparent)
            face = QPainter(texture)
            face.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
            face.scale(scale, scale)
            origin = QPointF()
            if projection:
                origin = bounds.topLeft()-anchor
                face.translate(-bounds.topLeft())
                face.setTransform(transform, True)
            self.draw_face(face, tile, w, h, picture, selected, reflected, highlight)
            face.end()
            dest = QRectF(origin.x(), origin.y(), texture.width()/scale, texture.height()/scale)
            self.cards[key] = (signature, texture, dest)
            if len(self.cards) > 48: self.cards.popitem(last=False)
        else:
            _, texture, dest = cached
        self.cards.move_to_end(key)
        return texture, dest

    def draw_face(self, p, tile, w, h, picture, selected, reflected, highlight):
        client = self.clients[tile.index]; style = self.options['style']; cfg = self.options['profiles'][style]
        colors = self.paint_colors
        rect = QRectF(0, 0, w, h); radius = self.corner_radius
        path = QPainterPath(); path.addRoundedRect(rect, radius, radius)
        icon = client.get('_icon') or QIcon.fromTheme('application-x-executable')
        icons_only = style == 'fusion' or cfg.get('icon_only', False)
        titles = self.options['show_titles']; band = min(30., h*.2) if titles else 0.
        if not highlight:
            shadow = QColor('#000000'); shadow.setAlpha(100)
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(shadow); p.drawRoundedRect(rect.translated(0, 5), radius, radius)
            p.setClipPath(path)
            fill = QLinearGradient(0, 0, w, h)
            fill.setColorAt(0, QColor(colors['AlternateBase'])); fill.setColorAt(1, QColor(colors['Base']))
            p.fillRect(rect, fill)
            if not icons_only and picture is not None and not picture.isNull():
                # The title overlays the bottom of the aspect-correct preview.
                area = QRectF(1, 1, w-2, h-2)
                fit = min(area.width()/picture.width(), area.height()/picture.height())
                image_rect = QRectF(0, 0, picture.width()*fit, picture.height()*fit)
                image_rect.moveCenter(area.center())
                p.drawPixmap(image_rect, picture, QRectF(picture.rect()))
            elif self.options['show_icons']:
                size = max(18., min(62., w*.28, (h-band)*.52))
                icon.paint(p, round((w-size)/2), round((h-band-size)/2), round(size), round(size))
            else:
                p.setPen(QColor(colors['PlaceholderText'])); p.setFont(QFont(self.interface_font, 11))
                p.drawText(rect.adjusted(8, 8, -8, -band), Qt.AlignmentFlag.AlignCenter,
                           client.get('class') or 'Window')
        else:
            p.setClipPath(path)
        if titles and not reflected:
            shade = QColor(colors['Window']); shade.setAlpha(232)
            title_rect = QRectF(0, h-band, w, band); p.fillRect(title_rect, shade)
            p.setFont(QFont(self.interface_font, 9, QFont.Weight.DemiBold if selected else QFont.Weight.Normal))
            inset = 9
            if self.options['show_icons'] and not icons_only:
                sz = max(10, round(band-8)); icon.paint(p, 6, round(h-band+4), sz, sz); inset = sz+12
            p.setPen(QColor(colors['Text']))
            text = p.fontMetrics().elidedText(client.get('title') or client.get('class', 'Window'),
                                             Qt.TextElideMode.ElideRight, max(1, round(w-inset-8)))
            p.drawText(title_rect.adjusted(inset, 0, -8, 0), Qt.AlignmentFlag.AlignVCenter, text)
        p.setClipping(False); p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(colors['Accent'] if selected else colors['Midlight']), 2.5 if selected else 1.))
        p.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius, radius)

    def mouseReleaseEvent(self, event):
        if self.interactive and event.button() == Qt.MouseButton.LeftButton:
            for index, polygon in reversed(self.hitboxes):
                if polygon.containsPoint(event.position(), Qt.FillRule.OddEvenFill):
                    self.activated.emit(index); event.accept(); return
            self.dismissed.emit(); event.accept(); return
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event):
        if not self.interactive: event.ignore(); return
        delta = event.angleDelta().y() or event.angleDelta().x()
        if delta: self.stepped.emit(-1 if delta > 0 else 1)
        event.accept()

    def hideEvent(self, event):
        self.stack_entering = False
        self.animation.stop(); self.stack_animation.stop()
        self.cards.clear(); self.preview_bounds.clear()
        super().hideEvent(event)


def sample_clients():
    return [dict(address=f'0x{i+1:x}', mapped=True, title=title, **{'class': icon},
                 size=size, workspace={'id': i//2+1, 'name': str(i//2+1)}, monitor=i%3,
                 _icon=QIcon.fromTheme(icon))
            for i, (title, icon, size) in enumerate([
                ('Code · workspace', 'code', [1200, 760]), ('Terminal · build', 'kitty', [900, 600]),
                ('Files · projects', 'system-file-manager', [1000, 700]), ('Browser · reference', 'web-browser', [1200, 800]),
                ('Music · library', 'multimedia-player', [760, 700]), ('Settings · desktop', 'preferences-system', [1000, 650])])]


def sample_pictures(clients):
    """Clearly fictional, theme-aware window contents for the settings preview."""
    colors = theme_runtime.colors(); result = {}
    for index, client in enumerate(clients):
        picture = QPixmap(640, 400); picture.fill(QColor(colors['Base']))
        p = QPainter(picture); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(0, 0, 640, 30, QColor(colors['AlternateBase']))
        p.setPen(QColor(colors['Text'])); p.setFont(QFont(theme_runtime.ui_font(), 10))
        p.drawText(12, 21, client['title']); p.fillRect(0, 32, 118, 368, QColor(colors['Window']))
        for row in range(8):
            p.setPen(QColor(colors['Accent'] if row == index else colors['PlaceholderText']))
            p.drawText(12, 62+row*29, ('Workspace', 'Projects', 'Library', 'Favorites', 'Recent', 'Tools', 'Settings', 'About')[row])
        if index in (0, 1):
            p.setFont(QFont('JetBrains Mono', 11))
            lines = ['// HYPER FUSION', '', 'void create_workspace() {', '    auto desktop = Fusion();',
                     '    desktop.open("possibilities");', '    desktop.animate();', '}', '', '> ready to build_']
            for row, line in enumerate(lines):
                p.setPen(QColor(colors['Accent'] if row%3 == 0 else colors['Text'])); p.drawText(140, 65+row*31, line)
        else:
            for row in range(2):
                for col in range(3):
                    rect = QRectF(140+col*160, 58+row*150, 142, 126)
                    p.setPen(QPen(QColor(colors['Midlight']), 1)); p.setBrush(QColor(colors['AlternateBase'])); p.drawRoundedRect(rect, 8, 8)
                    icon = clients[(col+row+index)%len(clients)]['_icon']; icon.paint(p, round(rect.x()+47), round(rect.y()+25), 48, 48)
                    p.setPen(QColor(colors['Text'])); p.drawText(rect.adjusted(5, 85, -5, -5), Qt.AlignmentFlag.AlignCenter, ['Projects', 'Workspace', 'Collection'][col])
        p.end(); result[client['address']] = picture
    return result
