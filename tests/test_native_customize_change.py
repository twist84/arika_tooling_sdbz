"""Changing a card: model, comparison with the original code, menu tab."""
import importlib.util
import os
from pathlib import Path
import unittest

import customize_oracle as oracle
from arika.screens.native_card_inherit import (
    SYSTEM, TECHNIQUE, c_offer, inherit)
from arika.screens.native_card_sheet import c_card_sheet
from arika.screens.native_cards import c_card
from arika.screens.native_customize import c_native_customize_screen
from arika.screens.native_skill_tree import train

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
HAS_QT = importlib.util.find_spec('PySide6') is not None
LOOK, TRAIN, INHERIT, SKILLS, COLOR, RENAME = range(6)
TYPING = 160                    # frames until the menu's text is complete


def grown(fighter, skills=9, **fields):
    """A card that has learned so many skills."""
    card = c_card('ABCD', fighter, 1)
    while skills and train(card):
        skills -= 1
    for name, value in fields.items():
        setattr(card, name, value)
    return card


class c_player:
    """Presses buttons and answers the memory card dialogs at once."""

    def __init__(self, *cards):
        self.m_model = c_native_customize_screen(cards)
        self.m_events = []
        self.wait(40)
        self.press('confirm', 90)                   # the first line
        self.press('confirm', 120)                  # the first card

    def wait(self, frames, pressed=()):
        for frame in range(frames):
            self.m_model.step(pressed if frame == 0 else ())
            for event in self.m_model.m_events:
                self.m_events.append(event)
                self.m_model.saved()

    def press(self, name, frames=30):
        self.wait(frames, (name,))

    def choose(self, line, frames=120):
        self.wait(TYPING)
        for _ in range(line):
            self.press('down', 3)
        self.press('confirm', frames)

    def screen(self):
        return self.m_model.m_screen

    def card(self):
        return self.m_model.saves()[0][0]

    def texts(self):
        return ''.join(entry[4] for entry in self.m_model.draw()
                       if entry[0] == 'text')


class c_model_tests(unittest.TestCase):
    def test_a_young_card_trains(self):
        player = c_player(grown(1, 0, points=700))
        player.choose(TRAIN)
        self.assertIn('Skill', player.texts())
        for _ in range(12):
            player.press('confirm', 60)
            if player.card().extra:
                break
        self.assertEqual((player.card().extra, player.card().level,
                          player.card().points), (1, 2, 0))
        self.assertEqual(player.card().path[0], 1)

    def test_lines_that_do_not_fit_are_refused(self):
        player = c_player(grown(1, 0))
        for line in (TRAIN, INHERIT):
            with self.subTest(line=line):
                player.wait(TYPING)
                stage = player.screen().m_stage
                player.press('down', 3)
                player.press('confirm')
                self.assertEqual(player.screen().m_stage, stage)

    def test_a_grown_card_inherits(self):
        player = c_player(grown(1, rank=2), grown(2))
        player.choose(INHERIT)
        player.press('right')
        player.press('confirm', 120)
        self.assertIn('Select Inherited Skill', player.texts())
        self.assertIn('From VEGETA', player.texts())
        player.wait(TYPING)
        player.press('confirm', 400)
        card = player.card()
        self.assertEqual((card.first_skills, card.rank, card.level,
                          card.taken), (1 << 1, 1, 6, 1))
        self.assertIn('G. Slicer', player.texts())

    def test_a_colour_the_card_has(self):
        player = c_player(grown(1, colors=0b100101))
        player.choose(COLOR)
        player.press('right')
        self.assertEqual(player.screen().m_sheet.m_index, 2)
        player.press('left')
        player.press('left')
        self.assertEqual(player.screen().m_sheet.m_index, 5)
        player.press('confirm', 60)
        self.assertEqual(player.card().color, 5)

    def test_a_new_name(self):
        player = c_player(grown(1))
        player.choose(RENAME)
        player.press('confirm', 60)
        for name in ('cancel', 'cancel', 'confirm'):    # ABCD, then the "A"
            player.press(name, 3)
        for name in ['right'] * 10 + ['down'] * 5:
            player.press(name, 3)
        player.press('confirm', 90)
        self.assertEqual(player.card().name, 'ABA')

    def test_leaving_offers_to_save_what_changed(self):
        player = c_player(grown(1, colors=3))
        player.choose(COLOR)
        player.press('right')
        player.press('confirm', 90)
        player.wait(TYPING)
        player.press('cancel', 90)
        self.assertEqual(player.m_events, [('save all', 1)])
        self.assertIn('Select a Character Card', player.texts())
        player.press('cancel', 90)
        self.assertIsNone(player.screen())

    def test_select_asks_for_the_memory_card(self):
        player = c_player(grown(1))
        player.wait(TYPING)
        player.press('cancel', 90)
        player.press('select', 90)
        self.assertEqual(player.m_events, [('save all', 0), ('load', None)])
        self.assertIn('Select a Character Card', player.texts())


