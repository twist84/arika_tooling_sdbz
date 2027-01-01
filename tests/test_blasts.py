"""Ki blasts and batting them back, alone and beside a supplied ELF."""
import math
import os
from pathlib import Path
import random
import struct
import unittest

import numpy as np

from arika.fight import blasts
from arika.fight.fighter import (
    AHEAD, BACK, DOWN, GUARD, HEAVY, JUMP, LIGHT, UP, c_fighter, c_moves,
    step_match)
from arika.fight.fighter_reactions import CATCHES, ENDS, KEEPS
from test_hits import a_hit, c_lengths
from arika.rules import FASTER

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
NUMBERS = 1, 2, 3, 4, 5, 9, 10, 11, 12, 22, 23, 24, 25, 26, 27, 28, 29, 30
THROW = [0] * 3 + [AHEAD] * 3
SWING = [GUARD] * 2 + [GUARD | BACK] * 2 + [GUARD] * 2 + [GUARD | AHEAD] * 2


class c_all_lengths(c_lengths):
    PARTS = 20, 12, 16, 60, 18

    def __getitem__(self, key):
        return self.PARTS[key[1]] if key[0] in (145, 445) else (
            super().__getitem__(key))


class c_own_hits(dict):
    """Blasts of all fighters, and one large sphere to bat them back."""

    def __init__(self, make):
        self.m_make = make

    def __bool__(self):
        return True

    def get(self, key, default=()):
        if key[0] in (145, 445):
            return [a_hit(flags=0x3000000, first=0, last=99)]
        if key[0] % 300 not in (210, 211):
            return ()
        if key not in self:
            self[key] = [self.m_make() for _index in range(9)]
        return self[key]


def ball(fighter, *_):
    return [(np.array(fighter.m_position), 5.0)]


def world(fighters, strike=None):
    return blasts.c_blasts(
        fighters, lambda fighter, _bone, _offset: np.array(
            fighter.m_position), ball, lambda fighter, _hit: [
                (np.array(fighter.m_position), 9.0)], strike)


