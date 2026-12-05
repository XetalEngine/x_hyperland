#include "network_view.h"
#include "browser.h"
#include "appearance.h"
#include "window.h"
#include "../network_help/guide.h"
#include <KDirLister>
#include <QtTest>

class FakeDiscovery : public NetworkDiscovery {
public:
  int scans=0,stops=0;
  bool running=false;
  void start() override { ++scans; running=true; emit started(); }
  void stop() override { if (running) { ++stops; running=false; emit finished("Search stopped."); } }
};

class FakeReachability : public NetworkReachability {
public:
  QList<NetworkEntry> requested;
  void check(const QList<NetworkEntry> &entries) override { requested=entries; }
};

class NetworkTests : public QObject {
  Q_OBJECT
  QTemporaryDir temporary;
  QString testPath;
  static KIO::UDSEntry server(const QString &name,const QString &url,const QString &mime="application/x-smb-server") {
    KIO::UDSEntry value;
    value.fastInsert(KIO::UDSEntry::UDS_NAME,name);
    value.fastInsert(KIO::UDSEntry::UDS_URL,url);
    value.fastInsert(KIO::UDSEntry::UDS_MIME_TYPE,mime);
    value.fastInsert(KIO::UDSEntry::UDS_FILE_TYPE,S_IFDIR);
    return value;
  }
  static NetworkEntry computer(const QString &name,const QString &url) {
    return *NetworkDiscovery::entry(server(name,url),QUrl("smb://"));
  }
private slots:
  void initTestCase() { QVERIFY(temporary.isValid()); qApp->setQuitOnLastWindowClosed(false); }
  void init() {
    testPath=temporary.path()+"/"+QString::fromLatin1(QTest::currentTestFunction());
    QVERIFY(QDir().mkpath(testPath)); qApp->setStyleSheet({});
  }
  void helpOpensThePackagedGuideWithoutNavigatingAway() {
    FakeReachability probe; NetworkComputers saved(testPath+"/network-computers.json",&probe);
    FakeDiscovery discovery; NetworkView view(nullptr,&discovery,&saved);
    QSignalSpy navigate(&view,&NetworkView::locationRequested);
    const auto oldPath=qgetenv("PATH");
    const auto restore=qScopeGuard([&] { qputenv("PATH",oldPath); qunsetenv("FUSION_HELP_TEST_OUTPUT"); });
    QFile opener(testPath+"/xdg-open"); QVERIFY(opener.open(QIODevice::WriteOnly));
    opener.write("#!/bin/sh\nprintf '%s\\n' \"$1\" > \"$FUSION_HELP_TEST_OUTPUT\"\n"); opener.close();
    QVERIFY(opener.setPermissions(QFile::ReadOwner|QFile::WriteOwner|QFile::ExeOwner));
    qputenv("PATH",testPath.toUtf8()); qputenv("FUSION_HELP_TEST_OUTPUT",(testPath+"/opened-url").toUtf8());
    view.resize(1100,720); view.show(); view.scan();
    auto *connections=view.findChild<QListWidget *>("networkConnections");
    QCOMPARE(connections->findItems("Help",Qt::MatchExactly).size(),1);
    connections->setCurrentItem(connections->findItems("Help",Qt::MatchExactly).first()); connections->setFocus();
    QTest::keyClick(connections,Qt::Key_Return);
    QVERIFY(view.selectedItems().isEmpty());
    QTRY_VERIFY(QFileInfo::exists(testPath+"/opened-url"));
    QFile output(testPath+"/opened-url"); QVERIFY(output.open(QIODevice::ReadOnly));
    const QUrl openedHelp(QString::fromUtf8(output.readAll()).trimmed());
    QVERIFY(openedHelp.isLocalFile()); QVERIFY(QFileInfo::exists(openedHelp.toLocalFile()));
    QVERIFY(openedHelp.toLocalFile().endsWith("/network_help/index.html"));
    QCOMPARE(openedHelp.fragment(),QString("windows")); QCOMPARE(navigate.count(),0);
  }
  void discoversWindowsAndLinuxAndKeepsResolvableAddresses() {
    const auto windows=computer("OFFICE-PC","smb://OFFICE-PC.kio-discovery-wsd/");
    QVERIFY(windows.computer); QCOMPARE(windows.url,QUrl("smb://OFFICE-PC.kio-discovery-wsd/"));
    const auto linuxHost=computer("studio","smb://studio.local/");
    QVERIFY(linuxHost.computer); QCOMPARE(linuxHost.name,QString("studio"));
    const auto alias=computer("office-pc","smb://office-pc/");
    QCOMPARE(alias.key,windows.key);
    QCOMPARE(computer("studio","smb://studio/").key,linuxHost.key);
    QVERIFY(computer("studio","smb://studio:1445/").key!=linuxHost.key);
  }
  void shortcutsUseTargetsAndNeverRunDesktopFiles() {
    auto value=server("Bluetooth","remote:/bluetooth");
    value.fastInsert(KIO::UDSEntry::UDS_TARGET_URL,"bluetooth:/");
    auto entry=NetworkDiscovery::entry(value,QUrl("remote:/"));
    QVERIFY(entry); QVERIFY(!entry->computer); QCOMPARE(entry->url,QUrl("bluetooth:/"));
    for (const auto &url : {"file:///tmp/run.desktop","https://example.test/","smb://user:secret@host/","smb://host/?password=secret"}) {
      auto bad=server("Bad",url); QVERIFY(!NetworkDiscovery::entry(bad,QUrl("smb://")));
    }
    QVERIFY(!NetworkDiscovery::entry(server(".","smb://"),QUrl("smb://")));
    QVERIFY(!NetworkDiscovery::entry(server("Printer","smb://host/printer"),QUrl("smb://")));
    const auto group=NetworkDiscovery::entry(server("WORKGROUP","smb://WORKGROUP/","application/x-smb-workgroup"),QUrl("smb://"));
    QVERIFY(group); QVERIFY(!group->computer);
  }
  void scanStreamsDeduplicatesFiltersAndRetainsSavedComputers() {
    FakeReachability probe; NetworkComputers saved(testPath+"/network-computers.json",&probe);
    FakeDiscovery discovery; NetworkView view(nullptr,&discovery,&saved); view.resize(1100,700); view.show(); view.scan();
    QCOMPARE(discovery.scans,1); QVERIFY(view.statusText().contains("Looking"));
    auto *list=view.findChild<QListWidget *>("networkComputers");
    emit discovery.found(computer("OFFICE-PC","smb://office-pc.kio-discovery-wsd/"));
    emit discovery.found(computer("office-pc","smb://office-pc/"));
    emit discovery.found(computer("studio","smb://studio.local/"));
    QCOMPARE(list->count(),2);
    view.setFilter("studio"); int visible=0;
    for (int i=0;i<list->count();++i) if (!list->item(i)->isHidden()) ++visible;
    QCOMPARE(visible,1);
    view.scan(); QCOMPARE(discovery.scans,2); QCOMPARE(list->count(),2);
    QCOMPARE(probe.requested.size(),2);
    emit probe.checked(computer("OFFICE-PC","smb://office-pc/").key,false);
    QCOMPARE(list->count(),2);
    QVERIFY(view.statusText().contains("1 offline"));
    emit discovery.finished("Network unavailable"); QCOMPARE(view.statusText(),QString("Network unavailable"));
    QVERIFY(!view.findChild<QLabel *>("networkEmpty")->isVisible());
  }
  void keyboardAndMiddleClickOpenDestinationsInTheRequestedTab() {
    FakeReachability probe; NetworkComputers saved(testPath+"/network-computers.json",&probe);
    FakeDiscovery discovery; NetworkView view(nullptr,&discovery,&saved); view.resize(1100,700); view.show(); view.scan();
    emit discovery.found(computer("OFFICE-PC","smb://office-pc/"));
    auto *list=view.findChild<QListWidget *>("networkComputers");
    list->setCurrentRow(0); list->setFocus(); QCoreApplication::processEvents();
    QSignalSpy open(&view,&NetworkView::locationRequested);
    QTest::keyClick(list,Qt::Key_Return); QCOMPARE(open.size(),1);
    QCOMPARE(open.first()[0].toUrl(),QUrl("smb://office-pc/")); QVERIFY(!open.first()[1].toBool());
    QTest::mouseClick(list->viewport(),Qt::MiddleButton,Qt::NoModifier,list->visualItemRect(list->item(0)).center());
    QCOMPARE(open.size(),2); QVERIFY(open.last()[1].toBool());
    QSignalSpy back(&view,&NetworkView::backRequested);
    QTest::mouseClick(list->viewport(),Qt::BackButton); QCOMPARE(back.size(),1);
    QSignalSpy connect(&view,&NetworkView::connectRequested);
    QTest::mouseClick(view.findChild<QPushButton *>("networkConnect"),Qt::LeftButton); QCOMPARE(connect.size(),1);
  }
  void stoppingAndHidingCancelAndReopeningResumes() {
    FakeReachability probe; NetworkComputers saved(testPath+"/network-computers.json",&probe);
    FakeDiscovery discovery; NetworkView view(nullptr,&discovery,&saved); view.resize(900,650); view.show(); view.scan();
    QTest::mouseClick(view.findChild<QPushButton *>("networkScan"),Qt::LeftButton);
    QCOMPARE(discovery.stops,1); QCOMPARE(view.statusText(),QString("Search stopped."));
    view.scan(); view.hide(); QCOMPARE(discovery.stops,2);
    view.show(); QCOMPARE(discovery.scans,3);
  }
  void discoveredComputerUsesItsAddressForOpeningAndSelection() {
    FakeReachability probe; NetworkComputers saved(testPath+"/network-computers.json",&probe);
    FakeDiscovery discovery; NetworkView view(nullptr,&discovery,&saved);
    view.resize(1100,700); view.show(); view.scan();
    auto host=computer("HYPERFUSION","smb://hyperfusion/"); host.address="192.0.2.73";
    emit discovery.found(host);
    auto *list=view.findChild<QListWidget *>("networkComputers"); list->setCurrentRow(0); list->setFocus();
    QSignalSpy open(&view,&NetworkView::locationRequested);
    QTest::keyClick(list,Qt::Key_Return); QCOMPARE(open.size(),1);
    QCOMPARE(open.first()[0].toUrl(),QUrl("smb://192.0.2.73/"));
    QCOMPARE(view.selectedItems().first().url(),QUrl("smb://192.0.2.73/"));
    QCOMPARE(saved.entries().first().key,host.key);
  }
  void immediateCancellationDoesNotStartDiscoveryWork() {
    NetworkDiscovery discovery;
    QSignalSpy found(&discovery,&NetworkDiscovery::found), done(&discovery,&NetworkDiscovery::finished);
    connect(&discovery,&NetworkDiscovery::started,&discovery,&NetworkDiscovery::stop);
    discovery.start(); QCOMPARE(done.size(),1);
    QCOMPARE(done.first().first().toString(),QString("Search stopped."));
    QTest::qWait(50); QVERIFY(found.isEmpty()); QCOMPARE(done.size(),1);
  }
  void browsingComputersAndAllConnectionsReturnsToNetwork() {
    FakeDiscovery discovery; Fusion::Preferences prefs(testPath+"/browser.ini");
    FakeReachability probe; NetworkComputers saved(testPath+"/network-computers.json",&probe);
    Drives drives(nullptr,false); Browser tab(&prefs,&drives,nullptr,&discovery,&saved);
    tab.navigate(QUrl("remote:/")); QCOMPARE(discovery.scans,1);
    QVERIFY(tab.stack->currentWidget()==tab.network);
    for (const auto &url : {"smb://office-pc/","smb://studio.local/","bluetooth:/","afc:/","mtp:/","kdeconnect:/"}) {
      emit tab.network->locationRequested(QUrl(url),false); tab.model->dirLister()->stop();
      QCOMPARE(tab.location(),QUrl(url)); QVERIFY(tab.navigator->goBack());
      QCOMPARE(tab.location(),QUrl("remote:/")); QVERIFY(tab.stack->currentWidget()==tab.network);
      QVERIFY(tab.navigator->goForward()); tab.model->dirLister()->stop(); QCOMPARE(tab.location(),QUrl(url));
      QVERIFY(tab.navigator->goBack()); QCOMPARE(tab.location(),QUrl("remote:/"));
    }
    const auto scans=discovery.scans; tab.navigate(QUrl("remote:/")); QCOMPARE(discovery.scans,scans+1);
    tab.refresh(); QCOMPARE(discovery.scans,scans+2);
  }
  void backRestoresSelectionAfterAsynchronousDiscovery() {
    FakeDiscovery discovery; Fusion::Preferences prefs(testPath+"/selection.ini");
    FakeReachability probe; NetworkComputers saved(testPath+"/network-computers.json",&probe);
    Drives drives(nullptr,false); Browser tab(&prefs,&drives,nullptr,&discovery,&saved);
    tab.navigate(QUrl("remote:/"));
    emit discovery.found(computer("studio","smb://studio.local/"));
    auto *list=tab.network->findChild<QListWidget *>("networkComputers"); list->setCurrentRow(0);
    tab.filter->setText("studio"); tab.navigate(QUrl("smb://studio.local/")); tab.model->dirLister()->stop();
    QVERIFY(tab.navigator->goBack()); QCOMPARE(tab.filter->text(),QString("studio"));
    QCOMPARE(tab.selectedUrls(),QList<QUrl>{QUrl("smb://studio.local/")});
    emit discovery.found(computer("studio","smb://studio.local/"));
    QCOMPARE(tab.selectedUrls(),QList<QUrl>{QUrl("smb://studio.local/")});
  }
  void twoRowsFitWithThemedPaddingAndMoreRowsCanScroll() {
    FakeReachability probe; NetworkComputers saved(testPath+"/computers.json",&probe);
    Fusion::Preferences settings(testPath+"/style.ini"); settings.settings.setValue("network/viewMode","win11-themed");
    FakeDiscovery discovery; NetworkView view(nullptr,&discovery,&saved,&settings);
    // Reproduce the padding that used to leave the second row clipped.
    qApp->setStyleSheet("QListWidget { padding: 14px; } QScrollBar:vertical { width: 12px; }");
    view.resize(1100,720); view.show(); view.scan();
    for (const auto &pair : {qMakePair("Bluetooth","bluetooth:/"),qMakePair("Apple Devices","afc:/"),
         qMakePair("KDE Connect Devices","kdeconnect:/"),qMakePair("MTP Devices","mtp:/"),qMakePair("Shared Folders (SMB)","smb://")}) {
      auto value=server(pair.first,pair.second); value.fastInsert(KIO::UDSEntry::UDS_TARGET_URL,pair.second);
      emit discovery.found(*NetworkDiscovery::entry(value,QUrl("remote:/")));
    }
    emit discovery.finished("");
    auto *list=view.findChild<QListWidget *>("networkConnections");
    QTRY_VERIFY(list->viewport()->height()>=2*list->gridSize().height());
    QTRY_VERIFY(!list->verticalScrollBar()->isVisible());
    for (int i=0;i<list->count();++i) QVERIFY2(list->viewport()->rect().contains(list->visualItemRect(list->item(i))),"Both rows must fit fully");
    view.resize(740,720);
    QTRY_VERIFY(list->verticalScrollBar()->isVisible());
    QVERIFY(list->verticalScrollBar()->maximum()>0);
    view.resize(1100,720);
    QTRY_VERIFY(!list->verticalScrollBar()->isVisible());
    QTRY_VERIFY(list->viewport()->rect().contains(list->visualItemRect(list->item(5))));
    view.setFilter("Bluetooth"); QTRY_VERIFY(list->height()<170);
    view.setFilter(""); QTRY_VERIFY(list->viewport()->height()>=2*list->gridSize().height());
  }
  void explorerLayoutsKeepSelectionActionsAndTheirOwnSavedPreference() {
    FakeReachability probe; NetworkComputers saved(testPath+"/computers.json",&probe);
    FakeDiscovery discovery; Fusion::Preferences settings(testPath+"/settings.ini");
    settings.settings.setValue("computer/viewMode","win11-themed");
    NetworkView view(nullptr,&discovery,&saved,&settings); view.resize(1100,720); view.show(); view.scan();
    auto *choices=view.findChild<QWidget *>("networkViewButtons"); QVERIFY(choices);
    QCOMPARE(choices->findChildren<QToolButton *>().size(),8);
    QVERIFY(view.findChild<QToolButton *>("networkView_win11-themed")->isChecked());
    emit discovery.found(computer("OFFICE-PC","smb://office-pc/"));
    auto *list=view.findChild<QListWidget *>("networkComputers"); list->setCurrentRow(0);
    QSignalSpy open(&view,&NetworkView::locationRequested);
    for (auto *button : choices->findChildren<QToolButton *>()) {
      const auto mode=button->property("viewMode").toString(); button->click();
      QTRY_COMPARE(list->property("explorerMode").toString(),mode);
      QCOMPARE(view.selectedItems().size(),1); QCOMPARE(view.selectedItems().first().url(),QUrl("smb://office-pc/"));
      list->setFocus(); const auto before=open.size(); QTest::keyClick(list,Qt::Key_Return);
      QCOMPARE(open.size(),before+1); QVERIFY(!open.last()[1].toBool());
      QTest::mouseClick(list->viewport(),Qt::MiddleButton,Qt::NoModifier,list->visualItemRect(list->item(0)).center());
      QCOMPARE(open.size(),before+2); QVERIFY(open.last()[1].toBool());
      QCOMPARE(settings.settings.value("network/viewMode").toString(),mode);
      QCOMPARE(settings.settings.value("computer/viewMode").toString(),QString("win11-themed"));
      for (const auto size : {QSize(510,620),QSize(1100,720)}) {
        view.resize(size); QTest::qWait(30); QCOMPARE(view.size(),size);
        for (auto *choice : choices->findChildren<QToolButton *>())
          QVERIFY2(view.rect().contains(QRect(choice->mapTo(&view,QPoint()),choice->size())),qPrintable(mode));
        for (const auto &name : {"networkConnect","networkSavedCredentials","networkScan"}) {
          const auto *action=view.findChild<QPushButton *>(name); QVERIFY(action);
          QVERIFY(view.rect().contains(QRect(action->mapTo(&view,QPoint()),action->size())));
        }
        QCOMPARE(view.findChild<QScrollArea *>("networkBrowser")->horizontalScrollBar()->maximum(),0);
      }
    }
    auto *computerGroup=view.findChild<QAbstractButton *>("networkSection_computers");
    computerGroup->click(); QVERIFY(view.selectedItems().isEmpty());
    view.findChild<QToolButton *>("networkView_win7-themed")->click(); list->setCurrentRow(0);
    view.findChild<QToolButton *>("networkView_win11-themed")->click();
    QVERIFY(!computerGroup->isChecked()); QVERIFY(view.selectedItems().isEmpty());
    computerGroup->click();
    view.findChild<QToolButton *>("networkView_win10-themed")->click();
    auto *group=view.findChild<QAbstractButton *>("networkSection_connections"); QVERIFY(group); group->click();
    QVERIFY(!view.findChild<QListWidget *>("networkConnections")->isVisible());
    view.scan(); QCOMPARE(view.findChild<QListWidget *>("networkConnections")->findItems("Help",Qt::MatchExactly).size(),1);
    NetworkView reopened(nullptr,&discovery,&saved,&settings); reopened.resize(1100,720); reopened.show();
    QVERIFY(reopened.findChild<QToolButton *>("networkView_win10-themed")->isChecked());
    QVERIFY(!reopened.findChild<QAbstractButton *>("networkSection_connections")->isChecked());
    reopened.findChild<QAbstractButton *>("networkSection_connections")->click();
    QVERIFY(reopened.findChild<QListWidget *>("networkConnections")->isVisible());
  }
  void sidebarShowsSavedComputersExpandedAndRemembersCollapse() {
    const auto settings=testPath+"/settings.ini";
    auto *saved=NetworkComputers::forSettings(settings);
    auto host=computer("Studio Linux","smb://studio.invalid/"); host.address="192.0.2.73";
    QVERIFY(saved->remember(host));
    FilesWindow window(Fusion::computerUrl(),false,settings);
    window.setAttribute(Qt::WA_DeleteOnClose,false);
    auto *tree=window.findChild<QTreeWidget *>("places"); QVERIFY(tree);
    auto root=[&] { return tree->findItems("Network",Qt::MatchExactly).value(0); };
    QVERIFY(root()); QVERIFY(root()->isExpanded()); QCOMPARE(root()->childCount(),1);
    QCOMPARE(root()->child(0)->text(0),QString("Studio Linux"));
    QCOMPARE(root()->child(0)->data(0,Qt::UserRole).toString(),QString("smb://192.0.2.73/"));
    QVERIFY(!root()->child(0)->icon(0).isNull());
    root()->setExpanded(false);
    QVERIFY(saved->remember(computer("Family NAS","smb://nas.invalid/")));
    QCOMPARE(root()->childCount(),2); QVERIFY(!root()->isExpanded());
    QVERIFY(saved->forget(host.key)); QCOMPARE(root()->childCount(),1);
    FilesWindow reopened(Fusion::computerUrl(),false,settings);
    reopened.setAttribute(Qt::WA_DeleteOnClose,false);
    auto *next=reopened.findChild<QTreeWidget *>("places")->findItems("Network",Qt::MatchExactly).value(0);
    QVERIFY(next); QVERIFY(!next->isExpanded()); QCOMPARE(next->childCount(),1);
  }
  void themedPreview() {
    const auto artifacts=qEnvironmentVariable("XETAL_TEST_ARTIFACTS");
    if (artifacts.isEmpty()) QSKIP("Optional visual capture");
    FakeReachability probe; NetworkComputers saved(testPath+"/network-computers.json",&probe);
    FakeDiscovery discovery; NetworkView view(nullptr,&discovery,&saved); view.resize(1170,760);
    Fusion::Appearance appearance(temporary.path()+"/preview.ini");
    QSignalSpy ready(&appearance,&Fusion::Appearance::initialized); QTRY_VERIFY_WITH_TIMEOUT(!ready.isEmpty(),15000);
    view.show(); view.scan();
    emit discovery.found(computer("OFFICE-PC","smb://office-pc.kio-discovery-wsd/"));
    emit discovery.found(computer("Studio Linux","smb://studio.local/"));
    emit discovery.found(computer("Family NAS","smb://nas.local/"));
    saved.refreshAvailability(); emit probe.checked(computer("OFFICE-PC","smb://office-pc/").key,false);
    for (const auto &pair : {qMakePair("Bluetooth","bluetooth:/"),qMakePair("Apple Devices","afc:/"),qMakePair("KDE Connect Devices","kdeconnect:/"),qMakePair("MTP Devices","mtp:/"),qMakePair("Shared Folders (SMB)","smb://")}) {
      auto value=server(pair.first,pair.second); value.fastInsert(KIO::UDSEntry::UDS_TARGET_URL,pair.second);
      emit discovery.found(*NetworkDiscovery::entry(value,QUrl("remote:/")));
    }
    emit discovery.finished(""); QCoreApplication::processEvents();
    auto *shortcuts=view.findChild<QListWidget *>("networkConnections");
    QTRY_VERIFY(shortcuts->viewport()->height()>=2*shortcuts->gridSize().height());
    QTRY_VERIFY(!shortcuts->verticalScrollBar()->isVisible());
    for (int i=0;i<shortcuts->count();++i) QVERIFY(shortcuts->viewport()->rect().contains(shortcuts->visualItemRect(shortcuts->item(i))));
    for (auto *button : view.findChild<QWidget *>("networkViewButtons")->findChildren<QToolButton *>()) {
      button->click(); QCoreApplication::processEvents(); QTest::qWait(40);
      const auto mode=button->property("viewMode").toString();
      QVERIFY(view.grab().save(artifacts+"/network-"+mode+".png"));
    }
    QVERIFY(view.grab().save(artifacts+"/network.png"));
    view.resize(650,580);
    QTRY_VERIFY(shortcuts->verticalScrollBar()->isVisible());
    QTRY_VERIFY(shortcuts->viewport()->height()>=2*shortcuts->gridSize().height());
    QVERIFY(view.grab().save(artifacts+"/network-small.png"));
  }
  void liveDiscovery() {
    if (!qEnvironmentVariableIsSet("XETAL_NETWORK_LIVE_CHECK")) QSKIP("Explicit local network check only");
    const auto artifacts=qEnvironmentVariable("XETAL_TEST_ARTIFACTS"); QVERIFY(!artifacts.isEmpty());
    NetworkComputers saved(testPath+"/network-computers.json");
    NetworkDiscovery discovery; NetworkView view(nullptr,&discovery,&saved); view.resize(1100,720);
    Fusion::Appearance appearance(temporary.path()+"/live.ini"); QSignalSpy ready(&appearance,&Fusion::Appearance::initialized);
    QTRY_VERIFY_WITH_TIMEOUT(!ready.isEmpty(),15000);
    QJsonArray found; connect(&discovery,&NetworkDiscovery::found,&view,[&](const NetworkEntry &entry) {
      found.append(QJsonObject{{"name",entry.name},{"url",entry.url.toString()},{"computer",entry.computer},{"address",entry.address}});
    });
    QSignalSpy done(&discovery,&NetworkDiscovery::finished); view.show(); view.scan();
    QTRY_VERIFY_WITH_TIMEOUT(!done.isEmpty(),35000);
    QFile result(artifacts+"/discovery.json"); QVERIFY(result.open(QIODevice::WriteOnly));
    result.write(QJsonDocument(QJsonObject{{"entries",found},{"status",view.statusText()}}).toJson());
    const auto expected=qEnvironmentVariable("XETAL_NETWORK_EXPECT_HOST");
    if (!expected.isEmpty()) {
      const auto entries=saved.entries();
      QVERIFY(std::any_of(entries.begin(),entries.end(),[&](const NetworkEntry &entry) {
        return entry.name.compare(expected,Qt::CaseInsensitive)==0 && entry.state==NetworkState::Online;
      }));
    }
    QVERIFY(view.grab().save(artifacts+"/network-live.png"));
    for (auto *widget : QApplication::topLevelWidgets()) QVERIFY(!qobject_cast<QDialog *>(widget));
  }
};
QTEST_MAIN(NetworkTests)
#include "network_tests.moc"
