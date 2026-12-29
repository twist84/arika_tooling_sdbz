"""The Main menu tab runs the native state unless told otherwise."""
import importlib.util
import os
import unittest

from arika_menu_navigation import MENU_ITEM_NAMES, c_menu_navigation

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
HAS_QT = importlib.util.find_spec('PySide6') is not None


class c_way_tests(unittest.TestCase):
    def test_every_item_can_be_reached_from_every_other(self):
        for start in range(len(MENU_ITEM_NAMES)):
            for goal in range(len(MENU_ITEM_NAMES)):
                with self.subTest(start=start, goal=goal):
                    menu = c_menu_navigation()
                    menu.m_selected = start
                    presses = 0
                    while menu.way_to(goal) is not None:
                        before = menu.m_selected, menu.m_previous
                        direction = menu.way_to(goal)
                        self.assertEqual(
                            (menu.m_selected, menu.m_previous), before)
                        self.assertTrue(menu.move(direction))
                        presses += 1
                        self.assertLess(presses, 7)
                    self.assertEqual(menu.m_selected, goal)


@unittest.skipUnless(HAS_QT, 'PySide6 required')
class c_editor_tests(unittest.TestCase):
    def setUp(self):
        from PySide6 import QtWidgets as W
        from arika_menu_editor import c_menu_editor
        from test_arika_menu_editor_navigation import synthetic_menu_pix
        from test_arika_native_options_menu import synthetic_archive
        self.m_app = W.QApplication.instance() or W.QApplication([])
        self.m_editor = editor = c_menu_editor()
        self.addCleanup(editor.close)
        self.addCleanup(editor.m_options.stop)
        self.addCleanup(editor.m_card_screens.stop)
        editor.load_textures(synthetic_menu_pix())
        editor.load_submenu_assets(synthetic_archive())

    def _run(self, frames):
        for _ in range(frames):
            self.m_editor.step_native()

    def test_the_timeline_is_deprecated_and_out_of_sight(self):
        editor = self.m_editor
        self.assertTrue(editor.m_native_mode)
        self.assertEqual(
            [editor.m_lifecycle_combo.itemText(index) for index in range(2)],
            ['Native logical state', 'Diagnostic timeline (deprecated)'])
        hidden = (editor.m_lifecycle_row, editor.m_comparison_row,
                  editor.m_time_slider, editor.m_match_button)
        self.assertTrue(all(widget.isHidden() for widget in hidden))
        editor.m_details.setChecked(True)
        self.assertFalse(editor.m_lifecycle_row.isHidden())
        self.assertTrue(editor.m_time_slider.isHidden())
        editor.set_native(False)
        self.assertFalse(any(widget.isHidden() for widget in hidden))
        editor.m_details.setChecked(False)          # there is a way back
        self.assertFalse(editor.m_lifecycle_row.isHidden())

    def test_it_plays_while_it_can_be_seen(self):
        editor = self.m_editor
        self.assertFalse(editor.m_playing)
        editor.show()
        self.assertTrue(editor.m_playing)
        editor.hide()
        self.assertFalse(editor.m_playing)
        editor.show()
        self.assertTrue(editor.m_playing)
        editor.press_play()
        editor.hide()
        editor.show()
        self.assertFalse(editor.m_playing, 'the user has paused it')

    def test_the_item_list_walks_and_confirm_opens(self):
        editor = self.m_editor
        editor.m_item_combo.setCurrentIndex(6)
        editor.inspect_route()                      # waits for the walk
        self._run(300)
        self.assertEqual(editor.m_item, 6)
        self.assertTrue(editor.m_options.active())
        editor.m_options.stop()

    def test_cancel_fades_out_and_reports_the_route(self):
        editor, routes = self.m_editor, []
        editor.route_completed.connect(routes.append)
        self._run(120)
        self.assertEqual(editor.m_fade.m_value, 0.0)
        editor.inspect_route(True)
        self._run(25)
        self.assertGreater(editor.m_fade.m_value, 0.0)
        self._run(25)
        self.assertEqual([route['next_app_id'] for route in routes], [3])

    def test_the_fade_covers_the_picture(self):
        from PySide6 import QtCore as C, QtGui as G
        images = []
        for frames in (0, 100):
            self._run(frames)
            image = G.QImage(256, 192, G.QImage.Format.Format_RGB32)
            painter = G.QPainter(image)
            self.m_editor.render(painter, C.QRect(0, 0, 256, 192))
            painter.end()
            images.append(image)
        black = G.QColor(0, 0, 0)
        points = [(x, y) for x in range(8, 256, 40) for y in range(8, 192, 40)]
        self.assertTrue(all(
            images[0].pixelColor(*point) == black for point in points))
        self.assertTrue(any(
            images[1].pixelColor(*point) != black for point in points))


if __name__ == '__main__':
    unittest.main()
