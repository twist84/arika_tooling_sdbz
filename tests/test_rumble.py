"""More than two fighters on a stage, which the original game does not have."""
import random
from types import SimpleNamespace
import unittest

import numpy as np

from arika.fight.fight import needed
from arika.fight.fighter import (
    ATTACK, HEAVY, STAND, c_fighter, c_moves, flat_floor)
from arika.fight.fighter_throws import HELD
from arika.fight.rounds import FIGHT, NOBODY, OVER
from arika.fight.rumble import (
    FARTHEST, LIES_FOR, OUT_FOR, c_rumble, c_rumble_camera, c_rumble_rounds,
    drawn, near)
from arika.screens.native_card_data import FIGHTERS
from test_fight import ARCHIVE, read_files
from test_hits import c_lengths


def crowd(places, at_once=4):
    """The rules alone, without files: fighters on a flat floor."""
    fight = c_rumble.__new__(c_rumble)
    fight.m_at_once, fight.m_chooser = at_once, random.Random(1)
    fight.m_fighters = [c_fighter(
        c_moves(number, c_lengths()), (x, 0.0, z), flat_floor)
        for number, (x, z) in enumerate(places, 1)]
    fight.m_skeletons = [SimpleNamespace(restart=lambda: None)
                         for _place in places]
    fight.m_stage, fight.m_walls = 1, SimpleNamespace(wall=lambda *_: None)
    fight._ground = lambda x, z: (x, 0.0, z)
    fight._face_off()
    for one in fight.m_fighters:
        one.begin()
    fight.m_rounds = c_rumble_rounds(fight)
    fight.m_rounds.m_supers = [0] * len(places)
    fight.m_rounds.begin(fight.m_fighters)
    fight.m_rounds._go(FIGHT)
    return fight


class c_rules_tests(unittest.TestCase):
    def test_who_is_drawn(self):
        all_of_them = drawn((3, 9), len(FIGHTERS), random.Random(2))
        self.assertEqual(all_of_them[:2], [3, 9])
        self.assertEqual(set(all_of_them), set(FIGHTERS))
        self.assertEqual(len(drawn((3, 3), 30, random.Random(2))), 30)
        self.assertEqual(sorted(drawn((3,), 4, random.Random(2), (
            1, 2, 3, 4))), [1, 2, 3, 4])

    def test_each_goes_for_who_is_near(self):
        fight = crowd([(0, 0), (20, 0), (100, 0), (120, 0)])
        one, two, three, four = fight.m_fighters
        self.assertEqual([fighter.m_other for fighter in fight.m_fighters],
                         [two, one, four, three])
        one.m_position[0] = 95.0
        for _frame in range(200):
            fight._targets()
        self.assertIs(one.m_other, three)
        self.assertEqual(two.m_tether, FARTHEST)

    def test_a_blow_makes_them_opponents(self):
        fight = crowd([(0, 0), (20, 0), (30, 0)])
        one, two, three = fight.m_fighters
        fight._meets = lambda *_: True
        hit = SimpleNamespace(m_flags=0)
        one.m_state = ATTACK
        self.assertTrue(fight._may_meet(one, three, hit))
        self.assertIs(one.m_other, three)
        self.assertIs(three.m_other, one)
        two.m_state = HELD                      # of the third
        two.m_other = three
        self.assertFalse(fight._may_meet(one, two, hit))
        self.assertFalse(fight._may_meet(one, three, hit))
        self.assertTrue(fight._may_meet(three, two, hit))

    def test_the_next_one_comes_and_the_last_one_wins(self):
        fight = crowd([(0, 0), (20, 0), (0, 0)], at_once=2)
        one, two, three = fight.m_fighters
        self.assertEqual((fight.left(), three.m_absent), (3, True))
        two.m_health = 0
        for _frame in range(LIES_FOR):
            fight._row()
            fight._targets()
        self.assertTrue(two.m_absent)
        self.assertFalse(three.m_absent)
        self.assertGreater(three.m_position[1], 0)
        self.assertEqual(fight.pair(), (one, three))
        self.assertEqual(fight.left(), 2)
        one.m_health = 0
        fight._row()
        fight.m_rounds._fight()
        self.assertEqual(fight.m_rounds.m_phase, OVER)
        self.assertEqual(fight.m_rounds.won(), 2)
        fight._targets()
        self.assertIs(fight.pair()[0], three)

    def test_nobody_wins_when_both_go_down(self):
        fight = crowd([(0, 0), (20, 0)])
        for one in fight.m_fighters:
            one.m_health = 0
        fight._row()
        fight.m_rounds._fight()
        self.assertEqual(fight.m_rounds.won(), NOBODY)

    def test_a_computer_comes_back(self):
        fight = crowd([(0, 0), (20, 0), (0, 300), (20, 300)])
        one, _two, three, four = fight.m_fighters
        three.m_other, four.m_other = four, three
        fight._targets()
        self.assertIs(three.m_other, four)      # a player goes where it likes
        three.m_computer = object()
        fight._targets()
        self.assertIs(three.m_other, one)

    def test_far_from_a_blast(self):
        fight = crowd([(0, 0), (20, 0)])
        one = fight.m_fighters[0]
        self.assertTrue(near((-90, 0, 0), (90, 0, 0), one, 1))
        self.assertFalse(near((-90, 0, 0), (-60, 0, 0), one, 1))

    def test_a_player_turns_to_another(self):
        fight = crowd([(0, 0), (20, 0), (40, 0)])
        one, two, three = fight.m_fighters
        self.assertEqual(one.m_state, STAND)
        fight.turn_to_next()
        self.assertIs(one.m_other, three)
        fight.turn_to_next()
        self.assertIs(one.m_other, two)

    def test_the_camera_goes_back_for_all(self):
        fight = crowd([(0, 0), (20, 0), (10, 110)])
        near = c_rumble_camera(fight.pair(), fight.pair)
        far = c_rumble_camera(fight.pair(), fight.inside)
        self.assertGreater(far.m_goal_distance, 2 * near.m_goal_distance)
        self.assertGreater(far.m_goal[2], 20)

    def test_what_is_written(self):
        fight = crowd([(0, 0), (20, 0), (10, 110)])
        def words():
            return ''.join(letter[4] for letter in fight._count())
        self.assertEqual(words(), '3 LEFT')
        fight._leave(fight.m_fighters[2])
        self.assertEqual(words(), '2 LEFT%s IS OUT' % FIGHTERS[
            fight.m_fighters[2].m_moves.m_number])
        for _ in range(OUT_FOR + 1):
            fight._row()
        self.assertEqual(words(), '2 LEFT')
        self.assertTrue(fight.m_rounds.sprites())


@unittest.skipUnless(ARCHIVE, 'needs SDBZ_EU_BETA_DATA')
class c_match_tests(unittest.TestCase):
    def test_a_rumble_goes_on(self):
        numbers = [1, 2, 9, 24, 12]
        random.seed(3)
        fight = c_rumble(read_files(needed(1, numbers)), 1, numbers,
                         at_once=4)
        hurt = set()
        for frame in range(900):
            fight.step((HEAVY * (frame % 40 < 3), 0))
            hurt |= {index for index, one in enumerate(fight.m_fighters)
                     if one.m_health < 250}
            if frame == 500:
                fight.m_fighters[1].m_health = 0
            self.assertTrue(np.isfinite([
                one.m_position for one in fight.inside()]).all())
        self.assertGreater(len(hurt), 2)
        self.assertTrue(fight.m_fighters[1].m_absent)
        self.assertFalse(fight.m_fighters[4].m_absent)


if __name__ == '__main__':
    unittest.main()
