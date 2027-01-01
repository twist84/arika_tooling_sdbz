"""The menu in which a wish is chosen (EU beta, 0x36E080).

First whose wish it is, the card's or the whole save's; then, when there are
any, the new ones; then three lists of wishes with a description beside them.
One `step` is one game frame; `draw` returns sprites and texts in the 512x448
screen space. `tests/wish_menu_oracle.py` runs the original code beside it.
"""
import math

from arika.formats import builds
from arika.screens.native_options_data import WHITE
from arika.screens.native_options_menu import (
    CENTRE, CLOSING, HIDDEN, OPENING, SHOWN, _c_manager, _c_window,
    _follow, sprite)
from arika.screens.native_wish_data import TEXTS
from arika.screens.native_wishes import CLOSED, GENRES, NEW, OPEN, SECRET

TEXTURES = {'wish%d' % index: ('dis/shenron_mode.pix', index)
            for index in range(3)}
MOVE, CHOOSE, BACK, REFUSE = (0, 1), (0, 2), (0, 3), (0, 0)
BRACKETS = (7, 23)
START, OPEN_PAGE, RUN, CLOSE, IDLE = range(5)
RED, SAND = (1.0, 0.28, 0.28, 1.0), (0.7803922, 0.9058824, 0.6666667, 1.0)
GREY, GREEN = (0.55, 0.55, 0.55, 1.0), (0.5647059, 1.0, 0.3764706, 1.0)
BLUE_FRAME, DARK_FRAME = (32, 88), (16, 48)


def _shake(age, size, frames):
    """A quick shiver that dies down."""
    return _follow((0.0, 1.0, 0.0, -1.0), (0.0, 1.0, 2.0, 3.0),
                   math.fmod(age, 4.0)) * _follow(
                       (size, 0.0), (0.0, frames), age)


def _pulse(age):
    return 2.0 * (1.0 + math.sin(math.fmod(age, 30.0) * 0.20944))


class _c_frame(_c_window):
    """The options' window in other colours and with room at the top."""

    def __init__(self, width, height, style, scale=0.75, gap=0.0, top=0.0):
        super().__init__(scale=scale, gap=gap, size=(width, height))
        self.m_corner, self.m_top = style, top

    def draw(self, out):
        if self.m_shown <= 0.0:
            return
        x, width, height = self.m_x, self.m_width, self.m_shown
        y = self.m_y + 0.5 * (self.m_height - height)
        left, top = self.m_corner
        thin = left == DARK_FRAME[0]        # its picture has other seams
        columns = ((64, 72, x - 8.0, 1.0),
                   (68 if thin else 72, 69 if thin else 73, x, width),
                   (72 if thin else 80, 80 if thin else 88, x + width, 1.0))
        rows = ((0, 8, y - 8.0, 1.0),
                (4 if thin else 8, 5 if thin else 9, y, height),
                (8 if thin else 16, 16 if thin else 24, y + height, 1.0))
        for column, row in ((1, 1), (0, 0), (1, 0), (2, 0), (0, 1), (2, 1),
                            (0, 2), (1, 2), (2, 2)):
            first, last, px, sx = columns[column]
            upper, lower, py, sy = rows[row]
            out.append(sprite(
                'window', px, py, 80.0,
                (left + first, top + upper, left + last, top + lower),
                scale=(sx, sy)))

    def text(self, out, text, row, color=WHITE, align='edge', **more):
        super().text(out, text, row, color, align=align, offset=self.m_top,
                     **more)

    def cursor(self, out, row):
        before = len(out)
        super().cursor(out, row)
        kind, name, x, y, *rest = out[before]
        out[before] = kind, name, x, y + self.m_top, *rest


class _c_page:
    """Common life of a page (0x3337E0, 0x333920)."""

    def __init__(self, menu):
        self.m_menu, self.m_state = menu, IDLE
        self.m_manager = None

    def enter(self, manager, _parent, x, y, _pad):
        self.m_manager, self.m_x, self.m_y = manager, x, y
        self.begin()
        self.m_state = START

    def resume(self):
        """The manager has switched to this page."""

    def advance(self, pressed):
        if self.m_state == IDLE:
            return
        self.animate()
        if self.m_state == START:
            self.open()
            self.m_state = OPEN_PAGE
        if self.m_state == OPEN_PAGE:
            if not self.is_open():
                return
            self.m_state = RUN
            self.opened()
        if self.m_state == RUN:
            if not self.run(pressed):
                return
            self.close()
        if self.is_closed():
            self.m_state = IDLE
            if self.m_manager is not None:
                self.m_manager.switch(None)

    def close(self):
        if self.m_state != IDLE:
            self.m_state = CLOSE
            self.leave()

    def draw(self, out):
        if self.m_state != IDLE:
            self.draw_frame(out)
            if self.m_state == RUN:
                self.draw_rows(out)

    def begin(self):
        pass

    def opened(self):
        pass

    def sound(self, *sounds):
        self.m_menu.m_sounds.extend(sounds)

    def draw_rows(self, out):
        pass


