"""The blows of the fighters, each a short script with a step for every frame.

What comes before the first `yield` begins a blow; `c_fighter` goes on once a
frame until it is in another state. From the EU-beta ELF; the numbers next to
the scripts are its functions.
"""
import math

from arika.fight.blasts import leaves
from arika.fight.fighter_strings import ANY, JUMP, STRINGS, STRING_SPECIALS
from arika.fight.native_sound_data import (
    DASHES as DASHING, IN_TIME, OWN as OWN_FILE, QUIET, SHOOTS, VOICE, VOICES)
from arika.fight.sword import DRAWN, FADES, GLOWS, SHEATHED

HEAVY, GUARD, LIGHT, UP, DOWN, BACK, AHEAD = 0x40, 0x80, 0x100, 1, 2, 4, 8
GROUND, AIR, HOVERING = 0, 1, 2
LAND, HOVER, FALL = 11, 32, 35
# What a blow keeps of a dash, where it is not 0.065 less in a frame.
DASH_BRAKES = {(9, True): 0.0625, (11, True): 0.0625, (12, False): 0.125,
               (12, True): 0.0625, (27, False): 0.125, (27, True): 0.0625}
AIM, AIM_LONG = math.radians(0.5), math.radians(2)     # turns in a frame


SILENCE = -1


def begin_attack(fighter, before):
    """0x1CD1B0: which blow it is, by the state before, stance and buttons."""
    light = bool(fighter.m_seen[0][0] & ~fighter.m_seen[1][0] & LIGHT)
    heavy = not light
    if before in (18, 19, 20, 21):
        return after_dash(fighter, heavy)
    if fighter.m_stance == AIR:
        return in_the_air(fighter, heavy)
    if 0 < fighter.m_forward <= 10:
        return throw(fighter, heavy)
    key = fighter.m_moves.m_number, heavy
    fighter.m_whistling = key not in QUIET
    if key in OWN:
        return OWN[key](fighter)
    if key in STRINGS:
        return string(fighter, 100 + heavy, **STRINGS[key])
    fighter.m_whistling = False
    return plain(fighter, 100 + heavy, int(heavy))


def is_over(fighter, kind):
    """0x1CCDA0, 0x1CDAE0"""
    return fighter.m_action.m_finished or (
        fighter.m_action.frame >= fighter.m_moves.m_ends[kind])


def start(fighter, slot):
    """0x3124F0; returns what the slots add in this stance."""
    base = 100 if fighter.m_stance == GROUND else 400
    fighter.halt()
    fighter.face()
    fighter.play(base + slot, blend=0.02)
    return base


def plain(fighter, slot, kind):
    """0x312460, 0x312DB0: one blow."""
    start(fighter, slot)
    fighter.sound(14)
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if is_over(fighter, kind):
            fighter.come_to_rest()


# Who shouts when the ki blast begins, not at frame 10.
SHOUTS_FIRST = {9, 10, 11, 12, 22, 23, 24, 25}


def throw(fighter, heavy):
    """0x312DB0 and those of some fighters: a ki blast."""
    start(fighter, 110 + heavy)
    left = list(leaves(fighter.m_moves.m_number, heavy))
    silent, steams = True, fighter.m_moves.m_number == 23
    if steams:                                      # 0x2F1B80
        fighter.m_hands_off = {'L'}
    if fighter.m_moves.m_number in SHOUTS_FIRST:
        fighter.shout(SHOOTS)
        silent = False
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if silent and fighter.m_action.frame >= 10:
            silent = False
            fighter.shout(SHOOTS)
        if steams and fighter.m_action.frame >= 35:
            steams, fighter.m_hands_off = False, set()
        if fighter.m_moves.m_number == 10:          # 0x2DAB50
            fighter.m_fan = 2 <= fighter.m_action.frame < 30
        if is_over(fighter, 4 + heavy):
            fighter.come_to_rest()
        elif left and fighter.m_action.frame >= left[0]:
            left.pop(0)
            if fighter.m_moves.m_number == 10:      # 0x2DAC00
                fighter.sound(4, OWN_FILE)
            if fighter.m_moves.m_number == 4 and not left and heavy:
                fighter.shout(SHOOTS)               # for the second one
            fighter.m_thrown.append((int(heavy), fighter.hits()))


