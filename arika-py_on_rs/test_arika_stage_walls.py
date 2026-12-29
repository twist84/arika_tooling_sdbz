"""Floors and walls that stop a ball, also beside the original code."""
import os
from pathlib import Path
import unittest

from arika_stage_walls import (
    FLOOR, WALL, c_hit_object, c_polygon, c_stage_walls, read_walls)

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
ARCHIVE = os.environ.get('SDBZ_EU_BETA_DATA')       # folder of INFO.DAT


def room():
    """A square floor of 20 at height 0 and a wall on its right side."""
    ground = c_polygon([(-10.0, 0.0, -10.0), (-10.0, 0.0, 10.0),
                        (10.0, 0.0, 10.0), (10.0, 0.0, -10.0)], (0, 1, 0))
    side = c_polygon([(10.0, 0.0, 10.0), (10.0, 20.0, 10.0),
                      (10.0, 20.0, -10.0), (10.0, 0.0, -10.0)], (-1, 0, 0))
    return c_stage_walls([
        c_hit_object('ground', FLOOR, (0, 0, 0), 15.0, [ground]),
        c_hit_object('side', WALL, (10, 10, 0), 15.0, [side])])


class c_wall_tests(unittest.TestCase):
    def test_a_ball_rests_on_the_floor(self):
        stop = room().floor((0, 11.5, 0), (3, -3.5, 0))
        self.assertAlmostEqual(stop[0], 3 * 11.5 / 15)
        self.assertAlmostEqual(stop[1], 1.5)

    def test_beside_the_floor_is_nothing(self):
        self.assertIsNone(room().floor((30, 11, 0), (30, -3, 0)))
        self.assertIsNone(room().floor((0, 30, 0), (0, 20, 0)))

    def test_a_ball_slides_along_the_wall(self):
        stop = room().wall((5, 6, 0), (9, 6, 3))
        for left, right in zip(stop, (6.5, 6, 3)):
            self.assertAlmostEqual(left, right)
        self.assertEqual((stop.m_normal, stop.m_flags), ((-1, 0, 0), 0))
        self.assertIsNone(room().wall((0, 6, 0), (3, 6, 0)))

    def test_what_is_gone_stops_nobody(self):
        walls = room()
        walls.m_gone.add('side')
        self.assertIsNone(walls.wall((5, 6, 0), (9, 6, 3)))

    @unittest.skipUnless(ELF and ARCHIVE, 'needs the ELF and the archive')
    def test_beside_the_original_code(self):
        from arika_dat import Archive
        from arika_stages import parse_hit, parse_stg
        from stage_walls_oracle import compare
        folder, files = Path(ARCHIVE), {}
        with open(folder / 'GAME.DAT', 'rb') as game:
            for entry in Archive(str(folder / 'INFO.DAT'),
                                 str(folder / 'GAME.DAT')).entries:
                if entry.name.startswith(('stg/s03/s03a.', 'stg/s12/s12a.')):
                    game.seek(entry.offset)
                    files[entry.name] = game.read(entry.size)
        for name in ('stg/s03/s03a', 'stg/s12/s12a'):
            walls = read_walls(parse_stg(files[name + '.stg']),
                               parse_hit(files[name + '.hit']))
            met = compare(Path(ELF).read_bytes(), walls, 120)
            self.assertGreater(min(met['floors'], met['walls']), 15)
            self.assertLess(met['rounding'], 4)
            self.assertLess(met['turned'], 3)


if __name__ == '__main__':
    unittest.main()
