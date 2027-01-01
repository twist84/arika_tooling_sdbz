"""The loading screen, its thread, and both beside a supplied ELF."""
import gc
import os
from pathlib import Path
import threading
import time
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from arika.boot import native_loading as native
try:
    from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
except ImportError:
    C = None
else:
    from arika.screens import card_screens_preview as cards
    from arika.fight import fight_preview as preview
    from arika.boot import loading_preview as loading
    from arika.menu.menu_editor import c_menu_editor
    from test_fight_preview import c_nothing

ELF = os.environ.get('SDBZ_EU_BETA_ELF')


def run(screen, loaded=lambda _frame: True, pressed=lambda _frame: False):
    """The state after each frame, until it is done."""
    out = []
    while screen.m_state != native.DONE and len(out) < 1000:
        screen.step(loaded(len(out)), pressed(len(out)))
        out.append(screen.m_state)
    return out


class c_screen_tests(unittest.TestCase):
    def test_who_is_shown(self):
        for mode, who in ((native.ORIGINAL, 7), (native.VERSUS, 7),
                          (native.SURVIVOR, 5), (native.TRAINING, 5)):
            self.assertEqual(native.shown_fighter(mode, (5, 7)), who)
        self.assertEqual(native.textures(12, 30), {
            'stage': ('dis/d03/d03t0412.pix', 0),
            'who': ('dis/d03/d03t0530.pix', 0)})
        self.assertIsNone(native.textures(0, 1))
        self.assertIsNone(native.textures(1, 6))

    def test_out_of_the_black_and_back(self):
        screen = native.c_native_loading()
        self.assertEqual(screen.fade(), 1.0)
        states = run(screen)
        self.assertEqual(states.count(native.ARRIVES), native.FADE_FRAMES)
        self.assertIn(len(states) - native.LEAST, (15, 16))
        self.assertEqual((screen.fade(), screen.draw()), (1.0, []))

    def test_it_waits_for_the_files(self):
        states = run(native.c_native_loading(), lambda frame: frame > 300)
        self.assertEqual(states.index(native.LEAVES), 301)

    def test_a_button_goes_on_once_it_is_loaded(self):
        states = run(native.c_native_loading(), lambda frame: frame > 30,
                     lambda _frame: True)
        self.assertEqual(states.index(native.LEAVES), 31)

    def test_the_words_next_stage(self):
        with_words, without = (
            [entry for entry in native.c_native_loading(words).draw()
             if entry[0] == 'sprite'] for words in (True, False))
        self.assertEqual((len(with_words), len(without)), (4, 3))
        self.assertNotIn(native.WORDS[3], [entry[5] for entry in without])


