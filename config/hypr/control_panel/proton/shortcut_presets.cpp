#include "shortcut_presets.h"
#include "../../language/translation.hpp"
#include "desktop.h"
#include "src/util.h"
#include <QComboBox>
#include <QFileDialog>
#include <QInputDialog>
#include <QLabel>
#include <QLayout>
#include <QLineEdit>
#include <QMap>
#include <QMessageBox>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QRegularExpression>
#include <QShortcut>
#include <QStyle>
#include <QThread>
#include <QToolTip>
#include <QUrl>
#include <QVBoxLayout>
#include <locale.h>
#include <optional>

namespace XetalProton::ShortcutPresets {
namespace {
using FusionI18n::text;
enum class Syntax { Value, Arguments, Gamescope, Wrapper, Commas, Overrides, Schemes, Lines };
struct Example { QString label, value; };
struct Guide { Syntax syntax; QString help; QList<Example> choices; };

Guide guideFor(const QString &key) {
    static const QMap<QString, Guide> guides = {
        {"arguments", {Syntax::Arguments, "These switches work in games that recognize them. You can also type the game's own arguments.", {
            {"Windowed", "-windowed"}, {"Fullscreen", "-fullscreen"}, {"No border", "-noborder"},
            {"Skip intro video", "-novid"}, {"Skip splash screen", "-nosplash"}, {"Developer console", "-console"},
            {"DirectX 11", "-dx11"}, {"DirectX 12", "-dx12"}}}},
        {"schemes", {Syntax::Schemes, "Choose only the protocol used by this app's sign-in link. You can also type the part before ://.", {
            {"Battle.net", "battlenet"}, {"Epic Games Launcher", "com.epicgames.launcher"}, {"Origin", "origin"}}}},
        {"urlArgument", {Syntax::Value, "Choose the format the app accepts. Fusion passes the entire link as one argument.", {
            {"Link only", "{url}"}, {"Named URL", "--url={url}"}, {"Named URI", "--uri={url}"}}}},
        {"@gamescope_args", {Syntax::Gamescope, "Choose an output size, a refresh rate, or an upscaling filter. Each choice updates its own setting.", {
            {"1024 × 768", "-W 1024 -H 768"}, {"720p", "-W 1280 -H 720"}, {"1080p", "-W 1920 -H 1080"},
            {"1440p", "-W 2560 -H 1440"}, {"4K", "-W 3840 -H 2160"}, {"30 Hz", "-r 30"}, {"60 Hz", "-r 60"},
            {"120 Hz", "-r 120"}, {"144 Hz", "-r 144"}, {"FSR", "-F fsr"}, {"Nearest pixel", "-F nearest"}, {"Linear filter", "-F linear"}}}},
        {"MANGOHUD_CONFIG", {Syntax::Commas, "Enable MangoHud above, then choose the readings, screen corner, and frame rate limit.", {
            {"FPS", "fps"}, {"Frame time", "frametime"}, {"Frame-time graph", "frame_timing"},
            {"GPU load", "gpu_stats"}, {"GPU temperature", "gpu_temp"}, {"GPU power", "gpu_power"}, {"Video memory", "vram"},
            {"CPU load", "cpu_stats"}, {"CPU temperature", "cpu_temp"}, {"System memory", "ram"}, {"Wine version", "wine"},
            {"Top left", "position=top-left"}, {"Top right", "position=top-right"},
            {"Bottom left", "position=bottom-left"}, {"Bottom right", "position=bottom-right"},
            {"Cap at 60 FPS", "fps_limit=60"}, {"Cap at 120 FPS", "fps_limit=120"}, {"Uncapped", "fps_limit=0"}}}},
        {"DXVK_HUD", {Syntax::Commas, "Choose the Direct3D 8–11 statistics to show.", {
            {"FPS", "fps"}, {"Frame-time graph", "frametimes"}, {"GPU load", "gpuload"},
            {"GPU and driver", "devinfo"}, {"Video memory", "memory"}, {"Shader compiler", "compiler"}}}},
        {"DXVK_FRAME_RATE", {Syntax::Value, "Set a frame rate limit for this shortcut.", {
            {"30 FPS", "30"}, {"60 FPS", "60"}, {"90 FPS", "90"}, {"120 FPS", "120"}, {"144 FPS", "144"}, {"Uncapped", "0"}}}},
        {"VKD3D_CONFIG", {Syntax::Commas, "Choose compatibility options for Direct3D 12.", {
            {"Disable ray tracing", "nodxr"}, {"Single GPU queue", "single_queue"}, {"Disable upload to VRAM", "no_upload_hvv"}}}},
        {"PROTON_LIMIT_RESOLUTIONS", {Syntax::Value, "Limit how many display modes an older game sees.", {
            {"16 modes", "16"}, {"32 modes", "32"}}}},
        {"PROTON_LIMIT_ADDRESS_SPACE", {Syntax::Value, "Some 64-bit games need a lower virtual address limit to run.", {
            {"Apply limit", "1"}, {"Disable limit", "0"}}}},
        {"WINEDLLOVERRIDES", {Syntax::Overrides, "Try a Windows DLL supplied with the app first, then Wine's built-in version.", {
            {"DirectInput 8", "dinput8=n,b"}, {"DirectSound", "dsound=n,b"}, {"Windows multimedia", "winmm=n,b"},
            {"DirectDraw", "ddraw=n,b"}, {"DXGI", "dxgi=n,b"}}}},
        {"WINEDEBUG", {Syntax::Commas, "Choose what Wine records. Start with the channels relevant to your problem.", {
            {"Timestamps", "+timestamp"}, {"Process IDs", "+pid"}, {"Thread IDs", "+tid"}, {"Exceptions", "+seh"},
            {"DLL loading", "+loaddll"}, {"App debug messages", "+debugstr"}, {"Warnings", "warn+all"}, {"Hide fixme messages", "fixme-all"}}}},
        {"WINE_MONO_TRACE", {Syntax::Commas, "Trace managed code in apps that use Wine Mono.", {
            {"App methods", "program"}, {"All exceptions", "E:all"}, {"Unimplemented methods", "E:System.NotImplementedException"}}}},
        {"GST_DEBUG", {Syntax::Commas, "Choose logging for media playback. Category rules apply in the order shown.", {
            {"Warnings", "*:2"}, {"Information", "*:4"}, {"Media formats", "GST_CAPS:5"}, {"Pad connections", "GST_PADS:5"}}}},
        {"STEAM_COMPAT_APP_ID", {Syntax::Value, "Use this game's Steam store page to fill in its numeric ID.", {
            {"Steam store link…", {}}}}},
        {"@wrapper", {Syntax::Wrapper, "These Linux commands run before the app. Add each scheduling option once.", {
            {"Lower CPU priority", "nice"}, {"Idle disk priority", "ionice -c 3"}}}},
        {"environment", {Syntax::Lines, "Add a variable on its own line. Choosing another value for the same name updates that line.", {
            {"Proton log", "PROTON_LOG=1"}, {"DXVK info log", "DXVK_LOG_LEVEL=info"}, {"DXVK debug log", "DXVK_LOG_LEVEL=debug"},
            {"Plain media logs", "GST_DEBUG_NO_COLOR=1"}, {"UTC time zone", "TZ=UTC"}}}}
    };
    if (key == "PROTON_CPU_TOPOLOGY" || key == "WINE_CPU_TOPOLOGY") {
        Guide guide{Syntax::Value, "Choose how many logical processors the game can use.", {}};
        const int available = QThread::idealThreadCount();
        for (int count : {1, 2, 4, 8, 16}) {
            if (count <= available)
                guide.choices.append({count == 1 ? text("1 CPU thread") : text("%1 CPU threads").arg(count), QString::number(count)});
        }
        return guide;
    }
    if (key == "LANG" || key == "LC_ALL") {
        Guide guide{Syntax::Value, "Choose from locales available on this computer.", {}};
        QStringList locales{qEnvironmentVariable("LANG"), "C.UTF-8", "en_US.UTF-8", "pt_BR.UTF-8", "ja_JP.UTF-8", "de_DE.UTF-8", "C"};
        locales.removeAll(QString()); locales.removeDuplicates();
        for (const QString &name : locales) {
            if (auto available = newlocale(LC_ALL_MASK, name.toUtf8().constData(), nullptr)) {
                freelocale(available);
                guide.choices.append({name, name});
            }
        }
        return guide;
    }
    if (key == "PROTON_CRASH_REPORT_DIR")
        return {Syntax::Value, "Choose a folder for Wine crash reports.", {
            {"Proton logs folder", QString::fromStdString(util::logs_dir())}, {"Browse…", {}}}};
    return guides.value(key);
}

// QWidget's form layout asks for the row height at the available field width.
class ButtonFlow final : public QLayout {
    QList<QLayoutItem *> items;
    int arrange(const QRect &area, bool place) const {
        int x = 0, y = 0, lineHeight = 0;
        for (auto *item : items) {
            const QSize size = item->sizeHint();
            if (x && x + size.width() > area.width()) { x = 0; y += lineHeight + spacing(); lineHeight = 0; }
            QRect rect(area.x() + x, area.y() + y, size.width(), size.height());
            if (place) item->setGeometry(QStyle::visualRect(parentWidget()->layoutDirection(), area, rect));
            x += size.width() + spacing();
            lineHeight = qMax(lineHeight, size.height());
        }
        return y + lineHeight;
    }
public:
    explicit ButtonFlow(QWidget *host) : QLayout(host) { setContentsMargins(0, 0, 0, 0); setSpacing(5); }
    ~ButtonFlow() override { while (auto *item = takeAt(0)) delete item; }
    void addItem(QLayoutItem *item) override { items.append(item); }
    int count() const override { return items.size(); }
    QLayoutItem *itemAt(int n) const override { return items.value(n); }
    QLayoutItem *takeAt(int n) override { return n >= 0 && n < count() ? items.takeAt(n) : nullptr; }
    bool hasHeightForWidth() const override { return true; }
    int heightForWidth(int width) const override { return arrange(QRect(0, 0, width, 0), false); }
    QSize minimumSize() const override {
        QSize size;
        for (auto *item : items) size = size.expandedTo(item->minimumSize());
        return size;
    }
    QSize sizeHint() const override { return minimumSize(); }
    void setGeometry(const QRect &area) override { QLayout::setGeometry(area); arrange(area, true); }
};

struct Word { int begin, end; QString value; };
using Words = QList<Word>;

// Keep offsets into the original string so editing one flag preserves the quoting of every other argument.
std::optional<Words> words(const QString &input) {
    static const QRegularExpression token(R"rx((?:[^\s'"\\]+|'[^']*'|"(?:\\.|[^"\\])*"|\\.)+)rx");
    Words result;
    int end = 0;
    auto matches = token.globalMatch(input);
    while (matches.hasNext()) {
        const auto match = matches.next();
        const int start = match.capturedStart();
        if (!input.mid(end, start - end).trimmed().isEmpty()) return std::nullopt;
        end = match.capturedEnd();
        const auto args = util::split_args(match.captured().toStdString());
        if (args.size() != 1) return std::nullopt;
        result.append({start, end, QString::fromStdString(args.front())});
    }
    if (!input.mid(end).trimmed().isEmpty()) return std::nullopt;
    return result;
}

struct Flag { QStringList aliases; bool takesValue = false; };
Flag flagFor(const QString &name, Syntax syntax) {
    if (syntax == Syntax::Gamescope) {
        static const QMap<QString, QString> longNames{
            {"-W", "--output-width"}, {"-H", "--output-height"}, {"-r", "--nested-refresh"}, {"-F", "--filter"}};
        return {{name, longNames.value(name)}, true};
    }
    if (name == "-windowed" || name == "-fullscreen")
        return {{"-windowed", "--windowed", "-window", "--window", "-fullscreen", "--fullscreen"}};
    if (name == "-dx11" || name == "-dx12") return {{"-dx11", "-d3d11", "-dx12", "-d3d12"}};
    return {{name}};
}

QString addWord(QString value, int offset, const QString &option) {
    QString addition = option;
    if (offset && !value[offset-1].isSpace()) addition.prepend(' ');
    if (offset < value.size() && !value[offset].isSpace()) addition.append(' ');
    return value.insert(offset, addition);
}

QString setFlag(QString input, const Words &tokens, const QString &name, const QString &value, const Flag &flag) {
    const QString desired = flag.takesValue ? name + ' ' + value : name;
    Words matches;
    int insertAt = input.size();
    for (int i = 0; i < tokens.size(); ++i) {
        const Word &word = tokens[i];
        if (word.value == "--") { insertAt = word.begin; break; }
        QString key = word.value.section('=', 0, 0);
        const bool attached = flag.takesValue && key.size() > 2 && !key.startsWith("--") && flag.aliases.contains(key.left(2));
        if (attached) key.truncate(2);
        if (!flag.aliases.contains(key)) continue;
        int end = word.end;
        QString found = key;
        if (flag.takesValue) {
            if (word.value.contains('=')) found = word.value.mid(key.size() + 1);
            else if (attached) found = word.value.mid(2);
            else if (i + 1 < tokens.size() && !tokens[i+1].value.startsWith('-')) {
                ++i;
                end = tokens[i].end;
                found = tokens[i].value;
            } else found.clear();
        } else if (word.value != key) continue;
        matches.append({word.begin, end, found});
    }
    if (matches.isEmpty()) return addWord(input, insertAt, desired);
    const Word effective = matches.takeLast();
    if (effective.value != (flag.takesValue ? value : name))
        input.replace(effective.begin, effective.end - effective.begin, desired);
    for (auto i = matches.crbegin(); i != matches.crend(); ++i) {
        int end = i->end;
        while (end < input.size() && input[end].isSpace()) ++end;
        input.remove(i->begin, end - i->begin);
    }
    return input;
}

std::optional<QString> commandValue(QString current, const QString &example, Syntax syntax) {
    const auto wanted = example.split(' ');
    for (int i = 0; i < wanted.size();) {
        const auto tokens = words(current);
        if (!tokens) return std::nullopt;
        const QString name = wanted[i++];
        if (syntax == Syntax::Wrapper) {
            for (const auto &token : *tokens)
                if (token.value == name || token.value.endsWith('/' + name)) return current;
            return addWord(current, current.size(), example);
        }
        const auto flag = flagFor(name, syntax);
        const QString value = flag.takesValue ? wanted.at(i++) : QString();
        current = setFlag(current, *tokens, name, value, flag);
    }
    return current;
}

QString listKey(const QString &key, QString item) {
    item = item.trimmed();
    if (key == "GST_DEBUG") return item.contains(':') ? item.section(':', 0, 0) : "*";
    if (key == "WINEDEBUG" && (item.startsWith('+') || item.startsWith('-'))) return item.mid(1);
    if (key == "VKD3D_CONFIG" && QStringList{"dxr", "dxr11", "dxr12", "nodxr", "no_dxr"}.contains(item)) return "dxr";
    const auto name = item.section('=', 0, 0).trimmed();
    return key == "WINEDLLOVERRIDES" ? name.toLower() : name;
}

QString listValue(const QString &key, const QString &current, const QString &example, Syntax syntax) {
    const QChar separator = syntax == Syntax::Lines ? '\n' : syntax == Syntax::Overrides ? ';' : ',';
    QStringList parts;
    QList<QChar> delimiters;
    int begin = 0;
    const bool mangoHud = key == "MANGOHUD_CONFIG";
    for (int i = 0; i < current.size(); ++i) {
        const QChar ch = current[i];
        if (mangoHud && ch == '\\' && i + 1 < current.size() && QStringLiteral(",:;=").contains(current[i+1])) { ++i; continue; }
        if (ch == separator || (mangoHud && (ch == ':' || ch == ';'))) {
            parts.append(current.mid(begin, i - begin));
            delimiters.append(ch);
            begin = i + 1;
        }
    }
    parts.append(current.mid(begin));
    const QString target = listKey(key, example);
    bool found = false;
    for (int i = parts.size() - 1; i >= 0; --i) {
        auto &part = parts[i];
        if (part.trimmed().isEmpty() || listKey(key, part) != target) continue;
        if (found) { parts.removeAt(i); delimiters.removeAt(qMax(0,i-1)); continue; }
        const auto original = part.trimmed();
        if (original != example) part.replace(part.indexOf(original), original.size(), example);
        found = true;
    }
    if (found) {
        QString result = parts.front();
        for (int i = 0; i < delimiters.size(); ++i) result += delimiters[i] + parts[i+1];
        return result;
    }
    // A catch-all GStreamer rule comes before more specific overrides.
    if (key == "GST_DEBUG" && target == "*" && !current.trimmed().isEmpty()) return example + separator + current;
    return parts.last().trimmed().isEmpty() ? current + example : current + separator + example;
}

std::optional<QString> composed(const QString &key, const QString &current, const QString &value, Syntax syntax) {
    switch (syntax) {
    case Syntax::Value: return value;
    case Syntax::Arguments: case Syntax::Gamescope: case Syntax::Wrapper: return commandValue(current, value, syntax);
    case Syntax::Schemes: {
        if (Desktop::schemes(current.toStdString()).contains(value, Qt::CaseInsensitive)) return current;
        if (current.isEmpty() || current.back().isSpace()) return current + value;
        return current + (current.endsWith(',') || current.endsWith(';') ? " " : ", ") + value;
    }
    default: return listValue(key, current, value, syntax);
    }
}

// Insert only the changed range. A button click is one native Undo step in either type of editor.
void replaceText(QLineEdit *line, QPlainTextEdit *multi, const QString &before, const QString &after) {
    if (before == after) return;
    int start = 0, oldEnd = before.size(), newEnd = after.size();
    while (start < oldEnd && start < newEnd && before[start] == after[start]) ++start;
    while (oldEnd > start && newEnd > start && before[oldEnd-1] == after[newEnd-1]) { --oldEnd; --newEnd; }
    const auto insertion = after.mid(start, newEnd - start);
    if (line) {
        // Moving the cursor starts a new undo group even when two buttons append adjacent text.
        line->setCursorPosition(line->cursorPosition() ? 0 : before.size());
        line->setSelection(start, oldEnd - start);
        line->insert(insertion);
    } else {
        auto cursor = multi->textCursor();
        cursor.setPosition(start); cursor.setPosition(oldEnd, QTextCursor::KeepAnchor);
        cursor.beginEditBlock(); cursor.insertText(insertion); cursor.endEditBlock();
        multi->setTextCursor(cursor);
    }
}
}

