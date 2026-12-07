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
inline QString preference(const QStringList &supported) {
    QFile file(QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation)
               + "/hypr/control_center/state/language");
    if (!file.open(QIODevice::ReadOnly)) return {};
    const auto code = QString::fromUtf8(file.read(32)).trimmed();
    return supported.contains(code) ? code : QString{};
}

inline QString matchLocale(QString code, const QStringList &supported) {
    code = code.section('.', 0, 0).section('@', 0, 0).replace('-', '_');
    if (supported.contains(code)) return code;
    const auto base = code.section('_', 0, 0);
    for (const auto &candidate : supported)
        if (candidate.section('_', 0, 0) == base) return candidate;
    return {};
}
inline QString &activeLanguage() {
    static QString code = QStringLiteral("en_US");
    return code;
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
inline QStringList supportedLanguages(const QString &root) {
    QFile registry(root + "/language/languages.json");
    if (!registry.open(QIODevice::ReadOnly)) return {};
    return QJsonDocument::fromJson(registry.readAll()).object().keys();
}
inline QString install(QCoreApplication &app, const QString &root, QString overrideCode = {}, QString legacyCode = {}) {
    const auto supported = supportedLanguages(root);
    QString code = matchLocale(overrideCode, supported);
    if (code.isEmpty()) code = preference(supported);
    if (code.isEmpty()) code = matchLocale(legacyCode, supported);
    if (code.isEmpty()) {
        auto requested = qEnvironmentVariable("LANGUAGE").split(':', Qt::SkipEmptyParts);
        for (const auto &key : {"LC_ALL", "LC_MESSAGES", "LANG"}) {
            const auto locale = qEnvironmentVariable(key);
            if (!locale.isEmpty()) { requested.append(locale); break; }
        }
        requested.append(QLocale::system().name());
        for (const auto &locale : requested) {
            code = matchLocale(locale, supported);
            if (!code.isEmpty()) break;
        }
    }
    if (code.isEmpty()) code = QStringLiteral("en_US");
    activeLanguage() = code;
    messages() = {};
    QLocale::setDefault(QLocale(code));
    if (code == "en_US") return code;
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
    return code;
}
}
