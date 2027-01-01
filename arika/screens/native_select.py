"""The EU beta's character select, one step per game frame (app 11).

Two players at most stand on one grid of fighters. `step(pressed, second)`
takes the buttons of both pads (`start` joins or changes the costume) and
returns the sounds; `draw` lists the sprites and texts of the frame, and
`m_stands` knows which fighters stand behind the grid in 3D.
`tests/select_oracle.py` runs the original code beside it.
"""
from arika.screens.native_card_frame import (
    c_card_column, c_card_frame, c_handicap_panel, c_spoken_message,
    load_hint)
from arika.screens.native_cards import (
    CANCEL, CHOSEN, EMPTY_CARD, c_corner_cursor, c_fade, c_message_window)
from arika.screens.native_options_data import WHITE
from arika.screens.native_options_menu import CENTRE, _follow, sprite
from arika.screens.native_stands import c_stands
from arika.screens.native_select_data import (
    CELLS, COLOR_ORDER, EMPTY_SQUARE, FIGHTERS, HANDICAP, HOME, LOCKED,
    NEED_CARD, RATINGS, SQUARES, STAGE, USE_CARD)

ORIGINAL, Z_SURVIVOR, VERSUS, TRAINING = 1, 2, 3, 4
MOVE, JOIN = (0, 4), (7, 13)
NOBODY = 2                          # the number of a player who is not there


def text_width(text, scale=1.0):
    return scale * sum(12 if ord(letter) < 128 else 24 for letter in text)


class c_fighter_cursor:
    """Where one player stands on the grid (0x3F05E0)."""

    CHOSEN, VOICED, CANCELLED, LOADING = 1, 2, 4, 8
    NOTHING, PICKED, LEFT, LOAD = 0, 1, 2, 3

    def __init__(self, player, fighters):
        self.m_player = self.m_pad = player
        self.m_cells = [fighter if fighter in fighters else 0
                        for fighter in CELLS]
        self.m_index, self.m_column, self.m_row = HOME[player]
        self.m_color, self.m_colors = 0, 3
        self.m_repeat = {}
        self.m_state = self.m_step = self.m_result = 0
        self.m_flags = 0
        self.m_partner = None

    def fighter(self):
        return self.m_cells[self.m_index]

    def costume(self):
        """The costume behind the chosen colour, from 0 (0x3F09C0)."""
        order = COLOR_ORDER.get(self.fighter())
        return order[self.m_color] - 1 if order else 0

    def go(self, state, step=0, result=0):
        self.m_state, self.m_step, self.m_result = state, step, result

    def place(self, fighter):
        """Stand on a fighter even while its square is locked (0x3F0A50)."""
        if fighter in CELLS:
            self.m_index = CELLS.index(fighter)
            self.m_row, self.m_column = divmod(self.m_index, 4)

    def next_color(self):
        """The next allowed colour, wrapping around (0x2CB350)."""
        for color in (*range(self.m_color + 1, 10), *range(10)):
            if self.m_colors >> color & 1:
                self.m_color = color
                return

    def clashes(self):
        return (self.m_index == self.m_partner.m_index
                and self.m_color == self.m_partner.m_color)

    def reset_color(self, together, color=0, colors=3):
        """0x3F0C30."""
        self.m_colors, self.m_color = colors, color
        if together and self.clashes():
            self.m_color = 0
            if self.clashes():
                self.m_color = 1

    def recolor(self, pressed, together):
        """`start` takes the next costume (0x3F0B90)."""
        if 'start' in pressed:
            self.next_color()
            if together and self.clashes():
                self.next_color()

    def _axis(self, pressed, ahead, back):
        """One step per press; a held button skips every other event."""
        for name, other, step in ((ahead, back, 1), (back, ahead, -1)):
            if name in pressed:
                count = self.m_repeat.get(name, 0)
                self.m_repeat[name] = (count + 1) % 2
                self.m_repeat[other] = 0
                return step if count == 0 else 0
        self.m_repeat[ahead] = self.m_repeat[back] = 0
        return 0

    def move(self, pressed):
        """Four directions with wrapping; the last row has two squares."""
        across = self._axis(pressed, 'right', 'left')
        if across:
            self.m_column = (self.m_column + across) % 4
            if self.m_row == 4 and self.m_column >= 2:
                self.m_column = 0 if across > 0 else 1
        down = self._axis(pressed, 'down', 'up')
        if down:
            self.m_row = (self.m_row + down) % 5
            if self.m_row == 4:
                self.m_column = int(self.m_column >= 2)
            elif self.m_row == (0 if down > 0 else 3):
                self.m_column = 1 if self.m_column == 0 else 2
        return bool(across or down)

    def choose(self, pressed, together, sounds):
        """One frame of choosing (0x3F06F0); returns what was decided."""
        if self.move(pressed):
            sounds.append(MOVE)
        index = self.m_column + 4 * self.m_row
        if index != self.m_index:
            self.m_index = index
            if together and self.clashes():
                self.next_color()
        else:
            self.recolor(pressed, together)
        if 'confirm' in pressed:
            if not self.fighter():
                return self.NOTHING
            sounds.append(CHOSEN)
            self.m_flags |= self.CHOSEN
            return self.PICKED
        if 'cancel' in pressed:
            sounds.append(CANCEL)
            self.m_flags |= self.CANCELLED
            return self.LEFT
        if 'select' in pressed and not (
                self.m_partner.m_flags & self.LOADING):
            sounds.append(CHOSEN)
            self.m_flags |= self.LOADING
            return self.LOAD
        return self.NOTHING


