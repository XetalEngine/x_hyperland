#!/usr/bin/env python3
"""Observe real Waybar workspace frames on two disposable compositor outputs.

Pointer drags move disposable windows between real Waybar workspace buttons.
"""
from nested_session import nested_environment, assert_seat_isolated
import json
import os
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import tempfile
import time
from PIL import Image

REPO=Path(__file__).resolve().parents[1]
SOURCE=REPO/'config/hypr'
sys.path.insert(0,str(SOURCE/'compat'))
import hypr_compat


def main():
    root=Path(sys.argv[1]).resolve();root.mkdir(parents=True,exist_ok=False)
    runtime=Path(tempfile.mkdtemp(prefix='wm-'));runtime.chmod(0o700)
    (root/'runtime').symlink_to(runtime)
    parent=json.loads(subprocess.check_output(['hyprctl','-j','instances']))[-1]
    env=nested_environment(dict(os.environ,XDG_RUNTIME_DIR=str(runtime),
        WAYLAND_DISPLAY=str(Path('/run/user')/str(os.getuid())/parent['wl_socket']),
        XDG_CONFIG_HOME=str(root/'config'),XDG_CACHE_HOME=str(root/'cache'),
        XDG_STATE_HOME=str(root/'state'),GDK_BACKEND='wayland',QT_QPA_PLATFORM='wayland',
        GSETTINGS_BACKEND='memory',NO_AT_BRIDGE='1',FUSION_WORKSPACE_REPORT=str(root/'frames.jsonl'),
        XETAL_MINIMIZE_CONFIG=str(root/'minimize.conf'),XETAL_MINIMIZE_COLORS=str(root/'bar.colors'),XETAL_HYPRLAND_LUA='1'))
    (root/'minimize.conf').write_text('enabled=1\npresentation=dock\n')
    (root/'bar.colors').write_text('[Colors:Window]\nDecorationFocus=69,203,178\n')
    for key in ('DISPLAY','DBUS_SESSION_BUS_ADDRESS','HYPRLAND_INSTANCE_SIGNATURE'):env.pop(key,None)
    ids=[2,7,8,17];other=[31,32,33,34];children=[];logs=[];comp=None;baseline_modes={}
    config=root/'hyprland.conf';lua=root/'hyprland.lua'
    def configure(numbers):
        text='''monitor = ,1000x400@60,auto,1
monitor = LEFT,1000x400@60,0x0,1
monitor = RIGHT,1000x400@60,1000x0,1
misc:disable_hyprland_logo = true
misc:disable_splash_rendering = true
animations:enabled = false
debug:disable_logs = false
debug:enable_stdout_logs = true
'''
        for output,values in (('LEFT',numbers),('RIGHT',other)):
            text+=''.join(f'workspace = {n}, monitor:{output}, persistent:true\n' for n in values)
        config.write_text(text);lua.write_text(hypr_compat.Renderer(root).render())
    def spawn(args,name,**kwargs):
        log=(root/(name+'.log')).open('w');logs.append(log)
        child=subprocess.Popen(list(map(str,args)),env=env,stdout=kwargs.pop('stdout',log),
                               stderr=log,start_new_session=True,**kwargs)
        children.append(child);return child
    def run(*args):return subprocess.check_output(args,env=env,text=True,stderr=subprocess.PIPE,timeout=10).strip()
    def ctl(*args):return run('/usr/bin/hyprctl',*args)
    def dispatch(name,arg=''):return ctl('dispatch',hypr_compat.dispatcher(name,arg))
    def wait(predicate):
        end=time.monotonic()+12
        while time.monotonic()<end:
            if comp is not None and comp.poll() is not None:raise RuntimeError('Private compositor exited')
            value=predicate()
            if value:return value
            time.sleep(.03)
        raise AssertionError('Timed out waiting for the private workspace test')
    def mapping(numbers):
        data='enabled\n'+''.join(f'{n} {index}\t{n}\n' for values in (numbers,other) for index,n in enumerate(values,1))
        temporary=face_path.with_suffix('.tmp');temporary.write_text(data);temporary.replace(face_path)
    def frames():
        try:lines=(root/'frames.jsonl').read_text().splitlines()
        except FileNotFoundError:return []
        return [json.loads(line) for line in lines if line.endswith('}')]
    def verify(label,numbers,start):
        time.sleep(.65);samples=frames()[start:]
        expected={n:str(index) for values in (numbers,other) for index,n in enumerate(values,1)}
        for frame in samples:
            if baseline_modes:assert frame['mode']==baseline_modes[frame['monitor_x']],('Mode indicator flickered',label,frame)
            for button in frame['buttons']:
                # A disappearing pill may still be represented by its last
                # frame, but raw internal IDs must never reach a painted label.
                assert button['label'].strip() in {'1','2','3','4','5'},(label,frame)
        for x,values in ((0,numbers),(1000,other)):
            latest=next(frame for frame in reversed(samples) if frame['monitor_x']==x)
            assert [b['id'] for b in latest['buttons']]==values,(label,latest)
            assert [b['label'].strip() for b in latest['buttons']]==[expected[n] for n in values]
        print('PASS',label,len(samples),'painted frames',flush=True)
        return samples
    try:
        flags=shlex.split(subprocess.check_output(['pkg-config','--cflags','--libs','gtk+-3.0','gtk-layer-shell-0','json-glib-1.0'],text=True))
        subprocess.run(['cc','-Wall','-Wextra','-Werror','-Wno-unused-parameter','-shared','-fPIC',str(REPO/'tests/workspace-observer.c'),'-o',str(root/'observer.so'),*flags],check=True)
        configure(ids);comp=spawn(['/usr/bin/Hyprland','-c',lua],'compositor')
        ipc=wait(lambda:next(iter(runtime.glob('hypr/*/.socket.sock')),None))
        env['HYPRLAND_INSTANCE_SIGNATURE']=ipc.parent.name
        env['WAYLAND_DISPLAY']=str(wait(lambda:next((p for p in runtime.glob('wayland-*') if p.is_socket()),None)))
        assert_seat_isolated(comp.pid,root/'compositor.log')
        for name in ('LEFT','RIGHT'):ctl('output','create','headless',name)
        for monitor in json.loads(ctl('-j','monitors')):
            if monitor['name'] not in ('LEFT','RIGHT'):ctl('output','remove',monitor['name'])
        ctl('reload');dispatch('focusmonitor','LEFT');dispatch('workspace','2')
        dispatch('focusmonitor','RIGHT');dispatch('workspace','31')
        face_path=ipc.parent/'xetal-cube-faces';mapping(ids)
        dispatch('focusmonitor','LEFT');dispatch('workspace','2')
        app=spawn(['kitty','--config','/dev/null','-o','confirm_os_window_close=1',
                   '--class','fusion-workspace-motion-test','-e','sleep','90'],'app')
        wait(lambda:any(client['pid']==app.pid for client in json.loads(ctl('-j','clients'))))
        bar_config={'output':['LEFT','RIGHT'],'height':36,'modules-left':['cffi/bar-options','hyprland/workspaces','cffi/new-workspace','cffi/workspace-mode','cffi/running-apps','cffi/observer'],
            'cffi/bar-options':{'module_path':str(SOURCE/'waybar/options/options.so'),'state_path':str(root/'options.json')},
            'hyprland/workspaces':{'format':'{icon} {windows}','all-outputs':False,'sort-by':'number','workspace-taskbar':{'enable':True,'format':'{icon}','icon-size':21}},
            'cffi/new-workspace':{'module_path':str(SOURCE/'waybar/workspaces/controls.so')},
            'cffi/running-apps':{'module_path':str(SOURCE/'waybar/workspaces/taskbar.so'),
                                 'activate':str(SOURCE/'scripts/activate-window.py')},
            'cffi/workspace-mode':{'module_path':str(SOURCE/'waybar/workspaces/mode.so')},
            'cffi/observer':{'module_path':str(root/'observer.so')}}
        (root/'waybar.json').write_text(json.dumps(bar_config))
        style=Path.home()/'.config/hypr/waybar/style.css'
        if not style.exists():style=SOURCE/'waybar/style.css'
        bar=spawn(['waybar','-c',root/'waybar.json','-s',style],'waybar')
        wait(lambda:len(frames())>=2);verify('initial local labels on both outputs',ids,0)
        baseline_modes.update({x:next(f['mode'] for f in reversed(frames()) if f['monitor_x']==x) for x in (0,1000)})
        start=len(frames());expanded=ids+[24];mapping(expanded);configure(expanded);ctl('reload')
        samples=verify('add a fifth workspace through config reload',expanded,start)
        widths={f['add_x'] for f in samples if f['monitor_x']==0}
        assert len(widths)>=5,('No smooth native entrance',widths)
        run('grim','-o','LEFT',str(root/'five-workspaces.png'))
        start=len(frames());ctl('reload');verify('repeated rebuild keeps labels stable',expanded,start)
        start=len(frames());mapping(ids);configure(ids);ctl('keyword','workspace','24, persistent:false');ctl('reload')
        samples=verify('remove fifth workspace through config reload',ids,start)
        widths={f['add_x'] for f in samples if f['monitor_x']==0}
        assert len(widths)>=5,('No smooth native removal',widths)
        run('grim','-o','LEFT',str(root/'four-workspaces.png'))
        assert bar.poll() is None
        start=len(frames());baseline_modes.clear();bar.send_signal(signal.SIGUSR2)
        wait(lambda:len(frames())>start+3)
        verify('Waybar module reload and animation cleanup',ids,start)
        check_drops(root, wait, spawn, run, ctl, dispatch, frames, app)
        assert bar.poll() is None
        assert 'CRITICAL' not in (root/'waybar.log').read_text()
        print('PASS real Waybar remained responsive; report',root,flush=True)
    finally:
        for child in reversed(children):
            if child.poll() is None:child.terminate()
            try:child.wait(timeout=5)
            except subprocess.TimeoutExpired:child.kill();child.wait()
        for log in logs:log.close()
    current=json.loads(subprocess.check_output(['hyprctl','-j','instances']))
    assert any(item['pid']==parent['pid'] for item in current),'Parent desktop changed'
    print('PASS parent desktop unchanged',flush=True)


