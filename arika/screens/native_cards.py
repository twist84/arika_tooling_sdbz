"""Character cards of the EU beta and the parts drawn around them.

`c_card` is one saved fighter card. The rest are the pieces that the card
screens build from: the message window (0x345D70), the heading (0x342D90),
the corner cursor (0x351C00), one card's panel (0x347570) and the sideways
list of cards (0x3659F0). One `update` or `step` is one game frame, and `draw`
adds `sprite` and `text` tuples as in `native_options_menu.py`, in the
same 512x448 space. The oracles run the original code beside them.
"""
from dataclasses import dataclass, field
import math
import struct

from arika.formats import builds
from arika.screens.native_card_data import (
    ALL_BALLS, BALLS, EMPTY_ICON, FACES, FIRST_ICONS, FREE_SLOT,
    LOAD_HINTS, MESSAGES, NO_DATA, OTHER_ICONS, OWN_ICONS, RANK_COLORS, RANK_POINTS,
    SECOND_ICONS, SPENT_SLOT, THIRD_ICONS, YOUNG_LEVEL, YOUNG_PLACES,
    YOUNG_POINTS)
from arika.screens.native_options_data import WHITE
from arika.screens.native_options_menu import (
    CENTRE, _follow, sprite)

CURSOR, CONFIRM, CANCEL, DENIED = (0, 1), (0, 2), (0, 3), (0, 0)
CHOSEN, SLIDE, TURN = (0, 5), (7, 14), (7, 19)
CARD_BYTES, NAME_BYTES, POWER_DIGITS = 164, 16, 12
CARDS_PER_SAVE, SKILL_PLACES = 30, 8
BLANK_BYTES = {0: 3}                                # 0x2C9E70
# 0 can be wished for, 4 is still a secret.
BLANK_WISHES = bytes((0, 0, 0, 0, 0, 4, 4, 0, 4, 4, 0, 0, 0, 4, 0, 4, 4, 4, 4))


@dataclass
class c_card:
    """One fighter card, as the save keeps it (164 bytes, 0x2C9E70)."""

    name: str = ''                  # up to eight full-width letters
    fighter: int = 0
    level: int = 0                  # +0x1E
    points: int = 0                 # +0x1C, towards the next rank
    rank: int = 0                   # +0x9B
    extra: int = 0                  # +0x9C, added to the rank for points
    power: int = 0                  # +0x28, twelve digits
    balls: int = 0                  # +0x49, one bit per Dragon Ball
    own_skills: int = 0             # +0x36
    other_skill: int = 0            # +0x37
    first_skills: int = 0           # +0x38
    second_skills: int = 0          # +0x3C
    third_skills: int = 0           # +0x40
    fourth_skills: int = 0          # +0x44
    valid: bool = True              # +0x04, bit 2
    colors: int = 3                 # +0x9E, one bit per unlocked costume
    color: int = 0                  # +0xA0, the costume it was last used in
    wins: int = 0                   # +0x20
    losses: int = 0                 # +0x24
    record: bool = False            # +0x4C, bit 1: show wins and losses
    serial: bytes = bytes(16)       # +0x8B, random digits of a new card
    path: bytes = bytes(40)         # +0x63, the way through the skill tree
    taken: int = 0                  # +0x09, how often it has inherited
    wishes: bytes = BLANK_WISHES    # +0x50, what it knows of each wish
    granted: int = 0                # +0x34, how many wishes came true
    marks: int = 0                  # +0x4C, its other bits
    finish: int = 0                 # +0x48, bit 0: the Dragon Finish
    # As it was read from a memory card, for what is not known above.
    kept: bytes = field(default=b'', compare=False, repr=False)

    def pack(self):
        """The bytes the game keeps for this card."""
        data = bytearray(self.kept or CARD_BYTES)
        for place, value in () if self.kept else BLANK_BYTES.items():
            data[place] = value
        name = self.name.encode('cp932')[:NAME_BYTES]
        if data[0x0A:0x0A + NAME_BYTES].split(b'\0')[0] != name:
            # Else what is behind its end stays as the console left it.
            data[0x0A:0x0A + NAME_BYTES] = name.ljust(NAME_BYTES, b'\0')
        flags, = struct.unpack_from('<I', data, 0x04)
        struct.pack_into('<I', data, 0x04, flags & ~4 | 4 * self.valid)
        struct.pack_into('<bhb', data, 0x1B, self.fighter, self.points,
                         self.level)
        for index in range(POWER_DIGITS):
            data[0x28 + index] = self.power // 10 ** index % 10
        data[0x36:0x38] = self.own_skills, self.other_skill
        struct.pack_into('<IHxxII', data, 0x38, self.first_skills,
                         self.second_skills, self.third_skills,
                         self.fourth_skills)
        data[0x49] = self.balls
        data[0x9B:0x9D] = self.rank, self.extra
        struct.pack_into('<II', data, 0x20, self.wins, self.losses)
        struct.pack_into('<I', data, 0x4C, 2 * self.record | self.marks)
        data[0x50:0x63] = self.wishes
        struct.pack_into('<h', data, 0x34, self.granted)
        data[0x48] = self.finish
        data[0x8B:0x9B] = self.serial
        data[0x63:0x8B], data[0x09] = self.path, self.taken
        struct.pack_into('<Hb', data, 0x9E, self.colors, self.color)
        return bytes(data)

    def needed(self):
        """Points from this rank to the next (0x2C6E60)."""
        if self.level >= YOUNG_LEVEL:
            return RANK_POINTS
        return YOUNG_POINTS[self.fighter][min(6, self.rank + self.extra)]

    def skills(self):
        """How many skills the card has learned."""
        return sum(bin(value).count('1') for value in (
            self.own_skills, self.other_skill, self.first_skills,
            self.second_skills, self.third_skills, self.fourth_skills))

    def slots(self):
        """How many skill places the card shows (0x2C7890)."""
        rows = bool(self.first_skills) + bool(self.fourth_skills)
        if self.level < YOUNG_LEVEL:
            return YOUNG_PLACES.get(self.fighter, 5) + rows
        return rows + sum(bin(value).count('1') for value in (
            self.own_skills, self.other_skill, self.second_skills,
            self.third_skills))


