"""Render every calendar theme and check readable, unclipped button labels."""
from contextlib import contextmanager
from datetime import date
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import app
import model
from PyQt6.QtCore import QEvent, QPoint, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QStyle, QStyleOptionButton


class ClockPopupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = app.QApplication.instance() or app.QApplication([])
        if not hasattr(cls.qt, 'hypr_theme'):
            app.runtime.install(cls.qt)
        cls.records = []
        cls.report = Path(os.environ['HYPERFUSION_CLOCK_REPORT']) if os.environ.get('HYPERFUSION_CLOCK_REPORT') else None
        if cls.report:
            cls.report.mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        if cls.report:
            (cls.report/'measurements.json').write_text(json.dumps(cls.records, indent=2)+'\n')

    @contextmanager
    def popup(self, design='modern', mode='dark', height=None):
        palette, stylesheet = self.qt.palette(), self.qt.styleSheet()
        with patch.object(app.runtime, 'state', return_value={'design': design}), \
             patch.object(app.runtime, 'mode', return_value=mode):
            self.qt.setPalette(app.runtime.palette())
            self.qt.setStyleSheet(app.runtime.stylesheet(''))
            window = app.Popup('clock', preview=True)
            width, preferred_height = model.PANEL_SIZES['clock']
            window.present(dict(kind='clock', width=width, height=height or preferred_height))
            self.qt.processEvents()
            try:
                yield window
            finally:
                window.hide(); window.deleteLater()
                self.qt.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                self.qt.setPalette(palette); self.qt.setStyleSheet(stylesheet)

    def assert_readable(self, control, viewport, minimum_font):
        option = QStyleOptionButton(); control.initStyleOption(option)
        contents = control.style().subElementRect(QStyle.SubElement.SE_PushButtonContents, option, control)
        metrics = control.fontMetrics()
        self.assertGreaterEqual(control.font().pixelSize(), minimum_font, control.text())
        self.assertGreaterEqual(contents.height(), metrics.height(), control.text())
        self.assertGreaterEqual(contents.width(), metrics.horizontalAdvance(control.text()), control.text())
        bounds = control.rect().translated(control.mapTo(viewport, QPoint()))
        self.assertTrue(viewport.rect().contains(bounds), (control.text(), bounds, viewport.rect()))

    def test_every_theme_and_mode_has_readable_calendar_buttons(self):
        for design in app.runtime.DESIGNS:
            for mode in app.runtime.MODES:
                with self.subTest(design=design, mode=mode), self.popup(design, mode) as window:
                    page = window.pages['clock']; viewport = window.scroll.viewport()
                    buttons = page.findChildren(app.QPushButton)
                    footer = page.findChildren(app.QPushButton, 'calendarAction')
                    self.assertEqual(len(footer), 2)
                    for day in page.findChildren(app.QLabel, 'weekday'):
                        self.assertGreaterEqual(day.contentsRect().width(), day.fontMetrics().horizontalAdvance(day.text()), day.text())
                    if self.report:
                        self.assertTrue(window.grab().save(str(self.report/f'{design}-{mode}.png')))
                    record = {'design': design, 'mode': mode, 'scale': window.devicePixelRatioF(),
                              'width': window.width(), 'height': window.height(),
                              'buttons': [{'text': b.text(), 'font_px': b.font().pixelSize(),
                                           'width': b.width(), 'height': b.height()} for b in buttons]}
                    self.records.append(record)
                    self.assertEqual(window.scroll.verticalScrollBar().maximum(), 0)
                    for control in buttons:
                        self.assert_readable(control, viewport, 14 if control in footer else 12)
                    for control in footer:
                        # Focus/hover rules from the application theme must not
                        # add enough padding to clip these compact controls.
                        control.setFocus(Qt.FocusReason.TabFocusReason)
                        QTest.mouseMove(control, control.rect().center()); self.qt.processEvents()
                        self.assert_readable(control, viewport, 14)

    def test_small_monitor_scrolls_instead_of_squeezing_the_actions(self):
        with self.popup(height=350) as window:
            bar = window.scroll.verticalScrollBar()
            self.assertGreater(bar.maximum(), 0)
            bar.setValue(bar.maximum()); self.qt.processEvents()
            for control in window.pages['clock'].findChildren(app.QPushButton):
                if control.objectName() == 'calendarAction':
                    self.assert_readable(control, window.scroll.viewport(), 14)

    def test_today_and_full_calendar_keep_their_actions(self):
        with self.popup() as window:
            page = window.pages['clock']; page.selected = date(2020, 1, 1); page.shift(-12)
            buttons = {b.text(): b for b in page.findChildren(app.QPushButton)}
            buttons[app.tr_ui('Today')].click()
            self.assertEqual(page.selected, date.today())
            selected = date(2027, 2, 15); page.selected = selected; page.refresh_month()
            with patch.object(app.subprocess, 'Popen') as launch:
                buttons[app.tr_ui('Full calendar ↗')].click()
            self.assertEqual(launch.call_args.args[0][-2:], ['--calendar-date', selected.isoformat()])


if __name__ == '__main__':
    unittest.main()
