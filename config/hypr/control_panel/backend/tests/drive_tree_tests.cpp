#include "drive_tree.h"
#include "../../window_sizing.h"
#include <QtTest>
#include <QFile>
#include <QJsonDocument>
#include <QJsonObject>
#include <QTemporaryDir>

class DriveTreeTests : public QObject {
    Q_OBJECT
    QList<DriveInfo> fixture() {
        return DriveTree::parse(R"({"blockdevices":[
          {"path":"/dev/mmcblk0","type":"disk","size":8589934592,"children":[
            {"path":"/dev/mmcblk0p1","type":"part","size":104857600,"mountpoint":"/boot"}]},
          {"path":"/dev/nvme0n1","type":"disk","size":1099511627776,"model":"Test SSD","children":[
            {"path":"/dev/nvme0n1p1","type":"part","size":1073741824,"label":"Guest Files"},
            {"path":"/dev/nvme0n1p2","type":"part","size":10737418240,"children":[
              {"path":"/dev/dm-0","type":"crypt","size":10737418240,"mountpoint":"/"}]}]},
          {"path":"/dev/sdz1","type":"part","size":1073741824}]})", "/does-not-exist");
    }
private slots:
    void hierarchyAndFiltering() {
        DriveTree tree; auto drives = fixture(); tree.setDrives(drives, 500*1024*1024);
        QCOMPARE(tree.topLevelItemCount(), 3);
        QVERIFY(tree.deviceItem("/dev/sdz1"));
        auto *mmc = tree.deviceItem("/dev/mmcblk0");
        QCOMPARE(mmc->childCount(), 0);
        QVERIFY(tree.selectDevice("/dev/mmcblk0")); QVERIFY(tree.selectedInUse());
        tree.setDrives(drives, 0);
        QCOMPARE(tree.deviceItem("/dev/mmcblk0p1")->parent(), tree.deviceItem("/dev/mmcblk0"));
        auto *ssd = tree.deviceItem("/dev/nvme0n1"); QCOMPARE(ssd->childCount(), 2); QVERIFY(!ssd->isExpanded());
        QCOMPARE(tree.deviceItem("/dev/nvme0n1p1")->text(4), QString("Guest Files"));
        QVERIFY(tree.selectDevice("/dev/nvme0n1p2")); QVERIFY(tree.selectedInUse());
        QVERIFY(tree.selectedMount().isEmpty());
    }
    void logicalVolumeOnTwoPhysicalVolumes() {
        auto drives = DriveTree::parse(R"({"blockdevices":[
            {"path":"/dev/sdx","type":"disk","children":[{"path":"/dev/sdx1","type":"part","children":[
             {"path":"/dev/mapper/vg-data","type":"lvm","disk-seq":471,"mountpoint":"/mnt/data"}]}]},
            {"path":"/dev/sdy","type":"disk","children":[{"path":"/dev/sdy1","type":"part","children":[
             {"path":"/dev/mapper/vg-data","type":"lvm","disk-seq":471,"mountpoint":"/mnt/data"}]}]}]})", "/does-not-exist");
        DriveTree tree;
        tree.setDrives(drives, 0);
        for (const auto &path : {"/dev/sdx", "/dev/sdy", "/dev/sdx1", "/dev/sdy1"}) {
            QVERIFY(tree.selectDevice(path)); QVERIFY(tree.selectedInUse());
        }
        QVERIFY(tree.selectDevice("/dev/mapper/vg-data"));
        QCOMPARE(tree.selectedType(), QString("lvm"));
        QCOMPARE(tree.selectedDevice(), QString("/dev/mapper/vg-data"));
        QCOMPARE(tree.currentItem()->text(3), QString("LVM logical volume"));
        QCOMPARE(std::count_if(drives.cbegin(), drives.cend(), [](const DriveInfo &d) { return d.type == "lvm"; }), 1);
        QCOMPARE(std::find_if(drives.cbegin(), drives.cend(), [](const DriveInfo &d) { return d.type == "lvm"; })->deviceSequence, QString("471"));
    }
    void sortingRefreshAndCollapseKeepActionTarget() {
        DriveTree tree; auto drives = fixture(); tree.setDrives(drives, 0);
        QVERIFY(tree.selectDevice("/dev/nvme0n1p1"));
        tree.sortItems(2, Qt::DescendingOrder); QCOMPARE(tree.selectedDevice(), QString("/dev/nvme0n1p1"));
        tree.setDrives(drives, 0); QCOMPARE(tree.selectedDevice(), QString("/dev/nvme0n1p1"));
        QVERIFY(tree.deviceItem("/dev/nvme0n1")->isExpanded());
        tree.deviceItem("/dev/nvme0n1")->setExpanded(false);
        QCOMPARE(tree.selectedDevice(), QString("/dev/nvme0n1"));
        tree.setDrives(drives, 0); QVERIFY(!tree.deviceItem("/dev/nvme0n1")->isExpanded());
        tree.selectDevice("/dev/mmcblk0p1"); tree.setDrives(drives, 500*1024*1024);
        QCOMPARE(tree.selectedDevice(), QString("/dev/mmcblk0"));
        tree.setDrives({}, 0); QVERIFY(tree.selectedDevice().isEmpty());
    }
    void byteSorting() {
        DriveTree tree; tree.setDrives(fixture(), 0); tree.sortItems(2, Qt::AscendingOrder);
        QCOMPARE(tree.topLevelItem(0)->data(0, DriveTree::DeviceRole).toString(), QString("/dev/sdz1"));
        QCOMPARE(tree.topLevelItem(1)->data(0, DriveTree::DeviceRole).toString(), QString("/dev/mmcblk0"));
    }
    void keyboardAndMouseExpansion() {
        DriveTree tree; tree.setDrives(fixture(), 0); tree.resize(1200,500); tree.show();
        QVERIFY(tree.selectDevice("/dev/nvme0n1"));
        QTest::keyClick(&tree, Qt::Key_Right); QVERIFY(tree.currentItem()->isExpanded());
        QTest::keyClick(&tree, Qt::Key_Left); QVERIFY(!tree.currentItem()->isExpanded());
        const auto rect = tree.visualItemRect(tree.currentItem());
        QTest::mouseClick(tree.viewport(), Qt::LeftButton, Qt::NoModifier, QPoint(12, rect.center().y()));
        QVERIFY(tree.currentItem()->isExpanded());
    }
    void windowDefaults() {
        QCOMPARE(HyperPanel::defaultWindowSize(QSize(1920,1080)), QSize(1650,910));
        QCOMPARE(HyperPanel::defaultWindowSize(QSize(1280,720)), QSize(1256,672));
        QApplication::instance()->installEventFilter(new HyperPanel::WindowSizing(QApplication::instance()));
        QDialog dialog; dialog.setProperty("xetalLargeToolWindow", true);
        dialog.resize(800,600); dialog.show(); QTest::qWait(30);
        QCOMPARE(dialog.size(), HyperPanel::defaultWindowSize(dialog.screen()->availableGeometry().size()));
        QMessageBox prompt(QMessageBox::Information,"Test","Short prompt"); prompt.show(); QTest::qWait(20);
        QVERIFY(prompt.width() < dialog.width());
    }
    void themeRenderings() {
        QDir directory(qEnvironmentVariable("XETAL_DRIVE_TEST_THEMES"));
        if (directory.path() == ".") return;
        for (const auto &name : directory.entryList({"*.json"}, QDir::Files)) {
            QFile file(directory.filePath(name)); QVERIFY(file.open(QIODevice::ReadOnly));
            const auto theme = QJsonDocument::fromJson(file.readAll()).object();
            qApp->setStyleSheet(theme["stylesheet"].toString());
            auto palette = qApp->palette(); const auto colors = theme["colors"].toObject();
            for (auto role : {QPalette::Window, QPalette::Base, QPalette::AlternateBase, QPalette::Text, QPalette::HighlightedText, QPalette::Highlight}) {
                const auto key = QMetaEnum::fromType<QPalette::ColorRole>().valueToKey(role);
                palette.setColor(role, QColor(colors[key].toString()));
            }
            qApp->setPalette(palette);
            DriveTree tree; tree.setObjectName("drivesTable"); tree.setDrives(fixture(),0);
            tree.resize(1500,450); tree.show(); tree.selectDevice("/dev/nvme0n1p1"); QTest::qWait(25);
            QVERIFY(tree.visualItemRect(tree.currentItem()).height() >= 28);
            QVERIFY(tree.grab().save(directory.filePath(name+".png")));
        }
    }
};
QTEST_MAIN(DriveTreeTests)
#include "drive_tree_tests.moc"
