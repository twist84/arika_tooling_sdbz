"""The match inside the Main menu tab: keys, mouse and cameras."""
import contextlib
import io
import os
import random
from types import SimpleNamespace
import unittest

import numpy as np

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
    from PySide6.QtTest import QTest
except ImportError:
    C = None
else:
    from arika.fight import fight_preview as preview
    from arika.fight.fight_overlay import c_overlay
    from arika.fight.ball_ring import c_ball_ring
    from arika.fight.fight_overlay import NAMES
    from arika.fight.fight_screen import DIGITS, name_letters, sprite
    from arika.fight.fighter import AHEAD, BACK, GUARD, HEAVY, JUMP, LIGHT, UP
    from arika.menu.menu_editor import c_menu_editor
    from arika.fight.fight import CHANGE, GIVE_UP, NEXT, SAME
    from arika.fight.game import c_duel, c_run
    from arika.fight.fight_preview import LADDER
    from arika.screens.native_cards import c_card
    from arika.screens.native_gains import c_card_results, c_gains
    from arika.fight.rewards import c_reward
    from arika.boot.native_loading import ORIGINAL, TRAINING, VERSUS
    from arika.fight.skills import c_skills


class c_nothing:
    """A match and its view, without files or graphics."""

    SEEN = (30.0, 20.0, 40.0), (0.0, 10.0, 0.0), 0.0, 30.0
    m_size = 8, 4, 1

    def __init__(self, *_, **more):
        self.m_more = more
        self.m_camera = self.m_eyes = self.m_renderer = self
        self.m_seen, self.m_steady = self.SEEN, True
        self.m_steps, self.m_drawn, self.m_skipped = [], [], 0
        self.m_fighters = [self, self]
        self.m_rounds = self.m_words = self
        self.m_result = self.m_finale = self.m_gains = self.m_asks = None
        self.m_training = more.get('training')
        self.m_numbers, self.m_computers = (4, 26), (None, None)
        self.m_ring = c_ball_ring(0b0010)

    def camera(self):
        return self.SEEN

    def tell(self, tally, records):
        self.m_records = records
        self.m_tally, self.m_won, self.m_went_on = tally, None, 0

    def winner(self):
        return getattr(self, 'm_won', None)

    def go_on(self):
        self.m_won, self.m_went_on = None, self.m_went_on + 1

    def letters(self):
        return []

    def eyes(self, who):
        return who

    def sprites(self, _bars=True):
        return [sprite(DIGITS, 10, 20, 0, 3, 1, (1, 0, -1, 1), (
            1.0, 0.0, 0.0, 1.0))]

    def names(self):
        return name_letters(0, 'KRILLIN')

    def dark(self):
        return 0.0

    def pauses(self):
        return self.winner() is None

    def skip(self):
        self.m_skipped += 1

    def over(self):
        return False

    def white(self):
        return False

    def step(self, buttons=None):
        if buttons is not None:
            self.m_steps.append(list(buttons))

    def restart(self):
        self.m_steps.clear()

    def reset(self):
        pass

    def set_scale(self, scale):
        self.m_size = 8 * scale, 4 * scale, 1

    def picture(self, **view):
        self.m_drawn.append(view)
        return bytes(4 * self.m_size[0] * self.m_size[1])


