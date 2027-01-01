"""Shows the native card screens inside the Main menu tab.

`c_card_screens_bar` runs them from the keyboard and the tab's buttons. The
pictures and the font come from the opened archive; nothing here ships game
artwork. A fresh save has no character cards, so the bar offers example ones.
"""
import random

from PySide6 import QtCore as C, QtGui as G, QtWidgets as W

from arika.screens.memory_card_preview import (
    c_card_slots, c_dialog_host, c_save_store)
from arika.screens.native_card_data import ALL_BALLS, TEXTURES as CARD_TEXTURES
from arika.screens.native_cards import c_card
from arika.screens.controller import MENU as PAD_MENU, taken
from arika.fight.fight_preview import MENU_KEYS_2, START_2
from arika.fight.game import LEVELS
from arika.boot.loading_preview import c_loading
from arika.boot.native_loading import SHENRON as SHENRON_PICTURE, SHENRON_STAGE
from arika.screens.native_customize import (
    TEXTURES as CUSTOMIZE_TEXTURES, c_native_customize_screen)
from arika.screens.native_select_data import TEXTURES as SELECT_TEXTURES
from arika.screens.native_select_flow import c_native_select_flow
from arika.screens.native_skill_tree import train
from arika.screens.native_stage_select import TEXTURES as STAGE_TEXTURES
from arika.screens.native_summoning import c_native_summoning_screen
from arika.screens.native_wish_menu import TEXTURES as WISH_TEXTURES
from arika.screens.native_wish_scene import c_native_wish_scene
from arika.screens.native_wishes import c_wish_book
from arika.screens.options_menu_preview import KEYS, c_options_menu_view
from arika.screens.stands_view import c_stands_view
from arika.screens.wish_stage import c_wish_stage
from arika.screens.wish_view import (
    FILES as WISH_FILES, HEIGHT, LIPS, WIDTH, c_wish_view)

SELECT_APP_ID, WISH_APP_ID, SUMMONING_APP_ID, CUSTOMIZE_APP_ID = 10, 43, 44, 45
SCREENS = {
    SELECT_APP_ID: ('Character select', c_native_select_flow),
    SUMMONING_APP_ID: ('Dragon Summoning', c_native_summoning_screen),
    CUSTOMIZE_APP_ID: ('Customize', c_native_customize_screen),
}
# The main menu's rows that share the character select, by mode number.
MODES = {1: 'Original', 2: 'Z Survivor', 3: 'Versus', 4: 'Training'}
TEXTURES = (CARD_TEXTURES | SELECT_TEXTURES | STAGE_TEXTURES |
            CUSTOMIZE_TEXTURES | WISH_TEXTURES)
CARD_KEYS = KEYS | {C.Qt.Key.Key_Space: 'start'}
# Those of player 2 in a fight, where somebody may join.
SECOND_KEYS = {START_2: 'start', **{
    key: name for key, name in MENU_KEYS_2.items() if key not in KEYS}}
HELP = 'Arrows, Enter, Escape. Click the picture to use the keys.'
HELP_2 = ' Player 2: J L I K, O, U, and M to join.'
SHENRON = "Start (Space) skips a part of Shenron's scene, Enter goes on."
LOADING = 'Loading. A button goes on as soon as it is done.'
NO_FIGHTERS = 'The 3D fighters are not shown: '
NO_SHENRON = 'Enter goes on. Shenron himself is not shown: '


def example_cards():
    """Cards to look at; made up for the preview, not from a save."""
    cards = [
        c_card('\uff27\uff2f\uff2b\uff35', 1, 1, power=530000,
               balls=ALL_BALLS, colors=0x1F, wins=120, losses=14,
               record=True),
        c_card('\uff36\uff25\uff27\uff25\uff34\uff21', 2, 1, power=18000,
               balls=0x15, wins=60, losses=33, record=True),
        c_card('\uff30\uff29\uff23\uff23\uff2f\uff2c\uff2f', 3, 1,
               power=3500, balls=ALL_BALLS),
        c_card('\uff36\uff29\uff24\uff25\uff2c', 28, 1, power=600),
    ]
    # Goku and Piccolo are grown up and can inherit; Vegeta can train.
    for card, skills, points, rank in zip(
            cards, (8, 3, 8, 0), (640, 900, 1800, 300), (3, 2, 0, 0)):
        for index in range(skills):
            train(card, index % 3)
        card.points, card.rank = points, rank
    return cards


