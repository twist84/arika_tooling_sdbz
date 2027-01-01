"""The strings of blows, alone and beside the code of a supplied ELF."""
import os
from pathlib import Path
import unittest

from arika.fight import fighter as fight
from arika.fight.fighter import (
    AHEAD, DOWN, GUARD, HEAVY, JUMP, LIGHT, UP, c_fighter, c_moves)
from arika.fight.fighter_strings import STRINGS, STRING_SPECIALS

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
OWN = {
    (1, False): ((HEAVY, HEAVY), (LIGHT, HEAVY), (LIGHT, UP, HEAVY, HEAVY),
                 (LIGHT, AHEAD, HEAVY, HEAVY)),
    (4, False): ((LIGHT, LIGHT, HEAVY),),
    (12, False): ((LIGHT, HEAVY, HEAVY),),
    (12, True): ((HEAVY, HEAVY), (HEAVY, DOWN), (HEAVY, UP)),
    (22, True): ((HEAVY, HEAVY),), (26, True): ((HEAVY, JUMP),)}
OWN[27, True] = OWN[12, True]


class c_lengths(dict):
    """Made up, and longer than any string looks at its blows."""

    LEAP = 70

    def __contains__(self, key):
        return True

    def __getitem__(self, key):
        if key[0] % 300 == 216 and key[1] == 1:
            return self.LEAP
        return 20 if key[0] < 200 or key[0] > 600 else 70


class c_trails(dict):
    def __init__(self):
        way = [0.0, 0.3], [[0.0, 0.0, 0.2], [0.3, 0.0, 3.0]]
        super().__init__({
            (motion, variant): way for variant in range(32)
            for motion in (*range(200, 400), *range(450, 600))})


class c_player:
    """Strike whenever the fighter stands, and press on with each new blow."""

    def __init__(self, strings):
        self.m_strings = list(strings)
        self.m_wanted, self.m_button, self.m_left = [], 0, 0
        self.m_blow, self.m_slots = None, []

    def buttons(self, fighter):
        blow = fighter.m_slot, fighter.m_action.m_index
        striking = fighter.m_state == fight.ATTACK
        if striking and (not self.m_slots or self.m_slots[-1] != blow):
            self.m_slots.append(blow)
        if self.m_left:
            self.m_left -= 1
            return self.m_button if self.m_left > 1 else 0
        if fighter.m_state == fight.STAND and self.m_strings:
            heavy, self.m_wanted = self.m_strings.pop(0)
            self.m_wanted, self.m_blow = list(self.m_wanted), None
            return self._press(HEAVY if heavy else LIGHT)
        if striking and self.m_wanted and (
                blow != self.m_blow or self.m_button in (UP, DOWN, AHEAD)):
            self.m_blow = blow
            return self._press(self.m_wanted.pop(0))
        return 0

    def _press(self, button):
        self.m_button, self.m_left = button, 3
        return button


def strings_of(number):
    out = []
    for heavy in (False, True):
        lists = OWN.get((number, heavy)) or STRINGS.get(
            (number, heavy), {'lists': ()})['lists']
        out += [(heavy, buttons) for buttons in lists if (
            number, heavy, buttons) != (4, True, (HEAVY, LIGHT))]
    return out


def pair(number, apart=40):
    one, two = (c_fighter(c_moves(which, c_lengths(), c_trails()), (x, 0, 0))
                for which, x in (
                    (number, -apart / 2), (25, apart / 2)))
    one.m_other, two.m_other = two, one
    for fighter in (one, two):
        fighter.begin()
    return [one, two]


def play(number, strings, apart=40):
    fighters, player = pair(number, apart), c_player(strings)
    for _frame in range(2500):
        fight.step_match(fighters, (player.buttons(fighters[0]), 0))
        if not player.m_strings and fighters[0].m_state == fight.STAND:
            break
    return fighters[0], player.m_slots


