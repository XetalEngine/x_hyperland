#include "network_credentials.h"
#include "network_computers.h"
#include "appearance.h"
#include "core.h"
#include "../network_help/guide.h"
#include <QtTest>
#include <QtDBus>

class TestPasswordServer : public QObject, protected QDBusContext {
  Q_OBJECT
  Q_CLASSINFO("D-Bus Interface", "org.kde.KPasswdServer")
public:
  QList<QStringList> calls;
  bool fail=false;
public slots:
  void removeAuthInfo(const QString &host,const QString &protocol,const QString &user) {
    calls.append({host,protocol,user});
    if (fail) sendErrorReply(QDBusError::Failed,"Test service unavailable");
  }
};

class MemoryWallet : public NetworkCredentialWallet {
public:
  QMap<QString,QMap<QString,QString>> data;
  bool failRead=false,failWrite=false,failRemove=false;
  QStringList keys() override { return data.keys(); }
  bool read(const QString &key,QMap<QString,QString> &value) override { if (failRead || !data.contains(key)) return false; value=data[key]; return true; }
  bool write(const QString &key,const QMap<QString,QString> &value) override { if (failWrite) return false; data[key]=value; return true; }
  bool remove(const QString &key) override { if (failRemove) return false; data.remove(key); return true; }
};
class FakeCredentials : public NetworkCredentialStore {
public:
  QList<NetworkCredential> entries;
  QList<NetworkCredential> removed;
  bool fail=false;
  void load(WId) override { emit loaded(entries,{}); }
  void forget(const NetworkCredential &entry) override {
    if (!fail) { removed << entry; entries.clear(); }
    emit finished(!fail,fail ? "Could not remove the saved login." : "Saved login forgotten.");
  }
};
class CredentialTests : public QObject {
  Q_OBJECT
  QTemporaryDir temporary;
private slots:
  void initTestCase() { QVERIFY(temporary.isValid()); qApp->setQuitOnLastWindowClosed(false); }
  void parsesKioNetworkKeysAndExcludesOtherSecrets() {
    const auto smb=NetworkCredentialData::address("smb-WIN-PC:-1-c"); QVERIFY(smb);
    QCOMPARE(smb->host,QString("win-pc")); QCOMPARE(smb->realm,QString("c"));
    const auto ftp=NetworkCredentialData::address("sftp-alice@studio.local:2222"); QVERIFY(ftp);
    QCOMPARE(ftp->host,QString("studio.local")); QCOMPARE(ftp->protocol,QString("sftp"));
    const auto ipv6=NetworkCredentialData::address("smb-fe80::1234:-1-share"); QVERIFY(ipv6);
    QCOMPARE(ipv6->host,QString("fe80::1234"));
    for (const auto &key : {"https-website:-1","Chrome Safe Storage","Network Management","rdp-office:-1","smb-:-1","smb-server:90000"})
      QVERIFY(!NetworkCredentialData::address(key));
  }
  void removesOnlyTheSelectedUsernameAndCompactsRemainingLogins() {
    MemoryWallet wallet; QString error;
    const QString key="smb-office:-1-share";
    wallet.data[key]={{"login","alice"},{"password","test-value-a"},{"login-2","bob"},{"password-2","test-value-b"},{"metadata","keep"}};
    wallet.data["https-example:-1"]={{"login","web"},{"password","unrelated"}};
    const auto unrelated=wallet.data.value("https-example:-1");
    const auto entries=NetworkCredentialData::list(wallet,error); QCOMPARE(entries.size(),2); QVERIFY(error.isEmpty());
    auto entry=*NetworkCredentialData::address(key); entry.username="alice";
    QVERIFY(NetworkCredentialData::forget(wallet,entry,error));
    QCOMPARE(wallet.data[key].value("login"),QString("bob"));
    QVERIFY(wallet.data[key].value("password")=="test-value-b");
    QVERIFY(!wallet.data[key].contains("login-2")); QCOMPARE(wallet.data[key].value("metadata"),QString("keep"));
    QVERIFY(wallet.data.value("https-example:-1")==unrelated);
    entry.username="bob"; QVERIFY(NetworkCredentialData::forget(wallet,entry,error));
    QVERIFY(!wallet.data.contains(key)); QVERIFY(wallet.data.contains("https-example:-1"));
  }
  void rereadsConcurrentChangesAndPreservesDataOnFailure() {
    MemoryWallet wallet; QString error; const QString key="smb-office:-1";
    wallet.data[key]={{"login","alice"},{"password","test-value"}};
    const auto row=NetworkCredentialData::list(wallet,error).first();
    wallet.data[key].insert("login-2","bob"); wallet.data[key].insert("password-2","new-value");
    const auto before=wallet.data;
    wallet.failRead=true; QVERIFY(!NetworkCredentialData::forget(wallet,row,error)); QVERIFY(wallet.data==before);
    wallet.failRead=false; wallet.failWrite=true;
    QVERIFY(!NetworkCredentialData::forget(wallet,row,error)); QVERIFY(wallet.data==before);
    wallet.failWrite=false; QVERIFY(NetworkCredentialData::forget(wallet,row,error));
    QCOMPARE(wallet.data[key].value("login"),QString("bob"));
    auto last=row; last.username="bob"; wallet.failRemove=true;
    QVERIFY(!NetworkCredentialData::forget(wallet,last,error)); QVERIFY(wallet.data.contains(key));
    QVERIFY(!error.isEmpty());
  }
  void dialogRoutesSelectionAndKeepsFailuresVisible() {
    NetworkComputers known(temporary.path()+"/computers.json"); FakeCredentials store;
    auto entry=*NetworkCredentialData::address("smb-office:-1-share"); entry.username="alice"; store.entries={entry};
    NetworkCredentialsDialog dialog(&known,nullptr,&store); dialog.show();
    auto *rows=dialog.findChild<QTreeWidget *>("savedNetworkCredentials");
    auto *forget=dialog.findChild<QPushButton *>("credentialsForget");
    auto *status=dialog.findChild<QLabel *>("credentialsStatus");
    QTRY_COMPARE(rows->topLevelItemCount(),1); QVERIFY(!forget->isEnabled());
    if (const auto output=qEnvironmentVariable("XETAL_TEST_ARTIFACTS"); !output.isEmpty()) {
      Fusion::Appearance appearance(temporary.path()+"/appearance.ini");
      QSignalSpy ready(&appearance,&Fusion::Appearance::initialized); QTRY_VERIFY_WITH_TIMEOUT(!ready.isEmpty(),15000);
      QCoreApplication::processEvents(); QVERIFY(dialog.grab().save(output+"/saved-credentials.png"));
    }
    rows->setCurrentItem(rows->topLevelItem(0)); QVERIFY(forget->isEnabled());
    store.fail=true; forget->click(); QCOMPARE(rows->topLevelItemCount(),1);
    QVERIFY(status->text().contains("Could not remove")); QVERIFY(store.removed.isEmpty());
    store.fail=false; rows->setCurrentItem(rows->topLevelItem(0)); forget->click();
    QCOMPARE(store.removed.size(),1); QCOMPARE(store.removed.first().username,QString("alice"));
    QCOMPARE(rows->topLevelItemCount(),0); QVERIFY(!forget->isEnabled()); QVERIFY(status->text().contains("forgotten"));
  }
  void sessionRemovalUsesThePasswordServiceAndReportsErrors() {
    if (qEnvironmentVariable("FUSION_TEST_PRIVATE_BUS")!="1") QSKIP("Separate private D-Bus test");
    auto bus=QDBusConnection::sessionBus(); QVERIFY(bus.isConnected());
    TestPasswordServer server;
    QVERIFY(bus.registerService("org.kde.kpasswdserver6"));
    QVERIFY(bus.registerObject("/modules/kpasswdserver",&server,QDBusConnection::ExportAllSlots));
    NetworkCredentialStore store; QSignalSpy done(&store,&NetworkCredentialStore::finished);
    store.forgetSession(QUrl("smb://office/"));
    QTRY_COMPARE(done.size(),1); QVERIFY(done.first()[0].toBool()); QCOMPARE(server.calls.size(),3);
    for (const auto &call : server.calls) { QCOMPARE(call[1],QString("smb")); QVERIFY(call[2].isEmpty()); }
    QVERIFY(server.calls.contains({"office","smb",""}));
    QVERIFY(server.calls.contains({"office.kio-discovery-wsd","smb",""}));
    QVERIFY(server.calls.contains({"office.local","smb",""}));
    server.fail=true; done.clear(); store.forgetSession(QUrl("sftp://studio/"));
    QTRY_COMPARE(done.size(),1); QVERIFY(!done.first()[0].toBool());
    server.calls.clear(); done.clear(); store.forgetSession(QUrl("https://website/"));
    QCOMPARE(done.size(),1); QVERIFY(!done.first()[0].toBool()); QVERIFY(server.calls.isEmpty());
    QVERIFY(bus.unregisterService("org.kde.kpasswdserver6")); done.clear();
    store.forgetSession(QUrl("smb://offline/")); QCOMPARE(done.size(),1); QVERIFY(done.first()[0].toBool());
  }
  void helpLaunchPreservesEncodedPathsAndLinuxSection() {
    const auto profile=temporary.path()+"/profile # with spaces"; QVERIFY(QDir().mkpath(profile+"/network_help"));
    QFile guide(profile+"/network_help/index.html"); QVERIFY(guide.open(QIODevice::WriteOnly)); guide.write("Guide"); guide.close();
    QFile command(temporary.path()+"/xdg-open"); QVERIFY(command.open(QIODevice::WriteOnly));
    command.write("#!/bin/sh\nprintf '%s\\n' \"$1\" > \"$FUSION_HELP_TEST_OUTPUT\"\n"); command.close();
    QVERIFY(command.setPermissions(QFile::ReadOwner|QFile::WriteOwner|QFile::ExeOwner));
    const auto before=qgetenv("PATH"); const auto guard=qScopeGuard([&] { qputenv("PATH",before); qunsetenv("FUSION_HELP_TEST_OUTPUT"); });
    qputenv("PATH",temporary.path().toUtf8()); qputenv("FUSION_HELP_TEST_OUTPUT",(temporary.path()+"/help-url").toUtf8());
    QWidget parent; auto *process=FusionNetworkHelp::open(&parent,profile,"linux"); QVERIFY(process);
    QSignalSpy finished(process,qOverload<int,QProcess::ExitStatus>(&QProcess::finished)); QTRY_VERIFY(!finished.isEmpty());
    QFile args(temporary.path()+"/help-url"); QVERIFY(args.open(QIODevice::ReadOnly));
    const QUrl opened(QString::fromUtf8(args.readAll()).trimmed());
    QCOMPARE(opened.toLocalFile(),guide.fileName()); QCOMPARE(opened.fragment(),QString("linux"));
  }
  void helpReportsAnOpenerFailure() {
    QFile command(temporary.path()+"/xdg-open"); QVERIFY(command.open(QIODevice::WriteOnly|QIODevice::Truncate));
    command.write("#!/bin/sh\nexit 3\n"); command.close(); QVERIFY(command.setPermissions(QFile::ReadOwner|QFile::WriteOwner|QFile::ExeOwner));
    const auto before=qgetenv("PATH"); const auto guard=qScopeGuard([&] { qputenv("PATH",before); });
    qputenv("PATH",temporary.path().toUtf8());
    QWidget parent; QString message;
    QTimer dismiss; connect(&dismiss,&QTimer::timeout,this,[&] {
      for (auto *widget : QApplication::topLevelWidgets()) if (auto *box=qobject_cast<QMessageBox *>(widget)) { message=box->text(); box->accept(); }
    }); dismiss.start(10);
    FusionNetworkHelp::open(&parent,temporary.path()+"/profile # with spaces","windows");
    QTRY_VERIFY(!message.isEmpty()); QVERIFY(message.contains("default web browser"));
  }
  void liveHelpLaunch() {
    if (qEnvironmentVariable("FUSION_TEST_LIVE_HELP")!="1") QSKIP("Explicit browser launch check only");
    QWidget parent;
    for (const auto &section : {"windows","linux"}) {
      auto *process=FusionNetworkHelp::open(&parent,Fusion::root(),section); QVERIFY(process);
      QSignalSpy finished(process,qOverload<int,QProcess::ExitStatus>(&QProcess::finished));
      QTRY_VERIFY_WITH_TIMEOUT(!finished.isEmpty(),20000);
      QCOMPARE(finished.first()[0].toInt(),0);
    }
  }
};
QTEST_MAIN(CredentialTests)
#include "network_credentials_tests.moc"
