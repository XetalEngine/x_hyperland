#include "network_view.h"
#include "core.h"
#include "network_credentials.h"
#include "../network_help/guide.h"
#include <KIO/ListJob>
#include <KIO/Job>
#include <KProtocolInfo>
#include <QPainter>

namespace {
constexpr int EntryRole = Qt::UserRole + 1;
class NetworkDelegate : public QStyledItemDelegate {
public:
  using QStyledItemDelegate::QStyledItemDelegate;
  void paint(QPainter *painter, const QStyleOptionViewItem &option, const QModelIndex &index) const override {
    const auto entry = index.data(EntryRole).value<NetworkEntry>();
    painter->save();
    const auto card = option.rect.adjusted(4, 4, -4, -4);
    const bool selected = option.state & QStyle::State_Selected;
    QColor fill = option.palette.color(selected ? QPalette::Highlight : QPalette::AlternateBase);
    if (!selected) fill.setAlpha(option.state & QStyle::State_MouseOver ? 200 : 120);
    const bool offline = entry.computer && entry.state == NetworkState::Offline;
    if (offline && !selected) fill = QColor(158, 56, 73, 60);
    painter->setPen(QPen(offline ? QColor("#a76370") : option.palette.color(selected ? QPalette::Highlight : QPalette::Mid), 1));
    painter->setBrush(fill); painter->drawRoundedRect(card, 9, 9);
    (entry.computer ? NetworkComputers::icon(entry) : Fusion::icon(entry.icon, "network-workgroup")).paint(
        painter, QRect(card.left()+12,card.top()+23,40,40));
    const auto color = option.palette.color(selected ? QPalette::HighlightedText : QPalette::Text);
    painter->setPen(color);
    auto font = option.font; font.setBold(true); painter->setFont(font);
    const QRect title(card.left()+64,card.top()+12,card.width()-74,42);
    painter->drawText(title, Qt::AlignLeft | Qt::AlignVCenter | Qt::TextWordWrap,
                      entry.name.left(100));
    font.setBold(false); painter->setFont(font);
    painter->drawText(QRect(title.left(),card.top()+61,title.width(),20), Qt::AlignLeft | Qt::AlignVCenter,
        QFontMetrics(font).elidedText(entry.computer ? NetworkComputers::stateText(entry) : entry.description,Qt::ElideRight,title.width()));
    if (option.state & QStyle::State_HasFocus) {
      painter->setBrush(Qt::NoBrush); painter->setPen(QPen(color,1,Qt::DotLine));
      painter->drawRoundedRect(card.adjusted(3,3,-3,-3),7,7);
    }
    painter->restore();
  }
};
}

NetworkDiscovery::NetworkDiscovery(QObject *parent) : QObject(parent) {
  deadline.setSingleShot(true); deadline.setInterval(30000);
  connect(&deadline,&QTimer::timeout,this,[this] {
    cancel(); emit finished("Search finished. Some computers may not have replied. Try Scan again.");
  });
}
NetworkDiscovery::~NetworkDiscovery() { cancel(); }
void NetworkDiscovery::cancel() {
  ++generation; deadline.stop();
  const auto pending = jobs; jobs.clear();
  for (const auto &job : pending) if (job) { disconnect(job,nullptr,this,nullptr); job->kill(); }
}
void NetworkDiscovery::stop() {
  const bool running = !jobs.isEmpty(); cancel();
  if (running) emit finished("Search stopped.");
}
void NetworkDiscovery::start() {
  cancel(); error.clear(); emit started();
  const auto current = generation;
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
      if (jobs.isEmpty()) { deadline.stop(); emit finished(error); }
    });
  }
  if (jobs.isEmpty()) emit finished(error); else deadline.start();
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

