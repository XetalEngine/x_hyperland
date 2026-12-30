#include "window.h"
#include "appearance.h"
#include <QtTest>
#include <QEventLoopLocker>
#include <memory>

class FirstFrameTests : public QObject {
  Q_OBJECT
  QTemporaryDir profile;
  void renderer(const QByteArray &code) {
    QFile file(profile.path()+"/file_manager/appearance.py");
    QVERIFY(file.open(QIODevice::WriteOnly));
    QCOMPARE(file.write(code), code.size());
  }
private slots:
  void initTestCase() {
    QVERIFY(profile.isValid());
    QDir().mkpath(profile.path()+"/file_manager");
    qputenv("XETAL_FILES_ROOT", profile.path().toUtf8());
    qputenv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/nonexistent-fusion-test-bus");
    qApp->setQuitOnLastWindowClosed(false);
  }
  void init() {
    qApp->setStyleSheet({});
    renderer("import json,time\ntime.sleep(.2)\nprint(json.dumps({'stylesheet': 'QToolButton { padding: 12px; }', 'colors': {}}))\n");
  }
  void firstVisibleToolbarAlreadyHasFinalMetrics() {
    FilesWindow window(Fusion::computerUrl(), false, profile.path()+"/first.ini");
    window.setAttribute(Qt::WA_DeleteOnClose, false);
    auto *appearance = window.findChild<Fusion::Appearance *>();
    auto *toolbar = window.findChild<QToolBar *>();
    QVERIFY(appearance); QVERIFY(toolbar);
    window.show();
    QVERIFY(!window.isVisible());
    QTRY_VERIFY(window.isVisible());
    QVERIFY(appearance->isInitialized());
    QVERIFY(qApp->styleSheet().contains("padding: 12px"));
    const auto height = toolbar->height();
    QVERIFY(height >= 40);
    QTest::qWait(300);
    QCOMPARE(toolbar->height(), height);
  }
  void hidingBeforeThemeCompletesCancelsThePendingShow() {
    FilesWindow window(Fusion::computerUrl(), false, profile.path()+"/hide.ini");
    window.show(); window.hide();
    QTRY_VERIFY(window.findChild<Fusion::Appearance *>()->isInitialized());
    QVERIFY(!window.isVisible());
    window.show(); QVERIFY(window.isVisible());
    window.setAttribute(Qt::WA_DeleteOnClose, false);
  }
  void anotherCachedWindowCanShowImmediatelyAndReceivesThemeChanges() {
    const auto settings = profile.path()+"/shared.ini";
    renderer("print('{\"design\":\"first\",\"stylesheet\":\"QToolButton { padding: 8px; }\"}')\n");
    Fusion::Appearance appearance(settings);
    FilesWindow first(Fusion::computerUrl(), false, settings, {}, &appearance);
    first.show();
    QTRY_VERIFY(first.isVisible());
    QCOMPARE(first.property("fusionTheme").toString(), QString("first"));

    FilesWindow second(QUrl::fromLocalFile(profile.path()), false, settings, {}, &appearance);
    second.show();
    QVERIFY(second.isVisible());
    QCOMPARE(second.property("fusionTheme"), first.property("fusionTheme"));
    QVERIFY(!second.findChild<Fusion::Appearance *>());

    renderer("print('{\"design\":\"next\",\"stylesheet\":\"QToolButton { padding: 12px; }\"}')\n");
    appearance.reload();
    QTRY_COMPARE(first.property("fusionTheme").toString(), QString("next"));
    QCOMPARE(second.property("fusionTheme"), first.property("fusionTheme"));
  }
  void rendererFailureStillAllowsAccessToFiles() {
    renderer("raise SystemExit(1)\n");
    FilesWindow window(Fusion::computerUrl(), false, profile.path()+"/failure.ini");
    window.setAttribute(Qt::WA_DeleteOnClose, false); window.show();
    QTRY_VERIFY(window.isVisible());
  }
  void pendingFirstShowSurvivesFinishingJobs_data() {
    QTest::addColumn<bool>("failedTheme");
    QTest::addColumn<bool>("cancelShow");
    QTest::newRow("slow-theme") << false << false;
    QTest::newRow("failed-theme") << true << false;
    QTest::newRow("cancelled-show") << false << true;
  }
  void pendingFirstShowSurvivesFinishingJobs() {
    QFETCH(bool, failedTheme);
    QFETCH(bool, cancelShow);
    if (failedTheme) renderer("import time\ntime.sleep(.2)\nraise SystemExit(1)\n");
    FilesWindow window(Fusion::computerUrl(), false, profile.path()+"/lifetime.ini");
    window.setAttribute(Qt::WA_DeleteOnClose, false);
    qApp->setQuitOnLastWindowClosed(true);
    qApp->setQuitLockEnabled(true);
    const auto restore = qScopeGuard([] { qApp->setQuitOnLastWindowClosed(false); });
    // Directory jobs release their application quit locks before a slow theme
    // finishes. Exercise app.exec(), which qWait-only tests cannot cover.
    auto directoryJob = std::make_unique<QEventLoopLocker>();
    QTimer jobFinished, observer, deadline, cancellation;
    jobFinished.setSingleShot(true);
    connect(&jobFinished, &QTimer::timeout, this, [&] { directoryJob.reset(); });
    bool shown = false, cancelled = false, timedOut = false;
    connect(&observer, &QTimer::timeout, this, [&] {
      if (!window.isVisible()) return;
      shown = true;
      observer.stop();
      window.close();
    });
    cancellation.setSingleShot(true);
    connect(&cancellation, &QTimer::timeout, this, [&] { cancelled = true; window.hide(); });
    deadline.setSingleShot(true);
    connect(&deadline, &QTimer::timeout, this, [&] { timedOut = true; qApp->quit(); });
    window.show();
    jobFinished.start(20);
    observer.start(10);
    if (cancelShow) cancellation.start(60);
    deadline.start(2000);
    QCOMPARE(qApp->exec(), 0);
    QVERIFY2(!timedOut, "Closing/cancelling the window must still release the application.");
    QVERIFY2(cancelShow ? cancelled && !shown : shown,
             "The application exited before completing the requested first show.");
  }
};
QTEST_MAIN(FirstFrameTests)
#include "first_frame_tests.moc"
