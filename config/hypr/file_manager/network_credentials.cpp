#include "../language/translation.hpp"
#include "network_credentials.h"
#include "network_computers.h"
#include "core.h"
#include <KWallet>
#include <QtDBus>
#include <QHostAddress>
#include <algorithm>
#include <memory>

namespace {
QString field(const QString &name,int number) { return number==1 ? name : name+"-"+QString::number(number); }
QList<int> loginNumbers(const QMap<QString,QString> &map) {
  QList<int> numbers;
  static const QRegularExpression pattern("^login(?:-([2-9][0-9]*|1[0-9]+))?$");
  for (auto it=map.cbegin();it!=map.cend();++it) {
    const auto match=pattern.match(it.key()); if (!match.hasMatch()) continue;
    const auto number=match.captured(1).isEmpty() ? 1 : match.captured(1).toInt();
    if (number>0 && map.contains(field("password",number))) numbers.append(number);
  }
  std::sort(numbers.begin(),numbers.end()); return numbers;
}
class WalletAccess : public NetworkCredentialWallet {
public:
  explicit WalletAccess(KWallet::Wallet *wallet) : wallet(wallet) {}
  QStringList keys() override { return wallet->entryList(); }
  bool read(const QString &key,QMap<QString,QString> &map) override { return wallet->readMap(key,map)==0; }
  bool write(const QString &key,const QMap<QString,QString> &map) override { return wallet->writeMap(key,map)==0; }
  bool remove(const QString &key) override { return wallet->removeEntry(key)==0; }
private:
  KWallet::Wallet *wallet;
};
}

std::optional<NetworkCredential> NetworkCredentialData::address(const QString &key) {
  // KIO's password folder keys are scheme-[url-user@]host:port[-realm].
  // An unspecified port is -1. Read only file-sharing protocols, never web,
  // browser, wireless, RDP or other applications' wallet entries.
  static const QRegularExpression pattern("^(smb|sftp|fish|ftp|ftps|nfs|afp|dav|davs|webdav|webdavs)-(.+?):(-1|[0-9]{1,5})(?:-(.*))?$");
  const auto match=pattern.match(key); if (!match.hasMatch()) return {};
  QString host=match.captured(2); host=host.mid(host.lastIndexOf('@')+1);
  QUrl check; check.setScheme(match.captured(1)); check.setHost(host);
  if (!check.isValid() || check.host().isEmpty() || match.captured(3).toInt()>65535) return {};
  return NetworkCredential{key,match.captured(1),check.host(),match.captured(4),{}};
}
QList<NetworkCredential> NetworkCredentialData::list(NetworkCredentialWallet &wallet,QString &error) {
  QList<NetworkCredential> result; error.clear();
  for (const auto &key : wallet.keys()) {
    auto entry=address(key); if (!entry) continue;
    QMap<QString,QString> map;
    if (!wallet.read(key,map)) { error="Some saved network logins could not be read. Try Refresh."; continue; }
    QSet<QString> seen;
    for (const auto number : loginNumbers(map)) {
      const auto username=map.value(field("login",number));
      if (seen.contains(username)) continue;
      seen.insert(username); entry->username=username; result.append(*entry);
    }
  }
  std::sort(result.begin(),result.end(),[](const auto &a,const auto &b) {
    return QStringList{a.host,a.realm,a.username}<QStringList{b.host,b.realm,b.username};
  });
  return result;
}
bool NetworkCredentialData::forget(NetworkCredentialWallet &wallet,const NetworkCredential &entry,QString &error) {
  const auto parsed=address(entry.key);
  if (!parsed || parsed->host!=entry.host || parsed->protocol!=entry.protocol) {
    error="This is not a saved network login."; return false;
  }
  QMap<QString,QString> current;
  // Re-read immediately before editing so other saved usernames survive.
  if (!wallet.read(entry.key,current)) { error="Could not read this login. Refresh the list and try again."; return false; }
  const auto numbers=loginNumbers(current); auto updated=current;
  bool found=false; int next=1;
  for (const auto number : numbers) { updated.remove(field("login",number)); updated.remove(field("password",number)); }
  for (const auto number : numbers) {
    const auto username=current.value(field("login",number));
    if (username==entry.username) { found=true; continue; }
    updated.insert(field("login",next),username);
    updated.insert(field("password",next),current.value(field("password",number))); ++next;
  }
  if (!found) return true;
  const bool saved=next==1 ? wallet.remove(entry.key) : wallet.write(entry.key,updated);
  if (!saved) error="Could not remove the saved login. It may still be stored in your wallet.";
  return saved;
}
QStringList NetworkCredentialData::hosts(const QString &host,const QString &protocol) {
  QStringList result{host};
  if (protocol=="smb") {
    auto stable=host;
    if (stable.endsWith(".kio-discovery-wsd",Qt::CaseInsensitive)) stable.chop(18);
    QHostAddress ip;
    if (ip.setAddress(stable)) return result;
    result << stable << stable+".kio-discovery-wsd";
    if (stable.endsWith(".local",Qt::CaseInsensitive)) result << stable.chopped(6);
    else if (!stable.contains('.')) result << stable+".local";
  }
  result.removeDuplicates(); return result;
}

