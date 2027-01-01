"""Controllers: what their buttons mean, and a pretended one through SDL."""
import os
from types import SimpleNamespace
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    from PySide6 import QtWidgets as W
    from arika.screens import controller
    from arika.screens.controller import (
        ACTIONS, FAR, NEAR, c_pad_hub, c_pads, c_repeater, fight_buttons)
    from arika.fight.fight import START
    from arika.fight.fighter import GUARD, HEAVY, JUMP, LIGHT
    from arika.menu.menu_editor import c_menu_editor
    from arika.screens.native_options_menu import default_settings
    import test_fight_preview as fights
except ImportError:
    controller = None
sdl2 = controller and controller.sdl2


@unittest.skipIf(controller is None, 'needs PySide6')
class c_meaning_tests(unittest.TestCase):
    def test_key_config_gives_the_buttons_of_a_match(self):
        settings = default_settings()
        held = lambda *names: fight_buttons(names, settings, 0)
        self.assertEqual([held(name) for name in (
            'square', 'triangle', 'cross', 'circle')],
            [LIGHT, HEAVY, GUARD, JUMP])
        self.assertEqual(held('l1'), LIGHT | HEAVY)         # a throw
        self.assertEqual(held('l2'), GUARD | JUMP)          # a dash
        self.assertEqual(held('up', 'right', 'square'), 9 | LIGHT)
        self.assertEqual(held('start', 'select'), 0)
        settings['keys'][0]['button_0'] = 7
        self.assertEqual(held('square'), JUMP)
        self.assertEqual(fight_buttons({'square'}, settings, 1), LIGHT)
        self.assertEqual(len(ACTIONS), 10)

    def test_a_stick_comes_back_before_it_counts_again(self):
        self.assertTrue(controller.tilted(FAR, 'up', ()))
        self.assertFalse(controller.tilted(NEAR, 'up', ()))
        self.assertTrue(controller.tilted(NEAR, 'up', ('up',)))

    def test_directions_repeat(self):
        repeater, seen = c_repeater(), []
        for frame in range(40):
            if repeater.step({'up', 'cross'}, 1 / 60):
                seen.append(frame)
        self.assertAlmostEqual(seen[0], 20, delta=1)
        self.assertEqual([b - a for a, b in zip(seen, seen[1:])],
                         [4] * (len(seen) - 1))
        self.assertEqual(repeater.step(set(), 1 / 60), [])
        self.assertEqual(repeater.step({'up'}, 1 / 60), [])


