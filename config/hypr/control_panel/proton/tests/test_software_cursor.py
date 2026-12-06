"""Real wrapper/guard processes with a fixture compositor; no live IPC."""
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest

HELPER = Path(__file__).resolve().parents[1]/'software_cursor.py'
FAKE = r'''#!/usr/bin/python3
import json,os,re,sys
from pathlib import Path
root=Path(os.environ['CURSOR_FIXTURE'])
args=sys.argv[1:]
if (root/'unavailable').exists():sys.exit(1)
if 'getoption' in args:
    if (root/'classic').exists() and '.' in args[-1]:sys.exit(1)
    print(json.dumps({'int':int((root/'mode').read_text())}));sys.exit(0)
if args[0]=='eval':
    if (root/'classic').exists():sys.exit(1)
    value=int(re.search(r'no_hardware_cursors = ([012])',args[1])[1])
elif args[0]=='keyword':value=int(args[-1])
else:sys.exit(1)
fail=root/'fail-restore'
if value!=1 and fail.exists() and int(fail.read_text()):
    fail.write_text(str(int(fail.read_text())-1));sys.exit(1)
(root/'mode').write_text(str(value))
with (root/'changes').open('a') as out:out.write(str(value)+'\n')
print('ok')
'''
PROGRAM = '''import json,os,sys,time
from pathlib import Path
ready,stop,status,*args=sys.argv[1:]
Path(ready).write_text(json.dumps(dict(pid=os.getpid(),args=args)))
while not Path(stop).exists():time.sleep(.01)
sys.exit(int(status))
'''


def until(predicate, message):
    deadline = time.monotonic()+8
    while time.monotonic()<deadline:
        if predicate():return
        time.sleep(.02)
    raise AssertionError(message)


class CursorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='proton-cursor-')
        self.root = Path(self.temp.name)
        self.runtime = self.root/'run';self.runtime.mkdir()
        (self.root/'hyprctl').write_text(FAKE);(self.root/'hyprctl').chmod(0o755)
        (self.root/'mode').write_text('2')
        self.env = dict(os.environ, PATH=str(self.root)+':'+os.environ['PATH'],
                        CURSOR_FIXTURE=str(self.root), XDG_RUNTIME_DIR=str(self.runtime),
                        HYPRLAND_INSTANCE_SIGNATURE='fixture-compositor', PYTHONDONTWRITEBYTECODE='1')
        self.processes = []
        self.log = (self.root/'output').open('w')

    def tearDown(self):
        for process in self.processes:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=5)
        until(self.released, 'Cursor guard did not release its lease')
        self.log.close();self.temp.cleanup()

    def released(self):
        p=self.runtime/'xetal-proton-cursor/fixture-compositor.users'
        if not p.exists():return True
        with p.open() as f:
            try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:return False
            return True

    def mode(self):
        try:return int((self.root/'mode').read_text())
        except ValueError:return -1  # A fixture write may be in flight.

    def launch(self, status=0, environment=None, command=None):
        index=len(self.processes);ready=self.root/f'ready-{index}';stop=self.root/f'stop-{index}'
        command=command or [sys.executable,'-c',PROGRAM,str(ready),str(stop),str(status),'space value','$(literal)']
        p=subprocess.Popen([sys.executable,'-B',str(HELPER),'--',*command],
                           env=environment or self.env,stdout=self.log,stderr=self.log,start_new_session=True)
        self.processes.append(p)
        return p,ready,stop

    def running(self, **kwargs):
        p,ready,stop=self.launch(**kwargs)
        until(ready.exists,'Wrapped program did not start')
        self.assertIsNone(p.poll())
        return p,ready,stop

    def finish(self,p,stop,status=0,mode=2):
        stop.touch();self.assertEqual(p.wait(timeout=5),status)
        until(lambda:self.mode()==mode,'Previous cursor mode was not restored')
        until(self.released,'Lease did not finish')

    def test_normal_exit_preserves_arguments_pid_status_and_restores_auto_mode(self):
        p,ready,stop=self.running(status=7)
        self.assertEqual(self.mode(),1)
        self.assertEqual(json.loads(ready.read_text()),{'pid':p.pid,'args':['space value','$(literal)']})
        self.finish(p,stop,status=7)

    def test_hardware_and_existing_software_modes_are_preserved(self):
        for initial in (0,1):
            with self.subTest(initial=initial):
                (self.root/'mode').write_text(str(initial))
                p,_,stop=self.running();self.assertEqual(self.mode(),1)
                self.finish(p,stop,mode=initial)

    def test_only_the_last_overlapping_launch_restores_the_original(self):
        first,_,stop_first=self.running();second,_,stop_second=self.running()
        stop_first.touch();self.assertEqual(first.wait(timeout=5),0)
        time.sleep(.15);self.assertEqual(self.mode(),1)
        self.finish(second,stop_second)
        self.assertEqual((self.root/'changes').read_text().splitlines(),['1','2'])

    def test_termination_and_force_stop_cannot_kill_the_restore_guard(self):
        for sig in (signal.SIGTERM,signal.SIGKILL):
            with self.subTest(signal=sig):
                p,_,_=self.running();self.assertEqual(self.mode(),1)
                os.killpg(p.pid,sig);self.assertEqual(p.wait(timeout=5),-sig)
                until(lambda:self.mode()==2,'Signal left the software cursor enabled')
                until(self.released,'Signalled launch kept its lease')

    def test_failed_exec_restores_before_next_launch(self):
        p,_,_=self.launch(command=[str(self.root/'missing-program')])
        self.assertEqual(p.wait(timeout=5),127)
        until(lambda:self.mode()==2 and self.released(),'Failed launch kept its cursor override')

    def test_manual_cursor_changes_are_not_undone(self):
        p,_,stop=self.running();(self.root/'mode').write_text('0')
        self.finish(p,stop,mode=0)

    def test_old_hyprland_api_and_transient_restore_failure(self):
        (self.root/'classic').touch()
        p,_,stop=self.running();(self.root/'fail-restore').write_text('1')
        self.finish(p,stop)

    def test_unavailable_ipc_does_not_block_launch(self):
        (self.root/'unavailable').touch()
        p,_,stop=self.running();self.assertEqual(self.mode(),2)
        self.finish(p,stop)

    def test_outside_hyprland_never_changes_cursor_mode(self):
        env=dict(self.env);env.pop('HYPRLAND_INSTANCE_SIGNATURE')
        p,_,stop=self.running(environment=env);self.assertEqual(self.mode(),2)
        self.finish(p,stop);self.assertFalse((self.root/'changes').exists())

    def test_recovers_a_legacy_helper_left_in_software_mode(self):
        directory=self.runtime/'xetal-proton-cursor';directory.mkdir()
        (directory/'fixture-compositor.users').write_text('0')
        (self.root/'mode').write_text('1')
        p,_,stop=self.running();self.finish(p,stop,mode=0)


if __name__=='__main__':unittest.main()
