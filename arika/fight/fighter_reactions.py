"""What happens to a fighter who is hit, from the EU-beta ELF.

Like the blows in `arika_rules::blows` these are scripts with a step for
every frame. `fighter.m_next` tells the state that follows once all hits of the
frame were dealt.
"""
import math
import random

from arika.fight.native_hit_data import (
    GUARD_PUSHES, GUARD_STUNS, HEALTH, LAUNCHES, PUSHES, STUNS)
from arika.fight.native_sound_data import (
    BATS, BLOWN as BLOWN_UP, CRY, ESCAPES as ESCAPING, HURT, HURT_MORE,
    LAUNCHED as UPWARDS, LIES)
from arika.fight.fighter_throws import (
    BOUNCES as BOUNCED, CAGED, FLOORED, HELD, SENT_DOWN, SKIPS, SLAMMED,
    THROWN, held)
from arika.stage.stage_walls import SOFT, side_of

GUARD, UP, DOWN, BACK, AHEAD = 0x80, 1, 2, 4, 8
GROUND, AIR, HOVERING, LYING = 0, 1, 2, 3
STAND, HOVER, FALL, HIT, LIE, GUARDED, RECOVER, LIE_FACE = (
    0, 32, 35, 36, 37, 44, 55, 60)
LAUNCHED, BLOWN, LAUNCHED_HIGH, SHORT, LANDED = 6, 7, 12, 14, 17
FLINCHES = *range(6), SHORT             # 0x47B900
SHORT_FOR = 43                          # frames (0x4FA8E4)
ON_WALL, OFF_FLOOR = 18, 19
# 0x316F20: how long, and what every three presses add to that; the motion on
# the ground, the effect with its bone and how far above it is, and the cry.
DAZED_FOR, SHAKES_OFF = 120, 2
# 0x371D70: by a move of Buu; how long, a press, and what sets one free.
SHUT_IN, SHUT_FOR, FREES, FREE_AT = 13, 180, 4, 102
SHUTS = 'eff/e26/e26325'
DAZES = {10: (170, 'eff/e00/e00018', 'Ground', 12.0, 4),
         11: (169, 'eff/e00/e00016', 'Chest', 0.0, 5)}
# How to get up: at once, forward, back, to the sides (0x4C11B0).
RISES = ((GUARD, 38), (AHEAD, 39), (BACK, 40), (UP, 41), (DOWN, 42))
ASIDE_FASTER = 1.8
ESCAPE_TURN = 0.02181661
# Out of a fall: which way, how fast up, the pull, how fast along, the brake.
ESCAPES = {79: (0, 1.55, -0.125, 1.0, 0.0), 80: (180, 1.55, -0.115, 1.0, 0.0),
           81: (80, 1.55, -0.115, 1.0, 0.0), 82: (-80, 1.55, -0.115, 1.0, 0.0)}
CATCHES, KEEPS, ENDS = 46, 47, 48       # batting blasts back
# A senzu bean: when it is eaten, when it heals, how long (0x1F3DA0).
EATS, EATEN, HEALS_AFTER, SWALLOWED, LONGEST_MEAL = 76, (25, 45), 60, 90, 3600
KEEPS_KI = (6.0, 5.0, 4.0) + (3.0,) * 8     # each time; then 3 (0x4C1300)
KEEPS_WAIT = 45
STEEP = 65.0                            # from here repeated hits lift less
LIFTS = (0.0,) * 5 + (5.0,) * 6 + (7.0,) * 3 + (
    10.0, 13.0, 15.0, 17.0, 20.0) + tuple(range(25, 31, 5)) + tuple(
        float(angle) for angle in range(31, 76))


# 0x4A0D90: how a slam on the floor throws one up again: along, up, the pull.
BOUNCES = ((0.12, 4.0, -0.11), (0.15, 3.5, -0.11), (0.5, 3.0, -0.11),
           (0.15, 2.2, -0.11))
