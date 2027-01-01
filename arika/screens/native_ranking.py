"""EU-beta ranking screen: twenty entries that slide in and drop into place.

Follows `CAppOptionRanking` (app 47, 0x41BF70) and its base class
`CAppRankingBase` (0x419710). The options menu starts it from its Ranking row.
One `step` is one game frame; `draw` returns the same `sprite` and `text`
tuples as `native_options_menu.py`, in the same 512x448 space.
`tests/ranking_oracle.py` runs the original code beside it.

Only the first ten entries stay on screen. The other ten fall past the bottom
edge, as they do in the game. No game artwork is included: textures are named
by archive path.
"""
import struct

from arika.screens.native_options_data import WHITE

# Texture slot -> (archive file, image index), from the names at 0x4B3AE0.
TEXTURES = {
    'ranking': ('dis/d03/d03t0601.pix', 0),
    'ranking_bars': ('dis/d03/d03t0602.pix', 0),
    'ranking_faces': ('dis/d03/d03t0603.pix', 0),
    'ranking_digits': ('dis/d03/d03t0604.pix', 0),
    'ranking_faces_more': ('dis/d03/d03t0605.pix', 0),
}
ENTRIES, SCORE_DIGITS, PLACES = 20, 12, 10
# Name and fighter of a fresh save (0x4B3F30); the list repeats after ten.
# Scores start at 100,000 and fall by 5,000 (0x4E28A4 onwards).
FRESH = (('GOKU', 1), ('CELL', 22), ('FRIEZA', 9), ('ANDROID18', 25),
         ('ANDROID16', 23), ('VEGETA', 2), ('PICCOLO', 3), ('TRUNKS', 12),
         ('GOHAN', 5), ('KRILLIN', 4))

# Left and top of the 256-wide face strips, by fighter number: 50 rows high
# for the first three places (0x41AEA0) and 24 for the rest (0x41B000).
FACES = {
    1: ('ranking_faces', (0, 0), (0, 300)),
    2: ('ranking_faces', (0, 50), (0, 324)),
    3: ('ranking_faces', (0, 100), (0, 348)),
    4: ('ranking_faces', (0, 150), (0, 372)),
    5: ('ranking_faces', (0, 200), (0, 396)),
    9: ('ranking_faces', (0, 250), (0, 420)),
    10: ('ranking_faces', (256, 0), (256, 300)),
    11: ('ranking_faces', (0, 444), (256, 444)),
    12: ('ranking_faces', (256, 50), (256, 324)),
    22: ('ranking_faces', (256, 100), (256, 348)),
    23: ('ranking_faces', (256, 150), (256, 372)),
    24: ('ranking_faces', (256, 200), (256, 396)),
    25: ('ranking_faces', (256, 250), (256, 420)),
    26: ('ranking_faces_more', (0, 0), (0, 300)),
    27: ('ranking_faces_more', (0, 50), (0, 324)),
    28: ('ranking_faces_more', (0, 100), (0, 348)),
    29: ('ranking_faces_more', (0, 150), (0, 372)),
    30: ('ranking_faces_more', (0, 200), (0, 396)),
}

HEADER = (  # texture, x, y, depth, left, top, width, height, x scale (0x41A8C0)
    ('ranking', 17.0, 34.0, 50.0, 0, 0, 235, 40, 1.0),
    ('ranking', 0.0, 51.0, 40.0, 235, 0, 8, 22, 80.0),
    ('ranking', 268.0, 43.0, 50.0, 0, 40, 225, 30, 1.0),
    ('ranking', 0.0, 85.0, 40.0, 235, 22, 8, 8, 80.0),
    ('ranking', 17.0, 77.0, 50.0, 0, 151, 42, 17, 1.0),
    ('ranking', 68.0, 76.0, 50.0, 42, 151, 29, 17, 1.0),
    ('ranking', 148.0, 73.0, 50.0, 0, 130, 74, 21, 1.0),
    ('ranking', 258.0, 75.0, 50.0, 0, 193, 64, 18, 1.0),
    ('ranking', 97.0, 76.0, 50.0, 57, 151, 8, 17, 1.0),
    ('ranking', 105.0, 76.0, 50.0, 71, 151, 30, 17, 1.0),
)

