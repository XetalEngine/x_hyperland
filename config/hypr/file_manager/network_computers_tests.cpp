#include "network_computers.h"
#include <QTcpServer>
#include <QTcpSocket>
#include <QtTest>

class TestReachability : public NetworkReachability {
public:
  QList<NetworkEntry> requested;
  int checks=0;
  void check(const QList<NetworkEntry> &entries) override { ++checks; requested=entries; }
};

class NetworkComputersTests : public QObject {
  Q_OBJECT
  QTemporaryDir temporary;
  QString path;
  static NetworkEntry host(const QString &url,const QString &name="Office PC") {
    NetworkEntry entry; entry.computer=true; entry.url=QUrl(url); entry.name=name;
    entry.key=NetworkComputers::key(entry.url); return entry;
  }
  QByteArray bytes() {
    QFile file(path); if (!file.open(QIODevice::ReadOnly)) return {}; return file.readAll();
  }
private slots:
  void init() {
    QVERIFY(temporary.isValid());
    path=temporary.path()+"/"+QString::fromLatin1(QTest::currentTestFunction())+"/computers.json";
  }
  void persistsAcrossRestartsWithoutPersistingDiscoveryAliasesOrOnlineState() {
    TestReachability probe; NetworkComputers first(path,&probe);
    QVERIFY(first.remember(host("smb://user@OFFICE.kio-discovery-wsd/")));
    QCOMPARE(first.entries().size(),1); QCOMPARE(first.entries().first().state,NetworkState::Online);
    QVERIFY(first.entries().first().url.host().endsWith(".kio-discovery-wsd"));
    QVERIFY(!bytes().contains("user@")); QVERIFY(!bytes().contains(".kio-discovery-wsd"));
    QVERIFY(!bytes().contains("Online")); QVERIFY(!bytes().contains("online"));
    NetworkComputers restarted(path,&probe);
    QCOMPARE(restarted.entries().size(),1); QCOMPARE(restarted.entries().first().name,QString("Office PC"));
    QCOMPARE(restarted.entries().first().url,QUrl("smb://office/"));
    QCOMPARE(restarted.entries().first().state,NetworkState::Unknown);
    QVERIFY(restarted.entries().first().lastSeen>0);
    restarted.refreshAvailability(); QCOMPARE(restarted.entries().first().state,NetworkState::Checking);
    emit probe.checked(restarted.entries().first().key,false);
    QCOMPARE(restarted.entries().first().state,NetworkState::Offline);
    QVERIFY(NetworkComputers::tooltip(restarted.entries().first()).contains("Last discovered:"));
    QCOMPARE(restarted.entries().size(),1);
  }
  void statusFollowsReachabilityAndFreshDiscoveryWinsOverAnOlderProbe() {
    TestReachability probe; NetworkComputers saved(path,&probe);
    const auto pc=host("smb://office/"); QVERIFY(saved.remember(pc));
    saved.refreshAvailability(); QCOMPARE(probe.requested.size(),1);
    emit probe.checked(pc.key,false); QCOMPARE(saved.entries().first().state,NetworkState::Offline);
    saved.refreshAvailability(); emit probe.checked(pc.key,true);
    QCOMPARE(saved.entries().first().state,NetworkState::Online);
    saved.refreshAvailability(); QVERIFY(saved.remember(pc)); emit probe.checked(pc.key,false);
    QCOMPARE(saved.entries().first().state,NetworkState::Online);
    saved.refreshAvailability(); emit probe.checked(pc.key,false);
    QCOMPARE(saved.entries().first().state,NetworkState::Offline);
    const auto checks=probe.checks; saved.refreshAvailability(false); QCOMPARE(probe.checks,checks);
    QVERIFY(saved.remember(pc)); QCOMPARE(saved.entries().first().state,NetworkState::Online);
  }
  void multipleWindowsMergeChangesAndObserveForgetting() {
    TestReachability probe1,probe2; NetworkComputers first(path,&probe1),second(path,&probe2);
    const auto pc=host("smb://office/");
    QVERIFY(first.remember(pc));
    QVERIFY(second.remember(host("smb://studio.local/","Studio")));
    QTRY_COMPARE(first.entries().size(),2); QTRY_COMPARE(second.entries().size(),2);
    QVERIFY(second.remember(host("smb://OFFICE.kio-discovery-wsd/","Office PC")));
    QTRY_COMPARE(first.entries().size(),2);
    QVERIFY(first.forget(pc.key));
    QTRY_COMPARE(second.entries().size(),1); QCOMPARE(second.entries().first().name,QString("Studio"));
    NetworkComputers restarted(path,&probe1); QCOMPARE(restarted.entries().size(),1);
  }
  void invalidSavedDataIsPreservedWhileNewDiscoveriesRemainUsable() {
    TestReachability probe; NetworkComputers saved(path,&probe);
    QFile corrupt(path); QVERIFY(corrupt.open(QIODevice::WriteOnly));
    const QByteArray original="{broken user data"; corrupt.write(original); corrupt.close();
    QVERIFY(!saved.reload()); QVERIFY(!saved.errorString().isEmpty());
    QVERIFY(!saved.remember(host("smb://office/")));
    QCOMPARE(bytes(),original); QCOMPARE(saved.entries().size(),1);
    QCOMPARE(saved.entries().first().state,NetworkState::Online);
    QVERIFY(!saved.errorString().isEmpty());
  }
  void onlyRootComputerAddressesAreStoredAndAliasesDeduplicate() {
    TestReachability probe; NetworkComputers saved(path,&probe);
    for (const auto &url : {"file:///etc/","https://example.test/","smb://user:secret@pc/","smb://pc/share",
         "smb://pc/?password=secret","smb://pc/#fragment","smb://"}) QVERIFY(!saved.remember(host(url)));
    QVERIFY(saved.entries().isEmpty()); QVERIFY(!QFileInfo::exists(path));
    QVERIFY(saved.remember(host("smb://office.local/")));
    QVERIFY(saved.remember(host("smb://OFFICE.kio-discovery-wsd/")));
    QCOMPARE(saved.entries().size(),1);
    QVERIFY(saved.remember(host("smb://office:1445/")));
    QCOMPARE(saved.entries().size(),2);
  }
  void actualProbeConnectsWithoutSendingDataAndReportsAnUnavailablePort() {
    QTcpServer server; QVERIFY(server.listen(QHostAddress::LocalHost,0));
    const auto pc=host(QString("smb://127.0.0.1:%1/").arg(server.serverPort()));
    NetworkReachability probe; QSignalSpy checked(&probe,&NetworkReachability::checked);
    QSignalSpy connection(&server,&QTcpServer::newConnection);
    probe.check({pc}); QTRY_COMPARE(checked.size(),1); QVERIFY(checked.first()[1].toBool());
    QTRY_VERIFY(!connection.isEmpty());
    auto *socket=server.nextPendingConnection(); QVERIFY(socket); QCOMPARE(socket->bytesAvailable(),qint64(0));
    socket->deleteLater(); server.close(); checked.clear();
    probe.check({pc}); QTRY_COMPARE(checked.size(),1); QVERIFY(!checked.first()[1].toBool());
    checked.clear(); probe.check({pc}); probe.cancel(); QTest::qWait(100); QVERIFY(checked.isEmpty());
  }
};
QTEST_MAIN(NetworkComputersTests)
#include "network_computers_tests.moc"
