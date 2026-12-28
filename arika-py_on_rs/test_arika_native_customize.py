"""Customize: model, comparison with the original code, menu tab."""
import importlib.util
import os
from pathlib import Path
import random
import unittest

import customize_oracle as oracle
from arika_native_cards import CARDS_PER_SAVE, DENIED, c_card
from arika_native_card_sheet import c_name_entry
from arika_native_customize import c_native_customize_screen
from arika_native_customize_data import NAME_LETTERS

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
HAS_QT = importlib.util.find_spec('PySide6') is not None


def cards(count):
    return [c_card('\uff21', 1 + index % 5, 6, 10, 2, power=100 + index)
            for index in range(count)]


def run(screen, frames, pressed=()):
    """Press once, then wait; the memory card dialog ends at once."""
    sounds, events = [], []
    for frame in range(frames):
        sounds += screen.step(pressed if frame == 0 else ())
        events += screen.m_events
        if any(name == 'save' for name, _save in screen.m_events):
            screen.saved()
    return sounds, events


def open_line(screen, line):
    run(screen, 40)
    for _ in range(line):
        run(screen, 5, ('down',))
    run(screen, 60, ('confirm',))
    return screen


def texts(screen):
    return [entry[4] for entry in screen.draw() if entry[0] == 'text']


class c_model_tests(unittest.TestCase):
    def test_a_card_is_created(self):
        held = cards(1)
        screen = open_line(c_native_customize_screen(held), 1)
        events = []
        for _ in range(60):
            events += run(screen, 60, ('confirm',))[1]
            if events:
                break
        self.assertEqual(events, [('save', 0)])
        self.assertEqual([len(save) for save in screen.saves()], [2, 0])
        made = screen.saves()[0][1]
        self.assertTrue(made.valid and made.name)
        self.assertEqual((len(made.serial), made.level), (16, 1))
        self.assertLess(max(made.serial), 10)
        self.assertEqual(len(held), 1)          # the caller's list is its own

    def test_a_full_save_takes_no_card(self):
        screen = open_line(
            c_native_customize_screen(cards(CARDS_PER_SAVE)), 1)
        for _ in range(8):
            self.assertEqual(run(screen, 60, ('confirm',))[1], [])
        self.assertEqual(len(screen.saves()[0]), CARDS_PER_SAVE)

    def test_a_card_is_erased(self):
        held = cards(3)
        screen = open_line(c_native_customize_screen(held), 2)
        run(screen, 20, ('right',))
        run(screen, 60, ('confirm',))
        run(screen, 200, ('confirm',))          # "Yes" is lit at first
        self.assertEqual(screen.saves(), [[held[0], held[2]], []])

    def test_erasing_can_be_refused(self):
        screen = open_line(c_native_customize_screen(cards(3)), 2)
        run(screen, 60, ('confirm',))
        run(screen, 20, ('down',))
        run(screen, 200, ('confirm',))
        self.assertEqual(len(screen.saves()[0]), 3)

    def test_the_first_line_is_missing_and_comes_back(self):
        screen = c_native_customize_screen(cards(1))
        run(screen, 40)
        self.assertEqual(run(screen, 60, ('confirm',))[1], [('missing', 0)])
        self.assertEqual(screen.m_state, 'run')
        run(screen, 60, ('cancel',))
        self.assertEqual((screen.m_state, screen.m_result), ('done', 'menu'))

    def test_a_name_has_fourteen_letters_and_some_are_refused(self):
        entry = c_name_entry()
        entry.m_fighter = 1
        entry.start()
        for _ in range(60):
            entry.update(())
        for _ in range(20):
            entry.update(('confirm',))
            if len(entry.m_text) == NAME_LETTERS:
                break
        self.assertEqual(len(entry.m_text), NAME_LETTERS)
        self.assertEqual((entry.m_column, entry.m_row),
                         (entry.SIDE, entry.END))
        entry.m_text = 'OL'
        self.assertIn(DENIED, entry.update(('confirm',)))
        self.assertFalse(entry.leaving())


