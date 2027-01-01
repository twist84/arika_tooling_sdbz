"""The card frame that slides in beside a player's grid (EU beta, 0x3439C0).

Its parts are a message that types itself (0x344730), the skill strip and the
card panel. The handicap and stage panel of Versus (0x37C3E0) stands above it.
"""
import math

from arika.formats import builds
from arika.screens.native_cards import (
    CANCEL, CHOSEN, CONFIRM, CURSOR, DENIED, EMPTY_CARD, SLIDE, TURN,
    c_button_icon, c_card_panel, c_card_row, c_corner_cursor)
from arika.screens.native_options_menu import CENTRE, _follow, sprite
from arika.screens.native_select_data import (
    STAGE_NAMES, STAGE_PICTURES, STAGE_VARIANTS)
from arika.screens.native_skill_data import (
    COMMAND_PIECES, FIRST_SKILLS, OTHER_SKILLS, OWN_SKILLS, SECOND_SKILLS,
    SKILL_TEXTS, THIRD_SKILLS)

LINE = 18.8
BROWN = 0.48828125, 0.37890625, 0.27734375
SLIDE_IN = (7, 2)


class c_ring:
    """The ring that spreads where a choice was made (0x3517D0)."""

    FRAMES = 15

    def __init__(self, texture='custom43'):
        self.m_texture, self.m_age = texture, self.FRAMES
        self.m_position = 0.0, 0.0, 0.0

    def start(self, x, y, z):
        self.m_position, self.m_age = (x, y, z), 0

    def busy(self):
        return self.m_age < self.FRAMES

    def update(self):
        self.m_age = min(self.m_age + 1, self.FRAMES)

    def draw(self, out):
        if not self.busy():
            return
        times, age = (0.0, 7.5, 15.0), float(self.m_age)
        scale = _follow((0.0, 1.0, 3.0), times, age)
        x, y, z = self.m_position
        out.append(sprite(
            self.m_texture, x - 64.0 * scale, y - 64.0 * scale, z,
            (0, 0, 128, 128),
            (1.0, 1.0, 1.0, _follow((1.0, 0.7, 0.0), times, age)),
            (scale, scale)))


class c_pointer:
    """The small sign beside the chosen line (0x3726D0)."""

    OFF, ARRIVING, CHOOSING, LEAVING, IDLE, STILL = range(6)

    def __init__(self, texture='custom25', zoom=9.0, turns=4.0):
        self.m_texture, self.m_zoom, self.m_turns = texture, zoom, turns
        self.m_state, self.m_age = self.OFF, 0
        self.m_home = self.m_position = 0.0, 0.0
        self.m_scale, self.m_alpha, self.m_angle = 1.0, 1.0, 0.0
        self.m_ring = c_ring()

    def place(self, x, y):
        self.m_home = self.m_position = x, y + 8.0

    def set(self, state):
        """Ask for another state; returns the sounds (0x372C80)."""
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
            self.m_state, self.m_age = state, 15
            return [TURN]
        if old in (self.OFF, self.ARRIVING, self.LEAVING):
            return []
        if state == self.CHOOSING:
            self.m_ring.start(self.m_home[0], self.m_home[1] - 8.0, 0.0)
        self.m_state, self.m_age = state, 0
        return []

    def busy(self):
        return self.m_state not in (self.OFF, self.STILL)

    def update(self):
        self.m_ring.update()
        x, y = self.m_home
        age = float(self.m_age)
        if self.m_state in (self.ARRIVING, self.LEAVING):
            span = 0.0, 15.0
            self.m_scale = _follow((self.m_zoom, 1.0), span, age)
            self.m_alpha = _follow((0.0, 1.0), span, age)
            self.m_angle = -_follow((math.pi * self.m_turns, 0.0), span, age)
            if self.m_state == self.ARRIVING:
                self.m_age += 1
                if self.m_age > 15:
                    self.m_state = self.STILL
            else:
                self.m_age -= 1
                if self.m_age < 0:
                    self.m_state = self.OFF
        elif self.m_state == self.CHOOSING:
            self.m_position = x + _follow(
                (0.0, 11.25, 7.5, 7.5), (0.0, 5.0, 7.0, 22.0), age), y
            self.m_age += 1
            if self.m_age > 22 and not self.m_ring.busy():
                self.m_state, self.m_age = self.STILL, 0
        elif self.m_state == self.IDLE:
            self.m_position = x + _follow(
                (0.0, 3.0, -3.0, 0.0), (0.0, 10.0, 30.0, 40.0), age), y
            self.m_age += 1
            if self.m_age > 40:
                self.m_age = 0

    def draw(self, out, z):
        if self.m_state == self.CHOOSING:
            self.m_ring.m_position = *self.m_ring.m_position[:2], z + 10.0
            self.m_ring.draw(out)
        if self.m_state != self.OFF:
            out.append(sprite(
                self.m_texture, *self.m_position, z, (239, 177, 255, 192),
                (1.0, 1.0, 1.0, self.m_alpha), (self.m_scale, self.m_scale),
                self.m_angle, CENTRE))


