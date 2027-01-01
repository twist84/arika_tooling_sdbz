"""The strings of blows of the fighters, from their classes in the EU-beta ELF.

A string goes from blow to blow. A blow is what to play (added to 100 on the
ground and to 400 in the air, the place in the action, and the blend), after
which frame it is over (None: with its action) and what may follow: from which
frame, up to before which, a list of buttons, how many of them, the next blow.
`fighter_attacks.py` plays them and has those that need more than this.
"""
HEAVY, LIGHT, JUMP = 0x40, 0x100, 0x200
LL, HH, HL, LH = (LIGHT, LIGHT), (HEAVY, HEAVY), (HEAVY, LIGHT), (LIGHT, HEAVY)
LHH, LLH = (LIGHT, HEAVY, HEAVY), (LIGHT, LIGHT, HEAVY)
ANY = 999


def _string(lists, blows, **how):
    return dict(lists=lists, blows=blows, **how)


# How a frame goes when it is not advance, look for the next blow, turn, move:
#   late: turn and move come before the look, and a new blow only advances
#   early: only the turn comes before the look
#   stiff: a new blow does not turn; `fixed`: nothing turns
# either: a blow with a last frame may also end with its action
_C2 = {
    0: (None, None, ((6, 15, 0, 1, 1), (6, 15, 1, 1, 3))),
    1: ((115, 0, 0.17), None, ((12, 24, 0, 2, 2),)),
    2: ((115, 1, 0.17), 36, ()),
    3: ((116, 0, 0.17), None, ((18, 25, 1, 2, 4), (14, 25, 2, 2, 5))),
    4: ((116, 1, 0.17), 52, ()),
    5: ((116, 2, 0.17), 34, ())}
_C3_LIGHT = {
    0: (None, None, ((8, ANY, 0, 1, 1),)),
    1: ((115, 0, 0.17), 29, ((14, ANY, 0, 2, 2),)),
    2: ((115, 1, 0.17), None, ())}
_C3_HEAVY = {
    0: (None, None, ((21, 39, 0, 1, 1),)),
    1: ((116, 0, 0.02), 35, ((17, 35, 0, 2, 2),)),
    2: ((116, 1, 0.02), None, ())}
_C4_LIGHT = {
    1: ((115, 0, 1 / 30), 26, ((10, ANY, 0, 2, 2),)),
    2: ((115, 1, 0.05), 27, ((11, ANY, 0, 3, 3),)),
    3: ((115, 2, 0.05), 43, ())}
_C4_HEAVY = {
    0: (None, 35, ((15, ANY, 0, 1, 1),)),
    1: ((116, 0, 1 / 15), 27, ((16, ANY, 0, 2, 2),
                               (16, ANY, 1, 2, 'afterimage'))),
    2: ((116, 1, 0.05), 46, ())}
_C5_LIGHT = {
    0: (None, 18, ((6, ANY, 0, 1, 1),)),
    1: ((116, 0, 1 / 30), 25, ((12, 14, 0, 2, 2),)),
    2: ((116, 1, 0.02), 45, ())}
_C5_HEAVY = {
    0: (None, 37, ((12, ANY, 0, 1, 1),)),
    1: ((115, 0, 1 / 15), 38, ((15, ANY, 0, 2, 2),)),
    2: ((115, 1, 0.02), (44, 42), ())}
_C9_LIGHT = {
    0: (None, None, ((7, ANY, 0, 1, 1), (7, ANY, 1, 1, 4))),
    1: ((115, 0, 0.02), None, ((13, ANY, 0, 2, 2),)),
    2: ((115, 1, 0.02), None, ((14, ANY, 0, 3, 3),)),
    3: ((115, 2, 0.02), 35, ()),
    4: ((116, 0, 0.02), None, ((13, 33, 1, 2, 5), (13, 33, 2, 2, 6))),
    5: ((116, 2, 0.02), 41, ()),                    # from behind
    6: ((116, 1, 0.02), 40, ())}
