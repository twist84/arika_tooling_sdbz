"""The original game: opponents, skill, continuing and the last screen."""
import os
import random
from pathlib import Path
from types import SimpleNamespace
import unittest

from arika.fight.computer import c_computer
from arika.rules import CONTINUED, LEAST, LOST_ROUND, MOST, WON_MATCH
from arika.fight.game import (
    LEVELS, OTHER, OVER, RETRY, c_continue, c_credits, c_game_over, c_rating,
    c_run)
from arika.fight.native_game_data import OPPONENTS, RUNS, STRONGER
from arika.screens.native_select_flow import c_native_select_flow
from arika.fight.native_speech_data import LINES

ELF = os.environ.get('SDBZ_EU_BETA_ELF')


class c_run_tests(unittest.TestCase):
    def test_all_runs_end_with_the_same_opponent(self):
        self.assertEqual(set(RUNS), set(LINES))
        for number, runs in RUNS.items():
            self.assertEqual(len(runs), 8)
            for opponents, stages in runs:
                self.assertEqual(len(set(opponents)), OPPONENTS)
                self.assertEqual((opponents[-1], stages[-1]), (22, 7))
                self.assertTrue(set(opponents) <= set(RUNS))

    def test_from_the_first_to_the_last(self):
        run, met = c_run(1, chooser=random.Random(3)), []
        while not run.over():
            match = run.match()
            self.assertIs(match['run'], run)
            self.assertEqual(run.last(), len(met) == OPPONENTS - 1)
            met.append((match['fighters'][1], match['stage']))
            run.won()
        self.assertIn(tuple(zip(*met)), RUNS[1])

    def test_another_fighter_meets_the_same_opponents(self):
        run = c_run(1, chooser=random.Random(3))
        run.won()
        before = run.match()
        run.goes_on()
        run.become(before['fighters'][1], 0)
        after = run.match()
        self.assertEqual(after['fighters'], [before['fighters'][1]] * 2)
        self.assertEqual(after['costumes'], [0, 1])
        self.assertEqual(after['stage'], before['stage'])

    def test_some_are_stronger(self):
        lot, found = random.Random(1), [0] * OPPONENTS
        for _run in range(2000):
            for place, strong in enumerate(c_run(1, chooser=lot).m_strong):
                found[place] += strong
        for count, chance in zip(found, STRONGER):
            self.assertAlmostEqual(count / 20, chance, delta=4)

    def test_the_ladder_goes_on_where_it_was(self):
        run = c_run(4, chooser=random.Random(5))
        run.won()
        run.won()
        flow = c_native_select_flow(run=run, choose=False)
        self.assertEqual(flow.m_screen.m_faces[:3], [
            *run.m_opponents[:2], 0])
        for _frame in range(400):
            flow.step(('start',))
            if flow.m_state == 'done':
                break
        self.assertEqual(flow.m_result, 'match')
        self.assertEqual(flow.match(), run.match())


