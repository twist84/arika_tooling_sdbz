"""What a card gained, after a match of the original game.

`c_card_results` is `CAppFightResult1P` (app 29, 0x40A160): battle points,
experience and Dragon Balls count up one after the other. `step` is one frame
and `draw` returns sprites and texts as the other menus do. `NOTHING` came of
a match without a card: the screen ends at once.
"""
import copy
from dataclasses import dataclass, field
import math
import random

from arika.formats import builds
from arika.screens.native_card_data import YOUNG_LEVEL
from arika.screens.native_cards import c_card, c_fade
from arika.screens.native_options_menu import (
    CENTRE, _follow, sprite, text_width)
from arika.fight.rewards import _places, _single, c_reward, reward_both

TEXTURES = {'result': ('dis/d01/d01t05.pix', 0),
            'small': ('dis/result.pix', 0),
            'ball_icons': ('dis/result.pix', 22),
            **{'face %d' % index: ('dis/result.pix', index)
               for index in range(3, 22)}}
DIMS, COVERS, DIMMED = 30, 15, 0.5      # 0x40BB00, 0x4104E0
SCALE = 0.75
GREEN, RED = (0.0, 0.9, 0.0, 1.0), (0.9, 0.0, 0.0, 1.0)
SKIPS = {'confirm', 'cancel', 'start'}
# Pictures of `result`: the heading, digits, signs, and the bar.
RESULT, STAGE, FINAL = (0, 355, 162, 395), (0, 395, 140, 435), (
    0, 435, 128, 474)
STAGES = ((0, 273, 33, 314), (33, 273, 59, 314), (59, 273, 93, 314),
          (93, 273, 127, 314), (127, 273, 161, 314), (0, 314, 33, 355),
          (33, 314, 66, 355), (66, 314, 98, 355), (98, 314, 131, 355),
          (131, 314, 163, 355))
DIGITS = tuple((left, 333, right, 351) for left, right in (
    (285, 300), (300, 311), (311, 326), (326, 341), (341, 358), (358, 373),
    (373, 388), (388, 404), (404, 420), (420, 435)))
COMMA, PLUS, MINUS, LINE = (443, 311, 453, 333), (252, 333, 269, 351), (
    269, 333, 285, 351), (0, 509, 445, 512)
LEFT, RIGHT, MIDDLE, FILL = (340, 351, 347, 391), (355, 351, 362, 391), (
    347, 351, 352, 391), (362, 358, 367, 384)
RANKS = tuple(tuple(part / 255 for part in color) for color in (
    (0, 0, 0, 0), (250, 206, 49, 255), (128, 217, 30, 255),
    (30, 204, 217, 255), (30, 153, 217, 255), (166, 102, 244, 255),
    (244, 102, 185, 255), (0, 0, 0, 255), (0, 0, 0, 0)))
BALL_PICTURES = tuple((x, y, x + 32, y + 32) for x, y in (
    (32, 0), (64, 0), (96, 0), (0, 32), (32, 32), (64, 32), (96, 32)))
WIDE, BALL_WIDE, BALL_HIGH = 40.0, 38.0, 372
LEAPS = 512.0                               # from beside the screen
TICK, RISES = (7, 29), (7, 31)              # for the first player
MUSIC = 'music'                             # a sound that is one, or none
BALL_MUSIC, MUTE = (MUSIC, 36), (MUSIC, None)
POWER_TEXTS = 'B.P.', 'Rising B.P.', 'B.P. Bonus'
UP, DOWN, MORE = ('B.P. upgrade!',), ('B.P. down!',), (
    'Bonus Point!', 'Additional B.P. upgrade!')
LEARNED = (None, ('EXP up!', 'Basic Award'), ('EXP up!', 'Victory Bonus'),
           ('EXP up!', 'Technical Bonus'),
           ('Bonus Point!', 'Additional EXP Bonus!'))
REASONS = 'Standard Acquisiton', 'Victory Bonus', 'Technical Bonus'
LEFTS, SMALL_COMMA = (13, 279), (108, 0, 117, 16)       # 0x410330
BALL_TEXTS = (('Got a Dragon Ball!',), *(
    ('Bonus Point!', 'They were carrying %s Dragon Ball!' % many)
    for many in ('an additional', 'two additional', 'three additional')))


