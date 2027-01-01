"""The pause menu of a match (0x3E84D0), with its command list.

`c_pause` runs over a match that stands still. It uses the windows and the key
page of the options menu, and draws in the same way.
"""
import math

from arika.formats import builds
from arika.fight.native_commands_data import COMMANDS, LAST, PIECES
from arika.screens.native_options_data import (
    TEXTURES as OPTIONS_TEXTURES, WHITE)
from arika.screens.native_options_menu import (
    ARROW, CANCEL_SOUND, CENTRE, CONFIRM_SOUND, CURSOR_SOUND, OPENING,
    SHOWN, _c_keys_page, _c_manager, _c_page, _c_settings_page, _c_window,
    default_settings, sprite, text_width)
from arika.screens.native_skill_data import (
    FIRST_SKILLS, OWN_SKILLS, SKILL_TEXTS)
from arika.fight.native_special_data import CARD_MOVES
from arika.fight.training import (
    AFTER_ESCAPE, AFTER_GUARD, AFTER_HIT, AFTER_RISING, ESCAPING, GUARDING,
    NEVER, NOTHING, RISING, ROOM)

TEXTURES = {'window': OPTIONS_TEXTURES['window'],
            'buttons': OPTIONS_TEXTURES['buttons'],
            'pause': ('dis/d01/d01t1002.pix', 0),
            'arrows': ('dis/d01/d01t1004.pix', 0),
            'words': ('dis/d02/d02t1202.pix', 0),
            'crates': ('dis/d01/d01t1101.pix', 0)}
ROWS = ('Command List', 'Key Config', 'Character Select', 'Main Menu',
        'Return to Game')                                   # 0x4FC140
DIMMED = 0.4, 0.4, 0.4, 1.0             # 0x4A60E0
# In Z Survivor (0x3390AC).
GOES_BACK = 'When back to Character Select', 'When back to Main Menu'
LOST = 'Progress will be lost.'
QUESTIONS = 'return to character select?', 'return to main menu?'
HINT, HINT_SIZE = '(Commands are listed for facing right)', 0.65
GREY = 0x40 / 255, 0x40 / 255, 0x40 / 255, 1.0
# How a pause ends.
GOES_ON, SELECT, MENU = 'goes on', 'select', 'menu'
FADES, SHADE = 5, 0.5
PLAYERS = (0, 96, 56, 128), (56, 96, 112, 128)      # 0x4A48C0
PAUSE = 0, 64, 128, 96
SEEN, HIGH, WIDE = 4, 64, 240       # moves in a list, and their boxes
# The frame around both lists and that around each one: which corner or edge,
# where, and how far it is stretched (0x33DB60, 0x33DEB0).
FRAME = {0: (0, 0, 8, 8), 1: (8, 0, 9, 8), 2: (56, 0, 64, 8),
         3: (0, 8, 8, 9), 4: (8, 8, 9, 9), 5: (56, 8, 64, 9),
         6: (8, 16, 16, 24), 7: (16, 16, 17, 24), 8: (24, 16, 32, 24),
         9: (8, 32, 16, 40), 11: (24, 32, 32, 40), 12: (0, 40, 8, 48),
         13: (56, 40, 64, 48)}
AROUND = ((0, 0, 0, 1, 1), (1, 8, 0, 496, 1), (2, 504, 0, 1, 1),
          (3, 0, 8, 1, 320), (4, 8, 8, 496, 16), (5, 504, 8, 1, 320),
          (4, 8, 312, 496, 16), (12, 0, 328, 1, 1), (7, 8, 328, 496, 1),
          (13, 504, 328, 1, 1))
INSIDE = ((6, 0, 0, 1, 1), (7, 8, 0, 232, 1), (8, 240, 0, 1, 1),
          (5, 0, 8, 1, 272), (3, 240, 8, 1, 272), (9, 0, 280, 1, 1),
          (1, 8, 280, 232, 1), (11, 240, 280, 1, 1))


