"""The homing attack: guard with light or heavy, from the EU-beta ELF.

A short wind-up, then one flies at the opponent for up to two seconds and
strikes when close (0x1DFDC0). It costs 20 ki. Guard breaks it off, and once
it hit, the other kind may follow. Who guards it throws the attacker off.
Like `fighter_reactions.py` these are scripts with a step a frame.
"""
import math

from arika.fight.native_sound_data import VOICE
from arika.fight.sword import DRAWN, FADES, GLOWS, SHEATHED

GUARD, HEAVY, LIGHT = 0x80, 0x40, 0x100
GROUND, AIR, HOVERING = 0, 1, 2
STAND, HOVER, FALL, CRASH = 0, 32, 35, 30
HOMES, HOMES_HARD, BREAKS_OFF, THROWN_OFF = 26, 27, 28, 61
HOMING = {HOMES: LIGHT, HOMES_HARD: HEAVY}
# With light as soon as the light one hit: a leap with a kick (0x32AC90).
LEAPS_ON = {24: 49, 25: 44}
# From where it does not begin (0x1E0B10).
NOT_FROM = {9, 11, 12, 14, 15, 17, *range(36, 43), 44, 46, 49, 50, 51}
DASHES = range(18, 26)                  # 0x47C120: these shake it off
KI, SPEED = 20.0, 3.0
# Light, heavy: how close it strikes, frames of the wind-up at least, the brake
# of the blow, its action, which end it has; and off a guard: up by, speed,
# frames (0x4F8088 on, 0x49FBF0, 0x4F8100).
CLOSE, WIND_UP, BRAKES = (20.0, 30.0), (11, 3), (0.13, 0.1)
BLOW, ENDS = (122, 123), (2, 3)
BOUNCE_UP, BOUNCE, BOUNCE_FRAMES = (38.0, 45.0), (1.65, 1.75), (25, 30)
BOUNCE_PULL = -0.105
NEAREST, LEAP, LOST = 3.5, 10.0, 3.0    # 0x4F809C, 0x4F80A0, 0x4F80A8
SHAKEN_OFF = 60.0                       # 0x4F80B4
STEEP = 0.4363323                       # 25 degrees
LONGEST, ON_WALLS = 120, 4
BRAKE, OFF_FRAMES = 0.2143, 15         # when broken off


def script(fighter, state, argument=None):
    if state == BREAKS_OFF:
        return break_off(fighter)
    if state == THROWN_OFF:
        return thrown_off(fighter, argument)
    return home(fighter, int(state == HOMES_HARD))


def aim(fighter):
    """0x302750: down is positive, from where both were a frame ago."""
    x, y, z = (b - a for a, b in zip(
        fighter.m_last, fighter.m_other.m_last))
    return math.atan2(-y, math.hypot(x, z)), math.atan2(x, z)


def nose(fighter):
    """0x1CB7C0"""
    flat = math.cos(fighter.m_tumble)
    return (flat * math.sin(fighter.m_angle), -math.sin(fighter.m_tumble),
            flat * math.cos(fighter.m_angle))


def dot(one, two):
    return sum(a * b for a, b in zip(one, two))


class c_homing:
    """What it goes for, and whether it still follows the opponent."""

    def __init__(self, fighter):
        self.m_fighter = fighter
        self.m_goal = list(fighter.m_other.m_position)
        self.m_follows = math.dist(
            self.m_goal, fighter.m_position) > NEAREST
        if not self.m_follows:
            self.m_goal[1] = fighter.m_position[1]
        self.m_before = fighter.m_other.m_state

    def lose(self):
        """0x1E1500: a dash gets away, if it was not one at the start."""
        fighter, other = self.m_fighter, self.m_fighter.m_other
        x, _y, z = (b - a for a, b in zip(
            fighter.m_position, other.m_position))
        if x * x + z * z < SHAKEN_OFF ** 2 and (
                self.m_before not in DASHES and other.m_state in DASHES):
            self.m_follows = False

    def close(self, radius):
        """0x1E0CA0"""
        return math.dist(self.m_goal, self.m_fighter.m_position) < radius

    def steer(self):
        """0x1E0D50: the goal goes after the opponent, 10 a frame."""
        fighter = self.m_fighter
        if not self.m_follows:
            return
        fighter.m_tumble = aim(fighter)[0]
        speed, drag = fighter.m_speed, math.hypot(*fighter.m_drag)
        x, y, z = (b - a for a, b in zip(
            self.m_goal, fighter.m_other.m_position))
        far = math.hypot(x, z)
        if far >= LEAP:
            x, z = x / far * LEAP, z / far * LEAP
        goal = [part + way for part, way in zip(
            self.m_goal, (x, max(-LEAP, min(LEAP, y)), z))]
        way = [b - a for a, b in zip(fighter.m_position, goal)]
        far = math.hypot(*way)
        if dot(speed, way) < 0 or dot(speed, nose(fighter)) < 0 or far <= LOST:
            self.m_follows = False
            return
        self.m_goal, fast = goal, math.hypot(*speed)
        fighter.m_speed = [part / far * fast for part in way]
        fighter.m_drag = [-part / far * drag for part in way]


