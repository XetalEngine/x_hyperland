"""Real launcher timings, using check-ram-cache.py's disposable login fixture."""
import base64
import hashlib
import json
from pathlib import Path
import select
import socket
import statistics
import subprocess
import sys
import time

SOURCE = Path(__file__).resolve().parents[1]/'config/hypr'
sys.path.insert(0, str(SOURCE))
from session_ui import ram_cache


def benchmark(profile, env, instance, report, spawn, run, ctl, wait, owner):
    # A headless output gives every sample the same dimensions even when the
    # parent compositor resizes its nested Wayland window.
    assert ctl('output', 'create', 'headless', 'BENCH') == 'ok'
    assert ctl('keyword', 'monitor', 'BENCH,2560x1440@120,0x0,1') == 'ok'
    for output in json.loads(ctl('-j','monitors')):
        if output['name']!='BENCH': assert ctl('output','remove',output['name'])=='ok'
    wait(lambda: any(m['name']=='BENCH' and m['width']==2560 and m['height']==1440
                     for m in json.loads(ctl('-j','monitors'))), 'benchmark output')
    assert ctl('dispatch', 'focusmonitor', 'BENCH') == 'ok'
    assert ctl('dispatch', 'hl.dsp.cursor.move({x=1000,y=700})') == 'ok'
    monitor = next(m for m in json.loads(ctl('-j','monitors')) if m['name']=='BENCH')

    # Compile capture helpers outside the measured region. Use a reproducible
    # private clipboard containing 20 text entries and two small image copies.
    run([sys.executable, str(profile/'clipboard/build.py')])
    from PyQt6.QtCore import QByteArray, QBuffer, QIODevice
    from PyQt6.QtGui import QImage, QColor
    entries=[{'mime':'text/plain;charset=utf-8',
              'data':base64.b64encode(f'Benchmark clipboard item {i:02d}: a saved example command.'.encode()).decode()}
             for i in range(20)]
    for color in ('#755581','#386b87'):
        image=QImage(640,360,QImage.Format.Format_RGB32); image.fill(QColor(color))
        data=QByteArray(); buffer=QBuffer(data); buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        assert image.save(buffer,'PNG')
        entries.append({'mime':'image/png','data':base64.b64encode(bytes(data)).decode()})
    state=profile/'clipboard/state'; state.mkdir(parents=True,exist_ok=True)
    (state/'pins.json').write_text(json.dumps({'version':1,'items':entries}))
    (state/'preferences.json').write_text('{"paused":false}')

    cases = [('files',None,'xetal-files'), ('wallpaper',None,'xetal-wallpaper-browser'),
             *[('quick',kind,'fusion-quick-panel') for kind in ('clock','audio','network','power')],
             ('clipboard',None,'fusion-clipboard')]
    observations=[]
    events=socket.socket(socket.AF_UNIX); events.connect(str(instance/'.socket2.sock')); events.setblocking(False)
    pending=b''

    def drain():
        nonlocal pending
        pending=b''
        while select.select([events],[],[],0)[0]:
            if not events.recv(65536): raise RuntimeError('Benchmark compositor ended')

    def mapped(role, started):
        nonlocal pending
        deadline=started+20
        while time.monotonic() < deadline:
            if not select.select([events],[],[],min(.1,deadline-time.monotonic()))[0]: continue
            data=events.recv(65536)
            if not data: raise RuntimeError('Benchmark compositor ended')
            received=time.monotonic_ns(); pending+=data
            while b'\n' in pending:
                line,pending=pending.split(b'\n',1)
                if not line.startswith(b'openwindow>>'): continue
                fields=line.removeprefix(b'openwindow>>').decode().split(',',3)
                if len(fields)==4 and fields[2]==role:
                    return received, '0x'+fields[0].removeprefix('0x')
        raise RuntimeError('No mapped window for '+role)

    def settle(process, endpoint):
        def ready():
            if process.poll() is not None: raise RuntimeError(f'Preload exited: {process.returncode}')
            return owner(endpoint)
        pid=wait(ready, endpoint)
        # Endpoint creation can precede Qt construction; let asynchronous
        # library scans/theme rendering finish before testing a warm opening.
        time.sleep(2)
        return pid

    def stop(process):
        if process is None: return
        if process.poll() is None: process.terminate()
        try: process.wait(timeout=5)
        except subprocess.TimeoutExpired: process.kill(); process.wait()

    try:
        # The first pair per case warms filesystem/font caches and is discarded.
        # Subsequent pairs alternate on/off to reduce ordering and load bias.
        for key,kind,role in cases:
            endpoint=ram_cache.socket_name(key,profile)
            _,script=ram_cache.TOOLS[key]
            command=[str(profile/'scripts'/script),*([kind] if kind else [])]
            for iteration in range(6):
                for cached in ((True,False) if iteration%2==0 else (False,True)):
                    ram_cache.set_enabled(key,cached,profile)
                    assert not any(c['class']==role for c in json.loads(ctl('-j','clients')))
                    assert owner(endpoint) is None, 'Previous process still owns '+endpoint
                    backend=None
                    if cached or key=='clipboard':
                        backend=spawn([str(profile/'scripts'/script), '--serve' if key=='clipboard' else '--preload'])
                        expected_pid=settle(backend,endpoint)
                    else: expected_pid=None
                    drain()
                    started_ns=time.monotonic_ns()
                    launch=spawn(command)
                    finished_ns,address=mapped(role,started_ns/1e9)
                    elapsed=(finished_ns-started_ns)/1e6
                    client=next(c for c in json.loads(ctl('-j','clients')) if c['address']==address)
                    if expected_pid is not None: assert client['pid']==expected_pid
                    else: assert client['pid']==launch.pid
                    assert client['monitor']==monitor['id'], 'Sample opened on the wrong output'
                    value={'app':key,'panel':kind,'cached':cached,'iteration':iteration,
                           'warmup':iteration==0,'elapsed_ms':round(elapsed,3),
                           'pid':client['pid'],'resident_backend':expected_pid is not None}
                    observations.append(value)
                    (report/'samples.json').write_text(json.dumps(observations,indent=2)+'\n')
                    print(f'{key}{"/"+kind if kind else ""} {"cached" if cached else "on demand"} '
                          f'{"warmup" if iteration==0 else iteration}: {elapsed:.1f} ms',flush=True)
                    time.sleep(.15)
                    ram_cache.set_enabled(key,False,profile)
                    assert ctl('dispatch','closewindow','address:'+address)=='ok'
                    wait(lambda:not any(c['address']==address for c in json.loads(ctl('-j','clients'))),'window close')
                    if key!='clipboard':
                        target=backend or launch
                        target.wait(timeout=10)
                    stop(backend); stop(launch)
                    wait(lambda:owner(endpoint) is None,'process retirement')
                    time.sleep(.1)
    finally:
        events.close()
    measured=[v for v in observations if not v['warmup']]
    summary={}
    for key in ('files','wallpaper','quick','clipboard'):
        summary[key]={}
        for cached,mode in ((True,'cached'),(False,'on_demand')):
            values=[v['elapsed_ms'] for v in measured if v['app']==key and v['cached']==cached]
            summary[key][mode]={'samples':len(values),'median_ms':round(statistics.median(values),3),
                                'min_ms':min(values),'max_ms':max(values)}
        if key=='quick':
            summary[key]['panels']={kind:{mode:round(statistics.median(
                v['elapsed_ms'] for v in measured if v['app']==key and v['panel']==kind and v['cached']==cached),3)
                for cached,mode in ((True,'cached'),(False,'on_demand'))}
                for kind in ('clock','audio','network','power')}
    cpu=next(line.split(':',1)[1].strip() for line in Path('/proc/cpuinfo').read_text().splitlines() if line.startswith('model name'))
    result={'cpu':cpu,'compositor':ctl('version'),'output':{key:monitor[key] for key in ('width','height','refreshRate','scale')},
            'theme':'Integra dark','method':'Normal launcher invocation to Hyprland openwindow event; warm filesystem cache; one discarded warmup per case/mode; five alternating measured pairs.',
            'clipboard':'Collector already running in both modes; 20 pinned text entries and two 640x360 PNGs.',
            'quick':'Pooled median of 20 samples per mode, five for each of Clock, Audio, Network and Power.',
            'files_binary_sha256':hashlib.sha256((profile/'file_manager/.build/xetal-files').read_bytes()).hexdigest(),
            'results':summary,'samples':observations}
    (report/'benchmarks.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(summary,indent=2),flush=True)
    return result
