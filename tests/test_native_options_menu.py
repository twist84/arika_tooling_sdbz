"""Options menu: model rules, editor integration and the original code."""
import importlib.util
import os
from pathlib import Path
import random
import struct
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from arika.screens.native_options_data import FONT_FILE, PAGES, TEXTURES
from arika.screens.native_options_menu import (
    c_native_options_menu, c_native_options_screen, default_settings)
from arika.screens.native_ranking import TEXTURES as RANKING_TEXTURES
import options_menu_oracle as oracle

HAS_QT = importlib.util.find_spec('PySide6') is not None
ELF = os.environ.get('SDBZ_EU_BETA_ELF')


def run(menu, presses):
    sounds = []
    for pressed in presses:
        sounds += menu.step(pressed)
    return sounds


def opened(name, **unlocked):
    menu = c_native_options_menu(**unlocked)
    run(menu, oracle.open_page(name))
    return menu


def texts(menu):
    return [entry[4] for entry in menu.draw() if entry[0] == 'text']


class c_model_tests(unittest.TestCase):
    def test_every_page_opens_and_returns_to_its_row(self):
        for name in oracle.PAGES[1:]:
            with self.subTest(name):
                menu = opened(name)
                self.assertIs(menu.m_manager.m_page, menu.m_pages[name])
                run(menu, ([('cancel',)] + [()] * 16) * (
                    2 if name in ('position', 'layout') else 1))
                self.assertIs(menu.m_manager.m_page, menu.m_list)

    def test_values_stop_at_their_limits(self):
        menu = opened('game')
        run(menu, [('right',)] * 9)
        self.assertEqual(menu.m_settings['difficulty'], 3)
        run(menu, [('down',), ('down',)] + [('right',)] * 9)
        self.assertEqual(menu.m_settings['rounds'], 5)
        run(menu, [('left',)] * 9)
        self.assertEqual(menu.m_settings['rounds'], 1)

    def test_default_row_restores_the_page(self):
        menu = opened('sound')
        run(menu, [('right',), ('down',), ('down',), ('left',)])
        self.assertNotEqual(menu.m_settings, default_settings())
        run(menu, [('up',), ('up',), ('up',), ('up',), ('confirm',)])
        self.assertEqual(menu.m_settings, default_settings())

    def test_locked_choices_are_grey_and_silent(self):
        presses = [('down',)] * 5 + [()]
        locked, unlocked = opened('game'), opened('game', wallpapers=True)
        run(locked, presses)
        run(unlocked, presses)
        self.assertEqual(run(locked, [('right',), ('confirm',)]), [])
        self.assertEqual(run(unlocked, [('right',)]), [(0, 1)])
        self.assertIn('Title Logo', texts(unlocked))

    def test_key_config_has_a_window_for_each_player(self):
        menu = opened('keys')
        menu.step((), ('right',))
        self.assertEqual([keys['button_0'] for keys in menu.m_settings['keys']],
                         [0, 1])
        menu.step((), ('cancel',))
        run(menu, [()] * 16)
        self.assertIs(menu.m_manager.m_page, menu.m_list)

    def test_layout_needs_its_button_held(self):
        menu = opened('layout')
        run(menu, [('down',)] * 3 + [('down', 'lower')] * 30)
        self.assertEqual(menu.m_manager.m_page.m_value, [0, 20])
        run(menu, [('cancel',)] + [()] * 16)
        self.assertEqual(menu.m_settings['layout'], [0, 20])

    def test_unknown_input_is_rejected(self):
        with self.assertRaises(ValueError):
            c_native_options_menu().step(('start',))

    def test_screen_fades_around_the_ranking(self):
        screen = c_native_options_screen()
        self.assertEqual((screen.fade(), screen.draw()), (1.0, []))
        for _ in range(15):
            screen.step()
        self.assertEqual((screen.m_state, screen.fade()), ('run', 0.0))
        for pressed in [()] * 9 + [('down',)] * 4 + [('confirm',)]:
            screen.step(pressed)
        while screen.m_state == 'run':
            screen.step()
        self.assertEqual((screen.m_state, screen.draw()), ('fade_out', []))
        for _ in range(15):
            screen.step()
        self.assertEqual((screen.m_state, screen.fade()), ('ranking', 1.0))
        for _ in range(30):
            screen.step()
        self.assertEqual(screen.fade(), 0.0)
        self.assertIn('KRILLIN', [
            entry[4] for entry in screen.draw() if entry[0] == 'text'])
        self.assertEqual(screen.step(('cancel',)), ((0, 3),))
        for _ in range(15):
            screen.step()
        self.assertEqual((screen.m_state, screen.fade()), ('fade_in', 1.0))
        for _ in range(16):
            screen.step()
        self.assertEqual((screen.m_state, screen.m_menu.m_list.m_row),
                         ('run', 4))
        for pressed in [()] * 9 + [('cancel',)] + [()] * 30:
            screen.step(pressed)
        self.assertEqual((screen.m_state, screen.fade()), ('done', 1.0))

    def test_tables_are_consistent(self):
        for name, page in PAGES.items():
            for row in page['rows']:
                if row['kind'] == 'choice':
                    self.assertLess(row['default'], len(row['choices']), name)
                elif row['kind'] == 'number':
                    self.assertIn(row['default'], range(
                        row['low'], row['high'] + 1, row['step']))