RINGS = 45, 79                          # how loud it is out of 16's arms
# On a wall: frames on it, what three presses add, and how fast it goes then
# (0x4F9850); then down: the speed and the pull.
STUCK, PRESSES, HURRY, DROP = 120, 3, 4, (-0.5, -0.135)
DUST, DUST_LESS, DUST_WAIT = 2.0, 0.4, 5         # 0x4F97D4 on
FAST, HARD = 4.0, 3.8                   # what flies and lands loudly
BOUNCE_FRAMES, STEEP_UP = 30, 1.48353   # 0x4F97F4; 85 degrees
EXPOSED = 12                            # when blown away, 0x4F9810
RISE_SAFE, FLINCH_SAFE = 12, 11         # then nobody grabs one for a while


# Out of which one may not break: flag 0x40 of 0x1F5440.
NO_WAY_OUT = {THROWN, BOUNCED, CAGED, FLOORED, *DAZES}


def react(fighter, state, argument):
    """The script of one of the states 36 to 42 and 44."""
    if state == HELD:
        return held(fighter)
    if state == HIT:
        kind, hit, angle = argument
        fighter.m_reaction = kind
        if kind in NO_WAY_OUT:                      # 0x1F5440
            fighter.m_no_way_out = True
        elif kind not in (SLAMMED, SENT_DOWN):      # as before
            fighter.m_no_way_out = False
        if kind == SKIPS:
            return skip(fighter, hit, angle)
        if kind == LANDED:
            return land(fighter)
        if kind == ON_WALL:
            return on_wall(fighter)
        if kind == OFF_FLOOR:
            return off_floor(fighter)
        if kind == THROWN:
            return thrown(fighter, hit, angle)
        if kind == CAGED:
            return caged(fighter)
        if kind in (BOUNCED, SLAMMED):
            return bounce(fighter, hit, angle)
        if kind == SENT_DOWN:
            return sent_down(fighter, hit)
        if kind == FLOORED:
            return floored(fighter)
        if kind == SHUT_IN:
            return shut_in(fighter, hit, angle)
        if kind in DAZES:
            return dazed(fighter, kind, hit, angle)
        if kind in FLINCHES:
            return flinch(fighter, kind, hit, angle)
        return fly(fighter, kind, hit, angle)
    if state in (LIE, LIE_FACE):
        return lie(fighter, 181 if state == LIE else 180)
    if state == EATS:
        return eat(fighter, argument)
    if state == GUARDED:
        return guarded(fighter, *argument)
    if state in ESCAPES:
        return escape(fighter, state)
    if state in (CATCHES, KEEPS, ENDS):
        return {CATCHES: catch, KEEPS: keep, ENDS: end}[state](fighter)
    return {38: get_up, 39: roll_ahead, 40: roll_back, 41: roll_aside,
            42: roll_aside}[state](fighter, state, argument)


def pushed(fighter, angle, speed, brake):
    fighter.halt()
    x, z = math.sin(angle), math.cos(angle)
    fighter.m_speed = [speed * x, 0.0, speed * z]
    fighter.m_drag = [-brake * x, 0.0, -brake * z]


def yield_to(fighter, hit, walled):
    """0x318470, 0x1DF110: who has a wall behind pushes the other away."""
    if not walled or hit.m_flags & 0x80 or fighter.m_other is None:
        return fighter.drift()
    before, other = list(fighter.m_position), fighter.m_other
    fighter.drift(False)
    for axis in (0, 2):
        other.m_position[axis] += before[axis] - fighter.m_position[axis]
    fighter.m_position = before
    other.settle()


def flinch(fighter, kind, hit, angle):
    """0x318890, 0x318470: still for a while, then a push."""
    pushed(fighter, angle, *PUSHES[hit.m_push])
    still = STUNS[hit.m_stun]
    fighter.play((150 if fighter.m_stance == GROUND else 450) + (
        6 if kind == SHORT else kind), blend=0.02)
    fighter.cry(HURT if kind < 3 else HURT_MORE)
    walled = False
    while True:
        yield
        walled = walled or fighter.m_walled
        fighter.advance()
        if still <= 0:
            yield_to(fighter, hit, walled)
        if fighter.m_action.m_finished or kind == SHORT and (
                fighter.m_action.frame >= SHORT_FOR):
            fighter.m_next, fighter.m_after = RECOVER, FLINCH_SAFE
        elif still > 0:
            still -= 1


