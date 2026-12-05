#pragma once
#include "script_helpers.h"
#include <QFileInfo>

namespace SambaConfig {
inline bool needsVisibilityRepair(const QString &path = QStringLiteral("/etc/samba/smb.conf")) {
    const QFileInfo config(path);
    return config.isFile() && !config.isReadable();
}
// A server configuration contains share definitions. Passwords belong to
// Samba's private database or the separate, mode-0600 mount credential files.
inline QString createIfMissing(const QString &path = QStringLiteral("/etc/samba/smb.conf"), bool guests = false) {
    return QString(
        "CONF=%1\n"
        "if [ ! -f \"$CONF\" ]; then\n"
        "  install -d -m 0755 -- \"$(dirname -- \"$CONF\")\"\n"
        "  ( umask 022; printf '[global]\\n   workgroup = WORKGROUP\\n   server string = %s\\n"
        "   security = user\\n%2' \"$(hostname)\" > \"$CONF\" )\n"
        "  chmod 0644 -- \"$CONF\"\n"
        "fi\n").arg(shQuote(path), guests ? "   map to guest = Bad User\\n" : "");
}

inline QString repairPermissions(const QString &path = QStringLiteral("/etc/samba/smb.conf")) {
    return QString(
        "CONF=%1\n"
        "testparm -s \"$CONF\" >/dev/null\n"
        "cp -pv -- \"$CONF\" \"$CONF.bak.$(date +%F_%H-%M-%S)\"\n"
        "chmod 0644 -- \"$CONF\"\n"
        "echo 'Share configuration permissions repaired.'\n").arg(shQuote(path));
}
}
