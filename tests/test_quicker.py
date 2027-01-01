"""What was written out to be quicker gives what the plain way gives."""
import random
import unittest

import numpy as np

from arika.fight.fight_body import many_turned, turned
from arika.formats.face_player import f32
from arika.motion.pose import blend_quaternion, lerp_vector
from arika.screens.wish_view import ALONE, product
from arika.stage.stage_walls import c_polygon


class c_quicker_tests(unittest.TestCase):
    def setUp(self):
        self.m_random = random.Random(4)

    def some(self, count):
        return [self.m_random.uniform(-3, 3) for _ in range(count)]

    def test_a_blend_rounds_after_each_step(self):
        for _ in range(200):
            one, two, part = self.some(3), self.some(3), f32(
                self.m_random.random())
            self.assertEqual(lerp_vector(one, two, part), [
                f32(f32(a) + f32(f32(f32(b) - f32(a)) * part))
                for a, b in zip(one, two)])

    def test_turns_that_are_near_blend_straight(self):
        one = [0.0, 0.0, 0.0, 1.0]
        two = [f32(0.01), 0.0, 0.0, f32(0.99995)]
        self.assertEqual(blend_quaternion(one, two, 0.25), [
            f32(f32(0.25 * b) + f32(0.75 * a)) for a, b in zip(one, two)])
        away = [-part for part in two]
        self.assertEqual(blend_quaternion(one, away, 0.25),
                         blend_quaternion(one, two, 0.25))

    def test_many_matrices_at_once(self):
        places = [dict(translation=self.some(3), rotation=self.some(4),
                       scale=self.some(3)) for _ in range(9)]
        np.testing.assert_allclose(
            many_turned(places), [turned(place) for place in places],
            atol=1e-12)

    def test_a_product_in_pieces(self):
        maker = np.random.default_rng(1)
        one, two = maker.random((700, 50), 'f4'), maker.random((50, 12), 'f4')
        self.assertGreater(one.size * 12, ALONE)
        np.testing.assert_allclose(product(one, two), one @ two, rtol=1e-5)

    def test_what_is_beside_a_ball(self):
        one = c_polygon([(0, 0, 0), (0, 0, 10), (10, 0, 10), (10, 0, 0)],
                        (0.0, 1.0, 0.0))
        self.assertTrue(one.beside((-9, 5, 5), (-3, 0, 5), 2))
        self.assertFalse(one.beside((-9, 5, 5), (-1, 0, 5), 2))
        self.assertFalse(one.beside((-9, 5, 5), (20, 0, 5), 2))


if __name__ == '__main__':
    unittest.main()