class c_side_pointer:
    """Two arrow heads around the chosen thing (0x373090)."""

    OFF, ARRIVING, LEAVING, SWAYING, CHOOSING, STILL = range(6)
    TEXTURE = 'custom25'

    def __init__(self, reach, scale=(1.0, 1.0)):
        self.m_reach, self.m_scale = reach, scale
        self.m_state, self.m_age, self.m_offset = self.OFF, 0, 0.0
        self.m_home = 0.0, 0.0
        self.m_zoom, self.m_alpha, self.m_angle = 1.0, 1.0, 0.0
        self.m_placed = ()
        self.m_ring = c_ring()

    def place(self, x, y):
        self.m_home = x, y

    def set(self, state):
        """Ask for another state; returns the sounds (0x373790)."""
        old = self.m_state
        if state == old:
            return []
        if state == self.ARRIVING:
            if old in (self.SWAYING, self.STILL):
                return []
            self.m_state, self.m_age = state, 0
            return [TURN]
        if state == self.LEAVING:
            if old == self.OFF:
                return []
            self.m_state, self.m_age = state, 15
            return [TURN]
        if old in (self.OFF, self.ARRIVING, self.LEAVING):
            return []
        if state == self.CHOOSING:
            self.m_ring.start(*self.m_home, 0.0)
        self.m_state, self.m_age = state, 0
        return []

    def busy(self):
        return self.m_state not in (self.OFF, self.STILL)

    def update(self):
        self.m_ring.update()
        self.m_ring.m_position = *self.m_home, 0.0
        if self.m_state == self.OFF:
            return
        age = float(self.m_age)
        if self.m_state in (self.ARRIVING, self.LEAVING):
            span = 0.0, 15.0
            self.m_zoom = _follow((9.0, 1.0), span, age)
            self.m_alpha = _follow((0.0, 1.0), span, age)
            self.m_angle = _follow((4.0 * math.pi, 0.0), span, age)
            self.m_offset = 0.0
            if self.m_state == self.ARRIVING:
                self.m_age += 1
                if self.m_age > 15:
                    self.m_state = self.STILL
            else:
                self.m_age -= 1
                if self.m_age < 0:
                    self.m_state = self.OFF
        elif self.m_state == self.SWAYING:
            self.m_offset = _follow((0.0, 5.0, 0.0), (0.0, 30.0, 60.0), age)
            self.m_age += 1
            if self.m_age > 60:
                self.m_age = 0
        elif self.m_state == self.CHOOSING and not self.m_ring.busy():
            self.m_state = self.STILL
        x, y = self.m_home
        reach = self.m_zoom * (self.m_reach + self.m_offset)
        self.m_placed = tuple(
            (x + reach * math.cos(turn), y + reach * math.sin(turn))
            for turn in (self.m_angle - math.pi, self.m_angle))

    def draw(self, out, z):
        if self.m_state == self.OFF:
            return
        scale = tuple(self.m_zoom * size for size in self.m_scale)
        for (x, y), rect, anchor in zip(
                self.m_placed, ((234, 64, 242, 82), (242, 64, 234, 82)),
                (5, 4)):
            out.append(sprite(self.TEXTURE, x, y, z, rect,
                              (1.0, 1.0, 1.0, self.m_alpha), scale,
                              -self.m_angle, anchor))
        x, y, _z = self.m_ring.m_position
        self.m_ring.m_position = x, y, z
        self.m_ring.draw(out)


