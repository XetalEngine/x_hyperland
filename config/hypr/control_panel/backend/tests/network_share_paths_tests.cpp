#include "network_share_paths.h"
#include <QtTest>

class NetworkSharePathsTests : public QObject {
    Q_OBJECT
private slots:
    void homeAndParentAreShareable() {
        QVERIFY(!NetworkSharePaths::protectedShare("/home"));
        QVERIFY(!NetworkSharePaths::protectedShare(QDir::homePath()));
        QVERIFY(!NetworkSharePaths::protectedShare("~"));
        QVERIFY(!NetworkSharePaths::protectedShare("/home/another-user"));
    }
    void shorthandResolvesToTheChosenDirectory() {
        QCOMPARE(NetworkSharePaths::expanded("~", "/home/example"), QString("/home/example"));
        QCOMPARE(NetworkSharePaths::expanded(" ~/Documents/../Pictures ", "/home/example"), QString("/home/example/Pictures"));
        QCOMPARE(NetworkSharePaths::expanded("~/home", "/home/example"), QString("/home/example/home"));
        QCOMPARE(NetworkSharePaths::expanded("/home"), QString("/home"));
        QVERIFY(NetworkSharePaths::expanded("").isEmpty());
        QVERIFY(NetworkSharePaths::expanded("home").isEmpty());
        QVERIFY(NetworkSharePaths::expanded("/home/example\n   guest ok = yes").isEmpty());
        QVERIFY(NetworkSharePaths::expanded("/home/example\rnew").isEmpty());
    }
    void systemRootsAndCredentialDirectoriesStayProtected() {
        for (const auto &path : {"/", "/etc", "/root", "/boot", "/usr", "/bin", "/proc", "/sys", "/dev"})
            QVERIFY2(NetworkSharePaths::protectedShare(path), path);
        for (const auto &path : {"~/.ssh", "~/.gnupg", "~/.config", "~/.local/share/keyrings"})
            QVERIFY2(NetworkSharePaths::protectedShare(path), path);
    }
    void aliasesKeepTheSameProtection() {
        QTemporaryDir temporary;
        QVERIFY(temporary.isValid());
        const auto alias = temporary.filePath("system-link");
        QVERIFY(QFile::link("/etc", alias));
        QVERIFY(NetworkSharePaths::protectedShare(alias));
        const auto homeAlias = temporary.filePath("home-link");
        QVERIFY(QFile::link(QDir::homePath(), homeAlias));
        QVERIFY(!NetworkSharePaths::protectedShare(homeAlias));
    }
};
QTEST_GUILESS_MAIN(NetworkSharePathsTests)
#include "network_share_paths_tests.moc"
