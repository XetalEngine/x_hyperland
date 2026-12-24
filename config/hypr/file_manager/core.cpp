#include "../language/translation.hpp"
#include "core.h"
#include "shortcut_page.h"
#include <QApplication>
#include <QPainter>
#include <QPalette>
#include <QStandardPaths>

namespace Fusion {
QString root() {
  const QString configured = qEnvironmentVariable("XETAL_FILES_ROOT");
  return configured.isEmpty()
             ? QDir(QCoreApplication::applicationDirPath() + "/../..")
                   .absolutePath()
             : configured;
}
QUrl computerUrl() { return QUrl("computer:/"); }
bool isComputer(const QUrl &url) { return url.scheme() == "computer"; }
bool isNetwork(const QUrl &url) {
  return (url.scheme() == "remote" || url.scheme() == "network") && url.host().isEmpty() &&
         (url.path().isEmpty() || url.path() == "/");
}
QUrl userUrl(const QString &text, const QUrl &base) {
  if (text.compare("This PC", Qt::CaseInsensitive) == 0 ||
      text.compare("My Computer", Qt::CaseInsensitive) == 0 ||
      text.compare(FusionI18n::text("This PC"), Qt::CaseInsensitive) == 0 ||
      text.compare(FusionI18n::text("My Computer"), Qt::CaseInsensitive) == 0)
    return computerUrl();
  QString input = text;
  if (input == "~")
    input = QDir::homePath();
  else if (input.startsWith("~/"))
    input = QDir::homePath() + input.mid(1);
  if (input.startsWith("//"))
    return QUrl("smb:" + input);
  if (input.startsWith('/'))
    return QUrl::fromLocalFile(QDir::cleanPath(input));
  const QUrl url(input);
  if (!url.scheme().isEmpty())
    return url.adjusted(QUrl::NormalizePathSegments);
  if (base.isLocalFile())
    return QUrl::fromLocalFile(
        QDir(base.toLocalFile()).absoluteFilePath(input));
  if (base.isValid() && !isComputer(base)) {
    QUrl directory = base;
    if (!directory.path().endsWith('/'))
      directory.setPath(directory.path() + '/');
    return directory.resolved(QUrl(input));
  }
  return QUrl::fromLocalFile(QDir::home().absoluteFilePath(input));
}
QString displayPath(const QUrl &url) {
  return url.isLocalFile() ? url.toLocalFile()
                           : url.toDisplayString(QUrl::RemovePassword);
}
QString title(const QUrl &url) {
  if (isComputer(url))
    return FusionI18n::text("This PC");
  if (url.scheme() == "trash")
    return FusionI18n::text("Trash");
  if ((url.scheme() == "remote" || url.scheme() == "network") &&
      url.path() == "/")
    return FusionI18n::text("Network");
  if (url.isLocalFile() && url.toLocalFile() == QDir::homePath())
    return FusionI18n::text("Home");
  const QString filename = url.adjusted(QUrl::StripTrailingSlash).fileName();
  return filename.isEmpty() ? (url.isLocalFile()      ? FusionI18n::text("File System")
                               : url.host().isEmpty() ? displayPath(url)
                                                      : url.host())
                            : filename;
}
QIcon icon(const QString &name, const QString &fallback) {
  if (name.isEmpty())
    return {};
  if (name.startsWith('/'))
    return QIcon(name);
  if (name == "fusion-computer")
    return QIcon::fromTheme("computer", QIcon(root() + "/file_manager/computer.svg"));
  const QIcon original = QIcon::fromTheme(name, QIcon::fromTheme(fallback));
  if (name.startsWith("go-") || name.startsWith("edit-") ||
      name.startsWith("view-") || name.startsWith("document-") ||
      name == "application-menu" || name == "tab-new" || name == "folder-new" ||
      name == "bookmark-new" || name == "media-eject") {
    QPixmap pixmap = original.pixmap(48, 48);
    QPainter painter(&pixmap);
    painter.setCompositionMode(QPainter::CompositionMode_SourceIn);
    painter.fillRect(pixmap.rect(),
                     qApp->palette().color(QPalette::WindowText));
    painter.end();
    return QIcon(pixmap);
  }
  return original;
}
QList<QVariantMap> defaultPlaces() {
  QList<QVariantMap> result{
      {{"name", "Home"},
       {"url", QUrl::fromLocalFile(QDir::homePath()).toString()},
       {"icon", "user-home"}}};
  struct Place {
    const char *name;
    QStandardPaths::StandardLocation path;
    const char *icon;
  };
  for (const auto &place :
       {Place{"Desktop", QStandardPaths::DesktopLocation, "user-desktop"},
        {"Documents", QStandardPaths::DocumentsLocation, "folder-documents"},
        {"Downloads", QStandardPaths::DownloadLocation, "folder-download"},
        {"Pictures", QStandardPaths::PicturesLocation, "folder-pictures"},
        {"Music", QStandardPaths::MusicLocation, "folder-music"},
        {"Videos", QStandardPaths::MoviesLocation, "folder-videos"}}) {
    const QString path = QStandardPaths::writableLocation(place.path);
    if (!path.isEmpty() && path != QDir::homePath())
      result.append({{"name", place.name},
                     {"url", QUrl::fromLocalFile(path).toString()},
                     {"icon", place.icon}});
  }
  return result;
}
QList<QVariantMap> menuDefaults() {
  QList<QVariantMap> entries;
  const QList<QStringList> definitions{
      {"execute", "Execute", "system-run"},
      {"open", "Open", "document-open"},
      {"edit", "Edit", "document-edit"},
      {"openTab", "Open in new tab", "tab-new"},
      {"openWith", "Open with…", "application-x-executable"},
      {"pin", "Pin to quick access", "bookmark-new"},
      {"terminal", "Open terminal here", "utilities-terminal"},
      {"compress", "Compress…", "package-x-generic"},
      {"extract", "Extract archive…", "archive-extract"},
      {"burnIso", "Burn ISO…", "media-optical"},
      {"cut", "Cut", "edit-cut"},
      {"copy", "Copy", "edit-copy"},
      {"paste", "Paste", "edit-paste"},
      {"copyPath", "Copy full path", "edit-copy"},
      {"newFolder", "New", "folder-new"},
      {"trash", "Delete", "user-trash"},
      {"delete", "Delete permanently…", "edit-delete"},
      {"rename", "Rename…", "edit-rename"},
      {"properties", "Properties", "document-properties"}};
  for (const auto &entry : definitions)
    entries.append({{"id", entry[0]},
                    {"name", entry[1]},
                    {"icon", entry[2]},
                    {"enabled", entry[0] != "delete"}});
  return entries;
}
QStringList expandCommand(const QString &command, const QList<QUrl> &urls) {
  QStringList output;
  for (QString part : QProcess::splitCommand(command)) {
    if (part == "%F" || part == "%U") {
      for (const auto &url : urls) {
        if (part == "%F" && !url.isLocalFile())
          return {};
        output << (part == "%F" ? url.toLocalFile() : url.toString());
      }
    } else {
      if (part.contains("%F") || part.contains("%U"))
        return {};
      if (part.contains("%f") && (!urls.size() || !urls.first().isLocalFile()))
        return {};
      if (part.contains("%u") && urls.isEmpty())
        return {};
      // Expand without a shell: filenames containing quotes, $() or semicolons
      // stay data.
      QString expanded;
      int offset = 0;
      auto matches = QRegularExpression("%[fu]").globalMatch(part);
      while (matches.hasNext()) {
        const auto match = matches.next();
        expanded += part.mid(offset, match.capturedStart() - offset);
        expanded += match.captured() == "%f" ? urls.first().toLocalFile()
                                             : urls.first().toString();
        offset = match.capturedEnd();
      }
      output << expanded + part.mid(offset);
    }
  }
  return output;
}
bool validName(const QString &name) {
  return !name.isEmpty() && name != "." && name != ".." &&
         !name.contains('/') && !name.contains(QChar::Null);
}
static QString executionSuffix(const QFileInfo &selected, const QFileInfo &target) {
  static const QSet<QString> known{"sh", "run", "bash", "zsh", "ksh", "appimage", "deb"};
  const auto suffix = target.suffix().toLower();
  if (known.contains(suffix)) return suffix;
  // A named shortcut can supply the type for an extensionless target.
  const auto alias = selected.suffix().toLower();
  return known.contains(alias) ? alias : QString();
}
static QString executionKind(const QFileInfo &selected, const QFileInfo &target) {
  if (!target.isFile()) return {};
  const auto suffix = executionSuffix(selected, target);
  if (suffix == "deb" || suffix == "appimage") return suffix;
  if (!suffix.isEmpty()) return "script";
  const auto type = QMimeDatabase().mimeTypeForFile(target).name();
  if (type == "application/x-appimage" || type == "application/vnd.appimage") return "appimage";
  QFile file(target.absoluteFilePath());
  if (file.open(QIODevice::ReadOnly)) {
    const auto header = file.read(11);
    if (header.startsWith("\x7f" "ELF") && (header.mid(8) == QByteArray("AI\x01", 3) || header.mid(8) == QByteArray("AI\x02", 3)))
      return "appimage";
  }
  return {};
}
QString executionKind(const QUrl &url) {
  if (!url.isLocalFile()) return {};
  const QFileInfo selected(url.toLocalFile());
  return executionKind(selected, QFileInfo(selected.canonicalFilePath()));
}
bool executeOnOpen(const QUrl &url) {
  if (!configuredShortcutCommand(url).isEmpty()) return true;
  const auto kind = executionKind(url);
  return kind == "appimage" || kind == "deb" ||
      (url.isLocalFile() && QFileInfo(url.toLocalFile()).isExecutable() && !executionCommand(url).isEmpty());
}
QString executionOpenHint(const QUrl &url) {
  if (!url.isLocalFile()) return {};
  const QFileInfo file(url.toLocalFile());
  if (!file.isFile() || file.isExecutable() || executionSuffix(file, QFileInfo(file.canonicalFilePath())) != "run") return {};
  return "This .run file does not have execute permission.\n\n"
         "Please right-click the .run file and choose Execute instead of double-clicking. "
         "Execute will ask for confirmation before giving it execute permission and running it.";
}
QList<QVariantMap> executionMenu(QList<QVariantMap> entries, const QList<QUrl> &urls) {
  if (urls.size() != 1) return entries;
  const auto kind = executionKind(urls.first());
  if (kind.isEmpty()) return entries;
  entries.erase(std::remove_if(entries.begin(), entries.end(), [](const auto &entry) { return entry["id"] == "execute"; }), entries.end());
  entries.prepend({{"id", "execute"}, {"name", kind == "deb" ? "Install .deb…" : "Execute"},
                   {"icon", kind == "deb" ? "application-x-deb" : "system-run"}, {"enabled", true}});
  return entries;
}
QStringList executionCommand(const QUrl &url, QString *workingDirectory) {
  if (!url.isLocalFile())
    return {};
  const auto configured = configuredShortcutCommand(url);
  if (!configured.isEmpty()) {
    if (workingDirectory) *workingDirectory = QDir::homePath();
    return configured;
  }
  const QFileInfo selected(url.toLocalFile());
  const QFileInfo info(selected.canonicalFilePath());
  if (!info.isFile())
    return {};
  if (workingDirectory) *workingDirectory = info.absolutePath();
  if (!executionKind(selected, info).isEmpty())
    return {"/usr/bin/python3", root()+"/file_manager/execute.py", "--", selected.absoluteFilePath()};
  const auto type = QMimeDatabase().mimeTypeForFile(info).name();
  QFile script(info.absoluteFilePath());
  QString first;
  if (script.open(QIODevice::ReadOnly))
    first = QString::fromUtf8(script.readLine(4096)).trimmed();
  const bool shell = type == "application/x-shellscript" ||
                     type == "text/x-shellscript" ||
                     QStringList{"sh", "bash", "zsh", "ksh"}.contains(info.suffix()) ||
                     (info.isExecutable() && first.startsWith("#!"));
  if (shell) {
    // Run scripts explicitly in a terminal, keeping output visible. Never
    // change executable permissions or interpolate a filename into a shell.
    QStringList command;
    if (!script.isOpen())
      return {};
    if (first.startsWith("#!"))
      command = QProcess::splitCommand(first.mid(2).trimmed());
    if (command.isEmpty())
      command << (info.suffix() == "zsh" ? "zsh" : info.suffix() == "ksh" ? "ksh" : "bash");
    command << info.absoluteFilePath();
    return QStringList{"kitty", "--hold", "--directory", info.absolutePath(), "-e"} + command;
  }
  if (info.isExecutable() && (type == "application/x-executable" ||
                              type == "application/x-pie-executable" ||
                              type == "application/x-appimage" ||
                              type.startsWith("text/x-")))
    return {info.absoluteFilePath()};
  return {};
}
Preferences::Preferences(const QString &path)
    : settings(path.isEmpty() ? root() + "/file_manager/state/settings.ini"
                              : path,
               QSettings::IniFormat) {}
static QString folderViewKey(QUrl url) {
  url = url.adjusted(QUrl::NormalizePathSegments | QUrl::StripTrailingSlash | QUrl::RemovePassword);
  return QString::fromLatin1(QCryptographicHash::hash(url.toEncoded(), QCryptographicHash::Sha256).toHex());
}
QVariantMap Preferences::folderView(const QUrl &url) const {
  auto result = settings.value(folderViewScope + '/' + folderViewKey(url)).toMap();
  for (const auto &key : {"view", "columns", "hidden", "thumbnails", "preview"})
    if (!result.contains(key) && settings.contains(key)) result[key] = settings.value(key);
  if (!result.contains("previewWidth")) result["previewWidth"] = defaultPreviewWidth;
  return result;
}
void Preferences::setFolderView(const QUrl &url, const QVariantMap &view) {
  if (url.isValid() && !url.isEmpty()) settings.setValue(folderViewScope + '/' + folderViewKey(url), view);
}
static QList<QVariantMap> readList(const QSettings &settings,
                                   const QString &key,
                                   const QList<QVariantMap> &fallback) {
  if (!settings.contains(key))
    return fallback;
  const auto document =
      QJsonDocument::fromJson(settings.value(key).toByteArray());
  if (!document.isArray())
    return fallback;
  QList<QVariantMap> result;
  for (const auto &entry : document.array())
    if (entry.isObject())
      result.append(entry.toObject().toVariantMap());
  return result;
}
static void writeList(QSettings &settings, const QString &key,
                      const QList<QVariantMap> &items) {
  QJsonArray array;
  for (const auto &item : items)
    array.append(QJsonObject::fromVariantMap(item));
  settings.setValue(key, QJsonDocument(array).toJson(QJsonDocument::Compact));
  settings.sync();
}
QList<QVariantMap> Preferences::places() const {
  return readList(settings, "places", defaultPlaces());
}
void Preferences::setPlaces(const QList<QVariantMap> &places) {
  writeList(settings, "places", places);
}
QList<QVariantMap> Preferences::menu(const QString &scope) const {
  const auto defaults = menuDefaults();
  auto entries = readList(settings, scope, defaults);
  if (std::none_of(entries.cbegin(), entries.cend(), [](const auto &entry) {
        return entry.value("id").toString() == "execute";
      })) {
    auto execute = menuDefaults().first();
    for (const auto &entry : entries)
      if (entry.value("id").toString() == "open")
        execute["enabled"] = entry.value("enabled", true);
    entries.prepend(execute);
  }
  // Migrate old layouts without discarding custom labels, disabled actions or
  // custom commands. Subsequent changes in the menu editor keep their order.
  if (settings.value(scope + "LayoutVersion", 0).toInt() < 2) {
    QStringList order;
    for (const auto &entry : menuDefaults()) order << entry["id"].toString();
    std::stable_sort(entries.begin(), entries.end(), [&](const auto &a, const auto &b) {
      auto rank = [&](const auto &entry) {
        const int index = order.indexOf(entry["id"].toString());
        return index < 0 ? order.indexOf("pin") : index;
      };
      return rank(a) < rank(b);
    });
    for (auto &entry : entries) {
      if (entry["id"] == "newFolder" && entry["name"] == "New folder…") entry["name"] = "New";
      if (entry["id"] == "trash" && entry["name"] == "Move to Trash") entry["name"] = "Delete";
    }
  }
  if (std::none_of(entries.cbegin(), entries.cend(), [](const auto &e) { return e["id"] == "burnIso"; })) {
    auto anchor = std::find_if(entries.begin(), entries.end(), [](const auto &e) {
      return e["id"] == "compress" || e["id"] == "extract";
    });
    if (anchor != entries.end()) ++anchor;
    entries.insert(anchor, {{"id", "burnIso"}, {"name", "Burn ISO…"}, {"icon", "media-optical"}, {"enabled", true}});
  }
  if (settings.value(scope + "LayoutVersion", 0).toInt() < 3 &&
      std::none_of(entries.cbegin(), entries.cend(), [](const auto &e) { return e["id"] == "edit"; })) {
    auto anchor = std::find_if(entries.begin(), entries.end(), [](const auto &e) { return e["id"] == "open"; });
    if (anchor != entries.end()) ++anchor;
    const auto edit = std::find_if(defaults.cbegin(), defaults.cend(), [](const auto &e) { return e["id"] == "edit"; });
    entries.insert(anchor, *edit);
  }
  return entries;
}
void Preferences::setMenu(const QList<QVariantMap> &entries, const QString &scope) {
  settings.setValue(scope + "LayoutVersion", 3);
  writeList(settings, scope, entries);
}
} // namespace Fusion
