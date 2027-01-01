"""The game for one player: seven opponents, and what follows a match.

`c_run` is who comes when (0x3EC8A0), `c_rating` how well somebody plays, by
which the computer fights (0x1C9790 to 0x1C9C20), `c_continue` the menu after a
defeat (app 27), `c_credits` what rolls after the last victory (0x3E2AF0) and
`c_game_over` the last screen (app 41).
"""
import copy
import random

from arika.fight.fight_screen import MOST_IN_A_ROW, OVER_WORDS, sprite
from arika.fight.rounds import WINS
from arika.fight.skills import c_skills, preset
from arika.screens.native_credits_data import HEADING, ROWS as CREDITS
from arika.screens.native_gains import c_card_results, c_gains
from arika.fight.native_game_data import OPPONENTS, RUNS, STRONGER
from arika.screens.native_options_menu import (
    CONFIRM_SOUND, CURSOR_SOUND, _c_manager, _c_page, _c_window, text_width)
from arika.fight.rewards import c_record, opponent_card, reward

LEVELS = 1, 3, 5, 8                 # easy to very hard (0x4CBA80)
# The least and the most by level; ten are one of skill (0x474D10, 0x474D20).
LEAST = 0, 20, 40, 60, 80, 130, 190, 270
MOST = 140, 170, 190, 210, 230, 250, 270, 290
CONTINUED = 0, -10, -13, -16, -19, -22, -25, -28, -31, -35, -40     # 0x474D30
LOST_ROUND = -10, -20, -15, -30     # 0x4F7D60
WON_MATCH = 15, 10, -10, -20        # 0x4F7D58
TOP, STRONG, EASIER, LONG = 290, 50, 20, 600
RETRY, OTHER, OVER = range(3)
ROWS = 'Retry', 'Character Select', 'Complete'      # 0x4FC224
STAND_FOR, FADES, FLASHES = 120, 15, 3
OVER_FOR, OVER_FADES = 480, 15
# Of the credits: seconds before and after, lines, and the fighters whose names
# are there only when they are free, by the row.
ROLLS_AFTER, STAYS, SPEED, HIGH = 2, 5, 100, 32
BEGINS_AT, BOTTOM, STOPS_AT = 500, 448, 224
SECRET = {13: 29, 15: 11, 24: 28, 27: 30}
CREDITS_FADES, HURRIES = 60, 15
RED, WHITE, BLACK = (1.0, 0.0, 0.0), (1.0, 1.0, 1.0), (0.0, 0.0, 0.0)


class c_rating:
    """How well somebody has played, for the skill of who fights it."""

    def __init__(self, level=LEVELS[1], chooser=random):
        """0x1C9790"""
        index = min(level, len(LEAST)) - 1
        self.m_chooser = chooser
        self.m_least, self.m_most = LEAST[index], MOST[index]
        self.m_base = self.m_now = self.m_least
        self.m_less = self.m_more = self.m_skill = 0
        self.m_frames, self.m_eased = 0, False

    def _within(self, value):
        return max(self.m_least, min(self.m_most, value))

    def begin_match(self, stronger=False):
        """0x1C9830"""
        self.m_more = STRONG if stronger else 0
        self.m_now = self.m_base
        self.m_skill = self.m_now // 10

    def begin_round(self):
        """0x1C9930: the first one after a defeat is easier."""
        self.m_less = EASIER if self.m_eased else 0
        self.m_eased, self.m_frames = False, 0

    def step(self):
        """0x1C9960"""
        self.m_frames += 1
        if self.m_frames > LONG:
            self.m_frames -= LONG
            self.m_now += 1
        self.m_now = self._within(self.m_now)
        self.m_skill = max(self.m_least, min(
            TOP, self.m_more + self.m_now - self.m_less)) // 10

    def add(self, points):
        self.m_now += points

    def lost_round(self):
        """0x1C9B30"""
        self.m_now += self.m_chooser.choice(LOST_ROUND)

    def won(self):
        """0x1C9C20, 0x1C9820"""
        self.m_now += 5 if self.m_chooser.random() >= 0.05 else (
            self.m_chooser.choice(WON_MATCH))
        self.m_base = self.m_now

    def goes_on(self, times):
        """0x1C9B90: easier each time that somebody continues."""
        self.m_base = self.m_now = self._within(
            self.m_base + CONTINUED[min(times, len(CONTINUED) - 1)])
        self.m_eased = True


