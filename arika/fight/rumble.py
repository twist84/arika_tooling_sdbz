"""More than two on a stage at once: not in the original game.

Those who enter wait in a row. Some of them fight at a time, each against
whoever is near or hit it last. Who has no health left makes room for the
next, and the last one who stands wins: see `arika_rules::crowd`. All that one
of them does is that of a normal match (`fighter.py`).
"""
import random

from arika.fight.blasts import c_blasts
from arika.fight.computer import c_computer
from arika.fight.fight import c_fight
from arika.fight.fight_camera import c_fight_camera
from arika.fight.fight_screen import (
    COMBO, FIRST, NAME_LETTERS, REVERSAL, WAKES, WHITE, clock, name_letters)
from arika.fight.native_fight_data import STARTS
from arika.fight.rounds import c_rounds
from arika.rules import c_crowd, circle, foes, inside
from arika.screens.native_card_data import FIGHTERS

LEFT_AT = 88.0                          # the line that counts them


def drawn(first, count, chooser=random, among=FIGHTERS):
    """`count` fighters: those that were chosen, and others by chance.

    Nobody comes twice before all of them have been there.
    """
    out = list(first)[:count]
    while len(out) < count:
        left = [one for one in among if one not in out] or list(among)
        chooser.shuffle(left)
        out += left[:count - len(out)]
    return out


class c_rumble_blasts(c_blasts):
    """Shots also meet others than the one they were meant for."""

    def __init__(self, *args, foes, bodies):
        super().__init__(*args)
        self.m_foes, self.m_known = foes, bodies

    def settle(self):
        """The bodies that were known are those before the pose."""
        super().settle()
        self.m_known.clear()


class c_rumble_rounds(c_rounds):
    """One round without a clock; `finish` tells who is left."""

    KIND = 'last standing'

    def __init__(self, fight):
        super().__init__(None, 1)
        self.m_fight = fight

    def _shown_gauges(self):
        """Of the one that is watched, and of its opponent."""
        out = []
        for side, fighter in enumerate(self.m_fight.pair()):
            gauges = self.m_gauges[self.m_fighters.index(fighter)]
            gauges.m_side = side
            out.append(gauges)
        return out

    def _show(self, moved=False):
        for fighter, gauges in zip(self.m_fighters, self.m_gauges):
            news = fighter.m_news if moved and not fighter.m_absent else ()
            for what, *rest in news:
                other = self.m_gauges[self.m_fighters.index(fighter.m_other)]
                if what == 'hits':
                    other.count(rest[0])
                elif what == 'combo':
                    other.say(COMBO, rest[0])
                elif what in (FIRST, 'first'):
                    gauges.say(FIRST, rest[0])
                elif what in (REVERSAL, WAKES):
                    gauges.say(what, rest[0])
            gauges.step(fighter.m_health, fighter.m_ki / fighter.m_most_ki,
                        fighter.m_super, news)

    def sprites(self):
        out = clock(None) + self.m_words.sprites()
        for gauges in self._shown_gauges():
            out += gauges.sprites(0)
        return sorted(out, key=lambda one: one.z)


