"""Floating size memory without a real desktop or application launch."""
from pathlib import Path
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

import floating

KEY = 'a' * 24
OTHER = 'b' * 24


def client(address='0x123', size=None, **changes):
    return dict(address=address, stableId=address[2:], size=size or [640, 420], mapped=True, floating=True,
                fullscreen=0, fullscreenClient=0, tags=[f'xetal-float-{KEY}-123456abcdef*'],
                focusHistoryID=0, monitor=0, initialClass='example', **changes)


class FloatingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'sizes.json'
        self.store = floating.Store(self.path)
        self.hypr = Mock()
        self.query = Mock(return_value=[])
        self.metadata = {address: {'geometry_managed': True, 'stableId': address[2:]}
                         for address in ('0x123','0x234','0x456','0x789')}
        self.hypr.query.side_effect = lambda what: self.metadata if what == 'xetal-windows' else self.query(what)
        self.tracker = floating.Tracker(self.hypr, self.store)
        self.request = {'key': KEY, 'classes': ['example'], 'terminal': False, 'name': 'Example'}

    def tearDown(self):self.temp.cleanup()

    def test_first_launch_centers_without_forcing_a_size(self):
        ticket = self.tracker.prepare(self.request, 0)
        self.assertIn('float on; center on;', ticket['rules'])
        self.assertNotIn('size ', ticket['rules'])
        self.assertFalse(self.path.exists())

    def test_reused_files_browser_keeps_native_kde_placement(self):
        browser = client(**{'class': 'xetal-files'})
        self.metadata[browser['address']].update(dialog=False, workspace_layout='kde', initial_memory=True)
        request = dict(self.request, tag='xetal-float-' + KEY + '-abcdef123456', size=[820,610])
        self.assertTrue(self.tracker.place_reused(browser,request))
        self.assertEqual({call.args[0] for call in self.hypr.dispatch.call_args_list}, {'tagwindow'})

    def test_tiled_launch_ignores_old_mode_and_keeps_float_memory(self):
        self.store.save({KEY:[830,610]}, {KEY:[120,140]})
        ticket=self.tracker.prepare(dict(self.request,floating=False),0)
        self.assertIn('float off',ticket['rules'])
        self.assertIn('fullscreen_state 0 0',ticket['rules'])
        self.assertNotIn('size ',ticket['rules'])
        self.assertNotIn('center ',ticket['rules'])
        tag=self.tracker.pending[ticket['token']]['tag']
        tiled={**client(size=[1900,1040]),'floating':False,'tags':[tag+'*']}
        self.assertEqual(floating.window_key(tiled),KEY)
        for now in (0,.6):self.tracker.update([tiled],now)
        self.assertEqual(self.store.read()[KEY],[830,610])
        self.assertEqual(self.store.positions()[KEY],[120,140])

    def test_position_memory_and_smaller_monitor_restore(self):
        monitor=dict(id=0,x=-1920,y=200,width=1920,height=1080,focused=True,scale=1,reserved=[0,38,0,0])
        self.query.return_value=[monitor]
        c=dict(client(size=[900,650]),at=[-1700,400])
        for now in (0,.6):self.tracker.update([c],now)
        self.assertEqual(self.store.positions()[KEY],[220,162])
        smaller=dict(monitor,x=0,y=0,width=800,height=600)
        self.query.side_effect=[[],[smaller]]
        ticket=self.tracker.prepare(self.request,2)
        self.assertIn('size 768 530',ticket['rules'])
        self.assertIn('move 16 54',ticket['rules'])
        self.assertEqual(self.store.read()[KEY],[900,650],'Fitting a display must not overwrite saved geometry')

    def test_last_floating_size_survives_restart_and_is_used_on_next_launch(self):
        self.tracker.update([client()], 0)
        self.tracker.update([client()], .6)
        resized = client(size=[990, 720])
        self.tracker.update([resized], 1)
        self.tracker.update([resized], 1.6)
        reopened = floating.Tracker(self.hypr, floating.Store(self.path))
        self.assertIn('size 990 720', reopened.prepare(self.request, 2)['rules'])

    def test_shortcut_uses_destination_even_when_another_copy_is_open_on_the_right(self):
        middle = dict(id=1,name='Middle',x=0,y=0,width=1280,height=800,focused=True)
        right = dict(middle,id=2,name='Right',x=1280,focused=False)
        displays = [middle, right]
        live = [dict(client(),at=[1640,150],monitor=2)]
        self.query.side_effect = lambda cmd: displays if cmd=='monitors' else live
        for now in (0,.6): self.tracker.update(live,now)
        self.assertIn('center on',self.tracker.prepare(self.request,1)['rules'])
        second = dict(client('0x456'),at=[80,95],monitor=1,focusHistoryID=1)
        live.append(second)
        for now in (2,2.6): self.tracker.update(live,now)
        live.remove(second)
        self.assertIn('move 80 95',self.tracker.prepare(self.request,3)['rules'])
        # A single-instance app can reuse a different output after launch preparation.
        ticket = self.tracker.prepare(self.request,4)
        self.tracker.place_reused(live[0],self.tracker.pending[ticket['token']])
        self.assertIn(('movewindowpixel','exact 1640 150,address:0x123'),
                      [call.args for call in self.hypr.dispatch.call_args_list])

    def test_tiling_maximize_and_fullscreen_do_not_replace_floating_size(self):
        self.store.save({KEY: [640, 420]})
        for flags in ({'floating': False}, {'fullscreen': 1}, {'fullscreen': 2}, {'fullscreenClient': 1}):
            changed = {**client(size=[1920, 1042]), **flags}
            self.tracker.update([changed], 0)
            self.tracker.update([changed], 1)
            self.assertEqual(self.store.read()[KEY], [640, 420])

    def test_intentionally_large_floating_size_is_preserved(self):
        large = client(size=[1900, 1042])
        self.tracker.update([large], 0)
        self.tracker.update([large], .6)
        self.assertIn('size 1900 1042', self.tracker.prepare(self.request, 2)['rules'])

    def test_close_soon_after_resize_keeps_last_sample_without_saving_tiled_size(self):
        self.tracker.update([client()], 0)
        self.tracker.update([client()], .6)
        self.tracker.update([client(size=[850, 650])], 1)
        self.tracker.update([], 1.1)
        self.assertEqual(self.store.read()[KEY], [850, 650])

    def test_current_floating_size_takes_precedence_over_older_saved_size(self):
        self.store.save({KEY: [640, 420]})
        self.query.return_value = [client(size=[810, 610])]
        self.assertIn('size 810 610', self.tracker.prepare(self.request, 0)['rules'])

    def test_untagged_windows_and_other_shortcuts_do_not_overwrite_size(self):
        self.store.save({KEY: [640, 420]})
        unrelated = {**client(size=[990, 800]), 'tags': []}
        other = {**client('0x234', [720, 530]), 'tags': [f'xetal-float-{OTHER}-123456abcdef*']}
        for now in (0, .6):self.tracker.update([unrelated, other], now)
        self.assertEqual(self.store.read(), {KEY: [640, 420], OTHER: [720, 530]})

    def test_samples_settle_and_inactive_old_window_cannot_overwrite_recent_resize(self):
        old = {**client('0x456', [640, 420]), 'focusHistoryID': 3}
        resized = client(size=[800, 600])
        self.tracker.update([old, resized], 0)
        self.assertFalse(self.path.exists())
        self.tracker.update([old, resized], .6)
        self.assertEqual(self.store.read()[KEY], [800, 600])
        for now in (1, 1.6):self.tracker.update([old, client(size=[900, 640])], now)
        self.tracker.update([old, client(size=[900, 640])], 2)
        self.assertEqual(self.store.read()[KEY], [900, 640])

    def test_failed_launch_cannot_change_existing_window(self):
        current = {**client(), 'floating': False, 'tags': []}
        self.query.return_value = [current]
        ticket = self.tracker.prepare(self.request, 0)
        self.tracker.finish(ticket['token'], False, .1)
        self.tracker.update([current], 2)
        self.hypr.dispatch.assert_not_called()

    def test_reused_existing_window_is_floated_restored_and_centered(self):
        before = {**client(size=[1920, 1042]), 'floating': False, 'tags': []}
        self.query.return_value = [before]
        self.store.save({KEY: [800, 600]})
        ticket = self.tracker.prepare(self.request, 0)
        self.tracker.finish(ticket['token'], True, .1)
        self.tracker.pending[ticket['token']]['process'] = (99999999, 'old-process')
        self.query.side_effect = [[client(size=[800, 600])], [client(size=[800, 600])],
                                      [{'id': 0, 'x': -1920, 'y': 200, 'width': 1920, 'height': 1080,
                                        'scale': 1, 'reserved': [0, 38, 0, 0]}]]
        self.tracker.update([before], 2)
        calls = [call.args for call in self.hypr.dispatch.call_args_list]
        self.assertEqual(calls[:3], [('setfloating', 'address:0x123'),
                         ('resizewindowpixel', 'exact 800 600,address:0x123'),
                         ('movewindowpixel', 'exact -1360 459,address:0x123')])
        self.assertEqual(calls[3][0], 'tagwindow')
        self.assertTrue(calls[-1][1].startswith('+xetal-float-' + KEY))
        self.assertTrue(calls[-1][1].endswith(' address:0x123'))
        self.assertNotIn(',', calls[-1][1])

    def test_forced_tiling_cannot_be_resized_by_a_ctrl_launch(self):
        tiled = {**client(), 'floating': False}
        self.query.return_value = [tiled]
        request = dict(self.request, size=[800,600], tag='xetal-float-'+KEY+'-123456abcdef')
        self.tracker.place_reused(tiled, request)
        actions = [call.args[0] for call in self.hypr.dispatch.call_args_list]
        self.assertIn('setfloating', actions)
        self.assertNotIn('resizewindowpixel', actions)
        self.assertNotIn('movewindowpixel', actions)

    def test_slow_new_invocation_never_floats_an_existing_window(self):
        current = {**client(), 'floating': False, 'tags': []}
        self.query.return_value = [current]
        ticket = self.tracker.prepare(self.request, 0)
        self.tracker.finish(ticket['token'], True, .1)
        self.tracker.pending[ticket['token']]['process'] = (123, 'still-running')
        with patch.object(floating, 'process_stamp', return_value='still-running'):
            self.tracker.update([current], 2)
        self.hypr.dispatch.assert_not_called()

    def test_new_window_prevents_touching_preexisting_window(self):
        old = {**client(), 'floating': False, 'tags': []}
        self.query.return_value = [old]
        ticket = self.tracker.prepare(self.request, 0)
        pending = self.tracker.pending[ticket['token']]
        new = {**client('0x456'), 'tags': [pending['tag'] + '*']}
        self.tracker.finish(ticket['token'], True, .1)
        self.tracker.update([old, new], 2)
        self.hypr.dispatch.assert_not_called()

    def test_atomic_updates_merge_and_invalid_existing_data_is_not_overwritten(self):
        self.store.save({KEY: [640, 420]})
        floating.Store(self.path).save({OTHER: [800, 600]})
        self.assertEqual(self.store.read(), {KEY: [640, 420], OTHER: [800, 600]})
        self.path.write_text('{broken')
        with self.assertRaises(ValueError):self.store.save({KEY: [900, 700]})
        self.assertEqual(self.path.read_text(), '{broken')

    def test_sudo_child_with_different_class_is_floated_without_touching_other_apps(self):
        old = {**client(), 'tags': [], 'floating': False, 'pid': 100}
        self.query.return_value = [old]
        ticket = self.tracker.prepare(self.request, 0)
        self.tracker.finish(ticket['token'], True, .1)
        self.tracker.pending[ticket['token']]['process'] = (200, 'stamp')
        other = {**client('0x789'), 'tags': [], 'floating': False, 'pid': 300}
        child = {**client('0x456'), 'tags': [], 'floating': False, 'pid': 201, 'initialClass': 'Task Manager TMOG'}
        with patch.object(floating, 'descendant', side_effect=lambda pid, anchor: pid == 201), \
             patch.object(self.tracker, 'place_reused') as place:
            # Also covers a password prompt that takes more than the old 12s timeout.
            self.tracker.update([old, other, child], 30)
            place.assert_called_once()
            self.assertEqual(place.call_args.args[0]['address'], '0x456')
            self.assertNotIn(ticket['token'], self.tracker.pending)

    def test_process_ancestry_accepts_wrappers_but_rejects_reused_or_unreadable_pids(self):
        proc = Path(self.temp.name) / 'proc'
        def process(pid, parent, stamp):
            folder = proc / str(pid); folder.mkdir(parents=True, exist_ok=True)
            fields = ['S', str(parent), *(['0'] * 17), stamp]
            (folder/'stat').write_text(f'{pid} (command with ) spaces) ' + ' '.join(fields))
        process(100, 1, 'first'); process(101, 100, 'second'); process(102, 101, 'third')
        self.assertTrue(floating.descendant(102, (100, 'first'), proc))
        self.assertFalse(floating.descendant(102, (100, 'reused'), proc))
        self.assertFalse(floating.descendant(999, (100, 'first'), proc))
        self.assertFalse(floating.descendant(102, (100, None), proc))
        process(101, 102, 'second')
        self.assertFalse(floating.descendant(102, (100, 'first'), proc))

    def test_password_dialog_neither_consumes_request_nor_replaces_remembered_size(self):
        ticket = self.tracker.prepare(self.request, 0)
        request = self.tracker.pending[ticket['token']]
        request['process'] = (200, 'stamp')
        self.tracker.finish(ticket['token'], True, .1)
        dialog = {**client(), 'class': 'xetal-auth', 'tags': [request['tag']], 'pid': 201}
        with patch.object(floating, 'descendant', return_value=True), \
             patch.object(floating, 'process_stamp', return_value='stamp'):
            for now in (2, 3): self.tracker.update([dialog], now)
        self.assertIn(ticket['token'], self.tracker.pending)
        self.hypr.dispatch.assert_not_called()
        self.assertFalse(self.path.exists())

    def test_scaled_rotated_monitor_workarea(self):
        self.assertEqual(floating.workarea({'width': 2560, 'height': 1440, 'x': 0, 'y': -100,
                         'scale': 1.5, 'transform': 1, 'reserved': [0, 40, 0, 0]}), (0, -60, 960, 1667))

    def test_popup_neither_consumes_launch_request_nor_replaces_memory(self):
        self.store.save({KEY:[800,600]})
        ticket=self.tracker.prepare(self.request,0)
        request=self.tracker.pending[ticket['token']]
        request['process']=(200,'stamp')
        self.tracker.finish(ticket['token'],True,.1)
        popup={**client(size=[127,78]),'pid':201,'tags':[request['tag']]}
        self.metadata[popup['address']]['geometry_managed']=False
        with patch.object(floating,'descendant',return_value=True), \
             patch.object(floating,'process_stamp',return_value='stamp'):
            for now in (2,3):self.tracker.update([popup],now)
        self.assertIn(ticket['token'],self.tracker.pending)
        self.hypr.dispatch.assert_not_called()
        self.assertEqual(self.store.read(),{KEY:[800,600]})
        # The real window arriving later can still satisfy the launch.
        normal=client('0x456');normal['tags']=[request['tag']]
        self.tracker.update([popup,normal],4)
        self.assertNotIn(ticket['token'],self.tracker.pending)

    def test_prepare_does_not_snapshot_a_focused_menu_from_same_application(self):
        self.store.save({KEY:[800,600]})
        self.query.return_value=[client(size=[127,78])]
        self.metadata['0x123']['geometry_managed']=False
        ticket=self.tracker.prepare(self.request,0)
        self.assertIn('size 800 600',ticket['rules'])
        self.assertFalse(self.tracker.pending[ticket['token']]['existing'])
        self.assertEqual(self.store.read(),{KEY:[800,600]})

    def test_unverified_sample_is_discarded_instead_of_flushed_as_closed(self):
        for meta in ({}, {'geometry_managed':False,'stableId':'123'},
                     {'geometry_managed':True,'stableId':'reused'}):
            with self.subTest(meta=meta):
                self.metadata['0x123']={'geometry_managed':True,'stableId':'123'}
                self.tracker.update([client(size=[127,78])],0)
                self.metadata['0x123']=meta
                self.tracker.update([client()],.1)
                self.tracker.update([],.2)
                self.assertEqual(self.store.read(),{})

    def test_reused_popup_is_never_moved_even_by_direct_placement(self):
        for meta in ({},{'geometry_managed':False,'stableId':'123'}):
            self.metadata['0x123']=meta
            request=dict(self.request,size=[800,600],tag='xetal-float-'+KEY+'-123456abcdef')
            self.assertFalse(self.tracker.place_reused(client(),request))
        self.hypr.dispatch.assert_not_called();self.hypr.command.assert_not_called()

    def test_role_change_after_floating_cancels_later_resize_and_move(self):
        self.query.return_value=[client()]
        def change_role(action,args):
            if action=='setfloating':self.metadata['0x123']['geometry_managed']=False
        self.hypr.dispatch.side_effect=change_role
        request=dict(self.request,size=[800,600],tag='xetal-float-'+KEY+'-123456abcdef')
        self.assertFalse(self.tracker.place_reused(client(),request))
        self.hypr.dispatch.assert_called_once_with('setfloating','address:0x123')

    def test_transient_dialog_remains_eligible_for_floating_memory(self):
        self.metadata['0x123']['dialog']=True
        for now in (0,.6):self.tracker.update([client(size=[500,400])],now)
        self.assertEqual(self.store.read(),{KEY:[500,400]})

    def test_address_reuse_cannot_activate_an_unrelated_existing_window(self):
        before={**client(),'tags':[]}
        self.query.return_value=[before]
        ticket=self.tracker.prepare(self.request,0)
        request=self.tracker.pending[ticket['token']]
        request['process']=(200,'stamp');self.tracker.finish(ticket['token'],True,.1)
        replacement={**before,'stableId':'new-window','initialClass':'unrelated','pid':300}
        self.metadata['0x123']['stableId']='new-window'
        with patch.object(floating,'descendant',return_value=False), \
             patch.object(floating,'process_stamp',return_value=None):
            self.tracker.update([replacement],2)
        self.hypr.dispatch.assert_not_called()
        self.assertIn(ticket['token'],self.tracker.pending)

    def test_watcher_exits_when_session_connection_closes_and_cleans_its_socket(self):
        root = Path(self.temp.name) / 'hypr/test'
        root.mkdir(parents=True)
        env = dict(os.environ, XDG_RUNTIME_DIR=self.temp.name, HYPRLAND_INSTANCE_SIGNATURE='test')
        with socket.socket(socket.AF_UNIX) as events:
            events.bind(str(root / '.socket2.sock'));events.listen(1);events.settimeout(3)
            process = subprocess.Popen([sys.executable, str(Path(floating.__file__)), '--watch',
                                        '--state', str(self.path)], env=env,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                connection, _ = events.accept()
                deadline = time.monotonic() + 3
                while not (root / 'floating-geometry.sock').exists() and time.monotonic() < deadline:time.sleep(.01)
                self.assertTrue((root / 'floating-geometry.sock').exists())
                connection.close()
                stdout, stderr = process.communicate(timeout=3)
                self.assertEqual(process.returncode, 0, stderr.decode())
                self.assertFalse((root / 'floating-geometry.sock').exists())
            finally:
                if process.poll() is None:process.terminate();process.communicate(timeout=3)


if __name__ == '__main__':unittest.main()
