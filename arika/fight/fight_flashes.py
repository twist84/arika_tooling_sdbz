"""The flashes and the dust of a match: effects that run where they began.

`c_fighter.m_sparks` tells what begins in a frame. Hits name an entry of a
table (0x2B8A80), which picks one or two effects of `eff/e00`; the others name
the effect itself. `c_flashes` runs them and says what is where; nothing here
draws.
"""
import math
import random

import numpy as np

from arika.stage.breaks import puff_file, puff_look
from arika.fight.effects import c_effect
from arika.fight.native_sound_data import EFFECTS, SPARK
from arika.fight.shots import ENDS, GONE
from arika.rules import nose

MODEL, FILE = 'eff/e00/e00z', 'eff/e00/e%05d.ebz'
GUARDED, STAGE = 50, 200
BY_HAND, SPREAD, RINGS = 4, 5, 21       # effects that the table names
SIZE = 2.0
TRAIL, AHEAD = 22, 7.5                  # 0x1E1230, 0x4F80B0


def flashes(kind):
    """0x4C85B0: effect, group and size of what a hit shows."""
    if kind >= STAGE:
        return [(10 + kind - STAGE, 0, SIZE)]
    if kind >= GUARDED:
        kind -= GUARDED
        return [(7 if 8 <= kind < 16 else 6, 0, SIZE)] + (
            [(SPREAD, 0, SIZE)] if kind >= 16 else [])
    if kind < 16:
        return [(BY_HAND, kind, SIZE)]
    if kind < 20:
        return [(BY_HAND, 12, SIZE), (SPREAD, 0, SIZE)]
    if kind < 24:
        return [(RINGS, 0, (0.5, 1.0, 1.5, 3.0)[kind - 20])]
    return [(6 + (kind >= 32), 0, SIZE)] if kind < 40 else [
        (6, 0, SIZE), (SPREAD, 0, SIZE)] if kind < 48 else [
            (10 + kind - 48, 0, SIZE)]


def turned(place, yaw=0.0, pitch=0.0, size=1.0):
    """The matrix of something that looks somewhere."""
    c, s = math.cos(yaw), math.sin(yaw)
    out, lean = np.eye(4), np.eye(3)
    lean[1:, 1:] = ((math.cos(pitch), -math.sin(pitch)),
                    (math.sin(pitch), math.cos(pitch)))
    out[:3, :3] = np.array(((c, 0, s), (0, 1, 0), (-s, 0, c))) @ lean * size
    out[:3, 3] = place
    return out


class c_flashes:
    def __init__(self, files, chooser=random):
        self.m_files, self.m_chooser = files, chooser
        self.m_running, self.m_trails, self.m_glows = [], {}, {}
        self.m_after = {}                           # one that follows
        self.m_along = []                           # with a shot

    def _effect(self, kind, group=0):
        data = self.m_files.get(FILE % EFFECTS[kind])
        return None if data is None else c_effect(
            data, 1 << group, self.m_chooser)

    def _start(self, kind, group, place, color=None):
        effect = self._effect(kind, group)
        if effect is not None and effect.m_tracks:
            effect.m_color = color                  # 0x38A0F0
            self.m_running.append((effect, place))

    def smoke(self, stage, puffs):
        """0x28FC10: of something that breaks."""
        for puff in puffs:
            name = puff_file(stage, puff['effect'])
            data = self.m_files.get('%s.ebz' % name)
            if data is not None:
                self.m_running.append((
                    c_effect(data, 1, self.m_chooser), turned(
                        puff['position'], size=puff['scale']),
                    puff_look(name)))

    def clear(self):
        self.m_running, self.m_trails, self.m_glows = [], {}, {}
        self.m_after = {}                           # one that follows
        self.m_along = []                           # with a shot

    def step(self, fighters, others=()):
        """After each frame: new ones begin, and all go on."""
        for sparks in (others, *(one.m_sparks for one in fighters)):
            for what, kind, group, place, size, turn, *color in sparks:
                for effect, part, wide in flashes(kind) if what == SPARK else (
                        (kind, group, 1.0),):
                    self._start(effect, part, turned(
                        place, turn, size=size * wide), *color)
        for index, fighter in enumerate(fighters):
            for name, place, *more in fighter.m_flares:
                group, then = (*more, 0, None)[:2] if more else (0, None)
                data = self.m_files.get(name + '.ebz')
                if data is not None:
                    effect = c_effect(data, 1 << group, self.m_chooser)
                    if hasattr(place, 'lies'):          # it goes along
                        self.m_along.append([effect, place, name + 'z'])
                        if then is not None:        # 0x38A0A0
                            self.m_after[id(effect)] = c_effect(
                                data, 1 << then, self.m_chooser)
                        continue
                    self.m_running.append((
                        effect, turned(*place) if len(place) == 4 else (
                            turned(place)), name + 'z'))
            self._trail(index, fighter)
            self._glow(index, fighter)
        self.m_running = [one for one in self.m_running if one[0].step()]
        self.m_along = [one for one in self.m_along if (
            one[1].m_state not in (ENDS, GONE) and getattr(
                one[1], 'm_lit', True) and self._goes_on(one))]

    def _goes_on(self, one):
        """Another effect may follow the one that goes along with a shot."""
        if one[0].step():
            return True
        one[0] = self.m_after.pop(id(one[0]), None)
        return one[0] is not None and one[0].step()

    def _trail(self, index, fighter):
        """0x1E12D0: the light around one who homes in goes along."""
        if not fighter.m_trails:
            self.m_trails.pop(index, None)
            return
        if index not in self.m_trails:
            self.m_trails[index] = [self._effect(TRAIL), None]
        size = fighter.m_moves.m_size
        middle = fighter.reach(fighter, 'Center', (0.0, 0.0, 0.0))
        trail = self.m_trails[index]
        ahead = nose(fighter.m_angle, fighter.m_tumble)
        trail[1] = turned([a + b * AHEAD * size for a, b in zip(
            middle, ahead)], fighter.m_angle, fighter.m_tumble, size)
        if trail[0] is not None and not trail[0].step():
            trail[0] = None

    def _glow(self, index, fighter):
        """0x1F87F0: what is around one during a special move goes along."""
        if fighter.m_glow is None:
            self.m_glows.pop(index, None)
            return
        name, bone, out, group = fighter.m_glow
        model = MODEL if name.startswith('eff/e00/') else name + 'z'
        if self.m_glows.get(index, (None,) * 4)[3] != (name, group):
            data = self.m_files.get(name + '.ebz')
            self.m_glows[index] = [None if data is None else c_effect(
                data, 1 << group, self.m_chooser), None, model, (name, group)]
        mine = self.m_glows[index]
        mine[1] = turned(fighter.reach(fighter, bone, out if isinstance(
            out, tuple) else (out, 0.0, 0.0)),
                         fighter.m_angle, fighter.m_tumble)
        if mine[0] is not None and not mine[0].step():
            mine[0] = None

    def copies(self):
        """(where the effect is, a `c_copy`, whose shapes) of all seen now."""
        for effect, place, *model in [
                *self.m_running, *([effect, turned(*shot.lies()), name]
                                   for effect, shot, name in self.m_along),
                *self.m_trails.values(),
                *(glow[:3] for glow in self.m_glows.values())]:
            if effect is not None:
                color = getattr(effect, 'm_color', None)
                for copy in effect.copies():
                    if color is not None:
                        copy = copy._replace(tint=tuple(
                            a * b for a, b in zip(copy.tint, color)))
                    yield place, copy, *(model or (MODEL,))
