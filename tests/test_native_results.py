"""The screens after a match: model, and comparison with the original code."""
import os
from pathlib import Path
import random
import unittest

from arika.screens.native_results import (
    AGAIN, DIMMED, DIMS, LARGE, MENU, SELECT, WIN, c_versus_results, digits,
    drop)
from arika.fight.rounds import MOST_WINS, NOBODY, c_tally
import results_oracle as oracle

COUNTS, ASKS = 40, 72                  # without cards
ELF = os.environ.get('SDBZ_EU_BETA_ELF')


def run(screen, frames, pressed=()):
    for _frame in range(frames):
        screen.step(pressed)


def pictures(screen):
    return [entry[5] for entry in screen.draw() if entry[0] == 'sprite']


class c_model_tests(unittest.TestCase):
    def test_signs_fall_from_both_sides(self):
        self.assertLess(drop(1), -400)
        self.assertGreater(drop(1, above=False), 400)
        self.assertEqual(drop(10), 0.0 + (10 % 3 - 1) * 5)
        self.assertEqual(drop(20), 0.0)

    def test_a_number_lies_around_its_middle(self):
        out = []
        digits(out, 80, 384, 208, 50.0, LARGE)
        self.assertEqual([(entry[2], entry[5]) for entry in out],
                         [(410, LARGE[0]), (357, LARGE[8])])

    def test_what_comes_when(self):
        screen = c_versus_results(0, (3, 12), 2)
        run(screen, COUNTS - 1)
        self.assertNotIn(WIN, pictures(screen))
        run(screen, 1)
        self.assertEqual(pictures(screen).count(WIN), 2)
        self.assertEqual(screen.shade(), DIMMED)
        self.assertLess(DIMS, COUNTS)
        run(screen, ASKS - COUNTS + 10)
        self.assertIn('Retry', [entry[4] for entry in screen.draw()
                                if entry[0] == 'text'])

    def _answer(self, *presses):
        screen = c_versus_results()
        run(screen, ASKS + 10)
        for press in presses:
            screen.step((), press)              # the other player may, too
            run(screen, 3)
        run(screen, 40)
        return screen.m_result

    def test_the_answers(self):
        self.assertEqual(self._answer(('confirm',)), AGAIN)
        self.assertEqual(self._answer(('down',), ('confirm',)), SELECT)
        self.assertEqual(self._answer(('up',), ('confirm',)), MENU)
        self.assertIsNone(self._answer(('cancel',), ('start',)))

    def test_the_tally_ends_at_99(self):
        tally = c_tally()
        for _match in range(MOST_WINS + 5):
            tally.count(1)
            tally.count(NOBODY)
        self.assertEqual((tally.m_wins, tally.m_draws),
                         ([0, MOST_WINS], MOST_WINS))


@unittest.skipUnless(ELF, 'set SDBZ_EU_BETA_ELF')
class c_original_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m_elf = Path(ELF).read_bytes()

    def test_versus(self):
        chooser, answers = random.Random(7), set()
        for winner, wins, draws in (
                (0, (1, 0), 0), (1, (12, 99), 7), (2, (40, 5), 63),
                (0, (10, 80), 10), (1, (0, 1), 99)):
            native, model, _frames = oracle.compare_versus(
                self.m_elf, oracle.random_pads(chooser, 700), winner=winner,
                wins=wins, draws=draws)
            self.assertEqual((AGAIN, SELECT, MENU)[native], model)
            answers.add(model)
        self.assertGreater(len(answers), 1)

    def test_without_a_button_it_waits(self):
        self.assertEqual(oracle.compare_versus(
            self.m_elf, [((), ())] * 250)[:2], (None, None))


if __name__ == '__main__':
    unittest.main()
