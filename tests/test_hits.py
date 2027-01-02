"""Hits and reactions, alone and beside the code of a supplied ELF."""
import math
import os
from pathlib import Path
import random
import struct
import unittest
from unittest.mock import patch

import numpy as np

from arika.fight import fighter as fight
from arika.fight import fighter_reactions as reactions
from arika.fight import native_hit_data as data
from arika.fight.fighter import (
    AHEAD, BACK, DOWN, GUARD, JUMP, LIGHT, UP, c_fighter, c_moves)
from arika.formats.hits import c_hit, c_hits
from arika import rules
from arika.rules import c_mover, step_match, touch
from arika.stage.stage_walls import c_stop

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
KINDS = {6: 'fly', 7: 'fly', 12: 'fly', 17: 'land', 18: 'on_wall',
         19: 'off_floor', 22: 'floored'}


def a_hit(kind=0, block=0, damage=4, launch=0, push=1, rise=45, stop=3, stun=2,
          turn=0, flags=0x200, first=2, last=6, breaks=0):
    return c_hit(bytes((kind, breaks, block, damage, 0, launch, 1, push, 0, 0,
                        0, rise & 255, stop, stun, 5, 0)) + bytes(8) +
                 struct.pack('<hhIHH', turn, 0, flags, first, last),
                 [(0, 0, 0, 1, 0)])


def room(half, flags=0):
    """Four walls that face inwards, all with the same flags."""
    def wall(_start, end, radius):
        place, normal = list(end), None
        for axis in (0, 2):
            if abs(place[axis]) > half - radius:
                side = math.copysign(1.0, place[axis])
                place[axis], normal = side * (half - radius), [0.0] * 3
                normal[axis] = -side
        return c_stop(place, normal, flags) if normal else None
    return wall


class c_lengths(dict):
    FRAMES = {101: 130, 102: 40, 103: 42, 401: 100, 404: 44, 176: 22, 181: 40,
              184: 26, 185: 26, 186: 36, 187: 36, 458: 14, 160: 12, 460: 12}

    def __contains__(self, key):
        return True

    def __getitem__(self, key):
        if key[0] == 183:
            return 24 if key[1] else 14
        return self.FRAMES.get(key[0], 28 if key[0] % 300 in range(
            140, 156) else 59 if not key[1] else 45)


class c_blows(dict):
    """Each blow gets a hit when it is asked for; the seed tells which."""

    def __init__(self, make):
        self.m_make = make

    def get(self, key, default=()):
        if key[0] < 200 or 400 < key[0] < 450 or 730 < key[0] < 740:
            return ()
        if key not in self:
            self[key] = [self.m_make()]
        return self[key]


def near(one, two, _hit):
    x, y, z = one.distance()
    return math.hypot(x, z) < 26 and abs(y) < 16


def pair(hit, apart=20, numbers=(25, 29), wall=None):
    fighters = [c_fighter(
        c_moves(number, c_lengths(), None, c_blows(lambda: hit)), (x, 0, 0),
        wall=wall)
        for number, x in zip(numbers, (-apart / 2, apart / 2))]
    fighters[0].m_other, fighters[1].m_other = fighters[::-1]
    for fighter in fighters:
        fighter.begin()
        fighter.look()
    return fighters


def play(fighters, buttons=(0, 0), frames=1):
    for _frame in range(frames):
        step_match(fighters, buttons, None, near)


def strike(fighters, other=0):
    play(fighters, (LIGHT, other))
    for _frame in range(12):
        before = fighters[1].m_state
        play(fighters, (0, other))
        if fighters[1].m_state != before:
            return