# Z Survivor: the face of each fighter (0x4A6670) and of somebody unknown,
# where the first one is and how far apart they are, and what is said by the
# place that was reached (0x4FA1C8, message 189).
FACE_OF = {1: 3, 2: 4, 3: 5, 4: 6, 5: 7, 9: 8, 10: 9, 11: 10, 12: 11,
           **{number: number - 10 for number in range(22, 31)}}
UNKNOWN, FACES_HIGH, FACES_COME = 21, 328.0, 45
FACE_ROWS = {9: (12.0, 54.0), 10: (4.0, 48.0)}
REACHED = ((3, 'Keep it up!'), (6, "Let's keep at it!"), (8, 'Almost there!'),
           (9, "You've defeated all the challengers!"),
           (10, 'Got double B.P. and EXP!'))
LOST_ALL = "You've lost everything you gained\u2026"


@dataclass
class c_gains:
    """What the screen shows: a card as it was, and what was added."""

    card: c_card                # before the match, or None without one
    reward: c_reward = field(default_factory=c_reward)


def gains_of_two(cards, records, winner, chooser=random):
    """0x3E9B10 after Versus: both cards learn; a `c_gains` or None each."""
    before = [copy.copy(card) for card in cards]
    out = [None, None]
    for player, got in enumerate(reward_both(
            cards, records, winner, chooser)):
        if got is not None:
            card = before[player]
            card.points, card.rank = got.points, got.rank
            out[player] = c_gains(card, got)
    return out


def slide(age, starts, lasts=5.0, side=1):
    """0x34B960: from the right side, or the left, and with a shake."""
    ends = starts + lasts
    x = _follow((side * LEAPS, 0.0), (starts, ends), age)
    return x + math.fmod(age, 3.0) - 1.0 if ends <= age < ends + 5 else x


def counted(amount, age, lasts):
    """0x34B7A0: a part of an amount, away from nought."""
    if age >= lasts:
        return amount
    part = _single(amount * _single(age / lasts))
    return math.ceil(part) if part > 0 else math.floor(part)


def message(out, lines, x=256.0, y=288.0):
    """0x34BE10"""
    for line in builds.message(lines):
        out.append(('text', x - text_width(line, SCALE) / 2, y, SCALE, line,
                    (1.0,) * 4))
        y += 24.0


def label(out, line, x, y):
    out.append(('text', x, y, SCALE, builds.line(line), (1.0,) * 4))


def _digit(out, rect, x, y, color=(1.0,) * 4, small=1.0):
    out.append(sprite('result', x, y, 50.0, rect, color, (small, small)))


def number(out, value, x, y, color=(1.0,) * 4):
    """0x34D370: ends at `x`; returns where the next one would."""
    for place, figure in enumerate(reversed(str(value))):
        if place and place % 3 == 0:
            x -= 10
            _digit(out, COMMA, x, y, color, 0.9)
            x += 2
        x -= 18
        _digit(out, DIGITS[int(figure)], x + 3 * (figure == '1'), y, color)
    return x


def signed_number(out, value, x, y):
    """0x34D050"""
    if not value:
        _digit(out, DIGITS[0], x - 18, y)
        return
    color = GREEN if value > 0 else RED
    x = number(out, abs(value), x, y, color)
    _digit(out, PLUS if value > 0 else MINUS, x - 18, y, color)


HIDDEN, COMES, GAINS, SWAPS, ADDS, DONE = range(6)