class c_spoken_message:
    """A message that types itself, with lines to pick from (0x344730).

    With a title bar the first line stands in the bar above the others.
    """

    FORCED, BUTTON, KEEP = 1, 4, 8
    GREEN, DIM = 1, 0x80
    DONE, TYPING, WAITING, PICKED, LEAVING, RINGING = range(6)

    def __init__(self, player, z=21.0, titled=False):
        self.m_x, self.m_y, self.m_z = (14.0, 268.0)[player], 290.0, z
        self.m_titled = titled
        self.m_pointer, self.m_ring = c_pointer(), c_ring()
        self.m_icon = c_button_icon()
        self.m_sounds = []
        self.m_state = self.m_step = 0
        self.m_flags = 0
        self.m_nudge = False
        self.m_lines, self.m_marks, self.m_choices = (), [], ()
        self.m_choice = self.m_default = 0
        self.m_typed, self.m_type_age = 0, 0

    def reset(self):
        self.m_state = self.m_flags = 0
        self.m_lines, self.m_choices, self.m_choice = (), (), 0
        self.m_typed = self.m_type_age = 0

    def show(self, lines, choices=(), choice=0, default=0, marks=(), flags=0):
        self.m_lines, self.m_choices = tuple(lines), tuple(choices)
        self.m_choice, self.m_default = choice, default
        self.m_marks = dict(marks)
        self.m_flags = flags
        self.m_typed = self.m_type_age = 0
        self.m_state = self.TYPING
        self.m_pointer.place(1000.0, 1000.0)

    def shown(self):
        return self.m_state != self.DONE

    def gone(self):
        return self.m_state == self.DONE

    def start(self):
        self.m_state, self.m_step = self.TYPING, 0

    def leave(self):
        if self.m_state != self.DONE:
            self.m_state, self.m_step = self.LEAVING, 0

    def _point(self):
        self.m_pointer.place(
            self.m_x + 10.8, self._top(self.m_choices[self.m_choice]))

    def _top(self, index):
        """Where a line stands (0x345AE0)."""
        if not self.m_titled:
            return self.m_y + LINE * index
        return self.m_y + LINE * (index - 1) if index else self.m_y - 46.0

    def update(self, pressed):
        """Advance one frame; returns the sounds."""
        self.m_sounds = []
        self.m_pointer.update()
        self.m_ring.update()
        self.m_nudge = False
        (lambda _pressed: None, self._type, self._wait, self._pick,
         self._leave, self._ring)[self.m_state](pressed)
        return self.m_sounds

    def _type(self, pressed):
        pointer = self.m_pointer
        length = sum(map(len, self.m_lines))
        if self.m_step == 0:
            self.m_type_age, self.m_step = 0, 1
        if self.m_step == 1:
            if 'confirm' in pressed or 'cancel' in pressed:
                self.m_typed, self.m_type_age, self.m_step = length, 0, 2
            elif self.m_type_age <= 5:
                self.m_type_age += 1
            else:
                self.m_typed += 1
                if self.m_typed >= length:
                    self.m_typed, self.m_type_age, self.m_step = length, 0, 2
        elif self.m_step == 2:
            if self.m_choices:
                self._point()
                self.m_sounds += pointer.set(pointer.ARRIVING)
                self.m_step = 3
            else:
                self.m_icon.show(True)
                self.m_step, self.m_state = 0, self.WAITING
        elif not pointer.busy():
            if length:
                self.m_sounds += pointer.set(pointer.IDLE)
            self.m_step, self.m_state = 0, self.WAITING

    def _wait(self, pressed):
        if 'confirm' in pressed:
            if not self.m_choices:
                if not self.m_flags & self.KEEP:
                    self.m_nudge, self.m_state = True, self.RINGING
                    self.m_sounds.append(CONFIRM)
            elif self.m_marks.get(self.m_choices[self.m_choice],
                                  0) & self.DIM:
                self.m_sounds.append(DENIED)
            else:
                self.m_sounds.append(CONFIRM)
                self.m_nudge, self.m_state = True, self.PICKED
                self.m_icon.show(False)
        elif 'cancel' in pressed:
            if not self.m_flags & (self.KEEP | self.BUTTON):
                self.m_state, self.m_choice = self.LEAVING, self.m_default
                self.m_sounds.append(CANCEL)
                self.m_icon.show(False)
        elif self.m_choices and ('up' in pressed or 'down' in pressed):
            choice = self.m_choice + (-1 if 'up' in pressed else 1)
            if 0 <= choice < len(self.m_choices):
                self.m_choice = choice
                self.m_sounds.append(CURSOR)
                self._point()
        elif self.m_flags & self.BUTTON:
            self.m_icon.update()
        if self.m_flags & self.FORCED:
            self.m_nudge, self.m_choice = True, self.m_default
            self.m_state = self.PICKED
            if not self.m_choices:
                self.m_state = (self.DONE if self.m_flags & self.KEEP
                                else self.RINGING)
            self.m_sounds.append(CONFIRM)

    def _pick(self, _pressed):
        pointer = self.m_pointer
        if self.m_step == 0:
            self.m_sounds += pointer.set(pointer.CHOOSING)
            self.m_nudge, self.m_step = True, 1
        elif not pointer.busy():
            if self.m_step == 1:
                self.m_sounds += pointer.set(pointer.LEAVING)
                self.m_step = 2
            else:
                self.m_state = self.m_step = 0

    def _ring(self, _pressed):
        if self.m_step == 0:
            self.m_ring.start(self.m_x + 217.0, self.m_y + 116.0
                              + 12.0 * self.m_titled, 30.0)
            self.m_step = 1
        if not self.m_ring.busy():
            self.m_state = self.m_step = 0

    def _leave(self, _pressed):
        if self.m_step == 0:
            if self.m_choices:
                self.m_sounds += self.m_pointer.set(c_pointer.LEAVING)
            self.m_step = 1
        elif not self.m_pointer.busy():
            self.m_state = self.m_step = 0

    def draw(self, out, fade=0.0):
        if self.m_state == self.DONE:
            return
        self.m_pointer.draw(out, self.m_z)
        self.m_ring.draw(out)
        if self.m_flags & self.BUTTON:
            self.m_icon.draw(out, self.m_x + 211.0, self.m_y + 122.0, self.m_z)
        count = 0
        for index, line in enumerate(self.m_lines):
            mark = self.m_marks.get(index, 0)
            color = ((0.0, 1.0, 0.0) if mark & self.GREEN else
                     (0.5, 0.5, 0.5) if mark & self.DIM else (1.0, 1.0, 1.0))
            if self.m_titled and not index:
                color = BROWN
            x = self.m_x + (LINE if index in self.m_choices else 0.0)
            for letter in line:
                count += 1
                if count <= self.m_typed:
                    out.append(('text', x, self._top(index), 0.75,
                                letter, (*color, 1.0 - fade)))
                x += 9.0 if ord(letter) < 128 else 18.0


def load_hint(out, x, y, z):
    """`SELECT: load` in two pieces on a shade (0x2C8960)."""
    out.append(sprite('custom40', x, y, z, (152, 243, 242, 256)))
    out.append(sprite('custom40', x + 90.0, y, z, (87, 50, 256, 63)))
    out.append(sprite('custom40', x - 18.0, y - 5.0, z - 1.0,
                      (48, 58, 49, 59), (0.0, 0.0, 0.0, 0.5), (250.0, 32.0)))


