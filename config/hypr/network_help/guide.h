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

namespace FusionNetworkHelp {
inline QUrl url(const QString &profile, const QString &section = QStringLiteral("windows")) {
    auto result = QUrl::fromLocalFile(QDir(profile).absoluteFilePath(FusionI18n::messages().isEmpty() ? "network_help/index.html" : "network_help/index.pt_BR.html"));
    result.setFragment(section);
    return result;
}
inline QProcess *open(QWidget *parent, const QString &profile, const QString &section = QStringLiteral("windows")) {
    const auto target = url(profile, section);
    if (!QFileInfo::exists(target.toLocalFile())) {
        QMessageBox::information(parent, QObject::tr("Network Sharing Help"),
            QObject::tr("The local sharing guide is missing.\n\n%1")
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
        if (owner) QMessageBox::information(owner, QObject::tr("Network Sharing Help"),
            QObject::tr("Could not open the sharing guide. Check your default web browser in Fusion Settings → Default Apps.\n\n%1")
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
