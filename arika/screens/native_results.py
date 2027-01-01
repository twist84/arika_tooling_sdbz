"""What follows a match: who won, how often, and where to go from there.

`c_versus_results` is `CAppFightResultVersus` (app 38, 0x40FF50). `step` is
one frame, and `draw` returns sprites and texts as the other menus do, in the
same 512x448 space. The last picture of the match stays behind them.
"""
import math

from arika.screens.native_cards import c_fade
from arika.screens.native_gains import (
    COVERS, DIMMED, DIMS, SKIPS, TEXTURES as GAIN_TEXTURES,
    c_versus_experience, c_versus_power)
from arika.screens.native_options_data import TEXTURES as OPTIONS_TEXTURES
from arika.screens.native_options_menu import (
    CENTRE, _c_manager, _c_window, sprite)
from arika.fight.pause import _c_rows_page

TEXTURES = {'window': OPTIONS_TEXTURES['window'],
            'result': GAIN_TEXTURES['result'],
            'small': GAIN_TEXTURES['small']}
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
BOTH = 32, 88               # the frame of a window that is nobody's
LATER, SHORT, STAYS = 10, 40, 50        # the loser's sign, and all signs
READS, LONGEST = 30, 120                # before the choices, 0x410C50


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
    """What one player reads (0x4101D0): sign, wins, and gains of a card."""

    SIGN, WINS, POWER, LEARNS, DONE = 0, 1, 2, 3, 5

    def __init__(self, player, lost, wins, gains=None):
        self.m_x, self.m_lost, self.m_wins = 128 + 256 * player, lost, wins
        self.m_wait, self.m_age = LATER * lost, 0
        self.m_state, self.m_counted, self.m_card = self.SIGN, False, None
        if gains is not None:
            got, self.m_card = gains.reward, gains.card
            self.m_power = c_versus_power(got.power, got.gained_power, player)
            self.m_learns = c_versus_experience(
                gains.card, got, player, lost)

    def update(self, hurries, age, sounds):
        """0x410970; who has no card always hurries. Is this part over?"""
        if self.m_state == self.SIGN:
            if hurries and age >= SHORT:
                self.m_wait, self.m_age = 0, STAYS
            if self.m_wait:
                self.m_wait -= 1
                return False
            self.m_age += 1
            if self.m_age < STAYS:
                return False
            self.m_state = self.WINS
        if self.m_state == self.WINS:
            self.m_counted = True
            self.m_state = self.DONE if self.m_card is None else self.POWER
        if self.m_state == self.POWER:
            if hurries:
                self.m_power.skip()
            return self.m_power.update()
        if self.m_state == self.LEARNS:
            if hurries:
                self.m_learns.skip()
            over, heard = self.m_learns.update()
            sounds += heard
            return over
        return True

    def draw(self, out):
        if self.m_age:
            out.append(sprite(
                'result', self.m_x + 3, 137 + drop(
                    self.m_age, above=not self.m_lost), 50.0,
                SIGNS[self.m_lost], anchor=CENTRE))
        if self.m_counted and self.m_wins is not None:
            out.append(sprite('result', self.m_x, 234, 52.0, WIN,
                              anchor=CENTRE))
            digits(out, self.m_wins, self.m_x, 208, 50.0, LARGE)
        if self.m_card is not None:
            self.m_power.draw(out)
            self.m_learns.draw(out)


class c_versus_results:
    """`step` until `m_result` is set."""

    SIGNS, POWER, LEARNS, READS, DONE = range(5)

    def __init__(self, winner=0, wins=(1, 0), draws=0, gains=(None, None)):
        """The wins and draws of these two, this match included.

        `gains` has a `c_gains` for each player with a card.
        """
        self.m_draws = draws
        self.m_sides = [_c_side(player, player != winner, wins[player],
                                gains[player]) for player in range(2)]
        self.m_state, self.m_age, self.m_drawn = self.SIGNS, 0, 0
        self.m_choice, self.m_result, self.m_started = None, None, False
        self.m_sounds, self.m_leaves, self.m_asks = [], False, False
        # One lies over the match, behind all this; the other over all.
        self.m_shade, self.m_fade = c_fade(False), c_fade(False)
        self.m_shade.start(DIMMED, DIMS)
        self.m_manager = _c_manager()

    def step(self, pressed=(), second=()):
        """One frame; returns the sounds. Either player may choose."""
        self.m_sounds = []
        if self.m_started:                  # a fade starts a frame later
            self.m_shade.update()
            self.m_fade.update()
        self.m_started = True
        if self.m_leaves:
            if not self.m_fade.busy():
                self.m_result = self.m_choice
        elif self.m_asks:
            self.m_manager.update(frozenset(pressed) | frozenset(second))
            if not (self.m_manager.busy() or self.m_manager.m_switch):
                self.m_leaves = True
                self.m_fade.start(True, COVERS)
        elif self._tell(pressed, second):
            self._told()
        return tuple(self.m_sounds)

    def _told(self):
        self.m_asks = True
        self.m_manager.start(_c_choice_page(self), 148.0, 274.0)

    def _tell(self, *pads):
        """0x410670: all that is read; true when it is over."""
        self.m_age += 1
        hurries = [side.m_card is None or bool(SKIPS.intersection(pad))
                   for side, pad in zip(self.m_sides, pads)]
        over = all([side.update(hurry, self.m_age, self.m_sounds)
                    for side, hurry in zip(self.m_sides, hurries)])
        self.m_drawn += self.m_drawn > 0
        if self.m_state == self.DONE:
            return True
        if self.m_state == self.SIGNS and all(
                side.m_state >= side.POWER for side in self.m_sides):
            self.m_state = self.POWER
            self.m_drawn = max(1, self.m_drawn)
        if self.m_state in (self.POWER, self.LEARNS) and over:
            if self.m_state == self.POWER:
                for side in self.m_sides:
                    side.m_state = side.DONE if side.m_card is None else (
                        side.LEARNS)
            self.m_state += 1
            self.m_age = 0
        elif self.m_state == self.READS and (
                self.m_age >= (READS if all(hurries) else LONGEST)):
            self.m_state = self.DONE
        return False

    def fade(self):
        return self.m_fade.m_value

    def shade(self):
        return self.m_shade.m_value

    def draw(self):
        out = []
        self.m_manager.draw(out)
        if self.m_drawn > 1 and self.m_draws is not None:
            out.append(sprite('result', 256, 230, 52.0, DRAW, anchor=CENTRE))
            digits(out, self.m_draws, 256, 210, 51.0, SMALL)
            left, top, right, bottom = BOX
            out.append(sprite('result', 256, 220, 50.0, BOX, anchor=5))
            out.append(sprite('result', 255, 220, 50.0, (
                right, top, left, bottom), anchor=4))
        for side in self.m_sides:
            side.draw(out)
        return out


class c_duel_results(c_versus_results):
    """After somebody joined a game: nothing is asked, the winner goes on.

    The original has a screen of its own for this (app 30, 0x40AAA0), which
    says the same elsewhere. That is not followed here yet.
    """

    def __init__(self, winner, gains=(None, None)):
        super().__init__(winner, (None, None), None, gains)

    def _told(self):
        self.m_choice, self.m_leaves = AGAIN, True
        self.m_fade.start(True, COVERS)
