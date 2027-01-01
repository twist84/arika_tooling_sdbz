"""EU-beta options menu: list, settings pages, windows and drawing.

Follows `CMenuOption` (0x335310) and its pages under `CMenuFuncMng` as run by
app 46 (0x4192C0): a page opens its window over five frames, runs, and closes
over five frames before the next page starts. One `step` is one game frame.

`c_native_options_menu` keeps the settings in a plain dictionary and reports
what it would draw as `sprite` and `text` tuples in the menu's 512x448 space.
`tests/options_menu_oracle.py` runs the original code beside it.

The Ranking row opens `native_ranking.py`. Not part of this model: the
memory card dialogs behind Save, Load and leaving the menu, and the fighter
gauges behind the Layout page. The dialogs are reported as events.
"""
import math

from arika.formats import builds
from arika.screens.native_fight_gauges import LOWER_FROM, PIECES
from arika.screens.native_options_data import (
    BAR_CHANGED, BAR_DEFAULT, CHANGED, DISABLED, KEY_ICONS, LAYOUT_TEXT,
    OPTIONS_LABELS, OPTIONS_MESSAGES, PAGES, POSITION_TEXT, TITLES, WHITE)
from arika.screens.native_ranking import c_native_ranking_screen

FONT_CELL = 24.0          # the menu font's width and height
ASCII_CELL = 12.0         # half a cell for one-byte characters (0x19A030)
OPEN_FRAMES = 5
TITLE_SHOW, TITLE_HIDE = 10.0, 5.0
FRAME_COUNTER_LIMIT = 999999.0
FADE_FRAMES = 15          # 0x2C08A0 is asked for 15 frames (0x4193CC)
INPUTS = ('confirm', 'cancel', 'select', 'up', 'down', 'left', 'right',
          'upper', 'lower')
CURSOR_SOUND, CONFIRM_SOUND, CANCEL_SOUND, ADJUST_SOUND = 1, 2, 3, 4
HIDDEN, OPENING, SHOWN, CLOSING = range(4)
START, OPEN, RUN, CLOSE, IDLE = range(5)
ARROW = (0, 48, 16, 64)
CENTRE, TOP_LEFT, TOP_RIGHT, BOTTOM_LEFT, BOTTOM_RIGHT = 0, 1, 3, 6, 8


def default_settings():
    """Settings as the game starts (0x48ECC8, 0x4A4DA0, 0x483900)."""
    settings = {row['key']: row['default'] for name, page in PAGES.items()
                if name != 'keys' for row in page['rows'] if 'key' in row}
    settings['keys'] = [
        {row['key']: row['default'] for row in PAGES['keys']['rows']
         if 'key' in row} for _ in range(2)]
    settings['position'] = [0, 0]
    settings['layout'] = [0, 0]
    return settings


def text_width(text, scale):
    """Width the original measures: half cells for ASCII, full otherwise."""
    return sum(ASCII_CELL if ord(letter) < 0x80 else FONT_CELL
               for letter in text) * scale


def _follow(values, times, now):
    """Piecewise-linear curve (0x2C2C10)."""
    for index in range(len(times) - 1):
        if times[index] <= now < times[index + 1]:
            part = (now - times[index]) / (times[index + 1] - times[index])
            return values[index] + (values[index + 1] - values[index]) * part
    return values[-1] if now >= times[-1] else values[0]