EMPTY_CARD = c_card(valid=False)


def _single(value):
    """The console keeps these numbers in single precision."""
    return struct.unpack('<f', struct.pack('<f', value))[0]


class c_fade:
    """The black cover between screens (0x2C08A0, 0x2C0730)."""

    def __init__(self, covered=True):
        self.m_value = 1.0 if covered else 0.0
        self.m_target, self.m_step = self.m_value, 0.0

    def start(self, covered, frames=15, value=-1.0):
        """Fade to black, back or, with a number, in part.

        It goes on from where it is unless `value` is given.
        """
        if value >= 0.0:
            self.m_value = value
        self.m_target = float(covered)
        self.m_step = _single((self.m_target - self.m_value) / frames)

    def busy(self):
        return self.m_step != 0.0

    def update(self):
        self.m_value = _single(self.m_value + self.m_step)
        if (self.m_value - self.m_target) * self.m_step >= 0.0:
            self.m_value, self.m_step = self.m_target, 0.0


class c_button_icon:
    """The button that blinks at the end of a message (0x372EA0)."""

    def __init__(self):
        self.m_shown, self.m_age = False, 0

    def show(self, shown):
        self.m_shown = shown
        if shown:
            self.m_age = 0

    def update(self):
        if self.m_shown:
            self.m_age += 1
            if self.m_age > 60:
                self.m_age = 0

    def draw(self, out, x, y, z):
        if self.m_shown and self.m_age < 30:
            out.append(sprite('buttons', x, y, z, (0, 0, 16, 15)))


