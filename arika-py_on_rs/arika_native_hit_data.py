"""Numbers of hits from the EU-beta ELF; `test_arika_hits.py` compares them."""
HEALTH = 250
MOST_SUPER, FIRST_ATTACK = 240, 30         # 0x1D2730, 0x4F97A4
# By the number in a hit: damage at the usual setting (0x49B834, column 4).
# How the picture trembles by the flags of a hit (0x4F97AC): the row, how much.
HIT_SHAKING = 0x60000000
HIT_SHAKES = {0x20000000: (2, 0.75), 0x40000000: (0, 1.125),
              0x60000000: (1, 0.75)}
DAMAGE = (1, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 24, 28, 32, 40, 50, 60, 70,
          80, 90, 100, 36, 42, 45, 49)
DEFENCE = {3: 0.2, 4: 0.1, 5: 0.1, 10: 0.1, 11: 0.2, 23: 0.2, 26: 0.1, 28: 0.1,
           29: 0.1, 30: 0.2}            # 0.15 for the others (0x49FD70)
WEIGHT = {4: 0, 5: 0, 9: 0, 10: 0, 23: 2, 25: 0, 26: 2, 28: 0}      # 1
# How long the attacker stands still: frames, a step, frames (0x4A0910).
# With other numbers it does not.
STOPS = {0: (6, 3), 1: (2, 5, 3), 2: (1, 6, 3), 3: (10,), 4: (9,), 5: (8,),
         6: (3,), 7: (7, 4), 8: (7, 3), 9: (5,), 15: (2, 11), 16: (11,)}
# How fast a hit pushes, and what is lost of it in a frame (0x4A0690), and the
# same against a guard (0x4A0710).
PUSHES = tuple((speed, 0.45) for speed in (
    1.6, 1.8, 2.0, 2.2, 2.5, 2.7, 2.9, 3.2, 3.4, 3.6, 5.2, 5.6, 6.0, 6.4, 0.8,
    3.6))
GUARD_PUSHES = ((0.8, 0.1), (1.2, 0.1), (1.5, 0.065), (2.2, 0.1), (2.5, 0.1),
                (2.7, 0.1), (2.9, 0.1), (3.2, 0.1), (3.4, 0.1), (3.6, 0.1),
                (5.2, 0.1), (5.6, 0.1), (6.0, 0.1), (6.4, 0.1), (0.8, 0.1),
                (1.08, 0.0432))
STUNS = (4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 5, 7, 0, 1, 2, 3)     # 0x4A0960
GUARD_STUNS = (12, 16, 12, 10, 12, 14, 16, 18, 20, 22, 24, 26, 0, 1, 2, 3)
# Speeds and pulls of those who fly off, for a weight of 0; each weight more
# takes a tenth (0x4A0170), but not of the fourth and from the 17th on.
LAUNCHES = ((0.9, -0.11), (3.0, -0.1), (1.2, -0.04), (4.0, -0.225),
            (1.8, -0.085), (2.7, -0.11), (0.0, -0.11), (0.3, -0.11),
            (0.6, -0.11), (1.2, -0.11), (1.5, -0.11), (1.8, -0.11),
            (2.1, -0.11), (2.4, -0.11), (2.7, -0.11), (3.0, -0.11),
            (4.5, -0.11), (3.6, -0.11), (4.5, -0.11), (4.5, -0.11),
            (4.5, -0.11), (4.5, -0.11), (4.5, -0.11), (4.5, -0.11),
            (4.5, -0.11), (4.5, -0.11), (4.5, -0.11), (4.5, -0.11),
            (4.5, -0.11), (4.5, -0.11), (4.5, -0.11), (4.5, -0.11))
