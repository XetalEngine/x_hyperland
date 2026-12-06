"""Network actions use fixtures; these checks never change host networking."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QDialog, QTreeWidget
import network_backend as backend
import network_page

QT = QApplication.instance() or QApplication([])


def synchronous(work, done, failed):
    try:
        result = work()
    except Exception as error:
        failed(str(error))
    else:
        done(result)


def fixture():
    return backend.parse(
        'br0:bridge:connected:VM bridge\nenp1s0:ethernet:connected:Bridge port\n'
        'wlan0:wifi:connected:Cafe\\: Wi-Fi\nusb0:ethernet:disconnected:--\n'
        'lo:loopback:connected (externally):lo\np2p-dev-wlan0:wifi-p2p:disconnected:\n',
        'VM bridge:bridge-uuid:bridge:br0\nBridge port:port-uuid:802-3-ethernet:enp1s0\n'
        'Cafe\\: Wi-Fi:wifi-uuid:802-11-wireless:wlan0', True, 'full',
        '*:AA\\:BB\\:CC\\:DD\\:EE\\:01:Cafe\\: Wi-Fi:80:WPA2:wlan0\n'
        ':AA\\:BB\\:CC\\:DD\\:EE\\:02:Guest network:60:WPA2:wlan0\n'
        ':AA\\:BB\\:CC\\:DD\\:EE\\:03::40:WPA2:wlan0')


class NetworkPageTests(unittest.TestCase):
    def setUp(self):
        self.data = fixture()
        self.reader = patch.object(backend, 'snapshot', side_effect=lambda: copy.deepcopy(self.data))
        self.reader.start()
        self.addCleanup(self.reader.stop)
        self.launch = Mock()
        self.page = network_page.NetworkPage(synchronous, self.launch)
        self.page.refresh()

    def tearDown(self):
        self.page.timer.stop()
        self.page.terminal_timer.stop()
        self.page.close()
        self.page.deleteLater()
        QT.processEvents()

    def adapter(self, device):
        return next(d for d in self.data['adapters'] if d['device'] == device)

    def test_add_vpn_offers_native_wireguard_and_preserves_import_filename(self):
        self.page.add_vpn.click()
        dialog = self.page.findChild(network_page.AddVpnDialog)
        self.assertIsNotNone(dialog)
        dialog.kind.setCurrentIndex(dialog.kind.findData('wireguard'))
        dialog.create.click()
        self.launch.assert_called_once_with(['nm-connection-editor', '--create', '--type', 'wireguard'], isolated=True)
        dialog = network_page.AddVpnDialog(self.page, self.launch)
        filename = "/tmp/Work VPN's profile.conf"
        with patch.object(network_page.QFileDialog, 'getOpenFileName', return_value=(filename, '')):
            dialog.import_profile.click()
        self.launch.assert_called_with(['nm-connection-editor', '--import', filename], isolated=True)

    def test_vpn_import_cancel_does_nothing_and_launch_failure_stays_visible(self):
        dialog = network_page.AddVpnDialog(self.page, self.launch)
        dialog.open()
        with patch.object(network_page.QFileDialog, 'getOpenFileName', return_value=('', '')):
            dialog.import_profile.click()
        self.launch.assert_not_called()
        self.assertTrue(dialog.isVisible())
        self.launch.side_effect = FileNotFoundError('nm-connection-editor is missing')
        dialog.create.click()
        self.assertTrue(dialog.isVisible())
        self.assertIn('nm-connection-editor is missing', dialog.error.text())
        dialog.reject()

    def test_icons_distinguish_status_and_system_adapters_stay_unavailable(self):
        self.assertEqual(self.page.devices.count(), 4)
        online = network_page.adapter_icon(self.adapter('enp1s0')).pixmap(64, 64).toImage()
        offline = network_page.adapter_icon(self.adapter('usb0')).pixmap(64, 64).toImage()
        self.assertNotEqual(online, offline)
        self.page.system_adapters.setChecked(True)
        self.assertEqual(self.page.devices.count(), 6)
        self.assertFalse(self.adapter('lo')['can_disconnect'])
        self.assertFalse(self.adapter('p2p-dev-wlan0')['can_connect'])
        self.assertEqual(self.adapter('wlan0')['connection'], 'Cafe: Wi-Fi')
        self.assertEqual(self.adapter('wlan0')['uuid'], 'wifi-uuid')

    def test_details_columns_preserve_escaped_addresses_and_long_values(self):
        output='GENERAL.DEVICE:eth0\nGENERAL.HWADDR:AA\\:BB\\:CC\\:DD\\:EE\\:FF\nIP4.ADDRESS[1]:192.168.1.25/24\nIP6.ADDRESS[1]:fe80\\:\\:1234/64\n'
        with patch.object(backend,'run',return_value=output) as read:
            self.page.show_details(self.adapter('enp1s0'))
        read.assert_called_once_with(['-t','-f','GENERAL,IP4,IP6','device','show','enp1s0'])
        dialog=self.page.findChild(QDialog);tree=dialog.findChild(QTreeWidget)
        self.assertEqual(tree.columnCount(),2);self.assertEqual(tree.topLevelItemCount(),3)
        self.assertEqual(tree.topLevelItem(0).child(1).text(1),'AA:BB:CC:DD:EE:FF')
        self.assertEqual(tree.topLevelItem(2).child(0).text(1),'fe80::1234/64')
        self.assertEqual(tree.topLevelItem(1).child(0).text(0),'Address 1')
        dialog.close()

    def test_context_actions_disconnect_the_selected_port_not_bridge_or_wifi(self):
        menu = self.page.make_adapter_menu(self.adapter('enp1s0'))
        actions = {a.text(): a for a in menu.actions()}
        self.assertFalse(actions['Connect'].isEnabled())
        self.assertTrue(actions['Disconnect'].isEnabled())
        with patch.object(backend, 'run', return_value='Disconnected') as run:
            actions['Disconnect'].trigger()
            run.assert_called_once_with(['--wait', '15', 'device', 'disconnect', 'enp1s0'], timeout=55)
        actions['Edit connection…'].trigger()
        self.launch.assert_called_with(['nm-connection-editor', '--edit', 'port-uuid'], isolated=True)
        actions['Control Panel → Network'].trigger()
        self.assertEqual(self.launch.call_args.args[0][-2:], ['--section', 'network'])
        menu.deleteLater()

    def test_connect_offline_adapter_and_keep_selection_across_refresh(self):
        for n in range(self.page.devices.count()):
            if self.page.devices.item(n).data(network_page.ROLE)['device'] == 'usb0':
                self.page.devices.setCurrentRow(n)
        self.assertTrue(self.page.connect_button.isEnabled())
        with patch.object(backend, 'run', return_value='Connected') as run:
            self.page.connect_button.click()
            run.assert_called_once_with(['--wait', '45', 'device', 'connect', 'usb0'], timeout=55)
        self.assertEqual(self.page.selected()['device'], 'usb0')

    def test_wifi_connect_targets_exact_access_point_and_adapter(self):
        self.page.networks.selectRow(1)
        with patch.object(backend, 'run', return_value='Connected') as run:
            self.page.join_button.click()
            run.assert_called_once_with(['--wait', '45', 'device', 'wifi', 'connect',
                                         'AA:BB:CC:DD:EE:02', 'ifname', 'wlan0'], timeout=55)
        self.assertEqual(self.page.selected_network()['ssid'], 'Guest network')
        self.page.networks.selectRow(2)
        self.assertFalse(self.page.join_button.isEnabled())

    def test_password_prompt_is_only_used_when_secrets_are_missing_and_refreshes_on_exit(self):
        terminal = Mock()
        terminal.poll.return_value = None
        self.launch.return_value = terminal
        self.page.networks.selectRow(1)
        with patch.object(backend, 'run', side_effect=RuntimeError('Secrets were required, but not provided.')):
            self.page.connect_network()
        command = self.launch.call_args.args[0]
        self.assertEqual(command[command.index('-e')+1:], ['nmcli', '--ask', '--wait', '45', 'device', 'wifi', 'connect',
                                                         'AA:BB:CC:DD:EE:02', 'ifname', 'wlan0'])
        self.assertTrue(self.page.busy)
        terminal.poll.return_value = 0
        self.page.refresh()
        self.assertFalse(self.page.busy)
        self.assertIsNone(self.page.terminal)

    def test_failed_refresh_keeps_devices_and_actions_are_disabled_while_busy(self):
        with patch.object(backend, 'snapshot', side_effect=RuntimeError('NetworkManager is unavailable')):
            self.page.refresh()
        self.assertEqual(self.page.devices.count(), 4)
        self.assertIn('unavailable', self.page.status.text())
        self.page.busy = True
        menu = self.page.make_adapter_menu(self.adapter('enp1s0'))
        self.assertFalse(next(a for a in menu.actions() if a.text() == 'Disconnect').isEnabled())
        menu.deleteLater()

    def test_unavailable_radio_disables_connect_and_polling_stops_when_hidden(self):
        data = backend.parse('wlan0:wifi:unavailable:\n', '', False, 'none', '')
        self.assertEqual(data['adapters'][0]['status'], 'Wi-Fi off')
        self.assertFalse(data['adapters'][0]['can_connect'])
        self.page.resize(1000, 800)
        self.page.show(); QT.processEvents()
        self.assertTrue(self.page.timer.isActive())
        self.page.hide()
        self.assertFalse(self.page.timer.isActive())


if __name__ == '__main__':
    unittest.main()
