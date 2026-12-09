#include "iso_burner_page.h"
#include "../language/translation.hpp"
#include <QtWidgets>
#include <QJsonDocument>
#include <QProcess>

namespace {
using FusionI18n::text;
QLabel *wrapped(QWidget *owner) {
  auto *label = new QLabel(owner);
  label->setTextFormat(Qt::PlainText);
  label->setWordWrap(true);
  return label;
}
QString capacity(qint64 bytes) { return QLocale().formattedDataSize(bytes); }
QString deviceMode(const QString &choice) { return choice == "ventoy" ? QStringLiteral("usb") : choice; }
}

IsoBurnerPage::IsoBurnerPage(const QString &profileRoot, QWidget *parent)
    : QWidget(parent), helper(profileRoot + "/control_panel/iso_burner.py") {
  setObjectName("isoBurnerTab");
  auto *layout = new QVBoxLayout(this);
  layout->setSpacing(12);
  auto *title = wrapped(this);
  title->setObjectName("panelTitle");
  title->setText(text("ISO Burner"));
  layout->addWidget(title);
  auto *imageBox = new QGroupBox(text("ISO image"), this);
  auto *imageLayout = new QVBoxLayout(imageBox);
  auto *imageRow = new QHBoxLayout;
  source = new QLineEdit(imageBox);
  source->setObjectName("isoSource");
  source->setReadOnly(true);
  source->setPlaceholderText(text("Choose an installer image…"));
  browse = new QPushButton(QIcon::fromTheme("document-open"), text("Choose ISO…"), imageBox);
  imageRow->addWidget(source, 1);
  imageRow->addWidget(browse);
  imageLayout->addLayout(imageRow);
  imageInfo = wrapped(imageBox);
  imageLayout->addWidget(imageInfo);
  layout->addWidget(imageBox);

  auto *targetBox = new QGroupBox(text("Destination"), this);
  auto *form = new QFormLayout(targetBox);
  form->setFieldGrowthPolicy(QFormLayout::ExpandingFieldsGrow);
  form->setRowWrapPolicy(QFormLayout::WrapLongRows);
  mode = new QComboBox(targetBox);
  mode->setObjectName("isoMode");
  mode->addItem(QIcon::fromTheme("drive-removable-media-usb"), text("USB drive (direct boot)"), "usb");
  mode->addItem(QIcon::fromTheme("drive-removable-media-usb"), text("Ventoy USB (multiboot)"), "ventoy");
  mode->addItem(QIcon::fromTheme("media-optical"), text("Optical disc (CD/DVD/Blu-ray)"), "optical");
  mode->addItem(QIcon::fromTheme("drive-harddisk"), text("GRUB recovery partition"), "recovery");
  form->addRow(text("Write to"), mode);
  auto *targetRow = new QHBoxLayout;
  destination = new QComboBox(targetBox);
  destination->setObjectName("isoDestination");
  destination->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
  refreshButton = new QPushButton(QIcon::fromTheme("view-refresh"), text("Refresh"), targetBox);
  targetRow->addWidget(destination, 1);
  targetRow->addWidget(refreshButton);
  form->addRow(text("Device"), targetRow);
  description = wrapped(targetBox);
  form->addRow(description);
  layout->addWidget(targetBox);

  auto *actions = new QHBoxLayout;
  writeButton = new QPushButton(QIcon::fromTheme("media-optical"), text("Burn ISO…"), this);
  writeButton->setObjectName("isoWrite");
  status = wrapped(this);
  actions->addWidget(writeButton);
  actions->addWidget(status, 1);
  layout->addLayout(actions);
  progressBox = new QGroupBox(text("Operation progress"), this);
  phaseLayout = new QFormLayout(progressBox);
  phaseLayout->setFieldGrowthPolicy(QFormLayout::AllNonFixedFieldsGrow);
  phaseLayout->setRowWrapPolicy(QFormLayout::WrapLongRows);
  progressBox->hide();
  layout->addWidget(progressBox);
  auto *logBox = new QGroupBox(text("Operation log"), this);
  auto *logLayout = new QVBoxLayout(logBox);
  log = new QPlainTextEdit(logBox);
  log->setObjectName("isoOperationLog");
  log->setReadOnly(true);
  log->setMaximumBlockCount(1000);
  log->setMinimumHeight(96);
  log->setAccessibleName(logBox->title());
  auto *scroll = log->verticalScrollBar();
  // Keep the newest line visible as step rows resize the log, unless the reader scrolled back.
  connect(scroll, &QScrollBar::rangeChanged, log, [scroll, previousEnd = 0](int, int end) mutable {
    const bool following = scroll->value() >= previousEnd;
    previousEnd = end;
    if (following) scroll->setValue(end);
  });
  logLayout->addWidget(log);
  layout->addWidget(logBox, 1);
  clock = new QTimer(this);
  clock->setInterval(1000);
  connect(clock, &QTimer::timeout, this, [this] {
    for (auto &row : phases) if (row.state == "running") render(row);
  });

  scanner = new QProcess(this);
  worker = new QProcess(this);
  worker->setProcessChannelMode(QProcess::MergedChannels);
  connect(browse, &QPushButton::clicked, this, [this] {
    const auto path = QFileDialog::getOpenFileName(this, text("Choose ISO…"), QDir::homePath(),
                                                   text("ISO images (*.iso *.ISO)"));
    if (!path.isEmpty()) selectImage(path, false);
  });
  connect(mode, &QComboBox::currentIndexChanged, this, [this] { destination->clear(); updateTargets(); });
  connect(destination, &QComboBox::currentIndexChanged, this, &IsoBurnerPage::updateControls);
  connect(refreshButton, &QPushButton::clicked, this, &IsoBurnerPage::refresh);
  connect(writeButton, &QPushButton::clicked, this, &IsoBurnerPage::start);
  connect(scanner, qOverload<int,QProcess::ExitStatus>(&QProcess::finished), this, [this](int code, QProcess::ExitStatus) {
    const auto reply = QJsonDocument::fromJson(scanner->readAllStandardOutput().trimmed()).object();
    if (rescan) { rescan = false; refresh(); return; }
    if (code || !reply["ok"].toBool()) {
      image = {}; targets = {};
      status->setText(text(reply["error"].toString("Could not list destinations.")));
    } else {
      image = reply["image"].toObject(); targets = reply["targets"].toArray();
      if (phases.isEmpty()) status->clear();
    }
    updateTargets();
  });
  connect(scanner, &QProcess::errorOccurred, this, [this](QProcess::ProcessError e) {
    if (e == QProcess::FailedToStart) {
      image = {}; targets = {}; status->setText(scanner->errorString()); updateTargets();
    }
  });
  connect(worker, &QProcess::readyReadStandardOutput, this, &IsoBurnerPage::readOutput);
  connect(worker, qOverload<int,QProcess::ExitStatus>(&QProcess::finished), this, [this](int code,QProcess::ExitStatus exit) {
    readOutput();
    if (result.isEmpty() && code && !lastDiagnostic.isEmpty()) result["error"] = lastDiagnostic;
    finish(exit == QProcess::NormalExit && !code && result["ok"].toBool());
  });
  connect(worker, &QProcess::errorOccurred, this, [this](QProcess::ProcessError e) {
    if (e == QProcess::FailedToStart) { result["error"] = worker->errorString(); finish(false); }
  });
  qApp->installEventFilter(this);
  updateTargets();
}

