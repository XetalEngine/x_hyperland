#include "iso_burner_page.h"
#include <QtTest>
#include <QtWidgets>

class IsoBurnerTests : public QObject {
  Q_OBJECT
  static QProgressBar *meter(IsoBurnerPage &page, const QString &name) {
    for (auto *bar : page.findChildren<QProgressBar *>())
      if (bar->accessibleName() == name) return bar;
    return nullptr;
  }
private slots:
  void measuredSteps_data() {
    QTest::addColumn<bool>("success");
    QTest::newRow("verified") << true;
    QTest::newRow("checksum mismatch") << false;
  }
  void measuredSteps() {
    QFETCH(bool, success);
    QTemporaryDir fixture;
    QVERIFY(QDir().mkpath(fixture.filePath("control_panel")));
    QFile helper(fixture.filePath("control_panel/iso_burner.py"));
    QVERIFY(helper.open(QIODevice::WriteOnly));
    helper.write(R"PY(import json, pathlib, sys, time
root = pathlib.Path(__file__).resolve().parents[1]
def send(**data): print(json.dumps(data), flush=True)
def wait(name):
    for _ in range(500):
        if (root / name).exists(): return
        time.sleep(.02)
    raise RuntimeError("test gate timeout")
request = json.loads(sys.stdin.readline())
if sys.argv[1] == 'list':
    send(ok=True, image=dict(bytes=4000, hybrid=True, source_token='image'),
         targets=[dict(path='fixture-usb', model='Test USB', size=800000, modes=['usb'], token='disk')])
else:
    write, sync, verify = 'Writing the image…', 'Synchronizing the destination…', 'Verifying the written data…'
    extract, convert, split = 'Extracting files', 'Converting the Windows image', 'Splitting the Windows image'
    send(plan=[extract, split, write, sync, verify])
    for name in (extract, convert, split):
        send(step=name, state='running')
        send(step=name, state='complete', done=100, total=100, unit='percent')
    for index in range(40): send(log=f'Copying file {index}')
    send(step=write, state='running')
    send(step=write, done=1000, total=4000, unit='bytes')
    print('fixture recorder output', file=sys.stderr, flush=True)
    wait('finish-write')
    send(step=write, state='complete', done=4000, total=4000, unit='bytes')
    send(step=sync, state='running')
    wait('finish-sync')
    send(step=sync, state='complete')
    send(step=verify, state='running')
    send(step=verify, done=2000, total=4000, unit='bytes')
    wait('finish-verify')
    if (root/'fail').exists():
        send(ok=False, error='Verification failed. The written data differs from the source.')
        sys.exit(1)
    send(step=verify, state='complete', done=4000, total=4000, unit='bytes')
    send(ok=True, stage='Write verified. The installer is ready.')
)PY");
    helper.close();
    auto release = [&](const QString &gate) {
      QFile file(fixture.filePath(gate));
      return file.open(QIODevice::WriteOnly);
    };
    if (!success) QVERIFY(release("fail"));
    IsoBurnerPage page(fixture.path());
    page.resize(1100, 780);
    page.show();
    page.selectImage(fixture.filePath("test.iso"));
    auto *destination = page.findChild<QComboBox *>("isoDestination");
    auto *burn = page.findChild<QPushButton *>("isoWrite");
    auto *log = page.findChild<QPlainTextEdit *>("isoOperationLog");
    QTRY_COMPARE(destination->count(), 2);
    destination->setCurrentIndex(1);
    QTRY_VERIFY(burn->isEnabled());
    QTimer::singleShot(0, &page, [&] {
      auto *box = qobject_cast<QMessageBox *>(QApplication::activeModalWidget());
      QVERIFY(box);
      for (auto *button : box->buttons()) {
        if (box->buttonRole(button) == QMessageBox::DestructiveRole) { button->click(); return; }
      }
      box->reject();
      QFAIL("Missing write confirmation");
    });
    burn->click();
    QTRY_VERIFY(log->toPlainText().contains("fixture recorder output"));
    auto *convert = meter(page, "Converting the Windows image");
    auto *split = meter(page, "Splitting the Windows image");
    QVERIFY(convert && split);
    QCOMPARE(convert->value(), 100);
    QVERIFY(convert->mapTo(&page, QPoint()).y() < split->mapTo(&page, QPoint()).y());
    for (auto *label : page.findChildren<QLabel *>()) {
      if (label->buddy() == convert)
        QVERIFY(label->width() >= label->fontMetrics().horizontalAdvance(label->text()));
    }
    auto *writing = meter(page, "Writing the image…");
    auto *sync = meter(page, "Synchronizing the destination…");
    auto *verify = meter(page, "Verifying the written data…");
    QVERIFY(writing && sync && verify);
    QCOMPARE(writing->value(), 25);
    QCOMPARE(verify->value(), 0);
    auto *scroll = log->verticalScrollBar();
    QTRY_VERIFY(scroll->maximum() > 0);
    QTRY_COMPARE(scroll->value(), scroll->maximum());
    scroll->setValue(0);
    QVERIFY(release("finish-write"));
    QTRY_VERIFY(sync->accessibleDescription().contains("Working"));
    QCOMPARE(writing->value(), 100);
    QCOMPARE(sync->value(), 0);
    QVERIFY(release("finish-sync"));
    QTRY_COMPARE(verify->value(), 50);
    QCOMPARE(sync->value(), 100);
    QCOMPARE(scroll->value(), 0);
    QVERIFY(!log->toPlainText().contains("Write verified."));
    QVERIFY(release("finish-verify"));
    QTRY_VERIFY(log->toPlainText().contains(success ? "Write verified." : "Verification failed."));
    QCOMPARE(verify->value(), success ? 100 : 50);
    QVERIFY(verify->isVisible());
    QVERIFY(log->toPlainText().contains("fixture recorder output"));
    if (!success) QVERIFY(verify->accessibleDescription().contains("Failed"));
  }
};

QTEST_MAIN(IsoBurnerTests)
#include "iso_burner_tests.moc"
