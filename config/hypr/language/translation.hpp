#pragma once

#include <QCoreApplication>
#include <QFile>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLibraryInfo>
#include <QLocale>
#include <QStandardPaths>
#include <QTranslator>

namespace FusionI18n {
inline QString preference() {
    QFile file(QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation)
               + "/hypr/control_center/state/language");
    if (!file.open(QIODevice::ReadOnly)) return {};
    const auto code = QString::fromUtf8(file.read(32)).trimmed();
    return code == "pt_BR" || code == "en_US" ? code : QString{};
}

inline QString systemLanguage() {
    QStringList requested = qEnvironmentVariable("LANGUAGE").split(':', Qt::SkipEmptyParts);
    requested.append(QLocale::system().name());
    for (QString code : requested) {
        code = code.section('.', 0, 0).replace('-', '_');
        if (code == "pt" || code == "pt_BR") return "pt_BR";
        if (code == "en" || code == "en_US") return "en_US";
    }
    return "en_US";
}

inline QJsonObject &messages() {
    static QJsonObject strings;
    return strings;
}
inline QString text(const QString &source) {
    return messages().value(source).toString(source);
}
class Translator : public QTranslator {
public:
    using QTranslator::QTranslator;
    bool isEmpty() const override { return messages().isEmpty(); }
    QString translate(const char *context, const char *source,
                      const char * /*comment*/, int /*number*/) const override {
        if (!source || (context && context[0] == 'Q' && qstrcmp(context, "QObject") != 0)) return {};
        return messages().value(QString::fromUtf8(source)).toString();
    }
};
inline void install(QCoreApplication &app, const QString &root, QString code = {}) {
    if (code.isEmpty()) code = preference();
    if (code.isEmpty()) code = systemLanguage();
    QLocale::setDefault(QLocale(code));
    if (code != "pt_BR") return;
    QFile file(root + "/language/" + code + ".json");
    if (file.open(QIODevice::ReadOnly)) messages() = QJsonDocument::fromJson(file.readAll()).object();
    auto *qt = new QTranslator(&app);
#if QT_VERSION >= QT_VERSION_CHECK(6, 0, 0)
    const auto directory = QLibraryInfo::path(QLibraryInfo::TranslationsPath);
#else
    const auto directory = QLibraryInfo::location(QLibraryInfo::TranslationsPath);
#endif
    if (qt->load(QLocale(code), "qtbase", "_", directory))
        app.installTranslator(qt);
    app.installTranslator(new Translator(&app));
}
}
