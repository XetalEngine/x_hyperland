#pragma once
#include <QDir>
#include <QFileInfo>
#include <QStringList>

namespace NetworkSharePaths {
inline QString expanded(QString path, const QString &home = QDir::homePath()) {
    path = path.trimmed();
    if (path == "~") path = home;
    else if (path.startsWith("~/")) path = home + path.mid(1);
    // Samba's configuration is line-based. Relative paths are not share roots.
    if (!QDir::isAbsolutePath(path) || path.contains('\n') || path.contains('\r') || path.contains(QChar(0)))
        return {};
    return QDir::cleanPath(path);
}
inline bool protectedShare(const QString &path, const QString &home = QDir::homePath()) {
    const auto expandedPath = expanded(path, home);
    if (expandedPath.isEmpty()) return true;
    const auto canonical = QFileInfo(expandedPath).canonicalFilePath();
    const auto p = canonical.isEmpty() ? expandedPath : canonical;
    static const QStringList forbidden = {
        "/", "/etc", "/boot", "/boot/efi", "/usr", "/var", "/root",
        "/bin", "/sbin", "/lib", "/lib64", "/proc", "/sys", "/dev", "/run"
    };
    if (forbidden.contains(expandedPath) || forbidden.contains(p)) return true;
    for (const QString &sub : {"/.ssh", "/.gnupg", "/.config", "/.local/share/keyrings"})
        if (p == home + sub) return true;
    // /home and the user's own home are ordinary share roots. Samba still
    // enforces the selected account's filesystem permissions.
    return false;
}
}
