"""Deterministic EU-beta kind-6 model: hit points, break, switch and reset.

What happens is decided in `arika_rules::stage_state`; here the stage is read,
and what happened is reported.

Each operation reproduces instruction effects listed in
arika/stage/native_stage_damage.py, arika/stage/native_stage_controls.py and
arika/stage/native_stage_state_switch.py. This is not an EE interpreter: break
handler objects, debris effects and camera culling are not modelled, and
nothing here was observed in a running game. All state is in memory; authored
STG and glTF data are never changed.
"""

from arika.stage.native_stage_controls import (
    INITIAL_MASK, inspect_native_initial_stage_state,
    native_stage_preview_hidden_nodes,
)
from arika.stage.native_stage_damage import (
    CASCADE_DAMAGE, DAMAGE_FUNCTION, DRAW_BLOCK_MASK, STAGE_RESET_FUNCTION,
    native_stage_hit_points,
)
from arika.stage.native_stage_state_switch import (
    ALTERNATE_FUNCTION, RESTORE_FUNCTION,
)

from arika.rules import c_stage_state

INT32_MAX = 0x7FFFFFFF
UINT32_MAX = 0xFFFFFFFF
UPDATE_PASS_FUNCTION = 0x1C4180
HIT_NODE_KIND = 3  # the loader builds CHitNode objects (type bit 0x20)


def _word(value, description):
    if type(value) is not int or not 0 <= value <= UINT32_MAX:
        raise ValueError('%s must be an unsigned 32-bit integer' % description)
    return value


