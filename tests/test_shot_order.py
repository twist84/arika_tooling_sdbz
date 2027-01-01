"""How the parts of shots are mixed, and in which order."""
import math
from types import SimpleNamespace
import unittest

import numpy as np

from arika.fight.blasts import c_blasts
from arika.fight.launch import c_drilled
from arika.fight.shot_blend import (
    ADDS, COVERS, LONGEST, PLAIN, RED, SOLID, TAKES, color, further, way)
from arika.fight.shots import FADES, FLIES, c_drill


def a(name, **more):
    return type(name, (), more)()


class c_order_tests(unittest.TestCase):
    def test_the_beam_cannon_is_bright(self):
        self.assertEqual(way(a('c_breath'), 'HdAA'), ADDS)

    def test_light_around_lumps_hides_nothing(self):
        self.assertEqual(way(a('c_rises'), 'BdAA'), SOLID)
        self.assertEqual(way(a('c_rises'), 'BlAA'), COVERS)

    def test_the_light_of_the_ball_is_behind_it(self):
        ball = a('c_grows')
        self.assertGreater(further(ball, 'BlAB'), further(ball, 'BlAA'))

    def test_only_the_longest_beam_is_red(self):
        short = a('c_drill', m_like=None)
        long = a('c_drill', m_like=LONGEST)
        self.assertEqual(way(short, 'BdAB'), TAKES)
        self.assertEqual(color(short, 'BdAA'), PLAIN)
        self.assertLess(further(short, 'BdAB'), 0)
        self.assertEqual(way(long, 'BdAB'), ADDS)
        self.assertEqual(color(long, 'BdAA'), RED)
        self.assertEqual(further(long, 'BdAB'), 0)


class c_disc_tests(unittest.TestCase):
    def drill(self, level, far=0.0):
        one = c_drill.__new__(c_drill)
        one.m_level, one.m_look, one.m_state = level, 'look', FLIES
        one.m_pitch = one.m_yaw = 0.0
        one.m_data = SimpleNamespace(m_looks=1.0)
        one.m_place = SimpleNamespace(copy=lambda: 'place')
        one._far = lambda: far
        return one

    def test_it_stays_while_the_beam_comes(self):
        disc = c_drilled(self.drill(1))
        self.assertEqual(disc.m_way, TAKES)
        self.assertEqual(disc.m_lasts, math.inf)
        self.assertIsNone(disc.seen('FiBA'))
        self.assertEqual(disc.seen('FiAA')[2:], ((1.0,) * 3, 1.0))

    def test_it_goes_with_the_beam(self):
        drill = self.drill(1)
        disc = c_drilled(drill)
        disc.m_age, drill._far = 7, lambda: 103.0
        self.assertEqual(disc.m_lasts, 17)
        disc.m_age = 12
        self.assertAlmostEqual(disc.seen('FiAA')[3], 0.5)

    def test_it_begins_where_the_hand_is_by_now(self):
        hand = [0.0, 10.0, 0.0]
        blasts = c_blasts.__new__(c_blasts)
        blasts.m_place = lambda _who, _bone, _offset: np.array(hand)
        drill = self.drill(2)
        drill.m_bone, drill.m_offset = 12, (0.0, 0.0, 0.0)
        drill.m_owner = None
        drill.start = lambda place: vars(drill).update(m_place=place)
        disc = c_drilled(drill)
        blasts.m_fresh, blasts.m_flashes = [drill], [disc]
        hand[0] = 4.0
        blasts.settle()
        self.assertEqual(list(disc.m_place), [4.0, 10.0, 0.0])
        self.assertEqual(blasts.m_fresh, [])

    def test_it_goes_when_the_beam_ends(self):
        drill = self.drill(3)
        disc = c_drilled(drill)
        self.assertEqual(disc.m_way, ADDS)
        drill.m_state = FADES
        self.assertEqual(disc.m_lasts, 10)


if __name__ == '__main__':
    unittest.main()