def shut_in(fighter, hit, angle):
    """0x371940, 0x371D70: until it frees itself; each press helps."""
    slot = 171 if fighter.m_stance == GROUND else 471
    pushed(fighter, angle, *PUSHES[hit.m_push])
    still, phase, time, frees = STUNS[hit.m_stun], 0, 0, 0
    computer = fighter.m_computer
    waits = None if computer is None else 2 * (29 - (
        fighter.m_rating.m_skill if fighter.m_rating else 0))
    fighter.play(slot, blend=0.02)
    fighter.m_glow = SHUTS, 'Ground', (0.0, 12.5, 0.0), 0
    presses, = fighter.expect((0x3CF,) * 9)         # 0x4FA540
    fighter.cry(4)
    fighter.sound(1)
    while True:
        yield
        time += 1
        if time >= SHUT_FOR:
            fighter.play(101, blend=0.17)
            fighter.m_glow = None
            fighter.m_next, fighter.m_after = RECOVER, RISE_SAFE
            continue
        speed = 1.0
        if phase == 1 and presses.m_count > 0:
            presses.m_count -= 1
            frees, speed = frees + FREES, float(FREES)
        fighter.advance(speed)
        if still > 0:
            still -= 1
        else:
            fighter.drift()
        if phase == 0:
            if fighter.m_action.frame >= 30 and (
                    fighter.m_glow and fighter.m_glow[3] == 0):
                fighter.m_glow = SHUTS, 'Ground', (0.0, 12.5, 0.0), 1
                fighter.sound(2)
            if waits is not None:
                waits -= 1
                if waits <= 0:
                    presses.m_count = 1
            if presses.m_count > 0:
                phase = 1
                presses, = fighter.expect((0x3CF,) * 9)
                fighter.play(slot, 1, 0.02)
                fighter.m_glow = SHUTS, 'Ground', (0.0, 12.5, 0.0), 2
        elif phase == 1:
            frees += 1
            if frees >= FREE_AT:
                phase = 2
                fighter.play(slot, 3, 0.02)
                fighter.m_glow = None
                fighter.m_flares.append((SHUTS, (
                    fighter.reach(fighter, 'Ground', (0.0, 12.5, 0.0)),
                    fighter.m_angle, 0.0, 1.0), 3))
                fighter.sound(3)
        elif fighter.m_action.m_finished:
            fighter.m_next, fighter.m_after = RECOVER, RISE_SAFE


def dazed(fighter, kind, hit, angle):
    """0x316F20, 0x317360: stays there until it comes to, or is hit."""
    slot, effect, bone, above, cry = DAZES[kind]
    slot += {GROUND: 0, HOVERING: 300, AIR: 600}[fighter.m_stance]
    pushed(fighter, angle, *PUSHES[hit.m_push])
    still, phase, time = STUNS[hit.m_stun], 0, 0
    fighter.play(slot, blend=0.02)
    fighter.m_glow = effect, bone, (0.0, above, 0.0), 0
    fighter.m_news.append(('dazed', 19 - kind))     # which effect
    presses, = fighter.expect((0x3C0,) * 9)         # 0x4F9838
    fighter.cry(cry)
    while True:
        yield
        speed = 1.0
        if phase == 0 and presses.m_count >= PRESSES:
            presses.m_count -= PRESSES
            time, speed = time + SHAKES_OFF, 2.0
        fighter.advance(speed)
        if still <= 0:
            fighter.drift()
        if phase == 0:
            time += 1
            if time >= DAZED_FOR:
                phase = 1
                fighter.play(slot, 2 if fighter.m_grounded else 3, 0.17)
                fighter.m_glow = None
        elif fighter.m_action.m_finished:
            fighter.m_next, fighter.m_after = RECOVER, RISE_SAFE
        if still > 0:
            still -= 1