def draw_command(out, command, x, y, z=73.0):
    """0x3394F0: from right to left, each piece around its middle."""
    for piece in reversed(command):
        for rect in ((42, 82, 46, 98), PIECES[3], (0, 82, 4, 98)) if (
                piece == 3) else (PIECES[piece],):
            wide = abs(rect[2] - rect[0])
            if 26 <= piece <= 29:
                wide = abs(rect[3] - rect[1])
            word, arrow = piece < 8, 8 <= piece < 30
            out.append(sprite(
                'words' if word else 'arrows' if arrow else 'window',
                x - wide / 2, y - 3 * arrow, z, rect,
                angle=math.pi / 2 if 26 <= piece <= 29 else 0.0,
                anchor=CENTRE))
            x -= wide


class _c_title_window(_c_window):
    """One with a title over its rows."""

    def __init__(self, columns, rows, pad, player):
        super().__init__(columns, rows)
        self.m_pad, self.m_player = pad, player
        self.m_height += pad
        self.m_style = 24 * player

    def text(self, out, text, row, color=WHITE, column=0, align='left',
             offset=0.0):
        super().text(out, text, row, color, column, align, offset + self.m_pad)

    def cursor(self, out, row):
        """The pointer beside a row that lies `m_pad` lower."""
        before = len(out)
        super().cursor(out, row)
        kind, texture, x, y, *rest = out[before]
        out[before] = kind, texture, x, y + self.m_pad, *rest

    def arrows(self, out, row, lower, higher, width):
        before = len(out)
        super().arrows(out, row, lower, higher, width)
        for index in range(before, len(out)):
            kind, texture, x, y, *rest = out[index]
            out[index] = kind, texture, x, y + self.m_pad, *rest

    def title(self, out, x):
        for picture, aside in ((PLAYERS[self.m_player], 0), (PAUSE, 57)):
            out.append(sprite('pause', self.m_x + x + aside, self.m_y + 10,
                              83.0, picture))


class _c_rows_page(_c_page):
    """Rows of which one is chosen; `choose` tells what that does."""

    ROWS = ()

    def move(self, pressed):
        """0x339C40: only three rows and more go round."""
        row = self.m_row + (-1 if 'up' in pressed else 'down' in pressed)
        if not 0 <= row < len(self.ROWS):
            row = row % len(self.ROWS) if len(self.ROWS) > 2 else self.m_row
        if row != self.m_row:
            self.m_row = row
            self.sound(CURSOR_SOUND)

    def run(self, pressed):
        if self.m_lock:
            self.m_lock -= 1
            return False
        if 'cancel' in pressed:
            return self.back()
        if 'confirm' in pressed:
            self.sound(CONFIRM_SOUND)
            return self.choose(self.m_row)
        self.move(pressed)
        return False


class _c_pause_page(_c_rows_page):
    """0x338CD0"""

    ROWS = ROWS

    def __init__(self, menu, player):
        super().__init__(menu, _c_title_window(0x17, len(ROWS), 38, player),
                         message=False)
        self.m_ask = _c_ask_page(menu, player)
        self.m_keys = _c_keys_page(menu)
        self.m_commands = _c_commands_page(menu)

    def run(self, pressed):
        if 'start' in pressed and not self.m_lock:  # 0x338F40
            return True
        return super().run(pressed)

    def choose(self, row):
        """0x339020"""
        if row == 4:
            return True
        if row in (2, 3):
            self.m_ask.m_kind = row - 2
        self.open_child((self.m_commands, self.m_keys, self.m_ask, self.m_ask)[
            row])
        return False

    def back(self):
        self.sound(CANCEL_SOUND)
        return True

    def draw_frame(self, out):
        super().draw_frame(out)
        if self.m_window.m_phase == SHOWN:
            self.m_window.title(out, 18)

    def draw_rows(self, out):
        self.m_window.cursor(out, self.m_row)
        for row, label in enumerate(ROWS):
            self.m_window.text(out, label, row)


