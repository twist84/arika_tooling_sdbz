"""What is written over a match: gauges, clock, marks, hits and big words.

Everything is a list of `sprite` entries on the console's 512 by 448 picture,
as the EU-beta ELF draws them (0x3082B0, 0x2CFCB0). `tests/test_rounds.py`
compares them with that code. Nothing here needs Qt.
"""
from collections import namedtuple
import math

HEALTH, SUPER = 250, 240
DIGITS, PANEL, GLOW, WORDS = 'digits', 'panel', 'glow', 'words'
OVER_WORDS = 'over'
# The Dragon Balls around the clock, the glow of one and that of all.
BALLS, BALL_GLOW, ALL_SEVEN = 'balls', 'ball glow', 'all seven'
BALL_STARS = 'ball stars'
PICTURES = {DIGITS: 'dis/d01/d01t0401.pix', PANEL: 'dis/d01/d01t0402.pix',
            GLOW: 'dis/d01/d01t0702.pix', WORDS: 'dis/d01/d01t02.pix',
            OVER_WORDS: 'dis/d01/d01t05.pix',
            BALLS: 'dis/d00/d00t0201.pix', BALL_GLOW: 'dis/d01/d01t0705.pix',
            ALL_SEVEN: 'dis/d01/d01t0703.pix',
            BALL_STARS: 'dis/d01/d01t0702.pix'}
