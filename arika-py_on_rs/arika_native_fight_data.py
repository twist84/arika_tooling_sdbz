"""Numbers of a match from the EU-beta ELF, so that it runs without one.

`test_arika_fighter.py` compares them with a supplied ELF.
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
    431: ((431, 0, 0.0, -1.0, HOLD),),
    441: ((441, 0, 0.0, -1.0, LOOP),),
}
for _slot in (110, 111, 112, 113, 410, 411, 412, 413):
    ACTIONS[_slot] = ((_slot, 0, 0.0, -1.0, HOLD),)
for _slot in (735, 736, 737):
    ACTIONS[_slot] = ((_slot, 0, 0.0, 4.0, NEXT), (_slot, 0, 5.0, -1.0, NEXT),
                      (_slot, 1, 0.0, -1.0, LOOP), (_slot, 2, 0.0, -1.0, HOLD))
# Some classes put their own actions in the table (from 0x2DC5F0).
OWN_STAND = frozenset((3, 12, 23, 24, 25, 27, 28, 30))      # variant 0
BRISK, BRISK_SPEED = frozenset((10, 24, 25, 28)), 1.2       # how they walk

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
