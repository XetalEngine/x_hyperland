#include "monitor.h"
#include "connections.h"
#include "diagnostics.h"
#include <QCryptographicHash>
#include <QNetworkInterface>
#include <QProcess>
#include <QStandardPaths>
#include <QtWidgets>
#include <unistd.h>

namespace {
const QString service = "hyperfusion-network-monitor";
const QString helper = "/usr/local/libexec/" + service;
const QString ruleFile = "/var/lib/" + service + "/rules.json";
QString t(const char *value) { return QCoreApplication::translate("NetworkMonitor", value); }
QByteArray script(const QString &file) {
    QFile src(":/network-monitor/" + file + ".py");
    if (!src.open(QIODevice::ReadOnly))
        return {};
    return src.readAll();
}
QLabel *label(const QString &value = {}) {
    auto *l = new QLabel(value);
    l->setTextFormat(Qt::PlainText);
    l->setWordWrap(true);
    return l;
}
QPushButton *button(const char *caption, const char *icon, const QString &hint = {}) {
    auto *b = new QPushButton(QIcon::fromTheme(icon), t(caption));
    if (!hint.isEmpty())
        b->setToolTip(hint);
    return b;
}
QString shownDirection(const QString &d) {
    return d == "both" ? t("In and out") : d == "in" ? t("In") : t("Out");
}
QJsonObject document(const QJsonArray &rows) { return {{"version", 1}, {"rules", rows}}; }
QString timestamp(const QJsonValue &value) {
    return QDateTime::fromMSecsSinceEpoch(qint64(value.toDouble())).toString("yyyy-MM-dd HH:mm:ss");
}
QTableWidget *grid(const QStringList &headers) {
    auto *table = new QTableWidget(0, headers.size());
    table->setHorizontalHeaderLabels(headers);
    table->setSelectionBehavior(QAbstractItemView::SelectRows);
    table->setEditTriggers(QAbstractItemView::NoEditTriggers);
    table->setAlternatingRowColors(true);
    table->setShowGrid(false);
    table->verticalHeader()->hide();
    table->horizontalHeader()->setStretchLastSection(true);
    table->setWordWrap(false);
    return table;
}
void cells(QTableWidget *table, int row, const QStringList &values) {
    for (int c = 0; c < values.size(); ++c) {
        auto *item = new QTableWidgetItem(values[c]);
        item->setToolTip(values[c]);
        table->setItem(row, c, item);
    }
}
// Every privileged invocation is explicit. No shell or user-writable script path is used.
void launch(QProcess *p, const QStringList &arguments, bool privileged) {
    if (privileged && geteuid() != 0) {
        p->start("pkexec", QStringList{"--disable-internal-agent", "/usr/bin/python3", "-I"} + arguments);
    } else {
        p->start("/usr/bin/python3", QStringList{"-I"} + arguments);
    }
}
QStringList embedded(const char *name, const QStringList &arguments) {
    return QStringList{"-c", QString::fromUtf8(script(name))} + arguments;
}
QByteArray errors(QProcess *p) { return p->property("errors").toByteArray(); }
QProcess *process(QWidget *parent) {
    auto *p = new QProcess(parent);
    QObject::connect(p, &QProcess::readyReadStandardError, p,
                     [p] { p->setProperty("errors", (errors(p) + p->readAllStandardError()).right(2048)); });
    return p;
}
QString failure(QProcess *p, int code) {
    if (code == 126)
        return t("Authentication cancelled.");
    if (code == 127)
        return t("Administrator authentication was unavailable or denied.");
    auto message = QString::fromUtf8(errors(p) + p->readAllStandardError()).trimmed();
    return message.isEmpty() ? p->errorString() : message;
}
void lines(QProcess *p, const std::function<void(const QJsonObject &)> &receive) {
    while (p->canReadLine()) {
        auto obj = QJsonDocument::fromJson(p->readLine()).object();
        if (!obj.isEmpty())
            receive(obj);
    }
}
QByteArray firewallHash() {
    static const auto digest =
        QCryptographicHash::hash(script("firewall"), QCryptographicHash::Sha256).toHex();
    return digest;
}
bool installed() {
    QFile f(helper);
    if (!f.open(QIODevice::ReadOnly) || f.size() > 262144)
        return false;
    return QCryptographicHash::hash(f.readAll(), QCryptographicHash::Sha256).toHex() == firewallHash() &&
           !QStandardPaths::findExecutable("nft", {"/usr/sbin", "/usr/bin", "/sbin", "/bin"}).isEmpty() &&
           QFileInfo::exists("/etc/systemd/system/multi-user.target.wants/" + service + ".service") &&
           QFileInfo::exists("/etc/systemd/system/timers.target.wants/" + service + "-refresh.timer");
}
} // namespace

