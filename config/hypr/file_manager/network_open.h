#pragma once

#include <KJob>
#include <QHash>
#include <QPointer>
#include <QSettings>
#include <QTemporaryDir>
#include <QUrl>
#include <memory>
#include <vector>

class QWidget;
namespace KIO { class FileCopyJob; }

namespace Fusion {
struct NetworkOpenOptions {
  static constexpr auto folderKey = "network/openFolder";
  static constexpr auto thresholdKey = "network/openThresholdMB";
  QString folder;
  int thresholdMB = 10;

  static NetworkOpenOptions read(const QSettings &settings);
  static bool isNetworkFile(const QUrl &url);
  bool needsCopy(const QUrl &url, qint64 size, bool acceptsUrls) const;
};

// The caller keeps this job until the chosen app has accepted its files.
class NetworkOpenJob : public KJob {
public:
  NetworkOpenJob(const QList<QUrl> &urls, const QHash<QUrl, qint64> &sizes,
                 const NetworkOpenOptions &options, bool acceptsUrls, QWidget *window, QObject *parent);
  void start() override;
  const QList<QUrl> &urls() const { return files; }
  void finishOpening(bool launched);
protected:
  bool doKill() override;
private:
  QList<QUrl> files;
  QHash<QUrl, qint64> sizes;
  NetworkOpenOptions options;
  bool acceptsUrls;
  QPointer<QWidget> window;
  QPointer<KIO::FileCopyJob> copy;
  std::vector<std::unique_ptr<QTemporaryDir>> temporaryFiles;
  qsizetype index = 0;
  void next();
  void fail(int code, const QString &message);
};
}
