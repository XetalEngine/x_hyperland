#include "../language/translation.hpp"
#include "drives.h"
#include "menu_icons.h"
#include "../control_panel/backend/volume_commands.h"
#include "../control_panel/backend/drive_format.h"
#include "core.h"
#include "drive_properties.h"
#include "prefix_drives.h"
#include <QtConcurrent>
#include <KPropertiesDialog>
#include <QStorageInfo>

QList<Volume> Drives::parse(const QByteArray &data) {
  const auto document = QJsonDocument::fromJson(data);
  QList<Volume> result;
  QHash<QString, int> seen;
  QSet<QString> systemDisks;
  struct PhysicalDisk {
    QString device, model, transport;
    quint64 size = 0;
    QString connection, uuid;
  };
  std::function<void(QJsonObject, bool, PhysicalDisk)> visit =
      [&](QJsonObject item, bool parentRemovable, PhysicalDisk disk) {
        const auto children = item["children"].toArray();
        const QString type = item["type"].toString(),
                      filesystem = item["fstype"].toString();
        const bool removable =
            item["rm"].toBool() || item["rm"].toInt() == 1 || parentRemovable;
        QString device = item["path"].toString();
        if (device.isEmpty())
          device = "/dev/" + item["name"].toString();
        if (type == "disk" || type == "rom") {
          disk = {device, item["model"].toString().trimmed(),
                  item["tran"].toString(),
                  item["size"].toVariant().toULongLong(),
                  item["disk-seq"].toVariant().toString(), item["uuid"].toString()};
        }
        QStringList mounts;
        for (auto mount : item["mountpoints"].toArray())
          if (!mount.toString().isEmpty() && mount.toString() != "[SWAP]")
            mounts << mount.toString();
        if (mounts.isEmpty() && item["mountpoint"].isString() &&
            item["mountpoint"].toString() != "[SWAP]")
          mounts << item["mountpoint"].toString();
        const bool system = std::any_of(mounts.cbegin(), mounts.cend(), AutoMountPolicy::systemMount);
        if (system && !disk.device.isEmpty()) systemDisks.insert(disk.device);
        if (type != "loop" && type != "zram" &&
            (children.isEmpty() || !filesystem.isEmpty())) {
          Volume volume;
          volume.device = device;
          volume.filesystem = filesystem;
          volume.partitionType = item["parttype"].toString();
          volume.partitionLabel = item["partlabel"].toString();
          volume.mount = mounts.contains("/") ? "/" : mounts.value(0);
          volume.setLabel(item["label"].toString());
          volume.type = type;
          volume.uuid = item["uuid"].toString();
          volume.size = item["size"].toVariant().toULongLong();
          volume.removable = removable;
          volume.readOnly = item["ro"].toBool() || item["ro"].toInt() == 1;
          volume.driveDevice = disk.device;
          if (volume.driveDevice.isEmpty()) {
            const auto parent = item["pkname"].toString();
            volume.driveDevice = parent.isEmpty()         ? device
                                 : parent.startsWith('/') ? parent
                                                          : "/dev/" + parent;
          }
          volume.driveModel = disk.model;
          volume.transport = disk.transport;
          volume.driveSize = disk.size;
          volume.system = system;
          volume.connection = disk.connection;
          volume.driveUuid = disk.uuid;
          volume.deviceSequence = item["disk-seq"].toVariant().toString();
          if (!seen.contains(volume.device) &&
              volume.device.startsWith("/dev/")) {
            seen.insert(volume.device, result.size());
            result << volume;
          } else if (seen.contains(volume.device)) {
            auto &existing = result[seen.value(volume.device)];
            existing.system |= system;
            if (existing.driveDevice != volume.driveDevice) {
              // Shared RAID/LVM nodes have multiple backing disks; keep their
              // logical device together rather than claiming one physical
              // parent.
              existing.driveDevice = existing.device;
              existing.driveModel = "Multiple backing disks";
              existing.driveSize = existing.size;
              existing.transport.clear();
            }
          }
        }
        for (auto child : children)
          visit(child.toObject(), removable, disk);
      };
  for (auto item : document.object()["blockdevices"].toArray())
    visit(item.toObject(), false, {});
  for (auto &volume : result)
    volume.system |= systemDisks.contains(volume.driveKey());
  std::stable_sort(result.begin(), result.end(),
                   [](const Volume &a, const Volume &b) {
                     if ((a.mount == "/") != (b.mount == "/"))
                       return a.mount == "/";
                     return QString::localeAwareCompare(a.name, b.name) < 0;
                   });
  return result;
}
Drives::Drives(QObject *parent, bool automatic, bool autoMount,
               const QString &autoMountSettings, const QString &autoMountSession)
    : QObject(parent), autoMountPolicy(autoMountSettings, autoMountSession), automaticMounting(autoMount) {
  scanningEnabled = automatic;
  connect(
      &scan, &QProcess::finished, this,
      [this](int code, QProcess::ExitStatus status) {
        const auto data = scan.readAllStandardOutput();
        if (code || status != QProcess::NormalExit ||
            !QJsonDocument::fromJson(data).object().contains("blockdevices")) {
          emit message(
              "Drive discovery failed. " +
              QString::fromUtf8(scan.readAllStandardError()).trimmed());
          return;
        }
        volumes = parse(data);
        for (auto &volume : volumes)
          if (volume.mounted()) {
            QStorageInfo storage(volume.mount);
            if (storage.isValid() && storage.isReady()) {
              volume.total = qMax<qint64>(0, storage.bytesTotal());
              volume.available = qMax<qint64>(0, storage.bytesAvailable());
              volume.freeBytes = qMax<qint64>(0, storage.bytesFree());
              volume.spaceKnown = true;
              const auto actual = QFileInfo(QString::fromLocal8Bit(storage.device())).canonicalFilePath();
              const auto expected = QFileInfo(volume.device).canonicalFilePath();
              volume.verifiedMount = !actual.isEmpty() && actual == expected;
            }
          }
        volumes.append(prefixVolumes);
        updateAutoMounts();
        emit changed();
        if (refreshAgain && !busy()) {
          refreshAgain = false;
          refresh();
          return;
        }
        if (!busy() && !openAfterMount.isEmpty()) {
          const QString requested = std::exchange(openAfterMount, QString());
          for (const auto &volume : volumes)
            if (volume.device == requested && volume.mounted())
              emit browse(QUrl::fromLocalFile(volume.mount), mountOrigin);
        }
        if (automaticMounting) mountAutomatically();
      });
  connect(&scan, &QProcess::errorOccurred, this, [this] {
    emit message("Cannot list drives: " + scan.errorString());
  });
  connect(&prefixScan, &QFutureWatcher<QList<Volume>>::finished, this, [this] {
    prefixVolumes = prefixScan.result();
    volumes.removeIf([](const Volume &volume) { return volume.prefix(); });
    volumes.append(prefixVolumes);
    emit changed();
  });
  connect(&operation, &QProcess::finished, this,
          [this](int code, QProcess::ExitStatus status) {
            operationTimeout.stop();
            const QString output =
                QString::fromUtf8(operation.readAllStandardError()).trimmed();
            if (code || status != QProcess::NormalExit) {
              openAfterMount.clear();
              emit message(output.isEmpty() ? "Drive operation failed."
                                            : output);
            } else
              emit message("Drive operation completed.");
            refresh();
          });
  connect(&operation, &QProcess::errorOccurred, this, [this] {
    operationTimeout.stop();
    openAfterMount.clear();
    emit message("Cannot start drive operation: " + operation.errorString());
  });
  connect(&timer, &QTimer::timeout, this, &Drives::refresh);
  timer.setInterval(5000);
  operationTimeout.setSingleShot(true);
  operationTimeout.setInterval(120000);
  connect(&operationTimeout, &QTimer::timeout, this, [this] {
    if (busy()) operation.kill();
  });
  if (automatic) {
    timer.start();
    QTimer::singleShot(0, this, &Drives::refresh);
  }
}
void Drives::refresh() {
  if (!scanningEnabled)
    return;
  if (busy())
    return;
  if (scan.state() != QProcess::NotRunning) {
    refreshAgain = true;
    return;
  }
  if (!prefixScan.isRunning()) {
    const auto locations = PrefixDrives::Locations::environment();
    prefixScan.setFuture(QtConcurrent::run([locations] { return PrefixDrives::discover(locations); }));
  }
  scan.start("lsblk", {"--json", "--bytes", "--output",
                       "PATH,NAME,TYPE,FSTYPE,LABEL,SIZE,MOUNTPOINTS,RO,RM,"
                       "UUID,PKNAME,MODEL,TRAN,DISK-SEQ,PARTTYPE,PARTLABEL"});
}
void Drives::updateAutoMounts() {
  QString error;
  if (!autoMountPolicy.observe(volumes, &error)) emit message(error);
}
AutoMountPolicy::Choice Drives::autoMountChoice(const QString &drive, const QString &uuid) const {
  return autoMountPolicy.choice(drive, volumes, uuid);
}
bool Drives::setAutoMount(const QString &drive, bool enabled, const QString &uuid, QString *failure) {
  QString error;
  const bool saved = autoMountPolicy.setEnabled(drive, volumes, enabled, &error, uuid);
  if (!saved) {
    if (failure) *failure = error;
    emit message(error);
  }
  emit changed();
  return saved;
}

