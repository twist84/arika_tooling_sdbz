"""The states of grabs and throws; `arika_rules::throws` is what they do.

See `research/NATIVE_FIGHT_THROWS.md`.
"""
HIT, GRABS, THROWS, HELD = 36, 49, 50, 51
# Reactions of somebody let go: a flight, onto the back, down, once more up.
THROWN, FLOORED, SENT_DOWN, SKIPS, BOUNCES = 16, 22, 24, 25, 27
LANDS = 17
CAGED = 21                              # in a ball, until the floor
SLAMMED = 28                            # like BOUNCES, with a ring
# Reactions that a long arm and a ride also reach.
FLYING, RIDDEN = {6, 12, 15, 19}, {6, 12, 19}   # 0x1FCA74, 0x20A030
