"""Dragon Summoning: model, comparison with the original code, menu tab."""
import importlib.util
import os
from pathlib import Path
import random
import unittest

import summoning_oracle as oracle
from arika.screens.native_card_data import (
    ALL_BALLS, FACES, FIGHTERS, FIRST_ICONS, OWN_ICONS, SECOND_ICONS,
    TEXTURES, THIRD_ICONS)
from arika.screens.native_cards import (
    CARD_BYTES, CARDS_PER_SAVE, CURSOR, DENIED, c_card, c_card_panel, c_message_window)
from arika.screens.native_summoning import c_native_summoning_screen

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
HAS_QT = importlib.util.find_spec('PySide6') is not None
FULL = c_card('\uff21', 1, 6, 10, 2, power=1234567, balls=ALL_BALLS)
PART = c_card('\uff22', 2, 3, 10, 2, balls=3)


def run(screen, frames, pressed=()):
    """Press once, then wait; returns every sound."""
    sounds = list(screen.step(pressed))
    for _ in range(frames):
        sounds += screen.step()
    return sounds


def texts(screen):
    return [entry[4] for entry in screen.draw() if entry[0] == 'text']


class c_model_tests(unittest.TestCase):
    def test_only_a_full_card_is_accepted(self):
        screen = c_native_summoning_screen([PART, FULL])
        run(screen, 60)
        self.assertIn('Please select a character card where', texts(screen))
        self.assertEqual(run(screen, 5, ('confirm',)), [DENIED])
        run(screen, 10, ('right',))
        self.assertIs(screen.card(), FULL)
        run(screen, 40, ('confirm',))
        self.assertIn('Is this character card OK?', texts(screen))
        self.assertEqual(run(screen, 5, ('up',)), [CURSOR])
        run(screen, 80, ('confirm',))
        self.assertEqual((screen.m_state, screen.m_result), ('done', 'wish'))

    def test_no_is_the_first_answer_and_keeps_the_card(self):
        screen = c_native_summoning_screen([PART, FULL])
        run(screen, 60)
        run(screen, 10, ('right',))
        run(screen, 40, ('confirm',))
        run(screen, 60, ('confirm',))
        self.assertEqual(screen.m_state, 'run')
        self.assertIs(screen.card(), FULL)
        self.assertIn('Please select a character card where', texts(screen))

    def test_without_cards_it_only_goes_back(self):
        screen = c_native_summoning_screen()
        run(screen, 60)
        self.assertIn('No Character Card.', texts(screen))
        self.assertEqual(run(screen, 5, ('confirm',)), [DENIED])
        run(screen, 90, ('cancel',))
        self.assertEqual(screen.m_result, 'menu')
        self.assertAlmostEqual(screen.fade(), 1.0)

    def test_select_asks_for_the_memory_card_once(self):
        screen = c_native_summoning_screen([FULL])
        run(screen, 60)
        events = []
        screen.step(('select',))
        for _ in range(60):
            screen.step()
            events += screen.m_events
        self.assertEqual(events, [('load', None)])
        screen.loaded([PART])
        run(screen, 40)
        self.assertIs(screen.card(), PART)

    def test_an_unusable_answer_is_refused(self):
        window = c_message_window()
        window.show(('Question', 'Yes', 'No'), window.CHOICE, (1, 2))
        window.m_disabled = frozenset((0,))
        window.open()
        for _ in range(11):
            window.update(())
        self.assertEqual(window.update(('confirm',)), [DENIED])
        self.assertTrue(window.busy())

    def test_power_and_number_line_up(self):
        def places(power, number):
            out, panel = [], c_card_panel(0.0, 0.0)
            panel.set(c_card('', 1, 6, power=power), 0, number)
            panel.draw(out)
            sprites = [entry for entry in out if entry[1] == 'custom38']
            return ([entry[5][0] for entry in sprites if entry[3] == 21.0],
                    [entry[5][0] for entry in sprites if entry[3] == 91.0])
        self.assertEqual(places(1200, 7)[0], [0] * 10 + [9, 90, 18, 0, 0])
        self.assertEqual(places(0, 7)[1], [0, 42, 60, 18, 0])
        self.assertEqual(places(0, 30)[1], [18, 0, 60, 18, 0])

    def test_tables_fit_together(self):
        self.assertEqual(set(FACES), set(FIGHTERS))
        self.assertEqual(set(OWN_ICONS), set(FIGHTERS))
        self.assertLessEqual({face[0] for face in FACES.values()},
                             set(TEXTURES))
        for icons in (FIRST_ICONS, SECOND_ICONS, THIRD_ICONS,
                      *OWN_ICONS.values()):
            for left, top in icons:
                self.assertEqual((left % 24, top % 24), (0, 0))
        self.assertEqual(len(FULL.pack()), CARD_BYTES)


