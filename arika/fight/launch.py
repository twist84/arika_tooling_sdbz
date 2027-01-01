"""The light at the place where a shot begins, one of 23 kinds (0x2B7430).

It moves parts of the model of the shot that do not fly: `Fi..` and `Fl..`.
A move tells a shot its kind (+0x59C); most tell it none, and none is seen.
See `research/NATIVE_FIGHT_BLASTS.md`.
"""
import math

import numpy as np

from arika.fight.shot_blend import ADDS, TAKES

X, Y, Z = range(3)
STILL = Z, 0.0
PLAIN = 0, 1, 11, 12                        # these four do the same
DARK = 12                                   # but this takes light (0x2BC4B0)


def _burst(name, age):
    """0x2B92A0: `FiAA` around it, `FiAB` ahead."""
    turn = Z, math.radians(15) * (age + 1)
    clear = min(1.0, 1.1 - 0.1 * age)
    if name == 'FiAB':
        wide, long = (1 + 0.1 * age, 0.5 + 0.1 * age) if age else (1.5, 1.0)
        return (0, 0, 0.6 if age else 0.3), turn, (wide, wide, long), clear
    return (0, 0, 0), turn, (1.5 + 0.1 * age if age else 1.0,) * 3, clear


def _large(name, age):
    """0x2BB270"""
    place, turn, size, clear = _burst(name, age)
    return place, turn, tuple(2.2 * part for part in size), clear


def _rises(name, age):
    """0x2BA600: two puffs that go up, one larger and one smaller."""
    way = 1 if name == 'FlAA' else -1
    base = 0.0 if not age else (
        (0.825, 1.95)[age - 1] if way > 0 else (1.05, 1.8)[age - 1]) if (
            age < 3) else None
    if base is None:                        # it slows down as it goes
        step = age - 2
        base = 1.95 + (0.25 * step - 0.0077 * step * step) if way > 0 else (
            1.8 - (0.3456 * step - 0.00769 * step * step))
    return (0, age + 1.0, 0), STILL, (base,) * 3, 1 - (age + 1) / 15


def _only(shown, turns):
    """0x2BD180, 0x2BD9C0: one of both, as `FiAA` of a plain one."""
    def pose(name, age):
        if name != shown:
            return None
        place, turn, size, clear = _burst('FiAA', age)
        return place, turn if turns else STILL, size, clear
    return pose


def _thins(name, age):
    """0x2BDBF0: a ring that becomes a line."""
    if name != 'FiAA':
        return None
    wide, long = (1.8 - 0.2 * age, 0.3 + 0.2 * age) if age < 6 else (
        1.3 - 0.1 * age, 0.8 * age - 2.7)
    return (0, 0, 0), (Z, math.radians(20) * (age + 1)), (
        wide, wide, long), 0.9 - 0.1 * age


def _sinks(name, age):
    """0x2BE8A0: high at first, and then long."""
    return ((0, 0, 0), STILL, (
        0.7 - 0.02 * age, 5 - 0.5 * age, 0.7 + 0.76 * age), 1.0) if (
            name == 'FiAA') else None


def _sinks_and_burns(name, age):
    """0x2BEB80"""
    return _sinks(name, age) if name != 'FiAB' else (
        (0, 0, 0), STILL, (2 - 0.09 * age,) * 3, 1 - 0.1 * age)


def _tumbles(name, age):
    """0x3278D0"""
    return ((0, 0, 0), (X, math.radians(-80) * age), (
        0.2 + 0.07 * age + 0.01 * age * age,) * 3, 1 - 0.05 * age) if (
            name == 'FiAA') else None


def _whirls(name, age):
    """0x328080: a wind that turns more and more slowly."""
    if name != 'FiAA':
        return None
    turn = math.radians(80 * (age + 1) - 1.5 * age * (age + 1))
    wide, high = (0.5, 2.0) if not age else (
        0.9 + 0.1 * age, 2.05 - 0.05 * age) if age < 20 else (1.0, 1.0)
    clear = 1 - 0.0332 * age if age < 16 else 0.502 - 0.0502 * (age - 15)
    return (0, 0, 0), (Y, turn), (wide, high, wide), clear