NetworkCredentialStore::~NetworkCredentialStore() { delete wallet; }
void NetworkCredentialStore::load(WId parent) {
  if (wallet && wallet->isOpen()) { read(); return; }
  delete wallet; wallet=nullptr;
  if (!KWallet::Wallet::isEnabled()) { emit loaded({},"Password saving is disabled. You can still forget a temporary session login."); return; }
  const auto name=KWallet::Wallet::NetworkWallet();
  if (!KWallet::Wallet::walletList().contains(name)) { emit loaded({},{}); return; }
  wallet=KWallet::Wallet::openWallet(name,parent,KWallet::Wallet::Asynchronous);
  if (!wallet) { emit loaded({},"Could not open your network password wallet."); return; }
  connect(wallet,&KWallet::Wallet::walletOpened,this,[this](bool opened) {
    if (opened) read(); else emit loaded({},"The wallet was not unlocked. Use Refresh to try again.");
  });
  connect(wallet,&KWallet::Wallet::walletClosed,this,[this] {
    emit loaded({},"Your wallet is locked. Use Refresh to unlock it.");
  });
}
void NetworkCredentialStore::read() {
  if (!wallet || !wallet->isOpen()) { emit loaded({},"Your network password wallet is locked."); return; }
  const auto folder=KWallet::Wallet::PasswordFolder();
  if (!wallet->hasFolder(folder)) { emit loaded({},{}); return; }
  if (!wallet->setFolder(folder)) { emit loaded({},"Could not read your saved network logins."); return; }
  WalletAccess access(wallet); QString error; const auto entries=NetworkCredentialData::list(access,error);
  emit loaded(entries,error);
}
void NetworkCredentialStore::clearSession(const QString &host,const QString &protocol,const QString &username,
                                        std::function<void(bool)> done) {
  const auto bus=QDBusConnection::sessionBus();
  if (!bus.isConnected() || !bus.interface()) { done(false); return; }
  const auto registered=bus.interface()->isServiceRegistered("org.kde.kpasswdserver6");
  if (!registered.isValid()) { done(false); return; }
  if (!registered.value()) { done(true); return; }
  const auto names=NetworkCredentialData::hosts(host,protocol);
  struct Batch { int pending=0; bool ok=true; std::function<void(bool)> done; };
  auto batch=std::make_shared<Batch>(); batch->pending=names.size(); batch->done=std::move(done);
  for (const auto &name : names) {
    auto request=QDBusMessage::createMethodCall("org.kde.kpasswdserver6","/modules/kpasswdserver","org.kde.KPasswdServer","removeAuthInfo");
    request << name << protocol << username;
    auto *watcher=new QDBusPendingCallWatcher(bus.asyncCall(request,5000),this);
    connect(watcher,&QDBusPendingCallWatcher::finished,this,[batch](QDBusPendingCallWatcher *call) {
      batch->ok &= !call->isError(); call->deleteLater();
      if (--batch->pending==0) batch->done(batch->ok);
    });
  }
}
void NetworkCredentialStore::forget(const NetworkCredential &entry) {
  if (!wallet || !wallet->isOpen() || !wallet->setFolder(KWallet::Wallet::PasswordFolder())) {
    emit finished(false,"Unlock your network password wallet with Refresh first."); return;
  }
  WalletAccess access(wallet); QString error;
  if (!NetworkCredentialData::forget(access,entry,error)) { emit finished(false,error); return; }
  clearSession(entry.host,entry.protocol,entry.username,[this](bool ok) {
    emit finished(ok,ok ? "Saved login forgotten. Reconnect to enter new credentials."
                       : "The saved login was removed, but its temporary session login could not be cleared. Try Forget session login.");
  });
}
void NetworkCredentialStore::forgetSession(const QUrl &computer) {
  const auto key=computer.scheme()+"-"+computer.host()+":-1";
  if (!computer.isValid() || !NetworkCredentialData::address(key) || !computer.userInfo().isEmpty()) {
    emit finished(false,"Enter a computer name or a network address such as smb://COMPUTER/."); return;
  }
  clearSession(computer.host(),computer.scheme(),{},[this](bool ok) {
    emit finished(ok,ok ? "Temporary login forgotten. Saved wallet logins are listed above."
                       : "Could not clear the temporary login. Try again when the desktop password service is available.");
  });
}

