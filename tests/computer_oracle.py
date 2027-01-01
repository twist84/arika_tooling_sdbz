"""Let the brain of a computer opponent and ours meet the same things.

Runs 0x1CA080 of an EU-beta ELF supplied locally. States, blows, shots, places
and luck are made up here; what a fighter makes of its buttons is not part of
this. `compare` raises at the first frame in which they differ.
"""
import argparse
from pathlib import Path
import random
import struct
from types import SimpleNamespace

import folders  # noqa: F401, finds the tools
from arika.fight.computer import c_computer
from arika.fight.native_computer_data import (
    CALLED, FOLLOWS, RISING, SCRIPTS, SEEN, SECONDS_LEFT)
from stage_break_oracle import c_break_oracle

CONSTRUCTORS, GLOBALS = range(0x4D8000, 0x4E4400, 4), 0x4FF370
FIGHTERS = tuple(SCRIPTS)
BRAIN, STEP, GUARDS, LUCKY = 0x1C9D50, 0x1CA080, 0x1CA310, 0x1CA400
PLACE, VERSUS = 0xF40000, 2
# How often each state is met: mostly those in which scripts go on.
OFTEN = (0, 0, 0, 1, 2, 53, 53, 53, 54, 54, 43, 10, 38)
UP_AGAIN = 38
SWINGS = {26, 27, 49, 53, 54}           # states with a blow to look at


def signed(word):
    return ((word & 0xFFFF) ^ 0x8000) - 0x8000


