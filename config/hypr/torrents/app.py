#!/usr/bin/env python3
"""Open torrent files and magnet links in the session's transfer window."""
import json
from pathlib import Path
import signal
import sqlite3
import sys

from PyQt6.QtCore import QLockFile, QObject, QTimer, Qt, pyqtClassInfo, pyqtSlot
from PyQt6.QtDBus import QDBusConnection, QDBusMessage
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication, QMessageBox

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent/'theme')]
from language.fusion_language import tr
from theme import runtime


SERVICE = 'org.xetal.FusionTorrents'
OBJECT = '/org/xetal/FusionTorrents'


@pyqtClassInfo('D-Bus Interface', SERVICE)
class Requests(QObject):
    @pyqtSlot(str)
    def Open(self, payload):
        try:
            values = json.loads(payload)
        except ValueError:
            return
        if isinstance(values, list) and all(isinstance(v, str) for v in values):
            QTimer.singleShot(0, lambda: self.present(values))

    def present(self, inputs):
        window = self.window
        window.setWindowState(window.windowState() & ~Qt.WindowState.WindowMinimized)
        window.show()
        window.raise_()
        window.activateWindow()
        if inputs:
            window.offer(inputs)


def main():
    app = QApplication(sys.argv[:1])
    app.setApplicationName('xetal-torrents')
    app.setApplicationDisplayName(tr('Fusion Torrents'))
    app.setDesktopFileName('xetal-torrents')
    app.setWindowIcon(QIcon(str(HERE/'torrents.svg')))
    try:
        from engine import Engine, location, state_home
    except ImportError as error:
        QMessageBox.critical(None, tr('Fusion Torrents'), tr('The libtorrent engine is unavailable.')+'\n'+str(error))
        return 1
    args = sys.argv[1:]
    if args[:1] == ['--']:
        args = args[1:]
    try:
        values = [location(value) for value in args]
    except (OSError, ValueError) as error:
        QMessageBox.warning(None, tr('Open transfer'), str(error))
        return 1
    requests = Requests()
    bus = QDBusConnection.sessionBus()
    if bus.isConnected():
        bus.registerObject(OBJECT, requests, QDBusConnection.RegisterOption.ExportAllSlots)
        if not bus.registerService(SERVICE):
            call = QDBusMessage.createMethodCall(SERVICE, OBJECT, SERVICE, 'Open')
            call.setArguments([json.dumps(values)])
            reply = bus.call(call)
            if reply.type() == QDBusMessage.MessageType.ReplyMessage:
                return 0
            QMessageBox.warning(None, tr('Fusion Torrents'), reply.errorMessage())
            return 1
    runtime.install(app)
    try:
        state = state_home()
        state.mkdir(parents=True, exist_ok=True, mode=0o700)
        lock = QLockFile(str(state/'session.lock'))
        lock.setStaleLockTime(0)
        if not lock.tryLock(0):
            QMessageBox.warning(None, tr('Fusion Torrents'), tr('The transfer list is open in another session.'))
            return 1
        engine = Engine(state)
    except (OSError, sqlite3.Error) as error:
        QMessageBox.critical(None, tr('Could not open transfers'), str(error))
        return 1
    from window import TorrentWindow
    try:
        window = requests.window = TorrentWindow(engine)
        requests.present(values)
        signal.signal(signal.SIGTERM, lambda *_: app.quit())
        app.aboutToQuit.connect(window.timer.stop)
        return app.exec()
    finally:
        engine.close()
        lock.unlock()


if __name__ == '__main__':
    raise SystemExit(main())
