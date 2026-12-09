#pragma once
#include <QJsonArray>
#include <QJsonObject>
#include <QElapsedTimer>
#include <QVector>
#include <QWidget>

class QComboBox;
class QFormLayout;
class QGroupBox;
class QLabel;
class QLineEdit;
class QPlainTextEdit;
class QProcess;
class QProgressBar;
class QPushButton;
class QTimer;

class IsoBurnerPage final : public QWidget {
  Q_OBJECT
public:
  explicit IsoBurnerPage(const QString &profileRoot, QWidget *parent = nullptr);
  ~IsoBurnerPage() override;
  void selectImage(const QString &path, bool fromFileMenu = true);
protected:
  void showEvent(QShowEvent *event) override;
  bool eventFilter(QObject *object, QEvent *event) override;
private:
  QString helper;
  QLineEdit *source;
  QPushButton *browse, *refreshButton, *writeButton;
  QComboBox *mode, *destination;
  QLabel *imageInfo, *description, *status;
  struct Phase {
    QString name;
    QProgressBar *bar;
    QLabel *detail;
    QString state = "queued", unit;
    qint64 done = 0, total = 0, elapsed = 0;
    int loggedQuarter = 0;
    QElapsedTimer clock;
  };
  QGroupBox *progressBox;
  QFormLayout *phaseLayout;
  QVector<Phase> phases;
  QPlainTextEdit *log;
  QTimer *clock;
  QProcess *scanner, *worker;
  QJsonObject image, result;
  QJsonArray targets;
  QByteArray output;
  QString lastDiagnostic;
  bool busy = false, rescan = false;
  void refresh();
  void updateTargets();
  void updateControls();
  void start();
  Phase &phase(const QString &name, bool queued = false);
  void render(Phase &row);
  void updatePhase(const QJsonObject &event);
  void appendLog(const QString &line);
  void readOutput();
  void finish(bool success);
};
