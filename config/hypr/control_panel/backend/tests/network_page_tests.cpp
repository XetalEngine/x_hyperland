#include "network_page.h"
#include "network_status.h"
#include "network_monitor/connections.h"
#include "network_monitor/diagnostics.h"
#include "network_monitor/monitor.h"
#include <QUdpSocket>
#include <QScopeGuard>
#include <sys/stat.h>
#include <sys/statfs.h>
#include <linux/magic.h>
#include <unistd.h>
#include <QtTest>
#include <QtWidgets>

namespace {
bool rowAction(QTableView *table, int row, const QString &caption) {
    bool triggered = false;
    QObject lifetime;
    QTimer::singleShot(0, &lifetime, [&] {
        auto *menu = qobject_cast<QMenu *>(QApplication::activePopupWidget());
        if (!menu) return;
        for (auto *action : menu->actions()) {
            if (action->text() == caption && action->isEnabled()) {
                action->trigger();
                triggered = true;
                break;
            }
        }
        menu->close();
    });
    const auto index = table->model()->index(row, 0);
    table->scrollTo(index);
    table->customContextMenuRequested(table->visualRect(index).center());
    return triggered;
}
void fixture(QWidget &root) {
    for (const auto &name : {"hostnameValueLabel", "localIpValueLabel", "dnsValueLabel", "publicIpValueLabel", "wifiStatusLabel", "portsInfoLabel"}) {
        auto *label = new QLabel(&root); label->setObjectName(name);
    }
    root.findChild<QLabel *>("hostnameValueLabel")->setText("HyperFusion");
    root.findChild<QLabel *>("localIpValueLabel")->setText("192.168.1.30");
    root.findChild<QLabel *>("dnsValueLabel")->setText("192.168.1.1");
    root.findChild<QLabel *>("publicIpValueLabel")->setText("203.0.113.12");
    root.findChild<QLabel *>("wifiStatusLabel")->setText("3 networks available.");
    for (const auto &name : {"configureInterfaceButton", "upInterfaceButton", "downInterfaceButton", "wifiConnectButton", "wifiScanButton", "wifiRadioToggleButton", "wifiDisconnectButton", "connUpButton", "connDownButton", "connAutoconnectButton", "connDeleteButton", "createBridgeButton", "deleteBridgeButton", "fixBridgeButton", "startLibvirtNetworkButton", "stopLibvirtNetworkButton", "restartLibvirtNetworkButton", "restartNetworkManagerButton"}) {
        auto *button = new QPushButton(name, &root); button->setObjectName(name);
    }
    const QMap<QString, QStringList> columns{
        {"interfaceConfigTable", {"Interface", "Configuration", "IP Address", "Gateway", "Status"}},
        {"wifiTable", {"In Use", "SSID", "Signal", "Security", "Channel", "Rate"}},
        {"connectionsTable", {"Name", "Type", "Device", "Active", "Autoconnect"}},
        {"bridgeTable", {"Bridge Name", "Interfaces", "Status"}},
        {"libvirtNetworkTable", {"Network Name", "Type", "State", "Autostart"}},
        {"ipAddressTable", {"Interface", "IP Address", "Netmask", "Status"}},
        {"portsTable", {"Protocol", "State", "Address", "Port", "PID", "Process"}},
        {"interfaceStatsTable", {"Interface", "RX Bytes", "TX Bytes", "RX Packets", "TX Packets", "RX Errors", "TX Errors", "Speed"}}
    };
    for (auto it = columns.begin(); it != columns.end(); ++it) {
        auto *table = new QTableWidget(0, it.value().size(), &root); table->setObjectName(it.key()); table->setHorizontalHeaderLabels(it.value());
    }
    for (const auto &name : {"firewallSubTab", "networkSharesSubTab"}) {
        auto *page = new QWidget(&root); page->setObjectName(name);
        auto *layout = new QVBoxLayout(page); layout->addWidget(new QLabel(name));
    }
}
void row(QWidget &root, const char *name, const QStringList &values, const QString &uuid = {}) {
    auto *table = root.findChild<QTableWidget *>(name); const int at = table->rowCount(); table->insertRow(at);
    for (int c = 0; c < values.size(); ++c) table->setItem(at, c, new QTableWidgetItem(values[c]));
    if (!uuid.isEmpty()) table->item(at, 0)->setData(Qt::UserRole, uuid);
}
void populated(QWidget &root) {
    row(root, "interfaceConfigTable", {"enp7s0", "Automatic", "192.168.1.30", "192.168.1.1", "Up"});
    row(root, "interfaceConfigTable", {"wlan0", "Automatic", "N/A", "N/A", "Down"});
    row(root, "wifiTable", {"", "Home network", "94%", "WPA2", "36", "540 Mbit/s"});
    row(root, "wifiTable", {"", "Workshop", "71%", "WPA3", "44", "540 Mbit/s"});
    row(root, "wifiTable", {"", "Guest Wi-Fi", "42%", "Open", "6", "270 Mbit/s"});
    row(root, "connectionsTable", {"Wired connection", "Ethernet", "enp7s0", "yes", "yes"}, "wired-uuid");
    row(root, "connectionsTable", {"Home network", "Wi-Fi", "--", "no", "yes"}, "home-uuid");
    row(root, "bridgeTable", {"br0", "enp8s0", "Up"});
    row(root, "libvirtNetworkTable", {"default", "Private (NAT)", "active", "yes"});
    row(root, "ipAddressTable", {"enp7s0", "192.168.1.30", "255.255.255.0", "Up"});
    row(root, "portsTable", {"tcp", "LISTEN", "127.0.0.1", "631", "123", "cupsd"});
    row(root, "interfaceStatsTable", {"enp7s0", "12.4 GB", "1.2 GB", "203241", "112452", "0", "0", "1000 Mb/s"});
}
}