def synthetic_pix(sizes):
    """FPIX archive of plain pictures; no game artwork."""
    chunks = []
    for size in sizes:
        pixels = bytes((200, 120, 60, 128)) * (size * size)
        header = struct.pack('<IIIHHBBBBHH', 48 + len(pixels), 0, len(pixels),
                             48, 0, 0, 1, 0, 3, size, size)
        tim2 = (b'TIM2' + struct.pack('<BBH', 4, 0, 1) + bytes(8) + header +
                bytes(48 - len(header)) + pixels)
        chunks.append(b'XPIX' + struct.pack('<I', 32 + len(tim2)) + bytes(24) +
                      tim2)
    start, offsets = 32 + 4 * len(chunks), []
    for chunk in chunks:
        offsets.append(start)
        start += len(chunk)
    return (b'FPIX' + struct.pack('<III', start, len(chunks), 1) + bytes(16) +
            struct.pack('<%dI' % len(chunks), *offsets) + b''.join(chunks))


def synthetic_font():
    """24x24 font with 'O' as its only letter, a filled cell."""
    count = 40 * 96
    data = bytearray(0xA0 + 2 * count + 288)
    data[:4] = b'FFON'
    struct.pack_into('<III', data, 0x10, 40, 95, 1)
    data[0x1C:0x20] = bytes((24, 24, 4, 12))
    struct.pack_into('<H', data, 0xA0 + 2 * (ord('O') - 0x20), 1)
    data[-288:] = b'\xFF' * 288
    return bytes(data)


def synthetic_archive():
    from arika.screens.card_screens_preview import TEXTURES as CARD_TEXTURES
    from arika.boot.native_boot import TEXTURES as BOOT_TEXTURES
    from arika.screens.native_fight_gauges import TEXTURES as GAUGE_TEXTURES
    sizes = {}
    for path, index in (*TEXTURES.values(), *RANKING_TEXTURES.values(),
                        *CARD_TEXTURES.values(), *BOOT_TEXTURES.values(),
                        *GAUGE_TEXTURES.values()):
        sizes[path] = max(sizes.get(path, 0), index + 1)
    files = {path.upper().replace('/', '\\'): synthetic_pix(
        [512 if 'd03' in path else 256] * count)
        for path, count in sizes.items()}
    files[FONT_FILE] = synthetic_font()
    return files


