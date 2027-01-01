"""What breaks on a stage during a match, and what that sounds like.

Blows (0x2AE200) and shots (0x2AF1C0) take from the hit points of a thing. Its
two halves and the things inside of it are those of
`native_stage_state_runtime.py`, its debris that of
`arika/editor/stage_break_preview.py`. The game only repairs a stage when it
loads the next match (0x4126A4), so a round goes on with what the last one
left.
"""
import numpy as np

from arika.fight.native_sound_data import OWN_CUES, STAGE_CUES
from arika.stage.native_stage_break_effects import native_break_handler
from arika.stage.native_stage_state_runtime import c_native_stage_state_runtime
from arika.stage.stage_walls import world_matrix

NO_STAGE = 0x4000D00            # hits that do nothing to it (0x2AE264)
NEITHER = 0x1000000             # nor these to anybody (0x2ADBCC)
MOST_THINGS = 4                 # that one blow meets (0x1D0090)
ALL_OF_IT = 165000
# The effects of what breaks: their files (0x48E8C0), and which of them a
# number means on a stage (its methods +0x4C and +0x50).
FILES = tuple('eff/se00/se000%d' % number for number in (
    28, 30, 32, 33, 35, 51, 52, 66, 67, 68))
_TOWN = {**dict.fromkeys(range(9), 1), 9: 3, 10: 3, 11: 3, 12: 4}
PUFFS = {1: {0: 0, 2: 0, 3: 1}, 2: _TOWN,
         3: {0: 1, 1: 1, 2: 4, 3: 1, 4: 1, 5: 2, 6: 3}, 4: {1: 4},
         5: {0: 0, 1: 1, 2: 4},
         6: {0: 1, 1: 1, 2: 1, 3: 1, 4: 5, 5: 5, 6: 5, 7: 6},
         7: {3: 1, 4: 3, 5: 3, 6: 4}, 8: {0: 0, 2: 0, 3: 1}, 9: _TOWN,
         10: {14: 0}, 12: {0: 0}}


def puff_file(stage, effect):
    """The effect of a puff of dust, or None."""
    row = PUFFS.get(stage, {}).get(effect)
    return None if row is None else FILES[row]


def puff_look(name):
    """The model of it, which most of them share."""
    return (name if name in FILES[8:] else FILES[0]) + 'z'


def puff_files(stage):
    """All files of what may break there."""
    names = {FILES[row] for row in PUFFS.get(stage, {}).values()}
    looks = {puff_look(name) for name in names}
    return sorted([name + '.ebz' for name in names] + [
        name + kind for name in looks for kind in ('.mdl', '.pix')])


class c_stage_things:
    """The things of a stage by the node that tells of their two halves."""

    def __init__(self, scene, stage):
        self.m_nodes, self.m_stage = scene['nodes'], '%02d' % stage
        self.m_state = c_native_stage_state_runtime(scene)
        self.m_places = self._find_places(scene['stage_root'])
        self.repair()

    def repair(self):
        """0x240220"""
        self.m_state.reset_to_initial()
        self.m_broken = set()                   # nodes; the walls have it too
        self.rest()

    def rest(self):
        """A frame begins."""
        self.m_struck, self.m_shaken, self.m_sounds = [], [], []

    def _find_places(self, root):
        """Where each is: its first node that has a place (0x1BE3B0)."""
        places, waiting = {}, [(root, np.eye(4), ())]
        while waiting:
            index, parent, asking = waiting.pop()
            node = self.m_nodes[index]
            world = world_matrix(node, parent)
            if 'translation' in node:
                for one in asking:
                    places.setdefault(one, tuple(world[:3, 3].tolist()))
                asking = ()
            if node.get('state_control'):
                asking = (*asking, index)
            # The first child finds a place before the others do.
            waiting += [(child, world, asking)
                        for child in reversed(node['children'])]
        return places

    def left(self, node):
        """Its hit points."""
        return self.m_state.m_controllers[node]['hit_points']

    def hurt(self, node, damage, spot, way, power):
        """0x2403D0: something meets it at a spot, on its way."""
        if node not in self.m_state.m_controllers:
            return
        report = self.m_state.apply_damage(node, int(damage))
        if report['outcome'] == 'survived':
            handler = self._handler(node)
            if handler:
                self._sound(handler['hit_sound'], node)
                if handler['shakes_when_hit']:
                    self.m_shaken.append(node)
        # Those inside of it come first, but the debris has no order.
        for one in report['broken_controllers']:
            self.m_struck.append((one, tuple(spot), tuple(way), power))
            handler = self._handler(one)
            for sound in handler['break_sounds'] if handler else ():
                self._sound(sound, one)

    def _handler(self, node):
        return native_break_handler(self.m_stage, self.m_nodes[node][
            'state_control']['handler_index'])

    def _sound(self, sound, node):
        if sound:
            bank, cue, reach = sound
            name, cues = OWN_CUES[bank] if bank else (None, STAGE_CUES)
            self.m_sounds.append((
                (name, cues[cue]) if name else cues[cue], reach,
                self.m_places.get(node, (0.0, 0.0, 0.0))))

    def turn(self):
        """0x240710: what broke in this frame shows its other half."""
        if self.m_struck:
            self.m_state.advance()
            self.m_broken.update(
                node for node, control in self.m_state.m_controllers.items()
                if control['phase'])

    def broke(self, nodes):
        """They broke before the match."""
        for node in nodes:
            self.m_state.apply_damage(node, ALL_OF_IT)
        if nodes:
            self.m_state.advance()
            self.m_broken.update(nodes)
