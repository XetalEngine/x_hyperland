"""Launcher surface preferences and shared painting for Apps and Design previews."""
from pathlib import Path
import math

from PyQt6.QtCore import QObject, QEvent, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QImageReader, QLinearGradient, QMovie, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import QApplication

import runtime

DEFAULTS = {
    style: {'tile_opacity': 40, 'group_opacity': 60, 'sidebar_opacity': 40, 'group_image': ''}
    for style in runtime.DESIGNS
}

# Earlier saves expanded every style, including untouched factory choices.
# Triples are icon background, group strip and left menu, in that order.
_OPACITIES = ('tile_opacity', 'group_opacity', 'sidebar_opacity')
_OLD_STYLE_DEFAULTS = {
    'raw': (45, 0, 45), 'modern': (100, 100, 100), 'breakpoint': (94, 0, 45),
    'binaryknife': (94, 32, 60), 'tidalglass': (86, 22, 38), 'porcelainink': (24, 28, 60),
    'obsidianforge': (100, 62, 90), 'candycloud': (100, 30, 64), 'shadowedge': (100, 30, 82),
    'hollowgrove': (82, 25, 70), 'gildedhollow': (94, 35, 82), 'hyperfusionblue': (100, 38, 94),
    'midnighttransit': (100, 40, 100), 'blackwood': (100, 45, 100), 'atomicafterglow': (100, 45, 100),
    'mycelium': (100, 32, 94), 'mystery98': (100, 100, 100), 'platform95': (100, 100, 100),
    'midnightrun': (100, 50, 98), 'prisonbreak': (100, 100, 100), 'killerinstinct': (100, 90, 100),
    'kitemple': (100, 90, 100), 'kiprimal': (100, 90, 100), 'kifireice': (100, 90, 100),
    'starcraft': (100, 90, 100), 'mortalkombat2': (100, 90, 100), 'facadasexu': (100, 90, 100),
    'infernalencore': (100, 65, 100), 'polaris': (100, 55, 96), 'hp4': (100, 100, 100),
    'integra': (100, 95, 100), 'ghostspectre': (95, 90, 96), 'amazon': (100, 85, 100),
    'leviathan': (100, 60, 100), 'ghostbusters': (100, 75, 100),
}
# Fresh profiles from that release also shipped these six overrides.
_OLD_BUNDLED = {
    style: {'tile_opacity': tile, 'sidebar_opacity': sidebar}
    for style, tile, sidebar in (
        ('integra', 38, 40), ('kiprimal', 75, 54), ('infernalencore', 93, 53),
        ('blackwood', 57, 57), ('midnighttransit', 53, 29), ('modern', 51, 51),
    )
}


def normalize(value, strict=False):
    """Return independent, complete settings; tolerate old/malformed saved state."""
    if not isinstance(value, dict):
        if strict: raise ValueError('Choose valid Apps surface settings.')
        value = {}
    result = {style: dict(defaults) for style, defaults in DEFAULTS.items()}
    for style, defaults in DEFAULTS.items():
        entry = value.get(style, {})
        if not isinstance(entry, dict):
            if strict: raise ValueError('Choose valid Apps surface settings.')
            continue
        for key, default in defaults.items():
            choice = entry.get(key, default)
            valid = (isinstance(choice, str) and not any(c in choice for c in '\r\n\0')) if key == 'group_image' else (type(choice) is int and 0 <= choice <= 100)
            if not valid:
                if strict: raise ValueError('Opacity must be between 0 and 100; choose a valid group-strip image.')
                choice = default
            result[style][key] = choice
    return result