@unittest.skipUnless(HAS_QT, 'PySide6 required')
class c_editor_tests(unittest.TestCase):
    def setUp(self):
        from PySide6 import QtWidgets as W
        from arika.menu.menu_editor import c_menu_editor
        from test_menu_editor_navigation import synthetic_menu_pix
        self.m_app = W.QApplication.instance() or W.QApplication([])
        self.m_editor = c_menu_editor(native=False)
        self.m_editor.load_textures(synthetic_menu_pix())
        self.m_options = self.m_editor.m_options
        self.addCleanup(self.m_editor.close)
        self.addCleanup(self.m_options.stop)

    def _key(self, name, count=20):
        from PySide6 import QtCore as C
        from PySide6.QtTest import QTest
        QTest.keyClick(self.m_editor.m_canvas,
                       getattr(C.Qt.Key, 'Key_' + name))
        self._frames(count)

    def _frames(self, count):
        for _ in range(count):
            self.m_options.step()

    def _open(self):
        self.assertEqual(
            self.m_editor.load_submenu_assets(synthetic_archive()), ())
        self.m_editor.set_item(6)
        self.assertEqual(self.m_editor.inspect_route()['next_app_id'], 46)
        self.assertTrue(self.m_options.active())
        self.m_options.m_timer.stop()
        self._frames(30)

    def test_without_files_only_the_route_is_shown(self):
        self.m_editor.set_item(6)
        self.assertEqual(self.m_editor.inspect_route()['next_app_id'], 46)
        self.assertFalse(self.m_options.active())
        self.assertIn('archive', self.m_editor.m_navigation_status.text())

    def test_other_items_do_not_open_it(self):
        self.m_editor.load_submenu_assets(synthetic_archive())
        for item in range(6):
            self.m_editor.set_item(item)
            self.m_editor.inspect_route()
            self.assertFalse(self.m_options.active())

    def test_keys_change_a_setting_that_is_kept(self):
        self._open()
        self._key('Return')
        self._key('Right')
        self.assertEqual(self.m_options.m_settings['difficulty'], 2)
        self._key('Escape')
        self._key('Escape', 40)
        self.assertFalse(self.m_options.active())
        self.assertIn('app 42', self.m_editor.m_navigation_status.text())
        self._open()
        self.assertEqual(self.m_options.m_settings['difficulty'], 1,
                         'opening an archive starts the settings over')

    def test_buttons_drive_the_open_menu(self):
        self._open()
        self.m_editor.navigate(3)
        self._frames(2)
        self.assertEqual(self.m_options.m_screen.m_menu.m_list.m_row, 1)
        self.assertIsNone(self.m_editor.inspect_route())
        self._frames(20)
        self.m_options.m_second.setChecked(True)
        self.m_editor.navigate(0)
        self._frames(2)
        self.assertEqual([keys['button_0'] for keys in
                          self.m_options.m_settings['keys']], [0, 1])

    def test_native_mode_hands_over(self):
        editor = self.m_editor
        editor.load_submenu_assets(synthetic_archive())
        editor.set_native(True)
        for direction in (0, 3, 3):
            for _ in range(80):
                editor.step_native()
            editor.navigate(direction)
        for _ in range(80):
            editor.step_native()
        self.assertEqual(editor.m_item, 6)
        editor.inspect_route()
        for _ in range(80):
            editor.step_native()
        self.assertTrue(self.m_options.active())
        self.m_options.stop()

    def test_every_page_paints(self):
        from PySide6 import QtCore as C, QtGui as G
        self._open()
        for name in oracle.PAGES[1:]:
            self.m_options.m_screen.m_menu = opened(name)
            image = G.QImage(512, 384, G.QImage.Format.Format_ARGB32)
            image.fill(0)
            painter = G.QPainter(image)
            self.m_editor.render(painter, C.QRect(0, 0, 512, 384))
            painter.end()
            self.assertNotEqual(image.pixelColor(256, 200).alpha(), 0, name)

    def test_ranking_paints_and_returns(self):
        from PySide6 import QtCore as C, QtGui as G
        self._open()
        for _ in range(3):
            self._key('Up', 3)      # the last row, then up to Ranking
        self._key('Return', 40)
        screen = self.m_options.m_screen
        self.assertEqual(screen.m_state, 'ranking')
        self.assertIn('fresh save', self.m_options.m_status.text())
        self.m_options.m_holds['lower'].setChecked(True)
        self._frames(350)
        self.assertTrue(screen.m_ranking.settled())
        image = G.QImage(512, 384, G.QImage.Format.Format_ARGB32)
        image.fill(0)
        painter = G.QPainter(image)
        self.m_editor.render(painter, C.QRect(0, 0, 512, 384))
        painter.end()
        self._key('Escape', 40)
        self.assertEqual((screen.m_state, screen.m_menu.m_list.m_row),
                         ('run', 4))
        self.assertNotIn('fresh save', self.m_options.m_status.text())

    def test_changing_archive_closes_it(self):
        self._open()
        self.m_editor.load_submenu_assets({})
        self.assertFalse(self.m_options.active())
        self.assertFalse(self.m_options.m_view.ready())


@unittest.skipUnless(ELF, 'set SDBZ_EU_BETA_ELF to compare with the game')
class c_original_code_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m_elf = Path(ELF).read_bytes()

    def test_random_input_matches_on_every_page(self):
        for number, name in enumerate(oracle.PAGES):
            chooser = random.Random(number)
            start = [] if name == 'list' else oracle.open_page(name)
            with self.subTest(name):
                oracle.compare_options(
                    self.m_elf, start + oracle.random_presses(chooser, 120),
                    oracle.random_presses(chooser, len(start) + 120, 0.01),
                    wallpapers=number % 2 == 0, narrators=(1, 4))

    def test_every_choice_and_message_matches(self):
        for name in ('game', 'sound', 'monitor', 'memory_card', 'keys'):
            rows = PAGES[name]['rows']
            presses = oracle.open_page(name)
            for row in rows:
                presses += [('right',)] * len(row.get('choices', [0] * 10))
                presses += [('left',)] * 2 + [('down',)]
            with self.subTest(name):
                oracle.compare_options(self.m_elf, presses, presses,
                                       wallpapers=True, narrators=range(1, 6))

    def test_adjustments_match_at_both_limits(self):
        for name, held in (('position', ()), ('layout', ('upper',)),
                           ('layout', ('lower',))):
            for ends in (('up', 'left'), ('down', 'right')):
                with self.subTest(name, held=held, ends=ends):
                    oracle.compare_options(
                        self.m_elf, oracle.open_page(name) +
                        [ends + held] * 24 + [('select',)] + [('cancel',)] +
                        [()] * 14)


if __name__ == '__main__':
    unittest.main()