class c_power:
    """0x34C9D0: the battle points and what was won or lost."""

    def __init__(self, power, gained, more, y=133):
        self.m_shown = self.m_power = power
        self.m_gained, self.m_more, self.m_y = gained, more, y
        self.m_state, self.m_age, self.m_x = HIDDEN, 0, [-LEAPS] * 3
        self.m_lines, self.m_rising, self.m_bonus = [0.0, 0.0], False, False

    def come(self):
        self.m_state, self.m_age, self.m_rising = COMES, 0, True

    def count(self):
        self.m_state, self.m_age = GAINS, 0

    def done(self):
        return self.m_state == DONE

    def _counts(self, amount):
        """0x34B660"""
        if not amount:
            return self.m_age >= 20
        self.m_shown = max(0, self.m_power + counted(
            amount, self.m_age, 60))
        if self.m_age <= 60:
            return False
        self.m_shown = self.m_power = max(0, self.m_power + amount)
        return True

    def update(self):
        """0x34CBA0"""
        if self.m_state in (HIDDEN, DONE):
            return
        self.m_age += 1
        age = self.m_age
        if self.m_state == COMES:
            self.m_x[:2] = slide(age, 60), slide(age, 70)
            self.m_lines = [_follow((0.0, 1.0), (95, 100), age)] * 2
            if age > 105:
                self.m_x[:2] = 0.0, 0.0
                self.m_state, self.m_age = DONE, 0
        elif self.m_state == GAINS and self._counts(self.m_gained):
            self.m_bonus = self.m_more > 0
            self.m_state, self.m_age = SWAPS if self.m_bonus else DONE, 0
        elif self.m_state == SWAPS:
            self.m_x[1] = _follow((0.0, -LEAPS), (10, 15), age)
            self.m_x[2] = slide(age, 10)
            if age >= 20:
                self._swapped()
                self.m_age = 0
        elif self.m_state == ADDS and self._counts(self.m_more):
            self.m_state, self.m_age = DONE, 0

    def _swapped(self):
        self.m_state, self.m_x[2], self.m_rising = ADDS, 0.0, False

    def skip(self):
        """0x34CE20"""
        if self.m_state == COMES:
            self.m_age = 105
        elif self.m_state in (GAINS, SWAPS, ADDS):
            if self.m_state != GAINS:
                self._swapped()
            self.m_age = 3000

    def draw(self, out):
        """0x34CEB0"""
        if self.m_state == HIDDEN:
            return
        for row, shown in enumerate((True, self.m_rising, self.m_bonus)):
            if not shown:
                continue
            x, y = self.m_x[row] + 96, self.m_y + 25 * (row > 0)
            label(out, POWER_TEXTS[row], x, y)
            if row:
                signed_number(out, (self.m_gained, self.m_more)[row - 1],
                              x + 320, y)
            else:
                number(out, self.m_shown, x + 320, y)
        if self.m_state == GAINS and self.m_gained:
            message(out, UP if self.m_gained > 0 else DOWN)
        elif self.m_state == ADDS:
            message(out, MORE)
        for y, wide in zip((52, 136), self.m_lines):
            out.append(sprite('result', 256.0, self.m_y + y, 50.0, LINE,
                              scale=(wide, 1.0), anchor=CENTRE))


def full_at(card):
    """0x34C900: the rank at which nothing more is learned."""
    return max(1, 0 if card.level >= YOUNG_LEVEL else _places(card))


def full(card):
    return card.rank >= full_at(card)


def settle(card):
    """0x34C750: the points of a card turn into ranks."""
    while card.points >= card.needed():
        points = card.points - card.needed()
        card.rank += 1
        if card.rank > full_at(card):
            card.rank, card.points = full_at(card), 0
            return
        card.points = points


def gauge(out, card, x, y):
    """0x34C200: the bar of a card, over that of the rank before."""
    card = copy.copy(card)
    settle(card)
    out.append(sprite('result', x, y, 50.0, LEFT))
    out.append(sprite('result', x + 207, y, 50.0, RIGHT))
    out.append(sprite('result', x + 7, y, 50.0, MIDDLE, scale=(WIDE, 1.0)))
    if not full(card):
        part = max(0.0, min(1.0, card.points / card.needed()))
        out.append(sprite('result', x + 7, y + 7, 52.0, FILL, RANKS[
            min(8, card.rank + 1)], (WIDE * part, 1.0)))
    out.append(sprite('result', x + 7, y + 7, 51.0, FILL, RANKS[
        min(8, card.rank)], (WIDE, 1.0)))


