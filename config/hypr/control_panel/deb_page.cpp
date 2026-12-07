#include "../language/translation.hpp"
#include "deb_page.h"
#include <QtWidgets>

namespace {
bool webUrl(const QUrl &url) {
  return url.isValid() && (url.scheme() == "https" || url.scheme() == "http") &&
         !url.host().isEmpty() && url.userInfo().isEmpty();
}

QLabel *label(const QString &text, const char *name, QWidget *parent) {
  auto *result = new QLabel(FusionI18n::text(text), parent);
  result->setObjectName(name);
  result->setTextFormat(Qt::PlainText);
  result->setWordWrap(true);
  return result;
}

class AppCard final : public QPushButton {
  QJsonObject app;
  QString fallback;
  bool tested;
  bool launchTested;
  bool suggestion;

public:
  AppCard(const QJsonObject &data, const QString &root, QWidget *parent)
      : QPushButton(parent), app(data),
        fallback(root + "/control_panel/assets/deb/" + data["icon"].toString() + ".svg"),
        tested(data["status"] == "tested" &&
               QDate::fromString(data["tested_on"].toString(), Qt::ISODate).isValid()),
        launchTested(data["status"] == "launch_tested" &&
               QDate::fromString(data["tested_on"].toString(), Qt::ISODate).isValid()),
        suggestion(data["id"] == "suggest") {
    setObjectName("debApp_" + data["id"].toString());
    setText(suggestion ? FusionI18n::text("Your .deb app") : data["name"].toString());
    setProperty("tested", tested);
    setProperty("launchTested", launchTested);
    setProperty("downloadUrl", data["url"].toString());
    setProperty("testedOn", data["tested_on"].toString());
    const auto note = FusionI18n::text(data["note"].toString());
    setAccessibleName(tested ? FusionI18n::text("%1: tested working, %2").arg(text(), testDate())
                    : launchTested ? FusionI18n::text("%1: launch tested, %2").arg(text(), testDate())
                    : suggestion ? FusionI18n::text("%1: share a test result").arg(text()) : FusionI18n::text("%1: untested").arg(text()));
    setAccessibleDescription(note + ". " + data["url"].toString());
    setToolTip(suggestion ? FusionI18n::text("Tell Xetal about an application you tried.")
                         : accessibleName() + "\n" + note + "\n" +
                           FusionI18n::text("Open the official download page: %1").arg(data["url"].toString()));
    setCursor(Qt::PointingHandCursor);
    setMinimumWidth(220);
    setMinimumHeight(222);
    setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
  }
  QString testDate() const {
    return QLocale().toString(QDate::fromString(app["tested_on"].toString(), Qt::ISODate),
                              FusionI18n::text("MMM d, yyyy"));
  }
  void paintEvent(QPaintEvent *) override {
    QPainter p(this);
    p.setRenderHint(QPainter::Antialiasing);
    // Button styles can replace Base with a gradient brush whose color() is
    // black. Cards paint their own surface, so use the desktop's solid palette.
    const auto pal = qApp->palette();
    const bool active = underMouse() || hasFocus() || isDown();
    const auto corner = qApp->property("xetalPanelCardRadius");
    const int radius = corner.isValid() ? corner.toInt() : 12;
    p.setBrush(pal.color(active ? QPalette::AlternateBase : QPalette::Base));
    p.setPen(QPen(pal.color(active ? QPalette::Link : QPalette::Midlight), hasFocus() ? 2 : 1));
    p.drawRoundedRect(QRectF(rect()).adjusted(1, 1, -1, -1), radius, radius);
    auto f = font();
    f.setPointSizeF(qMax(8., font().pointSizeF() - 1));
    f.setBold(true);
    p.setFont(f);
    const auto status = FusionI18n::text(tested ? "Tested working" : launchTested ? "Launch tested" : suggestion ? "Not listed?" : "Untested");
    const int pillWidth = p.fontMetrics().horizontalAdvance(status) + 20;
    p.setPen(Qt::NoPen);
    p.setBrush(pal.color(tested || launchTested ? QPalette::Highlight : QPalette::AlternateBase));
    p.drawRoundedRect(QRectF(16, 14, pillWidth, 25), 6, 6);
    p.setPen(pal.color(tested || launchTested ? QPalette::HighlightedText : QPalette::Text));
    p.drawText(QRect(16, 14, pillWidth, 25), Qt::AlignCenter, status);
    const auto icon = QIcon::fromTheme(app["icon"].toString(),
        QFile::exists(fallback) ? QIcon(fallback) : style()->standardIcon(QStyle::SP_FileIcon));
    icon.paint(&p, QRect(18, 53, 54, 54));
    f = font(); f.setBold(true); f.setPointSizeF(font().pointSizeF() + 1);
    p.setFont(f); p.setPen(pal.color(QPalette::Text));
    p.drawText(QRect(18, 117, width() - 36, 25), Qt::AlignVCenter,
               p.fontMetrics().elidedText(text(), Qt::ElideRight, width() - 36));
    f = font(); p.setFont(f); p.setPen(pal.color(QPalette::PlaceholderText));
    p.drawText(QRect(18, 148, width() - 36, 22), Qt::AlignVCenter,
               tested || launchTested ? testDate() : FusionI18n::text(suggestion ? "Help grow this list" : "No report yet"));
    p.setPen(pal.color(QPalette::Link));
    p.drawText(QRect(18, height() - 37, width() - 36, 22), Qt::AlignVCenter,
               FusionI18n::text(suggestion ? "Share a test result  →" : "Official download  ↗"));
  }
};
} // namespace

