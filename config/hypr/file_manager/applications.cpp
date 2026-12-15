#include "../language/translation.hpp"
#include "applications.h"
#include "network_open.h"
#include "core.h"
#include <KJob>
#include <KIO/Global>
#include <KIO/JobUiDelegateFactory>
#include <KIO/ApplicationLauncherJob>
#include <KService>
#include <algorithm>

namespace {
class ApplicationJob : public KJob {
public:
  ApplicationJob(QJsonObject request, QWidget *window, const KFileItemList &items, const QString &settingsFile)
      : request(request), window(window) {
    for (const auto &value : request.value("urls").toArray()) {
      const QUrl url(value.toString());
      urls << url;
      administratorFiles |= url.scheme() == "admin";
      networkFiles |= Fusion::NetworkOpenOptions::isNetworkFile(url);
    }
    if (networkFiles) {
      options = Fusion::NetworkOpenOptions::read(Fusion::Preferences(settingsFile).settings);
      for (const auto &item : items)
        sizes.insert(item.url(), item.entry().numberValue(KIO::UDSEntry::UDS_SIZE, -1));
    }
    if (administratorFiles || networkFiles) this->request["prepare_only"] = true;
    setUiDelegate(KIO::createDefaultJobUiDelegate(KJobUiDelegate::AutoHandlingDisabled, window));
    connect(&process, &QProcess::errorOccurred, this, [this](QProcess::ProcessError error) {
      if (error == QProcess::FailedToStart) finish(process.errorString());
    });
    connect(&process, &QProcess::finished, this, [this](int code, QProcess::ExitStatus exit) {
      const auto result = QJsonDocument::fromJson(process.readAllStandardOutput()).object();
      if (code != 0 || exit != QProcess::NormalExit || !result.value("ok").toBool()) {
        finish(result.value("error").toString("The application could not be started."));
      } else if (this->request.value("prepare_only").toBool()) prepare(result);
      else finish({});
    });
    QTimer::singleShot(0, this, [this] { start(); });
  }
  void start() override {
    process.start("python3", {Fusion::root() + "/file_manager/applications.py", "launch"});
    process.write(QJsonDocument(request).toJson(QJsonDocument::Compact));
    process.closeWriteChannel();
  }
private:
  QProcess process;
  QJsonObject request;
  QPointer<QWidget> window;
  QList<QUrl> urls;
  QHash<QUrl, qint64> sizes;
  Fusion::NetworkOpenOptions options;
  Fusion::NetworkOpenJob *download = nullptr;
  bool administratorFiles = false, networkFiles = false;
  bool done = false;

  void prepare(const QJsonObject &app) {
    if (!networkFiles) { launchAuthenticated(app); return; }
    const bool acceptsUrls = app.value("supports_uris").toBool();
    download = new Fusion::NetworkOpenJob(urls, sizes, options, acceptsUrls, window, this);
    download->setAutoDelete(false);
    setProperty("fusionTransfer", true);
    connect(download, &KJob::result, this, [this, app](KJob *job) {
      if (job->error()) {
        if (job->error() == KJob::KilledJobError || job->error() == KIO::ERR_USER_CANCELED)
          finish({}, KIO::ERR_USER_CANCELED);
        else finish(job->errorString());
        return;
      }
      urls = download->urls();
      if (administratorFiles) { launchAuthenticated(app); return; }
      QJsonArray resolved;
      for (const auto &url : std::as_const(urls)) resolved.append(url.toString(QUrl::FullyEncoded));
      request["urls"] = resolved;
      request["prepare_only"] = false;
      request["remember"] = false;
      request["desktop_file"] = app.value("desktop_file");
      start();
    });
    download->start();
  }
  void launchAuthenticated(const QJsonObject &result) {
    const auto desktop = result.value("desktop_file").toString();
    KService::Ptr service;
    if (!desktop.isEmpty()) service = KService::Ptr(new KService(desktop));
    else {
      service = KService::Ptr(new KService(result.value("name").toString(),
          result.value("command").toString(), "application-x-executable"));
      service->setTerminal(request.value("terminal").toBool());
    }
    if (!service->isValid()) { finish("The chosen application is unavailable. Choose Open with… and try again."); return; }
    auto *job = new KIO::ApplicationLauncherJob(service, this);
    job->setUrls(urls);
    job->setUiDelegate(KIO::createDefaultJobUiDelegate(KJobUiDelegate::AutoHandlingDisabled, window));
    connect(job, &KJob::result, this, [this](KJob *result) {
      if (result->error() == KIO::ERR_USER_CANCELED) finish({}, result->error());
      else finish(result->error() ? result->errorString() : QString());
    });
    job->start();
  }
  void finish(const QString &error, int code = 0) {
    if (done) return;
    done = true;
    if (code || !error.isEmpty()) { setError(code ? code : KIO::ERR_WORKER_DEFINED); setErrorText(error); }
    if (download) download->finishOpening(!this->error());
    emitResult();
  }
};
}

