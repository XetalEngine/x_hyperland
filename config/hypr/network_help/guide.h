#pragma once
#include <QCoreApplication>
#include "../language/translation.hpp"
#include <QDir>
#include <QFileInfo>
#include <QMessageBox>
#include <QPointer>
#include <QProcess>
#include <QProcessEnvironment>
#include <QUrl>
#include <QUrlQuery>

namespace FusionNetworkHelp {
inline QUrl url(const QString &profile, const QString &section = QStringLiteral("windows")) {
    const QDir guide(QDir(profile).filePath("network_help"));
    const bool drive = section == QStringLiteral("google-drive");
    const QString page = drive ? QStringLiteral("google-drive") : QStringLiteral("index");
    const QString local = page + "." + FusionI18n::activeLanguage() + ".html";
    auto result = QUrl::fromLocalFile(guide.absoluteFilePath(guide.exists(local) ? local : page + ".html"));
    if (!drive) result.setFragment(section);
    return result;
}
inline QProcess *open(QWidget *parent, const QString &profile, const QString &section = QStringLiteral("windows"),
                      const QString &driveProject = {}, const QString &driveStep = {}) {
    auto target = url(profile, section);
    if (section == QStringLiteral("google-drive") && !driveProject.isEmpty()) target.setFragment("project=" + driveProject);
    if (section == QStringLiteral("google-drive") && !driveStep.isEmpty()) {
        // A normal anchor still works with JavaScript disabled. The page also
        // accepts the older #project= hint used by the full-guide button.
        target.setFragment(driveStep);
        if (!driveProject.isEmpty()) {
            QUrlQuery query;
            query.addQueryItem("project", driveProject);
            target.setQuery(query);
        }
    }
    if (!QFileInfo::exists(target.toLocalFile())) {
        QMessageBox::information(parent, QObject::tr("Network Help"),
            QObject::tr("The local help page is missing.\n\n%1")
                .arg(target.toLocalFile()));
        return nullptr;
    }
    // Launch the complete URI through the desktop's MIME association. The
    // Wayland QDesktopServices path can acknowledge a request without opening
    // the local HTML document. Preserve its section and report launch errors.
    // xdg-open can stay alive until the browser closes. Keep this self-cleaning
    // launcher outside the panel's pending-work tree so Help does not prevent
    // RAM Cache from releasing a closed panel. The browser outlives its caller.
    auto *process = new QProcess;
    process->setObjectName("networkHelpOpener");
    auto environment = QProcessEnvironment::systemEnvironment();
    for (const auto &key : {"HL_INITIAL_WORKSPACE_TOKEN", "XDG_ACTIVATION_TOKEN", "DESKTOP_STARTUP_ID"}) environment.remove(key);
    process->setProcessEnvironment(environment);
    process->setStandardInputFile(QProcess::nullDevice());
    process->setStandardOutputFile(QProcess::nullDevice());
    process->setStandardErrorFile(QProcess::nullDevice());
    const QPointer<QWidget> owner(parent);
    auto failed = [process, owner, target] {
        if (process->property("reported").toBool()) return;
        process->setProperty("reported",true);
        if (owner) QMessageBox::information(owner, QObject::tr("Network Help"),
            QObject::tr("Could not open the help page. Check your default web browser in Fusion Settings → Default Apps.\n\n%1")
                .arg(target.toLocalFile()));
    };
    QObject::connect(process,&QProcess::errorOccurred,process,[process,failed](QProcess::ProcessError error) {
        failed(); if (error==QProcess::FailedToStart) process->deleteLater();
    });
    QObject::connect(process,qOverload<int,QProcess::ExitStatus>(&QProcess::finished),process,
        [process,failed](int code,QProcess::ExitStatus status) {
            if (code!=0 || status!=QProcess::NormalExit) failed();
            process->deleteLater();
        });
    process->start("xdg-open",{target.toString(QUrl::FullyEncoded)});
    return process;
}
}
