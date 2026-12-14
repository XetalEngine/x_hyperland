#include "../language/translation.hpp"
#include "window.h"
#include "window_size.h"
#include "google_drive.h"
#include "icon_labels.h"
#include "appearance.h"
#include "properties.h"
#include "drive_properties.h"
#include <KDirLister>
#include "menu_icons.h"
#include "context_actions.h"
#include "new_items.h"
#include "transfers.h"
#include "drop_feedback.h"
#include "native_transfer.h"
#include "applications.h"
#include "removal.h"
#include "trash_animation.h"
#include "../theme/file_preview.hpp"
#include "../theme/window_chrome.hpp"
#include "../theme/about.hpp"
#include "../theme/icon_theme.hpp"
#include <KAbstractFileItemActionPlugin>
#include <KApplicationTrader>
#include <KFileItemActions>
#include <KFileItemListProperties>
#include <KIO/ApplicationLauncherJob>
#include <KIO/CopyJob>
#include <KIO/CommandLauncherJob>
#include <KIO/DeleteJob>
#include <KIO/FileUndoManager>
#include <KIO/JobUiDelegate>
#include <KIO/JobUiDelegateFactory>
#include <KIO/MkdirJob>
#include <KIO/OpenUrlJob>
#include <KIO/Paste>
#include <KIO/PasteJob>
#include <KIO/RenameFileDialog>
#include <KIO/RestoreJob>
#include <KJobWidgets>
#include <KPluginFactory>
#include <KPluginMetaData>
#include <KPropertiesDialog>
#include <KService>
#include <memory>
#if QT_VERSION >= QT_VERSION_CHECK(6, 12, 0)
#include <QAccessibilityHints>
#endif

namespace {
enum PlaceRole { UrlRole = Qt::UserRole, PinRole, VolumeRole, SectionRole, NetworkComputerRole };
class FolderTabs final : public QTabWidget {
protected:
  void initStyleOption(QStyleOptionTabWidgetFrame *option) const override {
    QTabWidget::initStyleOption(option);
    if (option->rightCornerWidgetSize.isEmpty()) return;
    // Give the corner layout the spare tab-strip width. Its leading button
    // follows the last tab, and Qt reserves room for it when the tabs scroll.
    const int spare = option->rect.width() - option->tabBarSize.width();
    option->rightCornerWidgetSize.setWidth(qMax(option->rightCornerWidgetSize.width(), spare));
  }
};

class PlacesTree : public QTreeWidget {
public:
  explicit PlacesTree(QWidget *parent = nullptr) : QTreeWidget(parent), slide(this) {
    feedback = new Fusion::DropTargetFeedback(this);
    setProperty("placeDragSource", QUuid::createUuid().toString());
    insertion = new QFrame(viewport());
    insertion->setObjectName("quickAccessInsertionLine");
    insertion->setAttribute(Qt::WA_TransparentForMouseEvents);
    insertion->hide();
    slide.setEasingCurve(QEasingCurve::OutCubic);
    slide.setStartValue(0.0);
    slide.setEndValue(1.0);
    connect(&slide, &QVariantAnimation::valueChanged, viewport(), qOverload<>(&QWidget::update));
    connect(&slide, &QVariantAnimation::finished, this, [this] {
      if (previewFrom < 0) resetPreview();
    });
    connect(verticalScrollBar(), &QScrollBar::valueChanged, &slide, [this] {
      if (previewFrom >= 0) showInsertion(lastPoint, previewFrom);
    });
    // The model also resets while the base widget destroys its children.
    const auto clear = [this] { resetPreview(); };
    connect(model(), &QAbstractItemModel::modelAboutToBeReset, &slide, clear);
    connect(model(), &QAbstractItemModel::rowsAboutToBeRemoved, &slide, clear);
    connect(this, &QTreeView::collapsed, &slide, clear);
  }
  std::function<void(const QUrl &)> pin;
  std::function<bool(int, int)> reorder;
  std::function<void(KJob *)> transfer;

protected:
  void drawRow(QPainter *painter, const QStyleOptionViewItem &option,
               const QModelIndex &index) const override {
    if (!ends.isEmpty() && index.data(PinRole).isValid()) return;
    // Qt paints the selected item background again in the indentation gutter.
    // Keep the themed highlight/marker inside the item, then draw the tree's
    // disclosure arrows separately over the unchanged sidebar background.
    const auto item = visualRect(index);
    painter->save();
    painter->setClipRect(item, Qt::IntersectClip);
    QTreeWidget::drawRow(painter, option, index);
    painter->restore();
    auto branches = option.rect;
    if (isRightToLeft()) branches.setLeft(item.right() + 1);
    else branches.setRight(item.left() - 1);
    if (!branches.isEmpty()) QTreeWidget::drawBranches(painter, branches, index);
  }
  void paintEvent(QPaintEvent *event) override {
    QTreeWidget::paintEvent(event);
    if (ends.isEmpty()) return;
    auto *group = quickAccess();
    if (!group || !group->isExpanded() || group->childCount() != ends.size()) return;
    QPainter painter(viewport());
    for (int i = 0; i < group->childCount(); ++i) {
      const auto index = indexFromItem(group->child(i));
      const auto frame = pose(i);
      const QRect rect = visualRect(index).translated(0, qRound(frame.offset));
      if (!rect.intersects(event->rect())) continue;
      painter.setOpacity(frame.opacity);
      drawPin(&painter, index, rect);
    }
  }
  void mousePressEvent(QMouseEvent *event) override {
    if (event->button() == Qt::LeftButton) pressPoint = event->position().toPoint();
    QTreeWidget::mousePressEvent(event);
  }
  void startDrag(Qt::DropActions) override {
    const auto *item = currentItem();
    if (!item || !item->data(0, PinRole).isValid())
      return;
    auto *mime = new QMimeData;
    mime->setUrls({QUrl(item->data(0, UrlRole).toString())});
    mime->setData("application/x-fusion-place",
                  QByteArray::number(item->data(0, PinRole).toInt()));
    mime->setData("application/x-fusion-place-source", property("placeDragSource").toByteArray());
    auto *drag = new QDrag(this);
    drag->setMimeData(mime);
    setDragTile(drag, item);
    drag->exec(Qt::MoveAction | Qt::CopyAction);
    clearInsertion();
    drag->deleteLater();
  }
  void dragEnterEvent(QDragEnterEvent *event) override {
    feedback->clear();
    clearInsertion();
    if (localPlace(event->mimeData())) {
      const int from = placeRow(event->mimeData());
      if (from < 0) { event->ignore(); return; }
      event->setDropAction(Qt::MoveAction); event->accept();
      showInsertion(event->position().toPoint(), from);
    } else if (event->mimeData()->hasFormat("application/x-fusion-place"))
      event->acceptProposedAction();
    else if (Fusion::acceptsFileDrop(event->mimeData())) {
      const auto action=Fusion::fileDropAction(event->mimeData(),event->modifiers(),event->possibleActions());
      if (action!=Qt::IgnoreAction) {
        if (dropFolder(event->position().toPoint()).isValid())
          feedback->present(indexAt(event->position().toPoint()),
              Fusion::fileDropOperation(event->mimeData(), event->modifiers(), event->possibleActions()));
        event->setDropAction(action);event->accept();
      }
    }
  }
  void dragMoveEvent(QDragMoveEvent *event) override {
    if (localPlace(event->mimeData())) {
      feedback->clear();
      const int from = placeRow(event->mimeData());
      if (from >= 0 && showInsertion(event->position().toPoint(), from)) {
        event->setDropAction(Qt::MoveAction); event->accept();
      } else { clearInsertion(); event->ignore(); }
    } else if (event->mimeData()->hasFormat("application/x-fusion-place")) {
      clearInsertion(); feedback->clear();
      event->setDropAction(Qt::CopyAction); event->accept();
    } else if (dropFolder(event->position().toPoint()).isValid()) {
      const auto action=Fusion::fileDropAction(event->mimeData(),event->modifiers(),event->possibleActions());
      if (action!=Qt::IgnoreAction) {
        feedback->present(indexAt(event->position().toPoint()),
            Fusion::fileDropOperation(event->mimeData(), event->modifiers(), event->possibleActions()));
        event->setDropAction(action);event->accept();
      } else { feedback->clear();event->ignore(); }
    } else if (pinArea(event->position().toPoint()) && event->mimeData()->hasUrls()) {
      feedback->clear();
      event->setDropAction(Qt::CopyAction);event->accept();
    } else { feedback->clear();event->ignore(); }
  }
  void dropEvent(QDropEvent *event) override {
    feedback->clear();
    if (localPlace(event->mimeData())) {
      const int from = placeRow(event->mimeData());
      const int slot = insertionSlot(event->position().toPoint());
      if (from < 0 || slot < 0) { clearInsertion(); event->ignore(); return; }
      const int to = slot > from ? slot - 1 : slot;
      if (from != to && reorder) {
        showInsertion(event->position().toPoint(), from);
        // The saved order becomes the new layout immediately. Rebase the
        // visible frame onto those slots so releasing mid-slide stays smooth.
        auto settled = currentPoses(ends.size());
        for (int i = 0; i < settled.size(); ++i) settled[i].offset -= ends[i].offset;
        if (!settled.isEmpty()) settled.move(from, to);
        resetPreview();
        if (!reorder(from, to)) { event->ignore(); return; }
        if (!settled.isEmpty() && quickAccess() && quickAccess()->isExpanded() &&
            quickAccess()->childCount() == settled.size())
          animateRows(settled, QList<RowPose>(settled.size()));
      } else clearInsertion();
      event->setDropAction(Qt::MoveAction); event->accept();
      return;
    }
    clearInsertion();
    const auto target=dropFolder(event->position().toPoint());
    if (target.isValid() && !event->mimeData()->hasFormat("application/x-fusion-place")) {
      const auto action=Fusion::fileDropAction(event->mimeData(),event->modifiers(),event->possibleActions());
      if (action==Qt::IgnoreAction) { event->ignore();return; }
      if (auto *job=Fusion::dropFiles(event,target,window(),viewport()->mapToGlobal(event->position().toPoint()))) {
        transfer(job);event->setDropAction(action);event->accept();
      } else event->ignore();
      return;
    }
    if (pinArea(event->position().toPoint()) || event->mimeData()->hasFormat("application/x-fusion-place")) {
      for (const auto &url : event->mimeData()->urls())
        if (url.isLocalFile() && QFileInfo(url.toLocalFile()).isDir())
          pin(url);
      event->setDropAction(Qt::CopyAction);event->accept();
    } else event->ignore();
  }
  void dragLeaveEvent(QDragLeaveEvent *event) override {
    clearInsertion(); feedback->clear(); QTreeWidget::dragLeaveEvent(event);
  }
  void resizeEvent(QResizeEvent *event) override {
    resetPreview(); QTreeWidget::resizeEvent(event);
  }
private:
  Fusion::DropTargetFeedback *feedback;
  QFrame *insertion;
  struct RowPose { qreal offset = 0, opacity = 1; };
  QList<RowPose> starts, ends;
  QVariantAnimation slide;
  int previewFrom = -1, previewTo = -1;
  QPoint pressPoint, lastPoint;

