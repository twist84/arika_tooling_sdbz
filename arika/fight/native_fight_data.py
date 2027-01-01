"""Numbers of a match from the EU-beta ELF, so that it runs without one.

`tests/test_fighter.py` compares them with a supplied ELF.
"""
# Fighter: size, half as wide as it is, how much taller one may stand and still
# touch (0x49FDF0), then the speeds ahead, back, sideways and the two between
# (0x49FBF0).
FIGHTERS = {
    1: (1.0, 3.7, 7.5, 0.55, 0.4, 0.5, 0.5, 0.4),
    2: (0.875, 3.7, 7.5, 0.52, 0.38, 0.5, 0.5, 0.38),
    3: (1.2, 4.85, 7.5, 0.52, 0.38, 0.47, 0.5, 0.4),
    4: (0.73, 3.7, 7.5, 0.57, 0.43, 0.53, 0.53, 0.43),
    5: (0.7, 3.5, 7.5, 0.57, 0.43, 0.5, 0.5, 0.43),
    9: (0.8, 3.1, 7.5, 0.55, 0.4, 0.47, 0.47, 0.4),
    10: (0.96, 3.6, 7.5, 0.57, 0.43, 0.5, 0.5, 0.43),
    11: (0.8, 3.1, 7.5, 0.53, 0.38, 0.5, 0.5, 0.4),
    12: (0.96, 3.7, 7.5, 0.57, 0.4, 0.5, 0.5, 0.4),
    22: (1.175, 3.7, 7.5, 0.55, 0.4, 0.5, 0.5, 0.4),
    23: (1.35, 4.4, 7.5, 0.38, 0.27, 0.32, 0.32, 0.27),
    24: (0.96, 3.7, 7.5, 0.55, 0.4, 0.52, 0.5, 0.4),
    25: (0.96, 3.6, 7.5, 0.6, 0.45, 0.53, 0.53, 0.45),
    26: (1.0, 5.0, 7.5, 0.51, 0.38, 0.51, 0.51, 0.38),
    27: (1.0, 3.7, 7.5, 0.6, 0.45, 0.53, 0.53, 0.45),
    28: (0.93, 3.4, 7.5, 0.6, 0.45, 0.5, 0.5, 0.45),
    29: (0.875, 3.7, 7.5, 0.57, 0.36, 0.5, 0.5, 0.36),
    30: (1.3, 4.95, 7.5, 0.47, 0.33, 0.41, 0.41, 0.34),
}
WIDE, HEIGHT = 3.5, 6.0         # what walls keep away; the middle above ground
# How fast up, along, and the pull: up, ahead, back, then the same but higher.
JUMPS = ((2.56, 0.0, -0.147), (2.56, 1.275, -0.147), (2.56, 1.275, -0.147),
         (3.2, 0.0, -0.105), (3.1, 0.85, -0.105), (3.32, 0.85, -0.105))
SHORT_JUMP = {1: 1.02}          # Goku goes less far
FALL_SPEED, FALL_PULL = -1.0, -0.18
DASH_SPEED, BACK_DASH_SPEED = 1.93, 1.3
HOVER_FASTER = 1.8              # than 1.0, where walking has 1.15 (0x49FCF0)

# Ki in the unit of the gauge: 20 for each bar (0x49FE70).
BARS = {10: 5, 23: 3, 28: 5}    # 4 for the others
KI_PER_FRAME, KI_WAIT, DASH_KI, HOVER_KI = 0.381, 45, 20.0, 0.14