NetworkMonitor::NetworkMonitor(QWidget *parent) : QWidget(parent) {
    setObjectName("networkMonitorSubTab");
    auto *layout = new QVBoxLayout(this);
    layout->setContentsMargins(8, 8, 8, 4);
    tabs = new QTabWidget;
    tabs->setObjectName("monitorTabs");
    layout->addWidget(tabs);
    tabs->addTab(trafficPage(), QIcon::fromTheme("network-transmit-receive"), t("Live connections"));
    tabs->addTab(rulesPage(), QIcon::fromTheme("security-high"), t("Block rules"));
    tabs->addTab(historyPage(), QIcon::fromTheme("view-history"), t("Blocked connections"));
    connect(tabs, &QTabWidget::currentChanged, this, [this](int index) {
        if (index == 1)
            refreshRules();
        if (index == 2 && isVisible())
            startJournal(false);
        else
            stopJournal();
    });
    auto *timer = new QTimer(this);
    timer->setInterval(5000);
    connect(timer, &QTimer::timeout, this, [this] {
        if (isVisible() && tabs->currentIndex() == 1 && !mutation)
            refreshRules();
    });
    timer->start();
    listAdapters();
    updateCounts();
    inspect();
}
NetworkMonitor::~NetworkMonitor() {
    for (QProcess *p : {captureJob.data(), journal.data(), lookup.data(), mutation.data()}) {
        if (!p)
            continue;
        disconnect(p, nullptr, this, nullptr);
        p->closeWriteChannel();
        if (p == lookup)
            p->kill();
        // A running authorized transaction may finish even if the user leaves Control Panel.
        p->setParent(qApp);
        connect(p, qOverload<int, QProcess::ExitStatus>(&QProcess::finished), p, &QObject::deleteLater);
        if (p->state() == QProcess::NotRunning)
            p->deleteLater();
    }
}
void NetworkMonitor::showEvent(QShowEvent *event) {
    QWidget::showEvent(event);
    window()->installEventFilter(this);
    refresh();
    if (tabs->currentIndex() == 2)
        startJournal(false);
}
bool NetworkMonitor::eventFilter(QObject *object, QEvent *event) {
    if (object == window() && event->type() == QEvent::Close) {
        if (captureJob && !stopping) startCapture();
        diagnostics->stop();
    }
    return QWidget::eventFilter(object, event);
}
void NetworkMonitor::hideEvent(QHideEvent *event) {
    stopJournal();
    QWidget::hideEvent(event);
}
void NetworkMonitor::refresh() {
    if (!captureJob)
        listAdapters();
    refreshRules();
    inspect();
}
void NetworkMonitor::listAdapters() {
    const auto selected = adapters->currentData().toString();
    adapters->clear();
    adapters->addItem(QIcon::fromTheme("network-workgroup"), t("All adapters"), QString());
    auto interfaces = QNetworkInterface::allInterfaces();
    std::sort(interfaces.begin(), interfaces.end(),
              [](const auto &a, const auto &b) { return a.name() < b.name(); });
    for (const auto &iface : interfaces) {
        auto n = iface.name();
        auto kind = t("Network adapter");
        QString icon = "network-wired";
        if (QFileInfo::exists("/sys/class/net/" + n + "/bridge"))
            kind = t("Bridge");
        else if (iface.flags() & QNetworkInterface::IsLoopBack)
            kind = t("Loopback");
        else if (iface.type() == QNetworkInterface::Wifi ||
                 QFileInfo::exists("/sys/class/net/" + n + "/wireless")) {
            kind = t("Wi-Fi");
            icon = "network-wireless";
        } else if (iface.type() == QNetworkInterface::Ethernet)
            kind = t("Ethernet");
        adapters->addItem(QIcon::fromTheme(icon), n + " · " + kind, n);
    }
    adapters->setCurrentIndex(qMax(0, adapters->findData(selected)));
}
QWidget *NetworkMonitor::trafficPage() {
    auto *page = new QWidget;
    auto *layout = new QVBoxLayout(page);
    auto *controls = new QHBoxLayout;
    controls->addWidget(label(t("Adapter")));
    adapters = new QComboBox;
    adapters->setObjectName("monitorAdapters");
    adapters->setAccessibleName(t("Adapter"));
    controls->addWidget(adapters);
    sampleSize = new QComboBox;
    sampleSize->setAccessibleName(t("Packet sample size"));
    sampleSize->setToolTip(
        t("Choose how many bytes to keep from each IP packet. Full packets use more memory."));
    sampleSize->addItem(t("256 B preview"), 256);
    sampleSize->addItem(t("1,536 B preview"), 1536);
    sampleSize->addItem(t("Full IP packet"), 65575);
    controls->addWidget(sampleSize);
    auto *refreshLabel = new QLabel(t("Refresh"));
    refreshInterval = new QSpinBox;
    refreshInterval->setObjectName("monitorRefreshInterval");
    refreshInterval->setAccessibleName(t("Refresh interval"));
    refreshInterval->setToolTip(t("How often to update live connections and packet bytes. Capture continues between updates."));
    refreshInterval->setRange(100, 5000);
    refreshInterval->setSingleStep(100);
    refreshInterval->setSuffix(QStringLiteral(" ms"));
    refreshInterval->setKeyboardTracking(false);
    QSettings prefs("XetalHyperland", "ControlPanel");
    bool valid = false;
    const int saved = prefs.value("networkMonitor/refreshMs", 500).toInt(&valid);
    refreshInterval->setValue(valid ? saved : 500);
    refreshLabel->setBuddy(refreshInterval);
    controls->addWidget(refreshLabel);
    controls->addWidget(refreshInterval);
    captureButton =
        button("Start capture", "media-playback-start", t("Capture IP traffic on the selected adapter."));
    captureButton->setProperty("networkPrimary", true);
    controls->addWidget(captureButton);
    controls->addStretch();
    recordButton =
        button("Record log…", "document-save", t("Write connection updates to a file while capturing."));
    controls->addWidget(recordButton);
    layout->addLayout(controls);
    captureState = label(t("Ready to capture."));
    captureState->setObjectName("monitorCaptureState");
    layout->addWidget(captureState);
    auto *filters = new QHBoxLayout;
    direction = new QComboBox;
    direction->setAccessibleName(t("Connection direction"));
    direction->setToolTip(
        t("Direction follows the TCP initiator when known, otherwise the first observed packet."));
    direction->addItem(t("All directions"), QString());
    for (auto key : {"In", "Out", "Local"})
        direction->addItem(t(key), key);
    filters->addWidget(direction);
    include = new QLineEdit;
    include->setObjectName("monitorInclude");
    include->setClearButtonEnabled(true);
    include->setPlaceholderText(t("Include IP, application, port…"));
    include->setAccessibleName(t("Include filter"));
    exclude = new QLineEdit;
    exclude->setObjectName("monitorExclude");
    exclude->setClearButtonEnabled(true);
    exclude->setPlaceholderText(t("Exclude matches…"));
    exclude->setAccessibleName(t("Exclude filter"));
    filters->addWidget(include, 2);
    filters->addWidget(exclude, 1);
    auto *cols = button("Columns", "view-list-details");
    auto *menu = new QMenu(cols);
    cols->setMenu(menu);
    filters->addWidget(cols);
    layout->addLayout(filters);
    auto *split = new QSplitter(Qt::Vertical);
    split->setChildrenCollapsible(false);
    layout->addWidget(split, 1);
    table = new QTableView;
    table->setObjectName("monitorConnections");
    model = new ConnectionModel(this);
    proxy = new ConnectionFilter(this);
    proxy->setSourceModel(model);
    proxy->setSortRole(Qt::UserRole);
    proxy->setSortCaseSensitivity(Qt::CaseInsensitive);
    table->setModel(proxy);
    table->setSortingEnabled(true);
    table->sortByColumn(-1, Qt::AscendingOrder);
    table->setAlternatingRowColors(true);
    table->verticalHeader()->hide();
    table->setShowGrid(false);
    table->setWordWrap(false);
    table->setSelectionBehavior(QAbstractItemView::SelectRows);
    table->setSelectionMode(QAbstractItemView::SingleSelection);
    table->setEditTriggers(QAbstractItemView::NoEditTriggers);
    table->setMinimumHeight(100);
    table->horizontalHeader()->setSectionsMovable(true);
    table->horizontalHeader()->setDefaultSectionSize(108);
    const auto hidden = prefs.value("networkMonitor/hiddenColumns").toStringList();
    const QHash<QString, int> widths{{"app",130}, {"direction",78}, {"remote",155}, {"rport",94},
                                     {"protocol",78}, {"adapter",82}, {"received",90}, {"sent",86}, {"paths",236}};
    for (int i = 0; i < model->columnCount(); ++i) {
        auto key = ConnectionModel::field(i);
        const auto title = model->headerData(i, Qt::Horizontal, Qt::DisplayRole).toString();
        if (widths.contains(key))
            table->setColumnWidth(i, qMax(widths.value(key), table->horizontalHeader()->fontMetrics().horizontalAdvance(title) + 16));
        bool visible = prefs.contains("networkMonitor/hiddenColumns") ? !hidden.contains(key)
                                                                      : ConnectionModel::defaultVisible(i);
        table->setColumnHidden(i, !visible);
        auto *action = menu->addAction(title);
        action->setCheckable(true);
        action->setChecked(visible);
        connect(action, &QAction::toggled, this, [this, i, action](bool on) {
            int remaining = 0;
            for (int c = 0; c < model->columnCount(); ++c)
                if (!table->isColumnHidden(c))
                    ++remaining;
            if (!on && remaining <= 1) {
                QSignalBlocker b(action);
                action->setChecked(true);
                return;
            }
            table->setColumnHidden(i, !on);
            QStringList keys;
            for (int c = 0; c < model->columnCount(); ++c)
                if (table->isColumnHidden(c))
                    keys << ConnectionModel::field(c);
            QSettings("XetalHyperland", "ControlPanel").setValue("networkMonitor/hiddenColumns", keys);
        });
    }
    split->addWidget(table);
    auto *details = new QWidget;
    auto *info = new QVBoxLayout(details);
    info->setContentsMargins(0, 4, 0, 0);
    peer = label();
    peer->setTextInteractionFlags(Qt::TextSelectableByMouse);
    info->addWidget(peer);
    auto *actions = new QHBoxLayout;
    ownerButton = button("Look up IP owner", "dialog-information",
                         t("Look up the registered network for the selected public IP."));
    blockIn = button("Block in", "go-down", t("Block traffic from this IP on all adapters."));
    blockOut = button("Block out", "go-up", t("Block traffic to this IP on all adapters."));
    blockBoth = button("Block all", "process-stop", t("Block traffic to and from this IP on all adapters."));
    blockHost =
        button("Block hostname…", "network-server", t("Create a rule for the hostname confirmed by DNS."));
    for (auto *b : {ownerButton, blockIn, blockOut, blockBoth, blockHost})
        actions->addWidget(b);
    actions->addStretch();
    info->addLayout(actions);
    ownerText = label();
    ownerText->setTextInteractionFlags(Qt::TextSelectableByMouse);
    info->addWidget(ownerText);
    auto *outputs = new QSplitter(Qt::Horizontal);
    outputs->setObjectName("monitorOutputs");
    outputs->setChildrenCollapsible(false);
    auto *packets = new QWidget;
    auto *packetLayout = new QVBoxLayout(packets);
    packetLayout->setContentsMargins(0, 0, 0, 0);
    auto *samples = new QHBoxLayout;
    samples->addWidget(label(t("Packet bytes")));
    sampleChoice = new QComboBox;
    sampleChoice->addItem(t("Latest packet"), QString());
    sampleChoice->addItem(t("Received"), "rx");
    sampleChoice->addItem(t("Sent"), "tx");
    samples->addWidget(sampleChoice);
    sampleInfo = label();
    samples->addWidget(sampleInfo, 1);
    packetLayout->addLayout(samples);
    dump = new QPlainTextEdit;
    dump->setObjectName("monitorHex");
    dump->setReadOnly(true);
    dump->setUndoRedoEnabled(false);
    dump->setLayoutDirection(Qt::LeftToRight);
    auto textOptions = dump->document()->defaultTextOption();
    textOptions.setTextDirection(Qt::LeftToRight);
    dump->document()->setDefaultTextOption(textOptions);
    auto mono = QFontDatabase::systemFont(QFontDatabase::FixedFont);
    mono.setStyleHint(QFont::Monospace, QFont::PreferNoShaping);
    mono.setKerning(false);
    const QFontMetricsF metrics(mono);
    if (!qFuzzyCompare(metrics.horizontalAdvance('i'), metrics.horizontalAdvance('W')))
        mono.setFamily(QStringLiteral("monospace"));
    mono.setFamily(QFontInfo(mono).family());
    dumpFormat.setFont(mono);
    dump->setLineWrapMode(QPlainTextEdit::NoWrap);
    dump->setMinimumHeight(QFontMetrics(mono).lineSpacing() * 5 + 14);
    dump->setPlaceholderText(t("Select a connection to inspect its IP packet in hex and ASCII."));
    packetLayout->addWidget(dump, 1);
    diagnostics = new PeerDiagnostics;
    outputs->addWidget(packets);
    outputs->addWidget(diagnostics);
    outputs->setStretchFactor(0, 1);
    outputs->setStretchFactor(1, 1);
    outputs->setSizes({520, 420});
    info->addWidget(outputs, 1);
    split->addWidget(details);
    split->setStretchFactor(0, 1);
    split->setStretchFactor(1, 1);
    split->setSizes({300, 295});
    counts = label();
    layout->addWidget(counts);
    auto refilter = [this] {
        proxy->filter(direction->currentData().toString(), include->text(), exclude->text());
        updateCounts();
        inspect();
    };
    connect(include, &QLineEdit::textChanged, this, refilter);
    connect(exclude, &QLineEdit::textChanged, this, refilter);
    connect(direction, qOverload<int>(&QComboBox::currentIndexChanged), this, refilter);
    connect(refreshInterval, qOverload<int>(&QSpinBox::valueChanged), this, [this](int ms) {
        QSettings("XetalHyperland", "ControlPanel").setValue("networkMonitor/refreshMs", ms);
        if (captureJob && !stopping) captureJob->write(QByteArray::number(ms) + '\n');
    });
    connect(captureButton, &QPushButton::clicked, this, &NetworkMonitor::startCapture);
    connect(recordButton, &QPushButton::clicked, this, &NetworkMonitor::toggleRecording);
    connect(table->selectionModel(), &QItemSelectionModel::currentChanged, this, [this] { inspect(); });
    connect(table->selectionModel(), &QItemSelectionModel::selectionChanged, this, [this] { inspect(); });
    connect(sampleChoice, qOverload<int>(&QComboBox::currentIndexChanged), this, [this] { inspect(); });
    connect(ownerButton, &QPushButton::clicked, this, &NetworkMonitor::findOwner);
    connect(blockIn, &QPushButton::clicked, this, [this] { block("in"); });
    connect(blockOut, &QPushButton::clicked, this, [this] { block("out"); });
    connect(blockBoth, &QPushButton::clicked, this, [this] { block("both"); });
    connect(blockHost, &QPushButton::clicked, this, [this] {
        const auto name = owners.value(selectedFlow()["remote"].toString()).verifiedHost;
        if (!name.isEmpty()) {
            tabs->setCurrentIndex(1);
            target->setText(name);
            ruleDirection->setCurrentIndex(0);
            target->setFocus();
        }
    });
    table->setContextMenuPolicy(Qt::CustomContextMenu);
    connect(table, &QWidget::customContextMenuRequested, this, [this](const QPoint &point) {
        auto index = table->indexAt(point);
        if (!index.isValid())
            return;
        table->setCurrentIndex(index);
        const int row = proxy->mapToSource(index).row();
        auto flow = model->flow(row);
        auto ip = flow["remote"].toString();
        auto adapter = flow["adapter"].toString();
        QMenu m;
        m.addAction(t("Include this IP"), this, [this, ip] { include->setText(ip); });
        m.addAction(t("Exclude this IP"), this,
                    [this, ip] { exclude->setText((exclude->text() + " " + ip).trimmed()); });
        auto apps = model->applications(row);
        auto excludeApp = [this](const QString &name) {
            exclude->setText((exclude->text() + " " + ConnectionFilter::applicationTerm(name)).trimmed());
        };
        if (apps.size() > 1) {
            auto *choose = m.addMenu(t("Exclude this app"));
            for (const auto &name : apps)
                choose->addAction(QString(name).replace('&', "&&"), this, [excludeApp, name] { excludeApp(name); });
        } else {
            const auto name = apps.value(0);
            m.addAction(t("Exclude this app"), this, [excludeApp, name] { excludeApp(name); })
                ->setEnabled(!name.isEmpty());
        }
        m.addAction(t("Copy IP address"), this, [ip] { QApplication::clipboard()->setText(ip); });
        m.addAction(ownerButton->text(), ownerButton, &QPushButton::click);
        m.addSeparator();
        m.addAction(t("Ping this address"), this, [this, ip, adapter] {
            diagnostics->run(PeerDiagnostics::Test::Ping, ip, adapter);
        })->setEnabled(!diagnostics->running());
        m.addAction(t("Trace route to this address"), this, [this, ip, adapter] {
            diagnostics->run(PeerDiagnostics::Test::TraceRoute, ip, adapter);
        })->setEnabled(!diagnostics->running());
        m.addSeparator();
        for (auto *b : {blockIn, blockOut, blockBoth})
            m.addAction(b->text(), b, &QPushButton::click)->setEnabled(b->isEnabled());
        m.exec(table->viewport()->mapToGlobal(point));
    });
    return page;
}
void NetworkMonitor::startCapture() {
    if (captureJob) {
        stopping = true;
        captureButton->setEnabled(false);
        captureJob->closeWriteChannel();
        captureState->setText(t("Stopping capture…"));
        return;
    }
    auto *p = process(this);
    captureJob = p;
    stopping = false;
    adapters->setEnabled(false);
    sampleSize->setEnabled(false);
    captureButton->setText(t("Stop capture"));
    captureButton->setIcon(QIcon::fromTheme("media-playback-stop"));
    captureState->setText(t("Waiting for capture permission…"));
    auto consume = [this](const QJsonObject &event) {
        if (event.value("ready").toBool()) {
            capacity = event.value("capacity").toInt(1500);
            model->clear(capacity);
            seen = lost = 0;
            captureState->setText(t("Capturing on %1").arg(adapters->currentText()));
            updateCounts();
            return;
        }
        const auto batch = event.value("rows").toArray();
        if (recording && !batch.isEmpty()) {
            QByteArray out;
            for (const auto &value : batch) {
                auto obj = value.toObject();
                obj.remove("rx");
                obj.remove("tx");
                out += QJsonDocument(obj).toJson(QJsonDocument::Compact) + '\n';
            }
            if (recording->write(out) != out.size() || !recording->flush()) {
                auto message = recording->errorString();
                toggleRecording();
                captureState->setText(t("Recording stopped. %1").arg(message));
            }
        }
        model->updateRows(batch);
        seen = qint64(event.value("seen").toDouble());
        lost = qint64(event.value("dropped").toDouble());
        updateCounts();
        inspect();
    };
    connect(p, &QProcess::readyReadStandardOutput, this, [p, consume] { lines(p, consume); });
    auto finished = [this, p, consume](int code) {
        if (p != captureJob)
            return;
        lines(p, consume);
        captureJob = nullptr;
        adapters->setEnabled(true);
        sampleSize->setEnabled(true);
        captureButton->setEnabled(true);
        captureButton->setText(t("Start capture"));
        captureButton->setIcon(QIcon::fromTheme("media-playback-start"));
        captureState->setText(code && !stopping ? failure(p, code) : t("Capture stopped."));
        if (recording)
            toggleRecording();
        p->deleteLater();
        updateCounts();
    };
    connect(p, qOverload<int, QProcess::ExitStatus>(&QProcess::finished), this,
            [finished](int code, QProcess::ExitStatus) { finished(code); });
    connect(p, &QProcess::errorOccurred, this, [finished](auto e) {
        if (e == QProcess::FailedToStart)
            finished(-1);
    });
    launch(p, embedded("capture", {adapters->currentData().toString(), sampleSize->currentData().toString(),
                                   QString::number(refreshInterval->value())}),
           true);
}
void NetworkMonitor::toggleRecording() {
    if (recording) {
        delete recording;
        recording = nullptr;
        recordButton->setText(t("Record log…"));
        return;
    }
    auto path = QFileDialog::getSaveFileName(this, t("Record connection updates"), "connections.jsonl",
                                             t("Connection log (*.jsonl)"));
    if (path.isEmpty())
        return;
    auto *file = new QFile(path, this);
    const auto mode = QIODevice::WriteOnly | QIODevice::Truncate;
#if QT_VERSION >= QT_VERSION_CHECK(6, 3, 0)
    const bool opened = file->open(mode, QFileDevice::ReadOwner | QFileDevice::WriteOwner);
#else
    const bool opened = file->open(mode);
#endif
    if (!opened) {
        captureState->setText(file->errorString());
        delete file;
        return;
    }
    recording = file;
    recordButton->setText(t("Stop recording"));
    if (!captureJob)
        startCapture();
}
void NetworkMonitor::updateCounts() {
    counts->setText(t("%1 shown · %2 connections seen · %3 packets dropped by capture")
                        .arg(proxy->rowCount())
                        .arg(seen)
                        .arg(lost));
    counts->setToolTip(t("Up to %1 connections are held in memory at this sample size. Record a log to keep "
                         "longer sessions.")
                           .arg(capacity));
}
QJsonObject NetworkMonitor::selectedFlow() const {
    const auto selection = table->selectionModel()->selectedRows();
    if (selection.isEmpty())
        return {};
    return model->flow(proxy->mapToSource(selection.first()).row());
}
void NetworkMonitor::inspect() {
    auto flow = selectedFlow();
    bool selected = !flow.isEmpty();
    ownerButton->setEnabled(selected && !lookup);
    for (auto *b : {blockIn, blockOut, blockBoth})
        b->setEnabled(selected && !mutation);
    auto ip = flow["remote"].toString();
    peer->setText(selected ? t("%1  ·  %2 packets  ·  First seen %3")
                                 .arg(ip)
                                 .arg(flow["packets"].toInt())
                                 .arg(timestamp(flow["first"]))
                           : t("Connection details"));
    auto details = owners.value(ip);
    blockHost->setVisible(!details.verifiedHost.isEmpty());
    blockHost->setEnabled(!mutation);
    auto owner = details.text;
    if (!ip.isEmpty() && ip == failedOwnerIP)
        owner = ownerError;
    if (lookup && lookup->property("target").toString() == ip)
        owner = t("Looking up network registration…");
    ownerText->setText(owner);
    ownerText->setVisible(!owner.isEmpty());
    auto rx = flow["rx"].toObject(), tx = flow["tx"].toObject();
    QString which = sampleChoice->currentData().toString();
    if (which.isEmpty())
        which = tx.value("time").toDouble() > rx.value("time").toDouble() ? "tx" : "rx";
    auto sample = which == "tx" ? tx : rx;
    if (lastSample != sample) {
        lastSample = sample;
        // A character format on the bytes survives late theme and application font changes.
        QTextCursor cursor(dump->document());
        cursor.select(QTextCursor::Document);
        cursor.insertText(packetDump(QByteArray::fromHex(sample["hex"].toString().toLatin1())), dumpFormat);
        cursor.movePosition(QTextCursor::Start);
        dump->setTextCursor(cursor);
    }
    sampleInfo->setText(sample.isEmpty() ? (selected ? t("No packet observed in this direction.") : QString())
                                         : t("%1 · %2 of %3 bytes")
                                               .arg(which == "tx" ? t("Sent") : t("Received"))
                                               .arg(sample["hex"].toString().size() / 2)
                                               .arg(sample["size"].toInt()));
}
void NetworkMonitor::findOwner() {
    auto ip = selectedFlow()["remote"].toString();
    if (ip.isEmpty() || lookup)
        return;
    if (owners.contains(ip)) {
        inspect();
        return;
    }
    failedOwnerIP.clear();
    ownerError.clear();
    auto *p = process(this);
    lookup = p;
    p->setProperty("target", ip);
    inspect();
    auto done = [this, p, ip](int code) {
        if (lookup != p)
            return;
        auto reply = QJsonDocument::fromJson(p->readAllStandardOutput()).object();
        QString text;
        if (code || reply.isEmpty())
            text = t("Lookup failed. %1").arg(failure(p, code));
        else if (reply["local"].toBool())
            text = t("Local or reserved address");
        else {
            QStringList parts{t("Registered network: %1").arg(reply["network"].toString())};
            if (!reply["owner"].toString().isEmpty())
                parts << t("Registrant: %1").arg(reply["owner"].toString());
            if (!reply["host"].toString().isEmpty())
                parts << t("Reverse DNS: %1").arg(reply["host"].toString());
            parts << reply["range"].toString() << reply["registry"].toString();
            text = parts.join(" · ");
        }
        if (!code && !reply.isEmpty()) {
            if (owners.size() >= 256)
                owners.erase(owners.begin());
            QString host = reply["host"].toString();
            owners.insert(ip, {text, reply["verified"].toBool() ? host : QString{}});
            QString owner = reply["owner"].toString();
            if (owner.isEmpty())
                owner = reply["network"].toString();
            model->setPeerInfo(ip, owner, host);
        } else {
            failedOwnerIP = ip;
            ownerError = text;
        }
        lookup = nullptr;
        p->deleteLater();
        inspect();
    };
    connect(p, qOverload<int, QProcess::ExitStatus>(&QProcess::finished), this,
            [done](int code, QProcess::ExitStatus) { done(code); });
    connect(p, &QProcess::errorOccurred, this, [done](auto e) {
        if (e == QProcess::FailedToStart)
            done(-1);
    });
    QTimer::singleShot(22000, p, [p] {
        if (p->state() != QProcess::NotRunning)
            p->kill();
    });
    launch(p, embedded("inspect_network", {"owner", ip}), false);
    p->closeWriteChannel();
}
QWidget *NetworkMonitor::rulesPage() {
    auto *page = new QWidget;
    auto *layout = new QVBoxLayout(page);
    auto *header = new QHBoxLayout;
    firewallState = label();
    header->addWidget(firewallState, 1);
    setup = button("Install Firewall", "system-software-install");
    header->addWidget(setup);
    layout->addLayout(header);
    auto *form = new QHBoxLayout;
    target = new QLineEdit;
    target->setObjectName("monitorRuleTarget");
    target->setPlaceholderText(t("IP address or hostname, e.g. www.example.com"));
    target->setAccessibleName(t("Rule target"));
    form->addWidget(target, 1);
    ruleDirection = new QComboBox;
    for (const auto &d : {"both", "in", "out"})
        ruleDirection->addItem(shownDirection(d), d);
    ruleDirection->setAccessibleName(t("Block direction"));
    form->addWidget(ruleDirection);
    add = button("Block", "list-add");
    form->addWidget(add);
    layout->addLayout(form);
    layout->addWidget(label(t("Rules apply across all adapters. Hostnames block their resolved addresses, "
                              "including any other sites sharing those addresses.")));
    ruleTable = grid({t("Target"), t("Block direction"), t("Resolved addresses")});
    ruleTable->setObjectName("monitorRules");
    ruleTable->setSelectionMode(QAbstractItemView::ExtendedSelection);
    ruleTable->setColumnWidth(0, 210);
    ruleTable->setColumnWidth(1, 130);
    layout->addWidget(ruleTable, 1);
    auto *actions = new QHBoxLayout;
    remove = button("Delete selected", "edit-delete");
    actions->addWidget(remove);
    actions->addStretch();
    importButton =
        button("Load rules…", "document-open", t("Merge a saved list with the current block rules."));
    exportButton = button("Save rules…", "document-save");
    actions->addWidget(importButton);
    actions->addWidget(exportButton);
    layout->addLayout(actions);
    ruleMessage = label();
    layout->addWidget(ruleMessage);
    auto addEntered = [this] {
        const auto name = target->text().trimmed();
        if (name.isEmpty()) {
            target->setFocus();
            return;
        }
        submit("merge", document({QJsonObject{{"target", name},
                                              {"direction", ruleDirection->currentData().toString()}}}));
    };
    connect(target, &QLineEdit::returnPressed, this, addEntered);
    connect(add, &QPushButton::clicked, this, addEntered);
    connect(setup, &QPushButton::clicked, this, &NetworkMonitor::installFirewall);
    connect(importButton, &QPushButton::clicked, this, &NetworkMonitor::loadRules);
    connect(exportButton, &QPushButton::clicked, this, &NetworkMonitor::saveRules);
    connect(remove, &QPushButton::clicked, this, &NetworkMonitor::deleteRules);
    connect(ruleTable, &QTableWidget::itemSelectionChanged, this,
            [this] { remove->setEnabled(!mutation && !ruleTable->selectedItems().isEmpty()); });
    return page;
}
void NetworkMonitor::refreshRules() {
    firewallReady = installed();
    firewallState->setText(firewallReady ? t("Firewall installed · system-wide blocking")
                                         : t("Install the firewall to block traffic on this computer."));
    setup->setVisible(!firewallReady);
    setup->setEnabled(!mutation);
    add->setEnabled(!mutation);
    importButton->setEnabled(!mutation);
    remove->setEnabled(!mutation && !ruleTable->selectedItems().isEmpty());
    QFile file(ruleFile);
    QByteArray data;
    if (file.exists()) {
        if (!file.open(QIODevice::ReadOnly)) {
            ruleMessage->setText(file.errorString());
            return;
        }
        data = file.readAll();
    }
    if (data == rulesStamp)
        return;
    QJsonParseError err;
    QJsonObject root;
    if (!data.isEmpty()) {
        root = QJsonDocument::fromJson(data, &err).object();
        if (err.error != QJsonParseError::NoError || !root["rules"].isArray()) {
            ruleMessage->setText(t("Could not read the saved rules."));
            return;
        }
    }
    rulesStamp = data;
    QSet<QString> selection;
    for (auto index : ruleTable->selectionModel()->selectedRows())
        selection.insert(ruleTable->item(index.row(), 0)->text());
    auto rows = root["rules"].toArray();
    ruleTable->setRowCount(0);
    for (auto entry : rows) {
        auto rule = entry.toObject();
        QStringList addresses;
        for (auto ip : rule["addresses"].toArray())
            addresses << ip.toString();
        int row = ruleTable->rowCount();
        ruleTable->insertRow(row);
        cells(
            ruleTable, row,
            {rule["target"].toString(), shownDirection(rule["direction"].toString()), addresses.join(", ")});
        ruleTable->item(row, 0)->setData(Qt::UserRole, rule["direction"].toString());
        if (selection.contains(rule["target"].toString()))
            ruleTable->selectionModel()->select(ruleTable->model()->index(row, 0),
                                                QItemSelectionModel::Select | QItemSelectionModel::Rows);
    }
}
void NetworkMonitor::block(const QString &d) {
    auto ip = selectedFlow()["remote"].toString();
    if (ip.isEmpty())
        return;
    submit("merge", document({QJsonObject{{"target", ip}, {"direction", d}}}));
}
void NetworkMonitor::installFirewall() {
    if (!mutation)
        runMutation("install");
}
void NetworkMonitor::submit(const QString &action, const QJsonObject &doc) {
    if (mutation)
        return;
    tabs->setCurrentIndex(1);
    refreshRules();
    const auto rows = doc["rules"].toArray();
    if (rows.isEmpty()) {
        ruleMessage->setText(t("The list contains no rules."));
        return;
    }
    for (auto value : rows) {
        auto r = value.toObject();
        const auto name = r["target"].toString().trimmed();
        const auto d = r["direction"].toString();
        if (name.isEmpty() || name.size() > 254 || (d != "in" && d != "out" && d != "both")) {
            ruleMessage->setText(t("Each rule needs an IP address or hostname and a block direction."));
            return;
        }
    }
    QString prompt;
    if (action == "delete")
        prompt = t("Remove %1 selected block rule(s) from all adapters?").arg(rows.size());
    else if (rows.size() == 1) {
        auto rule = rows.first().toObject();
        prompt = t("Block %1 on all adapters?").arg(rule["target"].toString()) + "\n" +
                 t("Direction: %1").arg(shownDirection(rule["direction"].toString()));
    } else
        prompt = t("Merge %1 rules into the system-wide block list?").arg(rows.size());
    if (!firewallReady)
        prompt += "\n" + t("The firewall will be installed first.");
    QMessageBox confirm(QMessageBox::Question, t("System-wide block rules"), {},
                        QMessageBox::Yes | QMessageBox::Cancel, this);
    confirm.setTextFormat(Qt::PlainText);
    confirm.setText(prompt);
    confirm.setDefaultButton(QMessageBox::Cancel);
    if (confirm.exec() != QMessageBox::Yes)
        return;
    if (!firewallReady) {
        pendingRule = {{"action", action}, {"document", doc}};
        installFirewall();
        return;
    }
    runMutation(action, doc);
}
void NetworkMonitor::runMutation(const QString &action, const QJsonObject &doc) {
    auto *p = process(this);
    mutation = p;
    refreshRules();
    inspect();
    bool installing = action == "install";
    ruleMessage->setText(installing ? t("Installing firewall components…")
                                    : t("Applying system-wide rules…"));
    auto done = [this, p, action](int code) {
        if (mutation != p)
            return;
        mutation = nullptr;
        p->deleteLater();
        refreshRules();
        inspect();
        if (code) {
            pendingRule = {};
            ruleMessage->setText(failure(p, code));
            return;
        }
        if (action == "install" && !firewallReady) {
            pendingRule = {};
            ruleMessage->setText(t("Firewall setup did not finish. Try Install Firewall again."));
            return;
        }
        if (!pendingRule.isEmpty()) {
            auto next = pendingRule;
            pendingRule = {};
            runMutation(next["action"].toString(), next["document"].toObject());
            return;
        }
        if (action == "merge")
            target->clear();
        ruleMessage->setText(action == "install" ? t("Firewall installed.")
                                                 : t("Block rules applied and saved."));
    };
    connect(p, qOverload<int, QProcess::ExitStatus>(&QProcess::finished), this,
            [done](int code, QProcess::ExitStatus) { done(code); });
    connect(p, &QProcess::errorOccurred, this, [done](auto e) {
        if (e == QProcess::FailedToStart)
            done(-1);
    });
    if (installing) {
        launch(p, embedded("firewall", {"install", QString::fromLatin1(firewallHash())}), true);
        p->write(script("firewall"));
    } else {
        launch(p, {helper, action}, true);
        p->write(QJsonDocument(doc).toJson(QJsonDocument::Compact));
    }
    p->closeWriteChannel();
}
void NetworkMonitor::loadRules() {
    auto path = QFileDialog::getOpenFileName(this, t("Load block rules"), {}, t("JSON files (*.json)"));
    if (path.isEmpty())
        return;
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly)) {
        ruleMessage->setText(file.errorString());
        return;
    }
    auto bytes = file.read(262145);
    auto doc = QJsonDocument::fromJson(bytes).object();
    if (bytes.size() > 262144 || doc["version"].toInt() != 1 || !doc["rules"].isArray() ||
        doc["rules"].toArray().size() > 512) {
        ruleMessage->setText(t("Choose a Network Monitor rules file with up to 512 rules."));
        return;
    }
    submit("merge", doc);
}
void NetworkMonitor::saveRules() {
    auto path = QFileDialog::getSaveFileName(this, t("Save block rules"), "network-block-rules.json",
                                             t("JSON files (*.json)"));
    if (path.isEmpty())
        return;
    QJsonArray rows;
    for (int r = 0; r < ruleTable->rowCount(); ++r) {
        auto *item = ruleTable->item(r, 0);
        rows.append(
            QJsonObject{{"target", item->text()}, {"direction", item->data(Qt::UserRole).toString()}});
    }
    QSaveFile file(path);
    auto bytes = QJsonDocument(document(rows)).toJson();
    if (!file.open(QIODevice::WriteOnly) || file.write(bytes) != bytes.size() || !file.commit())
        ruleMessage->setText(file.errorString());
    else
        ruleMessage->setText(t("Block list saved."));
}
void NetworkMonitor::deleteRules() {
    QJsonArray rows;
    for (auto index : ruleTable->selectionModel()->selectedRows()) {
        auto *item = ruleTable->item(index.row(), 0);
        rows.append(
            QJsonObject{{"target", item->text()}, {"direction", item->data(Qt::UserRole).toString()}});
    }
    if (!rows.isEmpty())
        submit("delete", document(rows));
}
QWidget *NetworkMonitor::historyPage() {
    auto *page = new QWidget;
    auto *layout = new QVBoxLayout(page);
    auto *bar = new QHBoxLayout;
    logState = label(t("Recent firewall drops from the system journal."));
    bar->addWidget(logState, 1);
    unlock = button("Read as administrator", "changes-allow");
    bar->addWidget(unlock);
    layout->addLayout(bar);
    logTable = grid({t("Time"), t("Direction"), t("Adapter"), t("Source IP"), t("Source port"),
                     t("Destination IP"), t("Destination port"), t("Protocol")});
    logTable->setObjectName("monitorBlockedLog");
    logTable->setColumnWidth(0, 168);
    logTable->setColumnWidth(3, 170);
    logTable->setColumnWidth(5, 170);
    layout->addWidget(logTable);
    layout->addWidget(label(t("The journal groups recent history across adapters. Repeated drops may be "
                              "rate-limited in the log.")));
    connect(unlock, &QPushButton::clicked, this, [this] {
        stopJournal();
        startJournal(true);
    });
    return page;
}
void NetworkMonitor::stopJournal() {
    if (!journal)
        return;
    auto *p = journal.data();
    journal = nullptr;
    p->closeWriteChannel();
}
void NetworkMonitor::startJournal(bool elevated) {
    if (journal)
        return;
    auto *p = process(this);
    journal = p;
    logTable->setRowCount(0);
    unlock->setVisible(!elevated && geteuid() != 0);
    logState->setText(elevated ? t("Waiting for administrator access to the firewall journal…")
                               : t("Listening for firewall drops…"));
    auto consume = [this, p](const QJsonObject &r) {
        if (journal != p)
            return;
        if (r["ready"].toBool()) {
            logState->setText(t("Listening for firewall drops…"));
            return;
        }
        int row = 0;
        logTable->insertRow(row);
        cells(logTable, row,
              {timestamp(r["time"]), t(qPrintable(r["direction"].toString())), r["adapter"].toString(),
               r["source"].toString(), r["sport"].toString(), r["dest"].toString(), r["dport"].toString(),
               r["protocol"].toString()});
        if (logTable->rowCount() > 500)
            logTable->removeRow(logTable->rowCount() - 1);
        logState->setText(t("Showing recent firewall drops, newest first."));
    };
    connect(p, &QProcess::readyReadStandardOutput, this, [p, consume] { lines(p, consume); });
    connect(p, &QProcess::readyReadStandardError, this, [this, p] {
        if (journal == p && !errors(p).trimmed().isEmpty())
            logState->setText(QString::fromUtf8(errors(p)).trimmed());
    });
    auto done = [this, p](int code) {
        if (journal == p) {
            journal = nullptr;
            unlock->show();
            logState->setText(code ? failure(p, code) : t("Journal reader stopped."));
        }
        p->deleteLater();
    };
    connect(p, qOverload<int, QProcess::ExitStatus>(&QProcess::finished), this,
            [done](int code, QProcess::ExitStatus) { done(code); });
    connect(p, &QProcess::errorOccurred, this, [done](auto e) {
        if (e == QProcess::FailedToStart)
            done(-1);
    });
    launch(p, embedded("inspect_network", {"log"}), elevated);
}