ADDED = GLOW, BALL_GLOW, ALL_SEVEN
# 0x309FA0: two faces in a picture, each for the left and the right side.
FACES = {number: ('dis/d01/d01t030%d.pix' % (index // 2 + 1), 64 * (index % 2))
         for index, number in enumerate((1, 2, 3, 4, 5, 9, 10, 11, 12, 22, 23,
                                         24, 25, 26, 27, 28, 29, 30))}
WHITE = 1.0, 1.0, 1.0, 1.0
ORANGE = 1.0, 0.33, 0.03, 1.0

# `rect` is x, y, width and height in the picture; a negative width is
# mirrored. An `angle` turns it around its middle, which is then `x`, `y`.
# Those of `ADDED` are light that is added to what is behind.
sprite = namedtuple('sprite', 'picture x y z wide tall rect color angle',
                    defaults=(1.0, 1.0, None, WHITE, None))


def _row(y, height, *widths, x=0):
    out = []
    for width in widths:
        out.append((x, y, width, height))
        x += width
    return out


CLOCK = _row(0, 30, 25, 20, 26, 26, 26, 26, 27, 25, 26, 25)
HURRY = [(x, 30, wide, tall) for x, _y, wide, tall in CLOCK]
HUNDREDTHS = _row(60, 16, *[11] * 10)
POINT, ENDLESS = (110, 60, 6, 16), (176, 98, 39, 30)
LITTLE = _row(76, 22, 16, 13, 16, 17, 17, 16, 17, 16, 16, 16, x=16)
LARGE = [(0, 143, 32, 44), (33, 143, 25, 44), (58, 143, 33, 44),
         (92, 143, 34, 44), (126, 143, 33, 44), (0, 187, 32, 44),
         (33, 187, 32, 44), (66, 187, 31, 43), (98, 187, 32, 44),
         (130, 187, 31, 44)]
HIT, LITTLE_HIT = (160, 142, 57, 30), (176, 77, 39, 21)
FIRST_ATTACK, PLUS = (162, 206, 89, 22), (0, 76, 16, 22)
REVERSAL_WORD = 0, 231, 103, 22
NUMBERS = _row(0, 52, 44, 30, 46, 46, 44, 44, 46, 44, 44, 44)
COMBO, FIRST, REVERSAL, WAKES = 'combo', 'first', 'reversal', 'wakes'
# What a skill does that wakes: a sword and a shield with numbers (0x49ABB0).
SWORD, SHIELD, NO_GUARD = (0, 98, 18, 22), (18, 98, 18, 22), (75, 98, 49, 22)
MORE, LESS, PERCENT = (50, 98, 13, 22), (63, 98, 12, 22), (36, 98, 14, 22)
THIN = [(0, 120, 13, 23), (13, 120, 10, 23), *(
    (23 + 14 * index, 120, 14, 23) for index in range(5))]
BETTER, WORSE = (0.2, 0.45, 1.0, 1.0), (1.0, 0.25, 0.2, 1.0)
WAKES_WIDE = 291                                    # 0x4F9768


def _wakes(x, attack, defence, guards):
    """0x306940: where each part is, from the left end."""
    out = []
    for start, sign, value in (35, SWORD, attack), (118, SHIELD, defence):
        color = BETTER if value > 0 else WORSE
        tens, ones = divmod(abs(value), 10)
        for rect, place, y, size in (
                (sign, 0, 100, 1.1), (MORE if value > 0 else LESS, 20, 100, 1),
                (THIN[tens], 33, 99, 1), (THIN[ones], 47, 99, 1),
                (PERCENT, 61, 100, 1)):
            out.append(sprite(DIGITS, x + start + place, y, 11, size, size,
                              rect, color))
    if not guards:
        out.append(sprite(DIGITS, x + 209, 99, 11, 1.1, 1.1, NO_GUARD, WORSE))
    return out


def number(value, digits, picture_x, y, z, color=WHITE, scale=1.0,
           right=False):
    """0x309500, 0x309660: the sprites of a number, and where it ends."""
    rects = [digits[int(figure)] for figure in str(value)]
    x = picture_x - right * sum(rect[2] for rect in rects) * scale
    out = []
    for rect in rects:
        out.append(sprite(DIGITS, x, y, z, scale, scale, rect, color))
        x += rect[2] * scale
    return out, x


# Of a letter of a name by its bytes: how wide, how high it is, and its size.
NAME_AT, NAME_LONG = (69.0, 443.0), 12              # 0x308714, 0x308750
NAME_LETTERS = {1: (9.1, 61.0, 0.744), 2: (13.0, 62.0, 0.62)}
STRONG_NAME = 1.0, 0.3, 0.3, 1.0                    # 0x4B2450


def name_letters(side, name, color=WHITE):
    """0x308680: a name below the gauges; that on the right ends there."""
    raw, letters = name.encode('cp932', 'replace')[:16], []
    while raw:
        size = 1 if 0 < raw[0] < 0x80 else 2
        letters.append((size, raw[:size].decode('cp932', 'replace')))
        raw = raw[size:]
    length = sum(size for size, _letter in letters)
    x = NAME_AT[side] + (1 if side else -1) * 13.0 * max(0, length - NAME_LONG)
    if side:
        x -= sum(NAME_LETTERS[size][0] for size, _letter in letters)
    out = []
    for size, letter in letters:
        wide, y, scale = NAME_LETTERS[size]
        out.append(('text', x, y, scale, letter, color))
        x += wide
    return out


class c_gauges:
    """The bars of one fighter; `side` 0 is left."""

    def __init__(self, side, face, bars):
        self.m_side, self.m_face, self.m_bars = side, face, bars
        self.m_health = self.m_shown = 1.0      # the bar, and what it loses
        self.m_falls = False
        self.m_ki, self.m_super, self.m_filled = 1.0, 0.0, False
        self.m_glow, self.m_brighter = 0.5, False
        self.m_blink = 0.0
        self.m_wins, self.m_messages, self.m_count = 0, [], None

    def step(self, health, ki, super_, news=()):
        """`news` are what the fighter tells: see `c_fighter.m_news`."""
        self.m_health = health / HEALTH
        self.m_ki, self.m_super = ki, super_ / SUPER
        for what, *rest in news:
            if what == 'hurt' and self.m_falls:         # 0x1D2430
                self.m_falls, self.m_shown = False, rest[0] / HEALTH
            elif what == 'free':                        # 0x308FF0
                self.m_falls = True
        if self.m_falls:                                # 0x304E60
            self.m_shown -= 0.005
            if self.m_shown <= self.m_health:
                self.m_shown, self.m_falls = self.m_health, False
        for message in self.m_messages:                 # 0x3063D0
            if message['age'] < 20:
                message['x'] += 10
            elif message['age'] >= 80:
                message['x'] -= 10
            message['age'] += 1
        self.m_messages = [message for message in self.m_messages
                           if message['age'] <= 100]
        if self.m_count is not None:                    # 0x306C20
            count = self.m_count
            if count['age'] < 10:
                count['scale'] += 0.02
            elif count['age'] < 20:
                count['scale'] -= 0.02
            elif 40 <= count['age'] < 50:
                count['alpha'] = max(0.0, count['alpha'] - 0.1)
            count['age'] += 1
            if count['age'] > 50:
                self.m_count = None
        self.m_blink += 1 / 60                          # 0x3055D0
        if self.m_blink >= 0.4999:
            self.m_blink = 0.0
        filled = self.m_super > 0.331                   # 0x305BE0, 0x305D10
        if filled and not self.m_filled:
            self.m_glow, self.m_brighter = 0.5, False
        self.m_filled = filled
        if filled:
            self.m_glow += (1 if self.m_brighter else -1) / 60
            if not 1e-4 < self.m_glow < 0.4999:
                self.m_glow = max(0.0, min(0.5, self.m_glow))
                self.m_brighter = not self.m_brighter

    def say(self, what, value):
        """0x306A80: a line slides in from the side; an older one leaves."""
        for message in self.m_messages:
            message['age'] = max(80, message['age'])
        self.m_messages = self.m_messages[-1:] + [
            dict(what=what, value=value, x=-213, age=1)]

    def count(self, hits):
        """0x306FC0: hits in a row, while it goes on."""
        self.m_count = dict(value=hits, scale=1.0, alpha=1.0, age=1)

    # -- pictures -----------------------------------------------------------

    def sprites(self, wins_needed):
        return [*self._health(), *self._ki(), *self._super(), *self._head(),
                *self._marks(wins_needed), *self._texts()]

    def _health(self):
        right = self.m_side

        def bar(z, part, u):
            return sprite(PANEL, 295 if right else 217 - part, 31, z, part, 1,
                          (u, 57, 1, 13))
        return [sprite(PANEL, 295 if right else 17, 30, 4.1, 200, 1,
                       (117, 11, 1, 15)),
                bar(5.1, (int if right else math.ceil)(
                    round(200 * self.m_shown, 3)), 87),
                bar(6.1, int(200 * self.m_health + 1e-4), 71),
                sprite(PANEL, 294 if right else 16, 31 if right else 30, 5.1,
                       1, 1, (116 if right else 125, 11, 1, 15)),
                sprite(PANEL, 495 if right else 217, 30 if right else 31, 5.1,
                       1, 1, (125 if right else 116, 11, 1, 15))]

    def _ki(self):
        """0x304F60: of three to six bars, which begin at the middle."""
        right, long = self.m_side, 37 * self.m_bars - 2
        wide = long / 6
        out = [sprite(PANEL, 283 if right else 229 - long, 428, 4.1, wide, 1,
                      (112, 56, 6, 11)),
               sprite(PANEL, 283 if right else int(230 - 6 * self.m_ki * wide),
                      429, 4.11, self.m_ki * wide, 1, (95, 57, 6, 9))]
        if self.m_ki * self.m_bars < 0.9999:            # hardly any left
            out.append(sprite(
                GLOW, 282 if right else 194, 417, 5.11, 2.3125, 1,
                (16, 0, 16, 32), (1.0, 0.0, 0.0, self.m_blink / 0.5)))
        out += [sprite(PANEL, 318 + 37 * index if right else 192 - 37 * index,
                       428, 5.11, 1, 1, (121, 56, 2, 11))
                for index in range(self.m_bars - 1)]
        return out + [sprite(PANEL, 280 + 37 * self.m_bars if right else (
            231 - 37 * self.m_bars) + (self.m_bars == 3), 428, 5.11, 1, 1,
            (120, 56, 1, 11))]

    def _super(self):
        """0x3056D0: three parts, each lit when it is full."""
        right, long = self.m_side, int(136 * self.m_super)
        out = [sprite(PANEL, 295 if right else 81, 46, 4.1, 136, 1,
                      (117, 37, 1, 13)),
               sprite(PANEL, 294 if right else 217 - long, 47, 5.1, long, 1,
                      (116, 26, 1, 11))]
        lit = 1.0, 1.0, 1.0, 0.5 + self.m_glow
        for index, (x, rect) in enumerate(zip(
                (295, 340, 386) if right else (172, 126, 81),
                ((71, 33, 45, 11), (82, 117, 46, 11), (71, 11, 45, 11)))):
            if self.m_super >= (0.333, 0.666, 1.0)[index]:
                out.append(sprite(PANEL, x, 48, 6.1, 1, 1, rect, lit))
        return out + [sprite(PANEL, x, 46, 7.1, 1, 1, rect) for x, rect in zip(
            (294, 431, 339, 385) if right else (80, 217, 125, 171),
            ((116, 37, 1, 13), (125, 37, 1, 13), (126, 37, 2, 13),
             (126, 37, 2, 13)))]

    def _head(self):
        """0x305E80: the plate, the frame and the face."""
        right, out = self.m_side, []
        out.append(sprite(PANEL, 256 if right else 0, 61, 0.1, 2, 1, (
            128 if right else 0, 71, -128 if right else 128, 15)))
        out.append(sprite(PANEL, 435 if right else 0, 44, 1.1, 1, 1, (
            77 if right else 0, 86, -77 if right else 77, 31)))
        if self.m_face in FACES:
            picture, y = FACES[self.m_face]
            out.append(sprite(
                picture, 435 if right else 0, 45, 6.1, 1, 1,
                (51 * right, y + 31 * right, 77, 31)))
        return out

    def _marks(self, needed):
        """0x306160: a lamp for each round to win."""
        return [sprite(PANEL, x, 62, 3.0, 1, 1, (
            71 if index < self.m_wins else 83, 44, 12, 12))
            for index, x in enumerate(((294, 308, 322) if self.m_side else (
                205, 191, 177))[:needed])]

    def _texts(self):
        right, out = self.m_side, []
        for message in self.m_messages:                 # 0x306570
            age, x = message['age'], message['x']
            shake = 4 * (age % 3) if 20 <= age < 30 else 0
            if message['what'] == COMBO:
                figures, end = number(
                    message['value'], LITTLE, (425 - x if right else 48 + x)
                    + shake, 103, 11, ORANGE, right=bool(right))
                out += figures + [sprite(DIGITS, end + 8, 103, 11, 1, 1,
                                         LITTLE_HIT, ORANGE)]
            elif message['what'] == WAKES:
                out += _wakes((512 - WAKES_WIDE - x if right else x) + shake,
                              *message['value'])
            else:
                x = (312 - x if right else 48 + x) + shake
                out.append(sprite(DIGITS, x, 103, 11, 1, 1, FIRST_ATTACK if (
                    message['what'] == FIRST) else REVERSAL_WORD))
                x += 112 + shake * right
                out.append(sprite(DIGITS, x, 103, 11, 1, 1, PLUS))
                out += number(message['value'], LITTLE, x + 16, 103, 11)[0]
        if self.m_count is not None:                    # 0x306E20
            count = self.m_count
            scale, color = count['scale'], (1.0, 1.0, 1.0, count['alpha'])
            shake = 4 * (count['age'] % 3) if count['age'] < 11 else 0
            figures, end = number(
                count['value'], LARGE, 420 if right else 20, 140 + shake, 12,
                color, scale, bool(right))
            out += figures + [sprite(
                DIGITS, end + 10 * scale, 140 + 2 * shake + 14 * scale, 12,
                scale, scale, HIT, color)]
        return out


# How many a player has won in a row, in a game that others join (0x307070).
IN_A_ROW = (10, (216, 60, 20, 32)), (482, (236, 60, 20, 32))
ROW_DIGITS = _row(60, 11, 11, 5, 11, 10, 11, 10, 11, 10, 11, 10, x=116)
ROW_Y, MOST_IN_A_ROW = 71, 199


def in_a_row(count, side):
    """Nothing before the first."""
    if count <= 0:
        return []
    x, rect = IN_A_ROW[side]
    wide = sum(ROW_DIGITS[int(figure)][2] for figure in str(count))
    return [sprite(DIGITS, x, ROW_Y, 10, 1, 1, rect)] + number(
        count, ROW_DIGITS, x + 10 - wide / 2, ROW_Y + 16, 11)[0]


def clock(seconds):
    """0x3082B0: the frames in the middle and the time; None is endless."""
    out = [sprite(PANEL, 221, 10, 2.0, 1, 1, (0, 0, 71, 71)),
           sprite(PANEL, 230, 428, 2.0, 1, 1, (71, 0, 52, 11))]
    if seconds is None:
        return out + [sprite(DIGITS, 237, 32, 11, 1, 1, ENDLESS)]
    if seconds < 10:
        out += number(int(seconds), HURRY, 228, 30, 11)[0]
        out.append(sprite(DIGITS, 254, 45, 11, 1, 1, POINT))
        part = ('%f' % (seconds - int(seconds)))[2:4]
        return out + [sprite(DIGITS, 260 + 11 * index, 45, 11, 1, 1,
                             HUNDREDTHS[int(figure)])
                      for index, figure in enumerate(part)]
    figures = str(int(seconds))
    return out + [sprite(DIGITS, 281 + 25 * (index - len(figures)), 30, 11, 1,
                         1, CLOCK[int(figure)])
                  for index, figure in enumerate(figures)]


def between(values, times, now, whole=False):
    """0x2C2C10; 0x2D19D0 for whole numbers."""
    if now <= times[0]:
        return values[0]
    for one, two, start, end in zip(values, values[1:], times, times[1:]):
        if start <= now < end:
            value = one + (two - one) * (now - start) / (end - start)
            return int(value) if whole else value
    return values[-1]


ROUND, KNOCKOUT, DRAW, PERFECT, TIME_UP, WINNER = (
    'round', 'knockout', 'draw', 'perfect', 'time up', 'winner')
LENGTHS = {ROUND: 131, KNOCKOUT: 120, DRAW: 120, PERFECT: 240, TIME_UP: 160,
           WINNER: 260}
FINAL = -1
CHALLENGER, TOLD_FOR = (0, 382, 416, 58), 130       # "ENCOUNTED!!"
# By who looks: after a match of two, then won or lost against the machine.
WON, LOST = 1, 2
LETTERS = ((418, 184), (464, 184), (280, 230), (280, 230), (418, 322),
           (464, 368))
YOU_WIN = ((280, 184), (326, 184), (372, 184), None, (418, 184), (464, 184),
           (280, 230))
YOU_LOSE = ((326, 230), (372, 230), (418, 230), None, (464, 230), (372, 230),
            (464, 276), (464, 322))


class c_challenger_words:
    """0x2D1178: somebody joins the game; it lies over everything."""

    SOUND, MUSIC, MUSIC_AT = (3, 0x29), 27, 3

    def __init__(self):
        self.m_age = -1

    def step(self):
        self.m_age += 1

    def done(self):
        return self.m_age >= TOLD_FOR

    def sprites(self):
        if self.done():
            return []
        x = 1008 - 80 * (self.m_age + 7) if self.m_age < 3 else 48
        if 7 <= self.m_age < 17:
            x += 4 * (self.m_age % 3)
        return [sprite(WORDS, x, 168, 101, 1, 1, CHALLENGER, (
            1.0, 1.0, 1.0, min(1.0, (TOLD_FOR - self.m_age) / 5)))]


class c_words:
    """0x2CFCB0: large words over the picture for some frames.

    `value` of a round is how many were before it, or `FINAL`; that of a
    knockout tells whether it shakes.
    """

    def __init__(self, what, value=0):
        self.m_what, self.m_value, self.m_age = what, value, -1

    def step(self):
        self.m_age += 1

    def done(self):
        return self.m_age >= LENGTHS[self.m_what]

    def sprites(self):
        if self.done():
            return []
        return {ROUND: self._round, WINNER: self._winner, DRAW: self._draw,
                TIME_UP: self._time_up}.get(self.m_what, self._knockout)()

    def _shake(self, start, end, much=4):
        return much * int(math.fmod(self.m_age, 3)) if (
            start <= self.m_age < end) else 0

    def _moves(self, keys, *times):
        return between(keys, times, self.m_age, True)

    def _round(self):
        early, late = (0, 10, 70, 80), (30, 40, 70, 80)
        word, final = (0, 52, 220, 68), (220, 52, 200, 68)
        one, two = self._shake(10, 20), self._shake(40, 50)
        if self.m_value == FINAL:
            out = [sprite(WORDS, self._moves((-220, 250, 250, 732), *late)
                          + two, 168, 50, 1, 1, word),
                   sprite(WORDS, self._moves((712, 40, 40, -430), *early)
                          + one, 168, 51, 1, 1, final)]
        else:
            out = [sprite(WORDS, self._moves((732, 95, 95, -300), *early)
                          + one, 168, 50, 1, 1, word),
                   sprite(WORDS, 318 if self.m_value else 334, self._moves(
                       (548, 162, 162, -100), *late) + two, 51, 1.5, 1.5,
                       NUMBERS[min(9, self.m_value + 1)])]
        size = between((0.0, 1.5, 1.0, 1.0, 0.0), (90, 95, 100, 130, 131),
                       self.m_age)
        turn = 0.4 * math.pi * (self.m_age - 89) if (
            90 <= self.m_age < 100) else 0.0
        return out + [sprite(WORDS, 256, 224, 50, size, size,
                             (0, 120, 280, 90), WHITE, turn)]

    def _down(self):
        """How a word that ends a round leaves upward."""
        y = self._moves((168, 168, -94), 10, 115, 120)
        if self.m_value and self.m_age < 105:
            y += (math.fmod(self.m_age, 3) - 1) * between(
                (10, 5, 2.5, 0), (0, 15, 30, 60), self.m_age)
        return y

    def _knockout(self):
        out = [sprite(WORDS, 140, self._down(), 50, 1, 1, (0, 210, 250, 94))]
        if self.m_what == PERFECT:
            out.append(sprite(WORDS, self._moves(
                (526, 63, 63, -386), 120, 125, 235, 240) + self._shake(
                    126, 137), 168, 50, 1, 1, (0, 304, 386, 78)))
        return out

    def _draw(self):
        return [sprite(WORDS, 160, self._down(), 50, 1, 1,
                       (280, 120, 240, 63))]

    def _time_up(self):
        return [sprite(WORDS, 99, self._moves(
            (-97, 168, 168, -97), 0, 5, 150, 155) + self._shake(-1, 30, 2), 50,
            1, 1, (0, 443, 314, 67))]

    def _winner(self):
        """0x2D12E0, 0x2D1530, 0x2D1780: one letter after the other."""
        out = []
        left, letters = {WON: (64, YOU_WIN), LOST: (40, YOU_LOSE)}.get(
            self.m_value, (100, LETTERS))
        for index, corner in enumerate(letters):
            if corner is None:
                continue
            now, times = self.m_age + 1 - 5 * index, (0, 11, 12, 20, 260)
            size = between((1.2, 1.2, 1.5, 1.0, 1.0), times, now)
            seen = between((0.0, 0.0, 0.5, 1.0, 1.0), times, now - 5)
            out.append(sprite(
                WORDS, left + 56 * index + 23 * (1 - size), 248 + 23 * (
                    1 - size), 50, size, size, (*corner, 46, 46),
                (1.0, 1.0, 1.0, seen)))
        return out
