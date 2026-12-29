"""EU-beta Dragon Summoning screen: choose a card that has all seven balls.

Follows app 44 (0x41D230), which the main menu starts from its Dragon
Summoning row. One `step` is one game frame; `draw` returns the tuples of
`arika_native_options_menu.py`. `summoning_oracle.py` runs the original code
beside it.

A chosen card leads to app 43 (0x402550), the wish scene. That one is a 3D
stage with Shenron in it and is not part of this model, which ends there with
`m_result` set to 'wish'. The Select button opens the memory card dialog; the
model reports it as an event and waits until `loaded` is called.
"""
from arika_native_cards import (
    c_card_background, c_card_row, c_fade, c_heading, c_message_window)

NO_CARDS, CHOOSE, SURE = 251, 297, 298          # message numbers
HEADING = 5                                     # "DRAGON SUMMONING"


class c_native_summoning_screen:
    """The whole screen; `m_state` ends as 'done' with `m_result` set."""

    START, OPENING, LIST, QUESTION, NOTHING, LEAVING, LOADING = range(7)

    def __init__(self, cards=()):
        self.m_cards = list(cards)
        self.m_window = c_message_window(hint=True)
        self.m_row = c_card_row(self.m_cards)
        self.m_heading = c_heading('custom42', HEADING)
        self.m_background = c_card_background()
        self.m_fade = c_fade()
        self.m_fade.start(False)
        self.m_stage, self.m_part = self.START, 0
        self.m_state, self.m_result = 'run', None
        self.m_leave = self.m_newest = False
        self.m_first = True
        self.m_events = []

    def fade(self):
        return self.m_fade.m_value

    def card(self):
        """The card in the middle of the list."""
        return self.m_row.card()

    def loaded(self, cards=None):
        """End the memory card dialog, with the cards it read if any."""
        if cards is not None:
            self.m_cards, self.m_newest = list(cards), True
        self.m_stage, self.m_part = self.START, 0

    def step(self, pressed=()):
        """Advance one frame and return the sounds it starts."""
        self.m_events = []
        if self.m_state == 'done':
            return ()
        if not self.m_first:
            self.m_fade.update()
        self.m_first = False
        pressed = frozenset(pressed)
        sounds = self.m_row.update(pressed)
        sounds = sounds + self.m_window.update(pressed)
        self.m_row.m_sounds = []
        self.m_heading.update()
        (self._start, self._open, self._list, self._question, self._nothing,
         self._leave, self._load)[self.m_stage]()
        return tuple(sounds + self.m_row.m_sounds)

    def _start(self):
        if self.m_fade.busy():
            return
        self.m_row.m_need_balls = True
        self.m_row.reset(self.m_cards, newest=self.m_newest)
        self.m_newest = False
        self.m_row.open()
        self.m_window.show(
            CHOOSE if self.m_row.m_count > 0 else NO_CARDS,
            c_message_window.STILL)
        self.m_window.open()
        self.m_heading.open()
        self.m_stage = self.OPENING

    def _open(self):
        if (self.m_window.is_open() and self.m_row.is_open() and
                self.m_heading.is_open()):
            self.m_stage = (self.LIST if self.m_row.m_count > 0
                            else self.NOTHING)

    def _list(self):
        if self.m_row.busy() and self.m_window.busy():
            return
        self.m_stage = {
            c_card_row.LOADING: self.LOADING,
            c_card_row.CARD_ALLOWED: self.QUESTION,
        }.get(self.m_row.m_result, self.NOTHING)

    def _question(self):
        if self.m_part == 0:
            self.m_window.show(SURE, c_message_window.CHOICE, (1, 2), 1, 1)
            self.m_row.m_allow_load = self.m_window.m_hint = False
            self.m_part = 1
        elif not self.m_window.busy():
            self.m_row.m_allow_load = self.m_window.m_hint = True
            self.m_part = 0
            self.m_stage = (self.START if self.m_window.m_choice
                            else self.LEAVING)

    def _nothing(self):
        if self.m_row.busy():
            return
        if self.m_row.m_result == c_card_row.LOADING:
            self.m_stage = self.LOADING
        else:
            self.m_leave, self.m_stage = True, self.LEAVING

    def _leave(self):
        if self.m_part == 0:
            self.m_window.close()
            self.m_row.close()
            self.m_heading.close()
            self.m_part = 1
        elif self.m_part == 1:
            if (self.m_window.is_closed() and self.m_row.is_closed() and
                    self.m_heading.is_closed()):
                self.m_fade.start(True)
                self.m_part = 2
        elif not self.m_fade.busy():
            self.m_state = 'done'
            self.m_result = 'menu' if self.m_leave else 'wish'

    def _load(self):
        if self.m_part == 0:
            self.m_window.close()
            self.m_part = 1
        elif self.m_part == 1 and self.m_window.is_closed():
            self.m_events.append(('load', None))
            self.m_part = 2

    def draw(self):
        out = []
        self.m_window.draw(out)
        self.m_row.draw(out, self.fade())
        self.m_heading.draw(out)
        self.m_background.draw(out)
        return out
