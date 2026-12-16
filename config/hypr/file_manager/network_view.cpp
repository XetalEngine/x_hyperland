#include "../language/translation.hpp"
#include "network_view.h"
#include "core.h"
#include "network_credentials.h"
#include "google_drive.h"
#include "drive_shelf.h"
#include "../network_help/guide.h"
#include <KIO/ListJob>
#include <KIO/Job>
#include <KProtocolInfo>
#include <QPainter>

namespace {
constexpr int EntryRole = Qt::UserRole + 1;
constexpr int ConnectionRole = Qt::UserRole + 2;
const QString helpKey = "action:help";
const QString driveKey = "action:google-drive";
QString connectionType(const NetworkEntry &entry) {
  if (entry.key == helpKey) return "help";
  if (entry.key == driveKey) return "google-drive";
  if (entry.computer || !entry.url.host().isEmpty()) return {};
  // Some KIO workers supply the remoteview desktop link instead of the target URL.
  if (entry.url.scheme() == "remote" && entry.url.path().count('/') == 1) {
    auto name = entry.url.fileName();
    if (name.endsWith(".desktop")) name.chop(8);
    if (name.endsWith("-network")) name.chop(8);
    if (name == "help" || name == "google-drive") return {};
    return name;
  }
  if (!entry.url.path().isEmpty() && entry.url.path() != "/") return {};
  return entry.url.scheme() == "obexftp" ? QStringLiteral("bluetooth") : entry.url.scheme();
}
QStringList viewModes() {
  QStringList result;
  for (const auto &option : DriveShelf::viewOptions()) if (option.first.startsWith("win")) result << option.first;
  return result;
}
class NetworkDelegate : public QStyledItemDelegate {
public:
  using QStyledItemDelegate::QStyledItemDelegate;
  QSize sizeHint(const QStyleOptionViewItem &, const QModelIndex &) const override {
    return qobject_cast<QListWidget *>(parent())->gridSize();
  }
  void paint(QPainter *painter, const QStyleOptionViewItem &option, const QModelIndex &index) const override {
    const auto entry = index.data(EntryRole).value<NetworkEntry>();
    painter->save();
    const auto setting = parent()->property("explorerMode").toString();
    const bool themed = setting.endsWith("-themed");
    const auto mode = themed ? setting.chopped(7) : setting;
    const bool classic = mode == "winme";
    const auto card = option.rect.adjusted(0, 0, -12, -4);
    const bool selected = option.state & QStyle::State_Selected;
    const bool focused = option.state & QStyle::State_HasFocus;
    painter->setRenderHint(QPainter::Antialiasing); painter->setFont(ExplorerStyle::font(mode));
    ExplorerStyle::highlight(*painter,card,mode,themed,option.palette,selected,option.state & QStyle::State_MouseOver);
    const bool offline = entry.computer && entry.state == NetworkState::Offline;
    const int iconSize = classic ? 34 : 52;
    const auto icon = entry.computer ? NetworkComputers::icon(entry,iconSize) : Fusion::icon(entry.icon,"network-workgroup");
    icon.paint(painter,classic ? QRect(card.left()+(card.width()-34)/2,card.top()+4,34,34)
                              : QRect(card.left()+8,card.top()+(card.height()-52)/2,52,52));
    if (classic) {
      ExplorerStyle::caption(*painter,QRect(card.left()+3,card.top()+42,card.width()-6,48),entry.name,themed,option.palette,selected,focused);
    } else {
      const int x=card.left()+68, width=qMax(1,card.width()-78);
      painter->setPen(themed ? option.palette.color(selected ? QPalette::HighlightedText : QPalette::Text) : QColor("#111111"));
      painter->drawText(QRect(x,card.top()+8,width,22),Qt::AlignVCenter,painter->fontMetrics().elidedText(entry.name,Qt::ElideRight,width));
      QColor detail = themed ? option.palette.color(selected ? QPalette::HighlightedText : QPalette::PlaceholderText) : QColor("#5c6369");
      if (offline && !selected) detail = themed && option.palette.color(QPalette::Window).lightness()<128 ? QColor("#ef9aa8") : QColor("#ac354b");
      painter->setPen(detail);
      painter->drawText(QRect(x,card.top()+30,width,20),Qt::AlignVCenter,
          painter->fontMetrics().elidedText(entry.computer ? NetworkComputers::stateText(entry) : entry.description,Qt::ElideRight,width));
      if (focused) { painter->setBrush(Qt::NoBrush); painter->setPen(QPen(themed ? ExplorerStyle::accent() : QColor("#7c9bba"),1,Qt::DotLine)); painter->drawRect(card.adjusted(2,2,-3,-3)); }
    }
    painter->restore();
  }
};
}

