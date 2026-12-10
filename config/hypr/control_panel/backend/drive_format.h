#pragma once
#include <QDialog>
#include <QJsonObject>
class QCheckBox;
class QComboBox;
class QLabel;
class QProcess;
class QPushButton;

class DriveFormatDialog : public QDialog {
public:
    DriveFormatDialog(QWidget *parent, const QString &profile, const QString &device,
                      quint64 size, const QString &uuid, const QString &sequence);
    void reject() override;
private:
    void run(const QJsonObject &request);
    void loaded(const QJsonObject &snapshot);
    void confirm();
    QString helper, device;
    QJsonObject reviewed;
    QLabel *details, *status;
    QComboBox *formats;
    QCheckBox *overwrite;
    QPushButton *apply, *cancel;
    QProcess *worker;
    bool writing = false;
};
