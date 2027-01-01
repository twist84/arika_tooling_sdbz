"""Special moves and their commands, alone and beside a supplied ELF."""
import math
import os
from pathlib import Path
import random
import struct
import unittest

import numpy as np

from arika.fight import native_special_data as data
from arika.rules import c_command, c_pad, has_special
from arika.fight.blasts import c_blasts
from arika.fight.fight_flashes import c_flashes
from arika.fight.fighter import (
    AHEAD, BACK, DOWN, GUARD, HEAVY, HOVERING, JUMP, LIGHT, SPECIAL, UP,
    c_fighter, c_moves, flat_floor, step_match)
from arika.fight.fighter_specials import (
    BEAMS, GREAT, STRONGER, c_specials)
from arika.fight.skills import c_skills
from arika.fight.speech import ANGRY, HURTS, RESTS
from test_hits import a_hit, c_blows, c_lengths, near

CIRCLE = 3                              # a kind of commands
ELF = os.environ.get('SDBZ_EU_BETA_ELF')
WAVES, GOLD = [DOWN, DOWN | AHEAD, AHEAD], [
    0, AHEAD, BACK, BACK | DOWN, DOWN, DOWN | AHEAD, AHEAD]
RISES, RUSHES = [AHEAD, DOWN, DOWN | AHEAD], [DOWN, DOWN | BACK, BACK]
BOTH, ALL_THREE = LIGHT | HEAVY, LIGHT | HEAVY | GUARD


# Motions that fire something.
SHOOT = {number + part for part in (0, 300) for number in (
    240, 270, 341, 244, 245, 276, 332, 340, 351, 250, 282, 291, 342, 344,
    346, 253, 254, 343, 268, 269, 348, 255, 248, 251, 304, 330, 272,
    273, 277, 279, 352, 353, 354, 259, 260, 355,
    288, 289, 290, 292, 356, 357)}


class c_long(c_lengths):
    FRAMES = {**c_lengths.FRAMES, 241: 70, 242: 75, 542: 75, 243: 100,
              543: 100, 736: 20, 240: 340, 540: 340, 270: 340, 570: 340,
              341: 330, 641: 330, 371: 80, 671: 80, 246: 150, 546: 150,
              257: 60, 557: 60, 280: 80, 580: 80,
              **dict.fromkeys((244, 544, 245, 545, 276, 576, 332, 632), 100),
              **dict.fromkeys((250, 550, 282, 582, 291, 591, 346, 646), 100),
              **dict.fromkeys((253, 553, 254, 554, 343, 643), 110),
              **dict.fromkeys((252, 552), 60), 268: 60, 568: 60,
              **dict.fromkeys((269, 569, 255, 555, 308, 608), 45),
              **dict.fromkeys((345, 645, 348, 648), 70),
              **dict.fromkeys((247, 547, 328, 628), 65),
              **dict.fromkeys((248, 548, 272, 572), 40),
              **dict.fromkeys((251, 551, 304, 604, 330, 630), 55),
              **dict.fromkeys((273, 573, 274, 574, 278, 578), 60),
              **dict.fromkeys((277, 577), 80), 319: 17, 619: 17,
              **dict.fromkeys((305, 605, 380, 680), 90),
              **dict.fromkeys((387, 687), 160),
              **dict.fromkeys((320, 620), 45),
              **dict.fromkeys((349, 649), 50),
              **dict.fromkeys((279, 579, 352, 652, 353, 653), 60),
              **dict.fromkeys((283, 583, 284, 584, 286, 586), 45),
              **dict.fromkeys((354, 654), 120),
              **dict.fromkeys((281, 581, 285, 585, 331, 631), 74),
              **dict.fromkeys((258, 558), 125), 355: 110, 655: 110,
              **dict.fromkeys((259, 559, 260, 560), 55),
              **dict.fromkeys((287, 587, 321, 621), 57),
              **dict.fromkeys((288, 588, 290, 590), 24),
              **dict.fromkeys((289, 589, 292, 592, 293, 593), 57),
              **dict.fromkeys((294, 594), 41), 295: 65, 595: 65,
              **dict.fromkeys((356, 656, 357, 657), 61),
              **dict.fromkeys((342, 642, 344, 644), 200),
              **dict.fromkeys((340, 640, 351, 651), 150)}


class c_shot_hits(dict):
    """Five hits for a motion that fires a beam, else one of a blow."""

    def __contains__(self, key):
        return True

    def get(self, key, default=()):
        return self[key]

    def __missing__(self, key):
        hits = self[key] = [a_hit(first=5, last=30)]
        if key[0] in SHOOT:
            hits[:] = [a_hit(first=0, last=255, kind=0, damage=damage,
                             launch=index, push=index, flags=0x800083)
                       for index, damage in enumerate((0, 8, 5, 9, 6))]
            for hit in hits:
                hit.m_spheres = []
        return hits


class c_parry_hits(c_shot_hits):
    """Those of a parry, and blows for all the rest."""

    def __missing__(self, key):
        waits = key[0] % 300 in (247, 28) and key[1] in (0, 2)
        self[key] = [a_hit(first=2, last=38, kind=3, damage=0, flags=0x402)
                     if waits else a_hit(first=5, last=30)]
        return self[key]


class c_reach_hits(c_shot_hits):
    """A long arm that takes somebody, and what its throws do."""

    def __missing__(self, key):
        slot, part = key
        if slot not in (252, 552):
            return super().__missing__(key)
        hits = self[key] = [a_hit(first=0, last=60, flags=0x103)] if (
            part == 1) else [a_hit(first=1, last=3, damage=10 + index)
                             for index in range(3)] if part in (7, 9) else []
        return hits


# When the hands of 18 and 16 take somebody, and what their throws do.
GRIPS = {(281, 0): ((11, 25, 0),), (281, 2): ((0, 0, 23), (0, 0, 11)),
         (285, 0): ((14, 17, 0),), (285, 23): ((14, 17, 0),),
         (285, 4): ((1, 2, 15), (2, 3, 5), (3, 4, 5)),
         (285, 10): ((1, 2, 16), (2, 3, 5)), (285, 18): ((1, 1, 19),),
         (331, 0): ((11, 25, 0),), (331, 2): ((0, 0, 23), (0, 0, 11)),
         (305, 1): ((7, 40, 0),), (305, 6): ((1, 2, 20),),
         (320, 0): ((8, 30, 0),), (320, 1): ((8, 30, 0),),
         (320, 3): ((1, 2, 8),), (320, 7): ((1, 2, 10), (2, 3, 16)),
         (387, 0): ((8, 30, 0),), (387, 1): ((0, 2, 20),),
         (380, 0): ((8, 30, 0),), (380, 3): ((0, 9, 15),) * 4,
         (374, 5): ((1, 2, 15),),
         (374, 7): ((1, 2, 15),), (374, 9): ((1, 2, 10), (2, 3, 10)),
         (374, 14): ((6, 11, 1), (14, 18, 1)), **{
             (374, part): ((5, 9, 1),) for part in (11, 12, 13, 15, 16)}}


class c_grip_hits(c_shot_hits):
    """Hands that take somebody, and what the throws do."""

    def __missing__(self, key):
        slot, part = key
        slot -= 300 * (slot > 500)
        if (slot, part) == (374, 1):                # a blow, and then hands
            self[key] = [a_hit(first=0, last=7, kind=4, damage=8,
                               flags=0x10010011)]
            return self[key]
        if slot not in (281, 285, 305, 320, 331, 374, 380, 387):
            return super().__missing__(key)
        self[key] = [a_hit(first=first, last=last, damage=damage, flags=(
            0x30000103 if damage else 0x103)) for first, last, damage in (
                GRIPS.get((slot, part), ()))]
        return self[key]


def shots(fighters):
    """What flies, with bodies like balls and hands in the middle."""
    def ball(fighter, *_):
        return [(np.array(fighter.m_position, float), 4.0)]

    def place(fighter, _bone, offset):
        x, y, z = offset
        sine, cosine = np.sin(fighter.m_angle), np.cos(fighter.m_angle)
        return [a + b for a, b in zip(fighter.m_last, (
            x * cosine + z * sine, y, z * cosine - x * sine))]

    def strike(start, end, radius):
        stop = end[1] < start[1] and flat_floor(
            start, (end[0], end[1] - radius, end[2]))
        return [(None, stop[0] if len(stop) == 2 else stop)] if stop else []
    return c_blasts(fighters, place, ball, ball, strike)


