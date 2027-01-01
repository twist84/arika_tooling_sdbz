"""The wishes, their menu, the original code beside both, and the tab."""
import copy
import importlib.util
import os
from pathlib import Path
import random
import unittest

import wish_menu_oracle as oracle
from arika.screens.native_card_data import ALL_BALLS, FIGHTERS
from arika.screens.native_cards import c_card
from arika.screens.native_select_data import LOCKED
from arika.screens.native_wish_data import NAMES, PASSED_ON
from arika.screens.native_wish_menu import c_native_wish_menu
from arika.screens.native_wish_scene import c_native_wish_scene
from arika.screens.native_wishes import (
    CLOSED, GRANTED, NEW, OPEN, SECRET, c_wish_book, c_wish_save)

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
ELF = os.environ.get('SDBZ_EU_BETA_ELF')
HAS_QT = importlib.util.find_spec('PySide6') is not None


def goku(**more):
    return c_card('\uff27\uff2f\uff2b\uff35', 1, 3, power=530000,
                  balls=ALL_BALLS, **more)


def book(card=None, save=None, seed=1):
    return c_wish_book(card or goku(), save or c_wish_save(),
                       random.Random(seed).randrange)


def find(wishes, number, shared=False):
    return next(wish for genre in wishes.m_genres for wish in genre
                if (wish.m_number, wish.m_shared) == (number, shared))


class c_rule_tests(unittest.TestCase):
    def test_tables_fit_together(self):
        self.assertEqual(set(NAMES), set(FIGHTERS))
        self.assertEqual(len(PASSED_ON), len(NAMES))
        self.assertEqual(c_wish_save().fighters, set(FIGHTERS) - LOCKED)

    def test_secrets_open_when_they_are_earned(self):
        self.assertEqual(find(book(), 5).state(), SECRET)
        earned = book(goku(wins=40, losses=10))
        self.assertEqual(find(earned, 5).state(), NEW)
        self.assertEqual(find(earned, 5).title(), 'I want to move faster.')
        self.assertEqual(earned.fresh(0), [find(earned, 5)])
        earned.seen(0)
        self.assertEqual(earned.m_card.wishes[5], OPEN)

    def test_a_wish_costs_the_dragon_balls(self):
        card, save = goku(), c_wish_save()
        wishes = book(card, save)
        said = wishes.grant(find(wishes, 1))
        self.assertEqual(said, ('Learned system skill', '"Energy Drain"!'))
        self.assertEqual((card.balls, card.granted, save.wishes), (0, 1, 1))
        self.assertEqual((card.fourth_skills, card.wishes[1]),
                         (0x400, GRANTED))

    def test_a_fighter_is_freed_once(self):
        save = c_wish_save(wishes=2)
        wishes = book(save=save)
        wishes.grant(find(wishes, 0, True))
        self.assertIn(29, save.fighters)
        self.assertEqual(find(book(save=save), 0, True).state(), CLOSED)

    def test_a_reset_card_starts_over(self):
        card = goku(rank=4, own_skills=7, first_skills=1)
        wishes = book(card)
        wishes.grant(find(wishes, 10))
        self.assertEqual((card.level, card.rank, card.skills()), (1, 4, 0))


class c_menu_tests(unittest.TestCase):
    def test_the_second_button_needs_two_wishes(self):
        for wishes, hidden in ((1, True), (2, False)):
            menu = c_native_wish_menu(book(save=c_wish_save(wishes=wishes)))
            menu.step(), menu.step()
            self.assertIs(menu.m_kinds.m_plaques[1].m_hidden, hidden)

    def test_a_secret_is_refused(self):
        menu, guide = c_native_wish_menu(book()), oracle.c_guide(0, 0, 5)
        for _ in range(400):
            sounds = menu.step(guide(menu))
            if (0, 0) in sounds:
                break
        self.assertEqual(sounds, ((0, 0), (0, 0)))
        self.assertFalse(menu.done())

    def test_the_scene_ends_with_a_farewell(self):
        card = goku()
        scene, guide = c_native_wish_scene(
            book(card), random.Random(1)), oracle.c_guide(0, 0, 1)
        voices = []
        for frame in range(2500):
            choosing = scene.m_step == scene._choose
            sounds = scene.step(guide(scene.m_menu) if choosing else (
                ('confirm',) if frame % 30 == 0 else ()))
            voices += [sound for sound in sounds if sound[0] == 8]
            scene.draw()
            if scene.m_state == 'done':
                break
        self.assertEqual(scene.m_result, 'granted')
        self.assertEqual(voices, [(8, 0), (8, 1), (8, 2)])
        self.assertEqual(card.balls, 0)


