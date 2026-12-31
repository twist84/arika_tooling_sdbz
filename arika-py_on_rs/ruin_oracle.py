"""Runs the two looks of stage 5 with the code of a supplied ELF.

0x270150 looks the pieces up by their names, 0x26E520 and 0x26ED00 show the
first and the second look, and 0x26F490 and 0x26F830 play a frame of them.
"""
import struct

from scenes_oracle import bits, number
from stage_break_oracle import c_break_oracle

ENGINE, PHASE, COUNT = 0x4FE500, 0x4FE4AC, 0x4FCEE0
SETS_UP, PEACE, RUINS, COUNTS = 0x270150, 0x26E520, 0x26ED00, 0x2708F0
STEPS = 0x26F490, 0x26F830
CHANGES, LOOK = 0x26E470, 0x23A430
HIDDEN = 0x300


class c_native_ruin:
    def __init__(self, elf, places, rolls):
        """`places` has where each named piece is, `rolls` gives numbers."""
        self.m_ee = ee = c_break_oracle(elf)
        self.m_nodes, self.m_places, self.m_quakes = {}, places, []
        self.m_look = None
        nothing = lambda *_: 0
        self.m_stage, engine = ee.allocate(0x200), ee.allocate(0x400)
        ee.write_int(ENGINE, engine, 4)
        clock = ee.allocate(16)
        ee.write_int(engine + 148, clock, 4)
        ee.write_int(clock + 4, bits(1 / 60), 4)
        ee.m_stubs.update({
            0x110950: lambda _heap, size, *_: ee.allocate(size),
            0x18E168: self._fill, 0x190D50: self._print,
            0x1B9F70: lambda _root, name, *_: self._node(self._text(name)),
            0x190450: lambda *_: rolls() << 5,
            0x23A430: self._looks,
            0x2B0380: lambda kind, *_: self.m_quakes.append(
                (kind, round(number(ee.m_floats[12]), 3))) or 1})
        ee.m_stubs.update(dict.fromkeys((
            0x239E70, 0x19DAC0, 0x1BE040, 0x1ABD30, 0x1ABD70, 0x2B0390,
            0x1C3C30, 0x2965F0, 0x296800, 0x2411E0, 0x241310, 0x185C78,
            0x1859D8), nothing))
        # What makes the things that break is not looked at here.
        for at in range(0x2706DC, 0x2707B0, 4):
            word = ee.word(at)
            if word >> 26 == 3:
                ee.m_stubs.setdefault((word & 0x3FFFFFF) << 2, nothing)
        ee.call(SETS_UP, self.m_stage)

    def _fill(self, place, value, size, *_):
        self.m_ee.write(place, bytes([value & 0xFF]) * size)
        return place

    def _text(self, place):
        return self.m_ee.read(place, 64).split(b'\0')[0].decode()

    def _print(self, out, text, value, *_):
        text = self._text(text)
        self.m_ee.write(out, (text % value if '%' in text else text).encode(
            ) + b'\0')
        return 0

    def _node(self, name):
        ee = self.m_ee
        if name not in self.m_nodes:
            self.m_nodes[name] = at = ee.allocate(0x240)
            ee.write(at + 48, struct.pack('<4f', *self.m_places.get(
                name, (0.0, 0.0, 0.0)), 1.0))
        return self.m_nodes[name]

    def _looks(self, _stage, look, *_):
        self.m_look = look
        return 0

    def show(self, ruins):
        ee = self.m_ee
        ee.call(RUINS if ruins else PEACE, self.m_stage)
        ee.write_int(self.m_stage + 0x28, int(ruins), 4)

    def count(self, much):
        """Something broke."""
        self.m_ee.call(COUNTS, much)

    def begins(self):
        """A round: which look is asked for, if another one."""
        self.m_look = None
        self.m_ee.call(CHANGES, self.m_stage)
        return self.m_look

    def step(self, ruins, fights):
        self.m_quakes = []
        self.m_ee.write_int(PHASE, 2 if fights else 1, 1)
        self.m_ee.call(STEPS[ruins], self.m_stage)
        return self.m_quakes

    def hidden(self):
        return {name for name, at in self.m_nodes.items()
                if self.m_ee.word(at + 40) & HIDDEN}

    def place(self, name):
        return struct.unpack('<3f', self.m_ee.read(
            self.m_nodes[name] + 48, 12))

    def flow(self, name):
        """How far the picture of some water is moved."""
        return struct.unpack('<2f', self.m_ee.read(
            self.m_nodes[name] + 532, 8))
