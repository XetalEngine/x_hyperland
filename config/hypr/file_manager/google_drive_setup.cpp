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
  columns = new QBoxLayout(QBoxLayout::LeftToRight, registration);
  columns->setContentsMargins(0, 0, 0, 0);
  columns->setSpacing(16);
  columns->setSizeConstraint(QLayout::SetMinAndMaxSize);
  auto *preparation = new QWidget;
  preparation->setObjectName("googleDrivePreparation");
  auto *steps = new QVBoxLayout(preparation);
  steps->setContentsMargins(0, 0, 0, 0);
  steps->setSpacing(layout->spacing());
  columns->addWidget(preparation, 1);
  auto *scroll = new QScrollArea;
  scroll->setObjectName("googleDriveRegistrationScroll");
  scroll->setFrameShape(QFrame::NoFrame);
  scroll->setWidgetResizable(true);
  scroll->setWidget(registration);
  registration->setAutoFillBackground(false);
  scroll->viewport()->setAutoFillBackground(false);
  layout->addWidget(scroll, 1);

  // Read steps 1–3 down the left column, then step 4 down the right.
  // Narrow windows stack the columns; scrolling is only a space fallback.
  auto explain = [](const QString &message, QVBoxLayout *section) {
    auto *label = new QLabel(message);
    label->setWordWrap(true);
    label->setTextFormat(Qt::RichText);
    label->setTextInteractionFlags(Qt::TextBrowserInteraction);
    section->addWidget(label);
    return label;
  };
  auto pictures = [this](QVBoxLayout *section, const QString &anchor) {
    auto *link = new QLabel(FusionI18n::text("<a href=\"pictures\">Show pictures for this step →</a>"));
    link->setObjectName("googleDrivePictures_" + anchor);
    link->setTextInteractionFlags(Qt::TextBrowserInteraction);
    link->setWordWrap(true);
    connect(link, &QLabel::linkActivated, this, [this, anchor] {
      FusionNetworkHelp::open(this, Fusion::root(), "google-drive", projectId, anchor);
    });
    section->addWidget(link);
  };
  auto cloudButton = [this](const QString &label, const QString &name, const QString &path, QVBoxLayout *section) {
    auto *button = new QPushButton(label);
    button->setObjectName(name);
    button->setAutoDefault(false);
    section->addWidget(button, 0, Qt::AlignLeft);
    connect(button, &QPushButton::clicked, this, [this, path] { openCloudPage(path); });
  };

  auto *existing = new QPushButton(text("Already have your JSON? Import it…"));
  existing->setObjectName("googleDriveQuickImport");
  existing->setAutoDefault(false);
  layout->insertWidget(0, existing, 0, Qt::AlignLeft);
  connect(existing, &QPushButton::clicked, this, &GoogleDriveSetup::chooseJson);

  auto *create = new QGroupBox(text("1. Enable the Google Drive API"));
  auto *cloud = new QVBoxLayout(create);
  auto *console = new QPushButton(QIcon::fromTheme("internet-web-browser"), text("Open Google Drive API…"));
  console->setObjectName("googleDriveCloudConsole");
  console->setAutoDefault(false);
  auto *help = new QPushButton(QIcon::fromTheme("help-browser"), text("Illustrated setup guide…"));
  help->setObjectName("googleDriveSetupGuide");
  help->setAutoDefault(false);
  cloud->addWidget(console, 0, Qt::AlignLeft);
  auto *enable = new QLabel(text("Choose or create a Google Cloud project, then click Enable. If you see Manage or API enabled, you are ready. Use this same project for every step below."));
  enable->setWordWrap(true);
  cloud->addWidget(enable);
  cloud->addWidget(help, 0, Qt::AlignLeft);
  connect(console, &QPushButton::clicked, this, [this] { openCloudPage("/apis/library/drive.googleapis.com"); });
  connect(help, &QPushButton::clicked, this, [this] { FusionNetworkHelp::open(this, Fusion::root(), "google-drive", projectId); });
  steps->addWidget(create);

  auto *configure = new QGroupBox(text("2. Set up Google Auth Platform"));
  auto *auth = new QVBoxLayout(configure);
  cloudButton(text("Open Google Auth Platform…"), "googleDriveAuthOverview", "/auth/overview", auth);
  explain(text("Click <b>Get started</b> if asked. Enter an <b>App name</b> (for example, My Fusion Drive) and your "
      "<b>User support email</b>. Click <b>Next</b>, choose <b>External</b>, then <b>Next</b>. "
      "Enter your <b>Contact email</b> and click <b>Next</b>. Review the policy, accept if you agree, then <b>Continue → Create</b>."), auth);
  explain(text("If Branding already shows your app name and email, continue to step 3."), auth);
  pictures(auth, "platform");
  steps->addWidget(configure);

  auto *account = new QGroupBox(text("3. Add my test account"));
  account->setObjectName("googleDriveTestAccountStep");
  auto *testAccount = new QVBoxLayout(account);
  cloudButton(text("Add my test account…"), "googleDriveTestUsers", "/auth/audience", testAccount);
  explain(text("Under <b>Audience → Test users</b>, click <b>+ Add users</b>. Enter the Google account email "
      "you will use for Drive, then click <b>Save</b>. Check that your email now appears in the Test users list."), testAccount);
  explain(text("The pictures use <b>mygoogleaccount@gmail.com</b> as an example. Enter your own email."), testAccount);
  pictures(testAccount, "test-users");
  steps->addWidget(account);

  auto *finish = new QGroupBox(text("4. Download JSON and connect"));
  finish->setObjectName("googleDriveFinishStep");
  finish->setSizePolicy(QSizePolicy::Preferred, QSizePolicy::Minimum);
  auto *actions = new QVBoxLayout(finish);
  actions->setSizeConstraint(QLayout::SetMinimumSize);
  explain(text("<b>A. Allow access to your Drive</b>"), actions);
  cloudButton(text("Open Data Access…"), "googleDriveDataAccess", "/auth/scopes", actions);
  explain(text("Click <b>Add or remove scopes</b>. Scroll to <b>Manually add scopes</b> and paste this entire line:"), actions);
  auto *scope = new QLabel(QStringLiteral("https://www.googleapis.com/auth/drive"));
  scope->setObjectName("googleDriveScope");
  scope->setTextInteractionFlags(Qt::TextSelectableByMouse | Qt::TextSelectableByKeyboard);
  scope->setWordWrap(true);
  auto *permission = new QHBoxLayout;
  permission->addWidget(scope, 1);
  auto *copyScope = new QPushButton(text("Copy Drive permission"));
  copyScope->setObjectName("googleDriveCopyScope");
  copyScope->setAutoDefault(false);
  permission->addWidget(copyScope);
  actions->addLayout(permission);
  connect(copyScope, &QPushButton::clicked, this, [scope, copyScope] {
    QApplication::clipboard()->setText(scope->text());
    copyScope->setText(FusionI18n::text("Copied! Paste it in Google Cloud"));
  });
  explain(text("Click <b>Add to table</b>, check that the Drive row is selected, then click <b>Update</b>. "
      "Back on Data Access, click <b>Save</b>. Both buttons matter: <b>Update → Save</b>."), actions);
  explain(text("This permission lets Fusion Files browse, upload, edit, share and delete files in your Drive."), actions);
  pictures(actions, "data-access");

  explain(text("<b>B. Create your Desktop app</b>"), actions);
  cloudButton(text("Open Clients…"), "googleDriveClients", "/auth/clients", actions);
  explain(text("Click <b>+ Create client</b>. Set <b>Application type</b> to <b>Desktop app</b>. "
      "Name it <b>Fusion Files Desktop</b> (or keep the suggested name). "
      "Leave the AI-powered agent option unchecked, then click <b>Create</b>."), actions);
  pictures(actions, "desktop-client");

  explain(text("<b>C. Download, import and sign in</b>"), actions);
  auto *download = new QLabel(text("<b>Click Download JSON before clicking OK in Google Cloud.</b><br>"
      "The full client secret is shown only once. Save the file somewhere private."));
  download->setObjectName("googleDriveDownloadNotice");
  download->setTextFormat(Qt::RichText);
  download->setWordWrap(true);
  download->setStyleSheet(QStringLiteral("QLabel#googleDriveDownloadNotice {"
      "background: palette(alternate-base); color: palette(text); border-left: 3px solid palette(highlight); padding: 6px 9px; }"));
  actions->addWidget(download);
  pictures(actions, "download-json");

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
  explain(text("After importing, click <b>Connect</b> below. In your browser, choose the account you added in step 3 "
      "and approve Drive access. Return to Fusion Files to open your folders."), actions);
  columns->addWidget(finish, 1, Qt::AlignTop);
  feedback = new QLabel;
  feedback->setObjectName("googleDriveSetupFeedback");
  feedback->setTextFormat(Qt::PlainText);
  feedback->setWordWrap(true);
  feedback->hide();
  layout->addWidget(feedback);
  auto *buttons = new QDialogButtonBox(QDialogButtonBox::Cancel);
  connectButton = buttons->addButton(text("Connect"), QDialogButtonBox::AcceptRole);
  connectButton->setObjectName("googleDriveConnect");
  connectButton->setDefault(true);
  connect(buttons, &QDialogButtonBox::rejected, this, &QDialog::reject);
  connect(connectButton, &QPushButton::clicked, this, &GoogleDriveSetup::connectRequested);
  layout->addWidget(buttons);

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
  const auto *display = parent ? parent->screen() : screen();
  const auto available = display->availableGeometry().size() - QSize(48, 64);
  resize(QSize(1200, 840).boundedTo(available));
  console->setFocus();
}

