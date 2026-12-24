#include "shortcut_icons.h"
#include <QDir>
#include <QFile>
#include <QPixmapCache>
#include <QSaveFile>
#include <QStandardPaths>
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>

namespace Fusion {
static QString shortcutIdentity(const QString &path, bool includeLaunchers) {
  struct statx info {};
  if (path.isEmpty() || statx(AT_FDCWD, QFile::encodeName(path).constData(), AT_SYMLINK_NOFOLLOW,
                             STATX_BASIC_STATS | STATX_BTIME, &info) != 0)
    return {};
  if (!S_ISLNK(info.stx_mode) && !(includeLaunchers && S_ISREG(info.stx_mode) && path.endsWith(".desktop", Qt::CaseInsensitive)))
    return {};
  // Shared with desktop_icons.py. Identify the link itself across renames, and
  // distinguish a new shortcut when a filesystem reuses an inode.
  const auto &stamp = (info.stx_mask & STATX_BTIME) ? info.stx_btime : info.stx_mtime;
  return QStringLiteral("%1-%2-%3-%4")
      .arg(makedev(info.stx_dev_major, info.stx_dev_minor)).arg(info.stx_ino).arg(stamp.tv_sec).arg(stamp.tv_nsec);
}
QString shortcutIconFile(const QString &path) {
  const auto id = shortcutIdentity(path, false);
  return id.isEmpty() ? QString() : QStandardPaths::writableLocation(QStandardPaths::GenericDataLocation) + "/hyperfusion/shortcut-icons/" + id + ".png";
}
QString shortcutSettingsFile(const QString &path) {
  const auto id = shortcutIdentity(path, true);
  return id.isEmpty() ? QString() : QStandardPaths::writableLocation(QStandardPaths::GenericDataLocation) + "/hyperfusion/shortcuts/" + id + ".json";
}

QPixmap shortcutIconPixmap(const QString &iconFile) {
  struct stat info {};
  if (iconFile.isEmpty() || lstat(QFile::encodeName(iconFile).constData(), &info) || !S_ISREG(info.st_mode)) return {};
  const auto key = QStringLiteral("fusion-shortcut:%1:%2:%3:%4")
      .arg(iconFile).arg(info.st_ino).arg(info.st_mtim.tv_sec).arg(info.st_mtim.tv_nsec);
  QPixmap pixmap;
  if (!QPixmapCache::find(key, &pixmap)) {
    pixmap = QPixmap::fromImage(QImage(iconFile, "PNG"));
    if (!pixmap.isNull()) QPixmapCache::insert(key, pixmap);
  }
  return pixmap;
}

QString saveShortcutIcon(const QString &iconFile, const QImage &image) {
  if (iconFile.isEmpty()) return QObject::tr("This shortcut is no longer available.");
  if (image.isNull()) {
    QFile file(iconFile);
    return !file.exists() || file.remove() ? QString() : file.errorString();
  }
  if (!QDir().mkpath(QFileInfo(iconFile).absolutePath()))
    return QObject::tr("Could not create the shortcut icon folder.");
  QSaveFile file(iconFile);
  if (!file.open(QIODevice::WriteOnly)) return file.errorString();
  if (!image.save(&file, "PNG")) return QObject::tr("Could not save the icon image.");
  return file.commit() ? QString() : file.errorString();
}
}