class c_blast_tests(unittest.TestCase):
    def _pair(self, numbers=(1, 2), apart=60, hit=None, **stage):
        def make():
            return hit or a_hit(1, damage=6, push=0)
        pair = [c_fighter(c_moves(
            number, c_all_lengths(), None, c_own_hits(make)), (x, 0, 0))
            for number, x in zip(numbers, (-apart / 2, apart / 2))]
        pair[0].m_other, pair[1].m_other = pair[::-1]
        for fighter in pair:
            fighter.begin()
            fighter.look()
            fighter.m_first = True
        self.m_pair, self.m_world = pair, world(pair, **stage)
        return pair

    def _play(self, one=(), two=(), frames=0):
        """Buttons of both, each with its own ahead."""
        for frame in range(max(frames, len(one), len(two))):
            held = [side[frame] if frame < len(side) else 0
                    for side in (one, two)]
            step_match(self.m_pair, held, None, lambda *_: False, None,
                       self.m_world)

    def test_which_hand_throws(self):
        self.assertEqual(blasts.hand(1, True)[0], 'RHand')
        self.assertEqual(blasts.hand(12, True)[0], 'LHand')

    def test_it_flies_and_hits(self):
        one, two = self._pair()
        self._play(THROW + [AHEAD | LIGHT] + [0] * 11)
        blast, = self.m_world.m_blasts
        self.assertEqual(blast.m_owner, one)
        self._play(frames=60)
        self.assertEqual(self.m_world.m_blasts, [])
        self.assertLess(two.m_health, 250)
        self.assertEqual(one.m_stop, 0)             # only blows stop one
        self.assertGreater(one.m_super, 0)

    def test_the_flash_stays_at_the_hand(self):
        one, _two = self._pair()
        self._play(THROW + [AHEAD | LIGHT])
        for _frame in range(20):
            if self.m_world.m_flashes:
                break
            self._play(frames=1)
        flash, = self.m_world.m_flashes
        place, blast = list(flash.m_place), self.m_world.m_blasts[0]
        self._play(frames=blasts.FLASHES - 1)
        self.assertEqual(self.m_world.m_flashes, [flash])
        self.assertEqual(list(flash.m_place), place)
        self.assertGreater(np.linalg.norm(np.array(blast.m_place) - place), 10)
        self.assertAlmostEqual(flash.m_shown, 0.1)
        self._play(frames=1)
        self.assertEqual(self.m_world.m_flashes, [])

    def test_it_ends_by_itself(self):
        one, two = self._pair()
        self._play(THROW + [AHEAD | HEAVY] + [0] * 11)
        two.m_position[2] = 400.0
        self._play(frames=130)
        self.assertEqual((self.m_world.m_blasts, two.m_health), ([], 250))

    def test_two_meet(self):
        one, two = self._pair()
        self._play(THROW + [AHEAD | LIGHT] + [0] * 11)
        first, = self.m_world.m_blasts
        self.m_world.m_blasts.append(blasts.c_blast(
            two, 0, np.array(first.m_place) + (3.0, 0, 0), first.m_hits))
        self._play(frames=1)
        self.assertEqual(self.m_world.m_blasts, [])

    def test_a_wall_ends_it(self):
        one, two = self._pair(strike=lambda start, end, _radius: (
            [(None, end)] if end[0] > 0 else []))
        self._play(THROW + [AHEAD | LIGHT], frames=70)
        self.assertEqual((self.m_world.m_blasts, two.m_health), ([], 250))

    def test_sent_back_it_grows(self):
        one, two = self._pair()
        blast = blasts.c_blast(one, 0, (0, 6, 0), [None] * 9)
        blast.step()
        yaw = blast.m_yaw
        blast.send_back()
        self.assertEqual((blast.m_owner, blast.m_target), (two, one))
        self.assertAlmostEqual(abs(blast.m_yaw - yaw), math.pi)
        self.assertEqual((blast.m_level, blast.m_faster), (2, 1.5))
        for _turn in range(9):
            blast.send_back()
        self.assertEqual((blast.m_level, blast.m_faster), (7, 3.0))
        blast.send_back()
        self.assertEqual(blast.m_state, blasts.GONE)

    def test_batting_one_back(self):
        one, two = self._pair()
        self._play(THROW + [AHEAD | LIGHT] + [0] * 28)
        blast, = self.m_world.m_blasts
        self._play((), SWING, 20)
        self.assertEqual((blast.m_owner, blast.m_back), (two, 1))
        self.assertIn(two.m_state, (CATCHES, KEEPS, ENDS))
        self._play(frames=80)
        self.assertEqual(two.m_health, 250)
        self.assertLess(one.m_health, 250)

    def test_batting_goes_on_for_ki(self):
        one, two = self._pair()
        self._play((), SWING)
        self.assertEqual(two.m_state, CATCHES)
        ki, two.m_caught = two.m_ki, True
        self._play((), [GUARD] * 10)
        self.assertEqual((two.m_state, two.m_ki), (KEEPS, ki - 6))
        self._play((), [0] * 2)
        self.assertEqual(two.m_state, ENDS)


class c_follow_tests(unittest.TestCase):
    def test_what_a_shot_leaves_when_it_meets_something(self):
        """A bomb on the floor is over at once, but its burst is not."""
        from types import SimpleNamespace
        places = []
        burst = SimpleNamespace(m_state=blasts.FLIES, start=places.append)
        bomb = SimpleNamespace(
            m_state=blasts.OVER, m_place=(1, 2, 3),
            take_after=lambda: [burst])
        flying = blasts.c_blasts((), None, None, None)
        flying.m_beams = [bomb]
        flying._sweep()
        self.assertEqual(flying.m_beams, [burst])
        self.assertEqual(places, [(1, 2, 3)])


@unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
class c_original_tests(unittest.TestCase):
    def setUp(self):
        self.m_elf = Path(ELF).read_bytes()

    def test_the_numbers_of_the_game(self):
        from arika.motion.actions import c_elf_reader
        from blasts_oracle import LOOKS, RECORDS, SPEEDS
        read = c_elf_reader(self.m_elf).read
        np.testing.assert_allclose(struct.unpack(
            '<6f', read(SPEEDS, 24)), FASTER, 1e-6)
        for heavy in (0, 1):
            record = struct.unpack('<I10f2i3f', read(
                RECORDS + 72 * heavy, 64))
            np.testing.assert_allclose(
                (*record[1:4], record[4], record[5], record[9], record[10],
                 record[14]),
                (blasts.SPEEDS[heavy], blasts.RADIUS, blasts.RADIUS,
                 blasts.WIDE, blasts.CONE, blasts.TURN, blasts.WIDEST,
                 blasts.LIVES[heavy]), 1e-5)
        for number in NUMBERS:
            table, = struct.unpack('<I', read(LOOKS + 4 * number, 4))
            name, = struct.unpack('<I', read(table, 4))
            self.assertEqual(read(name, 6).decode(),
                             blasts.look(number).split('/')[-1])

    def test_the_flight(self):
        from blasts_oracle import compare_flight
        seen = set()
        for seed in range(8):
            seen |= compare_flight(self.m_elf, c_all_lengths(), seed)
        self.assertLessEqual(
            {blasts.FLIES, blasts.WAITS, blasts.FADES, blasts.GONE}, seen)

    def test_the_flash(self):
        from blasts_oracle import compare_flash
        for control, parts in ((0x4EB9F0, ['FiAA', 'FiAB']),
                               (0x4EBC30, ['FiAA']),
                               (0x4EBBF0, ['FiAA', 'FiAB'])):
            self.assertEqual(compare_flash(self.m_elf, control), (
                blasts.FLASHES, parts))

    @staticmethod
    def _thrower():
        one = c_fighter(c_moves(1, c_all_lengths()))
        one.m_other = one
        return one

    def test_its_nose_points_where_it_flies(self):
        from blasts_oracle import aimed
        for pitch, yaw in ((-0.35, 0.7), (0.6, -2.5), (0, 3), (-0.8, 0)):
            x, y, z, w = aimed(self.m_elf, pitch, yaw)
            blast = blasts.c_blast(self._thrower(), 0, (0, 6, 0), ())
            blast.m_pitch, blast.m_yaw = pitch, yaw
            for one, two in zip(blast.ahead(), (
                    2 * (x * z + w * y), 2 * (y * z - w * x),
                    1 - 2 * (x * x + y * y))):
                self.assertAlmostEqual(one, two, 4)

    def _throws(self, tick):
        def steer(fighters):
            """One throws after the other, who sometimes guards."""
            step, turn = tick[0] % 70, tick[0] // 70
            tick[0] += 1
            out = []
            for index, fighter in enumerate(fighters):
                ahead = BACK if fighter.m_mirrored else AHEAD
                if turn % 2 != index:
                    out.append(GUARD if turn % 4 > 1 else 0)
                else:
                    out.append((ahead if 0 < step < 5 else 0) | (
                        0 if step != 4 else HEAVY if turn // 2 % 2
                        else LIGHT))
            return out
        return steer

    def test_throws_and_their_hits(self):
        from fighter_oracle import compare
        for seed, numbers in enumerate(zip(NUMBERS[::2], NUMBERS[1::2])):
            chance, tick = random.Random(seed), [0]
            seen = compare(
                self.m_elf, numbers, seed, 290, ((-25, 0, 0), (25, 0, 0)),
                c_all_lengths(), steer=self._throws(tick), hits=c_own_hits(
                    lambda: a_hit(chance.choice((0, 1, 2, 3)), 0,
                                  chance.randint(1, 9), 0,
                                  chance.randint(0, 3), 45,
                                  chance.randint(0, 5), 2)),
                meets=lambda *_: False, blasts=world)
            self.assertLessEqual({'blast', 44, 53}, seen, numbers)

    def test_the_swing(self):
        from fighter_oracle import compare

        class c_catching:
            """Tells some swings that they met a blast."""

            m_met = ()

            def __init__(self, fighters):
                self.m_fighters = fighters

            def step(self):
                pass

            def meet(self):
                for fighter in self.m_fighters:
                    if fighter.m_state in (CATCHES, KEEPS, ENDS) and (
                            chance.random() < 0.06):
                        fighter.m_caught = True
        for seed in range(4):
            chance, taps, seen = random.Random(seed), [[], []], set()

            def steer(fighters):
                out = []
                for fighter, tap in zip(fighters, taps):
                    back, ahead = (AHEAD, BACK) if fighter.m_mirrored else (
                        BACK, AHEAD)
                    if not tap and chance.random() < 0.6:
                        tap += ([GUARD] * 2 + [GUARD | back] * 2 + [
                            GUARD] * chance.randint(1, 9) + [
                                GUARD | ahead] * 2 + [GUARD] * chance.choice(
                                    (0, 5, 40, 90)) + [0] * 9)
                    elif not tap:
                        tap += [chance.choice((
                            UP, DOWN, AHEAD, BACK, JUMP, GUARD | JUMP))] * (
                                chance.randint(1, 6)) + [0] * 6
                    out.append(tap.pop(0))
                return out
            seen |= compare(
                self.m_elf, (NUMBERS[3 * seed], 2), seed, 300,
                ((-12, 0, 0), (12, 0, 0)), c_all_lengths(), steer=steer,
                meets=lambda *_: False, blasts=c_catching)
            self.assertLessEqual({CATCHES, KEEPS}, seen)


if __name__ == '__main__':
    unittest.main()
