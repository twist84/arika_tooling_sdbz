"""Tables of the EU-beta character cards and of the windows around them.

The card screens (Dragon Summoning, Customize, character select) share these.
Numbers come from the drawing code and the tables it reads, texts from the
string blocks that 0x3A3750 returns. No game artwork is included: pictures are
named by archive path.
"""
from arika.formats import builds

# Pictures of dis/custom.pix by their number there (0x2C1560).
TEXTURES = {'custom%d' % index: ('dis/custom.pix', index)
            for index in (22, 24, 25, 34, 35, 36, 37, 38, 39, 40, 42, 43)}
TEXTURES['window'] = ('dis/d01/d01t1001.pix', 0)
TEXTURES['buttons'] = ('dis/d00/d00t0401.pix', 0)

# Spelled as on the name plates of the character select.
FIGHTERS = {
    1: 'GOKU', 2: 'VEGETA', 3: 'PICCOLO', 4: 'KRILLIN', 5: 'GOHAN',
    9: 'FRIEZA', 10: 'CHI-CHI', 11: 'CYBORG FRIEZA', 12: 'TRUNKS', 22: 'CELL',
    23: 'ANDROID16', 24: 'ANDROID17', 25: 'ANDROID18', 26: 'MAJIN BUU',
    27: 'ULTIMATE GOHAN', 28: 'VIDEL', 29: 'MAJIN VEGETA', 30: 'KING PICCOLO'}

# Left and top of the 34x51 face on a card, by fighter (0x3482A8).
FACES = {
    1: ('custom38', 152, 0), 2: ('custom38', 186, 0), 3: ('custom38', 220, 0),
    4: ('custom38', 152, 51), 5: ('custom38', 186, 51),
    9: ('custom38', 220, 51), 10: ('custom38', 152, 102),
    11: ('custom38', 186, 102), 12: ('custom38', 220, 102),
    22: ('custom38', 152, 153), 23: ('custom38', 186, 153),
    24: ('custom38', 220, 153), 25: ('custom38', 220, 204),
    26: ('custom39', 0, 0), 27: ('custom39', 34, 0), 28: ('custom39', 68, 0),
    29: ('custom39', 0, 51), 30: ('custom39', 34, 51)}

# Left and top of the seven 15x15 Dragon Balls (0x4A62E0).
BALLS = ((167, 204), (182, 204), (197, 204), (152, 219), (167, 219),
         (182, 219), (197, 219))
ALL_BALLS = 0x7F

# Points from one rank to the next: 1800, or these below level 5 (0x2C5E50).
RANK_POINTS = 1800
YOUNG_LEVEL = 5
_COMMON = (700, 950, 1200, 1400, 1600, 1800, 1800)
_STEADY = (700, 1000, 1300, 1500, 1500, 1800, 1800)
_STEEP = (700, 1000, 1300, 1600, 1800, 1800, 1800)
_SLOW = (700, 850, 1000, 1150, 1300, 1500, 1800)
YOUNG_POINTS = {
    1: _STEADY, 2: _COMMON, 3: _STEADY, 4: _COMMON, 5: _COMMON, 9: _COMMON,
    10: _COMMON, 11: (700, 900, 1100, 1400, 1400, 1400, 1800), 12: _STEADY,
    22: _SLOW, 23: _STEEP, 24: _COMMON, 25: _COMMON, 26: _STEADY, 27: _SLOW,
    28: _STEADY, 29: _STEEP, 30: _STEEP}
# Skill places of a young card, by fighter; the others have 5 (0x1EF4D0).
YOUNG_PLACES = {11: 6, 22: 6, 23: 4, 27: 6, 29: 4, 30: 4}
RANK_COLORS = (  # 0x4A6460
    (0.0, 0.0, 0.0, 0.0), (250 / 255, 206 / 255, 49 / 255, 1.0),
    (128 / 255, 217 / 255, 30 / 255, 1.0),
    (30 / 255, 204 / 255, 217 / 255, 1.0),
    (30 / 255, 153 / 255, 217 / 255, 1.0),
    (166 / 255, 102 / 255, 244 / 255, 1.0),
    (244 / 255, 102 / 255, 185 / 255, 1.0), (0.0, 0.0, 0.0, 1.0),
    (0.0, 0.0, 0.0, 0.0))

