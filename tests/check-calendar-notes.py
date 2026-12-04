#!/usr/bin/env python3
"""Real SwayNC reminders and cached Settings in a disposable Wayland login."""
from datetime import date
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import traceback
from unittest.mock import patch
from nested_session import nested_environment, assert_seat_isolated

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'config/hypr'))
from calendar_notes.store import Store


def main():
    report=Path(sys.argv[1]).resolve(); report.mkdir(parents=True,exist_ok=False)
    runtime=Path(tempfile.mkdtemp(prefix='cn-'))
    home=report/'home'; profile=home/'.config/hypr'
    shutil.copytree(REPO/'config/hypr',profile,ignore=shutil.ignore_patterns('.build','__pycache__','third_party','.git'))
    (profile/'theme/state.json').write_text(json.dumps({'design':'integra','mode':'dark'}))
    config=json.loads((profile/'swaync/config.json').read_text()); config.pop('scripts',None)
    (profile/'swaync/config.json').write_text(json.dumps(config))
    # Use the existing theme renderer to style the real notification daemon.
    sys.path.insert(0,str(REPO/'config/hypr/theme'))
    import runtime as theme_runtime
    import designs
    colors=theme_runtime.colors('dark','integra')
    css=''
    for name,key in [('cc-bg','Window'),('noti-bg','Window'),('noti-bg-hover','Button'),
                     ('text-color','Text'),('text-color-disabled','Disabled'),('noti-border-color','Midlight')]:
        css+='@define-color '+name+' '+colors[key]+';\n'
    (profile/'swaync/style.css').write_text(css+designs.notification_style(colors,'integra'))
    # The private profile already contains its generated stylesheet. The popup
    # geometry is shared with captures regardless of the selected palette.
    parent=Path(os.environ['WAYLAND_DISPLAY'])
    if not parent.is_absolute(): parent=Path(os.environ['XDG_RUNTIME_DIR'])/parent
    env=nested_environment({k:v for k,v in os.environ.items() if k not in (
        'DISPLAY','DBUS_SESSION_BUS_ADDRESS','HYPRLAND_INSTANCE_SIGNATURE','HL_INITIAL_WORKSPACE_TOKEN',
        'HL_EXEC_RULE_TOKEN','XDG_ACTIVATION_TOKEN','DESKTOP_STARTUP_ID') and not k.startswith('XETAL_')})
    env.update(HOME=str(home),XDG_RUNTIME_DIR=str(runtime),WAYLAND_DISPLAY=str(parent),
        XDG_CONFIG_HOME=str(home/'.config'),XDG_CACHE_HOME=str(home/'.cache'),
        XDG_STATE_HOME=str(home/'.local/state'),XDG_DATA_HOME=str(home/'.local/share'),
        QT_QPA_PLATFORM='wayland',QT_QPA_PLATFORMTHEME='',QT_STYLE_OVERRIDE='Fusion',GSETTINGS_BACKEND='memory',
        PYTHONPATH=str(profile),PYTHONDONTWRITEBYTECODE='1',
        PATH=str(profile/'compat/bin')+':/usr/bin:/bin',DBUS_SYSTEM_BUS_ADDRESS='unix:path='+str(runtime/'no-system-bus'))
    configuration=report/'hyprland.lua'
    configuration.write_text('''hl.monitor({output="",mode="1440x1000@60",position="auto",scale=1})
hl.config({animations={enabled=false},xwayland={enabled=false},input={follow_mouse=0},misc={disable_hyprland_logo=true,disable_splash_rendering=true,disable_hyprland_guiutils_check=true}})
''')
    children=[]; logs=[]; checks=[]; result={'passed':False,'checks':checks}

    def spawn(command):
        log=(report/f'process-{len(children)}.log').open('w'); logs.append(log)
        process=subprocess.Popen(command,env=env,stdout=log,stderr=log,start_new_session=True)
        children.append(process); return process

    def run(command):
        return subprocess.run(command,env=env,check=True,capture_output=True,text=True,timeout=30).stdout.strip()

    def ctl(*arguments): return run([str(profile/'compat/bin/hyprctl'),*arguments])

    def wait(predicate,label,seconds=30):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            value=predicate()
            if value:return value
            time.sleep(.05)
        raise AssertionError('Timed out: '+label)

    def record(label,passed=True):
        checks.append(dict(check=label,passed=bool(passed)))
        print(('PASS ' if passed else 'FAIL ')+label,flush=True)
        assert passed,label

    def layers():
        value=json.loads(ctl('-j','layers')); found=[]
        def visit(node):
            if isinstance(node,dict):
                if 'notification' in str(node.get('namespace','')).lower(): found.append(node)
                for child in node.values():visit(child)
            elif isinstance(node,list):
                for child in node:visit(child)
        visit(value);return found

    try:
        compositor=spawn(['/usr/bin/Hyprland','-c',str(configuration)])
        instance=wait(lambda:next(iter(runtime.glob('hypr/*/.socket.sock')),None),'private compositor').parent
        env['HYPRLAND_INSTANCE_SIGNATURE']=instance.name
        env['WAYLAND_DISPLAY']=str(wait(lambda:next((p for p in runtime.glob('wayland-*') if p.is_socket()),None),'Wayland'))
        assert_seat_isolated(compositor.pid,report/'process-0.log')
        record('Private compositor never owns a physical input seat',not ctl('configerrors'))
        bus=subprocess.Popen(['dbus-daemon','--session','--nofork','--print-address=1'],env=env,
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
        children.append(bus);env['DBUS_SESSION_BUS_ADDRESS']=bus.stdout.readline().strip()
        notification=spawn(['swaync','-c',str(profile/'swaync/config.json'),'-s',str(profile/'swaync/style.css')])
        def ready():
            try:return run(['swaync-client','-sw','-c'])=='0'
            except subprocess.CalledProcessError:return False
        wait(ready,'notification service')
        store=Store(home/'.local/share/hyperfusion/calendar/notes.sqlite3')
        today=date.today().isoformat()
        with patch('calendar_notes.store.wake'):
            store.save(today,'Demo review at 16:30\nBring the test USB.')
        service=spawn([sys.executable,'-B','-m','calendar_notes.service'])
        wait(lambda:store.all()[today].notification,'today reminder')
        record('Today’s note appears with Settings closed',run(['swaync-client','-c'])=='1')
        wait(layers,'visible notification layer')
        time.sleep(.5)  # Let the actual popup finish revealing before the frame.
        run(['grim',str(report/'reminder.png')])
        time.sleep(10)  # Longer than either the capture or normal notification timeout.
        (report/'notification-layers.json').write_text(json.dumps(layers(),indent=2)+'\n')
        run(['grim',str(report/'reminder-still-visible.png')])
        record('Reminder remains visible beyond the capture timeout',bool(layers()))
        prepared=spawn([sys.executable,str(profile/'control_center/app.py'),'--preload'])
        wait(lambda:(instance/'control-center.sock').exists(),'cached Settings',seconds=60)
        run(['swaync-client','-a','0'])
        def windows():return [c for c in json.loads(ctl('-j','clients')) if c['class']=='hypr-control' and c.get('mapped')]
        window=wait(lambda:next(iter(windows()),None),'Open calendar action',seconds=60)
        record('Open calendar reuses cached Fusion Settings',window['pid']==prepared.pid)
        record('Opening the calendar does not dismiss its reminder',run(['swaync-client','-c'])=='1')
        run(['grim',str(report/'calendar-from-reminder.png')])
        run(['swaync-client','--close-latest'])
        wait(lambda:store.all()[today].dismissed==store.all()[today].revision,'remember dismissal')
        record('Closing the real popup remembers dismissal',run(['swaync-client','-c'])=='0')
        service.terminate();service.wait(timeout=5)
        service=spawn([sys.executable,'-B','-m','calendar_notes.service'])
        wait(lambda:(instance/'calendar-notes.sock').exists(),'restart calendar service')
        time.sleep(1)
        record('Restarting reminders leaves the dismissed note closed',run(['swaync-client','-c'])=='0')
        with patch.dict(os.environ,{'XDG_RUNTIME_DIR':str(runtime),'HYPRLAND_INSTANCE_SIGNATURE':instance.name}):
            store.save(today,'Updated demo time: 17:00')
        wait(lambda:run(['swaync-client','-c'])=='1','edited reminder')
        record('Editing today’s dismissed note creates a new reminder')
        with patch.dict(os.environ,{'XDG_RUNTIME_DIR':str(runtime),'HYPRLAND_INSTANCE_SIGNATURE':instance.name}):
            store.save(today,'')
        wait(lambda:run(['swaync-client','-c'])=='0','cleared note')
        record('Clearing the note removes its reminder')
        compositor.terminate();compositor.wait(timeout=10)
        record('Reminder service exits with its compositor',service.wait(timeout=5)==0)
        result['passed']=True
    except Exception:
        result['error']=traceback.format_exc();print(result['error'],flush=True)
    finally:
        (report/'result.json').write_text(json.dumps(result,indent=2)+'\n')
        for child in reversed(children):
            if child.poll() is None:child.terminate()
        for child in reversed(children):
            try:child.wait(timeout=5)
            except subprocess.TimeoutExpired:child.kill();child.wait()
        for log in logs:log.close()
        shutil.rmtree(runtime,ignore_errors=True)
    return 0 if result['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
