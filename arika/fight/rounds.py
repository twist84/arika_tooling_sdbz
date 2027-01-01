"""The rounds of a match, after 0x3E8BC0 of the EU-beta ELF.

A round begins with large words, runs until somebody has no health or the time
is up, and goes on for a while after that. `c_rounds` tells the fighters when
their buttons and hits count; who owns it moves them (`fight.py`).
"""
from arika.fight.fight_screen import (
    COMBO, DRAW, FINAL, FIRST, HEALTH, KNOCKOUT, PERFECT, REVERSAL, ROUND,
    TIME_UP, WAKES, WINNER, WON, LOST, c_gauges, c_words, clock)

SECONDS, WINS = 60.0, 2                 # what the options say at first
BEGIN, FIGHT, OVER, WAIT, FADE, CHEER, LEAVE = (
    'begin', 'fight', 'over', 'wait', 'fade', 'cheer', 'leave')
FADES = 15
OVER_FOR, MARK_AT, WAIT_FOR = 270, 60, 90
SLOW, SLOWER, LONG_SHOW = 150, 240, 0x14            # 0x1D0260, 0x30E060
NOBODY, MOST_WINS = 2, 99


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


class c_rounds:
    """`step` after each frame; `m_next` tells to put the fighters back.

    `m_winner` is 0, 1 or `NOBODY` after a round, and None while it runs.
    """

    def __init__(self, seconds=SECONDS, wins=WINS, scene=False, versus=True):
        """With `scene` the winner is shown elsewhere, after a fade.

        Without `versus` only the first of the two is somebody's.
        """
        self.m_scene, self.m_versus = scene, versus
        self.m_seconds, self.m_needed = seconds, wins
        self.m_wins, self.m_before = [0, 0], 0
        self.m_next = False
        self.m_speaks = False               # does the winner still speak?
        self.m_ended = None                 # who won the match that is over
        self.m_gauges, self.m_supers = [], [0, 0]
        self.m_starts = [0, 0]              # the super gauge at first
        self.m_tally = None                 # a `c_tally`: then results follow
        self.m_waits = False                # or for those of a card
        self.m_holds = 0                    # frames until the words come
        self.m_goes_on = False

    def begin(self, fighters):
        """0x3E8A80: a round of two new fighters."""
        self.m_fighters = fighters
        for index, fighter in enumerate(fighters):
            fighter.m_super = self.m_supers[index]
            fighter.m_held, fighter.m_counts = True, False
        self.m_gauges = [c_gauges(index, fighter.m_moves.m_number,
                                  fighter.m_bars)
                         for index, fighter in enumerate(fighters)]
        for gauges, wins in zip(self.m_gauges, self.m_wins):
            gauges.m_wins = wins
        self.m_phase, self.m_age, self.m_slow = BEGIN, 0, 0
        self.m_every = 2                            # frames for one
        self.m_left, self.m_winner, self.m_next = self.m_seconds, None, False
        self.m_words = c_words(ROUND, FINAL if self._is_final() else (
            self.m_before))
        self._show()

    def _is_final(self):
        """0x3EC050"""
        return min(self.m_wins) >= self.m_needed - 1 or (
            self.m_before + 1 >= 2 * self.m_needed - 1)

    def won(self):
        """Who has won the match; None while nobody has."""
        ready = [wins >= self.m_needed for wins in self.m_wins]
        if not any(ready):
            return None
        return NOBODY if self.m_wins[0] == self.m_wins[1] else (
            self.m_wins.index(max(self.m_wins)))

    def moves(self):
        """Half as fast after a knockout: do the fighters move now?"""
        return not self.m_slow or self.m_slow % self.m_every == 1

    def slows(self, frames, every):
        """0x2D5220: a move may ask for it, but not after a knockout."""
        if not self.m_slow and self.m_phase == FIGHT:
            self.m_slow, self.m_every = frames, every

    def step(self, moved=True):
        """One frame; `moved` tells whether the fighters did."""
        self.m_age += 1
        if self.m_holds:
            self.m_holds -= 1
        else:
            self.m_words.step()
        if self.m_slow:
            self.m_slow -= 1
        getattr(self, '_' + self.m_phase)()
        self._show(moved)

    def _go(self, phase):
        self.m_phase, self.m_age = phase, 0

    def _begin(self):
        if self.m_words.done():
            self._go(FIGHT)
            for fighter in self.m_fighters:
                fighter.m_held, fighter.m_counts = False, True

    def _fight(self):
        if self.m_left is not None:
            self.m_left = max(0.0, self.m_left - 1 / 60)
        health = [fighter.m_health for fighter in self.m_fighters]
        down = [fighter.beaten() for fighter in self.m_fighters]
        if not any(down) and self.m_left != 0:
            return
        if health[0] == health[1]:
            self.m_winner = NOBODY
        else:
            self.m_winner = health.index(max(health))
        for index, fighter in enumerate(self.m_fighters):
            for what, *rest in fighter.m_news:
                if what == 'hurt' and down[index]:
                    self.m_slow = SLOWER if rest[1] & LONG_SHOW else SLOW
                    self.m_every = 2
            fighter.m_counts = False
            # Who knocked the other out may still move.
            fighter.m_held = not any(down) or self.m_winner != index
        if self.m_winner == NOBODY:                 # 0x3E96A0
            self.m_words = c_words(DRAW)
        elif any(down):
            self.m_words = c_words(
                PERFECT if max(health) >= HEALTH else KNOCKOUT, 1)
        else:
            self.m_words = c_words(TIME_UP)
        self.m_before += 1
        for index in range(2):                      # 0x3EBE80
            self.m_wins[index] += self.m_winner in (index, NOBODY)
        self._go(OVER)

    def _over(self):
        if self.m_age == MARK_AT:
            for gauges, wins in zip(self.m_gauges, self.m_wins):
                gauges.m_wins = wins
        if self.m_age >= OVER_FOR:
            self._go(WAIT)

    def _wait(self):
        if self.m_age < WAIT_FOR:
            return
        for fighter in self.m_fighters:
            fighter.m_held = True
        self._go(FADE)
        if self.won() is not None and not self.elsewhere():
            self._end()

    def stays(self):
        """Is this the picture behind the results? A draw has none."""
        return (self.m_tally is not None or self.m_waits) and (
            self.m_phase == LEAVE and self.won() != NOBODY)

    def elsewhere(self):
        return self.m_scene and self.won() in (0, 1)

    def shown(self):
        """0x3E5160: the winner, or whoever played against the machine."""
        return self.won() if self.m_versus else 0

    def _end(self):
        won = self.won()
        self.m_words = c_words(DRAW) if won == NOBODY else c_words(
            WINNER, 0 if self.m_versus else LOST if won else WON)
        self._go(CHEER)

    def _cheer(self):
        if self.m_words.done() and not self.m_speaks:       # 0x3E57B0
            self._go(LEAVE)
            self.m_ended = self.won()
            if self.m_tally is not None:
                self.m_tally.count(self.m_ended)

    def _fade(self):
        if self.m_age >= FADES and self.won() is not None:
            self._end()
        elif self.m_age >= FADES:
            self.m_supers = [fighter.m_super for fighter in self.m_fighters]
            self.m_next = True

    def _leave(self):
        """After the match: another one with the same two."""
        if self.m_goes_on or self.m_age >= FADES and not self.stays():
            self.m_goes_on = False
            self.m_wins, self.m_before = [0, 0], 0
            self.m_supers = list(self.m_starts)
            for fighter in self.m_fighters:
                fighter.m_skills.m_eaten = False
            self.m_next = True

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
