#pragma once
#include <QHash>
#include <QHostAddress>
#include <QWidget>

class QLabel;
class QTableWidget;

class RouteHops final : public QWidget {
  public:
    explicit RouteHops(QWidget *parent = nullptr);
    ~RouteHops() override;
    void begin(const QHostAddress &address, const QString &adapter);
    void acceptLine(const QString &line, bool complete);
    void finish(const QString &status, bool completed);
    void clear();
    bool hasHops() const;

  private:
    QLabel *summary;
    QTableWidget *table;
    QHostAddress destination;
    QString interfaceName, phase, mtu;
    bool reached = false;
    quint64 generation = 0;
    QHash<QString, QString> names;
    QHash<QString, int> lookups;

    void updateSummary();
    int rowFor(int hop, const QString &address);
    void resolveName(const QString &address);
};
