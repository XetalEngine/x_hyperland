#include "explorer_style.h"

namespace ExplorerStyle {
QColor accent() {
  const auto value = qApp->property("fusionAccent").value<QColor>();
  return value.isValid() ? value : qApp->palette().color(QPalette::Highlight);
}
QFont font(const QString &mode, int size) {
  QFont result(mode == "winme" ? "Tahoma" : "Segoe UI", size);
  result.setStyleHint(QFont::SansSerif);
  return result;
}
int columnWidth(const QString &mode) { return mode == "winme" ? 100 : mode == "win11" ? 330 : 310; }
int rowHeight(const QString &mode, bool details) { return mode == "winme" ? 96 : !details ? 70 : mode == "win11" ? 92 : 78; }
void highlight(QPainter &p, const QRectF &rect, const QString &mode, bool themed,
               const QPalette &colors, bool selected, bool hovered) {
  if (mode == "winme" || (!selected && !hovered)) return;
  QLinearGradient shade(rect.topLeft(), rect.bottomLeft());
  shade.setColorAt(0, QColor(selected ? "#e5f2ff" : "#f5faff"));
  shade.setColorAt(1, QColor(selected ? "#cfe4fa" : "#e9f3fc"));
  if (themed) {
    const auto fill = colors.color(selected ? QPalette::Highlight : QPalette::AlternateBase);
    shade.setColorAt(0, fill); shade.setColorAt(1, fill);
  }
  p.setPen(themed ? accent() : QColor(selected ? "#7da6cf" : "#b9d5ef")); p.setBrush(shade);
  p.drawRoundedRect(rect.adjusted(.5, .5, -.5, -.5), mode == "win11" ? 5 : 2, mode == "win11" ? 5 : 2);
}
void caption(QPainter &p, QRect rect, const QString &title, bool themed,
             const QPalette &colors, bool selected, bool focused) {
  const auto label = p.fontMetrics().elidedText(title, Qt::ElideRight, 2 * rect.width());
  QTextLayout text(label, p.font()); QTextOption option;
  option.setWrapMode(QTextOption::WrapAtWordBoundaryOrAnywhere); option.setAlignment(Qt::AlignHCenter);
  text.setTextOption(option); text.beginLayout(); qreal height = 0;
  for (int row = 0; row < 2; ++row) {
    auto line = text.createLine(); if (!line.isValid()) break;
    line.setLineWidth(rect.width()); line.setPosition(QPointF(0, height)); height += line.height();
  }
  text.endLayout(); rect.setHeight(qCeil(height));
  if (selected) p.fillRect(rect, themed ? colors.color(QPalette::Highlight) : QColor("#0a246a"));
  const auto color = themed ? colors.color(selected ? QPalette::HighlightedText : QPalette::Text)
                            : QColor(selected ? Qt::white : Qt::black);
  p.setPen(color); text.draw(&p, rect.topLeft());
  if (focused) { p.setPen(QPen(color, 1, Qt::DotLine)); p.setBrush(Qt::NoBrush); p.drawRect(rect.adjusted(0, 0, -1, -1)); }
}
Heading::Heading(QWidget *parent) : QAbstractButton(parent) {
  setCheckable(true); setChecked(true); setFocusPolicy(Qt::StrongFocus); setFixedHeight(29);
  setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
}
void Heading::paintEvent(QPaintEvent *) {
  QPainter p(this); p.setRenderHint(QPainter::Antialiasing); p.setFont(ExplorerStyle::font("win7", 10));
  const auto colors = qApp->palette();
  p.setPen(QPen(themed ? colors.color(QPalette::PlaceholderText) : QColor("#777777"), 1.2)); p.setBrush(Qt::NoBrush);
  QPainterPath arrow; arrow.moveTo(4, isChecked() ? 11 : 9); arrow.lineTo(8, 15); arrow.lineTo(isChecked() ? 12 : 4, isChecked() ? 11 : 21); p.drawPath(arrow);
  p.setPen(themed ? colors.color(QPalette::Text) : QColor("#1b4b86")); p.drawText(QRect(19, 0, width() - 22, height()), Qt::AlignVCenter, text());
  const int left = 28 + p.fontMetrics().horizontalAdvance(text());
  p.setPen(themed ? colors.color(QPalette::Midlight) : QColor("#dedede")); if (left < width()) p.drawLine(left, 15, width(), 15);
  if (hasFocus()) { p.setPen(QPen(themed ? accent() : QColor("#999999"), 1, Qt::DotLine)); p.drawRect(rect().adjusted(1, 1, -2, -2)); }
}
}
