"""Read proportional RAM for this login's UI processes, without probing contents."""
import argparse
import json
import os
from pathlib import Path
import socket
import struct

from ram_cache import APPS, ROOT, TOOLS, socket_name


def proportional_bytes(text):
    for line in text.splitlines():
        fields = line.split()
        if len(fields) == 3 and fields[0] == 'Pss:' and fields[2] == 'kB':
            return max(0, int(fields[1])) * 1024
    raise ValueError('PSS is unavailable')


def snapshot(root=ROOT, *, proc=Path('/proc'), environment=None):
    environment = os.environ if environment is None else environment
    signature = environment.get('HYPRLAND_INSTANCE_SIGNATURE', '')
    runtime = environment.get('XDG_RUNTIME_DIR', '')
    groups = {name: set() for name in APPS}
    if not signature or '/' in signature or not runtime:
        return {name: {'bytes': 0, 'processes': 0} for name in groups}
    instance = Path(runtime)/'hypr'/signature
    for name in TOOLS:
        endpoint = socket_name(name, root)
        if not endpoint: continue
        try:
            with socket.socket(socket.AF_UNIX) as peer:
                peer.settimeout(.05)
                peer.connect(str(instance/endpoint))
                pid, uid, _ = struct.unpack('3i', peer.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
                if uid == os.getuid(): groups[name].add(pid)
        except OSError:
            pass
    # Files can have uncached windows alongside its required folder service.
    # Clipboard's collector/keeper are children of its always-running owner.
    parents = {}
    for entry in proc.iterdir():
        if not entry.name.isdigit(): continue
        try:
            if entry.stat().st_uid != os.getuid(): continue
            env = (entry/'environ').read_bytes().split(b'\0')
            if ('HYPRLAND_INSTANCE_SIGNATURE='+signature).encode() not in env: continue
            command = (entry/'cmdline').read_bytes().split(b'\0')
            pid = int(entry.name)
            if str(Path(root)/'file_manager/.build/xetal-files').encode() in command:
                groups['files'].add(pid)
            for line in (entry/'status').read_text().splitlines():
                if line.startswith('PPid:'): parents[pid] = int(line.split()[1]); break
        except (OSError, ValueError):
            continue
    while True:
        children = {pid for pid, parent in parents.items() if parent in groups['clipboard']}
        if children <= groups['clipboard']: break
        groups['clipboard'].update(children)
    result = {}
    for name, pids in groups.items():
        total, counted, unavailable = 0, 0, False
        for pid in pids:
            try:
                total += proportional_bytes((proc/str(pid)/'smaps_rollup').read_text())
                counted += 1
            except FileNotFoundError:
                pass  # The window exited during the sample.
            except (OSError, ValueError):
                unavailable = True
        result[name] = {'bytes': None if unavailable else total, 'processes': counted}
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args()
    print(json.dumps(snapshot(args.root)))
