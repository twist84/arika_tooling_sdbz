"""The Dragon Balls around the clock."""
import os
from pathlib import Path
import unittest

import folders  # noqa: F401, finds the tools
from arika.fight.ball_ring import CHIME, SEVEN, STONE, c_ball_ring
from arika.fight.fight_screen import (
    ALL_SEVEN, BALLS, BALL_GLOW, BALL_STARS, PICTURES)
from arika.fight.rewards import c_reward
from arika.screens.native_cards import c_card
from arika.screens.native_gains import c_card_results, c_gains


def shown(ring, picture=BALLS):
    return [one for one in ring.sprites() if one.picture == picture]


class c_ball_ring_tests(unittest.TestCase):
    def test_stone_without_a_card_of_ones_own(self):
        self.assertEqual([one.rect for one in shown(c_ball_ring())],
                         [STONE] * 7)

    def test_those_of_the_card(self):
        ring = c_ball_ring(0b0000101)
        self.assertEqual([one.rect for one in shown(ring)],
                         [(0, 0, 15, 15), (30, 0, 15, 15)])
        self.assertEqual(ring.step(), ())
        self.assertEqual(c_ball_ring(0).sprites(), [])

    def test_all_seven_glow(self):
        ring = c_ball_ring(SEVEN)
        for _frame in range(40):
            ring.step()
        self.assertEqual(len(shown(ring, BALL_GLOW)), 7)
        self.assertEqual(len(shown(ring, ALL_SEVEN)), 1)

    def test_a_new_one_comes_with_stars(self):
        ring, heard = c_ball_ring(1), []
        ring.win(0b10)
        self.assertEqual(len(shown(ring)), 1)
        for _frame in range(25):
            heard += ring.step()
        self.assertEqual(len(shown(ring)), 2)
        self.assertEqual(len(shown(ring, BALL_STARS)), 5)
        for _frame in range(60):
            heard += ring.step()
        self.assertEqual((heard, len(ring.sprites())), ([CHIME], 2))

    def test_when_the_results_let_them_come(self):
        results = c_card_results(c_gains(c_card(fighter=4, level=1), c_reward(
            fought=60, balls=0b1101, prize_balls=0b1000)))
        came = []
        for _frame in range(2000):
            results.step()
            if results.comes():
                came.append(results.comes())
        self.assertEqual(came, [0b0101, 0b1000])

    def test_every_picture_has_a_file(self):
        self.assertTrue({BALLS, BALL_GLOW, ALL_SEVEN, BALL_STARS} <= set(
            PICTURES))


@unittest.skipUnless(os.environ.get('SDBZ_EU_BETA_ELF'), 'needs the ELF')
class c_original_tests(unittest.TestCase):
    def test_like_the_original(self):
        from ball_ring_oracle import compare
        elf = Path(os.environ['SDBZ_EU_BETA_ELF']).read_bytes()
        for seed in range(16):
            self.assertGreater(compare(elf, seed), 0)


if __name__ == '__main__':
    unittest.main()
