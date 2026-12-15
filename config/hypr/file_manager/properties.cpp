#include "properties.h"
#include "appearance.h"
#include <KMountPoint>
#include <KPropertiesDialog>
#include <KPageWidget>
#include <KPageWidgetItem>
#include <QApplication>
#include <QFrame>
#include <QHBoxLayout>
#include <QLabel>
#include <QLayout>
#include <QMessageBox>
#include <QPushButton>
#include <QTabBar>
#include <QScreen>
#include <QVBoxLayout>

namespace Fusion {
namespace {
QString shareFolder(const KFileItemList &items) {
  if (items.size() != 1) return {};
  const auto &item = items.first();
  const auto url = item.url();
  if (!url.isLocalFile() || !url.host().isEmpty() || !item.isDir()) return {};
  const auto path = QFileInfo(url.toLocalFile()).canonicalFilePath();
  if (path.isEmpty()) return {};
  // Mounted SMB/NFS shares and KIO's local view of remote folders must not
  // offer to export someone else's network folder again.
  const auto mount = KMountPoint::currentMountPoints().findByPath(path);
  if (!mount || mount->isOnNetwork() || mount->mountType() == "fuse.kio-fuse" ||
      mount->mountType() == "fuse.gvfsd-fuse") return {};
  return url.toLocalFile();
}

class PropertiesDialog final : public KPropertiesDialog {
public:
  PropertiesDialog(const KFileItemList &items, QWidget *parent) : KPropertiesDialog(items, parent) {
    const auto folder = shareFolder(items);
    if (!folder.isEmpty()) addSharePage(folder);
    auto *model = pageWidget()->model();
    connect(model, &QAbstractItemModel::rowsInserted, this, [this] { queueFit(); });
    connect(model, &QAbstractItemModel::rowsRemoved, this, [this] { queueFit(); });
    connect(model, &QAbstractItemModel::modelReset, this, [this] { queueFit(); });
    connect(model, &QAbstractItemModel::dataChanged, this, [this] { queueFit(); });
    configureTabs();
  }
protected:
  bool event(QEvent *event) override {
    const auto type = event->type();
    const bool handled = KPropertiesDialog::event(event);
    if (type == QEvent::LayoutRequest || type == QEvent::FontChange || type == QEvent::StyleChange ||
        type == QEvent::LanguageChange || type == QEvent::ScreenChangeInternal)
      queueFit();
    return handled;
  }
  void showEvent(QShowEvent *event) override {
    configureTabs();
    KPropertiesDialog::showEvent(event);
    queueFit();
  }
private:
  void addSharePage(const QString &folder) {
    auto *page = new QWidget(this);
    page->setObjectName("folderSharePage");
    page->setMinimumWidth(440);
    auto *layout = new QVBoxLayout(page);
    layout->setContentsMargins(16, 16, 16, 16);
    layout->setSpacing(14);
    auto *title = new QLabel(tr("Share this folder"), page);
    auto font = title->font(); font.setBold(true); font.setPointSizeF(font.pointSizeF() + 3);
    title->setFont(font);
    layout->addWidget(title);
    auto *intro = new QLabel(tr("Give Windows, Linux and NAS computers access to this folder on your local network."), page);
    intro->setWordWrap(true);
    layout->addWidget(intro);

    auto *location = new QFrame(page);
    location->setObjectName("shareFolderLocation");
    location->setStyleSheet("QFrame#shareFolderLocation { background: palette(alternate-base); border-radius: 8px; }");
    auto *locationLayout = new QHBoxLayout(location);
    locationLayout->setContentsMargins(12, 10, 12, 10);
    auto *folderIcon = new QLabel(location);
    folderIcon->setPixmap(Fusion::icon("folder-network").pixmap(32, 32));
    locationLayout->addWidget(folderIcon);
    auto *path = new QLabel(folder, location);
    path->setObjectName("shareFolderPath");
    path->setTextFormat(Qt::PlainText);
    path->setTextInteractionFlags(Qt::TextSelectableByMouse | Qt::TextSelectableByKeyboard);
    path->setWordWrap(true);
    locationLayout->addWidget(path, 1);
    layout->addWidget(location);

    auto step = [&](int number, const QString &heading, const QString &description) {
      auto *row = new QHBoxLayout;
      row->setSpacing(12);
      auto *badge = new QLabel(QString::number(number), page);
      badge->setFixedSize(28, 28);
      badge->setAlignment(Qt::AlignCenter);
      badge->setStyleSheet("background: palette(highlight); color: palette(highlighted-text); border-radius: 14px; font-weight: bold;");
      row->addWidget(badge, 0, Qt::AlignTop);
      auto *content = new QVBoxLayout;
      content->setSpacing(4);
      auto *name = new QLabel(heading, page);
      auto bold = name->font(); bold.setBold(true); name->setFont(bold);
      name->setWordWrap(true);
      content->addWidget(name);
      if (!description.isEmpty()) {
        auto *text = new QLabel(description, page);
        text->setWordWrap(true);
        content->addWidget(text);
      }
      row->addLayout(content, 1);
      layout->addLayout(row);
      return content;
    };
    auto *first = step(1, tr("Open Network Shares"), tr("Manage sharing in Control Panel → Network → Shared folders."));
    auto *open = new QPushButton(Fusion::icon("preferences-system-network", "folder-network"), tr("Open Network Shares"), page);
    open->setObjectName("openNetworkShares");
    open->setAutoDefault(false);
    first->addWidget(open, 0, Qt::AlignLeft);
    connect(open, &QPushButton::clicked, this, [this] {
      if (!QProcess::startDetached(Fusion::root() + "/scripts/control-panel.sh", {"--section", "shares"}))
        QMessageBox::warning(this, tr("Network Shares"), tr("Could not open Control Panel. Try opening Network Shares from the Apps menu."));
    });
    step(2, tr("Enable Server"), tr("Installs Samba if needed and starts the file-sharing server. You only need to do this once."));
    step(3, tr("Set Samba Password…"), tr("Choose your Linux username and set the password other computers will use to connect."));
    step(4, tr("Share a Folder…"), tr("Select the folder shown above, give the share a name and choose allowed users and read/write access. Keep “Show in network browsing” enabled."));
    auto *help = new QLabel(tr("If other computers cannot connect, use Open Firewall on a trusted network. The Help button in Network Shares explains Windows and Linux setup."), page);
    help->setWordWrap(true);
    layout->addWidget(help);
    layout->addStretch();
    auto *item = addPage(page, tr("Share"));
    item->setIcon(Fusion::icon("folder-network"));
  }