class c_reader_tests(unittest.TestCase):
    def _file(self):
        def sphere(*numbers):
            return struct.pack('<5f3I', *numbers[:3], 1, *numbers[3:], 0, 0)
        out = bytearray(b'\0\0\x01\0CHT ' + bytes(8) + struct.pack('<I', 1))
        out += b'motion'.ljust(32, b'\0')

        def align():
            out.extend(bytes(-len(out) % 16))
        out += struct.pack('<18I', 1, *[0] * 17)
        align()
        out += sphere(1, 2, 3, 1.5, 0) + bytes(4000)
        record = bytearray(136)
        for at in (8, 104, 72):
            struct.pack_into('<I', record, at, 1)
        out += struct.pack('<3I', 200, 1, 0) + record
        out += a_hit(3, first=4, last=9).m_data
        out += struct.pack('<8I', 1, *[0] * 7)
        align()
        out += sphere(4, 5, 6, 2.5, 5)
        out += struct.pack('<2H8I', 1, 2, 1, *[0] * 7)
        align()
        out += sphere(7, 8, 9, 3.5, 19)
        return bytes(out + struct.pack('<6H', 0b101, 0, 3, 8, 0, 0))

    def test_reads_what_hangs_on_a_motion(self):
        hits = c_hits(self._file())
        self.assertEqual(hits.m_body, [(0, 1, 2, 3, 1.5)])
        hit, = hits.m_hits[200, 0]
        self.assertEqual((hit.m_kind, hit.m_rise, hit.m_first, hit.m_last),
                         (3, 45, 4, 9))
        self.assertEqual(hit.m_spheres, ((4, 5, 6, 2.5, 5),))
        self.assertEqual(hits.m_more[200, 0], [(1, 2, [(7, 8, 9, 3.5, 19)])])
        self.assertEqual(hits.m_rests[200, 0], [(5, 3, 8)])

    def test_rejects_other_and_cut_files(self):
        for wrong in (b'', b'MOT2' + bytes(99), self._file()[:-9]):
            with self.assertRaises((ValueError, struct.error)):
                c_hits(wrong)

    def test_spheres_touch(self):
        ball = [(np.zeros(3), 2.0)]
        self.assertTrue(touch(ball, [(np.array((0, 3.9, 0)), 2.0)]))
        self.assertFalse(touch(ball, [(np.array((0, 4.1, 0)), 2.0)]))
        self.assertFalse(touch(ball, []))


