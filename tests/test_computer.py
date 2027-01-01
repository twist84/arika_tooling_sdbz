"""The computer opponent: its scripts, its luck, and the original beside it."""
import os
from pathlib import Path
import random
import unittest

from arika.fight.computer import (
    AHEAD, BACK, CALLS, CAREFUL_FOR, GOES_ON, LENGTHS, SEES,
    c_computer)
from arika.fight.fighter import c_fighter, c_moves, step_match
from arika.fight.fighter_specials import SPECIAL
from arika.fight.native_computer_data import (
    CALLED, CHOICES, DAMAGES, DEFENCES, FOLLOWS, FOLLOW_CHOICES, RISING,
    SCRIPTS, SEEN, SKILLS, STATES)
from arika.fight.native_hit_data import DAMAGE, DEFENCE, HEALTH
from arika.fight.native_special_data import SPECIALS
from test_specials import c_long

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
KINDS = SCRIPTS, FOLLOWS, RISING, SEEN, CALLED


def pair(numbers=(1, 1), ranks=(0, 0), apart=60.0):
    fighters = [c_fighter(c_moves(number, c_long()), (x, 0.0, 0.0))
                for number, x in zip(numbers, (-apart / 2, apart / 2))]
    fighters[0].m_other, fighters[1].m_other = fighters[::-1]
    for fighter, rank in zip(fighters, ranks):
        fighter.begin()
        if rank is not None:
            fighter.m_computer = c_computer(fighter, rank)
    return fighters


class c_script_tests(unittest.TestCase):
    def test_every_script_can_be_read(self):
        """All steps are known, and nothing is behind the last one."""
        for scripts in KINDS:
            for number, ones in scripts.items():
                for script in ones:
                    at, deep = 0, 0
                    while at < len(script):
                        step = script[at]
                        self.assertIn(step, range(25), (number, script))
                        deep += (step == 24) - (step == 23)
                        at += LENGTHS.get(step, 1)
                    self.assertEqual((at, deep), (len(script), 0))
                    self.assertIn(step, (2, 5, 12))

    def test_choices_name_scripts_that_are_there(self):
        for number, rows in CHOICES.items():
            self.assertLess(max(map(max, rows)), len(SCRIPTS[number]))
        for number, ranks in FOLLOW_CHOICES.items():
            self.assertEqual(len(ranks), len(SKILLS))
            for rows in ranks:
                self.assertLess(max(map(max, rows)), len(FOLLOWS[number]))

    def test_the_column_of_a_player_is_the_usual_setting(self):
        self.assertEqual(tuple(row[4] for row in DAMAGES), DAMAGE)
        for number, less in DEFENCES.items():
            self.assertEqual(less[4], DEFENCE.get(number, 0.15))


