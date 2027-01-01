"""The large sheet of one card and the name entry (EU beta).

`c_card_sheet` (0x3559D0) slides in from the right with everything a card
holds; `c_name_entry` (0x352E70) is the keyboard inside the card frame.
"""
import math

from arika.formats import builds
from arika.screens.native_card_data import (
    ALL_BALLS, RANK_COLORS, YOUNG_LEVEL)
from arika.screens.native_card_frame import (
    BROWN, c_ring, c_side_pointer, skill_keys, skills_of)
from arika.screens.native_cards import (
    CANCEL, CONFIRM, CURSOR, DENIED, _single, skill_icons)
from arika.screens.native_customize_data import (
    COSTUME_COLORS, COSTUME_PLACES, KEYBOARD_RECTS, KEYBOARDS, NAME_LETTERS,
    REFUSED_NAMES, SHEET_LINES)
from arika.screens.native_options_data import WHITE
from arika.screens.native_options_menu import CENTRE, _follow, sprite
from arika.screens.native_select import text_width
from arika.screens.native_select_data import RATINGS

GAUGE_STOP, GAUGE_DRAIN = (7, 4), (7, 16)
ARROW_SOUNDS = ((7, 3), (8, 1))
SWING = (0.0, 1.2, 0.8, 1.1, 0.9, 1.05, 0.95, 1.0)


