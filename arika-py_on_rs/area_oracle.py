"""Runs the way to the other area with the code of a supplied ELF.

0x256D80 begins that of stage 4 and 0x256EE0 plays it, for two fighters that
only have a place and a speed; 0x27E0F0 and 0x27E820 are those of stage 3. What
they ask for goes into the log of `c_native_last`. `asks` is the question of a
stage whether a blow leads there: 0x252BC0 and 0x279850.
"""
import struct

from last_fight_oracle import c_native_last
from scenes_oracle import number

SCENES = {3: (0x27E0F0, 0x27E820), 4: (0x256D80, 0x256EE0)}
ASKS = {3: 0x279850, 4: 0x252BC0}
WORLD, CAMERAS = 0x4FE4F8, 0x4FE500
# Dust, its place, turn, size and colour.
DUST = 0x3899D0, 0x38A0B0, 0x38A0F0, 0x38A120, 0x38A150, 0x38A180


class c_native_way(c_native_last):
    def __init__(self, elf, area, places, lasts, stage=4, behind=False):
        """`lasts` is after how many frames the blow of the first is over."""
        super().__init__(elf, SCENES[stage])
        ee, say = self.m_ee, self._say
        nothing = lambda *_: 0
        self.m_area, self.m_ends = area, lasts
        self.m_moves = {who: [list(place), [0.0] * 3, [0.0] * 3, 0]
                        for who, place in zip(self.m_people, places)}
        self.m_before = {who: list(place) for who, place in zip(
            self.m_people, places)}
        ee.write_int(self.m_stage + 0x28, area, 4)
        engine, world = ee.word(CAMERAS), ee.allocate(16)
        for offset in (132, 140):
            ee.write_int(engine + offset, ee.allocate(0x500), 4)
        ee.write_int(WORLD, world, 4)
        ee.write_int(world, ee.allocate(0x100), 4)
        ee.write_int(ee.word(world) + 52, 0x7F0000, 4)      # asks nobody
        ee.write_int(self.m_people[0] + 0x520, 2 * behind, 4)
        for who in self.m_people:
            for offset in (0x1840, 0x1844, 0x1870, 0x1888):
                ee.write_int(who + offset, ee.allocate(0x40), 4)
        del ee.m_stubs[0x1CC1A0]                # the stance is real
        ee.m_stubs.update({
            0x7F0000 + 52: self._drifts,
            0x7F0000 + 64: self._puts,
            0x7F0000 + 76: lambda out, who, *_: self._gives(
                out, self.m_moves[who][0]),
            0x7F0000 + 80: self._was,
            0x7F0000 + 128: self._forgets,
            0x1CD980: self._advances, 0x1CDAE0: self._is_over,
            0x1CD860: self._plays,
            0x300E10: lambda who, at, *_: self._keeps(who, 1, at),
            0x301130: lambda who, at, *_: self._keeps(who, 2, at),
            0x23A430: lambda _stage, state, *_: say('area', state),
            0x1E56F0: lambda _sounds, blow, *_: say('shouts', blow),
            0x1E57F0: lambda _sounds, sound, *_: say('own', sound),
            0x240E20: lambda bank, sound, *_: say('thud', bank, sound),
            0x1A4CE0: self._crosses,
            0x2B2180: lambda _camera, _by, frames, *_: say('eye', frames),
            0x2B2380: lambda _camera, _by, frames, *_: say('target', frames, *(
                round(number(ee.m_floats[12 + axis]), 3)
                for axis in range(3))),
            0x2B2600: lambda _camera, frames, *_: say(
                'view', frames, round(number(ee.m_floats[12]), 4))})
        ee.m_stubs.update(dict.fromkeys((
            0x1D0180, 0x1D2C50, 0x300FA0, 0x301CC0, 0x301B20, 0x1E61B0,
            0x1E6130, 0x1F5440, 0x1D2E10, 0x2B1C00, 0x23AAE0, 0x106AC0,
            0x1C4550, 0x1C6140, 0x1A5B80, 0x1CB5E0, *DUST), nothing))

    def _gives(self, out, place):
        self.m_ee.write(out, struct.pack('<4f', *place, 1.0))
        return out

    def _was(self, out, who, *_):
        self.m_asked = who                      # whose way is looked at next
        return self._gives(out, self.m_before[who])

    def _puts(self, who, at, *_):
        self.m_moves[who][0] = list(struct.unpack(
            '<3f', self.m_ee.read(at, 12)))
        return self._say('place', self._who(who), *self._floats(at, 3))

    def _forgets(self, who, at, *_):
        """Where it was a frame ago, too."""
        self.m_before[who] = list(struct.unpack(
            '<3f', self.m_ee.read(at, 12)))
        return 0

    def _keeps(self, who, which, at):
        self.m_moves[who][which] = list(struct.unpack(
            '<3f', self.m_ee.read(at, 12)))
        return 0

    def _drifts(self, who, *_):
        place, speed, pull, _age = self.m_moves[who]
        self.m_before[who] = list(place)
        for axis in range(3):
            place[axis] += speed[axis]
            speed[axis] += pull[axis]
        return 0

    def _plays(self, who, slot, index, *_):
        self.m_moves[who][3] = 0
        self._frame(who, 0)
        return self._say('play', self._who(who), slot, index)

    def _advances(self, who, *_):
        self.m_moves[who][3] += 1
        self._frame(who, self.m_moves[who][3])
        return 0

    def _frame(self, who, frame):
        self.m_ee.write_int(self.m_ee.word(who + 0x7B8) + 152, frame, 4)

    def _is_over(self, who, *_):
        return int(self.m_moves[who][3] >= self.m_ends)

    def _crosses(self, *_):
        """The ground is at 9.7, and it was gone through in this frame."""
        who = self.m_asked
        return int((self.m_before[who][1] - 9.7) * (
            self.m_moves[who][0][1] - 9.7) <= 0)

    def places(self):
        return [tuple(round(one, 2) for one in self.m_moves[who][0])
                for who in self.m_people]

    def view(self):
        """Eye and target of the camera of the film."""
        ee = self.m_ee
        camera = ee.word(ee.word(CAMERAS) + 144) + 16
        return (self._floats(camera + 0x150, 3),
                self._floats(camera + 0x160, 3))

    def asks(self, stage, hit, angle, stance, flags, floors):
        """Does this hit lead there? `hit` are the bytes of its data."""
        ee, two = self.m_ee, self.m_people[1]
        data = ee.allocate(64)
        ee.write(data, hit)
        ee.write_int(two + 0x3B4, data, 4)
        ee.write(two + 0x3C4, struct.pack('<f', angle))
        ee.write_int(two + 0x1854, stance, 4)
        ee.write_int(ee.word(two + 0x1888) + 4, flags, 4)
        for who, floor in zip(self.m_people, floors):
            touched, thing = ee.allocate(0x100), ee.allocate(16)
            ee.write_int(who + 0x394, touched, 4)
            ee.write_int(touched + 184, thing, 4)
            ee.write_int(thing + 8, floor, 4)
        return ee.call(ASKS[stage], self.m_stage, *self.m_people) & 0xFF
