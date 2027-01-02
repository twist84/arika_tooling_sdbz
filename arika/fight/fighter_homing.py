"""The states of the homing attack; `arika_rules::homing` is what it does."""
from arika.rules import home, home_off

GUARD, HEAVY, LIGHT = 0x80, 0x40, 0x100
HOMES, HOMES_HARD, BREAKS_OFF, THROWN_OFF = 26, 27, 28, 61
HOMING = {HOMES: LIGHT, HOMES_HARD: HEAVY}
LEAPS_ON = {24, 25}                     # with light after a light one hit


def script(fighter, state, heavy=None):
    """`heavy` tells which one a guard threw off."""
    if state in (HOMES, HOMES_HARD):
        return home(fighter, state == HOMES_HARD)
    return home_off(fighter, None if state == BREAKS_OFF else bool(heavy))
