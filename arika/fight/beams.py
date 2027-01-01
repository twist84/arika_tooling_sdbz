"""Beams like the Kamehameha, after the class at 0x4F3A20 of the EU-beta ELF.

A beam is a row of points that begins at the hands. The first one flies on, and
every eighth frame a new one is left behind; once the beam is long enough the
last one follows. When it meets somebody it stands still and loses a piece,
for as long as there are any, and each time it hits again. Who fires one may
bend it sideways meanwhile, with up and down.
"""
import math

import numpy as np

STARTS, FLIES, HITS, ENDS, GONE = 'starts', 'flies', 'hits', 'ends', 'gone'
GROWS, WHOLE = 1, 2
# By 0x3CFDC0.
BONES = {4: 'Ground', 5: 'Center', 7: 'Head', 11: 'LForearm', 12: 'LHand',
         14: 'RForearm', 15: 'RHand'}
CONE = math.pi / 4
SPIN = math.radians(6)                  # of the head, in a frame
HIGH = 10.0                             # what it aims at, above the feet


LOOK = 'eff/e01/e01240b'                # also that of the others
JOINTS = 'ABCDEFGHIJKL'


class c_beam_kind:
    """72 bytes of 0x4AD490 and on."""

    def __init__(self, speed, radius, wide, looks, bends=math.radians(1.5),
                 most=6, life=180, frames=8, charge=26, cone=CONE, stage=4.0):
        self.m_speed, self.m_radius, self.m_wide = speed, radius, wide
        self.m_looks, self.m_bends, self.m_most = looks, bends, most
        self.m_life, self.m_frames, self.m_charge = life, frames, charge
        self.m_cone, self.m_stage = cone, stage


