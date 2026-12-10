"""Theme controls with a wallpaper preview for every physical display."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from language.fusion_language import tr as tr_ui
from theme.live_edits import LiveSettingsPage
import copy
from collections import deque
from PyQt6.QtCore import Qt,QRectF,QTimer,pyqtSignal
from PyQt6.QtGui import QPixmap,QImageReader,QPainter,QPainterPath,QColor,QPen,QFont
from PyQt6.QtWidgets import (QApplication,QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QLayout,QLabel,QComboBox,QPushButton,QFileDialog,QMessageBox,QFrame,QScrollArea,QCheckBox,QSlider,QSizePolicy)
sys.path.insert(0,str(Path(__file__).resolve().parent))
import backend
import runtime
import wallpaper_sets
import draft as theme_draft
from image_picker import ImagePicker
import desktop_settings as settings
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from effects.burn.page import WindowEffectsPage
from cursors.page import CursorsPage
from icon_themes.page import IconsPage
from sounds.page import SoundsPage
from file_jobs.page import FileTransferPage
from switcher.page import TaskSwitcherPage
from wallpaper.page import SelectorSettings
from identity import ProfileCard,launcher_background_path
from design_preview import DesktopPreview
from gallery import DesignPage
from preset_page import LayoutPage,CustomPage,ComponentDialog
from mix_page import MixMatchPage
import presets
import layouts
from wrapping_tabs import WrappingTabs
from launcher_surfaces import DEFAULTS,StripImage,paint_group,paint_tile
from launcher_labels import positions as label_positions


def label(text,name=''):
    result=QLabel(text); result.setObjectName(name); result.setWordWrap(True); return result


def button(text,callback,primary=False):
    result=QPushButton(text); result.clicked.connect(callback)
    if primary: result.setObjectName('primary')
    return result


class MonitorPictures(QWidget):
    selected=pyqtSignal(str)
    def __init__(self):
        super().__init__(); self.models=[]; self.wallpapers={}; self.current=''; self.boxes={}; self.pixmaps={}
        self.setMinimumHeight(265); self.setCursor(Qt.CursorShape.PointingHandCursor)
    def pixmap(self,path):
        if path not in self.pixmaps:
            reader=QImageReader(path); size=reader.size()
            if size.width()>1600 or size.height()>1600: reader.setScaledSize(size.scaled(1600,1600,Qt.AspectRatioMode.KeepAspectRatio))
            reader.setAutoTransform(True); self.pixmaps[path]=QPixmap.fromImage(reader.read())
        return self.pixmaps[path]
    def paintEvent(self,event):
        painter=QPainter(self); painter.setRenderHint(QPainter.RenderHint.Antialiasing); painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setBrush(runtime.qcolor('#0b121d')); painter.setPen(QPen(runtime.qcolor('#344859'))); painter.drawRoundedRect(QRectF(self.rect()).adjusted(1,1,-1,-1),14,14)
        self.boxes={}; models=[m for m in self.models if m['enabled'] and not m['mirror']]
        if not models:
            painter.setPen(runtime.qcolor('#afbed0')); painter.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,'Connect a display to preview its wallpaper'); return
        left=min(m['x'] for m in models); top=min(m['y'] for m in models)
        right=max(m['x']+settings.logical_size(m)[0] for m in models); bottom=max(m['y']+settings.logical_size(m)[1] for m in models)
        scale=min((self.width()-64)/(right-left),(self.height()-96)/(bottom-top))
        ox=(self.width()-(right-left)*scale)/2; oy=(self.height()-(bottom-top)*scale)/2-10
        for m in models:
            width,height=settings.logical_size(m)
            box=QRectF(ox+(m['x']-left)*scale+3,oy+(m['y']-top)*scale,width*scale-6,height*scale-6)
            self.boxes[m['name']]=box; selected=not self.current or self.current==m['name']
            path=QPainterPath(); path.addRoundedRect(box,8,8); painter.save(); painter.setClipPath(path); painter.fillRect(box,runtime.qcolor('#080c12'))
            item=self.wallpapers.get(m['name'],{}); image=self.pixmap(item.get('path',''))
            if not image.isNull():
                fit=item.get('fit','cover')
                if fit=='tile': painter.drawTiledPixmap(box,image)
                elif fit=='fill': painter.drawPixmap(box,image,QRectF(image.rect()))
                else:
                    ratio=max(box.width()/image.width(),box.height()/image.height()) if fit=='cover' else min(box.width()/image.width(),box.height()/image.height())
                    target=QRectF(0,0,image.width()*ratio,image.height()*ratio); target.moveCenter(box.center()); painter.drawPixmap(target,image,QRectF(image.rect()))
            else:
                painter.setPen(runtime.qcolor('#acbed1')); painter.drawText(box,Qt.AlignmentFlag.AlignCenter,'No saved wallpaper')
            painter.setBrush(runtime.qcolor(7,18,29,210)); painter.setPen(Qt.PenStyle.NoPen)
            badge=QRectF(box.x()+8,box.y()+8,30,28); painter.drawRoundedRect(badge,7,7)
            painter.setPen(runtime.qcolor('#ffffff')); painter.setFont(QFont(runtime.ui_font(),12,QFont.Weight.Bold)); painter.drawText(badge,Qt.AlignmentFlag.AlignCenter,str(m['number']))
            painter.restore(); painter.setBrush(Qt.BrushStyle.NoBrush); painter.setPen(QPen(runtime.qcolor('#7ce8d6' if selected else '#506379'),2.5 if selected else 1))
            painter.drawRoundedRect(box,8,8)
            painter.setFont(QFont(runtime.ui_font(),10,QFont.Weight.DemiBold)); painter.setPen(runtime.qcolor('#d4e8f4'))
            painter.drawText(QRectF(box.x()-8,box.bottom()+8,box.width()+16,25),Qt.AlignmentFlag.AlignCenter,m['name'])
    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:
            for name,rect in self.boxes.items():
                if rect.contains(event.position()): self.selected.emit(name); break


class WallpapersPage(LiveSettingsPage):
    def __init__(self,async_run,filename=''):
        super().__init__(); self.async_run=async_run; self.filename=filename; self.models=[]; self.baseline={}; self.draft={}
        self.busy=False; self.loading=False; self.dirty=False
        root=QVBoxLayout(self); root.setContentsMargins(16,16,16,16)
        self.selector=SelectorSettings(async_run); root.addWidget(self.selector)
        root.addWidget(label(tr_ui('Your screens, your backdrop'),'brand'))
        root.addWidget(label(tr_ui('Click a screen to set its wallpaper, or choose All displays. The preview follows your monitor arrangement.'),'muted'))
        self.canvas=MonitorPictures(); self.canvas.selected.connect(self.select); root.addWidget(self.canvas,1)
        self.filename_label=label(tr_ui('Current wallpapers appear on each display.'),'muted'); root.addWidget(self.filename_label)
        row=QHBoxLayout(); self.choose=button(tr_ui('Choose image…'),self.choose_image); row.addWidget(self.choose)
        self.set_choice=QComboBox();self.set_choice.setAccessibleName(tr_ui('Wallpaper theme set'))
        self.set_choice.setPlaceholderText(tr_ui('Wallpaper theme set'))
        self.bundled_designs = {}
        for style, paths in wallpaper_sets.catalog(runtime.ROOT.parent/'wallpaper').items():
            self.set_choice.addItem(runtime.DESIGNS.get(style,style),style)
            self.bundled_designs.update((str(path), style) for path in paths)
        self.set_choice.setCurrentIndex(-1)
        row.addWidget(self.set_choice)
        self.set_choice.activated.connect(self.stage_theme_set)
        self.monitor=QComboBox(); self.monitor.currentIndexChanged.connect(self.sync); row.addWidget(self.monitor,1)
        self.fit=QComboBox()
        for title,value in [('Fill screen','cover'),('Fit whole image','contain'),('Stretch','fill'),('Tile','tile')]: self.fit.addItem(tr_ui(title),value)
        self.fit.activated.connect(self.change_fit); row.addWidget(self.fit); root.addLayout(row)
        bottom=QHBoxLayout(); self.status=label('','muted'); bottom.addWidget(self.status,1)
        self.reload=button(tr_ui('Reload'),lambda:self.refresh(True)); bottom.addWidget(self.reload)
        self.discard=button(tr_ui('Discard'),self.reset); bottom.addWidget(self.discard)
        self.apply=button(tr_ui('Apply wallpaper'),self.save,True); bottom.addWidget(self.apply); root.addLayout(bottom); self.update_state()
    def refresh(self,force=False):
        if self.busy or (self.dirty and not force): return
        if self.dirty and QMessageBox.question(self,tr_ui('Discard wallpaper edits?'),tr_ui('Discard the wallpaper preview and reload?'),
            QMessageBox.StandardButton.Discard|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)!=QMessageBox.StandardButton.Discard: return
        self.busy=True; self.update_state(); self.status.setText(tr_ui('Reading current wallpapers…'))
        self.async_run(lambda:(settings.display_models(settings.monitors()),backend.read_wallpapers()),self.loaded,self.failed)
    def loaded(self,result):
        models,self.baseline=result; self.models=wallpaper_sets.screens(models); self.draft={}; self.busy=False; self.loading=True
        selected=self.monitor.currentData(); self.monitor.clear(); self.monitor.addItem(tr_ui('All displays'),'')
        for m in self.models:
            self.monitor.addItem(f"{m['number']} · {m['name']} · {m['label']}", m['name'])
        if selected is None or self.monitor.findData(selected) < 0:
            selected = next((m['name'] for m in self.models if m.get('primary')),
                            self.models[0]['name'] if self.models else '')
        self.monitor.setCurrentIndex(self.monitor.findData(selected)); self.loading=False
        self.canvas.models=self.models; self.sync(); self.update_state(); self.status.setText(tr_ui('Wallpapers are saved per theme and per monitor. Switching themes restores its own set.'))
        if self.filename:
            filename,self.filename=self.filename,''; self.stage_image(filename)
    def targets(self):
        name=self.monitor.currentData()
        return [name] if name else [m['name'] for m in self.models]
    def effective(self): return {**self.baseline,**self.draft}
    def select(self,name): self.monitor.setCurrentIndex(self.monitor.findData(name))
    def sync(self,*_):
        if self.loading:return
        self.loading=True; self.canvas.current=self.monitor.currentData() or ''; data=self.effective(); targets=self.targets()
        designs = {self.bundled_designs.get(data.get(name, {}).get('original') or data.get(name, {}).get('path')) for name in targets}
        self.set_choice.setCurrentIndex(self.set_choice.findData(designs.pop()) if len(designs)==1 else -1)
        item=data.get(targets[0],{}) if targets else {}; self.fit.setCurrentIndex(max(0,self.fit.findData(item.get('fit','cover'))))
        if len(targets)==1:
            path=item.get('original') or item.get('path',''); self.filename_label.setText(Path(path).name if path else tr_ui('Choose an image for this display.')); self.filename_label.setToolTip(path)
        else: self.filename_label.setText(tr_ui('All displays'))
        self.loading=False; self.canvas.wallpapers=data; self.canvas.update()
    def choose_image(self):
        filename=ImagePicker.choose(self,'Choose a wallpaper',str(Path.home()/'Pictures'),'Images (*.png *.jpg *.jpeg *.webp *.bmp)',self.async_run)
        if filename:self.stage_image(filename)
    def stage_image(self,filename):
        try:
            if self.canvas.pixmap(filename).isNull(): raise ValueError('This image could not be read.')
            for target in self.targets(): self.draft[target]={'path':str(Path(filename).resolve()),'original':str(Path(filename).resolve()),'fit':self.fit.currentData()}
            self.sync(); self.update_state()
        except Exception as exc:self.status.setText(str(exc))
    def stage_theme_set(self,*_):
        if self.busy:return
        try:choices=wallpaper_sets.bundled(runtime.ROOT.parent/'wallpaper',self.set_choice.currentData(),self.models)
        except (OSError,ValueError) as error:self.status.setText(str(error));return
        choices = {name: choices[name] for name in self.targets() if name in choices}
        if any(self.canvas.pixmap(item['path']).isNull() for item in choices.values()):
            self.status.setText(tr_ui('A theme wallpaper could not be read. Reinstall the included artwork.'));return
        self.draft.update(choices);self.sync();self.update_state()
    def change_fit(self,*_):
        if self.loading or self.busy:return
        effective=self.effective()
        for target in self.targets():
            if target in effective:self.draft[target]={**effective[target],'fit':self.fit.currentData()}
        self.sync(); self.update_state()
    def update_state(self):
        self.draft={k:v for k,v in self.draft.items() if v!=self.baseline.get(k)}
        self.dirty=bool(self.draft)
        for w in (self.choose, self.set_choice, self.monitor, self.fit, self.canvas):
            w.setEnabled(bool(self.models) and not self.busy)
        self.reload.setEnabled(not self.busy)
        self.apply.setEnabled(self.dirty and not self.busy); self.discard.setEnabled(self.dirty and not self.busy)
        self.live_edit_changed()
    def reset(self):self.draft={};self.sync();self.update_state()
    def save(self):
        if self.busy or not self.dirty:return
        draft,expected=copy.deepcopy(self.draft),copy.deepcopy(self.baseline)
        self.busy=True;self.update_state();self.status.setText(tr_ui('Applying wallpapers…'))
        self.async_run(lambda:backend.apply_wallpapers(draft,expected),self.saved,self.failed)
    def saved(self,state):self.baseline=state;self.busy=False;self.reset();self.status.setText(tr_ui('Wallpapers applied and saved for future logins.'))
    def failed(self,message):self.busy=False;self.reset();self.status.setText(message)


class BackgroundPreview(QWidget):
    def __init__(self):
        super().__init__();self.setFixedSize(144,92);self.path=None;self.picture=QPixmap();self.enabled=False
    def refresh(self,choice,enabled):
        path=launcher_background_path(choice=choice) if enabled else None
        self.enabled=enabled
        if path!=self.path:
            self.path=path;self.picture=QPixmap()
            if path:
                reader=QImageReader(str(path));reader.setAutoTransform(True)
                size=reader.size()
                if size.isValid():reader.setScaledSize(size.scaled(288,184,Qt.AspectRatioMode.KeepAspectRatio))
                self.picture=QPixmap.fromImage(reader.read())
        self.update()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        box=QRectF(self.rect()).adjusted(.5,.5,-.5,-.5);colors=runtime.colors()
        p.setBrush(QColor(colors['Base']));p.setPen(Qt.PenStyle.NoPen);p.drawRoundedRect(box,10,10)
        if not self.picture.isNull():DesktopPreview.picture(p,self.picture,box,10)
        else:
            p.setPen(QColor(colors['PlaceholderText']));p.drawText(box,Qt.AlignmentFlag.AlignCenter,'No preview' if self.enabled else 'Theme background')
        p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(QColor(colors['Midlight']),1));p.drawRoundedRect(box,10,10)


class SurfacePreview(QWidget):
    def __init__(self):
        super().__init__();self.setMinimumSize(330,188);self.setMaximumWidth(426)
        self.artwork=DesktopPreview();self.options=dict(DEFAULTS['modern']);self.design='modern';self.mode='dark'
        self.labels=runtime.launcher_labels();self.visibility=runtime.launcher_background_visibility()
        self.strip_image=StripImage(self);self.strip_image.changed.connect(self.update)
    def refresh(self,style,mode,options,background,backdrop,labels=None,visibility=None):
        self.design=style;self.mode=mode;self.options=dict(options)
        self.labels=labels if labels is not None else runtime.launcher_labels()
        self.visibility=visibility if visibility is not None else runtime.launcher_background_visibility()
        self.artwork.refresh(background=background,enabled=backdrop)
        self.strip_image.load(options['group_image']);self.strip_image.set_enabled(options['group_opacity']>0)
        self.update()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        colors=runtime.colors(self.mode,self.design);box=QRectF(self.rect()).adjusted(1,1,-1,-1)
        radius=3 if self.design=='shadowedge' else 24 if self.design=='candycloud' else 3 if self.design=='obsidianforge' else 2 if self.design=='porcelainink' else 12
        p.setBrush(QColor(colors['Window']));p.setPen(QPen(QColor(colors['Midlight']),1));p.drawRoundedRect(box,radius,radius)
        if self.artwork.show_background and not self.artwork.background.isNull():
            DesktopPreview.picture(p,self.artwork.background,box,radius)
            shade=QColor(colors['Window']);shade.setAlpha(round(255*(1-self.visibility/100)))
            p.setBrush(shade);p.drawRoundedRect(box,radius,radius)
        navigation=QRectF(10,12,76,160)
        paint_group(p,navigation,colors,self.design,self.options['sidebar_opacity'])
        p.setFont(QFont(runtime.ui_font(),7));p.setPen(QColor(colors['Text']))
        for row,title in enumerate(('★ Favorites','▦ All apps','⌘ Media','▱ Files','⚙ Settings','⏻ Power')):
            p.drawText(QRectF(16,16+row*25,66,22),Qt.AlignmentFlag.AlignVCenter,title)
        strip=QRectF(96,12,self.width()-106,34)
        paint_group(p,strip,colors,self.design,self.options['group_opacity'],self.strip_image.frame)
        p.setFont(QFont(runtime.ui_font(),10,QFont.Weight.DemiBold));p.setPen(QColor(colors['Text']))
        p.drawText(strip.adjusted(8,0,-8,0),Qt.AlignmentFlag.AlignVCenter,'⠿  Favorites')
        p.drawText(strip.adjusted(8,0,-8,0),Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,'⋯')
        width=(self.width()-126)/3
        for index,title in enumerate(('Files','Browser','Terminal')):
            tile=QRectF(96+index*(width+10),54,width,118)
            paint_tile(p,tile,colors,self.design,self.mode,self.options['tile_opacity'],selected=index==0)
            picture=self.artwork.icons[index]
            p.setFont(QFont(runtime.ui_font(),9))
            icon_y,name_y,hotkey_y=label_positions(tile.height(),self.labels['names'],self.labels['hotkeys'],p.fontMetrics().height())
            if not picture.isNull():p.drawPixmap(QRectF(tile.center().x()-19,tile.y()+icon_y,38,38),picture,QRectF(picture.rect()))
            p.setPen(QColor(colors['Text']));p.setFont(QFont(runtime.ui_font(),9))
            if name_y is not None:p.drawText(QRectF(tile.x()+3,tile.y()+name_y,tile.width()-6,31),Qt.AlignmentFlag.AlignHCenter|Qt.AlignmentFlag.AlignTop,title)
            p.setPen(QColor(colors['PlaceholderText']));p.setFont(QFont(runtime.ui_font(),8))
            if hotkey_y is not None:p.drawText(QRectF(tile.x()+3,tile.y()+hotkey_y,tile.width()-6,16),Qt.AlignmentFlag.AlignHCenter|Qt.AlignmentFlag.AlignTop,'No hotkey')


class StartMenuPage(QWidget):
    def __init__(self,owner):
        super().__init__();self.owner=owner
        outer=QVBoxLayout(self);outer.setContentsMargins(0,0,0,0)
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff);outer.addWidget(scroll)
        body=QWidget();scroll.setWidget(body)
        root=QVBoxLayout(body);root.setContentsMargins(6,12,6,6);root.setSpacing(16)
        root.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        menu=QHBoxLayout();menu.addWidget(label(tr_ui('Start menu style'),'section'));menu.addStretch()
        owner.launcher_style=QComboBox();owner.launcher_style.setAccessibleName(tr_ui('Start menu style'))
        for value,title in runtime.LAUNCHER_STYLES.items():owner.launcher_style.addItem(title,value)
        owner.launcher_style.setCurrentIndex(owner.launcher_style.findData(owner.baseline[-1]))
        owner.launcher_style.setMinimumWidth(220);menu.addWidget(owner.launcher_style);root.addLayout(menu)
        root.addWidget(label(tr_ui('Mix any Start menu with your desktop theme. Follow desktop theme keeps them matched.'),'muted'))
        background=QHBoxLayout();background.setSpacing(16)
        self.background_preview=BackgroundPreview();background.addWidget(self.background_preview)
        background_controls=QVBoxLayout();background_controls.setSpacing(5)
        title=QHBoxLayout();title.addWidget(label(tr_ui('Apps background'),'section'))
        self.background_source=label('','muted');title.addWidget(self.background_source);title.addStretch();background_controls.addLayout(title)
        self.wallpaper=QCheckBox(tr_ui('Show background image'));self.wallpaper.setChecked(owner.backdrop)
        self.wallpaper.setToolTip(tr_ui('Show your chosen image behind the entire Apps menu in any design.'))
        self.wallpaper.toggled.connect(owner.set_backdrop);background_controls.addWidget(self.wallpaper)
        actions=QHBoxLayout();actions.addWidget(button(tr_ui('Choose image…'),owner.choose_background))
        actions.addWidget(button(tr_ui('Use desktop wallpaper'),lambda:owner.set_background('')));actions.addStretch()
        background_controls.addLayout(actions)
        visibility_row=QHBoxLayout();visibility_row.addWidget(label(tr_ui('Background visibility')))
        self.visibility=QSlider(Qt.Orientation.Horizontal);self.visibility.setRange(0,100);self.visibility.setValue(owner.visibility)
        self.visibility.setAccessibleName(tr_ui('Background visibility'));self.visibility.setToolTip(tr_ui('Bring out the image behind Apps. 0% hides the image; 100% shows its full colors.'))
        self.visibility.valueChanged.connect(owner.set_visibility);visibility_row.addWidget(self.visibility,1)
        self.visibility_value=QLabel();self.visibility_value.setFixedWidth(40);visibility_row.addWidget(self.visibility_value)
        background_controls.addLayout(visibility_row);background.addLayout(background_controls,1);root.addLayout(background)
        labels=QHBoxLayout();labels.addWidget(label(tr_ui('Shortcut labels'),'section'));labels.addStretch()
        self.label_controls={}
        for key,title in [('names','Show shortcut names'),('hotkeys','Show hotkeys')]:
            check=QCheckBox(tr_ui(title));check.setChecked(owner.labels[key])
            check.toggled.connect(lambda enabled,k=key:owner.set_label(k,enabled));labels.addWidget(check);self.label_controls[key]=check
        root.addLayout(labels)
        root.addWidget(label(tr_ui('Applies to every Start menu style. Small tiles always show only their icon.'),'muted'))
        surface_heading=QHBoxLayout();surface_heading.addWidget(label(tr_ui('Apps backgrounds'),'section'))
        self.surface_style=label('','muted');self.surface_style.setWordWrap(False)
        self.surface_style.setToolTip(tr_ui('Each design remembers its own opacity and group-strip artwork.'))
        surface_heading.addWidget(self.surface_style);surface_heading.addStretch()
        surface_heading.addWidget(button(tr_ui('Reset surfaces'),owner.reset_surfaces));root.addLayout(surface_heading)
        surfaces=QHBoxLayout();surfaces.setSpacing(22);controls=QVBoxLayout();controls.setSpacing(8)
        self.opacity_controls={}
        for key,title in [('tile_opacity','Icon backgrounds'),('group_opacity','Group strips'),('sidebar_opacity','Left menu')]:
            row=QHBoxLayout();row.addWidget(label(tr_ui(title)));row.addStretch()
            value=QLabel();value.setFixedWidth(54);value.setAlignment(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter)
            value.setAccessibleName(title+tr_ui(' opacity'));row.addWidget(value);controls.addLayout(row)
            slider=QSlider(Qt.Orientation.Horizontal);slider.setRange(0,100);slider.setPageStep(10)
            slider.setAccessibleName(title+tr_ui(' opacity'));controls.addWidget(slider)
            slider.valueChanged.connect(lambda number,k=key:owner.set_surface(k,number))
            self.opacity_controls[key]=(slider,value)
        controls.addWidget(label(tr_ui('0% transparent · 100% opaque'),'muted'))
        row=QHBoxLayout();title=label(tr_ui('Group-strip background'));title.setWordWrap(False);row.addWidget(title)
        self.group_source=label('','muted');self.group_source.setWordWrap(False);row.addWidget(self.group_source);row.addStretch();controls.addLayout(row)
        row=QHBoxLayout();row.addWidget(button(tr_ui('Choose image or GIF…'),owner.choose_group_image))
        self.remove_group_image=button(tr_ui('Remove image'),lambda:owner.set_surface('group_image',''))
        row.addWidget(self.remove_group_image);row.addStretch();controls.addLayout(row)
        surfaces.addLayout(controls,1);self.surface_preview=SurfacePreview();surfaces.addWidget(self.surface_preview,1)
        root.addLayout(surfaces)
        self.profile=ProfileCard();self.profile.setMinimumHeight(140);self.profile.setMaximumHeight(160);root.addWidget(self.profile)
        controls=QHBoxLayout();controls.addWidget(label(tr_ui('Your profile image'),'muted'));controls.addStretch()
        controls.addWidget(button(tr_ui('Choose image or GIF…'),owner.choose_avatar))
        account=button(tr_ui('Use account picture'),lambda:owner.set_avatar('auto'))
        account.setToolTip(tr_ui('Use your Linux account’s profile picture, or the bundled Xetal image if none is set. This changes the avatar shown here; it does not edit your account picture.'))
        controls.addWidget(account)
        root.addLayout(controls);root.addStretch()
        self.refresh_background()
    def refresh_background(self):
        self.background_preview.refresh(self.owner.background,self.owner.backdrop)
        self.background_source.setText(tr_ui('Custom image') if self.owner.background else tr_ui('Desktop wallpaper'))
        self.visibility.blockSignals(True);self.visibility.setValue(self.owner.visibility);self.visibility.blockSignals(False)
        self.visibility.setEnabled(self.owner.backdrop);self.visibility_value.setText(str(self.owner.visibility)+'%')
        self.refresh_surfaces()
    def refresh_surfaces(self):
        style=self.owner.menu_design();options=self.owner.surfaces[style]
        self.surface_style.setText(runtime.DESIGNS[style]+tr_ui(' settings'))
        for key,(slider,value) in self.opacity_controls.items():
            slider.blockSignals(True);slider.setValue(options[key]);slider.blockSignals(False)
            value.setText(str(options[key])+'%')
        choice=options['group_image']
        self.group_source.setText(tr_ui('GIF background') if choice.lower().endswith('.gif') else tr_ui('Custom image') if choice else tr_ui('None'))
        self.group_source.setToolTip(choice);self.remove_group_image.setEnabled(bool(choice))
        self.surface_preview.refresh(style,self.owner.mode,options,self.owner.background,self.owner.backdrop,self.owner.labels,self.owner.visibility)
        for key,check in self.label_controls.items():
            check.blockSignals(True);check.setChecked(self.owner.labels[key]);check.blockSignals(False)
    def refresh(self):
        self.profile.refresh();self.profile.avatar.refresh(self.owner.avatar)
        self.refresh_background()


class ThemePage(QWidget):
    systemAudioRequested=pyqtSignal()
    def __init__(self,async_run,filename='',sounds_page=None):
        super().__init__(); self.async_run=async_run; self.applying=False; self.token=None
        self.apply_error = None
        self.pending_presets = deque()
        self.pending_edits = {}
        self.active_edit = None
        self.submitting_edit = None
        self.refresh_after_save = False
        self.edit_timer = QTimer(self)
        self.edit_timer.setSingleShot(True)
        self.edit_timer.timeout.connect(self.flush_edits)
        self.avatar=runtime.state().get('avatar','assets/account.gif')
        self.backdrop=runtime.launcher_wallpaper()
        self.background=runtime.launcher_background()
        self.surfaces=runtime.launcher_surfaces()
        self.labels=runtime.launcher_labels();self.visibility=runtime.launcher_background_visibility()
        self.baseline=theme_draft.current();self.layout_baseline=runtime.layout();self.marker_baseline=runtime.selection_marker()
        root=QVBoxLayout(self);root.setContentsMargins(18,16,18,16)
        heading=QHBoxLayout();brand=label(tr_ui('Theme & wallpaper'),'brand');brand.setWordWrap(False);heading.addWidget(brand);heading.addStretch()
        self.design, self.mode = self.baseline[:2]
        root.addLayout(heading)
        self.status=label(tr_ui('Choose your design and colors. Keep your apps, shortcuts and workspace just how you like them.'),'muted');root.addWidget(self.status)
        self.conflict_actions=QWidget();conflicts=QHBoxLayout(self.conflict_actions);conflicts.setContentsMargins(0,0,0,0)
        conflicts.addWidget(button(tr_ui('Keep my edits'),lambda:self.resolve_conflicts('edited')))
        conflicts.addWidget(button(tr_ui('Use saved values'),lambda:self.resolve_conflicts('saved')));conflicts.addStretch()
        self.conflict_actions.hide();root.addWidget(self.conflict_actions)
        self.tabs=WrappingTabs();self.wallpapers=WallpapersPage(self.component_job,filename);self.appearance=WindowEffectsPage(self.component_job)
        self.file_transfer=FileTransferPage(self.component_job)
        self.task_switcher=TaskSwitcherPage(self.component_job)
        self.cursors=CursorsPage(self.component_job)
        self.icons_page=IconsPage(self.component_job)
        # Audio owns the detailed sound editor; retain its draft guard because
        # applying a theme or a mix can also change the selected sound pack.
        self.sounds_page=sounds_page if sounds_page is not None else SoundsPage(self.component_job)
        if sounds_page is None:self.sounds_page.setParent(self);self.sounds_page.hide()
        self.design_page=DesignPage(self)
        self.layout_page=LayoutPage(self);self.custom_page=CustomPage(self)
        self.start_menu_page=StartMenuPage(self)
        self.mix_page=MixMatchPage(self)
        self.tabs.addTab(self.design_page,tr_ui('Presets'));self.tabs.addTab(self.mix_page,tr_ui('Mix && match'));self.tabs.addTab(self.layout_page,tr_ui('Design'));self.tabs.addTab(self.custom_page,tr_ui('Custom'));self.tabs.addTab(self.start_menu_page,tr_ui('Start Menu'))
        self.tabs.addTab(self.task_switcher,tr_ui('Task Switcher'));self.tabs.addTab(self.cursors,tr_ui('Cursors'))
        self.tabs.addTab(self.icons_page,tr_ui('Icons'))
        self.tabs.addTab(self.wallpapers,tr_ui('Wallpapers'));self.tabs.addTab(self.file_transfer,tr_ui('File Transfer'));self.tabs.addTab(self.appearance,tr_ui('Window effects'));root.addWidget(self.tabs,1)
        if filename:self.tabs.setCurrentWidget(self.wallpapers)
        self.launcher_style.currentIndexChanged.connect(self.changed)
        effects = self.appearance
        for page in (self.mix_page, self.wallpapers, self.cursors, effects.mouse, effects.cube,
                     effects.burn, effects.minimize, effects.wobbly, effects.appearance, effects.behavior):
            page.enable_live_edits(self.queue_edit, page.apply, page.discard, page.reload)
        for page in (self.file_transfer, self.task_switcher):
            page.enable_live_edits(self.queue_edit, page.apply, page.discard, page.reload_button)
        self.icons_page.enable_live_edits(self.queue_edit, self.icons_page.apply_button,
                                         self.icons_page.discard_button, self.icons_page.reload_button)
        if self.icons_page.load_error:
            self.icons_page.changed()
        self.tabs.currentChanged.connect(self.page_changed)
        effects.tabs.currentChanged.connect(self.page_changed)
        self.changed()
    def open_section(self, section):
        if section in ('minimize', 'cube'):
            self.tabs.setCurrentWidget(self.appearance)
            page = self.appearance.cube if section == 'cube' else self.appearance.minimize
            self.appearance.tabs.setCurrentWidget(page)
        elif section=='start-menu':
            self.tabs.setCurrentWidget(self.start_menu_page)

    def choice(self):
        return (self.design, self.mode, self.avatar, self.backdrop, self.background,
                copy.deepcopy(self.surfaces), dict(self.labels), self.visibility, self.launcher_style.currentData())

    def menu_design(self):
        style = self.launcher_style.currentData()
        return self.design if style == 'follow' else style

    def detail_dirty(self):
        return (self.choice() != self.baseline or self.layout_page.choice.currentData() != self.layout_baseline
                or self.layout_page.marker.currentData() != self.marker_baseline)

    @property
    def dirty(self):
        return self.detail_dirty() or any(page.dirty for page in self.editors())

    def editors(self):
        return (self.wallpapers, self.appearance, self.file_transfer, self.task_switcher,
                self.cursors, self.icons_page, self.mix_page)

    @property
    def working(self):
        return self.applying or self.sounds_page.busy or any(page.busy for page in self.editors())

    @property
    def busy(self):
        return self.working or self.active_edit is not None or bool(self.pending_edits or self.pending_presets)

    def queue_edit(self, page, ready):
        if self.active_edit is page:
            return
        if ready:
            self.pending_edits[page] = True
            self.edit_timer.start(250)
        else:
            self.pending_edits.pop(page, None)

    def page_changed(self, *_):
        if self.busy:
            self.refresh_after_save = True
            self.flush_edits()
        else:
            self.refresh()

    def flush_edits(self):
        self.edit_timer.stop()
        if self.apply_error is not None:
            return
        if self.working or self.active_edit is not None:
            if self.pending_edits or self.pending_presets or self.refresh_after_save:
                self.edit_timer.start(100)
            return
        if self.pending_edits:
            if QApplication.mouseButtons() & Qt.MouseButton.LeftButton:
                self.edit_timer.start(60)
                return
            page = next(iter(self.pending_edits))
            self.pending_edits.pop(page)
            self.active_edit = self.submitting_edit = page
            self.update_controls()
            try:
                if page is self:
                    self.save_details()
                else:
                    page.save()
            finally:
                # Validation or a conflict can stop a save before it starts a worker.
                if self.submitting_edit is page:
                    self.submitting_edit = self.active_edit = None
                    self.update_controls()
            return
        if self.pending_presets:
            self.apply_preset(*self.pending_presets.popleft())
            return
        if self.refresh_after_save:
            self.refresh_after_save = False
            self.refresh()

    def refresh(self):
        if not self.busy and not self.detail_dirty():
            self.reload_details()
        self.tabs.currentWidget().refresh()
        self.update_controls()

    def component_job(self, fn, done, failed):
        edit, self.submitting_edit = self.submitting_edit, None
        self.update_controls()

        def finish(callback, value, error=False):
            try:
                if edit is not None and not error:
                    self.status.setText(tr_ui('Changes save automatically.'))
                callback(value)
                if error and edit is not None:
                    # The backend retained or restored the saved settings. Read them
                    # back so the next edit starts with a current revision.
                    if edit is self:
                        self.reload_details()
                    else:
                        edit.dirty = False
                        edit.refresh(True)
                    self.status.setText(str(value))
            finally:
                if edit is not None:
                    self.active_edit = None
                self.update_controls()
        self.async_run(fn, lambda value: finish(done, value), lambda message: finish(failed, message, True))

    def read_saved(self):
        for _ in range(3):
            token = backend.theme_token()
            saved = theme_draft.current(), runtime.layout(), runtime.selection_marker()
            if token == backend.theme_token():
                return (*saved, token)
        raise ValueError('Theme settings are still changing. Try again in a moment.')

    def set_choice(self, value, layout, marker):
        (self.design, self.mode, self.avatar, self.backdrop, self.background, surfaces,
         labels, self.visibility, menu) = value
        self.surfaces, self.labels = copy.deepcopy(surfaces), dict(labels)
        for control, option in ((self.launcher_style, menu), (self.layout_page.choice, layout),
                                (self.layout_page.marker, marker)):
            control.blockSignals(True)
            control.setCurrentIndex(control.findData(option))
            control.blockSignals(False)
        check = self.start_menu_page.wallpaper
        check.blockSignals(True); check.setChecked(self.backdrop); check.blockSignals(False)
        self.design_page.refresh()
        self.layout_page.refresh()
        self.start_menu_page.refresh()

    def reload_details(self):
        try:
            self.baseline, self.layout_baseline, self.marker_baseline, self.token = self.read_saved()
        except (OSError, ValueError) as error:
            self.status.setText(str(error))
            return
        self.set_choice(self.baseline, self.layout_baseline, self.marker_baseline)

    def update_controls(self):
        if not hasattr(self, 'mix_page'):
            return
        writing = self.active_edit is not None or self.applying
        self.tabs.rows.setEnabled(not writing)
        self.tabs.stack.setEnabled(not writing or self.tabs.currentWidget() is self.design_page)
        if not writing and self.apply_error is None and (self.pending_edits or self.pending_presets or self.refresh_after_save) and not self.edit_timer.isActive():
            self.edit_timer.start(0)

    def changed(self, *_):
        if not hasattr(self, 'mix_page'):
            return
        self.start_menu_page.refresh_surfaces()
        self.queue_edit(self, self.detail_dirty() and self.conflict_actions.isHidden())

    def merged_details(self, prefer='edited'):
        saved, layout, marker, token = self.read_saved()
        choice, conflicts = theme_draft.merge(self.baseline, self.choice(), saved, prefer)
        def merge_control(control, old, current, title):
            edited = control.currentData()
            if edited == old:
                return current
            if current != old and current != edited:
                conflicts.append(tr_ui(title))
                if prefer == 'saved':
                    return current
            return edited
        chosen_layout = merge_control(self.layout_page.choice, self.layout_baseline, layout, 'Navigation & controls')
        chosen_marker = merge_control(self.layout_page.marker, self.marker_baseline, marker, 'Selection marker')
        return saved, layout, marker, token, choice, chosen_layout, chosen_marker, conflicts

    def resolve_conflicts(self, prefer):
        saved, layout, marker, self.token, choice, chosen_layout, chosen_marker, _ = self.merged_details(prefer)
        self.baseline, self.layout_baseline, self.marker_baseline = saved, layout, marker
        self.set_choice(choice, chosen_layout, chosen_marker)
        self.conflict_actions.hide()
        self.status.setText(tr_ui('Changes save automatically.'))
        self.changed()

    def save_details(self):
        try:
            saved, layout, marker, token, choice, chosen_layout, chosen_marker, conflicts = self.merged_details()
            if conflicts:
                self.status.setText(tr_ui('Also changed in another window: ') + ', '.join(conflicts) + tr_ui('. Choose which values to keep.'))
                self.conflict_actions.show()
                return
            design, mode, avatar, backdrop, background, surfaces, labels, visibility, menu = choice
            theme = dict(design=design, mode=mode, avatar=avatar, launcher_wallpaper=backdrop,
                         launcher_background=background, launcher_surfaces=surfaces, launcher_labels=labels,
                         launcher_background_visibility=visibility, launcher_style=menu,
                         layout=chosen_layout, selection_marker=chosen_marker)
            selected = set()
            if choice[2] != saved[2]: selected.add('avatar')
            if choice[3:] != saved[3:]: selected.add('launcher')
            if chosen_layout != layout: selected.add('layout')
            if chosen_marker != marker: selected.add('selection')
            if not selected:
                self.reload_details()
                return
            target = {'version': 1, 'theme': theme}
            self.component_job(lambda: backend.apply_components(target, selected, token),
                               lambda _: self.reload_details(), self.status.setText)
        except (OSError, ValueError) as error:
            self.status.setText(str(error))

    def set_surface(self,key,value):
        self.surfaces[self.menu_design()][key]=value
        self.changed()
    def set_label(self,key,value):
        self.labels[key]=value;self.changed()
    def set_visibility(self,value):
        self.visibility=value;self.start_menu_page.refresh_background();self.changed()
    def reset_surfaces(self):
        style=self.menu_design();self.surfaces[style]=dict(DEFAULTS[style]);self.changed()
    def choose_group_image(self):
        filename=ImagePicker.choose(self,'Choose group-strip image or GIF',str(Path.home()/'Pictures'),
            'Images (*.gif *.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff *.avif);;All files (*)',self.async_run)
        if filename:
            options=self.surfaces[self.menu_design()]
            options['group_image']=filename
            if options['group_opacity']==0:options['group_opacity']=100
            self.changed()
    def set_avatar(self,choice):
        self.avatar=choice;self.start_menu_page.refresh();self.changed()
    def set_backdrop(self,enabled):
        self.backdrop=enabled;self.start_menu_page.refresh_background();self.changed()
    def set_background(self,choice):
        self.background=choice;self.backdrop=True
        self.start_menu_page.wallpaper.setChecked(True);self.start_menu_page.refresh_background();self.changed()
    def choose_background(self):
        filename=ImagePicker.choose(self,'Choose Apps background',str(Path.home()/'Pictures'),
            'Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif *.tif *.tiff *.avif);;All files (*)',self.async_run)
        if filename:self.set_background(filename)
    def choose_avatar(self):
        picker=ImagePicker(self,'Choose profile image or GIF',str(Path.home()/'Pictures'),'Images (*.gif *.png *.jpg *.jpeg *.webp)',self.async_run)
        if picker.exec() and picker.selectedFiles():self.set_avatar(picker.selectedFiles()[0])
    def select_preset(self, design):
        self.request_preset(design, None)

    def apply_custom(self, item):
        self.request_preset(None, item)

    def request_preset(self, design, custom):
        name = custom['name'] if custom else runtime.DESIGNS[design]
        if not self.conflict_actions.isHidden():
            return
        try:
            # A preceding edit may still be writing. Build the final target from
            # its committed state once it finishes. The chooser can open now.
            if self.busy:
                active_design, active_mode, expected = self.design, self.mode, None
            else:
                saved, _, _, expected = self.read_saved()
                active_design, active_mode = saved[:2]
            mode = (custom['config']['theme']['mode'] if custom else
                    active_mode if design == active_design else runtime.designs.DEFAULT_MODES[design])
            available = custom['config'] if custom else presets.COMPONENTS
            dialog = ComponentDialog(name, mode, available, self)
            if self.sounds_page.dirty:
                box = dialog.checks['sounds']
                box.setChecked(False)
                box.setEnabled(False)
                box.setToolTip(tr_ui('Apply or discard pending Theme or System Audio edits before applying a preset.'))
            try:
                if dialog.exec() and dialog.selection():
                    self.pending_presets.append((design, custom, dialog.mode.currentData(), dialog.selection(), expected))
            finally:
                dialog.deleteLater()
            self.flush_edits()
        except (OSError, ValueError) as error:
            self.status.setText(str(error))
        finally:
            self.design_page.refresh()

    def apply_preset(self, design, custom, mode, selected, expected):
        name = custom['name'] if custom else runtime.DESIGNS[design]
        def work():
            saved, _, _, token = self.read_saved()
            if custom:
                target = copy.deepcopy(custom['config'])
                target['theme']['mode'] = mode
            else:
                target = presets.builtin(design, mode)
                target['theme']['launcher_style'] = 'follow' if saved[-1] in ('follow', saved[0]) else saved[-1]
            return backend.apply_components(target, selected, token if expected is None else expected)

        self.applying = True
        self.update_controls()
        self.status.setText(tr_ui('Applying ') + name + '…')
        self.async_run(work, lambda token: self.components_saved(name, selected, token),
                       lambda message: self.apply_failed(name, message))

    def components_saved(self, name, selected, token):
        self.applying = False
        self.reload_details()
        self.status.setText(name + tr_ui(' · applied ') + ', '.join(tr_ui(presets.COMPONENTS[k][0]) for k in presets.COMPONENTS if k in selected) + '.')
        linked = {'sounds': (self.sounds_page,), 'dock': (self.appearance.minimize,),
                  'transfer': (self.file_transfer,), 'switcher': (self.task_switcher,),
                  'icons': (self.icons_page,), 'cursors': (self.cursors, self.appearance.mouse)}
        for component, pages in linked.items():
            if component in selected:
                for page in pages:
                    page.refresh()
        self.custom_page.refresh()
        self.refresh_after_save = True
        self.update_controls()

    def apply_failed(self,name,message):
        self.applying = False
        self.status.setText(message)
        self.update_controls()
        print('Fusion theme apply failed ('+name+'): '+message,file=sys.stderr,flush=True)
        if self.apply_error is not None:self.apply_error.close()
        error=QMessageBox(QMessageBox.Icon.Warning,'Could not apply theme',
            'Could not apply '+name+'.',QMessageBox.StandardButton.Ok,self)
        error.setObjectName('themeApplyError');error.setTextFormat(Qt.TextFormat.PlainText)
        error.setInformativeText(message);error.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        error.finished.connect(self.apply_error_closed)
        self.apply_error=error;error.open()
    def apply_error_closed(self,_):
        self.apply_error=None
        self.update_controls()
        self.flush_edits()
