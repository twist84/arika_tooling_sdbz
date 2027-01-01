"""The skills of a card in a fight; `arika_rules::skills` is what they do.

`arika/screens/native_skill_data.py` has their texts.
"""
from arika import rules
from arika.fight.native_preset_data import CARDS, DRAWN, PLACES

STATS, SYSTEM = ({name: number for number, name in enumerate(names)}
                 for names in (rules.STATS, rules.SYSTEM))
SUPER_LEVEL = 80
SHOTS_ONLY, ALL_HITS = 1, 3
GUARD_CANCEL = 5                        # frames after the blow, 0x1DEEA8


def _bits(names, numbers):
    """Those that the names are, or the bits themselves."""
    if isinstance(names, int):
        return names
    return sum(1 << numbers[name] for name in set(names))


class c_skills(rules.c_skills):
    """Those of one fighter for a whole match.

    `stats` and `system` are names or the bits of a card.
    """

    def __new__(cls, stats=(), system=(), shared=0, own=0):
        return super().__new__(cls, _bits(stats, STATS), _bits(system, SYSTEM))

    def __init__(self, stats=(), system=(), shared=0, own=0):
        self.m_shared, self.m_own = shared, own     # moves that it teaches

    @classmethod
    def of(cls, card):
        """0x1EDE90, 0x1EDF20, 0x1EDFB0"""
        return cls(card.second_skills, card.third_skills | card.fourth_skills,
                   card.first_skills, card.own_skills)



def preset(number, place, stronger, chooser, survivor=False):
    """0x3E8300: what the card of an opponent on the way has."""
    return brought(number, chooser.choice(DRAWN) if stronger else (
        PLACES[survivor][place]))


def brought(number, which):
    """0x1CAB50: what one of the cards of a fighter's computer has."""
    skills = c_skills(*(sum(1 << one for one in ones)
                        for ones in CARDS[number][which]))
    skills.m_which = which
    return skills
