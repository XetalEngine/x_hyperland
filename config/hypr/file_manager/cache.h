#pragma once
#include "appearance.h"
#include "window.h"
#include <QLocalServer>
#include <QLocalSocket>

// A prepared normal browser, separate from the required folder-routing service.
class FilesCache : public QObject {
public:
  explicit FilesCache(QObject *parent = nullptr);
  bool listen(const QString &endpoint);
  void request(const QJsonObject &request);
  void maintain();
private:
  QLocalServer server;
  QTimer timer;
  Fusion::Appearance appearance;
  QPointer<FilesWindow> prepared;
  QList<QPointer<FilesWindow>> opened;
  bool enabled() const;
};

int runCachedFiles(QApplication &app, const QStringList &paths, bool computer, bool preload);
