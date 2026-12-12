"""Advance selector animations together when Wayland offers the next frame."""
from time import monotonic_ns
from PyQt6.QtCore import QCoreApplication, QElapsedTimer, QEvent, QObject, Qt, QTimer, QVariantAnimation, pyqtSignal
from PyQt6.QtGui import QGuiApplication


class WindowFrames(QObject):
    tick = pyqtSignal()

    def __init__(self, widget, *, recover_missed_frames=False):
        super().__init__(widget)
        self.handle = None
        self.pending = False
        self.deadline = None
        if recover_missed_frames:
            self.deadline = QTimer(self)
            self.deadline.setSingleShot(True)
            self.deadline.setTimerType(Qt.TimerType.PreciseTimer)
            self.deadline.timeout.connect(self.missed_frame)
        self.period_ns = 0
        self.due_ns = 0
        self.last_fallback_ns = 0

    def available(self):
        handle = self.parent().window().windowHandle()
        if not handle or not handle.isExposed() or not QGuiApplication.platformName().startswith('wayland'):
            return False
        if handle is not self.handle:
            if self.handle:
                self.handle.removeEventFilter(self)
                self.handle.destroyed.disconnect(self.surface_gone)
            self.cancel_request()
            self.handle = handle
            handle.installEventFilter(self)
            handle.destroyed.connect(self.surface_gone)
        return True

    def surface_gone(self):
        self.handle = None
        self.cancel_request()
        self.tick.emit()

    def cancel_request(self):
        self.pending = False
        self.last_fallback_ns = 0
        if self.deadline is not None:
            self.deadline.stop()

    def request(self):
        if self.handle and not self.pending:
            self.pending = True
            self.handle.requestUpdate()
            if self.deadline is not None:
                screen = self.handle.screen()
                hz = screen.refreshRate() if screen else 0
                self.period_ns = round(1_000_000_000 / (hz if hz >= 1 else 60))
                self.due_ns = monotonic_ns() + self.period_ns * 3 // 2
                self.arm_deadline()

    def arm_deadline(self):
        self.deadline.start(max(1, (self.due_ns-monotonic_ns()+999_999)//1_000_000))

    def missed_frame(self):
        if not self.pending or not self.handle or not self.handle.isExposed() or not self.receivers(self.tick):
            return
        # A quiet layer may still be waiting for its last frame callback.
        # Commit the next pose without issuing another outstanding request.
        self.last_fallback_ns = monotonic_ns()
        self.advance_widgets()
        if self.pending and self.receivers(self.tick):
            now = monotonic_ns()
            self.due_ns += max(1, (now-self.due_ns)//self.period_ns+1)*self.period_ns
            self.arm_deadline()

    def advance_widgets(self):
        self.tick.emit()
        QCoreApplication.sendPostedEvents(self.parent().window(), QEvent.Type.UpdateRequest)

    def eventFilter(self, handle, event):
        kind = event.type()
        if kind in (QEvent.Type.Hide, QEvent.Type.Expose) and not handle.isExposed():
            self.cancel_request()
            self.tick.emit()
        if kind != QEvent.Type.UpdateRequest or not self.pending:
            return False
        # Flush the dirty widgets before asking Wayland for another callback.
        # A late callback can arrive just after a fallback commit.
        just_advanced = self.last_fallback_ns and monotonic_ns()-self.last_fallback_ns < self.period_ns//2
        self.cancel_request()
        if not just_advanced:
            self.advance_widgets()
        if self.receivers(self.tick):
            self.request()
        return True


class FrameAnimation(QVariantAnimation):
    def __init__(self, widget, clock=None, request_paint=None):
        super().__init__(widget)
        self.clock = clock
        self.request_paint = request_paint
        self.frames = None
        self.elapsed = QElapsedTimer()
        self.stateChanged.connect(self.release_clock)

    def start(self):
        super().start()
        frames = self.clock or getattr(self.parent().window(), 'wallpaper_frames', None)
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
            (self.request_paint or widget.update)()
        else:
            self.resume()

    def release_clock(self, state, _previous):
        if self.frames and state != self.State.Paused:
            frames = self.frames
            frames.tick.disconnect(self.advance)
            self.frames = None
            if frames.deadline is not None and not frames.receivers(frames.tick):
                frames.cancel_request()
