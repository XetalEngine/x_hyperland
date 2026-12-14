#pragma once
#include <QtWidgets>
#include <QFutureWatcher>
#include "automount.h"

struct Volume {
  QString device, name, filesystem, mount, type, uuid;
  QString partitionType, partitionLabel;
  quint64 size = 0, available = 0, total = 0;
  bool removable = false, readOnly = false;
  QString driveDevice, driveModel, transport;
  quint64 driveSize = 0, freeBytes = 0;
  bool spaceKnown = false;
  bool system = false, verifiedMount = false;
  QString connection, deviceSequence, label, driveUuid;
  void setLabel(const QString &value) {
    label = value;
    name = !label.isEmpty() ? label : mount == "/" ? QStringLiteral("Linux system") : QFileInfo(device).fileName();
  }
  QString driveKey() const {
    return driveDevice.isEmpty() ? device : driveDevice;
  }
  bool mounted() const { return !mount.isEmpty(); }
  bool prefix() const { return type == "wine-prefix" || type == "steam-prefix"; }
  bool optical() const { return type == "rom"; }
  bool legacyMedia() const {
    return QRegularExpression("\\b(zip|jaz|iomega|floppy)\\b", QRegularExpression::CaseInsensitiveOption).match(driveModel).hasMatch()
        || driveKey().startsWith("/dev/fd");
  }
  bool removableMedia() const { return usb() || optical() || legacyMedia(); }
  int mediaPriority() const { return optical() ? 0 : legacyMedia() ? 1 : usb() ? 2 : 3; }
  QString symbol() const {
    return prefix() ? "drive-wine" : optical() ? "drive-optical" : legacyMedia() ? "drive-removable-media"
        : usb() ? "drive-removable-media-usb" : "drive-storage";
  }
  bool usb() const {
    return removable || transport.compare("usb", Qt::CaseInsensitive) == 0;
  }
  bool locked() const {
    return filesystem == "crypto_LUKS" ||
           filesystem.compare("BitLocker", Qt::CaseInsensitive) == 0;
  }
  bool mountable() const {
    return !prefix() && !filesystem.isEmpty() && filesystem != "swap" && !locked() &&
           !filesystem.endsWith("_member", Qt::CaseInsensitive);
  }
  bool compactCard() const;
};
Q_DECLARE_METATYPE(Volume)

class Drives : public QObject {
  Q_OBJECT
public:
  explicit Drives(QObject *parent = nullptr, bool automatic = true, bool autoMount = false,
                  const QString &autoMountSettings = {}, const QString &autoMountSession = {});
  ~Drives() override;
  QList<Volume> volumes;
  static QList<Volume> parse(const QByteArray &data);
  void refresh();
  void operate(const Volume &volume, const QString &operation, QWidget *parent);
  void menu(Volume volume, const QPoint &position, QWidget *parent);
  void format(QString device, quint64 size, const QString &uuid, const QString &sequence, QWidget *parent);
  void showProperties(const Volume &volume, QWidget *parent);
  QUrl mountedLocation(const Volume &volume);
  bool busy() const { return operation.state() != QProcess::NotRunning; }
  void updateAutoMounts();
  AutoMountPolicy::Choice autoMountChoice(const QString &drive, const QString &uuid = {}) const;
  bool setAutoMount(const QString &drive, bool enabled, const QString &uuid = {}, QString *failure = nullptr);
  void volumeRelabeled(const Volume &previous, const QString &label);
signals:
  void changed();
  void message(const QString &text);
  void populateFileMenu(QMenu *menu, const Volume &volume);
  void browse(const QUrl &url, QWidget *origin);

private:
  QProcess scan, operation;
  QFutureWatcher<QList<Volume>> prefixScan;
  QList<Volume> prefixVolumes;
  QTimer timer, operationTimeout;
  AutoMountPolicy autoMountPolicy;
  QString openAfterMount;
  QPointer<QWidget> mountOrigin;
  bool refreshAgain = false;
  bool scanningEnabled = true;
  bool automaticMounting = false;
  void mountAutomatically();
};