void GoogleDriveSetup::arrangeSteps(int width) {
  if (!columns || columns->count() < 2) return;
  const auto margins = layout()->contentsMargins();
  const int columnWidth = qMax(columns->itemAt(0)->minimumSize().width(), columns->itemAt(1)->minimumSize().width());
  // Reserve scrollbar space at the breakpoint so showing the fallback bar
  // cannot keep flipping the layout between one and two columns.
  const int needed = 2 * columnWidth + columns->spacing() + margins.left() + margins.right()
      + style()->pixelMetric(QStyle::PM_ScrollBarExtent);
  const bool wide = width >= needed;
  columns->setDirection(wide ? QBoxLayout::LeftToRight : QBoxLayout::TopToBottom);
  // The final step contains more controls. Give it more width to balance
  // the columns without squeezing the text or adding empty vertical space.
  columns->setStretch(0, wide ? 3 : 0);
  columns->setStretch(1, wide ? 5 : 0);
}

void GoogleDriveSetup::resizeEvent(QResizeEvent *event) {
  arrangeSteps(event->size().width());
  QDialog::resizeEvent(event);
}

void GoogleDriveSetup::showEvent(QShowEvent *event) {
  QDialog::showEvent(event);
  if (initiallyPositioned) return;
  initiallyPositioned = true;
  const auto *display = parentWidget() ? parentWidget()->screen() : screen();
  const auto available = display->availableGeometry().size() - QSize(48, 64);
  const auto margins = layout()->contentsMargins();
  const auto *scroll = findChild<QScrollArea *>("googleDriveRegistrationScroll");
  // Measure after Qt has polished the child widgets and applied the theme.
  // Earlier size hints overestimate wrapped text and leave a large footer gap.
  layout()->activate();
  const int chrome = height() - scroll->viewport()->height();
  auto preferredHeight = [&](int candidateWidth) {
    arrangeSteps(candidateWidth);
    const int bodyWidth = candidateWidth - margins.left() - margins.right();
    // A small allowance avoids rounding triggering one scrollbar, which would
    // reduce the viewport enough to trigger the other as well.
    return chrome + qMax(columns->minimumSize().height(), columns->totalHeightForWidth(bodyWidth)) + 8;
  };
  int fitWidth = qMin(width(), available.width());
  int fitHeight = preferredHeight(fitWidth);
  // Use spare width before scrolling, including with larger fonts.
  while (fitHeight > available.height() && fitWidth < available.width()) {
    fitWidth = qMin(fitWidth + 120, available.width());
    fitHeight = preferredHeight(fitWidth);
  }
  resize(fitWidth, qMin(fitHeight, available.height()));
  // Wayland delegates global placement to the compositor's matching rule.
  if (QGuiApplication::platformName().startsWith("wayland")) return;
  auto frame = frameGeometry();
  frame.moveCenter(display->availableGeometry().center());
  move(frame.topLeft());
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
  if (auto *scroll = findChild<QScrollArea *>("googleDriveRegistrationScroll"))
    scroll->ensureWidgetVisible(clientId);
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
