#pragma once
#include "network_computers.h"

class QProcess;

// Complements KIO's discovery with the same local broadcast used by Control
// Panel. This queries names only; it never negotiates SMB or authenticates.
class NetbiosDiscovery : public QObject {
  Q_OBJECT
public:
  explicit NetbiosDiscovery(QObject *parent = nullptr, int timeoutMs = 6000);
  ~NetbiosDiscovery() override;
  void start();
  void cancel();
  static QList<NetworkEntry> parse(const QByteArray &output);
signals:
  void found(const NetworkEntry &entry);
  void finished();
private:
  QPointer<QProcess> process;
  QTimer deadline;
  QByteArray output;
  quint64 generation = 0;
  bool overflow = false;
  void collect(QProcess *source);
  void complete(QProcess *source);
};
