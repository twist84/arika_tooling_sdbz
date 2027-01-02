"""Shows a match inside the Main menu tab, played with the keyboard.

`c_fight_bar` runs `fight.py` at 60 frames a second and draws it with one
of three kinds of camera. What the camera does never changes the match.
"""
import time
import traceback

from PySide6 import QtCore as C, QtGui as G, QtWidgets as W

from arika.fight.fight import (
    CHANGE, GIVE_UP, JOINED, NEXT, SAME, STAGES, START as START_BUTTON,
    c_fight, c_free_camera, fighter_file, lacking, stage_files)
from arika.boot.title_ranking import FIGHT, c_title_ranking
from arika.fight.demo import TEXTURES as DEMO_TEXTURES, c_demo, c_demo_fight
from arika.fight.fight_overlay import c_overlay
from arika.fight.fight_view import c_fight_view
from arika.screens.controller import (
    HURRY, MENU as PAD_MENU, fight_buttons, taken)
from arika.fight.fighter import (
    AHEAD, BACK, DOWN, GUARD, HEAVY, JUMP, LIGHT, UP)
from arika.fight.fight_sound import (
    CONGRATULATES, CREDITS, GAME_OVER, c_fight_sound)
from arika.fight.game import c_credits, c_game_over
from arika.boot.loading_preview import c_loading
from arika.screens.native_card_data import FIGHTERS
from arika.fight.native_computer_data import SKILLS
from arika.fight.native_fight_data import STARTS
from arika.screens.native_gains import (
    MUSIC, TEXTURES as GAIN_TEXTURES, gains_of_two)
from arika.boot.native_loading import (
    NEXT_STAGE, ORIGINAL, SURVIVOR, TRAINING, VERSUS, shown_fighter)
from arika.screens.native_options_menu import default_settings
from arika.screens.native_ranking import TEXTURES as RANKING_TEXTURES
from arika.screens.native_select_data import STAGE_TITLES
from arika.screens.native_results import (
    AGAIN, MENU as TO_MENU, TEXTURES as RESULT_TEXTURES, c_duel_results,
    c_versus_results)
from arika.screens.options_menu_preview import SCREEN, c_options_menu_view
from arika.fight.pause import (
    GOES_ON, MENU, TEXTURES as PAUSE_TEXTURES, c_pause, c_training_pause)
from arika.fight.rewards import c_record
from arika.fight.rounds import c_tally
from arika.fight.rumble import c_rumble, drawn
from arika.fight.survivor import (
    TEXTURES as SURVIVOR_TEXTURES, c_congratulations, c_survivor)
from arika.fight.training import STAGE, c_training
from arika.screens.wish_view import HEIGHT

ALONE = ORIGINAL, SURVIVOR              # against the computer
TEXTURES = (PAUSE_TEXTURES | SURVIVOR_TEXTURES | RESULT_TEXTURES |
            GAIN_TEXTURES | RANKING_TEXTURES | DEMO_TEXTURES)
# Where a match of a game for one player leads to, or the demo at the title.
LADDER, SELECT, TITLE, LOGOS = 'ladder', 'select', 'title', 'logos'
JOIN = 'join'                           # both choose, as somebody joined
DEMO = 'demo'                           # the mode of that
GAME, FREE, EYES = 'game', 'free', 'eyes'
CAMERAS = (('Game camera', (GAME, None)), ('Free camera', (FREE, None)),
           ('Eyes of player 1', (EYES, 0)), ('Eyes of player 2', (EYES, 1)))
# How many fight at once, and how many come altogether.
CROWDS = (('One against one', None), ('Three at once', (3, 3)),
          ('Four at once', (4, 4)), ('Royal rumble of 10', (4, 10)),
          ('Royal rumble of all', (4, len(FIGHTERS))))
RUMBLE_RANK = 4                         # of who joins them by chance
Key = C.Qt.Key
# Left and right are those of the picture that the game camera shows.
KEYS = ({Key.Key_Left: BACK, Key.Key_Right: AHEAD, Key.Key_Up: UP,
         Key.Key_Down: DOWN, Key.Key_Space: JUMP, Key.Key_X: GUARD,
         Key.Key_Z: LIGHT, Key.Key_V: HEAVY},
        {Key.Key_J: BACK, Key.Key_L: AHEAD, Key.Key_I: UP, Key.Key_K: DOWN,
         Key.Key_O: JUMP, Key.Key_U: GUARD,
         Key.Key_Y: LIGHT, Key.Key_H: HEAVY})
START = Key.Key_Return, Key.Key_Enter
MENU_KEYS = {Key.Key_Up: 'up', Key.Key_Down: 'down', Key.Key_Left: 'left',
             Key.Key_Right: 'right', Key.Key_Space: 'confirm',
             Key.Key_Z: 'confirm', Key.Key_X: 'cancel',
             Key.Key_Escape: 'cancel'}
# The second player's Start, and the menu that was opened with it.
START_2 = Key.Key_M
MENU_KEYS_2 = {Key.Key_I: 'up', Key.Key_K: 'down', Key.Key_J: 'left',
               Key.Key_L: 'right', Key.Key_O: 'confirm', Key.Key_Y: 'confirm',
               Key.Key_U: 'cancel', Key.Key_Escape: 'cancel'}
