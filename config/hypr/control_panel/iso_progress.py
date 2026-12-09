"""Measured ISO Burner steps shared by the desktop preparer and privileged writer."""
from collections import deque
import re
import subprocess
import time

from ventoy import ENV

EXTRACT = 'Extracting files'
CONVERT = 'Converting the Windows image'
SPLIT = 'Splitting the Windows image'
BUILD = 'Building the bootable filesystem'
CHECK = 'Checking the source image…'
WRITE = 'Writing the image…'
SYNC = 'Synchronizing the destination…'
VERIFY = 'Verifying the written data…'
GRUB = 'Adding the verified installer to GRUB…'
VENTOY = 'Preparing the bootable USB with Ventoy…'
PARTITION = 'Creating the recovery partition…'


class Step:
    def __init__(self, name, report):
        self.name = name
        self.report = report
        self.started = False
        self.last_sent = 0.
        self.measurement = {}

    def send(self, **fields):
        if self.report:
            self.report({'step': self.name, **fields})

    def log(self, line):
        if self.report:
            self.report({'log': line[:600]})

    def start(self):
        if not self.started:
            self.started = True
            self.send(state='running')
        return self

    def update(self, done, total, unit='bytes'):
        if not self.report or total <= 0 or not 0 <= done <= total:
            return
        self.start()
        if done < self.measurement.get('done', 0):
            return
        self.measurement = {'done': done, 'total': total, 'unit': unit}
        now = time.monotonic()
        # The last byte still needs its flush, tool exit or checksum comparison.
        if done < total and now - self.last_sent >= .2:
            self.send(**self.measurement)
            self.last_sent = now

    def complete(self):
        self.start()
        if self.measurement:
            self.measurement['done'] = self.measurement['total']
        self.send(state='complete', **self.measurement)

    def __enter__(self):
        return self.start()

    def __exit__(self, exc_type, _exc, _tb):
        if exc_type is None:
            self.complete()


class ToolError(RuntimeError):
    def __init__(self, code, detail):
        super().__init__(detail)
        self.code = code


def run_tool(args, line_received, *, stdin=subprocess.DEVNULL, fds=()):
    """Stream LF, CR and terminal-style tool output; keep diagnostics bounded."""
    tail = deque(maxlen=12)

    def deliver(raw):
        line = raw.decode(errors='replace').strip()
        if line:
            tail.append(line[-512:])
            line_received(line)

    with subprocess.Popen(args, stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          pass_fds=fds, env=ENV) as child:
        pending = b''
        while chunk := child.stdout.read1(16384):
            lines = re.split(rb'[\r\n\x08]+', pending + chunk)
            pending = lines.pop()[-4096:]
            for line in lines:
                deliver(line)
        deliver(pending)
        if code := child.wait():
            raise ToolError(code, '\n'.join(tail)[-1800:] or f'{args[0]} exited with code {code}.')


def tool_percent(step, line):
    # 7-Zip prefixes its display with the percentage. wimlib prints its own
    # percentage in parentheses; its human-readable GiB figures are rounded.
    match = re.match(r'^(\d{1,3})%(?:\s|$)', line) or re.match(
        r'^(?:Archiving file data|Splitting WIM):.*?\((\d{1,3})%\)', line)
    if match:
        step.update(int(match[1]), 100, 'percent')
    elif line.startswith(('Using ', 'Finished splitting ', '[WARNING]')):
        step.log(line)
