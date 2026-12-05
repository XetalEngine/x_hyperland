#pragma once
#include <QList>
#include <QRegularExpression>
#include <QString>

namespace SambaStatus {
struct Share {
    QString name, path, users;
    bool writable=false, guests=false;
};
struct Snapshot {
    bool installed=false, configurationRead=false;
    QString state, enabled, address, error;
    QList<Share> shares;
};
inline QString probe() {
    return QString::fromLatin1(R"BASH(
export LC_ALL=C
if ! command -v smbd >/dev/null 2>&1; then echo 'SMBD=0'; exit 0; fi
echo 'SMBD=1'
echo "SMBSTATE=$(timeout 3 systemctl is-active smb.service 2>/dev/null)"
echo "SMBENABLED=$(timeout 3 systemctl is-enabled smb.service 2>/dev/null)"
echo "IP=$(timeout 3 ip -4 -o addr show scope global 2>/dev/null | awk '{print $4}' | cut -d/ -f1 | head -1)"
echo 'CONFIG_BEGIN'
timeout 4 testparm -s
result=$?
printf '\nCONFIG_END=%s\n' "$result"
)BASH");
}
inline Snapshot parse(const QString &output, const QString &errors, bool processOkay=true) {
    Snapshot result;
    Share current, defaults;
    bool inConfig=false, complete=false;
    auto flush=[&] {
        if (current.name.compare("global",Qt::CaseInsensitive)==0) defaults=current;
        else if (!current.name.isEmpty() &&
            current.name.compare("printers",Qt::CaseInsensitive)!=0 && current.name!="print$")
            result.shares.append(current);
        current={};
    };
    for (const auto &raw : output.split('\n')) {
        const auto line=raw.trimmed();
        if (!inConfig) {
            if (line=="CONFIG_BEGIN") { inConfig=true; continue; }
            const auto split=line.indexOf('=');
            const auto key=line.left(split), value=line.mid(split+1);
            if (key=="SMBD") result.installed=value=="1";
            else if (key=="SMBSTATE") result.state=value;
            else if (key=="SMBENABLED") result.enabled=value;
            else if (key=="IP") result.address=value;
            continue;
        }
        if (line.startsWith("CONFIG_END=")) {
            flush(); complete=true; result.configurationRead=line=="CONFIG_END=0"; break;
        }
        if (line.startsWith('[') && line.endsWith(']')) {
            flush(); current=defaults; current.name=line.mid(1,line.size()-2).trimmed(); continue;
        }
        if (current.name.isEmpty() || line.startsWith('#') || line.startsWith(';')) continue;
        const auto split=line.indexOf('='); if (split<0) continue;
        const auto key=line.left(split).trimmed().toLower(), value=line.mid(split+1).trimmed();
        if (key=="path") current.path=value;
        else if (key=="valid users") current.users=value;
        else if (key=="read only") current.writable=value.compare("no",Qt::CaseInsensitive)==0;
        else if (key=="guest ok") current.guests=value.compare("yes",Qt::CaseInsensitive)==0;
    }
    if (!processOkay || (result.installed && (!complete || !result.configurationRead))) {
        result.configurationRead=false; result.shares.clear();
        result.error=errors.trimmed().left(1200);
        if (result.error.isEmpty()) result.error=QStringLiteral("The Samba status check did not complete.");
    }
    return result;
}
}
