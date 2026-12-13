#include "page.h"
#include "icon_tile.h"
#include "../../language/translation.hpp"

namespace XetalProton {
using namespace Ui;

void Page::buildPrefixManager() {
    prefixManager = new QWidget;
    prefixManager->setObjectName("protonPrefixManager");
    auto *layout = new QVBoxLayout(prefixManager);
    layout->setContentsMargins(14, 16, 14, 12);
    layout->setSpacing(10);
    auto *tools = new QHBoxLayout;
    auto *create = button(FusionI18n::text("New prefix…"), "protonManagerNew", tools, [this] { newPrefix(); });
    decorate(create, "list-add");
    auto *import = button(FusionI18n::text("Import…"), "protonManagerImport", tools, [this] { importPrefix(); });
    decorate(import, "document-open");
    auto *reload = button(FusionI18n::text("Reload"), "protonManagerReload", tools, [this] { if (!model.busy()) model.reload(); });
    decorate(reload, "view-refresh", FusionI18n::text("Reload environments and installed Proton versions"), true);
    tools->addStretch();
    prefixRemove = button(FusionI18n::text("Delete prefix…"), "protonManagerDelete", tools, [this] { removeSelectedPrefix(); });
    decorate(prefixRemove, "edit-delete");
    prefixRemove->setEnabled(false);
    layout->addLayout(tools);
    prefixDetails = hint({}, layout);
    prefixDetails->setTextInteractionFlags(Qt::TextSelectableByMouse);

    prefixList = new QListWidget;
    prefixList->setObjectName("protonPrefixList");
    prefixList->setAccessibleName(FusionI18n::text("Windows environments"));
    prefixList->setViewMode(QListView::IconMode);
    prefixList->setMovement(QListView::Static);
    prefixList->setResizeMode(QListView::Adjust);
    prefixList->setSelectionMode(QAbstractItemView::SingleSelection);
    prefixList->setItemDelegate(new IconTileDelegate(prefixList));
    prefixList->setMouseTracking(true);
    prefixList->setUniformItemSizes(true);
    prefixList->setIconSize({40, 40});
    prefixList->setGridSize({148, 60 + 2 * prefixList->fontMetrics().height()});
    prefixList->setFrameShape(QFrame::NoFrame);
    prefixList->setStyleSheet("QListWidget#protonPrefixList { background: transparent; border: none; padding: 0; }");
    layout->addWidget(prefixList, 1);
    connect(prefixList, &QListWidget::itemSelectionChanged, this, &Page::selectManagedPrefix);
    connect(prefixList, &QListWidget::itemActivated, this, [this](QListWidgetItem *item) {
        const auto path = item->data(PrefixPath).toString().toStdString();
        if (model.current == path || model.selectPrefix(path)) tabs->setCurrentIndex(0);
    });
    auto *removeKey = new QShortcut(QKeySequence::Delete, prefixList);
    removeKey->setContext(Qt::WidgetShortcut);
    removeKey->setAutoRepeat(false);
    connect(removeKey, &QShortcut::activated, prefixRemove, &QPushButton::click);
    tabs->addTab(prefixManager, FusionI18n::text("Prefix Manager"));
}

void Page::newPrefix() {
    bool ok = false;
    const auto name = QInputDialog::getText(this, FusionI18n::text("New Windows environment"),
                                            FusionI18n::text("Name:"), QLineEdit::Normal, {}, &ok);
    if (ok && model.createPrefix(name)) prefixList->setCurrentRow(prefixChoice->currentIndex());
}

void Page::importPrefix() {
    const auto folder = QFileDialog::getExistingDirectory(this, FusionI18n::text("Import Proton environment"),
                                                           text(model.config.prefixes_root));
    if (!folder.isEmpty() && model.importPrefix(folder)) prefixList->setCurrentRow(prefixChoice->currentIndex());
}

void Page::refreshPrefixManager(bool selectActive) {
    const auto previous = prefixList->currentIndex().data(PrefixPath).toString();
    const QSignalBlocker block(prefixList);
    prefixList->clear();
    int selected = prefixChoice->currentIndex();
    for (const auto &prefix : model.prefixes) {
        const auto path = text(prefix.path);
        auto *item = new QListWidgetItem(icon(prefix.custom ? "drive-harddisk" : "steam", QStyle::SP_DriveHDIcon),
                                         text(prefix.name), prefixList);
        item->setSizeHint(prefixList->gridSize());
        item->setData(PrefixPath, path);
        item->setData(RegisteredPrefix, prefix.custom);
        item->setToolTip(text(prefix.name) + "\n" + path);
        if (!selectActive && path == previous) selected = prefixList->row(item);
    }
    prefixList->setCurrentRow(selected);
    selectManagedPrefix();
}

void Page::selectManagedPrefix() {
    auto *item = prefixList->currentItem();
    if (item && !item->isSelected()) item = nullptr;
    const auto path = item ? item->data(PrefixPath).toString() : QString();
    const auto target = item ? model.prefixDeletionTarget(path.toStdString()) : QString();
    if (item) item->setData(DeletionTarget, target);
    const bool registered = item && item->data(RegisteredPrefix).toBool();
    const bool forgetOnly = registered && target.isEmpty();
    const auto label = FusionI18n::text(forgetOnly ? "Remove from list…" : "Delete prefix…");
    prefixRemove->setText(label);
    prefixRemove->setAccessibleName(label);
    prefixRemove->setToolTip(label);
    prefixRemove->setEnabled(!model.busy() && (registered || !target.isEmpty()));
    if (!item) prefixDetails->setText(prefixList->count() ? QString() : FusionI18n::text("Create or import a prefix to get started."));
    else if (!registered && target.isEmpty()) prefixDetails->setText(FusionI18n::text("Steam manages this prefix.") + "\n" + path);
    else prefixDetails->setText(path);
}

void Page::removeSelectedPrefix() {
    const auto *item = prefixList->currentItem();
    if (!item || !item->isSelected() || !prefixRemove->isEnabled()) return;
    const auto path = item->data(PrefixPath).toString().toStdString();
    const auto target = item->data(DeletionTarget).toString();
    const auto title = FusionI18n::text(target.isEmpty() ? "Remove from list" : "Delete prefix");
    QMessageBox prompt(QMessageBox::Warning, title, {}, QMessageBox::Cancel, this);
    prompt.setTextFormat(Qt::PlainText);
    prompt.setText(FusionI18n::text(target.isEmpty() ? "Remove “%1” from the environment list?" :
                                                       "Permanently delete “%1”?").arg(item->text()));
    prompt.setInformativeText(target.isEmpty()
        ? FusionI18n::text("This removes its library shortcuts and keeps the files on disk.") + "\n\n" + text(path)
        : FusionI18n::text("This deletes all apps, saves and other files stored in the folder below, and removes this prefix’s library shortcuts.") + "\n\n" + target);
    auto *remove = prompt.addButton(title, QMessageBox::DestructiveRole);
    prompt.setDefaultButton(QMessageBox::Cancel);
    prompt.setEscapeButton(QMessageBox::Cancel);
    prompt.exec();
    if (prompt.clickedButton() == remove) model.removePrefix(path, target);
}
}