class _c_ask_page(_c_rows_page):
    """Is it really over? (0x3598C0)"""

    ROWS = 'Yes', 'No'
    ASIDE = 106.0

    def __init__(self, menu, player):
        self.m_loses = menu.m_loses             # what was won so far
        super().__init__(menu, _c_title_window(
            0x22, 2, 98 if self.m_loses else 78, player), message=False)
        self.m_kind = 0

    def begin(self):
        self.m_row = 1
        window = self.m_window
        self.m_x = 256 - (window.m_width + 16) / 2
        self.m_y = 0.6 * 448 - (window.m_height + 16) / 2

    def choose(self, row):
        if row == 0:
            self.m_menu.m_result = (SELECT, MENU)[self.m_kind]
            self.m_parent = None                    # nothing opens again
        return True

    def back(self):
        self.sound(CANCEL_SOUND)
        return True

    def draw_frame(self, out):
        super().draw_frame(out)
        if self.m_window.m_phase == SHOWN:
            self.m_window.title(out, 67)

    def draw_rows(self, out):
        window, line = self.m_window, self.m_window.m_line
        for index, text in enumerate((GOES_BACK[self.m_kind], LOST) if (
                self.m_loses) else ('Quit game and', QUESTIONS[self.m_kind])):
            window.text(out, text, index, align='centre',
                        offset=-4 - 2 * line)
        x = window.m_x
        for row, text in enumerate(self.ROWS):
            window.m_x = x + self.ASIDE
            window.text(out, text, row)
            if row == self.m_row:
                window.m_x -= 4
                window.cursor(out, row)
        window.m_x = x


def moves_of(number, shared=0, own=0):
    """0x33C3B0: those of a fighter, and what its card taught."""
    def taught(skills, bits):
        return [(builds.message(SKILL_TEXTS[text], text)[0], command) for place, (
            text, command) in enumerate(skills) if bits >> place & 1]
    moves, mine = COMMANDS.get(number, ()), OWN_SKILLS.get(number, ())
    first = len(moves) - LAST.get(number, 0)
    supers = sum(1 << place for place, (_kind, rank, _rows) in enumerate(
        CARD_MOVES.get(number, ())) if rank >= 260)
    return (*moves[:first], *taught(mine, own & ~supers),
            *taught(FIRST_SKILLS, shared), *moves[first:],
            *taught(mine, own & supers))


class c_command_list:
    """The moves of one fighter, four at a time (0x33C310, 0x33CFB0)."""

    def __init__(self, x, y, number, player, taught=(0, 0)):
        self.m_x, self.m_y, self.m_style = x, y, 24 * player
        self.m_moves = moves_of(number, *taught)
        self.m_first = self.m_next = 0
        self.m_down, self.m_phase, self.m_age, self.m_off = True, 0, 0, 0

    def scroll(self, way):
        """False when there is nothing more, or it still moves."""
        following = self.m_next + way
        if self.m_phase or not way or not (
                0 <= following <= len(self.m_moves) - SEEN):
            return False
        self.m_down, self.m_next = way > 0, following
        self.m_phase, self.m_age, self.m_off = 1, 0, 0
        return True

    def step(self):
        self.m_age += 1
        away = -1 if self.m_down else 1
        if self.m_phase == 1 and self.m_age < 2:
            self.m_off += away * (1 + self.m_age)
        elif self.m_phase == 1:
            self.m_first, self.m_off, self.m_phase = (
                self.m_next, -4 * away, 2)
        elif self.m_phase == 2:
            self.m_off += away
            if self.m_off == 0:
                self.m_phase = 0

    def draw(self, out):
        x, y = self.m_x, self.m_y + self.m_off
        boxes = [(y, (72, 8, 73, 24), 1)]
        for index in range(SEEN):
            top = y + 16 + HIGH * index
            boxes += [(top, (72, 0, 73, 8), 1), (top + 8, (72, 8, 73, 9), 48),
                      (top + 56, (72, 16, 73, 23), 1)]
        boxes.append((y + 16 + HIGH * SEEN, (72, 0, 73, 16), 1))
        for top, (left, up, right, down), tall in boxes:
            out.append(sprite('window', x, top, 70.0, (
                left, up + self.m_style, right, down + self.m_style),
                scale=(WIDE, tall)))
        if self.m_first > 0:
            out.append(sprite('window', x + WIDE / 2, self.m_y + 16, 75.0,
                              ARROW, angle=-math.pi / 2, anchor=CENTRE))
        if self.m_first < len(self.m_moves) - SEEN:
            out.append(sprite('window', x + WIDE / 2, self.m_y + 272, 75.0,
                              ARROW, angle=math.pi / 2, anchor=CENTRE))
        for index, (name, command) in enumerate(
                self.m_moves[self.m_first:self.m_first + SEEN]):
            top = y + 24 + HIGH * index
            out.append(('text', x + 8, top, 0.75, name, WHITE))
            draw_command(out, command, x + WIDE - 10, top + 35)


