#pragma once
#include <KIO/UDSEntry>
#include <KFileItem>
#include <QtWidgets>
#include <optional>
#include "network_computers.h"

namespace KIO { class ListJob; }

// Discovery uses the installed KIO workers: WS-Discovery, DNS-SD and Samba.
// It never opens a share or tries to authenticate to a discovered computer.
class NetworkDiscovery : public QObject {
  Q_OBJECT
public:
  explicit NetworkDiscovery(QObject *parent = nullptr);
  ~NetworkDiscovery() override;
  virtual void start();
  virtual void stop();
  static std::optional<NetworkEntry> entry(const KIO::UDSEntry &value, const QUrl &source);
signals:
  void started();
  void found(const NetworkEntry &entry);
  void finished(const QString &message);
private:
  QList<QPointer<KIO::ListJob>> jobs;
  QTimer deadline;
  quint64 generation = 0;
  QString error;
  void cancel();
};

class NetworkView : public QWidget {
  Q_OBJECT
public:
  explicit NetworkView(QWidget *parent = nullptr, NetworkDiscovery *discovery = nullptr, NetworkComputers *saved = nullptr);
  void scan();
  void stop();
  void setFilter(const QString &text);
  void refreshIcons();
  QString statusText() const;
  KFileItemList selectedItems() const;
  QVariantMap place() const;
  void restorePlace(const QVariantMap &state);
  QAbstractItemView *itemView() const;
signals:
  void locationRequested(const QUrl &url, bool newTab);
  void connectRequested();
  void selectionChanged();
  void statusChanged(const QString &text);
  void backRequested();
  void forwardRequested();
protected:
  bool eventFilter(QObject *watched, QEvent *event) override;
  void hideEvent(QHideEvent *event) override;
  void showEvent(QShowEvent *event) override;
private:
  NetworkDiscovery *discovery;
  NetworkComputers *known;
  QListWidget *computers = nullptr, *connections = nullptr;
  QLabel *status, *empty;
  QPushButton *rescan;
  QProgressBar *progress;
  QHash<QString, QListWidgetItem *> entries;
  QPointer<QListWidget> activeList;
  QString filterText, outcome;
  bool busy = false, resume = false, sizingPending = false;
  QVariantMap pendingPlace;
  QListWidget *makeList(const QString &name);
  void addEntry(const NetworkEntry &entry);
  void updateEntry(const NetworkEntry &entry);
  void syncComputers();
  void sizeConnections();
  void scheduleSizing();
  void updateStatus();
  void applyPlace();
};
