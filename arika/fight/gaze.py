"""The head of a fighter turns to the opponent (0x1E6550).

It turns the bone `HeadB`, which carries the face and the hair and which no
motion moves. How far it may go is measured from `HeadRoot`, and each fighter
has limits of its own (0x4A00F0). Nothing here moves the eyes.
"""
import math

import numpy as np

ROOT, HEAD = 'HeadRoot', 'HeadB'
LOOKS_AT = 'Center', HEAD               # of the other: where, and how high
STILL = 0.0, 0.0, 0.0, 1.0
# How much of the way in a frame, and in how many seconds it goes back.
WATCHES, FINDS, LETS_GO, AT_ONCE = 0.15, 1.0, 0.3, 1 / 30
CARELESS = {26: (3, 4)}                 # who looks ahead in which states
# In radians: most up, down, to the left and to the right.
LIMITS = {number: tuple(map(math.radians, (-up, down, aside, -aside)))
          for number, (up, down, aside) in {
              1: (65, 20, 50), 2: (70, 15, 50), 3: (80, 15, 50),
              4: (70, 20, 55), 5: (70, 20, 50), 9: (70, 15, 50),
              10: (45, 20, 50), 11: (70, 15, 50), 12: (70, 20, 40),
              22: (70, 18, 50), 23: (45, 20, 55), 24: (60, 20, 60),
              25: (60, 20, 60), 26: (70, 20, 55), 27: (70, 20, 75),
              28: (60, 20, 60), 29: (70, 15, 50), 30: (80, 15, 50)}.items()}
ANYBODY = tuple(map(math.radians, (-70, 20, 60, -60)))      # 0x47BBE0
FRAME = 1 / 60


def wrap(angle):
    return math.fmod(angle + math.pi, math.tau) - math.pi if angle >= 0 else (
        math.pi + math.fmod(angle - math.pi, math.tau))


def angles(way):
    """Up or down, and around, of a direction."""
    x, y, z = way
    return -math.atan2(y, math.hypot(x, z)), math.atan2(x, z)


def quaternion(pitch, yaw):
    a, b = pitch / 2, yaw / 2
    return (math.sin(a) * math.cos(b), math.cos(a) * math.sin(b),
            -math.sin(a) * math.sin(b), math.cos(a) * math.cos(b))


def between(one, two, part):
    """Part of the way from one rotation to another."""
    dot = sum(a * b for a, b in zip(one, two))
    if dot < 0:
        dot, two = -dot, tuple(-b for b in two)
    first, second = 1 - part, part
    if 1 - dot > 0.001:
        angle = math.acos(min(1.0, dot))
        first, second = (math.sin(angle * first) / math.sin(angle),
                         math.sin(angle * second) / math.sin(angle))
    return tuple(a * first + b * second for a, b in zip(one, two))


class c_gaze:
    """Where the head of one fighter is turned; `m_turn` is its rotation."""

    def __init__(self, number=0):
        self.m_limits = LIMITS.get(number, ANYBODY)
        self.reset()

    def reset(self):
        self.m_turn, self.m_rate = STILL, 0.0
        self.m_lasts = self.m_age = 0.0

    def looks(self, rate):
        """0x1E6440: at the other one from now on."""
        self.m_rate, self.m_lasts = rate, 0.0

    def rests(self, seconds):
        """0x1E62E0: back to straight ahead."""
        self.m_rate, self.m_lasts, self.m_age = 0.0, seconds, 0.0

    def step(self, root, neck, place, target):
        """One frame. `root` and `neck` are the rotations of `HeadRoot` and of
        what the head sits on, `place` is where it is."""
        if self.m_lasts:                                    # 0x1D6570
            self.m_age = min(self.m_lasts, self.m_age + FRAME)
            self.m_turn = between(self.m_turn, STILL,
                                  self.m_age / self.m_lasts)
            if self.m_age >= self.m_lasts:
                self.m_lasts = 0.0
        if self.m_rate:
            self.m_turn = between(self.m_turn, self.toward(
                root, neck, place, target), self.m_rate)

    def toward(self, root, neck, place, target):
        """0x1D5C40"""
        up, down, left, right = self.m_limits
        pitch, yaw = angles(np.subtract(target, place))
        over, around = angles(np.asarray(root)[:, 2])
        pitch = wrap(max(up, min(down, wrap(pitch - over))) + over)
        yaw = wrap(max(right, min(left, wrap(yaw - around))) + around)
        over, around = angles(np.asarray(neck)[:, 2])
        return quaternion(wrap(pitch - over), wrap(yaw - around))
