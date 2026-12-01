"""Advance selector animations together when Wayland offers the next frame."""
from PyQt6.QtCore import QCoreApplication, QElapsedTimer, QEvent, QObject, QVariantAnimation, pyqtSignal
from PyQt6.QtGui import QGuiApplication


class WindowFrames(QObject):
    tick = pyqtSignal()

    def __init__(self, widget):
        super().__init__(widget)
        self.handle = None
        self.pending = False

    def available(self):
        handle = self.parent().windowHandle()
        if not handle or not handle.isExposed() or not QGuiApplication.platformName().startswith('wayland'):
            return False
        if handle is not self.handle:
            if self.handle:
                self.handle.removeEventFilter(self)
                self.handle.destroyed.disconnect(self.surface_gone)
            self.pending = False
            self.handle = handle
            handle.installEventFilter(self)
            handle.destroyed.connect(self.surface_gone)
        return True

    def surface_gone(self):
        self.handle = None
        self.pending = False
        self.tick.emit()

    def request(self):
        if self.handle and not self.pending:
            self.pending = True
            self.handle.requestUpdate()

    def eventFilter(self, handle, event):
        kind = event.type()
        if kind in (QEvent.Type.Hide, QEvent.Type.Expose) and not handle.isExposed():
            self.pending = False
            self.tick.emit()
        if kind != QEvent.Type.UpdateRequest or not self.pending:
            return False
        self.pending = False
        self.tick.emit()
        # Flush the dirty widgets before asking Wayland for another callback.
        # QWidgetWindow's default UpdateRequest would repaint the entire shelf,
        # toolbar and footer even when only the ribbon moved.
        QCoreApplication.sendPostedEvents(self.parent(), QEvent.Type.UpdateRequest)
        if self.receivers(self.tick):
            self.request()
        return True


class FrameAnimation(QVariantAnimation):
    def __init__(self, widget):
        super().__init__(widget)
        self.frames = None
        self.elapsed = QElapsedTimer()
        self.stateChanged.connect(self.release_clock)

    def start(self):
        super().start()
        frames = getattr(self.parent().window(), 'wallpaper_frames', None)
        if self.state() != self.State.Running or not frames or not frames.available():
            return
        # Pausing detaches Qt's fixed-rate animation timer. setCurrentTime
        # retains Qt's easing, interpolation and finished signal.
        self.pause()
        self.elapsed.start()
        self.frames = frames
        self.frames.tick.connect(self.advance)
        self.frames.request()

    def advance(self):
        self.setCurrentTime(self.elapsed.elapsed())
        if not self.frames:
            return
        widget = self.parent()
        handle = self.frames.handle
        if handle and handle.isExposed() and widget.isVisible() and widget.updatesEnabled():
            # Even a rounded scrollbar value can repeat near the end. A buffer
            # commit lets the compositor pace the following frame in that case.
            widget.update()
        else:
            self.resume()

    def release_clock(self, state, _previous):
        if self.frames and state != self.State.Paused:
            self.frames.tick.disconnect(self.advance)
            self.frames = None
