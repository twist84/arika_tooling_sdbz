"""Limbs that grow in some blows: the arms of Piccolo, hands and feet of Buu.

The hits hang on these bones, so they reach as far. From 0x31D600 and 0x35BD00
of the EU-beta ELF; see `research/NATIVE_FIGHT_MOVEMENT.md`.
"""
import math

import numpy as np

# From which frame on it grows, is grown, shrinks, and is as before.
_ARMS = {'R': ('RBicep', 'RHand'), 'L': ('LBicep', 'LHand')}


def _arms(sides, frames, much):
    """Longer from the upper arm on, but not the hand."""
    return tuple(entry for side in sides for entry in (
        (_ARMS[side][0], frames, much, False),
        (_ARMS[side][1], frames, much, True)))


def _swells(bone, frames, much):
    return (bone, frames, much, None),


_PICCOLO = {
    (201, 0): _arms('R', (11, 13, 20, 28), 5.0),
    (216, 0): _arms('L', (8, 10, 17, 25), 5.0),
    (216, 1): _arms('LR', (14, 16, 23, 31), 5.0),
    (800, 0): _arms('R', (10, 12, 20, 26), 4.0),
    (801, 0): _arms('LR', (10, 12, 20, 28), 4.0)}
_PICCOLO[501, 0] = _PICCOLO[201, 0]
_BUU = {
    (201, 0): _swells('RHand', (9, 11, 20, 30), 3.0),
    (205, 0): _swells('LHand', (11, 13, 25, 37), 5.0),
    (206, 0): _swells('LHand', (14, 18, 25, 37), 3.5),
    (215, 2): _swells('LHand', (8, 11, 41, 56), 2.5),
    (216, 0): _swells('LFoot', (8, 11, 25, 35), 3.0),
    (226, 1): _swells('RHand', (0, 45, 100, 110), 3.5),
    (801, 0): _swells('LHand', (2, 6, 25, 35), 4.0) + _swells(
        'RHand', (2, 6, 25, 35), 4.0)}
_BUU[226, 5] = _BUU[226, 1]
for _slot in (201, 205, 206):
    _BUU[_slot + 300, 0] = _BUU[_slot, 0]
for _part in (1, 5):
    _BUU[526, _part] = _BUU[226, _part]
# King Piccolo has the arms of the other one only on the ground.
LIMBS = {3: _PICCOLO, 26: _BUU, 30: {
    key: entries for key, entries in _PICCOLO.items() if key[0] < 800}}


TAIL = 'TailABone', 'TailBBone', 'TailCBone', 'TailDBone', 'TailEBone'
TIP = TAIL[-1]
_SWAYS = -0.5, 1.0, 0.0, -1.0, 0.5      # 0x496340: each joint of the tail


def tail(name, local, how):
    """0x2EE070: a joint of the tail of Cell, longer and bent.

    `how` is how long it is, how far bent in degrees, how far raised, and how
    much is left of the way it sways after it moved.
    """
    long, bent, raised, left = how
    joint = TAIL.index(name)
    aside = math.radians(bent) / 2
    up = math.radians(10 * left) * math.sin(math.tau * left) * _SWAYS[joint]
    up = (up + (0.0 if joint else raised)) / 2
    sine, cosine = math.sin(aside), math.cos(aside)
    x, y = -math.sin(up) * sine, math.cos(up) * sine
    z, w = math.sin(up) * cosine, math.cos(up) * cosine
    return np.array((
        (1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w),
         local[0][3] * long),
        (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w),
         local[1][3]),
        (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y),
         local[2][3]), (0.0, 0.0, 0.0, 1.0)))


def grown(frames, much, frame):
    """0x31E420, 0x35C2A0"""
    first, full, last, end = frames
    if not first <= frame <= end:
        return 1.0
    part = 1.0 if full <= frame < last else (
        (frame - first) / (full - first) if frame < full else
        (end - frame) / (end - last))
    return 1.0 + (much - 1.0) * part


def limbs(number, motion, frame):
    """How long, high and wide bones are, where it is not 1."""
    out = {}
    for bone, frames, much, hand in LIMBS.get(number, {}).get(motion, ()):
        size = grown(frames, much, frame)
        if size != 1.0:
            out[bone] = (size,) * 3 if hand is None else (
                1 / size if hand else size, 1.0, 1.0)
    return out


# The staff of Chi-Chi is two halves, of which one grows. Where it hangs, how
# it is turned there (0x4934C0, 0x493510) and how long the halves are then.
CHICHI, STAFF = 10, ('MeshWeaponA', 'MeshWeaponB')
STOWED = 'Chest', (0.0, -1.0, 0.0), (0.0, -1.0, 0.0)
HELD_STAFF = 'RHand', (0.823, 0.219, 0.154), (-0.2332, 0.0987, -3.1025)
SHORT = 0.5, 0.3


def quaternion(angles):
    """About x, then y, then z."""
    (a, b, c), (x, y, z) = ([turn(angle / 2) for angle in angles]
                            for turn in (math.cos, math.sin))
    return (c * x * b - z * a * y, z * x * b + c * a * y,
            z * a * b - c * x * y, z * x * y + c * a * b)


def staff(name, long):
    """0x2D9900: on which bone a half of it is, and how it lies there.

    `long` is how much longer the second half is, or None on the back.
    """
    bone, offset, angles = STOWED if long is None else HELD_STAFF
    size = (SHORT if long is None else (1.0, long))[STAFF.index(name)]
    return bone, dict(translation=offset, rotation=quaternion(angles),
                      scale=(1.0, 1.0, size))