class _c_window:
    """Framed panel with text rows (constructor 0x337630)."""

    def __init__(self, columns=0, rows=0, scale=0.75, gap=0.0, size=None):
        self.m_scale = scale
        self.m_style = 0  # 24 for player two's frame colour
        self.m_kind = 0   # 32 for the frame that is both players'
        self.m_line = gap + FONT_CELL * scale
        self.m_width, self.m_height = size or (
            columns * ASCII_CELL * scale, 10.0 + rows * self.m_line)
        self.m_x = self.m_y = 0.0
        self.m_phase, self.m_age, self.m_shown = HIDDEN, 0.0, -1.0

    def move(self, x, y):
        self.m_x, self.m_y = x + 8.0, y + 8.0

    def set_phase(self, phase):
        self.m_phase, self.m_age = phase, 0.0
        if phase in (HIDDEN, OPENING):
            self.m_shown = -1.0 if phase == HIDDEN else 0.0
        elif phase == SHOWN:
            self.m_shown = self.m_height

    def update(self):
        if self.m_phase == HIDDEN:
            return
        self.m_age += 1.0
        step = self.m_height / OPEN_FRAMES
        if self.m_phase == OPENING:
            self.m_shown += step
            if self.m_age >= OPEN_FRAMES or self.m_shown >= self.m_height:
                self.set_phase(SHOWN)
        elif self.m_phase == CLOSING:
            self.m_shown -= step
            if self.m_age >= OPEN_FRAMES or self.m_shown <= 0.0:
                self.set_phase(HIDDEN)
        elif self.m_age > FRAME_COUNTER_LIMIT:
            self.m_age -= FRAME_COUNTER_LIMIT

    def draw(self, out):
        """Nine pieces: 8-pixel edges around a stretched middle (0x337D50)."""
        if self.m_shown <= 0.0:
            return
        x, width, height = self.m_x, self.m_width, self.m_shown
        y = self.m_y + 0.5 * (self.m_height - height)
        columns = ((64, 72, x - 8.0, 1.0), (72, 73, x, width),
                   (80, 88, x + width, 1.0))
        rows = ((0, 8, y - 8.0, 1.0), (8, 9, y, height),
                (16, 24 if self.m_kind else 23, y + height, 1.0))
        for column, row in ((1, 1), (0, 0), (1, 0), (2, 0), (0, 1), (2, 1),
                            (0, 2), (1, 2), (2, 2)):
            left, right, px, sx = columns[column]
            left, right = left + self.m_kind, right + self.m_kind
            top, bottom, py, sy = rows[row]
            top, bottom = top + self.m_style, bottom + self.m_style
            out.append(sprite('window', px, py, 80.0, (left, top, right, bottom),
                              scale=(sx, sy)))

    def text(self, out, text, row, color=WHITE, column=0, align='left',
             offset=0.0):
        """One line of text (0x338260 and 0x3380E0)."""
        if not text:
            return
        text = builds.line(text)
        x = column * ASCII_CELL * self.m_scale
        if align == 'left':
            x += 18.0
        elif align == 'edge':
            pass
        elif align == 'right':
            x = self.m_width - text_width(text, self.m_scale) - x - 18.0
        else:
            x = 0.5 * (self.m_width - text_width(text, self.m_scale))
        out.append(('text', self.m_x + x,
                    self.m_y + 5.0 + row * self.m_line + offset,
                    self.m_scale, text, color))

    def cursor(self, out, row):
        """Swaying pointer beside a row (0x3384D0)."""
        sway = _follow((0.0, 3.0, -3.0, 0.0), (0.0, 10.0, 30.0, 40.0),
                       math.fmod(self.m_age, 40.0))
        out.append(sprite('window', self.m_x + sway,
                          self.m_y + 5.0 + row * self.m_line, 86.0,
                          (16, 48, 31, 64)))

    def arrows(self, out, row, lower, higher, width):
        """Left and right arrows around a right-aligned value (0x338830)."""
        pulse = 2.0 * (1.0 + math.sin(
            math.fmod(self.m_age, 30.0) * math.tau / 30.0))
        right = self.m_x + self.m_width - 18.0
        y = (self.m_y + row * self.m_line + 5.0 +
             0.5 * self.m_line - 2.0)
        if higher:
            out.append(sprite('window', right + 1.0 + pulse, y, 85.0,
                              (16, 48, 0, 64), anchor=CENTRE))
        if lower:
            out.append(sprite('window', right - int(width) - 2.0 - pulse, y,
                              85.0, (0, 48, 16, 64), anchor=CENTRE))


def sprite(texture, x, y, depth, source, color=WHITE, scale=(1.0, 1.0),
           angle=0.0, anchor=TOP_LEFT):
    """A textured rectangle; `source` corners may be swapped to mirror it."""
    return ('sprite', texture, x, y, depth, source, color, scale, angle, anchor)