CANCEL_SOUND = 3
FADE_FRAMES = 15                    # 0x41C050 and 0x41C0CC
FADE_DONE = 1e-5                    # 0x2C09B8
WAIT, SLIDE, DROP, REST = range(4)
SLIDE_FROM, SLIDE_Y = 512.0, 93.0   # 0x41996C and 0x4D8F64
SLIDE_SPEED, DROP_SPEED = 1536.0, 100.0         # units a second (0x419AD8)
STOPS = (93.0, 146.0, 199.0, 252.0, 279.0, 306.0, 333.0, 360.0, 387.0, 414.0)
BOTTOM = 448.0                      # 0x4FE510 in the 60 Hz mode
# The two forms of a score: digit advance, comma advance, comma drop.
LARGE_SCORE, SMALL_SCORE = (18.0, 6.0, 14.0), (10.0, 7.0, 12.0)


def _single(value):
    """The console keeps these numbers in single precision."""
    return struct.unpack('<f', struct.pack('<f', value))[0]


FRAME = _single(1 / 60)             # 0x4FC8A4
FAST = 2.0                          # 0x4FC8A8, while the button is held


def fresh_entries():
    """(name, fighter, score) of a save without scores of its own."""
    return tuple((*FRESH[index % len(FRESH)], 5000 * (ENTRIES - index))
                 for index in range(ENTRIES))


class _c_row:
    """One entry's place on its way in (0x419B20)."""

    def __init__(self, delay):
        self.m_state, self.m_delay = WAIT, delay
        self.m_x, self.m_y, self.m_visible = SLIDE_FROM, SLIDE_Y, False

    def step(self, seconds, stop):
        if self.m_state == WAIT:
            self.m_delay = _single(self.m_delay - seconds)
            if self.m_delay <= 0.0:
                self.m_state, self.m_visible = SLIDE, True
        elif self.m_state == SLIDE:
            self.m_x = _single(self.m_x - _single(SLIDE_SPEED * seconds))
            if self.m_x <= 0.0:
                self.m_state, self.m_x = DROP, 0.0
        elif self.m_state == DROP:
            self.m_y = _single(self.m_y + _single(DROP_SPEED * seconds))
            if stop is None:
                if self.m_y > BOTTOM:
                    self.m_state, self.m_visible = REST, False
            elif self.m_y > stop:
                self.m_state, self.m_y = REST, stop


