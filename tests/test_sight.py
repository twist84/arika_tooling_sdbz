"""What fades in front of the camera, and the original beside it."""
import os
from pathlib import Path
import unittest

from arika.fight.sight import FAINT, c_sight
from arika.stage.stage_walls import (
    FADES, NOT_IN_THE_WAY, WALL, c_hit_object, c_polygon, c_stage_walls,
    read_walls)
from arika.formats.stages import parse_hit, parse_stg
from test_fight import read_files

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
DATA = os.environ.get('SDBZ_EU_BETA_DATA')
CAMERA = (0.0, 10.0, 100.0), (0.0, 10.0, 0.0), 0.0, 30.0
PLACES = (-10.0, 5.0, 0.0), (10.0, 5.0, 0.0)


def board(z, flags=0, group=7, half=30.0):
    """A wall across the view, which looks at the camera."""
    one = c_hit_object('board', WALL, (0.0, 10.0, z), half * 1.5, [c_polygon([
        (-half, 10 - half, z), (half, 10 - half, z), (half, 10 + half, z),
        (-half, 10 + half, z)], (0.0, 0.0, 1.0))], flags)
    one.m_group = group
    return one


class c_sight_tests(unittest.TestCase):
    def _find(self, *boards):
        return c_sight(c_stage_walls(boards)).find(CAMERA, PLACES)

    def test_between_a_fighter_and_the_camera(self):
        self.assertEqual(self._find(board(20.0)), {7: False})
        self.assertEqual(self._find(board(20.0, FADES)), {7: True})

    def test_what_is_not_in_the_way(self):
        self.assertEqual(self._find(board(-20.0)), {})
        self.assertEqual(self._find(board(20.0, NOT_IN_THE_WAY)), {})
        self.assertEqual(self._find(board(20.0, group=None)), {})

    def test_right_before_the_camera_it_goes_wholly(self):
        self.assertEqual(self._find(board(90.0)), {7: True})

    def test_it_fades_and_comes_back(self):
        one = board(20.0)
        sight = c_sight(c_stage_walls([one]))
        sight.step(CAMERA, PLACES)
        self.assertAlmostEqual(sight.m_seen[7], 0.925)
        for _frame in range(20):
            sight.step(CAMERA, PLACES)
        self.assertEqual(sight.m_seen, {7: FAINT})
        sight.m_walls.m_gone.add('board')
        for _frame in range(9):
            sight.step(CAMERA, PLACES)
        self.assertEqual(sight.m_seen, {})

    def test_it_goes_wholly_within_a_quarter_of_a_second(self):
        sight = c_sight(c_stage_walls([board(90.0)]))
        for _frame in range(16):
            sight.step(CAMERA, PLACES)
        self.assertEqual(sight.m_seen, {7: 0.0})


@unittest.skipUnless(ELF and DATA, 'needs the files of the EU beta')
class c_original_tests(unittest.TestCase):
    def test_what_is_in_the_way(self):
        from stage_walls_oracle import compare_views
        for stage in (2, 10):
            ground = 'stg/s%02d/s%02da' % (stage, stage)
            files = read_files([ground + '.stg', ground + '.hit'])
            met = compare_views(Path(ELF).read_bytes(), read_walls(
                parse_stg(files[ground + '.stg']), parse_hit(
                    files[ground + '.hit'])), 200)
            self.assertEqual(met['differs'], 0)
            self.assertGreater(met['hit'], 80)


if __name__ == '__main__':
    unittest.main()