class c_experience:
    """0x34DAB0: a bar that fills for one reason after the other."""

    def __init__(self, card, reward, x=150, y=217, wait=0, player=0):
        self.m_tick, self.m_rises = [
            (bank, number + player) for bank, number in (TICK, RISES)]
        self.m_x, self.m_y, self.m_wait, self.m_seen = x, y, wait, False
        self.m_state, self.m_part, self.m_age, self.m_quiet = 0, 0, 0, 0
        self.m_card = card and copy.copy(card)
        self.m_amounts = [reward.fought, reward.in_a_row, reward.special,
                          reward.prize_points]
        if card is not None:
            settle(self.m_card)
            self.m_from = self.m_last = self.m_card.points
            self.m_rank = self.m_card.rank

    def come(self):
        self.m_state, self.m_part, self.m_age = 1, 0, 0

    def count(self):
        self.m_state, self.m_part, self.m_age = 2, 0, 0

    def done(self):
        return self.m_state == 3

    def skip(self):
        """0x34E470"""
        if self.m_state == 2 and 1 <= self.m_part <= 4:
            self.m_age = 30

    def update(self):
        """0x34DF90; returns the sounds."""
        if self.m_card is None or self.m_state in (0, 3):
            return []
        if self.m_quiet > 0:
            self.m_quiet -= 1
        self.m_age += 1
        sounds = []
        if self._comes() if self.m_state == 1 else self._counts(sounds):
            self.m_state, self.m_part, self.m_age = 3, 0, 0
        return sounds

    def _comes(self):
        """0x34E0B0"""
        if self.m_part == 0:
            if self.m_age >= self.m_wait:
                self.m_age, self.m_part = 0, 1
            return False
        self.m_part, self.m_seen = 2, True
        return self.m_age >= 20

    def _begins(self, part):
        """What is still to learn of an amount (0x34C4D0)."""
        self.m_part, before = part, self.m_card.points
        if full(self.m_card):
            self.m_amounts[part - 1] -= before

    def _counts(self, sounds):
        """0x34E150"""
        if self.m_part == 0:
            if self.m_age >= 10 + self.m_wait:
                self.m_age = 0
                only = self.m_amounts[3] > 0 and max(
                    self.m_amounts[:3]) <= 0
                self._begins(4 if only else 1)
                self.m_from = self.m_card.points
        elif self.m_part <= 4:
            self._adds(self.m_amounts[self.m_part - 1], sounds)
        elif self.m_part == 8:
            return True
        else:
            self.m_age, self.m_part = 0, 7 if self.m_part == 5 else 8
        return False

    def _adds(self, amount, sounds):
        card = copy.copy(self.m_card)               # 0x34E730
        self.m_card.points = card.points = self.m_from + counted(
            amount, self.m_age, 30)
        settle(card)
        if full(card):
            card.points = 0
        if self.m_quiet <= 0 and self.m_last < card.points:
            sounds.append(self.m_tick)
            self.m_quiet = 3
        if self.m_rank < card.rank:
            sounds.append(self.m_rises)
        self.m_last, self.m_rank = card.points, card.rank
        if self.m_age < 30:
            return
        self.m_age, self.m_card.points = 0, self.m_from + amount
        settle(self.m_card)
        self.m_from = self.m_card.points
        if self.m_part == 4 or full(self.m_card) or (
                self.m_part == 3 and self.m_amounts[3] <= 0):
            self.m_part = 5
        else:
            self._begins(self.m_part + 1)

    def draw(self, out):
        """0x34E4D0"""
        if self.m_card is None or not self.m_seen:
            return
        gauge(out, self.m_card, self.m_x, self.m_y)
        if self.m_state == 2 and 1 <= self.m_part <= 4:
            message(out, LEARNED[self.m_part])
        label(out, 'EXP Gauge', self.m_x - 24, self.m_y - 24)


def told_to(out, lines, player):
    """0x34BEC0: on the side of one of two players."""
    for row, line in enumerate(lines):
        label(out, line, LEFTS[player], 381.0 + 18.0 * row)


class c_duel_experience(c_experience):
    """What one of two players in the original game learned (0x34E650)."""

    def __init__(self, card, reward, player):
        super().__init__(card, reward, LEFTS[player], 300, 0, player)
        self.m_player = player

    def draw(self, out):
        if self.m_card is None or not self.m_seen:
            return
        gauge(out, self.m_card, self.m_x, self.m_y)
        if self.m_state == 2 and 1 <= self.m_part <= 4:
            told_to(out, LEARNED[self.m_part], self.m_player)
        label(out, 'EXP Gauge', self.m_x, self.m_y - 24)


