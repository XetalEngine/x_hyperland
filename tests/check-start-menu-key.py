#!/usr/bin/env python3
"""Exercise toggles and click-only dismissal in a private Hyprland session.

All virtual input belongs to the disposable compositor, never the login seat.
Usage: python3 tests/check-start-menu-key.py REPORT_DIRECTORY
"""
from nested_session import nested_environment, assert_seat_isolated
import json
import os
from pathlib import Path
import select
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import traceback

REPO = Path(__file__).resolve().parents[1]
SOURCE = REPO/'config/hypr'
sys.path[:0] = [str(SOURCE/'control_center'), str(SOURCE/'compat')]
import keys
import hypr_compat


def main():
    report_dir = Path(sys.argv[1]).resolve()
    report_dir.mkdir(parents=True, exist_ok=False)
    runtime = Path(tempfile.mkdtemp(prefix='fm-'))
    (report_dir/'runtime').symlink_to(runtime, target_is_directory=True)
    home = report_dir/'home'; profile = home/'.config/hypr'; profile.mkdir(parents=True)
    for name in ('launcher', 'theme', 'compat', 'control_center', 'session_ui', 'sounds',
                 'icon_themes', 'window_rules', 'runtime', 'scripts', 'assets',
                 'waybar', 'desktop', 'visuals', 'effects', 'cursors', 'language', 'switcher'):
        shutil.copytree(SOURCE/name, profile/name,
                       ignore=shutil.ignore_patterns('.build', '__pycache__', 'third_party'))
    shutil.copy2(SOURCE/'monitor_preferences.py', profile)
    (profile/'wallpaper').mkdir()
    shutil.copy2(SOURCE/'wallpaper/motion.py', profile/'wallpaper')
    parent = Path(os.environ['WAYLAND_DISPLAY'])
    if not parent.is_absolute():
        parent = Path(os.environ['XDG_RUNTIME_DIR'])/parent
    env = nested_environment({k: v for k, v in os.environ.items() if k not in (
        'DISPLAY', 'DBUS_SESSION_BUS_ADDRESS', 'HYPRLAND_INSTANCE_SIGNATURE',
        'HL_INITIAL_WORKSPACE_TOKEN', 'HL_EXEC_RULE_TOKEN', 'XDG_ACTIVATION_TOKEN',
        'DESKTOP_STARTUP_ID') and not k.startswith('XETAL_')})
    env.update(HOME=str(home), XDG_RUNTIME_DIR=str(runtime), WAYLAND_DISPLAY=str(parent),
               XDG_CONFIG_HOME=str(home/'.config'), XDG_CACHE_HOME=str(home/'.cache'),
               XDG_STATE_HOME=str(home/'.local/state'), XDG_DATA_HOME=str(home/'.local/share'),
               QT_QPA_PLATFORM='wayland', QT_QPA_PLATFORMTHEME='', QT_STYLE_OVERRIDE='Fusion',
               GSETTINGS_BACKEND='memory', PATH=str(profile/'compat/bin')+':/usr/bin:/bin',
               DBUS_SYSTEM_BUS_ADDRESS='unix:path='+str(runtime/'no-system-bus'))
    config = report_dir/'hyprland.lua'
    text = '''hl.monitor({output="",mode="1280x900@60",position="auto",scale=1})
hl.config({animations={enabled=false},xwayland={enabled=false},input={follow_mouse=0},misc={
disable_hyprland_logo=true,disable_splash_rendering=true,disable_hyprland_guiutils_check=true}})
hl.window_rule({name="xetal-launcher",match={class="^(xetal-launcher)$"},
tag="+fusion-placement-owned",float=true,decorate=false,border_size=0})
'''
    bindings = keys.parse((SOURCE/'control_center/keybindings-defaults.conf').read_text())
    chosen = [b for b in bindings if b.args == '$menu' or b.args.startswith('xetal-switcher:')]
    menu_release_bindings = []
    for b in chosen:
        value = keys.expand(', '.join([b.mods, b.key, b.dispatcher, b.args]),
                            {'mainMod': 'SUPER', 'menu': str(profile/'scripts/launcher.sh')})
        lua = hypr_compat.binding('bind'+b.flags, value)+'\n'
        if b.args == '$menu' and b.key in ('Super_L', 'Super_R'):
            menu_release_bindings.append(lua)
        else:
            text += lua
    for value in ('SUPER, W, event, fixture-wallpaper', 'SUPER, E, event, fixture-files',
                  'SUPER, mouse:272, event, fixture-pointer',
                  'SUPER, mouse:273, event, fixture-pointer'):
        text += hypr_compat.binding('bind', value)+'\n'
    for line in (SOURCE/'hyprland.conf').read_text().splitlines():
        if line.startswith('bindin = ') and line.endswith(', event, xetal-launcher-click'):
            name, _, value = line.partition('=')
            text += hypr_compat.binding(name.strip(), value.strip())+'\n'
    text += ('hl.define_submap("hypr-control-capture", function()\n'
             + hypr_compat.binding('bind', ', Escape, submap, reset')+'\nend)\n')
    config.write_text(text)
    (report_dir/'menu-bindings.lua').write_text(''.join(menu_release_bindings))
    for name, xml in [('pointer', REPO/'tests/minimize/wlr-virtual-pointer-unstable-v1.xml'),
                      ('keyboard', REPO/'tests/native/virtual-keyboard-unstable-v1.xml')]:
        for mode, suffix in [('client-header', 'h'), ('private-code', 'c')]:
            subprocess.run(['wayland-scanner', mode, str(xml), str(report_dir/f'virtual-{name}.{suffix}')], check=True)
    flags = shlex.split(subprocess.check_output(['pkg-config', '--cflags', '--libs', 'wayland-client', 'xkbcommon'], text=True))
    subprocess.run(['cc', '-I'+str(report_dir), str(REPO/'tests/native/gesture-input.c'),
                    str(report_dir/'virtual-pointer.c'), str(report_dir/'virtual-keyboard.c'),
                    '-o', str(report_dir/'input'), *flags], check=True)
    children, logs, checks = [], [], []

    def spawn(command, **kwargs):
        log = (report_dir/f'process-{len(children)}.log').open('w'); logs.append(log)
        child = subprocess.Popen(command, env=env, stdout=log, stderr=log, **kwargs)
        children.append(child)
        return child

    def ctl(*args):
        return subprocess.check_output([str(profile/'compat/bin/hyprctl'), *args], env=env, text=True, timeout=5).strip()

    def wait(predicate, label):
        deadline = time.monotonic()+15
        while time.monotonic() < deadline:
            value = predicate()
            if value:
                return value
            if children[0].poll() is not None:
                raise RuntimeError('Private compositor exited')
            time.sleep(.05)
        raise AssertionError('Timed out: '+label)

    def record(label, passed):
        checks.append({'check': label, 'passed': bool(passed)})
        print(('PASS ' if passed else 'FAIL ')+label, flush=True)
        assert passed, label

    result = {'passed': False, 'checks': checks}
    events = socket.socket(socket.AF_UNIX)
    try:
        compositor = spawn(['/usr/bin/Hyprland', '-c', str(config)], start_new_session=True)
        ipc = wait(lambda: next(iter(runtime.glob('hypr/*/.socket.sock')), None), 'compositor')
        env['HYPRLAND_INSTANCE_SIGNATURE'] = ipc.parent.name
        env['WAYLAND_DISPLAY'] = str(wait(lambda: next((p for p in runtime.glob('wayland-*') if p.is_socket()), None), 'display'))
        assert_seat_isolated(compositor.pid, report_dir/'process-0.log')
        record('Private compositor configuration is valid', not ctl('configerrors'))
        for group in ('mice', 'keyboards'):
            for device in json.loads(ctl('-j', 'devices'))[group]:
                assert ctl('eval', hypr_compat.call('device', {'name': device['name'], 'enabled': False})) == 'ok'
        events.connect(str(ipc.parent/'.socket2.sock')); events.setblocking(False)
        menu = spawn([sys.executable, str(profile/'launcher/placement.py'), '--preload'])
        wait(lambda: (ipc.parent/'xetal-launcher.sock').is_socket(), 'menu preload')
        gesture = subprocess.Popen([str(report_dir/'input'), '1280', '900'], env=env,
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        children.append(gesture)

        def send(command):
            gesture.stdin.write(command+'\n'); gesture.stdin.flush()
            assert gesture.stdout.readline().strip() == 'ok'
            time.sleep(.07)

        def key(code, pressed):
            send(f'key {code} {int(pressed)}')

        def visible():
            return any(c['class'] == 'xetal-launcher' and c.get('mapped') for c in json.loads(ctl('-j', 'clients')))

        def event_text():
            data = b''
            while select.select([events], [], [], .02)[0]:
                data += events.recv(65536)
            return data.decode()

        for alt_key in (56, 100):
            event_text()
            key(alt_key, True); key(15, True); key(15, False); key(alt_key, False)
            output = [line for line in event_text().splitlines() if line.startswith('custom>>xetal-switcher:')]
            record(f'Alt {alt_key} cycles and commits',
                   output == ['custom>>xetal-switcher:next', 'custom>>xetal-switcher:commit'])
        assert len(menu_release_bindings) == 2
        assert ctl('eval', ''.join(menu_release_bindings)) == 'ok'

        for super_key in (125, 126):
            key(super_key, True); time.sleep(.35)
            record(f'Super {super_key}: holding does not open', not visible())
            key(super_key, False); wait(visible, 'menu opens on release')
            record(f'Super {super_key}: release opens', True)
            key(super_key, True); record(f'Super {super_key}: holding keeps menu open', visible())
            key(super_key, False); wait(lambda: not visible(), 'menu closes on release')
            record(f'Super {super_key}: release closes', True)

        for super_key in (125, 126):
            for other, name in ((17, 'W'), (18, 'E'), (15, 'Tab'), (45, 'unbound X')):
                for modifier_first in (False, True):
                    event_text()
                    key(super_key, True); key(other, True)
                    key(super_key if modifier_first else other, False)
                    key(other if modifier_first else super_key, False)
                    time.sleep(.3)
                    record(f'Super {super_key}+{name}, Super released {"first" if modifier_first else "last"}: menu stays closed', not visible())
                    output = event_text()
                    if name == 'Tab':
                        checks[-1]['events'] = output.splitlines()
                        observed = [line for line in output.splitlines() if line.startswith('custom>>xetal-switcher:')]
                        record('Super+Tab leaves the switcher closed', not observed)
        for other, name in ((42, 'Shift'), (29, 'Ctrl'), (56, 'Alt')):
            key(125, True); key(other, True); key(other, False); key(125, False); time.sleep(.3)
            record('Super+'+name+' does not open menu', not visible())
        for button in ('button', 'right'):
            key(125, True); send(button+' 1'); send('move 800 600'); send(button+' 0'); key(125, False); time.sleep(.3)
            record('Super pointer gesture does not open menu: '+button, not visible())
        assert ctl('dispatch', 'submap', 'hypr-control-capture') == 'ok'
        key(125, True); key(125, False); time.sleep(.3)
        record('Shortcut recording submap suppresses Start menu', not visible())
        key(1, True); key(1, False)
        key(125, True); key(125, False); wait(visible, 'menu after other shortcuts')
        record('Bare Super still opens after other shortcuts', True)
        key(125, True); key(125, False); wait(lambda: not visible(), 'final close')

        # Exercise actual hover focus and clicks on another Wayland window.
        # The global click observers are the same non-consuming bindings shipped
        # in hyprland.conf, including clicks on wallpaper which keep Qt active.
        assert ctl('eval', 'hl.config({input={follow_mouse=1}})') == 'ok'
        monitor = json.loads(ctl('-j', 'monitors'))[0]
        width = round(monitor['width']/monitor['scale'])
        height = round(monitor['height']/monitor['scale'])
        send(f'size {width} {height}')
        outside_point = f'move {width-20} {height-20}'
        fixture = report_dir/'outside-window.py'
        clicks = report_dir/'outside-clicks.txt'
        fixture.write_text('''from pathlib import Path
import sys
from PyQt6.QtWidgets import QApplication, QWidget
class Window(QWidget):
    def mousePressEvent(self, event):
        with Path(sys.argv[1]).open('a') as log:
            log.write(str(event.button().value)+'\\n')
        super().mousePressEvent(event)
app=QApplication([])
app.setApplicationName('fusion-menu-fixture')
app.setDesktopFileName('fusion-menu-fixture')
window=Window()
window.setWindowTitle('Start menu outside fixture')
window.show()
app.exec()
''')
        outside = spawn([sys.executable, str(fixture), str(clicks)])
        other = wait(lambda: next((c for c in json.loads(ctl('-j', 'clients')) if c.get('pid') == outside.pid), None), 'outside fixture')
        target = 'address:'+other['address']
        for action, argument in (('setfloating', target), ('resizewindowpixel', f'exact {width} {height},'+target),
                                 ('movewindowpixel', 'exact 0 0,'+target)):
            assert ctl('dispatch', action, argument) == 'ok'

        def open_menu():
            assert not visible()
            key(125, True); key(125, False); wait(visible, 'open for pointer test')
            time.sleep(.8)

        def bar_toggle():
            subprocess.run([str(profile/'scripts/launcher.sh'), '--from-bar'], env=env, check=True, timeout=5)

        open_menu()
        client = next(c for c in json.loads(ctl('-j', 'clients')) if c['class'] == 'xetal-launcher')
        inside = f'move {client["at"][0]+client["size"][0]//2} {client["at"][1]+5}'
        send(inside); time.sleep(.2)
        send(outside_point)
        result['hover'] = {name: json.loads(ctl('-j', name)) for name in ('monitors', 'cursorpos', 'clients', 'activewindow')}
        wait(lambda: json.loads(ctl('-j', 'activewindow')).get('address') == other['address'], 'hover focuses outside window')
        time.sleep(.8)
        record('Moving onto another window changes focus without closing Apps', visible())
        send(inside); send('button 1'); send('button 0'); time.sleep(.3)
        record('Clicking inside Apps keeps it open', visible())
        send(outside_point); time.sleep(.3)
        key(125, True); key(125, False); wait(lambda: not visible(), 'Super closes unfocused menu')
        record('Super closes Apps after pointer and focus leave', True)
        for button in ('button', 'right'):
            open_menu(); send(outside_point); time.sleep(.3)
            send(button+' 1'); send(button+' 0')
            wait(lambda: not visible(), 'outside '+button+' click')
            record('Outside '+button+' click closes Apps', True)
        record('Outside clicks also reach the underlying application', clicks.exists() and clicks.read_text().splitlines() == ['1', '2'])
        open_menu(); send(outside_point); time.sleep(.3)
        bar_toggle(); wait(lambda: not visible(), 'bar toggles unfocused menu closed')
        record('Start button command closes Apps after focus leaves', True)
        bar_toggle(); wait(visible, 'bar reopens')
        time.sleep(.8)
        # Waybar issues its toggle on release, after an outside mouse press.
        send(outside_point)
        send('button 1'); wait(lambda: not visible(), 'bar press dismissal')
        send('button 0'); bar_toggle(); time.sleep(.4)
        record('Start button press and release do not reopen the menu', not visible())
        outside.terminate(); outside.wait(timeout=4)
        open_menu(); send(outside_point); time.sleep(.8)
        record('Moving over wallpaper keeps Apps open', visible())
        send('button 1'); send('button 0'); wait(lambda: not visible(), 'wallpaper click')
        record('Clicking wallpaper closes Apps', True)

        # Drive the resident switcher with the same bindings and real Wayland clients.
        first = spawn([sys.executable, str(fixture), str(clicks)])
        second = spawn([sys.executable, str(fixture), str(clicks)])
        def address(child):
            return next((c['address'] for c in json.loads(ctl('-j', 'clients')) if c['pid'] == child.pid), None)
        a = wait(lambda: address(first), 'first application')
        b = wait(lambda: address(second), 'second application')
        switcher = spawn([sys.executable, str(profile/'switcher/app.py')])
        wait(lambda: (ipc.parent/'switcher.lock').exists(), 'resident switcher')
        def active():
            return json.loads(ctl('-j', 'activewindow')).get('address')
        def layer():
            outputs = json.loads(ctl('-j', 'layers'))
            return next((item for output in outputs.values() for item in output['levels'].get('3', [])
                         if item['namespace'] == 'fusion-task-switcher'), None)
        assert ctl('dispatch', 'focuswindow', 'address:'+a) == 'ok'
        key(56, True); key(15, True); key(15, False)
        item = wait(layer, 'switcher overlay')
        record('Switcher has no managed toplevel', not address(switcher))
        send(f"move {item['x']+item['w']//2} {item['y']+4}")
        send('button 1'); send(f"move {item['x']+item['w']//2+80} {item['y']+44}")
        record('Pointer drag keeps the overlay anchored', layer() == item)
        send('button 0'); key(1, True); key(1, False); key(56, False)
        wait(lambda: not layer() and active() == a, 'restore original focus')
        key(56, True); key(15, True); key(15, False)
        wait(layer, 'open for Escape')
        key(1, True); key(1, False); key(56, False)
        wait(lambda: not layer() and active() == a, 'Escape cancels')
        key(56, True); key(15, True); key(15, False)
        wait(layer, 'open for cycling')
        key(15, True); key(15, False)
        key(42, True); key(15, True); key(15, False); key(42, False)
        key(56, False)
        wait(lambda: not layer() and active() == b, 'forward, reverse, Alt release')
        key(100, True); key(15, True); key(100, False); key(15, False)
        wait(lambda: not layer() and active() == a, 'right Alt released before Tab')
        record('Both Alt keys, reverse cycling and Escape select the expected application', True)

        original_output = json.loads(ctl('-j', 'monitors'))[0]['name']
        second_output = 'SWITCHER-AUX'
        assert ctl('output', 'create', 'headless', second_output) == 'ok'
        wait(lambda: any(m['name'] == second_output for m in json.loads(ctl('-j', 'monitors'))), 'second output')
        path = profile/'switcher/preferences.json'
        options = json.loads(path.read_text())
        options['placement'] = 'primary'
        path.write_text(json.dumps(options))
        for output in (second_output, original_output):
            (profile/'control_center/displays.conf').write_text('# xetal-primary-monitor: '+output+'\n')
            key(56, True); key(15, True); key(15, False)
            wait(lambda: any(item['namespace'] == 'fusion-task-switcher'
                             for item in json.loads(ctl('-j', 'layers'))[output]['levels'].get('3', [])),
                 'switcher on '+output)
            key(1, True); key(1, False); key(56, False)
            wait(lambda: not layer() and active() == a, 'return from '+output)
        record('The resident overlay follows the selected monitor on subsequent openings', True)
        result['passed'] = True
    except Exception:
        result['error'] = traceback.format_exc()
        print(result['error'], flush=True)
    finally:
        events.close()
        for child in reversed(children):
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    child.kill(); child.wait()
        for log in logs:
            log.close()
        (report_dir/'result.json').write_text(json.dumps(result, indent=2)+'\n')
        shutil.rmtree(runtime)
        shutil.rmtree(home)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
