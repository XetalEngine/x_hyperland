#pragma once
#include <KJob>
#include <KFileItem>
#include <QtCore>
#include <QPointer>
class QWidget;
namespace Fusion {
// KIO's Trash accepts local file URLs only. Other locations need an explicit
// permanent-deletion choice, including items already in trash:/.
bool requiresPermanentRemoval(const QList<QUrl> &urls);

class RemovalJob : public KJob {
  Q_OBJECT
public:
  RemovalJob(const QList<QUrl> &urls, bool permanent, QWidget *window);
  RemovalJob(const KFileItemList &items, const QString &operation, QWidget *window);
  void start() override;
signals:
  void removed(const QList<QUrl> &urls);
private:
  QList<QUrl> urls;
  QString operation;
  bool started = false;
  bool removalStarted = false;
  bool finished = false;
  QPointer<QWidget> window;
  QJsonArray snapshots;
  QProcess process;
  void beginRemoval();
  void authenticate(int error, const QString &message);
  void complete(int error, const QString &message);
};
}