def fly(fighter, kind, hit, angle):
    """0x314530, 0x3141E0, 0x3161F0: off the ground and down again."""
    rise = float(hit.m_rise)
    if hit.m_flags & 0x800000:
        rise = (rise - math.degrees(fighter.m_lean)) / 2
    elif rise >= STEEP:
        rise = max(STEEP, rise - LIFTS[min(fighter.m_combo, 65)])
    rise, angle = math.radians(rise), angle - math.radians(hit.m_turn)
    speed, pull = LAUNCHES[hit.m_launch]
    # Special moves throw everybody as far.
    if hit.m_launch != 3 and hit.m_launch < 16 and not hit.m_flags & 0x8000:
        speed *= 1 - 0.1 * fighter.weight()
    fighter.halt()
    fighter.m_speed = [speed * math.cos(rise) * math.sin(angle),
                       speed * math.sin(rise),
                       speed * math.cos(rise) * math.cos(angle)]
    fighter.m_pull = [0.0, pull, 0.0]
    fighter.m_stance, fighter.m_careful = AIR, True
    still = STUNS[hit.m_stun]
    fighter.play(460 if kind == BLOWN else 458, blend=0.02)
    if kind == BLOWN or fighter.m_combo < 2:
        fighter.cry(UPWARDS)
    spin, bounces = 3.0 if kind == BLOWN else 1.0, BOUNCE_FRAMES
    exposed = EXPOSED
    while True:
        yield
        fighter.advance(spin)
        if kind == BLOWN and exposed <= 0:
            fighter.keep_safe()
        if still <= 0:
            fighter.drift()
            if kind == BLOWN:
                spin = max(0.5, round(spin - 0.1, 5))
            if fighter.m_walled:
                side = side_of(fighter.m_side)
                if side and side[1] & SOFT:
                    fighter.m_slams[0] = False
            if fighter.m_walled and fighter.slams(0, fighter.m_side):
                fighter.m_next = HIT, (ON_WALL, None, 0.0)
            elif fighter.m_speed[1] <= 0 and fighter.m_grounded:
                if kind != BLOWN and bounces > 0 and fighter.slams(
                        1, fighter.m_ground):
                    fighter.m_next = HIT, (OFF_FLOOR, None, 0.0)
                else:
                    escape = fighter.how_to_escape()
                    fighter.m_next = escape or (HIT, (LANDED, None, 0.0))
        bounces -= 1
        exposed -= 1
        if still > 0:
            still -= 1
            if still == 0 and speed >= FAST and kind != BLOWN:
                fighter.sound(44)


def on_wall(fighter):
    """0x317D80, 0x317FA0: stuck on it for a while, then it slides down."""
    slot = {GROUND: 163, AIR: 763, HOVERING: 463}[fighter.m_stance]
    fighter.halt()
    fighter.play(slot, blend=0.02)
    side = side_of(fighter.m_side)
    if side:            # who has not moved since touches none (0x2FFD78)
        fighter.m_angle = math.atan2(side[0][0], side[0][2])
    fighter.m_slammed, fighter.m_mashed = True, 0
    fighter.cry(BLOWN_UP)
    phase, frames = 0, 0
    slams = [45]
    while True:
        yield
        while slams:
            fighter.sound(slams.pop())
            fighter.effect(1, 'HipBone')
            fighter.shake(1, 1.0)                   # 0x318304
        speed = 1.0
        if phase == 1 and fighter.m_mashed >= PRESSES:
            fighter.m_mashed -= PRESSES
            frames, speed = frames + HURRY, float(HURRY)
        fighter.advance(speed)
        fighter.drift()
        if phase == 0 and fighter.m_action.m_finished:
            phase = 1
            fighter.play(slot + 2, blend=0.17)
        elif phase == 1:
            frames += 1
            if frames >= STUCK:
                phase = 2
                fighter.play(slot + 1, blend=0.17)
        elif phase == 2 and fighter.m_action.frame >= 10:
            phase = 3
            fighter.m_speed = [0.0, DROP[0], 0.0]
            fighter.m_pull = [0.0, DROP[1], 0.0]
        elif phase == 3 and fighter.m_action.m_finished and (
                fighter.m_grounded):
            fighter.halt()
            fighter.m_next = HIT, (FLOORED, None, 0.0)