NetworkView::NetworkView(QWidget *parent,NetworkDiscovery *scanner,NetworkComputers *saved) : QWidget(parent),
    discovery(scanner ? scanner : new NetworkDiscovery(this)), known(saved ? saved : NetworkComputers::forSettings()) {
  setObjectName("networkPage");
  auto *layout=new QVBoxLayout(this); layout->setContentsMargins(16,14,16,12); layout->setSpacing(10);
  auto *heading=new QHBoxLayout;
  auto *title=new QLabel("Network"); auto font=title->font(); font.setPointSize(18); font.setBold(true); title->setFont(font);
  heading->addWidget(title); heading->addStretch();
  auto *connectButton=new QPushButton("Connect to computer…"); connectButton->setObjectName("networkConnect");
  connect(connectButton,&QPushButton::clicked,this,&NetworkView::connectRequested); heading->addWidget(connectButton);
  auto *credentials=new QPushButton("Saved Credentials"); credentials->setObjectName("networkSavedCredentials");
  credentials->setIcon(Fusion::icon("dialog-password","preferences-desktop-user-password"));
  credentials->setToolTip("Forget remembered network usernames and passwords"); heading->addWidget(credentials);
  connect(credentials,&QPushButton::clicked,this,[this] {
    auto *dialog=new NetworkCredentialsDialog(known,this); dialog->setAttribute(Qt::WA_DeleteOnClose); dialog->open();
  });
  rescan=new QPushButton("Scan again"); rescan->setObjectName("networkScan"); heading->addWidget(rescan);
  connect(rescan,&QPushButton::clicked,this,[this] { if (busy) stop(); else scan(); });
  layout->addLayout(heading);
  auto *description=new QLabel("Find Windows, Linux and NAS computers sharing folders on your local network.");
  description->setWordWrap(true); layout->addWidget(description);
  status=new QLabel; status->setObjectName("networkStatus"); status->setTextFormat(Qt::PlainText); status->setWordWrap(true); layout->addWidget(status);
  progress=new QProgressBar; progress->setRange(0,0); progress->setTextVisible(false); progress->setFixedHeight(4); layout->addWidget(progress); progress->hide();
  auto *label=new QLabel("COMPUTERS & SHARED FOLDERS"); layout->addWidget(label);
  empty=new QLabel; empty->setObjectName("networkEmpty"); empty->setWordWrap(true); layout->addWidget(empty);
  computers=makeList("networkComputers"); layout->addWidget(computers,1);
  auto *connectionsHeading=new QHBoxLayout;
  connectionsHeading->addWidget(new QLabel("OTHER CONNECTIONS"));
  auto *helpButton=new QToolButton(this); helpButton->setObjectName("networkHelp");
  helpButton->setIcon(Fusion::icon("help-about", "dialog-information")); helpButton->setText("Help");
  helpButton->setToolButtonStyle(Qt::ToolButtonTextBesideIcon);
  helpButton->setToolTip("Windows and Linux sharing setup · illustrated offline guide");
  connect(helpButton,&QToolButton::clicked,this,[this] { FusionNetworkHelp::open(this,Fusion::root()); });
  connectionsHeading->addWidget(helpButton); connectionsHeading->addStretch();
  layout->addLayout(connectionsHeading);
  connections=makeList("networkConnections"); connections->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff); layout->addWidget(connections);
  auto *help=new QLabel("Double-click a computer to browse its shares. The computer must have sharing and network discovery enabled.");
  help->setWordWrap(true); layout->addWidget(help);
  connect(discovery,&NetworkDiscovery::started,this,[this] {
    busy=true; resume=false; outcome.clear();
    if (pendingPlace.isEmpty()) pendingPlace=place();
    for (const auto &key : entries.keys())
      if (!entries[key]->data(EntryRole).value<NetworkEntry>().computer) delete entries.take(key);
    known->refreshAvailability(); scheduleSizing();
    rescan->setText("Stop scan"); progress->show(); updateStatus(); emit selectionChanged();
  });
  connect(discovery,&NetworkDiscovery::found,this,&NetworkView::addEntry);
  connect(discovery,&NetworkDiscovery::finished,this,[this](const QString &message) {
    busy=false; outcome=message; progress->hide(); rescan->setText("Scan again"); applyPlace(); updateStatus();
  });
  connect(known,&NetworkComputers::changed,this,&NetworkView::syncComputers);
  syncComputers(); scheduleSizing();
}
QListWidget *NetworkView::makeList(const QString &name) {
  auto *list=new QListWidget; list->setObjectName(name); list->setViewMode(QListView::IconMode);
  list->setResizeMode(QListView::Adjust); list->setMovement(QListView::Static); list->setWrapping(true);
  list->setGridSize({248,98}); list->setSpacing(0); list->setMouseTracking(true);
  list->setSelectionMode(QAbstractItemView::SingleSelection); list->setDragDropMode(QAbstractItemView::NoDragDrop);
  list->setItemDelegate(new NetworkDelegate(list)); list->setFrameShape(QFrame::NoFrame);
  list->setStyleSheet("QListWidget { background: transparent; border: none; }");
  list->installEventFilter(this); list->viewport()->installEventFilter(this);
  connect(list,&QListWidget::itemActivated,this,[this](QListWidgetItem *item) { emit locationRequested(item->data(EntryRole).value<NetworkEntry>().url,false); });
  connect(list,&QListWidget::itemSelectionChanged,this,[this,list] {
    if (!list->selectedItems().isEmpty()) {
      if (activeList && activeList!=list) { QSignalBlocker blocker(activeList); activeList->clearSelection(); }
      activeList=list; pendingPlace.clear();
    }
    emit selectionChanged();
  });
  list->setContextMenuPolicy(Qt::CustomContextMenu);
  connect(list,&QListWidget::customContextMenuRequested,this,[this,list](const QPoint &point) {
    QMenu menu;
    if (auto *item=list->itemAt(point)) {
      const auto url=item->data(EntryRole).value<NetworkEntry>().url;
      menu.addAction("Open",this,[this,url] { emit locationRequested(url,false); });
      menu.addAction("Open in new tab",this,[this,url] { emit locationRequested(url,true); });
      menu.addAction("Copy address",this,[url] { QApplication::clipboard()->setText(Fusion::displayPath(url)); });
      const auto entry=item->data(EntryRole).value<NetworkEntry>();
      if (entry.computer) menu.addAction("Forget computer",this,[this,entry] { known->forget(entry.key); });
      menu.addSeparator();
    }
    menu.addAction("Scan again",this,&NetworkView::scan);
    menu.exec(list->viewport()->mapToGlobal(point));
  });
  return list;
}
void NetworkView::scan() { discovery->start(); }
void NetworkView::stop() { discovery->stop(); }
void NetworkView::hideEvent(QHideEvent *event) { resume=busy; stop(); QWidget::hideEvent(event); }
void NetworkView::showEvent(QShowEvent *event) { QWidget::showEvent(event); if (resume) scan(); }
void NetworkView::addEntry(const NetworkEntry &entry) {
  if (entry.computer) { known->remember(entry); return; }
  updateEntry(entry);
}
void NetworkView::updateEntry(const NetworkEntry &entry) {
  auto *list=entry.computer ? computers : connections;
  auto *item=entries.value(entry.key);
  if (!item) item=new QListWidgetItem(list);
  item->setText(entry.name); item->setData(EntryRole,QVariant::fromValue(entry));
  item->setToolTip(entry.computer ? NetworkComputers::tooltip(entry) : entry.name+"\n"+Fusion::displayPath(entry.url));
  item->setData(Qt::AccessibleTextRole,entry.name+" · "+(entry.computer ? NetworkComputers::stateText(entry) : entry.description));
  item->setSizeHint({248,98}); entries.insert(entry.key,item);
  list->sortItems(); setFilter(filterText); applyPlace(); updateStatus(); scheduleSizing();
}
void NetworkView::syncComputers() {
  QSet<QString> saved;
  for (const auto &entry : known->entries()) { saved.insert(entry.key); updateEntry(entry); }
  for (const auto &key : entries.keys())
    if (entries[key]->data(EntryRole).value<NetworkEntry>().computer && !saved.contains(key)) delete entries.take(key);
  updateStatus();
}
void NetworkView::scheduleSizing() {
  if (sizingPending) return;
  sizingPending=true;
  QTimer::singleShot(0,this,[this] { sizingPending=false; sizeConnections(); });
}
void NetworkView::sizeConnections() {
  int visible=0;
  for (int i=0;i<connections->count();++i) if (!connections->item(i)->isHidden()) ++visible;
  // Account for themed padding and the scrollbar's current width. Reserve the
  // full height of up to two rows; only additional rows need scrolling.
  const int width=connections->viewport()->width()+(connections->verticalScrollBar()->isVisible() ? connections->verticalScrollBar()->width() : 0);
  const int columns=qMax(1,width/connections->gridSize().width());
  const int rows=qMax(1,(visible+columns-1)/columns);
  connections->setVerticalScrollBarPolicy(rows>2 ? Qt::ScrollBarAsNeeded : Qt::ScrollBarAlwaysOff);
  const int trim=connections->height()-connections->viewport()->height();
  const int height=qMin(2,rows)*connections->gridSize().height()+qMax(0,trim)+2;
  if (connections->height()!=height || connections->minimumHeight()!=height) connections->setFixedHeight(height);
  connections->doItemsLayout();
}
void NetworkView::setFilter(const QString &text) {
  filterText=text;
  for (auto *item : std::as_const(entries)) {
    const auto entry=item->data(EntryRole).value<NetworkEntry>();
    item->setHidden(!entry.name.contains(text,Qt::CaseInsensitive) && !entry.url.host().contains(text,Qt::CaseInsensitive));
  }
  updateStatus();
  scheduleSizing();
}
void NetworkView::refreshIcons() { computers->viewport()->update(); connections->viewport()->update(); }
QString NetworkView::statusText() const { return status->text(); }
void NetworkView::updateStatus() {
  const auto count=computers->count();
  int online=0,offline=0;
  for (const auto &entry : known->entries()) { online += entry.state==NetworkState::Online; offline += entry.state==NetworkState::Offline; }
  const auto summary=QString("%1 saved computer(s) · %2 online · %3 offline").arg(count).arg(online).arg(offline);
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
  if (activeList) for (auto *item : activeList->selectedItems())
    if (!item->isHidden()) result << KFileItem(item->data(EntryRole).value<NetworkEntry>().url,"inode/directory",S_IFDIR);
  return result;
}
QAbstractItemView *NetworkView::itemView() const { return activeList ? activeList.data() : computers; }
QVariantMap NetworkView::place() const {
  const auto selected=selectedItems();
  return {{"networkSelected",selected.isEmpty() ? QUrl{} : selected.first().url()},
          {"networkScroll",computers->verticalScrollBar()->value()}};
}
void NetworkView::restorePlace(const QVariantMap &state) { pendingPlace=state; applyPlace(); }
void NetworkView::applyPlace() {
  if (pendingPlace.isEmpty()) return;
  const auto state=pendingPlace;
  for (auto *item : std::as_const(entries)) if (item->data(EntryRole).value<NetworkEntry>().url==state.value("networkSelected").toUrl()) {
    item->listWidget()->setCurrentItem(item); break;
  }
  computers->doItemsLayout(); computers->verticalScrollBar()->setValue(state.value("networkScroll").toInt());
  pendingPlace=state; // More results can increase the scroll range during a scan.
}
bool NetworkView::eventFilter(QObject *watched,QEvent *event) {
  if (connections && (watched==connections || watched==connections->viewport()) &&
      (event->type()==QEvent::Resize || event->type()==QEvent::StyleChange || event->type()==QEvent::Show)) scheduleSizing();
  if (event->type()==QEvent::MouseButtonRelease) {
    auto *mouse=static_cast<QMouseEvent *>(event);
    if (mouse->button()==Qt::BackButton) { emit backRequested(); return true; }
    if (mouse->button()==Qt::ForwardButton) { emit forwardRequested(); return true; }
    if (mouse->button()==Qt::MiddleButton) for (auto *list : {computers,connections})
      if (watched==list->viewport()) {
        if (auto *item=list->itemAt(mouse->position().toPoint())) emit locationRequested(item->data(EntryRole).value<NetworkEntry>().url,true);
        return true;
      }
  }
  if (event->type()==QEvent::MouseButtonPress || event->type()==QEvent::Wheel || event->type()==QEvent::KeyPress) pendingPlace.clear();
  return QWidget::eventFilter(watched,event);
}