def after_dash(fighter, heavy):
    """0x312820, 0x3126D0: with what is left of the speed of a dash."""
    speed = math.hypot(*fighter.m_speed)
    fighter.halt()
    x, _y, z = fighter.ahead()
    fighter.m_speed = [speed * x, 0.0, speed * z]
    number = fighter.m_moves.m_number
    brake = DASH_BRAKES.get((number, heavy), 0.065)
    fighter.m_drag = [-brake * part for part in fighter.m_speed]
    slot = (205 if fighter.m_grounded else 505) + heavy
    fighter.play(slot, blend=0.02)
    fighter.m_still = True
    fighter.sword(DRAWN)                        # 0x2EAAD0, 0x2EA860
    if fighter.m_sword is not None:
        fighter.sound(43)
    silent = True
    while True:
        yield
        fighter.turn(AIM_LONG)
        fighter.advance()
        fighter.drift()
        fighter.sword(GLOWS, int(heavy))
        fighter.sword(FADES, 15)
        if heavy:
            fighter.sword(SHEATHED, 44)
        if heavy and number == 26:                  # 0x364E00
            fighter.spin()
        if heavy and number in (9, 11) and not fighter.holds(HEAVY) and (
                19 <= fighter.m_action.frame < 38):
            fighter.play(slot, 1, 0.02)             # 0x2D7CB0: let go
            fighter.advance()
        hits = fighter.hits()                       # 0x312A40
        if heavy and number in (9, 11):
            if silent and fighter.m_action.frame >= 38:
                silent = False
                fighter.sound(43)
                fighter.sound(VOICES[number][5], VOICE)
        elif silent and hits and fighter.m_action.frame >= (
                hits[0].m_first - 2):
            silent = False
            fighter.shout(DASHING)
            fighter.sound(43)
        if is_over(fighter, 6 + heavy):
            fighter.come_to_rest()


def in_the_air(fighter, heavy):
    """0x312C60, 0x312B70: without a change of the flight."""
    fighter.play(800 + heavy, blend=0.02)
    fighter.m_careful = True
    if heavy:
        fighter.sword(DRAWN)                    # 0x2E9660
    if not heavy or fighter.m_sword is None:
        fighter.sound(14)
    else:                                       # 0x361D70
        fighter.sound(0, OWN_FILE)
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if heavy:
            fighter.sword(GLOWS, 2)
            fighter.sword(FADES, 15)
        if fighter.m_grounded:
            fighter.m_speed = [0.0] * 3
            fighter.enter(LAND)
        elif is_over(fighter, 8 + heavy):
            fighter.enter(HOVER if fighter.holds(GUARD) and (
                fighter.m_moves.m_number not in (3, 30)) else FALL)


def move(fighter):
    fighter.advance()
    fighter.turn(AIM)
    fighter.drift()


def finish(fighter, last=None):
    """The rest of a blow, up to a frame or the end of its action."""
    while True:
        yield
        move(fighter)
        if fighter.m_action.m_finished if last is None else (
                fighter.m_action.frame >= last):
            fighter.come_to_rest()