def from_saved(value):
    """Resolve inherited settings in a live profile. Preset snapshots stay literal."""
    if value == _OLD_BUNDLED:
        return normalize({})
    result = normalize(value)
    if not isinstance(value, dict) or not {'raw', 'modern'} <= value.keys():
        return result
    fields = DEFAULTS['raw'].keys()
    required = fields - {'sidebar_opacity'}  # The first release had no sidebar control.
    if not all(isinstance(entry, dict) and required <= entry.keys() <= fields for entry in value.values()):
        return result
    if not any(entry['group_image'] == '' for entry in value.values()):
        return result
    for style, entry in value.items():
        old = _OLD_STYLE_DEFAULTS.get(style)
        if old is None or style not in result:
            continue
        bundled = _OLD_BUNDLED.get(style, {})
        shipped = (bundled.get('tile_opacity', old[0]), old[1], bundled.get('sidebar_opacity', old[2]))
        triple = tuple(entry.get(key, default) for key, default in zip(_OPACITIES, old))
        if all(type(v) is int for v in triple) and triple in (old, shipped, (40, 50, 40)):
            result[style].update({key: DEFAULTS[style][key] for key in _OPACITIES})
    return result


def overrides(settings):
    """Store only differences so untouched surfaces inherit future defaults."""
    result = {}
    for style, entry in settings.items():
        changed = {key: choice for key, choice in entry.items() if choice != DEFAULTS[style][key]}
        if changed:
            result[style] = changed
    return result


def image_path(choice):
    if not choice: return None
    path = Path(choice).expanduser()
    return path if path.is_absolute() else runtime.ROOT / path


class StripImage(QObject):
    """One scaled decoder shared by all strips in a view, paused while hidden."""
    changed = pyqtSignal()

    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self.path = None
        self.signature = None
        self.movie = None
        self.frame = QPixmap()
        self.enabled = True
        self.error = ''
        host.installEventFilter(self)
        QApplication.instance().aboutToQuit.connect(self.stop)

    def load(self, choice):
        path = image_path(choice)
        try:
            info = path.stat() if path else None
            signature = (path, info.st_mtime_ns, info.st_size) if info else None
        except OSError: signature = (path, None, None)
        if signature == self.signature: return
        self.signature = signature
        self.path = path
        if self.movie:
            self.movie.stop()
            self.movie.frameChanged.disconnect(self.frame_changed)
            self.movie.deleteLater()
            self.movie = None
        self.frame = QPixmap()
        self.error = ''
        if path:
            reader = QImageReader(str(path))
            reader.setAutoTransform(True)
            size = reader.size()
            if size.isValid(): size = size.scaled(1280, 720, Qt.AspectRatioMode.KeepAspectRatio)
            if reader.supportsAnimation():
                self.movie = QMovie(str(path), parent=self)
                if size.isValid(): self.movie.setScaledSize(size)
                self.movie.frameChanged.connect(self.frame_changed)
                self.movie.jumpToFrame(0)
                self.sync()
            else:
                if size.isValid(): reader.setScaledSize(size)
                self.frame = QPixmap.fromImage(reader.read())
            if self.frame.isNull(): self.error = 'This image could not be read. Choose another image.'
        self.changed.emit()

    def frame_changed(self, _):
        if self.movie:
            self.frame = self.movie.currentPixmap()
            self.changed.emit()

    def set_enabled(self, enabled):
        self.enabled = enabled
        self.sync()

    def sync(self):
        if not self.movie: return
        if self.host.isVisible() and self.enabled:
            if self.movie.state() == QMovie.MovieState.NotRunning: self.movie.start()
            else: self.movie.setPaused(False)
        elif self.movie.state() == QMovie.MovieState.Running:
            self.movie.setPaused(True)

    def eventFilter(self, watched, event):
        if event.type() in (QEvent.Type.Show, QEvent.Type.Hide): self.sync()
        return False

    def stop(self):
        if self.movie: self.movie.stop()


