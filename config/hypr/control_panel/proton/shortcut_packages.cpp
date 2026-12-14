#include "shortcut_packages.h"
#include "desktop.h"
#include "src/steam.h"
#include "../terminal_exit.h"
#include "../../language/translation.hpp"
#include <QDesktopServices>
#include <QFileInfo>
#include <QJsonDocument>
#include <QMessageBox>
#include <QStandardPaths>
#include <QUrl>

namespace XetalProton {
using FusionI18n::text;

static QString packageHelper() {
    const auto installed = Desktop::root() + "/control_panel/proton/shortcut_packages.py";
    return QFileInfo(installed).isFile() ? installed : QStringLiteral(XETAL_PROTON_PACKAGES_PATH);
}

static const QHash<QString, QString> names{
    {"gamescope", "Gamescope"}, {"mangohud", "MangoHud"}, {"gamemode", "GameMode"},
    {"vkbasalt", "vkBasalt"}, {"obs-vkcapture", "OBS Vulkan Capture"}, {"steam", "Steam"}
};

ShortcutPackages::ShortcutPackages(QObject *parent) : QObject(parent) {
    connect(&query, qOverload<int, QProcess::ExitStatus>(&QProcess::finished), this, [this](int code, QProcess::ExitStatus exit) {
        states = QJsonDocument::fromJson(query.readAllStandardOutput()).object();
        error = QString::fromUtf8(query.readAllStandardError()).trimmed();
        if (exit != QProcess::NormalExit || code || states.isEmpty()) {
            states = {};
            if (error.isEmpty()) error = text("Could not check installed packages.");
        }
        emit changed();
        if (checkAgain) refresh();
    });
    connect(&query, &QProcess::errorOccurred, this, [this](QProcess::ProcessError failure) {
        if (failure != QProcess::FailedToStart) return;
        states = {};
        error = query.errorString();
        emit changed();
    });
}

void ShortcutPackages::refresh() {
    if (query.state() != QProcess::NotRunning) {
        checkAgain = true;
        return;
    }
    checkAgain = false;
    eacInstalled = !eac_runtime().empty();
    query.start("python3", {packageHelper(), "status"});
}

QPushButton *ShortcutPackages::button(const QString &package, QWidget *parent, bool optional) {
    auto *action = new QPushButton(parent);
    action->setObjectName("protonInstall_" + package);
    action->setAutoDefault(false);
    const bool eac = package == "eac";
    const QString id = eac ? QStringLiteral("steam") : package;
    auto hasSteamHandler = [] {
        return !QStandardPaths::findExecutable("steam").isEmpty() ||
               !QStandardPaths::locate(QStandardPaths::ApplicationsLocation, "com.valvesoftware.Steam.desktop").isEmpty();
    };
    auto update = [this, action, id, eac, optional, hasSteamHandler] {
        const auto state = states.value(id).toString();
        const auto name = names.value(id);
        QString label, tip;
        bool enabled = false;
        if (eac && eacInstalled) {
            label = text("%1 installed").arg("EAC runtime");
        } else if (eac && (hasSteamHandler() || state == "installed")) {
            label = text("Install EAC runtime");
            tip = text("Open the Proton EasyAntiCheat Runtime installer in Steam.");
            enabled = true;
        } else if (installing == id) {
            label = text("Installing %1…").arg(name);
        } else if (state == "installed") {
            label = text("%1 installed").arg(name);
        } else if (state == "needs32") {
            label = text("%1 installed · Add 32-bit support").arg(name);
            tip = text("Install the missing 32-bit library for older games.");
            enabled = installing.isEmpty();
        } else if (state == "missing") {
            label = (optional ? text("Install %1 (optional)") : text("Install %1")).arg(name);
            tip = eac ? text("Install Steam to download the Proton EasyAntiCheat Runtime.")
                      : text("Open the package installer in a terminal.");
            enabled = installing.isEmpty();
        } else if (!error.isEmpty()) {
            label = text("Check %1 again").arg(name);
            tip = error;
            enabled = true;
        } else {
            label = text("Checking %1…").arg(name);
        }
        action->setText(label);
        action->setEnabled(enabled);
        action->setToolTip(tip);
    };
    connect(this, &ShortcutPackages::changed, action, update);
    update();
    connect(action, &QPushButton::clicked, this, [this, action, id, eac, hasSteamHandler] {
        if (eac && (hasSteamHandler() || states.value(id).toString() == "installed")) {
            const QString url = "steam://install/1826330";
            if (!QProcess::startDetached("steam", {url}) && !QDesktopServices::openUrl(QUrl(url))) {
                QMessageBox::warning(action, text("Steam"), text("Could not open the runtime installer in Steam."));
                return;
            }
            // Steam can finish while the editor stays in the foreground.
            auto *timer = action->findChild<QTimer *>();
            if (!timer) {
                timer = new QTimer(action);
                connect(timer, &QTimer::timeout, action, [this, timer] {
                    if (eac_runtime().empty()) return;
                    timer->stop();
                    eacInstalled = true;
                    emit changed();
                });
            }
            timer->start(3000);
        } else if (states.value(id).toString().isEmpty()) {
            refresh();
        } else {
            install(id, action);
        }
    });
    return action;
}

void ShortcutPackages::install(const QString &package, QWidget *parent) {
    if (!installing.isEmpty()) return;
    qint64 pid;
    const auto terminal = Desktop::root() + "/control_panel/terminal.py";
    if (!QProcess::startDetached(terminal, {"-e", "python3", packageHelper(), "install", package}, {}, &pid)) {
        QMessageBox::warning(parent, text("Package installation"), text("Could not open the installation terminal."));
        return;
    }
    installing = package;
    emit changed();
    TerminalExit::watch(this, pid, [this] {
        installing.clear();
        refresh();
    });
}
}
