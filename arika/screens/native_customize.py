"""The Customize screens reached from the main menu (EU beta, app 45).

`c_native_customize_screen` holds the first menu and starts the screen behind
each of its lines. One `step` is one game frame, and `draw` returns the
frame's sprites and texts in the 512x448 screen space.
"""
from arika.screens.native_card_frame import c_pointer
from arika.screens.native_cards import (
    CANCEL, CONFIRM, CURSOR, c_card_background, c_card_row, c_fade, c_heading,
    c_message_window)
from arika.screens.native_customize_change import c_change_screen
from arika.screens.native_customize_create import c_create_screen
from arika.formats import builds
from arika.screens.native_customize_data import HEADINGS, MENU_HELP, MENU_LINES
from arika.screens.native_options_data import WHITE
from arika.screens.native_options_menu import _follow, sprite
from arika.screens.native_select_data import FIGHTERS, LOCKED


TEXTURES = {'custom%d' % index: ('dis/custom.pix', index)
            for index in (26, 28, 29, 30, 32, 33, 41, 44, 45, 46, 47)}


class c_choice_list:
    """A small window with lines to choose from (0x3424B0)."""

    HIDDEN, OPENING, OPEN, CLOSING = range(4)

    def __init__(self, lines, x, y, text, spacing, player=0):
        self.m_lines, self.m_x, self.m_y = tuple(lines), x, y
        self.m_text, self.m_spacing, self.m_player = text, spacing, player
        self.m_state, self.m_age, self.m_choice = self.HIDDEN, 0, 0
        self.m_cancelled = False
        self.m_slide = -280.0
        self.m_pointer = c_pointer()
        self.m_sounds = []

    def open(self):
        self.m_state = self.OPENING
        self.m_sounds += self.m_pointer.set(c_pointer.ARRIVING)

    def close(self):
        if self.m_state != self.HIDDEN:
            self.m_state = self.CLOSING

    def is_open(self):
        return self.m_state == self.OPEN

    def is_closed(self):
        return self.m_state == self.HIDDEN

    def _place(self):
        self.m_pointer.place(
            self.m_slide + self.m_text[0] - 10.0,
            self.m_y + self.m_text[1] + self.m_spacing * self.m_choice)

    def _move(self):
        """0x342C00."""
        self.m_slide = _follow((-280.0, self.m_x + 20.0, self.m_x),
                               (0.0, 5.0, 10.0), float(self.m_age))

    def update(self, pressed):
        """Advance one frame; returns the sounds."""
        self.m_sounds = []
        self.m_pointer.update()
        if self.m_state == self.OPENING:
            self.m_age += 1
            self._move()
            if self.m_age >= 10 and not self.m_pointer.busy():
                self.m_pointer.set(c_pointer.IDLE)
                self._place()
                self.m_state = self.OPEN
        elif self.m_state == self.OPEN:
            self._run(pressed)
        elif self.m_state == self.CLOSING:
            self.m_age -= 1
            self._move()
            if self.m_age <= 0 and not self.m_pointer.busy():
                self.m_state, self.m_age = self.HIDDEN, 0
        return self.m_sounds

    def _run(self, pressed):
        if 'confirm' in pressed or 'cancel' in pressed:
            self.m_state = self.CLOSING
            self.m_cancelled |= 'confirm' not in pressed
            self.m_sounds += self.m_pointer.set(c_pointer.LEAVING)
            self.m_sounds.append(
                CONFIRM if 'confirm' in pressed else CANCEL)
        elif 'up' in pressed or 'down' in pressed:
            moved = min(len(self.m_lines) - 1, max(
                0, self.m_choice + (-1 if 'up' in pressed else 1)))
            if moved != self.m_choice:
                self.m_choice = moved
                self.m_sounds.append(CURSOR)
                self._place()

    def draw(self, out):
        if self.m_state == self.HIDDEN:
            return
        top = (64, 168)[self.m_player]
        out.append(sprite('custom47', self.m_slide, self.m_y, 10.0,
                          (0, top, 280, top + 104)))
        if self.m_state != self.OPEN:
            return
        for index, line in enumerate(self.m_lines):
            out.append(('text', self.m_slide + self.m_text[0],
                        self.m_y + self.m_text[1] + self.m_spacing * index,
                        0.75, builds.line(line), WHITE))
        self.m_pointer.draw(out, 11.0)