class NetworkPageTests : public QObject {
    Q_OBJECT
private slots:
    void fiveAreasAndLazyRefresh() {
        QWidget owner; fixture(owner); NetworkPage page(&owner, &owner);
        QSignalSpy requests(&page, &NetworkPage::refreshRequested);
        auto *tabs = page.findChild<QTabWidget *>("networkSections"); QCOMPARE(tabs->count(), 6);
        owner.resize(1400, 900); page.resize(1380, 850); owner.show(); page.show();
        QTRY_COMPARE(requests.count(), 1); QCOMPARE(requests.first().first().toString(), QString("Connections"));
        tabs->setCurrentIndex(1); QCOMPARE(requests.last().first().toString(), QString("Virtual networks"));
        tabs->setCurrentIndex(2); QCOMPARE(requests.last().first().toString(), QString("Diagnostics"));
        tabs->setCurrentIndex(3); QCOMPARE(tabs->currentWidget(), owner.findChild<QWidget *>("firewallSubTab"));
        QVERIFY(page.findChild<QPushButton *>("networkRefresh")->isHidden());
        tabs->setCurrentIndex(4); QCOMPARE(tabs->currentWidget(), owner.findChild<QWidget *>("networkSharesSubTab"));
        QCOMPARE(requests.last().first().toString(), QString("Shared folders"));
        QVERIFY(!page.findChild<QPushButton *>("networkRefresh")->isHidden());
        tabs->setCurrentIndex(5); QCOMPARE(tabs->currentWidget()->objectName(), QString("networkMonitorSubTab"));
        QCOMPARE(tabs->currentWidget()->findChild<QTabWidget *>("monitorTabs")->count(), 3);
    }
    void originalActionsKeepTheirTargetsAndRunOnce() {
        QWidget owner; fixture(owner); populated(owner);
        auto *forget = owner.findChild<QPushButton *>("connDeleteButton"); QSignalSpy clicks(forget, &QPushButton::clicked);
        NetworkPage page(&owner, &owner);
        auto *table = owner.findChild<QTableWidget *>("connectionsTable"); table->selectRow(1); page.sync();
        page.findChild<QAction *>("connDeleteButtonMenuAction")->trigger();
        QCOMPARE(clicks.count(), 1); QCOMPARE(table->item(table->currentRow(), 0)->data(Qt::UserRole).toString(), QString("home-uuid"));
        QCOMPARE(table->item(0, 4)->text(), QString("yes")); // Raw backend values stay intact.
    }
    void profileSelectionSurvivesRefreshAndReorder() {
        QWidget owner; fixture(owner); populated(owner); NetworkPage page(&owner, &owner);
        auto *table = owner.findChild<QTableWidget *>("connectionsTable"); table->selectRow(1); page.sync();
        table->setRowCount(0);
        row(owner, "connectionsTable", {"Home network", "Wi-Fi", "--", "no", "yes"}, "home-uuid");
        row(owner, "connectionsTable", {"Wired connection", "Ethernet", "enp7s0", "yes", "yes"}, "wired-uuid");
        page.sync(); QCOMPARE(table->currentRow(), 0);
        QCOMPARE(table->item(0, 0)->data(Qt::UserRole).toString(), QString("home-uuid"));
    }
    void unavailableAndUnselectedActionsAreDisabled() {
        QWidget owner; fixture(owner);
        owner.findChild<QLabel *>("wifiStatusLabel")->setText("No Wi-Fi adapter detected.");
        row(owner, "libvirtNetworkTable", {"Libvirt not installed", "", "", ""});
        NetworkPage page(&owner, &owner);
        for (const auto &name : {"wifiConnectButton", "wifiScanButton", "wifiRadioToggleButton", "connDeleteButton", "deleteBridgeButton", "configureInterfaceButton", "startLibvirtNetworkButton"})
            QVERIFY2(!owner.findChild<QPushButton *>(name)->isEnabled(), name);
        owner.findChild<QTableWidget *>("libvirtNetworkTable")->selectRow(0); page.sync();
        QVERIFY(!owner.findChild<QPushButton *>("startLibvirtNetworkButton")->isEnabled());
    }
    void savedConnectionsExpandWithoutChangingSettings() {
        QWidget owner; fixture(owner); populated(owner); NetworkPage page(&owner, &owner);
        auto *fold = page.findChild<QToolButton *>("networkFoldout"); auto *body = page.findChild<QWidget *>("networkSavedBody");
        QVERIFY(body->isHidden()); QSignalSpy actions(owner.findChild<QPushButton *>("connUpButton"), &QPushButton::clicked);
        fold->click(); QVERIFY(!body->isHidden()); QCOMPARE(actions.count(), 0);
    }
    void narrowLayoutAndLongNames() {
        QWidget owner; fixture(owner); populated(owner); NetworkPage page(&owner, &owner);
        owner.findChild<QLabel *>("dnsValueLabel")->setText("2001:4860:4860::8888, 2606:4700:4700::1111");
        owner.findChild<QTableWidget *>("wifiTable")->item(0, 1)->setText(QString(32, 'W'));
        auto *layout = new QVBoxLayout(&owner); layout->addWidget(&page); owner.resize(780, 850); owner.show(); page.sync(); QTest::qWait(50);
        QCOMPARE(owner.width(), 780);
        auto *adapters = owner.findChild<QTableWidget *>("interfaceConfigTable")->parentWidget();
        auto *wifi = owner.findChild<QTableWidget *>("wifiTable")->parentWidget();
        QCOMPARE(adapters->x(), wifi->x()); QVERIFY(wifi->y() > adapters->y());
        for (auto *scroll : page.findChildren<QScrollArea *>("networkScroll"))
            if (scroll->isVisible()) QCOMPARE(scroll->horizontalScrollBar()->maximum(), 0);
    }
    void addressingUsesActualProfileMethod() {
        QCOMPARE(NetworkStatus::addressingLabel("auto\n"), QString("Automatic"));
        QCOMPARE(NetworkStatus::addressingLabel("manual"), QString("Manual"));
        QCOMPARE(NetworkStatus::addressingLabel("shared"), QString("Shared"));
        QCOMPARE(NetworkStatus::addressingLabel("disabled"), QString("IPv4 off"));
        QCOMPARE(NetworkStatus::addressingLabel(""), QString("Not reported"));
    }
    void virtualNetworkModeUsesForwardingDefinition() {
        QCOMPARE(NetworkStatus::virtualNetworkMode("<network><bridge name='virbr0'/></network>"), QString("Isolated"));
        QCOMPARE(NetworkStatus::virtualNetworkMode("<network><forward mode='nat'/><bridge name='virbr0'/></network>"), QString("Private (NAT)"));
        QCOMPARE(NetworkStatus::virtualNetworkMode("<network><forward mode='bridge'/></network>"), QString("Bridge"));
        QCOMPARE(NetworkStatus::virtualNetworkMode("<network><forward mode='route'/></network>"), QString("Routed"));
        QCOMPARE(NetworkStatus::virtualNetworkMode("<network><forward/></network>"), QString("Private (NAT)"));
        QCOMPARE(NetworkStatus::virtualNetworkMode("<network>"), QString("Not reported"));
    }
    void monitorInspectionAndFilters() {
        NetworkMonitor monitor; monitor.resize(900,620); monitor.show();
        auto *view=monitor.findChild<QTableView *>("monitorConnections");
        auto *proxy=static_cast<ConnectionFilter *>(view->model());
        auto *model=static_cast<ConnectionModel *>(proxy->sourceModel());
        QJsonObject sample{{"hex","48464d0061ff"},{"size",6},{"time",123000}};
        QJsonObject flow{{"id",1},{"app","Browser"},{"processes",QJsonArray{QJsonObject{{"name","Browser"},{"path","/opt/Apps/Web Browser"}}}},
                         {"direction","Out"},{"remote","192.0.2.100"},{"rport",443},
                         {"protocol","TCP"},{"adapter","eth0"},{"sent",6},{"packets",1},{"tx",sample}};
        QJsonObject second=flow; second["id"]=2; second["direction"]="In"; second["remote"]="2001:db8::1"; second["app"]="Sync"; second.remove("processes");
        model->updateRows({flow,second}); view->selectRow(0);
        QCOMPARE(ConnectionModel::field(7),"sent");QCOMPARE(ConnectionModel::field(8),"paths");
        QVERIFY(ConnectionModel::defaultVisible(8));QVERIFY(!view->isColumnHidden(8));
        QCOMPARE(proxy->index(0,8).data(Qt::ToolTipRole).toString(),"/opt/Apps/Web Browser");
        QCOMPARE(proxy->index(1,8).data().toString(),"Unavailable");
        QTRY_VERIFY(monitor.findChild<QPlainTextEdit *>("monitorHex")->toPlainText().contains("HFM.a."));
        auto *include=monitor.findChild<QLineEdit *>("monitorInclude"); include->setText("/OPt/Apps 443"); QCOMPARE(proxy->rowCount(),1);
        include->setText("brOWser 443"); QCOMPARE(proxy->rowCount(),1);
        include->clear();proxy->filter("In","",""); QCOMPARE(proxy->rowCount(),1);
        QCOMPARE(proxy->index(0,2).data().toString(),QString("2001:db8::1"));
        proxy->filter("","","sync"); QCOMPARE(proxy->rowCount(),1);
        flow["sent"]=60;model->updateRows({flow});QCOMPARE(model->rowCount(),2);
        QCOMPARE(model->flow(0)["sent"].toInt(),60);
        model->clear(1); model->updateRows({flow,second}); QCOMPARE(model->rowCount(),1);QCOMPARE(model->flow(0)["id"].toInt(),2);
    }
    void monitorPacketColumns() {
        NetworkMonitor monitor;
        monitor.resize(1400, 800);
        monitor.show();
        auto *view = monitor.findChild<QTableView *>("monitorConnections");
        auto *model = static_cast<ConnectionModel *>(static_cast<ConnectionFilter *>(view->model())->sourceModel());
        auto *dump = monitor.findChild<QPlainTextEdit *>("monitorHex");
        QByteArray payload = QByteArray(16, 'W') + QByteArray(16, 'i') + QByteArray("!==> ffi %1 | il") + QByteArray::fromHex("7f8020");
        model->updateRows({QJsonObject{{"id", 1}, {"rx", QJsonObject{{"hex", QString::fromLatin1(payload.toHex())}, {"size", payload.size()}}}}});
        view->selectRow(0);
        // The panel applies its global stylesheet after widgets (and sometimes packet text) already exist.
        monitor.setStyleSheet("QWidget {font-family: 'DejaVu Sans';}");
        monitor.setLayoutDirection(Qt::RightToLeft);
        QTest::qWait(20);
        const auto lines = dump->toPlainText().split('\n');
        QCOMPARE(lines.size(), 4);
        QVERIFY(lines[0].contains("57 57 57 57 57 57 57 57  57 57 57 57 57 57 57 57"));
        QVERIFY(lines[3].endsWith("|..              |"));
        const auto baseline = dump->document()->firstBlock().layout()->lineAt(0);
        const int asciiStart = lines[0].indexOf('|') + 1;
        QVERIFY(baseline.isValid());
        const qreal advance = baseline.cursorToX(1) - baseline.cursorToX(0);
        QVERIFY(advance > 0);
        for (QTextBlock block = dump->document()->begin(); block.isValid(); block = block.next()) {
            const auto textLine = block.layout()->lineAt(0);
            QVERIFY(textLine.isValid());
            QCOMPARE(block.text().indexOf('|') + 1, asciiStart);
            QCOMPARE(block.text().size(), lines.first().size());
            for (int col = 0; col <= block.text().size(); ++col)
                QVERIFY2(qAbs(textLine.cursorToX(col) - (baseline.cursorToX(0) + col * advance)) < .1,
                         qPrintable(QString("Packet row %1 column %2").arg(block.blockNumber()).arg(col)));
        }
        dump->selectAll();
        QCOMPARE(dump->textCursor().selectedText().replace(QChar::ParagraphSeparator, '\n'), dump->toPlainText());
        const auto large = packetDump(QByteArray(65575, 'A')).split('\n');
        QVERIFY(large.first().startsWith("00000  "));
        QVERIFY(large.last().startsWith("10020  "));
        QCOMPARE(large.first().indexOf('|'), large.last().indexOf('|'));
    }
    void monitorRefreshPreference() {
        QSettings prefs("XetalHyperland", "ControlPanel");
        const QString key = "networkMonitor/refreshMs";
        const auto original = prefs.value(key);
        const auto restore = qScopeGuard([&] {
            if (original.isValid()) prefs.setValue(key, original); else prefs.remove(key);
        });
        prefs.remove(key);
        NetworkMonitor monitor;
        auto *interval = monitor.findChild<QSpinBox *>("monitorRefreshInterval");
        QVERIFY(interval);
        QCOMPARE(interval->minimum(), 100);
        QCOMPARE(interval->maximum(), 5000);
        QCOMPARE(interval->value(), 500);
        interval->setValue(375);
        NetworkMonitor reopened;
        QCOMPARE(reopened.findChild<QSpinBox *>("monitorRefreshInterval")->value(), 375);
    }
    void monitorContextAppExclusion() {
        NetworkMonitor monitor;monitor.resize(1050,670);monitor.show();QTest::qWait(30);
        auto *view=monitor.findChild<QTableView *>("monitorConnections");
        auto *proxy=static_cast<ConnectionFilter *>(view->model());
        auto *model=static_cast<ConnectionModel *>(proxy->sourceModel());
        const QString name=QStringLiteral("Sync \"A\" \\ test");
        QJsonObject app{{"id",1},{"app",name},{"remote","192.0.2.1"}};
        QJsonObject longer{{"id",2},{"app",name+" helper"},{"remote","192.0.2.2"}};
        QJsonObject same{{"id",3},{"app",name},{"remote","192.0.2.3"}};
        QJsonObject ndp{{"id",4},{"traffic","ndp"},{"remote","fe80::1"}};
        model->updateRows({app,longer,same,ndp});
        auto *excluded=monitor.findChild<QLineEdit *>("monitorExclude");
        excluded->setText("unused");
        QVERIFY(rowAction(view,0,"Exclude this app"));
        QCOMPARE(excluded->text(),"unused "+ConnectionFilter::applicationTerm(name));
        QCOMPARE(proxy->rowCount(),2);
        QCOMPARE(proxy->index(0,0).data().toString(),name+" helper");
        QCOMPARE(proxy->index(1,0).data().toString(),"IPv6 neighbor discovery");
        QVERIFY(!rowAction(view,1,"Exclude this app"));
        excluded->clear(); QCOMPARE(proxy->rowCount(),4);
    }
    void monitorDiagnosticActions() {
        NetworkMonitor monitor;monitor.resize(1100,680);monitor.show();QTest::qWait(30);
        QTemporaryDir tools; QVERIFY(tools.isValid());
        auto stub=[&](const QString &name,const QByteArray &command) {
            QFile file(tools.filePath(name));
            return file.open(QIODevice::WriteOnly) && file.write("#!/bin/sh\n"+command)>0
                && file.setPermissions(QFileDevice::ReadOwner|QFileDevice::WriteOwner|QFileDevice::ExeOwner);
        };
        const auto oldPath=qgetenv("PATH");
        const auto restore=qScopeGuard([oldPath]{qputenv("PATH",oldPath);});
        qputenv("PATH",tools.path().toLocal8Bit());
        QVERIFY(stub("ping","echo ping-output \"$@\"; exec /bin/sleep 12\n"));
        QVERIFY(stub("tracepath","echo tracepath-output \"$@\" >&2\n"));
        QVERIFY(stub("traceroute","echo traceroute-output \"$@\"\n"));
        auto *view=monitor.findChild<QTableView *>("monitorConnections");
        auto *model=static_cast<ConnectionModel *>(static_cast<ConnectionFilter *>(view->model())->sourceModel());
        model->updateRows({QJsonObject{{"id",1},{"remote","192.0.2.1"},{"adapter","br0"},
                             {"rx",QJsonObject{{"hex","4846"},{"size",2}}}},
                           QJsonObject{{"id",2},{"remote","fe80::1"},{"adapter","br0"}}});
        auto *out=monitor.findChild<QPlainTextEdit *>("monitorDiagnosticOutput");
        auto *dump=monitor.findChild<QPlainTextEdit *>("monitorHex");
        auto *clear=monitor.findChild<QPushButton *>("monitorClearOutput");
        auto *stop=monitor.findChild<QPushButton *>("monitorStopDiagnostic");
        QVERIFY(rowAction(view,0,"Ping this address"));QTRY_VERIFY(out->toPlainText().contains("ping-output -4"));
        QVERIFY(dump->toPlainText().contains("48 46"));clear->click();
        QVERIFY(out->toPlainText().isEmpty());QVERIFY(stop->isEnabled());QCOMPARE(model->rowCount(),2);
        QVERIFY(dump->toPlainText().contains("48 46"));stop->click();QTRY_VERIFY(!stop->isEnabled());
        QVERIFY(rowAction(view,0,"Trace route to this address"));QTRY_VERIFY(out->toPlainText().contains("traceroute-output -4"));
        QTRY_VERIFY(!stop->isEnabled());QVERIFY(QFile::remove(tools.filePath("traceroute")));
        QVERIFY(rowAction(view,1,"Trace route to this address"));QTRY_VERIFY(out->toPlainText().contains("tracepath-output -6 -n -m 30 fe80::1%br0"));
        QTRY_VERIFY(!stop->isEnabled());QVERIFY(QFile::remove(tools.filePath("tracepath")));
        QVERIFY(rowAction(view,1,"Trace route to this address"));QVERIFY(out->toPlainText().contains("Control Panel"));
        clear->click();QVERIFY(out->toPlainText().isEmpty());QVERIFY(!clear->isEnabled());
    }
    void monitorStreamsRouteHops_data() {
        QTest::addColumn<QString>("tool");
        QTest::newRow("traceroute") << QString("traceroute");
        QTest::newRow("tracepath") << QString("tracepath");
    }
    void monitorStreamsRouteHops() {
        QFETCH(QString, tool);
        QTemporaryDir tools;
        QVERIFY(tools.isValid());
        QFile child(tools.filePath(tool));
        QVERIFY(child.open(QIODevice::WriteOnly));
        // The child deliberately uses ordinary buffered stdout and cannot finish until the test releases it.
        child.write(R"(#!/usr/bin/python3
from pathlib import Path
import sys, time
script = Path(__file__)
tracepath = script.name == "tracepath"
if tracepath:
    print(" 1?: [LOCALHOST]                      pmtu 1500")
    print(" 1:  127.0.0.1                           0.323ms")
    print(" 1:  127.0.0.1                           0.255ms")
else:
    print("traceroute to ::1 (::1), 30 hops max")
    print(" 1  127.0.0.1   0.323 ms", end="", flush=True)
while not script.with_suffix(".continue").exists():
    time.sleep(.02)
print(" 2:  no reply" if tracepath else "\n 2  *")
print(" 3:  127.0.0.1   0.287ms asymm  2" if tracepath else " 3  127.0.0.1  0.287 ms")
print(" 4:  ::1   0.396ms reached" if tracepath else " 4  ::1   0.396 ms", end="")
)");
        child.close();
        QVERIFY(child.setPermissions(QFileDevice::ReadOwner | QFileDevice::WriteOwner | QFileDevice::ExeOwner));
        const auto oldPath = qgetenv("PATH");
        const auto restore = qScopeGuard([oldPath] { qputenv("PATH", oldPath); });
        qputenv("PATH", tools.path().toLocal8Bit());
        PeerDiagnostics pane;
        pane.resize(650, 230);
        pane.show();
        auto *hops = pane.findChild<QTableWidget *>("monitorRouteHops");
        auto *view = pane.findChild<QComboBox *>("monitorDiagnosticView");
        auto *raw = pane.findChild<QPlainTextEdit *>("monitorDiagnosticOutput");
        auto *status = pane.findChild<QLabel *>("monitorRouteStatus");
        auto *stop = pane.findChild<QPushButton *>("monitorStopDiagnostic");
        auto *clear = pane.findChild<QPushButton *>("monitorClearOutput");
        QVERIFY(hops && view && raw && status && stop && clear);
        pane.run(PeerDiagnostics::Test::TraceRoute, "::1", "lo");
        QTRY_COMPARE_WITH_TIMEOUT(hops->rowCount(), 1, 3000);
        QVERIFY(stop->isEnabled());
        QVERIFY(hops->isVisible());
        QCOMPARE(hops->item(0, 1)->text(), "127.0.0.1");
        QTRY_VERIFY_WITH_TIMEOUT(hops->item(0, 2)->text().contains("localhost", Qt::CaseInsensitive), 3000);
        if (tool == "tracepath") {
            QCOMPARE(hops->item(0, 3)->text(), "0.255 ms");
            QVERIFY(hops->item(0, 3)->toolTip().contains("0.323 ms"));
            QVERIFY(status->text().contains("MTU 1500"));
        }
        view->setCurrentIndex(0);
        QVERIFY(raw->isVisible());
        QVERIFY(raw->toPlainText().contains("0.323"));
        view->setCurrentIndex(1);
        QFile gate(tools.filePath(tool + ".continue"));
        QVERIFY(gate.open(QIODevice::WriteOnly)); gate.close();
        QTRY_VERIFY(!pane.running());
        QCOMPARE(hops->rowCount(), 4);
        QCOMPARE(hops->item(1, 4)->text(), "No reply");
        QCOMPARE(hops->item(2, 2)->text(), hops->item(0, 2)->text());
        QCOMPARE(hops->item(3, 1)->text(), "::1");
        QCOMPARE(hops->item(3, 4)->text(), "Destination reached");
        QVERIFY(status->text().contains("Destination reached"));
        QVERIFY(raw->toPlainText().endsWith("Finished"));

        QVERIFY(gate.remove());
        pane.run(PeerDiagnostics::Test::TraceRoute, "::1", "lo");
        QTRY_COMPARE(hops->rowCount(), 1);
        clear->click();
        QCOMPARE(hops->rowCount(), 0);
        QVERIFY(raw->toPlainText().isEmpty());
        QVERIFY(status->text().isEmpty());
        QVERIFY(stop->isEnabled());
        stop->click();
        QTRY_VERIFY(!pane.running());
        QCOMPARE(hops->rowCount(), 0);
        QVERIFY(status->text().contains("Stopped"));
        QCOMPARE(raw->toPlainText(), "Stopped");
    }
    void monitorKernelCapture() {
        if (!qEnvironmentVariableIsSet("HF_MONITOR_TEST_NAMESPACE")) QSKIP("Run in an isolated network namespace");
        struct stat here{};
        bool valid=false; const auto outside=qEnvironmentVariable("HF_MONITOR_TEST_NAMESPACE").toULongLong(&valid);
        QVERIFY(valid && outside && geteuid()==0 && !stat("/proc/self/ns/net",&here) && here.st_ino!=outside);
        NetworkMonitor monitor; monitor.resize(950,620);monitor.show();
        auto *adapter=monitor.findChild<QComboBox *>("monitorAdapters"); auto lo=adapter->findData("lo");QVERIFY(lo>=0);adapter->setCurrentIndex(lo);
        auto *interval=monitor.findChild<QSpinBox *>("monitorRefreshInterval");
        auto *state=monitor.findChild<QLabel *>("monitorCaptureState");
        QSettings prefs("XetalHyperland", "ControlPanel");
        const QString key="networkMonitor/refreshMs";
        const auto saved=prefs.value(key);
        const auto restore=qScopeGuard([&]{if(saved.isValid())prefs.setValue(key,saved);else prefs.remove(key);});
        interval->setValue(5000);
        QPushButton *start=nullptr; for (auto *b : monitor.findChildren<QPushButton *>()) if (b->text()=="Start capture") start=b;
        QVERIFY(start);start->click();QTRY_VERIFY(state->text().startsWith("Capturing on"));
        QVERIFY(!adapter->isEnabled());QVERIFY(interval->isEnabled());
        QUdpSocket receiver, sender;QVERIFY(receiver.bind(QHostAddress::LocalHost));QVERIFY(sender.bind(QHostAddress::LocalHost));
        QByteArray payload("HF monitor fixture");
        auto *view=monitor.findChild<QTableView *>("monitorConnections");
        for (int i=0;i<8;++i)
            QCOMPARE(sender.writeDatagram(payload,QHostAddress::LocalHost,receiver.localPort()),payload.size());
        QTest::qWait(250);QCOMPARE(view->model()->rowCount(),0);
        interval->setValue(100);
        QTRY_COMPARE_WITH_TIMEOUT(view->model()->rowCount(),1,2000);
        view->selectRow(0);
        QVERIFY(monitor.findChild<QPlainTextEdit *>("monitorHex")->toPlainText().contains("48 46"));
        auto *flows=static_cast<ConnectionModel *>(static_cast<ConnectionFilter *>(view->model())->sourceModel());
        QCOMPARE(flows->flow(0)["packets"].toInt(),8);
        QTRY_COMPARE(flows->flow(0)["pid"].toString(),QString::number(QCoreApplication::applicationPid()));
        QTRY_COMPARE(view->model()->index(0,8).data().toString(),QFileInfo("/proc/self/exe").symLinkTarget());
        auto *out=monitor.findChild<QPlainTextEdit *>("monitorDiagnosticOutput");
        auto *stop=monitor.findChild<QPushButton *>("monitorStopDiagnostic");
        QVERIFY(rowAction(view,0,"Trace route to this address"));
        QTRY_VERIFY_WITH_TIMEOUT(out->toPlainText().contains("Finished"),10000);
        QVERIFY(rowAction(view,0,"Ping this address"));
        QTRY_VERIFY_WITH_TIMEOUT(out->toPlainText().contains("icmp_seq="),5000);
        QTRY_VERIFY_WITH_TIMEOUT(!stop->isEnabled(),7000);
        QVERIFY(out->toPlainText().contains("0% packet loss"));
        interval->setValue(5000);
        QTest::qWait(80);
        QCOMPARE(sender.writeDatagram(payload,QHostAddress::LocalHost,receiver.localPort()),payload.size());
        QTest::qWait(150);
        QCOMPARE(flows->flow(0)["packets"].toInt(),8);
        start->click(); QTRY_VERIFY(adapter->isEnabled());
        QCOMPARE(flows->flow(0)["packets"].toInt(),9);
    }
    void monitorFirewallWorkflow() {
        if (qEnvironmentVariableIsEmpty("HF_MONITOR_TEST_INSTALL")) QSKIP("Requires a disposable firewall installation fixture");
        // Never install test services on the desktop. The fixture has private mounts and a separate network stack.
        struct stat ns{}; bool ok=false;
        auto outside=qEnvironmentVariable("HF_MONITOR_TEST_NAMESPACE").toULongLong(&ok);
        QVERIFY(ok && outside && geteuid()==0 && !stat("/proc/self/ns/net",&ns) && ns.st_ino!=outside);
        for (const auto *dir : {"/usr/local","/var/lib","/etc/systemd/system"}) {
            struct statfs mount{}; QVERIFY(!statfs(dir,&mount) && mount.f_type==TMPFS_MAGIC);
        }
        NetworkMonitor monitor;monitor.resize(940,640);monitor.show();
        auto *tabs=monitor.findChild<QTabWidget *>("monitorTabs");tabs->setCurrentIndex(1);
        auto findButton=[&](const QString &name) -> QPushButton * {
            for (auto *b : monitor.findChildren<QPushButton *>()) if (b->text()==name) return b;
            return nullptr;
        };
        auto *install=findButton("Install Firewall");QVERIFY(install && install->isVisible());install->click();
        QTRY_VERIFY_WITH_TIMEOUT(!install->isVisible(),10000);
        auto *rules=monitor.findChild<QTableWidget *>("monitorRules");
        auto *target=monitor.findChild<QLineEdit *>("monitorRuleTarget");target->setText("192.0.2.42");
        auto confirm=[] {
            QTimer::singleShot(0,[]{
                auto *box=qobject_cast<QMessageBox *>(QApplication::activeModalWidget());
                QVERIFY(box);box->button(QMessageBox::Yes)->click();
            });
        };
        confirm(); findButton("Block")->click();QTRY_COMPARE(rules->rowCount(),1);
        QCOMPARE(rules->item(0,0)->text(),QString("192.0.2.42"));QCOMPARE(rules->item(0,1)->text(),QString("In and out"));
        const auto path=qEnvironmentVariable("HF_MONITOR_TEST_INSTALL")+"/export.json";
        auto choose=[path] {
            QTimer::singleShot(0,[path]{
                auto *dialog=qobject_cast<QFileDialog *>(QApplication::activeModalWidget());QVERIFY(dialog);
                dialog->selectFile(path);QMetaObject::invokeMethod(dialog,"accept",Qt::QueuedConnection);
            });
        };
        choose(); findButton("Save rules…")->click();QVERIFY(QFileInfo::exists(path));
        rules->selectRow(0);confirm();findButton("Delete selected")->click();QTRY_COMPARE(rules->rowCount(),0);
        // Confirm only after the asynchronous file chooser has closed.
        QTimer poll;connect(&poll,&QTimer::timeout,&monitor,[&]{
            if (auto *box=qobject_cast<QMessageBox *>(QApplication::activeModalWidget())) {poll.stop();box->button(QMessageBox::Yes)->click();}
        });poll.start(20);
        choose();findButton("Load rules…")->click();QTRY_COMPARE(rules->rowCount(),1);
        tabs->setCurrentIndex(2);auto *log=monitor.findChild<QTableWidget *>("monitorBlockedLog");
        QTRY_VERIFY(log->rowCount()>0);QCOMPARE(log->item(0,1)->text(),QString("Out"));
        QCOMPARE(log->item(0,5)->text(),QString("192.0.2.42"));
        tabs->setCurrentIndex(0);
    }
    void preview() {
        const auto directory = qEnvironmentVariable("HYPERFUSION_NETWORK_PREVIEW");
        if (directory.isEmpty()) QSKIP("Optional visual preview");
        QFile input(qEnvironmentVariable("HYPERFUSION_NETWORK_THEME"));
        if (input.open(QIODevice::ReadOnly)) {
            const auto data = QJsonDocument::fromJson(input.readAll()).object(); QPalette palette;
            const auto roles = QMetaEnum::fromType<QPalette::ColorRole>(); const auto colors = data["colors"].toObject();
            for (auto i = colors.begin(); i != colors.end(); ++i) {
                const int role = roles.keyToValue(i.key().toUtf8());
                if (role >= 0) palette.setColor(QPalette::All, QPalette::ColorRole(role), QColor(i.value().toString()));
            }
            qApp->setPalette(palette); qApp->setFont(QFont(data["font"].toString(), 10)); qApp->setStyleSheet(data["stylesheet"].toString());
            QStringList paths; for (const auto &path : data["iconSearchPaths"].toArray()) paths << path.toString();
            QIcon::setThemeSearchPaths(paths); QIcon::setThemeName(data["iconTheme"].toString()); QIcon::setFallbackThemeName("hicolor");
        }
        QWidget owner; fixture(owner); populated(owner); auto *layout = new QVBoxLayout(&owner);
        NetworkPage page(&owner, &owner); layout->addWidget(&page); owner.resize(1430, 930); owner.show(); QTest::qWait(80);
        QDir().mkpath(directory); QVERIFY(owner.grab().save(directory+"/connections.png"));
        page.findChild<QToolButton *>("networkFoldout")->click(); QTest::qWait(30); QVERIFY(owner.grab().save(directory+"/saved.png"));
        auto *tabs = page.findChild<QTabWidget *>("networkSections"); tabs->setCurrentIndex(1); QTest::qWait(30); QVERIFY(owner.grab().save(directory+"/virtual.png"));
        tabs->setCurrentIndex(2); QTest::qWait(30); QVERIFY(owner.grab().save(directory+"/diagnostics.png"));
        tabs->setCurrentIndex(0); owner.resize(780, 850); QTest::qWait(30); QVERIFY(owner.grab().save(directory+"/narrow.png"));
        tabs->setCurrentIndex(5); owner.resize(1100,740);
        auto *view=page.findChild<QTableView *>("monitorConnections");
        auto *model=static_cast<ConnectionModel *>(static_cast<ConnectionFilter *>(view->model())->sourceModel());
        QJsonObject flow{{"id",1},{"app","Browser"},{"direction","Out"},{"remote","2001:db8::10"},{"rport",443},
                         {"protocol","TCP"},{"adapter","wlan0"},{"received",45000},{"sent",918},{"packets",26},
                         {"first",1700000000000.},{"tx",QJsonObject{{"hex","4500002c1234400040060000c0000201c633640201bb01bb0000ffff"},{"time",1700000000000.},{"size",44}}}};
        QJsonObject other=flow; other["id"]=2; other["app"]="File sharing";other["direction"]="In";other["remote"]="192.0.2.40";other["rport"]=51544;
        flow["processes"]=QJsonArray{QJsonObject{{"name","Browser"},{"path","/usr/lib/browser/browser"}}};
        other["processes"]=QJsonArray{QJsonObject{{"name","File sharing"},{"path","/usr/bin/share-client"}}};
        model->updateRows({flow,other}); view->selectRow(0); QTest::qWait(50);
        QVERIFY(owner.grab().save(directory+"/monitor.png"));
        page.findChild<QTabWidget *>("monitorTabs")->setCurrentIndex(1);QTest::qWait(30);
        QVERIFY(owner.grab().save(directory+"/monitor-rules.png"));
    }
};
QTEST_MAIN(NetworkPageTests)
#include "network_page_tests.moc"
