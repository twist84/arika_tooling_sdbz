"""The screen the EU beta shows while a match or Shenron's scene loads.

Two pictures lie on each other, the stage and who is next, each with a strip of
words below its visible part. The letters of NOW LOADING go up and down one
after the other. See `research/NATIVE_LOADING.md`.
"""
import math

from arika.screens.native_cards import c_fade
from arika.screens.native_options_menu import FADE_FRAMES, WHITE, sprite

ORIGINAL, SURVIVOR, VERSUS, TRAINING = 1, 2, 3, 4       # as in the main menu
NEXT_STAGE = frozenset((ORIGINAL, VERSUS))              # others: no such words
SHENRON, SHENRON_STAGE = 0, 11
# By stage and by fighter (0x4B37E0, 0x4B3760).
STAGES = {stage: 'd03t04%02d' % stage for stage in range(1, 13)}
STAGES[SHENRON_STAGE] = 'd03t0408'
WHO = {who: 'd03t05%02d' % who for who in (
    1, 2, 3, 4, 5, 9, 10, 11, 12, *range(22, 31))}
WHO[SHENRON] = 'd03t05snr'
# Where each part lies: its place, how near, and its part of the picture.
SCENE = 0.0, 0.0, 0.0, (0, 0, 512, 448)
FIGURE = 0.0, 0.0, 5.0, (0, 0, 512, 448)
WORDS = 31.0, 56.0, 10.0, (0, 448, 276, 507)
NAME = 160.0, 374.0, 10.0, (164, 448, 512, 488)
# The letters (0x41CE70): a round of 60 frames, each 10 further than the last.
TEXT, LEFT, TOP, APART, SWING, ROUND, LATER = (
    'NOW LOADING', 30.0, 395.0, 12.0, 5.0, 60, 10)
SKIP = 'SKIP'                           # over a scene that a button leaves
SHADOW, RAISED = (0.5, 0.5, 0.5, 1.0), 2.0
ARRIVES, SHOWN, LEAVES, DONE = 'arrives', 'shown', 'leaves', 'done'
LEAST = 60          # not from the game, which takes longer than we do


def textures(stage, who):
    """The files of a screen; None when the game has no picture for it."""
    if stage not in STAGES or who not in WHO:
        return None
    return {'stage': ('dis/d03/%s.pix' % STAGES[stage], 0),
            'who': ('dis/d03/%s.pix' % WHO[who], 0)}


def shown_fighter(mode, fighters):
    """0x3E69F8: the opponent, but oneself without "Next Stage"."""
    return fighters[1 if mode in NEXT_STAGE else 0]


class c_letters:
    """0x41CE70"""

    def __init__(self, text=TEXT):
        self.m_text = text
        self.m_ages = [index * LATER % ROUND for index in range(len(text))]

    def step(self):
        self.m_ages = [(age + 1) % ROUND for age in self.m_ages]

    def draw(self, out):
        for index, (letter, age) in enumerate(zip(self.m_text, self.m_ages)):
            x, y = LEFT + APART * index, TOP + SWING * math.sin(
                math.tau * age / ROUND)
            if letter != ' ':
                out.append(('text', x, y, 1.0, letter, SHADOW))
                out.append(('text', x + RAISED, y + RAISED, 1.0, letter,
                            WHITE))


class c_native_loading:
    """0x3E68B0: out of the black, there while it loads, and black again."""

    def __init__(self, next_stage=True):
        self.m_words, self.m_letters = next_stage, c_letters()
        self.m_fade, self.m_state, self.m_age = c_fade(), ARRIVES, 0
        self.m_fade.start(False, FADE_FRAMES, 1.0)

    def step(self, loaded, pressed=False):
        """One frame; `pressed` leaves as soon as everything is loaded."""
        self.m_age += 1
        self.m_letters.step()
        self.m_fade.update()
        if self.m_state == ARRIVES and not self.m_fade.busy():
            self.m_state = SHOWN
        elif self.m_state == SHOWN and loaded and (
                pressed or self.m_age >= LEAST):
            self.m_state = LEAVES
            self.m_fade.start(True, FADE_FRAMES, 0.0)
        elif self.m_state == LEAVES and not self.m_fade.busy():
            self.m_state = DONE

    def fade(self):
        return self.m_fade.m_value

    def draw(self):
        """The pictures and letters of this frame; nothing once it is done."""
        out = []
        if self.m_state == DONE:
            return out
        for texture, place in (('stage', SCENE), ('who', FIGURE), (
                'stage', WORDS if self.m_words else None), ('who', NAME)):
            if place is not None:
                out.append(sprite(texture, *place))
        self.m_letters.draw(out)
        return out
