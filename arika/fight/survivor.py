"""Z Survivor: nine opponents with one health, and a tenth for the best.

`c_survivor` is the way through it (0x3EC9E0) and what the game keeps in
between (0x5B12D0). After each victory `c_wheel` gives a prize (0x354D10 and
on, app 37), and `c_challenger` announces the last one (app 35).
"""
import math
import random

from arika.fight.fighter_specials import (
    ALL_OF_IT as GREATEST, SPECIAL, SUPERS as GREAT)
from arika.screens.native_cards import c_fade
from arika.screens.native_options_data import WHITE
from arika.screens.native_options_menu import (
    ASCII_CELL, CANCEL_SOUND, CENTRE, CONFIRM_SOUND, CURSOR_SOUND, TOP_LEFT,
    _c_manager, _c_page, _c_window, sprite)
from arika.screens.native_ranking import FRAME, _single
from arika.fight.native_survivor_data import (
    FIGHTERS, FROM_CARDS, HEALTHS, LAST, PIECES, POWERS, RANKS, STAGE, STEPS,
    SUPERS, WHEELS)
from arika.fight.skills import c_skills, preset

OPPONENTS = 10
STRONG = 2, 5, 8                        # 0x4B24C0: one in three
HEALTH, MOST_SUPER, MOST_POINTS = 250, 240, 499
FOR_WINNING, FOR_TIME = 15, 50
A_HIT, A_SUPER, A_SPECIAL = -3, 3, 2    # points for each (0x22D450)
GUARDED = 44
BEST = 4                                # the rank that the last one wants
# The wheel: how long it waits, turns at most, and stands.
SLIDES, STAMPS, WAITS, TURNS, STANDS = 30, 15, 60, 1800, 120
NUDGES = 0.0, 1.0, 0.0, -1.0            # 0x4A6730
MIDDLE, WIDE = (256.0, 312.0), 72.0
ASIDE = (0, -24), (96, 0), (96, 0), (96, 10), (-96, 10), (-96, 0), (-96, 0)
BANNER, STAMP, NEXT_STAMP = (122.0, 158.0), 251.0, 43.0
PLAIN, CHOSEN = (0.3882, 0.0, 0.4745, 1.0), (0.698, 0.1804, 0.7373, 1.0)
GLOW = 1.0, 0.9725, 0.4627, 1.0
LIGHT = 1.0, 1.0, 1.0, 0.5              # it is added to the ball there
MIDDLE_LEFT, MIDDLE_RIGHT = 4, 5
TICK, STOPS = (7, 0x11), (7, 0x12)
CHALLENGE = ("If you win you'll get double", "the EXP,but if you're defeated",
             "you'll lose it all.Do you still", 'want to accept the challenge?')
PAD, MIDDLE_BELOW = 276.0, 7
TEXTURES = {
    'congratulations': ('dis/d03/d03t1001.pix', 0),
    'result': ('dis/result.pix', 1), 'prizes': ('dis/result.pix', 2),
    'balls': ('dis/result.pix', 22), 'ball light': ('dis/result.pix', 23),
    **{'shadow %d' % number: ('dis/d01/d01t13%02d.pix' % number, 0)
       for number in LAST}}


class c_no_rating:
    """The computer is as skilled as its place says, however one plays."""

    m_skill = 0

    def begin_match(self, _stronger=False):
        pass

    begin_round = lost_round = step = lambda self: None

    def add(self, _points):
        pass