@unittest.skipUnless(ELF, 'SDBZ_EU_BETA_ELF not set')
class c_original_code_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m_elf = Path(ELF).read_bytes()

    def test_creating_a_card_matches(self):
        for seed in (1, 5):
            with self.subTest(seed=seed):
                self.assertGreater(oracle.random_run(
                    self.m_elf, seed, 520, oracle.presses_to(1))[2], 1000)

    def test_a_full_save_matches(self):
        pads = oracle.presses_to(1) + [()] * 100
        for _ in range(5):
            pads += [('confirm',)] + [()] * 60
        oracle.compare_customize(self.m_elf, pads, cards(CARDS_PER_SAVE))

    def test_erasing_a_card_matches(self):
        for seed in (0, 2):
            with self.subTest(seed=seed):
                self.assertGreater(oracle.random_run(
                    self.m_elf, seed, 400, oracle.presses_to(2))[2], 1000)

    def test_leaving_matches(self):
        pads = [()] * 40 + [('cancel',)] + [()] * 60
        self.assertEqual(
            oracle.compare_customize(self.m_elf, pads)[0], 'menu')

    def test_the_comparison_notices_a_change(self):
        chooser = random.Random(3)
        held = [oracle.random_card(chooser)]
        original = c_card.pack
        try:
            c_card.pack = lambda card: original(card)[:-1] + b'\x01'
            native = oracle.c_native_customize(self.m_elf, held)
        finally:
            c_card.pack = original
        self.assertNotEqual(native.saves(), oracle.model_saves(
            c_native_customize_screen(held)))


@unittest.skipUnless(HAS_QT, 'PySide6 required')
class c_editor_tests(unittest.TestCase):
    def setUp(self):
        from PySide6 import QtWidgets as W
        from arika_menu_editor import c_menu_editor
        from test_arika_menu_editor_navigation import synthetic_menu_pix
        from test_arika_native_options_menu import synthetic_archive
        self.m_app = W.QApplication.instance() or W.QApplication([])
        self.m_editor = c_menu_editor()
        self.m_editor.load_textures(synthetic_menu_pix())
        self.m_bar = self.m_editor.m_card_screens
        self.addCleanup(self.m_editor.close)
        self.addCleanup(self.m_bar.stop)
        self.assertEqual(
            self.m_editor.load_submenu_assets(synthetic_archive()), ())
        self._open()

    def _open(self):
        self.m_editor.set_item(5)
        self.assertEqual(self.m_editor.inspect_route()['next_app_id'], 45)
        self.assertIs(self.m_editor.submenu(), self.m_bar)
        self.m_bar.m_timer.stop()
        self._frames(40)

    def _frames(self, count):
        for _ in range(count):
            self.m_bar.step()

    def _press(self, name, frames=60):
        self.m_bar.press(name)
        self._frames(frames)

    def test_an_erased_card_is_gone_from_the_other_screens(self):
        before = len(self.m_bar.cards())
        self._press('down')
        self._press('down')
        self._press('confirm', 90)
        self._press('confirm')
        self._press('confirm', 200)             # erased; "Is that all?"
        self._press('confirm', 200)
        self.assertIn('not reproduced', self.m_bar.m_status.text())
        self._press('cancel', 90)
        self.assertIsNone(self.m_editor.submenu())
        self.assertEqual(len(self.m_bar.cards()), before - 1)
        self._open()
        self.assertEqual(len(self.m_bar.m_screen.saves()[0]), before - 1)

    def test_changing_a_card_says_that_it_is_missing(self):
        self._press('confirm', 90)
        self.assertIn('not reproduced', self.m_bar.m_status.text())
        self.assertTrue(self.m_bar.active())
        self.assertIn('Character Customization', texts(self.m_bar.m_screen))


if __name__ == '__main__':
    unittest.main()