class _c_title:
    """Page heading that slides in from the left (0x3A2360, 0x3A2470)."""

    def __init__(self):
        self.m_phase, self.m_age, self.m_x = HIDDEN, 0.0, 0.0
        self.m_name = None

    def show(self, name):
        self.m_name, self.m_phase = name, OPENING
        self.m_age, self.m_x = 0.0, -512.0

    def hide(self):
        self.m_phase, self.m_age = CLOSING, 0.0

    def update(self):
        if self.m_phase == OPENING:
            self.m_age += 1.0
            self.m_x = _follow((-256.0, 0.0), (0.0, TITLE_SHOW), self.m_age)
            if self.m_age >= TITLE_SHOW:
                self.m_phase, self.m_age = SHOWN, 0.0
        elif self.m_phase == CLOSING:
            self.m_age += 1.0
            self.m_x = _follow((0.0, -256.0), (0.0, TITLE_HIDE), self.m_age)
            if self.m_age >= TITLE_HIDE:
                self.m_phase, self.m_age = HIDDEN, 0.0

    def draw(self, out):
        if self.m_name is not None:
            texture, top = TITLES[self.m_name]
            out.append(sprite(texture, self.m_x, 16.0, 90.0,
                              (0, top, 256, top + 48)))


class _c_manager:
    """Runs one page at a time (CMenuFuncMng, 0x1BF6F0)."""

    def __init__(self):
        self.m_page = self.m_next = None
        self.m_switch = False

    def start(self, page, x, y, pad=0):
        page.enter(self, None, x, y, pad)
        self.switch(page)

    def switch(self, page):
        self.m_next, self.m_switch = page, True

    def busy(self):
        return self.m_page is not None

    def update(self, pressed):
        if self.m_switch:
            self.m_page, self.m_next = self.m_next, None
            self.m_switch = False
            if self.m_page is not None:
                self.m_page.resume()
        if self.m_page is not None:
            self.m_page.advance(pressed)

    def draw(self, out):
        if self.m_page is not None:
            self.m_page.draw(out)


class _c_page:
    """Common life of a page (CMenuFuncBase, 0x333920)."""

    def __init__(self, menu, window, message=True):
        self.m_menu, self.m_window = menu, window
        self.m_message = _c_message() if message else None
        self.m_state = IDLE
        self.m_manager = self.m_parent = self.m_child = None
        self.m_x = self.m_y = 0.0
        self.m_pad = self.m_lock = self.m_row = 0

    def enter(self, manager, parent, x, y, pad):
        self.m_manager, self.m_parent, self.m_child = manager, parent, None
        self.m_x, self.m_y, self.m_pad = x, y, pad
        self.begin()
        self.m_state = START

    def begin(self):
        """Read the current settings before the page first opens."""

    def resume(self):
        self.m_lock = 2

    def open(self):
        self.m_window.move(self.m_x, self.m_y)
        self.m_window.set_phase(OPENING)
        if self.m_message is not None:
            self.m_message.enter(None, None, 32.0, 376.0, self.m_pad)

    def is_open(self):
        return self.m_window.m_phase == SHOWN

    def is_closed(self):
        return self.m_window.m_phase == HIDDEN

    def leave(self):
        self.m_window.set_phase(CLOSING)
        if self.m_message is not None:
            self.m_message.close()

    def animate(self, _pressed):
        self.m_window.update()
        if self.m_message is not None:
            self.m_message.advance(())

    def close(self):
        if self.m_state != IDLE:
            self.m_state = CLOSE
            self.leave()

    def open_child(self, child):
        child.enter(self.m_manager, self, self.m_x, self.m_y, self.m_pad)
        self.m_child = child
        if self.m_state not in (CLOSE, IDLE):
            self.close()

    def advance(self, pressed):
        if self.m_state == IDLE:
            return
        self.animate(pressed)
        if self.m_state == START:
            self.open()
            self.m_state = OPEN
        if self.m_state == OPEN:
            if not self.is_open():
                return
            self.m_state = RUN
        if self.m_state == RUN:
            if not self.run(pressed):
                return
            self.close()
        if self.is_closed():
            self.m_state = IDLE
            if self.m_child is not None:
                following, self.m_child = self.m_child, None
            else:
                following = self.m_parent
                if following is not None:
                    following.m_state = START
            if self.m_manager is not None:
                self.m_manager.switch(following)

    def run(self, pressed):
        """Handle input; true when the page closes itself."""
        raise NotImplementedError

    def sound(self, number):
        self.m_menu.m_sounds.append((0, number))

    def draw(self, out):
        """Frame, then contents once the page runs (0x333AE0)."""
        if self.m_state != IDLE:
            self.draw_frame(out)
            if self.m_state == RUN:
                self.draw_rows(out)

    def draw_frame(self, out):
        self.m_window.draw(out)
        if self.m_message is not None:
            self.m_message.draw(out)

    def draw_rows(self, out):
        raise NotImplementedError


