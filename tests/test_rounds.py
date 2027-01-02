"""Gauges, large words and rounds, alone and beside a supplied ELF."""
import math
import os
from pathlib import Path
import random
import struct
from types import SimpleNamespace
import unittest

from arika.fight.fight_screen import (
    COMBO, DIGITS, DRAW, FACES, FINAL, FIRST, GLOW, KNOCKOUT, LENGTHS, PANEL,
    PERFECT, REVERSAL, ROUND, TIME_UP, TOLD_FOR, WAKES, WINNER,
    c_challenger_words, c_gauges, c_words, clock, in_a_row, name_letters)
from arika.fight.rounds import (
    CHEER, FIGHT, NOBODY, OVER, c_rounds, c_tally)
from arika.fight.skills import c_skills
from arika.screens.native_card_data import FIGHTERS

TELLS = [skills.tells() for skills in (c_skills(system=names) for names in (
    ('assault style',), ('omega charge',), ('enhanced force',),
    ('assault style', 'omega charge'), ('assault style', 'enhanced force'),
    ('omega charge', 'enhanced force')))]
SLOW, SLOWER = 150, 240                 # frames after a knockout
ELF = os.environ.get('SDBZ_EU_BETA_ELF')


class c_stand_in(SimpleNamespace):
    def beaten(self):
        return self.m_health <= 0


def fighters():
    return [c_stand_in(
        m_moves=SimpleNamespace(m_number=number, m_bars=4), m_health=250,
        m_bars=4, m_skills=c_skills(),
        m_ki=80.0, m_most_ki=80.0, m_super=0, m_news=[], m_held=False,
        m_counts=True) for number in (1, 2)]


def play(rounds, health, frames=2000, pair=None):
    """One round; yields after each frame until the next should begin."""
    pair, fought = pair or fighters(), 0
    rounds.begin(pair)
    for _frame in range(frames):
        if pair[0].m_counts:
            for fighter, value in zip(pair, health(fought)):
                fighter.m_news = [('hurt', fighter.m_health, 0)] if (
                    value < fighter.m_health) else []
                fighter.m_health = value
            fought += 1
        rounds.step()
        yield pair
        if rounds.m_next:
            return


def finish(rounds, *health):
    for _pair in play(rounds, lambda _frame: health):
        pass


