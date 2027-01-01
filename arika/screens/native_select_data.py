"""Numbers and words of the EU beta's character select (app 11).

Copied from the code and tables of SLES_541.61; the addresses are in
`research/NATIVE_CARD_SCREENS.md`.
"""

# Fighter -> name on the panel (0x4F91F4) and its four ratings (0x48F580).
RATINGS = {
    0: ('???', (0, 0, 0, 0)),                  # an empty square
    1: ('GOKU', (5, 3, 3, 3)), 2: ('VEGETA', (3, 3, 5, 3)),
    3: ('PICCOLO', (3, 4, 4, 2)), 4: ('KRILLIN', (2, 2, 5, 5)),
    5: ('GOHAN', (5, 3, 3, 2)), 9: ('FRIEZA', (2, 4, 5, 4)),
    10: ('CHI-CHI', (2, 3, 2, 5)), 11: ('CYBORG FRIEZA', (4, 2, 5, 3)),
    12: ('TRUNKS', (5, 3, 2, 3)), 22: ('CELL', (5, 2, 4, 4)),
    23: ('ANDROID16', (5, 2, 3, 0)), 24: ('ANDROID17', (4, 2, 3, 2)),
    25: ('ANDROID18', (2, 2, 3, 5)), 26: ('MAJIN BUU', (4, 2, 4, 4)),
    27: ('ULTIMATE GOHAN', (5, 2, 3, 3)), 28: ('VIDEL', (4, 3, 0, 5)),
    29: ('MAJIN VEGETA', (5, 3, 5, 3)), 30: ('KING PICCOLO', (4, 4, 2, 2)),
}

FIGHTERS = frozenset(RATINGS) - {0}

# Fighters that a new save keeps locked (0x32A680).
LOCKED = frozenset((11, 26, 27, 28, 29, 30))

# The eighteen squares: four rows of four and one of two (0x3F05E0).
CELLS = (27, 28, 26, 11, 5, 4, 25, 9, 1, 12, 22, 2, 10, 3, 23, 24, 30, 29)
HOME = ((8, 0, 2), (11, 3, 2))      # square, column and row of each player

# Fighter -> its square in dis/d02.pix (0x490740); an empty square is 19.
SQUARES = {fighter: 'custom%d' % index for index, fighter in enumerate(
    (1, 2, 3, 4, 5, 9, 10, 11, 12, 22, 23, 24, 25, 26, 27, 28, 29, 30))}
EMPTY_SQUARE = 'custom19'

# The order in which each fighter's costumes come up (0x47C760).
COLOR_ORDER = {
    1: (1, 2, 3, 4, 5, 7, 8, 6, 9, 10), 2: (1, 2, 4, 7, 3, 8, 5, 6, 9, 10),
    3: (1, 2, 3, 7, 4, 8, 5, 6, 9, 10), 4: (1, 2, 7, 8, 3, 4, 5, 6, 9, 10),
    5: (1, 2, 3, 7, 4, 5, 8, 6, 9, 10), 9: (1, 2, 8, 3, 7, 5, 4, 6, 9, 10),
    10: (1, 2, 3, 4, 7, 5, 8, 6, 9, 10), 11: (1, 2, 7, 5, 8, 6, 3, 4, 9, 10),
    12: (1, 2, 7, 3, 5, 8, 4, 6, 9, 10), 22: (1, 2, 8, 7, 3, 4, 5, 6, 9, 10),
    23: (1, 2, 8, 4, 7, 5, 3, 6, 9, 10), 24: (1, 2, 4, 7, 8, 3, 5, 6, 9, 10),
    25: (1, 2, 7, 3, 8, 5, 4, 6, 9, 10), 26: (1, 4, 3, 6, 2, 5, 8, 7, 9, 10),
    27: (1, 2, 4, 3, 5, 6, 7, 8, 9, 10), 28: (1, 2, 7, 3, 4, 5, 6, 8, 9, 10),
    29: (1, 2, 3, 4, 5, 6, 7, 8, 9, 10), 30: (1, 5, 7, 3, 4, 6, 2, 8, 9, 10),
}

NEED_CARD = (                                           # text 241
    'In order to play in Z Survivor mode, a',
    'character card must be created.', 'Character cards can be created',
    'in the Customize menu.')

# Pictures of dis/d02.pix, which starts with those of dis/custom.pix.
TEXTURES = {'custom%d' % index: ('dis/d02.pix', index) for index in (
    *range(24), 47, 48, 49, 50, 63, 65, 71, 72, 73, 74, 75, 76, 77, 78, 79,
    80, 82)}

# The stage part of the Versus panel (0x4AA1A8, 0x2C6F90, 0x37C7C0).
# What is written on those pictures; 10 and 11 have none.
STAGE_TITLES = {
    0: 'Test ground', 1: 'Wasteland', 2: 'Eastern Capital',
    3: "Kami's Lookout", 4: "Enma's Palace", 5: 'Planet Namek',
    6: 'World Tournament', 7: 'Cell Ring', 8: 'Wasteland at night',
    9: 'Eastern Capital at night', 10: 'Training room',
    11: 'Dragon Summoning', 12: "King Kai's Planet"}
STAGE_NAMES = {0: 60, 1: 0, 2: 20, 3: 40, 4: 60, 5: 80, 6: 100, 7: 0, 8: 20,
               9: 40, 12: 80}
STAGE_PICTURES = {0: 'custom71', 6: 'custom77', 3: 'custom74', 2: 'custom73',
                  1: 'custom72', 7: 'custom78', 5: 'custom76', 12: 'custom82',
                  4: 'custom75'}
STAGE_VARIANTS = {2: (9, 'custom80'), 1: (8, 'custom79')}

HANDICAP = 'Handicap Setting', 'Please set your handicap.'          # 239
STAGE = 'Battle Stage Setting', 'Please set your battle stage.'     # 240

USE_CARD = 'Use this card?', '\u3000', 'Confirm', 'Check Skills'     # 0