class c_versus_experience(c_experience):
    """0x38B920: the same for each of two players, without the slide."""

    def __init__(self, card, reward, player, lost):
        super().__init__(card, reward, LEFTS[player], 314, 25 * lost, player)
        self.m_part = -1

    def update(self):
        """0x38BE20; returns whether it is over, and the sounds."""
        sounds = []
        if self.m_card is None or self.m_part == 8:
            return True, sounds
        if self.m_wait > 0:
            self.m_wait -= 1
            return False, sounds
        self.m_part = max(0, self.m_part)
        if self.m_quiet > 0:
            self.m_quiet -= 1
        self.m_age += 1
        if self.m_part == 0:
            if self.m_age >= 10:
                self.m_age = 0
                self._begins(1)
        elif self.m_part <= 4:
            self._adds(self.m_amounts[self.m_part - 1], sounds)
        else:
            self.m_age, self.m_part = 0, 7 if self.m_part == 5 else 8
        return self.m_part == 8, sounds

    def skip(self):
        """0x38C2C0"""
        if 1 <= self.m_part <= 4:
            self.m_age = 30

    def draw(self, out):
        """0x38C320"""
        if self.m_card is None or self.m_part < 0:
            return
        gauge(out, self.m_card, self.m_x, self.m_y)
        if 1 <= self.m_part <= 3:
            label(out, REASONS[self.m_part - 1], self.m_x, self.m_y + 43)


def small_number(out, value, x, y, color=(1.0,) * 4, drops=0):
    """0x38B790, 0x38B490: with the small digits; `drops` is for commas."""
    for place, figure in enumerate(reversed(str(value))):
        if place and place % 3 == 0:
            x -= 7
            _small(out, SMALL_COMMA, x, y + drops, color)
            x -= 8
        else:
            x -= 11
        left = 18 + 9 * int(figure)
        _small(out, (left, 0, left + 9, 16), x, y, color)
    return x


def _small(out, rect, x, y, color=(1.0,) * 4):
    out.append(sprite('small', x, y, 50.0, rect, color))


class c_versus_power:
    """0x38AD40: the battle points of one of two players."""

    SLIDES, COUNTS, ALL = (0, 15, 30), 45, 105          # 0x4E2590
    WAITS, SLIDE_IN, COUNT, ADD, OVER = 0, 1, 2, 49, 50

    def __init__(self, power, gained, player, y=238):
        self.m_shown = self.m_power = power
        self.m_gained, self.m_player, self.m_y = gained, player, y
        self.m_state, self.m_age, self.m_skips = self.WAITS, 0, False
        self.m_x, self.m_lines = [0.0] * 3, [0.0] * 3

    def skip(self):
        """0x38B360"""
        self.m_skips = True

    def update(self):
        """0x38B0B0; returns whether it is over."""
        if self.m_state == self.OVER:
            return True
        self.m_state = max(self.SLIDE_IN, self.m_state)
        if self.m_skips:
            self.m_state, self.m_age = self.ADD, self.ALL
        self.m_age += 1
        age, side = self.m_age, 1 if self.m_player else -1
        self.m_x = [slide(age, starts, side=side) for starts in self.SLIDES]
        self.m_lines = [_follow((0.0, 2.0), (starts, starts + 5), age)
                        for starts in self.SLIDES]
        if self.m_state == self.SLIDE_IN:
            if self.m_gained:
                self.m_state = self.COUNT
            elif age >= 55:
                self.m_state = self.OVER
        elif self.m_state == self.COUNT and age >= self.COUNTS:
            self.m_shown = max(0, self.m_power + counted(
                self.m_gained, age - self.COUNTS, 60))
            if age >= self.ALL:
                self.m_state = self.ADD
        if self.m_state == self.ADD:
            self.m_shown = self.m_power = max(
                0, self.m_power + self.m_gained)
            self.m_state = self.OVER
            return True
        return False

    def draw(self, out):
        """0x38B370"""
        if self.m_state == self.WAITS:
            return
        left, y = 264 * self.m_player, self.m_y
        _small(out, (65, 17, 102, 31), self.m_x[1] + 29 + left, y + 25)
        small_number(out, self.m_shown, self.m_x[1] + 227 + left, y + 21,
                     drops=1)
        self._line(out, 1, left, y + 41)
        x, y = self.m_x[2] + 227 + left, y + 47
        if self.m_gained:
            color = GREEN if self.m_gained > 0 else RED
            x = small_number(out, str(abs(self.m_gained))[-6:], x, y, color)
            _small(out, (0, 0, 9, 16) if self.m_gained > 0 else (
                9, 0, 18, 16), x - 11, y, color)
        else:
            small_number(out, 0, x, y)
        self._line(out, 2, left, y + 20)

    def _line(self, out, which, left, y):
        out.append(sprite('small', 123.0 + left, y, 50.0, (0, 37, 105, 39),
                          scale=(self.m_lines[which], 1.0), anchor=CENTRE))