@unittest.skipIf(controller is None, 'needs PySide6')
class c_editor_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m_app = W.QApplication.instance() or W.QApplication([])

    def setUp(self):
        old = fights.preview.c_fight, fights.preview.c_fight_view
        fights.preview.c_fight = fights.preview.c_fight_view = (
            fights.c_nothing)
        self.addCleanup(lambda: (
            setattr(fights.preview, 'c_fight', old[0]),
            setattr(fights.preview, 'c_fight_view', old[1])))
        self.m_editor = c_menu_editor()
        self.addCleanup(self.m_editor.deleteLater)
        self.m_hub = self.m_editor.m_pads

    def _hold(self, first=(), second=(), seconds=0.0):
        self.m_hub.follow([frozenset(first), frozenset(second)], seconds)

    def _match(self):
        self.assertTrue(self.m_editor.fight(3, (4, 26)))
        self.m_editor.m_fight.m_timer.stop()
        return self.m_editor.m_fight

    def test_both_players_fight(self):
        bar = self._match()
        self._hold({'square', 'left'}, {'cross'})
        self.assertEqual(bar.buttons(), [LIGHT | 4, GUARD])
        self._hold({'left'}, ())
        self.assertEqual(bar.buttons(), [4, 0])
        self._hold()
        self.assertEqual(bar.buttons(), [0, 0])

    def test_who_pauses_has_the_menu(self):
        bar = self._match()
        self._hold((), {'start'})
        self.assertEqual(bar.m_menu.m_player, 1)
        self._hold({'cross'}, ())
        self.assertEqual(bar.m_pressed, [])
        self._hold((), {'down'})
        self._hold((), {'down'}, 0.5)               # it repeats
        self._hold((), {'cross'})
        self.assertEqual(bar.m_pressed, ['down', 'down', 'confirm'])

    def test_start_is_kept_from_the_fighters(self):
        bar = self._match()
        bar.m_fight.pauses = lambda: False          # a scene, for one
        self._hold({'start'})
        self.assertEqual(bar.buttons(), [START, 0])
        self.assertEqual(bar.buttons(), [0, 0])     # once
        self._hold((), {'start', 'square'})
        self.assertEqual(bar.buttons(), [0, START | LIGHT])

    def test_cross_answers_after_a_defeat(self):
        bar = self._match()
        bar.m_fight.m_asks, bar.m_fight.m_choices = object(), []
        self._hold({'cross', 'square'}, {'cross'})
        self.assertEqual(bar.m_fight.m_choices, ['confirm'])
        self.assertEqual(bar.buttons(), [0, 0])

    def test_any_button_hurries_the_results(self):
        bar = self._match()
        bar.m_results = object()
        self._hold({'circle'}, {'square'})
        self._hold({'triangle'}, {'start'})
        self.assertEqual((bar.m_pressed, bar.m_others),
                         (['start', 'cancel'], ['start', 'start']))
        bar.m_results = None

    def test_circle_is_not_a_menu_button(self):
        self.assertNotIn('circle', controller.MENU)
        self.assertEqual((controller.MENU['cross'],
                          controller.MENU['triangle']),
                         ('confirm', 'cancel'))

    def test_only_start_boots_on(self):
        boot = self.m_editor.m_boot
        boot.m_waits, boot.m_screen = False, type(
            'screen', (), {'m_name': 'title'})()
        self._hold({'cross'})
        self.assertEqual(boot.m_queue, [])
        self._hold({'start'})
        self.assertEqual(boot.m_queue, ['start'])
        boot.m_screen = None

    def test_the_main_menu_and_the_options(self):
        editor = self.m_editor
        self._hold({'right'})
        self.assertEqual(len(editor.m_native_input_queue), 1)
        self._hold({'right'}, (), 1.0)              # each press alone
        self.assertEqual(len(editor.m_native_input_queue), 1)
        heard = []
        editor.submenu = lambda: type('bar', (), {
            'pad': lambda _self, *what: heard.append(what)})()
        self._hold({'cross'}, {'circle'})
        self.assertEqual(heard, [(0, 'right', False, False),
                                 (0, 'cross', True, False),
                                 (1, 'circle', True, False)])

    def test_the_options_take_both_controllers(self):
        bar, seen = self.m_editor.m_options, []
        bar.m_view.ready = lambda: True
        self.assertTrue(self.m_editor.open_submenu(46))
        bar.m_timer.stop()
        menu = bar.m_screen.m_menu
        step = bar.m_screen.step
        bar.m_screen.step = lambda *pads: seen.append(
            [set(pad) for pad in pads]) or step(*pads)
        self._hold({'triangle'}, {'down'})
        bar.step()
        self.assertEqual(seen, [[{'cancel', 'down'}]])
        menu.reads_second = lambda: True            # Key Config
        self._hold({'cross'}, {'up'})
        bar.step()
        self.assertEqual(seen[-1], [{'confirm'}, {'up'}])
        self._hold({'circle'})                      # for the Layout page
        self.assertEqual(bar.m_pad_holds, {'lower'})
        self._hold()
        self.assertEqual(bar.m_pad_holds, set())

    def test_two_players_choose(self):
        bar, seen = self.m_editor.m_card_screens, []
        bar.m_view.ready = lambda: True
        self.assertTrue(self.m_editor.open_submenu(10, 3))
        bar.m_timer.stop()
        bar.m_screen.step = lambda *pads: seen.append(pads) or ()
        self._hold({'cross'}, {'start'})
        bar.step()
        self.assertEqual(seen, [(('confirm',), ('start',))])

    def test_a_press_counts_for_one_frame(self):
        presses = ['down', 'down', 'confirm']
        self.assertEqual(controller.taken(presses), ('down', 'confirm'))
        self.assertEqual(controller.taken(presses), ())
        bar, seen = self.m_editor.m_card_screens, []
        bar.m_view.ready = lambda: True
        self.assertTrue(self.m_editor.open_submenu(10, 1))
        bar.m_timer.stop()
        bar.m_screen.step = lambda *pads: seen.append(pads) or ()
        for _time in range(6):                      # while one frame lasts
            self._hold({'down'}, (), 0.5)
            self._hold()
        bar.step()
        bar.step()
        self.assertEqual(seen, [(('down',), ()), ((), ())])

    def test_start_while_loading_does_not_wait(self):
        bar = self._match()
        bar.m_loading = SimpleNamespace(press=lambda: None)
        self._hold({'start'})
        self.assertEqual(bar.m_starts, [False, False])
        bar.m_loading = None

    def test_who_has_which(self):
        self.m_editor.show_pads(['Pad', None])
        self.assertEqual(self.m_editor.m_pad_label.text(),
                         'Player 1: Pad   Player 2: keyboard')