class c_run:
    """The way of one player through the game."""

    m_wins, m_rated = WINS, True        # rounds; does the computer adapt?

    def __init__(self, number, costume=0, level=LEVELS[1], chooser=random):
        self.m_number, self.m_costume = number, costume
        self.m_chooser, self.m_skills, self.m_brings = chooser, None, {}
        self.m_opponents, self.m_stages = chooser.choice(RUNS[number])
        self.m_strong = [chooser.randrange(100) < chance
                         for chance in STRONGER]
        self.m_rating = c_rating(level, chooser)
        self.m_place = self.m_times = 0
        self.m_row = 0                  # challengers beaten in a row
        self.m_pad = 0                  # whose controller plays it
        self.m_known = ()               # the fighters that are free
        self.m_card, self.m_record = None, c_record()
        self.m_forces = lambda: None    # a stage of one's own, if any

    def stage(self):
        """Of the next match."""
        return self.m_forces() or self.m_stages[self.m_place]

    def last(self):
        """Is this the last opponent (0x3EBAB0)?"""
        return self.m_place == OPPONENTS - 1

    def over(self):
        """0x3EBB30"""
        return self.m_place >= OPPONENTS

    def match(self):
        other = self.m_opponents[self.m_place]
        return dict(
            fighters=[self.m_number, other], stage=self.stage(),
            costumes=[self.m_costume, int(
                other == self.m_number and not self.m_costume)], run=self)

    def stronger(self):
        return self.m_strong[self.m_place]

    def skills(self):
        """Those of the player, and of the opponent of now."""
        if self.m_place not in self.m_brings:
            self.m_brings[self.m_place] = preset(
                self.m_opponents[self.m_place], self.m_place,
                self.stronger(), self.m_chooser)
        return [self.m_skills or c_skills(), self.m_brings[self.m_place]]

    def won(self):
        self.m_rating.won()
        self.m_place += 1

    def beats(self):
        """0x3EB700: a challenger is beaten, and the game goes on."""
        self.m_row = min(MOST_IN_A_ROW, self.m_row + 1)

    def goes_on(self):
        self.m_times += 1
        self.m_row = 0                              # 0x3EC490
        self.m_rating.goes_on(self.m_times)

    def become(self, number, costume=0, skills=None, card=None):
        """Another fighter goes on against the same opponents."""
        self.m_number, self.m_costume = number, costume
        self.m_skills = skills
        if card is not self.m_card:
            self.m_card, self.m_record = card, c_record()

    def gains(self, won):
        """0x3E9B10: the card learns from this match; what the screen shows."""
        before, place = copy.copy(self.m_card), self.m_place
        got = reward(self.m_card, opponent_card(
            self.m_opponents[place], self.skills()[1].m_which, before,
            self.m_chooser), self.m_record, won,
            place if self.stronger() else None, self.m_chooser)
        before.points, before.rank = got.points, got.rank
        return c_card_results(c_gains(before, got), place + won, won,
                              place + won >= OPPONENTS)


class c_duel:
    """A fight against somebody who joined the game of a `c_run`."""

    def __init__(self, run, level=LEVELS[1]):
        self.m_run, self.m_level = run, level
        self.m_match = {}               # who fights, and with which cards

    def goes_on(self, winner):
        """Whose game goes on: that of the first, or a new one (0x3EB550)."""
        match = self.m_match
        if winner == 0:
            self.m_run.beats()
            return self.m_run
        run = c_run(match['fighters'][1], match['costumes'][1], self.m_level,
                    self.m_run.m_chooser)
        run.become(match['fighters'][1], match['costumes'][1],
                   match['skills'][1], match['cards'][1])
        run.m_pad, run.m_row = 1 - self.m_run.m_pad, 1
        run.m_known, run.m_forces = self.m_run.m_known, self.m_run.m_forces
        return run


class _c_continue_page(_c_page):
    """CMenuContinue (0x4F0680)"""

    def __init__(self, menu):
        super().__init__(menu, _c_window(0x18, len(ROWS)), message=False)

    def run(self, pressed):
        if self.m_lock:
            self.m_lock -= 1
            return False
        if 'confirm' in pressed:
            self.sound(CONFIRM_SOUND)
            self.m_menu.m_answer = self.m_row
            return True
        row = (self.m_row + ('down' in pressed) - ('up' in pressed)) % (
            len(ROWS))
        if row != self.m_row:
            self.m_row = row
            self.sound(CURSOR_SOUND)
        return False

    def draw_rows(self, out):
        self.m_window.cursor(out, self.m_row)
        for row, label in enumerate(ROWS):
            self.m_window.text(out, label, row)


