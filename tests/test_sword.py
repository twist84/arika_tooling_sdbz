import math
import os
import struct
import unittest
from pathlib import Path

from arika.fight.native_fight_data import FIGHTERS
from arika.fight.sword import (
    CALLED, CAUGHT, DRAWN, FADES, FALLS, FRAMES, FULL, GLOWS, GRIP, KEPT,
    LENGTH, PIECES, RISES, SHEATHED, SPEED, WAITS, c_streak, c_sword)
from test_throws import BACK, BOTH, THROWS, UP_THERE, pair, play

ELF = os.environ.get('SDBZ_EU_BETA_ELF')


def hand(frame):
    return [frame * 0.5, 10.0 + frame * 0.1, math.sin(frame / 9)]


class c_sword_tests(unittest.TestCase):
    def test_up_and_down(self):
        sword = c_sword()
        sword.ask(DRAWN, hand(0))
        self.assertIsNone(sword.m_place)
        sword.ask(RISES, hand(0))
        for frame in range(FRAMES + 1):
            self.assertEqual(sword.m_state, RISES)
            sword.step(hand(frame))
        self.assertEqual((sword.m_state, sword.m_place[1]),
                         (WAITS, 10 + (FRAMES + 1) * SPEED))
        for _frame in range(30):
            sword.step(hand(40))
        self.assertEqual(sword.m_state, WAITS)
        sword.ask(CALLED, hand(40))
        for _frame in range(FRAMES + 1):
            sword.step(hand(40))
        self.assertEqual((sword.m_state, sword.m_place[0]), (FALLS, 20.0))
        for _frame in range(FRAMES + 1):
            self.assertIsNotNone(sword.m_place)
            sword.step(hand(41))
        self.assertEqual((sword.m_state, sword.m_place), (CAUGHT, None))
        self.assertTrue(sword.in_hand())

    def test_the_streak_comes_and_goes(self):
        sword, blade = c_sword(), [(0.0, 0.0, 0.0), (0.0, 0.0, 9.0)]
        strengths = []
        for ask in (DRAWN, *[None] * 3, GLOWS, *[None] * 13, FADES,
                    *[None] * 12):
            if ask:
                sword.ask(ask, hand(0))
            sword.trail(blade, 0.0, 1.0)
            strengths.append(sword.m_streak.m_strength)
        self.assertEqual(strengths, [
            *[0] * 4, *range(1, FULL + 1), *[FULL] * 4,
            *range(FULL - 1, -1, -1), *[0] * 3])
        sword.ask(GLOWS, hand(0))
        sword.trail(blade, 0.0, 1.0)
        self.assertTrue(sword.m_streak.seen())
        sword.ask(SHEATHED, hand(0))
        self.assertFalse(sword.m_streak.seen())

    def test_the_streak_follows_the_blade(self):
        streak = c_streak()
        streak.begin()
        for step in range(20):
            streak.step([(float(step), 0, 0), (float(step), 0, 9)], 1)
        edges = streak.edges()
        self.assertEqual(len(edges), PIECES)
        places = [grip[0] for grip, _tip in edges]
        self.assertEqual(places, sorted(places))
        self.assertAlmostEqual(places[0], 21 - KEPT)
        self.assertTrue(18 < places[-1] <= 19)
        self.assertTrue(all(abs(tip[2] - 9) < 1e-9 for _grip, tip in edges))

    def test_nothing_happens_early_or_twice(self):
        sword = c_sword()
        sword.ask(DRAWN, hand(0), False)
        self.assertEqual(sword.m_state, SHEATHED)
        sword.ask(RISES, hand(1))
        sword.step(hand(1))
        sword.ask(RISES, hand(9))
        self.assertEqual((sword.m_age, sword.m_place[0]), (1, 0.5))

    def test_a_throw_draws_it_and_puts_it_back(self):
        for back, high in ((0, 0), (BACK, 0), (0, 1), (BACK, 1)):
            one, _two = fighters = pair((12, 9))
            seen = []
            start = list(UP_THERE) if high else [0]
            for buttons in start + [BOTH | back] * 2 + [0] * 300:
                play(fighters, [buttons], start[:1])
                del start[:1]
                one.carry_sword()
                if not seen or seen[-1] != one.m_sword.m_state:
                    seen.append(one.m_sword.m_state)
            self.assertEqual(seen[:4], [SHEATHED, DRAWN, RISES, WAITS])
            self.assertEqual(seen[-2:], [DRAWN, SHEATHED])

    def test_it_is_put_back_when_he_is_stopped(self):
        one, two = fighters = pair((12, 9))
        play(fighters, [BOTH] * 2 + [0] * 30)
        self.assertEqual(one.m_state, THROWS)
        one.sword(DRAWN)
        one.enter(35)
        self.assertEqual(one.m_sword.m_state, SHEATHED)
        self.assertIsNone(two.m_sword)


@unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
class c_original_tests(unittest.TestCase):
    """0x2E7710 and 0x2E6FB0 beside `c_sword`."""

    def setUp(self):
        from stage_break_oracle import c_break_oracle
        self.m_ee = ee = c_break_oracle(Path(ELF).read_bytes())
        (self.m_who, table, self.m_it, model, self.m_ground, self.m_hand,
         self.m_node, player) = (ee.allocate(size) for size in (
             0x1A00, 0x200, 0x300, 0x100, 0x200, 0x200, 0x200, 0x100))
        ee.write_int(self.m_who, table, 4)
        ee.write_int(table + 296, 0xF10000, 4)
        for offset, value in ((0x528, 12), (0x7B0, model), (0x7B8, player)):
            ee.write_int(self.m_who + offset, value, 4)
        ee.write_int(model + 28, self.m_ground, 4)
        for offset, value in ((0x54, self.m_node), (0x5C, self.m_hand),
                              (0x60, self.m_hand)):
            ee.write_int(self.m_it + offset, value, 4)
        nothing = lambda *_: 0
        ee.m_stubs.update({address: nothing for address in (
            0x2ED140, 0x2E77C0, 0x2ED550, 0x2ED600, 0x2E7460)})
        ee.m_stubs.update({
            0xF10000: lambda *_: self.m_it,
            # What hangs a node on another one, and goes through them.
            0x19EC00: nothing, 0x1BE200: nothing,
            0x1D07D0: lambda *_: 1, 0x1D07E0: self._one})

    def _one(self, *_):
        self.m_ee.m_floats[0] = 0x3F800000
        return 0

    def _turned(self, angle, place):
        c, s = math.cos(angle), math.sin(angle)
        return struct.pack('<16f', c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0,
                           *place, 1)

    def test_the_flight(self):
        from arika.formats.models import local_matrix
        ee, angle, sword = self.m_ee, 0.8, c_sword()
        size = FIGHTERS[12][0]
        self.assertGreater(size, 0)
        ee.write(self.m_ground + 240, self._turned(angle, (3, 4, 5)))
        ee.write(self.m_who + 0xF0, self._turned(angle, (3, 4, 5)))
        ee.write_int(self.m_it + 0x64, SHEATHED, 1)
        asks = {3: DRAWN, 9: RISES, 40: CALLED, 80: DRAWN, 90: SHEATHED}
        for frame in range(100):
            where = hand(frame)
            # In the hand it is where the hand is.
            for node in (self.m_hand, self.m_node):
                if node == self.m_hand or sword.m_place is None:
                    ee.write(node + 112, struct.pack('<4f', *where, 1))
            if frame in asks:
                ee.call(0x2E7710, self.m_who, asks[frame], -1)
                sword.ask(asks[frame], where)
            ee.call(0x2E6FB0, self.m_who)
            sword.step(where)
            state = ee.read(self.m_it + 0x64, 1)[0] & 0x3F
            self.assertEqual(state, sword.m_state, frame)
            if sword.m_place is None:
                continue
            # The game works out where the blade hangs before it draws.
            ee.write(self.m_node + 112, ee.read(self.m_it, 12))
            for one, two in zip(struct.unpack('<3f', ee.read(
                    self.m_it, 12)), sword.m_place):
                self.assertAlmostEqual(one, two, 3, frame)
            if state & (RISES | FALLS):
                # Beside the fighter it only leans, as both turn alike.
                rotation = struct.unpack('<4f', ee.read(
                    self.m_node + 64, 16))
                tip = [row[2] for row in local_matrix(dict(
                    translation=(0, 0, 0), rotation=rotation,
                    scale=(1, 1, 1)))[:3]]
                for one, two in zip(tip, (0, 1, 0)):
                    self.assertAlmostEqual(one, two, 3, frame)


@unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
class c_original_streak_tests(unittest.TestCase):
    """0x2EC7A0 beside `c_streak`: all 42 corners of the band."""

    def test_the_band(self):
        from stage_break_oracle import c_break_oracle
        ee = c_break_oracle(Path(ELF).read_bytes())
        at, blade, ground, buffer, table, stream, layout, data = (
            ee.allocate(size) for size in (
                0x240, 0x200, 0x200, 0x100, 0x100, 0x40, 0x40, 42 * 32))
        shown = ee.allocate(0x200)
        nothing = lambda *_: 0

        def lock(*_):
            ee.write_int(stream, layout, 4)
            ee.write_int(layout + 8, 32, 4)
            # Where place, color and picture of a corner are.
            for offset, part in ((8, 0), (12, 12), (16, 16)):
                ee.write_int(stream + offset, data + part, 4)
            return stream
        ee.write_int(buffer, table, 4)
        ee.write_int(table + 52, 0xF10000, 4)
        ee.write_int(table + 56, 0xF20000, 4)
        ee.m_stubs.update({
            0xF10000: lock, 0xF20000: nothing, 0x19EC00: nothing,
            0x1BE200: nothing})
        ee.call(0x2EC150, at)
        for offset, value in ((0x100, buffer), (0x104, shown),
                              (0x108, ground), (0x10C, blade)):
            ee.write_int(at + offset, value, 4)
        for index in range(KEPT + 4):               # 0x2EC6CC
            ee.write_float(at + 0x1F0 + 4 * index, float(max(0, index - 3)))
        ee.write(at + 0xF0, struct.pack('<4f', 0, 0, LENGTH, 1))
        unit = struct.pack('<16f', *(
            float(row == column) for row in range(4) for column in range(4)))
        ee.write(ground + 368, unit)
        ee.write(ground + 112, struct.pack('<4f', 0, 0, 0, 1))
        ours = c_streak()
        ours.begin()
        for frame in range(24):
            angle, place = frame * 0.3, hand(3 * frame)
            c, s = math.cos(angle), math.sin(angle)
            ee.write(blade + 368, struct.pack(
                '<16f', c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 0, 0, 0, 1))
            ee.write(blade + 112, struct.pack('<4f', *place, 1))
            if not frame:
                ee.write(blade + 240, ee.read(blade + 368, 64))
                ee.call(0x2ED140, at, 1)
            way = 1 if frame < 14 else -1
            ee.call(0x2ED550 if way > 0 else 0x2ED600, at)
            ends = [[place[0] + GRIP[0] * c + z * s, place[1],
                     place[2] - GRIP[0] * s + z * c]
                    for z in (GRIP[2], GRIP[2] + LENGTH)]
            ours.step(ends, way)
            ee.call(0x2EC7A0, at)
            strength, = struct.unpack('<f', ee.read(shown + 488, 4))
            self.assertAlmostEqual(strength, ours.m_strength / FULL, 5)
            for index, (grip, tip) in enumerate(ours.edges()):
                for corner, mine in ((2 * index, tip), (2 * index + 1, grip)):
                    theirs = struct.unpack('<3f', ee.read(
                        data + 32 * corner, 12))
                    for one, two in zip(theirs, mine):
                        self.assertAlmostEqual(one, two, 2, (frame, corner))


if __name__ == '__main__':
    unittest.main()
