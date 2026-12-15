#include "network_open.h"
#include "core.h"
#include "transfer_view.h"
#include "../language/translation.hpp"
#include <KFileUtils>
#include <KIO/FileCopyJob>
#include <KMountPoint>
#include <KIO/JobUiDelegateFactory>
#include <KJobWidgets>
#include <QWidget>
#include <cerrno>
#include <fcntl.h>
#include <cstdio>
#include <unistd.h>
#include <system_error>

namespace Fusion {
NetworkOpenOptions NetworkOpenOptions::read(const QSettings &settings) {
  NetworkOpenOptions options;
  options.folder = settings.value(folderKey).toString();
  options.thresholdMB = qBound(0, settings.value(thresholdKey, options.thresholdMB).toInt(), 1000000);
  return options;
}

bool NetworkOpenOptions::isNetworkFile(const QUrl &url) {
  static const QSet<QString> protocols{"smb", "cifs", "nfs", "sftp", "fish", "ftp", "ftps",
      "webdav", "webdavs", "dav", "davs", "http", "https", "afc", "mtp", "gdrive"};
  if (!url.isLocalFile()) return protocols.contains(url.scheme());
  const auto mount = KMountPoint::currentMountPoints().findByPath(url.toLocalFile());
  return mount && (mount->isOnNetwork() || mount->mountType() == "fuse.kio-fuse" ||
                   mount->mountType() == "fuse.gvfsd-fuse" || mount->mountType() == "fuse.rclone");
}

bool NetworkOpenOptions::needsCopy(const QUrl &url, qint64 size, bool acceptsUrls) const {
  return isNetworkFile(url) && ((!url.isLocalFile() && !acceptsUrls) || size < 0 || !thresholdMB || size > qint64(thresholdMB) * 1000000);
}

NetworkOpenJob::NetworkOpenJob(const QList<QUrl> &urls, const QHash<QUrl, qint64> &sizes,
    const NetworkOpenOptions &options, bool acceptsUrls, QWidget *window, QObject *parent)
    : KJob(parent), files(urls), sizes(sizes), options(options), acceptsUrls(acceptsUrls), window(window) {
  setCapabilities(Killable);
}
void NetworkOpenJob::start() { next(); }

void NetworkOpenJob::next() {
  while (index < files.size() && !options.needsCopy(files[index], sizes.value(files[index], -1), acceptsUrls))
    ++index;
  if (index == files.size()) { emitResult(); return; }

  const auto source = files[index];
  const auto filename = source.fileName(QUrl::FullyDecoded);
  if (!validName(filename)) { fail(KIO::ERR_WORKER_DEFINED, FusionI18n::text("This network file has no usable filename.")); return; }
  const QDir folder(options.folder.isEmpty() ? QDir::tempPath() : options.folder);
  auto staging = std::make_unique<QTemporaryDir>(folder.filePath(".fusion-files-open-XXXXXX"));
  if (!folder.isAbsolute() || !staging->isValid()) {
    fail(KIO::ERR_WORKER_DEFINED, FusionI18n::text("Could not create a temporary folder in %1.").arg(folder.path()));
    return;
  }
  const QString path = staging->filePath(filename);
  temporaryFiles.push_back(std::move(staging));
  copy = KIO::file_copy(source, QUrl::fromLocalFile(path), 0600, KIO::HideProgressInfo);
  const auto size = sizes.value(source, -1);
  if (size >= 0) copy->setSourceSize(size);
  KJobWidgets::setWindow(copy, window);
  copy->setUiDelegate(KIO::createDefaultJobUiDelegate(KJobUiDelegate::AutoHandlingDisabled, window));
  QVariantMap progress{{"title", FusionI18n::text("Downloading to open")}, {"currentFile", filename}, {"operation", "copy"},
      {"immediate", size < 0 || size > qint64(options.thresholdMB) * 1000000},
      {"descriptionValue1", source.adjusted(QUrl::RemoveUserInfo | QUrl::RemoveQuery | QUrl::RemoveFragment).toDisplayString()},
      {"descriptionValue2", options.folder.isEmpty() ? path : folder.filePath(filename)}};
  if (size >= 0) progress["totalBytes"] = size;
  new TransferView(copy, progress);
  connect(copy, &KJob::result, this, [this, folder, filename, path](KJob *job) {
    copy.clear();
    if (job->error()) { fail(job->error(), job->errorString()); return; }
    const QFileInfo received(path);
    if (!received.isFile() || received.isSymLink()) {
      fail(KIO::ERR_WORKER_DEFINED, FusionI18n::text("Could not save %1.").arg(filename));
      return;
    }
    QString destination = path;
    if (!options.folder.isEmpty()) {
      // Publish the completed file atomically. Two windows may finish the same name at once.
      const auto from = QFile::encodeName(path);
      QString name = filename;
      for (;;) {
        destination = folder.filePath(name);
        const auto to = QFile::encodeName(destination);
        if (::renameat2(AT_FDCWD, from.constData(), AT_FDCWD, to.constData(), RENAME_NOREPLACE) == 0) break;
        int error = errno;
        if (error == ENOSYS || error == EOPNOTSUPP || error == EINVAL) {
          if (::link(from.constData(), to.constData()) == 0) break; // The staging directory removes its link.
          error = errno;
        }
        if (error != EEXIST) {
          fail(KIO::ERR_WORKER_DEFINED, FusionI18n::text("Could not save %1.").arg(destination) + ' ' +
               QString::fromStdString(std::system_category().message(error)));
          return;
        }
        name = KFileUtils::makeSuggestedName(name);
      }
      temporaryFiles.pop_back();
    }
    files[index++] = QUrl::fromLocalFile(destination);
    next();
  });
}

void NetworkOpenJob::finishOpening(bool launched) {
  if (launched)
    for (const auto &directory : temporaryFiles) directory->setAutoRemove(false);
  temporaryFiles.clear();
}

void NetworkOpenJob::fail(int code, const QString &message) {
  finishOpening(false);
  setError(code);
  setErrorText(message);
  emitResult();
}

bool NetworkOpenJob::doKill() {
  if (copy && !copy->kill(KJob::Quietly)) return false;
  finishOpening(false);
  return true;
}
}
