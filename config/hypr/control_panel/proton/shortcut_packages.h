#pragma once
#include <QJsonObject>
#include <QProcess>
#include <QPushButton>

namespace XetalProton {
class ShortcutPackages final : public QObject {
    Q_OBJECT
public:
    explicit ShortcutPackages(QObject *parent);
    QPushButton *button(const QString &package, QWidget *parent, bool optional = false);
    void refresh();
signals:
    void changed();
private:
    QProcess query;
    QJsonObject states;
    QString error, installing;
    bool checkAgain = false;
    bool eacInstalled = false;
    void install(const QString &package, QWidget *parent);
};
}
