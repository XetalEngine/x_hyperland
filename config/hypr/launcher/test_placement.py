import json
from pathlib import Path
import tempfile
import unittest
import os
import socket
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from placement import bar_edge, bounds, selected_monitor,contact_existing,main


class PlacementTests(unittest.TestCase):
    def test_new_menu_does_not_inherit_the_preload_workspace(self):
        for arguments in (['--preload'], ['--from-bar'], []):
            with self.subTest(arguments=arguments), \
                    patch.dict(os.environ, {'HL_INITIAL_WORKSPACE_TOKEN': 'login-workspace',
                                            'HYPRLAND_INSTANCE_SIGNATURE': 'test',
                                            'WAYLAND_DISPLAY': 'wayland-test'}), \
                    patch('placement.sys.argv', ['placement.py', *arguments]), \
                    patch('placement.contact_existing', return_value=False), \
                    patch('bar_toggle.consume', return_value=False), \
                    patch('placement.os.execvpe') as execute:
                main()
                executable, command, environment = execute.call_args.args
                self.assertEqual(executable, 'python3')
                self.assertEqual(command[4:], arguments)
                expected = dict(os.environ)
                expected.pop('HL_INITIAL_WORKSPACE_TOKEN')
                self.assertEqual(environment, expected)
                self.assertEqual(os.environ['HL_INITIAL_WORKSPACE_TOKEN'], 'login-workspace')

    def test_existing_menu_toggle_does_not_start_another_process(self):
        with patch.dict(os.environ, {'HYPRLAND_INSTANCE_SIGNATURE': 'test'}), \
                patch('placement.sys.argv', ['placement.py', '--from-bar']), \
                patch('placement.contact_existing', return_value=True), \
                patch('placement.os.execvpe') as execute:
            self.assertEqual(main(), 0)
            execute.assert_not_called()

    def test_open_menu_receives_toggle_and_edit_without_launching_qt(self):
        with tempfile.TemporaryDirectory() as directory,patch.dict(os.environ,{'XDG_RUNTIME_DIR':directory,'HYPRLAND_INSTANCE_SIGNATURE':'test'}):
            path=Path(directory)/'hypr/test';path.mkdir(parents=True)
            self.assertFalse(contact_existing(['--from-bar']))
            with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as server, ThreadPoolExecutor(1) as clients:
                server.bind(str(path/'xetal-launcher.sock'));server.listen(2);server.settimeout(1)
                for arguments,expected in [(['--from-bar'],b'toggle-bar\n'),([],b'toggle\n'),(['--preload'],b'preload\n'),(['--edit','test.desktop'],b'{"edit": "test.desktop"}\n')]:
                    delivered = clients.submit(contact_existing, arguments)
                    peer,_=server.accept()
                    with peer:
                        self.assertEqual(peer.recv(1000),expected)
                        peer.sendall(b'ok\n')
                    self.assertTrue(delivered.result(timeout=2))

    def test_both_edges_reserve_bar_and_keep_saved_size(self):
        monitor = dict(x=4480, y=0, width=2560, height=1440, scale=1, reserved=[0, 38, 0, 0])
        self.assertEqual(bounds(monitor, (1140, 680), 'top'), (24, 52, 1140, 680))
        monitor['reserved'] = [0, 0, 0, 38]
        self.assertEqual(bounds(monitor, (1140, 680), 'bottom'), (24, 708, 1140, 680))

    def test_small_scaled_and_rotated_outputs_clamp_inside_workarea(self):
        monitor = dict(x=-1080, y=-200, width=1920, height=1080, scale=1.5,
                       transform=1, reserved=[0, 0, 0, 38])
        self.assertEqual(bounds(monitor, (1140, 1600), 'bottom'), (24, 14, 672, 1214))
        selected = selected_monitor([dict(monitor, id=1), dict(monitor, id=2, x=0)], {'x': -1000, 'y': -100})
        self.assertEqual(selected['id'], 1)

    def test_old_and_invalid_settings_default_top(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'options.json'
            self.assertEqual(bar_edge(path), 'top')
            for value, expected in [({'version': 1, 'hidden': []}, 'top'),
                                    ({'version': 1, 'position': 'bottom'}, 'bottom'),
                                    ({'version': 1, 'position': 'left'}, 'top'), ([], 'top')]:
                path.write_text(json.dumps(value))
                self.assertEqual(bar_edge(path), expected)


if __name__ == '__main__': unittest.main()
