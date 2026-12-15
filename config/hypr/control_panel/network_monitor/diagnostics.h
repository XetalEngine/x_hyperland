#pragma once
#include <QProcess>
#include <QTimer>
#include <QWidget>

class QComboBox;
class QPlainTextEdit;
class QSocketNotifier;
class QStackedWidget;
class RouteHops;
class PeerDiagnostics final : public QWidget {
  public:
    enum class Test { Ping, TraceRoute };
    explicit PeerDiagnostics(QWidget *parent = nullptr);
    ~PeerDiagnostics() override;
    void run(Test test, const QString &address, const QString &adapter);
    bool running() const;
    void stop();

  private:
    QProcess process;
    QTimer deadline;
    QPlainTextEdit *output;
    RouteHops *route;
    QComboBox *view;
    QStackedWidget *pages;
    Test activeTest = Test::Ping;
    QString stopped;
    QByteArray pending;
    bool partialShown = false;
    QSocketNotifier *terminal = nullptr;
    int masterFd = -1, slaveFd = -1;
    bool openTerminal();
    void closeTerminal();
    void readOutput(bool finished);
    void showLine(const QByteArray &bytes, bool complete);
};