def check_drops(root, wait, spawn, run, ctl, dispatch, frames, first):
    for name, xml in [('pointer', REPO/'tests/minimize/wlr-virtual-pointer-unstable-v1.xml'),
                      ('keyboard', REPO/'tests/native/virtual-keyboard-unstable-v1.xml')]:
        for mode, suffix in [('client-header','h'), ('private-code','c')]:
            subprocess.run(['wayland-scanner',mode,xml,root/f'virtual-{name}.{suffix}'],check=True)
    flags = shlex.split(subprocess.check_output(['pkg-config','--cflags','--libs','wayland-client','xkbcommon'],text=True))
    subprocess.run(['cc','-I'+str(root),REPO/'tests/native/gesture-input.c',root/'virtual-pointer.c',
                    root/'virtual-keyboard.c','-o',root/'input',*flags],check=True)
    pointer = spawn([root/'input','2000','400'],'input',stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    def event(command):
        pointer.stdin.write(command+'\n')
        pointer.stdin.flush()
        assert pointer.stdout.readline().strip() == 'ok'
        time.sleep(.045)
    def current(pid):
        return next((w for w in json.loads(ctl('-j','clients')) if w['pid']==pid), None)
    def pill(number, offset=0):
        frame = next(f for f in reversed(frames()) if f['monitor_x']==offset)
        return next(b for b in frame['buttons'] if b['id']==number)
    def tile(number, address, offset=0):
        return next((a for a in pill(number,offset)['apps'] if a['address']==address), None)
    def workspace(pid):
        return current(pid)['workspace'].get('id')
    def active():
        return json.loads(ctl('-j','activewindow')).get('address')
    def begin(number,address,offset=0):
        wait(lambda:tile(number,address,offset))
        # Moving the previous window can still be sliding this hit target.
        time.sleep(.26)
        icon=tile(number,address,offset)
        x,y=icon['x']+offset,icon['y']
        event(f'move {x} {y}');event('button 1');event(f'move {x+13} {y}')
        wait(lambda:tile(number,address,offset)['dragging'])
    def over(number,offset=0):
        target=pill(number,offset)
        x=offset+target['x']+target['width']//2
        event(f'move {x-5} 17');event(f'move {x} 17')
        wait(lambda:pill(number,offset)['hover'])

    first_client=current(first.pid)
    address=first_client['address']
    second=spawn(['kitty','--config','/dev/null','--class',first_client['class'],
                  '--title',first_client['title'],'-e','sleep','90'],'same-title')
    wait(lambda:current(second.pid))
    other=current(second.pid)['address']
    dispatch('focuswindow','address:'+other)
    wait(lambda:tile(2,other) and tile(2,address))
    begin(2,address);over(7)
    assert workspace(first.pid)==2 and active()==other
    time.sleep(.15)
    run('grim','-o','LEFT',str(root/'workspace-drag.png'))
    target=pill(7)
    with Image.open(root/'workspace-drag.png') as capture:
        area=capture.convert('RGB').crop((target['x'],0,target['x']+target['width'],36))
        highlights=sum(count for count,pixel in area.getcolors(area.width*area.height)
                       if all(abs(a-b)<10 for a,b in zip(pixel,(69,203,178))))
        assert highlights>=16, f'Theme accent is missing from the drop target ({highlights} pixels)'
    event('key 1 1');event('key 1 0');event('button 0')
    wait(lambda:not pill(7)['hover'] and not tile(2,address)['dragging'])
    assert workspace(first.pid)==2
    begin(2,address)
    source=pill(2)
    event(f"move {source['x']+8} 17");event('button 0')
    wait(lambda:not tile(2,address)['dragging'])
    assert workspace(first.pid)==2 and active()==other
    begin(2,address);event('move 930 300');event('button 0')
    wait(lambda:not tile(2,address)['dragging'])
    assert workspace(first.pid)==2
    begin(2,address);over(7);event('button 0')
    wait(lambda:workspace(first.pid)==7 and tile(7,address))
    assert workspace(second.pid)==2 and active()==other
    assert any(b['id']==7 and b['landed'] for f in frames() if f['monitor_x']==0 for b in f['buttons'])
    print('PASS exact same-title window, inactive drag, empty Cube face, landing, Escape and outside drop',flush=True)
    begin(7,address)
    target=tile(2,other)
    event(f"move {target['x']} {target['y']}");wait(lambda:pill(2)['hover']);event('button 0')
    wait(lambda:workspace(first.pid)==2 and tile(2,address))
    begin(2,address);over(32,1000);event('button 0')
    wait(lambda:workspace(first.pid)==32 and tile(32,address,1000))
    time.sleep(.26)
    icon=tile(32,address,1000)
    event(f"move {1000+icon['x']} {icon['y']}");event('button 1');event('button 0')
    wait(lambda:active()==address)
    print('PASS occupied target, cross-monitor move and click to focus on destination',flush=True)

    # The separate app strip still supports reordering. Its open windows also
    # offer the workspace move target without moving a launcher or changing focus.
    settings=root/'minimize.conf'
    settings.write_text('enabled=1\npresentation=waybar\neffect=none\n')
    left_id=next(m['id'] for m in json.loads(ctl('-j','monitors')) if m['name']=='LEFT')
    targets=next((root/'runtime/hypr').iterdir())/f'xetal-waybar-targets-{left_id}.json'
    def shelf_target():
        return json.loads(targets.read_text())['windows'].get(other) if targets.is_file() else None
    wait(lambda:not tile(2,other) and shelf_target())
    time.sleep(.26)  # Let workspace buttons finish sliding as the app strip appears.
    x,y,width,height=wait(shelf_target)
    event(f'move {round(x+width/2)} {round(y+height/2)}')
    event('button 1')
    event(f'move {round(x+width/2-14)} {round(y+height/2)}')
    over(8);event('button 0')
    wait(lambda:workspace(second.pid)==8)
    settings.write_text('enabled=1\npresentation=dock\n')
    wait(lambda:tile(8,other) and tile(32,address,1000))
    time.sleep(.26)
    icon = tile(32,address,1000)
    event(f"move {1000+icon['x']} {icon['y']}")
    event('right 1');event('right 0')
    event('key 107 1');event('key 107 0')  # End selects the final menu action.
    event('key 28 1');event('key 28 0')
    wait(lambda:current(first.pid)['title']=='Close OS window')
    assert current(second.pid)['title']==first_client['title']
    dispatch('focuswindow','address:'+address)
    event('key 21 1');event('key 21 0')  # Confirm in Kitty's own dialog.
    wait(lambda:not current(first.pid) and not tile(32,address,1000))
    assert workspace(second.pid)==8
    print('PASS workspace icon Close on the second display preserves the other same-title window',flush=True)
    begin(8,other);over(7)
    second.terminate();second.wait(timeout=5)
    wait(lambda:not current(second.pid))
    event('button 0')
    wait(lambda:not pill(7)['hover'] and not tile(8,other))
    print('PASS shelf-to-workspace drop, presentation switch and closing the grabbed window before release',flush=True)


if __name__=='__main__':main()
