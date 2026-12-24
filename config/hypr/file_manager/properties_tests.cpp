#include "appearance.h"
#include "properties.h"
#include "shortcut_icons.h"
#include "shortcut_page.h"
#include "window.h"
#include <KPropertiesDialog>
#include <QFileDialog>
#include <QCheckBox>
#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QTabBar>
#include <QToolButton>
#include <QtTest>

class PropertiesTests : public QObject {
  Q_OBJECT
  QString base;
  QStringList fileUris;
  static void write(const QString &path, const QByteArray &bytes) {
    QSaveFile file(path);
    QVERIFY(file.open(QIODevice::WriteOnly));
    QCOMPARE(file.write(bytes), bytes.size());
    QVERIFY(file.commit());
  }
private slots:
  void initTestCase() {
    base = Fusion::root();
    QDir().mkpath(base + "/theme");
    QDir().mkpath(base + "/file_manager/state");
    QVERIFY(QFile::link(QFileInfo(QString::fromUtf8(__FILE__)).absolutePath() + "/shortcut_launch.py",
                        base + "/file_manager/shortcut_launch.py"));
    QFile::copy(QFileInfo(QString::fromUtf8(__FILE__)).absolutePath() + "/computer.svg",
                base + "/file_manager/computer.svg");
    QDir().mkpath(base + "/Projects");
    write(base + "/notes # 100% café.txt", "keep this file\n");
    write(base + "/studio.desktop", "[Desktop Entry]\nType=Application\nName=Studio\nExec=true\nIcon=folder\n");
    for (const auto &name : {"Projects", "notes # 100% café.txt", "studio.desktop"})
      fileUris << QUrl::fromLocalFile(base + '/' + name).toString(QUrl::FullyEncoded);
    write(base + "/theme/color", "#825c76");
    write(base + "/file_manager/appearance.py", R"(
import json,sys,time
from pathlib import Path
root=Path(__file__).resolve().parents[1]
time.sleep(.15)
theme=sys.argv[-1]
color='#397fad' if theme=='pinned' else (root/'theme/color').read_text()
print(json.dumps(dict(theme=theme,design=theme,iconSearchPaths=['/usr/share/icons'],
 iconTheme='Papirus-Dark',iconFallbackTheme='hicolor',colors=dict(Window=color,Text='#eeeeee',
 WindowText='#eeeeee',ButtonText='#eeeeee',Disabled='#888888',Accent=color),font='Noto Sans',
 stylesheet='QPushButton { padding: 8px; border-radius: 7px; background: '+color+'; }')))
)");
  }
  void desktopProperties_data() {
    QTest::addColumn<int>("selection");
    QTest::newRow("folder") << 0;
    QTest::newRow("file-with-literal-characters") << 1;
    QTest::newRow("desktop-shortcut") << 2;
    QTest::newRow("multiple-items") << 3;
  }
  void desktopProperties() {
    QFETCH(int, selection);
    // Each production Properties window has its own QApplication. Here, wait
    // for its explicit destroyed/quit path before reusing the application.
    QEventLoopLocker keepApplication;
    qApp->setStyleSheet({});
    bool sawDialog = false, styledOnFirstShow = false, correctItems = false, timedOut = false;
    QStringList tabs;
    QSize size;
    bool allTabsFit = false;
    const QStringList uris = selection < 3 ? QStringList{fileUris[selection]} : fileUris.mid(1);
    QTimer observer, deadline;
    connect(&observer, &QTimer::timeout, this, [&] {
      for (auto *widget : QApplication::topLevelWidgets()) {
        auto *dialog = qobject_cast<KPropertiesDialog *>(widget);
        if (!dialog || !dialog->isVisible()) continue;
        sawDialog = true;
        styledOnFirstShow = qApp->styleSheet().contains("#825c76");
        correctItems = dialog->items().size() == uris.size();
        if (auto *bar = dialog->findChild<QTabBar *>()) {
          allTabsFit = !bar->usesScrollButtons() && bar->width() >= bar->sizeHint().width();
          for (int i = 0; i < bar->count(); ++i) tabs << bar->tabText(i).remove('&');
        }
        size = dialog->size();
        dialog->reject();
        observer.stop();
      }
    });
    connect(&deadline, &QTimer::timeout, this, [&] { timedOut = true; qApp->quit(); });
    observer.start(20); deadline.setSingleShot(true); deadline.start(8000);
    QCOMPARE(Fusion::runProperties(*qApp, uris), 0);
    QVERIFY(!timedOut);
    QVERIFY(sawDialog);
    QVERIFY(styledOnFirstShow);
    QVERIFY(correctItems);
    QVERIFY(allTabsFit);
    QCOMPARE(qApp->desktopFileName(), QString("xetal-file-properties"));
    QVERIFY(tabs.contains("General"));
    QVERIFY(tabs.contains("Permissions"));
    QCOMPARE(tabs.contains("Share"), selection == 0);
    if (selection == 2) { QVERIFY(tabs.contains("Application")); QVERIFY(tabs.contains("Checksums")); }
    QVERIFY2(size.width() < 1000 && size.height() < 850, qPrintable(QString::number(size.width())+'x'+QString::number(size.height())));
    QFile file(base + "/notes # 100% café.txt"); QVERIFY(file.open(QIODevice::ReadOnly));
    QCOMPARE(file.readAll(), QByteArray("keep this file\n"));
    QVERIFY(QFileInfo::exists(base + "/studio.desktop"));
  }
  void changeAndRestoreSymbolicShortcutIcon() {
    QEventLoopLocker keepApplication;
    const auto dir = base + "/shortcut-example";
    QVERIFY(QDir().mkpath(dir));
    const auto target = dir + "/script.sh", link = dir + "/run.sh", sibling = dir + "/also-run.sh";
    write(target, "#!/bin/sh\nexit 0\n");
    QVERIFY(QFile::link(target, link));
    QVERIFY(QFile::link(target, sibling));
    const auto artwork = dir + "/chosen.png";
    const QColor color("#16aecd");
    QImage picture(48, 48, QImage::Format_ARGB32);
    picture.fill(color);
    QVERIFY(picture.save(artwork));
    const auto saved = Fusion::shortcutIconFile(link);
    QVERIFY(!saved.isEmpty());
    QVERIFY(Fusion::shortcutIconFile(target).isEmpty());
    QVERIFY(Fusion::shortcutIconFile(sibling) != saved);
    const auto open = [](const QString &path) {
      auto *dialog = Fusion::propertiesDialog({KFileItem(QUrl::fromLocalFile(path))});
      dialog->show();
      return dialog;
    };
    auto browse = [&](KPropertiesDialog *dialog) {
      auto *action = dialog->findChild<QAction *>("browseShortcutIcon");
      QVERIFY(action);
      QTimer::singleShot(0, dialog, [artwork] {
        auto *picker = qobject_cast<QFileDialog *>(QApplication::activeModalWidget());
        QVERIFY(picker);
        picker->selectFile(artwork);
        QMetaObject::invokeMethod(picker, "accept", Qt::QueuedConnection);
      });
      action->trigger();
      auto *button = dialog->findChild<QToolButton *>("changeShortcutIcon");
      QVERIFY(button && button->isVisible());
      QCOMPARE(button->icon().pixmap(32, 32).toImage().pixelColor(16, 16), color);
    };
    auto *dialog = open(link);
    browse(dialog);
    dialog->reject();
    QVERIFY(!QFileInfo::exists(saved));

    dialog = open(link);
    browse(dialog);
    auto *name = dialog->findChild<QLineEdit *>("fileNameLineEdit");
    QVERIFY(name);
    name->selectAll();
    QTest::keyClicks(name, "chosen.sh");
    dialog->accept();
    QTRY_VERIFY(QFileInfo::exists(saved));
    QVERIFY(QFile::remove(artwork));
    QCOMPARE(QImage(saved).pixelColor(12, 12), color);
    const QString renamed = dir + "/renamed.sh";
    QVERIFY(QFile::rename(dir + "/chosen.sh", renamed));
    QCOMPARE(Fusion::shortcutIconFile(renamed), saved);
    QCOMPARE(QFileInfo(renamed).symLinkTarget(), target);
    QVERIFY(!QFileInfo::exists(Fusion::shortcutIconFile(sibling)));

    FilesWindow window(QUrl::fromLocalFile(dir), false, base + "/file_manager/state/shortcut-test.ini");
    window.show();
    auto *browser = window.browser();
    const auto url = QUrl::fromLocalFile(renamed);
    QTRY_VERIFY(browser->model->indexForUrl(url).isValid());
    const auto displayed = [&] {
      const auto index = browser->proxy->mapFromSource(browser->model->indexForUrl(url));
      return index.data(Qt::DecorationRole).value<QIcon>().pixmap(48, 48).toImage().pixelColor(24, 24);
    };
    QTRY_COMPARE(displayed(), color);
    bool viewUpdated = false;
    QObject observer;
    connect(browser->proxy, &QAbstractItemModel::dataChanged, &observer,
        [&](const QModelIndex &first, const QModelIndex &last, const QList<int> &roles) {
      const auto index = browser->proxy->mapFromSource(browser->model->indexForUrl(url));
      if (index.parent() == first.parent() && first.row() <= index.row() && index.row() <= last.row() &&
          (roles.isEmpty() || roles.contains(Qt::DecorationRole)) && displayed() != color)
        viewUpdated = true;
    });
    for (bool commit : {false, true}) {
      dialog = open(renamed);
      auto *restore = dialog->findChild<QAction *>("restoreShortcutIcon");
      QVERIFY(restore && restore->isEnabled());
      restore->trigger();
      if (commit) dialog->accept(); else dialog->reject();
      QTRY_COMPARE(QFileInfo::exists(saved), !commit);
    }
    QTRY_VERIFY(viewUpdated);
    QTRY_VERIFY(displayed() != color);
    QFile script(target); QVERIFY(script.open(QIODevice::ReadOnly));
    QCOMPARE(script.readAll(), QByteArray("#!/bin/sh\nexit 0\n"));
  }

