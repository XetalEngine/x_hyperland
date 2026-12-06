# Network and VPN connections

Open **Fusion Settings → Network → Add VPN Connection…**. Choose OpenVPN,
WireGuard, OpenConnect / Cisco AnyConnect or L2TP / IPsec, then **Create
connection…**. **Other installed VPN types…** opens NetworkManager's plugin
picker. **Import VPN profile…** accepts OpenVPN `.ovpn`, WireGuard `.conf`,
and other formats supported by installed plugins. The editor opens for review;
opening or canceling this flow does not save or connect a VPN.

Use **Saved connections / VPN** to edit existing connections. NetworkManager
stores the profiles and handles authentication; Fusion Settings does not keep
a second copy of VPN passwords or configuration.

## Keep VPN support in every installation

The missing VPN section in the connection editor was caused by installing
`nm-connection-editor` without its VPN editor plugins. Installing NetworkManager
or a service-only plugin is not enough to populate that picker.

[`installer/dependencies.py`](../installer/dependencies.py) includes
`networkmanager-openvpn`, `networkmanager-openconnect`, and
`networkmanager-l2tp` in the Arch/CachyOS desktop package recipe. These include
the GUI editors and their service dependencies. WireGuard is handled natively
by NetworkManager and its connection editor. The dependency check explicitly
checks the GUI packages, so an older installation requests foreground Setup
before an update activates. Passive update checks do not install packages.

Both ISO install paths and offline package collection consume the bundled
desktop's `dependencies.PACKAGES['arch']`. Build new online/offline releases
from the updated source and regenerate their offline package closure; an older
frozen source or package snapshot does not acquire these additions automatically.
Do not mark existing ISO manifests updated without rebuilding and verifying
their actual contents.

After adding plugins to an already running desktop, close and reopen the
Network Connections editor so its cached plugin list is reloaded.

```sh
QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s config/hypr/control_center -p test_network_page.py -v
python3 -m unittest discover -s tests -p test_installer.py -v
python3 -m unittest discover -s tests -p test_update_dependencies.py -v
```

Plugin architecture: [NetworkManager VPN support](https://networkmanager.dev/docs/vpn/).
