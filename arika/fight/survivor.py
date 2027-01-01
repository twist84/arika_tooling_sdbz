"""Z Survivor: nine opponents with one health, and a tenth for the best.

`c_survivor` is the way through it (0x3EC9E0) and what the game keeps in
between (0x5B12D0). After each victory `c_wheel` gives a prize (0x354D10 and
on, app 37), and `c_challenger` announces the last one (app 35).
"""
import copy
import math
import random

from arika.fight.fighter_specials import (
    ALL_OF_IT as GREATEST, SPECIAL, SUPERS as GREAT)
from arika.screens.native_cards import c_fade
from arika.screens.native_gains import (
    COVERS, DIMMED, DIMS, c_gains, c_survivor_results, slide)
from arika.screens.native_options_data import WHITE
from arika.screens.native_options_menu import (
    ASCII_CELL, CENTRE, CLOSING, CONFIRM_SOUND, CURSOR_SOUND, HIDDEN, OPENING,
    TOP_LEFT, _c_window, sprite)
from arika.screens.native_ranking import FRAME, _single
from arika.fight.native_survivor_data import (
    FIGHTERS, HEALTHS, LAST, PIECES, POWERS, RANKS, STAGE, STEPS,
    SUPERS, WHEELS)
from arika.fight.rewards import (
    brought_card, c_record, c_stake, reward_survivor, take_prize)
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
BANNER, STAMP, NEXT_STAMP = (122.0, 158.0), 222.0, 43.0
PLAIN, CHOSEN, GLOW = (tuple(part / 255 for part in color) for color in (
    (99, 0, 121, 255), (178, 46, 188, 255), (255, 248, 118, 255)))
MIDDLE_LEFT, MIDDLE_RIGHT = 4, 5
TICK, STOPS, STAMPED_ON = (7, 0x11), (7, 0x12), (7, 8)
CHALLENGE = ("If you win you'll get double", "the EXP,but if you're defeated",
             "you'll lose it all.Do you still",
             'want to accept the challenge?')
