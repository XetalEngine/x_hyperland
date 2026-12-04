import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from PyQt6.QtCore import QDate, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication
from .store import Store
from .widget import NoteCalendar

APP=QApplication.instance() or QApplication([])


class WidgetTests(unittest.TestCase):
    def setUp(self):
        folder=self.enterContext(tempfile.TemporaryDirectory())
        self.store=Store(Path(folder)/'notes.sqlite3')
        self.enterContext(patch('calendar_notes.store.wake'))
        self.calendar=NoteCalendar(self.store); self.calendar.resize(1100,650)
        self.calendar.setSelectedDate(QDate(2026,12,3)); self.calendar.show(); APP.processEvents()
        self.addCleanup(self.calendar.close)

    def editor(self):
        table=self.calendar.table
        table.edit(table.currentIndex()); APP.processEvents()
        self.assertIsNotNone(self.calendar.delegate.editor)
        return self.calendar.delegate.editor

    def test_headers_stay_thin_while_the_days_grow(self):
        for width,height in [(1100,650),(1500,900),(600,440)]:
            self.calendar.resize(width,height); APP.processEvents()
            self.assertEqual(self.calendar.table.horizontalHeader().height(),28)
            self.assertEqual(self.calendar.table.verticalHeader().width(),36)
            self.assertGreater(self.calendar.table.visualRect(self.calendar.model.index(0,0)).height(),45)

    def test_multiline_notes_are_typed_in_a_day_saved_and_reopened(self):
        editor=self.editor(); QTest.keyClicks(editor,'Call Alex'); QTest.keyClick(editor,Qt.Key.Key_Return)
        QTest.keyClicks(editor,'Bring cake'); QTest.keyClick(editor,Qt.Key.Key_Return,Qt.KeyboardModifier.ControlModifier)
        APP.processEvents()
        self.assertIsNone(self.calendar.delegate.editor)
        self.assertEqual(Store(self.store.path).all()['2026-12-03'].text,'Call Alex\nBring cake')
        editor=self.editor(); self.assertEqual(editor.toPlainText(),'Call Alex\nBring cake')
        QTest.keyClick(editor,Qt.Key.Key_Escape)

    def test_typing_starts_inline_edit_and_clicking_another_day_saves(self):
        self.calendar.table.setFocus(); QTest.keyClicks(self.calendar.table,'A')
        APP.processEvents(); editor=self.calendar.delegate.editor; self.assertIsNotNone(editor)
        QTest.keyClicks(editor,' note')
        target=self.calendar.table.visualRect(self.calendar.model.index(0,4)).center()
        QTest.mouseClick(self.calendar.table.viewport(),Qt.MouseButton.LeftButton,pos=target); APP.processEvents()
        self.assertEqual(self.store.all()['2026-12-03'].text,'A note')

    def test_escape_cancels_and_month_navigation_commits(self):
        editor=self.editor(); QTest.keyClicks(editor,'discard'); QTest.keyClick(editor,Qt.Key.Key_Escape)
        self.assertFalse(self.store.all())
        editor=self.editor(); QTest.keyClicks(editor,'keep'); self.calendar.shift(1)
        self.assertEqual(self.store.all()['2026-12-03'].text,'keep')
        self.assertEqual((self.calendar.model.year,self.calendar.model.month),(2027,1))

    def test_save_failure_keeps_draft_and_blocks_navigation(self):
        editor=self.editor(); QTest.keyClicks(editor,'unsaved'); errors=[]; self.calendar.failed.connect(errors.append)
        with patch.object(self.store,'save',side_effect=OSError('disk full')):
            self.assertFalse(self.calendar.finish()); self.calendar.shift(1)
            target=self.calendar.table.visualRect(self.calendar.model.index(0,4)).center()
            QTest.mouseClick(self.calendar.table.viewport(),Qt.MouseButton.LeftButton,pos=target); APP.processEvents()
            self.assertIs(self.calendar.delegate.editor,editor); self.assertEqual(editor.toPlainText(),'unsaved')
            self.assertEqual(self.calendar.model.month,12); self.assertIn('disk full',errors[-1])
            self.assertEqual(self.calendar.selectedDate(),QDate(2026,12,3))
        self.assertTrue(self.calendar.finish())

    def test_external_edits_refresh_without_replacing_current_draft(self):
        self.store.save('2026-12-03','Original'); self.calendar.refresh()
        editor=self.editor(); editor.setPlainText('My draft')
        self.store.save('2026-12-03','Other window'); self.calendar.refresh()
        self.assertEqual(editor.toPlainText(),'My draft'); self.assertFalse(self.calendar.finish())
        self.calendar.delegate.finish(cancel=True); self.calendar.refresh()
        self.assertEqual(self.calendar.table.currentIndex().data(Qt.ItemDataRole.EditRole),'Other window')

    def test_cross_year_and_leap_day_navigation(self):
        self.calendar.setSelectedDate(QDate(2028,2,29))
        self.assertEqual(self.calendar.selectedDate(),QDate(2028,2,29))
        self.calendar.setSelectedDate(QDate(2027,1,1))
        self.assertEqual(self.calendar.model.headerData(0,Qt.Orientation.Vertical),'53')
        self.calendar.setSelectedDate(QDate(9999,12,31)); self.calendar.shift(1)
        self.assertEqual((self.calendar.model.year,self.calendar.model.month),(9999,12))


if __name__=='__main__': unittest.main()