  int animationDuration() const {
#if QT_VERSION >= QT_VERSION_CHECK(6, 12, 0)
    if (qApp->styleHints()->accessibility()->motionPreference() == Qt::MotionPreference::ReducedMotion)
      return 0;
#endif
    return style()->styleHint(QStyle::SH_Widget_Animation_Duration, nullptr, this);
  }
  QColor dragAccent() const {
    QColor accent = qApp->property("fusionAccent").value<QColor>();
    return accent.isValid() ? accent : palette().color(QPalette::Highlight);
  }
  void setDragTile(QDrag *drag, const QTreeWidgetItem *item) const;
  void drawPin(QPainter *painter, const QModelIndex &index, const QRect &rect) const {
    QStyleOptionViewItem option;
    initViewItemOption(&option);
    option.rect = rect;
    option.viewItemPosition = QStyleOptionViewItem::OnlyOne;
    option.showDecorationSelected = true;
    option.state.setFlag(QStyle::State_Selected, selectionModel()->isSelected(index));
    option.state.setFlag(QStyle::State_HasFocus, hasFocus() && currentIndex() == index);
    painter->save();
    painter->setClipRect(rect, Qt::IntersectClip);
    itemDelegateForIndex(index)->paint(painter, option, index);
    painter->restore();
  }
  RowPose pose(int row) const {
    if (row >= ends.size()) return {};
    if (slide.state() != QAbstractAnimation::Running) return ends[row];
    const qreal t = slide.currentValue().toReal();
    return {starts[row].offset + t * (ends[row].offset - starts[row].offset),
            starts[row].opacity + t * (ends[row].opacity - starts[row].opacity)};
  }
  QList<RowPose> currentPoses(int count) const {
    QList<RowPose> result;
    result.reserve(count);
    for (int i = 0; i < count; ++i) result.append(pose(i));
    return result;
  }
  void animateRows(QList<RowPose> from, QList<RowPose> to) {
    slide.stop();
    starts = std::move(from);
    ends = std::move(to);
    const int duration = animationDuration();
    if (duration > 0 && isVisible()) {
      slide.setDuration(duration);
      slide.start();
    } else if (previewFrom < 0) resetPreview();
    viewport()->update();
  }
  void previewMove(QTreeWidgetItem *group, int from, int to) {
    if (from == previewFrom && to == previewTo) return;
    const QRect original = visualItemRect(group->child(from));
    const QRect target = visualItemRect(group->child(to));
    QList<RowPose> next(group->childCount());
    next[from].opacity = .4;
    next[from].offset = to < from ? target.top() - original.top() : target.bottom() - original.bottom();
    for (int i = from + 1; i <= to; ++i) next[i].offset = -original.height();
    for (int i = to; i < from; ++i) next[i].offset = original.height();
    previewFrom = from;
    previewTo = to;
    auto before = currentPoses(next.size());
    animateRows(std::move(before), std::move(next));
  }
  QTreeWidgetItem *quickAccess() const {
    for (int i = 0; i < topLevelItemCount(); ++i)
      if (topLevelItem(i)->data(0, SectionRole).toString() == "quickAccess") return topLevelItem(i);
    return nullptr;
  }
  bool localPlace(const QMimeData *mime) const {
    return mime->hasFormat("application/x-fusion-place") &&
           mime->data("application/x-fusion-place-source") == property("placeDragSource").toByteArray();
  }
  int placeRow(const QMimeData *mime) const {
    bool okay = false;
    const auto from = mime->data("application/x-fusion-place").toInt(&okay);
    const auto *group = quickAccess();
    if (!okay || !group || from < 0 || from >= group->childCount()) return -1;
    if (mime->hasUrls() && mime->urls().value(0) != group->child(from)->data(0, UrlRole).toUrl()) return -1;
    return from;
  }
  int insertionSlot(const QPoint &point) const {
    const auto *group = quickAccess();
    const auto *item = itemAt(point);
    if (!group || !item) return -1;
    if (item == group) return 0;
    if (item->parent() != group || !item->data(0, PinRole).isValid()) return -1;
    const auto bounds = visualItemRect(item);
    return item->data(0, PinRole).toInt() + (point.y() > bounds.center().y() ? 1 : 0);
  }
  bool showInsertion(const QPoint &point, int from) {
    lastPoint = point;
    const int slot = insertionSlot(point);
    auto *group = quickAccess();
    if (slot < 0 || !group || from >= group->childCount()) { clearInsertion(); return false; }
    QRect bounds;
    if (!group->isExpanded() || !group->childCount()) bounds = visualItemRect(group);
    else bounds = visualItemRect(group->child(qMin(slot, group->childCount() - 1)));
    const int y = (slot < group->childCount() && group->isExpanded()) ? bounds.top() : bounds.bottom()+1;
    if (group->isExpanded()) previewMove(group, from, slot > from ? slot - 1 : slot);
    QColor accent = dragAccent();
    accent = palette().color(QPalette::Base).lightness() < 128 ? accent.lighter(160) : accent.darker(130);
    insertion->setStyleSheet("background: " + accent.name() + "; border: none; border-radius: 1px;");
    insertion->setGeometry(bounds.left(), qBound(0, y-1, viewport()->height()-3), bounds.width()-3, 3);
    insertion->setProperty("insertionSlot", slot);
    insertion->setAccessibleName(slot < group->childCount() ? "Insert before " + group->child(slot)->text(0) : "Insert at end of Quick access");
    insertion->show(); insertion->raise();
    return true;
  }
  void clearInsertion() {
    insertion->hide(); insertion->setProperty("insertionSlot", -1); insertion->setAccessibleName({});
    if (previewFrom < 0) return;
    previewFrom = previewTo = -1;
    animateRows(currentPoses(ends.size()), QList<RowPose>(ends.size()));
  }
  void resetPreview() {
    previewFrom = previewTo = -1;
    slide.stop();
    starts.clear(); ends.clear();
    insertion->hide(); insertion->setProperty("insertionSlot", -1); insertion->setAccessibleName({});
    viewport()->update();
  }
  bool pinArea(const QPoint &point) const {
    const auto *item=itemAt(point);
    return !item || item->data(0,SectionRole).toString()=="quickAccess";
  }
  QUrl dropFolder(const QPoint &point) const {
    const auto *item=itemAt(point);
    if (!item) return {};
    const QUrl url(item->data(0,UrlRole).toString());
    if (url.isEmpty() || Fusion::isComputer(url) || url.scheme()=="trash" || url.scheme()=="network") return {};
    if (GoogleDrive::contains(url) && !GoogleDrive::instance()->isMounted(url)) return {};
    if (url.isLocalFile() && !QFileInfo(url.toLocalFile()).isDir()) return {};
    return url;
  }
};
void PlacesTree::setDragTile(QDrag *drag, const QTreeWidgetItem *item) const {
  const QRect row = visualItemRect(item);
  if (row.isEmpty()) return;
  constexpr int padding = 9;
  const qreal lift = animationDuration() > 0 ? 1.025 : 1.0;
  const qreal scale = viewport()->devicePixelRatioF();
  const QSizeF tile = QSizeF(row.size()) * lift;
  QPixmap image(qCeil((tile.width() + 2 * padding) * scale),
                qCeil((tile.height() + 2 * padding) * scale));
  image.setDevicePixelRatio(scale);
  image.fill(Qt::transparent);
  QPainter painter(&image);
  painter.setRenderHint(QPainter::Antialiasing);
  painter.translate(padding, padding - 1);
  painter.setPen(Qt::NoPen);
  painter.setBrush(QColor(0, 0, 0, 7));
  const QRectF face(QPointF(), tile);
  for (int blur = 7; blur > 0; --blur) {
    const qreal spread = blur / 2.0;
    painter.drawRoundedRect(face.adjusted(-spread, 2-spread, spread, 2+spread), 6+spread, 6+spread);
  }
  painter.scale(lift, lift);
  QPainterPath clip;
  clip.addRoundedRect(QRectF(QPointF(), row.size()), 6, 6);
  painter.setClipPath(clip);
  painter.fillPath(clip, viewport()->palette().brush(viewport()->backgroundRole()));
  auto accent = dragAccent();
  accent.setAlphaF(.14);
  painter.fillPath(clip, accent);
  drawPin(&painter, indexFromItem(item), QRect(QPoint(), row.size()));
  accent.setAlphaF(.85);
  painter.setBrush(Qt::NoBrush);
  painter.setPen(QPen(accent, 1));
  painter.drawRoundedRect(QRectF(QPointF(), row.size()).adjusted(.5, .5, -.5, -.5), 6, 6);
  painter.end();
  drag->setPixmap(image);
  const QPoint hotspot = pressPoint - row.topLeft();
  drag->setHotSpot(QPoint(padding, padding-1) + QPoint(qRound(qBound(0, hotspot.x(), row.width()-1) * lift),
                                                       qRound(qBound(0, hotspot.y(), row.height()-1) * lift)));
}
bool isTextEditing() {
  auto *focus = QApplication::focusWidget();
  return qobject_cast<QLineEdit *>(focus) || qobject_cast<QTextEdit *>(focus) ||
         qobject_cast<QPlainTextEdit *>(focus);
}
} // namespace
FilesWindow::FilesWindow(const QUrl &initial, bool scanDrives,
                         const QString &settingsPath, const QString &geometryKey)
    : preferences(settingsPath), geometryKey(geometryKey.isEmpty()
          ? (qApp->desktopFileName() == "xetal-files-external" ? "external/geometry" : "geometry")
          : geometryKey),
      splitterKey(this->geometryKey.startsWith("picker/")
          ? this->geometryKey.section('/', 0, -2)+"/splitter" : "splitter") {
  setObjectName("fusionFiles");
  if (this->geometryKey.startsWith("picker/"))
    preferences.folderViewScope = this->geometryKey.section('/', 0, -2) + "/folderViews";
  setAttribute(Qt::WA_DeleteOnClose);
  setWindowTitle(FusionI18n::text("Fusion Files"));
  setWindowIcon(Fusion::icon("fusion-computer"));
  resize(Fusion::BrowserSize::width, Fusion::BrowserSize::height);
  setMinimumSize(760, 450);
  // Ordinary launches follow tiling or the launcher's explicit Ctrl-click
  // rules. Restoring a Qt geometry blob here can request maximization before
  // those rules run. External folder requests remember only their own size;
  // placement and mode come from the compositor's first-map rule.
  if (this->geometryKey == "external/geometry") {
    const auto size = preferences.settings.value("external/size").toSize();
    if (size.isValid() && size.width() <= 32768 && size.height() <= 32768)
      resize(size.expandedTo(minimumSize()));
  } else if (this->geometryKey != "geometry" && preferences.settings.contains(this->geometryKey))
    restoreGeometry(preferences.settings.value(this->geometryKey).toByteArray());
  drives = new Drives(this, scanDrives);
  connect(drives, &Drives::populateFileMenu, this,
          &FilesWindow::addVolumeActions);
  auto *toolbar = addToolBar("Navigation");
  toolbar->setObjectName("filesToolbar");
  toolbar->setMovable(false);
  toolbar->setIconSize({18, 18});
  auto tool = [&](const QString &icon, const QString &label,
                  const std::function<void()> &call) {
    auto *a = toolbar->addAction(Fusion::icon(icon), label);
    a->setProperty("fusionIcon", icon);
    connect(a, &QAction::triggered, this, call);
    return a;
  };
  backAction =
      tool("go-previous", "Back", [this] { browser()->navigator->goBack(); });
  forwardAction =
      tool("go-next", "Forward", [this] { browser()->navigator->goForward(); });
  upAction = tool("go-up", "Up", [this] { browser()->navigator->goUp(); });
  tool("view-refresh", "Refresh", [this] { browser()->refresh(); });
  toolbar->addSeparator();
  auto *brand = new QLabel(FusionI18n::text("Fusion Files"));
  brand->setObjectName("filesBrand");
  QFont brandFont = font();
  brandFont.setPointSize(10);
  brandFont.setBold(true);
  brand->setFont(brandFont);
  toolbar->addWidget(brand)->setObjectName("filesBrandAction");
  addressHost = new QStackedWidget;
  addressHost->setObjectName("navigationHost");
  addressHost->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Preferred);
  toolbar->addWidget(addressHost);
  auto *empty = new QToolButton;
  empty->setObjectName("emptyTrashButton");
  empty->setToolButtonStyle(Qt::ToolButtonTextBesideIcon);
  empty->setText(FusionI18n::text("Empty Trash")); empty->setIcon(Fusion::icon("user-trash"));
  connect(empty, &QToolButton::clicked, this, [this] { Fusion::emptyTrash(this); });
  emptyTrashAction = toolbar->addWidget(empty);
  emptyTrashAction->setVisible(false);
  auto *folder =
      tool("folder-new", "New folder", [this] { runAction("newFolder"); });
  folder->setToolTip(FusionI18n::text("New folder · Ctrl+Shift+N"));
  views = new QToolButton;
  views->setObjectName("viewMode");
  views->setPopupMode(QToolButton::InstantPopup);
  views->setToolButtonStyle(Qt::ToolButtonIconOnly);
  views->setAccessibleName(FusionI18n::text("Folder view"));
  auto *viewMenu = new QMenu(views);viewMenu->setObjectName("folderViewMenu");views->setMenu(viewMenu);
  viewActions = new QActionGroup(this);viewActions->setExclusive(true);
  const QStringList viewNames{"Small icons", "Medium icons", "Large icons", "List", "Details"};
  for (int mode=0;mode<viewNames.size();++mode) {
    const QString icon = mode==4 ? "view-list-details" : mode==3 ? "view-list-icons" : "view-grid";
    auto *action=viewMenu->addAction(Fusion::icon(icon),FusionI18n::text(viewNames[mode]));
    action->setProperty("fusionIcon",icon);action->setObjectName("folderView"+QString::number(mode));
    action->setData(mode);action->setCheckable(true);viewActions->addAction(action);
  }
  toolbar->addWidget(views);
  previewAction = toolbar->addAction(Fusion::symbolicIcon("sidebar-show-right-symbolic"),
      FusionI18n::text("Details"), this, [this](bool visible) {
        if (browser()) browser()->setPreview(visible,
            previewStack->isVisible() ? previewStack->width() : -1);
        updateCurrent();
      });
  previewAction->setObjectName("previewPaneAction");
  previewAction->setCheckable(true);
  previewAction->setChecked(preferences.settings.value("preview", true).toBool());
  previewAction->setToolTip(FusionI18n::text("Show or hide the details pane") + " · Alt+P");
  auto *detailsButton = qobject_cast<QToolButton *>(toolbar->widgetForAction(previewAction));
  detailsButton->setObjectName("detailsPaneButton");
  detailsButton->setToolButtonStyle(Qt::ToolButtonTextBesideIcon);
  auto *menuButton = new QToolButton;
  menuButton->setProperty("fusionIcon", "application-menu");
  menuButton->setIcon(Fusion::icon("application-menu"));
  menuButton->setToolTip(FusionI18n::text("File manager options"));
  menuButton->setObjectName("fileOptions");
  menuButton->setPopupMode(QToolButton::InstantPopup);
  auto *menu = new QMenu(menuButton);
  menuButton->setMenu(menu);
  menu->setObjectName("fileOptionsMenu");
  toolbar->addWidget(menuButton);
  windowControlsSeparator = toolbar->addSeparator();
  windowControlsAction = toolbar->addWidget(new FusionChrome::Controls(this));
  updateWindowControls();
  menu->addAction(FusionI18n::text("New tab"), this, [this] { runAction("newTab"); })->setObjectName("newTab");
  reopenTabAction = menu->addAction(FusionI18n::text("Reopen closed tab\tCtrl+Shift+T"), this, [this] { runAction("reopenTab"); });
  reopenTabAction->setObjectName("reopenClosedTabAction");
  reopenTabAction->setEnabled(false);
  menu->addAction(FusionI18n::text("New window"), this, [this] { runAction("newWindow"); })->setObjectName("newWindow");
  menu->addAction(FusionI18n::text("Open location…"), this, [this] { browser()->editAddress(); });
  menu->addAction(FusionI18n::text("Search files…\tCtrl+F"), this, [this] { runAction("search"); });
  menu->addAction(FusionI18n::text("Filter this folder\tCtrl+Shift+F"), this, [this] { runAction("filter"); });
  menu->addAction(FusionI18n::text("Connect to server…"), this, [this] { runAction("connect"); });
  menu->addSeparator();
  hiddenAction = menu->addAction(FusionI18n::text("Show hidden files"));
  hiddenAction->setObjectName("hiddenFilesAction");
  hiddenAction->setCheckable(true);
  hiddenAction->setShortcuts({QKeySequence("Alt+."), QKeySequence("Ctrl+H")});
  addAction(hiddenAction);
  shortcuts["hidden"] = hiddenAction;
  hiddenAction->setChecked(
      preferences.settings.value("hidden", false).toBool());
  connect(hiddenAction, &QAction::toggled, this, [this](bool value) {
    if (browser()) browser()->setHidden(value);
  });
  menu->addAction(Fusion::icon("configure"), FusionI18n::text("Configure Fusion Files…"), this, &FilesWindow::configure)->setObjectName("configureFiles");
  undoAction = menu->addAction(FusionI18n::text("Undo"), this, [this] { runAction("undo"); });
  undoAction->setEnabled(false);
  menu->addSeparator();
  menu->addAction(FusionI18n::text("Keyboard shortcuts"), this, &FilesWindow::showShortcuts);
  menu->addAction(Fusion::icon("help-about"), FusionI18n::text("About Fusion Files…"), this, [this] {
    FusionAbout::show(this, Fusion::root(), "Fusion Files",
                      "Your files, drives and folders, at home in Hyper Fusion.");
  })->setObjectName("aboutApplicationAction");
  auto *body = new QWidget;
  body->setObjectName("filesBody");
  auto *layout = new QVBoxLayout(body);
  layout->setContentsMargins(0, 0, 0, 0);
  setCentralWidget(body);
  splitter = new QSplitter;
  splitter->setHandleWidth(6);
  layout->addWidget(splitter);
  auto *tree = new PlacesTree;
  places = tree;
  places->setObjectName("places");
  places->setHeaderHidden(true);
  places->setIndentation(17);
  places->setIconSize({21, 21});
  places->setMinimumWidth(165);
  places->setContextMenuPolicy(Qt::CustomContextMenu);
  places->setDragEnabled(true);
  places->setAcceptDrops(true);
  places->setDropIndicatorShown(true);
  splitter->addWidget(places);
  tree->pin = [this](const QUrl &url) { pin(url); };
  tree->transfer = [this](KJob *job) { track(job); };
  tree->reorder = [this](int from, int to) {
    preferences.settings.sync();
    auto list = preferences.places();
    // A second Files window may have edited the bookmarks during this drag.
    bool sameOrder = quickRoot->childCount() == list.size();
    for (int i = 0; sameOrder && i < list.size(); ++i)
      sameOrder = quickRoot->child(i)->data(0, UrlRole).toString() == list[i].value("url").toString();
    if (!sameOrder || from < 0 || to < 0 || from >= list.size() || to >= list.size()) {
      rebuildPlaces();
      return false;
    }
    list.move(from, to);
    preferences.setPlaces(list);
    rebuildPlaces();
    return true;
  };
  tabs = new FolderTabs;
  tabs->setObjectName("folderTabs");
  tabs->tabBar()->setObjectName("folderTabBar");
  // The shared theme supplies the tab borders. Qt's document frame draws a
  // second baseline at a different height beneath the corner (+) button.
  tabs->setDocumentMode(false);
  tabs->tabBar()->setDrawBase(false);
  tabs->tabBar()->setExpanding(false);
  tabs->setTabsClosable(true);
  tabs->setMovable(true);
  tabs->setTabBarAutoHide(false);
  splitter->addWidget(tabs);
  auto *tabCorner = new QWidget;
  auto *cornerLayout = new QHBoxLayout(tabCorner);
  cornerLayout->setContentsMargins(2, 0, 3, 0);
  cornerLayout->setSpacing(2);
  auto *newTab = new QToolButton;
  newTab->setObjectName("newTabButton");
  newTab->setText("+");
  newTab->setAccessibleName(FusionI18n::text("New tab"));
  newTab->setAutoRaise(true);
  newTab->setToolTip(FusionI18n::text("New tab · Ctrl+T"));
  newTab->setFixedWidth(28);
  newTab->setSizePolicy(QSizePolicy::Fixed, QSizePolicy::Expanding);
  cornerLayout->addWidget(newTab);
  cornerLayout->addStretch();
  tabs->setCornerWidget(tabCorner);
  connect(newTab, &QToolButton::clicked, this, [this] { runAction("newTab"); });
  previewStack = new QStackedWidget;
  previewStack->setObjectName("previewStack");
  previewStack->setMinimumWidth(240);
  previewStack->setMaximumWidth(420);
  splitter->addWidget(previewStack);
  preview = new XetalPreview::Pane(previewStack);
  preview->setObjectName("filePreview");
  preview->setMaximumWidth(QWIDGETSIZE_MAX);
  previewStack->addWidget(preview);
  drivePreview = new DrivePreview(previewStack);
  previewStack->addWidget(drivePreview);
  connect(drivePreview, &DrivePreview::propertiesRequested, this, [this](const Volume &volume) {
    drives->showProperties(volume, this);
  });
  remotePreview = new QLabel;
  remotePreview->setWordWrap(true);
  remotePreview->setTextFormat(Qt::PlainText);
  remotePreview->setContentsMargins(18, 18, 18, 18);
  remotePreview->setAlignment(Qt::AlignTop);
  previewStack->addWidget(remotePreview);
  previewStack->setVisible(previewAction->isChecked());
  splitter->setStretchFactor(0, 0);
  splitter->setStretchFactor(1, 1);
  splitter->setStretchFactor(2, 0);
  splitter->setSizes({210, 720, 270});
  // Pickers already remember geometry per application and operation. Keep
  // their panel widths there too, rather than inheriting a collapsed Files
  // sidebar or overwriting the main window's layout when the dialog closes.
  if (preferences.settings.contains(splitterKey))
    splitter->restoreState(
        preferences.settings.value(splitterKey).toByteArray());
  // Navigation is part of every Files window, including This PC, external
  // folder windows and pickers. Repair old collapsed layouts after restoring
  // them, and keep the divider from hiding the tree again.
  splitter->setCollapsible(0, false);
  // A checked Preview action must mean a usable pane, not Qt's saved
  // zero-width collapsed state. Hide it through the action, never by dragging
  // the divider past its minimum. restoreState also restores handle width.
  splitter->setCollapsible(2, false);
  splitter->setHandleWidth(6);
  auto sizes = splitter->sizes();
  if (sizes.first() < places->minimumWidth()) {
    sizes[0] = 210;
    splitter->setSizes(sizes);
  }
  ensurePreviewWidth();
  if (splitter->sizes().value(2) >= 240)
    preferences.defaultPreviewWidth = qMin(420, splitter->sizes().value(2));
  connect(splitter, &QSplitter::splitterMoved, this, [this] {
    if (browser() && previewAction->isChecked()) browser()->setPreview(true, splitter->sizes().value(2));
  });
  connect(tabs, &QTabWidget::currentChanged, this, [this] { updateCurrent(); });
  connect(tabs, &QTabWidget::tabCloseRequested, this, [this](int index) {
    if (tabs->count() == 1) {
      close();
      return;
    }
    auto *tab = static_cast<Browser *>(tabs->widget(index));
    closedTabs.prepend(tab->session());
    while (closedTabs.size() > 20) closedTabs.removeLast();
    reopenTabAction->setEnabled(true);
    addressHost->removeWidget(tab->navigationRow);
    tab->navigationRow->setParent(tab);
    tabs->removeTab(index);
    tab->deleteLater();
  });
  connect(viewActions, &QActionGroup::triggered, this, [this](QAction *action) {
    if (browser()) {
      browser()->setView(action->data().toInt());
      updateCurrent();
    }
  });
  connect(places, &QTreeWidget::itemClicked, this,
          [this](QTreeWidgetItem *item) {
            if (item == googleDrivePlace)
              openGoogleDrive();
            else if (item->data(0, VolumeRole).isValid())
              drives->operate(item->data(0, VolumeRole).value<Volume>(), "open",
                              this);
            else if (!item->data(0, UrlRole).toString().isEmpty())
              openLocation(QUrl(item->data(0, UrlRole).toString()));
          });
  connect(places, &QTreeWidget::itemActivated, this, [this](QTreeWidgetItem *item) {
    if (item == googleDrivePlace) openGoogleDrive();
  });
  connect(places, &QWidget::customContextMenuRequested, this,
          &FilesWindow::placeMenu);
  auto saveExpansion = [this](QTreeWidgetItem *item) {
    const auto section = item->data(0, SectionRole).toString();
    if (!section.isEmpty()) {
      preferences.settings.setValue("sidebar/" + section, item->isExpanded());
      preferences.settings.sync();
    }
  };
  connect(places, &QTreeWidget::itemExpanded, this, saveExpansion);
  connect(places, &QTreeWidget::itemCollapsed, this, saveExpansion);
  connect(drives, &Drives::changed, this, &FilesWindow::rebuildPlaces);
  connect(drives, &Drives::message, this, &FilesWindow::message);
  connect(drives, &Drives::browse, this,
          [this](const QUrl &url) { openLocation(url); });
  auto *undo = Fusion::TransferHistory::self();
  auto refreshUndo = [this, undo] { undoAction->setEnabled(undo->available()); undoAction->setText(undo->text()); };
  connect(undo, &Fusion::TransferHistory::changed, undoAction, refreshUndo);
  refreshUndo();
  for (const auto &binding :
       QList<QStringList>{{"rename", "F2"},
                          {"refresh", "F5"},
                          {"copy", "Ctrl+C"},
                          {"cut", "Ctrl+X"},
                          {"paste", "Ctrl+V"},
                          {"trash", "Delete"},
                          {"delete", "Shift+Delete"},
                          {"undo", "Ctrl+Z"},
                          {"newFolder", "Ctrl+Shift+N"},
                          {"selectAll", "Ctrl+A"},
                          {"address", "Ctrl+L"},
                          {"addressAlt", "Alt+D"},
                          {"back", "Alt+Left"},
                          {"forward", "Alt+Right"},
                          {"up", "Alt+Up"},
                          {"preview", "Alt+P"},
                          {"newTab", "Ctrl+T"},
                          {"closeTab", "Ctrl+W"},
                          {"reopenTab", "Ctrl+Shift+T"},
                          {"newWindow", "Ctrl+N"},
                          {"nextTab", "Ctrl+Tab"},
                          {"previousTab", "Ctrl+Shift+Tab"},
                          {"properties", "Alt+Return"},
                          {"search", "Ctrl+F"},
                          {"filter", "Ctrl+Shift+F"},
                          {"copyPath", "Ctrl+Shift+C"}})
    bind(binding[0], binding[1]);
  networkComputers = NetworkComputers::forSettings(preferences.settings.fileName());
  connect(networkComputers,&NetworkComputers::changed,this,&FilesWindow::rebuildPlaces);
  connect(GoogleDrive::instance(), &GoogleDrive::changed, this, &FilesWindow::refreshGoogleDrivePlace);
  addTab(initial);
  rebuildPlaces();
  auto *watcher = new QFileSystemWatcher(this);
  const auto preferencesPath = preferences.settings.fileName();
  const auto settingsDirectory = QFileInfo(preferencesPath).absolutePath();
  QDir().mkpath(settingsDirectory);
  watcher->addPath(settingsDirectory);
  auto preferenceChanged = [this, watcher, preferencesPath] {
    if (QFileInfo::exists(preferencesPath) && !watcher->files().contains(preferencesPath))
      watcher->addPath(preferencesPath);
    preferences.settings.sync();
    updateWindowControls();
    refreshGoogleDrivePlace();
    for (auto *tab : findChildren<Browser *>()) {
      tab->refreshIconLabels();
      tab->network->refreshPreferences();
    }
  };
  if (QFileInfo::exists(preferencesPath)) watcher->addPath(preferencesPath);
  connect(watcher, &QFileSystemWatcher::directoryChanged, this, preferenceChanged);
  connect(watcher, &QFileSystemWatcher::fileChanged, this, preferenceChanged);
  appearance = new Fusion::Appearance(preferencesPath, this);
  connect(appearance, &Fusion::Appearance::initialized, this, [this] {
    if (showWhenStyled) setVisible(true);
  });
  connect(appearance, &Fusion::Appearance::changed, this,
          [this](const QJsonObject &value) {
            themeChoices = value["themeChoices"].toArray();
            if (auto *choice = findChild<QComboBox *>("configureTheme"))
              if (!choice->isEnabled()) populateThemeChoices(choice);
            setProperty("fusionTheme", value["design"].toString());
            const auto iconTheme=value["iconTheme"].toString();
            const bool iconsChanged=property("fusionIconTheme").toString()!=iconTheme;
            setProperty("fusionIconTheme",iconTheme);
            for (auto *action : findChildren<QAction *>())
              if (action->property("fusionIcon").isValid())
                action->setIcon(
                    Fusion::icon(action->property("fusionIcon").toString()));
            for (auto *button : findChildren<QToolButton *>())
              if (button->property("fusionIcon").isValid())
                button->setIcon(
                    Fusion::icon(button->property("fusionIcon").toString()));
            rebuildPlaces();
            if (iconsChanged)
              for (auto *page:findChildren<Browser *>()) page->refreshIcons();
            update();
          });
}
Browser *FilesWindow::browser() const {
  return tabs ? qobject_cast<Browser *>(tabs->currentWidget()) : nullptr;
}
FilesWindow::~FilesWindow() {
  delete appearance;
  appearance = nullptr;
  for (auto *child : findChildren<QObject *>())
    disconnect(child, nullptr, this, nullptr);
  // Destroy views while their settings and drive service still exist.
  delete takeCentralWidget();
  tabs = nullptr;
  delete drives;
  drives = nullptr;
}
void FilesWindow::addTab(const QUrl &url) {
  auto *tab = new Browser(&preferences, drives, this);
  addressHost->addWidget(tab->navigationRow);
  connect(tab, &Browser::viewSettingsChanged, this, [this, tab] {
    if (tab == browser()) updateCurrent();
  });
  connect(tab, &Browser::locationChanged, this, [this, tab](const QUrl &url) {
    tabs->setTabText(tabs->indexOf(tab), Fusion::title(url));
    tabs->setTabToolTip(tabs->indexOf(tab), Fusion::displayPath(url));
    if (tab == browser())
      updateCurrent();
  });
  connect(tab, &Browser::selectionChanged, this, [this, tab] {
    if (tab == browser())
      updatePreview();
  });
  connect(tab, &Browser::contextRequested, this, &FilesWindow::fileMenu);
  connect(tab, &Browser::computerContextRequested, this,
          &FilesWindow::computerMenu);
  connect(tab, &Browser::openRequested, this, &FilesWindow::openItem);
  connect(tab, &Browser::connectNetworkRequested, this, [this] { runAction("connect"); });
  connect(tab, &Browser::jobStarted, this, &FilesWindow::track);
  connect(tab, &Browser::hiddenFilesRequested, this, [this] {
    hiddenAction->setChecked(true);
  });
  connect(tab, &Browser::statusChanged, this, [this, tab](const QString &text) {
    if (tab == browser())
      statusBar()->showMessage(text);
  });
  connect(tab->navigator, &PathBar::historyChanged, this, [this, tab] {
    if (tab == browser())
      updateCurrent();
  });
  tabs->setCurrentIndex(tabs->addTab(tab, Fusion::title(url)));
  auto *close = new QToolButton;
  close->setObjectName("closeFolderTab");
  close->setText("×");
  close->setToolTip(FusionI18n::text("Close tab"));
  close->setAutoRaise(true);
  close->setFixedSize(18, 18);
  tabs->tabBar()->setTabButton(tabs->indexOf(tab), QTabBar::RightSide, close);
  connect(close, &QToolButton::clicked, this,
          [this, tab] { emit tabs->tabCloseRequested(tabs->indexOf(tab)); });
  tab->navigate(url);
  updateCurrent();
}
void FilesWindow::openLocation(const QUrl &url, bool newTab) {
  if (newTab)
    addTab(url);
  else
    browser()->navigate(url);
  show();
  raise();
  activateWindow();
}
void FilesWindow::reveal(const QUrl &url) {
  openLocation(url.adjusted(QUrl::RemoveFilename));
  browser()->selectUrl(url);
}
void FilesWindow::updateCurrent() {
  if (!browser())
    return;
  const QUrl url = browser()->location();
  addressHost->setCurrentWidget(browser()->navigationRow);
  {
    QSignalBlocker blocked(hiddenAction);
    hiddenAction->setChecked(browser()->model->dirLister()->showHiddenFiles());
  }
  previewAction->setChecked(browser()->previewVisible);
  previewStack->setVisible(browser()->previewVisible);
  // Before first show, the splitter still has its temporary construction
  // size. Resizing it there would shrink a restored sidebar to its minimum.
  if (browser()->previewVisible && isVisible()) {
    auto sizes = splitter->sizes();
    const int width = browser()->previewWidth;
    sizes[2] = width;
    sizes[1] = qMax(180, splitter->width() - sizes[0] - width - 2 * splitter->handleWidth());
    splitter->setSizes(sizes);
  }
  emptyTrashAction->setVisible(url.scheme() == "trash");
  setWindowTitle(Fusion::title(url) + " — Fusion Files");
  views->setEnabled(!Fusion::isComputer(url) && !Fusion::isNetwork(url));
  auto *viewAction=viewActions->actions().at(browser()->viewMode);viewAction->setChecked(true);
  views->setProperty("fusionIcon",viewAction->property("fusionIcon"));views->setIcon(viewAction->icon());
  views->setToolTip(Fusion::isComputer(url) ? "Folder view · open a folder to change its layout" : "Folder view · "+viewAction->text());
  const auto *navigator = browser()->navigator;
  backAction->setEnabled(navigator->historyIndex() + 1 <
                         navigator->historySize());
  forwardAction->setEnabled(navigator->historyIndex() > 0);
  upAction->setEnabled(!Fusion::isComputer(url));
  updatePreview();
  for (QTreeWidgetItemIterator it(places); *it; ++it)
    if ((*it)->data(0, UrlRole).toString() == url.toString() ||
        (*it == googleDrivePlace && GoogleDrive::instance()->owns(url))) {
      QSignalBlocker blocked(places);
      places->setCurrentItem(*it);
      break;
    }
}
void FilesWindow::ensurePreviewWidth() {
  if (!previewAction->isChecked()) return;
  auto sizes = splitter->sizes();
  if (sizes.size() == 3 && sizes[2] < previewStack->minimumWidth()) {
    sizes[2] = 270;
    splitter->setSizes(sizes);
  }
}

