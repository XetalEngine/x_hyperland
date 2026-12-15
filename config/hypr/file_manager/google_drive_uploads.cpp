#include "google_drive_uploads.h"
#include "google_drive.h"
#include "core.h"
#include "../language/translation.hpp"
#include <QProcess>
#include <QtWidgets>

namespace {
class UploadMonitor final : public QObject {
  Q_OBJECT
public:
  static UploadMonitor *instance() {
    static auto *monitor = new UploadMonitor(qApp);
    return monitor;
  }
  void observe(QWidget *host) {
    if (hosts.contains(host)) return;
    hosts.insert(host);
    host->installEventFilter(this);
    connect(host, &QObject::destroyed, this, [this, host] { hosts.remove(host); scheduleSync(); });
    scheduleSync();
  }
  QJsonObject snapshot() const { return current; }
signals:
  void changed(const QJsonObject &snapshot);
private:
  explicit UploadMonitor(QObject *parent) : QObject(parent) {
    syncTimer.setSingleShot(true);
    connect(&syncTimer, &QTimer::timeout, this, &UploadMonitor::sync);
    connect(GoogleDrive::instance(), &GoogleDrive::changed, this, &UploadMonitor::scheduleSync);
    connect(qApp, &QCoreApplication::aboutToQuit, this, [this] {
      syncTimer.stop();
      if (auto *process = worker) { process->kill(); process->waitForFinished(500); }
    });
  }
  bool eventFilter(QObject *object, QEvent *event) override {
    if (event->type() == QEvent::Show || event->type() == QEvent::Hide) scheduleSync();
    return QObject::eventFilter(object, event);
  }
  void scheduleSync() { syncTimer.start(0); }
  void publish(const QJsonObject &value) {
    if (value == current) return;
    current = value;
    emit changed(current);
  }
  void sync() {
    auto *drive = GoogleDrive::instance();
    const QUrl account = drive->rootUrl();
    const bool visible = std::any_of(hosts.cbegin(), hosts.cend(), [](QWidget *host) { return host->isVisible(); });
    if (!visible || account != watching || account.isEmpty()) {
      if (worker) {
        auto *old = worker;
        worker = nullptr;
        old->kill();
      }
      watching = QUrl();
      publish({});
    }
    if (!visible || account.isEmpty() || worker) return;
    watching = account;
    auto *process = new QProcess(this);
    worker = process;
    process->setStandardErrorFile(QProcess::nullDevice());
    connect(process, &QProcess::readyReadStandardOutput, this, [this, process] {
      while (worker == process && process->canReadLine()) {
        const auto doc = QJsonDocument::fromJson(process->readLine());
        if (doc.isObject()) publish(doc.object());
      }
    });
    auto ended = [this, process] {
      if (worker == process) {
        worker = nullptr;
        publish({{"available", false}, {"interrupted", !current["rows"].toArray().isEmpty() || current["interrupted"].toBool()}});
        syncTimer.start(2000);
      }
      process->deleteLater();
    };
    connect(process, &QProcess::finished, this, ended);
    connect(process, &QProcess::errorOccurred, this, [ended](QProcess::ProcessError error) {
      if (error == QProcess::FailedToStart) ended();
    });
    process->start("/usr/bin/python3", {Fusion::root() + "/file_manager/google_drive_progress.py", drive->controlSocket()});
  }
  QSet<QWidget *> hosts;
  QTimer syncTimer;
  QProcess *worker = nullptr;
  QUrl watching;
  QJsonObject current;
};

QString phaseText(const QString &state) {
  if (state == "uploading") return FusionI18n::text("Uploading to Google Drive");
  if (state == "waiting") return FusionI18n::text("Waiting to upload");
  if (state == "retrying") return FusionI18n::text("Retrying upload");
  if (state == "finalizing") return FusionI18n::text("Finishing upload");
  if (state == "complete") return FusionI18n::text("Uploaded to Google Drive");
  if (state == "canceled") return FusionI18n::text("Upload canceled");
  if (state == "failed") return FusionI18n::text("Upload failed");
  if (state == "unconfirmed") return FusionI18n::text("Upload could not be confirmed");
  return FusionI18n::text("Checking uploads…");
}
int percentage(const QJsonObject &row) {
  if (row["state"] == "complete") return 100;
  const qint64 size = row["size"].toInteger(-1);
  if (size <= 0 || !row.contains("bytes")) return -1;
  return qBound(0, int(100.0 * qMin(row["bytes"].toInteger(), size) / size), 99);
}
QString amountText(const QJsonObject &row) {
  if (!row.contains("bytes")) return {};
  const auto locale = QLocale();
  QString amount = locale.formattedDataSize(row["bytes"].toInteger());
  const auto size = row["size"].toInteger(-1);
  if (size >= 0) amount += " / " + locale.formattedDataSize(size);
  const int percent = percentage(row);
  if (percent >= 0) amount.prepend(locale.toString(percent) + locale.percent() + "   ");
  const auto speed = row["speed"].toInteger();
  if (speed > 0) amount += "   " + FusionI18n::text("%1/s").arg(locale.formattedDataSize(speed));
  return amount;
}

class UploadPanel final : public QFrame {
public:
  UploadPanel(QWidget *host, bool detailed) : QFrame(host), detailed(detailed) {
    setObjectName(detailed ? "driveUploadDetails" : "driveUploadIndicator");
    if (!detailed) setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Maximum);
    setFrameShape(detailed ? QFrame::NoFrame : QFrame::StyledPanel);
    auto *layout = new QVBoxLayout(this);
    layout->setContentsMargins(12, 6, 12, 6);
    layout->setSpacing(3);
    auto *heading = new QHBoxLayout;
    heading->setSpacing(8);
    auto *icon = new QLabel;
    icon->setToolTip(FusionI18n::text("My Google Drive"));
    icon->setPixmap(Fusion::icon("cloud-upload", "go-up").pixmap(20, 20));
    heading->addWidget(icon);
    phase = new QLabel;
    phase->setObjectName("driveUploadPhase");
    auto bold = phase->font(); bold.setBold(true); phase->setFont(bold);
    heading->addWidget(phase);
    name = new QLabel;
    name->setObjectName("driveUploadFile");
    name->setTextFormat(Qt::PlainText);
    name->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
    heading->addWidget(name, 1);
    if (!detailed) {
      auto *details = new QPushButton(FusionI18n::text("Upload status"));
      connect(details, &QPushButton::clicked, this, [this] { DriveUploads::showStatus(window()); });
      heading->addWidget(details);
    }
    layout->addLayout(heading);
    auto *line = new QHBoxLayout;
    progress = new QProgressBar;
    progress->setObjectName("driveUploadProgress");
    progress->setAccessibleName(FusionI18n::text("Upload status"));
    progress->setTextVisible(false);
    progress->setMinimumWidth(30);
    progress->setFixedHeight(18);
    line->addWidget(progress, 1);
    amount = new QLabel;
    amount->setObjectName("driveUploadAmount");
    line->addWidget(amount);
    layout->addLayout(line);
    note = new QLabel;
    note->setWordWrap(true);
    layout->addWidget(note);
    if (detailed) {
      files = new QTreeWidget;
      files->setRootIsDecorated(false);
      files->setAlternatingRowColors(true);
      files->setHeaderLabels({FusionI18n::text("File"), FusionI18n::text("Status"), FusionI18n::text("Progress")});
      files->header()->setStretchLastSection(false);
      files->header()->setSectionResizeMode(0, QHeaderView::Stretch);
      files->header()->setSectionResizeMode(1, QHeaderView::ResizeToContents);
      files->header()->setSectionResizeMode(2, QHeaderView::ResizeToContents);
      layout->addWidget(files);
    }
    auto *monitor = UploadMonitor::instance();
    monitor->observe(host);
    connect(monitor, &UploadMonitor::changed, this, &UploadPanel::render);
    render(monitor->snapshot());
  }
private:
  void render(const QJsonObject &snapshot) {
    const auto rows = snapshot["rows"].toArray();
    const bool available = snapshot["available"].toBool();
    const bool warning = snapshot["outOfSpace"].toBool() || snapshot["errors"].toBool();
    if (!detailed) setVisible(!rows.isEmpty() || warning || snapshot["recent"].toBool() ||
                              snapshot["interrupted"].toBool() || !snapshot["confirming"].toString().isEmpty());
    QJsonObject row;
    int active = 0;
    for (int i = 0; i < rows.size(); ++i) {
      const auto item = rows.at(i).toObject();
      const auto state = item["state"].toString();
      const bool sending = state == "uploading" || state == "finalizing";
      if (row.isEmpty() || (sending && !active)) row = item;
      if (sending) ++active;
      if (files && rows.size() > 1) {
        auto *entry = files->topLevelItem(i);
        if (!entry) entry = new QTreeWidgetItem(files);
        entry->setText(0, item["name"].toString());
        entry->setToolTip(0, entry->text(0));
        entry->setText(1, phaseText(state));
        entry->setText(2, amountText(item));
      }
    }
    if (files) {
      const int count = rows.size() > 1 ? int(rows.size()) : 0;
      while (files->topLevelItemCount() > count) delete files->takeTopLevelItem(files->topLevelItemCount() - 1);
      files->setVisible(count > 0);
    }
    if (row.isEmpty() && !snapshot["confirming"].toString().isEmpty())
      row = {{"name", snapshot["confirming"]}, {"state", "checking"}};
    if (row.isEmpty() && (snapshot["recent"].toBool() || detailed)) row = snapshot["last"].toObject();
    QString title;
    if (!GoogleDrive::instance()->signedIn()) title = FusionI18n::text("Sign in with Google");
    else if (snapshot.isEmpty()) title = FusionI18n::text("Checking uploads…");
    else if (!available) title = FusionI18n::text("Upload progress unavailable");
    else if (!row.isEmpty()) title = phaseText(row["state"].toString());
    else title = warning ? FusionI18n::text("Upload status") : FusionI18n::text("No pending uploads.");
    phase->setText(title);
    const auto path = row["name"].toString();
    name->setText(QFileInfo(path).fileName());
    name->setToolTip(path);
    const int percent = percentage(row);
    progress->setRange(0, percent < 0 ? 0 : 100);
    if (percent >= 0) progress->setValue(percent);
    progress->setVisible(available && (!rows.isEmpty() || row["state"] == "complete" || row["state"] == "checking"));
    amount->setText(amountText(row));
    amount->setVisible(!amount->text().isEmpty());
    QStringList notes;
    if (rows.size() > 1) notes << FusionI18n::text("%1 uploading · %2 waiting").arg(active).arg(rows.size() - active);
    if (snapshot["outOfSpace"].toBool()) notes << FusionI18n::text("Free up local disk space for the Drive upload cache.");
    if (snapshot["errors"].toBool() || row["state"] == "failed")
      notes << FusionI18n::text("Some uploads need attention. Check your connection, Drive storage and folder permissions.");
    note->setText(notes.join("   "));
    note->setVisible(!notes.isEmpty());
  }
  bool detailed;
  QLabel *phase, *name, *amount, *note;
  QProgressBar *progress;
  QTreeWidget *files = nullptr;
};
}

QWidget *DriveUploads::indicator(QWidget *window) { return new UploadPanel(window, false); }

void DriveUploads::showStatus(QWidget *parent) {
  static QPointer<QDialog> open;
  if (open) { open->show(); open->raise(); open->activateWindow(); return; }
  auto *dialog = new QDialog(parent->window());
  open = dialog;
  dialog->setAttribute(Qt::WA_DeleteOnClose);
  dialog->setWindowTitle(FusionI18n::text("My Google Drive") + " · " + FusionI18n::text("Upload status"));
  auto *layout = new QVBoxLayout(dialog);
  layout->addWidget(new UploadPanel(dialog, true));
  auto *buttons = new QDialogButtonBox(QDialogButtonBox::Close);
  QObject::connect(buttons, &QDialogButtonBox::rejected, dialog, &QDialog::reject);
  layout->addWidget(buttons);
  dialog->resize(600, dialog->sizeHint().height());
  dialog->show();
}

#include "google_drive_uploads.moc"