class c_name_panel:
    """Name, player number and ratings below the grid (0x3506D0)."""

    HIDDEN, OPENING, OPEN, CLOSING = range(4)
    FRAMES = 50
    SWAY = ((-17.0, -3.0), (12.0, 6.0), (-12.0, 15.0), (6.0, 20.0))

    def __init__(self, player):
        self.m_player = player
        self.m_state, self.m_age = self.HIDDEN, 0
        self.m_hint = False
        self.m_x, self.m_y = (-256.0, 768.0)[player], 576.0
        self.m_height = 1.0
        self.m_fighter = None
        self.m_typed, self.m_type_age, self.m_rated = 0, 0, 0
        self.m_sway, self.m_sway_age = 0, 0
        self.m_shift = self.SWAY[0]

    def set(self, fighter):
        """Another fighter types its name anew (0x3516D0)."""
        if fighter != self.m_fighter:
            self.m_fighter = fighter
            self.m_typed = self.m_type_age = self.m_rated = 0

    def open(self):
        if self.m_state != self.OPEN:
            self.m_state = self.OPENING

    def close(self):
        if self.m_state != self.HIDDEN:
            self.m_state = self.CLOSING

    def update(self):
        if self.m_state in (self.OPENING, self.CLOSING):
            age = float(self.m_age)
            # These follow whole numbers (0x2D19D0).
            self.m_x, self.m_y, self.m_height = (
                float(int(_follow(values, times, age))) for values, times in (
                    (((-256.0, 0.0), (768.0, 256.0))[self.m_player],
                     (0.0, 10.0)),
                    ((512.0, 286.0), (0.0, 10.0)),
                    ((0.0, 1.0), (20.0, 30.0))))
            if self.m_state == self.OPENING:
                if self.m_age >= self.FRAMES:
                    self.m_state = self.OPEN
                else:
                    self.m_age += 1
            elif self.m_age <= 0:
                self.m_state = self.HIDDEN
            else:
                self.m_age -= 1
        elif self.m_state == self.OPEN:
            self._run()
        times = 0.0, 50.0
        start, end = self.SWAY[self.m_sway], self.SWAY[(self.m_sway + 1) % 4]
        self.m_shift = tuple(_follow(pair, times, float(self.m_sway_age))
                             for pair in zip(start, end))

    def _run(self):
        if self.m_sway_age > 60:
            self.m_sway, self.m_sway_age = (self.m_sway + 1) % 4, 0
        self.m_sway_age += 1
        if self.m_fighter is None:
            return
        self.m_rated = min(self.m_rated, 25) + 1
        if self.m_type_age > 5 and 2 * self.m_typed < len(
                RATINGS[self.m_fighter][0]):
            self.m_typed, self.m_type_age = self.m_typed + 1, 0
        self.m_type_age += 1

    def draw(self, out, fade=0.0):
        if self.m_state == self.HIDDEN:
            return
        x, y, player = self.m_x, self.m_y, self.m_player
        halves = (('custom20', (0, 0, 128, 128)), ('custom21', (0, 0, 128, 128)))
        if player:
            halves = (('custom21', (128, 0, 0, 128)),
                      ('custom20', (128, 0, 0, 128)))
        for index, (texture, rect) in enumerate(halves):
            out.append(sprite(texture, x + 128.0 * index, y, 1.0, rect))
        if self.m_age > 10 and self.m_typed:
            text = RATINGS[self.m_fighter][0][:2 * self.m_typed]
            out.append(('text', x + 135.0 - 0.5 * text_width(text), 296.0, 1.0,
                        text, (1.0, 1.0, 1.0, 1.0 - fade)))
        if self.m_age > 20:
            out.append(sprite('custom23', x + (81.0, 172.0)[player], y + 70.0,
                              2.0, (36, 0, 61, 49), WHITE,
                              (1.0, self.m_height), anchor=CENTRE))
        if self.m_age > 30:
            out.append(sprite(
                'custom23', x + (68.0, 157.0)[player] + self.m_shift[0],
                y + 48.0 + self.m_shift[1], 3.0, (0, 0, 35, 36)))
            top = 16 * self.m_sway
            out.append(sprite('custom23', x + (49.0, 140.0)[player], y + 97.0,
                              2.0, (64, top, 128, top + 16)))
        if self.m_age > 40 and self.m_rated:
            self._ratings(out, x, y + 45.0)
        if self.m_state == self.OPEN and self.m_hint:
            load_hint(out, (17.0, 281.0)[player], 421.0, 0.0)

    def _ratings(self, out, x, y):
        out.append(sprite('custom23', x + (112.0, 50.0)[self.m_player], y, 2.0,
                          (0, 62, 39, 128)))
        for column in range(5):
            if self.m_rated <= 5 * column:
                continue
            for row, rating in enumerate(RATINGS[self.m_fighter][1]):
                out.append(sprite(
                    'custom23', x + (158.0, 96.0)[self.m_player]
                    + 10.0 * column, y + 18.0 * row, 2.0, (40, 62, 47, 74),
                    (1.0, 1.0, 1.0, 1.0 if rating > column else 0.5)))


