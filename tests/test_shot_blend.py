"""How shots go over what is behind them."""
import inspect
import unittest

from arika.fight import shot_blend as blend
from arika.fight import shots
from arika.fight.shot_blend import (
    ADDS, COVERS, PLAIN, SOLID, TAKES, color, way)


def of(kind, **more):
    shot = kind.__new__(kind)
    vars(shot).update(more)
    return shot


class c_blend_tests(unittest.TestCase):
    def test_all_named_are_shots(self):
        for name in {*blend.WAYS, *blend.COLORS, *blend.FURTHER} - {
                blend.LONGEST}:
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

    def test_a_mine_blinks_red_before_it_goes_off(self):
        mine = of(shots.c_strewn, m_phase=1, m_time=0)
        self.assertEqual(color(mine, 'BdAA'), PLAIN)
        mine.m_phase, seen = 2, []
        for mine.m_time in range(1, 16):
            seen.append(color(mine, 'BdAA')[1])
        self.assertEqual(seen, [0.0] * 5 + [1.0] * 5 + [0.0] * 5)

    def test_a_bomb_beats_red_while_it_sticks(self):
        bomb = of(shots.c_bomb, m_phase='sticks', m_time=30, m_left=400)
        self.assertAlmostEqual(color(bomb, 'BdAA')[1], 0.0)
        bomb.m_time = 60
        self.assertAlmostEqual(color(bomb, 'BdAA')[1], 1.0)
        bomb.m_time, bomb.m_left = 15, 100              # it hurries
        self.assertAlmostEqual(color(bomb, 'BdAA')[1], 1.0)
        bomb.m_time, bomb.m_phase = 30, 'flies'
        self.assertEqual(color(bomb, 'BdAA'), PLAIN)

    def test_a_lance_pales(self):
        lance = of(shots.c_lance, m_age=1)
        self.assertEqual(color(lance, 'HdAA'), PLAIN)
        for lance.m_age in (5, 50):
            for ours, theirs in zip(color(lance, 'HdAA'), (
                    1.0, 0.5137, 0.8275, 0.4008)):
                self.assertAlmostEqual(ours, theirs, 3)

    def test_a_color_by_key_frames(self):
        hue, seen = shots.c_hue(shots.HUES[0x4B0E30]), []
        while not hue.m_over:
            hue.step()
            seen.append(tuple(hue.m_value))
        self.assertEqual(len(seen), 21)
        self.assertEqual(seen[0], (1.0, 0.784314, 0.0, 1.0))
        self.assertAlmostEqual(seen[9][3], 1 - 9 * 0.049804, 5)
        self.assertEqual(seen[10], (1.0, 0.784314, 0.0, 0.501961))
        self.assertEqual(seen[15][1], 0.392157)

    def test_colors(self):
        self.assertEqual(color(of(shots.c_comet), 'HdAA')[3], 0.502)
        self.assertEqual(color(of(shots.c_drill), 'HdAA'), PLAIN)
        self.assertEqual(color(of(shots.c_drill), 'BdAA'), PLAIN)
        self.assertEqual(color(of(
            shots.c_drill, m_like=blend.LONGEST), 'BdAA'), blend.RED)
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