class _c_message(_c_page):
    """Help line at the bottom of the screen (CMenuMsgBase, 0x33BBA0)."""

    def __init__(self):
        super().__init__(None, _c_window(size=(448.0, 30.0)), message=False)
        self.m_text = ''

    def run(self, _pressed):
        return False

    def draw_frame(self, out):
        if self.m_text:
            self.m_window.draw(out)

    def draw_rows(self, out):
        self.m_window.text(out, self.m_text, 0, align='centre')


class _c_options_list(_c_page):
    """The first page (CMenuOption::list, 0x335ED0-0x336000)."""

    def __init__(self, menu):
        super().__init__(menu, _c_window(0x17, len(OPTIONS_LABELS)))

    def begin(self):
        if self.m_menu.m_result != 'ranking':
            self.m_row = 0
            self.m_menu.m_result = None
            self.m_message.m_text = OPTIONS_MESSAGES[0]

    def open(self):
        super().open()
        self.m_menu.m_title.show('options')

    def leave(self):
        super().leave()
        self.m_menu.m_title.hide()

    def run(self, pressed):
        if self.m_lock:
            self.m_lock -= 1
            return False
        row, count = self.m_row, len(OPTIONS_LABELS)
        if 'cancel' in pressed:
            self.m_menu.m_result = 'main_menu'
            self.close()
            self.sound(CANCEL_SOUND)
        elif 'confirm' in pressed:
            self._select(row)
            self.sound(CONFIRM_SOUND)
        else:
            if 'up' in pressed:
                row -= 1
            elif 'down' in pressed:
                row += 1
            row %= count
            if row != self.m_row:
                self.m_row = row
                self.m_message.m_text = OPTIONS_MESSAGES[row]
                self.sound(CURSOR_SOUND)
        return False

    def _select(self, row):
        name = ('game', 'keys', 'sound', 'monitor', 'ranking', 'memory_card',
                'main_menu')[row]
        if name in ('ranking', 'main_menu'):
            self.m_menu.m_result = name
            self.close()
        else:
            self.m_menu.m_result = None
            self.open_child(self.m_menu.m_pages[name])

    def draw_rows(self, out):
        self.m_window.cursor(out, self.m_row)
        for row, label in enumerate(OPTIONS_LABELS):
            self.m_window.text(out, label, row)