def off_floor(fighter):
    """0x3151C0, 0x3153C0: the floor throws it nearly straight up."""
    x, _y, z = fighter.m_speed
    angle, (speed, pull) = math.atan2(x, z), LAUNCHES[2]
    speed *= 1 - 0.1 * fighter.weight()
    fighter.halt()
    flat = speed * math.cos(STEEP_UP)
    fighter.m_speed = [flat * math.sin(angle), speed * math.sin(STEEP_UP),
                       flat * math.cos(angle)]
    fighter.m_pull = [0.0, pull, 0.0]
    fighter.play({GROUND: 167, AIR: 767, HOVERING: 467}[fighter.m_stance],
                 blend=0.02)
    fighter.m_careful = fighter.m_slammed = True
    slams = [45]
    while True:
        yield
        while slams:
            fighter.sound(slams.pop())
            fighter.effect(2)
            fighter.shake(0, 1.0)                   # 0x3154DC
        fighter.advance()
        fighter.drift()
        if fighter.m_grounded:
            fighter.m_next = HIT, (LANDED, None, 0.0)


def land(fighter):
    """0x3137F0, 0x313C60: once up again, then along the floor."""
    x, y, z = fighter.m_speed
    thud = 45 if math.hypot(x, y, z) >= HARD else 9
    speed = [x, min(1.4, -0.5 * y), z]
    length = math.hypot(*speed) or 1.0
    fighter.halt()
    fighter.m_speed = speed
    fighter.m_drag = [-0.18 * part / length for part in speed]
    fighter.m_pull = [0.0, -0.11, 0.0]
    fighter.play(176, blend=0.02)
    fighter.sound(thud)
    if thud == 45:
        fighter.effect(25, size=2.0)
    else:
        fighter.effect(24)
    fighter.m_stance, fighter.m_careful = GROUND, True
    down, wait, dust = False, DUST_WAIT, DUST
    fresh = True
    while True:
        yield
        if fresh:
            fresh = False
            fighter.shake(0, 1.0)                   # 0x313CF8
        if thud == 45:                              # dust while it slides
            wait -= 1
            if wait <= 0:
                fighter.effect(25, size=dust + random.random(), group=1)
                wait, dust = DUST_WAIT, max(0.0, dust - DUST_LESS)
        fighter.advance()
        fighter.drift()
        fighter.keep_safe()
        if not down:
            if fighter.m_grounded:
                down, fighter.m_careful = True, False
                fighter.sound(thud)
                if thud == 45:
                    fighter.effect(25)
        elif fighter.m_action.m_finished:
            fighter.enter(LIE)


def thrown(fighter, then, damage):
    """0x3157F0, 0x315910, 0x3159D0: let go, it flies until it lands."""
    fighter.m_stance = AIR
    fighter.m_careful = fighter.m_still = True
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if fighter.m_grounded:
            fighter.lose(damage)
            fighter.m_next = HIT, (
                (then, 3, 0) if then == BOUNCED else (then, None, 0.0))


def caged(fighter):
    """0x3155D0, 0x315640, 0x315780: in a ball that bursts on the floor."""
    fighter.m_stance = AIR
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if fighter.m_grounded:
            fighter.sound(39)
            fighter.m_next = HIT, (BOUNCED, 3, 0)


def bounce(fighter, which, damage):
    """0x315A90, 0x315BD0: hits the floor and is thrown up by it."""
    slammed = fighter.m_reaction == SLAMMED
    quiet = which is None                           # of a pile driver
    along, up, pull = BOUNCES[0 if quiet else 1 if slammed else which]
    fighter.m_careful = True
    fighter.keep_safe()
    phase = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        fighter.keep_safe()
        if phase == 0 and fighter.m_grounded:
            phase = 1
            x, _y, z = fighter.ahead()
            fighter.halt()
            fighter.m_speed = [-along * x, up, -along * z]
            fighter.m_pull = [0.0, pull, 0.0]
            fighter.play(177, 0, 0.02)
            if quiet:
                pass
            elif slammed:                           # 0x313560
                fighter.m_other.sound(RINGS[which])
                fighter.shake(1, 1.0)               # 0x2F03F0
            else:                                   # 0x315F30
                fighter.sound(45)
                fighter.effect(2)
                fighter.shake(0, 1.0)
            fighter.lose(damage)
        elif phase == 1 and fighter.m_speed[1] <= 1.1 + 1e-5:
            phase = 2
            fighter.play(177, 1, 0.0)
        elif phase == 2 and fighter.m_grounded:
            fighter.m_next = HIT, (LANDED, None, 0.0)


