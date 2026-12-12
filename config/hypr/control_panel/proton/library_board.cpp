#include "library_board.h"
#include "controller.h"
#include "../../language/translation.hpp"
#include <QtWidgets>
#include <algorithm>
#include <limits>

namespace XetalProton {
using FusionI18n::text;
namespace {
constexpr auto appMime = "application/x-hyperfusion-proton-app";
constexpr auto groupMime = "application/x-hyperfusion-proton-group";
constexpr auto libraryMime = "application/x-hyperfusion-proton-library";
constexpr int sectionGap = 14;
constexpr int tilesPerRow = 3;
QPoint dropPoint(const QDropEvent *event) {
#if QT_VERSION >= QT_VERSION_CHECK(6, 0, 0)
    return event->position().toPoint();
#else
    return event->pos();
#endif
}
}

class LibraryTile final : public QStyledItemDelegate {
public:
    using QStyledItemDelegate::QStyledItemDelegate;
    void paint(QPainter *painter, const QStyleOptionViewItem &option, const QModelIndex &index) const override {
        painter->save();
        painter->setRenderHint(QPainter::Antialiasing);
        const QRect tile = option.rect.adjusted(3, 3, -3, -3);
        const bool selected = option.state.testFlag(QStyle::State_Selected);
        const bool hover = option.state.testFlag(QStyle::State_MouseOver);
        const auto accent = option.palette.highlight().color();
        QColor fill = selected || hover ? accent : option.palette.alternateBase().color();
        fill.setAlpha(selected ? 86 : hover ? 46 : 145);
        painter->setBrush(fill);
        painter->setPen(QPen(selected || hover ? accent : option.palette.mid().color(), selected ? 2 : 1));
        painter->drawRoundedRect(QRectF(tile).adjusted(1, 1, -1, -1), 7, 7);

        const auto label = index.data().toString();
        const int width = std::max(1, tile.width() - 12);
        QTextLayout layout(label, option.font);
        QTextOption wrap;
        wrap.setWrapMode(QTextOption::WrapAtWordBoundaryOrAnywhere);
        layout.setTextOption(wrap);
        layout.beginLayout();
        auto line = layout.createLine();
        if (line.isValid()) line.setLineWidth(width);
        const int firstLength = line.isValid() ? line.textLength() : 0;
        layout.endLayout();
        const bool twoLines = firstLength < label.size();
        const auto &fm = option.fontMetrics;
        const auto icon = index.data(Qt::DecorationRole).value<QIcon>();
        const QSize size = option.decorationSize;
        const int top = tile.top() + (tile.height() - size.height() - 4 - fm.height() * (twoLines ? 2 : 1)) / 2;
        icon.paint(painter, QRect(tile.center().x() - size.width() / 2, top, size.width(), size.height()));
        QRect text(tile.x() + 6, top + size.height() + 4, width, fm.height());
        painter->setPen(option.palette.text().color());
        painter->setFont(option.font);
        painter->drawText(text, Qt::AlignCenter, label.left(firstLength).trimmed());
        if (twoLines)
            painter->drawText(text.translated(0, fm.height()), Qt::AlignCenter,
                              fm.elidedText(label.mid(firstLength).trimmed(), Qt::ElideRight, width));
        painter->restore();
    }
};

class LibraryGrid final : public QListWidget {
public:
    explicit LibraryGrid(LibraryBoard *board) : board(board) {
        setObjectName("protonShortcuts");
        setViewMode(IconMode);
        setItemDelegate(new LibraryTile(this));
        setMouseTracking(true);
        setUniformItemSizes(true);
        setSpacing(0);
        setResizeMode(Adjust);
        setMovement(Static);
        setWordWrap(true);
        setTextElideMode(Qt::ElideRight);
        setSelectionMode(SingleSelection);
        setFrameShape(NoFrame);
        setVerticalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
        setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
        setDragEnabled(true);
        setAcceptDrops(false);
        viewport()->setAcceptDrops(false);
    }
    void fitRows(int count) {
        visibleApps = count;
        // QListView's icon layout uses the inclusive right edge for wrapping.
        const int columns = std::max(1, viewport()->rect().right() / std::max(1, gridSize().width()));
        const int rows = (visibleApps + columns - 1) / columns;
        const int height = std::max(1, rows * gridSize().height() + 2 * frameWidth());
        if (minimumHeight() != height) setFixedHeight(height);
    }
protected:
    void resizeEvent(QResizeEvent *event) override {
        QListWidget::resizeEvent(event);
        fitRows(visibleApps);
    }
    void wheelEvent(QWheelEvent *event) override { event->ignore(); }
    void keyPressEvent(QKeyEvent *event) override {
        if (board->hasGroups() && event->modifiers() == Qt::NoModifier && board->navigate(currentItem(), event->key()))
            return;
        QListWidget::keyPressEvent(event);
    }
    void startDrag(Qt::DropActions) override {
        auto *item = currentItem();
        if (!item || !item->isSelected()) return;
        const auto pixmap = item->icon().pixmap(iconSize());
        board->beginDrag(false, item->data(Qt::UserRole).toString(), pixmap, pixmap.rect().center());
    }
private:
    LibraryBoard *board;
    int visibleApps = 0;
};

class GroupStrip final : public QFrame {
public:
    GroupStrip(LibraryBoard *board, const QString &id) : board(board), id(id) {
        setObjectName("protonGroupStrip");
        auto *row = new QHBoxLayout(this);
        row->setContentsMargins(9, 2, 4, 2);
        label = new QLabel;
        label->setTextFormat(Qt::PlainText);
        label->setAttribute(Qt::WA_TransparentForMouseEvents);
        label->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
        row->addWidget(label, 1);
        options = new QToolButton;
        options->setText(QStringLiteral("⋯"));
        options->setFixedSize(28, 24);
        setMinimumHeight(std::max(30, fontMetrics().height() + 6));
        row->addWidget(options);
        if (id.isEmpty()) { options->hide(); return; }
        setCursor(Qt::OpenHandCursor);
        setToolTip(text("Drag this title to move the group · Double-click to rename"));
        options->setToolTip(text("Rename, move or remove group"));
        connect(options, &QToolButton::clicked, this, [this] {
            this->board->groupMenu(this->id, options->mapToGlobal(options->rect().bottomLeft()));
        });
        setContextMenuPolicy(Qt::CustomContextMenu);
        connect(this, &QWidget::customContextMenuRequested, this, [this](QPoint point) {
            this->board->groupMenu(this->id, mapToGlobal(point));
        });
    }
    void setTitle(const QString &title) {
        label->setText(id.isEmpty() ? title : QStringLiteral("⠿  ") + title);
        setAccessibleName(title);
        options->setAccessibleName(text("Options for ") + title);
    }
protected:
    void mousePressEvent(QMouseEvent *event) override {
        if (event->button() == Qt::LeftButton) origin = event->pos();
        QFrame::mousePressEvent(event);
    }
    void mouseMoveEvent(QMouseEvent *event) override {
        if (!id.isEmpty() && (event->buttons() & Qt::LeftButton)
            && (event->pos() - origin).manhattanLength() >= QApplication::startDragDistance())
            board->beginDrag(true, id, grab(), origin);
    }
    void mouseDoubleClickEvent(QMouseEvent *event) override {
        if (event->button() == Qt::LeftButton && !id.isEmpty()) board->renameGroup(id);
    }
private:
    LibraryBoard *board;
    QString id;
    QLabel *label;
    QToolButton *options;
    QPoint origin;
};

class LibrarySection final : public QWidget {
public:
    LibrarySection(LibraryBoard *board, const QString &id) : QWidget(board->widget()), id(id) {
        setProperty("libraryGroup", id);
        auto *layout = new QVBoxLayout(this);
        layout->setContentsMargins(0, 0, 0, 0);
        layout->setSpacing(4);
        strip = new GroupStrip(board, id);
        grid = new LibraryGrid(board);
        empty = new QLabel(text("Drag apps here"));
        empty->setObjectName("protonGroupEmpty");
        empty->setAlignment(Qt::AlignCenter);
        empty->setMinimumHeight(64);
        layout->addWidget(strip);
        layout->addWidget(grid);
        layout->addWidget(empty);
    }
    const QString id;
    GroupStrip *strip;
    LibraryGrid *grid;
    QLabel *empty;
};

LibraryBoard::LibraryBoard(Controller &model, std::function<QIcon(const Shortcut &)> icon, QWidget *parent)
    : QScrollArea(parent), model(model), appIcon(std::move(icon)), dragToken(QUuid::createUuid().toRfc4122()) {
    setObjectName("protonLibraryBoard");
    setWidgetResizable(true);
    setFrameShape(NoFrame);
    setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    setAcceptDrops(true);
    auto *canvas = new QWidget;
    canvas->setObjectName("protonLibraryCanvas");
    auto *layout = new QVBoxLayout(canvas);
    layout->setContentsMargins(0, 0, 0, 0);
    groupsLayout = new QGridLayout;
    groupsLayout->setSpacing(sectionGap);
    groupsLayout->setAlignment(Qt::AlignLeft | Qt::AlignTop);
    layout->addLayout(groupsLayout);
    layout->addStretch();
    setWidget(canvas);
    setContextMenuPolicy(Qt::CustomContextMenu);
    connect(this, &QWidget::customContextMenuRequested, this, [this](const QPoint &point) {
        backgroundMenu(viewport()->mapToGlobal(point));
    });
    dropMarker = new QFrame(viewport());
    dropMarker->setAttribute(Qt::WA_TransparentForMouseEvents);
    dropMarker->setStyleSheet("background: transparent; border: 2px solid palette(highlight); border-radius: 4px;");
    dropMarker->hide();
    scrollTimer.setInterval(40);
    connect(&scrollTimer, &QTimer::timeout, this, [this] {
        if (!viewport()->rect().contains(dragPosition)) return;
        const int step = dragPosition.y() < 28 ? -20 : dragPosition.y() > viewport()->height() - 28 ? 20 : 0;
        if (step) {
            auto *bar = verticalScrollBar();
            const int old = bar->value();
            bar->setValue(old + step);
            if (old != bar->value()) markDrop(targetAt(dragPosition, draggingGroup));
        }
    });
}

LibrarySection *LibraryBoard::makeSection(const QString &id) {
    auto *section = new LibrarySection(this, id);
    auto *grid = section->grid;
    if (removeAction) grid->addAction(removeAction);
    connect(grid, &QListWidget::itemSelectionChanged, this, [this, grid] {
        if (rebuilding) return;
        const auto items = grid->selectedItems();
        if (!items.isEmpty()) {
            select(items.front());
            revealApp(items.front());
        } else if (auto *previous = apps.value(selected); previous && previous->listWidget() == grid) {
            select(nullptr);
        }
    });
    connect(grid, &QListWidget::itemDoubleClicked, this, [this](QListWidgetItem *item) {
        emit appActivated(item->data(Qt::UserRole).toString());
    });
    for (const auto key : {Qt::Key_Return, Qt::Key_Enter}) {
        auto *shortcut = new QShortcut(QKeySequence(key), grid);
        shortcut->setContext(Qt::WidgetShortcut);
        connect(shortcut, &QShortcut::activated, this, [this, grid] {
            if (auto *item = grid->currentItem(); item && item->isSelected())
                emit appActivated(item->data(Qt::UserRole).toString());
        });
    }
    grid->setContextMenuPolicy(Qt::CustomContextMenu);
    connect(grid, &QWidget::customContextMenuRequested, this, [this, grid](QPoint point) {
        if (auto *item = grid->itemAt(point)) {
            select(item);
            emit appMenuRequested(grid->viewport()->mapToGlobal(point));
        } else {
            backgroundMenu(grid->viewport()->mapToGlobal(point));
        }
    });
    return section;
}

void LibraryBoard::refresh() {
    rebuilding = true;
    QHash<QString, LibrarySection *> old;
    for (auto *section : sections) old.insert(section->id, section);
    sections.clear();
    apps.clear();
    QHash<QString, LibrarySection *> byGroup;
    const int size = std::clamp(model.config.icon_size, 32, 128);
    auto append = [&](const QString &id, const QString &title) {
        auto *section = old.take(id);
        if (!section) section = makeSection(id);
        section->strip->setTitle(title);
        auto *grid = section->grid;
        grid->clear();
        grid->setIconSize({size, size});
        grid->setGridSize({std::max(112, size + 30), size + 2 * grid->fontMetrics().height() + 20});
        grid->setAccessibleName(title);
        sections.append(section);
        byGroup.insert(id, section);
    };
    for (const auto &group : model.config.library_groups)
        if (group.prefix == model.current)
            append(QString::fromStdString(group.id), QString::fromStdString(group.title));
    append({}, text("Ungrouped"));
    for (auto *obsolete : old) {
        obsolete->hide();
        obsolete->deleteLater();
    }
    for (const auto &app : model.config.shortcuts) {
        if (app.prefix != model.current) continue;
        auto *section = byGroup.value(QString::fromStdString(app.library_group), sections.last());
        auto *item = new QListWidgetItem(appIcon(app), QString::fromStdString(app.name), section->grid);
        item->setSizeHint(section->grid->gridSize());
        const auto id = QString::fromStdString(app.id);
        item->setData(Qt::UserRole, id);
        item->setToolTip(item->text() + "\n" + QString::fromStdString(app.exe));
        apps.insert(id, item);
    }
    rebuilding = false;
}

int LibraryBoard::filter(const QString &query) {
    int visible = 0;
    QListWidgetItem *first = nullptr;
    for (auto *section : sections) {
        auto *grid = section->grid;
        const QSignalBlocker block(grid);
        int matches = 0;
        for (int i = 0; i < grid->count(); ++i) {
            auto *item = grid->item(i);
            const bool match = item->text().contains(query, Qt::CaseInsensitive);
            item->setHidden(!match);
            if (match) {
                ++matches;
                if (!first) first = item;
            }
        }
        visible += matches;
        section->setVisible(matches || query.isEmpty());
        section->strip->setVisible(hasGroups());
        section->empty->setVisible(!matches && hasGroups());
        grid->setVisible(matches > 0);
        grid->fitRows(matches);
    }
    arrange(true);
    auto *item = apps.value(selected);
    select(item && !item->isHidden() ? item : first);
    return visible;
}

void LibraryBoard::select(QListWidgetItem *item) {
    auto *previous = apps.value(selected);
    if (previous && previous != item) {
        const QSignalBlocker block(previous->listWidget());
        previous->listWidget()->setCurrentItem(nullptr, QItemSelectionModel::Clear);
    }
    selected = item ? item->data(Qt::UserRole).toString() : QString();
    if (item) {
        const QSignalBlocker block(item->listWidget());
        item->listWidget()->setCurrentItem(item, QItemSelectionModel::ClearAndSelect);
    }
    emit appSelected();
}

void LibraryBoard::revealApp(QListWidgetItem *item) {
    auto *grid = item->listWidget();
    const auto rect = grid->visualItemRect(item);
    const auto center = grid->viewport()->mapTo(widget(), rect.center());
    ensureVisible(center.x(), center.y(), 0, rect.height() / 2);
}

bool LibraryBoard::navigate(QListWidgetItem *origin, int key) {
    if (!origin || (key != Qt::Key_Left && key != Qt::Key_Right && key != Qt::Key_Up && key != Qt::Key_Down)) return false;
    auto center = [this](QListWidgetItem *item) {
        auto *grid = item->listWidget();
        return grid->viewport()->mapTo(widget(), grid->visualItemRect(item).center());
    };
    const QPoint start = center(origin);
    const bool horizontal = key == Qt::Key_Left || key == Qt::Key_Right;
    const int direction = (key == Qt::Key_Left || key == Qt::Key_Up) ? -1 : 1;
    int best = std::numeric_limits<int>::max();
    QListWidgetItem *next = nullptr;
    for (auto *item : apps) {
        if (item == origin || item->isHidden()) continue;
        const auto delta = center(item) - start;
        const int forward = direction * (horizontal ? delta.x() : delta.y());
        const int distance = forward + 3 * std::abs(horizontal ? delta.y() : delta.x());
        if (forward > 0 && distance < best) { best = distance; next = item; }
    }
    if (next) {
        next->listWidget()->setFocus();
        select(next);
        revealApp(next);
    }
    return true;
}

QString LibraryBoard::selectedApp() const {
    const auto *item = apps.value(selected);
    return item && item->isSelected() && !item->isHidden() ? selected : QString();
}

bool LibraryBoard::moveApp(const QString &id, const QString &group, const QString &before) {
    if (!model.moveApp(id.toStdString(), group.toStdString(), before.toStdString())) return false;
    if (auto *item = apps.value(id); item && !item->isHidden()) {
        item->listWidget()->setFocus();
        select(item);
        revealApp(item);
    }
    return true;
}

void LibraryBoard::updateIcon(const QString &id, const QIcon &icon) {
    if (auto *item = apps.value(id)) item->setIcon(icon);
}

void LibraryBoard::setRemoveAction(QAction *action) {
    removeAction = action;
    for (auto *section : sections) section->grid->addAction(action);
}

void LibraryBoard::resizeEvent(QResizeEvent *event) {
    QScrollArea::resizeEvent(event);
    arrange();
}

void LibraryBoard::arrange(bool force) {
    if (sections.isEmpty()) return;
    const int availableWidth = std::max(1, viewport()->width());
    const int tileWidth = sections.front()->grid->gridSize().width();
    const int across = std::clamp((availableWidth - 1) / tileWidth, 1, tilesPerRow);
    const int width = std::min(availableWidth, tileWidth * across + 1);
    const int available = (availableWidth + sectionGap) / (width + sectionGap);
    const int shown = std::count_if(sections.begin(), sections.end(), [](auto *s) { return !s->isHidden(); });
    const int columns = std::max(1, std::min(available, shown));
    if (!force && columns == columnCount && width == sectionWidth) return;
    while (auto *item = groupsLayout->takeAt(0)) delete item;
    columnCount = columns;
    sectionWidth = width;
    int i = 0;
    for (auto *section : sections) {
        if (section->isHidden()) continue;
        section->setFixedWidth(width);
        groupsLayout->addWidget(section, i / columns, i % columns, Qt::AlignTop);
        ++i;
    }
}

void LibraryBoard::addGroup() {
    if (model.current.empty()) return;
    bool accepted = false;
    const auto title = QInputDialog::getText(this, text("New group…"), text("Group title:"), QLineEdit::Normal, {}, &accepted);
    if (!accepted) return;
    const auto id = model.createGroup(title);
    if (id.empty()) return;
    emit groupCreated();
    for (auto *section : sections) {
        if (section->id.toStdString() == id) {
            widget()->layout()->activate();
            ensureWidgetVisible(section->strip);
            break;
        }
    }
}

void LibraryBoard::renameGroup(const QString &id) {
    for (auto *section : sections) {
        if (section->id != id || id.isEmpty()) continue;
        bool accepted = false;
        const auto name = QInputDialog::getText(this, text("Rename group"), text("Group title:"),
                                                QLineEdit::Normal, section->strip->accessibleName(), &accepted);
        if (accepted) model.renameGroup(id.toStdString(), name);
        return;
    }
}

void LibraryBoard::backgroundMenu(const QPoint &position) {
    if (model.current.empty()) return;
    QMenu menu(this);
    auto *create = menu.addAction(text("New group…"));
    if (menu.exec(position) == create) addGroup();
}

void LibraryBoard::groupMenu(const QString &id, const QPoint &position) {
    QStringList ids;
    for (auto *section : sections) ids.append(section->id);
    const int index = ids.indexOf(id);
    if (id.isEmpty() || index < 0) return;
    QMenu menu(this);
    auto *rename = menu.addAction(text("Rename group…"));
    auto *earlier = menu.addAction(text("Move up"));
    auto *later = menu.addAction(text("Move down"));
    earlier->setEnabled(index > 0);
    later->setEnabled(index + 2 < ids.size());
    menu.addSeparator();
    auto *remove = menu.addAction(text("Remove group · keep its apps"));
    auto *action = menu.exec(position);
    if (action == rename) renameGroup(id);
    if (action == earlier) model.moveGroup(id.toStdString(), ids.value(index - 1).toStdString());
    if (action == later) model.moveGroup(id.toStdString(), ids.value(index + 2).toStdString());
    if (action == remove) model.removeGroup(id.toStdString());
}

void LibraryBoard::populateMoveMenu(QMenu *menu) {
    menu->clear();
    const auto app = selectedApp();
    auto *item = apps.value(app);
    if (!item) return;
    for (auto *section : sections) {
        auto *action = menu->addAction(section->strip->accessibleName().replace('&', "&&"));
        action->setEnabled(item->listWidget() != section->grid);
        connect(action, &QAction::triggered, menu, [this, app, id = section->id] {
            moveApp(app, id);
        });
    }
}

LibrarySection *LibraryBoard::sectionAt(const QPoint &global) const {
    if (!viewport()->rect().contains(viewport()->mapFromGlobal(global))) return nullptr;
    for (auto *section : sections)
        if (section->isVisible() && section->rect().contains(section->mapFromGlobal(global))) return section;
    return nullptr;
}

QString LibraryBoard::groupAt(const QPoint &global) const {
    auto *section = sectionAt(global);
    return section ? section->id : QString();
}

void LibraryBoard::beginDrag(bool group, const QString &id, const QPixmap &pixmap, const QPoint &hotspot) {
    auto *drag = new QDrag(this);
    auto *mime = new QMimeData;
    mime->setData(libraryMime, dragToken);
    mime->setData(group ? groupMime : appMime, id.toUtf8());
    drag->setMimeData(mime);
    drag->setPixmap(pixmap);
    drag->setHotSpot(hotspot);
    drag->exec(Qt::MoveAction);
    clearDrop();
}

LibraryBoard::Target LibraryBoard::targetAt(const QPoint &position, bool group) const {
    const auto global = viewport()->mapToGlobal(position);
    auto *section = sectionAt(global);
    if (!section) return {};
    Target target{section, {}, QRect(section->strip->mapTo(viewport(), QPoint()), section->strip->size())};
    if (group) {
        int index = sections.indexOf(section);
        const QRect area(section->mapTo(viewport(), QPoint()), section->size());
        const bool horizontal = columnCount > 1;
        const bool after = !section->id.isEmpty() &&
            (horizontal ? position.x() > area.center().x() : position.y() > area.center().y());
        if (after) ++index;
        target.before = sections.at(index)->id;
        if (horizontal)
            target.marker = QRect(after ? area.right() - 3 : area.left(), area.top(), 4, area.height());
        else
            target.marker = QRect(area.left(), after ? area.bottom() - 3 : area.top(), area.width(), 4);
    } else {
        auto *grid = section->grid;
        const auto point = grid->viewport()->mapFromGlobal(global);
        auto *item = grid->isVisible() ? grid->itemAt(point) : nullptr;
        if (item) {
            auto rect = grid->visualItemRect(item);
            int row = grid->row(item);
            const bool after = point.x() > rect.center().x();
            if (after) {
                ++row;
                while (row < grid->count() && grid->item(row)->isHidden()) ++row;
            }
            if (row < grid->count()) target.before = grid->item(row)->data(Qt::UserRole).toString();
            const int x = after ? rect.right() - 3 : rect.left();
            target.marker = QRect(grid->viewport()->mapTo(viewport(), QPoint(x, rect.top())), QSize(4, rect.height()));
        } else if (section->strip->isHidden()) {
            target.marker = QRect(section->mapTo(viewport(), QPoint()), section->size());
        }
    }
    return target;
}

bool LibraryBoard::ownsDrag(const QMimeData *mime) const {
    return (mime->hasFormat(appMime) || mime->hasFormat(groupMime)) && mime->data(libraryMime) == dragToken;
}

void LibraryBoard::dragEnterEvent(QDragEnterEvent *event) {
    if (!ownsDrag(event->mimeData())) { event->ignore(); return; }
    draggingGroup = event->mimeData()->hasFormat(groupMime);
    dragPosition = dropPoint(event);
    event->setDropAction(Qt::MoveAction);
    event->accept();
    scrollTimer.start();
}

void LibraryBoard::markDrop(const Target &target) {
    if (!target.section) { dropMarker->hide(); return; }
    dropMarker->setGeometry(target.marker);
    dropMarker->show();
    dropMarker->raise();
}

void LibraryBoard::dragMoveEvent(QDragMoveEvent *event) {
    dragPosition = dropPoint(event);
    const auto target = targetAt(dragPosition, draggingGroup);
    markDrop(target);
    if (!target.section) { event->ignore(); return; }
    event->setDropAction(Qt::MoveAction);
    event->accept();
}

void LibraryBoard::clearDrop() {
    scrollTimer.stop();
    dropMarker->hide();
}

void LibraryBoard::dragLeaveEvent(QDragLeaveEvent *event) {
    clearDrop();
    event->accept();
}

void LibraryBoard::dropEvent(QDropEvent *event) {
    clearDrop();
    if (!ownsDrag(event->mimeData())) { event->ignore(); return; }
    const bool group = event->mimeData()->hasFormat(groupMime);
    const auto target = targetAt(dropPoint(event), group);
    if (!target.section) { event->ignore(); return; }
    const auto id = QString::fromUtf8(event->mimeData()->data(group ? groupMime : appMime));
    const bool saved = group ? model.moveGroup(id.toStdString(), target.before.toStdString())
                             : moveApp(id, target.section->id, target.before);
    if (!saved) { event->ignore(); return; }
    event->setDropAction(Qt::MoveAction);
    event->accept();
}
}