void Drives::volumeRelabeled(const Volume &previous, const QString &label) {
  for (auto &v : volumes) {
    if (v.device == previous.device && v.uuid == previous.uuid && v.deviceSequence == previous.deviceSequence) {
      v.setLabel(label);
      break;
    }
  }
  emit changed();
  refresh();
}
void Drives::mountAutomatically() {
  if (busy()) return;
  Volume volume; QString error;
  if (!autoMountPolicy.next(volumes, &volume, &error)) {
    if (!error.isEmpty()) emit message(error);
    return;
  }
  // Use the UUID link for the operation too: a reused /dev/sdX name must not
  // turn a connection race into mounting an unrelated filesystem.
  // Internal data disks may require the session's normal polkit dialog even
  // after a previous successful mount. Let UDisks request that authorization.
  operation.start("udisksctl", {"mount", "-b", "/dev/disk/by-uuid/" + volume.uuid});
  operationTimeout.start();
}
Drives::~Drives() {
  timer.stop();
  operationTimeout.stop();
  for (auto *process : {&scan, &operation}) {
    disconnect(process, nullptr, this, nullptr);
    if (process->state() != QProcess::NotRunning) {
      process->kill();
      process->waitForFinished(1000);
    }
  }
}
void Drives::operate(const Volume &snapshot, const QString &action,
                     QWidget *parent) {
  if (busy()) {
    emit message("A drive operation is already running.");
    return;
  }
  // Resolve against the latest inventory. An unplugged/replaced device must
  // never inherit a stale menu's operation.
  const auto found =
      std::find_if(volumes.cbegin(), volumes.cend(), [&](const Volume &v) {
        return v.device == snapshot.device && v.uuid == snapshot.uuid;
      });
  if (found == volumes.cend()) {
    emit message(
        "This drive changed or was disconnected. Refresh and try again.");
    refresh();
    return;
  }
  const Volume volume = *found;
  if (volume.prefix() && action != "open") {
    emit message("Wine and Steam drives are folders. Open the drive to manage its files.");
    return;
  }
  if (action == "open" && volume.mounted()) {
    const auto location = mountedLocation(volume);
    if (!location.isEmpty())
      emit browse(location, parent);
    return;
  }
  if ((action == "mount" || action == "force" || action == "open") &&
      !volume.mountable()) {
    emit message("This volume cannot be mounted here. Use Control Panel for "
                 "encrypted or unformatted devices.");
    return;
  }
  if (action == "force" &&
      QMessageBox::question(
          parent, FusionI18n::text("Force mount"),
          "Try the filesystem's force option for “" + volume.name +
              "”?\n\nUse normal Mount first. Force mounting can bypass "
              "filesystem checks; it does not repair the filesystem.",
          QMessageBox::Yes | QMessageBox::Cancel,
          QMessageBox::Cancel) != QMessageBox::Yes)
    return;
  QStringList args;
  if (action == "unmount") {
    if (!volume.mounted() || volume.mount == "/" || volume.mount == "/home" ||
        volume.mount == "/boot" || volume.mount.startsWith("/boot/"))
      return;
    QString error;
    if (!autoMountPolicy.suppress(volume, &error)) {
      emit message("Could not pause Auto mount for this connection. " + error);
      return;
    }
    args = FusionVolumes::unmount(volume.device);
  } else if (action == "mount" || action == "force" || action == "open") {
    if (volume.mounted())
      return;
    args = FusionVolumes::mount(volume.device, action == "force");
    if (action == "open") {
      openAfterMount = volume.device;
      mountOrigin = parent;
    }
  } else if (action == "eject" && volume.usb() && !volume.mounted()) {
    args = {"power-off", "-b", volume.device};
  } else
    return;
  emit message("Working on “" + volume.name + "”…");
  operation.start("udisksctl", args);
}
void Drives::menu(Volume volume, const QPoint &position,
                  QWidget *parent) {
  QMenu menu(parent);
  menu.setObjectName("volumeContextMenu");
  if (volume.prefix()) {
    auto *open = menu.addAction(Fusion::menuIcon("document-open"), FusionI18n::text("Open C: drive"));
    emit populateFileMenu(&menu, volume);
    menu.addSeparator();
    auto *copy = menu.addAction(Fusion::menuIcon("edit-copy-path"), FusionI18n::text("Copy folder path"));
    auto *properties = menu.addAction(Fusion::menuIcon("document-properties"), FusionI18n::text("Properties…"));
    const auto *chosen = menu.exec(position);
    if (chosen == open) operate(volume, "open", parent);
    else if (chosen == copy) QApplication::clipboard()->setText(volume.mount);
    else if (chosen == properties) showProperties(volume, parent);
    return;
  }
  auto *open = menu.addAction(Fusion::menuIcon("document-open"),
                              volume.mounted() ? "Open" : "Mount and open");
  open->setEnabled(volume.mounted() || volume.mountable());
  emit populateFileMenu(&menu, volume);
  menu.addSeparator();
  auto *mount = menu.addAction(Fusion::menuIcon("media-mount"), FusionI18n::text("Mount"));
  mount->setEnabled(!volume.mounted() && volume.mountable());
  auto *unmount = menu.addAction(Fusion::menuIcon("media-eject"), FusionI18n::text("Unmount"));
  unmount->setEnabled(volume.mounted() && volume.mount != "/" &&
                      volume.mount != "/home" &&
                      !volume.mount.startsWith("/boot"));
  auto *force = menu.addAction(Fusion::menuIcon("media-mount"), FusionI18n::text("Force mount…"));
  force->setEnabled(mount->isEnabled());
  auto *eject = volume.usb() ? menu.addAction(Fusion::menuIcon("media-eject"),
                                              FusionI18n::text("Safely remove drive"))
                             : nullptr;
  if (eject) {
    eject->setEnabled(!volume.mounted());
    eject->setToolTip(FusionI18n::text("Unmount this drive's volumes before removing it."));
  }
  menu.addSeparator();
  auto *formatAction = menu.addAction(Fusion::menuIcon("drive-harddisk"), FusionI18n::text("Format…"));
  auto *copy = menu.addAction(Fusion::menuIcon("edit-copy-path"), FusionI18n::text("Copy device path"));
  auto *properties =
      menu.addAction(Fusion::menuIcon("document-properties"), FusionI18n::text("Properties…"));
  const auto *chosen = menu.exec(position);
  if (chosen == open)
    operate(volume, "open", parent);
  else if (chosen == mount)
    operate(volume, "mount", parent);
  else if (chosen == unmount)
    operate(volume, "unmount", parent);
  else if (chosen == force)
    operate(volume, "force", parent);
  else if (eject && chosen == eject)
    operate(volume, "eject", parent);
  else if (chosen == formatAction)
    format(volume.device, volume.size, volume.uuid, volume.deviceSequence, parent);
  else if (chosen == copy)
    QApplication::clipboard()->setText(volume.device);
  else if (chosen == properties)
    showProperties(volume, parent);
}
void Drives::format(QString device, quint64 size, const QString &uuid, const QString &sequence, QWidget *parent) {
  DriveFormatDialog dialog(parent, Fusion::root(), device, size, uuid, sequence);
  if (dialog.exec() == QDialog::Accepted) emit message(tr("Formatted %1.").arg(device));
  refresh();
}