@unittest.skipIf(C is None, 'needs PySide6')
class c_preview_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m_app = W.QApplication.instance() or W.QApplication([])

    def setUp(self):
        self.m_old = (preview.c_fight, preview.c_fight_view, preview.lacking,
                      loading.c_options_menu_view)
        self.m_go, self.m_where = threading.Event(), []
        self.m_painted = painted = []

        class c_pictures:
            def __init__(self, wanted):
                self.m_wanted = wanted

            def load_archive_assets(self, _files):
                pass

            def ready(self):
                return True

            def paint(self, _painter, commands, fade, _smooth):
                painted.append((commands, fade))

        def fight(*_what, **_more):
            self.m_where.append((threading.current_thread(), gc.isenabled()))
            self.m_go.wait(10)
            return c_nothing()
        preview.c_fight, preview.c_fight_view = fight, c_nothing
        preview.lacking = lambda *_: ()
        loading.c_options_menu_view = c_pictures
        self.addCleanup(self._restore)
        self.m_editor = c_menu_editor()
        self.addCleanup(self.m_editor.deleteLater)
        self.m_bar = self.m_editor.m_fight

    def _restore(self):
        self.m_go.set()
        (preview.c_fight, preview.c_fight_view, preview.lacking,
         loading.c_options_menu_view) = self.m_old

    def _open(self, mode=native.VERSUS):
        self.assertTrue(self.m_editor.fight(3, (4, 26), 'ab', mode))
        self.m_bar.m_timer.stop()

    def _until(self, over, frames=400):
        for _frame in range(frames):
            if over():
                return
            self.m_bar.step()
            time.sleep(0.001)
        self.fail('still loading')

    def test_a_match_loads_behind_the_screen(self):
        self._open()
        self.assertTrue(self.m_bar.active())
        self.assertFalse(self.m_bar.playing())
        self.assertIs(self.m_editor.submenu(), self.m_bar)
        for _frame in range(100):
            self.m_bar.step()
        self.assertFalse(self.m_bar.playing())
        self.assertIsNot(self.m_where[0][0], threading.main_thread())
        self.assertFalse(self.m_where[0][1])            # no collecting
        self.assertEqual(self.m_bar.m_loading.m_view.m_wanted,
                         native.textures(3, 26))
        self.m_go.set()
        self._until(self.m_bar.playing)
        self.assertIsNone(self.m_bar.m_loading)
        self.assertTrue(gc.isenabled())

    def test_the_mode_tells_what_is_shown(self):
        self._open(native.TRAINING)
        self.assertEqual(self.m_bar.m_loading.m_view.m_wanted,
                         native.textures(10, 4))
        self.assertFalse(self.m_bar.m_loading.m_screen.m_words)

    def test_escape_leaves_and_the_match_is_forgotten(self):
        self._open()
        thread = self.m_bar.m_loading.m_thread
        self.m_bar.press('cancel')
        self.assertFalse(self.m_bar.active())
        self.m_go.set()
        thread.join(10)
        self.m_bar.step()
        self.assertFalse(self.m_bar.active())
        self.assertTrue(gc.isenabled())

    def test_what_goes_wrong_is_told(self):
        def wrong(*_what, **_more):
            raise ValueError('broken')
        preview.c_fight = wrong
        closed = []
        self.m_bar.closed.connect(lambda: closed.append(True))
        self._open()
        self._until(lambda: closed)
        self.assertFalse(self.m_bar.active())
        self.assertIn('broken', self.m_bar.m_failed)

    def test_it_is_painted(self):
        self._open()
        image = G.QImage(64, 56, G.QImage.Format.Format_RGBA8888)
        painter = G.QPainter(image)
        self.m_bar.paint(painter)
        painter.end()
        self.assertEqual(self.m_painted[-1][1], 1.0)
        self.assertEqual(len(self.m_painted[-1][0]), 4 + 2 * 10)

    def test_keys_go_on(self):
        self._open()
        event = G.QKeyEvent(C.QEvent.Type.KeyPress, C.Qt.Key.Key_Space,
                            C.Qt.KeyboardModifier.NoModifier)
        self.assertTrue(self.m_bar.key(event, True))
        self.assertTrue(self.m_bar.m_loading.m_pressed)

    def test_shenron_has_one_too(self):
        bar, told = self.m_editor.m_card_screens, []

        class c_summoned:
            m_state, m_result, m_events = 'done', 'wish', ()

            def card(self):
                return cards.example_cards()[0]

            def step(self, *_):
                return ()
        old = cards.c_native_wish_scene, bar._stage_maker
        self.addCleanup(lambda: setattr(cards, 'c_native_wish_scene', old[0]))
        cards.c_native_wish_scene = lambda _book, _random, stage: (
            told.append(stage) or c_summoned())
        bar._stage_maker = lambda _card: lambda: ('view', 'stage')
        bar.m_screen, bar.m_app_id = c_summoned(), cards.SUMMONING_APP_ID
        bar.step()
        bar.m_timer.stop()
        self.assertEqual(bar.m_loading.m_view.m_wanted, native.textures(11, 0))
        self.assertFalse(bar.m_loading.m_screen.m_words)
        for _frame in range(native.LEAST + 30):
            if bar.m_loading is None:
                break
            bar.step()
            time.sleep(0.001)
        self.assertEqual((told, bar.m_wish_view, bar.m_app_id),
                         (['stage'], 'view', cards.WISH_APP_ID))
        bar.stop()


@unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
class c_original_tests(unittest.TestCase):
    def setUp(self):
        self.m_elf = Path(ELF).read_bytes()

    def test_the_letters(self):
        from loading_oracle import c_native_letters
        for mode, text in enumerate((native.TEXT, native.SKIP)):
            original = c_native_letters(self.m_elf, mode)
            letters = native.c_letters(text)
            for frame in range(130):
                mine = []
                letters.draw(mine)
                letters.step()
                theirs = [one for one in original.step() if one[3] != ' ']
                self.assertEqual(len(mine), len(theirs))
                for one, two in zip(mine, theirs):
                    self.assertEqual(one[4:], two[3:])
                    for a, b in zip(one[1:4], two[:3]):
                        self.assertAlmostEqual(a, b, 3, frame)

    def test_the_pictures(self):
        from loading_oracle import (
            STAGE_FILES, WHO_FILES, file_names, screen_parts)
        parts, modes = screen_parts(self.m_elf)
        self.assertEqual(parts, [
            (0, *native.SCENE), (1, *native.FIGURE), (0, *native.WORDS),
            (1, *native.NAME)])
        self.assertEqual(modes, [[0, 1, 2, 3], [0, 1, 3]])
        for table, mine, count in ((STAGE_FILES, native.STAGES, 13),
                                   (WHO_FILES, native.WHO, 31)):
            self.assertEqual(
                {index: name for index, name in enumerate(file_names(
                    self.m_elf, table, count)) if name},
                {index: 'dis/d03/' + name for index, name in mine.items()})


if __name__ == '__main__':
    unittest.main()