class c_message_window:
    """The window along the bottom edge, with its question (0x345D70)."""

    CHOICE, TIMED, CONFIRMED, CANCELLED, STILL = 1, 2, 3, 4, 5
    HIDDEN, OPENING, OPEN, CLOSING = range(4)
    OPEN_FRAMES = 10
    LINE = 18.8

    def __init__(self, player=0, hint=False):
        self.m_player, self.m_hint = player, hint
        self.m_icon_y = 408.0
        self.m_state, self.m_age = self.HIDDEN, 0
        self.m_icon = c_button_icon()
        self.m_mode, self.m_lines = 0, ()
        self.m_choices, self.m_disabled = (), frozenset()
        self.m_choice = self.m_default = 0
        self.m_cancelled = self.m_loading = False
        self.m_picked = False
        self.m_sway_age = self.m_time = 0
        self.m_sway = 0.0
        self.m_colors = {}
        self.m_sounds = []

    def show(self, message, mode, choices=(), choice=0, default=0, values=()):
        """Set the text; `choices` are the lines that can be picked."""
        lines = MESSAGES[message] if isinstance(message, int) else message
        choices, lines = builds.moved(lines, choices), builds.message(lines)
        if values:
            lines = tuple(('\n'.join(lines) % tuple(values)).split('\n'))
        self.m_lines, self.m_mode = lines, mode
        self.m_choices = tuple(choices)
        self.m_choice, self.m_default = choice, default
        self.m_disabled, self.m_colors = frozenset(), {}
        self.m_cancelled = self.m_picked = self.m_loading = False
        self.m_sway_age = self.m_time = 0
        if mode in (self.TIMED, self.CONFIRMED):
            self.m_icon.show(True)

    def open(self):
        self.m_state = self.OPENING

    def close(self):
        if self.m_state != self.HIDDEN:
            self.m_state = self.CLOSING

    def is_open(self):
        return self.m_state == self.OPEN

    def is_closed(self):
        return self.m_state == self.HIDDEN

    def busy(self):
        """Whether the message still waits for something."""
        return self.m_mode > 0

    def update(self, pressed):
        """Advance one frame; returns the sounds."""
        self.m_sounds = []
        if self.m_state == self.OPENING:
            self.m_age += 1
            if self.m_age > self.OPEN_FRAMES:
                self.m_age, self.m_state = self.OPEN_FRAMES, self.OPEN
        elif self.m_state == self.CLOSING:
            self.m_age -= 1
            if self.m_age < 0:
                self.m_age, self.m_state = 0, self.HIDDEN
        elif self.m_state == self.OPEN:
            self._run(pressed)
        return self.m_sounds

    def _run(self, pressed):
        if self.m_mode == self.CHOICE:
            self._choose(pressed)
        elif self.m_mode == self.TIMED:
            self.m_time += 1
            if self.m_time > 120 or 'confirm' in pressed:
                self.m_time, self.m_mode = 0, 0
                self.m_sounds.append(CONFIRM)
        elif self.m_mode == self.CONFIRMED:
            self.m_icon.update()
            if 'confirm' in pressed:
                self.m_mode = 0
                self.m_icon.show(False)
                self.m_sounds.append(CONFIRM)
        elif self.m_mode == self.CANCELLED:
            self.m_icon.update()
            if 'cancel' in pressed:
                self.m_mode = 0
                self.m_sounds.append(CANCEL)
            elif 'select' in pressed and self.m_hint:
                self.m_mode, self.m_loading = 0, True
                self.m_sounds.append(CONFIRM)

    def _choose(self, pressed):
        if self.m_picked:
            self.m_mode = 0             # the answer counts one frame later
            return
        self.m_sway = _follow((0.0, 3.0, -3.0, 0.0), (0.0, 10.0, 30.0, 40.0),
                              float(self.m_sway_age))
        self.m_sway_age += 1
        if self.m_sway_age > 40:
            self.m_sway_age = 0
        if 'confirm' in pressed:
            if self.m_choice in self.m_disabled:
                self.m_sounds.append(DENIED)
                return
            self.m_picked = True
            self.m_sounds.append(CONFIRM)
        elif 'cancel' in pressed:
            self.m_cancelled = self.m_picked = True
            self.m_choice = self.m_default
            self.m_sounds.append(CANCEL)
        elif 'up' in pressed or 'down' in pressed:
            moved = min(len(self.m_choices) - 1, max(
                0, self.m_choice + (-1 if 'up' in pressed else 1)))
            if moved != self.m_choice:
                self.m_choice = moved
                self.m_sounds.append(CURSOR)

    def _frame(self, out):
        """Nine pieces that grow from the middle (0x346930)."""
        grown = self.m_age / 10
        left, top = 256.0 - 240.0 * grown, 362.0 - 68.0 * grown
        right, bottom = left + 472.0 * grown, top + 128.0 * grown
        row, across, down = 24 * self.m_player, 464.0 * grown, 120.0 * grown
        for x, y, z, column, line, size, scale in (
                (left, top, 152.0, 64, 0, 8, (1.0, 1.0)),
                (right, top, 152.0, 80, 0, 8, (1.0, 1.0)),
                (left, bottom, 152.0, 64, 16, 8, (1.0, 1.0)),
                (right, bottom, 152.0, 80, 16, 8, (1.0, 1.0)),
                (left, top + 8.0, 151.0, 64, 8, 8, (1.0, down / 8.0)),
                (right, top + 8.0, 151.0, 80, 8, 8, (1.0, down / 8.0)),
                (left + 8.0, top, 151.0, 72, 0, 8, (across / 8.0, 1.0)),
                (left + 8.0, bottom, 151.0, 72, 16, 8, (across / 8.0, 1.0)),
                (left + 8.0, top + 8.0, 150.0, 72, 8, 1, (across, down))):
            source = (column, row + line, column + size, row + line + size)
            out.append(sprite('window', x, y, z, source, scale=scale))

    def draw(self, out):
        if self.m_state == self.HIDDEN:
            return
        self._frame(out)
        if self.m_state != self.OPEN:
            return
        if self.m_mode == self.CHOICE and self.m_choices:
            # A question without a "no" is left with no line at all: the
            # arrow is then below the screen for a frame.
            line = (self.m_choices[self.m_choice] if self.m_choice >= 0
                    else 8)
            out.append(sprite('window', 25.0 + self.m_sway,
                              306.0 + self.LINE * line, 151.0,
                              (16, 48, 31, 63)))
        if self.m_mode in (self.TIMED, self.CONFIRMED):
            self.m_icon.draw(out, 470.0, self.m_icon_y, 151.0)
        for index, text in enumerate(self.m_lines):
            out.append(('text', 43.8 if index in self.m_choices else 25.0,
                        306.0 + self.LINE * index, 0.75, text,
                        self._color(index)))
        if self.m_hint:
            x, hint = LOAD_HINTS[builds.current()]
            out.append(('text', x, 408.0, 0.53, hint, WHITE))

    def _color(self, index):
        if index in self.m_choices and (
                self.m_choices.index(index) in self.m_disabled):
            return (0.5, 0.5, 0.5, 1.0)
        return self.m_colors.get(index, WHITE)


class c_heading:
    """The title that slides in at the top left (0x342D90)."""

    HIDDEN, ARRIVING, SHOWN, LEAVING = range(4)

    def __init__(self, texture, kind):
        self.m_texture, self.m_kind = texture, kind
        self.m_state, self.m_age, self.m_x = self.HIDDEN, 0, -256.0

    def open(self):
        if self.m_state == self.HIDDEN:
            self.m_state, self.m_age = self.ARRIVING, 0

    def close(self):
        if self.m_state in (self.ARRIVING, self.SHOWN):
            self.m_state = self.LEAVING

    def is_open(self):
        return self.m_state == self.SHOWN

    def is_closed(self):
        return self.m_state == self.HIDDEN

    def update(self):
        if self.m_state not in (self.ARRIVING, self.LEAVING):
            return
        self.m_x = _follow((-256.0, 0.0), (0.0, 10.0), float(self.m_age))
        if self.m_state == self.ARRIVING:
            if self.m_age > 10:
                self.m_state = self.SHOWN
            else:
                self.m_age += 1
        elif self.m_age < 0:
            self.m_state = self.HIDDEN
        else:
            self.m_age -= 1

    def draw(self, out):
        if self.m_state == self.HIDDEN:
            return
        if self.m_kind == 5:            # two halves, one above the other
            pieces = ((0.0, 0, 0, 128), (128.0, 0, 48, 128))
        else:
            pieces = ((0.0, 0, 48 * self.m_kind, 256),)
        for x, left, top, width in pieces:
            out.append(sprite(self.m_texture, self.m_x + x, 16.0, 10.0,
                              (left, top, left + width, top + 48)))