def draw_squares(out, cells, left, top, age):
    """The fighters' squares, which fall in one after another (0x350440)."""
    for index, fighter in enumerate(cells):
        row, column = divmod(index, 4)
        column += row == 4
        delay = 2.0 * (column % 2) + 2.0 * (4 - row)
        out.append(sprite(
            SQUARES.get(fighter, EMPTY_SQUARE), left + 46.0 * column,
            _follow((-50.0, top + 51.0 * row), (delay, 8.0 + delay),
                    float(age)), 1.0, (0, 0, 64, 64)))


class c_fighter_grid:
    """The squares, both corner cursors and both name panels (0x2C2D50)."""

    CLOSED, OPENING, OPEN, CLOSING = range(4)
    LEFT, TOP = 155.0, 11.0

    def __init__(self, cells, sounds):
        self.m_cells, self.m_sounds = cells, sounds
        self.m_state, self.m_age = self.CLOSED, 0
        self.m_count = 0
        self.m_strip_age, self.m_slide_age = [0, 0], [0, 0]
        self.m_strip_x = [-331.0, 645.0]
        self.m_shown = [False, False]
        self.m_panels = c_name_panel(0), c_name_panel(1)
        self.m_cursors = tuple(c_corner_cursor(
            'custom22', 'custom24', 'custom43', (7.9, 11.0), (0.0, 0.0, 15.0),
            9.0, 4.0, kind=player, sign_offset=(-22.0, 9.0)[player])
            for player in range(2))
        for cursor in self.m_cursors:
            cursor.m_flash_scale = 0.8, 1.0

    def update(self):
        if self.m_state == self.OPENING:
            self.m_age += 1
            if self.m_age >= 18:
                self.m_state = self.OPEN
        elif self.m_state == self.CLOSING:
            self.m_age -= 1
            if self.m_age <= 0:
                self.m_state = self.CLOSED
        for cursor, panel in zip(self.m_cursors, self.m_panels):
            cursor.update()
            panel.update()

    def ask(self, player, state):
        self.m_sounds += self.m_cursors[player].set(state)

    def squares(self, closing):
        """Bring the squares in or send them off; true when done (0x2C34BC)."""
        if self.m_state in (self.OPENING, self.CLOSING):
            return False
        if closing:
            if self.m_count < 0:
                self.m_count = 0
                return True
            if self.m_count == 1 and self.m_state != self.CLOSED:
                self.m_state = self.CLOSING
            self.m_count -= 1
            return False
        if self.m_count > 10:
            self.m_count = 1
            return True
        if self.m_count == 0 and self.m_state != self.OPEN:
            self.m_state = self.OPENING
        self.m_count += 1
        return False

    def slide(self, player, closing):
        """One player's strip, cursor and name; true when done (0x2C3850)."""
        ages, panel = self.m_slide_age, self.m_panels[player]
        self.m_strip_x[player] = _follow(
            ((-331.0, -1.0, -31.0), (645.0, 315.0, 345.0))[player],
            (0.0, 8.0, 10.0), float(ages[player]))
        still = not self.m_cursors[player].busy()
        if closing:
            if ages[player] <= 0 and panel.m_state == panel.HIDDEN and still:
                ages[player], self.m_shown[player] = 0, False
                return True
            self.ask(player, c_corner_cursor.LEAVING)
            panel.close()
            ages[player] -= 1
            return False
        if ages[player] >= 10 and panel.m_state == panel.OPEN and still:
            ages[player] = 10
            return True
        self.ask(player, c_corner_cursor.ARRIVING)
        panel.open()
        self.m_shown[player] = True
        ages[player] += 1
        return False

    def strip(self, player, closing):
        """0x2C3670: `slide` with a second count of its own."""
        ages = self.m_strip_age
        done = self.slide(player, closing)
        if closing:
            if ages[player] <= 0 and done:
                self.m_shown[player] = False
                return True
            ages[player] = max(0, ages[player] - 1)
            return False
        if ages[player] >= 10 and done:
            return True
        self.m_shown[player] = True
        ages[player] = min(10, ages[player] + 1)
        return False

    def draw(self, out, indices, fade=0.0):
        if self.m_state != self.CLOSED:
            self._draw_squares(out)
        for player, index in enumerate(indices):
            row, column = divmod(index, 4)
            cursor = self.m_cursors[player]
            cursor.m_position = (
                self.LEFT + 32.5 + 46.0 * (column + (row == 4)),
                self.TOP + 31.0 + 51.0 * row, 15.0)
            if self.m_shown[player]:
                self._draw_strip(out, player)
            cursor.draw(out)
            if self.m_shown[player]:
                self.m_panels[player].draw(out, fade)

    def _draw_squares(self, out):
        draw_squares(out, self.m_cells, self.LEFT, self.TOP, self.m_age)

    def _draw_strip(self, out, player):
        """`Select your character` behind the squares (0x2C1770)."""
        x, shift = self.m_strip_x[player], (33.0, 15.0)[player]
        left = (48, 88)[player]
        for texture, across, y, z, rect in (
                ('custom49', 0.0, 32.0, 3.0, (0, 0, 128, 71)),
                ('custom50', 128.0, 32.0, 3.0, (0, 0, 70, 71)),
                ('custom49', shift, 39.0, 5.0, (0, 71, 128, 127)),
                ('custom50', 128.0 + shift, 39.0, 5.0, (0, 71, 23, 127)),
                ('custom23', (39.0, 119.0)[player], 87.0, 4.0,
                 (left, 87, left + 41, 128))):
            out.append(sprite(texture, x + across, y, z, rect))


