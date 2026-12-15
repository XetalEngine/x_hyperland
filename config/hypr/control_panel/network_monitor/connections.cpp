#include "connections.h"
#include <QCoreApplication>
#include <QDateTime>
#include <QJsonArray>
#include <QJsonDocument>
#include <QLocale>
#include <QRegularExpression>
#include <algorithm>
#include <numeric>

namespace {
struct Column {
    const char *field, *caption;
    bool visible;
};
constexpr Column columns[] = {{"app", "Application", true},    {"direction", "Direction", true},
                              {"remote", "Remote IP", true},   {"rport", "Remote port", true},
                              {"protocol", "Protocol", true},  {"adapter", "Adapter", true},
                              {"received", "Received", true},  {"sent", "Sent", true},
                              {"paths", "Application path", true},
                              {"local", "Local IP", false},    {"lport", "Local port", false},
                              {"pid", "PID", false},           {"packets", "Packets", false},
                              {"first", "First seen", false},  {"last", "Last seen", false},
                              {"hostname", "Hostname", false}, {"owner", "IP owner", false}};
QString caption(const char *source) { return QCoreApplication::translate("NetworkMonitor", source); }
} // namespace

ConnectionModel::ConnectionModel(QObject *parent) : QAbstractTableModel(parent) {}
int ConnectionModel::rowCount(const QModelIndex &parent) const { return parent.isValid() ? 0 : rows.size(); }
int ConnectionModel::columnCount(const QModelIndex &parent) const {
    return parent.isValid() ? 0 : int(sizeof(columns) / sizeof(Column));
}
QString ConnectionModel::field(int column) { return QString::fromLatin1(columns[column].field); }
bool ConnectionModel::defaultVisible(int column) { return columns[column].visible; }
QJsonObject ConnectionModel::flow(int row) const {
    return row >= 0 && row < rows.size() ? rows[row].data : QJsonObject{};
}
QString ConnectionModel::searchable(int row) const { return rows[row].search; }
QStringList ConnectionModel::applications(int row) const { return rows.at(row).apps; }
QVariant ConnectionModel::headerData(int c, Qt::Orientation orientation, int role) const {
    if (orientation == Qt::Horizontal && role == Qt::TextAlignmentRole && c >= 0 && c < columnCount() && field(c) == "paths")
        return int(Qt::AlignLeft | Qt::AlignVCenter);
    if (orientation == Qt::Horizontal && role == Qt::DisplayRole && c >= 0 && c < columnCount())
        return caption(columns[c].caption);
    if (orientation == Qt::Horizontal && role == Qt::ToolTipRole && c >= 0 && c < columnCount()) {
        auto key = field(c);
        if (key == "app")
            return caption("The local socket owner, if the process was still running when sampled.");
        if (key == "paths")
            return caption("Executable files reported by Linux for the local socket owners.");
        if (key == "hostname" || key == "owner")
            return caption("Select a connection and choose Look up IP owner to fill this column.");
    }
    return {};
}
QVariant ConnectionModel::data(const QModelIndex &index, int role) const {
    if (!index.isValid() || (role != Qt::DisplayRole && role != Qt::UserRole && role != Qt::ToolTipRole))
        return {};
    const auto key = field(index.column());
    const auto &row = rows.at(index.row());
    const auto v = row.data.value(key);
    if (key == "paths") {
        if (!row.paths.isEmpty())
            return row.paths.join(role == Qt::ToolTipRole ? QStringLiteral("\n") : QStringLiteral(" · "));
        if (role == Qt::ToolTipRole)
            return caption("No executable was identified. The socket may have closed, or the traffic may have no local application.");
        return role == Qt::DisplayRole ? caption("Unavailable") : QString();
    }
    if (key == "app" && v.toString().isEmpty() && row.data["traffic"] == "ndp")
        return caption("IPv6 neighbor discovery");
    if (role == Qt::UserRole)
        return v.toVariant();
    if (key == "app" && v.toString().isEmpty())
        return caption("Unknown");
    if (key == "first" || key == "last") {
        auto time = QDateTime::fromMSecsSinceEpoch(qint64(v.toDouble()));
        return time.toString(role == Qt::ToolTipRole ? "yyyy-MM-dd HH:mm:ss.zzz" : "HH:mm:ss.zzz");
    }
    if (key == "received" || key == "sent")
        return role == Qt::ToolTipRole ? QString::number(qint64(v.toDouble())) + " B"
                                       : QLocale().formattedDataSize(qint64(v.toDouble()));
    if ((key == "rport" || key == "lport") && !v.toInt())
        return QStringLiteral("—");
    if (key == "direction")
        return caption(qPrintable(v.toString()));
    return v.toVariant();
}
void ConnectionModel::clear(int capacity) {
    beginResetModel();
    limit = qBound(1, capacity, 1500);
    rows.clear();
    positions.clear();
    endResetModel();
}
void ConnectionModel::setPeerInfo(const QString &ip, const QString &owner, const QString &hostname) {
    if (peers.size() >= 256 && !peers.contains(ip))
        peers.erase(peers.begin());
    peers.insert(ip, {owner, hostname});
    QJsonArray matches;
    for (const auto &row : rows)
        if (row.data["remote"].toString() == ip)
            matches.append(row.data);
    updateRows(matches);
}
void ConnectionModel::updateRows(const QJsonArray &batch) {
    QVector<Row> additions;
    int firstChanged = rows.size(), lastChanged = -1;
    for (const auto &entry : batch) {
        auto obj = entry.toObject();
        qint64 id = qint64(obj.value("id").toDouble());
        if (id < 1)
            continue;
        auto peer = peers.constFind(obj["remote"].toString());
        if (peer != peers.constEnd()) {
            obj["owner"] = peer->first;
            obj["hostname"] = peer->second;
        }
        QStringList apps, paths, parts;
        for (const auto &value : obj["processes"].toArray()) {
            auto process = value.toObject();
            const QString name = process["name"].toString(), path = process["path"].toString();
            if (!name.isEmpty() && !apps.contains(name)) apps << name;
            if (!path.isEmpty() && !paths.contains(path)) paths << path;
        }
        if (apps.isEmpty() && !obj["app"].toString().isEmpty())
            apps << obj["app"].toString();
        for (const auto &col : columns)
            parts << obj.value(col.field).toVariant().toString();
        parts << paths;
        if (obj.value("app").toString().isEmpty())
            parts << (obj["traffic"] == "ndp" ? caption("IPv6 neighbor discovery") : caption("Unknown"));
        Row row{obj, parts.join(' ').toCaseFolded(), apps, paths};
        auto found = positions.constFind(id);
        if (found == positions.constEnd())
            additions.append(row);
        else {
            int pos = found.value();
            rows[pos] = row;
            firstChanged = qMin(firstChanged, pos);
            lastChanged = qMax(lastChanged, pos);
        }
    }
    if (lastChanged >= 0)
        emit dataChanged(index(firstChanged, 0), index(lastChanged, columnCount() - 1));
    if (additions.isEmpty())
        return;
    if (additions.size() > limit)
        additions.remove(0, additions.size() - limit);
    const int overflow = qMax(0, int(rows.size() + additions.size()) - limit);
    if (overflow > 0) {
        QVector<int> oldest(rows.size());
        std::iota(oldest.begin(), oldest.end(), 0);
        std::stable_sort(oldest.begin(), oldest.end(), [this](int a, int b) {
            return rows[a].data["last"].toDouble() < rows[b].data["last"].toDouble();
        });
        oldest.resize(overflow);
        std::sort(oldest.begin(), oldest.end(), std::greater<int>());
        for (int i = 0; i < oldest.size();) {
            int end = oldest[i++], start = end;
            while (i < oldest.size() && oldest[i] == start - 1)
                start = oldest[i++];
            beginRemoveRows({}, start, end);
            rows.remove(start, end - start + 1);
            endRemoveRows();
        }
        positions.clear();
        for (int i = 0; i < rows.size(); ++i)
            positions.insert(qint64(rows[i].data.value("id").toDouble()), i);
    }
    beginInsertRows({}, rows.size(), rows.size() + additions.size() - 1);
    for (const auto &r : additions) {
        positions.insert(qint64(r.data.value("id").toDouble()), rows.size());
        rows.append(r);
    }
    endInsertRows();
}
QString ConnectionFilter::applicationTerm(const QString &name) {
    const auto quoted = QJsonDocument(QJsonArray{name}).toJson(QJsonDocument::Compact);
    return "app:" + QString::fromUtf8(quoted.mid(1, quoted.size() - 2));
}
void ConnectionFilter::filter(const QString &dir, const QString &add, const QString &omit) {
#if QT_VERSION >= QT_VERSION_CHECK(6, 10, 0)
    beginFilterChange();
#endif
    direction = dir;
    included = add.toCaseFolded().split(' ', Qt::SkipEmptyParts);
    excluded.clear();
    excludedApps.clear();
    // App terms are exact names. Other words retain the existing all-column substring filter.
    static const QRegularExpression terms(QStringLiteral(R"re((?:^|\s)(?:app:("(?:\\.|[^"\\])*"|[^\s"]+)(?=\s|$)|(\S+)))re"),
                                         QRegularExpression::CaseInsensitiveOption);
    auto matches = terms.globalMatch(omit);
    while (matches.hasNext()) {
        const auto match = matches.next();
        auto name = match.captured(1);
        if (name.startsWith('"')) {
            const auto quoted = QJsonDocument::fromJson("[" + name.toUtf8() + "]").array();
            name = quoted.isEmpty() ? QString() : quoted.first().toString();
        }
        if (name.isEmpty()) excluded << match.captured(0).trimmed().toCaseFolded();
        else excludedApps << name.toCaseFolded();
    }
#if QT_VERSION >= QT_VERSION_CHECK(6, 10, 0)
    endFilterChange(Direction::Rows);
#else
    invalidateFilter();
#endif
}
bool ConnectionFilter::filterAcceptsRow(int row, const QModelIndex &) const {
    auto *model = static_cast<const ConnectionModel *>(sourceModel());
    if (!direction.isEmpty() && model->flow(row).value("direction").toString() != direction)
        return false;
    if (!excludedApps.isEmpty())
        for (const auto &app : model->applications(row))
            if (excludedApps.contains(app.toCaseFolded())) return false;
    auto search = model->searchable(row);
    for (const auto &s : included)
        if (!search.contains(s))
            return false;
    for (const auto &s : excluded)
        if (search.contains(s))
            return false;
    return true;
}
QString packetDump(const QByteArray &bytes) {
    if (bytes.isEmpty()) return {};
    constexpr int bytesPerLine = 16;
    const int offsetWidth = qMax(4, int(QString::number(bytes.size() - 1, 16).size()));
    QStringList rows;
    for (int pos = 0; pos < bytes.size(); pos += bytesPerLine) {
        const auto line = bytes.mid(pos, bytesPerLine);
        auto hex = line.toHex(' ');
        if (line.size() > 8) hex.insert(8 * 3 - 1, ' ');
        QString ascii;
        for (char byte : line) {
            auto ch = static_cast<unsigned char>(byte);
            ascii += (ch >= 32 && ch <= 126) ? QChar(ch) : QChar('.');
        }
        rows << QStringLiteral("%1  %2  |%3|")
                    .arg(pos, offsetWidth, 16, QChar('0'))
                    .arg(QString::fromLatin1(hex), -(bytesPerLine * 3))
                    .arg(ascii, -bytesPerLine);
    }
    return rows.join('\n');
}