# Left and top of each 24x24 picture (0x2C7140).
OWN_ICONS = {        # fighter -> one per bit
    1: ((72, 0), (24, 144), (24, 0), (0, 0), (48, 0)),
    2: ((216, 0), (192, 0), (144, 0), (168, 0)),
    3: ((120, 24), (96, 24), (72, 24)),
    4: ((216, 24), (168, 24), (192, 24)),
    5: ((72, 48), (24, 48), (48, 48)),
    9: ((192, 48), (168, 48)),
    10: ((24, 72), (216, 48), (0, 72)),
    11: ((72, 72), (96, 72), (120, 72)),
    12: ((192, 72), (168, 72), (216, 72)),
    22: ((144, 96), (192, 0), (216, 24), (120, 96), (48, 144), (48, 0)),
    23: ((0, 120), (192, 96), (216, 96)),
    24: ((144, 120), (168, 120), (192, 120)),
    25: ((144, 120), (168, 120), (192, 120)),
    26: ((144, 144), (120, 144), (96, 144)),
    27: ((168, 144), (24, 48), (192, 72)),
    28: ((72, 168), (48, 168), (96, 168)),
    29: ((0, 168), (192, 0)),
    30: ((72, 24), (120, 168), (120, 24)),
}
FIRST_ICONS = ((120, 0), (48, 24), (144, 24), (0, 48), (144, 48), (0, 144),
    (48, 72), (144, 72), (96, 96), (168, 96), (24, 120), (120, 120), (216,
    120), (72, 144), (192, 144), (24, 168), (216, 144), (144, 168), (168,
    168), (192, 168))
SECOND_ICONS = ((24, 0), (48, 0), (72, 0), (96, 0), (0, 24), (24, 24), (48,
    24), (72, 24), (96, 24), (0, 48), (24, 48))
THIRD_ICONS = ((48, 48), (72, 48), (96, 48), (0, 72), (24, 72), (48, 72), (72,
    72), (96, 72), (0, 96), (24, 96), (72, 96), (48, 96), (72, 216), (144,
    216), (168, 216), (96, 216), (120, 216))
OTHER_ICONS = ((24, 96), (48, 96), (72, 96))          # the weapons of Trunks
EMPTY_ICON = (0, 0)
FREE_SLOT, SPENT_SLOT = (192, 216), (216, 216)

# One message per block number of 0x3A3750.
MESSAGES = {
    1: ('Enter Name', 'Please use the directio-', 'nal buttons and \xd7 butt-',
        'on to enter a Player', 'Name.'),
    2: ('Enter Name', 'Now rewriting name.'),
    5: ('Skill acquired!', 'Acquiring new skill.', 'Use directional buttons',
        'to highlight desired skill,', 'button to confirm.'),
    6: ('Skill Up!!', 'Learned a new skill.'),
    13: ('Inherit Complete', 'New Skill', '%s', 'learned.'),
    246: ('Select memory card (PS2)', 'Select a memory card (PS2)',
          'to load a Character Card', 'from:', 'MEMORY CARD slot 1',
          'MEMORY CARD Slot 2'),
    247: ('Select Character', 'Please select', 'a character to create.'),
    248: ('Number of creating cards is the maximum.',
          'You have reached the maximum of', '30 character cards.'),
    249: ('Are you finished creating cards?', 'Yes', 'No'),
    250: ('Select a Character Card to customize.',),
    251: ('No Character Card.',),
    252: ('Customization Contents', 'Check Skill Tree', 'Train New Skill',
          'Skill Inheritance', 'Check Special Skills', 'Change Color',
          'Enter Player Name'),
    253: ('Select Color', 'Press directional button',
          'left/right and press the', '\xd7 button to select a',
          'color to use.'),
    254: ('Select Inherited Skill', 'From %s', 'to %s,',
          'which will you inherit?', '\u3000', 'Inherit Technique Skill',
          'Inherit System Skill'),
    255: ('Confirm Inheritance', '%s will', 'forget the', '%s skill,', '"%s."',
          'OK?', 'Inherit anyway.', 'Never mind.'),
    256: ('Select a Character Card to inherit from.',),
    257: ('Check Skill Tree', 'Press the directional',
          'buttons up and down to', 'check the skill tree.'),
    258: ('Select a Character Card to erase.',),
    259: ('Erase this Character Card?', ' ', 'Yes', 'No'),
    260: ('Are you finished erasing cards?', 'Yes', 'No'),
    261: ('Character Limit Reached', 'Please erase some cards and try again.'),
    297: ('Please select a character card where',
          'all 7 Dragon Balls have been collected.'),
    298: ('Is this character card OK?', 'Yes', 'No'),
}
LOAD_HINT = 'SELECT button: Loading save data.'      # 0x2D1B50
# Where it begins, and how the final versions word it (0x346D74).
LOAD_HINTS = {
    builds.BETA: (267.0, LOAD_HINT), **dict.fromkeys(
        (builds.EUROPE, builds.USA), (
            180.0, 'SELECT button: Load data from the memory card (PS2)')),
    **dict.fromkeys((builds.JAPAN, builds.ARCADE), (
        267.0, 'SELECTボタン：セーブデータの読み込み'))}
NO_DATA = '\uff2e\uff2f\u3000\u3000\uff24\uff21\uff34\uff21'   # 0x4CC750