FLY = {Key.Key_D: (1, 0, 0), Key.Key_A: (-1, 0, 0), Key.Key_E: (0, 1, 0),
       Key.Key_Q: (0, -1, 0), Key.Key_W: (0, 0, 1), Key.Key_S: (0, 0, -1)}
SHORT_HELP = 'Arrows, Space, X; Enter: menu. Point here for all keys.'
HELP = ('Player 1: arrows, Space jumps, X guards, Z and V attack. Player 2:'
        ' J L I K, O jumps, U guards, Y and H attack. A direction twice, or'
        ' jump and guard together, dashes; jump or guard in the air hovers.'
        ' Both need ki. Ahead and attack together throws a ki blast; guard '
        'and attack together flies at the other for 20 ki, guard breaks it '
        'off; while guarding, back and then ahead bats a blast back. Both '
        'attacks together, close to the other, throw; hold back to throw '
        'behind you. In training, Backspace makes both stand still; with '
        'more than two on the stage it turns you to the next opponent. '
        'C changes the camera. Free camera: drag to turn, Shift'
        ' drag to move, wheel to zoom, W A S D Q E to fly. Enter is Start: '
        'it leaves a scene and opens the pause menu, M that of player 2, '
        'who joins the original game with it; P stops the picture, Escape '
        'leaves. Controllers '
        'have the buttons of Options, Key Config.')
LOADING = 'Loading. A button goes on as soon as it is done, Escape leaves.'


def stage_name(stage):
    return STAGE_TITLES.get(stage, 'Stage %d' % stage)

# Game frames in a second, and how many follow each other without a picture.
RATE, MOST_AT_ONCE = 60, 4