def flipped(buttons, sideways, upside=False):
    if sideways and buttons & 0xC:
        buttons ^= 0xC
    if sideways and upside and buttons & 3:
        buttons ^= 3
    return buttons


def commands():
    """All that are in the data, each once."""
    return sorted({row for moves in data.SPECIALS.values()
                   for _kind, rows in moves for row in rows})


def enter(ways, button, each=2, after=0):
    """The buttons of a command, frame by frame."""
    return [way for way in ways for _frame in range(each)] + [
        (ways[-1] if ways else 0) | button] * 2 + [0] * after


def pair(numbers=(1, 2), apart=30.0):
    hits = c_blows(lambda: a_hit(first=5, last=30))
    one, two = fighters = [c_fighter(c_moves(
        number, c_long(), hits=hits), (place, 0.0, 0.0), flat_floor)
        for number, place in zip(numbers, (-apart / 2, apart / 2))]
    one.m_other, two.m_other = two, one
    for fighter in fighters:
        fighter.face()
    return fighters


def play(fighters, buttons, others=()):
    seen = []
    for frame, held in enumerate(buttons):
        step_match(fighters, (
            held, others[frame] if frame < len(others) else 0), None, near)
        if not seen or seen[-1] != fighters[0].m_state:
            seen.append(fighters[0].m_state)
    return seen


class c_command_tests(unittest.TestCase):
    def run_through(self, row, buttons):
        command, pad = c_command(row), c_pad()
        done = []
        for held in buttons:
            pad.step(held, held, held, held, held)
            done.append(command.step(pad))
        return done

    def test_directions_and_a_button_in_time(self):
        row = 0, 0, 2, 10, 8, 320
        self.assertTrue(any(self.run_through(row, enter((2, 10, 8), LIGHT))))
        self.assertFalse(any(self.run_through(row, enter((2, 8), LIGHT))))
        self.assertFalse(any(self.run_through(
            row, enter((2, 10, 8), LIGHT, each=12))))
        self.assertFalse(any(self.run_through(row, enter((2, 10, 8), 0))))

    def test_a_circle_goes_either_way_from_anywhere(self):
        row = next(row for row in commands() if row[0] == CIRCLE)
        ways = 1, 8, 2, 4
        for start in range(4):
            for way in (1, -1):
                buttons = [0] + [ways[start + way * step & 3]
                                 for step in range(len(row) - 3)]
                self.assertTrue(any(self.run_through(
                    row, buttons + [buttons[-1] | LIGHT])), (start, way))