IsoBurnerPage::~IsoBurnerPage() {
  qApp->removeEventFilter(this);
  // QProcess can emit finished while QWidget is destroying its children.
  disconnect(scanner, nullptr, this, nullptr);
  disconnect(worker, nullptr, this, nullptr);
}

void IsoBurnerPage::showEvent(QShowEvent *event) {
  QWidget::showEvent(event);
  if (!busy && !window()->property("panelNavigationAudit").toBool()) refresh();
}
bool IsoBurnerPage::eventFilter(QObject *object, QEvent *event) {
  if (busy && object == window() && event->type() == QEvent::Close) {
    static_cast<QCloseEvent *>(event)->ignore();
    status->setText(text("Keep the destination connected until verification finishes."));
    return true;
  }
  return QWidget::eventFilter(object, event);
}
void IsoBurnerPage::selectImage(const QString &path, bool fromFileMenu) {
  if (busy) return;
  if (fromFileMenu) mode->setCurrentIndex(mode->findData("usb"));
  destination->setCurrentIndex(0);
  source->setText(QFileInfo(path).absoluteFilePath());
  source->setCursorPosition(0);
  image = {};
  refresh();
}
void IsoBurnerPage::refresh() {
  if (busy) return;
  if (scanner->state() != QProcess::NotRunning) { rescan = true; return; }
  if (phases.isEmpty()) status->setText(text("Checking image and destinations…"));
  scanner->start("/usr/bin/python3", {"-I", helper, "list"});
  scanner->write(QJsonDocument(QJsonObject{{"source",source->text()}}).toJson(QJsonDocument::Compact) + '\n');
  scanner->closeWriteChannel();
  updateControls();
}
void IsoBurnerPage::updateTargets() {
  const auto previous = destination->currentData().toJsonObject()["token"].toString();
  QSignalBlocker block(destination);
  destination->clear();
  destination->addItem(text("Choose a destination…"));
  int restore = 0;
  for (const auto &v : targets) {
    const auto target = v.toObject();
    if (!target["modes"].toArray().contains(deviceMode(mode->currentData().toString()))) continue;
    QStringList parts{target["path"].toString(), target["model"].toString()};
    if (!target["label"].toString().isEmpty()) parts << target["label"].toString();
    if (target["size"].toInteger() > 0) parts << capacity(target["size"].toInteger());
    destination->addItem(parts.join(" · "), target);
    if (target["token"].toString() == previous) restore = destination->count()-1;
  }
  destination->setCurrentIndex(restore);
  updateControls();
}
void IsoBurnerPage::updateControls() {
  const auto choice = mode->currentData().toString();
  const auto target = destination->currentData().toJsonObject();
  auto size = (choice == "recovery" ? image["recovery_bytes"] : image["bytes"]).toInteger();
  bool fits = !target.isEmpty();
  QString hint;
  if (choice == "recovery") {
    hint = target["kind"] == "part" ? text("This partition will be erased and added to GRUB. Other partitions are preserved.")
                                    : text("Choose a dedicated partition or an empty drive. On an empty drive, only the space needed for recovery is allocated.");
    if (!image.isEmpty() && image["recipe"].toString().isEmpty()) {
      fits = false;
      hint = text("GRUB recovery needs a loopback-capable Linux installer or compatible Windows setup media.");
    }
  } else if (choice == "usb") {
    hint = text("Writing the image replaces the contents of the selected USB drive.");
    const auto sector = target["sector"].toInteger(512);
    if (image["hybrid"].toBool()) {
      if (sector != 512 && !image["gpt4k"].toBool()) {
        fits = false; hint = text("The image partition table is incompatible with this drive’s logical sector size.");
      }
    } else if (image["windows_usb_bytes"].toInteger() > 0) {
      size = qMax(image["windows_usb_bytes"].toInteger(), 1024*1024 + 66560*sector);
      QStringList firmware;
      if (image["usb_efi"].toBool()) firmware << "UEFI";
      if (image["usb_bios"].toBool() && sector == 512) firmware << "BIOS";
      if (firmware.isEmpty()) {
        fits = false; hint = text("This installer has no compatible direct USB boot method for this drive.");
      } else {
        hint = text("Boots directly into the Windows installer (%1). The selected USB drive will be erased.").arg(firmware.join(" + "));
      }
    } else if (!image.isEmpty()) {
      fits = false;
      hint = image["optical_boot"].toBool()
               ? text("This ISO supports optical boot. Choose Ventoy USB to boot it from a USB drive.")
               : text("This ISO has no detectable USB or optical boot record.");
    }
  } else if (choice == "ventoy") {
    hint = text("Opens the Ventoy menu at startup. A new Ventoy installation erases the drive. Existing Ventoy files are kept.");
    if (!image.isEmpty() && !image["hybrid"].toBool() && !image["optical_boot"].toBool()) {
      fits = false; hint = text("This ISO has no detectable USB or optical boot record.");
    }
  } else {
    hint = text("Insert a blank writable disc with enough space for the ISO.");
    if (!image.isEmpty() && !image["optical_boot"].toBool()) {
      fits = false; hint = text("This ISO has no optical boot record.");
    }
  }
  if (!target.isEmpty() && choice != "optical") {
    const auto extra = choice == "recovery" && target["kind"] == "disk" ? 2*1024*1024LL :
                       choice == "ventoy" ? 64*1024*1024LL+size/100 : 0;
    if (size + extra > target["size"].toInteger()) {
      fits = false; hint = text("The destination is too small for this image.");
    }
  }
  if (target.isEmpty() && destination->count() == 1 && scanner->state() == QProcess::NotRunning && result.isEmpty())
    hint += ' ' + text("No eligible destination found.");
  description->setText(hint);
  imageInfo->setText(image.isEmpty() ? QString() : text("Image size: %1").arg(capacity(image["bytes"].toInteger())));
  if (!image.isEmpty() && choice == "recovery" && !image["recipe"].toString().isEmpty())
    imageInfo->setText(imageInfo->text()+" · "+text("Recovery space: %1").arg(capacity(size)));
  browse->setEnabled(!busy); mode->setEnabled(!busy); destination->setEnabled(!busy);
  refreshButton->setEnabled(!busy && scanner->state() == QProcess::NotRunning);
  writeButton->setEnabled(!busy && !image.isEmpty() && fits && scanner->state() == QProcess::NotRunning);
}
void IsoBurnerPage::start() {
  if (!writeButton->isEnabled()) return;
  const auto target = destination->currentData().toJsonObject();
  const auto choice = mode->currentData().toString();
  QJsonObject request{{"source",source->text()},{"source_token",image["source_token"]},
                      {"mode",deviceMode(choice)},{"path",target["path"]},{"token",target["token"]}};
  if (deviceMode(choice) == "usb") request["usb_method"] = choice == "ventoy" ? "ventoy" : "direct";
  QMessageBox confirm(QMessageBox::Warning, text("Burn ISO…"), source->text() + "\n→ " + destination->currentText(),
                      QMessageBox::Cancel, this);
  confirm.setTextFormat(Qt::PlainText);
  confirm.setInformativeText(mode->currentText() + "\n\n" + description->text());
  auto *write = confirm.addButton(text("Write and verify"), QMessageBox::DestructiveRole);
  confirm.setDefaultButton(QMessageBox::Cancel);
  confirm.exec();
  if (confirm.clickedButton() != write) return;
  busy = true; result = {}; output.clear(); lastDiagnostic.clear();
  phases.clear();
  while (phaseLayout->rowCount()) phaseLayout->removeRow(0);
  progressBox->hide();
  log->clear();
  appendLog(source->text() + " → " + destination->currentText() + " · " + mode->currentText());
  status->setText(text("Checking image and destinations…"));
  appendLog(status->text());
  clock->start();
  updateControls();
  worker->start("/usr/bin/python3", {"-I", helper, "burn"});
  worker->write(QJsonDocument(request).toJson(QJsonDocument::Compact)+'\n');
  worker->closeWriteChannel();
}