def string(fighter, slot, lists, blows, low=False, still=False, late=False,
           early=False, stiff=False, fixed=False, either=False):
    """One of `fighter_strings.py`, which tells what the names mean."""
    hovers = fighter.m_stance != GROUND
    base = start(fighter, slot)
    base = 100 if low else base
    if still:
        fighter.m_still = fighter.m_forgets = True
    presses = fighter.expect(*lists)
    _what, end, links = blows[0]
    late_from, late_blow = LATE.get(
        (fighter.m_moves.m_number, slot), (ANY, None))
    counted = 0
    while True:
        yield
        fighter.advance()
        if (late or early) and not fixed:
            fighter.turn(AIM)
        if late:
            fighter.drift()
        frame = fighter.m_action.frame
        if frame <= late_from:
            counted = presses[-1].m_count
        follower = next((new for first, last, which, count, new in links if (
            first <= frame < last and presses[which].m_count >= count)), None)
        if isinstance(follower, str):
            if fighter.goes_on_with(STRING_SPECIALS[follower]):
                yield                               # never comes back here
            follower = None
        if follower is not None:
            (add, index, blend), end, links = blows[follower]
            begin = BEGINNINGS.get((fighter.m_moves.m_number, slot, follower))
            if begin:
                begin(fighter)
            fighter.play(base + add, index, blend)
            fighter.advance()
            if follower == late_blow and counted < 2:
                fighter.m_level = 1
                fighter.sound(IN_TIME.get(
                    fighter.m_moves.m_number, SILENCE), VOICE)
        elif not (late or early or fixed):
            fighter.turn(AIM)
        if not late:
            if follower is not None and not (early or stiff or fixed):
                fighter.turn(AIM)
            fighter.drift()
        if follower is not None:
            if slot == 100 and fighter.m_moves.m_number == 10 and (
                    follower == 1):                 # 0x2DB00C: a slide
                x, _y, z = fighter.ahead()
                fighter.m_speed = [x, 0.0, z]
                fighter.m_drag = [-0.1 * x, 0.0, -0.1 * z]
            continue
        if end is None or either:
            over = fighter.m_action.m_finished
        else:
            over = False
        if end is not None:
            over |= frame >= (end[hovers] if isinstance(end, tuple) else end)
        if over:
            fighter.come_to_rest()


def appear_behind(fighter):
    """0x2D7858: through the opponent, by 30, and round."""
    fighter.jump_ahead(30.0)
    fighter.turn_round()


def forget(fighter):
    for presses in fighter.m_presses:
        presses.m_count = 0


# Who presses only just in time strikes harder: up to which frame it counts as
# too early, and for which blow (+0x1814).
LATE = {(5, 100): (11, 2), (27, 100): (11, 2), (28, 100): (12, 6)}
BEGINNINGS = {(10, 100, 1): forget,
              (9, 100, 5): appear_behind, (11, 100, 5): appear_behind,
              (10, 100, 2): lambda fighter: fighter.halt()}


# -- 4 ------------------------------------------------------------------------

def light_of_4(fighter):
    """0x321DA0: the first blow goes 0.4 as far as its motion."""
    base = start(fighter, 100)
    fighter.m_still = True
    presses, = fighter.expect((LIGHT, LIGHT, HEAVY))
    while True:
        yield
        fighter.advance()
        if fighter.m_action.frame >= 6 and presses.m_count:
            break
        fighter.turn(AIM)
        fighter.drift()
        fighter.follow_motion(0.4, fighter.m_angle)
        if fighter.m_action.frame >= 17:
            fighter.come_to_rest()
    fighter.m_still = False
    fighter.play(base + 115, 0, 1 / 30)
    move(fighter)
    for count, first, end, blend in ((2, 10, 26, 0.05), (3, 11, 27, 0.05)):
        while True:
            yield
            fighter.advance()
            if fighter.m_action.frame >= first and presses.m_count >= count:
                break
            fighter.turn(AIM)
            fighter.drift()
            if fighter.m_action.frame >= end:
                fighter.come_to_rest()
        fighter.play(base + 115, count - 1, blend)
        move(fighter)
    yield from finish(fighter, 43)


# -- 12 -----------------------------------------------------------------------

def swing(fighter):
    """How 12 goes on in every frame: turned and moved before it looks."""
    fighter.advance()
    fighter.turn(AIM)
    fighter.drift()
    return fighter.m_action.frame