class _c_text_page(_c_page):
    """A window with lines of text (0x364920)."""

    ALIGN = 'edge'

    def __init__(self, menu, window):
        super().__init__(menu)
        self.m_window = window
        self.m_lines = ()

    def open(self):
        self.m_window.move(self.m_x, self.m_y)
        self.m_window.set_phase(OPENING)

    def leave(self):
        self.m_window.set_phase(CLOSING)

    def animate(self):
        self.m_window.update()

    def is_open(self):
        return self.m_window.m_phase == SHOWN

    def is_closed(self):
        return self.m_window.m_phase == HIDDEN

    def run(self, _pressed):
        return False

    def color(self, _row):
        return WHITE

    def draw_frame(self, out):
        self.m_window.draw(out)

    def draw_rows(self, out):
        for row, line in enumerate(self.m_lines):
            self.m_window.text(out, line, row, self.color(row),
                               align=self.ALIGN)


class _c_description(_c_text_page):
    """What the chosen wish does (0x36F250)."""

    def __init__(self, menu):
        super().__init__(menu, _c_frame(158.0, 169.0, DARK_FRAME, 0.65, 2.0,
                                        10.0))
        self.m_wish = None

    def show(self, wish):
        self.m_wish, self.m_lines = wish, wish.describe()

    def color(self, row):
        return RED if row + 1 in self.m_wish.m_red else SAND


class _c_genre(_c_text_page):
    """The name of the list, with arrows to the others (0x36EE80)."""

    ALIGN = 'centre'

    def __init__(self, menu):
        super().__init__(menu, _c_frame(282.0, 26.0, BLUE_FRAME))
        self.m_age = 0

    def begin(self):
        self.m_age = 0

    def run(self, _pressed):
        self.m_age += 1
        return False

    def draw_rows(self, out):
        super().draw_rows(out)
        window, pulse = self.m_window, _pulse(self.m_age)
        y = window.m_y + 0.5 * window.m_height
        for x, angle in ((window.m_x - 4.0 + pulse, 0.0),
                         (window.m_x + window.m_width + 2.0 - pulse,
                          math.pi)):
            out.append(sprite('wish1', x, y, 80.0, (0, 19, 36, 50),
                              scale=(0.75, 0.75), angle=angle, anchor=CENTRE))


class _c_news(_c_text_page):
    """`You can now wish for`, once for each new wish (0x36EBB0)."""

    ALIGN = 'centre'
    WAIT = 200

    def __init__(self, menu):
        super().__init__(menu, _c_frame(333.0, 102.0, BLUE_FRAME, gap=5.0))
        self.m_wishes, self.m_place, self.m_wait = (), 0, 0

    def begin(self):
        self.m_place = self.m_wait = 0

    def open(self):
        super().open()
        self.m_menu.m_events.append('jingle')

    def opened(self):
        self.m_wait = self.WAIT

    def animate(self):
        super().animate()
        self.m_lines = (self.m_wishes[self.m_place].announce()
                        if self.m_place < len(self.m_wishes) else ())

    def run(self, pressed):
        if self.m_wait > 0:
            self.m_wait -= 1
            return False
        if 'confirm' not in pressed:
            return False
        self.m_place += 1
        return True

    def leave(self):
        super().leave()
        if self.m_place >= len(self.m_wishes):
            self.m_menu.m_events.append('music off')

    def is_closed(self):
        if not super().is_closed():
            return False
        if self.m_place < len(self.m_wishes):
            self.m_state = START
            return False
        return True


