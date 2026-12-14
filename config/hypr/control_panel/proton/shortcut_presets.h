#pragma once
#include <QString>

class QWidget;

namespace XetalProton::ShortcutPresets {
// Returns a wrapping row for this field, or nullptr when the value is app-specific.
QWidget *buttons(const QString &key, QWidget *editor);
}