def paint_tile(p, box, colors, style, mode, opacity, selected=False, hover=0, radius=None):
    """Opacity affects the card only; icons, text and focus remain independent."""
    if style=='prisonbreak':
        from prisonbreak import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    elif style=='infernalencore':
        from infernalencore import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    elif style=='facadasexu':
        from facadasexu import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    elif style=='killerinstinct':
        from killerinstinct import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    elif style=='kitemple':
        from kitemple import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    elif style=='kiprimal':
        from kiprimal import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    elif style=='kifireice':
        from kifireice import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    elif style=='starcraft':
        from starcraft import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    elif style=='mortalkombat2':
        from mortalkombat2 import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    if style=='midnightrun':
        from midnightrun import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    if style=='ghostbusters':
        from ghostbusters import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    elif style=='ghostspectre':
        from ghostspectre import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    elif style=='integra':
        from integra import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    elif style=='hp4':
        from hp4 import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    elif style=='amazon':
        from amazon import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    elif style=='leviathan':
        from leviathan import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    if style=='polaris':
        from polaris import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    if style=='mystery98':
        from mystery98 import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    elif style=='platform95':
        from platform95 import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    if style=='mycelium':
        from mycelium import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    if style=='atomicafterglow':
        from atomicafterglow import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    if style=='blackwood':
        from blackwood import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    if style=='midnighttransit':
        from midnighttransit import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    if style=='hyperfusionblue':
        from hyperfusionblue import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    if style=='gildedhollow':
        from gildedhollow import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    if style=='hollowgrove':
        from hollowgrove import paint_tile
        paint_tile(p,box,colors,opacity,selected,hover>0)
        return
    if style=='shadowedge':
        from shadowedge import paint_tile as shadow_tile
        shadow_tile(p,box,colors,opacity,selected,bool(hover))
        return
    if style=='candycloud':
        from candycloud import paint_tile as cloud_tile
        cloud_tile(p,box,colors,opacity,selected,bool(hover))
        return
    if style=='obsidianforge':
        from obsidianforge import paint_tile as forge_tile
        forge_tile(p,box,colors,opacity,selected,bool(hover))
        return
    if style=='porcelainink':
        from porcelainink import paint_tile as ink_tile
        ink_tile(p,box,colors,opacity,selected,bool(hover))
        return
    if style=='tidalglass':
        from tidalglass import paint_surface
        paint_surface(p,box,colors,18 if radius is None else radius,opacity,selected or bool(hover))
        return
    p.save()
    gradient = QLinearGradient(box.topLeft(), box.bottomRight())
    modern = style != 'raw'
    if modern:
        surface = (colors['Highlight'] if selected else colors['Mid'] if hover else colors['AlternateBase']) if style in ('breakpoint','binaryknife') else (colors['Button'] if selected or hover else colors['AlternateBase'])
        start = end = QColor(surface)
    elif mode == 'light':
        start, end = QColor('#d7e8eb' if selected else '#edf3f9'), QColor('#dbe8f1')
    else:
        start, end = QColor(55, 83, 111), QColor(20, 34, 52)
        if selected or hover: start = start.lighter(round(100 + 12 * hover + 8 * selected))
    start.setAlphaF(opacity / 100)
    end.setAlphaF(opacity / 100)
    gradient.setColorAt(0, start); gradient.setColorAt(1, end)
    border = QColor(colors['Accent'] if selected or (style in ('breakpoint','binaryknife') and hover) else colors['Midlight']) if modern else QColor(113, 218, 205)
    border.setAlphaF(1 if modern and selected else .61 if selected else max(.37 * hover, opacity / 100 * (1 if modern else .22)))
    p.setBrush(gradient); p.setPen(QPen(border, 1))
    radius = (4 if style=='binaryknife' else 12 if style=='breakpoint' else 15 if modern else 10) if radius is None else radius
    p.drawRoundedRect(box, radius, radius)
    p.restore()


