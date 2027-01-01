"""Grabs and throws, alone and beside a supplied ELF."""
import math
import os
from pathlib import Path
import struct
from types import SimpleNamespace
import unittest

from arika import rules
from arika.fight import blasts
from arika.fight import fighter_reactions as reactions
from arika.fight import fighter_throws as throws
from arika.fight import native_fight_data as data
from arika.fight.fighter import (
    ATTACK, BACK, FALL, GUARD, HEAVY, JUMP, LIGHT, RECOVER,
    STAND, c_fighter, c_moves, step_match)
from arika.fight.fighter_throws import GRABS, HELD, THROWS
from arika.rules import BOUNCING, STRIKES
from test_hits import a_hit, c_lengths

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
NUMBERS = 1, 2, 3, 4, 5, 9, 10, 11, 12, 22, 23, 24, 25, 26, 27, 28, 29, 30
BOTH = LIGHT | HEAVY
UP_THERE = [0] * 3 + [JUMP] * 3 + [0] * 14 + [GUARD] * 2 + [0] * 8


class c_throw_lengths(c_lengths):
    def __getitem__(self, key):
        if key[0] in (226, 526):
            return 140 if key[1] in (0, 3) else 70
        return 30 if key[0] in (225, 525) else super().__getitem__(key)


class c_grabs(dict):
    """A hand that reaches out, and what throws and blows take."""

    def __bool__(self):
        return True

    def get(self, key, default=()):
        if key not in self:
            self[key] = [
                a_hit(flags=0x100, first=9, last=13)] if key[0] in (
                    225, 525) else [
                a_hit(damage=10 + index, flags=0x30000000, first=first,
                      last=first + 2)
                for index, first in enumerate((44, 51, 56, 98, 200))] if (
                    key[0] in (226, 526)) else ()
        return self[key]


class c_turns(dict):
    """Every part of a throw goes round, each a bit faster than the last."""

    def __init__(self):
        times = [index / 10 for index in range(25)]
        super().__init__({(motion, variant): (times, [
            [0.0, math.sin((variant + 2) * time), 0.0,
             math.cos((variant + 2) * time)] for time in times])
            for motion in (226, 526) for variant in range(32)})


def near(one, two, _hit):
    return math.dist(one.m_position, two.m_position) < 14


def moves(number):
    return c_moves(number, c_throw_lengths(), None, c_grabs(), c_turns())


def pair(numbers=(1, 2), apart=10):
    out = [c_fighter(moves(number), (x, 0, 0)) for number, x in zip(
        numbers, (-apart / 2, apart / 2))]
    out[0].m_other, out[1].m_other = out[::-1]
    for fighter in out:
        fighter.begin()
        fighter.look()
        fighter.m_first = True
    return out


def play(fighters, held, other=(), meets=near):
    """The states of both, frame by frame."""
    out = []
    for frame, buttons in enumerate(held):
        step_match(fighters, (buttons, other[frame] if frame < len(
            other) else 0), None, meets)
        out.append(tuple(fighter.m_state for fighter in fighters))
    return out


