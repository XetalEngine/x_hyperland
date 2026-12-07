#!/usr/bin/env python3
"""Super+W: animated wallpaper browsing and direct per-monitor selection."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from language.fusion_language import tr as tr_ui
import argparse
import copy
import fcntl
import json
import os
import signal
import threading

from PyQt6.QtCore import Qt, QPoint, QPointF, QRectF, QTimer, QEasingCurve, QCoreApplication, QEvent
from PyQt6.QtGui import QColor, QFont, QIcon, QKeySequence, QPainter, QPainterPath, QPen, QLinearGradient, QShortcut
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QLineEdit, QComboBox, QDialog, QListWidget, QFileDialog, QCheckBox, QDialogButtonBox,
    QAbstractButton, QSizePolicy, QGroupBox, QLayout, QMenu)

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'theme'), str(ROOT/'control_center')]
import runtime
import backend
import desktop_settings as settings
from wallpaper import library, transitions
from wallpaper.carousel import Carousel, Thumbnails, color, cover, ui_font
from wallpaper.hidden import HiddenDock, ThumbnailFlight
from wallpaper.tabs import TabNameDialog, DeleteTabDialog
from wallpaper.jobs import Jobs
from wallpaper.motion import FrameAnimation, WindowFrames
from session_ui import ram_cache
from launcher.activation import BarActivation


def label(text, name=''):
    widget = QLabel(text); widget.setObjectName(name); widget.setWordWrap(True); return widget


def button(text, action, primary=False):
    widget = QPushButton(text); widget.clicked.connect(action); widget.setCursor(Qt.CursorShape.PointingHandCursor)
    if primary: widget.setObjectName('primary')
    return widget


class Folders(QDialog):
    def __init__(self, options, parent):
        super().__init__(parent); self.setWindowTitle(tr_ui('Wallpaper folders')); self.resize(850, 460); self.options = copy.deepcopy(options)
        layout = QVBoxLayout(self); layout.setContentsMargins(24,24,24,24); layout.setSpacing(14)
        layout.addWidget(label(tr_ui('Your pictures. Your videos.'), 'sectionTitle'))
        layout.addWidget(label(tr_ui('Folders and their subfolders stay separate for each wallpaper type.'), 'muted'))
        self.bundled=QCheckBox(tr_ui('Include bundled pictures')); self.bundled.setChecked(options['bundled']);layout.addWidget(self.bundled)
        columns=QHBoxLayout();self.folders=QListWidget();self.video_folders=QListWidget()
        for title,widget,key in [('Pictures',self.folders,'folders'),('Videos',self.video_folders,'video_folders')]:
            box=QGroupBox(tr_ui(title));body=QVBoxLayout(box);widget.addItems(options.get(key,[]));widget.setAccessibleName(title+tr_ui(' wallpaper folders'));body.addWidget(widget)
            actions=QHBoxLayout();actions.addWidget(button(tr_ui('Add ')+title.lower()+tr_ui(' folder…'),lambda _,k=key:self.add(k)))
            remove=button(tr_ui('Remove folder'),lambda _,w=widget:w.takeItem(w.currentRow()));actions.addWidget(remove);body.addLayout(actions);columns.addWidget(box)
        layout.addLayout(columns,1)
        layout.addWidget(label(tr_ui('Removing a folder from the selector never deletes its files.'), 'muted'))
        self.error=label('','error');self.error.hide();layout.addWidget(self.error)
        bottom=QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel|QDialogButtonBox.StandardButton.Save)
        bottom.rejected.connect(self.reject);bottom.accepted.connect(self.accept);layout.addWidget(bottom)

    def add(self,kind='folders'):
        widget=self.video_folders if kind=='video_folders' else self.folders
        path=QFileDialog.getExistingDirectory(self,tr_ui('Add video folder') if kind=='video_folders' else tr_ui('Add picture folder'),str(Path.home()/('Videos' if kind=='video_folders' else 'Pictures')))
        if path and str(Path(path).resolve()) not in self.paths(widget):widget.addItem(str(Path(path).resolve()))

    def paths(self,widget=None):
        widget=self.folders if widget is None else widget
        return [widget.item(i).text() for i in range(widget.count())]
    def remove_selected(self):self.folders.takeItem(self.folders.currentRow())
    def value(self):return {**self.options,'bundled':self.bundled.isChecked(),'folders':self.paths(),'video_folders':self.paths(self.video_folders)}
    def accept(self):
        try:self.options=library.save(self.value(),self.options,fields=('folders','video_folders','bundled'))
        except (OSError,ValueError) as error:self.error.setText(str(error));self.error.show();return
        super().accept()


class ScreenButton(QAbstractButton):
    def __init__(self, model, current, choice, thumbnails, parent):
        super().__init__(parent); self.model = model; self.current = current; self.choice = choice; self.thumbnails = thumbnails
        self.setCursor(Qt.CursorShape.PointingHandCursor); self.setFocusPolicy(Qt.FocusPolicy.StrongFocus); self.setMouseTracking(True)
        self.setAccessibleName(tr_ui('Apply wallpaper to display {value}, {value2}').format(value=model['number'], value2=model['name']))
        self.setToolTip(tr_ui('{value} · {value2}\n{value3} × {value4} · {value5:g}× scale').format(value=model['name'], value2=model['label'], value3=model['width'], value4=model['height'], value5=model['scale']))

    def enterEvent(self, event): self.update(); super().enterEvent(event)
    def leaveEvent(self, event): self.update(); super().leaveEvent(event)
    def focusInEvent(self, event): self.update(); super().focusInEvent(event)
    def focusOutEvent(self, event): self.update(); super().focusOutEvent(event)

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        rect = QRectF(self.rect()).adjusted(4, 4, -4, -4); path = QPainterPath(); path.addRoundedRect(rect, 8, 8)
        active = self.underMouse() or self.hasFocus(); image = self.choice.path if active else self.current.get('path', '')
        p.save(); p.setClipPath(path); p.fillRect(rect, color('Base')); cover(p, rect, self.thumbnails.get(image))
        shade = QLinearGradient(0, rect.top(), 0, rect.bottom()); shade.setColorAt(0, QColor(0,0,0,40)); shade.setColorAt(.55, QColor(0,0,0,0)); shade.setColorAt(1, QColor(0,0,0,210)); p.fillRect(rect, shade)
        p.setPen(QColor('#ffffff')); p.setFont(QFont(ui_font(), 18, QFont.Weight.Bold))
        p.drawText(rect.adjusted(16, 10, -12, -12), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, str(self.model['number']))
        p.setFont(QFont(ui_font(), 11, QFont.Weight.DemiBold))
        p.drawText(rect.adjusted(10, 0, -10, -14), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom, self.model['name'])
        if active and rect.width()>140 and rect.height()>100:
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, 'Apply here')
        p.restore(); p.setPen(QPen(color('Accent') if active else color('Midlight'), 3 if active else 1.5)); p.setBrush(Qt.BrushStyle.NoBrush); p.drawPath(path)


class MonitorMap(QWidget):
    def __init__(self, models, current, choice, thumbnails, callback, parent=None):
        super().__init__(parent); self.models = models; self.buttons = []; self.setMinimumHeight(210)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        for model in library.active_screens(models):
            widget = ScreenButton(model, current.get(model['name'], {}), choice, thumbnails, self)
            widget.clicked.connect(lambda checked=False, m=model: callback(m)); self.buttons.append(widget)
        thumbnails.changed.connect(self.repaint_screens)

    def repaint_screens(self, _):
        for widget in self.buttons: widget.update()

    def resizeEvent(self, event):
        boxes = library.screen_rectangles(self.models, self.width(), self.height())
        for widget in self.buttons:
            x,y,w,h = boxes[widget.model['name']]; widget.setGeometry(round(x),round(y),max(1,round(w)),max(1,round(h)))
        super().resizeEvent(event)

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); p.setPen(QPen(color('Midlight', 55), 1))
        for x in range(24, self.width(), 26):
            for y in range(24, self.height(), 26): p.drawPoint(x,y)


class ScreenPicker(QDialog):
    def __init__(self, models, current, picture, thumbnails, parent, *, cancel_text='Back to wallpapers'):
        super().__init__(parent); self.selected = None; self.setWindowTitle(tr_ui('Choose a display')); self.resize(min(1000,parent.width()-80), min(620,parent.height()-80))
        self.setStyleSheet('QLabel#sectionTitle {font-size:23px;font-weight:600;}')
        layout = QVBoxLayout(self); layout.setContentsMargins(30,24,30,24); layout.setSpacing(12)
        layout.addWidget(label(tr_ui('Where should it live?'), 'sectionTitle'))
        layout.addWidget(label(tr_ui('Your screens, just as they are arranged. Click one to apply the wallpaper.'), 'muted'))
        layout.addWidget(MonitorMap(models,current,picture,thumbnails,self.choose,self),1)
        row = QHBoxLayout(); row.addWidget(label(picture.title+'  ·  '+picture.collection, 'muted'),1)
        row.addWidget(button(cancel_text,self.reject)); layout.addLayout(row)

    def choose(self, model): self.selected = model; self.accept()


class Browser(QWidget):
    def __init__(self, preview=False, style=None):
        super().__init__(); self.preview = preview; self.pictures = []; self.busy = False; self.cancel_scan = threading.Event(); self.scanning = False
        self.monitor_name = ''; self.center_current = True
        self.flight = None; self.restore_selection = None
        self.background = None; self.previous_background = None; self.background_mix = 1.; self.dialog = None; self.reduced_motion = False; self.compact = None; self.narrow = False
        error = ''; self.error_options = False
        try: self.options = library.read()
        except (ValueError, OSError) as problem:
            self.options = library.normalize(library.DEFAULTS); self.error_options = True; error = str(problem)
        self.style = style or self.options['style']; self.floating = self.style == 'overlay'
        self.setWindowTitle(tr_ui('Wallpapers · Floating cards') if self.floating else tr_ui('Wallpapers'))
        self.wallpaper_frames = WindowFrames(self)
        self.setObjectName('wallpaperBrowser'); self.setProperty('xetalOverlay', True)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint); self.resize(1440, 850)
        if self.floating:
            self.setWindowFlags(self.windowFlags() | Qt.WindowType.NoDropShadowWindowHint)
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground); self.setAutoFillBackground(False)
            self.setStyleSheet('QWidget#wallpaperBrowser {background:transparent; border:none;}')
        self.jobs = Jobs(self); self.thumbnails = Thumbnails(self)
        if not self.floating:
            self.thumbnails.changed.connect(lambda _: self.update())
        self.hidden_dock = HiddenDock(self); self.hidden_dock.restored.connect(self.restore_picture)
        self.hidden_dock.tabChosen.connect(self.switch_hidden_tab); self.hidden_dock.tabAdded.connect(self.create_hidden_tab)
        self.hidden_dock.tabRenamed.connect(self.rename_hidden_tab); self.hidden_dock.tabDeleted.connect(self.delete_hidden_tab)
        self.hidden_dock.moved.connect(self.move_hidden_picture)
        self.hidden_dock.setMaximumWidth(1200)
        self.background_animation = FrameAnimation(self); self.background_animation.setDuration(500); self.background_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.background_animation.valueChanged.connect(self.blend_background)
        self.media=QComboBox();self.media.setAccessibleName(tr_ui('Wallpaper type'))
        self.media.addItem(tr_ui('Pictures'),'pictures');self.media.addItem(tr_ui('Videos'),'videos')
        self.media.setCurrentIndex(self.media.findData(self.options.get('media','pictures')))
        self.media.currentIndexChanged.connect(self.change_media)
        self.presentation = None
        if self.style in ('frame-lab', 'orbit-atlas'):
            from wallpaper.presentations import Presentation
            self.presentation = Presentation(self)
        else:
            layout = QVBoxLayout(self); layout.setContentsMargins(40,30,40,22); layout.setSpacing(14)
            self.count = label(tr_ui('Opening your collection…'), 'muted'); self.count.setWordWrap(False)
            close = button('✕', self.close); close.setFixedWidth(42); close.setToolTip(tr_ui('Close · Esc / Super+W')); close.setAccessibleName(tr_ui('Close wallpaper browser'))
            self.hero=label(tr_ui('Find your next view.'), 'hero'); self.subtitle=label(tr_ui('A little change of scenery.'), 'subtitle')
            if not self.floating:
                top = QHBoxLayout(); brand = label(tr_ui('YOUR DESKTOP / WALLPAPERS'), 'eyebrow'); brand.setWordWrap(False); top.addWidget(brand); top.addStretch()
                top.addWidget(self.count); top.addWidget(close); layout.addLayout(top)
                layout.addSpacing(6); layout.addWidget(self.hero); layout.addWidget(self.subtitle); layout.addSpacing(8)
            else:
                for widget in (self.count, self.hero, self.subtitle): widget.setParent(self); widget.hide()
            toolbar = QFrame(); toolbar.setObjectName('wallpaperToolbar'); bar = QHBoxLayout(toolbar); bar.setContentsMargins(14,10,14,10); bar.setSpacing(10)
            self.play = button(tr_ui('▶  Slideshow'), self.toggle_play); self.play.setToolTip(tr_ui('Preview each image in the carousel. Wallpapers change only when you select one.')); bar.addWidget(self.play)
            bar.addWidget(self.media)
            self.collection = QComboBox(); self.collection.addItem(tr_ui('All collections'), ''); self.collection.setMinimumWidth(150); self.collection.currentIndexChanged.connect(self.filter); bar.addWidget(self.collection)
            self.search = QLineEdit(); self.search.setPlaceholderText(tr_ui('Search wallpapers…')); self.search.setClearButtonEnabled(True); self.search.setAccessibleName(tr_ui('Search wallpapers'))
            self.search.textChanged.connect(self.filter); bar.addWidget(self.search,1)
            self.folder_button = button(tr_ui('＋  Add / remove folders'), self.folders); bar.addWidget(self.folder_button)
            self.toolbar = toolbar
            if self.floating:
                bar.addWidget(close); toolbar.setMaximumWidth(1200)
                centered = QHBoxLayout(); centered.addStretch(); centered.addWidget(toolbar, 1); centered.addStretch(); layout.addLayout(centered)
            else: layout.addWidget(toolbar)
            self.carousel = Carousel(self.thumbnails); self.carousel.activated.connect(self.choose); self.carousel.selected.connect(self.selected); self.carousel.interacted.connect(self.pause)
            self.carousel.backdrop = not self.floating
            self.search.returnPressed.connect(self.carousel.activate)
            layout.addWidget(self.carousel,1)
            shelf = QHBoxLayout(); shelf.addStretch(); shelf.addWidget(self.hidden_dock,1); shelf.addStretch(); layout.addLayout(shelf)
            info = QHBoxLayout(); self.previous = button('←',lambda:self.carousel.step(-1)); self.previous.setAccessibleName(tr_ui('Previous wallpaper')); self.previous.setFixedWidth(46); info.addWidget(self.previous)
            self.next = button('→',lambda:self.carousel.step(1)); self.next.setAccessibleName(tr_ui('Next wallpaper')); self.next.setFixedWidth(46); info.addWidget(self.next)
            details = QVBoxLayout(); self.title = label(tr_ui('Your wallpaper collection'),'imageTitle'); self.meta = label('','muted'); details.addWidget(self.title); details.addWidget(self.meta); info.addLayout(details,1)
            effects = QVBoxLayout(); effects.addWidget(label(tr_ui('TRANSITION'),'eyebrow')); self.transition = QComboBox()
            for key, title in library.TRANSITIONS.items(): self.transition.addItem(title,key)
            self.transition.setMinimumWidth(125 if self.floating else 155); self.transition.setAccessibleName(tr_ui('Wallpaper transition')); effects.addWidget(self.transition); info.addLayout(effects)
            self.apply = button(tr_ui('Use wallpaper  ↗'),lambda:self.choose(self.carousel.current()),True); self.apply.setMinimumWidth(170); self.apply.setMinimumHeight(48); info.addWidget(self.apply)
            bottom = QHBoxLayout(); self.status = label(tr_ui('Scroll or drag to explore · Click an image to choose its display'),'muted'); bottom.addWidget(self.status,1)
            self.hint=label(tr_ui('← → Browse    Enter Select    Esc Close'),'muted'); self.hint.setWordWrap(False); bottom.addWidget(self.hint)
            if self.floating:
                self.apply.setMinimumWidth(140)
                self.previous.setFixedWidth(36); self.next.setFixedWidth(36)
                self.footer = QFrame(); self.footer.setObjectName('wallpaperToolbar')
                footer = QVBoxLayout(self.footer); footer.setContentsMargins(18, 12, 18, 12); footer.setSpacing(10)
                footer.addLayout(info); footer.addLayout(bottom); self.footer.setMaximumWidth(1200)
                centered = QHBoxLayout(); centered.addStretch(); centered.addWidget(self.footer, 1); centered.addStretch(); layout.addLayout(centered)
            else:
                layout.addLayout(info); layout.addSpacing(6); layout.addLayout(bottom)
        self.carousel.hideRequested.connect(self.hide_picture)
        # Let responsive geometry run before a tall shelf's old minimum size
        # can clamp a drag/monitor placement to the previous window height.
        self.layout().setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        self.setMinimumSize(640,520)
        self.slideshow = QTimer(self); self.slideshow.setInterval(3500); self.slideshow.timeout.connect(self.advance)
        # Handle Escape before focused editors/combo boxes or another shortcut
        # can consume it. Limit the filter to this browser and its own children.
        QApplication.instance().installEventFilter(self)
        self.focus_search = QShortcut(QKeySequence('Ctrl+F'),self); self.focus_search.activated.connect(self.search.setFocus)
        self.quick_search = QShortcut(QKeySequence('Ctrl+K'),self); self.quick_search.activated.connect(self.search.setFocus)
        self.space = QShortcut(QKeySequence(Qt.Key.Key_Space),self.carousel); self.space.setContext(Qt.ShortcutContext.WidgetShortcut); self.space.activated.connect(self.toggle_play)
        if error: self.status.setText(error)
        self.transition.setCurrentIndex(self.transition.findData(self.options['transition'])); self.transition.currentIndexChanged.connect(self.change_transition)
        QTimer.singleShot(0,self.scan)

    def resizeEvent(self,event):
        self.fit_layout(event.size().width(), event.size().height())
        super().resizeEvent(event)

    def fit_layout(self, width, height):
        self.hidden_dock.fit(height)
        if self.presentation:
            self.presentation.fit(width, height); return
        compact=height<760; self.narrow=width<1000
        self.folder_button.setText(tr_ui('Folders…') if self.narrow else tr_ui('＋  Add / remove folders'))
        self.collection.setMinimumWidth(115 if self.narrow else 150); self.hint.setVisible(not self.narrow)
        if compact!=self.compact:
            self.compact=compact; self.subtitle.setVisible(not compact and not self.floating); self.carousel.setMinimumHeight(150 if compact else 250)
            self.hero.setStyleSheet('font-size:26px;font-weight:700;' if compact else '')
            self.layout().setContentsMargins(24 if compact else 40,18 if compact else 30,24 if compact else 40,14 if compact else 22)
            self.layout().setSpacing(9 if compact else 14)
        if self.floating:
            self.layout().setContentsMargins(24, 24, 24, 24)
        self.play.setText(('Ⅱ' if self.slideshow.isActive() else '▶') if self.narrow else (tr_ui('Ⅱ  Pause slideshow') if self.slideshow.isActive() else tr_ui('▶  Slideshow')))

    def paintEvent(self, _):
        if self.presentation:
            self.presentation.paint(); return
        if self.floating: return
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform); rect=QRectF(self.rect()); p.fillRect(rect,color('Window'))
        for picture, opacity in ((self.previous_background,1-self.background_mix),(self.background,self.background_mix)):
            if picture:
                pixmap=self.thumbnails.get(picture.path)
                if not pixmap.isNull():
                    blurred=pixmap.scaled(40,30,Qt.AspectRatioMode.IgnoreAspectRatio,Qt.TransformationMode.SmoothTransformation)
                    cover(p,rect,blurred,.20*opacity)
        shade=QLinearGradient(0,0,0,self.height()); shade.setColorAt(0,color('Window',210)); shade.setColorAt(.45,color('Window',80)); shade.setColorAt(1,color('Window',230)); p.fillRect(rect,shade)
        p.setPen(QPen(color('Accent',100),1)); p.drawRect(rect.adjusted(.5,.5,-.5,-.5))

    def blend_background(self, value): self.background_mix=float(value); self.update()

    def scan(self):
        self.cancel_scan.set(); token=threading.Event(); self.cancel_scan=token; self.scanning=True; self.count.setText(tr_ui('Finding wallpapers…'))
        options=copy.deepcopy(self.options); monitor=self.monitor_name
        def collect():
            pictures,notices=library.scan(options,cancelled=token.is_set); selected=''
            if options.get('media','pictures')=='pictures' and monitor and not self.preview and not token.is_set():
                try:
                    current=backend.read_wallpapers()
                    pictures,selected=library.include_current(pictures,current.get(monitor,current.get('',{})))
                except (OSError,ValueError): pass
            return pictures,notices,selected
        self.jobs.run(collect,lambda result:self.scanned(token,result),self.failure)

    def scanned(self, token, result):
        if token is not self.cancel_scan or token.is_set(): return
        self.scanning=False; self.pictures,notices,selected=result
        if self.restore_selection:
            picture = self.restore_selection; self.restore_selection = None
            if Path(picture.path).is_file():
                if not any(p.path == picture.path for p in self.pictures): self.pictures.append(picture)
                selected = picture.path; self.center_current = True
        previous=self.collection.currentData(); self.collection.blockSignals(True); self.collection.clear(); self.collection.addItem(tr_ui('All collections'),'')
        for name in dict.fromkeys(p.collection for p in self.pictures): self.collection.addItem(name,name)
        self.collection.setCurrentIndex(max(0,self.collection.findData(previous))); self.collection.blockSignals(False)
        self.filter(initial=selected if self.center_current else ''); self.center_current=False
        if notices: self.status.setText(notices[0]); self.status.setToolTip('\n'.join(notices))

    def filter(self, *_, initial='', animate=False, reveal_hidden=''):
        if self.busy: return
        if not animate and self.flight: self.finish_flight()
        self.pause(); search=self.search.text().strip().casefold(); collection=self.collection.currentData()
        hidden = set(self.options['hidden'])
        pictures=[p for p in self.pictures if p.path not in hidden and (not collection or p.collection==collection) and (not search or search in (p.title+' '+p.collection+' '+Path(p.path).name).casefold())]
        current=self.carousel.current(); self.carousel.populate(pictures,initial or (current.path if current else ''),animate=animate)
        self.refresh_hidden_dock(animate=animate,reveal=reveal_hidden)
        self.count.setText(tr_ui('{value} wallpapers  /  {value2} collections').format(value=len(pictures), value2=len(set((p.collection for p in pictures)))))
        self.apply.setEnabled(bool(pictures)); self.play.setEnabled(len(pictures)>1)
        self.previous.setEnabled(len(pictures)>1); self.next.setEnabled(len(pictures)>1)
        if not pictures:
            self.title.setText(tr_ui('No matching wallpapers')); self.meta.setText(tr_ui('Restore a thumbnail below, or change your search.') if hidden else tr_ui('Try another collection, search or folder.'))
        if self.presentation: self.presentation.filtered(pictures)

    def refresh_hidden_dock(self, animate=False, reveal=''):
        self.hidden_dock.reduced_motion = self.reduced_motion
        self.hidden_dock.set_tabs(self.options['hidden_tabs'],self.options['active_hidden_tab'])
        self.hidden_dock.populate(library.hidden_pictures(self.options,self.pictures),animate=animate,reveal=reveal)

    def switch_hidden_tab(self, identity):
        if self.busy or identity==self.options['active_hidden_tab']: return
        self.finish_flight(); self.pause()
        try:
            library.hidden_tab(self.options,identity)
            self.options = library.save({**self.options,'active_hidden_tab':identity},self.options,fields=library.HIDDEN_FIELDS)
        except (OSError,ValueError) as error:
            self.refresh_hidden_dock(); self.failure(str(error)); return
        self.refresh_hidden_dock(animate=True)
        self.status.setText(tr_ui('Hide wallpapers into “')+library.hidden_tab(self.options)['name']+tr_ui('” · Drag hidden thumbnails to another tab to move them.'))

    def edit_hidden_tab(self, dialog):
        self.finish_flight(); self.pause(); self.dialog = dialog
        try:
            if dialog.exec()==QDialog.DialogCode.Accepted:
                self.options = dialog.options; self.refresh_hidden_dock(animate=True)
                self.status.setText(tr_ui('Active hidden tab: ')+library.hidden_tab(self.options)['name']+tr_ui(' · Drag thumbnails onto a tab to organize them.'))
        finally: self.dialog = None; dialog.deleteLater()

    def create_hidden_tab(self):
        if not self.busy: self.edit_hidden_tab(TabNameDialog(self.options,self))

    def rename_hidden_tab(self, identity):
        if not self.busy: self.edit_hidden_tab(TabNameDialog(self.options,self,identity))

    def delete_hidden_tab(self, identity):
        if self.busy: return
        if len(self.options['hidden_tabs'])<2:
            self.status.setText(tr_ui('Create another tab to transfer these wallpapers before deleting this one.')); return
        self.edit_hidden_tab(DeleteTabDialog(self.options,identity,self))

    def move_hidden_picture(self, path, destination):
        if self.busy: return
        self.finish_flight(); self.pause()
        try:
            value = library.move_hidden_picture(self.options,path,destination)
            self.options = library.save(value,self.options,fields=library.HIDDEN_FIELDS)
        except (OSError,ValueError) as error: self.failure(str(error)); return
        self.refresh_hidden_dock(animate=True,reveal=path)
        self.status.setText(tr_ui('Wallpaper moved to “')+library.hidden_tab(self.options)['name']+'”.')

    def flight_rect(self, widget, rect):
        return rect.translated(QPointF(widget.mapTo(self,QPoint(0,0))))

    def finish_flight(self):
        if self.flight:
            flight, self.flight = self.flight, None
            flight.animation.stop(); flight.hide(); flight.deleteLater()
        self.hidden_dock.omitted.clear(); self.carousel.omitted.clear()
        self.hidden_dock.update(); self.carousel.update()

    def fly(self, picture, source, destination, source_skew=0., destination_skew=lambda:0.):
        pixmap = self.thumbnails.get(picture.path)
        if pixmap.isNull(): pixmap = self.hidden_dock.thumbnails.get(picture.path)
        if self.reduced_motion or source.isEmpty() or pixmap.isNull(): self.finish_flight(); return
        self.flight = ThumbnailFlight(self,pixmap,source,destination,source_skew,destination_skew)
        self.flight.finished.connect(self.finish_flight); self.flight.start()

    def hide_picture(self, picture):
        if self.busy or not picture or picture.path in self.options['hidden']: return
        self.finish_flight(); self.pause()
        try:
            self.options = library.save({**self.options,'hidden':[*self.options['hidden'],picture.path]},self.options,fields=library.HIDDEN_FIELDS)
        except (OSError,ValueError) as error: self.failure(str(error)); return
        origin = self.carousel
        focused = QApplication.focusWidget()
        if getattr(focused,'picture',None) == picture and hasattr(focused.parentWidget(),'picture_rect'):
            origin = focused.parentWidget()
        source = self.flight_rect(origin,origin.picture_rect(picture))
        skew = origin.picture_skew(picture)
        current = self.carousel.current(); selected = current.path if current and current != picture else ''
        if current == picture:
            index = self.carousel.index % len(self.carousel.pictures)
            others = self.carousel.pictures[index+1:]+self.carousel.pictures[:index]
            if others: selected = others[0].path
        self.hidden_dock.omitted.add(picture.path)
        self.filter(initial=selected,animate=True,reveal_hidden=picture.path)
        self.status.setText(picture.title+tr_ui(' hidden in “')+library.hidden_tab(self.options)['name']+tr_ui('” · Click to restore, or drag to another tab.'))
        self.fly(picture,source,lambda:self.flight_rect(self.hidden_dock,self.hidden_dock.location(picture.path)),source_skew=skew)

    def restore_picture(self, picture):
        if self.busy or picture.path not in self.options['hidden']: return
        self.finish_flight(); self.pause()
        media = 'videos' if Path(picture.path).suffix.lower() in library.VIDEO_EXTENSIONS else 'pictures'
        changed_media = media != self.options['media']
        try:
            self.options = library.save({**self.options,'hidden':[p for p in self.options['hidden'] if p!=picture.path], 'media':media},
                                       self.options,fields=(*library.HIDDEN_FIELDS,'media'))
        except (OSError,ValueError) as error: self.failure(str(error)); return
        source = self.flight_rect(self.hidden_dock,self.hidden_dock.location(picture.path))
        self.search.blockSignals(True); self.search.clear(); self.search.blockSignals(False)
        self.collection.blockSignals(True); self.collection.setCurrentIndex(0); self.collection.blockSignals(False)
        self.media.blockSignals(True); self.media.setCurrentIndex(self.media.findData(media)); self.media.blockSignals(False)
        self.transition.setEnabled(media=='pictures')
        if changed_media: self.pictures = []
        available = Path(picture.path).is_file()
        if available and not any(p.path==picture.path for p in self.pictures): self.pictures.append(picture)
        self.carousel.omitted.add(picture.path)
        self.filter(initial=picture.path,animate=True)
        self.carousel.repaint() # Establish the destination before starting the flight.
        self.status.setText(picture.title+tr_ui(' restored to the gallery.') if available else picture.title+tr_ui(' unhidden · Its file is currently unavailable.'))
        self.fly(picture,source,lambda:self.flight_rect(self.carousel,self.carousel.picture_rect(picture)),
                 destination_skew=lambda:self.carousel.picture_skew(picture))
        if changed_media:
            self.restore_selection = picture; self.scan()

    def selected(self, picture):
        self.title.setText(picture.title); self.title.setToolTip(picture.path); self.meta.setText(f'{picture.collection}  ·  {self.carousel.index%len(self.carousel.pictures)+1:02d} / {len(self.carousel.pictures):02d}')
        if self.presentation:
            self.presentation.selected(picture)
            if picture != self.background:
                self.background = picture
                self.update()
        elif not self.floating and picture!=self.background:
            self.previous_background=self.background; self.background=picture; self.background_animation.stop()
            self.background_animation.setStartValue(0.); self.background_animation.setEndValue(1.)
            if self.reduced_motion: self.background_mix=1.; self.update()
            else: self.background_animation.start()

    def toggle_play(self):
        if self.slideshow.isActive(): self.pause()
        elif len(self.carousel.pictures)>1:
            self.slideshow.start(); self.play.setText('Ⅱ' if self.narrow else tr_ui('Ⅱ  Pause slideshow')); self.status.setText(tr_ui('Slideshow preview · Select a wallpaper to use it'))
        if self.presentation: self.presentation.playing(self.slideshow.isActive())

    def advance(self): self.carousel.step(1,False)
    def pause(self):
        self.slideshow.stop(); self.play.setText('▶' if self.narrow else tr_ui('▶  Slideshow'))
        if self.presentation: self.presentation.playing(False)

    def folders(self):
        self.pause()
        try: options=library.read()
        except (OSError,ValueError) as error: self.failure(str(error)); return
        self.dialog=Folders(options,self)
        if self.dialog.exec()==QDialog.DialogCode.Accepted: self.options=self.dialog.options; self.scan()
        self.dialog=None

    def change_media(self):
        if self.busy:return
        try:self.options=library.save({**self.options,'media':self.media.currentData()},self.options,fields=('media',))
        except (OSError,ValueError) as error:
            self.media.blockSignals(True);self.media.setCurrentIndex(self.media.findData(self.options['media']));self.media.blockSignals(False);self.failure(str(error));return
        self.search.clear();self.scan();self.transition.setEnabled(self.options['media']=='pictures')

    def change_transition(self):
        try:
            value={**self.options,'transition':self.transition.currentData()}; self.options=library.save(value,self.options,fields=('transition',))
        except (OSError,ValueError) as error:
            self.transition.blockSignals(True); self.transition.setCurrentIndex(self.transition.findData(self.options['transition'])); self.transition.blockSignals(False); self.failure(str(error))

    def set_busy(self, value):
        self.busy=value
        for widget in (self.carousel,self.hidden_dock,self.apply,self.play,self.search,self.collection,self.media,self.folder_button,self.transition,self.previous,self.next): widget.setEnabled(not value)
        self.transition.setEnabled(not value and self.options['media']=='pictures')
        if self.presentation: self.presentation.set_busy(value)

    def choose(self, picture):
        if self.busy or not picture: return
        self.pause(); self.set_busy(True); self.status.setText(tr_ui('Reading your displays…'))
        if self.preview:
            self.pick_screen(picture,(sample_monitors(),{})); return
        self.jobs.run(lambda:(settings.display_models(settings.monitors()),backend.read_wallpapers()),lambda result:self.pick_screen(picture,result),self.failure)

    def pick_screen(self, picture, result):
        models,current=result; screens=library.active_screens(models)
        if not screens: self.failure('No active display was found. Connect a display and try again.'); return
        if len(screens)==1: self.begin_apply(picture,screens[0],current); return
        self.dialog=ScreenPicker(models,current,picture,self.thumbnails,self)
        accepted=self.dialog.exec()==QDialog.DialogCode.Accepted; selected=self.dialog.selected; self.dialog=None
        if accepted: self.begin_apply(picture,selected,current)
        else: self.set_busy(False); self.status.setText(tr_ui('Choose another image, or select a display when you are ready.'))

    def begin_apply(self, picture, monitor, current):
        if self.preview: self.set_busy(False); self.status.setText(tr_ui('Preview · Wallpaper would be applied to ')+monitor['name']); return
        if Path(picture.path).suffix.lower() in library.VIDEO_EXTENSIONS:
            from wallpaper import video
            self.status.setText(tr_ui('Starting video on ')+monitor['name']+'…')
            self.jobs.run(lambda:video.apply(monitor['name'],picture.path,current,backend),lambda _:self.applied(),self.failure)
            return
        choice={'path':picture.path,'original':picture.path,'fit':'cover'}; self.status.setText(tr_ui('Preparing ')+monitor['name']+'…')
        style='none' if self.reduced_motion else self.options['transition']
        self.jobs.run(lambda:transitions.prepare(monitor,current.get(monitor['name'],{}),choice,style),
                      lambda overlay:self.prepared(overlay,monitor,choice,current),self.failure,
                      discard=lambda overlay:overlay.close() if overlay else None)

    def prepared(self, overlay, monitor, choice, current):
        self.hide()
        self.jobs.run(lambda:transitions.commit(overlay,lambda:backend.apply_wallpapers({monitor['name']:choice},current)),lambda _:self.applied(),self.failure)

    def applied(self):
        self.set_busy(False); self.close()

    def failure(self, message):
        self.set_busy(False); self.status.setText(message); self.status.setToolTip(message)
        if not self.isVisible(): self.show(); self.raise_(); self.activateWindow()

    def eventFilter(self, watched, event):
        if self.isVisible() and event.type() in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress):
            belongs = watched is self or watched is self.windowHandle() or (
                isinstance(watched, QWidget) and self.isAncestorOf(watched))
            if belongs and event.key() == Qt.Key.Key_Escape:
                if self.hidden_dock.drag_path or isinstance(QApplication.activePopupWidget(),QMenu): return False
                event.accept()
                if event.type() == QEvent.Type.KeyPress: self.escape()
                return True
        return super().eventFilter(watched, event)

    def escape(self):
        if self.dialog: self.dialog.reject()
        elif not self.busy: self.close()

    def closeEvent(self, event):
        if self.busy: event.ignore(); return
        self.finish_flight(); self.hidden_dock.stop(); self.carousel.reflow.stop()
        self.pause(); self.background_animation.stop(); self.carousel.animation.stop(); event.accept()
        if self.preview or not ram_cache.enabled('wallpaper'):
            self.cancel_scan.set(); QApplication.instance().quit()

    def release_if_idle(self):
        if self.isVisible() or self.busy or self.dialog or QApplication.activeModalWidget(): return
        self.cancel_scan.set()
        QApplication.instance().quit()

    def shutdown(self):
        QApplication.instance().removeEventFilter(self)
        self.finish_flight(); self.hidden_dock.stop(); self.carousel.reflow.stop()
        self.cancel_scan.set(); self.pause(); self.background_animation.stop(); self.carousel.animation.stop()
        # Let any wallpaper transaction finish before tearing down its Qt owner.
        self.jobs.shutdown(); self.thumbnails.jobs.shutdown(cancel_queued=True)
        self.hidden_dock.thumbnails.jobs.shutdown(cancel_queued=True)


STYLE = '''
QWidget {font:13px "Noto Sans"; color:#d4e8f4;}
QWidget#wallpaperBrowser {background:transparent;}
QLabel {background:transparent;}
QLabel#hero {font-size:34px;font-weight:700;}
QLabel#subtitle {font-size:15px;color:#93abc0;}
QLabel#eyebrow {font-size:10px;font-weight:600;color:#7dcfff;}
QLabel#imageTitle {font-size:20px;font-weight:600;}
QLabel#sectionTitle {font-size:23px;font-weight:600;}
QLabel#muted {color:#93abc0;font-size:12px;}
QLabel#error {color:#ee8196;}
QFrame#wallpaperToolbar {background:#192530;border:1px solid #344859;border-radius:16px;}
QPushButton,QComboBox,QLineEdit {padding:10px 14px;min-height:20px;border-radius:10px;}
QPushButton#primary {background:#39a9ff;color:#07121a;font-weight:600;}
'''


def sample_monitors():
    return [dict(name='DP-1',label='Main display',number=1,width=2560,height=1440,x=0,y=0,scale=1,transform=0,enabled=True,mirror=''),
            dict(name='DP-2',label='Portrait display',number=2,width=1920,height=1080,x=2560,y=-240,scale=1,transform=1,enabled=True,mirror='')]


def place(window):
    from launcher.placement import selected_monitor
    monitors=json.loads(settings.ctl('-j','monitors')); cursor=json.loads(settings.ctl('-j','cursorpos')); monitor=selected_monitor(monitors,cursor)
    w,h=monitor['width']/monitor['scale'],monitor['height']/monitor['scale']
    if monitor.get('transform',0)%2: w,h=h,w
    left,top,right,bottom=monitor.get('reserved') or (0,0,0,0)
    width=max(640,min(1700,round((w-left-right)*.96))); height=max(520,min(1040,round((h-top-bottom)*.94)))
    width=min(width,round(w-left-right)); height=min(height,round(h-top-bottom))
    x=round(left+(w-left-right-width)/2); y=round(top+(h-top-bottom-height)/2)
    values={'monitor':int(monitor['id']),'size':f'{width} {height}','move':f'{x} {y}'}
    rule = 'fusion-wallpaper-overlay' if window.floating else 'fusion-wallpaper-browser'
    if window.floating:
        # Own the first-map rectangle: ordinary window memory must not restore
        # an accidental move/resize. Also update personally merged old profiles.
        values.update(tag='+fusion-placement-owned', decorate='off', border_size=0,
                      no_blur='on', no_shadow='on', no_glow='on')
    reply=settings.ctl('--batch',';'.join(f'keyword windowrule[{rule}]:{key} {value}' for key,value in values.items()))
    if any(line.strip()!='ok' for line in reply.splitlines() if line.strip()): raise ValueError('Could not position the wallpaper browser: '+reply)
    window.fit_layout(width,height); window.resize(width,height)
    window.monitor_name=monitor['name']
    try: window.reduced_motion=json.loads(settings.ctl('-j','getoption','animations:enabled')).get('int')==0
    except (OSError,ValueError): pass
    window.carousel.reduced_motion=window.reduced_motion


def request_focus(window):
    window.raise_(); window.activateWindow()
    # Wayland's activation request alone has no keyboard serial after IPC or
    # a global hotkey. Resolve and focus only this process's mapped window.
    previous=getattr(window,'activation',None)
    if previous: previous.cancel(); previous.deleteLater()
    window.activation=BarActivation(window); window.activation.start()


def show_browser(window):
    if window.floating:
        place(window)
        # Wayland position rules apply when mapping. Remap this one surface so
        # Show also recenters an already-open browser on the selected monitor.
        window.hide()
    window.show(); window.carousel.setFocus(); request_focus(window)


def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--preview'); parser.add_argument('--preview-monitors',action='store_true')
    parser.add_argument('--preload', action='store_true')
    parser.add_argument('--preview-style', choices=library.STYLES); parser.add_argument('--show', action='store_true'); args=parser.parse_args()
    if args.preview_style and not args.preview: parser.error('--preview-style requires --preview')
    app=QApplication(sys.argv[:1]); app.setApplicationName('xetal-wallpaper-browser'); app.setDesktopFileName('xetal-wallpaper-browser'); app.setQuitOnLastWindowClosed(False)
    runtime.install(app,STYLE); app.setWindowIcon(QIcon.fromTheme('preferences-desktop-wallpaper'))
    server=None; lifetime=None; lock=None; instance=None
    if not args.preview:
        if not os.environ.get('HYPRLAND_INSTANCE_SIGNATURE'): raise SystemExit('Open Wallpapers inside the Hyper Fusion session.')
        instance=Path(os.environ['XDG_RUNTIME_DIR'])/'hypr'/os.environ['HYPRLAND_INSTANCE_SIGNATURE']
        lock=(instance/'wallpaper-browser.lock').open('a')
        # Serialize startup only. A click arriving during login preload must
        # reach the prepared window instead of disappearing behind its lock.
        fcntl.flock(lock,fcntl.LOCK_EX)
        peer=QLocalSocket(); peer.connectToServer(str(instance/'wallpaper.sock'))
        if peer.waitForConnected(150):
            command=b'preload\n' if args.preload else b'show\n' if args.show else b'toggle\n'
            peer.write(command); peer.waitForBytesWritten(1000); return 0
    window=Browser(bool(args.preview), args.preview_style)
    if not args.preview:
        place(window)
        endpoint=str(instance/'wallpaper.sock'); QLocalServer.removeServer(endpoint); server=QLocalServer(app)
        server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        if not server.listen(endpoint): raise RuntimeError(server.errorString())
        lock.close(); lock=None
        def present():
            nonlocal window
            if window.busy: return
            if window.dialog:
                request_focus(window.dialog); return
            try:
                options = library.read()
                if options['style'] != window.style:
                    replacement = Browser()
                    try: place(replacement)
                    except Exception:
                        replacement.shutdown(); replacement.deleteLater(); raise
                    previous = window; window = replacement
                    previous.hide(); previous.shutdown(); previous.deleteLater()
                else:
                    rescan = any(options[key] != window.options[key] for key in ('folders', 'video_folders', 'media', 'bundled'))
                    window.options = options
                    window.media.blockSignals(True);window.media.setCurrentIndex(window.media.findData(options.get('media','pictures')));window.media.blockSignals(False)
                    window.transition.blockSignals(True); window.transition.setCurrentIndex(window.transition.findData(options['transition'])); window.transition.blockSignals(False)
                    if rescan: window.scan()
                    else: window.filter()
                show_browser(window)
            except (OSError, ValueError) as error: window.failure(str(error))
        def incoming():
            while server.hasPendingConnections():
                peer=server.nextPendingConnection()
                def read(peer=peer):
                    if not peer.canReadLine(): return
                    command = bytes(peer.readLine()).strip()
                    peer.write(b'ok\n'); peer.flush()
                    if command == b'show': present()
                    elif command == b'toggle' and not window.busy:
                        if window.isVisible(): window.close()
                        else: present()
                    elif command == b'release-if-idle': window.release_if_idle()
                    peer.disconnectFromServer()
                peer.readyRead.connect(read); peer.disconnected.connect(peer.deleteLater)
                if peer.bytesAvailable(): read()
        server.newConnection.connect(incoming)
        lifetime=QLocalSocket(app); lifetime.connectToServer(str(instance/'.socket2.sock')); lifetime.readyRead.connect(lambda:lifetime.readAll()); lifetime.disconnected.connect(app.quit)
        signal.signal(signal.SIGTERM,lambda *_:app.quit()); signal.signal(signal.SIGINT,lambda *_:app.quit())
        heartbeat=QTimer(app); heartbeat.timeout.connect(lambda: window.release_if_idle() if not ram_cache.enabled('wallpaper') else None); heartbeat.start(500)
    if not args.preload:
        window.show(); window.carousel.setFocus()
    if args.preview:
        def capture():
            if args.preview_monitors:
                current={m['name']:{'path':window.pictures[i].path} for i,m in enumerate(sample_monitors())}
                dialog=ScreenPicker(sample_monitors(),current,window.pictures[3],window.thumbnails,window); dialog.show()
                QTimer.singleShot(600,lambda:(dialog.grab().save(args.preview),app.quit()))
            else: window.grab().save(args.preview); app.quit()
        QTimer.singleShot(1800,capture)
    try: return app.exec()
    finally:
        window.hide()
        window.shutdown()
        if server: server.close()
        if lock: lock.close()
        # Destroy animated widgets while Qt and its Python callbacks are alive.
        window.deleteLater(); QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


if __name__=='__main__': raise SystemExit(main())