class c_custom_menu:
    """The three lines Customize starts with (0x40E2D0)."""

    def __init__(self, player=0):
        self.m_heading = c_heading(HEADINGS, 0)
        self.m_window = c_message_window(player)
        self.m_list = c_choice_list(MENU_LINES, 8.0, 66.0, (38.0, 18.0), 24.0,
                                    player)
        self.m_stage, self.m_shown = 3, 0
        self.m_window.show(MENU_HELP[0], c_message_window.STILL)

    def open(self):
        self.m_stage = 0
        self.m_heading.open()
        self.m_window.open()
        self.m_list.open()
        return self.m_list.m_sounds

    def choice(self):
        return self.m_list.m_choice

    def cancelled(self):
        return self.m_list.m_cancelled

    def update(self, pressed):
        """Advance one frame; returns the sounds."""
        parts = self.m_heading, self.m_window, self.m_list
        if self.m_stage == 0:
            if all(part.is_open() for part in parts):
                self.m_stage = 1
        elif self.m_stage == 1:
            if self.m_list.is_closed():
                self.m_stage = 2
                for part in parts:
                    part.close()
        elif self.m_stage == 2:
            if all(part.is_closed() for part in parts):
                self.m_stage = 3
        self.m_heading.update()
        sounds = self.m_window.update(pressed) + self.m_list.update(pressed)
        if self.m_shown != self.choice():
            self.m_shown = self.choice()
            self.m_window.show(MENU_HELP[self.m_shown], c_message_window.STILL)
        return sounds

    def done(self):
        return self.m_stage == 3

    def draw(self, out):
        self.m_heading.draw(out)
        self.m_window.draw(out)
        self.m_list.draw(out)


