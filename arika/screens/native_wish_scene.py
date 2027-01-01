"""The wish scene (EU beta, app 43 at 0x402550): its steps, words and windows.

Shenron comes, asks, the menu opens, he agrees, a window says what came true,
and he leaves. Where everything stands in 3D meanwhile is in
`wish_stage.py`; without its files the steps take made-up times. His
words are pictures (0x36FF50), and so is the cloud behind them.
"""
from arika.screens.native_options_menu import CENTRE, _follow, sprite
from arika.screens.native_wish_menu import (
    BLUE_FRAME, IDLE, _c_frame, _c_text_page, c_native_wish_menu)

ASKS, AGREES, LEAVES = range(3)
POPULAR = False, 13             # Krillin's wish, which Oolong spoils
WORDS = ((0, 0, 432, 53), (0, 58, 384, 82), (0, 145, 432, 198))
VOICE = 8
# Dark letters over a blue and a red shadow that tremble.
SHADES = ((55.0, (0.1058824, 0.2117647, 0.07058824, 1.0)),
          (54.0, (0.0, 0.4196078, 0.8235294, 0.5019608)),
          (54.0, (0.8039216, 0.1764706, 0.3529412, 0.4313726)))


class c_words:
    """One line of Shenron's, with its cloud."""

    def __init__(self, chooser):
        self.m_chooser, self.m_line, self.m_left = chooser, None, 0
        self.m_age = 0.0
        self.m_offsets = (0.0,) * 4

    def say(self, line, frames=None):
        """Show a line, for good or for some frames."""
        self.m_line, self.m_left = line, frames

    def update(self):
        if self.m_left is not None and self.m_line is not None:
            self.m_left -= 1
            if self.m_left <= 0:
                self.m_line = None
        if self.m_line is not None:
            self.m_age = (self.m_age + 1.0) % 120.0
            self.m_offsets = tuple(
                self.m_chooser.uniform(-2.0, 2.0) for _ in range(4))

    def draw(self, out):
        if self.m_line is None:
            return
        out.append(sprite(
            'wish2', 256.0, 372.0, 50.0, (0, 198, 506, 315),
            scale=(1.0, _follow((1.0, 1.1, 1.0), (0.0, 60.0, 120.0),
                                self.m_age)), anchor=CENTRE))
        blue, red = self.m_offsets[:2], self.m_offsets[2:]
        for (depth, color), (x, y) in zip(SHADES, ((0.0, 0.0), blue, red)):
            out.append(sprite('wish2', 256.0 + x, 372.0 + y, depth,
                              WORDS[self.m_line], color, anchor=CENTRE))


class _c_answer(_c_text_page):
    """What came true (0x387950); three seconds, then Confirm."""

    ALIGN, WAIT = 'centre', 180

    def __init__(self, menu):
        super().__init__(menu, _c_frame(333.0, 102.0, BLUE_FRAME, gap=5.0))

    def opened(self):
        self.m_age = 0

    def run(self, pressed):
        self.m_age += 1
        return self.m_age >= self.WAIT and 'confirm' in pressed


