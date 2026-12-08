#pragma once

#include <QCoreApplication>
#include <QFile>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLibraryInfo>
#include <QLocale>
#include <QSet>
#include <QStandardPaths>
#include <QTranslator>
#ifdef QT_GUI_LIB
#include <QFontDatabase>
#include <QGuiApplication>
#endif

namespace FusionI18n {
inline QString preference(const QStringList &supported) {
    QFile file(QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation)
               + "/hypr/control_center/state/language");
    if (!file.open(QIODevice::ReadOnly)) return {};
    const auto code = QString::fromUtf8(file.read(32)).trimmed();
    return supported.contains(code) ? code : QString{};
}

inline QString matchLocale(QString code, const QJsonObject &registry) {
    code = code.section('.', 0, 0).section('@', 0, 0).replace('-', '_').toLower();
    while (!code.isEmpty()) {
        for (auto it = registry.begin(); it != registry.end(); ++it) {
            const auto key = it.key().toLower();
            if (code == key || code == key.section('_', 0, 0)) return it.key();
            const auto aliases = it.value().toObject().value("aliases").toArray();
            for (const auto &alias : aliases)
                if (code == alias.toString().toLower()) return it.key();
        }
        code.truncate(qMax(0, int(code.lastIndexOf('_'))));
    }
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
inline QJsonObject languageRegistry(const QString &root) {
    QFile registry(root + "/language/languages.json");
    if (!registry.open(QIODevice::ReadOnly)) return {};
    return QJsonDocument::fromJson(registry.readAll()).object();
}
inline QString install(QCoreApplication &app, const QString &root, QString overrideCode = {}, QString legacyCode = {}) {
    const auto registry = languageRegistry(root);
    QString code = matchLocale(overrideCode, registry);
    if (code.isEmpty()) code = preference(registry.keys());
    if (code.isEmpty()) code = matchLocale(legacyCode, registry);
    if (code.isEmpty()) {
        auto requested = qEnvironmentVariable("LANGUAGE").split(':', Qt::SkipEmptyParts);
        for (const auto &key : {"LC_ALL", "LC_MESSAGES", "LANG"}) {
            const auto locale = qEnvironmentVariable(key);
            if (!locale.isEmpty()) { requested.append(locale); break; }
        }
        requested.append(QLocale::system().name());
        for (const auto &locale : requested) {
            code = matchLocale(locale, registry);
            if (!code.isEmpty()) break;
        }
    }
    if (code.isEmpty()) code = QStringLiteral("en_US");
    activeLanguage() = code;
    messages() = {};
    QLocale::setDefault(QLocale(code));
    const auto info = registry.value(code).toObject();
#ifdef QT_GUI_LIB
    if (qobject_cast<QGuiApplication *>(&app)) {
        QGuiApplication::setLayoutDirection(QLocale(code).textDirection());
        QSet<QString> fonts;
        for (const auto &language : registry) {
            const auto file = language.toObject().value("font_file").toString();
            if (!file.isEmpty()) fonts.insert(file);
        }
        for (const auto &file : fonts) QFontDatabase::addApplicationFont(root + "/assets/fonts/" + file);
#if QT_VERSION >= QT_VERSION_CHECK(6, 8, 0)
        const auto family = info.value("font").toString();
        if (!family.isEmpty()) {
            const auto script = QLocale(code).script();
            QFontDatabase::addApplicationFallbackFontFamily(
                script == QLocale::ArabicScript ? QChar::Script_Arabic : QChar::Script_Han, family);
            if (script == QLocale::JapaneseScript) {
                QFontDatabase::addApplicationFallbackFontFamily(QChar::Script_Hiragana, family);
                QFontDatabase::addApplicationFallbackFontFamily(QChar::Script_Katakana, family);
            } else if (script == QLocale::KoreanScript) {
                QFontDatabase::addApplicationFallbackFontFamily(QChar::Script_Hangul, family);
            }
        }
#endif
    }
#endif
    if (code == "en_US") return code;
    QFile file(root + "/language/" + code + ".json");
    if (file.open(QIODevice::ReadOnly)) messages() = QJsonDocument::fromJson(file.readAll()).object();
    auto *qt = new QTranslator(&app);
#if QT_VERSION >= QT_VERSION_CHECK(6, 0, 0)
    const auto directory = QLibraryInfo::path(QLibraryInfo::TranslationsPath);
#else
    const auto directory = QLibraryInfo::location(QLibraryInfo::TranslationsPath);
#endif
    const auto fallback = info.value("qt_fallback").toString();
    if (qt->load(QLocale(code), "qtbase", "_", directory) ||
        (!fallback.isEmpty() && qt->load(QLocale(fallback), "qtbase", "_", directory)) ||
        qt->load(QLocale(code), "qtbase", "_", root + "/language"))
        app.installTranslator(qt);
    app.installTranslator(new Translator(&app));
    return code;
}
}
