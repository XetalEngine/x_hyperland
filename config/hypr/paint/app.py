#!/usr/bin/env python3
"""Launch Hyper Fusion's bitmap editor, optionally opening a local image."""
import argparse
import sys
from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / 'theme')]

from paint.window import PaintWindow
from theme import runtime


def main():
    parser = argparse.ArgumentParser(description='Hyper Fusion Paint')
    parser.add_argument('image', type=Path, nargs='?', help='PNG, BMP or JPEG image')
    args = parser.parse_args()
    app = QApplication([sys.argv[0]])
    app.setApplicationName('xetal-paint')
    app.setApplicationDisplayName('Paint')
    app.setOrganizationName('HyperFusion')
    app.setDesktopFileName('xetal-paint')
    app.setWindowIcon(QIcon(str(HERE / 'paint.svg')))
    runtime.install(app)
    window = PaintWindow()
    window.show()
    if args.image is not None:
        QTimer.singleShot(0, lambda: window.open_path(args.image))
    return app.exec()


if __name__ == '__main__':
    raise SystemExit(main())
