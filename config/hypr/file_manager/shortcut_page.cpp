#include "shortcut_page.h"
#include "core.h"
#include "shortcut_icons.h"
#include <QtWidgets>

namespace Fusion {
namespace {
QString helper() { return root() + "/file_manager/shortcut_launch.py"; }

QJsonObject readOverrides(const QString &profile, QString &error) {
  QFile file(profile);
  if (!file.exists()) return {};
  if (!file.open(QIODevice::ReadOnly)) { error = file.errorString(); return {}; }
  const auto data = QJsonDocument::fromJson(file.readAll()).object();
  if (data.value("version").toInt() != 1 || !data.value("overrides").isObject())
    error = QObject::tr("Could not read the saved shortcut settings.");
  return data.value("overrides").toObject();
}

QJsonObject request(const QString &action, const QString &path, const QString &profile,
                    const QJsonObject &input, QString &error) {
  QProcess process;
  process.start("/usr/bin/python3", {helper(), action, path, profile});
  process.write(QJsonDocument(input).toJson(QJsonDocument::Compact));
  process.closeWriteChannel();
  if (!process.waitForFinished(5000) || process.exitStatus() != QProcess::NormalExit || process.exitCode()) {
    error = QString::fromUtf8(process.readAllStandardError()).trimmed();
    if (error.isEmpty()) error = QObject::tr("Could not load shortcut settings. %1").arg(process.errorString());
    return {};
  }
  const auto result = QJsonDocument::fromJson(process.readAllStandardOutput());
  if (!result.isObject()) error = QObject::tr("The shortcut settings could not be read.");
  return result.object();
}

QString quoteProgram(QString path) {
  // The Apps launcher parses shell-style quoting and desktop-entry percent fields.
  path.replace('%', "%%").replace('\'', "'\\''");
  return '\'' + path + '\'';
}
}

QStringList configuredShortcutCommand(const QUrl &url) {
  if (!url.isLocalFile() || !url.host().isEmpty()) return {};
  const auto path = url.toLocalFile(), profile = shortcutSettingsFile(path);
  if (profile.isEmpty() || !QFileInfo::exists(profile)) return {};
  QString error;
  auto options = readOverrides(profile, error);
  options.remove("description");
  if (error.isEmpty() && options.isEmpty()) return {};
  return {"/usr/bin/python3", helper(), "launch", path, profile};
}

QString shortcutDescription(const QUrl &url) {
  if (!url.isLocalFile() || !url.host().isEmpty()) return {};
  const auto profile = shortcutSettingsFile(url.toLocalFile());
  if (profile.isEmpty()) return {};
  QString error;
  return readOverrides(profile, error).value("description").toString();
}

ShortcutPage::ShortcutPage(const QString &path, const QString &profile, QWidget *parent)
    : QWidget(parent), path(path), profile(profile) {
  setObjectName("shortcutLaunchPage");
  auto *outer = new QVBoxLayout(this);
  auto *form = new QFormLayout;
  form->setFieldGrowthPolicy(QFormLayout::AllNonFixedFieldsGrow);
  form->setRowWrapPolicy(QFormLayout::WrapLongRows);
  outer->addLayout(form);
  auto field = [&](const QString &key, const QString &label, bool browse) {
    auto *edit = new QLineEdit;
    edit->setObjectName(key); edit->setClearButtonEnabled(true);
    if (browse) {
      auto *row = new QHBoxLayout;
      row->addWidget(edit, 1);
      auto *button = new QPushButton(tr("Browse…"));
      button->setAutoDefault(false); row->addWidget(button);
      connect(button, &QPushButton::clicked, this, [this, edit, key] {
        if (key == "shortcutCommand") {
          const auto program = QFileDialog::getOpenFileName(this, tr("Choose a program or script"), directory->text());
          if (!program.isEmpty()) edit->setText(quoteProgram(program));
        } else {
          const auto folder = QFileDialog::getExistingDirectory(this, tr("Choose working folder"), edit->text());
          if (!folder.isEmpty()) edit->setText(folder);
        }
      });
      form->addRow(label, row);
    } else form->addRow(label, edit);
    return edit;
  };
  command = field("shortcutCommand", tr("Command"), true);
  command->setPlaceholderText(tr("Program and arguments"));
  command->setToolTip(tr("Quote paths and arguments that contain spaces."));
  directory = field("shortcutDirectory", tr("Working folder"), true);
  description = field("shortcutDescription", tr("Description"), false);
  placement = new QComboBox;
  placement->setObjectName("shortcutPlacement");
  placement->addItem(tr("Use desktop rules"), "default");
  placement->addItem(tr("Floating"), "floating");
  placement->addItem(tr("Tiled"), "tiled");
  form->addRow(tr("Window mode"), placement);
  terminal = new QCheckBox(tr("Run in a terminal"));
  keepOpen = new QCheckBox(tr("Keep terminal open after exit"));
  administrator = new QCheckBox(tr("Run as administrator"));
  terminal->setObjectName("shortcutTerminal"); keepOpen->setObjectName("shortcutKeepOpen");
  administrator->setObjectName("shortcutAdministrator");
  administrator->setToolTip(tr("Ask for authentication when this shortcut runs."));
  connect(terminal, &QCheckBox::toggled, keepOpen, &QWidget::setEnabled);
  for (auto *option : {terminal, keepOpen, administrator}) form->addRow(QString(), option);
  error = new QLabel;
  error->setObjectName("shortcutError"); error->setTextFormat(Qt::PlainText); error->setWordWrap(true);
  outer->addWidget(error); outer->addStretch();
  auto *reset = new QPushButton(tr("Restore launch defaults"));
  reset->setObjectName("restoreShortcutLaunch"); reset->setAutoDefault(false);
  outer->addWidget(reset, 0, Qt::AlignLeft);
  QString problem;
  const auto data = request("describe", path, profile, {}, problem);
  defaults = data.value("defaults").toObject();
  overrides = data.value("overrides").toObject();
  initial = defaults;
  for (auto it = overrides.begin(); it != overrides.end(); ++it) initial.insert(it.key(), it.value());
  populate(initial);
  if (!problem.isEmpty()) {
    error->setText(problem);
    for (auto *widget : findChildren<QWidget *>()) if (widget != error) widget->setEnabled(false);
  }
  connect(reset, &QPushButton::clicked, this, [this] { resetRequested = true; populate(defaults); error->clear(); });
}

void ShortcutPage::populate(const QJsonObject &v) {
  command->setText(v["command"].toString()); command->setCursorPosition(0);
  directory->setText(v["directory"].toString()); directory->setCursorPosition(0);
  description->setText(v["description"].toString());
  placement->setCurrentIndex(qMax(0, placement->findData(v["placement"].toString())));
  terminal->setChecked(v["terminal"].toBool()); keepOpen->setChecked(v["keep_open"].toBool(true));
  keepOpen->setEnabled(terminal->isChecked()); administrator->setChecked(v["administrator"].toBool());
}
QJsonObject ShortcutPage::values() const {
  return {{"command",command->text()}, {"directory",directory->text()}, {"description",description->text()},
          {"placement",placement->currentData().toString()}, {"terminal",terminal->isChecked()},
          {"keep_open",keepOpen->isChecked()}, {"administrator",administrator->isChecked()}};
}
bool ShortcutPage::changed() const {
  return !defaults.isEmpty() && (values() != initial || (resetRequested && !overrides.isEmpty()));
}
bool ShortcutPage::validate() {
  if (!changed()) return true;
  QString problem;
  validated = request("validate", path, profile, values(), problem);
  error->setText(problem);
  return problem.isEmpty();
}
QString ShortcutPage::fileLocation() {
  if (defaults.isEmpty() || (QFileInfo(path).isSymLink() && command->text() == defaults["command"].toString()))
    return QFileInfo(path).canonicalFilePath();
  QString problem;
  return request("location", path, profile, values(), problem).value("location").toString();
}
QString ShortcutPage::save(const QString &currentProfile) {
  const bool edited = changed();
  if (!edited && (currentProfile == profile || overrides.isEmpty())) return {};
  if (currentProfile.isEmpty()) return tr("The shortcut is no longer available.");
  if (!QDir().mkpath(QFileInfo(currentProfile).absolutePath())) return tr("Could not create the shortcut settings folder.");
  QLockFile lock(currentProfile + ".lock");
  if (!lock.tryLock(1000)) return tr("The shortcut settings are in use.");
  QString problem;
  auto options = readOverrides(currentProfile, problem);
  if (!problem.isEmpty()) return problem;
  if (currentProfile != profile && options.isEmpty()) options = overrides;
  const auto draft = values();
  for (auto it = draft.begin(); it != draft.end(); ++it) {
    if (!edited || (!resetRequested && it.value() == initial[it.key()])) continue;
    if (validated.contains(it.key())) options.insert(it.key(), validated[it.key()]);
    else options.remove(it.key());
  }
  if (options.isEmpty()) {
    QFile file(currentProfile);
    return !file.exists() || file.remove() ? QString() : file.errorString();
  }
  QSaveFile file(currentProfile);
  if (!file.open(QIODevice::WriteOnly)) return file.errorString();
  file.setPermissions(QFile::ReadOwner | QFile::WriteOwner);
  const auto data = QJsonDocument(QJsonObject{{"version",1},{"overrides",options}}).toJson();
  if (file.write(data) != data.size() || !file.commit()) return file.errorString();
  return {};
}
}