# Actions: motion, variant, first and last frame, flags (0x49E5C0).
LOOP, HOLD, NEXT = 0x20000, 0x10000, 0
ACTIONS = {
    55: ((55, 0, 0.0, -1.0, HOLD),),
    101: ((101, 1, 0.0, -1.0, LOOP),),
    102: ((102, 0, 0.0, -1.0, LOOP),),
    103: ((103, 0, 0.0, -1.0, LOOP),),
    104: ((104, 0, 0.0, -1.0, LOOP),),
    105: ((105, 0, 0.0, -1.0, NEXT), (105, 1, 0.0, -1.0, LOOP)),
    108: ((108, 0, 0.0, -1.0, HOLD),),
    141: ((141, 0, 0.0, -1.0, LOOP),),
    401: ((401, 1, 0.0, -1.0, LOOP),),
    402: ((402, 0, 0.0, -1.0, NEXT), (402, 1, 0.0, -1.0, LOOP)),
    403: ((403, 0, 0.0, -1.0, NEXT), (403, 1, 0.0, -1.0, LOOP)),
    404: ((404, 0, 0.0, -1.0, LOOP),),
    405: ((405, 0, 0.0, -1.0, NEXT), (405, 1, 0.0, -1.0, LOOP)),
    408: ((408, 0, 0.0, -1.0, HOLD),),
    232: ((232, 0, 0.0, -1.0, NEXT), (232, 1, 0.0, -1.0, LOOP)),
    233: ((233, 0, 0.0, -1.0, NEXT), (233, 1, 0.0, -1.0, LOOP)),
    # The first part goes on for ever; nobody gets to the others.
    235: ((235, 0, 0.0, -1.0, LOOP), (235, 1, 0.0, -1.0, 0x200000),
          (235, 2, 0.0, -1.0, LOOP)),
    431: ((431, 0, 0.0, -1.0, HOLD),),
    441: ((441, 0, 0.0, -1.0, LOOP),),
}
for _slot in (110, 111, 112, 113, 410, 411, 412, 413):
    ACTIONS[_slot] = ((_slot, 0, 0.0, -1.0, HOLD),)
for _slot in (735, 736, 737):
    ACTIONS[_slot] = ((_slot, 0, 0.0, 4.0, NEXT), (_slot, 0, 5.0, -1.0, NEXT),
                      (_slot, 1, 0.0, -1.0, LOOP), (_slot, 2, 0.0, -1.0, HOLD))
for _slot in (200, 201, 205, 206, 210, 211, 500, 501, 505, 506, 510, 511,
              800, 801):
    ACTIONS[_slot] = ((_slot, 0, 0.0, -1.0, HOLD),)
for _slot, _count in ((215, 2), (216, 5)):
    for _add in (0, 300):
        ACTIONS[_slot + _add] = tuple((_slot, _part, 0.0, -1.0, HOLD)
                                      for _part in range(_count))
# Being hit, guarding against it, and getting up again.
for _slot in (140, 142, *range(150, 157), 176):
    for _add in (0, 300)[:1 if _slot == 176 else 2]:
        ACTIONS[_slot + _add] = ((_slot + _add, 0, 0.0, -1.0, HOLD),)
# Batting blasts back.
for _slot in (145, 445):
    ACTIONS[_slot] = tuple((_slot, _part, 0.0, -1.0, _flags) for (
        _part, _flags) in enumerate((HOLD, HOLD, NEXT, LOOP, HOLD)))
ACTIONS.update({
    181: ((181, 0, 0.0, -1.0, LOOP),),
    183: ((183, 0, 0.0, -1.0, NEXT), (183, 1, 0.0, -1.0, HOLD)),
    458: ((458, 0, 0.0, -1.0, HOLD), (458, 1, 0.0, -1.0, HOLD)),
    460: ((460, 0, 0.0, -1.0, NEXT), (460, 0, 2.0, -1.0, LOOP))})
for _slot in (100, 400, 700):               # on a wall, and off the floor
    ACTIONS.update({
        _slot + 63: ((_slot + 63, 0, 0.0, -1.0, HOLD),),
        _slot + 64: ((_slot + 64, 0, 0.0, -1.0, HOLD),),
        _slot + 65: ((_slot + 65, 0, 0.0, -1.0, LOOP),),
        _slot + 67: ((_slot + 67, 0, 0.0, -1.0, HOLD),
                     (_slot + 67, 1, 0.0, -1.0, HOLD))})
for _slot in (193, 194, 195, 196):
    ACTIONS[_slot] = ((_slot, 0, 0.0, 8.0, NEXT), (_slot, 0, 9.0, -1.0, NEXT),
                      (_slot, 1, 0.0, -1.0, LOOP), (_slot, 2, 0.0, -1.0, HOLD))
for _up in (183, 188):                      # from the back, and the face
    for _slot, _count in enumerate((3, 3, 2, 2), _up + 1):
        ACTIONS[_slot] = ((_up, 0, 0.0, -1.0, HOLD), (
            _slot, 0, 0.0, -1.0, HOLD), (_up, 1, 0.0, -1.0, HOLD))[:_count]
