"""Exercise translated dashboards with the same widgets and placements as Waybar."""
import os
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PyQt6.QtCore import QPoint
from PyQt6.QtTest import QTest

import app
import model
from language import fusion_language
from test_network import fixture


class PopupLayoutTests(unittest.TestCase):
    def setUp(self):
        self.qt = app.QApplication.instance() or app.QApplication([])
        if not hasattr(self.qt, 'hypr_theme'):
            app.runtime.install(self.qt)
        self.enterContext(patch.object(app, 'async_run'))
        self.enterContext(patch.object(app.runtime, 'state', return_value={'design': 'midnighttransit', 'layout': 'sidebar'}))
        self.addCleanup(fusion_language.install_qt, self.qt, fusion_language.current_language())
        self.monitor = dict(id=1, x=-1920, y=-100, width=1920, height=1080, reserved=[0, 38, 0, 0])

    def open(self, kind, language='pt_BR', edge='top'):
        fusion_language.install_qt(self.qt, language)
        window = app.Popup(kind, preview=True)
        self.addCleanup(window.deleteLater)
        self.addCleanup(window.hide)
        request = dict(kind=kind, **model.placement(self.monitor, kind, edge))
        window.present(request)
        self.qt.processEvents()
        return window

    def test_localized_headings_leave_compositor_identity_and_calendar_labels_intact(self):
        headings = {'en_US': ('LOCAL TIME', 'NETWORK & CONNECTIONS', 'YOUR SESSION', 'Audio mixer'),
                    'pt_BR': ('HORA LOCAL', 'REDE E CONEXÕES', 'SUA SESSÃO', 'Mixer de áudio'),
                    'es_ES': ('HORA LOCAL', 'RED Y CONEXIONES', 'SU SESIÓN', 'Mezclador de audio'),
                    'de_DE': ('ORTSZEIT', 'NETZWERK UND VERBINDUNGEN', 'IHRE SITZUNG', 'Audiomixer')}
        for language, titles in headings.items():
            for kind, title in zip(('clock', 'network', 'power', 'audio'), titles):
                with self.subTest(language=language, kind=kind):
                    window = self.open(kind, language)
                    self.assertEqual(window.windowTitle(), 'Hyper Fusion quick panel')
                    self.assertEqual(window.caption.text(), title)
                    self.assertEqual(window.scroll.verticalScrollBar().maximum(), 0)
                    if kind == 'clock' and language != 'en_US':
                        days = window.pages[kind].findChildren(app.QLabel, 'weekday')
                        weekdays = {'pt_BR': 'Segunda Terça Quarta Quinta Sexta Sábado Domingo',
                                    'es_ES': 'Lunes Martes Miércoles Jueves Viernes Sábado Domingo',
                                    'de_DE': 'Montag Dienstag Mittwoch Donnerstag Freitag Samstag Sonntag'}
                        self.assertEqual([w.text() for w in days], weekdays[language].split())
                        for day in days:
                            self.assertGreaterEqual(day.contentsRect().width(), day.fontMetrics().horizontalAdvance(day.text()))
                    window.hide()

    def test_bottom_network_grows_and_shrinks_after_async_status_changes(self):
        window = self.open('network', edge='bottom')
        page = window.pages['network']
        data = fixture()
        page.updated(data)
        QTest.qWait(180)
        height = window.height()
        anchor = window.placement_request['y'] + height
        self.assertIn('Cafe: Wi-Fi · Conectado', page.details['wifi'].text())
        self.assertEqual(page.internet.text(), 'Conectado à internet')
        self.assertLess(height, 550)
        page.updated(dict(data, vpn=[f'VPN {i}' for i in range(20)]))
        QTest.qWait(220)
        self.assertGreater(window.height(), height + 150)
        self.assertEqual(window.placement_request['y'] + window.height(), anchor)
        self.assertEqual(window.scroll.verticalScrollBar().maximum(), 0)
        page.updated(data)
        QTest.qWait(220)
        self.assertEqual(window.height(), height)
        self.assertEqual(window.placement_request['y'] + window.height(), anchor)

    def test_session_media_controls_fit_or_scroll_on_a_short_output(self):
        for scale in (1, 1.75):
            with self.subTest(scale=scale):
                self.monitor['scale'] = scale
                window = self.open('power')
                bar = window.scroll.verticalScrollBar()
                if scale == 1:
                    self.assertEqual(bar.maximum(), 0)
                else:
                    self.assertEqual(window.height(), window.placement_request['height_limit'])
                    self.assertGreater(bar.maximum(), 0)
                    bar.setValue(bar.maximum())
                    self.qt.processEvents()
                viewport = window.scroll.viewport()
                for button in window.pages['power'].media_buttons:
                    self.assertTrue(viewport.rect().contains(button.rect().translated(button.mapTo(viewport, QPoint()))))
                window.hide()