class c_card_sheet:
    """Everything about one card on a tall sheet (0x355BE0)."""

    HIDDEN, OPENING, OPEN, CLOSING = range(4)
    REST, CARET, COLOR, SKILLS = range(4)
    ARROW, DRAIN, RING = 6, 7, 8
    Y, Z = 1.0, 2.0

    def __init__(self, player=0):
        self.m_player = player
        self.m_pointer, self.m_ring = c_side_pointer(2.0), c_ring()
        self.m_flash_at, self.m_flash_scale = (0.0, 0.0), 1.0
        self.reset()

    def reset(self):
        """0x356110."""
        self.m_card, self.m_x = None, 0.0
        self.m_state = self.m_age = self.m_mode = self.m_step = 0
        self.m_blink = self.m_glow = self.m_swing = 0
        self.m_index = self.m_color = 0
        self.m_target = 0.0             # where the falling gauge stops
        self.m_arrow = 0.0, 1.0         # its size and alpha
        self.m_flash = 0.0
        self.m_done, self.m_rank = 0.0, 0
        self.m_full, self.m_lines = False, ()
        self._place()

    def set(self, card):
        """Show another card (0x358090)."""
        self.m_card = card
        self.m_rank = card.rank
        self.m_done = min(1.0, card.points / card.needed())
        self.m_full = self.m_done >= 1.0 or card.rank > 0
        self.m_lines = builds.message(SHEET_LINES[self._advice()])

    def open(self):
        if self.m_state in (self.HIDDEN, self.CLOSING):
            self.m_state = self.OPENING

    def close(self):
        if self.m_state in (self.OPENING, self.OPEN):
            self.m_state = self.CLOSING

    def is_open(self):
        return self.m_state == self.OPEN

    def is_closed(self):
        return self.m_state == self.HIDDEN

    def run(self, mode):
        self.m_mode = mode

    def busy(self):
        return self.m_mode != self.REST

    def skill(self):
        """The skill under the pointer, or nothing."""
        skills = skills_of(self.m_card)
        return skills[self.m_index] if self.m_index < len(skills) else None

    def show_new(self, kind, number):
        """Prepare the ring around a skill that was just learned (0x356E50)."""
        keys = skill_keys(self.m_card)
        index = max((place for place, key in enumerate(keys)
                     if key == (kind, number)), default=0)
        self.m_ring_at = (self.m_x + 43.0 + 25.0 * index, 258.0, self.Z + 10.0)
        self._light(self.m_x + 28.0 + 25.0 * index, 242.0, 0.475)

    def _light(self, x, y, scale):
        """A flash that fades in ten frames (0x358690)."""
        self.m_flash_at = x, self.Y + y
        self.m_flash_scale, self.m_flash = scale, 1.0

    def _dim(self):
        self.m_flash = max(0.0, _single(self.m_flash - 0.1))

    def _place(self):
        self.m_x = float(int(_follow((512.0, 232.0, 252.0), (0.0, 8.0, 10.0),
                                     float(self.m_age))))

    def update(self, pressed):
        """Advance one frame; returns the sounds."""
        self.m_ring.update()
        self.m_glow += 1
        if self.m_glow > 120:
            self.m_glow = 0
        if self.m_state == self.OPENING:
            self.m_age += 1
            self._place()
            if self.m_age > 10:
                self.m_state = self.OPEN
        elif self.m_state == self.CLOSING:
            self.m_age -= 1
            self._place()
            if self.m_age < 0:
                self.m_state = self.HIDDEN
        elif self.m_state == self.OPEN and self.m_mode == self.CARET:
            self.m_blink += 1
            if self.m_blink > 60:
                self.m_blink = 0
        elif self.m_state == self.OPEN and self.m_mode != self.REST:
            sounds = []
            if {self.COLOR: self._pick_color, self.SKILLS: self._look,
                    self.ARROW: self._swing, self.DRAIN: self._drain,
                    self.RING: self._ring}[self.m_mode](pressed, sounds):
                self.m_step, self.m_mode = 0, self.REST
            return sounds
        return []

    def _pick_color(self, pressed, sounds):
        """Left and right among the costumes the card has (0x356360)."""
        pointer = self.m_pointer
        pointer.place(self.m_x + 35.0 + 21.0 * self.m_index, self.Y + 205.0)
        if self.m_step == 0:
            sounds += pointer.set(pointer.ARRIVING)
            pointer.m_scale = 1.0, 1.0
            self.m_index, self.m_step = self.m_color, 1
        elif self.m_step == 2:
            if 'right' in pressed or 'left' in pressed:
                sounds.append(CURSOR)
                step = 1 if 'right' in pressed else -1
                self.m_index = next(
                    ((self.m_index + step * far) % 10 for far in range(1, 11)
                     if self.m_card.colors >>
                     (self.m_index + step * far) % 10 & 1), 0)
            elif 'confirm' in pressed:
                self.m_color = self.m_index
                sounds += [*pointer.set(pointer.CHOOSING), CONFIRM]
                self._light(self.m_x + 23.0 + 21.0 * self.m_index, 193.0,
                            0.375)
                self.m_step = 3
            elif 'cancel' in pressed:
                sounds += [*pointer.set(pointer.LEAVING), CANCEL]
                self.m_step = 4
        else:
            if self.m_step == 3:
                self._dim()
            if not pointer.busy():
                if self.m_step == 4:
                    return True
                if self.m_step == 3:
                    self.m_flash = 0.0
                sounds += pointer.set(pointer.SWAYING if self.m_step == 1
                                      else pointer.LEAVING)
                self.m_step += 1
        pointer.update()
        return False

    def _look(self, pressed, sounds):
        """Left and right through the skills (0x356670)."""
        pointer = self.m_pointer
        if self.m_step == 0:
            sounds += pointer.set(pointer.ARRIVING)
            pointer.m_scale = 1.0, 1.5
            self.m_index, self.m_step = 0, 1
        elif self.m_step == 2:
            count = self.m_card.slots()
            if 'right' in pressed or 'left' in pressed:
                sounds.append(CURSOR)
                self.m_index += 1 if 'right' in pressed else -1
                if not 0 <= self.m_index < count:
                    self.m_index = 0 if self.m_index > 0 else count - 1
            if 'cancel' in pressed:
                sounds += pointer.set(pointer.LEAVING)
                self.m_step = 3
        elif not pointer.busy():
            if self.m_step == 3:
                return True
            sounds += pointer.set(pointer.SWAYING)
            self.m_step = 2
        pointer.place(self.m_x + 43.0 + 25.0 * self.m_index, self.Y + 257.0)
        pointer.update()
        return False

    def _swing(self, _pressed, sounds):
        """A large arrow bounces over the gauge (0x3568C0)."""
        if self.m_step == 0:
            sounds += ARROW_SOUNDS
            self.m_step = 1
        age = float(self.m_swing)
        self.m_arrow = (
            _follow(SWING, tuple(map(float, range(0, 16, 2))), age),
            _follow((1.0, 0.0), (74.0, 89.0), age))
        if self.m_swing > 89:
            sounds.append(GAUGE_STOP)
            self.m_swing = 0
            return True
        self.m_swing += 1
        return False

    def _drain(self, _pressed, sounds):
        """A skill costs one full gauge (0x356AD0)."""
        if self.m_step == 0:
            sounds.append(GAUGE_DRAIN)
            self.m_target, self.m_step = self.m_done, 1
        self.m_done = _single(self.m_done - _single(0.02))
        if self.m_step == 2:
            if self.m_done <= self.m_target:
                self.m_done = self.m_target
                return True
        elif self.m_done <= 0.0:
            spare = self.m_rank > 0
            self.m_rank = max(0, self.m_rank - 1)
            if self.m_target >= 1.0:
                self.m_done = self.m_target if spare else 0.0
                return True
            self.m_done, self.m_step = 1.0, 2
        return False

    def _ring(self, _pressed, sounds):
        """A ring around the new skill (0x356C50)."""
        if self.m_step == 0:
            sounds.append(GAUGE_STOP)
            self.m_ring.start(*self.m_ring_at)
            self.m_step = 1
        self._dim()
        if self.m_ring.busy():
            return False
        self.m_flash = 0.0
        return True

    def _part(self, out, texture, x, y, z, left, top, width, height,
              color=WHITE, scale=(1.0, 1.0)):
        out.append(sprite(
            texture, self.m_x + x, self.Y + y, self.Z + z,
            (left, top, left + width, top + height), color, scale))

    def draw(self, out, fade=0.0):
        if self.m_state == self.HIDDEN:
            return
        card, brown = self.m_card, (*BROWN, 1.0 - fade)
        self._part(out, 'custom44', 0.0, 0.0, 0.0,
                   256 * self.m_player, 0, 256, 440)
        if card:
            self._name(out, card.name, brown)
        self._number(out, card.power if card else 0, 236.0, 74.0, brown)
        if card and card.record:
            self._record(out, card, brown)
        if card and card.level >= YOUNG_LEVEL and self.m_full:
            out.append(('text', self.m_x + 99.0, self.Y + 152.0, 0.667,
                        'Inheritable Skill', brown))
            self._part(out, 'custom38', 227.0, 151.0, 1.0, 153, 236, 18, 18)
        self._colors(out, card)
        if card:
            for index, (texture, (left, top)) in enumerate(
                    skill_icons(card, card.slots())):
                self._part(out, texture, 31.0 + 25.0 * index, 244.0, 1.0,
                           left, top, 24, 24)
        self._gauge(out, card, brown)
        self._balls(out, card.balls if card else 0)
        self.m_pointer.draw(out, self.Z + 2.0)
        self.m_ring.draw(out)
        out.append(sprite(
            'custom24', *self.m_flash_at, self.Z + 3.0, (0, 0, 64, 64),
            (1.0, 1.0, 1.0, self.m_flash),
            (self.m_flash_scale, self.m_flash_scale)))

    def _name(self, out, name, color):
        """The name; the caret blinks behind it while it is typed."""
        out.append(('text', self.m_x + 97.0, self.Y + 46.0, 0.75, name, color))
        if (self.m_state != self.OPEN or self.m_mode != self.CARET or
                self.m_blink >= 30):
            return
        length = len(name.encode('cp932'))
        if length < 16:
            self._part(out, 'custom25', 97.0 + text_width(name, 0.75), 45.0,
                       1.0, 230, 99, 1, 1, color, (18.0, 18.0))
        for index in range(length // 2):
            self._part(out, 'custom25', 97.0 + 18.0 * index, 63.0, 1.0,
                       230, 99, 1, 1, color, (18.0, 1.0))

    def _number(self, out, number, x, y, color):
        """A number with commas that ends at `x` (0x357EB0)."""
        text = '{:,}'.format(number)
        for index, letter in enumerate(text):
            left, top = ((240, 197) if letter == ',' else
                         (192 + 12 * (int(letter) % 5),
                          230 if int(letter) >= 5 else 213))
            self._part(out, 'custom25', x + 9.0 * (index - len(text)), y, 1.0,
                       left, top, 12, 16, color)

    def _record(self, out, card, color):
        """Wins, losses and their rate (0x3573F0)."""
        games = card.wins + card.losses
        rate = int(card.wins / games * 100) if games > 0 else 0
        for number, x, y, sign, sign_left in (
                (card.wins, 151.0, 101.0, 153.0, 168),
                (card.losses, 224.0, 101.0, 226.0, 184),
                (rate, 224.0, 127.0, 226.0, 226)):
            self._number(out, number, x, y, color)
            self._part(out, 'custom25', sign, max(102.0, y), 1.0, sign_left,
                       197, 15, 16, color)

    def _colors(self, out, card):
        """One square for each costume of the fighter (0x3576D0)."""
        fighter = card.fighter if card else 0
        places = COSTUME_PLACES.get(fighter, 10) if fighter > 0 else 8
        for index in range(places):
            x, color, left, top = 25.0 + 21.0 * index, WHITE, 20, 51
            if fighter > 0 and card.colors >> index & 1:
                if index >= 8:
                    left, top = 47 + 20 * (index - 8), 123
                else:
                    value, left = COSTUME_COLORS[fighter][index], 0
                    color = *((value >> shift & 0xFF) / 255
                              for shift in (16, 8, 0)), 1.0
            self._part(out, 'custom40', x, 195.0, 1.0, left, top, 20, 20,
                       color)
            self._part(out, 'custom40', x, 195.0, 2.0, 87, 123, 20, 20)

    def _gauge(self, out, card, color):
        """How far the next skill is (0x357A20)."""
        last = len(RANK_COLORS) - 1
        self._part(out, 'custom25', 29.0, 299.0, 1.0, 152, 140, 1, 1,
                   scale=(200.0, 26.0))
        self._part(out, 'custom25', 29.0, 299.0, 2.0, 167, 140, 1, 26,
                   RANK_COLORS[min(self.m_rank, last)], (200.0, 1.0))
        self._part(out, 'custom25', 29.0, 299.0, 3.0, 167, 140, 1, 26,
                   RANK_COLORS[min(self.m_rank + 1, last)],
                   (200.0 * self.m_done, 1.0))
        if self.m_mode == self.ARROW:
            scale, alpha = self.m_arrow
            out.append(sprite(
                'custom29', self.m_x + 136.0, self.Y + 313.0, self.Z + 10.0,
                (0, 0, 180, 70),
                (1.0, 1.0, 1.0, alpha),
                (scale, scale), anchor=CENTRE))
        if card:
            for index, line in enumerate(self.m_lines):
                out.append(('text', self.m_x + 39.0,
                            self.Y + 329.0 + 17.0 * index, 0.667, line, color))

    def _advice(self):
        """The number of the text below the gauge (0x358090)."""
        full = self.m_full
        if self.m_card.level >= YOUNG_LEVEL:
            return 10 if full else 9 if self.m_done >= 0.75 else 8
        return 6 if full else 3 if self.m_done >= 0.75 else 4

    def _balls(self, out, balls):
        shine = 0.5 * math.sin(math.pi * (self.m_glow / 120))
        for index in range(7):
            if balls >> index & 1:
                self._part(out, 'custom40', 27.0 + 30.0 * index, 391.0, 1.0,
                           88 + 24 * index, 26, 24, 24)
            if balls == ALL_BALLS:
                self._part(out, 'custom40', 24.0 + 30.0 * index, 388.0, 2.0,
                           152, 210, 31, 31, (1.0, 1.0, 1.0, shine))


class c_name_entry:
    """The keyboard that a card is named with (0x352E70)."""

    HIDDEN, OPENING, TYPING, ENDING, LEAVING = range(5)
    SIDE, DELETE, END = 10, 4, 5

    def __init__(self, player=0, z=2.0):
        self.m_x, self.m_y, self.m_z = (7.0, 259.0)[player], 281.0, z
        self.m_pointer = c_side_pointer(5.0)
        self.m_fighter = 0
        self.reset()

    def reset(self):
        """0x353220."""
        self.m_text, self.m_case = '', 0
        self.m_column = self.m_row = 0
        self.m_state = self.m_age = 0
        self.m_running = self.m_nudge = False

    def set(self, name, fighter):
        """Start from as much of this name as fits (0x3532A0)."""
        self.m_text = name.encode('cp932')[:NAME_LETTERS].decode(
            'cp932', 'ignore')
        self.m_fighter = fighter
        if self._full():
            self.m_column, self.m_row = self.SIDE, self.END

    def _full(self):
        """A wide letter counts as two."""
        return len(self.m_text.encode('cp932')) >= NAME_LETTERS

    def start(self):
        if self.m_state == self.HIDDEN:
            self.m_state = self.OPENING
        self.m_running = True

    def leave(self):
        if self.m_state not in (self.HIDDEN, self.LEAVING):
            self.m_state = self.LEAVING
        self.m_running = False

    def shown(self):
        return self.m_running

    def gone(self):
        return not self.m_running

    def leaving(self):
        """Whether the name is settled (0x353760)."""
        return self.m_state == self.LEAVING

    def update(self, pressed):
        """Advance one frame; returns the sounds."""
        sounds, pointer = [], self.m_pointer
        pointer.update()
        self.m_nudge = False
        if self.m_state == self.OPENING:
            sounds += pointer.set(pointer.ARRIVING)
            self.m_age = min(10, self.m_age + 1)
            if self.m_age >= 10 and not pointer.busy():
                self.m_state = self.TYPING
                sounds += pointer.set(pointer.SWAYING)
        elif self.m_state == self.TYPING:
            if self._type(pressed, sounds):
                self.m_column, self.m_row = self.SIDE, self.END
                self.m_state, self.m_nudge = self.ENDING, True
                sounds += pointer.set(pointer.CHOOSING)
        elif self.m_state == self.ENDING:
            if not pointer.busy():
                sounds += pointer.set(pointer.LEAVING)
                self.m_state = self.LEAVING
        elif self.m_state == self.LEAVING:
            self.m_age = max(0, self.m_age - 1)
            if self.m_age <= 0 and not pointer.busy():
                self.m_state, self.m_running = self.HIDDEN, False
        return sounds

    def _type(self, pressed, sounds):
        """One frame of typing; true when the name is settled (0x353A50)."""
        if 'confirm' in pressed:
            if self.m_column < self.SIDE:
                self.m_text += KEYBOARDS[self.m_case][self.m_row][self.m_column]
                if self._full():
                    self.m_column, self.m_row = self.SIDE, self.END
            elif self.m_row < 2:
                self.m_case = self.m_row
                sounds.append(CONFIRM)
            elif self.m_row == self.END:
                if self.m_text not in REFUSED_NAMES:
                    self.m_text = self.m_text or RATINGS[self.m_fighter][0]
                    sounds.append(CONFIRM)
                    return True
                self.m_text = RATINGS[self.m_fighter][0]
                sounds.append(DENIED)
            elif self.m_row == self.DELETE:
                self.m_text = self.m_text[:-1]
                sounds.append(CONFIRM)
        elif 'cancel' in pressed and self.m_text:
            self.m_text = self.m_text[:-1]
            sounds.append(CANCEL)
        if self._move(pressed):
            sounds.append(CURSOR)
        return False

    def _move(self, pressed):
        """Four directions; a full name leaves only the last two keys."""
        full, moved = self._full(), False
        if 'left' in pressed:
            moved = True
            self.m_column = self.SIDE if full else max(0, self.m_column - 1)
        if 'right' in pressed:
            moved = True
            if not full and self.m_column == self.SIDE - 1:
                self.m_row = {2: 1, 3: 4}.get(self.m_row, self.m_row)
            self.m_column = self.SIDE if full else min(
                self.SIDE, self.m_column + 1)
        for name, step, edge in (('up', -1, self.DELETE), ('down', 1, 1)):
            if name not in pressed:
                continue
            moved = True
            if full:
                self.m_row = self.DELETE if step < 0 else self.END
            elif self.m_column == self.SIDE and self.m_row == edge:
                self.m_row = 1 if step < 0 else self.DELETE
            else:
                self.m_row = min(5, max(0, self.m_row + step))
        return moved

    def draw(self, out, fade=0.0):
        if self.m_state in (self.HIDDEN, self.OPENING):
            return
        shown = self.m_age / 10
        x, y = self.m_x + 10.0 - self.m_age, self.m_y + 44.0
        color = 1.0, 1.0, 1.0, shown
        out.append(sprite('custom30', x + 207.0, y, self.m_z,
                          (195, 0, 231, 102), color))
        out.append(sprite('custom28', x + 11.0, y, self.m_z,
                          KEYBOARD_RECTS[self.m_case], color))
        self.m_pointer.place(
            self.m_x + 22.0 + 18.0 * self.m_column + 5.0 * (self.m_column >= 5)
            + 14.0 * (self.m_column >= self.SIDE),
            self.m_y + 53.0 + 17.0 * self.m_row)
        self.m_pointer.draw(out, self.m_z + 1.0)
        alpha = shown * (1.0 - fade)
        out.append(('text', self.m_x + 7.0, self.m_y + 8.0, 0.75,
                    'Please enter your name.', (1.0, 1.0, 1.0, alpha)))
        out.append(('text', self.m_x + 11.0, self.m_y - 37.0, 0.75,
                    'Player Names', (*BROWN, alpha)))
        self.m_pointer.draw(out, self.m_z + 1.0)