def home(fighter, heavy):
    """0x1E0550, 0x1DFDC0, 0x1E0330"""
    chase = c_homing(fighter)
    pitch, fighter.m_angle = aim(fighter)
    if chase.m_follows:
        fighter.m_tumble = pitch
    base = {GROUND: 100, HOVERING: 400, AIR: 700}[fighter.m_stance]
    slot = base + (20 if pitch < -STEEP else 21 if pitch <= STEEP else 22)
    fighter.play(slot, 0, 0.17)
    fighter.halt()
    fighter.m_speed = [SPEED * part for part in nose(fighter)]
    fighter.pay(KI)
    fighter.m_locked, fighter.m_since = True, 0
    fighter.m_landed = False                        # also after a throw
    fighter.m_careful = fighter.m_trails = True     # 0x1E1230
    if heavy:                                   # 0x2E80C0, 0x2E8130
        fighter.sword(DRAWN)
    phase = frames = walls = waits = 0
    sounds = [8]
    stops = False

    def follows():
        """What the buttons make of it."""
        nonlocal stops
        if phase >= 2 and fighter.m_landed:
            fighter.m_careful = False
            other = HOMES if heavy else HOMES_HARD
            if fighter.homing((other,)):
                return other
        if fighter.presses(GUARD):
            if phase == 0:
                stops = True
            elif phase == 1 or waits > 0:
                return BREAKS_OFF
        return None
    fighter.m_next = follows

    def strike():
        """0x1E1640"""
        nonlocal phase
        fighter.m_trails = False
        fighter.play(base + BLOW[heavy], 0, 0.02)
        if heavy and fighter.m_moves.m_number == 1:
            fighter.sound(15, VOICE)
        fast = math.hypot(*fighter.m_speed) or 1.0
        fighter.m_drag = [-part / fast * BRAKES[heavy]
                          for part in fighter.m_speed]
        phase = 2
    leaps = None if heavy else LEAPS_ON.get(fighter.m_moves.m_number)
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if leaps is not None and fighter.m_landed:
            # While both stand still, and in the first frame after that.
            if fighter.m_presses[0].m_count and fighter.goes_on_with(leaps):
                continue
            leaps = None
        chase.lose()
        while sounds:
            fighter.sound(sounds.pop())
        if phase == 0:
            chase.steer()
            frames += 1
            if frames > WIND_UP[heavy] and (
                    not chase.m_follows or chase.close(CLOSE[heavy])):
                if stops:
                    fighter.enter(BREAKS_OFF)
                    continue
                strike()
                frames = 0
            if fighter.m_action.m_finished:
                if stops:
                    fighter.enter(BREAKS_OFF)
                    continue
                phase, frames = 1, 0
                fighter.play(slot, 1, 0.17)
        elif phase == 1:
            chase.steer()
            if chase.close(CLOSE[heavy]):
                strike()
            walls = walls + 1 if fighter.m_walled else 0
            frames += 1
            if walls > ON_WALLS or frames > LONGEST:
                fighter.enter(BREAKS_OFF)
        else:
            hits = fighter.hits()
            hit = hits[fighter.m_hit] if fighter.m_hit < len(hits) else None
            if phase == 2:
                phase = 3
                if hit is not None and not heavy:
                    waits = hit.m_first - 1
            waits -= 1
            if heavy:
                fighter.sword(GLOWS, 4)
                fighter.sword(FADES, 18)
                fighter.sword(SHEATHED, 33)
            if hit is not None and fighter.m_action.frame < hit.m_first:
                chase.steer()
            if fighter.m_action.m_finished or fighter.m_action.frame >= (
                    fighter.m_moves.m_ends[ENDS[heavy]]):
                fighter.come_to_rest()


def break_off(fighter):
    """0x1E3190, 0x1E3270"""
    fast = math.hypot(*fighter.m_speed) or 1.0
    fighter.m_drag = [-part / fast * BRAKE for part in fighter.m_speed]
    fighter.m_pull = [0.0] * 3
    fighter.play(121, 2, 0.17)
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if fighter.m_action.frame >= OFF_FRAMES:
            fighter.come_to_rest()


def thrown_off(fighter, heavy):
    """0x1EBC60, 0x1EBE20: back and up, off a guard."""
    angle, up = fighter.m_angle + math.pi, math.radians(BOUNCE_UP[heavy])
    flat = BOUNCE[heavy] * math.cos(up)
    fighter.halt()
    fighter.m_speed = [flat * math.sin(angle), BOUNCE[heavy] * math.sin(up),
                       flat * math.cos(angle)]
    fighter.m_pull = [0.0, BOUNCE_PULL, 0.0]
    fighter.play(737, 0, 1 / 12)
    fighter.m_careful, fighter.m_stance = True, AIR
    frames = BOUNCE_FRAMES[heavy]
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frames -= 1
        if fighter.m_grounded:
            fighter.m_stance = GROUND
            fighter.enter(STAND)
            fighter.sound(12)
        elif frames <= 0:
            fighter.enter(HOVER if fighter.holds(GUARD) else FALL)