class c_native_ranking_screen:
    """The whole app from its first frame to its last.

    `m_state` is 'run', 'fade_out' or 'done'. The picture fades in while the
    entries already move, and Cancel works from the first frame.
    """

    def __init__(self, entries=None):
        self.m_entries = tuple(fresh_entries() if entries is None else entries)
        if len(self.m_entries) != ENTRIES:
            raise ValueError('the ranking has %d entries' % ENTRIES)
        for name, _fighter, score in self.m_entries:
            if not 0 <= score < 10 ** SCORE_DIGITS or len(name) > 16:
                raise ValueError('entry does not fit: %r' % name)
        # The last entry comes first; the top four are a second apart.
        delays, delay = [], 0.0
        for index in reversed(range(ENTRIES)):
            delays.insert(0, delay)
            delay += 1.0 if index < 4 else 0.5
        self.m_rows = [_c_row(delay) for delay in delays]
        self.m_state = 'run'
        self.m_cover, self.m_cover_step, self.m_started = 1.0, 0.0, False

    def fade(self):
        """How much of the picture is covered, from 0 to 1."""
        return self.m_cover

    def settled(self):
        """True once the first place has landed (0x419BE0)."""
        return self.m_rows[0].m_state == REST

    def step(self, pressed=(), second=()):
        """Advance one frame; return its sounds. Either controller works."""
        if self.m_state == 'done':
            return ()
        if self.m_started:
            self.m_cover = min(1.0, max(0.0, _single(
                self.m_cover + self.m_cover_step)))
        else:
            self.m_started = True
            self.m_cover_step = _single(-1.0 / FADE_FRAMES)
        pressed, sounds = set(pressed) | set(second), ()
        leaving = self.m_state == 'fade_out'
        covered = self.m_cover >= 1.0
        if self.m_state == 'run' and 'cancel' in pressed:
            sounds, self.m_state = ((0, CANCEL_SOUND),), 'fade_out'
            if 1.0 - self.m_cover < FADE_DONE:
                self.m_cover = 1.0
            self.m_cover_step = _single((1.0 - self.m_cover) / FADE_FRAMES)
        seconds = _single(FRAME * (FAST if 'lower' in pressed else 1.0))
        for row, stop in zip(self.m_rows, STOPS + (None,) * PLACES):
            row.step(seconds, stop)
        if leaving and covered:
            self.m_state = 'done'
        return sounds

    def draw(self):
        """Names, header and rows in the original's order (0x419D40)."""
        shown = [(place, row) for place, row in enumerate(self.m_rows)
                 if row.m_visible]
        out = []
        color = WHITE[:3] + (1.0 - self.m_cover,)   # 0x2C0C70
        for place, row in shown:
            x, y, scale = (256.0, 25.0, 1.0) if place < 3 else (302.0, 4.0, 0.75)
            out.append(('text', row.m_x + x, row.m_y + y, scale,
                        self.m_entries[place][0], color))
        for texture, x, y, depth, left, top, width, height, scale in HEADER:
            _sprite(out, texture, x, y, depth, left, top, width, height, scale)
        for place, row in shown:
            self._row(out, place, row.m_x, row.m_y)
        return out

    def _row(self, out, place, x, y):
        _name, fighter, score = self.m_entries[place]
        top3 = place < 3
        bar = (0, 50) if top3 else (24, 24)
        _sprite(out, 'ranking_bars', x, y, 10.0, 0, *bar[:1], 256, bar[1], 2.0)
        texture, large, small = FACES.get(fighter, FACES[1])
        _sprite(out, texture, x, y, 30.0, *(large if top3 else small),
                256, 50 if top3 else 24)
        if top3:            # 1st, 2nd, 3rd
            _sprite(out, 'ranking', x + 17, y + 5, 40.0, 51 * place, 212, 51, 44)
        else:
            tens, ones = divmod(place + 1, 10)
            if tens:
                self._place_digit(out, x + 15, y - 1, tens)
            self._place_digit(out, x + 36, y - 1, ones)
            _sprite(out, 'ranking', x + 57, y - 1, 40.0, 119, 193, 22, 19)
        self._score(out, x + 165, y + 1, score, top3)

    @staticmethod
    def _place_digit(out, x, y, digit):
        _sprite(out, 'ranking', x, y, 40.0,
                156 + 20 * (digit % 5), 206 + 25 * (digit // 5), 20, 25)

    @staticmethod
    def _score(out, x, y, score, large):
        """Twelve right-aligned places, without leading zeros (0x41A410)."""
        advance, gap, drop = LARGE_SCORE if large else SMALL_SCORE
        digits = str(score)
        first = len(digits) - 1
        x += (SCORE_DIGITS - 1 - first) * advance - first // 3 * gap
        numbers, commas = [], []
        for place, digit in zip(range(first, -1, -1), map(int, digits)):
            where = (numbers, x, y, 50.0)
            if large:
                _sprite(where[0], 'ranking', *where[1:],
                        21 * digit, 168, 21, 25)
            else:
                _sprite(where[0], 'ranking_digits', *where[1:],
                        12 * (digit % 5), 22 * (digit // 5), 12, 22)
            x += advance
            if place and place % 3 == 0:
                if large:
                    _sprite(commas, 'ranking', x, y + drop, 50.0,
                            141, 199, 10, 13)
                else:
                    _sprite(commas, 'ranking_digits', x, y + drop, 50.0,
                            0, 44, 7, 11)
                x += gap
        # The game's list runs from the ones up, then the commas from the left.
        out.extend(reversed(numbers))
        out.extend(commas)


def _sprite(out, texture, x, y, depth, left, top, width, height, scale=1.0):
    out.append(('sprite', texture, x, y, depth,
                (left, top, left + width, top + height), WHITE,
                (scale, 1.0), 0.0, 1))