class c_card_screens_bar(c_dialog_host, W.QWidget):
    """Runs one card screen at 60 frames a second while it is open."""

    changed = C.Signal()
    closed = C.Signal()

    def __init__(self, parent=None, store=None):
        super().__init__(parent)
        self.m_view = c_options_menu_view(TEXTURES)
        self.m_store = store or c_save_store(example_cards())
        self.m_screen = None
        self.m_app_id = self.m_mode = None
        self.m_ending, self.m_match = '', None
        self.m_queue, self.m_queue_2 = [], []       # of both controllers
        self.m_forces = lambda: None    # the stage of every match, if any
        self.m_wish_files, self.m_wish_view = {}, None
        self.m_stand_files, self.m_stands_view = {}, None
        self.m_flat = False                 # no 3D fighters can be drawn
        self.m_loading, self.m_loading_files = None, {}
        self.m_picture = None               # the 3D scene behind the screen
        self.m_timer = C.QTimer(self)
        self.m_timer.setInterval(1000 // 60)
        self.m_timer.timeout.connect(self.step)

        layout = W.QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.m_title = W.QLabel('')
        layout.addWidget(self.m_title)
        select = W.QPushButton('Select')
        select.setToolTip('The Select button (key S)')
        select.clicked.connect(lambda _checked=False: self.press('select'))
        layout.addWidget(select)
        self.m_start = W.QPushButton('Start')
        self.m_start.setToolTip(
            'The Start button (key Space): another costume, or the other '
            'player joins')
        self.m_start.clicked.connect(
            lambda _checked=False: self.press('start'))
        layout.addWidget(self.m_start)
        self.m_second = W.QCheckBox('Player 2')
        self.m_second.setToolTip(
            'Send the keys and buttons to the second player\'s controller')
        layout.addWidget(self.m_second)
        self.m_examples = W.QCheckBox('Example cards')
        self.m_examples.setChecked(True)
        self.m_examples.setToolTip(
            'Made-up character cards. Without them the save is a fresh one, '
            'which has none.')
        self.m_examples.toggled.connect(self._restart)
        layout.addWidget(self.m_examples)
        self.m_slots = c_card_slots(self.m_store)
        layout.addWidget(self.m_slots)
        self.m_status = W.QLabel('')
        self.m_status.setSizePolicy(
            W.QSizePolicy.Policy.Ignored, W.QSizePolicy.Policy.Preferred)
        layout.addWidget(self.m_status, 1)
        self.setVisible(False)

    def load_archive_assets(self, virtual_files):
        """Use another archive; an open screen closes."""
        self.stop()
        self.m_wish_view, self.m_flat = None, False
        if self.m_stands_view is not None:
            self.m_stands_view.close()
            self.m_stands_view = None
        self.m_stand_files = {
            name: data for name, data in (
                (name.replace('\\', '/').lower().lstrip('/'), data)
                for name, data in virtual_files.items())
            if name.startswith('ply/p') and name.rsplit(
                '.', 1)[0].endswith('sel')}
        self.m_loading_files = {
            name: data for name, data in virtual_files.items()
            if name.replace('\\', '/').lower().lstrip('/').startswith(
                ('dis/d03/', 'font/'))}
        self.m_wish_files = {
            name: data for name, data in (
                (name.replace('\\', '/').lower().lstrip('/'), data)
                for name, data in virtual_files.items())
            if name in WISH_FILES or name.startswith('ply/p') and
            name.endswith(('.mdl', '.pix'))}
        return self.m_view.load_archive_assets(virtual_files)

    def active(self):
        return self.m_screen is not None

    def cards(self):
        """The cards of the first save."""
        return self.saves()[0]

    def saves(self):
        return self.m_store.saves()

    def open(self, app_id, mode=None, run=None, choose=True, joined=False):
        """Start a screen; false when its files are not loaded.

        `mode` is the main menu's choice among the four that share app 10. A
        `run` through Original goes on; with `choose` another fighter comes first.
        """
        if app_id not in SCREENS or not self.m_view.ready():
            return False
        title, screen = SCREENS[app_id]
        self.m_app_id, self.m_mode, self.m_ending = app_id, mode, ''
        self.m_loading = None
        self.m_match = None
        self.drop_dialog()
        if app_id == SELECT_APP_ID:
            title = MODES[mode]
            self.m_screen = screen(
                self.cards(), mode, others=self.saves()[1],
                fighters=self.m_store.fighters(), run=run, choose=choose,
                joined=joined,
                level=LEVELS[self.m_store.m_settings['difficulty']],
                forces=lambda: self.m_forces())
        elif app_id == CUSTOMIZE_APP_ID:
            self.m_screen = screen(
                *self.saves(), fighters=self.m_store.fighters())
        else:
            self.m_screen = screen(self.cards())
        for control in (self.m_start, self.m_second):
            control.setVisible(app_id == SELECT_APP_ID)
        self.m_second.setChecked(False)
        self.m_queue.clear()
        self.m_queue_2.clear()
        self.m_title.setText(title)
        self._say(HELP + HELP_2 * (app_id == SELECT_APP_ID))
        self.setVisible(True)
        self.m_timer.start()
        self.changed.emit()
        return True

    def stop(self):
        """Close at once, without the fade and without a `closed` signal."""
        self.m_timer.stop()
        self.m_screen = self.m_picture = self.m_loading = None
        self.drop_dialog()
        self.m_queue.clear()
        self.m_queue_2.clear()
        self.setVisible(False)

    def _restart(self, value):
        self.m_store.m_examples = value
        if self.active():
            self.open(SUMMONING_APP_ID if self.m_app_id == WISH_APP_ID
                      else self.m_app_id, self.m_mode)

    def _say(self, text):
        self.m_status.setText(text)
        self.m_status.setToolTip(text)

    def press(self, name):
        """Press a button for the next frame."""
        if self.m_loading is not None:
            self.m_loading.press()
        elif self.active() and len(self.m_queue) < 8:
            self.m_queue.append(name)

    def key(self, event, down):
        """Handle a key; false when it means nothing here."""
        name = CARD_KEYS.get(event.key())
        if name is None:
            name = SECOND_KEYS.get(event.key())
            if name is None or self.m_app_id != SELECT_APP_ID:
                return False
            if down and not (event.isAutoRepeat() and name in (
                    'start', 'confirm', 'cancel')):
                if self.m_loading is not None:
                    self.press(name)
                elif self.active() and len(self.m_queue_2) < 8:
                    self.m_queue_2.append(name)
            return True
        if self.m_loading is not None:
            if down:
                self.press(name)
            return True
        if down and (not event.isAutoRepeat() or
                     name in ('up', 'down', 'left', 'right')):
            self.press(name)
        return True

    def pad(self, player, button, down, _again):
        """A button of a controller."""
        name = PAD_MENU.get(button)
        if name is None or not down:
            return
        if player == 0 or self.m_loading is not None:
            self.press(name)
        elif self.active() and len(self.m_queue_2) < 8:
            self.m_queue_2.append(name)

    def step(self):
        """One game frame."""
        if self.m_screen is None:
            return
        if self.m_loading is not None:
            loading = self.m_loading
            if loading.step():
                self.m_loading = None
                self._begin_wish(loading.m_result, loading.m_error)
            self.changed.emit()
            return
        pads = [taken(self.m_queue), taken(self.m_queue_2)]
        if self.m_app_id != SELECT_APP_ID:  # either controller will do
            pads = pads[0] + pads[1], ()
        if self.step_dialog(pads[0] + pads[1]):
            pads = (), ()
        if self.m_app_id != SELECT_APP_ID:
            sounds = self.m_screen.step(pads[0])
        else:
            sounds = self.m_screen.step(
                *(pads[::-1] if self.m_second.isChecked() else pads))
        self.m_play(sounds)
        for name, value in self.m_screen.m_events:
            if name == 'load':
                self._keep_cards()
                # Dragon Summoning reads the first slot only (0x41DBE4).
                self.ask(self.m_store.load_dialog(
                    (1,) if self.m_app_id == SUMMONING_APP_ID else ()),
                    self._loaded)
            elif name in ('save', 'save all'):
                self._keep_cards()
                self.ask(
                    self.m_store.save_dialog(value) if name == 'save' else
                    self.m_store.save_all_dialog(
                        [slot for slot in (0, 1) if value >> slot & 1]),
                    self._saved)
        if (self.m_screen.m_state == 'done' and
                self.m_app_id in (SUMMONING_APP_ID, WISH_APP_ID) and
                self.m_screen.m_result != 'menu' and self.m_dialog is None):
            self._make_a_wish()
            if self.m_loading is None:
                self.m_timer.start()        # loading took a while
        elif self.m_screen.m_state == 'done' and self.m_dialog is None:
            self._keep_cards()
            self.m_ending = ''
            self.m_match = self.m_screen.match() if (
                self.m_screen.m_result == 'match') else None
            self.stop()
            self.closed.emit()
        else:
            self._draw_stage()
        self.changed.emit()

    def _make_a_wish(self):
        """Shenron comes for the chosen card, then the game saves."""
        if self.m_app_id == WISH_APP_ID:
            self.m_screen.m_result = 'menu'
            self.ask(self.m_store.save_all_dialog((0,)), lambda _read: None)
            return
        make = self._stage_maker(self.m_screen.card())
        self.m_loading = c_loading.of(
            self.m_loading_files, SHENRON_STAGE, SHENRON_PICTURE, make, False)
        if self.m_loading is not None:
            self.m_title.setText('Shenron')
            self._say(LOADING)
            return
        W.QApplication.setOverrideCursor(C.Qt.CursorShape.WaitCursor)
        try:
            made, error = make(), None
        except Exception as wrong:      # no such files, or no graphics card
            made, error = None, wrong
        finally:
            W.QApplication.restoreOverrideCursor()
        self._begin_wish(made, error)

    def _begin_wish(self, made, error):
        """The scene, without its 3D part where that cannot be drawn."""
        book = c_wish_book(self.m_screen.card(), self.m_store.m_wishes,
                           random.randrange)
        self.m_wish_view, stage = made or (None, None)
        self._say(SHENRON if error is None else NO_SHENRON + str(error))
        self.m_app_id = WISH_APP_ID
        self.m_screen = c_native_wish_scene(book, random, stage)
        self.m_title.setText('Shenron')
        self.m_start.setVisible(stage is not None)

    def _stage_maker(self, card):
        """What reads the 3D scene for a card's fighter, in any thread."""
        files, known = self.m_wish_files, self.m_wish_view

        def make():
            view = known or c_wish_view(files)
            view.set_fighter(card.fighter, card.color) or (
                view.set_fighter(card.fighter))
            return view, c_wish_stage(
                view.m_paths, card.fighter, ground=view.ground,
                lips=files[LIPS], effects=view.m_effects)
        return make

    def _draw_stage(self):
        """The 3D scene as it is in this frame."""
        self.m_picture = None
        stands = getattr(getattr(self.m_screen, 'm_screen', None),
                         'm_stands', None)
        if stands is not None:
            self._draw_stands(stands)
        if self.m_app_id == WISH_APP_ID and self.m_screen.m_stage is not None:
            self.m_picture = G.QImage(
                self.m_wish_view.picture(self.m_screen.m_stage), WIDTH,
                HEIGHT, 4 * WIDTH, G.QImage.Format.Format_RGBX8888).copy()

    def _draw_stands(self, stands):
        """The fighters behind the grid; without them the rest goes on."""
        if self.m_flat or not self.m_stand_files:
            return
        try:
            if self.m_stands_view is None:
                self.m_stands_view = c_stands_view(
                    self.m_stand_files, 2)      # they are big there
            view = self.m_stands_view
            if view.m_stands is not stands:
                view.follow(stands)
            view.step()
            drawn = view.picture()
        except Exception as error:          # no graphics card, for one
            self.m_flat = True
            stands.m_ready = lambda *_: True
            self._say(NO_FIGHTERS + str(error))
            return
        if drawn is not None:
            width, height = view.size()
            self.m_picture = G.QImage(
                drawn, width, height, 4 * width,
                G.QImage.Format.Format_RGBA8888_Premultiplied).copy()

    def _keep_cards(self):
        if self.m_app_id == CUSTOMIZE_APP_ID:
            self.saves()[:] = self.m_screen.saves()

    def _saved(self, _read):
        self._say(HELP)
        self.m_screen.saved()

    def _loaded(self, read):
        self._say(HELP)
        if not read:
            self.m_screen.loaded()
        elif self.m_app_id == CUSTOMIZE_APP_ID:
            self.m_screen.loaded(self.saves())
        elif self.m_app_id == SELECT_APP_ID:
            self.m_screen.loaded(*self.saves())
        else:
            self.m_screen.loaded(self.cards())

    def paint(self, painter, smooth=True):
        if self.m_screen is None:
            return
        if self.m_loading is not None:
            self.m_loading.paint(painter, smooth)
            return
        fade, white = self.m_screen.fade(), False
        if self.m_app_id == WISH_APP_ID and self.m_screen.flash() > 0:
            fade, white = self.m_screen.flash(), True
        self.m_view.paint(painter, self.m_screen.draw(), fade, smooth, white,
                          self.dialog_commands(), self.m_picture)

    def hideEvent(self, event):
        self.m_timer.stop()
        super().hideEvent(event)

    def showEvent(self, event):
        if self.active():
            self.m_timer.start()
        super().showEvent(event)
