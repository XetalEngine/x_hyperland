#!/usr/bin/env python3
"""Exercise real snapping in a disposable Hyprland 0.57 session.

Usage: check-snap-layouts.py PLUGIN DIRECTORY [--first top|left|right|palette]
       [--titlebar] [--hotplug] [--capture]

Every invocation starts a fresh compositor and sends input only to its private
socket. No window rules, settings, plugins or input in the working desktop are
changed. Requires Hyprland, kitty, a C compiler and wayland-scanner.
"""
from nested_session import nested_environment
import argparse
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import tempfile
import time

REPO = Path(__file__).resolve().parents[1]
PROFILE = REPO/'config/hypr'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plugin', type=Path)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--first', choices=('top', 'left', 'right', 'palette'), default='top')
    parser.add_argument('--titlebar', action='store_true')
    parser.add_argument('--hotplug', action='store_true')
    parser.add_argument('--capture', action='store_true')
    parser.add_argument('--wobbly-plugin', type=Path)
    parser.add_argument('--wobbly-first', action='store_true')
    parser.add_argument('--protect-titlebars', action='store_true', help='Also exercise title-bar recovery and its saved off switch')
    args = parser.parse_args()
    binary = args.plugin.resolve(strict=True)
    root = args.directory.resolve(); root.mkdir(parents=True, exist_ok=False)
    runtime = Path(tempfile.mkdtemp(prefix='snap-', dir='/tmp'))
    (root/'run').symlink_to(runtime, target_is_directory=True)
    (root/'compat').symlink_to(PROFILE/'compat', target_is_directory=True)
    shutil.copy2(PROFILE/'compat/entry.lua', root/'hyprland.lua')
    (root/'hyprland.conf').write_text('''monitor = ,1280x900@60,auto,1
monitor = SNAP,1280x900@60,0x0,1
monitor = WAYLAND-1,640x480@60,4096x0,1
misc:disable_hyprland_logo = true
misc:disable_splash_rendering = true
xwayland:enabled = false
animations:enabled = false
general:resize_on_border = true
input:follow_mouse = 1
bindm = SUPER, mouse:272, movewindow
bindm = SUPER, mouse:273, resizewindow
windowrule = match:class ^fusion-snap-test$, float on
''')
    for directory in ('theme', 'effects/window_close', 'workspaces', 'window_rules'):
        (root/directory).mkdir(parents=True, exist_ok=True)
    for name in ('settings.conf', 'kde-rules.json'):
        shutil.copy2(PROFILE/'effects/window_close'/name, root/'effects/window_close'/name)
    if args.wobbly_plugin:
        wobbly = json.loads((PROFILE/'effects/wobbly/settings.json').read_text())
        wobbly.update(focus_effect=0, map_effect=0)
        (root/'wobbly.json').write_text(json.dumps(wobbly))
        # Keep geometry deterministic while allowing Wobbly's actual grab hook.
        config = root/'hyprland.conf'
        config.write_text(config.read_text().replace('animations:enabled = false', 'animations:enabled = true\nanimation = windows,0,1,default\nanimation = fade,0,1,default\nanimation = workspaces,0,1,default'))
    subprocess.run(['/usr/bin/python3', str(PROFILE/'compat/hypr_compat.py'), 'render', str(root)], check=True, capture_output=True)
    (root/'workspaces/rules.json').write_text(json.dumps({'version': 1, 'default_layout': 'kde', 'workspaces': {}}))
    (root/'theme/current.colors').write_text('[Colors:Window]\nBackgroundNormal=14,27,44\nForegroundNormal=239,246,255\nDecorationFocus=32,210,232\n')
    for name, xml in [('pointer', REPO/'tests/minimize/wlr-virtual-pointer-unstable-v1.xml'),
                      ('keyboard', REPO/'tests/native/virtual-keyboard-unstable-v1.xml')]:
        for mode, extension in [('client-header', 'h'), ('private-code', 'c')]:
            subprocess.run(['wayland-scanner', mode, str(xml), str(root/f'virtual-{name}.{extension}')], check=True)
    flags = subprocess.check_output(['pkg-config', '--cflags', '--libs', 'wayland-client', 'xkbcommon'], text=True).split()
    subprocess.run(['cc', '-I'+str(root), str(REPO/'tests/native/gesture-input.c'),
                    str(root/'virtual-pointer.c'), str(root/'virtual-keyboard.c'), '-o', str(root/'input'), *flags], check=True)
    parent = Path(os.environ['WAYLAND_DISPLAY'])
    if not parent.is_absolute(): parent = Path(os.environ['XDG_RUNTIME_DIR'])/parent
    env = nested_environment({k: v for k, v in os.environ.items() if not k.startswith(('HYPRLAND_', 'XETAL_'))})
    env.update(XDG_RUNTIME_DIR=str(runtime), XDG_CONFIG_HOME=str(root/'config'), XDG_CACHE_HOME=str(root/'cache'),
               XDG_STATE_HOME=str(root/'state'), WAYLAND_DISPLAY=str(parent), HYPRLAND_NO_SD_VARS='1',
               HYPRLAND_NO_SD_NOTIFY='1', QT_QPA_PLATFORMTHEME='', QT_QPA_PLATFORM='wayland',
               XETAL_WINDOW_CONTROLS_ROOT=str(root), XETAL_WORKSPACE_RULES=str(root/'workspaces/rules.json'))
    if args.wobbly_plugin: env['XETAL_WOBBLY_CONFIG'] = str(root/'wobbly.json')
    env.pop('DISPLAY', None); env.pop('DBUS_SESSION_BUS_ADDRESS', None)
    children = []
    report = dict(passed=False, first=args.first, titlebar=args.titlebar, hotplug=args.hotplug,
                  wobbly=bool(args.wobbly_plugin), wobbly_first=args.wobbly_first, checks=[])
    with (root/'session.log').open('w') as log:
        def spawn(command, **kwargs):
            kwargs.setdefault('stdout', log); kwargs.setdefault('stderr', log)
            child = subprocess.Popen(command, env=env, **kwargs)
            children.append(child); return child

        def wait(predicate, label):
            until = time.monotonic()+6
            while time.monotonic() < until:
                value = predicate()
                if value: return value
                assert compositor.poll() is None, 'Isolated compositor exited'
                time.sleep(.025)
            raise AssertionError('Timed out: '+label)

        def ctl(*command):
            result = subprocess.run([str(PROFILE/'compat/bin/hyprctl'), *command], env=env,
                                    capture_output=True, text=True, timeout=5)
            assert result.returncode == 0, result.stdout+result.stderr
            return result.stdout.strip()

        def dispatch(*command): assert ctl('dispatch', *command) == 'ok'
        def status(): return json.loads(ctl('xetal-windowclose'))
        def check(label, condition, detail):
            report['checks'].append(dict(name=label, passed=bool(condition), detail=detail))
            assert condition, (label, detail)
            print('PASS '+label, flush=True)

        try:
            compositor = spawn(['Hyprland', '--config', str(root/'hyprland.lua')], start_new_session=True)
            socket = wait(lambda: next(iter(runtime.glob('hypr/*/.socket.sock')), None), 'IPC socket')
            display = wait(lambda: next((p for p in runtime.glob('wayland-*') if p.is_socket()), None), 'Wayland socket')
            env.update(HYPRLAND_INSTANCE_SIGNATURE=socket.parent.name, WAYLAND_DISPLAY=str(display))
            assert ctl('output', 'create', 'headless', 'SNAP') == 'ok'
            wait(lambda: any(m['name'] == 'SNAP' for m in json.loads(ctl('-j', 'monitors'))), 'test output')
            # Remove the nested surface before loading the plugin. Its parent
            # geometry must not resize the output or send host pointer events.
            for monitor in json.loads(ctl('-j', 'monitors')):
                if monitor['name'] != 'SNAP': assert ctl('output', 'remove', monitor['name']) == 'ok'
            wait(lambda: len(json.loads(ctl('-j', 'monitors'))) == 1, 'only private output')
            dispatch('focusmonitor', 'SNAP')
            assert not ctl('configerrors'), ctl('configerrors')
            plugins = [binary]
            if args.wobbly_plugin:
                plugins.insert(0 if args.wobbly_first else 1, args.wobbly_plugin.resolve(strict=True))
            for plugin in plugins: assert ctl('plugin', 'load', str(plugin)) == 'ok'
            assert status()['snap_layouts_supported']
            app = spawn(['kitty', '--config', '/dev/null', '--class', 'fusion-snap-test', '--title', 'Snap test', '-e', 'sleep', '180'])

            def client(): return next((c for c in json.loads(ctl('-j', 'clients')) if c['pid'] == app.pid), None)
            wait(client, 'fixture window')
            pointer = spawn([str(root/'input'), '1280', '900'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)

            def point(command, delay=.012):
                pointer.stdin.write(command+'\n'); pointer.stdin.flush()
                assert select.select([pointer.stdout], [], [], 4)[0], command
                assert pointer.stdout.readline().strip() == 'ok'
                if delay: time.sleep(delay)

            def settle_test_springs():
                if not args.wobbly_plugin: return
                # Headless render callbacks may not run on NVIDIA. Clear the
                # previous spring before an IPC fixture move or next grab;
                # each real grab still uses Wobbly and its placement hook.
                for enabled in (False, True):
                    wobbly['enabled'] = enabled
                    (root/'wobbly.json').write_text(json.dumps(wobbly))
                    dispatch('xetalwobbly:reload')

            sequence = [args.first, 'top', 'left', 'right', 'palette', 'cancel', 'ctrl', 'quick', 'resize']
            for index, choice in enumerate(sequence):
                settle_test_springs()
                address = 'address:'+client()['address']; dispatch('focuswindow', address)
                if client()['fullscreen']: dispatch('fullscreen', '1')
                if not client()['floating']: dispatch('setfloating', address)
                dispatch('resizewindowpixel', 'exact 600 400,'+address)
                dispatch('movewindowpixel', 'exact 330 230,'+address)
                wait(lambda: client()['size'] == [600, 400], 'fixture geometry')
                before = client()
                start = [before['at'][0]+180, before['at'][1]+80]
                use_bar = args.titlebar and choice not in ('ctrl', 'resize')
                if use_bar:
                    ids = json.loads(ctl('xetal-windowbuttons'))['windows']
                    identity = next(i for i in ids if json.loads(ctl('xetal-windowbuttons', i))['address'] == before['address'])
                    def active_bar():
                        value = json.loads(ctl('xetal-windowbuttons', identity))['titlebar']
                        return value if value['enabled'] else None
                    bar = wait(active_bar, 'title bar')
                    check('title bar available', bar['enabled'], bar)
                    start = [round(bar['box'][0]+180), round(bar['box'][1]+bar['box'][3]/2)]
                point(f'move {start[0]} {start[1]}')
                if not use_bar: point('key 125 1')
                button = 'right' if choice == 'resize' else 'button'
                point(button+' 1'); point(f'move {start[0]+24} {start[1]-20}')
                if choice == 'ctrl': point('key 29 1')
                if args.hotplug and index == 0:
                    assert ctl('output', 'create', 'headless', 'SNAP-HOTPLUG') == 'ok'
                    wait(lambda: len(json.loads(ctl('-j', 'monitors'))) == 2, 'hotplug')
                    assert ctl('output', 'remove', 'SNAP-HOTPLUG') == 'ok'
                    wait(lambda: len(json.loads(ctl('-j', 'monitors'))) == 1, 'remove hotplug')
                target = {'left': (1, 450), 'right': (1278, 450), 'top': (640, 1), 'palette': (640, 1)}.get(choice, (1, 450))
                point(f'move {target[0]} {target[1]}', .02 if choice == 'quick' else .23)
                if choice == 'palette': point('move 475 45', .23)  # left half in the chooser
                if choice == 'cancel': point('key 1 1'); point('key 1 0')
                during = status()
                if args.wobbly_plugin:
                    during['wobbly'] = json.loads(ctl('xetal-wobbly'))
                    if index == 0: check('Wobbly received first grab', during['wobbly']['grabs'] > 0, during['wobbly'])
                if args.capture and index == 0:
                    try:
                        capture = subprocess.run(['grim', '-o', 'SNAP', str(root/'preview.png')], env=env, capture_output=True, timeout=3)
                        report['capture'] = 'saved' if capture.returncode == 0 else capture.stderr.decode(errors='replace')
                    except subprocess.TimeoutExpired:
                        report['capture'] = 'Nested output capture timed out; gesture/geometry assertions still run.'
                point(button+' 0', .10)
                if not use_bar: point('key 125 0')
                if choice == 'ctrl': point('key 29 0')
                wait(lambda: not status()['snap_gesture']['active'], 'gesture completion')
                after = client(); detail = dict(before=before, during=during, after=after)
                g = during['snap_gesture']
                if choice in ('top', 'left', 'right', 'palette'):
                    expected = {'top': 10, 'left': 1, 'right': 2, 'palette': 1}[choice]
                    check(f'{index}: {choice} preview', g['active'] and g['threshold'] and g['zone'] == expected and g['preview'][2] > 0, detail)
                    if choice in ('top', 'palette'): check(f'{index}: chooser visible', g['panel'][2] > 0, g)
                    if choice == 'top':
                        check(f'{index}: real maximize', after['fullscreen'] == 1, detail)
                        dispatch('fullscreen', '1')
                        restored = wait(lambda: client() if client()['fullscreen'] == 0 else None, 'restore')
                        check(f'{index}: maximize restore', restored['size'] == before['size'] and restored['at'] == before['at'], restored)
                    else:
                        check(f'{index}: snap geometry', after['fullscreen'] == 0 and abs(after['size'][0]-638) <= 2 and abs(after['at'][0]-(641 if choice == 'right' else 1)) <= 2, detail)
                        if choice == 'left':
                            settle_test_springs()
                            point(f'move {after["at"][0]+180} {after["at"][1]+80}')
                            point('key 125 1'); point('button 1')
                            point('move 800 500', .23); point('button 0', .10); point('key 125 0')
                            wait(lambda: not status()['snap_gesture']['active'], 'drag away')
                            check(f'{index}: drag away restores size', client()['size'] == before['size'], client())
                else:
                    check(f'{index}: {choice} does not snap', after['fullscreen'] == 0 and (choice == 'resize' or after['size'] == before['size']), detail)
            check_shared_borders(app, spawn, wait, ctl, dispatch, status, point, check, settle_test_springs)
            if args.protect_titlebars:
                settle_test_springs()
                settings_file=root/'effects/window_close/behavior-settings.json'
                snap_file=root/'effects/window_close/snap-settings.json'
                snap_file.write_text(json.dumps({'enabled':False}))
                dispatch('xetalwindowclose:reload')
                check('title-bar protection defaults on',status()['titlebar_protection_enabled'],status())
                if client()['fullscreen']:dispatch('fullscreen','1')
                if not client()['floating']:dispatch('setfloating',address)
                dispatch('resizewindowpixel','exact 600 400,'+address)
                # A real layer-shell panel exercises exclusive-zone changes.
                (root/'panel.json').write_text(json.dumps({'layer':'top','position':'top','output':'SNAP','height':40,
                    'exclusive':True,'modules-left':['custom/test'],'custom/test':{'format':'Test panel'}}))
                (root/'panel.css').write_text('* {font-family: sans-serif; font-size: 12px; min-height: 0;} window#waybar {background: #123;}')
                panel=spawn(['waybar','-c',str(root/'panel.json'),'-s',str(root/'panel.css')])
                def output():return next(m for m in json.loads(ctl('-j','monitors')) if m['name']=='SNAP')
                wait(lambda: output()['reserved'][1]>=40,'panel exclusive zone')
                def bar_box():
                    ids=json.loads(ctl('xetal-windowbuttons'))['windows']
                    for identity in ids:
                        item=json.loads(ctl('xetal-windowbuttons',identity))
                        if item['address']==client()['address']:return item['titlebar']['box']
                def recovered():
                    box=bar_box();monitor=output()
                    return bool(box) and box[1]>=monitor['y']+monitor['reserved'][1]-.1
                def set_protection(enabled):
                    settings_file.write_text(json.dumps({'titlebar_protection':enabled}))
                    dispatch('xetalwindowclose:reload')
                for label,monitor_config in [('normal','SNAP,1280x900@60,0x0,1'),
                                             ('negative origin','SNAP,1280x900@60,-1280x-200,1'),
                                             ('fractional scale','SNAP,1920x1350@60,0x0,1.5')]:
                    assert ctl('keyword','monitor',monitor_config)=='ok'
                    time.sleep(.2);monitor=output();settle_test_springs();set_protection(False)
                    x,y=monitor['x']+300,monitor['y']-100
                    dispatch('movewindowpixel',f'exact {x} {y},'+address);time.sleep(.4)
                    before=client()
                    check(label+': disabled stays offscreen',before['at']==[x,y] and not status()['titlebar_protection_enabled'],before)
                    set_protection(True);wait(recovered,label+': recovered')
                    after=client()
                    check(label+': title above panel',recovered(),dict(bar=bar_box(),monitor=output()))
                    check(label+': size and workspace preserved',after['size']==before['size'] and after['workspace']==before['workspace'] and after['at'][0]==before['at'][0],after)
                    time.sleep(.4);count=status()['titlebar_protection_corrections'];time.sleep(.4)
                    check(label+': no repeated correction',status()['titlebar_protection_corrections']==count,status())
                assert ctl('keyword','monitor','SNAP,1280x900@60,0x0,1')=='ok'
                if not args.wobbly_plugin:
                    set_protection(False);dispatch('movewindowpixel','exact 330 -100,'+address);time.sleep(.3)
                    assert ctl('keyword','animations:enabled','true')=='ok'
                    assert ctl('keyword','animation','windows,1,4,default')=='ok'
                    set_protection(True);positions=[];until=time.monotonic()+1.1
                    while time.monotonic()<until:
                        positions.append(round(bar_box()[1],2));time.sleep(.02)
                    check('recovery uses a smooth position animation',len(set(positions))>3 and recovered(),positions)
                    assert ctl('keyword','animations:enabled','false')=='ok'
                settle_test_springs();dispatch('movewindowpixel','exact 330 230,'+address)
                point('move 510 310');point('key 125 1');point('button 1');point('move 640 1',.4)
                check('active drag is not pulled down',client()['at'][1]<output()['reserved'][1],client())
                point('button 0',.4);point('key 125 0');wait(recovered,'drag release recovery')
                check('release recovers title bar',recovered(),client())
                settle_test_springs();dispatch('fullscreen','0');time.sleep(.4)
                full=client();count=status()['titlebar_protection_corrections'];time.sleep(.4)
                check('fullscreen is untouched',full['fullscreen']==2 and client()['at']==full['at'] and status()['titlebar_protection_corrections']==count,client())
                dispatch('fullscreen','0');settle_test_springs();dispatch('settiled',address);time.sleep(.4)
                tiled=client();count=status()['titlebar_protection_corrections'];time.sleep(.4)
                check('tiled windows are untouched',not tiled['floating'] and client()['at']==tiled['at'] and status()['titlebar_protection_corrections']==count,client())
                panel.terminate();panel.wait(timeout=3)
            report['passed'] = True
        finally:
            (root/'result.json').write_text(json.dumps(report, indent=2)+'\n')
            for child in reversed(children):
                if child.poll() is None: child.terminate()
            for child in children:
                try: child.wait(timeout=3)
                except subprocess.TimeoutExpired: child.kill(); child.wait()


def check_shared_borders(upper, spawn, wait, ctl, dispatch, status, point, check, settle):
    def window(process):
        return next((w for w in json.loads(ctl('-j','clients')) if w['pid']==process.pid), None)

    def pick(process, zone, group, column, row):
        settle()
        selector='address:'+window(process)['address']
        dispatch('resizewindowpixel','exact 480 300,'+selector)
        dispatch('movewindowpixel','exact 690 300,'+selector)
        dispatch('focuswindow',selector)
        dispatch('alterzorder','top,'+selector)
        point('move 810 392'); point('key 125 1'); point('button 1')
        point('move 835 367'); point('move 640 1',.23)
        x,y,width,height=status()['snap_gesture']['panel']
        assert width>0
        unit=(width-32)/3
        point(f'move {round(x+8+group*(unit+8)+column*unit)} {round(y+8+row*(height-16))}',.24)
        assert status()['snap_gesture']['zone']==zone
        point('button 0',.12); point('key 125 0')
        wait(lambda:not status()['snap_gesture']['active'],'picker placement')

    def fixture(title):
        child=spawn(['kitty','--config','/dev/null','--class','fusion-snap-test','--title',title,'-e','sleep','180'])
        wait(lambda:window(child),title)
        return child

    def geometry(process):
        w=window(process)
        return (*w['at'],*w['size'])

    lower=fixture('Lower quarter')
    pick(upper,3,1,.25,.25)
    pick(lower,5,1,.25,.75)
    a,b=geometry(upper),geometry(lower)
    settle()
    # Drag the actual border between decorated windows, with no modifier.
    point('move 218 450'); point('button 1')
    for offset in (72,-38,53):
        point(f'move 218 {450+offset}',.10)
        top,bottom=geometry(upper),geometry(lower)
        check('stacked quarters follow the pointer while held', top==(a[0],a[1],a[2],a[3]+offset)
              and bottom==(b[0],b[1]+offset,b[2],b[3]-offset), (a,b,offset,top,bottom))
    point('button 0',.10)
    # A new grab starts from the adjusted divider.
    settle()
    point('button 1'); point('move 218 480',.10); point('button 0',.10)
    check('shared edge survives release',geometry(lower)==(b[0],b[1]+30,b[2],b[3]-30),geometry(lower))

    right=fixture('Right half')
    pick(right,2,0,.75,.5)
    a,b,c=geometry(upper),geometry(lower),geometry(right)
    settle()
    point('move 640 200'); point('button 1'); point('move 700 200',.10)
    check('a shared side resizes a half and both neighboring quarters',
          geometry(upper)==(a[0],a[1],a[2]+60,a[3]) and geometry(lower)==(b[0],b[1],b[2]+60,b[3])
          and geometry(right)==(c[0]+60,c[1],c[2]-60,c[3]), [geometry(p) for p in (upper,lower,right)])
    point('button 0',.10)
    settle()
    point('move 300 600'); point('key 125 1'); point('button 1')
    point('move 820 600',.16); point('button 0',.10); point('key 125 0')
    wait(lambda:not status()['snap_gesture']['active'],'detach after shared resize')
    check('dragging a resized tile away restores its original size',window(lower)['size']==[480,300],geometry(lower))
    pick(lower,5,1,.25,.75)
    check('returning to the picker fits the adjusted slot',geometry(lower)==(b[0],b[1],b[2]+60,b[3]),geometry(lower))

    workspace=window(upper)['workspace']['id']
    dispatch('workspace',str(workspace+1))
    foreign=fixture('Quarter on another workspace')
    pick(foreign,3,1,.25,.25)
    elsewhere=geometry(foreign)
    dispatch('workspace',str(workspace))
    settle()
    point('move 218 480'); point('button 1'); point('move 218 510',.10); point('button 0',.10)
    check('the rejoined tile resizes locally',geometry(lower)==(b[0],b[1]+30,b[2]+60,b[3]-30),geometry(lower))
    check('another workspace keeps its own layout',geometry(foreign)==elsewhere,geometry(foreign))
    for child in (lower,right,foreign):
        child.terminate()
        child.wait(timeout=5)


if __name__ == '__main__': main()
