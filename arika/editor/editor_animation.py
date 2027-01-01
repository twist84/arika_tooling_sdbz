"""The animations of a glTF character in the editor: choose, play and scrub."""
from PySide6 import QtCore as C,QtWidgets as W

from arika.editor.animation_preview import c_animation_preview


class c_animation_tools:
    """For the window: a panel with the clips of the project."""

    def start_animations(self):
        self.m_animation_preview=None;self.m_animation_timer=C.QTimer(self);self.m_animation_timer.timeout.connect(self.animation_tick)
        self.m_animation_clock=C.QElapsedTimer();self.m_animation_start=0.0

    def build_animation_timeline(self):
        panel=W.QWidget();layout=W.QVBoxLayout(panel);layout.setContentsMargins(6,6,6,6)
        controls=W.QHBoxLayout();self.m_animation_combo=W.QComboBox()
        self.m_animation_combo.setMinimumWidth(180);self.m_animation_combo.currentIndexChanged.connect(self.select_animation_preview)
        controls.addWidget(self.m_animation_combo,1)
        self.m_animation_play=W.QPushButton('▶ Play');self.m_animation_play.clicked.connect(self.play_animation)
        controls.addWidget(self.m_animation_play)
        self.m_animation_stop=W.QPushButton('■ Stop');self.m_animation_stop.clicked.connect(self.stop_animation_preview)
        controls.addWidget(self.m_animation_stop)
        layout.addLayout(controls)
        timeline=W.QHBoxLayout();self.m_animation_slider=W.QSlider(C.Qt.Orientation.Horizontal)
        self.m_animation_slider.setRange(0,1000);self.m_animation_slider.valueChanged.connect(self.seek_animation)
        timeline.addWidget(self.m_animation_slider,1)
        self.m_animation_label=W.QLabel('0.00 / 0.00 s');timeline.addWidget(self.m_animation_label)
        layout.addLayout(timeline)
        self.m_animation_hint=W.QLabel('Read-only preview. Scrub or play glTF animation clips; Stop restores the authored pose.')
        self.m_animation_hint.setWordWrap(True);layout.addWidget(self.m_animation_hint)
        dock=W.QDockWidget('Animation Timeline',self);dock.setObjectName('scene_animation')
        dock.setWidget(panel);self.addDockWidget(C.Qt.DockWidgetArea.BottomDockWidgetArea,dock)
        self.m_animation_dock=dock
        self.refresh_animation_list()

    def refresh_animation_list(self):
        if not hasattr(self,'m_animation_combo'):return
        self.m_animation_combo.blockSignals(True);self.m_animation_combo.clear()
        self.m_animation_combo.addItem('Select animation…',None)
        if self.m_project:
            for index,animation in enumerate(self.m_project.m_document.get('animations',[])):
                self.m_animation_combo.addItem(animation.get('name','Animation %d'%index),index)
        self.m_animation_combo.setCurrentIndex(0);self.m_animation_combo.blockSignals(False)
        self.m_animation_play.setEnabled(self.m_animation_combo.count()>1)

    def select_animation_preview(self,index):
        self.stop_animation_preview()
        if index<=0 or not self.m_project:return
        try:
            clip=self.m_animation_combo.itemData(index)
            self.m_animation_preview=c_animation_preview(self.m_project.m_document,clip)
            self.m_animation_slider.blockSignals(True);self.m_animation_slider.setValue(0);self.m_animation_slider.blockSignals(False)
            self.m_animation_gizmo_state=(self.m_view.m_show_gizmo,self.m_object_view.m_show_gizmo)
            for view in (self.m_view,self.m_object_view):
                view.m_show_gizmo=False;view.m_animation_readonly=True
            self.m_tree.setEnabled(False);self.m_properties_tabs.setEnabled(False)
            self.update_animation_pose(0.0)
        except Exception as error:
            self.stop_animation_preview();self.fail(error)

    def update_animation_pose(self,seconds):
        if self.m_animation_preview is None:return
        duration=self.m_animation_preview.m_duration
        seconds=self.m_animation_preview.seek(seconds)
        fraction=int(round(1000*seconds/duration)) if duration>0 else 0
        self.m_animation_slider.blockSignals(True);self.m_animation_slider.setValue(fraction);self.m_animation_slider.blockSignals(False)
        self.m_animation_label.setText('%.2f / %.2f s'%(seconds,duration))
        for view in (self.m_view,self.m_object_view):
            view.set_project(self.m_animation_preview.m_project,geometry=False)
        return seconds

    def seek_animation(self,value):
        if self.m_animation_preview is None:return
        self.update_animation_pose(self.m_animation_preview.m_duration*value/1000.0)
        if self.m_animation_timer.isActive():
            self.m_animation_start=self.m_animation_preview.m_duration*value/1000.0
            self.m_animation_clock.restart()

    def play_animation(self):
        if self.m_animation_preview is None:
            if self.m_animation_combo.currentIndex()<=0:return
            self.select_animation_preview(self.m_animation_combo.currentIndex())
        if self.m_animation_preview is None:return
        duration=self.m_animation_preview.m_duration
        self.m_animation_start=duration*self.m_animation_slider.value()/1000.0
        if self.m_animation_start>=duration:self.m_animation_start=0.0
        self.m_animation_clock.start();self.m_animation_timer.start(33)
        self.m_animation_play.setText('▶ Playing')

    def animation_tick(self):
        if self.m_animation_preview is None or not self.m_animation_clock.isValid():return
        duration=self.m_animation_preview.m_duration
        position=self.m_animation_start+self.m_animation_clock.elapsed()/1000.0
        if position>=duration:
            self.m_animation_timer.stop();self.m_animation_play.setText('▶ Play')
            position=duration
        self.update_animation_pose(position)

    def stop_animation_preview(self):
        if not hasattr(self,'m_animation_timer'):return
        self.m_animation_timer.stop();self.m_animation_clock.invalidate()
        preview=self.m_animation_preview;self.m_animation_preview=None
        if hasattr(self,'m_animation_play'):self.m_animation_play.setText('▶ Play')
        if hasattr(self,'m_animation_label'):self.m_animation_label.setText('0.00 / 0.00 s')
        if hasattr(self,'m_animation_slider'):
            self.m_animation_slider.blockSignals(True);self.m_animation_slider.setValue(0);self.m_animation_slider.blockSignals(False)
        if not preview:return
        for view,show in zip((self.m_view,self.m_object_view),getattr(self,'m_animation_gizmo_state',(True,False))):
            view.m_show_gizmo=show;view.m_animation_readonly=False
        self.m_tree.setEnabled(True);self.m_properties_tabs.setEnabled(True)
        for view in (self.m_view,self.m_object_view):
            view.set_project(self.m_project,geometry=False)