# How often it comes up again (0x4F981C): along, up, and until when it does
# not look for the floor; the last time it slows down.
SKIPPING, SKIP_PULL, SKIP_STOPS = (
    (1.3, 1.4, 17), (0.6, 0.8, 35), (0.3, 0.6, 0)), -0.11, 20


def skip(fighter, slot, damage):
    """0x316890, 0x316940: over the floor like a flat stone."""
    fighter.m_careful = fighter.m_still = True
    phase, waits = 0, False
    while True:
        yield
        fighter.advance()
        fighter.drift()
        fighter.keep_safe()
        if waits:
            if fighter.m_action.frame >= SKIPPING[phase - 1][2]:
                waits = fighter.m_careful = False
        elif phase == 3:
            if fighter.m_action.m_finished:
                fighter.m_careful = fighter.m_still = False
                fighter.m_next = LIE, None
        elif fighter.m_grounded and (
                not phase or fighter.m_action.m_finished):
            along, up, until = SKIPPING[phase]
            x, _y, z = fighter.ahead()
            fighter.halt()
            fighter.m_speed = [along * x, up, along * z]
            fighter.m_pull = [0.0, SKIP_PULL, 0.0]
            if phase == 2:
                fighter.m_drag = [-part / SKIP_STOPS
                                  for part in fighter.m_speed]
            fighter.follow(fighter.m_other, slot, 13 + phase,
                           0.0 if phase else 0.02)
            fighter.advance()
            fighter.m_still = fighter.m_careful = True
            if not phase:
                fighter.effect(2, 'Head')
                if damage > 0:
                    fighter.lose(damage)
                fighter.sound(45)
                fighter.shake(0, 1.0)
            else:
                fighter.sound(9)
            phase, waits = phase + 1, until > 0


def sent_down(fighter, then):
    """0x317810, 0x317960: straight to the floor, out of a throw."""
    other = fighter.m_other
    fighter.follow(other, 526, 7, 0.02)
    fighter.halt()
    fighter.m_pull = [0.0, -0.5, 0.0]
    fighter.m_stance, fighter.m_careful, down = AIR, True, False
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if not down:
            if fighter.m_grounded:
                down = True
                fighter.follow(other, 526, 8, 0.02)
                fighter.halt()
        elif fighter.m_action.m_finished:
            fighter.m_next = HIT, (then, None, 0.0)


def floored(fighter):
    """0x317B70, 0x313C60: onto its face, and a bit further."""
    x, _y, z = fighter.m_speed
    length = math.hypot(x, z) or 1.0
    fighter.halt()
    fighter.m_speed = [x, 0.0, z]
    fighter.m_drag = [-0.18 * x / length, 0.0, -0.18 * z / length]
    fighter.play(175, blend=0.02)
    fighter.sound(9)
    fighter.m_stance, fighter.m_careful = GROUND, False
    fighter.keep_safe()
    down, fresh = False, True
    while True:
        yield
        if fresh:
            fresh = False
            fighter.shake(0, 1.0)                   # 0x313CF8
        fighter.advance()
        fighter.drift()
        fighter.keep_safe()
        if not down and fighter.m_grounded:
            down = True
            fighter.sound(9)
        if fighter.m_action.m_finished:
            fighter.enter(LIE_FACE)


def escape(fighter, state):
    """0x1F4520, 0x1F4CF0: out of a fall with a hop, for a bar of ki."""
    ahead = state == 79
    fighter.m_stance = GROUND
    fighter.face()
    fighter.halt()
    fighter.play(114 + state, blend=0.0)
    fighter.m_careful = True
    fighter.shout(ESCAPING)
    fighter.sound(42)
    fighter.pay(20.0)
    hopping = False
    while True:
        yield
        old = fighter.m_action.m_index
        fighter.advance()
        fighter.drift()
        if not ahead or fighter.m_action.frame < 18:
            fighter.keep_safe()
        if not hopping:
            if state > 80:
                fighter.turn_by(ESCAPE_TURN if state == 82 else -ESCAPE_TURN)
            if old != fighter.m_action.m_index:
                turn, up, pull, along, brake = ESCAPES[state]
                angle = fighter.m_angle + math.radians(turn)
                x, z = math.sin(angle), math.cos(angle)
                fighter.m_speed = [along * x, up, along * z]
                fighter.m_drag = [-brake * x, 0.0, -brake * z]
                fighter.m_pull = [0.0, pull, 0.0]
                fighter.m_still = hopping = True
        elif fighter.m_speed[1] <= 0 and fighter.m_grounded:
            fighter.play(114 + state, 3, 0.0)
            fighter.sound(12)
            fighter.advance()
            fighter.halt()
            fighter.enter(RECOVER)


