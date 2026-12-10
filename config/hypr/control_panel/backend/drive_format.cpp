#include "drive_format.h"
#include <QtWidgets>
#include <QProcess>

DriveFormatDialog::DriveFormatDialog(QWidget *parent, const QString &profile, const QString &path,
                                     quint64 size, const QString &uuid, const QString &sequence)
    : QDialog(parent), helper(profile + "/control_panel/drive_format.py"), device(path) {
    setObjectName("driveFormatDialog");
    setWindowTitle(tr("Format drive"));
    setMinimumWidth(430);
    auto *layout = new QVBoxLayout(this);
    details = new QLabel(device, this);
    details->setTextFormat(Qt::PlainText);
    details->setWordWrap(true);
    layout->addWidget(details);
    auto *form = new QFormLayout;
    formats = new QComboBox(this);
    formats->setObjectName("formatFilesystem");
    form->addRow(tr("File system"), formats);
    layout->addLayout(form);
    overwrite = new QCheckBox(tr("Overwrite with zeroes first (slower)"), this);
    layout->addWidget(overwrite);
    status = new QLabel(tr("Checking the selected device…"), this);
    status->setWordWrap(true);
    status->setTextFormat(Qt::PlainText);
    layout->addWidget(status);
    auto *buttons = new QDialogButtonBox(QDialogButtonBox::Cancel, this);
    cancel = buttons->button(QDialogButtonBox::Cancel);
    apply = buttons->addButton(tr("Format…"), QDialogButtonBox::ActionRole);
    apply->setObjectName("confirmFormat");
    cancel->setDefault(true); apply->setAutoDefault(false);
    apply->setEnabled(false); formats->setEnabled(false); overwrite->setEnabled(false);
    layout->addWidget(buttons);
    connect(cancel, &QPushButton::clicked, this, &QDialog::reject);
    connect(apply, &QPushButton::clicked, this, &DriveFormatDialog::confirm);
    worker = new QProcess(this);
    connect(worker, &QProcess::errorOccurred, this, [this](QProcess::ProcessError error) {
        if (error == QProcess::FailedToStart) {
            writing = false; cancel->setEnabled(true); status->setText(worker->errorString());
        }
    });
    connect(worker, &QProcess::finished, this, [this](int code, QProcess::ExitStatus exit) {
        const bool finishedWrite = writing;
        writing = false; cancel->setEnabled(true);
        if (code || exit != QProcess::NormalExit) {
            const auto message = QString::fromUtf8(worker->readAllStandardError()).trimmed();
            status->setText(message.isEmpty() ? tr("The storage service could not complete the operation.") : message);
        } else if (finishedWrite) {
            accept();
        } else {
            loaded(QJsonDocument::fromJson(worker->readAllStandardOutput()).object());
        }
    });
    run({{"action", "inspect"}, {"device", device}, {"size", QString::number(size)}, {"uuid", uuid}, {"sequence", sequence}});
}

void DriveFormatDialog::run(const QJsonObject &request) {
    worker->start("python3", {helper});
    worker->write(QJsonDocument(request).toJson(QJsonDocument::Compact));
    worker->closeWriteChannel();
}

void DriveFormatDialog::loaded(const QJsonObject &snapshot) {
    reviewed = snapshot;
    if (reviewed["device"].toString() != device || reviewed["identity"].toArray().isEmpty()) {
        status->setText(tr("Could not verify the selected device.")); return;
    }
    QStringList fields{device, QLocale().formattedDataSize(reviewed["size"].toString().toLongLong())};
    for (const auto key : {"label", "type", "filesystem"})
        if (!reviewed[key].toString().isEmpty()) fields << reviewed[key].toString();
    details->setText(fields.join(" · "));
    const auto blocked = reviewed["blocked"].toString();
    if (!blocked.isEmpty()) { status->setText(blocked); return; }
    const auto options = reviewed["formats"].toObject();
    int defaultIndex = -1;
    const auto previous = reviewed["filesystem"].toString();
    auto *model = qobject_cast<QStandardItemModel *>(formats->model());
    for (auto it = options.begin(); it != options.end(); ++it) {
        const auto fs = it.value().toObject();
        const bool available = fs["available"].toBool();
        const QString title = fs["title"].toString();
        const int index = formats->count();
        formats->addItem(available ? title : tr("%1 (requires %2)").arg(title, fs["utility"].toString()), it.key());
        if (!available) model->item(index)->setEnabled(false);
        else if (defaultIndex < 0 || it.key() == previous ||
                 (it.key() == "ext4" && formats->itemData(defaultIndex).toString() != previous))
            defaultIndex = index;
    }
    if (defaultIndex < 0) { status->setText(tr("No supported filesystem formatter is installed.")); return; }
    formats->setCurrentIndex(defaultIndex);
    QStringList warning;
    if (reviewed["partitions"].toInt())
        warning << tr("Formatting this entire drive erases its partition table and all %1 partitions.").arg(reviewed["partitions"].toInt());
    else if (reviewed["filesystem"] == QStringLiteral("LVM2_member"))
        warning << tr("This is an LVM physical volume. Formatting it destroys volume-group data stored here.");
    else
        warning << tr("Formatting permanently erases the contents of the selected device.");
    const auto mounts = reviewed["mounts"].toArray();
    if (!mounts.isEmpty()) {
        warning << tr("The volume will first be unmounted from %1.").arg(mounts.first().toString());
        apply->setText(tr("Unmount and format…"));
    }
    status->setText(warning.join('\n'));
    formats->setEnabled(true); overwrite->setEnabled(true); apply->setEnabled(true);
}

void DriveFormatDialog::confirm() {
    QMessageBox prompt(QMessageBox::Warning, tr("Confirm format"),
        tr("Permanently format %1 as %2?").arg(device, formats->currentText()) + "\n\n" + status->text(),
        QMessageBox::Cancel, this);
    prompt.setTextFormat(Qt::PlainText);
    auto *erase = prompt.addButton(tr("Format"), QMessageBox::DestructiveRole);
    prompt.setDefaultButton(QMessageBox::Cancel);
    prompt.exec();
    if (prompt.clickedButton() != erase) return;
    writing = true; apply->setEnabled(false); formats->setEnabled(false);
    cancel->setEnabled(false); overwrite->setEnabled(false);
    status->setText(tr("Formatting %1…").arg(device));
    run({{"action", "format"}, {"device", device}, {"filesystem", formats->currentData().toString()},
         {"overwrite", overwrite->isChecked()}, {"identity", reviewed["identity"]}, {"mounts", reviewed["mounts"]}});
}

void DriveFormatDialog::reject() {
    if (!writing) QDialog::reject();
}