class _c_plaque:
    """One of the two big buttons (0x363F20)."""

    ARRIVING, RESTING, LEAVING, RISING = range(4)

    def __init__(self, index, x, y):
        self.m_index, self.m_x, self.m_y = index, x, y
        self.m_state, self.m_step, self.m_age = self.RESTING, 0, 0.0
        self.m_dx = self.m_dy = self.m_scale = 0.0
        self.m_light = 1.0
        self.m_new = self.m_dim = self.m_hidden = False

    def arrive(self, delay):
        self.m_state, self.m_step, self.m_age = self.ARRIVING, 0, delay
        self.m_scale, self.m_dx = 0.0, 1024.0

    def go(self, state):
        self.m_state, self.m_step, self.m_age = state, 0, 0.0
        if state == self.RISING:
            self.m_scale = self.m_dx = self.m_dy = 0.0

    def update(self):
        """One frame; true when nothing is left to wait for."""
        return (self._arrive, self._rest, self._leave, self._rise)[
            self.m_state]()

    def _next(self):
        self.m_step, self.m_age = self.m_step + 1, 0.0

    def _arrive(self):
        if self.m_step == 0:
            self.m_age -= 1.0
            if self.m_age < 0.0:
                self._next()
            return False
        self.m_age += 1.0
        if self.m_step == 1:
            self.m_dx = _follow((512.0, 0.0), (0.0, 10.0), self.m_age)
            if self.m_age > 10.0:
                self.m_dx = 0.0
                self._next()
        elif self.m_step == 2:
            self.m_dx = _shake(self.m_age, 8.0, 12.0)
            if self.m_age > 12.0:
                self.m_dx = 0.0
                self._next()
        else:
            self.m_scale = _follow(
                (0.0, 1.2, 0.8, 1.1, 0.9, 1.05, 0.95, 1.0),
                tuple(float(time) for time in range(0, 16, 2)), self.m_age)
            if self.m_age > 14.0:
                self.m_scale = 1.0
                self.m_state, self.m_step, self.m_age = self.RESTING, 0, 0.0
        return False

    def _rest(self):
        self.m_age = math.fmod(self.m_age + 1.0, 10.0)
        self.m_scale = _follow((1.0, 1.1, 1.0), (0.0, 5.0, 10.0), self.m_age)
        return True

    def _leave(self):
        self.m_age += 1.0
        self.m_dx = _follow((0.0, -512.0), (0.0, 10.0), self.m_age)
        return self.m_age >= 40.0

    def _rise(self):
        """The chosen one goes to the upper place."""
        self.m_age += 1.0
        way = 64.0 - self.m_y
        if self.m_step == 0:
            self.m_dy = _follow((0.0, way), (45.0, 50.0), self.m_age)
            if self.m_age >= 50.0:
                self.m_dy = way
                self._next()
        elif self.m_step == 1:
            self.m_dy = way + _shake(self.m_age, 8.0, 12.0)
            if self.m_age > 12.0:
                self.m_dy = way
                self._next()
                return True
        else:
            return True
        return False

    def draw(self, out):
        if self.m_hidden:
            return
        if self.m_state == self.RESTING:
            self.m_light = 0.7 if self.m_dim else 1.0
        x, y = self.m_x + self.m_dx, self.m_y + self.m_dy
        color = (self.m_light,) * 3 + (1.0,)
        for up, depth, source in (
                (0.0, 50.0, (0, 320 + 48 * self.m_index, 406,
                             368 + 48 * self.m_index)),
                (1.0, 52.0, (0, 416 + 32 * self.m_index, 221,
                             448 + 32 * self.m_index))):
            out.append(sprite('wish2', x, y - up, depth, source, color,
                              anchor=CENTRE))
        if self.m_new:
            out.append(sprite(
                'wish2', x - 146.0, y - 20.0, 55.0, (408, 320, 496, 376),
                scale=(self.m_scale, self.m_scale), anchor=CENTRE))


