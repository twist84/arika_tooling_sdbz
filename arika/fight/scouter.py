"""The scouter that reads the card of a fighter at the start of a match.

`0x2CBF10` sets it up, `0x2CCAB0` and `0x2CD460` move it on, `0x2CCD60`
writes what it reads, and `0x2CE470` (`CBreakScouter`) lets it break when the
battle power is too much for it. See `research/NATIVE_SCOUTER.md`.
"""
import math

from arika.fight.fight_screen import WHITE, sprite
from arika.screens.native_cards import skill_icons
from arika.screens.native_select import text_width

READS = 'scouter'
GREEN, GREEN_BITS, GREEN_GLASS, BLUE, BLUE_GLASS, RED, SMOKE = (
    'green', 'bits', 'green glass', 'blue', 'blue glass', 'red', 'smoke')
PICTURES = {READS: 'dis/d01/d01t06.pix', GREEN: 'dis/d02/d02t1003.pix',
            GREEN_BITS: 'dis/d02/d02t1004.pix',
            GREEN_GLASS: 'dis/d02/d02t1005.pix', BLUE: 'dis/d02/d02t1006.pix',
            BLUE_GLASS: 'dis/d02/d02t1008.pix', RED: 'dis/d02/d02t1009.pix',
            SMOKE: 'dis/d02/d02t1012.pix',
            'custom34': 'dis/d02/d02t1400.pix',
            'custom35': 'dis/d02/d02t1401.pix'}
LENSES, GLASS = (GREEN, BLUE, RED), (GREEN_GLASS, BLUE_GLASS)
# 0x491460: when each cracks, and when it bursts; the last one never does.
LIMITS = (900000, 1000000), (4500000, 5000000)
SECOND, CRACKS, BURSTS, SETTLED = 60.0, 0.65, 1.05, 3.0
SLIDES, PACE, STAYS, HIGH = 10, 25.6, 180, 280.0
READS_FOR = 70                          # the words wait so long, 0x3E8E18
NAME_SIZE = 0.75
DIGITS, ROLLS, SETTLES = 12, 7, 3       # of the battle power; frames for one
WHOLE, BROKEN = (0, 0, 256, 128), (0, 128, 256, 128)
# Where the parts are read, for the first and for the later ones: the left
# edge of each side, the name, the power, and how the line lies.
PLACES = ((3.0, 242.0), 56.0, 56.0, 212.0, 287.0, 328.0, 13.0, 55.0, 1.49), (
    (6.0, 248.0), 30.0, 39.0, 225.0, 298.0, 320.0, -6.0, 28.0, 1.9)
NAME, POWER, LINE, COMMA = (
    (0, 17, 47, 9), (65, 17, 37, 14), (0, 37, 105, 2), (108, 0, 9, 16))
# 0x2C7A50: the corner of the signs of the skills, two rows of four.
SIGNS, LATER_SIGNS = ((30.0, 264.0), 350.0), ((23.0, 270.0), 342.0)
SIGN, SIGNS_IN, SIGNS_APART, MOST_SIGNS = 24, 60.0, 25.0, 8
SHARDS = tuple((x, y, 64, 64) for x in (0, 64) for y in (0, 64))
SHARDS_FROM = (32.0, 280.0), (32.0, 344.0), (160.0, 280.0), (160.0, 344.0)
SHARDS_GO = (100.0, -150.0), (300.0, -400.0), (180.0, -200.0), (200.0, -50.0)
BITS = ((0, 0, 47, 60), (0, 60, 48, 68), (48, 63, 41, 25), (89, 63, 39, 25),
        (48, 88, 41, 40), (89, 88, 39, 40))
BITS_GO = ((200.0, -200.0), (300.0, -300.0), (160.0, -500.0),
           (400.0, -200.0), (50.0, -50.0), (90.0, -280.0))
FLASH = 48, 0, 80, 63
CLOUDS = (((0, 0, 55, 62), (40.0, 220.0)), ((72, 71, 56, 57), (60.0, 250.0)),
          ((0, 55, 73, 68), (80.0, 270.0)), ((0, 61, 71, 67), (40.0, 312.0)))
SCREEN = 512.0


def mirrored(rect):
    x, y, width, height = rect
    return x + width, y, -width, height


def grade(card):
    """0x2CBF10: which scouter a wish has brought."""
    return 2 if card.marks & 8 else 1 if card.marks & 4 else 0


