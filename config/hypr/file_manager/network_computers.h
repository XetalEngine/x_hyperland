#pragma once
#include <QtCore>
#include <QIcon>
#include <optional>

enum class NetworkState { Unknown, Checking, Online, Offline };
struct NetworkEntry {
  QUrl url;
  QString name, icon, description, key;
  QString address; // Last IPv4 address supplied by a NetBIOS node-status reply.
  bool computer = false;
  NetworkState state = NetworkState::Unknown;
  qint64 lastSeen = 0;
};
Q_DECLARE_METATYPE(NetworkEntry)
class QTcpSocket;

// Bounded, asynchronous TCP checks. No SMB login or file access is attempted.
class NetworkReachability : public QObject {
  Q_OBJECT
public:
  explicit NetworkReachability(QObject *parent = nullptr) : QObject(parent) {}
  ~NetworkReachability() override;
  virtual void check(const QList<NetworkEntry> &entries);
  virtual void cancel();
signals:
  void checked(const QString &key, bool online);
private:
  QQueue<NetworkEntry> waiting;
  QHash<QString, QTcpSocket *> active;
  void pump();
  void finish(const QString &key, QTcpSocket *socket, bool online);
};

class NetworkComputers : public QObject {
  Q_OBJECT
public:
  explicit NetworkComputers(const QString &path, NetworkReachability *probe = nullptr, QObject *parent = nullptr);
  static NetworkComputers *forSettings(const QString &settings = {});
  static QString key(const QUrl &url);
  static std::optional<NetworkEntry> savedEntry(const NetworkEntry &entry);
  static QUrl connectionUrl(const NetworkEntry &entry);
  static QString stateText(const NetworkEntry &entry);
  static QString tooltip(const NetworkEntry &entry);
  static QIcon icon(const NetworkEntry &entry, int size = 40);
  QList<NetworkEntry> entries() const;
  bool remember(const NetworkEntry &entry);
  bool forget(const QString &key);
  bool reload();
  void refreshAvailability(bool force = true);
  QString errorString() const { return error; }
signals:
  void changed();
private:
  QString path, error;
  QHash<QString, NetworkEntry> computers;
  QSet<QString> discoveredDuringProbe;
  NetworkReachability *probe;
  QFileSystemWatcher watcher;
  QTimer reloadTimer, refreshTimer;
  QElapsedTimer lastProbe;
  bool read(QJsonObject &data);
  bool edit(const QString &key, const std::optional<NetworkEntry> &entry);
  bool fail(const QString &message);
};
