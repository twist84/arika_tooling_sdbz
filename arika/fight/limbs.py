"""Limbs that grow in some blows: the arms of Piccolo, hands and feet of Buu.

The hits hang on these bones, so they reach as far. From 0x31D600 and 0x35BD00
of the EU-beta ELF; see `research/NATIVE_FIGHT_MOVEMENT.md`.
"""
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


TIP = 'TailEBone'                       # of the tail of Cell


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


CHICHI, STAFF = 10, ('MeshWeaponA', 'MeshWeaponB')      # two halves
