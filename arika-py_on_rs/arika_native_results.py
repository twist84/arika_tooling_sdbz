"""What follows a match: who won, how often, and where to go from there.

`c_versus_results` is `CAppFightResultVersus` (app 38, 0x40FF50). `step` is
one frame, and `draw` returns sprites and texts as the other menus do, in the
same 512x448 space. The last picture of the match stays behind them.
"""
import math

from arika_native_cards import c_fade
from arika_native_options_data import TEXTURES as OPTIONS_TEXTURES
from arika_native_options_menu import (
    CENTRE, _c_manager, _c_window, sprite)
from arika_pause import _c_rows_page

TEXTURES = {'window': OPTIONS_TEXTURES['window'],
            'result': ('dis/d01/d01t05.pix', 0)}
AGAIN, SELECT, MENU = 'again', 'select', 'menu'
CHOICES = 'Retry', 'Character Select', 'Main Menu'
# Pictures of `result` (0x4B8F40): the signs, WIN and DRAW, and digits.
SIGNS = (304, 206, 508, 284), (304, 128, 480, 206)
WIN, DRAW, BOX = (360, 471, 454, 499), (340, 399, 403, 418), (
    474, 301, 510, 351)
LARGE = tuple((*at, at[0] + 53, at[1] + 53) for at in (
    (140, 418), (193, 418), (246, 418), (299, 418), (352, 418),
    (405, 351), (458, 351), (405, 404), (458, 404), (458, 457)))
SMALL = tuple((140 + 22 * place, 471, 162 + 22 * place, 493)
              for place in range(10))
DROPS, SWAYS = 10, 10
DIMS, COVERS, DIMMED = 30, 15, 0.5      # 0x40BB00, 0x4104E0
BOTH = 32, 88               # the frame of a window that is nobody's
LATER, COUNTS, ASKS = 10, 40, 72        # the loser's sign, wins, choices


def drop(age, lasts=DROPS, above=True):
    """0x34B9F0: how far something is that falls into its place."""
    way = -448.0 if above else 448.0
    if age < lasts:
        return way * (1.0 - age / lasts)
    if age < lasts + SWAYS:
        return (math.fmod(age, 3.0) - 1.0) * (lasts + SWAYS - age) / 2.0
    return 0.0


def digits(out, value, x, y, z, rects):
    """0x34BC60: a number around a point; nought is there twice."""
    figures, wide = str(value), rects[0][2] - rects[0][0]
    x += (len(figures) - 1) * (wide // 2)
    for figure in reversed(figures if value else '00'):
        out.append(sprite('result', x, y, z, rects[int(figure)],
                          anchor=CENTRE))
        x -= wide if value else 0


class _c_choice_page(_c_rows_page):
    """0x35A100: what to do next. Nothing but an answer closes it."""

    ROWS = CHOICES

    def __init__(self, menu):
        window = _c_window(22, len(CHOICES))
        window.m_kind, window.m_style = BOTH
        super().__init__(menu, window, message=False)

    def back(self):
        return False

    def choose(self, row):
        self.m_menu.m_choice = (AGAIN, SELECT, MENU)[row]
        return True

    def draw_rows(self, out):
        self.m_window.cursor(out, self.m_row)
        for row, label in enumerate(CHOICES):
            self.m_window.text(out, label, row)


class _c_side:
    """What one player reads (0x34E9D0, 0x35F4E0)."""

    def __init__(self, player, lost, wins):
        self.m_x, self.m_lost, self.m_wins = 128 + 256 * player, lost, wins
        self.m_wait, self.m_age = LATER * lost, 0

    def update(self):
        if self.m_wait:
            self.m_wait -= 1
        else:
            self.m_age += 1

    def draw(self, out, counted):
        if self.m_age:
            out.append(sprite(
                'result', self.m_x + 3, 137 + drop(
                    self.m_age, above=not self.m_lost), 50.0,
                SIGNS[self.m_lost], anchor=CENTRE))
        if counted:
            out.append(sprite('result', self.m_x, 234, 52.0, WIN,
                              anchor=CENTRE))
            digits(out, self.m_wins, self.m_x, 208, 50.0, LARGE)


class c_versus_results:
    """`step` until `m_result` is set."""

    def __init__(self, winner=0, wins=(1, 0), draws=0):
        """The wins and draws of these two, this match included."""
        self.m_draws = draws
        self.m_sides = [_c_side(player, player != winner, wins[player])
                        for player in range(2)]
        self.m_age, self.m_choice, self.m_result = 0, None, None
        self.m_sounds, self.m_leaves = [], False
        # One lies over the match, behind all this; the other over all.
        self.m_shade, self.m_fade = c_fade(False), c_fade(False)
        self.m_shade.start(DIMMED, DIMS)
        self.m_manager = _c_manager()

    def step(self, pressed=(), second=()):
        """One frame; returns the sounds. Either player may choose."""
        self.m_sounds = []
        if self.m_age:                      # a fade starts a frame later
            self.m_shade.update()
            self.m_fade.update()
        self.m_age += 1
        for side in self.m_sides:
            side.update()
        if self.m_leaves:
            if not self.m_fade.busy():
                self.m_result = self.m_choice
        elif self.m_age == ASKS:
            self.m_manager.start(_c_choice_page(self), 148.0, 274.0)
        elif self.m_age > ASKS:
            self.m_manager.update(frozenset(pressed) | frozenset(second))
            if not (self.m_manager.busy() or self.m_manager.m_switch):
                self.m_leaves = True
                self.m_fade.start(True, COVERS)
        return tuple(self.m_sounds)

    def fade(self):
        return self.m_fade.m_value

    def shade(self):
        return self.m_shade.m_value

    def draw(self):
        out = []
        self.m_manager.draw(out)
        if self.m_age > COUNTS:
            out.append(sprite('result', 256, 230, 52.0, DRAW, anchor=CENTRE))
            digits(out, self.m_draws, 256, 210, 51.0, SMALL)
            left, top, right, bottom = BOX
            out.append(sprite('result', 256, 220, 50.0, BOX, anchor=5))
            out.append(sprite('result', 255, 220, 50.0, (
                right, top, left, bottom), anchor=4))
        for side in self.m_sides:
            side.draw(out, self.m_age >= COUNTS)
        return out