class _c_settings_page(_c_page):
    """A page of settings (CMenuSelBase, update 0x336A20)."""

    def __init__(self, menu, name, **window):
        self.m_name, self.m_data = name, PAGES[name]
        self.m_rows = self.m_data['rows']
        super().__init__(menu, _c_window(
            self.m_data['columns'], len(self.m_rows), **window))

    def values(self):
        return self.m_menu.m_settings

    def begin(self):
        self._go(0)

    def open(self):
        super().open()
        self.m_menu.m_title.show(self.m_data['title'])

    def leave(self):
        super().leave()
        self.m_menu.m_title.hide()

    def _go(self, row):
        self.m_row = row
        if self.m_message is not None:
            self.m_message.m_text = self.m_rows[row]['message']

    def choices(self, row):
        """The texts and stored values a choice row offers right now."""
        return self.m_menu.available(row)

    def disabled(self, row):
        return row['kind'] == 'choice' and len(self.choices(row)) < 2

    def run(self, pressed):
        if self.m_lock:
            self.m_lock -= 1
            return False
        row = self.m_rows[self.m_row]
        if 'confirm' in pressed:
            self._confirm(row)
        elif 'cancel' in pressed:
            self.cancel()
            self.sound(CANCEL_SOUND)
        else:
            if not self.disabled(row):
                self._adjust(row, pressed)
            target = self.m_row
            if 'up' in pressed:
                target -= 1
            elif 'down' in pressed:
                target += 1
            target %= len(self.m_rows)
            if target != self.m_row:
                self._go(target)
                self.sound(CURSOR_SOUND)
        return False

    def _confirm(self, row):
        if self.disabled(row):
            return
        if row['kind'] == 'action':
            self.act(row['action'])
        elif row['kind'] == 'back':
            self.close()
        else:
            return
        self.sound(CONFIRM_SOUND)

    def cancel(self):
        self.close()

    def act(self, action):
        if action == 'defaults':
            self.values().update(
                (row['key'], row['default']) for row in self.m_rows
                if 'key' in row)

    def _adjust(self, row, pressed):
        # Right is read first; left only counts without it.
        change = 1 if 'right' in pressed else -1 if 'left' in pressed else 0
        if not change or 'key' not in row:
            return
        values, key = self.values(), row['key']
        before = values[key]
        if row['kind'] == 'number':
            after = min(row['high'], max(
                row['low'], before + change * row['step']))
        else:
            offered = self.choices(row)
            place = min(len(offered) - 1, max(
                0, offered.index(before) + change))
            after = offered[place]
        if after != before:
            values[key] = after
            self.changed(row, after)
            self.sound(CURSOR_SOUND)

    def changed(self, row, value):
        """Side effect of a new value."""

    def draw_rows(self, out):
        window = self.m_window
        window.cursor(out, self.m_row)
        for index, row in enumerate(self.m_rows):
            window.text(out, row['label'], index,
                        DISABLED if self.disabled(row) else WHITE)
            if 'key' in row:
                self._draw_value(out, index, row)

    def _draw_value(self, out, index, row):
        value = self.values()[row['key']]
        if self.has_bar(index):
            return self._draw_bar(out, index, row, value)
        if row['kind'] == 'number':
            text, lower = str(value), value > row['low']
            higher = value < row['high']
        else:
            offered = self.choices(row)
            text, place = row['choices'][value], offered.index(value)
            lower, higher = place > 0, place < len(offered) - 1
        self.draw_text(out, index, text, self.value_color(row, value))
        if index == self.m_row and (lower or higher):
            self.m_window.arrows(out, index, lower, higher,
                                 text_width(text, self.m_window.m_scale))

    def draw_text(self, out, index, text, color):
        self.m_window.text(out, text, index, color, align='right')

    def value_color(self, row, value):
        if self.disabled(row):
            return DISABLED
        return WHITE if value == row['default'] else CHANGED

    def has_bar(self, _index):
        return False

    def _draw_bar(self, out, index, row, value):
        """One 7-pixel block per step (0x33AB10, 0x33B850)."""
        x = self.m_window.m_x + self.m_data['bar_x']
        y = self.m_window.m_y + 4.0 + index * self.m_window.m_line
        color = BAR_DEFAULT if value == row['default'] else BAR_CHANGED
        for block in range(row['high']):
            filled = block < value
            left = 78 if filled else 70
            out.append(sprite('icons', x + 7.0 * block, y, 81.0,
                              (left, 107, left + 7, 123),
                              color if filled else WHITE))
        lower, higher = value > row['low'], value < row['high']
        if index == self.m_row and (lower or higher):
            self.m_window.arrows(out, index, lower, higher,
                                 row['high'] * 7 + 6)


class _c_game_page(_c_settings_page):
    def has_bar(self, index):
        return index == 1


class _c_sound_page(_c_settings_page):
    def has_bar(self, index):
        return index in (2, 3, 4)

    def changed(self, row, value):
        if row['key'] == 'voice_volume':  # plays a sample line (0x33B180)
            self.m_menu.m_events.append(('voice_sample', value))


class _c_monitor_page(_c_settings_page):
    def act(self, action):
        self.open_child(self.m_menu.m_pages[action])

    def animate(self, pressed):
        super().animate(pressed)
        self.m_menu.m_title.update()  # so its title moves at double speed

    def draw_frame(self, out):
        super().draw_frame(out)
        self.m_menu.m_title.draw(out)


class _c_memory_card_page(_c_settings_page):
    def leave(self):
        _c_page.leave(self)  # the heading stays until the list replaces it
        self.m_action = None if self.m_cancelled else (
            self.m_rows[self.m_row].get('action'))

    def is_closed(self):
        """The dialog comes once the window has gone (0x358BD0, 0x358CE0)."""
        if not super().is_closed():
            return False
        if self.m_action:
            self.m_menu.m_events.append((self.m_action, None))
            self.m_menu.m_waiting = self.m_menu.m_waits
            self.m_action = None
        return not self.m_menu.m_waiting

    def cancel(self):
        self.m_cancelled = True
        self.close()

    def begin(self):
        super().begin()
        self.m_cancelled, self.m_action = False, None

    def value_color(self, row, _value):
        return DISABLED if self.disabled(row) else WHITE