class c_rating_tests(unittest.TestCase):
    def test_the_computer_follows_it(self):
        rating = c_rating(LEVELS[2])
        fighter = SimpleNamespace(m_moves=SimpleNamespace(m_number=1))
        computer = c_computer(fighter, 3, rating=rating)
        rating.begin_match(True)
        rating.begin_round()
        rating.step()
        self.assertEqual(computer.m_skill, (LEAST[4] + 50) // 10)
        for _frame in range(5990):
            rating.step()
        self.assertEqual(computer.m_skill, (LEAST[4] + 50 + 9) // 10)

    def test_a_round_after_a_defeat_is_easier(self):
        rating = c_rating(1)
        rating.add(100)
        rating.won()
        rating.goes_on(1)
        rating.begin_match()
        now = rating.m_now
        for less in (20, 0):
            rating.begin_round()
            rating.step()
            self.assertEqual(rating.m_skill, (now - less) // 10)


class c_screen_tests(unittest.TestCase):
    def answer(self, downs, hurry=False):
        menu, rises, whites = c_continue(), 0, []
        for frame in range(400):
            pressed = ['down'] if 20 <= frame < 20 + downs else (
                ['confirm'] if frame == 40 else ['start'] if (
                    hurry and frame > 60) else [])
            menu.step(pressed)
            rises += menu.m_rises
            whites.append(menu.m_white)
            if menu.m_result is not None:
                return menu.m_result, rises, any(whites), frame
        self.fail('it never ends')

    def test_the_answers(self):
        self.assertEqual(self.answer(0)[:3], (RETRY, 1, True))
        self.assertEqual(self.answer(1)[:3], (OTHER, 1, True))
        self.assertEqual(self.answer(2)[:3], (OVER, 0, False))
        self.assertEqual(self.answer(3)[0], RETRY)      # around
        self.assertLess(self.answer(0, True)[3], self.answer(0)[3] - 90)

    def test_what_it_says(self):
        menu = c_continue()
        for _frame in range(10):
            menu.step()
        self.assertEqual([one[4] for one in menu.letters()
                          if one[0] == 'text'],
                         ['Retry', 'Character Select', 'Complete'])

    def test_the_credits_roll_and_stop(self):
        some, all_names = c_credits(), c_credits(set(RUNS))
        self.assertEqual(len(all_names.m_rows) - len(some.m_rows), 4)
        seen, last = set(), []
        while not some.m_over:
            some.step()
            lines = some.letters()
            seen.update(one[4] for one in lines)
            last = lines if some.m_left is None else last
        self.assertEqual(seen, {row[2] for row in some.m_rows if row})
        self.assertEqual([one[2] for one in last if one[5][0]], [192, 224])
        self.assertAlmostEqual(some.m_age, some.m_lasts + 60, delta=2)

    def test_a_button_ends_the_credits(self):
        credits = c_credits()
        for frame in range(1, 999):
            credits.step(['start'] if frame == 300 else [])
            if credits.m_over:
                break
        self.assertEqual(frame, 315)

    def test_game_over(self):
        for button_at, lasts in ((None, 505), (100, 116)):
            screen = c_game_over()
            for frame in range(1, 999):
                screen.step(['start'] if frame == button_at else [])
                if screen.m_over:
                    break
            self.assertAlmostEqual(frame, lasts, delta=1)
            self.assertEqual(screen.shade(), 1.0)
        self.assertEqual(len(c_game_over().sprites()), 1)


@unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
class c_original_game_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from stage_break_oracle import c_break_oracle
        cls.m_ee = c_break_oracle(Path(ELF).read_bytes())

    def test_the_tables(self):
        ee = self.m_ee
        half = lambda at, count: tuple(
            (value ^ 0x8000) - 0x8000 for value in (int.from_bytes(
                ee.read(at + 2 * index, 2), 'little')
                for index in range(count)))
        self.assertEqual(half(0x474D10, 8), LEAST)
        self.assertEqual(half(0x474D20, 8), MOST)
        self.assertEqual(half(0x474D30, 11), CONTINUED)
        self.assertEqual(half(0x4F7D60, 4), LOST_ROUND)
        self.assertEqual(half(0x4F7D58, 4), WON_MATCH)
        self.assertEqual(tuple(
            ee.word(0x4CBA80 + 4 * index) for index in range(4)), LEVELS)
        self.assertEqual(tuple(
            ee.word(0x4B24A0 + 4 * index) for index in range(7)), STRONGER)
        for number, runs in RUNS.items():
            for row, pair in enumerate(runs):
                for at, ours in zip((0x4B2770, 0x4B2E40), pair):
                    self.assertEqual(tuple(ee.read(
                        at + 56 * number + 7 * row, 7)), ours)

    def test_the_lines_of_the_credits(self):
        import struct
        from arika.screens.native_credits_data import ROWS
        for index, row in enumerate(ROWS):
            kind, size, at = struct.unpack(
                '<IfI', self.m_ee.read(0x4D6670 + 12 * index, 12))
            if not at:
                self.assertIsNone(row)
                continue
            text = row[2].encode('shift_jis')
            self.assertEqual(self.m_ee.read(at, len(text) + 1), text + b'\0')
            self.assertEqual((kind, round(size, 2)), row[:2])

    def test_the_rating(self):
        """The game's own functions beside ours, in any order."""
        ee, lot = self.m_ee, random.Random(9)
        ee.m_stubs[0x32A510] = lambda *_: 0
        ee.m_stubs[0x32A5E0] = lambda *_: 1             # the original game
        ee.m_stubs[0x3EB240] = ee.m_stubs[0x3EBA80] = lambda *_: 0
        strong, luck = [0], []
        ee.m_stubs[0x3EC3C0] = lambda *_: strong[0]
        ee.m_stubs[0x190450] = lambda *_: luck.pop(0)

        class c_luck:
            """The same draws for ours: a chance, then one of four."""
            def random(self):
                return luck_of[0]

            def choice(self, values):
                return values[luck_of[1]]
        luck_of = [0.0, 0]
        for level in range(1, 9):
            at, ours = ee.allocate(64), c_rating(level, c_luck())
            ee.call(0x1C9790, at, level)
            for _turn in range(300):
                what = lot.choice(('match', 'round', 'add', 'lost', 'won',
                                   'goes on') + ('step',) * 6)
                draw, chance = lot.randrange(4), lot.choice((0.01, 0.6))
                luck_of[:] = chance, draw
                if what == 'match':
                    strong[0] = lot.randrange(2)
                    ee.call(0x1C9830, at)
                    ours.begin_match(bool(strong[0]))
                elif what == 'round':
                    ee.call(0x1C9930, at)
                    ours.begin_round()
                elif what == 'add':
                    points, function = lot.choice((
                        (1, 0x1C9AE0), (3, 0x1C9AF0), (2, 0x1C9B00),
                        (1, 0x1C9B10), (3, 0x1C9B20)))
                    ee.call(function, at)
                    ours.add(points)
                elif what == 'lost':
                    luck[:] = [draw << 5]
                    ee.call(0x1C9B30, at)
                    ours.lost_round()
                elif what == 'won':
                    luck[:] = [int(chance * 0x7FFF), draw << 5]
                    ee.call(0x1C9C20, at)
                    ee.call(0x1C9820, at)
                    ours.won()
                elif what == 'goes on':
                    times = lot.randrange(1, 14)
                    ee.call(0x1C9B90, at, times)
                    ours.goes_on(times)
                else:
                    for _frame in range(lot.choice((1, 1, 5))):
                        ee.call(0x1C9960, at)
                        ours.step()
                    skill = int.from_bytes(ee.read(at + 0x14, 2), 'little')
                    self.assertEqual(ours.m_skill, skill, (level, what))
                now = int.from_bytes(ee.read(at + 0x12, 2), 'little',
                                     signed=True)
                self.assertEqual(ours.m_now, now, (level, what))


if __name__ == '__main__':
    unittest.main()