class c_erase_screen:
    """Choose a card and erase it (0x41C2B0)."""

    CHOOSE, SURE, NONE, ENOUGH = 258, 259, 251, 260
    (START, OPENING, LIST, QUESTION, ERASING, AGAIN, CLOSE, CLOSING,
     SAVING, DONE) = range(10)

    def __init__(self, saves, player=0, remembered=None, _fighters=()):
        self.m_saves = saves
        self.m_heading = c_heading(HEADINGS, 3)
        self.m_window = c_message_window(player)
        self.m_row = c_card_row(())
        self.m_row.m_allow_load = False
        self.m_row.m_remembered = remembered
        self.m_stage, self.m_part, self.m_wait = self.START, 0, 0
        self.m_chosen, self.m_saved = None, False
        self.m_changed = set()          # the saves that lost a card
        self.m_events = []
        self.m_heading.open()

    def remembered(self):
        return self.m_row.m_remembered

    def done(self):
        return self.m_stage == self.DONE

    def saved(self):
        """The memory card dialog is over."""
        self.m_saved = True

    def update(self, pressed):
        """Advance one frame; returns the sounds."""
        self.m_events = []
        self.m_row.m_sounds = []
        (self._start, self._open, self._choose, self._question, self._erase,
         self._again, self._close, self._closing, self._save)[self.m_stage]()
        sounds = self.m_row.m_sounds
        if self.m_stage == self.DONE:
            return sounds
        self.m_heading.update()
        sounds = sounds + self.m_window.update(pressed)
        return sounds + self.m_row.update(pressed)

    def _go(self, stage):
        self.m_stage, self.m_part = stage, 0

    def _start(self):
        self.m_row.reset(*self.m_saves)
        self.m_window.show(self.CHOOSE if self.m_row.m_count else self.NONE,
                           c_message_window.STILL)
        self.m_window.open()
        self.m_row.open()
        self._go(self.OPENING)

    def _open(self):
        if self.m_window.is_open() and self.m_row.is_open():
            self._go(self.LIST)

    def _choose(self):
        if self.m_row.busy():
            return
        if self.m_part == 0:
            if self.m_row.m_result == c_card_row.CARD_ALLOWED:
                self.m_row.narrow()
                self.m_part = 1
            else:
                self.m_row.close()
                self.m_part = 2
        elif self.m_part == 1:
            self.m_row.m_narrow = 0
            self.m_chosen = self.m_row.place()
            self.m_changed.add(self.m_chosen[1])
            self._go(self.QUESTION)
        else:
            self._go(self.AGAIN)

    def _question(self):
        if self.m_part == 0:
            self.m_window.show(self.SURE, c_message_window.CHOICE, (2, 3), 0, 1)
            self.m_part = 1
        elif self.m_part == 1:
            if self.m_window.busy():
                return
            if self.m_window.m_choice == 0:
                self._go(self.ERASING)
            else:
                self.m_row.leave()
                self.m_part = 2
        elif not self.m_row.busy():
            self._go(self.START)

    def _erase(self):
        if self.m_part == 0:
            self.m_row.erase()
            self.m_part = 1
        elif not self.m_row.busy():
            number, save = self.m_chosen
            del self.m_saves[save][number - 1]
            self._go(self.AGAIN)

    def _again(self):
        if self.m_part == 0:
            self.m_window.show(self.ENOUGH, c_message_window.CHOICE, (1, 2), 0,
                               1)
            self.m_part = 1
        elif self.m_part == 1:
            if not self.m_window.busy():
                self.m_wait, self.m_part = 0, 2
        else:
            self.m_wait += 1
            if self.m_wait >= 11:
                self._go(self.START if self.m_window.m_choice else self.CLOSE)

    def _close(self):
        self.m_heading.close()
        self.m_window.close()
        self._go(self.CLOSING)

    def _closing(self):
        if (self.m_heading.is_closed() and self.m_window.is_closed() and
                self.m_row.is_closed()):
            self._go(self.SAVING)

    def _save(self):
        """Offer to save each memory card that changed (0x41CBF0)."""
        if self.m_part % 2:
            if self.m_saved:
                self.m_part += 1
                if self.m_part == 4:
                    self._go(self.DONE)
        elif self.m_part // 2 in self.m_changed:
            self.m_events.append(('save', self.m_part // 2))
            self.m_part, self.m_saved = self.m_part + 1, False
        elif self.m_part:
            self._go(self.DONE)
        else:
            self.m_part = 2

    def draw(self, out):
        if self.m_stage == self.DONE:
            return
        self.m_heading.draw(out)
        self.m_window.draw(out)
        self.m_row.draw(out)


class c_native_customize_screen:
    """App 45: the menu and one of its screens at a time (0x409C90)."""

    SCREENS = c_change_screen, c_create_screen, c_erase_screen

    def __init__(self, cards=(), others=(), player=0,
                 fighters=FIGHTERS - LOCKED):
        self.m_saves = [[card for card in held if card.valid]
                        for held in (cards, others)]
        self.m_player, self.m_remembered = player, None
        self.m_fighters = fighters
        self.m_menu, self.m_screen = c_custom_menu(player), None
        self.m_background, self.m_fade = c_card_background(), c_fade(False)
        self.m_state, self.m_result, self.m_events = 'run', None, []
        self.m_menu.open()

    def fade(self):
        return self.m_fade.m_value

    def step(self, pressed=()):
        """Advance one frame and return the sounds it starts."""
        self.m_events = []
        if self.m_state == 'done':
            return ()
        pressed = frozenset(pressed)
        if self.m_screen:
            sounds = self.m_screen.update(pressed)
            self.m_events = self.m_screen.m_events
            if self.m_screen.done():
                self.m_remembered = self.m_screen.remembered()
                self.m_screen = None
                sounds = sounds + self.m_menu.open()
            return tuple(sounds)
        sounds = self.m_menu.update(pressed)
        if self.m_menu.done():
            if self.m_menu.cancelled():
                self.m_state, self.m_result = 'done', 'menu'
            else:
                self.m_screen = self.SCREENS[self.m_menu.choice()](
                    self.m_saves, self.m_player, self.m_remembered,
                    self.m_fighters)
        return tuple(sounds)

    def saved(self):
        """End the memory card dialog."""
        self.m_screen.saved()

    def loaded(self, saves=None):
        """End it with the cards of both saves, if one was read."""
        if saves is not None:
            for held, cards in zip(self.m_saves, saves):
                held[:] = [card for card in cards if card.valid]
        self.m_screen.loaded(saves is not None)

    def saves(self):
        """The cards of both saves as they are now."""
        return self.m_saves

    def draw(self):
        out = []
        self.m_menu.draw(out)
        if self.m_screen:
            self.m_screen.draw(out)
        self.m_background.draw(out)
        return out
