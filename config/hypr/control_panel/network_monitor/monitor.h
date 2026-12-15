#pragma once
#include <QJsonObject>
#include <QPointer>
#include <QTextCharFormat>
#include <QWidget>

class ConnectionModel;
class ConnectionFilter;
class PeerDiagnostics;
class QComboBox;
class QLineEdit;
class QPushButton;
class QPlainTextEdit;
class QProcess;
class QSpinBox;
class QLabel;
class QTableView;
class QTableWidget;
class QTabWidget;
class QFile;
class NetworkMonitor final : public QWidget {
    Q_OBJECT
  public:
    explicit NetworkMonitor(QWidget *parent = nullptr);
    ~NetworkMonitor() override;
    void refresh();

  protected:
    void showEvent(QShowEvent *) override;
    void hideEvent(QHideEvent *) override;
    bool eventFilter(QObject *, QEvent *) override;

  private:
    QTabWidget *tabs;
    QComboBox *adapters, *sampleSize, *direction, *sampleChoice, *ruleDirection;
    QSpinBox *refreshInterval;
    QLineEdit *include, *exclude, *target;
    QPushButton *captureButton, *recordButton, *ownerButton, *blockIn, *blockOut, *blockBoth, *blockHost;
    QPushButton *setup, *add, *remove, *importButton, *exportButton, *unlock;
    QLabel *captureState, *counts, *peer, *ownerText, *sampleInfo, *firewallState, *ruleMessage, *logState;
    QPlainTextEdit *dump;
    QTextCharFormat dumpFormat;
    PeerDiagnostics *diagnostics;
    QTableView *table;
    QTableWidget *ruleTable, *logTable;
    ConnectionModel *model;
    ConnectionFilter *proxy;
    QPointer<QProcess> captureJob, mutation, journal, lookup;
    QFile *recording = nullptr;
    QJsonObject pendingRule, lastSample;
    struct PeerInfo {
        QString text, verifiedHost;
    };
    QHash<QString, PeerInfo> owners;
    QString failedOwnerIP, ownerError;
    QByteArray rulesStamp;
    qint64 seen = 0, lost = 0;
    int capacity = 1500;
    bool stopping = false, firewallReady = false;
    QWidget *trafficPage();
    QWidget *rulesPage();
    QWidget *historyPage();
    void listAdapters();
    void startCapture();
    void toggleRecording();
    void updateCounts();
    void inspect();
    void findOwner();
    void block(const QString &direction);
    void refreshRules();
    void loadRules();
    void saveRules();
    void deleteRules();
    void submit(const QString &action, const QJsonObject &document);
    void installFirewall();
    void runMutation(const QString &action, const QJsonObject &document = {});
    void startJournal(bool elevated);
    void stopJournal();
    QJsonObject selectedFlow() const;
};