def swing(fighter):
    """One frame of the motions that bat blasts back; is a part over?"""
    old = fighter.m_action.m_index
    fighter.advance()
    fighter.drift()
    return fighter.m_action.m_finished or fighter.m_action.m_index != old


def catch(fighter):
    """0x1E4810, 0x1E48E0: a swing; whoever caught a blast may go on."""
    fighter.face()
    slot = 145 if fighter.m_grounded else 445
    fighter.play(slot, 0, 0.02)
    fighter.halt()
    fighter.m_next = lambda: KEEPS if fighter.m_caught and (
        fighter.m_ki >= KEEPS_KI[0]) else None
    started = turned = False
    while True:
        yield
        over = swing(fighter)
        fighter.pay(0.0, 1)
        if not started:
            started = fighter.m_action.frame >= 8
            if started:
                fighter.shout(BATS)
        elif over and not turned:
            turned = True
            fighter.play(slot, 1, 0.02)
        elif over:
            fighter.come_to_rest()


def keep(fighter):
    """0x1E4ED0, 0x1E4FB0, 0x1E51E0: again and again while guard is held."""
    slot = 145 if fighter.m_grounded else 445
    fighter.play(slot, 2, 0.02)
    fighter.halt()
    fighter.m_caught = False
    count, again = 0, True

    def follows():
        nonlocal again
        cost = KEEPS_KI[count] if count < len(KEEPS_KI) else 3.0
        if not fighter.holds(GUARD):
            return fighter.leaves_catching(True) or ENDS
        if fighter.m_caught:
            if fighter.m_ki < cost:
                fighter.pay(cost, KEEPS_WAIT)
                return ENDS
            fighter.m_caught, again = False, True
            return None
        return ENDS if fighter.m_ki < cost else None
    fighter.m_next = follows
    while True:
        yield
        swing(fighter)
        if again:
            again = False
            fighter.play(slot, 2, 0.02)
            swing(fighter)
            fighter.pay(KEEPS_KI[count] if count < len(KEEPS_KI) else 3.0,
                        KEEPS_WAIT)
            fighter.gain(fighter.m_skills.drains(count))
            count += 1
        else:
            fighter.pay(0.0, 1)


def end(fighter):
    """0x1E4C00, 0x1E4CF0, 0x1E4DA0"""
    fighter.play(145 if fighter.m_grounded else 445, 4, 0.02)
    fighter.halt()
    # Here the game does not mind whether there is enough ki.
    fighter.m_next = lambda: fighter.leaves_catching() or (
        KEEPS if fighter.m_caught else None)
    while True:
        yield
        over = swing(fighter)
        fighter.pay(0.0, 1)
        if over:
            fighter.come_to_rest()


def lie(fighter, slot):
    """0x1DD360, 0x1DCF90, 0x1DD0E0: on its back, or its face (180)."""
    fighter.halt()
    fighter.play(slot, blend=0.17)
    if fighter.m_health:
        fighter.sound(LIES, CRY)                    # one time in six
    fighter.m_stance, frames = LYING, 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        fighter.keep_safe()
        if fighter.m_grounded:
            frames += 1
            fighter.m_pull = [0.0] * 3
        else:
            fighter.m_pull = [0.0, -0.45, 0.0]
        if frames >= 30 and fighter.revives():
            fighter.m_next = lambda: (EATS, slot)
        elif frames >= 30 and fighter.m_health > 0:
            fighter.m_next = lambda: (fighter.how_to_rise(), slot)


