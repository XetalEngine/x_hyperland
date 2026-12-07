"""Adapter icons, scoped connection actions and Wi-Fi discovery for Settings."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from language.fusion_language import tr as tr_ui

from PyQt6.QtCore import Qt, QTimer, QSize, QRect, QPointF
from PyQt6.QtGui import QColor, QIcon, QPainter, QPalette, QPen, QPixmap, QFont
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QCheckBox, QListWidget, QListWidgetItem, QListView, QAbstractItemView,
    QStyledItemDelegate, QStyle, QTableWidget, QTableWidgetItem, QHeaderView,
    QMenu, QDialog, QDialogButtonBox, QTreeWidget, QTreeWidgetItem, QScrollArea, QFrame, QApplication,
    QComboBox, QFileDialog)

import network_backend as backend

ROOT = Path(__file__).resolve().parents[1]
ROLE = Qt.ItemDataRole.UserRole


def text(value, name=''):
    label = QLabel(value)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setObjectName(name)
    label.setWordWrap(True)
    return label


def adapter_icon(adapter):
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setOpacity(1 if adapter['connected'] else .4)
    QIcon.fromTheme('computer', QIcon.fromTheme('network-wired')).paint(painter, QRect(0, 0, 58, 58))
    painter.setOpacity(1)
    color = QColor('#39b981' if adapter['connected'] else '#e8ad48' if adapter['changing'] else '#df6e82')
    painter.setPen(QPen(QColor('#202430'), 2))
    painter.setBrush(color)
    painter.drawEllipse(QPointF(52, 51), 10, 10)
    painter.setPen(QPen(QColor('white'), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    if adapter['connected']:
        painter.drawLine(QPointF(47, 51), QPointF(51, 55))
        painter.drawLine(QPointF(51, 55), QPointF(57, 48))
    elif adapter['changing']:
        painter.drawLine(QPointF(52, 45), QPointF(52, 51))
        painter.drawLine(QPointF(52, 51), QPointF(56, 51))
    else:
        painter.drawLine(QPointF(48, 47), QPointF(56, 55))
        painter.drawLine(QPointF(56, 47), QPointF(48, 55))
    painter.end()
    return QIcon(pixmap)


class AdapterDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return QSize(310, max(112, option.fontMetrics.height()*4+20))

    def paint(self, painter, option, index):
        adapter = index.data(ROLE)
        if not adapter:
            return
        painter.save()
        rect = option.rect.adjusted(3, 3, -3, -3)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        if selected or option.state & QStyle.StateFlag.State_MouseOver:
            color = option.palette.color(QPalette.ColorRole.Highlight)
            if not selected:
                color.setAlpha(40)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawRoundedRect(rect, 8, 8)
        index.data(Qt.ItemDataRole.DecorationRole).paint(painter, QRect(rect.left()+12, rect.center().y()-32, 64, 64))
        area = rect.adjusted(88, 10, -10, -8)
        font = QFont(option.font)
        font.setBold(True)
        painter.setFont(font)
        foreground = option.palette.color(QPalette.ColorRole.HighlightedText if selected else QPalette.ColorRole.Text)
        painter.setPen(foreground)
        row_height = max(option.fontMetrics.height()+2, 20)
        values = [adapter['title'], adapter['device'], adapter['connection'] or 'No active connection', adapter['status']]
        for n, value in enumerate(values):
            if n:
                secondary = QFont(option.font)
                secondary.setBold(False)
                painter.setFont(secondary)
                muted = QColor(foreground)
                if n < 3:
                    muted.setAlpha(185)
                elif not selected:
                    muted = QColor('#58be96' if adapter['connected'] else '#e8ad48' if adapter['changing'] else '#df8394')
                painter.setPen(muted)
            line = QRect(area.x(), area.y()+n*row_height, area.width(), row_height)
            painter.drawText(line, Qt.AlignmentFlag.AlignVCenter,
                             option.fontMetrics.elidedText(value, Qt.TextElideMode.ElideRight, line.width()))
        painter.restore()


class AddVpnDialog(QDialog):
    """Use NetworkManager's editors for secrets, validation and saving."""
    def __init__(self, parent, launch):
        super().__init__(parent)
        self.launch = launch
        self.setWindowTitle(tr_ui('Add VPN connection'))
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(12)
        layout.addWidget(text(tr_ui('Add a VPN connection'), 'brand'))
        layout.addWidget(text(tr_ui('Choose your VPN type to enter the details from your provider or workplace. '
                              'If you already have a configuration file, choose Import VPN profile.'), 'muted'))
        layout.addWidget(text(tr_ui('VPN type')))
        self.kind = QComboBox()
        for label, kind in (('OpenVPN', 'vpn:org.freedesktop.NetworkManager.openvpn'),
                            ('WireGuard', 'wireguard'),
                            ('OpenConnect / Cisco AnyConnect', 'vpn:org.freedesktop.NetworkManager.openconnect'),
                            ('L2TP / IPsec', 'vpn:org.freedesktop.NetworkManager.l2tp'),
                            ('Other installed VPN types…', 'vpn')):
            self.kind.addItem(tr_ui(label), kind)
        layout.addWidget(self.kind)
        self.create = QPushButton(tr_ui('Create connection…'))
        self.create.setIcon(QIcon.fromTheme('list-add'))
        self.create.clicked.connect(lambda: self.open_editor(['--create', '--type', self.kind.currentData()]))
        layout.addWidget(self.create)
        self.import_profile = QPushButton(tr_ui('Import VPN profile…'))
        self.import_profile.setIcon(QIcon.fromTheme('document-open'))
        self.import_profile.clicked.connect(self.import_file)
        layout.addWidget(self.import_profile)
        layout.addWidget(text(tr_ui('OpenVPN (.ovpn), WireGuard (.conf), or another supported VPN configuration. '
                              'You can review the connection before saving it.'), 'muted'))
        self.error = text('')
        self.error.hide()
        layout.addWidget(self.error)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def open_editor(self, arguments):
        try:
            self.launch(['nm-connection-editor', *arguments], isolated=True)
        except OSError as error:
            self.error.setText(tr_ui('Could not open the VPN editor: ')+str(error))
            self.error.show()
        else:
            self.accept()

    def import_file(self):
        filename, _ = QFileDialog.getOpenFileName(self, tr_ui('Import VPN profile'), str(Path.home()),
            'VPN configurations (*.ovpn *.conf *.pcf);;All files (*)')
        if filename:
            self.open_editor(['--import', filename])


