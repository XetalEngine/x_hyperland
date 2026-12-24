#include "properties.h"
#include "appearance.h"
#include "shortcut_icons.h"
#include "shortcut_page.h"
#include <KDirNotify>
#include <KIconDialog>
#include <KMountPoint>
#include <KPropertiesDialog>
#include <KPageWidget>
#include <KPageWidgetItem>
#include <QApplication>
#include <QFileDialog>
#include <QFrame>
#include <QHBoxLayout>
#include <QLabel>
#include <QLayout>
#include <QMenu>
#include <QMessageBox>
#include <QPushButton>
#include <QTabBar>
#include <QScreen>
#include <QToolButton>
#include <QVBoxLayout>

namespace Fusion {
namespace {
constexpr int shortcutIconSize = 256;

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
    if (items.size() == 1 && items.first().url().isLocalFile() && items.first().url().host().isEmpty()) {
      const auto path = items.first().url().toLocalFile();
      auto *general = currentPage()->widget();
      originalIconFile = shortcutIconFile(path);
      if (!originalIconFile.isEmpty()) addShortcutIcon(items.first());
      originalProfile = shortcutSettingsFile(path);
      if (!originalProfile.isEmpty()) {
        shortcut = new ShortcutPage(path, originalProfile, this);
        shortcutTab = addPage(shortcut, tr("Shortcut"));
        shortcutTab->setIcon(QIcon::fromTheme("emblem-symbolic-link"));
        connect(this, &KPropertiesDialog::applied, this, [this] {
          const auto problem = shortcut->save(shortcutSettingsFile(url().toLocalFile()));
          if (!problem.isEmpty()) QMessageBox::warning(this, tr("Shortcut settings"), problem);
          else if (shortcut->changed()) org::kde::KDirNotify::emitFilesChanged({url()});
        });
      }
      auto *reveal = new QPushButton(QIcon::fromTheme("folder-open"), tr("Open file location"), general);
      reveal->setAutoDefault(false); reveal->setObjectName("openFileLocation");
      auto *row = new QHBoxLayout;
      row->addWidget(reveal); row->addStretch();
      if (auto *grid = qobject_cast<QGridLayout *>(general->layout()))
        grid->addLayout(row, grid->rowCount(), 0, 1, grid->columnCount());
      else if (auto *box = qobject_cast<QBoxLayout *>(general->layout())) box->addLayout(row);
      else { delete row; general->layout()->addWidget(reveal); }
      connect(reveal, &QPushButton::clicked, this, [this] {
        const auto target = shortcut ? shortcut->fileLocation() : url().toLocalFile();
        if (target.isEmpty() || !QFileInfo::exists(target)) {
          QMessageBox::information(this, tr("Open file location"), tr("The shortcut target could not be found."));
          return;
        }
        QStringList args{"--external", "--new-window"};
        if (!QDir(target).isRoot()) args << "--select";
        args << "--" << QUrl::fromLocalFile(target).toString(QUrl::FullyEncoded);
        if (!QProcess::startDetached(Fusion::root()+"/scripts/files.sh", args))
          QMessageBox::warning(this, tr("Open file location"), tr("Could not open Fusion Files."));
      });
    }
    const auto folder = shareFolder(items);
    if (!folder.isEmpty()) addSharePage(folder);
    auto *model = pageWidget()->model();
    connect(model, &QAbstractItemModel::rowsInserted, this, [this] { queueFit(); });
    connect(model, &QAbstractItemModel::rowsRemoved, this, [this] { queueFit(); });
    connect(model, &QAbstractItemModel::modelReset, this, [this] { queueFit(); });
    connect(model, &QAbstractItemModel::dataChanged, this, [this] { queueFit(); });
    configureTabs();
  }
  void accept() override {
    if ((iconChanged || (shortcut && shortcut->changed())) && shortcutSettingsFile(url().toLocalFile()) != originalProfile) {
      QMessageBox::warning(this, tr("Shortcut settings"), tr("The shortcut has changed. Reopen its properties."));
      return;
    }
    if (shortcut && !shortcut->validate()) { setCurrentPage(shortcutTab); return; }
    KPropertiesDialog::accept();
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
  QString originalIconFile;
  QString originalProfile;
  ShortcutPage *shortcut = nullptr;
  KPageWidgetItem *shortcutTab = nullptr;
  QImage chosenIcon;
  bool iconChanged = false;

  void addShortcutIcon(const KFileItem &item) {
    auto *general = currentPage()->widget();
    auto *button = new QToolButton(general);
    button->setObjectName("changeShortcutIcon");
    button->setText(tr("Change Icon…"));
    button->setToolButtonStyle(Qt::ToolButtonTextUnderIcon);
    button->setIconSize(QSize(48, 48));
    button->setPopupMode(QToolButton::InstantPopup);
    const auto defaultIcon = QIcon::fromTheme(item.iconName(), QIcon::fromTheme("text-x-generic"));
    const auto saved = shortcutIconPixmap(originalIconFile);
    button->setIcon(saved.isNull() ? defaultIcon : QIcon(saved));

    // KIO supplies separate controls for a read-only file icon and an editable
    // launcher/folder icon. A symlink always gets its own editor.
    if (auto *native = general->findChild<QWidget *>("iconButton")) native->hide();
    auto *label = general->findChild<QLabel *>("iconLabel");
    auto *slot = label ? general->layout()->replaceWidget(label, button) : nullptr;
    if (slot) { delete slot; label->hide(); }
    else general->layout()->addWidget(button);

    auto *menu = new QMenu(button);
    auto *theme = menu->addAction(tr("Choose a theme icon…"));
    auto *browse = menu->addAction(tr("Browse for an image…"));
    browse->setObjectName("browseShortcutIcon");
    menu->addSeparator();
    auto *restore = menu->addAction(tr("Restore Default Icon"));
    restore->setObjectName("restoreShortcutIcon");
    restore->setEnabled(QFileInfo::exists(originalIconFile));
    button->setMenu(menu);
    // KIO's compact General layout can shrink this row to the name field's height.
    button->ensurePolished();
    button->setMinimumSize(button->sizeHint());
    auto select = [this, button, restore, defaultIcon](const QIcon &icon, bool reset = false) {
      const auto pixmap = icon.pixmap(QSize(shortcutIconSize, shortcutIconSize), 1.0);
      if (!reset && pixmap.isNull()) {
        QMessageBox::warning(this, tr("Shortcut icon"), tr("This image could not be opened. Choose another icon."));
        return;
      }
      chosenIcon = pixmap.toImage();
      iconChanged = true;
      button->setIcon(reset ? defaultIcon : QIcon(pixmap));
      restore->setEnabled(!reset);
    };
    connect(theme, &QAction::triggered, this, [this, select] {
      const auto name = KIconDialog::getIcon(KIconLoader::Desktop, KIconLoader::Any, false, 0, false, this, tr("Choose a shortcut icon"));
      if (!name.isEmpty()) select(QIcon(KIconLoader::global()->iconPath(name, -shortcutIconSize, true)));
    });
    connect(browse, &QAction::triggered, this, [this, select] {
      const auto file = QFileDialog::getOpenFileName(this, tr("Choose a shortcut icon"), {},
          tr("Icon images (*.png *.svg *.svgz *.ico *.xpm *.webp *.jpg *.jpeg *.bmp);;All files (*)"));
      if (!file.isEmpty()) select(QIcon(file));
    });
    connect(restore, &QAction::triggered, this, [select] { select({}, true); });
    connect(this, &KPropertiesDialog::applied, this, [this] {
      // KIO has finished applying any rename or link-target edit.
      const auto current = shortcutIconFile(url().toLocalFile());
      if (!iconChanged && (current == originalIconFile || !QFileInfo::exists(originalIconFile))) return;
      const auto error = saveShortcutIcon(current, iconChanged ? chosenIcon : QImage(originalIconFile));
      if (!error.isEmpty()) QMessageBox::warning(this, tr("Shortcut icon"), error);
      else org::kde::KDirNotify::emitFilesChanged({url()});
    });
  }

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
