#include "controller.h"
#include "desktop.h"
#include "src/util.h"
#include "src/icons.h"
#include <QCryptographicHash>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QJsonDocument>
#include <QLockFile>
#include <QSaveFile>
#include <QProcess>
#include <QImage>
#include <QStandardPaths>
#include <QStorageInfo>
#include <QTemporaryDir>
#include <nlohmann/json.hpp>
#include <algorithm>
#include <filesystem>
#include <set>
#include <sys/file.h>

namespace fs = std::filesystem;
namespace XetalProton {
namespace {
QString q(const std::string &s) { return QString::fromStdString(s); }
std::string normalized(const QString &path) {
    QFileInfo info(path);
    return (info.exists() ? info.canonicalFilePath() : QDir::cleanPath(info.absoluteFilePath())).toStdString();
}
// Steam and Wine can also start programs outside the panel's prefix lock.
bool runningOutsidePanel(const QString &prefix) {
    const auto directories = QDir("/proc").entryList(QDir::Dirs | QDir::NoDotAndDotDot);
    for (const auto &pid : directories) {
        if (!pid.front().isDigit()) continue;
        QFile environment("/proc/" + pid + "/environ");
        if (!environment.open(QIODevice::ReadOnly)) continue;
        for (const auto &entry : environment.readAll().split('\0')) {
            if (!entry.startsWith("WINEPREFIX=") && !entry.startsWith("STEAM_COMPAT_DATA_PATH=")) continue;
            const auto value = QFile::decodeName(entry.mid(entry.indexOf('=') + 1));
            if (!QDir::isAbsolutePath(value)) continue;
            const auto directory = QFileInfo(value).canonicalFilePath();
            if (directory == prefix || directory == prefix + "/pfx") return true;
        }
    }
    return false;
}
QByteArray encode(const Config &c, const QByteArray &previous) {
    using J = nlohmann::json;
    J doc = previous.isEmpty() ? J::object() : J::parse(previous.toStdString());
    const auto oldPrefixes = doc.value("prefixes", J::array());
    const auto oldShortcuts = doc.value("shortcuts", J::array());
    const auto oldGroups = doc.value("library_groups", J::array());
    doc["prefixes_root"] = c.prefixes_root; doc["last_prefix"] = c.last_prefix;
    doc["ui_scale"] = c.ui_scale; doc["icon_size"] = c.icon_size;
    doc["library_icon_size"] = c.icon_size;
    doc["discover_steam"] = c.discover_steam; doc["prefix_proton"] = c.prefix_proton;
    doc["prefixes"] = J::array(); doc["shortcuts"] = J::array();
    doc["library_groups"] = J::array();
    for (const auto &group : c.library_groups) {
        J entry = J::object();
        for (const auto &old : oldGroups)
            if (old.contains("id") && old["id"] == group.id) entry = old;
        entry.update(J{{"id", group.id}, {"title", group.title}, {"prefix", group.prefix}});
        doc["library_groups"].push_back(std::move(entry));
    }
    for (const auto &p : c.prefixes) {
        J entry = J::object();
        for (const auto &old : oldPrefixes) if (old.value("path", "") == p.path) entry = old;
        entry["name"] = p.name; entry["path"] = p.path; doc["prefixes"].push_back(entry);
    }
    for (const auto &s : c.shortcuts) {
        J entry = J::object();
        for (const auto &old : oldShortcuts) if (old.value("id", "") == s.id) entry = old;
        entry.update(J{{"id",s.id},{"name",s.name},{"exe",s.exe},{"args",s.args},{"workdir",s.workdir},
            {"prefix",s.prefix},{"proton",s.proton},{"verb",s.verb},{"use_runtime",s.use_runtime},
            {"env",s.env},{"custom_env",s.custom_env},{"icon_override",s.icon_override},{"library_group",s.library_group}});
        auto desktop=entry.value("desktop_integration",J::object());
        if(!desktop.is_object())desktop=J::object();
        desktop.update(J{{"enabled",s.desktop.enabled},{"schemes",s.desktop.schemes},{"argument",s.desktop.argument},
            {"include_args",s.desktop.include_args},{"make_default",s.desktop.make_default},{"private_output",s.desktop.private_output}});
        entry["desktop_integration"]=desktop;
        doc["shortcuts"].push_back(entry);
    }
    return QByteArray::fromStdString(doc.dump(2))+"\n";
}

template<class Entries>
auto findId(Entries &entries, const std::string &id) {
    return std::find_if(entries.begin(), entries.end(), [&](const auto &entry) { return entry.id == id; });
}

template<class Iterator>
void moveBefore(Iterator source, Iterator destination) {
    if (source < destination) std::rotate(source, source + 1, destination);
    else if (source > destination) std::rotate(destination, source, source + 1);
}
}
Controller::Controller(QObject *parent) : QObject(parent) {
    connect(&timer, &QTimer::timeout, this, &Controller::poll);
    timer.start(200);
}
Controller::~Controller() {
    if (job) job->cancelled = true;
    if (future.valid()) future.wait();
}
void Controller::report(const QString &text) { notice = text; emit message(text); }
bool Controller::reload() {
    try {
        QFile file(q(config_path()));
        if (file.exists() && !file.open(QIODevice::ReadOnly)) throw std::runtime_error("Cannot read XetalProton configuration.");
        saved = file.isOpen() ? file.readAll() : QByteArray();
        if (file.isOpen() && !QJsonDocument::fromJson(saved).isObject())
            throw std::runtime_error("The existing XetalProton configuration is invalid. Restore it before saving changes.");
        config = load_config(); configReadable = true; loaded = true;
        scan(); emit changed(); return true;
    } catch (const std::exception &e) { configReadable = false; report(q(e.what())); return false; }
}
void Controller::scan() {
    discovery = scan_installations(config.discover_steam);
    installed = toolstore::installed(); prefixes.clear();
    for (const auto &p : config.prefixes) prefixes.push_back({p.name,p.path,{},true});
    for (const auto &p : discovery.prefixes)
        if (std::none_of(prefixes.begin(),prefixes.end(),[&](const auto &v){return v.path==p.path;}))
            prefixes.push_back({p.name+" [Steam]",p.path,p.version_hint,false});
    current = config.last_prefix;
    if (std::none_of(prefixes.begin(),prefixes.end(),[&](const auto &v){return v.path==current;}))
        current = prefixes.empty() ? "" : prefixes.front().path;
}
bool Controller::save(const Config &next) { return save(next, Change::Settings); }

bool Controller::save(const Config &next, Change change) {
    if (!configReadable) { report("Reload a valid configuration before saving changes."); return false; }
    try {
        std::set<QString> defaults;
        for(const auto &s:next.shortcuts) {
            const auto error=Desktop::validate(s);
            if(!error.isEmpty())throw std::runtime_error(error.toStdString());
            if(s.desktop.enabled && s.desktop.make_default)for(const auto &scheme:Desktop::schemes(s.desktop.schemes))
                if(!defaults.insert(scheme).second)throw std::runtime_error("Only one shortcut can be the default for "+scheme.toStdString()+" links.");
        }
        const QString path = q(config_path());
        if (!QDir().mkpath(QFileInfo(path).absolutePath())) throw std::runtime_error("Cannot create the configuration folder.");
        QLockFile lock(path+".panel-lock");
        if (!lock.tryLock(0)) throw std::runtime_error("Another Proton operation is saving configuration. Retry shortly.");
        QFile existing(path);
        if (existing.exists() && !existing.open(QIODevice::ReadOnly)) throw std::runtime_error("Cannot read the existing configuration.");
        if ((existing.isOpen() ? existing.readAll() : QByteArray()) != saved)
            throw std::runtime_error("XetalProton settings changed in another window. Reload before editing again.");
        const auto data = encode(next,saved);
        QSaveFile output(path); output.setDirectWriteFallback(false);
        if (!output.open(QIODevice::WriteOnly)) throw std::runtime_error("Cannot save Proton settings.");
        output.setPermissions(QFileDevice::ReadOwner|QFileDevice::WriteOwner);
        if (output.write(data)!=data.size() || !output.commit()) throw std::runtime_error("Could not finish saving Proton settings.");
        saved=data; config=next;
        if (change == Change::Library) { emit libraryChanged(); return true; }
        // Discovery failure must not undo a prefix after its configuration was committed.
        try { scan(); } catch (const std::exception &e) { report("Settings saved; could not refresh tools: "+q(e.what())); }
        emit changed(); syncDesktopHandlers(); syncShortcutLinks();
        return true;
    } catch (const std::exception &e) { report(q(e.what())); return false; }
}
const ProtonVersion *Controller::proton(const std::string &prefix, const std::string &override) const {
    if (!override.empty()) return find_proton(discovery,override);
    const auto selected = config.prefix_proton.find(prefix);
    if (selected!=config.prefix_proton.end() && !selected->second.empty()) return find_proton(discovery,selected->second);
    for (const auto &p:prefixes) if (p.path==prefix)
        if (const auto *found=guess_proton_for_prefix(discovery,p.version)) return found;
    return discovery.protons.empty() ? nullptr : &discovery.protons.front();
}
void Controller::pinDefaults(Config &next) const {
    for (const auto &p:prefixes) if (next.prefix_proton[p.path].empty())
        if (const auto *version=proton(p.path)) next.prefix_proton[p.path]=version->dir;
}
bool Controller::selectPrefix(const std::string &path) {
    if (std::none_of(prefixes.begin(),prefixes.end(),[&](const auto &v){return v.path==path;})) return false;
    auto next=config; next.last_prefix=path; return save(next);
}
bool Controller::selectProton(const std::string &path) {
    if (current.empty() || !find_proton(discovery,path)) return false;
    if (dependencies::busy(current)) { report("Close programs in this prefix before changing its Proton version."); return false; }
    auto next=config; next.prefix_proton[current]=path; return save(next);
}
bool Controller::createPrefix(const QString &name) {
    const auto label=name.trimmed().toStdString();
    if (label.empty() || label=="." || label=="..") { report("Enter a prefix name."); return false; }
    const auto path=normalized(q(config.prefixes_root)+"/"+q(util::sanitize_filename(label)));
    if (fs::exists(path)) { report("That prefix folder already exists. Import it or choose another name."); return false; }
    if (!util::mkdirs(path+"/pfx")) { report("Cannot create the prefix folder."); return false; }
    auto next=config; next.prefixes.push_back({label,path}); next.last_prefix=path;
    if (const auto *p=proton(current)) next.prefix_proton[path]=p->dir;
    if (save(next)) { report("Prefix created. Initialize it or launch an installer to create its Windows environment."); return true; }
    std::error_code ec; fs::remove(path+"/pfx",ec); fs::remove(path,ec); return false;
}
bool Controller::importPrefix(const QString &folder) {
    const auto path=normalized(folder);
    if (!util::dir_exists(path+"/pfx")) { report("Select a Proton prefix folder containing pfx/. A plain Wine prefix must be placed inside a parent folder as pfx/ first."); return false; }
    for (const auto &p:prefixes) if (normalized(q(p.path))==path) return selectPrefix(p.path);
    auto next=config; next.prefixes.push_back({util::basename(path),path}); next.last_prefix=path;
    return save(next);
}
bool Controller::renamePrefix(const QString &name) {
    if (name.trimmed().isEmpty()) return false;
    auto next=config;
    for (auto &p:next.prefixes) if (p.path==current) { p.name=name.trimmed().toStdString(); return save(next); }
    return false;
}
QString Controller::prefixDeletionTarget(const std::string &path) const {
    const auto prefix = std::find_if(prefixes.begin(), prefixes.end(), [&](const auto &p) { return p.path == path; });
    const QFileInfo folder(q(path)), windows(q(path) + "/pfx");
    if (prefix == prefixes.end() || !folder.isAbsolute() || folder.isSymLink() ||
        !windows.isDir() || windows.isSymLink()) return {};
    const auto base = folder.canonicalFilePath();
    if (base.isEmpty()) return {};
    QString target = windows.canonicalFilePath();
    if (prefix->custom && QFileInfo(base).absolutePath() == QFileInfo(q(config.prefixes_root)).canonicalFilePath())
        target = base;
    // A prefix may contain links to home or another drive. Never follow a top-level
    // alias or recursively remove a directory containing another known environment.
    auto contains = [&target](const QString &other) {
        return other == target || other.startsWith(target + '/');
    };
    if (target.isEmpty() || target == "/" || contains(QDir::home().canonicalPath()) ||
        contains(q(normalized(q(util::data_dir())))) || contains(q(normalized(q(config_path()))))) return {};
    for (const auto &other : prefixes)
        if (other.path != path && contains(q(normalized(q(other.path))))) return {};
    return target;
}

bool Controller::removePrefix(bool deleteFiles) {
    // The original Settings dialog offers full-folder removal for managed prefixes only.
    if (deleteFiles && (current.empty() || prefixDeletionTarget(current) != q(normalized(q(current))))) {
        report("Only a managed prefix folder can be deleted here. Open Prefix Manager to delete an imported Windows environment.");
        return false;
    }
    return removePrefix(current, deleteFiles ? q(normalized(q(current))) : QString());
}

bool Controller::removePrefix(std::string path, const QString &filesToDelete) {
    if (busy()) { report("Wait for the current Proton operation to finish before removing a prefix."); return false; }
    const auto prefix = std::find_if(prefixes.begin(), prefixes.end(), [&](const auto &p) { return p.path == path; });
    if (path.empty() || prefix == prefixes.end()) { report("This prefix is no longer in the environment list."); return false; }
    if (filesToDelete.isEmpty() && !prefix->custom) { report("Steam discovers this prefix from its Windows files."); return false; }
    if (dependencies::busy(path) || std::any_of(dependencyJobs.begin(), dependencyJobs.end(),
            [&](const auto &entry) { return entry.second.prefix == path; })) {
        report("Close this prefix's programs and installers first."); return false;
    }
    auto next = config;
    std::erase_if(next.prefixes, [&](const auto &p) { return p.path == path; });
    std::erase_if(next.library_groups, [&](const auto &g) { return g.prefix == path; });
    std::erase_if(next.shortcuts, [&](const auto &s) { return s.prefix == path; });
    next.prefix_proton.erase(path);
    next.last_prefix = current;
    if (current == path) {
        const auto remaining = std::find_if(prefixes.begin(), prefixes.end(), [&](const auto &p) { return p.path != path; });
        next.last_prefix = remaining == prefixes.end() ? "" : remaining->path;
    }
    if (filesToDelete.isEmpty()) return save(next);
    if (filesToDelete != prefixDeletionTarget(path)) {
        report("The prefix folder changed. Reload the environments and select it again."); return false;
    }
    for (const auto &volume : QStorageInfo::mountedVolumes()) {
        if (volume.rootPath() == filesToDelete || volume.rootPath().startsWith(filesToDelete + '/')) {
            report("Unmount the drive inside this prefix before deleting it: " + volume.rootPath()); return false;
        }
    }
    const auto base = q(normalized(q(path)));
    QFile lock(base + "/.xetalproton.lock");
    if (!lock.open(QIODevice::ReadWrite) || flock(lock.handle(), LOCK_EX | LOCK_NB) != 0 || runningOutsidePanel(base)) {
        report("Close this prefix's programs and installers and check that its folder is writable."); return false;
    }

    // Stage on the same filesystem. A competing configuration write must leave every file recoverable.
    QTemporaryDir staging(QFileInfo(filesToDelete).absolutePath() + "/.removed-XXXXXX");
    if (!staging.isValid()) { report("Cannot prepare the prefix folder for deletion."); return false; }
    staging.setAutoRemove(false);
    QStringList contents{filesToDelete};
    const QString records = base + "/.xetalproton-dependencies.json";
    if (filesToDelete != base && QFileInfo::exists(records)) contents.append(records);
    QStringList moved;
    auto staged = [&](const QString &file) { return staging.filePath(QFileInfo(file).fileName()); };
    auto restore = [&] {
        for (const auto &file : moved) {
            if (!QDir().rename(staged(file), file)) {
                report("Could not restore all prefix files. The remaining files are in " + staging.path());
                return;
            }
        }
        QDir().rmdir(staging.path());
    };
    for (const auto &file : contents) {
        if (!QDir().rename(file, staged(file))) {
            report("Cannot move the prefix files for removal."); restore(); return false;
        }
        moved.append(file);
    }
    if (!save(next)) { restore(); return false; }
    start(Remove, [retired = staging.path().toStdString()](auto &job) {
        job.report("Removing prefix files");
        std::error_code ec;
        fs::remove_all(retired, ec);
        TaskResult result;
        result.message = ec ? "Prefix removed from the list; some files remain at " + retired : "Prefix and its Windows files removed.";
        return result;
    });
    return true;
}
Shortcut *Controller::shortcut(const std::string &id) {
    for (auto &s:config.shortcuts) if (s.id==id) return &s;
    return nullptr;
}
bool Controller::addShortcut(const QString &path, bool run, const std::string &group) {
    if (current.empty()) { report("Create or select a prefix first."); return false; }
    if (!QFileInfo(path).isFile()) { report("Choose an existing Windows program or installer."); return false; }
    Shortcut s; s.id=new_id(); s.name=QFileInfo(path).completeBaseName().toStdString();
    s.exe=QFileInfo(path).absoluteFilePath().toStdString(); s.prefix=current;
    if (!group.empty()) {
        auto target = findId(config.library_groups, group);
        if (target == config.library_groups.end() || target->prefix != current) return false;
        s.library_group = group;
    }
    auto next=config; next.shortcuts.push_back(s); pinDefaults(next);
    if (!save(next)) return false;
    if (run) launchShortcut(s.id);
    return true;
}
bool Controller::updateShortcut(const Shortcut &s) {
    if (s.name.empty() || s.exe.empty()) { report("Enter a name and executable for this shortcut."); return false; }
    auto next=config;
    for (auto &entry:next.shortcuts) if (entry.id==s.id) {
        if(s.desktop.enabled) {
            const auto error=command(s).error;
            if(!error.empty()){report(q(error));return false;}
        }
        const bool changedPrefix = entry.prefix != s.prefix;
        entry=s;
        if (changedPrefix) entry.library_group.clear();
        pinDefaults(next);return save(next);
    }
    return false;
}
bool Controller::removeShortcut(const std::string &id) {
    auto next=config; std::erase_if(next.shortcuts,[&](const auto &s){return s.id==id;}); return save(next);
}
bool Controller::duplicateShortcut(const std::string &id) {
    const auto *s=shortcut(id); if (!s) return false;
    auto copy=*s; copy.id=new_id(); copy.name+=" (copy)";
    copy.desktop.enabled=false; // A duplicate must not take over the original's sign-in links.
    auto next=config; next.shortcuts.push_back(copy); return save(next);
}

std::string Controller::createGroup(const QString &title) {
    const auto name = title.trimmed().toStdString();
    if (current.empty() || name.empty()) return {};
    const auto id = new_id();
    auto next = config;
    next.library_groups.push_back({id, name, current});
    return save(next, Change::Library) ? id : std::string{};
}

bool Controller::renameGroup(const std::string &id, const QString &title) {
    const auto name = title.trimmed().toStdString();
    auto next = config;
    auto group = findId(next.library_groups, id);
    if (name.empty() || group == next.library_groups.end() || group->prefix != current) return false;
    if (group->title == name) return true;
    group->title = name;
    return save(next, Change::Library);
}

bool Controller::removeGroup(const std::string &id) {
    auto next = config;
    auto group = findId(next.library_groups, id);
    if (group == next.library_groups.end() || group->prefix != current) return false;
    next.library_groups.erase(group);
    for (auto &app : next.shortcuts)
        if (app.prefix == current && app.library_group == id) app.library_group.clear();
    return save(next, Change::Library);
}

bool Controller::moveGroup(const std::string &id, const std::string &before) {
    auto next = config;
    auto group = findId(next.library_groups, id);
    auto anchor = findId(next.library_groups, before);
    if (group == next.library_groups.end() || group->prefix != current) return false;
    if (!before.empty() && (anchor == next.library_groups.end() || anchor->prefix != current)) return false;
    if (group == anchor || group + 1 == anchor) return true;
    moveBefore(group, anchor);
    return save(next, Change::Library);
}

bool Controller::moveApp(const std::string &id, const std::string &group, const std::string &before) {
    auto next = config;
    auto app = findId(next.shortcuts, id);
    auto target = findId(next.library_groups, group);
    auto anchor = findId(next.shortcuts, before);
    if (app == next.shortcuts.end() || app->prefix != current) return false;
    if (!group.empty() && (target == next.library_groups.end() || target->prefix != current)) return false;
    if (!before.empty() && (anchor == next.shortcuts.end() || anchor->prefix != current || anchor->library_group != group)) return false;
    if (app->library_group == group && (app == anchor || app + 1 == anchor)) return true;
    app->library_group = group;
    moveBefore(app, anchor);
    return save(next, Change::Library);
}
LaunchSpec Controller::command(const Shortcut &s) const {
    const auto validation=Desktop::validate(s);
    if(!validation.isEmpty()){LaunchSpec result;result.error=validation.toStdString();return result;}
    const auto *p=proton(s.prefix,s.proton);
    if (!p) { LaunchSpec result; result.error="The selected Proton version is unavailable. Download it or choose an installed version."; return result; }
    auto result=build_launch(*p,s.prefix,s.exe,s.args,s.verb,s.use_runtime,s.env,s.custom_env,s.workdir,s.name);
    if(s.desktop.enabled && s.desktop.private_output) {
        result.private_output=true;result.env["PROTON_LOG"]="0";result.env["PROTON_DUMP_DEBUG_COMMANDS"]="0";result.env["WINEDEBUG"]="-all";
    }
    return result;
}
bool Controller::syncDesktopHandlers() {
    using J=nlohmann::json;
    J apps=J::array();
    for(const auto &s:config.shortcuts)if(s.desktop.enabled) {
        const auto spec=command(s);
        if(!spec.error.empty()){report("Settings saved; browser handler needs attention: "+q(spec.error));return false;}
        auto callback=spec.argv;
        if(!s.desktop.include_args)callback.resize(callback.size()-spec.app_argument_count);
        // A callback must never wait for the application it is authenticating to exit.
        auto environment=spec.env;environment["PROTON_VERB"]="run";
        J names=J::array();for(const auto &value:Desktop::schemes(s.desktop.schemes))names.push_back(value.toStdString());
        apps.push_back(J{{"id",s.id},{"name",s.name},{"schemes",names},{"argument",s.desktop.argument},
            {"make_default",s.desktop.make_default},{"private_output",s.desktop.private_output},
            {"argv",spec.argv},{"callback_argv",callback},{"env",spec.env},{"callback_env",environment},{"cwd",spec.cwd},{"prefix",s.prefix}});
    }
    if(apps.empty() && !QFileInfo::exists(Desktop::storage()+"/registry.json"))return true;
    const J request={{"root",Desktop::root().toStdString()},{"storage",Desktop::storage().toStdString()},
        {"config_home",qEnvironmentVariable("XDG_CONFIG_HOME",QDir::homePath()+"/.config").toStdString()},{"apps",apps}};
    QProcess process;process.start("python3",{Desktop::bridge(),"--sync"});
    if(!process.waitForStarted(3000)){report("Settings saved; could not start the browser handler helper.");return false;}
    process.write(QByteArray::fromStdString(request.dump()));process.closeWriteChannel();
    if(!process.waitForFinished(15000)){process.kill();process.waitForFinished();report("Settings saved; browser handler setup timed out. Save again to retry.");return false;}
    if(process.exitStatus()!=QProcess::NormalExit || process.exitCode()!=0){report("Settings saved; "+QString::fromUtf8(process.readAllStandardError()).trimmed());return false;}
    return true;
}
pid_t Controller::launch(const LaunchSpec &spec) {
    if (task==Remove) { report("Wait for tool removal to finish before launching."); return -1; }
    if (!spec.error.empty()) { report(q(spec.error)); return -1; }
    const auto pid=manager.start(spec); poll(); return pid;
}
pid_t Controller::launchShortcut(const std::string &id, const std::vector<std::string> &extra) {
    const auto *s=shortcut(id); if (!s) return -1;
    const auto selected=*s;const auto spec=command(selected);
    auto next=config; pinDefaults(next); if (next.prefix_proton!=config.prefix_proton && !save(next)) return -1;
    if(selected.desktop.enabled && !syncDesktopHandlers())return -1;
    auto managed=Desktop::managedLaunch(spec,selected);
    managed.argv.insert(managed.argv.end(),extra.begin(),extra.end());
    return launch(managed);
}
pid_t Controller::runTool(const std::string &exe, const std::string &args) {
    Shortcut s; s.prefix=current; s.exe=exe; s.args=args; s.verb="runinprefix"; s.name=exe;
    return launch(command(s));
}
pid_t Controller::runTaskManager(const std::string &id) {
    Shortcut tool;tool.prefix=current;tool.exe="taskmgr.exe";tool.verb="runinprefix";tool.name="Task Manager";
    if(const auto *selected=shortcut(id)) {
        tool.prefix=selected->prefix;tool.proton=selected->proton;tool.use_runtime=selected->use_runtime;
    }
    return launch(command(tool));
}
pid_t Controller::forceStopPrefix() {
    const auto *p=proton(current); if (!p) { report("Select an installed Proton version first."); return -1; }
    std::string server=p->dir+"/files/bin/wineserver";
    if (!util::file_exists(server)) server=p->dir+"/dist/bin/wineserver";
    return launch(build_launch(*p,current,server,"-k","run",true,{{"@native","1"}},"",util::home_dir(),"Stop prefix wineserver"));
}
bool Controller::exportScript(const std::string &id,const QString &path) {
    const auto *s=shortcut(id); if (!s) return false;
    QSaveFile file(path); file.setDirectWriteFallback(false);
    const auto content=QByteArray::fromStdString("#!/bin/sh\n# Resolve current Proton settings on every launch.\nexec python3 "+
        util::shell_quote((Desktop::root()+"/control_panel/launch.py").toStdString())+" --proton-launch "+
        util::shell_quote(id)+" -- \"$@\"\n");
    if (!file.open(QIODevice::WriteOnly) || file.write(content)!=content.size() || !file.commit()) { report("Could not export the launch script."); return false; }
    QFile::setPermissions(path,QFileDevice::ReadOwner|QFileDevice::WriteOwner|QFileDevice::ExeOwner);
    report("Launch script exported."); return true;
}

bool Controller::syncShortcutLinks(const std::string &id,const QString &destination) {
    using J=nlohmann::json;
    const auto directory=QFileInfo(q(config_path())).absolutePath();
    QFile registry(directory+"/shortcut-links.json");
    if(id.empty() && !registry.exists())return true;
    J links=J::object();
    if(registry.open(QIODevice::ReadOnly)) {
        try {links=J::parse(registry.readAll().toStdString()).value("links",J::object());}
        catch(const std::exception &e){report("Could not read saved Proton launchers: "+q(e.what()));return false;}
    }
    J apps=J::array();
    for(const auto &s:config.shortcuts) {
        QString icon;
        if(s.id==id || links.contains(s.id)) {
            const auto source=q(s.icon_override.empty()?s.exe:s.icon_override);
            const QFileInfo file(source);
            const auto key=QCryptographicHash::hash((source+":"+QString::number(file.size())+":"+
                QString::number(file.lastModified().toMSecsSinceEpoch())).toUtf8(),QCryptographicHash::Sha256).toHex();
            const auto target=directory+"/shortcut-icons/"+key+".png";
            if(QFileInfo::exists(target))icon=target;
            else {
                IconImage image;
                if(load_icon_for_exe(source.toStdString(),image) && image.valid()) {
                    QDir().mkpath(QFileInfo(target).absolutePath());
                    if(QImage(image.rgba.data(),image.w,image.h,image.w*4,QImage::Format_RGBA8888).save(target))icon=target;
                }
            }
        }
        apps.push_back(J{{"id",s.id},{"name",s.name},{"icon",icon.toStdString()}});
    }
    J request={{"root",Desktop::root().toStdString()},{"config",config_path()},{"apps",apps}};
    if(!id.empty())request["send"]={{"id",id},{"destination",destination.toStdString()},
        {"directory",QStandardPaths::writableLocation(QStandardPaths::DesktopLocation).toStdString()}};
    auto helper=Desktop::root()+"/control_panel/proton/shortcut_links.py";
    if(!QFileInfo::exists(helper))helper=QString::fromUtf8(XETAL_PROTON_LINKS_PATH);
    QProcess process;process.start("python3",{helper});
    if(!process.waitForStarted(3000)){report("Could not start the Proton shortcut helper.");return false;}
    process.write(QByteArray::fromStdString(request.dump()));process.closeWriteChannel();
    if(!process.waitForFinished(15000)){process.kill();process.waitForFinished();report("Proton shortcut update timed out.");return false;}
    if(process.exitStatus()!=QProcess::NormalExit || process.exitCode()!=0){report(QString::fromUtf8(process.readAllStandardError()).trimmed());return false;}
    if(!id.empty())report(destination=="desktop"?"Shortcut sent to the desktop. It follows this app's saved Proton settings.":
        "Added to Start Menu favorites. It follows this app's saved Proton settings.");
    return true;
}
void Controller::stopProcess(pid_t pid,bool force) {
    const auto list=manager.snapshot();
    if (std::any_of(list.begin(),list.end(),[&](const auto &p){return p.pid==pid && p.running;})) {
        if (dependencyJobs.count(pid)) dependencyJobs[pid].stopped=true;
        manager.kill(pid,force);
    }
}
void Controller::start(Task kind,std::function<TaskResult(downloads::Job &)> work) {
    if (busy()) return;
    task=kind; job=std::make_shared<downloads::Job>(); phase="Starting"; done=total=0;
    { std::lock_guard<std::mutex> lock(progressMutex); progressPhase="Starting"; progressDone=progressTotal=0; }
    job->progress=[this](const auto &p,uint64_t d,uint64_t t) { std::lock_guard<std::mutex> lock(progressMutex); progressPhase=p; progressDone=d; progressTotal=t; };
    future=std::async(std::launch::async,[job=job,work]{return work(*job);}); emit taskChanged();
}
void Controller::loadReleases(int number) {
    if (busy()) return;
    const auto p=toolstore::provider(provider); requestedPage=number;
    start(Catalog,[p,number](auto &job){TaskResult r; r.page=toolstore::releases(p,number,job); return r;});
}
void Controller::installRelease(const toolstore::Release &release) {
    if (busy()) return;
    auto next=config; pinDefaults(next);
    if (next.prefix_proton!=config.prefix_proton && !save(next)) return;
    start(Install,[release](auto &job){TaskResult r; r.message="Installed "+toolstore::install(release,job).name+". Select it for a prefix when ready."; return r;});
}
std::vector<std::string> Controller::protectedTools() const {
    std::vector<std::string> paths;
    for (const auto &[prefix,path]:config.prefix_proton) if (!path.empty()) paths.push_back(path);
    for (const auto &s:config.shortcuts) if (!s.proton.empty()) paths.push_back(s.proton);
    for (const auto &p:prefixes) if (const auto *version=proton(p.path)) paths.push_back(version->dir);
    return paths;
}
void Controller::installLatest(const std::string &providerId) {
    if (busy()) return;
    if (toolstore::provider(providerId).kind == toolstore::Kind::Proton) {
        auto next = config;
        pinDefaults(next);
        if (next.prefix_proton != config.prefix_proton && !save(next)) return;
    }
    start(Install, [providerId](auto &job) {
        TaskResult result;
        result.message = "Installed " + toolstore::install_latest(providerId, job).name + ".";
        return result;
    });
}
bool Controller::removeTool(const toolstore::Installation &installation) {
    if (busy()) return false;
    for (const auto &p:prefixes) if (dependencies::busy(p.path)) { report("Close Proton programs before removing a tool."); return false; }
    for (const auto &p:manager.snapshot()) if (p.running) { report("Close Proton programs before removing a tool."); return false; }
    const auto paths=protectedTools();
    start(Remove,[installation,paths](auto &){toolstore::remove(installation,paths); TaskResult r; r.message="Removed "+installation.name+". Prefixes and Windows applications were kept."; return r;}); return true;
}
void Controller::checkUpdates() { start(Updates,[](auto &job){TaskResult r; r.updates=toolstore::check_updates(job); return r;}); }
void Controller::cancel() { if (job && task!=Remove) job->cancelled=true; }
bool Controller::installDependency(const std::string &verb) {
    const auto *p=proton(current); if (!p) { report("Choose an installed Proton version first."); return false; }
    try {
        const auto status=dependencies::status(current);
        if (status.installed.count(verb)) { report("This component is already recorded as installed."); return false; }
        const auto spec=dependencies::build_install(*p,current,verb,status.failures.count(verb));
        const auto pid=launch(spec); if (pid<=0) return false;
        dependencyJobs[pid]={current,verb,false};
        dependencies::record_result(current,verb,"Installation has not finished. Retry if interrupted.");
        return true;
    } catch (const std::exception &e) { report(q(e.what())); return false; }
}
void Controller::poll() {
    if (busy()) {
        { std::lock_guard<std::mutex> lock(progressMutex); phase=q(progressPhase); done=progressDone; total=progressTotal; }
        emit taskChanged();
        if (future.wait_for(std::chrono::milliseconds(0))==std::future_status::ready) {
            try {
                auto result=future.get();
                if (task==Catalog) {
                    if (requestedPage==1) releases.clear();
                    for (auto &r:result.page.releases) if (std::none_of(releases.begin(),releases.end(),[&](const auto &v){return v.url==r.url;})) releases.push_back(std::move(r));
                    page=requestedPage; more=result.page.has_more;
                    report(q(result.page.notice.empty() ? (releases.empty() ? "No downloadable releases on this page. Try older releases." : "Releases loaded.") : result.page.notice));
                } else if (task==Updates) {
                    updates=std::move(result.updates.updates); updateNotice=q(result.updates.notice);
                    report(updates.empty() ? (updateNotice.isEmpty() ? "No newer matching releases found." : "Some update checks failed; review Updates and retry.") : QString::number(updates.size())+" updates available.");
                } else report(q(result.message));
            } catch (const std::exception &e) { report(q(e.what())+(task==Install ? "\nRetry the same download to resume recoverable data." : "")); }
            job.reset(); task=None;
            try { scan(); } catch (const std::exception &e) { report(q(e.what())); }
            std::erase_if(updates,[&](const auto &u){return std::any_of(installed.begin(),installed.end(),[&](const auto &i){return i.id==toolstore::installation_id(u.release);});});
            emit changed(); emit taskChanged();
        }
    }
    processes=manager.snapshot();
    for (const auto &p:processes) if (!p.running && dependencyJobs.count(p.pid)) {
        const auto job=dependencyJobs[p.pid];
        std::string error=job.stopped ? "Installer stopped. Review the log and retry." : p.exit_code ? "Installer exited with code "+std::to_string(p.exit_code)+". Review the log." : "";
        try {
            dependencies::record_result(job.prefix,job.verb,error);
            if (error.empty() && !dependencies::status(job.prefix).installed.count(job.verb)) {
                error="Installer finished without recording the component. Review the log.";
                dependencies::record_result(job.prefix,job.verb,error);
            }
        } catch (const std::exception &e) { error=e.what(); }
        report(q(job.verb+": "+(error.empty() ? "Installed." : error))); dependencyJobs.erase(p.pid); emit changed();
    }
    for (const auto &text:manager.drain_messages()) report(q(text));
    if (!processes.empty()) emit processChanged();
}
}