def light_of_12(fighter):
    """0x2E9C90: the third blow is a leap at the opponent, also upward."""
    base = start(fighter, 100)
    presses, = fighter.expect((LIGHT, HEAVY, HEAVY))
    for index, first, last, count, end in (
            (0, 4, ANY, 1, 16), (1, 9, 20, 2, 25)):
        while True:
            yield
            frame = swing(fighter)
            if first <= frame < last and presses.m_count >= count:
                break
            if frame >= end:
                fighter.come_to_rest()
        fighter.play(base + 116, index, 0.17)
        fighter.advance()
    while True:
        yield
        frame = swing(fighter)
        if frame <= 18:
            early = presses.m_count > 2
        if 18 < frame < 21 and presses.m_count > 2:
            break
        if frame >= 41:
            fighter.come_to_rest()
    fighter.play(base + 116, 2, 0.17)
    fighter.advance()
    fighter.sword(DRAWN)
    fighter.m_level = 0 if early else 2
    if not early:
        fighter.sound(IN_TIME[12], VOICE)
    way = fighter.toward_opponent(math.radians(30))
    fighter.m_speed = [3.25 * part for part in way]
    fighter.m_drag = [-0.1 * 0.30769 * part for part in fighter.m_speed]
    fighter.m_careful = True
    while True:
        yield
        frame = swing(fighter)
        fighter.sword(GLOWS, 5)
        fighter.sword(FADES, 30)
        fighter.sword(SHEATHED, 47)
        if 17 <= frame < 20:
            fighter.m_drag = [1.3 * part for part in fighter.m_drag]
        if 27 <= frame < 41 and way[1]:
            fighter.m_careful = False
        if frame >= 51 or frame >= 44 and not fighter.m_grounded:
            fighter.come_to_rest()


def heavy_of_12(fighter):
    """0x2E8B10: down or up and one goes round the opponent."""
    base = start(fighter, 101)
    hovers = fighter.m_stance == HOVERING
    heavy, down, up = fighter.expect((HEAVY, HEAVY), (HEAVY, DOWN),
                                     (HEAVY, UP), far=(1, 2))
    fighter.sword(DRAWN)

    def shine(glows, fades, away):
        for what, when in ((GLOWS, glows), (FADES, fades), (SHEATHED, away)):
            fighter.sword(what, when)
    while True:
        yield
        frame = swing(fighter)
        if frame == 14 and heavy.m_count:
            break
        shine(7, 15, 44)
        if frame >= 37:
            fighter.come_to_rest()
    fighter.play(base + 115, 0, 0.17)
    fighter.advance()
    fighter.sword(DRAWN)
    fighter.sword(FADES)
    while True:
        yield
        frame = swing(fighter)
        shine(5, 20, 44)
        if 22 <= frame < 35:
            if heavy.m_count > 1:
                fighter.play(base + 115, 6, 0.17)
                fighter.advance()
                break
            if down.m_count > 1 or up.m_count > 1:
                fighter.play(base + 115, 9, 0.17)
                fighter.advance()
                yield from go_round(fighter, down.m_count > 1, hovers)
        if frame >= 43:
            fighter.come_to_rest()
    fighter.sword(FADES)
    while True:
        yield
        frame = swing(fighter)
        shine(5, 20, 47)
        if frame >= 41:
            fighter.come_to_rest()


def go_round(fighter, down, hovers):
    x, y, z = fighter.toward_opponent()
    side = -1 if down else 1

    def turned(x, z, angle):
        c, s = math.cos(angle), math.sin(angle)
        return x * c + z * s, z * c - x * s
    x, z = turned(2.3 * x, 2.3 * z, side * math.pi / 2)
    if not hovers:
        fighter.m_pull = [0.0, 10.0, 0.0]           # each speed is set again
    fighter.face()
    while True:
        yield
        frame = swing(fighter)
        fighter.sword(SHEATHED, 11)
        if frame >= 15:
            break
        x, z = turned(x, z, -side * 0.1780236)
        fighter.m_speed = [x, 0.0, z]
    fighter.halt()
    step = fighter.aside() / 18
    while True:
        yield
        swing(fighter)
        fighter.turn_by(step)
        if fighter.m_action.m_finished:
            fighter.come_to_rest()


# -- 22 -----------------------------------------------------------------------

