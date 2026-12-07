#pragma once
#include <QtWidgets>

namespace Fusion {
struct IconLabels {
  int shortenAfter = 36, maxLines = 2, wrapWidth = 22;
  bool alwaysFull = false;
  static IconLabels read(const QSettings &settings);
  void save(QSettings &settings) const;
  int textWidth(const QFontMetrics &metrics) const;
  QStringList lines(QString name, const QFont &font, int width, bool selected) const;
  bool operator==(const IconLabels &other) const {
    return shortenAfter == other.shortenAfter && maxLines == other.maxLines
        && wrapWidth == other.wrapWidth && alwaysFull == other.alwaysFull;
  }
};

class IconLabelEditor : public QWidget {
public:
  explicit IconLabelEditor(const IconLabels &initial);
  IconLabels values() const;
protected:
  void resizeEvent(QResizeEvent *event) override;
private:
  QSpinBox *limit, *rows, *wrap;
  QCheckBox *always;
  std::function<void()> refreshPreview;
};
}
