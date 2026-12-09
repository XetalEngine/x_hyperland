import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, unquote, urlsplit

ROOT = Path(__file__).resolve().parent


def module(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / file)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


content = module('tour_content', 'build_content.py')
launch = module('tour_launch', 'launch.py')


class GuideTests(unittest.TestCase):
    def test_bundle_matches_sources_and_has_no_dangling_lessons(self):
        bundled = json.loads((ROOT / 'data.js').read_text().split(' = ', 1)[1].strip().removesuffix(';'))
        self.assertEqual(bundled, content.content())
        lessons = bundled['lessons']
        ids = {lesson['id'] for lesson in lessons}
        chapters = {chapter['id'] for chapter in bundled['chapters']}
        self.assertEqual(len(ids), len(lessons))
        self.assertGreaterEqual(len(lessons), 50)
        self.assertTrue(set(bundled['route']) <= ids)
        for lesson in lessons:
            with self.subTest(lesson=lesson['id']):
                self.assertIn(lesson['chapter'], chapters)
                self.assertTrue(set(lesson['related']) <= ids)
                self.assertTrue(lesson['steps'] and lesson['sources'])
                for source in lesson['sources']:
                    self.assertTrue((ROOT.parent / source).is_file(), source)
                self.assertTrue((ROOT / 'media' / lesson['image']).is_file())
                for picture in lesson.get('gallery', []):
                    self.assertTrue((ROOT / 'media' / picture['image']).is_file(), picture['image'])
                    self.assertTrue(picture['title'] and picture['caption'])
                if lesson['clip']:
                    for suffix in ('.mp4', '.webm', '.vtt'):
                        path = ROOT / 'media' / (lesson['clip'] + suffix)
                        self.assertTrue(path.is_file(), str(path))
                        self.assertGreater(path.stat().st_size, 100)
                    self.assertTrue((ROOT / 'media' / (lesson['clip'] + '.vtt')).read_text().startswith('WEBVTT'))

    def test_defaults_and_control_panel_inventory_stay_in_sync(self):
        data = content.content()
        tools = json.loads((ROOT.parent / 'control_panel/tools.json').read_text())
        self.assertEqual(data['tools'], tools)
        recorder = next(s for s in data['shortcuts'] if s['keys'] == 'Alt + F9')
        self.assertIn('record', recorder['title'].lower())
        self.assertIn('Super + Escape', [s['keys'] for s in data['shortcuts']])
        self.assertEqual(data['feedback']['username'], 'xetal')

    def test_all_minimize_designs_have_pictures_and_waybar_instructions(self):
        lesson = next(l for l in content.content()['lessons'] if l['id']=='minimize')
        styles = [picture['style'] for picture in lesson['gallery']]
        self.assertCountEqual(styles, [*content.DOCK_STYLES, 'waybar', 'waybar-none', 'stack'])
        self.assertIn('all open apps stay visible', ' '.join(lesson['steps']))
        self.assertIn('Show window titles', ' '.join(lesson['steps']))
        self.assertIn('No effect', ' '.join(lesson['steps']))

    def test_local_url_encodes_paths_without_inheriting_desktop_palette(self):
        with tempfile.TemporaryDirectory(prefix='guide space ') as directory:
            root = Path(directory)
            (root / 'tour').mkdir()
            (root / 'tour/index.html').write_text('<!doctype html>')
            theme = SimpleNamespace(design=lambda: 'gildedhollow', mode=lambda: 'dark')
            with patch.dict(sys.modules, runtime=theme):
                url = urlsplit(launch.guide_url('feedback', root))
            self.assertEqual(url.scheme, 'file')
            self.assertEqual(unquote(url.path), str(root / 'tour/index.html'))
            self.assertEqual(url.fragment, 'feedback')
            self.assertEqual(parse_qs(url.query), {})
            for code in ('zh_CN', 'zh_TW', 'yue_HK'):
                translated = root / f'tour/index.{code}.html'
                translated.write_text('<!doctype html>')
                with patch('language.fusion_language.current_language', return_value=code):
                    self.assertEqual(launch.guide_url('shortcuts', root), translated.as_uri()+'#shortcuts')
                    translated.unlink()
                    self.assertEqual(launch.guide_url(root=root), (root/'tour/index.html').as_uri()+'#home')
            with self.assertRaises(ValueError):
                launch.guide_url('../../private', root)
            (root / 'tour/index.html').unlink()
            with self.assertRaises(FileNotFoundError):
                launch.guide_url(root=root)

    def test_each_welcome_topic_has_an_offline_edition_in_every_desktop_language(self):
        from html.parser import HTMLParser
        from language.fusion_language import LANGUAGES
        from tour.first_steps import GUIDE_IDS
        class References(HTMLParser):
            def handle_starttag(self, tag, attrs):
                self.links.extend(v for k,v in attrs if k in ('href','src'))

        for code in LANGUAGES:
            with patch('language.fusion_language.current_language', return_value=code):
                for topic in GUIDE_IDS:
                    url = urlsplit(launch.guide_url(topic))
                    page = Path(unquote(url.path))
                    self.assertEqual(url.scheme, 'file')
                    self.assertEqual(page.name, topic+('' if code=='en_US' else '.'+code)+'.html')
                    reader=References()
                    reader.links=[]
                    source=page.read_text()
                    self.assertIn('lang="'+code.replace('_','-')+'"', source)
                    if LANGUAGES[code].get('direction')=='rtl':
                        self.assertIn('dir="rtl"', source)
                    reader.feed(source)
                    for link in reader.links:
                        target=urlsplit(link)
                        self.assertFalse(target.scheme)
                        self.assertTrue((page.parent/target.path if target.path else page).is_file(), link)
                        if not target.path and target.fragment:
                            self.assertIn('id="'+target.fragment+'"', source)
                for lesson in content.content()['lessons']:
                    if 'guide' in lesson and '#' in lesson['guide']:
                        topic, anchor = lesson['guide'].split('#')
                        guide = Path(unquote(urlsplit(launch.guide_url(topic)).path))
                        self.assertIn('id="'+anchor+'"', guide.read_text())

    def test_first_steps_cover_the_requested_workflow_and_fresh_install_palette(self):
        data = content.content()
        self.assertEqual(data['lessons'][0]['id'], 'file-browser')
        self.assertEqual(data['route'], ['file-browser','window-modes','apps','recording','cube','move-window',
            'media-download','wallpaper','switcher','minimize','file-transfers','control-panel'])
        lessons = {lesson['id']: lesson for lesson in data['lessons']}
        self.assertEqual([step.split(' — ')[0] for step in lessons['window-modes']['steps'][:4]],
                         ['KDE','Individual','Force tiling','Force floating'])
        self.assertEqual(data['readingTheme'], 'binaryknife')
        self.assertEqual(data['readingPalettes'], json.loads((ROOT.parent/'theme/palettes.json').read_text())['binaryknife'])
        for id in data['route']:
            with self.subTest(lesson=id):
                self.assertLessEqual(len(lessons[id]['steps']), 5)
                self.assertTrue(all(len(step.split()) <= 45 for step in lessons[id]['steps']))
        self.assertIn('Super + Ctrl + P', lessons['media-download']['keys'])
        self.assertIn('Super + Ctrl + P', [shortcut['keys'] for shortcut in data['shortcuts']])
        self.assertIn('Super + Z', lessons['minimize']['keys'])

    def test_open_hides_dashboard_before_opening_local_browser_page(self):
        calls = []
        env = {'HYPRLAND_INSTANCE_SIGNATURE': 'test'}
        dashboard = SimpleNamespace(hide_dashboard=lambda: calls.append('hide'))
        url = 'file:///temporary/tour/index.html#feedback'
        with patch.object(launch, 'guide_url', return_value=url), patch.dict(sys.modules, projects_model=dashboard), \
                patch.object(launch.subprocess, 'Popen', side_effect=lambda *args, **kw: calls.append((args, kw))):
            launch.open_guide('feedback', env)
        self.assertEqual(calls[0], 'hide')
        self.assertEqual(calls[1][0][0], ['xdg-open', url])
        self.assertEqual(calls[1][1]['env'], env)
        self.assertNotIn('shell', calls[1][1])


if __name__ == '__main__':
    unittest.main()
