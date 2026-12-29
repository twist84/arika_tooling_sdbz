"""The memory card dialogs: the model and the original code beside it."""
import os
from pathlib import Path
import unittest

import memory_card_oracle as oracle
from arika_native_memory_card import (
    CONDITIONS, c_load_dialog, c_memory_cards, c_save_all_dialog,
    c_save_dialog)

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
QUICK = dict.fromkeys(c_memory_cards.WAITS, 1)


def play(dialog, presses, wait=25):
    """Press each button after a rest; returns the first lines shown."""
    seen = []
    for name in (*presses, None, None):
        for frame in range(wait):
            dialog.step((name,) if name and frame == 0 else ())
            line = (dialog.m_window.m_lines or ('',))[0]
            if not seen or seen[-1] != line:
                seen.append(line)
    return seen


class c_model_tests(unittest.TestCase):
    def test_a_new_save_can_be_read_back(self):
        cards = c_memory_cards(waits=QUICK)
        dialog = c_save_dialog(cards, ('one', 'two'))
        play(dialog, (None, 'down', 'confirm', 'up', 'confirm', 'confirm'))
        self.assertTrue(dialog.done())
        self.assertEqual(cards.m_conditions, ['empty', 'save'])
        self.assertEqual(cards.m_saves, [None, 'two'])
        dialog = c_load_dialog(cards)
        play(dialog, (None, 'down', 'confirm', 'confirm', 'confirm'))
        self.assertTrue(dialog.done())
        self.assertEqual((dialog.m_loaded, dialog.m_slot), (True, 1))

    def test_no_is_the_first_answer_before_writing(self):
        for condition in ('save', 'empty', 'unformatted'):
            cards = c_memory_cards((condition, 'none'), ('old', None), QUICK)
            play(c_save_dialog(cards, ('new', None), slot=0),
                 (None, 'confirm'))
            self.assertEqual(cards.m_conditions[0], condition)
            self.assertEqual(cards.m_saves[0], 'old')

    def test_every_condition_can_be_left(self):
        for condition in CONDITIONS:
            for make in (c_load_dialog,
                         lambda cards: c_save_dialog(cards, ('a', 'b'))):
                dialog = make(c_memory_cards((condition,) * 2, waits=QUICK))
                for _ in range(12):
                    play(dialog, ('confirm', 'up', 'cancel'))
                    if dialog.done():
                        break
                self.assertTrue(dialog.done(), condition)

    def test_auto_save_off_asks_nothing(self):
        cards = c_memory_cards(('save', 'save'), waits=QUICK)
        dialog = c_save_all_dialog(cards, ('a', 'b'), changed=(0, 1))
        self.assertEqual(play(dialog, ()), [''])
        self.assertTrue(dialog.done())

    def test_auto_save_can_be_turned_off_here(self):
        cards = c_memory_cards(('none', 'none'), waits=QUICK)
        cards.m_auto_save = True
        dialog = c_save_all_dialog(cards, ('a', 'b'))
        play(dialog, (None, 'confirm', 'up', 'confirm', 'confirm'))
        self.assertTrue(dialog.done())
        self.assertFalse(cards.m_auto_save)


@unittest.skipUnless(ELF, 'SDBZ_EU_BETA_ELF not set')
class c_original_code_tests(unittest.TestCase):
    def test_random_cards_and_buttons_match(self):
        elf, texts = Path(ELF).read_bytes(), set()
        for seed in range(1000, 1040):
            _kind, seen, _done = oracle.random_run(elf, seed, 500)
            texts |= {text[0] for text in seen}
        self.assertGreater(len(texts), 18)

    def test_the_comparison_notices_a_change(self):
        original = oracle.c_load_dialog._warn

        def changed(self):
            original(self)
            if self.m_stage == self.SURE:
                self.m_window.m_choice = 1
        oracle.c_load_dialog._warn = changed
        try:
            with self.assertRaises(AssertionError):
                oracle.compare_dialog(
                    Path(ELF).read_bytes(), 'load',
                    lambda: c_memory_cards(('save', 'save'), waits=QUICK),
                    [()] * 30 + [('confirm',)] + [()] * 30)
        finally:
            oracle.c_load_dialog._warn = original


if __name__ == '__main__':
    unittest.main()