class c_string_tests(unittest.TestCase):
    def test_every_string_leads_somewhere(self):
        for key, string in STRINGS.items():
            for add, _end, links in string['blows'].values():
                for first, last, which, count, follower in links:
                    self.assertLess(first, last, key)
                    self.assertLessEqual(count, len(string['lists'][which]))
                    if follower in STRING_SPECIALS:
                        continue
                    what, index, _blend = string['blows'][follower][0]
                    self.assertLess(index, len(c_moves(
                        key[0], c_lengths()).m_actions[100 + what]))

    def test_all_strings_play_and_end(self):
        for number in {key[0] for key in (*STRINGS, *OWN)}:
            one, slots = play(number, strings_of(number))
            self.assertEqual(one.m_state, fight.STAND, number)
            self.assertTrue({slot for slot, _index in slots} & {215, 216})

    def test_the_third_blow_of_4(self):
        _one, slots = play(4, [(False, (LIGHT, LIGHT, HEAVY))])
        self.assertEqual(slots, [
            (200, 0), (215, 0), (215, 1), (215, 2), (215, 3)])

    def test_4_vanishes_out_of_its_heavy_string(self):
        for buttons, vanishes in (((HEAVY, LIGHT), True), (
                (HEAVY, HEAVY), False)):
            fighters = pair(4)
            player, seen = c_player([(True, buttons)]), []
            for _frame in range(200):
                fight.step_match(fighters, (player.buttons(fighters[0]), 0))
                if fighters[0].m_state == fight.SPECIAL:
                    seen.append(fighters[0].m_kind)
            self.assertEqual(set(seen), {34} if vanishes else set())

    def test_heads_over_heels(self):
        for number, buttons in (1, (LIGHT, AHEAD, HEAVY, HEAVY)), (
                26, (HEAVY, JUMP)):
            fighters = pair(number)
            fighters[0].m_moves.m_lengths.LEAP = 12
            player, angles = c_player([(number == 26, buttons)]), []
            for _frame in range(260):
                fight.step_match(fighters, (player.buttons(fighters[0]), 0))
                angles.append(fighters[0].m_tumble)
            self.assertGreater(max(angles), 3, number)
            self.assertEqual(angles[-1], 0, number)

    def test_9_appears_on_the_other_side(self):
        one, slots = play(9, [(False, (HEAVY, LIGHT))])
        self.assertEqual(slots[-1], (216, 1))
        one, slots = play(9, [(False, (HEAVY, HEAVY))], 24)
        self.assertEqual(slots[-1][0], 216)
        self.assertGreater(one.m_position[0], one.m_other.m_position[0])

    def test_12_goes_round_the_opponent(self):
        for way, side in ((UP, 1), (DOWN, -1)):
            fighters = pair(12)
            player = c_player([(True, (HEAVY, way))])
            for _frame in range(75):
                fight.step_match(fighters, (player.buttons(fighters[0]), 0))
            self.assertEqual(player.m_slots[-1], (215, 9))
            self.assertGreater(abs(fighters[0].m_position[2]), 5)
            self.assertGreater(-side * fighters[0].m_position[2], 0)

    def test_22_waits_while_heavy_is_held(self):
        def third_blow(hold):
            fighters = pair(22)
            player = c_player([(True, (HEAVY, HEAVY))])
            for frame in range(400):
                if not player.m_wanted and player.m_button:
                    player.m_left, player.m_button = hold, HEAVY
                    player.m_wanted = [0]
                fight.step_match(fighters, (player.buttons(fighters[0]), 0))
                if fighters[0].m_slot == 216 and (
                        fighters[0].m_action.m_index == 2):
                    return frame
        self.assertGreater(third_blow(45), third_blow(3))

    def test_26_may_break_off_its_leap(self):
        fighters = pair(26)
        fighters[0].m_moves.m_lengths.LEAP = 12
        player = c_player([(True, (HEAVY, JUMP))])
        for _frame in range(200):
            fight.step_match(fighters, (player.buttons(fighters[0]), 0))
            if fighters[0].m_free:
                break
        fight.step_match(fighters, (0, 0))
        fight.step_match(fighters, (LIGHT, 0))
        self.assertEqual(fighters[0].m_slot, 800)

    @unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
    def test_beside_the_original_code(self):
        from fighter_oracle import compare
        elf = Path(ELF).read_bytes()
        for numbers in ((2, 3), (4, 5), (9, 10), (12, 1), (22, 23), (24, 26),
                        (28, 27)):
            players = [c_player(strings_of(number)) for number in numbers]
            compare(elf, numbers, frames=260, lengths=c_lengths(),
                    trails=c_trails(), steer=lambda fighters: [
                        player.buttons(fighter) for player, fighter in zip(
                            players, fighters)])
            for player in players:
                self.assertTrue({slot for slot, _index in player.m_slots} & {
                    215, 216}, numbers)

    @unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
    def test_holding_and_letting_go_beside_the_original_code(self):
        from fighter_oracle import compare
        dash = [(0, 4), (JUMP | GUARD, 2), (0, 3)]
        plans = {
            9: [*dash, (HEAVY, 5), (0, 90), *dash, (HEAVY, 60), (0, 40)],
            22: [(0, 4), (HEAVY, 2), (0, 18), (HEAVY, 2), (0, 10), (HEAVY, 25),
                 (HEAVY | GUARD, 8), (0, 60)]}
        plans = {number: [button for button, frames in plan
                          for _frame in range(frames)]
                 for number, plan in plans.items()}
        count = max(map(len, plans.values()))
        for numbers in ((9, 22), (11, 29)):
            compare(Path(ELF).read_bytes(), numbers, frames=count,
                    lengths=c_lengths(), trails=c_trails(),
                    script=lambda index, frame: (
                        [*plans.values()][index] + [0] * count)[frame])


if __name__ == '__main__':
    unittest.main()
