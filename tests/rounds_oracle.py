"""Run what the original writes over a match, and its judge of the rounds.

The gauges (0x308990, 0x3082B0), the large words (0x2CFB80, 0x2CFCB0) and the
round itself (0x3E8A80, 0x3E8BC0, 0x3E96A0) of an EU-beta ELF supplied locally.
Sprites are noted where they would be drawn; pictures, sound, saved records and
the scenes before and after a match are left out.
"""
import struct

from arika.fight.fight_screen import (
    DIGITS, GLOW, NO_GUARD, PANEL, WORDS, sprite)
from stage_break_oracle import c_break_oracle

NAMES = 0x5DFB00
PLAIN, TURNED = 0x4EDCF0, 0x4EDCB0          # the two classes of sprites
DRAW, SPRITES = 0x2FD8A0, 0x5DF840
OBJECT, TEXTURE, TEXT, ENGINE, CLOCK, TASK, FACE = (
    0x5E8000, 0x5F2000, 0x5F2800, 0x5F1000, 0x5F4000, 0x5F5000, 0x5F6000)
KINDS = {'round': 0, 'knockout': 1, 'draw': 2, 'perfect': 3, 'time up': 4,
         'winner': 10}
NOTHING = (
    0x1D3D70, 0x2FBAA0, 0x2C0C70, 0x2CDCA0, 0x302E10, 0x2C0C90, 0x303070,
    0x302CF0, 0x2AFEF0, 0x23AC90, 0x1CB5E0, 0x2D4500, 0x23F890, 0x23A750,
    0x1D2850, 0x1F5470, 0x1F5440, 0x1F5A60, 0x1F5C00, 0x1F5C10, 0x3E98D0,
    0x3EA0C0, 0x3EA260, 0x2FBB60, 0x309080, 0x1F0480, 0x2D4D10, 0x2D4D40,
    0x2D4DA0, 0x2D4DD0, 0x2D53C0, 0x2CBD00, 0x2CBF10, 0x1CBD10, 0x32A510,
    0x32A5D0)


