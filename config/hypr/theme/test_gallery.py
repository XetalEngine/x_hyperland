"""Browsing, filtering and previewing must not apply a theme or lose a choice."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parent))
from PyQt6.QtCore import QEvent, QPoint, QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QEnterEvent, QPixmap
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QComboBox
import runtime
from gallery import DesignPage

QT = QApplication.instance() or QApplication([])


class GalleryTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(); self.addCleanup(self.directory.cleanup)
        state = Path(self.directory.name)/'state.json'; state.write_text(json.dumps({'design': 'shadowedge', 'mode': 'dark'}))
        patched = patch.object(runtime, 'STATE', state); patched.start(); self.addCleanup(patched.stop)
        self.owner = Mock(); self.owner.design = QComboBox(); self.owner.mode = QComboBox()
        for name, title in runtime.DESIGNS.items(): self.owner.design.addItem(title, name)
        for name, title in runtime.MODES.items(): self.owner.mode.addItem(title, name)
        self.owner.design.setCurrentIndex(self.owner.design.findData('shadowedge'))
        self.owner.mode.setCurrentIndex(self.owner.mode.findData('dark'))
        self.page = DesignPage(self.owner); self.page.refresh(); self.page.resize(1040, 740); self.page.show()
        self.page.search.setFocus(); QT.processEvents(); self.addCleanup(self.dispose)

    def dispose(self):
        self.page.hide(); self.page.deleteLater(); QT.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def visible(self): return [name for name, card in self.page.cards.items() if not card.isHidden()]

    def test_search_across_collections_keeps_selection_and_handles_no_results(self):
        for query, expected in (('  BLUE  ', ['modern', 'binaryknife', 'tidalglass', 'hyperfusionblue', 'starcraft', 'polaris', 'hp4']),
                                ('moon rain', ['shadowedge', 'amazon']), ('CANDY', ['candycloud']),
                                ('audi a4 sedan', ['midnightrun']),
                                ('tux north star', ['polaris']),
                                ('terran protoss', ['starcraft']),
                                ('HP4', ['hp4']),
                                ('no-such-theme', [])):
            self.page.search.setText(query); self.page.refresh(); QT.processEvents()
            self.assertEqual(self.visible(), expected)
            self.assertEqual(self.page.empty.isVisible(), not expected)
            self.assertTrue(self.page.cards['shadowedge'].isChecked())
        self.owner.select_preset.assert_not_called()

    def test_artwork_toggle_warms_the_actual_covers_and_releases_offscreen_images(self):
        self.page.set_artwork_cached(True)
        cards = list(self.page.cards.values())
        self.assertTrue(all(card.hero is not None and not card.hero.isNull() for card in cards))
        before = cards[0].hero.toImage()
        cards[0].wallpapers.load_pictures()
        self.page.set_artwork_cached(False)
        self.assertIsNotNone(cards[0].hero)
        self.assertIsNone(cards[-1].hero)
        scroll = self.page.scroll.verticalScrollBar()
        scroll.setValue(scroll.maximum()); QT.processEvents()
        self.assertIsNone(cards[0].hero)
        self.assertIsNone(cards[0].wallpapers.pictures)
        self.assertIsNotNone(cards[-1].hero)
        scroll.setValue(0); QT.processEvents()
        self.assertEqual(cards[0].hero.toImage(), before)
        self.page.hide(); QT.processEvents()
        self.assertTrue(all(card.hero is None for card in cards))
        self.page.set_artwork_cached(True)
        self.assertEqual(cards[0].hero.toImage(), before)
        self.owner.select_preset.assert_not_called()
        self.page.search.clear(); QT.processEvents()
        self.assertEqual(self.visible(), list(runtime.DESIGNS))
        self.assertFalse(self.page.empty.isVisible())

    def test_wallpaper_preview_closes_on_leave_even_after_click_and_never_selects_a_preset(self):
        self.page.search.setText('shadow'); QT.processEvents()
        card = self.page.cards['shadowedge']; reveal = card.wallpapers
        self.assertIsNone(reveal.pictures)
        QT.sendEvent(reveal, QEnterEvent(QPointF(10, 10), QPointF(10, 10), QPointF(10, 10)))
        QTest.qWait(200); self.assertEqual(reveal.amount, 1.)
        self.assertEqual(len(reveal.pictures), 3); self.assertTrue(all(not p.isNull() for p in reveal.pictures))
        QTest.mouseClick(reveal, Qt.MouseButton.LeftButton)
        self.assertFalse(reveal.hasFocus()); self.assertFalse(reveal.isCheckable())
        QT.sendEvent(reveal, QEvent(QEvent.Type.Leave)); QTest.qWait(200); self.assertEqual(reveal.amount, 0.)
        reveal.setFocus(); QTest.qWait(200); self.assertEqual(reveal.amount, 1.)
        QTest.keyClick(reveal, Qt.Key.Key_Space)
        self.page.search.setFocus(); QTest.qWait(200); self.assertEqual(reveal.amount, 0.)
        reveal.setFocus(); QTest.keyClick(reveal, Qt.Key.Key_Escape); QTest.qWait(200)
        self.assertEqual(reveal.amount, 0.)
        reveal.setFocus(); QTest.qWait(200)
        QT.sendEvent(reveal, QEvent(QEvent.Type.Leave)); QTest.qWait(200); self.assertEqual(reveal.amount, 0.)
        reveal.setFocus(); self.page.search.setText('ocean'); QT.processEvents()
        self.assertFalse(reveal.animation.state().value)
        self.owner.select_preset.assert_not_called()
        self.page.search.clear(); card.click(); self.owner.select_preset.assert_called_once_with('shadowedge')

    def test_two_columns_and_narrow_fallback_keep_browsing_position(self):
        # Desktop themes style ordinary push buttons. Custom painted cards
        # must keep their artwork height after Qt's stylesheet polish.
        self.page.setStyleSheet(runtime.stylesheet('QPushButton { min-height:20px; padding:10px 14px; }', 'dark', 'hp4'))
        for width in (1280, 720):
            self.page.resize(width, 600); QT.processEvents(); QT.processEvents()
            columns = 2 if width == 1280 else 1
            self.assertEqual(self.page.columns, columns)
            cards = list(self.page.cards.values())
            for index,card in enumerate(cards):
                self.assertEqual(card.height(),304)
                self.assertEqual(card.x(), cards[index % columns].x())
                self.assertLessEqual(card.width(), self.page.scroll.viewport().width())
                if index % columns: self.assertEqual(card.y(), cards[index-1].y())
                if index >= columns: self.assertGreater(card.y(), cards[index-columns].y()+card.height())
            self.assertEqual(self.page.scroll.horizontalScrollBar().maximum(), 0)
            self.page.scroll.ensureWidgetVisible(self.page.cards['shadowedge'], 0, 0); QT.processEvents()
            value = self.page.scroll.verticalScrollBar().value(); self.assertGreater(value, 0)
            self.page.refresh(); self.assertEqual(self.page.scroll.verticalScrollBar().value(), value)
            self.assertTrue(self.page.scroll.viewport().rect().contains(
                self.page.cards['shadowedge'].mapTo(self.page.scroll.viewport(), QPoint(5, 5))))

    def test_expanded_wallpaper_collection_remains_visible_without_applying_it(self):
        self.page.search.setText('midnight run'); QT.processEvents()
        card = self.page.cards['midnightrun']; reveal = card.wallpapers
        colors = ['#cc3344', '#33cc55', '#3344cc', '#ccaa33', '#33bbcc', '#cc33aa', '#ff7733', '#7799ff', '#aaff33']
        paths = []
        for index, color in enumerate(colors):
            path = Path(self.directory.name)/f'extra-{index}.png'
            pixmap = QPixmap(80, 48); pixmap.fill(QColor(color)); self.assertTrue(pixmap.save(str(path)))
            paths.append(path)
        for count in (6, 9):
            card.paths = paths[:count]; reveal.pictures = None
            for width in (720, 1280):
                with self.subTest(count=count, width=width):
                    self.page.resize(width, 600); QT.processEvents()
                    collapsed_width = reveal.width()
                    reveal.setFocus(); QTest.qWait(200)
                    self.assertEqual(len(reveal.pictures), count)
                    self.assertTrue(all(not p.isNull() for p in reveal.pictures))
                    if count == 9 and width == 720: self.assertGreater(reveal.width(), collapsed_width)
                    boxes = reveal.preview_boxes(); shot = reveal.grab().toImage()
                    self.assertEqual(len(boxes), count)
                    for index, box in enumerate(boxes):
                        self.assertTrue(QRectF(reveal.rect()).contains(box))
                        self.assertGreaterEqual(box.width(), 100); self.assertGreaterEqual(box.height(), 45)
                        self.assertTrue(all(not box.intersects(other) for other in boxes[index+1:]))
                        # Each generated fixture appears in its own visible thumbnail.
                        actual = shot.pixelColor(round(box.center().x()), round(box.top()+8))
                        expected = QColor(colors[index])
                        self.assertLess(max(abs(actual.red()-expected.red()),abs(actual.green()-expected.green()),abs(actual.blue()-expected.blue())), 65)
                    QTest.keyClick(reveal, Qt.Key.Key_Escape); QTest.qWait(200)
                    self.assertEqual(reveal.amount, 0.)
                    self.assertEqual(reveal.width(), collapsed_width)
        self.owner.select_preset.assert_not_called()


if __name__ == '__main__': unittest.main()
