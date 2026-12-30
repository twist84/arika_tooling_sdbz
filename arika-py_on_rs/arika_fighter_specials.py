"""Special moves: a command, and then a script of its own (state 54).

Every fighter has some, asked in the order of their rank each frame, before
all else (0x1CBAA0). A command that is complete still needs a fitting state,
and some moves fill of the super gauge (0x22B0D0). `SCRIPTS` has those that
are there; a move without a script is never begun, and its command does not
stand in the way of others. From the EU-beta ELF, like
`arika_fighter_attacks.py`.
"""
import math

from arika_beams import c_beam, c_beam_kind
from arika_commands import c_command, c_pad
from arika_fighter_homing import aim
from arika_native_sound_data import OWN, VOICE, VOICES
from arika_native_special_data import (
    OWN_SPECIAL_ACTIONS, SPECIAL_ACTIONS, SPECIALS)

STAND, SPECIAL = 0, 54
LIGHT, HEAVY, GUARD = 0x100, 0x40, 0x80
GROUND, AIR, HOVERING = 0, 1, 2
ATTACK, HOMING, BLOCK = 53, (26, 27), 43
# From where one may begin (0x4A0C40).
FROM = {*range(18), *HOMING, 32, 33, 39, 45, 47, 48, 52, 53, 55,
        *range(67, 79)}
LATE, LATE_SUPER = 10, 16               # frames of a blow, a homing attack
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
        self.m_used, self.m_place = None, None      # the command that did it

    def step(self, fighter):
        """0x1CBAA0: the place of the first one that may begin, or None.

        Those behind it do not get to see this frame.
        """
        for place, (kind, commands) in enumerate(self.m_moves):
            for command in commands:
                if command.step(self.m_pad) and self._ready(fighter, kind):
                    self.m_used, self.m_place = command, place
                    return place
        return None

    def reset(self):
        """0x1EBBC0"""
        for _kind, commands in self.m_moves:
            for command in commands:
                command.reset()

    @staticmethod
    def _ready(fighter, kind):
        """0x22B0D0"""
        state, need = fighter.m_state, NEEDS.get(kind)
        if state in (ATTACK, *HOMING) and (fighter.m_locked or (
                fighter.m_since > (LATE_SUPER if kind in SUPERS else LATE))):
            return False
        if kind in SUPERS and fighter.m_super < FOR_SUPERS:
            return False
        if need is not None and not need(fighter):
            return False
        if state == SPECIAL:                        # out of the afterimage
            return fighter.m_open
        if state == BLOCK:
            return not fighter.m_buttons & GUARD
        return state in FROM and (fighter.m_grounded or fighter.m_ki > 0)


def actions(number):
    """The slots of the special moves of a fighter."""
    known = {**SPECIAL_ACTIONS, **OWN_SPECIAL_ACTIONS.get(number, {})}
    return {slot: known[slot] for kind, _rows in SPECIALS.get(number, ())
            for slot in (kind + 237, kind + 537) if slot in known}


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
    script = OWN_SCRIPTS.get((fighter.m_moves.m_number, kind), SCRIPTS[
        kind])(fighter, bool(fighter.m_specials.m_used.m_strength))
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
    fighter.m_glow = 'eff/e01/e01243', 'Ground', 0.0, 0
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


# How it flies: light, heavy (0x4AD490, 0x4AD5B0 for Krillin, 0x4AD640).
BEAMS = {
    3: (c_beam_kind(1.6, 2.0, 2.0, 1.0), c_beam_kind(3.0, 2.0, 2.0, 1.0)),
    33: (c_beam_kind(1.4, 2.0, 2.0, 1.0, math.radians(2)),
         c_beam_kind(3.0, 2.0, 2.0, 1.0, math.radians(2)))}
STRONGER = {                            # the same as a Super Saiyan
    3: (c_beam_kind(1.6, 3.0, 3.0, 1.5, math.radians(2), 8),
        c_beam_kind(3.0, 3.0, 3.0, 1.5, math.radians(2), 8))}
GREAT = (c_beam_kind(3.0, 4.0, 4.0, 2.0, most=10),
         c_beam_kind(3.0, 6.0, 6.0, 3.0, most=10))