def skill_keys(card):
    """Type and number of the learned skills in the same order."""
    return [(kind, bit) for kind, value in (
        (1, card.own_skills), (8, card.other_skill), (32, card.first_skills),
        (2, card.second_skills), (4, card.third_skills),
        (4, card.fourth_skills)) for bit in range(32) if value >> bit & 1]


def skill_text(kind, number, fighter):
    """Text and command of one skill (0x343870)."""
    found = {1: OWN_SKILLS[fighter], 8: OTHER_SKILLS, 32: FIRST_SKILLS,
             2: SECOND_SKILLS, 4: THIRD_SKILLS}[kind][number]
    return found if isinstance(found, tuple) else (found, None)


def skills_of(card):
    """The learned skills in the order of their pictures (0x34A2D0)."""
    found = [text for bit, text in enumerate(OWN_SKILLS.get(card.fighter, ()))
             if card.own_skills >> bit & 1]
    for value, skills in ((card.other_skill, OTHER_SKILLS),
                          (card.first_skills, FIRST_SKILLS),
                          (card.second_skills, SECOND_SKILLS),
                          (card.third_skills, THIRD_SKILLS),
                          (card.fourth_skills, THIRD_SKILLS)):
        found += [skill if isinstance(skill, tuple) else (skill, None)
                  for bit, skill in enumerate(skills) if value >> bit & 1]
    return found


class c_skill_strip:
    """Name, command and description of one skill (0x3430B0)."""

    HIDDEN, ARRIVING, SHOWN, LEAVING = range(4)
    REST, LOOK, LEARN, PICK, STAY = range(5)
    HEADINGS = ('', 'Check Available Skills', 'Check Learning Skills',
                'Select Learned Skills ', 'Check Available Skills')
    PLAIN_LINES = (17.0, 45.8, 66.6, 83.4, 102.2, 111.0, 139.8)
    COMMAND_LINES = (17.0, 69.0, 89.0, 109.0, 129.0, 149.0, 169.0)
    TITLED_PLAIN_LINES = (0.0, 28.8, 47.6, 66.4, 85.2, 104.0, 122.8)
    TITLED_COMMAND_LINES = (0.0, 52.0, 72.0, 92.0, 108.0, 142.0, 162.0)

    def __init__(self, player, z=21.0, titled=False):
        self.m_x, self.m_y = (6.0, 260.0)[player], 291.0
        self.m_z, self.m_titled = z, titled
        self.m_nudge = False
        self.reset()

    def reset(self):
        self.m_state = self.m_count = self.m_mode = 0
        self.m_skill, self.m_nudge = None, False

    def shown(self):
        return self.m_state == self.SHOWN

    def gone(self):
        return self.m_state == self.HIDDEN

    def start(self):
        if self.m_state not in (self.ARRIVING, self.SHOWN):
            self.m_state = self.ARRIVING

    def leave(self):
        if self.m_state != self.HIDDEN:
            self.m_state = self.LEAVING

    def update(self, pressed):
        if self.m_state == self.ARRIVING:
            self.m_count += 1
            if self.m_count >= 5:
                self.m_state, self.m_nudge = self.SHOWN, False
        elif self.m_state == self.SHOWN:
            if self.m_mode == self.LOOK and 'cancel' in pressed:
                self.m_mode = self.REST
                return [CANCEL]
            if self.m_mode in (self.LEARN, self.PICK) and 'confirm' in pressed:
                self.m_nudge = True     # until another skill arrives
        elif self.m_state == self.LEAVING:
            self.m_count -= 1
            if self.m_count <= 0:
                self.m_state = self.m_count = self.m_mode = 0
                self.m_skill = None
        return []

    def draw(self, out, fade=0.0):
        if self.m_state == self.HIDDEN:
            return
        x = self.m_x + 10.0 * (5 - self.m_count) / 5.0
        alpha = self.m_count / 5.0 * (1.0 - fade)
        if self.m_mode != self.REST:
            out.append((
                'text', x + 8.0, self.m_y - 47.0 * self.m_titled, 0.75,
                self.HEADINGS[self.m_mode],
                (*BROWN, 1.0 - fade) if self.m_titled else
                (0.0, 1.0, 0.0, alpha)))
        if not self.m_skill:
            return
        if self.m_titled and self.m_mode != self.REST:
            alpha = 1.0 - fade          # the heading's colour is used again
        text, command = self.m_skill
        places = ((self.TITLED_PLAIN_LINES if command is None
                   else self.TITLED_COMMAND_LINES) if self.m_titled else
                  self.PLAIN_LINES if command is None else self.COMMAND_LINES)
        for line, y in zip(
                builds.message(SKILL_TEXTS[text], text), places):
            out.append(('text', x + 8.0, self.m_y + y, 0.75, line,
                        (1.0, 1.0, 1.0, alpha)))
        if command:
            alpha = self.m_count / 5.0 * (1.0 - fade)
            draw_command(out, command, x + 240.0,
                         self.m_y + 35.0 + places[0], self.m_z, alpha)