class c_card_driver:
    """What one player does beside the grid (0x4080B0)."""

    USED, LOAD, CANCELLED = 2, 4, 8

    def __init__(self, player, screen):
        self.m_player, self.m_screen = player, screen
        self.m_frame = c_card_frame(player)
        self.m_handicap = c_handicap_panel(player)
        self.m_list = c_card_column(screen.m_saves, player,
                                    screen.m_mode != Z_SURVIVOR)
        self.m_card, self.m_number = EMPTY_CARD, (0, 0)
        self.m_step = self.m_flags = 0
        self.m_back = False
        self.m_stage = None

    def _update(self, pressed):
        self.m_screen.m_sounds += self.m_handicap.update(pressed)
        self.m_screen.m_sounds += self.m_frame.update(pressed)

    # -- the list of cards ----------------------------------------------------

    def open_list(self):
        self.m_step = 1
        self.m_list.m_sounds = self.m_screen.m_sounds
        self.m_list.open()
        self.m_flags = 0

    def choose_card(self, pressed, cursor, partner):
        """Run the list; returns its answer once it is gone (0x4094E0)."""
        cards, sounds = self.m_list, self.m_screen.m_sounds
        sounds += cards.update(pressed)
        cards.m_sounds = sounds
        answer = None
        if self.m_step == 1:
            if cards.is_open():
                self.m_step = 2
        elif self.m_step == 2:
            if not cards.running():
                cards.close()
                self.m_step = 3
            self.m_card, self.m_number = cards.card(), cards.place()
            if self.m_card.valid:
                cursor.place(self.m_card.fighter)
                cursor.reset_color(partner is not None, self.m_card.color,
                                   self.m_card.colors)
        elif cards.is_closed():
            self.m_step, answer = 0, cards.m_result
            if answer == cards.LEFT:
                self.m_flags |= self.CANCELLED
            elif answer == cards.LOADING and not (
                    partner and partner.m_flags & self.LOAD):
                self.m_flags |= self.LOAD
        if partner:
            for one, other in ((self, partner), (partner, self)):
                one.m_list.m_partner = other.m_number if (
                    other.m_list.m_picked or other.m_flags & self.USED
                ) and other.m_card.valid else None
        return answer

    # -- the chosen card ------------------------------------------------------

    def _ask(self):
        message = c_spoken_message
        marks = {0: message.GREEN, 1: message.GREEN}
        if not self.m_card.skills():
            marks[3] = message.DIM
        self.m_frame.m_message.show(USE_CARD, (2, 3), default=-1, marks=marks)

    def use_card(self, pressed, cursor, together):
        """`Use this card?` (0x408530); returns the answer when it is given."""
        frame, answer = self.m_frame, None
        message, panel, skills = (frame.m_message, frame.m_card,
                                  frame.m_skills)
        if self.m_step == 1:
            frame.reset()
            cursor.place(self.m_card.fighter)
            cursor.reset_color(together, self.m_card.color, self.m_card.colors)
            self._ask()
            frame.show(frame.MESSAGE)
            frame.open()
            panel.show(self.m_card, self.m_number)
            self.m_step = 2
        if self.m_step == 2:
            if frame.is_open():
                self.m_screen.m_stands.show(self.m_player)
                self.m_step = 3
        elif self.m_step == 3:
            cursor.recolor(pressed, together)
            if message.gone():
                if message.m_choice == 0:
                    self.m_card.color = cursor.m_color
                    self.m_flags |= self.USED
                    self.m_step = 7
                elif message.m_choice == 1:
                    frame.show(frame.SKILLS)
                    skills.m_mode = skills.LOOK
                    panel.m_browsing = True
                    self.m_step = 6
                else:
                    self.drop_card(cursor)
                    panel.m_forgotten = True
                    panel.leave()
                    self.m_step = 0
                    return False
        elif self.m_step == 6:
            skills.m_skill = panel.skill()
            if skills.m_mode == skills.REST:
                panel.m_browsing = False
                self._ask()
                frame.show(frame.MESSAGE)
                self.m_step = 3
        elif self.m_step == 7:
            cursor.m_flags |= cursor.CHOSEN
            self.m_step = 0
            return True
        self.m_screen.m_sounds += frame.update(pressed)
        return answer

    def drop_card(self, cursor):
        """0x4090D0."""
        self.m_card, self.m_number = EMPTY_CARD, (0, 0)
        self.m_flags &= ~self.USED
        cursor.m_flags &= ~cursor.CHOSEN

    def put_away(self, pressed):
        """Close everything beside the grid; true when it is gone (0x408400)."""
        frame, cards = self.m_frame, self.m_list
        if self.m_step == 1:
            frame.m_message.leave()
            frame.m_card.leave()
            frame.close()
            cards.m_sounds = self.m_screen.m_sounds
            cards.close()
            self.m_handicap.close()
            self.m_step = 2
        if (frame.is_closed() and cards.is_closed()
                and self.m_handicap.is_closed() and frame.m_card.gone()):
            self.m_step = 0
            return True
        self.m_screen.m_sounds += frame.update(pressed)
        self.m_screen.m_sounds += cards.update(pressed)
        self.m_screen.m_sounds += self.m_handicap.update(pressed)
        return False

    # -- Versus ---------------------------------------------------------------

    def _say(self, lines):
        message = c_spoken_message
        self.m_frame.m_message.show(lines, flags=message.KEEP,
                                    marks={0: message.GREEN})

    def versus(self, pressed, cursor):
        """Handicap, then the stage for one player (0x408AA0)."""
        panel, frame = self.m_handicap, self.m_frame
        if self.m_step == 0:
            panel.open()
            panel.reset(self.m_player == 0)
            self._say(HANDICAP)
            frame.show(frame.MESSAGE)
            frame.open()
            self.m_back, self.m_step = False, 1
        elif self.m_step == 1:
            if frame.is_open() and panel.is_open():
                panel.run(panel.HANDICAP)
                self.m_step = 2
        elif self.m_step in (2, 3):
            if panel.m_mode == panel.REST:
                self._versus_answer()
        elif panel.is_closed() and frame.is_closed():
            self.m_step = 0
            if self.m_back:
                self.drop_card(cursor)
            return True
        self._update(pressed)
        return False

    def _versus_answer(self):
        panel = self.m_handicap
        if panel.m_back and self.m_step == 3:
            panel.run(panel.REST)
            self.m_step = 0
        elif not panel.m_back and panel.m_with_stage and self.m_step == 2:
            panel.run(panel.STAGE)
            self._say(STAGE)
            self.m_step = 3
        else:
            self.m_back = panel.m_back
            self.m_stage = panel.stage() if panel.m_with_stage else None
            panel.close()
            self.m_frame.close()
            self.m_step = 4

    def draw(self, out, fade):
        self.m_frame.draw(out, fade)
        self.m_list.draw(out, fade)
        self.m_handicap.draw(out)