class c_corner_cursor:
    """Four corners and a small sign around the chosen card (0x351C00)."""

    OFF, ARRIVING, CHOOSING, LEAVING, IDLE, STILL = range(6)
    TURN_FRAMES, BURST_FRAMES = 25, 15

    def __init__(self, texture, flash, burst, reach, position, zoom, turns,
                 kind=0, sign_offset=0.0):
        self.m_texture, self.m_flash, self.m_burst = texture, flash, burst
        self.m_reach, self.m_position = reach, position
        self.m_zoom, self.m_turns = zoom, turns
        self.m_kind, self.m_sign_offset = kind, sign_offset
        self.m_player = kind            # stays when the look changes
        self.m_state, self.m_age = self.OFF, 0
        self.m_burst_age, self.m_glow = self.BURST_FRAMES, 1.0
        self.m_scale = self.m_alpha = 0.0
        self.m_angle = self.m_spread = 0.0
        self.m_placed, self.m_burst_at = None, position[:2]
        self.m_flash_scale = ((40.0 + 2.0 * reach[0]) / 64.0,
                              (38.0 + 2.0 * reach[1]) / 64.0)

    def set(self, state):
        """Ask for another state; returns the sounds (0x352930)."""
        old = self.m_state
        if state == old:
            return []
        if state == self.ARRIVING:
            if old in (self.CHOOSING, self.IDLE, self.STILL):
                return []
            self.m_state, self.m_age = state, 0
            return [TURN]
        if state == self.LEAVING:
            if old == self.OFF:
                return []
            self.m_state, self.m_age = state, self.TURN_FRAMES
            return [TURN]
        if old in (self.OFF, self.ARRIVING, self.LEAVING):
            return []
        if state == self.CHOOSING:
            self.m_burst_age = 0
            if self.m_placed:
                self.m_burst_at = self.m_placed[0][:2]
        self.m_state, self.m_age = state, 0
        return []

    def busy(self):
        return self.m_state not in (self.OFF, self.STILL)

    def update(self):
        self.m_burst_age = min(self.m_burst_age + 1, self.BURST_FRAMES)
        if self.m_placed:
            self.m_burst_at = self.m_placed[0][:2]
        if self.m_state == self.OFF:
            return
        if self.m_state in (self.ARRIVING, self.LEAVING):
            self._turn()
        elif self.m_state == self.CHOOSING:
            self.m_spread = _follow((0.0, 10.0, 0.0), (0.0, 5.0, 10.0),
                                    float(self.m_age))
            self.m_glow = _follow((1.0, 1.0, 0.0), (0.0, 5.0, 10.0),
                                  float(self.m_age))
            self.m_age += 1
            if self.m_age > 10 and self.m_burst_age >= self.BURST_FRAMES:
                self.m_state, self.m_age = self.STILL, 0
        elif self.m_state == self.IDLE:
            self.m_spread = _follow((0.0, 10.0, 0.0), (0.0, 30.0, 60.0),
                                    float(self.m_age))
            self.m_age += 1
            if self.m_age > 60:
                self.m_age = 0
        self.m_placed = (self.m_position, self.m_scale, self.m_alpha,
                         self.m_angle, self.m_spread)

    def _turn(self):
        span, age = (0.0, float(self.TURN_FRAMES)), float(self.m_age)
        self.m_scale = _follow((self.m_zoom, 1.0), span, age)
        self.m_alpha = _follow((0.0, 1.0), span, age)
        self.m_angle = _follow((math.pi * self.m_turns, 0.0), span, age)
        self.m_spread = 0.0
        if self.m_state == self.ARRIVING:
            self.m_age += 1
            if self.m_age > self.TURN_FRAMES:
                self.m_state = self.STILL
        else:
            self.m_age -= 1
            if self.m_age < 0:
                self.m_state = self.OFF

    def draw(self, out):
        if self.m_state == self.OFF:
            return
        x, y, z = self.m_placed[0] if self.m_placed else self.m_position
        across, down = self.m_reach
        if self.m_state == self.CHOOSING:
            out.append(sprite(
                self.m_flash, x + 1.0, y, z + 3.0, (0, 0, 64, 64),
                (1.0, 1.0, 1.0, self.m_glow), self.m_flash_scale,
                anchor=CENTRE))
            if self.m_burst_age < self.BURST_FRAMES:
                times, age = (0.0, 7.5, 15.0), float(self.m_burst_age)
                scale = _follow((0.0, 1.0, 3.0), times, age)
                left, top = self.m_burst_at
                out.append(sprite(
                    self.m_burst, left - 64.0 * scale, top - 64.0 * scale,
                    z + 4.0,
                    (0, 0, 128, 128),
                    (1.0, 1.0, 1.0, _follow((1.0, 0.7, 0.0), times, age)),
                    (scale, scale)))
        first = 20 * self.m_kind
        corners = ((-0.75, 0, 18, first, first + 19, 8),
                   (-0.25, 18, 0, first, first + 19, 6),
                   (0.75, 0, 18, first + 19, first, 3),
                   (0.25, 18, 0, first + 19, first, 1))
        sign = (19, 18 * self.m_kind, 54, 18 * self.m_kind + 18)
        if self.m_placed is None:       # shown before its first update
            for _corner, left, right, upper, lower, anchor in corners:
                out.append(sprite(self.m_texture, -100.0, -100.0, 0.0,
                                  (left, upper, right, lower), anchor=anchor))
            out.append(sprite(self.m_texture, -100.0, -100.0, 0.0, sign))
            return
        scale, alpha, angle, spread = self.m_placed[1:]
        color = (1.0, 1.0, 1.0, alpha)
        for corner, left, right, upper, lower, anchor in corners:
            turn = angle + math.pi * corner
            out.append(sprite(
                self.m_texture, x + scale * (across + spread) * math.cos(turn),
                y + scale * (down + spread) * math.sin(turn),
                z + (self.m_player == 0),
                (left, upper, right, lower), color, (scale, scale), -angle,
                anchor))
        side = down if self.m_player == 1 else -down
        out.append(sprite(
            self.m_texture, x - 17.0, y + scale * side + self.m_sign_offset,
            z + 2.0, sign, color))


