#pragma once
#include <QtWidgets>
#include <cmath>

class FavoriteButton final : public QAbstractButton {
  bool showOnHover = false;
public:
  explicit FavoriteButton(QWidget *parent) : QAbstractButton(parent) {
    setObjectName("panelFavorite");
    setCheckable(true);
    setFixedSize(34, 34);
    setFocusPolicy(Qt::StrongFocus);
    setCursor(Qt::PointingHandCursor);
    setEnabled(false);
  }
  void setShowOnHover(bool enabled) { showOnHover = enabled; update(); }

protected:
  void paintEvent(QPaintEvent *) override {
    if (showOnHover && !isChecked() && !hasFocus() && !underMouse() &&
        !parentWidget()->hasFocus() && !parentWidget()->underMouse()) return;
    QPainter painter(this);
    painter.setRenderHint(QPainter::Antialiasing);
    const auto accent = palette().color(QPalette::Link);
    if (!isEnabled()) painter.setOpacity(.45);
    if (underMouse() || hasFocus() || isChecked()) {
      auto background = accent;
      background.setAlpha(isDown() ? 65 : underMouse() ? 42 : 24);
      painter.setBrush(background);
      painter.setPen(hasFocus() ? QPen(accent, 1.5) : QPen(Qt::NoPen));
      painter.drawRoundedRect(QRectF(rect()).adjusted(1, 1, -1, -1), 7, 7);
    }
    QPainterPath star;
    constexpr double pi = 3.14159265358979323846;
    for (int i = 0; i < 10; ++i) {
      const double angle = -pi/2 + i*pi/5;
      const double radius = i%2 ? 4.2 : 9.4;
      const QPointF point(width()/2.0 + radius*std::cos(angle),
                          height()/2.0 + .8 + radius*std::sin(angle));
      if (!i) star.moveTo(point); else star.lineTo(point);
    }
    star.closeSubpath();
    painter.setPen(QPen(isChecked() || underMouse() || hasFocus() ? accent
                       : palette().color(QPalette::PlaceholderText), 1.5,
                       Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
    painter.setBrush(isChecked() ? QBrush(accent) : QBrush(Qt::NoBrush));
    painter.drawPath(star);
  }
};

class ToolButton final : public QPushButton {
  QString title, detail, iconName;
  bool classic = false;
  FavoriteButton *favorite;

  QFont classicLabelFont() const {
    auto label = font();
    if (label.pixelSize() > 0) label.setPixelSize(label.pixelSize() + 3);
    else label.setPointSizeF(label.pointSizeF() + 2);
    label.setWeight(QFont::Medium);
    return label;
  }

  void positionFavorite() {
    QRect area(width() - favorite->width() - (classic ? 4 : 12), (height() - favorite->height()) / 2,
               favorite->width(), favorite->height());
    favorite->move(classic ? QStyle::visualRect(layoutDirection(), rect(), area).topLeft() : area.topLeft());
  }

public:
  ToolButton(const QJsonObject &data, QWidget *parent)
      : QPushButton(parent), title(data["title"].toString()),
        detail(data["description"].toString()), iconName(data["icon"].toString()),
        favorite(new FavoriteButton(this)) {
    setText(title);
    setAccessibleName(title);
    setToolTip(detail);
    setMinimumHeight(72);
    setCursor(Qt::PointingHandCursor);
    setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
    setObjectName("panelTool");
    setProperty("toolId", data["id"].toString());
    favorite->setProperty("toolId", data["id"].toString());
    setIcon(QIcon::fromTheme(iconName, style()->standardIcon(QStyle::SP_ComputerIcon)));
    setFavoriteState(false, false, false);
  }
  FavoriteButton *favoriteButton() const { return favorite; }
  void setClassic(bool enabled) {
    if (classic == enabled) return;
    classic = enabled;
    setMinimumHeight(classic ? 0 : 72);
    favorite->setShowOnHover(classic);
    positionFavorite();
    updateGeometry();
    update();
  }
  QSize sizeHint() const override {
    return classic ? QSize(240, qMax(64, QFontMetrics(classicLabelFont()).lineSpacing() * 2 + 12))
                   : QPushButton::sizeHint();
  }
  QSize minimumSizeHint() const override {
    return classic ? QSize(104, sizeHint().height()) : QPushButton::minimumSizeHint();
  }
  void setFavoriteState(bool checked, bool available, bool pending, const QString &error = {}) {
    if (!pending) favorite->setChecked(checked);
    favorite->setEnabled(available && !pending);
    const QString action = favorite->isChecked() ? "Remove %1 from Apps Favorites" : "Add %1 to Apps Favorites";
    favorite->setAccessibleName(action.arg(title));
    favorite->setToolTip(pending ? "Saving to Favorites…" : !error.isEmpty() ? error
                        : !available ? "Loading Favorites…" : action.arg(title));
    favorite->update();
  }

protected:
  bool hitButton(const QPoint &position) const override {
    // A second click while the star is saving must never open the page below it.
    return QPushButton::hitButton(position) && !favorite->geometry().contains(position);
  }
  void resizeEvent(QResizeEvent *event) override {
    QPushButton::resizeEvent(event);
    positionFavorite();
  }
  bool event(QEvent *event) override {
    if ((event->type() == QEvent::Enter || event->type() == QEvent::Leave ||
         event->type() == QEvent::FocusIn || event->type() == QEvent::FocusOut) && classic)
      favorite->update();
    return QPushButton::event(event);
  }
  void paintEvent(QPaintEvent *) override {
    QPainter p(this);
    p.setRenderHint(QPainter::Antialiasing);
    const bool onStar = favorite->geometry().contains(mapFromGlobal(QCursor::pos()));
    const bool highlighted = (underMouse() && !onStar) || hasFocus() || isDown();
    if (!classic || highlighted) {
      p.setBrush(palette().color(highlighted ? QPalette::Highlight : QPalette::AlternateBase));
      p.setPen(QPen(palette().color(highlighted ? QPalette::Link : QPalette::Midlight), hasFocus() ? 1.5 : 1));
      const auto corner = qApp->property("xetalPanelCardRadius");
      const auto radius = corner.isValid() ? corner.toInt() : 10;
      p.drawRoundedRect(QRectF(rect()).adjusted(1, 1, -1, -1), radius, radius);
    }
    const auto toolIcon = QIcon::fromTheme(iconName, icon());
    if (classic) {
      const auto direction = layoutDirection();
      const QRect iconArea(8, (height() - 36) / 2, 36, 36);
      const QRect labelArea(56, 2, width() - 56 - favorite->width() - 10, height() - 4);
      toolIcon.paint(&p, QStyle::visualRect(direction, rect(), iconArea));
      p.setFont(classicLabelFont());
      p.setPen(palette().color(highlighted ? QPalette::HighlightedText : QPalette::Link));
      QTextOption label;
      label.setTextDirection(direction);
      label.setAlignment(QStyle::visualAlignment(direction, Qt::AlignLeft) | Qt::AlignVCenter);
      label.setWrapMode(QTextOption::WrapAtWordBoundaryOrAnywhere);
      p.drawText(QStyle::visualRect(direction, rect(), labelArea), title, label);
      return;
    }
    toolIcon.paint(&p, QRect(13, 14, 42, 42));
    auto f = font();
    f.setBold(true);
    p.setFont(f);
    p.setPen(palette().color(highlighted ? QPalette::HighlightedText : QPalette::Text));
    const int textWidth = qMax(0, favorite->x() - 12 - 69);
    p.drawText(QRect(69, 12, textWidth, 25), Qt::AlignVCenter,
               p.fontMetrics().elidedText(title, Qt::ElideRight, textWidth));
    f.setBold(false);
    f.setPointSizeF(qMax(8., f.pointSizeF() - 1));
    p.setFont(f);
    p.setPen(palette().color(highlighted ? QPalette::HighlightedText : QPalette::PlaceholderText));
    p.drawText(QRect(69, 38, textWidth, 22), Qt::AlignVCenter,
               p.fontMetrics().elidedText(detail, Qt::ElideRight, textWidth));
  }
};