class _c_brackets:
    """Four corners around the chosen button (0x363390)."""

    AWAY, ARRIVING, RESTING, LEAVING = range(4)
    CORNERS = ((-95.0, -10.0, -1.0, -1.0, (0, 0, 19, 20), 8),
               (95.0, -10.0, 1.0, -1.0, (19, 0, 0, 20), 6),
               (-95.0, 10.0, -1.0, 1.0, (0, 20, 19, 0), 3),
               (95.0, 10.0, 1.0, 1.0, (19, 20, 0, 0), 1))

    def __init__(self, menu):
        self.m_menu = menu
        self.m_state = self.m_step = self.m_row = 0
        self.m_age = 0.0
        self.m_dx = self.m_dy = 0.0
        self.m_angle = self.m_scale = self.m_alpha = 0.0
        self.m_sounded = False

    def _enter(self, state, shown):
        self.m_state, self.m_step, self.m_age = state, 0, 0.0
        self.m_angle, self.m_scale, self.m_alpha = 0.0, shown, shown
        self.m_sounded = False

    def arrive(self):
        self._enter(self.ARRIVING, 0.0)
        self.m_dx, self.m_dy = -95.0, -10.0

    def leave(self):
        self._enter(self.LEAVING, 1.0)

    def _sound(self):
        if not self.m_sounded:
            self.m_sounded = True
            self.m_menu.m_sounds.append(BRACKETS)

    def update(self):
        """One frame; true when they have arrived, or have gone."""
        self.m_age += 1.0
        done = (lambda: False, self._arrive, self._rest, self._leave)[
            self.m_state]()
        if done:
            self.m_state = {self.ARRIVING: self.RESTING,
                            self.LEAVING: self.AWAY}[self.m_state]
            self.m_step, self.m_age = 0, 0.0
        return done

    def _next(self):
        self.m_step, self.m_age = self.m_step + 1, 0.0
        self.m_angle, self.m_scale, self.m_alpha = 0.0, 1.0, 1.0

    def _arrive(self):
        age = self.m_age
        if self.m_step == 0:
            if age >= 40.0:
                self._sound()
            times = 39.0, 40.0, 70.0
            self.m_angle = _follow((0.0, 12.56637, 0.0), times, age)
            self.m_scale = _follow((0.0, 9.0, 1.0), times, age)
            self.m_alpha = _follow((0.0, 0.0, 1.0), times, age)
            if age > 70.0:
                self._next()
            return False
        times = 0.0, 5.0, 10.0
        self.m_dx = _follow((-95.0, 30.0, 0.0), times, age)
        self.m_dy = _follow((-10.0, 15.0, 0.0), times, age)
        return age > 10.0

    def _rest(self):
        self.m_dx = self.m_dy = _follow(
            (0.0, 10.0, 0.0), (0.0, 30.0, 60.0), math.fmod(self.m_age, 60.0))
        return False

    def _leave(self):
        age = self.m_age
        if self.m_step == 0:
            times = 0.0, 3.0, 6.0, 14.0, 17.0
            self.m_dx = _follow((0.0, 10.0, 0.0, 0.0, -95.0), times, age)
            self.m_dy = _follow((0.0, 10.0, 0.0, 0.0, -10.0), times, age)
            if 6.0 <= age < 14.0:
                shiver = _shake(age - 6.0, 5.0, 8.0)
                self.m_dx, self.m_dy = self.m_dx + shiver, self.m_dy + shiver
            if age >= 17.0:
                self._next()
                self.m_dx, self.m_dy = -95.0, -10.0
        elif self.m_step == 1:
            self._sound()
            times = 0.0, 30.0
            self.m_angle = _follow((0.0, 12.56637), times, age)
            self.m_scale = _follow((1.0, 9.0), times, age)
            self.m_alpha = _follow((1.0, 0.0), times, age)
            if age > 30.0:
                self._next()
                self.m_alpha = 0.0
                return True
        else:
            return True
        return False

    def draw(self, out):
        if self.m_state == self.AWAY:
            return
        y = 64.0 + 64.0 * self.m_row
        for cx, cy, sx, sy, source, anchor in self.CORNERS:
            out.append(sprite(
                'wish0', 256.0 + cx + self.m_dx * sx, y + cy + self.m_dy * sy,
                60.0, source, (1.0, 1.0, 1.0, self.m_alpha),
                (self.m_scale, self.m_scale), -self.m_angle, anchor))


