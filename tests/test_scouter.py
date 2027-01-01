"""The scouter at the start of a match."""
import random
import unittest

from arika.screens.native_cards import c_card
from arika.fight.fight_screen import c_words
from arika.fight.rewards import brought_card
from arika.fight.rounds import BEGIN, ROUND, c_rounds
from arika.fight.scouter import RED, SLIDES, STAYS, c_scouter
from arika.fight.skills import c_skills, preset


class c_scouter_tests(unittest.TestCase):
    def _play(self, frames=SLIDES * 2 + STAYS, **card):
        scouter = c_scouter(c_card(name='A', **card))
        seen = []
        for _ in range(frames):
            scouter.step()
            if scouter.glass() not in seen[-1:]:
                seen.append(scouter.glass())
        return scouter, seen

    def test_it_comes_reads_and_goes(self):
        scouter, _seen = self._play(SLIDES, power=1)
        self.assertEqual((scouter.m_phase, scouter.m_away), ('reads', 0.0))
        scouter, _seen = self._play(power=1)
        self.assertTrue(scouter.done())
        self.assertEqual(scouter.sprites(), [])

    def test_the_digits_settle_on_the_power(self):
        for power in (0, 7, 345678, 10 ** 12 - 1):
            scouter, _seen = self._play(SLIDES + STAYS - 1, power=power,
                                        marks=8)
            self.assertEqual(int(''.join(map(str, reversed(
                scouter.m_digits)))), power)

    def test_too_much_power_breaks_it(self):
        for power, marks, seen in (
                (899999, 0, ['whole']), (900000, 0, ['whole', 'cracked']),
                (1000000, 0, ['whole', 'cracked', 'pieces']),
                (1000000, 4, ['whole']), (4500000, 4, ['whole', 'cracked']),
                (5000000, 4, ['whole', 'cracked', 'pieces']),
                (10 ** 11, 12, ['whole'])):
            self.assertEqual(self._play(power=power, marks=marks)[1], seen)

    def test_the_words_of_the_round_wait_for_it(self):
        rounds = c_rounds()
        rounds.m_holds = 3
        rounds.m_fighters, rounds._show = [], lambda _moved: None
        rounds.m_words = c_words(ROUND)
        first = rounds.m_words.m_age
        rounds.m_phase, rounds.m_age, rounds.m_slow = BEGIN, 0, 0
        ages = []
        for _ in range(5):
            rounds.step()
            ages.append(rounds.m_words.m_age - first)
        self.assertEqual(ages, [0, 0, 0, 1, 2])

    def test_the_name_ends_at_the_right_edge(self):
        scouter, _seen = self._play(40, power=5)
        what, x, _y, size, text, _color = scouter.name()
        self.assertEqual((what, x + 12 * size, text), ('text', 215.0, 'A'))
        self.assertIsNone(self._play(5, power=5)[0].name())

    def test_the_signs_are_those_of_the_card(self):
        for side, left in ((0, 90.0), (1, 324.0)):
            scouter = c_scouter(c_card(power=5, fighter=1, own_skills=3), side)
            for _ in range(40):
                scouter.step()
            signs = [one for one in scouter.sprites()
                     if one.picture.startswith('custom')]
            self.assertEqual(len(signs), c_card(
                fighter=1, own_skills=3).slots())
            self.assertEqual((signs[0].x, signs[0].y), (left, 350.0))

    def test_an_opponent_brings_a_card(self):
        skills = preset(2, 6, False, random)
        card = brought_card(2, skills)
        self.assertEqual((card.name, card.power), ('VEGETA', 120000))
        self.assertEqual(c_skills.of(card).m_stats, skills.m_stats)
        self.assertEqual(c_skills.of(card).m_system, skills.m_system)
        self.assertEqual(c_skills.of(card).m_own, skills.m_own)
        self.assertEqual(c_scouter(card, 1).m_grade, 0)

    def test_the_last_one_is_red(self):
        scouter, _seen = self._play(60, power=5, marks=8)
        self.assertEqual(scouter.sprites()[0].picture, RED)


if __name__ == '__main__':
    unittest.main()
