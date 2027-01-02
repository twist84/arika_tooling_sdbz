"""Training: the partner, the numbers, the room, and the original beside it."""
import os
from pathlib import Path
import struct
import unittest

from arika.stage.crates import (
    BOX, CENTRAL, DOTTED, NONE, PILLAR, STAND, crate_of, crates)
from arika.fight.fight import c_fight, needed
from arika.fight.pause import (
    GOES_ON, MENU, SELECT, STATUS_ROWS, TRAINING_ROWS, _c_crates_page,
    _c_status_page, _c_training_page, c_training_pause)
from arika.fight.computer import GUARDED, HIT
from arika.fight.training import (
    AFTER_ESCAPE, AFTER_GUARD, AFTER_HIT, AFTER_RISING, ALWAYS, ARROWS,
    EMPTY, ENDLESS, ESCAPE_WAYS, ESCAPING, GUARDING, HARD, HEALTH,
    HEAVY, LIGHT, LIGHTLY, MOST_ROWS, MOST_SUPER, NEVER, NOTHING, PLAYER,
    PRESSED, QUIET, RANDOM, RECORD, RISE_WAYS, RISING, ROWS, STAGE, SUPER,
    SUPERS, ULTIMATE, ULTIMATES, c_counts, c_history, c_partner, c_training,
    c_training_rounds)
from test_computer import pair
from test_fight import read_files

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
DATA = os.environ.get('SDBZ_EU_BETA_DATA')
DOWNS = ('down',)


def partner(**does):
    fighters = pair(ranks=(None, None))
    training = c_training()
    training.update(does)
    fighters[1].m_computer = c_partner(fighters[1], training, lambda: 0)
    return fighters[1], training


class c_partner_tests(unittest.TestCase):
    def _after(self, state, now=0, **does):
        fighter, _training = partner(**does)
        one = fighter.m_computer
        one.m_now, one.m_last, fighter.m_state = now, state, now
        return one.step(), one.m_order

    def test_it_stands_there(self):
        for state in (HIT, GUARDED, 79, 38, 5, None):
            self.assertEqual(self._after(state), (0, None))

    def test_each_row_is_for_its_state(self):
        for row, states in ((AFTER_HIT, (HIT,)), (AFTER_GUARD, (GUARDED,)),
                            (AFTER_ESCAPE, (79, 80, 81, 82)),
                            (AFTER_RISING, range(37, 43))):
            for state in (HIT, GUARDED, *range(37, 43), *range(79, 83), 3):
                self.assertEqual(
                    self._after(state, **{row: LIGHTLY})[0],
                    LIGHT if state in states else 0, (row, state))

    def test_what_it_does(self):
        self.assertEqual(self._after(HIT, **{AFTER_HIT: HARD}), (HEAVY, None))
        self.assertEqual(self._after(HIT, 39, **{AFTER_HIT: HARD}), (0, None))
        for what, kinds in ((SUPER, SUPERS), (ULTIMATE, ULTIMATES)):
            self.assertEqual(self._after(HIT, **{AFTER_HIT: what}),
                             (0, (kinds[1], 0, LIGHT)))

    def test_guards(self):
        fighter, training = partner()
        one = fighter.m_computer
        self.assertFalse(one.guards())
        one.m_careful = 3
        self.assertTrue(one.guards())
        training[GUARDING] = NEVER
        self.assertFalse(one.guards())
        one.m_careful, training[GUARDING] = 0, ALWAYS
        self.assertTrue(one.guards())
        fighter.m_state = HIT
        self.assertFalse(one.guards())

    def test_ways_out_and_up(self):
        fighter, training = partner()
        one = fighter.m_computer
        for does in range(5):
            training[ESCAPING] = training[RISING] = does
            self.assertEqual(one.escapes(), ESCAPE_WAYS[does])
            self.assertEqual(one.rises(), RISE_WAYS[does])
        training[ESCAPING] = training[RISING] = RANDOM
        found = set(), set()
        for number in range(20):
            one.m_chance = lambda: number << 5
            found[0].add(one.escapes())
            found[1].add(one.rises())
        self.assertEqual(found, ({79, 80, 81, 82}, {38, 39, 40, 41, 42}))

    def test_it_is_hurt_like_a_player(self):
        fighter, _training = partner()
        self.assertTrue(fighter._as_a_player())


