#include "network_computers.h"
#include "core.h"
#include <QApplication>
#include <QWidget>
#include <QPainter>
#include <QTcpSocket>
#include <QNetworkProxy>
#include <QHostAddress>
#include <algorithm>

namespace {
QString stableHost(QString host) {
  if (host.endsWith('.')) host.chop(1);
  if (host.endsWith(".kio-discovery-wsd", Qt::CaseInsensitive)) host.chop(18);
  return host;
}
bool visibleWindow() {
  for (const auto *window : QApplication::topLevelWidgets())
    if (window->isVisible()) return true;
  return false;
}
}

NetworkReachability::~NetworkReachability() { cancel(); }
void NetworkReachability::cancel() {
  waiting.clear();
  const auto sockets = active; active.clear();
  for (auto *socket : sockets) { socket->disconnect(this); socket->abort(); socket->deleteLater(); }
}
void NetworkReachability::check(const QList<NetworkEntry> &entries) {
  cancel();
  for (const auto &entry : entries) waiting.enqueue(entry);
  pump();
}
void NetworkReachability::pump() {
  while (active.size() < 8 && !waiting.isEmpty()) {
    const auto entry = waiting.dequeue();
    auto *socket = new QTcpSocket(this); active.insert(entry.key, socket);
    socket->setProxy(QNetworkProxy::NoProxy);
    auto *timeout = new QTimer(socket); timeout->setSingleShot(true); timeout->setInterval(2500);
    const auto host = stableHost(entry.url.host());
    const bool hasAddress = !entry.address.isEmpty() && entry.address != host;
    socket->setProperty("tryHostAfterAddress", hasAddress);
    auto failed = [this, socket, timeout, entry, host] {
      if (active.value(entry.key) != socket) return;
      if (!socket->property("tryHostAfterAddress").toBool()) { finish(entry.key, socket, false); return; }
      // A saved address may have changed since discovery. Give the stable name
      // its own bounded attempt before declaring the computer offline.
      socket->setProperty("tryHostAfterAddress", false); socket->abort(); timeout->stop();
      QTimer::singleShot(0, socket, [this, socket, timeout, entry, host] {
        if (active.value(entry.key) != socket) return;
        timeout->start(); socket->connectToHost(host, quint16(entry.url.port(445)));
      });
    };
    connect(socket, &QTcpSocket::connected, this, [this, socket, entry] { finish(entry.key, socket, true); });
    connect(socket, &QTcpSocket::errorOccurred, this, failed);
    connect(timeout, &QTimer::timeout, this, failed); timeout->start();
    socket->connectToHost(hasAddress ? entry.address : host, quint16(entry.url.port(445)));
  }
}
void NetworkReachability::finish(const QString &key, QTcpSocket *socket, bool online) {
  if (active.value(key) != socket) return;
  active.remove(key); socket->disconnect(this); socket->abort(); socket->deleteLater();
  emit checked(key, online);
  pump();
}

