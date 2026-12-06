"""Real pointer drags in a disposable X server; no live windows are activated."""
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import time
from PIL import Image

ROOT=Path(__file__).resolve().parent


def wait(check, message):
    deadline=time.monotonic()+6
    while time.monotonic()<deadline:
        result=check()
        if result:return result
        time.sleep(.05)
    raise AssertionError(message)


def run():
    with tempfile.TemporaryDirectory(prefix='fusion-task-order-') as temporary:
        path=Path(temporary)
        (path/'helper.py').write_text("print('{}')\n")
        (path/'activate.py').write_text("from pathlib import Path\nimport sys\nwith Path(__file__).with_name('actions').open('a') as f:f.write(sys.argv[1]+'\\n')\n")
        (path/'minimize.conf').write_text('enabled=1\npresentation=waybar\neffect=none\nwaybar_text=1\n')
        (path/'current.colors').write_text('[Colors:Window]\nDecorationFocus=60,140,220\n')
        binary=path/'check'
        flags=shlex.split(subprocess.check_output(['pkg-config','--cflags','--libs','gtk+-3.0','gtk-layer-shell-0','gio-unix-2.0','json-glib-1.0'],text=True))
        subprocess.run(['cc','-g','-Wall','-Wextra','-Werror','-Wno-unused-parameter',str(ROOT/'test-taskbar-order.c'),'-o',str(binary),*flags,'-lm'],check=True)
        log=(path/'test.log').open('w+')
        process=subprocess.Popen([str(binary),str(path)],stdout=log,stderr=log,env=dict(os.environ,G_DEBUG='fatal-warnings',NO_AT_BRIDGE='1'))
        def xdo(*args):return subprocess.check_output(['xdotool',*map(str,args)],text=True).strip()
        def report():return json.loads((path/'report.json').read_text())
        def order():return [b['address'] for b in report()['buttons']]
        def expect(values):wait(lambda:order()==values,'Unexpected window order: '+str(order()))
        def command(value):
            target=path/'command';target.write_text(value)
            wait(lambda:not target.exists(),'Command was not consumed');time.sleep(.12)
            wait(lambda:not report()['animating'] and not report()['pending'],'Layout animation did not settle')
        def point(address,portion=.5):
            b=next(b for b in report()['buttons'] if b['address']==address)
            return b['x']+round(b['width']*portion),b['y']+b['height']//2
        try:
            window=wait(lambda:subprocess.run(['xdotool','search','--name','^Fusion task reorder test$'],capture_output=True,text=True).stdout.strip(),'Test window did not appear')
            wait(lambda:(path/'report.json').exists(),'No report');time.sleep(.3)
            frames=[]
            def drag(source,target,after=True,cancel=False,during=None):
                x,y=point(source);end,ey=point(target,.8 if after else .15)
                xdo('mousemove','--window',window,x,y);xdo('mousedown',1);time.sleep(.1)
                for step in range(x,end,5 if end>x else -5):
                    xdo('mousemove','--window',window,step,y);time.sleep(.012)
                    frames.append(report())
                xdo('mousemove','--window',window,end,ey);time.sleep(.2)
                if during:during()
                if cancel:xdo('key','Escape')
                xdo('mouseup',1);time.sleep(.2)
                wait(lambda:not report()['dragging'] and not report()['animating'] and not report()['pending'],'Drag did not settle')
            expect(['0x10','0x20','0x30'])
            before=next(b['x'] for b in report()['buttons'] if b['address']=='0x20')
            input_offset=report()['buttons'][0]['event_x']-report()['buttons'][0]['x']
            drag('0x10','0x30');expect(['0x20','0x30','0x10'])
            after=next(b['x'] for b in report()['buttons'] if b['address']=='0x20')
            intermediate={b['x'] for frame in frames if frame['dragging'] for b in frame['buttons']
                          if b['address']=='0x20' and after<b['x']<before}
            assert len(intermediate)>=2,('Neighbors did not slide through intermediate positions while dragging',intermediate)
            assert all(abs(b['event_x']-b['x']-input_offset)<=1 for frame in frames for b in frame['buttons']),'Input regions did not follow animated buttons'
            assert any(frame['dragging'] and [b['address'] for b in frame['buttons']]!=['0x10','0x20','0x30'] for frame in frames),'Order did not preview before release'
            with Image.open(path/'line.png').convert('RGB') as picture:
                edge=picture.width-2 if (path/'line-side').read_text()=='after' else 2
                assert picture.getpixel((edge,picture.height//2))==(60,140,220),'Insertion line does not match theme accent'
            drag('0x10','0x20',after=False);expect(['0x10','0x20','0x30'])
            drag('0x10','0x30',cancel=True);expect(['0x10','0x20','0x30'])
            wait(lambda:not report()['animating'],'Cancel animation did not settle')
            assert [row['address'] for row in json.loads((path/'xetal-waybar-order-0.json').read_text())]==['0x10','0x20','0x30'],'Canceled preview was saved'
            command('motion-off');frames.clear();drag('0x10','0x30');expect(['0x20','0x30','0x10'])
            assert not any(frame['animating'] for frame in frames),'Reduced-motion setting was ignored'
            drag('0x10','0x20',after=False);expect(['0x10','0x20','0x30']);command('motion-on')
            assert not (path/'actions').exists(),'Dragging activated an app'
            x,y=point('0x20');xdo('mousemove','--window',window,x,y);xdo('click',1)
            wait(lambda:(path/'actions').exists(),'Normal click did not activate');assert (path/'actions').read_text()=='0x20\n'
            xdo('click',3);time.sleep(.15);xdo('key','Escape')
            command('minimize');drag('0x10','0x30');expect(['0x20','0x30','0x10'])
            for action in ('restore','focus','rename','restart'):
                command(action);expect(['0x20','0x30','0x10'])
            saved=path/'xetal-waybar-order-0.json';assert saved.stat().st_mode&0o777==0o600
            assert [row['address'] for row in json.loads(saved.read_text())]==order()
            command('new');expect(['0x20','0x30','0x10','0x40'])
            command('narrow')
            edge=report()['width']-5
            x,y=point('0x20');xdo('mousemove','--window',window,x,y);xdo('mousedown',1)
            for step in range(x,edge,5):
                xdo('mousemove','--window',window,step,y);time.sleep(.015)
            xdo('mousemove','--window',window,edge,y)
            wait(lambda:report()['scroll']>=report()['upper']-report()['width']-1 and report()['scroll']>30,'Dragging at the edge did not scroll the strip')
            xdo('mouseup',1);expect(['0x30','0x10','0x40','0x20'])
            command('wide');command('restart');drag('0x20','0x30',after=False)
            expect(['0x20','0x30','0x10','0x40'])
            command('close');expect(['0x20','0x10','0x40'])
            command('reuse');expect(['0x20','0x40','0x10'])
            command('icons');drag('0x10','0x20',after=False);expect(['0x10','0x20','0x40'])
            drag('0x10','0x40',during=lambda:command('close-source'));expect(['0x20','0x40'])
            assert (path/'actions').read_text()=='0x20\n','Reordering restored/activated a window'
            saved.write_text('{broken');command('restart');expect(['0x20','0x40'])
            drag('0x20','0x40',during=lambda:command('restart'));expect(['0x20','0x40'])
            assert process.poll() is None
            print('PASS: live animated reorder, intermediate positions, reduced motion, theme insertion line, edge scrolling/drop, cancellation/rollback, click/menu, minimized windows, restart persistence, additions, closures, PID reuse and teardown during drag')
        finally:
            if sys.exc_info()[0] and process.poll() is None and (path/'report.json').exists():
                print('Final fixture state:',report())
                print('Recent frames:',frames[-8:])
            if process.poll() is None:process.terminate()
            process.wait(timeout=5);log.seek(0);output=log.read();log.close()
            if output:print(output)
            assert process.returncode==0,process.returncode


if __name__=='__main__':run()
