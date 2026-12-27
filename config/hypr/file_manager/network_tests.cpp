#include "network_view.h"
#include "network_open.h"
#include "applications.h"
#include <QTcpServer>
#include <QTcpSocket>
#include "google_drive.h"
#include "google_drive_setup.h"
#include "transfers.h"
#include <KJob>
#include "browser.h"
#include "appearance.h"
#include "window.h"
#include "../network_help/guide.h"
#include <KDirLister>
#include <QtTest>
#include <QtTest/qtestwheel.h>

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
signals:
  void driveWebsite(const QUrl &url);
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
  void googleDriveImportsDesktopJsonAndLinksToItsProject() {
    QWidget host;
    GoogleDriveSetup form(&host);
    form.show();
    auto *importButton = form.findChild<QPushButton *>("googleDriveImportJson");
    auto *overview = form.findChild<QPushButton *>("googleDriveAuthOverview");
    auto *testers = form.findChild<QPushButton *>("googleDriveTestUsers");
    auto *guide = form.findChild<QPushButton *>("googleDriveSetupGuide");
    auto *scopes = form.findChild<QPushButton *>("googleDriveDataAccess");
    auto *clients = form.findChild<QPushButton *>("googleDriveClients");
    auto *copyScope = form.findChild<QPushButton *>("googleDriveCopyScope");
    auto *submit = form.findChild<QPushButton *>("googleDriveConnect");
    auto *feedback = form.findChild<QLabel *>("googleDriveSetupFeedback");
    QVERIFY(importButton && overview && testers && guide && submit && feedback && scopes && clients && copyScope);
    auto *accountStep = form.findChild<QGroupBox *>("googleDriveTestAccountStep");
    QVERIFY(accountStep && accountStep->isAncestorOf(testers));
    QVERIFY(!accountStep->isAncestorOf(overview));
    copyScope->click();
    QCOMPARE(QApplication::clipboard()->text(), QString("https://www.googleapis.com/auth/drive"));
    const auto restore = qScopeGuard([] { QDesktopServices::unsetUrlHandler("https"); });
    QSignalSpy urls(this, &NetworkTests::driveWebsite);
    QDesktopServices::setUrlHandler("https", this, "driveWebsite");
    overview->click();
    QCOMPARE(urls.takeFirst().first().toUrl(), QUrl("https://console.cloud.google.com/auth/overview"));
    const auto source = testPath + "/google-desktop.json";
    auto selectJson = [&](const QByteArray &data, bool quick = false) {
      QFile file(source);
      QVERIFY(file.open(QIODevice::WriteOnly | QIODevice::Truncate));
      QCOMPARE(file.write(data), data.size()); file.close();
      auto *button = quick ? form.findChild<QPushButton *>("googleDriveQuickImport") : importButton;
      QVERIFY(button);
      button->click();
      QPointer<QFileDialog> picker(form.findChild<QFileDialog *>("googleDriveJsonPicker"));
      QVERIFY(picker);
      picker->setDirectory(testPath);
      picker->selectFile(source);
      QVERIFY(QMetaObject::invokeMethod(picker, "accept", Qt::QueuedConnection));
      QTRY_VERIFY(picker.isNull());
    };
    selectJson(R"({"web":{"client_id":"fake.apps.googleusercontent.com","client_secret":"web-only"}})");
    QVERIFY(!submit->isEnabled());
    QVERIFY(feedback->text().contains("Desktop app"));
    form.findChild<QLineEdit *>("googleDriveAppName")->setText("My laptop");
    const QJsonObject desktop{{"client_id", "fake.apps.googleusercontent.com"}, {"client_secret", "secret-fixture"},
                              {"project_id", "my-drive-123"}, {"auth_uri", "https://invalid.example/"}};
    selectJson(QJsonDocument(QJsonObject{{"installed", desktop}}).toJson(), true);
    const auto imported = form.credentials();
    QCOMPARE(imported.value("client_id").toString(), QString("fake.apps.googleusercontent.com"));
    QVERIFY(imported.value("client_secret").toString() == "secret-fixture");
    QCOMPARE(imported.value("app_name").toString(), QString("My laptop"));
    QVERIFY(submit->isEnabled());
    selectJson(QByteArray(65537, ' '));
    QVERIFY(form.credentials() == imported);
    selectJson(R"({"installed":{"client_id":"other.apps.googleusercontent.com","client_secret":"****abcd"}})");
    QVERIFY(form.credentials() == imported);
    testers->click();
    QCOMPARE(urls.takeFirst().first().toUrl(), QUrl("https://console.cloud.google.com/auth/audience?project=my-drive-123"));
    overview->click();
    QCOMPARE(urls.takeFirst().first().toUrl(), QUrl("https://console.cloud.google.com/auth/overview?project=my-drive-123"));
    scopes->click();
    QCOMPARE(urls.takeFirst().first().toUrl(), QUrl("https://console.cloud.google.com/auth/scopes?project=my-drive-123"));
    clients->click();
    QCOMPARE(urls.takeFirst().first().toUrl(), QUrl("https://console.cloud.google.com/auth/clients?project=my-drive-123"));

    QFile opener(testPath+"/xdg-open"); QVERIFY(opener.open(QIODevice::WriteOnly));
    opener.write("#!/bin/sh\nprintf '%s\\n' \"$1\" > \"$FUSION_HELP_TEST_OUTPUT\"\n"); opener.close();
    QVERIFY(opener.setPermissions(QFile::ReadOwner|QFile::WriteOwner|QFile::ExeOwner));
    const auto oldPath = qgetenv("PATH");
    const auto resetPath = qScopeGuard([&] { qputenv("PATH",oldPath); qunsetenv("FUSION_HELP_TEST_OUTPUT"); });
    qputenv("PATH", testPath.toUtf8()+":"+oldPath);
    qputenv("FUSION_HELP_TEST_OUTPUT", (testPath+"/guide-url").toUtf8());
    guide->click();
    QTRY_VERIFY(QFileInfo::exists(testPath+"/guide-url"));
    QFile opened(testPath+"/guide-url"); QVERIFY(opened.open(QIODevice::ReadOnly));
    const QUrl target(QString::fromUtf8(opened.readAll()).trimmed());
    QVERIFY(target.isLocalFile() && QFileInfo::exists(target.toLocalFile()));
    QVERIFY(target.toLocalFile().endsWith("/network_help/google-drive.html"));
    QCOMPARE(target.fragment(), QString("project=my-drive-123"));
    opened.close();
    for (const auto &step : {"platform", "test-users", "data-access", "desktop-client", "download-json"}) {
      QVERIFY(QFile::remove(testPath + "/guide-url"));
      auto *picture = form.findChild<QLabel *>(QString("googleDrivePictures_") + step);
      QVERIFY(picture);
      QVERIFY(QMetaObject::invokeMethod(picture, "linkActivated", Q_ARG(QString, "pictures")));
      QTRY_VERIFY(QFileInfo(testPath + "/guide-url").size() > 0);
      QVERIFY(opened.open(QIODevice::ReadOnly));
      const QUrl specific(QString::fromUtf8(opened.readAll()).trimmed());
      opened.close();
      QCOMPARE(specific.toLocalFile(), target.toLocalFile());
      QCOMPARE(specific.fragment(), QString(step));
      QCOMPARE(QUrlQuery(specific).queryItemValue("project"), QString("my-drive-123"));
    }
    auto *id = form.findChild<QLineEdit *>("googleDriveClientId");
    id->setFocus(); id->selectAll(); QTest::keyClicks(id, "other.apps.googleusercontent.com");
    testers->click();
    QCOMPARE(urls.takeFirst().first().toUrl(), QUrl("https://console.cloud.google.com/auth/audience"));
  }
  void googleDriveSetupFitsAndCentersOnDesktop() {
    const auto workArea = QApplication::primaryScreen()->availableGeometry();
    if (workArea.width() < 1400 || workArea.height() < 1000)
      QSKIP("Run on the 1920x1080 virtual display for the desktop layout check");
    Fusion::Appearance appearance(testPath + "/appearance.ini");
    QSignalSpy ready(&appearance, &Fusion::Appearance::initialized);
    QTRY_VERIFY_WITH_TIMEOUT(!ready.isEmpty(), 15000);
    QWidget host;
    host.setGeometry(40, 50, 420, 300); host.show();
    GoogleDriveSetup form(&host);
    form.show();
    auto *scroll = form.findChild<QScrollArea *>("googleDriveRegistrationScroll");
    auto *left = form.findChild<QWidget *>("googleDrivePreparation");
    auto *right = form.findChild<QGroupBox *>("googleDriveFinishStep");
    QVERIFY(scroll && left && right);
    QTest::qWait(50); // Let scroll-area geometry settle after the first show.
    QTRY_COMPARE(scroll->verticalScrollBar()->maximum(), 0);
    QCOMPARE(scroll->horizontalScrollBar()->maximum(), 0);
    const int contentBottom = right->mapTo(scroll->viewport(), right->rect().bottomLeft()).y();
    QVERIFY(scroll->viewport()->rect().bottom() - contentBottom <= 8);
    QVERIFY(left->geometry().right() < right->geometry().left());
    QVERIFY(workArea.contains(form.frameGeometry()));
    QVERIFY((form.frameGeometry().center() - workArea.center()).manhattanLength() <= 2);
    for (auto *editor : form.findChildren<QLineEdit *>())
      QVERIFY(scroll->viewport()->rect().contains(QRect(editor->mapTo(scroll->viewport(), QPoint()), editor->size())));
    for (auto *label : form.findChildren<QLabel *>())
      if (label->isVisible() && label->wordWrap())
        QVERIFY2(label->height() >= label->heightForWidth(label->width()), qPrintable(label->text()));
    const auto artifacts = qEnvironmentVariable("XETAL_TEST_ARTIFACTS");
    if (!artifacts.isEmpty()) QVERIFY(form.grab().save(artifacts + "/drive-setup-desktop.png"));
  }
  void googleDriveSetupKeepsTextReadableInShortWindows() {
    const auto prefs = testPath + "/appearance.ini";
    QSettings theme(prefs, QSettings::IniFormat);
    theme.setValue("appearance/theme", "ghostspectre"); theme.sync();
    Fusion::Appearance appearance(prefs);
    QSignalSpy ready(&appearance, &Fusion::Appearance::initialized);
    QTRY_VERIFY_WITH_TIMEOUT(!ready.isEmpty(), 15000);
    QWidget host;
    GoogleDriveSetup form(&host);
    form.show();
    auto editors = form.findChildren<QLineEdit *>();
    QCOMPARE(editors.size(), 3);
    auto *scroll = form.findChild<QScrollArea *>("googleDriveRegistrationScroll");
    auto *testers = form.findChild<QPushButton *>("googleDriveTestUsers");
    auto *submit = form.findChild<QPushButton *>("googleDriveConnect");
    auto *importButton = form.findChild<QPushButton *>("googleDriveImportJson");
    auto *notice = form.findChild<QLabel *>("googleDriveDownloadNotice");
    auto *id = form.findChild<QLineEdit *>("googleDriveClientId");
    QVERIFY(scroll && testers && submit && importButton && notice && id);
    QCOMPARE(scroll->verticalScrollBar()->value(), 0);
    QCOMPARE(importButton->parentWidget(), id->parentWidget());
    QCOMPARE(notice->parentWidget(), id->parentWidget());
    QVERIFY(notice->text().contains("Download JSON"));
    id->setText("fixture.apps.googleusercontent.com");
    form.findChild<QLineEdit *>("googleDriveClientSecret")->setText("fixture-value");
    form.findChild<QLineEdit *>("googleDriveAppName")->setText("Personal Drive");
    // The copy confirmation is wider than the initial button label.
    form.findChild<QPushButton *>("googleDriveCopyScope")->click();
    for (const QSize size : {QSize(560,583), QSize(480,470), QSize(730,770)}) {
      form.resize(size);
      QCoreApplication::processEvents();
      QCOMPARE(form.size(), size);
      for (auto *editor : editors) {
        QVERIFY2(editor->height() >= editor->sizeHint().height(), qPrintable(
            QString("%1 is %2 px high, needs %3").arg(editor->objectName()).arg(editor->height()).arg(editor->sizeHint().height())));
        // Check the complete field, not Qt's input-method cursor rectangle
        // (which ensureWidgetVisible uses for line edits).
        const auto center = editor->mapTo(scroll->widget(), editor->rect().center());
        scroll->ensureVisible(center.x(), center.y(), editor->width()/2 + 1, editor->height()/2 + 12);
        const auto visibleRect = QRect(editor->mapTo(scroll->viewport(), QPoint()), editor->size());
        QVERIFY2(scroll->viewport()->rect().contains(visibleRect), qPrintable(
            QString("%1: %2,%3 %4x%5 in %6x%7; scroll %8/%9")
              .arg(editor->objectName()).arg(visibleRect.x()).arg(visibleRect.y()).arg(visibleRect.width()).arg(visibleRect.height())
              .arg(scroll->viewport()->width()).arg(scroll->viewport()->height())
              .arg(scroll->verticalScrollBar()->value()).arg(scroll->verticalScrollBar()->maximum())));
      }
      QVERIFY(notice->geometry().bottom() < importButton->geometry().top());
      QVERIFY(importButton->geometry().bottom() < id->geometry().top());
      QVERIFY(form.rect().contains(QRect(submit->mapTo(&form, QPoint()), submit->size())));
      QCOMPARE(scroll->horizontalScrollBar()->maximum(), 0);
      for (auto *label : form.findChildren<QLabel *>()) {
        if (label->isVisible() && label->wordWrap())
          QVERIFY2(label->height() >= label->heightForWidth(label->width()), qPrintable(label->text()));
      }
      QVERIFY(scroll->verticalScrollBar()->maximum() > 0);
      for (auto *control : {testers, importButton, form.findChild<QPushButton *>("googleDriveDataAccess"),
                            form.findChild<QPushButton *>("googleDriveClients"), form.findChild<QPushButton *>("googleDriveCopyScope")}) {
        QVERIFY(control);
        scroll->ensureWidgetVisible(control, 0, 0);
        QVERIFY(scroll->viewport()->rect().contains(QRect(control->mapTo(scroll->viewport(), QPoint()), control->size())));
        QVERIFY(form.rect().contains(QRect(submit->mapTo(&form, QPoint()), submit->size())));
      }
      scroll->verticalScrollBar()->setValue(0);
      const auto artifacts = qEnvironmentVariable("XETAL_TEST_ARTIFACTS");
      if (!artifacts.isEmpty() && size == QSize(560,583))
        QVERIFY(form.grab().save(artifacts + "/drive-setup-short.png"));
      form.showError(FusionI18n::text("Choose the JSON saved when your Desktop app was created, then select your test account and connect again."));
    }
    form.activateWindow();
    QVERIFY(QTest::qWaitForWindowActive(&form));
    form.findChild<QPushButton *>("googleDriveQuickImport")->setFocus();
    QSet<QLineEdit *> visited;
    for (int tab = 0; tab < 60 && visited.size() < editors.size(); ++tab) {
      QVERIFY(QApplication::focusWidget());
      QTest::keyClick(QApplication::focusWidget(), Qt::Key_Tab);
      if (auto *editor = qobject_cast<QLineEdit *>(QApplication::focusWidget()); editors.contains(editor)) {
        visited.insert(editor);
        QVERIFY(scroll->viewport()->rect().contains(editor->mapTo(scroll->viewport(), editor->rect().center())));
      }
    }
    QCOMPARE(visited.size(), editors.size());
  }
  void googleDriveTileOpensAndForgetsOnlyItsOwnAccount() {
    const auto oldRoot = qgetenv("XETAL_FILES_ROOT"), oldConfig = qgetenv("XDG_CONFIG_HOME"), oldRuntime = qgetenv("XDG_RUNTIME_DIR");
    const auto restore = qScopeGuard([&] {
      QDesktopServices::unsetUrlHandler("https");
      auto reset = [](const char *name, const QByteArray &value) { if (value.isNull()) qunsetenv(name); else qputenv(name, value); };
      reset("XETAL_FILES_ROOT", oldRoot); reset("XDG_CONFIG_HOME", oldConfig); reset("XDG_RUNTIME_DIR", oldRuntime);
      GoogleDrive::instance()->refresh();
    });
    const auto prefsPath = testPath + "/settings.ini";
    FilesWindow window(Fusion::computerUrl(), false, prefsPath);
    window.setAttribute(Qt::WA_DeleteOnClose, false); window.resize(1100, 740); window.show();
    auto *tree = window.findChild<QTreeWidget *>("places"); QVERIFY(tree);
    auto sidebarDrive = [&] {
      return tree->findItems("My Google Drive", Qt::MatchExactly | Qt::MatchRecursive).value(0);
    };
    QVERIFY(!sidebarDrive());
    qputenv("XETAL_FILES_ROOT", testPath.toUtf8());
    qputenv("XDG_CONFIG_HOME", (testPath + "/config").toUtf8());
    qputenv("XDG_RUNTIME_DIR", (testPath + "/run").toUtf8());
    QVERIFY(QDir().mkpath(testPath + "/file_manager"));
    QImage avatar(24, 24, QImage::Format_RGB32);
    avatar.fill(QColor("#43b7a6"));
    QVERIFY(avatar.save(testPath + "/file_manager/test-avatar.png"));
    QFile helper(testPath + "/file_manager/google_drive.py");
    QVERIFY(helper.open(QIODevice::WriteOnly));
    helper.write(R"PY(import json, os, shutil, sys
from pathlib import Path
account = Path(os.environ['XDG_CONFIG_HOME']) / 'hyperfusion/google-drive/account'
identity = 'a' * 32
mount = Path(os.environ['XDG_RUNTIME_DIR']) / 'hyperfusion-google-drive' / identity / 'My Google Drive'
if sys.argv[1:] == ['connect']:
    details = json.load(sys.stdin)
    assert details['client_id'] == 'fixture.apps.googleusercontent.com'
    assert details['app_name'] == 'Personal Drive'
    assert details['client_secret'] not in os.environ.values()
    if details['client_secret'] == 'waiting-fixture':
        import time
        time.sleep(30)
    if details['client_secret'] != 'fixture-value':
        print(json.dumps(dict(error='Check your client secret.')))
        sys.exit(1)
    if not Path(__file__).with_name('tools-installed').is_file():
        print(json.dumps(dict(missingTools=True, error='Install Drive support?')))
        sys.exit(1)
    account.mkdir(parents=True)
    (account / 'profile.json').write_text(json.dumps(dict(id=identity, name='Example Person', app_name=details['app_name'])))
    shutil.copyfile(Path(__file__).with_name('test-avatar.png'), account / 'avatar.png')
    mount.mkdir(parents=True, exist_ok=True)
    print(json.dumps(dict(path=str(mount))))
elif sys.argv[1:] == ['install']:
    Path(__file__).with_name('tools-installed').touch()
    print(json.dumps(dict(installed=True)))
elif sys.argv[1:] == ['open']:
    if not account.exists():
        print(json.dumps(dict(registrationUnavailable=True, error='Set up your own Google app.')))
        sys.exit(1)
    print(json.dumps(dict(path=str(mount))))
elif sys.argv[1:] == ['logout']:
    shutil.rmtree(account)
    print(json.dumps(dict(loggedOut=True)))
elif sys.argv[1:] == ['share']:
    request = json.load(sys.stdin)
    assert Path(request['path']) == mount/'share me.txt'
    print(json.dumps(dict(access=request['access'], url='https://drive.google.com/open?id=fixture')))
)PY"); helper.close();
    FakeReachability probe; NetworkComputers saved(testPath + "/computers.json", &probe);
    FakeDiscovery discovery; Fusion::Preferences prefs(prefsPath);
    NetworkView view(nullptr, &discovery, &saved, &prefs);
    view.resize(900, 640); view.show(); view.scan(); view.scan();
    auto *list = view.findChild<QListWidget *>("networkConnections");
    const auto matches = list->findItems("My Google Drive", Qt::MatchExactly);
    QCOMPARE(matches.size(), 1);
    auto *tile = matches.first();
    list->setCurrentItem(tile);
    QVERIFY(view.selectedItems().isEmpty());
    QSignalSpy open(&view, &NetworkView::locationRequested);
    QSignalSpy website(this, &NetworkTests::driveWebsite);
    QDesktopServices::setUrlHandler("https", this, "driveWebsite");
    QTest::keyClick(list, Qt::Key_Return);
    QTRY_VERIFY(view.findChild<GoogleDriveSetup *>());
    QPointer<GoogleDriveSetup> form = view.findChild<GoogleDriveSetup *>();
    auto *cloud = form->findChild<QPushButton *>("googleDriveCloudConsole");
    auto *name = form->findChild<QLineEdit *>("googleDriveAppName");
    auto *id = form->findChild<QLineEdit *>("googleDriveClientId");
    auto *secret = form->findChild<QLineEdit *>("googleDriveClientSecret");
    auto *submit = form->findChild<QPushButton *>("googleDriveConnect");
    auto *feedback = form->findChild<QLabel *>("googleDriveSetupFeedback");
    QVERIFY(cloud && name && id && secret && submit && feedback);
    QVERIFY(!submit->isEnabled());
    QCOMPARE(secret->echoMode(), QLineEdit::Password);
    cloud->click();
    QTRY_COMPARE(website.size(), 1);
    QCOMPARE(website.first().first().toUrl(), QUrl("https://console.cloud.google.com/apis/library/drive.googleapis.com"));
    name->setText(" Personal Drive ");
    id->setText("an-api-key");
    secret->setText("incorrect-fixture");
    QVERIFY(!submit->isEnabled());
    id->setText("fixture.apps.googleusercontent.com");
    QVERIFY(submit->isEnabled());
    secret->setText("waiting-fixture");
    submit->click();
    QPointer<QProgressDialog> waiting(form->findChild<QProgressDialog *>());
    QVERIFY(waiting);
    auto *hint = waiting->findChild<QLabel *>("googleDriveBrowserInstructions");
    QVERIFY(hint && hint->wordWrap() && hint->text().contains("/auth/audience"));
    auto *cancel = waiting->findChild<QPushButton *>();
    QVERIFY(cancel);
    cancel->click();
    QTRY_VERIFY(waiting.isNull());
    QVERIFY(form->isVisible());
    secret->setText("incorrect-fixture");
    submit->click();
    QTRY_COMPARE(feedback->text(), QString("Check your client secret."));
    QVERIFY(form->isVisible());
    QCOMPARE(open.size(), 0);
    QVERIFY(!GoogleDrive::instance()->signedIn());

    QTimer chooseInstall;
    connect(&chooseInstall, &QTimer::timeout, this, [&] {
      auto *box = qobject_cast<QMessageBox *>(QApplication::activeModalWidget());
      if (!box) return;
      chooseInstall.stop();
      for (auto *button : box->buttons()) {
        if (button->text() == "Install Drive support…") { button->click(); return; }
      }
      box->reject();
    });
    chooseInstall.start(10);
    secret->setText("fixture-value");
    submit->click();
    QTRY_COMPARE(open.size(), 1);
    QTRY_VERIFY(form.isNull());
    const auto url = open[0][0].toUrl();
    QVERIFY(GoogleDrive::contains(url)); QVERIFY(GoogleDrive::instance()->owns(url));
    QMenu shareRoot, shareFile;
    auto *drive = GoogleDrive::instance();
    drive->addSharingMenu(shareRoot, &window, url);
    QVERIFY(shareRoot.isEmpty());
    drive->addSharingMenu(shareFile, &window, QUrl::fromLocalFile(url.toLocalFile() + "/share me.txt"));
    auto *sharing = shareFile.findChild<QMenu *>("googleDriveShare"); QVERIFY(sharing);
    auto *linkMenu = sharing->actions().first()->menu(); QVERIFY(linkMenu);
    QCOMPARE(linkMenu->title(), "Anyone with the link");
    QCOMPARE(sharing->actions().last()->text(), "Private");
    linkMenu->actions().first()->trigger();
    auto *linkField = window.findChild<QLineEdit *>("googleDriveShareLink"); QVERIFY(linkField);
    QTRY_COMPARE(linkField->text(), "https://drive.google.com/open?id=fixture");
    auto *shareDialog = qobject_cast<QDialog *>(linkField->window()); QVERIFY(shareDialog);
    auto *copyLink = shareDialog->findChild<QDialogButtonBox *>()->buttons().last();
    for (auto *button : shareDialog->findChild<QDialogButtonBox *>()->buttons())
      if (button->text() == "Copy link") copyLink = button;
    QCOMPARE(copyLink->text(), "Copy link"); copyLink->click();
    QCOMPARE(QApplication::clipboard()->text(), "https://drive.google.com/open?id=fixture");
    QVERIFY(!open[0][1].toBool());
    QVERIFY(tile->toolTip().contains("Example Person"));
    QVERIFY(tile->toolTip().contains("Personal Drive"));
    QVERIFY(GoogleDrive::instance()->icon().endsWith("/avatar.png"));
    QTRY_VERIFY(sidebarDrive());
    QCOMPARE(sidebarDrive()->parent()->text(0), QString("Network"));
    QCOMPARE(sidebarDrive()->data(0, Qt::UserRole).toUrl(), url);
    QVERIFY(sidebarDrive()->toolTip(0).contains("Example Person"));
    QCOMPARE(sidebarDrive()->icon(0).pixmap(21, 21).toImage().pixelColor(10, 10), QColor("#43b7a6"));
    QVERIFY(!GoogleDrive::instance()->isMounted(url)); // An ordinary directory cannot accept a sidebar drop as Drive.
    tree->scrollToItem(sidebarDrive());
    QTest::mouseClick(tree->viewport(), Qt::LeftButton, Qt::NoModifier, tree->visualItemRect(sidebarDrive()).center());
    QTRY_COMPARE(window.browser()->location(), url);
    QCOMPARE(tree->currentItem(), sidebarDrive());
    prefs.settings.setValue("network/connections/google-drive", false); prefs.settings.sync();
    QTRY_VERIFY(!sidebarDrive()); QVERIFY(GoogleDrive::instance()->signedIn());
    QCOMPARE(window.browser()->location(), url);
    prefs.settings.setValue("network/connections/google-drive", true); prefs.settings.sync();
    QTRY_VERIFY(sidebarDrive());
    const auto previousTabs = window.findChild<QTabWidget *>("folderTabs")->count();
    bool sidebarHasLogout = false;
    QTimer::singleShot(0, this, [&] {
      if (auto *menu = qobject_cast<QMenu *>(QApplication::activePopupWidget())) {
        QAction *newTab = nullptr;
        for (auto *action : menu->actions()) {
          if (action->text() == "Open in new tab") newTab = action;
          if (action->text() == "Log out") sidebarHasLogout = true;
        }
        if (newTab) newTab->trigger();
        menu->close();
      }
    });
    tree->scrollToItem(sidebarDrive());
    emit tree->customContextMenuRequested(tree->visualItemRect(sidebarDrive()).center());
    QVERIFY(sidebarHasLogout);
    QTRY_COMPARE(window.findChild<QTabWidget *>("folderTabs")->count(), previousTabs + 1);
    QCOMPARE(window.browser()->location(), url);
    for (auto *page : window.findChildren<Browser *>()) {
      auto *scanner = page->network->findChild<NetworkDiscovery *>();
      connect(scanner, &NetworkDiscovery::started, scanner, &NetworkDiscovery::stop);
    }
    QTest::mouseClick(list->viewport(), Qt::MiddleButton, Qt::NoModifier, list->visualItemRect(tile).center());
    QTRY_COMPARE(open.size(), 2); QVERIFY(open[1][1].toBool());
    bool choseLogout = false;
    QTimer::singleShot(0, this, [&] {
      auto *menu = qobject_cast<QMenu *>(QApplication::activePopupWidget());
      if (!menu) return;
      for (auto *action : menu->actions()) {
        if (action->text() == "Log out") { choseLogout = true; action->trigger(); break; }
      }
      menu->close();
    });
    emit list->customContextMenuRequested(list->visualItemRect(tile).center());
    QVERIFY(choseLogout);
    QTRY_VERIFY(!GoogleDrive::instance()->signedIn());
    QVERIFY(!sidebarDrive()); QCOMPARE(window.browser()->location(), QUrl("remote:/"));
    QVERIFY(!tile->toolTip().contains("Personal Drive"));
    QVERIFY(!GoogleDrive::instance()->owns(url));
    QCOMPARE(GoogleDrive::instance()->icon(), QString("google-drive"));

    QFile client(testPath + "/file_manager/google-drive-client.json");
    QVERIFY(client.open(QIODevice::WriteOnly));
    client.write(R"({"installed":{"client_id":"fixture.apps.googleusercontent.com","client_secret":"fixture"}})");
    client.close();
    GoogleDrive::instance()->refresh();
    QVERIFY(tile->toolTip().contains("Sign in"));
    QTimer::singleShot(0, this, [&] {
      auto *menu = qobject_cast<QMenu *>(QApplication::activePopupWidget());
      if (!menu) return;
      for (auto *action : menu->actions()) {
        if (action->text() == "Use my own Google app…") { action->trigger(); break; }
      }
      menu->close();
    });
    emit list->customContextMenuRequested(list->visualItemRect(tile).center());
    QTRY_VERIFY(view.findChild<GoogleDriveSetup *>());
    form = view.findChild<GoogleDriveSetup *>();
    QVERIFY(form->findChild<QLineEdit *>("googleDriveClientSecret")->text().isEmpty());
    form->reject();
    QTRY_VERIFY(form.isNull());
  }
  void googleDriveCancelControls() {
    const QString mount = qEnvironmentVariable("FUSION_TEST_GOOGLE_DRIVE_MOUNT");
    const QString backend = qEnvironmentVariable("FUSION_TEST_GOOGLE_DRIVE_BACKEND");
    if (mount.isEmpty() || backend.isEmpty()) QSKIP("Requires the isolated rclone mount");
    FilesWindow host(Fusion::computerUrl(), false, testPath + "/settings.ini");
    host.setAttribute(Qt::WA_DeleteOnClose, false);
    host.show();
    auto *banner = host.findChild<QFrame *>("driveUploadIndicator");
    QVERIFY(banner);
    auto *cancel = banner->findChild<QPushButton *>("driveUploadCancel");
    auto *phase = banner->findChild<QLabel *>("driveUploadPhase");
    QVERIFY(cancel && phase);
    QFile first(mount + "/banner.bin");
    QVERIFY(first.open(QIODevice::WriteOnly));
    QVERIFY(first.resize(48 * 1024 * 1024));
    first.close();
    QTRY_COMPARE_WITH_TIMEOUT(phase->text(), QStringLiteral("Uploading to Google Drive"), 15000);
    QTRY_VERIFY(cancel->isEnabled() && cancel->isVisible());
    QFile other(mount + "/queue.txt");
    QVERIFY(other.open(QIODevice::WriteOnly)); QCOMPARE(other.write("queue"), 5); other.close();
    GoogleDrive::instance()->uploadStatus(&host);
    auto *details = host.findChild<QFrame *>("driveUploadDetails");
    QVERIFY(details);
    auto *files = details->findChild<QTreeWidget *>();
    QVERIFY(files);
    QTRY_COMPARE_WITH_TIMEOUT(files->topLevelItemCount(), 2, 6000);
    auto *entry = files->findItems("queue.txt", Qt::MatchExactly).value(0);
    QVERIFY(entry);
    auto *rowCancel = qobject_cast<QPushButton *>(files->itemWidget(entry, 3));
    QVERIFY(rowCancel && rowCancel->isEnabled());
    QTest::mouseClick(rowCancel, Qt::LeftButton);
    QTRY_VERIFY_WITH_TIMEOUT(!QFileInfo::exists(other.fileName()), 10000);
    details->window()->close();
    QTRY_VERIFY(cancel->isEnabled() && cancel->toolTip() == "banner.bin");
    QTest::mouseClick(cancel, Qt::LeftButton);
    QTRY_COMPARE_WITH_TIMEOUT(phase->text(), QStringLiteral("Upload canceled"), 10000);
    QVERIFY(!QFileInfo::exists(first.fileName()));
    QVERIFY(!QFileInfo::exists(backend + "/banner.bin"));
    QVERIFY(!QFileInfo::exists(backend + "/queue.txt"));
    auto *recovery = banner->findChild<QPushButton *>("driveUploadRecovery");
    QVERIFY(recovery && recovery->isVisible() && QFileInfo::exists(recovery->toolTip()));
  }
  void googleDriveTransferRoundTrip() {
    const auto mount = QUrl::fromLocalFile(qEnvironmentVariable("FUSION_TEST_GOOGLE_DRIVE_MOUNT"));
    if (!GoogleDrive::contains(mount)) QSKIP("Requires the disposable rclone mount from test_google_drive.py");
    auto *drive = GoogleDrive::instance();
    QCOMPARE(drive->rootUrl(), mount); QVERIFY(drive->isMounted(mount));
    FilesWindow host(Fusion::computerUrl(), false, testPath + "/settings.ini");
    host.setAttribute(Qt::WA_DeleteOnClose, false); host.show(); QTRY_VERIFY(host.isVisible());
    const QByteArray block(1024 * 1024, char(0xd3));
    const int blocks = 253;
    const auto filename = QUuid::createUuid().toString(QUuid::WithoutBraces) + ".bin";
    QFile source(testPath + "/" + filename);
    QVERIFY(source.open(QFile::WriteOnly));
    for (int i = 0; i < blocks; ++i) QCOMPARE(source.write(block), block.size());
    source.close();
    auto copy = [&](const QUrl &from, const QUrl &to) {
      auto *job = Fusion::transferFiles({from}, to, Fusion::TransferOperation::Copy, &host);
      QVERIFY(job);
      QSignalSpy done(job, &KJob::result); int error = -1;
      connect(job, &KJob::result, &host, [&](KJob *result) { error = result->error(); });
      QTRY_COMPARE_WITH_TIMEOUT(done.size(), 1, 15000); QCOMPARE(error, 0);
    };
    auto *tree = host.findChild<QTreeWidget *>("places");
    auto *shortcut = tree->findItems("My Google Drive", Qt::MatchExactly | Qt::MatchRecursive).value(0);
    QVERIFY(shortcut); tree->scrollToItem(shortcut);
    const auto point = tree->visualItemRect(shortcut).center();
    QMimeData mime; mime.setUrls({QUrl::fromLocalFile(source.fileName())});
    QDragEnterEvent enter(point, Qt::CopyAction, &mime, Qt::LeftButton, Qt::ControlModifier);
    QApplication::sendEvent(tree->viewport(), &enter); QVERIFY(enter.isAccepted());
    QSignalSpy transferred(&host, &FilesWindow::operationFinished);
    QDropEvent drop(point, Qt::CopyAction, &mime, Qt::LeftButton, Qt::ControlModifier);
    QApplication::sendEvent(tree->viewport(), &drop); QVERIFY(drop.isAccepted());
    QTRY_COMPARE_WITH_TIMEOUT(transferred.size(), 1, 15000); QCOMPARE(transferred.first().first().toInt(), 0);
    const auto remote = QUrl::fromLocalFile(QDir(mount.toLocalFile()).filePath(filename));
    const auto backend = qEnvironmentVariable("FUSION_TEST_GOOGLE_DRIVE_BACKEND");
    if (!backend.isEmpty()) {
      // The KIO copy above finished staging the file. The private fixture
      // throttles the separate write-back so we can observe actual bytes sent.
      auto *indicator = host.findChild<QFrame *>("driveUploadIndicator");
      QVERIFY(indicator);
      auto *bar = indicator->findChild<QProgressBar *>("driveUploadProgress");
      auto *name = indicator->findChild<QLabel *>("driveUploadFile");
      auto *amount = indicator->findChild<QLabel *>("driveUploadAmount");
      auto *phase = indicator->findChild<QLabel *>("driveUploadPhase");
      QVERIFY(bar && name && amount && phase);
      QTRY_VERIFY_WITH_TIMEOUT(bar->isVisible() && bar->value() > 0 && bar->value() < 100, 15000);
      QCOMPARE(name->text(), filename);
      QVERIFY(amount->text().contains(QLocale().formattedDataSize(qint64(block.size()) * blocks)));
      const int observed = bar->value();
      host.openLocation(QUrl::fromLocalFile(testPath), true);
      drive->uploadStatus(&host);
      auto *details = host.findChild<QFrame *>("driveUploadDetails"); QVERIFY(details && details->isVisible());
      auto *detailBar = details->findChild<QProgressBar *>("driveUploadProgress"); QVERIFY(detailBar);
      QTRY_VERIFY_WITH_TIMEOUT(bar->isVisible() && bar->value() > observed && bar->value() < 100, 5000);
      QCOMPARE(detailBar->value(), bar->value());
      QTRY_COMPARE_WITH_TIMEOUT(bar->value(), 100, 25000);
      QCOMPARE(phase->text(), QStringLiteral("Uploaded to Google Drive"));
      details->window()->close();
      QFile uploaded(QDir(backend).filePath(filename));
      QTRY_COMPARE_WITH_TIMEOUT(QFileInfo(uploaded).size(), qint64(block.size()) * blocks, 15000);
      QVERIFY(uploaded.open(QIODevice::ReadOnly));
      for (int i = 0; i < blocks; ++i) QCOMPARE(uploaded.read(block.size()), block);
      QTRY_VERIFY_WITH_TIMEOUT(!indicator->isVisible(), 9000);
    }
    const auto output = testPath + "/download";
    QVERIFY(QDir().mkpath(output));
    copy(remote, QUrl::fromLocalFile(output));
    QFile downloaded(QDir(output).filePath(filename)); QVERIFY(downloaded.open(QFile::ReadOnly));
    QCOMPARE(downloaded.size(), qint64(block.size()) * blocks);
    for (int i = 0; i < blocks; ++i) QCOMPARE(downloaded.read(block.size()), block);
    QVERIFY(QFile::remove(remote.toLocalFile()));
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
  void connectionsUseAvailableHeightAndScrollWithThePage() {
    FakeReachability probe; NetworkComputers saved(testPath+"/computers.json",&probe);
    Fusion::Preferences settings(testPath+"/style.ini"); settings.settings.setValue("network/viewMode","win10-themed");
    FakeDiscovery discovery; NetworkView view(nullptr,&discovery,&saved,&settings);
    qApp->setStyleSheet("QListWidget { padding: 14px; } QScrollBar:vertical { width: 12px; }");
    view.resize(740,720); view.show(); view.scan();
    for (const auto &[id,label] : NetworkView::connectionOptions()) {
      if (id=="help" || id=="google-drive") continue;
      emit discovery.found(*NetworkDiscovery::entry(server(label,id+":/"),QUrl("remote:/")));
    }
    emit discovery.finished("");
    auto *list=view.findChild<QListWidget *>("networkConnections");
    auto *page=view.findChild<QScrollArea *>("networkBrowser");
    const auto visibleOnPage=[&](const QListWidgetItem *item) {
      const QRect tile=list->visualItemRect(item);
      return !tile.isEmpty() && list->viewport()->rect().contains(tile) &&
             page->viewport()->rect().contains(QRect(list->viewport()->mapTo(page->viewport(),tile.topLeft()),tile.size()));
    };
    QCOMPARE(list->count(),7);
    QTRY_VERIFY(list->viewport()->height()>=4*list->gridSize().height());
    for (int i=0;i<list->count();++i) QTRY_VERIFY(visibleOnPage(list->item(i)));
    QCOMPARE(list->verticalScrollBar()->maximum(),0);
    QCOMPARE(page->verticalScrollBar()->maximum(),0);

    const int twoColumnWidth=view.width()-list->viewport()->width()+2*list->gridSize().width();
    view.resize(twoColumnWidth-30,720);
    QTRY_VERIFY(page->verticalScrollBar()->maximum()>0);
    view.resize(twoColumnWidth,720);
    QTRY_COMPARE(page->verticalScrollBar()->maximum(),0);
    for (int i=0;i<list->count();++i) QTRY_VERIFY(visibleOnPage(list->item(i)));

    view.resize(740,440);
    QTRY_VERIFY(page->verticalScrollBar()->isVisible());
    QCOMPARE(list->verticalScrollBar()->maximum(),0);
    const auto firstTile=list->visualItemRect(list->item(0));
    QTest::wheelEvent(view.windowHandle(),list->viewport()->mapTo(&view,firstTile.center()),QPoint(0,-120));
    QTRY_VERIFY(page->verticalScrollBar()->value()>0);
    list->setFocus(); list->setCurrentRow(0);
    QTest::keyClick(list,Qt::Key_End);
    QTRY_COMPARE(list->currentRow(),list->count()-1);
    QTRY_VERIFY(visibleOnPage(list->currentItem()));
    QVERIFY(page->verticalScrollBar()->value()>0);
    const auto place=view.place();
    page->verticalScrollBar()->setValue(0); view.restorePlace(place);
    QCOMPARE(page->verticalScrollBar()->value(),place.value("networkScroll").toInt());

    view.setFilter("Bluetooth");
    QTRY_VERIFY(list->height()<170);
    QTRY_COMPARE(page->verticalScrollBar()->maximum(),0);
    view.setFilter("");
    QTRY_VERIFY(page->verticalScrollBar()->maximum()>0);
    view.resize(1100,720);
    QTRY_COMPARE(page->verticalScrollBar()->maximum(),0);
    for (int i=0;i<list->count();++i) QTRY_VERIFY(visibleOnPage(list->item(i)));
  }
  void networkVisibilitySurvivesSearchAndDiscovery() {
    Fusion::Preferences prefs(testPath + "/settings.ini");
    prefs.settings.setValue("network/viewMode", "win7");
    FakeReachability probe; NetworkComputers saved(testPath + "/computers.json", &probe);
    FakeDiscovery discovery; NetworkView view(nullptr, &discovery, &saved, &prefs);
    view.resize(950, 680); view.show(); view.scan();
    auto *choices = view.findChild<QWidget *>("networkViewButtons");
    auto *list = view.findChild<QListWidget *>("networkConnections");
    auto *hosts = view.findChild<QListWidget *>("networkComputers");
    auto *heading = view.findChild<QAbstractButton *>("networkSection_connections");
    QCOMPARE(choices->findChildren<QToolButton *>().size(), 8);
    for (auto *button : choices->findChildren<QToolButton *>())
      QCOMPARE(button->isVisible(), button->property("viewMode").toString().endsWith("-themed"));
    QVERIFY(view.findChild<QToolButton *>("networkView_win7")->isChecked());
    auto discover = [&](const QString &name, const QString &url) {
      const auto entry = NetworkDiscovery::entry(server(name, url), QUrl("remote:/"));
      QVERIFY(entry); emit discovery.found(*entry);
    };
    const auto options = NetworkView::connectionOptions();
    for (const auto &[id, label] : options)
      if (id != "help" && id != "google-drive") discover(label, id + ":/");
    QCOMPARE(list->count(), 7);
    auto tile = [&](const QString &name) { return list->findItems(name, Qt::MatchExactly).value(0); };
    for (const auto &[id, label] : options) { QVERIFY(tile(label)); QVERIFY(!tile(label)->isHidden()); }
    discover("Personal server", "sftp://files.example.invalid/");
    const auto group = NetworkDiscovery::entry(server("WORKGROUP", "smb://WORKGROUP/", "application/x-smb-workgroup"), QUrl("smb://"));
    QVERIFY(group); emit discovery.found(*group);
    emit discovery.found(computer("OFFICE", "smb://office.invalid/"));
    list->setCurrentItem(tile("Shared Folders (SMB)"));
    QCOMPARE(view.selectedItems().size(), 1);
    for (const auto &[id, label] : options) prefs.settings.setValue("network/connections/" + id, false);
    prefs.settings.setValue("network/showViewButtons", false);
    view.refreshPreferences();
    QVERIFY(choices->isHidden()); QCOMPARE(list->property("explorerMode").toString(), QString("win7"));
    QVERIFY(!list->currentItem()); QVERIFY(view.selectedItems().isEmpty());
    view.setFilter("Bluetooth"); view.setFilter("");
    for (const auto &[id, label] : options) QVERIFY(tile(label)->isHidden());
    QCOMPARE(heading->text(), QString("Other connections (2)"));
    QVERIFY(!tile("WORKGROUP")->isHidden()); QVERIFY(!tile("Personal server")->isHidden());
    QCOMPARE(hosts->count(), 1); QVERIFY(!hosts->item(0)->isHidden());
    QVERIFY(!view.findChild<QLabel *>("networkHint")->text().contains("Use Help"));
    view.scan();
    discover("Appareils Apple", "remote:/afc-network.desktop");
    discover("Nearby devices", "obexftp:/");
    QVERIFY(tile("Appareils Apple")->isHidden()); QVERIFY(tile("Nearby devices")->isHidden());
    QVERIFY(heading->parentWidget()->isHidden());
    view.setFilter("apple");
    prefs.settings.setValue("network/connections/bluetooth", true);
    view.refreshPreferences();
    QVERIFY(tile("Nearby devices")->isHidden());
    view.setFilter("");
    QVERIFY(!tile("Nearby devices")->isHidden()); QVERIFY(tile("Appareils Apple")->isHidden());
    QCOMPARE(heading->text(), QString("Other connections (1)")); QVERIFY(heading->isVisible());
    QCOMPARE(discovery.scans, 2);
  }
  void networkOpenPolicy() {
    const QUrl url("smb://fixture/share/test.png");
    const QUrl local = QUrl::fromLocalFile(testPath);
    auto options = Fusion::NetworkOpenOptions::read(Fusion::Preferences(testPath + "/settings.ini").settings);
    QVERIFY(options.folder.isEmpty()); QCOMPARE(options.thresholdMB, 10);
    QVERIFY(options.needsCopy(url, 100, false));             // Local-path-only image viewer.
    QVERIFY(!options.needsCopy(url, 10000000, true));        // A URI-aware app can open this directly.
    QVERIFY(options.needsCopy(url, 10000001, true));
    QVERIFY(options.needsCopy(url, -1, true));
    QVERIFY(!options.needsCopy(local, 10000001, false));
    QVERIFY(!options.needsCopy(QUrl("admin:///etc/file"), -1, false));
    options.thresholdMB = 0;
    QVERIFY(options.needsCopy(url, 0, true));
  }

  void cancelNetworkOpenRemovesPartialFile() {
    QTcpServer server;
    QVERIFY(server.listen(QHostAddress::LocalHost));
    bool sending = false;
    connect(&server, &QTcpServer::newConnection, &server, [&] {
      auto *socket = server.nextPendingConnection();
      connect(socket, &QTcpSocket::readyRead, socket, [&, socket] {
        socket->readAll();
        socket->write("HTTP/1.1 200 OK\r\nContent-Length: 4000000\r\nConnection: close\r\n\r\n");
        socket->write(QByteArray(65536, 'x'));
        sending = true; // Leave the stream open until the user cancels.
      });
    });
    const QUrl url(QString("http://127.0.0.1:%1/partial.png").arg(server.serverPort()));
    Fusion::NetworkOpenOptions options; options.folder = testPath;
    Fusion::NetworkOpenJob download({url}, {{url, 4000000}}, options, false, nullptr, nullptr);
    download.setAutoDelete(false);
    download.start();
    QTRY_VERIFY_WITH_TIMEOUT(sending, 10000);
    QDir folder(testPath);
    const auto flags = QDir::AllEntries | QDir::Hidden | QDir::NoDotAndDotDot;
    QVERIFY(!folder.entryList(flags).isEmpty());
    QVERIFY(download.kill(KJob::EmitResult));
    QCOMPARE(download.error(), int(KJob::KilledJobError));
    QVERIFY(folder.entryList(flags).isEmpty());
    QCOMPARE(download.urls(), QList<QUrl>{url});
  }

  void networkOpenDownloadsBeforeLaunching() {
    // The loopback HTTP fixture uses the same KIO-to-local path as SMB. A disposable
    // SMB fixture can run the same assertions by supplying its directory and URL.
    QImage image(3, 2, QImage::Format_RGB32); image.fill(Qt::magenta);
    QByteArray png; QBuffer buffer(&png); QVERIFY(buffer.open(QIODevice::WriteOnly)); QVERIFY(image.save(&buffer, "PNG"));
    const QString picture = "preview # café.png", archive = "Archive.tar.gz";
    const QByteArray large(10000001, 'A');
    const QHash<QString, QByteArray> payloads{{picture, png}, {archive, large}};
    QTcpServer server;
    std::unique_ptr<QTemporaryDir> sharedFolder;
    QUrl base(qEnvironmentVariable("FUSION_TEST_SMB_URL"));
    if (base.isEmpty()) {
      QVERIFY(server.listen(QHostAddress::LocalHost));
      base = QUrl(QString("http://127.0.0.1:%1/").arg(server.serverPort()));
      connect(&server, &QTcpServer::newConnection, &server, [&] {
        while (server.hasPendingConnections()) {
          auto *socket = server.nextPendingConnection();
          connect(socket, &QTcpSocket::disconnected, socket, &QObject::deleteLater);
          connect(socket, &QTcpSocket::readyRead, socket, [&, socket] {
            if (!socket->peek(65536).contains("\r\n\r\n")) return;
            const auto request = socket->readAll().split(' ');
            if (request.size() < 2) return;
            const auto name = QUrl::fromEncoded(request[1]).fileName();
            const auto it = payloads.constFind(name);
            if (it == payloads.cend()) socket->write("HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n");
            else {
              socket->write("HTTP/1.1 200 OK\r\nConnection: close\r\nContent-Length: " + QByteArray::number(it->size()) + "\r\n\r\n");
              if (request.first() != "HEAD") socket->write(*it);
            }
            socket->disconnectFromHost();
          });
        }
      });
    } else {
      QCOMPARE(base.host(), QString("127.0.0.1"));
      const QDir share(qEnvironmentVariable("FUSION_TEST_SMB_ROOT"));
      QVERIFY(share.exists() && share.absolutePath().startsWith(QDir::tempPath() + '/'));
      sharedFolder = std::make_unique<QTemporaryDir>(share.filePath("open-test-XXXXXX"));
      QVERIFY(sharedFolder->isValid());
      base.setPath(base.path() + QFileInfo(sharedFolder->path()).fileName() + '/');
      for (auto it = payloads.cbegin(); it != payloads.cend(); ++it) {
        QFile source(sharedFolder->filePath(it.key())); QVERIFY(source.open(QIODevice::WriteOnly | QIODevice::NewOnly));
        QCOMPARE(source.write(it.value()), it->size());
      }
    }
    auto urlFor = [&](const QString &name) { QUrl url(base); url.setPath(base.path() + name); return url; };
    const auto oldData = qgetenv("XDG_DATA_HOME");
    const auto restore = qScopeGuard([&] { if (oldData.isNull()) qunsetenv("XDG_DATA_HOME"); else qputenv("XDG_DATA_HOME", oldData); });
    qputenv("XDG_DATA_HOME", testPath.toUtf8());
    QVERIFY(QDir().mkpath(testPath + "/applications"));
    const QString log = testPath + "/opened", config = testPath + "/options.ini";
    for (const QString &field : {QString("F"), QString("U")}) {
      QFile desktop(testPath + "/applications/network-test-" + field + ".desktop");
      QVERIFY(desktop.open(QIODevice::WriteOnly));
      desktop.write(("[Desktop Entry]\nType=Application\nName=Network open fixture\nExec=/usr/bin/python3 -c "
                     "\"import pathlib,sys; pathlib.Path(sys.argv[1]).write_text(sys.argv[2])\" \"" +
                     log + "\" %" + field + "\n").toUtf8());
    }
    auto launch = [&](const QString &name, const QString &field, qint64 size) -> KJob * {
      const QUrl url = urlFor(name);
      KIO::UDSEntry entry; entry.fastInsert(KIO::UDSEntry::UDS_NAME, name); entry.fastInsert(KIO::UDSEntry::UDS_SIZE, size);
      const KFileItem item(entry, url);
      return Fusion::launchApplication({{"app","network-test-" + field + ".desktop"}, {"urls", QJsonArray{url.toString(QUrl::FullyEncoded)}}},
                                       nullptr, {item}, config);
    };
    auto checkLaunch = [&](const QString &name, const QString &field, const QByteArray &contents, QString *argument) {
      auto *job = launch(name, field, contents.size());
      job->setAutoDelete(false);
      const auto cleanup = qScopeGuard([&] { delete job; });
      QSignalSpy finished(job, &KJob::result);
      QVERIFY(finished.wait(30000));
      QVERIFY2(!job->error(), qPrintable(job->errorString()));
      QTRY_VERIFY_WITH_TIMEOUT(QFileInfo(log).size() > 0, 10000);
      QFile opened(log); QVERIFY(opened.open(QIODevice::ReadOnly)); *argument = QString::fromUtf8(opened.readAll());
      opened.close(); QVERIFY(QFile::remove(log));
    };
    QString opened;
    checkLaunch(picture, "F", png, &opened);
    QVERIFY(QFileInfo(opened).absolutePath().startsWith(QDir::tempPath() + "/.fusion-files-open-"));
    QCOMPARE(QFileInfo(opened).fileName(), picture);
    QFile local(opened); QVERIFY(local.open(QIODevice::ReadOnly)); QCOMPARE(local.readAll(), png); local.close();
    QVERIFY(QDir(QFileInfo(opened).absolutePath()).removeRecursively());
    checkLaunch(picture, "U", png, &opened);
    QCOMPARE(QUrl(opened), urlFor(picture));
    const auto downloads = testPath + "/Downloads"; QVERIFY(QDir().mkdir(downloads));
    Fusion::Preferences settings(config);
    settings.settings.setValue(Fusion::NetworkOpenOptions::folderKey, downloads); settings.settings.sync();
    QFile existing(downloads + '/' + archive); QVERIFY(existing.open(QIODevice::WriteOnly)); existing.write("previous"); existing.close();
    checkLaunch(archive, "U", large, &opened);
    if (QUrl(opened).isLocalFile()) opened = QUrl(opened).toLocalFile();
    QCOMPARE(QFileInfo(opened).absolutePath(), downloads);
    QVERIFY(opened.endsWith(".tar.gz")); QVERIFY(opened != existing.fileName());
    QFile downloaded(opened); QVERIFY(downloaded.open(QIODevice::ReadOnly)); QCOMPARE(downloaded.readAll(), large);
    QVERIFY(existing.open(QIODevice::ReadOnly)); QCOMPARE(existing.readAll(), QByteArray("previous"));
    std::unique_ptr<KJob> missing(launch("missing.png", "F", 12));
    missing->setAutoDelete(false); QSignalSpy failed(missing.get(), &KJob::result);
    QVERIFY(failed.wait(20000)); QVERIFY(missing->error());
    QVERIFY(!QFileInfo::exists(log));
    QCOMPARE(QDir(downloads).entryList(QDir::AllEntries | QDir::Hidden | QDir::NoDotAndDotDot).size(), 2);
  }

  void configureNetworkSavesChoicesAcrossWindows() {
    const auto path = testPath + "/settings.ini";
    FilesWindow window(Fusion::computerUrl(), false, path), other(Fusion::computerUrl(), false, path);
    window.setAttribute(Qt::WA_DeleteOnClose, false); other.setAttribute(Qt::WA_DeleteOnClose, false);
    for (auto *files : {&window, &other}) {
      auto *discovery = files->browser()->network->findChild<NetworkDiscovery *>();
      QVERIFY(discovery);
      connect(discovery, &NetworkDiscovery::started, discovery, &NetworkDiscovery::stop);
      files->openLocation(QUrl("remote:/")); files->show();
    }
    QTRY_VERIFY_WITH_TIMEOUT(!window.property("fusionTheme").toString().isEmpty(), 10000);
    auto *action = window.findChild<QAction *>("configureFiles"); QVERIFY(action);
    auto configure = [&](bool save) {
      bool valid = false;
      QTimer::singleShot(0, &window, [&] {
        auto *dialog = window.findChild<QDialog *>("filesConfiguration");
        if (!dialog) return;
        const auto close = qScopeGuard([&] { if (valid && save) dialog->accept(); else dialog->reject(); });
        auto *page = dialog->findChild<QScrollArea *>("networkSettingsScroll");
        auto *tabs = dialog->findChild<QTabWidget *>("filesSettingsTabs");
        auto *master = dialog->findChild<QCheckBox *>("configureNetworkViewButtons");
        if (!tabs || !page || tabs->currentWidget() != page || !master || !master->isChecked()) return;
        auto *folder = page->findChild<QLineEdit *>("configureNetworkOpenFolder");
        auto *threshold = page->findChild<QSpinBox *>("configureNetworkOpenThreshold");
        auto *reset = page->findChild<QPushButton *>("configureNetworkOpenFolderReset");
        if (!folder || !threshold || !reset || !folder->text().isEmpty() || threshold->value() != 10 || reset->isEnabled()) return;
        folder->setText(testPath); reset->click(); if (!folder->text().isEmpty()) return;
        folder->setText(testPath); threshold->setValue(25);
        if (tabs->width() >= 690 && tabs->tabBar()->tabRect(tabs->count() - 1).right() >= tabs->width()) return;
        for (const auto &[mode, label] : DriveShelf::viewOptions()) {
          if (!mode.startsWith("win")) continue;
          auto *toggle = page->findChild<QCheckBox *>("configureNetworkView_" + mode);
          if (!toggle || toggle->isChecked() != mode.endsWith("-themed")) return;
        }
        for (const auto &[id, label] : NetworkView::connectionOptions()) {
          auto *toggle = page->findChild<QCheckBox *>("configureNetworkConnection_" + id);
          if (!toggle || !toggle->isChecked()) return;
        }
        const auto artifacts = qEnvironmentVariable("XETAL_TEST_ARTIFACTS");
        if (!artifacts.isEmpty() && !dialog->grab().save(artifacts + "/configure-network.png")) return;
        auto *classic = page->findChild<QCheckBox *>("configureNetworkView_win7");
        auto *drive = page->findChild<QCheckBox *>("configureNetworkConnection_google-drive");
        classic->setChecked(true); master->setChecked(false);
        drive->setChecked(false);
        valid = !classic->isEnabled() && drive->isEnabled();
      });
      action->trigger();
      return valid;
    };
    auto driveHidden = [](FilesWindow &files) {
      const auto tiles = files.browser()->network->findChild<QListWidget *>("networkConnections")->findItems("My Google Drive", Qt::MatchExactly);
      return tiles.size() == 1 && tiles.first()->isHidden();
    };
    QVERIFY(configure(false));
    QVERIFY(!driveHidden(window)); QVERIFY(!driveHidden(other));
    QVERIFY(configure(true));
    QVERIFY(driveHidden(window)); QTRY_VERIFY(driveHidden(other));
    for (auto *files : {&window, &other}) QVERIFY(files->browser()->network->findChild<QWidget *>("networkViewButtons")->isHidden());
    Fusion::Preferences reopened(path);
    const auto options = Fusion::NetworkOpenOptions::read(reopened.settings);
    QCOMPARE(options.folder, testPath); QCOMPARE(options.thresholdMB, 25);
    QVERIFY(!reopened.settings.value("network/showViewButtons", true).toBool());
    QVERIFY(reopened.settings.value("network/viewButtons/win7", false).toBool());
    QVERIFY(!reopened.settings.value("network/connections/google-drive", true).toBool());
    QVERIFY(reopened.settings.value("computer/showViewButtons", true).toBool());
    FilesWindow fresh(Fusion::computerUrl(), false, path);
    fresh.setAttribute(Qt::WA_DeleteOnClose, false);
    QVERIFY(driveHidden(fresh));
  }
  void explorerLayoutsKeepSelectionActionsAndTheirOwnSavedPreference() {
    FakeReachability probe; NetworkComputers saved(testPath+"/computers.json",&probe);
    FakeDiscovery discovery; Fusion::Preferences settings(testPath+"/settings.ini");
    settings.settings.setValue("computer/viewMode","win11-themed");
    for (const auto &[key, label] : DriveShelf::viewOptions())
      if (key.startsWith("win")) settings.settings.setValue("network/viewButtons/"+key, true);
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
    Fusion::Preferences settings(testPath+"/preview.ini");
    for (const auto &[key, label] : DriveShelf::viewOptions())
      if (key.startsWith("win")) settings.settings.setValue("network/viewButtons/"+key, true);
    FakeDiscovery discovery; NetworkView view(nullptr,&discovery,&saved,&settings); view.resize(1170,760);
    Fusion::Appearance appearance(temporary.path()+"/preview.ini");
    QSignalSpy ready(&appearance,&Fusion::Appearance::initialized); QTRY_VERIFY_WITH_TIMEOUT(!ready.isEmpty(),15000);
    {
      GoogleDriveSetup setup(&view);
      setup.show();
      QVERIFY(setup.grab().save(artifacts+"/google-drive-setup.png"));
    }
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
    const auto drive = shortcuts->findItems("My Google Drive", Qt::MatchExactly);
    QCOMPARE(drive.size(), 1);
    auto *page=view.findChild<QScrollArea *>("networkBrowser");
    QTRY_VERIFY(page->viewport()->rect().contains(shortcuts->viewport()->mapTo(page->viewport(),shortcuts->visualItemRect(drive.first()).bottomRight())));
    for (auto *button : view.findChild<QWidget *>("networkViewButtons")->findChildren<QToolButton *>()) {
      button->click(); QCoreApplication::processEvents(); QTest::qWait(40);
      const auto mode=button->property("viewMode").toString();
      QVERIFY(view.grab().save(artifacts+"/network-"+mode+".png"));
    }
    QVERIFY(view.grab().save(artifacts+"/network.png"));
    view.resize(650,580);
    QTRY_VERIFY(page->verticalScrollBar()->isVisible());
    QCOMPARE(shortcuts->verticalScrollBar()->maximum(),0);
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
