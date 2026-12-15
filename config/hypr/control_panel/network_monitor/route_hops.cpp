#include "route_hops.h"
#include <QHostInfo>
#include <QtWidgets>

namespace {
QString t(const char *source) { return QCoreApplication::translate("NetworkMonitor", source); }
enum Column { Hop, Address, Name, Time, Result, ColumnCount };
void setCell(QTableWidgetItem *item, const QString &text) {
    item->setText(text);
    item->setToolTip(text.toHtmlEscaped());
}
}

RouteHops::RouteHops(QWidget *parent) : QWidget(parent) {
    auto *layout = new QVBoxLayout(this);
    layout->setContentsMargins(0, 0, 0, 0);
    summary = new QLabel;
    summary->setObjectName("monitorRouteStatus");
    summary->setTextFormat(Qt::PlainText);
    summary->setWordWrap(true);
    summary->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
    layout->addWidget(summary);
    table = new QTableWidget(0, ColumnCount);
    table->setObjectName("monitorRouteHops");
    table->setAccessibleName(t("Route hops"));
    table->setHorizontalHeaderLabels({t("Hop"), t("IP Address"), t("Server name"), t("Best RTT"), t("Result")});
    table->horizontalHeaderItem(Time)->setToolTip(t("Fastest round-trip time. Hover over a time to see all replies."));
    table->setEditTriggers(QAbstractItemView::NoEditTriggers);
    table->setSelectionBehavior(QAbstractItemView::SelectRows);
    table->setSelectionMode(QAbstractItemView::SingleSelection);
    table->setAlternatingRowColors(true);
    table->setWordWrap(false);
    table->setShowGrid(false);
    table->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Expanding);
    table->verticalHeader()->hide();
    table->verticalHeader()->setDefaultSectionSize(table->fontMetrics().height() + 9);
    auto *header = table->horizontalHeader();
    header->setDefaultAlignment(Qt::AlignLeft | Qt::AlignVCenter);
    header->setSectionResizeMode(QHeaderView::ResizeToContents);
    header->setSectionResizeMode(Name, QHeaderView::Stretch);
    header->setMinimumSectionSize(36);
    table->horizontalHeaderItem(Hop)->setTextAlignment(Qt::AlignCenter);
    table->horizontalHeaderItem(Time)->setTextAlignment(Qt::AlignRight | Qt::AlignVCenter);
    layout->addWidget(table, 1);
}

RouteHops::~RouteHops() {
    for (int id : lookups) QHostInfo::abortHostLookup(id);
}

void RouteHops::clear() {
    ++generation;
    for (int id : lookups) QHostInfo::abortHostLookup(id);
    lookups.clear();
    names.clear();
    table->setRowCount(0);
    summary->clear();
    mtu.clear();
    reached = false;
}

void RouteHops::begin(const QHostAddress &address, const QString &adapter) {
    clear();
    destination = address;
    interfaceName = adapter;
    phase = t("Tracing…");
    updateSummary();
}

void RouteHops::updateSummary() {
    QStringList parts{destination.toString(), phase};
    if (!mtu.isEmpty()) parts << QStringLiteral("MTU %1").arg(mtu);
    summary->setText(parts.join(QStringLiteral("  ·  ")));
}

bool RouteHops::hasHops() const { return table->rowCount() != 0; }

void RouteHops::finish(const QString &status, bool completed) {
    phase = completed ? (reached ? t("Destination reached") : t("Destination did not reply")) : status;
    updateSummary();
}

int RouteHops::rowFor(int hop, const QString &address) {
    int row = 0;
    for (; row < table->rowCount(); ++row) {
        const int number = table->item(row, Hop)->data(Qt::DisplayRole).toInt();
        if (number > hop) break;
        if (number != hop) continue;
        const auto previous = table->item(row, Address)->data(Qt::UserRole).toString();
        if (previous == address || previous.isEmpty()) return row;
        if (address.isEmpty()) return -1;  // A reply already identifies this hop.
    }
    table->insertRow(row);
    for (int col = 0; col < ColumnCount; ++col) table->setItem(row, col, new QTableWidgetItem);
    table->item(row, Hop)->setData(Qt::DisplayRole, hop);
    table->item(row, Hop)->setTextAlignment(Qt::AlignCenter);
    table->item(row, Time)->setTextAlignment(Qt::AlignRight | Qt::AlignVCenter);
    setCell(table->item(row, Time), QStringLiteral("—"));
    return row;
}

