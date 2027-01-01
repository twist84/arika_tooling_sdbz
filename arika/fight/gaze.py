"""The head of a fighter turns to the opponent (0x1E6550).

It turns the bone `HeadB`, which carries the face and the hair and which no
motion moves. How far it may go is measured from `HeadRoot`, and each fighter
has limits of its own (0x4A00F0). Nothing here moves the eyes. How it turns is in
`arika-rs/arika_rules/src/gaze.rs`.
"""
import math

from arika import rules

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


class c_gaze(rules.c_gaze):
    """Where the head of one fighter is turned; `m_turn` is its rotation."""

    def __new__(cls, number=0):
        return super().__new__(cls, LIMITS.get(number, ANYBODY))
