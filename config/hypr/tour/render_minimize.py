#!/usr/bin/env python3
"""Render tour pictures from the same artwork as the Settings dock gallery."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from pathlib import Path
import sys
from unittest.mock import patch

from PyQt6.QtCore import QRectF
from PyQt6.QtGui import QColor, QImage, QPainter
from PyQt6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from effects.minimize import artwork, gallery, model
import runtime


def main():
    app = QApplication.instance() or QApplication([])
    app.setStyle('Fusion')
    destination = ROOT/'tour/media'
    colors = runtime.colors('dark', style='binaryknife')
    for key in model.DOCK_STYLES:
        style = 'binaryknife' if key == 'follow' else key
        image = QImage(600, 260, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(QColor(colors['Base']))
        painter = QPainter(image); painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        artwork.dock(painter, QRectF(24, 30, 552, 200), style,
                     runtime.colors('dark', style=style), phase=.8)
        painter.end()
        assert image.save(str(destination/('minimize-dock-'+key+'.webp')), 'WEBP', 90)
    # The preview draws the same stack and Waybar behavior as the Settings page.
    with patch.object(runtime, 'design', return_value='binaryknife'), patch.object(runtime, 'colors', return_value=colors):
        for name,presentation,effect in (('stack','stack','fireball'), ('waybar','waybar','fireball'), ('waybar-none','waybar','none')):
            scene = gallery.DockPreview(); scene.resize(600, 260)
            scene.configure(dict(model.DEFAULTS, presentation=presentation, effect=effect, waybar_text=True))
            if presentation == 'waybar': scene.restore_window(1)
            scene.phase = .8
            assert scene.grab().save(str(destination/('minimize-'+name+'.webp')), 'WEBP', 90)
            scene.close()
    print(f'Rendered {len(model.DOCK_STYLES)} dock designs, both Waybar effects, and the classic stack.')


if __name__ == '__main__': main()
