import os
from pathlib import Path
import shlex
import tempfile
import unittest
from unittest.mock import patch

import shortcut_launch as launcher


class ShortcutLaunchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.profile = self.root/'settings'/'shortcut.json'

    def test_url_launcher_can_be_edited_and_reveals_the_local_document(self):
        target = self.root/'notes at 100%.txt'
        target.touch()
        link = self.root/'Read notes.desktop'
        link.write_text('[Desktop Entry]\nType=Link\nName=Read notes\nURL='+target.as_uri()+'\n')
        _, fields, _, _ = launcher.original(link, self.profile)
        self.assertEqual(launcher.shortcuts.command_argv(fields['command'], fields), ['gio', 'open', target.as_uri()])
        self.assertEqual(launcher.location(link, link, fields, {}), str(target))

    def test_launcher_with_missing_program_can_be_repaired(self):
        link = self.root/'Missing program.desktop'
        link.write_text('[Desktop Entry]\nType=Application\nName=Old app\nExec=missing-fusion-test --flag\nTerminal=true\n')
        _, defaults, _, managed = launcher.original(link, self.profile)
        self.assertEqual(defaults['command'], 'missing-fusion-test --flag')
        self.assertTrue(defaults['terminal'])
        repaired = launcher.checked(dict(defaults, command='/usr/bin/true --flag'), defaults, managed)
        self.assertEqual(launcher.location(link, link, repaired, {'command': repaired['command']}), '/usr/bin/true')

    def test_original_appimage_uses_existing_format_checks_before_dispatch(self):
        target = self.root/'broken.AppImage'
        target.write_bytes(b'\x7fELF')
        target.chmod(0o700)
        link = self.root/'Run image'; link.symlink_to(target)
        _, defaults, base, managed = launcher.original(link, self.profile)
        with patch.object(launcher.shortcuts.Entry, 'launch') as dispatch:
            with self.assertRaisesRegex(ValueError, 'complete AppImage'):
                launcher.launch(link, self.profile, defaults, base, managed)
            dispatch.assert_not_called()
            launcher.launch(link, self.profile, dict(defaults, command='/usr/bin/true'), base, managed)
            dispatch.assert_called_once()

    def test_window_modes_use_the_launcher_and_keep_terminal_arguments(self):
        target = self.root/'test program.sh'
        target.write_text('#!/bin/sh\nexit 0\n'); target.chmod(0o700)
        link = self.root/'Favorite'; link.symlink_to(target)
        _, defaults, base, managed = launcher.original(link, self.profile)
        env = dict(os.environ, HYPRLAND_INSTANCE_SIGNATURE='test')
        for mode in ('floating', 'tiled'):
            with self.subTest(mode=mode), patch.object(launcher.shortcuts.theme_runtime, 'environment', return_value=env), \
                 patch.object(launcher.shortcuts.floating_windows, 'prepare', return_value={'token':'test', 'rules':'example'}) as prepare, \
                 patch.object(launcher.shortcuts.floating_windows, 'finish') as finish, patch.object(launcher.subprocess, 'run') as run:
                run.return_value.returncode = 0
                run.return_value.stdout = 'ok'
                fields = dict(defaults, placement=mode, administrator=True)
                launcher.launch(link, self.profile, fields, base, managed)
                self.assertIs(prepare.call_args.kwargs['floating'], mode == 'floating')
                self.assertTrue(prepare.call_args.args[1])
                command = shlex.split(run.call_args.args[0][-1])
                self.assertEqual(command[command.index('--directory'):],
                                 ['--directory', str(self.root), '--hold', '-e',
                                  str(launcher.ROOT/'scripts/xsudo.sh'), str(target)])
                self.assertTrue(finish.call_args.args[1])


if __name__ == '__main__':
    unittest.main()