@unittest.skipUnless(ELF, 'SDBZ_EU_BETA_ELF not set')
class c_original_code_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m_elf = Path(ELF).read_bytes()

    def _walk(self, seed):
        chooser, card, save, rolls = oracle.random_case(seed)
        oracle.compare_wishes(self.m_elf, card, save, rolls,
                              oracle.random_presses(chooser, 420))

    def _grant(self, seed, number, shared):
        """Lead both sides to one wish, whatever else is on offer."""
        _chooser, card, save, rolls = oracle.random_case(seed)
        save.wishes, save.states[:3] = 12, [OPEN] * 3
        save.fighters -= {27, 29, 30}
        card.wishes = bytes(19)
        left = list(rolls)
        wishes = c_wish_book(copy.deepcopy(card), copy.deepcopy(save),
                             lambda count: left.pop(0) % count)
        place = next((kind, genre, row)
                     for kind, genres in enumerate(((0, 1, 2), (3, 4, 5)))
                     for genre, index in enumerate(genres)
                     for row, wish in enumerate(wishes.m_genres[index])
                     if (wish.m_number, wish.m_shared) == (number, shared))
        said, _frames = oracle.compare_wishes(
            self.m_elf, card, save, rolls, oracle.c_guide(*place, 2600))
        self.assertTrue(said)

    def test_random_walks_match(self):
        self._walk(5)
        self._walk(31)

    def test_learning_matches(self):
        self._grant(2, 7, False)

    def test_forgetting_matches(self):
        self._grant(4, 10, False)

    def test_a_new_name_matches(self):
        self._grant(6, 11, False)

    def test_freeing_a_fighter_matches(self):
        self._grant(8, 2, True)


@unittest.skipUnless(HAS_QT, 'PySide6 required')
class c_editor_tests(unittest.TestCase):
    def test_a_wish_from_the_card_to_the_save(self):
        from PySide6 import QtGui as G, QtWidgets as W
        from arika.menu.menu_editor import c_menu_editor
        from test_menu_editor_navigation import synthetic_menu_pix
        from test_native_options_menu import synthetic_archive
        application = W.QApplication.instance() or W.QApplication([])
        editor = c_menu_editor(native=False)
        self.addCleanup(lambda _application=application: editor.close())
        editor.load_textures(synthetic_menu_pix())
        editor.load_submenu_assets(synthetic_archive())
        bar, store = editor.m_card_screens, editor.m_options.m_store
        self.addCleanup(bar.stop)
        store.m_wishes.wishes = 2
        store.m_settings['auto_save'] = 0       # to a card it knows
        store.m_cards.m_conditions[0] = 'save'
        store.m_cards.m_known.add(0)
        bar.open(44)
        bar.m_timer.stop()
        card = store.saves()[0][0]

        def run(frames, *names):
            for name in names or (None,):
                if name:
                    bar.press(name)
                for _ in range(frames):
                    bar.step()
        run(60)
        run(40, 'confirm')
        run(100, 'up', 'confirm')
        self.assertIn('Shenron', bar.m_status.text())
        guide = oracle.c_guide(1, 1, 0)         # Vegeta as the narrator
        image = G.QImage(512, 448, G.QImage.Format.Format_RGB32)
        for frame in range(4000):
            if not bar.active():
                break
            scene = bar.m_screen
            if bar.m_dialog is not None:
                names = ()
            elif scene.m_step == scene._choose:
                names = guide(scene.m_menu)
            else:
                names = ('confirm',) if frame % 30 == 0 else ()
            for name in names:
                bar.press(name)
            bar.step()
            if frame % 200 == 0:
                painter = G.QPainter(image)
                bar.paint(painter)
                painter.end()
        self.assertFalse(bar.active())
        self.assertEqual((card.balls, store.m_wishes.bits), (0, 0x10))
        self.assertEqual(store.m_cards.m_saves[0]['wishes'].bits, 0x10)
        editor.m_options.open()
        self.assertEqual(editor.m_options.m_screen.m_menu.m_narrators, (1,))
        editor.m_options.stop()


if __name__ == '__main__':
    unittest.main()