def draw_command(out, command, x, y, z, alpha):
    """The buttons of a move, set from right to left (0x2C8560)."""
    color = 1.0, 1.0, 1.0, alpha
    for piece in reversed(command):
        if not piece:
            continue
        if piece == 3:
            for rect in ((42, 82, 46, 98), COMMAND_PIECES[3], (0, 82, 4, 98)):
                x -= abs(rect[2] - rect[0])
                out.append(sprite('custom26', x, y, z, rect, color))
        elif piece < 8:
            rect = COMMAND_PIECES[piece]
            x -= abs(rect[2] - rect[0])
            out.append(sprite('custom26', x, y, z, rect, color))
        else:
            rect = COMMAND_PIECES[piece]
            half = 0.5 * abs(rect[2] - rect[0])
            x -= half
            out.append(sprite('custom25', x, y, z, rect,
                              angle=0.5 * math.pi if 26 <= piece <= 29
                              else 0.0, anchor=CENTRE))
            x -= half


class c_frame_card(c_card_panel):
    """The chosen card above the frame (0x348BC0)."""

    HIDDEN, OPENING, _, SHOWN, CLOSING = range(5)

    def __init__(self, player):
        super().__init__((18.0, 342.0)[player], 68.0, 19.0)
        self.m_player = player
        self.m_state, self.m_age = self.HIDDEN, 0
        self.m_browsing, self.m_index = False, 0
        self.m_bar = 0.0
        self.m_sounds = []

    def reset(self):
        self.m_state = self.m_age = 0

    def shown(self):
        return self.m_state == self.SHOWN

    def gone(self):
        return self.m_state == self.HIDDEN

    def show(self, card, place):
        """Put a card here and bring it in, unless one is here already.

        `place` is its number and its save.
        """
        if self.m_state != self.SHOWN:
            self.set(card, place[1], place[0])
            self.m_index, self.m_age = 0, 0
            self.m_state, self.m_browsing = self.OPENING, False

    def leave(self):
        if self.m_state != self.HIDDEN:
            self.m_state = self.CLOSING

    def skill(self):
        """The skill that is marked, or nothing."""
        skills = skills_of(self.m_card)
        return skills[self.m_index] if self.m_index < len(skills) else None

    def update(self, pressed):
        self.m_sounds = []
        if self.m_state in (self.OPENING, self.CLOSING):
            opening = self.m_state == self.OPENING
            self.m_age += 1 if opening else -1
            self.m_x = (10.0, 350.0)[self.m_player]
            self.m_y = _follow((-160.0, 58.0, 38.0), (0.0, 8.0, 10.0),
                               float(self.m_age))
            self.m_bar = _follow((0.0, 128.0), (0.0, 5.0), float(self.m_age))
            if opening and self.m_age > 10:
                self.m_state = self.SHOWN
            elif not opening and self.m_age < 0:
                self.m_state, self.m_age = self.HIDDEN, 0
        elif self.m_state == self.SHOWN and self.m_browsing:
            step = ('right' in pressed or -('left' in pressed))
            if step:
                self.m_index = (self.m_index + step) % self.m_card.slots()
                self.m_sounds.append(CURSOR)
        return self.m_sounds

    def draw(self, out, fade=0.0):
        if self.m_state == self.HIDDEN or not self.visible():
            return
        self.m_skill = self.m_index if self.m_browsing else -1
        super().draw(out, fade)
        if self.m_card.valid:
            out.append(_bar((85.0, 425.0)[self.m_player], self.m_bar, 18.0))


def _bar(x, width, z):
    """The blue strip behind a column of cards."""
    return sprite('custom40', x - 0.5 * width, 0.0, z, (56, 52, 57, 53),
                  (0.19140625, 0.20703125, 0.4375, 0.796875), (width, 448.0))


