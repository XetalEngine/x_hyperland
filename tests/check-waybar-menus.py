#!/usr/bin/env python3
"""Actual popup grabs, app pinning and output crossings in a private compositor.

Pass an output directory and optionally --baseline to test installed old menus.
All pins, applications and input are disposable fixtures.
"""
from nested_session import nested_environment, assert_seat_isolated
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import time

REPO=Path(__file__).resolve().parents[1]
PROFILE=REPO/'config/hypr'
sys.path.insert(0,str(PROFILE/'compat'))
import hypr_compat


def main():
    root=Path(sys.argv[1]).resolve();root.mkdir(parents=True,exist_ok=False)
    baseline='--baseline' in sys.argv
    runtime=Path(tempfile.mkdtemp(prefix='bar-menu-'));runtime.chmod(0o700)
    home=root/'home';helper=home/'.config/hypr/launcher/bar.py';helper.parent.mkdir(parents=True)
    (helper.parent/'bar-pins.json').write_text('{"version":1,"pins":[]}')
    helper.write_text('''import json,sys
from pathlib import Path
sys.path.insert(0,%r)
import pins
pins.STATE=Path(__file__).with_name('bar-pins.json')
action=sys.argv[1]
app={'id':'fixture.desktop','name':'Fixture','icon':'utilities-terminal','available':True,'pinned':'fixture.desktop' in pins.pinned()}
if action=='catalog':print(json.dumps({'org.kde.konsole':app,'fixture':app}))
elif action=='list':print(json.dumps([app] if pins.pinned() else []))
elif action in ('pin','unpin'):pins.pin(sys.argv[2],action=='pin')
else:Path(__file__).with_name('action').write_text(' '.join(sys.argv[1:]))
''' % str(PROFILE/'launcher'))
    minimize=root/'minimize.conf';minimize.write_text('enabled=1\npresentation=waybar\neffect=none\nwaybar_text=1\n')
    config=root/'hyprland.conf';config.write_text('''monitor = ,1000x600@60,auto,1
monitor = LEFT,1000x600@60,0x0,1
monitor = RIGHT,1000x600@60,1000x0,1
misc:disable_hyprland_logo = true
misc:disable_splash_rendering = true
input:follow_mouse = 1
animations:enabled = false
debug:disable_logs = false
debug:enable_stdout_logs = true
''')
    lua=root/'hyprland.lua';lua.write_text(hypr_compat.Renderer(root).render())
    parent=Path(os.environ['WAYLAND_DISPLAY'])
    if not parent.is_absolute():parent=Path(os.environ['XDG_RUNTIME_DIR'])/parent
    env=nested_environment(dict(os.environ,HOME=str(home),XDG_RUNTIME_DIR=str(runtime),WAYLAND_DISPLAY=str(parent),
        XDG_CONFIG_HOME=str(home/'.config'),XDG_STATE_HOME=str(root/'state'),XDG_CACHE_HOME=str(root/'cache'),
        GDK_BACKEND='wayland',GSETTINGS_BACKEND='memory',NO_AT_BRIDGE='1',QT_QPA_PLATFORM='wayland',
        QT_QPA_PLATFORMTHEME='',FUSION_MENU_REPORT=str(root),XETAL_MINIMIZE_CONFIG=str(minimize),G_DEBUG='fatal-criticals'))
    for key in ('DISPLAY','DBUS_SESSION_BUS_ADDRESS','HYPRLAND_INSTANCE_SIGNATURE'):env.pop(key,None)
    children=[];logs=[]
    def spawn(args,name,**kwargs):
        log=(root/(name+'.log')).open('w');logs.append(log)
        p=subprocess.Popen(list(map(str,args)),env=env,stdout=kwargs.pop('stdout',log),stderr=log,**kwargs)
        children.append(p);return p
    def run(*args):return subprocess.check_output(list(map(str,args)),env=env,text=True,stderr=subprocess.PIPE,timeout=10).strip()
    def ctl(*args):return run('hyprctl',*args)
    def wait(check):
        end=time.monotonic()+6
        while time.monotonic()<end:
            value=check()
            if value:return value
            time.sleep(.05)
        raise AssertionError('Timed out waiting for menu/button state')
    def observe(x=0):
        path=root/f'observe-{x}.json'
        return json.loads(path.read_text()) if path.exists() else {'menus':[],'buttons':[]}
    def menu_labels():return [[label for label in m['items'] if label] for m in observe()['menus']]
    try:
        for name,xml in [('pointer',REPO/'tests/minimize/wlr-virtual-pointer-unstable-v1.xml'),
                         ('keyboard',REPO/'tests/native/virtual-keyboard-unstable-v1.xml')]:
            for mode,ext in [('client-header','h'),('private-code','c')]:
                subprocess.run(['wayland-scanner',mode,str(xml),str(root/f'virtual-{name}.{ext}')],check=True)
        flags=shlex.split(subprocess.check_output(['pkg-config','--cflags','--libs','wayland-client','xkbcommon'],text=True))
        subprocess.run(['cc','-I'+str(root),str(REPO/'tests/native/gesture-input.c'),str(root/'virtual-pointer.c'),str(root/'virtual-keyboard.c'),'-o',str(root/'input'),*flags],check=True)
        flags=shlex.split(subprocess.check_output(['pkg-config','--cflags','--libs','gtk+-3.0','gtk-layer-shell-0','json-glib-1.0'],text=True))
        subprocess.run(['cc','-Wall','-Wextra','-Werror','-Wno-unused-parameter','-shared','-fPIC',str(REPO/'tests/waybar-menu-observer.c'),'-o',str(root/'observer.so'),*flags],check=True)
        comp=spawn(['Hyprland','-c',lua],'compositor',start_new_session=True)
        ipc=wait(lambda:next(iter(runtime.glob('hypr/*/.socket.sock')),None))
        env.update(HYPRLAND_INSTANCE_SIGNATURE=ipc.parent.name,WAYLAND_DISPLAY=str(wait(lambda:next((p for p in runtime.glob('wayland-*') if p.is_socket()),None))))
        assert_seat_isolated(comp.pid,root/'compositor.log')
        for name in ('LEFT','RIGHT'):ctl('output','create','headless',name)
        for m in json.loads(ctl('-j','monitors')):
            if m['name'] not in ('LEFT','RIGHT'):ctl('output','remove',m['name'])
        ctl('dispatch','focusmonitor','LEFT')
        bar_config={'layer':'top','position':'top','height':40,'output':['LEFT','RIGHT'],
            'modules-left':['cffi/bar-options','custom/launcher','cffi/workspace-mode','cffi/app-pins','cffi/running-apps','custom/updates','cffi/observer'],
            'custom/launcher':{'format':'Apps'},'custom/updates':{'format':'UPDATE'},'cffi/observer':{'module_path':str(root/'observer.so')},
            'cffi/bar-options':{'module_path':str((Path.home()/'.config/hypr' if baseline else PROFILE)/'waybar/options/options.so'),
                                'state_path':str(root/'options.json')},
            'cffi/workspace-mode':{'module_path':str(PROFILE/'waybar/workspaces/mode.so')},
            'cffi/app-pins':{'module_path':str(PROFILE/'waybar/pins/pins.so')},
            'cffi/running-apps':{'module_path':str(PROFILE/'waybar/workspaces/taskbar.so'),
                                 'activate':str(PROFILE/'scripts/activate-window.py')}}
        (root/'waybar.json').write_text(json.dumps(bar_config))
        (root/'bar.css').write_text('window#waybar {background:#162031;color:white;} button {padding:2px 5px;} menu {background:#263449;color:white;} menuitem {padding:8px;}')
        bar=spawn(['waybar','-c',root/'waybar.json','-s',root/'bar.css'],'waybar')
        wait(lambda:observe()['buttons'] and observe(1000)['buttons'])
        time.sleep(.7)  # Capture controller attaches after Waybar maps its windows.
        pointer=spawn([root/'input','2000','600'],'input',stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        def event(command):
            pointer.stdin.write(command+'\n');pointer.stdin.flush();assert pointer.stdout.readline().strip()=='ok'
            time.sleep(.08)
        def click(x,y,button='right'):
            event(f'move {x} {y}');event(button+' 1');event(button+' 0');time.sleep(.25)
        def key(code):event(f'key {code} 1');event(f'key {code} 0')
        # The user's exact sequence, including a click on the second output.
        for cycle in range(4):
            click(18,18);wait(lambda:menu_labels());assert menu_labels()[0][0]=='Options',menu_labels()
            event('move 1450 350');time.sleep(.3)
            click(1450,350,'button');event('move 20 18')
            click(18,18);wait(lambda:menu_labels());assert menu_labels()[0][0]=='Options'
            key(1);wait(lambda:not menu_labels())
        print('PASS: menu reopens after crossing outputs, outside clicks and Escape',flush=True)
        for origin,other in ((0,1000),(1000,0),(0,1000),(1000,0)):
            click(origin+18,18);wait(lambda:menu_labels())
            # Leave with no click at all, then return and right-click twice:
            # the first click may dismiss the still-open popup under GTK.
            event(f'move {other+450} 350');time.sleep(.4)
            click(origin+18,18)
            if not menu_labels():click(origin+18,18)
            wait(lambda:menu_labels());key(1);wait(lambda:not menu_labels())
            # Another output opens its own popup after the first loses its grab.
            click(origin+18,18);wait(lambda:menu_labels())
            click(other+18,18)
            if not menu_labels():click(other+18,18)
            wait(lambda:menu_labels());key(1);wait(lambda:not menu_labels())
        print('PASS: hover-only output crossings and alternating output menus',flush=True)
        if baseline:return
        # The saved ready-only flag must not invert an actually visible notice.
        (root/'options.json').write_text(json.dumps({'version':1,'hidden':['custom/updates#ready']}));time.sleep(.4)
        click(700,18);wait(lambda:menu_labels())
        assert 'Hide Update Ready' in menu_labels()[0],menu_labels()
        assert 'Minimized Field Settings' in menu_labels()[0] and 'Start Menu Settings' in menu_labels()[0]
        # Home selects Options, then Down skips its separator to the update action.
        key(102);key(108);key(28);wait(lambda:not any(b['kind']=='custom-updates' for b in observe()['buttons']))
        click(700,18);wait(lambda:menu_labels());assert 'Show Update Ready' in menu_labels()[0]
        key(102);key(108);key(28);wait(lambda:any(b['kind']=='custom-updates' for b in observe()['buttons']))
        print('PASS: update Show/Hide tracks actual visibility; both settings destinations appear',flush=True)
        # Fixture clients have the actual desktop class used in the test catalog.
        event('move 450 300');ctl('dispatch','focusmonitor','LEFT')
        app=spawn(['kitty','-o','confirm_os_window_close=0','--class','fixture','--title','Waybar fixture','sh','-c','sleep 60'],'fixture')
        wait(lambda:any(b['kind']=='task' for b in observe()['buttons']))
        time.sleep(.5)
        def buttons(kind):return [b for b in observe()['buttons'] if b['kind']==kind]
        def click_kind(kind):
            b=buttons(kind)[0];click(b['x']+b['width']//2,b['y']+b['height']//2)
        click_kind('task');wait(lambda:menu_labels())
        assert menu_labels()==[['Pin to Waybar','Change icon…','Close']],menu_labels()
        run('grim','-o','LEFT',root/'pin-menu.png')
        key(102);key(28);wait(lambda:buttons('pin'))
        mode=buttons('workspace-mode')[0];pin=buttons('pin')[0];task=buttons('task')[0]
        assert mode['x']<pin['x']<task['x'],observe()
        assert pin['icon']==task['icon'] and pin['icon_size']==task['icon_size']==21,(pin,task)
        run('grim','-o','LEFT',root/'pinned-open.png')
        click_kind('task');wait(lambda:menu_labels());assert menu_labels()==[['Unpin from Waybar','Change icon…','Close']],menu_labels()
        key(1);wait(lambda:not menu_labels())
        second=spawn(['kitty','--class','fixture','--title','Second','sh','-c','sleep 60'],'second')
        third=spawn(['kitty','--class','fixture','--title','Third','sh','-c','sleep 60'],'third')
        wait(lambda:len(buttons('task'))==3);time.sleep(.3)
        original=[b['address'] for b in buttons('task')]
        first,last=buttons('task')[0],buttons('task')[-1]
        sx=first['x']+first['width']//2;end=last['x']+last['width']-5;y=first['y']+first['height']//2
        event(f'move {sx} {y}');event('button 1')
        for x in range(sx,end,10):event(f'move {x} {y}')
        event(f'move {end} {y}');run('grim','-o','LEFT',root/'reorder-insertion.png');event('button 0')
        reordered=original[1:]+original[:1]
        wait(lambda:[b['address'] for b in buttons('task')]==reordered)
        # The order previews during a drag. Escape rolls it back, and a new
        # drag must work immediately without a stale native drag grab.
        for cancel in (True,False):
            first,last=buttons('task')[0],buttons('task')[-1]
            sx=first['x']+first['width']//2;end=last['x']+last['width']-5
            event(f'move {sx} {y}');event('button 1')
            for x in range(sx,end,12):event(f'move {x} {y}')
            event(f'move {end} {y}')
            preview=reordered[1:]+reordered[:1]
            wait(lambda:[b['address'] for b in buttons('task')]==preview)
            if cancel:key(1)
            event('button 0')
            if not cancel:reordered=preview
            wait(lambda:[b['address'] for b in buttons('task')]==reordered)
            time.sleep(.3)
        left_id=next(m['id'] for m in json.loads(ctl('-j','monitors')) if m['name']=='LEFT')
        targets=ipc.parent/f'xetal-waybar-targets-{left_id}.json'
        def targets_follow_order():
            if not targets.exists():return False
            positions=json.loads(targets.read_text())['windows']
            if not all(address in positions for address in reordered):return False
            return all(positions[a][0]<positions[b][0] for a,b in zip(reordered,reordered[1:]))
        wait(targets_follow_order)
        run('grim','-o','LEFT',root/'reordered.png')
        bar.terminate();bar.wait(timeout=5)
        for name in ('observe-0.json','observe-1000.json'):(root/name).unlink(missing_ok=True)
        bar=spawn(['waybar','-c',root/'waybar.json','-s',root/'bar.css'],'waybar-restarted')
        wait(lambda:[b['address'] for b in buttons('task')]==reordered)
        wait(targets_follow_order)
        print('PASS: real Wayland animated preview, Escape rollback/retry, exact minimize targets and Waybar restart',flush=True)
        for process in (second,third):process.terminate();process.wait(timeout=5)
        wait(lambda:len(buttons('task'))==1)
        click_kind('task');wait(lambda:menu_labels());key(107);key(28)
        wait(lambda:not buttons('task'));app.wait(timeout=5)
        assert buttons('pin'),'Pin disappeared with closed app'
        run('grim','-o','LEFT',root/'pinned-closed.png')
        click_kind('pin');wait(lambda:menu_labels());assert menu_labels()==[['Unpin from Waybar','Change icon…']],menu_labels()
        key(107);key(28)
        wait(lambda:(helper.parent/'action').exists())
        assert (helper.parent/'action').read_text()=='icon fixture.desktop'
        wait(lambda:not menu_labels());click_kind('pin');key(102);key(28);wait(lambda:not buttons('pin'))
        assert bar.poll() is None
        print('PASS: Close removes the running window and preserves its pin and launcher actions',flush=True)
        run('grim','-o','LEFT',root/'finished.png')
        print(run('python3',PROFILE/'waybar/options/test_options.py','--native'),flush=True)
    finally:
        for p in reversed(children):
            if p.poll() is None:
                p.terminate()
                try:p.wait(timeout=5)
                except subprocess.TimeoutExpired:p.kill();p.wait()
        for log in logs:log.close()


if __name__=='__main__':main()
