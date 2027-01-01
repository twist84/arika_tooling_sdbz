"""The small planet of stage 12, alone and beside a supplied ELF."""
import math
import os
from pathlib import Path
import random
import struct
import unittest

import numpy as np

from arika.stage.planet import BALL, GROUND, MIDDLE, RADIUS, c_planet, part_of
from arika.stage.stage_walls import (
    FLOOR, WALL, c_hit_object, c_polygon, c_stage_walls)

ELF = os.environ.get('SDBZ_EU_BETA_ELF')


def square(name, kind, part, height=0.0, size=10.0):
    """A level square that belongs to a part of the planet."""
    one = c_hit_object(name, kind, (0, height, 0), size * 2, [c_polygon(
        [(-size, height, -size), (-size, height, size), (size, height, size),
         (size, height, -size)], (0, 1, 0))])
    one.m_part = part
    return one


class c_planet_tests(unittest.TestCase):
    def test_what_is_underfoot_stays(self):
        planet = c_planet()
        planet.reset((0, 8, 0))
        top = np.array((0, MIDDLE[1] + RADIUS, 0, 1))
        for x, z in ((0.5, 0), (1, 0.5), (1, 1.5)):
            planet.step((x, 9, z))
        parts = planet.parts()
        np.testing.assert_allclose((parts[GROUND] @ top)[:3], (1, 150, 1.5))
        np.testing.assert_allclose((parts[BALL] @ top)[:3], (0, 150, 0),
                                   atol=0.02)
        planet.reset((0, 0, 0))
        np.testing.assert_allclose(planet.parts()[BALL], np.eye(4))

    def test_the_ground_comes_along(self):
        walls = c_stage_walls([square('ground', FLOOR, GROUND)])
        self.assertIsNone(walls.floor((50, 9, 0), (50, -3, 0)))
        planet = c_planet()
        planet.step((50, 0, 0))
        walls.move(planet.parts())
        self.assertAlmostEqual(walls.floor((50, 9, 0), (50, -3, 0))[1], 1.5)
        self.assertIsNone(walls.floor((0, 9, 0), (0, -3, 0)))
        walls.move({})
        self.assertIsNone(walls.floor((50, 9, 0), (50, -3, 0)))

    def test_houses_roll_with_the_ball(self):
        one = square('house', WALL, BALL, 150.0)
        walls = c_stage_walls([one])
        planet = c_planet()
        for step in range(1, 48):               # about a quarter round
            planet.step((step * 10, 0, 0))
        walls.move(planet.parts())
        now = walls.where(one)
        middle = np.array(now.m_center) - (470, MIDDLE[1], 0)
        self.assertAlmostEqual(np.linalg.norm(middle), RADIUS, 3)
        self.assertLess(middle[0], -0.99 * RADIUS)
        self.assertLess(now.m_polygons[0].m_normal[0], -0.99)

    def test_the_part_of_a_node(self):
        names = ['STAGE', GROUND, BALL, 'house', 'other']
        parents = {1: 0, 2: 1, 3: 2, 4: 0}
        self.assertEqual([part_of(names, parents, index)
                          for index in range(5)],
                         [None, GROUND, BALL, BALL, None])

    @unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
    def test_beside_the_original_code(self):
        """0x29F350 with a point that wanders about."""
        from fighter_oracle import bits, number_of
        from stage_break_oracle import c_break_oracle
        ee = c_break_oracle(Path(ELF).read_bytes())
        at, own, model, move, ball, camera = (
            ee.allocate(0x400) for _index in range(6))

        def of(function):
            def call(*_):
                ee.m_floats[0] = bits(function(max(-10.0, min(
                    10.0, number_of(ee.m_floats[12])))))
            return call
        ee.m_stubs.update({
            0x32A510: lambda *_: 0, 0x32A5C0: lambda *_: 6,
            0x2B58B0: lambda *_: camera, 0x185E20: of(math.asin),
            0x185C78: of(math.sin), 0x1859D8: of(math.cos)})
        for place, value in ((at + 0x18, own), (at + 0x68, model),
                             (own, move), (own + 4, ball)):
            ee.write_int(place, value, 4)
        ee.write(move + 48, struct.pack('<4f', 0, 0, 0, 1))
        ee.write(ball + 64, struct.pack('<4f', 0, 0, 0, 1))
        ee.write(own + 112, b'\1')
        chance, planet, target = random.Random(3), c_planet(), [3.0, 9.0, -4.0]
        planet.reset(target)
        for _frame in range(300):
            ee.write(camera + 0x160, struct.pack('<4f', *target, 1))
            ee.call(0x29F350, at)
            planet.step(target)
            x, _y, z = struct.unpack('<3f', ee.read(move + 48, 12))
            self.assertAlmostEqual(x, planet.m_place[0], 2)
            self.assertAlmostEqual(z, planet.m_place[1], 2)
            x, y, z, w = struct.unpack('<4f', ee.read(ball + 64, 16))
            np.testing.assert_allclose(planet.m_turn, (
                (1 - 2 * (y * y + z * z), 2 * (x * y - w * z),
                 2 * (x * z + w * y)),
                (2 * (x * y + w * z), 1 - 2 * (x * x + z * z),
                 2 * (y * z - w * x)),
                (2 * (x * z - w * y), 2 * (y * z + w * x),
                 1 - 2 * (x * x + y * y))), atol=2e-4)
            target = [part + chance.uniform(-9, 9) for part in target]


if __name__ == '__main__':
    unittest.main()
