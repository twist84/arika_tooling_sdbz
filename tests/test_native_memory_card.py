"""The memory card dialogs: model, original code beside it, and the tab."""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest

import memory_card_oracle as oracle
from arika.screens.native_memory_card import (
    CONDITIONS, c_load_dialog, c_memory_cards, c_save_all_dialog,
    c_save_dialog)

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
ELF = os.environ.get('SDBZ_EU_BETA_ELF')
HAS_QT = importlib.util.find_spec('PySide6') is not None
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


@unittest.skipUnless(HAS_QT, 'PySide6 required')
class c_editor_tests(unittest.TestCase):
    def setUp(self):
        from PySide6 import QtWidgets as W
        from arika.menu.menu_editor import c_menu_editor
        from test_menu_editor_navigation import synthetic_menu_pix
        from test_native_options_menu import synthetic_archive
        self.m_app = W.QApplication.instance() or W.QApplication([])
        self.m_editor = editor = c_menu_editor(native=False)
        self.addCleanup(editor.close)
        self.addCleanup(editor.m_options.stop)
        self.addCleanup(editor.m_card_screens.stop)
        editor.load_textures(synthetic_menu_pix())
        editor.load_submenu_assets(synthetic_archive())
        self.m_store = editor.m_options.m_store
        self.m_store.m_cards.m_waits = QUICK

    def _press(self, bar, *names, wait=30):
        for name in names:
            if name:
                bar.press(name)
            for _ in range(wait):
                bar.step()

    def _memory_card_page(self):
        options = self.m_editor.m_options
        options.open()
        options.m_timer.stop()
        self._press(options, None, *['down'] * 5, 'confirm', None)
        page = options.m_screen.m_menu.m_manager.m_page
        self.assertIs(page, options.m_screen.m_menu.m_pages['memory_card'])
        return options

    def test_options_save_and_load(self):
        options = self._memory_card_page()
        self._press(options, 'confirm')
        self.assertIsNotNone(options.m_dialog)
        self.assertFalse(options.m_slots.isHidden())
        self._press(options, 'confirm', 'up', 'confirm', 'confirm', None)
        self.assertIsNone(options.m_dialog)
        self.assertTrue(options.m_slots.isHidden())
        self.assertEqual(self.m_store.m_cards.m_conditions[0], 'save')
        self.assertIs(options.m_screen.m_menu.m_manager.m_page,
                      options.m_screen.m_menu.m_list)
        self.m_store.m_settings['difficulty'] = 3
        self._press(options, 'confirm', None, 'down', 'confirm')
        self._press(options, 'confirm', 'confirm', 'confirm', None)
        self.assertIsNone(options.m_dialog)
        self.assertEqual(self.m_store.m_settings['difficulty'], 1)

    def test_a_card_can_be_swapped_while_the_game_asks(self):
        options = self._memory_card_page()
        self._press(options, 'confirm')
        choice = options.m_slots.m_slots[0]
        choice.setCurrentIndex(choice.findData('full'))
        choice.activated.emit(choice.currentIndex())
        self._press(options, 'confirm')
        self.assertIn('Not enough free space',
                      options.m_dialog.m_window.m_lines[0])

    def test_auto_save_on_the_way_out(self):
        options = self._memory_card_page()
        self.m_store.m_settings['auto_save'] = 0
        self._press(options, 'cancel', None, 'cancel')
        self.assertIsNotNone(options.m_dialog)
        self.assertTrue(options.active())
        self._press(options, 'up', 'confirm', None, None, None, None, None)
        self.assertFalse(options.active())
        self.assertEqual(self.m_store.m_cards.m_conditions[0], 'save')

    def test_loading_brings_the_cards_back(self):
        store, bar = self.m_store, self.m_editor.m_card_screens
        count = len(store.saves()[0])
        dialog = store.save_dialog(0)
        play(dialog, (None, 'up', 'confirm', 'confirm'))
        store.finish(dialog)
        for app_id, first in ((45, ('confirm', None, None)), (44, (None,))):
            store.saves()[0] = store.saves()[0][:1]
            bar.open(app_id)
            bar.m_timer.stop()
            self._press(bar, None, None, *first, 'select', None, None)
            self.assertIsNotNone(bar.m_dialog, app_id)
            self._press(bar, 'confirm', 'confirm', 'confirm', None, None)
            self.assertIsNone(bar.m_dialog, app_id)
            self.assertEqual(len(store.saves()[0]), count)
            self.assertEqual(bar.m_screen.m_screen.m_row.m_count
                             if app_id == 45 else
                             bar.m_screen.m_row.m_count, count)
            bar.stop()

    def test_a_card_file_in_a_slot(self):
        store, folder = self.m_store, tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        cards, path = store.m_cards, Path(folder.name) / 'Mcd001.ps2'
        cards.make(0, path)
        menu = self.m_editor.m_card_button.menu()
        menu.aboutToShow.emit()
        self.assertIn('Slot 1: Mcd001.ps2',
                      [one.text() for one in menu.actions()])
        slots = self.m_editor.m_options.m_slots
        slots.refresh()
        self.assertEqual([one.currentText() for one in slots.m_slots],
                         ['Mcd001.ps2: no save yet', 'No save yet'])
        store.m_ranking = (('FIRST', 1, 999),) * 20
        dialog = store.save_dialog(0)
        play(dialog, (None, 'up', 'confirm', 'confirm'))
        store.finish(dialog)
        store.m_ranking, count = None, len(store.saves()[0])
        store.saves()[0] = []
        dialog = store.load_dialog()
        play(dialog, (None, 'confirm', 'confirm', 'confirm'))
        self.assertTrue(store.finish(dialog))
        self.assertEqual(len(store.saves()[0]), count)
        options = self.m_editor.m_options
        options.open()
        options.m_timer.stop()
        self.assertEqual(options.m_screen.m_entries[0], ('FIRST', 1, 999))
        slots.m_slots[0].setCurrentIndex(
            slots.m_slots[0].findData('full'))
        slots._swap(0)                              # the file is out again
        self.assertEqual((cards.m_paths[0], cards.m_conditions[0]),
                         (None, 'full'))

    def test_the_letters_of_a_real_save(self):
        from arika.screens.options_menu_preview import _glyph
        font = self.m_editor.m_options.m_view.m_font
        for letter in '\uff0d\uff5e\ufffd\uff71\u2460A':
            self.assertGreaterEqual(_glyph(font, letter), 0)

    def test_what_a_match_changed(self):
        store = self.m_store
        card = store.saves()[0][0]
        self.assertIsNone(store.save_changed([card]))   # no Auto-Save
        store.m_settings['auto_save'] = 0
        self.assertIsNone(store.save_changed([]))
        dialog = store.save_changed([card])
        self.assertEqual(dialog.m_slots, [0, None])

    def test_the_dialog_is_painted_above_the_fade(self):
        from PySide6 import QtGui as G
        options = self._memory_card_page()
        self._press(options, 'confirm')
        shown = options.dialog_commands()
        self.assertTrue(shown)

        def picture(above):
            image = G.QImage(512, 448, G.QImage.Format.Format_RGB32)
            image.fill(0)
            painter = G.QPainter(image)
            options.m_view.paint(painter, [], 1.0, above=above)
            painter.end()
            return image
        self.assertNotEqual(picture(shown), picture(()))


if __name__ == '__main__':
    unittest.main()