class c_reaction_tests(unittest.TestCase):
    def test_a_flinch(self):
        one, two = fighters = pair(a_hit(1, damage=9))
        strike(fighters)
        self.assertEqual((two.m_state, two.m_slot), (reactions.HIT, 151))
        self.assertEqual(two.m_health, 250 - int(18 * 0.9))
        self.assertEqual(one.m_stop, 10)            # and stands still
        frame, x = one.m_action.frame, two.m_position[0]
        play(fighters, frames=8)
        self.assertEqual(one.m_action.frame, frame)
        play(fighters, frames=30)
        self.assertGreater(two.m_position[0], x + 2)
        play(fighters, frames=60)
        self.assertEqual((two.m_state, two.m_combo), (fight.STAND, 0))

    def test_a_blow_strikes_once(self):
        _one, two = fighters = pair(a_hit(first=1, last=30, stop=99))
        strike(fighters)
        health = two.m_health
        play(fighters, frames=25)
        self.assertEqual(two.m_health, health)

    def test_a_guard_keeps_damage_off(self):
        for breaks, state in ((0, reactions.GUARDED), (3, reactions.HIT)):
            _one, two = fighters = pair(a_hit(breaks=breaks))
            play(fighters, (0, GUARD), 3)
            strike(fighters, GUARD)
            self.assertEqual(two.m_state, state)
            self.assertEqual(two.m_health == 250, not breaks)
            play(fighters, (0, GUARD), 80)
            self.assertEqual(two.m_state, fight.BLOCK)

    def test_no_guard_from_behind(self):
        _one, two = fighters = pair(a_hit())
        two.enter(fight.BLOCK)
        two.m_angle = math.pi / 2
        strike(fighters, GUARD)
        self.assertEqual(two.m_state, reactions.HIT)

    def test_flying_off_and_every_way_up(self):
        for held, state in ((0, 38), (AHEAD, 39), (BACK, 40), (UP, 41),
                            (DOWN, 42)):
            _one, two = fighters = pair(a_hit(6, launch=1))
            strike(fighters)
            seen = []
            for _frame in range(260):
                lies = two.m_state == reactions.LIE
                play(fighters, (0, held if lies else 0))
                if two.m_state not in seen[-1:]:
                    seen.append(two.m_state)
            self.assertEqual(seen[:3], [reactions.HIT, reactions.LIE, state])
            self.assertEqual(seen[-1], fight.STAND)
            self.assertAlmostEqual(two.m_position[1], 6)

    def _kinds(self, fighters, frames):
        """The reactions the second one goes through."""
        seen = []
        for _frame in range(frames):
            kind = KINDS.get(fighters[1].m_reaction)
            if fighters[1].m_state == reactions.HIT and (
                    not seen or seen[-1] != kind):
                seen.append(kind)
            play(fighters)
        return seen

    def test_slammed_on_a_wall(self):
        hit = a_hit(6, launch=3, rise=30, flags=0x80200)
        fighters = pair(hit, wall=room(60))
        strike(fighters)
        self.assertEqual(self._kinds(fighters, 330), [
            'fly', 'on_wall', 'floored'])
        self.assertAlmostEqual(fighters[1].m_position[0], 56.5)
        self.assertAlmostEqual(fighters[1].m_angle, -math.pi / 2)
        for flags, wall in ((0x200, 0), (0x80200, 0x20)):
            fighters = pair(a_hit(6, launch=3, rise=30, flags=flags),
                            wall=room(60, wall))
            strike(fighters)
            self.assertNotIn('on_wall', self._kinds(fighters, 60))

    def test_on_a_wall_that_is_not_touched_any_more(self):
        fighters = pair(a_hit(6, launch=3, rise=30, flags=0x80200),
                        wall=room(60))
        two = fighters[1]
        two.m_side, before = None, two.m_angle
        two.enter(reactions.HIT, (18, None, 0.0))
        self.assertEqual(two.m_angle, before)
        self.assertEqual(self._kinds(fighters, 200)[0], 'on_wall')

    def test_pressing_buttons_leaves_the_wall_sooner(self):
        frames = []
        for presses in (False, True):
            fighters = pair(a_hit(6, launch=3, rise=30, flags=0x80200),
                            wall=room(60))
            strike(fighters)
            count = 0
            while self._kinds(fighters, 1) != ['floored']:
                play(fighters, (0, LIGHT if presses and count % 2 else 0))
                count += 1
            frames.append(count)
        self.assertLess(frames[1], frames[0] - 15)

    def test_thrown_back_by_the_floor(self):
        fighters = pair(a_hit(6, launch=16, rise=-70, flags=0x80200))
        fighters[1].m_position[1] = 30.0
        fighters[1].enter(fight.FALL)
        fighters[1].take(fighters[0].m_moves.m_hits.get((206, 0))[0],
                         fighters[0], 0.0)
        self.assertEqual(self._kinds(fighters, 110), [
            'fly', 'off_floor', 'land'])

    def test_a_wall_behind_pushes_the_other(self):
        places = []
        for wall in (None, lambda start, end, radius: (
                end[0] > 0 and room(13.4)(start, end, radius)) or None):
            fighters = pair(a_hit(3, push=2), apart=20, wall=wall)
            play(fighters)
            strike(fighters)
            before = fighters[0].m_position[0]
            play(fighters, frames=20)
            places.append(fighters[0].m_position[0] - before)
        self.assertLess(places[1], places[0] - 3)

    def test_out_of_a_fall_for_ki(self):
        for held, state in ((AHEAD, 79), (BACK, 80), (UP, 81), (DOWN, 82),
                            (JUMP, 80)):
            _one, two = fighters = pair(a_hit(7, launch=1))
            strike(fighters, held)
            while two.m_state == reactions.HIT:
                play(fighters, (0, held))
            self.assertEqual(two.m_state, state)
            self.assertLess(two.m_ki, two.m_most_ki - 15)
            play(fighters, frames=150)
            self.assertEqual(two.m_state, fight.STAND)

    def test_who_has_no_health_stays_down(self):
        _one, two = fighters = pair(a_hit(0, damage=20, launch=1))
        two.m_health = 5
        strike(fighters)
        self.assertEqual((two.m_health, two.m_slot), (0, 458))
        play(fighters, (0, UP), 400)
        self.assertEqual(two.m_state, reactions.LIE)

    def test_less_damage_in_a_row(self):
        _one, two = pair(a_hit())
        damage = []
        for two.m_combo in (0, 2, 3, 10, 15, 90):
            damage.append(two._damage(a_hit(damage=20)))
        self.assertEqual(damage, [90, 90, 85, 50, 25, 10])

    @unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
    def test_beside_the_original_code(self):
        from fighter_oracle import compare
        elf, seen = Path(ELF).read_bytes(), set()
        for seed, numbers in enumerate(((1, 3), (4, 23), (9, 26), (12, 2))):
            chance = random.Random(seed)

            def make():
                return a_hit(
                    chance.choice((0, 1, 2, 3, 4, 5, 6, 7, 12)),
                    chance.randint(0, 2), chance.randint(1, 14),
                    chance.choice((0, 1, 2, 3, 9, 17)),
                    chance.choice((0, 1, 2, 15)),
                    chance.choice((30, 45, 60, 80)), chance.randint(0, 10),
                    chance.randint(0, 7), chance.choice((0, 20, -30)))
            seen |= compare(
                elf, numbers, seed, 320, ((-9, 0, 0), (9, 0, 0)), c_lengths(),
                hits=c_blows(make), meets=near)
        self.assertLessEqual({reactions.HIT, reactions.LIE}, seen)

        def guarding(fighters):
            tick[0] += 1
            return LIGHT if tick[0] % 40 < 3 else 0, GUARD if (
                tick[0] // 200 != 1) else JUMP | GUARD
        tick = [0]
        seen = compare(
            elf, (2, 5), 0, 400, ((-9, 0, 0), (9, 0, 0)), c_lengths(),
            hits=c_blows(lambda: a_hit(0, tick[0] % 3, push=tick[0] % 4)),
            meets=near, steer=guarding)
        self.assertIn(reactions.GUARDED, seen)

    @unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
    def test_walls_beside_the_original_code(self):
        from fighter_oracle import compare
        elf, seen = Path(ELF).read_bytes(), []

        def enter(fighter, state, argument=None):
            if state == reactions.HIT:
                seen.append(KINDS.get(argument[0]))
            return enters(fighter, state, argument)

        def drift_against(fighter):
            seen.append('pushes the other')
            c_mover.drift_against(fighter)
        enters = fight.c_fighter.enter
        with patch.object(fight.c_fighter, 'enter', enter), patch.object(
                fight.c_fighter, 'drift_against', drift_against, create=True):
            for seed, numbers, half, flags in (
                    (6, (1, 3), 40, 0), (8, (12, 2), 40, 0),
                    (16, (9, 26), 40, 0x80), (10, (12, 2), 16, 0),
                    (11, (12, 2), 16, 0)):
                chance = random.Random(seed)

                def make():
                    if half < 20:
                        return a_hit(chance.randint(0, 5), chance.randint(
                            0, 3), 1, push=chance.randint(0, 6))
                    return a_hit(
                        chance.choice((0, 3, 6, 6, 6, 7, 12)), 0, 1,
                        chance.choice((1, 2, 3, 14, 16)), 1, chance.choice(
                            (-70, -70, 30, 45, -75)), flags=chance.choice(
                                (0x80200, 0x80200, 0x200)))
                compare(elf, numbers, seed, 300, ((-9, 0, 0), (9, 0, 0)),
                        c_lengths(), hits=c_blows(make), meets=near,
                        wall=room(half, flags))
        self.assertLessEqual(
            {'on_wall', 'off_floor', 'pushes the other'}, set(seen))

    @unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
    def test_the_numbers_of_the_game(self):
        from arika.motion.actions import c_elf_reader
        read = c_elf_reader(Path(ELF).read_bytes()).read

        def words(at, count, kind='I'):
            return struct.unpack('<%d%s' % (count, kind), read(at, 4 * count))
        self.assertEqual(data.DAMAGE, tuple(
            words(0x49B834 + 132 * index, 5)[4]
            for index in range(len(data.DAMAGE))))
        self.assertEqual(tuple(rules.STUNS), words(0x4A0960, 16))
        self.assertEqual(tuple(rules.GUARD_STUNS), words(0x4A09A0, 16))
        for at, table in (
                (0x4A0690, rules.PUSHES), (0x4A0710, rules.GUARD_PUSHES),
                (0x4A0170, rules.LAUNCHES)):
            np.testing.assert_allclose(np.ravel(table), words(
                at, 2 * len(table), 'f'), atol=1e-5)
        for number, frames in data.STOPS.items():
            at, = words(0x4A0910 + 4 * number, 1)
            self.assertEqual((*frames, 0), words(at, len(frames) + 1))


if __name__ == '__main__':
    unittest.main()
