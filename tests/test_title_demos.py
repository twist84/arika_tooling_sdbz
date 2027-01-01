"""What comes when nobody presses Start at the title."""
import os
import random
from types import SimpleNamespace
import unittest

from arika.boot.native_boot import c_native_boot
from arika.boot.title_ranking import FIGHT, TITLE, c_title_ranking
from arika.fight.demo import (
    CARDS, FIGHTERS, HEALTH, SECRET, STAGES, SUPER, c_demo, c_demo_clock,
    c_demo_fight, c_demo_rounds)


def run(screen, over, most=2000):
    """Frames until it is over."""
    for frame in range(most):
        screen.step()
        if over():
            return frame
    raise AssertionError('it never ends')


class c_title_demo_tests(unittest.TestCase):
    def test_a_title_that_nobody_leaves_leads_to_the_demo(self):
        boot = c_native_boot('title', by_itself=False)
        for _frame in range(1300):
            boot.step()
        self.assertEqual(boot.m_result, 'demo')
        boot = c_native_boot('title', by_itself=True)
        while not boot.m_result:
            boot.step()
        self.assertEqual(boot.m_result, 'menu')

    def test_the_ranking_leaves_by_itself(self):
        ranking = c_title_ranking()
        frames = run(ranking, ranking.done)
        self.assertTrue(ranking.settled())
        self.assertEqual((ranking.m_next, ranking.fade()), (FIGHT, 1.0))
        self.assertGreater(frames, 5 * 60)

    def test_start_leaves_the_ranking_in_white(self):
        ranking = c_title_ranking()
        ranking.step()
        self.assertFalse(ranking.done())
        ranking.step(('start',))
        self.assertEqual((ranking.m_next, ranking.m_white), (TITLE, True))

    def test_who_fights(self):
        chooser, seen, shown = random.Random(1), set(), set()
        for _time in range(300):
            demo = c_demo(chooser=chooser)
            self.assertIn(demo.m_stage, STAGES)
            self.assertEqual(len(set(demo.m_fighters)), 2)
            self.assertIn(demo.m_shown, demo.m_fighters)
            seen |= set(demo.m_fighters)
            shown |= {skills.m_which for skills in demo.m_skills}
        self.assertEqual(seen, set(FIGHTERS))
        self.assertEqual(shown, set(range(CARDS)))
        for known, more in ((SECRET[:1], SECRET[:1]), (SECRET, SECRET)):
            seen = {number for _time in range(300) for number in c_demo(
                known, chooser=chooser).m_fighters}
            self.assertEqual(seen, {*FIGHTERS, *more})

    def test_nobody_goes_down(self):
        class c_someone:
            m_moves = type('moves', (), {'m_number': 1})
            m_ki = m_most_ki = 100
            m_bars, m_news, m_skills = 1, (), None
            m_super, m_health = 0, 250
        rounds, both = c_demo_rounds(), [c_someone(), c_someone()]
        rounds.begin(both)
        for one in both:
            self.assertEqual((one.m_health, one.m_super), (HEALTH, SUPER))
            self.assertTrue(one.m_unbeaten and one.m_endless_super)
            self.assertFalse(one.m_held)
        self.assertEqual(rounds.sprites(), [])
        self.assertIsNone(rounds.won())

    def test_the_picture_says_game_over(self):
        fight = SimpleNamespace(m_before=None)
        [words] = c_demo_fight.letters(fight)
        fight.m_before = fight
        self.assertEqual(c_demo_fight.letters(fight), [])   # not yet
        self.assertEqual(words[:4], ('sprite', 'demo words', 206.5, 217.5))


@unittest.skipUnless(os.environ.get('SDBZ_EU_BETA_DATA'),
                     'needs SDBZ_EU_BETA_DATA')
class c_demo_fight_tests(unittest.TestCase):
    def test_two_computers_fight_for_twenty_seconds(self):
        from arika.fight.fight import needed
        from arika.fight.scenes import title_script
        from test_fight import read_files
        demo = c_demo(chooser=random.Random(5))
        files = read_files(needed(
            demo.m_stage, demo.m_fighters, demo.m_skills) + [
                title_script(demo.m_stage)])
        random.seed(1)
        fight = c_demo_fight(files, demo)
        self.assertTrue(all(one.m_hidden for one in fight.m_fighters))
        seen = []
        for _frame in range(300):                   # behind the ranking
            fight.step()
            seen.append(fight.camera()[0])
        self.assertNotEqual(seen[0], seen[-1])
        self.assertEqual((fight.dark(), fight.sprites()), (0.0, []))
        fight.skip()
        self.assertFalse(any(one.m_hidden for one in fight.m_fighters))
        begins = [list(one.m_position) for one in fight.m_fighters]
        frames = run(fight, fight.over)
        self.assertEqual(frames, run(clock := c_demo_clock(), clock.over))
        for one, place in zip(fight.m_fighters, begins):
            self.assertNotEqual(list(one.m_position), place)
            self.assertGreaterEqual(one.m_health, 1)
        self.assertLess(sum(one.m_health for one in fight.m_fighters),
                        2 * HEALTH)
        self.assertEqual((fight.dark(), fight.white()), (1.0, False))


@unittest.skipUnless(os.environ.get('SDBZ_EU_BETA_ELF'),
                     'SDBZ_EU_BETA_ELF names the supplied ELF')
class c_original_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.environ['SDBZ_EU_BETA_ELF'], 'rb') as file:
            cls.m_elf = file.read()

    def test_ranking(self):
        from boot_oracle import compare_app
        self.assertEqual(compare_app(
            self.m_elf, 'ranking', [()] * 1100)[0], FIGHT)

    def test_ranking_with_buttons(self):
        from boot_oracle import compare_app, random_presses
        for seed in range(2):
            self.assertEqual(compare_app(
                self.m_elf, 'ranking', random_presses(
                    random.Random(seed), 'ranking', 900))[0], TITLE)

    def test_clock_and_words_of_the_fight(self):
        from boot_oracle import compare_demo_fight
        clock = c_demo_clock()
        self.assertEqual(compare_demo_fight(self.m_elf),
                         run(clock, clock.over))

    def test_what_is_drawn_by_lot(self):
        from native_app_oracle import c_native_app
        ee = c_native_app(self.m_elf).m_ee
        word = ee.word
        self.assertEqual(tuple(word(0x4B2360 + 4 * index)
                               for index in range(8)), STAGES)
        lists = [tuple(word(word(0x4B2420 + 4 * row) + 4 * index)
                       for index in range(word(0x4B2380 + 4 * row)))
                 for row in range(3)]
        self.assertEqual(lists, [FIGHTERS, FIGHTERS + SECRET[:1],
                                 FIGHTERS + SECRET])


if __name__ == '__main__':
    unittest.main()
