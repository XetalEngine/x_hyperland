"""Listen, mix and mute the original theme sound packs."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from language.fusion_language import tr as tr_ui
import copy
import json
import tempfile
import time
from PyQt6.QtCore import Qt, QRectF, QProcess, QTimer, QStandardPaths, QEvent
from PyQt6.QtGui import QColor, QPainter, QPen, QLinearGradient, QFont, QIcon
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QCheckBox, QSlider, QScrollArea, QFrame, QSizePolicy,
    QFileDialog, QInputDialog, QMessageBox, QToolButton, QMenu)
from PyQt6 import sip
from sounds import model, custom


def note(text):
    label=QLabel(text); label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True); label.setObjectName('muted'); return label


class SoundArt(QWidget):
    def __init__(self):
        super().__init__(); self.pack='hollowgrove'; self.event='startup'; self.position=-1; self.catalog={}
        self.overrides={}
        self.setMinimumHeight(92); self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
        try: self.catalog=json.loads((model.ROOT/'sounds/packs/catalog.json').read_text())['packs']
        except (OSError,ValueError,KeyError): pass
    def paintEvent(self,event):
        painter=QPainter(self); painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color=QColor(model.PACKS[self.pack][3]); box=QRectF(self.rect()).adjusted(1,1,-1,-1)
        gradient=QLinearGradient(box.topLeft(),box.bottomRight())
        left=QColor(color);left.setAlpha(35);right=QColor(color);right.setAlpha(3)
        gradient.setColorAt(0,left);gradient.setColorAt(1,right)
        painter.setPen(QPen(color.darker(170),1));painter.setBrush(gradient);painter.drawRoundedRect(box,14,14)
        values=self.entry(self.event).get('waveform',[])
        if not values: return
        area=box.adjusted(24,18,-24,-18);step=area.width()/len(values)
        maximum=max(values) or 1
        for i,value in enumerate(values):
            height=max(2,value/maximum*area.height()*.83)
            tint=QColor(color);tint.setAlpha(230 if self.position<0 or i/len(values)<=self.position else 65)
            painter.setPen(QPen(tint,max(1.5,step*.48),Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
            x=area.x()+i*step;painter.drawLine(int(x),int(area.center().y()-height/2),int(x),int(area.center().y()+height/2))
    def entry(self,event):
        return self.overrides.get(event,self.catalog.get(self.pack,{}).get('events',{}).get(event,{}))
    def seconds(self,event=None): return self.entry(event or self.event).get('seconds',0.)


class PackCard(QPushButton):
    def __init__(self,key,details=None):
        super().__init__();self.key=key;self.details=details or model.PACKS[key];self.setCheckable(True);self.setMinimumHeight(64)
        self.setAccessibleName(self.details[0]+tr_ui(' sound pack'));self.setToolTip(self.details[2])
        self.setCursor(Qt.CursorShape.PointingHandCursor)
    def paintEvent(self,event):
        painter=QPainter(self);painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color=QColor(self.details[3]);r=QRectF(self.rect()).adjusted(1,1,-1,-1)
        bg=QColor(color);bg.setAlpha(42 if self.isChecked() else 15)
        painter.setBrush(bg);painter.setPen(QPen(color if self.isChecked() or self.underMouse() else self.palette().mid().color(),1.5))
        painter.drawRoundedRect(r,10,10)
        painter.setPen(self.palette().text().color());font=QFont(self.font());font.setBold(True);painter.setFont(font)
        title=painter.fontMetrics().elidedText(self.details[0],Qt.TextElideMode.ElideRight,max(10,int(r.width()-23)))
        painter.drawText(r.adjusted(13,7,-10,-28),Qt.AlignmentFlag.AlignVCenter,title)
        painter.setPen(QPen(color,3,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap));painter.drawLine(6,15,6,self.height()-15)
        font.setBold(False);font.setPointSizeF(max(8,font.pointSizeF()-1));painter.setFont(font)
        painter.setPen(self.palette().text().color());painter.drawText(r.adjusted(13,31,-10,-5),Qt.AlignmentFlag.AlignVCenter,self.details[1])
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush);painter.setPen(QPen(color,1,Qt.PenStyle.DotLine));painter.drawRoundedRect(r.adjusted(4,4,-4,-4),7,7)


class SoundsPage(QWidget):
    def __init__(self,async_run=None):
        super().__init__();self.busy=False;self.dirty=False;self.loading=False
        self.async_run=async_run; self.staging=None; self.presets={}; self.browse_buttons={}; self.reset_cues={}; self.cue_menus={}
        self.audio_directory=QStandardPaths.writableLocation(QStandardPaths.StandardLocation.MusicLocation)
        self.baseline={};self.draft=copy.deepcopy(model.DEFAULTS);self.token=None;self.player=None;self.started=0
        root=QVBoxLayout(self);root.setContentsMargins(12,12,12,12);root.setSpacing(10)
        header=QHBoxLayout();title=QLabel(tr_ui('The sound of your desktop'));title.setObjectName('brand');header.addWidget(title,1)
        self.enabled=QCheckBox(tr_ui('Enable desktop sounds'));self.enabled.toggled.connect(lambda v:self.edit('enabled',v));header.addWidget(self.enabled);root.addLayout(header)
        root.addWidget(note(tr_ui('Original little melodies and gentle chimes. Choose any sound pack with any theme.')))
        body=QHBoxLayout();body.setSpacing(18)
        gallery=QScrollArea();gallery.setWidgetResizable(True);gallery.setFrameShape(QFrame.Shape.NoFrame)
        gallery.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff);gallery.setMinimumWidth(215);gallery.setMaximumWidth(260)
        items=QWidget();column=QVBoxLayout(items);column.setContentsMargins(0,0,8,0);column.setSpacing(8);self.cards={}
        for key in model.PACKS:
            card=PackCard(key);card.clicked.connect(lambda _,k=key:self.pick(k));column.addWidget(card);self.cards[key]=card
        self.gallery=gallery;self.gallery_layout=column; column.addStretch();gallery.setWidget(items);body.addWidget(gallery)
        right=QWidget();details=QVBoxLayout(right);details.setContentsMargins(0,0,0,0);details.setSpacing(9)
        self.follow=QCheckBox(tr_ui('Follow desktop theme'));self.follow.toggled.connect(self.follow_changed);details.addWidget(self.follow)
        self.name=QLabel();self.name.setTextFormat(Qt.TextFormat.PlainText);self.name.setObjectName('brand');details.addWidget(self.name)
        self.description=note('');details.addWidget(self.description)
        self.art=SoundArt();details.addWidget(self.art,1)
        self.now=note('');details.addWidget(self.now)
        grid=QGridLayout();grid.setHorizontalSpacing(18);grid.setVerticalSpacing(8);self.events={};self.preview_buttons={}
        self.event_grid=grid; self.event_rows=[]; self.event_columns=2
        for i,(key,(caption,description)) in enumerate(model.EVENTS.items()):
            row=QWidget();line=QHBoxLayout(row);line.setContentsMargins(0,0,0,0);line.setSpacing(6)
            toggle=QCheckBox(tr_ui(caption));toggle.setToolTip(tr_ui(description))
            toggle.toggled.connect(lambda v,k=key:self.edit_event(k,v));line.addWidget(toggle,1);self.events[key]=toggle
            browse=QToolButton();browse.setIcon(QIcon.fromTheme('document-open'));browse.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            browse.setAccessibleName(tr_ui('Browse…')+' '+tr_ui(caption))
            menu=QMenu(browse);reset=menu.addAction(tr_ui('Use pack sound'));reset.triggered.connect(lambda _,k=key:self.reset_cue(k))
            self.cue_menus[key]=menu;browse.clicked.connect(lambda _,k=key:self.browse(k))
            self.browse_buttons[key]=browse;self.reset_cues[key]=reset;line.addWidget(browse)
            preview=QPushButton(tr_ui('▶ Listen'));preview.setAccessibleName(tr_ui('Preview ')+caption);preview.clicked.connect(lambda _,k=key:self.preview(k))
            if key=='shutdown':preview.setToolTip(tr_ui('Shutdown plays for up to 4.8 seconds when ending a session.'))
            self.preview_buttons[key]=preview;line.addWidget(preview);self.event_rows.append(row);grid.addWidget(row,i//2,i%2)
        details.addLayout(grid)
        levels=QHBoxLayout();levels.addWidget(QLabel(tr_ui('Volume')));self.volume=QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0,100);self.volume.setAccessibleName(tr_ui('Desktop sound volume'));self.volume.valueChanged.connect(lambda v:self.edit('volume',v))
        levels.addWidget(self.volume,1);self.readout=QLabel();self.readout.setMinimumWidth(42);levels.addWidget(self.readout)
        self.stop=QPushButton(tr_ui('Stop preview'));self.stop.clicked.connect(self.stop_preview);levels.addWidget(self.stop);details.addLayout(levels)
        self.dnd=QCheckBox(tr_ui('Respect Do Not Disturb'));self.dnd.toggled.connect(lambda v:self.edit('respect_dnd',v));details.addWidget(self.dnd)
        details.addWidget(note(tr_ui('Listen previews your choices before saving, even when sounds are muted. Shutdown music plays after confirming a session action in Fusion.')))
        self.details_scroll=QScrollArea();self.details_scroll.setWidgetResizable(True)
        self.details_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.details_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.details_scroll.setWidget(right);self.details_scroll.viewport().installEventFilter(self)
        body.addWidget(self.details_scroll,1);root.addLayout(body,1)
        self.status=note('');root.addWidget(self.status)
        buttons=QHBoxLayout();defaults=QPushButton(tr_ui('Reset defaults'));defaults.clicked.connect(lambda:self.fill(copy.deepcopy(model.DEFAULTS)));buttons.addWidget(defaults)
        self.preset_button=QPushButton(QIcon.fromTheme('document-save-as'),tr_ui('Save preset…'))
        self.preset_button.clicked.connect(self.save_preset);buttons.addWidget(self.preset_button)
        buttons.addStretch();self.reload=QPushButton(tr_ui('Reload'));self.reload.clicked.connect(lambda:self.refresh(True));buttons.addWidget(self.reload)
        self.discard=QPushButton(tr_ui('Discard'));self.discard.clicked.connect(lambda:self.fill(self.baseline));buttons.addWidget(self.discard)
        self.apply=QPushButton(tr_ui('Apply sounds'));self.apply.setObjectName('primary');self.apply.clicked.connect(self.save);buttons.addWidget(self.apply);root.addLayout(buttons)
        self.timer=QTimer(self);self.timer.setInterval(33);self.timer.timeout.connect(self.tick)
        self.refresh()

    def edit(self,key,value):
        if self.loading:return
        self.draft[key]=value;self.changed()
    def edit_event(self,key,value):
        if self.loading:return
        self.draft['events'][key]=value;self.changed()

    def arrange_events(self):
        widths = [row.minimumSizeHint().width() for row in self.event_rows]
        needed = max(widths[::2]) + max(widths[1::2]) + self.event_grid.horizontalSpacing()
        columns = 2 if self.details_scroll.viewport().width() >= needed else 1
        if columns != self.event_columns:
            self.event_columns = columns
            for i, row in enumerate(self.event_rows):
                self.event_grid.addWidget(row, i // columns, i % columns)

    def eventFilter(self, widget, event):
        if event.type()==QEvent.Type.Resize and widget is self.details_scroll.viewport():
            self.arrange_events()
        return super().eventFilter(widget,event)

    def refresh_presets(self):
        presets = custom.catalog()
        if presets == self.presets:
            return
        for key in self.presets:
            card = self.cards.pop(key)
            self.gallery_layout.removeWidget(card)
            card.hide()
            card.deleteLater()
        self.presets = presets
        for index, (key, preset) in enumerate(presets.items()):
            base = model.PACKS[model.resolve(preset['mix']['pack'])]
            card = PackCard(key, (preset['name'], tr_ui('Custom preset'), preset['name'], base[3]))
            card.clicked.connect(lambda _, k=key: self.pick(k))
            self.gallery_layout.insertWidget(index, card)
            self.cards[key] = card

    def browse(self, event):
        formats = ' (*.wav *.mp3 *.ogg *.oga *.opus *.flac *.m4a *.aac *.aif *.aiff *.wma *.webm *.mka *.caf *.au)'
        path, _ = QFileDialog.getOpenFileName(self, tr_ui('Choose a sound file'), self.audio_directory,
                                             tr_ui('Audio files') + formats + ';;' + tr_ui('All files') + ' (*)')
        if not path:
            return
        self.audio_directory = str(Path(path).parent)
        self.stop_preview()
        try:
            if self.staging is None:
                self.staging = tempfile.TemporaryDirectory(prefix='fusion-sounds-')
        except OSError as exc:
            self.status.setText(str(exc))
            return
        staging = self.staging
        self.busy = True
        self.setEnabled(False)
        self.status.setText(tr_ui('Importing sound…'))

        def ready(ref):
            if sip.isdeleted(self):
                return
            self.busy = False
            self.setEnabled(True)
            self.draft['pack'] = model.resolve(self.draft['pack'])
            self.draft['overrides'][event] = ref
            self.art.event = event
            self.fill(self.draft)
            self.now.setText(tr_ui(model.EVENTS[event][0]) + ' · ' + ref['name'])
            self.status.setText('')

        def failed(message):
            if not sip.isdeleted(self):
                self.busy = False
                self.setEnabled(True)
                self.prune_staging()
                self.status.setText(str(message))

        def import_clip():
            return custom.stage_clip(path, staging.name)
        if self.async_run:
            self.async_run(import_clip, ready, failed)
        else:
            try:
                ready(import_clip())
            except (OSError, ValueError) as exc:
                failed(exc)

    def reset_cue(self, event):
        self.stop_preview()
        self.draft['overrides'].pop(event, None)
        self.art.event = event
        self.fill(self.draft)
        self.now.setText(self.pack_summary())

    def save_preset(self):
        current = self.presets.get(self.draft.get('preset', ''), {})
        name, accepted = QInputDialog.getText(self, tr_ui('Save preset…'), tr_ui('Preset name:'),
                                              text=current.get('name', ''))
        if not accepted:
            return
        try:
            name, key = custom.preset_identity(name)
            previous = self.presets.get(key)
            if previous and QMessageBox.question(self, tr_ui('Save preset…'), tr_ui('Replace the saved preset?'),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                    QMessageBox.StandardButton.Cancel) != QMessageBox.StandardButton.Yes:
                return
            custom.publish(self.draft['overrides'], self.staging.name if self.staging else None)
            custom.save_preset(name, self.draft, previous['token'] if previous else None)
            self.refresh_presets()
            self.draft['pack'] = self.presets[key]['mix']['pack']
            self.draft['preset'] = key
            self.fill(self.draft)
            self.gallery.ensureWidgetVisible(self.cards[key])
            self.status.setText(tr_ui('Preset saved. Choose Apply sounds to use it.'))
        except (OSError, ValueError) as exc:
            self.refresh_presets()
            self.fill(self.draft)
            self.status.setText(str(exc))

    def pick(self,key):
        self.stop_preview()
        if key in self.presets:
            mix=self.presets[key]['mix']
            self.draft.update({k:copy.deepcopy(mix[k]) for k in ('pack','overrides','volume','events')},preset=key)
        else:
            self.draft.update(pack=key,overrides={},preset='')
        self.fill(self.draft)
    def follow_changed(self,value):
        if self.loading:return
        self.stop_preview();self.draft.update(pack='follow' if value else model.resolve('follow'),overrides={},preset='');self.fill(self.draft)
    def prune_staging(self):
        if self.staging:
            keep = {ref['asset'] for ref in self.draft['overrides'].values()}
            directory = Path(self.staging.name)
            for path in directory.iterdir():
                if path.is_file() and path.stem not in keep:
                    path.unlink(missing_ok=True)
            if not any(directory.iterdir()):
                self.staging.cleanup()
                self.staging=None

    def fill(self,value):
        self.loading=True;self.draft=copy.deepcopy(value)
        self.prune_staging()
        self.enabled.setChecked(value['enabled']);self.follow.setChecked(value['pack']=='follow');self.volume.setValue(value['volume']);self.dnd.setChecked(value['respect_dnd'])
        for key,toggle in self.events.items():toggle.setChecked(value['events'][key])
        self.art.overrides={}
        for key,button in self.browse_buttons.items():
            ref=value.get('overrides',{}).get(key)
            name=ref['name'] if ref else tr_ui('Browse…')
            button.setText(button.fontMetrics().elidedText(name,Qt.TextElideMode.ElideMiddle,105))
            button.setMenu(self.cue_menus[key] if ref else None)
            button.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup if ref else QToolButton.ToolButtonPopupMode.DelayedPopup)
            button.setToolTip((name+'\n' if ref else '')+tr_ui('Browse…'));self.reset_cues[key].setEnabled(bool(ref))
            if ref:
                self.art.overrides[key]=custom.describe(ref['asset'],self.staging.name if self.staging else None)
        self.arrange_events()
        self.loading=False;self.changed()
    def changed(self):
        self.dirty=self.draft!=self.baseline;self.apply.setEnabled(self.dirty);self.discard.setEnabled(self.dirty)
        self.readout.setText(str(self.draft['volume'])+'%');pack=model.resolve(self.draft['pack']);previous=self.art.pack;self.art.pack=pack;self.art.update()
        active=self.draft.get('preset','')
        for key,card in self.cards.items():card.setChecked(key==(active if active in self.presets else pack));card.update()
        title,motif,description,_=model.PACKS[pack]
        if active in self.presets:
            self.name.setText(self.presets[active]['name']+' · '+tr_ui('Custom preset'))
            self.description.setText(tr_ui('Base sound pack')+' · '+title)
        else:
            self.name.setText(title+' · '+tr_ui(motif));self.description.setText(tr_ui(description))
        self.stop.setEnabled(self.player is not None)
        if previous!=pack and self.player is None:self.now.setText(self.pack_summary())
    def pack_summary(self):
        startup,shutdown=self.art.seconds('startup'),self.art.seconds('shutdown')
        return (tr_ui('Startup · {startup:g} s   /   Shutdown · {shutdown:g} s   /   Eight sounds per pack').format(startup=startup, shutdown=shutdown)
                if startup and shutdown else 'Eight sounds per pack')
    def refresh(self,force=False):
        if self.busy or (self.dirty and not force):return
        try:
            self.refresh_presets()
            self.baseline,self.token=model.load();self.fill(self.baseline)
            if self.baseline['preset'] in self.presets:
                self.gallery.ensureWidgetVisible(self.cards[self.baseline['preset']])
            self.status.setText(tr_ui('Sounds follow ')+model.PACKS[model.resolve(self.draft['pack'])][0]+'.' if self.draft['pack']=='follow' else tr_ui('Your independent sound pack is saved.'))
            self.now.setText(self.pack_summary())
        except (OSError,ValueError) as exc:self.status.setText(str(exc))
    def save(self):
        try:
            custom.publish(self.draft.get('overrides',{}),self.staging.name if self.staging else None)
            self.baseline,self.token=model.save(self.draft,self.token)
            if self.staging:
                self.stop_preview()
                self.staging.cleanup()
                self.staging=None
            self.fill(self.baseline);self.status.setText(tr_ui('Sound settings saved. New sounds use these choices immediately.'))
        except (OSError,ValueError) as exc:self.status.setText(str(exc))
    def preview(self,event):
        self.stop_preview();self.art.event=event;self.art.position=0;self.art.update()
        process=QProcess(self);self.player=process
        process.setStandardOutputFile(QProcess.nullDevice())
        process.finished.connect(lambda code,_:self.finished(process,code));process.errorOccurred.connect(lambda _:self.finished(process,1))
        self.started=time.monotonic();self.now.setText(tr_ui('Playing ')+model.EVENTS[event][0]+' · '+str(self.art.seconds())+tr_ui(' s'))
        args=[str(model.ROOT/'sounds/play.py'),event,'--preview','--pack',model.resolve(self.draft['pack']),'--volume',str(self.draft['volume'])]
        ref=self.draft.get('overrides',{}).get(event)
        if ref:
            args+=['--clip',ref['asset']]
            if self.staging: args+=['--staging',self.staging.name]
        process.start(sys.executable,args)
        self.timer.start();self.changed()
    def tick(self):
        self.art.position=min(1,(time.monotonic()-self.started)/max(.01,self.art.seconds()));self.art.update()
    def finished(self,process,code):
        if self.player is not process:return
        error=bytes(process.readAllStandardError()).decode(errors='replace').strip()
        self.player=None;self.timer.stop();self.art.position=-1;self.art.update();self.stop.setEnabled(False)
        self.now.setText(error or ('Preview unavailable. Check the audio output.' if code else 'Preview finished.'))
        process.deleteLater()
    def stop_preview(self):
        process,self.player=self.player,None;self.timer.stop();self.art.position=-1;self.art.update()
        if process:
            process.terminate()
            # The helper terminates only its own player. Reap it before a new
            # preview attempts the same session lock (normally under 50 ms).
            if not process.waitForFinished(350):process.kill();process.waitForFinished(150)
            process.deleteLater()
        self.stop.setEnabled(False)
    def hideEvent(self,event):self.stop_preview();super().hideEvent(event)
    def showEvent(self,event):self.refresh();super().showEvent(event)
