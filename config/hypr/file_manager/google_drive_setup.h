#pragma once
#include <QDialog>
#include <QJsonObject>
#include <QUrl>

class QLabel;
class QLineEdit;
class QPushButton;

class GoogleDriveSetup : public QDialog {
  Q_OBJECT
public:
  explicit GoogleDriveSetup(QWidget *parent);
  QJsonObject credentials() const;
  QUrl cloudUrl(const QString &path) const;
  void showError(const QString &message);
signals:
  void connectRequested();
private:
  QLineEdit *appName, *clientId, *clientSecret;
  QLabel *feedback;
  QPushButton *connectButton;
  QString projectId;
  void chooseJson();
  void importJson(const QString &path);
  void openCloudPage(const QString &path);
  void validate();
};
