#!/usr/bin/env python3
"""Check native FileManager1 routing on a private D-Bus session."""
import json
import hashlib
import os
from pathlib import Path
import socket
import signal
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from gi.repository import Gio, GLib
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shortcut_metadata import metadata_file


def check(binary):
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    name = 'org.freedesktop.FileManager1'
    def dbus(method, signature, arguments, reply):
        return bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus',
            'org.freedesktop.DBus', method, GLib.Variant(signature, arguments),
            GLib.VariantType.new(reply), Gio.DBusCallFlags.NONE, 1000, None).unpack()[0]
    def owns_name():
        return dbus('NameHasOwner', '(s)', (name,), '(b)')
    def owner_pid():
        return dbus('GetConnectionUnixProcessID', '(s)', (name,), '(u)') if owns_name() else None
    def wait_for(predicate, description):
        deadline = time.monotonic()+8
        while time.monotonic()<deadline:
            while GLib.MainContext.default().pending(): GLib.MainContext.default().iteration(False)
            if predicate(): return
            time.sleep(.025)
        raise RuntimeError(description)
    if owns_name():
        raise RuntimeError('Run this check on a fresh private D-Bus session.')
    # Trashed fixtures and their private HOME must share a filesystem. Never
    # let a temporary /tmp mount route fixtures into the user's real Trash.
    with tempfile.TemporaryDirectory(prefix='fusion-folder-routing-', dir=Path.home()/'.cache') as directory:
        root = Path(directory)
        (root/'scripts').mkdir()
        (root/'file_manager').mkdir()
        for helper in ('transfer_worker.py', 'transfer_authority.py', 'transfer_io.py', 'transfer_pending.py'):
            shutil.copy2(Path(__file__).resolve().parent/helper, root/'file_manager'/helper)
        (root/'commands').mkdir()
        (root/'file_manager/automount.json').write_text(json.dumps(dict(version=1, volumes={
            'fixture-usb': dict(filesystem='ext4', enabled=True, revision=1)})))
        def inventory(sequence):
            (root/'inventory.json').write_text(json.dumps(dict(blockdevices=[dict(
                path='/dev/fixture', type='disk', tran='usb', **{'disk-seq': sequence},
                children=[dict(path='/dev/fixture1', type='part', fstype='ext4', uuid='fixture-usb')])]
                if sequence else [])))
        inventory(1)
        for command_name, script in {
            'lsblk': "print((root/'inventory.json').read_text())\n",
            'udisksctl': "with (root/'mounts.jsonl').open('a') as f:f.write(json.dumps(sys.argv[1:])+'\\n')\n",
            'kitty': "(root/'terminal.json').write_text(json.dumps([str(Path.cwd()), sys.argv[1:]]))\n",
        }.items():
            command = root/'commands'/command_name
            command.write_text('#!/usr/bin/python3\nimport json,sys\nfrom pathlib import Path\n'
                               'root=Path(__file__).resolve().parents[1]\n' + script)
            command.chmod(0o700)
        def mounts():
            try:
                return [json.loads(line) for line in (root/'mounts.jsonl').read_text().splitlines()]
            except (FileNotFoundError, ValueError):
                return []
        (root/'choice').write_text('Fusion Files')
        handler = root/'scripts/file-manager.sh'
        handler.write_text('''#!/usr/bin/python3
import json,os,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
with (root/'calls.jsonl').open('a') as log:
    log.write(json.dumps(dict(choice=(root/'choice').read_text(),arguments=sys.argv[1:],
        token=os.environ.get('XDG_ACTIVATION_TOKEN',''),startup=os.environ.get('DESKTOP_STARTUP_ID','')))+'\\n')
''')
        handler.chmod(0o700)
        files_handler = root/'scripts/files.sh'
        files_handler.write_text(handler.read_text().replace("'calls.jsonl'", "'desktop-calls.jsonl'"))
        files_handler.chmod(0o700)
        burner_handler = root/'scripts/control-panel.sh'
        burner_handler.write_text(handler.read_text().replace("'calls.jsonl'", "'burner-calls.jsonl'"))
        burner_handler.chmod(0o700)
        env = dict(os.environ, HOME=str(root), QT_QPA_PLATFORM='offscreen', QT_QPA_PLATFORMTHEME='',
                   XETAL_FILES_ROOT=str(root), HYPRLAND_INSTANCE_SIGNATURE='fixture',
                   PATH=str(root/'commands')+os.pathsep+os.environ['PATH'],
                   XDG_ACTIVATION_TOKEN='stale-token', DESKTOP_STARTUP_ID='stale-startup')
        for key in ('XDG_CONFIG_HOME','XDG_DATA_HOME','XDG_CACHE_HOME','XDG_STATE_HOME','XDG_RUNTIME_DIR'):
            path = root/key.lower(); path.mkdir(mode=0o700); env[key] = str(path)
        # These handlers exercise the same GIO launch path as a desktop icon.
        (root/'file_manager/applications.py').symlink_to(Path(__file__).with_name('applications.py').resolve())
        (root/'file_manager/shortcut_launch.py').symlink_to(Path(__file__).with_name('shortcut_launch.py').resolve())
        app_dir = Path(env['XDG_DATA_HOME'])/'applications'
        app_dir.mkdir()
        recorder = root/'record-edit.py'
        recorder.write_text("import json,sys\nfrom pathlib import Path\nPath(__file__).with_name('edited.json').write_text(json.dumps(sys.argv[1:]))\n")
        (app_dir/'fixture-editor.desktop').write_text(
            '[Desktop Entry]\nType=Application\nName=Fixture editor\nExec=/usr/bin/python3 "' + str(recorder) + '" %F\nMimeType=text/plain;\n')
        (app_dir/'fixture-browser.desktop').write_text(
            '[Desktop Entry]\nType=Application\nName=Fixture browser\nExec=/usr/bin/true %U\nMimeType=text/html;\n')
        (Path(env['XDG_CONFIG_HOME'])/'mimeapps.list').write_text(
            '[Default Applications]\ntext/plain=fixture-editor.desktop;\ntext/html=fixture-browser.desktop;\n')
        instance = Path(env['XDG_RUNTIME_DIR'])/'hypr/fixture'
        instance.mkdir(parents=True)
        control = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        control.bind(str(instance/'.socket.sock'))
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        listener.bind(str(instance/'.socket2.sock'))
        listener.listen(8); listener.settimeout(5)
        processes, connections = [], []
        def start():
            process = subprocess.Popen([str(binary), '--service'], env=env)
            processes.append(process)
            connection, _ = listener.accept(); connections.append(connection)
            return process, connection
        def logout(process, connection):
            connection.shutdown(socket.SHUT_RDWR); connection.close()
            assert process.wait(timeout=5) == 0
        process, connection = start()
        try:
            wait_for(lambda: owner_pid()==process.pid, 'The native folder service did not start.')
            wait_for(lambda: len(mounts())==1, 'Auto mount did not run with all Files windows closed.')
            assert mounts()[0]==['mount', '-b', '/dev/disk/by-uuid/fixture-usb']
            desktop_name = 'org.xetal.FusionFiles.Desktop.s'+hashlib.sha256(b'fixture').hexdigest()[:24]
            signals = []
            subscription = bus.signal_subscribe(desktop_name, 'org.xetal.FusionFiles.Desktop1', None,
                '/org/xetal/FusionFiles/Desktop', None, Gio.DBusSignalFlags.NONE,
                lambda _b,_s,_p,_i,signal,values,_d: signals.append((signal, values.unpack())), None)
            def desktop(method, signature, arguments, reply="(b)"):
                return bus.call_sync(desktop_name, '/org/xetal/FusionFiles/Desktop',
                    'org.xetal.FusionFiles.Desktop1', method, GLib.Variant(signature, arguments),
                    GLib.VariantType.new(reply), Gio.DBusCallFlags.NONE, 3000, None).unpack()[0]
            source = root/'Desktop'; source.mkdir()
            target = root/'Target'; target.mkdir()
            program = target/'utility.py'
            program.write_text('#!/usr/bin/env python3\n')
            program.chmod(0o755)
            shortcut = source/'Run utility'
            shortcut.symlink_to('../Target/utility.py')
            terminal = root/'terminal.json'
            def open_shortcut(from_menu):
                if from_menu:
                    menu = json.loads(desktop('Menu', '(as)', ([shortcut.as_uri()],), '(s)'))
                    run = next(row for row in menu if row.get('local') == 'execute')
                    assert desktop('MenuAction', '(s)', (run['action'],))
                else:
                    assert desktop('Open', '(asb)', ([shortcut.as_uri()], False))
            for from_menu in (False, True):
                open_shortcut(from_menu)
                wait_for(terminal.exists, 'Desktop shortcut did not open a terminal.')
                assert json.loads(terminal.read_text()) == [
                    str(target), ['--hold', '--directory', str(target), '-e', '/usr/bin/env', 'python3', str(program)]]
                terminal.unlink()
            profiles = Path(env['XDG_DATA_HOME'])/'hyperfusion/shortcuts'
            profiles.mkdir(parents=True)
            profile = metadata_file(shortcut, profiles, '.json')
            directory = target/'custom working folder'; directory.mkdir()
            marker = directory/'opened.json'
            program.write_text('#!/usr/bin/python3\nimport json, os, sys\nfrom pathlib import Path\n'
                               'Path("opened.json").write_text(json.dumps([os.getcwd(), os.environ["PWD"], sys.argv[1:]]))\n')
            arguments = ['argument with spaces', 'literal $(name); 100%']
            profile.write_text(json.dumps(dict(version=1, overrides=dict(directory=str(directory), terminal=False,
                command=shlex.join([str(program), *arguments]).replace('%', '%%')))))
            for from_menu in (False, True):
                open_shortcut(from_menu)
                wait_for(marker.exists, 'Customized shortcut did not run in its chosen folder.')
                assert json.loads(marker.read_text()) == [str(directory), str(directory), arguments]
                assert not terminal.exists()
                marker.unlink()
            profile.unlink()
            directory.rmdir()
            shortcut.unlink(); program.unlink()
            filename = 'notes # 100% café.txt'
            (source/filename).write_text('desktop transfer fixture')
            menu=json.loads(desktop('Menu','(as)', ([(source/filename).as_uri()],), '(s)'))
            assert any(row['name']=='7-Zip' and row.get('children') for row in menu), menu
            assert {'open','copy','cut','rename','properties','copyPath'} <= {row.get('local') for row in menu}
            ordered = [row.get('local') or row['name'] for row in menu if not row.get('separator')]
            assert 'newFolder' not in ordered and 'paste' not in ordered, ordered
            assert ordered.index('7-Zip') < ordered.index('cut'), ordered
            assert ordered[-2:] == ['rename', 'properties'], ordered
            choices = json.loads(desktop('NewEntries', '()', (), '(s)'))
            assert [row['name'] for row in choices] == ['Folder', 'Text document'], choices
            settings = root/'file_manager/state/templates.json'; settings.parent.mkdir(exist_ok=True)
            settings.write_text(json.dumps(dict(version=1, entries=[dict(id='note', name='Project notes',
                filename='Notes.md', kind='text', text='# Project\n', enabled=True)])))
            choices = json.loads(desktop('NewEntries', '()', (), '(s)'))
            assert [row['id'] for row in choices] == ['folder', 'text', 'note'], choices
            settings.unlink()
            assert len(json.loads(desktop('NewEntries', '()', (), '(s)'))) == 2
            assert not desktop('CreateNewWithPlacement', '(sss)', (source.as_uri(), 'missing-template', 'invalid'))
            assert not desktop('CreateNewWithPlacement', '(sss)', ('computer:/', 'text', 'invalid'))
            old=next(row['action'] for row in menu if row.get('local')=='properties')
            folder_menu = json.loads(desktop('Menu','(as)', ([source.as_uri()],), '(s)'))
            assert any(row.get('local') == 'paste' for row in folder_menu)
            assert not any(row.get('local') == 'newFolder' for row in folder_menu)
            assert not desktop('MenuAction','(s)', (old,)), 'Stale menus must not act on a new selection'
            iso = source/"Installer's #1.ISO"
            iso.touch()
            def selected_menu(*paths):
                return json.loads(desktop('Menu', '(as)', ([path.as_uri() for path in paths],), '(s)'))
            html = source/"notes #1.html"; html.write_text('<!doctype html><title>Example</title>')
            data = source/'data.json'; data.write_text('{"value":1}')
            text_menu = selected_menu(html, data)
            edit = next(row for row in text_menu if row.get('local') == 'edit')
            assert edit['name'] == 'Edit' and desktop('MenuAction', '(s)', (edit['action'],))
            receipt = root/'edited.json'
            wait_for(lambda: receipt.exists() and receipt.stat().st_size, 'Desktop Edit did not open the text editor.')
            assert json.loads(receipt.read_text()) == [str(html), str(data)]
            assert not any(row.get('local') == 'edit' for row in selected_menu(iso, html))
            assert not any(row.get('local') == 'edit' for row in folder_menu)
            iso_menu = selected_menu(iso)
            names = [row.get('local') or row['name'] for row in iso_menu if not row.get('separator')]
            assert names[names.index('7-Zip')+1] == 'burnIso' and names.index('burnIso') < names.index('cut'), names
            burn = next(row for row in iso_menu if row.get('name') == 'Burn ISO…')
            assert desktop('MenuAction','(s)', (burn['action'],))
            calls = root/'burner-calls.jsonl'
            wait_for(calls.exists, 'ISO Burner did not open from the desktop.')
            assert json.loads(calls.read_text())['arguments'] == ['--section','iso-burner','--iso-file',str(iso)]
            directory = source/'directory.iso'
            directory.mkdir()
            for selection in [(directory,), (source/filename,), (iso, source/filename)]:
                assert not any(row.get('name') == 'Burn ISO…' for row in selected_menu(*selection))
            def properties_processes():
                matches = []
                for entry in Path('/proc').iterdir():
                    if not entry.name.isdigit(): continue
                    try:
                        argv = (entry/'cmdline').read_bytes().split(b'\0')
                        if (len(argv) > 3 and argv[0] == os.fsencode(binary) and argv[1] == b'--properties'
                                and os.fsencode(source.as_uri()) in argv):
                            matches.append((int(entry.name), [os.fsdecode(arg) for arg in argv if arg]))
                    except (OSError, ValueError): pass
                return matches
            def check_properties_request(invoke):
                try:
                    invoke()
                    wait_for(lambda: bool(properties_processes()), 'Desktop Properties did not open its dedicated dialog.')
                    pid, argv = properties_processes()[0]
                    assert argv[1:] == ['--properties', '--', source.as_uri(), (source/filename).as_uri()], argv
                    assert owner_pid() == process.pid, 'Properties must not take over the folder service.'
                finally:
                    for pid, _argv in properties_processes():
                        try: os.kill(pid, signal.SIGTERM)
                        except ProcessLookupError: pass
                    wait_for(lambda: not properties_processes(), 'The Properties fixture did not close.')
            assert not desktop('Properties', '(as)', (['relative-file'],))
            check_properties_request(lambda: desktop('Properties', '(as)', ([source.as_uri(), (source/filename).as_uri()],)))
            check_properties_request(lambda: bus.call_sync(name, '/org/freedesktop/FileManager1', name,
                'ShowItemProperties', GLib.Variant('(ass)', ([source.as_uri(), (source/filename).as_uri()], '')),
                None, Gio.DBusCallFlags.NONE, 3000, None))
            assert desktop('TransferWithPlacement', '(assbs)', ([(source/filename).as_uri()], target.as_uri(), True, 'copy-origin'))
            wait_for(lambda: (target/filename).exists(), 'Desktop copy did not reach the Files transfer engine.')
            wait_for(lambda: ('PlacementFinished', ('copy-origin',)) in signals, 'Copy placement context was not completed.')
            assert ('PlacementTarget', ('copy-origin', (target/filename).as_uri())) in signals
            assert (source/filename).read_text() == (target/filename).read_text()
            links = root/'Shortcuts'; links.mkdir()
            assert desktop('LinkWithPlacement', '(asss)', ([(source/filename).as_uri(), source.as_uri()], links.as_uri(), 'link-origin'))
            wait_for(lambda: ('PlacementFinished', ('link-origin',)) in signals, 'Shortcut placement did not complete.')
            assert (links/filename).is_symlink() and (links/filename).resolve() == source/filename
            assert (links/source.name).is_symlink() and (links/source.name).resolve() == source
            assert ('PlacementTarget', ('link-origin', (links/filename).as_uri())) in signals
            assert not desktop('LinkWithPlacement', '(asss)', ([source.as_uri()], 'computer:/', 'invalid'))
            moved = root/'Moved'; moved.mkdir()
            assert desktop('TransferWithPlacement', '(assbs)', ([(target/filename).as_uri()], moved.as_uri(), False, 'move-origin'))
            wait_for(lambda: (moved/filename).exists() and not (target/filename).exists(), 'Desktop move did not complete.')
            wait_for(lambda: ('PlacementFinished', ('move-origin',)) in signals, 'Move placement context was not completed.')
            assert ('PlacementTarget', ('move-origin', (moved/filename).as_uri())) in signals
            assert not desktop('Transfer', '(assb)', (['not-a-uri'], target.as_uri(), False))
            assert desktop('Open', '(asb)', ([source.as_uri()], False))
            wait_for(lambda: (root/'desktop-calls.jsonl').exists(), 'Desktop folder did not launch Fusion Files.')
            opened = json.loads((root/'desktop-calls.jsonl').read_text().splitlines()[0])
            assert opened['arguments'] == ['--external', '--new-window', source.as_uri()]
            assert desktop('Open', '(asb)', (['trash:/'], False))
            wait_for(lambda: len((root/'desktop-calls.jsonl').read_text().splitlines()) == 2, 'Trash did not open.')
            assert json.loads((root/'desktop-calls.jsonl').read_text().splitlines()[1])['arguments'] == ['--external', '--new-window', 'trash:/']
            assert not desktop('Trash', '(as)', (['trash:/'],))
            assert not desktop('Transfer', '(assb)', (['trash:/'], target.as_uri(), False))
            assert not desktop('RenameTo', '(ss)', ((source/filename).as_uri(), '../escape'))
            renamed = source/'renamed # café.txt'
            assert desktop('RenameTo', '(ss)', ((source/filename).as_uri(), renamed.name))
            wait_for(lambda: renamed.exists(), 'Inline rename did not complete.')
            assert renamed.read_text() == 'desktop transfer fixture'
            (source/'existing.txt').write_text('keep destination')
            assert desktop('RenameTo', '(ss)', (renamed.as_uri(), 'existing.txt'))
            wait_for(lambda: any(s == 'RenameFinished' and v[0] == renamed.as_uri() for s,v in signals), 'Rename collision did not finish.')
            assert any(s == 'RenameFinished' and v[0] == renamed.as_uri() and not v[2] for s,v in signals)
            assert (source/'existing.txt').read_text() == 'keep destination' and renamed.exists()
            assert desktop('Trash', '(as)', ([renamed.as_uri()],))
            wait_for(lambda: any(s == 'TrashFinished' for s,v in signals), 'Trash completion signal missing.')
            result = next(v for s,v in signals if s == 'TrashFinished')
            assert result == ([renamed.as_uri()], [renamed.as_uri()], True), result
            assert not renamed.exists()
            trash = Path(env['XDG_DATA_HOME'])/'Trash'
            assert (trash/'files'/renamed.name).read_text() == 'desktop transfer fixture'
            wait_for(lambda: ('TrashStateChanged', (True,)) in signals, 'Full Trash state missing.')
            (root/'file_manager/state').mkdir(exist_ok=True)
            (root/'file_manager/state/settings.ini').write_text('[General]\ntrashAnimation=false\n')
            signals.clear()
            second = source/'existing.txt'
            assert desktop('Trash', '(as)', ([second.as_uri()],))
            wait_for(lambda: any(s == 'TrashFinished' for s,v in signals), 'Second Trash completion missing.')
            assert next(v for s,v in signals if s == 'TrashFinished') == ([second.as_uri()], [second.as_uri()], False)
            assert (trash/'files'/second.name).read_text() == 'keep destination'
            bus.signal_unsubscribe(subscription)
            uri = (root/'screen # 100% $(literal).png').as_uri()
            def invoke(method, urls, token=''):
                bus.call_sync(name, '/org/freedesktop/FileManager1',
                    name, method, GLib.Variant('(ass)', (urls, token)),
                    None, Gio.DBusCallFlags.NONE, 3000, None)
            def calls(count):
                deadline = time.monotonic()+5
                while time.monotonic()<deadline:
                    try:
                        rows = [json.loads(line) for line in (root/'calls.jsonl').read_text().splitlines()]
                    except (FileNotFoundError, ValueError):
                        rows = []
                    if len(rows)==count:
                        return rows
                    time.sleep(.025)
                raise RuntimeError('Folder request did not reach the selected handler.')
            invoke('ShowItems', [uri, 'relative-path-is-not-a-uri'], 'request-token')
            assert calls(1)==[dict(choice='Fusion Files',arguments=['--external','--select',uri],
                                   token='request-token',startup='request-token')]
            (root/'choice').write_text('Another file manager')
            invoke('ShowFolders', [root.as_uri(), 'smb://server/share/folder%20name'])
            assert calls(2)[-1]==dict(choice='Another file manager',
                arguments=['--external',root.as_uri(),'smb://server/share/folder%20name'], token='', startup='')
            duplicate, duplicate_connection = start()
            assert duplicate.wait(timeout=5)==0
            assert owner_pid()==process.pid
            duplicate_connection.close()
            logout(process, connection)
            wait_for(lambda: not owns_name(), 'Logout did not release the folder service.')
            assert not dbus('NameHasOwner', '(s)', (desktop_name,), '(b)')

            # Do not steal an existing manager's protected name or open a window
            # because registration failed. Queue, then take over when it exits.
            assert dbus('RequestName', '(su)', (name, 4), '(u)')==1
            process, connection = start()
            wait_for(lambda: len(dbus('ListQueuedOwners', '(s)', (name,), '(as)'))==2,
                     'The resident service did not wait for the existing owner.')
            assert owner_pid()==os.getpid() and process.poll() is None
            dbus('ReleaseName', '(s)', (name,), '(u)')
            wait_for(lambda: owner_pid()==process.pid, 'The queued service did not acquire the name.')
            assert len(mounts())==1, 'Restarting the router must not repeat a mount attempt.'
            invoke('ShowItems', [uri])
            assert calls(3)[-1]['arguments']==['--external','--select',uri]
            logout(process, connection)
            wait_for(lambda: not owns_name(), 'The queued service survived logout.')

            # Ordinary Fusion windows allow the resident service to replace
            # their temporary registration without closing any windows.
            assert dbus('RequestName', '(su)', (name, 1 | 4), '(u)')==1
            process, connection = start()
            wait_for(lambda: owner_pid()==process.pid, 'The temporary registration was not replaced.')
            dbus('ReleaseName', '(s)', (name,), '(u)')
            inventory(2)
            wait_for(lambda: len(mounts())==2, 'A USB reconnect did not mount in the background.')
            logout(process, connection)
            wait_for(lambda: not owns_name(), 'The replacement service survived logout.')
            inventory(3)
            assert len(mounts())==2
            outside = dict(env); outside.pop('HYPRLAND_INSTANCE_SIGNATURE')
            assert subprocess.run([str(binary), '--service'], env=outside, timeout=5).returncode==1
            assert not owns_name()
            print('PASS: routing, dedicated Properties requests, desktop copy/move, inline rename and collision protection, private Trash and success signals, animation preference, floating folder requests, service ownership, Auto mount and logout.')
        finally:
            for process in processes:
                if process.poll() is None:
                    process.terminate()
                    try: process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill(); process.wait()
            for connection in connections: connection.close()
            listener.close()
            control.close()


if __name__ == '__main__':
    check(Path(sys.argv[1]).resolve())
