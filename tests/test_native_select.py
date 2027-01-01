"""Character, stage and opponent screens: models, original code, menu tab."""
import importlib.util
import os
from pathlib import Path
import random
import unittest

import select_oracle
import select_stage_oracle
from arika.fight.game import c_run
from arika.screens.native_card_data import ALL_BALLS, FIGHTERS as NAMES
from arika.screens.native_cards import c_card
from arika.screens.native_select import (
    ORIGINAL, TRAINING, VERSUS, Z_SURVIVOR, c_native_select_screen)
from arika.screens.native_select_data import (
    CELLS, COLOR_ORDER, FIGHTERS, LOCKED, NEED_CARD, RATINGS, SQUARES)
from arika.screens.native_select_flow import c_native_select_flow
from arika.screens.native_skill_data import OWN_SKILLS, SKILL_TEXTS
from arika.screens.native_stage_select import (
    FACES, ORDER, ORDER_ALL, PLACE_OF, THUMBS, c_native_ladder_screen,
    c_native_stage_select_screen)

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
HAS_QT = importlib.util.find_spec('PySide6') is not None
CARD = c_card('\uff21', 1, 6, 10, 2, power=1234567, balls=ALL_BALLS)


def run(screen, frames, pressed=(), second=()):
    """Press once, then wait; returns every sound."""
    sounds = list(screen.step(pressed, second))
    for _ in range(frames):
        sounds += screen.step()
    return sounds


def texts(screen):
    return [entry[4] for entry in screen.draw() if entry[0] == 'text']


def finish(screen, presses=30):
    """Confirm on both controllers until the screen ends."""
    for _ in range(presses):
        run(screen, 40, ('confirm',), ('confirm',))
        if screen.m_result:
            break
    return screen.m_result


