"""Actual alpha composition and GIF decoding/lifetime, independent of layout."""
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image
from PyQt6.QtCore import Qt, QRectF, QEvent
from PyQt6.QtGui import QImage, QPainter, QPixmap, QMovie
from PyQt6.QtTest import QTest, QSignalSpy
from PyQt6.QtWidgets import QApplication, QWidget

import runtime
from launcher_surfaces import StripImage, from_saved, normalize, overrides, paint_group, paint_tile

APP=QApplication.instance() or QApplication([])


class SurfaceTests(unittest.TestCase):
    def test_opacity_is_exact_with_and_without_group_art_in_all_palettes(self):
        picture=QPixmap(40,20);picture.fill(Qt.GlobalColor.white)
        for style in runtime.DESIGNS:
            for mode in runtime.MODES:
                colors=runtime.colors(mode,style)
                for opacity in (0,40,50,60,100):
                    for art in (None,picture):
                        with self.subTest(style=style,mode=mode,opacity=opacity,art=bool(art)):
                            canvas=QImage(100,40,QImage.Format.Format_ARGB32_Premultiplied);canvas.fill(0)
                            painter=QPainter(canvas)
                            paint_group(painter,QRectF(0,0,100,40),colors,style,opacity,art);painter.end()
                            self.assertLessEqual(abs(canvas.pixelColor(50,20).alpha()-round(255*opacity/100)),1)
                    canvas=QImage(100,40,QImage.Format.Format_ARGB32_Premultiplied);canvas.fill(0)
                    painter=QPainter(canvas)
                    paint_tile(painter,QRectF(0,0,100,40),colors,style,mode,opacity);painter.end()
                    self.assertLessEqual(abs(canvas.pixelColor(50,20).alpha()-round(255*opacity/100)),1)

    def test_gif_advances_pauses_when_hidden_and_releases_when_replaced(self):
        with tempfile.TemporaryDirectory() as directory:
            gif=Path(directory)/'strip.gif';png=Path(directory)/'still.png'
            Image.new('RGB',(40,20),'red').save(gif,save_all=True,
                append_images=[Image.new('RGB',(40,20),'blue')],duration=[50,70],loop=0)
            Image.new('RGB',(40,20),'green').save(png)
            host=QWidget();image=StripImage(host);frames=QSignalSpy(image.changed)
            try:
                image.load(str(gif))
                self.assertFalse(image.frame.isNull())
                self.assertNotEqual(image.movie.state(),QMovie.MovieState.Running)
                host.show();QTest.qWait(180)
                self.assertGreater(len(frames),2)
                host.hide();count=len(frames);QTest.qWait(160)
                self.assertEqual(len(frames),count)
                self.assertEqual(image.movie.state(),QMovie.MovieState.Paused)
                host.show();QTest.qWait(150);self.assertGreater(len(frames),count)
                image.set_enabled(False);count=len(frames);QTest.qWait(140)
                self.assertEqual(len(frames),count)
                image.load(str(png));self.assertIsNone(image.movie)
                self.assertEqual(image.frame.toImage().pixelColor(10,10).name(),'#008000')
                image.load('');self.assertTrue(image.frame.isNull())
            finally:
                host.deleteLater();APP.sendPostedEvents(None,QEvent.Type.DeferredDelete)

    def test_older_or_malformed_preferences_fall_back_without_sharing_drafts(self):
        defaults=normalize({})
        bad=normalize({'raw':{'tile_opacity':False,'group_opacity':-1,'group_image':42},'modern':None})
        self.assertEqual(bad,defaults)
        bad['raw']['tile_opacity']=99
        self.assertEqual(normalize({}),defaults)

    def test_every_start_menu_uses_the_fresh_install_opacities(self):
        from settings_profiles.factory import THEME_DEFAULTS
        bundled = json.loads(Path(__file__).with_name('state.json').read_text())
        expected = {'tile_opacity': 40, 'group_opacity': 60, 'sidebar_opacity': 40, 'group_image': ''}
        for state in ({}, bundled, {**bundled, **THEME_DEFAULTS}):
            settings = normalize(state.get('launcher_surfaces', {}))
            self.assertEqual(settings, dict.fromkeys(runtime.DESIGNS, expected))

    def test_upgrade_inherits_stock_opacities_and_preserves_custom_surfaces(self):
        old = {style: dict(entry, group_opacity=50) for style, entry in normalize({}).items()}
        old['hollowgrove'].update(tile_opacity=82, group_opacity=25, sidebar_opacity=70)
        old['modern'].update(tile_opacity=51, group_opacity=100, sidebar_opacity=51, group_image='strip.gif')
        old['raw'].update(tile_opacity=0, sidebar_opacity=77)
        resolved = from_saved(old)
        self.assertEqual(resolved['hollowgrove'], normalize({})['hollowgrove'])
        self.assertEqual(resolved['modern'], dict(normalize({})['modern'], group_image='strip.gif'))
        self.assertEqual(resolved['raw'], old['raw'])
        saved = overrides(resolved)
        self.assertEqual(saved, {'raw': {'tile_opacity': 0, 'group_opacity': 50, 'sidebar_opacity': 77},
                                 'modern': {'group_image': 'strip.gif'}})
        self.assertEqual(from_saved(saved), resolved)
        self.assertEqual(overrides(normalize({})), {})

        first_release = {'raw': {'tile_opacity': 45, 'group_opacity': 0, 'group_image': ''},
                         'modern': {'tile_opacity': 100, 'group_opacity': 100, 'group_image': ''}}
        self.assertEqual(from_saved(first_release), normalize({}))


if __name__=='__main__':unittest.main()
