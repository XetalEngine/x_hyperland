"""Cursor gallery with a local, interactive effect preview."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from language.fusion_language import tr as tr_ui
from theme.live_edits import LiveSettingsPage
from copy import deepcopy
import math
import time
from PyQt6.QtCore import Qt,QTimer,QRectF,QByteArray,QPointF,QSize,QEvent
from PyQt6.QtGui import QPainter,QColor,QPen,QPixmap,QIcon
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QLabel,QPushButton,
    QGroupBox,QFormLayout,QComboBox,QSpinBox,QCheckBox,QColorDialog,QSizePolicy,QLayout)
from . import model,art,controller,effects
from .mouse_preview import paint_trail


class Preview(QWidget):
    def __init__(self):
        super().__init__();self.values=deepcopy(model.DEFAULTS);self.points=[];self.ripples=[]
        self.setFixedHeight(72);self.setMouseTracking(True)
        self.timer=QTimer(self);self.timer.timeout.connect(self.advance);self.timer.setInterval(16)
    def mouseMoveEvent(self,event):
        if self.values['trail']!='none':self.points.append((event.position(),time.monotonic()));self.points=self.points[-64:];self.timer.start()
    def mousePressEvent(self,event):
        if self.values['click_ripple']:self.ripples.append((event.position(),time.monotonic()));self.timer.start()
    def advance(self):
        cutoff=time.monotonic()-self.values['duration']/1000
        self.points=[p for p in self.points if p[1]>cutoff];self.ripples=[p for p in self.ripples if p[1]>cutoff]
        self.update()
        if not self.points and not self.ripples:self.timer.stop()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        now=time.monotonic();color=QColor(self.values['color']);lifetime=self.values['duration']/1000
        themed=effects.resolve(self.values['trail']) in effects.STYLES
        if themed:paint_trail(p,self.values,[(point,born,index,False) for index,(point,born) in enumerate(self.points)],now)
        for point,born in ([] if themed else self.points):
            fade=max(0,1-(now-born)/lifetime);color.setAlphaF(fade*self.values['intensity']/100)
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(color);radius=(10 if self.values['trail']=='glow' else 4)*fade
            if self.values['trail']=='sparkle':
                p.setPen(QPen(color,2));p.drawLine(QPointF(point.x()-radius,point.y()),QPointF(point.x()+radius,point.y()));p.drawLine(QPointF(point.x(),point.y()-radius),QPointF(point.x(),point.y()+radius))
            else:p.drawEllipse(point,radius,radius)
        for point,born in self.ripples:
            age=(now-born)/lifetime;color.setAlphaF(max(0,1-age));p.setPen(QPen(color,2));p.setBrush(Qt.BrushStyle.NoBrush);p.drawEllipse(point,6+age*27,6+age*27)
        for index,shape in enumerate(('left_ptr','hand2','xterm','sb_h_double_arrow','watch')):
            renderer=QSvgRenderer(QByteArray(art.svg(self.values['style'],shape)[0].encode()))
            renderer.render(p,QRectF(22+index*72,2,38,38))
        p.setPen(self.palette().color(self.foregroundRole()));p.drawText(22,62,'Move and click here to preview your effects')


class CursorGallery(QWidget):
    """Keep every choice visible; widening the page adds columns."""
    def __init__(self,buttons):
        super().__init__();self.buttons=buttons;self.columns=0
        self.reflow_timer = QTimer(self)
        self.reflow_timer.setSingleShot(True)
        self.reflow_timer.timeout.connect(lambda: self.reflow(self.width()))
        self.grid=QGridLayout(self);self.grid.setContentsMargins(0,0,0,0);self.grid.setSpacing(8)
        # A previous wide grid must not establish the minimum width for the
        # next, narrower layout. Its height is derived from the current width.
        self.grid.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Fixed)
    def minimumSizeHint(self):return QSize(150,0)
    def resizeEvent(self,event):
        super().resizeEvent(event);self.reflow(event.size().width())
    def changeEvent(self,event):
        super().changeEvent(event)
        if event.type() in (QEvent.Type.FontChange,QEvent.Type.StyleChange):
            self.reflow_timer.start(0)
    def reflow(self,width):
        gap=self.grid.spacing();tile=max(150,max(button.minimumSizeHint().width() for button in self.buttons))
        columns=max(1,min(len(self.buttons),(width+gap)//(tile+gap)))
        if columns!=self.columns:
            while self.grid.count():self.grid.takeAt(0)
            for index in range(max(self.columns,columns)):
                self.grid.setColumnStretch(index,1 if index<columns else 0)
                self.grid.setColumnMinimumWidth(index,0)
            self.columns=columns
            for index,button in enumerate(self.buttons):self.grid.addWidget(button,index//columns,index%columns)
        height=max(max(button.minimumHeight(),button.minimumSizeHint().height()) for button in self.buttons)
        rows=(len(self.buttons)+columns-1)//columns
        self.setFixedHeight(rows*height+(rows-1)*gap)


class CursorsPage(LiveSettingsPage):
    def __init__(self,async_run):
        super().__init__();self.async_run=async_run;self.busy=self.dirty=self.loading=False
        self.baseline,self.token=model.load();self.draft=deepcopy(self.baseline)
        root=QVBoxLayout(self);title=QLabel(tr_ui('Cursors'));title.setObjectName('brand');root.addWidget(title)
        description=QLabel(tr_ui('A finishing touch for your desktop. Cursor style, trails and click feedback are independent.'));description.setWordWrap(True);root.addWidget(description)
        body=QWidget();layout=QVBoxLayout(body)
        self.preview=Preview();layout.addWidget(self.preview)
        self.styles={}
        for key,(name,*_) in art.STYLES.items():
            button=QPushButton();button.setCheckable(True);button.clicked.connect(lambda _,k=key:self.choose_style(k))
            words=name.split();metrics=button.fontMetrics()
            split=min(range(1,len(words)),key=lambda n:max(metrics.horizontalAdvance(' '.join(words[:n])),metrics.horizontalAdvance(' '.join(words[n:])))) if len(words)>1 else 0
            button.setText(' '.join(words[:split])+'\n'+' '.join(words[split:]) if split else name)
            pixmap=QPixmap(32,32);pixmap.fill(Qt.GlobalColor.transparent);painter=QPainter(pixmap)
            QSvgRenderer(QByteArray(art.svg(key)[0].encode())).render(painter);painter.end()
            button.setIcon(QIcon(pixmap));button.setIconSize(QSize(32,32))
            button.setMinimumHeight(50);button.setAccessibleName(name+tr_ui(' cursor'));button.setToolTip(name);self.styles[key]=button
        self.gallery=CursorGallery(list(self.styles.values()));layout.addWidget(self.gallery)
        group=QGroupBox(tr_ui('Pointer & effects'));forms=QHBoxLayout(group);form=QFormLayout();other=QFormLayout();forms.addLayout(form,1);forms.addLayout(other,1);forms.setSpacing(24);self.fields={}
        for side in (form,other):side.setContentsMargins(0,0,0,0);side.setVerticalSpacing(6)
        for key,title,lo,hi,suffix in [('size','Cursor size',20,64,' px'),('duration','Trail lifetime',100,1000,' ms'),('intensity','Effect opacity',10,100,'%')]:
            spin=QSpinBox();spin.setRange(lo,hi);spin.setSuffix(suffix);spin.valueChanged.connect(lambda value,k=key:self.edit(k,value));self.fields[key]=spin;(other if key=='intensity' else form).addRow(tr_ui(title),spin)
        trail=QComboBox()
        for key,title in model.TRAILS.items():trail.addItem(tr_ui(title),key)
        trail.currentIndexChanged.connect(lambda:self.edit('trail',trail.currentData()));self.fields['trail']=trail;form.insertRow(1,'Mouse trail',trail)
        ripple=QCheckBox(tr_ui('Ripple when I click'));ripple.toggled.connect(lambda value:self.edit('click_ripple',value));self.fields['click_ripple']=ripple;other.addRow(ripple)
        self.color=QPushButton(tr_ui('Effect color'));self.color.clicked.connect(self.choose_color);other.addRow(tr_ui('Color'),self.color);layout.addWidget(group);layout.addStretch()
        root.addWidget(body,1)
        self.status=QLabel(tr_ui('Effects are optional. Your other desktop sessions keep their own cursors.'));self.status.setWordWrap(True);root.addWidget(self.status)
        row=QHBoxLayout();defaults=QPushButton(tr_ui('Defaults'));defaults.clicked.connect(lambda:self.fill(model.DEFAULTS));row.addWidget(defaults);row.addStretch()
        self.reload=QPushButton(tr_ui('Reload'));self.reload.clicked.connect(lambda:self.refresh(True));row.addWidget(self.reload)
        self.discard=QPushButton(tr_ui('Discard'));self.discard.clicked.connect(lambda:self.fill(self.baseline));row.addWidget(self.discard)
        self.apply=QPushButton(tr_ui('Apply cursors'));self.apply.setObjectName('primary');self.apply.clicked.connect(self.save);row.addWidget(self.apply);root.addLayout(row)
        self.body=body;self.fill(self.baseline)
    def fill(self,values):
        self.loading=True;self.draft=deepcopy(values)
        for key,field in self.fields.items():
            if isinstance(field,QSpinBox):field.setValue(values[key])
            elif isinstance(field,QComboBox):field.setCurrentIndex(field.findData(values[key]))
            else:field.setChecked(values[key])
        self.loading=False;self.changed()
    def edit(self,key,value):
        if self.loading:return
        self.draft[key]=value;self.changed()
    def choose_style(self,key):self.edit('style',key)
    def choose_color(self):
        color=QColorDialog.getColor(QColor(self.draft['color']),self,'Pointer effect color')
        if color.isValid():self.edit('color',color.name())
    def changed(self):
        self.dirty=self.draft!=self.baseline;self.preview.values=deepcopy(self.draft);self.preview.update()
        for key,button in self.styles.items():button.setChecked(key==self.draft['style'])
        follow=self.draft['trail']=='follow'
        self.color.setText(tr_ui('From the effect’s palette') if follow else self.draft['color'])
        self.color.setEnabled(not follow);self.body.setEnabled(not self.busy)
        self.apply.setEnabled(self.dirty and not self.busy);self.discard.setEnabled(self.dirty and not self.busy);self.reload.setEnabled(not self.busy)
        self.live_edit_changed()
    def refresh(self,force=False):
        if self.busy or (self.dirty and not force):return
        try:self.baseline,self.token=model.load();self.fill(self.baseline)
        except (OSError,ValueError) as error:self.failed(str(error))
    def save(self):
        self.busy=True;self.changed();self.status.setText(tr_ui('Applying cursor style and effects…'))
        self.async_run(lambda:controller.save(self.draft,self.token),self.saved,self.failed)
    def saved(self,result):
        self.baseline,self.token=result;self.busy=False;self.fill(self.baseline);self.status.setText(tr_ui('Saved. Cursor style and effects are active.'))
    def failed(self,error):self.busy=False;self.changed();self.status.setText(str(error))