class c_native_computer:
    def __init__(self, elf, number, rank, row, chance):
        self.m_ee = ee = c_break_oracle(elf)
        self.m_chance, self.m_places, self.m_entered = chance, {}, None
        self.m_seconds = 0.0
        self._start_up(ee)
        ee.m_stubs.update({
            0x1110C0: lambda size, *_: ee.allocate(size + 15 & ~15),
            0x190450: lambda *_: chance(), 0x32A510: lambda *_: 0,
            0x32A5E0: lambda *_: VERSUS, 0x2AFEF0: lambda *_: row,
            0x3F55A0: self._clock, 0x1CBD10: self._enter,
            0x1D07D0: lambda *_: 1, PLACE: self._place})
        kind = ee.allocate(0x200)
        ee.write_int(kind + 76, PLACE, 4)
        one, two, rating, health, pad = (ee.allocate(size) for size in (
            0x1D00, 0x1D00, 0x20, 0x20, 0x20))
        self.m_one, self.m_two, self.m_health = one, two, health
        for own, other in ((one, two), (two, one)):
            ee.write_int(own, kind, 4)
            ee.write_int(own + 0x348, other, 4)
            ee.write_int(own + 0x528, number, 4)
            ee.write_int(own + 0x1860, rating, 4)
            ee.write_int(own + 0x1840, health, 4)
            ee.write_int(own + 0x534, pad, 4)
        self.m_pad, self.m_rating = pad, rating
        self.m_hits = ee.allocate(0x60)
        self.m_shots = [ee.allocate(0x600) for _ in range(2)]
        for index in range(16):
            shot = self.m_shots[index] if index < 2 else ee.allocate(0x600)
            ee.write_int(shot, kind, 4)
            ee.write_int(shot + 0x340, 8, 4)
            ee.write_int(shot + 0x5A0, 2, 4)
            ee.write_int(shot + 0x348, two, 4)
            ee.write_int(two + 0x71C + 4 * index, shot, 4)
        self.m_records = {}
        self.m_brain = ee.allocate(0x100)
        ee.call(BRAIN, self.m_brain, one)
        # 0x1C8680: the choices against this opponent.
        ee.call(0x1C8680, ee.word(self.m_brain + 0x88), one, rank)

    @staticmethod
    def _start_up(ee):
        """The classes of the steps, and how many scripts there are."""
        registers = {}
        for address in CONSTRUCTORS:
            word = ee.word(address)
            op, source, target = word >> 26, word >> 21 & 31, word >> 16 & 31
            if op == 15:
                registers[target] = (word & 0xFFFF) << 16
            elif op == 9 and source in registers:
                registers[target] = registers[source] + signed(word)
            elif op == 0x2B and source == 28 and target in registers:
                place = GLOBALS + signed(word)
                if 0x4FCB3C <= place < 0x4FCB98:
                    ee.write_int(place, registers[target], 4)
        for table, scripts in ((0x5A9F90, SCRIPTS), (0x5AA010, FOLLOWS),
                               (0x5AA090, RISING), (0x5AA110, SEEN),
                               (0x5AA190, CALLED)):
            for number, ones in scripts.items():
                ee.write_int(table + 4 * number, len(ones) + 1, 4)

    def _clock(self, *_):
        self.m_ee.m_floats[0] = struct.unpack(
            '<I', struct.pack('<f', self.m_seconds))[0]
        return 0

    def _place(self, out, at, *_):
        for index, value in enumerate((*self.m_places[at], 1.0)):
            self.m_ee.write_float(out + 4 * index, value)
        return out

    def _enter(self, _fighter, state, *_):
        self.m_entered = state
        self.m_ee.write_int(self.m_one + 0x538, state, 4)

    def _record(self, hit):
        """The part of a hit that is looked at."""
        if hit is None:
            return 0
        if id(hit) not in self.m_records:
            at = self.m_ee.allocate(0x50)
            self.m_records[id(hit)] = at, hit           # it stays alive
            self.m_ee.write_int(at + 0x10, hit.m_height, 1)
            self.m_ee.write_float(at + 0x14, hit.m_near)
            self.m_ee.write_int(at + 0x1C, hit.m_flags, 4)
        return self.m_records[id(hit)][0]

    def show(self, one, skill, seconds, shots):
        """Give it what a fighter of ours is in."""
        ee, two, self.m_seconds = self.m_ee, one.m_other, seconds
        write = ee.write_int
        write(self.m_rating + 0x14, skill, 2)
        write(self.m_health + 0xC, one.m_health, 4)
        write(self.m_pad + 4, not one.m_held, 1)
        write(self.m_one + 0x538, one.m_state, 4)
        write(self.m_two + 0x538, two.m_state, 4)
        write(self.m_one + 0x520, 0x20000 | 0x200 * (one.m_stop > 0) | (
            0x1000 * one.m_connected) | 0x100000 * (one.m_side is not None) | (
                0x40000 * one.m_touched) | 0x80000 * one.m_farthest, 4)
        self.m_places = {self.m_one: one.m_position,
                         self.m_two: two.m_position}
        hits = two.hits() if two.m_state in SWINGS else ()
        write(self.m_two + 0x183C, self.m_hits if hits else 0, 4)
        write(self.m_two + 0x1814, two.m_hit, 4)
        for index in range(4):
            write(self.m_hits + 8 + 4 * index, self._record(
                hits[index] if index < len(hits) else None), 4)
        for index, at in enumerate(self.m_shots):
            hit, place = shots[index] if index < len(shots) else (None, None)
            write(at + 0x558, self._record(hit), 4)
            self.m_places[at] = place

    def step(self):
        ee, at = self.m_ee, self.m_brain
        ee.write_int(at + 0xB6, 0, 2)               # 0x1CF004
        ee.call(STEP, at, self.m_one)
        order = signed(ee.word(at + 0xAC))
        return ee.read_int(at + 0xB6, 2), None if order < 0 else (
            order - 137, *struct.unpack('<2h', ee.read(at + 0x52, 4)))

    def ask(self, function):
        return bool(self.m_ee.call(function, self.m_brain, self.m_one, 2)
                    & 0xFF)

    def state(self):
        ee, at = self.m_ee, self.m_brain
        flags = ee.word(at + 0xBC) & 0x33
        return (ee.read_int(at + 0x98, 1), ee.read_int(at + 0x40, 1),
                ee.read_int(at + 0x9A, 2), flags,
                ee.read_int(at + 0x9C, 2))


def make(number, chooser):
    """Two who only seem to be fighters."""
    one, two = (SimpleNamespace(
        m_state=0, m_stop=0, m_health=250, m_held=False, m_connected=False,
        m_side=None, m_touched=False, m_farthest=False, m_hit=0, m_level=0,
        m_position=[chooser.uniform(-40, 40), 0.0, chooser.uniform(-40, 40)],
        m_moves=SimpleNamespace(m_number=number)) for _ in range(2))
    one.m_other, two.m_other = two, one
    one.enter = lambda state, *_: setattr(one, 'm_state', state)
    two.m_hits = ()
    two.hits = lambda: two.m_hits
    return one, two