IsoBurnerPage::Phase &IsoBurnerPage::phase(const QString &name, bool queued) {
  for (auto &row : phases) if (row.name == name) return row;
  qsizetype index = phases.size();
  if (!queued) {
    // Optional work (e.g. a solid WIM conversion) precedes the next queued step.
    for (qsizetype i = 0; i < phases.size(); ++i)
      if (phases[i].state == "queued") { index = i; break; }
  }
  auto *bar = new QProgressBar(progressBox);
  bar->setRange(0, 100);
  bar->setValue(0);
  bar->setTextVisible(false);
  bar->setAccessibleName(text(name));
  auto *detail = wrapped(progressBox);
  detail->setAlignment(Qt::AlignRight | Qt::AlignVCenter);
  auto *field = new QHBoxLayout;
  field->addWidget(bar, 3);
  field->addWidget(detail, 2);
  auto *label = new QLabel(text(name), progressBox);
  label->setTextFormat(Qt::PlainText);
  label->setBuddy(bar);
  phaseLayout->insertRow(int(index), label, field);
  phases.insert(index, {name, bar, detail});
  render(phases[index]);
  progressBox->show();
  return phases[index];
}

void IsoBurnerPage::render(Phase &row) {
  const bool complete = row.state == "complete", running = row.state == "running";
  const int percent = complete ? 100 : row.total ? int(100.0 * row.done / row.total) : 0;
  row.bar->setValue(percent);
  QStringList details;
  if (row.state == "queued") details << text("Not started");
  else if (row.state == "skipped") details << text("Skipped");
  else if (row.state == "failed") details << text("Failed");
  else if (complete || row.total) details << QLocale().toString(percent) + "%";
  else details << text("Working…");
  const qint64 ms = running && row.clock.isValid() ? row.clock.elapsed() : row.elapsed;
  if (row.unit == "bytes") {
    details << capacity(row.done) + " / " + capacity(row.total);
    if (ms >= 1000 && row.done > 0) details << capacity(qint64(1000.0 * row.done / ms)) + "/s";
  } else if (row.unit == "items") {
    details << text("%1 of %2 items").arg(QLocale().toString(row.done), QLocale().toString(row.total));
  }
  if (row.clock.isValid())
    details << QString("%1:%2").arg(ms/60000).arg(ms/1000%60, 2, 10, QChar('0'));
  row.detail->setText(details.join(" · "));
  row.bar->setAccessibleDescription(row.detail->text());
}