class _c_commands_page(_c_page):
    """The lists of both; who the computer plays has none (0x33CAB0)."""

    def __init__(self, menu):
        super().__init__(menu, _c_window(), message=False)
        self.m_lists = ()

    def open(self):
        self.m_window.set_phase(OPENING)
        self.m_lists = [
            c_command_list(x, 112.0, number, player, taught)
            for player, (x, number, taught) in enumerate(zip(
                (12.0, 260.0), self.m_menu.m_numbers,
                self.m_menu.m_taught))]

    def run(self, pressed):
        if self.m_lock:
            self.m_lock -= 1
            return False
        both = pressed, self.m_menu.m_second
        for one, held in zip(
                self.m_lists, both[::-1] if self.m_menu.m_player else both):
            if one.scroll(('down' in held) - ('up' in held)):
                self.sound(CURSOR_SOUND)
            one.step()
        if 'cancel' in pressed or 'confirm' in pressed:
            self.sound(CANCEL_SOUND)
            return True
        return False

    def draw_frame(self, out):
        pass

    def draw_rows(self, out):
        for pieces, x, y in ((AROUND, 0, 88), (INSIDE, 8, 112),
                             (INSIDE, 256, 112)):
            for piece, across, down, wide, tall in pieces:
                out.append(sprite('window', x + across, y + down, 80.0,
                                  FRAME[piece], scale=(wide, tall)))
        for x, rect in ((60, (0, 32, 40, 64)), (100, (0, 0, 128, 32)),
                        (312, (40, 32, 80, 64)), (352, (0, 0, 128, 32))):
            out.append(sprite('pause', x, 88, 85.0, rect))
        for one in self.m_lists:
            one.draw(out)
        out.append(('text', 256 - text_width(HINT, HINT_SIZE) / 2, 400.0,
                    HINT_SIZE, HINT, GREY))


def _choice(label, key, choices, message=''):
    return dict(kind='choice', label=label, key=key, choices=choices,
                default=0, message=message)


def _action(label, action):
    return dict(kind='action', label=label, action=action, message='')


GAUGE = 'Default', '\u221e', '0'
ANSWERS = ('Do Nothing', 'Light Attack', 'Strong Attack', 'Super', 'Ultimate')
# 0x4FC2C8: what one can do in training.
TRAINING_ROWS = (
    _action('Command List', 'commands'), _action('Data Reset', 'reset'),
    _choice('Opponent', 'opponent', ('COM', 'Player')),
    _action('Opponent Status', 'status'),
    _choice('Display', 'display', (
        'Full Display', 'ATK', 'Command History', 'Off')),
    _choice('Ultimate Gauge', 'super', GAUGE),
    _choice('Action Gauge', 'ki', GAUGE[:2]),
    _action('Obstacle Options', 'crates'), _action('Key Config', 'keys'),
    _action('Character Change', SELECT), _action('Main Menu', MENU),
    _action('Return to Game', GOES_ON))
# 0x4FC33C, with what it says about each (0x4FC3C0).
STATUS_ROWS = (
    _choice('After Knockdown', AFTER_HIT, ANSWERS, 'Movement After Knockdown'),
    _choice('Guard', GUARDING, ('Auto-Guard', 'No Guard', 'All-Guard'),
            'Guard Settings'),
    _choice('After Guard', AFTER_GUARD, ANSWERS, 'Movement After Guarding'),
    _choice('Block', ESCAPING, (
        'Do Nothing', 'Upper Block', 'Back Block', 'Right Block',
        'Left Block', 'Random'), 'Block Settings'),
    _choice('After Block', AFTER_ESCAPE, ANSWERS, 'Movement After Blocking'),
    _choice('Move Boost', RISING, (
        'Location', 'Front Movement', 'Back Movement', 'Right Movement',
        'Left Movement', 'Random'), 'Get Up Settings'),
    _choice('After Move Boost', AFTER_RISING, ANSWERS,
            'Movement After Getting Up'),
    dict(kind='back', label='Return', message='Return to Options'))


