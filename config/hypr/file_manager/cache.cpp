#include "cache.h"
#include <KWindowSystem>
#include <QCryptographicHash>
#include <QLockFile>
#include <sys/stat.h>

namespace {
QString socketNameFor(const QByteArray &executable) {
  struct stat file{};
  if (::stat(executable.constData(), &file) != 0) return {};
  // Same short name as session_ui.ram_cache.socket_name, even when an update
  // has replaced the installed path while this process is still running.
  const auto id = QByteArray::number(quint64(file.st_dev)) + ':' + QByteArray::number(quint64(file.st_ino));
  return "ff-" + QString::fromLatin1(QCryptographicHash::hash(id, QCryptographicHash::Sha256).toHex().left(14));
}

const QString &runningSocketName() {
  static const auto name = socketNameFor("/proc/self/exe");
  return name;
}
}

FilesCache::FilesCache(QObject *parent) : QObject(parent) {
  server.setSocketOptions(QLocalServer::UserAccessOption);
  connect(&server, &QLocalServer::newConnection, this, [this] {
    while (server.hasPendingConnections()) {
      auto *peer = server.nextPendingConnection();
      auto receive = [this, peer] {
        if (peer->bytesAvailable() > 65536) { peer->disconnectFromServer(); return; }
        if (!peer->canReadLine()) return;
        const auto document = QJsonDocument::fromJson(peer->readLine(65537));
        if (document.isObject()) { peer->write("ok\n"); peer->flush(); request(document.object()); }
        peer->disconnectFromServer();
      };
      connect(peer, &QLocalSocket::readyRead, this, receive);
      connect(peer, &QLocalSocket::disconnected, peer, &QObject::deleteLater);
      receive();
    }
  });
  timer.setInterval(500);
  connect(&timer, &QTimer::timeout, this, &FilesCache::maintain);
  timer.start();
}

bool FilesCache::enabled() const {
  const auto root = Fusion::root();
  if (QFileInfo::exists(root+"/control_center/state/ram-cache/files.off")) return false;
  const auto installed = socketNameFor(QFile::encodeName(root+"/file_manager/.build/xetal-files"));
  return installed.isEmpty() || installed == runningSocketName();
}

bool FilesCache::listen(const QString &endpoint) {
  QLocalServer::removeServer(endpoint);
  return server.listen(endpoint);
}

void FilesCache::maintain() {
  opened.removeIf([](const auto &window) { return window.isNull(); });
  if (enabled()) {
    if (!prepared && opened.isEmpty())
      prepared = new FilesWindow(Fusion::computerUrl(), true, {}, {}, &appearance);
    return;
  }
  if (prepared) delete prepared.data();
  if (!opened.isEmpty() || qApp->property("fusionActiveJobs").toInt() > 0) return;
  for (auto *widget : QApplication::topLevelWidgets()) if (widget->isVisible()) return;
  qApp->quit();
}

void FilesCache::request(const QJsonObject &request) {
  if (request["preload"].toBool() || request["release_if_idle"].toBool()) { maintain(); return; }
  if (!request["paths"].isArray() || !QDir::isAbsolutePath(request["cwd"].toString())) return;
  const auto paths = request["paths"].toArray();
  for (const auto &path : paths) if (!path.isString()) return;
  const auto base = QUrl::fromLocalFile(request["cwd"].toString()+"/");
  const auto first = paths.isEmpty() || request["computer"].toBool()
      ? Fusion::computerUrl() : Fusion::userUrl(paths.first().toString(), base);
  FilesWindow *window = prepared.data();
  prepared.clear();
  if (window) {
    window->browser()->navigate(first);
  } else {
    window = new FilesWindow(first, true, {}, {}, &appearance);
  }
  opened.append(window);
  for (int i = 1; i < paths.size(); ++i) window->openLocation(Fusion::userUrl(paths[i].toString(), base), true);
  window->show();
  window->raise();
  const auto token = request["activationToken"].toString();
  if (token.isEmpty()) {
    window->activateWindow();
  } else {
    // Use the click's Wayland activation grant once its window has a surface.
    auto activate = [window, token] {
      if (!window->isVisible() || !window->windowHandle()) return;
      KWindowSystem::setCurrentXdgActivationToken(token);
      KWindowSystem::activateWindow(window->windowHandle());
    };
    if (appearance.isInitialized()) activate();
    else connect(&appearance, &Fusion::Appearance::initialized, window, activate, Qt::SingleShotConnection);
  }
}

int runCachedFiles(QApplication &app, const QStringList &paths, bool computer, bool preload) {
  const auto signature = qEnvironmentVariable("HYPRLAND_INSTANCE_SIGNATURE");
  const auto runtime = qEnvironmentVariable("XDG_RUNTIME_DIR");
  if (signature.isEmpty() || signature.contains('/') || runtime.isEmpty()) return 1;
  const auto instance = runtime+"/hypr/"+signature;
  QLocalSocket lifetime;
  lifetime.connectToServer(instance+"/.socket2.sock");
  if (!lifetime.waitForConnected(1500)) return 1;
  if (runningSocketName().isEmpty()) return 1;
  const auto endpoint = instance+'/'+runningSocketName();
  QJsonObject request{{"paths", QJsonArray::fromStringList(paths)}, {"cwd", QDir::currentPath()},
                      {"computer", computer}, {"preload", preload}};
  request["activationToken"] = qEnvironmentVariable("XDG_ACTIVATION_TOKEN");
  QLockFile lock(instance+"/fusion-files-startup.lock");
  if (!lock.tryLock(5000)) return 1;
  QLocalSocket existing;
  existing.connectToServer(endpoint);
  if (existing.waitForConnected(150)) {
    existing.write(QJsonDocument(request).toJson(QJsonDocument::Compact)+"\n");
    existing.waitForBytesWritten(1000);
    return 0;
  }
  FilesCache cache;
  if (!cache.listen(endpoint)) return 1;
  lock.unlock();
  app.setQuitOnLastWindowClosed(false);
  // Explicit idle/job checks own retirement; a completed KIO job must not
  // terminate a prepared browser. Ordinary uncached windows keep quit locks.
  app.setQuitLockEnabled(false);
  QObject::connect(&lifetime, &QLocalSocket::readyRead, &lifetime, [&] { lifetime.readAll(); });
  QObject::connect(&lifetime, &QLocalSocket::disconnected, &app, &QApplication::quit);
  cache.request(request);
  return app.exec();
}
