"""Exercise the normal Paint controls and the pixels they put on disk."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PyQt6.QtCore import QPoint, QRect, QSize, Qt
from PyQt6.QtGui import QColor, QImage, QImageReader, QPolygon, QRegion
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox, QToolBar

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'config/hypr'))
from paint.document import Document, blank, flood_fill, read_image, write_image
from paint.window import PaintWindow


WHITE, BLACK, RED, BLUE = map(QColor, ('white', 'black', 'red', 'blue'))
LEFT = Qt.MouseButton.LeftButton
CTRL = Qt.KeyboardModifier.ControlModifier


class PaintDocumentTests(unittest.TestCase):
    def test_fresh_document_starts_transparent(self):
        doc = Document()
        self.assertTrue(doc.transparent)
        self.assertEqual(doc.image.pixelColor(0, 0).alpha(), 0)

    def test_png_alpha_and_flat_formats(self):
        image = blank(QSize(48, 28), Qt.GlobalColor.transparent)
        for y in range(28):
            for x in range(24, 48):
                image.setPixelColor(x, y, RED)
        image.setPixelColor(3, 4, QColor(0, 0, 255, 128))
        with tempfile.TemporaryDirectory() as tmp:
            for extension, fmt in (('PNG', b'png'), ('bmp', b'bmp'), ('jpg', b'jpeg'), ('jpeg', b'jpeg')):
                with self.subTest(extension=extension):
                    path = Path(tmp) / ('picture.' + extension)
                    write_image(path, image)
                    self.assertEqual(bytes(QImageReader(str(path)).format()), fmt)
                    saved = read_image(path)
                    self.assertEqual(saved.size(), image.size())
                    if fmt == b'png':
                        self.assertEqual(saved.pixelColor(3, 4), image.pixelColor(3, 4))
                        self.assertEqual(saved.pixelColor(0, 0).alpha(), 0)
                    elif fmt == b'bmp':
                        self.assertEqual(saved.pixelColor(3, 4), QColor(127, 127, 255))
                        self.assertEqual(saved.pixelColor(0, 0), WHITE)
                    else:
                        self.assertGreaterEqual(saved.pixelColor(8, 20).lightness(), 250)
                    self.assertGreaterEqual(saved.pixelColor(36, 12).red(), 250)
                    self.assertLess(saved.pixelColor(36, 12).green(), 5)

    def test_atomic_save_and_bad_input_preserve_existing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'keep.png'
            path.write_bytes(b'original')
            with self.assertRaises(OSError):
                write_image(path, QImage())
            self.assertEqual(path.read_bytes(), b'original')
            with self.assertRaises(ValueError):
                read_image(path)
            with self.assertRaises(ValueError):
                write_image(path.with_suffix('.txt'), blank(QSize(3, 2), RED))

    def test_lasso_and_repeated_moves_restore_covered_pixels(self):
        doc = Document()
        image = blank(QSize(36, 20), WHITE)
        image.setPixelColor(4, 4, RED)
        image.setPixelColor(12, 12, BLACK)
        image.setPixelColor(21, 4, BLUE)
        doc.reset(image, transparent=False)
        region = QRegion(QPolygon([QPoint(2, 2), QPoint(15, 2), QPoint(2, 15)]))
        doc.select(region, WHITE)
        original = QRect(doc.selection.rect)
        self.assertEqual(doc.selected_pixels().pixelColor(10, 10).alpha(), 0)
        doc.position_selection(original.translated(17, 0))
        self.assertEqual(doc.image.pixelColor(21, 4), RED)
        self.assertEqual(doc.image.pixelColor(12, 12), BLACK)
        self.assertEqual(doc.image.pixelColor(4, 4), WHITE)
        doc.position_selection(original.translated(19, 0))
        doc.delete_selection()
        self.assertEqual(doc.image.pixelColor(21, 4), BLUE)
        self.assertEqual(doc.image.pixelColor(4, 4), WHITE)
        self.assertEqual(doc.image.pixelColor(12, 12), BLACK)

    def test_alpha_fill_stops_at_barrier_and_history_can_branch(self):
        doc = Document()
        image = blank(QSize(12, 8), Qt.GlobalColor.transparent)
        for y in range(8):
            image.setPixelColor(5, y, BLACK)
        doc.reset(image)
        painted = QImage(doc.image)
        ink = QColor(0, 0, 255, 128)
        flood_fill(painted, QPoint(0, 0), ink)
        self.assertEqual(painted.pixelColor(4, 7), ink)
        self.assertEqual(painted.pixelColor(6, 7).alpha(), 0)
        doc.record(painted)
        doc.mark_saved()
        doc.resize_canvas(QSize(16, 16), WHITE)
        self.assertEqual(doc.image.pixelColor(14, 14).alpha(), 0)
        self.assertTrue(doc.dirty)
        doc.undo()
        self.assertFalse(doc.dirty)
        doc.undo()
        self.assertTrue(doc.dirty)
        doc.resize_canvas(QSize(10, 7), WHITE)
        doc.undo(1)
        self.assertEqual(doc.image.size(), QSize(10, 7))
        self.assertTrue(doc.dirty)


class PaintWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['test-paint', '-platform', 'offscreen'])

    def setUp(self):
        self.window = PaintWindow()
        self.doc = self.window.doc
        self.canvas = self.window.canvas
        self.doc.reset(blank(QSize(120, 92), WHITE), transparent=False)
        self.window.show()
        self.window.activateWindow()
        self.canvas.setFocus()
        self.app.processEvents()

    def tearDown(self):
        self.canvas.cancel_input()
        self.doc.mark_saved()
        self.window.close()
        self.window.deleteLater()
        QApplication.sendPostedEvents(None, 0)

    def drag(self, start, end, button=LEFT):
        QTest.mousePress(self.canvas, button, pos=start)
        QTest.mouseMove(self.canvas, end)
        QTest.mouseRelease(self.canvas, button, pos=end)

    def pixels(self, x, y):
        return self.canvas.on_screen(QPoint(x, y))

    def shortcut(self, key, modifiers=CTRL):
        QTest.keyClick(self.canvas, key, modifiers)

    def test_crop_shortcut_select_all_and_undo(self):
        original = QImage(self.doc.image)
        self.shortcut(Qt.Key.Key_A)
        self.assertEqual(self.doc.selection.rect, original.rect())
        self.assertEqual(self.canvas.tool, 'select')
        self.assertTrue(self.window.commands['crop'].isEnabled())
        self.shortcut(Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier)
        self.drag(self.pixels(14, 11), self.pixels(59, 42))
        selection = QRect(14, 11, 46, 32)
        self.assertEqual(self.doc.selection.rect, selection)
        self.shortcut(Qt.Key.Key_X, CTRL | Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(self.doc.image, original.copy(selection))
        self.assertFalse(self.window.commands['crop'].isEnabled())
        self.shortcut(Qt.Key.Key_Z)
        self.assertEqual(self.doc.image, original)
        self.shortcut(Qt.Key.Key_Y)
        self.assertEqual(self.doc.image.size(), selection.size())

    def test_canvas_handles_resize_at_zoom_without_stretching_pixels(self):
        source = blank(QSize(100, 80), WHITE)
        source.setPixelColor(70, 50, RED)
        for handle, dx, dy in [('e', 14, 0), ('s', 0, -11), ('se', 9, 13)]:
            with self.subTest(handle=handle):
                self.doc.reset(source, transparent=False)
                self.window.set_zoom(2)
                grips = self.canvas.handle_points(source.rect(), False)
                self.assertEqual(set(grips), {'s', 'e', 'se'})
                start = grips[handle]
                self.drag(start, start + QPoint(dx*2, dy*2))
                self.assertEqual(self.doc.image.size(), QSize(100+dx, 80+dy))
                self.assertEqual(self.doc.image.pixelColor(70, 50), RED)
                self.assertEqual(self.doc.image.pixelColor(self.doc.image.rect().bottomRight()), WHITE)
                self.shortcut(Qt.Key.Key_Z)
                self.assertEqual(self.doc.image, source)

    def test_crop_includes_both_endpoints_in_every_drag_direction(self):
        self.window.tool_actions['select'].trigger()
        for start, end in [((18, 16), (31, 27)), ((31, 16), (18, 27)),
                           ((18, 27), (31, 16)), ((31, 27), (18, 16))]:
            with self.subTest(start=start):
                self.doc.clear_selection()
                self.drag(self.pixels(*start), self.pixels(*end))
                self.assertEqual(self.doc.selection.rect, QRect(18, 16, 14, 12))

    def test_move_and_all_eight_selection_handles_at_zoom(self):
        source = blank(self.doc.image.size(), WHITE)
        source.setPixelColor(23, 21, RED)
        region = QRect(20, 18, 30, 24)
        self.doc.reset(source, transparent=False)
        self.window.set_zoom(2)
        self.window.tool_actions['select'].trigger()
        self.doc.select(QRegion(region), WHITE)
        self.drag(self.pixels(30, 28), self.pixels(42, 37))
        moved = region.translated(12, 9)
        self.assertEqual(self.doc.selection.rect, moved)
        self.assertEqual(self.doc.image.pixelColor(35, 30), RED)
        self.assertEqual(self.doc.image.pixelColor(23, 21), WHITE)
        for handle in ('nw', 'n', 'ne', 'w', 'e', 'sw', 's', 'se'):
            with self.subTest(handle=handle):
                self.doc.reset(source, transparent=False)
                self.doc.select(QRegion(region), WHITE)
                dx = -6 if 'w' in handle else 6 if 'e' in handle else 0
                dy = -5 if 'n' in handle else 5 if 's' in handle else 0
                start = self.canvas.handle_points(region, True)[handle]
                self.drag(start, start + QPoint(2*dx, 2*dy))
                expected = region.adjusted(min(0, dx), min(0, dy), max(dx, 0), max(dy, 0))
                self.assertEqual(self.doc.selection.rect, expected)
                self.assertEqual(self.doc.image.size(), source.size())
                self.assertEqual(self.doc.selected_pixels(), source.copy(region).scaled(expected.size()))
                self.assertEqual(self.doc.image.copy(expected), self.doc.selected_pixels())

    def test_visible_flip_rotate_buttons_target_selection_and_canvas(self):
        source = blank(QSize(40, 32), WHITE)
        source.setPixelColor(3, 5, RED)
        source.setPixelColor(36, 29, BLUE)
        toolbar = self.window.findChild(QToolBar)
        for operation, expected in [('horizontal', QPoint(36, 5)), ('vertical', QPoint(3, 26)),
                                    ('left', QPoint(5, 36)), ('right', QPoint(26, 3))]:
            with self.subTest(operation=operation):
                self.doc.reset(source, transparent=False)
                button = toolbar.widgetForAction(self.window.commands[operation])
                self.assertTrue(button.isVisible())
                QTest.mouseClick(button, LEFT)
                self.assertEqual(self.doc.image.pixelColor(expected), RED)
                size = source.size().transposed() if operation in ('left', 'right') else source.size()
                self.assertEqual(self.doc.image.size(), size)
        self.doc.reset(source, transparent=False)
        self.doc.select(QRegion(QRect(1, 2, 14, 18)), WHITE)
        QTest.mouseClick(toolbar.widgetForAction(self.window.commands['horizontal']), LEFT)
        self.assertEqual(self.doc.image.pixelColor(12, 5), RED)
        self.assertEqual(self.doc.image.pixelColor(36, 29), BLUE)
        self.assertEqual(self.doc.image.size(), source.size())
        self.shortcut(Qt.Key.Key_A)
        QTest.mouseClick(toolbar.widgetForAction(self.window.commands['right']), LEFT)
        self.assertEqual(self.doc.image.size(), source.size().transposed())
        self.assertEqual(self.doc.selection.rect, self.doc.image.rect())

    def test_pencil_right_color_and_cut_copy_paste(self):
        self.canvas.set_colors(primary=RED, secondary=BLUE)
        self.drag(self.pixels(10, 10), self.pixels(22, 10))
        self.drag(self.pixels(10, 14), self.pixels(22, 14), Qt.MouseButton.RightButton)
        for x in range(10, 23):
            self.assertEqual(self.doc.image.pixelColor(x, 10), RED)
            self.assertEqual(self.doc.image.pixelColor(x, 14), BLUE)
        self.window.tool_actions['select'].trigger()
        self.drag(self.pixels(8, 8), self.pixels(24, 17))
        patch_image = QImage(self.doc.selected_pixels())
        self.shortcut(Qt.Key.Key_C)
        self.assertEqual(self.app.clipboard().image(), patch_image)
        self.shortcut(Qt.Key.Key_X)
        self.assertEqual(self.doc.image.pixelColor(11, 10), BLUE)
        self.doc.reset(blank(QSize(8, 8), WHITE), transparent=False)
        self.shortcut(Qt.Key.Key_V)
        self.assertEqual(self.doc.image, patch_image)
        self.assertEqual(self.doc.selection.rect, patch_image.rect())
        self.shortcut(Qt.Key.Key_Z)
        self.assertEqual(self.doc.image.size(), QSize(8, 8))

    def test_text_commits_once_and_escape_discards_the_next_box(self):
        self.window.tool_actions['text'].trigger()
        self.drag(self.pixels(3, 3), self.pixels(102, 42))
        edit = self.canvas.text_edit
        QTest.keyClicks(edit, 'Paint')
        self.assertTrue(self.window.commands['undo'].isEnabled())
        QTest.keyClick(edit, Qt.Key.Key_A, CTRL)
        self.assertTrue(self.window.commands['copy'].isEnabled())
        self.window.commands['copy'].trigger()
        self.assertEqual(self.app.clipboard().text(), 'Paint')
        QTest.keyClick(edit, Qt.Key.Key_Return, CTRL)
        self.assertIsNone(self.canvas.text_edit)
        self.assertEqual(self.doc.index, 1)
        self.assertNotEqual(self.doc.image, blank(self.doc.image.size(), WHITE))
        QTest.mouseClick(self.canvas, LEFT, pos=self.pixels(3, 49))
        QTest.keyClicks(self.canvas.text_edit, 'discard')
        QTest.keyClick(self.canvas.text_edit, Qt.Key.Key_Escape)
        self.assertEqual(self.doc.index, 1)
        self.shortcut(Qt.Key.Key_Z)
        self.assertEqual(self.doc.image, blank(self.doc.image.size(), WHITE))

    def test_shape_tools_and_freehand_strokes_undo_in_one_step(self):
        paper = QImage(self.doc.image)
        for tool in ('brush', 'spray', 'line', 'rect', 'ellipse', 'roundrect', 'curve', 'polygon'):
            with self.subTest(tool=tool):
                self.window.tool_actions[tool].trigger()
                if tool == 'polygon':
                    for x, y in ((16, 12), (60, 28), (36, 52)):
                        QTest.mouseClick(self.canvas, LEFT, pos=self.pixels(x, y))
                    self.shortcut(Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier)
                else:
                    self.drag(self.pixels(16, 12), self.pixels(60, 52))
                    if tool == 'curve':
                        self.drag(self.pixels(23, 30), self.pixels(15, 42))
                        self.drag(self.pixels(51, 35), self.pixels(65, 12))
                self.assertNotEqual(self.doc.image, paper)
                self.assertFalse(self.canvas.sprayer.isActive())
                self.shortcut(Qt.Key.Key_Z)
                self.assertEqual(self.doc.image, paper)

    def test_fill_picker_eraser_lasso_and_zoom_in_toolbox(self):
        self.canvas.set_colors(primary=RED)
        self.window.tool_actions['fill'].trigger()
        QTest.mouseClick(self.canvas, LEFT, pos=self.pixels(25, 20))
        self.assertEqual(self.doc.image.pixelColor(119, 91), RED)
        self.window.tool_actions['eraser'].trigger()
        self.drag(self.pixels(12, 10), self.pixels(30, 10))
        self.assertEqual(self.doc.image.pixelColor(22, 10), WHITE)
        self.window.tool_actions['picker'].trigger()
        QTest.mouseClick(self.canvas, LEFT, pos=self.pixels(22, 10))
        self.assertEqual(self.canvas.foreground, WHITE)
        self.window.tool_actions['zoom'].trigger()
        QTest.mouseClick(self.canvas, LEFT, pos=self.pixels(25, 25))
        self.assertGreater(self.canvas.zoom, 1)
        self.window.tool_actions['lasso'].trigger()
        points = [self.pixels(x, y) for x, y in ((10, 10), (45, 10), (10, 45), (10, 10))]
        QTest.mousePress(self.canvas, LEFT, pos=points[0])
        for point in points[1:]:
            QTest.mouseMove(self.canvas, point)
        QTest.mouseRelease(self.canvas, LEFT, pos=points[0])
        self.assertTrue(self.doc.selection.source.contains(QPoint(15, 15)))
        self.assertFalse(self.doc.selection.source.contains(QPoint(40, 40)))

    def test_cancelling_save_as_or_failing_to_write_keeps_unsaved_drawing(self):
        self.drag(self.pixels(8, 8), self.pixels(28, 8))
        expected = QImage(self.doc.image)
        with patch.object(QMessageBox, 'question', return_value=QMessageBox.StandardButton.Save), \
             patch.object(QFileDialog, 'getSaveFileName', return_value=('', 'PNG (*.png)')):
            self.window.new_file()
        self.assertEqual(self.doc.image, expected)
        self.assertTrue(self.doc.dirty)
        with tempfile.TemporaryDirectory() as tmp, patch.object(self.window, 'error') as error:
            self.assertFalse(self.window.save_to(Path(tmp) / 'missing' / 'picture.png'))
            error.assert_called_once()
        self.assertTrue(self.doc.dirty)
        self.assertIsNone(self.window.path)

    def test_save_as_default_reopen_and_cancel_discard(self):
        self.window.commands['new'].trigger()
        self.drag(self.pixels(3, 3), self.pixels(15, 3))
        expected = QImage(self.doc.image)
        with tempfile.TemporaryDirectory() as tmp:
            stem = Path(tmp) / 'my picture'
            with patch.object(QFileDialog, 'getSaveFileName', return_value=(str(stem), 'PNG (*.png)')):
                self.assertTrue(self.window.save())
            self.assertEqual(self.window.path, stem.with_suffix('.png'))
            saved = QImageReader(str(self.window.path)).read()
            self.assertEqual(saved.pixelColor(0, 0).alpha(), 0)
            self.assertEqual(saved.pixelColor(9, 3), BLACK)
            self.assertFalse(self.doc.dirty)
            self.drag(self.pixels(4, 8), self.pixels(14, 8))
            with patch.object(QMessageBox, 'question', return_value=QMessageBox.StandardButton.Cancel):
                self.window.new_file()
                self.assertTrue(self.doc.dirty)
                self.assertFalse(self.window.close())
            with patch.object(QMessageBox, 'question', return_value=QMessageBox.StandardButton.Discard):
                self.assertTrue(self.window.open_path(stem.with_suffix('.png')))
            self.assertEqual(self.doc.image, expected)
            self.assertFalse(self.doc.dirty)

    def test_erasing_an_opaque_png_or_a_bmp_saved_as_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            for extension in ('PNG', 'bmp'):
                with self.subTest(extension=extension):
                    source = Path(tmp) / ('original.' + extension)
                    opaque = QImage(QSize(60, 40), QImage.Format.Format_RGB32)
                    opaque.fill(WHITE)
                    self.assertTrue(opaque.save(str(source)))
                    self.assertFalse(QImageReader(str(source)).read().hasAlphaChannel())
                    self.assertTrue(self.window.open_path(source))
                    if extension == 'bmp':
                        self.doc.select(QRegion(QRect(40, 20, 5, 5)), WHITE)
                        self.assertTrue(self.window.save_to(source.with_suffix('.png')))
                        self.window.commands['delete'].trigger()
                    self.window.tool_actions['eraser'].trigger()
                    self.drag(self.pixels(12, 14), self.pixels(24, 14))
                    self.assertTrue(self.window.save())
                    saved = QImageReader(str(self.window.path)).read()
                    self.assertEqual(saved.pixelColor(18, 14).alpha(), 0)
                    self.assertEqual(saved.pixelColor(0, 0), WHITE)
                    if extension == 'bmp':
                        self.assertEqual(saved.pixelColor(42, 22).alpha(), 0)


if __name__ == '__main__':
    unittest.main()
