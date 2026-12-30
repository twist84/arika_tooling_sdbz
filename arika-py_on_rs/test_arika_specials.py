"""Special moves and their commands, alone and beside a supplied ELF."""
import os
from pathlib import Path
import random
import struct
import unittest

import arika_native_special_data as data
from arika_commands import CIRCLE, c_command, c_pad
from arika_fight_flashes import c_flashes, glow
from arika_fighter import (
    AHEAD, BACK, DOWN, GUARD, HEAVY, HOVERING, JUMP, LIGHT, SPECIAL,
    c_fighter, c_moves, flat_floor, step_match)
from arika_fighter_specials import SCRIPTS, c_specials
from test_arika_hits import a_hit, c_blows, c_lengths, near

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
RISES, RUSHES = [AHEAD, DOWN, DOWN | AHEAD], [DOWN, DOWN | BACK, BACK]
ALL_THREE = LIGHT | HEAVY | GUARD


class c_long(c_lengths):
    FRAMES = {**c_lengths.FRAMES, 241: 70, 242: 75, 542: 75, 243: 100,
              543: 100, 736: 20}


def flipped(buttons, sideways, upside=False):
    if sideways and buttons & 0xC:
        buttons ^= 0xC
    if sideways and upside and buttons & 3:
        buttons ^= 3
    return buttons


def commands():
    """All that are in the data, each once."""
    return sorted({row for moves in data.SPECIALS.values()
                   for _kind, rows in moves for row in rows})


def enter(ways, button, each=2, after=0):
    """The buttons of a command, frame by frame."""
    return [way for way in ways for _frame in range(each)] + [
        (ways[-1] if ways else 0) | button] * 2 + [0] * after


def pair(numbers=(1, 2), apart=30.0):
    hits = c_blows(lambda: a_hit(first=5, last=30))
    one, two = fighters = [c_fighter(c_moves(
        number, c_long(), hits=hits), (place, 0.0, 0.0), flat_floor)
        for number, place in zip(numbers, (-apart / 2, apart / 2))]
    one.m_other, two.m_other = two, one
    for fighter in fighters:
        fighter.face()
    return fighters


def play(fighters, buttons, others=()):
    seen = []
    for frame, held in enumerate(buttons):
        step_match(fighters, (
            held, others[frame] if frame < len(others) else 0), None, near)
        if not seen or seen[-1] != fighters[0].m_state:
            seen.append(fighters[0].m_state)
    return seen


class c_command_tests(unittest.TestCase):
    def run_through(self, row, buttons):
        command, pad = c_command(row), c_pad()
        done = []
        for held in buttons:
            pad.step(held, held, held, held, held)
            done.append(command.step(pad))
        return done

    def test_directions_and_a_button_in_time(self):
        row = 0, 0, 2, 10, 8, 320
        self.assertTrue(any(self.run_through(row, enter((2, 10, 8), LIGHT))))
        self.assertFalse(any(self.run_through(row, enter((2, 8), LIGHT))))
        self.assertFalse(any(self.run_through(
            row, enter((2, 10, 8), LIGHT, each=12))))
        self.assertFalse(any(self.run_through(row, enter((2, 10, 8), 0))))

    def test_a_circle_goes_either_way_from_anywhere(self):
        row = next(row for row in commands() if row[0] == CIRCLE)
        ways = 1, 8, 2, 4
        for start in range(4):
            for way in (1, -1):
                buttons = [0] + [ways[start + way * step & 3]
                                 for step in range(len(row) - 3)]
                self.assertTrue(any(self.run_through(
                    row, buttons + [buttons[-1] | LIGHT])), (start, way))