class c_duel_power(c_power):
    """0x34EC60: those of one of two players in the original game."""

    HIDDEN, WAITS, SLIDES, HOLDS, COUNTS, RESTS, DONE = range(7)
    STARTS, HERE, RESTS_FOR = (0, 15), 20, 10           # 0x4FA120, 0x4E179C

    def __init__(self, power, gained, player, y=194):
        super().__init__(power, gained, 0, y)
        self.m_player, self.m_line, self.m_x = player, 0.0, [LEAPS] * 2

    def come(self):
        self.m_state, self.m_age = self.WAITS, 0

    def count(self):
        self.m_state, self.m_age = self.HOLDS, 0

    def done(self):
        return self.m_state == self.DONE

    def skip(self):
        """0x34F130"""
        if self.m_state in (self.WAITS, self.SLIDES):
            self.m_state, self.m_age = self.SLIDES, self.HERE
        elif self.m_state in (self.HOLDS, self.COUNTS):
            self.m_state, self.m_age = self.COUNTS, 3000

    def update(self):
        """0x34EF30"""
        if self.m_state in (self.HIDDEN, self.DONE):
            return
        self.m_age += 1
        if self.m_state in (self.WAITS, self.HOLDS):
            self.m_state, self.m_age = self.m_state + 1, 0
        elif self.m_state == self.SLIDES:
            self.m_x = [slide(self.m_age, start, side=1 if (
                self.m_player) else -1) for start in self.STARTS]
            self.m_line = _follow((0.0, 2.0), (15, 20), self.m_age)
            if self.m_age >= self.HERE:
                self.m_state = self.DONE
        elif self.m_state == self.COUNTS:
            if self._counts(self.m_gained):
                self.m_state = self.RESTS
        elif self.m_age >= self.RESTS_FOR:
            self.m_state = self.DONE

    def draw(self, out):
        """0x34F1B0"""
        if self.m_state == self.HIDDEN:
            return
        left, y = 264 * self.m_player, self.m_y
        _small(out, (65, 17, 102, 31), self.m_x[0] + 20 + left, y + 25)
        small_number(out, self.m_shown, self.m_x[0] + 227 + left, y + 21,
                     drops=1)
        x, y = self.m_x[1] + 227 + left, y + 47
        if self.m_gained:
            color = GREEN if self.m_gained > 0 else RED
            x = small_number(out, str(abs(self.m_gained))[-6:], x, y, color)
            _small(out, (0, 0, 9, 16) if self.m_gained > 0 else (
                9, 0, 18, 16), x - 11, y, color)
        else:
            small_number(out, 0, x, y)
        out.append(sprite('small', 123.0 + left, self.m_y + 71, 50.0,
                          (0, 37, 105, 39), scale=(self.m_line, 1.0),
                          anchor=CENTRE))
        if self.m_state == self.COUNTS and self.m_gained:
            told_to(out, UP if self.m_gained > 0 else DOWN, self.m_player)