# What is around one: the effect, on which bone, how far out, which group.
GATHERS = 'eff/e01/e01240', 'RForearm', 3.5, 1
RIGHT_HAND, AT_FEET = 15, 4             # of `BONES`
LETS_GO = {1: 23, 4: 21}                # 0x47CC00: with which shout


def fire(fighter, kind, pieces, bone, offset=(0.0, 0.0, 0.0), level=1):
    """0x3D0690: a beam, which one steers while the move goes on."""
    move = fighter.m_attack
    beam = c_beam(fighter, kind, pieces, fighter.hits(), bone, offset, level,
                  lambda: fighter.m_attack is move)
    fighter.m_thrown.append((beam, None))
    return beam


def wave(kind):
    """0x1F5DE0, 0x1F6060: gathers strength for as long as it is held."""
    def script(fighter, heavy):
        slot, button = slot_of(fighter, kind), HEAVY if heavy else LIGHT
        data = BEAMS[kind][heavy]
        fighter.face()
        fighter.play(slot, 0, 0.02)
        fighter.gain(3)
        held, phase, pieces, time, wait = True, 0, 2, 0, 0
        high = fighter.m_stance != GROUND
        while True:
            yield
            fighter.advance()
            held = held and fighter.holds(button)
            frame = fighter.m_action.frame
            if phase == 0:
                phase = int(frame >= 2)
                fighter.m_glow = GATHERS if phase else None
            elif phase == 1:
                if fighter.m_action.m_finished:
                    phase, wait = 2, 35
                    fighter.play(slot, 1, 0.3)
                    fighter.advance()
                    fighter.sound(48)
            elif phase == 2:
                if wait > 0:
                    wait -= 1
                    if not wait:
                        fighter.sound(49)
                time += 1
                if time >= data.m_charge:
                    pieces, time = pieces + 1, time - data.m_charge
                if not held or pieces >= data.m_most:
                    phase = 3
                    fighter.sound(LETS_GO[fighter.m_moves.m_number], VOICE)
                    fighter.play(slot, 2)
                    fighter.advance()
            elif phase == 3:
                if frame >= 252:
                    phase, fighter.m_glow = 4, None
                    wait = pieces * data.m_frames
                    level = 1
                    if fighter.m_super_form and kind in STRONGER:
                        pieces, level = pieces + 1, 3
                        data = STRONGER[kind][heavy]
                    fire(fighter, data, pieces, RIGHT_HAND, level=level)
                    fighter.sound(50)
            elif phase == 4:
                wait -= 1
                if wait <= 0:
                    phase = 5
                    last = fighter.m_action.length - (4 if high else 1)
                    fighter.play(slot, 3, 0.02)
            elif frame >= last or fighter.m_action.m_finished:
                fighter.come_to_rest()
    return script


def great_wave(fighter, _heavy):
    """0x21B9D0, 0x21BB10: press on and on for a longer beam."""
    fighter.face()
    slot = 341                                      # also in the air
    fighter.play(slot, 0, 0.02)
    fighter.sound(28, VOICE)
    fighter.keep_safe(11)
    phase, pieces, data = 0, 6, GREAT[0]
    while True:
        yield
        fighter.advance()
        frame = fighter.m_action.frame
        if phase == 0:
            if frame >= 7:
                phase = 1
                fighter.spend(80)
                fighter.stop_time('RHand')
                fighter.sound(48)
        elif phase == 1:
            if frame >= 252:
                phase, level, wait = 2, 1, pieces * 8 - 10
                fighter.sound(23, VOICE)
                fighter.sound(66)
                if fighter.m_super_form:
                    data, level = GREAT[1], 3
                beam = fire(fighter, data, pieces, AT_FEET,
                            (0.0, 10.0, 10.0), level)
                pressed = 0
        elif phase == 2:
            pressed += bool(fighter._pressed(LIGHT | HEAVY))
            wait -= 1
            if wait > 0:
                continue
            if pieces < data.m_most and pressed >= 3 and beam.grow():
                pressed, wait, pieces = pressed - 3, 8, pieces + 1
            else:
                phase = 3
                fighter.play(slot, 2, 0.02)
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()


CRIES_OUT = {1: 17, 2: 23, 5: 22, 12: 31}


