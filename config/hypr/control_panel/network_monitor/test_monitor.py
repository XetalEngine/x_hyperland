"""Network Monitor checks. All kernel tests run in disposable user/network namespaces."""
from contextlib import ExitStack
import ipaddress
import json
import os
from pathlib import Path
import random
import select
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import capture
import firewall
import inspect_network as inspect_net

HERE = Path(__file__).resolve().parent


def rule(target, direction):
    return {'version': 1, 'rules': [{'target': target, 'direction': direction}]}


class MonitorTests(unittest.TestCase):
    def test_packets_and_directions(self):
        ip = bytes.fromhex('450000280000000040060000c0000201c6336402')
        tcp = struct.pack('!HHI', 50000, 443, 123)+b'\x00'*4+b'\x50\x02'+b'\x00'*6
        raw = ip+tcp
        outgoing = capture.packet(raw,0x800)
        self.assertEqual(outgoing, ('192.0.2.1','198.51.100.2',50000,443,'TCP',2,123,''))
        incoming = (outgoing[1],outgoing[0],443,50000,'TCP',18,222,'')
        proc = capture.ProcessIndex()
        proc.rows = capture.processes('tcp ESTAB 0 0 192.0.2.1:50000 198.51.100.2:443 users:(("browser",pid=34,fd=5))')
        flows = capture.Connections()
        flows.observe('eth0',True,False,outgoing,raw,40,1000,proc)
        flows.observe('eth0',False,False,incoming,b'example',50,1010,proc)
        [flow] = flows.flush(proc)
        self.assertEqual((flow['packets'],flow['direction'],flow['sent'],flow['received'],flow['app'],flow['pid']), (2,'Out',40,50,'browser','34'))
        self.assertEqual(flow['tx']['hex'],raw.hex())
        self.assertEqual(flow['rx']['size'],50)
        flows.observe('eth0',True,False,(*outgoing[:6],124,''),raw,40,1020,proc)
        self.assertNotEqual(flows.flush(proc)[0]['id'],flow['id'])
        ip6=bytes.fromhex('6000000000100040')+ipaddress.IPv6Address('2001:db8::1').packed+ipaddress.IPv6Address('2001:db8::2').packed
        udp=struct.pack('!HHHH',3000,53,8,0)
        pkt=capture.packet(ip6+b'\x11\x00'+b'\0'*6+udp,0x86dd)
        self.assertEqual(pkt[:5],('2001:db8::1','2001:db8::2',3000,53,'UDP'))
        self.assertIsNone(capture.packet(ip6+b'\x11\xff'+b'\0'*6,0x86dd))
        self.assertEqual(capture.packet(b'\x00\x01\x08\x00'+raw,0x8100),outgoing)
        for size in range(80):
            data=random.Random(size).randbytes(size)
            for typ in (0x800,0x86dd,0x8100): capture.packet(data,typ)

    def test_verified_executable_survives_socket_close_and_shared_owners(self):
        index = capture.ProcessIndex()
        with socket.socket(type=socket.SOCK_DGRAM) as s:
            s.bind(('127.0.0.1', 0))
            port = s.getsockname()[1]
            pid, fd, inode = os.getpid(), s.fileno(), os.fstat(s.fileno()).st_ino
            row = f'udp UNCONN 0 0 0.0.0.0:{port} 0.0.0.0:* users:(("A helper",pid={pid},fd={fd}),("Other",pid=0,fd=4)) ino:'
            index.rows = capture.processes(row + str(inode+1))
            flows = capture.Connections()
            packet = ('127.0.0.1','192.0.2.50',port,53,'UDP',0,0,'')
            flows.observe('lo',True,False,packet,b'',8,time.time_ns()//1000000,index)
            self.assertFalse(any(p['path'] for p in flows.flush(index)[0]['processes']))
            index.rows = capture.processes(row + str(inode))
            self.assertEqual(index.find('UDP','192.0.2.28',port,'192.0.2.50',53),[])
            owners = flows.flush(index)[0]['processes']
            self.assertEqual({p['name']:p['path'] for p in owners},
                             {'A helper':os.readlink('/proc/self/exe'),'Other':''})
        index.rows = capture.processes(row + str(inode))
        flows.observe('lo',True,False,packet,b'',8,time.time_ns()//1000000,index)
        self.assertEqual(flows.flush(index)[0]['processes'],owners)

    def test_ipv6_neighbor_discovery_keeps_separate_from_echo(self):
        header = bytes.fromhex('6000000000183aff') + socket.inet_pton(socket.AF_INET6,'fe80::2') + socket.inet_pton(socket.AF_INET6,'fe80::1')
        index, flows = capture.ProcessIndex(), capture.Connections()
        for kind in (135,136,128):
            raw = header + bytes([kind,0]) + bytes(22)
            decoded = capture.packet(raw,0x86dd)
            flows.observe('br0',False,False,decoded,raw,len(raw),time.time_ns()//1000000,index)
        control, echo = flows.flush(index)
        self.assertEqual((control['traffic'],control['packets'],control['processes']),('ndp',2,[]))
        self.assertEqual((echo['traffic'],echo['packets']),('',1))

    def test_domain_rules_validate_and_keep_good_addresses(self):
        self.assertEqual(firewall.target_name(' WWW.Example.COM. '),'www.example.com')
        self.assertEqual(firewall.target_name('2001:0db8::f'),'2001:db8::f')
        for name in ('x; flush ruleset','*.example.com','1.2.3.400','1.2.3.4/24','https://example.com','fe80::1%eth0','a..b',None):
            with self.subTest(name=name), self.assertRaises(ValueError): firewall.target_name(name)
        request=rule('example.com','in');request['rules'] += rule('Example.com','out')['rules']
        self.assertEqual(firewall.entries(request),{'example.com':'both'})
        with patch.object(socket,'getaddrinfo',side_effect=socket.gaierror(socket.EAI_AGAIN,'temporary')):
            self.assertEqual(firewall.resolve('example.com',['203.0.113.2']),['203.0.113.2'])
            with self.assertRaises(ValueError): firewall.resolve('example.com',[])
        with patch.object(socket,'getaddrinfo',side_effect=[[(None,None,None,'',('203.0.113.3',0))],socket.gaierror(socket.EAI_NONAME,'no v6')]):
            self.assertEqual(firewall.resolve('example.com',['203.0.113.2']),['203.0.113.3'])

    def test_transaction_recovery_deletion_and_import(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(firewall,'DIRECTORY',Path(tmp)), patch.object(firewall,'supports_bridge',return_value=True), patch.object(firewall,'nft') as nft:
            state=Path(tmp)/'rules.json';pending=Path(tmp)/'pending.json'
            firewall.apply('merge',rule('192.0.2.1','in'));old=state.read_bytes()
            nft.side_effect=ValueError('kernel refused')
            with self.assertRaises(ValueError): firewall.apply('merge',rule('192.0.2.2','out'))
            self.assertEqual(old,state.read_bytes());self.assertFalse(pending.exists())
            nft.side_effect=None; pending.write_bytes(old);state.unlink()
            firewall.apply('restore');self.assertEqual(old,state.read_bytes())
            imported=rule('192.0.2.1','out');imported['rules'][0]['addresses']=['127.0.0.1']
            firewall.apply('merge',imported)
            self.assertEqual(json.loads(state.read_bytes())['rules'],[{'target':'192.0.2.1','direction':'both','addresses':['192.0.2.1']}])
            firewall.apply('delete',imported);self.assertEqual(json.loads(state.read_bytes()),firewall.EMPTY)

    def test_kernel_records_and_ownership(self):
        msg={'MESSAGE':'HFMON_OUT IN= OUT=br0 SRC=192.0.2.1 DST=198.51.100.1 PROTO=TCP SPT=2000 DPT=443','_TRANSPORT':'kernel','__REALTIME_TIMESTAMP':'1000000'}
        self.assertEqual(inspect_net.blocked_record(msg)['direction'],'Out')
        self.assertEqual(inspect_net.blocked_record(msg)['adapter'],'br0')
        self.assertIsNone(inspect_net.blocked_record(dict(msg,_TRANSPORT='stdout')))
        self.assertIsNone(inspect_net.blocked_record(dict(msg,MESSAGE='Other firewall IN=')))
        with patch.object(inspect_net,'read_json') as fetch, patch.object(socket,'gethostbyaddr',return_value=('peer.example.com',[],[])), patch.object(socket,'getaddrinfo',return_value=[(None,None,None,'',('8.8.8.8',0))]):
            self.assertTrue(inspect_net.lookup('192.168.2.4')['local']);fetch.assert_not_called()
            fetch.side_effect=[{'services':[[['8.0.0.0/8'],['https://registry.test/']]]},{'name':'EXAMPLE','startAddress':'8.8.8.0','endAddress':'8.8.8.255','entities':[{'roles':['registrant'],'vcardArray':['vcard',[['fn',{},'text','Registered network owner']]]}]}]
            result=inspect_net.lookup('8.8.8.8')
            self.assertEqual(result['owner'],'Registered network owner')
            self.assertEqual(result['host'],'peer.example.com'); self.assertTrue(result['verified'])

    def test_real_kernel_capture_and_firewall(self):
        if not all(shutil.which(cmd) for cmd in ('unshare','nsenter','nft','ip','ss')):
            self.skipTest('Network namespace tools are unavailable')
        probe=subprocess.run(['unshare','-Urn','true'],capture_output=True)
        if probe.returncode: self.skipTest('Unprivileged network namespaces are unavailable')
        proc=subprocess.run(['unshare','-Urn',sys.executable,'-B',str(Path(__file__).resolve()),'--isolated',os.readlink('/proc/self/ns/net')],
                            capture_output=True,text=True,timeout=75)
        self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr)

    def test_firewall_setup_in_the_native_panel(self):
        binary=HERE.parent/'.build/network_page_tests'
        if not binary.is_file() or not all(shutil.which(s) for s in ('mount','unshare','systemctl','systemd-analyze','nft','journalctl')):
            self.skipTest('Build the native Network page checks to exercise the installer')
        if subprocess.run(['unshare','-Urnm','true'],capture_output=True).returncode:
            self.skipTest('Private network and mount namespaces are unavailable')
        with tempfile.TemporaryDirectory() as tmp:
            args=['unshare','-Urnm','--propagation','private',sys.executable,'-B',str(Path(__file__).resolve()),
                  '--desktop',tmp,str(os.stat('/proc/self/ns/mnt').st_ino),str(os.stat('/proc/self/ns/net').st_ino)]
            proc=subprocess.run(args,capture_output=True,text=True,timeout=40)
            self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr)


def isolated(parent_namespace):
    if os.readlink('/proc/self/ns/net')==parent_namespace or os.geteuid()!=0:
        raise RuntimeError('Kernel tests require a separate disposable namespace')
    def run(*args):
        return subprocess.run(args,capture_output=True,text=True,check=True).stdout
    with ExitStack() as stack, tempfile.TemporaryDirectory() as tmp:
        firewall.DIRECTORY=Path(tmp)/'state'
        peer=stack.enter_context(subprocess.Popen(['unshare','-n','sleep','65']))
        stack.callback(peer.terminate)
        for _ in range(100):
            if os.readlink(f'/proc/{peer.pid}/ns/net')!=os.readlink('/proc/self/ns/net'): break
            time.sleep(.01)
        remote=['nsenter','-t',str(peer.pid),'-n']
        run('ip','link','set','lo','up');run(*remote,'ip','link','set','lo','up')
        target='192.0.2.99'
        run(*remote,'ip','addr','add',target+'/32','dev','lo')
        run(*remote,'ip','-6','addr','add','2001:db8:ff::99/128','dev','lo','nodad')
        for i in (1,2):
            a,b=f'wire{i}',f'peer{i}'
            run('ip','link','add',a,'type','veth','peer','name',b)
            run('ip','link','set',b,'netns',str(peer.pid))
            run('ip','link','set',a,'up');run(*remote,'ip','link','set',b,'up')
            run('ip','addr','add',f'198.51.{i}.1/24','dev',a)
            run(*remote,'ip','addr','add',f'198.51.{i}.2/24','dev',b)
        run('ip','-6','addr','add','2001:db8:1::1/64','dev','wire1','nodad')
        run(*remote,'ip','-6','addr','add','2001:db8:1::2/64','dev','peer1','nodad')
        run('ip','-6','route','add','2001:db8:ff::99/128','via','2001:db8:1::2','dev','wire1')
        def route(i): run('ip','route','replace',target+'/32','via',f'198.51.{i}.2','dev',f'wire{i}')
        def delivery(outgoing=True, adapter=1, ipv6=False):
            src,dst=(('2001:db8:1::1','2001:db8:ff::99') if ipv6 else (f'198.51.{adapter}.1',target))
            if not outgoing: src,dst=dst,src
            receiver=[] if not outgoing else remote
            sender=remote if not outgoing else []
            family='AF_INET6' if ipv6 else 'AF_INET'
            make=f'import socket,sys\ns=socket.socket(socket.{family},socket.SOCK_DGRAM)\n'
            listen=make+'s.bind((sys.argv[1],0))\nprint(s.getsockname()[1],flush=True)\ns.settimeout(.40)\ntry: data=s.recv(512)\nexcept TimeoutError: data=b""\nprint(data.decode())\n'
            send=make+'s.bind((sys.argv[1],0))\ntry: s.sendto(b"HF-monitor-fixture",(sys.argv[2],int(sys.argv[3])))\nexcept PermissionError: pass'
            with subprocess.Popen(receiver+[sys.executable,'-c',listen,dst],stdout=subprocess.PIPE,text=True) as sock:
                port=sock.stdout.readline().strip()
                run(*sender,sys.executable,'-c',send,src,dst,port)
                return sock.communicate(timeout=4)[0].strip()=='HF-monitor-fixture'
        run('nft','add','table','inet','unrelated_fixture')
        route(1)
        cap=stack.enter_context(subprocess.Popen([sys.executable,'-I',str(HERE/'capture.py'),'wire1'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE))
        stack.callback(cap.kill)
        assert select.select([cap.stdout],[],[],4)[0], 'capture failed to start'
        assert json.loads(cap.stdout.readline()).get('ready')
        assert delivery() and delivery(False)
        time.sleep(.65)
        cap.stdin.close();cap.stdin=None
        out,err=cap.communicate(timeout=4)
        assert cap.returncode==0,err
        rows=[r for line in out.splitlines() for r in json.loads(line).get('rows',[]) if r['remote']==target and r['protocol']=='UDP']
        assert {r['direction'] for r in rows}=={'In','Out'},rows
        assert any(b'HF-monitor-fixture' in bytes.fromhex(r.get('tx',{}).get('hex','')) for r in rows)
        firewall.apply('merge',rule(target,'in'))
        assert delivery() and not delivery(False),'inbound rule'
        firewall.apply('delete',rule(target,'in'))
        firewall.apply('merge',rule(target,'out'))
        assert not delivery() and delivery(False),'outbound rule'
        firewall.apply('merge',rule(target,'in'))
        for i in (1,2):
            route(i)
            assert not delivery(True,i) and not delivery(False,i),f'system-wide rule on wire{i}'
        firewall.apply('delete',rule(target,'both'))
        assert delivery(True,2) and delivery(False,2),'deletion restores connectivity'
        with patch.object(firewall,'resolve',return_value=[target]):
            firewall.apply('merge',rule('peer.example.test','both'))
        assert not delivery(True,2),'resolved hostname enforces a block'
        with patch.object(firewall,'resolve',return_value=['192.0.2.98']):
            firewall.apply('refresh')
        assert delivery(True,2),'DNS refresh releases the previous IP'
        firewall.apply('delete',rule('peer.example.test','both'))
        assert delivery(ipv6=True),'IPv6 baseline'
        firewall.apply('merge',rule('2001:db8:ff::99','both'))
        assert not delivery(ipv6=True) and not delivery(False,ipv6=True),'IPv6 block'
        run('nft','delete','table','inet',firewall.TABLE)
        firewall.apply('restore')
        assert not delivery(ipv6=True),'saved rule restored'
        assert 'unrelated_fixture' in run('nft','list','tables')
        print('Verified real capture, both directions, both adapters, IPv6, removal and persistence.')


def desktop_fixture(tmp, outer_mount, outer_net):
    """Use the real GUI, nft and systemctl's offline enable operation in private mounts."""
    if (os.geteuid()!=0 or os.stat('/proc/self/ns/mnt').st_ino==int(outer_mount)
            or os.stat('/proc/self/ns/net').st_ino==int(outer_net)):
        raise RuntimeError('A private mount and network namespace is required')
    def run(*args, **kwargs):
        return subprocess.run(args,check=True,**kwargs)
    root=Path(tmp)
    for path in ('/usr/local','/etc/systemd/system','/var/lib'):
        run('mount','-t','tmpfs','tmpfs',path)
    offline=root/'offline'
    units=offline/'etc/systemd/system';units.mkdir(parents=True)
    run('mount','--bind','/etc/systemd/system',str(units))
    real_ctl=root/'systemctl';real_ctl.touch()
    run('mount','--bind',shutil.which('systemctl'),str(real_ctl))
    ctl=root/'unit-manager'
    ctl.write_text(f"""#!/usr/bin/python3 -I
import subprocess,sys
args=sys.argv[1:]
if args==['daemon-reload']: sys.exit(0)
assert args==['enable','--now','hyperfusion-network-monitor.service','hyperfusion-network-monitor-refresh.timer']
subprocess.run([{str(real_ctl)!r},'--root',{str(offline)!r},'enable',*args[2:]],check=True)
subprocess.run([sys.executable,'-I',{str(firewall.HELPER)!r},'restore'],check=True)
""")
    ctl.chmod(0o755);run('mount','--bind',str(ctl),shutil.which('systemctl'))
    journal=root/'fixture-journal'
    journal.write_text('#!/usr/bin/python3 -I\nimport json,time\nprint(json.dumps('+repr({
        '_TRANSPORT':'kernel','MESSAGE':'HFMON_OUT IN= OUT=wire1 SRC=198.51.100.1 DST=192.0.2.42 PROTO=TCP SPT=50000 DPT=443',
        '__REALTIME_TIMESTAMP':'1700000000000000'})+'),flush=True)\ntime.sleep(30)\n')
    journal.chmod(0o755);run('mount','--bind',str(journal),shutil.which('journalctl'))
    env=dict(os.environ,QT_QPA_PLATFORM='offscreen',QT_QPA_PLATFORMTHEME='',LANG='C',LANGUAGE='en',XDG_CONFIG_HOME=str(root/'config'),
             HF_MONITOR_TEST_NAMESPACE=outer_net,HF_MONITOR_TEST_INSTALL=str(root))
    run(str(HERE.parent/'.build/network_page_tests'),'monitorFirewallWorkflow','-silent',env=env,timeout=25)
    assert firewall.HELPER.read_bytes()==(HERE/'firewall.py').read_bytes()
    for path in firewall.UNITS.glob('hyperfusion-network-monitor*'):
        run('systemd-analyze','verify',str(path),capture_output=True)
    assert len(firewall.load(firewall.DIRECTORY/'rules.json')['rules'])==1
    run('nft','list','chain','inet',firewall.TABLE,'hf_output',stdout=subprocess.DEVNULL)


if __name__=='__main__':
    if sys.argv[1:2]==['--isolated']: isolated(sys.argv[2])
    elif sys.argv[1:2]==['--desktop']: desktop_fixture(*sys.argv[2:])
    else: unittest.main()
