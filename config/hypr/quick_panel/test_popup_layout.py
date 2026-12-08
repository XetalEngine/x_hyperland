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
                    'de_DE': ('ORTSZEIT', 'NETZWERK UND VERBINDUNGEN', 'IHRE SITZUNG', 'Audiomixer'),
                    'zh_CN': ('本地时间', '网络与连接', '当前会话', '音量混合器'),
                    'zh_TW': ('當地時間', '網路與連線', '目前的工作階段', '音量混音器'),
                    'yue_HK': ('本地時間', '網絡連線', '你嘅工作階段', '混音器'),
                    'hi_IN': ('स्थानीय समय', 'नेटवर्क और कनेक्शन', 'आपका सत्र', 'ऑडियो मिक्सर'),
                    'fr_FR': ('HEURE LOCALE', 'RÉSEAU ET CONNEXIONS', 'VOTRE SESSION', 'Mélangeur audio'),
                    'ar_SA': ('التوقيت المحلي', 'الشبكة والاتصالات', 'جلستك', 'مازج الصوت'),
                    'bn_BD': ('স্থানীয় সময়', 'নেটওয়ার্ক ও সংযোগ', 'আপনার সেশন', 'অডিও মিক্সার'),
                    'id_ID': ('WAKTU SETEMPAT', 'JARINGAN & KONEKSI', 'SESI ANDA', 'Mixer audio'),
                    'ur_PK': ('مقامی وقت', 'نیٹ ورک اور کنکشنز', 'آپ کا سیشن', 'آڈیو مکسر'),
                    'th_TH': ('เวลาท้องถิ่น', 'เครือข่ายและการเชื่อมต่อ', 'เซสชันของคุณ', 'มิกเซอร์เสียง'),
                    'ja_JP': ('現地時刻', 'ネットワークと接続', '現在のセッション', 'オーディオミキサー'),
                    'ru_RU': ('МЕСТНОЕ ВРЕМЯ', 'СЕТЬ И ПОДКЛЮЧЕНИЯ', 'ВАШ СЕАНС', 'Аудиомикшер'),
                    'ko_KR': ('현지 시간', '네트워크 및 연결', '내 세션', '오디오 믹서'),
                    'it_IT': ('ORA LOCALE', 'RETE E CONNESSIONI', 'LA TUA SESSIONE', 'Mixer audio')}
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
                                    'de_DE': 'Montag Dienstag Mittwoch Donnerstag Freitag Samstag Sonntag',
                                    'zh_CN': '星期一 星期二 星期三 星期四 星期五 星期六 星期日',
                                    'zh_TW': '星期一 星期二 星期三 星期四 星期五 星期六 星期日',
                                    'yue_HK': '星期一 星期二 星期三 星期四 星期五 星期六 星期日',
                                    'hi_IN': 'सोम मंगल बुध गुरु शुक्र शनि रवि',
                                    'fr_FR': 'Lun. Mar. Mer. Jeu. Ven. Sam. Dim.',
                                    'ar_SA': 'الاثنين الثلاثاء الأربعاء الخميس الجمعة السبت الأحد',
                                    'bn_BD': 'সোম মঙ্গল বুধ বৃহঃ শুক্র শনি রবি',
                                    'id_ID': 'Sen Sel Rab Kam Jum Sab Min',
                                    'ur_PK': 'پیر منگل بدھ جمعرات جمعہ ہفتہ اتوار',
                                    'th_TH': 'จ. อ. พ. พฤ. ศ. ส. อา.',
                                    'ja_JP': '月 火 水 木 金 土 日',
                                    'ru_RU': 'Пн Вт Ср Чт Пт Сб Вс',
                                    'ko_KR': '월 화 수 목 금 토 일',
                                    'it_IT': 'Lun Mar Mer Gio Ven Sab Dom'}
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