class c_native_stage_state_runtime:
    """Kind-6 controls of one parsed stage, keyed by STG node index."""

    def __init__(self, scene, initial_target_flags=None):
        self.m_scene = scene
        self.m_nodes = scene['nodes']
        initial = inspect_native_initial_stage_state(scene)
        self.m_unknowns = [
            text for text in initial['conflicts_or_unresolved']
            if 'overlaps' not in text]
        self.m_roots = (scene['effect_root'], scene['stage_root'])
        self.m_kinds, self.m_most = {}, {}    # of each control, in order
        self.m_targets = {}
        flags = {}
        self.m_events = []
        for root in self.m_roots:
            for index in self._preorder(root):
                control = self.m_nodes[index].get('state_control')
                if control is None or index in self.m_kinds:
                    continue
                maximum = native_stage_hit_points(control['parameter_index'])
                if maximum is None:
                    self.m_unknowns.append(
                        'control %d: hit-point index %d outside the native table'
                        % (index, control['parameter_index']))
                self.m_kinds[index] = {
                    'hit_point_index': control['parameter_index'],
                    'handler_index': control['handler_index'],
                }
                self.m_most[index] = maximum
                self.m_targets[index] = {}
        claims = {}
        for action in initial['native_mask_actions']:
            target = action['target_node']
            self.m_targets[action['controller_node']][action['role']] = target
            flags.setdefault(target, 0)
            claims[target] = claims.get(target, 0) + 1
        self.m_shared_targets = {
            target for target, count in claims.items() if count > 1}
        supplied = initial_target_flags or {}
        if not isinstance(supplied, dict):
            raise ValueError('initial target flags must be a mapping')
        for key, value in supplied.items():
            if type(key) is not int or key not in flags:
                raise ValueError('initial flag target is not resolved')
            flags[key] = _word(value, 'target flags')
        self.m_rules = c_stage_state(
            [(node['children'], node['kind'] == HIT_NODE_KIND)
             for node in self.m_nodes], list(self.m_roots),
            [(index, self.m_most[index], self.m_targets[index].get('primary'),
              self.m_targets[index].get('secondary'))
             for index in self.m_kinds],
            list(flags.items()), CASCADE_DAMAGE)
        self.m_events = []

    @property
    def m_controllers(self):
        """Of each control: phase, hit points, and what its file tells."""
        return {node: {'phase': phase, 'hit_points': left,
                       'max_hit_points': most, **self.m_kinds[node]}
                for node, phase, left, most in self.m_rules.controls()}

    @property
    def m_target_flags(self):
        return dict(self.m_rules.flags())

    @property
    def m_hit_disabled(self):
        return set(self.m_rules.hit_disabled())

    # -- tree helpers -------------------------------------------------------

    def _preorder(self, root):
        stack = [root]
        while stack:
            index = stack.pop()
            yield index
            stack.extend(reversed(self.m_nodes[index]['children']))

    def _controller(self, controller_node):
        if (type(controller_node) is not int or
                controller_node not in self.m_controllers):
            raise ValueError('unknown kind-6 controller node')
        return self.m_controllers[controller_node]

    def _record(self, controller_node, event, pc, applied, reason='', **extra):
        report = dict(
            controller_node=controller_node, event=event, pc=pc,
            applied=applied, reason=reason, emulated_ee_execution=False,
            **extra)
        self.m_events.append(report)
        return dict(report)

    # -- operations ---------------------------------------------------------

    def reset_to_initial(self):
        """Editor reset: replay constructor and loader effects from scratch.

        The native stage reset is stage_reset(); it does not always restore
        this exact state.
        """
        self.m_rules.reset_to_initial()
        self.m_events = []
        return self.snapshot()

    def stage_reset(self):
        """Apply 0x240220: refill hit points, then re-seat outermost controls."""
        self.m_rules.stage_reset()
        return self._record(None, 'stage_reset', STAGE_RESET_FUNCTION, True)

    def apply_damage(self, controller_node, amount):
        """Call 0x2403D0 with an explicit amount of damage."""
        self._controller(controller_node)
        if type(amount) is not int or not 0 <= amount <= INT32_MAX:
            raise ValueError('damage must be a non-negative 32-bit integer')
        outcome, broken = self.m_rules.damage(controller_node, amount)
        controller = self.m_controllers[controller_node]
        reasons = {
            'survived': '%s hit points left' % controller['hit_points'],
            'broken': 'switches on the next update pass',
            'ignored': ('unbreakable: starts with 0 hit points'
                        if controller['max_hit_points'] == 0
                        else 'already broken'),
            'unknown': 'hit-point index outside the native table',
        }
        return self._record(
            controller_node, 'damage', DAMAGE_FUNCTION,
            outcome in ('survived', 'broken'), reasons[outcome],
            outcome=outcome, amount=amount, broken_controllers=broken)

    def advance(self, passes=1):
        """Run update passes (0x1C4180): broken controls switch their targets.

        Assumes every clip node is in view and every LOD level is active; the
        game skips controls below ones that are not. How often the game runs
        this pass is not established, so a pass is not called a frame.
        """
        if type(passes) is not int or passes < 1:
            raise ValueError('passes must be a positive integer')
        switched, waiting = self.m_rules.advance(passes)
        reason = '%d switched' % len(switched)
        if waiting:
            reason += ', %d broken but inside a hidden object' % len(waiting)
        return self._record(
            None, 'update_pass', UPDATE_PASS_FUNCTION, True, reason,
            passes=passes, switched_controllers=switched,
            waiting_controllers=waiting, original_clock_emulated=False)

    def switch(self, controller_node):
        """Invoke only the vtable +0x18 callback 0x240710 on one control."""
        self._controller(controller_node)
        if not self.m_rules.switch(controller_node):
            return self._record(controller_node, 'switch', ALTERNATE_FUNCTION,
                                False, 'controller +0x54 != 1')
        return self._record(controller_node, 'switch', ALTERNATE_FUNCTION, True)

    def restore(self, controller_node):
        """Invoke only 0x240910 on one control; phase and hit points stay."""
        self._controller(controller_node)
        self.m_rules.restore(controller_node)
        return self._record(controller_node, 'direct_restore',
                            RESTORE_FUNCTION, True,
                            'phase and hit points unchanged')

    # -- reporting ----------------------------------------------------------

    def snapshot(self):
        return {
            'controllers': {
                key: dict(value) for key, value in self.m_controllers.items()
            },
            'target_flags': dict(self.m_target_flags),
            'hit_disabled_nodes': sorted(self.m_hit_disabled),
            'mask': INITIAL_MASK,
            'unresolved': list(self.m_unknowns),
            'event_count': len(self.m_events),
            'original_runtime_executed': False,
            'preview_only': True,
        }

    def preview(self, document):
        """Map draw-blocked subtrees to exact glTF source nodes.

        Bit 0x200 stops the native draw pass at that node, so everything below
        is hidden too. Targets claimed more than once are left visible: their
        final flags depend on native write order. No shipped stage has one.
        """
        warnings = list(self.m_unknowns)
        hidden_roots = []
        for target, flags in sorted(self.m_target_flags.items()):
            if not flags & DRAW_BLOCK_MASK:
                continue
            if target in self.m_shared_targets:
                warnings.append(
                    'target %d: claimed by several controls; not hidden' % target)
            else:
                hidden_roots.append(target)
        state = self.snapshot()
        state['conflicts_or_unresolved'] = warnings
        state['preview_suppressed_root_nodes'] = list(hidden_roots)
        state['runtime_transition_observed'] = False
        return native_stage_preview_hidden_nodes(
            self.m_scene, document, hidden_roots, state)
