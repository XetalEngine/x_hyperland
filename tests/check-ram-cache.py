#!/usr/bin/env python3
"""Exercise prepared windows in a disposable Wayland login, never the real seat.

Usage: python3 tests/check-ram-cache.py REPORT_DIRECTORY BUILT_FILES_BINARY
Add --benchmark to measure cached/on-demand launch times instead of integration checks.
Add --capture-actions to check recording/screenshot notifications and Files startup.
"""
from nested_session import nested_environment, assert_seat_isolated
import json
import os
from pathlib import Path
import shlex
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import traceback

SOURCE = Path(__file__).resolve().parents[1]/'config/hypr'
sys.path.insert(0, str(SOURCE))
from session_ui import ram_cache


def main():
    report = Path(sys.argv[1]).resolve(); report.mkdir(parents=True, exist_ok=False)
    # Keep the longest AF_UNIX endpoint within Qt's 106-byte pathname limit.
    runtime = Path(tempfile.mkdtemp(prefix='c'))
    (report/'runtime').symlink_to(runtime, target_is_directory=True)
    home = report/'home'; profile = home/'.config/hypr'; profile.mkdir(parents=True)
    shutil.copytree(SOURCE, profile, dirs_exist_ok=True,
                   ignore=shutil.ignore_patterns('.build', '__pycache__', 'third_party', '.git'))
    binary = profile/'file_manager/.build/xetal-files'; binary.parent.mkdir()
    shutil.copy2(sys.argv[2], binary)
    prefs = profile/'control_center/state/ram-cache'; prefs.mkdir(parents=True, exist_ok=True)
    for path in prefs.iterdir(): path.unlink()
    # Keep the fixture's theme and wallpaper library deterministic.
    (profile/'theme/state.json').write_text(json.dumps({'design':'integra', 'mode':'dark'}))
    parent = Path(os.environ['WAYLAND_DISPLAY'])
    if not parent.is_absolute(): parent = Path(os.environ['XDG_RUNTIME_DIR'])/parent
    env = nested_environment({k:v for k,v in os.environ.items() if k not in (
        'DISPLAY', 'DBUS_SESSION_BUS_ADDRESS', 'HYPRLAND_INSTANCE_SIGNATURE',
        'HL_INITIAL_WORKSPACE_TOKEN', 'HL_EXEC_RULE_TOKEN', 'XDG_ACTIVATION_TOKEN',
        'DESKTOP_STARTUP_ID') and not k.startswith('XETAL_')})
    env.update(HOME=str(home), XDG_RUNTIME_DIR=str(runtime), WAYLAND_DISPLAY=str(parent),
               XDG_CONFIG_HOME=str(home/'.config'), XDG_CACHE_HOME=str(home/'.cache'),
               XDG_STATE_HOME=str(home/'.local/state'), XDG_DATA_HOME=str(home/'.local/share'),
               QT_QPA_PLATFORM='wayland', QT_QPA_PLATFORMTHEME='', QT_STYLE_OVERRIDE='Fusion',
               GSETTINGS_BACKEND='memory', PATH=str(profile/'compat/bin')+':/usr/bin:/bin',
               DBUS_SYSTEM_BUS_ADDRESS='unix:path='+str(runtime/'no-system-bus'))
    config = report/'hyprland.lua'
    config.write_text('''hl.monitor({output="",mode="1440x1000@60",position="auto",scale=1})
hl.config({animations={enabled=false},xwayland={enabled=false},input={follow_mouse=0},misc={
disable_hyprland_logo=true,disable_splash_rendering=true,disable_hyprland_guiutils_check=true}})
hl.window_rule({name="fusion-wallpaper-overlay",match={class="^(xetal-wallpaper-browser)$"},float=true})
hl.window_rule({name="fusion-wallpaper-browser",match={class="^(xetal-wallpaper-browser)$"},float=true})
hl.window_rule({name="fusion-quick-panel",match={class="^(fusion-quick-panel)$"},float=true})
hl.window_rule({name="fusion-clipboard",match={class="^(fusion-clipboard)$"},float=true})
''')
    children, logs, checks = [], [], []

    def spawn(command, **kwargs):
        log = (report/f'process-{len(children)}.log').open('w'); logs.append(log)
        process = subprocess.Popen(command, env=env, stdout=log, stderr=log, **kwargs)
        children.append(process); return process

    def run(command, **kwargs):
        return subprocess.run(command, env=env, check=True, capture_output=True, timeout=30, **kwargs)

    def ctl(*args):
        return run([str(profile/'compat/bin/hyprctl'), *args], text=True).stdout.strip()

    def wait(predicate, label, seconds=20):
        deadline = time.monotonic()+seconds
        while time.monotonic() < deadline:
            result = predicate()
            if result: return result
            time.sleep(.05)
        raise AssertionError('Timed out: '+label)

    def record(label, passed=True):
        checks.append({'check':label,'passed':bool(passed)})
        print(('PASS ' if passed else 'FAIL ')+label, flush=True)
        assert passed, label

    def clients(role):
        return [c for c in json.loads(ctl('-j','clients')) if c['class']==role and c.get('mapped')]

    def owner(endpoint):
        try:
            with socket.socket(socket.AF_UNIX) as peer:
                peer.settimeout(.2); peer.connect(str(instance/endpoint))
                return struct.unpack('3i',peer.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))[0]
        except OSError: return None

    result = {'passed':False,'checks':checks}
    try:
        compositor = spawn(['/usr/bin/Hyprland','-c',str(config)], start_new_session=True)
        ipc = wait(lambda:next(iter(runtime.glob('hypr/*/.socket.sock')),None),'private compositor')
        instance = ipc.parent
        env['HYPRLAND_INSTANCE_SIGNATURE'] = instance.name
        env['WAYLAND_DISPLAY'] = str(wait(lambda:next((p for p in runtime.glob('wayland-*') if p.is_socket()),None),'Wayland socket'))
        assert_seat_isolated(compositor.pid,report/'process-0.log')
        record('Isolated compositor configuration',not ctl('configerrors'))
        # Private D-Bus prevents file workers or settings from using login services.
        bus = subprocess.Popen(['dbus-daemon','--session','--nofork','--print-address=1'],env=env,
                               stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
        children.append(bus); env['DBUS_SESSION_BUS_ADDRESS'] = bus.stdout.readline().strip()
        if '--capture-actions' in sys.argv[3:]:
            from capture_actions_check import check_capture_actions
            check_capture_actions(profile, home, env, report, spawn, run, ctl, wait, owner, record,
                                  ram_cache.socket_name('files', profile))
            result['passed'] = True
            return 0
        if '--benchmark' in sys.argv[3:]:
            from ram_cache_benchmark import benchmark
            result['benchmarks'] = benchmark(profile, env, instance, report, spawn, run, ctl, wait, owner)
            result['passed'] = True
            return 0
        processes = {}
        endpoints = {key:ram_cache.socket_name(key,profile) for key in ('files','wallpaper','quick')}
        scripts = {'files':'files.sh','wallpaper':'wallpaper-browser.sh','quick':'quick-panel.sh'}
        for key in endpoints:
            processes[key] = spawn([str(profile/'scripts'/scripts[key]),'--preload'])
            wait(lambda:owner(endpoints[key]),key+' endpoint')
        time.sleep(1)
        record('Login preload maps no windows',not json.loads(ctl('-j','clients')))
        measured=json.loads(run([sys.executable,str(profile/'session_ui/memory.py')],text=True).stdout)
        record('Live RAM measures all three prepared apps',all(measured[key]['bytes']>0 for key in endpoints))
        (report/'memory.json').write_text(json.dumps(measured,indent=2))

        folder=home/'Documents/Cache fixture'; folder.mkdir(parents=True)
        files_pid=owner(endpoints['files'])
        run([str(profile/'scripts/files.sh'),str(folder)])
        window=wait(lambda:next(iter(clients('xetal-files')),None),'prepared Files opening')
        record('Files opens the requested folder in its prepared process',window['pid']==files_pid and 'Cache fixture' in window['title'])
        run(['grim',str(report/'files.png')])
        ctl('dispatch','closewindow','address:'+window['address'])
        wait(lambda:not clients('xetal-files'),'Files hide')
        record('Files remains ready after closing',owner(endpoints['files'])==files_pid)
        run([str(profile/'scripts/files.sh')])
        window=wait(lambda:next(iter(clients('xetal-files')),None),'Files reopen')
        previous_endpoint=endpoints['files']
        previous=processes['files']
        replacement=binary.with_suffix('.new')
        shutil.copy2(binary,replacement)
        replacement.replace(binary)
        endpoints['files']=ram_cache.socket_name('files',profile)
        processes['files']=spawn([str(profile/'scripts/files.sh'),str(folder)])
        files_pid=wait(lambda:owner(endpoints['files']),'updated Files endpoint')
        wait(lambda:any(c['pid']==files_pid for c in clients('xetal-files')),'updated Files window')
        record('An update opens the new Files executable while the original window stays open',
               os.path.samefile(binary,f'/proc/{files_pid}/exe') and files_pid!=window['pid']
               and any(c['address']==window['address'] for c in clients('xetal-files')))
        ctl('dispatch','closewindow','address:'+window['address'])
        wait(lambda:previous.poll() is not None,'superseded idle Files exits')
        run([str(profile/'scripts/files.sh'),'--new-window'])
        wait(lambda:len(clients('xetal-files'))==2,'second updated window')
        updated=clients('xetal-files')
        record('Subsequent launches reuse the updated cache after the old one retires',
               owner(previous_endpoint) is None and all(c['pid']==files_pid for c in updated))
        run([str(profile/'scripts/files.sh'),'--from-desktop'])
        icon_window=wait(lambda:next((c for c in clients('xetal-files')
                                     if c['address'] not in {w['address'] for w in updated}),None),'Files app icon')
        record('The Files app icon opens This PC in the cache with other windows open',
               icon_window['pid']==files_pid and 'This PC' in icon_window['title'])
        ctl('dispatch','closewindow','address:'+icon_window['address'])
        app_command=shlex.join([str(profile/'scripts/files.sh'),'--from-desktop'])
        assert ctl('dispatch','exec','[float on] '+app_command)=='ok'
        floating=wait(lambda:next((c for c in clients('xetal-files') if c['pid']!=files_pid),None),'placed app icon')
        record('An explicitly floating app-icon launch honors the compositor rule',floating['floating'])
        ctl('dispatch','closewindow','address:'+floating['address'])
        external=spawn([str(profile/'scripts/files.sh'),'--from-desktop',str(folder)])
        external_window=wait(lambda:next(iter(clients('xetal-files-external')),None),'associated folder')
        record('A desktop folder association retains its external window role',
               external_window['pid']==external.pid and 'Cache fixture' in external_window['title'])
        ctl('dispatch','closewindow','address:'+external_window['address'])
        external.wait(timeout=10)
        ctl('dispatch','closewindow','address:'+updated[0]['address'])
        window=updated[1]
        (prefs/'files.off').touch(); time.sleep(.7)
        record('Disabling Files cache preserves an open window',bool(clients('xetal-files')) and owner(endpoints['files'])==files_pid)
        ctl('dispatch','closewindow','address:'+window['address'])
        wait(lambda:processes['files'].poll() is not None,'Files idle release')
        record('Files exits after its final window closes')

        for key,role in [('wallpaper','xetal-wallpaper-browser'),('quick','fusion-quick-panel')]:
            pid=owner(endpoints[key]); command=[str(profile/'scripts'/scripts[key])]
            run(command); wait(lambda:clients(role),key+' open')
            run(command); wait(lambda:not clients(role),key+' hide')
            record(key+' toggles without replacing its prepared process',owner(endpoints[key])==pid)
            run(command); wait(lambda:clients(role),key+' reopen')
            (prefs/(key+'.off')).touch(); time.sleep(.7)
            record(key+' remains open when its cache is disabled',bool(clients(role)))
            run(command); wait(lambda:processes[key].poll() is not None,key+' idle release')
            record(key+' releases its idle process')

        # Restart wallpaper twice before its endpoint exists: the second launch
        # must deliver the user's click after the first finishes preloading.
        (prefs/'wallpaper.off').unlink()
        first=spawn([str(profile/'scripts/wallpaper-browser.sh'),'--preload'])
        second=spawn([str(profile/'scripts/wallpaper-browser.sh')])
        wait(lambda:clients('xetal-wallpaper-browser'),'click during preload')
        record('A wallpaper click during startup is retained',owner('wallpaper.sock') in (first.pid,second.pid))
        run([str(profile/'scripts/wallpaper-browser.sh')])

        clipboard=spawn([str(profile/'scripts/clipboard-history.sh'),'--serve'])
        wait(lambda:owner('.clip.sock'),'clipboard capture',seconds=30)
        clipboard_pid=owner('.clip.sock')
        run(['wl-copy','--type','text/plain;charset=utf-8','RAM cache fixture'])
        run([str(profile/'scripts/clipboard-history.sh')]); wait(lambda:clients('fusion-clipboard'),'clipboard open')
        run([str(profile/'scripts/clipboard-history.sh')]); wait(lambda:not clients('fusion-clipboard'),'clipboard close')
        time.sleep(.7)
        record('Default-off clipboard cache preserves capture and current copy',
               owner('.clip.sock')==clipboard_pid and run(['wl-paste','--no-newline'],text=True).stdout=='RAM cache fixture')
        (prefs/'clipboard.on').touch(); time.sleep(.7)
        record('Enabling clipboard cache does not show its popup',not clients('fusion-clipboard') and owner('.clip.sock')==clipboard_pid)
        (prefs/'clipboard.on').unlink(); time.sleep(.7)
        run([str(profile/'scripts/clipboard-history.sh')]); wait(lambda:clients('fusion-clipboard'),'clipboard reopen')
        record('Clipboard reopens after releasing its popup',owner('.clip.sock')==clipboard_pid)
        run([str(profile/'scripts/clipboard-history.sh')])
        run([sys.executable,str(profile/'control_center/app.py'),'--tab','ram-cache','--preview',str(report/'ram-cache.png')])
        record('RAM Cache page renders with live measurements',(report/'ram-cache.png').is_file())
        result['passed']=True
    except Exception:
        result['error']=traceback.format_exc(); print(result['error'],flush=True)
    finally:
        (report/'result.json').write_text(json.dumps(result,indent=2))
        for child in reversed(children):
            if child.poll() is None: child.terminate()
        for child in reversed(children):
            try: child.wait(timeout=3)
            except subprocess.TimeoutExpired: child.kill(); child.wait()
        for log in logs: log.close()
        shutil.rmtree(runtime,ignore_errors=True)
    return 0 if result['passed'] else 1


if __name__=='__main__': raise SystemExit(main())