def transform(fighter, _heavy):
    """0x221C80, 0x221CA0: a Super Saiyan until the round is over."""
    fighter.face()
    fighter.play(slot_of(fighter, 134), 0, 0.02)
    fighter.keep_safe(15)
    frames = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frames += 1
        if frames == 2:
            fighter.stop_time('Head')
            fighter.spend(80)
            fighter.sound(CRIES_OUT[fighter.m_moves.m_number], VOICE)
        elif frames == 15:
            fighter.m_super_form = True
            fighter.sound(63)
        elif frames > 15 and fighter.m_action.frame >= 50:
            fighter.come_to_rest()


class c_whistle:
    """0x30CFC0, 0x30D020: a sound two frames before each hit."""

    def __init__(self, fighter, number=14):
        self.m_fighter, self.m_number = fighter, number
        self.m_firsts = [hit.m_first - 2 for hit in fighter.hits()]

    def step(self):
        if self.m_firsts and self.m_fighter.m_action.frame >= (
                self.m_firsts[0]):
            self.m_firsts.pop(0)
            self.m_fighter.sound(self.m_number)


def says(fighter, which):
    """One of the shouts of a fighter (0x31BBA0, 0x2D66D0, 0x2DC960)."""
    fighter.sound(VOICES[fighter.m_moves.m_number][which], VOICE)


# Until when the first blow has to hit, and what one shouts when (0x47DD10).
FLURRY = ((58, ((12, 6), (28, 6), (46, 6), (67, 6), (74, 6), (81, 6),
                (98, 8))),
          (60, ((14, 6), (30, 6), (48, 6), (67, 7), (128, 8))))


def flurry(fighter, heavy):
    """0x1F9930, 0x1F9AA0: blows that only go on when one hit."""
    fighter.face()
    fighter.play(slot_of(fighter, 9), 2 * heavy, 0.02)
    fighter.gain(5)
    until, shouts = FLURRY[heavy]
    shouts, whistle, checked = list(shouts), None, False
    while True:
        yield
        fighter.advance()
        fighter.turn(math.radians(0.5))
        fighter.drift()
        frame = fighter.m_action.frame
        whistle = whistle or c_whistle(fighter)
        if not checked and frame >= until:
            if not fighter.m_landed:
                fighter.come_to_rest(STAND)
                continue
            checked = True
        if shouts and frame >= shouts[0][0]:
            says(fighter, shouts.pop(0)[1])
        if fighter.m_action.m_finished:
            fighter.come_to_rest()
        else:
            whistle.step()


def flurry_of_29(fighter, heavy):
    """0x231F80, 0x2320E0"""
    fighter.face()
    fighter.play(slot_of(fighter, 9), 2 * heavy, 0.02)
    fighter.m_still = True
    fighter.gain(5)
    whistle, silent = None, True
    while True:
        yield
        fighter.advance()
        fighter.turn(math.radians(0.5))
        fighter.drift()
        if whistle is None:
            whistle, fighter.m_still = c_whistle(fighter), False
        if silent and fighter.m_action.frame >= (120 if heavy else 90):
            silent = False
            says(fighter, 6)
        if fighter.m_action.m_finished:
            fighter.come_to_rest()
        else:
            whistle.step()


# Where one appears, seen from the opponent, by which command (0x47DF00).
AROUND = ((0.0, 30.0, 15.0), (0.0, -25.0, 15.0), (0.0, 0.0, -15.0),
          (0.0, 0.0, 15.0))


def vanish(fighter, _heavy):
    """0x1FAE50, 0x1FB050: to one of four places around the opponent."""
    number = fighter.m_moves.m_number
    fighter.play(slot_of(fighter, 12), 0, 0.02)
    fighter.m_careful = True
    if number == 9:
        fighter.gain(1)
    _kind, commands = fighter.m_specials.m_moves[fighter.m_specials.m_place]
    way = AROUND[commands.index(fighter.m_specials.m_used)]
    phase = frames = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frames += 1
        if phase == 0 and frames >= 10:
            phase = 1
            fighter.m_flares.append((VANISHES, list(fighter.m_position)))
            says(fighter, 9)
        elif phase == 1 and frames >= 15:
            phase, frames = 2, 0
            x, _y, z = (a - b for a, b in zip(
                fighter.m_last, fighter.m_other.m_last))
            yaw, (_side, up, out) = math.atan2(x, z), way
            fighter.m_position = [a + b for a, b in zip(
                fighter.m_other.m_position, (
                    out * math.sin(yaw), up, out * math.cos(yaw)))]
            fighter.settle()
            fighter.m_flares.append((VANISHES, list(fighter.m_position)))
            fighter.sound(0, OWN)
        elif phase == 2 and frames >= 15:
            fighter.m_careful = False
            fighter.come_to_rest()