class c_native_select_screen:
    """The whole screen for one of the four game modes."""

    ARRIVING, CHOOSING, LOADING, LEAVING, NOTICE, DONE = range(6)
    WAIT = 75

    def __init__(self, mode=ORIGINAL, cards=(), second=False,
                 fighters=FIGHTERS - LOCKED, player=0, others=()):
        # The cards of both saves; `others` are those of the second one.
        self.m_mode, self.m_saves = mode, (tuple(cards), tuple(others))
        self.m_sounds = []
        self.m_cursors = [c_fighter_cursor(index, fighters)
                          for index in range(2)]
        for cursor, partner in zip(self.m_cursors, self.m_cursors[::-1]):
            cursor.m_partner = partner
        self.m_grid = c_fighter_grid(self.m_cursors[0].m_cells, self.m_sounds)
        self.m_active = player
        self.m_other = 1 - player if second and mode != TRAINING \
            else NOBODY
        self.m_second = False           # Training: choosing the second fighter
        self.m_waits = [0, 0]
        self.m_drivers = c_card_driver(0, self), c_card_driver(1, self)
        self.m_stands = c_stands()
        self.m_window = c_message_window(hint=True)
        self.m_notice = 0
        self.m_state, self.m_result = self.ARRIVING, None
        self.m_events = []
        self.m_waiting = self.m_answer = None
        self.m_from_notice = False
        self.m_fade = c_fade()
        self.m_fade.start(False)
        self.m_started = False
        for index in self._present():
            self.m_cursors[index].m_state = 1
        if self.m_other != NOBODY:
            self._avoid(self.m_other)

    def _present(self):
        return [index for index in (self.m_active, self.m_other)
                if index != NOBODY]

    def _avoid(self, player):
        cursor = self.m_cursors[player]
        cursor.m_color = 0
        if cursor.clashes():
            cursor.m_color = 1

    # -- one frame ------------------------------------------------------------

    def step(self, pressed=(), second=()):
        """Advance one frame; returns the sounds."""
        self.m_sounds.clear()
        self.m_events = []
        if self.m_started:
            self.m_fade.update()
        self.m_started = True
        self.m_pads = tuple(pressed), tuple(second)
        self.m_grid.update()
        leaves = self.m_state == self.LEAVING
        (self._arrive, self._choose, self._load, self._leave, self._warn,
         self._finish)[self.m_state]()
        if not leaves and self.m_state != self.ARRIVING:
            self.m_stands.step([(cursor.fighter(), cursor.costume()) if (
                player in self._present()) else (0, 0)
                for player, cursor in enumerate(self.m_cursors)])
        return tuple(self.m_sounds)

    def _arrive(self):
        self._join()
        if self.m_mode == Z_SURVIVOR and not self._any_card():
            self.m_state = self.NOTICE
            self._rest()
        elif self.m_grid.squares(False):
            self.m_state = self.CHOOSING

    def _rest(self):
        for cursor in self.m_cursors:
            cursor.m_state = 0

    def _any_card(self):
        return any(card.valid for held in self.m_saves for card in held)

    def _choose(self):
        if not self._players():
            return
        cursors, drivers = self.m_cursors, self.m_drivers
        if any(one.m_flags & one.CANCELLED for one in (*cursors, *drivers)):
            self.m_state = self.LEAVING
            self._rest()
        elif (any(cursor.m_flags & cursor.LOADING for cursor in cursors)
              or any(driver.m_flags & driver.LOAD for driver in drivers)):
            self.m_state = self.LOADING
            self._rest()
        else:
            self.m_state = self.DONE
            if self.m_mode != ORIGINAL:
                self.m_fade.start(True)

    def _load(self):
        """Clear the screen for the memory card dialog (0x3FC6B0)."""
        for player, cursor in enumerate(self.m_cursors):
            driver = self.m_drivers[player]
            if cursor.m_state == 0:
                if player not in self._present():
                    cursor.m_state = 3
                    return
                cursor.m_state = driver.m_step = 1
            if cursor.m_state == 1:
                if driver.put_away(()):
                    cursor.m_state = 2
            elif cursor.m_state == 2:
                if (self.m_grid.strip(player, True)
                        and self.m_grid.squares(True)):
                    cursor.m_state = 3
                    self._ask_to_load(player, cursor, driver)
            elif cursor.m_state == 4 and self.m_answer:
                self._after_loading(self.m_answer[0], player)
                return

    def _ask_to_load(self, player, cursor, driver):
        alone = self.m_mode in (TRAINING, Z_SURVIVOR)
        if self.m_mode != TRAINING and not (
                driver.m_flags & driver.LOAD
                or cursor.m_flags & cursor.LOADING or self.m_from_notice):
            return
        if alone and player != self.m_active:
            return
        if self.m_waiting is None:
            self.m_waiting = player
            self.m_events.append(('load', player))
            self.m_drivers[player].m_step = 1
            self.m_cursors[player].m_state = 4

    def loaded(self, cards=None, others=()):
        """End the memory card dialog, with the cards of both saves if it read
        one of them.

        The dialog belongs to another part of the program, so the screen waits
        for this call after the event ('load', player).
        """
        if cards is not None:
            self.m_saves = tuple(cards), tuple(others)
        self.m_answer = (cards is not None,)

    def _after_loading(self, changed, asked):
        """0x3FC9C0 and the end of the loading state."""
        for player in range(2):
            cursor, driver = self.m_cursors[player], self.m_drivers[player]
            cursor.m_state = cursor.m_step = cursor.m_result = 0
            cursor.m_flags &= ~cursor.LOADING
            had_card = driver.m_card.valid
            driver.m_list.reset(*self.m_saves, newest=changed)
            driver.m_list.m_partner = None
            driver.m_flags &= ~(driver.LOAD | driver.USED)
            if changed and player in self._present():
                if player == self.m_other and self.m_mode == TRAINING:
                    self.m_stands.show(player, False)
                    self.m_other, self.m_second = NOBODY, False
                if had_card:
                    driver.drop_card(self.m_cursors[asked])
                    cursor.m_flags = 0
        for player in self._present():
            cursor = self.m_cursors[player]
            cursor.m_state = 1
            if player == self.m_other and cursor.clashes():
                cursor.next_color()
        self.m_waiting = self.m_answer = None
        self.m_from_notice = False
        self.m_state = self.ARRIVING

    def _leave(self):
        self.m_fade.start(True)
        self.m_result = 'menu'

    def _warn(self):
        """Z Survivor needs a card (0x3FCC30).

        Both players go through the same steps and share the window, which
        therefore moves at twice the speed when two of them are there.
        """
        self.m_stands.hide()
        for player, cursor in enumerate(self.m_cursors):
            driver = self.m_drivers[player]
            if cursor.m_state == 0:
                if player not in self._present():
                    cursor.m_state = 3
                    return
                cursor.m_state = driver.m_step = 1
            if cursor.m_state == 1:
                if driver.put_away(()):
                    cursor.m_state = 2
            elif cursor.m_state == 2:
                if (self.m_grid.strip(player, True)
                        and self.m_grid.squares(True)):
                    self.m_window.m_player = player
                    self.m_window.m_state = self.m_window.HIDDEN
                    self.m_window.m_age, self.m_notice = 0, 1
                    cursor.m_state = 4
            elif cursor.m_state == 4 and self._notice():
                self._rest()
                if self.m_window.m_loading:
                    self.m_from_notice, self.m_state = True, self.LOADING
                else:
                    self.m_state = self.LEAVING
                    self._leave()
                return

    def _notice(self):
        """One step of the window; true once it is gone (0x4059A0)."""
        window = self.m_window
        if self.m_notice == 1:
            window.show(NEED_CARD, window.CANCELLED)
            window.open()
            self.m_notice = 2
        elif self.m_notice == 2:
            if window.is_open() and not window.busy():
                window.close()
                self.m_notice = 3
        elif window.is_closed():
            self.m_notice = 0
            return True
        self.m_sounds += window.update(self.m_pads[window.m_player])
        return False

    def _finish(self):
        if self._join() and self.m_other != NOBODY:
            self.m_state = self.ARRIVING
            self.m_cursors[self.m_active].go(2)
        if self.m_state == self.ARRIVING:
            return
        gone = [self.m_grid.strip(player, True) for player in range(2)]
        if (self.m_grid.squares(True) and all(gone)
                and not self.m_fade.busy()):
            self.m_result = ('ladder' if self.m_other == NOBODY
                             or self.m_mode == TRAINING else 'stage')
            self.m_stands.hide()

    # -- both players ---------------------------------------------------------

    def _join(self):
        """Another player, or the second fighter, comes in (0x3FBAC0)."""
        joined, sound = False, True
        if self.m_mode == TRAINING:
            flags = self.m_cursors[self.m_active].m_flags
            if flags & c_fighter_cursor.CHOSEN and not self.m_second:
                self.m_second, joined, sound = True, True, False
            self.m_grid.m_cursors[1 - self.m_active].m_kind = 2
            self.m_drivers[1 - self.m_active].m_list.m_cursor.m_kind = 2
        elif self.m_other == NOBODY:
            if self.m_mode == VERSUS:
                joined, sound = True, False
            elif self.m_mode == ORIGINAL:
                joined = 'start' in self.m_pads[1 - self.m_active]
        if not joined:
            return False
        self.m_other = 1 - self.m_active
        if self.m_mode == TRAINING:
            self.m_cursors[self.m_other].m_pad = self.m_active
        if sound:
            self.m_sounds.append(JOIN)
        self._avoid(self.m_other)
        self.m_cursors[self.m_other].m_state = 1
        return True

    def _players(self):
        """Run both players; true when nobody has anything left (0x3FC1F0)."""
        if self._join():
            return False
        steps = {1: self._begin, 2: self._again, 3: self._on_grid,
                 4: self._from_list, 5: self._ask_card, 6: self._on_grid,
                 10: self._versus}
        for player, cursor in enumerate(self.m_cursors):
            if cursor.m_state == 8:
                return True
            if cursor.m_state == 9:
                cursor.m_state = 10 if self.m_mode == VERSUS else 11
            elif cursor.m_state in steps:
                steps[cursor.m_state](player, cursor)
        return all(self.m_cursors[player].m_state == 11
                   for player in self._present())

    def _begin(self, player, cursor):
        """0x3FCDF0."""
        driver = self.m_drivers[player]
        if cursor.m_flags & cursor.CHOSEN:
            cursor.m_state, cursor.m_step = 2, int(driver.m_card.valid)
            if self.m_mode == VERSUS:
                cursor.m_state, cursor.m_step = 10, 0
        elif not self._any_card() or driver.m_flags & driver.USED:
            cursor.go(3)
        else:
            cursor.go(4)

    def _again(self, player, cursor):
        """Show a choice that is already made (0x3FD550)."""
        self.m_grid.ask(player, c_corner_cursor.STILL)
        self.m_grid.m_panels[player].m_hint = False
        if self.m_grid.strip(player, False) and cursor.m_partner.m_state == 9:
            cursor.m_state, cursor.m_step = 9, 0

    def _on_grid(self, player, cursor):
        """Choose a fighter from the squares (0x3FCF80)."""
        grid, panel = self.m_grid, self.m_grid.m_panels[player]
        together = self.m_other != NOBODY
        if cursor.fighter() in (0, self.m_stands.number(player)):
            self.m_stands.show(player, cursor.fighter() != 0)
        if cursor.m_step == 0:
            panel.m_hint = True
            if grid.slide(player, False):
                cursor.m_step, cursor.m_result = 1, 0
                cursor.reset_color(together)
                grid.ask(player, c_corner_cursor.IDLE)
        elif cursor.m_step == 1:
            answer = cursor.choose(self.m_pads[cursor.m_pad], together,
                                   self.m_sounds)
            if answer == cursor.LEFT:
                if self._any_card():
                    cursor.m_step, cursor.m_result = 3, 0
                else:
                    cursor.go(8)
            elif answer == cursor.LOAD:
                cursor.go(8)
            elif answer == cursor.PICKED:
                cursor.m_step, cursor.m_result = 2, 1
                grid.ask(player, c_corner_cursor.CHOOSING)
                panel.m_hint = False
                self.m_stands.hurry(player)
        elif cursor.m_step == 2:
            if not grid.m_cursors[player].busy():
                cursor.m_step, self.m_waits[player] = 4, 0
        elif cursor.m_step == 3:
            if grid.slide(player, True):
                cursor.m_step, self.m_waits[player] = 4, 0
        elif cursor.m_result == 0:
            cursor.m_flags = 0
            cursor.go(4)
        elif self._rested(player):
            cursor.go(9)

    def _from_list(self, player, cursor):
        """Choose a card from the list (0x3FD370)."""
        driver = self.m_drivers[player]
        pressed = self.m_pads[cursor.m_pad]
        if cursor.m_step == 0:
            self.m_stands.show(player)
            driver.open_list()
            cursor.m_step = 1
        if cursor.m_step == 1:
            partner = (self.m_drivers[1 - player]
                       if self.m_other != NOBODY else None)
            answer = driver.choose_card(pressed, cursor, partner)
            if answer in (c_card_column.LEFT, c_card_column.LOADING):
                cursor.go(8)
            elif answer:
                cursor.m_step, driver.m_step = 2, 1
                cursor.m_result = int(answer == c_card_column.CARD_ALLOWED)
        elif driver.put_away(pressed):
            cursor.go(5 if cursor.m_result else 3)

    def _ask_card(self, player, cursor):
        """0x3FD6E0."""
        driver = self.m_drivers[player]
        pressed = self.m_pads[cursor.m_pad]
        if cursor.m_step == 0:
            cursor.m_step = driver.m_step = 1
        elif cursor.m_step == 1:
            answer = driver.use_card(pressed, cursor, self.m_other != NOBODY)
            if answer is not None:
                cursor.m_step, cursor.m_result = 2, int(answer)
                driver.m_step = 1
        elif cursor.m_step == 2:
            if driver.put_away(pressed):
                if not cursor.m_result:
                    cursor.go(1)
                elif self.m_mode in (TRAINING, Z_SURVIVOR):
                    cursor.m_step, self.m_waits[player] = 3, 0
                else:
                    cursor.go(9)
                    self.m_stands.hurry(player)
        elif self._rested(player):
            cursor.go(9)
            self.m_stands.hurry(player)

    def _versus(self, player, cursor):
        """Handicap and stage once the fighter is chosen (0x3FD980)."""
        driver = self.m_drivers[player]
        if cursor.m_step == 0:
            if self.m_grid.slide(player, True):
                driver.m_step, cursor.m_step = 0, 1
        elif driver.versus(self.m_pads[cursor.m_pad], cursor):
            cursor.m_step, cursor.m_state = 0, 11
            if driver.m_back:
                cursor.m_flags, cursor.m_state = 0, 1

    def _rested(self, player):
        """The long modes hold the choice for a moment."""
        if self.m_mode not in (TRAINING, Z_SURVIVOR):
            return True
        if self.m_waits[player] > self.WAIT:
            self.m_waits[player] = 0
            return True
        self.m_waits[player] += 1
        return False

    # -- drawing --------------------------------------------------------------

    def fade(self):
        return self.m_fade.m_value

    def draw(self):
        out = []
        for cursor, panel in zip(self.m_cursors, self.m_grid.m_panels):
            panel.set(cursor.fighter())
        self.m_grid.draw(out, [cursor.m_index for cursor in self.m_cursors],
                         self.fade())
        for driver in self.m_drivers:
            driver.draw(out, self.fade())
        self.m_window.draw(out)
        return out
