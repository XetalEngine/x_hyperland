"""Exercise the actual Waybar stream and socket controller with synthetic recording state."""
import json
import multiprocessing
import os
from pathlib import Path
import select
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recording import backend, service


class FixtureRecorder:
    def __init__(self): self.state = {'phase': 'idle'}

    @property
    def busy(self): return self.state['phase'] == 'recording'

    def start(self, monitor, settings):
        self.state = dict(phase='recording', monitor=monitor, started=time.time()-65, fps=64, audio='off')

    def stop(self, reason=None):
        self.state = dict(phase='error', error=reason) if reason else {'phase': 'saved'}

    def tick(self): pass
    def shutdown(self): pass


def serve_fixture():
    with patch.object(backend, 'Recorder', FixtureRecorder), patch.object(backend, 'load', return_value=({}, '')):
        service.serve()


class BarStreamTests(unittest.TestCase):
    def setUp(self):
        runtime = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, XDG_RUNTIME_DIR=runtime, HYPRLAND_INSTANCE_SIGNATURE='stream-test'))
        self.instance = Path(runtime)/'hypr/stream-test'
        self.instance.mkdir(parents=True)
        compositor = self.enterContext(socket.socket(socket.AF_UNIX))
        compositor.bind(str(self.instance/'.socket2.sock'))
        compositor.listen(1)
        compositor.settimeout(5)
        self.server = multiprocessing.get_context('spawn').Process(target=serve_fixture)
        self.server.start()
        self.addCleanup(self.stop_server)
        self.events = self.enterContext(compositor.accept()[0])
        deadline = time.monotonic()+3
        while not (self.instance/'recorder.sock').is_socket() and time.monotonic() < deadline:
            time.sleep(.01)
        self.assertTrue((self.instance/'recorder.sock').is_socket())

    def stop_server(self):
        if self.server.is_alive():
            self.server.terminate()
        self.server.join(5)

    def reader(self):
        process = subprocess.Popen([sys.executable, service.__file__, '--watch-bar'],
                                   stdout=subprocess.PIPE, bufsize=0)
        def close():
            if process.poll() is None: process.terminate()
            process.wait(timeout=5)
            process.stdout.close()
        self.addCleanup(close)
        return process

    def frame(self, reader):
        self.assertTrue(select.select([reader.stdout], [], [], 3)[0], 'Missing indicator update')
        return json.loads(reader.stdout.readline())

    def test_three_bars_idle_clock_hotplug_and_session_exit(self):
        bars = [self.reader() for _ in range(3)]
        for bar in bars:
            self.assertEqual(self.frame(bar)['text'], '')
        self.assertFalse(select.select([bar.stdout for bar in bars], [], [], 1.2)[0], 'Idle or duplicate frames')
        for bar in bars:
            self.assertEqual(Path(f'/proc/{bar.pid}/exe').resolve().name, 'cat')
        self.assertEqual(service.request('status')['phase'], 'idle')
        service.request('toggle', monitor='center')
        for bar in bars:
            state = self.frame(bar)
            self.assertEqual(state['class'], 'recording')
            self.assertIn('center', state['tooltip'])
            self.assertIn('REC 01:05', state['text'])
        bars[0].terminate()
        bars[0].wait(timeout=3)
        self.assertIn('REC 01:06', self.frame(bars[1])['text'])
        self.assertIn('REC 01:06', self.frame(bars[2])['text'])
        late = self.reader()
        self.assertEqual(self.frame(late)['class'], 'recording')
        service.request('stop')
        for bar in (bars[1], bars[2], late):
            self.assertEqual(self.frame(bar)['class'], 'saved')
        service.request('toggle', monitor='center')
        self.assertEqual(self.frame(late)['class'], 'recording')
        self.events.sendall(b'monitorremoved>>center\n')
        self.assertIn('disconnected', self.frame(late)['tooltip'])
        self.events.close()
        self.server.join(4)
        self.assertEqual(self.server.exitcode, 0)
        self.assertEqual(late.wait(timeout=3), 0)
        self.assertFalse((self.instance/'recorder.sock').exists())
