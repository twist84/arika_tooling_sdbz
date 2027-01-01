"""Stage 12 is a small planet that rolls below the fighters.

In each frame of a match (0x29F350) its node `move`, with the ground, goes as
far aside as the point the camera looks at. The ball in it, `_1star`, with its
houses and trees, turns against that, so that what is underfoot stays there.
Nobody comes to an edge. See `research/NATIVE_FIGHT_MOVEMENT.md`.
"""
import math

import numpy as np

from arika.formats.models import local_matrix

STAGE = 12
GROUND, BALL = 'move', '_1star'
MIDDLE, RADIUS = (0.0, -150.0, 0.0), 300.0


def turned(axis, sine):
    """A matrix that turns about x (0) or z (2) by the angle of a sine."""
    one, two = (axis + 1) % 3, (axis + 2) % 3
    out, cosine = np.eye(3), math.sqrt(max(0.0, 1 - sine * sine))
    out[one, one] = out[two, two] = cosine
    out[one, two], out[two, one] = -sine, sine
    return out


def shift(x, y, z):
    return np.array(local_matrix(dict(
        translation=(x, y, z), rotation=(0, 0, 0, 1), scale=(1, 1, 1))), float)


class c_planet:
    def __init__(self):
        self.reset((0.0, 0.0, 0.0))

    def reset(self, target):
        """0x29F0D0: as in the file; `target` is what the camera looks at."""
        self.m_target, self.m_place = tuple(target), [0.0, 0.0]
        self.m_turn = np.eye(3)

    def step(self, target):
        x, z = (target[axis] - self.m_target[axis] for axis in (0, 2))
        self.m_target = tuple(target)
        self.m_place[0] += x
        self.m_place[1] += z
        length = math.hypot(x, RADIUS, z)
        self.m_turn = turned(0, -z / length) @ turned(2, x / length) @ (
            self.m_turn)

    def parts(self):
        """How far each part is from where the file puts it."""
        ground = shift(self.m_place[0], 0.0, self.m_place[1])
        ball = np.eye(4)
        ball[:3, :3] = self.m_turn
        return {GROUND: ground, BALL: ground @ shift(*MIDDLE) @ ball @ shift(
            *(-part for part in MIDDLE))}


def part_of(names, parents, index):
    """The part of the planet that a node belongs to, or None."""
    while index is not None and index >= 0:
        if names[index] in (GROUND, BALL):
            return names[index]
        index = parents.get(index)
    return None
