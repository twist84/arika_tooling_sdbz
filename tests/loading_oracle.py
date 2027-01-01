"""Runs the loading screen of a supplied EU-beta ELF for the tests."""
import math
import struct

from arika.motion.actions import c_elf_reader
from stage_break_oracle import c_break_oracle

LETTERS, SCREEN, BUILD = 0x41CE70, 0x3FA580, 0x3FA290
STAGE_FILES, WHO_FILES = 0x4B37E0, 0x4B3760


def number(bits):
    return struct.unpack('<f', struct.pack('<I', bits & 0xFFFFFFFF))[0]


def file_names(elf, table, count):
    """The names a table points to; None where it has no pointer."""
    read = c_elf_reader(elf).read
    out = []
    for index in range(count):
        place, = struct.unpack('<I', read(table + 4 * index, 4))
        out.append(read(place, 40).split(b'\0')[0].decode() if place else None)
    return out


class c_native_letters:
    """What 0x41CE70 writes in a frame, with 1 for SKIP: x, y, scale, letter, color."""

    def __init__(self, elf, mode=0):
        self.m_ee, self.m_mode = c_break_oracle(elf), mode
        ee = self.m_ee
        self.m_at, self.m_out = ee.allocate(0x40), []
        ee.m_stubs.update({0x2CDCA0: self._text, 0x185C78: self._sine})
        ee.call(0x41D1D0, self.m_at)

    def _sine(self, *_):
        self.m_ee.m_floats[0], = struct.unpack('<I', struct.pack(
            '<f', math.sin(number(self.m_ee.m_floats[12]))))
        return 0

    def _text(self, _font, color, _flags, text):
        ee = self.m_ee
        self.m_out.append((
            *(number(ee.m_floats[index]) for index in (12, 13, 14)),
            ee.read(text, 1).decode(),
            struct.unpack('<4f', ee.read(color, 16))))
        return 0

    def step(self):
        self.m_out = []
        self.m_ee.call(LETTERS, self.m_at, self.m_mode)
        return self.m_out


def screen_parts(elf):
    """0x3FA290 and 0x3FA580: the four sprites, and which a mode draws.

    Each is its file, place, depth and rectangle: left, top, right, bottom.
    """
    ee = c_break_oracle(elf)
    owner, methods = ee.allocate(0x20), ee.allocate(0x40)
    files = [ee.allocate(16), ee.allocate(16)]
    sprites = [ee.allocate(0x60) for _index in range(4)]
    parts, drawn = {one: {} for one in sprites}, []
    for index, file in enumerate(files):
        ee.write_int(owner + 4 * index, file, 4)
    for index, one in enumerate(sprites):
        ee.write_int(owner + 8 + 4 * index, one, 4)
        ee.write_int(one, methods, 4)
    for offset, stub in ((16, 0xF10000), (20, 0xF20000), (32, 0xF30000)):
        ee.write_int(methods + offset, stub, 4)

    def rectangle(one, left, top, right, *_):
        parts[one]['rect'] = left, top, right, ee.m_registers[8]
        return 0

    def file(one, which, *_):
        parts[one]['file'] = files.index(which)
        return 0
    ee.m_stubs.update({
        0x2FB8C0: lambda *_: 1, 0x2FB960: lambda which, *_: which,
        0x2FD910: lambda *_: 0, 0x2FD8F0: file, 0x2FD940: lambda *_: 0,
        0xF10000: lambda one, *_: drawn.append(one) or 0,
        0xF20000: rectangle, 0xF30000: lambda *_: 0})
    ee.call(BUILD, owner)
    out = []
    for one in sprites:
        x, y, z = struct.unpack('<3f', ee.read(one + 0x10, 12))
        left, top, wide, tall = parts[one]['rect']
        out.append((parts[one]['file'], x, y, z, (
            left, top, left + wide, top + tall)))
    modes = []
    for mode in (0, 1):
        drawn.clear()
        ee.call(SCREEN, owner, mode)
        modes.append([sprites.index(one) for one in drawn])
    return out, modes