class c_native_wish_scene:
    """The steps one after the other; `m_state` ends as 'done'."""

    # Without the 3D scene: frames to ask and to agree. Made up.
    ASKING, AGREEING, FAREWELL = 270, 150, 200
    COVER = 15

    def __init__(self, book, chooser, stage=None):
        self.m_stage, self.m_flash = stage, 0
        self.m_book, self.m_words = book, c_words(chooser)
        self.m_menu, self.m_answer = c_native_wish_menu(book), None
        self.m_state, self.m_result = 'run', None
        self.m_step, self.m_age = self._ask, 0
        self.m_sounds, self.m_events = [], []
        self.m_music, self.m_hums = None, []

    def fade(self):
        """Out of the black at the start, and back into it at the end."""
        if self.m_stage is None:
            return 0.0
        if self.m_step == self._ask:
            return max(0.0, 1.0 - self.m_age / self.COVER)
        if self.m_step == self._close:
            return min(1.0, self.m_age / self.COVER)
        return 1.0 if self.m_state == 'done' else 0.0

    def flash(self):
        """How white the picture is, from 0 to 1."""
        frames = max(self.m_flash,
                     self.m_stage.m_flash if self.m_stage else 0)
        return frames / self.COVER

    def _speak(self, line, frames=None):
        self.m_words.say(line, frames)
        self.m_sounds.append((VOICE, line))

    def _go(self, step):
        self.m_step, self.m_age = step, 0

    def step(self, pressed=()):
        """Advance one frame and return the sounds it starts."""
        self.m_sounds, self.m_events = [], []
        if self.m_state == 'done':
            self.m_hums = []
            return ()
        self.m_age += 1
        self.m_words.update()
        self.m_flash -= self.m_flash > 0
        if self.m_stage is not None:
            self.m_sounds.extend(self.m_stage.step())
        self.m_step(frozenset(pressed))
        self.m_hums = [] if self.m_stage is None else self.m_stage.m_hums
        if self.m_state == 'done':
            self.m_hums = [(None, 0.0)]
        return tuple(self.m_sounds)

    def _ask(self, pressed):
        if self.m_stage is not None:
            if 'start' in pressed:
                self.m_stage.skip()
            if self.m_age == 1:
                self.m_stage.play('summon')
            elif self.m_stage.done():
                self.m_words.say(None)
                self._go(self._choose)
            elif self.m_stage.m_camera == 6 and self.m_words.m_line is None:
                self._speak(ASKS)
        elif self.m_age == 1:
            self._speak(ASKS)
        elif self.m_age > self.ASKING or 'confirm' in pressed:
            self.m_words.say(None)
            self._go(self._choose)

    def _choose(self, pressed):
        self.m_sounds.extend(self.m_menu.step(pressed))
        for event in self.m_menu.m_events:
            self.m_music = 'new wish' if event == 'jingle' else None
        if self.m_menu.done():
            wish = self.m_menu.m_wish
            self._go(self._spoil if self.m_stage is not None and (
                wish.m_shared, wish.m_number) == POPULAR else self._agree)

    def _spoil(self, pressed):
        """The scene in place of the answer window (0x41E548)."""
        if self.m_age == 1:
            self.m_stage.play('popular')
        elif self._over(0, pressed):
            self.m_words.say(None)
            self.m_book.grant(self.m_menu.m_wish)
            self._go(self._leave)
        elif self.m_stage.m_camera == 10:
            if self.m_words.m_line is None:
                self._speak(AGREES)
        else:
            self.m_words.say(None)

    def _agree(self, pressed):
        if self.m_age == 1:
            self._speak(AGREES)
            if self.m_stage is not None:
                self.m_stage.play('answer')
        elif self._over(self.AGREEING, pressed):
            self.m_words.say(None)
            self.m_flash = self.COVER
            self.m_answer = _c_answer(self)
            self.m_answer.enter(None, None, 84.0, 320.0, 0)
            self.m_answer.m_lines = self.m_book.grant(self.m_menu.m_wish)
            self.m_music = 'granted'
            self._go(self._tell)

    def _tell(self, pressed):
        self.m_answer.advance(pressed)
        if self.m_answer.m_state == IDLE:
            self.m_music = None
            self._go(self._leave)

    def _leave(self, pressed):
        if self.m_age == 1:
            self._speak(LEAVES, self.FAREWELL)
            if self.m_stage is not None:
                self.m_stage.play('leave')
        elif self._over(self.FAREWELL, pressed):
            wish = self.m_menu.m_wish
            self._go(self._regret if self.m_stage is not None and (
                wish.m_shared, wish.m_number) == POPULAR else self._close)

    def _regret(self, pressed):
        """Krillin is left with his wish."""
        if self.m_age == 1:
            self.m_words.say(None)
            self.m_stage.play('alone')
        elif self._over(0, pressed):
            self._go(self._close)

    def _close(self, _pressed):
        if self.m_stage is None or self.m_age > self.COVER:
            self.m_state, self.m_result = 'done', 'granted'

    def _over(self, frames, pressed):
        """Whether the 3D scene has ended, or this many frames have."""
        if self.m_stage is None:
            return self.m_age > frames
        if 'start' in pressed:
            self.m_stage.skip()
        return self.m_stage.done()

    def draw(self):
        out = []
        if self.m_step == self._choose:
            out += self.m_menu.draw()
        elif self.m_answer is not None:
            self.m_answer.draw(out)
        self.m_words.draw(out)
        return out
