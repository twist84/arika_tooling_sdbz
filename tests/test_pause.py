"""The pause menu: its rows, lists and answers."""
import os
from pathlib import Path
import struct
import unittest

from arika.fight.native_commands_data import COMMANDS, PIECES
from arika.fight.native_speech_data import LINES
from arika.fight.pause import (
    GOES_ON, HIGH, MENU, ROWS, SEEN, SELECT, SHADE, _c_ask_page,
    _c_commands_page, _c_keys_page, _c_pause_page, c_command_list, c_pause,
    draw_command, moves_of)

ELF = os.environ.get('SDBZ_EU_BETA_ELF')


class c_pause_tests(unittest.TestCase):
    def setUp(self):
        self.m_menu, self.m_heard = c_pause((1, None)), []
        self.press()

    def press(self, *names, frames=25):
        for name in names or ('',):
            for frame in range(frames):
                self.m_heard += self.m_menu.step(
                    (name,) if name and frame == 0 else ())

    def page(self):
        return type(self.m_menu.m_manager.m_page)

    def texts(self):
        return [one[4] for one in self.m_menu.draw() if one[0] == 'text']

    def test_the_rows(self):
        self.assertIs(self.page(), _c_pause_page)
        self.assertEqual(self.texts(), list(ROWS))
        self.assertEqual(self.m_menu.m_shade, SHADE)
        self.assertFalse(self.m_menu.done())

    def test_four_ways_back_to_the_match(self):
        for keys in (('start',), ('cancel',), ('up', 'confirm'),
                     ('down',) * 4 + ('confirm',)):
            self.setUp()
            self.press(*keys)
            self.assertTrue(self.m_menu.done(), keys)
            self.assertEqual(self.m_menu.m_result, GOES_ON)
            self.assertEqual(self.m_menu.m_shade, 0.0)

    def test_two_rows_do_not_go_round(self):
        self.press('down', 'down', 'confirm')
        page = self.m_menu.m_manager.m_page
        self.assertEqual((type(page), page.m_row), (_c_ask_page, 1))
        self.press('down')
        self.assertEqual(page.m_row, 1)
        self.press('up', 'up')
        self.assertEqual(page.m_row, 0)

    def test_each_scrolls_a_list_of_their_own(self):
        for player in (0, 1):
            self.m_menu = c_pause((1, 2), player=player)
            self.press()
            self.press('confirm')
            lists = self.m_menu.m_manager.m_page.m_lists
            self.press('down')
            self.assertEqual([one.m_first for one in lists],
                             [1 - player, player])

    def test_the_question_before_leaving(self):
        for downs, text, result in ((2, 'character select', SELECT),
                                    (3, 'main menu', MENU)):
            self.setUp()
            self.press(*['down'] * downs, 'confirm')
            self.assertIs(self.page(), _c_ask_page)
            self.assertIn(text, ' '.join(self.texts()))
            self.press('confirm')                       # it begins at No
            self.assertIs(self.page(), _c_pause_page)
            self.assertIsNone(self.m_menu.m_result)
            self.press('confirm', 'up', 'confirm')
            self.assertTrue(self.m_menu.done())
            self.assertEqual(self.m_menu.m_result, result)
            self.assertEqual(self.m_menu.m_shade, 1.0)

    def test_the_command_list(self):
        self.press('confirm')
        self.assertIs(self.page(), _c_commands_page)
        names = [name for name, _command in COMMANDS[1]]
        self.assertEqual(self.texts()[:-1], names[:SEEN])   # one plays
        self.press('down')
        self.assertEqual(self.texts()[:-1], names[1:SEEN + 1])
        self.press(*['down'] * 20)
        self.assertEqual(self.texts()[:-1], names[-SEEN:])
        self.press('cancel')
        self.assertIs(self.page(), _c_pause_page)

    def test_the_keys_of_the_options(self):
        self.press('down', 'confirm')
        self.assertIs(self.page(), _c_keys_page)
        self.press('cancel')
        self.assertIs(self.page(), _c_pause_page)

    def test_a_list_slides(self):
        moves, seen = c_command_list(0, 0, 1, 0), []
        self.assertFalse(moves.scroll(-1))
        self.assertTrue(moves.scroll(1))
        self.assertFalse(moves.scroll(1))               # not yet
        for _frame in range(7):
            moves.step()
            seen.append((moves.m_first, moves.m_off))
        self.assertEqual(seen, [(0, -2), (1, 4), (1, 3), (1, 2), (1, 1),
                                (1, 0), (1, 0)])
        self.assertTrue(moves.scroll(-1))
        self.assertEqual(HIGH, 64)

    def test_what_a_card_taught_comes_before_the_supers(self):
        names = [name for name, _command in moves_of(1, 1 << 1 | 1 << 18)]
        own = [name for name, _command in COMMANDS[1]]
        self.assertEqual(names, [
            *own[:-2], 'G. Slicer', "Wolf's Fang Fist", *own[-2:]])
        names = [name for name, _command in moves_of(1, 1, 0b101)]
        self.assertEqual(names, [
            *own[:-2], 'Kiai Blast', 'Kamehameha', *own[-2:],
            'Spirit Bomb'])

    def test_a_command_ends_at_the_right(self):
        out = []
        draw_command(out, (14, 30, 1, 31), 200, 50)
        self.assertEqual([one[1] for one in out],
                         ['window', 'words', 'window', 'arrows'])
        self.assertEqual(out[0][2], 200 - 23 / 2)
        self.assertEqual([one[3] for one in out], [50, 50, 50, 47])


@unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
class c_original_command_tests(unittest.TestCase):
    def test_all_commands(self):
        """0x33BE30 has the lists, 0x33BFB0 the names."""
        from fighter_oracle import signed
        from stage_break_oracle import c_break_oracle
        ee = c_break_oracle(Path(ELF).read_bytes())
        texts, registers = {}, {28: 0x4FF370}
        for address in range(0x3A2780, 0x3A3750, 4):    # start-up code
            word = ee.word(address)
            op, source, target = word >> 26, word >> 21 & 31, word >> 16 & 31
            if op == 15:
                registers[target] = (word & 0xFFFF) << 16
            elif op == 9 and source in registers:
                registers[target] = registers[source] + signed(word)
            elif op == 0x2B and source in registers and target in registers:
                texts[registers[source] + signed(word)] = registers[target]
        for address, place in texts.items():
            ee.write_int(address, place, 4)
        self.assertEqual(set(COMMANDS), set(LINES))
        for number, moves in COMMANDS.items():
            at, found = ee.call(0x33BE30, number), []
            for kind in (0, 1, 2, 4):
                row = ee.word(at + 4 * kind)
                for index in range(ee.read(row, 1)[0]):
                    move = ee.read(ee.word(row + 4 + 4 * index), 12)
                    name = ee.call(0x33BFB0, number, move[1])
                    found.append((ee.read(name, 40).split(b'\0')[
                        0].decode('shift_jis'), tuple(
                            move[2:].rstrip(b'\0'))))
            self.assertEqual(tuple(found), moves, number)
        for piece, rect in PIECES.items():
            self.assertEqual(struct.unpack('<4h', ee.read(
                0x4A4AF0 + 8 * piece, 8)), rect)


if __name__ == '__main__':
    unittest.main()
