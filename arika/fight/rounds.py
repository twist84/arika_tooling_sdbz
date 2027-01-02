"""The rounds of a match, after 0x3E8BC0 of the EU-beta ELF.

When one begins and ends, and who wins, is in Rust: see `arika_rules::rounds`.
Here are the words and gauges over it. Who owns the rounds moves the fighters
(`fight.py`).
"""
from arika.fight.fight_screen import (
    COMBO, FINAL, FIRST, REVERSAL, ROUND, WAKES, c_gauges, c_words, clock)
from arika.rules import c_judge

SECONDS, WINS = 60.0, 2                 # what the options say at first
BEGIN, FIGHT, OVER, WAIT, FADE, CHEER, LEAVE = (
    'begin', 'fight', 'over', 'wait', 'fade', 'cheer', 'leave')
FADES = 15
NOBODY, MOST_WINS = -1, 99


class c_tally:
    """How often two players won, and nobody, until they leave (0x3EA0C0)."""

    def __init__(self):
        self.m_wins, self.m_draws = [0, 0], 0

    def count(self, winner):
        """0x3EC730, 0x3EC7C0"""
        if winner == NOBODY:
            self.m_draws = min(MOST_WINS, self.m_draws + 1)
        else:
            self.m_wins[winner] = min(MOST_WINS, self.m_wins[winner] + 1)


class c_rounds(c_judge):
    """`step` after each frame; `m_next` tells to put the fighters back.

    `m_winner` is 0, 1 or `NOBODY` after a round, and None while it runs.
    """

    KIND = 'match'                      # or 'last standing', or 'endless'

    def __init__(self, seconds=SECONDS, wins=WINS, scene=False, versus=True):
        """With `scene` the winner is shown elsewhere, after a fade.

        Without `versus` only the first of the two is somebody's.
        """
        self.rules(self.KIND, seconds, wins, scene, versus)
        self.m_gauges = []
        self.m_holds = 0                    # frames until the words come

    def begin(self, fighters):
        """0x3E8A80: a round of two new fighters."""
        self.m_fighters = fighters
        self.open(fighters)
        self.m_gauges = [c_gauges(index, fighter.m_moves.m_number,
                                  fighter.m_bars)
                         for index, fighter in enumerate(fighters)]
        self._mark()
        self.m_words = c_words(
            ROUND, FINAL if self.is_final() else self.m_before)
        self._show()

    def _mark(self):
        for gauges, wins in zip(self.m_gauges, self.m_wins):
            gauges.m_wins = wins

    def step(self, moved=True):
        """One frame; `moved` tells whether the fighters did."""
        if self.m_holds:
            self.m_holds -= 1
        else:
            self.m_words.step()
        words, marks = self.judge(self.m_fighters, self.m_words.done())
        if words is not None:
            self.m_words = c_words(*words)
        if marks:
            self._mark()
        self._show(moved)

    # -- on the screen ------------------------------------------------------

    def _show(self, moved=False):
        for index, (fighter, gauges) in enumerate(zip(
                self.m_fighters, self.m_gauges)):
            news = fighter.m_news if moved else ()
            for what, *rest in news:
                other = self.m_gauges[1 - index]
                if what == 'hits':
                    other.count(rest[0])
                elif what == 'combo':
                    other.say(COMBO, rest[0])
                elif what == 'first':
                    gauges.say(FIRST, rest[0])
                elif what in (REVERSAL, WAKES):
                    gauges.say(what, rest[0])
            gauges.step(fighter.m_health, fighter.m_ki / fighter.m_most_ki,
                        fighter.m_super, news)

    def dark(self):
        """How black the picture is: a round fades in and out."""
        if self.stays():
            return 0.0
        part = min(1.0, self.m_age / FADES)
        return 1 - part if self.m_phase == BEGIN or (
            self.m_phase == CHEER and self.elsewhere()) else (
            part if self.m_phase in (FADE, LEAVE) else 0.0)

    def sprites(self):
        """All that is written over the picture, from far to near."""
        out = clock(self.m_left)
        for gauges in self.m_gauges:
            out += gauges.sprites(self.m_needed)
        words = [] if self.m_holds else self.m_words.sprites()
        return sorted(out + words, key=lambda one: one.z)
