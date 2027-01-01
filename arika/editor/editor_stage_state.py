"""The state of a stage in the editor: what breaks, and what shows then.

Nothing here is saved. `c_stage_state_view` is for the views, and
`c_stage_state_tools` for the window with the menus.
"""
import random

from PySide6 import QtCore as C,QtGui as G,QtWidgets as W

from arika.stage.native_stage_break_effects import native_break_handler,stage_number
from arika.stage.native_stage_damage import CASCADE_DAMAGE
from arika.stage.native_stage_state_runtime import INT32_MAX,c_native_stage_state_runtime
from arika.stage.native_stage_state_switch import (
    SCENARIO_NAMES, native_stage_scenario_preview_hidden_nodes,
)
from arika.editor.scene_state import hidden_nodes
from arika.editor.stage_break_preview import UPDATES_PER_SECOND,c_stage_break_preview,describe_break


class c_stage_state_view:
    """What a view hides and draws besides what the project says."""

    def start_stage_state(self):
        # An optional, nonpersistent preview of the exact kind-6 0x300 masks.
        # It is separate from user-authored Show/Hide state and exported glTF.
        self.m_native_initial_state_preview=False
        self.m_native_stage_scenario='initial'
        self.m_native_stage_hidden=set()
        self.m_native_stage_state_hidden={}
        self.m_native_stage_state_reports={}
        self.m_native_runtime_active=False
        self.m_native_runtime_model=None
        self.m_native_runtime_hidden=set()
        self.m_break_preview=None
        self.m_authored_hidden=set()

    def set_stage_state(self,project):
        """Before `project` takes the place of the one that is shown."""
        if project is not self.m_project:
            # Never carry an old stage's diagnostic overlay into a new project.
            self.m_native_runtime_active=False
            self.m_native_runtime_model=None
            self.m_native_runtime_hidden=set()
            self.m_break_preview=None
        self.m_native_stage_hidden=set()
        self.m_native_stage_state_hidden={}
        self.m_native_stage_state_reports={}
        self.m_authored_hidden=(hidden_nodes(project.m_document)
                               if project is not None else set())
        stage=getattr(project,'m_stage',None) if project is not None else None
        if stage is not None and getattr(stage,'m_scene',None) is not None:
            for scenario in SCENARIO_NAMES:
                # Alternate mode is explicitly a *hypothetical* phase-1
                # outcome; no EE callback or destruction event is executed.
                phase=1 if scenario=='switched' else None
                report=native_stage_scenario_preview_hidden_nodes(
                    stage.m_scene,project.m_document,
                    scenario=scenario,assumed_phase_word=phase)
                self.m_native_stage_state_reports[scenario]=report
                self.m_native_stage_state_hidden[scenario]=set(
                    report['hidden_gltf_nodes'])
            self.m_native_stage_hidden=set(
                self.m_native_stage_state_hidden['initial'])
            if self.m_native_runtime_active and self.m_native_runtime_model:
                current=self.m_native_runtime_model.preview(project.m_document)
                self.m_native_runtime_hidden=set(current['hidden_gltf_nodes'])

    def effective_hidden_nodes(self):
        """Combine authored state with optional nonpersistent native preview."""
        if not self.m_native_initial_state_preview:
            return set(self.m_authored_hidden)
        overlay=(self.m_native_runtime_hidden
                 if self.m_native_runtime_active else
                 self.m_native_stage_state_hidden.get(
                     self.m_native_stage_scenario,set()))
        return self.m_authored_hidden | overlay

    def draw_stage_state(self):
        """Before a frame: what its renderer hides, and the pieces that fly."""
        if self.m_project is None:return
        self.m_renderer.m_hidden=self.effective_hidden_nodes()
        effects=self.m_break_preview
        self.m_renderer.set_transients(
            effects.draws() if effects else (),
            effects.shifts() if effects else {})


