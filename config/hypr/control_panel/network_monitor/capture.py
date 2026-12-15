"""Receive local Linux adapter traffic and stream bounded connection updates to the panel."""
from collections import OrderedDict
import ipaddress
import json
import os
import re
import select
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time

SNAP = 256
LIMIT = 1500
DEFAULT_REFRESH_MS = 500
PROTOCOLS = {1: 'ICMP', 6: 'TCP', 17: 'UDP', 41: 'IPv6', 47: 'GRE', 50: 'ESP', 51: 'AH', 58: 'ICMPv6', 132: 'SCTP'}


def packet(data, ethernet_type):
    """Decode only the network and transport headers present in this sample."""
    offset = 0
    while ethernet_type in (0x8100, 0x88a8) and len(data) >= offset + 4:
        ethernet_type = int.from_bytes(data[offset+2:offset+4], 'big')
        offset += 4
    data = data[offset:]
    if not data:
        return None
    fragmented = False
    if ethernet_type == 0x0800 and data[0] >> 4 == 4 and len(data) >= 20:
        start = (data[0] & 15) * 4
        if not 20 <= start <= len(data):
            return None
        source, dest = (socket.inet_ntop(socket.AF_INET, data[i:i+4]) for i in (12, 16))
        proto = data[9]
        fragmented = bool(int.from_bytes(data[6:8], 'big') & 0x1fff)
    elif ethernet_type == 0x86dd and data[0] >> 4 == 6 and len(data) >= 40:
        source, dest = (socket.inet_ntop(socket.AF_INET6, data[i:i+16]) for i in (8, 24))
        proto, start = data[6], 40
        while proto in (0, 43, 44, 51, 60) and not fragmented:
            if len(data) < start + 8:
                return None
            next_proto, units = data[start:start+2]
            if proto == 44:
                fragmented = bool(int.from_bytes(data[start+2:start+4], 'big') & 0xfff8)
                size = 8
            else:
                size = (units+2)*4 if proto == 51 else (units+1)*8
            proto, start = next_proto, start+size
            if start > len(data):
                return None
    else:
        return None
    sport = dport = flags = seq = 0
    if not fragmented:
        if proto in (6, 17, 132) and len(data) >= start+4:
            sport, dport = struct.unpack_from('!HH', data, start)
        if proto == 6 and len(data) >= start+14:
            flags = data[start+13]
            seq = int.from_bytes(data[start+4:start+8], 'big')
    traffic = ''
    if (ethernet_type == 0x86dd and not fragmented and proto == 58 and len(data) >= start+4
            and 133 <= data[start] <= 137 and data[start+1] == 0):
        traffic = 'ndp'
    return source, dest, sport, dport, PROTOCOLS.get(proto, str(proto)), flags, seq, traffic


def endpoint(value):
    host, _, port = value.rpartition(':')
    host = host.strip('[]').split('%')[0]
    if host.startswith('::ffff:'):
        address = ipaddress.ip_address(host)
        if address.ipv4_mapped:
            host = str(address.ipv4_mapped)
    return host, int(port) if port.isdecimal() else 0


def executable(pid, descriptors):
    """Pin the process while checking that it still holds one of the sampled socket inodes."""
    try:
        directory = os.open('/proc/'+pid, os.O_PATH | os.O_DIRECTORY)
    except OSError:
        return ''
    try:
        for fd, inode in descriptors:
            try:
                if os.readlink('fd/'+fd, dir_fd=directory) == 'socket:['+inode+']':
                    path = os.readlink('exe', dir_fd=directory)
                    return path if os.path.isabs(path) else ''
            except OSError:
                continue
        return ''
    finally:
        os.close(directory)


def processes(output):
    result = {}
    descriptors = {}
    for line in output.splitlines():
        columns = line.split(None, 6)
        if len(columns) < 7 or columns[0] not in ('tcp', 'udp'):
            continue
        owners = re.findall(r'\("(.*?)",pid=(\d+),fd=(\d+)\)', columns[6])
        if not owners:
            continue
        proto, state = columns[0].upper(), columns[1]
        local, port = endpoint(columns[4])
        remote, peer_port = endpoint(columns[5])
        if not peer_port and state not in ('LISTEN', 'UNCONN'):
            continue
        key = (proto, local, port, remote if peer_port else '', peer_port)
        inode = re.search(r'\bino:(\d+)\b', columns[6])
        for name, pid, fd in owners:
            result.setdefault(key, set()).add((name, pid))
            if inode:
                descriptors.setdefault(pid, set()).add((fd, inode[1]))
    # Read each executable once per socket snapshot. Never reuse a PID cache across snapshots.
    paths = {pid: executable(pid, fds) for pid, fds in descriptors.items()}
    return {key: [{'name': name or os.path.basename(paths.get(pid, '')), 'pid': pid, 'path': paths.get(pid, '')}
                  for name, pid in sorted(owners)] for key, owners in result.items()}


