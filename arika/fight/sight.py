"""What fades when it is in the way of the camera (0x23E4D0).

The game looks from the camera ahead, and from each fighter to the camera. All
that hangs with the walls or floors in between becomes less to be seen.
"""
import math

from arika.stage.stage_walls import EVENT, FADES, FLOOR, NOT_IN_THE_WAY, WALL

FAR, NEAR, THIN = 50.0, 20.0, 0.3
CHEST, NARROW = 5.0, 1.0        # of the way to a fighter
FAINT, FAINTER, LESS, MORE = 0.25, 0.075, 0.0625, 0.1       # 0x1A18B0
MOST = 20                       # things at once (0x23FB80)


class c_sight:
    """How much of each group of a stage is to be seen, by its node."""

    def __init__(self, walls):
        self.m_walls, self.m_seen = walls, {}

    def clear(self):
        self.m_seen = {}

    def _between(self, start, middle, radius):
        for kind in (WALL, FLOOR, EVENT):
            for one in self.m_walls._around(kind, middle, start, radius):
                if one.m_group is not None and not (
                        one.m_flags & NOT_IN_THE_WAY) and one.hides(
                            start, middle, radius):
                    yield one

    def find(self, camera, places):
        """The groups that are in the way: does each go wholly?"""
        eye, target = (tuple(float(value) for value in point)
                       for point in camera[:2])
        found, far = {}, math.dist(eye, target)
        way = [(b - a) / (far or 1.0) for a, b in zip(eye, target)]
        part = far / FAR
        high = eye[0], eye[1] + NEAR - 5 * part, eye[2]
        for start, size, radius in (
                (high, 22 * part, NEAR - min(4.0, 3 * part)),
                (eye, NEAR, THIN)):
            ahead = tuple(a + size * b for a, b in zip(start, way))
            for one in self._between(ahead, start, radius):
                found.setdefault(one.m_group, True)
        for x, y, z in places:
            for one in self._between(eye, (x, y + CHEST, z), NARROW):
                found.setdefault(one.m_group, bool(one.m_flags & FADES))
        return dict(list(found.items())[:MOST])

    def step(self, camera, places):
        """After each frame."""
        found = self.find(camera, places)
        for group in {*found, *self.m_seen}:
            seen, wholly = self.m_seen.get(group, 1.0), found.get(group)
            if wholly:
                seen = max(0.0, seen - LESS)
            elif wholly is None:
                seen = min(1.0, seen + MORE)
            else:
                seen = min(FAINT, seen + FAINTER) if seen < FAINT else (
                    max(FAINT, seen - FAINTER))
            self.m_seen[group] = seen
        self.m_seen = {group: seen for group, seen in self.m_seen.items()
                       if seen < 1}