class c_beam:
    m_kind, m_flash = 'beam', None      # as others of `c_blasts` have them

    def __init__(self, owner, kind, pieces, hits, bone, offset, level=1,
                 guided=None):
        self.m_owner, self.m_target = owner, owner.m_other
        self.m_number, self.m_data = owner.m_moves.m_number, kind
        self.m_hits, self.m_level = hits, level
        self.m_bone, self.m_offset = bone, offset
        self.m_left, self.m_life = pieces, kind.m_life
        self.m_guided = guided                      # while this is true
        self.m_state, self.m_bend = STARTS, 0.0
        self.m_pitch, self.m_yaw = 0.0, owner.m_angle
        self.m_place = None
        self.m_grows, self.m_lit, self.m_hit = 0, 0, 0
        self.m_time = self.m_shrink = 0
        self.m_wait, self.m_phase = 0, 0
        self.m_points, self.m_tail = [np.zeros(3)], np.zeros(3)
        self.m_solid = True

    def start(self, place):
        """0x3B3DE0, 0x3D1280: from the hands, and up or down at who is met."""
        x, _y, z = self.m_owner.m_position
        self.m_place = np.array(place, float)
        there = self.m_target.m_position
        way = (there[0] - x, there[1] - self.m_target.m_moves.m_height + HIGH
               - self.m_place[1], there[2] - z)
        if self.m_data.m_cone:
            self.m_pitch = max(-self.m_data.m_cone, min(
                self.m_data.m_cone, math.atan2(-way[1], max(
                    5.0, math.hypot(way[0], way[2])))))
        self.m_state = FLIES

    def grow(self):
        """0x3B2970: one piece more, while it is not whole yet."""
        if self.may_grow():
            self.m_left += 1
            return True
        return False

    def may_grow(self):
        return self.m_grows == GROWS and self.m_left + self.m_lit < (
            self.m_data.m_most)

    def feeds(self):
        """Does more of it still come out of the hands?"""
        return self.m_grows != WHOLE and self.m_state not in (ENDS, GONE)

    def step(self):
        """0x3D0D70"""
        if self.m_state == FLIES:
            self._fly()
        elif self.m_state == HITS:
            self._lose()
        elif self.m_state == ENDS:
            self.m_state = GONE
        self.m_life -= 1

    def _leave_point(self):
        self.m_points.insert(1, self.m_points[0].copy())

    def _tail_from(self):
        self.m_tail = self.m_points[-1] - self.m_points[-2]

    def _fly(self):
        """0x3B3F60"""
        if self.m_guided is not None and self.m_guided():
            held = self.m_owner.m_seen[0][1]
            if held & 3:
                self.m_bend += self.m_data.m_bends * (-1 if held & 1 else 1)
        if not self.m_grows:
            self.m_grows, self.m_lit = GROWS, 1
            self.m_left -= 1
            self._leave_point()
            self.m_time = self.m_shrink = 0
        whole = self.m_grows == WHOLE
        self.m_time += 1
        if whole:
            self.m_shrink += 1
            if self.m_time >= self.m_data.m_frames:
                self.m_time = self.m_shrink = 0
                self._leave_point()
                self.m_points.pop()
                self._tail_from()
        elif self.m_time >= self.m_data.m_frames:
            self.m_time = 0
            self._leave_point()
            if self.m_left > 0:
                self.m_left -= 1
                self.m_lit += 1
            else:
                self.m_grows = WHOLE
                self._tail_from()
        self.m_points[0] = self.m_points[0] + self.m_data.m_speed * np.array((
            -math.sin(self.m_bend), 0.0, math.cos(self.m_bend)))
        if whole:
            self._pull_tail()
        if self.m_life <= 0:
            self.m_state = ENDS

    def _pull_tail(self):
        part = self.m_shrink / self.m_data.m_frames
        self.m_points[-1] = self.m_points[-2] + self.m_tail * (1 - part)

    def meet(self, _stage=False, _body=False):
        """0x3B3620: it hit, or was hit."""
        if not self.m_hit:
            self.m_level += 1
        self.m_hit += 1
        self.m_state, self.m_solid = HITS, False
        if self.m_grows == WHOLE:
            self.m_phase = 2
            self.m_lit -= 1
        elif self.m_left > 0:
            self.m_phase, self.m_wait = 0, self.m_data.m_frames
            self.m_left -= 1
        else:
            self.m_phase, self.m_grows = 1, WHOLE
            self.m_shrink = self.m_time
            self.m_lit -= 1
            self._tail_from()

    def _flies_on(self):
        self.m_state, self.m_solid, self.m_phase = FLIES, True, 0

    def _lose(self):
        """0x3B37B0"""
        frames = self.m_data.m_frames
        if self.m_phase == 0:
            self.m_wait -= 1
            if self.m_wait <= 0:
                self._flies_on()
        elif self.m_phase == 1:
            self.m_shrink += 1
            if self.m_shrink >= frames:
                self.m_phase, self.m_shrink = 3, 0
                self._tail_from()
        elif self.m_phase == 2:
            self.m_shrink += 1
            self._pull_tail()
            if self.m_shrink >= frames:
                self.m_phase, self.m_shrink = 3, 0
                self.m_points.pop()
                self._tail_from()
        else:
            self.m_shrink += 1
            self._pull_tail()
            if self.m_shrink >= self.m_time:
                if self.m_lit > 0:
                    self._flies_on()
                else:
                    self.m_state = ENDS

    def hit(self):
        return self.m_hits[self.m_level] if (
            self.m_level < len(self.m_hits)) else None

    def turned(self):
        """0x302170: from the row of points to the stage."""
        cx, sx = math.cos(self.m_pitch), math.sin(self.m_pitch)
        cy, sy = math.cos(self.m_yaw), math.sin(self.m_yaw)
        return np.array(((cy, sy * sx, sy * cx), (0.0, cx, -sx),
                         (-sy, cy * sx, cy * cx)))

    def joints(self):
        """0x3B2CB0: the head, and each joint of the model along the row."""
        turned, wide = self.turned(), self.m_data.m_looks

        def place(at, along, size):
            along = along / (np.linalg.norm(along) or 1.0)
            side = np.cross((0.0, 1.0, 0.0), along)
            side = side / (np.linalg.norm(side) or 1.0)
            out = np.eye(4)
            out[:3, :3] = np.stack((along, np.cross(along, side), side),
                                   1) * size
            out[:3, 3] = at
            return out
        points = [self.m_place + turned @ point for point in self.m_points]
        ways = [b - a for a, b in zip(points, points[1:])] or [-turned[:, 2]]
        ways = [way if np.linalg.norm(way) > 1e-6 else -turned[:, 2]
                for way in ways]
        ways.append(ways[-1])
        head = place(points[0], -ways[0], wide)     # its tip lies along x
        spin = SPIN * (self.m_data.m_life - self.m_life)
        c, s = math.cos(spin), math.sin(spin)
        head[:3, :3] = head[:3, :3] @ ((1, 0, 0), (0, c, -s), (0, s, c))
        last = len(points) - 1
        return head, [place(points[min(index, last)], ways[min(index, last)],
                            wide) for index in range(len(JOINTS))]

    def pieces(self):
        """0x3B29C0: (from, to) of each piece that still does something."""
        if self.m_place is None:
            return []
        points = [self.m_place + self.turned() @ point
                  for point in self.m_points]
        return [(points[index + 1], points[index])
                for index in range(min(self.m_lit, len(points) - 1))]
