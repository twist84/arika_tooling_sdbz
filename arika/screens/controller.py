"""Game controllers for the Main menu tab, read with SDL.

`c_pads` knows which controllers are there and what is pressed on them, by the
names of the PS2's buttons. The first one is player 1, the next player 2; who
unplugs theirs keeps the place for it. `c_pad_hub` asks for news while the
editor is in front, and passes them on. Without the packages PySDL2 and
pysdl2-dll the editor works as before, with the keyboard.
"""
import warnings

from PySide6 import QtCore as C, QtWidgets as W

try:
    with warnings.catch_warnings():         # it tells which library it took
        warnings.simplefilter('ignore')
        import sdl2
except Exception:                           # not installed, or no library
    sdl2 = None

PLAYERS = 2
WAYS = 'up', 'down', 'left', 'right'
# The buttons by SDL's names, which are those of an Xbox controller.
BUTTONS = {
    'a': 'cross', 'b': 'circle', 'x': 'square', 'y': 'triangle',
    'back': 'select', 'start': 'start', 'leftshoulder': 'l1',
    'rightshoulder': 'r1', 'dpad_up': 'up', 'dpad_down': 'down',
    'dpad_left': 'left', 'dpad_right': 'right'}
TRIGGERS = {'triggerleft': 'l2', 'triggerright': 'r2'}
# How far a stick or a trigger goes before it counts (0x336640), and until it
# is over; the original has no second limit.
FAR, NEAR = 0.4, 0.35
# What the buttons mean in menus (0x439530, 0x336420). Circle means nothing.
MENU = {**{way: way for way in WAYS}, 'cross': 'confirm',
        'triangle': 'cancel', 'start': 'start', 'select': 'select'}
HURRY = 'square', 'circle'              # like Start where any will do: 0x3D0
# The eight rows of Key Config, and the buttons of the game that stand for
# each action there (0x4A4770).
ROWS = 'square', 'triangle', 'cross', 'circle', 'l1', 'l2', 'r1', 'r2'
ACTIONS = 0x100, 0x40, 0x180, 0xC0, 0x140, 0x240, 0x80, 0x200, 0x280, 0
DIRECTIONS = {'up': 1, 'down': 2, 'left': 4, 'right': 8}
WAITS, AGAIN = 20, 4                    # frames until a direction repeats
FAST, SLOW = 8, 1000                    # ms between two looks


def taken(presses):
    """All that was pressed since the last frame; it counts in this one only.

    What a menu does not take while it moves is not to come afterwards.
    """
    names = tuple(dict.fromkeys(presses))
    presses.clear()
    return names


def fight_buttons(names, settings, player):
    """What is held in a match, by the player's Key Config."""
    keys, held = settings['keys'][player], 0
    for row, name in enumerate(ROWS):
        if name in names:
            held |= ACTIONS[keys['button_%d' % row]]
    return held | sum(bit for name, bit in DIRECTIONS.items()
                      if name in names)


def tilted(value, name, before):
    """Does a stick or trigger count? It has to come back a bit to end."""
    return value >= (NEAR if name in before else FAR)


class c_repeater:
    """Directions that are held come again, as in the game's menus."""

    def __init__(self):
        self.m_held, self.m_due = {}, 0.0

    def step(self, names, seconds):
        """Returns what repeats now."""
        out = []
        for name in WAYS:
            if name not in names:
                self.m_held.pop(name, None)
                continue
            left = self.m_held.get(name, WAITS / 60) - seconds
            if left <= 0:
                out.append(name)
                left = max(left + AGAIN / 60, 0.0)
            self.m_held[name] = left
        return out


