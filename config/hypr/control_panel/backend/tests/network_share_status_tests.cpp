#include "network_share_status.h"
#include "network_share_config.h"
#include <QProcess>
#include <QProcessEnvironment>
#include <QtTest>

class NetworkShareStatusTests : public QObject {
    Q_OBJECT
    const QString prefix="SMBD=1\nSMBSTATE=active\nSMBENABLED=enabled\nIP=192.0.2.73\nCONFIG_BEGIN\n";
    static void validator(QProcess &process, const QString &directory, bool accepted) {
        QFile executable(directory+"/testparm");
        if (!executable.open(QIODevice::WriteOnly)) qFatal("Could not create the test validator");
        executable.write(accepted ? "#!/bin/sh\ntest \"$1\" = -s && test -f \"$2\"\n" : "#!/bin/sh\nexit 1\n");
        executable.close();executable.setPermissions(QFile::ReadOwner|QFile::WriteOwner|QFile::ExeOwner);
        auto environment=QProcessEnvironment::systemEnvironment();
        environment.insert("PATH",directory+":/usr/bin:/bin");process.setProcessEnvironment(environment);
    }
private slots:
    void newConfigurationsAreReadableDespitePrivateUmask() {
        QTemporaryDir temporary; QVERIFY(temporary.isValid());
        const auto path=temporary.filePath("Samba ' settings/smb.conf");
        QProcess process;
        process.start("/bin/bash",{"-c", "set -e; umask 077;\n"+SambaConfig::createIfMissing(path)});
        QVERIFY(process.waitForFinished(5000)); QCOMPARE(process.exitCode(),0);
        const auto permissions=QFileInfo(path).permissions();
        QVERIFY(permissions & QFile::ReadGroup); QVERIFY(permissions & QFile::ReadOther);
        QVERIFY(!(permissions & QFile::WriteGroup)); QVERIFY(!(permissions & QFile::WriteOther));
        QVERIFY(!SambaConfig::needsVisibilityRepair(path));
        QVERIFY(QFile::setPermissions(path,QFile::ReadOwner|QFile::WriteOwner));
        QFile original(path); QVERIFY(original.open(QIODevice::ReadOnly)); const auto content=original.readAll();original.close();
        process.start("/bin/bash",{"-c", "set -e;\n"+SambaConfig::createIfMissing(path,true)});
        QVERIFY(process.waitForFinished(5000)); QCOMPARE(process.exitCode(),0);
        QVERIFY(original.open(QIODevice::ReadOnly)); QCOMPARE(original.readAll(),content);
        QVERIFY(!(QFileInfo(path).permissions() & QFile::ReadOther));
    }
    void repairKeepsSharesAndPrivateCredentials() {
        QTemporaryDir temporary; QVERIFY(temporary.isValid());
        const auto path=temporary.filePath("smb.conf");
        const QByteArray contents="[global]\nsecurity = user\n[home]\npath = /home\n[alice]\npath = /home/alice\n";
        QFile config(path); QVERIFY(config.open(QIODevice::WriteOnly));config.write(contents);config.close();
        QVERIFY(config.setPermissions(QFile::ReadOwner|QFile::WriteOwner));
        const auto credentials=temporary.filePath("credentials");
        QFile secret(credentials); QVERIFY(secret.open(QIODevice::WriteOnly));secret.write("fixture\n");secret.close();
        QVERIFY(secret.setPermissions(QFile::ReadOwner|QFile::WriteOwner));
        QProcess process;validator(process,temporary.path(),true);
        process.start("/bin/bash",{"-c","set -e; umask 077;\n"+SambaConfig::repairPermissions(path)});
        QVERIFY(process.waitForFinished(5000)); QCOMPARE(process.exitCode(),0);
        QVERIFY(QFileInfo(path).permissions() & QFile::ReadOther);
        QVERIFY(!(QFileInfo(credentials).permissions() & QFile::ReadOther));
        QVERIFY(config.open(QIODevice::ReadOnly));QCOMPARE(config.readAll(),contents);config.close();
        const auto backups=QDir(temporary.path()).entryList({"smb.conf.bak.*"},QDir::Files);
        QCOMPARE(backups.size(),1);
        QFile backup(temporary.filePath(backups.first()));QVERIFY(backup.open(QIODevice::ReadOnly));QCOMPARE(backup.readAll(),contents);
        QVERIFY(!(backup.permissions() & QFile::ReadOther));
        QVERIFY(config.setPermissions({}));QVERIFY(SambaConfig::needsVisibilityRepair(path));
        QVERIFY(config.setPermissions(QFile::ReadOwner|QFile::WriteOwner));
    }
    void failedValidationDoesNotExposeConfiguration() {
        QTemporaryDir temporary; QVERIFY(temporary.isValid());
        const auto path=temporary.filePath("smb.conf");
        QFile config(path);QVERIFY(config.open(QIODevice::WriteOnly));config.write("[global]\nsecurity = invalid-fixture-value\n");config.close();
        QVERIFY(config.setPermissions(QFile::ReadOwner|QFile::WriteOwner));
        QProcess process;validator(process,temporary.path(),false);
        process.start("/bin/bash",{"-c","set -e;\n"+SambaConfig::repairPermissions(path)});
        QVERIFY(process.waitForFinished(5000));QVERIFY(process.exitCode()!=0);
        QVERIFY(!(QFileInfo(path).permissions() & QFile::ReadOther));
        QVERIFY(QDir(temporary.path()).entryList({"smb.conf.bak.*"},QDir::Files).isEmpty());
    }
    void homeSharesRemainVisibleWithDefaultValuesAndUnusualPaths() {
        const auto result=SambaStatus::parse(prefix+
            "# Global parameters\n[global]\n\tworkgroup = WORKGROUP\n\n[home]\n\tpath = /home\n"
            "\tvalid users = alice\n[alice]\n\tpath = /home/alice/Work | Files\n"
            "\tread only = No\n\tguest ok = Yes\nCONFIG_END=0\n", "Loaded services file OK.\n");
        QVERIFY(result.installed); QVERIFY(result.configurationRead); QVERIFY(result.error.isEmpty());
        QCOMPARE(result.shares.size(),2); QCOMPARE(result.shares[0].name,QString("home"));
        QCOMPARE(result.shares[0].path,QString("/home")); QVERIFY(!result.shares[0].writable);
        QVERIFY(!result.shares[0].guests); QCOMPARE(result.shares[0].users,QString("alice"));
        QCOMPARE(result.shares[1].path,QString("/home/alice/Work | Files"));
        QVERIFY(result.shares[1].writable); QVERIFY(result.shares[1].guests);
        QCOMPARE(result.state,QString("active")); QCOMPARE(result.enabled,QString("enabled"));
    }
    void inheritedSettingsAndPrintingSections() {
        const auto result=SambaStatus::parse(prefix+
            "[global]\nread only = No\nvalid users = family\n[home]\npath = /home\n"
            "[private]\npath = /srv/private\nread only = Yes\n[printers]\npath = /var/spool/samba\n"
            "[print$]\npath = /var/lib/samba/drivers\nCONFIG_END=0\n",{});
        QCOMPARE(result.shares.size(),2); QVERIFY(result.shares[0].writable);
        QVERIFY(!result.shares[1].writable); QCOMPARE(result.shares[1].users,QString("family"));
    }
    void configurationErrorsAreNotZeroShareSuccesses() {
        for (const auto &end : {QString("CONFIG_END=1\n"),QString()}) {
            const auto result=SambaStatus::parse(prefix+"[partial]\npath=/home\n"+end,"Permission denied");
            QVERIFY(result.installed); QVERIFY(!result.configurationRead); QVERIFY(result.shares.isEmpty());
            QCOMPARE(result.error,QString("Permission denied"));
        }
        const auto stopped=SambaStatus::parse("SMBD=1\nSMBSTATE=inactive\nSMBENABLED=disabled\nCONFIG_BEGIN\n[global]\nCONFIG_END=0\n",{});
        QVERIFY(stopped.configurationRead); QVERIFY(stopped.shares.isEmpty()); QCOMPARE(stopped.state,QString("inactive"));
        QVERIFY(!SambaStatus::parse("SMBD=0\n",{}).installed);
        QVERIFY(!SambaStatus::parse({}, {}, false).error.isEmpty());
    }
    void actualProbeReportsCommandsAndConfigurationFailures() {
        QTemporaryDir temporary; QVERIFY(temporary.isValid());
        auto script=[&](const QString &name,const QByteArray &body) {
            QFile file(temporary.filePath(name)); QVERIFY(file.open(QIODevice::WriteOnly));
            file.write("#!/bin/sh\n"+body); file.close();
            QVERIFY(file.setPermissions(QFile::ReadOwner|QFile::WriteOwner|QFile::ExeOwner));
        };
        script("smbd","exit 0\n");
        script("systemctl","case $1 in is-active) echo active;; is-enabled) echo enabled;; esac\n");
        script("ip","echo '2: eth0 inet 192.0.2.73/24 scope global'\n");
        script("testparm","echo '[home]'; echo 'path = /home'; echo '[alice]'; echo 'path = /home/alice'\n");
        auto run=[&] {
            QProcess process; auto env=QProcessEnvironment::systemEnvironment();
            env.insert("PATH",temporary.path()+":/usr/bin:/bin"); process.setProcessEnvironment(env);
            process.start("/bin/bash",{"-c",SambaStatus::probe()});
            const bool finished=process.waitForFinished(7000);
            return SambaStatus::parse(QString::fromUtf8(process.readAllStandardOutput()),QString::fromUtf8(process.readAllStandardError()),finished && process.exitCode()==0);
        };
        const auto working=run(); QVERIFY(working.configurationRead); QCOMPARE(working.shares.size(),2);
        QCOMPARE(working.address,QString("192.0.2.73"));
        script("testparm","echo 'Unable to read smb.conf: Permission denied' >&2; exit 1\n");
        const auto failed=run(); QVERIFY(failed.installed); QVERIFY(!failed.configurationRead);
        QVERIFY(failed.error.contains("Permission denied")); QVERIFY(failed.shares.isEmpty());
    }
};
QTEST_GUILESS_MAIN(NetworkShareStatusTests)
#include "network_share_status_tests.moc"
