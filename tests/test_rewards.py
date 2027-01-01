"""What cards gain by a match: rules, and beside the original code."""
import os
from pathlib import Path
import random
import unittest

from arika.screens.native_cards import c_card
from arika.fight.rewards import (
    MORE_POWER, NO_PRIZE, POWER, c_record, draw_prize, learn, reward,
    reward_both)
import rewards_oracle as oracle

ELF = os.environ.get('SDBZ_EU_BETA_ELF')


def card(**more):
    return c_card(fighter=1, **{'level': 1, **more})


class c_rule_tests(unittest.TestCase):
    def test_points_turn_into_ranks(self):
        one = card()
        learn(one, 699)
        self.assertEqual((one.rank, one.points), (0, 699))
        learn(one, 11)
        self.assertEqual((one.rank, one.points), (1, 10))
        learn(one, 1000)
        self.assertEqual((one.rank, one.points, one.extra), (2, 10, 0))
        learn(one, 50000)               # as many as it has places for skills
        self.assertEqual((one.rank, one.points), (5, 0))
        old = card(level=6, points=1700)
        learn(old, 500)                 # ready for its next wish
        self.assertEqual((old.rank, old.points), (0, 1800))

    def test_who_loses_learns_too(self):
        one, record = card(level=4, power=9000), c_record()
        got = reward(one, card(balls=4), record, False, None,
                     random.Random(1))
        self.assertGreater(one.points, 0)
        self.assertEqual((one.wins, one.losses, one.balls), (0, 1, 0))
        self.assertLess(got.gained_power, 0)
        self.assertEqual(one.power, 9000 + got.gained_power)

    def test_the_winner_takes_the_ball(self):
        one, record = card(balls=1), c_record()
        got = reward(one, card(balls=5), record, True, None,
                     random.Random(1))
        self.assertEqual((one.balls, got.balls, record.row), (5, 4, 1))
        self.assertEqual(got.prize, NO_PRIZE)

    def test_the_least_power_of_a_level(self):
        one = card(level=4, power=3)
        reward(one, card(level=4), c_record(), False, None, random.Random(1))
        self.assertEqual(one.power, POWER[4][0])

    def test_prizes(self):
        self.assertEqual(draw_prize(card(), None, 1), NO_PRIZE)
        full, chooser = card(balls=0x7F), random.Random(3)
        drawn = {draw_prize(full, None, 2, chooser) for _ in range(300)}
        self.assertEqual(drawn, set(range(6)))      # it has all the balls
        self.assertTrue(set(MORE_POWER) < drawn)

    def test_two_players_keep_their_balls(self):
        cards, records = [card(balls=1), card(balls=2)], [
            c_record(), c_record()]
        got = reward_both(cards, records, 1, random.Random(1))
        self.assertEqual([one.balls for one in cards], [1, 2])
        self.assertEqual([one.wins for one in cards], [0, 1])
        self.assertEqual([one.against for one in records], [0, 1])
        self.assertTrue(all(got))
        self.assertIsNone(reward_both(
            [cards[0], None], records, 0, random.Random(1))[1])


@unittest.skipUnless(ELF, 'set SDBZ_EU_BETA_ELF')
class c_original_tests(unittest.TestCase):
    def test_runs_of_z_survivor(self):
        elf = Path(ELF).read_bytes()
        for seed in range(6):
            with self.subTest(seed=seed):
                oracle.compare_run(elf, seed)

    def test_a_hundred_matches(self):
        elf, prizes = Path(ELF).read_bytes(), set()
        for seed in range(100):
            with self.subTest(seed=seed):
                got = oracle.compare_reward(elf, seed)
                if got is not None:
                    prizes.add(got.prize)
        self.assertGreater(len(prizes), 4)


if __name__ == '__main__':
    unittest.main()