class c_special_tests(unittest.TestCase):
    def test_a_command_begins_the_move_and_it_ends(self):
        for ways in (RISES, RUSHES):
            for button in (LIGHT, HEAVY):
                fighters = pair()
                seen = play(fighters, enter(ways, button, after=160))
                self.assertIn(SPECIAL, seen)
                self.assertEqual(seen[-1], 0)

    def test_health_for_the_super_gauge(self):
        one, _two = fighters = pair()
        health = one.m_health
        play(fighters, [ALL_THREE] * 2 + [0] * 90)
        self.assertEqual((one.m_health, one.m_super), (health - 40, 64))
        one.m_health = 1
        self.assertNotIn(SPECIAL, play(fighters, [0] * 20 + [ALL_THREE] * 2))

    def test_the_glow_lasts_as_long_as_the_move(self):
        one, _two = fighters = pair()
        play(fighters, [ALL_THREE] * 2)
        self.assertEqual(one.m_glow[0], 'eff/e01/e01243')
        flashes = c_flashes({})
        flashes.step(fighters)
        self.assertEqual(flashes.m_glows[0][2], 'eff/e01/e01243z')
        play(fighters, [0] * 90)
        flashes.step(fighters)
        self.assertEqual((one.m_glow, flashes.m_glows), (None, {}))

    def test_a_blow_goes_on_into_it_only_when_it_hit(self):
        for apart, wanted in ((16.0, True), (90.0, False)):
            fighters = pair(apart=apart)
            seen = play(fighters, [LIGHT] + [0] * 7 + enter(
                RISES, HEAVY, after=10))
            self.assertEqual(SPECIAL in seen, wanted)

    def test_from_the_air_one_hovers(self):
        one, _two = fighters = pair()
        play(fighters, [JUMP] * 3 + [0] * 12 + enter(RUSHES, LIGHT, after=2))
        self.assertEqual((one.m_state, one.m_stance), (SPECIAL, HOVERING))

    def test_every_name_is_given_once(self):
        """A second one of the same name would take the place of the first."""
        import ast
        from arika.fight import fighter_specials as arika_fighter_specials
        from arika.fight import shots as arika_shots
        for module in (arika_fighter_specials, arika_shots):
            names = []
            with open(module.__file__, encoding='utf-8') as file:
                for part in ast.parse(file.read()).body:
                    if isinstance(part, ast.Assign):
                        names += [name.id for goal in part.targets
                                  for name in ast.walk(goal)
                                  if isinstance(name, ast.Name)]
                    elif isinstance(part, (ast.FunctionDef, ast.ClassDef)):
                        names.append(part.name)
                    elif isinstance(part, (ast.Import, ast.ImportFrom)):
                        names += [one.asname or one.name for one in part.names]
            self.assertEqual(sorted(names), sorted(set(names)))

    def test_moves_without_a_script_never_begin(self):
        for number, rows in data.SPECIALS.items():
            for kind, _commands in c_specials(number).m_moves:
                self.assertTrue(has_special(kind), kind)
            self.assertTrue(rows)

    def test_every_move_of_everybody_plays(self):
        """Also those of cards, with a button held and then let go."""
        played = set()
        for number in data.SPECIALS:
            skills = c_skills(shared=0xFFFFFFFF if number in (1, 12) else 0,
                              own=0xFFFFFFFF)
            kinds = c_fighter(c_moves(number, c_long()),
                              skills=skills).m_specials.m_moves
            for place, (kind, _commands) in enumerate(kinds):
                fighters = pair((number, 4 if number == 1 else 1))
                one = fighters[0] = c_fighter(c_moves(
                    number, c_long(), hits=c_shot_hits()), (-15.0, 0.0, 0.0),
                    skills=skills)
                one.m_other, fighters[1].m_other = fighters[1], one
                one.begin()
                one.m_super, blasts = 240, shots(fighters)
                specials = one.m_specials
                specials.m_used = specials.m_moves[place][1][0]
                specials.m_place = place
                one.enter(SPECIAL, place)
                for frame in range(300):
                    step_match(fighters, (LIGHT if frame < 30 else 0, 0),
                               None, near, None, blasts)
                    if frame > 40 and one.m_state != SPECIAL:
                        break
                played.add(kind)
        self.assertGreater(len(played), 100)

    def test_rays_turn_along_with_who_fires_them(self):
        fighters = pair((2, 1), 60.0)
        one, blasts, turned = fighters[0], shots(fighters), 0
        for fighter in fighters:
            fighter.m_moves.m_hits = c_shot_hits()
        one.m_super = 240
        place = next(place for place, (kind, _commands) in enumerate(
            one.m_specials.m_moves) if kind == 103)
        one.m_specials.m_used = one.m_specials.m_moves[place][1][0]
        one.enter(SPECIAL, place)
        for _frame in range(400):
            step_match(fighters, (UP, 0), None, near, None, blasts)
            if one.m_state == SPECIAL:
                for ray in blasts.m_beams:
                    self.assertEqual(ray.m_yaw, one.m_angle)
                    turned += ray.m_age > 5
                    leaves = ray
        self.assertGreater(turned, 20)
        self.assertFalse(leaves.m_guided)           # not by another move

    def _fire(self, held, steer=0, number=1):
        fighters = pair((number, 2), 50.0)
        blasts, longest, bends = shots(fighters), 0, set()
        for fighter in fighters:
            fighter.m_moves.m_hits = c_shot_hits()
        health = fighters[1].m_health
        for buttons in enter(WAVES, LIGHT) + [LIGHT] * held + [0] * 30 + (
                [steer] * 60) + [0] * 90:
            step_match(fighters, (buttons, 0), None, near, None, blasts)
            for beam in blasts.m_beams:
                longest = max(longest, len(beam.m_points))
                bends.add(round(beam.m_bend, 3))
        self.assertEqual((blasts.m_beams, fighters[0].m_state), ([], 0))
        return longest, bends, health - fighters[1].m_health

    def test_holding_makes_the_beam_longer_and_it_hurts_more(self):
        for number in (1, 4):
            short, _bends, little = self._fire(0, number=number)
            long, _bends, much = self._fire(120, number=number)
            self.assertLess(short, long)
            self.assertLess(0, little)
            self.assertLess(little, much)

    def _shoots(self, number, kind, held=0, apart=40.0):
        """The health it costs, and how many shots there were."""
        fighters = pair((number, 1), apart)
        blasts, seen = shots(fighters), set()
        for fighter in fighters:
            fighter.m_moves.m_hits = c_shot_hits()
        fighters[0].m_super = 240
        row = dict(data.SPECIALS[number])[kind][0]
        health = fighters[1].m_health
        for buttons in enter([way & ~0x20 for way in row[2:-1]], LIGHT) + (
                [LIGHT] * held) + [0] * 260:
            step_match(fighters, (buttons, 0), None, near, None, blasts)
            seen |= {id(shot) for shot in blasts.m_beams}
        self.assertEqual((blasts.m_beams, fighters[0].m_state), ([], 0))
        return health - fighters[1].m_health, len(seen)

    def test_shots_fly_hurt_and_are_gone(self):
        for number, kind, count in (
                (2, 7, 1), (2, 8, 5), (2, 103, 11), (5, 107, 10), (9, 13, 1),
                (3, 106, 1), (10, 109, 1), (22, 39, 1), (23, 45, 1),
                (29, 54, 2), (4, 31, 1), (4, 32, 3), (4, 111, 10),
                (5, 18, 1), (27, 18, 1), (9, 14, 5), (9, 67, 3),
                (11, 93, 1), (12, 36, 1), (22, 40, 4), (24, 42, 1),
                (25, 42, 1), (24, 115, 3), (25, 115, 3),
                (10, 22, 1), (26, 51, 1), (26, 52, 5), (30, 55, 1)):
            hurt, seen = self._shoots(
                number, kind, apart=25.0 if kind == 32 else 40.0)
            self.assertGreater(hurt, 0, (number, kind))
            self.assertGreaterEqual(seen, min(2, count), (number, kind))
        for number, kind in ((23, 116), (28, 118), (30, 120)):
            self.assertGreater(self._shoots(number, kind, apart=15.0)[0], 0)
        self.assertEqual(self._shoots(3, 16)[0], 0)         # too far
        self.assertGreater(self._shoots(3, 16, apart=20.0)[0], 0)

    def test_his_fist_is_off_while_it_flies(self):
        fighters = pair((23, 1), 40.0)
        blasts, off, faces = shots(fighters), [], ([], [])
        fighters[0].m_moves.m_hits = c_shot_hits()
        row = dict(data.SPECIALS[23])[45][0]
        script = enter([way & ~0x20 for way in row[2:-1]], LIGHT)
        for buttons in script + [0] * 150:
            step_match(fighters, (buttons, 0), None, lambda *_: False, None,
                       blasts)
            if fighters[0].m_hands_off:
                off.append(fighters[0].m_action.frame)
                self.assertEqual(fighters[0].m_hands_off, {'R'})
            for shot in blasts.m_beams:
                self.assertEqual(shot.m_carries[0], 'MeshRWeapon')
            for fighter, seen in zip(fighters, faces):
                seen += [face for face, *_times in fighter.m_makes]
                fighter.m_makes = []
        self.assertEqual((min(off), max(off)), (18, 45))
        self.assertEqual(faces[0].count(ANGRY), 1)
        self.assertEqual(faces[0][-1], RESTS)
        self.assertIn(HURTS, faces[1])
        self.assertEqual(faces[1][-1], RESTS)

    def test_a_blow_stops_a_shot(self):
        for number, kind in ((1, 3), (2, 7)):
            fighters = pair((number, 1), 60.0)
            blasts, stopped = shots(fighters), False
            fighters[0].m_moves.m_hits = c_shot_hits()
            fighters[1].m_moves.m_hits = c_blows(
                lambda: a_hit(first=0, last=200, flags=0x2010083))
            row = dict(data.SPECIALS[number])[kind][0]
            script = enter([way & ~0x20 for way in row[2:-1]], LIGHT)
            for frame, buttons in enumerate(script + [0] * 150):
                other = LIGHT if frame % 12 < 2 else 0
                step_match(fighters, (buttons, other), None,
                           lambda *_: False, None, blasts)
                stopped = stopped or fighters[1].m_caught
            self.assertTrue(stopped)

    def test_a_long_arm_takes_the_opponent(self):
        for held in (0, BACK):
            fighters = pair((3, 1), 20.0)
            for fighter in fighters:
                fighter.m_moves.m_hits = c_reach_hits()
            blasts, states = shots(fighters), set()
            row = dict(data.SPECIALS[3])[15][0]
            for buttons in enter([way & ~0x20 for way in row[2:-1]], LIGHT) + (
                    [held] * 120) + [0] * 300:
                step_match(fighters, (buttons, 0), None, near, None, blasts)
                states.add(fighters[1].m_state)
            self.assertLessEqual({51, 36}, states)
            self.assertEqual([one.m_state for one in fighters], [0, 0])

    def test_the_grabs_of_two_androids(self):
        for number, kind, ways in ((25, 44, None), (28, 94, None), (
                23, 48, (1, 8, 2, 4, 1))):
            fighters = pair((number, 1), 8.0)
            for fighter in fighters:
                fighter.m_moves.m_hits = c_grip_hits()
            row = dict(data.SPECIALS[number])[kind][0]
            begins = enter(ways or [way & ~0x20 for way in row[2:-1]], LIGHT)
            lost = []
            for _again in range(3 if kind == 48 else 1):
                health, states = fighters[1].m_health, set()
                for buttons in begins + [0] * 600:  # 18 has ki till then
                    step_match(fighters, (buttons, 0), None,
                               lambda *_: True, None, None)
                    states.add(fighters[1].m_state)
                self.assertLessEqual({51, 36}, states)
                self.assertEqual([one.m_state for one in fighters], [0, 0])
                self.assertFalse(fighters[1].m_unwalled)
                lost.append(health - fighters[1].m_health)
            self.assertGreater(lost[0], 0)
            self.assertEqual(lost, sorted(set(lost)))   # more each time

    def test_with_his_other_sword_he_is_slow(self):
        """Move 58 changes it, and the next time back again."""
        fighters, ways = pair((27, 1), 90.0), []
        for _again in range(3):
            for buttons in enter((0, 1, 2), LIGHT) + [0] * 60:
                step_match(fighters, (buttons, 0), None, near, None, None)
            start = fighters[0].m_position[0]
            for buttons in [AHEAD] * 20 + [0] * 5:
                step_match(fighters, (buttons, 0), None, near, None, None)
            ways.append((fighters[0].m_sword.m_blade,
                         fighters[0].m_position[0] - start))
        self.assertEqual([blade for blade, _way in ways], [
            'MeshWeaponA', 'MeshWeaponB', 'MeshWeaponA'])
        self.assertAlmostEqual(ways[0][1], 0.7 * ways[1][1], 1)

    def test_a_ball_is_larger_the_longer_it_is_held(self):
        sizes = []
        for held in (0, 40):
            fighters, size = pair((26, 1), 60.0), 0.0
            blasts = shots(fighters)
            for fighter in fighters:
                fighter.m_moves.m_hits = c_shot_hits()
            for buttons in enter((2, 10, 8), LIGHT) + [LIGHT] * held + (
                    [0] * 80):
                step_match(fighters, (buttons, 0), None, near, None, blasts)
                size = max([size, *(shot.m_size[0]
                                    for shot in blasts.m_beams)])
            sizes.append(size)
        self.assertLess(sizes[0], 2.5)
        self.assertGreater(sizes[1], 3.0)

    def test_every_name_is_there(self):
        """Also those of moves that only run with the files of the game."""
        import builtins
        import dis
        from arika.fight import fighter as arika_fighter
        from arika.fight import fighter_specials as arika_fighter_specials
        from arika.fight import shots as arika_shots

        def inside(code):
            yield code
            for one in code.co_consts:
                if hasattr(one, 'co_code'):
                    yield from inside(one)
        for module in arika_fighter, arika_fighter_specials, arika_shots:
            with open(module.__file__, encoding='utf-8') as file:
                whole = compile(file.read(), module.__name__, 'exec')
            missing = {
                step.argval for code in inside(whole)
                for step in dis.get_instructions(code)
                if step.opname == 'LOAD_GLOBAL' and not (
                    hasattr(module, step.argval) or hasattr(
                        builtins, step.argval))}
            self.assertEqual(missing, set(), module.__name__)

    def test_the_effects_have_their_files(self):
        """Nothing may ask for one that `needed` does not load."""
        import re
        from folders import ROOT
        from arika.fight.shots import FLARES, TAUGHT_FLARES
        known = {flare for flares in FLARES.values() for flare in flares}
        known |= set(TAUGHT_FLARES.values())
        for name in ('arika/fight/fighter_specials.py',
                     'arika/fight/shots.py'):
            text = (ROOT / name).read_text(encoding='utf-8')
            for flare in re.findall(r"'(eff/e(?!0[01]/)[^']+)'", text):
                self.assertIn(flare, known | {'eff/e09/e09249'})

    def test_the_staff_grows_while_held(self):
        for held, long in ((0, 1.1), (60, 4.0)):
            (one, two), longest = pair((10, 1), 40.0), 0.0
            for buttons in enter((2, 10, 8), LIGHT) + [LIGHT] * held + (
                    [0] * 200):
                step_match([one, two], (buttons, 0), None, near, None, None)
                longest = max(longest, one.m_staff or 0.0)
            self.assertEqual(longest > 3.0, long > 3.0)
            self.assertIsNone(one.m_staff)          # on her back again

    def test_a_barrier_needs_the_whole_gauge(self):
        for gauge in (239, 240):
            fighters = pair((24, 1), 40.0)
            blasts, seen = shots(fighters), set()
            fighters[0].m_super = gauge
            for buttons in enter((1, 8, 2, 4, 1), BOTH) + [0] * 200:
                step_match(fighters, (buttons, 0), None, near, None, blasts)
                seen |= {id(shot) for shot in blasts.m_beams}
            self.assertEqual(bool(seen), gauge == 240)

    def test_a_tail_takes_hold_and_drinks_ki(self):
        fighters, tails, held = pair((22, 1), 20.0), set(), 0
        for fighter in fighters:
            fighter.m_moves.m_hits = c_shot_hits()
        row = dict(data.SPECIALS[22])[41][0]
        ki = fighters[1].m_ki
        for buttons in enter([way & ~0x20 for way in row[2:-1]], LIGHT) + (
                [0] * 400):
            step_match(fighters, (buttons, 0), None, near, None, None)
            held += fighters[1].m_state == 51
            tails.add(fighters[0].m_tail and round(fighters[0].m_tail[0]))
            ki = min(ki, fighters[1].m_ki)
        self.assertGreater(held, 60)
        self.assertLess(ki, 1)
        self.assertIn(2, tails)                     # it was hit early
        self.assertEqual([one.m_state for one in fighters], [0, 0])
        self.assertIsNone(fighters[0].m_tail)

    def test_the_death_ball_grows_while_it_is_held(self):
        from arika.fight.native_shot_data import RECORDS
        from arika.fight.shots import c_grows
        owner, other = pair((9, 1), 60.0)
        ball = c_grows(owner, RECORDS[0x4B0220], [None] * 6, 14, (0, 0, 0), 2,
                       RECORDS[0x4B0268], False)
        ball.start((0.0, 30.0, 0.0))
        for _frame in range(40):
            ball.step()
        wide = ball.m_data.m_radius
        self.assertAlmostEqual(wide, 2 * (4 + 40 * 0.3) / 4)
        ball.throw()
        for _frame in range(10):
            ball.step()
        self.assertEqual((ball.m_data.m_radius, ball.m_level), (wide, 3))
        ball.meet(body=True)
        self.assertEqual(ball.m_level, 4)

    def test_up_and_down_bend_the_beam(self):
        self.assertEqual(self._fire(20)[1], {0.0})
        self.assertGreater(min(self._fire(20, DOWN)[1]), -0.001)
        self.assertLess(min(self._fire(20, 1)[1]), -0.02)

    def test_a_super_saiyan_until_the_round_is_over(self):
        one, _two = fighters = pair()
        one.m_super = 79
        self.assertFalse(c_specials._ready(one, 134))
        one.m_super = 100
        self.assertIn(SPECIAL, play(fighters, enter(GOLD, LIGHT, after=90)))
        self.assertTrue(one.m_super_form)
        self.assertEqual(one.m_super, 20)
        one.m_super = 240
        self.assertFalse(c_specials._ready(one, 134))

    def test_going_on_after_the_rush(self):
        for button, index in ((LIGHT, 2), (HEAVY, 3)):
            one, _two = fighters = pair(apart=60.0)
            seen = set()
            for held in enter(RUSHES, LIGHT, after=8) + [0, button] * 25:
                play(fighters, [held])
                if one.m_state == SPECIAL:
                    seen.add(one.m_action.m_index)
            self.assertIn(index, seen)


