#include "google_drive.h"
#include "google_drive_setup.h"
#include "google_drive_uploads.h"
#include "core.h"
#include "../language/translation.hpp"
#include <KMountPoint>
#include <QLocalSocket>
#include <QtWidgets>
#include <QProcess>
#include <sys/stat.h>
#include <unistd.h>

namespace {
QString runtimeRoot() {
  const auto runtime = qEnvironmentVariable("XDG_RUNTIME_DIR", "/run/user/" + QString::number(getuid()));
  return runtime + "/hyperfusion-google-drive";
}
QString accountRoot() {
  return QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation) + "/hyperfusion/google-drive";
}
bool below(const QString &path, const QString &root) {
  return path == root || path.startsWith(root + '/');
}
}

GoogleDrive *GoogleDrive::instance() {
  static auto *drive = new GoogleDrive(qApp);
  return drive;
}
GoogleDrive::GoogleDrive(QObject *parent) : QObject(parent) {
  // The helper publishes whole accounts by rename. Watching their parents also sees logout
  // and sign-in in other Files processes without polling Google or starting a helper.
  for (const auto &path : {accountRoot(), runtimeRoot()}) {
    QDir().mkpath(QFileInfo(path).absolutePath());
    ::mkdir(QFile::encodeName(path).constData(), 0700);
    if (QFileInfo(path).isDir()) watcher.addPath(path);
  }
  connect(&watcher, &QFileSystemWatcher::directoryChanged, this, &GoogleDrive::refresh);
  refresh();
}
void GoogleDrive::refresh() {
  QString id, name, label, image;
  bool session = false;
  const bool clientFile = QFileInfo("/etc/hyperfusion/google-drive-client.json").isFile() ||
      QFileInfo(Fusion::root() + "/file_manager/google-drive-client.json").isFile();
  for (const auto &path : {accountRoot() + "/account", runtimeRoot() + "/session-account"}) {
    QFile file(path + "/profile.json");
    if (!file.open(QIODevice::ReadOnly)) continue;
    const auto profile = QJsonDocument::fromJson(file.read(8192)).object();
    const auto candidate = profile.value("id").toString();
    static const QRegularExpression valid("^[a-f0-9]{32}$");
    if (!valid.match(candidate).hasMatch()) continue;
    id = candidate;
    name = profile.value("name").toString();
    label = profile.value("app_name").toString();
    if (QFileInfo::exists(path + "/avatar.png")) image = path + "/avatar.png";
    session = path.startsWith(runtimeRoot() + '/');
    break;
  }
  if (identity == id && accountName == name && appLabel == label && avatar == image && sessionOnly == session && hasClientFile == clientFile) return;
  identity = id; accountName = name; appLabel = label; avatar = image; sessionOnly = session; hasClientFile = clientFile;
  emit changed();
}
QString GoogleDrive::description() const {
  if (!signedIn()) return hasClientFile ? FusionI18n::text("Sign in with Google") : FusionI18n::text("Set up your Google app");
  QStringList details;
  if (!accountName.isEmpty()) details << accountName;
  if (!appLabel.isEmpty() && appLabel != accountName) details << appLabel;
  if (sessionOnly) details << (details.isEmpty() ? FusionI18n::text("Signed in for this session") : FusionI18n::text("this session"));
  return details.isEmpty() ? FusionI18n::text("Open your files") : details.join(" · ");
}
QString GoogleDrive::icon() const { return avatar.isEmpty() ? QStringLiteral("google-drive") : avatar; }
bool GoogleDrive::contains(const QUrl &url) {
  if (!url.isLocalFile()) return false;
  const auto path = QDir::cleanPath(url.toLocalFile());
  const auto prefix = runtimeRoot() + '/';
  if (!path.startsWith(prefix)) return false;
  static const QRegularExpression drive("^[a-f0-9]{32}/My Google Drive(?:/|$)");
  return drive.match(path.mid(prefix.size())).hasMatch();
}
QUrl GoogleDrive::rootUrl() const {
  if (!signedIn()) return {};
  return QUrl::fromLocalFile(runtimeRoot() + '/' + identity + "/My Google Drive");
}
bool GoogleDrive::owns(const QUrl &url) const {
  return signedIn() && url.isLocalFile() && below(QDir::cleanPath(url.toLocalFile()), rootUrl().toLocalFile());
}
bool GoogleDrive::isMounted(const QUrl &url) const {
  if (!owns(url)) return false;
  const auto root = rootUrl().toLocalFile();
  for (const auto &mount : KMountPoint::currentMountPoints())
    if (mount->mountPoint() == root)
      return mount->mountType() == "fuse.rclone" && mount->mountedFrom() == "fusion-drive-" + identity;
  return false;
}
QString GoogleDrive::controlSocket() const { return runtimeRoot() + "/vfs.sock"; }
bool GoogleDrive::readyForUploads(const QUrl &url) const {
  if (!isMounted(url)) return false;
  QLocalSocket probe;
  probe.connectToServer(controlSocket());
  return probe.state() == QLocalSocket::ConnectedState || probe.waitForConnected(0);
}
void GoogleDrive::addSharingMenu(QMenu &menu, QWidget *parent, const QUrl &url) {
  if (!owns(url) || url.matches(rootUrl(), QUrl::StripTrailingSlash)) return;
  auto *shareMenu = menu.addMenu(QIcon::fromTheme("document-share"), FusionI18n::text("Share"));
  shareMenu->setObjectName("googleDriveShare");
  auto *anyone = shareMenu->addMenu(FusionI18n::text("Anyone with the link"));
  anyone->addAction(FusionI18n::text("Generate link"), this, [this, parent, url] { share(parent, url, true); });
  shareMenu->addAction(FusionI18n::text("Private"), this, [this, parent, url] { share(parent, url, false); });
}
void GoogleDrive::share(QWidget *parent, const QUrl &url, bool link) {
  auto *dialog = new QDialog(parent->window());
  dialog->setAttribute(Qt::WA_DeleteOnClose);
  dialog->setWindowTitle(FusionI18n::text("Share") + QStringLiteral(" · ") + url.fileName());
  dialog->setWindowModality(Qt::WindowModal);
  auto *layout = new QVBoxLayout(dialog);
  auto *status = new QLabel(FusionI18n::text("Updating link access…"), dialog);
  status->setTextFormat(Qt::PlainText); status->setWordWrap(true);
  layout->addWidget(status);
  auto *field = new QLineEdit(dialog);
  field->setObjectName("googleDriveShareLink"); field->setReadOnly(true); field->hide(); layout->addWidget(field);
  auto *buttons = new QDialogButtonBox(QDialogButtonBox::Close, dialog);
  auto *copy = buttons->addButton(FusionI18n::text("Copy link"), QDialogButtonBox::ActionRole);
  copy->hide();
  connect(copy, &QPushButton::clicked, dialog, [dialog, field] {
    QApplication::clipboard()->setText(field->text()); dialog->accept();
  });
  connect(buttons, &QDialogButtonBox::rejected, dialog, &QDialog::reject);
  layout->addWidget(buttons);
  auto *job = new QProcess(this);
  job->setStandardErrorFile(QProcess::nullDevice());
  connect(job, &QProcess::started, job, [job, url, link] {
    job->write(QJsonDocument(QJsonObject{{"path", url.toLocalFile()}, {"access", link ? "link" : "private"}}).toJson(QJsonDocument::Compact));
    job->closeWriteChannel();
  });
  connect(job, &QProcess::finished, dialog, [job, link, status, field, copy](int code, QProcess::ExitStatus exit) {
    const auto reply = QJsonDocument::fromJson(job->readAllStandardOutput()).object();
    const auto address = QUrl(reply["url"].toString(), QUrl::StrictMode);
    if (code || exit != QProcess::NormalExit || reply["access"] != (link ? "link" : "private") ||
        (link && (address.scheme() != "https" || address.host().isEmpty()))) {
      status->setText(FusionI18n::text(reply["error"].toString("Google could not confirm the sharing change. Check Drive and try again.")));
    } else if (link) {
      status->setText(FusionI18n::text("Anyone with this link can view the item."));
      field->setText(reply["url"].toString()); field->show(); field->setFocus(); field->selectAll(); copy->show(); copy->setDefault(true);
    } else {
      status->setText(FusionI18n::text("General link access is off. People, groups and organizations with separate access keep it."));
    }
  });
  connect(job, &QProcess::finished, job, &QObject::deleteLater);
  connect(job, &QProcess::errorOccurred, dialog, [status](QProcess::ProcessError error) {
    if (error == QProcess::FailedToStart) status->setText(FusionI18n::text("The Google Drive connection could not be completed."));
  });
  connect(job, &QProcess::errorOccurred, job, [job](QProcess::ProcessError error) {
    if (error == QProcess::FailedToStart) job->deleteLater();
  });
  dialog->resize(475, dialog->sizeHint().height());
  dialog->open();
  job->start("/usr/bin/python3", {Fusion::root() + "/file_manager/google_drive.py", "share"});
}
void GoogleDrive::open(QWidget *parent, std::function<void(const QUrl &)> onOpen) {
  if (raiseDialog()) return;
  refresh();
  if (!signedIn() && !hasClientFile) setUpApp(parent, std::move(onOpen));
  else act(parent, Action::Open, std::move(onOpen));
}
bool GoogleDrive::raiseDialog() {
  QDialog *active = progress ? progress : static_cast<QDialog *>(setupWindow.data());
  if (!active) return false;
  active->raise(); active->activateWindow();
  return true;
}
void GoogleDrive::setUpApp(QWidget *parent, std::function<void(const QUrl &)> onOpen) {
  if (raiseDialog()) return;
  auto *form = new GoogleDriveSetup(parent->window());
  setupWindow = form;
  QPointer<QWidget> owner(parent);
  connect(parent, &QObject::destroyed, form, &QDialog::reject);
  connect(form, &GoogleDriveSetup::connectRequested, form, [this, owner, form, onOpen = std::move(onOpen)] {
    if (!owner) return;
    form->showError({});
    act(owner, Action::Connect, onOpen, form);
  });
  form->open();
}
void GoogleDrive::openWebsite(QWidget *parent) {
  if (!QDesktopServices::openUrl(QUrl("https://drive.google.com/")))
    QMessageBox::warning(parent, FusionI18n::text("My Google Drive"), FusionI18n::text("Your default browser could not open drive.google.com."));
}
void GoogleDrive::logout(QWidget *parent) { act(parent, Action::Logout, {}); }
void GoogleDrive::uploadStatus(QWidget *parent) { DriveUploads::showStatus(parent); }
void GoogleDrive::act(QWidget *parent, Action action, std::function<void(const QUrl &)> onOpen, GoogleDriveSetup *setup) {
  if (progress) { progress->raise(); progress->activateWindow(); return; }
  const QString title = FusionI18n::text("My Google Drive");
  const bool opening = action == Action::Open || action == Action::Connect;
  const bool signingIn = opening && !signedIn();
  const QString label = action == Action::Install ? FusionI18n::text("Installing Google Drive support…") :
      action == Action::Logout ? FusionI18n::text("Disconnecting Drive and forgetting this account…") :
      signingIn ? FusionI18n::text("Finish signing in with Google in your browser.") :
      FusionI18n::text("Opening My Google Drive…");
  auto *dialog = new QProgressDialog(label, signingIn ? FusionI18n::text("Cancel") : QString(), 0, 0, setup ? setup : parent->window());
  if (signingIn) {
    QString message = label.toHtmlEscaped();
    if (setup) {
      const auto audience = setup->cloudUrl("/auth/audience").toString(QUrl::FullyEncoded).toHtmlEscaped();
      message += "<br><br>" + FusionI18n::text("If Google says only approved testers can sign in, open "
          "<a href=\"%1\">Audience → Test users</a>, add your sign-in email and save. Then choose Cancel here and connect again.").arg(audience);
    }
    auto *instructions = new QLabel(message);
    instructions->setObjectName("googleDriveBrowserInstructions");
    instructions->setTextFormat(Qt::RichText);
    instructions->setOpenExternalLinks(true);
    instructions->setWordWrap(true);
    instructions->setMinimumWidth(320);
    instructions->setMinimumHeight(instructions->heightForWidth(320));
    dialog->setLabel(instructions);
  }
  dialog->setWindowTitle(title);
  dialog->setWindowModality(Qt::WindowModal);
  dialog->setMinimumDuration(0);
  dialog->setAutoClose(false);
  dialog->setAutoReset(false);
  auto *job = new QProcess(this);
  job->setStandardErrorFile(QProcess::nullDevice());
  progress = dialog;
  QPointer<QWidget> owner(parent);
  QPointer<GoogleDriveSetup> form(setup);
  QPointer<QProgressDialog> prompt(dialog);
  if (signingIn) {
    connect(dialog, &QProgressDialog::canceled, job, [job] { job->setProperty("cancelled", true); job->terminate(); });
    connect(qApp, &QCoreApplication::aboutToQuit, job, [job] {
      if (job->state() != QProcess::NotRunning) {
        job->setProperty("cancelled", true); job->terminate(); job->waitForFinished(1500);
      }
    });
  }
  connect(dialog, &QObject::destroyed, job, [this, job, signingIn] {
    progress = nullptr;
    if (signingIn && job->state() != QProcess::NotRunning) { job->setProperty("cancelled", true); job->terminate(); }
  });
  auto finish = [this, job, owner, prompt, form, personal = bool(setup), opening, title, action, onOpen = std::move(onOpen)]() {
    const bool cancelled = job->property("cancelled").toBool();
    const auto reply = QJsonDocument::fromJson(job->readAllStandardOutput()).object();
    if (prompt) { prompt->hide(); delete prompt.data(); }
    job->deleteLater();
    refresh();
    if (!owner || (personal && !form)) return;
    if (cancelled) {
      if (form && signedIn()) form->accept();
      return;
    }
    if (!reply.contains("error") && job->exitStatus() == QProcess::NormalExit && job->exitCode() == 0 && !reply.isEmpty()) {
      if (action == Action::Logout) return;
      if (action == Action::Install) {
        if (form) act(owner, Action::Connect, onOpen, form);
        else open(owner, onOpen);
        return;
      }
      const auto url = QUrl::fromLocalFile(reply.value("path").toString());
      if (owns(url)) {
        if (form) form->accept();
        onOpen(url);
        return;
      }
    }
    QString error = reply.value("error").toString();
    if (error.isEmpty()) error = FusionI18n::text("The Google Drive connection could not be completed.");
    if (action == Action::Open && reply.value("registrationUnavailable").toBool()) {
      setUpApp(owner, onOpen);
      return;
    }
    const bool missing = opening && reply.value("missingTools").toBool();
    QWidget *messageOwner = owner;
    if (form) {
      if (signedIn()) form->accept(); // Consent succeeded, so another open can retry the mount.
      else if (!missing) { form->showError(FusionI18n::text(error)); return; }
      else messageOwner = form;
    }
    QMessageBox box(QMessageBox::Warning, title, FusionI18n::text(error), QMessageBox::Close, messageOwner);
    box.setTextFormat(Qt::PlainText);
    auto *install = missing ? box.addButton(FusionI18n::text("Install Drive support…"), QMessageBox::AcceptRole) : nullptr;
    auto *web = opening ? box.addButton(FusionI18n::text("Open Drive on the web"), QMessageBox::ActionRole) : nullptr;
    box.exec();
    if (owner && install && box.clickedButton() == install && (!personal || form)) act(owner, Action::Install, onOpen, form);
    if (owner && web && box.clickedButton() == web) openWebsite(owner);
  };
  connect(job, &QProcess::finished, this, finish);
  connect(job, &QProcess::errorOccurred, this, [finish](QProcess::ProcessError error) {
    if (error == QProcess::FailedToStart) finish();
  });
  QString command;
  switch (action) {
    case Action::Connect:
      command = "connect";
      connect(job, &QProcess::started, job, [job, form] {
        if (form) job->write(QJsonDocument(form->credentials()).toJson(QJsonDocument::Compact));
        job->closeWriteChannel();
      });
      break;
    case Action::Open: command = "open"; break;
    case Action::Logout: command = "logout"; break;
    case Action::Install: command = "install"; break;
  }
  job->start("/usr/bin/python3", {Fusion::root() + "/file_manager/google_drive.py", command});
  dialog->show();
}