class c_continue:
    """What to do after a defeat; `m_result` tells it in the end.

    Who goes on gets up in a white flash: `m_rises` is true in that frame.
    """

    ASKS, FLASH, STANDS, FADE, DONE = range(5)

    def __init__(self):
        self.m_answer = self.m_result = None
        self.m_sounds, self.m_rises = [], False
        self.m_state, self.m_age, self.m_shade = self.ASKS, 0, 0.0
        self.m_white = False
        self.m_manager = _c_manager()
        self.m_manager.start(_c_continue_page(self), 144.0, 192.0)
        self.m_manager.update(())

    def _go(self, state):
        self.m_state, self.m_age = state, 0

    def step(self, pressed=()):
        """One frame of 0x3E5BC0; returns the sounds."""
        self.m_sounds, self.m_rises = [], False
        self.m_age += 1
        if self.m_state == self.ASKS:
            self.m_manager.update(pressed)
            if not self.m_manager.busy():
                self.m_white = self.m_answer != OVER
                self._go(self.FLASH if self.m_white else self.FADE)
        elif self.m_state == self.FLASH:
            self.m_shade = min(1.0, self.m_age / FLASHES)
            if self.m_age > FLASHES:
                self.m_rises = True
                self._go(self.STANDS)
        elif self.m_state == self.STANDS:
            self.m_shade = max(0.0, 1.0 - self.m_age / FADES)
            if self.m_age > STAND_FOR or 'start' in pressed:
                self.m_white = False
                self._go(self.FADE)
        elif self.m_state == self.FADE:
            self.m_shade = min(1.0, self.m_age / FADES)
            if self.m_age > FADES:
                self.m_result = self.m_answer
                self._go(self.DONE)
        return self.m_sounds

    def letters(self):
        out = []
        self.m_manager.draw(out)
        return out


class c_credits:
    """The names of who made the game; Start ends them."""

    def __init__(self, fighters=()):
        self.m_rows = [row for index, row in enumerate(CREDITS)
                       if SECRET.get(index) is None or (
                           SECRET[index] in fighters)]
        self.m_age, self.m_over = 0, False
        self.m_left = self.m_fades = None
        way = BEGINS_AT + HIGH * (len(self.m_rows) - 1) - STOPS_AT
        self.m_lasts = 60 * (ROLLS_AFTER + way / SPEED + STAYS)

    def step(self, pressed=()):
        self.m_age += 1
        if self.m_left is not None:
            self.m_left -= 1
            self.m_over = self.m_left <= 0
        elif 'start' in pressed or self.m_age >= self.m_lasts:
            self.m_left = self.m_fades = (
                HURRIES if 'start' in pressed else CREDITS_FADES)

    def shade(self):
        return 0.0 if self.m_left is None else 1 - self.m_left / self.m_fades

    def sprites(self):
        return []

    def letters(self):
        """0x3E3030: each line, over its shadow."""
        out, rolled = [], SPEED * max(0.0, self.m_age / 60 - ROLLS_AFTER)
        for index, row in enumerate(self.m_rows):
            if row is None:
                continue
            y = BEGINS_AT + HIGH * index - rolled
            y = max(y, STOPS_AT - HIGH * (len(self.m_rows) - 1 - index)) if (
                index >= len(self.m_rows) - 2) else y
            seen = min(1.0, y / HIGH, 2 - (y - BOTTOM + 2 * HIGH) / HIGH)
            if seen <= 0:
                continue
            kind, size, text = row
            wide = text_width(text, 1.0)
            x = {1.0: BOTTOM + 64 - wide - 50, 0.8: 50}.get(
                size, 256 - size * wide / 2)
            for aside, color in (2, BLACK), (0, RED if (
                    kind == HEADING) else WHITE):
                out.append(('text', x + aside, y + aside, size, text,
                            (*color, seen * (1 - self.shade()))))
        return out


class c_game_over:
    """Red letters on black, until Start or eight seconds end them."""

    def __init__(self):
        self.m_age, self.m_left, self.m_over = 0, None, False

    def step(self, pressed=()):
        self.m_age += 1
        if self.m_left is not None:
            self.m_left -= 1
            self.m_over = self.m_left <= 0
        elif self.m_age >= 10 and ('start' in pressed or (
                self.m_age >= 10 + OVER_FOR)):
            self.m_left = OVER_FADES

    def letters(self):
        return []

    def shade(self):
        return 0.0 if self.m_left is None else 1 - self.m_left / OVER_FADES

    def sprites(self):
        seen = min(1.0, self.m_age / 10)
        return [sprite(OVER_WORDS, 87, 184, 51, 1, 1, (0, 0, 337, 62),
                       (1.0, 1.0, 1.0, seen))]