@unittest.skipUnless(ELF, 'set SDBZ_EU_BETA_ELF to compare the original')
class c_original_special_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fighter_oracle import c_native_match
        cls.m_elf = Path(ELF).read_bytes()
        moves = [c_moves(number, c_lengths()) for number in (1, 2)]
        cls.m_match = c_native_match(
            cls.m_elf, moves, ((0, 0, 0), (9, 0, 0)), flat_floor, None)

    def _half(self, address):
        return struct.unpack('<H', self.m_match.m_ee.read(address, 2))[0]

    def _command(self, address):
        kind, flags, count = (self._half(address + 2 * i) for i in range(3))
        return (kind, flags, *(self._half(address + 6 + 2 * i)
                               for i in range(count + 1)))

    def test_the_table_of_moves(self):
        from fighter_oracle import ROWS
        word = self.m_match.m_ee.word
        for number, (row, count) in ROWS.items():
            found = [(word(at + 8), word(at) - 137, tuple(
                self._command(word(at + 12 + 4 * i)) for i in range(4)
                if word(at + 12 + 4 * i)))
                for at in range(row, row + 44 * count, 44)]
            found.sort(key=lambda one: -one[0])
            self.assertEqual(tuple(one[1:] for one in found),
                             data.SPECIALS[number])

    def test_the_actions(self):
        ee, number = self.m_match.m_ee, self.m_match.m_fighters[0]
        for slot, records in data.SPECIAL_ACTIONS.items():
            place = ee.word(number.m_at + 0x800 + 4 * slot)
            if not place:
                continue                            # another one's
            for index, record in enumerate(records):
                motion, variant, speed, start, end, flags = struct.unpack(
                    '<HHfffI', ee.read(place + 20 * index, 20))
                self.assertEqual(               # one flag is not known
                    (motion, variant, start, end, flags & ~0x400000,
                     round(speed, 4)), record)

    def test_commands(self):
        ee, one = self.m_match.m_ee, self.m_match.m_fighters[0]
        flags = ee.word(one.m_at + 0x520) & ~0x20003
        chooser, completed = random.Random(5), 0
        for row in commands():
            place = ee.allocate(0x80)
            ee.write(place + 0x20, struct.pack(
                '<%dH' % (len(row) + 1), *row[:2], len(row) - 3, *row[2:]))
            ee.call(0x2D20F0, place, place + 0x20)
            ee.call(0x2D2180, place)
            command, pad, held = c_command(row), c_pad(), []
            for frame in range(220):
                if not held:
                    mirrored, away = (chooser.random() < 0.3 for _ in '12')
                    held = self._try(chooser, row, away if row[1] & 4 else (
                        mirrored))
                buttons = held.pop(0)
                ee.write_int(one.m_at + 0x520, flags | 2 * mirrored | away, 4)
                ee.call(0x1D86A0, one.m_pad, one.m_at, 0, buttons)
                theirs = ee.call(0x2D22E0, place, one.m_at) & 0xFFFF
                pad.step(buttons, *(flipped(buttons, way, upside)
                                    for upside in (False, True)
                                    for way in (mirrored, away)))
                ours = command.step(pad)
                completed += bool(ours)
                left, time = ee.read(place + 4, 2)
                self.assertEqual(
                    (theirs, time, left, ee.read(place + 0x15, 1)[0]),
                    (ours, command.m_time, command.m_left,
                     command.m_strength), (row, frame))
        self.assertGreater(completed, 100)

    @staticmethod
    def _try(chooser, row, mirrored):
        """The command or nearly, for some frames."""
        ways = [way & ~0x20 for way in row[2:-1]]
        if row[0] == CIRCLE:
            start, way = chooser.randrange(4), chooser.choice((1, -1))
            ways = [(1, 8, 2, 4)[start + way * step & 3]
                    for step in range(len(ways))]
        if ways and chooser.random() < 0.15:
            ways[chooser.randrange(len(ways))] = chooser.choice((0, 5, 8, 10))
        held = []
        for way in ways:
            held += [flipped(way, mirrored, row[1] & 8) | chooser.choice(
                (0, 0, 0, LIGHT))] * chooser.choice((1, 2, 2, 3, 9))
        last = held[-1] & 0xF if held else 0
        return held + [last | chooser.choice((
            64, 256, 512, 128, row[-1], row[-1]))] * chooser.choice(
                (1, 2)) + [0] * chooser.choice((1, 3, 14))

    def _compare(self, numbers, script, apart=15, frames=None):
        from fighter_oracle import compare
        return compare(
            self.m_elf, numbers, frames=frames or len(script),
            lengths=c_long(), positions=((-apart, 0, 0), (apart, 0, 0)),
            script=lambda index, frame: 0 if index else script[frame],
            hits=c_blows(lambda: a_hit(first=5, last=30)), meets=near)

    def _fires(self, numbers, script, apart, gauge=240):
        from fighter_oracle import compare
        return compare(
            self.m_elf, numbers, frames=len(script), lengths=c_long(),
            positions=((-apart, 0, 0), (apart, 0, 0)),
            script=lambda index, frame: 0 if index else script[frame],
            hits=c_shot_hits(), meets=near, blasts=shots, gauge=gauge)

    def test_moves_without_shots(self):
        leap = [JUMP] * 3 + [0] * 14
        for index, (number, kind, button, after) in enumerate((
                (2, 9, LIGHT, 150), (29, 9, HEAVY, 150), (9, 12, 0x200, 60),
                (11, 12, 0x200, 60), (5, 20, HEAVY, 330), (24, 43, LIGHT, 90),
                (4, 34, 0x200, 90), (23, 46, HEAVY, 150),
                (23, 46, LIGHT, 150), (24, 49, LIGHT, 150),
                (24, 49, HEAVY, 150))):
            rows = dict(data.SPECIALS[number])[kind]
            row = rows[index % len(rows)]
            for before in ([], leap):
                script = before + enter(
                    [way & ~0x20 for way in row[2:-1]], button, after=after)
                self.assertIn(SPECIAL, self._fires((number, 1), script, 15))

    def _with_presses(self, numbers, kind, button, leaps, which=0, after=170,
                      gold=False):
        """A move, and then light or heavy pressed again and again."""
        row = dict(data.SPECIALS[numbers[0]])[kind][which]
        script = [JUMP] * 3 + [0] * 14 if leaps else []
        if gold:
            script += enter(GOLD, LIGHT, after=90)
        script += enter([way & ~0x20 for way in row[2:-1]], button, after=0)
        script += [button, 0, 0, 0] * 15 + [UP] * 20 + [DOWN] * 20
        self.assertIn(SPECIAL, self._fires(
            numbers, script + [0] * (after - 100), 30))

    def test_shots_of_vegeta(self):
        for number, kind, button, leaps, more in (
                (2, 7, LIGHT, False, {}), (2, 7, HEAVY, True, {}),
                (2, 8, LIGHT, True, {'which': 1}), (2, 8, HEAVY, False, {}),
                (2, 103, LIGHT, False, {}), (2, 7, HEAVY, False, {
                    'gold': True}), (2, 103, LIGHT, False, {'gold': True})):
            self._with_presses((number, 1), kind, button, leaps, **more)

    def test_shots_of_majin_vegeta_and_cell(self):
        for number, kind, button, leaps in (
                (29, 7, HEAVY, True), (29, 95, LIGHT, False),
                (29, 103, LIGHT, True), (22, 39, LIGHT, False),
                (22, 39, HEAVY, True), (22, 114, LIGHT, False)):
            self._with_presses((number, 1), kind, button, leaps)

    def test_shots_of_the_two_gohans(self):
        for number, button, leaps, more in (
                (5, LIGHT, False, {}), (27, HEAVY, True, {}),
                (5, LIGHT, False, {'gold': True})):
            self._with_presses((number, 1), 107, button, leaps, **more)

    def test_shots_of_five_others(self):
        for index, (number, kind) in enumerate((
                (9, 13), (9, 105), (10, 109), (11, 13), (11, 105), (23, 45),
                (29, 54))):
            for button in (LIGHT, HEAVY):
                self._with_presses((number, 1), kind, button, (
                    index + (button == HEAVY)) % 2)

    def _held(self, numbers, kind, button, frames, leaps=False):
        """A move whose button is held for some frames."""
        row = dict(data.SPECIALS[numbers[0]])[kind][0]
        script = [JUMP] * 3 + [0] * 14 if leaps else []
        script += enter([way & ~0x20 for way in row[2:-1]], button, after=0)
        self.assertIn(SPECIAL, self._fires(
            numbers, script + [button] * frames + [0] * 160, 30))

    def test_shots_of_piccolo(self):
        for kind, button, frames, leaps in (
                (16, LIGHT, 0, False), (16, HEAVY, 0, True),
                (17, LIGHT, 0, True), (17, LIGHT, 120, False),
                (17, HEAVY, 40, False)):
            self._held((3, 1), kind, button, frames, leaps)

    def test_the_drill_of_piccolo(self):
        for button, frames, leaps in (
                (LIGHT, 0, False), (HEAVY, 95, True), (HEAVY, 190, False)):
            self._held((3, 1), 106, button, frames, leaps)

    def _reaches(self, number, button, held, up=False, apart=4):
        from fighter_oracle import compare
        before = [0] * 3 + [JUMP] * 3 + [0] * 14 + [GUARD] * 2 + [0] * 8 if (
            up) else [0] * 5
        row = dict(data.SPECIALS[number])[15][0]
        script = before + enter([way & ~0x20 for way in row[2:-1]], button,
                                after=0) + [held] * 150 + [0] * 150
        return compare(
            self.m_elf, (number, 1), frames=len(script), lengths=c_long(),
            positions=((-apart, 0, 0), (apart, 0, 0)),
            script=lambda index, frame: script[frame] if not index or (
                frame < len(before)) else 0,
            hits=c_reach_hits(), meets=near, blasts=shots)

    def test_the_long_arm_of_piccolo(self):
        self.assertNotIn(51, self._reaches(3, HEAVY, 0, apart=40))
        for button, held, up in ((LIGHT, 0, False), (HEAVY, BACK, False),
                                 (BOTH, 0, False), (LIGHT, 0, True)):
            self.assertIn(51, self._reaches(3, button, held, up))

    def test_the_long_arm_of_king_piccolo(self):
        for button, held, up in ((HEAVY, 0, False), (BOTH, BACK, False),
                                 (LIGHT, BACK, True)):
            self.assertIn(51, self._reaches(30, button, held, up))

    def test_parries(self):
        from fighter_oracle import compare
        for number, kind, late, up in (
                (2, 10, 0, False), (2, 10, 9, False), (29, 91, 4, False),
                (29, 91, 0, True)):
            row, leap = dict(data.SPECIALS[number])[kind][0], (
                [JUMP] * 3 + [0] * 14 if up else [])
            script = leap + enter(
                [way & ~0x20 for way in row[2:-1]], GUARD, after=0)
            other = [0] * (len(script) + late) + [LIGHT] * 2 + [0] * 160
            script += [0] * 162
            for index in (0, 1):
                fighters = (number, 1) if not index else (1, number)
                seen = compare(
                    self.m_elf, fighters, frames=len(script),
                    lengths=c_long(), positions=((-8, 0, 0), (8, 0, 0)),
                    script=lambda which, frame, index=index: (
                        [flipped(buttons, index) for buttons in script]
                        if which == index else other)[frame],
                    hits=c_parry_hits(), meets=near)
                self.assertIn(SPECIAL, seen)

    def test_shots_of_frieza(self):
        for number, kind, button, leaps in (
                (9, 14, LIGHT, False), (9, 14, HEAVY, True),
                (9, 67, HEAVY, False), (9, 67, LIGHT, True),
                (11, 93, LIGHT, False), (11, 93, HEAVY, True)):
            self._held((number, 1), kind, button, 0, leaps)

    def test_the_ride_of_frieza(self):
        rows = dict(data.SPECIALS[9])
        begins = enter([way & ~0x20 for way in rows[11][0][2:-1]], JUMP,
                       after=0)
        goes = [AHEAD] * 30 + [UP] * 20 + [LIGHT] * 2 + [DOWN | BACK] * 30 + [
            0] * 10 + [HEAVY] * 2 + [BACK] * 20
        rises = enter([way & ~0x20 for way in rows[14][0][2:-1]], LIGHT,
                      after=180)
        for before, after in (([], [0] * 700), ([], rises), (
                [JUMP] * 3 + [0] * 14, rises)):
            self.assertIn(SPECIAL, self._fires(
                (9, 1), before + begins + goes + after, 15))

    def test_the_bomb_of_the_cyborg(self):
        row = dict(data.SPECIALS[11])[35][0]
        ways = [way & ~0x20 for way in row[2:-1]]
        for button, leaps in ((LIGHT, False), (HEAVY, True)):
            self.assertIn(SPECIAL, self._fires(
                (11, 1), ([JUMP] * 3 + [0] * 14 if leaps else []) + enter(
                    ways, button, after=130) + enter(
                        ways, button, after=130), 15))

    def test_the_sword_of_trunks(self):
        for number, kind, button, frames, leaps in (
                (12, 36, LIGHT, 0, False), (12, 36, HEAVY, 0, True),
                (12, 36, BOTH, 0, False), (12, 37, HEAVY, 0, False),
                (12, 37, LIGHT, 0, True), (27, 37, HEAVY, 0, False),
                (12, 112, HEAVY, 0, False)):
            self._held((number, 1), kind, button, frames, leaps)
        self._with_presses((12, 1), 36, HEAVY, False, gold=True)

    def test_the_dash_of_trunks(self):
        for button, leaps in ((LIGHT, False), (HEAVY, True)):
            self._held((12, 1), 82, button, 0, leaps)

    def test_the_dash_of_cell(self):
        for button, leaps, which in ((LIGHT, False, 0), (HEAVY, True, 1)):
            self._with_presses((22, 1), 40, button, leaps, which)

    def _tail(self, button, after, apart=4, up=False):
        from fighter_oracle import compare
        row = dict(data.SPECIALS[22])[41][0]
        script = ([JUMP] * 3 + [0] * 14 if up else []) + enter(
            [way & ~0x20 for way in row[2:-1]], button, after=after)
        return compare(
            self.m_elf, (22, 1), frames=len(script), lengths=c_long(),
            positions=((-apart, 0, 0), (apart, 0, 0)), gauge=30,
            script=lambda index, frame: 0 if index else script[frame],
            hits=c_shot_hits(), meets=near, blasts=shots)

    def test_the_tail_of_cell(self):
        self.assertNotIn(51, self._tail(LIGHT, 120, apart=30))
        self._tail(HEAVY, 120, up=True)
        for button in (LIGHT, HEAVY, BOTH):
            self.assertIn(51, self._tail(button, 330))

    def test_shots_of_the_androids(self):
        for number, kind, button, leaps in (
                (24, 42, LIGHT, False), (25, 42, HEAVY, True),
                (24, 115, LIGHT, False), (25, 115, HEAVY, True),
                (23, 116, LIGHT, False), (23, 116, HEAVY, True)):
            self._with_presses((number, 1), kind, button, leaps)

    def test_the_barrier_of_an_android(self):
        for before in ([], [JUMP] * 3 + [0] * 14):
            script = before + enter((1, 8, 2, 4, 1), BOTH, after=200)
            for apart in (6, 30):
                self.assertIn(SPECIAL, self._fires((24, 1), script, apart))

    def test_kicks_of_two_androids(self):
        leap = [JUMP] * 3 + [0] * 14
        for number, kind, button, before, after in (
                (23, 47, BOTH, leap, []), (23, 47, BOTH, leap + [0] * 9, []),
                (24, 49, HEAVY, [], [0, 0, 0, LIGHT] * 12),
                (24, 49, LIGHT, [], [BACK, BACK, HEAVY | BACK] * 18),
                (24, 49, LIGHT, leap, [0, 0, HEAVY] * 12)):
            row = dict(data.SPECIALS[number])[kind][0]
            self.assertIn(SPECIAL, self._fires((number, 1), before + enter(
                [way & ~0x20 for way in row[2:-1]], button) + after + (
                    [0] * 150), 15))

    def test_what_fills_the_super_gauge(self):
        for number, kind, after in (
                (25, 44, 40), (28, 94, 40), (24, 42, 40), (23, 46, 60),
                (28, 50, 60), (10, 21, 40), (10, 22, 30), (10, 23, 30),
                (26, 51, 60), (26, 52, 60), (26, 53, 60), (27, 57, 50),
                (27, 58, 50), (30, 55, 40), (30, 56, 60)):
            row = dict(data.SPECIALS[number])[kind][0]
            self._fires((number, 1), enter(
                [way & ~0x20 for way in row[2:-1]], LIGHT, after=after), 40,
                30)

    def test_the_staff_of_chichi(self):
        for button, leaps, after in (
                (LIGHT, False, [LIGHT] * 40 + [0] * 10 + [0, 0, HEAVY] * 60),
                (HEAVY, False, [HEAVY] * 20 + [0] * 90 + [0, 0, HEAVY] * 3),
                (HEAVY, True, [HEAVY] * 90 + [0, 0, HEAVY] * 45)):
            script = [JUMP] * 3 + [0] * 14 if leaps else []
            self.assertIn(SPECIAL, self._fires((10, 1), script + enter(
                (2, 10, 8), button) + after + [0] * 90, 6))

    def test_shots_of_chichi_and_videl(self):
        for number, kind, button, leaps in (
                (10, 22, LIGHT, False), (10, 22, HEAVY, True),
                (10, 23, LIGHT, True), (10, 23, HEAVY, False),
                (28, 118, LIGHT, False), (28, 118, HEAVY, True)):
            self._held((number, 1), kind, button, 0, leaps)

    def test_the_kicks_of_videl(self):
        for button, leaps, after in (
                (HEAVY, False, [0, 0, LIGHT] * 45), (LIGHT, True, [])):
            script = [JUMP] * 3 + [0] * 14 if leaps else []
            self.assertIn(SPECIAL, self._fires((28, 1), script + enter(
                (2, 10, 8), button) + after + [0] * 150, 6))

    def _goes(self, number, kind, button, after, leaps=False, which=0):
        way = dict(data.SPECIALS[number])[kind][which][2:-1]
        script = [JUMP] * 3 + [0] * 14 if leaps else []
        self.assertIn(SPECIAL, self._fires((number, 1), script + enter(
            [part & ~0x20 for part in way], button) + after, 12))

    def test_the_balls_and_lumps_of_buu(self):
        for kind, button, held, leaps, which in (
                (51, LIGHT, 0, False, 0), (51, HEAVY, 90, True, 0),
                (52, LIGHT, 0, False, 0), (52, HEAVY, 60, False, 1),
                (52, HEAVY, 130, True, 1)):
            self._goes(26, kind, button, [button] * held + [0] * 130, leaps,
                       which)

    def test_buu_runs_and_howls(self):
        for button, way, leaps in ((LIGHT, 0, False), (HEAVY, UP, False),
                                   (LIGHT, DOWN, True)):
            self._goes(26, 53, button, [0] * 18 + [way] * 20 + [0] * 90,
                       leaps)
        self.assertIn(SPECIAL, self._fires((26, 1), enter(
            (1, 8, 2, 4, 1, 8, 2, 4), BOTH, after=140), 12))

    def test_the_moves_of_king_piccolo(self):
        for kind, button, after, leaps in (
                (55, LIGHT, [], False), (55, HEAVY, [0, 0, LIGHT] * 12, False),
                (55, LIGHT, [0] * 8 + [HEAVY] * 3, True),
                (56, LIGHT, [], False), (56, HEAVY, [], False),
                (120, LIGHT, [], False), (120, HEAVY, [], True)):
            self._goes(30, kind, button, after + [0] * 150, leaps)

    def test_the_moves_of_ultimate_gohan(self):
        for kind, button, after, leaps in (
                (57, LIGHT, [], False), (57, HEAVY, [], True),
                (58, LIGHT, [AHEAD] * 25 + [UP] * 20, False)):
            self._goes(27, kind, button, [0] * 60 + after + [0] * 30, leaps)
        for button in (LIGHT, HEAVY):               # cuts with the other one
            self.assertIn(SPECIAL, self._fires((27, 1), enter(
                (0, 1, 2), LIGHT, after=60) + enter(
                    (2, 6, 4), button, after=130), 8))

    def test_around_the_opponent(self):
        for which, after in ((0, []), (1, [0] * 16 + [LIGHT] * 2), (
                0, [0] * 18 + [HEAVY] * 2), (0, [0] * 14 + [GUARD] * 30)):
            way = dict(data.SPECIALS[28])[84][which][2:-1]
            self.assertIn(SPECIAL, self._fires((28, 1), enter(
                [part & ~0x20 for part in way], JUMP) + after + [0] * 130, 6))

    def _grip(self, number, script, apart=4, meets=near):
        from fighter_oracle import compare
        return compare(
            self.m_elf, (number, 1), frames=len(script), lengths=c_long(),
            positions=((-apart, 0, 0), (apart, 0, 0)),
            script=lambda index, frame: 0 if index else script[frame],
            hits=c_grip_hits(), meets=meets, blasts=shots, gauge=240)

    def test_the_grabs_of_18_and_videl(self):
        ways = 2, 6, 4
        self.assertNotIn(51, self._grip(25, enter(ways, LIGHT, after=150), 40))
        for number, button, leaps in (
                (25, LIGHT, False), (28, HEAVY, False), (25, HEAVY, True)):
            self.assertIn(51, self._grip(number, (
                [JUMP] * 3 + [0] * 14 if leaps else []) + enter(
                    ways, button, after=250), meets=lambda *_: True))

    def test_the_grab_of_16(self):
        ways = 1, 8, 2, 4, 1
        self.assertNotIn(51, self._grip(23, enter(ways, HEAVY, after=80), 40))
        self.assertIn(51, self._grip(23, enter(ways, HEAVY, after=330)))

    def test_the_grab_of_16_three_times(self):
        self.assertIn(51, self._grip(23, enter(
            (1, 8, 2, 4, 1), LIGHT, after=560) * 3, meets=lambda *_: True))

    def test_shots_of_krillin(self):
        for kind, button, frames, leaps in (
                (31, LIGHT, 0, True), (31, HEAVY, 100, False),
                (32, LIGHT, 0, False), (32, HEAVY, 0, True)):
            self._held((4, 1), kind, button, frames, leaps)

    def test_the_discs_of_krillin(self):
        for button, frames, leaps in ((LIGHT, 0, False), (HEAVY, 200, True)):
            self._held((4, 1), 111, button, frames, leaps)

    def test_the_beam_and_the_charge_of_gohan(self):
        for number, kind, button, frames, leaps in (
                (5, 18, LIGHT, 0, False), (27, 18, HEAVY, 0, True),
                (5, 71, LIGHT, 0, False), (5, 71, HEAVY, 0, True)):
            self._held((number, 1), kind, button, frames, leaps)
        self._with_presses((5, 1), 18, HEAVY, False, gold=True)
        self._with_presses((5, 1), 71, HEAVY, False)

    def test_the_power_up_of_gohan(self):
        from fighter_oracle import compare
        row = dict(data.SPECIALS[5])[108][0]
        for button in (LIGHT, HEAVY):
            script = enter([way & ~0x20 for way in row[2:-1]], button, after=60
                           ) + [AHEAD] * 45 + [LIGHT, LIGHT, 0, 0, 0] * 14
            seen = compare(
                self.m_elf, (5, 1), frames=len(script), lengths=c_long(),
                positions=((-20, 0, 0), (20, 0, 0)), meets=near, gauge=240,
                script=lambda index, frame: 0 if index else script[frame],
                hits=c_blows(lambda: a_hit(first=5, last=30)))
            self.assertLessEqual({SPECIAL, 36}, seen)

    def test_key_frames(self):
        from arika.fight.native_shot_curves import CURVES, HUES
        ee = self.m_match.m_ee
        for place, keys in HUES.items():
            for index, (value, speed, since) in enumerate(keys):
                numbers = struct.unpack(
                    '<13fI', ee.read(place + 64 * index, 56))
                for ours, theirs in zip((*value, *speed), numbers):
                    self.assertAlmostEqual(ours, theirs, 5)
                self.assertEqual(since, numbers[12])
                self.assertEqual(numbers[13] & 1, index == len(keys) - 1)
        for place, keys in CURVES.items():
            wide = 20 if len(keys) and place in (
                0x4AB6E0, 0x4ABA30, 0x4ABA60, 0x4ABA90, 0x4ABAC0,
                0x4B2190, 0x4B0D30, 0x4AD190, 0x4AD1C0) else 64
            for index, key in enumerate(keys):
                numbers = struct.unpack('<%dfI' % (wide // 4 - 1 if (
                    wide == 20) else 13), ee.read(
                        place + wide * index, wide if wide == 20 else 56))
                if wide == 64:
                    numbers = (*numbers[0:12:4], *numbers[12:])
                for ours, theirs in zip(key, numbers):
                    self.assertAlmostEqual(ours, theirs, 5)

    def test_flying_shots(self):
        from blasts_oracle import compare_shot, thrown_up
        from arika.fight.native_shot_data import RECORDS
        from arika.fight.shots import (
            c_barrier, c_beamlet, c_blade, c_blown, c_bomb, c_breath,
            c_bursts, c_circler, c_corner, c_crater, c_cross, c_dashes,
            c_disc, c_drill, c_first, c_flash_down, c_gale, c_gust, c_howl,
            c_lengthens, c_lob, c_lump, c_mine, c_past, c_pillar, c_print,
            c_pulses, c_ray, c_returns, c_rises, c_scatters, c_seeker,
            c_shout, c_spat, c_spit, c_splash, c_under, c_wave)
        seen, fire, up = set(), RECORDS[0x4AC020], math.radians(-31.5)
        half = math.radians(45)
        for control, record, kind in (
                (0x3B7840, 0x4ADAC0, {}), (0x3B7840, 0x4ADB50, {}),
                (0x3B7840, 0x4ADD48, {}), (0x3B7840, 0x4AE918, {}),
                (0x3B1CA0, 0x4AD370, {'shot': c_ray}),
                (0x3C98A0, 0x4B0318, {'shot': c_lengthens}),
                (0x3BFE60, 0x4AEC78, {'shot': c_first}),
                (0x3B9000, 0x4AE030, {'shot': c_spit}),
                (0x3A3F10, 0x4AB868, {'shot': c_breath}),
                (0x3A4E00, 0x4ABC78, {'shot': c_mine, 'heavy': False,
                                      'held': 95}),
                (0x3B4EE0, 0x4AD7F8, {'shot': c_drill, 'level': 2}),
                (0x3B8150, 0x4ADE68, {'shot': c_corner}),
                (0x3CA040, 0x4B0370, {'shot': c_returns, 'back': RECORDS[
                    0x4B03B8]}),
                (0x3DE390, 0x4B1AD0, {'shot': c_bursts, 'burst': RECORDS[
                    0x4B1B18]}),
                (0x3BF330, 0x4AEBB8, {'shot': c_pulses}),
                (0x3BB5C0, 0x4AE3C0, {'shot': c_blade, 'back': RECORDS[
                    0x4AE450]}),
                (0x3BC2F0, 0x4AE4E0, {'shot': c_gust, 'level': 2}),
                (0x3BC2F0, 0x4AE528, {
                    'shot': c_gust, 'heavy': True, 'level': 2}),
                (0x3D8880, 0x4B19E0, {'shot': c_shout}),
                (0x3DBFB0, 0x4B1F10, {'shot': c_howl}),
                (0x3DF730, 0x4B2040, {'shot': c_gale}),
                (0x3DB220, 0x4B1E00, {'shot': c_print}),
                (0x3DAB00, 0x4B1D60, {'shot': c_splash, 'pitch': 0.0}),
                (0x3DD350, 0x4B1FB0, {'shot': c_spat}),
                (0x3DA660, 0x4B1CD0, {
                    'shot': c_lump, 'level': 3, 'power': 0.5, 'pitch': 0.0,
                    'burst': RECORDS[0x4B1D60],
                    'weight': thrown_up(0.0, 5.3, 0.0)}),
                (0x3ADCE0, 0x4ACC10, {'shot': c_barrier, 'lasts': 90}),
                (0x3AAD70, 0x4AC7B0, {
                    'shot': c_flash_down, 'burst': RECORDS[0x4ACBC0],
                    'pitch': half, 'weight': thrown_up(half, 1.8, 0.0)}),
                (0x3ABC10, 0x4ACBC0, {
                    'shot': c_crater, 'pitch': 0.0, 'level': 2}),
                (0x3BAA50, 0x4AE258, {'shot': c_beamlet}),
                (0x3BCFA0, 0x4AE570, {'shot': c_disc}),
                (0x3CB080, 0x4B0420, {
                    'shot': c_circler, 'index': 0,
                    'thrown': RECORDS[0x4B0468]}),
                (0x3BD7B0, 0x4AE6D8, {
                    'shot': c_lob, 'side': 0, 'burns': fire, 'pitch': up,
                    'falls': RECORDS[0x4AE730],
                    'weight': thrown_up(up, 5.5, -0.04)}),
                (0x3BE090, 0x4AE730, {
                    'shot': c_scatters, 'burns': fire, 'index': 0,
                    'weight': thrown_up(math.radians(122), 6, -0.5, -0.04)}),
                (0x3A7DB0, 0x4AC020, {'shot': c_pillar, 'pitch': 0.0}),
                (0x3B88B0, 0x4ADED0, {
                    'shot': c_rises, 'index': 0, 'late': False}),
                (0x3B88B0, 0x4ADF18, {
                    'shot': c_rises, 'index': 3, 'late': True}),
                (0x3BE700, 0x4AE7B0, {'shot': c_wave, 'way': 0}),
                (0x3BE700, 0x4AE888, {'shot': c_wave, 'way': 1}),
                (0x3BEF70, 0x4AE960, {
                    'shot': c_past, 'goal': (5.0, 14.0, -20.0)}),
                (0x3C8830, 0x4B0190, {'shot': c_dashes}),
                (0x3AA060, 0x4AC5A0, {'shot': c_cross, 'pitch': 0.0}),
                (0x3C1260, 0x4AF188, {
                    'shot': c_under, 'waits': 10, 'wide': 8}),
                (0x3B7BB0, 0x4ADDD8, {'shot': c_seeker}),
                (0x3D3B10, 0x4B1270, {
                    'shot': c_bomb, 'burst': RECORDS[0x4B12B8],
                    'pitch': math.radians(-70)}),
                (0x3D3610, 0x4B12B8, {
                    'shot': c_blown, 'pitch': 0.0, 'waits': 0})):
            for seed in range(4):
                seen |= compare_shot(self.m_elf, c_lengths(), control, record,
                                     seed, **kind)
        self.assertLessEqual({'flies', 'hits', 'gone'}, seen)

    def test_the_numbers_of_shots(self):
        from arika.fight.native_shot_data import RECORDS
        from blasts_oracle import native_kind
        for place, record in RECORDS.items():
            theirs = vars(native_kind(self.m_match.m_ee, place))
            for name, value in vars(record).items():
                if name != 'm_at':
                    self.assertAlmostEqual(value, theirs[name], 4)

    def test_kamehamehas(self):
        for numbers, script, apart in (
                ((1, 2), enter(WAVES, HEAVY, after=0) + [HEAVY] * 60, 15),
                ((4, 2), [JUMP] * 3 + [0] * 14 + enter(WAVES, LIGHT) + (
                    [LIGHT] * 40), 40),
                ((1, 2), enter(WAVES, LIGHT, after=30) + [1] * 40, 60)):
            seen = self._fires(numbers, script + [0] * 170, apart)
            self.assertEqual('blast' in seen, apart < 60)   # past them

    def test_supers(self):
        gold = enter(GOLD, LIGHT, after=90)
        for numbers, script in (
                ((1, 2), gold + enter(WAVES, LIGHT) + [LIGHT] * 90 + (
                    [0] * 170)),
                ((12, 2), gold), ((1, 26), enter(WAVES * 2, LIGHT, after=30)
                                  + [LIGHT, 0] * 50 + [0] * 120)):
            self.assertIn(SPECIAL, self._fires(numbers, script, 30))

    def test_beams(self):
        from blasts_oracle import compare_beam
        for place, kinds in ((0x4AD490, BEAMS[3]), (0x4AD5B0, BEAMS[33])):
            for heavy, kind in enumerate(kinds):
                for seed in range(3):
                    self.assertIn('hits', compare_beam(
                        self.m_elf, c_lengths(), place + 72 * heavy, kind,
                        10 * heavy + seed))

    def test_the_numbers_of_beams(self):
        ee = self.m_match.m_ee
        kinds = {0x4AD490: BEAMS[3], 0x4AD520: STRONGER[3],
                 0x4AD5B0: BEAMS[33], 0x4AD640: GREAT}
        for place, pair_ in kinds.items():
            for index, kind in enumerate(pair_):
                numbers = struct.unpack('<11f2I5f', ee.read(
                    place + 72 * index, 72))
                self.assertLess(max(abs(a - b) for a, b in zip((
                    kind.m_speed, kind.m_radius, kind.m_wide, kind.m_stage,
                    kind.m_cone, kind.m_looks, kind.m_bends, kind.m_most,
                    kind.m_life, kind.m_frames), (
                        *numbers[1:7], numbers[8], numbers[11], numbers[14],
                        numbers[17]))), 1e-4)

    def test_health_and_the_kick_up(self):
        for script in ([ALL_THREE] * 2 + [0] * 90,
                       enter(RISES, LIGHT, after=110),
                       enter(RISES, HEAVY, after=130)):
            self.assertIn(SPECIAL, self._compare((1, 2), [0] * 5 + script))

    def test_the_rush_and_what_follows(self):
        for after in ([0] * 110, [0] * 8 + [0, LIGHT] * 25 + [0] * 60,
                      [0] * 8 + [0, HEAVY] * 25 + [0] * 60):
            self.assertIn(SPECIAL, self._compare(
                (1, 26), [0] * 5 + enter(RUSHES, LIGHT) + after, 40))

    def test_in_the_air_and_out_of_a_blow(self):
        leap = [JUMP] * 3 + [0] * 14
        for script in (leap + enter(RISES, LIGHT, after=110),
                       leap + enter(RUSHES, HEAVY, after=110),
                       [HEAVY] + [0] * 3 + enter(RISES, HEAVY, after=70),
                       [LIGHT] + [0] * 3 + enter(RUSHES, HEAVY, after=70)):
            self._compare((1, 2), script, 8)


if __name__ == '__main__':
    unittest.main()
