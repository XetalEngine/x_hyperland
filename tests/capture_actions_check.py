"""Real capture broker and Files launches on check-ram-cache's private desktop."""
import base64
import json
from pathlib import Path
import sys

from gi.repository import Gio, GLib


def check_capture_actions(profile, home, env, report, spawn, run, ctl, wait, owner, record, files_endpoint):
    bus = Gio.DBusConnection.new_for_address_sync(
        env['DBUS_SESSION_BUS_ADDRESS'],
        Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,
        None, None)
    interface = 'org.freedesktop.Notifications'
    path = '/org/freedesktop/Notifications'
    result = bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
                          'RequestName', GLib.Variant('(su)', (interface, 4)),
                          GLib.VariantType.new('(u)'), Gio.DBusCallFlags.NONE, 3000, None)
    assert result.unpack() == (1,)
    info = Gio.DBusNodeInfo.new_for_xml('''<node>
      <interface name="org.freedesktop.Notifications">
        <method name="Notify">
          <arg type="s" direction="in"/><arg type="u" direction="in"/>
          <arg type="s" direction="in"/><arg type="s" direction="in"/>
          <arg type="s" direction="in"/><arg type="as" direction="in"/>
          <arg type="a{sv}" direction="in"/><arg type="i" direction="in"/>
          <arg type="u" direction="out"/>
        </method>
        <signal name="ActionInvoked"><arg type="u"/><arg type="s"/></signal>
        <signal name="NotificationClosed"><arg type="u"/><arg type="u"/></signal>
      </interface>
    </node>''')
    notifications = {}

    def notification(connection, sender, object_path, name, method, parameters, invocation):
        ident = len(notifications) + 1
        notifications[ident] = parameters.unpack()
        invocation.return_value(GLib.Variant('(u)', (ident,)))

    registration = bus.register_object(path, info.interfaces[0], notification, None, None)

    def until(predicate, description):
        def tick():
            context = GLib.MainContext.default()
            while context.pending(): context.iteration(False)
            return predicate()
        return wait(tick, description)

    def windows():
        return [window for window in json.loads(ctl('-j', 'clients'))
                if window['class'] == 'xetal-files-external' and window.get('mapped')]

    def running(pid):
        try: return (Path('/proc')/str(pid)/'stat').read_text().rsplit(')', 1)[1].split()[0] != 'Z'
        except FileNotFoundError: return False

    fixtures = {}
    for kind, directory, filename in (
        ('screenshot', 'Screenshot fixture', 'Screenshot # 100% $(literal) & sample.png'),
        ('recording', 'Recording fixture', 'Recording # 100% $(literal) & sample.mp4'),
    ):
        folder = home/'Captures'/directory
        folder.mkdir(parents=True)
        fixtures[kind] = folder/filename
        fixtures[kind].write_bytes(base64.b64decode(
            'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aV1kAAAAASUVORK5CYII='
        ) if kind == 'screenshot' else b'Capture action fixture; no playback requested.\n')

    try:
        spawn([str(profile/'scripts/files.sh'), '--preload'])
        cached_pid = until(lambda: owner(files_endpoint), 'prepared Files owner')
        record('Capture test starts with a hidden cached browser', not windows())
        for cached in (True, False):
            mode = 'cached' if cached else 'uncached'
            if not cached:
                (profile/'control_center/state/ram-cache/files.off').touch()
                until(lambda: owner(files_endpoint) is None, 'cached browser retirement')
            for kind, action in (('screenshot', 'folder-open'), ('recording', 'folder-open'), ('recording', 'default')):
                capture = fixtures[kind]
                ident = len(notifications) + 1
                spawn([sys.executable, str(profile/'scripts/screenshot-notify.py'),
                       str(capture), kind.title()+' saved', *(['--recording'] if kind == 'recording' else [])])
                until(lambda: ident in notifications, 'capture notification received')
                assert action in notifications[ident][5]
                # Expired banners remain actionable in history as well.
                bus.emit_signal(None, path, interface, 'NotificationClosed', GLib.Variant('(uu)', (ident, 1)))
                bus.emit_signal(None, path, interface, 'ActionInvoked', GLib.Variant('(us)', (ident, action)))
                bus.flush_sync(None)
                window = until(lambda: next(iter(windows()), None), kind+' action opens Files')
                assert capture.parent.name in window['title'], window
                assert window['pid'] != cached_pid
                if cached: assert owner(files_endpoint) == cached_pid
                record(f'{mode}: {kind} {action} opens its folder with the external window role')
                run(['grim', str(report/f'{mode}-{kind}-{action}.png')])
                ctl('dispatch', 'closewindow', 'address:'+window['address'])
                until(lambda: not windows() and not running(window['pid']), 'external Files exits after close')
                record(f'{mode}: {kind} {action} exits normally when closed')
    finally:
        bus.unregister_object(registration)
        bus.close_sync(None)