QWidget *buttons(const QString &key, QWidget *editor) {
    const Guide guide = guideFor(key);
    if (guide.choices.isEmpty()) return nullptr;
    auto *combo = qobject_cast<QComboBox *>(editor);
    auto *line = combo ? combo->lineEdit() : qobject_cast<QLineEdit *>(editor);
    auto *multi = qobject_cast<QPlainTextEdit *>(editor);
    Q_ASSERT(line || multi);
    auto *panel = new QWidget;
    panel->setObjectName("protonPresets_" + key);
    auto *undo = new QShortcut(QKeySequence::Undo, panel);
    undo->setContext(Qt::WidgetWithChildrenShortcut);
    QObject::connect(undo, &QShortcut::activated, panel, [line,multi] { if (line) line->undo(); else multi->undo(); });
    auto *layout = new QVBoxLayout(panel);
    layout->setContentsMargins(0, 0, 0, 4);
    layout->setSpacing(4);
    auto *help = new QLabel(text(guide.help));
    help->setObjectName("protonPresetHelp");
    help->setWordWrap(true);
    layout->addWidget(help);
    auto *host = new QWidget;
    auto *flow = new ButtonFlow(host);
    layout->addWidget(host);
    for (const auto &choice : guide.choices) {
        auto *button = new QPushButton(text(choice.label));
        button->setObjectName("protonPreset");
        button->setProperty("presetValue", choice.value);
        button->setAutoDefault(false);
        if (!choice.value.isEmpty()) {
            button->setToolTip(choice.value.toHtmlEscaped().prepend("<code>") + "</code>");
            button->setAccessibleDescription(choice.value);
        }
        flow->addWidget(button);
        QObject::connect(button, &QPushButton::clicked, panel, [=, syntax = guide.syntax] {
            const QString before = line ? line->text() : multi->toPlainText();
            const bool isDefault = combo && combo->currentIndex() == 0 && before == combo->itemText(0);
            QString value = choice.value;
            if (key == "PROTON_CRASH_REPORT_DIR" && value.isEmpty()) {
                value = QFileDialog::getExistingDirectory(panel, text("Choose folder"), before);
                if (value.isEmpty()) return;
            }
            if (key == "STEAM_COMPAT_APP_ID") {
                const auto link = QInputDialog::getText(panel, text("Steam store link"), text("Paste the game's Steam store URL")).trimmed();
                if (link.isEmpty()) return;
                const QUrl url = QUrl::fromUserInput(link);
                static const QRegularExpression path("^/app/([0-9]+)(?:/|$)");
                const auto match = path.match(url.path());
                bool validId = false;
                const uint id = match.captured(1).toUInt(&validId);
                if (url.host() != "store.steampowered.com" || !validId || !id) {
                    QMessageBox::information(panel, text("Steam store link"), text("Open the game's store page and copy its address. For example, https://store.steampowered.com/app/620/Portal_2/"));
                    return;
                }
                value = QString::number(id);
            }
            const auto after = composed(key, isDefault ? QString() : before, value, syntax);
            if (!after) {
                QToolTip::showText(button->mapToGlobal(button->rect().bottomLeft()),
                    text("Finish the quote or escape in this field before adding an option."), button);
                return;
            }
            replaceText(line, multi, before, *after);
        });
    }
    return panel;
}
}