class c_model_tests(unittest.TestCase):
    def test_each_mode_leads_to_its_screen(self):
        for mode, expected in ((ORIGINAL, 'ladder'), (VERSUS, 'stage'),
                               (TRAINING, 'ladder')):
            screen = c_native_select_screen(mode)
            run(screen, 60)
            self.assertEqual(finish(screen), expected, mode)

    def test_cancel_leaves(self):
        screen = c_native_select_screen(ORIGINAL)
        run(screen, 100)
        run(screen, 60, ('cancel',))
        self.assertEqual(screen.m_result, 'menu')

    def test_z_survivor_needs_a_card(self):
        screen = c_native_select_screen(Z_SURVIVOR)
        run(screen, 70)
        self.assertIn(NEED_CARD[0], texts(screen))
        run(screen, 60, ('cancel',))
        self.assertEqual(screen.m_result, 'menu')
        screen = c_native_select_screen(Z_SURVIVOR, [CARD])
        run(screen, 70)
        self.assertNotIn(NEED_CARD[0], texts(screen))

    def test_a_second_player_joins_with_start(self):
        screen = c_native_select_screen(ORIGINAL)
        run(screen, 60)
        run(screen, 40, (), ('start',))
        self.assertEqual(screen.m_other, 1)
        self.assertEqual(finish(screen), 'stage')

    def test_the_fight_against_who_joined(self):
        run_ = c_run(4)
        run_.m_place = 3
        flow = c_native_select_flow([CARD], ORIGINAL, random.Random(1),
                                    run=run_, joined=True)
        self.assertEqual(flow.m_screen.m_other, 1)
        for _again in range(60):
            run(flow, 20, ('confirm',), ('confirm',))
            if flow.m_state == 'done':
                break
        match = flow.match()
        self.assertNotIn('run', match)
        self.assertEqual(len(match['fighters']), 2)
        duel = match['duel']
        self.assertIs(duel.goes_on(0), run_)
        self.assertEqual((run_.m_row, run_.m_place), (1, 3))
        run_.goes_on()                              # beaten by the computer
        self.assertEqual(run_.m_row, 0)
        other = duel.goes_on(1)
        self.assertEqual((other.m_number, other.m_row, other.m_place),
                         (match['fighters'][1], 1, 0))

    def test_the_stage_strip(self):
        screen = c_native_stage_select_screen(0)
        run(screen, 60)
        run(screen, 2, ('left',))
        self.assertEqual(screen.m_map.m_stage, 4)
        for _ in range(4):
            run(screen, 2, ('left',))
        self.assertEqual(screen.m_map.m_stage, 2)
        run(screen, 2, ('down',))
        self.assertEqual(screen.m_map.m_stage, 2)
        run(screen, 2, ('up',))
        self.assertEqual(screen.m_map.m_stage, 9)
        self.assertEqual(finish(screen), 'match')

    def test_a_random_stage_can_be_the_night_one(self):
        for roll, expected in ((100, (8, 9)), (900, (1, 2))):
            screen = c_native_stage_select_screen(0, roll=lambda: roll)
            run(screen, 60)
            while screen.m_shuffle[screen.m_shown] not in (1, 2):
                screen.step()
            screen.step(('confirm',))
            self.assertIn(screen.m_map.m_stage, expected)

    def test_the_ladder_shows_one_more_opponent(self):
        opponents = [1, 2, 3, 4, 5, 9, 10]
        screen = c_native_ladder_screen(opponents, 2, 5)
        self.assertEqual(screen.m_faces, [1, 2, 0, 0, 0, 0, 0])
        run(screen, 100)
        self.assertEqual(screen.m_faces, [1, 2, 3, 0, 0, 0, 0])
        run(screen, 140)
        self.assertEqual(screen.m_result, 'match')

    def test_the_flow_ends_with_the_match(self):
        for mode in (ORIGINAL, Z_SURVIVOR, VERSUS, TRAINING):
            flow = c_native_select_flow([CARD], mode, random.Random(1))
            run(flow, 60)
            if mode == ORIGINAL:            # covered neither before nor after
                while type(flow.m_screen) is c_native_select_screen:
                    run(flow, 20, ('confirm',))
                    self.assertEqual(flow.fade(), 0.0)
            finish(flow)
            run(flow, 300)
            self.assertEqual((flow.m_state, flow.m_result),
                             ('done', 'match'), mode)
            self.assertEqual(flow.step(('confirm',)), ())

    def test_a_stage_of_ones_own(self):
        for mode, stages in ((ORIGINAL, (5,)), (Z_SURVIVOR, (5,)),
                             (VERSUS, (5,)), (TRAINING, None)):
            forced = [5]
            flow = c_native_select_flow([CARD], mode, random.Random(1),
                                        forces=lambda: forced[0])
            finish(flow)
            if stages:
                self.assertEqual(flow.match()['stage'], 5, mode)
            else:                               # which has a room of its own
                self.assertNotEqual(flow.match()['stage'], 5)
        flow = c_native_select_flow([CARD], ORIGINAL, random.Random(1),
                                    forces=lambda: forced[0])
        run(flow, 60)
        while type(flow.m_screen) is c_native_select_screen:
            run(flow, 20, ('confirm',))
        self.assertEqual(flow.m_screen.m_map.m_stage, 5)    # on the map, too
        forced[0] = 12
        self.assertEqual(flow.match()['stage'], 12)     # from the next match
        forced[0] = None
        self.assertEqual(flow.match()['stage'], flow.m_run.m_stages[0])

    def test_costumes_count_from_nought(self):
        screen = c_native_select_screen(VERSUS)
        cursor = screen.m_cursors[0]
        self.assertEqual(cursor.costume(), 0)       # `p01a`, not `p01b`
        cursor.place(4)
        cursor.m_color = 2
        self.assertEqual(cursor.costume(), 6)

    def test_the_run_has_the_card_that_is_kept(self):
        flow = c_native_select_flow([CARD], ORIGINAL, random.Random(1))
        run(flow, 60)
        run(flow, 40, ('down',))
        while type(flow.m_screen) is c_native_select_screen:
            run(flow, 20, ('confirm',))
        self.assertIs(flow.m_run.m_card, CARD)      # so that it learns

    def test_only_original_shows_the_stage_select(self):
        for mode in (ORIGINAL, VERSUS):
            flow = c_native_select_flow([], mode, random.Random(1))
            run(flow, 100, (), ('start',) if mode == ORIGINAL else ())
            if mode == ORIGINAL:
                run(flow, 40, (), ('start',))
            seen = set()
            for _ in range(60):
                run(flow, 40, ('confirm',), ('confirm',))
                seen.add(type(flow.m_screen))
            self.assertEqual(flow.m_result, 'match')
            self.assertEqual(c_native_stage_select_screen in seen,
                             mode == ORIGINAL)

    def test_tables_fit_together(self):
        self.assertEqual(set(CELLS), FIGHTERS)
        self.assertLess(LOCKED, FIGHTERS)
        for table in (SQUARES, COLOR_ORDER, OWN_SKILLS, FACES, NAMES):
            self.assertEqual(set(table), FIGHTERS)
        self.assertEqual(NAMES, {fighter: RATINGS[fighter][0]
                                 for fighter in FIGHTERS})
        for skills in OWN_SKILLS.values():
            for text, _command in skills:
                self.assertTrue(text in SKILL_TEXTS or
                                text in range(len(SKILL_TEXTS)))
        for stages in (*ORDER, *ORDER_ALL):
            self.assertLessEqual(set(stages), set(PLACE_OF) & set(THUMBS))