DebInstallerPage::DebInstallerPage(const QString &profileRoot, QPushButton *install,
                                 QWidget *parent)
    : QWidget(parent), root(profileRoot), installButton(install) {
  setObjectName("debInstallTab");
  auto *outer = new QVBoxLayout(this);
  outer->setContentsMargins(0, 0, 0, 0);
  auto *scroll = new QScrollArea(this);
  scroll->setObjectName("debScroll");
  scroll->setFrameShape(QFrame::NoFrame);
  scroll->setWidgetResizable(true);
  auto *body = new QWidget(scroll);
  auto *layout = new QVBoxLayout(body);
  layout->setContentsMargins(4, 4, 12, 12);
  layout->setSpacing(12);
  scroll->setWidget(body);
  outer->addWidget(scroll);

  auto *hero = new QFrame(body);
  hero->setObjectName("debHero");
  auto *intro = new QVBoxLayout(hero);
  intro->setContentsMargins(18, 14, 18, 14);
  intro->setSpacing(8);
  auto *heading = new QHBoxLayout;
  heading->addWidget(label("Install .deb apps", "debTitle", hero), 1);
  auto *badge = label("Experimental", "debExperimental", hero);
  badge->setWordWrap(false);
  heading->addWidget(badge);
  intro->addLayout(heading);
  intro->addWidget(label("Choose a .deb to install an app, or a newer version to update it.", "debDescription", hero));
  layout->addWidget(hero);

  packageRow = new QWidget(body);
  packageRow->setObjectName("selectedDebPackageRow");
  auto *packageLayout = new QHBoxLayout(packageRow);
  packageLayout->setContentsMargins(0, 0, 0, 0);
  selectedPackage = new QLabel(packageRow);
  selectedPackage->setObjectName("selectedDebPackage");
  selectedPackage->setTextFormat(Qt::PlainText);
  selectedPackage->setWordWrap(true);
  packageLayout->addWidget(selectedPackage, 1);
  auto *chooseAnother = new QPushButton(FusionI18n::text("Choose another…"), packageRow);
  chooseAnother->setObjectName("chooseAnotherDebPackage");
  packageLayout->addWidget(chooseAnother);
  connect(chooseAnother, &QPushButton::clicked, this, [this] {
    installButton->setProperty("debSelectedFile", QVariant());
    packageRow->hide();
    installButton->click();
  });
  layout->addWidget(packageRow);
  packageRow->hide();

  auto *actions = new QHBoxLayout;
  install->setText(FusionI18n::text("Install or update from .deb…"));
  install->setProperty("debPrimary", true);
  install->setEnabled(true);
  install->setToolTip(FusionI18n::text("Choose a new or newer .deb, check dependencies, and review the installation or upgrade in a terminal."));
  install->setIcon(QIcon::fromTheme("application-x-deb"));
  actions->addWidget(install);
  install->show();
  auto *check = new QPushButton(FusionI18n::text("Check dependencies only…"), body);
  check->setObjectName("checkDebButton");
  check->setToolTip(FusionI18n::text("Inspect the .deb and existing package databases without installing anything."));
  actions->addWidget(check);
  actions->addStretch();
  connect(check, &QPushButton::clicked, this, [install] {
    install->setProperty("debCheckOnly", true);
    install->click();
    install->setProperty("debCheckOnly", false);
  });
  layout->addLayout(actions);
  auto *hint = label("Review installation in the terminal. Updates use a newer .deb you download.", "debMuted", body);
  hint->setToolTip(FusionI18n::text("Dependencies are checked before conversion and installation with pacman. "
                   "Missing dependencies stop installation; some apps need extra compatibility work."));
  layout->addWidget(hint);

  QFile source(root + "/control_panel/deb_apps.json");
  const bool loaded = source.open(QIODevice::ReadOnly);
  const auto catalog = loaded ? QJsonDocument::fromJson(source.readAll()).object() : QJsonObject();
  contacts = catalog["feedback"].toObject();
  auto *catalogTitle = new QHBoxLayout;
  catalogTitle->addWidget(label("App compatibility", "debCatalogTitle", body), 1);
  auto *count = label("", "debMuted", body);
  count->setWordWrap(false);
  catalogTitle->addWidget(count);
  layout->addLayout(catalogTitle);
  auto *catalogHint = label("Choose an app for its official download. Results apply to the versions tested.", "debMuted", body);
  catalogHint->setToolTip(FusionI18n::text("Tested working: a reported result. Launch tested: automated install, startup and removal; "
                          "app features are not checked. Untested: no result yet."));
  layout->addWidget(catalogHint);
  selectedApp = label({}, "softwareDebSelection", body);
  selectedApp->hide();
  layout->addWidget(selectedApp);
  appGrid = new QWidget(body);
  appGrid->setObjectName("debAppGrid");
  appGrid->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
  grid = new QGridLayout(appGrid);
  grid->setAlignment(Qt::AlignTop);
  grid->setContentsMargins(0, 0, 0, 0);
  grid->setSpacing(12);
  int tested = 0;
  int launchTested = 0;
  for (const auto &value : catalog["apps"].toArray()) {
    const auto data = value.toObject();
    const QUrl url(data["url"].toString(), QUrl::StrictMode);
    if (data["id"].toString().isEmpty() || data["name"].toString().isEmpty() || !webUrl(url)) continue;
    auto *card = new AppCard(data, root, appGrid);
    if (card->property("tested").toBool()) ++tested;
    if (card->property("launchTested").toBool()) ++launchTested;
    connect(card, &QPushButton::clicked, this, [this, url] {
      if (!QDesktopServices::openUrl(url))
        QMessageBox::warning(this, FusionI18n::text("Could not open the browser"), FusionI18n::text("Open this download page in your browser:\n%1").arg(url.toString()));
    });
    cards.append(card);
  }
  count->setText(FusionI18n::text("%1 reported working  ·  %2 launch tested  ·  %3 untested")
                    .arg(tested).arg(launchTested).arg(cards.size() - tested - launchTested));
  if (cards.isEmpty())
    layout->addWidget(label("The app catalog could not be loaded. You can still choose a .deb file above.", "debMuted", body));
  auto *suggest = new AppCard({{"id", "suggest"}, {"name", "Your .deb app"},
                               {"icon", "list-add"}, {"note", "Share a working app or a failure with Xetal"}}, root, appGrid);
  cards.append(suggest);
  connect(suggest, &QPushButton::clicked, this, &DebInstallerPage::feedback);
  appViewport = scroll->viewport();
  appViewport->installEventFilter(this);
  appGrid->installEventFilter(this);
  arrangeCards();
  layout->addWidget(appGrid);

  auto *feedbackBox = new QFrame(body);
  feedbackBox->setObjectName("debFeedbackBox");
  auto *feedbackRow = new QHBoxLayout(feedbackBox);
  feedbackRow->setContentsMargins(18, 14, 18, 14);
  auto *copy = new QVBoxLayout;
  copy->addWidget(label("Help the next app work.", "debSectionTitle", feedbackBox));
  copy->addWidget(label("Send Xetal the app name, .deb download link and error via Echo or Discord so we can improve support.", "debMuted", feedbackBox));
  feedbackRow->addLayout(copy, 1);
  auto *report = new QPushButton(FusionI18n::text("Send feedback…"), feedbackBox);
  report->setObjectName("debFeedbackButton");
  report->setIcon(QIcon::fromTheme("mail-message-new"));
  connect(report, &QPushButton::clicked, this, &DebInstallerPage::feedback);
  feedbackRow->addWidget(report);
  layout->addWidget(feedbackBox);
  layout->addStretch();
}