def heavy_of_22(fighter):
    """0x2EE7B0: the third blow waits as long as heavy is held; also of 29."""
    slot = start(fighter, 101) + (
        117 if fighter.m_moves.m_number == 29 else 116)
    presses, = fighter.expect((HEAVY, HEAVY))
    while True:
        yield
        fighter.advance()
        if 21 <= fighter.m_action.frame < 33 and presses.m_count:
            break
        fighter.turn(AIM)
        fighter.drift()
        if fighter.m_action.m_finished:
            fighter.come_to_rest()
    fighter.play(slot, 0, 0.02)
    move(fighter)
    while True:
        yield
        fighter.advance()
        if 17 <= fighter.m_action.frame < 100 and presses.m_count > 1:
            break
        fighter.turn(AIM)
        fighter.drift()
        if fighter.m_action.frame >= 35:
            fighter.come_to_rest()
    fighter.play(slot, 1, 0.02)
    move(fighter)
    while True:
        yield
        fighter.advance()
        frame = fighter.m_action.frame
        if frame >= 7:
            if fighter.holds(GUARD):                # not at all
                fighter.play(slot, 3, 0.17)
                fighter.advance()
                while True:
                    yield
                    fighter.advance()
                    fighter.drift()
                    if fighter.m_action.frame >= 12:
                        fighter.come_to_rest()
            if not fighter.holds(HEAVY) or frame >= 56:
                break
        fighter.turn(AIM)
        fighter.drift()
        if fighter.m_action.m_finished:
            fighter.come_to_rest()
    level = (frame >= 31) + (frame >= 56)           # 0x4963A8
    fighter.play(slot, 2, 0.02)
    move(fighter)
    fighter.m_level = level
    yield from finish(fighter)


# -- 26 -----------------------------------------------------------------------

def heavy_of_26(fighter):
    """0x35C830: with jump at last up and over the opponent.

    On the way down one may strike, dash or hover at once.
    """
    slot = start(fighter, 101) + 116
    presses, = fighter.expect((HEAVY, JUMP))
    for index, first, end in ((0, 20, None), (1, 24, 43)):
        while True:
            yield
            fighter.advance()
            fighter.turn(AIM)
            frame = fighter.m_action.frame
            if frame >= first and presses.m_count > index:
                break
            fighter.drift()
            if fighter.m_action.m_finished if end is None else frame >= end:
                fighter.come_to_rest()
        fighter.play(slot, index, 0.0)
        fighter.advance()
        fighter.drift()
    yield
    fighter.advance()
    x, _y, z = fighter.ahead()
    fighter.m_speed = [1.2 * x, 1.9, 1.2 * z]
    fighter.m_pull = [0.0, -0.1, 0.0]
    fighter.m_drag = [-0.02 * x, 0.0, -0.02 * z]
    fighter.m_stance = AIR
    fighter.m_careful = fighter.m_still = True
    while fighter.m_action.m_index == 1:
        fighter.drift()
        yield
        fighter.advance()
    while True:
        if fighter.m_speed[1] <= 0:
            fighter.m_free = True
        fighter.drift()
        fighter.m_tumble += OVER_IN[26]             # 0x35CD44
        if fighter.m_free and fighter.m_grounded:
            fighter.m_tumble = 0.0
            fighter.play(736, 3, 0.0)
            fighter.sound(12)
            fighter.advance()
            fighter.come_to_rest()
        yield
        fighter.advance()


# -- Goku ---------------------------------------------------------------------

def goku_light(fighter):
    """0x3194C0: light goes on with light or heavy."""
    base = start(fighter, 100)
    heavy, light = fighter.expect((HEAVY, HEAVY), (LIGHT,))
    while True:
        yield
        fighter.advance()
        if 8 <= fighter.m_action.frame < 15:
            if heavy.m_count:
                yield from goku_light_heavy(fighter, base, heavy)
            if light.m_count:
                yield from goku_light_light(fighter, base)
        fighter.turn(AIM)
        fighter.drift()
        if fighter.m_action.m_finished:
            fighter.come_to_rest()