class ProcessIndex:
    def __init__(self):
        self.rows = {}
        self.wake = threading.Event()
        self.local_addresses = {'127.0.0.1', '::1', '255.255.255.255'}

    def refresh_addresses(self, ip):
        if not ip:
            return
        try:
            output = subprocess.check_output([ip, '-j', 'address', 'show'], stderr=subprocess.DEVNULL, timeout=2)
            addresses = {addr[key] for iface in json.loads(output) for addr in iface.get('addr_info', [])
                         for key in ('local', 'broadcast') if key in addr}
            self.local_addresses = addresses | {'127.0.0.1', '::1', '255.255.255.255'}
        except (OSError, ValueError, subprocess.SubprocessError):
            pass

    def refresh(self, stopped):
        binary = shutil.which('ss')
        if not binary:
            return
        ip = shutil.which('ip')
        next_addresses = 0
        while not stopped.is_set():
            self.wake.clear()
            if time.monotonic() >= next_addresses:
                self.refresh_addresses(ip)
                next_addresses = time.monotonic()+10
            try:
                res = subprocess.run([binary, '-HntaupeO'], capture_output=True, text=True,
                                     errors='replace', timeout=3, check=True)
                self.rows = processes(res.stdout)
            except (OSError, ValueError, subprocess.SubprocessError):
                pass
            if stopped.wait(.35):
                return
            self.wake.wait(.65)

    def find(self, protocol, local, port, remote, peer_port):
        rows = self.rows
        match = rows.get((protocol, local, port, remote, peer_port)) or rows.get((protocol, local, port, '', 0))
        if match:
            return match
        wildcard = rows.get((protocol, '::' if ':' in local else '0.0.0.0', port, '', 0)) or rows.get((protocol, '*', port, '', 0))
        if wildcard and (local in self.local_addresses or ipaddress.ip_address(local).is_multicast
                         or ipaddress.ip_address(local).is_loopback):
            return wildcard
        return []


def identify(flow, index):
    if flow['_identified'] or flow['protocol'] not in ('TCP', 'UDP'):
        return False
    owners = index.find(flow['protocol'], flow['local'], flow['lport'], flow['remote'], flow['rport'])
    if not owners:
        return False
    previous = flow['processes']
    if previous:
        # Enrich the original socket owners without assigning a reused port to an old connection.
        resolved = {p['pid']: p for p in owners if p['path']}
        owners = [resolved[p['pid']] if not p['path'] and p['pid'] in resolved
                  and (not p['name'] or p['name'] == resolved[p['pid']]['name']) else p for p in previous]
    if owners == previous:
        return False
    flow['processes'] = owners
    flow['app'] = ', '.join(sorted({p['name'] for p in owners if p['name']}))
    flow['pid'] = ', '.join(sorted({p['pid'] for p in owners}, key=int))
    flow['_identified'] = all(p['path'] for p in owners)
    return True


class Connections:
    def __init__(self, capacity=LIMIT):
        self.flows = OrderedDict()
        self.changed = {}
        self.sequence = 0
        self.capacity = capacity
        self.process_rows = None

    def observe(self, interface, outgoing, loopback, decoded, sample, size, stamp, index):
        src, dst, sport, dport, proto, flags, seq, traffic = decoded
        a, b = (src, sport), (dst, dport)
        if loopback:
            if outgoing:  # Linux delivers a second, identical receive copy on loopback.
                return
            key = (interface, proto, traffic, *sorted((a, b)))
        else:
            key = (interface, proto, traffic, a if outgoing else b, b if outgoing else a)
        flow = self.flows.get(key)
        syn = proto == 'TCP' and flags & 0x12 == 0x02
        if (flow is None or stamp-flow['last'] > (300000 if proto == 'TCP' else 120000)
                or (syn and (flow['_closed'] or flow['_syn'] not in (None, seq)))):
            if loopback:
                outgoing = not (proto == 'TCP' and flags & 0x12 == 0x12)
            local, peer = (a, b) if outgoing else (b, a)
            initiated_out = not outgoing if proto == 'TCP' and flags & 0x12 == 0x12 else outgoing
            self.sequence += 1
            flow = dict(id=self.sequence, adapter=interface, protocol=proto, local=local[0], lport=local[1],
                        remote=peer[0], rport=peer[1], direction='Local' if loopback else ('Out' if initiated_out else 'In'),
                        first=stamp, last=stamp, received=0, sent=0, packets=0, app='', pid='', processes=[],
                        traffic=traffic, _identified=False, _syn=None, _closed=False)
            self.flows[key] = flow
            if proto in ('TCP', 'UDP') and not identify(flow, index):
                index.wake.set()
            if len(self.flows) > self.capacity:
                _, evicted = self.flows.popitem(last=False)
                self.changed.pop(evicted['id'], None)
        if loopback:
            outgoing = (flow['local'], flow['lport']) == a
        if syn:
            flow['_syn'] = seq
        if flags & 5:
            flow['_closed'] = True
        flow['last'] = stamp
        flow['packets'] += 1
        flow['sent' if outgoing else 'received'] += size
        flow['tx' if outgoing else 'rx'] = {'hex': sample.hex(), 'size': size, 'time': stamp}
        self.flows.move_to_end(key)
        self.changed[flow['id']] = flow
        while len(self.changed) > self.capacity:
            self.changed.pop(next(iter(self.changed)))

    def update_owners(self, index):
        if self.process_rows is not index.rows:
            self.process_rows = index.rows
            now = time.time_ns()//1000000
            for f in reversed(self.flows.values()):
                if now-f['last'] > 5000:
                    break
                if identify(f, index):
                    self.changed[f['id']] = f

    def flush(self, index):
        self.update_owners(index)
        rows = []
        for f in self.changed.values():
            rows.append({k: v for k, v in f.items() if not k.startswith('_')})
        self.changed.clear()
        return rows


