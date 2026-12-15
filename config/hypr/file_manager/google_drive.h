#pragma once
#include <QFileSystemWatcher>
#include <QPointer>
#include <QUrl>
#include <functional>

class QWidget;
class QDialog;
class QMenu;
class GoogleDriveSetup;

class GoogleDrive : public QObject {
  Q_OBJECT
public:
  static GoogleDrive *instance();
  static bool contains(const QUrl &url);
  QString description() const;
  QString icon() const;
  bool signedIn() const { return !identity.isEmpty(); }
  QUrl rootUrl() const;
  bool owns(const QUrl &url) const;
  bool isMounted(const QUrl &url) const;
  QString controlSocket() const;
  bool readyForUploads(const QUrl &url) const;
  void addSharingMenu(QMenu &menu, QWidget *parent, const QUrl &url);
  void open(QWidget *parent, std::function<void(const QUrl &)> onOpen);
  void setUpApp(QWidget *parent, std::function<void(const QUrl &)> onOpen);
  static void openWebsite(QWidget *parent);
  void logout(QWidget *parent);
  void uploadStatus(QWidget *parent);
  void refresh();
signals:
  void changed();
private:
  explicit GoogleDrive(QObject *parent);
  enum class Action { Open, Connect, Logout, Install };
  bool raiseDialog();
  void share(QWidget *parent, const QUrl &url, bool link);
  void act(QWidget *parent, Action action, std::function<void(const QUrl &)> onOpen, GoogleDriveSetup *setup = nullptr);
  QFileSystemWatcher watcher;
  QDialog *progress = nullptr;
  QPointer<GoogleDriveSetup> setupWindow;
  QString identity, accountName, appLabel, avatar;
  bool sessionOnly = false, hasClientFile = false;
};
