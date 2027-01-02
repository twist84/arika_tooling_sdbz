"""Standing, walking, jumping and the camera, also beside the original code."""
import math
import os
from pathlib import Path
import unittest

from arika import rules
from arika.fight import fighter as fight
from arika.fight import native_fight_data as data
from arika.fight.fight_camera import c_fight_camera
from arika.fight.fighter import (
    AHEAD, BACK, DOWN, GUARD, HEAVY, JUMP, LIGHT, UP, c_fighter, flat_floor)
from arika.rules import c_ways, step_match

ELF = os.environ.get('SDBZ_EU_BETA_ELF')


class c_lengths(dict):
    """Made-up lengths of the motions, alike in all tests."""

    FRAMES = {101: 130, 102: 40, 103: 42, 141: 30, 401: 100, 404: 44, 441: 30,
              216: 59}

    def __contains__(self, key):
        return True

    def __getitem__(self, key):
        return self.FRAMES.get(key[0], {
            0: 59, 1: 12, 2: 14, 3: 20}.get(key[1], 30))


class c_trails(dict):
    """Made-up ways of the bone `Trans`: every blow goes 2 ahead in 0.2 s."""

    def __init__(self):
        way = [0.0, 0.2], [[0.0, 0.0, 0.0], [0.0, 0.0, 2.0]]
        super().__init__({
            (motion, variant): way for variant in range(32)
            for motion in (*range(200, 230), *range(500, 530))})


class c_test_moves(fight.c_moves):
    """Round numbers in place of those of the game."""

    def __init__(self):
        super().__init__(2, c_lengths())
        self.m_speeds = [1.0, 0.5, 0.8, 0.9, 0.4]
        self.m_jumps = [(2.5, 0.0, -0.125), (2.5, 1.0, -0.125),
                        (2.5, 1.0, -0.125)] + [(3.0, 0.0, -0.1)] * 3


def high_floor(start, end):
    """A floor at 50 on the right side, at 0 on the left."""
    height = 50.0 if end[0] > 0 else 0.0
    stop = flat_floor((start[0], start[1] - height, start[2]),
                      (end[0], end[1] - height, end[2]))
    return stop and [stop[0], stop[1] + height, stop[2]]


def fence(start, end, radius):
    """A wall on the right that lets one slide."""
    return [25 - radius, end[1], end[2]] if end[0] > 25 - radius else None


def pair(distance=40.0, floor=flat_floor, wall=None):
    fighters = [c_fighter(c_test_moves(), (x, 0, 0), floor, wall)
                for x in (-distance / 2, distance / 2)]
    fighters[0].m_other, fighters[1].m_other = fighters[1], fighters[0]
    for fighter in fighters:
        fighter.begin()
    return fighters


def play(fighters, buttons, frames=1):
    for _ in range(frames):
        step_match(fighters, buttons)


