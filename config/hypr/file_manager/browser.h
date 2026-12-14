#pragma once
#include "core.h"
#include "drives.h"
#include "drive_shelf.h"
#include "pathbar.h"
#include "search.h"
#include "network_view.h"
#include <KDirModel>
#include <KDirSortFilterProxyModel>
#include <KFileItem>
#include <QtWidgets>
class KJob;
class KFilePreviewGenerator;
namespace KIO { class Job; }
namespace Fusion { class DropTargetFeedback; }

class Browser : public QWidget {
  Q_OBJECT
public:
  Browser(Fusion::Preferences *preferences, Drives *drives,
          QWidget *parent = nullptr, NetworkDiscovery *networkDiscovery = nullptr, NetworkComputers *savedComputers = nullptr);
  ~Browser() override;
  PathBar *navigator;
  KDirModel *model;
  KDirSortFilterProxyModel *proxy;
  QListView *icons = nullptr;
  QTreeView *details = nullptr;
  QLineEdit *filter;
  NetworkView *network;
  SearchPane *search = nullptr;
  QLabel *notice;
  QStackedWidget *stack;
  int viewMode = 2;
  QPointer<QWidget> navigationRow;
  bool previewVisible = true, thumbnailsVisible = true;
  int previewWidth = 270;
  QUrl location() const;
  void navigate(const QUrl &url);
  void refresh();
  void refreshIcons();
  void refreshIconLabels();
  void setView(int mode);
  void setHidden(bool hidden);
  void setThumbnails(bool enabled);
  void setPickerFilter(const QJsonArray &patterns, bool directoriesOnly);
  void selectUrl(const QUrl &url);
  void saveView();
  void copyViewFrom(const Browser &source);
  void setPreview(bool visible, int width = -1);
  QVariantMap session();
  void restoreSession(const QVariantMap &saved);
  void editAddress();
  void beginSearch();
  void closeSearch();
  bool searchActive() const;
  KFileItemList selectedItems() const;
  QList<QUrl> selectedUrls() const;
  Volume selectedVolume() const;
  QAbstractItemView *view() const;
  void selectAll();
  void renameSelected();
signals:
  void locationChanged(const QUrl &url);
  void selectionChanged();
  void openRequested(const KFileItem &item, bool newTab);
  void contextRequested(const QPoint &position);
  void computerContextRequested(const QPoint &position);
  void jobStarted(KJob *job);
  void statusChanged(const QString &text);
  void hiddenFilesRequested();
  void viewSettingsChanged();
  void connectNetworkRequested();

protected:
  bool eventFilter(QObject *watched, QEvent *event) override;

private:
  Fusion::Preferences *preferences;
  Drives *drives;
  DriveShelf *computer;
  KFilePreviewGenerator *previews;
  Fusion::DropTargetFeedback *iconDrop = nullptr, *detailDrop = nullptr;
  QUrl pendingSelection;
  QUrl loadedUrl;
  QByteArray defaultColumns;
  bool applyingView = true, restoringPlace = false;
  quint64 placeGeneration = 0;
  QVariantMap pendingPlace;
  void rememberPlace();
  void restorePlace();
  QVariantMap savedView;
  QVariantMap viewState() const;
  void applyViewState(const QVariantMap &state);
  QWidget *folderMessage;
  QFrame *administratorBar;
  QScrollArea *searchViewport = nullptr;
  QLabel *folderHeading, *folderExplanation, *folderSymbol;
  QPushButton *folderAction;
  bool listingBusy = false, listingFailed = false, privateFolder = false;
  quint64 accessGeneration = 0;
  QString listingError;
  enum class FolderAction { None, ShowHidden, Unlock, Retry };
  FolderAction currentFolderAction = FolderAction::None;
  void updateFolderMessage();
  void handleListingError(KIO::Job *job);
  void load(const QUrl &url);
  void updateCards();
  void updateStatus();
  void columnMenu(const QPoint &position);
  KFileItem itemAt(QAbstractItemView *view, const QPoint &position) const;
  void renameItem(const QModelIndex &index, const QString &name);
};
