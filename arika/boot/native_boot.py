"""From power-on to the main menu (EU beta).

Four apps of the original, one class each: the video mode (app 5), the health
warning (app 1), the logos (app 4) and the title (app 3). `c_native_boot` runs
them one after the other. One `step` is one game frame; `draw` returns the
frame's sprites and texts in the 512x448 screen space.
"""
import struct

from arika.screens.native_cards import c_fade
from arika.screens.native_options_menu import sprite

TEXTURES = {
    'health': ('dis/d03/d03t0801.pix', 0),
    'logo0': ('dis/d03/d03t0205.pix', 0),
    'logo1': ('dis/d03/d03t0203.pix', 0),
    'logo2': ('dis/d03/d03t0202.pix', 0),
    'title0': ('dis/d03/d03t0101.pix', 0),
    'title1': ('dis/d03/d03t0103.pix', 0),
    'title2': ('dis/d05/d05t0101.pix', 0),
}
MENU, DEMO, HEALTH = 42, 6, 1           # the apps that are asked for next
FRAME = 1.0 / 60.0
SCREEN = 0, 0, 512, 448


def _add(value, step):
    """The console keeps its clocks in single precision."""
    single = lambda number: struct.unpack('<f', struct.pack('<f', number))[0]
    return single(value + single(step))


class c_boot_app:
    """What the four apps share: the fade and the app that follows."""

    def __init__(self):
        self.m_fade, self.m_white = c_fade(True), False
        self.m_phase, self.m_age = 0, 0.0
        self.m_next, self.m_started = None, False
        self.m_sounds = []

    def _cover(self, frames, value=-1.0, white=False):
        """Fade to black or white."""
        self.m_white = white
        self.m_fade.start(True, frames, value)

    def _reveal(self, frames, value=-1.0, white=False):
        self.m_white = white
        self.m_fade.start(False, frames, value)

    def step(self, pressed=()):
        """Advance one frame and return the sounds it starts."""
        self.m_sounds = []
        if self.m_started:              # the main loop fades first
            self.m_fade.update()
        self.m_started = True
        if self.m_next is None:
            self._update(frozenset(pressed))
        return tuple(self.m_sounds)

    def done(self):
        return self.m_next is not None

    def skip(self):
        """End the screen at once; not something the original offers."""
        self.m_next = self.FOLLOWS


class c_video_mode(c_boot_app):
    """0x41ECA0: 50 or 60 Hz, a test picture, and on to the game."""

    FOLLOWS = HEALTH
    LINES = ' 50Hz', ' 60Hz', ' TEST', 'To Game'
    TEST, GO = 2, 3
    (START, WAIT, CHOOSE, LEAVE, LEAVING) = range(5)
    SET_MODE = 10
    (TEST_OUT, TEST_GONE, TEST_IN, TEST_SHOW, TEST_BACK) = range(20, 25)

    def __init__(self):
        super().__init__()
        self.m_line, self.m_test = 0, False
        self._reveal(15, 0.0)

    def _update(self, pressed):
        busy = self.m_fade.busy()
        if self.m_phase in (self.START, self.WAIT):
            self.m_phase = self.WAIT if busy else self.CHOOSE
        elif self.m_phase == self.CHOOSE:
            if 'down' in pressed or 'up' in pressed:
                self.m_line = (self.m_line + (
                    1 if 'down' in pressed else -1)) % len(self.LINES)
            elif 'confirm' in pressed:
                self.m_phase = {self.TEST: self.TEST_OUT,
                                self.GO: self.LEAVE}.get(
                                    self.m_line, self.SET_MODE)
        elif self.m_phase == self.SET_MODE:
            self.m_phase = self.CHOOSE
        elif self.m_phase == self.LEAVE:
            self._cover(60)
            self.m_phase = self.LEAVING
        elif self.m_phase == self.LEAVING:
            if not busy:
                self.m_next = HEALTH
        elif self.m_phase == self.TEST_OUT:
            self._cover(30)
            self.m_phase = self.TEST_GONE
        elif self.m_phase == self.TEST_SHOW:
            self.m_age = _add(self.m_age, -FRAME)
            if self.m_age < 0.0:
                self._cover(30, 0.0)
                self.m_phase = self.TEST_BACK
        elif not busy:
            if self.m_phase == self.TEST_IN:
                self.m_age, self.m_phase = 5.0, self.TEST_SHOW
                return
            self.m_test = self.m_phase == self.TEST_GONE
            if self.m_test:
                self._reveal(30)
                self.m_phase = self.TEST_IN
            else:
                self._reveal(30, 0.0)
                self.m_phase = self.WAIT

    def draw(self):
        if self.m_phase == self.SET_MODE:
            return []
        if self.m_test:
            return [sprite('health', 0.0, 0.0, 0.0, SCREEN)]
        light = 1.0 - self.m_fade.m_value
        return [('text', 100.0, 100.0 + 40.0 * index, 1.0, line,
                 (light, 0.0, 0.0, 1.0) if index == self.m_line else
                 (light, light, light, 1.0))
                for index, line in enumerate(self.LINES)]


