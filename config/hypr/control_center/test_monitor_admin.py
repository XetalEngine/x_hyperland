"""Authorization tests use private files, never the host sudo policy."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import monitor_admin as admin

spec=importlib.util.spec_from_file_location('authorize',admin.HELPER)
authorize=importlib.util.module_from_spec(spec);spec.loader.exec_module(authorize)


class MonitorAdminTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.app=self.root/'Monitor with spaces.AppImage';shutil.copy('/usr/bin/true',self.app)
        for module,key,value in ((admin,'STATE',self.root/'state.json'),(admin,'RECORD',self.root/'record.json'),(admin,'POLICY',self.root/'policy'),
                                 (authorize,'POLICIES',self.root/'sudoers'),(authorize,'RECORDS',self.root/'records')):
            p=patch.object(module,key,value);p.start();self.addCleanup(p.stop)

    def test_compatibility_is_bound_to_command_and_saved_without_password(self):
        command=__import__('shlex').quote(str(self.app))
        self.assertTrue(admin.options(command)['extract'])
        admin.save(command,False)
        self.assertFalse(admin.options(command)['extract'])
        self.assertTrue(admin.options('/tmp/Another.AppImage')['extract'])
        self.assertEqual(admin.STATE.stat().st_mode&0o777,0o600)

    def test_rule_is_exact_digest_without_arguments_and_parses_with_visudo(self):
        path,digest=authorize.fingerprint(self.app)
        rule=authorize.policy(1000,path,digest)
        self.assertIn('sha256:'+digest,rule);self.assertIn('fdexec=always',rule)
        self.assertIn('NOPASSWD: NOSETENV: HF_MONITOR_1000',rule)
        self.assertIn('AppImage ""',rule);self.assertNotIn('/usr/bin/env',rule)
        candidate=self.root/'rule';candidate.write_text(rule)
        result=subprocess.run(['/usr/bin/visudo','-cf',str(candidate)],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        before=admin.specification(__import__('shlex').quote(path))
        with self.app.open('ab') as out:out.write(b'changed')
        self.assertNotEqual(before['sha256'],admin.specification(__import__('shlex').quote(path))['sha256'])

    def test_scripts_extra_arguments_wildcards_and_invalid_digest_are_rejected(self):
        script=self.root/'script';script.write_text('#!/bin/sh\ntrue\n');script.chmod(0o755)
        with self.assertRaises(ValueError):authorize.fingerprint(script)
        with self.assertRaises(ValueError):admin.specification('/usr/bin/true --extra')
        for path,digest in [('/tmp/*','a'*64),('/tmp/x','z'*64),('/tmp/x\nother','a'*64)]:
            with self.assertRaises(ValueError):authorize.policy(1000,path,digest)

    def test_install_validate_replace_revoke_and_reject_changed_binary(self):
        path,digest=authorize.fingerprint(self.app)
        def fixture_directory(folder):folder.mkdir(parents=True,exist_ok=True)
        with patch.object(authorize,'private_root_directory',side_effect=fixture_directory):
            request={'action':'install','path':path,'sha256':digest}
            authorize.install(request,1000)
            rule=authorize.POLICIES/'hyperfusion-monitor-1000'
            self.assertEqual(rule.stat().st_mode&0o777,0o440)
            before=rule.read_bytes()
            with patch.object(authorize.subprocess,'run',return_value=subprocess.CompletedProcess([],1,'','invalid')):
                with self.assertRaisesRegex(ValueError,'validation failed'):authorize.install(request,1000)
            self.assertEqual(rule.read_bytes(),before)
            with self.app.open('ab') as out:out.write(b'update')
            with self.assertRaisesRegex(ValueError,'changed'):authorize.install(request,1000)
            self.assertEqual(rule.read_bytes(),before)
            authorize.install({'action':'remove'},1000)
            self.assertFalse(rule.exists());self.assertFalse((authorize.RECORDS/'1000.json').exists())

    def test_authentication_cancel_does_not_save_a_successful_preference(self):
        result=subprocess.CompletedProcess([],1,'','Authentication canceled')
        with patch.object(admin.subprocess,'run',return_value=result) as run:
            with self.assertRaisesRegex(ValueError,'canceled'):
                admin.authorize(__import__('shlex').quote(str(self.app)),True)
            args=run.call_args.args[0]
            self.assertEqual(args[:3],['/usr/bin/sudo','--askpass','--'])
            self.assertFalse(admin.STATE.exists())


if __name__=='__main__':unittest.main()