class _c_kind_page(_c_page):
    """Whose wish: the card's or the whole save's (0x362870)."""

    def __init__(self, menu):
        super().__init__(menu)
        self.m_help = _c_text_page(menu, _c_frame(
            333.0, 102.0, BLUE_FRAME, gap=5.0))
        self.m_choice = 0

    def begin(self):
        self.m_choice = 0
        self.m_confirmed = False
        self.m_both = self.m_menu.m_book.m_save.wishes >= 2
        self.m_plaques = [_c_plaque(index, 256.0, 64.0 + 64.0 * index)
                          for index in range(2)]
        self.m_brackets = _c_brackets(self.m_menu)

    def open(self):
        for kind, plaque in enumerate(self.m_plaques):
            plaque.m_hidden = plaque.m_hidden or kind == 1 and not self.m_both
            plaque.m_new = plaque.m_new or (
                bool(self.m_menu.m_book.fresh(kind)) and
                kind not in self.m_menu.m_told)
            plaque.arrive(10.0 * kind)
        self.m_brackets.arrive()

    def animate(self):
        self.m_help.advance(())

    def _settle(self):
        """Move everything; true when both buttons have come to rest."""
        return all([plaque.update() for plaque in self.m_plaques])

    def is_open(self):
        rest, arrived = self._settle(), self.m_brackets.update()
        return rest and (arrived or
                         self.m_brackets.m_state == _c_brackets.RESTING)

    def opened(self):
        self.m_help.enter(None, None, 84.0, 320.0, 0)
        self._choose(self.m_choice)

    def _choose(self, choice):
        self.m_choice = self.m_brackets.m_row = choice
        for kind, plaque in enumerate(self.m_plaques):
            plaque.m_dim = kind != choice
        self.m_help.m_lines = builds.message(
            TEXTS[(295, 296)[choice]])

    def run(self, pressed):
        self._settle()
        self.m_brackets.update()
        if 'confirm' in pressed:
            self.sound(CHOOSE)
            return True
        if self.m_both:
            choice = max(0, self.m_choice - 1) if 'up' in pressed else min(
                1, self.m_choice + ('down' in pressed))
            if choice != self.m_choice:
                self._choose(choice)
                self.sound(MOVE)
        return False

    def leave(self):
        self.m_help.close()
        self.m_brackets.leave()
        for kind, plaque in enumerate(self.m_plaques):
            plaque.go(_c_plaque.RISING if kind == self.m_choice
                      else _c_plaque.LEAVING)

    def is_closed(self):
        gone = self.m_brackets.update()
        gone = gone or self.m_brackets.m_state == _c_brackets.AWAY
        return self._settle() and gone

    def draw_frame(self, out):
        for plaque in self.m_plaques:
            plaque.draw(out)
        self.m_brackets.draw(out)
        self.m_help.draw(out)


class _c_wish_page(_c_page):
    """Three lists of wishes (0x36F490)."""

    ROWS, LOCK = 6, 10

    def __init__(self, menu):
        super().__init__(menu)
        self.m_window = _c_frame(282.0, 169.0, BLUE_FRAME, gap=6.0, top=10.0)
        self.m_about, self.m_title = _c_description(menu), _c_genre(menu)
        self.m_genre = self.m_row = self.m_top = 0
        self.m_kind, self.m_result = 0, None

    def begin(self):
        self.m_age = self.m_genre = 0
        self.m_result, self.m_lock = None, 0
        self.m_about.enter(None, None, 320.0, 256.0, 0)
        self.m_title.enter(None, None, 16.0, 214.0, 0)
        self._turn(0)

    def wishes(self):
        return self.m_menu.m_book.m_genres[GENRES[self.m_kind][self.m_genre]]

    def _turn(self, genre):
        self.m_genre = genre
        self.m_title.m_lines = (builds.message(
            TEXTS[(299, 300)[self.m_kind]])[genre],)
        self.m_row = self.m_top = 0
        self.m_about.show(self.wishes()[0])

    def open(self):
        self.m_window.move(16.0, 256.0)
        self.m_window.set_phase(OPENING)

    def opened(self):
        self.m_lock = self.LOCK

    def animate(self):
        self.m_window.update()
        self.m_about.advance(())
        self.m_title.advance(())

    def is_open(self):
        return self.m_window.m_phase == SHOWN

    def leave(self):
        self.m_window.set_phase(CLOSING)
        self.m_about.close()
        self.m_title.close()

    def is_closed(self):
        return self.m_window.m_phase == HIDDEN

    def run(self, pressed):
        self.m_age += 1
        self._list(pressed)
        if self.m_state != RUN:
            return False
        genre = self.m_genre
        if 'left' in pressed:
            genre = (genre - 1) % 3
        elif 'right' in pressed:
            genre = (genre + 1) % 3
        if genre != self.m_genre:
            self._turn(genre)
            self.sound(MOVE)
        return False

    def _list(self, pressed):
        """0x339C40."""
        if self.m_lock:
            self.m_lock -= 1
            return
        wishes, before = self.wishes(), self.m_row
        if 'cancel' in pressed:
            self.m_result = None
            self.close()
            self.sound(BACK)
        elif 'confirm' in pressed:
            wish = wishes[self.m_row]
            if wish.state() in (CLOSED, SECRET):
                self.sound(REFUSE, REFUSE)
            else:
                self.m_result = wish
                self.close()
                self.sound(CHOOSE)
        else:
            self.m_row = max(0, self.m_row - 1) if 'up' in pressed else min(
                len(wishes) - 1, self.m_row + ('down' in pressed))
            self.m_top = min(self.m_row, max(
                self.m_top, self.m_row - self.ROWS + 1))
            if self.m_row != before:
                self.m_about.show(wishes[self.m_row])
                self.sound(MOVE)

    def _color(self, wish):
        if wish.state() == NEW:
            age = float(self.m_age)
            light = _follow((1.0, 0.7) * 6, (
                0.0, 9.0, 10.0, 19.0, 20.0, 29.0, 30.0, 49.0, 50.0, 79.0, 80.0,
                119.0), math.fmod(age, 119.0)) if age < 120.0 else _follow(
                    (1.0, 0.7), (0.0, 40.0), math.fmod(age - 120.0, 40.0))
            return light, light, 0.3764706 * light, 1.0
        return {CLOSED: GREY, OPEN: GREEN}.get(wish.state(), WHITE)

    def draw_frame(self, out):
        self.m_window.draw(out)
        self.m_about.draw(out)
        self.m_title.draw(out)

    def draw_rows(self, out):
        window, wishes = self.m_window, self.wishes()
        window.cursor(out, self.m_row - self.m_top)
        if len(wishes) > self.ROWS:
            pulse = _pulse(self.m_age)
            for shown, x, y, angle in (
                    (self.m_top > 0, 165.0, 267.0 - pulse, 0.0),
                    (self.m_top < len(wishes) - self.ROWS, 163.0,
                     430.0 + pulse, math.pi)):
                if shown:
                    out.append(sprite(
                        'wish1', x, y, 80.0, (82, 63, 112, 99),
                        scale=(0.68, 0.68), angle=angle, anchor=CENTRE))
        for row, wish in enumerate(
                wishes[self.m_top:self.m_top + self.ROWS]):
            window.text(out, wish.title(), row, self._color(wish),
                        align='left')


