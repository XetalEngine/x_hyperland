#include "disk_visualizer.h"
#include "disk_layout.h"
#include "native.h"
#include "../../../language/translation.hpp"
#include <QtTest>
#include <QtWidgets>
#include <QJsonDocument>
#include <QProcess>
#include <QScopedValueRollback>

class DiskVisualizerTests final : public QObject {
  Q_OBJECT
private slots:
  void squarifiedAreaPreservesEveryByte() {
    const QVector<double> weights{110, 9000, 500, 0, 13, 88, 100, 1};
    const QRectF bounds(9, 13, 813, 415);
    const auto tiles = DiskLayout::rectangles(weights,bounds);
    const auto total = std::accumulate(weights.begin(),weights.end(),0.);
    for (int i = 0; i < tiles.size(); ++i) {
      const auto area = tiles[i].width() * tiles[i].height();
      QVERIFY(qAbs(area - weights[i] / total * bounds.width() * bounds.height()) < .0001);
      if (!weights[i]) continue;
      QVERIFY(bounds.adjusted(-.0001,-.0001,.0001,.0001).contains(tiles[i]));
      for (int j = i + 1; j < tiles.size(); ++j) {
        auto overlap = tiles[i].intersected(tiles[j]);
        QVERIFY(overlap.width() * overlap.height() < .0001);
      }
    }
    QVERIFY(DiskLayout::rectangles({0,0},bounds)[0].isEmpty());
  }
  void scansLazilyNavigatesAndFits() {
    const auto profile = QDir(QFileInfo(QStringLiteral(__FILE__)).absolutePath()).absoluteFilePath("../../..");
    qputenv("XETAL_HYPR_ROOT",profile.toUtf8());
    QProcess theme;
    theme.start("python3",{profile + "/control_panel/bridge.py","theme"});
    QVERIFY(theme.waitForFinished(5000));
    const auto appearance = QJsonDocument::fromJson(theme.readAllStandardOutput()).object();
    qApp->setStyleSheet(appearance["stylesheet"].toString());
    auto palette = qApp->palette();
    const auto colors = appearance["colors"].toObject();
    for (auto role : {QPalette::Window,QPalette::WindowText,QPalette::Base,QPalette::AlternateBase,QPalette::Text,QPalette::Button,QPalette::ButtonText,QPalette::Highlight,QPalette::HighlightedText,QPalette::Link,QPalette::Midlight,QPalette::PlaceholderText}) {
      const auto key = QMetaEnum::fromType<QPalette::ColorRole>().valueToKey(role);
      const auto color = colors[role == QPalette::Link ? "Accent" : key].toString();
      if (!color.isEmpty()) palette.setColor(role,QColor(color));
    }
    qApp->setPalette(palette);
    QTemporaryDir fixture;
    QVERIFY(fixture.isValid());
    auto put = [&](QString name,int size){
      const auto path = fixture.path() + "/" + name; QDir().mkpath(QFileInfo(path).absolutePath());
      QFile file(path); QVERIFY(file.open(QIODevice::WriteOnly)); QCOMPARE(file.write(QByteArray(size,'x')),qint64(size));
    };
    put("Projects/Binary Knife/symbols.db",900000);
    put("Projects/Echo/samples.wav",600000);
    put("Projects/Hyper Fusion/desktop.qml",340000);
    put("Videos/desktop-tour.mp4",1200000);
    put("Pictures/wallpaper.png",400000);
    put("Archives/system-backup.tar",700000);
    put("notes.txt",60000); put("readme.md",20000);
    bool authenticated = false;
    DiskVisualizer panel([&]{ authenticated = true; return false; });
    panel.resize(1220,650); panel.show();
    QSignalSpy ready(&panel,&DiskVisualizer::viewReady);
    panel.scanFixture(fixture.path());
    QTRY_VERIFY_WITH_TIMEOUT(ready.count() > 0,10000);
    QVERIFY(!authenticated);
    auto *tree = panel.findChild<QTreeWidget *>("diskTree"); QVERIFY(tree);
    QCOMPARE(tree->topLevelItemCount(),1);
    auto *root = tree->topLevelItem(0);
    QTRY_COMPARE(root->childCount(),5);
    QCOMPARE(root->child(0)->text(0),QString("Projects"));
    QCOMPARE(root->child(4)->text(0),QString("Files"));
    QVERIFY(root->child(0)->data(0,Qt::UserRole+1).toString() == "unloaded");
    root->child(0)->setExpanded(true);
    QTRY_COMPARE(root->child(0)->childCount(),3);
    const auto screenshot = qEnvironmentVariable("DISK_TEST_CAPTURE");
    if (!screenshot.isEmpty()) { QTest::qWait(220); QVERIFY(panel.grab().save(screenshot)); }
    auto *map = panel.findChild<QWidget *>("diskTreemap"); QVERIFY(map); QVERIFY(map->width() > 400); QVERIFY(map->height() > 240);
    const int before = ready.count();
    QTest::mouseClick(tree->viewport(),Qt::LeftButton,Qt::NoModifier,tree->visualItemRect(root->child(4)).center());
    QTest::mouseDClick(tree->viewport(),Qt::LeftButton,Qt::NoModifier,tree->visualItemRect(root->child(4)).center());
    QTRY_VERIFY(ready.count() > before);
    QVERIFY(panel.findChildren<QPushButton *>().size() > 6);
    for (QSize size : {QSize(1220,650),QSize(1050,650)}) {
      panel.resize(size); QTest::qWait(20);
      for (auto *button : panel.findChildren<QPushButton *>()) {
        if (!button->isVisible()) continue;
        const auto position = button->mapTo(&panel,QPoint());
        QVERIFY2(position.x() + button->width() <= panel.width() + 1,qPrintable(button->text()));
      }
    }
  }
  void translatesTheFilesGroupAndPreservesFolderNames() {
    const auto profile = QDir(QFileInfo(QStringLiteral(__FILE__)).absolutePath()).absoluteFilePath("../../..");
    qputenv("XETAL_HYPR_ROOT",profile.toUtf8());
    QScopedValueRollback<QJsonObject> catalog(FusionI18n::messages(), QJsonObject{{"Files", "Arquivos"}});
    QTemporaryDir fixture;
    QVERIFY(fixture.isValid());
    QVERIFY(QDir(fixture.path()).mkdir("Files"));
    QFile file(fixture.filePath("readme.txt"));
    QVERIFY(file.open(QIODevice::WriteOnly));
    QCOMPARE(file.write("test"), 4);
    file.close();

    DiskVisualizer panel([]{ return false; });
    QSignalSpy ready(&panel,&DiskVisualizer::viewReady);
    panel.scanFixture(fixture.path());
    QTRY_VERIFY_WITH_TIMEOUT(!ready.isEmpty(),10000);
    auto *tree = panel.findChild<QTreeWidget *>("diskTree");
    QVERIFY(tree);
    auto *root = tree->topLevelItem(0);
    QVERIFY(root);
    QTRY_COMPARE(root->childCount(),2);
    QCOMPARE(root->child(0)->text(0),QString("Files"));
    QCOMPARE(root->child(1)->text(0),QString("Arquivos"));
  }
  void deletionUpdatesCachedMapAndKeepsCurrentFolder() {
    const auto profile = QDir(QFileInfo(QStringLiteral(__FILE__)).absolutePath()).absoluteFilePath("../../..");
    qputenv("XETAL_HYPR_ROOT",profile.toUtf8());
    QTemporaryDir fixture;
    QVERIFY(fixture.isValid());
    auto put = [&](const QString &name,int size) {
      const auto path = fixture.path() + "/" + name;
      QDir().mkpath(QFileInfo(path).absolutePath());
      QFile file(path); QVERIFY(file.open(QIODevice::WriteOnly));
      QCOMPARE(file.write(QByteArray(size,'x')),qint64(size));
    };
    put("parent/remove/nested/file",50000);
    put("parent/stay",123);
    put("unrelated/keep",200);
    DiskVisualizer panel([]{ return false; });
    panel.resize(1220,650); panel.show();
    QSignalSpy ready(&panel,&DiskVisualizer::viewReady);
    panel.scanFixture(fixture.path());
    QTRY_VERIFY_WITH_TIMEOUT(ready.count() > 0,10000);
    auto *tree = panel.findChild<QTreeWidget *>("diskTree"); QVERIFY(tree);
    auto findItem = [&](const QString &relative) -> QTreeWidgetItem * {
      for (QTreeWidgetItemIterator it(tree); *it; ++it)
        if ((*it)->data(0,Qt::UserRole).toJsonObject()["path"] == fixture.path() + "/" + relative)
          return *it;
      return nullptr;
    };
    QTRY_VERIFY(findItem("parent"));
    findItem("parent")->setExpanded(true);
    QTRY_VERIFY(findItem("parent/remove"));
    int before = ready.count();
    tree->setCurrentItem(findItem("parent/remove"));
    QTest::mouseClick(tree->viewport(),Qt::LeftButton,Qt::NoModifier,
                     tree->visualItemRect(findItem("parent/remove")).center());
    QTest::mouseDClick(tree->viewport(),Qt::LeftButton,Qt::NoModifier,
                      tree->visualItemRect(findItem("parent/remove")).center());
    QTRY_VERIFY(ready.count() > before);

    // A rescan would pick up this new file. An incremental delete must leave
    // unrelated cached branches alone and keep their original IDs and totals.
    put("unrelated/not-in-snapshot",9999);
    QPushButton *remove = nullptr;
    for (auto *button : panel.findChildren<QPushButton *>())
      if (button->text() == "Delete permanently…") remove = button;
    QVERIFY(remove); QVERIFY(remove->isEnabled());
    auto answerConfirmation = [&](bool accept) {
      bool answered = false;
      QTimer answer;
      connect(&answer,&QTimer::timeout,&panel,[&] {
        auto *box = qobject_cast<QMessageBox *>(QApplication::activeModalWidget());
        if (!box) return;
        QCOMPARE(box->windowTitle(),QString("Delete permanently"));
        for (auto *button : box->buttons()) {
          if (box->buttonRole(button) != (accept ? QMessageBox::DestructiveRole : QMessageBox::RejectRole)) continue;
          answer.stop(); answered = true; button->click(); break;
        }
      });
      answer.start(10);
      remove->click();
      QTRY_VERIFY_WITH_TIMEOUT(answered,5000);
    };
    answerConfirmation(false);
    QVERIFY(QFileInfo::exists(fixture.path() + "/parent/remove/nested/file"));
    before = ready.count();
    answerConfirmation(true);
    QTRY_VERIFY_WITH_TIMEOUT(ready.count() > before,5000);
    QVERIFY(!QFileInfo::exists(fixture.path() + "/parent/remove"));
    QVERIFY(QFileInfo::exists(fixture.path() + "/parent/stay"));
    QTRY_VERIFY(findItem("parent"));
    QCOMPARE(tree->topLevelItem(0)->data(0,Qt::UserRole).toJsonObject()["size"].toInt(),323);
    QCOMPARE(tree->topLevelItem(0)->data(0,Qt::UserRole).toJsonObject()["files"].toInt(),2);
    QVERIFY(panel.findChild<QLabel *>("diskDetails")->text().startsWith(fixture.path() + "/parent\n"));
    QVERIFY(!findItem("parent/remove"));
    bool updated = false;
    for (auto *label : panel.findChildren<QLabel *>()) updated |= label->text().contains("Map updated without rescanning");
    QVERIFY(updated);

    // The parent's scanned identity must be refreshed after removing its child.
    tree->setCurrentItem(findItem("parent"));
    before = ready.count();
    answerConfirmation(true);
    QTRY_VERIFY_WITH_TIMEOUT(ready.count() > before,5000);
    QVERIFY(!QFileInfo::exists(fixture.path() + "/parent"));
    QCOMPARE(tree->topLevelItem(0)->data(0,Qt::UserRole).toJsonObject()["size"].toInt(),200);
    QVERIFY(QFileInfo::exists(fixture.path() + "/unrelated/not-in-snapshot"));
    QVERIFY(panel.findChild<QLabel *>("diskDetails")->text().startsWith(fixture.path() + "\n"));
  }
  void keyboardBatchDeletionPreservesExpandedRowsAndScroll() {
    const auto profile = QDir(QFileInfo(QStringLiteral(__FILE__)).absolutePath()).absoluteFilePath("../../..");
    qputenv("XETAL_HYPR_ROOT",profile.toUtf8());
    QTemporaryDir fixture;
    QVERIFY(fixture.isValid());
    for (int i=0; i<45; ++i) {
      const auto path=fixture.path()+QString("/library/release-%1/nested/file").arg(i,2,10,QChar('0'));
      QVERIFY(QDir().mkpath(QFileInfo(path).absolutePath()));
      QFile file(path); QVERIFY(file.open(QIODevice::WriteOnly)); QCOMPARE(file.write(QByteArray(9000,'x')),qint64(9000));
    }
    DiskVisualizer panel([]{ return false; });
    panel.resize(1220,650); panel.show(); panel.activateWindow();
    QSignalSpy ready(&panel,&DiskVisualizer::viewReady);
    panel.scanFixture(fixture.path());
    QTRY_VERIFY_WITH_TIMEOUT(ready.count()>0,10000);
    auto *tree=panel.findChild<QTreeWidget *>("diskTree"); QVERIFY(tree);
    auto findItem=[&](const QString &relative) -> QTreeWidgetItem * {
      for (QTreeWidgetItemIterator it(tree); *it; ++it)
        if ((*it)->data(0,Qt::UserRole).toJsonObject()["path"]==fixture.path()+"/"+relative) return *it;
      return nullptr;
    };
    QTRY_VERIFY(findItem("library"));
    auto *library=findItem("library"); library->setExpanded(true);
    QTRY_VERIFY(findItem("library/release-44"));
    auto *kept=findItem("library/release-19"); kept->setExpanded(true);
    QTRY_VERIFY(findItem("library/release-19/nested"));
    auto *nested=findItem("library/release-19/nested"); nested->setExpanded(true);
    QTRY_VERIFY(nested->childCount()>0 && nested->child(0)->text(0)=="Files");
    auto *collapsed=findItem("library/release-18"); QVERIFY(!collapsed->isExpanded());
    auto *first=findItem("library/release-20");
    tree->scrollToItem(first,QAbstractItemView::PositionAtCenter);
    auto click=[&](const QString &name,Qt::KeyboardModifiers modifiers) {
      auto *item=findItem("library/"+name); QVERIFY(item);
      QTest::mouseClick(tree->viewport(),Qt::LeftButton,modifiers,tree->visualItemRect(item).center());
    };
    click("release-20",Qt::NoModifier);
    click("release-22",Qt::ShiftModifier);
    QCOMPARE(tree->selectedItems().size(),3);
    click("release-25",Qt::ControlModifier);
    QCOMPARE(tree->selectedItems().size(),4);
    click("release-25",Qt::ControlModifier);
    QCOMPARE(tree->selectedItems().size(),3);
    click("release-25",Qt::ControlModifier);
    QCOMPARE(tree->selectedItems().size(),4);
    QVERIFY(panel.findChild<QLabel *>("diskDetails")->text().startsWith("4 items selected"));
    QSignalSpy resets(tree->model(),&QAbstractItemModel::modelReset);
    const int scroll=tree->verticalScrollBar()->value(); QVERIFY(scroll>0);
    const auto beforeMap=panel.findChild<QWidget *>("diskTreemap")->grab().toImage();
    auto confirm=[&](bool accept,Qt::KeyboardModifiers modifiers) {
      bool answered=false; QTimer timer;
      connect(&timer,&QTimer::timeout,&panel,[&] {
        auto *box=qobject_cast<QMessageBox *>(QApplication::activeModalWidget()); if (!box) return;
        QCOMPARE(box->windowTitle(),QString("Delete permanently"));
        QVERIFY(box->text().contains("4 selected item(s)"));
        QCOMPARE(box->defaultButton(),box->button(QMessageBox::Cancel));
        for (auto *button : box->buttons()) if (box->buttonRole(button)==(accept ? QMessageBox::DestructiveRole : QMessageBox::RejectRole)) {
          timer.stop(); answered=true; button->click(); break;
        }
      });
      panel.activateWindow(); tree->setFocus();
      QTRY_VERIFY(tree->hasFocus());
      timer.start(10); QTest::keyClick(tree,Qt::Key_Delete,modifiers);
      QTRY_VERIFY_WITH_TIMEOUT(answered,5000);
    };
    confirm(false,Qt::NoModifier);
    QCOMPARE(tree->selectedItems().size(),4);
    QVERIFY(QFileInfo::exists(fixture.path()+"/library/release-20/nested/file"));
    const int before=ready.count();
    confirm(true,Qt::ShiftModifier);
    QTRY_VERIFY_WITH_TIMEOUT(ready.count()>before,5000);
    QCOMPARE(resets.count(),0);
    QCOMPARE(findItem("library"),library);
    QCOMPARE(findItem("library/release-19"),kept);
    QCOMPARE(findItem("library/release-19/nested"),nested);
    QVERIFY(library->isExpanded()); QVERIFY(kept->isExpanded()); QVERIFY(nested->isExpanded());
    QVERIFY(!collapsed->isExpanded());
    QCOMPARE(tree->verticalScrollBar()->value(),scroll);
    for (int number : {20,21,22,25}) {
      const auto name=QString("library/release-%1").arg(number);
      QVERIFY(!findItem(name)); QVERIFY(!QFileInfo::exists(fixture.path()+"/"+name));
    }
    QVERIFY(QFileInfo::exists(fixture.path()+"/library/release-23/nested/file"));
    QCOMPARE(library->data(0,Qt::UserRole).toJsonObject()["files"].toInt(),41);
    QCOMPARE(tree->topLevelItem(0)->data(0,Qt::UserRole).toJsonObject()["size"].toInt(),41*9000);
    QTest::qWait(220);
    QVERIFY(panel.findChild<QWidget *>("diskTreemap")->grab().toImage()!=beforeMap);
    // Delete belongs to the views; editing the scan path must not delete files.
    auto *path=panel.findChild<QLineEdit *>("diskFolder"); path->setFocus(); path->setText("abc"); path->setCursorPosition(0);
    QTest::keyClick(path,Qt::Key_Delete); QCOMPARE(path->text(),QString("bc"));
    QVERIFY(!QApplication::activeModalWidget());
  }
  void mapSelectionAndContextMenuKeepTheBatch() {
    const auto profile=QDir(QFileInfo(QStringLiteral(__FILE__)).absolutePath()).absoluteFilePath("../../..");
    qputenv("XETAL_HYPR_ROOT",profile.toUtf8());
    QTemporaryDir fixture; QVERIFY(fixture.isValid());
    for (const auto &name : {"one","two","three"}) {
      QVERIFY(QDir().mkpath(fixture.path()+"/"+name));
      QFile file(fixture.path()+"/"+name+"/file"); QVERIFY(file.open(QIODevice::WriteOnly));
      QCOMPARE(file.write(QByteArray(9000,'x')),qint64(9000));
    }
    DiskVisualizer panel([]{ return false; }); panel.resize(1220,650); panel.show(); panel.activateWindow();
    QSignalSpy ready(&panel,&DiskVisualizer::viewReady); panel.scanFixture(fixture.path());
    QTRY_VERIFY_WITH_TIMEOUT(ready.count()>0,10000);
    auto *tree=panel.findChild<QTreeWidget *>("diskTree"); QVERIFY(tree);
    auto *map=panel.findChild<QWidget *>("diskTreemap"); QVERIFY(map);
    auto *root=tree->topLevelItem(0); QTRY_COMPARE(root->childCount(),3);
    QVector<double> weights;
    for (int i=0; i<3; ++i) weights.append(root->child(i)->data(0,Qt::UserRole).toJsonObject()["allocated"].toDouble());
    const auto rects=DiskLayout::rectangles(weights,QRectF(map->rect()).adjusted(8,8,-8,-8));
    auto point=[&](int i) { return QPoint(int(rects[i].center().x()),int(rects[i].top()+12)); };
    QTest::mouseClick(map,Qt::LeftButton,Qt::NoModifier,point(0));
    QTest::mouseClick(map,Qt::LeftButton,Qt::ShiftModifier,point(2));
    QCOMPARE(tree->selectedItems().size(),3);
    QTest::mouseClick(map,Qt::LeftButton,Qt::ControlModifier,point(1));
    QCOMPARE(tree->selectedItems().size(),2);
    QStringList deleted;
    for (auto *item : tree->selectedItems()) deleted << item->data(0,Qt::UserRole).toJsonObject()["path"].toString();
    const auto kept=root->child(1)->data(0,Qt::UserRole).toJsonObject()["path"].toString();
    bool sawMenu=false, confirmed=false;
    QTimer timer;
    connect(&timer,&QTimer::timeout,&panel,[&] {
      if (auto *menu=qobject_cast<QMenu *>(QApplication::activePopupWidget())) {
        sawMenu=true;
        QCOMPARE(tree->selectedItems().size(),2);
        for (auto *action : menu->actions()) if (action->text()=="Delete permanently…") {
          QVERIFY(action->isEnabled()); menu->close(); action->trigger(); return;
        }
      }
      if (auto *box=qobject_cast<QMessageBox *>(QApplication::activeModalWidget())) {
        QCOMPARE(box->windowTitle(),QString("Delete permanently"));
        QVERIFY(box->text().contains("2 selected item(s)"));
        timer.stop(); confirmed=true;
        for (auto *button : box->buttons()) if (box->buttonRole(button)==QMessageBox::DestructiveRole) { button->click(); break; }
      }
    });
    const int before=ready.count(); timer.start(10);
    QTest::mouseClick(map,Qt::RightButton,Qt::NoModifier,point(0));
    QTRY_VERIFY_WITH_TIMEOUT(confirmed,5000); QVERIFY(sawMenu);
    QTRY_VERIFY_WITH_TIMEOUT(ready.count()>before,5000);
    for (const auto &path : deleted) QVERIFY(!QFileInfo::exists(path));
    QVERIFY(QFileInfo::exists(kept+"/file"));
    QCOMPARE(root->childCount(),1); QCOMPARE(root->child(0)->data(0,Qt::UserRole).toJsonObject()["path"].toString(),kept);
  }
};
QTEST_MAIN(DiskVisualizerTests)
#include "disk_visualizer_tests.moc"
