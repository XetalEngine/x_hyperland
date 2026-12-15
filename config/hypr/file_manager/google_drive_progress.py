"""Stream upload progress from the signed-in mount's private rclone socket."""
import http.client
import json
import os
import socket
import sys
import time


class MountConnection(http.client.HTTPConnection):
    def __init__(self, path):
        super().__init__('localhost', timeout=2)
        self.path = path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)

    def read_stats(self, method):
        self.request('POST', '/' + method, b'{}', {'Content-Type': 'application/json'})
        response = self.getresponse()
        if response.status != 200:
            raise OSError('Drive status unavailable')
        return json.loads(response.read())


class UploadProgress:
    def __init__(self):
        self.history = None
        self.pending = {}
        self.samples = {}
        self.settled = {}
        self.unconfirmed = {}
        self.last = {}
        self.notice_until = 0

    def snapshot(self, vfs, queue, active, history, now):
        remote = vfs['fs']
        cache = vfs['diskCache']
        transfers = {row['name']: row for row in active if row.get('dstFs') == remote}
        rows = []
        samples = {}
        for entry in sorted(queue, key=lambda item: item['id']):
            name = entry['name']
            transfer = transfers.get(name, {}) if entry['uploading'] else {}
            sent = max(0, transfer.get('bytes', 0))
            size = transfer.get('size', entry['size'])
            speed = max(0, int(transfer.get('speedAvg') or 0))
            if transfer:
                attempt = (entry['id'], entry['tries'])
                previous = self.samples.get(attempt)
                if not speed and previous:
                    when, last_bytes, last_speed = previous
                    if now > when and sent >= last_bytes:
                        rate = (sent-last_bytes)/(now-when)
                        speed = int((rate+last_speed)/2 if last_speed else rate)
                samples[attempt] = (now, sent, speed)
            if entry['uploading']:
                state = 'finalizing' if transfer and size >= 0 and sent >= size else 'uploading'
            else:
                state = 'retrying' if entry['tries'] else 'waiting'
            rows.append({'name': name, 'state': state, 'bytes': sent, 'size': size, 'speed': speed})

        # The queue can empty before the next poll. Only the mount's completed
        # upload records confirm delivery. Reads and rename/check records also
        # appear in the accounting history and must not announce an upload.
        records = [item for item in history if item.get('dstFs') == remote and
                   item.get('what') == 'transferring' and not item.get('checked')]
        keys = set()
        finished = set()
        for item in records:
            name = item['name']
            key = (name, item['started_at'], item['completed_at'])
            keys.add(key)
            if self.history is not None and key in self.history:
                continue
            if self.history is not None:
                finished.add(name)
                self.notice_until = now + (12 if item.get('error') else 6)
            error = item.get('error') or ''
            state = 'complete'
            if error:
                state = 'canceled' if 'context canceled' in error.casefold() else 'failed'
            self.last = {'name': name, 'state': state,
                         'bytes': max(0, item['bytes']), 'size': item['size']}
        pending = {entry['name']: (entry['id'], entry['tries']) for entry in queue}
        for name in self.pending.keys() - pending.keys() - finished:
            if self.settled.get(name) != self.pending[name]:
                self.unconfirmed.setdefault(name, now)
        # The queue and history come from separate requests. A file can finish
        # between the two and still appear in this poll's queue.
        self.settled = {name: attempt for name, attempt in pending.items()
                        if name in finished or self.settled.get(name) == attempt}
        for name in pending.keys() | finished:
            self.unconfirmed.pop(name, None)
        for name, since in list(self.unconfirmed.items()):
            if now - since >= 3:
                del self.unconfirmed[name]
                self.last = {'name': name, 'state': 'unconfirmed'}
                self.notice_until = now + 10
        self.pending = pending
        self.samples = samples
        self.history = keys
        return {'available': True, 'rows': rows, 'last': self.last, 'recent': now < self.notice_until,
                'confirming': next(iter(self.unconfirmed), ''), 'outOfSpace': bool(cache.get('outOfSpace')),
                'errors': bool(cache.get('erroredFiles'))}


def watch(path):
    progress = UploadProgress()
    connection = MountConnection(path)
    previous = None
    mount_id = None
    while True:
        try:
            inode = os.stat(path)
            identity = (inode.st_dev, inode.st_ino)
            if identity != mount_id:
                connection.close()
                progress = UploadProgress()
                mount_id = identity
            vfs = connection.read_stats('vfs/stats')
            queue = connection.read_stats('vfs/queue')['queue'] or []
            active = (connection.read_stats('core/stats').get('transferring') or []) if any(row['uploading'] for row in queue) else []
            history = connection.read_stats('core/transferred')['transferred'] or []
            result = progress.snapshot(vfs, queue, active, history, time.monotonic())
        except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError):
            connection.close()
            result = {'available': False, 'interrupted': bool(progress.pending or progress.unconfirmed)}
        if result != previous:
            print(json.dumps(result, ensure_ascii=True, separators=(',', ':')), flush=True)
            previous = result
        time.sleep(.5 if progress.pending or progress.unconfirmed else 1)


if __name__ == '__main__':
    try:
        watch(sys.argv[1])
    except BrokenPipeError:
        pass
