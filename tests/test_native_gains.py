"""What a card gained: the screen by itself, and beside the original."""
import os
from pathlib import Path
import random
import unittest

from arika.fight.game import c_run
from arika.menu.menu_sound import MUSIC as TUNES
from arika.screens.native_cards import c_card
from arika.screens.native_gains import (
    BALL_MUSIC, MUTE, RISES, TICK, c_card_results, c_gains, counted,
    gains_of_two)
from arika.screens.native_results import c_versus_results
from arika.fight.rewards import c_record, c_reward
import gains_oracle as oracle

ELF = os.environ.get('SDBZ_EU_BETA_ELF')


def gains(**more):
    return c_gains(c_card(fighter=1, level=1, points=500, power=1000),
                   c_reward(points=500, power=1000, fought=60, in_a_row=20,
                            gained_power=250, **more))


def play(screen, pressed=(), most=2000):
    """All the texts there were, the sounds, and how long it took."""
    texts, sounds = [], []
    for frame in range(most):
        sounds += screen.step(pressed)
        if screen.m_result is not None:
            return texts, sounds, frame + 1
        texts += [one[4] for one in screen.draw() if one[0] == 'text' and (
            one[4] not in texts)]
    raise AssertionError('it does not end')


class c_screen_tests(unittest.TestCase):
    def test_one_thing_after_the_other(self):
        texts, sounds, frames = play(c_card_results(gains()))
        self.assertEqual(texts, [
            'B.P.', 'Rising B.P.', 'EXP Gauge', 'B.P. upgrade!', 'EXP up!',
            'Basic Award', 'Victory Bonus', 'Technical Bonus'])
        self.assertIn(TICK, sounds)
        self.assertGreater(frames, 400)
        self.assertLess(play(c_card_results(gains()), ('confirm',))[2], 250)

    def test_a_rank_is_heard(self):
        self.assertNotIn(RISES, play(c_card_results(gains()))[1])
        higher = gains()
        higher.card.points = 690
        self.assertEqual(play(c_card_results(higher))[1].count(RISES), 1)

    def test_dragon_balls(self):
        texts, sounds, _frames = play(c_card_results(gains(
            balls=7, prize_balls=6)))
        self.assertEqual([one for one in sounds if one[0] == 'music'],
                         [BALL_MUSIC, MUTE, BALL_MUSIC])
        self.assertIn(BALL_MUSIC[1], TUNES)
        self.assertIn('They were carrying two additional Dragon Ball!', texts)

    def test_without_a_card_it_is_over_at_once(self):
        self.assertEqual(play(c_card_results(None, won=False))[2], 1)

    def test_numbers_count_away_from_nought(self):
        self.assertEqual([counted(10, age, 60) for age in (0, 1, 59, 60)],
                         [0, 1, 10, 10])
        self.assertEqual(counted(-10, 1, 60), -1)


class c_run_tests(unittest.TestCase):
    def test_a_run_teaches_its_card(self):
        card, other = c_card(fighter=5, level=1), c_card(fighter=5, level=1)
        run = c_run(5, chooser=random.Random(1))
        run.become(5, card=card)
        screen = run.gains(True)
        self.assertEqual((card.wins, screen.m_card.wins), (1, 0))
        self.assertEqual(bin(card.balls).count('1'), 1)
        self.assertGreater(card.points, 0)
        self.assertEqual((screen.m_stage, screen.m_final), (1, False))
        record = run.m_record
        run.become(5, card=card)
        self.assertIs(run.m_record, record)
        self.assertTrue(run.gains(False).m_final)
        self.assertEqual((card.wins, card.losses, record.row), (1, 1, 1))
        run.become(5, card=other)
        self.assertEqual(run.m_record.row, 0)


class c_two_tests(unittest.TestCase):
    def test_both_cards_learn_and_tell_it(self):
        cards = [c_card(fighter=1, level=1), c_card(fighter=2, level=4,
                                                    power=9000)]
        records = [c_record(), c_record()]
        gains = gains_of_two(cards, records, 1, random.Random(1))
        self.assertEqual([card.wins for card in cards], [0, 1])
        self.assertEqual([one.card.points for one in gains], [0, 0])
        self.assertGreater(min(card.points for card in cards), 0)
        slow = self._told(c_versus_results(1, (0, 1), 0, gains))
        self.assertEqual(slow[0], {'Standard Acquisiton', 'Victory Bonus',
                                   'Technical Bonus'})
        self.assertIn((TICK[0], TICK[1] + 1), slow[1])  # the second player
        fast = self._told(c_versus_results(1, (0, 1), 0, gains),
                          ('confirm',))
        self.assertLess(fast[2], slow[2] / 2)

    def test_one_card_of_two(self):
        cards = [None, c_card(fighter=2, level=1)]
        gains = gains_of_two(cards, [None, c_record()], 0, random.Random(1))
        self.assertIsNone(gains[0])
        self.assertEqual(cards[1].losses, 1)
        self._told(c_versus_results(0, (1, 0), 0, gains))

    def _told(self, screen, pressed=()):
        """All until the question: what was said, heard, and for how long."""
        texts, sounds = set(), []
        for frame in range(1500):
            sounds += screen.step(pressed, pressed)
            if screen.m_asks:
                return texts, sounds, frame
            texts |= {one[4] for one in screen.draw() if one[0] == 'text'}
        raise AssertionError('it never asks')


@unittest.skipUnless(ELF, 'set SDBZ_EU_BETA_ELF')
class c_original_tests(unittest.TestCase):
    def test_matches(self):
        elf = Path(ELF).read_bytes()
        # A loss, balls of the opponent, balls of the roulette, and more.
        for seed in (4, 10, 1495):
            with self.subTest(seed=seed):
                oracle.compare_alone(elf, seed)
        for seed in (4, 8, 16, 22):         # both cards, and one of them
            with self.subTest(seed=seed, players=2):
                oracle.compare_both(elf, seed)


if __name__ == '__main__':
    unittest.main()