void FilesWindow::updatePreview() {
  if (!browser() || !previewAction->isChecked())
    return;
  if (Fusion::isComputer(browser()->location()) && !browser()->searchActive()) {
    if (previewStack->currentWidget() != drivePreview) preview->select({});
    drivePreview->setVolume(browser()->selectedVolume());
    previewStack->setCurrentWidget(drivePreview);
    return;
  }
  const auto items = browser()->selectedItems();
  if (items.size() == 1 && !items[0].url().isLocalFile()) {
    previewStack->setCurrentWidget(remotePreview);
    remotePreview->setText(items[0].name() + "\n\n" + items[0].mimetype() +
                           "\n" + QLocale().formattedDataSize(items[0].size()) +
                           "\n\n" + Fusion::displayPath(items[0].url()));
    preview->select({});
  } else {
    previewStack->setCurrentWidget(preview);
    preview->select(items.size() == 1 ? items[0].url().toLocalFile()
                                      : QString());
  }
}
void FilesWindow::rebuildPlaces() {
  const QUrl current = browser() ? browser()->location() : QUrl();
  QSignalBlocker blocker(places);
  const int scroll = places->verticalScrollBar()->value();
  const bool expanded =
      preferences.settings.value("sidebar/computer", true).toBool();
  const bool quickExpanded =
      preferences.settings.value("sidebar/quickAccess", true).toBool();
  const bool unmountedExpanded =
      preferences.settings.value("sidebar/unmounted", true).toBool();
  const QString selectedDrive =
      places->currentItem()
          ? places->currentItem()->data(0, VolumeRole).value<Volume>().device
          : QString();
  googleDrivePlace = nullptr;
  networkRoot = nullptr;
  places->clear();
  auto add = [&](QTreeWidgetItem *parent, const QString &name,
                 const QString &icon, const QUrl &url) {
    auto *item =
        parent ? new QTreeWidgetItem(parent) : new QTreeWidgetItem(places);
    item->setText(0, name);
    item->setIcon(0, Fusion::icon(icon));
    if (url.isValid())
      item->setData(0, UrlRole, url.toString());
    item->setToolTip(0, Fusion::displayPath(url));
    if (url == current)
      places->setCurrentItem(item);
    return item;
  };
  auto *pc = add(nullptr, FusionI18n::text("This PC"), "fusion-computer", Fusion::computerUrl());
  pc->setData(0, SectionRole, "computer");
  auto addVolume = [&](QTreeWidgetItem *parent, const Volume &volume) {
    auto *item =
        add(parent, volume.name,
            volume.usb() ? "drive-removable-media-usb" : "drive-harddisk",
            volume.mounted() ? QUrl::fromLocalFile(volume.mount) : QUrl());
    item->setData(0, VolumeRole, QVariant::fromValue(volume));
    if (volume.prefix() || volume.optical() || volume.legacyMedia())
      item->setIcon(0, Fusion::symbolicIcon(volume.symbol()));
    item->setToolTip(0, volume.device + "\n" +
                            (volume.mounted() ? volume.mount : "Not mounted"));
    if (!volume.mounted())
      item->setForeground(0, palette().color(QPalette::PlaceholderText));
    if (volume.device == selectedDrive)
      places->setCurrentItem(item);
  };
  for (const auto &volume : drives->volumes)
    if (volume.mounted() && !volume.prefix())
      addVolume(pc, volume);
  quickRoot = add(nullptr, FusionI18n::text("Quick access"), "bookmarks", {});
  quickRoot->setData(0, SectionRole, "quickAccess");
  auto list = preferences.places();
  const auto defaults = Fusion::defaultPlaces();
  for (int i = 0; i < list.size(); ++i) {
    const auto &entry = list[i];
    QString name = entry["name"].toString();
    for (const auto &place : defaults)
      if (place["url"] == entry["url"] && place["name"] == name) { name = FusionI18n::text(name); break; }
    auto *item = add(quickRoot, name,
                     entry.value("icon", "folder").toString(),
                     QUrl(entry["url"].toString()));
    item->setData(0, PinRole, i);
    item->setFlags(item->flags() | Qt::ItemIsDragEnabled |
                   Qt::ItemIsDropEnabled);
  }
  networkRoot = add(nullptr, FusionI18n::text("Network"), "network-workgroup", QUrl("remote:/"));
  networkRoot->setData(0, SectionRole, "network");
  for (const auto &entry : networkComputers->entries()) {
    auto *item=add(networkRoot,entry.name,"computer",NetworkComputers::connectionUrl(entry));
    item->setData(0,NetworkComputerRole,entry.key);
    item->setIcon(0,NetworkComputers::icon(entry,21));
    item->setToolTip(0,NetworkComputers::tooltip(entry));
    if (entry.state==NetworkState::Offline) item->setForeground(0,QColor("#df8e9c"));
  }
  networkRoot->setExpanded(preferences.settings.value("sidebar/network",true).toBool());
  refreshGoogleDrivePlace();
  add(nullptr, FusionI18n::text("Trash"), "user-trash", QUrl("trash:/"));
  for (const auto &kind : {QString("wine-prefix"), QString("steam-prefix")}) {
    QTreeWidgetItem *prefixes = nullptr;
    for (const auto &volume : drives->volumes) if (volume.type == kind) {
      if (!prefixes) {
        prefixes = add(nullptr, FusionI18n::text(kind == "wine-prefix" ? "Wine & Proton" : "Steam prefixes"), "drive-wine", {});
        prefixes->setData(0, SectionRole, kind);
        prefixes->setExpanded(preferences.settings.value("sidebar/" + kind, false).toBool());
      }
      addVolume(prefixes, volume);
    }
  }
  QTreeWidgetItem *unmounted = nullptr;
  for (const auto &volume : drives->volumes)
    if (!volume.mounted()) {
      if (!unmounted) {
        unmounted = add(nullptr, FusionI18n::text("Unmounted drives"), "drive-harddisk", {});
        unmounted->setData(0, SectionRole, "unmounted");
      }
      addVolume(unmounted, volume);
    }
  pc->setExpanded(expanded);
  quickRoot->setExpanded(quickExpanded);
  if (unmounted)
    unmounted->setExpanded(unmountedExpanded);
  places->verticalScrollBar()->setValue(scroll);
}
void FilesWindow::refreshGoogleDrivePlace() {
  if (!networkRoot) return;
  auto *drive = GoogleDrive::instance();
  if (!drive->signedIn() || !preferences.settings.value("network/connections/google-drive", true).toBool()) {
    delete googleDrivePlace;
    googleDrivePlace = nullptr;
    return;
  }
  if (!googleDrivePlace) googleDrivePlace = new QTreeWidgetItem(networkRoot);
  googleDrivePlace->setText(0, FusionI18n::text("My Google Drive"));
  googleDrivePlace->setData(0, UrlRole, drive->rootUrl().toString());
  googleDrivePlace->setIcon(0, Fusion::icon(drive->icon(), "network-workgroup"));
  googleDrivePlace->setToolTip(0, drive->description());
  if (browser() && drive->owns(browser()->location()) && places->currentItem() != googleDrivePlace && networkRoot->isExpanded())
    places->setCurrentItem(googleDrivePlace);
}
void FilesWindow::openGoogleDrive(bool newTab) {
  auto *drive = GoogleDrive::instance();
  if (drive->signedIn())
    drive->open(this, [this, newTab](const QUrl &url) { openLocation(url, newTab); });
}
void FilesWindow::pin(const QUrl &url) {
  if (!url.isValid() || Fusion::isComputer(url))
    return;
  auto list = preferences.places();
  for (const auto &entry : list)
    if (QUrl(entry["url"].toString()).adjusted(QUrl::StripTrailingSlash) ==
        url.adjusted(QUrl::StripTrailingSlash))
      return;
  QUrl safe = url;
  safe.setPassword({});
  list.append({{"name", Fusion::title(safe)},
               {"url", safe.toString()},
               {"icon", safe.isLocalFile() ? "folder" : "folder-remote"}});
  preferences.setPlaces(list);
  rebuildPlaces();
}
void FilesWindow::placeMenu(const QPoint &point) {
  auto *item = places->itemAt(point);
  if (!item)
    return;
  if (item->data(0, VolumeRole).isValid()) {
    drives->menu(item->data(0, VolumeRole).value<Volume>(),
                 places->viewport()->mapToGlobal(point), this);
    return;
  }
  QMenu menu(this);
  const QUrl url(item->data(0, UrlRole).toString());
  if (url.scheme() == "trash")
    menu.addAction(Fusion::menuIcon("user-trash"), FusionI18n::text("Empty Trash…"), this, [this] { Fusion::emptyTrash(this); });
  if (item == googleDrivePlace) {
    menu.addAction(Fusion::menuIcon("tab-new"), FusionI18n::text("Open in new tab"), this, [this] { openGoogleDrive(true); });
    menu.addAction(FusionI18n::text("Open Drive on the web"), this, [this] { GoogleDrive::openWebsite(this); });
    menu.addAction(FusionI18n::text("Log out"), this, [this] { GoogleDrive::instance()->logout(this); });
  } else if (url.isValid())
    menu.addAction(Fusion::menuIcon("tab-new"), FusionI18n::text("Open in new tab"), this,
                   [this, url] { openLocation(url, true); });
  if (item->data(0,NetworkComputerRole).isValid()) {
    const auto key=item->data(0,NetworkComputerRole).toString();
    menu.addAction(FusionI18n::text("Forget computer"),this,[this,key] { networkComputers->forget(key); });
  }
  if (item->data(0, PinRole).isValid()) {
    const int index = item->data(0, PinRole).toInt();
    menu.addAction(Fusion::menuIcon("edit-rename"), FusionI18n::text("Rename shortcut…"), this, [this, index] {
      auto list = preferences.places();
      bool ok;
      auto name = QInputDialog::getText(this, FusionI18n::text("Rename shortcut"),
                                        FusionI18n::text("Name:"), QLineEdit::Normal,
                                        list[index]["name"].toString(), &ok);
      if (ok && !name.trimmed().isEmpty()) {
        list[index]["name"] = name;
        preferences.setPlaces(list);
        rebuildPlaces();
      }
    });
    menu.addAction(Fusion::menuIcon("bookmark-remove"), FusionI18n::text("Unpin from quick access"), this, [this, index] {
      auto list = preferences.places();
      list.removeAt(index);
      preferences.setPlaces(list);
      rebuildPlaces();
    });
  }
  menu.addSeparator();
  menu.addAction(Fusion::menuIcon("bookmark-new"), FusionI18n::text("Add folder shortcut…"), this, [this] {
    const auto folder = QFileDialog::getExistingDirectory(this, FusionI18n::text("Pin a folder"));
    if (!folder.isEmpty())
      pin(QUrl::fromLocalFile(folder));
  });
  menu.exec(places->viewport()->mapToGlobal(point));
}
void FilesWindow::bind(const QString &id, const QString &key) {
  auto *action = new QAction(this);
  action->setObjectName(id);
  action->setShortcut(QKeySequence(key));
  addAction(action);
  shortcuts[id] = action;
  connect(action, &QAction::triggered, this, [this, id] {
    // Only keyboard shortcuts defer to a focused text editor. An explicit
    // context-menu action must work even when the address bar retains focus.
    if (isTextEditing() && QStringList{"trash", "delete", "open", "copy", "cut", "paste", "selectAll", "undo"}.contains(id))
      return;
    if (id == "open" && browser() && !browser()->searchActive() && !Fusion::isComputer(browser()->location())) {
      for (const auto &item : browser()->selectedItems()) openItem(item);
      return;
    }
    runAction(id);
  });
}
void FilesWindow::track(KJob *job) {
  if (!job)
    return;
  KJobWidgets::setWindow(job, this);
  // Keep copies alive after the last browser window closes. The existing
  // Fusion JobView service continues to show progress and cancellation.
  auto locker = std::make_shared<QEventLoopLocker>();
  qApp->setProperty("fusionActiveJobs", qApp->property("fusionActiveJobs").toInt()+1);
  // Quietly cancelled jobs can be destroyed without a result signal.
  connect(job, &QObject::destroyed, qApp, [] {
    qApp->setProperty("fusionActiveJobs", qMax(0, qApp->property("fusionActiveJobs").toInt()-1));
  });
  connect(job, &KJob::result, qApp, [locker](KJob *) {});
  connect(job, &KJob::result, this, [this](KJob *result) {
    if (result->error() && result->error() != KIO::ERR_USER_CANCELED) {
      message(result->errorString());
      if (qobject_cast<Fusion::RemovalJob *>(result) || result->property("fusionTransfer").toBool()) {
        auto *error = new QMessageBox(QMessageBox::Warning, "File operation could not finish",
                                      result->errorString(), QMessageBox::Ok, this);
        error->setAttribute(Qt::WA_DeleteOnClose);
        error->open();
      }
    }
    emit operationFinished(result->error());
  });
  connect(job, &KJob::infoMessage, this, [this](KJob *, const QString &text) { message(text); });
}
void FilesWindow::openItem(const KFileItem &item, bool newTab) {
  if (item.isNull())
    return;
  if (item.isDir()) {
    openLocation(item.url(), newTab);
    return;
  }
  const auto hint = Fusion::executionOpenHint(item.url());
  if (!hint.isEmpty()) {
    auto *dialog = new QMessageBox(QMessageBox::Information, "Run this installer", hint, QMessageBox::Ok, this);
    dialog->setTextFormat(Qt::PlainText);
    dialog->setAttribute(Qt::WA_DeleteOnClose);
    dialog->open();
    return;
  }
  if (Fusion::executeOnOpen(item.url())) {
    execute(item.url());
    return;
  }
  openAssociated({item});
}
void FilesWindow::execute(const QUrl &url) {
  auto command = Fusion::executionCommand(url);
  if (command.isEmpty()) return;
  const auto program = command.takeFirst();
  auto *job = new KIO::CommandLauncherJob(program, command);
  job->setWorkingDirectory(QFileInfo(url.toLocalFile()).absolutePath());
  job->setUiDelegate(KIO::createDefaultJobUiDelegate(KJobUiDelegate::AutoHandlingDisabled, this));
  track(job);
  job->start();
}
void FilesWindow::openAssociated(const KFileItemList &items) {
  for (const auto &item : items) {
    if (item.isDir()) { openLocation(item.url()); continue; }
    const auto preferred = KApplicationTrader::preferredService(item.mimetype());
    if (Fusion::isArchive(item) && item.url().isLocalFile() &&
        (!preferred || preferred->storageId() == "org.kde.ark.desktop" || preferred->storageId() == "xetal-archives.desktop")) {
      Fusion::launchArchive("open", {item.url()}, item.url().adjusted(QUrl::RemoveFilename),
                            [this](const QString &text) { message(text); });
      continue;
    }
    if (!preferred) { chooseApplication({item}); continue; }
    track(Fusion::launchApplication({{"app", preferred->storageId()}, {"mime", item.mimetype()},
                                    {"urls", QJsonArray{item.url().toString(QUrl::FullyEncoded)}}}, this));
  }
}
void FilesWindow::chooseApplication(const KFileItemList &items) {
  if (items.isEmpty()) return;
  Fusion::ApplicationDialog dialog(items, this);
  if (dialog.exec() != QDialog::Accepted) return;
  auto request = dialog.request();
  QJsonArray urls;
  for (const auto &item : items) urls.append(item.url().toString(QUrl::FullyEncoded));
  request["urls"] = urls;
  track(Fusion::launchApplication(request, this));
}
void FilesWindow::runAction(const QString &id) {
  auto *tab = browser();
  if (!tab)
    return;
  if (id == "reopenTab") {
    if (closedTabs.isEmpty()) return;
    const auto saved = closedTabs.takeFirst();
    addTab(Fusion::computerUrl());
    browser()->restoreSession(saved);
    reopenTabAction->setEnabled(!closedTabs.isEmpty());
    return;
  }
  if (id == "search") { tab->beginSearch(); return; }
  if (tab->searchActive() && tab->search->handleAction(id)) return;
  const auto items = tab->selectedItems();
  const auto urls = tab->selectedUrls();
  const auto location = tab->location();
  if (id == "address" || id == "addressAlt") {
    tab->editAddress();
    return;
  }
  if (id == "newTab") {
    addTab(Fusion::computerUrl());
    return;
  }
  if (id == "closeTab") {
    emit tabs->tabCloseRequested(tabs->currentIndex());
    return;
  }
  if (id == "nextTab" || id == "previousTab") {
    tabs->setCurrentIndex(
        (tabs->currentIndex() + tabs->count() + (id == "nextTab" ? 1 : -1)) %
        tabs->count());
    return;
  }
  if (id == "newWindow") {
    if (!qEnvironmentVariableIsEmpty("HYPRLAND_INSTANCE_SIGNATURE") && !qEnvironmentVariableIsSet("XETAL_FILES_ISOLATED")
        && QProcess::startDetached(Fusion::root()+"/scripts/files.sh", {"--new-window", location.toString(QUrl::FullyEncoded)}))
      return;
    auto *window = new FilesWindow(location);
    window->show();
    return;
  }
  if (id == "back") {
    tab->navigator->goBack();
    return;
  }
  if (id == "forward") {
    tab->navigator->goForward();
    return;
  }
  if (id == "up") {
    tab->navigator->goUp();
    return;
  }
  if (id == "refresh") {
    tab->refresh();
    return;
  }
  if (id == "hidden") {
    hiddenAction->toggle();
    return;
  }
  if (id == "preview") {
    previewAction->trigger();
    return;
  }
  if (id == "filter") {
    tab->closeSearch();
    tab->filter->setFocus();
    tab->filter->selectAll();
    return;
  }
  if (id == "connect") {
    bool ok;
    const auto address = QInputDialog::getText(
        this, FusionI18n::text("Connect to server"),
        FusionI18n::text("Address (smb://server/share or sftp://host/path):"), QLineEdit::Normal,
        "smb://", &ok);
    if (ok && !address.isEmpty())
      openLocation(Fusion::userUrl(address));
    return;
  }
  if (id == "copy" || id == "cut" || id == "paste") {
    if (places->hasFocus() && places->currentItem() &&
        places->currentItem()->data(0, VolumeRole).isValid()) {
      volumeAction(places->currentItem()->data(0, VolumeRole).value<Volume>(),
                   id);
      return;
    }
    if (Fusion::isComputer(location)) {
      const auto volume = tab->selectedVolume();
      if (!volume.device.isEmpty())
        volumeAction(volume, id);
      else if (id == "paste")
        computerMenu(QCursor::pos());
      return;
    }
  }
  if (id == "selectAll") {
    tab->selectAll();
    return;
  }
  if (id == "undo") {
    track(Fusion::undoTransfer(this));
    return;
  }
  if (id == "execute") {
    if (urls.size() == 1) execute(urls.first());
    return;
  }
  if (id == "open" || id == "openTab") {
    if (Fusion::isComputer(location) && !tab->selectedVolume().device.isEmpty())
      drives->operate(tab->selectedVolume(), "open", this);
    else if (id == "open")
      openAssociated(items);
    else
      for (const auto &item : items)
        openItem(item, id == "openTab");
    return;
  }
  if (id == "copyPath") {
    QStringList paths;
    for (const auto &url : urls)
      paths << Fusion::displayPath(url);
    if (paths.isEmpty())
      paths << Fusion::displayPath(location);
    QApplication::clipboard()->setText(paths.join('\n'));
    return;
  }
  if (id == "pin") {
    if (items.isEmpty())
      pin(location);
    else
      for (const auto &item : items)
        if (item.isDir())
          pin(item.url());
    return;
  }
  // Discovery entries are destinations, not files to rename/delete/copy.
  if (Fusion::isNetwork(location)) return;
  if (id == "properties") {
    if (places->hasFocus() && places->currentItem() &&
        places->currentItem()->data(0, VolumeRole).isValid()) {
      drives->showProperties(
          places->currentItem()->data(0, VolumeRole).value<Volume>(), this);
      return;
    }
    if (Fusion::isComputer(location)) {
      const auto volume = tab->selectedVolume();
      if (!volume.device.isEmpty())
        drives->showProperties(volume, this);
      return;
    }
    auto *dialog = Fusion::propertiesDialog(
        items.isEmpty() ? KFileItemList{KFileItem(location)} : items, this);
    dialog->show();
    return;
  }
  if (id == "compress" || id == "extract") {
    archive(id == "extract");
    return;
  }
  if (id == "openWith") {
    chooseApplication(items);
    return;
  }
  if (id == "cut" || id == "copy") {
    if (urls.isEmpty())
      return;
    auto *mime = new QMimeData;
    mime->setUrls(urls);
    KIO::setClipboardDataCut(mime, id == "cut");
    QApplication::clipboard()->setMimeData(mime);
    return;
  }
  if (Fusion::isComputer(location))
    return;
  if (id == "paste") {
    track(Fusion::pasteFiles(location, this));
    return;
  }
  if (id == "rename") {
    if (items.isEmpty())
      return;
    if (items.size() == 1) { tab->renameSelected(); return; }
    auto *dialog = new KIO::RenameFileDialog(items, this);
    dialog->setAttribute(Qt::WA_DeleteOnClose);
    connect(dialog, &KIO::RenameFileDialog::renamingFinished, this,
            [tab = QPointer<Browser>(tab)](const QList<QUrl> &urls) {
              if (tab && !urls.isEmpty())
                tab->selectUrl(urls.first());
            });
    dialog->show();
    return;
  }
  if (id == "newFolder") {
    Fusion::NewItemCallbacks callbacks;
    callbacks.track = [this](KJob *job) { track(job); };
    callbacks.created = [tab = QPointer<Browser>(tab)](const QUrl &url) { if (tab) tab->selectUrl(url); };
    Fusion::promptNewItem("folder", location, this, this, callbacks);
    return;
  }
  if (id == "trash" || id == "delete") {
    if (urls.isEmpty())
      return;
    const bool permanent = id == "delete" || Fusion::requiresPermanentRemoval(urls);
    QList<Fusion::TrashIcon> artwork;
    if (!permanent && preferences.settings.value("trashAnimation", true).toBool()) {
      for (const auto &item : items) {
        const auto index = tab->proxy->mapFromSource(tab->model->indexForUrl(item.url()));
        const auto rect = tab->view()->visualRect(index);
        if (!rect.intersects(tab->view()->viewport()->rect())) continue;
        const int size = qBound(22, tab->view()->iconSize().width(), 80);
        auto icon = qvariant_cast<QIcon>(index.data(Qt::DecorationRole));
        if (icon.isNull()) icon = Fusion::icon(item.iconName());
        const auto center = mapFromGlobal(tab->view()->viewport()->mapToGlobal(rect.topLeft() + QPoint(rect.width()/2, size/2 + 8)));
        artwork.append({item.url(), icon.pixmap(size, size), QRectF(center.x()-size/2, center.y()-size/2, size, size)});
        if (artwork.size() == 8) break;
      }
    }
    auto *job = new Fusion::RemovalJob(items, permanent ? "delete" : "trash", this);
    connect(job, &Fusion::RemovalJob::removed, this, [this, artwork, location](const QList<QUrl> &removed) {
      if (!browser() || browser()->location() != location) return;
      QList<Fusion::TrashIcon> succeeded;
      for (const auto &icon : artwork) if (removed.contains(icon.url)) succeeded << icon;
      QPoint target(places->viewport()->width()/2, places->viewport()->height()-24);
      for (int i = 0; i < places->topLevelItemCount(); ++i) {
        auto *item = places->topLevelItem(i);
        if (QUrl(item->data(0, UrlRole).toString()).scheme() == "trash") {
          const auto rect = places->visualItemRect(item);
          if (rect.intersects(places->viewport()->rect())) target = QPoint(rect.left()+20, rect.center().y());
        }
      }
      Fusion::animateTrash(this, succeeded, mapFromGlobal(places->viewport()->mapToGlobal(target)));
      browser()->refresh();
    });
    track(job);
    return;
  }
  if (id == "restore") {
    if (!urls.isEmpty()) {
      auto *job = new Fusion::RemovalJob(items, QString("restore"), this);
      connect(job, &Fusion::RemovalJob::removed, this, [tab = QPointer<Browser>(tab)] { if (tab) tab->refresh(); });
      track(job);
    }
    return;
  }
  if (id == "terminal") {
    QUrl directory =
        items.size() == 1 && items[0].isDir() ? items[0].url() : location;
    if (!directory.isLocalFile()) {
      message("Open terminal here is available for local folders.");
      return;
    }
    if (!QProcess::startDetached("kitty",
                                 {"--directory", directory.toLocalFile()}))
      message("Kitty could not be started.");
    return;
  }
}
void FilesWindow::archive(bool extract) {
  const auto urls = browser()->selectedUrls();
  if (urls.isEmpty())
    return;
  Fusion::launchArchive(extract ? "extract" : "compress", urls, browser()->location(),
                       [this](const QString &text) { message(text); });
}
void FilesWindow::addArchiveActions(QMenu *menu, const KFileItemList &items, bool compress, bool extract,
                                const std::function<bool()> &guard) {
  Fusion::addArchiveActions(menu, items, compress, extract, this, browser()->location(),
                       [this](const QString &text) { message(text); }, guard);
}
void FilesWindow::volumeAction(const Volume &volume, const QString &id) {
  if (id == "cut") {
    message("Open the drive and select files to cut. A mounted drive itself "
            "cannot be moved.");
    return;
  }
  const auto location = drives->mountedLocation(volume);
  if (!location.isValid() || location.isEmpty())
    return;
  if (id == "copy") {
    auto *data = new QMimeData;
    data->setUrls({location});
    KIO::setClipboardDataCut(data, false);
    QApplication::clipboard()->setMimeData(data);
  } else if (id == "paste") {
    if (volume.readOnly) {
      message("This drive is read only.");
      return;
    }
    const auto *data = QApplication::clipboard()->mimeData();
    if (Fusion::canPasteFiles(data))
      track(Fusion::pasteFiles(location, this));
  }
}
void FilesWindow::addVolumeActions(QMenu *menu, const Volume &volume) {
  menu->addSeparator();
  QHash<QString, QVariantMap> configured;
  for (const auto &entry : preferences.menu())
    configured.insert(entry["id"].toString(), entry);
  if (volume.mounted()) {
    const KFileItemList items{KFileItem(QUrl::fromLocalFile(volume.mount),
                                        "inode/directory", S_IFDIR)};
    addArchiveActions(
        menu, items,
        configured.value("compress").value("enabled", true).toBool(), false,
        [this, volume] { return !drives->mountedLocation(volume).isEmpty(); });
  }
  menu->addSeparator();
  for (const auto &entry : QList<QStringList>{
           {"cut", "Cut", "edit-cut", "Ctrl+X"},
           {"copy", "Copy", "edit-copy", "Ctrl+C"},
           {"paste", "Paste into drive", "edit-paste", "Ctrl+V"}}) {
    const auto settings = configured.value(entry[0]);
    if (!settings.value("enabled", true).toBool())
      continue;
    QString name = settings.value("name", entry[1]).toString();
    if (entry[0] == "paste" && name == "Paste")
      name = "Paste into drive";
    auto *action = menu->addAction(
        Fusion::menuIcon(settings.value("icon", entry[2]).toString()), name);
    action->setObjectName(entry[0]);
    action->setShortcut(QKeySequence(entry[3]));
    action->setEnabled(
        volume.mounted() && entry[0] != "cut" &&
        (entry[0] != "paste" ||
         (!volume.readOnly &&
          Fusion::canPasteFiles(QApplication::clipboard()->mimeData()))));
    if (entry[0] == "cut")
      action->setToolTip(FusionI18n::text("Open the drive to cut files or folders inside it."));
    connect(action, &QAction::triggered, this,
            [this, volume, id = entry[0]] { volumeAction(volume, id); });
  }

}
void FilesWindow::computerMenu(const QPoint &point) {
  QMenu menu(this);
  menu.setObjectName("computerContextMenu");
  auto *paste = menu.addMenu(Fusion::menuIcon("edit-paste"), "Paste into…");
  paste->setEnabled(
      Fusion::canPasteFiles(QApplication::clipboard()->mimeData()));
  for (const auto &volume : drives->volumes)
    if (volume.mounted() && !volume.readOnly)
      paste->addAction(Fusion::menuIcon(volume.symbol()),
                       volume.name + " · " + volume.mount, this,
                       [this, volume] { volumeAction(volume, "paste"); });
  if (paste->isEmpty())
    paste->setEnabled(false);
  menu.addAction(Fusion::menuIcon("view-refresh"), FusionI18n::text("Refresh"), this,
                 [this] { drives->refresh(); });
  menu.exec(point);
}
void FilesWindow::fileMenu(const QPoint &point) {
  const auto items = browser()->selectedItems();
  const auto location = browser()->location();
  const auto entries = Fusion::executionMenu(preferences.menu(), browser()->selectedUrls());
  QMenu menu(this);
  menu.setObjectName("fileContextMenu");
  if (location.scheme() == "trash")
    menu.addAction(Fusion::menuIcon("user-trash"), FusionI18n::text("Empty Trash…"), this, [this] { Fusion::emptyTrash(this); });
  const bool directories = !items.isEmpty() && std::all_of(items.cbegin(), items.cend(), [](const KFileItem &item) { return item.isDir(); });
  const bool folderTarget = items.size() == 1 && directories;
  const auto pasteTarget = folderTarget ? items.first().url() : location;
  bool compress = false, extract = false, archiveAdded = false;
  for (const auto &entry : entries) {
    if (entry["id"] == "compress")
      compress = entry.value("enabled", true).toBool();
    if (entry["id"] == "extract")
      extract = entry.value("enabled", true).toBool();
  }
  KService::Ptr preferred;
  if (!items.isEmpty() && !items.first().isDir()) {
    const auto type = items.first().mimetype();
    if (std::all_of(items.cbegin(), items.cend(), [&](const KFileItem &item) {
          return !item.isDir() && item.mimetype() == type;
        }))
      preferred = KApplicationTrader::preferredService(type);
  }
  if (location.scheme() == "trash" && !items.isEmpty())
    menu.addAction(Fusion::menuIcon("edit-undo"), FusionI18n::text("Restore"), this,
                   [this] { runAction("restore"); });
  for (const auto &entry : entries) {
    if (!entry.value("enabled", true).toBool())
      continue;
    const QString id = entry["id"].toString();
    if (id == "burnIso") {
      Fusion::addIsoAction(&menu, items, entry["name"].toString(), this, [this](const QString &s) { message(s); });
      continue;
    }
    if (id == "execute" &&
        (items.size() != 1 || Fusion::executionCommand(items.first().url()).isEmpty()))
      continue;
    if (id == "compress" || id == "extract") {
      if (!archiveAdded && !items.isEmpty()) {
        Fusion::menuSection(&menu, id);
        addArchiveActions(&menu, items, compress, extract);
        archiveAdded = true;
      }
      continue;
    }
    if (id == "openTab" && !items.isEmpty() &&
        !std::all_of(items.cbegin(), items.cend(),
                     [](const KFileItem &item) { return item.isDir(); }))
      continue;
    if (items.isEmpty() &&
        QStringList{"open", "openTab", "openWith", "cut", "copy", "rename",
                    "trash", "delete", "compress", "extract"}
            .contains(id))
      continue;
    if (id == "pin" && !items.isEmpty() &&
        !std::all_of(items.begin(), items.end(),
                     [](const KFileItem &item) { return item.isDir(); }))
      continue;
    if (id == "newFolder") {
      if (!items.isEmpty() || !Fusion::fileDropDestination(location) || browser()->searchActive()) continue;
      Fusion::menuSection(&menu, id);
      Fusion::NewItemCallbacks callbacks;
      callbacks.track = [this](KJob *job) { track(job); };
      callbacks.created = [tab = QPointer<Browser>(browser())](const QUrl &url) { if (tab) tab->selectUrl(url); };
      Fusion::addNewMenu(&menu, location, this, this, callbacks);
      continue;
    }
    if (id == "openWith" && directories) continue;
    if (id == "paste" && ((!items.isEmpty() && !folderTarget) || !Fusion::fileDropDestination(pasteTarget) || browser()->searchActive())) continue;
    Fusion::menuSection(&menu, id);
    QString label = entry["name"].toString(), icon = entry["icon"].toString();
    if (id == "copyPath" && icon == "edit-copy") icon = "edit-copy-path";
    if (id == "trash" && Fusion::requiresPermanentRemoval(items.urlList())) {
      label = "Delete permanently…";
      icon = "edit-delete";
    }
    if (id == "open" && preferred && label == "Open" &&
        !(items.size() == 1 && Fusion::executeOnOpen(items.first().url()))) {
      label = "Open with " + QString(preferred->name()).replace('&', "&&");
    if (id == "open" && items.size() == 1 && Fusion::isArchive(items.first()) &&
        (!preferred || preferred->storageId() == "org.kde.ark.desktop" || preferred->storageId() == "xetal-archives.desktop")) label = "Open with 7-Zip";
      if (icon == "document-open" && !preferred->icon().isEmpty())
        icon = preferred->icon();
    }
    auto *action = menu.addAction(Fusion::menuIcon(icon), label);
    action->setObjectName(id);
    if (shortcuts.contains(id))
      action->setShortcut(shortcuts[id]->shortcut());
    if (id == "paste") {
      auto available = [action] { action->setEnabled(Fusion::canPasteFiles(QApplication::clipboard()->mimeData())); };
      available(); connect(QApplication::clipboard(), &QClipboard::dataChanged, action, available);
    }
    connect(action, &QAction::triggered, this, [this, entry, id, pasteTarget] {
      if (id.startsWith("custom:")) customAction(entry);
      else if (id == "paste") track(Fusion::pasteFiles(pasteTarget, this));
      else runAction(id);
    });
  }
  menu.exec(point);
}
void FilesWindow::customAction(const QVariantMap &entry) {
  const auto urls = browser()->selectedUrls().isEmpty()
                        ? QList<QUrl>{browser()->location()}
                        : browser()->selectedUrls();
  auto parts = Fusion::expandCommand(entry["command"].toString(), urls);
  if (parts.isEmpty()) {
    message("This action needs local files, or has an invalid command. %F and "
            "%U must be separate arguments.");
    return;
  }
  const QString program = parts.takeFirst();
  const QString working = browser()->location().isLocalFile()
                              ? browser()->location().toLocalFile()
                              : QDir::homePath();
  if (!QProcess::startDetached(program, parts, working))
    message("The custom action could not be started.");
}
void FilesWindow::populateThemeChoices(QComboBox *choice) {
  choice->clear();
  choice->addItem(FusionI18n::text("Current desktop theme"), "follow");
  for (const auto &item : themeChoices) {
    const auto entry = item.toObject();
    choice->addItem(entry["name"].toString(), entry["id"].toString());
  }
  const auto index = choice->findData(preferences.settings.value("appearance/theme", "follow"));
  choice->setCurrentIndex(qMax(0, index));
  choice->setEnabled(!themeChoices.isEmpty());
}
void FilesWindow::configure() {
  preferences.settings.sync();
  const auto savedFilesMenu = preferences.menu();
  const auto savedDesktopMenu = preferences.menu("desktopMenu");
  QDialog dialog(this);
  dialog.setObjectName("filesConfiguration");
  dialog.setWindowTitle(FusionI18n::text("Configure Fusion Files"));
  auto *layout = new QVBoxLayout(&dialog);
  layout->setContentsMargins(24, 22, 24, 20);
  layout->setSpacing(14);
  auto *heading = new QLabel(FusionI18n::text("Your files, your way"));
  heading->setObjectName("settingsHeading");
  auto *header = new QHBoxLayout;
  header->addWidget(heading, 1);
  auto *about = new QPushButton(Fusion::icon("help-about"), "About Fusion Files…", &dialog);
  about->setObjectName("aboutApplicationButton");
  about->setAutoDefault(false);
  connect(about, &QPushButton::clicked, &dialog, [&dialog] {
    FusionAbout::show(&dialog, Fusion::root(), "Fusion Files",
                      "Your files, drives and folders, at home in Hyper Fusion.");
  });
  header->addWidget(about);
  layout->addLayout(header);
  auto *intro = new QLabel(FusionI18n::text("Choose how you browse and which actions appear when you right-click."));
  intro->setWordWrap(true);
  layout->addWidget(intro);
  auto *pages = new QTabWidget;
  pages->setObjectName("filesSettingsTabs");
  pages->tabBar()->setStyleSheet("QTabBar::tab { min-width: 54px; padding-left: 12px; padding-right: 12px; }");
  layout->addWidget(pages, 1);
  auto *general = new QWidget;
  auto *generalLayout = new QVBoxLayout(general);
  auto *generalScroll = new QScrollArea;
  generalScroll->setObjectName("browsingSettingsScroll");
  generalScroll->setWidgetResizable(true); generalScroll->setFrameShape(QFrame::NoFrame);
  generalScroll->setWidget(general);
  pages->addTab(generalScroll, FusionI18n::text("Browsing"));
  auto *labels = new Fusion::IconLabelEditor(Fusion::IconLabels::read(preferences.settings));
  auto *labelScroll = new QScrollArea;
  labelScroll->setWidgetResizable(true); labelScroll->setFrameShape(QFrame::NoFrame);
  labelScroll->setWidget(labels);
  pages->addTab(labelScroll, FusionI18n::text("Icon labels"));
  auto *computerPage = new QWidget;
  auto *computerLayout = new QVBoxLayout(computerPage);
  auto *computerScroll = new QScrollArea;
  computerScroll->setObjectName("computerSettingsScroll");
  computerScroll->setWidgetResizable(true); computerScroll->setFrameShape(QFrame::NoFrame);
  computerScroll->setWidget(computerPage);
  pages->addTab(computerScroll, FusionI18n::text("This PC"));
  auto *networkPage = new QWidget;
  auto *networkLayout = new QVBoxLayout(networkPage);
  auto *networkScroll = new QScrollArea;
  networkScroll->setObjectName("networkSettingsScroll");
  networkScroll->setWidgetResizable(true); networkScroll->setFrameShape(QFrame::NoFrame);
  networkScroll->setWidget(networkPage);
  pages->addTab(networkScroll, FusionI18n::text("Network"));
  if (Fusion::isNetwork(browser()->location())) pages->setCurrentWidget(networkScroll);
  auto *filesMenu = new Fusion::MenuEditor(preferences, "menu");
  auto *desktopMenu = new Fusion::MenuEditor(preferences, "desktopMenu");
  pages->addTab(filesMenu, FusionI18n::text("Files menu"));
  pages->addTab(desktopMenu, FusionI18n::text("Desktop menu"));
  auto *appearance = new QGroupBox(FusionI18n::text("Appearance"));
  auto *appearanceLayout = new QFormLayout(appearance);
  auto *themeChoice = new QComboBox;
  themeChoice->setObjectName("configureTheme");
  themeChoice->setAccessibleName(FusionI18n::text("Fusion Files theme"));
  themeChoice->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
  themeChoice->setMinimumContentsLength(24);
  populateThemeChoices(themeChoice);
  appearanceLayout->addRow(FusionI18n::text("Theme"), themeChoice);
  auto *themeHint = new QLabel(FusionI18n::text("Choose a theme for Files windows and file pickers. Light/dark mode follows the desktop."));
  themeHint->setWordWrap(true); themeHint->setObjectName("muted");
  appearanceLayout->addRow(themeHint);
  auto *windowButtons = new QCheckBox(FusionI18n::text("Show window buttons (minimize, maximize/restore, close)"));
  windowButtons->setObjectName("configureWindowControls");
  windowButtons->setChecked(preferences.settings.value("appearance/showWindowControls", true).toBool());
  windowButtons->setToolTip(FusionI18n::text("Hiding these buttons gives the toolbar more space."));
  appearanceLayout->addRow(windowButtons);
  generalLayout->addWidget(appearance);
  auto *display = new QGroupBox(FusionI18n::text("This folder’s view"));
  auto *displayLayout = new QVBoxLayout(display);
  auto *pane = new QCheckBox(FusionI18n::text("Show the preview pane"));
  pane->setObjectName("configurePreview");
  pane->setChecked(previewAction->isChecked());
  displayLayout->addWidget(pane);
  auto *thumbnails = new QCheckBox(FusionI18n::text("Show picture thumbnails on file icons"));
  thumbnails->setObjectName("configureThumbnails");
  thumbnails->setChecked(browser()->thumbnailsVisible);
  displayLayout->addWidget(thumbnails);
  auto *hint = new QLabel(FusionI18n::text("Views, columns and the preview pane are remembered for each folder.\nThumbnails use local pictures; remote folders keep file-type icons."));
  hint->setWordWrap(true);
  hint->setObjectName("muted");
  displayLayout->addWidget(hint);
  auto *hidden = new QCheckBox(FusionI18n::text("Show hidden files and folders"));
  hidden->setChecked(hiddenAction->isChecked());
  displayLayout->addWidget(hidden);
  generalLayout->addWidget(display);
  auto *behavior = new QGroupBox(FusionI18n::text("File actions"));
  auto *behaviorLayout = new QVBoxLayout(behavior);
  auto *animation = new QCheckBox(FusionI18n::text("Animate files moving to Trash"));
  animation->setObjectName("configureTrashAnimation");
  animation->setChecked(preferences.settings.value("trashAnimation", true).toBool());
  behaviorLayout->addWidget(animation);
  generalLayout->addWidget(behavior);
  generalLayout->addStretch();

  QMap<QString, QCheckBox *> visibilityControls;
  auto visibilityToggle = [&](const QString &name, const QString &setting, const QString &label, bool enabled) {
    auto *toggle = new QCheckBox(label);
    toggle->setObjectName(name);
    toggle->setChecked(enabled);
    toggle->setProperty("originalValue", enabled);
    visibilityControls.insert(setting, toggle);
    return toggle;
  };
  auto addViewControls = [&](QVBoxLayout *page, bool network) {
    const QString section = network ? "network/" : "computer/";
    const QString name = network ? "configureNetworkView" : "configureComputerView";
    auto *group = new QGroupBox(FusionI18n::text("View buttons"));
    auto *column = new QVBoxLayout(group);
    const auto masterKey = section + "showViewButtons";
    auto *master = visibilityToggle(name + "Buttons", masterKey,
        network ? FusionI18n::text("Show view buttons in Network") : FusionI18n::text("Show view buttons in This PC"),
        preferences.settings.value(masterKey, true).toBool());
    column->addWidget(master);
    auto *hint = new QLabel(FusionI18n::text("Choose which buttons to show. Hiding a button keeps your current layout."));
    hint->setWordWrap(true); hint->setObjectName("muted"); column->addWidget(hint);
    auto *choices = new QWidget;
    choices->setObjectName(name + "Choices");
    auto *grid = new QGridLayout(choices);
    grid->setContentsMargins(0, 10, 0, 4); grid->setHorizontalSpacing(18); grid->setVerticalSpacing(14);
    const int windowsRow = network ? 0 : 1;
    if (!network) grid->addWidget(new QLabel(FusionI18n::text("Fusion")), 0, 0);
    grid->addWidget(new QLabel(FusionI18n::text("Windows")), windowsRow, 0);
    grid->addWidget(new QLabel(FusionI18n::text("Theme colors")), windowsRow + 1, 0);
    const auto views = DriveShelf::viewOptions();
    const QList<int> order{2, 0, 1, 3, 4, 5, 6, 7, 8, 9, 10};
    for (int i = network ? 3 : 0; i < order.size(); ++i) {
      const auto &[mode, label] = views[order[i]];
      const auto key = section + "viewButtons/" + mode;
      auto *toggle = visibilityToggle(name + "_" + mode, key, label, network
          ? NetworkView::viewButtonEnabled(preferences.settings, mode) : preferences.settings.value(key, true).toBool());
      toggle->setAccessibleName("Show " + label + " view button");
      const int row = i < 3 ? 0 : windowsRow + (i >= 7);
      grid->addWidget(toggle, row, 1 + (i < 3 ? i : (i - 3) % 4));
    }
    choices->setEnabled(master->isChecked());
    connect(master, &QCheckBox::toggled, choices, &QWidget::setEnabled);
    column->addWidget(choices);
    page->addWidget(group);
  };
  addViewControls(computerLayout, false);
  addViewControls(networkLayout, true);
  auto *connections = new QGroupBox(FusionI18n::text("Other connections"));
  auto *connectionGrid = new QGridLayout(connections);
  int position = 0;
  for (const auto &[id, label] : NetworkView::connectionOptions()) {
    const auto key = "network/connections/" + id;
    auto *toggle = visibilityToggle("configureNetworkConnection_" + id, key, FusionI18n::text(label),
                                   preferences.settings.value(key, true).toBool());
    if (id == "google-drive") toggle->setToolTip(FusionI18n::text("Show the Network tile and the sidebar shortcut for your connected account."));
    connectionGrid->addWidget(toggle, position / 2, position % 2);
    ++position;
  }
  networkLayout->addWidget(connections);
  networkLayout->addStretch();
  auto *filterControls = new QGroupBox(FusionI18n::text("Drive filter"));
  auto *filterLayout = new QVBoxLayout(filterControls);
  auto *unmountedControl = new QCheckBox(FusionI18n::text("Show the “Show unmounted drives” switch"));
  unmountedControl->setObjectName("configureUnmountedControl");
  unmountedControl->setChecked(preferences.settings.value("computer/showUnmountedControl", true).toBool());
  filterLayout->addWidget(unmountedControl);
  auto *filterHint = new QLabel(FusionI18n::text("Hiding this switch keeps your current drive filter."));
  filterHint->setWordWrap(true); filterHint->setObjectName("muted"); filterLayout->addWidget(filterHint);
  computerLayout->addWidget(filterControls); computerLayout->addStretch();

  auto *buttons = new QDialogButtonBox(QDialogButtonBox::Save | QDialogButtonBox::Cancel);
  layout->addWidget(buttons);
  connect(buttons, &QDialogButtonBox::accepted, &dialog, &QDialog::accept);
  connect(buttons, &QDialogButtonBox::rejected, &dialog, &QDialog::reject);
  // Fit the settings pages up front; retain scrolling only when the screen
  // or enlarged system fonts cannot accommodate their full contents.
  dialog.ensurePolished();
  const auto available = dialog.screen()->availableGeometry().size() - QSize(48, 48);
  const int width = qMin(900, available.width());
  const int pageWidth = width - 56;
  const auto pageHeight = [pageWidth](QWidget *page) {
    return qMax(page->sizeHint().height(), page->heightForWidth(pageWidth));
  };
  const int chrome = layout->contentsMargins().top() + layout->contentsMargins().bottom()
      + header->sizeHint().height() + qMax(intro->sizeHint().height(), intro->heightForWidth(pageWidth))
      + pages->tabBar()->sizeHint().height() + buttons->sizeHint().height() + 3 * layout->spacing() + 24;
  const int contentHeight = qMax(pageHeight(networkPage), qMax(pageHeight(general), pageHeight(computerPage)));
  dialog.resize(width, qMin(available.height(), qMax(720, chrome + contentHeight)));
  if (dialog.exec() != QDialog::Accepted) return;
  if (filesMenu->entries() != savedFilesMenu)
    preferences.setMenu(filesMenu->entries());
  if (desktopMenu->entries() != savedDesktopMenu)
    preferences.setMenu(desktopMenu->entries(), "desktopMenu");
  if (themeChoice->isEnabled()) preferences.settings.setValue("appearance/theme", themeChoice->currentData());
  preferences.settings.setValue("appearance/showWindowControls", windowButtons->isChecked());
  preferences.settings.setValue("computer/showUnmountedControl", unmountedControl->isChecked());
  for (auto it = visibilityControls.cbegin(); it != visibilityControls.cend(); ++it)
    if (it.value()->isChecked() != it.value()->property("originalValue").toBool())
      preferences.settings.setValue(it.key(), it.value()->isChecked());
  preferences.settings.setValue("trashAnimation", animation->isChecked());
  labels->values().save(preferences.settings);
  if (pane->isChecked() != previewAction->isChecked()) previewAction->trigger();
  hiddenAction->setChecked(hidden->isChecked());
  browser()->setThumbnails(thumbnails->isChecked());
  preferences.settings.sync();
  updateWindowControls();
  refreshGoogleDrivePlace();
  for (auto *tab : findChildren<Browser *>()) {
    tab->refreshIconLabels();
    tab->network->refreshPreferences();
  }
  for (auto *shelf : findChildren<DriveShelf *>()) shelf->refresh();
  reloadTheme();
}
void FilesWindow::updateWindowControls() {
  const bool visible = preferences.settings.value("appearance/showWindowControls", true).toBool();
  // Hide the toolbar actions as well as the controls so their layout space
  // and separator disappear. The expanding address field reclaims the width.
  windowControlsSeparator->setVisible(visible);
  windowControlsAction->setVisible(visible);
}
void FilesWindow::showShortcuts() {
  QMessageBox::information(
      this, FusionI18n::text("Keyboard shortcuts"),
      FusionI18n::text("F2 — Rename\nCtrl+C / Ctrl+X / Ctrl+V — Copy / cut / paste\nDelete — "
      "Move to Trash (remote items: confirm permanent deletion)\nShift+Delete — Delete permanently (confirmation)\nCtrl+Z "
      "— Undo\nCtrl+Shift+N — New folder\nCtrl+A — Select all\nCtrl+L or Alt+D "
      "— Edit full path\nAlt+Left / Right / Up — Back / forward / parent\nF5 — "
      "Refresh\nAlt+. / Ctrl+H — Hidden files\nAlt+P — Preview pane\nCtrl+F — Search files\n"
      "Ctrl+Shift+F — Filter current folder\nEscape — Stop / close search\n"
      "Ctrl+Shift+C — Copy full path\nCtrl+T / Ctrl+W — New / "
      "close tab\nCtrl+Shift+T — Reopen closed tab\nCtrl+Tab / Ctrl+Shift+Tab — Switch tabs\nCtrl+N — New "
      "window\nAlt+Enter — Properties"));
}
void FilesWindow::reloadTheme() {
  appearance->reload();
}
void FilesWindow::message(const QString &text) {
  statusBar()->showMessage(text, 15000);
  if (browser()) {
    browser()->notice->setText(text);
    browser()->notice->show();
  }
}
void FilesWindow::setVisible(bool visible) {
  showWhenStyled = visible;
  // Apply the final stylesheet and its layout metrics before mapping. In
  // particular, toolbar padding must never arrive one visible frame later.
  if (visible && appearance && !appearance->isInitialized()) {
    // A fast directory job can finish while the first window is still hidden.
    // Its last quit lock must not end the process before the theme is ready.
    if (!pendingShowLock) pendingShowLock = std::make_unique<QEventLoopLocker>();
    return;
  }
  if (visible) {
    ensurePolished();
    for (auto *child : findChildren<QWidget *>()) child->ensurePolished();
    if (layout()) layout()->activate();
  }
  QMainWindow::setVisible(visible);
  // A mapped window now keeps the application alive. Hiding a pending show
  // cancels that request and must also release its temporary lifetime guard.
  pendingShowLock.reset();
}
void FilesWindow::showEvent(QShowEvent *event) {
  QMainWindow::showEvent(event);
  networkComputers->refreshAvailability(false);
  if (auto *brand = findChild<QAction *>("filesBrandAction")) brand->setVisible(width() >= 960);
  updateCurrent();
}
void FilesWindow::resizeEvent(QResizeEvent *event) {
  QMainWindow::resizeEvent(event);
  if (auto *brand = findChild<QAction *>("filesBrandAction")) brand->setVisible(width() >= 960);
}
void FilesWindow::closeEvent(QCloseEvent *event) {
  if (browser() && previewStack->isVisible())
    browser()->setPreview(true, previewStack->width());
  for (int i = 0; i < tabs->count(); ++i) {
    auto *tab = static_cast<Browser *>(tabs->widget(i));
    tab->saveView();
    if (tab->search) tab->search->cancel();
  }
  if (geometryKey == "external/geometry")
    preferences.settings.setValue("external/size", size());
  else if (geometryKey != "geometry")
    preferences.settings.setValue(geometryKey, saveGeometry());
  preferences.settings.setValue(splitterKey, splitter->saveState());
  preferences.settings.sync();
  QMainWindow::closeEvent(event);
}

void FilesWindow::preparePicker() {
  tabs->setTabsClosable(false);
  tabs->tabBar()->setTabButton(0, QTabBar::RightSide, nullptr);
  tabs->cornerWidget()->hide();
  reopenTabAction->setVisible(false);
  for (const auto &id : {"newTab", "newWindow", "closeTab", "reopenTab", "nextTab", "previousTab"})
    if (shortcuts.contains(id)) shortcuts[id]->setEnabled(false);
  if (auto *menu = findChild<QMenu *>("fileOptionsMenu"))
    for (auto *action : menu->actions())
      if (action->objectName() == "newTab" || action->objectName() == "newWindow") action->setVisible(false);
}