class c_native_wish_menu:
    """The whole menu; `m_wish` is the chosen one at the end."""

    KIND, NEWS, LIST = range(1, 4)

    def __init__(self, book):
        self.m_book, self.m_wish = book, None
        self.m_sounds, self.m_events = [], []
        self.m_told = set()             # kinds whose new wishes were shown
        self.m_step, self.m_done = 0, False
        self.m_manager, self.m_plaque = _c_manager(), None
        self.m_kinds, self.m_news = _c_kind_page(self), _c_news(self)
        self.m_list = _c_wish_page(self)

    def done(self):
        return self.m_done

    def _idle(self):
        return not self.m_manager.busy() and not self.m_manager.m_switch

    def step(self, pressed=()):
        """Advance one frame and return the sounds it starts."""
        self.m_sounds, self.m_events = [], []
        if self.m_done:
            return ()
        self.m_manager.update(frozenset(pressed))
        if self.m_step == 0:
            self.m_manager.start(self.m_kinds, 0.0, 0.0)
            self.m_step = self.KIND
        elif self.m_step == self.KIND:
            if self.m_kinds.m_state == IDLE:
                kind = self.m_kinds.m_choice
                self.m_news.m_wishes = self.m_book.fresh(kind)
                self.m_list.m_kind = kind
                if self.m_news.m_wishes and kind not in self.m_told:
                    self.m_manager.start(self.m_news, 84.0, 320.0)
                    self.m_told.add(kind)
                self.m_plaque = _c_plaque(kind, 256.0, 64.0)
                self.m_step = self.NEWS
        elif self.m_step == self.NEWS:
            if self._idle():
                self.m_manager.start(self.m_list, 0.0, 0.0)
                self.m_step = self.LIST
        elif self._idle():
            self.m_book.seen(self.m_list.m_kind)
            if self.m_list.m_result is None:
                self.m_step = 0
            else:
                self.m_wish, self.m_done = self.m_list.m_result, True
        return tuple(self.m_sounds)

    def draw(self):
        out = []
        if self.m_done:
            return out
        self.m_manager.draw(out)
        if self.m_step >= self.NEWS:
            self.m_plaque.draw(out)
        return out
