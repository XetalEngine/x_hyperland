#pragma once
#include "browser.h"
#include <QEventLoopLocker>
#include <memory>
namespace Fusion { class Appearance; }
class KJob;

class FilesWindow : public QMainWindow {
  Q_OBJECT
public:
  explicit FilesWindow(const QUrl &initial = Fusion::computerUrl(),
                       bool scanDrives = true,
                       const QString &settingsPath = {},
                       const QString &geometryKey = {},
                       Fusion::Appearance *sharedAppearance = nullptr);
  ~FilesWindow() override;
  Browser *browser() const;
  void openLocation(const QUrl &url, bool newTab = false);
  void reveal(const QUrl &url);
  void runAction(const QString &id);
  void setVisible(bool visible) override;
  Fusion::Preferences preferences;
  Drives *drives;
signals:
  void operationFinished(int error);

protected:
  void showEvent(QShowEvent *) override;
  void resizeEvent(QResizeEvent *) override;
  void closeEvent(QCloseEvent *) override;
  bool eventFilter(QObject *, QEvent *) override;
  virtual void openItem(const KFileItem &item, bool newTab = false);
  void preparePicker();

private:
  QString geometryKey, splitterKey;
  struct Pane;
  Pane *primary = nullptr, *secondary = nullptr, *active = nullptr;
  QSplitter *paneDivider = nullptr;
  QByteArray singlePaneState;
  QPointer<Browser> splitSource, splitCopy;
  QList<QVariantMap> closedTabs;
  QAction *reopenTabAction;
  QToolBar *windowToolbar;
  QAction *brandSeparator, *brandAction, *windowSpacer, *splitAction, *optionsAction;
  QAction *hiddenAction, *undoAction;
  QAction *windowControlsAction, *windowControlsSeparator;
  QPointer<Fusion::Appearance> appearance;
  NetworkComputers *networkComputers = nullptr;
  bool showWhenStyled = false, firstShow = true;
  std::unique_ptr<QEventLoopLocker> pendingShowLock;
  QJsonArray themeChoices;
  QHash<QString, QAction *> shortcuts;
  Pane *createPane();
  void createPaneTools(Pane *pane);
  void placePaneTools(Pane *pane);
  void layoutPaneTools(Pane *pane);
  Pane *paneFor(const QWidget *widget) const;
  void activatePane(Pane *pane);
  void focusPane(Pane *pane);
  void setSplitView(bool enabled);
  void createSecondPane();
  void finishSplit(Pane *keep, Browser *discard);
  void applySplitPreferences();
  void layoutPane(Pane *pane);
  Browser *addTab(Pane *pane, const QUrl &url, const QVariantMap &session = {});
  void attachTab(Pane *pane, Browser *tab);
  void closeTab(Pane *pane, int index);
  void tabMenu(Pane *pane, const QPoint &point);
  void moveTabToOtherPane(Pane *source, Browser *tab);
  void rebuildPlaces();
  void rebuildPlaces(Pane *pane);
  void refreshGoogleDrivePlace();
  void refreshGoogleDrivePlace(Pane *pane);
  void openGoogleDrive(bool newTab = false);
  void pin(const QUrl &url);
  void placeMenu(const QPoint &point);
  void fileMenu(const QPoint &point);
  void computerMenu(const QPoint &point);
  void addVolumeActions(QMenu *menu, const Volume &volume);
  void volumeAction(const Volume &volume, const QString &id);
  void addArchiveActions(QMenu *menu, const KFileItemList &items, bool compress,
                     bool extract, const std::function<bool()> &guard = {});
  void configure();
  void updateWindowControls();
  void populateThemeChoices(QComboBox *choice);
  void updateCurrent(Pane *pane);
  void updateWindowActions();
  void updatePreview(Pane *pane);
  void openAssociated(const KFileItemList &items);
  void chooseApplication(const KFileItemList &items);
  void execute(const QUrl &url);
  void track(KJob *job);
  void reloadTheme();
  void archive(bool extract);
  void customAction(const QVariantMap &entry);
  void showShortcuts();
  void message(const QString &text);
  void bind(const QString &id, const QString &key);
};
