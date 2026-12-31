"""The camera of a match, which keeps both fighters in the picture.

It looks from the side, further away the further they are apart, and goes
around them only once they have turned by more than 30 degrees. From
0x2B2EC0 and 0x2B4620; see `research/NATIVE_FIGHT_MOVEMENT.md`.
"""
import math

import numpy as np

FEET, HEAD = 5.8, 8.0                   # below and above the middle of a body
SLACK = math.radians(30)
PITCH, VIEW = 0.2399828, 30.0
TALL, MARGIN = 448, 124                 # the picture, and what stays free of it
TIE, AWAY = 0.01, 30000.0


def wrap(angle):
    return (angle + math.pi) % (2 * math.pi) - math.pi


def approach(value, target, share, most):
    """0x2B04E0: a share of the way, but never more than `most`."""
    gap = target - value
    if abs(gap) <= 1e-6:
        return target
    return value + max(-most, min(most, gap / share))


def turn(angle, target, share, most):
    """0x2B05B0: the same on the shorter way around."""
    gap = wrap(target - angle)
    if abs(gap) < 1.745329e-4:
        return target
    return wrap(angle + max(-most, min(most, gap / share)))


def flat(vector):
    return math.hypot(vector[0], vector[2])


def row(camera, point):
    """0x1C42A0: how far down the picture a point is."""
    eye, target, roll, view = camera
    back = np.subtract(eye, target)
    back = back / np.linalg.norm(back)
    right = np.cross((0.0, 1.0, 0.0), back)
    right /= np.linalg.norm(right) or 1.0
    roll = math.radians(roll)
    up = math.cos(roll) * np.cross(back, right) - math.sin(roll) * right
    gap = np.subtract(point, eye)
    depth = -float(gap @ back) * math.tan(math.radians(view) / 2)
    return TALL / 2 * (1 - float(gap @ up) / depth)


