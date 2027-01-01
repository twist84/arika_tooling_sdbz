"""The states of grabs and throws; `arika_rules::throws` is what they do.

See `research/NATIVE_FIGHT_THROWS.md`.
"""
HIT, GRABS, THROWS, HELD = 36, 49, 50, 51
# From where one may grab (0x4A0C60), and whom (0x4A0C80).
MAY_GRAB = {*range(9), 43, 45, 52, 53, 55, 76, 77, 78}
GRABBED = {*range(32, 36), 43, *range(45, 50), *range(52, 56), 61,
           *range(31), *range(67, 83)}  # 31 is there, but its sign spoils it
# Reactions of somebody let go: a flight, onto the back, down, once more up.
THROWN, FLOORED, SENT_DOWN, SKIPS, BOUNCES = 16, 22, 24, 25, 27
LANDS = 17
CAGED = 21                              # in a ball, until the floor
SLAMMED = 28                            # like BOUNCES, with a ring
# Reactions out of which every grab takes somebody (0x4F9790): dazed, shut in,
# or stuck on a wall; and those that a long arm and a ride also reach.
HELPLESS = {10, 11, 13, 18}
FLYING, RIDDEN = {6, 12, 15, 19}, {6, 12, 19}   # 0x1FCA74, 0x20A030