NetworkComputers::NetworkComputers(const QString &file, NetworkReachability *checker, QObject *parent)
    : QObject(parent), path(file), probe(checker ? checker : new NetworkReachability(this)) {
  QDir().mkpath(QFileInfo(path).absolutePath());
  watcher.addPath(QFileInfo(path).absolutePath());
  reloadTimer.setSingleShot(true); reloadTimer.setInterval(40);
  connect(&watcher, &QFileSystemWatcher::directoryChanged, this, [this] { reloadTimer.start(); });
  connect(&reloadTimer, &QTimer::timeout, this, [this] { reload(); });
  connect(probe, &NetworkReachability::checked, this, [this](const QString &key, bool online) {
    auto it = computers.find(key); if (it == computers.end()) return;
    // A late failed check must not override a fresh discovery response.
    if (!online && discoveredDuringProbe.contains(key)) return;
    const auto state = online ? NetworkState::Online : NetworkState::Offline;
    if (it->state != state) { it->state = state; emit changed(); }
  });
  refreshTimer.setInterval(45000);
  connect(&refreshTimer, &QTimer::timeout, this, [this] { if (visibleWindow()) refreshAvailability(); });
  refreshTimer.start(); reload();
}
NetworkComputers *NetworkComputers::forSettings(const QString &settings) {
  const auto location = QFileInfo(settings.isEmpty() ? Fusion::root()+"/file_manager/state/settings.ini" : settings)
                            .dir().absoluteFilePath("network-computers.json");
  static QHash<QString, QPointer<NetworkComputers>> shared;
  if (!shared.value(location)) shared[location] = new NetworkComputers(location, nullptr, qApp);
  return shared[location];
}
QString NetworkComputers::key(const QUrl &url) {
  auto host = stableHost(url.host()).toCaseFolded();
  if (host.endsWith(".local")) host.chop(6);
  return "computer:"+host+":"+QString::number(url.port(445));
}
std::optional<NetworkEntry> NetworkComputers::savedEntry(const NetworkEntry &entry) {
  auto url = entry.url;
  if (!entry.computer || !url.isValid() || url.scheme() != "smb" || url.host().isEmpty() ||
      !url.password().isEmpty() || url.hasQuery() || url.hasFragment() ||
      (!url.path().isEmpty() && url.path() != "/") || url.port(445) <= 0) return {};
  const QHostAddress address(entry.address);
  if (!entry.address.isEmpty() && (address.protocol() != QAbstractSocket::IPv4Protocol || address.isNull() ||
      address.isMulticast() || address == QHostAddress(QHostAddress::AnyIPv4) || address == QHostAddress(QHostAddress::Broadcast))) return {};
  // KIO's WSD suffix is a live discovery alias, not a persistent DNS name.
  url.setHost(stableHost(url.host())); url.setUserInfo({}); url.setPath("/");
  NetworkEntry saved = entry; saved.url = url; saved.key = key(url);
  if (!entry.address.isEmpty()) saved.address = address.toString();
  saved.name = entry.name.left(200); if (saved.name.isEmpty()) saved.name = url.host();
  saved.icon = "computer"; saved.description = "Shared folders"; saved.state = NetworkState::Unknown;
  return saved;
}
QUrl NetworkComputers::connectionUrl(const NetworkEntry &entry) {
  // Discovery can find a namesake of this computer or a server without DNS.
  // Use the discovered address for browsing as well as the online check,
  // while retaining the computer's stable name/key for persistence and updates.
  const auto saved=savedEntry(entry);
  if (!saved || saved->address.isEmpty()) return entry.url;
  auto url=saved->url; url.setHost(saved->address); return url;
}
QString NetworkComputers::stateText(const NetworkEntry &entry) {
  switch (entry.state) {
    case NetworkState::Online: return "Online · Shared folders";
    case NetworkState::Offline: return "Offline";
    case NetworkState::Checking: return "Checking…";
    default: return "Not checked yet";
  }
}
QString NetworkComputers::tooltip(const NetworkEntry &entry) {
  QString text = entry.name+"\n"+Fusion::displayPath(entry.url)+"\n"+stateText(entry);
  if (entry.state == NetworkState::Offline) text += " · File sharing did not answer the last connection check.";
  if (entry.lastSeen > 0) text += "\nLast discovered: "+QDateTime::fromSecsSinceEpoch(entry.lastSeen).toLocalTime().toString("ddd d MMM, HH:mm");
  return text;
}
QIcon NetworkComputers::icon(const NetworkEntry &entry, int size) {
  auto image = Fusion::icon("computer").pixmap(size, size);
  if (image.isNull()) { image = QPixmap(size, size); image.fill(Qt::transparent); }
  QPainter painter(&image); painter.setRenderHint(QPainter::Antialiasing);
  const QColor color = entry.state == NetworkState::Offline ? QColor("#e47786") :
      entry.state == NetworkState::Online ? QColor("#87ca9a") : QColor("#b5a4c8");
  const int diameter = qMax(8, size/3), left = size-diameter-1, top = size-diameter-1;
  painter.setPen(QPen(QColor("#24212d"), 1)); painter.setBrush(color); painter.drawEllipse(left, top, diameter, diameter);
  if (entry.state == NetworkState::Offline) {
    painter.setPen(QPen(Qt::white, 1.5));
    painter.drawLine(QPointF(left+diameter*.25, top+diameter*.5), QPointF(left+diameter*.75, top+diameter*.5));
  }
  painter.end(); return QIcon(image);
}
QList<NetworkEntry> NetworkComputers::entries() const {
  auto result = computers.values();
  std::sort(result.begin(), result.end(), [](const auto &a, const auto &b) { return a.name.localeAwareCompare(b.name)<0; });
  return result;
}
bool NetworkComputers::fail(const QString &message) {
  error = message; emit changed(); return false;
}
bool NetworkComputers::read(QJsonObject &data) {
  if (!QFileInfo::exists(path)) { data = {}; return true; }
  QFile file(path);
  if (!file.open(QIODevice::ReadOnly)) return fail("Could not read saved computers: "+file.errorString());
  if (file.size() > 1024*1024) return fail("The saved computer list is too large. The existing file was kept.");
  const auto document = QJsonDocument::fromJson(file.readAll());
  if (!document.isObject() || document["version"].toInt()!=1 || !document["computers"].isObject() || document["computers"].toObject().size()>512)
    return fail("Could not read saved computers. The existing file was kept.");
  data = document["computers"].toObject();
  for (auto it=data.begin(); it!=data.end(); ++it) {
    const auto value=it->toObject(); NetworkEntry entry;
    entry.computer=true; entry.name=value["name"].toString(); entry.url=QUrl(value["url"].toString());
    if (value.contains("address") && !value["address"].isString()) return fail("Invalid saved computer address. The existing file was kept.");
    entry.address=value["address"].toString();
    if (!savedEntry(entry) || key(entry.url)!=it.key()) return fail("Invalid saved computer address. The existing file was kept.");
  }
  return true;
}
bool NetworkComputers::reload() {
  QJsonObject data; if (!read(data)) return false;
  QHash<QString,NetworkEntry> next;
  for (auto it=data.begin(); it!=data.end(); ++it) {
    const auto value=it->toObject(); NetworkEntry entry;
    entry.computer=true; entry.name=value["name"].toString(); entry.url=QUrl(value["url"].toString());
    entry.address=value["address"].toString();
    entry.lastSeen=qMax(qint64(0),value["lastSeen"].toInteger()); entry=*savedEntry(entry);
    if (computers.contains(entry.key)) { entry.state=computers[entry.key].state; entry.url=computers[entry.key].url; }
    next.insert(entry.key,entry);
  }
  computers=next; error.clear(); emit changed(); return true;
}
bool NetworkComputers::edit(const QString &key, const std::optional<NetworkEntry> &entry) {
  if (!QDir().mkpath(QFileInfo(path).absolutePath())) return fail("Could not create the saved computer folder.");
  QLockFile lock(path+".lock");
  if (!lock.tryLock(100)) return fail("The saved computer list is busy. Try Scan again.");
  QJsonObject data; if (!read(data)) return false;
  if (entry) {
    QJsonObject record{{"name",entry->name},{"url",entry->url.toString(QUrl::FullyEncoded)},{"lastSeen",entry->lastSeen}};
    const auto address=entry->address.isEmpty() ? data[key].toObject()["address"].toString() : entry->address;
    if (!address.isEmpty()) record["address"]=address;
    data[key]=record;
  }
  else data.remove(key);
  if (data.size()>512) return fail("The saved computer list is full. Forget an unused computer first.");
  QSaveFile file(path); if (!file.open(QIODevice::WriteOnly)) return fail("Could not save computers: "+file.errorString());
  file.setPermissions(QFile::ReadOwner|QFile::WriteOwner);
  const auto bytes=QJsonDocument(QJsonObject{{"version",1},{"computers",data}}).toJson();
  if (file.write(bytes)!=bytes.size() || !file.commit()) return fail("Could not save computers: "+file.errorString());
  return reload();
}
bool NetworkComputers::remember(const NetworkEntry &entry) {
  auto saved=savedEntry(entry); if (!saved) return false;
  saved->lastSeen=QDateTime::currentSecsSinceEpoch();
  const bool persisted=edit(saved->key,saved);
  // Keep a discovered computer usable even if its state cannot be saved.
  auto current=*saved; current.url=entry.url; current.url.setUserInfo({});
  if (current.address.isEmpty()) current.address=computers.value(saved->key).address;
  current.state=NetworkState::Online; computers.insert(saved->key,current);
  discoveredDuringProbe.insert(saved->key);
  emit changed(); return persisted;
}
bool NetworkComputers::forget(const QString &key) { discoveredDuringProbe.remove(key); return edit(key,{}); }
void NetworkComputers::refreshAvailability(bool force) {
  if (!force && lastProbe.isValid() && lastProbe.elapsed()<10000) return;
  lastProbe.start(); discoveredDuringProbe.clear();
  for (auto &entry : computers) if (entry.state==NetworkState::Unknown) entry.state=NetworkState::Checking;
  if (!computers.isEmpty()) emit changed();
  probe->check(entries());
}