class c_card_column(c_card_row):
    """The upright list beside the grid (0x340630)."""

    PLACES = (-88.0, 40.0, 168.0, 296.0, 424.0)
    WITHOUT = 'without'                 # the empty card on top was chosen

    def __init__(self, saves, player, without_card):
        self.m_player, self.m_without = player, without_card
        self.m_partner = None           # place of the other player's card
        self.m_picked = False           # a card was chosen from this list
        super().__init__(())
        self.reset(*saves)
        x = (10.0, 350.0)[player]
        self.m_panels = [c_card_panel(x, 0.0) for _ in self.PLACES]
        for panel in self.m_panels:
            panel.m_plain = without_card
        self.m_cursor = c_corner_cursor(
            'custom22', 'custom24', 'custom43', (90.0, 60.0),
            ((87.0, 427.0)[player], 225.0, 40.0), 3.0, 3.0, kind=player,
            sign_offset=(-10.0, -130.0)[player])
        self.m_arrow_age, self.m_bar = 0, 0.0
        self._refresh()

    def reset(self, cards, others=(), newest=False):
        super().reset(cards, others, newest)
        self.m_picked = False
        if self.m_without:
            self.m_cards.insert(0, (EMPTY_CARD, 0, 0))
            self._find()
            self._refresh()

    def open(self):
        if self.m_state in (self.HIDDEN, self.OPENING, self.CLOSING):
            super().open()

    def running(self):
        """Whether the list waits for its player (0x341120)."""
        return self.m_state not in (self.HIDDEN, self.DONE)

    def update(self, pressed):
        before = self.m_state
        super().update(pressed)
        if before == self.OPENING and self.m_state == self.RUNNING:
            self.m_picked = False
        return self.m_sounds

    def _slide(self, opening):
        age, sign = self.m_age, 1.0 if opening else -1.0
        if 0 <= age < 5:
            self.m_bar = min(128.0, max(0.0, self.m_bar + 25.6 * sign))
        if age >= 5:
            for index, panel in enumerate(self.m_panels):
                y = panel.m_y - sign * 12.8 * (5 - index)
                panel.m_y = (max(self.PLACES[index], y) if opening
                             else min(552.0, y))
        if self.m_cursor.busy():
            return False
        return age > 15 if opening else age < 0

    def _scroll(self):
        for panel in self.m_panels:
            panel.m_y -= 25.6 * self.m_step
        self.m_moved += 1
        if self.m_moved > 5:
            self.m_index = (self.m_index + self.m_step) % len(self.m_cards)
            for panel, y in zip(self.m_panels, self.PLACES):
                panel.m_y = y
            self._refresh()
            self.m_moved, self.m_state = 0, self.RUNNING

    def _run(self, pressed):
        self.m_arrow_age = (self.m_arrow_age + 1
                            if self.m_arrow_age <= 60 else 0)
        for name, step in (('down', 1), ('up', -1)):
            if name in pressed:
                self.m_sounds.append(SLIDE)
                self.m_state, self.m_step = self.SCROLLING, step
                return
        if 'confirm' in pressed:
            card = self.card()
            # An empty place is refused only until the partner has a card.
            if (self.place() == self.m_partner if self.m_partner
                    else not card.valid and not self.m_without):
                self.m_sounds.append(DENIED)
                return
            self.m_remembered = self.place() if card.valid else None
            self.m_sounds += [CHOSEN, *self.m_cursor.set(
                c_corner_cursor.CHOOSING)]
            self.m_state, self.m_result = self.CHOSEN, self.WITHOUT
            if card.valid:
                self.m_result, self.m_picked = self.CARD_ALLOWED, True
        elif 'cancel' in pressed:
            self.close()
            self.m_result = self.LEFT
        elif 'select' in pressed and self.m_allow_load:
            self.close()
            self.m_result = self.LOADING

    def draw(self, out, fade=0.0):
        if self.m_state == self.HIDDEN:
            return
        self.m_cursor.draw(out)
        for index, panel in enumerate(self.m_panels):
            if self.m_state != self.SCROLLING and index in (0, 4):
                continue
            panel.draw(out, fade)
            if panel.m_number and self.m_partner == (
                    panel.m_number, panel.m_save):
                panel.shade(out)
        if self.m_state == self.RUNNING:
            load_hint(out, (17.0, 281.0)[self.m_player], 421.0, 14.0)
            times, age = (0.0, 30.0, 60.0), float(self.m_arrow_age)
            reach = _follow((0.0, 20.0, 0.0), times, age)
            scale = _follow((0.75, 1.0, 0.75), times, age)
            for y, angle in ((102.0 - reach, 0.0), (346.0 + reach, math.pi)):
                out.append(sprite(
                    'custom40', (88.0, 424.0)[self.m_player], y, 30.0,
                    (82, 63, 112, 100), scale=(scale, scale), angle=angle,
                    anchor=CENTRE))
        out.append(_bar((85.0, 425.0)[self.m_player], self.m_bar, 4.0))