class c_fight_camera:
    """`m_left` and `m_right` are the fighters as they are in the picture."""

    def __init__(self, fighters):
        self.m_fighters = tuple(fighters)
        self.m_left, self.m_right = self.m_fighters
        self.m_way = np.array([1.0, 0.0, 0.0])      # from the left to the right
        self.m_swing = 0.0
        self.m_pitch = self.m_yaw = self.m_roll = 0.0
        self.m_view, self.m_target = VIEW, np.zeros(3)
        left, right = self._places()
        self.m_distance, self.m_eye = 100.0, np.zeros(3)
        self.m_far = np.zeros(3)
        self._find_way()
        gap = right - left                          # 0x2B3330: from the side
        around = np.array([gap[2], gap[1], -gap[0]])
        self.m_eye = (left + right) / 2 - (
            around / max(1e-6, np.linalg.norm(around)) * 100)
        self.m_target = (left + right) / 2
        self.m_angle = math.atan2(self.m_way[0], self.m_way[2])
        self._aim()
        self.m_target, self.m_view = self.m_goal, self.m_goal_view
        self.m_pitch, self.m_yaw, self.m_roll = self.m_goal_turn
        self.m_distance = self.m_goal_distance
        self._place()

    def camera(self):
        """Eye, target, roll in degrees, angle of view."""
        return (tuple(self.m_eye), tuple(self.m_target),
                math.degrees(self.m_roll), self.m_view)

    def step(self):
        self._find_sides()
        self._find_way()
        self.m_left.m_mirrored, self.m_right.m_mirrored = False, True
        self._aim()
        self.m_target = np.array([approach(a, b, 6, 10) for a, b in zip(
            self.m_target, self.m_goal)])
        pitch, yaw, roll = self.m_goal_turn
        self.m_pitch = turn(self.m_pitch, pitch, 16, math.radians(1))
        self.m_yaw = turn(self.m_yaw, yaw, 8, math.radians(16))
        self.m_roll = turn(self.m_roll, roll, 10, math.radians(1.5))
        self.m_view = approach(self.m_view, self.m_goal_view, 8, 0.5)
        how = (4, 6) if self.m_distance < self.m_goal_distance else (12, 3)
        self.m_distance = approach(self.m_distance, self.m_goal_distance, *how)
        self._place()
        self.m_angle = math.atan2(self.m_way[0], self.m_way[2])

    def take_over(self, camera):
        """0x2B3130: go on from where another camera is."""
        eye, target, roll, _view = camera           # keeps its own
        way = np.subtract(eye, target)
        self.m_target = np.array(target, float)
        self.m_distance = max(1e-3, float(np.linalg.norm(way)))
        self.m_pitch = -math.asin(max(-1.0, min(
            1.0, way[1] / self.m_distance)))
        self.m_yaw = math.atan2(way[0], way[2])
        self.m_roll = math.radians(roll)
        self._place()

    def _places(self):
        return (np.array(self.m_left.m_position, float),
                np.array(self.m_right.m_position, float))

    def _find_sides(self):
        """0x2B3990: left is who is closer to a point far to the left."""
        one, two = (flat(np.array(fighter.m_position) - self.m_far)
                    for fighter in self.m_fighters)
        if abs(one - two) < TIE:
            one -= 1
        self.m_left, self.m_right = (self.m_fighters if one < two else
                                     self.m_fighters[::-1])

    def _find_way(self):
        """0x2B3B00 and 0x2B3750"""
        left, right = self._places()
        gap = (right - left) * (1, 0, 1)
        length = flat(gap)
        if length >= 4.8 and not any(
                getattr(fighter, 'm_keeps_view', False) for fighter in self.m_fighters):
            self.m_way = gap / length
        self.m_far = (left + right) / 2 * (1, 0, 1) - self.m_way * AWAY

    def _aim(self):
        """0x2B4620: where the camera wants to be."""
        left, right = self._places()
        gap = right - left
        apart, length = flat(gap), float(np.linalg.norm(gap))
        self.m_goal_distance = 1.52 * max(apart, 40)
        way = math.atan2(self.m_way[0], self.m_way[2])
        yaw = getattr(self, 'm_goal_turn', (0, 0, 0))[1]
        if apart ** 2 >= 25:
            self.m_swing = max(-SLACK, min(SLACK, self.m_swing + wrap(
                way - self.m_angle)))
            yaw = wrap(way - math.pi / 2 - self.m_swing)
        # How much higher the ground is under the one than under the other.
        climb = self.m_right.m_standing - self.m_left.m_standing
        pitch, roll, self.m_goal_view = PITCH, 0.0, VIEW
        if abs(climb) >= 40:
            slope = math.atan2(climb, apart)
            pitch = min(math.radians(60), PITCH + max(0.0, abs(
                slope) - math.radians(25)))
            roll = math.radians(12) * math.sin(2 * slope)
            self.m_goal_view = min(45.0, VIEW + 0.15 * min(100, abs(climb)))
        self.m_goal_turn = -pitch, yaw, roll
        goal = (left + right) / 2
        goal[1] += max(12, apart * 0.2667) - FEET
        swing = abs(self.m_swing) / SLACK
        if swing > 0:                       # closer to who is closer to the eye
            if flat(left - self.m_eye) > flat(right - self.m_eye):
                gap = -gap
            goal -= gap * swing * min(1, apart / 10) / 8
        self.m_goal = goal
        rows = [row(self.camera(), np.add(fighter.m_position, (0, HEAD, 0)))
                for fighter in self.m_fighters]
        for outside in (MARGIN - min(rows), max(rows) - (TALL - MARGIN)):
            if outside > 0:
                self.m_goal_distance += 1.5 * outside

    def _place(self):
        """0x2B3C40"""
        self.m_eye = self.m_target + self.m_distance * np.array([
            math.cos(self.m_pitch) * math.sin(self.m_yaw),
            -math.sin(self.m_pitch), math.cos(self.m_pitch) * math.cos(
                self.m_yaw)])