@unittest.skipUnless(ELF, 'set SDBZ_EU_BETA_ELF to compare with the game')
class c_original_code_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m_elf = Path(ELF).read_bytes()

    def test_accepting_a_card_matches(self):
        presses = ([()] * 45 + [('right',)] + [()] * 8 + [('confirm',)] +
                   [()] * 30 + [('up',)] + [('confirm',)] + [()] * 60)
        result, _frames, _commands = oracle.compare_summoning(
            self.m_elf, [PART, FULL], presses)
        self.assertEqual(result, 'wish')

    def test_leaving_matches(self):
        for cards in ((), (FULL,)):
            presses = [()] * 45 + [('cancel',)] + [()] * 70
            self.assertEqual(oracle.compare_summoning(
                self.m_elf, cards, presses)[0], 'menu')

    def test_the_memory_card_dialog_opens_at_the_same_time(self):
        presses = [()] * 45 + [('select',)] + [()] * 90
        oracle.compare_summoning(self.m_elf, [PART, FULL], presses)

    def test_every_fighter_and_skill_picture_matches(self):
        """Scroll through full saves: faces, points, places and icons."""
        chooser = random.Random(5)
        cards = [c_card('\uff21', fighter, level, 500, level % 5, level % 3,
                        own_skills=(1 << len(OWN_ICONS[fighter])) - 1)
                 for fighter in FIGHTERS for level in (0, 4, 5)]
        cards += [c_card('\uff21', 1, 7, first_skills=1 << bit,
                         second_skills=1 << bit % len(SECOND_ICONS),
                         third_skills=1 << bit % len(THIRD_ICONS),
                         fourth_skills=1 << bit % len(THIRD_ICONS))
                  for bit in range(20)]
        cards += [oracle.random_card(chooser) for _ in range(16)]
        self.assertEqual(len(cards), 3 * CARDS_PER_SAVE)
        for first in range(0, len(cards), CARDS_PER_SAVE):
            save = cards[first:first + CARDS_PER_SAVE]
            native = oracle.c_native_summoning(self.m_elf, save)
            model = c_native_summoning_screen(save)
            for _ in range(45):
                native.step(), model.step()
            # Three cards show at once, so every third stop sees them all.
            for number in range(1, CARDS_PER_SAVE + 1):
                if number % 3 == 1:
                    oracle.compare_commands(
                        native.draw(), model.draw(), 'card %d' % number)
                for frame in range(7):
                    pressed = () if frame else ('right',)
                    native.step(pressed), model.step(pressed)

    def test_random_play_matches(self):
        for seed in (1, 4):
            chooser = random.Random(seed)
            cards = [oracle.random_card(chooser)
                     for _ in range(chooser.randrange(2, 6))]
            oracle.compare_summoning(
                self.m_elf, cards, oracle.random_presses(chooser, 220))

    def test_the_comparison_notices_a_change(self):
        native = oracle.c_native_summoning(self.m_elf, [FULL])
        model = c_native_summoning_screen([c_card('\uff21', 1, 6, 11, 2)])
        for _ in range(30):
            native.step(), native.draw(), model.step(), model.draw()
        with self.assertRaisesRegex(AssertionError, 'divergence'):
            oracle.compare_commands(native.draw(), model.draw(), 'changed')


@unittest.skipUnless(HAS_QT, 'PySide6 required')
class c_editor_tests(unittest.TestCase):
    def setUp(self):
        from PySide6 import QtWidgets as W
        from arika.menu.menu_editor import c_menu_editor
        from test_menu_editor_navigation import synthetic_menu_pix
        self.m_app = W.QApplication.instance() or W.QApplication([])
        self.m_editor = c_menu_editor(native=False)
        self.m_editor.load_textures(synthetic_menu_pix())
        self.m_bar = self.m_editor.m_card_screens
        self.addCleanup(self.m_editor.close)
        self.addCleanup(self.m_bar.stop)

    def _open(self):
        from test_native_options_menu import synthetic_archive
        self.assertEqual(
            self.m_editor.load_submenu_assets(synthetic_archive()), ())
        self.assertTrue(self.m_bar.m_view.ready())
        self.m_editor.set_item(3)
        self.assertEqual(self.m_editor.inspect_route()['next_app_id'], 44)
        self.assertIs(self.m_editor.submenu(), self.m_bar)
        self.m_bar.m_timer.stop()
        self._frames(60)

    def _frames(self, count):
        for _ in range(count):
            self.m_bar.step()

    def test_without_files_only_the_route_is_shown(self):
        self.m_editor.set_item(3)
        self.assertEqual(self.m_editor.inspect_route()['next_app_id'], 44)
        self.assertIsNone(self.m_editor.submenu())
        self.assertIn('Dragon Summoning needs',
                      self.m_editor.m_navigation_status.text())

    def test_the_canvas_shows_it(self):
        from PySide6 import QtCore as C, QtGui as G
        self._open()
        images = []
        for _ in range(2):
            image = G.QImage(256, 224, G.QImage.Format.Format_RGB32)
            painter = G.QPainter(image)
            self.m_editor.render(painter, C.QRectF(0, 0, 256, 224))
            painter.end()
            images.append(image)
            self.m_editor.inspect_route()
            self._frames(6)
        self.assertNotEqual(images[0], images[1])

    def test_buttons_lead_to_shenron(self):
        self._open()
        self.m_editor.inspect_route()
        self._frames(40)
        self.m_editor.navigate(2)
        self._frames(1)
        self.m_editor.inspect_route()
        self._frames(90)
        self.assertIs(self.m_editor.submenu(), self.m_bar)
        self.assertEqual(self.m_bar.m_app_id, 43)
        self.assertIn('Shenron', self.m_bar.m_status.text())

    def test_cancel_returns_and_a_fresh_save_has_no_cards(self):
        self._open()
        self.m_bar.m_examples.setChecked(False)
        self.m_bar.m_timer.stop()
        self._frames(60)
        self.assertIn('No Character Card.', texts(self.m_bar.m_screen))
        self.m_editor.inspect_route(True)
        self._frames(90)
        self.assertIsNone(self.m_editor.submenu())
        self.assertIn('app 42', self.m_editor.m_navigation_status.text())


if __name__ == '__main__':
    unittest.main()
