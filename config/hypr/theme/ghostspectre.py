"""Obsidian glass, lavender outlines and cyan wisp light for Ghost Spectre."""
from pathlib import Path


def glass(p):
    return (f"qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {p['AlternateBase']},"
            f"stop:0.48 {p['Window']},stop:1 {p['Base']})")


def aurora(p):
    return (f"qlineargradient(x1:0,y1:0,x2:1,y2:0.3,stop:0 {p['Highlight']},"
            f"stop:0.52 {p['Accent']},stop:1 {p['Link']})")


def chrome_style(p):
    return f"""QToolButton {{background:transparent;color:{p['Text']};border:1px solid transparent;border-radius:6px;padding:0;}}
    QToolButton:hover,QToolButton:focus {{background:{p['Button']};color:{p['Text']};border-color:{p['Accent']};}}
    QToolButton:pressed {{background:{p['Highlight']};color:{p['HighlightedText']};}}
    QToolButton#windowClose:hover {{background:{p['LinkVisited']};color:{p['HighlightedText']};}}
    QToolButton:disabled {{color:{p['Disabled']};}}"""


def qt_style(p):
    from PyQt6.QtGui import QColor
    from designs import qt_style as base
    asset = Path(__file__).resolve().parent / 'assets'
    ink = 'light' if QColor(p['Text']).lightnessF() > .5 else 'dark'
    return base(p) + f"""
    QWidget {{font-family:"Inter";}}
    QMainWindow,QDialog,QMessageBox,QWidget#controlRoot {{background:{glass(p)};color:{p['Text']};}}
    QMainWindow#fusionSettingsWindow {{background:transparent;}}
    QLabel#brand,QLabel#title,QLabel#dialogTitle {{color:{p['Text']};font-weight:600;}}
    QLabel#eyebrow {{color:{p['Link']};}}
    QPushButton,QToolButton,QTabBar::tab {{background:{p['Button']};color:{p['ButtonText']};
        border:1px solid {p['Midlight']};border-radius:7px;padding:6px 12px;}}
    QPushButton:hover,QToolButton:hover,QTabBar::tab:hover {{border-color:{p['Accent']};}}
    QPushButton:focus,QToolButton:focus {{border-color:{p['Link']};}}
    QPushButton:checked,QToolButton:checked,QTabBar::tab:selected,QPushButton:pressed {{background:{p['Highlight']};color:{p['HighlightedText']};border-color:{p['Accent']};}}
    QPushButton#primary,QPushButton#pickerAccept,QPushButton#applyPreset {{background:{aurora(p)};color:{p['HighlightedText']};font-weight:600;border-color:{p['Accent']};}}
    QPushButton#primary:disabled,QPushButton#pickerAccept:disabled,QPushButton#applyPreset:disabled {{background:{p['Window']};color:{p['Disabled']};border-color:{p['Midlight']};}}
    QPushButton:disabled,QToolButton:disabled {{background:{p['Window']};color:{p['Disabled']};border-color:{p['Midlight']};}}
    QLineEdit,QComboBox,QSpinBox,QDoubleSpinBox,QTextEdit,QPlainTextEdit {{background:{p['Base']};color:{p['Text']};
        border:1px solid {p['Midlight']};border-radius:6px;padding:5px 8px;}}
    QLineEdit:focus,QComboBox:focus,QSpinBox:focus,QDoubleSpinBox:focus,QTextEdit:focus,QPlainTextEdit:focus {{border-color:{p['Link']};}}
    QComboBox::down-arrow,QSpinBox::down-arrow,QDoubleSpinBox::down-arrow {{image:url("{asset / ('ghostspectre-down-'+ink+'.svg')}");width:11px;height:7px;}}
    QSpinBox::up-arrow,QDoubleSpinBox::up-arrow {{image:url("{asset / ('ghostspectre-up-'+ink+'.svg')}");width:11px;height:7px;}}
    QGroupBox,QFrame#modernCard,QFrame#presetCard,QWidget#modernRail {{background:{glass(p)};border:1px solid {p['Midlight']};border-radius:9px;}}
    QToolButton#railButton,QPushButton#railButton,QPushButton#launcherNav {{background:transparent;border-color:transparent;}}
    QToolButton#railButton:checked,QPushButton#railButton:checked,QPushButton#launcherNav:checked {{background:{p['Highlight']};color:{p['HighlightedText']};border-color:{p['Light']};}}
    QTreeView,QListView,QTableView,QComboBox QAbstractItemView {{background:{p['Base']};alternate-background-color:{p['AlternateBase']};
        color:{p['Text']};selection-background-color:{p['Highlight']};selection-color:{p['HighlightedText']};border:1px solid {p['Midlight']};}}
    QHeaderView::section {{background:{p['Button']};color:{p['Text']};border:0;border-bottom:1px solid {p['Midlight']};padding:6px;}}
    QMenu,QToolTip {{background:{p['Window']};color:{p['Text']};border:1px solid {p['Accent']};border-radius:7px;padding:4px;}}
    QMenu::item {{padding:6px 24px;}} QMenu::item:selected {{background:{p['Highlight']};color:{p['HighlightedText']};}}
    QCheckBox::indicator:checked,QRadioButton::indicator:checked {{background:{p['Highlight']};border:1px solid {p['Accent']};}}
    QProgressBar::chunk,QSlider::sub-page:horizontal {{background:{aurora(p)};border-radius:3px;}}
    QSlider::handle:horizontal {{background:{p['Link']};border:1px solid {p['Dark']};border-radius:6px;}}
    """