class c_stage_state_tools:
    """The menus for it, and what they do."""

    def start_stage_state(self):
        self.m_native_stage_runtime=None
        self.m_native_runtime_project=None
        self.m_break_preview=None;self.m_break_clock=C.QElapsedTimer()
        self.m_break_updates=0;self.m_break_switch=False;self.m_break_text=''
        self.m_break_timer=C.QTimer(self);self.m_break_timer.timeout.connect(self.break_effect_tick)

    def build_stage_state_menu(self,options):
        self.m_native_stage_state_action=options.addAction(
            'Preview native stage state (kind 6)')
        self.m_native_stage_state_action.setCheckable(True)
        self.m_native_stage_state_action.setToolTip(
            'Diagnostic only: visualize original kind-6 mask outcomes. '
            'No callbacks are executed, and no STG, project, collision '
            'or authored Show/Hide state is modified.')
        self.m_native_stage_state_action.toggled.connect(
            self.toggle_native_stage_initial_state)
        state_menu=options.addMenu('Native stage state scenario')
        self.m_native_state_actions={}
        self.m_native_stage_state_group=G.QActionGroup(self)
        self.m_native_stage_state_group.setExclusive(True)
        for scenario,label in (
                ('initial','Initial — secondary suppressed'),
                ('switched','Switched — assume original phase 1'),
                ('restored','Restored — direct helper outcome')):
            action=state_menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(scenario=='initial')
            action.setToolTip(
                'Static ELF-derived scenario; does NOT imply the '
                'game event, rendering or destruction occurred.')
            self.m_native_stage_state_group.addAction(action)
            action.triggered.connect(
                lambda checked=False,mode=scenario:
                    self.set_native_stage_scenario(mode))
            self.m_native_state_actions[scenario]=action
        options.addSeparator()
        runtime_menu=options.addMenu('Native stage runtime (diagnostic)')
        self.m_native_runtime_action=runtime_menu.addAction(
            'Use controller runtime preview')
        self.m_native_runtime_action.setCheckable(True)
        self.m_native_runtime_action.setToolTip(
            'In-memory model of breakable stage objects: hit points, break, '
            'switch, reset and recovered debris. Never changes saved '
            'project data.')
        self.m_native_runtime_action.toggled.connect(
            self.toggle_native_stage_runtime)
        for label,event in (
                ('Reset controller state (editor)','reset'),
                ('Run native stage reset','stage_reset'),
                ('Hit object…','damage'),
                ('Break object','break'),
                ('Advance one update pass','advance'),
                ('Invoke gated switch callback','switch'),
                ('Invoke direct restore helper','restore'),
                ('Inspect hit points and phases','inspect')):
            action=runtime_menu.addAction(label)
            action.triggered.connect(
                lambda checked=False,event=event:
                    self.native_stage_runtime_event(event))

    def sync_stage_state_controls(self):
        for action,checked in (
                (self.m_native_stage_state_action,self.m_view.m_native_initial_state_preview),
                (self.m_native_runtime_action,self.m_view.m_native_runtime_active),
                *((action,scenario==self.m_view.m_native_stage_scenario)
                  for scenario,action in self.m_native_state_actions.items())):
            action.blockSignals(True);action.setChecked(checked);action.blockSignals(False)

    def set_native_stage_scenario(self,scenario):
        """Change *hypothetical* original mask state, without editing assets."""
        if scenario not in SCENARIO_NAMES:
            raise ValueError('unknown native stage state scenario')
        if self.m_native_runtime_action.isChecked():
            self.m_native_runtime_action.setChecked(False)
        for view in (self.m_view,self.m_object_view):
            view.m_native_stage_scenario=scenario
            view.request_draw()
        for mode,action in self.m_native_state_actions.items():
            action.blockSignals(True)
            action.setChecked(mode==scenario)
            action.blockSignals(False)
        self._report_native_stage_preview()

    def _report_native_stage_preview(self):
        if self.m_view.m_native_runtime_active:
            self._report_native_stage_runtime()
            return
        if not self.m_view.m_native_initial_state_preview:
            self.statusBar().showMessage(
                'Native stage-state preview disabled; original STG and '
                'authored Show/Hide state retained.')
            return
        scenario=self.m_view.m_native_stage_scenario
        report=self.m_view.m_native_stage_state_reports.get(scenario)
        if report is None:
            self.statusBar().showMessage(
                'No parsed kind-6 stage controls to preview.')
            return
        details=report['stage_state']
        assumed=('hypothetical phase +0x54 == 1; '
                 if scenario=='switched' else '')
        self.statusBar().showMessage(
            'Diagnostic only: %s — %s%d controls, %d preview-hidden '
            'objects, %d unresolved/ambiguous. NOT observed native '
            'visibility or destruction.' %
            (scenario, assumed, details['native_control_count'],
             len(report['hidden_gltf_nodes']),
             len(details['conflicts_or_unresolved'])+
             len(report['skipped_mappings'])))

    def toggle_native_stage_initial_state(self,enabled):
        """Opt-in scenario overlay; neither STG nor saved Show state changes."""
        checked=bool(enabled)
        for view in (self.m_view,self.m_object_view):
            view.m_native_initial_state_preview=checked
            view.request_draw()
        self._report_native_stage_preview()

    def _native_stage_runtime_session(self):
        project=self.m_project
        stage=getattr(project,'m_stage',None) if project else None
        scene=getattr(stage,'m_scene',None) if stage else None
        if scene is None:
            self.statusBar().showMessage(
                'No parsed STG stage for kind-6 runtime diagnostics.')
            return None
        if (self.m_native_stage_runtime is None or
                self.m_native_runtime_project is not project):
            self.m_native_stage_runtime=c_native_stage_state_runtime(scene)
            self.m_native_runtime_project=project
            self.stop_break_effects()
        return self.m_native_stage_runtime

    def _break_effects(self):
        """Break-effect preview for the open document; None if unavailable."""
        project=self.m_project
        stage=stage_number(getattr(project.m_stage,'m_path',None))
        if stage is None:
            return None
        preview=self.m_break_preview
        if preview is None or preview.m_document is not project.m_document:
            preview=c_stage_break_preview(
                project.m_stage.m_scene,project.m_document,stage)
            self.m_break_preview=preview
        return preview

    def start_break_effects(self,result):
        """Play what a hit or break sets off; return status text."""
        preview=self._break_effects()
        if preview is None:
            return 'Stage number unknown, so no break effects.'
        worlds,_=self.m_view.world_transforms()
        toward=self.m_view.camera_axes()[2]
        reports=[preview.start_break(
            controller,worlds,toward,seed=random.getrandbits(64))
            for controller in result.get('broken_controllers',())]
        # 0x2405CC: an unbreakable object still reacts to a hit.
        state=self.m_native_stage_runtime.m_controllers.get(result['controller_node'],{})
        if (result.get('outcome')=='survived' or
                result.get('outcome')=='ignored' and state.get('max_hit_points')==0):
            preview.start_hit(result['controller_node'],worlds)
        if preview.running and not self.m_break_timer.isActive():
            for view in (self.m_view,self.m_object_view):
                view.m_break_preview=preview
            self.m_break_updates=0
            self.m_break_clock.start()
            self.m_break_timer.start(1000//UPDATES_PER_SECOND)
        text=' '.join(describe_break(report) for report in reports[:1])
        if len(reports)>1:
            text+=' %d nested effects.' % (len(reports)-1)
        if any(report['playing'] for report in reports):
            self.m_break_switch=True
            self.m_break_text=text
        return text

    def break_effect_tick(self):
        preview=self.m_break_preview
        if (preview is None or self.m_project is None or
                preview.m_document is not self.m_project.m_document):
            self.stop_break_effects()
            return
        due=self.m_break_clock.elapsed()*UPDATES_PER_SECOND//1000
        updates=min(5,due-self.m_break_updates)
        if updates<=0:
            return
        if self.m_break_switch:
            # The game swaps the halves on its next update pass, so do it here
            # rather than play debris around an intact object.
            self.m_break_switch=False
            self.m_native_stage_runtime.advance(1)
            self.refresh_native_stage_runtime()
            self._report_native_stage_runtime(self.m_break_text)
        self.m_break_updates=due
        if not preview.update(updates):
            self.stop_break_effects()
        for view in (self.m_view,self.m_object_view):
            view.request_draw()

    def stop_break_effects(self):
        self.m_break_timer.stop()
        self.m_break_preview=None;self.m_break_switch=False
        for view in (self.m_view,self.m_object_view):
            view.m_break_preview=None
            view.request_draw()

    def _report_native_stage_runtime(self,extra=''):
        runtime=self.m_native_stage_runtime
        if runtime is None:
            return
        state=runtime.snapshot()
        controls=list(state['controllers'].values())
        broken=sum(value['phase']==1 for value in controls)
        switched=sum(value['phase']>1 for value in controls)
        self.statusBar().showMessage(
            'Kind-6 stage model: %d controls, %d broken and waiting, '
            '%d switched. %s Not saved.' %
            (len(controls),broken,switched,extra))

    def refresh_native_stage_runtime(self):
        runtime=self._native_stage_runtime_session()
        if runtime is None:
            return None
        report=runtime.preview(self.m_project.m_document)
        for view in (self.m_view,self.m_object_view):
            view.m_native_runtime_model=runtime
            view.m_native_runtime_active=bool(
                self.m_native_runtime_action.isChecked())
            view.m_native_runtime_hidden=set(report['hidden_gltf_nodes'])
            view.request_draw()
        self._report_native_stage_runtime(
            '%d visually suppressed, %d ambiguous source mappings.' %
            (len(report['hidden_gltf_nodes']),
             len(report['skipped_mappings'])))
        return report

    def toggle_native_stage_runtime(self,enabled):
        if enabled:
            if not self.m_native_stage_state_action.isChecked():
                self.m_native_stage_state_action.setChecked(True)
            self.refresh_native_stage_runtime()
        else:
            self.stop_break_effects()
            for view in (self.m_view,self.m_object_view):
                view.m_native_runtime_active=False
                view.request_draw()
            self._report_native_stage_preview()

    def _native_stage_runtime_controller(self,runtime):
        keys=sorted(runtime.m_controllers)
        if not keys:
            self.statusBar().showMessage('No live kind-6 controllers in stage.')
            return None
        if len(keys)==1:
            return keys[0]
        names=['%d — %s (%s)' %
               (key,self.m_project.m_stage.m_scene['nodes'][key]['name'],
                self._native_hit_points_text(runtime.m_controllers[key]))
               for key in keys]
        selected,ok=W.QInputDialog.getItem(
            self,'Native kind-6 controller','Control:',names,0,False)
        return keys[names.index(selected)] if ok else None

    @staticmethod
    def _native_hit_points_text(controller):
        if controller['max_hit_points'] is None:
            return 'hit points unknown'
        if controller['max_hit_points']==0:
            return 'unbreakable'
        return '%d/%d HP' % (max(0,controller['hit_points']),
                             controller['max_hit_points'])

    def _break_handler_text(self,controller):
        stage=stage_number(getattr(self.m_project.m_stage,'m_path',None))
        index=self.m_project.m_stage.m_scene['nodes'][controller][
            'state_control']['handler_index']
        if stage is None:
            return 'break handler %d' % index
        handler=native_break_handler(stage,index)
        return handler['class'] if handler else 'no break effect'

    def native_stage_runtime_event(self,event,amount=None):
        """Dispatch an explicit diagnostic; never touch STG or glTF state."""
        runtime=self._native_stage_runtime_session()
        if runtime is None:
            return None
        if event=='inspect':
            info=runtime.snapshot()
            nodes=self.m_project.m_stage.m_scene['nodes']
            message='\n'.join(
                '%d — %s: %s, phase %d, %s' %
                (key,nodes[key]['name'],self._native_hit_points_text(value),
                 value['phase'],self._break_handler_text(key))
                for key,value in info['controllers'].items())
            box=W.QMessageBox(self)
            box.setWindowTitle('Native stage runtime')
            box.setText('%d kind-6 controls' % len(info['controllers']))
            box.setInformativeText(
                'Phase 0: intact. 1: broken, switches on the next update '
                'pass. 2: switched.')
            box.setDetailedText(message)
            box.exec()
            return info
        effect=''
        if event in ('reset','stage_reset','restore'):
            self.stop_break_effects()
        if event=='reset':
            result=runtime.reset_to_initial()
        elif event=='stage_reset':
            result=runtime.stage_reset()
        elif event=='advance':
            result=runtime.advance(1)
        else:
            controller=self._native_stage_runtime_controller(runtime)
            if controller is None:
                return None
            if event=='damage':
                if amount is None:
                    amount,ok=W.QInputDialog.getInt(
                        self,'Hit stage object','Damage:',20,0,INT32_MAX)
                    if not ok:
                        return None
                result=runtime.apply_damage(controller,amount)
            elif event=='break':
                result=runtime.apply_damage(controller,CASCADE_DAMAGE)
            elif event=='switch':
                result=runtime.switch(controller)
            elif event=='restore':
                result=runtime.restore(controller)
            else:
                raise ValueError('unknown diagnostic kind-6 event')
        if not self.m_native_runtime_action.isChecked():
            self.m_native_runtime_action.setChecked(True)
        self.refresh_native_stage_runtime()
        if event in ('damage','break'):
            effect=self.start_break_effects(result)
        self._report_native_stage_runtime(
            '%s: %s. %s' %
            (event.replace('_',' ').capitalize(),
             result.get('reason') or 'done',effect))
        return result
