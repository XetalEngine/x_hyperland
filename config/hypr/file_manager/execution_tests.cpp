#include "core.h"
#include <QtTest>

class ExecutionTests : public QObject {
  Q_OBJECT
private slots:
  void localFileActions() {
    QTemporaryDir temp;
    QVERIFY(temp.isValid());
    for (const auto &suffix : {"AppImage", "APPIMAGE", "sh", "run", "deb", "txt"}) {
      const auto path = temp.path()+"/quotes ' $(literal); file."+suffix;
      QFile file(path); QVERIFY(file.open(QIODevice::WriteOnly)); file.write("fixture\n"); file.close();
      QVERIFY(QFile::setPermissions(path, QFile::ReadOwner|QFile::WriteOwner));
      const auto url = QUrl::fromLocalFile(path);
      const auto kind = Fusion::executionKind(url);
      if (QString(suffix) == "txt") { QVERIFY(kind.isEmpty()); QVERIFY(Fusion::executionCommand(url).isEmpty()); continue; }
      QVERIFY(!kind.isEmpty());
      QCOMPARE(Fusion::executionCommand(url), QStringList({"/usr/bin/python3", Fusion::root()+"/file_manager/execute.py", "--", path}));
      QCOMPARE(Fusion::executeOnOpen(url), kind == "appimage" || kind == "deb");
      QCOMPARE(!Fusion::executionOpenHint(url).isEmpty(), QString(suffix) == "run");
      auto entries = Fusion::menuDefaults();
      auto first = entries.takeFirst(); first["enabled"] = false; entries.append(first);
      const auto menu = Fusion::executionMenu(entries, {url});
      QCOMPARE(menu.first()["id"].toString(), QString("execute"));
      QCOMPARE(menu.first()["name"].toString(), kind == "deb" ? QString("Install .deb…") : QString("Execute"));
      QVERIFY(menu.first()["enabled"].toBool());
      QVERIFY(QFile::setPermissions(path, QFile::ReadOwner|QFile::WriteOwner|QFile::ExeOwner));
      QVERIFY(Fusion::executeOnOpen(url));
      QVERIFY(Fusion::executionOpenHint(url).isEmpty());
    }
  }
  void remoteAndDirectoryNeverExecute() {
    QTemporaryDir temp;
    const auto directory = temp.path()+"/folder.AppImage"; QVERIFY(QDir().mkdir(directory));
    for (const auto &url : {QUrl::fromLocalFile(directory), QUrl("sftp://host/app.AppImage"), QUrl("trash:/app.sh"), QUrl("admin:/opt/app.run")}) {
      QVERIFY(Fusion::executionKind(url).isEmpty());
      QVERIFY(Fusion::executionCommand(url).isEmpty());
      QVERIFY(!Fusion::executeOnOpen(url));
      QVERIFY(Fusion::executionOpenHint(url).isEmpty());
    }
  }
  void extensionlessAppImageRecognizedByHeader() {
    QTemporaryDir temp; const auto path = temp.path()+"/download";
    QFile file(path); QVERIFY(file.open(QIODevice::WriteOnly));
    file.write(QByteArray::fromHex("7f454c4602010100414902")); file.close();
    QCOMPARE(Fusion::executionKind(QUrl::fromLocalFile(path)), QString("appimage"));
    QVERIFY(Fusion::executeOnOpen(QUrl::fromLocalFile(path)));
  }
  void executableShortcutsUseTheOriginalPathAndDirectory() {
    QTemporaryDir temp;
    const auto project = temp.filePath("Project files"), desktop = temp.filePath("Desktop");
    QVERIFY(QDir().mkdir(project)); QVERIFY(QDir().mkdir(desktop));
    auto script = project + "/original.run";
    QFile file(script); QVERIFY(file.open(QIODevice::WriteOnly));
    file.write("#!/bin/sh\nexit 0\n"); file.close();
    const auto link = desktop + "/Start project";
    QVERIFY(QFile::link(script, link));
    const auto url = QUrl::fromLocalFile(link);
    QCOMPARE(Fusion::executionKind(url), "script");
    QVERIFY(!Fusion::executionOpenHint(url).isEmpty());
    QVERIFY(QFile::setPermissions(script, QFile::ReadOwner|QFile::WriteOwner|QFile::ExeOwner));
    QVERIFY(Fusion::executeOnOpen(url));
    QString working;
    QCOMPARE(Fusion::executionCommand(url, &working),
             QStringList({"/usr/bin/python3", Fusion::root()+"/file_manager/execute.py", "--", link}));
    QCOMPARE(working, project);

    const auto tool = project + "/tool", toolLink = desktop + "/Run tool";
    QVERIFY(QFile::copy(QStandardPaths::findExecutable("true"), tool));
    QVERIFY(QFile::link(tool, toolLink));
    QCOMPARE(Fusion::executionCommand(QUrl::fromLocalFile(toolLink), &working), QStringList({tool}));
    QCOMPARE(working, project);
    const auto interpreter = project + "/check.py", pythonLink = desktop + "/Run check";
    file.setFileName(interpreter); QVERIFY(file.open(QIODevice::WriteOnly));
    file.write("#!/usr/bin/env python3\n"); file.close();
    QVERIFY(QFile::setPermissions(interpreter, QFile::ReadOwner|QFile::ExeOwner));
    QVERIFY(QFile::link(interpreter, pythonLink));
    QCOMPARE(Fusion::executionCommand(QUrl::fromLocalFile(pythonLink), &working),
             QStringList({"kitty", "--hold", "--directory", project, "-e", "/usr/bin/env", "python3", interpreter}));
    QCOMPARE(working, project);
    QVERIFY(QFile::remove(script));
    QVERIFY(Fusion::executionCommand(url).isEmpty());
    QVERIFY(!Fusion::executeOnOpen(url));
  }
};
QTEST_MAIN(ExecutionTests)
#include "execution_tests.moc"