class c_balls:
    """0x3592D0: the Dragon Balls won, then those of the bonus."""

    def __init__(self, won, prize, y=BALL_HIGH):
        self.m_balls, self.m_prize = won & ~prize, prize
        self.m_y, self.m_state, self.m_age, self.m_text = y, 0, 0, 0
        self.m_comes = 0                # into the ring around the clock

    def update(self):
        """0x3593F0; returns whether it is over, and the sounds."""
        self.m_comes = 0
        if self.m_state == 7 or not self.m_balls:
            return True, []
        self.m_age += 1
        self.m_state = self.m_state or 1
        if self.m_state in (1, 4):
            self.m_state += 1
            sounds = [BALL_MUSIC]
        else:
            sounds = []
        if self.m_state in (2, 5):
            if self.m_age >= 30:
                self.m_age, self.m_comes = 0, self.m_balls      # 0x359710
                self.m_state = 6 if self.m_state == 5 or (
                    not self.m_prize) else 3
        elif self.m_state == 3:
            if self.m_age >= 140:
                self.m_age, self.m_state = 0, 4
                self.m_balls = self.m_prize
                self.m_text = bin(self.m_prize).count('1')
                sounds.append(MUTE)
        elif self.m_age >= 60:
            self.m_state = 7
            return True, sounds
        return False, sounds

    def draw(self, out):
        """0x359620"""
        if not self.m_state:
            return
        balls = [ball for ball in range(7) if self.m_balls >> ball & 1]
        x = 256.0 - BALL_WIDE * (len(balls) - 1) / 2
        for ball in balls:
            out.append(sprite('ball_icons', x, self.m_y, 50.0,
                              BALL_PICTURES[ball], anchor=CENTRE))
            x += BALL_WIDE
        message(out, BALL_TEXTS[self.m_text])


class c_no_faces:
    def draw(self, _out):
        """Only Z Survivor has them."""


class c_card_results:
    """`step` until `m_result` is set."""

    HEADING = 89.0
    m_faces = c_no_faces()

    def __init__(self, gains, stage=1, won=True, last=False):
        """`gains` is None without a card; `last` was the last opponent."""
        gains = gains or c_gains(None)
        got, card = gains.reward, gains.card
        self.m_card, self.m_stage = card, stage
        self.m_won, self.m_final = won, last or not won
        self.m_power = c_power(got.power, got.gained_power - got.prize_power,
                               got.prize_power)
        self.m_experience = c_experience(card, got)
        self.m_balls = c_balls(got.balls, got.prize_balls)
        self.m_state, self.m_age, self.m_result = 0, 0, None
        self.m_leaves, self.m_started = False, False
        self.m_fade, self.m_shade = c_fade(False), c_fade(False)
        self.m_shade.start(DIMMED, DIMS)            # app 28

    def step(self, pressed=()):
        """One frame (0x40A5D0); returns the sounds."""
        if self.m_started:
            self.m_fade.update()
            self.m_shade.update()
        self.m_started = True
        self.m_age += 1
        if self.m_leaves:
            if not self.m_fade.busy():
                self._end()
            return ()
        sounds = self._update(bool(SKIPS.intersection(pressed)))
        if self.m_state == 9:
            self._leave()
        return tuple(sounds)

    def comes(self):
        """The Dragon Balls that come into the ring in this frame."""
        return self.m_balls.m_comes if self.m_state == 6 else 0

    def _end(self):
        self.m_result = True

    def _leave(self):
        if self.m_won:
            self.m_leaves = True
            self.m_fade.start(True, COVERS)
        else:
            self.m_result = True            # the next screen covers it

    def _update(self, pressed):
        """0x40A6D0"""
        if self.m_card is None:
            self.m_state = 9
            return []
        self.m_power.update()
        sounds = self.m_experience.update()
        if self.m_state == 0:
            self.m_power.come()
            self.m_state = 1
        if self.m_state in (1, 2, 3, 4):
            part = self.m_power if self.m_state in (1, 3) else (
                self.m_experience)
            if pressed:
                part.skip()
            if part.done():
                self.m_state += 1
                if self.m_state == 2:
                    self.m_experience.come()
                elif self.m_state == 3:
                    self.m_power.count()
                elif self.m_state == 4:
                    self.m_experience.count()
                else:
                    self.m_age = 0
                    self.m_state = 5 if self.m_balls.m_balls else 7
        elif self.m_state == 5:
            if self.m_age >= (30 if pressed else 60):
                self.m_state = 6
        elif self.m_state == 6:
            over, more = self.m_balls.update()
            sounds += more
            if over:
                self.m_state, self.m_age = 7, 0
        elif self.m_state == 7:
            if self.m_age >= (30 if pressed else 180):
                self.m_state, self.m_age = 8, 0
        else:
            self.m_state = 9
        return sounds

    def _heading(self, out, y):
        """0x34D760, and the same in app 29."""
        if self.m_final:
            out.append(sprite('result', 106.0, y - 3, 50.0, FINAL))
            out.append(sprite('result', 243.0, y - 4, 50.0, RESULT))
            return
        out.append(sprite('result', 78.0, y, 50.0, STAGE))
        out.append(sprite('result', 264.0, y, 50.0, RESULT))
        out.append(sprite('result', 222.0 + 3 * (self.m_stage == 1), y - 2,
                          50.0, STAGES[self.m_stage % len(STAGES)]))

    def fade(self):
        return self.m_fade.m_value

    def shade(self):
        return self.m_shade.m_value

    def draw(self):
        """0x40A990"""
        out = []
        if self.m_card is None:
            return out
        self._heading(out, self.HEADING)
        self.m_power.draw(out)
        self.m_faces.draw(out)
        self.m_experience.draw(out)
        self.m_balls.draw(out)
        seen = 1.0 - self.fade()                    # 0x2C0C70: texts fade
        return [one[:-1] + ((1.0, 1.0, 1.0, seen),) if (
            one[0] == 'text') else one for one in out]