class c_card_frame:
    """Slides in, shows one part at a time and slides back (0x343CA0)."""

    HIDDEN, OPENING, OPEN, CHANGING, SHOWING, CLOSING = range(6)
    MESSAGE, SKILLS, _, NAME = range(1, 5)

    def __init__(self, player, z=20.0, titled=False):
        self.m_player, self.m_z, self.m_titled = player, z, titled
        self.m_state = self.m_step = 0
        self.m_age, self.m_bob = 0, 6
        self.m_part = self.m_next = 0
        self.m_sounded = False
        self.m_leaving = False
        self.m_x, self.m_y = (-256.0, 768.0)[player], 278.0
        self.m_message = c_spoken_message(player, z + 1.0, titled)
        self.m_card, self.m_skills = c_frame_card(player), c_skill_strip(
            player, z + 1.0, titled)
        self.m_parts = {self.MESSAGE: self.m_message,
                        self.SKILLS: self.m_skills}
        self.m_pieces = [self.m_message, self.m_card, self.m_skills]
        self.m_sounds = []

    def add(self, number, part):
        """Give the frame another part to show."""
        self.m_parts[number] = part
        self.m_pieces.append(part)

    def reset(self):
        """Forget what was shown; the message has its own text (0x343C20)."""
        self.m_age = self.m_state = self.m_part = self.m_next = 0
        self.m_leaving = False
        self.m_sounded = False
        for part in self.m_pieces:
            part.reset()

    def open(self):
        if self.m_state in (self.HIDDEN, self.CLOSING):
            self.m_state = self.OPENING

    def close(self):
        if self.m_state == self.OPEN:
            self._hide()
            self.m_leaving = True
        elif self.m_state in (self.CHANGING, self.SHOWING):
            self._hide()
            self.m_state, self.m_step = self.CLOSING, 0
        elif self.m_state == self.OPENING:
            self.m_state, self.m_step = self.CLOSING, 0

    def is_open(self):
        return self.m_state == self.OPEN

    def is_closed(self):
        return self.m_state == self.HIDDEN

    def show(self, part):
        if self.m_part == 0:
            self.m_part, self.m_next = part, 0
        elif self.m_part != part:
            self.m_next, self.m_state = part, self.CHANGING
            self._hide()

    def _hide(self):
        if self.m_part:
            self.m_parts[self.m_part].leave()

    def _start(self):
        if self.m_part:
            self.m_parts[self.m_part].start()

    def _gone(self):
        return not self.m_part or self.m_parts[self.m_part].gone()

    def _place(self):
        self.m_x = _follow(((-256.0, 13.0, 1.0, 5.0),
                            (768.0, 252.0, 264.0, 260.0))[self.m_player],
                           (0.0, 5.0, 7.0, 10.0), float(self.m_age))

    def update(self, pressed):
        self.m_sounds = []
        if self.m_state == self.OPENING:
            if not self.m_sounded:
                self.m_sounded = True
                self.m_sounds.append(SLIDE_IN)
            self.m_age += 1
            self._place()
            if self.m_age >= 10:
                self._start()
                self.m_state = self.OPEN
        elif self.m_state == self.OPEN:
            if self._gone() and self.m_leaving:
                self.m_state, self.m_step = self.CLOSING, 0
        elif self.m_state == self.CHANGING:
            if self._gone():
                self.m_part, self.m_next = self.m_next, 0
                self._start()
                self.m_state = self.SHOWING
        elif self.m_state == self.SHOWING:
            if self.m_parts[self.m_part].shown():
                self.m_state = self.OPEN
        elif self.m_state == self.CLOSING:
            if self.m_step == 0:
                self._hide()
                self.m_step = 1
            elif self.m_step == 1:
                self.m_step += self._gone()
            else:
                self.m_age -= 1
                self._place()
                if self.m_age <= 0:
                    self.m_state = self.m_step = self.m_age = 0
                    self.m_part = self.m_next = 0
                    self.m_leaving = self.m_sounded = False
                    return self.m_sounds
        for part in self.m_pieces:
            self.m_sounds += part.update(pressed)
        if any(part.m_nudge for part in self.m_parts.values()):
            self.m_bob = 0
        self.m_y = _follow((278.0, 270.0, 282.0, 278.0), (0.0, 2.0, 4.0, 6.0),
                           float(self.m_bob))
        self.m_bob = min(self.m_bob + 1, 6)
        return self.m_sounds

    def draw(self, out, fade=0.0):
        if self.m_state != self.HIDDEN:
            left = (2, 259)[self.m_player]
            if self.m_titled:
                out.append(sprite('custom47', self.m_x, self.m_y - 50.0,
                                  self.m_z, (3, 8, 258, 60)))
            out.append(sprite('custom47', self.m_x, self.m_y, self.m_z,
                              (left, 274, left + 256, 450)))
        for part in self.m_pieces:
            part.draw(out, fade)