class c_fight_bar(W.QWidget):
    """The controls of the match and its frames."""

    changed = C.Signal()
    closed = C.Signal()
    leads = C.Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.m_files, self.m_fight, self.m_view = {}, None, None
        self.m_picture, self.m_failed, self.m_overlay = None, '', None
        self.m_free, self.m_held, self.m_drag = c_free_camera(), set(), None
        self.m_pads = set(), set()              # what controllers hold
        self.m_starts = [False, False]          # Start that no menu took
        self.m_colors, self.m_busy, self.m_loading = 'ab', False, None
        self.m_run = self.m_over = None         # of the original game
        # The dialog that saves these cards, if any, and what follows it.
        self.m_saver, self.m_saved = lambda _cards: None, lambda _dialog: None
        self.m_saving = None
        self.m_menu = None                      # the pause menu
        self.m_demo = self.m_ranking = None     # at the title
        self.m_results, self.m_tally = None, c_tally()      # of two players
        self.m_pressed, self.m_settings = [], None
        self.m_others = []                      # by who did not open the menu
        self.m_known = ()                       # the fighters that are free
        self.m_training = c_training()          # what was chosen for it
        self.m_mode, self.m_letters = VERSUS, c_options_menu_view(
            TEXTURES)
        self.m_sound = c_fight_sound(None)      # who owns the bar gives it one
        self.m_timer = C.QTimer(self)
        self.m_timer.setTimerType(C.Qt.TimerType.PreciseTimer)
        self.m_timer.setInterval(1000 // 60)
        self.m_timer.timeout.connect(self._tick)
        self.m_clock, self.m_due, self.m_behind = None, 0.0, False
        rows = W.QVBoxLayout(self)
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setSpacing(5)
        layout, below = W.QHBoxLayout(), W.QHBoxLayout()
        rows.addLayout(layout)
        rows.addLayout(below)
        self.m_who = []
        for player, number in enumerate((1, 2)):
            box = W.QComboBox()
            for fighter in FIGHTERS:
                box.addItem(FIGHTERS[fighter].title(), fighter)
            box.setCurrentIndex(box.findData(number))
            box.setToolTip('Player %d' % (player + 1))
            self.m_who.append(box)
        self.m_plays = []
        for player in range(2):
            box = W.QComboBox()
            box.addItem('Keys', None)
            for rank in range(len(SKILLS)):
                box.addItem('CPU %d' % (rank + 1), rank)
            box.setToolTip(
                'Who plays it: the keyboard, or the computer as the first to '
                'the last opponent of Z Survivor. 9 and 10 are the best; not each '
                'one is better than the one before.')
            self.m_plays.append(box)
        self.m_stage, self.m_place = W.QComboBox(), W.QComboBox()
        for stage in STAGES:
            self.m_stage.addItem(stage_name(stage), stage)
        self.m_stage.setCurrentIndex(self.m_stage.findData(1))
        self.m_place.setToolTip('Where on the stage they begin')
        self.m_crowd = W.QComboBox()
        for name, what in CROWDS:
            self.m_crowd.addItem(name, what)
        self.m_crowd.setToolTip(
            'Not in the original: more than two fight against each other. '
            'In a royal rumble the next one comes when somebody is out. The '
            'computer plays all but the two that are chosen here.')
        self.m_camera = W.QComboBox()
        for name, what in CAMERAS:
            self.m_camera.addItem(name, what)
        self.m_camera.setToolTip('Key C')
        shows = W.QMenu(self)
        shows.setToolTipsVisible(True)

        def choice(text, tip, on=True):
            action = shows.addAction(text)
            action.setCheckable(True)
            action.setChecked(on)
            action.setToolTip(tip)
            return action
        self.m_bars = choice(
            'Health and ki bars', 'Health at the top, the super gauge below '
            'it and ki at the bottom')
        self.m_scenes = choice(
            'Scenes', 'The stage and both arrivals before the next match, '
            'and the winner after it')
        self.m_sharp = choice(
            'Sharp picture', 'Twice the lines of the console', False)
        self.m_steady = choice(
            'Steady eyes', 'Seen through the eyes of a player: look at the '
            'opponent; without it the view nods with the head')
        self.m_shows = W.QToolButton()
        self.m_shows.setText('Show')
        self.m_shows.setMenu(shows)
        self.m_shows.setPopupMode(
            W.QToolButton.ToolButtonPopupMode.InstantPopup)
        self.m_pause = W.QPushButton('Pause')
        self.m_pause.setCheckable(True)
        self.m_again = W.QPushButton('Restart')
        whose = [box for pair in zip(self.m_who, self.m_plays)
                 for box in pair]
        against = W.QLabel('against')
        against.setObjectName('hint')
        for widget in (*whose[:2], against, *whose[2:]):
            layout.addWidget(widget)
        layout.addSpacing(10)
        for widget in (self.m_stage, self.m_place, self.m_crowd):
            layout.addWidget(widget)
        layout.addStretch()
        for widget in (self.m_pause, self.m_again, self.m_camera,
                       self.m_shows):
            below.addWidget(widget)
        self.m_free_choice = (*whose, self.m_stage, self.m_place,
                              self.m_crowd)
        for widget in (*self.m_free_choice, self.m_camera,
                       self.m_shows, self.m_pause, self.m_again):
            widget.setFocusPolicy(C.Qt.FocusPolicy.ClickFocus)
        self.m_status = W.QLabel('')
        self.m_status.setSizePolicy(
            W.QSizePolicy.Policy.Ignored, W.QSizePolicy.Policy.Preferred)
        self.m_status.setObjectName('hint')
        below.addWidget(self.m_status, 1)
        for box in (*whose, self.m_stage, self.m_place, self.m_crowd):
            box.activated.connect(self._reload)
        self.m_stage.currentIndexChanged.connect(self._list_places)
        self.m_camera.currentIndexChanged.connect(self._new_camera)
        self.m_steady.toggled.connect(self._set_steady)
        self.m_sharp.toggled.connect(self._set_sharp)
        self.m_bars.toggled.connect(lambda _on: self.changed.emit())
        self.m_pause.toggled.connect(lambda _on: self.m_held.clear())
        self.m_again.clicked.connect(lambda _checked=False: self.restart())
        self._list_places()
        self._new_camera()
        self.setVisible(False)

    # -- opening ------------------------------------------------------------

    def load_archive_assets(self, virtual_files):
        """Use another archive; an open match closes."""
        self.stop()
        self.m_files = {
            name: data for name, data in (
                (name.replace('\\', '/').lower().lstrip('/'), data)
                for name, data in virtual_files.items())
            if name.startswith((
                *(path for path, _index in TEXTURES.values()),
                'ply/p', 'ply/exthit', 'stg/s', 'dis/d01/', 'dis/d03/',
                'dis/d00/d00t02', 'dis/d02/d02t10', 'dis/d02/d02t140',
                'eff/e', 'eff/se00/', 'shd/', 'font/', 'spt/stg/', 'spt/fgt/',
                'spt/ply/'))}
        self.m_overlay = None
        self.m_letters.load_archive_assets(self.m_files)
        self._offer()

    def _offer(self):
        """Only the fighters and stages that the archive has."""
        def has(box, index, name):
            box.model().item(index).setEnabled(
                not self.m_files or name in self.m_files)
        for box in self.m_who:
            for index in range(box.count()):
                has(box, index, fighter_file(box.itemData(index)) + 'act.cht')
        for index in range(self.m_stage.count()):
            has(self.m_stage, index, stage_files(
                self.m_stage.itemData(index))[1] + '.mdl')

    def ready(self):
        """Can the match that is set up be shown?"""
        return not lacking(
            self.m_files, self.m_stage.currentData(), self.numbers())

    def active(self):
        """Is a match shown, or the screen before or after it?"""
        return self.playing() or self.m_loading is not None or (
            self.m_over is not None)

    def playing(self):
        return self.m_fight is not None

    def numbers(self):
        return [box.currentData() for box in self.m_who]

    def computers(self):
        return [box.currentData() for box in self.m_plays]

    def open(self, stage=None, fighters=None, colors='ab', mode=VERSUS,
             run=None, skills=None, counts_on=False, cards=(None, None),
             demo=None, duel=None):
        """Load a match behind its screen; false when it cannot be shown.

        `mode` is the choice in the main menu, which the screen depends on, and
        `run` the game that the match belongs to. `skills` are those of cards.
        With `counts_on` the wins before this match still count. `cards` are
        those of both players in Versus, which learn from it. A `demo` is
        what was drawn for the one at the title. In a `duel` somebody joined
        the original game.
        """
        self.m_cards = cards
        self.m_records = [card and c_record() for card in cards]
        if not counts_on:
            self.m_tally = c_tally()
        if fighters is not None:
            for box, fighter in zip(self.m_who, fighters):
                box.setCurrentIndex(max(0, box.findData(fighter)))
            self.m_plays[0].setCurrentIndex(0)
            self.m_plays[1].setCurrentIndex(int(
                mode in ALONE and duel is None))
        if stage is not None:
            self.m_stage.setCurrentIndex(max(0, self.m_stage.findData(stage)))
            self.m_place.setCurrentIndex(0)
        self.m_colors, self.m_mode, self.m_skills = colors, mode, skills
        if mode == TRAINING:
            self.m_stage.setCurrentIndex(self.m_stage.findData(STAGE))
        self.stop()
        self.m_run, self.m_demo, self.m_duel = run, demo, duel
        if run is not None:
            run.m_known = self.m_known
        for widget in self.m_free_choice:
            widget.setEnabled(run is duel is demo is None and (
                mode != TRAINING or widget in self.m_who))
        self.m_loading = c_loading.of(
            self.m_files, self.m_stage.currentData(),
            shown_fighter(mode, self.numbers()) if demo is None else (
                demo.m_shown), self._maker(),
            mode in NEXT_STAGE, fallback=True) if self.ready() else None
        if self.m_loading is None:
            return self._load()
        self.m_failed = ''
        self._say(LOADING)
        self.setVisible(True)
        self.m_timer.start()
        self.changed.emit()
        return True

    def demo(self, level):
        """0x3E0830: the ranking, and then a fight of two computers."""
        demo = c_demo(self.m_known, level)
        return self.open(demo.m_stage, demo.m_fighters, 'aa', DEMO, demo=demo)

    def _maker(self):
        """What reads the match that is set up now, in any thread."""
        files, stage, numbers, place, colors, scale = (
            dict(self.m_files), self.m_stage.currentData(), self.numbers(),
            self.m_place.currentIndex(), self.m_colors,
            2 if self.m_sharp.isChecked() else 1)

        scenes, computers = self.m_scenes.isChecked(), self.computers()
        skills, cards = self.m_skills, self.m_cards
        run, demo, duel = self.m_run, self.m_demo, self.m_duel
        training = self.m_training if self.m_mode == TRAINING else None
        crowd = None if training or run or demo or duel else (
            self.m_crowd.currentData())
        versus = None if any(rank is not None for rank in computers) else (
            self.m_mode == VERSUS or duel is not None)

        there = [one for one in FIGHTERS
                 if fighter_file(one) + 'act.cht' in files]

        def rumble():
            at_once, count = crowd
            if count == len(FIGHTERS):          # all that the disc has
                count = len(there)
            rank = computers[1]
            return c_rumble(
                files, stage, drawn(numbers, count, among=there),
                place, at_once,
                computers, RUMBLE_RANK if rank is None else rank)

        def make():
            fight = rumble() if crowd is not None else c_fight(
                files, stage, numbers, place, scenes=scenes, versus=versus,
                computers=computers, run=run, training=training,
                skills=skills, cards=cards, duel=duel) if demo is None else (
                    c_demo_fight(files, demo, place))
            return fight, c_fight_view(files, fight, colors, scale)
        return make

    def _load(self):
        """At once, without a screen."""
        self.m_timer.stop()
        self.m_held.clear()
        W.QApplication.setOverrideCursor(C.Qt.CursorShape.WaitCursor)
        try:
            made = self._maker()()
        except Exception as error:      # no such files, or no graphics card
            return self._fail(error)
        finally:
            W.QApplication.restoreOverrideCursor()
        return self._begin(*made)

    def _fail(self, error):
        self.m_failed = 'The match cannot be shown: %s: %s' % (
            type(error).__name__, error)
        self._say(self.m_failed)
        self.stop()
        return False

    def _begin(self, fight, view):
        self.m_fight, self.m_view, self.m_failed = fight, view, ''
        if self.m_overlay is None:
            self.m_overlay = c_overlay(self.m_files)
        if (self.m_mode == VERSUS or self.m_duel is not None) and (
                None in fight.m_computers) and (
                    not isinstance(fight, c_rumble)):
            fight.tell(self.m_tally, self.m_records)
        view.m_eyes.m_steady = self.m_steady.isChecked()
        self.m_free.take(fight.m_camera.camera())
        self.m_pause.setChecked(False)
        self._say(SHORT_HELP, HELP)
        self._draw()
        self.setVisible(True)
        self.m_timer.start()
        self.changed.emit()
        return True

    def _reload(self, _index=0):
        if self.active():
            # Stage selection must use the loading screen rather than
            # synchronously rebuilding a match on the GUI thread.
            if not self.open(colors=self.m_colors, mode=self.m_mode,
                             run=self.m_run, skills=self.m_skills,
                             counts_on=True, cards=self.m_cards,
                             demo=self.m_demo, duel=self.m_duel):
                self.closed.emit()

    def refresh_stage(self):
        """Refresh changed stage resources without restarting the match."""
        if not self.playing() or self.m_busy:
            return False
        fight, view = self.m_fight, self.m_view
        if not hasattr(fight, 'refresh_stage'):
            return False
        try:
            if not fight.refresh_stage(self.m_files, view):
                return False
            self._draw()
            self.changed.emit()
            return True
        except Exception as error:
            self._say('Stage refresh failed: %s' % error)
            return False

    def restart(self):
        if self.playing():
            self.refresh_stage()
            self.m_results = None
            self.m_fight.restart()
            self.m_view.restart()
            self.m_held.clear()
            self._draw()
            self.changed.emit()

    def stop(self):
        """Close at once, without a `closed` signal."""
        self.m_timer.stop()
        self.m_sound.stop()
        self.m_fight = self.m_view = self.m_picture = None
        self.m_loading = None               # its thread ends by itself
        self.m_run = self.m_over = self.m_menu = self.m_results = None
        self.m_saving = None
        self.m_demo = self.m_ranking = self.m_duel = None
        self.m_held.clear()
        self.setVisible(False)

    def _say(self, text, more=''):
        self.m_status.setText(text)
        self.m_status.setToolTip(more or text)

    def _list_places(self, _index=0):
        self.m_place.clear()
        for index in range(len(STARTS[self.m_stage.currentData()])):
            self.m_place.addItem('Place %d' % (index + 1))
        self.m_place.setVisible(self.m_place.count() > 1)

    # -- cameras ------------------------------------------------------------

    def _new_camera(self, _index=0):
        kind, _who = self.m_camera.currentData()
        self.m_steady.setVisible(kind == EYES)
        if self.playing():
            self.m_view.m_eyes.reset()
            self._draw()
            self.changed.emit()

    def set_camera(self, kind, who=None):
        for index in range(self.m_camera.count()):
            if self.m_camera.itemData(index) == (kind, who):
                self.m_camera.setCurrentIndex(index)

    def _set_steady(self, steady):
        if self.playing():
            self.m_view.m_eyes.m_steady = steady
            self.m_view.m_eyes.reset()

    def _set_sharp(self, sharp):
        if self.playing():
            self.m_view.m_renderer.set_scale(2 if sharp else 1)
            self._draw()
            self.changed.emit()

    def view(self):
        """What `c_fight_view.picture` needs for the camera in use."""
        kind, who = self.m_camera.currentData()
        return dict(camera=self.m_free.camera()) if kind == FREE else (
            dict(eyes=self.m_fight.eyes(who)) if kind == EYES else {})

    def drag(self, dx, dy, shift=False, control=False, height=HEIGHT):
        """Move the free camera, which begins where the picture is now."""
        if not self.playing():
            return
        if self.m_camera.currentData()[0] != FREE:
            self.m_free.take(self.m_view.m_seen)
            self.set_camera(FREE)
        if shift:
            self.m_free.pan(dx, dy, height)
        elif control:
            self.m_free.zoom(dy * 0.01)
        else:
            self.m_free.orbit(dx, dy)

    def mouse(self, event, height):
        """A mouse event over the picture; false when it means nothing."""
        kind = event.type()
        if kind == C.QEvent.Type.Wheel:
            turned = event.angleDelta().y() or event.pixelDelta().y()
            self.drag(0, -turned / 12, control=True)
        elif kind == C.QEvent.Type.MouseButtonPress:
            self.m_drag = event.position()
        elif kind == C.QEvent.Type.MouseButtonRelease:
            self.m_drag = None
        elif self.m_drag is not None:
            moved, self.m_drag = event.position() - self.m_drag, (
                event.position())
            keys, mods = event.modifiers(), C.Qt.KeyboardModifier
            self.drag(moved.x(), moved.y(), bool(keys & mods.ShiftModifier),
                      bool(keys & mods.ControlModifier), height)
        else:
            return False
        return True

    # -- keys and frames ----------------------------------------------------

    def press(self, name):
        """The buttons of the tab: one frame of a direction, or leave."""
        if self.m_menu is not None or self.m_results is not None and (
                name != 'cancel'):
            self.m_pressed.append(name)
        elif name == 'cancel':
            self.stop()
            self.closed.emit()
        elif self.m_loading is not None:
            self.m_loading.press()
        elif self.m_over is not None:
            self.m_over.step(['confirm', 'start'])

    def key(self, event, down):
        """Handle a key; false when it means nothing here."""
        key = event.key()
        if self.m_loading is not None and down and key != Key.Key_Escape:
            self.m_loading.press()
        if key in (*START, START_2) and down and not event.isAutoRepeat():
            self._start(int(key == START_2))
            return True
        if self.m_menu is not None or not (
                self.m_results is not None and key == Key.Key_Escape):
            # Escape is there for both; it closes the menu that is open.
            names = [keys.get(key) for keys in (MENU_KEYS, MENU_KEYS_2)]
            if self.m_menu is not None and self.m_menu.m_player:
                names[0] = names[0] if names[1] is None else None
            for player, name in enumerate(names):
                if name is not None and self._menu_button(
                        player, name, down, event.isAutoRepeat()):
                    return True
        if any(key in keys for keys in KEYS) or key in FLY:
            if not event.isAutoRepeat():
                (self.m_held.add if down else self.m_held.discard)(key)
            return True
        if not down or event.isAutoRepeat():
            return key in (Key.Key_C, Key.Key_P, Key.Key_Escape)
        if key == Key.Key_Escape:
            self.press('cancel')
        elif key == Key.Key_C:
            self.m_camera.setCurrentIndex(
                (self.m_camera.currentIndex() + 1) % self.m_camera.count())
        elif key == Key.Key_Backspace:              # Select of the pad
            return self._select(0)
        elif key == Key.Key_P:
            self.m_pause.toggle()
        else:
            return False
        return True

    def _seat(self, player):
        """Which fighter a controller moves: who joined may go on alone."""
        game = self.m_run or self.m_duel and self.m_duel.m_run
        return player ^ getattr(game, 'm_pad', 0)

    def _start(self, player):
        """Opens or closes the menu, leaves a scene, hurries the results."""
        player = self._seat(player)
        if self.m_demo is not None:
            if self.m_loading is None:
                self._leave_demo(TITLE)
        elif self.m_menu is not None:
            if self.m_menu.m_player == player:
                self.m_pressed.append('start')
        elif self.m_results is not None:
            (self.m_others if player else self.m_pressed).append('start')
        elif not self.pause(player):
            # Only for a scene that runs, not for what is still to come.
            self.m_starts[player] = self.m_loading is None

    def _leave_demo(self, where):
        self.stop()
        self.leads.emit(where)

    def _menu_button(self, player, name, down, again):
        """For what lies over the match; false when there is nothing."""
        again, player = again and name not in ('up', 'down'), self._seat(
            player)
        if self.m_menu is not None:
            if player == self.m_menu.m_player:
                if down and not again:
                    self.m_pressed.append(name)
            elif down and name in ('up', 'down'):       # of the other's list
                self.m_others.append(name)
        elif self.m_results is not None:
            if down and not again:
                (self.m_others if player else self.m_pressed).append(name)
        elif self.playing() and self.m_fight.m_asks is not None:
            if down and not again and player == 0:
                self.m_fight.m_choices.append(name)
        else:
            return False
        return True

    def pad(self, player, button, down, again):
        """A button of a controller."""
        if not again:
            (self.m_pads[player].add if down else (
                self.m_pads[player].discard))(button)
        if down and self.m_loading is not None:
            self.m_loading.press()
        if button == 'start':
            if down and not again:
                self._start(player)
            return
        name = PAD_MENU.get(button)
        if self.m_results is not None and button in HURRY:
            name = 'start'
        if name is not None and name != 'select' and self._menu_button(
                player, name, down, again):
            return
        if button == 'select' and down and self.m_fight is not None:
            self._select(player)

    def _select(self, player):
        """Select of a pad; false when it means nothing here."""
        if isinstance(self.m_fight, c_rumble):
            self.m_fight.turn_to_next(player)
        elif self.m_fight.m_training is not None:
            self.m_fight.back()
        else:
            return False
        return True

    def pause(self, player=0):
        """0x3E7A20: the menu, once the scenes before the match are over."""
        fight = self.m_fight
        if fight is None or self.m_menu is not None or not fight.pauses():
            return False
        if player and (fight.m_computers[1] is not None or (
                fight.m_training is not None and (
                    fight.m_training.partner()))):
            return False                    # nobody holds the second pad
        self.m_held.clear()
        self.m_pressed.clear()
        self.m_others.clear()
        taught = [(skills.m_shared, skills.m_own) for skills in getattr(
            fight, 'm_skills', ())] or ((0, 0),) * 2
        if fight.m_training is not None:
            self.m_menu = c_training_pause(
                fight.m_numbers, fight.m_training, fight.train,
                self.m_settings, player)
            self.m_menu.m_taught = taught
            return True
        # Two computers never meet in the game: then both lists are shown.
        watched = None not in fight.m_computers
        self.m_menu = c_pause([
            number if watched or rank is None else None
            for number, rank in zip(
                fight.m_numbers[:2], fight.m_computers)], self.m_settings,
            player, isinstance(self.m_run, c_survivor))
        self.m_menu.m_taught = taught
        return True

    def _step_menu(self):
        menu = self.m_menu
        sounds = menu.step(*(
            taken(keys) for keys in (self.m_pressed, self.m_others)))
        self.m_sound.click(sounds)
        if menu.done():
            self.m_menu = None
            if menu.m_result != GOES_ON:
                self.stop()
                if menu.m_result == MENU:
                    self.closed.emit()
                else:
                    self.leads.emit(SELECT)
        self.changed.emit()

    def release(self):
        """No key is held any more, as another window took them."""
        self.m_held.clear()
        self.m_drag = None

    def buttons(self):
        starts = [START_BUTTON * one for one in self.m_starts]
        self.m_starts = [False, False]
        if self.playing() and self.m_fight.m_asks is not None:
            return starts                   # the rest is for the menu there
        settings = self.m_settings or default_settings()
        held = [sum(button for key, button in keys.items()
                    if key in self.m_held) | fight_buttons(
                        self.m_pads[player], settings, player)
                for player, keys in enumerate(KEYS)]
        return [held[self._seat(one)] | start
                for one, start in enumerate(starts)]

    def _tick(self, now=None):
        """As many game frames as are due, and one picture of the last.

        A match keeps its speed where pictures take longer than a frame.
        """
        now = time.perf_counter() if now is None else now
        self.m_due += 1.0 if self.m_clock is None else (
            now - self.m_clock) * RATE
        self.m_clock = now
        frames = min(int(self.m_due + 0.01), MOST_AT_ONCE)
        self.m_due = min(self.m_due - frames, 1.0)
        for left in reversed(range(frames)):
            self.m_behind = left > 0
            try:
                self.step()
            finally:
                self.m_behind = False
            if not self.m_timer.isActive():
                break

    def step(self):
        """One game frame."""
        if not self.active() or self.m_busy:
            return
        if self.m_loading is not None:
            self._step_loading()
            return
        if self.m_ranking is not None:
            self._step_ranking()                # and then the stage below it
        if self.m_over is not None:
            self._step_over()
            return
        if self.m_menu is not None:
            self._step_menu()
            return
        self.m_busy = True
        try:
            self._step_match()
        except Exception as error:
            # What failed once fails in every frame: tell it once, and leave.
            traceback.print_exc()
            self._fail(error)
            self.closed.emit()
            return
        finally:
            self.m_busy = False
        self._after_step()

    def _step_match(self):
        if not self.m_pause.isChecked():
            before = self.m_fight.m_fighters
            moved = self.m_fight.step(
                self.buttons() if self.m_results is None else (0, 0))
            self.m_sound.step(self.m_fight, self.m_fight.camera(), moved)
            if self.m_fight.m_fighters is not before:
                self.m_view.restart()       # another round
            elif moved:
                self.m_view.step()
        if self.m_camera.currentData()[0] == FREE:
            speed = max(0.4, self.m_free.m_distance / 60)
            for key in self.m_held.intersection(FLY):
                self.m_free.fly(*(speed * way for way in FLY[key]))
        if not self.m_behind:
            self._draw()

    def _after_step(self):
        if self.m_demo is not None:
            if self.m_fight.over():
                self._leave_demo(LOGOS)
                return
        elif self.m_fight.m_result is not None:
            self._follow(self.m_fight.m_result)
        elif self.m_fight.m_gains is not None:
            self._step_gains()
        elif self.m_results is not None:
            self._step_results()
        elif self.m_fight.winner() is not None:
            self.m_pressed.clear()
            self.m_others.clear()
            winner = self.m_fight.winner()
            gains = gains_of_two(self.m_cards, self.m_records, winner) if (
                any(self.m_cards)) else (None, None)
            self.m_results = c_versus_results(
                winner, self.m_tally.m_wins, self.m_tally.m_draws, gains) if (
                    self.m_duel is None) else c_duel_results(winner, gains)
        self.changed.emit()

    def _step_gains(self):
        """What the card has gained by this match."""
        if self.m_results is None:
            self.m_pressed.clear()
            self.m_results = self.m_fight.m_gains
        for sound in () if self.m_results.m_result is not None else (
                self.m_results.step(taken(self.m_pressed))):
            if sound[0] == MUSIC:
                self.m_sound.scene(sound[1])
            else:
                self.m_sound.click([sound])
        comes = getattr(self.m_results, 'comes', int)()
        if comes:
            self.m_fight.m_ring.win(comes)
        if self.m_results.m_result is not None and not self._saves(
                [getattr(self.m_run, 'm_card', None)]):
            self.m_results = None
            self.m_fight.gains_seen()

    def _saves(self, cards):
        """0x4031E0: with Auto-Save the cards go to the memory card now.

        True as long as that takes.
        """
        if self.m_saving is None:
            self.m_pressed.clear()
            self.m_saving = self.m_saver([one for one in cards if one])
            if self.m_saving is None:
                return False
        self.m_sound.click(self.m_saving.step(taken(self.m_pressed)))
        if not self.m_saving.done():
            return True
        self.m_saved(self.m_saving)
        self.m_saving = None
        return False

    def _step_results(self):
        """0x3E7980: again, other fighters, or the main menu."""
        results = self.m_results
        if results.m_result is None:
            self.m_sound.click(results.step(*(
                taken(keys) for keys in (self.m_pressed, self.m_others))))
        if results.m_result is not None and self._saves(self.m_cards):
            return
        if results.m_result == AGAIN and self.m_duel is not None:
            run = self.m_duel.goes_on(self.m_fight.winner())
            self.stop()
            self.m_run = run
            self.leads.emit(LADDER)
        elif results.m_result == AGAIN:
            self.m_results = None
            self.m_fight.go_on()
        elif results.m_result is not None:
            self.stop()
            if results.m_result == TO_MENU:
                self.closed.emit()
            else:
                self.leads.emit(SELECT)

    def _follow(self, result):
        """What comes after a match of the original game."""
        run = self.m_run
        if result == SAME or result == NEXT and not run.over() and (
                isinstance(run, c_survivor)):
            match = run.match()
            self.open(match['stage'], match['fighters'], self.m_colors,
                      self.m_mode, run)
        elif result == GIVE_UP or run.over():
            rolled = self.m_fight.m_finale is not None
            self.stop()
            self.m_over = c_game_over() if result == GIVE_UP or rolled else (
                c_congratulations() if isinstance(run, c_survivor) else
                c_credits(self.m_known))            # 0x3E7860
            self.setVisible(True)
            self.m_timer.start()
        else:
            self.stop()
            self.m_run = run
            self.leads.emit({
                NEXT: LADDER, CHANGE: SELECT, JOINED: JOIN}[result])

    def _step_over(self):
        """Credits or a picture, then 0x3F9D90; then the title again."""
        last = isinstance(self.m_over, c_game_over)
        self.m_sound.scene(GAME_OVER if last else CREDITS if isinstance(
            self.m_over, c_credits) else CONGRATULATES)
        self.m_over.step(['start'] if any(
            held & START_BUTTON for held in self.buttons()) else ())
        if self.m_over.m_over and not last:
            self.m_over = c_game_over()
            self.m_held.clear()
        elif self.m_over.m_over:
            self.stop()
            self.leads.emit(TITLE)
        self.changed.emit()

    def _step_loading(self):
        """One frame of the screen; the match follows out of its black."""
        loading = self.m_loading
        if loading.step():
            self.m_loading = None
            if loading.m_error is not None:
                self._fail(loading.m_error)
                self.closed.emit()
                return
            self._begin(*loading.m_result)
            if self.m_demo is not None:
                self.m_ranking = c_title_ranking()
        self.changed.emit()

    def _step_ranking(self):
        """It lies over the stage of the fight that follows."""
        if not self.m_pause.isChecked():
            self.m_ranking.step()
            if self.m_ranking.m_next == FIGHT:
                self.m_ranking = None
                self.m_fight.skip()
                self.m_view.restart()

    def _draw(self):
        width, height, _one = self.m_view.m_renderer.m_size
        self.m_picture = G.QImage(
            self.m_view.picture(**self.view()), width, height, 4 * width,
            G.QImage.Format.Format_RGBX8888).copy()

    def paint(self, painter, smooth=True):
        if self.m_loading is not None:
            self.m_loading.paint(painter, smooth)
        elif self.m_over is not None:
            painter.fillRect(SCREEN, G.QColor(0, 0, 0))
            if self.m_overlay is not None:
                self.m_overlay.paint(
                    painter, self.m_over.sprites(), self.m_over.shade())
            if self.m_letters.writes():
                self.m_letters.paint(
                    painter, self.m_over.letters(), smooth=smooth)
            if isinstance(self.m_over, c_congratulations):
                painter.fillRect(SCREEN, G.QColor.fromRgbF(
                    0.0, 0.0, 0.0, self.m_over.shade()))
        elif self.m_picture is not None:
            painter.setRenderHint(
                G.QPainter.RenderHint.SmoothPixmapTransform, smooth)
            painter.drawImage(SCREEN, self.m_picture)
            if self.m_ranking is not None:
                self.m_letters.paint(painter, self.m_ranking.draw(),
                                     self.m_ranking.m_fade.m_value, smooth)
            elif self.m_results is not None:
                self._paint_results(painter, smooth)
            elif self.m_overlay is not None and self.playing():
                self._paint_gauges(painter, smooth)
                self.m_overlay.paint(
                    painter, (), self.m_fight.dark() if (
                        self.m_menu is None) else self.m_menu.m_shade,
                    self.m_fight.white())
                if self.m_letters.writes():
                    self.m_letters.paint(
                        painter, self.m_fight.letters() if (
                            self.m_menu is None) else self.m_menu.draw(),
                        smooth=smooth)
                joins = getattr(self.m_fight, 'm_joins', None)
                if joins is not None:           # over everything
                    self.m_overlay.paint(painter, joins.sprites())

    def _paint_gauges(self, painter, smooth):
        """And all else that lies below what makes the picture darker."""
        bars = self.m_bars.isChecked()
        self.m_overlay.paint(painter, self.m_fight.sprites(bars))
        if bars and self.m_letters.writes():
            self.m_letters.paint(painter, self.m_fight.names(), smooth=smooth)

    def _paint_results(self, painter, smooth):
        """Over the last picture of the match, which is darker."""
        if self.m_overlay is not None:
            self._paint_gauges(painter, smooth)
        for shade, over in ((self.m_results.shade(), True),
                            (self.m_results.fade(), False)):
            painter.fillRect(SCREEN, G.QColor.fromRgbF(0.0, 0.0, 0.0, shade))
            if over and self.m_letters.writes():
                self.m_letters.paint(
                    painter, self.m_results.draw(), smooth=smooth)
        if self.m_saving is not None and self.m_letters.writes():
            out = []                            # above the black (0x4F8D98)
            self.m_saving.draw(out)
            self.m_letters.paint(painter, out, smooth=smooth)

    def hideEvent(self, event):
        self.m_timer.stop()
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        if self.playing() and self.m_view is not None:
            self.refresh_stage()
        if self.active():
            self.m_timer.start()
