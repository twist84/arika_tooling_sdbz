"""The soft shadow under a fighter (`CShadowMgr`, 0x2C9610 and 0x2C96F0).

One flat picture lies on the floor right below the body. It gets smaller, but
not clearer, the higher up that is, and tilts with the ground.
"""
import math

import numpy as np

MODEL = 'shd/shd'
COLOR = 0.15, 0.15, 0.15, 0.5           # 0x491380
BONE = 'Top0'
ABOVE, HIGH, LEAST, TIMES = 0.5, 30.0, 0.5, 4.0
STEEP = math.pi / 4                     # it lies flat on anything steeper
# Its size by the number of a fighter (0x49FDF0).
SIZES = {3: 4.85, 5: 3.5, 9: 3.1, 10: 3.6, 11: 3.1, 23: 4.4, 25: 3.6, 26: 5.0,
         28: 3.4, 30: 4.95}
SIZE = 3.7                              # of all the others


def shadow(place, number, floor):
    """The matrix of the shadow of who is at `place`, or None.

    `floor` finds what a ball falls on, as `c_walls.floor` does.
    """
    x, y, z = place
    below = floor((x, y + 0.5, z), (x, y - 1000.0, z), 0.1)
    if below is None or y < below[1]:
        return None
    size = TIMES * SIZES.get(number, SIZE) * max(LEAST, min(
        1.0, (HIGH - (y - below[1])) / HIGH))
    a, b = (math.asin(max(-1.0, min(1.0, part))) for part in (
        below.m_normal[2], -below.m_normal[0]))
    if max(a, b) > STEEP:
        a = b = 0.0
    (s, c), (t, d) = ((math.sin(one), math.cos(one)) for one in (a, b))
    turn = np.array(((1, 0, 0), (0, c, -s), (0, s, c))) @ np.array(
        ((d, -t, 0), (t, d, 0), (0, 0, 1)))
    matrix = np.eye(4)
    matrix[:3, :3] = size * turn
    matrix[:3, 3] = below[0], below[1] + ABOVE, below[2]
    return matrix