class c_survivor:
    """The way of one player, who keeps the health that is left."""

    m_wins, m_rated = 1, False
    m_level = 1

    def __init__(self, number, costume=0, chooser=random, skills=None):
        self.m_number, self.m_costume, self.m_chooser = (
            number, costume, chooser)
        self.m_opponents = chooser.sample(
            [one for one in FIGHTERS if one != number], OPPONENTS - 1)
        self.m_opponents.append(chooser.choice(
            [one for one in LAST if one != number]))
        self.m_rating, self.m_place, self.m_known = c_no_rating(), 0, ()
        self.m_skills = skills or c_skills()
        self.m_health, self.m_balls = HEALTH, 0
        self.m_super = self.m_skills.begins()       # 0x22CD80
        self.m_power = self.m_tough = 0.0       # shares more, and less
        self.m_points = self.m_before = 0
        self.m_forces = lambda: None    # a stage of one's own, if any
        self.begin()

    def begin(self):
        """0x22CE60: a match."""
        self.m_before = self.m_points
        self.m_hits = self.m_supers = self.m_specials = 0
        self.m_last = None

    def rank(self, points=None):
        """0x22D500: from 0 to 4."""
        points = self.m_points if points is None else points
        return next(rank for most, rank in RANKS if points < most)

    def last(self):
        return self.m_place == OPPONENTS - 1

    def over(self):
        """0x22D2D0: only who was of the best rank meets the last one."""
        return self.m_place >= OPPONENTS or self.last() and (
            self.rank(self.m_before) < BEST)

    def stronger(self):
        return self.m_place in STRONG

    def skills(self):
        """Those of the player, and of the opponent of now."""
        return [self.m_skills, preset(
            self.m_opponents[self.m_place], self.m_place, self.stronger(),
            self.m_chooser, True)]

    def match(self):
        other = self.m_opponents[self.m_place]
        return dict(
            fighters=[self.m_number, other], stage=self.m_forces() or STAGE,
            costumes=[self.m_costume, 0], run=self)

    def enters(self, fighter):
        """0x1CB260, 0x1CDED0: with what is left, and what was gained."""
        fighter.m_health = self.m_health
        fighter.m_super = min(MOST_SUPER, self.m_super)
        fighter.m_power, fighter.m_tougher = self.m_power, self.m_tough
        self.begin()

    def watch(self, fighter):
        """0x1CCA54, 0x1E2C5C: counts what gives and takes points."""
        state = fighter.m_state
        self.m_hits += sum(news[0] == 'hurt' for news in fighter.m_news) if (
            state != GUARDED) else 0
        if state == SPECIAL and self.m_last != SPECIAL:
            kind = fighter.m_specials.m_moves[fighter.m_specials.m_place][0]
            if kind in GREAT or kind in GREATEST:
                self.m_supers += 1
            else:
                self.m_specials += 1
        self.m_last = state

    def leaves(self, fighter, left, limit):
        """0x22CED0, 0x22D450: after a victory, by the seconds left."""
        self.m_health, self.m_super = fighter.m_health, fighter.m_super
        points = FOR_WINNING + FOR_TIME - (
            0 if left is None else int(limit) - int(left))
        points += A_HIT * self.m_hits + A_SUPER * self.m_supers + (
            A_SPECIAL * self.m_specials)
        self.m_points = max(0, min(MOST_POINTS, self.m_points + points))

    def won(self):
        self.m_place += 1

    def prizes(self):
        """0x354E30, 0x22CC10: what the seven balls offer.

        They were won against a stronger one: then they are a rank better.
        """
        rank = min(BEST, self.rank() + ((self.m_place - 1) in STRONG))
        out = []
        for wheel in WHEELS[rank]:
            chance = self.m_chooser.randrange(100)
            out.append(next(prize for most, prize in wheel if chance < most))
        return out

    def take(self, prize):
        """0x22D1B0"""
        if prize in HEALTHS:
            self.m_health = min(HEALTH, self.m_health + int(
                HEALTH * HEALTHS[prize]))
        elif prize in SUPERS:
            self.m_super = min(MOST_SUPER, self.m_super + SUPERS[prize])
        elif prize in POWERS:
            more, tough = POWERS[prize]
            self.m_power += more
            self.m_tough += tough
        elif prize not in FROM_CARDS:           # dragon balls
            self.m_balls += prize + 1


