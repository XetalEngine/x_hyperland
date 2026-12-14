#include "google_drive_setup.h"
#include "core.h"
#include "../language/translation.hpp"
#include "../network_help/guide.h"
#include <QUrlQuery>
#include <QtWidgets>

namespace {
bool validId(const QString &id) {
  static const QRegularExpression format(QStringLiteral("^[A-Za-z0-9_-]+\\.apps\\.googleusercontent\\.com$"));
  return id.size() <= 512 && format.match(id.trimmed()).hasMatch();
}
bool validSecret(const QString &secret) {
  static const QRegularExpression format(QStringLiteral("^[!-~]{1,1024}$"));
  return format.match(secret.trimmed()).hasMatch();
}
}

GoogleDriveSetup::GoogleDriveSetup(QWidget *parent) : QDialog(parent) {
  using FusionI18n::text;
  setObjectName("googleDriveSetup");
  setWindowTitle(text("Set up My Google Drive"));
  setWindowIcon(QIcon::fromTheme("google-drive"));
  setAttribute(Qt::WA_DeleteOnClose);
  auto *layout = new QVBoxLayout(this);
  layout->setContentsMargins(16, 12, 16, 14);
  layout->setSpacing(12);

  auto *registration = new QWidget;
  auto *steps = new QVBoxLayout(registration);
  steps->setContentsMargins(0, 0, 0, 0);
  steps->setSpacing(layout->spacing());
  steps->setSizeConstraint(QLayout::SetMinAndMaxSize);
  auto *scroll = new QScrollArea;
  scroll->setObjectName("googleDriveRegistrationScroll");
  scroll->setFrameShape(QFrame::NoFrame);
  scroll->setWidgetResizable(true);
  scroll->setWidget(registration);
  registration->setAutoFillBackground(false);
  scroll->viewport()->setAutoFillBackground(false);
  layout->addWidget(scroll, 1);

  auto *create = new QGroupBox(text("1. Enable the Google Drive API"));
  auto *cloud = new QVBoxLayout(create);
  auto *start = new QHBoxLayout;
  auto *console = new QPushButton(QIcon::fromTheme("internet-web-browser"), text("Open Google Drive API…"));
  console->setObjectName("googleDriveCloudConsole");
  console->setAutoDefault(false);
  auto *help = new QPushButton(QIcon::fromTheme("help-browser"), text("Illustrated setup guide…"));
  help->setObjectName("googleDriveSetupGuide");
  help->setAutoDefault(false);
  start->addWidget(console);
  start->addWidget(help);
  start->addStretch();
  cloud->addLayout(start);
  auto *enable = new QLabel(text("Choose or create a Google Cloud project and click Enable. Use the same project for the next step."));
  enable->setWordWrap(true);
  cloud->addWidget(enable);
  connect(console, &QPushButton::clicked, this, [this] { openCloudPage("/apis/library/drive.googleapis.com"); });
  connect(help, &QPushButton::clicked, this, [this] { FusionNetworkHelp::open(this, Fusion::root(), "google-drive", projectId); });
  steps->addWidget(create);

  auto *configure = new QGroupBox(text("2. Set up Google Auth Platform"));
  auto *auth = new QVBoxLayout(configure);
  auto *links = new QHBoxLayout;
  auto *overview = new QPushButton(text("Open Google Auth Platform…"));
  overview->setObjectName("googleDriveAuthOverview");
  overview->setAutoDefault(false);
  auto *testers = new QPushButton(text("Add my test account…"));
  testers->setObjectName("googleDriveTestUsers");
  testers->setAutoDefault(false);
  links->addWidget(overview);
  links->addWidget(testers);
  links->addStretch();
  auth->addLayout(links);
  connect(overview, &QPushButton::clicked, this, [this] { openCloudPage("/auth/overview"); });
  connect(testers, &QPushButton::clicked, this, [this] { openCloudPage("/auth/audience"); });
  auto *guide = new QLabel(text("Choose <b>External</b> for a personal account. Under <b>Audience → Test users</b>, add the email "
      "you will sign in with and click <b>Save</b>. In <a href=\"/auth/scopes\">Data Access</a>, add "
      "<code>https://www.googleapis.com/auth/drive</code>. In <a href=\"/auth/clients\">Clients</a>, create a <b>Desktop app</b>."));
  guide->setWordWrap(true);
  guide->setTextFormat(Qt::RichText);
  guide->setTextInteractionFlags(Qt::TextBrowserInteraction);
  connect(guide, &QLabel::linkActivated, this, &GoogleDriveSetup::openCloudPage);
  auth->addWidget(guide);
  steps->addWidget(configure);
  steps->addStretch();

  auto *finish = new QGroupBox(text("3. Download JSON and connect"));
  finish->setSizePolicy(QSizePolicy::Preferred, QSizePolicy::Minimum);
  auto *actions = new QVBoxLayout(finish);
  actions->setSizeConstraint(QLayout::SetMinimumSize);
  auto *download = new QLabel(text("<b>Click Download JSON before clicking OK in Google Cloud.</b><br>"
      "The full client secret is shown only once. Save the file somewhere private."));
  download->setObjectName("googleDriveDownloadNotice");
  download->setTextFormat(Qt::RichText);
  download->setWordWrap(true);
  download->setStyleSheet(QStringLiteral("QLabel#googleDriveDownloadNotice {"
      "background: palette(alternate-base); color: palette(text); border-left: 3px solid palette(highlight); padding: 6px 9px; }"));
  actions->addWidget(download);

  auto *importRow = new QHBoxLayout;
  auto *importButton = new QPushButton(QIcon::fromTheme("document-open"), text("Import JSON…"));
  importButton->setObjectName("googleDriveImportJson");
  importButton->setAutoDefault(false);
  auto *manual = new QLabel(text("Choose your saved JSON or paste the credentials below."));
  manual->setWordWrap(true);
  importRow->addWidget(importButton);
  importRow->addWidget(manual, 1);
  actions->addLayout(importRow);
  connect(importButton, &QPushButton::clicked, this, &GoogleDriveSetup::chooseJson);

  auto *fields = new QFormLayout;
  fields->setFieldGrowthPolicy(QFormLayout::AllNonFixedFieldsGrow);
  clientId = new QLineEdit;
  clientId->setObjectName("googleDriveClientId");
  clientId->setPlaceholderText("…apps.googleusercontent.com");
  clientId->setMaxLength(512);
  fields->addRow(text("Client ID"), clientId);
  clientSecret = new QLineEdit;
  clientSecret->setObjectName("googleDriveClientSecret");
  clientSecret->setEchoMode(QLineEdit::Password);
  clientSecret->setPlaceholderText(text("Client secret from your Desktop app"));
  clientSecret->setMaxLength(1024);
  fields->addRow(text("Client secret"), clientSecret);
  appName = new QLineEdit;
  appName->setObjectName("googleDriveAppName");
  appName->setPlaceholderText(text("Optional label for this connection"));
  appName->setMaxLength(120);
  fields->addRow(text("App name"), appName);
  actions->addLayout(fields);
  feedback = new QLabel;
  feedback->setObjectName("googleDriveSetupFeedback");
  feedback->setTextFormat(Qt::PlainText);
  feedback->setWordWrap(true);
  feedback->hide();
  actions->addWidget(feedback);
  auto *buttons = new QDialogButtonBox(QDialogButtonBox::Cancel);
  connectButton = buttons->addButton(text("Connect"), QDialogButtonBox::AcceptRole);
  connectButton->setObjectName("googleDriveConnect");
  connectButton->setDefault(true);
  connect(buttons, &QDialogButtonBox::rejected, this, &QDialog::reject);
  connect(connectButton, &QPushButton::clicked, this, &GoogleDriveSetup::connectRequested);
  actions->addWidget(buttons);
  layout->addWidget(finish);

  connect(clientId, &QLineEdit::textChanged, this, &GoogleDriveSetup::validate);
  connect(clientId, &QLineEdit::textEdited, this, [this] { projectId.clear(); });
  connect(clientSecret, &QLineEdit::textChanged, this, &GoogleDriveSetup::validate);
  connect(clientId, &QLineEdit::editingFinished, this, [this] {
    if (!clientId->text().trimmed().isEmpty() && !validId(clientId->text()))
      showError(FusionI18n::text("Paste the full OAuth client ID ending in .apps.googleusercontent.com."));
  });
  connect(clientSecret, &QLineEdit::editingFinished, this, [this] {
    if (!clientSecret->text().trimmed().isEmpty() && !validSecret(clientSecret->text()))
      showError(FusionI18n::text("Copy the client secret exactly as Google displays it."));
  });
  validate();
  ensurePolished();
  const auto available = screen()->availableGeometry().size() - QSize(32, 48);
  const int width = qMin(560, available.width());
  const auto margins = layout->contentsMargins();
  const int bodyWidth = width - margins.left() - margins.right();
  const int registrationHeight = qMax(registration->minimumSizeHint().height(), registration->heightForWidth(bodyWidth));
  const int height = layout->totalHeightForWidth(width) - scroll->sizeHint().height() + registrationHeight;
  resize(width, qMin(height, available.height()));
  clientId->setFocus();
}

