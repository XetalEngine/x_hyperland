#include "../../language/translation.hpp"
#include "page.h"
#include "library_board.h"
#include "shortcut_packages.h"
#include "shortcut_presets.h"
#include "options.h"
#include "desktop.h"
#include "src/icons.h"
#include "src/util.h"
#include <QDesktopServices>
#include <QFutureWatcher>
#include <QtConcurrent/QtConcurrentRun>
#include <algorithm>
#include <string_view>

namespace XetalProton {
using namespace Ui;
void Page::buildLibrary() {
    auto *page=new QWidget;page->setObjectName("protonLibrary");auto *layout=new QVBoxLayout(page);layout->setContentsMargins(14,16,14,12);layout->setSpacing(14);
    page->setStyleSheet(R"(
        QScrollArea#protonLibraryBoard, QWidget#protonLibraryCanvas, QListWidget#protonShortcuts { background: transparent; border: none; outline: none; padding: 0; }
        QFrame#protonGroupStrip { background: palette(alternate-base); border: 1px solid palette(mid); border-radius: 6px; }
        QFrame#protonGroupStrip QLabel { background: transparent; border: none; font-weight: 600; }
        QFrame#protonGroupStrip QToolButton { padding: 0; background: transparent; border: none; font-weight: bold; }
        QFrame#protonGroupStrip QToolButton:hover { background: palette(highlight); color: palette(highlighted-text); }
        QLabel#protonGroupEmpty { color: palette(placeholder-text); background: transparent; border: 1px dashed palette(mid); border-radius: 6px; }
        QFrame#protonAppCard { background: palette(alternate-base); border: 1px solid palette(mid); border-radius: 16px; }
        QFrame#protonAppCard QLabel { background: transparent; border: none; }
        QLabel#protonAppName { font-size: 22px; font-weight: 600; }
        QLabel#protonEmptyTitle { font-size: 20px; font-weight: 600; }
        QLabel#protonAppEyebrow { font-size: 10px; letter-spacing: 1px; }
        QPushButton#protonLaunch { background: palette(highlight); color: palette(highlighted-text); border: none; border-radius: 9px; padding: 10px; font-weight: bold; }
        QPushButton#protonLaunch:disabled { background: palette(button); color: palette(mid); }
        QPushButton#protonLaunch[launchPending="true"]:disabled { background: palette(highlight); color: palette(highlighted-text); }
        QLineEdit#protonLibrarySearch { padding: 8px 10px; border-radius: 8px; }
    )");
    auto *toolbar=new QHBoxLayout;toolbar->setSpacing(10);
    librarySearch=new QLineEdit;librarySearch->setObjectName("protonLibrarySearch");librarySearch->setPlaceholderText(FusionI18n::text("Search your apps…"));
    librarySearch->setClearButtonEnabled(true);librarySearch->setAccessibleName(FusionI18n::text("Search your Windows apps"));
    librarySearch->addAction(icon("edit-find",QStyle::SP_FileDialogContentsView),QLineEdit::LeadingPosition);toolbar->addWidget(librarySearch,1);
    button(FusionI18n::text("+ New group"), "protonNewGroup", toolbar, [this] { libraryBoard->addGroup(); });
    auto *add=button(FusionI18n::text("Add app"),"protonAddShortcut",toolbar,[this]{addShortcut();});decorate(add,"list-add","Add a Windows app or installer to this environment");
    auto *tasks=button(FusionI18n::text("Task Manager"),"protonTaskManager",toolbar,[this]{model.runTaskManager(selectedShortcut);});
    decorate(tasks,"utilities-system-monitor","Task Manager — view programs in this app's Windows environment",true);layout->addLayout(toolbar);
    auto *split=new QSplitter;split->setObjectName("protonLibrarySplit");split->setChildrenCollapsible(false);split->setHandleWidth(12);
    auto *gallery=new QWidget;gallery->setMinimumWidth(220);auto *left=new QVBoxLayout(gallery);left->setContentsMargins(0,0,0,0);left->setSpacing(8);
    libraryCount=hint(FusionI18n::text("Your applications"),left);libraryCount->setObjectName("protonLibraryCount");
    libraryStack=new QStackedWidget;left->addWidget(libraryStack,1);
    libraryBoard = new LibraryBoard(model, [this](const Shortcut &app) { return shortcutIcon(app); });
    libraryStack->addWidget(libraryBoard);
    auto *empty=new QWidget;auto *emptyLayout=new QVBoxLayout(empty);emptyLayout->addStretch();
    auto *emptyIcon=new QLabel;emptyIcon->setPixmap(icon("application-x-executable",QStyle::SP_ComputerIcon).pixmap(64,64));emptyIcon->setAlignment(Qt::AlignCenter);emptyLayout->addWidget(emptyIcon);
    emptyTitle=new QLabel;emptyTitle->setObjectName("protonEmptyTitle");emptyTitle->setAlignment(Qt::AlignCenter);emptyTitle->setWordWrap(true);
    auto heading=emptyTitle->font();heading.setPointSize(17);heading.setBold(true);emptyTitle->setFont(heading);emptyLayout->addWidget(emptyTitle);
    emptyDescription=hint({},emptyLayout);emptyDescription->setAlignment(Qt::AlignCenter);
    auto *emptyRow=new QHBoxLayout;emptyRow->addStretch();emptyAction=button(FusionI18n::text("Add app"),"protonEmptyAction",emptyRow,[this]{
        if(!librarySearch->text().isEmpty())librarySearch->clear();else if(model.current.empty())tabs->setCurrentWidget(prefixManager);else addShortcut();
    });emptyRow->addStretch();emptyLayout->addLayout(emptyRow);emptyLayout->addStretch();libraryStack->addWidget(empty);
    split->addWidget(gallery);
    auto *sidebar=new QWidget;sidebar->setMinimumWidth(260);sidebar->setMaximumWidth(340);auto *sideLayout=new QVBoxLayout(sidebar);sideLayout->setContentsMargins(0,0,0,0);
    auto *card=new QFrame;card->setObjectName("protonAppCard");auto *right=new QVBoxLayout(card);right->setContentsMargins(22,24,22,22);right->setSpacing(14);
    auto *eyebrow=hint(FusionI18n::text("SELECTED APP"),right);eyebrow->setObjectName("protonAppEyebrow");eyebrow->setAlignment(Qt::AlignCenter);
    shortcutArtwork=new QLabel;shortcutArtwork->setObjectName("protonAppArtwork");shortcutArtwork->setAlignment(Qt::AlignCenter);shortcutArtwork->setMinimumHeight(104);right->addWidget(shortcutArtwork);
    shortcutTitle=new QLabel;shortcutTitle->setObjectName("protonAppName");shortcutTitle->setTextFormat(Qt::PlainText);shortcutTitle->setAlignment(Qt::AlignCenter);shortcutTitle->setWordWrap(true);
    auto appFont=shortcutTitle->font();appFont.setPointSize(20);appFont.setBold(true);shortcutTitle->setFont(appFont);right->addWidget(shortcutTitle);
    shortcutInfo=hint({},right);shortcutInfo->setAlignment(Qt::AlignCenter);shortcutInfo->setSizePolicy(QSizePolicy::Preferred,QSizePolicy::Minimum);
    right->addSpacing(6);
    auto *launch=button(FusionI18n::text("Launch"),"protonLaunch",right,[this]{launchApp(selectedShortcut);});decorate(launch,"media-playback-start");launch->setMinimumHeight(46);
    auto *edit=button(FusionI18n::text("App settings"),"protonEditShortcut",right,[this]{editShortcut();});decorate(edit,"preferences-system","App settings — launch options, compatibility and browser sign-in");
    auto *moreRow=new QHBoxLayout;
    auto *folder=button(FusionI18n::text("App folder"),"protonAppFolder",moreRow,[this]{if(const auto *s=model.shortcut(selectedShortcut))openFolder(text(util::dirname(s->exe)));});decorate(folder,"folder-open","Open this app's folder",true);
    auto *more=button(FusionI18n::text("More"),"protonAppMore",moreRow,[]{});decorate(more,"view-more-symbolic","More actions for this app");moreRow->setStretch(1,1);right->addLayout(moreRow);
    sideLayout->addWidget(card);sideLayout->addStretch();split->addWidget(sidebar);split->setStretchFactor(0,1);split->setStretchFactor(1,0);split->setSizes({820,300});layout->addWidget(split,1);
    appMenu=new QMenu(this);appMenu->setObjectName("protonAppMenu");more->setMenu(appMenu);
    auto action=[this](const QString &title,const QString &name,const QString &iconName,std::function<void()> callback){
        auto *result=appMenu->addAction(icon(iconName),title);result->setObjectName(name);connect(result,&QAction::triggered,this,std::move(callback));return result;
    };
    action(FusionI18n::text("Launch"),"protonMenuLaunch","media-playback-start",[this]{launchApp(selectedShortcut);});
    action(FusionI18n::text("App settings…"),"protonMenuEdit","preferences-system",[this]{editShortcut();});
    action(FusionI18n::text("Browser sign-in…"),"protonBrowserSignIn","internet-web-browser",[this]{editShortcut(true);});
    action(FusionI18n::text("Task Manager in this environment"),"protonMenuTaskManager","utilities-system-monitor",[this]{model.runTaskManager(selectedShortcut);});
    auto *moveMenu = appMenu->addMenu(FusionI18n::text("Move to group"));
    moveMenu->setObjectName("protonMoveToGroup");
    connect(moveMenu, &QMenu::aboutToShow, this, [this, moveMenu] { libraryBoard->populateMoveMenu(moveMenu); });
    appMenu->addSeparator();
    action(FusionI18n::text("Send shortcut to desktop"),"protonSendDesktop","user-desktop",[this]{model.syncShortcutLinks(selectedShortcut,"desktop");});
    action(FusionI18n::text("Send to Start Menu favorites"),"protonSendFavorite","starred",[this]{model.syncShortcutLinks(selectedShortcut,"favorite");});
    action(FusionI18n::text("Export launcher…"),"protonExport","document-save-as",[this]{exportShortcut();});
    action(FusionI18n::text("Duplicate"),"protonDuplicate","edit-copy",[this]{model.duplicateShortcut(selectedShortcut);});
    action(FusionI18n::text("Launch command…"),"protonShowCommand","utilities-terminal",[this]{showCommand();});
    action(FusionI18n::text("Repair browser sign-in"),"protonRepairHandlers","view-refresh",[this]{if(model.syncDesktopHandlers())model.report("Browser sign-in handlers refreshed.");});
    appMenu->addSeparator();
    auto *remove = action(FusionI18n::text("Remove from library…"), "protonRemoveShortcut", "edit-delete", [this] {
        const auto id = libraryBoard->selectedApp().toStdString();
        if (model.shortcut(id) && confirm("Remove shortcut", "Remove this shortcut from the library? The Windows application and its files will remain."))
            model.removeShortcut(id);
    });
    remove->setShortcut(QKeySequence(Qt::Key_Delete));
    remove->setShortcutContext(Qt::WidgetShortcut);
    remove->setShortcutVisibleInContextMenu(true);
    remove->setAutoRepeat(false);
    libraryBoard->setRemoveAction(remove);
    connect(librarySearch,&QLineEdit::textChanged,this,&Page::filterLibrary);
    connect(libraryBoard, &LibraryBoard::appSelected, this, &Page::selectShortcut);
    connect(libraryBoard, &LibraryBoard::appActivated, this, [this](const QString &id) { launchApp(id.toStdString()); });
    connect(libraryBoard, &LibraryBoard::appMenuRequested, this, [this](const QPoint &point) { appMenu->exec(point); });
    connect(libraryBoard, &LibraryBoard::groupCreated, librarySearch, &QLineEdit::clear);
    connect(&model, &Controller::libraryChanged, this, &Page::refreshLibrary);
    tabs->addTab(page,FusionI18n::text("Library"));
}
QIcon Page::shortcutIcon(const Shortcut &s) {
    const auto path=text(s.icon_override.empty()?s.exe:s.icon_override);
    const QFileInfo file(path);const auto key=path+":"+QString::number(file.lastModified().toMSecsSinceEpoch());
    if(iconCache.contains(key))return iconCache[key];
    const auto icon=QIcon::fromTheme("application-x-executable",style()->standardIcon(QStyle::SP_ComputerIcon));iconCache.insert(key,icon);
    auto *watcher=new QFutureWatcher<QImage>(this);
    connect(watcher,&QFutureWatcher<QImage>::finished,this,[this,watcher,key]{
        const auto image=watcher->result();watcher->deleteLater();if(image.isNull())return;
        const QIcon icon(QPixmap::fromImage(image));iconCache[key]=icon;
        for (const auto &app : model.config.shortcuts)
            if (app.prefix == model.current) libraryBoard->updateIcon(text(app.id), shortcutIcon(app));
        if(const auto *selected=model.shortcut(selectedShortcut))shortcutArtwork->setPixmap(shortcutIcon(*selected).pixmap(96,96));
    });
    watcher->setFuture(QtConcurrent::run([path]{
        IconImage result;
        if(!load_icon_for_exe(path.toStdString(),result) || !result.valid())return QImage();
        shrink_icon(result,128);return QImage(result.rgba.data(),result.w,result.h,QImage::Format_RGBA8888).copy();
    }));
    return icon;
}
void Page::refreshLibrary() {
    libraryBoard->refresh();
    filterLibrary();
}
void Page::filterLibrary() {
    const auto query = librarySearch->text().trimmed();
    const int visible = libraryBoard->filter(query);
    libraryCount->setText(query.isEmpty()?FusionI18n::text(visible==1?"%1 application":"%1 applications").arg(visible):
                          FusionI18n::text("%1 of %2 applications").arg(visible).arg(libraryBoard->appCount()));
    libraryStack->setCurrentIndex(visible || (query.isEmpty() && libraryBoard->hasGroups()) ? 0 : 1);
    const bool searching=!query.isEmpty();
    emptyTitle->setText(FusionI18n::text(searching?"No matching apps":model.current.empty()?"Make room for your Windows apps":"Add your first app"));
    emptyDescription->setText(FusionI18n::text(searching?"Try another name or clear your search.":model.current.empty()?
        "Create an environment in Prefix Manager, then add your apps here.":"Add a Windows app or installer, or drop its file into this window."));
    emptyAction->setText(FusionI18n::text(searching?"Clear search":model.current.empty()?"Set up an environment":"Add app"));
}
void Page::selectShortcut() {
    selectedShortcut = libraryBoard->selectedApp().toStdString();
    const auto *s=model.shortcut(selectedShortcut);
    shortcutTitle->setText(s?text(s->name):"Choose an app");
    shortcutArtwork->setPixmap((s?shortcutIcon(*s):icon("application-x-executable",QStyle::SP_ComputerIcon)).pixmap(96,96));
    shortcutInfo->setText(s?(prefixChoice->currentText()+(s->desktop.enabled?"\nBrowser sign-in enabled":"")):"Select an app from your library to launch it or change its settings.");
    shortcutTitle->setToolTip(s?text(s->exe):QString());
    for(const auto *name:{"protonLaunch","protonEditShortcut","protonAppFolder","protonAppMore"})findChild<QPushButton *>(name)->setEnabled(s!=nullptr);
    for(auto *action:appMenu->actions())if(!action->isSeparator())action->setEnabled(s!=nullptr);
    findChild<QMenu *>("protonMoveToGroup")->menuAction()->setEnabled(s && libraryBoard->hasGroups());
    const auto feedback=launchFeedback.find(selectedShortcut);const bool pending=feedback!=launchFeedback.end();
    auto *launch=findChild<QPushButton *>("protonLaunch");
    launch->setEnabled(s && !pending);findChild<QAction *>("protonMenuLaunch")->setEnabled(s && !pending);
    launch->setText(pending?(feedback->second?"Launch sent":"Launching…"):"Launch");
    launch->setAccessibleName(launch->text());
    launch->setIcon(icon(pending?(feedback->second?"dialog-ok-apply":"view-refresh"):"media-playback-start"));
    if(launch->property("launchPending").toBool()!=pending){
        launch->setProperty("launchPending",pending);launch->style()->unpolish(launch);launch->style()->polish(launch);launch->update();
    }
    findChild<QAction *>("protonRepairHandlers")->setEnabled((s && s->desktop.enabled) || QFileInfo::exists(Desktop::storage()+"/registry.json"));
    findChild<QPushButton *>("protonTaskManager")->setEnabled(!model.current.empty());
    findChild<QPushButton *>("protonAddShortcut")->setEnabled(!model.current.empty());
    findChild<QPushButton *>("protonNewGroup")->setEnabled(!model.current.empty());
}
void Page::launchApp(std::string id) {
    if(!model.shortcut(id) || launchFeedback.count(id))return;
    launchFeedback[id]=false;selectShortcut();
    // Give the compositor a frame to show the acknowledgement before launch
    // setup (including browser-handler registration) can briefly block.
    QTimer::singleShot(40,this,[this,id]{
        if(model.launchShortcut(id)<=0){launchFeedback.erase(id);selectShortcut();return;}
        launchFeedback[id]=true;selectShortcut();
        // This acknowledges the request, not whether the Windows app is ready.
        QTimer::singleShot(1400,this,[this,id]{launchFeedback.erase(id);selectShortcut();});
    });
}
void Page::showCommand() {
    const auto *s=model.shortcut(selectedShortcut);if(!s)return;
    QDialog dialog(this);dialog.setObjectName("protonCommandDialog");dialog.setWindowTitle("Launch command · "+text(s->name));dialog.resize(780,560);
    auto *layout=new QVBoxLayout(&dialog);hint(FusionI18n::text("The command used to launch this app, including its environment and saved options."),layout);
    auto *command=new QPlainTextEdit(text(spec_to_shell(Desktop::managedLaunch(model.command(*s),*s))));command->setObjectName("protonCommand");command->setReadOnly(true);layout->addWidget(command,1);
    auto *row=new QHBoxLayout;auto *copy=button(FusionI18n::text("Copy command"),"protonCopyCommand",row,[command]{QApplication::clipboard()->setText(command->toPlainText());});decorate(copy,"edit-copy");row->addStretch();
    button(FusionI18n::text("Close"),"protonCloseCommand",row,[&dialog]{dialog.accept();});layout->addLayout(row);dialog.exec();
}
void Page::addShortcut(bool once) {
    if(model.current.empty()){model.report("Create or select a prefix first.");return;}
    const auto drive=text(model.current)+"/pfx/drive_c";
    const auto file=QFileDialog::getOpenFileName(this,once?"Run Windows program once":"Add Windows shortcut",QFileInfo(drive).isDir()?drive:QDir::homePath(),"Windows programs (*.exe *.msi *.bat *.cmd);;All files (*)");
    if(file.isEmpty())return;
    if(once){Shortcut s;s.prefix=model.current;s.exe=file.toStdString();s.name=QFileInfo(file).completeBaseName().toStdString();model.launch(model.command(s));}
    else model.addShortcut(file,launchAdded->isChecked());
}
void Page::exportShortcut() {
    const auto *s=model.shortcut(selectedShortcut);if(!s)return;
    const auto file=QFileDialog::getSaveFileName(this,FusionI18n::text("Export launch script"),QDir::homePath()+"/"+text(util::sanitize_filename(s->name))+".sh","Shell script (*.sh)");
    if(!file.isEmpty())model.exportScript(selectedShortcut,file);
}
void Page::managePrefix() {
    if(model.current.empty())return;
    QDialog dialog(this);dialog.setWindowTitle(FusionI18n::text("Manage Windows prefix"));auto *layout=new QVBoxLayout(&dialog);
    const auto selected=model.current;auto found=std::find_if(model.prefixes.begin(),model.prefixes.end(),[&](const auto &p){return p.path==selected;});
    if(found==model.prefixes.end())return;
    auto *name=new QLineEdit(text(found->name));name->setObjectName("protonPrefixName");layout->addWidget(name);name->setEnabled(found->custom);
    hint(text(selected),layout);auto *usage=hint(FusionI18n::text("Disk usage has not been measured."),layout);auto *row=new QHBoxLayout;
    auto *measure=button(FusionI18n::text("Measure disk usage"),"protonMeasurePrefix",row,[&dialog,usage,selected]{
        auto *process=new QProcess(&dialog);QObject::connect(process,qOverload<int,QProcess::ExitStatus>(&QProcess::finished),usage,[process,usage](int code,QProcess::ExitStatus){
            const auto number=process->readAllStandardOutput().split('\t').value(0).toULongLong();usage->setText(code==0?"Disk usage: "+text(util::human_size(number)):"Could not measure this folder.");process->deleteLater();});
        process->start("du",{"-sb","--",text(selected)});
    });Q_UNUSED(measure);button(FusionI18n::text("Open folder"),"protonManageOpen",row,[selected]{openFolder(text(selected));});row->addStretch();layout->addLayout(row);
    auto *removeFiles=new QCheckBox(FusionI18n::text("Also permanently delete this prefix's Windows files"));removeFiles->setObjectName("protonDeletePrefixFiles");layout->addWidget(removeFiles);removeFiles->setEnabled(found->custom);
    hint(FusionI18n::text("Removing a prefix from this list also removes its shortcuts. By default, its Windows files stay on disk."),layout);
    auto *buttons=new QDialogButtonBox(QDialogButtonBox::Save|QDialogButtonBox::Cancel);layout->addWidget(buttons);
    auto *remove=buttons->addButton("Remove prefix…",QDialogButtonBox::DestructiveRole);remove->setEnabled(found->custom);
    connect(buttons,&QDialogButtonBox::accepted,&dialog,[this,name,&dialog]{if(model.renamePrefix(name->text()))dialog.accept();});connect(buttons,&QDialogButtonBox::rejected,&dialog,&QDialog::reject);
    connect(remove,&QPushButton::clicked,&dialog,[this,removeFiles,&dialog]{if(confirm("Remove prefix",removeFiles->isChecked()?"Permanently delete this prefix and its installed Windows applications?":"Remove this prefix and its shortcuts from the list, keeping Windows files on disk?") && model.removePrefix(removeFiles->isChecked()))dialog.accept();});
    dialog.exec();
}
static QWidget *withInstallButton(QWidget *control, QPushButton *action) {
    auto *row = new QWidget;
    auto *layout = new QHBoxLayout(row);
    layout->setContentsMargins(0, 0, 0, 0);
    action->setAutoDefault(false);
    const bool checkbox = qobject_cast<QCheckBox *>(control);
    layout->addWidget(control, checkbox ? 0 : 1);
    layout->addWidget(action);
    if (checkbox) layout->addStretch();
    row->setFocusProxy(control);
    return row;
}

class ShortcutTabs final : public QTabWidget {
    QComboBox *picker;
public:
    explicit ShortcutTabs(QComboBox *sectionPicker) : picker(sectionPicker) {
        picker->setObjectName("protonEditorSectionPicker");
        picker->setAccessibleName(FusionI18n::text("Settings section"));
        picker->setSizeAdjustPolicy(QComboBox::AdjustToContents);
        picker->hide();
        connect(this, &QTabWidget::currentChanged, picker, &QComboBox::setCurrentIndex);
        connect(picker, qOverload<int>(&QComboBox::currentIndexChanged), this, &QTabWidget::setCurrentIndex);
    }
protected:
    void tabInserted(int index) override {
        QTabWidget::tabInserted(index);
        QSignalBlocker block(picker);
        picker->insertItem(index,tabText(index));
        picker->setCurrentIndex(currentIndex());
    }
    void resizeEvent(QResizeEvent *event) override {
        QTabWidget::resizeEvent(event);
        const bool narrow = width() < tabBar()->sizeHint().width() + 8;
        tabBar()->setVisible(!narrow);
        picker->setVisible(narrow);
    }
};

static QScrollArea *editorTab(QTabWidget *tabs, QWidget *content, const QString &title) {
    auto *scroll = new QScrollArea;
    scroll->setWidgetResizable(true);
    scroll->setFrameShape(QFrame::NoFrame);
    scroll->setWidget(content);
    tabs->addTab(scroll, FusionI18n::text(title));
    return scroll;
}

static QFormLayout *editorForm(QWidget *page) {
    auto *form = new QFormLayout(page);
    form->setContentsMargins(14, 10, 14, 12);
    form->setVerticalSpacing(7);
    form->setHorizontalSpacing(12);
    form->setRowWrapPolicy(QFormLayout::WrapLongRows);
    form->setLabelAlignment(Qt::AlignLeading | Qt::AlignTop);
    form->setFieldGrowthPolicy(QFormLayout::ExpandingFieldsGrow);
    return form;
}

static void editorSection(QFormLayout *form, const QString &title) {
    auto *row = new QHBoxLayout;
    row->setContentsMargins(0, form->rowCount() ? 8 : 1, 0, 3);
    row->setSpacing(10);
    auto *label = new QLabel(FusionI18n::text(title));
    label->setObjectName("protonEditorSection");
    row->addWidget(label);
    auto *rule = new QFrame;
    rule->setObjectName("protonEditorRule");
    rule->setFrameShape(QFrame::HLine);
    rule->setFixedHeight(1);
    row->addWidget(rule, 1);
    form->addRow(row);
}

static QWidget *withPresets(QWidget *control, QWidget *presets) {
    if (!presets) return control;
    auto *field = new QWidget;
    auto *stack = new QVBoxLayout(field);
    stack->setContentsMargins(0, 0, 0, 0);
    stack->setSpacing(4);
    stack->addWidget(control);
    stack->addWidget(presets);
    field->setFocusProxy(control);
    return field;
}

void Page::editShortcut(bool browserSignIn) {
    const auto *original=model.shortcut(selectedShortcut);if(!original)return;Shortcut draft=*original;
    QDialog dialog(this);dialog.setWindowTitle(FusionI18n::text("Edit Proton shortcut"));dialog.setObjectName("protonShortcutEditor");dialog.resize(1000,740);
    dialog.setStyleSheet(R"(
        QLabel#protonEditorApp { font-size: 18px; font-weight: 650; }
        QLabel#protonEditorSection { font-weight: 650; color: palette(link); }
        QFrame#protonEditorRule { border: 0; background: palette(mid); }
        QLabel#protonPresetHelp { font-weight: 400; }
        QPushButton#protonPreset { min-height: 21px; padding: 1px 8px; border-radius: 7px; }
        QPushButton#protonPreset:focus { border: 1px solid palette(highlight); }
    )");
    if (!shortcutPackages) shortcutPackages = new ShortcutPackages(this);
    shortcutPackages->refresh();
    connect(qApp, &QGuiApplication::applicationStateChanged, &dialog, [this](Qt::ApplicationState state) {
        if (state == Qt::ApplicationActive) shortcutPackages->refresh();
    });
    auto *layout=new QVBoxLayout(&dialog);
    auto *heading=new QHBoxLayout;
    auto *appIcon=new QLabel;
    appIcon->setPixmap(shortcutIcon(draft).pixmap(32,32));
    heading->addWidget(appIcon);
    auto *appTitle=new QLabel(text(draft.name));
    appTitle->setTextFormat(Qt::PlainText);
    appTitle->setSizePolicy(QSizePolicy::Ignored,QSizePolicy::Preferred);
    appTitle->setObjectName("protonEditorApp");
    heading->addWidget(appTitle,1);
    auto *sectionPicker = new QComboBox;
    heading->addWidget(sectionPicker);
    layout->addLayout(heading);
    auto *pages=new ShortcutTabs(sectionPicker);layout->addWidget(pages,1);
    auto *general=new QWidget;auto *form=editorForm(general);editorTab(pages,general,"Program");
    editorSection(form,"Application");
    auto field=[&](const QString &label,const QString &name,const std::string &value,bool browse=false,bool directory=false){
        auto *edit=new QLineEdit(text(value));edit->setObjectName(name);
        if(!browse) {
            auto *presets = name == "protonShortcutArgs" ? ShortcutPresets::buttons("arguments",edit) : nullptr;
            form->addRow(FusionI18n::text(label),withPresets(edit,presets));
        } else {auto *container=new QWidget;auto *row=new QHBoxLayout(container);row->setContentsMargins(0,0,0,0);row->addWidget(edit,1);
            button(FusionI18n::text("Browse…"),name+"Browse",row,[edit,directory]{const auto chosen=directory?QFileDialog::getExistingDirectory(edit,FusionI18n::text("Choose folder"),edit->text()):QFileDialog::getOpenFileName(edit,FusionI18n::text("Choose file"),edit->text());if(!chosen.isEmpty())edit->setText(chosen);});form->addRow(FusionI18n::text(label),container);}
        return edit;
    };
    auto *name=field("Name:","protonShortcutName",draft.name),*exe=field("Executable:","protonShortcutExe",draft.exe,true),*args=field("Arguments:","protonShortcutArgs",draft.args),*workdir=field("Working folder:","protonShortcutWorkdir",draft.workdir,true,true),*icon=field("Icon override:","protonShortcutIcon",draft.icon_override,true);
    connect(name,&QLineEdit::textChanged,appTitle,&QLabel::setText);
    editorSection(form,"Runner and prefix");
    auto *prefix=new QComboBox;prefix->setObjectName("protonShortcutPrefix");for(const auto &p:model.prefixes)prefix->addItem(text(p.name),text(p.path));prefix->setCurrentIndex(prefix->findData(text(draft.prefix)));form->addRow(FusionI18n::text("Prefix:"),prefix);
    auto *runner=new QComboBox;runner->setObjectName("protonShortcutVersion");runner->addItem(FusionI18n::text("Use prefix default"),"");for(const auto &p:model.discovery.protons)runner->addItem(text(p.name),text(p.dir));
    int runnerIndex=runner->findData(text(draft.proton));if(runnerIndex<0){runner->addItem("Unavailable: "+text(draft.proton),text(draft.proton));runnerIndex=runner->count()-1;}runner->setCurrentIndex(runnerIndex);
    auto *getProton = new QPushButton;
    getProton->setObjectName("protonInstall_ge");
    form->addRow(FusionI18n::text("Proton override:"), withInstallButton(runner, getProton));
    auto *verb=new QComboBox;verb->setObjectName("protonVerb");verb->addItems({"run","waitforexitandrun","runinprefix"});verb->setCurrentText(text(draft.verb));form->addRow(FusionI18n::text("Launch verb:"),verb);
    auto *runtime=new QCheckBox(FusionI18n::text("Use the managed UMU runtime"));runtime->setObjectName("protonUseRuntime");runtime->setChecked(draft.use_runtime);
    auto *getUmu = new QPushButton;
    getUmu->setObjectName("protonInstall_umu");
    form->addRow(withInstallButton(runtime, getUmu));
    auto *softwareCursor=new QCheckBox(FusionI18n::text("Use software cursor (Hyprland)"));softwareCursor->setObjectName("protonSoftwareCursor");softwareCursor->setChecked(draft.env["@software_cursor"]=="1");
    form->addRow(withInstallButton(softwareCursor, shortcutPackages->button("gamescope", &dialog, true)));
    softwareCursor->setToolTip(FusionI18n::text("Helps with missing or invisible cursors in games. Temporarily changes Hyprland's cursor rendering and restores your previous setting after the app session ends."));
    auto *cursorHelp=new QLabel(FusionI18n::text("Hyprland handles the software cursor directly. To run this app inside Gamescope, enable it under Graphics / Direct3D. Your cursor setting is restored when the app and its launcher exit."));cursorHelp->setWordWrap(true);form->addRow(cursorHelp);
    auto *explain=new QLabel(FusionI18n::text("run allows related applications in the same prefix. waitforexitandrun waits for existing prefix programs to finish. runinprefix runs a Wine helper."));explain->setWordWrap(true);form->addRow(explain);
    auto *downloadStatus = new QLabel;
    downloadStatus->setWordWrap(true);
    downloadStatus->hide();
    form->addRow(downloadStatus);
    QString pendingTool;
    auto updateTools = [&] {
        const bool hasProton = model.proton(prefix->currentData().toString().toStdString(),
                                           runner->currentData().toString().toStdString());
        const bool hasUmu = std::any_of(model.installed.begin(), model.installed.end(),
            [](const auto &tool) { return tool.kind == toolstore::Kind::Launcher; });
        const bool canChoose = !model.discovery.protons.empty();
        getProton->setText(FusionI18n::text(hasProton ? "Proton installed" : canChoose ? "Proton installed · Choose version" : "Install GE-Proton"));
        getUmu->setText(FusionI18n::text(hasUmu ? "UMU installed" : "Install UMU"));
        getProton->setEnabled(!hasProton && !model.busy());
        getUmu->setEnabled(!hasUmu && !model.busy());
        if (!pendingTool.isEmpty() && model.busy()) {
            (pendingTool == "ge" ? getProton : getUmu)->setText(FusionI18n::text("Installing…"));
            downloadStatus->setText(model.phase);
        }
    };
    auto installTool = [&](const QString &tool) {
        pendingTool = tool;
        downloadStatus->show();
        model.installLatest(tool.toStdString());
        if (!model.busy()) { downloadStatus->setText(model.notice); pendingTool.clear(); }
    };
    connect(getProton, &QPushButton::clicked, &dialog, [&] {
        if (model.discovery.protons.empty()) installTool("ge");
        else runner->showPopup();
    });
    connect(getUmu, &QPushButton::clicked, &dialog, [&] { installTool("umu-launcher"); });
    connect(runner, qOverload<int>(&QComboBox::currentIndexChanged), &dialog, updateTools);
    connect(prefix, qOverload<int>(&QComboBox::currentIndexChanged), &dialog, updateTools);
    connect(&model, &Controller::taskChanged, &dialog, updateTools);
    connect(&model, &Controller::changed, &dialog, [&] {
        for (const auto &tool : model.discovery.protons) {
            const auto index = runner->findData(text(tool.dir));
            if (index < 0) runner->addItem(text(tool.name), text(tool.dir));
            else runner->setItemText(index, text(tool.name));
        }
        if (!pendingTool.isEmpty() && !model.busy()) {
            downloadStatus->setText(model.notice);
            pendingTool.clear();
        }
        updateTools();
    });
    updateTools();
    auto *integration=new QWidget;auto *integrationLayout=new QVBoxLayout(integration);auto *integrationTab=editorTab(pages,integration,"Browser sign-in");
    hint(FusionI18n::text("Let your Linux browser return sign-in links to this Windows app. Use the installed application's executable and start sign-in from that app."),integrationLayout);
    auto *receive=new QCheckBox(FusionI18n::text("Receive browser sign-in links for this app"));receive->setObjectName("protonHandleUrls");receive->setChecked(draft.desktop.enabled);integrationLayout->addWidget(receive);
    auto *integrationFields=new QWidget;auto *integrationForm=editorForm(integrationFields);integrationForm->setContentsMargins(0,0,0,0);integrationLayout->addWidget(integrationFields);
    auto *schemes=new QLineEdit(text(draft.desktop.schemes));schemes->setObjectName("protonUrlSchemes");schemes->setPlaceholderText(FusionI18n::text("example-app, another-app"));integrationForm->addRow(FusionI18n::text("URL schemes:"),withPresets(schemes,ShortcutPresets::buttons("schemes",schemes)));
    schemes->setToolTip(FusionI18n::text("Names before ://, separated by commas or spaces. For example-app:// links, enter example-app."));
    auto *argument=new QLineEdit(text(draft.desktop.argument));argument->setObjectName("protonUrlArgument");integrationForm->addRow(FusionI18n::text("URL argument:"),withPresets(argument,ShortcutPresets::buttons("urlArgument",argument)));
    argument->setToolTip(FusionI18n::text("One argument containing {url}. Usually {url}; some apps need --url={url}. The link is passed intact."));
    auto *includeArgs=new QCheckBox(FusionI18n::text("Include the app's normal launch arguments"));includeArgs->setObjectName("protonUrlIncludeArgs");includeArgs->setChecked(draft.desktop.include_args);integrationForm->addRow(includeArgs);
    auto *makeDefault=new QCheckBox(FusionI18n::text("Keep this app as the default for these links in Hyprland"));makeDefault->setObjectName("protonUrlDefault");makeDefault->setChecked(draft.desktop.make_default);integrationForm->addRow(makeDefault);
    auto *privateOutput=new QCheckBox(FusionI18n::text("Hide app output and Proton debug logs during sign-in"));privateOutput->setObjectName("protonUrlPrivateOutput");privateOutput->setChecked(draft.desktop.private_output);integrationForm->addRow(privateOutput);
    privateOutput->setToolTip(FusionI18n::text("Recommended: some apps print sign-in tokens. Callback launches always hide their output; this option also hides the original app's output."));
    integrationFields->setEnabled(receive->isChecked());connect(receive,&QCheckBox::toggled,integrationFields,&QWidget::setEnabled);
    hint(FusionI18n::text("Save installs the link handlers. Callbacks use the same prefix and runner as the app's latest launch. Disabling this option removes its handlers and restores defaults that are still owned by this shortcut."),integrationLayout);
    hint(FusionI18n::text("Changes apply to future launches. An already-open app may still be writing its existing log. Export .sh includes this sign-in setup."),integrationLayout);
    integrationLayout->addStretch();if(browserSignIn)pages->setCurrentWidget(integrationTab);
    std::map<std::string,QWidget *> options;
    for(const auto &group:OPTION_GROUPS) {
        auto *content=new QWidget;auto *fields=editorForm(content);editorTab(pages,content,group.name);
        for(const auto &option:group.opts) {
            static const QMap<QString,QString> headings{
                {"@request_windowed","Window and display"}, {"PROTON_USE_WINED3D","Graphics drivers"},
                {"DXVK_HUD","Direct3D performance"}, {"WINE_FULLSCREEN_FSR","Scaling and resolution"}, {"MANGOHUD","Overlay and capture"},
                {"PROTON_NO_ESYNC","Synchronization"}, {"PROTON_FORCE_LARGE_ADDRESS_AWARE","CPU and memory"},
                {"PROTON_USE_WOW64","Windows compatibility"}, {"WINEDLLOVERRIDES","Libraries and locale"},
                {"PROTON_LOG","Wine and Proton logs"}, {"DXVK_LOG_LEVEL","Graphics logs"}, {"WINE_MONO_TRACE","Runtime diagnostics"}};
            const auto heading=headings.constFind(option.key);
            if(heading!=headings.cend())editorSection(fields,heading.value());
            QWidget *widget=nullptr;const auto value=draft.env[option.key];
            if(option.kind==OptKind::Bool){auto *check=new QCheckBox(FusionI18n::text(option.label));check->setChecked(value=="1");widget=check;}
            else if(option.kind==OptKind::Choice){auto *choice=new QComboBox;choice->setEditable(true);choice->addItem(FusionI18n::text("Default"),"");for(const auto *item:option.choices)choice->addItem(item,item);if(!value.empty())choice->setCurrentText(text(value));widget=choice;}
            else {auto *edit=new QLineEdit(text(value));edit->setClearButtonEnabled(true);widget=edit;}
            QWidget *field = widget;
            if (option.package)
                field = withInstallButton(widget, shortcutPackages->button(option.package, &dialog, std::string_view(option.key) == "PROTON_ENABLE_HDR"));
            auto *presets = option.kind == OptKind::Bool ? nullptr : ShortcutPresets::buttons(option.key,widget);
            field = withPresets(field,presets);
            if (option.kind == OptKind::Bool) fields->addRow(field);
            else fields->addRow(FusionI18n::text(option.label), field);
            widget->setObjectName(QString("protonOption_")+option.key);widget->setToolTip(FusionI18n::text(option.tip));options[option.key]=widget;
            if (std::string_view(option.key) == "@gamescope_args") {
                auto *gamescope = qobject_cast<QCheckBox *>(options.at("@gamescope"));
                auto *arguments = qobject_cast<QLineEdit *>(widget);
                arguments->setPlaceholderText("-W 1024 -H 768");
                for (auto *dependent : {options.at("@gamescope_borderless"), fields->labelForField(field), widget, presets}) {
                    dependent->setEnabled(gamescope->isChecked());
                    connect(gamescope, &QCheckBox::toggled, dependent, &QWidget::setEnabled);
                }
            }
        }
    }
    auto *advanced=new QWidget;auto *advancedForm=editorForm(advanced);editorTab(pages,advanced,"Environment");
    editorSection(advancedForm,"Launch environment");
    auto *wrapper=new QLineEdit(text(draft.env["@wrapper"]));wrapper->setObjectName("protonWrapper");advancedForm->addRow(FusionI18n::text("Wrapper command:"),withPresets(wrapper,ShortcutPresets::buttons("@wrapper",wrapper)));
    auto *environment=new QPlainTextEdit(text(draft.custom_env));environment->setObjectName("protonCustomEnv");environment->setPlaceholderText(FusionI18n::text("KEY=VALUE, one per line"));environment->setMinimumHeight(100);advancedForm->addRow(FusionI18n::text("Extra environment:"),withPresets(environment,ShortcutPresets::buttons("environment",environment)));
    auto *buttons=new QDialogButtonBox(QDialogButtonBox::Save|QDialogButtonBox::Cancel);layout->addWidget(buttons);
    connect(buttons,&QDialogButtonBox::rejected,&dialog,&QDialog::reject);
    connect(buttons,&QDialogButtonBox::accepted,&dialog,[&,this]{
        draft.name=name->text().trimmed().toStdString();draft.exe=exe->text().toStdString();draft.args=args->text().toStdString();draft.workdir=workdir->text().toStdString();draft.icon_override=icon->text().toStdString();
        draft.prefix=prefix->currentData().toString().toStdString();draft.proton=runner->currentData().toString().toStdString();draft.verb=verb->currentText().toStdString();draft.use_runtime=runtime->isChecked();
        if(softwareCursor->isChecked())draft.env["@software_cursor"]="1";else draft.env.erase("@software_cursor");
        draft.desktop.enabled=receive->isChecked();draft.desktop.schemes=schemes->text().trimmed().toStdString();draft.desktop.argument=argument->text().toStdString();
        draft.desktop.include_args=includeArgs->isChecked();draft.desktop.make_default=makeDefault->isChecked();draft.desktop.private_output=privateOutput->isChecked();
        for(const auto &[key,widget]:options) {
            std::string value;
            if(auto *check=qobject_cast<QCheckBox *>(widget))value=check->isChecked()?"1":"";
            else if(auto *choice=qobject_cast<QComboBox *>(widget))value=(choice->currentIndex()==0 && choice->currentText()==choice->itemText(0))?"":choice->currentText().toStdString();
            else value=qobject_cast<QLineEdit *>(widget)->text().toStdString();
            if(value.empty())draft.env.erase(key);else draft.env[key]=value;
        }
        draft.env["@wrapper"]=wrapper->text().toStdString();draft.custom_env=environment->toPlainText().toStdString();
        if(model.updateShortcut(draft))dialog.accept();else QMessageBox::warning(&dialog,FusionI18n::text("Shortcut not saved"),model.notice);
    });
    dialog.exec();
}
}