class c_special_tests(unittest.TestCase):
    def test_a_command_begins_the_move_and_it_ends(self):
        for ways in (RISES, RUSHES):
            for button in (LIGHT, HEAVY):
                fighters = pair()
                seen = play(fighters, enter(ways, button, after=160))
                self.assertIn(SPECIAL, seen)
                self.assertEqual(seen[-1], 0)

    def test_health_for_the_super_gauge(self):
        one, _two = fighters = pair()
        health = one.m_health
        play(fighters, [ALL_THREE] * 2 + [0] * 90)
        self.assertEqual((one.m_health, one.m_super), (health - 40, 64))
        one.m_health = 1
        self.assertNotIn(SPECIAL, play(fighters, [0] * 20 + [ALL_THREE] * 2))

    def test_the_glow_lasts_as_long_as_the_move(self):
        one, _two = fighters = pair()
        play(fighters, [ALL_THREE] * 2)
        self.assertEqual(glow(1, one.m_glow), 'eff/e01/e01243')
        flashes = c_flashes({})
        flashes.step(fighters)
        self.assertEqual(flashes.m_glows[0][2], 'eff/e01/e01243z')
        play(fighters, [0] * 90)
        flashes.step(fighters)
        self.assertEqual((one.m_glow, flashes.m_glows), (None, {}))

    def test_a_blow_goes_on_into_it_only_when_it_hit(self):
        for apart, wanted in ((16.0, True), (90.0, False)):
            fighters = pair(apart=apart)
            seen = play(fighters, [LIGHT] + [0] * 7 + enter(
                RISES, HEAVY, after=10))
            self.assertEqual(SPECIAL in seen, wanted)

    def test_from_the_air_one_hovers(self):
        one, _two = fighters = pair()
        play(fighters, [JUMP] * 3 + [0] * 12 + enter(RUSHES, LIGHT, after=2))
        self.assertEqual((one.m_state, one.m_stance), (SPECIAL, HOVERING))

    def test_moves_without_a_script_never_begin(self):
        for number, rows in data.SPECIALS.items():
            self.assertLessEqual(
                {kind for kind, _commands in c_specials(number).m_moves},
                set(SCRIPTS))
            self.assertTrue(rows)

    def test_going_on_after_the_rush(self):
        for button, index in ((LIGHT, 2), (HEAVY, 3)):
            one, _two = fighters = pair(apart=60.0)
            seen = set()
            for held in enter(RUSHES, LIGHT, after=8) + [0, button] * 25:
                play(fighters, [held])
                if one.m_state == SPECIAL:
                    seen.add(one.m_action.m_index)
            self.assertIn(index, seen)


