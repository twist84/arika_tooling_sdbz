"""Which sounds a fighter makes, from the EU-beta ELF.

Numbers are those of the samples in a file: `VOICE` and `OWN` in that of the
fighter (`ply/pNN/pNN.ase`), `COMMON` in `snd/comeff.ase`.
`test_arika_fight_sound.py` compares them. The numbers next to them are the
functions that ask.
"""
VOICE, OWN, COMMON, CRY = 'voice', 'own', 'common', 'cry'
# What the stage sounds like, and how far (0x240E20): a shot lands on it, and
# a tank of stage 7 breaks.
LANDS, TANK_BREAKS = (20, 100.0), (82, 150.0)
# What the numbers of break effects mean (0x485F60): the first bank is common,
# the others are the stages' own (0x4F85A8 for stage 2, which alone has any).
STAGE_CUES = 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 77, 20
OWN_CUES = {2: ('stg/s02/s02', (0, 1))}
SPARK, EFFECT = 'spark', 'effect'       # 0x2B8A80, 0x389B10
# The files `eff/e00/e#####.ebz` by the number of an effect (0x48F360).
EFFECTS = (8, 5, 6, 7, 8, 12, 13, 14, 16, 18, 22, 23, 75, 312, 28, 29, 27, 77,
           76, 79, 78, 82, 84, 3, 96, 97, 98, 99, 100, 101, 102)
# What flashes where a hit lands: effects with their size (0x4C85B0). The first
# of some is a group of effect 4 instead; 50 more are those against a guard.
# What one shouts with a ki blast, out of a dash, escaping, and batting a blast
# back (0x47CB20).
SHOOTS, DASHES, ESCAPES, BATS = range(4)
BLOW_VOICES = {
    1: (18, 14, 18, 18), 2: (13, 14, 9, 10), 3: (12, 11, 12, 10), 4: (12,
    14, 13, 12), 5: (12, 13, 12, 12), 9: (26, 18, 11, 16), 10: (28, 27, 27,
    27), 11: (11, 18, 13, 11), 12: (20, 19, 18, 23), 22: (12, 13, 11, 16),
    23: (12, 11, 10, 12), 24: (19, 17, 14, 16), 25: (13, 22, 33, 15), 26:
    (21, 18, 16, 21), 27: (13, 13, 13, 13), 28: (14, 12, 11, 11), 29: (10,
    13, 11, 12), 30: (11, 10, 10, 11)}
# Hurt a little, more, off the ground, up high; ...; lying (6, 7), beaten (8):
# one of these by chance (0x47CAA0).
HURT, HURT_MORE, LAUNCHED, BLOWN, LIES, BEATEN = 0, 1, 2, 3, 6, 8
CRIES = {
    1: ((6,), (9,), (7,), (8,), (10,), (10,), (11, 32), (11,), (12,), (13,)),
    2: ((1,), (2,), (3,), (4,), (4,), (4,), (8,), (5, 6), (7,), (8,)),
    3: ((0,), (1,), (2,), (3,), (4,), (4,), (5, 6), (7,), (8,), (9,)),
    4: ((0,), (1,), (2,), (3,), (5,), (4,), (6, 7), (8, 9), (10,), (11,)),
    5: ((0,), (1,), (2,), (3,), (4,), (5,), (6,), (6,), (7,), (8,)),
    9: ((5,), (6,), (7,), (8,), (9,), (10,), (11, 13), (12, 27), (14,),
        (15,)),
    10: ((9,), (10,), (11,), (12,), (13,), (14,), (16, 18), (15, 17), (19,),
        (20,)),
    11: ((2,), (3,), (4,), (6,), (5,), (6,), (7,), (8,), (9,), (10,)),
    12: ((5,), (6,), (7,), (8,), (9,), (10,), (12, 13), (11, 14), (15,),
        (16,)),
    22: ((0,), (1,), (2,), (3,), (4,), (4,), (5, 6), (7, 8), (9,), (10,)),
    23: ((0,), (1,), (2,), (3,), (4,), (5,), (6,), (7,), (8,), (9,)),
    24: ((3,), (4,), (10,), (5,), (6,), (7,), (8,), (9,), (11,), (12,)),
    25: ((1,), (2,), (4,), (6,), (7,), (8,), (9,), (10,), (11,), (12,)),
    26: ((5,), (6,), (7,), (8,), (9,), (10,), (11,), (12,), (13,), (14,)),
    27: ((4,), (5,), (6,), (7,), (8,), (8,), (9,), (10,), (11,), (12,)),
    28: ((1,), (2,), (3,), (4,), (4,), (4,), (5, 6), (7, 8), (9,), (10,)),
    29: ((1,), (2,), (3,), (5,), (5,), (5,), (4, 6), (7,), (8,), (9,)),
    30: ((0,), (1,), (2,), (3,), (4,), (5,), (6,), (7,), (8,), (9,)),
}
# The number in a hit, then against a guard (0x4C1420, 0x4C14D0).
HIT_SOUNDS = (
    (15, 20), (16, 20), (17, 20), (18, 20), (23, 20), (24, 20), (25, 20),
    (26, 20), (32, 34), (39, 35), (38, 34), (39, 35), (33, 35), (51, 35),
    (56, 35), (59, 35), (67, 35), (85, 35), (88, 20), (0, 20), (1, 35))