NetworkDiscovery::NetworkDiscovery(QObject *parent) : QObject(parent) {
  connect(&netbios,&NetbiosDiscovery::found,this,&NetworkDiscovery::found);
  connect(&netbios,&NetbiosDiscovery::finished,this,[this] { netbiosActive=false; finishIfIdle(); });
  deadline.setSingleShot(true); deadline.setInterval(30000);
  connect(&deadline,&QTimer::timeout,this,[this] {
    cancel(); emit finished("Search finished. Some computers may not have replied. Try Scan again.");
  });
}
NetworkDiscovery::~NetworkDiscovery() { cancel(); }
void NetworkDiscovery::cancel() {
  ++generation; deadline.stop(); active=false; netbiosActive=false; netbios.cancel();
  const auto pending = jobs; jobs.clear();
  for (const auto &job : pending) if (job) { disconnect(job,nullptr,this,nullptr); job->kill(); }
}
void NetworkDiscovery::stop() {
  const bool running = active; cancel();
  if (running) emit finished("Search stopped.");
}
void NetworkDiscovery::start() {
  cancel(); error.clear(); active=true; netbiosActive=true;
  const auto current = generation;
  emit started();
  if (!active || current != generation) return;
  for (const auto &url : {QUrl("smb://"),QUrl("remote:/")}) {
    if (!KProtocolInfo::isKnownProtocol(url.scheme())) {
      if (url.scheme()=="smb") error="File sharing discovery needs the kio-extras package.";
      continue;
    }
    auto *job = KIO::listDir(url,KIO::HideProgressInfo);
    job->setUiDelegate(nullptr);
    job->addMetaData("no-auth-prompt","true");
    jobs.append(job);
    connect(job,&KIO::ListJob::entries,this,[this,current,url](KIO::Job *,const KIO::UDSEntryList &values) {
      if (current != generation) return;
      for (const auto &value : values) if (const auto item = entry(value,url)) emit found(*item);
    });
    connect(job,&KJob::result,this,[this,current,url,job](KJob *result) {
      if (current != generation) return;
      jobs.removeAll(job);
      if (result->error() && url.scheme()=="smb") {
        QTextDocument text; text.setHtml(result->errorString());
        error="Could not finish discovery: "+text.toPlainText();
      }
      finishIfIdle();
    });
  }
  netbios.start();
  if (active) deadline.start();
}
void NetworkDiscovery::finishIfIdle() {
  if (active && jobs.isEmpty() && !netbiosActive) {
    active=false; deadline.stop(); emit finished(error);
  }
}
std::optional<NetworkEntry> NetworkDiscovery::entry(const KIO::UDSEntry &value,const QUrl &source) {
  const auto rawName = value.stringValue(KIO::UDSEntry::UDS_NAME);
  if (rawName.isEmpty() || rawName=="." || rawName=="..") return {};
  NetworkEntry item;
  item.name=value.stringValue(KIO::UDSEntry::UDS_DISPLAY_NAME);
  if (item.name.isEmpty()) item.name=rawName;
  const auto mime=value.stringValue(KIO::UDSEntry::UDS_MIME_TYPE);
  const bool smb=source.scheme()=="smb";
  item.url=QUrl(value.stringValue(smb ? KIO::UDSEntry::UDS_URL : KIO::UDSEntry::UDS_TARGET_URL));
  if (item.url.isEmpty() && !smb) item.url=QUrl(value.stringValue(KIO::UDSEntry::UDS_URL));
  if (item.url.isEmpty() && smb) { item.url=QUrl("smb://"); item.url.setHost(rawName); }
  // Remote links are navigable locations, never executable desktop files or
  // arbitrary URLs supplied by a discovered device.
  const QStringList protocols{"smb","remote","network","sftp","fish","ftp","ftps","nfs","afp",
                              "dav","davs","webdav","webdavs","bluetooth","obexftp","afc","mtp","kdeconnect"};
  if (!item.url.isValid() || !protocols.contains(item.url.scheme()) ||
      !item.url.password().isEmpty() || item.url.hasQuery() || item.url.hasFragment()) return {};
  if (smb && (item.url.scheme()!="smb" || item.url.host().isEmpty() ||
              (!item.url.path().isEmpty() && item.url.path()!="/"))) return {};
  const bool group=mime=="application/x-smb-workgroup";
  item.computer=smb && !group;
  item.description=item.computer ? "Shared folders" : group ? "Workgroup" : "Browse connection";
  item.icon=value.stringValue(KIO::UDSEntry::UDS_ICON_NAME);
  if (item.computer && (item.icon.isEmpty() || item.icon=="network-server")) item.icon="computer";
  if (item.icon.isEmpty()) item.icon="network-workgroup";
  // Only themed icon names are accepted from network replies.
  if (item.icon.contains('/') || item.icon.contains(':')) item.icon="network-server";
  item.key=item.computer ? NetworkComputers::key(item.url)
                         : "connection:"+item.url.adjusted(QUrl::StripTrailingSlash).toString();
  return item;
}

