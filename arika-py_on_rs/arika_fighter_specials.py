"""Special moves: a command, and then a script of its own (state 54).

Every fighter has some, asked in the order of their rank each frame, before
all else (0x1CBAA0). A command that is complete still needs a fitting state,
and some moves fill of the super gauge (0x22B0D0). `SCRIPTS` has those that
are there; a move without a script is never begun, and its command does not
stand in the way of others. From the EU-beta ELF, like
`arika_fighter_attacks.py`.
"""
import math

from arika_commands import c_command, c_pad
from arika_fighter_homing import aim
from arika_native_sound_data import OWN, VOICE
from arika_native_special_data import SPECIAL_ACTIONS, SPECIALS

SPECIAL = 54
LIGHT, HEAVY, GUARD = 0x100, 0x40, 0x80
GROUND, AIR, HOVERING = 0, 1, 2
ATTACK, HOMING, BLOCK = 53, (26, 27), 43
# From where one may begin (0x4A0C40).
FROM = {*range(18), *HOMING, 32, 33, 39, 45, 47, 48, 52, 53, 55,
        *range(67, 79)}
LATE = 10                               # frames of a blow, a homing attack
REVERSAL = 10                           # what it adds, at the last moment
END = 0.1919862                         # 11 degrees: 0x4F8180


class c_specials:
    """The commands of one fighter, and which of its moves they are."""

    def __init__(self, number, only=None):
        self.m_pad = c_pad()
        self.m_moves = [
            (kind, [c_command(row) for row in rows])
            for kind, rows in SPECIALS.get(number, ()) if (
                kind in SCRIPTS and (only is None or kind in only))]
        self.m_used = None                          # the command that did it

    def step(self, fighter):
        """0x1CBAA0: the place of the first one that may begin, or None.

        Those behind it do not get to see this frame.
        """
        for place, (kind, commands) in enumerate(self.m_moves):
            for command in commands:
                if command.step(self.m_pad) and self._ready(fighter, kind):
                    self.m_used = command
                    return place
        return None

    @staticmethod
    def _ready(fighter, kind):
        """0x22B0D0"""
        state, need = fighter.m_state, NEEDS.get(kind)
        if state in (ATTACK, *HOMING) and (
                fighter.m_locked or fighter.m_since > LATE):
            return False
        if need is not None and not need(fighter):
            return False
        if state == BLOCK:
            return not fighter.m_buttons & GUARD
        return state in FROM and (fighter.m_grounded or fighter.m_ki > 0)


def actions(number):
    """The slots of the special moves of a fighter."""
    return {slot: SPECIAL_ACTIONS[slot]
            for kind, _rows in SPECIALS.get(number, ())
            for slot in (kind + 237, kind + 537) if slot in SPECIAL_ACTIONS}


def special(fighter, place):
    """0x1E29B0: what all of them do at first."""
    kind, _commands = fighter.m_specials.m_moves[place]
    if fighter.m_grounded:
        fighter.m_stance = GROUND
    elif fighter.m_stance != HOVERING:
        fighter.hover_flash()
        fighter.m_stance = HOVERING
    fighter.m_since = 0
    fighter.halt()
    script = SCRIPTS[kind](fighter, bool(fighter.m_specials.m_used.m_strength))
    next(script)
    if fighter.m_reversal:
        fighter.gain(REVERSAL)
    return script


def along(fighter, pitch, speed, brake):
    """0x300E40, 0x300FD0: that way, slower by so much each frame."""
    flat = math.cos(pitch)
    way = (flat * math.sin(fighter.m_angle), -math.sin(pitch),
           flat * math.cos(fighter.m_angle))
    fighter.m_speed = [speed * part for part in way]
    fighter.m_drag = [-brake * part for part in way]


def slot_of(fighter, kind):
    return kind + (237 if fighter.m_grounded else 537)


# How fast ahead and up, the brake, and the pull before and after the top.
RISES = (1.2, 2.0, 0.1, -0.15, -0.105), (1.2, 3.0, 0.1, -0.15, -0.105)


def rise(fighter, heavy):
    """0x1F6DF0, 0x1F6F90: a kick on the way up."""
    fast, up, brake, pull, later = RISES[heavy]
    slot, high = slot_of(fighter, 4), fighter.m_stance == HOVERING
    fighter.face()
    fighter.play(slot, 3 if heavy else 0)
    fighter.m_ungrabbed = 14 if heavy else 9
    fighter.gain(5)
    phase, start = 0, 0.0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0 and frame >= 15:
            phase = 1
            along(fighter, 0.0, fast, brake)
            fighter.m_speed[1] = up
            fighter.m_pull = [0.0, pull, 0.0]
            fighter.sound(22, VOICE)
            fighter.sound(14)
            fighter.m_careful = fighter.m_still = True
            start = fighter.m_position[1]
        elif phase == 1 and fighter.m_speed[1] <= 0.5:
            phase = 2
            fighter.play(slot, 4 if heavy else 1, 0.02)
            fighter.m_still = True
            fighter.m_pull = [0.0, later, 0.0]
        elif phase == 2 and (fighter.m_grounded or (
                high and fighter.m_position[1] <= start)):
            phase = 3
            if fighter.m_grounded:
                fighter.sound(12)
            fighter.halt()
            fighter.play(slot, 6)
            fighter.advance()
        elif phase == 3 and frame >= 7:
            fighter.come_to_rest()


