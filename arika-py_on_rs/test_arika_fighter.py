"""Standing, walking, jumping and the camera, also beside the original code."""
import math
import os
from pathlib import Path
import unittest

import arika_fighter as fight
import arika_native_fight_data as data
from arika_fight_camera import c_fight_camera
from arika_fighter import (
    AHEAD, BACK, DOWN, GUARD, JUMP, UP, c_fighter, flat_floor)

ELF = os.environ.get('SDBZ_EU_BETA_ELF')


class c_lengths(dict):
    """Made-up lengths of the motions, alike in all tests."""

    FRAMES = {101: 130, 102: 40, 103: 42, 141: 30, 401: 100, 404: 44, 441: 30}

    def __contains__(self, key):
        return True

    def __getitem__(self, key):
        return self.FRAMES.get(key[0], {0: 59, 1: 12, 2: 14, 3: 20}[key[1]])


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
        fight.step_match(fighters, buttons)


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
        x, _y, z = one._distance()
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
        self.assertEqual(one.m_position[1], fight.LOWEST)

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
        x, _y, z = one._distance()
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
        from arika_actions import common_tables
        from fighter_oracle import read_numbers
        elf = Path(ELF).read_bytes()
        for number in data.FIGHTERS:
            moves = fight.c_moves(number, c_lengths())
            body, jumps, fall, others = read_numbers(elf, number)
            for one, two in zip(others, (
                    data.DASH_SPEED, data.BACK_DASH_SPEED, data.FALL_SPEED,
                    data.HOVER_FASTER, moves.m_bars)):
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
        elf = Path(ELF).read_bytes()
        seen = set()
        for seed, options in enumerate((
                dict(numbers=(1, 26)), dict(positions=((-2, 0, 0), (2, 0, 1))),
                dict(wall=fence, numbers=(3, 9)),
                dict(floor=high_floor, positions=((-20, 0, 0), (20, 50, 0))),
                dict(floor=lambda start, end: None if abs(end[0]) > 20
                     else flat_floor(start, end)))):
            seen |= compare(elf, seed=seed + 4, frames=250,
                            lengths=c_lengths(), **options)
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


if __name__ == '__main__':
    unittest.main()
