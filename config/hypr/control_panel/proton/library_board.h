#pragma once
#include <QScrollArea>
#include <QHash>
#include <QIcon>
#include <QTimer>
#include <functional>

class QAction;
class QGridLayout;
class QListWidgetItem;
class QMenu;
class QMimeData;
struct Shortcut;

namespace XetalProton {
class Controller;
class LibraryGrid;
class GroupStrip;
class LibrarySection;

class LibraryBoard final : public QScrollArea {
    Q_OBJECT
public:
    LibraryBoard(Controller &model, std::function<QIcon(const Shortcut &)> icon, QWidget *parent = nullptr);
    void refresh();
    int filter(const QString &query);
    int appCount() const { return apps.size(); }
    bool hasGroups() const { return sections.size() > 1; }
    QString selectedApp() const;
    void updateIcon(const QString &id, const QIcon &icon);
    void setRemoveAction(QAction *action);
    void addGroup();
    void populateMoveMenu(QMenu *menu);
    QString groupAt(const QPoint &globalPosition) const;
signals:
    void appSelected();
    void appActivated(const QString &id);
    void appMenuRequested(const QPoint &globalPosition);
    void groupCreated();
protected:
    void resizeEvent(QResizeEvent *event) override;
    void dragEnterEvent(QDragEnterEvent *event) override;
    void dragMoveEvent(QDragMoveEvent *event) override;
    void dragLeaveEvent(QDragLeaveEvent *event) override;
    void dropEvent(QDropEvent *event) override;
private:
    friend class LibraryGrid;
    friend class GroupStrip;
    Controller &model;
    std::function<QIcon(const Shortcut &)> appIcon;
    QGridLayout *groupsLayout;
    QList<LibrarySection *> sections;
    QHash<QString, QListWidgetItem *> apps;
    QAction *removeAction = nullptr;
    QString selected;
    bool rebuilding = false;
    int columnCount = 0;
    int sectionWidth = 0;
    QFrame *dropMarker;
    QTimer scrollTimer;
    const QByteArray dragToken;
    QPoint dragPosition;
    bool draggingGroup = false;
    LibrarySection *makeSection(const QString &id);
    LibrarySection *sectionAt(const QPoint &globalPosition) const;
    void arrange(bool force = false);
    void select(QListWidgetItem *item);
    bool moveApp(const QString &id, const QString &group, const QString &before = {});
    void revealApp(QListWidgetItem *item);
    bool navigate(QListWidgetItem *origin, int key);
    void backgroundMenu(const QPoint &position);
    void renameGroup(const QString &id);
    void groupMenu(const QString &id, const QPoint &position);
    void beginDrag(bool group, const QString &id, const QPixmap &pixmap, const QPoint &hotspot);
    struct Target { LibrarySection *section = nullptr; QString before; QRect marker; };
    bool ownsDrag(const QMimeData *mime) const;
    Target targetAt(const QPoint &position, bool group) const;
    void markDrop(const Target &target);
    void clearDrop();
};
}