class c_native_screen:
    def __init__(self, elf):
        self.m_ee = ee = c_break_oracle(elf)
        self.m_draws, self.m_fraction, self.m_phase = [], 0.0, 0
        ee.m_stubs.update({address: lambda *_: 0 for address in NOTHING})
        ee.m_stubs.update({
            DRAW: self._draw, 0x190D50: self._format, 0x1915F8: self._length,
            0x197C20: self._double, 0x32A5E0: lambda *_: 1,
            0x191398: lambda *_: 1, 0x2FC840: lambda *_: 0,
            0x3F5590: self._set_phase, 0x3F5580: lambda *_: self.m_phase,
            0x3EB240: lambda *_: 0, 0x3EB430: lambda *_: 2,
            0x2CF740: lambda *_: OBJECT, 0x2C08A0: self._fade,
            0x2C0C20: lambda *_: int(self.m_dark > 0),
            0x3EC0F0: lambda _index, place, *_: ee.write(place, b'\1'),
            0xF40000: lambda *_: 512, 0x2FB960: lambda *_: TEXTURE})
        self.m_dark = 0
        ee.write_int(TEXTURE, TEXTURE + 0x100, 4)
        for offset in (64, 68):
            ee.write_int(TEXTURE + 0x100 + offset, 0xF40000, 4)
        ee.write_int(0x4FE500, ENGINE, 4)
        ee.write_int(0x4FD450, CLOCK, 4)
        ee.write_float(CLOCK + 4, 1 / 60)
        for place in range(6158368, 6158384, 4):
            ee.write_int(place, 1, 4)
        for place in (0x4FD454, 0x4FE50E):
            ee.write_int(place, 1, 1)
        self.m_names = {}
        for index, name in enumerate((DIGITS, PANEL, GLOW, 'light')):
            self._sprite(SPRITES + 96 * index, name)
        ee.write(SPRITES + 192 + 0x28, struct.pack('<4h', 16, 32, 0, 32))
        for index in range(2):
            self._sprite(6158832 + 96 * index, FACE)

    def _sprite(self, place, name, kind=PLAIN):
        ee, self.m_names[place] = self.m_ee, name
        ee.write(place, bytes(0x90))
        ee.write_int(place, kind, 4)
        for offset in (0x20, 0x24, 0x30, 0x34, 0x38, 0x3C):
            ee.write_float(place + offset, 1.0)

    def _floats(self, place, count):
        return struct.unpack('<%df' % count,
                             self.m_ee.read(place, 4 * count))

    # -- in place of the engine ---------------------------------------------

    def _draw(self, place, *_):
        x, y, z, _one, wide, tall = self._floats(place + 0x10, 6)
        left, right, top, bottom = struct.unpack(
            '<4h', self.m_ee.read(place + 0x28, 8))
        if wide < 0:                            # drawn from right to left
            x, wide = x + wide, -wide
        turned = self.m_ee.word(place) == TURNED
        self.m_draws.append(sprite(
            self.m_names[place], x, y, z, wide, tall,
            (left, top, right - left, bottom - top),
            self._floats(place + 0x30, 4),
            self._floats(place + 0x84, 1)[0] if turned else None))
        if self.m_draws[-1].rect == NO_GUARD:   # it forgets to go back to 1
            self.m_ee.write_float(place + 0x20, 1.0)
            self.m_ee.write_float(place + 0x24, 1.0)
        return 0

    def _text(self, place):
        out = b''
        while self.m_ee.read(place, 1) != b'\0':
            out, place = out + self.m_ee.read(place, 1), place + 1
        return out.decode('cp932')

    def _format(self, place, form, value, *_):
        form = self._text(form)
        text = form % (self.m_fraction if form == '%f' else value)
        self.m_ee.write(place, text.encode() + b'\0')
        return len(text)

    def _length(self, place, *_):
        return len(self._text(place).encode('cp932'))

    def _double(self, *_):
        self.m_fraction, = struct.unpack('<f', struct.pack(
            '<I', self.m_ee.m_floats[12] & 0xFFFFFFFF))
        return 0

    def _set_phase(self, phase, *_):
        self.m_phase = phase
        return 0

    def _fade(self, _kind, frames, *_):
        self.m_dark = frames
        return 0

    # -- the gauges ---------------------------------------------------------

    def begin(self, bars, wins):
        call = self.m_ee.call
        self.m_ee.m_stubs[0x3EAC90] = lambda *_: wins
        self.m_ee.m_stubs[0x3EC0E0] = lambda *_: 60
        call(0x308AD0)
        for index, count in enumerate(bars):
            call(0x3090C0, index, count)
            call(0x308F20, index, floats=(1.0,))

    def tell(self, index, news):
        """What `c_fighter.m_news` says, as the fighters of the game do."""
        call = self.m_ee.call
        for what, *rest in news:
            if what == 'free':
                call(0x308FF0, index)
            elif what == 'hurt' and call(0x308F60, index) & 255:
                call(0x309010, index)
                call(0x308F20, index, floats=(rest[0] / 250,))
            elif what == 'hits':
                call(0x309060, index, rest[0])
            elif what == 'combo':
                call(0x309030, index, 2, 0, rest[0])
            elif what == 'first':
                call(0x309030, index, 0, 0, rest[0])
            elif what == 'reversal':
                call(0x309030, index, 1, 0, rest[0])
            elif what == 'wakes':                   # 0x1F0798
                call(0x309030, index, self.woken(rest[0]), 0, 0)
            elif what == 'won':
                call(0x308FA0, index)

    @staticmethod
    def woken(skills):
        """Which message the skills have, by the two lists of the original."""
        return {(25, -20, True): 3, (40, 30, False): 4, (10, 10, True): 5,
                (65, 10, False): 6, (35, -10, True): 7, (50, 40, False): 8}[
                    skills]

    def in_a_row(self, count, side):
        self.m_ee.m_stubs.pop(0x309080, None)
        self.m_ee.call(0x309080, count, side)

    def gauges(self, values, seconds):
        """The sprites after another frame with these parts of the gauges."""
        call = self.m_ee.call
        for index, (health, ki, power) in enumerate(values):
            call(0x308F00, index, floats=(health,))
            call(0x308EE0, index, floats=(ki,))
            call(0x308EC0, index, floats=(power,))
        call(0x308FC0, floats=(seconds,))
        call(0x308990)
        self.m_draws = []
        call(0x3082B0)
        return [one for one in self.m_draws if one.wide]

    def name(self, side, name):
        """Where the letters of a name are: x, y, size, letter."""
        call, out = self.m_ee.call, []

        def text(_font, _color, _shadow, letter):
            raw = b''
            while (byte := self.m_ee.read(letter + len(raw), 1)) != b'\0':
                raw += byte
            out.append((*(struct.unpack('<f', struct.pack(
                '<I', self.m_ee.m_floats[index]))[0]
                for index in (12, 13, 14)), raw.decode('cp932')))
            return 0
        self.m_ee.m_stubs[0x2CDCA0] = text
        for one in range(2):
            self.m_ee.write(NAMES + 17 * one, (
                name.encode('cp932') if one == side else b'').ljust(17, b'\0'))
        call(0x3082B0)
        return out

    # -- words --------------------------------------------------------------

    def _words(self):
        self.m_ee.write(OBJECT, bytes(0x300))
        for index in range(6):
            place = OBJECT + 0x10 + 96 * index
            self._sprite(place, WORDS, TURNED if index == 6 else PLAIN)
        self._sprite(OBJECT + 0x250, WORDS, TURNED)
        self.m_ee.call(0x2CF8D0, OBJECT, 1)

    def words(self, what, value=0):
        """The sprites of each frame while large words are shown."""
        self._words()
        self.m_ee.write_int(OBJECT + 0x2E0, value, 1)
        self.m_ee.call(0x2D0FB0, OBJECT, KINDS[what])
        out = []
        while self.m_ee.read_int(OBJECT + 1, 1) != 11:
            self.m_draws = []
            self.m_ee.call(0x2CFB80, OBJECT)
            out.append(self.m_draws)
            self.m_ee.call(0x2CFCB0, OBJECT, floats=(1.0,))
        return out

    def challenger(self):
        """The sprites of each frame while a new one is told of."""
        self.m_ee.m_stubs.update({
            0x2FC320: lambda *_: 0, 0x2CD450: lambda *_: 0})
        self._words()
        self.m_ee.write_int(OBJECT + 4, 1, 4)
        self.m_ee.call(0x2D0FB0, OBJECT, 5)
        out = []
        while self.m_ee.read_int(OBJECT, 1) & 7:
            self.m_ee.call(0x2CFCB0, OBJECT, floats=(1.0,))
            self.m_draws = []
            self.m_ee.call(0x2CFB80, OBJECT)
            out.append(self.m_draws)
            if len(out) > 400:
                raise AssertionError('it does not end')
        return out

    # -- a round ------------------------------------------------------------

    def play(self, health, seconds=60, wins=(0, 0), before=0, needed=2):
        """One round. `health(frame)` is that of both while it is fought.

        Yields for each frame the step of the task, whose buttons count,
        whether hits do, which words began and how many rounds are marked.
        """
        ee = self.m_ee
        self._words()
        free, marks, values = [0, 0], [0, 0], [250, 250]
        base = 0x700000
        fighters = [base, base + 0x2000]
        group = ENGINE + 0x100
        ee.write_int(ENGINE + 104, group, 4)
        ee.write_int(ENGINE + 108, group, 4)
        for index, place in enumerate(fighters):
            ee.write(place, bytes(0x1900))
            ee.write_int(place + 0x1840, 0xE00000 + index, 4)
        ended = []

        def hold(place, on, *_):
            free[fighters.index(place)] = on & 255
            return 0

        def is_down(place, *_):
            return int(values[fighters.index(place)] <= 0)

        def mark(index, *_):
            marks[index] += 1
            return 0
        ee.m_stubs.update({
            0x1D3E00: lambda _group, index, *_: fighters[index],
            0x1CB590: hold, 0x1D0750: is_down, 0x308FA0: mark,
            0x1D2360: lambda place, *_: values[place - 0xE00000],
            0x3EC0E0: lambda *_: seconds, 0x308CC0: lambda *_: 0,
            0x3EB8F0: lambda *_: 1, 0x3092E0: lambda *_: 1,
            0x1BF1F0: lambda *_: CLOCK,
            0x3DFB00: lambda *_: ended.append(1) or 0})
        for place, value in ((0x4FE3B0, needed), (0x4FE3B4, before),
                             (0x4FE3A0, 2), (0x621684, wins[0]),
                             (0x6216B3, wins[1])):
            ee.write_int(place, value, 1)
        ee.write(TASK, bytes(0x100))
        self.m_phase = 0
        ee.call(0x3E8A80, TASK)
        ee.write_int(TASK + 0x28, CLOCK, 4)
        fought = 0
        while not ended:
            if self.m_phase == 2:
                values[:] = health(fought)
                fought += 1
            ee.call(0x3E8BC0, TASK)
            if ee.read_int(OBJECT + 1, 1) != 11:
                ee.call(0x2CFCB0, OBJECT, floats=(1.0,))
            self.m_dark = max(0, self.m_dark - 1)
            yield (ee.read_int(TASK + 0x30, 1), tuple(free),
                   self.m_phase == 2, ee.read_int(OBJECT + 1, 1),
                   tuple(marks))
        ee.call(0x3EBE80)
        self.m_wins = ee.read_int(0x621684, 1), ee.read_int(0x6216B3, 1)