class c_rounds_tests(unittest.TestCase):
    def setUp(self):
        self.m_training = c_training()
        self.m_rounds = c_training_rounds(self.m_training)
        self.m_fighters = pair(ranks=(None, None))
        self.m_rounds.begin(self.m_fighters)

    def _step(self, frames=1):
        for _frame in range(frames):
            self.m_rounds.step(True)
            for fighter in self.m_fighters:
                fighter.m_news = []

    def test_it_begins_at_once_and_never_ends(self):
        self.assertTrue(self.m_rounds.moves())
        self._step(9000)
        self.assertTrue(self.m_rounds.moves())
        self.assertIsNone(self.m_rounds.m_winner)
        self.assertIsNone(self.m_rounds.m_left)

    def test_nobody_is_knocked_out(self):
        other = self.m_fighters[1]
        other.lose(9999)
        self.assertEqual(other.m_health, 1)

    def test_health_comes_back(self):
        other = self.m_fighters[1]
        other.lose(60)
        self._step(QUIET)
        self.assertEqual(other.m_health, HEALTH - 60)
        self._step(19)
        self.assertLess(other.m_health, HEALTH)
        self._step(3)
        self.assertEqual(other.m_health, HEALTH)

    def test_the_numbers(self):
        other = self.m_fighters[1]
        other.lose(12)
        self._step()
        other.lose(7)
        other.m_news.append(('free',))
        self._step()
        counts = self.m_rounds.m_counts
        self.assertEqual((counts.m_one, counts.m_most, counts.m_all,
                          counts.m_most_all), (7, 12, 19, 19))
        self.m_fighters[0].lose(50)             # one's own do not count
        self._step()
        self.assertEqual(counts.m_most, 12)
        self.m_rounds.reset()
        self.assertEqual(self.m_rounds.m_counts.m_most, 0)

    def test_a_record_blinks(self):
        counts = c_counts()
        counts.hit(5)
        colors = set()
        for _frame in range(40):
            counts.step()
            colors.add(counts.letters()[1][5])
        self.assertEqual(len(colors), 2)
        self.assertIn(RECORD, colors)
        self.assertNotEqual(counts.letters()[1][5], RECORD)

    def test_the_gauges(self):
        one = self.m_fighters[0]
        one.spend(80)
        self.assertEqual(one.m_super, MOST_SUPER - 80)
        self._step()
        self.assertGreater(one.m_super, MOST_SUPER - 80)
        self.m_training['super'] = self.m_training['ki'] = ENDLESS
        self.m_rounds.tell()
        self.m_rounds.fill_super()
        ki = one.m_ki
        one.spend(80)
        one.pay(30)
        self.assertEqual((one.m_super, one.m_ki), (MOST_SUPER, ki))
        self.m_training['super'] = EMPTY
        self.m_rounds.tell()
        self.m_rounds.fill_super()
        self._step(5)
        self.assertEqual(one.m_super, 0)

    def test_what_is_shown(self):
        self.m_rounds.m_history.step(0)
        self.m_rounds.m_history.step(LIGHT)
        shown = []
        for display in range(4):
            self.m_training['display'] = display
            shown.append(len(self.m_rounds.letters()))
        self.assertEqual(shown, [4, 3, 1, 0])

    def test_the_history(self):
        history = c_history()
        for held in (0, 8, 8, 8 | LIGHT, 0, 6):
            history.step(held)
        self.assertEqual(history.m_rows, [8, 8 | LIGHT, 0, 6])
        self.assertEqual([one[2] for one in history.letters()],
                         [27.0, 51.0, 51.0, 99.0])
        for turn in range(50):
            history.step(turn % 2)
        self.assertEqual(len(history.m_rows), MOST_ROWS)


