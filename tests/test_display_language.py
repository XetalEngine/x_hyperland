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
        for code, flag in [('en_US', 'us.png'), ('pt_BR', 'br.png')]:
            self.assertEqual(lang.LANGUAGES[code]['flag'], flag)
            self.assertEqual((lang.DIRECTORY/'flags'/flag).read_bytes()[:8], b'\x89PNG\r\n\x1a\n')
        self.assertEqual(lang.tr('Home',code='pt_BR'), 'Início')
        self.assertEqual(lang.tr('Home',code='en_US'), 'Home')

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

    def test_portuguese_fields_and_marked_python_text(self):
        table = lang.catalog('pt_BR')
        field = re.compile(r'\{(?:[\w]+)(?:[:!][^{}\n]*)?\}|%L?\d+|%n\b')
        for source, translation in table.items():
            self.assertTrue(translation.strip(), source)
            self.assertNotRegex(translation, '[⁇�]', source)
            self.assertEqual(Counter(field.findall(source)), Counter(field.findall(translation)), source)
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
            self.assertEqual(localized['hyprland/workspaces']['format-icons']['xetal-startup'], 'Boas-vindas')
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
        english, portuguese = data('data.js'), data('data.pt_BR.js')
        self.assertEqual(english['route'], portuguese['route'])
        for source, localized in zip(english['lessons'], portuguese['lessons'], strict=True):
            self.assertEqual(source['id'], localized['id'])
            self.assertEqual(source['keys'], localized['keys'])
            self.assertNotEqual(source['summary'], localized['summary'])
            if source['clip']:
                self.assertTrue((PROFILE/'tour/media'/(source['clip']+'.pt_BR.vtt')).is_file())


if __name__ == '__main__':
    unittest.main()