# The homing attack: wind-up, flight, and more; then its blows.
for _slot in (100, 400, 700):
    _flight = _slot + 21, 1, 0.0, -1.0, LOOP
    ACTIONS.update({_slot + part: (
        (_slot + part, 0, 0.0, -1.0, HOLD), _flight,
        (_slot + part, 1 if part != 21 else 2, 0.0, -1.0, HOLD))
        for part in (20, 21, 22)})
    ACTIONS.update({_slot + part: ((_slot + part, 0, 0.0, -1.0, HOLD),)
                    for part in (122, 123)})
# Those of the two scenes that only the last match has.
ACTIONS.update({
    51: ((51, 0, 0.0, -1.0, LOOP), (51, 1, 0.0, -1.0, NEXT),
         (51, 2, 0.0, -1.0, LOOP)),
    57: ((57, 0, 0.0, -1.0, NEXT), (57, 1, 0.0, -1.0, LOOP)),
    **{_slot: ((_slot, 0, 0.0, 4.0, NEXT), (_slot, 0, 5.0, -1.0, NEXT),
               (_slot, 1, 0.0, -1.0, LOOP), (_slot, 2, 0.0, -1.0, HOLD))
       for _slot in (736, 737)}})
ACTIONS[121] += (121, 3, 0.0, -1.0, HOLD), (121, 4, 0.0, -1.0, LOOP)
# Dazed: down into it, on and on, and out of it, on the ground or not.
for _slot in (169, 170, 469, 470, 769, 770):
    _motion = _slot - 300 * (_slot > 700)
    ACTIONS[_slot] = (
        (_motion, 0, 0.0, -1.0, NEXT), (_motion, 1, 0.0, -1.0, LOOP),
        (_motion, 2, 0.0, -1.0, HOLD), (_motion, 3, 0.0, -1.0, HOLD))
for _slot in (171, 471):                    # shut in: on and on, and free
    ACTIONS[_slot] = (
        (_slot, 0, 0.0, -1.0, LOOP), (_slot, 1, 0.0, -1.0, NEXT),
        (_slot, 2, 0.0, -1.0, LOOP), (_slot, 3, 0.0, -1.0, HOLD))
# Grabbing, and what one plays who was thrown.
for _slot in (175, 225, 525):
    ACTIONS[_slot] = ((_slot, 0, 0.0, -1.0, HOLD),)
ACTIONS.update({
    158: ((158, 0, 0.0, -1.0, NEXT), (158, 1, 0.0, -1.0, LOOP)),
    161: ((161, 0, 0.0, -1.0, NEXT), (161, 1, 0.0, -1.0, LOOP)),
    177: ((177, 0, 0.0, -1.0, LOOP), (177, 1, 0.0, -1.0, NEXT),
          (177, 2, 0.0, -1.0, LOOP)),
    80: ((80, 0, 0.0, -1.0, NEXT), (80, 1, 0.0, -1.0, LOOP),
         (80, 2, 0.0, -1.0, NEXT), (80, 1, 0.0, -1.0, LOOP)),   # a senzu bean
    180: ((180, 0, 0.0, -1.0, LOOP),),
    188: ((188, 0, 0.0, -1.0, NEXT), (188, 1, 0.0, -1.0, HOLD))})
# Some classes put their own actions in the table (from 0x2DC5F0).
OWN_STAND = frozenset((3, 12, 23, 24, 25, 27, 28, 30))      # variant 0
BRISK, BRISK_SPEED = frozenset((10, 24, 25, 28)), 1.2       # how they walk


def _paced(motion, *parts):
    """One motion in parts, each to a last frame and with its own speed."""
    starts = [0.0] + [end + 1 for end, _speed in parts[:-1]]
    return tuple((motion, 0, start, end, HOLD if end < 0 else NEXT, speed)
                 for start, (end, speed) in zip(starts, parts))


def _air(first, slow, speed):
    return _paced(800, (first, 1.0), (slow, speed), (-1.0, 1.0))


# The second half of a swing, which does not count as another one: fighter,
# slot, record. The others ask 0x312680.
SAME_SWING = {
    (1, 216, 6), (1, 136, 3), (3, 215, 2), (4, 215, 3), (9, 216, 3),
    (10, 215, 1), (10, 216, 3), (10, 216, 4), (11, 216, 3), (22, 215, 1),
    (22, 215, 3), (22, 216, 2), (22, 216, 3), (29, 217, 2), (29, 217, 3),
    (30, 200, 1), (30, 215, 2)}