class c_pause_tests(unittest.TestCase):
    def setUp(self):
        self.m_training, self.m_told = c_training(), []
        self.m_menu = c_training_pause(
            (1, 2), self.m_training, self.m_told.append)
        self.press()

    def press(self, *names, frames=25):
        for name in names or ('',):
            for frame in range(frames):
                self.m_menu.step((name,) if name and frame == 0 else ())

    def page(self):
        return type(self.m_menu.m_manager.m_page)

    def texts(self):
        return [one[4] for one in self.m_menu.draw() if one[0] == 'text']

    def test_the_rows(self):
        self.assertIs(self.page(), _c_training_page)
        self.assertEqual(len(TRAINING_ROWS), 12)
        for row in TRAINING_ROWS:
            self.assertIn(row['label'], self.texts())

    def test_values_change(self):
        self.press(*DOWNS * 5, 'right', 'down', 'right', 'right')
        self.assertEqual((self.m_training['super'], self.m_training['ki']),
                         (ENDLESS, ENDLESS))
        self.assertEqual(self.m_told, ['super', 'ki'])

    def test_a_reset(self):
        self.press('down', 'confirm')
        self.assertEqual(self.m_told, ['reset'])
        self.assertIs(self.page(), _c_training_page)

    def test_a_player_has_no_status(self):
        self.press(*DOWNS * 2, 'right', 'down', 'confirm')
        self.assertEqual(self.m_training['opponent'], PLAYER)
        self.assertIs(self.page(), _c_training_page)

    def test_the_status(self):
        self.press(*DOWNS * 3, 'confirm')
        self.assertIs(self.page(), _c_status_page)
        self.assertIn('Movement After Knockdown', self.texts())
        self.press('right', *DOWNS * 4, 'right')        # after no block
        self.assertEqual(self.m_training[AFTER_HIT], LIGHTLY)
        self.assertEqual(self.m_training[AFTER_ESCAPE], NOTHING)
        self.press('up', 'right', 'down', 'right')
        self.assertEqual(self.m_training[AFTER_ESCAPE], LIGHTLY)
        self.press(*DOWNS * 3, 'confirm')
        self.assertIs(self.page(), _c_training_page)

    def test_the_obstacles(self):
        self.press(*DOWNS * 7, 'confirm')
        self.assertIs(self.page(), _c_crates_page)
        self.press('down', 'right')                     # without any: nothing
        self.assertEqual(self.m_training['shape'], BOX)
        self.press('up', 'right', 'down', 'right', 'down', 'right')
        self.assertEqual(self.m_training.crates(), {'bm00_In1'})
        self.assertIn('Medium', self.texts())
        self.press('cancel', 'cancel')
        self.assertTrue(self.m_menu.done())
        self.assertEqual(self.m_told[-1], 'crates')

    def test_the_ways_out(self):
        for downs, result in ((9, SELECT), (10, MENU)):
            self.setUp()
            self.press(*DOWNS * downs, 'confirm', 'up', 'confirm')
            self.assertEqual(self.m_menu.m_result, result)
        for keys in (('cancel',), ('start',), ('up', 'confirm')):
            self.setUp()
            self.press(*keys)
            self.assertEqual(self.m_menu.m_result, GOES_ON)


class c_crates_tests(unittest.TestCase):
    def test_which_are_there(self):
        self.assertEqual(crates(NONE, STAND, 3), frozenset())
        self.assertEqual(crates(CENTRAL, BOX, 3), {'ag00_In1'})
        self.assertEqual([len(crates(DOTTED, shape, 0)) for shape in (
            BOX, PILLAR, STAND)], [9, 5, 3])
        self.assertNotIn('ct00_In1', crates(DOTTED, STAND, 0))

    def test_a_node_and_what_it_belongs_to(self):
        names, parents = ['STAGE', 'at00_In3', '_1at00B'], {2: 1, 1: 0}
        self.assertEqual(crate_of(names, parents, 2), 'at00_In3')
        self.assertIsNone(crate_of(names, parents, 0))


@unittest.skipUnless(DATA, 'needs the files of the EU beta')
class c_room_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m_files = read_files(needed(STAGE, (1, 2)))

    def setUp(self):
        self.m_training = c_training()
        self.m_fight = c_fight(self.m_files, STAGE, (1, 2),
                               training=self.m_training)

    def _heights(self):
        return [round(one.m_position[1]) for one in self.m_fight.m_fighters]

    def test_it_is_empty_until_asked(self):
        floor = self._heights()
        self.assertEqual(self.m_fight.m_walls.m_crates, frozenset())
        self.m_training.update(spread=CENTRAL, shape=STAND)
        self.m_fight.train('crates')
        self.assertGreater(self._heights()[0], floor[0])
        self.m_training['spread'] = NONE
        self.m_fight.train('crates')
        self.assertEqual(self._heights(), floor)

    def test_a_blow_and_the_answer(self):
        self.m_training[AFTER_HIT] = LIGHTLY
        one, two = self.m_fight.m_fighters
        for _frame in range(3):
            self.m_fight.step((0, 0))
        one.m_position[0] = two.m_position[0] - 8
        one.m_position[2] = two.m_position[2]
        states = []
        for frame in range(120):
            self.m_fight.step((LIGHT if frame == 2 else 0, 0))
            states.append(two.m_state)
        self.assertIn(HIT, states)
        self.assertIn(53, states[states.index(HIT):])
        self.assertGreater(self.m_fight.m_rounds.m_counts.m_most, 0)