class c_throw_tests(unittest.TestCase):
    def test_a_grab(self):
        fighters = pair()
        states = play(fighters, [0, 0, BOTH] + [0] * 12)
        self.assertEqual(states[2][0], GRABS)
        self.assertIn((THROWS, HELD), states)
        self.assertLess(states.index((THROWS, HELD)), 14)

    def test_a_blow_becomes_a_grab_with_the_other_button(self):
        states = play(pair(), [0, 0, LIGHT, BOTH, 0])
        self.assertEqual([state for state, _other in states[2:4]],
                         [ATTACK, GRABS])
        states = play(pair(), [0, 0, LIGHT, LIGHT, BOTH, 0])
        self.assertNotIn(GRABS, [state for state, _other in states])

    def test_a_miss(self):
        fighters = pair(apart=60)
        states = play(fighters, [0, 0, BOTH] + [0] * 60)
        self.assertNotIn(THROWS, [state for state, _other in states])
        self.assertEqual(states[-1], (STAND, STAND))

    def test_who_cannot_be_grabbed(self):
        fighters = pair()
        play(fighters, [0, 0, BOTH])
        for state, free in ((STAND, True), (reactions.GUARDED, False),
                            (reactions.HIT, False), (reactions.LIE, False),
                            (43, True), (ATTACK, True)):
            self.assertEqual(state in rules.GRABBED, free, state)
        for _frame in range(20):
            fighters[1].m_ungrabbed = 12            # it just got up
            play(fighters, [0])
        self.assertNotEqual(fighters[0].m_state, THROWS)

    def _grabs_out_of(self, reaction):
        fighters = pair()
        one, two = fighters
        two.m_side = [1.0, 0.0, 0.0], (-1.0, 0.0, 0.0), 0
        two.enter(reactions.HIT, (reaction, SimpleNamespace(
            m_stun=0, m_push=0, m_launch=0, m_flags=0, m_block=0), 0.0))
        states = play(fighters, [0, 0, BOTH] + [0] * 14)
        return (THROWS, HELD) in states

    def test_the_helpless_can_be_grabbed(self):
        """Whoever is stuck on a wall, or dazed on its feet."""
        for reaction in (reactions.ON_WALL, 10, 11):
            self.assertTrue(self._grabs_out_of(reaction), reaction)
        self.assertFalse(self._grabs_out_of(0))     # a mere flinch

    def test_a_blow_comes_before_a_grab(self):
        fighters = pair()
        fighters[1].m_moves.m_hits[200, 0] = [a_hit(first=3, last=20)]
        states = play(fighters, [0] * 4 + [BOTH] + [0] * 25,
                      [0] * 8 + [LIGHT])
        self.assertNotIn(THROWS, [state for state, _other in states])
        self.assertIn(reactions.HIT, [state for state, _other in states])

    def test_no_guard_against_it(self):
        states = play(pair(), [0, 0, BOTH] + [0] * 12, [GUARD] * 15)
        self.assertIn((THROWS, HELD), states)

    def test_everybody_throws_and_both_get_up(self):
        for number in NUMBERS:
            for back in (0, BACK):
                for start in ([0] * 3, UP_THERE):
                    with self.subTest(number=number, back=back,
                                      high=len(start) > 3):
                        fighters = pair((number, 2 if number != 2 else 1))
                        states = play(
                            fighters, start + [BOTH | back] + [0] * 620,
                            start)
                        self.assertIn((THROWS, HELD), states)
                        self.assertIn(states[-1][0], (STAND, RECOVER))
                        self.assertIn(states[-1][1], (STAND, RECOVER))
                        if number not in (2, 3, 29, 30):    # their blasts do
                            self.assertLess(fighters[1].m_health, 250)
                        for fighter in fighters:
                            self.assertFalse(
                                fighter.m_careful or fighter.m_rising)

    def test_some_go_round_with_their_motion(self):
        for number, spins in ((1, True), (2, False), (26, True)):
            one, two = fighters = pair((number, 9))
            play(fighters, [BOTH] * 2)
            seen = set()
            for _frame in range(50):
                play(fighters, [0])
                if (one.m_state, two.m_state) == (THROWS, HELD):
                    seen.add((round(one.m_angle, 2), round(two.m_angle, 2)))
            self.assertEqual(len(seen) > 30, spins, number)

    def test_nobody_else_hits_them(self):
        fighters = pair()
        play(fighters, [0, 0, BOTH] + [0] * 20)
        self.assertEqual(fighters[0].m_state, THROWS)
        for fighter in fighters:
            before = fighter.m_health
            fighter.m_safe = max(fighter.m_safe, 1)
            fighter.take(a_hit(), fighter.m_other, 0.0)
            self.assertEqual(fighter.m_health, before)

    def test_who_is_thrown_moves_by_the_other_ones_size(self):
        fighters = pair((23, 5))
        play(fighters, [0, 0, BOTH] + [0] * 12)
        self.assertIs(fighters[1].m_borrowed, fighters[0].m_moves)
        fighters[1].enter(FALL)
        self.assertIsNone(fighters[1].m_borrowed)

    def test_who_is_let_go_by_accident_falls(self):
        fighters = pair()
        play(fighters, [0, 0, BOTH] + [0] * 12)
        fighters[0].enter(FALL)
        self.assertEqual(fighters[1].m_state, FALL)

    def test_blasts_of_throws(self):
        for number in (2, 3, 22):
            fighters = pair((number, 1))
            shots = []
            for buttons in [0, 0, BOTH] + [0] * 260:
                step_match(fighters, (buttons, 0), None, near)
                shots += fighters[0].m_thrown
            self.assertEqual([kind for kind, _hits in shots],
                             [blasts.THROWERS[number]])

    @unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
    def test_the_numbers_of_the_game(self):
        from fighter_oracle import read_attacks, signed
        from arika.motion.actions import c_elf_reader
        elf = Path(ELF).read_bytes()
        read = c_elf_reader(elf).read

        def words(at, count, kind='I'):
            return struct.unpack('<%d%s' % (count, kind), read(at, 4 * count))
        for wanted, at in ((rules.MAY_GRAB, 0x4A0C60),
                           (rules.GRABBED, 0x4A0C80)):
            mask = sum(word << 32 * place for place, word in enumerate(
                words(at, 4)))
            self.assertEqual(wanted, {state for state in range(83)
                                      if mask >> state & 1} - {31})
        for index, bounce in enumerate(BOUNCING):
            for one, two in zip(bounce, words(0x4A0D90 + 12 * index, 3, 'f')):
                self.assertAlmostEqual(one, two, 5)
        for index, strike in enumerate(
                (*place, *sent) for place, sent in STRIKES):
            at = 0x491F40 + 44 * index
            along, up, turn = words(at, 3, 'f')
            mine, = words(at + 12, 1)
            frame, rise, speed, pull, round_ = words(at + 16, 5, 'f')
            its, = words(at + 40, 1)
            for one, two in zip((*strike[:3], *strike[4:8]), (
                    along, up, turn, frame, -rise, speed, pull)):
                self.assertAlmostEqual(one, two, 5)
            self.assertEqual((strike[3], strike[8]), (mine, round_ > 0))
            if strike[9] is not None:
                self.assertEqual(strike[9], its)
        for kind, at in (('vegeta', 0x4A1C20), ('piccolo', 0x4AE030),
                         ('cell', 0x4963A0)):
            speed, body, _same, stage = words(at + 4, 4, 'f')
            life, = words(at + 56, 1, 'f')
            self.assertEqual(blasts.THROWN[kind][:2], (speed, life))
            self.assertAlmostEqual(blasts.THROWN[kind][4] or stage, stage, 5)
            self.assertIn(blasts.THROWN[kind][3], (body, 0.0))
        for number in NUMBERS:
            actions = {slot: records for slot, records in {
                **data.ACTIONS, **data.OWN_ACTIONS.get(number, {})}.items()
                if slot in (158, 161, 175, 177, 180, 188, 225, 525, 226, 526)}
            _ends, found = read_attacks(elf, number, {
                slot: len(records) for slot, records in actions.items()})
            for slot, records in actions.items():
                for one, two in zip(records, found[slot]):
                    self.assertEqual(one[:5], two[:5])
                    self.assertAlmostEqual((*one, 1.0)[5], two[5], 4)
        self.assertEqual(signed(0xFFFF), -1)



@unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
class c_who_is_grabbed_tests(unittest.TestCase):
    def test_each_state_and_reaction(self):
        """0x30D180, for a grab, a long arm and a ride."""
        from stage_break_oracle import c_break_oracle
        ee = c_break_oracle(Path(ELF).read_bytes())
        one, two = ee.allocate(0x2000), ee.allocate(0x2000)
        ee.write_int(two + 0x24, 0x40000, 4)
        for more, reached in ((0, set()), (0x89040, throws.FLYING),
                              (0x81040, throws.RIDDEN)):
            for state in range(83):
                for reaction in range(29) if state == reactions.HIT else (
                        0,):
                    ee.write_int(two + 0x538, state, 4)
                    ee.write_int(two + 0x69C, reaction, 4)
                    theirs = ee.call(0x30D180, one, two, 0, more) & 0xFF
                    self.assertEqual(bool(theirs), state in rules.GRABBED or (
                        state == reactions.HIT and reaction in (
                            rules.HELPLESS | reached)), (state, reaction))


@unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
class c_original_tests(unittest.TestCase):
    """Every fighter throws; which way, and from where, takes turns."""

    def _compare(self, numbers):
        from fighter_oracle import compare
        elf, seen = Path(ELF).read_bytes(), set()
        for number in numbers:
            place = NUMBERS.index(number)
            back, high = BACK * (place % 2), place % 4 > 1
            start = UP_THERE if high else [0] * 3
            held = start + [BOTH | back] * 2
            both = number, NUMBERS[place - 5]

            def script(index, frame):
                buttons = (held, start)[index]
                return buttons[frame] if frame < len(buttons) else 0
            with self.subTest(number=number, back=back, high=high):
                seen |= compare(
                    elf, both, frames=290, script=script, positions=(
                        (-5, 0, 0), (5, 0, 0)), meets=near,
                    moves=[moves(one) for one in both])
        self.assertLessEqual({GRABS, THROWS, HELD, reactions.HIT}, seen)

    def test_a_dazed_one(self):
        """A blow dazes, and the grab after it takes hold."""
        from fighter_oracle import compare

        class c_dazes(c_grabs):
            def get(self, key, default=()):
                return [a_hit(kind=10, damage=1, first=3, last=6)] if (
                    key[0] == 200) else super().get(key, default)
        seen = compare(
            Path(ELF).read_bytes(), (1, 2), frames=180,
            script=lambda index, frame: 0 if index else (
                LIGHT if frame == 2 else BOTH if 90 <= frame < 93 else 0),
            positions=((-5, 0, 0), (5, 0, 0)), meets=lambda one, two, _hit: (
                math.dist(one.m_position, two.m_position) < 40),
            moves=[c_moves(number, c_throw_lengths(), None, c_dazes(),
                           c_turns()) for number in (1, 2)])
        self.assertLessEqual({GRABS, THROWS, HELD, reactions.HIT}, seen)

    def test_1_to_5(self):
        self._compare(NUMBERS[:5])

    def test_9_to_22(self):
        self._compare(NUMBERS[5:10])

    def test_23_to_26(self):
        self._compare(NUMBERS[10:14])

    def test_27_to_30(self):
        self._compare(NUMBERS[14:])


if __name__ == '__main__':
    unittest.main()