class c_part_tests(unittest.TestCase):
    def test_what_a_card_can_inherit(self):
        card, other = grown(1), grown(2, third_skills=1 << 7 | 1 << 3)
        offer = c_offer(card, other)
        self.assertEqual(offer.m_new, (1, 3))       # Omega Charge stays
        self.assertEqual(offer.name(SYSTEM, 3), 'Senzu Bean')
        self.assertEqual(offer.m_can, (True, card.third_skills != 1 << 3))
        inherit(card, TECHNIQUE, 1, -1)
        self.assertFalse(c_offer(card, other).m_can[TECHNIQUE])
        inherit(card, TECHNIQUE, 4, 1)              # takes the old place
        self.assertEqual(card.first_skills, 1 << 4)

    def test_the_gauge_drains_by_one_skill(self):
        for points, rank, left in ((700, 0, (0.0, 0)), (350, 2, (350 / 1300, 1))):
            with self.subTest(points=points, rank=rank):
                sheet = c_card_sheet()
                sheet.set(c_card('A', 1, 1, points=points, rank=rank))
                sheet.open()
                for _ in range(12):
                    sheet.update(())
                sheet.run(sheet.DRAIN)
                for _ in range(120):
                    sheet.update(())
                self.assertFalse(sheet.busy())
                self.assertEqual((sheet.m_done, sheet.m_rank), left)


@unittest.skipUnless(ELF, 'SDBZ_EU_BETA_ELF not set')
class c_original_code_tests(unittest.TestCase):
    def _run(self, seed, *lines):
        result = oracle.guided_run(Path(ELF).read_bytes(), seed, 420, lines)
        self.assertGreater(result[2], 10000)

    def test_training_matches(self):
        self._run(3, TRAIN, LOOK)

    def test_inheriting_matches(self):
        self._run(8, INHERIT)

    def test_skills_and_colours_match(self):
        self._run(1, SKILLS, COLOR)

    def test_renaming_matches(self):
        self._run(2, RENAME)


@unittest.skipUnless(HAS_QT, 'PySide6 required')
class c_editor_tests(unittest.TestCase):
    def test_the_tree_stays_inside_its_window(self):
        from PySide6 import QtGui as G, QtWidgets as W
        from arika.screens.card_screens_preview import TEXTURES
        from arika.screens.native_options_menu import sprite
        from arika.screens.options_menu_preview import c_options_menu_view
        from test_native_options_menu import synthetic_archive
        self.m_app = W.QApplication.instance() or W.QApplication([])
        view = c_options_menu_view(TEXTURES)
        self.assertEqual(view.load_archive_assets(synthetic_archive()), ())
        panel = sprite('custom45', 0.0, 0.0, 0.9, (0, 0, 256, 256))
        skill = sprite('custom33', 100.0, 20.0, 0.93, (0, 0, 48, 48),
                       (1.0, 1.0, 0.0, 1.0))
        strip = sprite('custom45', 0.0, 13.0, 0.98, (0, 13, 256, 62),
                       (1.0, 1.0, 1.0, 0.03))
        shine = sprite('custom40', 40.0, 20.0, 0.98, (0, 0, 31, 31),
                       (1.0, 1.0, 1.0, 0.001))
        images = []
        for commands in ([panel], [panel, skill], [panel, strip, skill],
                         [panel, shine]):
            image = G.QImage(256, 256, G.QImage.Format.Format_RGB32)
            image.fill(0)
            painter = G.QPainter(image)
            view.paint(painter, commands, smooth=False)
            painter.end()
            images.append(image.copy(0, 13, 256, 49))
        self.assertNotEqual(images[0], images[1])
        self.assertEqual(images[0], images[2])
        self.assertEqual(images[0], images[3])      # faint, but not a mask

    def test_a_colour_is_kept_for_the_next_visit(self):
        from PySide6 import QtWidgets as W
        from arika.menu.menu_editor import c_menu_editor
        from test_menu_editor_navigation import synthetic_menu_pix
        from test_native_options_menu import synthetic_archive
        application = W.QApplication.instance() or W.QApplication([])
        editor = c_menu_editor(native=False)
        editor.load_textures(synthetic_menu_pix())
        bar = editor.m_card_screens
        self.addCleanup(lambda _application=application: editor.close())
        self.addCleanup(bar.stop)
        self.assertEqual(editor.load_submenu_assets(synthetic_archive()), ())

        def wait(frames):
            for _ in range(frames):
                bar.step()

        def press(*names, frames=60):
            for name in names:
                bar.press(name)
                wait(frames)
        editor.set_item(5)
        editor.inspect_route()
        bar.m_timer.stop()
        wait(40)
        press('confirm', frames=120)
        press('confirm', frames=60 + TYPING)
        press('down', 'down', 'down', 'down', frames=4)
        press('confirm', 'right', 'confirm', frames=70)
        self.assertEqual(bar.m_screen.saves()[0][0].color, 1)
        wait(TYPING)
        press('cancel', frames=100)
        self.assertIsNone(bar.m_dialog)         # Auto-Save is off
        press('cancel', 'cancel', frames=100)
        self.assertIsNone(editor.submenu())
        self.assertEqual(bar.cards()[0].color, 1)


if __name__ == '__main__':
    unittest.main()
