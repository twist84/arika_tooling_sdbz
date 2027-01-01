"""Z Survivor: the opponents, the points, the wheel, and the original."""
import os
from pathlib import Path
import random
import struct
from types import SimpleNamespace
import unittest

from arika.fight.fight_sound import CONGRATULATES, SURVIVES, SURVIVING
from arika.screens.native_cards import c_card
from arika.screens.native_gains import COVERS, c_survivor_results
from arika.screens.native_select import Z_SURVIVOR
from arika.screens.native_select_flow import c_native_select_flow
from arika.fight.native_survivor_data import (
    FIGHTERS, FROM_CARDS, HEALTHS, LAST, PIECES, POWERS, RANKS, STAGE, STEPS,
    SUPERS, WHEELS)
from arika.fight.skills import c_skills
from arika.fight.survivor import (
    CHALLENGE, HEALTH, MOST_POINTS, MOST_SUPER, OPPONENTS, STAMPED_ON, STANDS,
    STOPS, STRONG, TICK, c_challenger, c_congratulations,
    c_survivor, c_wheel)

ELF = os.environ.get('SDBZ_EU_BETA_ELF')


def run_of(place=0, points=0, seed=1, card=None):
    run = c_survivor(1, chooser=random.Random(seed), card=card)
    run.m_place, run.m_points = place, points
    return run


class c_run_tests(unittest.TestCase):
    def test_who_comes(self):
        for seed in range(40):
            for number in (1, 25, 28):
                run = c_survivor(number, chooser=random.Random(seed))
                self.assertEqual(len(run.m_opponents), OPPONENTS)
                self.assertEqual(len(set(run.m_opponents)), OPPONENTS)
                self.assertNotIn(number, run.m_opponents)
                self.assertLessEqual(set(run.m_opponents[:9]), set(FIGHTERS))
                self.assertIn(run.m_opponents[9], LAST)

    def test_the_points_of_a_match(self):
        run = run_of()
        run.m_hits, run.m_supers, run.m_specials = 4, 1, 3
        run.leaves(SimpleNamespace(m_health=80, m_super=33), 50.9, 60)
        self.assertEqual(run.m_points, 15 + 50 - 10 - 12 + 3 + 6)
        self.assertEqual((run.m_health, run.m_super), (80, 33))
        run.m_hits = 99
        run.leaves(SimpleNamespace(m_health=80, m_super=33), 0, 60)
        self.assertEqual(run.m_points, 0)
        run.m_hits, run.m_points = 0, 490
        run.leaves(SimpleNamespace(m_health=80, m_super=33), None, 60)
        self.assertEqual(run.m_points, MOST_POINTS)

    def test_only_the_best_meet_the_last_one(self):
        for points, offers in ((399, False), (400, True)):
            run = run_of(8, points)
            run.begin()
            run.gains(True)
            self.assertTrue(run.last())
            self.assertEqual(run.offers(), offers)
            self.assertTrue(run.over())
        run.m_accepted = True
        self.assertFalse(run.over())
        run.gains(True)
        self.assertTrue(run.over())

    def test_a_fighter_goes_on_as_it_was(self):
        run = run_of()
        run.m_health, run.m_super = 90, 100
        run.take(5)
        run.take(11)
        fighter = SimpleNamespace()
        run.enters(fighter)
        self.assertEqual((fighter.m_health, fighter.m_super), (90, 100))
        self.assertEqual((fighter.m_power, fighter.m_tougher), (0.2, 0.1))

    def test_what_is_counted(self):
        run = run_of()
        fighter = SimpleNamespace(
            m_state=36, m_news=[('hurt', 250, 0)], m_specials=SimpleNamespace(
                m_moves=[(104, ()), (6, ())], m_place=0))
        run.watch(fighter)
        fighter.m_state = 44                        # through a guard
        run.watch(fighter)
        fighter.m_news = []
        for place in (0, 1):
            fighter.m_specials.m_place = place
            for state in (54, 54, 0):
                fighter.m_state = state
                run.watch(fighter)
        self.assertEqual((run.m_hits, run.m_supers, run.m_specials),
                         (1, 1, 1))