def compare(elf, number, seed=0, frames=1500):
    """How many frames each kind of script ran."""
    chooser = random.Random(seed)
    luck, drawn = random.Random(seed + 1), [[], []]

    def chance(whose):
        """The same luck for both, whoever asks first."""
        mine, others = drawn[whose], drawn[1 - whose]
        if mine:
            return mine.pop(0)
        others.append(luck.randrange(1 << 15))
        return others[-1]

    rank, row = chooser.randrange(10), chooser.randrange(4)
    one, two = make(number, chooser)
    ours = c_computer(one, rank, SECONDS_LEFT[row][0], lambda: chance(0))
    native = c_native_computer(elf, number, rank, row, lambda: chance(1))
    record = lambda: SimpleNamespace(
        m_height=chooser.randrange(2), m_near=chooser.choice((5.0, 30.0)),
        m_flags=chooser.choice((0, 0, 0, 0x100, 0x800)))
    counts, seconds, shots = {}, float(SECONDS_LEFT[row][0]), []
    for frame in range(frames):
        seconds = max(0.0, seconds - 0.05)
        one.m_health = max(1, one.m_health - (chooser.random() < 0.15))
        if one.m_state == UP_AGAIN or chooser.random() < 0.15:
            one.m_state = chooser.choice(
                OFTEN if chooser.random() < 0.9 else range(83))
            one.m_connected = False
        one.m_connected = one.m_connected or chooser.random() < 0.2
        one.m_stop = int(chooser.random() < 0.05)
        one.m_held = chooser.random() < 0.01
        one.m_side = (0,) if chooser.random() < 0.02 else None
        one.m_touched = chooser.random() < 0.05
        one.m_farthest = chooser.random() < 0.05
        for fighter in (one, two):
            for axis in (0, 2):
                fighter.m_position[axis] = max(-60.0, min(
                    60.0, fighter.m_position[axis] + chooser.uniform(-3, 3)))
        if chooser.random() < 0.08:
            two.m_state = chooser.choice((0, 53, 54))
            two.m_hits = tuple(record() for _ in range(chooser.randrange(4)))
            two.m_hit = 0
        elif chooser.random() < 0.05:
            two.m_hit += 1
        if chooser.random() < 0.05:
            shots = [(record(), [chooser.uniform(-60, 60) for _ in range(3)])
                     for _ in range(chooser.randrange(3))]
        native.show(one, ours.m_skill, seconds, shots)
        before = one.m_state
        mine = ours.step(seconds, shots), ours.m_order
        after, one.m_state = one.m_state, before
        theirs = native.step()
        state = (ours.m_kind, ours.m_phase, ours.m_step, ours.m_flags & 0x33,
                 ours.m_danger)
        what = 'fighter %d, frame %d, state %d: ' % (number, frame, before)
        if (mine, state) != (theirs, native.state()):
            raise AssertionError(what + '%s is %s, not %s' % (
                'what it does', (mine, state), (theirs, native.state())))
        if native.m_entered is not None:
            if after != native.m_entered:
                raise AssertionError(what + 'the state after it')
            native.m_entered = None
        if any(drawn):
            raise AssertionError(what + 'not asked for luck as often')
        one.m_state = after
        native.show(one, ours.m_skill, seconds, shots)
        ours.m_careful = 0
        if (ours.guards(), ours.is_lucky()) != (
                native.ask(GUARDS), native.ask(LUCKY)):
            raise AssertionError(what + 'whether it guards')
        counts[ours.m_kind] = counts.get(ours.m_kind, 0) + 1
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('elf', type=Path)
    parser.add_argument('--seed', type=int, default=0)
    arguments = parser.parse_args()
    elf = arguments.elf.read_bytes()
    for number in FIGHTERS:
        print(number, compare(elf, number, arguments.seed))


if __name__ == '__main__':
    main()
