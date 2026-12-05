#pragma once
#include <QtWidgets>

// Shared presentation for This PC and Network; data and actions stay with their views.
namespace ExplorerStyle {
QColor accent();
QFont font(const QString &mode, int size = 9);
int columnWidth(const QString &mode);
int rowHeight(const QString &mode, bool details = true);
void highlight(QPainter &painter, const QRectF &rect, const QString &mode,
               bool themed, const QPalette &palette, bool selected, bool hovered);
void caption(QPainter &painter, QRect rect, const QString &title, bool themed,
             const QPalette &palette, bool selected, bool focused);

class Heading : public QAbstractButton {
public:
  bool themed = false;
  explicit Heading(QWidget *parent = nullptr);
protected:
  void paintEvent(QPaintEvent *) override;
};
}
