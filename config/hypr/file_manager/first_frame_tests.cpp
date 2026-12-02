#include "window.h"
#include "appearance.h"
#include <QtTest>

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
  void rendererFailureStillAllowsAccessToFiles() {
    renderer("raise SystemExit(1)\n");
    FilesWindow window(Fusion::computerUrl(), false, profile.path()+"/failure.ini");
    window.setAttribute(Qt::WA_DeleteOnClose, false); window.show();
    QTRY_VERIFY(window.isVisible());
  }
};
QTEST_MAIN(FirstFrameTests)
#include "first_frame_tests.moc"
