"""The states of who was hit; `arika_rules::reactions` is what happens then."""
from arika.fight.fighter_throws import HELD
from arika.rules import guarded, held, react as react_in, react_to

GUARD, UP, DOWN, BACK, AHEAD = 0x80, 1, 2, 4, 8
HIT, LIE, GUARDED, LIE_FACE = 36, 37, 44, 60
LAUNCHED, BLOWN, LAUNCHED_HIGH, SHORT = 6, 7, 12, 14
FLINCHES = *range(6), SHORT             # 0x47B900
ON_WALL, OFF_FLOOR = 18, 19
DAZES = {10, 11}
ESCAPES = range(79, 83)                 # out of a fall
CATCHES, KEEPS, ENDS = 46, 47, 48       # batting blasts back
EATS = 76                               # a senzu bean


def react(fighter, state, argument):
    """The script of one of the states 36 to 42 and 44."""
    if state == HELD:
        return held(fighter)
    if state == HIT:
        return react_to(fighter, *argument)
    if state == GUARDED:
        return guarded(fighter, *argument)
    return react_in(fighter, state, argument or 0)
