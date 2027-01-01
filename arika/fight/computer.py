"""How the computer plays a fighter, after 0x1CA080 of the EU-beta ELF.

It holds buttons like a player, but orders special moves by their number. What
it does is written in scripts of numbers, `native_computer_data.py`; what it
makes of them is in Rust: see `arika_rules::computer` and
`research/NATIVE_FIGHT_COMPUTER.md`.
"""
import random

from arika.formats import builds
from arika.fight.native_computer_data import SKILLS, STATES
from arika.rules import c_brain

# The five kinds of scripts.
PLAIN, GOES_ON, GETS_UP, SEES, CALLS = range(5)
GUARDS = 8                      # what a state allows (`STATES`)
GUARDED, HELD, HIT, UP_AGAIN = 44, 51, 36, 38
CAREFUL_FOR = 30                # after it was hit more than once


def can_guard(fighter):
    """0x1CA618 of the final versions: who has no guard does not try it."""
    return builds.current() == builds.BETA or fighter.m_skills.guards()


class c_computer(c_brain):
    """`step` gives the buttons of a frame, `m_order` a special move.

    `rank` is which of the ten opponents of Z Survivor it is, the last ones
    being the best; `length` how many seconds a round has, or None. With the
    `rating` of who fights it, `rank` is only its place, and that its skill.
    """

    def __init__(self, fighter, rank=0, length=60.0, chance=None,
                 rating=None):
        self.m_fighter, self.m_rank = fighter, rank
        self.m_rating = rating
        self.m_chance = chance or (lambda: random.randrange(1 << 15))
        self.plays(fighter, rank, length, chance)

    @property
    def m_skill(self):
        """0 to 29"""
        return SKILLS[self.m_rank] if self.m_rating is None else (
            self.m_rating.m_skill)

    def _allows(self, what):
        return STATES[self.m_fighter.m_state] & what

    def guards(self):
        """0x1CA310: is it lucky, when something meets it?"""
        return can_guard(self.m_fighter) and self.tries_to_guard()
