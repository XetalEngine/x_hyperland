#pragma once
#include <QDialog>
#include <QJsonObject>
#include <QUrl>

class QLabel;
class QLineEdit;
class QPushButton;
class QBoxLayout;

class GoogleDriveSetup : public QDialog {
  Q_OBJECT
public:
  explicit GoogleDriveSetup(QWidget *parent);
  QJsonObject credentials() const;
  QUrl cloudUrl(const QString &path) const;
  void showError(const QString &message);
signals:
  void connectRequested();
protected:
  void resizeEvent(QResizeEvent *event) override;
  void showEvent(QShowEvent *event) override;
private:
  QLineEdit *appName, *clientId, *clientSecret;
  QLabel *feedback;
  QPushButton *connectButton;
  QString projectId;
  QBoxLayout *columns = nullptr;
  bool initiallyPositioned = false;
  void arrangeSteps(int width);
  void chooseJson();
  void importJson(const QString &path);
  void openCloudPage(const QString &path);
  void validate();
};