def emit(event):
    print(json.dumps(event, separators=(',', ':')), flush=True)


def refresh_seconds(milliseconds):
    if not 100 <= milliseconds <= 5000:
        raise ValueError('Refresh interval must be between 100 and 5000 ms.')
    return milliseconds / 1000


def capture(interface, snap=SNAP, refresh_ms=None):
    if interface and interface not in {name for idx, name in socket.if_nameindex()}:
        raise ValueError('This adapter is no longer available.')
    if snap not in (SNAP, 1536, 65575):
        raise ValueError('Unsupported packet sample size.')
    interval = refresh_seconds(DEFAULT_REFRESH_MS if refresh_ms is None else refresh_ms)
    index = ProcessIndex()
    stopped = threading.Event()
    # Limit the worst-case memory cost of retaining both directions as hex.
    capacity = min(LIMIT, 32*1024*1024//(4*snap))
    flows = Connections(capacity)
    buffer = bytearray(snap)
    # A cooked, receive-only socket keeps link types uniform across wired, wireless, tunnels and bridges.
    with socket.socket(socket.AF_PACKET, socket.SOCK_DGRAM, socket.htons(3)) as sock:
        if interface:
            sock.bind((interface, 3))
        sock.setblocking(False)
        threading.Thread(target=index.refresh, args=(stopped,), daemon=True).start()
        emit({'ready': True, 'capacity': capacity})
        last_flush = time.monotonic()
        pending_input = b''
        stopping = False
        dropped = 0
        try:
            while not stopping:
                # Continue sampling short-lived socket owners even with a slow display interval.
                wait = max(0, min(.5, last_flush + interval - time.monotonic()))
                ready, _, _ = select.select([sys.stdin, sock], [], [], wait)
                if sys.stdin in ready:
                    # The panel sends newline-terminated intervals. EOF stops the capture.
                    # Existing callers without a refresh argument stop on any input.
                    chunk = os.read(sys.stdin.fileno(), 4096) if refresh_ms is not None else b''
                    stopping = not chunk
                    if chunk:
                        commands = (pending_input + chunk).split(b'\n')
                        pending_input = commands.pop()
                        if len(pending_input) > 16:
                            raise ValueError('Invalid refresh interval.')
                        for command in commands:
                            if command in (b'', b'stop'):
                                stopping = True
                                break
                            interval = refresh_seconds(int(command))
                if sock in ready:
                    for _ in range(128):
                        try:
                            size, addr = sock.recvfrom_into(buffer, snap, socket.MSG_TRUNC)
                        except BlockingIOError:
                            break
                        name, ether, kind, hardware = addr[:4]
                        if kind == 3:  # PACKET_OTHERHOST
                            continue
                        data = bytes(buffer[:min(size, snap)])
                        decoded = packet(data, ether)
                        if decoded:
                            flows.observe(name, kind == 4, hardware == 772, decoded, data, size,
                                          time.time_ns()//1000000, index)
                if stopping or time.monotonic() >= last_flush + interval:
                    rows = flows.flush(index)
                    # Linux resets these per-socket counters on read.
                    dropped += struct.unpack('II', sock.getsockopt(263, 6, 8))[1]
                    batch = min(64, max(1, 512*1024//(4*snap)))
                    for start in range(0, len(rows), batch):
                        emit({'rows': rows[start:start+batch], 'seen': flows.sequence, 'dropped': dropped})
                    if not rows:
                        emit({'seen': flows.sequence, 'dropped': dropped})
                    last_flush = time.monotonic()
                else:
                    flows.update_owners(index)
        finally:
            stopped.set()


if __name__ == '__main__':
    os.environ['PATH'] = '/usr/sbin:/usr/bin:/sbin:/bin'
    os.environ['LC_ALL'] = 'C'
    try:
        capture(sys.argv[1], int(sys.argv[2]) if len(sys.argv)>2 else SNAP,
                int(sys.argv[3]) if len(sys.argv)>3 else None)
    except BrokenPipeError:
        pass
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
