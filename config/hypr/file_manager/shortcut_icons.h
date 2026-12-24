#pragma once
#include <QImage>
#include <QPixmap>

namespace Fusion {
QString shortcutIconFile(const QString &linkPath);
QString shortcutSettingsFile(const QString &path);
QPixmap shortcutIconPixmap(const QString &iconFile);
// An empty image restores the shortcut's default icon. Returns a write error, if any.
QString saveShortcutIcon(const QString &iconFile, const QImage &image);
}