class c_wheel_tests(unittest.TestCase):
    def test_prizes(self):
        for prize in range(19):
            run = run_of()
            run.m_health, run.m_super = 100, 50
            run.take(prize)
            self.assertEqual(run.m_health, min(
                HEALTH, 100 + int(250 * HEALTHS.get(prize, 0))))
            self.assertEqual(run.m_super, min(
                MOST_SUPER, 50 + SUPERS.get(prize, 0)))

    def test_a_card_gets_the_others(self):
        for prize, balls, points in ((0, 1, 0), (1, 2, 0), (2, 3, 0),
                                     (6, 0, 25), (7, 0, 60)):
            run = run_of(card=c_card(fighter=1, level=1))
            run.take(prize)
            self.assertEqual((bin(run.m_card.balls).count('1'),
                              run.m_card.points),
                             (balls, points))

    def test_a_better_rank_and_a_stronger_one_have_better_prizes(self):
        good = []
        for place, points in ((1, 0), (2, 0), (1, 450)):
            run = run_of(place, points)
            good.append(sum(prize in (2, 5, 13, 16) for _turn in range(400)
                            for prize in run.prizes()))
        self.assertLess(good[0], good[1])
        self.assertLess(good[1], good[2])

    def _until(self, wheel, state):
        for _frame in range(3000):
            if wheel.m_state == state:
                return
            wheel.step()

    def test_a_button_stops_it(self):
        run = run_of(1)
        run.m_health = 100
        wheel = c_wheel(run)
        self._until(wheel, wheel.TURN)
        wheel.m_prizes = [16] * 7
        before = wheel.m_chosen
        for _frame in range(STEPS[0]):
            wheel.step()
        self.assertEqual(wheel.m_chosen, (before + 1) % 7)
        self.assertEqual(wheel.step(['confirm']), (STOPS,))
        for _frame in range(STANDS):
            self.assertEqual(run.m_health, 100)
            wheel.step()
        self._until(wheel, wheel.LEAVES)
        self.assertEqual(run.m_health, HEALTH)
        for _frame in range(COVERS):
            self.assertIsNone(wheel.m_result)
            wheel.step()
        self.assertTrue(wheel.m_result)

    def test_it_stops_by_itself_and_can_be_drawn(self):
        wheel, heard, drawn = c_wheel(run_of(9, 450)), set(), set()
        while wheel.m_result is None:
            heard.update(wheel.step())
            drawn.update(one[1] for one in wheel.draw())
            self.assertTrue(0 <= wheel.fade() <= 1)
        self.assertEqual(heard, {TICK, STOPS, STAMPED_ON})
        self.assertEqual(drawn, {'wheel', 'balls', 'ball light', 'prizes'})
        self.assertEqual(wheel.m_stamps, 5)

    def test_the_challenger_asks(self):
        for keys, answer in ((('confirm',), True), (('down', 'confirm'), False),
                             (('down', 'up', 'confirm'), True),
                             (('cancel', 'up', 'confirm'), True)):
            run = run_of(9)
            shown = c_challenger(run)
            for _frame in range(140):
                shown.step()
            drawn = shown.draw()
            self.assertIn('shadow %d' % run.m_opponents[9],
                          [one[1] for one in drawn])
            self.assertLessEqual({*CHALLENGE, 'Yes', 'No'}, {
                one[4] for one in drawn if one[0] == 'text'})
            for key in keys:
                self.assertIsNone(shown.m_result)
                shown.step([key])
            for _frame in range(6):
                shown.step()
            self.assertEqual(shown.m_result, answer)