  void shortcutLaunchPropertiesAndFileLocation() {
    const auto folder = base + "/project #100%";
    QVERIFY(QDir().mkpath(folder));
    const auto target = folder + "/run.sh", link = base + "/Start project";
    write(target, "#!/bin/sh\nexit 0\n");
    QVERIFY(QFile::setPermissions(target, QFile::ReadOwner | QFile::ExeOwner));
    QVERIFY(QFile::link(target, link));
    const auto url = QUrl::fromLocalFile(link);
    const auto open = [&] {
      auto *dialog = Fusion::propertiesDialog({KFileItem(url)});
      dialog->show();
      return dialog;
    };
    QVERIFY(QDir().mkpath(base + "/scripts"));
    const auto files = base + "/scripts/files.sh";
    write(files, "#!/bin/sh\nprintf '%s\\n' \"$@\" > \"$XETAL_FILES_ROOT/reveal-arguments\"\n");
    QVERIFY(QFile::setPermissions(files, QFile::ReadOwner | QFile::ExeOwner));
    auto *dialog = open();
    auto *reveal = dialog->findChild<QPushButton *>("openFileLocation");
    QVERIFY(reveal && reveal->isVisible());
    auto *icon = dialog->findChild<QToolButton *>("changeShortcutIcon");
    QVERIFY(icon && icon->isVisible() && icon->height() >= icon->sizeHint().height());
    reveal->click();
    QFile arguments(base + "/reveal-arguments");
    QTRY_VERIFY(arguments.size() > 0);
    QVERIFY(arguments.open(QIODevice::ReadOnly));
    QCOMPARE(arguments.readAll(), QByteArray("--external\n--new-window\n--select\n--\n") +
             QUrl::fromLocalFile(target).toEncoded() + '\n');
    const auto profile = Fusion::shortcutSettingsFile(link);
    auto *command = dialog->findChild<QLineEdit *>("shortcutCommand");
    QVERIFY(command && command->isEnabled());
    QCOMPARE(dialog->findChild<QLineEdit *>("shortcutDirectory")->text(), folder);
    QVERIFY(dialog->findChild<QCheckBox *>("shortcutTerminal")->isChecked());
    command->setText("missing-program-for-shortcut-fixture");
    dialog->accept();
    QVERIFY(dialog->isVisible());
    QVERIFY(!dialog->findChild<QLabel *>("shortcutError")->text().isEmpty());
    command->setText("true --example");
    dialog->reject();
    QVERIFY(!QFileInfo::exists(profile));

    dialog = open();
    dialog->findChild<QLineEdit *>("shortcutCommand")->setText("true --example");
    dialog->findChild<QLineEdit *>("shortcutDescription")->setText("Project launcher");
    dialog->findChild<QComboBox *>("shortcutPlacement")->setCurrentIndex(1);
    dialog->findChild<QCheckBox *>("shortcutTerminal")->setChecked(false);
    QVERIFY(!dialog->findChild<QCheckBox *>("shortcutKeepOpen")->isEnabled());
    dialog->findChild<QCheckBox *>("shortcutAdministrator")->setChecked(true);
    dialog->accept();
    QTRY_VERIFY(QFileInfo::exists(profile));
    QCOMPARE(Fusion::configuredShortcutCommand(url).last(), profile);
    QVERIFY(Fusion::configuredShortcutCommand(QUrl::fromLocalFile(target)).isEmpty());
    dialog = open();
    QCOMPARE(dialog->findChild<QLineEdit *>("shortcutCommand")->text(), "true --example");
    QCOMPARE(dialog->findChild<QComboBox *>("shortcutPlacement")->currentData().toString(), "floating");
    QVERIFY(dialog->findChild<QCheckBox *>("shortcutAdministrator")->isChecked());
    dialog->findChild<QPushButton *>("restoreShortcutLaunch")->click();
    dialog->accept();
    QTRY_VERIFY(!QFileInfo::exists(profile));
    QVERIFY(Fusion::configuredShortcutCommand(url).isEmpty());
  }
  void remoteFoldersDoNotOfferSharing() {
    // Supply directory metadata so these dialogs need no remote listing.
    for (const auto &uri : {"smb://files.invalid/shared", "sftp://files.invalid/shared",
                           "nfs://files.invalid/shared", "file://files.invalid/shared"}) {
      auto *dialog = Fusion::propertiesDialog({KFileItem(QUrl(uri), "inode/directory", S_IFDIR)});
      QVERIFY(!dialog->findChild<QWidget *>("folderSharePage"));
      delete dialog;
    }
    auto *multiple = Fusion::propertiesDialog({KFileItem(QUrl(fileUris[0])), KFileItem(QUrl::fromLocalFile(base))});
    QVERIFY(!multiple->findChild<QWidget *>("folderSharePage"));
    delete multiple;
  }
  void filesFolderSharesOpenControlPanel() {
    const auto result = base + "/panel-arguments";
    QDir().mkpath(base + "/scripts");
    const auto script = base + "/scripts/control-panel.sh";
    write(script, "#!/bin/sh\nprintf '%s\\n' \"$@\" > \"$XETAL_FILES_ROOT/panel-arguments\"\n");
    QVERIFY(QFile::setPermissions(script, QFile::ReadOwner | QFile::WriteOwner | QFile::ExeOwner));
    FilesWindow window(QUrl(fileUris[0]), false, base + "/file_manager/state/share-properties.ini");
    window.show();
    QTRY_COMPARE(window.property("fusionTheme").toString(), QString("follow"));
    window.runAction("properties");
    auto *dialog = window.findChild<KPropertiesDialog *>("fusionFileProperties");
    QVERIFY(dialog);
    auto *page = dialog->findChild<QWidget *>("folderSharePage");
    QVERIFY(page);
    auto *path = page->findChild<QLabel *>("shareFolderPath");
    QVERIFY(path);
    QCOMPARE(path->text(), base + "/Projects");
    auto *tabs = dialog->findChild<QTabBar *>();
    QVERIFY(tabs);
    QTRY_VERIFY(!tabs->usesScrollButtons());
    QTRY_VERIFY(tabs->rect().contains(tabs->tabRect(tabs->count()-1)));
    for (int index = 0; index < tabs->count(); ++index)
      if (tabs->tabText(index).remove('&') == "Share") tabs->setCurrentIndex(index);
    QTRY_VERIFY(page->isVisible());
    auto *open = page->findChild<QPushButton *>("openNetworkShares");
    QVERIFY(open);
    QVERIFY(open->isVisible());
    QTest::mouseClick(open, Qt::LeftButton);
    QTRY_VERIFY(QFileInfo::exists(result));
    QFile arguments(result); QVERIFY(arguments.open(QIODevice::ReadOnly));
    QCOMPARE(arguments.readAll(), QByteArray("--section\nshares\n"));
    QVERIFY(dialog->isVisible());
    QVERIFY(dialog->width() < 1000 && dialog->height() < 850);
    const auto preview = qEnvironmentVariable("FUSION_PROPERTIES_PREVIEW");
    if (!preview.isEmpty()) QVERIFY(dialog->grab().save(preview));
    dialog->reject();
  }
  void lateMetadataTabFitsWithoutNavigationArrows() {
    auto *dialog = Fusion::propertiesDialog({KFileItem(QUrl(fileUris[0]))});
    dialog->show();
    auto *latePage = new QWidget;
    const QString title = QStringLiteral("Extra metadata");
    dialog->addPage(latePage, title);
    auto fits = [&] {
      for (auto *bar : dialog->findChildren<QTabBar *>()) {
        if (!bar->isVisibleTo(dialog)) continue;
        for (int i = 0; i < bar->count(); ++i)
          if (bar->tabText(i) == title)
            return !bar->usesScrollButtons() && bar->rect().contains(bar->tabRect(i));
      }
      return false;
    };
    QTRY_VERIFY(fits());
    auto font = dialog->font();
    font.setPointSizeF(font.pointSizeF() + 1);
    dialog->setFont(font);
    QTRY_VERIFY(fits());
    dialog->reject();
  }
  void filesAndDesktopSharePinnedThemeAndLiveUpdates() {
    const auto settingsPath = base + "/file_manager/state/settings.ini";
    Fusion::Preferences settings(settingsPath);
    settings.settings.setValue("appearance/theme", "pinned"); settings.settings.sync();
    FilesWindow window(QUrl::fromLocalFile(base + "/Projects"), false, settingsPath);
    QTRY_COMPARE(window.property("fusionTheme").toString(), QString("pinned"));
    const auto filesStyle = qApp->styleSheet();
    Fusion::Appearance desktopAppearance(settingsPath);
    QSignalSpy loaded(&desktopAppearance, &Fusion::Appearance::initialized);
    QSignalSpy changed(&desktopAppearance, &Fusion::Appearance::changed);
    QTRY_COMPARE(loaded.count(), 1);
    QCOMPARE(qApp->styleSheet(), filesStyle);
    QCOMPARE(qApp->property("xetalThemeDesign").toString(), QString("pinned"));
    QPointer<KPropertiesDialog> dialog = Fusion::propertiesDialog({KFileItem(QUrl(fileUris[0]))});
    dialog->show();
    // Atomic settings/theme writes must update an already-open dialog.
    settings.settings.setValue("appearance/theme", "follow"); settings.settings.sync();
    QTRY_VERIFY(qApp->styleSheet().contains("#825c76"));
    QTRY_COMPARE(window.property("fusionTheme").toString(), QString("follow"));
    QVERIFY(!qApp->property("xetalThemeDesign").isValid());
    write(base + "/theme/color", "#bd8656");
    QTRY_VERIFY(qApp->styleSheet().contains("#bd8656"));
    QTRY_VERIFY(changed.count() >= 3);
    QVERIFY(dialog->isVisible());
    dialog->reject();
    QTRY_VERIFY(dialog.isNull());
  }
  void invalidUrlsDoNotOpenAWindow() {
    for (const auto &values : QList<QStringList>{{}, {"relative"}, {"file:relative"}, {fileUris[0], "bad"}}) {
      QVERIFY(!Fusion::openProperties(values));
      QCOMPARE(Fusion::runProperties(*qApp, values), 1);
    }
  }
  void failedAppearanceStillCompletes() {
    write(base + "/file_manager/appearance.py", "raise RuntimeError('fixture failure')\n");
    Fusion::Appearance appearance;
    QSignalSpy loaded(&appearance, &Fusion::Appearance::initialized);
    QSignalSpy changed(&appearance, &Fusion::Appearance::changed);
    QTRY_COMPARE(loaded.count(), 1);
    QCOMPARE(changed.count(), 0);
  }
};

int main(int argc, char **argv) {
  QTemporaryDir temporary;
  if (!temporary.isValid()) return 1;
  qputenv("HOME", temporary.path().toUtf8());
  qputenv("XETAL_FILES_ROOT", temporary.path().toUtf8());
  for (const auto &key : {"XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME", "XDG_RUNTIME_DIR"}) {
    const auto path = temporary.path() + '/' + key;
    QDir().mkpath(path);
    QFile::setPermissions(path, QFile::ReadOwner | QFile::WriteOwner | QFile::ExeOwner);
    qputenv(key, path.toUtf8());
  }
  qputenv("DBUS_SYSTEM_BUS_ADDRESS", ("unix:path=" + temporary.path() + "/no-system-bus").toUtf8());
  qputenv("XDG_DATA_DIRS", "/usr/local/share:/usr/share");
  qunsetenv("HYPRLAND_INSTANCE_SIGNATURE");
  QApplication app(argc, argv);
  app.setApplicationName("Fusion Properties Test");
  app.setStyle("Fusion");
  PropertiesTests tests;
  return QTest::qExec(&tests, argc, argv);
}
#include "properties_tests.moc"
