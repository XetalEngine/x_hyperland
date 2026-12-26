#!/usr/bin/env python3
"""Measure real Wayland browser menus from the last open frame through dismissal.

Usage: python3 tests/check-popup-fade.py WINDOW_MEMORY_SO MINIMIZE_SO OUTPUT_DIR
Requires a parent Wayland session, Firefox, Brave, grim, Pillow and NumPy.
"""
import argparse
import io
import json
import os
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import tempfile
import time

import numpy as np
from PIL import Image
from nested_session import assert_seat_isolated, nested_environment

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO/'config/hypr'), str(REPO/'config/hypr/compat')]
from effects.minimize import model
import hypr_compat


def build_input(root):
    sources = []
    for name, xml in [('virtual-pointer', REPO/'tests/minimize/wlr-virtual-pointer-unstable-v1.xml'),
                      ('virtual-keyboard', REPO/'tests/native/virtual-keyboard-unstable-v1.xml')]:
        source = root/(name+'.c')
        subprocess.run(['wayland-scanner', 'client-header', xml, root/(name+'.h')], check=True)
        subprocess.run(['wayland-scanner', 'private-code', xml, source], check=True)
        sources.append(source)
    flags = shlex.split(subprocess.check_output(['pkg-config', '--cflags', '--libs', 'wayland-client', 'xkbcommon'], text=True))
    subprocess.run(['cc', '-I'+str(root), REPO/'tests/native/gesture-input.c', *sources, '-o', root/'input', *flags], check=True)


def browser_command(app, root, page):
    profile = root/app
    profile.mkdir()
    if app == 'firefox':
        (profile/'user.js').write_text('''user_pref("browser.shell.checkDefaultBrowser", false);
user_pref("browser.startup.homepage_override.mstone", "ignore");
user_pref("browser.aboutwelcome.enabled", false);
user_pref("browser.tabs.inTitlebar", 1);
''')
        return [app, '--no-remote', '--profile', profile, '--new-window', page.as_uri()]
    (profile/'Default').mkdir()
    (profile/'Default/Preferences').write_text(json.dumps({'browser': {'custom_chrome_frame': True}}))
    return [app, '--user-data-dir='+str(profile), '--ozone-platform=wayland', '--no-first-run',
            '--no-default-browser-check', '--disable-background-networking', '--disable-sync',
            '--disable-component-update', '--disable-default-apps', '--password-store=basic', page.as_uri()]


def displacement(opened, fading):
    # Correlate menu edges against the mapped frame. As shadow pixels fade, a
    # simple threshold on the bounding box would mistake that for movement.
    result = []
    for axis in (1, 0):
        def edges(pixels):
            return np.abs(np.diff(pixels, axis=axis)).sum(axis=(1-axis, 2))
        reference, sample = edges(opened), edges(fading)
        result.append(int(np.argmax(np.correlate(sample, reference, 'full')) - (len(reference)-1)))
    return tuple(result)


def stop(process):
    if process.poll() is None:
        os.killpg(process.pid, signal.SIGTERM)
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()