@unittest.skipUnless(ELF, 'set SDBZ_EU_BETA_ELF to compare with the game')
class c_original_code_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m_elf = Path(ELF).read_bytes()

    def _play(self, seed, frames, load=0.0):
        chooser, options = select_oracle.random_options(seed)
        pads = select_oracle.random_pads(chooser, frames, load=load)
        return select_oracle.compare_select(self.m_elf, pads, **options)

    def test_original_matches(self):
        self._play(0, 260)

    def test_versus_matches(self):
        self._play(1, 260)

    def test_training_matches(self):
        self._play(2, 260)

    def test_z_survivor_with_cards_matches(self):
        self._play(19, 260)

    def test_original_with_cards_matches(self):
        self._play(20, 260)

    def test_versus_with_cards_matches(self):
        self._play(17, 200)

    def test_loading_matches(self):
        self.assertGreater(self._play(77, 450, 0.03)[3], 0)

    def test_both_saves_match(self):
        self._play(129, 260)
        self._play(131, 200)

    def test_loading_both_saves_matches(self):
        self.assertGreater(self._play(196, 420, 0.03)[3], 0)

    def test_the_notice_for_two_players_matches(self):
        """Both of them move the one window, at twice the speed."""
        pads = ([((), ())] * 40 + [((), ('left',)), (('confirm',), ())] +
                [((), ())] * 40)
        for player, second in ((0, False), (1, False), (1, True)):
            result = select_oracle.compare_select(
                self.m_elf, pads, mode=Z_SURVIVOR, player=player,
                second=second)
            self.assertGreater(result[2], 0)

    def test_the_ladder_matches(self):
        for seed in (0, 2, 4):
            self.assertEqual(select_stage_oracle.random_run(
                self.m_elf, seed, 300)[0], 'match')

    def test_the_stage_select_matches(self):
        for seed in (1, 3):
            self.assertEqual(select_stage_oracle.random_run(
                self.m_elf, seed, 320)[0], 'match')

    def test_every_stage_matches(self):
        """Along the whole strip, with the night stages."""
        for unlocked in (False, True):
            native = select_stage_oracle.c_native_stages(
                self.m_elf, None, unlocked, True)
            model = c_native_stage_select_screen(1, unlocked)
            pads = [((), ())] * 40
            for _ in range(len(model.m_columns)):
                pads += [((), (name,)) for name in ('right', 'up', 'down')]
            pads += [((), ())] * 3
            select_stage_oracle.compare_stages(native, model, pads)

    def test_the_comparison_notices_a_change(self):
        native = select_stage_oracle.c_native_stages(
            self.m_elf, ([1] * 7, 1, 3))
        model = c_native_ladder_screen([2] * 7, 1, 3)
        with self.assertRaisesRegex(AssertionError, 'divergence'):
            select_stage_oracle.compare_stages(native, model, [((), ())] * 5)