class _c_choices_page(_c_settings_page):
    """Rows of which some have a value beside them."""

    def __init__(self, menu, rows, columns, message, window=None):
        self.m_name, self.m_rows = '', rows
        self.m_data = dict(rows=rows, columns=columns, title='')
        _c_page.__init__(
            self, menu, window or _c_window(columns, len(rows)), message)

    def values(self):
        return self.m_menu.m_training

    def choices(self, row):
        return tuple(range(len(row['choices'])))

    def begin(self):
        self._go(self.m_row if self.m_kept else 0)
        window = self.m_window
        self.m_x = 256 - (window.m_width + 16) / 2
        self.m_y = 224 - (window.m_height + 16) / 2

    m_kept = False

    def changed(self, row, value):
        self.m_menu.m_tell(row['key'])


class _c_training_page(_c_choices_page):
    """0x33E650"""

    m_kept = True                       # where one was, coming back

    def __init__(self, menu, player):
        super().__init__(menu, TRAINING_ROWS, 0x22, False, _c_title_window(
            0x22, len(TRAINING_ROWS), 38, player))
        self.m_pages = dict(
            commands=_c_commands_page(menu), keys=_c_keys_page(menu),
            status=_c_status_page(menu), crates=_c_crates_page(menu))
        self.m_ask = _c_ask_page(menu, player)

    def draw_rows(self, out):
        super().draw_rows(out)
        self.m_window.title(out, 24)

    def disabled(self, row):
        return row.get('action') == 'status' and (
            not self.values().partner())

    def run(self, pressed):
        if 'start' in pressed and not self.m_lock:
            return True
        return super().run(pressed)

    def _confirm(self, row):
        if row.get('action') == GOES_ON:
            self.sound(CONFIRM_SOUND)
            self.close()
        else:
            super()._confirm(row)

    def act(self, action):
        if action == 'reset':
            self.m_menu.m_tell(action)
        elif action in self.m_pages:
            self.open_child(self.m_pages[action])
        else:
            self.m_ask.m_kind = (SELECT, MENU).index(action)
            self.open_child(self.m_ask)


class _c_status_page(_c_choices_page):
    """0x3403A0"""

    def __init__(self, menu):
        super().__init__(menu, STATUS_ROWS, 0x22, True)

    def disabled(self, row):
        """0x340480, 0x3404C8: after what never happens."""
        values, key = self.values(), row.get('key')
        return key == AFTER_GUARD and values[GUARDING] == NEVER or (
            key == AFTER_ESCAPE and values[ESCAPING] == NOTHING)


