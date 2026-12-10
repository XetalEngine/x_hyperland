#pragma once
#include "drives.h"
#include "../control_panel/backend/drivelabel.h"

class StorageChart;

class DrivePreview : public QScrollArea {
  Q_OBJECT
public:
  explicit DrivePreview(QWidget *parent = nullptr);
  void setVolume(const Volume &volume);
signals:
  void propertiesRequested(const Volume &volume);
protected:
  void changeEvent(QEvent *event) override;
private:
  Volume volume;
  QLabel *art = nullptr, *heading, *status, *hint, *empty;
  QWidget *details;
  StorageChart *chart;
  QMap<QString, QLabel *> metrics, fields;
  void updateIcon();
};

class DriveProperties : public QDialog {
  Q_OBJECT
public:
  DriveProperties(const Volume &volume, Drives *drives, QWidget *parent = nullptr,
                 DriveLabelService::Transport transport = {});
  void reject() override;

private:
  Volume volume;
  bool connected = true;
  StorageChart *chart;
  QLabel *heading, *status, *usageHint;
  QLabel *used, *usedBytes, *free, *freeBytes, *reserved, *reservedBytes;
  QLabel *capacity, *capacityBytes;
  QLabel *device, *physical, *filesystem, *mount, *access, *uuid;
  QWidget *reservedRow;
  QPushButton *open, *firstMount, *apply;
  QLineEdit *labelEdit;
  QLabel *editStatus;
  DriveLabelService *labelService;
  QString savedLabel, labelBlock, failure;
  bool savedAuto = false, autoAvailable = false, saving = false, closeAfterSave = false;
  bool dirty() const;
  void updateEditors();
  void applyChanges(bool closeWhenSaved);
  void finishApply();
  void applyFailed(const QString &message);
  QCheckBox *automatic;
  Drives *manager;
  void refresh();
  QString summary() const;
};