Fusion::ApplicationDialog::ApplicationDialog(const KFileItemList &items, QWidget *parent) : QDialog(parent) {
  setObjectName("applicationChooser");
  setWindowTitle(FusionI18n::text("Open with"));
  resize(620, 650);
  auto *layout = new QVBoxLayout(this);
  layout->setContentsMargins(24, 22, 24, 20);
  layout->setSpacing(12);
  auto *title = new QLabel(FusionI18n::text("Choose an application"));
  title->setObjectName("settingsHeading");
  layout->addWidget(title);
  auto *description = new QLabel(items.size() == 1 ? "Open “" + items.first().name() + "” with:" : QString("Open %1 selected files with:").arg(items.size()));
  description->setWordWrap(true);
  description->setTextFormat(Qt::PlainText);
  layout->addWidget(description);
  search = new QLineEdit;
  search->setObjectName("applicationSearch");
  search->setPlaceholderText(FusionI18n::text("Search installed applications…"));
  search->setClearButtonEnabled(true);
  layout->addWidget(search);
  apps = new QListWidget;
  apps->setObjectName("applicationList");
  apps->setIconSize({32, 32});
  apps->setSpacing(3);
  layout->addWidget(apps, 1);
  status = new QLabel(FusionI18n::text("Loading installed applications…"));
  status->setObjectName("muted");
  status->setWordWrap(true);
  layout->addWidget(status);
  auto *customLabel = new QLabel(FusionI18n::text("Or choose a program / enter a command"));
  layout->addWidget(customLabel);
  auto *customRow = new QHBoxLayout;
  command = new QLineEdit;
  command->setObjectName("applicationCommand");
  command->setPlaceholderText(FusionI18n::text("Program and arguments…"));
  customRow->addWidget(command, 1);
  auto *browse = new QPushButton(FusionI18n::text("Browse…"));
  customRow->addWidget(browse);
  layout->addLayout(customRow);
  terminal = new QCheckBox(FusionI18n::text("Run custom command in a terminal"));
  layout->addWidget(terminal);
  mime = items.isEmpty() ? QString() : items.first().mimetype();
  for (const auto &item : items) if (item.mimetype() != mime) mime.clear();
  remember = new QCheckBox(FusionI18n::text("Use as the default for this file type"));
  remember->setObjectName("rememberApplication");
  remember->setEnabled(false);
  if (mime.isEmpty()) remember->setToolTip(FusionI18n::text("Select files of the same type to save a default."));
  else remember->setText("Use as the default for " + QMimeDatabase().mimeTypeForName(mime).comment() + " files");
  layout->addWidget(remember);
  auto *buttons = new QDialogButtonBox(QDialogButtonBox::Open | QDialogButtonBox::Cancel);
  open = buttons->button(QDialogButtonBox::Open);
  open->setObjectName("openApplication");
  open->setEnabled(false);
  layout->addWidget(buttons);
  connect(buttons, &QDialogButtonBox::accepted, this, &QDialog::accept);
  connect(buttons, &QDialogButtonBox::rejected, this, &QDialog::reject);
  connect(search, &QLineEdit::textChanged, this, &ApplicationDialog::filter);
  connect(command, &QLineEdit::textChanged, this, [this] { updateChoice(); });
  connect(apps, &QListWidget::currentItemChanged, this, [this] { updateChoice(); });
  connect(apps, &QListWidget::itemDoubleClicked, this, [this] { command->clear(); if (open->isEnabled()) accept(); });
  connect(browse, &QPushButton::clicked, this, [this] {
    const auto path = QFileDialog::getOpenFileName(this, FusionI18n::text("Choose a program"), "/usr/bin");
    if (!path.isEmpty()) { auto quoted = path; quoted.replace('\\', "\\\\").replace('"', "\\\"").replace('`', "\\`").replace('$', "\\$"); command->setText('"' + quoted + '"'); }
  });
  connect(&loader, &QProcess::errorOccurred, this, [this](QProcess::ProcessError error) {
    if (error == QProcess::FailedToStart) status->setText("Application discovery could not start: " + loader.errorString());
  });
  connect(&loader, &QProcess::finished, this, [this](int code) {
    const auto data = QJsonDocument::fromJson(loader.readAllStandardOutput()).object();
    if (code || !data.contains("apps")) { status->setText(data.value("error").toString("Could not read installed applications.")); return; }
    entries = data.value("apps").toArray();
    revision = data.value("revision").toString();
    remember->setEnabled(!mime.isEmpty() && !revision.isEmpty());
    filter();
  });
  QJsonArray mimes;
  for (const auto &item : items) if (!mimes.contains(item.mimetype())) mimes.append(item.mimetype());
  loader.start("python3", {Fusion::root() + "/file_manager/applications.py", "choices"});
  loader.write(QJsonDocument(QJsonObject{{"mimes", mimes}}).toJson(QJsonDocument::Compact));
  loader.closeWriteChannel();
  search->setFocus();
}
void Fusion::ApplicationDialog::filter() {
  const auto selected = apps->currentItem() ? apps->currentItem()->data(Qt::UserRole).toString() : QString();
  apps->clear();
  for (const auto &value : entries) {
    const auto entry = value.toObject();
    const auto haystack = entry.value("name").toString() + ' ' + entry.value("description").toString() + ' ' + entry.value("executable").toString() + ' ' + entry.value("id").toString();
    if (!haystack.contains(search->text().trimmed(), Qt::CaseInsensitive)) continue;
    auto label = entry.value("name").toString();
    if (entry.value("preferred").toBool()) label += "  ·  Default";
    else if (entry.value("recommended").toBool()) label += "  ·  Recommended";
    auto *item = new QListWidgetItem(Fusion::icon(entry.value("icon").toString(), "application-x-executable"), label, apps);
    item->setData(Qt::UserRole, entry.value("id").toString());
    item->setToolTip(entry.value("description").toString());
    item->setSizeHint({0, 46});
    if (entry.value("id").toString() == selected) apps->setCurrentItem(item);
  }
  if (!apps->currentItem() && apps->count()) apps->setCurrentRow(0);
  status->setText(apps->count() ? QString("%1 installed applications · defaults and recommendations first").arg(apps->count()) : "No matching apps. Choose a program below or try another search.");
  updateChoice();
}
void Fusion::ApplicationDialog::updateChoice() {
  open->setEnabled(!command->text().trimmed().isEmpty() || apps->currentItem());
  terminal->setEnabled(!command->text().trimmed().isEmpty());
}
QJsonObject Fusion::ApplicationDialog::request() const {
  QJsonObject result{{"mime", mime}, {"revision", revision}, {"remember", remember->isEnabled() && remember->isChecked()}};
  if (!command->text().trimmed().isEmpty()) { result["command"] = command->text().trimmed(); result["terminal"] = terminal->isChecked(); }
  else if (apps->currentItem()) result["app"] = apps->currentItem()->data(Qt::UserRole).toString();
  return result;
}
bool Fusion::canEditText(const KFileItemList &items) {
  const QMimeDatabase database;
  return !items.isEmpty() && std::all_of(items.cbegin(), items.cend(), [&](const KFileItem &item) {
    if (!item.isFile() || item.url().scheme() == "trash") return false;
    auto mime = database.mimeTypeForName(item.mimetype());
    if (!mime.isValid() || mime.isDefault() || mime.name() == "application/x-zerosize")
      mime = database.mimeTypeForFile(item.name(), QMimeDatabase::MatchExtension);
    if (mime.isDefault()) {
      // Some shared-mime-info versions have no entries for these source formats.
      static const QSet<QString> sourceSuffixes{"jsx", "tsx", "vue", "svelte", "astro", "mts", "cts", "jsonc", "conf", "env"};
      return sourceSuffixes.contains(QFileInfo(item.name()).suffix().toLower());
    }
    const auto name = mime.name();
    if (name.startsWith("image/") || name.startsWith("audio/") || name.startsWith("video/")) return false;
    return name.startsWith("text/") || mime.inherits("text/plain") || mime.inherits("application/json") ||
           mime.inherits("application/xml") || name.endsWith("+json") || name.endsWith("+xml");
  });
}

KJob *Fusion::editTextFiles(const KFileItemList &items, QWidget *parent, const QString &settingsFile) {
  if (!canEditText(items)) return nullptr;
  QJsonArray urls;
  for (const auto &item : items) urls.append(item.url().toString(QUrl::FullyEncoded));
  // The Text editor role is selected by its primary type, even when HTML opens in a browser.
  return launchApplication({{"mime", "text/plain"}, {"urls", urls}}, parent, items, settingsFile);
}

KJob *Fusion::launchApplication(QJsonObject request, QWidget *parent, const KFileItemList &items, const QString &settingsFile) {
  return new ApplicationJob(request, parent, items, settingsFile);
}