class c_wheel:
    """The bonus roulette. A button stops it, or it does by itself."""

    SLIDE, STAMP, WAIT, TURN, STAND, DONE = range(6)

    def __init__(self, run):
        self.m_run, self.m_prizes = run, run.prizes()
        self.m_chosen = run.m_chooser.randrange(len(self.m_prizes))
        self.m_step = STEPS[max(0, min(len(STEPS), run.m_place) - 1)]
        self.m_state, self.m_age, self.m_stamps = self.SLIDE, 0, 0
        self.m_over, self.m_free, self.m_sounds = False, False, []

    def _go(self, state):
        self.m_state, self.m_age = state, 0

    def step(self, pressed=()):
        """0x358FE0, 0x3552C0"""
        self.m_sounds = []
        self.m_age += 1
        press = bool(pressed) and self.m_free
        self.m_free = not pressed               # let go of it before
        if self.m_state == self.SLIDE and self.m_age >= SLIDES:
            self._go(self.STAMP)
        elif self.m_state == self.STAMP:
            stamps = min(self.m_run.rank() + 1, self.m_age // STAMPS)
            if stamps > self.m_stamps:
                self.m_stamps = stamps
            elif self.m_age >= STAMPS * (self.m_run.rank() + 1) + SLIDES:
                self._go(self.WAIT)
        elif self.m_state == self.WAIT and self.m_age >= WAITS:
            self._go(self.TURN)
        elif self.m_state == self.TURN:
            if press or self.m_age >= TURNS:
                self.m_sounds.append(STOPS)
                self.m_run.take(self.m_prizes[self.m_chosen])
                self._go(self.STAND)
            elif self.m_age % self.m_step == 0:
                self.m_chosen = (self.m_chosen + 1) % len(self.m_prizes)
                self.m_sounds.append(TICK)
        elif self.m_state == self.STAND and self.m_age >= STANDS:
            self._go(self.DONE)
            self.m_over = True

    def sprites(self):
        return []

    def shade(self):
        fades = 15
        if self.m_state == self.SLIDE:
            return max(0.0, 1 - self.m_age / fades)
        return max(0.0, 1 - (STANDS - self.m_age) / fades) if (
            self.m_state == self.STAND) else float(self.m_over)

    def _nudge(self):
        """0x355490: the prize that was won trembles."""
        age = self.m_age
        return 0.0 if self.m_state != self.STAND or not 0 <= age <= 15 else (
            NUDGES[age & 3] * (4.0 if age <= 4 else 2.0))

    def letters(self):
        """0x359200, 0x355540"""
        slides = 0.0 if self.m_state else -512 * (1 - self.m_age / SLIDES)
        out = [sprite('result', BANNER[0] + slides, BANNER[1], 50,
                      (0, 64, 172, 96), anchor=CENTRE)]
        for index in range(self.m_stamps):
            out.append(sprite('result', STAMP + NEXT_STAMP * index, BANNER[1],
                              50, (214, 150, 256, 191), anchor=CENTRE))
        if self.m_state < self.WAIT:
            return out
        x, y = MIDDLE
        out.append(sprite('result', x, y, 52, (0, 106, 150, 256),
                          anchor=CENTRE))
        for index, prize in enumerate(self.m_prizes):
            angle = math.pi / 2 + index * math.tau / 7
            at = x - WIDE * math.cos(angle), y - WIDE * math.sin(angle)
            place, stops = index + 1, self.m_state == self.STAND
            chosen = index == self.m_chosen and stops
            out.append(sprite('balls', *at, 53, (
                32 * (place % 4), 32 * (place // 4),
                32 * (place % 4) + 32, 32 * (place // 4) + 32),
                anchor=CENTRE))
            if index == self.m_chosen and self.m_state >= self.TURN and (
                    not stops or self.m_age % 6 < 3):
                out.append(sprite('ball light', *at, 54, (0, 0, 64, 64),
                                  LIGHT, anchor=CENTRE))
            self._label(out, at[0] + ASIDE[index][0], at[1] + ASIDE[index][1]
                        + (self._nudge() if chosen else 0.0), prize, chosen)
        return out

    def _label(self, out, x, y, prize, chosen):
        """0x35EA60, 0x35EBC0, 0x35ECF0"""
        bars = [(192, 216, CHOSEN if chosen else PLAIN, 51)]
        if chosen and self.m_age % 6 < 3:
            bars.append((216, 244, GLOW, 50))
        for top, bottom, color, depth in bars:
            out.append(sprite('result', x, y, depth, (159, top, 256, bottom),
                              color, anchor=MIDDLE_LEFT))
            out.append(sprite('result', x, y, depth, (256, top, 159, bottom),
                              color, anchor=MIDDLE_RIGHT))
        pieces = PIECES[prize]
        x -= sum(piece[2] for piece in pieces) / 2
        for left, top, wide, tall in pieces:
            out.append(sprite('prizes', x, y, 55, (
                left, top, left + wide, top + tall), anchor=MIDDLE_LEFT))
            x += wide


class _c_challenge_page(_c_page):
    """0x35A360: is the last one taken on? The words are message 0x125."""

    def __init__(self, menu):
        width = 0x2F * ASCII_CELL * 0.75
        super().__init__(menu, _c_window(size=(width, PAD + 56.0)),
                         message=False)
        self.m_x = 256 - (width + 16) / 2
        self.m_y = 224 - (self.m_window.m_height + 16) / 2

    def enter(self, manager, parent, _x, _y, pad):
        super().enter(manager, parent, self.m_x, self.m_y, pad)

    def run(self, pressed):
        if 'confirm' in pressed or 'cancel' in pressed:
            yes = 'confirm' in pressed and not self.m_row
            self.m_menu.m_answer = yes
            self.sound(CONFIRM_SOUND if yes else CANCEL_SOUND)
            return True
        if 'up' in pressed or 'down' in pressed:
            self.m_row = 1 - self.m_row
            self.sound(CURSOR_SOUND)
        return False

    def draw_rows(self, out):
        """0x35A4A0, 0x35EE50, 0x35A7D0, 0x35A880"""
        x, y = self.m_window.m_x, self.m_window.m_y
        out.append(sprite('shadow %d' % self.m_menu.m_number, x + 217, y + 328,
                          81, (0, 0, 256, 256), scale=(1.0, 1.25),
                          anchor=MIDDLE_BELOW))
        # The beta shows only 152 of the second part, which cuts its end.
        for left, source in ((76, (0, 0, 213, 32)), (289, (0, 32, 172, 64))):
            out.append(sprite('result', left, y + 92, 85, source,
                              anchor=TOP_LEFT))
        top = y + 5 + PAD
        for row, text in enumerate(CHALLENGE):
            out.append(('text', x + 89, top - 139 + 23 * row, 0.75, text,
                        WHITE))
        for row, text in enumerate(('Yes', 'No')):
            out.append(('text', x + 110, top - 14 + 23 * row, 0.75, text,
                        WHITE))
        out.append(sprite('window', x + 92, top - 14 + 23 * self.m_row, 86,
                          (16, 48, 31, 64)))


class c_challenger:
    """The last one is only a shadow until it is taken on (app 35)."""

    def __init__(self, run):
        self.m_number = run.m_opponents[run.m_place]
        self.m_over, self.m_answer, self.m_sounds = False, None, []
        self.m_manager = _c_manager()
        self.m_manager.start(_c_challenge_page(self), 0.0, 0.0)
        self.m_manager.update(())

    def step(self, pressed=()):
        self.m_sounds = []
        self.m_manager.update(frozenset(pressed))
        self.m_over = not (
            self.m_manager.busy() or self.m_manager.m_switch)

    def sprites(self):
        return []

    def shade(self):
        return 0.0

    def letters(self):
        out = []
        self.m_manager.draw(out)
        return out


class c_congratulations:
    """The picture for who has beaten all ten (app 40, 0x3E33F0).

    Start or eight seconds end it.
    """

    COMES, STAYS, LEAVES = range(3)
    SECONDS, FADES = 8.0, 15

    def __init__(self):
        self.m_fade, self.m_phase, self.m_over = c_fade(True), None, False
        self.m_time = 0.0

    def step(self, pressed=()):
        """0x3E3600"""
        if self.m_phase is None:
            self.m_phase = self.COMES
            self.m_fade.start(False, self.FADES)
        else:
            self.m_fade.update()
        self.m_time = _single(self.m_time + FRAME)
        if self.m_phase == self.STAYS:
            if 'start' in pressed:
                self.m_time = self.SECONDS
            if self.m_time >= self.SECONDS:
                self.m_fade.start(True, self.FADES, 0.0)
                self.m_phase = self.LEAVES
        elif not self.m_fade.busy():
            self.m_over = self.m_phase == self.LEAVES
            self.m_phase = self.STAYS

    def shade(self):
        return self.m_fade.m_value

    def sprites(self):
        return []

    def letters(self):
        return [sprite('congratulations', 0.0, 0.0, 0.0, (0, 0, 512, 448))]