class _c_crates_page(_c_choices_page):
    """0x33F110: what stands in the room, in pictures.

    Its marks around a row are an empty part of the picture in the beta, so
    the pointer of the other pages shows the row here.
    """

    TILES = (126.0, 88, 168), (210.0, 0, 88)        # y, rows of the picture
    POINTERS = 153.0, 241.0, 311.0
    LENGTHS = 0.0, 8.0, 16.0, 23.75                 # of the bar, by strength

    def __init__(self, menu):
        super().__init__(menu, tuple(
            _choice('', key, choices) for key, choices in zip(ROOM, (
                ('None', 'Central', 'Dotted'), ('Box', 'Pillar', 'Stand'),
                ('Low', 'Medium', 'High', 'Indestructible')))), 0, False)
        self.m_window = _c_window(size=(240.0, 294.0))

    def begin(self):
        self._go(0)
        self.m_x, self.m_y = 128.0, 80.0

    def disabled(self, row):
        """0x33FEE0: without any, the others do not matter."""
        return row['key'] != ROOM[0] and not self.values()[ROOM[0]]

    def draw_rows(self, out):
        """0x33F6B0, 0x33FD90"""
        spread, shape, strength = (self.values()[key] for key in ROOM)
        none = self.disabled(self.m_rows[1])
        light = DIMMED if none else WHITE
        out.append(sprite('crates', 153.0, 92.0, 100, (0, 224, 208, 256)))
        for (y, top, bottom), chosen, bright in zip(
                self.TILES, (spread, shape), (WHITE, light)):
            for index in range(3):
                out.append(sprite(
                    'crates', 136.0 + 80 * index, y, 90,
                    (80 * index, top, 80 * index + 80, bottom),
                    bright if index == chosen else DIMMED))
        out.append(sprite('crates', 136.0, 302.0, 90, (0, 168, 240, 224),
                          light))
        out.append(sprite('window', 160.0, 334.0, 100, (32, 48, 40, 64),
                          light, (self.LENGTHS[strength], 1.0)))
        ink = (0.15, 0.15, 0.15, 1.0) if none else (0.35, 0.35, 0.35, 1.0)
        age = self.m_window.m_age
        if self.m_row == 2 and not none:
            sway = 3.0 * math.sin(math.fmod(age, 30.0) * math.tau / 30.0)
            if strength:
                out.append(sprite('window', 184.0 - sway, 311.0, 100,
                                  (0, 48, 16, 64), ink))
            if strength < 3:
                out.append(sprite('window', 312.0 + sway, 311.0, 100,
                                  (16, 48, 0, 64), ink))
        out.append(('text', 211.0, 311.0, 0.75,
                    self.m_rows[2]['choices'][strength], ink))
        out.append(('text', 141.0, 367.0, 0.75,
                    'Set appearance conditions.', WHITE))
        out.append(sprite('window', 118.0, self.POINTERS[self.m_row], 101,
                          (16, 48, 31, 64)))


class _c_no_title:
    """Only the options show the name of a page (0x334D70)."""

    def show(self, _name=None):
        pass

    hide = show


class c_pause:
    """`step` until `m_result` is set and `done()`."""

    def __init__(self, numbers, settings=None, player=0, loses=False):
        """`numbers` are the fighters, None for one that a computer plays."""
        self.m_loses = loses
        self.m_taught = ((0, 0),) * 2           # the moves by cards
        self.m_numbers = tuple(numbers)
        self.m_settings = settings or default_settings()
        self.m_second, self.m_sounds, self.m_events = frozenset(), [], []
        self.m_title, self.m_result = _c_no_title(), None
        self.m_shade, self.m_left, self.m_player = 0.0, None, player
        self.m_manager = _c_manager()
        self.m_manager.start(self._first(player), 144.0, 160.0)

    def _first(self, player):
        return _c_pause_page(self, player)

    def available(self, row):
        return tuple(range(len(row['choices'])))

    def step(self, pressed=(), second=()):
        """One frame; returns the sounds. `pressed` by who opened it."""
        self.m_sounds, self.m_events = [], []
        self.m_second = frozenset(second)
        if self.m_left is None:
            self.m_shade = min(SHADE, self.m_shade + SHADE / FADES)
            self.m_manager.update(frozenset(pressed))
            if not (self.m_manager.busy() or self.m_manager.m_switch):
                self.m_result = self.m_result or GOES_ON
                self.m_left = FADES
        elif self.m_left:
            self.m_left -= 1
            part = self.m_left / FADES
            self.m_shade = SHADE * part if self.m_result == GOES_ON else (
                1 - (1 - SHADE) * part)
        return self.m_sounds

    def done(self):
        return self.m_left == 0

    def draw(self):
        out = []
        self.m_manager.draw(out)
        return out


class c_training_pause(c_pause):
    """That of training (0x33E140); `tell` hears what was changed."""

    def __init__(self, numbers, training, tell, settings=None, player=0):
        self.m_training, self.m_tell = training, tell
        super().__init__(numbers, settings, player)

    def _first(self, player):
        return _c_training_page(self, player)

    def step(self, pressed=(), second=()):
        left = self.m_left
        sounds = super().step(pressed, second)
        if left is None and self.m_left is not None:    # 0x33E930
            self.m_tell('crates')
        return sounds
