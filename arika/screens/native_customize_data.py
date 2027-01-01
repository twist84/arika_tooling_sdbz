"""Texts and tables of the Customize screens (EU beta, app 45)."""

HEADINGS = 'custom41'
MENU_LINES = ('Character Customization', 'Create Character Card',
              'Erase Character Card')               # block 242 of 0x3A3750
MENU_HELP = (                                       # blocks 243 to 245
    ('Check Character Card information,',
     'gain/inherit new skills, change name,',
     'and configure other settings.'),
    ('Create a Character Card.',),
    ('Erase Character Cards.',))
KEYBOARDS = (                                       # 0x2D1B10
    ('ABCDEFGHIJ', 'KLMNOPQRST', 'UVWXYZ,.:;', 'abcdefghij', 'klmnopqrst',
     'uvwxyz+-=|'),
    ('0123456789', '!?<>()*/^@', ' ' * 10, ' ' * 10, ' ' * 10, ' ' * 10))
KEYBOARD_RECTS = ((0, 0, 185, 101), (0, 129, 185, 231))   # 0x4909A0
NAME_LETTERS = 14
REFUSED_NAMES = ('OL',)     # the one name in msg/key.txt this keyboard types
SHEET_LINES = {                                     # blocks 3 to 10
    3: ('Next time you play', "you'll get a new skill!"),
    4: ('When the gauge is full,', "you'll learn a new skill!"),
    6: ('Skill Up!!', 'Learned a new skill.'),
    8: ('When the gauge is full,', "you'll get a new skill!"),
    9: ("You'll soon be able to", 'inherit a new skill!'),
    10: ('Skill Up!!', 'Skill can', 'now be inherited!')}
COSTUME_PLACES = {5: 8, 9: 8, 11: 8, 22: 8, 23: 8, 24: 8, 26: 8, 27: 8, 29: 8,
                  30: 8}                            # 0x1F2D00, 10 for the rest
COSTUME_COLORS = {                                  # 0x47C520
    1: (0xE78A3C, 0xD2584B, 0x2966B5, 0x3B874D, 0x5A5A5A,
         0xF1B731, 0x757B7F, 0xF8F8F8),
    2: (0x1F5481, 0x373737, 0xBF9F17, 0x007500, 0x039BA0,
         0x9A9A9A, 0xB22F1B, 0xDEEBF5),
    3: (0x9153A5, 0xE6E6E6, 0x4E93C9, 0x365B26, 0xFEC709,
         0x224371, 0xBC3B13, 0x434343),
    4: (0xFF950F, 0xE55720, 0xA2598A, 0x38B2BD, 0x80AF53,
         0x615DD4, 0x464646, 0xEFEEF3),
    5: (0x825998, 0xDE8539, 0x61B7E9, 0x848484, 0x42883A,
         0x565656, 0xA63B3B, 0xF6F7FD),
    9: (0xBE6CC0, 0xF0661B, 0x4AA6E3, 0x51A54F, 0xE2C74A,
         0x4A5AE2, 0xE24A50, 0x4B4B4B),
    10: (0x5D76D3, 0xFDA4AB, 0x3E9845, 0xBF3C2D, 0xF1BA4C,
         0x4B4D50, 0x9B4DCA, 0xFFFFFF),
    11: (0x92A1CB, 0x727272, 0x9376B1, 0xBBA571, 0xA9674F,
         0x6F8A67, 0xD55456, 0xBCBCBC),
    12: (0x87A7B7, 0xD14C4B, 0x4F58A6, 0xC2BC5D, 0x474747,
         0x3C734A, 0x86579F, 0xFFFFFF),
    22: (0x849D5B, 0xB79C79, 0x929292, 0x54A7D3, 0x7560BF,
         0xE68169, 0x565656, 0xE7EAEF),
    23: (0xD1DF66, 0xECBE2F, 0xF6F483, 0xDD583B, 0x769E63,
         0x606560, 0x5A68C7, 0xEBF2F4),
    24: (0x484949, 0x499430, 0xFDADC1, 0xB058BF, 0xD47842,
         0x3A71D5, 0x45484D, 0xFAFEFE),
    25: (0x6B8899, 0x856791, 0xFDADB1, 0x2C8D48, 0x3A5585,
         0x484848, 0xCB4A39, 0xD7DBDD),
    26: (0xBB61B9, 0x35942E, 0x384EC1, 0xFFCE0C, 0x5DB3E1,
         0xB52323, 0x111111, 0xFFF2D5),
    27: (0x175C84, 0xA4373C, 0xEE7C38, 0x188332, 0xF2CA42,
         0x7D468E, 0x4C4C4C, 0xFFFFFF),
    28: (0xD780D8, 0x28803A, 0xF9ADD3, 0xDE7F2C, 0xFEE384,
         0x9E4A49, 0x484848, 0xEDF4F7),
    29: (0x274B75, 0x3A3A3A, 0x446D36, 0x804688, 0x4CA2BE,
         0xF99931, 0x9E3F37, 0xCAE1E8),
    30: (0x40566B, 0x7E4E80, 0xF3913C, 0x92C0D1, 0x4253C1,
         0xFE77AE, 0x3F4042, 0xDBEDF5),
}