OPENS, ANSWERS, CHALLENGE_MUSIC = 101, 134, 30
MIDDLE_TOP, MIDDLE_BELOW = 2, 7
TEXTURES = {
    'congratulations': ('dis/d03/d03t1001.pix', 0),
    'encounter': ('dis/d01/d01t02.pix', 0),
    'wheel': ('dis/result.pix', 1), 'prizes': ('dis/result.pix', 2),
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

    def __init__(self, number, costume=0, chooser=random, skills=None,
                 card=None):
        self.m_number, self.m_costume, self.m_chooser = (
            number, costume, chooser)
        self.m_opponents = chooser.sample(
            [one for one in FIGHTERS if one != number], OPPONENTS - 1)
        self.m_opponents.append(chooser.choice(
            [one for one in LAST if one != number]))
        self.m_rating, self.m_place, self.m_known = c_no_rating(), 0, ()
        self.m_brings = None            # what the opponent of now knows
        self.m_skills = skills or c_skills()
        self.m_health, self.m_beaten, self.m_accepted = HEALTH, [], False
        # The card learns; without one nothing comes between two matches.
        self.m_card, self.m_record = card, c_record()
        self.m_stake = card and c_stake.of(card)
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
        """0x3EBB30, 0x3E7738: the last one has to be accepted."""
        return self.m_place >= OPPONENTS or (
            self.last() and not self.m_accepted)

    def offers(self):
        """0x22D2D0: only who was of the best rank meets the last one."""
        return self.last() and self.rank(self.m_before) >= BEST

    def stronger(self):
        return self.m_place in STRONG

    def skills(self):
        """Those of the player, and of the opponent of now."""
        if self.m_brings is None:
            self.m_brings = preset(
                self.m_opponents[self.m_place], self.m_place,
                self.stronger(), self.m_chooser, True)
        return [self.m_skills, self.m_brings]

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
        """`gains` has counted it."""

    def gains(self, won):
        """0x3EA0C0: the card learns, and then come the screens."""
        place, got = self.m_place, None
        if self.m_card is not None:
            before = copy.copy(self.m_card)
            got = reward_survivor(
                self.m_card, brought_card(
                    self.m_opponents[place], self.skills()[1]),
                self.m_record, won, self.m_stake, self.last(),
                self.m_chooser)
            before.points, before.rank = got.points, got.rank
            got = c_gains(before, got)
        if won:
            self.m_beaten.append(self.m_opponents[place])
            self.m_place, self.m_brings = place + 1, None
        return c_after_a_match_of_it(self, got, won)

    def prizes(self):
        """0x354E30, 0x22CC10: what the seven balls offer.

        Before a stronger one they are a rank better.
        """
        rank = min(BEST, self.rank() + self.stronger())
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
        if self.m_card is not None:
            take_prize(self.m_card, prize, self.m_stake, self.m_chooser)


class c_wheel:
    """The bonus roulette (app 37, 0x40FB70). A button stops it.

    First its name slides in, and a stamp for each rank follows.
    """

    SLIDE, STAMP, STAMPED, WAIT, TURN, STAND, LEAVES = range(7)

    def __init__(self, run):
        self.m_run, self.m_chosen = run, run.m_chooser.randrange(7)
        self.m_prizes = run.prizes()
        self.m_step = STEPS[max(0, min(len(STEPS), run.m_place) - 1)]
        self.m_state, self.m_age, self.m_stamps = self.SLIDE, 0, 0
        self.m_fade, self.m_result = c_fade(False), None

    def _go(self, state, age=0):
        self.m_state, self.m_age = state, age

    def step(self, pressed=()):
        """0x40FD40; returns the sounds."""
        self.m_fade.update()
        self.m_age += 1
        sounds, age, most = [], self.m_age, self.m_run.rank() + 1
        if self.m_state == self.SLIDE and age >= SLIDES:
            self._go(self.STAMP)
        elif self.m_state == self.STAMP:            # 0x358FE0
            if age // STAMPS > self.m_stamps:
                self.m_stamps += 1
                sounds.append(STAMPED_ON)
            if self.m_stamps >= most:
                self._go(self.STAMPED)
        elif self.m_state == self.STAMPED and age >= SLIDES:
            self._go(self.WAIT)
        elif self.m_state == self.WAIT and age >= WAITS:    # 0x3552C0
            self.m_state = self.TURN
            self._turn(pressed, sounds)
        elif self.m_state == self.TURN:
            self._turn(pressed, sounds)
        elif self.m_state == self.STAND and age > TURNS + STANDS:
            self.m_run.take(self.m_prizes[self.m_chosen])
            self.m_fade.start(True)
            self._go(self.LEAVES, age)
        elif self.m_state == self.LEAVES and not self.m_fade.busy():
            self.m_result = True
        return tuple(sounds)

    def _turn(self, pressed, sounds):
        """0x35535C"""
        if pressed or self.m_age >= TURNS:
            sounds.append(STOPS)
            self._go(self.STAND, TURNS)
        elif self.m_age % self.m_step == 0:
            self.m_chosen = (self.m_chosen + 1) % len(self.m_prizes)
            sounds.append(TICK)

    def fade(self):
        return self.m_fade.m_value

    def _nudge(self):
        """0x355490: the prize that was won trembles."""
        age = self.m_age - TURNS
        return 0.0 if self.m_state != self.STAND or not 0 <= age <= 15 else (
            NUDGES[age & 3] * (4.0 if age <= 4 else 2.0))

    def draw(self):
        """0x355540, then 0x359200"""
        out = []
        if self.m_state >= self.WAIT:
            self._draw_balls(out)
        slides = 0.0 if self.m_state else slide(self.m_age, 10, side=-1)
        out.append(sprite('wheel', BANNER[0] + slides, BANNER[1], 50,
                          (0, 64, 172, 96), anchor=CENTRE))
        for index in range(self.m_stamps):
            out.append(sprite('wheel', STAMP + NEXT_STAMP * index, BANNER[1],
                              50, (214, 150, 256, 191), anchor=CENTRE))
        return out

    def _draw_balls(self, out):
        x, y = MIDDLE
        places = []
        for index in range(len(self.m_prizes)):
            angle = math.pi / 2 + index * math.tau / 7
            places.append((x - WIDE * math.cos(angle),
                           y - WIDE * math.sin(angle)))
        stands = self.m_state in (self.STAND, self.LEAVES)
        lit = self.m_state >= self.TURN and (not stands or self._blinks())
        for index, at in enumerate(places):
            place = index + 1
            out.append(sprite('balls', *at, 53, (
                32 * (place % 4), 32 * (place // 4),
                32 * (place % 4) + 32, 32 * (place // 4) + 32),
                anchor=CENTRE))
        for index, (at, aside) in enumerate(zip(places, ASIDE)):
            chosen = index == self.m_chosen and stands
            self._label(out, at[0] + aside[0], at[1] + aside[1] + (
                self._nudge() if chosen else 0.0), self.m_prizes[index],
                chosen)
        out.append(sprite('wheel', x, y, 52, (0, 106, 150, 256),
                          anchor=CENTRE))
        if lit:
            out.append(sprite('ball light', *places[self.m_chosen], 54,
                              (0, 0, 64, 64), anchor=CENTRE))

    def _blinks(self):
        return self.m_age % 6 < 3

    def _label(self, out, x, y, prize, chosen):
        """0x35EA60, 0x35EBC0, 0x35ECF0"""
        pieces = PIECES[prize]
        at = x - sum(piece[2] for piece in pieces) / 2
        for left, top, wide, tall in pieces:
            out.append(sprite('prizes', at, y, 52, (
                left, top, left + wide, top + tall), anchor=MIDDLE_LEFT))
            at += wide
        bars = [(192, 216, CHOSEN if chosen else PLAIN, 51)]
        if chosen and self._blinks():
            bars.append((216, 256, GLOW, 50))
        for top, bottom, color, depth in bars:
            out.append(sprite('wheel', x, y, depth, (159, top, 256, bottom),
                              color, anchor=MIDDLE_LEFT))
            out.append(sprite('wheel', x, y, depth, (256, top, 159, bottom),
                              color, anchor=MIDDLE_RIGHT))


class c_challenger:
    """The last one is only a shadow until it is taken on (app 35).

    Its banner flies in, shakes and goes up; then a window opens below it
    (0x35A360), in which the shadow, the heading and the words of message
    0x125 appear one after the other.
    """

    def __init__(self, run):
        self.m_number = run.m_opponents[run.m_place]
        self.m_result, self.m_answer = None, None
        self.m_age = self.m_row = 0
        self.m_window = _c_window(size=(0x2F * ASCII_CELL * 0.75, 332.0))
        self.m_window.move(36.0, 80.0)

    def step(self, pressed=()):
        """0x40ED40, 0x35AD20; returns the sounds."""
        self.m_age += 1
        closed = self.m_window.m_phase == HIDDEN
        self.m_window.update()
        if self.m_age == 1:
            return (3, 41), ('music', CHALLENGE_MUSIC)
        if self.m_age == OPENS:
            self.m_window.set_phase(OPENING)
        if self.m_answer is not None:
            if closed:
                self.m_result = self.m_answer
        elif self.m_age > ANSWERS:
            if 'confirm' in pressed:            # no other button answers
                self.m_answer = not self.m_row
                self.m_window.set_phase(CLOSING)
                return (0, CONFIRM_SOUND),
            row = 0 if 'up' in pressed else (
                1 if 'down' in pressed else self.m_row)
            if row != self.m_row:
                self.m_row = row
                return (0, CURSOR_SOUND),
        return ()

    def draw(self):
        """0x35A3D0, 0x35A4A0, 0x35EE50, 0x35A7D0, 0x35A880"""
        out, age = [], self.m_age
        self.m_window.draw(out)
        if self.m_answer is not None and not out:
            return out
        x = 256.0 + 512.0 * max(0.0, 1.0 - age / 5)
        if 7 <= age < 17:
            x += 4 * (age % 3)
        rises = min(1.0, max(0.0, (age - 65) / 15))
        out.append(sprite('encounter', x, 168.0 - 72.0 * rises, 85,
                          (0, 382, 416, 440), anchor=MIDDLE_TOP))
        if self.m_answer is not None:
            return out
        if age > 105:
            out.append(sprite('shadow %d' % self.m_number, 253.0, 408.0, 81,
                              (0, 0, 256, 256), scale=(1.0, 1.25),
                              anchor=MIDDLE_BELOW))
        if age > 109:
            shakes = (0, -8, -4)[(age - 110) % 3] if age < 120 else 0
            # The second part ends 20 pixels before its last letter does.
            for left, source in ((76, (0, 0, 213, 32)),
                                 (289, (0, 32, 152, 64))):
                out.append(sprite('wheel', left, 176.0 + shakes, 85, source,
                                  anchor=TOP_LEFT))
        if age > 131:
            for row, text in enumerate(('Yes', 'No')):
                out.append(('text', 172.0, 355.0 + 23 * row, 0.75, text,
                            WHITE))
                if row == self.m_row:
                    out.append(sprite(
                        'window', 150.0 + self._sways(), 355.0 + 23 * row,
                        86, (16, 48, 31, 64)))
        if age > 130:
            for row, text in enumerate(CHALLENGE):
                out.append(('text', 151.0, 230.0 + 23 * row, 0.75, text,
                            WHITE))
        return out

    def _sways(self):
        out = []
        self.m_window.cursor(out, 0)
        return out[0][2] - self.m_window.m_x


class c_after_a_match_of_it:
    """App 34 (0x40E7A0): what comes over the picture of a match.

    The shadow of the last one asks, then the card shows what it gained, and
    the wheel turns. All of that is for a card; without one the picture only
    gets black.
    """

    def __init__(self, run, gains, won):
        """`gains` is a `c_gains`, or None without a card."""
        self.m_run, self.m_gains, self.m_won = run, gains, won
        self.m_shade, self.m_fade = c_fade(False), c_fade(False)
        self.m_shade.start(DIMMED, DIMS)
        self.m_result, self.m_part = None, None
        if gains is None:
            self.m_fade.start(True, COVERS)
        elif won and run.offers():
            self.m_part = c_challenger(run)
        else:
            self._shows()

    def _shows(self):
        run = self.m_run
        self.m_part = c_survivor_results(
            self.m_gains, run.m_place + (not self.m_won), self.m_won,
            not self.m_won or run.over(), run.m_beaten)

    def step(self, pressed=()):
        """0x40EA00; returns the sounds."""
        self.m_shade.update()
        part = self.m_part
        if part is None:
            self.m_fade.update()
            self.m_result = None if self.m_fade.busy() else True
            return ()
        if isinstance(part, c_challenger):
            sounds = part.step(pressed)
            if part.m_result is not None:
                self.m_run.m_accepted = part.m_result
                self._shows()
            return sounds
        sounds = part.step(pressed)
        if part.m_result is not None:
            if isinstance(part, c_wheel) or part.m_final:
                self.m_result = True
            else:
                self.m_part = c_wheel(self.m_run)
        return sounds

    def fade(self):
        return getattr(self.m_part, 'fade', lambda: self.m_fade.m_value)()

    def shade(self):
        return self.m_shade.m_value

    def draw(self):
        return [] if self.m_part is None else self.m_part.draw()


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