@unittest.skipIf(not sdl2, 'needs PySDL2')
class c_sdl_tests(unittest.TestCase):
    """SDL can pretend a controller, so all of the way is played."""

    def setUp(self):
        self.m_pads = c_pads()
        if self.m_pads.m_error:
            self.skipTest(self.m_pads.m_error)
        self.addCleanup(self.m_pads.close)
        self.m_pads.look()
        if any(self.m_pads.m_pads):
            self.skipTest('a real controller is there')

    def _plug(self):
        index = sdl2.SDL_JoystickAttachVirtual(
            sdl2.SDL_JOYSTICK_TYPE_GAMECONTROLLER, 6, 15, 0)
        self.assertGreaterEqual(index, 0, sdl2.SDL_GetError())
        return index

    def _stick(self, player):
        return sdl2.SDL_GameControllerGetJoystick(
            self.m_pads.m_pads[player][1])

    def test_plugged_pressed_and_pulled(self):
        self._plug()
        self.assertTrue(self.m_pads.look())
        self.assertFalse(self.m_pads.look())
        self.assertIsNotNone(self.m_pads.names()[0])
        stick = self._stick(0)
        sdl2.SDL_JoystickSetVirtualButton(
            stick, sdl2.SDL_CONTROLLER_BUTTON_A, 1)
        sdl2.SDL_JoystickSetVirtualAxis(
            stick, sdl2.SDL_CONTROLLER_AXIS_LEFTX, -32768)
        sdl2.SDL_JoystickSetVirtualAxis(
            stick, sdl2.SDL_CONTROLLER_AXIS_TRIGGERRIGHT, 32767)
        self.assertEqual(self.m_pads.poll(), [
            {'cross', 'left', 'r2'}, frozenset()])
        up = sdl2.SDL_CONTROLLER_BUTTON_DPAD_UP     # goes before the stick
        sdl2.SDL_JoystickSetVirtualButton(stick, up, 1)
        self.assertEqual(self.m_pads.poll()[0], {'cross', 'up', 'r2'})
        self._plug()
        self.assertTrue(self.m_pads.look())
        self.assertNotIn(None, self.m_pads.names())
        sdl2.SDL_JoystickDetachVirtual(0)
        self.assertTrue(self.m_pads.look())
        self.assertIsNone(self.m_pads.names()[0])   # player 2 stays that
        self.assertIsNotNone(self.m_pads.names()[1])
        self.assertEqual(self.m_pads.poll()[0], frozenset())
        sdl2.SDL_JoystickDetachVirtual(0)
        self.m_pads.look()


if __name__ == '__main__':
    unittest.main()