class c_faces:
    """0x354880: who was beaten in a run of Z Survivor."""

    def __init__(self, beaten, place, lost):
        """`place` is how many were beaten, `lost` whether the tenth won."""
        count = 10 if lost and place == 9 or place == 10 else 9
        known = [FACE_OF[number] for number in beaten]
        self.m_pictures = (known + [UNKNOWN] * count)[:count]
        self.m_text = LOST_ALL if lost and place == 9 else next(
            text for most, text in REACHED if place <= most)
        self.m_age = 0

    def step(self, pressed=False):
        """0x354AE0; true once they stand."""
        self.m_age = FACES_COME if pressed else self.m_age + 1
        return self.m_age >= FACES_COME

    def draw(self, out):
        """0x354BF0"""
        if not self.m_age:
            return
        x, apart = FACE_ROWS[len(self.m_pictures)]
        x += _follow((LEAPS, 0.0), (0, 15), self.m_age)
        for index, picture in enumerate(self.m_pictures):
            out.append(sprite('face %d' % picture, x + apart * index,
                              FACES_HIGH, 50.0, (0, 0, 64, 64)))
        if self.m_age >= 15:
            message(out, (self.m_text,), y=FACES_HIGH + 64)


class c_survivor_results(c_card_results):
    """App 36 (0x40F1A0): as after a match of the original game.

    There are no Dragon Balls, and the last time it shows who was beaten.
    """

    HEADING = 85.0
    COME, WAIT, GOES = 7, 8, 10
    m_saves = False

    def __init__(self, gains, stage, won, last, beaten):
        super().__init__(gains, stage, won, last)
        self.m_faces = c_faces(beaten, stage if won else stage - 1, not won)
        self.m_shade = c_fade(False)            # whoever shows it is darker

    def _update(self, pressed):
        """0x40F740"""
        if self.m_state < 5:
            sounds = super()._update(pressed)
            if self.m_state >= 5:
                self.m_state = self.COME if self.m_final else self.WAIT
            return sounds
        self.m_power.update()
        sounds = self.m_experience.update()
        if self.m_state == self.COME:
            if self.m_faces.step(pressed):
                self.m_state, self.m_age = self.WAIT, 0
        elif self.m_state == self.WAIT:
            if self.m_age >= (30 if pressed else 180):
                self.m_state = self.GOES
        else:
            self.m_state = 9
        return sounds

    def _end(self):
        """0x40F6D4: first the card is saved, which takes a frame here."""
        self.m_result, self.m_saves = self.m_saves or None, True

    def _leave(self):
        """0x40F600: the wheel comes without a fade."""
        if self.m_final:
            self.m_leaves = True
            self.m_fade.start(True, COVERS)
        else:
            self.m_result = True
