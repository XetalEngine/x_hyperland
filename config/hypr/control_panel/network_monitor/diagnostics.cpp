#include "diagnostics.h"
#include "route_hops.h"
#include <QFontDatabase>
#include <QHostAddress>
#include <QSocketNotifier>
#include <QStandardPaths>
#include <QtWidgets>
#include <cerrno>
#include <cstdlib>
#include <fcntl.h>
#include <unistd.h>

namespace {
QString t(const char *source) { return QCoreApplication::translate("NetworkMonitor", source); }
}

PeerDiagnostics::PeerDiagnostics(QWidget *parent) : QWidget(parent), process(this), deadline(this) {
    auto *layout = new QVBoxLayout(this);
    layout->setContentsMargins(0, 0, 0, 0);
    auto *bar = new QHBoxLayout;
    bar->addWidget(new QLabel(t("Diagnostics")), 1);
    view = new QComboBox;
    view->setAccessibleName(t("Diagnostics"));
    view->setObjectName("monitorDiagnosticView");
    view->addItems({t("Command output"), t("Route hops")});
    view->hide();
    bar->addWidget(view);
    auto *cancel = new QPushButton(QIcon::fromTheme("media-playback-stop"), t("Stop"));
    cancel->setObjectName("monitorStopDiagnostic");
    cancel->setEnabled(false);
    bar->addWidget(cancel);
    auto *clear = new QPushButton(QIcon::fromTheme("edit-clear"), t("Clear output"));
    clear->setObjectName("monitorClearOutput");
    clear->setEnabled(false);
    bar->addWidget(clear);
    layout->addLayout(bar);
    output = new QPlainTextEdit;
    output->setObjectName("monitorDiagnosticOutput");
    output->setAccessibleName(t("Diagnostics"));
    output->setReadOnly(true);
    output->setLineWrapMode(QPlainTextEdit::NoWrap);
    output->setMaximumBlockCount(1200);
    const auto font = QFontDatabase::systemFont(QFontDatabase::FixedFont);
    output->setFont(font);
    output->setStyleSheet("QPlainTextEdit#monitorDiagnosticOutput {font-family: \"" + font.family() + "\", monospace;}");
    output->document()->setDefaultFont(font);
    output->setMinimumHeight(QFontMetrics(font).lineSpacing() * 3 + 14);
    output->setPlaceholderText(t("Right-click a connection to ping its address or trace its route."));
    pages = new QStackedWidget;
    pages->addWidget(output);
    route = new RouteHops;
    pages->addWidget(route);
    layout->addWidget(pages, 1);
    connect(view, qOverload<int>(&QComboBox::currentIndexChanged), pages, &QStackedWidget::setCurrentIndex);
    connect(output, &QPlainTextEdit::textChanged, this, [this, clear] {
        clear->setEnabled(!output->document()->isEmpty());
    });
    connect(clear, &QPushButton::clicked, this, [this] {
        if (running()) readOutput(false);
        pending.clear();
        partialShown = false;
        output->clear();
        route->clear();
    });
    connect(cancel, &QPushButton::clicked, this, &PeerDiagnostics::stop);
    process.setProcessChannelMode(QProcess::MergedChannels);
    process.setStandardInputFile(QProcess::nullDevice());
    connect(&process, &QProcess::stateChanged, this, [cancel](QProcess::ProcessState state) {
        cancel->setEnabled(state != QProcess::NotRunning);
    });
    connect(&process, &QProcess::readyReadStandardOutput, this, [this] { readOutput(false); });
    connect(&process, &QProcess::errorOccurred, this, [this](QProcess::ProcessError error) {
        if (error == QProcess::FailedToStart) {
            deadline.stop();
            closeTerminal();
            if (activeTest == Test::TraceRoute) route->finish(process.errorString(), false);
            output->appendPlainText(process.errorString());
            view->setCurrentIndex(0);
        }
    });
    connect(&process, qOverload<int, QProcess::ExitStatus>(&QProcess::finished), this, [this](int code, QProcess::ExitStatus exit) {
        deadline.stop();
        readOutput(true);
        closeTerminal();
        const bool completed = stopped.isEmpty() && exit == QProcess::NormalExit && code == 0;
        const auto status = !stopped.isEmpty() ? stopped : completed ? t("Finished") : t("Exit code %1").arg(code);
        output->appendPlainText(status);
        if (activeTest == Test::TraceRoute) {
            route->finish(status, completed);
            if (!route->hasHops() && stopped.isEmpty()) view->setCurrentIndex(0);
        }
    });
    deadline.setSingleShot(true);
    connect(&deadline, &QTimer::timeout, this, [this] {
        if (running()) {
            stopped = t("Timed out");
            process.kill();
        }
    });
}