class _c_key_window(_c_settings_page):
    """One player's buttons (CMenuKeyConfig, 0x3340E0)."""

    def __init__(self, menu, player):
        super().__init__(menu, 'keys', scale=2.0 / 3.0, gap=6.0)
        self.m_player = player
        self.m_window.m_style = 24 * player

    def values(self):
        return self.m_menu.m_settings['keys'][self.m_player]

    def open(self):
        _c_page.open(self)

    def leave(self):
        _c_page.leave(self)

    def changed(self, row, value):
        if row['key'] == 'vibration' and value == 0:  # 0x364EA0
            self.m_menu.m_events.append(('vibrate', self.m_player))

    def draw_text(self, out, index, text, color):
        self.m_window.text(out, text, index, color, align='right', offset=1.95)

    def draw_rows(self, out):
        super().draw_rows(out)
        window = self.m_window
        for index, (left, top, height) in enumerate(KEY_ICONS):
            out.append(sprite('buttons', window.m_x + 20.0,
                              window.m_y + 6.0 + 22.0 * index, 83.0,
                              (left, top, left + 16, top + height)))


class _c_keys_page(_c_page):
    """Both players' windows; closing either closes both (0x334E50)."""

    def __init__(self, menu):
        super().__init__(menu, _c_window())
        self.m_managers = (_c_manager(), _c_manager())
        self.m_players = tuple(_c_key_window(menu, index) for index in range(2))

    def begin(self):
        for index, x in enumerate((24.0, 264.0)):
            self.m_managers[index].start(
                self.m_players[index], x, 96.0, index)

    def resume(self):
        pass

    def open(self):
        self.m_menu.m_title.show('keys')

    def leave(self):
        self.m_menu.m_title.hide()

    def is_open(self):
        return True

    def is_closed(self):
        return not any(manager.busy() for manager in self.m_managers)

    def animate(self, pressed):
        for index, manager in enumerate(self.m_managers):
            manager.update(self.m_menu.m_second if index else pressed)

    def run(self, _pressed):
        done = [page.m_state in (CLOSE, IDLE) for page in self.m_players]
        if not any(done):
            return False
        for page, finished in zip(self.m_players, done):
            if not finished:
                page.close()
        return True

    def draw_frame(self, out):
        for manager in self.m_managers:
            manager.draw(out)

    def draw_rows(self, _out):
        pass


class _c_adjust_page(_c_page):
    """Shared by Screen Position and Layout: a small centred panel."""

    TOP = 0.0
    LIMIT = 20

    def __init__(self, menu, name, columns, rows):
        super().__init__(menu, _c_window(columns, rows))
        self.m_name, self.m_value = name, [0, 0]
        self.m_ready = False

    def begin(self):
        self.m_value = list(self.m_menu.m_settings[self.m_name])
        self.m_ready = False

    def resume(self):
        pass

    def open(self):
        self.m_window.move(256.0 - 0.5 * (self.m_window.m_width + 16.0),
                           self.TOP)

    def leave(self):
        self.m_window.set_phase(CLOSING)

    def animate(self, _pressed):
        # The panel starts opening on the frame after the page starts.
        if self.m_state != START:
            if not self.m_ready:
                self.m_ready = True
                self.m_window.set_phase(OPENING)
            self.m_window.update()

    def is_closed(self):
        return self.m_window.m_phase == HIDDEN

    def draw_frame(self, out):
        self.m_window.draw(out)

    def run(self, pressed):
        if 'cancel' in pressed:
            self.m_menu.m_settings[self.m_name] = list(self.m_value)
            self.close()
            self.sound(CANCEL_SOUND)
            return False
        before = list(self.m_value)
        self.adjust(pressed)
        moved = self.m_value != before
        if 'select' in pressed:
            self.m_value = [0, 0]
            self.sound(CONFIRM_SOUND)
        elif moved:
            self.sound(ADJUST_SOUND)
        return False

    def _move(self, axis, pressed, steps):
        """Apply the first held direction of `steps`."""
        change = next((step for name, step in steps if name in pressed), 0)
        self.m_value[axis] = min(self.LIMIT, max(
            -self.LIMIT, self.m_value[axis] + change))


