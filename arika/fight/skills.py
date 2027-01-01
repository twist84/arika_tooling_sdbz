"""What the skills of a card do in a fight, after 0x1F1640 of the EU-beta ELF.

A card has raised some stats (0x1CE368) and knows some system skills, of its
own and inherited ones; `arika/screens/native_skill_data.py` has their texts.
The moves that a card adds are not here yet.
"""
import numpy as np

from arika.fight.native_preset_data import CARDS, DRAWN, PLACES

GUARDED = 44

STATS = {name: number for number, name in enumerate((
    'attack', 'defence', 'recovery', 'action gauge', 'super gauge',
    'super by attacks', 'super by being hit', 'on the ground', 'in the air',
    'weight', 'impact'))}
SYSTEM = {name: number for number, name in enumerate((
    'wall smash', 'super cancel', 'guard cancel', 'senzu bean',
    'shield sprint', 'switch guard', 'armor strike', 'omega charge',
    'assault style', 'infinite rage', 'energy drain', 'enhanced force',
    'dragon heart', 'dragon frenzy', 'dragon rage', 'dragon vitality',
    'dragon soul'))}
PARTS = 'attack', 'defence', 'recovery', 'super by attacks', (
    'super by being hit')
RAISED = {'attack': 0.15, 'defence': 0.1, 'recovery': 0.1,
          'super by attacks': 0.25, 'super by being hit': 0.4}
FASTER = {'on the ground': 0.1, 'in the air': 0.1}
DRAGONS = {'dragon heart': ('recovery', 0.1),
           'dragon frenzy': ('super by attacks', 0.25),
           'dragon rage': ('super by being hit', 0.4)}
# With little health, by PARTS (0x4C1810).
WAKES = {'assault style': (0.25, -0.2, 0.0, 0.0, 0.0),
         'omega charge': (0.4, 0.3, 0.5, 0.0, 0.0),
         'infinite rage': (0.0, 0.0, 0.0, 0.5, 0.5),
         'enhanced force': (0.1, 0.1, 0.1, 0.0, 0.0)}
TOLD = 'assault style', 'omega charge', 'enhanced force'
LITTLE_HEALTH = 0.35
SUPER_LEVEL = 80
MOST_ATTACK, LEAST_DEFENCE = 1.75, -0.3             # 0x1CCAD0
# What a super hurts after so many cancelled ones (0x4C1860).
CANCELLED = 1.0, 0.95, 0.85, 0.75
# The super gauge for each blast in a row that is caught (0x4C13B0).
DRAINS = 7, 6, 5, 5, 4, 4, 4, 3, 3, 3, *(2,) * 10
ARMOURED = {0, 1, 2, 3, 4, 5, 10, 11, 13}           # ways to be hit, 0x47C4D0
SHOTS_ONLY, ALL_HITS = 1, 3
GUARD_CANCEL = 5                        # frames after the blow, 0x1DEEA8


def _bits(names, numbers):
    """Those that the names are, or the bits themselves."""
    if isinstance(names, int):
        return names
    return sum(1 << numbers[name] for name in set(names))


class c_skills:
    """Those of one fighter for a whole match.

    `stats` and `system` are names or the bits of a card.
    """

    def __init__(self, stats=(), system=(), shared=0, own=0):
        self.m_stats = _bits(stats, STATS)
        self.m_system = _bits(system, SYSTEM)
        self.m_shared, self.m_own = shared, own     # moves that it teaches
        self.m_eaten = False                        # the only senzu bean
        self.reset()

    @classmethod
    def of(cls, card):
        """0x1EDE90, 0x1EDF20, 0x1EDFB0"""
        return cls(card.second_skills, card.third_skills | card.fourth_skills,
                   card.first_skills, card.own_skills)

    def reset(self):
        """0x1CB260: at the begin of a round."""
        self.m_awake = False                        # with little health
        self.m_armour = self.m_absorbs = 0  # how many blows, or 0: all
        self.m_opens, self.m_cancelled = False, 0   # what a super leads to
        self.m_escapes = 0                  # frames to go on out of a guard

    def raises(self, name):
        return bool(self.m_stats >> STATS[name] & 1)

    def knows(self, name):
        return bool(self.m_system >> SYSTEM[name] & 1)

    def part(self, name):
        """How much more of it, all together."""
        more = np.float32(RAISED[name] if self.raises(name) else 0)
        for skill, (part, amount) in DRAGONS.items():
            if part == name and self.knows(skill):
                more += np.float32(amount)
        if self.m_awake:
            more += np.float32(sum(
                parts[PARTS.index(name)] for skill, parts in WAKES.items()
                if self.knows(skill)))
        return more

    def faster(self, hovering):
        """0x1EFE40, 0x1EFE50"""
        name = 'in the air' if hovering else 'on the ground'
        return FASTER[name] if self.raises(name) else 0.0

    def bars(self):
        """0x1CE4F8: how many more blocks the action gauge has."""
        return self.raises('action gauge') + self.knows('dragon vitality')

    def begins(self):
        """0x1CB1C0: the super gauge before the first round."""
        return SUPER_LEVEL * (self.raises('super gauge') + self.knows(
            'dragon soul'))

    def wakes(self, health):
        """0x1F0580: at rest, with so much of the health; is it new?"""
        if self.m_awake or not 0 < health < LITTLE_HEALTH or not any(
                self.knows(skill) for skill in WAKES):
            return False
        self.m_awake = True
        return True

    def tells(self):
        """0x1F0798: what it reads when they wake, as (attack, defence, has it
        a guard) in percent, or None. Three together tell nothing.
        """
        awake = [WAKES[skill][:2] for skill in TOLD if self.knows(skill)]
        if not 0 < len(awake) < len(TOLD):
            return None
        return (*(round(100 * sum(part)) for part in zip(*awake)),
                not self.knows('omega charge'))

    def guards(self):
        """0x1C98A8: in a rage without a limit one has no guard."""
        return not (self.m_awake and self.knows('omega charge'))

    def revives(self):
        """0x1F0480"""
        return self.knows('senzu bean') and not self.m_eaten

    def stands(self, kind, shot):
        """0x1F0AD0: is it hit like this without being moved?"""
        return kind in ARMOURED and bool(self.m_armour & (1 if shot else 2))

    def armour(self, kinds, blows=0):
        """0x1F0B70"""
        self.m_armour, self.m_absorbs = kinds, blows

    def absorbs(self):
        """0x1F0E30: one less, if they are counted."""
        if self.m_absorbs:
            self.m_absorbs -= 1
            if not self.m_absorbs:
                self.m_armour = 0

    def drains(self, count):
        """0x1E50B8"""
        return DRAINS[min(count, len(DRAINS) - 1)] if (
            self.knows('energy drain')) else 0

    def cancels(self, state, gauge, cost):
        """0x1F1220: a move right out of a guard, for one level more."""
        return state == GUARDED and self.knows('guard cancel') and (
            self.m_escapes > 0 and gauge >= cost + SUPER_LEVEL)

    def hurts(self):
        """0x1F1160"""
        return CANCELLED[min(self.m_cancelled, 3)]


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
