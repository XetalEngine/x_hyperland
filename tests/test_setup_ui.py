"""Run under Xvfb: real GTK choices and worker routing, with all installs faked."""
import argparse
import ctypes as C
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch

REPO=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--mode',choices=('fresh','keep','defaults'),default='fresh')
    parser.add_argument('--large',action='store_true',help='Check log expansion in a 1600x960 installer.')
    parser.add_argument('--compiler-error',action='store_true',help='Show a long compiler diagnostic after the first build.')
    parser.add_argument('--fusion-login',action='store_true',help='Exercise the optional sign-in checkbox and conditional warning.')
    options=parser.parse_args();mode=options.mode
    update=mode in ('keep','defaults');selected=mode in ('fresh','keep')
    sys.path.insert(0,str(REPO/'installer'))
    import wizard
    output=Path('/tmp/xetal-setup-preview');output.mkdir(exist_ok=True)
    with patch.object(wizard.runtime_install.policy,'installed',return_value={'version':'0.57.0','commit':'a'*40}):
        app=wizard.Wizard(update=update)
    app.log_path=Path(app.temporary.name)/'setup.log'
    g=app.g;g.lib.gtk_button_clicked.argtypes=[C.c_void_p]
    g.lib.gtk_widget_get_sensitive.argtypes=[C.c_void_p];g.lib.gtk_widget_get_sensitive.restype=C.c_int
    g.lib.gtk_label_get_text.argtypes=[C.c_void_p];g.lib.gtk_label_get_text.restype=C.c_char_p
    g.lib.gtk_button_get_label.argtypes=[C.c_void_p];g.lib.gtk_button_get_label.restype=C.c_char_p
    g.lib.gtk_widget_get_allocated_width.argtypes=[C.c_void_p];g.lib.gtk_widget_get_allocated_width.restype=C.c_int
    g.lib.gtk_widget_get_allocated_height.argtypes=[C.c_void_p];g.lib.gtk_widget_get_allocated_height.restype=C.c_int
    if options.large:
        g.lib.gtk_window_resize.argtypes=[C.c_void_p,C.c_int,C.c_int]
        g.lib.gtk_window_move.argtypes=[C.c_void_p,C.c_int,C.c_int]
        g.lib.gtk_window_resize(app.window,1600,960)
        g.lib.gtk_window_move(app.window,0,0)
    phase=0;scroll_phase=0;commands=[];failures=[];started=time.monotonic()
    class FakeProcess:
        def __init__(self,args,**kwargs):
            commands.append(args);self.attempt=len(commands)
            assert Path(args[1]).name==('update.py' if mode=='keep' else 'install.py'),args
            assert '--no-startup' not in args,args
            assert ('--fusion-login' in args)==options.fusion_login,args
            assert kwargs['env']['XETAL_SETUP_GUI']=='1'
            assert kwargs['start_new_session']
            if mode=='keep':
                assert all(flag in args for flag in ('--manual','--runtime','--activate')),args
            else:assert '--yes' in args,args
            self.stdout=self.output()
        def output(self):
            yield 'Building Control Panel with 32 parallel jobs.\n'
            for row in range(80):yield f'Build output line {row+1:02d}: checking desktop components and libraries.\n'
            if self.attempt==1:
                while not app.cancel_file.exists() and time.monotonic()-started<20:time.sleep(.01)
                if options.compiler_error:
                    yield ('Installation stopped: Build failed: theme/build.py (exit 1). '
                           '/usr/include/qt6/QtCore/qregularexpression.h:31:21: error: defining QRegularExpression, '
                           'which previously failed to be complete in a SFINAE context [-Werror=sfinae-incomplete=]\n')
                    yield 'Build output:\ncc1plus: all warnings being treated as errors\n'
                else:
                    yield 'Setup cancelled after completing the current step.\n'
        def wait(self):return 1 if self.attempt==1 else 0
    def capture(name):
        window=subprocess.check_output(['xdotool','search','--onlyvisible','--name','Hyper Fusion / Setup'],text=True).splitlines()[0]
        subprocess.run(['import','-window',window,str(output/(mode+('-large' if options.large else '')+'-'+name+'.png'))],check=True,timeout=5)
        size=(g.lib.gtk_widget_get_allocated_width(app.window),g.lib.gtk_widget_get_allocated_height(app.window))
        assert size[0]<=(1650 if options.large else 1100),(name,size)
        assert size[1]<=(1000 if options.large else 760),(name,size)
    def tick(_):
        nonlocal phase,scroll_phase
        try:
            assert time.monotonic()-started<25,'Setup UI test timed out'
            if phase==0:
                assert app.index==0;capture('welcome');app.advance()
            elif phase==1:
                assert app.index==1
                if update:assert g.lib.gtk_widget_get_sensitive(app.keep_preferences)
                else:assert app.keep_preferences is None
                g.lib.gtk_widget_get_visible.argtypes=[C.c_void_p];g.lib.gtk_widget_get_visible.restype=C.c_int
                assert not g.lib.gtk_widget_get_visible(app.login_warning)
                assert not g.toggle_button_get_active(app.fusion_login)
                g.lib.gtk_button_clicked(app.fusion_login)
                assert g.lib.gtk_widget_get_visible(app.login_warning)
                if not options.fusion_login:
                    g.lib.gtk_button_clicked(app.fusion_login)
                    assert not g.lib.gtk_widget_get_visible(app.login_warning)
                if update:
                    assert g.toggle_button_get_active(app.keep_preferences)
                    g.lib.gtk_button_clicked(app.keep_preferences)
                    assert not g.toggle_button_get_active(app.keep_preferences)
                    if selected:g.lib.gtk_button_clicked(app.keep_preferences)
            elif phase==2:
                capture('setup');app.advance()
            elif phase==3:
                assert app.index==2
                expected={'keep':'Keep existing desktop and startup preferences',
                          'defaults':'Use current desktop and startup defaults',
                          'fresh':'Welcome at login: on · desktop tour and settings'}[mode]
                assert expected in g.lib.gtk_label_get_text(app.review).decode()
                capture('review');app.previous()
                if update:assert bool(g.toggle_button_get_active(app.keep_preferences))==selected
                app.advance();app.advance()
            elif phase==4:
                assert app.busy
                assert not g.lib.gtk_widget_get_sensitive(app.next)
                assert g.lib.gtk_button_get_label(app.next).decode()=='Installing…'
                log_height=g.lib.gtk_widget_get_allocated_height(app.log_scroll)
                adjustment=app.log_adjustment
                bottom=max(0,g.adjustment_get_upper(adjustment)-g.adjustment_get_page_size(adjustment))
                value=g.adjustment_get_value(adjustment)
                if scroll_phase in (0,1,3,5):
                    assert abs(value-bottom)<2,('log did not follow output',scroll_phase,value,bottom)
                if scroll_phase==0:
                    for row in range(40):app.events.put(('line',f'Wrapped line {row}: '+('Checking libraries… '*12)))
                elif scroll_phase==1:
                    g.adjustment_set_value(adjustment,0)
                    for row in range(40):app.events.put(('line',f'Output while reading earlier messages {row}'))
                elif scroll_phase==2:
                    assert value<2 and not app.follow_log,('manual reading position moved',value)
                    g.adjustment_set_value(adjustment,bottom)
                    for row in range(800):app.events.put(('line',f'Burst output beyond the 500-line limit {row}'))
                elif scroll_phase==3:
                    assert g.text_buffer_get_line_count(app.log_buffer)==501
                    g.expander_set_expanded(app.expander,0)
                    for row in range(40):app.events.put(('line',f'Output while details are collapsed {row}'))
                elif scroll_phase==4:
                    g.expander_set_expanded(app.expander,1)
                if scroll_phase<5:
                    scroll_phase+=1;return 1
                assert log_height >= (520 if options.large else 260),log_height
                capture('progress');app.close()
                assert app.cancel_file.exists()
            elif phase==5:
                if app.busy:return 1
                assert not app.success
                if options.compiler_error:
                    assert 'QRegularExpression' in g.lib.gtk_label_get_text(app.error).decode()
                capture('failed' if options.compiler_error else 'cancelled');app.advance()
            elif phase==6:
                if app.busy:return 1
                assert app.success and app.index==4;capture('complete');app.close();return 0
            phase+=1
        except Exception as error:
            failures.append(str(error));g.main_quit();return 0
        return 1
    callback=C.CFUNCTYPE(C.c_int,C.c_void_p)(tick);g.callbacks.append(callback);g.glib.g_timeout_add(450,callback,None)
    try:
        with patch.object(wizard,'subprocess',SimpleNamespace(Popen=FakeProcess,PIPE=subprocess.PIPE,STDOUT=subprocess.STDOUT)):
            g.main()
    finally:app.temporary.cleanup()
    if failures:raise AssertionError('; '.join(failures))
    assert len(commands)==2 and commands[0]==commands[1],commands
    print('Setup UI ('+mode+'): choices, worker routing, live log follow/scrollback/trim/reopen, cancellation, retry and finish passed.')


if __name__=='__main__':main()