class c_fighter_tests(unittest.TestCase):
    def test_they_look_at_each_other(self):
        one, two = pair()
        self.assertAlmostEqual(one.m_angle, math.pi / 2)
        self.assertAlmostEqual(two.m_angle, -math.pi / 2)

    def test_walking_ahead_comes_closer_and_stops(self):
        one, two = fighters = pair()
        play(fighters, (AHEAD, 0), 10)
        self.assertEqual(one.m_state, 1)
        self.assertGreater(one.m_position[0], -12)
        x = one.m_position[0]
        play(fighters, (0, 0), 5)
        self.assertEqual((one.m_state, one.m_position[0]), (0, x))
        self.assertEqual(two.m_position[0], 20)

    def test_the_floor_takes_a_little_of_every_step(self):
        one, _two = fighters = pair()
        play(fighters, (AHEAD, 0))
        self.assertAlmostEqual(one.m_position[0] + 20, 1.15 * (
            (1 + 3.5 / 12) * 11.5 / 15) ** 2)

    def test_they_push_each_other_apart(self):
        one, two = fighters = pair(6)
        play(fighters, (0, 0))
        self.assertAlmostEqual(two.m_position[0] - one.m_position[0], 7.4,
                               delta=0.05)
        play(fighters, (AHEAD, 0), 20)
        self.assertGreater(two.m_position[0], 6)

    def test_a_wall_stops_them(self):
        fighters = pair(wall=fence)
        play(fighters, (0, BACK), 40)
        self.assertAlmostEqual(fighters[1].m_position[0], 21.5, delta=0.1)

    def test_nobody_gets_further_apart_than_allowed(self):
        fighters = pair()
        play(fighters, (BACK, 0), 300)
        self.assertAlmostEqual(fighters[0].m_position[0], -80, delta=0.2)

    def test_walking_sideways_goes_around(self):
        one, two = fighters = pair()
        play(fighters, (UP, 0), 60)
        self.assertEqual(one.m_state, 3)
        self.assertGreater(abs(one.m_position[2]), 10)
        x, _y, z = one.distance()
        self.assertAlmostEqual(math.hypot(x, z), 40, delta=2)

    def test_a_jump_goes_up_and_lands(self):
        one, _two = fighters = pair()
        play(fighters, (JUMP | AHEAD, 0))
        self.assertEqual(one.m_state, 9)
        seen, top = [], 0
        for _ in range(80):
            play(fighters, (0, 0))
            top = max(top, one.m_position[1])
            if one.m_state not in seen:
                seen.append(one.m_state)
        self.assertEqual(seen, [9, 10, 11, 55, 0])
        self.assertAlmostEqual(top, 6 + 2.5 * 21 - 0.125 * 210)
        self.assertGreater(one.m_position[0], 0)
        self.assertEqual(one.m_position[1], 6)

    def test_jump_must_be_pressed_again(self):
        one, _two = fighters = pair()
        play(fighters, (JUMP, 0), 120)
        self.assertEqual(one.m_state, fight.STAND)

    def test_high_jumps_and_steering(self):
        one, _two = fighters = pair()
        play(fighters, (JUMP | UP, 0), 6)
        self.assertEqual(one.m_state, 74)
        play(fighters, (AHEAD, 0), 20)
        self.assertEqual(one.m_position[0], -20)
        play(fighters, (AHEAD, 0), 20)
        self.assertGreater(one.m_position[0], -20)

    def test_turning_around_after_a_jump_over(self):
        one, two = fighters = pair()
        two.m_position[0] = two.m_last[0] = -40.0
        play(fighters, (0, 0))
        self.assertEqual(one.m_state, fight.TURN)
        play(fighters, (0, 0), 40)
        self.assertEqual(one.m_state, fight.STAND)
        self.assertAlmostEqual(one.m_angle, -math.pi / 2)

    def test_past_the_edge_one_falls(self):
        fighters = one, _two = pair(floor=lambda start, end: (
            None if end[0] < -30 else flat_floor(start, end)))
        for _ in range(40):
            play(fighters, (BACK, 0))
            if one.m_state == fight.FALL:
                break
        self.assertEqual(one.m_state, fight.FALL)
        play(fighters, (0, 0), 4)
        self.assertLess(one.m_speed[1], 0)
        play(fighters, (0, 0), 60)
        self.assertEqual(one.m_position[1], -10.0)

    def test_a_double_tap_dashes_and_costs_a_bar(self):
        one, _two = fighters = pair(80)
        for held in (AHEAD, 0, AHEAD):
            play(fighters, (held, 0), 2)
        self.assertEqual((one.m_state, one.m_ki), (18, one.m_most_ki - 20))
        x = one.m_position[0]
        play(fighters, (0, 0), 14)
        self.assertGreater(one.m_position[0], x + 22)
        play(fighters, (0, 0), 60)
        self.assertEqual((one.m_state, one.m_speed), (0, [0.0] * 3))
        play(fighters, (0, 0), 60)
        self.assertEqual(one.m_ki, one.m_most_ki)

    def test_a_corner_twice_does_not_dash(self):
        fighters, corner = pair(), DOWN | AHEAD
        for held in (AHEAD, 0, corner, 0, corner, corner, 0, 0):
            play(fighters, (held, 0))
            self.assertNotIn(fighters[0].m_state, (18, 19, 20, 21))
        self.assertEqual(fighters[0].m_ki, fighters[0].m_most_ki)

    def test_slow_taps_and_empty_ki_do_not_dash(self):
        one, _two = fighters = pair()
        for held, frames in ((AHEAD, 2), (0, 16), (AHEAD, 2)):
            play(fighters, (held, 0), frames)
        self.assertEqual(one.m_state, 1)
        one.m_ki, one.m_wait = 19.0, 99
        play(fighters, (JUMP | GUARD, 0))
        self.assertNotIn(one.m_state, fight.DASHES)

    def test_a_dash_to_the_side_circles_the_opponent(self):
        one, two = fighters = pair()
        play(fighters, (JUMP | GUARD | DOWN, 0))
        self.assertEqual(one.m_state, 21)
        play(fighters, (0, 0), 14)
        x, _y, z = one.distance()
        self.assertAlmostEqual(math.hypot(x, z), 40, delta=1)
        self.assertAlmostEqual(math.degrees(abs(math.atan2(z, x))), 56.25,
                               delta=1.5)

    def test_guarding_lasts_as_long_as_the_button(self):
        one, _two = fighters = pair()
        play(fighters, (GUARD | BACK, 0), 90)
        self.assertEqual((one.m_state, one.m_position[0]), (43, -20))
        play(fighters, (0, 0))
        self.assertEqual(one.m_state, fight.STAND)

    def test_hovering_until_the_ki_is_gone(self):
        one, _two = fighters = pair()
        play(fighters, (JUMP | UP, 0), 20)
        play(fighters, (GUARD, 0))
        self.assertEqual((one.m_state, one.m_stance), (0, fight.HOVERING))
        height = one.m_position[1]
        play(fighters, (0, 0), 100)
        self.assertEqual(one.m_position[1], height)
        self.assertGreater(abs(one.m_bob), 0)
        play(fighters, (0, 0), 550)
        self.assertEqual((one.m_stance, one.m_position[1]), (0, 6))

    def test_jumping_down_from_the_air(self):
        one, _two = fighters = pair()
        play(fighters, (JUMP | UP, 0), 20)
        for held in (GUARD, 0, JUMP):
            play(fighters, (held, 0))
        self.assertEqual(one.m_state, fight.DESCEND)
        play(fighters, (0, 0), 60)
        self.assertEqual((one.m_stance, one.m_position[1]), (0, 6))

    def _slots(self, fighters, *held):
        """The actions of the first fighter while it presses these."""
        seen = []
        for buttons, frames in held:
            for _frame in range(frames):
                play(fighters, (buttons, 0))
                action = fighters[0].m_slot, fighters[0].m_action.m_index
                if not seen or seen[-1] != action:
                    seen.append(action)
        return seen

    def test_every_way_to_strike(self):
        for held, slot in (
                (((LIGHT, 1),), 200), (((HEAVY, 1),), 201),
                (((AHEAD, 3), (AHEAD | LIGHT, 1)), 210),
                (((AHEAD, 3), (AHEAD | HEAVY, 1)), 211),
                (((AHEAD, 30), (AHEAD | HEAVY, 1)), 201),
                (((JUMP | GUARD, 4), (0, 2), (LIGHT, 1)), 205),
                (((JUMP | UP, 15), (0, 1), (HEAVY, 1)), 801),
                (((JUMP | UP, 15), (GUARD, 1), (0, 1), (LIGHT, 1)), 500)):
            one, _two = fighters = pair(80)
            self.assertEqual(self._slots(fighters, *held)[-1][0], slot)
            self.assertEqual(one.m_state, fight.ATTACK)
            play(fighters, (0, 0), 200)
            self.assertIn(one.m_state, (0, 52))

    def test_a_blow_moves_by_its_motion(self):
        one, _two = fighters = pair(80)
        one.m_moves.m_ways = c_ways(c_trails(), {})
        play(fighters, (LIGHT, 0))
        play(fighters, (0, 0), 40)
        # The search for the floor takes a little off (0x2FFE90).
        self.assertAlmostEqual(
            one.m_position[0], -40 + 2 * one.m_moves.m_size, delta=0.05)

    def test_strings_of_goku(self):
        one = fight.c_fighter(fight.c_moves(1, c_lengths()), (-40, 0, 0))
        fighters = [one, pair(80)[1]]
        one.m_other, fighters[1].m_other = fighters[1], one
        first = (LIGHT, 1), (0, 8)
        for after, slots in (
                (((HEAVY, 1), (0, 8), (HEAVY, 1), (0, 12)),
                 [(200, 0), (215, 0), (215, 1)]),
                (((LIGHT, 1), (0, 10), (HEAVY, 1), (0, 9)),
                 [(200, 0), (216, 0), (216, 4)]),
                (((LIGHT, 1), (0, 8), (UP, 1), (HEAVY, 1), (0, 6), (HEAVY, 1),
                  (0, 20)), [(200, 0), (216, 0), (216, 1), (216, 3)])):
            self.assertEqual(self._slots(fighters, *first, *after), slots)
            play(fighters, (0, 0), 120)
            self.assertEqual(one.m_state, fight.STAND)

    def test_the_camera_stands_at_the_side(self):
        fighters = pair()
        camera = c_fight_camera(fighters)
        eye, target, roll, view = camera.camera()
        self.assertEqual((roll, view), (0, 30))
        self.assertAlmostEqual(target[0], 0)
        self.assertGreater(eye[2], 50)
        self.assertIs(camera.m_left, fighters[0])
        near = camera.m_distance
        fighters[0].m_position[0] -= 40
        for _ in range(200):
            camera.step()
        self.assertGreater(camera.m_distance, near + 25)
        self.assertEqual([one.m_mirrored for one in fighters], [False, True])

    def test_the_camera_goes_around_late(self):
        fighters = pair()
        camera = c_fight_camera(fighters)
        for degrees, moved in ((20, False), (45, True)):
            angle = math.radians(degrees)
            for fighter, way in zip(fighters, (-20, 20)):
                fighter.m_position[0] = way * math.cos(angle)
                fighter.m_position[2] = way * math.sin(angle)
            for _ in range(200):
                camera.step()
            self.assertEqual(abs(camera.m_yaw) > 0.01, moved)
        self.assertAlmostEqual(abs(camera.m_yaw), math.radians(15), 3)

    @unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
    def test_the_numbers_are_those_of_the_game(self):
        from arika.motion.actions import common_tables
        from fighter_oracle import read_numbers
        elf = Path(ELF).read_bytes()
        for number in data.FIGHTERS:
            moves = fight.c_moves(number, c_lengths())
            body, jumps, fall, others = read_numbers(elf, number)
            for one, two in zip(others, (
                    rules.DASH_SPEED, rules.BACK_DASH_SPEED, rules.FALL_SPEED,
                    rules.HOVER_FASTER, moves.m_bars)):
                self.assertAlmostEqual(one, two, 5)
            for one, two in zip(
                    (moves.m_size, moves.m_thick, moves.m_tall, moves.m_wide,
                     moves.m_height, *moves.m_speeds, moves.m_fall,
                     *sum(moves.m_jumps, ())),
                    (*body, fall, *sum(jumps, ()))):
                self.assertAlmostEqual(one, two, 5)
        table = {action['slot']: action['records']
                 for action in common_tables(elf)['actions']}
        for slot, records in data.ACTIONS.items():
            self.assertEqual(list(records), [tuple(record[key] for key in (
                'motion_id', 'variant', 'start_frame', 'end_frame', 'flags'))
                for record in table[slot]])

    @unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
    def test_beside_the_original_code(self):
        from fighter_oracle import compare
        from test_specials import c_long
        elf = Path(ELF).read_bytes()
        seen = set()
        for seed, options in enumerate((
                dict(numbers=(1, 26)), dict(positions=((-2, 0, 0), (2, 0, 1))),
                dict(wall=fence, numbers=(3, 9)),
                dict(floor=high_floor, positions=((-20, 0, 0), (20, 50, 0))),
                dict(floor=lambda start, end: None if abs(end[0]) > 20
                     else flat_floor(start, end)))):
            seen |= compare(elf, seed=seed + 10, frames=250,
                            lengths=c_long(), **options)
        self.assertLessEqual({*range(9), 18, 19, 35, 43, 55}, seen)

    @unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
    def test_empty_ki_beside_the_original_code(self):
        from fighter_oracle import compare

        def script(index, frame):
            if index:
                return 0
            return {0: JUMP | UP, 22: GUARD}.get(
                frame, UP if 40 < frame < 80 else BACK if frame > 560 else 0)
        seen = compare(Path(ELF).read_bytes(), script=script, frames=660,
                       lengths=c_lengths())
        self.assertLessEqual({3, 35, 73, 74}, seen)

    @unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
    def test_blows_beside_the_original_code(self):
        from fighter_oracle import compare
        strings = ((HEAVY, 0, HEAVY), (LIGHT, UP, UP | HEAVY, 0, HEAVY),
                   (LIGHT, AHEAD, AHEAD | HEAVY, 0, HEAVY), (LIGHT, 0, HEAVY))
        held = [0, 0, 0]
        for string in strings:
            for button in (LIGHT, 0, 0, *string):
                held += [button] * 4
            held += [0] * 75
        for number in (1, 30):
            seen = compare(
                Path(ELF).read_bytes(), (number, 2), frames=len(held),
                lengths=c_lengths(), trails=c_trails(),
                script=lambda index, frame: 0 if index else held[frame])
            self.assertIn(fight.ATTACK, seen)

    @unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
    def test_blows_have_the_numbers_of_the_game(self):
        from fighter_oracle import read_attacks
        elf = Path(ELF).read_bytes()
        for number in data.FIGHTERS:
            own = data.OWN_ACTIONS.get(number, {})
            actions = {slot: records for slot, records in {
                **data.ACTIONS, **own}.items() if 200 <= slot < 230 or (
                    500 <= slot < 530) or slot in (800, 801)}
            ends, read = read_attacks(elf, number, {
                slot: len(records) for slot, records in actions.items()})
            self.assertEqual(tuple(ends), data.ATTACK_ENDS[number])
            for slot, records in actions.items():
                for one, two in zip(records, read[slot]):
                    self.assertEqual(one[:5], two[:5])
                    self.assertAlmostEqual((*one, 1.0)[5], two[5], 4)


if __name__ == '__main__':
    unittest.main()