def skill_icons(card, places):
    """Texture and corner of the picture in each skill place (0x2C7A50)."""
    used = []
    own = OWN_ICONS.get(card.fighter, ())
    for value, count, icons, texture in (
            (card.own_skills, 8, own, 'custom35'),
            (card.other_skill, 8, OTHER_ICONS, 'custom35'),
            (card.first_skills, 32, FIRST_ICONS, 'custom35'),
            (card.second_skills, 16, SECOND_ICONS, 'custom34'),
            (card.third_skills, 32, THIRD_ICONS, 'custom34'),
            (card.fourth_skills, 32, THIRD_ICONS, 'custom34')):
        for bit in range(count):
            if value >> bit & 1:
                late = icons is THIRD_ICONS and bit >= 12
                used.append(('custom35' if late else texture,
                             icons[bit] if bit < len(icons) else EMPTY_ICON))
    used += [('custom35', FREE_SLOT if index < card.rank else SPENT_SLOT)
             for index in range(places - len(used))]
    return used[:places]


def _icons(out, card, x, y, z, places, chosen=-1, alpha=1.0):
    """The skill pictures in two rows of four.

    The longest trees and two inherited skills make nine. The original has no
    place for that one and draws it at the corner.
    """
    for index, (texture, (left, top)) in enumerate(skill_icons(card, places)):
        row, column = divmod(index, 4)
        across, down = ((60.0 + 25.0 * column, 25.0 * row)
                        if index < SKILL_PLACES else (0.0, 0.0))
        out.append(sprite(texture, x + across, y + down, z,
                          (left, top, left + 24, top + 24),
                          (1.0, 1.0, float(index != chosen), alpha)))