def paint_group(p, box, colors, style, opacity, image=None, focused=False, hovered=False):
    p.save()
    radius = 4 if style in ('killerinstinct', 'kitemple', 'kiprimal', 'kifireice', 'starcraft','mortalkombat2') else 8 if style=='facadasexu' else 10 if style=='ghostbusters' else 6 if style=='leviathan' else 12 if style == 'polaris' else 5 if style in ('infernalencore','prisonbreak') else 7 if style == 'midnightrun' else 1 if style in ('platform95','mystery98') else 2 if style == 'shadowedge' else 22 if style == 'candycloud' else 3 if style == 'obsidianforge' else 2 if style == 'porcelainink' else 16 if style == 'tidalglass' else 4 if style == 'binaryknife' else 10 if style == 'modern' else 8
    clip = QPainterPath(); clip.addRoundedRect(box, radius, radius)
    p.setClipPath(clip, Qt.ClipOperation.IntersectClip)
    p.setOpacity(p.opacity() * opacity / 100)
    if image is not None and not image.isNull():
        # Composite first, then fade once: 50% means 50% even with a photo,
        # a solid underlay and the text-legibility tint stacked together.
        ratio = p.device().devicePixelRatioF()
        layer = QPixmap(math.ceil(box.width() * ratio), math.ceil(box.height() * ratio))
        layer.setDevicePixelRatio(ratio); layer.fill(QColor(colors['Button']))
        brush = QPainter(layer); brush.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        scale = max(box.width() / image.width(), box.height() / image.height())
        target = QRectF(0, 0, image.width() * scale, image.height() * scale)
        target.moveCenter(QRectF(0, 0, box.width(), box.height()).center())
        brush.drawPixmap(target, image, QRectF(image.rect()))
        shade = QColor(colors['Window']); shade.setAlpha(160)
        brush.fillRect(QRectF(0, 0, box.width(), box.height()), shade); brush.end()
        p.drawPixmap(box, layer, QRectF(layer.rect()))
    elif style == 'prisonbreak':
        from prisonbreak import paint_surface
        paint_surface(p,box,colors)
    elif style == 'infernalencore':
        from infernalencore import paint_surface
        paint_surface(p,box,colors)
    elif style == 'facadasexu':
        from facadasexu import paint_surface
        paint_surface(p,box,colors)
    elif style == 'killerinstinct':
        from killerinstinct import paint_surface
        paint_surface(p,box,colors)
    elif style == 'kitemple':
        from kitemple import paint_surface
        paint_surface(p,box,colors)
    elif style == 'kiprimal':
        from kiprimal import paint_surface
        paint_surface(p,box,colors)
    elif style == 'kifireice':
        from kifireice import paint_surface
        paint_surface(p,box,colors)
    elif style == 'starcraft':
        from starcraft import paint_surface
        paint_surface(p,box,colors)
    elif style == 'mortalkombat2':
        from mortalkombat2 import paint_surface
        paint_surface(p,box,colors)
    elif style == 'midnightrun':
        from midnightrun import paint_surface
        paint_surface(p,box,colors)
    elif style == 'ghostbusters':
        from ghostbusters import paint_surface
        paint_surface(p,box,colors)
    elif style == 'ghostspectre':
        from ghostspectre import paint_surface
        paint_surface(p,box,colors)
    elif style == 'integra':
        from integra import paint_surface
        paint_surface(p,box,colors)
    elif style == 'hp4':
        from hp4 import paint_surface
        paint_surface(p,box,colors)
    elif style == 'amazon':
        from amazon import paint_surface
        paint_surface(p,box,colors)
    elif style == 'leviathan':
        from leviathan import paint_surface
        paint_surface(p,box,colors)
    elif style == 'polaris':
        from polaris import paint_surface
        paint_surface(p,box,colors)
    elif style == 'mystery98':
        from mystery98 import paint_surface
        paint_surface(p,box,colors)
    elif style == 'platform95':
        from platform95 import paint_surface
        paint_surface(p,box,colors)
    else:
        p.fillRect(box, QColor(colors['Button']))
    p.restore()
    if focused or hovered:
        p.save(); p.setBrush(Qt.BrushStyle.NoBrush)
        color = QColor(colors['Accent']); color.setAlpha(200 if focused else 85)
        p.setPen(QPen(color, 1)); p.drawRoundedRect(box.adjusted(.5, .5, -.5, -.5), radius, radius)
        p.restore()