def check(root, plugins, runtime, scale):
    home = root/'home'
    home.mkdir()
    parent = Path(os.environ['XDG_RUNTIME_DIR'])/os.environ['WAYLAND_DISPLAY']
    config = root/'minimize.conf'
    config.write_text(model.encode(model.DEFAULTS))
    env = nested_environment({k: v for k, v in os.environ.items() if not k.startswith(('HYPRLAND_INSTANCE', 'XETAL_'))})
    env.pop('DISPLAY', None)
    env.update(HOME=str(home), XDG_CONFIG_HOME=str(home/'.config'), XDG_DATA_HOME=str(home/'.local/share'),
               XDG_CACHE_HOME=str(home/'.cache'), XDG_STATE_HOME=str(home/'.local/state'),
               XDG_RUNTIME_DIR=str(runtime), WAYLAND_DISPLAY=str(parent), AQ_BACKENDS='wayland',
               DBUS_SESSION_BUS_ADDRESS='unix:path='+str(runtime/'test-bus'), GSETTINGS_BACKEND='memory',
               MOZ_ENABLE_WAYLAND='1', GDK_BACKEND='wayland', XETAL_MINIMIZE_CONFIG=str(config))
    conf = root/'hyprland.conf'
    width, height = round(1280*scale), round(900*scale)
    conf.write_text(f'''monitor = ,800x450@60,auto,1
monitor = POPUP,{width}x{height}@60,0x0,{scale}
misc:disable_hyprland_logo = true
misc:disable_splash_rendering = true
misc:disable_hyprland_guiutils_check = true
decoration:blur:enabled = false
decoration:shadow:enabled = false
animations:enabled = true
bezier = steady,0,0,1,1
animation = windows,0,1,steady
animation = workspaces,0,1,steady
animation = fadePopupsIn,1,1,steady
animation = fadePopupsOut,1,14,steady
xwayland:enabled = false
''')
    modern = hypr_compat.uses_lua()
    if modern:
        conf = root/'hyprland.lua'
        conf.write_text(hypr_compat.Renderer(root).render())
    page = root/'page.html'
    page.write_text('<title>Popup fade test</title><style>body {background:#184c68}</style>')
    build_input(root)
    children = []

    def spawn(args, log, **kwargs):
        with (root/log).open('w') as stream:
            child = subprocess.Popen(args, env=env, stderr=stream, stdout=kwargs.pop('stdout', stream),
                                     start_new_session=True, **kwargs)
        children.append(child)
        return child

    def wait(predicate, timeout=15):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            assert compositor.poll() is None, 'Nested compositor exited'
            value = predicate()
            if value:
                return value
            time.sleep(.05)
        raise TimeoutError('Nested compositor or browser did not become ready')

    def ctl(*args):
        return subprocess.check_output(['hyprctl', *args], env=env, text=True, timeout=15).strip()

    def dispatch(action, target):
        args = [hypr_compat.dispatcher(action, target)] if modern else [action, target]
        assert ctl('dispatch', *args) == 'ok', (action, target)

    def input_event(command):
        pointer.stdin.write(command+'\n')
        pointer.stdin.flush()
        assert pointer.stdout.readline().strip() == 'ok', command

    def frame(name, crop):
        data = subprocess.check_output(['grim', '-o', 'POPUP', '-t', 'ppm', '-'], env=env, timeout=10)
        image = Image.open(io.BytesIO(data)).convert('RGB').crop(crop)
        image.save(root/(name+'.png'))
        return np.asarray(image, dtype=np.float32)

    def output():
        return next((m for m in json.loads(ctl('-j', 'monitors')) if m['name'] == 'POPUP'
                     and m['scale'] == scale and m['width'] > 0 and m['height'] > 0), None)

    try:
        compositor = spawn(['Hyprland', '-c', conf], 'compositor.log')
        socket = wait(lambda: next(runtime.glob('hypr/*/.socket.sock'), None))
        env.update(HYPRLAND_INSTANCE_SIGNATURE=socket.parent.name,
                   WAYLAND_DISPLAY=str(wait(lambda: next((p for p in runtime.glob('wayland-*') if p.is_socket()), None))))
        assert_seat_isolated(compositor.pid, root/'compositor.log')
        # Aquamarine 0.15 gives newly created headless outputs a zero-sized mode.
        backend = 'headless' if modern else 'wayland'
        assert ctl('output', 'create', backend, 'POPUP') == 'ok'
        wait(output)
        dispatch('focusmonitor', 'POPUP')
        for monitor in json.loads(ctl('-j', 'monitors')):
            if monitor['name'] != 'POPUP':
                assert ctl('output', 'remove', monitor['name']) == 'ok'
        for plugin in plugins:
            assert ctl('plugin', 'load', str(plugin)) == 'ok', plugin
        monitor = wait(output)
        logical_width, logical_height = round(monitor['width']/scale), round(monitor['height']/scale)
        pointer = spawn([root/'input', str(logical_width), str(logical_height)], 'input.log',
                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        for app in ('firefox', 'brave'):
            browser = spawn(browser_command(app, root, page), app+'.log')
            window = wait(lambda: next((w for w in json.loads(ctl('-j', 'clients')) if app in w['class'].lower()
                                      and 'Popup fade test' in w['title']), None), 40)
            assert not window['xwayland']
            address = 'address:'+window['address']
            dispatch('setfloating', address)
            dispatch('resizewindowpixel', 'exact 780 530,'+address)
            dispatch('movewindowpixel', 'exact 80 100,'+address)
            dispatch('focuswindow', address)
            time.sleep(.8)
            placed = next(w for w in json.loads(ctl('-j', 'clients')) if w['address'] == window['address'])
            x, y = placed['at'][0] - monitor['x'], placed['at'][1] - monitor['y']
            click_x = min(x+placed['size'][0]-40, logical_width-35)
            click_y = min(y+placed['size'][1]-100, logical_height-35)
            input_event('move 32 45')
            input_event(f'move {click_x} {click_y}')
            time.sleep(.3)
            # The blank page and monitor background are static behind the menu.
            crop = (max(0, round((click_x-420)*scale)), max(0, round((y+65)*scale)), monitor['width'], monitor['height'])
            before = frame(app+'-before', crop)
            input_event('right 1')
            time.sleep(.08)
            input_event('right 0')
            time.sleep(.5)
            opened = frame(app+'-open', crop) - before
            assert np.abs(opened).mean() > 2, app+' menu did not open'
            input_event('key 1 1')
            input_event('key 1 0')
            start = time.monotonic()
            strengths = []
            for index, elapsed in enumerate((.18, .52, .90, 1.8)):
                time.sleep(max(0, start + elapsed - time.monotonic()))
                fading = frame(f'{app}-dismiss-{index}', crop) - before
                strengths.append(float(np.abs(fading).sum()/np.abs(opened).sum()))
                if index < 3:
                    shift = displacement(opened, fading)
                    assert shift == (0, 0), (app, elapsed, shift)
            assert .98 > strengths[0] > strengths[1] > strengths[2] > .05 and strengths[3] < .015, (app, strengths)
            print(app, 'faded in place and disappeared', flush=True)
            stop(browser)
    finally:
        for process in reversed(children):
            stop(process)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('window_memory', type=Path)
    parser.add_argument('minimize', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--scale', type=float, choices=(1, 1.25, 2), default=1)
    args = parser.parse_args()
    plugins = [p.resolve(strict=True) for p in (args.window_memory, args.minimize)]
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix='pf-') as directory:
        check(output, plugins, Path(directory), args.scale)
