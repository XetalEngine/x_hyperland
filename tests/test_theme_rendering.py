"""Exercise the real headless renderer used by ISO installs and updates."""
import ast
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO/'installer'))
import install


class ThemeRenderingTests(unittest.TestCase):
    @staticmethod
    def render(stage, home, **kwargs):
        # Theme rendering needs no compositor. The live ISO and CI do not
        # install Hyprland until later; runtime detection has separate tests.
        # Select the entry used by this release without mocking any renderer.
        with patch.object(install.hypr_compat, 'uses_lua', return_value=True):
            return install.render(stage, home, [], **kwargs)

    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory(prefix='hyperfusion-theme-render-')
        cls.addClassCleanup(temporary.cleanup)
        cls.root = Path(temporary.name)
        cls.home = cls.root/'recipient'
        cls.home.mkdir()
        cls.stage = cls.root/'prepared'
        cls.render(cls.stage, cls.home)
        cls.state = json.loads((cls.stage/'theme/state.json').read_text())
        cls.bar = (cls.stage/'waybar/config.json').read_bytes()
        catalog = ast.parse((cls.stage/'theme/designs.py').read_text())
        cls.designs = next(ast.literal_eval(node.value) for node in catalog.body
                           if isinstance(node, ast.Assign) and
                           any(isinstance(target, ast.Name) and target.id == 'DESIGNS' for target in node.targets))
        cls.environment = {key: value for key, value in os.environ.items()
                           if key not in ('DISPLAY', 'WAYLAND_DISPLAY', 'HYPRLAND_INSTANCE_SIGNATURE',
                                          'DBUS_SESSION_BUS_ADDRESS', 'PYTHONPATH', 'XETAL_HYPR_ROOT',
                                          'XETAL_THEME_CONFIG')}
        cls.environment.update(HOME=str(cls.home), XDG_CONFIG_HOME=str(cls.home/'.config'),
                               XDG_DATA_HOME=str(cls.home/'.local/share'), XDG_STATE_HOME=str(cls.home/'.local/state'),
                               XDG_CACHE_HOME=str(cls.home/'.cache'), XDG_RUNTIME_DIR=str(cls.root/'run'),
                               PYTHONDONTWRITEBYTECODE='1')

    def check_catalog(self, fresh):
        theme = self.stage/'theme'
        for design in self.designs:
            for mode in ('dark', 'light', 'contrast'):
                with self.subTest(design=design, mode=mode, fresh=fresh):
                    state = json.dumps({**self.state, 'design': design, 'mode': mode})
                    (theme/'state.json').write_text(state)
                    (self.stage/'waybar/config.json').write_bytes(self.bar)
                    result = subprocess.run([sys.executable, str(theme/'render_defaults.py'),
                                             '--asset-root', str(self.home/'.config/hypr/theme'),
                                             *(['--effect-defaults'] if fresh else [])],
                                            env=self.environment, capture_output=True, text=True, timeout=20)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual((theme/'state.json').read_text(), state)
                    self.assertIn('Xetal'+design.title()+mode.title(), (theme/'current.colors').read_text())
                    config = (self.stage/'control_center/theme.conf').read_text()
                    if design == 'modern':
                        self.assertIn('decoration:rounding = 18', config)
                        self.assertIn('general:col.active_border = rgb(', config)
                    elif design == 'raw':
                        self.assertNotIn('general:col.active_border', config)
                        self.assertNotIn('decoration:rounding', config)
                        self.assertEqual((self.stage/'hyprlock.conf').read_bytes(), (theme/'hyprlock-raw.conf').read_bytes())
                        self.assertEqual((self.stage/'startup/kitty.conf').read_bytes(), (theme/'startup-raw.conf').read_bytes())
                    json.loads((self.stage/'waybar/config.json').read_text())
                    self.assertNotIn(str(self.stage), (self.stage/'waybar/style.css').read_text())
        self.assertFalse((self.home/'.config/hypr').exists(), 'Rendering changed the installed profile')

    def test_every_theme_and_mode_in_fresh_iso_rendering(self):
        self.check_catalog(fresh=True)

    def test_every_theme_and_mode_in_update_rendering(self):
        self.check_catalog(fresh=False)

    def test_update_preserves_modern_and_raw_preferences_and_reports_actual_failure(self):
        live = self.home/'.config/hypr'
        theme = live/'theme/state.json'
        theme.parent.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, self.home/'.config')
        for design in ('modern', 'raw'):
            with self.subTest(design=design):
                saved = json.dumps({**self.state, 'design': design, 'mode': 'light', 'bar_variant': 'partial'})
                theme.write_text(saved)
                self.render(self.root/('update-'+design), self.home, preserve_theme=True)
                self.assertEqual(theme.read_text(), saved)
                prepared = json.loads((self.root/('update-'+design)/'theme/state.json').read_text())
                self.assertEqual(prepared, json.loads(saved))
        actual = subprocess.run
        def fail_renderer(args, **kwargs):
            if any(str(value).endswith('/theme/render_defaults.py') for value in args):
                return subprocess.CompletedProcess(args, 1, '', 'Traceback (most recent call last):\nRuntimeError: fixture theme failure\n')
            return actual(args, **kwargs)
        with patch.object(install.subprocess, 'run', side_effect=fail_renderer):
            with self.assertRaisesRegex(RuntimeError, '(?s)Theme preparation failed:\n.*fixture theme failure') as failure:
                self.render(self.root/'failed-update', self.home, preserve_theme=True)
        self.assertIn('RuntimeError: fixture theme failure', str(failure.exception))
        self.assertNotIn('returned non-zero exit status', str(failure.exception))
        self.assertEqual(theme.read_text(), saved)


if __name__ == '__main__':
    unittest.main()