AGAIN = 0x800000                # where `Trans` begins at 0 once more
OWN_ACTIONS = {number: {800: _air(7.0, 17.0, 0.5)}
               for number in (1, 2, 9, 11, 22, 24, 25, 28, 29)}
OWN_ACTIONS.update({number: {800: _air(7.0, 20.0, 0.65)}
                    for number in (4, 5, 12, 27)})
OWN_ACTIONS.update({
    3: {800: _air(12.0, 20.0, 0.4)}, 10: {800: _air(6.0, 13.0, 0.35)},
    23: {800: _air(7.0, 21.0, 0.7)}, 30: {800: _air(12.0, 20.0, 0.4)}})
OWN_ACTIONS[22][233] = tuple(
    (233, _part, 0.0, -1.0, LOOP if _part == 3 else NEXT)
    for _part in (0, 1, 1, 1, 2, 3))
OWN_ACTIONS[22].update({
    51: (*ACTIONS[51], (51, 3, 0.0, -1.0, LOOP), (51, 4, 0.0, -1.0, NEXT),
         (51, 5, 0.0, -1.0, LOOP), (51, 6, 0.0, -1.0, NEXT),
         (51, 7, 0.0, -1.0, LOOP)),
    57: (*ACTIONS[57], (57, 2, 0.0, -1.0, HOLD), (57, 3, 0.0, -1.0, LOOP),
         (57, 4, 0.0, -1.0, NEXT), (57, 5, 0.0, -1.0, LOOP),
         (57, 6, 0.0, -1.0, NEXT), (57, 7, 0.0, -1.0, LOOP))})
for _slot in (200, 500):
    OWN_ACTIONS[3][_slot] = _paced(_slot, (7.0, 1.0), (-1.0, 0.7273))
    OWN_ACTIONS[30][_slot] = _paced(
        200, (1.0, 0.6667), (7.0, 1.0), (-1.0, 0.7273))
OWN_ACTIONS[30][500] = (*OWN_ACTIONS[30][200][:2], (
    500, *OWN_ACTIONS[30][200][2][1:]))
for _number in (12, 27):
    for _slot, _flags in ((201, AGAIN), (501, NEXT)):
        OWN_ACTIONS[_number][_slot] = (
            (_slot, 0, 0.0, 6.0, _flags, 0.875), (_slot, 0, 7.0, -1.0, HOLD))


def _whole(*parts):
    """Records that play whole motions: their parts, by number."""
    return tuple((part, 0.0, -1.0, HOLD, 1.0) for part in parts)


def _begun(part, end, speed, flags=NEXT):
    """A motion whose first frames are slower."""
    return ((part, 0.0, end, flags, speed), (part, end + 1, -1.0, HOLD, 1.0))


# The actions of strings: part of the motion, first and last frame, flags,
# speed. The motion has the number of the action.
_PARTS = {
    (1, 216): (*_whole(0, 1, 2, 3, 4, 5), (6, 0.0, -1.0, LOOP, 1.0),
               *_whole(7)),
    (3, 215): (*_whole(0), *_begun(1, 6.0, 0.875)),
    (4, 215): (*_whole(0, 1), *_begun(2, 6.0, 0.875)),
    (4, 216): _whole(0, 1),
    (5, 215): (*_whole(0), *_begun(1, 7.0, 0.8889)),
    (5, 216): (*_whole(0), (1, 2.0, -1.0, HOLD, 1.0)),
    (9, 215): (*_whole(0, 1), (2, 3.0, -1.0, HOLD, 1.0)),
    (9, 216): (*_whole(0), (1, 4.0, -1.0, HOLD, 1.0),
               *_begun(2, 9.0, 0.9091)),
    (9, 206): (*_whole(0), (0, 38.0, -1.0, HOLD, 1.0)),
    (10, 215): ((0, 0.0, 13.0, NEXT, 1.0), (0, 14.0, -1.0, HOLD, 0.6364),
                *_whole(1)),
    (10, 216): (*_whole(0, 1), (2, 0.0, 28.0, NEXT, 1.0),
                (2, 29.0, 33.0, NEXT, 0.5), (2, 34.0, -1.0, HOLD, 1.0)),
    (12, 215): (*_begun(0, 8.0, 0.9), *_begun(1, 8.0, 0.9),
                *_begun(2, 8.0, 0.9), *_whole(3, 4, 5),
                (6, 0.0, -1.0, HOLD, 1.3)),
    (12, 216): _whole(0, 1, 2, 3, 4),
    (22, 215): (*_begun(0, 4.0, 0.8), *_begun(1, 7.0, 0.8889)),
    (22, 216): (*_whole(0, 1), (1, 57.0, -1.0, HOLD, 1.0), *_whole(2)),
    (23, 215): _whole(0, 1), (23, 216): _whole(0),
    (24, 215): _whole(0, 1, 2, 3, 4), (24, 216): _whole(0, 1, 2, 3),
    (26, 215): _whole(0, 1, 2),
    (26, 216): (*_whole(0), (1, 0.0, -1.0, NEXT, 1.0),
                (2, 0.0, -1.0, LOOP, 1.0)),
    (28, 215): _whole(0, 1, 2, 3, 4)}