def eat(fighter, slot):
    """0x1F3A40, 0x1F3DA0, 0x1F4140: a senzu bean, and then its super gauge.

    It may go on with anything else while the gauge becomes health.
    """
    fighter.halt()
    fighter.play(80, 0 if slot == 180 else 2, 0.01)
    fighter.m_careful = True
    age = done = 0

    def heal(amount):
        fighter.m_health = min(HEALTH, fighter.m_health + amount)
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if age < SWALLOWED:
            fighter.keep_safe()
            if age == EATEN[0]:
                fighter.sound(20)
            elif age == EATEN[1]:
                fighter.m_skills.m_eaten = True
                fighter.effect(20)
                fighter.sound(0x4C)
        if age >= HEALS_AFTER and age % 2 == 0 and not done:
            if age < SWALLOWED:
                heal(2)
            elif fighter.m_super > 0:
                fighter.spend(1)
                heal(2)
            else:
                done = 1
                fighter.play(101, blend=0.17)
        if age == SWALLOWED:
            fighter.m_careful = False
            fighter.sound(0x4B)
            fighter.m_next = lambda: fighter.goes_on()
        age += 1
        done += done > 0
        if done > 12 or age > LONGEST_MEAL:
            fighter.m_next = STAND


def get_up(fighter, _state, slot):
    """0x1DDBA0, 0x1DDC60"""
    fighter.halt()
    fighter.play(183 if slot == 181 else 188, blend=0.17)
    turned = False
    while True:
        yield
        old = fighter.m_action.m_index
        fighter.advance()
        fighter.drift()
        fighter.keep_safe()
        if not turned:
            turned = old != fighter.m_action.m_index
        elif fighter.m_action.frame >= 10:
            fighter.halt()
            fighter.enter(RECOVER)
            fighter.m_ungrabbed = RISE_SAFE
        elif fighter.m_action.m_finished:
            fighter.enter(STAND)
            fighter.m_ungrabbed = RISE_SAFE


def roll(fighter, slot, way, safe):
    """0x1DE250, 0x1DDE30"""
    fighter.face()
    fighter.halt()
    fighter.play(slot, 0, 0.17)
    x, _y, z = fighter.ahead()
    fighter.m_speed = [way * x, 0.0, way * z]
    fighter.play(slot, 1, 0.17)
    fighter.m_still, up = True, False
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if safe:
            fighter.keep_safe()
        if fighter.m_action.m_finished:
            if up:
                fighter.enter(STAND)
                fighter.m_ungrabbed = RISE_SAFE
            else:
                up = True
                fighter.halt()
                fighter.play(slot, 2, 0.17)


def lying(slot, on_back):
    """Who lies on the face, in slot 180, has its own motions."""
    return on_back + (5 if slot == 180 else 0)


def roll_ahead(fighter, _state, slot):
    return roll(fighter, lying(slot, 184), 1.05, False)


def roll_back(fighter, _state, slot):
    return roll(fighter, lying(slot, 185), -1.4, True)


def roll_aside(fighter, state, slot):
    """0x1DE640, 0x1DE960: as far as the motion goes."""
    fighter.face()
    fighter.halt()
    slot = lying(slot, 187 if state == 41 else 186)
    fighter.play(slot, 0, 0.17)
    fighter.play(slot, 1, 0.17)
    while True:
        yield
        fighter.advance(ASIDE_FASTER)
        fighter.drift()
        fighter.keep_safe()
        if fighter.m_action.m_finished:
            fighter.enter(STAND)
            fighter.m_ungrabbed = RISE_SAFE


def guarded(fighter, hit, angle):
    """0x1DED80, 0x1DF110: still, and then a push."""
    pushed(fighter, angle, *GUARD_PUSHES[hit.m_push])
    still, crushed = GUARD_STUNS[hit.m_block], hit.m_block == 2
    fighter.play((140 if fighter.m_stance == GROUND else 440) + (
        2 if crushed else 0), blend=0.02)
    fighter.face()
    walled = False
    while True:
        yield
        walled = walled or fighter.m_walled
        fighter.advance()
        if still <= 0:
            yield_to(fighter, hit, walled)
        if still > 0:
            still -= 1
        if crushed and fighter.m_action.frame >= 30:
            crushed = False
        if math.hypot(*fighter.m_speed) <= 0.001 and not crushed:
            fighter.m_next, fighter.m_after = STAND, RISE_SAFE
            if not fighter.m_grounded and fighter.m_stance != HOVERING:
                fighter.m_next = HOVER if fighter.m_ki > 0 else FALL