class _c_position_page(_c_adjust_page):
    """Screen Position (CMenuScreenAdjust, 0x34AA30-0x34B360)."""

    TOP = 291.2

    def __init__(self, menu):
        super().__init__(menu, 'position', 0x1A, 3)

    def adjust(self, pressed):
        self._move(1, pressed, (('up', -1), ('down', 1)))
        self._move(0, pressed, (('right', 1), ('left', -1)))

    def draw_rows(self, out):
        for row in range(2):
            self.m_window.text(out, '%s  %3d' % (
                POSITION_TEXT[row], self.m_value[row]), row, align='centre')
        self.m_window.text(out, POSITION_TEXT[2], 2, align='centre')
        # Corner marks, then a small cross at the middle.
        for x, y, flip_x, flip_y, anchor in (
                (16.0, 16.0, 0, 0, TOP_LEFT), (16.0, 432.0, 0, 1, BOTTOM_LEFT),
                (496.0, 16.0, 1, 0, TOP_RIGHT),
                (496.0, 432.0, 1, 1, BOTTOM_RIGHT),
                (256.0, 224.0, 0, 0, TOP_LEFT),
                (257.0, 225.0, 1, 1, BOTTOM_RIGHT)):
            left, right = (128, 112) if flip_x else (112, 128)
            top, bottom = (16, 0) if flip_y else (0, 16)
            out.append(sprite('window', x, y, 10.0, (left, top, right, bottom),
                              anchor=anchor))
        x, y = self.m_value
        for shown, px, py, angle in (
                (y > -self.LIMIT, 256.0, 56.0, -0.5 * math.pi),
                (y < self.LIMIT, 256.0, 392.0, 0.5 * math.pi),
                (x < self.LIMIT, 460.8, 224.0, math.pi),
                (x > -self.LIMIT, 51.2, 224.0, 0.0)):
            if shown:
                out.append(sprite('window', px, py, 15.0, ARROW, angle=angle,
                                  anchor=CENTRE))


class _c_layout_page(_c_adjust_page):
    """Layout: gauge height at the top and bottom (0x387C70-0x388770)."""

    TOP = 201.6

    def __init__(self, menu):
        super().__init__(menu, 'layout', 0x1A, 5)

    def adjust(self, pressed):
        side = 0 if 'upper' in pressed else 1 if 'lower' in pressed else None
        if side is not None:
            self._move(side, pressed, (('up', -1), ('down', 1)))

    def draw_rows(self, out):
        window = self.m_window
        for side in range(2):
            row = 2 * side
            window.text(out, LAYOUT_TEXT[side], row, align='edge')
            window.text(out, LAYOUT_TEXT[4], row, column=15, align='edge')
            window.text(out, LAYOUT_TEXT[2], row, column=20, align='edge')
            top = (214.0, 251.0)[side]
            left = (16, 48)[side]
            out.append(sprite('buttons', 255.0, top, 500.0,
                              (left, 0, left + 16, 15)))
            out.append(sprite('buttons', 294.0, top, 500.0, (48, 32, 64, 48)))
            window.text(out, str(self.m_value[side]), row + 1, align='right')
        window.text(out, LAYOUT_TEXT[3], 4, align='centre')
        for value, ends in zip(self.m_value, ((15.0, 70.0), (425.0, 441.0))):
            for shown, y, angle in (
                    (value > -self.LIMIT, ends[0], -0.5 * math.pi),
                    (value < self.LIMIT, ends[1], 0.5 * math.pi)):
                if shown:
                    out.append(sprite('window', 256.0, value + y, 20.0, ARROW,
                                      angle=angle, anchor=CENTRE))
        for value, y, height in zip(self.m_value, (83.0, 452.0), (80.0, 40.0)):
            out.append(sprite(
                'window', 256.0, value + y - 0.5 * height, 18.0,
                (10, 10, 11, 11), (1.0, 1.0, 1.0, 0.5), (512.0, height),
                anchor=CENTRE))
        for texture, x, y, z, source, scale, alpha, anchor in PIECES:
            out.append(sprite(
                texture, x, y + self.m_value[y >= LOWER_FROM], z, source,
                (1.0, 1.0, 1.0, alpha), scale, anchor=anchor))


