#include "netbios_discovery.h"
#include <QHostAddress>
#include <QProcess>
#include <QStandardPaths>

NetbiosDiscovery::NetbiosDiscovery(QObject *parent, int timeoutMs) : QObject(parent) {
  deadline.setSingleShot(true); deadline.setInterval(qMax(1, timeoutMs));
  connect(&deadline, &QTimer::timeout, this, [this] { if (process) process->kill(); });
}
NetbiosDiscovery::~NetbiosDiscovery() { cancel(); }
void NetbiosDiscovery::cancel() {
  ++generation; deadline.stop();
  auto *previous = process.data(); process.clear();
  if (previous) {
    disconnect(previous, nullptr, this, nullptr);
    if (previous->state() == QProcess::NotRunning) previous->deleteLater();
    else previous->kill(); // Its finished connection disposes of the process.
  }
  output.clear(); overflow = false;
}
void NetbiosDiscovery::start() {
  cancel();
  const auto program = QStandardPaths::findExecutable("nmblookup");
  if (program.isEmpty()) { emit finished(); return; }
  auto *child = new QProcess(this); process = child;
  const auto current = generation;
  auto environment = QProcessEnvironment::systemEnvironment();
  environment.insert("LC_ALL", "C"); child->setProcessEnvironment(environment);
  child->setStandardErrorFile(QProcess::nullDevice());
  connect(child, &QProcess::readyReadStandardOutput, this, [this, child, current] {
    if (generation == current && process == child) collect(child);
  });
  connect(child, &QProcess::finished, child, &QObject::deleteLater);
  connect(child, &QProcess::finished, this, [this, child, current] {
    if (generation == current && process == child) complete(child);
  });
  connect(child, &QProcess::errorOccurred, this, [this, child, current](QProcess::ProcessError error) {
    if (error == QProcess::FailedToStart && generation == current && process == child) {
      complete(child); child->deleteLater();
    }
  });
  child->start(program, {"-S", "*"}); deadline.start();
}
void NetbiosDiscovery::collect(QProcess *source) {
  const auto chunk = source->readAllStandardOutput();
  if (output.size() + chunk.size() > 1024 * 1024) {
    overflow = true; output.clear(); source->kill(); return;
  }
  if (!overflow) output += chunk;
}
void NetbiosDiscovery::complete(QProcess *source) {
  collect(source); deadline.stop(); process.clear();
  const auto current = generation;
  const auto entries = overflow ? QList<NetworkEntry>{} : parse(output);
  output.clear();
  for (const auto &entry : entries) {
    if (current != generation) return;
    emit found(entry);
  }
  if (current == generation) emit finished();
}
QList<NetworkEntry> NetbiosDiscovery::parse(const QByteArray &output) {
  QList<NetworkEntry> result;
  if (output.size() > 1024 * 1024) return result;
  const QRegularExpression status("^Looking up status of ([0-9.]+)\\s*$");
  const QRegularExpression server("^\\s*([A-Za-z0-9_][A-Za-z0-9_.-]{0,14})\\s+<20>\\s+-\\s+(.+)$",
                                  QRegularExpression::CaseInsensitiveOption);
  QString address; QSet<QString> seen;
  for (const auto &line : QString::fromUtf8(output).split('\n')) {
    if (line.startsWith("Looking up status of ")) {
      address.clear();
      const auto match = status.match(line);
      const QHostAddress ip(match.hasMatch() ? match.captured(1) : QString());
      if (ip.protocol() == QAbstractSocket::IPv4Protocol && !ip.isNull() && !ip.isMulticast() &&
          ip != QHostAddress(QHostAddress::Broadcast) && ip != QHostAddress(QHostAddress::AnyIPv4))
        address = ip.toString();
      continue;
    }
    if (address.isEmpty()) continue;
    const auto match = server.match(line);
    if (!match.hasMatch() || match.captured(2).contains("<GROUP>", Qt::CaseInsensitive) ||
        !match.captured(2).contains("<ACTIVE>", Qt::CaseInsensitive)) continue;
    NetworkEntry entry; entry.computer = true; entry.name = match.captured(1);
    entry.url.setScheme("smb"); entry.url.setHost(entry.name); entry.url.setPath("/");
    if (!entry.url.isValid() || entry.url.host().isEmpty()) continue;
    entry.address = address; entry.key = NetworkComputers::key(entry.url);
    entry.icon = "computer"; entry.description = "Shared folders";
    if (!seen.contains(entry.key)) { seen.insert(entry.key); result << entry; }
    if (result.size() == 512) break;
  }
  return result;
}
