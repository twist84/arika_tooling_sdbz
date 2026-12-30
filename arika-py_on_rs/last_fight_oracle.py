"""Runs the scenes of the last opponent with the code of a supplied ELF.

`c_native_last` calls 0x291BE0 and 0x2924E0, the arrival of Cell, or 0x2945E0
and 0x294EC0, the ending. What they ask of fighters, camera, sounds and fades
goes into `m_log`; the meshes that they move are real nodes in memory.
"""
import math
import struct

from scenes_oracle import bits, number
from stage_break_oracle import c_break_oracle

ENGINE = 0x4FE500
ARRIVES = 0x291BE0, 0x2924E0
ENDS = 0x2945E0, 0x294EC0
LENGTH_OF_NODE = 0x1E0


class c_native_last:
    def __init__(self, elf, scene, winner=1, busy=lambda: False,
                 over=lambda: False):
        self.m_ee = ee = c_break_oracle(elf)
        self.m_log, self.m_nodes, self.m_frame, self.m_run = [], {}, 0, 0
        self.m_names = {}
        self.m_begin, self.m_step = scene
        engine, view, camera = (ee.allocate(0x400) for _each in range(3))
        world = ee.allocate(0x400)
        ee.write_int(ENGINE, engine, 4)
        ee.write_int(engine + 144, view, 4)
        ee.write_int(engine + 104, world, 4)
        ee.write_int(world + 104, world, 4)
        self.m_stage, data = ee.allocate(0x200), ee.allocate(0x800)
        ee.write_int(data, 0x10, 4)
        ee.write_int(self.m_stage + 0x18, data, 4)
        self.m_data = data + 0x10
        self.m_methods, self.m_copies = ee.allocate(0x200), ee.allocate(0x200)
        self.m_people = [self._person(winner), self._person(22)]
        say = self._say
        nothing = lambda *_: 0
        for offset in range(0, 0x200, 4):
            ee.write_int(self.m_methods + offset, 0x7F0000 + offset, 4)
            ee.m_stubs[0x7F0000 + offset] = nothing
            ee.write_int(self.m_copies + offset, 0x7F1000 + offset, 4)
            ee.m_stubs[0x7F1000 + offset] = nothing
        ee.m_stubs[0x7F1000 + 20] = lambda node, *_: self._node(
            self.m_names[node], True)
        places = {who: bytes(16) for who in self.m_people}

        def put(who, at, *_):
            places[who] = ee.read(at, 16)
            return say('place', self._who(who), *self._floats(at, 3))
        ee.m_stubs[0x7F0000 + 64] = put
        ee.m_stubs[0x7F0000 + 76] = lambda out, who, *_: ee.write(
            out, places.get(who, bytes(16))) or out
        ee.m_stubs[0x7F0000 + 112] = lambda who, *_: say(
            'angle', self._who(who), round(number(ee.m_floats[12]), 5))
        ee.m_stubs.update(dict.fromkeys((
            0x1CD980, 0x1E60D0, 0x23AA60, 0x23AB70, 0x23FC20, 0x2F39B0,
            0x19EC00, 0x1BE200, 0x19E4E0, 0x19ED30, 0x19E4D0, 0x2919B0,
            0x294510, 0x19FDD0, 0x1CD6D0, 0x1D5BB0, 0x3E2A70, 0x2D98D0,
            0x2D9780, 0x111020, 0x1CC1A0, 0x1D1800, 0x23FA10), nothing))
        ee.m_stubs.update({
            0x1110C0: lambda size, *_: ee.allocate(max(size, 0x200)),
            0x239E20: lambda *_: 1,
            0x19E2F0: lambda _all, name, *_: self._node(self._text(name)),
            0x1CD860: lambda who, slot, index, *_: say(
                'play', self._who(who), slot, index,
                round(number(ee.m_floats[12]), 3)),
            0x1CB5E0: lambda who, flag, on, *_: say(
                'flag', self._who(who), flag, on),
            0x1CBD10: lambda who, state, *_: say(
                'state', self._who(who), state),
            0x1CDAE0: lambda who, *_: int(over()),
            0x2C0C90: lambda color, *_: say('color', color),
            0x2C08A0: lambda way, frames, *_: say('fade', way, frames),
            0x2C0C20: lambda *_: int(busy()),
            0x2FC680: lambda bank, sound, *_: say('sound', bank, sound),
            0x1F5820: lambda _speech, line, *_: say('says', line),
            0x3A2200: lambda *_: self.m_lips,
            0x1E60A0: lambda who, lips, *_: say('lips', self._who(who), lips),
            0x2B0380: lambda kind, *_: say(
                'trembles', kind, number(ee.m_floats[12])),
            0x1C61D0: self._film, 0x1C6180: nothing,
            0x1C6150: lambda *_: int(self.m_frame < self.m_run),
            0x1C5F90: lambda *_: self.m_frame,
            0x18E168: self._fill,
            0x185C78: lambda *_: self._give(math.sin),
            0x1859D8: lambda *_: self._give(math.cos)})
        self.m_lips = ee.allocate(64)
        for index in range(8):
            ee.write_int(self.m_lips + 4 * index, index, 4)

    def _fill(self, place, value, size, *_):
        self.m_ee.write(place, bytes([value & 0xFF]) * size)
        return place

    def _give(self, function):
        ee = self.m_ee
        ee.m_floats[0] = bits(function(number(ee.m_floats[12])))
        return 0

    def _say(self, *what):
        self.m_log.append(what)
        return 0

    def _floats(self, at, count):
        return tuple(round(value, 3) for value in struct.unpack(
            '<%df' % count, self.m_ee.read(at, 4 * count)))

    def _person(self, number_):
        ee = self.m_ee
        at, bones, bone = (ee.allocate(size) for size in (
            0x1A00, 0x100, LENGTH_OF_NODE))
        clock = ee.allocate(0x200)
        ee.write_int(at, self.m_methods, 4)
        ee.write_int(at + 0x528, number_, 4)
        ee.write_int(at + 0x7B0, bones, 4)
        ee.write_int(at + 0x7B8, clock, 4)
        ee.write_int(bones + 32, bone, 4)
        ee.write_int(bones + 44, bone, 4)
        return at

    def _text(self, place):
        return self.m_ee.read(place, 32).split(b'\0')[0].decode()

    def _node(self, name, again=False):
        """A mesh by its name; copies are called `name.1` and on."""
        if again:
            name = '%s.%d' % (name, 1 + sum(
                one.startswith(name + '.') for one in self.m_nodes))
        if name not in self.m_nodes:
            at = self.m_ee.allocate(LENGTH_OF_NODE)
            self.m_ee.write_int(at, self.m_copies, 4)
            self.m_ee.write_int(at + 40, 2, 4)
            self.m_nodes[name], self.m_names[at] = at, name
        return self.m_nodes[name]

    def nodes(self):
        """Of each mesh: shown, place, turn, size."""
        return {name: (bool(self.m_ee.word(at + 40) & 2),
                       self._floats(at + 48, 3), self._floats(at + 64, 4),
                       self._floats(at + 96, 3))
                for name, at in self.m_nodes.items()}

    def bone(self, index):
        """The turn that a scene gives to somebody."""
        ee = self.m_ee
        return self._floats(ee.word(ee.word(
            self.m_people[index] + 0x7B0) + 32) + 64, 4)

    def begin(self):
        self.m_ee.call(self.m_begin, self.m_stage, *self.m_people)
        return self._new()

    def step(self):
        """One frame, and then the camera's."""
        self.m_ee.call(self.m_step, self.m_stage, *self.m_people)
        self.m_frame = min(self.m_run, self.m_frame + 1)
        return self._new()

    def _new(self):
        out, self.m_log = self.m_log, []
        return out

    def _who(self, at):
        return self.m_people.index(at)

    def _film(self, _camera, film, *_):
        """0x1C61D0: a camera track; its first word is how long it is."""
        ee = self.m_ee
        track = ee.word(ee.word(film + 4))
        self.m_run, self.m_frame = ee.word(track), 0
        return self._say('film', track)