class NetworkPage(QWidget):
    def __init__(self, async_run, launch):
        super().__init__()
        self.async_run, self.launch = async_run, launch
        self.data = dict(adapters=[], networks=[])
        self.busy = self.loading = False
        self.terminal = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        scroll.setWidget(content)
        outer.addWidget(scroll)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(10)
        layout.addWidget(text(tr_ui('Network connections'), 'brand'))
        layout.addWidget(text(tr_ui('Select an adapter or right-click its icon to connect, disconnect or change its settings.'), 'muted'))
        toolbar = QHBoxLayout()
        self.wifi = QCheckBox(tr_ui('Wi-Fi enabled'))
        self.wifi.clicked.connect(lambda on: self.perform(['radio', 'wifi', 'on' if on else 'off'], 'Changing Wi-Fi…'))
        toolbar.addWidget(self.wifi)
        self.system_adapters = QCheckBox(tr_ui('Show system adapters'))
        self.system_adapters.toggled.connect(self.render_adapters)
        toolbar.addWidget(self.system_adapters)
        toolbar.addStretch()
        self.add_vpn = QPushButton(tr_ui('Add VPN Connection…'))
        self.add_vpn.setIcon(QIcon.fromTheme('list-add'))
        self.add_vpn.setToolTip(tr_ui('Create a VPN connection or import a VPN profile.'))
        self.add_vpn.clicked.connect(self.show_add_vpn)
        toolbar.addWidget(self.add_vpn)
        saved = QPushButton(tr_ui('Saved connections / VPN'))
        saved.clicked.connect(lambda: self.open_editor())
        toolbar.addWidget(saved)
        self.refresh_button = QPushButton(tr_ui('Refresh'))
        self.refresh_button.clicked.connect(self.refresh)
        toolbar.addWidget(self.refresh_button)
        layout.addLayout(toolbar)
        self.devices = QListWidget()
        self.devices.setObjectName('networkAdapters')
        self.devices.setViewMode(QListView.ViewMode.IconMode)
        self.devices.setMovement(QListView.Movement.Static)
        self.devices.setResizeMode(QListView.ResizeMode.Adjust)
        self.devices.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.devices.setSpacing(5)
        self.devices.setStyleSheet('QListWidget#networkAdapters {padding:4px;} QListWidget#networkAdapters::item {padding:0px;}')
        self.devices.setMinimumHeight(270)
        self.devices.setMaximumHeight(340)
        self.devices.setMouseTracking(True)
        self.devices.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.devices.setItemDelegate(AdapterDelegate(self.devices))
        self.devices.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.devices.customContextMenuRequested.connect(self.adapter_menu)
        self.devices.itemSelectionChanged.connect(self.update_actions)
        self.devices.itemActivated.connect(lambda item: self.show_details(item.data(ROLE)))
        layout.addWidget(self.devices, 1)
        actions = QHBoxLayout()
        self.connect_button = QPushButton(tr_ui('Connect'))
        self.disconnect_button = QPushButton(tr_ui('Disconnect'))
        self.details_button = QPushButton(tr_ui('Details…'))
        for button, callback, icon in ((self.connect_button, lambda: self.connect_adapter(self.selected()), 'network-connect'),
                                       (self.disconnect_button, lambda: self.disconnect_adapter(self.selected()), 'network-disconnect'),
                                       (self.details_button, lambda: self.show_details(self.selected()), 'document-properties')):
            button.setIcon(QIcon.fromTheme(icon))
            button.clicked.connect(callback)
            actions.addWidget(button)
        actions.addStretch()
        panel = QPushButton(tr_ui('Control Panel → Network'))
        panel.setIcon(QIcon.fromTheme('preferences-system-network', QIcon.fromTheme('network-workgroup')))
        panel.clicked.connect(self.open_panel)
        actions.addWidget(panel)
        layout.addLayout(actions)
        self.summary = text(tr_ui('Loading adapters…'), 'muted')
        layout.addWidget(self.summary)
        layout.addWidget(text(tr_ui('Available Wi-Fi networks'), 'section'))
        self.networks = QTableWidget(0, 5)
        self.networks.setObjectName('availableWifiNetworks')
        self.networks.setHorizontalHeaderLabels([tr_ui('Network'), tr_ui('Signal'), tr_ui('Security'), tr_ui('Adapter'), tr_ui('Status')])
        self.networks.verticalHeader().hide()
        self.networks.verticalHeader().setDefaultSectionSize(36)
        self.networks.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.networks.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.networks.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.networks.setAlternatingRowColors(True)
        self.networks.setShowGrid(False)
        self.networks.setMinimumHeight(180)
        self.networks.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.networks.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.networks.customContextMenuRequested.connect(self.wifi_menu)
        self.networks.itemSelectionChanged.connect(self.update_actions)
        self.networks.itemDoubleClicked.connect(lambda item: self.connect_network())
        layout.addWidget(self.networks, 2)
        controls = QHBoxLayout()
        self.scan_button = QPushButton(tr_ui('Scan networks'))
        self.scan_button.clicked.connect(lambda: self.perform(['device', 'wifi', 'rescan'], 'Scanning Wi-Fi…'))
        self.join_button = QPushButton(tr_ui('Connect selected…'))
        self.join_button.setObjectName('primary')
        self.join_button.clicked.connect(self.connect_network)
        controls.addWidget(self.scan_button)
        controls.addWidget(self.join_button)
        controls.addStretch()
        layout.addLayout(controls)
        self.status = text(tr_ui('Ready'), 'status')
        layout.addWidget(self.status)
        self.timer = QTimer(self)
        self.timer.setInterval(4000)
        self.timer.timeout.connect(self.refresh)
        self.terminal_timer = QTimer(self)
        self.terminal_timer.setInterval(1000)
        self.terminal_timer.timeout.connect(self.refresh)
        self.update_actions()

    def selected(self):
        item = self.devices.currentItem()
        return item.data(ROLE) if item else None

    def selected_network(self):
        item = self.networks.item(self.networks.currentRow(), 0)
        return item.data(ROLE) if item else None

    def refresh(self):
        if self.terminal:
            if self.terminal.poll() is None:
                return
            self.terminal = None
            self.terminal_timer.stop()
            self.busy = False
            self.status.setText(tr_ui('Connection request finished.'))
        if self.loading or self.busy:
            return
        self.loading = True
        def done(data):
            self.loading = False
            if self.busy:
                return
            self.data = data
            self.wifi.setChecked(data['radio'])
            self.render_adapters()
            current = self.selected_network()
            scroll = self.networks.verticalScrollBar().value()
            self.networks.setRowCount(0)
            for n, network in enumerate(data['networks']):
                self.networks.insertRow(n)
                values = [network['ssid'] or '(Hidden network)', network['signal']+'%', network['security'],
                          network['device'], 'Connected' if network['connected'] else '']
                for column, value in enumerate(values):
                    item = QTableWidgetItem(value)
                    item.setToolTip(value)
                    self.networks.setItem(n, column, item)
                self.networks.item(n, 0).setData(ROLE, network)
                if current and current['key'] == network['key']:
                    self.networks.selectRow(n)
            self.networks.verticalScrollBar().setValue(scroll)
            self.status.setText(data['warning'] or ('Internet: '+data['connectivity'].capitalize()+
                               (' · No Wi-Fi networks found. Try Scan networks.' if data['radio'] and not data['networks'] else '')))
            self.update_actions()
        def failed(message):
            self.loading = False
            self.status.setText(message)
        self.async_run(backend.snapshot, done, failed)

    def render_adapters(self):
        selected = self.selected()
        scroll = self.devices.verticalScrollBar().value()
        self.devices.clear()
        adapters = [d for d in self.data['adapters'] if self.system_adapters.isChecked() or not d['system']]
        for adapter in adapters:
            item = QListWidgetItem(adapter_icon(adapter), adapter['title'])
            item.setData(ROLE, adapter)
            item.setToolTip('\n'.join(filter(None, [adapter['title']+' · '+adapter['device'], adapter['status'], adapter['connection']])) )
            item.setData(Qt.ItemDataRole.AccessibleTextRole, item.toolTip())
            self.devices.addItem(item)
            if selected and selected['device'] == adapter['device']:
                self.devices.setCurrentItem(item)
        self.devices.verticalScrollBar().setValue(scroll)
        connected = sum(d['connected'] for d in adapters)
        self.summary.setText(tr_ui('{value} adapters · {connected} connected · ').format(value=len(adapters), connected=connected)+
                             (tr_ui('Double-click an adapter for connection details.') if adapters else tr_ui('No adapters found.')))
        self.update_actions()

    def update_actions(self):
        adapter = self.selected()
        self.connect_button.setEnabled(bool(adapter and adapter['can_connect'] and not self.busy))
        self.disconnect_button.setEnabled(bool(adapter and adapter['can_disconnect'] and not self.busy))
        self.details_button.setEnabled(bool(adapter) and not self.busy)
        self.wifi.setEnabled(not self.busy)
        self.scan_button.setEnabled(not self.busy and self.wifi.isChecked() and
                                    any(d['kind'] == 'wifi' for d in self.data['adapters']))
        network = self.selected_network()
        self.join_button.setEnabled(bool(network and network['ssid'] and not network['connected']) and not self.busy)

    def perform(self, command, message, allow_password=False):
        if self.busy:
            return
        self.busy = True
        self.status.setText(message)
        self.update_actions()
        def done(result):
            self.busy = False
            self.update_actions()
            self.refresh()
        def failed(error):
            self.busy = False
            self.status.setText(error)
            self.update_actions()
            if allow_password and backend.needs_password(error):
                try:
                    self.terminal = self.launch(['kitty', '--config', str(ROOT/'kitty.conf'),
                        '--title', 'Network connection', '-e', 'nmcli', '--ask', *command])
                    self.busy = self.terminal is not None
                    if self.terminal:
                        self.terminal_timer.start()
                    self.status.setText(tr_ui('Enter the connection password in the terminal. Status refreshes automatically.'))
                    self.update_actions()
                except OSError as problem:
                    self.status.setText(str(problem))
        self.async_run(lambda: backend.run(command, timeout=55), done, failed)

    def connect_adapter(self, adapter):
        if adapter and adapter['can_connect']:
            self.perform(backend.adapter_command(adapter, True), 'Connecting '+adapter['device']+'…', adapter['kind'] == 'wifi')

    def disconnect_adapter(self, adapter):
        if adapter and adapter['can_disconnect']:
            self.perform(backend.adapter_command(adapter, False), 'Disconnecting '+adapter['device']+'…')

    def connect_network(self):
        network = self.selected_network()
        if network and network['ssid'] and not network['connected']:
            self.perform(backend.wifi_command(network), 'Connecting to '+network['ssid']+'…', True)

    def open_panel(self):
        self.launch([str(ROOT/'scripts/control-panel.sh'), '--section', 'network'])

    def open_editor(self, adapter=None):
        self.launch(['nm-connection-editor', *(['--edit', adapter['uuid']] if adapter and adapter['uuid'] else [])], isolated=True)

    def show_add_vpn(self):
        AddVpnDialog(self, self.launch).open()

    def adapter_menu(self, point):
        item = self.devices.itemAt(point)
        if item:
            self.devices.setCurrentItem(item)
        menu = self.make_adapter_menu(item.data(ROLE) if item else None)
        menu.exec(self.devices.viewport().mapToGlobal(point))
        menu.deleteLater()

    def make_adapter_menu(self, adapter):
        menu = QMenu(self)
        if adapter:
            connect = menu.addAction(tr_ui('Connect'), lambda: self.connect_adapter(adapter))
            connect.setEnabled(adapter['can_connect'] and not self.busy)
            disconnect = menu.addAction(tr_ui('Disconnect'), lambda: self.disconnect_adapter(adapter))
            disconnect.setEnabled(adapter['can_disconnect'] and not self.busy)
            menu.addSeparator()
            menu.addAction(tr_ui('Connection details…'), lambda: self.show_details(adapter))
            menu.addAction(tr_ui('Edit connection…') if adapter['uuid'] else tr_ui('Saved connections / VPN…'), lambda: self.open_editor(adapter))
            menu.addSeparator()
        menu.addAction(tr_ui('Control Panel → Network'), self.open_panel)
        menu.addAction(tr_ui('Refresh'), self.refresh)
        return menu

    def wifi_menu(self, point):
        item = self.networks.itemAt(point)
        if not item:
            return
        self.networks.selectRow(item.row())
        network = self.selected_network()
        menu = QMenu(self)
        action = menu.addAction(tr_ui('Connect'), self.connect_network)
        action.setEnabled(bool(network['ssid']) and not network['connected'] and not self.busy)
        adapter = next((d for d in self.data['adapters'] if d['device'] == network['device']), None)
        action = menu.addAction(tr_ui('Disconnect'), lambda: self.disconnect_adapter(adapter))
        action.setEnabled(bool(adapter and adapter['can_disconnect'] and network['connected']) and not self.busy)
        menu.addSeparator()
        menu.addAction(tr_ui('Saved connections / VPN…'), lambda: self.open_editor())
        menu.addAction(tr_ui('Control Panel → Network'), self.open_panel)
        menu.exec(self.networks.viewport().mapToGlobal(point))
        menu.deleteLater()

    def show_details(self, adapter):
        if not adapter:
            return
        dialog = QDialog(self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.setWindowTitle(adapter['title']+' · '+adapter['device'])
        dialog.resize(780, 570)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(18,18,18,16); layout.setSpacing(12)
        heading=QHBoxLayout(); emblem=QLabel(); emblem.setPixmap(adapter_icon(adapter).pixmap(48,48)); heading.addWidget(emblem)
        titles=QVBoxLayout(); titles.addWidget(text(adapter['title']+' · '+adapter['device'],'section'))
        titles.addWidget(text(adapter['status']+' · '+(adapter['connection'] or 'No active connection'),'muted'))
        heading.addLayout(titles,1); layout.addLayout(heading)
        status=text(tr_ui('Reading connection details…'),'muted'); layout.addWidget(status)
        details = QTreeWidget(); details.setObjectName('networkDetails')
        details.setColumnCount(2); details.setHeaderLabels([tr_ui('Property'),tr_ui('Value')])
        details.setAlternatingRowColors(True); details.setRootIsDecorated(False)
        details.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        details.header().setSectionResizeMode(0,QHeaderView.ResizeMode.Interactive)
        details.header().setStretchLastSection(True); details.setColumnWidth(0,240)
        layout.addWidget(details,1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        copy=buttons.addButton('Copy selected',QDialogButtonBox.ButtonRole.ActionRole)
        copy.setIcon(QIcon.fromTheme('edit-copy')); copy.setEnabled(False)
        details.itemSelectionChanged.connect(lambda:copy.setEnabled(bool(details.selectedItems())))
        copy.clicked.connect(lambda:QApplication.clipboard().setText('\n'.join(
            item.text(0)+': '+item.text(1) for item in details.selectedItems() if item.parent())))
        buttons.rejected.connect(dialog.close)
        layout.addWidget(buttons)
        # Keep callbacks alive only until the dialog closes.
        active = [True]
        dialog.finished.connect(lambda _: active.__setitem__(0,False))
        dialog.destroyed.connect(lambda: active.__setitem__(0, False))
        def show(value):
            if active[0]:
                groups=backend.parse_details(value)
                for name,rows in groups.items():
                    section=QTreeWidgetItem(details,[name]); section.setFirstColumnSpanned(True)
                    font=section.font(0); font.setBold(True); section.setFont(0,font)
                    section.setFlags(section.flags() & ~Qt.ItemFlag.ItemIsSelectable)
                    for label,value,key in rows:
                        item=QTreeWidgetItem(section,[label,value]); item.setToolTip(0,key); item.setToolTip(1,value)
                    section.setExpanded(True)
                status.setText(tr_ui('Select rows to copy their values.') if groups else tr_ui('No connection details were returned.'))
        def failed(message):
            if active[0]: status.setText(message)
        self.async_run(lambda: backend.run(['-t', '-f', 'GENERAL,IP4,IP6', 'device', 'show', adapter['device']]), show, failed)
        dialog.show()

    def showEvent(self, event):
        super().showEvent(event)
        self.timer.start()
        self.refresh()

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)