class c_after_a_match_tests(unittest.TestCase):
    def parts(self, run, won, pressed=()):
        """What is seen one after the other, and how long it takes."""
        run.begin()
        shown, seen = run.gains(won), []
        for frame in range(20000):
            part = type(shown.m_part)
            if not seen or seen[-1] is not part:
                seen.append(part)
            shown.step(() if frame % 40 or not pressed else (
                pressed[frame // 40 % len(pressed)],))
            shown.draw()
            if shown.m_result is not None:
                self.assertEqual(shown.fade(), 1.0)
                return seen, frame + 1
        raise AssertionError('it never ends')

    def test_without_a_card_it_only_gets_dark(self):
        self.assertEqual(self.parts(run_of(), True),
                         ([type(None)], COVERS))

    def test_results_and_wheel(self):
        run = run_of(card=c_card(fighter=1, level=1))
        self.assertEqual(self.parts(run, True, ('confirm',))[0],
                         [c_survivor_results, c_wheel])
        self.assertEqual((run.m_place, run.over()), (1, False))
        self.assertEqual(self.parts(run, False, ('confirm',))[0],
                         [c_survivor_results])
        self.assertEqual(run.m_place, 1)

    def test_the_last_one_asks_first(self):
        for keys, after, over in (
                (('confirm',), [c_survivor_results, c_wheel], False),
                (('down', 'confirm'), [c_survivor_results], True)):
            run = run_of(8, 450, card=c_card(fighter=1, level=1))
            self.assertEqual(self.parts(run, True, keys)[0],
                             [c_challenger] + after)
            self.assertEqual(run.over(), over)

    def test_the_last_one_doubles_or_takes(self):
        for won in (True, False):
            run = run_of(0, 450, card=c_card(fighter=1, level=1))
            before = run.m_card.points, run.m_card.power
            self.parts(run, True, ('confirm',))
            run.m_place, run.m_accepted = 9, True
            learned = run.m_card.power
            self.parts(run, won, ('confirm',))
            if won:
                self.assertGreater(run.m_card.power, learned)
            else:
                self.assertEqual(
                    (run.m_card.points, run.m_card.power), before)


class c_flow_tests(unittest.TestCase):
    def test_the_choice_leads_to_a_run(self):
        flow = c_native_select_flow(
            mode=Z_SURVIVOR, chooser=random.Random(4))
        flow.m_match = dict(
            fighters=[4], costumes=[1], stage=None, skills=[c_skills()])
        flow._follow('match')
        match = flow.match()
        self.assertEqual(match['stage'], STAGE)
        self.assertEqual(match['fighters'][0], 4)
        self.assertIsInstance(match['run'], c_survivor)


class c_congratulations_tests(unittest.TestCase):
    def frames(self, *starts):
        screen = c_congratulations()
        for frame in range(1000):
            screen.step(('start',) if frame in starts else ())
            if screen.m_over:
                self.assertEqual(screen.shade(), 1.0)
                return frame
        raise AssertionError('it never ends')

    def test_eight_seconds_or_start(self):
        self.assertAlmostEqual(self.frames(), 8 * 60 + 15, delta=2)
        self.assertEqual(self.frames(5), self.frames())     # still comes
        self.assertAlmostEqual(self.frames(100), 100 + 15, delta=2)


@unittest.skipUnless(ELF, 'needs the ELF of the EU beta')
class c_original_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from stage_break_oracle import c_break_oracle
        cls.m_ee = c_break_oracle(Path(ELF).read_bytes())

    def _at(self, place, form):
        return struct.unpack(form, self.m_ee.read(
            place, struct.calcsize(form)))

    def test_congratulations(self):
        from boot_oracle import compare_congratulations
        for presses in ([()] * 700, [()] * 5 + [('start',)] + [()] * 60 + [
                ('confirm',), ('start',)] + [()] * 60):
            music, _frame = compare_congratulations(
                Path(ELF).read_bytes(), presses)
            self.assertEqual(music, [CONGRATULATES])

    def test_the_screens_between_two_matches(self):
        """Apps 35, 36 and 37 in every frame."""
        import gains_oracle as oracle
        elf = Path(ELF).read_bytes()
        for compare, seeds in ((oracle.compare_challenge, range(4)),
                               (oracle.compare_survivor, (0, 1, 2, 3)),
                               (oracle.compare_wheel, (7, 8))):
            for seed in seeds:
                with self.subTest(what=compare.__name__, seed=seed):
                    compare(elf, seed)

    def test_the_tables(self):
        self.assertEqual(self._at(0x4B24E8, '<12b'), FIGHTERS)
        self.assertEqual(self._at(0x4FC7D8, '<6b'), LAST)
        self.assertEqual([place for place, chance in enumerate(
            self._at(0x4B24C0, '<10i')) if chance], list(STRONG))
        self.assertEqual(self._at(0x483D50, '<10h'), sum(RANKS, ()))
        self.assertEqual(self._at(0x4CBEB0, '<9f'), STEPS)
        self.assertEqual(self._at(0x483D88, '<3i'), tuple(SUPERS.values()))
        for index, wheel in enumerate(sum(WHEELS, ())):
            place, count = self._at(0x483C30 + 8 * index, '<Ii')
            self.assertEqual(self._at(place, '<%di' % (2 * count)),
                             sum(wheel, ()))
        for index, pieces in enumerate(PIECES):
            place = self.m_ee.word(0x4A8400 + 4 * index)
            for piece in pieces:
                self.assertEqual(self._at(
                    self.m_ee.word(place), '<4h'), piece)
                place += 4
            self.assertEqual(self.m_ee.word(place), 0)

    def test_the_points_and_the_rank(self):
        """0x22D030 with 0x22D450, 0x22D500."""
        ee, chooser = self.m_ee, random.Random(5)
        record = ee.allocate(0x80)
        ee.m_stubs = {0x2AFED0: self._limit}
        for _turn in range(300):
            run = run_of(points=chooser.randrange(500))
            left, run.m_hits, run.m_supers, run.m_specials = (
                chooser.randrange(100), chooser.randrange(9),
                chooser.randrange(5), chooser.randrange(5))
            for offset, value in ((0x10, run.m_hits), (0x14, run.m_supers),
                                  (0x18, run.m_specials),
                                  (0x48, run.m_points)):
                ee.write_int(record + offset, value, 4)
            ee.call(0x22D030, record, 1, left)
            run.leaves(SimpleNamespace(m_health=1, m_super=0), left, 99)
            self.assertEqual(ee.word(record + 0x48), run.m_points)
            self.assertEqual(ee.call(0x22D500, run.m_points), run.rank())
        ee.m_stubs = {}

    def _limit(self, *_):
        self.m_ee.m_floats[0] = struct.unpack('<I', struct.pack(
            '<f', 99.0))[0]
        return 0

    def test_the_prizes(self):
        """0x22CC10 with the same luck."""
        ee, out = self.m_ee, self.m_ee.allocate(0x40)
        for rank in range(5):
            for seed in range(20):
                luck = random.Random(seed)
                ee.m_stubs = {0x190450: lambda *_: luck.randrange(100) << 5}
                ee.call(0x22CC10, rank, out)
                run = run_of(1, 100 * rank)
                run.m_chooser = random.Random(seed)
                self.assertEqual([ee.word(out + 4 * index)
                                  for index in range(7)], run.prizes())
        ee.m_stubs = {}

    def test_the_words_of_the_challenge(self):
        self.assertEqual(self._at(0x4FA370, '<4h'), (0, 0, 213, 32))
        self.assertEqual(self._at(0x4FA378, '<4h'), (0, 32, 152, 32))
        for index, text in enumerate((*CHALLENGE, 'Yes', 'No')):
            place = self.m_ee.word(0x4FC238 + 4 * index)
            self.assertEqual(self.m_ee.read(place, len(text)).decode(), text)

    def test_every_prize_has_a_use(self):
        known = {0, 1, 2, *HEALTHS, *SUPERS, *POWERS, *FROM_CARDS}
        self.assertEqual(known, set(range(19)))
        self.assertEqual((SURVIVING, SURVIVES[9]), (17, 19))


if __name__ == '__main__':
    unittest.main()