class c_card_panel:
    """One card: face, name, power, rank, skills and Dragon Balls (0x347570)."""

    WIDTH, HEIGHT = 152.0, 112.0

    def __init__(self, x, y, z=20.0):
        self.m_x, self.m_y, self.m_z = x, y, z
        self.m_card, self.m_save, self.m_number = EMPTY_CARD, 0, 0
        self.m_glow = 0
        self.m_skill = -1               # the skill that is marked, if any
        self.m_forgotten = False        # name and skills are gone already
        self.m_plain = False            # show an empty card in one piece
        self.m_alpha = 1.0              # an erased card fades away

    def set(self, card, save, number):
        self.m_card, self.m_save, self.m_number = card, save, number
        self.m_forgotten = False

    def visible(self):
        return (-152.0 <= self.m_x <= 512.0 and -112.0 <= self.m_y <= 448.0)

    def draw(self, out, fade=0.0):
        if not self.visible():
            return
        if self.m_card.valid:
            self._filled(out, fade)
        else:
            self._blank(out)

    def _part(self, out, texture, x, y, z, left, top, width, height,
              color=WHITE, scale=(1.0, 1.0)):
        if self.m_alpha != 1.0:
            color = *color[:3], color[3] * self.m_alpha
        out.append(sprite(
            texture, self.m_x + x, self.m_y + y, self.m_z + z,
            (left, top, left + width, top + height), color, scale))

    def _badge(self, out, z, color=WHITE):
        if self.m_card.level < YOUNG_LEVEL:
            self._part(out, 'custom38', -10.0, -10.0, z, 114, 224, 35, 29,
                       color)
        else:
            self._part(out, 'custom38', 3.0, 4.0, z, 153, 236, 18, 18, color)

    def _filled(self, out, fade):
        card = self.m_card
        self._part(out, 'custom38', 0.0, 0.0, 0.0,
                   0, 112 * bool(self.m_save), 152, 112)
        self._badge(out, 4.5)
        texture, left, top = FACES[card.fighter]
        self._part(out, texture, 4.0, 39.0, 1.0, left, top, 34, 51)
        number = '%d' % self.m_number
        tens = (6 * int(number[0]), 6) if len(number) > 1 else (0, 0)
        ones = 6 * int(number[1] if len(number) > 1 else number[0])
        for index, (left, width) in enumerate((
                tens, (ones, 6), (60, 6), (18, 6), (0, 6))):
            self._part(out, 'custom38', 6.0 + 6.0 * index, 91.0, 1.0,
                       left, 233, width, 17 if width else 0)
        self._power(out, card.power)
        self._rank(out, card)
        self._balls(out, card.balls)
        places = card.slots()
        if self.m_forgotten:
            card, places = EMPTY_CARD, 6
        _icons(out, card, self.m_x - 14.0, self.m_y + 41.0, self.m_z + 1.0,
               places, self.m_skill, self.m_alpha)
        # One wide letter or two others at a time; an odd one is left out.
        name = card.name.encode('cp932')
        for index in range(0, len(name) - 1, 2):
            out.append(('text', self.m_x + 19.0 + 8.0 * index, self.m_y + 5.0,
                        0.75, name[index:index + 2].decode('cp932'),
                        (0.48828125, 0.37890625, 0.27734375,
                         int(127 * self.m_alpha) / 127 * (1.0 - fade))))

    def _power(self, out, power):
        """Twelve digits with commas; leading places stay empty."""
        text = '%s' % power
        columns, started = [], False
        for index in range(POWER_DIGITS):
            place = POWER_DIGITS - 1 - index
            started = started or place < len(text)
            columns.append(9 * int(text[-1 - place]) if started else None)
            if place and place % 3 == 0:
                columns.append(90 if started else None)
        for index, left in enumerate(columns):
            self._part(out, 'custom38', 10.0 + 9.0 * index, 21.0, 1.0,
                       left or 0, 224, *((9, 9) if left is not None
                                         else (0, 0)))

    def _rank(self, out, card):
        last = len(RANK_COLORS) - 1
        color = RANK_COLORS[min(card.rank + 1, last)]
        if self.m_alpha != 1.0:         # shows even a colour without alpha
            color = *color[:3], 1.0
        if card.rank > 0 and not self.m_forgotten:
            self._part(out, 'custom38', 43.0, 32.0, 1.1, 99, 224, 1, 8,
                       RANK_COLORS[min(card.rank, last)], (100.0, 1.0))
        done = min(1.0, card.points / card.needed())
        self._part(out, 'custom38', 43.0, 32.0, 1.2, 99, 224, 1, 8,
                   color, (100.0 * done, 1.0))

    def _balls(self, out, balls):
        self.m_glow += 1
        if self.m_glow > 120:
            self.m_glow = 0
        shine = 0.5 * math.sin(math.pi * (self.m_glow / 120))
        for index, (left, top) in enumerate(BALLS):
            size = 15 if balls >> index & 1 else 0
            self._part(out, 'custom38', 40.0 + 15.0 * index, 92.0, 1.0,
                       left if size else 152, top if size else 204, size, size)
            if balls == ALL_BALLS:
                self._part(out, 'custom38', 36.0 + 15.0 * index, 90.0, 2.0,
                           173, 234, 22, 22, (1.0, 1.0, 1.0, shine))

    def _blank(self, out):
        if self.m_plain:
            self._part(out, 'custom40', 0.0, 0.0, 3.1, 0, 143, 152, 113)
            return
        for x, y, left, top, width, height, scale in (
                (0.0, 0.0, 0, 143, 152, 32, (1.0, 1.0)),
                (0.0, 32.0, 0, 175, 4, 79, (1.0, 1.0)),
                (150.0, 32.0, 150, 175, 4, 79, (1.0, 1.0)),
                (0.0, 81.0, 0, 224, 152, 32, (1.0, 1.0)),
                (4.0, 32.0, 10, 153, 1, 1, (147.0, 49.0))):
            self._part(out, 'custom40', x, y, 3.1, left, top, width, height,
                       scale=scale)

    def shade(self, out):
        """Darken a card that cannot be chosen (0x349B80)."""
        color = (0.0, 0.0, 0.0, 0.5)
        for x, y, flip, angle in (
                (4.0, 4.0, False, 0.0), (148.0, 4.0, True, 0.0),
                (4.0, 108.0, False, 0.5 * math.pi),
                (148.0, 108.0, True, -0.5 * math.pi)):
            left, right = (90, 82) if flip else (82, 90)
            out.append(sprite(
                'custom38', self.m_x + x, self.m_y + y, self.m_z + 5.0,
                (left, 234, right, 242), color, angle=angle, anchor=CENTRE))
        for x, y, scale in ((8.0, 0.0, (136.0, 8.0)), (8.0, 104.0, (136.0, 8.0)),
                            (0.0, 8.0, (152.0, 96.0))):
            self._part(out, 'custom38', x, y, 3.0, 90, 233, 1, 1, color, scale)
        if self.m_card.valid:
            self._badge(out, 5.5, (0.5, 0.5, 0.5, 1.0))