class c_computer_tests(unittest.TestCase):
    def _run(self, fighters, frames, each=None):
        for frame in range(frames):
            step_match(fighters, (0, 0))
            if each:
                each(frame)

    def test_all_of_them_walk_strike_and_use_their_moves(self):
        for number in SCRIPTS:
            random.seed(number)
            fighters = pair((number, 1), (9, None))
            one, states, kinds = fighters[0], set(), set()

            def look(_frame):
                one.m_super, one.m_ki = 240, one.m_most_ki
                fighters[1].m_health = one.m_health = HEALTH
                states.add(one.m_state)
                if one.m_state == SPECIAL:
                    kinds.add(one.m_kind)
            self._run(fighters, 1800, look)
            self.assertIn(53, states, number)
            self.assertTrue(states & {1, 2, 3, 4}, number)
            self.assertTrue(kinds, number)
            self.assertLessEqual(kinds, {
                kind for kind, _rows in SPECIALS[number]})

    def test_it_waits_for_the_fight_to_begin(self):
        fighters = pair()
        fighters[0].m_held = True
        self.assertEqual([fighters[0].m_computer.step(60.0)
                          for _frame in range(200)], [0] * 200)

    def test_the_buttons_of_a_player_do_nothing(self):
        fighters = pair(ranks=(None, 0))
        fighters[1].m_held = True
        for _frame in range(30):
            step_match(fighters, (0, AHEAD))
        self.assertEqual(fighters[1].m_state, 0)

    def test_more_danger_with_less_health_and_time(self):
        computer = pair()[0].m_computer
        for health, seconds, danger in (
                (250, 60.0, 0), (150, 60.0, 1), (100, 60.0, 2),
                (50, 60.0, 3), (250, 45.0, 1), (250, 29.0, 2),
                (250, 15.0, 3), (250, float('inf'), 0)):
            computer.m_fighter.m_health = health
            computer.m_seconds = seconds
            computer._look()
            self.assertEqual(computer.m_danger, danger, (health, seconds))

    def test_a_skilled_one_guards_more_often(self):
        often = []
        for rank in (0, 9):
            random.seed(1)
            computer = pair(ranks=(rank, None))[0].m_computer
            often.append(sum(computer.guards() for _time in range(500)))
        self.assertGreater(often[1], often[0] + 50)

    def test_after_a_combo_it_is_careful(self):
        one, _two = pair(ranks=(0, None))
        one.m_combo, one.m_state = 3, 36
        one.enter(0)
        self.assertEqual(one.m_computer.m_careful, CAREFUL_FOR)
        self.assertTrue(all(one.m_computer.guards() for _time in range(99)))
        for _frame in range(CAREFUL_FOR):
            one.m_computer.rest()
        self.assertFalse(all(one.m_computer.guards() for _time in range(99)))

    def test_walking_ends_where_something_is_in_the_way(self):
        for way, blocked, goes in (
                (AHEAD, {}, True), (AHEAD, {'m_touched': True}, False),
                (BACK, {'m_touched': True}, True),
                (BACK, {'m_farthest': True}, False),
                (AHEAD, {'m_side': (0,)}, False)):
            one = pair(ranks=(0, None))[0]
            computer = one.m_computer
            computer.m_waits, computer.m_way = True, way
            computer.m_far = 30.0
            for name, value in blocked.items():
                setattr(one, name, value)
            self.assertEqual(computer._walks(), goes, blocked)
            self.assertEqual(computer.m_buttons, way)

    def test_what_should_follow_a_miss_is_left_out(self):
        """It goes on in a string only when the blow met something."""
        one = pair(ranks=(0, None))[0]
        computer = one.m_computer
        for connected, buttons in ((False, 0), (True, 0x100)):
            plan = computer.m_plans[GOES_ON]
            plan.m_script, plan.m_at = (20, 6, 256, 21, 5), 0
            computer.m_kind, computer.m_phase = GOES_ON, 1
            computer.m_flags, computer.m_buttons = 2, 0
            one.m_state, one.m_connected = 53, connected
            computer.m_seen = None
            self.assertEqual(computer.step(60.0), buttons)

    def test_it_may_notice_a_blow(self):
        random.seed(3)
        one, two = pair(ranks=(9, None))
        kinds = set()
        for _time in range(200):
            two.m_state = 53
            two.m_hung = (type('hit', (), {
                'm_flags': 0, 'm_height': 0, 'm_near': 0.0})(),)
            one.m_computer.step(60.0)
            kinds.add(one.m_computer.m_kind)
            if one.m_computer.m_kind == CALLS:
                kinds.add(one.m_computer.m_caller)
        self.assertIn(SEES, kinds)


@unittest.skipUnless(ELF and Path(ELF).is_file(), 'needs SDBZ_EU_BETA_ELF')
class c_original_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m_elf = Path(ELF).read_bytes()

    def _beside(self, numbers):
        from computer_oracle import compare
        for number in numbers:
            kinds = compare(self.m_elf, number, number)
            self.assertGreaterEqual(len(kinds), 4, number)

    def test_the_first_six(self):
        self._beside(tuple(SCRIPTS)[:6])

    def test_the_next_six(self):
        self._beside(tuple(SCRIPTS)[6:12])

    def test_the_last_six(self):
        self._beside(tuple(SCRIPTS)[12:])

    def test_the_tables(self):
        """Choices, scripts and numbers are those of the ELF."""
        import struct
        from arika.motion.actions import c_elf_reader
        reader = c_elf_reader(self.m_elf)
        word = lambda at: struct.unpack('<I', reader.read(at, 4))[0]
        half = lambda at, count: struct.unpack(
            '<%dh' % count, reader.read(at, 2 * count))
        self.assertEqual(half(0x4753A0, len(STATES)), STATES)
        self.assertEqual(tuple(value // 10 for value in half(
            0x474D50, len(SKILLS))), SKILLS)
        for table, scripts in zip((
                0x474E20, 0x474FA0, 0x475120, 0x4752A0, 0x475320), KINDS):
            for number, ones in scripts.items():
                at = word(table + 4 * number)
                for index, script in enumerate(ones):
                    self.assertEqual(half(
                        word(at + 4 * index), len(script)), script)
        for kind, row in enumerate(DAMAGES):
            self.assertEqual(struct.unpack('<30I', reader.read(
                0x49B834 + 132 * kind, 120)), row)


if __name__ == '__main__':
    unittest.main()