PeerDiagnostics::~PeerDiagnostics() {
    disconnect(&process, nullptr, this, nullptr);
    if (running()) {
        process.kill();
        process.waitForFinished(1000);
    }
    closeTerminal();
}
bool PeerDiagnostics::running() const { return process.state() != QProcess::NotRunning; }
void PeerDiagnostics::stop() {
    if (running()) {
        stopped = t("Stopped");
        process.kill();
    }
}
bool PeerDiagnostics::openTerminal() {
    // tracepath buffers a whole block on a pipe. A PTY makes both trace tools flush each hop.
    masterFd = ::posix_openpt(O_RDWR | O_NOCTTY | O_CLOEXEC | O_NONBLOCK);
    char path[256];
    if (masterFd < 0 || ::grantpt(masterFd) || ::unlockpt(masterFd) || ::ptsname_r(masterFd, path, sizeof(path)) ||
        (slaveFd = ::open(path, O_RDWR | O_NOCTTY | O_CLOEXEC)) < 0) {
        closeTerminal();
        return false;
    }
    // Keep the slave open until the final drain, including while QProcess is starting.
    process.setStandardOutputFile(QString::fromLocal8Bit(path), QIODevice::Append);
    terminal = new QSocketNotifier(masterFd, QSocketNotifier::Read, this);
    connect(terminal, &QSocketNotifier::activated, this, [this] { readOutput(false); });
    return true;
}

void PeerDiagnostics::closeTerminal() {
    if (terminal) {
        terminal->setEnabled(false);
        terminal->deleteLater();
        terminal = nullptr;
    }
    if (slaveFd >= 0) ::close(slaveFd);
    if (masterFd >= 0) ::close(masterFd);
    slaveFd = masterFd = -1;
    process.setStandardOutputFile({});
}

void PeerDiagnostics::showLine(const QByteArray &bytes, bool complete) {
    const auto line = QString::fromLocal8Bit(bytes);
    if (partialShown) {
        QTextCursor cursor(output->document());
        cursor.movePosition(QTextCursor::End);
        cursor.movePosition(QTextCursor::StartOfBlock, QTextCursor::KeepAnchor);
        cursor.insertText(line);
    } else {
        output->appendPlainText(line);
    }
    partialShown = !complete;
    if (activeTest == Test::TraceRoute) route->acceptLine(line, complete);
}

void PeerDiagnostics::readOutput(bool finished) {
    if (masterFd >= 0) {
        char buffer[8192];
        ssize_t count;
        do {
            count = ::read(masterFd, buffer, sizeof(buffer));
            if (count > 0) pending.append(buffer, int(count));
        } while (count > 0 || (count < 0 && errno == EINTR));
    } else {
        pending += process.readAllStandardOutput();
    }
    int newline;
    while ((newline = pending.indexOf('\n')) >= 0) {
        const int length = newline > 0 && pending.at(newline - 1) == '\r' ? newline - 1 : newline;
        showLine(pending.left(length), true);
        pending.remove(0, newline + 1);
    }
    if (!pending.isEmpty()) {
        // Some traceroute versions flush a measured hop, then write its newline only at the next hop.
        auto fragment = pending;
        if (fragment.endsWith('\r')) fragment.chop(1);
        showLine(fragment, finished);
        if (finished) pending.clear();
    }
}
void PeerDiagnostics::run(Test test, const QString &address, const QString &adapter) {
    QHostAddress ip;
    if (running() || !ip.setAddress(address)) return;
    const bool ipv6 = ip.protocol() == QAbstractSocket::IPv6Protocol;
    if (ipv6 && ip.scopeId().isEmpty() && (ip.isLinkLocal() || ip.isMulticast()))
        ip.setScopeId(adapter);
    const bool trace = test == Test::TraceRoute;
    activeTest = test;
    pending.clear();
    partialShown = false;
    if (trace) {
        route->begin(ip, adapter);
        view->show();
    }
    view->setCurrentIndex(trace ? 1 : 0);
    if (!output->document()->isEmpty()) output->appendPlainText(QString());
    output->appendPlainText((trace ? t("Trace route") : t("Ping")) + " · " + ip.toString());
    auto program = QStandardPaths::findExecutable(trace ? "traceroute" : "ping");
    QStringList args{ipv6 ? "-6" : "-4", "-n"};
    if (!trace) {
        args << "-c" << "4" << "-W" << "2" << "-w" << "10";
    } else if (!program.isEmpty()) {
        args << "-q" << "1" << "-w" << "2" << "-m" << "30";
    } else {
        program = QStandardPaths::findExecutable("tracepath");
        args << "-m" << "30";
    }
    if (program.isEmpty()) {
        const auto message = t("Install %1 from Control Panel → Software.").arg(trace ? "traceroute" : "iputils (ping)");
        output->appendPlainText(message);
        if (trace) route->finish(message, false);
        view->setCurrentIndex(0);
        return;
    }
    args << ip.toString();
    auto environment = QProcessEnvironment::systemEnvironment();
    if (trace) {
        environment.insert("LC_ALL", "C");
        if (!openTerminal()) {
            const auto stdbuf = QStandardPaths::findExecutable("stdbuf");
            if (!stdbuf.isEmpty()) {
                args = QStringList{"-o0", "-e0", program} + args;
                program = stdbuf;
            }
        }
    }
    process.setProcessEnvironment(environment);
    stopped.clear();
    deadline.start(trace ? 90000 : 12000);
    process.start(program, args);
}