class c_card_row:
    """The sideways list: one card in the middle, its neighbours beside it."""

    (HIDDEN, OPENING, RUNNING, SCROLLING, CHOSEN, CLOSING, NARROWING, WIDENING,
     ERASING, LEAVING, DONE) = range(11)
    LEFT, CARD_ALLOWED, CARD_REFUSED, LOADING = 'cancel', 'card', 'none', 'load'
    PLACES = (-144.0, 16.0, 176.0, 336.0, 496.0)
    Y = 173.0

    def __init__(self, cards, need_balls=False):
        self.m_need_balls, self.m_allow_load = need_balls, True
        self.m_not_like = None          # neither this fighter nor young cards
        self.m_remembered = None
        self.m_panels = [c_card_panel(512.0, self.Y) for _ in self.PLACES]
        self.m_cursor = c_corner_cursor(
            'custom22', 'custom24', 'custom43', (90.0, 60.0),
            (252.0, 228.0, 40.0), 3.0, 3.0, sign_offset=-10.0)
        self.m_bar, self.m_marker, self.m_arrow_age = 1.0, 0, 2
        self.m_narrow = self.m_steps = 0
        self.m_sounds = []
        self.reset(cards)

    def reset(self, cards, others=(), newest=False):
        """Rebuild the list from the saved cards (0x340CA0, 0x341C70).

        `others` are the cards of the save in the second slot. After a save was
        read, the list starts at its `newest` card.
        """
        self.m_cards = [
            (card, index + 1, save) for save, held in enumerate((cards, others))
            for index, card in enumerate(held[:CARDS_PER_SAVE]) if card.valid]
        self.m_count = len(self.m_cards)
        if newest:
            self.m_remembered = (self.m_cards[-1][1:] if self.m_cards
                                 else None)
        self.m_cards += [(EMPTY_CARD, 0, 0)] * (3 - self.m_count)
        self._find()
        self.m_state, self.m_age, self.m_moved = self.HIDDEN, 0, 0
        self.m_result, self.m_step = self.CARD_REFUSED, 1
        self._refresh()

    def _find(self):
        self.m_index = next(
            (index for index, entry in enumerate(self.m_cards)
             if entry[0].valid and entry[1:] == self.m_remembered), 0)

    def _refresh(self):
        for offset, panel in enumerate(self.m_panels):
            card, number, save = self.m_cards[
                (self.m_index + offset - 2) % len(self.m_cards)]
            panel.set(card, save, number)

    def card(self):
        return self.m_cards[self.m_index][0]

    def place(self):
        """The number and the save of the card in the middle."""
        return self.m_cards[self.m_index][1:]

    def open(self):
        if self.m_state in (self.HIDDEN, self.OPENING, self.CLOSING):
            self.m_sounds += [SLIDE, *self.m_cursor.set(
                c_corner_cursor.ARRIVING)]
            self.m_state = self.OPENING
            for panel in self.m_panels:
                panel.m_y = 552.0

    def close(self):
        if self.m_state not in (self.HIDDEN, self.CLOSING):
            self.m_sounds += [SLIDE, *self.m_cursor.set(
                c_corner_cursor.LEAVING)]
            self.m_state = self.CLOSING

    def narrow(self, back=False):
        """Send the neighbours away, or bring them `back` (0x341150)."""
        state = self.WIDENING if back else self.NARROWING
        if self.m_state not in (self.HIDDEN, state):
            self.m_sounds += [SLIDE, *self.m_cursor.set(
                c_corner_cursor.LEAVING)]
            self.m_state = state

    def erase(self):
        """Let the last card fade (0x3411C0)."""
        if self.m_state != self.HIDDEN:
            self.m_state, self.m_steps = self.ERASING, 0

    def leave(self):
        """Let the last card go to the right (0x3411E0)."""
        if self.m_state != self.HIDDEN:
            self.m_state, self.m_steps = self.LEAVING, 0

    def is_open(self):
        return self.m_state not in (self.HIDDEN, self.OPENING, self.DONE)

    def is_closed(self):
        return self.m_state == self.HIDDEN

    def busy(self):
        return self.m_state not in (self.HIDDEN, self.DONE)

    def update(self, pressed):
        """Advance one frame; `open` and `close` add to `m_sounds` later."""
        self.m_sounds = []
        self.m_cursor.update()
        if self.m_state == self.OPENING:
            if self._slide(1):
                self.m_cursor.set(c_corner_cursor.IDLE)
                self.m_state = self.RUNNING
            else:
                self.m_age += 1
        elif self.m_state == self.RUNNING:
            self._run(pressed)
        elif self.m_state == self.SCROLLING:
            self._scroll()
        elif self.m_state == self.CHOSEN:
            if not self.m_cursor.busy():
                self.m_state = self.DONE
        elif self.m_state == self.CLOSING:
            self.m_age -= 1
            if self._slide(0):
                self.m_state, self.m_age = self.HIDDEN, 0
        elif self.m_state in (self.NARROWING, self.WIDENING):
            self._part_with_neighbours()
        elif self.m_state == self.ERASING:
            self._erase()
        elif self.m_state == self.LEAVING:
            self.m_steps += 1
            self.m_panels[2].m_x += 32.0
            if self.m_steps >= 10:
                self.m_state = self.HIDDEN
        return self.m_sounds

    def _part_with_neighbours(self):
        """Only the chosen card stays, without the strip (0x366770)."""
        sign = 1 if self.m_state == self.NARROWING else -1
        self.m_narrow += sign
        if 0 < self.m_narrow < 11:
            self.m_bar = min(120.0, max(0.0, self.m_bar - 12.0 * sign))
            self.m_panels[1].m_x -= 21.0 * sign
            self.m_panels[3].m_x += 21.0 * sign
        if self.m_cursor.busy():
            return
        if sign > 0 and self.m_narrow > 15:
            self.m_cursor.set(c_corner_cursor.IDLE)
            self.m_state = self.DONE
        elif sign < 0 and self.m_narrow < 0:
            self.m_narrow, self.m_state = 0, self.DONE

    def _erase(self):
        """0x366910."""
        self.m_steps += 1
        panel = self.m_panels[2]
        panel.m_y -= 2.0
        panel.m_alpha = _single((60 - self.m_steps) / 60)
        if self.m_steps >= 60:
            panel.m_alpha, self.m_state = 1.0, self.HIDDEN

    def _slide(self, opening):
        """The strip opens first, then the cards arrive (0x366530)."""
        age = self.m_age
        if age <= 0:
            for panel in self.m_panels:
                panel.m_x = 512.0
        elif age < 5:
            step = 24.0 if opening else -24.0
            self.m_bar = min(120.0, max(0.0, self.m_bar + step))
        if age >= 5:
            for index, panel in enumerate(self.m_panels):
                panel.m_y, step = self.Y, 160.0 * (4 - index) / 10.0
                if opening:
                    panel.m_x = max(self.PLACES[index], panel.m_x - step)
                else:
                    panel.m_x = min(512.0, panel.m_x + step)
        if self.m_cursor.busy():
            return False
        if opening:
            return age > 15
        return age < 0

    def _scroll(self):
        for panel in self.m_panels:
            panel.m_x -= 32.0 * self.m_step
        self.m_moved += 1
        if self.m_moved > 5:
            self.m_index = (self.m_index + self.m_step) % len(self.m_cards)
            for panel, x in zip(self.m_panels, self.PLACES):
                panel.m_x = x
            self._refresh()
            self.m_moved, self.m_state = 0, self.RUNNING

    def _run(self, pressed):
        if self.m_count > 0:
            self.m_arrow_age = (self.m_arrow_age + 1
                                if self.m_arrow_age <= 60 else 0)
        else:
            self.m_marker = self.m_marker + 1 if self.m_marker < 60 else 0
        for name, step in (('right', 1), ('left', -1)):
            if name in pressed:
                if self.m_count > 0:
                    self.m_sounds.append(SLIDE)
                    self.m_state, self.m_step = self.SCROLLING, step
                return
        if 'confirm' in pressed:
            if self._allowed():
                if self.m_not_like is None:
                    self.m_remembered = self.place()
                self.m_sounds += [CHOSEN, *self.m_cursor.set(
                    c_corner_cursor.CHOOSING)]
                self.m_state, self.m_result = self.CHOSEN, self.CARD_ALLOWED
            else:
                self.m_sounds.append(DENIED)
        elif 'cancel' in pressed:
            self.close()
            self.m_result = self.LEFT
        elif 'select' in pressed and self.m_allow_load:
            self.close()
            self.m_result = self.LOADING

    def _allowed(self):
        """0x341940: the card exists and has what this screen asks for."""
        return self.card().valid and not self._unfit(self.card())

    def _unfit(self, card):
        return (self.m_need_balls and card.balls != ALL_BALLS or
                self.m_not_like is not None and (
                    card.fighter == self.m_not_like or
                    card.level < YOUNG_LEVEL))

    def draw(self, out, fade=0.0):
        if self.m_state == self.HIDDEN:
            return
        if self.m_count > 0:
            self._draw_cards(out, fade)
        out.append(sprite('custom40', 0.0, 228.0 - 0.5 * self.m_bar, 4.0,
                          (56, 52, 57, 53),
                          (0.19140625, 0.20703125, 0.4375, 0.796875),
                          (512.0, self.m_bar)))
        if self.m_count == 0 and self.m_age >= 15:
            if self.m_marker > 30:
                out.append(sprite('custom25', 360.0, 216.0, 5.0,
                                  (230, 99, 231, 100), scale=(24.0, 24.0)))
            out.append(('text', 160.0, 216.0, 1.0, NO_DATA, WHITE))

    def _draw_cards(self, out, fade):
        self.m_cursor.draw(out)
        for index, panel in enumerate(self.m_panels):
            if self.m_state != self.SCROLLING and index in (0, 4):
                continue
            panel.draw(out, fade)
            if self._unfit(panel.m_card):
                panel.shade(out)
        if self.m_state != self.RUNNING:
            return
        times, age = (0.0, 30.0, 60.0), float(self.m_arrow_age - 1)
        reach = _follow((0.0, 20.0, 0.0), times, age)
        scale = _follow((0.75, 1.0, 0.75), times, age)
        for x, angle in ((26.0 - reach, 0.0), (487.0 + reach, math.pi)):
            out.append(sprite('custom40', x, 211.0, 30.0, (0, 19, 37, 50),
                              scale=(scale, scale), angle=angle,
                              anchor=CENTRE))


class c_card_background:
    """Two pictures: one rolls up behind the other (0x2C1580)."""

    def __init__(self):
        self.m_age = 0

    def draw(self, out):
        """Every drawn frame moves it on by one step."""
        for index in range(2):
            out.append(sprite(
                'custom37', 0.0,
                447.0 * index - 0.41481481 * self.m_age, 0.0,
                (0, 0, 512, 448)))
        out.append(sprite('custom36', 0.0, 0.0, 0.0, (0, 0, 512, 512)))
        self.m_age = self.m_age + 1 if self.m_age + 1 < 1080 else 0
