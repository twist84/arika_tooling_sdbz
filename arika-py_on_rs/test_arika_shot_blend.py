"""How shots go over what is behind them."""
import inspect
import unittest

import arika_shot_blend as blend
import arika_shots as shots
from arika_shot_blend import ADDS, COVERS, PLAIN, SOLID, TAKES, color, way


def of(kind, **more):
    shot = kind.__new__(kind)
    vars(shot).update(more)
    return shot


class c_blend_tests(unittest.TestCase):
    def test_all_named_are_shots(self):
        for name in (*blend.WAYS, *blend.COLORS):
            self.assertTrue(inspect.isclass(getattr(shots, name)), name)

    def test_a_rocket_covers_and_a_plain_shot_adds(self):
        self.assertEqual(way(of(shots.c_under), 'HdAA'), COVERS)
        self.assertEqual(way(of(shots.c_shot), 'HdAA'), ADDS)
        self.assertEqual(way(of(shots.c_comet), 'HdAA'), ADDS)
        self.assertEqual(way(of(shots.c_rises), 'BdAA'), SOLID)

    def test_parts_may_differ(self):
        mine = of(shots.c_mine)
        self.assertEqual([way(mine, name) for name in ('HdAA', 'HdBA')],
                         [ADDS, TAKES])
        self.assertEqual(way(of(shots.c_bursts), 'e29291BDAB'), TAKES)

    def test_one_goes_like_the_class_it_comes_from(self):
        self.assertNotIn('c_globe', blend.WAYS)
        self.assertEqual(way(of(shots.c_globe), 'BdAA'), COVERS)
        self.assertEqual(way(of(shots.c_lengthens), 'HdAA'), ADDS)

    def test_colors(self):
        self.assertEqual(color(of(shots.c_comet), 'HdAA')[3], 0.502)
        self.assertEqual(color(of(shots.c_drill), 'HdAA'), PLAIN)
        self.assertEqual(color(of(shots.c_drill), 'BdAA'), blend.RED)
        self.assertEqual(color(of(shots.c_first), 'HdAA')[3], 0.5)
        self.assertEqual(color(of(shots.c_blade), 'BdAA'), PLAIN)
        self.assertEqual(color(object(), 'BdAA'), PLAIN)

    def test_the_spirit_bomb_turns_blue_when_left_alone(self):
        ball = of(shots.c_spirit, m_phase=shots.c_spirit.LEFT)
        self.assertEqual(color(ball, 'BlBA'), (0.0, 0.1686, 0.6275, 1.0))

    def test_what_is_seen_of_a_shot_and_of_its_burst(self):
        parts = 'HdAA', 'HdAB', 'HdBA', 'HdBB', 'BlAA', 'BlAB'
        for kind, seen in ((shots.c_flash_down, parts[:2]),
                           (shots.c_crater, parts[2:])):
            self.assertEqual(tuple(
                name for name in parts if of(kind).shows(name)), seen)
        for began, name in ((1, 'HdAA'), (2, 'HdBA')):
            spit = of(shots.c_spit, m_began=began)
            self.assertEqual([one for one in parts if spit.shows(one)], [
                name])


if __name__ == '__main__':
    unittest.main()
