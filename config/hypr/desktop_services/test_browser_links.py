import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

if __package__:
    from . import browser_links as links
else:
    import browser_links as links


def window(address, app, monitor, history, workspace='2'):
    return dict(address=address, mapped=True, **{'class': app}, monitor=monitor, focusHistoryID=history,
                workspace={'name': workspace})


def desktop(path, wm_class='Firefox'):
    path.write_text('[Desktop Entry]\nType=Application\nName=My browser\nName[pt_BR]=Navegador\n'
                    'Exec=/bin/true --profile Work %U\nStartupWMClass='+wm_class+'\n'
                    'MimeType=x-scheme-handler/http;x-scheme-handler/https;\nActions=Private;\n'
                    '\n[Desktop Action Private]\nName=Private\nExec=/bin/true --private\n')
    return links.Gio.DesktopAppInfo.new_from_filename(str(path))


class BrowserLinkTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.directory = self.root/'applications'; self.directory.mkdir()
        self.app = desktop(self.root/'org.mozilla.firefox.desktop')
        self.classes = links.window_classes(self.app)

    def test_primary_then_recent_only_within_the_selected_browser(self):
        private_app = window('0x1', 'firefox-pwa-123', 1, 0)
        secondary = window('0x2', 'firefox', 2, 1)
        recent = window('0x3', 'org.mozilla.firefox', 1, 4)
        older = window('0x4', 'Firefox', 1, -1)
        hidden = dict(recent, address='0x5', mapped=False)
        minimized = window('0x6', 'firefox', 1, 2, 'special:xetal-minimized-ws-2')
        clients = [private_app, secondary, older, recent, hidden, minimized]
        self.assertIs(links.preferred_window(clients, self.classes, 1), recent)
        self.assertIs(links.preferred_window([secondary, minimized], self.classes, 1), minimized)
        self.assertIs(links.preferred_window([private_app, secondary], self.classes, 1), secondary)
        self.assertIsNone(links.preferred_window([private_app, hidden], self.classes, 1))

    def test_focus_existing_workspace_or_prepare_primary_for_a_cold_launch(self):
        monitors = [dict(name='main', id=1), dict(name='side', id=2, focused=True)]
        client = window('0xaa', 'firefox', 2, 0, '12')
        hypr = Mock()
        hypr.query.side_effect = [monitors, [client], monitors, [], monitors, []]
        with patch.object(links, 'activate') as activate:
            self.assertEqual(links.reveal(hypr, self.app, 'main'), '0xaa')
            activate.assert_called_once_with(hypr, '0xaa')
        hypr.dispatch.assert_not_called()
        links.reveal(hypr, self.app, 'main')
        links.reveal(hypr, self.app, 'side')
        hypr.dispatch.assert_called_once_with('focusmonitor', 'main')

    def test_entries_keep_actual_browser_id_actions_and_localized_names(self):
        original = Path(self.app.get_filename()).read_bytes()
        target = self.directory/self.app.get_id()
        with patch.object(links.Gio.AppInfo, 'get_default_for_uri_scheme', return_value=self.app) as get:
            links.refresh_entries(self.directory)
            entry = links.desktop_file(target)
            self.assertEqual(links.source_of(entry), self.app.get_filename())
            self.assertEqual(entry.get_string('Desktop Action Private', 'Exec'), '/bin/true --private')
            self.assertEqual(entry.get_locale_string(links.GROUP, 'Name', 'pt_BR'), 'Navegador')
            self.assertFalse(entry.get_boolean(links.GROUP, 'DBusActivatable'))
            self.assertTrue(entry.get_string(links.GROUP, 'Exec').endswith(' %U'))
            mtime = target.stat().st_mtime_ns
            get.return_value = links.Gio.DesktopAppInfo.new_from_filename(str(target))
            links.refresh_entries(self.directory)
            self.assertEqual(target.stat().st_mtime_ns, mtime)
            other = desktop(self.root/'other.desktop', 'Other')
            get.return_value = other
            links.refresh_entries(self.directory)
            self.assertFalse(target.exists())
            self.assertTrue((self.directory/'other.desktop').exists())
            self.assertEqual(Path(self.app.get_filename()).read_bytes(), original)
            # Removing the installed original retires the generated entry too.
            get.return_value = links.Gio.DesktopAppInfo.new_from_filename(str(self.directory/'other.desktop'))
            Path(other.get_filename()).unlink()
            links.refresh_entries(self.directory)
            self.assertFalse((self.directory/'other.desktop').exists())

    def test_existing_unmanaged_entry_is_preserved(self):
        destination = self.directory/self.app.get_id()
        destination.write_text('[Desktop Entry]\nType=Application\nName=Custom\nExec=/bin/true\n')
        original = destination.read_bytes()
        with patch.object(links.Gio.AppInfo,'get_default_for_uri_scheme',return_value=self.app):
            links.refresh_entries(self.directory)
        self.assertEqual(destination.read_bytes(), original)

    def test_web_arguments_are_delivered_exactly_once_and_other_actions_keep_focus(self):
        app = Mock(); app.get_string.return_value = None; app.launch_uris.return_value = True
        urls = ['https://example.invalid/a%2Fb?x=a%26b#frag', 'http://example.invalid/+']
        with patch.object(links, 'prepare', return_value=None) as prepare:
            self.assertTrue(links.open_desktop(app, urls))
            prepare.assert_called_once_with(app, track=True)
            app.launch_uris.assert_called_once_with(urls, None)
            for args in ([], ['file:///tmp/page.html'], ['mailto:person@example.invalid']):
                prepare.reset_mock(); app.launch_uris.reset_mock()
                self.assertTrue(links.open_desktop(app, args))
                prepare.assert_not_called()
                app.launch_uris.assert_called_once_with(args, None)

    def test_other_desktop_sessions_are_not_activated(self):
        with patch.dict(os.environ, {'XDG_CURRENT_DESKTOP': 'KDE', 'HYPRLAND_INSTANCE_SIGNATURE': 'other-login'}):
            self.assertIsNone(links.session_hypr())

    def test_follow_tab_routed_away_from_private_window_unless_user_switched(self):
        private = dict(window('0xa', 'firefox', 1, 0), title='Private browsing')
        normal = dict(window('0xb', 'firefox', 2, 1), title='First tab')
        for foreground in (private['address'], '0xc'):
            with self.subTest(foreground=foreground):
                hypr = Mock(root=self.root)
                hypr.query.side_effect = [
                    {'address': private['address']}, {'id': 2}, [private, normal],
                    [private, dict(normal, title='New tab')], {'address': foreground}, [private, normal],
                ]
                with patch.object(links.socket, 'socket') as sock, patch.object(links, 'activate') as activate:
                    event = sock.return_value
                    event.recv.return_value = b'windowtitlev2>>b,New tab\n'
                    polls = [([event], [], []), ([], [], [])]
                    with patch.object(links.select, 'select', side_effect=polls):
                        links.Delivery(hypr, self.app, private['address']).follow()
                    if foreground == private['address']:
                        activate.assert_called_once_with(hypr, normal['address'])
                    else:
                        activate.assert_not_called()
                    event.close.assert_called_once_with()


if __name__ == '__main__':
    unittest.main()