_C10_LIGHT = {
    0: (None, 17, ((6, 15, 0, 1, 1),)),             # forgets what it had
    1: ((115, 0, 0.02), None, ((11, 25, 0, 1, 2),)),
    2: ((115, 2, 0.02), 33, ())}
_C10_HEAVY = {
    0: (None, None, ((26, ANY, 0, 1, 1),)),
    1: ((116, 0, 0.02), None, ((15, 23, 0, 2, 2), (15, 23, 1, 2, 3))),
    2: ((116, 1, 0.02), None, ()),
    3: ((116, 2, 0.02), None, ())}
_C22_LIGHT = {
    0: (None, 16, ((6, 100, 0, 1, 1),)),
    1: ((115, 0, 0.02), 44, ((23, 100, 0, 2, 2),)),
    2: ((115, 2, 0.02), None, ())}
_C23_LIGHT = {
    0: (None, 18, ((5, 19, 0, 1, 1),)),
    1: ((115, 0, 0.02), 34, ((10, 29, 0, 2, 2),)),
    2: ((115, 1, 1 / 30), 40, ())}
_C23_HEAVY = {
    0: (None, 42, ((14, ANY, 0, 1, 1),)),
    1: ((116, 0, 1 / 12), 58, ())}
_C24 = {
    0: (None, None, ((5, 13, 0, 1, 1), (5, 13, 2, 1, 5))),
    1: ((115, 0, 0.02), None, ((11, 22, 0, 2, 2), (11, 22, 1, 2, 4))),
    2: ((115, 1, 0.0), None, ((12, 23, 0, 3, 3),)),
    3: ((115, 2, 0.02), 36, ()),
    4: ((115, 3, 0.02), 36, ()),
    5: ((116, 0, 0.0), None, ((24, 33, 2, 2, 6), (24, 33, 3, 2, 7))),
    6: ((116, 1, 0.02), 52, ()),
    7: ((116, 2, 0.02), 34, ())}
_C26_LIGHT = {
    0: (None, 19, ((6, ANY, 0, 1, 1),)),
    1: ((115, 0, 0.05), 26, ((10, ANY, 0, 2, 2), (10, ANY, 1, 2, 3))),
    2: ((115, 1, 0.05), None, ()),
    3: ((115, 2, 1 / 15), 62, ())}
_C28 = {**{index: _C24[index] for index in range(5)},
        5: ((116, 0, 0.0), None, ((13, 15, 2, 2, 6),)),
        6: ((116, 1, 0.02), None, ())}

# The special moves that a string may end with (0x321574).
STRING_SPECIALS = {'afterimage': 34}

# By fighter and whether the blow is heavy.
STRINGS = {
    (2, False): _string((LH, HH, HL), _C2, low=True),
    (3, False): _string((LH,), _C3_LIGHT, still=True),
    (3, True): _string((HH,), _C3_HEAVY, fixed=True),
    (4, True): _string((HH, HL), _C4_HEAVY),
    (5, False): _string((LH,), _C5_LIGHT),
    (5, True): _string((HH,), _C5_HEAVY),
    (9, False): _string((LHH, HH, HL), _C9_LIGHT),
    (10, False): _string(((HEAVY,),), _C10_LIGHT, stiff=True),
    (10, True): _string((HL, HH), _C10_HEAVY, stiff=True),
    (22, False): _string((HH,), _C22_LIGHT),
    (23, False): _string((LH,), _C23_LIGHT),
    (23, True): _string(((HEAVY,),), _C23_HEAVY),
    (24, False): _string((LHH, LL, HH, HL), _C24, late=True),
    (26, False): _string((HH, HL), _C26_LIGHT, early=True),
    (28, False): _string((LHH, LL, HH), _C28, late=True, either=True)}
for _number, _heavy, _of in ((11, False, 9), (27, False, 5), (30, False, 3),
                             (30, True, 3), (25, False, 24), (29, False, 2)):
    STRINGS[_number, _heavy] = STRINGS[_of, _heavy]
