#include "automount.h"
#include "browser.h"
#include "drive_properties.h"
#include "../control_panel/backend/drive_format.h"
#include <QDBusObjectPath>
#include <QtTest>

class AutoMountTests : public QObject {
  Q_OBJECT
  QTemporaryDir temp;
  QString settings, session;
  static Volume disk(const QString &uuid = "data-1234", const QString &device = "/dev/fusion-b1") {
    Volume v;
    v.uuid = uuid; v.device = device; v.driveDevice = "/dev/fusion-b";
    v.filesystem = "ext4"; v.name = "Projects"; v.connection = "15";
    return v;
  }
  static void remember(AutoMountPolicy &policy, Volume v) {
    v.mount = "/media/Projects"; v.verifiedMount = true;
    QString error;
    QVERIFY2(policy.observe({v}, &error), qPrintable(error));
  }
  static void write(const QString &path, const QByteArray &data, bool executable = false) {
    QFile file(path); QVERIFY(file.open(QIODevice::WriteOnly)); QCOMPARE(file.write(data), data.size());
    if (executable) QVERIFY(file.setPermissions(QFile::ReadOwner | QFile::WriteOwner | QFile::ExeOwner));
  }
private slots:
  void init() {
    settings = temp.filePath(QUuid::createUuid().toString(QUuid::WithoutBraces) + ".json");
    session = settings + ".session";
  }
  void successfulMountRequiredAndOptInPersists() {
    AutoMountPolicy policy(settings, session); auto v = disk(); QString error;
    QVERIFY(policy.observe({v}, &error)); QVERIFY(!policy.choice(v.driveKey(), {v}).available);
    QVERIFY(!QFileInfo::exists(settings));
    QVERIFY(!policy.setEnabled(v.driveKey(), {v}, true, &error));
    v.mount = "/media/Projects"; // A stale inventory alone is not proof.
    QVERIFY(policy.observe({v}, &error)); QVERIFY(!policy.choice(v.driveKey(), {v}).available);
    v.verifiedMount = true;
    QVERIFY(policy.observe({v}, &error));
    QCOMPARE(policy.choice(v.driveKey(), {v}).state, Qt::Unchecked);
    QVERIFY(policy.setEnabled(v.driveKey(), {v}, true, &error));
    AutoMountPolicy another(settings, session);
    v.mount.clear(); v.verifiedMount = false;
    QVERIFY(another.observe({v}, &error));
    QVERIFY(another.choice(v.driveKey(), {v}).available);
    QCOMPARE(another.choice(v.driveKey(), {v}).state, Qt::Checked);
    QCOMPARE(QFile::permissions(settings) & (QFile::ReadGroup | QFile::WriteGroup | QFile::ReadOther | QFile::WriteOther), QFile::Permissions{});
  }
  void propertiesApplyLabelAndAutoMountToOneVolume() {
    Drives drives(nullptr, false, false, settings, session);
    auto v = disk();
    v.size = 65536; v.mount = "/media/Projects"; v.verifiedMount = true;
    v.type = "lvm"; v.device = "/dev/mapper/fixture-projects"; v.setLabel("Projects");
    auto sibling = disk("other-uuid", "/dev/fusion-b2");
    sibling.mount = "/media/Other"; sibling.verifiedMount = true;
    drives.volumes = {v, sibling};
    drives.updateAutoMounts();
    QString storedLabel = v.label;
    QString commandError;
    int writes = 0;
    auto transport = [&](const QDBusMessage &msg, DriveLabelService::Reply reply) {
      if (msg.member() == "ResolveDevice") {
        reply(msg.createReply({QVariant::fromValue(QList<QDBusObjectPath>{QDBusObjectPath("/disk")})}));
      } else if (msg.member() == "GetAll") {
        QVariantMap properties;
        if (msg.arguments().first().toString().endsWith(".Block")) {
          properties = {{"Device", v.device.toUtf8()}, {"DeviceNumber", qulonglong(44)}, {"Size", v.size},
                        {"IdUUID", v.uuid}, {"IdLabel", storedLabel}, {"IdUsage", "filesystem"},
                        {"IdType", v.filesystem}, {"ReadOnly", false}, {"Drive", QVariant::fromValue(QDBusObjectPath("/diskdrive"))}};
        } else properties["MountPoints"] = QVariant::fromValue(QList<QByteArray>{v.mount.toUtf8()});
        reply(msg.createReply(QVariantList{properties}));
      } else if (msg.member() == "SetLabel") {
        ++writes;
        if (!commandError.isEmpty()) reply(msg.createErrorReply("org.freedesktop.UDisks2.Error.Failed", commandError));
        else { storedLabel = msg.arguments().first().toString(); reply(msg.createReply()); }
      } else QFAIL("Unexpected storage request");
    };
    DriveProperties props(v, &drives, nullptr, transport);
    DriveProperties mirror(v, &drives, nullptr, transport);
    props.show();
    auto *edit = props.findChild<QLineEdit *>("volumeLabelEdit");
    auto *box = props.findChild<QCheckBox *>("volumeAutoMount");
    auto *apply = props.findChild<QPushButton *>("applyDriveProperties");
    QVERIFY(edit->isEnabled()); QVERIFY(box->isEnabled()); QVERIFY(!apply->isEnabled());
    QCOMPARE(edit->text(), v.label);
    edit->setText("New projects"); box->click();
    emit drives.changed();
    QCOMPARE(edit->text(), QString("New projects")); QVERIFY(box->isChecked());
    QCOMPARE(writes, 0); QCOMPARE(drives.autoMountChoice(v.driveKey(), v.uuid).state, Qt::Unchecked);
    auto answer = [&](QMessageBox::StandardButton button) {
      QTimer::singleShot(0, &props, [&, button] {
        auto *prompt = props.findChild<QMessageBox *>();
        QVERIFY(prompt); prompt->button(button)->click();
      });
    };
    answer(QMessageBox::Cancel); props.close();
    QVERIFY(props.isVisible()); QCOMPARE(writes, 0);
    commandError = "Authorization was canceled";
    apply->click();
    QCOMPARE(writes, 1); QCOMPARE(storedLabel, v.label); QVERIFY(props.isVisible());
    QCOMPARE(drives.autoMountChoice(v.driveKey(), v.uuid).state, Qt::Unchecked);
    QVERIFY(props.findChild<QLabel *>("volumeEditStatus")->text().contains(commandError));
    commandError.clear(); apply->click();
    QCOMPARE(writes, 2); QCOMPARE(storedLabel, QString("New projects")); QVERIFY(!apply->isEnabled());
    QCOMPARE(drives.volumes.first().name, storedLabel);
    QCOMPARE(mirror.findChild<QLineEdit *>("volumeLabelEdit")->text(), storedLabel);
    QVERIFY(mirror.findChild<QCheckBox *>("volumeAutoMount")->isChecked());
    QCOMPARE(drives.autoMountChoice(v.driveKey(), sibling.uuid).state, Qt::Unchecked);
    QCOMPARE(drives.autoMountChoice(v.driveKey()).state, Qt::PartiallyChecked);
    edit->setText("This exceeds the ext4 byte limit");
    QVERIFY(!apply->isEnabled()); answer(QMessageBox::Discard); QTest::keyClick(&props, Qt::Key_Escape);
    QVERIFY(!props.isVisible()); QCOMPARE(writes, 2);
    props.show(); edit->clear(); answer(QMessageBox::Apply); props.close();
    QVERIFY(!props.isVisible()); QCOMPARE(writes, 3); QVERIFY(storedLabel.isEmpty());
    QVERIFY(drives.volumes.first().name != v.name);
  }
  void propertiesFirstMountAndFormatMenu() {
    Drives drives(nullptr, false, false, settings, session);
    auto v = disk(); v.type = "lvm";
    drives.volumes = {v};
    DriveProperties props(v, &drives);
    props.show();
    auto *first = props.findChild<QPushButton *>("firstAutoMount");
    auto *automatic = props.findChild<QCheckBox *>("volumeAutoMount");
    auto *details = props.findChild<QFrame *>("volumeDetails")->layout();
    QVERIFY(first->isVisible());
    QVERIFY(!automatic->isEnabled());
    for (int width : {560, 800}) {
      props.resize(width, props.height());
      QTRY_COMPARE(first->geometry().right(), details->contentsRect().right());
      QCOMPARE(automatic->geometry().left(), details->contentsRect().left());
      QVERIFY(automatic->geometry().right() < first->geometry().left());
    }
    auto offersFormat = [&](const Volume &volume) {
      bool found = false;
      QTimer::singleShot(0, [&] {
        auto *menu = qobject_cast<QMenu *>(QApplication::activePopupWidget());
        if (menu) {
          for (auto *action : menu->actions()) found |= action->text() == "Format…";
          menu->close();
        }
      });
      drives.menu(volume, QPoint(15, 15), &props);
      return found;
    };
    QVERIFY(offersFormat(v));
    Fusion::Preferences preferences(temp.filePath("format-header.ini"));
    preferences.settings.setValue("computer/viewMode", "tiles");
    DriveShelf shelf(&preferences, &drives);
    shelf.show();
    auto *heading = shelf.findChild<QWidget *>("physicalDriveHeading");
    QVERIFY(heading); QCOMPARE(heading->contextMenuPolicy(), Qt::CustomContextMenu);
    bool wholeDrive = false;
    QTimer::singleShot(0, [&] {
      if (auto *menu = qobject_cast<QMenu *>(QApplication::activePopupWidget())) {
        for (auto *action : menu->actions()) wholeDrive |= action->text() == "Format entire drive…";
        menu->close();
      }
    });
    emit heading->customContextMenuRequested(QPoint(8, 8));
    QVERIFY(wholeDrive);
    v.type = "steam-prefix";
    QVERIFY(!offersFormat(v));
    drives.volumes.clear(); emit drives.changed();
    QVERIFY(!first->isVisible()); QVERIFY(!props.findChild<QLineEdit *>("volumeLabelEdit")->isEnabled());
  }
  void formatDialogConfirmsTheReviewedDevice() {
    QTemporaryDir profile;
    QVERIFY(QDir(profile.path()).mkdir("control_panel"));
    const auto helper = profile.filePath("control_panel/drive_format.py");
    write(helper, R"PY(import json, sys
from pathlib import Path
request = json.load(sys.stdin)
with Path(__file__).with_suffix(".log").open("a") as log:
    print(json.dumps(request), file=log)
if request["action"] == "inspect":
    print(json.dumps(dict(request, identity=["/fixture", [["253:7"]]], mounts=[], blocked="", filesystem="vfat",
        formats={"ext4":{"title":"ext4","available":True}, "vfat":{"title":"FAT32","available":True},
                 "xfs":{"title":"XFS","available":False,"utility":"mkfs.xfs"}})))
else:
    print("{}")
)PY");
    const QString target = "/dev/mapper/test-data";
    DriveFormatDialog dialog(nullptr, profile.path(), target, 65536, "original", "78");
    dialog.show();
    auto *confirm = dialog.findChild<QPushButton *>("confirmFormat");
    auto *formats = dialog.findChild<QComboBox *>("formatFilesystem");
    QTRY_VERIFY(confirm->isEnabled());
    QCOMPARE(formats->currentData().toString(), QString("vfat"));
    QVERIFY(!formats->model()->flags(formats->model()->index(formats->findData("xfs"), 0)).testFlag(Qt::ItemIsEnabled));
    auto answer = [&](bool erase) {
      QTimer::singleShot(0, &dialog, [&, erase] {
        auto *prompt = dialog.findChild<QMessageBox *>();
        QVERIFY(prompt); QVERIFY(prompt->text().contains(target));
        if (!erase) { prompt->button(QMessageBox::Cancel)->click(); return; }
        for (auto *button : prompt->buttons())
          if (prompt->buttonRole(button) == QMessageBox::DestructiveRole) { button->click(); return; }
        QFAIL("Missing final format confirmation");
      });
      confirm->click();
    };
    answer(false); QVERIFY(dialog.isVisible()); QVERIFY(confirm->isEnabled());
    formats->setCurrentIndex(formats->findData("ext4")); answer(true);
    QTRY_COMPARE(dialog.result(), int(QDialog::Accepted));
    QFile log(profile.filePath("control_panel/drive_format.log")); QVERIFY(log.open(QIODevice::ReadOnly));
    const auto inspect = QJsonDocument::fromJson(log.readLine()).object();
    QCOMPARE(inspect["sequence"].toString(), QString("78"));
    QCOMPARE(inspect["uuid"].toString(), QString("original"));
    const auto request = QJsonDocument::fromJson(log.readLine()).object();
    QCOMPARE(request["action"].toString(), QString("format"));
    QCOMPARE(request["device"].toString(), target); QCOMPARE(request["filesystem"].toString(), QString("ext4"));
    QCOMPARE(request["identity"].toArray().first().toString(), QString("/fixture"));
    QVERIFY(log.atEnd());
  }
  void systemDiskAndUntriedPartitionsExcluded() {
    auto volumes = Drives::parse(R"({"blockdevices":[
      {"path":"/dev/system","type":"disk","disk-seq":11,"children":[
        {"path":"/dev/system1","type":"part","fstype":"ext4","uuid":"root","mountpoints":["/"]},
        {"path":"/dev/system2","type":"part","fstype":"vfat","uuid":"efi","mountpoints":["/boot/efi"]},
        {"path":"/dev/system3","type":"part","fstype":"ext4","uuid":"spare"}]},
      {"path":"/dev/usb","type":"disk","tran":"usb","disk-seq":12,"children":[
        {"path":"/dev/usb1","type":"part","fstype":"exfat","uuid":"usb-data","mountpoints":["/media/USB"]},
        {"path":"/dev/usb2","type":"part","fstype":"vfat","uuid":"usb-unused"}]}]})");
    for (auto &v : volumes) v.verifiedMount = v.mounted();
    AutoMountPolicy policy(settings, session); QString error;
    QVERIFY(policy.observe(volumes, &error));
    QVERIFY(!policy.choice("/dev/system", volumes).available);
    QCOMPARE(policy.choice("/dev/usb", volumes).volumes, 1);
    QVERIFY(policy.setEnabled("/dev/usb", volumes, true, &error));
    for (auto &v : volumes) { v.mount.clear(); v.verifiedMount = false; }
    Volume selected;
    QVERIFY(policy.next(volumes, &selected, &error));
    QCOMPARE(selected.uuid, QString("usb-data")); QCOMPARE(selected.connection, QString("12"));
    QVERIFY(!policy.next(volumes, &selected, &error));
    for (const auto &v : volumes) if (v.device.startsWith("/dev/system")) QVERIFY(v.system);
  }
  void rememberedMountsRetryOnlyAfterReconnectionOrNewLogin() {
    auto v = disk(); AutoMountPolicy policy(settings, session); remember(policy, v); QString error;
    QVERIFY(policy.setEnabled(v.driveKey(), {v}, true, &error));
    Volume selected;
    QVERIFY(policy.next({v}, &selected, &error));
    QVERIFY(!policy.next({v}, &selected, &error));
    AutoMountPolicy restart(settings, session);
    QVERIFY(!restart.next({v}, &selected, &error));
    // DISK-SEQ catches a fast unplug/replug between inventory scans.
    v.connection = "16"; v.device = "/dev/fusion-c1";
    QVERIFY(restart.next({v}, &selected, &error));
    QCOMPARE(selected.device, v.device);
    QVERIFY(!restart.next({v}, &selected, &error));
    QVERIFY(!restart.next({}, &selected, &error));
    QVERIFY(restart.next({v}, &selected, &error));
    AutoMountPolicy nextLogin(settings, session + ".next-login");
    QVERIFY(nextLogin.next({v}, &selected, &error));
  }
  void manualUnmountAndDisableAreRespected() {
    auto v = disk(); AutoMountPolicy policy(settings, session); remember(policy, v); QString error; Volume selected;
    QVERIFY(policy.setEnabled(v.driveKey(), {v}, true, &error));
    // Works even if the resident service has not scanned the mounted device yet.
    QVERIFY(policy.suppress(v, &error));
    QVERIFY(!policy.next({v}, &selected, &error));
    v.connection = "17";
    QVERIFY(policy.next({v}, &selected, &error));
    QVERIFY(policy.setEnabled(v.driveKey(), {v}, false, &error));
    v.connection = "18";
    QVERIFY(!policy.next({v}, &selected, &error));
    QVERIFY(policy.setEnabled(v.driveKey(), {v}, true, &error));
    v.mount = "/media/Projects";
    QVERIFY(!policy.next({v}, &selected, &error));
    v.mount.clear();
    QVERIFY(!policy.next({v}, &selected, &error)); // Also respects unmounts in other apps.
  }
  void duplicateUuidsAndChangedFilesystemsAreNotMounted() {
    auto v = disk(); AutoMountPolicy policy(settings, session); remember(policy, v); QString error; Volume selected;
    QVERIFY(policy.setEnabled(v.driveKey(), {v}, true, &error));
    auto clone = v; clone.device = "/dev/fusion-c1"; clone.driveDevice = "/dev/fusion-c";
    QVERIFY(!policy.next({v, clone}, &selected, &error));
    QVERIFY(!policy.choice(v.driveKey(), {v, clone}).available);
    v.filesystem = "xfs";
    QVERIFY(!policy.next({v}, &selected, &error));
    v.mount = "/media/Projects"; v.verifiedMount = true;
    QVERIFY(policy.observe({v}, &error));
    QCOMPARE(policy.choice(v.driveKey(), {v}).state, Qt::Unchecked);
  }
  void simultaneousWindowsMergeAndInvalidSettingsSurvive() {
    auto a = disk(); auto b = disk("second", "/dev/fusion-c1"); b.driveDevice = "/dev/fusion-c";
    AutoMountPolicy first(settings, session), second(settings, session); QString error;
    remember(first, a); remember(second, b);
    QVERIFY(first.setEnabled(a.driveKey(), {a, b}, true, &error));
    QVERIFY(second.setEnabled(b.driveKey(), {a, b}, true, &error));
    QVERIFY(first.observe({a, b}, &error));
    QCOMPARE(first.choice(a.driveKey(), {a, b}).state, Qt::Checked);
    QCOMPARE(first.choice(b.driveKey(), {a, b}).state, Qt::Checked);
    write(settings, "invalid json");
    QVERIFY(!first.setEnabled(a.driveKey(), {a, b}, false, &error));
    QFile file(settings); QVERIFY(file.open(QIODevice::ReadOnly)); QCOMPARE(file.readAll(), QByteArray("invalid json"));
  }
  void checkboxFollowsThePhysicalDriveAndDoesNotEnableUntriedVolumes() {
    auto a = disk(); a.mount = "/media/Projects"; a.verifiedMount = true;
    auto b = disk("untried", "/dev/fusion-b2");
    auto system = disk("root", "/dev/system1"); system.driveDevice = "/dev/system"; system.mount = "/"; system.verifiedMount = true;
    Drives drives(nullptr, false, false, settings, session);
    drives.volumes = {a, b, system}; drives.updateAutoMounts();
    Fusion::Preferences preferences(temp.filePath("view.ini"));
    preferences.settings.setValue("computer/viewMode", "tiles");
    Browser browser(&preferences, &drives); browser.resize(1200, 1000); browser.show();
    QCheckBox *dataCheck = nullptr, *systemCheck = nullptr;
    for (auto *group : browser.findChildren<QFrame *>("physicalDriveGroup")) {
      auto *check = group->findChild<QCheckBox *>("autoMountDrive");
      if (group->property("driveKey").toString() == a.driveKey()) dataCheck = check;
      else systemCheck = check;
    }
    QVERIFY(dataCheck); QVERIFY(systemCheck);
    QVERIFY(dataCheck->isVisible()); QVERIFY(!systemCheck->isVisible());
    dataCheck->click(); QCOMPARE(dataCheck->checkState(), Qt::Checked);
    QCOMPARE(drives.autoMountChoice(a.driveKey()).volumes, 1);
    drives.volumes[0].mount.clear(); emit drives.changed();
    QVERIFY(dataCheck->isVisible()); QCOMPARE(dataCheck->checkState(), Qt::Checked);
    drives.volumes[1].mount = "/media/Second"; drives.volumes[1].verifiedMount = true;
    drives.updateAutoMounts(); emit drives.changed();
    QCOMPARE(dataCheck->checkState(), Qt::PartiallyChecked);
    dataCheck->click(); QCOMPARE(dataCheck->checkState(), Qt::Checked);
    dataCheck->click(); QCOMPARE(dataCheck->checkState(), Qt::Unchecked);
  }
  void backgroundScannerUsesUuidAndNormalAuthorizationWithoutRetryLoop() {
    const auto commandDir = temp.filePath("commands"); QDir().mkpath(commandDir);
    const auto inventory = temp.filePath("inventory.json"), log = temp.filePath("mounts.jsonl");
    write(commandDir + "/lsblk", "#!/usr/bin/python3\nimport os\nprint(open(os.environ['FUSION_TEST_INVENTORY']).read())\n", true);
    write(commandDir + "/udisksctl", "#!/usr/bin/python3\nimport os,sys,json\nwith open(os.environ['FUSION_TEST_MOUNTS'],'a') as f:f.write(json.dumps(sys.argv[1:])+'\\n')\nsys.exit(1)\n", true);
    const auto path = qgetenv("PATH");
    qputenv("PATH", commandDir.toUtf8() + ':' + path);
    qputenv("FUSION_TEST_INVENTORY", inventory.toUtf8()); qputenv("FUSION_TEST_MOUNTS", log.toUtf8());
    auto cleanup = qScopeGuard([&] { qputenv("PATH", path); qunsetenv("FUSION_TEST_INVENTORY"); qunsetenv("FUSION_TEST_MOUNTS"); });
    auto v = disk(); AutoMountPolicy policy(settings, session); remember(policy, v); QString error;
    QVERIFY(policy.setEnabled(v.driveKey(), {v}, true, &error));
    write(inventory, R"({"blockdevices":[{"path":"/dev/fusion-b","type":"disk","tran":"usb","disk-seq":15,"children":[{"path":"/dev/fusion-b1","type":"part","fstype":"ext4","uuid":"data-1234"}]}]})");
    auto commands = [&] { QFile file(log); if (!file.open(QIODevice::ReadOnly)) return QList<QByteArray>{}; auto lines = file.readAll().split('\n'); lines.removeAll({}); return lines; };
    {
      Drives scanner(nullptr, true, true, settings, session);
      QTRY_COMPARE(commands().size(), 1);
      QCOMPARE(QJsonDocument::fromJson(commands().first()).array(), QJsonArray({"mount", "-b", "/dev/disk/by-uuid/data-1234"}));
      for (int i = 0; i < 3; ++i) { scanner.refresh(); QTest::qWait(80); }
      QCOMPARE(commands().size(), 1);
      write(inventory, R"({"blockdevices":[]})"); scanner.refresh();
      // Folder-backed Wine/Steam drives can remain when all physical disks disconnect.
      QTRY_VERIFY(std::all_of(scanner.volumes.cbegin(), scanner.volumes.cend(), [](const Volume &v) { return v.prefix(); }));
      write(inventory, R"({"blockdevices":[{"path":"/dev/fusion-c","type":"disk","tran":"usb","disk-seq":16,"children":[{"path":"/dev/fusion-c1","type":"part","fstype":"ext4","uuid":"data-1234"}]}]})");
      scanner.refresh(); QTRY_COMPARE(commands().size(), 2);
    }
    const auto count = commands().size(); QTest::qWait(100); QCOMPARE(commands().size(), count);
  }
};
QTEST_MAIN(AutoMountTests)
#include "automount_tests.moc"
