"""Booting: the model, the original code beside it, and the menu tab."""
import importlib.util
import os
from pathlib import Path
import random
import unittest

import boot_oracle as oracle
from arika.boot.native_boot import (
    DEMO, HEALTH, MENU, c_display_mode, c_native_boot, c_title, c_video_mode)
from arika.formats.builds import BETA, EUROPE, JAPAN, USA, build_of

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
ELF = os.environ.get('SDBZ_EU_BETA_ELF')
HAS_QT = importlib.util.find_spec('PySide6') is not None


def run(boot, frames, pressed=()):
    """Press once, then wait; returns the names of the screens."""
    names = []
    for frame in range(frames):
        boot.step(pressed if frame == 0 else ())
        if not names or names[-1] != boot.m_name:
            names.append(boot.m_name)
        if boot.m_result:
            break
    return names


class c_model_tests(unittest.TestCase):
    def test_it_goes_to_the_main_menu_by_itself(self):
        boot = c_native_boot()
        self.assertEqual(run(boot, 2000), list(boot.m_order))
        self.assertEqual(boot.m_result, 'menu')

    def test_it_waits_when_told_to(self):
        boot = c_native_boot(by_itself=False)
        run(boot, 1000)
        self.assertEqual(boot.m_name, 'video')

    def test_a_press_takes_the_screen_over(self):
        boot = c_native_boot()
        run(boot, 5)
        run(boot, 1000, ('down',))
        self.assertEqual((boot.m_name, boot.m_app.m_line), ('video', 1))

    def test_every_screen_can_be_skipped(self):
        boot, names = c_native_boot(), []
        while not boot.m_result:
            names.append(boot.m_name)
            boot.skip()
        self.assertEqual(tuple(names), boot.m_order)

    def test_the_test_picture_comes_and_goes(self):
        app = c_video_mode()
        for name in ('', 'up', 'up', 'confirm'):
            app.step((name,) if name else ())
        shown = 0
        for _ in range(600):
            app.step()
            shown += app.draw()[0][0] == 'sprite'
        self.assertGreater(shown, 300)
        self.assertEqual((app.m_phase, app.m_next), (app.CHOOSE, None))

    def test_each_build_begins_in_its_own_way(self):
        for build, first, app in (
                (BETA, 'video', c_video_mode),
                (EUROPE, 'video', c_display_mode)):
            boot = c_native_boot(build=build)
            self.assertIs(type(boot.m_app), app)
            self.assertEqual(run(boot, 2000)[0], first)
            self.assertEqual(boot.m_result, 'menu')
        for build in USA, JAPAN:
            boot = c_native_boot(build=build)
            self.assertEqual(run(boot, 2000), ['health', 'logos', 'title'])

    def test_what_tells_the_builds_apart(self):
        voice, shown = 'ply/p01/p01.ase', 'dis/d03/d03t1201.pix'
        self.assertEqual(build_of({}), BETA)
        self.assertEqual(build_of({
            voice: bytes(362448), 'EFF\\e00\\_e00z.pix': b''}), BETA)
        self.assertEqual(build_of({voice: bytes(362448)}), JAPAN)
        self.assertEqual(build_of({
            voice: bytes(362448), shown: b''}), EUROPE)
        self.assertEqual(build_of({voice: bytes(273536), shown: b''}), USA)

    def test_the_display_mode_of_the_final_version(self):
        app = c_display_mode()
        for _ in range(40):
            app.step()
        self.assertEqual(app.m_phase, app.CHOOSE)
        app.step(('up',))
        self.assertEqual((app.m_line, app.m_sounds), (2, [1]))
        self.assertIn(app.ADVICE[2], [one[4] for one in app.draw()])
        app.step(('confirm',))
        frames = sum(bool(app.step() or 1) and app.draw()[0][1] == (
            'display test') for _ in range(700))
        # It comes up, stays for five seconds, goes, and a second passes.
        self.assertAlmostEqual(frames, 30 + 300 + 30 + 60, delta=8)
        self.assertEqual(app.m_phase, app.CHOOSE)
        app.step(('down',))
        self.assertEqual(app.m_line, 0)
        app.step(('confirm',))
        for _ in range(70):
            app.step()
        self.assertEqual(app.m_next, HEALTH)

    def test_the_movie_comes_before_the_title(self):
        boot = c_native_boot('logos', movie=True)
        boot.skip()
        run(boot, 200)
        self.assertEqual(boot.m_name, 'movie')
        run(boot, 40, ('start',))
        self.assertEqual(boot.m_name, 'title')

    def test_the_title_gives_up_after_twenty_seconds(self):
        app = c_title()
        for _ in range(1250):
            app.step()
        self.assertEqual(app.m_next, DEMO)
        boot = c_native_boot('title', by_itself=False)
        run(boot, 1250)
        self.assertEqual((boot.m_name, boot.m_result), ('title', 'demo'))