def files_style(p):
    return f"""QMainWindow,QWidget#filesBody,QWidget#hyperControlPanel,QToolBar {{background:{p['Window']};}}
    QTreeWidget#places {{background:{glass(p)};color:{p['Text']};border:1px solid {p['Midlight']};border-radius:8px;}}
    QTreeWidget#places::item:selected {{background:{p['Highlight']};color:{p['HighlightedText']};border-radius:5px;}}
    QFrame#panelHeader,QFrame#addressRow {{background:{glass(p)};border-bottom:1px solid {p['Midlight']};}}
    QFrame#pickerActions,QStatusBar {{background:{p['Window']};border-top:1px solid {p['Midlight']};}}
    QFrame#defaultsHero,QGroupBox#drivePartitionCard,QFrame#ramMetric {{background:{glass(p)};border:1px solid {p['Midlight']};border-radius:8px;}}
    QToolButton#windowClose,QToolButton#windowMinimize,QToolButton#windowMaximize {{color:{p['Text']};}}
    QToolButton#windowClose:hover,QToolButton#windowMinimize:hover,QToolButton#windowMaximize:hover {{background:{p['Highlight']};color:{p['HighlightedText']};}}"""


def waybar_style(p):
    return f"""* {{font-family:"Inter","FiraCode Nerd Font",sans-serif;}}
    tooltip,menu {{background:{p['Window']};color:{p['Text']};border:1px solid {p['Accent']};border-radius:8px;}}
    menuitem:hover {{background:{p['Highlight']};color:{p['HighlightedText']};}}"""


def bar_controls(p, root):
    return f"""#custom-launcher {{background-image:url("{root/'assets/ghostspectre-mark.svg'}");background-repeat:no-repeat;
        background-position:7px center;background-size:23px 23px;padding:0 10px 0 35px;color:{p['Text']};}}
    #workspaces button,#xetal-pins .pin {{background:{p['Base']};color:{p['Text']};border:1px solid {p['Midlight']};border-radius:7px;}}
    #workspaces button.active,#xetal-pins .pin.active {{background:{p['Highlight']};color:{p['HighlightedText']};border-color:{p['Accent']};}}
    #workspaces button.urgent {{background:{p['LinkVisited']};color:{p['HighlightedText']};}}
    #clock {{color:{p['Text']};border-left:1px solid {p['Midlight']};padding:0 10px;}}
    #custom-launcher:hover,#xetal-pins .pin:hover {{border-color:{p['Link']};}}
    #custom-updates {{color:{p['Link']};}}"""


def notification_style(p):
    return f""".control-center,.notification {{background:{p['Window']};color:{p['Text']};
        border:1px solid {p['Accent']};border-radius:10px;}}
    .notification-content {{background:transparent;color:{p['Text']};padding:12px;}}
    .summary,.widget-title {{color:{p['Text']};font-weight:600;}}
    .body,.time {{color:{p['PlaceholderText']};}}
    .notification-action,.close-button,.widget-title > button,.widget-buttons-grid > flowbox > flowboxchild > button {{
        background:{p['Button']};color:{p['ButtonText']};border:1px solid {p['Midlight']};border-radius:7px;}}
    .notification-action:hover,.close-button:hover {{background:{p['Highlight']};color:{p['HighlightedText']};}}
    .widget-mpris,.widget-dnd {{background:{p['AlternateBase']};color:{p['Text']};border-radius:8px;padding:8px;}}
    .widget-dnd > switch:checked {{background:{p['Highlight']};}}"""


def compositor(p):
    return f"""# Ghost Spectre
general:col.active_border = rgb({p['Accent'][1:]}) rgb({p['Link'][1:]}) 135deg
general:col.inactive_border = rgb({p['Midlight'][1:]})
general:border_size = 2
general:gaps_in = 5
general:gaps_out = 8
decoration:rounding = 9
decoration:shadow:enabled = true
decoration:shadow:range = 18
decoration:shadow:render_power = 3
decoration:shadow:color = rgba({p['Shadow'][1:]}aa)
decoration:blur:enabled = true
decoration:blur:size = 3
decoration:blur:passes = 2
"""


def paint_surface(painter, box, colors, radius=8, opacity=100, focused=False):
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QColor, QLinearGradient, QPainterPath, QPen
    if opacity < 100 or painter.opacity() < 1:
        from candycloud import faded_layer
        faded_layer(painter, box, opacity, lambda p, b: paint_surface(p, b, colors, radius, 100, focused))
        return
    painter.save()
    outline = QPainterPath()
    outline.addRoundedRect(box.adjusted(.6, .6, -.6, -.6), radius, radius)
    interior = QLinearGradient(box.topLeft(), box.bottomRight())
    interior.setColorAt(0, QColor(colors['AlternateBase']))
    interior.setColorAt(.55, QColor(colors['Window']))
    interior.setColorAt(1, QColor(colors['Base']))
    painter.fillPath(outline, interior)
    rim = QLinearGradient(box.topLeft(), box.bottomRight())
    rim.setColorAt(0, QColor(colors['Accent'] if focused else colors['Light']))
    rim.setColorAt(.65, QColor(colors['Midlight']))
    rim.setColorAt(1, QColor(colors['Link'] if focused else colors['Midlight']))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(rim, 1.2))
    painter.drawPath(outline)
    painter.restore()


def paint_tile(painter, box, colors, opacity=100, selected=False, hovered=False):
    palette = colors
    if selected:
        palette = dict(colors, AlternateBase=colors['Highlight'], Window=colors['Highlight'], Base=colors['Highlight'])
    paint_surface(painter, box, palette, 8, opacity, focused=selected or hovered)
