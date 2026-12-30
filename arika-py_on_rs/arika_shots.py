"""Shots of special moves, after the class at 0x4F5160 of the EU-beta ELF.

A shot starts at a bone, looks up or down at the opponent, and flies on. By
its record it can be steered with up and down, turn after the opponent, or hit
more than once: then it does nothing for some frames after each hit.
"""
import math

import numpy as np


STARTS, FLIES, HITS, FADES, ENDS, GONE = (
    'starts', 'flies', 'hits', 'fades', 'ends', 'gone')
# Of a record (0x4AD490 and on): what the shot can do.
STEERED, FOLLOWS = 0x400, 0x800
NEAR = 10.0                             # so close it does not turn
HIGH = 10.0                             # what it aims at, above the feet
FADE = 0.1


def follow(angle, wanted, step, widest):
    """0x3DC330: the numbers as they are, so not across half a turn."""
    if abs(wanted - angle) > widest:
        return angle
    way = wanted - angle
    return wanted if abs(way) <= step else angle + math.copysign(step, way)


# The models of the shots of each fighter: named after the motions.
MODELS = {2: ('e02244', 'e02245', 'e02340'),
          22: ('e22276',),
          29: ('e02244', 'e02245', 'e02340')}
THINNER = 1.0, 0.8, 0.5                 # of a row, one after the other


def model(name):
    return 'eff/%s/%s' % (name[:3], name)


class c_shot_kind:
    """72 bytes of the ELF, in their order."""

    def __init__(self, flags, speed, radius, wide, stage, cone, looks, turns,
                 widest, steers=0.0, count=1, pause=4, life=180, at=None):
        self.m_at = at                              # where in the ELF
        self.m_flags, self.m_speed = flags, speed
        self.m_radius, self.m_wide, self.m_stage = radius, wide, stage
        self.m_cone, self.m_looks = cone, looks
        self.m_turns, self.m_widest, self.m_steers = turns, widest, steers
        self.m_count, self.m_pause, self.m_life = count, pause, life


class c_shot:
    m_kind, m_flash, m_joints = 'shot', None, None

    def __init__(self, owner, data, hits, bone, offset=(0.0, 0.0, 0.0),
                 level=1, look=None, turn=0.0, pitch=None, spin=0.0):
        """`look` is its model, `turn` how it is turned at first."""
        self.m_owner, self.m_target = owner, owner.m_other
        self.m_number, self.m_data = owner.m_moves.m_number, data
        self.m_hits, self.m_level = hits, level
        self.m_bone, self.m_offset, self.m_look = bone, offset, look
        self.m_pitch = 0.0 if pitch is None else pitch
        self.m_yaw, self.m_turned = owner.m_angle + turn, turn
        self.m_aims = data.m_cone and pitch is None
        self.m_spin, self.m_age = spin, 0
        self.m_life, self.m_count = data.m_life, data.m_count
        self.m_state, self.m_solid, self.m_wait = STARTS, True, 0
        self.m_slower = 1.0
        self.m_shown, self.m_size = 1.0, (data.m_looks,) * 3
        self.m_place = self.m_from = None

    def fired(self):
        """What the comparison with the original looks at."""
        return (self.m_data.m_at, self.m_level, self.m_bone, *self.m_offset,
                self.m_pitch if not self.m_aims else 0.0, self.m_turned)

    # -- the way it goes ----------------------------------------------------

    def start(self, place):
        """0x3D1C90"""
        x, _y, z = self.m_owner.m_position
        self.m_place = np.array(place, float)
        self.m_from = np.array((x, self.m_place[1], z), float)
        if self.m_aims:                             # 0x3D1280
            there = self.m_target.m_position
            way = (there[0] - x, self._goal()[1] - self.m_place[1],
                   there[2] - z)
            cone = self.m_data.m_cone
            self.m_pitch = max(-cone, min(cone, math.atan2(-way[1], max(
                5.0, math.hypot(way[0], way[2])))))
        self.m_state = FLIES

    def _goal(self):
        x, y, z = self.m_target.m_position
        return np.array((x, y - self.m_target.m_moves.m_height + HIGH, z))

    def ahead(self):
        flat = math.cos(self.m_pitch)
        return np.array((flat * math.sin(self.m_yaw), -math.sin(self.m_pitch),
                         flat * math.cos(self.m_yaw)))

    def step(self):
        """0x3D0D70"""
        self.m_age += 1
        if self.m_state in (FLIES, HITS):
            self.fly()
            if self.m_state == HITS:                # 0x3B6C80
                self.m_wait -= 1
                if self.m_wait <= 0:
                    self.m_state, self.m_solid = FLIES, True
                    self.m_slower = 1.0
        elif self.m_state == FADES:
            self.m_shown -= FADE
            if self.m_shown <= 1e-6:
                self.m_state = GONE
        elif self.m_state == ENDS:
            self.m_state = GONE
        self.m_life -= 1

    def fly(self):
        """0x3B6DF0"""
        held = self.m_owner.m_seen[0][1] if (
            self.m_data.m_flags & STEERED) else 0
        if held & 3:                                # 0x3D1350
            self.m_yaw += self.m_data.m_steers * (1 if held & 1 else -1)
        elif self.m_data.m_flags & FOLLOWS:         # 0x3D1070
            x, y, z = self._goal() - self.m_place
            if math.hypot(x, z) >= NEAR:
                turns, widest = self.m_data.m_turns, self.m_data.m_widest
                self.m_pitch = follow(self.m_pitch, math.atan2(
                    -y, math.hypot(x, z)), turns, widest)
                self.m_yaw = follow(
                    self.m_yaw, math.atan2(x, z), turns, widest)
        self.m_from = self.m_place if self.m_age > 1 else self.m_from
        self.m_place = self.m_place + self.ahead() * (
            self.m_data.m_speed * self.m_slower)
        if self.m_life <= 0:
            self.m_state = FADES
            self.m_solid = False

    # -- what it meets ------------------------------------------------------

    def meet(self, stage=False):
        """0x3B6BE0, 0x3DF930"""
        if 2 <= self.m_data.m_count == self.m_count:
            self.m_level += 1
        self.m_count -= 1
        self.m_solid = False
        if self.m_count > 0:
            self.m_state, self.m_wait = HITS, self.m_data.m_pause
            self.m_slower = 0.0 if stage else 0.1
        else:
            self.m_state = ENDS

    def hit(self):
        return self.m_hits[self.m_level] if (
            self.m_level < len(self.m_hits)) else None

    def pieces(self):
        return [] if self.m_place is None else [(self.m_from, self.m_place)]


class c_ray(c_shot):
    """0x3B1CA0: part of a row that turns along with who fires it."""
    m_phase = 0

    def start(self, place):
        aimed, self.m_pitch = self.m_pitch, 0.0
        self.m_way = self.ahead()                   # not up or down yet
        self.m_pitch = aimed
        super().start(place)
        self.m_begin, self.m_frames = self.m_place, 0
        thin = THINNER[min(self.m_phase, 2)] * self.m_data.m_looks
        self.m_size = thin, thin, self.m_data.m_looks

    def fly(self):
        """0x3B1AC0"""
        self.m_frames += 1
        self.m_from = self.m_place if self.m_frames > 1 else self.m_from
        self.m_place = self.m_begin + self.m_way * (
            self.m_frames * self.m_data.m_speed)
        if self.m_guided():
            self.m_yaw = self.m_owner.m_angle
        else:
            self.m_guided = lambda: False
        self.m_way = self.ahead()                   # seen a frame later
        if self.m_life <= 0:
            self.m_state, self.m_solid = ENDS, False

    def m_guided(self):
        return False
