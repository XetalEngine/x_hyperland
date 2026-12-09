#pragma once
#include "core.h"
#include <KFileItem>
#include <QWidget>
#include <functional>
class QListWidget;
class QMenu;
namespace Fusion {
class MenuEditor : public QWidget {
public:
  MenuEditor(const Preferences &preferences, const QString &scope, QWidget *parent = nullptr);
  QList<QVariantMap> entries() const;
private:
  QListWidget *list;
};
void customizeMenu(Preferences &preferences, QWidget *parent = nullptr, const QString &scope = "menu");
void menuSection(QMenu *menu, const QString &id);
bool isArchive(const KFileItem &item);
void addIsoAction(QMenu *menu, const KFileItemList &items, const QString &label, QObject *owner,
                  const std::function<void(const QString &)> &message);
bool launchArchive(const QString &operation, const QList<QUrl> &files, const QUrl &directory,
    const std::function<void(const QString &)> &message);
void addArchiveActions(QMenu *menu, const KFileItemList &items, bool compress, bool extract,
    QObject *owner, const QUrl &directory,
    const std::function<void(const QString &)> &message, const std::function<bool()> &guard = {});
void emptyTrash(QWidget *parent = nullptr, const std::function<void()> &finished = {});
}