  bool fitPending = false;
  void configureTabs() {
    for (auto *bar : pageWidget()->findChildren<QTabBar *>()) {
      bar->setUsesScrollButtons(false);
      bar->setElideMode(Qt::ElideNone);
      if (!bar->property("fusionPropertyTabs").toBool()) {
        bar->setProperty("fusionPropertyTabs", true);
        // File views use broad tab buttons. Properties labels size to their own text and icon.
        bar->setStyleSheet("QTabBar::tab {min-width:0px; padding-left:9px; padding-right:9px;}");
      }
    }
  }
  void queueFit() {
    if (fitPending) return;
    fitPending = true;
    QTimer::singleShot(0, this, [this] { fitPending = false; fitTabs(); });
  }
  void fitTabs() {
    configureTabs();
    if (!isVisible()) return;
    // Metadata plugins add Details asynchronously and KPageDialog rebuilds its
    // tab bar. Measure the current, laid-out bar rather than its old geometry.
    int missing = 0;
    for (auto *tabs : findChildren<QTabBar *>())
      if (tabs->isVisibleTo(this))
        missing = qMax(missing, tabs->sizeHint().width() - tabs->width());
    const int available = qMax(1, screen()->availableGeometry().width() - 24);
    if (missing > 0 && width() + missing > available) {
      // On a genuinely narrow display, KDE's list keeps every plugin page reachable.
      pageWidget()->setFaceType(KPageView::List);
      return;
    }
    if (missing > 0 && width() < available)
      resize(qMin(width() + missing, available), height());
  }
};
KFileItemList propertyItems(const QStringList &uris) {
  if (uris.isEmpty() || uris.size() > 10000) return {};
  KFileItemList items;
  QList<QUrl> seen;
  for (const auto &value : uris) {
    const QUrl url(value, QUrl::StrictMode);
    if (!url.isValid() || url.scheme().isEmpty() || value.contains(QChar::Null) ||
        (url.isLocalFile() && !QDir::isAbsolutePath(url.toLocalFile()))) return {};
    if (!seen.contains(url)) { seen << url; items << KFileItem(url); }
  }
  return items;
}
}
KPropertiesDialog *propertiesDialog(const KFileItemList &items, QWidget *parent) {
  auto *dialog = new PropertiesDialog(items, parent);
  dialog->setObjectName("fusionFileProperties");
  dialog->setAttribute(Qt::WA_DeleteOnClose);
  dialog->ensurePolished();
  if (dialog->layout()) dialog->layout()->activate();
  dialog->adjustSize();
  return dialog;
}
bool openProperties(const QStringList &uris) {
  const auto items = propertyItems(uris);
  if (items.isEmpty()) return false;
  QStringList arguments{"--properties", "--"};
  for (const auto &item : items) arguments << item.url().toString(QUrl::FullyEncoded);
  return QProcess::startDetached(QCoreApplication::applicationFilePath(), arguments);
}
int runProperties(QApplication &app, const QStringList &uris) {
  const auto items = propertyItems(uris);
  if (items.isEmpty()) return 1;
  // A desktop dialog has no Files window as its transient parent. Give it a
  // distinct identity before mapping so it gets its own floating launch rule
  // and cannot inherit the file browser's saved geometry.
  app.setDesktopFileName("xetal-file-properties");
  Appearance appearance;
  QObject::connect(&appearance, &Appearance::initialized, &app, [&app, items] {
    auto *dialog = propertiesDialog(items);
    // This process contains only this dialog. Advertise its native dialog role
    // so the compositor keeps its title bar and its own dialog-size memory.
    dialog->setWindowModality(Qt::ApplicationModal);
    QObject::connect(dialog, &QObject::destroyed, &app, &QApplication::quit);
    dialog->show();
  });
  return app.exec();
}
}
