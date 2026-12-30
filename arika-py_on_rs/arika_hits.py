"""The hits of blows and the spheres of a body, from a fighter's `act.cht`.

`arika_cht.py` reads the names of the motions there; this reads what hangs on
them (0x2AC930, 0x2ADCE0, 0x1CF410). See `research/NATIVE_FIGHT_HITS.md`.
"""
import math
import struct

import numpy as np

# The bones that a number means (0x49FBD0 and 0x1CF410).
BONES = ('Head', 'Chest', 'HipBone', 'LBicep', 'LForearm', 'LHand', 'RBicep',
         'RForearm', 'RHand', 'LThigh', 'LShin', 'LFoot', 'RThigh', 'RShin',
         'RFoot', 'TailABone', 'TailBBone', 'TailCBone', 'TailDBone', 'Ground',
         'TailEBone', 'TailCBone')      # the last two of Cell (0x2EDCB0)
OWN_BONES = {10: {20: 'AtkA', 21: 'AtkB'}}      # the ends of her staff
# Which of the 18 spheres of a body hang on which bone, and belong together.
BODY = (('Head', 1), ('Chest', 2), ('HipBone', 2), ('LForearm', 2),
        ('RForearm', 2), ('LShin', 3), ('RShin', 3), ('TailABone', 1),
        ('TailCBone', 1))
ALWAYS = (0, 9999)
FOR_THROWS = 0xD00                              # flags of another kind of hit
GRABBING = 0x100                                # one that begins a throw
HOLDS_NOTHING = 0x1000000
PARRIES = 0xC00                                 # meets blows, not bodies
NO_BLOW = 0x9000D80                             # what a parry cannot meet


def on_bones(number, spheres):
    """With the names of what they hang on, which two of them share."""
    own = OWN_BONES.get(number, {})
    return [(*place, own.get(bone) or BONES[bone])
            for *place, bone in spheres if bone < len(BONES)]


class c_hit:
    """One entry of 68 bytes: what a blow does, and while which frames."""

    def __init__(self, data, spheres=()):
        self.m_data = data = bytes(data)
        (self.m_kind, self.m_breaks, self.m_block, self.m_damage,
         self.m_points, self.m_launch, _six, self.m_push) = data[:8]
        self.m_rise, = struct.unpack_from('<b', data, 11)
        self.m_stop, self.m_stun, self.m_reward = data[12:15]
        self.m_spark = data[10]
        self.m_height = data[16]                # which the computer goes by
        self.m_near, = struct.unpack_from('<f', data, 20)
        self.m_turn, self.m_sound = struct.unpack_from('<2h', data, 24)
        self.m_flags, self.m_first, self.m_last = struct.unpack_from(
            '<IHH', data, 28)
        self.m_spheres = tuple(spheres)         # x, y, z, radius, bone


class c_hits:
    """By motion and variant: hits, more spheres, and spheres that rest."""

    def __init__(self, data):
        self.m_data, self.m_at = data, 0
        if data[:8] != b'\0\0\x01\0CHT ':
            raise ValueError('expected a CHT file')
        self.m_at = 20 + 32 * self._word(16)
        self.m_body = [sphere and (part, *sphere[:4]) for part, sphere in zip(
            [part for part, (_bone, count) in enumerate(BODY)
             for _point in range(count)] + [None] * 18, self._spheres(18))]
        self.m_body = [sphere for sphere in self.m_body
                       if sphere and sphere[0] is not None]
        self._take(4000)
        self.m_hits, self.m_more, self.m_rests = {}, {}, {}
        while self.m_at < len(data):
            self._motion()

    def _word(self, at):
        return struct.unpack_from('<I', self.m_data, at)[0]

    def _take(self, size):
        at = self.m_at
        self.m_at += size
        if self.m_at > len(self.m_data):
            raise ValueError('the CHT file ends too early')
        return at

    def _spheres(self, count, at=None):
        """Pointers that were, and a sphere for each that was not null."""
        at, out = self._take(4 * count) if at is None else at, []
        self.m_at = (self.m_at + 15) & ~15
        for index in range(count):
            self.m_at = (self.m_at + 15) & ~15
            if not self._word(at + 4 * index):
                out.append(None)
                continue
            x, y, z, _w, radius, bone = struct.unpack_from(
                '<5fI', self.m_data, self._take(32))
            out.append((x, y, z, radius, bone))
        return out

    def _motion(self):
        motion, count, _unknown = struct.unpack_from(
            '<3I', self.m_data, self._take(12))
        base = self._take(136 * count)
        for variant in range(count):
            at, key = base + 136 * variant, (motion, variant)
            self.m_hits[key], self.m_more[key], self.m_rests[key] = [], [], []
            for index in range(2, 18):
                if self._word(at + 4 * index):
                    child = self._take(68)
                    spheres = self._spheres(8, child + 36)
                    self.m_hits[key].append(c_hit(
                        self.m_data[child:child + 36],
                        filter(None, spheres)))
            for index in range(26, 34):
                if self._word(at + 4 * index):
                    child = self._take(36)
                    first, last = struct.unpack_from('<2H', self.m_data, child)
                    self.m_more[key].append((first, last, [
                        sphere for sphere in self._spheres(8, child + 4)
                        if sphere]))
            for index in range(18, 26):
                if self._word(at + 4 * index):
                    mask, _two, first, last, _five, _six = struct.unpack_from(
                        '<6H', self.m_data, self._take(12))
                    self.m_rests[key].append((mask, first, last))


def touch(one, two):
    """0x2AE460: where spheres of a blow meet spheres of a body, or None.

    Both sides are lists of a middle and a radius in the world. The place is on
    the skin of the body, towards the blow.
    """
    for middle, radius in one:
        for other, wide in two:
            far = math.dist(middle, other)
            if far <= radius + wide:
                return tuple(other + (middle - other) * (
                    min(1.0, wide / far) if far else 1.0))
    return None