@unittest.skipUnless(HAS_QT, 'PySide6 required')
class c_editor_tests(unittest.TestCase):
    def setUp(self):
        from PySide6 import QtWidgets as W
        from arika.menu.menu_editor import c_menu_editor
        from test_menu_editor_navigation import synthetic_menu_pix
        from test_native_options_menu import synthetic_archive
        self.m_app = W.QApplication.instance() or W.QApplication([])
        self.m_editor = c_menu_editor(native=False)
        self.m_editor.load_textures(synthetic_menu_pix())
        self.m_bar = self.m_editor.m_card_screens
        self.addCleanup(self.m_editor.close)
        self.addCleanup(self.m_bar.stop)
        self.assertEqual(
            self.m_editor.load_submenu_assets(synthetic_archive()), ())

    def _open(self, item):
        self.m_editor.set_item(item)
        self.assertEqual(self.m_editor.inspect_route()['next_app_id'], 10)
        self.assertIs(self.m_editor.submenu(), self.m_bar)
        self.m_bar.m_timer.stop()
        self._frames(60)

    def _frames(self, count):
        for _ in range(count):
            self.m_bar.step()

    def test_the_list_of_stages_forces_one(self):
        combo = self.m_editor.m_stage_combo
        self.assertEqual(
            [combo.itemData(index) for index in range(combo.count())],
            [None, *range(1, 10), 12])
        self._open(0)
        self.assertIsNone(self.m_bar.m_screen.m_forces())
        combo.setCurrentIndex(combo.findText("Enma's Palace"))
        self.assertEqual(self.m_bar.m_screen.m_forces(), 4)

    def test_four_rows_open_it_in_their_mode(self):
        for item, title, mode in ((0, 'Original', ORIGINAL),
                                  (1, 'Z Survivor', Z_SURVIVOR),
                                  (2, 'Versus', VERSUS),
                                  (4, 'Training', TRAINING)):
            self._open(item)
            self.assertEqual(self.m_bar.m_title.text(), title)
            self.assertEqual(self.m_bar.m_screen.m_mode, mode)
            self.assertFalse(self.m_bar.m_start.isHidden())
            self.m_bar.m_examples.setChecked(
                not self.m_bar.m_examples.isChecked())
            self.assertEqual(self.m_bar.m_screen.m_mode, mode)
            self.m_bar.stop()

    def test_the_second_controller(self):
        from PySide6 import QtCore as C, QtGui as G
        self._open(0)
        self.m_bar.m_second.setChecked(True)
        event = G.QKeyEvent(C.QEvent.Type.KeyPress, C.Qt.Key.Key_Space,
                            C.Qt.KeyboardModifier.NoModifier)
        self.assertTrue(self.m_bar.key(event, True))
        self._frames(2)
        self.assertEqual(self.m_bar.m_screen.m_screen.m_other, 1)

    def test_the_second_player_has_keys(self):
        from PySide6 import QtCore as C, QtGui as G

        def press(key):
            event = G.QKeyEvent(C.QEvent.Type.KeyPress, key,
                                C.Qt.KeyboardModifier.NoModifier)
            self.assertTrue(self.m_bar.key(event, True))
            self._frames(2)
        self._open(0)
        screen = self.m_bar.m_screen.m_screen
        self.assertNotEqual(screen.m_other, 1)
        press(C.Qt.Key.Key_M)
        self.assertEqual(screen.m_other, 1)
        self._frames(60)
        press(C.Qt.Key.Key_L)
        self.assertFalse(self.m_bar.m_queue_2)

    def test_it_ends_with_a_match(self):
        from PySide6 import QtCore as C, QtGui as G
        self._open(2)
        image = G.QImage(256, 224, G.QImage.Format.Format_RGB32)
        painter = G.QPainter(image)
        self.m_editor.render(painter, C.QRectF(0, 0, 256, 224))
        painter.end()
        for turn in range(60):
            if not self.m_bar.active():
                break
            self.m_bar.m_second.setChecked(bool(turn % 2))
            self.m_editor.inspect_route()
            self._frames(40)
        self.assertIsNone(self.m_editor.submenu())
        self.assertEqual(len(self.m_bar.m_match['fighters']), 2)
        # Its files are not there in this test.
        self.assertIn('match cannot be shown',
                      self.m_editor.m_navigation_status.text())

    def test_cancel_returns_to_the_main_menu(self):
        self._open(0)
        self.m_bar.m_examples.setChecked(False)
        self.m_bar.m_timer.stop()
        self._frames(100)
        self.m_editor.inspect_route(True)
        self._frames(90)
        self.assertIsNone(self.m_editor.submenu())
        self.assertIn('app 42', self.m_editor.m_navigation_status.text())


if __name__ == '__main__':
    unittest.main()