class c_pads:
    """The controllers that SDL sees."""

    def __init__(self):
        self.m_error = '' if sdl2 is not None else (
            'the packages PySDL2 and pysdl2-dll are not installed')
        self.m_pads = [None] * PLAYERS      # (id, controller) by player
        self.m_down = [frozenset()] * PLAYERS
        if sdl2 is None:
            return
        for hint in (b'SDL_NO_SIGNAL_HANDLERS',
                     b'SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS',
                     b'SDL_JOYSTICK_THREAD'):
            sdl2.SDL_SetHint(hint, b'1')
        if sdl2.SDL_InitSubSystem(sdl2.SDL_INIT_GAMECONTROLLER):
            self.m_error = sdl2.SDL_GetError().decode(errors='replace')
        else:
            self.m_buttons = [(getattr(
                sdl2, 'SDL_CONTROLLER_BUTTON_' + name.upper()), called)
                for name, called in BUTTONS.items()]
            self.m_axes = [(getattr(
                sdl2, 'SDL_CONTROLLER_AXIS_' + name.upper()), called)
                for name, called in TRIGGERS.items()]

    def close(self):
        if not self.m_error:
            for pad in self.m_pads:
                if pad is not None:
                    sdl2.SDL_GameControllerClose(pad[1])
            self.m_pads = [None] * PLAYERS
            sdl2.SDL_QuitSubSystem(sdl2.SDL_INIT_GAMECONTROLLER)
            self.m_error = 'closed'

    def names(self):
        """What the controllers are called, None for who has none."""
        return [pad and (sdl2.SDL_GameControllerName(pad[1]) or (
            b'Controller')).decode(errors='replace') for pad in self.m_pads]

    def look(self):
        """Find what was plugged in or out; true when that is news."""
        if self.m_error:
            return False
        sdl2.SDL_JoystickUpdate()
        # Nobody else reads these events, so they are not to pile up.
        sdl2.SDL_FlushEvents(sdl2.SDL_FIRSTEVENT, sdl2.SDL_LASTEVENT)
        news = False
        for player, pad in enumerate(self.m_pads):
            if pad and not sdl2.SDL_GameControllerGetAttached(pad[1]):
                sdl2.SDL_GameControllerClose(pad[1])
                self.m_pads[player], news = None, True
        known = {pad[0] for pad in self.m_pads if pad}
        for index in range(sdl2.SDL_NumJoysticks()):
            who = sdl2.SDL_JoystickGetDeviceInstanceID(index)
            if None not in self.m_pads:
                break
            if who in known or not sdl2.SDL_IsGameController(index):
                continue
            opened = sdl2.SDL_GameControllerOpen(index)
            if opened:
                self.m_pads[self.m_pads.index(None)] = who, opened
                news = True
        return news

    def poll(self):
        """The buttons that are down for each player."""
        if not self.m_error:
            sdl2.SDL_GameControllerUpdate()
            self.m_down = [self._read(pad, before) for pad, before in zip(
                self.m_pads, self.m_down)]
        return self.m_down

    def _read(self, pad, before):
        if pad is None:
            return frozenset()
        down = {called for button, called in self.m_buttons
                if sdl2.SDL_GameControllerGetButton(pad[1], button)}
        axis = lambda which: sdl2.SDL_GameControllerGetAxis(
            pad[1], which) / 32767
        down |= {called for which, called in self.m_axes
                 if tilted(axis(which), called, before)}
        if down.intersection(WAYS):         # 0x1D8B2C: then the stick rests
            return frozenset(down)
        for which, less, more in (
                (sdl2.SDL_CONTROLLER_AXIS_LEFTX, 'left', 'right'),
                (sdl2.SDL_CONTROLLER_AXIS_LEFTY, 'up', 'down')):
            value = axis(which)
            down |= {name for name, much in ((less, -value), (more, value))
                     if tilted(much, name, before)}
        return frozenset(down)

    def shake(self, player, strong=1.0, seconds=0.3):
        """Let one vibrate, if it can."""
        pad = self.m_pads[player]
        if pad is not None:
            sdl2.SDL_GameControllerRumble(
                pad[1], int(strong * 0xFFFF), int(strong * 0xFFFF),
                int(1000 * seconds))


class c_pad_hub(C.QObject):
    """Tells what happens on the controllers while the editor is in front."""

    # Player, button, whether it went down, and whether it only repeats.
    button = C.Signal(int, str, bool, bool)
    plugged = C.Signal(list)                # the names, by player

    def __init__(self, parent, pads=None):
        super().__init__(parent)
        self.m_pads = pads                  # SDL starts with the first `start`
        self.m_down = [frozenset()] * PLAYERS
        self.m_repeaters = [c_repeater() for _player in range(PLAYERS)]
        self.m_clock, self.m_looked = C.QElapsedTimer(), 0
        self.m_timer = C.QTimer(self)
        self.m_timer.setTimerType(C.Qt.TimerType.PreciseTimer)
        self.m_timer.timeout.connect(self.step)

    def start(self):
        if self.m_pads is None:
            self.m_pads = c_pads()
        if not self.m_pads.m_error and not self.m_timer.isActive():
            self.m_clock.start()
            self.m_looked = SLOW
            self.m_timer.start(FAST)

    def stop(self):
        self.m_timer.stop()
        if self.m_pads is not None:
            self.m_pads.close()

    def shake(self, player):
        if self.m_pads is not None and not self.m_pads.m_error:
            self.m_pads.shake(player)

    def in_front(self):
        """Buttons for another program, or a dialog, are not ours."""
        return (W.QApplication.applicationState() ==
                C.Qt.ApplicationState.ApplicationActive and
                W.QApplication.activeModalWidget() is None and
                self.parent().isVisible())

    def step(self):
        passed = self.m_clock.restart()
        self.m_looked += passed
        if self.m_looked >= SLOW:
            self.m_looked = 0
            if self.m_pads.look():
                self.plugged.emit(self.m_pads.names())
            some = any(self.m_pads.m_pads)
            self.m_timer.setInterval(FAST if some else SLOW)
        self.follow(self.m_pads.poll() if self.in_front() else (
            [frozenset()] * PLAYERS), passed / 1000)

    def follow(self, down, seconds):
        for player, (new, old) in enumerate(zip(down, self.m_down)):
            for name in sorted(old - new):
                self.button.emit(player, name, False, False)
            for name in sorted(new - old):
                self.button.emit(player, name, True, False)
            for name in self.m_repeaters[player].step(new & old, seconds):
                self.button.emit(player, name, True, True)
        self.m_down = list(down)