void IsoBurnerPage::updatePhase(const QJsonObject &event) {
  auto &row = phase(event["step"].toString());
  const auto state = event["state"].toString();
  if (state == "running") {
    row.clock.start();
    status->setText(text(row.name));
    appendLog(status->text());
  }
  if (!state.isEmpty()) row.state = state;
  if (event.contains("total")) {
    row.total = event["total"].toInteger();
    row.done = qBound<qint64>(0, event["done"].toInteger(), row.total);
    row.unit = event["unit"].toString();
  }
  if (state == "complete" && row.total) row.done = row.total;
  if (row.clock.isValid()) row.elapsed = row.clock.elapsed();
  render(row);
  const int quarter = row.bar->value() / 25;
  if (state == "complete" || state == "skipped" || quarter > row.loggedQuarter) {
    appendLog(text(row.name) + " · " + row.detail->text());
    row.loggedQuarter = quarter;
  }
}

void IsoBurnerPage::appendLog(const QString &line) {
  log->appendPlainText(QTime::currentTime().toString("HH:mm:ss") + "  " + line.left(3000));
}

void IsoBurnerPage::readOutput() {
  output += worker->readAllStandardOutput();
  if (worker->state() == QProcess::NotRunning && !output.isEmpty() && !output.endsWith('\n')) output += '\n';
  qsizetype newline;
  while ((newline = output.indexOf('\n')) >= 0) {
    const auto line = output.left(newline).trimmed(); output.remove(0,newline+1);
    if (line.isEmpty()) continue;
    const auto event = QJsonDocument::fromJson(line).object();
    if (event.isEmpty()) {
      lastDiagnostic = QString::fromUtf8(line).right(1200);
      appendLog(lastDiagnostic);
      continue;
    }
    for (const auto &name : event["plan"].toArray()) phase(name.toString(), true);
    if (event.contains("step")) updatePhase(event);
    if (event.contains("stage") && !event.contains("ok")) {
      status->setText(text(event["stage"].toString()));
      appendLog(status->text());
    }
    if (event.contains("log")) appendLog(event["log"].toString());
    if (event.contains("ok")) result = event;
  }
}
void IsoBurnerPage::finish(bool success) {
  clock->stop();
  busy = false;
  if (!success) {
    for (auto &row : phases) if (row.state == "running") {
      row.elapsed = row.clock.elapsed();
      row.state = "failed";
      render(row);
      appendLog(text(row.name) + " · " + row.detail->text());
    }
  }
  status->setText(success ? text("Write verified. The installer is ready.")
                          : text(result["error"].toString("The write did not complete.")));
  appendLog(status->text());
  // Require a fresh device inventory and an explicit selection for another write.
  targets = {}; updateTargets();
}