class c_scouter:
    """Of one card, at the left (0) or at the right side (1)."""

    def __init__(self, card, side=0):
        self.m_card, self.m_side, self.m_grade = card, side, grade(card)
        self.m_age, self.m_phase = 0, 'comes'
        self.m_away = SLIDES * PACE             # how far outside it still is
        self.m_true = [int(one) for one in reversed(
            str(card.power).zfill(DIGITS))][:DIGITS]
        self.m_last = max([0, *(
            place for place, one in enumerate(self.m_true) if one)])
        self.m_digits, self.m_place = [0] * DIGITS, 0
        self.m_rolls, self.m_wait = 'up', 0
        limits = LIMITS[self.m_grade] if self.m_grade < 2 else (
            math.inf, math.inf)
        self.m_cracks, self.m_bursts = (card.power >= one for one in limits)
        self.m_broken = None                    # seconds of its trouble
        self.m_sounds = []                      # (bank, number)

    def done(self):
        return self.m_phase == 'over'

    def glass(self):
        """Whether it is whole, cracked or in pieces."""
        if self.m_broken is None or self.m_broken < CRACKS:
            return 'whole'
        if self.m_bursts and self.m_broken >= BURSTS:
            return 'pieces'
        return 'cracked'

    def step(self):
        self.m_sounds = []
        if self.done():
            return
        self.m_age += 1
        if self.m_phase == 'comes':
            self.m_away -= PACE
            if self.m_age >= SLIDES:
                self._next('reads')
        elif self.m_phase == 'reads':
            self._reads()
            if self.m_cracks:
                before = self.glass()
                self.m_broken = (self.m_broken or 0.0) + 1 / SECOND
                if self.glass() != before:
                    self.m_sounds.append((
                        2, 0x14 if self.glass() == 'cracked' else 0x2F))
            if self.m_age >= STAYS:
                self._next('goes')
        else:
            self.m_away += PACE
            if self.m_age >= SLIDES:
                self._next('over')

    def _next(self, phase):
        self.m_phase, self.m_age = phase, 0
        if phase == 'reads':
            self.m_away = 0.0

    def _reads(self):
        """0x2CD460: one digit after the other rolls, and then they settle."""
        self.m_wait += 1
        if self.m_rolls is None:
            return
        for place in range(self.m_place + 1):
            self.m_digits[place] = (self.m_digits[place] + 1) % 10
        if self.m_rolls == 'up':
            if self.m_wait > ROLLS:
                self.m_wait = 0
                if self.m_place < self.m_last:
                    self.m_place += 1
                else:
                    self.m_rolls = 'down'
        elif self.m_wait >= SETTLES:
            self.m_wait = 0
            self.m_digits[self.m_place] = self.m_true[self.m_place]
            self.m_place -= 1
            if self.m_place < 0:
                self.m_rolls, self.m_digits = None, [*self.m_true]

    # What is seen of it.

    def sprites(self):
        if self.done():
            return []
        out, glass = [], self.glass()
        if glass != 'pieces':
            rect = BROKEN if glass == 'cracked' else WHOLE
            x = -self.m_away
            if self.m_side:
                x, rect = SCREEN / 2 + self.m_away, mirrored(rect)
            out.append(sprite(LENSES[self.m_grade], x, HIGH, 40.0, rect=rect))
            if self.m_phase == 'reads':
                out += self._texts()
        elif self.m_phase == 'reads' and self.m_broken < SETTLED:
            out += self._pieces()
        return out

    def _across(self, x, width=0.0):
        """The same place at the other side."""
        return SCREEN - x - width if self.m_side else x

    def _places(self):
        return PLACES[self.m_grade > 0]

    def _texts(self):
        edges, name, power, right, high, low, _drop, line, long = (
            self._places())
        edge, out = edges[self.m_side], []
        # The lines are 18 and 15 below for the first, 12 and 14 for others.
        below = (12.0, 14.0) if self.m_grade else (31.0, 15.0)
        for rect, x, y, under in ((NAME, name, high, below[0]),
                                  (POWER, power, low, below[1])):
            out += [sprite(READS, edge + x, y, 45.0, rect=rect),
                    sprite(READS, edge + line, y + under, 45.0, long, 1.0,
                           LINE)]
        x, y = edge + right, low - 4.0
        for place, digit in enumerate(self.m_digits[:self.m_last + 1]):
            if place and place % 3 == 0:
                out.append(sprite(READS, x - 7.0, y + 1.0, 45.0, rect=COMMA))
                x -= 15.0
            else:
                x -= 11.0
            out.append(sprite(READS, x, y, 45.0, rect=(
                18 + 9 * digit, 0, 9, 16)))
        return out + self._signs()

    def _signs(self):
        """The skills of the card, and the places that are left."""
        edges, high = LATER_SIGNS if self.m_grade else SIGNS
        signs = skill_icons(self.m_card, self.m_card.slots())[:MOST_SIGNS]
        return [sprite(
            picture, edges[self.m_side] + SIGNS_IN + index % 4 * SIGNS_APART,
            high + index // 4 * SIGNS_APART, 45.0, rect=(*corner, SIGN, SIGN))
                for index, (picture, corner) in enumerate(signs)]

    def name(self):
        """The one of the card, as `letters` of a match have it."""
        if self.m_phase != 'reads' or self.glass() == 'pieces':
            return None
        edges, _name, _power, right, high, _low, drop, *_rest = self._places()
        text = self.m_card.name
        x = edges[self.m_side] + right - text_width(text, NAME_SIZE)
        return 'text', x, high + drop, NAME_SIZE, text, WHITE

    def _pieces(self):
        since = self.m_broken - BURSTS
        frames, out = since * SECOND, []

        def flies(picture, rect, start, go, turn, wide):
            x = start[0] + go[0] * since
            y = start[1] + go[1] * since + 490.0 * since * since
            x, y = x + rect[2] * wide / 2, y + rect[3] * wide / 2
            if y < 600:
                out.append(sprite(
                    picture, self._across(x), y, 50.0, wide, wide,
                    mirrored(rect) if self.m_side else rect,
                    angle=turn * frames * (-1 if self.m_side else 1)))
        for index, rect in enumerate(SHARDS):
            flies(GLASS[self.m_grade], rect, SHARDS_FROM[index],
                  SHARDS_GO[index], 0.07, 1.5)
        for rect, go in zip(BITS, BITS_GO):
            flies(GREEN_BITS, rect, (0.0, HIGH), go, 0.1, 1.0)
        clear = 1 - 0.1 * frames
        if clear > 0:
            large = 1.2 ** frames
            out.append(sprite(
                GREEN_BITS, self._across(FLASH[2] / 2),
                HIGH + FLASH[3] / 2, 51.0, large, large, FLASH,
                (1.0, 1.0, 1.0, clear), 0.0))
        clear = 1 - 0.02 * frames
        for rect, (x, y) in CLOUDS if clear > 0 else ():
            out.append(sprite(SMOKE, self._across(x, rect[2]), y, 52.0,
                              rect=mirrored(rect) if self.m_side else rect,
                              color=(*WHITE[:3], clear)))
        return out
