"""The save of the EU beta, built and read by the original code.

`0x32D170` gathers the settings of a running game, `0x32D400` puts those of a
save into one, and `0x32F800` makes the files of a new save.
"""
import random
import struct

from arika.screens.native_options_menu import c_native_options_menu
from arika.screens.save_data import (
    SETTINGS_BYTES, pack_settings)
from arika.screens.native_wishes import c_wish_save
from options_menu_oracle import c_native_options, open_page, random_presses
from stage_break_oracle import c_break_oracle

GATHER, GATHERED, PUT, TAKE, LET_GO = (
    0x32D170, 0x32D620, 0x32D640, 0x32D400, 0x32D3D0)
VOLUMES = 0x4F9688, 0x4F968C, 0x4F9690, 0x4F9694
COPY, FILL, NEW, PRINT, STRING = (
    0x18DFB0, 0x18E168, 0x110950, 0x190D50, 0x1914E0)
BEGIN_FILES, MAKE_FILES, VERSION_OF = 0x32F3C0, 0x32F800, 0x6460
PAGES = 'game', 'keys', 'sound', 'position', 'layout', 'memory_card'
FIRST_SCORES, LAST_ONE = range(0x24 + 18, 0x24 + 960, 48), 12


def without_scores(data):
    """The first scores and wishes come from code that does not run here."""
    data = bytearray(data)
    data[4:0x18] = bytes(20)
    for at in FIRST_SCORES:
        data[at:at + LAST_ONE] = bytes(LAST_ONE)
    return bytes(data)


def gathered(native):
    ee = native.m_ee
    ee.call(GATHER)
    return ee.read(ee.call(GATHERED), SETTINGS_BYTES)


def options(elf):
    native = c_native_options(elf, True, tuple(range(1, 6)))
    for place in VOLUMES:
        native.m_ee.write_int(place, 0x3F800000, 4)
    return native


def compare_page(elf, page, seed, frames=160):
    """Change options in both, leave the page, and save."""
    chooser = random.Random(seed)
    native = options(elf)
    model = c_native_options_menu(
        wallpapers=True, narrators=tuple(range(1, 6)))
    presses = open_page(page) + [
        one for one in random_presses(chooser, frames, 0.0)
        if 'confirm' not in one] + [()] * 20 + [('cancel',), *[()] * 20] * 2
    for pressed in presses:
        native.step(pressed, ())
        model.step(pressed, ())
    seen = gathered(native)
    mine = pack_settings(dict(settings=model.m_settings,
                              wishes=c_wish_save()))
    one, two = without_scores(seen), without_scores(mine)
    wrong = [(hex(place), a, b) for place, (a, b) in enumerate(
        zip(one, two)) if a != b]
    if wrong:
        raise AssertionError('ELF divergence in the save of %s, %d: %r' % (
            page, seed, wrong))
    return model.m_settings


def taken_over(elf, data):
    """Put settings into the original, and gather them there again."""
    native = options(elf)
    ee = native.m_ee
    gathered(native)
    ee.write(ee.call(GATHERED), data)
    ee.call(TAKE)
    return gathered(native)


class c_native_files:
    """The files of a new save, as the original lays them out."""

    def __init__(self, elf):
        ee = self.m_ee = c_break_oracle(elf)
        ee.m_stubs = {
            COPY: lambda to, one, size, *_:
                ee.write(to, ee.read(one, size)) or to,
            FILL: lambda to, value, size, *_:
                ee.write(to, bytes([value & 255]) * size) or to,
            NEW: lambda _pool, size, *_: ee.allocate(size),
            PRINT: lambda to, pattern, one, two, *_: ee.write(
                to, self._string(pattern).replace(
                    b'%s', self._string(one), 1).replace(
                        b'%s', self._string(two), 1) + b'\0') or to,
            STRING: lambda to, one, *_:
                ee.write(to, self._string(one) + b'\0') or to}

    def _string(self, place):
        out = bytearray()
        while (one := self.m_ee.read(place + len(out), 1)) != b'\0':
            out += one
        return bytes(out)

    def files(self, settings, cards, icon):
        """Of each file its name and its bytes."""
        ee = self.m_ee
        this = ee.allocate(0x700)
        ee.write(this, bytes(0x700))
        places = []
        for data in settings, cards, icon:
            places.append(ee.allocate(len(data)))
            ee.write(places[-1], data)
        ee.call(BEGIN_FILES)
        ee.write_int(0x5E0000 + VERSION_OF, places[2], 4)
        ee.call(MAKE_FILES, this, places[0], len(settings), places[1],
                len(cards))
        out = {}
        for at in range(this + 0x104, this + 0x614, 0x48):
            name = self._string(at).decode('ascii', 'replace')
            size, place = struct.unpack('<II', ee.read(at + 0x40, 8))
            if name and place:
                out[name.rsplit('/', 1)[-1]] = ee.read(place, min(
                    size, 0x20000))
        return out