@unittest.skipUnless(ELF, 'set SDBZ_EU_BETA_ELF to compare the original')
class c_original_special_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fighter_oracle import c_native_match
        cls.m_elf = Path(ELF).read_bytes()
        moves = [c_moves(number, c_lengths()) for number in (1, 2)]
        cls.m_match = c_native_match(
            cls.m_elf, moves, ((0, 0, 0), (9, 0, 0)), flat_floor, None)

    def _half(self, address):
        return struct.unpack('<H', self.m_match.m_ee.read(address, 2))[0]

    def _command(self, address):
        kind, flags, count = (self._half(address + 2 * i) for i in range(3))
        return (kind, flags, *(self._half(address + 6 + 2 * i)
                               for i in range(count + 1)))

    def test_the_table_of_moves(self):
        from fighter_oracle import ROWS
        word = self.m_match.m_ee.word
        for number, (row, count) in ROWS.items():
            found = [(word(at + 8), word(at) - 137, tuple(
                self._command(word(at + 12 + 4 * i)) for i in range(4)
                if word(at + 12 + 4 * i)))
                for at in range(row, row + 44 * count, 44)]
            found.sort(key=lambda one: -one[0])
            self.assertEqual(tuple(one[1:] for one in found),
                             data.SPECIALS[number])

    def test_the_actions(self):
        ee, number = self.m_match.m_ee, self.m_match.m_fighters[0]
        for slot, records in data.SPECIAL_ACTIONS.items():
            place = ee.word(number.m_at + 0x800 + 4 * slot)
            if not place:
                continue                            # another one's
            for index, record in enumerate(records):
                motion, variant, speed, start, end, flags = struct.unpack(
                    '<HHfffI', ee.read(place + 20 * index, 20))
                self.assertEqual(
                    (motion, variant, start, end, flags, round(speed, 4)),
                    record)

    def test_commands(self):
        ee, one = self.m_match.m_ee, self.m_match.m_fighters[0]
        flags = ee.word(one.m_at + 0x520) & ~0x20003
        chooser, completed = random.Random(5), 0
        for row in commands():
            place = ee.allocate(0x80)
            ee.write(place + 0x20, struct.pack(
                '<%dH' % (len(row) + 1), *row[:2], len(row) - 3, *row[2:]))
            ee.call(0x2D20F0, place, place + 0x20)
            ee.call(0x2D2180, place)
            command, pad, held = c_command(row), c_pad(), []
            for frame in range(220):
                if not held:
                    mirrored, away = (chooser.random() < 0.3 for _ in '12')
                    held = self._try(chooser, row, away if row[1] & 4 else (
                        mirrored))
                buttons = held.pop(0)
                ee.write_int(one.m_at + 0x520, flags | 2 * mirrored | away, 4)
                ee.call(0x1D86A0, one.m_pad, one.m_at, 0, buttons)
                theirs = ee.call(0x2D22E0, place, one.m_at) & 0xFFFF
                pad.step(buttons, *(flipped(buttons, way, upside)
                                    for upside in (False, True)
                                    for way in (mirrored, away)))
                ours = command.step(pad)
                completed += bool(ours)
                left, time = ee.read(place + 4, 2)
                self.assertEqual(
                    (theirs, time, left, ee.read(place + 0x15, 1)[0]),
                    (ours, command.m_time, command.m_left,
                     command.m_strength), (row, frame))
        self.assertGreater(completed, 100)

    @staticmethod
    def _try(chooser, row, mirrored):
        """The command or nearly, for some frames."""
        ways = [way & ~0x20 for way in row[2:-1]]
        if row[0] == CIRCLE:
            start, way = chooser.randrange(4), chooser.choice((1, -1))
            ways = [(1, 8, 2, 4)[start + way * step & 3]
                    for step in range(len(ways))]
        if ways and chooser.random() < 0.15:
            ways[chooser.randrange(len(ways))] = chooser.choice((0, 5, 8, 10))
        held = []
        for way in ways:
            held += [flipped(way, mirrored, row[1] & 8) | chooser.choice(
                (0, 0, 0, LIGHT))] * chooser.choice((1, 2, 2, 3, 9))
        last = held[-1] & 0xF if held else 0
        return held + [last | chooser.choice((
            64, 256, 512, 128, row[-1], row[-1]))] * chooser.choice(
                (1, 2)) + [0] * chooser.choice((1, 3, 14))

    def _compare(self, numbers, script, apart=15, frames=None):
        from fighter_oracle import compare
        return compare(
            self.m_elf, numbers, frames=frames or len(script),
            lengths=c_long(), positions=((-apart, 0, 0), (apart, 0, 0)),
            script=lambda index, frame: 0 if index else script[frame],
            hits=c_blows(lambda: a_hit(first=5, last=30)), meets=near)

    def test_health_and_the_kick_up(self):
        for script in ([ALL_THREE] * 2 + [0] * 90,
                       enter(RISES, LIGHT, after=110),
                       enter(RISES, HEAVY, after=130)):
            self.assertIn(SPECIAL, self._compare((1, 2), [0] * 5 + script))

    def test_the_rush_and_what_follows(self):
        for after in ([0] * 110, [0] * 8 + [0, LIGHT] * 25 + [0] * 60,
                      [0] * 8 + [0, HEAVY] * 25 + [0] * 60):
            self.assertIn(SPECIAL, self._compare(
                (1, 26), [0] * 5 + enter(RUSHES, LIGHT) + after, 40))

    def test_in_the_air_and_out_of_a_blow(self):
        leap = [JUMP] * 3 + [0] * 14
        for script in (leap + enter(RISES, LIGHT, after=110),
                       leap + enter(RUSHES, HEAVY, after=110),
                       [HEAVY] + [0] * 3 + enter(RISES, HEAVY, after=70),
                       [LIGHT] + [0] * 3 + enter(RUSHES, HEAVY, after=70)):
            self._compare((1, 2), script, 8)


if __name__ == '__main__':
    unittest.main()
