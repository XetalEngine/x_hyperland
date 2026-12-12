"""A transparent surface shared by live switching and the settings preview."""
from pathlib import Path
import sys

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QGuiApplication


def configure(widget):
    widget.setObjectName('taskSwitcherOverlay')
    widget.setProperty('xetalOverlay', True)
    widget.setWindowFlags(widget.windowFlags() | Qt.WindowType.FramelessWindowHint
                          | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.NoDropShadowWindowHint)
    widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    widget.setAutoFillBackground(False)
    # Widget-local styling wins over every desktop theme, including QDialog fills.
    widget.setStyleSheet('QWidget#taskSwitcherOverlay {background:transparent; border:none;}')


def layer_surface(widget):
    """Give just this window a Wayland overlay role before it is first shown."""
    if not QGuiApplication.platformName().startswith('wayland'):
        return None
    try:
        from PyQt6.QtQml import QQmlComponent, QQmlEngine
    except ImportError:
        return None
    widget.winId()  # Create the QWindow so LayerShellQt can attach to it before map.
    engine = QQmlEngine(widget)
    component = QQmlComponent(engine, QUrl.fromLocalFile(str(Path(__file__).with_name('SwitcherLayer.qml'))))
    settings = component.createWithInitialProperties({'target': widget.windowHandle()})
    if settings is None:
        print(component.errorString(), file=sys.stderr, flush=True)
        engine.deleteLater()
        return None
    settings.setParent(engine)
    return settings.property('surface')


def set_output(widget, surface, screen):
    if screen is not None:
        widget.setScreen(screen)
        # Older LayerShellQt reads the QWindow's screen. Newer versions also
        # accept an explicit output for each mapping of a resident window.
        if surface.metaObject().indexOfProperty('screen') >= 0:
            surface.setProperty('screen', screen)
