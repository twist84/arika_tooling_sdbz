"""How the picture trembles: 0x2B0380, 0x2B5970 and 0x2B5A10 of the EU beta.

Something starts one of seven rows with a strength. Each frame takes the next
value of a row, and the camera moves by it, up or to the left of the picture,
with what it looks at. Five run at most; of several the farthest counts.
"""
import numpy as np

SIDEWAYS, UP = 0, 1
MOST = 5
KNOCKED_OUT = 2, 3.0                    # 0x2D5220
_LONG = (0.0,) * 7 + (
    -0.7, 0.7, 0.7, -0.7, -0.7, 0.5125, 0.5125, -0.5125, -0.5125, 0.29375,
    0.29375, 0.29375, -0.2625, -0.2625, -0.2625, 0.21875, 0.175, 0.175,
    -0.075, -0.075, 0.075, 0.0)
_BEATS = 1.0, -1.0, 0.8125, -0.8125, 0.59375, -0.5625, 0.375, -0.275
# 0x48F2D0: does it begin again, which way, and how far in each frame.
ROWS = (
    (False, UP, (0.0,) * 5 + _BEATS),
    (False, SIDEWAYS, (0.0,) * 4 + _BEATS),
    (False, UP, (1.0, -1.0, 0.9555, -0.9555, 0.8125, -0.8125, 0.7437, -0.7437,
                 0.59375, -0.5625, 0.375, -0.275, 0.155, -0.085)),
    (True, UP, _LONG),
    (False, UP, _LONG),
    (False, UP, (0.7, -0.7, 0.5125, -0.5125, 0.29375, 0.29375, -0.2625,
                 -0.2625, 0.175, -0.175, -0.1875, -0.075, -0.025, -0.075,
                 0.0)),
    (False, UP, _BEATS))


class c_trembles:
    def __init__(self):
        self.stop()

    def stop(self):
        """0x2B0390"""
        self.m_running, self.m_far = {}, [0.0, 0.0]
        self.m_free = list(range(MOST))

    def start(self, kind, strength):
        """0x2B5970: nothing happens while five are running."""
        if self.m_free:
            self.m_running[self.m_free.pop()] = [
                ROWS[int(kind)], 0, strength]

    def rest(self):
        """While time stands still, so does the picture."""
        self.m_far = [0.0, 0.0]

    def step(self):
        self.rest()
        for place, one in sorted(self.m_running.items()):
            (again, way, values), at, strength = one
            far = values[at] * strength
            if abs(far) > abs(self.m_far[way]):
                self.m_far[way] = far
            one[1] = at + 1
            if one[1] == len(values):
                one[1] = 0
                if not again:
                    del self.m_running[place]
                    self.m_free.append(place)

    def shaken(self, camera):
        """A camera (eye, target, roll, angle) moved by it."""
        if not any(self.m_far):
            return camera
        eye, target, *lens = camera
        ahead = np.subtract(target, eye)
        ahead = ahead / (np.linalg.norm(ahead) or 1.0)
        left = np.cross((0.0, 1.0, 0.0), ahead)
        left = left / (np.linalg.norm(left) or 1.0)
        move = self.m_far[SIDEWAYS] * left + (
            self.m_far[UP] * np.cross(ahead, left))
        return (tuple((move + eye).tolist()),
                tuple((move + target).tolist()), *lens)