OWN_HIT_SOUNDS = {11: {0: (25, 20), 1: (26, 20), 4: (23, 28), 5: (24, 28)}}
SILENT = 9999

# A list of some fighters, which their blows refer to (0x2D66D0, 0x2DC960).
VOICES = {
    2: (12, 11, 12, 15, 16, 13, 11, 9, 12, 19, 20, 22),
    9: (16, 17, 19, 26, 18, 18, 16, 24, 20, 25, 24, 21, 16, 28, 24, 23, 29, 22,
        24),
    11: (15, 14, 13, 11, 18, 18, 11, 18, -1, 20, 21, -1, 11, -1, -1, 25, -1,
         -1, -1, 19, 23, 24, 26),
    24: (15, 13, 18, 18, 19, 17, 17, 21, 16, 14, 15, -1, 32, 21, 28,
        20, -1, 18,
         27, 20, 32),
    25: (15, 17, 16, 22, 13, 19, 19, 22, 14, 18, 17, 19, 33, 26, 27,
        20, -1, 19,
         33, 22, 34),
    28: (16, 15, 20, -1, 14, 12, 12, 17, -1, -1, -1, 20, 21, 19, 11,
        20, 24, -1,
         -1, 13, -1),
    29: (12, 11, 13, 14, 15, -1, 16, -1, -1, 19, -1, 20)}
# Later blows of strings: by slot and part from which frame, and what.
_THREE = lambda voices: {(215, 2): ((0, VOICE, voices[0]),),
                         (215, 3): ((0, VOICE, voices[1]),),
                         (216, 1): ((0, VOICE, voices[2]),)}
_VEGETA = lambda voices: {(215, 1): ((0, VOICE, voices[0]),),
                          (216, 1): ((0, VOICE, voices[1]),),
                          (216, 2): ((0, VOICE, voices[2]),)}
_FRIEZA = lambda voices: {
    (215, 2): ((3, VOICE, voices[0]), (11, COMMON, 14)),
    (216, 1): ((4, VOICE, voices[1]),),
    (216, 2): ((0, VOICE, voices[2]), (0, OWN, 0))}
CUES = {
    1: {(216, 3): ((0, VOICE, 14),), (216, 4): ((0, VOICE, 14),)},
    3: {(215, 1): ((0, VOICE, 10),), (216, 1): ((0, VOICE, 10),)},
    4: {(215, 2): ((0, VOICE, 13),), (216, 1): ((0, VOICE, 13),)},
    5: {(201, 0): ((5, OWN, 24),), (215, 0): ((8, COMMON, 14),),
        (215, 1): ((0, VOICE, 10), (8, COMMON, 14))},
    9: _FRIEZA(VOICES[9]), 11: _FRIEZA(VOICES[11]),
    10: {(201, 0): ((0, VOICE, 22),), (216, 0): ((0, VOICE, 21),),
         (216, 1): ((0, VOICE, 24),), (215, 2): ((10, VOICE, 23),),
         (216, 2): ((20, VOICE, 25), (21, OWN, 3))},
    12: {(201, 0): ((0, OWN, 0),), (215, 0): ((0, OWN, 0),),
         (215, 6): ((0, VOICE, 19), (0, OWN, 1)),
         (215, 9): ((0, OWN, 2),), (216, 1): ((0, VOICE, 17),),
         (216, 2): ((0, OWN, 1),)},
    22: {(215, 2): ((0, VOICE, 11),) * 2, (216, 2): ((57, VOICE, 11),)},
    23: {(215, 1): ((0, VOICE, 11),), (216, 0): ((0, VOICE, 10),)},
    24: _THREE(VOICES[24]), 28: _THREE(VOICES[28]),
    26: {(215, 1): ((0, VOICE, 16),), (215, 2): (
        (10, VOICE, 15), (19, VOICE, 15), (28, VOICE, 15)),
        (216, 0): ((0, VOICE, 17),), (216, 1): (
            (1, VOICE, 20), (1, COMMON, 10))},
    27: {(201, 0): ((0, OWN, 0),), (215, 0): ((0, OWN, 0),),
         (215, 6): ((0, VOICE, 15), (0, COMMON, 22)),
         (215, 9): ((0, OWN, 1),)},
    2: _VEGETA(VOICES[2]),
    29: {**_VEGETA(VOICES[29]), (217, 2): ((57, VOICE, 11),)}}
CUES[30] = {part: ((0, VOICE, 12),) for part in CUES[3]}
IN_TIME = {5: 9, 12: 19, 27: 15}        # for the last blow, just in time
# Whose strings do not whistle before each hit (0x30D020).
QUIET = {(5, True), (12, True), (27, True)}
STILL = {(9, 215, 2), (11, 215, 2), (12, 216, 2)}
WHISTLE, WHISTLE_BEFORE = 14, 2