def goku_light_heavy(fighter, base, heavy):
    """0x319750"""
    fighter.play(base + 115, 0, 0.17)
    move(fighter)
    x, _y, z = fighter.ahead()
    fighter.m_speed, fighter.m_drag = [0.5 * x, 0.0, 0.5 * z], [0.0] * 3
    stepping = True
    while True:
        yield
        if stepping and fighter.m_action.frame >= 5:
            stepping, fighter.m_speed = False, [0.0] * 3
        move(fighter)
        if fighter.m_action.frame >= 11 and not stepping:
            break
    early = heavy.m_count > 1
    while True:
        yield
        fighter.advance()
        if fighter.m_action.frame < 14 and heavy.m_count > 1:
            fighter.play(215, 1, 0.17)              # also when hovering
            move(fighter)
            fighter.m_level = int(not early)        # just in time
            fighter.sound(14 if early else 16, VOICE)
            yield from finish(fighter)
        fighter.turn(AIM)
        fighter.drift()
        if fighter.m_action.frame >= 26:
            fighter.come_to_rest()


def goku_light_light(fighter, base):
    """0x319BF0: heavy, or a direction and heavy."""
    slot = base + 116
    fighter.play(slot, 0, 0.17)
    move(fighter)
    ways = fighter.expect((UP, HEAVY), (AHEAD, HEAVY), (DOWN, HEAVY), (HEAVY,),
                          far=(0, 2, 3))
    while True:
        yield
        fighter.advance()
        pressed = next((index for index, way in enumerate(ways)
                        if way.m_count), None)
        if 10 <= fighter.m_action.frame < 17 and pressed is not None:
            break
        fighter.turn(AIM)
        fighter.drift()
        if fighter.m_action.frame >= 25:
            fighter.come_to_rest()
    way = ways[pressed]
    if pressed == 3:
        fighter.play(slot, 4, 0.17)
        move(fighter)
        yield from finish(fighter, 41)
    if pressed == 1:
        fighter.play(slot, 5, 0.0)
        move(fighter)
        yield from goku_leap(fighter, slot, way)
    fighter.play(slot, 1 if pressed == 0 else 2, 0.17)
    move(fighter)
    while True:
        yield
        move(fighter)
        fighter.face()
        if fighter.m_action.frame >= 18:
            if way.m_count > 1:
                fighter.play(slot, 3, 0.17)
                fighter.advance()
                yield from finish(fighter)
            fighter.come_to_rest()


# Head over heels in a leap, for each frame: once in so many (0x4F9878).
OVER_IN = {1: math.tau / 15, 26: math.tau / 21}


def goku_leap(fighter, slot, way):
    """0x31A1D8: over the opponent, and with heavy down on them."""
    yield
    move(fighter)
    x, _y, z = fighter.ahead()
    fighter.m_speed = [1.2 * x, 1.9, 1.2 * z]
    fighter.m_pull = [0.0, -0.1, 0.0]
    fighter.m_drag = [-0.02 * x, 0.0, -0.02 * z]
    hovered, fighter.m_stance = fighter.m_stance == HOVERING, AIR
    fighter.m_careful = fighter.m_still = True
    while True:
        yield
        fighter.advance()
        if fighter.m_action.m_finished:
            break
        fighter.drift()
    fighter.play(slot, 6, 0.17)
    fighter.advance()
    frames = 0
    while True:
        fighter.drift()
        fighter.m_tumble += OVER_IN[1]              # 0x31A43C
        frames += 1
        if frames > 22:
            if fighter.lands(hovered):
                fighter.m_tumble = 0.0              # 0x1D1800
                yield from finish(fighter)
            if way.m_count > 1:
                break
        yield
        fighter.advance()
    fighter.turn_round()
    fighter.m_tumble = 0.0
    fighter.play(slot, 7, 0.0)
    fighter.advance()
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if fighter.lands(hovered):
            yield from finish(fighter)


OWN = {(1, False): goku_light, (4, False): light_of_4,
       (12, False): light_of_12, (12, True): heavy_of_12,
       (27, True): heavy_of_12, (22, True): heavy_of_22,
       (29, True): heavy_of_22,
       (26, True): heavy_of_26}
