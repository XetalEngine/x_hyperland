"""Release ownership regressions using disposable, offline profiles."""
from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch

import file_policy
import update_engine as engine

OLD, NEW = '1'*40, '2'*40


class FilePolicyTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='fusion-update-policy-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.live = self.root/'live'; self.live.mkdir()
        self.upstream = self.root/'incoming'; self.upstream.mkdir()
        self.stage = self.root/'stage'; self.state = self.root/'state'
        self.register()

    def write(self, root, name, data, mode=0o644):
        path = root/name; path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else data.encode())
        path.chmod(mode)
        return path

    def register(self):
        # Older installations have no file-policy field in their inventory.
        inventory = engine.metadata(self.live, OLD)
        for entry in inventory['files'].values(): entry.pop('policy', None)
        engine.write_json(self.live/engine.META, inventory)

    def prepare(self):
        expected = engine.merge_profile(self.live, self.upstream, self.stage, NEW)
        return engine.prepare_plan(self.live, self.stage, expected, NEW)

    def test_multiple_unknown_copies_update_without_history_or_fingerprints_and_roll_back(self):
        names = ('scripts/runtime-log-guard.py', 'scripts/session.sh', 'startup/launch.py',
                 'control_panel/native.cpp', 'control_panel/tools.json',
                 'runtime/manifest.json', 'compat/entry.lua', 'assets/logo.png')
        for name in names:
            self.write(self.live, name, b'unknown local copy\n')
            self.write(self.upstream, name, '{}' if name.endswith('.json') else b'new release\n')
        inventory = (self.live/engine.META).read_bytes()
        with patch.object(engine.subprocess, 'run', side_effect=AssertionError('No Git lookup or code merge')):
            plan = self.prepare()
        self.assertEqual((self.live/engine.META).read_bytes(), inventory)
        for name in names:
            self.assertEqual((self.live/name).read_bytes(), b'unknown local copy\n')
            self.assertEqual((self.stage/name).read_bytes(), (self.upstream/name).read_bytes())
        backup = engine.apply_plan(self.live, self.stage, plan, self.state)
        for name in names:
            self.assertEqual((self.live/name).read_bytes(), (self.upstream/name).read_bytes())
            self.assertEqual((backup/'files'/name).read_bytes(), b'unknown local copy\n')
        engine.apply_plan(self.live, backup/'files', engine.rollback_plan(self.live, backup), self.state)
        self.assertEqual((self.live/engine.META).read_bytes(), inventory)
        for name in names: self.assertEqual((self.live/name).read_bytes(), b'unknown local copy\n')

    def test_unchanged_upstream_code_still_repairs_local_edits_missing_files_and_modes(self):
        names = ('scripts/edited.py', 'scripts/missing.py', 'scripts/launch.sh')
        for name in names:
            self.write(self.live, name, 'released\n', 0o755)
            self.write(self.upstream, name, 'released\n', 0o755)
        self.register()
        (self.live/names[0]).write_text('modified locally\n')
        (self.live/names[1]).unlink()
        (self.live/names[2]).chmod(0o600)
        plan = self.prepare(); engine.apply_plan(self.live, self.stage, plan, self.state)
        for name in names:
            self.assertEqual((self.live/name).read_text(), 'released\n')
            self.assertEqual((self.live/name).stat().st_mode & 0o777, 0o755)

    def test_unregistered_preferences_retain_choices_and_receive_new_defaults(self):
        self.write(self.live, 'theme/state.json', '{"mode":"light","custom":true}')
        self.write(self.upstream, 'theme/state.json', '{"mode":"dark","design":"modern"}')
        plan = self.prepare(); engine.apply_plan(self.live, self.stage, plan, self.state)
        self.assertEqual(engine.json_file(self.live/'theme/state.json'),
                         {'mode':'light', 'custom':True, 'design':'modern'})

    def test_kde_control_preferences_survive_a_release(self):
        name='effects/window_close/kde-rules.json'
        personal='{"version":1,"apps":{"fixture":{"mode":"off"}}}'
        self.write(self.live,name,personal)
        self.write(self.upstream,name,'{"version":1,"apps":{}}')
        plan=self.prepare();engine.apply_plan(self.live,self.stage,plan,self.state)
        self.assertEqual((self.live/name).read_text(),personal)

    def test_clipboard_state_is_private_and_snap_opt_out_survives(self):
        self.write(self.live,'clipboard/state/pins.json','private pins',0o600)
        self.write(self.live,'clipboard/state/preferences.json','{"paused":true}',0o600)
        self.write(self.live,'effects/window_close/snap-settings.json','{"enabled":false}')
        self.write(self.upstream,'effects/window_close/snap-settings.json','{"enabled":true}')
        self.write(self.live,'effects/window_close/behavior-settings.json','{"titlebar_protection":false}')
        self.write(self.upstream,'effects/window_close/behavior-settings.json','{"titlebar_protection":true}')
        self.write(self.upstream,'clipboard/app.py','new clipboard code')
        self.write(self.upstream,'clipboard/state/pins.json','must never ship')
        plan=self.prepare()
        self.assertNotIn('clipboard/state/pins.json',plan['changes'])
        self.assertFalse((self.stage/'clipboard/state/pins.json').exists())
        engine.apply_plan(self.live,self.stage,plan,self.state)
        self.assertEqual((self.live/'clipboard/state/pins.json').read_text(),'private pins')
        self.assertEqual((self.live/'clipboard/state/preferences.json').read_text(),'{"paused":true}')
        self.assertEqual(engine.json_file(self.live/'effects/window_close/snap-settings.json'),{'enabled':False})
        self.assertEqual(engine.json_file(self.live/'effects/window_close/behavior-settings.json'),{'titlebar_protection':False})

    def test_fresh_launcher_defaults_never_replace_existing_favorites_or_copies(self):
        favorites = 'launcher/favorites.json'
        original = '{"add":["old-default.desktop","kitty.desktop"],"hide":[]}'
        self.write(self.live, favorites, original)
        self.register()
        personal = '{"add":["my-app.desktop"],"hide":["kitty.desktop","xetal-calculator.desktop"]}'
        self.write(self.live, favorites, personal)
        self.write(self.upstream, favorites,
                   '{"add":["xetal-files-computer.desktop","kitty.desktop","xetal-calculator.desktop"],"hide":[]}')
        saved = {'launcher/bar-pins.json': '{"version":1,"pins":["my-app.desktop"]}',
                 'launcher/bar-apps.json': '{"version":1,"icons":{"my-app.desktop":"mine.png"},"classes":{}}',
                 'launcher/shortcuts.json': '{"version":1,"overrides":{},"copies":{"mine":{"name":"My tool"}}}',
                 'launcher/favorite-layout.json': '{"version":1,"groups":[]}',
                 'launcher/icons/mine.png': 'my icon'}
        for name, data in saved.items(): self.write(self.live, name, data)
        for name in ('launcher/bar-pins.json', 'launcher/bar-apps.json', 'launcher/shortcuts.json'):
            self.write(self.upstream, name, '{}')
        plan = self.prepare(); engine.apply_plan(self.live, self.stage, plan, self.state)
        self.assertEqual((self.live/favorites).read_text(), personal)
        for name, data in saved.items(): self.assertEqual((self.live/name).read_text(), data)

    def test_fresh_waybar_defaults_preserve_saved_visibility_and_position(self):
        name = 'waybar/options.json'
        old = b'{"version":1,"hidden":["cpu","memory","custom/temperature","disk"]}'
        base = {'sha256': engine.sha(old), 'text': old.decode()}
        incoming = (Path(__file__).resolve().parents[1]/name).read_bytes()
        for saved in (old, b'{"version":1,"position":"bottom","hidden":[]}'):
            with self.subTest(saved=saved):
                self.assertEqual(engine.merge_file(name, base, saved, incoming), saved)

    def test_fresh_menu_background_default_preserves_existing_off_choice(self):
        name = 'theme/state.json'
        self.write(self.live, name, '{"launcher_wallpaper":false,"launcher_background":"","border":1}')
        self.register()
        self.write(self.upstream, name, '{"launcher_wallpaper":true,"launcher_background":"","border":2}')
        plan = self.prepare(); engine.apply_plan(self.live, self.stage, plan, self.state)
        self.assertEqual(engine.json_file(self.live/name),
                         {'launcher_wallpaper': False, 'launcher_background': '', 'border': 2})

    def test_menu_background_preserves_custom_image_and_fills_missing_defaults(self):
        name = 'theme/state.json'
        incoming = b'{"launcher_wallpaper":true,"launcher_background":"","new_option":true}'
        for saved in ({'launcher_wallpaper': False, 'launcher_background': '/my picture.png'},
                      {'launcher_wallpaper': True, 'launcher_background': ''}, {}):
            with self.subTest(saved=saved):
                local = json.dumps(saved).encode()
                base = {'sha256': engine.sha(local), 'text': local.decode()}
                merged = json.loads(engine.merge_file(name, base, local, incoming))
                self.assertEqual(merged, {**json.loads(incoming), **saved})
        self.assertEqual(engine.merge_file(name, None, None, incoming), incoming)

    def test_file_manager_update_delivers_executable_and_keeps_private_preferences(self):
        self.write(self.live, 'file_manager/state/settings.ini', 'private bookmarks and columns\n')
        self.write(self.live, 'file_manager/state/templates.json', 'private new-item templates\n')
        self.write(self.live, 'file_manager/state/search-presets/Source code.json', 'private search preset\n')
        self.write(self.live, 'runtime/window_memory/state/windows.json', 'private geometry\n')
        self.write(self.upstream, 'file_manager/main.cpp', 'new application\n')
        self.write(self.upstream, 'desktop/data/applications/xetal-files-computer.desktop', 'My Computer launcher\n')
        expected = engine.merge_profile(self.live, self.upstream, self.stage, NEW)
        self.write(self.stage, 'file_manager/.build/xetal-files', 'built executable', 0o755)
        self.write(self.stage, 'file_manager/.build/CMakeCache.txt', '/private/build/path')
        self.write(self.stage, 'file_manager/.build/files-tests', 'test executable')
        self.write(self.stage, 'file_manager/state/settings.ini', 'temporary settings')
        self.write(self.stage, 'file_manager/state/templates.json', 'temporary templates')
        self.write(self.stage, 'file_manager/state/search-presets/Source code.json', 'temporary preset')
        self.write(self.stage, 'runtime/window_memory/state/windows.json', 'temporary geometry')
        plan = engine.prepare_plan(self.live, self.stage, expected, NEW)
        self.assertIn('file_manager/.build/xetal-files', plan['changes'])
        self.assertNotIn('file_manager/.build/CMakeCache.txt', plan['changes'])
        self.assertNotIn('file_manager/.build/files-tests', plan['changes'])
        self.assertNotIn('file_manager/state/settings.ini', plan['changes'])
        self.assertNotIn('file_manager/state/templates.json', plan['changes'])
        self.assertNotIn('file_manager/state/search-presets/Source code.json', plan['changes'])
        self.assertNotIn('runtime/window_memory/state/windows.json', plan['changes'])
        engine.apply_plan(self.live, self.stage, plan, self.state)
        self.assertEqual((self.live/'file_manager/state/settings.ini').read_text(), 'private bookmarks and columns\n')
        self.assertEqual((self.live/'file_manager/state/templates.json').read_text(), 'private new-item templates\n')
        self.assertEqual((self.live/'file_manager/state/search-presets/Source code.json').read_text(), 'private search preset\n')
        self.assertEqual((self.live/'runtime/window_memory/state/windows.json').read_text(), 'private geometry\n')
        self.assertEqual((self.live/'file_manager/.build/xetal-files').stat().st_mode & 0o777, 0o755)

    def test_icon_choices_and_imported_artwork_survive_updates_and_enter_build_tree(self):
        choice='{"version":1,"system":"builtin:gildedhollow","other":"theme:MyIcons","overrides":{}}'
        assets={'theme/icons.json':choice,'icon_themes/custom/personal.svg':'personal icon',
                'icon_themes/imported/MyIcons/index.theme':'[Icon Theme]\nName=My icons\n'}
        for name,data in assets.items():self.write(self.live,name,data)
        self.write(self.upstream,'theme/icons.json','{"version":1,"system":"follow","other":"auto","overrides":{}}')
        self.write(self.upstream,'icon_themes/model.py','new icon library')
        plan=self.prepare()
        for name,data in assets.items():self.assertEqual((self.stage/name).read_text(),data)
        engine.apply_plan(self.live,self.stage,plan,self.state)
        for name,data in assets.items():self.assertEqual((self.live/name).read_text(),data)

    def test_personal_text_conflict_is_preserved_without_blocking_release_files(self):
        self.write(self.live, 'keybindings.conf', 'bind = SUPER, Q, exec, old-terminal\n')
        self.register()
        custom = 'bind = SUPER, Q, exec, my-terminal\n'
        self.write(self.live, 'keybindings.conf', custom)
        self.write(self.upstream, 'keybindings.conf', 'bind = SUPER, Q, exec, new-terminal\n')
        self.write(self.upstream, 'scripts/helper.py', 'new helper\n')
        plan = self.prepare(); engine.apply_plan(self.live, self.stage, plan, self.state)
        self.assertEqual((self.live/'keybindings.conf').read_text(), custom)
        self.assertEqual((self.live/'scripts/helper.py').read_text(), 'new helper\n')

    def test_generated_hardware_and_unrelated_files_keep_their_contents(self):
        keep = ('control_center/displays.conf', 'wallpaper/selection.json', 'waybar/style.css',
                'theme/hyprlock-raw.conf', 'theme/startup-raw.conf', 'wallpaper/profiles.json')
        private = ('scripts/my-own.py', 'control_panel/local_patch_iso/patch_iso.py',
                   'control_panel/state/settings.ini', 'dolphin/data/bookmarks.xbel')
        for name in (*keep, *private): self.write(self.live, name, 'mine\n')
        for name in keep: self.write(self.upstream, name, 'packaged default\n')
        plan = self.prepare(); engine.apply_plan(self.live, self.stage, plan, self.state)
        for name in (*keep, *private): self.assertEqual((self.live/name).read_text(), 'mine\n')
        for name in private: self.assertNotIn(name, plan['changes'])

    def test_runtime_state_created_by_a_builder_is_not_installed_over_user_state(self):
        settings = self.write(self.live, 'control_panel/state/preferences.ini', 'my preference\n')
        expected = engine.merge_profile(self.live, self.upstream, self.stage, NEW)
        self.write(self.stage, 'control_panel/state/preferences.ini', 'temporary default\n')
        self.write(self.stage, 'theme/cache/transient', 'temporary cache\n')
        plan = engine.prepare_plan(self.live, self.stage, expected, NEW)
        engine.apply_plan(self.live, self.stage, plan, self.state)
        self.assertEqual(settings.read_text(), 'my preference\n')
        self.assertFalse((self.live/'theme/cache/transient').exists())

    def test_removing_a_preference_from_release_keeps_user_choice(self):
        path = self.write(self.live, 'recording/settings.json', '{"audio":false}')
        self.register()
        plan = self.prepare(); engine.apply_plan(self.live, self.stage, plan, self.state)
        self.assertEqual(path.read_text(), '{"audio":false}')

    def test_backup_failure_cannot_overwrite_an_unknown_local_copy(self):
        path = self.write(self.live, 'scripts/helper.py', 'local copy\n')
        self.write(self.upstream, 'scripts/helper.py', 'new release\n')
        plan = self.prepare(); atomic = engine.atomic
        def no_space(target, data, mode=0o600):
            if target.is_relative_to(self.state/'backups') and target.name == 'helper.py':
                raise OSError('no space for backup')
            return atomic(target, data, mode)
        with patch.object(engine, 'atomic', side_effect=no_space):
            with self.assertRaisesRegex(OSError, 'no space'): engine.apply_plan(self.live, self.stage, plan, self.state)
        self.assertEqual(path.read_text(), 'local copy\n')
        self.assertEqual(engine.installed(self.live)['revision'], OLD)

    def test_edit_after_staging_still_blocks_and_retains_latest_content(self):
        path = self.write(self.live, 'scripts/helper.py', 'local copy\n')
        self.write(self.upstream, 'scripts/helper.py', 'new release\n')
        plan = self.prepare(); path.write_text('edited during build\n')
        with self.assertRaisesRegex(RuntimeError, 'changed after'):
            engine.apply_plan(self.live, self.stage, plan, self.state)
        self.assertEqual(path.read_text(), 'edited during build\n')

    def test_release_collision_cannot_follow_a_symlink(self):
        outside = self.write(self.root, 'outside.py', 'unrelated data\n')
        (self.live/'scripts').mkdir()
        (self.live/'scripts/helper.py').symlink_to(outside)
        self.write(self.upstream, 'scripts/helper.py', 'new release\n')
        with self.assertRaisesRegex(ValueError, 'symbolic link'): self.prepare()
        self.assertEqual(outside.read_text(), 'unrelated data\n')

    def test_packaged_metadata_and_templates_are_not_user_preferences(self):
        for name in ('runtime/manifest.json', 'runtime/fedora-44.json', 'control_panel/tools.json',
                     'theme/palettes.json', 'control_center/keybindings-defaults.conf', 'compat/entry.lua'):
            with self.subTest(name=name): self.assertEqual(file_policy.policy(name), 'release')
        for name in file_policy.PREFERENCES:
            with self.subTest(name=name): self.assertEqual(file_policy.policy(name), 'preferences')
        self.assertEqual(file_policy.policy('terminal_fetch/logos/' + 'a' * 64 + '.png'), 'keep')


if __name__ == '__main__': unittest.main()
