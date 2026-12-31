"""The moves that a card teaches everybody, beside the original code."""
import math
import os
from pathlib import Path
import struct
import unittest

from arika_fighter import HEAVY, JUMP, LIGHT, c_fighter, c_moves
from arika_fighter_specials import SCRIPTS, SHOUTS, SPECIAL, c_specials
from arika_native_fight_data import FIGHTERS
from arika_native_shot_data import RECORDS
from arika_native_special_data import RANKS, SHARED, SPECIALS
from arika_shots import GONE, c_fire, flares, models
from arika_skills import c_skills
from test_arika_fighter import c_lengths
from test_arika_specials import (
    c_grip_hits, c_long, c_parry_hits, c_shot_hits, enter, near, shots)

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
BOTH = 0x240                            # light and heavy together


class c_longer(c_long):
    FRAMES = {**c_long.FRAMES, 326: 60, 626: 60}


def bits(kind):
    return 1 << next(place for place, row in enumerate(SHARED) if (
        row[0] == kind))


def script_of(kind, which=0, leaps=False):
    """The command of a move, and then some buttons."""
    rows = next(row[2] for row in SHARED if row[0] == kind)
    ways = [way & ~0x20 for way in rows[which % len(rows)][2:-1]]
    return ([JUMP] * 3 + [0] * 14 if leaps else []) + enter(
        ways, BOTH, after=0) + [BOTH] * 20 + [BOTH, 0, 0, 0] * 10 + [0] * 140


class c_taught_tests(unittest.TestCase):
    def test_ranks(self):
        for number, rows in SPECIALS.items():
            self.assertEqual(len(rows), len(RANKS[number]))
            self.assertEqual(sorted(RANKS[number], reverse=True),
                             list(RANKS[number]))
        kinds = [kind for kind, _rows in c_specials(1, shared=0xFFFFF).m_moves]
        self.assertEqual(kinds[:3], [104, 134, 31])     # the supers go first
        self.assertEqual(kinds[-4:], [6, 4, 3, 5])
        self.assertEqual(len(c_specials(1).m_moves), len(SPECIALS[1]))

    def test_all_are_there(self):
        self.assertLessEqual({row[0] for row in SHARED}, set(SCRIPTS))
        for kind, *_rest in SHARED:
            self.assertEqual(set(SHOUTS.get(kind, FIGHTERS)), set(FIGHTERS))

    def test_only_who_was_taught_can_do_it(self):
        for shared in (0, bits(89)):
            fighter = c_fighter(c_moves(1, c_longer()), skills=c_skills(
                shared=shared))
            other = c_fighter(c_moves(2, c_longer()), (15.0, 0.0, 0.0))
            fighter.m_other, other.m_other = other, fighter
            fighter.begin()
            began = False
            for buttons in script_of(89):
                fighter.step(buttons)
                began = began or fighter.m_state == SPECIAL and (
                    fighter.m_kind == 89)
            self.assertEqual(began, bool(shared))

    def test_fire_burns_at_three_heights(self):
        owner = c_fighter(c_moves(1, c_longer()))
        owner.m_other = c_fighter(c_moves(2, c_longer()), (15.0, 0.0, 0.0))
        fire = c_fire(owner, RECORDS[0x4B1F60], (), 0, scale=0.7, far=50.0)
        fire.start(None)
        x, y, z = owner.m_position
        self.assertAlmostEqual(math.dist(fire.m_place[::2], (x, z)), 50.0)
        heights = set()
        for _frame in range(fire.SMALLER):
            fire.step()
            heights.add(round(float(fire.pieces()[0][0][1] - fire.m_place[1])))
            for name in ('BdAA', 'BdAB', 'BdBA', 'BdBB'):
                for _ahead, _turn, size, clear in fire.seen(name):
                    self.assertGreater(min(size), 0)
                    self.assertTrue(0 <= clear <= 1)
        self.assertEqual(heights, {15, 22, 29})
        while fire.m_state != GONE:
            fire.step()
        self.assertEqual(fire.m_age, fire.OVER + 1)

    def test_their_files(self):
        self.assertEqual(models(1), set())
        self.assertEqual(models(1, bits(31)), {'e04268'})
        self.assertEqual(flares(1, bits(89)), {'eff/e00/e00326'})


@unittest.skipUnless(ELF, 'needs the ELF of the EU beta')
class c_original_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m_elf = Path(ELF).read_bytes()

    def _at(self, place, form):
        return struct.unpack_from(form, self.m_elf, place - 0xFFF80)

    def _compare(self, kind, number, script, lengths=None, **more):
        from fighter_oracle import compare
        hits = {210: c_parry_hits, 44: c_grip_hits}.get(kind, c_shot_hits)
        self.assertIn(SPECIAL, compare(
            self.m_elf, (number, 1), frames=len(script),
            lengths=lengths or c_long(),
            positions=((-12, 0, 0), (12, 0, 0)), hits=hits(), meets=near,
            script=lambda index, frame: 0 if index else script[frame],
            blasts=shots, gauge=240, shared=bits(kind), **more))

    def test_the_tables(self):
        for place, (kind, rank, commands) in enumerate(SHARED):
            row = self._at(0x49F720 + 44 * place, '<11I')
            self.assertEqual((row[0] - 137, row[2]), (kind % 200, rank))
            for command, at in zip(commands, row[3:]):
                way, flags, count = self._at(at, '<3H')
                self.assertEqual((way, flags, *self._at(
                    at + 6, '<%dH' % (count + 1))), command)
            words = self._at(0x47CBC0 + 0x7C * place, '<124b')
            for number, said in SHOUTS.get(kind, {}).items():
                self.assertEqual(words[4 * number:4 * number + 2], said)

    def _some(self, *kinds):
        """Each by somebody whose own move it is not."""
        numbers = sorted(FIGHTERS)
        for kind in kinds:
            number = numbers[kind * 7 % len(numbers)]
            with self.subTest(kind=kind, number=number):
                self._compare(kind, number, script_of(
                    kind, kind, kind % 2 == 0))

    def test_beams_and_blades(self):
        self._some(3, 8, 17, 31, 71)

    def test_flying_things(self):
        self._some(67, 22, 35, 82, 40)

    def test_blows(self):
        self._some(46, 49, 44, 53)

    def test_kicks_and_the_parry(self):
        self._some(57, 50, 210, 56)

    def test_fire_near_or_far(self):
        for number, which in ((9, 0), (2, 1)):
            with self.subTest(number=number, which=which):
                self._compare(90, number, script_of(90, which, which == 1))

    def test_the_fang_fist_in_time_or_not(self):
        for number, late in ((2, 0), (9, 2), (1, -6)):
            script = script_of(89)[:-200] + [0] * 220
            at = len(script) - 220
            for button, wait in ((LIGHT, 17), (LIGHT, 20), (LIGHT, 20),
                                 (HEAVY, 20)):
                script[at + wait + late:at + wait + late + 2] = [button] * 2
                at += 22 if button == LIGHT else 25
            with self.subTest(number=number, late=late):
                self._compare(89, number, script, c_longer())


if __name__ == '__main__':
    unittest.main()
