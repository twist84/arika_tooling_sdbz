"""The homing attack, alone and beside the code of a supplied ELF."""
from collections import Counter
import math
import os
from pathlib import Path
import random
import struct
import unittest

from arika.fight import fighter_homing as homing
from arika.fight import native_fight_data as data
from arika.fight.fighter import (
    AHEAD, AIR, ATTACK, BACK, DOWN, GUARD, HEAVY, HOVERING, JUMP, LIGHT, UP,
    SPECIAL, c_fighter, c_moves, flat_floor, step_match)
from arika.fight.fighter_homing import (
    BREAKS_OFF, HOMES, HOMES_HARD, HOMING, KI, THROWN_OFF)
from arika.fight.sword import DRAWN, SHEATHED
from test_hits import a_hit, c_blows, c_lengths, near

ELF = os.environ.get('SDBZ_EU_BETA_ELF')


def pair(numbers=(1, 3), apart=60.0, make=None):
    hits = c_blows(make or (lambda: a_hit(first=5, last=14)))
    one, two = fighters = [c_fighter(c_moves(
        number, c_lengths(), hits=hits), (place, 0.0, 0.0), flat_floor)
        for number, place in zip(numbers, (-apart / 2, apart / 2))]
    one.m_other, two.m_other = two, one
    for fighter in fighters:
        fighter.m_ki = 50.0
        fighter.face()
    return fighters


def play(fighters, buttons, others=()):
    """Returns the states of the first one, each only once."""
    seen = []
    for frame, held in enumerate(buttons):
        step_match(fighters, (
            held, others[frame] if frame < len(others) else 0), None, near)
        if not seen or seen[-1] != fighters[0].m_state:
            seen.append(fighters[0].m_state)
    return seen