@unittest.skipUnless(ELF, 'needs the ELF of the EU beta')
class c_original_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from stage_break_oracle import c_break_oracle
        cls.m_ee = c_break_oracle(Path(ELF).read_bytes())

    def _words(self, place, form):
        return struct.unpack(form, self.m_ee.read(
            place, struct.calcsize(form)))

    def test_the_tables(self):
        for place, ours in ((0x4B39F0, SUPERS), (0x4B3A30, ULTIMATES)):
            found = self._words(place, '<31h')
            self.assertEqual({number: move - 137 for number, move in enumerate(
                found) if move}, ours)
        for index, part in enumerate(PRESSED):
            self.assertEqual(self._words(0x4B3970 + 8 * index, '<4h'), part)
        for index, held in enumerate((1, 2, 4, 8, 5, 6, 9, 10)):
            place = 0x4B3930 + 8 * index
            self.assertEqual(self._words(place, '<4h'), ARROWS[held])
        self.assertEqual(self._words(0x439FD0, '<4f'), RECORD)
        self.assertEqual(self._words(0x4FC850, '<3f'), (27.0, 388.0, 24.0))
        self.assertEqual(self._words(0x3F5F94, '<I')[0], 0x24020000 | STAGE)

    def test_the_ways(self):
        usual = 80, 38                          # set before: 0x1F47D8
        for table, ours in ((0x4C1910, ESCAPE_WAYS), (0x4C11E0, RISE_WAYS)):
            for does, way in enumerate(ours):
                if way is None or way in usual:
                    continue
                target = self._words(table + 4 * does, '<I')[0]
                found = [word & 0xFFFF for word in self._words(target, '<2I')
                         if word >> 21 == 0x24000000 >> 21]
                self.assertIn(way, found, (hex(table), does))

    def test_the_partner(self):
        """0x407D60, in all states and with all choices."""
        ee = self.m_ee
        app, one, brain = (ee.allocate(size) for size in (
            0x4E00, 0x1D00, 0x100))
        ee.write_int(one + 0x528, 1, 4)
        ee.write_int(one + 0x185C, brain, 4)
        fighter, training = partner()
        ours = fighter.m_computer
        for state in (0, 32, 39, 55, 53, 54):
            for last in range(83):
                for does in range(5):
                    for index, row in enumerate(ROWS):
                        training[row] = does
                        ee.write_int(app + 0x3BF0 + 4 * index, does, 4)
                    ee.write_int(one + 0x538, state, 4)
                    ee.write_int(one + 0x53C, last, 4)
                    ee.write_int(brain + 0xAC, 0xFFFFFFFF, 4)
                    ee.write_int(brain + 0xB6, 0, 2)
                    ee.call(0x407D60, app, one)
                    order = ee.word(brain + 0xAC)
                    fighter.m_state = ours.m_now = state
                    ours.m_last = last
                    held = ours.step()
                    self.assertEqual(
                        (held, ours.m_order and ours.m_order[0] + 137,
                         ours.m_last),
                        (ee.read_int(brain + 0xB6, 2),
                         None if order == 0xFFFFFFFF else order,
                         ee.word(one + 0x53C)), (state, last, does))

    def test_the_guard(self):
        """0x1CA310"""
        ee = self.m_ee
        app, one, brain = (ee.allocate(size) for size in (
            0x4E00, 0x1D00, 0x100))
        fighter, training = partner()
        ee.m_stubs = {0x32A510: lambda *_: 0, 0x32A5E0: lambda *_: 4,
                      0x3F1C40: lambda *_: app}
        for state in range(83):
            for does in range(3):
                for careful in (0, 5):
                    ee.write_int(app + 0x3BF4, does, 4)
                    ee.write_int(one + 0x538, state, 4)
                    ee.write_int(brain + 0xA0, careful, 2)
                    training[GUARDING] = does
                    fighter.m_state = state
                    fighter.m_computer.m_careful = careful
                    self.assertEqual(
                        fighter.m_computer.guards(),
                        bool(ee.call(0x1CA310, brain, one) & 0xFF),
                        (state, does, careful))
        ee.m_stubs = {}

    def test_the_names_of_the_rows(self):
        data = Path(ELF).read_bytes()
        for row in (*TRAINING_ROWS, *STATUS_ROWS):
            for text in (row['label'], *row.get('choices', ())):
                if text.isascii():
                    self.assertIn(text.encode(), data, text)


if __name__ == '__main__':
    unittest.main()
