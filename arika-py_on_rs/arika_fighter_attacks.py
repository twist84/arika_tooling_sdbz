"""The blows of the fighters, each a short script with a step for every frame.

What comes before the first `yield` begins a blow; `c_fighter` goes on once a
frame until it is in another state. From the EU-beta ELF; the numbers next to
the scripts are its functions. Blows do not hit yet.
"""
import math

HEAVY, LIGHT, UP, DOWN, BACK, AHEAD = 0x40, 0x100, 1, 2, 4, 8
GROUND, AIR, HOVERING = 0, 1, 2
LAND, HOVER, FALL = 11, 32, 35
AIM, AIM_LONG = math.radians(0.5), math.radians(2)     # turns in a frame


def begin_attack(fighter, before):
    """0x1CD1B0: which blow it is, by the state before, stance and buttons."""
    light = bool(fighter.m_seen[0][0] & ~fighter.m_seen[1][0] & LIGHT)
    heavy = not light
    if before in (18, 19, 20, 21):
        return after_dash(fighter, heavy)
    if fighter.m_stance == AIR:
        return in_the_air(fighter, heavy)
    if 0 < fighter.m_forward <= 10:
        return plain(fighter, 110 + heavy, 4 + heavy)
    own = OWN.get((fighter.m_moves.m_number, heavy))
    return own(fighter) if own else plain(fighter, 100 + heavy, int(heavy))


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
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if is_over(fighter, kind):
            fighter.come_to_rest()


def after_dash(fighter, heavy):
    """0x312820, 0x3126D0: with what is left of the speed of a dash."""
    speed = math.hypot(*fighter.m_speed)
    fighter.halt()
    x, _y, z = fighter.ahead()
    fighter.m_speed = [speed * x, 0.0, speed * z]
    fighter.m_drag = [-0.065 * part for part in fighter.m_speed]
    fighter.play((205 if fighter.m_grounded else 505) + heavy, blend=0.02)
    fighter.m_still = True
    while True:
        yield
        fighter.turn(AIM_LONG)
        fighter.advance()
        fighter.drift()
        if is_over(fighter, 6 + heavy):
            fighter.come_to_rest()


def in_the_air(fighter, heavy):
    """0x312C60, 0x312B70: without a change of the flight."""
    fighter.play(800 + heavy, blend=0.02)
    fighter.m_careful = True
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if fighter.m_grounded:
            fighter.m_speed = [0.0] * 3
            fighter.enter(LAND)
        elif is_over(fighter, 8 + heavy):
            fighter.enter(HOVER if fighter.is_guarding() else FALL)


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
    while True:
        yield
        fighter.advance()
        if fighter.m_action.frame < 14 and heavy.m_count > 1:
            fighter.play(215, 1, 0.17)              # also when hovering
            move(fighter)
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
        fighter.drift()                             # turning over
        frames += 1
        if frames > 22:
            if fighter.lands(hovered):
                yield from finish(fighter)
            if way.m_count > 1:
                break
        yield
        fighter.advance()
    fighter.turn_round()
    fighter.play(slot, 7, 0.0)
    fighter.advance()
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if fighter.lands(hovered):
            yield from finish(fighter)


OWN = {(1, False): goku_light}
