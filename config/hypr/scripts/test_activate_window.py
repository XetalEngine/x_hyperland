import runpy
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

actions = runpy.run_path(str(Path(__file__).with_name('activate-window.py')))
activate = actions['activate']
move_window = actions['move_window']
close_window = actions['close_window']


class ActivateTests(unittest.TestCase):
    def test_focus_then_raise_only_requested_address(self):
        c=dict(address='0x123',pid=42,mapped=True,workspace={'name':'2'})
        hypr=Mock();hypr.query.return_value=[c]
        activate(hypr,'123')
        self.assertEqual([c.args for c in hypr.dispatch.call_args_list],[('focuswindow','address:0x123'),('alterzorder','top,address:0x123')])

    def test_minimize_restore_waits_for_unhide(self):
        c=dict(address='0x123',pid=42,mapped=True,workspace={'name':'2'})
        stash=dict(c,workspace={'name':'special:xetal-minimized-ws-2'})
        hypr=Mock();hypr.query.side_effect=[[stash],[stash],[dict(c,hidden=True)],[c]]
        with patch('time.sleep'):activate(hypr,'0x123')
        self.assertEqual(hypr.dispatch.call_args_list[-1].args,('alterzorder','top,address:0x123'))

    def test_closed_or_reused_address_is_never_raised(self):
        c=dict(address='0x123',pid=42,mapped=True)
        for after in ([],[dict(c,pid=99)]):
            hypr=Mock();hypr.query.side_effect=[[c],after]
            activate(hypr,'0x123')
            hypr.dispatch.assert_called_once_with('focuswindow','address:0x123')

    def test_rejects_commands_in_place_of_address(self):
        hypr=Mock()
        with self.assertRaises(ValueError):activate(hypr,'0x123; killactive')
        self.assertFalse(hypr.mock_calls)

    def test_drop_moves_exact_window_without_switching_workspaces(self):
        client = dict(address='0xabc', pid=42, mapped=True, workspace={'id':7, 'name':'7'})
        hypr = Mock()
        hypr.query.return_value = [dict(client, address='0xdef'), client]
        self.assertTrue(move_window(hypr, '0xabc', 42, '7', '19'))
        hypr.dispatch.assert_called_once_with('movetoworkspacesilent', '19,address:0xabc')

    def test_close_targets_one_window_even_when_both_belong_to_the_same_app(self):
        window = dict(address='0xabc', pid=42, mapped=True, title='Document')
        hypr = Mock()
        hypr.query.return_value = [dict(window, address='0xdef'), window]
        self.assertTrue(close_window(hypr, '0xabc', 42))
        hypr.dispatch.assert_called_once_with('closewindow', 'address:0xabc')

    def test_close_checks_stable_id_even_if_the_same_app_reuses_the_address(self):
        hypr = Mock()
        hypr.query.return_value = [dict(address='0xabc', pid=42, mapped=True, stableId='120')]
        self.assertFalse(close_window(hypr, '0xabc', 42, '119'))
        hypr.dispatch.assert_not_called()
        hypr.query.return_value = [dict(address='0xabc', mapped=True, stableId='120')]
        self.assertTrue(close_window(hypr, '0xabc', -1, '120'))
        hypr.dispatch.assert_called_once_with('closewindow', 'address:0xabc')

    def test_close_ignores_a_stale_menu_and_rejects_invalid_identities(self):
        window = dict(address='0xabc', pid=42, mapped=True)
        for clients in ([], [dict(window, pid=43)], [dict(window, mapped=False)]):
            hypr = Mock()
            hypr.query.return_value = clients
            self.assertFalse(close_window(hypr, '0xabc', 42))
            hypr.dispatch.assert_not_called()
        for address, pid in (('active', 42), ('0x0', 42), ('0xabc', 0)):
            hypr = Mock()
            with self.assertRaises(ValueError):
                close_window(hypr, address, pid)
            self.assertFalse(hypr.mock_calls)

    def test_stale_or_inapplicable_drop_has_no_effect(self):
        client = dict(address='0xabc', pid=42, mapped=True, workspace={'name':'Art'})
        for changes, target in (({'mapped':False}, '1'), ({'pid':43}, '1'),
                                ({'workspace':{'name':'Work'}}, '1'),
                                ({'workspace':{'name':'special:xetal-minimized-ws-7'}}, '1'),
                                ({'address':'0xdef'}, '1'), ({}, 'name:Art')):
            with self.subTest(changes=changes, target=target):
                hypr = Mock()
                hypr.query.return_value = [dict(client, **changes)]
                self.assertFalse(move_window(hypr, '0xabc', 42, 'name:Art', target))
                hypr.dispatch.assert_not_called()
        hypr = Mock()
        hypr.query.return_value = [client]
        self.assertTrue(move_window(hypr, '0xabc', 42, 'name:Art', 'name:Video editing'))
        hypr.dispatch.assert_called_once_with('movetoworkspacesilent', 'name:Video editing,address:0xabc')
        for target in ('special:stash', 'name:a,address:0xbeef', '0', '-1'):
            with self.assertRaises(ValueError):
                move_window(hypr, '0xabc', 42, 'name:Art', target)


if __name__=='__main__':unittest.main()
