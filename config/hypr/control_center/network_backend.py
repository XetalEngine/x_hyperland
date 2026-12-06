"""NetworkManager snapshots and adapter-scoped commands; never read secrets."""
import os
import subprocess

from quick_panel.network_status import fields

KINDS = {'ethernet': 'Ethernet', 'wifi': 'Wi-Fi', 'bridge': 'Network bridge',
         'bond': 'Bond', 'tun': 'VPN / tunnel', 'wireguard': 'WireGuard',
         'loopback': 'Loopback', 'wifi-p2p': 'Wi-Fi Direct', 'vlan': 'VLAN',
         'bt': 'Bluetooth', 'gsm': 'Mobile broadband'}
SYSTEM_TYPES = {'loopback', 'wifi-p2p'}

DETAIL_NAMES = {'DEVICE':'Device', 'TYPE':'Adapter type', 'VENDOR':'Manufacturer', 'PRODUCT':'Model',
    'DRIVER':'Driver', 'DRIVER-VERSION':'Driver version', 'FIRMWARE-VERSION':'Firmware version',
    'HWADDR':'MAC address', 'MTU':'MTU', 'STATE':'Status', 'REASON':'Status reason',
    'CONNECTION':'Connection', 'CON-UUID':'Connection ID', 'DEFAULT':'Default connection',
    'ADDRESS':'Address', 'GATEWAY':'Gateway', 'DNS':'DNS server', 'DOMAIN':'Domain', 'ROUTE':'Route',
    'IP-IFACE':'IP interface', 'NM-MANAGED':'Managed by NetworkManager', 'AUTOCONNECT':'Connect automatically',
    'FIRMWARE-MISSING':'Firmware missing', 'NM-PLUGIN-MISSING':'NetworkManager plugin missing',
    'IP4-CONNECTIVITY':'IPv4 connectivity', 'IP6-CONNECTIVITY':'IPv6 connectivity'}


def parse_details(output):
    groups = {}
    for line in output.splitlines():
        row = fields(line)
        if len(row) != 2 or '.' not in row[0]:
            continue
        key, value = row
        group, name = key.split('.', 1)
        field, _, number = name.partition('[')
        label = DETAIL_NAMES.get(field, field.replace('-', ' ').capitalize())
        if number: label += ' '+number.rstrip(']')
        groups.setdefault({'GENERAL':'Adapter', 'IP4':'IPv4', 'IP6':'IPv6'}.get(group, group), []).append(
            (label, value if value and value != '--' else '—', key))
    return groups


def run(arguments, timeout=8):
    result = subprocess.run(['nmcli', '--colors', 'no', *arguments],
                            capture_output=True, text=True, timeout=timeout,
                            env={**os.environ, 'LC_ALL': 'C', 'NO_COLOR': '1'})
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout or 'NetworkManager did not complete the request.').strip())
    return result.stdout.strip()


def snapshot():
    devices = run(['-t', '-f', 'DEVICE,TYPE,STATE,CONNECTION', 'device', 'status'])
    profiles = run(['-t', '-f', 'NAME,UUID,TYPE,DEVICE', 'connection', 'show'])
    radio = run(['radio', 'wifi']) == 'enabled'
    connectivity = run(['-g', 'CONNECTIVITY', 'general'])
    networks, warning = '', ''
    if any(len(parts := fields(line)) == 4 and parts[1] == 'wifi' for line in devices.splitlines()):
        try:
            networks = run(['-t', '-f', 'IN-USE,BSSID,SSID,SIGNAL,SECURITY,DEVICE',
                            'device', 'wifi', 'list', '--rescan', 'no'])
        except RuntimeError as error:
            warning = str(error)
    return parse(devices, profiles, radio, connectivity, networks, warning)


def parse(devices, profiles, radio, connectivity, networks, warning=''):
    active = {}
    for line in profiles.splitlines():
        row = fields(line)
        if len(row) == 4 and row[3] not in ('', '--'):
            active[(row[3], row[0])] = row[1]
    adapters = []
    for line in devices.splitlines():
        row = fields(line)
        if len(row) != 4:
            continue
        device, kind, state, connection = row
        connected = state.startswith('connected')
        changing = state.startswith(('connecting', 'disconnecting'))
        usable = kind not in SYSTEM_TYPES and state != 'unmanaged'
        status = ('Connected' if connected else 'Connecting…' if state.startswith('connecting')
                  else 'Disconnecting…' if changing else 'Unmanaged' if state == 'unmanaged'
                  else 'Wi-Fi off' if kind == 'wifi' and not radio
                  else 'Unavailable' if state == 'unavailable' else 'Disconnected')
        adapters.append(dict(device=device, kind=kind, title=KINDS.get(kind, kind.title()),
                             state=state, status=status, connected=connected, changing=changing,
                             connection='' if connection == '--' else connection,
                             uuid=active.get((device, connection), ''),
                             can_connect=usable and not connected and not changing and state != 'unavailable',
                             can_disconnect=usable and (connected or changing), system=kind in SYSTEM_TYPES))
    adapters.sort(key=lambda d: (d['system'], {'ethernet': 0, 'wifi': 1}.get(d['kind'], 2), d['device']))
    access_points = []
    for line in networks.splitlines():
        row = fields(line)
        if len(row) == 6:
            used, bssid, ssid, signal, security, device = row
            access_points.append(dict(key=(device, bssid), connected=used == '*', ssid=ssid,
                                      bssid=bssid, signal=signal, security=security or 'Open', device=device))
    return dict(adapters=adapters, networks=access_points, radio=radio,
                connectivity=connectivity, warning=warning)


def adapter_command(adapter, connect):
    if not adapter['can_connect' if connect else 'can_disconnect']:
        raise ValueError('This adapter cannot '+('connect' if connect else 'disconnect')+' in its current state.')
    return ['--wait', '45' if connect else '15', 'device',
            'connect' if connect else 'disconnect', adapter['device']]


def wifi_command(network):
    if not network['ssid']:
        raise ValueError('Use Saved connections / VPN to configure a hidden network.')
    # A BSSID and interface distinguish repeated SSIDs and multiple Wi-Fi cards.
    return ['--wait', '45', 'device', 'wifi', 'connect', network['bssid'], 'ifname', network['device']]


def needs_password(error):
    return any(word in str(error).lower() for word in ('secrets were required', 'secrets required',
                                                      'no secrets', 'password', 'secrets, but'))
