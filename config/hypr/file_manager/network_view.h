#pragma once
#include <KIO/UDSEntry>
#include <KFileItem>
#include <QtWidgets>
#include <optional>
#include "network_computers.h"
#include "netbios_discovery.h"
#include "core.h"
#include "explorer_style.h"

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
  NetbiosDiscovery netbios;
  bool active = false, netbiosActive = false;
  quint64 generation = 0;
  QString error;
  void cancel();
  void finishIfIdle();
};

class NetworkView : public QWidget {
  Q_OBJECT
public:
  explicit NetworkView(QWidget *parent = nullptr, NetworkDiscovery *discovery = nullptr, NetworkComputers *saved = nullptr, Fusion::Preferences *settings = nullptr);
  void scan();
  void stop();
  void setFilter(const QString &text);
  void refreshIcons();
  void refreshPreferences();
  static bool viewButtonEnabled(const QSettings &settings, const QString &mode);
  static const QList<QPair<QString, QString>> &connectionOptions();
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
  void resizeEvent(QResizeEvent *event) override;
  void changeEvent(QEvent *event) override;
private:
  Fusion::Preferences preferences;
  NetworkDiscovery *discovery;
  NetworkComputers *known;
  QListWidget *computers = nullptr, *connections = nullptr;
  QLabel *status, *empty, *hint;
  QPushButton *rescan, *connectButton, *credentials;
  QProgressBar *progress;
  QHash<QString, QListWidgetItem *> entries;
  QSet<QString> hiddenConnections;
  QPointer<QListWidget> activeList;
  QScrollArea *scroll = nullptr;
  QWidget *information = nullptr, *computerBody = nullptr, *connectionBody = nullptr;
  QLabel *infoName = nullptr, *infoDetails = nullptr;
  ExplorerStyle::Heading *computerHeading = nullptr, *connectionHeading = nullptr;
  QGridLayout *headerLayout = nullptr, *actionsLayout = nullptr, *viewButtonsLayout = nullptr;
  QWidget *headingBody = nullptr, *actions = nullptr, *viewButtons = nullptr;
  QButtonGroup *viewChoices = nullptr;
  QString viewMode, headerState;
  QString filterText, outcome;
  bool busy = false, resume = false, sizingPending = false;
  QVariantMap pendingPlace;
  QListWidget *makeList(const QString &name);
  void addEntry(const NetworkEntry &entry);
  void updateEntry(const NetworkEntry &entry);
  void syncComputers();
  void updateGoogleDrive();
  void sizeLists();
  void scheduleSizing();
  void applyView();
  void layoutHeader();
  void updateInformation();
  void activate(const NetworkEntry &entry, bool newTab = false);
  void updateStatus();
  void applyPlace();
};
