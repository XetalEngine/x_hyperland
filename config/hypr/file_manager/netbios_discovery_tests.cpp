#include "netbios_discovery.h"
#include <QtTest>

class NetbiosDiscoveryTests : public QObject {
  Q_OBJECT
  QTemporaryDir directory;
  QByteArray oldPath;
  const QByteArray reply =
      "192.168.1.237 *<00>\nLooking up status of 192.168.1.237\n"
      "\tLS220DC8E       <00> -         B <ACTIVE>\n"
      "\tLS220DC8E       <03> -         B <ACTIVE>\n"
      "\tLS220DC8E       <20> -         B <ACTIVE>\n"
      "\tWORKGROUP       <00> - <GROUP> B <ACTIVE>\n";
  QString program() const { return directory.path()+"/nmblookup"; }
  bool script(const QByteArray &body) {
    QSaveFile file(program());
    return file.open(QIODevice::WriteOnly) &&
        file.setPermissions(QFile::ReadOwner|QFile::WriteOwner|QFile::ExeOwner) &&
        file.write("#!/bin/sh\n"+body)>=0 && file.commit();
  }
  QByteArray printReply() const { return "printf '%s' '"+reply+"'\n"; }
private slots:
  void init() {
    QVERIFY(directory.isValid()); oldPath=qgetenv("PATH");
    qputenv("PATH",directory.path().toUtf8()); QFile::remove(program());
  }
  void cleanup() { qputenv("PATH",oldPath); }
  void parsesNasRepliesWithoutWorkgroupsOrNonFileServers() {
    auto found=NetbiosDiscovery::parse(reply);
    QCOMPARE(found.size(),1); QCOMPARE(found.first().name,QString("LS220DC8E"));
    QCOMPARE(found.first().url,QUrl("smb://ls220dc8e/"));
    QCOMPARE(found.first().address,QString("192.168.1.237"));
    QCOMPARE(found.first().key,NetworkComputers::key(QUrl("smb://ls220dc8e.local/")));
    QVERIFY(found.first().computer);
    QCOMPARE(NetbiosDiscovery::parse(reply+reply.toLower().replace("looking up status of","Looking up status of")).size(),1);
    const QByteArray others=
        "Looking up status of 192.168.1.23\nWORKSTATION <00> - B <ACTIVE>\n"
        "GROUP <20> - <GROUP> B <ACTIVE>\nINACTIVE <20> - B\n"
        "Looking up status of 999.168.1.2\nINVALID <20> - B <ACTIVE>\n"
        "Looking up status of 0.0.0.0\nANY <20> - B <ACTIVE>\n"
        "Looking up status of 239.1.2.3\nMULTICAST <20> - B <ACTIVE>\n"
        "Looking up status of 255.255.255.255\nBROADCAST <20> - B <ACTIVE>\n"
        "Looking up status of 192.168.1.24\n../path <20> - B <ACTIVE>\n"
        "bad@host <20> - B <ACTIVE>\nTOO-LONG-COMPUTER-NAME <20> - B <ACTIVE>\n";
    QVERIFY(NetbiosDiscovery::parse(others).isEmpty());
    QVERIFY(NetbiosDiscovery::parse(QByteArray(1024*1024+1,'x')).isEmpty());
  }
  void runsTheBroadcastWithLiteralArgumentsAndFinishesOnce() {
    const auto args=directory.path()+"/arguments";
    qputenv("FUSION_NETBIOS_TEST_ARGS",args.toUtf8());
    const auto restore=qScopeGuard([] { qunsetenv("FUSION_NETBIOS_TEST_ARGS"); });
    QVERIFY(script("printf '%s\\n' \"$@\" > \"$FUSION_NETBIOS_TEST_ARGS\"\n"+printReply()));
    NetbiosDiscovery discovery; QSignalSpy found(&discovery,&NetbiosDiscovery::found), done(&discovery,&NetbiosDiscovery::finished);
    discovery.start(); QTRY_COMPARE(done.size(),1); QCOMPARE(found.size(),1);
    QCOMPARE(found.first().first().value<NetworkEntry>().address,QString("192.168.1.237"));
    QFile file(args); QVERIFY(file.open(QIODevice::ReadOnly)); QCOMPARE(file.readAll(),QByteArray("-S\n*\n"));
    QTest::qWait(20); QCOMPARE(done.size(),1);
  }
  void timeoutRetainsCompleteRepliesAndCancellationDiscardsOldResults() {
    QVERIFY(script(printReply()+"exec /usr/bin/sleep 10\n"));
    NetbiosDiscovery shortScan(nullptr,150); QSignalSpy found(&shortScan,&NetbiosDiscovery::found), done(&shortScan,&NetbiosDiscovery::finished);
    shortScan.start(); QTRY_COMPARE_WITH_TIMEOUT(done.size(),1,2000); QCOMPARE(found.size(),1);
    NetbiosDiscovery scan; QSignalSpy cancelledFound(&scan,&NetbiosDiscovery::found), cancelledDone(&scan,&NetbiosDiscovery::finished);
    scan.start(); QTest::qWait(30); scan.cancel(); QTest::qWait(30);
    QVERIFY(cancelledFound.isEmpty()); QVERIFY(cancelledDone.isEmpty());
    QVERIFY(script(printReply().replace("LS220DC8E","SECOND-NAS")));
    scan.start(); QTRY_COMPARE(cancelledDone.size(),1); QCOMPARE(cancelledFound.size(),1);
    QCOMPARE(cancelledFound.first().first().value<NetworkEntry>().name,QString("SECOND-NAS"));
  }
  void unavailableOrBrokenHelperDoesNotPreventOtherDiscovery() {
    NetbiosDiscovery discovery; QSignalSpy found(&discovery,&NetbiosDiscovery::found), done(&discovery,&NetbiosDiscovery::finished);
    discovery.start(); QCOMPARE(done.size(),1); QVERIFY(found.isEmpty());
    QFile broken(program()); QVERIFY(broken.open(QIODevice::WriteOnly));
    broken.write("#!/nonexistent/fusion-netbios-test-interpreter\n"); broken.close();
    QVERIFY(broken.setPermissions(QFile::ReadOwner|QFile::WriteOwner|QFile::ExeOwner));
    discovery.start(); QTRY_COMPARE(done.size(),2); QVERIFY(found.isEmpty());
    QTest::qWait(20); QCOMPARE(done.size(),2);
  }
};
QTEST_GUILESS_MAIN(NetbiosDiscoveryTests)
#include "netbios_discovery_tests.moc"