class c_native_options_menu:
    """The options screen; call `step` once per frame, then `draw`."""

    def __init__(self, settings=None, wallpapers=False, narrators=()):
        self.m_settings = settings or default_settings()
        self.m_wallpapers = bool(wallpapers)
        self.m_narrators = tuple(narrators)
        self.m_second = frozenset()
        self.m_result = None
        # Whether someone answers the events 'save' and 'load'. The page then
        # waits for `answered()`; without it, it goes on at once.
        self.m_waits, self.m_waiting = False, False
        self.m_sounds, self.m_events = [], []
        self.m_title = _c_title()
        self.m_pages = {
            'game': _c_game_page(self, 'game'),
            'keys': _c_keys_page(self),
            'sound': _c_sound_page(self, 'sound'),
            'monitor': _c_monitor_page(self, 'monitor'),
            'memory_card': _c_memory_card_page(self, 'memory_card'),
            'position': _c_position_page(self),
            'layout': _c_layout_page(self),
        }
        self.m_list = _c_options_list(self)
        self.m_manager = _c_manager()
        self.start()

    def start(self):
        """Open the list, as after the screen has faded in."""
        self.m_manager.start(self.m_list, 32.0, 96.0)  # 0x419384

    def answered(self):
        """The memory card dialog is over."""
        self.m_waiting = False

    def available(self, row):
        """Stored values of a choice row that the player may pick."""
        if row['key'] == 'wallpaper' and not self.m_wallpapers:
            return (0,)
        if row['key'] == 'narration':
            return (0, *sorted(self.m_narrators))
        return tuple(range(len(row['choices'])))

    def reads_second(self):
        """Whether the page on screen has a window for player two."""
        return self.m_manager.m_page is self.m_pages['keys']

    def finished(self):
        """Whether the last page has closed; `m_result` says why."""
        return not self.m_manager.busy() and not self.m_manager.m_switch

    def step(self, pressed=(), second=()):
        """Advance one frame and return the sounds it starts.

        `second` holds the second controller, which only Key Config reads.
        """
        unknown = (set(pressed) | set(second)) - set(INPUTS)
        if unknown:
            raise ValueError('unknown options menu input: %r' % sorted(unknown))
        self.m_sounds, self.m_events = [], []
        self.m_second = frozenset(second)
        self.m_manager.update(frozenset(pressed))
        self.m_title.update()
        return tuple(self.m_sounds)

    def draw(self):
        """Drawing commands in submission order, without the background."""
        out = []
        self.m_manager.draw(out)
        self.m_title.draw(out)
        return out


class c_native_options_screen:
    """App 46 around the menu: fades, then run, then leave (0x4192C0).

    `m_state` is 'fade_in', 'run', 'fade_out', 'ranking' or 'done'. The
    Ranking row fades out, runs the ranking app (47) as `m_ranking` and comes
    back to the same row (0x4193E0 and 0x4194AC). Loading takes no time here.
    """

    def __init__(self, settings=None, **unlocked):
        self.m_menu = c_native_options_menu(settings, **unlocked)
        self.m_ranking = None
        self.m_entries = None               # of the ranking in the save
        self.m_state, self.m_age = 'fade_in', 0
        self.m_events = []

    def fade(self):
        """How much of the picture is covered, from 0 to 1."""
        if self.m_ranking is not None:
            return self.m_ranking.fade()
        if self.m_state == 'fade_in':
            return 1.0 - self.m_age / FADE_FRAMES
        if self.m_state == 'fade_out':
            return self.m_age / FADE_FRAMES
        return 1.0 if self.m_state == 'done' else 0.0

    def step(self, pressed=(), second=()):
        """Advance one frame; events are left in `m_events`."""
        self.m_events = []
        if self.m_state in ('fade_in', 'fade_out'):
            self.m_age += 1
            if self.m_age >= FADE_FRAMES:
                self.m_age = 0
                if self.m_state == 'fade_in':
                    self.m_state = 'run'
                elif self.m_menu.m_result == 'ranking':
                    self.m_state = 'ranking'
                    self.m_ranking = c_native_ranking_screen(
                        self.m_entries)
                else:
                    self.m_state = 'done'
            return ()
        if self.m_state == 'done':
            return ()
        if self.m_state == 'ranking':
            sounds = self.m_ranking.step(pressed, second)
            if self.m_ranking.m_state == 'done':
                self.m_state, self.m_ranking = 'fade_in', None
                self.m_menu.start()
            return sounds
        sounds = self.m_menu.step(pressed, second)
        self.m_events = list(self.m_menu.m_events)
        if self.m_menu.finished():
            self.m_state = 'fade_out'
        return sounds

    def draw(self):
        """Commands of the menu or the ranking, empty while the menu fades."""
        if self.m_ranking is not None:
            return self.m_ranking.draw()
        return self.m_menu.draw() if self.m_state == 'run' else []