QUrl GoogleDriveSetup::cloudUrl(const QString &path) const {
  QUrl url("https://console.cloud.google.com");
  url.setPath(path);
  if (!projectId.isEmpty()) {
    QUrlQuery query;
    query.addQueryItem("project", projectId);
    url.setQuery(query);
  }
  return url;
}
void GoogleDriveSetup::openCloudPage(const QString &path) {
  if (!QDesktopServices::openUrl(cloudUrl(path)))
    showError(FusionI18n::text("Your default browser could not open Google Cloud."));
}
void GoogleDriveSetup::chooseJson() {
  auto directory = QStandardPaths::writableLocation(QStandardPaths::DesktopLocation);
  if (!QFileInfo(directory).isDir()) directory = QStandardPaths::writableLocation(QStandardPaths::DownloadLocation);
  auto *picker = new QFileDialog(this, FusionI18n::text("Import Google Desktop app JSON"), directory, FusionI18n::text("JSON files (*.json)"));
  picker->setObjectName("googleDriveJsonPicker");
  picker->setAttribute(Qt::WA_DeleteOnClose);
  picker->setFileMode(QFileDialog::ExistingFile);
  picker->setSupportedSchemes({"file"});
  connect(picker, &QFileDialog::fileSelected, this, &GoogleDriveSetup::importJson);
  picker->open();
}
void GoogleDriveSetup::importJson(const QString &path) {
  constexpr qint64 maxBytes = 65536;
  const QFileInfo info(path);
  QFile file(path);
  if (!info.isFile() || info.size() > maxBytes || !file.open(QIODevice::ReadOnly)) {
    showError(FusionI18n::text("Choose the local Desktop app JSON downloaded from Google Cloud."));
    return;
  }
  const auto bytes = file.read(maxBytes + 1);
  const auto client = QJsonDocument::fromJson(bytes).object().value("installed").toObject();
  const auto id = client.value("client_id").toString().trimmed();
  const auto secret = client.value("client_secret").toString().trimmed();
  if (bytes.size() > maxBytes || !validId(id) || !validSecret(secret) || secret.startsWith("****")) {
    showError(FusionI18n::text("This file needs a Desktop app client ID and its full client secret. Choose the JSON saved when the secret was created."));
    return;
  }
  // Only the credentials and optional project identifier are read. Google
  // endpoints always come from Files and rclone, never from the chosen file.
  const auto project = client.value("project_id").toString();
  static const QRegularExpression validProject("^(?:[a-z][a-z0-9-]{4,28}[a-z0-9]|[0-9]{1,20})$");
  projectId = validProject.match(project).hasMatch() ? project : QString{};
  clientId->setText(id);
  clientSecret->setText(secret);
  showError(FusionI18n::text("Credentials imported. Choose Connect and use the account saved under Test users."));
  connectButton->setFocus();
}

void GoogleDriveSetup::validate() {
  showError({});
  connectButton->setEnabled(validId(clientId->text()) && validSecret(clientSecret->text()));
}
QJsonObject GoogleDriveSetup::credentials() const {
  return {{"app_name", appName->text().simplified()}, {"client_id", clientId->text().trimmed()},
          {"client_secret", clientSecret->text().trimmed()}};
}
void GoogleDriveSetup::showError(const QString &message) {
  feedback->setText(message);
  feedback->setVisible(!message.isEmpty());
}