def combination(fighter, heavy):
    """0x2006E0, 0x200810: a kick, and if it hits many more."""
    slot, index = slot_of(fighter, 20), 5 if heavy else 0
    fighter.face()
    fighter.play(slot, index, 0.02)
    fighter.m_careful = True
    fighter.gain(9)
    phase, again, whistle = 0, 4 if heavy else 2, None

    def part(which):
        fighter.play(slot, which, 0.02)
        fighter.advance()
    while True:
        yield
        fighter.advance()
        fighter.turn(math.radians(1))
        fighter.drift()
        over = fighter.m_action.m_finished
        whistle = whistle or c_whistle(fighter)
        if phase == 0:
            whistle.step()
            if fighter.m_action.frame >= 38:
                if fighter.m_landed:
                    phase, index = 10, index + 1
                    part(index)
                    along(fighter, 0.0, 0.7125, 0.0)
                    fighter.m_still = True
                    if heavy:
                        fighter.sound(15, VOICE)
                    whistle = c_whistle(fighter)
                else:
                    phase = 1
            if fighter.m_action.m_finished:
                fighter.come_to_rest()
        elif phase == 1:
            if over:
                fighter.come_to_rest()
        elif phase == 10:
            whistle.step()
            if over:
                phase, index = 11, index + 1
                part(index)
                fighter.m_still = True
                whistle = c_whistle(fighter)
        elif phase == 11:
            whistle.step()
            if over:
                again -= 1
                if again > 0:
                    part(index)
                    fighter.m_still = True
                else:
                    phase, index = 30, index + 1
                    fighter.halt()
                    part(index)
                    fighter.sound(13, VOICE)
                whistle = c_whistle(fighter)
        else:
            whistle.step()
            if over:
                fighter.come_to_rest()


def twins_kick(fighter, heavy):
    """0x208DA0, 0x208F60"""
    fighter.face()
    fighter.play(slot_of(fighter, 43), int(heavy), 0.02)
    fighter.gain(5)
    whistle, silent = None, True
    while True:
        yield
        fighter.advance()
        fighter.turn(math.radians(0.5))
        fighter.drift()
        if whistle is None:
            whistle = c_whistle(fighter)
            says(fighter, 9)
        if silent and fighter.m_action.frame >= 41:
            silent = False
            says(fighter, 10)
        if fighter.m_action.m_finished:
            fighter.come_to_rest()
        else:
            whistle.step()


def afterimage(fighter, _heavy):
    """0x203470, 0x203590: nobody pushes one away, and any way out of it."""
    fighter.face()
    fighter.play(slot_of(fighter, 34), 0, 0.02)
    fighter.sound(7)
    fighter.sound(22, VOICE)
    fighter.gain(1)
    fighter.m_specials.reset()
    ready = False

    def leaves():
        """0x203720"""
        return fighter._first(
            fighter._descend, fighter._dash, fighter.homing,
            fighter._jump) if ready else None
    fighter.m_next = leaves
    while True:
        yield
        fighter.m_unpushed = 1
        fighter.advance()
        fighter.drift()
        if not ready and fighter.m_action.frame >= 29:
            ready = fighter.m_open = True
        elif ready and fighter.m_action.m_finished:
            fighter.come_to_rest()


OWN_SCRIPTS = {(29, 9): flurry_of_29}
SCRIPTS = {3: wave(3), 4: rise, 5: rush, 6: trade, 9: flurry, 12: vanish,
           20: combination, 33: wave(33), 34: afterimage, 43: twins_kick,
           104: great_wave, 134: transform}
FOR_SUPERS = 80                         # of the super gauge
SUPERS = {104, 134}
VANISHES = 'eff/e09/e09249'
GLOWS = 'eff/e01/e01243', 'eff/e01/e01240', VANISHES
NEEDS = {6: lambda fighter: fighter.m_health >= 2,
         134: lambda fighter: not fighter.m_super_form}