class c_round_tests(unittest.TestCase):
    def test_buttons_wait_for_the_words(self):
        rounds, pair = c_rounds(), fighters()
        rounds.begin(pair)
        self.assertEqual(rounds.dark(), 1)
        for _frame in range(LENGTHS[ROUND]):
            self.assertTrue(pair[0].m_held)
            self.assertEqual(rounds.m_left, 60)
            rounds.step()
        rounds.step()
        self.assertEqual((rounds.m_phase, pair[0].m_held, rounds.dark()),
                         (FIGHT, False, 0))

    def test_a_knockout(self):
        rounds, moved = c_rounds(), 0
        for pair in play(rounds, lambda _frame: (90, 0)):
            if rounds.m_phase == OVER and rounds.m_age == 0:
                self.assertEqual(rounds.m_words.m_what, KNOCKOUT)
                self.assertEqual([one.m_held for one in pair], [False, True])
                self.assertEqual(rounds.m_slow, SLOW)
            moved += rounds.m_phase == OVER and rounds.moves()
        self.assertEqual(moved, 270 - SLOW // 2)
        self.assertEqual((rounds.m_wins, rounds.m_before), ([1, 0], 1))

    def test_some_blows_are_shown_longer(self):
        rounds, pair = c_rounds(), fighters()
        for _pair in play(rounds, lambda _frame: (250, 250), 200, pair):
            pass
        pair[1].m_health, pair[1].m_news = 0, [('hurt', 9, 0x10)]
        rounds.step()
        self.assertEqual((rounds.m_slow, rounds.m_words.m_what),
                         (SLOWER, PERFECT))

    def test_time_and_draws(self):
        for health, words, wins in (((9, 8), TIME_UP, [1, 0]),
                                    ((9, 9), DRAW, [1, 1]),
                                    ((0, 0), DRAW, [1, 1])):
            rounds, said = c_rounds(0.5), set()
            for _pair in play(rounds, lambda _frame: health):
                said.add(rounds.m_words.m_what)
            self.assertEqual((said, rounds.m_wins), ({ROUND, words}, wins))

    def test_without_a_clock(self):
        rounds = c_rounds(None)
        for _pair in play(rounds, lambda _frame: (9, 9), 9000):
            pass
        self.assertEqual(rounds.m_phase, FIGHT)

    def test_a_match_and_the_next(self):
        rounds = c_rounds()
        finish(rounds, 5, 0)
        finish(rounds, 0, 5)
        rounds.begin(fighters())
        self.assertEqual(rounds.m_words.m_value, FINAL)
        seen = set()
        for _pair in play(rounds, lambda _frame: (5, 0)):
            seen.add((rounds.m_phase, rounds.m_words.m_what))
            if rounds.m_phase == CHEER:
                self.assertEqual(rounds.won(), 0)
        self.assertIn((CHEER, WINNER), seen)
        self.assertEqual((rounds.m_wins, rounds.m_before), ([0, 0], 0))

    def test_the_last_picture_stays_for_the_results(self):
        rounds, pair = c_rounds(wins=1), None
        rounds.m_tally = tally = c_tally()
        for pair in play(rounds, lambda _age: (250, 0)):
            pass
        self.assertTrue(rounds.stays())
        self.assertEqual((rounds.m_ended, tally.m_wins), (0, [1, 0]))
        self.assertEqual((rounds.dark(), rounds.m_next), (0.0, False))
        rounds.m_goes_on = True
        rounds.step()
        self.assertTrue(rounds.m_next)
        self.assertEqual(rounds.m_wins, [0, 0])
        for pair in play(rounds, lambda _age: (0, 0), pair=fighters()):
            if rounds.m_next:
                break
        self.assertTrue(rounds.m_next)          # a draw has no results
        self.assertEqual((tally.m_wins, tally.m_draws), ([1, 0], 1))

    def test_nobody_may_win(self):
        rounds = c_rounds()
        finish(rounds, 0, 0)
        rounds.begin(fighters())
        self.assertEqual(rounds.m_words.m_value, FINAL)
        for _pair in play(rounds, lambda _frame: (0, 0)):
            if rounds.m_phase == CHEER:
                self.assertEqual((rounds.won(), rounds.m_words.m_what),
                                 (NOBODY, DRAW))

    def test_the_super_gauge_is_kept(self):
        rounds, pair = c_rounds(), fighters()
        for _pair in play(rounds, lambda _frame: (5, 0), pair=pair):
            pair[1].m_super = 77
        after = fighters()
        rounds.begin(after)
        self.assertEqual([one.m_super for one in after], [0, 77])

    def test_news_go_to_the_side_they_are_about(self):
        rounds, pair = c_rounds(), fighters()
        rounds.begin(pair)
        pair[1].m_news = [('hits', 3), ('combo', 4)]
        pair[0].m_news = [('first', 30)]
        rounds.step(moved=False)
        self.assertEqual(rounds.m_gauges[0].m_messages, [])
        rounds.step()
        left, right = rounds.m_gauges
        self.assertEqual([one['what'] for one in left.m_messages],
                         [FIRST, COMBO][-len(left.m_messages):])
        self.assertEqual(left.m_count['value'], 3)
        self.assertEqual((right.m_messages, right.m_count), ([], None))


class c_screen_tests(unittest.TestCase):
    def test_every_fighter_has_a_face(self):
        self.assertEqual(FACES[1], ('dis/d01/d01t0301.pix', 0))
        self.assertEqual(FACES[30], ('dis/d01/d01t0309.pix', 64))
        self.assertEqual(len(FACES), 18)

    def test_the_clock(self):
        self.assertEqual([one.x for one in clock(60.0)[2:]], [231, 256])
        self.assertEqual(len(clock(9.5)), 6)
        self.assertEqual(len(clock(None)), 3)

    def test_lost_health_falls_after_a_while(self):
        gauges = c_gauges(0, 1, 3)
        gauges.step(100, 1, 0, [('hurt', 250)])
        for _frame in range(30):
            gauges.step(100, 1, 0)
        self.assertEqual(gauges.m_shown, 1)
        gauges.step(100, 1, 0, [('free',)])
        for _frame in range(200):
            gauges.step(100, 1, 0)
        self.assertEqual(gauges.m_shown, 0.4)


@unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
class c_original_tests(unittest.TestCase):
    def setUp(self):
        from rounds_oracle import c_native_screen
        self.m_native = c_native_screen(Path(ELF).read_bytes())

    def _equal(self, theirs, ours, where):
        def order(one):
            return one.picture, round(one.z, 1), one.rect, round(one.x)
        theirs, ours = (sorted(side, key=order) for side in (theirs, ours))
        self.assertEqual([one.rect for one in theirs],
                         [one.rect for one in ours], where)
        for one, two in zip(theirs, ours):
            # The lost health is cut to whole points of rounded numbers.
            near = 1.05 if one.rect[0] == 87 else 0.05
            for left, right in zip(
                    (*one[1:6], *(100 * part for part in one.color)),
                    (*two[1:6], *(100 * part for part in two.color))):
                self.assertAlmostEqual(left, right, delta=near, msg=where)
            if one.angle is not None:
                self.assertAlmostEqual(math.remainder(
                    one.angle - two.angle, 2 * math.pi), 0, 3, where)

    def test_words(self):
        for what, value, ours in (
                (ROUND, 0, 0), (ROUND, 3, 3), (ROUND, -1, FINAL),
                (KNOCKOUT, 0, 0), (KNOCKOUT, -1, 1), (DRAW, 0, 0),
                (PERFECT, -1, 1), (TIME_UP, 0, 0), (WINNER, 0, 0)):
            words = c_words(what, ours)
            frames = self.m_native.words(what, value)
            self.assertEqual(len(frames), LENGTHS[what] + 1)
            for frame, theirs in enumerate(frames[:-1]):
                self._equal(theirs, words.sprites(), (what, value, frame))
                words.step()

    def test_gauges(self):
        for seed in range(3):
            chance = random.Random(seed)
            native, wins = self.m_native, chance.choice((1, 2, 3))
            bars = [chance.randint(3, 6) for _side in range(2)]
            native.__init__(Path(ELF).read_bytes())
            native.begin(bars, wins)
            sides = [c_gauges(index, 0, count)
                     for index, count in enumerate(bars)]
            values, seconds = [[250, 1.0, 0], [250, 1.0, 0]], 11.5
            for frame in range(300):
                for index, (value, gauges) in enumerate(zip(values, sides)):
                    news = []
                    if chance.random() < 0.03:
                        news.append(('hurt', value[0]))
                        value[0] = max(0, value[0] - chance.randint(1, 40))
                    if chance.random() < 0.03:
                        news.append(('free',))
                    if chance.random() < 0.02:
                        news.append(('hits', chance.randint(2, 120)))
                        gauges.count(news[-1][1])
                    if chance.random() < 0.02:
                        what = chance.choice((COMBO, FIRST, REVERSAL, WAKES))
                        news.append((what, chance.choice(TELLS) if (
                            what == WAKES) else chance.randint(2, 120)))
                        gauges.say(*news[-1])
                    if chance.random() < 0.01 and gauges.m_wins < wins:
                        news.append(('won',))
                        gauges.m_wins += 1
                    value[1] = max(0.0, min(1.0, value[1] + chance.uniform(
                        -0.05, 0.05)))
                    value[2] = max(0, min(240, value[2] + chance.randint(
                        -2, 5)))
                    gauges.step(*value, news)
                    native.tell(index, news)
                seconds, = struct.unpack('<f', struct.pack(
                    '<f', max(0, seconds - 1 / 60)))
                theirs = native.gauges([
                    (health / 250, ki, power / 240)
                    for health, ki, power in values], seconds)
                ours = clock(seconds) + sides[0].sprites(wins) + (
                    sides[1].sprites(wins))
                self._equal(
                    [one for one in theirs if one.picture in (
                        DIGITS, PANEL, GLOW)],
                    [one for one in ours if one.wide], (seed, frame))

    def test_a_new_challenger(self):
        words = c_challenger_words()
        frames = self.m_native.challenger()
        for frame, theirs in enumerate(frames):
            words.step()
            self._equal(theirs, words.sprites(), frame)
        self.assertEqual(words.m_age, TOLD_FOR)

    def test_wins_in_a_row(self):
        self.m_native.begin([3, 3], 2)
        for count in (0, 1, 9, 10, 47, 111, 199):
            for side in range(2):
                self.m_native.in_a_row(count, side)
                theirs = [one for one in self.m_native.gauges(
                    [(1.0, 1.0, 0.0)] * 2, 60.0) if (
                        one.picture == DIGITS and one.y > 60)]
                self._equal(theirs, in_a_row(count, side), (count, side))

    def test_names(self):
        for name in (*FIGHTERS.values(), 'Twist.', 'ABCDEFGHIJKLMNOP',
                     '\u609f\u7a7a', 'A\u609fB\u7a7aC\u609fD\u7a7aEF'):
            for side in range(2):
                theirs = self.m_native.name(side, name)
                ours = name_letters(side, name)
                self.assertEqual([one[3] for one in theirs],
                                 [one[4] for one in ours])
                for one, two in zip(theirs, ours):
                    for a, b in zip(one[:3], two[1:4]):
                        self.assertAlmostEqual(a, b, 3)
        for number, name in FIGHTERS.items():
            text = self.m_native.m_ee.call(0x2D1AF0, number)
            self.assertEqual(self.m_native._text(text), name)

    def test_the_judge(self):
        """The game needs one frame more until the first words appear."""
        words = {11: None, 0: ROUND, 1: KNOCKOUT, 2: DRAW, 3: PERFECT,
                 4: TIME_UP}
        phases = {3: 'begin', 4: 'begin', 5: 'fight', 7: 'over', 8: 'wait',
                  9: 'fade'}

        def after(*health):
            return lambda frame: (250, 250) if frame < 50 else health
        for health, more in (
                (after(100, 0), {}), (after(0, 250), {}), (after(0, 0), {}),
                (after(9, 8), dict(seconds=2)), (after(9, 9), dict(seconds=2)),
                (after(0, 7), dict(wins=(1, 0), before=1))):
            theirs = list(self.m_native.play(health, **more))
            rounds = c_rounds(float(more.get('seconds', 60)))
            rounds.m_wins = list(more.get('wins', (0, 0)))
            rounds.m_before = more.get('before', 0)
            start, ours = tuple(rounds.m_wins), []
            for pair in play(rounds, health):
                said = None if rounds.m_words.done() else rounds.m_words.m_what
                ours.append((
                    rounds.m_phase, tuple(int(not one.m_held) for one in pair),
                    pair[0].m_counts, said, tuple(
                        gauges.m_wins - before for gauges, before in zip(
                            rounds.m_gauges, start))))
            theirs = [(phases[step], free, counts, words[said], marks)
                      for step, free, counts, said, marks in theirs]

            def changes(frames):
                """When each part becomes what it is, from the fight on."""
                begin = next(index for index, frame in enumerate(frames)
                             if frame[0] == FIGHT)
                return [(index - begin, part, frame[part])
                        for index, frame in enumerate(frames) if index > begin
                        for part in range(5)
                        if frame[part] != frames[index - 1][part]]
            left, right = changes(theirs), changes(ours)
            self.assertEqual([one[1:] for one in left],
                             [one[1:] for one in right])
            for one, two in zip(left, right):
                self.assertLessEqual(abs(one[0] - two[0]), 1, (one, two))
            self.assertEqual(self.m_native.m_wins, tuple(rounds.m_wins))


if __name__ == '__main__':
    unittest.main()