class c_homing_tests(unittest.TestCase):
    def test_guard_with_a_blow_flies_over_and_strikes(self):
        for state, button in HOMING.items():
            one, two = fighters = pair()
            health, ki = two.m_health, one.m_ki
            self.assertIn(state, play(fighters, [GUARD | button] * 2))
            self.assertLess(one.m_ki, ki - KI + 1)
            play(fighters, [0] * 60)
            self.assertLess(two.m_health, health)

    def test_a_frame_apart_is_together(self):
        for first, state in ((GUARD, HOMES), (LIGHT, HOMES)):
            one, _two = fighters = pair()
            play(fighters, [first, GUARD | LIGHT])
            self.assertEqual(one.m_state, state)

    def test_not_without_ki(self):
        one, _two = fighters = pair()
        one.m_ki = KI - 1
        self.assertNotIn(HOMES, play(fighters, [GUARD | LIGHT] * 2))

    def test_a_blow_turns_into_one_only_at_its_start(self):
        for wait, begins in ((5, True), (homing.WIND_UP[0] + 4, False)):
            fighters = pair()
            seen = play(fighters, [LIGHT] + [0] * wait + [GUARD | LIGHT] * 2)
            self.assertIn(ATTACK, seen)
            self.assertEqual(HOMES in seen, begins)

    def test_guard_breaks_it_off(self):
        fighters = pair(apart=100.0)
        seen = play(fighters, [GUARD | LIGHT] * 2 + [0] * 5 + [
            GUARD] * 2 + [0] * 60)
        self.assertEqual(seen[:2], [HOMES, BREAKS_OFF])

    def test_it_ends_when_the_opponent_is_never_reached(self):
        one, two = fighters = pair(apart=60.0)
        play(fighters, [GUARD | LIGHT] * 2)
        seen = Counter()
        for _frame in range(200):
            two.m_position[0] = two.m_last[0] = one.m_position[0] + 60
            play(fighters, [0])
            seen[one.m_state, one.m_action.m_index] += 1
        self.assertIn((BREAKS_OFF, 2), seen)
        # Once the wind-up is over; the frame of the change counts there.
        self.assertEqual(seen[HOMES, 1], homing.LONGEST + 1)

    def test_a_guard_throws_it_off(self):
        for button in (LIGHT, HEAVY):
            one, _two = fighters = pair()
            seen = play(fighters, [GUARD | button] * 2 + [0] * 90,
                        [0] * 5 + [GUARD] * 90)
            self.assertIn(THROWN_OFF, seen)
            self.assertTrue(one.m_grounded)

    def test_guard_held_hovers_after_that(self):
        for held, stance in ((GUARD, HOVERING), (0, AIR)):
            one, _two = fighters = pair()
            one.m_position[1] += 60
            one.m_last[1] += 60
            one.enter(THROWN_OFF, 1)
            play(fighters, [held] * 32)
            self.assertNotEqual(one.m_state, THROWN_OFF)
            self.assertEqual(one.m_stance, stance)

    def test_the_other_kind_follows_a_hit(self):
        for again, state in ((LIGHT, None), (HEAVY, HOMES_HARD)):
            one, _two = fighters = pair(
                make=lambda: a_hit(stop=9, first=5, last=14))
            play(fighters, [GUARD | LIGHT] * 2)
            while not one.m_landed:
                play(fighters, [0])
            self.assertGreater(one.m_stop, 2)
            play(fighters, [0, GUARD | again])
            self.assertEqual(one.m_later and one.m_later[0], state)
            seen = play(fighters, [0] * 12)
            self.assertEqual(HOMES_HARD in seen, state is not None)

    def test_the_androids_leap_on_after_a_hit(self):
        for number, kind in (24, 49), (25, 44), (23, None):
            for again in (0, LIGHT):
                one, _two = fighters = pair((number, 3), make=lambda: a_hit(
                    stop=9, first=5, last=14))
                play(fighters, [GUARD | LIGHT] * 2)
                while not one.m_landed:
                    play(fighters, [0])
                seen = play(fighters, [0, 0, again] + [0] * 12)
                leaps = SPECIAL in seen
                self.assertEqual(leaps, bool(again and kind), number)
                if leaps:
                    self.assertEqual(one.m_kind, kind)

    def test_what_landed_before_does_not_count(self):
        for number in (24, 3):
            one, _two = fighters = pair((number, 1))
            one.m_landed = True                     # as a throw leaves it
            play(fighters, [GUARD | LIGHT] * 2)
            self.assertEqual(one.m_state, HOMES)
            seen = play(fighters, [0] + [GUARD | HEAVY] * 2 + [0] * 60)
            self.assertNotIn(HOMES_HARD, seen)
            self.assertNotIn(SPECIAL, seen)

    def test_the_next_swing_of_a_string_has_to_hit(self):
        for apart, may in ((14.0, True), (90.0, False)):
            one, _two = fighters = pair((2, 1), apart)
            play(fighters, [LIGHT] + [0] * 4 + [LIGHT])
            swings = []
            for _frame in range(40):
                play(fighters, [0])
                swings.append((one.m_slot, one.homes_late()))
            self.assertIn((215, False), swings)
            self.assertEqual((215, True) in swings, may)

    def test_not_out_of_a_jump(self):
        one, _two = fighters = pair()
        play(fighters, [JUMP] * 3 + [0] * 8 + [LIGHT])
        self.assertEqual(one.m_state, ATTACK)
        self.assertFalse(one.homes_late())

    def test_a_dash_shakes_it_off(self):
        one, two = pair(apart=40.0)
        chase = homing.c_homing(one)
        chase.lose()
        self.assertTrue(chase.m_follows)
        two.m_state = 18
        from_a_dash = homing.c_homing(one)
        chase.lose()
        from_a_dash.lose()
        self.assertFalse(chase.m_follows)
        self.assertTrue(from_a_dash.m_follows)

    def test_the_goal_moves_ten_a_frame(self):
        one, two = pair()
        one.enter(HOMES)
        chase = homing.c_homing(one)
        height = two.m_position[1]
        two.m_position = [30.0, height + 40, 30.0]
        chase.steer()
        self.assertEqual([round(part, 5) for part in chase.m_goal],
                         [30.0, height + 10, 10.0])
        self.assertAlmostEqual(math.hypot(*one.m_speed), homing.SPEED)

    def test_the_heavy_one_draws_a_sword(self):
        for number in (12, 27):
            for state, button in HOMING.items():
                one, _two = fighters = pair((number, 1))
                play(fighters, [GUARD | button] * 2)
                self.assertEqual(one.m_sword.m_state, (
                    SHEATHED, DRAWN)[state == HOMES_HARD])
                play(fighters, [0] * 90)
                self.assertEqual(one.m_sword.m_state, SHEATHED)


@unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
class c_original_tests(unittest.TestCase):
    def _compare(self, seeds, pairs):
        from fighter_oracle import compare
        elf, seen = Path(ELF).read_bytes(), Counter()
        for seed, numbers in zip(seeds, pairs):
            chance, queues = random.Random(seed), ([], [])

            def make():
                return a_hit(
                    chance.choice((0, 3, 6)), 0, 1, 1, 1, 45,
                    chance.randint(0, 5), chance.randint(0, 7),
                    first=chance.randint(3, 9), last=14)

            def wish():
                kind, blow = chance.random(), chance.choice((LIGHT, HEAVY))
                if kind < 0.35:
                    return [0, 0] + [GUARD | blow] * 2 + [0] * chance.randint(
                        0, 60) + [GUARD] * chance.choice((0, 0, 2))
                if kind < 0.5:                      # out of a blow
                    return [0, blow, blow | GUARD] + [0] * 10
                if kind < 0.6:
                    return [0, JUMP] + [0] * chance.randint(2, 20) + [
                        GUARD | LIGHT] * 2
                if kind < 0.7:
                    return [GUARD] * chance.randint(3, 40)
                if kind < 0.8:
                    way = chance.choice((UP, DOWN, AHEAD, BACK))
                    return [way, 0, 0, way, way, way]
                return [chance.choice((0, UP, DOWN, AHEAD, BACK))
                        ] * chance.randint(3, 30)

            def steer(fighters):
                for fighter, queue in zip(fighters, queues):
                    seen[fighter.m_state] += 1
                    queue.extend(() if queue else wish())
                return [queue.pop(0) for queue in queues]
            with self.subTest(seed=seed, numbers=numbers):
                compare(elf, numbers, seed, 300, (
                    (-chance.randint(10, 45), 0, 0),
                    (chance.randint(10, 45), 0, chance.randint(-9, 9))),
                    c_lengths(), hits=c_blows(make), meets=near, steer=steer)
        self.assertLessEqual({HOMES, HOMES_HARD, BREAKS_OFF, THROWN_OFF},
                             set(seen))

    def test_beside_the_original_code(self):
        self._compare(range(4), ((1, 3), (2, 22), (9, 26), (4, 23)))

    def test_those_with_their_own_beside_the_original_code(self):
        self._compare(range(5, 9), ((27, 12), (12, 27), (24, 25), (27, 12)))

    def test_the_numbers_of_the_game(self):
        from arika.motion.actions import c_elf_reader
        from fighter_oracle import read_attacks
        elf = Path(ELF).read_bytes()
        read = c_elf_reader(elf).read

        def words(at, count, kind='f'):
            return struct.unpack('<%d%s' % (count, kind), read(at, 4 * count))
        for at, value in (
                (0x4F809C, homing.NEAREST), (0x4F80A0, homing.LEAP),
                (0x4F80A8, homing.LOST),
                (0x4F80B4, homing.SHAKEN_OFF ** 2)):
            self.assertAlmostEqual(words(at, 1)[0], value, 5)
        self.assertEqual(words(0x4F95BC, 1), homing.CLOSE[1:])
        for base in (100, 400, 700):
            slots = {slot: data.ACTIONS[slot] for slot in range(
                base + 20, base + 24) if slot in data.ACTIONS}
            slots.update((slot, data.ACTIONS[slot]) for slot in (
                base + 122, base + 123))
            _ends, found = read_attacks(elf, 1, {
                slot: len(records) for slot, records in slots.items()})
            for slot, records in slots.items():
                for one, two in zip(records, found[slot]):
                    self.assertEqual(one[:5], two[:5])


if __name__ == '__main__':
    unittest.main()