void DebInstallerPage::selectApp(const QString &id) {
  for (auto *card : cards) {
    if (card->objectName() != "debApp_" + id) continue;
    installButton->setProperty("debSelectedFile", QVariant());
    packageRow->hide();
    selectedApp->setText(FusionI18n::text("Install %1: open its official download below, save the Linux .deb, then choose Install .deb above to review and install it.").arg(card->text()));
    selectedApp->show();
    card->setFocus();
    if (auto *scroll = findChild<QScrollArea *>("debScroll")) scroll->ensureWidgetVisible(card);
    return;
  }
}

bool DebInstallerPage::eventFilter(QObject *watched, QEvent *event) {
  if ((watched == appGrid || watched == appViewport) && event->type() == QEvent::Resize) arrangeCards();
  return QWidget::eventFilter(watched, event);
}

void DebInstallerPage::selectPackage(const QString &path) {
  installButton->setProperty("debSelectedFile", QVariant());
  packageRow->hide();
  const QFileInfo info(path);
  if (!info.isAbsolute() || !info.isFile() || info.suffix().compare("deb", Qt::CaseInsensitive) != 0) {
    QMessageBox::warning(this, FusionI18n::text("Install .deb"), FusionI18n::text("The selected Debian package is no longer available."));
    return;
  }
  installButton->setProperty("debSelectedFile", info.absoluteFilePath());
  selectedPackage->setText(FusionI18n::text("Selected package: %1").arg(info.absoluteFilePath()));
  packageRow->show();
}