@unittest.skipIf(C is None, 'needs PySide6')
class c_bar_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m_app = W.QApplication.instance() or W.QApplication([])

    def setUp(self):
        self.m_old = preview.c_fight, preview.c_fight_view
        preview.c_fight, preview.c_fight_view = c_nothing, c_nothing
        self.addCleanup(self._restore)
        self.m_editor = c_menu_editor()
        self.addCleanup(self.m_editor.deleteLater)
        self.m_bar, self.m_canvas = self.m_editor.m_fight, (
            self.m_editor.m_canvas)
        self.assertTrue(self.m_editor.fight(3, (4, 26)))
        self.m_bar.m_timer.stop()

    def _restore(self):
        preview.c_fight, preview.c_fight_view = self.m_old

    def test_scenes_and_who_plays(self):
        for on, mode, versus in ((True, VERSUS, True), (False, 1, False)):
            self.m_bar.m_scenes.setChecked(on)
            skills = [c_skills(('attack',)), c_skills()] if on else None
            cards = c_card(name='A', fighter=4), None
            self.m_bar.open(3, (4, 26), 'ab', mode, skills=skills,
                            cards=cards)
            self.m_bar.m_timer.stop()
            self.assertEqual(self.m_bar.m_fight.m_more, {
                'scenes': on, 'versus': versus or None,
                'computers': [None, None if versus else 0], 'run': None,
                'training': None, 'skills': skills, 'cards': cards,
                'duel': None})

    def test_somebody_who_joined_goes_on_alone(self):
        bar, went, run = self.m_bar, [], c_run(4)
        bar.leads.connect(went.append)
        duel = c_duel(run)
        duel.m_match = dict(fighters=[4, 26], costumes=[0, 1], skills=[
            c_skills(), c_skills()], cards=[None, None])
        runs, goes_on = [], duel.goes_on
        duel.goes_on = lambda winner: runs.append(goes_on(winner)) or runs[0]
        bar.open(3, (4, 26), 'ab', ORIGINAL, duel=duel)
        bar.m_timer.stop()
        self.assertEqual(bar.m_fight.m_more['computers'], [None, None])
        self.assertTrue(bar.m_fight.m_more['versus'])
        bar.m_fight.m_won = 1
        for _frame in range(900):
            bar.step()
            if went:
                break
        bar.m_timer.stop()
        self.assertEqual(went, [LADDER])
        self.assertEqual((runs[0].m_number, runs[0].m_row, runs[0].m_pad),
                         (26, 1, 1))
        bar.m_run = runs[0]                         # with the own controller
        self.assertEqual((bar._seat(0), bar._seat(1)), (1, 0))

    def demo(self):
        """The ranking at the title, with a fight of nothing after it."""
        bar, went = self.m_bar, []
        bar.leads.connect(went.append)
        old, preview.c_demo_fight = preview.c_demo_fight, c_nothing
        self.addCleanup(setattr, preview, 'c_demo_fight', old)
        bar.m_files = {}
        self.assertFalse(bar.ready())
        bar.demo(3)
        bar.m_timer.stop()
        bar.stop()
        bar.m_demo = preview.c_demo()
        bar._begin(*bar._maker()())
        bar.m_timer.stop()
        bar.m_ranking = preview.c_title_ranking()
        self.assertTrue(bar.active())
        return bar, went

    def test_the_demo_fight_follows_the_ranking(self):
        bar, went = self.demo()
        for frame in range(2000):
            bar.step()
            # The stage below it lives on.
            self.assertEqual(len(bar.m_fight.m_steps), frame + 1)
            if bar.m_ranking is None:
                break
            self.assertEqual(bar.m_fight.m_skipped, 0)
        self.assertEqual((bar.m_fight.m_skipped, went), (1, []))
        bar.m_fight.over = lambda: True
        bar.step()
        self.assertEqual((went, bar.active()), (['logos'], False))

    def test_start_leads_from_the_demo_to_the_title(self):
        for fights in False, True:
            bar, went = self.demo()
            if fights:
                bar.m_ranking.m_next = preview.FIGHT
                bar.step()
                self.assertIsNone(bar.m_ranking)
            bar.pad(1, 'start', True, False)
            self.assertEqual((went, bar.active()), (['title'], False))
            self.assertIsNone(bar.m_menu)

    def test_the_computer_plays_as_one_of_ten(self):
        first, second = self.m_bar.m_plays
        second.setCurrentIndex(10)
        second.activated.emit(10)
        self.m_bar.m_timer.stop()
        self.assertEqual(self.m_bar.m_fight.m_more['computers'], [None, 9])
        self.assertIsNone(self.m_bar.m_fight.m_more['versus'])
        self.assertEqual(first.count(), 11)

    def _ends(self, result, run):
        """A match of the original game ends so; where does it lead?"""
        led = []
        self.m_bar.leads.disconnect()
        self.m_bar.leads.connect(led.append)
        match = run.match()
        self.assertTrue(self.m_editor.fight(
            match['stage'], match['fighters'], 'ab', ORIGINAL, run))
        self.m_bar.m_timer.stop()
        self.assertFalse(self.m_bar.m_who[0].isEnabled())
        if result == NEXT:
            run.won()
        self.m_bar.m_fight.m_result = result
        self.m_bar.step()
        self.m_bar.m_timer.stop()
        return led

    def test_a_game_for_one_goes_on(self):
        run = c_run(1, chooser=random.Random(2))
        self.assertEqual(self._ends(NEXT, run), [preview.LADDER])
        self.assertIs(self.m_bar.m_run, run)
        self.assertEqual(self._ends(CHANGE, run), [preview.SELECT])
        self.assertEqual(self._ends(SAME, run), [])
        self.assertIs(self.m_bar.m_fight.m_more['run'], run)
        self.assertEqual(self.m_bar.numbers(), run.match()['fighters'])

    def test_a_game_for_one_ends(self):
        run = c_run(1, chooser=random.Random(2))
        for result in (GIVE_UP, NEXT):
            run.m_place = 6
            led = self._ends(result, run)
            self.assertFalse(self.m_bar.playing())
            self.assertTrue(self.m_bar.active())
            for _frame in range(9500 if result == NEXT else 600):
                self.m_bar.step()
            self.assertEqual(led, [preview.TITLE])
            self.assertFalse(self.m_bar.active())

    def _press(self, *keys, frames=25):
        for key in keys:
            QTest.keyClick(self.m_canvas, getattr(C.Qt.Key, 'Key_' + key))
            for _frame in range(frames):
                self.m_bar.step()

    def test_a_slow_computer_draws_less_but_plays_as_fast(self):
        bar, seen = self.m_bar, []
        bar.m_timer.stop()
        bar.m_timer = SimpleNamespace(isActive=lambda: True, stop=int)
        bar.step = lambda: seen.append(bar.m_behind)
        bar.m_clock, bar.m_due = None, 0.0
        bar._tick(10.0)
        self.assertEqual(seen, [False])
        for index in range(1, 21):              # twenty pictures in a second
            bar._tick(10.0 + index / 20)
        self.assertAlmostEqual(len(seen), 61, delta=1)
        self.assertEqual(seen.count(False), 21)
        del seen[:]
        for index in range(1, 121):             # a timer that is too fast
            bar._tick(11.0 + index / 120)
        self.assertAlmostEqual(len(seen), 60, delta=1)
        self.assertNotIn(True, seen)
        del seen[:]
        bar._tick(60.0)                         # it stood still for a while
        self.assertEqual(seen, [True, True, True, False])

    def test_the_pictures_of_the_menus_are_kept(self):
        wanted = {path for path, _index in preview.TEXTURES.values()}
        self.m_bar.load_archive_assets(dict.fromkeys(
            [*wanted, 'dis/d05/other.pix'], b''))
        self.assertEqual(set(self.m_bar.m_files), wanted)

    def test_the_pause_menu_stops_the_match(self):
        steps = self.m_bar.m_fight.m_steps
        self.m_bar.step()
        before = len(steps)
        self._press('Return', 'Down', 'Up')
        self.assertIsNotNone(self.m_bar.m_menu)
        self.assertEqual(len(steps), before)
        self._press('Return')
        self.assertIsNone(self.m_bar.m_menu)
        self.assertGreater(len(steps), before)
        self._press('Return', 'Escape')                 # back, not out
        self.assertIsNone(self.m_bar.m_menu)
        self.assertTrue(self.m_bar.playing())

    def test_whose_commands_are_listed(self):
        fight = self.m_bar.m_fight
        for computers, listed in (
                ((None, None), (4, 26)), ((None, 3), (4, None)),
                ((2, None), (None, 26)), ((0, 1), (4, 26))):
            fight.m_computers = computers
            self.assertTrue(self.m_bar.pause())
            self.assertEqual(self.m_bar.m_menu.m_numbers, listed)
            self.m_bar.m_menu = None

    def test_training_has_its_room_and_menu(self):
        self.m_bar.open(3, (4, 26), 'ab', TRAINING)
        self.m_bar.m_timer.stop()
        self.assertEqual(self.m_bar.m_stage.currentData(), 10)
        self.assertFalse(self.m_bar.m_stage.isEnabled())
        self.assertTrue(self.m_bar.m_who[1].isEnabled())
        fight = self.m_bar.m_fight
        self.assertIs(fight.m_training, self.m_bar.m_training)
        fight.train = fight.m_more.get
        self.assertTrue(self.m_bar.pause())
        self.assertIsInstance(self.m_bar.m_menu, preview.c_training_pause)
        self.m_bar.open(3, (4, 26), 'ab', VERSUS)
        self.m_bar.m_timer.stop()
        self.assertIsNone(self.m_bar.m_fight.m_training)
        self.assertTrue(self.m_bar.m_stage.isEnabled())

    def test_the_second_player_pauses(self):
        self.m_bar.m_plays[1].setCurrentIndex(0)
        self.m_bar.m_fight.m_computers = None, 3
        self._press('M')
        self.assertIsNone(self.m_bar.m_menu)        # a computer plays it
        self.m_bar.m_fight.m_computers = None, None
        self._press('M', 'K')
        self.assertEqual(self.m_bar.m_menu.m_player, 1)
        page = self.m_bar.m_menu.m_manager.m_page
        self.assertEqual(page.m_row, 1)
        self._press('Down', 'Return', 'Z')          # the first one cannot
        self.assertEqual(page.m_row, 1)
        self._press('M')
        self.assertIsNone(self.m_bar.m_menu)

    def test_leaving_by_the_pause_menu(self):
        led = []
        self.m_bar.leads.disconnect()
        self.m_bar.closed.disconnect()
        self.m_bar.leads.connect(led.append)
        self.m_bar.closed.connect(lambda: led.append('closed'))
        self._press('Return', 'Up', 'Up', 'Z', 'Up', 'Z')
        self.assertFalse(self.m_bar.playing())
        self.assertTrue(self.m_editor.fight(3, (4, 26)))
        self.m_bar.m_timer.stop()
        self._press('Return', 'Down', 'Down', 'Z', 'Up', 'Z')
        self.assertEqual(led, ['closed', preview.SELECT])

    def test_the_results_of_two_players(self):
        led, fight = [], self.m_bar.m_fight
        self.m_bar.leads.disconnect()
        self.m_bar.leads.connect(led.append)
        fight.m_tally.count(1)
        fight.m_won = 1
        self._press('Right', frames=80)
        self.assertEqual(fight.m_steps[-1], [0, 0])
        self.assertEqual([side.m_wins for side in (
            self.m_bar.m_results.m_sides)], [0, 1])
        self._press('X', 'Return')              # neither means anything
        self.assertIsNotNone(self.m_bar.m_results)
        self._press('Z', frames=40)
        self.assertIsNone(self.m_bar.m_results)
        self.assertEqual(fight.m_went_on, 1)
        fight.m_won = 0
        self._press('Right', frames=80)
        self._press('K', 'O', frames=40)        # the other one's keys
        self.assertEqual(led, [preview.SELECT])
        self.assertFalse(self.m_bar.playing())

    def test_cards_learn_in_versus(self):
        cards = [c_card(fighter=4, level=1), None]
        self.m_editor.fight(3, (4, 26), cards=cards)
        self.m_bar.m_timer.stop()
        fight = self.m_bar.m_fight
        self.assertEqual([bool(one) for one in fight.m_records],
                         [True, False])
        fight.m_won = 0
        self.m_bar.step()
        self.assertEqual((cards[0].wins, fight.m_records[0].against), (1, 1))
        for _frame in range(300):
            self.m_canvas.grab()
            self.m_bar.step()
        self.assertEqual(cards[0].wins, 1)          # only once

    def test_how_long_wins_count(self):
        tally = self.m_bar.m_tally
        self.m_editor.fight(3, (4, 26), counts_on=True)
        self.m_bar.m_timer.stop()
        self.assertIs(self.m_bar.m_fight.m_tally, tally)
        self.m_editor.fight(3, (4, 26))
        self.m_bar.m_timer.stop()
        self.assertIsNot(self.m_bar.m_fight.m_tally, tally)

    def _last(self):
        self.m_bar.step()
        return self.m_bar.m_fight.m_steps[-1]

    def test_the_chosen_match_is_set_up(self):
        self.assertEqual(self.m_bar.numbers(), [4, 26])
        self.assertEqual(self.m_bar.m_stage.currentData(), 3)
        self.assertIs(self.m_editor.submenu(), self.m_bar)

    def test_held_keys_are_buttons_of_both_players(self):
        for key in ('Key_Right', 'Key_Space', 'Key_J', 'Key_I'):
            QTest.keyPress(self.m_canvas, getattr(C.Qt.Key, key))
        self.assertEqual(self._last(), [AHEAD | JUMP, BACK | UP])
        QTest.keyRelease(self.m_canvas, C.Qt.Key.Key_Space)
        self.assertEqual(self._last(), [AHEAD, BACK | UP])
        QTest.keyPress(self.m_canvas, C.Qt.Key.Key_X)
        self.assertEqual(self._last(), [AHEAD | GUARD, BACK | UP])
        QTest.keyRelease(self.m_canvas, C.Qt.Key.Key_X)
        QTest.keyPress(self.m_canvas, C.Qt.Key.Key_Z)
        QTest.keyPress(self.m_canvas, C.Qt.Key.Key_H)
        self.assertEqual(self._last(), [AHEAD | LIGHT, BACK | UP | HEAVY])
        self.m_bar.release()
        self.assertEqual(self._last(), [0, 0])

    def test_sprites_are_painted_over_the_picture(self):
        overlay, white = c_overlay({}), np.full((1, 2, 4), 255, np.uint8)
        overlay.m_pictures[DIGITS] = white
        image = G.QImage(512, 448, G.QImage.Format.Format_RGBA8888)
        for dark, color in ((0.0, '#ff0000'), (1.0, '#000000')):
            image.fill(0xFF0000FF)
            painter = G.QPainter(image)
            overlay.paint(painter, self.m_bar.m_fight.sprites(), dark)
            painter.end()
            self.assertEqual(image.pixelColor(12, 20).name(), color)

    def test_dragging_frees_the_camera_and_nothing_else(self):
        self.m_bar.step()
        self.assertEqual(self.m_bar.m_view.m_drawn[-1], {})
        point = C.QPoint(40, 40)
        QTest.mousePress(self.m_canvas, C.Qt.MouseButton.LeftButton, pos=point)
        QTest.mouseMove(self.m_canvas, C.QPoint(90, 60))
        QTest.mouseRelease(self.m_canvas, C.Qt.MouseButton.LeftButton)
        self.m_bar.drag(50, 20)
        self.assertEqual(self._last(), [0, 0])
        eye, target, _roll, _view = self.m_bar.m_view.m_drawn[-1]['camera']
        self.assertAlmostEqual(target[1], 10)
        self.assertNotAlmostEqual(eye[0], 30)

    def test_flying_moves_only_the_free_camera(self):
        self.m_bar.set_camera(preview.FREE)
        before = self.m_bar.view()['camera'][0]
        QTest.keyPress(self.m_canvas, C.Qt.Key.Key_W)
        self.assertEqual(self._last(), [0, 0])
        self.assertNotEqual(self.m_bar.view()['camera'][0], before)

    def test_c_goes_through_the_cameras(self):
        seen = []
        for _ in range(4):
            QTest.keyClick(self.m_canvas, C.Qt.Key.Key_C)
            seen.append(self.m_bar.m_camera.currentData())
        self.assertEqual(seen, [('free', None), ('eyes', 0), ('eyes', 1),
                                ('game', None)])

    def test_pause_stops_the_match_but_not_the_picture(self):
        QTest.keyClick(self.m_canvas, C.Qt.Key.Key_P)
        drawn = len(self.m_bar.m_view.m_drawn)
        self.m_bar.step()
        self.assertEqual(self.m_bar.m_fight.m_steps, [])
        self.assertGreater(len(self.m_bar.m_view.m_drawn), drawn)

    def test_sharp_doubles_the_picture(self):
        self.m_bar.m_sharp.setChecked(True)
        self.assertEqual(self.m_bar.m_picture.width(), 16)

    def test_escape_goes_back_to_the_menu(self):
        QTest.keyClick(self.m_canvas, C.Qt.Key.Key_Escape)
        self.assertIsNone(self.m_editor.submenu())
        self.assertIn('app 42', self.m_editor.m_navigation_status.text())

    def test_every_picture_over_a_match_is_kept(self):
        self.m_bar.load_archive_assets(dict.fromkeys(NAMES.values(), b''))
        self.assertEqual(set(self.m_bar.m_files), set(NAMES.values()))

    def test_the_gains_of_a_card_are_shown(self):
        fight, heard = self.m_bar.m_fight, []
        card = c_card(fighter=4, level=1)
        fight.m_gains = c_card_results(c_gains(card, c_reward(
            fought=60, balls=4)), won=False)
        fight.gains_seen = lambda: setattr(fight, 'm_gains', None)
        self.m_bar.m_sound.scene = heard.append
        self.m_bar.step()
        self.assertIs(self.m_bar.m_results, fight.m_gains)
        for _frame in range(900):
            self.m_canvas.grab()
            self.m_bar.step()
            if fight.m_gains is None:
                break
        self.assertIsNone(self.m_bar.m_results)
        self.assertEqual(heard, [36])
        self.assertEqual(fight.m_ring.m_new, 0b0100)

    def test_an_error_ends_the_match_at_once(self):
        def fails(_buttons):
            raise ValueError('no such wall')
        closed, told = [], io.StringIO()
        self.m_bar.closed.connect(lambda: closed.append(True))
        self.m_bar.m_fight.step = fails
        with contextlib.redirect_stderr(told):
            for _frame in range(3):
                self.m_bar.step()
        self.assertEqual(told.getvalue().count('Traceback'), 1)
        self.assertEqual(closed, [True])
        self.assertFalse(self.m_bar.active())
        self.assertIn('ValueError: no such wall', self.m_bar.m_failed)

    def test_the_menu_leads_to_the_match(self):
        self.m_bar.stop()
        cards = self.m_editor.m_card_screens
        cards.m_match = dict(stage=5, fighters=[9, 12], costumes=[0, 2])
        self.m_editor.close_card_screen()
        self.assertTrue(self.m_bar.active())
        self.assertEqual(self.m_bar.numbers(), [9, 12])
        self.assertEqual(self.m_bar.m_colors, ['a', 'c'])

    def test_without_files_it_says_so(self):
        self._restore()
        self.assertFalse(self.m_editor.fight())
        self.assertFalse(self.m_bar.active())
        self.assertIn('cannot be shown',
                      self.m_editor.m_navigation_status.text())


if __name__ == '__main__':
    unittest.main()