void RouteHops::resolveName(const QString &address) {
    if (names.contains(address)) return;
    names.insert(address, t("Looking up…"));
    QHostAddress lookup(address);
    if (lookup.isLinkLocal() && lookup.protocol() == QAbstractSocket::IPv6Protocol && lookup.scopeId().isEmpty())
        lookup.setScopeId(interfaceName);
    const auto request = generation;
    const int id = QHostInfo::lookupHost(lookup.toString(), this, [this, request, address](const QHostInfo &info) {
        if (request != generation) return;
        lookups.remove(address);
        auto name = info.hostName().trimmed();
        if (info.error() != QHostInfo::NoError || name.isEmpty() || !QHostAddress(name).isNull())
            name = t("No DNS name");
        names[address] = name;
        for (int row = 0; row < table->rowCount(); ++row)
            if (table->item(row, Address)->data(Qt::UserRole).toString() == address)
                setCell(table->item(row, Name), name);
    });
    lookups.insert(address, id);
}

void RouteHops::acceptLine(const QString &line, bool complete) {
    // Both tools run in the C locale with numeric probes. Resolve names independently of probe timing.
    static const QRegularExpression pathMtu(QStringLiteral(R"(\bpmtu\s+(\d+))"));
    static const QRegularExpression hopLine(QStringLiteral(R"(^\s*(\d+)(?:\??:\s*|\s+)(\S+)(?:\s+(.*))?$)"));
    static const QRegularExpression rtt(QStringLiteral(R"((?:^|\s)(<?\d+(?:\.\d+)?)\s*ms\b)"));
    static const QRegularExpression errorFlag(QStringLiteral(R"((?:^|\s)(!\S*))"));
    const auto mtuMatch = pathMtu.match(line);
    if (complete && mtuMatch.hasMatch()) {
        mtu = mtuMatch.captured(1);
        updateSummary();
    }
    const auto match = hopLine.match(line.trimmed());
    if (!match.hasMatch()) return;
    QHostAddress ip(match.captured(2));
    const auto tail = match.captured(3).trimmed();
    const bool silent = match.captured(2) == "*" || (match.captured(2) == "no" && tail == "reply");
    if (ip.isNull() && !silent) return;  // Includes tracepath's local MTU announcement.
    const auto timing = rtt.match(tail);
    if (!complete && !silent && !timing.hasMatch()) return;
    const auto address = ip.toString();
    auto *scroll = table->verticalScrollBar();
    const bool follow = scroll->value() == scroll->maximum();
    const int row = rowFor(match.captured(1).toInt(), address);
    if (row < 0) return;
    auto *addr = table->item(row, Address);
    addr->setData(Qt::UserRole, address);
    setCell(addr, silent ? QStringLiteral("—") : address);
    auto *result = table->item(row, Result);
    if (silent) {
        setCell(table->item(row, Name), QStringLiteral("—"));
        setCell(result, t("No reply"));
    } else {
        resolveName(address);
        setCell(table->item(row, Name), names.value(address));
        if (timing.hasMatch()) {
            const auto sample = timing.captured(1);
            const double millis = QString(sample).remove('<').toDouble();
            auto *time = table->item(row, Time);
            const auto display = QString(sample).replace(QLatin1Char('.'), locale().decimalPoint()) + QStringLiteral(" ms");
            if (complete) {
                auto samples = time->data(Qt::UserRole + 1).toStringList();
                samples << display;
                time->setData(Qt::UserRole + 1, samples);
                time->setToolTip(samples.join('\n'));
            }
            if (!time->data(Qt::UserRole).isValid() || millis < time->data(Qt::UserRole).toDouble()) {
                time->setData(Qt::UserRole, millis);
                time->setText(display);
            }
        }
        const auto error = errorFlag.match(tail);
        QHostAddress target = destination;
        target.setScopeId({});
        ip.setScopeId({});
        const bool atTarget = !error.hasMatch() && !mtuMatch.hasMatch() && (tail.contains("reached") || ip == target);
        if (complete && atTarget) reached = true;
        QString outcome = t("Reply");
        if (error.hasMatch()) outcome = error.captured(1);
        else if (atTarget) outcome = t("Destination reached");
        setCell(result, outcome);
        result->setToolTip(line.trimmed().toHtmlEscaped());
    }
    if (summary->text().isEmpty()) updateSummary();
    if (follow) table->scrollToBottom();
}