@unittest.skipUnless(ELF, 'SDBZ_EU_BETA_ELF not set')
class c_original_code_tests(unittest.TestCase):
    def _compare(self, name, expected, frames=1300, seeds=2):
        elf = Path(ELF).read_bytes()
        self.assertEqual(
            oracle.compare_app(elf, name, [()] * frames)[0], expected)
        for seed in range(seeds):
            oracle.compare_app(elf, name, oracle.random_presses(
                random.Random(seed), name, 600))

    def test_the_video_mode_matches(self):
        self._compare('video', None, 60)
        self.assertEqual(oracle.compare_app(
            Path(ELF).read_bytes(), 'video',
            [(), ('up',), ('confirm',)] + [()] * 100)[0], HEALTH)

    def test_the_health_warning_matches(self):
        self._compare('health', DEMO, seeds=0)

    def test_the_logos_match(self):
        self._compare('logos', MENU)

    def test_the_movie_matches(self):
        self._compare('movie', None, 300)
        self.assertEqual(oracle.compare_app(
            Path(ELF).read_bytes(), 'movie', [()] * 60, ends=20)[0], MENU)

    def test_the_title_matches(self):
        self._compare('title', DEMO)


@unittest.skipUnless(HAS_QT, 'PySide6 required')
class c_editor_tests(unittest.TestCase):
    def setUp(self):
        from PySide6 import QtWidgets as W
        from arika.menu.menu_editor import c_menu_editor
        from test_menu_editor_navigation import synthetic_menu_pix
        from test_native_options_menu import synthetic_archive
        self.m_app = W.QApplication.instance() or W.QApplication([])
        self.m_editor = editor = c_menu_editor()
        self.m_bar = editor.m_boot
        self.addCleanup(editor.close)
        self.addCleanup(self.m_bar.stop)
        editor.load_textures(synthetic_menu_pix())
        editor.load_submenu_assets(synthetic_archive())

    def _run(self, frames):
        for _ in range(frames):
            if self.m_bar.active():
                self.m_bar.step()
            else:
                self.m_editor.step_native()

    def test_the_button_boots_into_the_running_menu(self):
        self.m_editor.m_boot_button.click()
        self.assertIs(self.m_editor.submenu(), self.m_bar)
        self._run(1600)
        self.assertIsNone(self.m_editor.submenu())
        self.assertEqual(self.m_editor.m_native_runtime.m_outer_phase, 2)

    def test_it_waits_to_be_booted(self):
        from arika.boot.boot_preview import WAITS
        for begin in (self.m_editor.boot, self.m_editor.press_play,
                      lambda: self.m_bar.press('confirm'),
                      self.m_bar.restart):
            self.assertTrue(self.m_editor.wait_to_boot())
            self.assertIs(self.m_editor.submenu(), self.m_bar)
            self.assertEqual(self.m_bar.m_status.text(), WAITS)
            self.assertEqual(self.m_bar.m_screen.m_name, 'video')
            self.assertEqual(self.m_bar.m_screen.fade(), 0.0)
            still = self.m_bar.m_screen.draw()
            self.assertTrue(still)
            self.m_bar.press('down')
            self.m_bar.hide(), self.m_bar.show()
            self._run(300)
            self.assertEqual(self.m_bar.m_screen.draw(), still)
            self.assertFalse(self.m_bar.m_timer.isActive())
            begin()
            self._run(400)
            self.assertNotEqual(self.m_bar.m_screen.m_name, 'video')

    def test_cancel_goes_back_to_a_title_that_waits(self):
        self._run(100)
        self.m_editor.inspect_route(True)
        self._run(400)
        self.assertEqual(self.m_bar.m_screen.m_name, 'title')
        self.m_editor.inspect_route()               # Enter is Start here
        self._run(120)
        self.assertIsNone(self.m_editor.submenu())

    def test_the_shortcuts(self):
        self.m_editor.boot()
        self.m_bar.skip()
        self.assertEqual(self.m_bar.m_screen.m_name, 'health')
        self.m_bar.restart()
        self.assertEqual(self.m_bar.m_screen.m_name, 'video')
        self.m_bar.finish()
        self.assertIsNone(self.m_editor.submenu())

    def test_the_status_says_what_is_missing(self):
        self.m_editor.boot('logos')
        self.assertIn('Enter or Space', self.m_bar.m_status.text())
        self.m_bar.skip()
        self.assertIn('MOVIE folder beside INFO.DAT',
                      self.m_bar.m_status.text())

    def test_the_movie_is_found_beside_the_archive(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            info = Path(folder) / 'INFO.DAT'
            self.m_editor.load_movie(info)
            self.assertIsNone(self.m_bar.m_movie_path)
            (Path(folder) / 'MOVIE').mkdir()
            movie = Path(folder) / 'MOVIE' / 'OP_USA.SFD'
            movie.write_bytes(b'not a movie')
            self.m_editor.load_movie(info)
            self.assertEqual(self.m_bar.m_movie_path, movie)
            self.m_editor.boot('logos')
            self.m_bar.skip()
            self.assertEqual(self.m_bar.m_screen.m_name, 'movie')
            player = self.m_bar.m_movie
            player.m_over = True            # as when Qt cannot read it
            self._run(40)
            self.assertEqual(self.m_bar.m_screen.m_name, 'title')
            self.assertIsNone(self.m_bar.m_movie)

    def test_without_qt_multimedia_the_movie_is_skipped(self):
        import sys
        from unittest import mock
        self.m_bar.m_movie_path = Path('movie.sfd')
        import PySide6
        # An earlier test may have left the module on its package.
        self.addCleanup(vars(PySide6).update, {
            name: value for name, value in vars(PySide6).items()
            if name == 'QtMultimedia'})
        vars(PySide6).pop('QtMultimedia', None)
        with mock.patch.dict(sys.modules, {'PySide6.QtMultimedia': None}):
            self.m_editor.boot('logos')
            self.m_bar.skip()
            self.assertEqual(self.m_bar.m_screen.m_name, 'movie')
            self.m_bar.hide(), self.m_bar.show()
            self._run(40)
        self.assertEqual(self.m_bar.m_screen.m_name, 'title')

    def test_without_files_the_menu_stays(self):
        self.m_editor.load_submenu_assets({})
        self.assertFalse(self.m_editor.boot())
        self.assertIsNone(self.m_editor.submenu())
        self.assertIn('needs an opened archive',
                      self.m_editor.m_navigation_status.text())

    def test_white_and_black_fades(self):
        from PySide6 import QtGui as G
        self.m_editor.boot('logos')
        for expected in ((255, 255, 255), (0, 0, 0)):
            image = G.QImage(512, 448, G.QImage.Format.Format_RGB32)
            painter = G.QPainter(image)
            self.m_bar.paint(painter)
            painter.end()
            self.assertEqual(
                image.pixelColor(20, 20).getRgb()[:3], expected)
            self.m_bar.skip()                       # the title starts black


if __name__ == '__main__':
    unittest.main()
