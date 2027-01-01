"""Ranking screen: model, and comparison with the original code."""
import os
from pathlib import Path
import random
import struct
import unittest

import ranking_oracle as oracle
from arika.screens.native_ranking import (
    ENTRIES, FACES, REST, STOPS, TEXTURES, c_native_ranking_screen,
    fresh_entries)

ELF = os.environ.get('SDBZ_EU_BETA_ELF')


def run(screen, frames, pressed=()):
    for _ in range(frames):
        screen.step(pressed)


def digits(score, place):
    """The score of one place, read back from the pictures it draws."""
    entries = list(fresh_entries())
    entries[place] = ('X', 1, score)
    out = []
    c_native_ranking_screen(entries)._row(out, place, 0.0, 0.0)
    numbers = [entry for entry in out if entry[4] == 50.0]
    text = ''
    for _kind, texture, _x, _y, _depth, (left, top, *_), *_rest in sorted(
            numbers, key=lambda entry: entry[2]):
        if texture == 'ranking':
            text += ',' if top == 199 else str(left // 21)
        else:
            text += ',' if top == 44 else str(left // 12 + 5 * (top // 22))
    return text, max(entry[2] for entry in numbers)


class c_model_tests(unittest.TestCase):
    def test_entries_arrive_last_place_first(self):
        screen = c_native_ranking_screen()
        order = []
        for _ in range(760):
            screen.step()
            for place, row in enumerate(screen.m_rows):
                if row.m_visible and place not in order:
                    order.append(place)
        self.assertEqual(order, list(reversed(range(ENTRIES))))
        self.assertTrue(screen.settled())
        self.assertEqual([row.m_y for row in screen.m_rows[:10]], list(STOPS))
        self.assertTrue(all(row.m_state == REST for row in screen.m_rows))
        self.assertEqual([row.m_visible for row in screen.m_rows],
                         [True] * 10 + [False] * 10)
        names = [entry[4] for entry in screen.draw() if entry[0] == 'text']
        self.assertEqual(names, [name for name, *_ in fresh_entries()[:10]])

    def test_holding_the_button_doubles_the_speed(self):
        slow, fast, second = (c_native_ranking_screen() for _ in range(3))
        run(slow, 200)
        run(fast, 100, ('lower',))
        for _ in range(100):
            second.step((), ('lower',))
        for one, two, three in zip(slow.m_rows, fast.m_rows, second.m_rows):
            self.assertEqual((two.m_state, two.m_x, two.m_y),
                             (three.m_state, three.m_x, three.m_y))
            self.assertAlmostEqual(one.m_y, two.m_y, delta=4.0)

    def test_cancel_fades_out_from_where_the_fade_is(self):
        for frames in (0, 5, 40):
            screen = c_native_ranking_screen()
            run(screen, frames)
            self.assertEqual(screen.step((), ('cancel',)), ((0, 3),))
            self.assertEqual(screen.step(('cancel',)), ())
            left = 1
            while screen.m_state != 'done':
                screen.step()
                left += 1
            self.assertLessEqual(left, 16)
            self.assertAlmostEqual(screen.fade(), 1.0)

    def test_scores_have_commas_and_line_up(self):
        cases = {0: '0', 7: '7', 999: '999', 1000: '1,000',
                 100000: '100,000', 123456789012: '123,456,789,012'}
        for place in (0, 9):
            edges = set()
            for score, text in cases.items():
                shown, edge = digits(score, place)
                self.assertEqual(shown, text)
                edges.add(edge)
            self.assertEqual(len(edges), 1)

    def test_entries_must_fit(self):
        entries = list(fresh_entries())
        with self.assertRaises(ValueError):
            c_native_ranking_screen(entries[:10])
        for bad in (('X', 1, -1), ('X', 1, 10 ** 12), ('X' * 17, 1, 0)):
            with self.assertRaises(ValueError):
                c_native_ranking_screen([bad] + entries[1:])

    def test_faces_do_not_share_a_strip(self):
        for size in (1, 2):
            self.assertEqual(len({(face[0], face[size])
                                  for face in FACES.values()}), len(FACES))
        self.assertLessEqual({face[0] for face in FACES.values()}, set(TEXTURES))


@unittest.skipUnless(ELF, 'set SDBZ_EU_BETA_ELF to compare with the game')
class c_original_code_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m_elf = Path(ELF).read_bytes()

    def test_fresh_scores_match_until_the_end(self):
        presses = [('lower',)] * 370 + [('cancel',)] + [()] * 20
        result = oracle.compare_ranking(self.m_elf, presses)
        self.assertTrue(result['finished'])

    def test_any_names_fighters_and_scores_match(self):
        chooser = random.Random(47)
        entries = oracle.random_entries(chooser)
        oracle.compare_ranking(
            self.m_elf, [('lower',)] * 340, entries=entries)

    def test_every_face_matches(self):
        numbers = [*FACES, 0, 6, 31]
        # Two orders put each fighter among the tall and the low strips.
        for order in (numbers, numbers[::-1]):
            entries = [('X', order[index % len(order)], index)
                       for index in range(ENTRIES)]
            native = oracle.c_native_ranking(self.m_elf, entries)
            model = c_native_ranking_screen(entries)
            for row in model.m_rows:
                row.m_visible, row.m_x = True, 0.0
            for place in range(ENTRIES):
                row = 0x62F720 + 0x9E0 * place
                native.m_ee.write_int(row + 0x10, 1, 1)
                native.m_ee.write(row + 4, struct.pack('<2f', 0.0, 93.0))
            pairs = list(zip(native.draw(), model.draw(), strict=True))
            for pair in pairs:
                self.assertTrue(oracle._same(*pair), pair)

    def test_cancel_and_mixed_speed_match(self):
        chooser = random.Random(3)
        for frames in (*range(18), 70):
            pads = [[('lower',) if chooser.random() < 0.4 else ()
                     for _ in range(frames)] for _ in range(2)]
            result = oracle.compare_ranking(
                self.m_elf, pads[0] + [('cancel',)] + [()] * 20, pads[1])
            self.assertTrue(result['finished'])

    def test_the_comparison_notices_a_change(self):
        entries = list(fresh_entries())
        entries[19] = ('KRILLIN', 4, 5001)
        native = oracle.c_native_ranking(self.m_elf)
        model = c_native_ranking_screen(entries)
        native.step(()), model.step(())
        self.assertFalse(all(map(oracle._same, native.draw(), model.draw())))


if __name__ == '__main__':
    unittest.main()
