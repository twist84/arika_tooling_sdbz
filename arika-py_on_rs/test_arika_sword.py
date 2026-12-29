import math
import os
import struct
import unittest
from pathlib import Path

from arika_native_fight_data import FIGHTERS
from arika_sword import (
    CALLED, CAUGHT, DRAWN, FALLS, FRAMES, RISES, SHEATHED, SPEED, WAITS, c_sword)
from test_arika_throws import (
    BACK, BOTH, THROWS, UP_THERE, pair, play)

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
        from arika_models import local_matrix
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


if __name__ == '__main__':
    unittest.main()