for _new, _old in (((11, 215), (9, 215)), ((11, 216), (9, 216)),
                   ((11, 206), (9, 206)),
                   ((25, 215), (24, 215)), ((25, 216), (24, 216)),
                   ((29, 217), (22, 216)),
                   ((30, 215), (3, 215)), ((27, 215), (12, 215)),
                   ((27, 216), (5, 216))):
    _PARTS[_new] = _PARTS[_old]
for (_number, _slot), _records in _PARTS.items():
    for _add in (0, 300):
        OWN_ACTIONS.setdefault(_number, {})[_slot + _add] = tuple(
            (_slot + _add, *_record) for _record in _records)

# Throws: motions of both, by the action of the thrower. `526` is in the air.
def _throws(motion, *variants, **own):
    return tuple(own.get('_%d' % place, (motion, variant, 0.0, -1.0, HOLD))
                 for place, variant in enumerate(variants))


_HOP = {'_3': (226, 3, 0.0, 10.0, HOLD), '_4': (226, 4, 0.0, 2.0, HOLD, 0.1),
        '_5': (226, 4, 3.0, -1.0, HOLD)}
_FLOWS = {'_3': (226, 3, 0.0, -1.0, NEXT), '_8': (226, 8, 0.0, -1.0, NEXT)}
_STAYS = {'_6': (226, 2, 0.0, 0.0, HOLD)}         # only its first frame
_THROWS = {
    1: (_throws(226, *range(7)), _throws(526, *range(7))),
    2: (_throws(226, *range(6)),) * 2, 3: (_throws(226, *range(6)),) * 2,
    4: (_throws(226, *range(4)),) * 2,
    5: (_throws(226, *range(6), **_HOP),) * 2,
    9: (_throws(226, *range(12), **_FLOWS),) * 2,
    10: (_throws(226, *range(4)), _throws(526, *range(4))),
    12: (_throws(226, 0, 1, 2, 3, 4, 0, 5, 6, 7,
                 _5=(201, 0, 23.0, -1.0, HOLD)),) * 2,
    22: (_throws(226, 0, 1, 2, 3, 4, 1, 5, 3),) * 2,
    23: (_throws(226, *range(6)), (
        *_throws(526, *range(6)), (526, 6, 0.0, -1.0, LOOP))),
    24: (_throws(226, 0, 0, 1, 3, 3, 4, 2, 2, **_STAYS), _throws(
        526, 0, 5, 1, 3, 7, 4, 2, 6, _0=(526, 0, 0.0, 63.0, NEXT),
        _3=(526, 3, 0.0, 60.0, NEXT)))}
for _new, _old in ((11, 9), (25, 24), (26, 22), (27, 5), (28, 24), (29, 2),
                   (30, 3)):
    _THROWS[_new] = _THROWS[_old]
for _number, _records in _THROWS.items():
    OWN_ACTIONS.setdefault(_number, {}).update(zip((226, 526), _records))
for _slot in (225, 525):
    OWN_ACTIONS[10][_slot] = ((_slot, 0, 0.0, 15.0, NEXT),
                              (_slot, 0, 16.0, -1.0, HOLD, 0.5517))