# What each kind does, and for how many frames.
KINDS = {**dict.fromkeys(PLAIN, (_burst, 11)), 6: (_large, 11),
         7: (_rises, 15), 8: (_only('FiAA', True), 11),
         9: (_only('FiAB', False), 11), 10: (_only('FiAA', True), 11),
         14: (_thins, 10), 15: (_sinks, 11), 16: (_sinks_and_burns, 11),
         17: (_tumbles, 21), 19: (_whirls, 26)}

# Which records have one: its kind, the first record, and how many it is for.
# All other shots have none. 13 (0x2BE380) was not read, and
# is as a plain one here; 21 and 22 move nothing.
RECORDS = {
    first + 72 * step: kind for kind, first, count in (
        (0, 0x4ADAC0, 6), (12, 0x4AE030, 1), (12, 0x4AE120, 1),
        (11, 0x4AE180, 4), (12, 0x4AE2A0, 4), (17, 0x4AE3C0, 2),
        (19, 0x4AE4E0, 2), (6, 0x4AE690, 2), (8, 0x4AE8D0, 2),
        (9, 0x4AE960, 2), (15, 0x4AEB70, 2), (14, 0x4AEC30, 2),
        (0, 0x4AECC0, 2), (0, 0x4AED50, 1), (0, 0x4AEDE0, 1),
        (0, 0x4AEE70, 1), (0, 0x4AEF00, 1), (0, 0x4AEF90, 4),
        (0, 0x4AF0B0, 4), (0, 0x4AF340, 4), (7, 0x4AF650, 2),
        (0, 0x4AF6F0, 4), (19, 0x4AFCE0, 2), (0, 0x4B02D0, 2),
        (17, 0x4B0370, 1), (10, 0x4B04B0, 1), (16, 0x4B0500, 1),
        (0, 0x4AC7B0, 1)) for step in range(count)}


class c_launch:
    """It stays where the shot began."""

    def __init__(self, shot):
        self.m_look, self.m_place = shot.m_look, np.array(shot.m_place)
        self.m_number = self.m_kind = None
        self.m_pitch, self.m_yaw, self.m_age = shot.m_pitch, shot.m_yaw, 0
        self.m_lights = RECORDS.get(shot.m_data.m_at)
        self.m_lasts = lasts(self.m_lights)
        self.m_way = TAKES if self.m_lights == DARK else ADDS

    def seen(self, name):
        return pose(self.m_lights, name, self.m_age)


class c_drilled:
    """0x2BAA50, 0x2BADF0, by 0x3B60D0: a disc that trembles at the hand.

    It is there until the beam leaves the hand, and takes light away.
    That of the longest beam is another one, and adds light.
    """
    FADES, SMALLER, TREMBLES = 10, 0.009, (0.006, 0.006, 0.05)
    WAVE = 0, 1, 2, 1
    m_number = m_kind = m_since = None

    def __init__(self, drill):
        self.m_drill, self.m_look = drill, drill.m_look
        self.m_place, self.m_age = np.array(drill.m_place), 0
        self.m_pitch, self.m_yaw = drill.m_pitch, drill.m_yaw
        longest, self.m_wide = drill.m_level == 3, drill.m_data.m_looks
        self.m_name = 'FiBA' if longest else 'FiAA'
        self.m_way = ADDS if longest else TAKES

    @property
    def m_lasts(self):
        if self.m_since is None and (
                self.m_drill.whole() or self.m_drill.over()):
            self.m_since = self.m_age
        return math.inf if self.m_since is None else (
            self.m_since + self.FADES)

    def seen(self, name):
        if name != self.m_name:
            return None
        less, wave = self.SMALLER * self.m_age, self.WAVE[self.m_age % 4]
        size = tuple(max(0.0, self.m_wide - less - wave * much)
                     for much in self.TREMBLES)
        return (0, 0, 0), STILL, size, 1.0 if self.m_since is None else (
            max(0.0, 1 - (self.m_age - self.m_since) / self.FADES))


def lasts(kind):
    return KINDS[kind][1] if kind in KINDS else 0


def pose(kind, name, age):
    """Where a part is, its axis and turn, its size, how clear; or None."""
    return KINDS[kind][0](name, age) if kind in KINDS else None
