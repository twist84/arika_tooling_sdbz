"""The flames around a Super Saiyan, and around the limbs of a strong Gohan.

Some bones have three flames each (`CEffAuraBase`, 0x2B5DC0): pictures that
look at the camera. Each rises faster and faster along itself, grows a little,
shrinks and fades, and comes again after a while (0x2B6640).
"""
import math
import random

import numpy as np

MODEL, MESH = 'eff/e05/e05345p01', 'BdAA'       # 0x4C82C0
FLAMES = 3                              # on each bone
LIVES, WAITS, MORE_OR_LESS = 20.0, 10.0, 15.0   # frames, 0x4F8D50
GROWS, SLOWER, FASTER = 0.05, -0.015, 0.05
CLEAR = 128 / 255                       # when it comes
TILTS = math.radians(20)                # to either side
GOLD = 0.25098, 1.0, 1.0                # 0x494940
HANDS, FEET = (1.0, 0.62745, 0.50196), (1.0, 0.12549, 1.0)      # 0x4A3A90
# The bones, how wide and high their flames are, and the color (0x494840).
SUPER = (('Head', 3.0, 2.0, GOLD), ('HipBone', 4.0, 2.5, GOLD),
         ('LForearm', 1.8, 2.0, GOLD), ('RForearm', 1.8, 2.0, GOLD),
         ('LThigh', 1.5, 1.8, GOLD), ('RThigh', 1.5, 1.8, GOLD),
         ('LFoot', 1.5, 1.8, GOLD), ('RFoot', 1.5, 1.8, GOLD))
STRONG = (('LHand', 2.0, 2.5, HANDS), ('RHand', 2.0, 2.5, HANDS),
          ('LFoot', 2.2, 2.5, FEET), ('RFoot', 2.2, 2.5, FEET))


class c_flame:
    def __init__(self, high, chance):
        self.m_high, self.m_chance = high, chance
        self.m_waits = 0.0
        self._comes()

    def _comes(self):
        """0x2B64B0"""
        self.m_age, self.m_rise, self.m_speed = 0.0, 0.0, 0.0
        self.m_size, self.m_grows = self.m_high, GROWS
        self.m_tilt = TILTS * self.m_chance.uniform(-1, 1)
        self.m_clear = 0.0

    def step(self):
        """0x2B6640"""
        if self.m_waits > 0:
            self.m_waits -= 1
            if self.m_waits > 0:
                return
            self._comes()
        self.m_size = max(0.0, self.m_size + self.m_grows)
        self.m_grows += SLOWER
        self.m_rise += self.m_speed
        self.m_speed += FASTER
        self.m_clear = CLEAR * (LIVES - self.m_age) / LIVES
        self.m_age += 1
        if self.m_age >= LIVES:             # it is gone for so long
            self.m_waits = max(1.0, WAITS + MORE_OR_LESS * (
                self.m_chance.uniform(-1, 1)))

    def seen(self):
        return self.m_waits <= 0 and self.m_clear > 0


class c_aura:
    """All flames of one fighter; `bones` is one of the tables above."""

    def __init__(self, bones, size=1.0, chance=random):
        self.m_bones, self.m_size = bones, size
        self.m_flames = [[c_flame(high, chance) for _each in range(FLAMES)]
                         for _bone, _wide, high, _color in bones]

    def step(self):
        for flames in self.m_flames:
            for flame in flames:
                flame.step()

    def draw(self, place, eye, roll=0.0):
        """(matrix, color) of each; `place` tells where a bone is.

        0x2B6A30: they look at the camera, and tilt with it.
        """
        for (bone, wide, _high, color), flames in zip(
                self.m_bones, self.m_flames):
            spot = np.asarray(place(bone), float)
            back = np.asarray(eye, float) - spot
            back /= np.linalg.norm(back) or 1.0
            right = np.cross((0.0, 1.0, 0.0), back)
            right /= np.linalg.norm(right) or 1.0
            up = np.cross(back, right)
            for flame in flames:
                if not flame.seen():
                    continue
                angle = flame.m_tilt + math.radians(roll)
                c, s = math.cos(angle), math.sin(angle)
                matrix = np.eye(4)
                matrix[:3, 0] = wide * self.m_size * (c * right + s * up)
                top = c * up - s * right
                matrix[:3, 1] = flame.m_size * self.m_size * top
                matrix[:3, 2] = back
                matrix[:3, 3] = spot + flame.m_rise * top
                yield matrix, (*color, flame.m_clear)
