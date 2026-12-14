#include "window.h"
#include "picker.h"
#include "drive_properties.h"
#include <KDirLister>
#include <QtTest>

class NavigationTests : public QObject {
  Q_OBJECT
  QTemporaryDir temporary;
  QUrl folder(const QString &name) {
    const auto path = temporary.path() + '/' + name;
    QDir().mkpath(path);
    return QUrl::fromLocalFile(path);
  }
  static QUrl file(const QUrl &base, int number) {
    return QUrl::fromLocalFile(base.toLocalFile() + QString("/File %1.txt").arg(number, 3, 10, QChar('0')));
  }
  static void listed(Browser *tab, int first = 0, int count = 200, bool complete = true) {
    // Feed the real KDirModel through KDirLister's public asynchronous signals.
    // No worker, user files, mounts or desktop D-Bus services are involved.
    tab->model->dirLister()->stop();
    KFileItemList items;
    for (int i = first; i < first + count; ++i)
      items << KFileItem(file(tab->location(), i), "text/plain", S_IFREG);
    emit tab->model->dirLister()->itemsAdded(tab->location(), items);
    if (complete) emit tab->model->dirLister()->listingDirCompleted(tab->location());
  }
  static void select(Browser *tab, const QList<QUrl> &urls) {
    tab->view()->clearSelection();
    for (const auto &url : urls) {
      const auto index = tab->proxy->mapFromSource(tab->model->indexForUrl(url));
      QVERIFY(index.isValid());
      tab->view()->selectionModel()->select(index, QItemSelectionModel::Select | QItemSelectionModel::Rows);
      tab->view()->selectionModel()->setCurrentIndex(index, QItemSelectionModel::NoUpdate);
    }
  }
  static QMenu *tabMenuAt(QTabBar *bar, const QPoint &point) {
    QContextMenuEvent event(QContextMenuEvent::Mouse, point, bar->mapToGlobal(point));
    QApplication::sendEvent(bar, &event);
    return qobject_cast<QMenu *>(QApplication::activePopupWidget());
  }
  static QMenu *rightClickTab(QTabWidget *tabs, QWidget *tab) {
    auto *bar = tabs->tabBar();
    const auto point = bar->tabRect(tabs->indexOf(tab)).center();
    QTest::mouseClick(bar, Qt::RightButton, Qt::NoModifier, point);
    return tabMenuAt(bar, point);
  }
  static void choose(QMenu *menu, QAction *action) {
    QTest::mouseClick(menu, Qt::LeftButton, Qt::NoModifier, menu->actionGeometry(action).center());
  }
private slots:
  void initTestCase() {
    QVERIFY(temporary.isValid());
    qApp->setQuitOnLastWindowClosed(false);
    qApp->setDesktopFileName("xetal-files");
  }
  void historyKeepsVisitsAndDropsOnlyTheForwardBranch() {
    PathBar bar;
    const auto a = folder("history-a"), b = folder("history-b"), c = folder("history-c");
    bar.setLocationUrl(a); bar.setVisitState({{"y", 123}, {"filter", "*.jpg"}});
    bar.setLocationUrl(b); bar.setVisitState({{"y", 456}});
    QVERIFY(bar.goBack()); QCOMPARE(bar.visitState().value("y").toInt(), 123);
    PathBar restored;
    restored.restoreSession(bar.session());
    QCOMPARE(restored.locationUrl(), a); QVERIFY(restored.goForward());
    QCOMPARE(restored.locationUrl(), b); QCOMPARE(restored.visitState().value("y").toInt(), 456);
    bar.setLocationUrl(c); QVERIFY(!bar.goForward());
    QVERIFY(bar.goBack()); QCOMPARE(bar.locationUrl(), a);
    QCOMPARE(bar.visitState().value("filter").toString(), QString("*.jpg"));
    for (int i = 0; i < 140; ++i) bar.setLocationUrl(QUrl("computer:/?visit=" + QString::number(i)));
    QCOMPARE(bar.historySize(), 100);
    restored.restoreSession(bar.session()); QCOMPARE(restored.historySize(), 100);
    const auto before = restored.session();
    restored.restoreSession({{"urls", QVariantList{a}}, {"visits", QVariantList{}}, {"position", -1}});
    QCOMPARE(restored.session(), before);
  }
  void folderViewsStaySeparate() {
    const auto a = QUrl::fromLocalFile(temporary.path() + "/a");
    const auto b = QUrl::fromLocalFile(temporary.path() + "/b");
    Fusion::Preferences prefs(temporary.path() + "/folder-views.ini");
    prefs.settings.setValue("view", 2);
    prefs.settings.setValue("preview", true);
    prefs.setFolderView(a, {{"view", 4}, {"preview", false}});
    QCOMPARE(prefs.folderView(a).value("view").toInt(), 4);
    QCOMPARE(prefs.folderView(QUrl(a.toString() + "/")).value("view").toInt(), 4);
    QCOMPARE(prefs.folderView(b).value("view").toInt(), 2);
    QVERIFY(prefs.folderView(b).value("preview").toBool());
    QCOMPARE(prefs.settings.value("view").toInt(), 2);
    prefs.folderViewScope = "picker/example/folderViews";
    QCOMPARE(prefs.folderView(a).value("view").toInt(), 2);
    prefs.setFolderView(a, {{"view", 3}});
    prefs.folderViewScope = "folderViews";
    QCOMPARE(prefs.folderView(a).value("view").toInt(), 4);
    prefs.setFolderView(QUrl("sftp://alice:secret@host/path/"), {{"view", 1}});
    QCOMPARE(prefs.folderView(QUrl("sftp://alice:changed@host/path")).value("view").toInt(), 1);
    for (const auto &key : prefs.settings.allKeys()) QVERIFY(!key.contains("secret") && !key.contains("alice"));
  }
  void networkRedirectReplacesVisitAndPreservesForwardHistory() {
    class QuietDiscovery : public NetworkDiscovery { public: void start() override {} void stop() override {} } discovery;
    Fusion::Preferences prefs(temporary.path()+"/network-redirect.ini");
    Drives drives(nullptr,false); Browser tab(&prefs,&drives,nullptr,&discovery);
    const QUrl root("remote:/"), alias("remote:/smb-network"), server("smb://");
    tab.navigate(root); tab.model->dirLister()->stop();
    tab.navigate(alias); tab.model->dirLister()->stop();
    const auto count=tab.navigator->historySize();
    emit tab.model->dirLister()->redirection(alias,server);
    QCOMPARE(tab.location(),server);
    QCOMPARE(tab.navigator->historySize(),count);
    QVERIFY(tab.navigator->goBack()); tab.model->dirLister()->stop();
    QCOMPARE(tab.location(),root);
    // A late redirect from a cancelled listing must not take us away again.
    emit tab.model->dirLister()->redirection(alias,server);
    QCOMPARE(tab.location(),root);
    QVERIFY(tab.navigator->goForward()); tab.model->dirLister()->stop();
    QCOMPARE(tab.location(),server);
    QVERIFY(tab.navigator->goBack()); tab.model->dirLister()->stop();
    QCOMPARE(tab.location(),root);
  }
  void backAndForwardRestoreAfterTheWholeListing_data() {
    QTest::addColumn<int>("mode");
    for (int mode = 0; mode < 5; ++mode) QTest::newRow(qPrintable(QString::number(mode))) << mode;
  }
  void backAndForwardRestoreAfterTheWholeListing() {
    QFETCH(int, mode);
    Fusion::Preferences prefs(temporary.path() + "/navigation-" + QString::number(mode) + ".ini");
    prefs.settings.setValue("thumbnails", false);
    Drives drives(nullptr, false);
    Browser tab(&prefs, &drives);
    const auto a = folder("navigation-a"), b = folder("navigation-b");
    tab.resize(700, 500); tab.show(); tab.navigate(a); listed(&tab);
    tab.setView(mode); tab.filter->setText("File");
    const QList<QUrl> selection{file(a, 175), file(a, 177)};
    select(&tab, selection);
    QTRY_VERIFY(tab.view()->verticalScrollBar()->maximum() > 0 || tab.view()->horizontalScrollBar()->maximum() > 0);
    tab.view()->verticalScrollBar()->setValue(tab.view()->verticalScrollBar()->maximum() / 2);
    tab.view()->horizontalScrollBar()->setValue(tab.view()->horizontalScrollBar()->maximum() / 2);
    const auto scroll = tab.view()->verticalScrollBar()->value();
    const auto horizontal = tab.view()->horizontalScrollBar()->value();
    tab.beginSearch(); // Searching must not replace the underlying folder selection.
    tab.navigate(b); listed(&tab); tab.setView(4); select(&tab, {file(b, 22)});
    QVERIFY(tab.navigator->goBack()); listed(&tab, 0, 100, false);
    QCoreApplication::processEvents(); QVERIFY(tab.selectedUrls().isEmpty());
    listed(&tab, 100, 100);
    QTRY_COMPARE(tab.selectedUrls(), selection);
    QCOMPARE(tab.filter->text(), QString("File")); QCOMPARE(tab.viewMode, mode);
    QTRY_COMPARE(tab.view()->verticalScrollBar()->value(), scroll);
    QTRY_COMPARE(tab.view()->horizontalScrollBar()->value(), horizontal);
    QVERIFY(tab.navigator->goForward()); listed(&tab);
    QTRY_COMPARE(tab.selectedUrls(), QList<QUrl>{file(b, 22)});
    QCOMPARE(tab.viewMode, 4); QVERIFY(tab.filter->text().isEmpty());
    // A cached selection may reference files deleted since the last visit.
    QVERIFY(tab.navigator->goBack()); listed(&tab, 0, 176);
    QTRY_COMPARE(tab.selectedUrls(), QList<QUrl>{file(a, 175)});
  }
  void newerNavigationAndExplicitSelectionWin() {
    Fusion::Preferences prefs(temporary.path() + "/async.ini");
    prefs.settings.setValue("thumbnails", false);
    Drives drives(nullptr, false); Browser tab(&prefs, &drives);
    const auto a = folder("async-a"), b = folder("async-b");
    tab.navigate(a); listed(&tab); select(&tab, {file(a, 80)});
    tab.navigate(b); listed(&tab); select(&tab, {file(b, 50)});
    QVERIFY(tab.navigator->goBack()); tab.model->dirLister()->stop();
    QVERIFY(tab.navigator->goForward()); listed(&tab, 0, 40, false);
    emit tab.model->dirLister()->listingDirCompleted(a);
    QCoreApplication::processEvents(); QVERIFY(tab.selectedUrls().isEmpty());
    listed(&tab, 40, 160); QTRY_COMPARE(tab.selectedUrls(), QList<QUrl>{file(b, 50)});
    QVERIFY(tab.navigator->goBack()); listed(&tab, 0, 40, false);
    tab.selectUrl(file(a, 120)); // Show in folder must take priority over old state.
    listed(&tab, 40, 160); QTRY_COMPARE(tab.selectedUrls(), QList<QUrl>{file(a, 120)});
  }
  void viewColumnsSortAndPreviewPersistPerFolder() {
    const auto a = folder("views-a"), b = folder("views-b");
    const auto path = temporary.path() + "/views.ini";
    Fusion::Preferences prefs(path);
    prefs.settings.setValue("thumbnails", false);
    Drives drives(nullptr, false);
    {
      Browser tab(&prefs, &drives);
      tab.navigate(a); listed(&tab); tab.setView(4); tab.setPreview(false, 345);
      tab.setHidden(true); tab.setThumbnails(true);
      tab.details->setColumnHidden(KDirModel::Owner, false);
      tab.details->header()->resizeSection(KDirModel::Name, 417);
      tab.details->sortByColumn(KDirModel::Size, Qt::DescendingOrder);
      tab.navigate(b); listed(&tab);
      QCOMPARE(tab.viewMode, 2); QVERIFY(tab.previewVisible);
      QVERIFY(!tab.model->dirLister()->showHiddenFiles()); QVERIFY(!tab.thumbnailsVisible);
      QVERIFY(tab.details->isColumnHidden(KDirModel::Owner));
      tab.setView(3); tab.setPreview(true, 260);
      QVERIFY(tab.navigator->goBack()); listed(&tab);
      QCOMPARE(tab.viewMode, 4); QVERIFY(!tab.previewVisible); QCOMPARE(tab.previewWidth, 345);
      QVERIFY(tab.model->dirLister()->showHiddenFiles()); QVERIFY(tab.thumbnailsVisible);
      QVERIFY(!tab.details->isColumnHidden(KDirModel::Owner));
      QCOMPARE(tab.details->columnWidth(KDirModel::Name), 417);
      QCOMPARE(tab.proxy->sortColumn(), int(KDirModel::Size));
      QCOMPARE(tab.proxy->sortOrder(), Qt::DescendingOrder);
    }
    prefs.settings.sync();
    Fusion::Preferences reopened(path); Browser tab(&reopened, &drives);
    tab.navigate(a); listed(&tab);
    QCOMPARE(tab.viewMode, 4); QVERIFY(!tab.previewVisible); QCOMPARE(tab.previewWidth, 345);
    tab.navigate(b); listed(&tab); QCOMPARE(tab.viewMode, 3); QCOMPARE(tab.previewWidth, 260);
  }
  void reopenClosedTabWithKeyboardRestoresHistoryAndSelection() {
    const auto a = folder("closed-a"), b = folder("closed-b");
    FilesWindow window(Fusion::computerUrl(), false, temporary.path() + "/closed.ini");
    window.setAttribute(Qt::WA_DeleteOnClose, false); window.show();
    QTRY_VERIFY(window.isVisible()); window.activateWindow();
    window.openLocation(a, true); listed(window.browser());
    window.browser()->setView(4); select(window.browser(), {file(a, 85)});
    window.openLocation(b); listed(window.browser());
    QVERIFY(window.browser()->navigator->goBack()); listed(window.browser());
    QTRY_COMPARE(window.browser()->selectedUrls(), QList<QUrl>{file(a, 85)});
    const auto saved = window.browser()->session();
    window.runAction("closeTab");
    auto *tabs = window.findChild<QTabWidget *>("folderTabs"); QCOMPARE(tabs->count(), 1);
    window.browser()->setFocus();
    QTest::keyClick(&window, Qt::Key_T, Qt::ControlModifier | Qt::ShiftModifier);
    QTRY_COMPARE(tabs->count(), 2); listed(window.browser());
    QTRY_COMPARE(window.browser()->selectedUrls(), QList<QUrl>{file(a, 85)});
    QCOMPARE(window.browser()->navigator->session(), saved);
    QVERIFY(!window.findChild<QAction *>("reopenClosedTabAction")->isEnabled());
    QVERIFY(window.browser()->navigator->goForward()); QCOMPARE(window.browser()->location(), b);
    window.browser()->model->dirLister()->stop();
    window.close();
  }
  void newTabButtonFollowsTabs_data() {
    QTest::addColumn<bool>("rtl");
    QTest::newRow("left to right") << false;
    QTest::newRow("right to left") << true;
  }
  void newTabButtonFollowsTabs() {
    QFETCH(bool, rtl);
    const auto settings = temporary.path() + (rtl ? "/tab-strip-rtl.ini" : "/tab-strip.ini");
    FilesWindow window(folder("Pictures"), false, settings);
    window.setAttribute(Qt::WA_DeleteOnClose, false);
    window.setLayoutDirection(rtl ? Qt::RightToLeft : Qt::LeftToRight);
    window.resize(1440, 800);
    window.show();
    QTRY_VERIFY(window.isVisible());
    auto *tabs = window.findChild<QTabWidget *>("folderTabs");
    auto *bar = tabs->tabBar();
    auto *add = tabs->findChild<QToolButton *>("newTabButton");
    QVERIFY(add && add->isVisible());
    const auto besideLastTab = [&] {
      const QRect tab = bar->tabRect(tabs->count() - 1);
      const QRect last(bar->mapTo(tabs, tab.topLeft()), tab.size());
      const QRect button(add->mapTo(tabs, QPoint()), add->size());
      const int gap = rtl ? last.left() - button.right() - 1 : button.left() - last.right() - 1;
      return gap >= 0 && gap <= 8 && last.top() <= button.center().y()
          && button.center().y() <= last.bottom() && tabs->childAt(button.center()) == add;
    };
    QTRY_VERIFY(besideLastTab());
    QTest::mouseClick(add, Qt::LeftButton);
    QCOMPARE(tabs->count(), 2);
    QCOMPARE(window.browser()->location(), Fusion::computerUrl());
    QTRY_VERIFY(besideLastTab());
    const auto longFolder = folder("A longer name on the last folder tab");
    window.openLocation(longFolder);
    QTRY_VERIFY(besideLastTab());
    bar->moveTab(1, 0);
    window.runAction("closeTab");
    QCOMPARE(tabs->count(), 1);
    QTRY_VERIFY(besideLastTab());

    window.resize(760, 500);
    for (int i = 0; i < 7; ++i) window.openLocation(longFolder, true);
    QTRY_VERIFY(bar->sizeHint().width() > bar->width());
    const QPoint center = add->mapTo(tabs, add->rect().center());
    QCOMPARE(tabs->childAt(center), add);
    QVERIFY(!bar->geometry().contains(center));
    QTest::mouseClick(add, Qt::LeftButton);
    QCOMPARE(tabs->count(), 9);
    QCOMPARE(window.browser()->location(), Fusion::computerUrl());
    window.close();
  }
  void splitPanesKeepTheirOwnTreePreviewAndHistory() {
    FilesWindow window(Fusion::computerUrl(), false, temporary.path() + "/split-panes.ini");
    window.setAttribute(Qt::WA_DeleteOnClose, false);
    window.resize(1640, 890);
    window.show();
    QTRY_VERIFY(window.isVisible());
    window.activateWindow();
    QVERIFY(QTest::qWaitForWindowActive(&window));
    auto *left = window.browser();
    auto *split = window.findChild<QToolButton *>("splitViewButton");
    auto *details = window.findChild<QToolButton *>("detailsPaneButton");
    auto *divider = window.findChild<QSplitter *>("splitViewDivider");
    auto *toolbar = window.findChild<QToolBar *>("filesToolbar");
    QVERIFY(split && !split->icon().isNull() && split->isVisible());
    QCOMPARE(toolbar->actions().indexOf(split->defaultAction()) + 1, toolbar->actions().indexOf(details->defaultAction()));
    for (const auto &[button, shortcut] : QList<QPair<QString,QString>>{
             {"splitViewButton","F3"}, {"detailsPaneButton","Alt+P"}, {"newTabButton","Ctrl+T"},
             {"closeFolderTab","Ctrl+W"}, {"fileOptions","F10"}, {"viewMode","Ctrl+Alt+V"}})
      QVERIFY2(window.findChild<QToolButton *>(button)->toolTip().contains(shortcut), qPrintable(button));
    for (const auto &[label, key] : QList<QPair<QString,QString>>{
             {"Back","Alt+Left"}, {"Forward","Alt+Right"}, {"Up","Alt+Up"}, {"Refresh","F5"}, {"New folder","Ctrl+Shift+N"}}) {
      auto actions = toolbar->actions();
      auto action = std::find_if(actions.begin(), actions.end(), [&](QAction *a) { return a->text() == label; });
      QVERIFY(action != actions.end());
      QVERIFY(toolbar->widgetForAction(*action)->toolTip().contains(key));
    }

    window.drives->volumes = Drives::parse(R"({"blockdevices":[
      {"path":"/dev/split-a","type":"part","fstype":"ext4","label":"Left disk","size":10000},
      {"path":"/dev/split-b","type":"part","fstype":"ext4","label":"Right disk","size":20000}]})");
    emit window.drives->changed();
    left->findChild<DriveShelf *>()->selectDevice("/dev/split-a");
    QTest::keyClick(&window, Qt::Key_F3);
    auto *right = window.browser();
    QVERIFY(right != left && split->isChecked());
    QCOMPARE(right->location(), left->location());
    QCOMPARE(divider->count(), 2);
    QTRY_VERIFY(qAbs(divider->sizes()[0] - divider->sizes()[1]) < 12);
    for (int i = 0; i < 2; ++i) {
      QVERIFY(divider->widget(i)->findChild<QTreeWidget *>("places")->isVisible());
      QVERIFY(divider->widget(i)->findChild<QStackedWidget *>("previewStack")->isVisible());
    }
    QTRY_COMPARE(right->selectedVolume().device, QString("/dev/split-a"));
    const auto artifacts = qEnvironmentVariable("FUSION_FILES_ARTIFACTS");
    if (!artifacts.isEmpty()) QVERIFY(window.grab().save(artifacts + "/split-computer.png"));
    right->findChild<DriveShelf *>()->selectDevice("/dev/split-b");
    QCOMPARE(divider->widget(0)->findChild<QLabel *>("drivePreviewName")->text(), QString("Left disk"));
    QCOMPARE(divider->widget(1)->findChild<QLabel *>("drivePreviewName")->text(), QString("Right disk"));
    auto *rightDetails = divider->widget(1)->findChild<QToolButton *>("detailsPaneButton");
    QVERIFY(rightDetails && rightDetails != details);
    QTest::mouseClick(rightDetails, Qt::LeftButton);
    QVERIFY(!divider->widget(1)->findChild<QStackedWidget *>("previewStack")->isVisible());
    QVERIFY(divider->widget(0)->findChild<QStackedWidget *>("previewStack")->isVisible());
    QTest::keyClick(&window, Qt::Key_F6);
    QCOMPARE(window.browser(), left);
    QVERIFY(details->isChecked());
    const auto a = folder("split-left"), b = folder("split-right");
    window.openLocation(a);
    QTest::keyClick(&window, Qt::Key_F6);
    QCOMPARE(window.browser(), right);
    window.openLocation(b);
    QTest::mouseClick(left->view()->viewport(), Qt::LeftButton, Qt::NoModifier, QPoint(4,4));
    QTRY_COMPARE(window.browser(), left);
    QCOMPARE(left->location(), a);
    QCOMPARE(right->location(), b);
    QVERIFY(left->navigationRow->isVisible() && right->navigationRow->isVisible());
    QCOMPARE(window.windowTitle(), Fusion::title(a) + " — Fusion Files");
    // A delayed drive mount completes in the tab that initiated it.
    emit window.drives->browse(Fusion::computerUrl(), right);
    QCOMPARE(right->location(), Fusion::computerUrl());
    QCOMPARE(window.browser(), left);
    right->navigate(b);
    QTest::mouseClick(split, Qt::LeftButton);
    QCOMPARE(divider->count(), 1);
    QCOMPARE(window.browser(), left);
    auto *tabs = divider->widget(0)->findChild<QTabWidget *>("folderTabs");
    QCOMPARE(tabs->count(), 2);
    tabs->setCurrentWidget(right);
    QCOMPARE(window.browser()->location(), b);
    QVERIFY(right->navigator->goBack());
    QCOMPARE(right->location(), Fusion::computerUrl());
    window.close();
  }

  void splitToolbarsOperateOnTheirOwnFolders() {
    const auto original = folder("pane-tools"), child = folder("pane-tools/child"), other = folder("pane-other");
    FilesWindow window(original, false, temporary.path() + "/pane-tools.ini");
    window.setAttribute(Qt::WA_DeleteOnClose, false);
    window.resize(1600, 850);
    window.show();
    QTRY_VERIFY(window.isVisible());
    window.activateWindow();
    QVERIFY(QTest::qWaitForWindowActive(&window));
    auto *left = window.browser();
    auto *shared = window.findChild<QToolBar *>("filesToolbar");
    window.runAction("splitView");
    auto *right = window.browser();
    auto *divider = window.findChild<QSplitter *>("splitViewDivider");
    const auto bar = [&](int side) { return divider->widget(side)->findChild<QToolBar *>("filesToolbar"); };
    const auto button = [](QToolBar *toolbar, const QString &text) -> QToolButton * {
      for (auto *action : toolbar->actions())
        if (action->text() == text) return qobject_cast<QToolButton *>(toolbar->widgetForAction(action));
      return nullptr;
    };
    for (int side = 0; side < 2; ++side) {
      auto *tab = side ? right : left;
      QVERIFY(bar(side)->isVisible() && bar(side)->isAncestorOf(tab->navigationRow));
      for (const auto *name : {"Back", "Forward", "Up", "Refresh", "New folder", "Details"}) {
        auto *control = button(bar(side), name);
        QVERIFY2(control && control->isVisible(), name);
        QVERIFY(!button(shared, name));
      }
      QVERIFY(bar(side)->findChild<QToolButton *>("viewMode")->isVisible());
      QTRY_VERIFY(tab->navigator->editor()->isVisible() && tab->filter->isVisible());
    }
    for (const auto *name : {"splitViewButton", "fileOptions"}) {
      QCOMPARE(window.findChildren<QToolButton *>(name).size(), 1);
      QVERIFY(shared->findChild<QToolButton *>(name)->isVisible());
    }

    right->navigate(other);
    auto *editor = left->navigator->editor()->lineEdit();
    QTest::mouseClick(editor, Qt::LeftButton);
    editor->selectAll();
    QTest::keyClicks(editor, child.toLocalFile());
    QTest::keyClick(editor, Qt::Key_Return);
    QTRY_COMPARE(left->location(), child);
    QCOMPARE(right->location(), other);
    QTest::mouseClick(right->filter, Qt::LeftButton);
    QTest::keyClicks(right->filter, "receipt");
    QCOMPARE(window.browser(), right);
    QVERIFY(left->filter->text().isEmpty());
    QTest::mouseClick(button(bar(0), "Back"), Qt::LeftButton);
    QCOMPARE(left->location(), original);
    QCOMPARE(window.browser(), left);
    QVERIFY(divider->widget(0)->isAncestorOf(QApplication::focusWidget()));
    QVERIFY(button(bar(0), "Forward")->isEnabled() && !button(bar(1), "Forward")->isEnabled());
    QTest::mouseClick(button(bar(0), "Forward"), Qt::LeftButton);
    QCOMPARE(left->location(), child);
    QTest::mouseClick(button(bar(0), "Up"), Qt::LeftButton);
    QCOMPARE(left->location().adjusted(QUrl::StripTrailingSlash), original);
    left->notice->show();
    QTest::mouseClick(button(bar(0), "Refresh"), Qt::LeftButton);
    QVERIFY(left->notice->isHidden());
    auto *leftView = bar(0)->findChild<QAction *>("folderView4");
    auto *rightView = bar(1)->findChild<QAction *>("folderView3");
    QVERIFY(leftView && rightView);
    leftView->trigger();
    rightView->trigger();
    QCOMPARE(left->viewMode, 4);
    QCOMPARE(right->viewMode, 3);
    QVERIFY(leftView->isChecked() && rightView->isChecked());
    QTest::mouseClick(button(bar(0), "Details"), Qt::LeftButton);
    QVERIFY(!left->previewVisible && right->previewVisible);
    QTest::mouseClick(button(bar(1), "New folder"), Qt::LeftButton);
    auto *dialog = window.findChild<QInputDialog *>();
    QVERIFY(dialog);
    dialog->setTextValue("created-on-right");
    dialog->accept();
    QTRY_VERIFY(QFileInfo::exists(other.toLocalFile() + "/created-on-right"));
    QVERIFY(!QFileInfo::exists(original.toLocalFile() + "/created-on-right"));
    QCOMPARE(right->filter->text(), QString("receipt"));

    window.activateWindow();
    QVERIFY(QTest::qWaitForWindowActive(&window));
    QTest::mouseClick(right->filter, Qt::LeftButton);
    QTRY_VERIFY(right->filter->hasFocus());
    window.resize(760, 580);
    QTRY_COMPARE(window.width(), 760);
    for (int side = 0; side < 2; ++side) {
      auto *frame = divider->widget(side);
      auto *tab = side ? right : left;
      auto *fields = frame->findChild<QToolBar *>("paneAddressToolbar");
      QTRY_VERIFY(fields->isVisible() && fields->isAncestorOf(tab->navigationRow));
      for (QWidget *widget : QList<QWidget *>{tab->navigator->editor(), tab->filter, button(bar(side), "Details"),
                                             button(bar(side), "Refresh"), button(bar(side), "New folder")}) {
        const auto hit = [&] { return frame->childAt(widget->mapTo(frame, widget->rect().center())); };
        QTRY_VERIFY(widget->isVisible() && (hit() == widget || widget->isAncestorOf(hit())));
        QVERIFY(frame->rect().contains(QRect(widget->mapTo(frame, QPoint()), widget->size())));
      }
    }
    QTRY_VERIFY(right->filter->hasFocus());
    const auto artifacts = qEnvironmentVariable("FUSION_FILES_ARTIFACTS");
    if (!artifacts.isEmpty()) QVERIFY(window.grab().save(artifacts + "/narrow-folder-toolbars.png"));
    window.resize(1600, 850);
    QTRY_VERIFY(bar(0)->isAncestorOf(left->navigationRow) && bar(1)->isAncestorOf(right->navigationRow));
    QTRY_VERIFY(right->filter->hasFocus());
    window.runAction("splitView");
    QCOMPARE(divider->count(), 1);
    QCOMPARE(window.browser(), right);
    QTRY_VERIFY(shared->isAncestorOf(right->navigationRow) && right->filter->isVisible());
    QVERIFY(shared->findChild<QToolButton *>("detailsPaneButton")->isChecked());
    QCOMPARE(right->filter->text(), QString("receipt"));
  }

  void folderTabMenuMovesAndClosesTheClickedTab() {
    const auto start = folder("tab-menu-start"), next = folder("tab-menu-next");
    const auto other = folder("tab-menu-other");
    FilesWindow window(start, false, temporary.path() + "/tab-menu.ini");
    window.setAttribute(Qt::WA_DeleteOnClose, false);
    window.resize(1550, 800);
    window.show();
    QTRY_VERIFY(window.isVisible());
    window.activateWindow();
    QVERIFY(QTest::qWaitForWindowActive(&window));
    auto *divider = window.findChild<QSplitter *>("splitViewDivider");
    auto *left = divider->widget(0)->findChild<QTabWidget *>("folderTabs");
    auto *moving = window.browser();
    moving->navigate(next);
    moving->filter->setText("report");
    moving->beginSearch();
    moving->search->query->setText("quarterly");
    window.openLocation(other, true);
    auto *staying = window.browser();

    QVERIFY(!tabMenuAt(left->tabBar(), QPoint(-1, left->tabBar()->height() / 2)));
    auto *menu = rightClickTab(left, moving);
    QVERIFY(menu);
    QCOMPARE(left->currentWidget(), staying);
    QCOMPARE(menu->actions().size(), 4);
    QCOMPARE(menu->actions()[0]->text(), QString("Send to View 1"));
    QCOMPARE(menu->actions()[1]->text(), QString("Send to View 2"));
    QVERIFY(!menu->actions()[0]->isEnabled() && menu->actions()[1]->isEnabled());
    QVERIFY(menu->actions()[2]->isSeparator());
    QCOMPARE(menu->actions()[3]->text(), QString("Close tab"));
    choose(menu, menu->actions()[1]);
    QCOMPARE(divider->count(), 2);
    auto *right = divider->widget(1)->findChild<QTabWidget *>("folderTabs");
    QCOMPARE(left->count(), 1);
    QCOMPARE(right->count(), 1);
    QCOMPARE(left->currentWidget(), staying);
    QCOMPARE(right->currentWidget(), moving);
    QCOMPARE(divider->widget(0)->findChild<QStackedWidget *>("navigationHost")->currentWidget(), staying->navigationRow.data());
    QCOMPARE(divider->widget(1)->findChild<QStackedWidget *>("navigationHost")->currentWidget(), moving->navigationRow.data());
    QTRY_COMPARE(window.browser(), moving);
    QVERIFY(moving->searchActive());
    QCOMPARE(moving->search->query->text(), QString("quarterly"));
    QCOMPARE(moving->filter->text(), QString("report"));

    window.openLocation(Fusion::computerUrl(), true);
    auto *rightNeighbor = window.browser();
    menu = rightClickTab(right, moving);
    QVERIFY(menu && menu->actions()[0]->isEnabled() && !menu->actions()[1]->isEnabled());
    choose(menu, menu->actions()[0]);
    QTRY_COMPARE(window.browser(), moving);
    QCOMPARE(left->count(), 2);
    QCOMPARE(left->currentWidget(), moving);
    QCOMPARE(right->count(), 1);
    QCOMPARE(right->currentWidget(), rightNeighbor);
    QCOMPARE(divider->widget(0)->findChild<QStackedWidget *>("navigationHost")->currentWidget(), moving->navigationRow.data());
    QCOMPARE(divider->widget(1)->findChild<QStackedWidget *>("navigationHost")->currentWidget(), rightNeighbor->navigationRow.data());
    QVERIFY(moving->navigator->goBack());
    QCOMPARE(moving->location(), start);

    menu = rightClickTab(left, staying);
    QVERIFY(menu);
    choose(menu, menu->actions().last());
    QCOMPARE(left->count(), 1);
    QCOMPARE(left->currentWidget(), moving);
    QCOMPARE(right->currentWidget(), rightNeighbor);
    QCOMPARE(window.browser(), moving);
    window.runAction("reopenTab");
    QCOMPARE(left->count(), 2);
    QCOMPARE(window.browser()->location(), other);

    auto *reopened = window.browser();
    menu = rightClickTab(left, moving);
    QVERIFY(menu);
    QTest::keyClick(menu, Qt::Key_W, Qt::ControlModifier);
    QTRY_COMPARE(left->count(), 1);
    QCOMPARE(left->currentWidget(), reopened);
  }

  void folderTabMenuSendsTheOnlyTab() {
    FilesWindow window(folder("last-moving-tab"), false, temporary.path() + "/last-tab-menu.ini");
    window.setAttribute(Qt::WA_DeleteOnClose, false);
    window.show();
    QTRY_VERIFY(window.isVisible());
    window.activateWindow();
    QVERIFY(QTest::qWaitForWindowActive(&window));
    auto *divider = window.findChild<QSplitter *>("splitViewDivider");
    auto *left = divider->widget(0)->findChild<QTabWidget *>("folderTabs");
    auto *onlyTab = window.browser();
    auto *menu = rightClickTab(left, onlyTab);
    QVERIFY(menu);
    choose(menu, menu->actions()[1]);
    QCOMPARE(divider->count(), 2);
    QCOMPARE(left->count(), 1);
    QCOMPARE(static_cast<Browser *>(left->currentWidget())->location(), Fusion::computerUrl());
    auto *right = divider->widget(1)->findChild<QTabWidget *>("folderTabs");
    QCOMPARE(right->currentWidget(), onlyTab);
    menu = rightClickTab(left, left->currentWidget());
    QVERIFY(menu);
    choose(menu, menu->actions().last());
    QCOMPARE(divider->count(), 1);
    QCOMPARE(window.browser(), onlyTab);
  }

  void splitPreferencesFitTheWindowAndRestoreDetails() {
    const auto path = temporary.path() + "/split-layout.ini";
    FilesWindow window(Fusion::computerUrl(), false, path);
    window.setAttribute(Qt::WA_DeleteOnClose, false);
    window.resize(1600, 800);
    window.show();
    QTRY_VERIFY(window.isVisible());
    auto *divider = window.findChild<QSplitter *>("splitViewDivider");
    auto configure = [&](bool save) {
      bool visited = false;
      QTimer::singleShot(0, &window, [&] {
        auto *dialog = window.findChild<QDialog *>("filesConfiguration");
        if (!dialog) return;
        auto *tree = dialog->findChild<QCheckBox *>("configureSecondTree");
        auto *automatic = dialog->findChild<QCheckBox *>("configureAutoDetails");
        auto *startup = dialog->findChild<QCheckBox *>("configureStartSplit");
        if (tree && automatic && startup) {
          tree->setChecked(false);
          automatic->setChecked(true);
          startup->setChecked(true);
          visited = true;
        }
        if (save) dialog->accept(); else dialog->reject();
      });
      window.findChild<QAction *>("configureFiles")->trigger();
      QVERIFY(visited);
    };
    window.runAction("preview");
    window.runAction("splitView");
    for (int i = 0; i < 2; ++i) QVERIFY(!divider->widget(i)->findChild<QStackedWidget *>("previewStack")->isVisible());
    window.runAction("splitView");
    QCOMPARE(divider->count(), 1);
    QCOMPARE(window.findChild<QTabWidget *>("folderTabs")->count(), 1);
    window.runAction("preview");
    auto *left = window.browser();
    window.runAction("splitView");
    auto *right = window.browser();
    auto *leftPreview = divider->widget(0)->findChild<QStackedWidget *>("previewStack");
    auto *rightPreview = divider->widget(1)->findChild<QStackedWidget *>("previewStack");
    auto *rightTree = divider->widget(1)->findChild<QTreeWidget *>("places");
    configure(false);
    QVERIFY(rightTree->isVisible());
    window.resize(800, 650);
    QTRY_COMPARE(window.width(), 800);
    QVERIFY(leftPreview->isVisible() && rightPreview->isVisible());
    auto *display = right->findChild<QToolButton *>("computerDisplayMenu");
    QTRY_VERIFY(display->isVisible());
    emit display->menu()->aboutToShow();
    QVERIFY(display->menu()->actions().size() > 2);
    QVERIFY(display->menu()->actions().first()->isChecked());
    QTRY_VERIFY(window.findChild<QToolButton *>("windowClose")->isVisible());
    QTRY_VERIFY(window.findChild<QLabel *>("filesBrand")->isVisible());
    const auto artifacts = qEnvironmentVariable("FUSION_FILES_ARTIFACTS");
    if (!artifacts.isEmpty()) QVERIFY(window.grab().save(artifacts + "/split-narrow.png"));
    configure(true);
    QVERIFY(!rightTree->isVisible());
    QVERIFY(left->previewVisible && right->previewVisible);
    QTRY_VERIFY(!leftPreview->isVisible() && !rightPreview->isVisible());
    window.runAction("preview");
    QVERIFY(rightPreview->isVisible());
    window.resize(1600, 800);
    QTRY_VERIFY(leftPreview->isVisible() && rightPreview->isVisible());
    auto *tabs = divider->widget(1)->findChild<QTabWidget *>("folderTabs");
    QCOMPARE(tabs->count(), 1);
    window.runAction("closeTab");
    QCOMPARE(divider->count(), 1);
    QCOMPARE(window.browser(), left);
    window.runAction("reopenTab");
    QCOMPARE(divider->widget(0)->findChild<QTabWidget *>("folderTabs")->count(), 2);
    window.runAction("splitView");
    QVERIFY(!divider->widget(1)->findChild<QTreeWidget *>("places")->isVisible());
    window.close();
    FilesWindow reopened(Fusion::computerUrl(), false, path);
    reopened.setAttribute(Qt::WA_DeleteOnClose, false);
    reopened.resize(760, 520);
    reopened.show();
    QTRY_VERIFY(reopened.isVisible());
    auto *sides = reopened.findChild<QSplitter *>("splitViewDivider");
    QCOMPARE(sides->count(), 2);
    QTRY_COMPARE(reopened.width(), 760);
    QVERIFY(!sides->widget(1)->findChild<QTreeWidget *>("places")->isVisible());
    QVERIFY(!sides->widget(1)->findChild<QStackedWidget *>("previewStack")->isVisible());
    reopened.close();
    PickerWindow picker({{"method", "OpenFile"}, {"app_id", "split.test"}}, path, false);
    picker.setAttribute(Qt::WA_DeleteOnClose, false);
    picker.show();
    QTRY_VERIFY(picker.isVisible());
    QVERIFY(!picker.findChild<QToolButton *>("splitViewButton")->isVisible());
    picker.runAction("splitView");
    QCOMPARE(picker.findChild<QSplitter *>("splitViewDivider")->count(), 1);
    auto *pickerTabs = picker.findChild<QTabWidget *>("folderTabs");
    QVERIFY(!tabMenuAt(pickerTabs->tabBar(), pickerTabs->tabBar()->tabRect(0).center()));
    picker.close();
  }

  void copyBetweenSplitPanes() {
    const auto source = folder("split-copy-from"), destination = folder("split-copy-to");
    const auto sourceUrl = file(source, 1);
    QFile original(sourceUrl.toLocalFile());
    QVERIFY(original.open(QIODevice::WriteOnly)); original.write("split view"); original.close();
    FilesWindow window(source, false, temporary.path()+"/split-copy.ini");
    window.setAttribute(Qt::WA_DeleteOnClose, false);
    window.show();
    QTRY_VERIFY(window.isVisible());
    window.activateWindow();
    QVERIFY(QTest::qWaitForWindowActive(&window));
    auto *left = window.browser();
    QTRY_VERIFY_WITH_TIMEOUT(left->model->indexForUrl(sourceUrl).isValid(), 10000);
    left->setView(4);
    left->filter->setText("File");
    left->selectUrl(sourceUrl);
    window.runAction("splitView");
    auto *right = window.browser();
    QTRY_COMPARE(right->selectedUrls(), QList<QUrl>{sourceUrl});
    QCOMPARE(right->filter->text(), QString("File"));
    QCOMPARE(right->viewMode, 4);
    window.openLocation(destination);
    left->view()->setFocus();
    QTRY_COMPARE(window.browser(), left);
    QTest::keyClick(left->view(), Qt::Key_C, Qt::ControlModifier);
    QCOMPARE(QApplication::clipboard()->mimeData()->urls(), QList<QUrl>{sourceUrl});
    QTest::keyClick(left->view(), Qt::Key_F6);
    QCOMPARE(window.browser(), right);
    QTest::keyClick(right->view(), Qt::Key_V, Qt::ControlModifier);
    QFile copy(file(destination, 1).toLocalFile());
    QTRY_VERIFY_WITH_TIMEOUT(copy.exists(), 15000);
    QVERIFY(copy.open(QIODevice::ReadOnly)); QCOMPARE(copy.readAll(), QByteArray("split view"));
    QVERIFY(original.exists());
    const auto second = file(source, 2);
    QFile dragged(second.toLocalFile());
    QVERIFY(dragged.open(QIODevice::WriteOnly)); dragged.write("dragged"); dragged.close();
    QMimeData mime;
    mime.setUrls({second});
    auto *target = right->view()->viewport();
    const QPoint point(target->width()/2, target->height()-8);
    QDragEnterEvent enter(point, Qt::CopyAction, &mime, Qt::LeftButton, Qt::ControlModifier);
    QApplication::sendEvent(target, &enter);
    QVERIFY(enter.isAccepted());
    QDropEvent drop(point, Qt::CopyAction, &mime, Qt::LeftButton, Qt::ControlModifier);
    QApplication::sendEvent(target, &drop);
    QVERIFY(drop.isAccepted());
    QTRY_VERIFY_WITH_TIMEOUT(QFileInfo::exists(file(destination, 2).toLocalFile()), 15000);
    QVERIFY(dragged.exists());
    window.close();
  }
  void folderPreviewFollowsTabsAndKeepsItsWidth() {
    const QUrl a("computer:/?preview=a"), b("computer:/?preview=b");
    FilesWindow window(a, false, temporary.path() + "/preview.ini");
    window.setAttribute(Qt::WA_DeleteOnClose, false); window.show();
    QTRY_VERIFY(window.isVisible());
    auto *pane = window.findChild<QStackedWidget *>("previewStack");
    auto *details = window.findChild<QToolButton *>("detailsPaneButton");
    QVERIFY(details && details->isVisible() && details->isChecked());
    QCOMPARE(details->toolButtonStyle(), Qt::ToolButtonTextBesideIcon);
    QVERIFY(!details->text().isEmpty() && !details->icon().isNull());
    auto *split = qobject_cast<QSplitter *>(pane->parentWidget());
    auto sizes = split->sizes(); sizes[2] = 340; split->setSizes(sizes);
    const auto width = pane->width(); QVERIFY(width > 270);
    QTest::mouseClick(details, Qt::LeftButton);
    QVERIFY(!pane->isVisible() && !details->isChecked());
    window.openLocation(b, true); QVERIFY(pane->isVisible());
    QVERIFY(details->isChecked());
    auto *tabs = window.findChild<QTabWidget *>("folderTabs"); tabs->setCurrentIndex(0);
    QVERIFY(!pane->isVisible() && !details->isChecked());
    window.activateWindow();
    QVERIFY(QTest::qWaitForWindowActive(&window));
    window.browser()->setFocus();
    QTest::keyClick(&window, Qt::Key_P, Qt::AltModifier);
    QTRY_VERIFY(pane->isVisible() && details->isChecked());
    QTRY_COMPARE(pane->width(), width); window.close();
  }
  void pickerViewDoesNotOverwriteFiles() {
    const auto url = folder("picker-view");
    const auto path = temporary.path() + "/picker.ini";
    Fusion::Preferences prefs(path);
    prefs.setFolderView(url, {{"view", 4}, {"preview", false}});
    prefs.settings.sync();
    const QJsonObject request{{"method", "OpenFile"}, {"app_id", "org.example.Test"},
                             {"current_folder", url.toLocalFile()}};
    {
      PickerWindow picker(request, path, false);
      picker.setAttribute(Qt::WA_DeleteOnClose, false);
      picker.browser()->model->dirLister()->stop();
      QCOMPARE(picker.browser()->viewMode, 2);
      picker.browser()->setView(3); picker.browser()->setPreview(true, 310);
      picker.close();
    }
    prefs.settings.sync();
    QCOMPARE(prefs.folderView(url).value("view").toInt(), 4);
    QVERIFY(!prefs.folderView(url).value("preview").toBool());
    PickerWindow reopened(request, path, false);
    reopened.setAttribute(Qt::WA_DeleteOnClose, false);
    reopened.browser()->model->dirLister()->stop();
    QCOMPARE(reopened.browser()->viewMode, 3); QCOMPARE(reopened.browser()->previewWidth, 310);
    reopened.close();
  }
  void computerPreviewFollowsDriveSelectionAndRefresh() {
    FilesWindow window(Fusion::computerUrl(), false, temporary.path() + "/drive-preview.ini");
    window.browser()->findChild<QToolButton *>("computerShelfView")->click();
    window.setAttribute(Qt::WA_DeleteOnClose, false);
    window.resize(1500, 920); window.show(); QTRY_VERIFY(window.isVisible());
    if (!window.browser()->previewVisible) window.runAction("preview");
    constexpr quint64 gib = 1024ULL * 1024 * 1024;
    Volume mounted;
    mounted.device = "/dev/fusion-root1"; mounted.driveDevice = "/dev/fusion-root";
    mounted.name = "HyperFusion"; mounted.mount = "/"; mounted.type = "part";
    mounted.filesystem = "ext4"; mounted.driveModel = "Samsung SSD 970 EVO Plus 2TB";
    mounted.transport = "nvme"; mounted.size = mounted.total = 100 * gib;
    mounted.available = 35 * gib; mounted.freeBytes = 40 * gib; mounted.spaceKnown = true;
    Volume unmounted = mounted;
    unmounted.device = unmounted.driveDevice = "/dev/fusion-usb";
    unmounted.name = "Backups <b> & photos"; unmounted.mount.clear(); unmounted.type = "disk";
    unmounted.filesystem = "exfat"; unmounted.driveModel = "USB DISK 3.0";
    unmounted.transport = "usb"; unmounted.removable = true; unmounted.size = 256 * gib;
    // Stale usage after an unmount must never appear as current space data.
    window.drives->volumes = {mounted, unmounted}; emit window.drives->changed();
    auto *shelf = window.browser()->findChild<DriveShelf *>();
    QSignalSpy operations(shelf, &DriveShelf::operationRequested);
    auto *stack = window.findChild<QStackedWidget *>("previewStack");
    auto *pane = window.findChild<DrivePreview *>();
    QVERIFY(pane); QCOMPARE(stack->currentWidget(), pane);
    auto value = [pane](const QString &key) { return pane->findChild<QLabel *>("drivePreview_" + key); };
    auto *heading = pane->findChild<QLabel *>("drivePreviewName");
    auto *empty = pane->findChild<QLabel *>("drivePreviewEmpty");
    auto *chart = pane->findChild<QWidget *>("storageChart");
    auto *hint = pane->findChild<QLabel *>("drivePreviewHint");
    QVERIFY(empty->isVisible());
    for (auto *card : shelf->findChildren<VolumeCard *>())
      if (card->volume().device == mounted.device) QTest::mouseClick(card, Qt::LeftButton);
    QTRY_COMPARE(heading->text(), mounted.name);
    QVERIFY(chart->isVisible()); QVERIFY(!empty->isVisible());
    QCOMPARE(value("used")->text(), QLocale().formattedDataSize(60 * gib));
    QCOMPARE(value("free")->text(), QLocale().formattedDataSize(35 * gib));
    QCOMPARE(value("reserved")->text(), QLocale().formattedDataSize(5 * gib));
    QCOMPARE(value("capacity")->text(), QLocale().formattedDataSize(100 * gib));
    QCOMPARE(value("location")->text(), QString("/"));
    QCOMPARE(value("transport")->text(), QString("NVMe"));
    auto *properties = pane->findChild<QPushButton *>("drivePreviewProperties");
    properties->click();
    auto *dialog = window.findChild<DriveProperties *>(); QVERIFY(dialog);
    QCOMPARE(dialog->findChild<QLabel *>("usedValue")->text(), value("used")->text());
    dialog->close();
    QTest::qWait(350);
    const auto artifacts = qEnvironmentVariable("FUSION_FILES_ARTIFACTS");
    if (!artifacts.isEmpty()) QVERIFY(window.grab().save(artifacts + "/preview-mounted.png"));
    window.drives->volumes[0].available = window.drives->volumes[0].freeBytes = 50 * gib;
    emit window.drives->changed();
    QCOMPARE(value("free")->text(), QLocale().formattedDataSize(50 * gib));
    QVERIFY(!value("reserved")->isVisible());
    // Keyboard selection uses the same notification as clicking a card.
    shelf->selectDevice(mounted.device, true);
    for (auto *card : shelf->findChildren<VolumeCard *>())
      if (card->volume().device == mounted.device) QTest::keyClick(card, Qt::Key_Right);
    QTRY_COMPARE(heading->text(), unmounted.name);
    QCOMPARE(heading->textFormat(), Qt::PlainText);
    QVERIFY(!chart->isVisible()); QVERIFY(!value("used")->isVisible());
    QCOMPARE(value("capacity")->text(), QLocale().formattedDataSize(256 * gib));
    QCOMPARE(value("model")->text(), unmounted.driveModel);
    QVERIFY(!value("location")->isVisible()); QVERIFY(hint->text().contains("Mount"));
    QTest::qWait(50);
    if (!artifacts.isEmpty()) QVERIFY(window.grab().save(artifacts + "/preview-unmounted.png"));
    window.runAction("preview"); shelf->selectDevice(mounted.device);
    window.runAction("preview"); QCOMPARE(heading->text(), mounted.name);
    // The active tab controls the preview; hidden This PC scans cannot replace file previews.
    window.openLocation(folder("preview-files"), true); window.browser()->model->dirLister()->stop();
    QCOMPARE(stack->currentWidget()->objectName(), QString("filePreview"));
    emit window.drives->changed();
    QCOMPARE(stack->currentWidget()->objectName(), QString("filePreview"));
    window.findChild<QTabWidget *>("folderTabs")->setCurrentIndex(0);
    QCOMPARE(stack->currentWidget(), pane); QCOMPARE(heading->text(), mounted.name);
    window.browser()->beginSearch();
    QCOMPARE(stack->currentWidget()->objectName(), QString("filePreview"));
    window.browser()->navigate(Fusion::computerUrl());
    shelf->selectDevice(mounted.device);
    window.drives->volumes.removeFirst(); emit window.drives->changed();
    QVERIFY(empty->isVisible()); QVERIFY(!properties->isVisible());
    QCOMPARE(operations.count(), 0);
    window.close();
  }
  void drivePreviewFitsNarrowPaneAndUnavailableVolumes() {
    DrivePreview pane; pane.resize(240, 560); pane.show();
    auto value = [&pane](const QString &key) { return pane.findChild<QLabel *>("drivePreview_" + key); };
    auto *chart = pane.findChild<QWidget *>("storageChart");
    auto *status = pane.findChild<QLabel *>("drivePreviewStatus");
    auto *hint = pane.findChild<QLabel *>("drivePreviewHint");
    Volume volume;
    volume.device = "/dev/" + QString(100, 'a'); volume.name = QString(120, 'b');
    volume.driveModel = QString(180, 'c'); volume.filesystem = "BitLocker";
    volume.size = 1024; pane.setVolume(volume);
    QVERIFY(status->text().contains("locked")); QVERIFY(hint->text().contains("Unlock"));
    QVERIFY(!chart->isVisible()); QCOMPARE(value("capacity")->text(), QLocale().formattedDataSize(1024));
    for (int width : {240, 270, 420}) {
      pane.resize(width, 260); QCoreApplication::processEvents();
      QCOMPARE(pane.width(), width);
      QCOMPARE(pane.horizontalScrollBar()->maximum(), 0);
      QVERIFY(pane.widget()->width() <= pane.viewport()->width());
      QVERIFY(pane.verticalScrollBar()->maximum() > 0);
    }
    volume.filesystem = "swap"; volume.name = "zram0"; pane.setVolume(volume);
    QCOMPARE(status->text(), QString("Swap")); QVERIFY(!hint->isVisible());
    volume.type = "rom"; volume.filesystem.clear(); volume.size = 0; pane.setVolume(volume);
    QVERIFY(status->text().contains("No media")); QVERIFY(!value("capacity")->isVisible());
    QVERIFY(hint->text().contains("disc"));
    volume.type = "wine-prefix"; volume.mount = "/home/player/prefix/drive_c";
    volume.name = "Games (C:)"; volume.total = 1000; pane.setVolume(volume);
    QCOMPARE(status->text(), QString("Wine / Proton prefix"));
    QVERIFY(!chart->isVisible()); QVERIFY(!value("capacity")->isVisible());
    QCOMPARE(value("location")->text(), volume.mount);
    QVERIFY(!value("model")->isVisible());
    volume.type = "part"; volume.total = 0; pane.setVolume(volume);
    QVERIFY(hint->text().contains("unavailable")); QVERIFY(!chart->isVisible());
  }
  void navigationSidebarKeepsItsSavedWidth() {
    const auto path = temporary.path() + "/sidebar.ini";
    int sidebarWidth = 0, previewWidth = 0;
    {
      FilesWindow window(Fusion::computerUrl(), false, path);
      window.setAttribute(Qt::WA_DeleteOnClose, false); window.show();
      QTRY_VERIFY(window.isVisible());
      auto *tree = window.findChild<QTreeWidget *>("places");
      auto *split = qobject_cast<QSplitter *>(tree->parentWidget());
      auto sizes = split->sizes(); sizes[0] = 275; sizes[2] = 335;
      split->setSizes(sizes); QTest::qWait(10);
      sidebarWidth = tree->width(); previewWidth = split->widget(2)->width();
      QVERIFY(sidebarWidth > 210); QVERIFY(previewWidth > 270);
      window.close();
    }
    FilesWindow reopened(Fusion::computerUrl(), false, path);
    reopened.setAttribute(Qt::WA_DeleteOnClose, false); reopened.show();
    QTRY_VERIFY(reopened.isVisible());
    auto *tree = reopened.findChild<QTreeWidget *>("places");
    QTRY_VERIFY(qAbs(tree->width() - sidebarWidth) <= 3);
    QTRY_VERIFY(qAbs(reopened.findChild<QStackedWidget *>("previewStack")->width() - previewWidth) <= 3);
    reopened.close();
  }
  void compactToolbarAndComputerCapture() {
    FilesWindow window(Fusion::computerUrl(), false, temporary.path() + "/layout.ini");
    window.browser()->findChild<QToolButton *>("computerShelfView")->click();
    window.setAttribute(Qt::WA_DeleteOnClose, false);
    if (window.browser()->previewVisible) window.runAction("preview");
    window.drives->volumes = Drives::parse(R"({"blockdevices":[
      {"path":"/dev/fusion-a","type":"disk","model":"Samsung SSD 970 EVO Plus 2TB","tran":"nvme","size":2000000000000,"children":[
        {"path":"/dev/fusion-a1","type":"part","fstype":"ext4","label":"HyperFusion","size":1998000000000,"mountpoints":["/"]},
        {"path":"/dev/fusion-a2","type":"part","fstype":"vfat","label":"FUSION_EFI","size":1024000000,"mountpoints":["/boot/efi"]},
        {"path":"/dev/fusion-a3","type":"part","parttype":"21686148-6449-6e6f-744e-656564454649","size":1000000}]},
      {"path":"/dev/fusion-b","type":"disk","model":"SATA SSD","tran":"sata","size":1000000000000,"children":[
        {"path":"/dev/fusion-b1","type":"part","fstype":"apfs","label":"Storage","size":999000000000},
        {"path":"/dev/fusion-b2","type":"part","fstype":"vfat","label":"EFI","size":200000000}]},
      {"path":"/dev/fusion-c","type":"disk","model":"Samsung SSD 970 EVO Plus 1TB","tran":"nvme","size":1000000000000,"fstype":"ntfs","label":"Windows_10_Guest_NVME"},
      {"path":"/dev/fusion-d","type":"disk","model":"SATA SSD","tran":"sata","size":1000000000000,"fstype":"ext4","label":"Projects"}
    ]})");
    for (auto &volume : window.drives->volumes) if (volume.mounted()) {
      volume.total = volume.size; volume.available = volume.size * .64; volume.spaceKnown = true;
    }
    emit window.drives->changed(); window.resize(1440, 850); window.show();
    // Allow the normal appearance helper and Qt layouts to finish.
    QTest::qWait(500);
    auto *toolbar = window.findChild<QToolBar *>("filesToolbar");
    auto *bar = window.findChild<QTabBar *>("folderTabBar");
    QVERIFY(toolbar->isAncestorOf(window.browser()->navigationRow));
    QVERIFY(bar->height() < 42);
    QVERIFY(window.browser()->mapTo(&window, QPoint()).y() < 100);
    auto *shelf = window.browser()->findChild<DriveShelf *>();
    for (auto *usage : shelf->findChildren<QProgressBar *>("volumeUsage"))
      if (usage->isVisible()) QVERIFY(usage->height() <= 6);
    const auto artifacts = qEnvironmentVariable("FUSION_FILES_ARTIFACTS");
    if (!artifacts.isEmpty()) QVERIFY(window.grab().save(artifacts + "/compact-computer.png"));
    window.activateWindow(); shelf->selectDevice("/dev/fusion-c", true);
    VolumeCard *focusedCard = nullptr;
    for (auto *card : shelf->findChildren<VolumeCard *>())
      if (card->volume().device == "/dev/fusion-c") focusedCard = card;
    QVERIFY(focusedCard);
    QTRY_VERIFY(focusedCard->findChild<QPushButton *>("mountVolume")->isVisible());
    if (!artifacts.isEmpty()) QVERIFY(window.grab().save(artifacts + "/shelf-mount.png"));
    shelf->findChild<QToolButton *>("computerListView")->click();
    QTRY_VERIFY(focusedCard->height() < 104);
    QTest::qWait(100);
    if (!artifacts.isEmpty()) QVERIFY(window.grab().save(artifacts + "/storage-list.png"));
    shelf->findChild<QToolButton *>("computerShelfView")->click();
    shelf->selectDevice({}); window.browser()->navigator->editor()->setFocus();
    window.resize(760, 500); QTest::qWait(100);
    QCOMPARE(window.width(), 760);
    QVERIFY(window.browser()->navigator->editor()->isVisible());
    QVERIFY(window.browser()->navigator->editor()->width() >= 160);
    const auto *address = window.browser()->navigationRow.data();
    const auto *editor = window.browser()->navigator->editor();
    const auto *filter = window.browser()->filter;
    const QRect editorRect(editor->mapTo(address, QPoint()), editor->size());
    const QRect filterRect(filter->mapTo(address, QPoint()), filter->size());
    QVERIFY(address->rect().contains(editorRect));
    QVERIFY(address->rect().contains(filterRect));
    QVERIFY(!editorRect.intersects(filterRect));
    QVERIFY(window.findChild<QToolButton *>("fileOptions")->isVisible());
    QVERIFY(window.findChild<QToolButton *>("detailsPaneButton")->isVisible());
    auto *controls = window.findChild<QWidget *>("windowControls");
    QVERIFY(controls->isVisible());
    QVERIFY(window.rect().contains(QRect(controls->mapTo(&window, QPoint()), controls->size())));
    if (!artifacts.isEmpty()) QVERIFY(window.grab().save(artifacts + "/compact-small.png"));
    auto *scroll = window.browser()->findChild<QScrollArea *>("computerDrivesScroll");
    QVERIFY(scroll->verticalScrollBar()->maximum() > 0);
    auto *row = shelf->findChildren<VolumeCard *>().last();
    shelf->selectDevice(row->volume().device);
    const auto device = window.browser()->selectedVolume().device;
    scroll->verticalScrollBar()->setValue(scroll->verticalScrollBar()->maximum() / 2);
    const auto position = scroll->verticalScrollBar()->value();
    window.openLocation(folder("after-computer")); window.browser()->model->dirLister()->stop();
    shelf->selectDevice({}); scroll->verticalScrollBar()->setValue(0);
    QVERIFY(window.browser()->navigator->goBack());
    QTRY_COMPARE(window.browser()->selectedVolume().device, device);
    QTRY_COMPARE(scroll->verticalScrollBar()->value(), position);
    window.close();
  }
  void filesThemePersistsCancelsAndFollowsDesktopMode() {
    if (qEnvironmentVariable("FUSION_FILES_ISOLATED") != "1")
      QSKIP("Requires an isolated profile so desktop changes stay inside the test.");
    const auto statePath = Fusion::root() + "/theme/state.json";
    QFile stateFile(statePath); QVERIFY(stateFile.open(QIODevice::ReadOnly));
    const auto originalState = stateFile.readAll(); stateFile.close();
    auto writeState = [&](const QByteArray &data) {
      QSaveFile file(statePath);
      return file.open(QIODevice::WriteOnly) && file.write(data) == data.size() && file.commit();
    };
    const auto restore = qScopeGuard([&] { writeState(originalState); });
    auto state = QJsonDocument::fromJson(originalState).object();
    state["design"] = "killerinstinct"; state["mode"] = "dark";
    QVERIFY(writeState(QJsonDocument(state).toJson()));
    const auto path = temporary.path() + "/appearance/settings.ini";
    FilesWindow window(Fusion::computerUrl(), false, path);
    window.setAttribute(Qt::WA_DeleteOnClose, false); window.show();
    if (window.browser()->previewVisible) window.runAction("preview");
    QTRY_COMPARE_WITH_TIMEOUT(window.property("fusionTheme").toString(), QString("killerinstinct"), 10000);
    const auto artifacts = qEnvironmentVariable("FUSION_FILES_ARTIFACTS");
    auto configure = [&](const QString &selection, bool save) {
      bool selected = false;
      QTimer::singleShot(0, &window, [&] {
        auto *dialog = window.findChild<QDialog *>("filesConfiguration");
        if (!dialog) return;
        auto *choice = dialog->findChild<QComboBox *>("configureTheme");
        if (choice && choice->isEnabled() && choice->findData(selection) >= 0) {
          choice->setCurrentIndex(choice->findData(selection)); selected = true;
        }
        if (selected && save && !artifacts.isEmpty()) dialog->grab().save(artifacts + "/files-settings.png");
        if (selected && save) dialog->accept(); else dialog->reject();
      });
      window.findChild<QAction *>("configureFiles")->trigger();
      return selected;
    };
    QVERIFY(configure("kitemple", false));
    QCOMPARE(window.preferences.settings.value("appearance/theme", "follow").toString(), QString("follow"));
    QCOMPARE(window.property("fusionTheme").toString(), QString("killerinstinct"));
    QVERIFY(configure("kitemple", true));
    QTRY_COMPARE_WITH_TIMEOUT(window.property("fusionTheme").toString(), QString("kitemple"), 10000);
    QCOMPARE(qApp->property("xetalThemeDesign").toString(), QString("kitemple"));
    QCOMPARE(qApp->property("xetalThemeIconTheme").toString(), QIcon::themeName());
    QSettings saved(path, QSettings::IniFormat);
    QCOMPARE(saved.value("appearance/theme").toString(), QString("kitemple"));
    stateFile.open(QIODevice::ReadOnly);
    QCOMPARE(QJsonDocument::fromJson(stateFile.readAll()).object(), state); stateFile.close();

    FilesWindow reopened(Fusion::computerUrl(), false, path);
    reopened.setAttribute(Qt::WA_DeleteOnClose, false); reopened.show();
    QTRY_COMPARE_WITH_TIMEOUT(reopened.property("fusionTheme").toString(), QString("kitemple"), 10000);
    PickerWindow picker({{"title", "Choose a folder"}, {"directory", true}}, path, false);
    picker.setAttribute(Qt::WA_DeleteOnClose, false); picker.show();
    QTRY_COMPARE_WITH_TIMEOUT(picker.property("fusionTheme").toString(), QString("kitemple"), 10000);

    state["design"] = "kifireice"; state["mode"] = "light";
    QVERIFY(writeState(QJsonDocument(state).toJson()));
    QFile palettes(Fusion::root() + "/theme/palettes.json"); QVERIFY(palettes.open(QIODevice::ReadOnly));
    const auto all = QJsonDocument::fromJson(palettes.readAll()).object();
    const auto jade = all["kitemple"].toObject()["light"].toObject();
    QTRY_COMPARE_WITH_TIMEOUT(qApp->palette().color(QPalette::Window), QColor(jade["Window"].toString()), 10000);
    QCOMPARE(window.property("fusionTheme").toString(), QString("kitemple"));
    QCOMPARE(reopened.property("fusionTheme").toString(), QString("kitemple"));
    QCOMPARE(picker.property("fusionTheme").toString(), QString("kitemple"));
    if (!artifacts.isEmpty()) QVERIFY(window.grab().save(artifacts + "/pinned-theme-light.png"));

    QVERIFY(configure("follow", true));
    QTRY_COMPARE_WITH_TIMEOUT(window.property("fusionTheme").toString(), QString("kifireice"), 10000);
    QTRY_COMPARE_WITH_TIMEOUT(reopened.property("fusionTheme").toString(), QString("kifireice"), 10000);
    QTRY_COMPARE_WITH_TIMEOUT(picker.property("fusionTheme").toString(), QString("kifireice"), 10000);
    QVERIFY(qApp->property("xetalThemeDesign").toString().isEmpty());
    QVERIFY(qApp->property("xetalThemeIconTheme").toString().isEmpty());
    window.close(); reopened.close(); picker.close();
  }
};
QTEST_MAIN(NavigationTests)
#include "navigation_tests.moc"
