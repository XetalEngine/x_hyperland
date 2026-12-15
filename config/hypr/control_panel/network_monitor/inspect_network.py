"""On-demand IP registration lookup and confirmed kernel drop records."""
import ipaddress
import json
import os
import re
import select
import socket
import subprocess
import sys
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def read_json(url):
    req = Request(url, headers={'User-Agent': 'Hyper-Fusion-Network-Monitor', 'Accept': 'application/rdap+json, application/json'})
    with urlopen(req, timeout=7) as response:
        if urlsplit(response.geturl()).scheme != 'https':
            raise ValueError('The registry did not use HTTPS.')
        data = response.read(1024*1024+1)
    if len(data) > 1024*1024:
        raise ValueError('The registry response was too large.')
    return json.loads(data)


def lookup(value):
    address = ipaddress.ip_address(value)
    mapped = getattr(address, 'ipv4_mapped', None)
    if mapped:
        address = mapped
    if not address.is_global or address.is_multicast:
        return {'local': True, 'network': 'Local or reserved address'}
    host = ''
    verified = False
    try:
        host = socket.gethostbyaddr(str(address))[0].rstrip('.').lower()
        if len(host)>253 or '.' not in host or not re.fullmatch(r'[a-z0-9.-]+',host):
            host = ''
        if host:
            answers = socket.getaddrinfo(host+'.', None, 0, socket.SOCK_STREAM)
            verified = any(ipaddress.ip_address(answer[4][0])==address for answer in answers)
    except OSError:
        pass
    bootstrap = read_json(f'https://data.iana.org/rdap/ipv{address.version}.json')
    matches = []
    for networks, urls in bootstrap['services']:
        for prefix in networks:
            network = ipaddress.ip_network(prefix)
            if address in network:
                matches.extend((network.prefixlen, url.rstrip('/')) for url in urls if url.startswith('https://'))
    if not matches:
        raise ValueError('No registry was listed for this address.')
    base = max(matches)[1]
    data = read_json(f'{base}/ip/{address}')
    owner = ''
    for entity in data.get('entities', []):
        if 'registrant' in entity.get('roles', []):
            card = entity.get('vcardArray') or [None, []]
            for field in card[1]:
                if len(field) >= 4 and field[0] in ('fn', 'org') and isinstance(field[3], str):
                    owner = field[3][:240]
                    break
            if owner:
                break
    return {'network': str(data.get('name') or data.get('handle') or 'Unknown')[:240], 'owner': owner, 'host':host, 'verified':verified,
            'range': f"{data.get('startAddress', '')} – {data.get('endAddress', '')}", 'registry': urlsplit(base).hostname}


def blocked_record(entry):
    message = entry.get('MESSAGE')
    if entry.get('_TRANSPORT') != 'kernel' or not isinstance(message, str):
        return None
    prefix, _, rest = message.partition(' ')
    if prefix not in ('HFMON_IN', 'HFMON_OUT'):
        return None
    values = dict(re.findall(r'\b(IN|OUT|SRC|DST|PROTO|SPT|DPT)=([^\s]*)', rest))
    if not values.get('SRC') or not values.get('DST'):
        return None
    return dict(time=int(entry.get('__REALTIME_TIMESTAMP', 0))//1000, direction='In' if prefix == 'HFMON_IN' else 'Out',
                adapter=values.get('IN' if prefix == 'HFMON_IN' else 'OUT', ''), source=values['SRC'], dest=values['DST'],
                sport=values.get('SPT',''), dport=values.get('DPT',''), protocol=values.get('PROTO',''))


def follow_log():
    cmd = ['journalctl', '--system', '--no-pager', '-n', '250', '-f', '-o', 'json',
           '--grep=^HFMON_(IN|OUT) ', '_TRANSPORT=kernel']
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=None, stdin=subprocess.DEVNULL) as process:
        print(json.dumps({'ready': True}), flush=True)
        buf = b''
        try:
            while True:
                ready, _, _ = select.select([process.stdout, sys.stdin], [], [])
                if sys.stdin in ready:
                    return
                chunk = os.read(process.stdout.fileno(), 65536)
                if not chunk:
                    if process.wait():
                        raise ValueError('The system firewall journal could not be read.')
                    return
                buf += chunk
                lines = buf.split(b'\n')
                buf = lines.pop()
                for line in lines:
                    record = blocked_record(json.loads(line))
                    if record:
                        print(json.dumps(record), flush=True)
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait()


if __name__ == '__main__':
    os.environ.update(PATH='/usr/sbin:/usr/bin:/sbin:/bin', LC_ALL='C')
    try:
        if sys.argv[1] == 'owner':
            print(json.dumps(lookup(sys.argv[2])))
        elif sys.argv[1] == 'log':
            follow_log()
    except BrokenPipeError:
        pass
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
