"""Where the heads of fighters turn."""
import math
import os
from pathlib import Path
import unittest

import numpy as np

import folders  # noqa: F401, finds the tools
from arika.fight.fighter import FALL, STAND, TURN
from arika.fight.gaze import LIMITS, STILL, c_gaze
from test_fighter import pair

STRAIGHT = np.eye(3)
HERE = 0.0, 10.0, 0.0


def turned(gaze):
    """Up or down, and around, in degrees."""
    x, y, _z, w = gaze.m_turn
    return math.degrees(2 * math.atan2(x, w)), math.degrees(
        2 * math.atan2(y, w))


class c_gaze_tests(unittest.TestCase):
    def look(self, target, rate=1.0, frames=1, number=1):
        gaze = c_gaze(number)
        gaze.looks(rate)
        for _ in range(frames):
            gaze.step(STRAIGHT, STRAIGHT, HERE, target)
        return gaze

    def test_straight_at_the_other(self):
        down, around = turned(self.look((10.0, 10.0, 10.0)))
        self.assertAlmostEqual(around, 45, places=4)
        self.assertAlmostEqual(down, 0, places=4)
        down, around = turned(self.look((0.0, 20.0, 10.0)))
        self.assertAlmostEqual(down, -45, places=4)

    def test_no_further_than_the_neck_goes(self):
        for number, (up, down, left, right) in LIMITS.items():
            for target, which, limit in (
                    ((0.0, 999.0, 1.0), 0, up), ((0.0, -999.0, 1.0), 0, down),
                    ((99.0, 10.0, -1.0), 1, left),
                    ((-99.0, 10.0, -1.0), 1, right)):
                self.assertAlmostEqual(turned(self.look(
                    target, number=number))[which], math.degrees(limit), 3)

    def test_comes_and_goes_slowly(self):
        angles = [turned(self.look((10.0, 10.0, 10.0), 0.15, frames))[1]
                  for frames in (1, 5, 60)]
        self.assertTrue(0 < angles[0] < angles[1] < angles[2] < 45.01)
        gaze = self.look((10.0, 10.0, 10.0))
        gaze.rests(0.3)
        for frame in range(18):
            self.assertNotEqual(gaze.m_turn, STILL, frame)
            gaze.step(STRAIGHT, STRAIGHT, HERE, (10.0, 10.0, 10.0))
        self.assertTrue(np.allclose(gaze.m_turn, STILL, atol=1e-6))


class c_when_tests(unittest.TestCase):
    def after(self, *states, number=1):
        one = pair()[0]
        one.m_moves.m_number, one.m_gazes = number, []
        for state in states:
            one.enter(state)
        return one.m_gazes

    def test_it_looks_while_standing_walking_and_turning(self):
        self.assertEqual(self.after(STAND)[-1], ('looks', 0.15))
        self.assertEqual(self.after(3)[-1], ('looks', 0.15))
        self.assertEqual(self.after(TURN)[-1], ('looks', 1.0))

    def test_it_lets_go_of_the_other(self):
        self.assertEqual(self.after(STAND, FALL)[-1], ('rests', 0.3))

    def test_26_looks_ahead_while_going_around(self):
        self.assertEqual(self.after(3, number=26)[-1], ('rests', 0.3))
        self.assertEqual(self.after(1, number=26)[-1], ('looks', 0.15))


@unittest.skipUnless(os.environ.get('SDBZ_EU_BETA_ELF'), 'needs the ELF')
class c_original_tests(unittest.TestCase):
    def test_like_the_original(self):
        from gaze_oracle import compare
        elf = Path(os.environ['SDBZ_EU_BETA_ELF']).read_bytes()
        for number in LIMITS:
            looked, _off = compare(elf, number, number)
            self.assertGreater(looked, 50)


if __name__ == '__main__':
    unittest.main()
