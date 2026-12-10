"""One quick editor for the same settings exposed by the detailed theme tabs."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from language.fusion_language import tr as tr_ui
from theme.live_edits import LiveSettingsPage
from PyQt6.QtCore import QTimer,QFileSystemWatcher
from PyQt6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QFormLayout,
    QGroupBox,QComboBox,QCheckBox,QPushButton,QLabel,QScrollArea,QMessageBox)
import quick_mix
import selection_marker
import runtime
import bar_styles
from bar_preview import VariationPicker
from effects.minimize.gallery import DesignButton


def note(text):
    widget=QLabel(tr_ui(text));widget.setWordWrap(True);widget.setObjectName('muted');return widget


class MixMatchPage(LiveSettingsPage):
    def __init__(self,owner):
        super().__init__();self.owner=owner;self.busy=self.dirty=self.loading=False
        self.baseline={};self.draft={};self.token=None;self.conflicts=[];self.fields={};self.last_trail='follow'
        root=QVBoxLayout(self);root.setContentsMargins(12,12,12,12)
        title=QLabel(tr_ui('Mix & match'));title.setObjectName('brand');root.addWidget(title)
        root.addWidget(note(tr_ui('Your current settings, together. Apply a theme first, then combine its parts here. Changes also appear in their original tabs and stay active until you change them.')))
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self.body=QWidget();grid=QGridLayout(self.body);grid.setSpacing(16)
        groups=[('Desktop & navigation',('waybar','bar_variant','dock','launcher','layout','marker'),owner.start_menu_page),
                ('Pointer & mouse effects',('cursor','trail','ripple'),owner.appearance),
                ('File transfers',('transfer','transfer_animation'),owner.file_transfer),
                ('Switching windows',('switcher',),owner.task_switcher),
                ('Desktop sounds',('sounds',),owner.sounds_page)]
        for i,(title,keys,page) in enumerate(groups):
            box=QGroupBox(tr_ui(title).replace('&','&&'));column=QVBoxLayout(box);form=QFormLayout();form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
            if i==1:
                self.trail_enabled=QCheckBox(tr_ui('Enable mouse trail'));self.trail_enabled.setAccessibleName(tr_ui('Mix & match · Enable mouse trail'))
                self.trail_enabled.toggled.connect(self.toggle_trail);column.addWidget(self.trail_enabled)
            for key in keys:
                caption,_,_,choices=quick_mix.FIELDS[key]
                if key=='dock':
                    field=DesignButton();field.valueChanged.connect(lambda value:self.edit('dock',value));form.addRow(tr_ui(caption),field)
                elif key=='bar_variant':
                    field=VariationPicker();field.valueChanged.connect(lambda value:self.edit('bar_variant',value));form.addRow(tr_ui(caption),field)
                elif choices is None:
                    field=QCheckBox(tr_ui(caption));field.toggled.connect(lambda value,k=key:self.edit(k,value));form.addRow(field)
                else:
                    field=QComboBox();field.setMinimumContentsLength(15);field.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
                    for value,text in choices.items():field.addItem(tr_ui(text),value)
                    field.currentIndexChanged.connect(lambda _,k=key:self.edit(k,self.fields[k].currentData()));form.addRow(tr_ui(caption).replace('&','&&'),field)
                field.setAccessibleName(tr_ui('Mix & match · ')+caption);self.fields[key]=field
            column.addLayout(form)
            if i==0:
                self.bar_description=note('');column.addWidget(self.bar_description)
                self.marker_preview=selection_marker.preview();column.addWidget(self.marker_preview)
                column.addWidget(note(tr_ui('Mix any Waybar and dock design with your desktop theme. Dock timing, position and size stay as you set them.')))
                dock_link=QPushButton(tr_ui('Open dock settings'));dock_link.clicked.connect(self.open_dock);column.addWidget(dock_link)
                icons_link=QPushButton(tr_ui('Mix icon designs…'));icons_link.clicked.connect(lambda:self.owner.tabs.setCurrentWidget(self.owner.icons_page));column.addWidget(icons_link)
                column.addWidget(note(tr_ui('Selection marker adds an optional edge in Fusion Files. Off keeps the usual selection highlight.')))
            elif i==1:
                self.active_trail=note('');column.addWidget(self.active_trail)
                column.addWidget(note(tr_ui('Choose any themed trail, a general effect, or Off. Cursor artwork is independent.')))
            elif i==2:column.addWidget(note(tr_ui('The transfer style includes its animation design. Detailed timing, size and information choices are kept.')))
            elif i==3:column.addWidget(note(tr_ui('Change how your windows are arranged in the switcher. Its other options stay as you set them.')))
            else:column.addWidget(note(tr_ui('Pair any sound pack with any theme. Volume, mute and individual sound switches stay as you set them.')))
            column.addStretch();link=QPushButton(tr_ui('Open detailed settings'));link.clicked.connect(lambda _,p=page:self.open_details(p));column.addWidget(link)
            grid.addWidget(box,i//2,i%2)
        grid.setColumnStretch(0,1);grid.setColumnStretch(1,1);grid.setRowStretch(2,1)
        scroll.setWidget(self.body);root.addWidget(scroll,1)
        self.status=note(tr_ui('This is a quick editor, not a separate preset.'));root.addWidget(self.status)
        row=QHBoxLayout();self.keep=QPushButton(tr_ui('Keep my choices'));self.keep.clicked.connect(self.keep_choices);row.addWidget(self.keep)
        self.use_saved = QPushButton(tr_ui('Use saved values'))
        self.use_saved.clicked.connect(self.use_saved_choices)
        row.addWidget(self.use_saved)
        row.addStretch();self.reload=QPushButton(tr_ui('Reload'));self.reload.clicked.connect(lambda:self.refresh(True));row.addWidget(self.reload)
        self.discard=QPushButton(tr_ui('Discard'));self.discard.clicked.connect(lambda:self.fill(self.baseline));row.addWidget(self.discard)
        self.apply=QPushButton(tr_ui('Apply adjustments'));self.apply.setObjectName('primary');self.apply.clicked.connect(self.save);row.addWidget(self.apply);root.addLayout(row)
        self.refresh_timer=QTimer(self);self.refresh_timer.setSingleShot(True);self.refresh_timer.setInterval(100);self.refresh_timer.timeout.connect(self.refresh)
        paths=[runtime.ROOT,*(runtime.ROOT.parent/name for name in ('cursors','file_jobs','switcher','effects/minimize','sounds'))]
        self.watcher=QFileSystemWatcher([str(p) for p in paths if p.is_dir()],self)
        self.watcher.directoryChanged.connect(lambda _:self.refresh_timer.start() if self.isVisible() else None)
        self.refresh()
    def showEvent(self,event):self.refresh();super().showEvent(event)
    def hideEvent(self,event):self.refresh_timer.stop();super().hideEvent(event)
    def open_details(self,page):
        if page is self.owner.sounds_page:
            self.owner.systemAudioRequested.emit();return
        if page is self.owner.appearance:page.tabs.setCurrentWidget(page.mouse)
        self.owner.tabs.setCurrentWidget(page)
    def open_dock(self):
        page=self.owner.appearance;page.tabs.setCurrentWidget(page.minimize)
        self.owner.tabs.setCurrentWidget(page)
    def fill(self,values):
        self.loading=True;self.draft=dict(values)
        for key,field in self.fields.items():
            if isinstance(field,QCheckBox):field.setChecked(values[key])
            elif isinstance(field,(DesignButton,VariationPicker)):field.setValue(values[key])
            else:field.setCurrentIndex(field.findData(values[key]))
        self.loading=False;self.changed()
    def edit(self,key,value):
        if self.loading:return
        self.draft[key]=value;self.conflicts=[k for k in self.conflicts if k!=key];self.changed()
    def toggle_trail(self,enabled):
        if not self.loading:self.fill(dict(self.draft,trail=self.last_trail if enabled else 'none'))
    def changed(self):
        self.dirty=self.draft!=self.baseline
        self.conflicts=[key for key in self.conflicts if self.draft.get(key)!=self.baseline.get(key)]
        if self.draft:
            if self.draft['trail']!='none':self.last_trail=self.draft['trail']
            self.trail_enabled.blockSignals(True);self.trail_enabled.setChecked(self.draft['trail']!='none');self.trail_enabled.blockSignals(False)
        if self.draft:self.bar_description.setText(tr_ui(bar_styles.DESCRIPTIONS[bar_styles.resolve(self.draft['waybar'],runtime.design())]))
        if self.draft:self.fields['bar_variant'].setDesign(bar_styles.resolve(self.draft['waybar'],runtime.design()))
        if self.draft:selection_marker.style_preview(self.marker_preview,self.draft['marker'])
        self.body.setEnabled(not self.busy and bool(self.baseline))
        self.apply.setEnabled(self.dirty and not self.busy and not self.conflicts)
        self.discard.setEnabled(self.dirty and not self.busy);self.reload.setEnabled(not self.busy)
        self.keep.setVisible(bool(self.conflicts));self.keep.setEnabled(not self.busy)
        self.use_saved.setVisible(bool(self.conflicts));self.use_saved.setEnabled(not self.busy)
        self.live_edit_changed()
    def refresh(self,force=False):
        if self.busy or (hasattr(self.owner,'mix_page') and self.owner.working):
            # Preset application refreshes other pages asynchronously. A file
            # notification or tab change during that work must be retried.
            if self.isVisible():self.refresh_timer.start()
            return
        if force and self.dirty and QMessageBox.question(self,tr_ui('Reload quick settings?'),tr_ui('Discard these unapplied adjustments and reload the current settings?'),QMessageBox.StandardButton.Discard|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)!=QMessageBox.StandardButton.Discard:return
        try:
            saved,token,_=quick_mix.read()
            if token==self.token and not force:return
            edited,conflicts=quick_mix.merge(self.baseline,self.draft,saved) if self.baseline and not force else (saved,[])
            if not force:conflicts=list(dict.fromkeys([*conflicts,*(k for k in self.conflicts if edited[k]!=saved[k])]))
            self.baseline,self.token=saved,token;self.conflicts=conflicts;self.fill(edited)
            self.show_active_trail()
            self.status.setText(tr_ui('Also changed elsewhere: ')+', '.join(quick_mix.FIELDS[k][0] for k in conflicts) if conflicts else tr_ui('Changes save automatically.'))
        except (ValueError,OSError) as exc:self.failed(str(exc))
    def show_active_trail(self):
        from cursors import effects,model
        trail=self.baseline['trail'];design=runtime.design()
        self.active_trail.setText(tr_ui('Active trail: ')+model.TRAILS[effects.resolve(trail,design)]+(tr_ui(' · follows ')+runtime.DESIGNS[design] if trail=='follow' else ''))
    def use_saved_choices(self):
        for field in self.conflicts:
            self.draft[field] = self.baseline[field]
        self.conflicts = []
        self.fill(self.draft)
        self.status.setText(tr_ui('Changes save automatically.'))
    def keep_choices(self):self.conflicts=[];self.changed();self.status.setText(tr_ui('Changes save automatically.'))
    def save(self):
        if self.owner.working:return
        if self.owner.sounds_page.dirty and self.draft['sounds'] != self.baseline['sounds']:
            self.fill(dict(self.draft, sounds=self.baseline['sounds']))
            self.status.setText(tr_ui('Apply or discard pending Theme or System Audio edits before applying a preset.'))
            if not self.dirty:return
        self.refresh()
        if not self.dirty or self.conflicts:return
        values,baseline,token=dict(self.draft),dict(self.baseline),self.token
        self.busy=True;self.changed();self.owner.changed();self.status.setText(tr_ui('Applying adjustments…'))
        self.owner.component_job(lambda:quick_mix.apply(values,baseline,token),self.saved,self.failed)
    def saved(self,result):
        self.baseline,self.token,selected=result;self.busy=False;self.conflicts=[];self.fill(self.baseline)
        self.show_active_trail()
        self.owner.components_saved('Mix & match',selected,self.token)
        self.status.setText(tr_ui('Applied. These choices are shared with the detailed tabs; no separate preset was created.'))
    def failed(self,error):
        self.busy=False;self.changed();self.status.setText(str(error))
        if hasattr(self.owner,'mix_page'):self.owner.changed()