class c_rumble(c_fight):
    """`at_once` of those in `numbers` fight; the rest waits for its turn.

    `computers` is as in a match: who has None is played by somebody, which
    only the first two may be.
    """

    def __init__(self, files, stage, numbers, start=0, at_once=4,
                 computers=(None,), rank=4, chooser=random):
        self.m_at_once, self.m_chooser = max(2, at_once), chooser
        numbers = list(numbers)
        computers = (list(computers) + [rank] * len(numbers))[:len(numbers)]
        super().__init__(files, stage, numbers, start, computers=computers,
                         versus=True)

    # -- who is there -------------------------------------------------------

    def inside(self):
        """All that are on the stage, also who was just beaten."""
        return [self.m_fighters[index] for index in inside(self)]

    def foes(self, fighter):
        """Who may be hit by it: nobody who holds somebody, or is held."""
        return [self.m_fighters[index] for index in foes(
            self, self.m_fighters.index(fighter))]

    def pair(self):
        """Who is watched, and its opponent."""
        return tuple(self.m_fighters[index] for index in (
            self.m_crowd.pair(self)))

    def left(self):
        """How many may still win."""
        return self.m_crowd.left(self)

    def _face_off(self):
        self.m_crowd = c_crowd(self, self.m_at_once)
        self.m_known = {}                           # bodies

    def turn_to_next(self, index=0):
        """A player wants another opponent: the next one around it."""
        self.m_crowd.turn_to_next(self, index)

    # -- what differs from a match ------------------------------------------

    def _make_rounds(self):
        return c_rumble_rounds(self)

    def _make_camera(self):
        return c_fight_camera(self.pair(), self.inside)

    def _choose_lines(self):
        """Nobody speaks."""

    def _cards(self):
        return None, None

    def _sends_away(self, _two, _hit, _one):
        """All stay in this area."""
        return False

    def _leave_area(self):
        for one in self.m_fighters:
            one.m_sent = False

    def _places(self, line):
        """Round the middle of where a match begins."""
        return [self._ground(*place) for place in circle(
            line, self.m_at_once, len(self.m_numbers))]

    def start(self):
        """Where a match begins."""
        return STARTS[self.m_stage][0][:2]

    def _begin_blasts(self):
        self.m_blasts = c_rumble_blasts(
            self.m_fighters, self._hand, self._body, self._blow,
            self.m_walls.strike, self._hurt, foes=self.foes,
            bodies=self.m_known)
        self.m_houses = []

    def _computers(self):
        for fighter, rank in zip(self.m_fighters, self.m_computers):
            if rank is not None:
                fighter.m_computer = c_computer(fighter, rank, None)
                fighter.m_sees = lambda me=fighter: (
                    None, self.m_blasts.of(me.m_other))

    def _body(self, fighter):
        """The same for a whole frame, as many ask for it."""
        if id(fighter) not in self.m_known:
            self.m_known[id(fighter)] = super()._body(fighter)
        return self.m_known[id(fighter)]

    def _posed(self):
        return [(skeleton, one) for skeleton, one in zip(
            self.m_skeletons, self.m_fighters) if not one.m_absent]

    def _pose(self):
        posed = self._posed()
        for skeleton, fighter in posed:
            skeleton.step(fighter)
        where = {id(one): self._face_at(one) for _skeleton, one in posed}
        for skeleton, fighter in posed:
            if id(fighter.m_other) in where:
                skeleton.look(fighter, where[id(fighter.m_other)])
        for _skeleton, fighter in posed:
            fighter.carry_sword()
            fighter.color()

    def film(self, index, which):
        """Only of who is watched, or it would never end."""
        pair = self.pair()
        if self.m_fighters[index] in pair and not self._crowded():
            super().film(index, which)

    def _crowded(self):
        return len(self.inside()) > 2

    def _stands_still(self, index):
        """A super stops all, but not that of somebody in the crowd."""
        return self.m_fighters[index] in self.pair()

    def _match(self, buttons):
        """As in a match, with each of them against each."""
        self.m_crowd.step(self, buttons)

    # -- on the screen ------------------------------------------------------

    def names(self):
        if not self._gauges_shown():
            return []
        out = []
        for side, fighter in enumerate(self.pair()):
            out += name_letters(side, FIGHTERS[fighter.m_moves.m_number])
        return out + self._count()

    def _count(self):
        """Below the clock: how many are left, and who just went."""
        out, (wide, _y, scale) = [], NAME_LETTERS[1]
        lines = ['%d LEFT' % self.left()] + (
            [] if self.m_crowd.m_told is None else ['%s IS OUT' % FIGHTERS[
                self.m_fighters[self.m_crowd.m_told[0]].m_moves.m_number]])
        for row, text in enumerate(lines):
            x = 256 - wide * len(text) / 2
            out += [('text', x + wide * place, LEFT_AT + 18 * row, scale,
                     letter, WHITE) for place, letter in enumerate(text)]
        return out

    def letters(self):
        return []

    def eyes(self, who):
        """Of a player, or of who is watched once it is out."""
        return self.m_fighters.index(self.pair()[who] if (
            self.m_fighters[who].m_absent) else self.m_fighters[who])
