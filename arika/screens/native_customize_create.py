"""Creating a character card (EU beta, 0x40CF30)."""
import random

from arika.formats import builds
from arika.screens.native_card_data import MESSAGES
from arika.screens.native_card_frame import c_card_frame, c_spoken_message
from arika.screens.native_card_sheet import c_card_sheet, c_name_entry
from arika.screens.native_cards import (
    CARDS_PER_SAVE, EMPTY_CARD, c_card, c_card_panel, c_corner_cursor,
    c_heading, c_message_window)
from arika.screens.native_customize_data import HEADINGS
from arika.screens.native_options_menu import _follow
from arika.screens.native_select import (
    c_fighter_cursor, c_name_panel, draw_squares)
from arika.screens.native_select_data import FIGHTERS, LOCKED


class c_single_grid:
    """The fighters' squares with one cursor and one name (0x34F730)."""

    HIDDEN, CURSOR, SQUARES, IDLE, CHOSEN, STILL, LEAVING = range(7)
    LEFT, TOP, FRAMES = 298.0, 11.0, 18

    def __init__(self, cells):
        self.m_cells = cells
        self.m_state = self.m_squares = self.m_age = 0
        self.m_panel = c_name_panel(1)
        self.m_cursor = c_corner_cursor(
            'custom22', 'custom24', 'custom43', (7.9, 11.0), (0.0, 0.0, 15.0),
            9.0, 4.0, sign_offset=-22.0)
        self.m_cursor.m_flash_scale = 0.8, 1.0

    def reset(self):
        self.m_state = self.m_squares = self.m_age = 0

    def open_squares(self):
        if self.m_state in (self.HIDDEN, self.CURSOR, self.LEAVING):
            self.m_state, self.m_squares = self.SQUARES, 1
        return []

    def open_cursor(self):
        if self.m_state in (self.CURSOR, self.IDLE, self.CHOSEN):
            return []
        self.m_state = self.CURSOR
        self.m_panel.open()
        return self.m_cursor.set(c_corner_cursor.ARRIVING)

    def _cursor(self, state, cursor_state):
        if self.m_state == self.HIDDEN:
            return []
        self.m_state = state
        return self.m_cursor.set(cursor_state)

    def idle(self):
        return self._cursor(self.IDLE, c_corner_cursor.IDLE)

    def choose(self):
        return self._cursor(self.CHOSEN, c_corner_cursor.CHOOSING)

    def close(self):
        if self.m_state in (self.HIDDEN, self.LEAVING):
            return []
        self.m_state = self.LEAVING
        if self.m_squares:
            self.m_squares = 3
        self.m_panel.close()
        return self.m_cursor.set(c_corner_cursor.LEAVING)

    def is_closed(self):
        return self.m_state == self.HIDDEN

    def ready(self):
        return self.m_state in (self.IDLE, self.CHOSEN, self.STILL)

    def update(self):
        squares_rest = self.m_squares in (0, 2)
        cursor_rests = not self.m_cursor.busy()
        panel = self.m_panel
        if ((self.m_state == self.SQUARES and squares_rest) or
                (self.m_state == self.CURSOR and cursor_rests and
                 panel.m_state == panel.OPEN) or
                (self.m_state == self.CHOSEN and cursor_rests)):
            self.m_state = self.STILL
        elif self.m_state == self.LEAVING:
            if (squares_rest and cursor_rests and
                    panel.m_state == panel.HIDDEN):
                self.m_state = self.HIDDEN
        if self.m_state == self.HIDDEN:
            return
        if self.m_squares == 1:
            self.m_age += 1
            if self.m_age >= self.FRAMES:
                self.m_squares = 2
        elif self.m_squares == 3:
            self.m_age -= 1
            if self.m_age <= 0:
                self.m_squares = 0
        self.m_cursor.update()
        panel.update()

    def place(self, index):
        row, column = divmod(index, 4)
        self.m_cursor.m_position = (
            self.LEFT + 32.5 + 46.0 * (column + (row == 4)),
            self.TOP + 31.0 + 51.0 * row, 15.0)

    def draw(self, out, index, fade=0.0):
        self.m_panel.set(self.m_cells[index])
        self.place(index)
        if self.m_state == self.HIDDEN:
            return
        if self.m_squares:
            draw_squares(out, self.m_cells, self.LEFT, self.TOP, self.m_age)
        self.m_cursor.draw(out)
        self.m_panel.draw(out, fade)


