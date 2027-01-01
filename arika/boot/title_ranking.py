"""The ranking that comes when nobody presses Start at the title (EU beta).

App 8 (0x3E2160) is the ranking of the options menu once more. It leaves by
itself five seconds after the first place has landed, and Start ends it.
"""
from arika.screens.native_cards import c_fade
from arika.screens.native_ranking import (
    FAST, FRAME, PLACES, STOPS, _single, c_native_ranking_screen)

STAYS = 5.0                             # seconds (0x3E25D0)
FIGHT, TITLE = 9, 3                     # the apps that come next


class c_title_ranking(c_native_ranking_screen):
    """Like the other screens of `native_boot.py`: `m_next` ends it."""

    FOLLOWS = FIGHT
    SHOWS, LEAVES = range(2)

    def __init__(self, entries=None):
        super().__init__(entries)
        self.m_fade, self.m_white = c_fade(True), False
        self.m_fade.start(False)
        self.m_phase, self.m_rest = self.SHOWS, 0.0
        self.m_next = None

    def step(self, pressed=()):
        """One frame; it makes no sounds."""
        if self.m_next is None:
            if self.m_started:
                self.m_fade.update()
            self.m_started = True
            self._update(frozenset(pressed))
            self.m_cover = self.m_fade.m_value
        return ()

    def _update(self, pressed):
        if 'start' in pressed:              # 0x3E2600: white at once
            self.m_white = True
            self.m_fade = c_fade(True)
            self.m_next = TITLE
            return
        seconds = _single(FRAME * (FAST if 'lower' in pressed else 1.0))
        over = self.m_rest > STAYS
        for row, stop in zip(self.m_rows, STOPS + (None,) * PLACES):
            row.step(seconds, stop)
        if self.m_phase == self.LEAVES:
            if not self.m_fade.busy():
                self.m_next = FIGHT
            return
        if self.settled():
            self.m_rest = _single(self.m_rest + seconds)
        if over:
            self.m_fade.start(True)
            self.m_phase = self.LEAVES

    def done(self):
        return self.m_next is not None

    def skip(self):
        """End the screen at once; not something the original offers."""
        self.m_next = self.FOLLOWS