QUrl Drives::mountedLocation(const Volume &snapshot) {
  const auto found =
      std::find_if(volumes.cbegin(), volumes.cend(), [&](const Volume &v) {
        return v.device == snapshot.device && v.uuid == snapshot.uuid &&
               v.mount == snapshot.mount;
      });
  if (found == volumes.cend() || !found->mounted()) {
    emit message("Mount this volume before accessing its files.");
    return {};
  }
  if (found->prefix()) {
    const QFileInfo folder(found->mount);
    if (folder.isDir() && folder.canonicalFilePath() == found->device) return QUrl::fromLocalFile(found->mount);
    emit message("This prefix was moved or removed. Refresh and try again.");
    refresh();
    return {};
  }
  QStorageInfo storage(found->mount);
  const auto actual =
      QFileInfo(QString::fromLocal8Bit(storage.device())).canonicalFilePath();
  const auto expected = QFileInfo(found->device).canonicalFilePath();
  if (!storage.isReady() || actual.isEmpty() || expected.isEmpty() ||
      actual != expected) {
    emit message("This drive's mount changed. Refresh and try again.");
    refresh();
    return {};
  }
  return QUrl::fromLocalFile(found->mount);
}
void Drives::showProperties(const Volume &volume, QWidget *parent) {
  if (volume.prefix()) {
    const auto location = mountedLocation(volume);
    if (location.isEmpty()) return;
    auto *dialog = new KPropertiesDialog(location, parent);
    dialog->setAttribute(Qt::WA_DeleteOnClose); dialog->show();
    return;
  }
  auto *dialog = new DriveProperties(volume, this, parent);
  dialog->setAttribute(Qt::WA_DeleteOnClose);
  dialog->show();
}
bool Volume::compactCard() const {
  // Mounted data takes priority over stale partition labels. Never classify a
  // data drive by size, or assume every FAT-formatted USB drive is boot media.
  if (QStringList{"/", "/home", "/usr", "/var", "/opt", "/srv"}.contains(mount)) return false;
  if (QStringList{"/boot", "/boot/efi", "/efi"}.contains(mount)) return true;
  const auto role = partitionType.toLower();
  if (QStringList{"c12a7328-f81f-11d2-ba4b-00a0c93ec93b", // EFI System
                  "21686148-6449-6e6f-744e-656564454649", // BIOS boot
                  "e3c9e316-0b5c-4db8-817d-f92df00215ae", // Microsoft reserved
                  "de94bba4-06d1-4d40-a16a-bfd50179d6ac", // Windows recovery
                  "bc13c2ff-59e6-4262-a352-b275fd6f7172", // Extended boot loader
                  "0657fd6d-a4ab-43c4-84e5-0933c84b4f4f", // Linux swap
                  "0xef", "ef", "0x82", "82"}.contains(role)) return true;
  if (filesystem == "swap") return true;
  const auto fat = QStringList{"vfat", "fat", "fat16", "fat32"}.contains(filesystem.toLower());
  // Ventoy's dedicated boot partition uses this label even on MBR media.
  // See https://www.ventoy.net/en/doc_disk_layout.html and /en/faq.html.
  if (fat && (name.compare("VTOYEFI", Qt::CaseInsensitive) == 0 ||
              partitionLabel.compare("VTOYEFI", Qt::CaseInsensitive) == 0)) return true;
  static const QRegularExpression bootLabel("(^|[ _-])(efi|esp|boot)([ _-]|$)", QRegularExpression::CaseInsensitiveOption);
  return fat && (bootLabel.match(name).hasMatch() || bootLabel.match(partitionLabel).hasMatch());
}