class c_shown_card(c_card_panel):
    """A card that drops into the middle of the screen (0x348F20)."""

    HIDDEN, COMING, SHOWN, GOING = range(4)

    def __init__(self):
        super().__init__(176.0, -160.0)
        self.m_state, self.m_age = self.HIDDEN, 0

    def show(self, card, save, number):
        self.set(card, save, number)
        self.m_state, self.m_age = self.COMING, 0

    def leave(self):
        if self.m_state != self.HIDDEN:
            self.m_state = self.GOING

    def is_open(self):
        return self.m_state == self.SHOWN

    def is_closed(self):
        return self.m_state == self.HIDDEN

    def update(self):
        if self.m_state not in (self.COMING, self.GOING):
            return
        self.m_age += 1 if self.m_state == self.COMING else -1
        self.m_y = _follow((-160.0, 193.0, 173.0), (0.0, 8.0, 10.0),
                           float(self.m_age))
        if self.m_state == self.COMING and self.m_age > 10:
            self.m_state = self.SHOWN
        elif self.m_state == self.GOING and self.m_age < 0:
            self.m_state, self.m_age = self.HIDDEN, 0

    def draw(self, out, fade=0.0):
        if self.m_state != self.HIDDEN:
            super().draw(out, fade)


class c_create_screen:
    """Pick a memory card, a fighter and a name for a new card."""

    SELECT_SAVE, SELECT_FIGHTER, FULL, ENTER_NAME, FINISHED, ERASE_SOME = (
        246, 247, 248, 1, 249, 261)
    (DONE, START, OPENING, SAVE, FIGHTER, SAVING, NO_ROOM, NEXT,
     CLOSING, UNLOADING) = range(10)

    def __init__(self, saves, player=0, remembered=None,
                 fighters=FIGHTERS - LOCKED):
        self.m_saves, self.m_remembered = saves, remembered
        self.m_heading = c_heading(HEADINGS, 2)
        self.m_frame = c_card_frame(0, 1.0, True)
        self.m_entry = c_name_entry()
        self.m_frame.add(c_card_frame.NAME, self.m_entry)
        self.m_choice = c_fighter_cursor(0, fighters)
        self.m_grid = c_single_grid(self.m_choice.m_cells)
        self.m_sheet = c_card_sheet(player)
        self.m_window = c_message_window(player)
        self.m_panel = c_shown_card()
        self.m_stage, self.m_part = self.START, 0
        self.m_save, self.m_number, self.m_card = 0, 0, EMPTY_CARD
        self.m_saved, self.m_events = False, []
        self.m_sounds = []
        self.m_random = random.Random()
        self.m_heading.open()

    def remembered(self):
        return self.m_remembered

    def done(self):
        return self.m_stage == self.DONE

    def saved(self):
        """The memory card dialog is over."""
        self.m_saved = True

    def _go(self, stage, part=0):
        self.m_stage, self.m_part = stage, part

    def _say(self, message, choices=(), flags=0):
        said = MESSAGES[message]
        self.m_frame.m_message.show(
            builds.message(said), builds.moved(said, choices), flags=flags,
            default=2 if choices else 0)

    def update(self, pressed):
        """Advance one frame; returns the sounds."""
        self.m_events, self.m_sounds = [], []
        sounds = self.m_sounds
        (None, self._start, self._open, self._choose_save, self._create,
         self._save_card, self._no_room, self._next,
         self._closing, self._unload)[self.m_stage](*(
             (pressed,) if self.m_stage == self.FIGHTER else ()))
        self.m_heading.update()
        sounds += self.m_frame.update(pressed)
        self.m_grid.update()
        sounds += self.m_sheet.update(pressed)
        sounds += self.m_window.update(pressed)
        self.m_panel.update()
        return sounds

    def _start(self):
        self.m_choice.m_flags = 0
        for part in (self.m_frame, self.m_sheet, self.m_grid):
            part.reset()
        self._say(self.SELECT_SAVE, (4, 5))
        self.m_frame.show(c_card_frame.MESSAGE)
        self.m_frame.open()
        self.m_grid.place(self.m_choice.m_index)
        self.m_grid.open_squares()
        self._go(self.OPENING)

    def _open(self):
        if self.m_heading.is_open() and self.m_frame.is_open():
            self._go(self.SAVE)

    def _choose_save(self):
        """Which save the new card goes into."""
        message = self.m_frame.m_message
        if message.shown():
            return
        if message.m_choice >= 2:
            self._go(self.NEXT)
            return
        self.m_save = message.m_choice
        self.m_number = len(self.m_saves[self.m_save])
        if self.m_number < CARDS_PER_SAVE:
            self._say(self.SELECT_FIGHTER, flags=c_spoken_message.KEEP)
            self.m_sounds += self.m_grid.open_cursor()
            self._go(self.FIGHTER)
        else:
            self._say(self.FULL, flags=c_spoken_message.BUTTON)
            self._go(self.NO_ROOM)

    def _create(self, pressed):
        """0x40DAC0."""
        grid, sheet, message = self.m_grid, self.m_sheet, self.m_frame.m_message
        if self.m_part == 0:
            if grid.ready():
                self.m_sounds += grid.idle()
                self.m_part = 1
        elif self.m_part == 1:
            result = self.m_choice.choose(pressed, False, self.m_sounds)
            if result == c_fighter_cursor.LEFT:
                self._go(self.NEXT)
            elif result:
                self.m_sounds += grid.choose()
                self.m_part = 2
        elif self.m_part == 2:
            if not grid.m_cursor.busy():
                self.m_sounds += grid.close()
                self.m_part = 3
        elif self.m_part == 3:
            if grid.is_closed():
                self.m_card = c_card(
                    fighter=self.m_choice.fighter(), level=1, colors=0,
                    valid=False)
                sheet.set(self.m_card)
                sheet.open()
                sheet.run(sheet.REST)
                self.m_part = 4
        elif self.m_part == 4:
            if sheet.is_open():
                self._say(self.ENTER_NAME, flags=c_spoken_message.BUTTON)
                self.m_part = 5
        elif self.m_part == 5:
            if not message.shown():
                self.m_frame.show(c_card_frame.NAME)
                self.m_entry.m_fighter = self.m_card.fighter
                sheet.run(sheet.CARET)
                self.m_part = 6
        else:
            self.m_card.name = self.m_entry.m_text
            if self.m_entry.leaving():
                sheet.run(sheet.REST)
                self.m_card.serial = bytes(
                    self.m_random.randrange(10) for _ in range(16))
                self.m_card.valid = True
                self.m_saves[self.m_save].append(self.m_card)
                self._go(self.SAVING)

    def _put_away(self):
        self.m_frame.close()
        self.m_sheet.close()
        self.m_sounds += self.m_grid.close()

    def _is_away(self):
        return (self.m_frame.is_closed() and self.m_sheet.is_closed() and
                self.m_grid.is_closed())

    def _next(self):
        """Ask whether that was all (0x40DED0)."""
        if self.m_part == 0:
            self._put_away()
            self.m_part = 1
        elif self.m_part == 1:
            if self._is_away():
                self.m_window.show(self.FINISHED, c_message_window.CHOICE,
                                   (1, 2), 0, 1)
                self.m_window.open()
                self.m_part = 2
        elif self.m_part == 2:
            if self.m_window.is_open() and not self.m_window.busy():
                self.m_window.close()
                self.m_panel.leave()
                if self.m_window.m_choice == 0:
                    self.m_heading.close()
                    self._go(self.CLOSING)
                else:
                    self.m_part = 3
        elif self.m_window.is_closed() and self.m_panel.is_closed():
            self._go(self.START)

    def _no_room(self):
        """0x40E070."""
        message = self.m_frame.m_message
        if message.shown():
            return
        if self.m_part == 0:
            self._say(self.ERASE_SOME, flags=c_spoken_message.BUTTON)
            self.m_part = 1
        else:
            self._go(self.NEXT)

    def _save_card(self):
        """Offer to save the new card (0x40DD30)."""
        if self.m_part == 0:
            self._put_away()
            self.m_part = 1
        elif self.m_part == 1:
            if self._is_away():
                self.m_panel.show(self.m_card, self.m_save, self.m_number + 1)
                self.m_part = 2
        elif self.m_part == 2:
            self.m_events.append(('save', self.m_save))
            self.m_saved, self.m_part = False, 3
        elif self.m_saved and self.m_panel.is_open():
            self._go(self.NEXT)

    def _closing(self):
        if (self.m_frame.is_closed() and self.m_grid.is_closed() and
                self.m_sheet.is_closed() and self.m_heading.is_closed() and
                self.m_window.is_closed() and self.m_panel.is_closed()):
            self._go(self.UNLOADING)

    def _unload(self):
        """The 3D fighter goes in two frames when it was never loaded."""
        if self.m_part:
            self._go(self.DONE)
        self.m_part += 1

    def draw(self, out):
        self.m_heading.draw(out)
        self.m_frame.draw(out)
        self.m_grid.draw(out, self.m_choice.m_index)
        self.m_sheet.draw(out)
        self.m_window.draw(out)
        self.m_panel.draw(out)