def rush(fighter, heavy):
    """0x1F7430, 0x1F75E0: ahead, and then light or heavy goes on."""
    slot = slot_of(fighter, 5)
    fighter.m_speed = list(fighter.ahead())         # before it turns
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.m_careful = True
    light, strong = fighter.expect((LIGHT,), (HEAVY,))
    fighter.gain(5)
    phase = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame, over = fighter.m_action.frame, fighter.m_action.m_finished
        if phase == 0:
            if over:
                phase = 1
                fighter.play(slot, 1, 0.02)
                along(fighter, -END, 2.5, 0.13)
                fighter.sound(24, VOICE)
        elif phase == 1:
            if frame >= 35:
                phase = 2
                fighter.sound(14)
                light.m_count = strong.m_count = 0
        elif phase == 2:
            if frame >= 45:
                phase = 3
                fighter.m_speed[1] = max(0.0, fighter.m_speed[1])
                fighter.m_drag[1] = 0.0
                fighter.m_pull = [0.0, -0.1, 0.0]
        elif phase == 3 and frame >= 47 and light.m_count:
            yield from dive(fighter, slot)
        elif phase == 3 and frame >= 47 and strong.m_count:
            yield from hop(fighter, slot)
        elif phase == 3:
            if frame >= 55:
                phase = 4
        elif phase == 4 and frame >= 55 and fighter.m_grounded:
            phase = 5
            touch_down(fighter, slot)
        elif phase == 4 and frame >= 57:
            phase = 5
            fighter.halt()
            fighter.play(slot, 4, 0.02)
            fighter.advance()
        elif over or phase == 5 and frame >= 7:
            fighter.come_to_rest()


def touch_down(fighter, slot):
    fighter.sound(12)
    fighter.play(slot, 4, 0.02)
    fighter.advance()


def dive(fighter, slot):
    """0x1F7AD0: straight at the opponent."""
    yield
    fighter.halt()
    fighter.face()
    fighter.play(slot, 2)
    phase = 1
    while True:
        fighter.advance()
        fighter.drift()
        frame, over = fighter.m_action.frame, fighter.m_action.m_finished
        if phase == 1:
            if frame >= 11:
                phase = 2
                pitch = max(math.radians(-30), min(
                    math.radians(45), aim(fighter)[0]))
                yaw, fighter.m_angle = fighter.m_angle, aim(fighter)[1]
                along(fighter, pitch, 3.0, 0.1)
                fighter.m_angle, fighter.m_tumble = yaw, pitch
                fighter.sound(22, VOICE)
                fighter.sound(14)
        elif phase == 2:
            if frame >= 34:
                phase = 3
                fighter.m_pull = [0.0, -0.1, 0.0]
        elif phase == 3:                            # upright again
            left = abs(fighter.m_tumble) - math.radians(5)
            fighter.m_tumble = math.copysign(
                max(0.0, left), fighter.m_tumble)
            if left <= 0:
                phase = 4
        elif phase == 4 and frame >= 46 and fighter.m_grounded:
            phase = 5
            touch_down(fighter, slot)
        elif over or phase == 5 and frame >= 7:
            fighter.come_to_rest()
        yield


def hop(fighter, slot):
    """0x1F7F80: up a little, and down on the opponent."""
    yield
    fighter.halt()
    fighter.play(slot, 3)
    phase = 1
    while True:
        if phase == 2 and fighter.m_action.frame >= 14:
            phase = 3
            fighter.sound(14)
        fighter.advance()
        fighter.drift()
        frame, over = fighter.m_action.frame, fighter.m_action.m_finished
        if phase == 1:
            if frame >= 4:
                phase = 2
                along(fighter, 0.0, 1.0, 0.03)
                fighter.m_speed[1] = 0.65
                fighter.m_pull = [0.0, -0.05, 0.0]
                fighter.sound(30, VOICE)
        elif phase == 4:
            if frame >= 7:
                fighter.come_to_rest()
        elif frame >= 36 and fighter.m_grounded:
            phase = 4
            touch_down(fighter, slot)
        elif frame >= 37:
            phase = 4
            fighter.halt()
            fighter.play(slot, 4, 0.02)
            fighter.advance()
        elif over:
            fighter.come_to_rest()
        yield


def trade(fighter, _heavy):
    """0x1F8440, 0x1F85D0: health for the super gauge."""
    fighter.face()
    fighter.play(slot_of(fighter, 6), 0, 0.02)
    fighter.m_glow = 6
    done = False
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if not done and frame >= 25:
            done = True
            price = min(40, fighter.m_health - 1)
            fighter.lose(price, None)
            fighter.gain(max(20, 2 * price) * 8 // 10)
            fighter.sound(26, VOICE)
            fighter.sound(0, OWN)
        elif done and frame >= 75:
            fighter.come_to_rest()


SCRIPTS = {4: rise, 5: rush, 6: trade}
NEEDS = {6: lambda fighter: fighter.m_health >= 2}
