#include "icon_labels.h"
#include "core.h"

namespace Fusion {
IconLabels IconLabels::read(const QSettings &settings) {
  IconLabels result;
  const auto number = [&](const QString &name, int fallback, int low, int high) {
    bool valid;
    const int value = settings.value("iconLabels/"+name, fallback).toInt(&valid);
    return valid ? qBound(low, value, high) : fallback;
  };
  result.shortenAfter = number("shortenAfter", result.shortenAfter, 1, 255);
  result.maxLines = number("maxLines", result.maxLines, 1, 8);
  result.wrapWidth = number("wrapWidth", result.wrapWidth, 8, 48);
  result.alwaysFull = settings.value("iconLabels/alwaysFull", false).toBool();
  return result;
}

void IconLabels::save(QSettings &settings) const {
  settings.setValue("iconLabels/shortenAfter", shortenAfter);
  settings.setValue("iconLabels/maxLines", maxLines);
  settings.setValue("iconLabels/wrapWidth", wrapWidth);
  settings.setValue("iconLabels/alwaysFull", alwaysFull);
}

int IconLabels::textWidth(const QFontMetrics &metrics) const {
  return qMax(1, metrics.horizontalAdvance('0')) * wrapWidth;
}

QStringList IconLabels::lines(QString name, const QFont &font, int width, bool selected) const {
  const bool full = selected || alwaysFull;
  if (!full && name.size() > shortenAfter) {
    QTextBoundaryFinder letters(QTextBoundaryFinder::Grapheme, name);
    int end = 0;
    for (int i = 0; i < shortenAfter && end >= 0; ++i) end = letters.toNextBoundary();
    if (end >= 0) name.truncate(end);
  }
  name.replace('\n', QChar::LineSeparator);
  QTextLayout layout(name, font);
  QTextOption option;
  option.setWrapMode(QTextOption::WrapAtWordBoundaryOrAnywhere);
  layout.setTextOption(option);
  QStringList result;
  layout.beginLayout();
  while (full || result.size() < maxLines) {
    auto line = layout.createLine();
    if (!line.isValid()) break;
    line.setLineWidth(qMax(1, width));
    QString text = name.mid(line.textStart(), line.textLength());
    if (text.endsWith(QChar::LineSeparator)) text.chop(1);
    result.append(text);
  }
  layout.endLayout();
  return result;
}

IconLabelEditor::IconLabelEditor(const IconLabels &initial) {
  auto *layout = new QVBoxLayout(this);
  auto *controls = new QGroupBox(tr("File and folder names"));
  auto *form = new QFormLayout(controls);
  auto *hint = new QLabel(tr("These settings apply to icon views in Fusion Files and on the desktop. Select an icon to read its full name."));
  hint->setWordWrap(true);
  form->addRow(hint);
  always = new QCheckBox(tr("Always show full names, even before selection"));
  always->setObjectName("iconLabelsAlwaysFull");
  always->setChecked(initial.alwaysFull);
  form->addRow(always);
  auto spin = [form](const QString &caption, const QString &id, int low, int high, int value) {
    auto *box = new QSpinBox;
    box->setObjectName(id); box->setRange(low, high); box->setValue(value);
    form->addRow(caption, box);
    return box;
  };
  limit = spin(tr("Shorten after"), "iconLabelsShortenAfter", 1, 255, initial.shortenAfter);
  limit->setSuffix(tr(" characters"));
  rows = spin(tr("Maximum lines before selection"), "iconLabelsMaxLines", 1, 8, initial.maxLines);
  wrap = spin(tr("Wrap width"), "iconLabelsWrapWidth", 8, 48, initial.wrapWidth);
  wrap->setSuffix(tr(" characters wide"));
  wrap->setToolTip(tr("Approximate width of each line. Words wrap earlier when needed."));
  layout->addWidget(controls);

  auto *preview = new QGroupBox(tr("Folder preview"));
  auto *grid = new QGridLayout(preview);
  auto *name = new QLineEdit(tr("Summer holiday photos and videos from the Scottish Highlands"));
  name->setObjectName("iconLabelSampleName");
  name->setMaxLength(255);
  name->setAccessibleName(tr("Preview folder name"));
  auto *caption = new QLabel(tr("Try a folder name"));
  caption->setBuddy(name);
  grid->addWidget(caption, 0, 0, 1, 2);
  grid->addWidget(name, 1, 0, 1, 2);
  auto makeSample = [&](int column, bool selected) {
    auto *title = new QLabel(selected ? tr("Selected") : tr("Before selection"));
    grid->addWidget(title, 2, column, Qt::AlignHCenter);
    auto *tile = new QFrame;
    tile->setAutoFillBackground(true);
    tile->setBackgroundRole(selected ? QPalette::Highlight : QPalette::Base);
    auto *box = new QVBoxLayout(tile);
    box->setContentsMargins(6,4,6,4); box->setSpacing(4);
    auto *picture = new QLabel;
    picture->setPixmap(icon("folder").pixmap(64, 64));
    box->addWidget(picture, 0, Qt::AlignHCenter);
    auto *label = new QLabel;
    label->setObjectName(selected ? "iconLabelSelectedPreview" : "iconLabelRestPreview");
    label->setTextFormat(Qt::PlainText); label->setAlignment(Qt::AlignHCenter | Qt::AlignTop);
    label->setForegroundRole(selected ? QPalette::HighlightedText : QPalette::Text);
    box->addWidget(label);
    grid->addWidget(tile, 3, column, Qt::AlignHCenter | Qt::AlignTop);
    grid->setColumnStretch(column, 1);
    return label;
  };
  auto *rest = makeSample(0, false);
  auto *selected = makeSample(1, true);
  layout->addWidget(preview);
  layout->addStretch();
  refreshPreview = [this, name, preview, rest, selected] {
    const auto options = values();
    limit->setEnabled(!options.alwaysFull);
    rows->setEnabled(!options.alwaysFull);
    // Each preview gets half the available width on smaller windows.
    for (auto *label : {rest, selected}) {
      const int width = qBound(1, options.textWidth(label->fontMetrics()), qMax(1, preview->contentsRect().width()/2 - 30));
      label->setFixedWidth(width);
      label->setText(options.lines(name->text(), label->font(), width, label == selected).join('\n'));
    }
  };
  for (auto *box : {limit, rows, wrap}) connect(box, &QSpinBox::valueChanged, this, refreshPreview);
  connect(always, &QCheckBox::toggled, this, refreshPreview);
  connect(name, &QLineEdit::textChanged, this, refreshPreview);
  refreshPreview();
}

void IconLabelEditor::resizeEvent(QResizeEvent *event) {
  QWidget::resizeEvent(event);
  refreshPreview();
}

IconLabels IconLabelEditor::values() const {
  return {limit->value(), rows->value(), wrap->value(), always->isChecked()};
}
}