# After which frame a blow is over (0x49FC70): light, heavy, two against a
# guard, light and heavy ki blast, blows after a dash, in the air, one more.
_ENDS = (14, 33, 19, 39, 30, 32, 41, 42, 24, 33)
ATTACK_ENDS = dict.fromkeys((2, 10, 24, 25, 28, 29), _ENDS)
ATTACK_ENDS.update(dict.fromkeys((3, 30), (
    13, 35, 19, 41, 30, 32, 41, 49, 31, 36)))
ATTACK_ENDS.update(dict.fromkeys((4, 26), (
    14, 34, 19, 37, 28, 44, 40, 38, 24, 34)))
ATTACK_ENDS.update(dict.fromkeys((9, 11), (
    15, 35, 19, 39, 30, 39, 41, 65, 24, 33)))
ATTACK_ENDS.update(dict.fromkeys((12, 27), (*_ENDS[:7], 54, 24, 33)))
ATTACK_ENDS.update({
    1: (13, 30, 19, 39, 30, 32, 42, 51, 27, 36),
    5: (14, 37, 19, 40, 31, 33, 43, 40, 27, 28), 22: (*_ENDS[:7], 45, 24, 33),
    23: (17, 41, 19, 39, 37, 39, 43, 57, 26, 37)})

# The lines on which a match may start, x and z of both ends (0x4858F0). The
# fighters stand 15 to each side of the middle.
START_APART = 15.0
_MIDDLE = (-15.0, 0.0, 15.0, 0.0)
STARTS = {
    0: (_MIDDLE,),
    1: ((20.3, 66.0, 14.5, 34.4), (-175.5, 204.7, -201.1, 208.0),
        (-182.6, -80.4, -141.7, -91.9)),
    2: ((-85.0, 70.0, -85.0, 40.0), (-335.9, -194.0, -307.3, -182.3),
        (-67.3, -183.7, -37.1, -185.7), (432.4, 44.2, 451.5, 34.2)),
    3: (_MIDDLE,),
    4: (_MIDDLE, (104.7, 234.4, 82.7, 260.6), (174.5, -41.8, 204.4, -36.8),
        (-302.0, -123.7, -297.7, -90.8)),
    5: ((-3.2, 6.9, 22.4, -3.4), (-113.7, 242.8, -96.9, 222.7),
        (279.9, -50.8, 272.9, -80.5), (278.3, -79.5, 265.0, -105.6)),
    6: (_MIDDLE,),
    7: (_MIDDLE,),
    10: (_MIDDLE, (-165.0, 0.0, -135.0, 0.0), (135.0, 0.0, 165.0, 0.0)),
    12: ((-15.0, 0.1, 15.0, 0.1),),
}
STARTS.update({8: STARTS[1], 9: STARTS[2], 11: STARTS[1]})
# And in the second area of a stage (the other word at 0x485EF0).
SECOND_STARTS = {
    3: (_MIDDLE,),
    4: (_MIDDLE, (-71.5, 347.8, -79.3, 323.8), (303.1, -114.1, 311.1, -145.8),
        (-278.9, 30.1, -304.0, 9.1)),
    5: ((-18.9, 42.6, 10.4, 36.4), (-127.2, 276.5, -110.4, 249.4),
        *((168.0, -35.4, 182.9, -62.0),) * 2)}

# After a match: x and z of who is shown and of the other (0x485DF0, by stage
# from 0x485EF0; only stages 3 to 5 have another place once they broke).
CHEERS = {
    0: ((15.0, 0.0), (15.0, 0.0)), 1: ((26.0, 190.0), (26.0, 160.0)),
    2: ((72.5, 106.2), (72.5, 121.2)), 3: ((0.0, 100.0), (0.0, 115.0)),
    4: ((0.0, 0.0), (0.0, 15.0)), 5: ((-3.2, 6.9), (22.4, -3.4)),
    6: ((0.0, 76.2), (0.0, 91.2)), 7: ((390.0, 0.0), (410.0, 0.0)),
    10: ((15.0, 0.0), (15.0, 0.0)), 12: ((15.0, 0.0), (15.0, 0.0))}
CHEERS.update({8: CHEERS[1], 9: CHEERS[2], 11: CHEERS[1]})
SECOND_CHEERS = {3: ((-13.1, -216.9), (-8.0, -150.5)),
                 4: ((303.1, -114.1), (311.1, -145.8)),
                 5: ((168.0, -35.4), (182.9, -62.0))}
