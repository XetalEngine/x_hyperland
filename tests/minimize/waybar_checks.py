"""Real Waybar task buttons in a disposable compositor; no parent desktop IPC."""
import json
from pathlib import Path
import time
from PIL import Image


def check(root, env, ctl, dispatch, status, clients, client, wait, app, run, spawn,
          pointer, output, model, config, palette):
    profile = Path(model.__file__).resolve().parents[2]
    options = dict(model.DEFAULTS, presentation='waybar', follow_theme=False, color='#ff7020')
    target_file=Path(env['XDG_RUNTIME_DIR'])/'hypr'/env['HYPRLAND_INSTANCE_SIGNATURE']/f"xetal-waybar-targets-{output['id']}.json"

    def targets():
        return json.loads(target_file.read_text())['windows'] if target_file.exists() else {}

    def settings(**changes):
        options.update(changes); config.write_text(model.encode(options)); dispatch('xetalminimize:reload')
        time.sleep(.35)

    def capture(name):
        path = root/(name+'.png'); run('grim', '-o', output['name'], str(path)); return path

    def icons(path):
        # The test uses an orange custom Fireball and a neutral bar background.
        with Image.open(path).convert('RGB') as picture:
            band = range(38) if edge=='top' else range(picture.height-38,picture.height)
            points = [(x,y) for y in band
                      for x in range(picture.width) if (lambda r,g,b: r>150 and r>g*1.3 and r>b*1.7)(*picture.getpixel((x,y))) ]
        groups=[]
        for x in sorted(set(x for x,y in points)):
            if not groups or x-groups[-1][-1]>12: groups.append([])
            groups[-1].append(x)
        return [((g[0]+g[-1])/2, sum(y for x,y in points if g[0]<=x<=g[-1])/sum(1 for x,y in points if g[0]<=x<=g[-1])) for g in groups]

    for edge in ('top','bottom'):
        bar_config=root/('bar-'+edge+'.json');bar_css=root/'bar.css'
        bar_css.write_text('window#waybar {background:#171b26;color:#eeeeee;} button {padding:2px 5px; margin:0; background:#242a3a; border:1px solid #41485c;}')
        bar_config.write_text(json.dumps({
            'layer':'top','position':edge,'height':38,'output':output['name'],
            'modules-left':['hyprland/workspaces','cffi/new-workspace','cffi/workspace-mode','cffi/running-apps'],
            'cffi/new-workspace':{'module_path':str(profile/'waybar/workspaces/controls.so')},
            'cffi/workspace-mode':{'module_path':str(profile/'waybar/workspaces/mode.so')},
            'cffi/running-apps':{'module_path':str(profile/'waybar/workspaces/taskbar.so'),
                                 'activate':str(profile/'scripts/activate-window.py')},
            'hyprland/workspaces':{'format':'{icon} {windows}', 'all-outputs':False,'show-special':True,'special-visible-only':False,
                'on-click':'activate','workspace-taskbar':{'enable':True,'format':'{icon}','icon-size':21,'max-icons':0,
                    'on-click-window':'python3 '+str(profile/'scripts/activate-window.py')+' {address}'}}
        }))
        settings(presentation='waybar',waybar_text=False)
        with (root/('waybar-'+edge+'.log')).open('w') as log:
            bar=spawn(['waybar','-c',str(bar_config),'-s',str(bar_css)],env=env,stdout=log,stderr=log)
            try:
                wait(lambda:any(any(m['reserved']) for m in json.loads(ctl('-j','monitors'))))
                for name in ('Files example','Terminal example'):
                    app('add',name);wait(lambda:any(c['title']==name for c in clients()))
                time.sleep(.6);capture(edge+'-open-apps')
                wait(lambda:all(client(name)['address'] in targets() for name in ('Files example','Terminal example')))
                for name in ('Files example','Terminal example'):
                    count=status()['active']
                    target=targets()[client(name)['address']]
                    app('min',name)
                    wait(lambda:status()['active']==count+1)
                    assert max(abs(a-b) for a,b in zip(status()['windows'][-1]['box'],target))<1, 'Flight missed its own app button'
                    wait(lambda:client(name)['workspace']['name'].startswith('special:'))
                wait(lambda:status()['active']==2);wait(lambda:not status()['timer_armed'])
                time.sleep(.5)
                before=status();assert before['presentation']=='waybar' and not before['docks']
                (root/(edge+'-state.json')).write_text(json.dumps({'status':before,'clients':clients()},indent=2))
                assert all(not w['visible'] for w in before['windows']), 'A second compositor dock remained visible'
                time.sleep(.15);assert status()['draws']==before['draws'], 'Parked Waybar windows kept the compositor rendering'
                plain=icons(capture(edge+'-icons'));assert len(plain)==2,plain
                settings(waybar_text=True)
                titled=icons(capture(edge+'-titles'));assert len(titled)==2,titled
                assert titled[1][0]-titled[0][0] > plain[1][0]-plain[0][0]+30, 'Window titles did not appear'
                x,y=titled[0]
                run(str(pointer),str(int(x)),str(int(y)),str(output['width']),str(output['height']),'click')
                wait(lambda:status()['active']==1)
                assert not client('Files example')['workspace']['name'].startswith('special:')
                assert client('Terminal example')['workspace']['name'].startswith('special:')
                time.sleep(.6)
                remaining=icons(capture(edge+'-restored'));assert len(remaining)==1,remaining
                assert abs(remaining[0][0]-titled[1][0])<3, 'Restoring moved a neighbouring app button'
                # The restored app remains at its old position and can be used
                # to switch back from another open window.
                app('add','Extra example');wait(lambda:any(c['title']=='Extra example' for c in clients()));time.sleep(.6)
                run(str(pointer),str(int(x)),str(int(y)),str(output['width']),str(output['height']),'click')
                wait(lambda:json.loads(ctl('-j','activewindow')).get('address')==client('Files example')['address'])
                assert status()['active']==1
                app('close','Extra example');wait(lambda:not any(c['title']=='Extra example' for c in clients()))
                # Plain icons stop the flames, but still animate into/out of
                # their exact current button location with titles enabled.
                settings(effect='none');time.sleep(.4)
                assert status()['effect']=='none' and status()['active']==1
                assert not icons(capture(edge+'-no-effect')), 'No effect still drew Fireballs'
                x2,y2=remaining[0]
                run(str(pointer),str(int(x2)),str(int(y2)),str(output['width']),str(output['height']),'click')
                wait(lambda:status()['active']==0)
                target=targets()[client('Files example')['address']]
                before=status()['draws'];app('min','Files example')
                wait(lambda:status()['active']==1)
                assert max(abs(a-b) for a,b in zip(status()['windows'][0]['box'],target))<1
                time.sleep(.12);capture(edge+'-plain-flight')
                wait(lambda:not status()['timer_armed']);time.sleep(.2)
                assert status()['draws']>before, 'Plain icon mode skipped its minimize animation'
                assert not icons(capture(edge+'-plain-minimized'))
                before=status()['draws']
                run(str(pointer),str(int(x)),str(int(y)),str(output['width']),str(output['height']),'click')
                wait(lambda:status()['active']==0)
                assert status()['draws']>before, 'Plain icon mode skipped its restore animation'
                wait(lambda:not status()['timer_armed']);before=status()['draws'];time.sleep(.2)
                assert status()['draws']==before, 'The animation did not go idle after restore'
                settings(effect='fireball');app('min','Terminal example');wait(lambda:status()['active']==1)
                # Change the presentation with an already minimized window.
                settings(presentation='dock',auto_hide=False)
                wait(lambda:status()['docks'] and any(w['visible'] for w in status()['windows']))
                settings(presentation='waybar')
                wait(lambda:not status()['timer_armed']);assert status()['active']==1 and not status()['docks']
                app('close','Terminal example');wait(lambda:status()['active']==0)
                app('close','Files example');wait(lambda:not clients());time.sleep(.3)
                assert not icons(capture(edge+'-empty')), 'Closed windows left Fireballs on the bar'
                assert bar.poll() is None
            finally:
                bar.terminate();bar.wait(timeout=5)
                assert not target_file.exists(), 'Closed bar left stale animation targets'
        print(edge+': persistent apps, titles, stable positions, Fireball/No effect, click focus/restore, idle compositor, mode switching and close cleanup passed',flush=True)
