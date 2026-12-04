#pragma once
#include <QtWidgets>
#include <functional>
#include <optional>

namespace KWallet { class Wallet; }
class NetworkComputers;

struct NetworkCredential {
  QString key, protocol, host, realm, username;
};
Q_DECLARE_METATYPE(NetworkCredential)
Q_DECLARE_METATYPE(QList<NetworkCredential>)

// Secret values stay in backend operations. UI rows contain metadata only.
class NetworkCredentialWallet {
public:
  virtual ~NetworkCredentialWallet() = default;
  virtual QStringList keys() = 0;
  virtual bool read(const QString &, QMap<QString,QString> &) = 0;
  virtual bool write(const QString &, const QMap<QString,QString> &) = 0;
  virtual bool remove(const QString &) = 0;
};

namespace NetworkCredentialData {
std::optional<NetworkCredential> address(const QString &key);
QList<NetworkCredential> list(NetworkCredentialWallet &wallet, QString &error);
bool forget(NetworkCredentialWallet &wallet, const NetworkCredential &entry, QString &error);
QStringList hosts(const QString &host, const QString &protocol);
}

class NetworkCredentialStore : public QObject {
  Q_OBJECT
public:
  using QObject::QObject;
  ~NetworkCredentialStore() override;
  virtual void load(WId parent);
  virtual void forget(const NetworkCredential &entry);
  virtual void forgetSession(const QUrl &computer);
signals:
  void loaded(const QList<NetworkCredential> &entries, const QString &error);
  void finished(bool success, const QString &message);
private:
  KWallet::Wallet *wallet = nullptr;
  void read();
  void clearSession(const QString &host, const QString &protocol, const QString &username,
                    std::function<void(bool)> done);
};

class NetworkCredentialsDialog : public QDialog {
  Q_OBJECT
public:
  explicit NetworkCredentialsDialog(NetworkComputers *computers, QWidget *parent = nullptr,
                                    NetworkCredentialStore *store = nullptr);
private:
  NetworkCredentialStore *store;
  NetworkComputers *computers;
  QTreeWidget *table;
  QLabel *status;
  QPushButton *refresh, *forget, *session;
  bool busy = false;
  QString operationMessage;
  void setBusy(bool value);
  void reload();
};
