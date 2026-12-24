#pragma once
#include <QJsonObject>
#include <QWidget>

class QCheckBox;
class QComboBox;
class QLabel;
class QLineEdit;
class QUrl;

namespace Fusion {
QStringList configuredShortcutCommand(const QUrl &url);
QString shortcutDescription(const QUrl &url);

class ShortcutPage : public QWidget {
public:
  ShortcutPage(const QString &path, const QString &profile, QWidget *parent);
  bool changed() const;
  bool validate();
  QString save(const QString &currentProfile);
  QString fileLocation();
private:
  QString path, profile;
  QJsonObject defaults, initial, overrides, validated;
  bool resetRequested = false;
  QLineEdit *command, *directory, *description;
  QComboBox *placement;
  QCheckBox *terminal, *keepOpen, *administrator;
  QLabel *error;
  QJsonObject values() const;
  void populate(const QJsonObject &values);
};
}
