"""Offline checks for the desktop language choice and its shipped UI strings."""
import ast
from collections import Counter
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

PROFILE = Path(__file__).resolve().parents[1] / 'config/hypr'
sys.path.insert(0, str(PROFILE))
from language import fusion_language as lang


class DisplayLanguageTests(unittest.TestCase):
    def test_preference_survives_a_session_and_can_return_to_english(self):
        with tempfile.TemporaryDirectory() as config, patch.dict(os.environ, {
                'XDG_CONFIG_HOME': config, 'LANG': 'en_US.UTF-8', 'LANGUAGE': '', 'LC_ALL': '', 'LC_MESSAGES': ''}):
            self.assertEqual(lang.current_language(), 'en_US')
            lang.save_language('pt_BR')
            self.assertEqual(lang.current_language(), 'pt_BR')
            with self.assertRaises(ValueError): lang.save_language('../de')
            self.assertEqual(lang.saved_language(), 'pt_BR')
            lang.save_language('en_US')
            self.assertEqual(lang.current_language(), 'en_US')
            lang.preference_path().write_bytes(b'\xff')
            self.assertEqual(lang.current_language(), 'en_US')

    def test_flags_and_system_fallback(self):
        self.assertEqual(lang.system_language({'LANG': 'pt_BR.UTF-8'}), 'pt_BR')
        self.assertEqual(lang.system_language({'LANG': 'C.UTF-8'}), 'en_US')
        self.assertEqual(lang.system_language({'LANGUAGE':'pt-BR:en','LANG':'en_US.UTF-8'}), 'pt_BR')
        self.assertEqual(lang.system_language({'LANG': 'es_MX.UTF-8'}), 'es_ES')
        self.assertEqual(lang.system_language({'LANGUAGE': 'nl:de-AT:en'}), 'de_DE')
        self.assertEqual(lang.system_language({'LANGUAGE': 'fr-CA:de-AT:en'}), 'fr_FR')
        self.assertEqual(lang.system_language({'LANG': 'hi_IN.UTF-8'}), 'hi_IN')
        self.assertEqual(lang.system_language({'LANGUAGE': 'arb:en'}), 'ar_SA')
        self.assertEqual(lang.system_language({'LANG': 'ar_EG.UTF-8'}), 'ar_SA')
        self.assertEqual(lang.system_language({'LANGUAGE': 'es'}), 'es_ES')
        for code in ('zh', 'cmn', 'zh_CN.UTF-8', 'zh-Hans-CN', 'cmn-Hans-CN'):
            self.assertEqual(lang.system_language({'LANG': code}), 'zh_CN')
        for code in ('zh_TW.UTF-8', 'zh-Hant', 'zh-Hant-TW', 'cmn-TW', 'cmn-Hant-TW'):
            self.assertEqual(lang.system_language({'LANG': code}), 'zh_TW')
        for code in ('yue_HK.UTF-8', 'yue-Hant-HK', 'zh-HK', 'zh-Hant-HK', 'zh_MO', 'zh-Hant-MO'):
            self.assertEqual(lang.system_language({'LANGUAGE': code + ':en'}), 'yue_HK')
        for tag, code in [('bn-IN', 'bn_BD'), ('in_ID', 'id_ID'), ('id', 'id_ID'),
                          ('ur_IN.UTF-8', 'ur_PK'), ('th-TH', 'th_TH'), ('ja-JP', 'ja_JP'),
                          ('ru_KZ.UTF-8', 'ru_RU'), ('ko', 'ko_KR'), ('it_CH', 'it_IT')]:
            self.assertEqual(lang.system_language({'LANGUAGE': tag + ':en'}), code)
        flags = {'en_US': 'us.png', 'pt_BR': 'br.png', 'es_ES': 'es.png', 'de_DE': 'de.png',
                 'zh_CN': 'cn.png', 'zh_TW': 'tw.png', 'yue_HK': 'hk.png', 'hi_IN': 'in.png', 'fr_FR': 'fr.png', 'ar_SA': 'sa.png',
                 'bn_BD': 'bd.png', 'id_ID': 'id.png', 'ur_PK': 'pk.png', 'th_TH': 'th.png',
                 'ja_JP': 'jp.png', 'ru_RU': 'ru.png', 'ko_KR': 'kr.png', 'it_IT': 'it.png'}
        self.assertEqual(list(lang.LANGUAGES), list(flags))
        for code, flag in flags.items():
            self.assertEqual(lang.LANGUAGES[code]['flag'], flag)
            self.assertEqual((lang.DIRECTORY/'flags'/flag).read_bytes()[:8], b'\x89PNG\r\n\x1a\n')
        self.assertEqual(lang.tr('Home',code='pt_BR'), 'Início')
        self.assertEqual(lang.tr('Home',code='en_US'), 'Home')

    def test_first_account_uses_localized_xdg_defaults_and_preserves_custom_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            system = root/'etc/xdg'
            system.mkdir(parents=True)
            (root/'tmp').mkdir()
            defaults = system/'user-dirs.defaults'
            defaults.write_text('DESKTOP=Desktop\nDOCUMENTS=Archive/Papers\n#DOWNLOAD=Downloads\n')
            for code, desktop in [('bn_BD', 'ডেস্কটপ'), ('ur_PK', 'ڈیسک ٹاپ')]:
                with lang.user_directory_config(code, '/etc/xdg', root) as directories:
                    overlay, original = directories.split(':')
                    self.assertEqual(original, '/etc/xdg')
                    config = root/overlay.lstrip('/')/'user-dirs.defaults'
                    self.assertEqual(config.read_text(),
                                     f'DESKTOP={desktop}\nDOCUMENTS=Archive/Papers\n#DOWNLOAD=Downloads\n')
                self.assertFalse(config.exists())
                upstream = root/'usr/share/locale'/code/'LC_MESSAGES/xdg-user-dirs.mo'
                upstream.parent.mkdir(parents=True)
                upstream.touch()
                with lang.user_directory_config(code, '/etc/xdg', root) as directories:
                    self.assertEqual(directories, '/etc/xdg')

    def test_sign_in_uses_the_installed_locale_before_authentication(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {}, clear=True):
            locale = Path(temp) / 'locale.conf'
            self.assertEqual(lang.sign_in_language([locale]), 'en_US')
            locale.write_text('# installed system\nLANG="pt_BR.UTF-8" # Portuguese\n')
            self.assertEqual(lang.sign_in_language([locale]), 'pt_BR')
            locale.write_text('export LANG=pt_BR.UTF-8\nLC_MESSAGES=en_US.UTF-8\n')
            self.assertEqual(lang.sign_in_language([locale]), 'en_US')

    def test_session_locales_support_fresh_and_existing_installations(self):
        with patch.object(lang, 'installed_locale', return_value='pt_BR.UTF-8'):
            environment = {}
            lang.apply_session_language(environment, 'pt_BR')
            self.assertEqual(environment, {'LANGUAGE':'pt_BR','LANG':'pt_BR.UTF-8','LC_MESSAGES':'pt_BR.UTF-8'})
            environment['LANG'] = 'de_DE.UTF-8'
            lang.apply_session_language(environment, 'pt_BR')
            self.assertEqual(environment['LANG'], 'de_DE.UTF-8')
        with patch.object(lang, 'installed_locale', return_value=None):
            environment = {'LANG':'C.UTF-8'}
            lang.apply_session_language(environment, 'pt_BR')
            self.assertEqual(environment, {'LANG':'C.UTF-8','LANGUAGE':'pt_BR'})
            lang.apply_session_language(environment, 'yue_HK')
            self.assertEqual(environment['LANGUAGE'], 'yue_HK:yue:zh_HK:zh_TW')
            self.assertEqual(lang.system_language(environment), 'yue_HK')

    def test_brazilian_portuguese_save_apply_and_record(self):
        messages = lang.catalog('pt_BR')
        for source, expected in {
            'Save': 'Salvar', 'Save settings': 'Salvar configurações', 'Save connection': 'Salvar conexão',
            'Saving sharing settings…': 'Salvando configurações de compartilhamento…',
            'Apply': 'Aplicar', 'Apply theme': 'Aplicar tema', 'Review && apply…': 'Revisar e aplicar…',
            'Burn ISO…': 'Gravar ISO…', 'Start recording': 'Iniciar gravação',
        }.items():
            with self.subTest(action=source):
                self.assertEqual(messages[source], expected)

    def test_catalog_fields_and_marked_python_text(self):
        table = lang.catalog('pt_BR')
        field = re.compile(r'\{(?:[\w]+)(?:[:!][^{}\n]*)?\}|%L?\d+|%n\b')
        for code in lang.LANGUAGES.keys() - {lang.DEFAULT}:
            messages = lang.catalog(code)
            self.assertEqual(set(messages), set(table), code)
            for source, translation in messages.items():
                self.assertTrue(translation.strip(), (code, source))
                self.assertNotRegex(translation, '[⁇�]', (code, source))
                self.assertEqual(Counter(field.findall(source)), Counter(field.findall(translation)), (code, source))
                if code != 'pt_BR' and re.search(r'\(\*\.[\w.* ]+\)', source):
                    self.assertEqual(re.findall(r'\(\*[^)]*\)', source), re.findall(r'\(\*[^)]*\)', translation), (code, source))
        missing = set()
        for folder, directories, files in os.walk(PROFILE):
            directories[:] = [d for d in directories if not d.startswith('.') and d not in
                              ('__pycache__','vendor','third_party','backend','tests','state','cache')]
            for name in files:
                if not name.endswith('.py') or name.startswith('test'): continue
                text = (Path(folder)/name).read_text()
                if 'tr_ui(' not in text: continue
                for call in ast.walk(ast.parse(text)):
                    if (isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
                            and call.func.id == 'tr_ui' and call.args and isinstance(call.args[0], ast.Constant)
                            and isinstance(call.args[0].value, str) and call.args[0].value not in table):
                        missing.add(call.args[0].value)
        self.assertEqual(missing, set())

    def test_rtl_offline_guides_keep_command_examples_left_to_right(self):
        from html.parser import HTMLParser

        class CommandExamples(HTMLParser):
            def __init__(self):
                super().__init__()
                self.commands = []
                self.in_code = False
                self.directions = []

            def handle_starttag(self, tag, attrs):
                if tag in ('html', 'pre', 'code'):
                    self.directions.append((tag, dict(attrs).get('dir', '')))
                if tag == 'code':
                    self.in_code = True
                    self.commands.append('')

            def handle_endtag(self, tag):
                if tag == 'code':
                    self.in_code = False

            def handle_data(self, data):
                if self.in_code:
                    self.commands[-1] += data

        for code in ('ar_SA', 'ur_PK'):
            for folder in ('tour', 'network_help'):
                localized, english = CommandExamples(), CommandExamples()
                localized.feed((PROFILE/folder/f'index.{code}.html').read_text())
                english.feed((PROFILE/folder/'index.html').read_text())
                self.assertIn(('html', 'rtl'), localized.directions)
                self.assertTrue(all(value == 'ltr' for tag, value in localized.directions if tag != 'html'))
                self.assertEqual(localized.commands, english.commands)

    def test_chinese_disk_sizes_keep_the_units_and_the_available_capacity(self):
        units = re.compile(r'(?<![A-Za-z])(?:KiB|MiB|GiB|TiB|PiB)(?![A-Za-z])')
        for code in ('zh_CN', 'zh_TW', 'yue_HK'):
            for source, translation in lang.catalog(code).items():
                self.assertEqual(Counter(units.findall(source)), Counter(units.findall(translation)), (code, source))
            free = lang.tr('{free:.0f} GiB free of {total:.0f} GiB', code=code).format(free=8, total=64)
            self.assertEqual(free, '共 64 GiB，可用 8 GiB')

    def test_factory_hotkeys_translate_without_renaming_personal_bindings(self):
        entries = [json.loads(line.removeprefix('# @hotkey ')) for line in
                   (PROFILE/'control_center/keybindings-defaults.conf').read_text().splitlines()
                   if line.startswith('# @hotkey ')]
        for entry in entries:
            context = 'hotkey/' + entry['id']
            self.assertIn(context + '\x04' + entry['label'], lang.catalog('pt_BR'))
            self.assertEqual(lang.pgettext(context, entry['label'], code='en_US'), entry['label'])
            self.assertEqual(lang.pgettext(context, 'My customized label', code='pt_BR'), 'My customized label')
        self.assertEqual(lang.pgettext('hotkey/personal', 'Open terminal', code='pt_BR'), 'Open terminal')

    def test_waybar_translates_stock_labels_without_editing_the_profile(self):
        from language.waybar import session_config
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            source = directory / 'config.json'
            stock = json.loads((PROFILE/'waybar/config.json').read_text())
            stock['custom/launcher']['on-click'] = 'example-user-command'
            stock['custom/keys']['tooltip-format'] = 'My own shortcut'
            stock['hyprland/workspaces']['format-icons']['magic'] = 'My workspace'
            original = json.dumps(stock)
            source.write_text(original)
            with patch('language.waybar.installed_locale', return_value='pt_BR.UTF-8'):
                path = session_config(source, directory, 'pt_BR')
            localized = json.loads(path.read_text())
            self.assertEqual(localized['clock']['locale'], 'pt_BR.UTF-8')
            self.assertIn('%H:%M', localized['clock']['format'])
            self.assertNotIn('xetal-startup', localized['hyprland/workspaces']['format-icons'])
            self.assertEqual(localized['hyprland/workspaces']['format-icons']['magic'], 'My workspace')
            with patch('language.waybar.installed_locale', return_value=None):
                fallback = json.loads(session_config(source, directory, 'pt_BR').read_text())
                self.assertNotIn('locale', fallback['clock'])
                self.assertEqual(fallback['clock']['format'], '{:%d/%m  %H:%M}')
            self.assertIn('Menu Iniciar', localized['custom/launcher']['tooltip-format'])
            self.assertEqual(localized['custom/launcher']['on-click'], 'example-user-command')
            self.assertEqual(localized['custom/keys']['tooltip-format'], 'My own shortcut')
            self.assertEqual(session_config(source, directory, 'en_US'), source)
            self.assertEqual(source.read_text(), original)

    def test_offline_tour_preserves_routes_and_captions(self):
        def data(filename):
            line = (PROFILE/'tour'/filename).read_text().splitlines()[0]
            return json.loads(line.removeprefix('window.FUSION_TOUR = ').removesuffix(';'))
        english = data('data.js')
        media = PROFILE / 'tour/media'
        for code in lang.LANGUAGES.keys() - {lang.DEFAULT}:
            localized = data(f'data.{code}.js')
            self.assertEqual(english['route'], localized['route'])
            self.assertIn('lang="'+code.replace('_','-')+'"', (PROFILE/'tour'/f'index.{code}.html').read_text())
            for source, lesson in zip(english['lessons'], localized['lessons'], strict=True):
                self.assertEqual(source['id'], lesson['id'])
                self.assertEqual(source['keys'], lesson['keys'])
                self.assertNotEqual(source['summary'], lesson['summary'])
                if source['clip']:
                    clip = source['clip']
                    cues = lambda path: [line for line in path.read_text().splitlines() if '-->' in line]
                    self.assertEqual(cues(media/f'{clip}.{code}.vtt'), cues(media/f'{clip}.vtt'))



if __name__ == '__main__':
    unittest.main()
