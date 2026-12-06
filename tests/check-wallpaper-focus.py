#!/usr/bin/env python3
"""Verify cold/cached wallpaper focus and wheel input on a private compositor.

Usage: python3 tests/check-wallpaper-focus.py /tmp/new-report-directory
Also exercises the native GTK Waybar menu. Never uses the host input seat.
"""
import json,os,pathlib,subprocess,sys,tempfile,time
REPO=pathlib.Path(__file__).resolve().parents[1];SOURCE=REPO/'config/hypr'
sys.path.insert(0,str(REPO/'tests'))
from nested_session import nested_environment,assert_seat_isolated
root=pathlib.Path(sys.argv[1]).resolve();root.mkdir(parents=True,exist_ok=False);runtime=pathlib.Path(tempfile.mkdtemp(prefix='fp-',dir='/tmp'));home=root/'home';home.mkdir()
parent=pathlib.Path(os.environ['WAYLAND_DISPLAY'])
if not parent.is_absolute():parent=pathlib.Path(os.environ['XDG_RUNTIME_DIR'])/parent
env=nested_environment({k:v for k,v in os.environ.items() if k not in ('DISPLAY','DBUS_SESSION_BUS_ADDRESS','HYPRLAND_INSTANCE_SIGNATURE','HL_INITIAL_WORKSPACE_TOKEN','HL_EXEC_RULE_TOKEN','XDG_ACTIVATION_TOKEN')})
env.update(HOME=str(home),XDG_RUNTIME_DIR=str(runtime),XDG_CONFIG_HOME=str(home/'.config'),XDG_CACHE_HOME=str(home/'.cache'),XDG_STATE_HOME=str(home/'.local/state'),WAYLAND_DISPLAY=str(parent),AQ_BACKENDS='wayland',QT_QPA_PLATFORM='wayland',QT_QPA_PLATFORMTHEME='',QT_PLUGIN_PATH='',QT_STYLE_OVERRIDE='Fusion',GDK_BACKEND='wayland',PATH=str(SOURCE/'compat/bin')+':/usr/bin:/bin',XETAL_HYPRLAND_LUA='1')
config=root/'hyprland.lua';config.write_text('hl.monitor({output="",mode="1280x900@60",position="auto",scale=1})\nhl.config({animations={enabled=false},xwayland={enabled=false},input={follow_mouse=0},misc={disable_hyprland_logo=true,disable_splash_rendering=true,disable_hyprland_guiutils_check=true}})\n')
children=[]
def spawn(args,name):
 with (root/(name+'.log')).open('w') as log:p=subprocess.Popen(list(map(str,args)),env=env,stdout=log,stderr=log)
 children.append(p);return p
def wait(fn):
 end=time.monotonic()+20
 while time.monotonic()<end:
  try:
   v=fn()
   if v:return v
  except (OSError,ValueError):pass
  time.sleep(.05)
 raise RuntimeError('Timed out: '+str(root))
def ctl(*args):return subprocess.check_output([str(SOURCE/'compat/bin/hyprctl'),*args],env=env,text=True,timeout=4).strip()
def active():return json.loads(ctl('-j','activewindow')).get('title')
try:
 bus=subprocess.Popen(['dbus-daemon','--session','--nofork','--print-address=1'],env=env,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True);children.append(bus);env['DBUS_SESSION_BUS_ADDRESS']=bus.stdout.readline().strip()
 compositor=spawn(['/usr/bin/Hyprland','-c',config],'compositor')
 ipc=wait(lambda:next(iter(runtime.glob('hypr/*/.socket.sock')),None));env['HYPRLAND_INSTANCE_SIGNATURE']=ipc.parent.name
 env['WAYLAND_DISPLAY']=str(wait(lambda:next((p for p in runtime.glob('wayland-*') if p.is_socket()),None)))
 assert_seat_isolated(compositor.pid,root/'compositor.log')
 client=root/'client.py';client.write_text("""import json,pathlib,sys
from unittest.mock import patch
sys.path[:0]=[str(pathlib.Path(sys.argv[1])),str(pathlib.Path(sys.argv[1])/'theme'),str(pathlib.Path(sys.argv[1])/'control_center')]
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication,QWidget
from wallpaper import browser,library
app=QApplication([]);app.setQuitOnLastWindowClosed(False)
report=pathlib.Path(sys.argv[2]);owner=QWidget();owner.setWindowTitle('Focus owner');owner.show()
with patch.object(browser.Browser,'scan'):
 win=browser.Browser(preview=True,style='window')
win.pictures=[library.Picture(str(library.ROOT/'modern'/f'workstation-{i}.png'),'Modern') for i in (1,2,3)];win.filter();win.resize(720,600)
last=''
def tick():
 global last
 file=report/'command'
 action=file.read_text() if file.exists() else ''
 if action!=last:
  last=action
  if action.startswith('show'):browser.show_browser(win)
  elif action=='hide':win.hide()
 point=win.carousel.mapToGlobal(win.carousel.rect().center())
 (report/'state.json').write_text(json.dumps({'index':win.carousel.index,'visible':win.isVisible(),'point':[point.x(),point.y()]}))
timer=QTimer();timer.timeout.connect(tick);timer.start(40)
app.exec()
""")
 spawn([sys.executable,client,SOURCE,root],'client');wait(lambda:active()=='Focus owner')
 (root/'command').write_text('show1');wait(lambda:active()=='Wallpapers')
 print('PASS: cold wallpaper selector focuses in click-to-focus mode',flush=True)
 (root/'command').write_text('hide');wait(lambda:not json.loads((root/'state.json').read_text())['visible'])
 ctl('dispatch','focuswindow','title:^Focus owner$');wait(lambda:active()=='Focus owner')
 (root/'command').write_text('show2');wait(lambda:active()=='Wallpapers')
 print('PASS: cached wallpaper selector focuses immediately',flush=True)
 protocol=REPO/'tests/minimize/wlr-virtual-pointer-unstable-v1.xml'
 subprocess.run(['wayland-scanner','client-header',protocol,root/'virtual-pointer.h'],check=True)
 subprocess.run(['wayland-scanner','private-code',protocol,root/'virtual-pointer.c'],check=True)
 flags=subprocess.check_output(['pkg-config','--cflags','--libs','wayland-client'],text=True).split()
 subprocess.run(['cc','-I'+str(root),str(REPO/'tests/minimize/pointer.c'),str(root/'virtual-pointer.c'),'-o',str(root/'pointer'),*flags],check=True)
 s=json.loads((root/'state.json').read_text());mon=json.loads(ctl('-j','monitors'))[0];x,y=s['point']
 subprocess.run([str(root/'pointer'),str(x),str(y),str(mon['width']),str(mon['height']),'1'],env=env,check=True)
 wait(lambda:json.loads((root/'state.json').read_text())['index']!=s['index'])
 print('PASS: wheel changes wallpaper before any click',flush=True)
 subprocess.run([sys.executable,str(SOURCE/'waybar/options/test_options.py'),'--native'],env=env,check=True,timeout=40)
 print('PASS: native Waybar context-menu tests',flush=True)
 print('REPORT '+str(root),flush=True)
finally:
 for p in reversed(children):
  if p.poll() is None:
   p.terminate()
   try:p.wait(timeout=4)
   except subprocess.TimeoutExpired:p.kill();p.wait()
