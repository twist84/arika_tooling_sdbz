"""The flying nimbus of Chi-Chi: 0x2D9780, 0x3B1060 and 0x3B12D0.

It comes when she begins to hover, or to use a special move in the air, stays
under her feet while she does, and fades. Five puffs breathe by turns.
"""
import math

from arika.fight.native_sound_data import OWN

CHICHI, HOVERING = 10, 2
LOOK = 'e10401'
COMES, GOES = 0.125, 0.1                # how fast it can be seen
BREATH, SWELLS = 90, 0.02               # 0x4FC670, 0x4FC674
PUFFS = 'BlAA', 'BlAB', 'BlBA', 'BlBB', 'BlBC'


class c_nimbus:
    m_look, m_how = LOOK, 'clear'
    m_pitch, m_spin, m_size = 0.0, (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)

    def __init__(self, fighter):
        self.m_yaw, self.m_place = fighter.m_angle, None
        self.m_shown, self.m_age, self.m_leaves = 0.0, 0, False

    def step(self, fighter):
        """Returns whether it is still there."""
        if not self.m_leaves and fighter.m_stance != HOVERING:
            self.m_leaves = True
            return True
        if self.m_leaves:
            self.m_shown -= GOES
            return self.m_shown > 1e-6
        self.m_place = tuple(fighter.reach(fighter, 'Ground', (0.0,) * 3))
        self.m_shown = min(1.0, self.m_shown + COMES)
        self.m_age += 1
        return True

    def shows(self, _name):
        return True

    def seen(self, name):
        """As `c_shot.seen`: ahead, turned, how large and how clear."""
        swell = SWELLS * math.sin(math.tau * (self.m_age % BREATH) / BREATH)
        size = 1 - swell if PUFFS.index(name) % 2 else 1 + swell
        return [(0.0, 0.0, (size,) * 3, 1.0)]


def mount(fighter):
    """0x2D9780"""
    if fighter.m_moves.m_number == CHICHI and (
            fighter.m_stance == HOVERING) and all(
                one.m_leaves for one in fighter.m_clouds):
        fighter.m_clouds.append(c_nimbus(fighter))
        fighter.sound(0, OWN)


def ride(fighter):
    """Once a frame, when the fighter stands where it will be seen."""
    fighter.m_clouds = [one for one in fighter.m_clouds if one.step(fighter)]
