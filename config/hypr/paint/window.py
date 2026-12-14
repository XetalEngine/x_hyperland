from pathlib import Path

from PyQt6.QtCore import QPoint, QRect, QSize, Qt
from PyQt6.QtGui import QAction, QActionGroup, QColor, QIcon, QKeySequence
from PyQt6.QtWidgets import (QApplication, QColorDialog, QComboBox, QDialog, QDialogButtonBox,
    QFileDialog, QFormLayout, QFrame, QGridLayout, QHBoxLayout, QLabel, QMainWindow, QMessageBox,
    QScrollArea, QSizePolicy, QSpinBox, QToolBar, QToolButton, QVBoxLayout, QWidget)

from language.fusion_language import tr
from .canvas import Canvas
from .document import DEFAULT_SIZE, FORMATS, Document, blank, read_image, write_image
from .drawing import AREAS, SHAPES, STROKES
from .icons import icon


TOOLS = (
    ('lasso', 'Free-form select'), ('select', 'Rectangular select'),
    ('eraser', 'Eraser'), ('fill', 'Fill with color'),
    ('picker', 'Pick color'), ('zoom', 'Magnifier'),
    ('pencil', 'Pencil'), ('brush', 'Brush'),
    ('spray', 'Airbrush'), ('text', 'Text'),
    ('line', 'Line'), ('curve', 'Curve'),
    ('rect', 'Rectangle'), ('polygon', 'Polygon'),
    ('ellipse', 'Ellipse'), ('roundrect', 'Rounded rectangle'),
)
HINTS = {
    'select': 'Drag to select. Move the selection or drag a square to resize it.',
    'lasso': 'Trace around the pixels to select, then release.',
    'fill': 'Click an area to fill it with the primary or secondary color.',
    'picker': 'Click a pixel to pick its color. Right-click sets the secondary color.',
    'zoom': 'Click to zoom in. Right-click to zoom out.',
    'text': 'Click or drag a text box. Ctrl+Enter applies the text. Escape cancels.',
    'line': 'Drag to draw a line. Hold Shift to snap its angle.',
    'curve': 'Drag a line, then drag up to two bends. Enter finishes the curve.',
    'polygon': 'Click to place corners. Double-click or press Enter to finish.',
    'eraser': 'Drag to erase pixels.',
    'spray': 'Hold or drag to spray color.',
}
SWATCHES = (
    ('#000000','#555555','#800000','#a34a00','#808000','#006400','#008080','#003d73','#000080','#5c2782','#800050','#784536','#a98b66','#7c8997'),
    ('#ffffff','#c0c0c0','#ff3030','#ff8c29','#fff040','#45cc54','#27dbd2','#48afff','#4568ff','#ac66e3','#ff80bc','#cb8259','#ffe1b0','#d9e4f0'),
)
ZOOMS = (.125, .25, .5, .75, 1, 1.5, 2, 3, 4, 6, 8, 12, 16)


class Swatch(QToolButton):
    def __init__(self, color, canvas):
        super().__init__()
        self.color = QColor(color)
        self.canvas = canvas
        self.setAccessibleName(color)
        self.setToolTip(color + ' · ' + tr('Left for primary, right for secondary'))
        self.setFixedSize(20, 20)
        self.setStyleSheet(f'QToolButton {{ background: {color}; border: 1px solid palette(midlight); padding: 0; border-radius: 2px; }}'
                           'QToolButton:hover, QToolButton:focus { border: 2px solid palette(highlight); }')
        self.clicked.connect(lambda: canvas.set_colors(primary=self.color))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            self.canvas.set_colors(secondary=self.color)
            event.accept()
        else:
            super().mousePressEvent(event)


class PaintWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setObjectName('fusionPaint')
        self.resize(930, 680)
        self.setWindowIcon(QIcon(str(Path(__file__).with_name('paint.svg'))))
        self.path = None
        self.doc = Document(self)
        self.canvas = Canvas(self.doc)
        self.commands = {}
        self.build_actions()
        self.build_workspace()
        self.build_status()
        self.canvas.toolChanged.connect(self.tool_changed)
        self.canvas.colorChanged.connect(self.show_colors)
        self.canvas.textEditingChanged.connect(self.sync)
        self.canvas.zoomRequested.connect(self.step_zoom)
        self.canvas.reveal.connect(lambda p: self.scroll_area.ensureVisible(p.x(), p.y(), 12, 12))
        self.canvas.measurement.connect(self.show_size)
        self.canvas.pointerMoved.connect(self.show_position)
        self.canvas.problem.connect(self.error)
        self.doc.changed.connect(self.sync)
        clipboard = QApplication.clipboard()
        clipboard.dataChanged.connect(self.clipboard_changed)
        self.show_colors()
        self.tool_changed(self.canvas.tool)
        self.sync()

    def action(self, key, label, slot, shortcut=None, symbol=None):
        action = QAction(tr(label), self)
        action.setObjectName('paint_' + key)
        if symbol:
            action.setIcon(icon(symbol))
        if shortcut is not None:
            if isinstance(shortcut, QKeySequence.StandardKey):
                action.setShortcuts(shortcut)
            else:
                action.setShortcut(QKeySequence(shortcut))
        action.triggered.connect(slot)
        self.commands[key] = action
        return action

    def build_actions(self):
        key = QKeySequence.StandardKey
        file = self.menuBar().addMenu(tr('File'))
        file.addAction(self.action('new', 'New', self.new_file, key.New))
        file.addAction(self.action('open', 'Open…', self.open_dialog, key.Open))
        file.addSeparator()
        file.addAction(self.action('save', 'Save', self.save, key.Save))
        file.addAction(self.action('save_as', 'Save as…', self.save_as, key.SaveAs))
        file.addSeparator()
        file.addAction(self.action('quit', 'Quit', self.close, key.Quit))

        edit = self.menuBar().addMenu(tr('Edit'))
        edit.addAction(self.action('undo', 'Undo', lambda: self.history(-1), key.Undo, 'undo'))
        redo = self.action('redo', 'Redo', lambda: self.history(1), symbol='redo')
        redo.setShortcuts([QKeySequence('Ctrl+Y'), QKeySequence('Ctrl+Shift+Z')])
        edit.addAction(redo)
        edit.addSeparator()
        edit.addAction(self.action('cut', 'Cut', lambda: self.copy(cut=True), key.Cut))
        edit.addAction(self.action('copy', 'Copy', self.copy, key.Copy))
        edit.addAction(self.action('paste', 'Paste', self.paste, key.Paste))
        edit.addAction(self.action('delete', 'Delete selection', self.delete, 'Delete'))
        edit.addSeparator()
        edit.addAction(self.action('select_all', 'Select all', self.select_all, 'Ctrl+A'))
        edit.addAction(self.action('deselect', 'Deselect', self.deselect, 'Ctrl+D'))

        view = self.menuBar().addMenu(tr('View'))
        view.addAction(self.action('zoom_in', 'Zoom in', lambda: self.step_zoom(1), key.ZoomIn))
        view.addAction(self.action('zoom_out', 'Zoom out', lambda: self.step_zoom(-1), key.ZoomOut))
        view.addAction(self.action('actual', 'Actual size', lambda: self.set_zoom(1), 'Ctrl+0'))

        image = self.menuBar().addMenu(tr('Image'))
        image.addAction(self.action('crop', 'Crop to selection', self.crop, 'Ctrl+Shift+X', 'crop'))
        image.addAction(self.action('size', 'Canvas size…', self.canvas_size))
        image.addSeparator()
        for op, label in (('horizontal','Flip horizontally'), ('vertical','Flip vertically'),
                          ('left','Rotate left 90°'), ('right','Rotate right 90°')):
            image.addAction(self.action(op, label, lambda checked=False, op=op: self.transform(op), symbol=op))

        colors = self.menuBar().addMenu(tr('Colors'))
        colors.addAction(self.action('primary', 'Edit primary color…', lambda: self.choose_color(True)))
        colors.addAction(self.action('secondary', 'Edit secondary color…', lambda: self.choose_color(False)))
        colors.addAction(self.action('swap', 'Swap colors', lambda: self.canvas.set_colors(self.canvas.background, self.canvas.foreground)))

        commands = QToolBar(tr('Image tools'), self)
        commands.setObjectName('paintCommands')
        commands.setMovable(False)
        commands.setFloatable(False)
        commands.setIconSize(QSize(23, 23))
        commands.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        commands.setStyleSheet('QToolBar { spacing: 3px; padding: 2px; } QToolButton { padding: 3px 6px; }')
        for name in ('undo','redo',None,'horizontal','vertical','left','right',None,'crop'):
            if name is None:
                commands.addSeparator()
            else:
                action = self.commands[name]
                commands.addAction(action)
                button = commands.widgetForAction(action)
                button.setAccessibleName(action.text())
                button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.addToolBar(commands)

    def build_workspace(self):
        body = QWidget()
        self.setCentralWidget(body)
        workspace = QVBoxLayout(body)
        workspace.setContentsMargins(6, 4, 6, 4)
        workspace.setSpacing(5)
        row = QHBoxLayout()
        row.setSpacing(5)
        workspace.addLayout(row, 1)
        rail = QWidget()
        rail.setFixedWidth(94)
        rail_layout = QVBoxLayout(rail)
        rail_layout.setContentsMargins(2, 2, 2, 0)
        rail_layout.setSpacing(6)
        grid = QGridLayout()
        grid.setSpacing(3)
        self.tool_actions = {}
        group = QActionGroup(self)
        group.setExclusive(True)
        for index, (tool, label) in enumerate(TOOLS):
            action = QAction(icon(tool), tr(label), group)
            action.setCheckable(True)
            action.setObjectName('tool_' + tool)
            action.setToolTip(tr(label))
            action.triggered.connect(lambda checked=False, tool=tool: self.canvas.set_tool(tool))
            self.tool_actions[tool] = action
            button = QToolButton()
            button.setDefaultAction(action)
            button.setAccessibleName(tr(label))
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            button.setIconSize(QSize(22, 22))
            button.setFixedSize(38, 32)
            button.setStyleSheet('QToolButton { padding: 2px; } QToolButton:checked { background: palette(highlight); color: palette(highlighted-text); border: 1px solid palette(highlight); }')
            grid.addWidget(button, index//2, index%2)
        rail_layout.addLayout(grid)
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        rail_layout.addWidget(line)
        self.width_label = QLabel(tr('Width'))
        self.width_box = QSpinBox()
        self.width_box.setRange(1, 128)
        self.width_box.setSuffix(' px')
        self.width_box.setAccessibleName(tr('Stroke width'))
        self.width_box.valueChanged.connect(lambda n: self.canvas.widths.update({self.canvas.tool: n}))
        self.width_label.setBuddy(self.width_box)
        self.fill_label = QLabel(tr('Shape fill'))
        self.fill_box = QComboBox()
        for label, value in [('Outline','outline'), ('Two colors','both'), ('Solid','solid')]:
            self.fill_box.addItem(tr(label), value)
        self.fill_box.setAccessibleName(tr('Shape fill'))
        self.fill_box.setToolTip(tr('Two colors uses the secondary color inside the outline.'))
        self.fill_box.currentIndexChanged.connect(lambda: setattr(self.canvas, 'fill_style', self.fill_box.currentData()))
        self.fill_label.setBuddy(self.fill_box)
        self.font_label = QLabel(tr('Text size'))
        self.font_size = QSpinBox()
        self.font_size.setRange(5, 256)
        self.font_size.setSuffix(' px')
        self.font_size.setValue(self.canvas.text_size)
        self.font_size.setAccessibleName(tr('Text size'))
        self.font_size.valueChanged.connect(self.set_text_size)
        self.font_label.setBuddy(self.font_size)
        for widget in (self.width_label, self.width_box, self.fill_label, self.fill_box, self.font_label, self.font_size):
            rail_layout.addWidget(widget)
        rail_layout.addStretch()
        row.addWidget(rail)
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.scroll_area.setWidget(self.canvas)
        self.scroll_area.setFrameShape(QFrame.Shape.StyledPanel)
        row.addWidget(self.scroll_area, 1)
        palette = QHBoxLayout()
        palette.setSpacing(8)
        workspace.addLayout(palette)
        wells = QWidget()
        wells.setFixedSize(54, 44)
        self.secondary_well = self.well(wells, False, QRect(21, 15, 29, 27))
        self.primary_well = self.well(wells, True, QRect(4, 2, 29, 27))
        palette.addWidget(wells)
        swatches = QGridLayout()
        swatches.setHorizontalSpacing(2)
        swatches.setVerticalSpacing(2)
        for y, colors in enumerate(SWATCHES):
            for x, color in enumerate(colors):
                swatches.addWidget(Swatch(color, self.canvas), y, x)
        palette.addLayout(swatches)
        palette.addStretch()

    def well(self, parent, primary, rect):
        button = QToolButton(parent)
        action = self.commands['primary' if primary else 'secondary']
        button.setText('')
        button.setAccessibleName(action.text())
        button.setToolTip(action.text())
        button.setGeometry(rect)
        button.clicked.connect(action.trigger)
        return button

    def show_colors(self):
        for button, color in ((self.primary_well, self.canvas.foreground), (self.secondary_well, self.canvas.background)):
            button.setStyleSheet(f'QToolButton {{ background: {color.name()}; padding: 0; border: 2px solid palette(midlight); border-radius: 2px; }} QToolButton:focus {{ border-color: palette(highlight); }}')

    def choose_color(self, primary):
        previous = self.canvas.foreground if primary else self.canvas.background
        color = QColorDialog.getColor(previous, self, tr('Primary color') if primary else tr('Secondary color'))
        if color.isValid():
            if primary:
                self.canvas.set_colors(primary=color)
            else:
                self.canvas.set_colors(secondary=color)

    def build_status(self):
        status = self.statusBar()
        status.setSizeGripEnabled(True)
        self.hint = QLabel()
        self.hint.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        status.addWidget(self.hint, 1)
        self.xy = QLabel()
        self.xy.setToolTip(tr('Pointer position'))
        status.addPermanentWidget(self.xy)
        self.dimensions = QLabel()
        status.addPermanentWidget(self.dimensions)
        self.zoom_box = QComboBox()
        self.zoom_box.setAccessibleName(tr('Zoom'))
        self.zoom_box.setToolTip(tr('Zoom'))
        for zoom in ZOOMS:
            self.zoom_box.addItem(f'{zoom*100:g}%', zoom)
        self.zoom_box.setCurrentIndex(ZOOMS.index(1))
        self.zoom_box.activated.connect(lambda index: self.set_zoom(self.zoom_box.itemData(index)))
        status.addPermanentWidget(self.zoom_box)

    def tool_changed(self, tool):
        self.tool_actions[tool].setChecked(True)
        with_width = tool in STROKES | SHAPES | {'curve','polygon'}
        for widget in (self.width_label, self.width_box):
            widget.setVisible(with_width)
        self.width_box.setValue(self.canvas.width_px)
        for widget in (self.fill_label, self.fill_box):
            widget.setVisible(tool in AREAS)
        for widget in (self.font_label, self.font_size):
            widget.setVisible(tool == 'text')
        fallback = ('Drag to draw. Hold Shift for a square or circle.' if tool in AREAS else
                    'Drag to draw. Right-click uses the secondary color.')
        hint = tr(HINTS.get(tool, fallback))
        self.hint.setText(hint)
        self.hint.setToolTip(hint)

    def set_text_size(self, value):
        self.canvas.text_size = value
        if self.canvas.text_edit is not None:
            self.canvas.style_text()

    def show_size(self, size):
        self.dimensions.setText(f'{size.width()} × {size.height()} px')
        self.dimensions.setToolTip(tr('Selection size') if self.doc.selection else tr('Canvas size'))

    def show_position(self, point):
        self.xy.setText(f'{point.x()}, {point.y()}' if self.doc.image.rect().contains(point) else '')

    def sync(self):
        name = self.path.name if self.path else tr('Untitled')
        marker = ' *' if self.doc.dirty else ''
        self.setWindowTitle(f'{name}{marker} — {tr("Paint")}')
        edit = self.canvas.text_edit
        selected = self.doc.selection is not None
        self.commands['undo'].setEnabled(edit.document().isUndoAvailable() if edit else self.doc.index > 0)
        self.commands['redo'].setEnabled(edit.document().isRedoAvailable() if edit else self.doc.index + 1 < len(self.doc.history))
        for key in ('cut', 'copy', 'delete'):
            self.commands[key].setEnabled(edit.textCursor().hasSelection() if edit else selected)
        for key in ('crop', 'deselect'):
            self.commands[key].setEnabled(selected)
        self.clipboard_changed()
        self.show_size(self.doc.selection.rect.size() if self.doc.selection else self.doc.image.size())

    def viewport_center(self):
        return self.canvas.at_pixel(self.canvas.mapFrom(self.scroll_area.viewport(), self.scroll_area.viewport().rect().center()))

    def set_zoom(self, zoom, anchor=None):
        if zoom == self.canvas.zoom:
            return
        self.canvas.finish_input()
        anchor = self.viewport_center() if anchor is None else anchor
        old = self.canvas.on_screen(anchor)
        self.canvas.zoom = zoom
        self.canvas.refresh()
        delta = self.canvas.on_screen(anchor) - old
        for bar, change in ((self.scroll_area.horizontalScrollBar(),delta.x()), (self.scroll_area.verticalScrollBar(),delta.y())):
            bar.setValue(bar.value()+change)
        self.zoom_box.setCurrentIndex(ZOOMS.index(zoom))

    def step_zoom(self, direction, anchor=None):
        index = max(0, min(len(ZOOMS)-1, ZOOMS.index(self.canvas.zoom)+direction))
        self.set_zoom(ZOOMS[index], anchor)

    def history(self, step):
        if self.canvas.text_edit is not None:
            edit = self.canvas.text_edit
            edit.undo() if step == -1 else edit.redo()
        elif not self.canvas.cancel_input():
            self.doc.undo(step)

    def select_all(self):
        if self.canvas.text_edit is not None:
            self.canvas.text_edit.selectAll()
        else:
            self.canvas.select_all()
            self.canvas.setFocus()

    def deselect(self):
        self.canvas.finish_input()
        self.doc.clear_selection()

    def copy(self, checked=False, *, cut=False):
        if self.canvas.text_edit is not None:
            edit = self.canvas.text_edit
            edit.cut() if cut else edit.copy()
            return
        self.canvas.finish_input()
        if self.doc.selection:
            QApplication.clipboard().setImage(self.doc.selected_pixels())
            if cut:
                self.doc.delete_selection()

    def clipboard_changed(self):
        mime = QApplication.clipboard().mimeData()
        edit = self.canvas.text_edit
        self.commands['paste'].setEnabled(edit.canPaste() if edit else bool(mime and mime.hasImage()))

    def paste(self):
        if self.canvas.text_edit is not None:
            self.canvas.text_edit.paste()
            return
        self.canvas.finish_input()
        image = QApplication.clipboard().image()
        if image.isNull():
            return
        origin = self.canvas.at_pixel(self.canvas.mapFrom(self.scroll_area.viewport(), QPoint(0,0)))
        self.canvas.set_tool('select')
        try:
            self.doc.paste(image, origin, self.canvas.background)
        except (ValueError, MemoryError) as error:
            self.error(str(error))
        self.canvas.setFocus()

    def delete(self):
        if self.canvas.text_edit is not None:
            self.canvas.text_edit.textCursor().removeSelectedText()
            return
        self.canvas.finish_input()
        self.doc.delete_selection()

    def crop(self):
        self.canvas.finish_input()
        self.doc.crop()

    def transform(self, operation):
        self.canvas.finish_input()
        try:
            self.doc.transform(operation, self.canvas.background)
        except (ValueError, MemoryError) as error:
            self.error(str(error))

    def canvas_size(self):
        self.canvas.finish_input()
        dialog = QDialog(self)
        dialog.setWindowTitle(tr('Canvas size'))
        form = QFormLayout(dialog)
        boxes = []
        for label, value in ((tr('Width'), self.doc.image.width()), (tr('Height'), self.doc.image.height())):
            box = QSpinBox()
            box.setRange(1, 16_777_215)
            box.setSuffix(' px')
            box.setValue(value)
            form.addRow(label, box)
            boxes.append(box)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                self.doc.resize_canvas(QSize(*(box.value() for box in boxes)), self.canvas.background)
            except (ValueError, MemoryError) as error:
                self.error(str(error))

    def error(self, message):
        QMessageBox.warning(self, tr('Paint'), tr(message))

    def allow_replace(self):
        self.canvas.finish_input()
        if not self.doc.dirty:
            return True
        answers = QMessageBox.StandardButton
        name = self.path.name if self.path else tr('Untitled')
        result = QMessageBox.question(self, tr('Save changes?'), tr('Save changes to %1?').replace('%1', name),
                                      answers.Save | answers.Discard | answers.Cancel, answers.Save)
        return result == answers.Discard or (result == answers.Save and self.save())

    def reset_view(self):
        self.set_zoom(1)
        self.scroll_area.horizontalScrollBar().setValue(0)
        self.scroll_area.verticalScrollBar().setValue(0)
        self.canvas.setFocus()

    def new_file(self):
        if self.allow_replace():
            self.path = None
            self.doc.reset(blank(DEFAULT_SIZE, Qt.GlobalColor.white), transparent=False)
            self.reset_view()

    def open_dialog(self):
        start = str(self.path.parent) if self.path else ''
        name, _ = QFileDialog.getOpenFileName(self, tr('Open image'), start, tr('Images') + ' (*.png *.bmp *.jpg *.jpeg);;' + tr('All files') + ' (*)')
        if name:
            self.open_path(Path(name))

    def open_path(self, path):
        try:
            image = read_image(path)
            if not self.allow_replace():
                return False
            self.doc.reset(image)
        except (ValueError, OSError, MemoryError) as error:
            self.error(str(error))
            return False
        self.path = Path(path)
        self.reset_view()
        self.sync()
        return True

    def save_to(self, path):
        self.canvas.finish_input()
        try:
            write_image(path, self.doc.image, opaque=not self.doc.transparent)
        except (ValueError, OSError, MemoryError) as error:
            self.error(str(error))
            return False
        self.path = Path(path)
        self.doc.mark_saved()
        return True

    def save(self):
        return self.save_to(self.path) if self.path and self.path.suffix.lower() in FORMATS else self.save_as()

    def save_as(self):
        filters = {'PNG (*.png)': '.png', 'BMP (*.bmp)': '.bmp', 'JPEG (*.jpg *.jpeg)': '.jpg'}
        suggested = self.path.with_suffix('') if self.path else Path(tr('Untitled'))
        name, selected = QFileDialog.getSaveFileName(self, tr('Save as…'), str(suggested), ';;'.join(filters))
        if not name:
            return False
        path = Path(name)
        if not path.suffix or (self.path and path.name == suggested.name and path.suffix.lower() not in FORMATS):
            path = Path(name + filters.get(selected, '.png'))
            if path.exists():
                answer = QMessageBox.question(self, tr('Replace image?'), tr('Replace %1?').replace('%1',path.name),
                                              QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
                if answer != QMessageBox.StandardButton.Yes:
                    return False
        return self.save_to(path)

    def closeEvent(self, event):
        if self.allow_replace():
            event.accept()
        else:
            event.ignore()