class c_handicap_panel:
    """The Versus handicap and, for one player, the stage (0x37C3E0)."""

    HIDDEN, OPENING, OPEN, CLOSING = range(4)
    REST, HANDICAP, STAGE = range(3)

    def __init__(self, player, stages=range(10)):
        self.m_player = player
        self.m_state, self.m_age = self.HIDDEN, 0
        self.m_handicap = 3
        self.m_stages = [stage for stage in (0, 6, 3, 2, 1, 7, 5, 12, 4)
                         if stage in stages]
        self.m_index, self.m_other, self.m_clock = 0, False, 0
        self.m_mode = self.m_step = 0
        self.m_with_stage = self.m_back = False
        self.m_ring = c_ring()
        self.m_x = (-164.0, 665.0)[player]
        self.m_sounds = []

    def reset(self, with_stage):
        self.m_with_stage, self.m_back = with_stage, False
        self.m_index, self.m_other = 0, False

    def open(self):
        if self.m_state != self.OPEN:
            self.m_state = self.OPENING

    def close(self):
        if self.m_state != self.HIDDEN:
            self.m_state = self.CLOSING

    def is_open(self):
        return self.m_state == self.OPEN

    def is_closed(self):
        return self.m_state == self.HIDDEN

    def run(self, mode):
        self.m_mode, self.m_step = mode, 0

    def stage(self):
        """The chosen stage; 0 stands for any of the unlocked ones."""
        chosen = self.m_stages[self.m_index]
        return STAGE_VARIANTS[chosen][0] if self.m_other else chosen

    def _place(self):
        self.m_x = _follow(((-164.0, 14.0, 2.0),
                            (665.0, 358.0, 346.0))[self.m_player],
                           (0.0, 8.0, 10.0), float(self.m_age))

    def update(self, pressed):
        self.m_sounds = []
        self.m_ring.update()
        if self.m_state == self.OPENING:
            self.m_age += 1
            self._place()
            if self.m_age > 10:
                self.m_state, self.m_mode = self.OPEN, self.REST
        elif self.m_state == self.CLOSING:
            self.m_age -= 1
            self._place()
            if self.m_age < 0:
                self.m_state, self.m_age = self.HIDDEN, 0
        elif self.m_state == self.OPEN and self.m_mode != self.REST:
            if self.m_step == 1:
                if not self.m_ring.busy():
                    self.m_mode = self.m_step = 0
            elif self.m_mode == self.HANDICAP:
                self._run_handicap(pressed)
            else:
                self._run_stage(pressed)
        return self.m_sounds

    def _run_handicap(self, pressed):
        if 'right' in pressed or 'left' in pressed:
            wanted = self.m_handicap + (1 if 'right' in pressed else -1)
            self.m_handicap = min(8, max(1, wanted))
            self.m_sounds.append(
                CURSOR if wanted == self.m_handicap else DENIED)
        else:
            self._decide(pressed)

    def _run_stage(self, pressed):
        self.m_clock += 1
        if self.m_clock > 30:
            self.m_clock = 0
        if 'right' in pressed or 'left' in pressed:
            self.m_index = (self.m_index + (1 if 'right' in pressed else -1)
                            ) % len(self.m_stages)
            self.m_sounds.append(CURSOR)
        elif 'up' in pressed or 'down' in pressed:
            other = 'up' in pressed
            if (self.m_stages[self.m_index] in STAGE_VARIANTS
                    and other != self.m_other):
                self.m_other = other
                self.m_sounds.append(CURSOR)
        else:
            self._decide(pressed)

    def _decide(self, pressed):
        if 'confirm' in pressed:
            self.m_ring.start(
                self.m_x + 76.0,
                184.0 if self.m_mode == self.STAGE else 84.0, 10.0)
            self.m_sounds.append(CONFIRM)
            self.m_step = 1
        elif 'cancel' in pressed:
            self.m_sounds.append(CANCEL)
            self.m_back = True
            self.m_mode = self.m_step = 0

    def draw(self, out):
        if self.m_state == self.HIDDEN:
            return
        x, y = self.m_x, 43.0
        self.m_ring.draw(out)
        texture = ('custom47', 'custom48')[self.m_player]
        left = (282, 2)[self.m_player]
        out.append(sprite(texture, x, y, 0.0, (left, 3, left + 168, 91)))
        if self.m_with_stage:
            out.append(sprite(texture, x, y + 82.0, 0.0,
                              (left, 93, left + 168, 261)))
        shade = (1.0 if self.m_mode == self.HANDICAP else 0.5,) * 3 + (1.0,)
        for across, down, rect in (
                (13.0, 14.0, (120, 83, 256, 103)),
                (16.0, 46.0, (39, 104, 56, 120)),
                (131.0, 46.0, (22, 104, 39, 120)),
                *((34.0 + 12.0 * index, 42.0, (0, 104, 12, 128))
                  if index < self.m_handicap else
                  (35.0 + 12.0 * index, 43.0, (12, 104, 22, 126))
                  for index in range(8))):
            out.append(sprite('custom40', x + across, y + down, 1.0, rect,
                              shade))
        if self.m_with_stage:
            self._draw_stage(out, x, y)

    def _draw_stage(self, out, x, y):
        shade = (1.0 if self.m_mode == self.STAGE else 0.5,) * 3 + (1.0,)
        out.append(sprite('custom40', x + 13.0, y + 98.0, 1.0,
                          (120, 103, 256, 123), shade))
        for across, down, rect, scale, angle in (
                (20.0, 197.0, (0, 128, 8, 143), (1.0, 1.0), 0.0),
                (142.0, 197.0, (8, 128, 0, 143), (1.0, 1.0), 0.0),
                (20.0, 211.0, (8, 128, 0, 143), (1.0, 1.0), math.pi),
                (142.0, 211.0, (0, 128, 8, 143), (1.0, 1.0), math.pi),
                (81.0, 204.0, (8, 128, 9, 129), (114.0, 29.0), 0.0),
                (81.0, 204.0, (8, 128, 9, 129), (130.0, 1.0), 0.0)):
            out.append(sprite('custom40', x + across, y + down, 1.0, rect,
                              shade, scale, angle, CENTRE))
        stage = self.stage()
        top = STAGE_NAMES[stage]
        out.append(sprite('custom63' if 0 < stage < 7 else 'custom65',
                          x + 17.0, y + 194.0, 3.0, (0, top, 128, top + 20)))
        chosen = self.m_stages[self.m_index]
        picture = STAGE_PICTURES[chosen]
        if self.m_other and chosen in STAGE_VARIANTS:
            picture = STAGE_VARIANTS[chosen][1]
        out.append(sprite(picture, x + 49.0, y + 122.0, 1.0, (0, 0, 64, 64),
                          shade))
        bob = 3.0 * math.sin(math.pi * self.m_clock / 15.0)
        if chosen in STAGE_VARIANTS:
            if self.m_other:
                out.append(self._arrow(x + 80.0, y + 181.0 + bob, 0, math.pi,
                                       shade))
            else:
                out.append(self._arrow(x + 80.0, y + 129.0 - bob, 0, 0.0,
                                       shade))
        out.append(self._arrow(x + 43.0 - bob, y + 152.0, 1, 0.0, shade))
        out.append(self._arrow(x + 120.0 + bob, y + 152.0, 1, math.pi, shade))

    @staticmethod
    def _arrow(x, y, kind, angle, shade):
        rect = ((22, 120, 46, 130), (59, 98, 70, 122))[kind]
        return sprite('custom40', x, y, 2.0, rect, shade, (1.0, 1.0), angle,
                      CENTRE)
