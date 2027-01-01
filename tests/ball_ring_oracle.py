"""The ring of Dragon Balls around the clock, beside the original ELF.

`0x309200` sets it up, `0x3092E0` is one frame and `0x3082B0` draws it with
the rest of the display.
"""
import random

from arika.fight.ball_ring import SEVEN, c_ball_ring
from arika.fight.fight_screen import (
    ADDED, ALL_SEVEN, BALLS, BALL_GLOW, BALL_STARS, sprite)
from rounds_oracle import c_native_screen

RING, SET, STEP, DRAW = 0x5DFD80, 0x309200, 0x3092E0, 0x3082B0
PREPARE, MORE = 0x302B70, 0x302CF0
STEADY, WINS, GLOWS = 0, 6, 8
LIGHT = 2                           # how a sprite is drawn: added
HANDLES = {name: 0xE10000 + 0x200 * index for index, name in enumerate((
    BALLS, BALL_GLOW, ALL_SEVEN, BALL_STARS))}


class c_dice:
    """The numbers of 0x190450, for both sides alike."""

    def __init__(self, seed):
        self.m_random = random.Random(seed)

    def next(self, *_):
        return self.m_random.randrange(1 << 31)

    def random(self):
        return (self.next() & 0x7FFF) / 32767


class c_native_ring(c_native_screen):
    def __init__(self, elf, seed):
        super().__init__(elf)
        ee = self.m_ee
        for address in (0x302E10, 0x302CF0, 0x303070):
            del ee.m_stubs[address]
        self.m_sounds, self.m_handles = [], {
            handle: name for name, handle in HANDLES.items()}
        ee.m_stubs.update({
            0x190450: c_dice(seed).next, 0x3EC6D0: lambda *_: 0,
            0x2FB960: lambda handle, *_: handle,
            0x2FC680: lambda bank, number, *_: self.m_sounds.append(
                (bank, number))})
        for handle in self.m_handles:
            ee.write_int(handle, handle + 0x100, 4)
            for offset in (64, 68):
                ee.write_int(handle + 0x100 + offset, 0xF40000, 4)
        clock = ee.allocate(0x20)
        ee.write_float(clock + 8, 1.0)
        ee.write_int(0x4FF370 - 0x1F20, clock, 4)
        ee.call(0x171A10, RING, 0x2FCCB0, 0x2FCD20, 0x90, 7)
        ee.call(0x171A10, RING + 0x3F0, 0x2FCCB0, 0x2FCD20, 0x90, 7)
        ee.call(0x2FCCB0, RING + 0x7E0)
        ee.call(0x171A10, RING + 0x8A0, 0x302A80, 0x302A20, 0xB0, 10)
        ee.call(PREPARE, RING, HANDLES[BALLS], HANDLES[BALL_GLOW])
        ee.call(MORE, RING, HANDLES[ALL_SEVEN], HANDLES[BALL_STARS])

    def _draw(self, place, *_):
        """Those of the ring tell their picture and have a middle."""
        if not RING <= place < RING + 0x1000:
            return 0
        x, y, z, _one, wide, tall = self._floats(place + 0x10, 6)
        left, right, top, bottom = (
            self.m_ee.read_int(place + 0x28 + 2 * index, 2) for index in (
                range(4)))
        rect = left, top, right - left, bottom - top
        name = self.m_handles[self.m_ee.word(place + 0x44)]
        if (self.m_ee.read_int(place + 0x4D, 1) == LIGHT) != (name in ADDED):
            raise AssertionError('light or not: ' + name)
        self.m_draws.append(sprite(
            name,
            x - rect[2] * wide / 2, y - rect[3] * tall / 2, z, wide, tall,
            rect, self._floats(place + 0x30, 4)))
        return 0

    def set(self, balls, state=STEADY, ours=0):
        """`ours` are the balls of the first card, new or not."""
        self.m_ee.call(SET, balls, 0, ours, 0, 0, 0, state, 0)

    def step(self):
        """The sounds of a frame, and what is drawn then."""
        self.m_sounds, self.m_draws = [], []
        self.m_ee.call(STEP, 1)                     # only the glow
        self.m_ee.call(STEP, 0)                     # all but the glow
        self.m_ee.call(0x302E10, RING)
        return tuple(self.m_sounds), [
            one for one in self.m_draws if one.color[3]]


def _order(one):
    return one.picture, round(one.x, 1), round(one.y, 1), one.rect


def compare(elf, seed, frames=150):
    """Returns how many sprites were compared."""
    chooser = random.Random(seed)
    native, model = c_native_ring(elf, seed), c_ball_ring(
        None, c_dice(seed))
    kind, balls = seed % 4, chooser.randrange(SEVEN + 1)
    if kind == 0:                                   # stone
        native.set(-1)
    elif kind == 1:                                 # some
        native.set(balls)
        model.show(balls)
    elif kind == 2:                                 # all
        native.set(SEVEN, GLOWS)
        model.show(SEVEN)
    else:                                           # new ones
        new = sum(1 << ball for ball in chooser.sample(
            range(7), chooser.randint(1, 4)))
        native.set(balls & ~new, WINS, balls | new)
        model.show(balls)
        model.win(new)
    count = 0
    for frame in range(frames):
        sounds, theirs = native.step()
        where = 'frame %d of %d' % (frame, seed)
        if sounds != tuple(model.step()):
            raise AssertionError('ELF divergence in sounds, ' + where)
        theirs, ours = (sorted(side, key=_order) for side in (
            theirs, model.sprites()))
        if [(one.picture, one.rect) for one in theirs] != [
                (one.picture, one.rect) for one in ours]:
            raise AssertionError('ELF divergence, %s:\n%r\n%r' % (
                where, theirs, ours))
        for one, two in zip(theirs, ours):
            values = [(*side[1:6], *side.color) for side in (one, two)]
            if max(abs(a - b) for a, b in zip(*values)) > 0.01:
                raise AssertionError('ELF divergence, %s:\n%r\n%r' % (
                    where, one, two))
            count += 1
    return count