const QList<QPair<QString, QString>> &NetworkView::connectionOptions() {
  static const QList<QPair<QString, QString>> options{
      {"afc", "Apple Devices"}, {"bluetooth", "Bluetooth"}, {"help", "Help"},
      {"kdeconnect", "KDE Connect Devices"}, {"mtp", "MTP Devices"}, {"smb", "Shared Folders (SMB)"},
      {"google-drive", "My Google Drive"}};
  return options;
}
bool NetworkView::viewButtonEnabled(const QSettings &settings, const QString &mode) {
  return settings.value("network/viewButtons/" + mode, mode.endsWith("-themed")).toBool();
}
NetworkView::NetworkView(QWidget *parent,NetworkDiscovery *scanner,NetworkComputers *saved,Fusion::Preferences *settings) : QWidget(parent),
    preferences(settings ? settings->settings.fileName() : QString()),
    discovery(scanner ? scanner : new NetworkDiscovery(this)), known(saved ? saved : NetworkComputers::forSettings(preferences.settings.fileName())) {
  setObjectName("networkPage"); setAttribute(Qt::WA_StyledBackground);
  auto *layout=new QVBoxLayout(this); layout->setContentsMargins(14,10,14,8); layout->setSpacing(8);
  headerLayout=new QGridLayout; headerLayout->setContentsMargins(0,0,0,0); headerLayout->setHorizontalSpacing(12); headerLayout->setVerticalSpacing(6);
  headingBody=new QWidget;
  auto *identity=new QVBoxLayout(headingBody); identity->setContentsMargins(0,0,0,0); identity->setSpacing(2);
  auto *title=new QLabel(FusionI18n::text("Network")); title->setObjectName("networkHeading"); auto font=title->font(); font.setPixelSize(22); font.setBold(true); title->setFont(font);
  identity->addWidget(title);
  auto *subtitle=new QLabel(FusionI18n::text("Computers and shared folders")); subtitle->setObjectName("networkSubtitle"); subtitle->setWordWrap(true); identity->addWidget(subtitle);
  actions=new QWidget; actions->setSizePolicy(QSizePolicy::Ignored,QSizePolicy::Preferred);
  actionsLayout=new QGridLayout(actions); actionsLayout->setContentsMargins(0,0,0,0); actionsLayout->setSpacing(6);
  connectButton=new QPushButton(FusionI18n::text("Connect to computer…"),actions); connectButton->setObjectName("networkConnect");
  connectButton->setToolTip(FusionI18n::text("Connect to computer…"));
  connect(connectButton,&QPushButton::clicked,this,&NetworkView::connectRequested);
  credentials=new QPushButton(FusionI18n::text("Saved Credentials"),actions); credentials->setObjectName("networkSavedCredentials");
  credentials->setIcon(Fusion::icon("dialog-password","preferences-desktop-user-password"));
  credentials->setToolTip(FusionI18n::text("Forget remembered network usernames and passwords"));
  connect(credentials,&QPushButton::clicked,this,[this] {
    auto *dialog=new NetworkCredentialsDialog(known,this); dialog->setAttribute(Qt::WA_DeleteOnClose); dialog->open();
  });
  rescan=new QPushButton(FusionI18n::text("Scan again"),actions); rescan->setObjectName("networkScan");
  rescan->setToolTip(FusionI18n::text("Scan again") + " · F5");
  connect(rescan,&QPushButton::clicked,this,[this] { if (busy) stop(); else scan(); });
  viewButtons=new QWidget; viewButtons->setObjectName("networkViewButtons"); viewButtons->setSizePolicy(QSizePolicy::Ignored,QSizePolicy::Preferred);
  viewButtonsLayout=new QGridLayout(viewButtons); viewButtonsLayout->setContentsMargins(0,0,0,0); viewButtonsLayout->setSpacing(4);
  viewChoices=new QButtonGroup(this); viewChoices->setExclusive(true);
  for (const auto &[mode,label] : DriveShelf::viewOptions()) {
    if (!mode.startsWith("win")) continue;
    auto *button=new QToolButton(viewButtons); button->setObjectName("networkView_"+mode); button->setProperty("viewMode",mode);
    button->setText(label); button->setCheckable(true); button->setFixedSize(mode=="winme-themed" ? 50 : mode.endsWith("-themed") ? 42 : 38,32);
    const auto edition=mode.mid(3).section('-',0,0).toUpper();
    button->setToolTip("Windows "+edition+(mode.endsWith("-themed") ? " · Fusion Files theme colors and background" : " · Original colors"));
    button->setAccessibleName(button->toolTip()); viewChoices->addButton(button);
    connect(button,&QToolButton::clicked,this,[this,mode] {
      const auto savedPlace=place(); preferences.settings.setValue("network/viewMode",mode); applyView(); restorePlace(savedPlace);
    });
  }
  layout->addLayout(headerLayout);
  status=new QLabel; status->setObjectName("networkStatus"); status->setTextFormat(Qt::PlainText); status->setWordWrap(true); layout->addWidget(status);
  progress=new QProgressBar; progress->setRange(0,0); progress->setTextVisible(false); progress->setFixedHeight(4); layout->addWidget(progress); progress->hide();
  scroll=new QScrollArea; scroll->setObjectName("networkBrowser"); scroll->setFrameShape(QFrame::NoFrame); scroll->setWidgetResizable(true);
  scroll->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff); scroll->setSizePolicy(QSizePolicy::Expanding,QSizePolicy::Ignored);
  scroll->viewport()->setObjectName("networkViewport"); scroll->viewport()->installEventFilter(this);
  scroll->verticalScrollBar()->installEventFilter(this);
  auto *body=new QWidget; body->setObjectName("networkBody");
  auto *columns=new QHBoxLayout(body); columns->setContentsMargins(10,8,10,16); columns->setSpacing(18);
  information=new QWidget; information->setObjectName("networkInformation"); information->setFixedWidth(180);
  auto *info=new QVBoxLayout(information); info->setContentsMargins(4,4,8,4); info->setSpacing(7);
  auto *art=new QLabel; art->setObjectName("networkInfoIcon"); art->setPixmap(Fusion::icon("network-workgroup").pixmap(64,64)); info->addWidget(art);
  infoName=new QLabel(FusionI18n::text("Network")); infoName->setObjectName("networkInfoName"); infoName->setTextFormat(Qt::PlainText); infoName->setWordWrap(true); info->addWidget(infoName);
  infoDetails=new QLabel; infoDetails->setObjectName("networkInfoDetails"); infoDetails->setTextFormat(Qt::PlainText); infoDetails->setWordWrap(true); info->addWidget(infoDetails); info->addStretch();
  columns->addWidget(information);
  auto *groups=new QWidget; groups->setObjectName("networkGroups");
  auto *sections=new QVBoxLayout(groups); sections->setContentsMargins(0,0,0,0); sections->setSpacing(14);
  auto section=[&](const QString &key,ExplorerStyle::Heading *&heading,QWidget *&contents) {
    auto *box=new QWidget; box->setObjectName("networkSection");
    auto *group=new QVBoxLayout(box); group->setContentsMargins(0,0,0,0); group->setSpacing(2);
    heading=new ExplorerStyle::Heading; heading->setObjectName("networkSection_"+key); group->addWidget(heading);
    contents=new QWidget; contents->setObjectName("networkSectionBody"); group->addWidget(contents); sections->addWidget(box);
    connect(heading,&QAbstractButton::toggled,this,[this,key,contents](bool expanded) {
      preferences.settings.setValue("network/groups/"+viewMode+'/'+key,expanded); contents->setVisible(expanded);
      if (!expanded) { pendingPlace.clear(); (key=="computers" ? computers : connections)->clearSelection(); }
      scheduleSizing();
    });
  };
  section("computers",computerHeading,computerBody);
  auto *upper=new QVBoxLayout(computerBody); upper->setContentsMargins(0,0,0,0); upper->setSpacing(0);
  empty=new QLabel; empty->setObjectName("networkEmpty"); empty->setWordWrap(true); upper->addWidget(empty);
  computers=makeList("networkComputers"); upper->addWidget(computers);
  section("connections",connectionHeading,connectionBody);
  auto *lower=new QVBoxLayout(connectionBody); lower->setContentsMargins(0,0,0,0); lower->setSpacing(0);
  connections=makeList("networkConnections"); lower->addWidget(connections);
  sections->addStretch(); columns->addWidget(groups,1); scroll->setWidget(body); layout->addWidget(scroll,1);
  hint=new QLabel;
  hint->setObjectName("networkHint"); hint->setWordWrap(true); layout->addWidget(hint);
  connect(discovery,&NetworkDiscovery::started,this,[this] {
    busy=true; resume=false; outcome.clear();
    if (pendingPlace.isEmpty()) pendingPlace=place();
    for (const auto &key : entries.keys())
      if (key!=helpKey && key!=driveKey && !entries[key]->data(EntryRole).value<NetworkEntry>().computer) delete entries.take(key);
    known->refreshAvailability(); scheduleSizing();
    rescan->setText(FusionI18n::text("Stop scan")); rescan->setToolTip(FusionI18n::text("Stop scan")); progress->show(); updateStatus(); layoutHeader(); emit selectionChanged();
  });
  connect(discovery,&NetworkDiscovery::found,this,&NetworkView::addEntry);
  connect(discovery,&NetworkDiscovery::finished,this,[this](const QString &message) {
    busy=false; outcome=message; progress->hide(); rescan->setText(FusionI18n::text("Scan again")); rescan->setToolTip(FusionI18n::text("Scan again") + " · F5"); applyPlace(); updateStatus(); layoutHeader();
  });
  connect(known,&NetworkComputers::changed,this,&NetworkView::syncComputers);
  NetworkEntry help; help.key=helpKey; help.name="Help"; help.description="Windows & Linux sharing"; help.icon="help-about";
  connect(GoogleDrive::instance(), &GoogleDrive::changed, this, &NetworkView::updateGoogleDrive);
  refreshPreferences();
  updateGoogleDrive();
  updateEntry(help); syncComputers(); applyView(); updateInformation(); scheduleSizing();
}
QListWidget *NetworkView::makeList(const QString &name) {
  auto *list=new QListWidget; list->setObjectName(name); list->setViewMode(QListView::IconMode);
  list->setResizeMode(QListView::Adjust); list->setMovement(QListView::Static); list->setWrapping(true);
  list->setGridSize({248,98}); list->setSpacing(0); list->setMouseTracking(true);
  list->setSelectionMode(QAbstractItemView::SingleSelection); list->setDragDropMode(QAbstractItemView::NoDragDrop);
  list->setItemDelegate(new NetworkDelegate(list)); list->setFrameShape(QFrame::NoFrame);
  list->setSizePolicy(QSizePolicy::Expanding,QSizePolicy::Fixed);
  list->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  list->setVerticalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
  list->setStyleSheet("QListWidget { background: transparent; border: none; padding: 0; margin: 0; }");
  list->viewport()->setAutoFillBackground(false);
  list->installEventFilter(this); list->viewport()->installEventFilter(this);
  connect(list,&QListWidget::itemActivated,this,[this](QListWidgetItem *item) { activate(item->data(EntryRole).value<NetworkEntry>()); });
  connect(list,&QListWidget::currentItemChanged,this,[this,list](QListWidgetItem *item) {
    if (!item || !list->hasFocus()) return;
    const auto tile=list->visualItemRect(item);
    if (tile.isEmpty()) return;
    const auto center=list->viewport()->mapTo(scroll->widget(),tile.center());
    scroll->ensureVisible(center.x(),center.y(),0,tile.height()/2+1);
  });
  connect(list,&QListWidget::itemSelectionChanged,this,[this,list] {
    if (!list->selectedItems().isEmpty()) {
      if (activeList && activeList!=list) { QSignalBlocker blocker(activeList); activeList->clearSelection(); }
      activeList=list; pendingPlace.clear();
    }
    updateInformation(); emit selectionChanged();
  });
  list->setContextMenuPolicy(Qt::CustomContextMenu);
  connect(list,&QListWidget::customContextMenuRequested,this,[this,list](const QPoint &point) {
    QMenu menu;
    if (auto *item=list->itemAt(point)) {
      const auto entry=item->data(EntryRole).value<NetworkEntry>();
      list->setCurrentItem(item);
      menu.addAction(entry.key==helpKey ? "Open help" : "Open",this,[this,entry] { activate(entry); });
      if (entry.key!=helpKey) {
        menu.addAction(FusionI18n::text("Open in new tab"),this,[this,entry] { activate(entry,true); });
        if (entry.key == driveKey) {
          auto *drive = GoogleDrive::instance();
          menu.addAction(FusionI18n::text("Open Drive on the web"), this, [this] { GoogleDrive::openWebsite(this); });
          if (drive->signedIn()) {
            menu.addAction(FusionI18n::text("Upload status"), this, [this, drive] { drive->uploadStatus(this); });
            menu.addAction(FusionI18n::text("Log out"), this, [this, drive] { drive->logout(this); });
          }
          else menu.addAction(FusionI18n::text("Use my own Google app…"), this, [this, drive] {
            drive->setUpApp(this, [this](const QUrl &url) { emit locationRequested(url, false); });
          });
        } else {
          menu.addAction(FusionI18n::text("Copy address"),this,[entry] { QApplication::clipboard()->setText(Fusion::displayPath(NetworkComputers::connectionUrl(entry))); });
        }
      }
      if (entry.computer) menu.addAction(FusionI18n::text("Forget computer"),this,[this,entry] { known->forget(entry.key); });
      menu.addSeparator();
    }
    menu.addAction(FusionI18n::text("Scan again"),this,&NetworkView::scan);
    menu.exec(list->viewport()->mapToGlobal(point));
  });
  return list;
}
void NetworkView::scan() { discovery->start(); }
void NetworkView::stop() { discovery->stop(); }
void NetworkView::activate(const NetworkEntry &entry,bool newTab) {
  const auto *item = entries.value(entry.key);
  if (!item || item->isHidden()) return;
  if (entry.key==helpKey) FusionNetworkHelp::open(this,Fusion::root());
  else if (entry.key == driveKey) {
    GoogleDrive::instance()->open(this, [this, newTab](const QUrl &url) { emit locationRequested(url, newTab); });
  } else emit locationRequested(NetworkComputers::connectionUrl(entry),newTab);
}
void NetworkView::hideEvent(QHideEvent *event) { resume=busy; stop(); QWidget::hideEvent(event); }
void NetworkView::showEvent(QShowEvent *event) { QWidget::showEvent(event); GoogleDrive::instance()->refresh(); refreshPreferences(); applyView(); if (resume) scan(); }
void NetworkView::resizeEvent(QResizeEvent *event) { QWidget::resizeEvent(event); layoutHeader(); scheduleSizing(); }
void NetworkView::changeEvent(QEvent *event) {
  QWidget::changeEvent(event);
  if (event->type()==QEvent::StyleChange || event->type()==QEvent::PaletteChange || event->type()==QEvent::FontChange) scheduleSizing();
}
void NetworkView::layoutHeader() {
  if (!headerLayout || !viewChoices) return;
  const bool compact = width() < 220;
  connectButton->setText(compact ? FusionI18n::text("Connect…") : FusionI18n::text("Connect to computer…"));
  credentials->setText(compact ? FusionI18n::text("Credentials") : FusionI18n::text("Saved Credentials"));
  QList<QWidget *> actionItems, choices;
  for (auto *button : actions->findChildren<QPushButton *>(QString(),Qt::FindDirectChildrenOnly)) actionItems << button;
  for (auto *button : viewButtons->findChildren<QToolButton *>(QString(),Qt::FindDirectChildrenOnly))
    if (!button->isHidden()) choices << button;
  auto widthOf=[](const QList<QWidget *> &widgets,int gap) {
    int width=0; for (const auto *widget : widgets) width+=widget->sizeHint().width();
    return width+qMax(0,widgets.size()-1)*gap;
  };
  const int available=qMax(1,width()-28), identity=headingBody->sizeHint().width();
  const bool beside=identity+12+qMax(widthOf(actionItems,6),widthOf(choices,4))<=available;
  QString signature=QString::number(available)+':'+QString::number(identity);
  for (auto *widget : actionItems) signature+=':'+QString::number(widget->sizeHint().width())+'x'+QString::number(widget->sizeHint().height());
  for (auto *widget : choices) signature += ':' + widget->property("viewMode").toString();
  if (signature==headerState) return;
  headerState=signature;
  auto arrange=[](QGridLayout *grid,const QList<QWidget *> &widgets,int available,int gap) {
    while (auto *item=grid->takeAt(0)) delete item;
    int row=0,column=0,width=0;
    for (auto *widget : widgets) {
      const int size=widget->minimumWidth()>0 ? widget->minimumWidth() : widget->sizeHint().width();
      if (column && width+gap+size>available) { ++row; column=0; width=0; }
      grid->addWidget(widget,row,column++,Qt::AlignRight); width+=(width ? gap : 0)+size;
    }
    grid->setAlignment(Qt::AlignRight | Qt::AlignVCenter);
  };
  const int room=beside ? available-identity-12 : available;
  arrange(actionsLayout,actionItems,room,6); arrange(viewButtonsLayout,choices,room,4);
  while (auto *item=headerLayout->takeAt(0)) delete item;
  if (beside) {
    headerLayout->addWidget(headingBody,0,0,choices.isEmpty() ? 1 : 2,1);
    headerLayout->addWidget(actions,0,1);
    if (!choices.isEmpty()) headerLayout->addWidget(viewButtons,1,1);
  } else {
    headerLayout->addWidget(headingBody,0,0,1,2);
    headerLayout->addWidget(actions,1,0,1,2);
    if (!choices.isEmpty()) headerLayout->addWidget(viewButtons,2,0,1,2);
  }
  headerLayout->setColumnStretch(0,beside ? 0 : 1); headerLayout->setColumnStretch(1,beside ? 1 : 0);
}
void NetworkView::refreshPreferences() {
  preferences.settings.sync();
  const bool showButtons = preferences.settings.value("network/showViewButtons", true).toBool();
  bool anyButtons = false;
  for (auto *button : viewChoices->buttons()) {
    const bool visible = showButtons && viewButtonEnabled(preferences.settings, button->property("viewMode").toString());
    button->setVisible(visible);
    anyButtons |= visible;
  }
  viewButtons->setVisible(anyButtons);
  layoutHeader();
  QSet<QString> hidden;
  for (const auto &option : connectionOptions())
    if (!preferences.settings.value("network/connections/" + option.first, true).toBool()) hidden.insert(option.first);
  if (hidden != hiddenConnections) {
    hiddenConnections = hidden;
    setFilter(filterText);
  }
  hint->setText(hiddenConnections.contains("help") ? FusionI18n::text("Double-click to open · Right-click for more options")
      : FusionI18n::text("Double-click to open · Right-click for more options · Use Help for Windows and Linux sharing setup"));
}
void NetworkView::applyView() {
  if (!viewChoices) return;
  auto requested=preferences.settings.value("network/viewMode",preferences.settings.value("computer/viewMode","win7-themed")).toString();
  if (!viewModes().contains(requested)) requested="win7-themed";
  viewMode=requested;
  const bool themed=viewMode.endsWith("-themed");
  for (auto *button : viewChoices->buttons()) button->setChecked(button->property("viewMode").toString()==viewMode);
  const QString foreground=themed ? "palette(text)" : "#202020";
  QString style=QString(
      "QScrollArea#networkBrowser, QWidget#networkViewport, QWidget#networkBody, QWidget#networkGroups, QWidget#networkSection, QWidget#networkSectionBody {background:transparent; border:none;}"
      "QWidget#networkInformation {background:%1; border:none;}"
      "QWidget#networkInformation QLabel {background:transparent; color:%2; font-family:Tahoma; font-size:12px; border:none;}"
      "QWidget#networkInformation QLabel#networkInfoName {font-size:19px; font-weight:bold; padding-bottom:7px; border-bottom:2px solid %3;}"
      "QWidget#networkInformation QLabel#networkInfoDetails {padding:6px 0;}"
      "QLabel#networkHeading {color:palette(text); font-size:22px; font-weight:700; padding:0;}"
      "QLabel#networkSubtitle, QLabel#networkStatus, QLabel#networkHint {color:palette(placeholder-text); background:transparent; padding:0;}"
      "QLabel#networkEmpty {color:%2; background:transparent; padding:12px;}"
      "QListWidget#networkComputers, QListWidget#networkConnections {background:transparent; border:none; padding:0; margin:0;}")
      .arg(themed ? "transparent" : "qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #eef6fa,stop:.3 #fff,stop:1 #fff)",foreground,themed ? "palette(midlight)" : "#739bd1");
  if (!themed) style.append("QScrollArea#networkBrowser, QWidget#networkViewport, QWidget#networkBody {background:white;}");
  if (styleSheet()!=style) setStyleSheet(style);
  scroll->widget()->setAutoFillBackground(false); scroll->viewport()->setAutoFillBackground(false);
  for (auto *list : {computers,connections}) { list->setProperty("explorerMode",viewMode); list->viewport()->update(); }
  for (const auto &key : {QString("computers"),QString("connections")}) {
    auto *heading=key=="computers" ? computerHeading : connectionHeading;
    auto *body=key=="computers" ? computerBody : connectionBody;
    heading->themed=themed; heading->update();
    const bool expanded=preferences.settings.value("network/groups/"+viewMode+'/'+key,true).toBool();
    { QSignalBlocker block(heading); heading->setChecked(expanded); } body->setVisible(expanded);
    if (!expanded) (key=="computers" ? computers : connections)->clearSelection();
  }
  if (auto *art=findChild<QLabel *>("networkInfoIcon")) art->setPixmap(Fusion::icon("network-workgroup").pixmap(64,64));
  layoutHeader(); scheduleSizing();
}
void NetworkView::updateInformation() {
  if (!infoName) return;
  const auto selected=activeList ? activeList->selectedItems() : QList<QListWidgetItem *>{};
  const auto *item=selected.isEmpty() || selected.first()->isHidden() ? nullptr : selected.first();
  const auto entry=item ? item->data(EntryRole).value<NetworkEntry>() : NetworkEntry{};
  infoName->setText(item ? entry.name : "Network");
  infoDetails->setText(item ? (entry.computer ? NetworkComputers::tooltip(entry).section('\n',1) : entry.description+"\n\nDouble-click to open.")
                            : "Select a computer or connection to view its description.\n\nFind Windows, Linux and NAS computers sharing folders on your local network.");
}
void NetworkView::addEntry(const NetworkEntry &entry) {
  if (entry.computer) { known->remember(entry); return; }
  updateEntry(entry);
}
void NetworkView::updateEntry(const NetworkEntry &entry) {
  auto *list=entry.computer ? computers : connections;
  auto *item=entries.value(entry.key);
  if (!item) item=new QListWidgetItem(list);
  item->setText(entry.name); item->setData(EntryRole,QVariant::fromValue(entry));
  item->setData(ConnectionRole, connectionType(entry));
  item->setToolTip(entry.computer ? NetworkComputers::tooltip(entry) : entry.key==helpKey ? "Windows and Linux sharing setup · illustrated offline guide" : entry.name+"\n"+(entry.key==driveKey ? entry.description : Fusion::displayPath(entry.url)));
  item->setData(Qt::AccessibleTextRole,entry.name+" · "+(entry.computer ? NetworkComputers::stateText(entry) : entry.description));
  entries.insert(entry.key,item);
  list->sortItems(); setFilter(filterText); applyPlace(); updateStatus(); scheduleSizing();
}
void NetworkView::updateGoogleDrive() {
  auto *drive = GoogleDrive::instance();
  NetworkEntry entry;
  entry.key = driveKey;
  entry.name = FusionI18n::text("My Google Drive");
  entry.description = drive->description();
  entry.icon = drive->icon();
  updateEntry(entry);
  updateInformation();
}
void NetworkView::syncComputers() {
  QSet<QString> saved;
  for (const auto &entry : known->entries()) { saved.insert(entry.key); updateEntry(entry); }
  for (const auto &key : entries.keys())
    if (entries[key]->data(EntryRole).value<NetworkEntry>().computer && !saved.contains(key)) delete entries.take(key);
  updateStatus(); scheduleSizing(); updateInformation();
}
void NetworkView::scheduleSizing() {
  if (sizingPending) return;
  sizingPending=true;
  QTimer::singleShot(0,this,[this] { sizingPending=false; sizeLists(); });
}
void NetworkView::sizeLists() {
  if (!scroll) return;
  layoutHeader();
  const auto mode=viewMode.endsWith("-themed") ? viewMode.chopped(7) : viewMode;
  const int pageWidth=scroll->maximumViewportSize().width();
  information->setVisible(mode=="winme" && pageWidth>=490);
  scroll->widget()->layout()->activate();
  const int scrollbarWidth=qMax(0,pageWidth-scroll->viewport()->width());
  const int preferredWidth=ExplorerStyle::columnWidth(mode)+12;
  for (auto *list : {computers,connections}) {
    int visible=0;
    for (int i=0;i<list->count();++i) if (!list->item(i)->isHidden()) ++visible;
    const int width=qMax(1,list->viewport()->width());
    // Keep the same column count when the page scrollbar takes a few pixels.
    const int columns=qMax(1,(width+scrollbarWidth)/preferredWidth);
    // IconMode wraps a tile that lands exactly on the viewport's right edge.
    const QSize cell(qBound(1,(width-1)/columns,preferredWidth),ExplorerStyle::rowHeight(mode)+4);
    if (list->gridSize()!=cell) list->setGridSize(cell);
    const int rows=(visible+columns-1)/columns;
    const int trim=qMax(0,list->height()-list->viewport()->height());
    const int height=rows*cell.height()+trim+(rows ? 2 : 0);
    if (list->height()!=height || list->minimumHeight()!=height) list->setFixedHeight(height);
    list->doItemsLayout();
  }
  applyPlace();
}
void NetworkView::setFilter(const QString &text) {
  filterText=text;
  for (auto *item : std::as_const(entries)) {
    const auto entry=item->data(EntryRole).value<NetworkEntry>();
    const bool disabled = hiddenConnections.contains(item->data(ConnectionRole).toString());
    if (disabled && item->listWidget()->currentItem() == item) item->listWidget()->setCurrentItem(nullptr);
    item->setHidden(disabled || (!entry.name.contains(text,Qt::CaseInsensitive) && !entry.url.host().contains(text,Qt::CaseInsensitive)));
  }
  updateStatus(); updateInformation();
  scheduleSizing();
}
void NetworkView::refreshIcons() { applyView(); computers->viewport()->update(); connections->viewport()->update(); }
QString NetworkView::statusText() const { return status->text(); }
void NetworkView::updateStatus() {
  const auto count=computers->count();
  int online=0,offline=0;
  for (const auto &entry : known->entries()) { online += entry.state==NetworkState::Online; offline += entry.state==NetworkState::Offline; }
  const auto summary=QString("%1 saved computer(s) · %2 online · %3 offline").arg(count).arg(online).arg(offline);
  computerHeading->setText(QString("Computers and shared folders (%1)").arg(count));
  int enabledConnections = 0;
  for (int i = 0; i < connections->count(); ++i)
    if (!hiddenConnections.contains(connections->item(i)->data(ConnectionRole).toString())) ++enabledConnections;
  connectionHeading->setText(QString("Other connections (%1)").arg(enabledConnections));
  connectionHeading->parentWidget()->setVisible(enabledConnections > 0);
  status->setText(!known->errorString().isEmpty() ? known->errorString() : busy ? "Looking for computers… · "+summary
                     : !outcome.isEmpty() ? outcome : summary+" · Scan again to refresh");
  int visible=0; for (int i=0;i<count;++i) if (!computers->item(i)->isHidden()) ++visible;
  empty->setVisible(!visible);
  empty->setText(count ? "No computers match this filter." : busy ? "Computers will appear here as they reply."
      : "No computers found. Check that they are on the same local network and allow discovery, or use Connect to computer… to enter an address.");
  emit statusChanged(status->text());
}
KFileItemList NetworkView::selectedItems() const {
  KFileItemList result;
  if (activeList) for (auto *item : activeList->selectedItems()) {
    const auto entry = item->data(EntryRole).value<NetworkEntry>();
    if (!item->isHidden() && !item->listWidget()->parentWidget()->isHidden() && entry.key!=helpKey && entry.key!=driveKey)
      result << KFileItem(NetworkComputers::connectionUrl(entry),"inode/directory",S_IFDIR);
  }
  return result;
}
QAbstractItemView *NetworkView::itemView() const { return activeList ? activeList.data() : computers; }
QVariantMap NetworkView::place() const {
  const auto selected=selectedItems();
  const auto key=activeList && !activeList->selectedItems().isEmpty() ? activeList->selectedItems().first()->data(EntryRole).value<NetworkEntry>().key : QString();
  return {{"networkSelected",selected.isEmpty() ? QUrl{} : selected.first().url()},
          {"networkSelectedKey",key},{"networkScroll",scroll->verticalScrollBar()->value()}};
}
void NetworkView::restorePlace(const QVariantMap &state) { pendingPlace=state; applyPlace(); }
void NetworkView::applyPlace() {
  if (pendingPlace.isEmpty()) return;
  const auto state=pendingPlace;
  for (auto *item : std::as_const(entries)) {
    const auto entry=item->data(EntryRole).value<NetworkEntry>();
    if (!item->isHidden() && !item->listWidget()->parentWidget()->isHidden() && (entry.key==state.value("networkSelectedKey").toString() ||
        (entry.url.isValid() && entry.url==state.value("networkSelected").toUrl()))) {
      item->listWidget()->setCurrentItem(item); break;
    }
  }
  scroll->verticalScrollBar()->setValue(state.value("networkScroll").toInt());
  pendingPlace=state; // More results can increase the scroll range during a scan.
}
bool NetworkView::eventFilter(QObject *watched,QEvent *event) {
  if (connections && (watched==connections || watched==connections->viewport() || watched==computers || watched==computers->viewport() || (scroll && watched==scroll->viewport())) &&
      (event->type()==QEvent::Resize || event->type()==QEvent::StyleChange || event->type()==QEvent::Show)) scheduleSizing();
  if (event->type()==QEvent::MouseButtonRelease) {
    auto *mouse=static_cast<QMouseEvent *>(event);
    if (mouse->button()==Qt::BackButton) { emit backRequested(); return true; }
    if (mouse->button()==Qt::ForwardButton) { emit forwardRequested(); return true; }
    if (mouse->button()==Qt::MiddleButton) for (auto *list : {computers,connections})
      if (watched==list->viewport()) {
        if (auto *item=list->itemAt(mouse->position().toPoint())) activate(item->data(EntryRole).value<NetworkEntry>(),true);
        return true;
      }
  }
  if (event->type()==QEvent::MouseButtonPress || event->type()==QEvent::Wheel || event->type()==QEvent::KeyPress) pendingPlace.clear();
  return QWidget::eventFilter(watched,event);
}