class c_health_warning(c_boot_app):
    """0x3FA9A0: four seconds, with a second of fading around them.

    The original looks for a save on the memory cards first. That dialog says
    nothing when it is content, so it is left out.
    """

    FOLLOWS = DEMO
    FIND_SAVE, SAVE_FOUND, ARRIVING, SHOWN, LEAVING = range(5)

    def __init__(self):
        super().__init__()
        self._cover(15, 0.0)

    def _update(self, _pressed):
        busy = self.m_fade.busy()
        if self.m_phase == self.FIND_SAVE:
            self.m_phase = self.SAVE_FOUND
        elif self.m_phase == self.SAVE_FOUND:
            self._reveal(60, 1.0)
            self.m_phase = self.ARRIVING
        elif self.m_phase == self.SHOWN:
            self.m_age = _add(self.m_age, FRAME)
            if self.m_age > 4.0:
                self._cover(60, white=True)
                self.m_phase = self.LEAVING
        elif not busy:
            if self.m_phase == self.ARRIVING:
                self.m_phase = self.SHOWN
            else:
                self.m_next = DEMO

    def draw(self):
        if self.m_phase < self.ARRIVING:
            return []
        return [sprite('health', 0.0, 0.0, 0.0, SCREEN)]


class c_logos(c_boot_app):
    """0x41E620: three logos of two seconds each. Start shortens them."""

    FOLLOWS = MENU
    NEXT, ARRIVING, SHOWN, LEAVE, LEAVING, PAUSE = range(6)
    LAST = 10
    SECONDS, PAUSE_SECONDS = 2.0, 1.0 / 12.0

    def __init__(self):
        super().__init__()
        self.m_logo, self.m_skipped = 0, False
        self.m_coming = 0
        self._reveal(60, 1.0, True)

    def _update(self, pressed):
        busy = self.m_fade.busy()
        self.m_age = _add(self.m_age, FRAME)
        if self.m_phase == self.NEXT:
            self.m_logo, self.m_coming = self.m_coming, (
                self.m_coming + 1) % 3
            self.m_skipped, self.m_age = False, 0.0
            self.m_phase = self.ARRIVING
        if self.m_phase == self.ARRIVING:
            if busy:
                return
            self.m_age, self.m_phase = 0.0, self.SHOWN
        if self.m_phase == self.SHOWN:
            self.m_skipped = 'start' in pressed
            if self.m_skipped or self.m_age >= self.SECONDS:
                self.m_phase = self.LEAVE
        elif self.m_phase == self.LEAVE:
            if self.m_logo == 2:
                self._cover(60)
                self.m_phase = self.LAST
            else:
                if not self.m_skipped:
                    self._cover(60, white=True)
                self.m_phase = self.LEAVING
        elif self.m_phase == self.LEAVING:
            if not busy:
                self.m_age, self.m_phase = 0.0, self.PAUSE
        elif self.m_phase == self.PAUSE:
            if self.m_age >= self.PAUSE_SECONDS:
                self._reveal(60, white=True)
                self.m_phase = self.NEXT
        elif not busy:
            self.m_next = MENU

    def draw(self):
        return [sprite('logo%d' % self.m_logo, 0.0, 0.0, 0.0,
                       (0, 0, 512, 447))]


class c_opening_movie(c_boot_app):
    """0x3E1BD0: `movie/op_usa.sfd`, a file of its own on the disc.

    Whoever shows the pictures sets `m_ended` when there are no more.
    """

    FOLLOWS = MENU
    PLAYING, LEAVING, STOPPED, _, LAST = range(5)
    SECONDS, AFTER_ENDING, AFTER_START = 83.0, 230.0, 1000.0

    def __init__(self):
        super().__init__()
        self.m_ended = False
        self.m_fade.start(False, 1, 0.0)
        self.m_fade.update()

    def _update(self, pressed):
        if self.m_ended:
            self.m_age = self.AFTER_ENDING
        if self.m_phase == self.PLAYING and 'start' in pressed:
            self.m_age = self.AFTER_START
        if self.m_phase == self.PLAYING:
            self.m_age = _add(self.m_age, FRAME)
            if self.m_age > self.SECONDS:
                self._cover(15, white=True)
                self.m_phase = self.LEAVING
        elif self.m_phase == self.LEAVING:
            if not self.m_fade.busy():
                self.m_phase = self.STOPPED
        elif self.m_phase == self.LAST:
            self.m_next = MENU
        else:
            self.m_phase += 1

    def draw(self):
        return []


