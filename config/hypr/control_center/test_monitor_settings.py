from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import keys
import monitor_settings


class MonitorSettingsTests(unittest.TestCase):
    def setUp(self):
        self.temporary=tempfile.TemporaryDirectory();self.addCleanup(self.temporary.cleanup)
        for key in ('STATE','RECORD','POLICY'):
            changed=patch.object(monitor_settings.monitor_admin,key,Path(self.temporary.name)/key)
            changed.start();self.addCleanup(changed.stop)
        self.default=keys.Binding(keys.MONITOR_ID,'Open system monitor','Applications',True,'SUPER','Escape','exec',
                                  '~/.config/hypr/scripts/system-monitor.py')
        self.current=replace(self.default,mods='SUPER SHIFT',key='M',args='[float] "/opt/My Monitor" --all')
        self.other=replace(self.default,id='another-action',key='A',args='keep me')
        defaults=Path(self.temporary.name)/'defaults.conf';defaults.write_text(keys.serialize([self.default]))
        self.store=Mock(defaults=defaults);self.store.load.return_value=([self.current,self.other],'snapshot')

    def test_app_and_sudo_change_preserves_hotkey_rules_and_unrelated_actions(self):
        monitor_settings.change(self.store,'snapshot',command='"/opt/New Monitor" --all',administrator=True)
        records,token=self.store.apply.call_args.args
        self.assertEqual(records[0].args,'[float] '+keys.ADMIN_WRAPPER+' "/opt/New Monitor" --all')
        self.assertEqual((records[0].mods,records[0].key),('SUPER SHIFT','M'))
        self.assertEqual(records[1],self.other);self.assertEqual(token,'snapshot')
        self.assertEqual(self.current.args,'[float] "/opt/My Monitor" --all')

    def test_sudo_toggle_is_reversible_without_duplicate_wrappers(self):
        self.current.args=keys.administrator_command(self.current.args,True)
        monitor_settings.change(self.store,'snapshot',administrator=True)
        self.assertEqual(self.store.apply.call_args.args[0][0].args,self.current.args)
        monitor_settings.change(self.store,'snapshot',administrator=False)
        self.assertEqual(self.store.apply.call_args.args[0][0].args,'[float] "/opt/My Monitor" --all')

    def test_default_resets_only_monitor_app_and_sudo_keeps_custom_shortcut(self):
        self.current.args=keys.administrator_command(self.current.args,True)
        monitor_settings.change(self.store,'snapshot',reset=True)
        records,_=self.store.apply.call_args.args
        self.assertEqual(records[0],replace(self.current,args=self.default.args,dispatcher=self.default.dispatcher))
        self.assertEqual(records[1],self.other)

    def test_stale_or_invalid_commands_never_write(self):
        for options in ({'expected':'old','command':'htop'},{'expected':'snapshot','command':''},
                        {'expected':'snapshot','command':'app\nother'}):
            with self.assertRaises(keys.ConfigError):monitor_settings.change(self.store,**options)
        self.store.apply.assert_not_called()


if __name__=='__main__':unittest.main()