void DebInstallerPage::arrangeCards() {
  // A four-column grid's minimum width can prevent the grid itself shrinking.
  // Use the viewport so narrowing the page can actually reduce column count.
  const auto margins = appGrid->parentWidget()->layout()->contentsMargins();
  const int available = appViewport->width() - margins.left() - margins.right();
  const int next = qBound(1, (available + 12) / 242, 4);
  if (next == columns) return;
  while (auto *item = grid->takeAt(0)) delete item;
  for (int i = 0; i < 4; ++i) grid->setColumnStretch(i, i < next ? 1 : 0);
  for (int i = 0; i < cards.size(); ++i) grid->addWidget(cards[i], i / next, i % next);
  columns = next;
}

void DebInstallerPage::feedback() {
  auto *dialog = new QDialog(this);
  dialog->setObjectName("debFeedbackDialog");
  dialog->setWindowTitle(FusionI18n::text(".deb feedback · Hyper Fusion"));
  dialog->setAttribute(Qt::WA_DeleteOnClose);
  dialog->setProperty("xetalWindowSized", true);
  dialog->setWindowModality(Qt::WindowModal);
  dialog->resize(660, 560);
  auto *layout = new QVBoxLayout(dialog);
  layout->setContentsMargins(22, 20, 22, 20);
  layout->setSpacing(12);
  layout->addWidget(label("Tell Xetal what happened", "debCatalogTitle", dialog));
  layout->addWidget(label("Include the original .deb download page so we can reproduce the problem and add support. "
                          "Copy your report, then paste it into your message. Nothing is sent automatically.", "debMuted", dialog));
  auto *form = new QFormLayout;
  form->setFieldGrowthPolicy(QFormLayout::ExpandingFieldsGrow);
  auto *app = new QLineEdit(dialog);
  app->setObjectName("debFeedbackApp");
  app->setPlaceholderText(FusionI18n::text("Application name"));
  form->addRow(FusionI18n::text("Application"), app);
  auto *version = new QLineEdit(dialog);
  version->setObjectName("debFeedbackVersion");
  version->setPlaceholderText(FusionI18n::text("Version, if known"));
  form->addRow(FusionI18n::text("App version"), version);
  auto *url = new QLineEdit(dialog);
  url->setObjectName("debFeedbackUrl");
  url->setPlaceholderText(FusionI18n::text("https://… (where to get the .deb)"));
  form->addRow(FusionI18n::text("Download link"), url);
  auto *result = new QComboBox(dialog);
  result->setObjectName("debFeedbackResult");
  result->addItems({FusionI18n::text("Installation failed"), FusionI18n::text("Installed, but the app failed to launch"), FusionI18n::text("Installed and launched successfully")});
  form->addRow(FusionI18n::text("Result"), result);
  layout->addLayout(form);
  auto *details = new QPlainTextEdit(dialog);
  details->setObjectName("debFeedbackDetails");
  details->setPlaceholderText(FusionI18n::text("What happened? Paste the relevant error, or describe what you tested."));
  details->setAccessibleName(FusionI18n::text("Error or test details"));
  details->setMinimumHeight(90);
  layout->addWidget(details, 1);
  const auto username = contacts["echo_username"].toString("xetal");
  layout->addWidget(label(FusionI18n::text("Echo: Friends → Add friend → %1. Once accepted, open the conversation and paste your report.").arg(username) + "\n" +
                          FusionI18n::text(contacts["discord_hint"].toString("In Discord, open your conversation with Xetal and paste your report.")), "debMuted", dialog));
  auto *status = label("", "debFeedbackStatus", dialog);
  status->setAccessibleName(FusionI18n::text("Feedback status"));
  layout->addWidget(status);
  auto *buttons = new QHBoxLayout;
  auto *copy = new QPushButton(FusionI18n::text("Copy report"), dialog);
  copy->setObjectName("debCopyReport");
  auto *echo = new QPushButton(FusionI18n::text("Copy && open Echo"), dialog);
  echo->setObjectName("debOpenEcho");
  auto *discord = new QPushButton(FusionI18n::text("Copy && open Discord"), dialog);
  discord->setObjectName("debOpenDiscord");
  const auto copyReport = [app, version, url, result, details, status] {
    if (app->text().trimmed().isEmpty()) {
      status->setText(FusionI18n::text("Enter the application name.")); app->setFocus(); return false;
    }
    const QUrl download(url->text().trimmed(), QUrl::StrictMode);
    if (!webUrl(download)) {
      status->setText(FusionI18n::text("Enter an http or https download link for the .deb.")); url->setFocus(); return false;
    }
    if (details->toPlainText().trimmed().isEmpty()) {
      status->setText(FusionI18n::text("Add the error or a few details about what you tested.")); details->setFocus(); return false;
    }
    const auto report = FusionI18n::text("Hyper Fusion · Experimental .deb installer\n"
                               "Application: %1\nVersion: %2\n.deb download: %3\nResult: %4\n"
                               "System: %5 (%6)\nDate: %7\n\nDetails:\n%8")
        .arg(app->text().trimmed(), version->text().trimmed().isEmpty() ? FusionI18n::text("Not specified") : version->text().trimmed(),
             download.toString(), result->currentText(), QSysInfo::prettyProductName(), QSysInfo::currentCpuArchitecture(),
             QDate::currentDate().toString(Qt::ISODate), details->toPlainText().trimmed());
    QApplication::clipboard()->setText(report);
    status->setText(FusionI18n::text("Report copied. Paste it into your message to Xetal."));
    return true;
  };
  connect(copy, &QPushButton::clicked, dialog, [copyReport] { copyReport(); });
  const auto openContact = [copyReport, status](const QString &target) {
    if (!copyReport()) return;
    const QUrl url(target, QUrl::StrictMode);
    if (!webUrl(url) || !QDesktopServices::openUrl(url))
      status->setText(FusionI18n::text("Report copied. Could not open the browser; open your chat app and paste it there."));
  };
  connect(echo, &QPushButton::clicked, dialog, [openContact, this] {
    openContact(contacts["echo_url"].toString("https://www.xetal.net/community/site/echo-web/"));
  });
  connect(discord, &QPushButton::clicked, dialog, [openContact, this] {
    openContact(contacts["discord_url"].toString("https://discord.com/channels/@me"));
  });
  for (auto *button : {copy, echo, discord}) { button->setAutoDefault(false); buttons->addWidget(button); }
  layout->addLayout(buttons);
  auto *close = new QDialogButtonBox(QDialogButtonBox::Close, dialog);
  connect(close, &QDialogButtonBox::rejected, dialog, &QDialog::reject);
  layout->addWidget(close);
  dialog->open();
  app->setFocus();
}