class c_title(c_boot_app):
    """0x3F7150: the title with its blinking PRESS START BUTTON."""

    FOLLOWS = MENU
    WAIT, START, LEAVING, UNLOAD, DARK, GONE = range(6)
    IDLE = 10
    VOICE_AFTER, IDLE_AFTER = 1.0, 20.0
    VOICE, START_SOUND = (8, 12), (7, 13)
    BLINK_FROM, BLINK_UNTIL = 1.0, 3.0
    LINES = (('1989 BIRD STUDIO/SHUEISHA, TOEI ANIMATION', 381.0),
             ('2006 NAMCO BANDAI GAMES', 398.0))
    PROMPT = ((118.0, (278, 357, 370, 387)), (212.0, (80, 387, 170, 417)),
              (304.0, (170, 387, 280, 417)))

    def __init__(self):
        super().__init__()
        self.m_blink, self.m_spoken, self.m_shown = 0.0, False, False
        self._reveal(15)

    def step(self, pressed=()):
        sounds = super().step(pressed)
        # The clock of the whole game, which nothing sets back (0x2E4E10).
        self.m_blink = _add(self.m_blink, FRAME)
        if self.m_blink > self.BLINK_UNTIL:
            self.m_blink = 0.0
        self.m_shown = self.m_blink > self.BLINK_FROM
        return sounds

    def _update(self, pressed):
        busy = self.m_fade.busy()
        self.m_age = _add(self.m_age, FRAME)
        if (not self.m_spoken and self.m_age >= self.VOICE_AFTER and
                self.m_phase not in (self.UNLOAD, self.DARK, self.GONE)):
            self.m_spoken = True
            self.m_sounds.append(self.VOICE)
        if self.m_phase == self.WAIT:
            if 'start' in pressed:
                self.m_sounds.append(self.START_SOUND)
                self.m_phase = self.START
            elif self.m_age >= self.IDLE_AFTER:
                self._cover(15)
                self.m_phase = self.IDLE
        elif self.m_phase == self.START:
            self._cover(3, 0.0, True)
            self.m_phase = self.LEAVING
        elif self.m_phase == self.UNLOAD:   # after the white flash (0x3F79D8)
            self._cover(15, 0.0)
            self.m_phase = self.DARK
        elif not busy:
            if self.m_phase in (self.LEAVING, self.DARK):
                self.m_phase += 1
            else:
                self.m_next = DEMO if self.m_phase == self.IDLE else MENU

    def draw(self):
        out = [sprite('title1', 0.0, 0.0, 0.0, SCREEN, (0.6, 0.6, 0.6, 1.0)),
               sprite('title0', 128.0, 28.0, 1.0, (0, 0, 257, 306))]
        if self.m_shown:
            out += [sprite('title0', x, 344.0, 1.0, rect)
                    for x, rect in self.PROMPT]
        alpha = 1.0 - self.m_fade.m_value
        for shift, shade in ((2.0, 0.25), (0.0, 1.0)):
            out += [('text', 86.0 + shift, y + shift, 0.67, line,
                     (shade, shade, shade, alpha)) for line, y in self.LINES]
        out += [sprite('title2', 68.0, y, 2.0, (15, 97, 32, 114))
                for _line, y in self.LINES]
        return out


class c_native_boot:
    """The screens in the order in which the original asks for them.

    App 5 asks for app 1, which asks for the demo (app 6). The demo runs the
    logos, then the opening movie, and then asks for the title. By itself it
    chooses "To Game" and presses Start. Without a `movie` it is left out.
    """

    SCREENS = {'video': c_video_mode, 'health': c_health_warning,
               'logos': c_logos, 'movie': c_opening_movie,
               'title': c_title}
    # Screen -> frames to wait and the button to press then.
    BY_ITSELF = {'video': ((60, 'up'), (20, 'confirm')),
                 'title': ((150, 'start'),)}

    def __init__(self, first='video', by_itself=True, movie=False):
        self.m_order = tuple(name for name in self.SCREENS
                             if movie or name != 'movie')
        self.m_by_itself = by_itself
        self.m_result = None
        self._show(first)

    def _show(self, name):
        self.m_name, self.m_app = name, self.SCREENS[name]()
        self.m_script = list(self.BY_ITSELF.get(name, ()))
        self.m_wait = 0
        self.m_idle = False             # the title comes back after the demo

    def fade(self):
        return self.m_app.m_fade.m_value

    def white(self):
        """Whether the fade is white instead of black."""
        return self.m_app.m_white

    def step(self, pressed=()):
        """Advance one frame and return the sounds it starts."""
        if self.m_result:
            return ()
        if pressed:
            self.m_script = []          # the player has taken over
        elif self.m_by_itself and self.m_script:
            self.m_wait += 1
            if self.m_wait > self.m_script[0][0]:
                self.m_wait, pressed = 0, (self.m_script.pop(0)[1],)
        sounds = self.m_app.step(pressed)
        if self.m_app.done():
            self._follow()
        return sounds

    def skip(self):
        self.m_app.skip()
        self._follow()

    def _follow(self):
        place = self.m_order.index(self.m_name) + 1
        if place < len(self.m_order):
            self._show(self.m_order[place])
        elif self.m_app.m_next == DEMO:
            self._show('title')         # the demo fight is not reproduced
            self.m_script, self.m_idle = [], True
        else:
            self.m_result = 'menu'

    def draw(self):
        return self.m_app.draw()
