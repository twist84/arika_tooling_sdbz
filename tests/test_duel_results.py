"""The results after somebody joined the original game."""
import os
from pathlib import Path
import unittest

import folders  # noqa: F401, finds the tools
from arika.fight.rewards import c_reward
from arika.screens.native_cards import c_card
from arika.screens.native_gains import c_gains
from arika.screens.native_results import c_duel_results


def lasts(results, *pads):
    for frame in range(2000):
        results.step(*pads)
        if results.m_result is not None:
            return frame + 1
    raise AssertionError('it does not end')


class c_duel_tests(unittest.TestCase):
    def gains(self):
        return c_gains(c_card(fighter=4, level=1, power=900), c_reward(
            fought=60, power=900, gained_power=500))

    def test_nothing_without_cards(self):
        results = c_duel_results(0)
        self.assertLess(lasts(results), 20)
        self.assertTrue(all(one[3] < -200 for one in results.draw()))

    def test_what_a_card_got(self):
        results = c_duel_results(0, (self.gains(), None))
        texts = set()
        for _frame in range(2000):
            results.step()
            texts |= {one[4] for one in results.draw() if one[0] == 'text'}
            if results.m_result is not None:
                break
        self.assertTrue({'EXP Gauge', 'B.P. upgrade!', 'EXP up!'} <= texts)
        self.assertEqual(results.m_sides[0].m_power.m_shown, 1400)

    def test_buttons_hurry(self):
        slow = lasts(c_duel_results(1, (self.gains(), self.gains())))
        fast = lasts(c_duel_results(1, (self.gains(), self.gains())),
                     ('confirm',), ('confirm',))
        self.assertLess(fast, slow / 2)


@unittest.skipUnless(os.environ.get('SDBZ_EU_BETA_ELF'), 'needs the ELF')
class c_original_tests(unittest.TestCase):
    def test_like_the_original(self):
        from duel_results_oracle import compare
        elf = Path(os.environ['SDBZ_EU_BETA_ELF']).read_bytes()
        for seed in range(4):
            self.assertGreater(compare(elf, seed), 100)
        self.assertLess(compare(elf, -1), 20)       # without any card


if __name__ == '__main__':
    unittest.main()