NetworkCredentialsDialog::NetworkCredentialsDialog(NetworkComputers *known,QWidget *parent,NetworkCredentialStore *backend)
    : QDialog(parent),store(backend ? backend : new NetworkCredentialStore(this)),computers(known) {
  setObjectName("networkCredentials"); setWindowTitle(FusionI18n::text("Saved Credentials — Fusion Files")); resize(730,440);
  auto *layout=new QVBoxLayout(this); layout->setContentsMargins(18,18,18,18); layout->setSpacing(12);
  auto *intro=new QLabel(FusionI18n::text("Manage saved usernames and passwords for network folders. Passwords are never displayed."));
  intro->setWordWrap(true); layout->addWidget(intro);
  table=new QTreeWidget; table->setObjectName("savedNetworkCredentials");
  table->setHeaderLabels({FusionI18n::text("Computer"),FusionI18n::text("Share / service"),FusionI18n::text("Username")}); table->setRootIsDecorated(false);
  table->setSelectionMode(QAbstractItemView::SingleSelection); table->setAllColumnsShowFocus(true);
  table->header()->setSectionResizeMode(QHeaderView::ResizeToContents); table->header()->setStretchLastSection(true);
  layout->addWidget(table,1);
  status=new QLabel; status->setObjectName("credentialsStatus"); status->setTextFormat(Qt::PlainText); status->setWordWrap(true); layout->addWidget(status);
  auto *note=new QLabel(FusionI18n::text("An already-open connection may stay signed in until Fusion Files is restarted. These logins may also be used by other KDE file applications."));
  note->setWordWrap(true); layout->addWidget(note);
  auto *buttons=new QHBoxLayout;
  refresh=new QPushButton(FusionI18n::text("Refresh")); refresh->setObjectName("credentialsRefresh"); buttons->addWidget(refresh);
  forget=new QPushButton(FusionI18n::text("Forget selected")); forget->setObjectName("credentialsForget"); buttons->addWidget(forget);
  session=new QPushButton(FusionI18n::text("Forget session login…")); session->setObjectName("credentialsForgetSession"); buttons->addWidget(session); buttons->addStretch();
  auto *close=new QPushButton(FusionI18n::text("Close")); connect(close,&QPushButton::clicked,this,&QDialog::reject); buttons->addWidget(close); layout->addLayout(buttons);
  connect(refresh,&QPushButton::clicked,this,&NetworkCredentialsDialog::reload);
  connect(table,&QTreeWidget::itemSelectionChanged,this,[this] { forget->setEnabled(!busy && table->currentItem()); });
  connect(store,&NetworkCredentialStore::loaded,this,[this](const QList<NetworkCredential> &entries,const QString &error) {
    table->clear();
    for (const auto &entry : entries) {
      auto name=entry.host;
      if (name.endsWith(".kio-discovery-wsd",Qt::CaseInsensitive)) name.chop(18);
      auto *row=new QTreeWidgetItem(table,{name,entry.realm.isEmpty() ? entry.protocol.toUpper() : entry.protocol.toUpper()+" · "+entry.realm,
                                         entry.username.isEmpty() ? "(empty username)" : entry.username});
      row->setData(0,Qt::UserRole,QVariant::fromValue(entry)); row->setIcon(0,Fusion::icon("computer"));
    }
    status->setText(!error.isEmpty() ? error : !operationMessage.isEmpty() ? operationMessage : entries.isEmpty() ? "No saved network logins. A connection may still have a temporary session login."
                                                        : QString("%1 saved network login(s)").arg(entries.size()));
    operationMessage.clear();
    setBusy(false);
  });
  connect(store,&NetworkCredentialStore::finished,this,[this](bool,const QString &message) {
    operationMessage=message; setBusy(true); store->load(winId());
  });
  connect(forget,&QPushButton::clicked,this,[this] {
    if (!table->currentItem()) return;
    const auto entry=table->currentItem()->data(0,Qt::UserRole).value<NetworkCredential>(); setBusy(true); store->forget(entry);
  });
  connect(session,&QPushButton::clicked,this,[this] {
    QStringList names;
    for (const auto &entry : computers->entries())
      if (const auto saved=NetworkComputers::savedEntry(entry)) {
        names << NetworkComputers::connectionUrl(*saved).toString();
        if (names.last()!=saved->url.toString()) names << saved->url.toString();
      }
    names.removeDuplicates();
    bool ok=false; const auto value=QInputDialog::getItem(this,FusionI18n::text("Forget session login"),FusionI18n::text("Computer name or network address:"),names,0,true,&ok);
    if (!ok || value.trimmed().isEmpty()) return;
    const QUrl url(value.contains("://") ? value.trimmed() : "smb://"+value.trimmed()+"/");
    setBusy(true); store->forgetSession(url);
  });
  setBusy(true); QTimer::singleShot(0,this,&NetworkCredentialsDialog::reload);
}
void NetworkCredentialsDialog::setBusy(bool value) {
  busy=value; refresh->setEnabled(!busy); session->setEnabled(!busy); table->setEnabled(!busy);
  forget->setEnabled(!busy && table->currentItem());
}
void NetworkCredentialsDialog::reload() { setBusy(true); status->setText(FusionI18n::text("Opening your network password wallet…")); store->load(winId()); }
