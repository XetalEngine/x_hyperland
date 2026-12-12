import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('release_mouse', Path(__file__).with_name('release-mouse.py'))
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


class MouseReleaseTests(unittest.TestCase):
    def setUp(self):
        self.monitor = dict(id=1, x=-720, y=100, width=1920, height=1080, scale=1.5,
                            transform=1, activeWorkspace={'name': '3'})
        self.game = dict(address='0x10', at=[-720, 100], size=[720, 1280], monitor=1,
                         workspace={'name': '3'}, mapped=True, fullscreen=0)

    def test_rotated_scaled_output_accepts_a_borderless_game(self):
        self.assertTrue(release.fullscreen(self.game, self.monitor))
        region, floats = release.region_for(self.game, self.monitor, [self.game])
        self.assertFalse(floats)
        self.assertTrue(region.contains_point(719, 1279))
        self.assertFalse(region.contains_point(720, 1279))
        self.game.update(size=[640, 480])
        self.assertFalse(release.fullscreen(self.game, self.monitor))
        self.game.update(fullscreen=2)
        self.assertTrue(release.fullscreen(self.game, self.monitor))

    def test_other_workspaces_and_visible_floating_dialogs_stay_clickable(self):
        self.game.update(fullscreen=2)
        dialog = dict(self.game, address='0x11', at=[-700, 115], size=[100, 80],
                      floating=True, allowedOverFullscreen=True)
        underlying = dict(dialog, address='0x12', at=[-520, 300], allowedOverFullscreen=False)
        other_output = dict(dialog, address='0x13', at=[-420, 400], monitor=2)
        clients = [self.game, dialog, underlying, other_output]
        region, floats = release.region_for(self.game, self.monitor, clients)
        self.assertTrue(floats)
        self.assertFalse(region.contains_point(21, 16))
        self.assertTrue(region.contains_point(201, 201))
        self.assertTrue(region.contains_point(301, 301))
        self.monitor['specialWorkspace'] = {'name': 'special:tools'}
        self.assertTrue(release.region_for(self.game, self.monitor, clients)[0].is_empty())
        self.monitor.update(specialWorkspace={'name': ''}, activeWorkspace={'name': '4'})
        self.assertTrue(release.region_for(self.game, self.monitor, clients)[0].is_empty())
