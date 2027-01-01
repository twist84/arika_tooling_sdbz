"""Special moves: a command, and then a script of its own (state 54).

Every fighter has some, asked in the order of their rank each frame, before
all else (0x1CBAA0). A command that is complete still needs a fitting state,
and some moves fill of the super gauge (0x22B0D0). `SCRIPTS` has those that
are there; a move without a script is never begun, and its command does not
stand in the way of others. From the EU-beta ELF, like
`fighter_attacks.py`.
"""
import math
import random

import numpy as np

from arika.formats import builds as releases
from arika.fight.beams import c_beam, c_beam_kind
from arika.fight.fighter_homing import aim
from arika.fight.fighter_throws import (
    BOUNCES, CAGED, FLOORED, FLYING, HELD, RIDDEN, SKIPS, SLAMMED, THROWN,
    c_grip)
from arika.fight.limbs import TIP
from arika.fight.native_shot_data import RECORDS
from arika.fight.native_sound_data import OWN, SHOUTS, VOICE, VOICES
from arika.fight.native_special_data import (
    CARD_MOVES, OWN_SPECIAL_ACTIONS, RANKS, SHARED, SPECIAL_ACTIONS, SPECIALS)
from arika.fight.nimbus import mount
from arika.fight.shots import (
    c_barrier, c_beamlet, c_bent, c_big_bang, c_blade, c_bomb, c_breath,
    c_bursts, c_cage, c_called, c_charged, c_circler, c_column, c_comet,
    c_corner, c_cross, c_dashes, c_disc, c_drill, c_eye, c_fire, c_first,
    c_flash_down, c_flash_of_a_fist, c_gale, c_globe, c_grows, c_guided,
    c_gust, c_house, c_howl, c_kiai, c_lance, c_left_behind, c_lengthens,
    c_loaded, c_lob, c_lump, c_mine, c_outburst, c_past, c_print, c_pulses,
    c_ray, c_returns, c_ring, c_rises, c_seeker, c_shell, c_shot, c_shout,
    c_shouted, c_spat, c_spirit, c_spit, c_splits, c_stalks, c_strewn,
    c_under, c_wave, c_wheel, c_whip, c_worn, model)
from arika.fight.skills import ALL_HITS
from arika.fight.speech import ANGRY, RESTS, TEASES
from arika.rules import c_command, c_pad, grown, strength
from arika.fight.sword import DRAWN, FADES, GLOWS as SHINES, SHEATHED

UP, DOWN, BACK, AHEAD = 1, 2, 4, 8
STAND, HIT, SPECIAL = 0, 36, 54
LIGHT, HEAVY, GUARD, JUMP = 0x100, 0x40, 0x80, 0x200
GROUND, AIR, HOVERING = 0, 1, 2
ATTACK, HOMING, BLOCK, GUARDED = 53, (26, 27), 43, 44
# From where one may begin (0x4A0C40).
FROM = {*range(18), *HOMING, 32, 33, 39, 45, 47, 48, 52, 53, 55,
        *range(67, 79)}
LATE, LATE_SUPER = 10, 16               # frames of a blow, a homing attack
REVERSAL = 10                           # what it adds, at the last moment
END = 0.1919862                         # 11 degrees: 0x4F8180


class c_specials:
    """The commands of one fighter, and which of its moves they are."""

    def __init__(self, number, only=None, shared=0, own=0):
        """The last two have a bit for each move that a card taught."""
        self.m_pad = c_pad()
        known = [row for place, row in enumerate(SHARED) if (
            shared >> place & 1)] + [(kind, rank, rows) for (
                kind, rows), rank in zip(
                    SPECIALS.get(number, ()), RANKS.get(number, ()))] + [
                        row for place, row in enumerate(CARD_MOVES.get(
                            number, ())) if own >> place & 1]
        known.sort(key=lambda one: -one[1])         # 0x1EBAE0
        self.m_moves = [
            (kind, [c_command(row) for row in rows])
            for kind, _rank, rows in known if (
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

    def ordered(self, fighter, order):
        """0x1DA544: a move by its number, as the computer has them."""
        kind, which, buttons = order
        for place, (own, commands) in enumerate(self.m_moves):
            if own in (kind, kind + 200) and which < len(commands):
                command = commands[which]
                command.m_strength = strength(buttons)
                command.m_buttons = buttons
                if self._ready(fighter, kind):
                    self.m_used, self.m_place = command, place
                    return place
        return None

    def which(self):
        """0x1CD810: the place of the command among those of the move."""
        return self.m_moves[self.m_place][1].index(self.m_used)

    def reset(self):
        """0x1EBBC0"""
        for _kind, commands in self.m_moves:
            for command in commands:
                command.reset()

    @staticmethod
    def _ready(fighter, kind):
        """0x22B0D0"""
        state, need = fighter.m_state, NEEDS.get(kind)
        if kind == 144:                             # 0x2281F0
            return state == HIT and fighter.m_health > 0 and (
                fighter.m_super >= 240 and not fighter.m_no_way_out)
        if state in (ATTACK, *HOMING) and (fighter.m_locked or (
                fighter.m_since > (
                    LATE_SUPER if kind in SUPERS | ALL_OF_IT else LATE))):
            return False
        skills, cost = fighter.m_skills, cost_of(
            kind, fighter.m_moves.m_number)
        if fighter.m_super < cost:
            return False
        if need is not None and not need(fighter):
            return False
        if state == SPECIAL:                        # out of the afterimage
            return fighter.m_open or skills.m_opens and (   # 0x1CCDF0
                kind in SUPERS | ALL_OF_IT and kind != fighter.m_kind)
        if skills.cancels(state == GUARDED, fighter.m_super, cost):
            return True
        if state == BLOCK:
            return not fighter.m_buttons & GUARD
        return state in FROM and (fighter.m_grounded or fighter.m_ki > 0)


def actions(number):
    """The slots of the special moves of a fighter."""
    known = {**SPECIAL_ACTIONS, **OWN_SPECIAL_ACTIONS.get(number, {})}
    kinds = [row[0] for row in (*SPECIALS.get(number, ()), *SHARED,
                                *CARD_MOVES.get(number, ()))] + [91, 92]
    return {slot: known[slot] for kind in kinds
            for slot in (kind + 237, kind + 537) if slot in known}


def cost_of(kind, number=None):
    """How much of the super gauge a move takes."""
    if kind in ALL_OF_IT or (number, kind) in ALL_OF_IT:
        return 240
    return FOR_SUPERS if kind in SUPERS else 0


def special(fighter, place, escapes=False):
    """0x1E29B0: what all of them do at first."""
    kind, _commands = fighter.m_specials.m_moves[place]
    skills = fighter.m_skills
    if skills.m_opens:                              # 0x1F1080
        skills.m_opens, skills.m_cancelled = False, skills.m_cancelled + 1
    if escapes:                                     # 0x1F12E0
        fighter.spend(FOR_SUPERS)
        fighter.effect(17, 'HipBone')
        fighter.sound(0x4A)
        fighter.keep_safe(ESCAPES_FOR)
    fighter.m_kind = kind
    if fighter.m_grounded:
        fighter.m_stance = GROUND
    elif fighter.m_stance != HOVERING:
        fighter.hover_flash()
        fighter.m_stance = HOVERING
    fighter.m_since = 0
    if fighter.m_glides and fighter.m_moves.m_number == 9:
        fighter.m_pull = [0.0] * 3
        fighter.m_drag = [GLIDES_OUT * part for part in fighter.m_speed]
        fighter.m_glides = False
    else:
        fighter.halt()
    script = OWN_SCRIPTS.get((fighter.m_moves.m_number, kind), SCRIPTS[
        kind])(fighter, bool(fighter.m_specials.m_used.m_strength))
    next(script)
    fighter.rate(1)
    if fighter.m_reversal:
        fighter.rate(1)
        fighter.gain(REVERSAL)
        fighter.m_news.append(('reversal', REVERSAL))
    mount(fighter)                                  # 0x327660
    return script


def along(fighter, pitch, speed, brake):
    """0x300E40, 0x300FD0: that way, slower by so much each frame."""
    flat = math.cos(pitch)
    way = (flat * math.sin(fighter.m_angle), -math.sin(pitch),
           flat * math.cos(fighter.m_angle))
    fighter.m_speed = [speed * part for part in way]
    fighter.m_drag = [-brake * part for part in way]


def wrap(angle):
    return math.remainder(angle, math.tau)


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


def goes_on(fighter):
    """Did one press on? The computer always does."""
    return bool(fighter.m_presses[0].m_count) or (
        fighter.m_computer is not None)


def holds_on(fighter, frames, time):
    """Is light or heavy held? The computer does for some frames."""
    if fighter.m_computer is not None:
        return time < frames
    return bool(fighter.m_seen[0][0] & (LIGHT | HEAVY))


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
        elif phase == 3 and frame >= 47 and (       # 0x1F78BC
                light.m_count or fighter.m_computer and not heavy):
            yield from dive(fighter, slot)
        elif phase == 3 and frame >= 47 and (
                strong.m_count or fighter.m_computer):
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
        elif frame >= (
                37 if releases.current() == releases.BETA else 38):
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
HEAD, MIDDLE, LEFT_ARM, LEFT_HAND, RIGHT_ARM = 7, 5, 11, 12, 14
RIGHT_HAND, AT_FEET, CHEST = 15, 4, 8   # of `BONES`


def shouts(fighter, which=0, other=-1):
    """What everybody shouts in a move of these, or `other` in the rest."""
    words = SHOUTS.get(fighter.m_kind)
    word = other if words is None else words[fighter.m_moves.m_number][which]
    if word >= 0:
        fighter.sound(word, VOICE)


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
                    shouts(fighter, 0, 21)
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
    gohan = fighter.m_moves.m_number == 5           # only by a card
    fighter.sound(20 if gohan else 28, VOICE)
    fighter.keep_safe(11)
    phase, pieces, data = 0, 6, GREAT[0]
    while True:
        yield
        fighter.advance()
        frame = fighter.m_action.frame
        if phase == 0:
            if frame >= 7:
                phase = 1
                fighter.spend(cost_of(104, fighter.m_moves.m_number))
                fighter.stop_time('RHand')
                fighter.sound(48)
        elif phase == 1:
            if frame >= 252:
                phase, level, wait = 2, 1, pieces * 8 - 10
                fighter.sound(21 if gohan else 23, VOICE)
                fighter.sound(66)
                if fighter.m_super_form:
                    data, level = GREAT[1], 3
                beam = fire(fighter, data, pieces, AT_FEET,
                            (0.0, 10.0, 10.0), level)
                pressed = 0
        elif phase == 2:
            pressed += bool(fighter.pressed(LIGHT | HEAVY))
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
    way = AROUND[fighter.m_specials.which()]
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


def shoot(fighter, kind, record, bone, offset=(0.0, 0.0, 0.0), level=1,
          hits=None, **more):
    """0x3D0690: one shot of a record of `native_shot_data.py`."""
    shot = kind(fighter, RECORDS[record], fighter.hits() if hits is None else (
        hits), bone, offset, level, **more)
    fighter.m_thrown.append((shot, None))
    return shot


# Vegeta's volley (0x4F81C8, 0x47DA70): the motion of each shot and when it
# leaves; how much earlier the last motion ends, by stance and strength.
VOLLEY = ((0, 14), (0, 24), (1, 9), (2, 9), (1, 9), (2, 9))
VOLLEY_ENDS = -2, -1, -4, -3


def volley(fighter, heavy):
    """0x1F8950, 0x1F8BF0: each press adds one more, light or heavy."""
    slot, number = slot_of(fighter, 7), fighter.m_moves.m_number
    low = fighter.m_stance == GROUND
    fighter.face()
    fighter.play(slot, 0, 0.02)
    early = VOLLEY_ENDS[(0 if low else 2) + heavy]
    says(fighter, 4)
    fighter.gain(3 if number == 2 else 2)
    pressed, most = [None], 2 if number == 29 else 4 if low else 6
    phase = done = waits = 0
    frames, hits = -1, None
    while True:
        yield
        if len(pressed) < 6:
            for button in (LIGHT, HEAVY):
                if fighter.pressed(button):
                    pressed.append(button == HEAVY)
                    break
        frames += 1
        if phase in (0, 1, 10):
            fighter.advance()
            fighter.drift()
            if frames < VOLLEY[done][1]:
                continue
            level, kind = 2, int(heavy)
            if phase == 0:
                level, hits = 1, fighter.hits()
            if number == 29:
                level, kind = 2 * level + 1, kind + 4
            elif fighter.m_super_form:
                level, kind = 2 * level + 1, kind + 2
            if phase >= 2:
                says(fighter, 5)
            shoot(fighter, c_shot, 0x4ADAC0 + 72 * kind,
                  LEFT_HAND if done % 2 else RIGHT_HAND, level=level,
                  hits=hits, look='e02244', spin=5)
            done += 1
            phase = phase + 1 if done < most else 100
            waits, last = 30, early + fighter.m_action.length
            fighter.sound(31)
            continue
        if phase in (2, 11):
            if len(pressed) > done:
                heavy, phase, frames = pressed[done], 10, 0
                fighter.play(slot, VOLLEY[done][0], 0.17)
                fighter.advance()
                continue
            waits -= 1
            if waits <= 0:
                phase = 100
        fighter.advance()
        fighter.drift()
        if fighter.m_action.frame >= last or fighter.m_action.m_finished:
            fighter.come_to_rest()


# Which way each of five goes, by the command, and which hits (0x47DB00).
FAN = tuple(math.radians(way) for way in (-50, -25, 0, 25, 50))
FAN_HITS = 2, 2, 1, 2, 2


def fan(fighter, heavy):
    """0x1F9250, 0x1F93B0: five shots from one side to the other."""
    kind = fighter.m_kind
    slot, turned = slot_of(fighter, kind), fighter.m_specials.which()
    fighter.face()
    fighter.play(slot, 2 * heavy + 4 * turned, 0.02)
    fighter.gain(4 if kind == 8 else 3)
    fired = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if fired == 5:
            if fighter.m_action.m_finished:
                fighter.come_to_rest()
        elif fighter.m_action.frame >= 20 + 8 * fired:
            if not fired:
                shouts(fighter, 0, 16)
                fighter.makes(ANGRY, 0.0, 0.7, 0.25)
            level, record = FAN_HITS[fired], int(heavy)
            if fighter.m_super_form:
                level, record = 2 * level + 1, record + 2
            way = FAN[fired] * (-1 if turned else 1)
            shoot(fighter, c_shot, 0x4ADC70 + 72 * record, AT_FEET,
                  (0.0, 10.0, 8.0), level, turn=way,
                  look='e02245', spin=5)
            fighter.sound(31)
            fired += 1


def final_flash(fighter, _heavy):
    """0x21B010, 0x21B1E0: a row of shots; pressing on makes them denser."""
    low = fighter.m_grounded
    fighter.face()
    fighter.play(slot_of(fighter, 103), 0, 0.02)
    begin, fires, end, sooner = (7, 11, 96, 1.0) if low else (5, 9, 94, 1.5)
    fighter.keep_safe(fires + 1)
    phase = pressed = fired = 0
    time, waits, steers = 0.0, 70, False
    move = fighter.m_attack
    while True:
        yield
        golden = fighter.m_super_form
        pressed += bool(fighter.pressed(LIGHT | HEAVY))
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0:
            if frame >= begin:
                phase, pressed = 1, 0
                fighter.stop_time('Head')
                fighter.spend(80)
                says(fighter, 9)
        elif phase == 1:
            if frame >= fires:
                phase, fired, steers = 2, 0, True
        elif phase in (2, 3):
            if phase == 2:
                waits -= 1
                if waits <= 0:
                    phase = 3
                    if fighter.m_other.m_state == HIT:
                        says(fighter, 10)
            if pressed:
                time -= sooner
                pressed -= 1
            time -= 1
            if time <= 0:
                time += 8
                shot = shoot(fighter, c_ray, 0x4AD370 + 72 * golden,
                             RIGHT_HAND, level=(3 if golden else 1) + (
                                 fired > 0), look='e02340')
                shot.m_guided = lambda: fighter.m_attack is move
                shot.m_phase = fired
                fired += 1
                fighter.sound(0, OWN)
            if frame >= end:
                phase += 1
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()
        if steers:
            held = fighter.m_seen[0][1]
            if held & 3:
                fighter.m_angle = wrap(fighter.m_angle + math.radians(
                    1.0 if golden else 0.5) * (1 if held & 1 else -1))


def cells_shots(fighter, heavy):
    """0x205DA0, 0x205F30: up to three, or pairs of them when heavy."""
    slot = slot_of(fighter, 39)
    fighter.face()
    fighter.play(slot, 4 if heavy else 0, 0.02)
    fighter.gain(3)
    pressed, fired, leaves, phase, waits = [], 0, 12, 0, 0
    while True:
        yield
        if len(pressed) < 3 and fighter.pressed(HEAVY if heavy else LIGHT):
            pressed.append(True)
        fighter.advance()
        fighter.drift()
        if phase in (0, 10):
            if fighter.m_action.frame < leaves:
                continue
            for way in (30, -30) if heavy else (0,):
                shoot(fighter, c_shot, 0x4AE8D0 + 72 * heavy, LEFT_ARM,
                      (4.0, 0.0, 0.0), look='e22276', spin=5,
                      turn=math.radians(way))
            fighter.sound(37)
            fighter.sound(16, VOICE)
            fired, waits = fired + 1, 20
            phase = phase + 1 if fired < 3 else 100
            continue
        if phase in (1, 11):
            waits -= 1
            if len(pressed) > fired and waits >= 0:
                phase, leaves = 10, 9
                fighter.play(slot, 6 if heavy else 2, 0.17)
                fighter.advance()
                continue
        if fighter.m_action.m_finished:
            fighter.come_to_rest()


class c_mash:
    """0x2D3860: light and heavy as often as one likes, also when it stops."""

    def __init__(self, fighter):
        self.m_presses, = fighter.expect((LIGHT | HEAVY,) * 255)
        self.m_taken = 0

    def takes(self):
        """One of them, if there is any left."""
        if self.m_taken >= self.m_presses.m_count:
            return False
        self.m_taken += 1
        return True


def cells_storm(fighter, _heavy):
    """0x21F8A0, 0x21F9B0: shots for 70 frames; pressing on hurries them."""
    slot = slot_of(fighter, 114)
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.keep_safe(11)
    phase = fired = waits = 0
    mash = c_mash(fighter)
    leaves, time, steers = 12, 0, False
    while True:
        yield
        fighter.advance()
        fighter.drift()
        time += 1
        if steers:
            held = fighter.m_seen[0][1]
            if held & 3:
                fighter.m_angle = wrap(fighter.m_angle + math.radians(2) * (
                    1 if held & 1 else -1))
            if mash.takes():
                fighter.advance()
                fighter.advance()
        frame = fighter.m_action.frame
        if phase == 0:
            if frame >= 5:
                phase, steers, waits = 1, True, 35
                mash = c_mash(fighter)
                fighter.stop_time('Head')
                fighter.spend(80)
                fighter.sound(21, VOICE)
        elif phase in (1, 2):
            phase = 2
            if waits >= 0:
                waits -= 1
                if waits <= 0:
                    fighter.sound(14, VOICE)
            if frame >= leaves:
                phase, turn = 3, math.tau * time / 30
                shoot(fighter, c_shot, 0x4B04B0, LEFT_ARM, (
                    4.0, math.sin(turn), math.cos(turn)), 2 if fired else 1,
                    look='e22276', spin=5)
                fighter.sound(37)
                fired += 1
        elif phase == 3:
            if time < 70:
                phase, leaves = 2, 9
                fighter.play(slot, 1, 0.02)
                fighter.advance()
            else:
                phase, steers = 4, False
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()


def _turns(fighter, degrees):
    """Up and down turn who fires."""
    held = fighter.m_seen[0][1]
    if held & 3:
        fighter.m_angle = wrap(fighter.m_angle + math.radians(degrees) * (
            1 if held & 1 else -1))


# Which of its voices (0x4C1BB0, 0x4C1E40).
MASENKO = {5: (18, 23), 27: (23, 24)}


def masenko(fighter, _heavy):
    """0x21D670, 0x21D790: ten shots, or fifteen as a Super Saiyan."""
    golden, slot = fighter.m_super_form, slot_of(fighter, 107)
    first, second = MASENKO[fighter.m_moves.m_number]
    fighter.face()
    fighter.play(slot, 3 if golden else 0, 0.02)
    most, again, leaves = (15, 2, 12) if golden else (10, 0, 19)
    fighter.sound(first, VOICE)
    fighter.keep_safe(12)
    phase = fired = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0:
            if frame >= 8:
                phase = 5
                fighter.stop_time('Head')
                fighter.spend(80)
        elif phase in (5, 10, 11):
            if phase == 5:
                phase = 10 if golden else 11
                fighter.sound(second, VOICE)
            _turns(fighter, 1.2)
            if again > 0 and fighter.m_action.m_changed:
                again, leaves = again - 1, 75
            if frame < leaves:
                continue
            level = (5 if golden else 2) if fired else 3 if golden else 1
            shoot(fighter, c_lengthens, 0x4B02D0 + 72 * golden,
                  LEFT_HAND if phase == 11 else RIGHT_HAND, level=level,
                  look='e05344')
            fighter.sound(37)
            leaves, fired = leaves + 7, fired + 1
            if phase == 11:
                phase = 10
            else:
                phase = 30 if fired >= most else 11
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()


def returning(fighter, _heavy):
    """0x21E250, 0x21E340: what Chi-Chi throws comes back."""
    fighter.face()
    fighter.play(slot_of(fighter, 109), 0, 0.02)
    fighter.keep_safe(11)
    phase = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0 and frame >= 4:
            phase = 1
            fighter.stop_time('Head')
            fighter.spend(80)
            fighter.sound(39, VOICE)
        elif phase == 1 and frame >= 12:
            phase = 2
            shoot(fighter, c_returns, 0x4B0370, AT_FEET, (0.0, 10.0, 8.0),
                  back=RECORDS[0x4B03B8], look='e10346', spin=(30, 0, 0))
            fighter.sound(40, VOICE)
        elif phase == 2 and fighter.m_action.m_finished:
            fighter.come_to_rest()


def death_ball(fighter, _heavy):
    """0x21C1D0, 0x21C370: grows as long as the button is held."""
    slot, late = slot_of(fighter, 105), fighter.m_moves.m_number == 11
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.keep_safe(10)
    phase, ball = 0, None
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0:
            if frame >= 5:
                phase = 1
                fighter.stop_time('Head')
                fighter.spend(80)
                says(fighter, 15)
        elif phase == 1:
            if frame >= 6:
                phase = 2
                ball = shoot(fighter, c_grows, 0x4B0220, RIGHT_ARM, (
                    4.0, 0.0, 0.0), 2, thrown=RECORDS[0x4B0268],
                    goes_on=late, look='e09342')
                fighter.sound(68)
        elif phase == 2:
            if frame >= 12:
                phase = 10
        elif phase == 10:
            if frame < 126 and fighter.m_seen[0][0] & (LIGHT | HEAVY):
                continue
            phase = 30
            fighter.play(slot, 2, 0.02)
            fighter.advance()
            fighter.face()
            if ball.m_held and ball.m_state in ('flies', 'hits'):
                ball.throw()
            fighter.sound(68)
            says(fighter, 16)
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()


# When it may move again (0x47FF10): low and high, light and heavy.
STEAM = 72, 73, 71, 72
# What flies, and how it lies in the light: a quarter about x, then about y
# (0x4AEC10).
FIST = 'MeshRWeapon', (0.0, 0.0, -1.0), (-0.5, -0.5, -0.5, 0.5)


def hell_flash(fighter, heavy):
    """0x20A430, 0x20A530: his fist flies out of the arm."""
    low = fighter.m_stance == GROUND
    fighter.face()
    fighter.play(slot_of(fighter, 45), int(heavy), 0.02)
    fighter.gain(3)
    fighter.sound(18, VOICE)
    phase, end = 0, STEAM[(0 if low else 2) + heavy]
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0 and frame >= 18:
            phase = 1
            fist = shoot(fighter, c_first, 0x4AEC30 + 72 * heavy, RIGHT_HAND,
                         look='e23282', spin=50)
            fist.m_carries = FIST
            fighter.m_hands_off = {'R'}
            fighter.sound(27, OWN)
        elif phase == 1 and frame >= 46:
            phase = 2
            fighter.m_hands_off = set()
        elif phase == 2 and (
                frame >= end or fighter.m_action.m_finished):
            fighter.come_to_rest()


def burst_ball(fighter, heavy):
    """0x232840, 0x232920: waits in the air, flies and bursts."""
    fighter.face()
    fighter.play(slot_of(fighter, 54), 2 * heavy, 0.02)
    fighter.gain(3)
    phase = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0:
            if frame >= 4:
                phase = 1
                record = 0x4B1AD0 + 144 * heavy
                shoot(fighter, c_bursts, record, RIGHT_ARM, (4.5, 0.0, 0.0),
                      burst=RECORDS[record + 72], look='e29291')
            continue
        if phase == 1 and frame >= 15:
            phase = 2
            fighter.sound(18, VOICE)
        if fighter.m_action.m_finished:
            fighter.come_to_rest()


CUTS_END = -2, -1, -4, -3               # 0x4F81E0, as for the volley


def cutter(fighter, heavy):
    """0x1FB570, 0x1FB800: a disc that turns a corner."""
    low, number = fighter.m_stance == GROUND, fighter.m_moves.m_number
    fighter.face()
    fighter.play(slot_of(fighter, 13), int(heavy), 0.02)
    fighter.gain(3 if number == 9 else 2)
    end, fired = CUTS_END[(0 if low else 2) + heavy], False
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if not fired:
            if frame < 12:
                continue
            fired = True
            shoot(fighter, c_corner, 0x4ADE20 + 72 * heavy, AT_FEET, (
                0.0, 10.0, 8.0), look='e09250', spin=(0, 8, 0))
            fighter.sound(52)
            says(fighter, 10)
            end += fighter.m_action.length
        elif frame >= end or fighter.m_action.m_finished:
            fighter.come_to_rest()


def _raised(fighter):
    """0x1FC7A0: how far an arm is raised to point at the opponent."""
    x, y, z = (b - a for a, b in zip(
        fighter.m_position, fighter.m_other.m_position))
    return max(-math.pi / 4, min(math.pi / 4, math.atan2(
        -y, math.hypot(x, z))))


class c_arm:
    """The left arm of who points at the opponent, and then sinks again."""
    BONE = 'LBicep'

    def __init__(self, fighter):
        self.m_fighter, self.m_angle, self.m_less = fighter, 0.0, 0.0

    def raise_(self):
        self.m_angle = _raised(self.m_fighter)

    def sinks(self, frames):
        self.m_less = self.m_angle / frames

    def step(self, sinking=False):
        if sinking:
            self.m_angle -= self.m_less
        self.m_fighter.m_arm = self.BONE, self.m_angle


# When it ends (0x47E470): low and high, light and heavy.
BREATH_ENDS = 52, 57, 51, 55


def breath(fighter, heavy):
    """0x1FEA90, 0x1FEB90: a burst in front of the hand."""
    low, arm = fighter.m_stance == GROUND, c_arm(fighter)
    fighter.face()
    fighter.play(slot_of(fighter, 16), int(heavy), 0.02)
    fighter.gain(2)
    fighter.sound(17, VOICE)
    phase, end = 0, BREATH_ENDS[(0 if low else 2) + heavy]
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0:
            arm.raise_()
        arm.step(phase == 2)
        if phase == 0:
            if frame >= 14:
                phase = 1
                fighter.sound(58)
                shoot(fighter, c_breath, 0x4AB820 + 72 * heavy, LEFT_HAND,
                      (-1.0, -1.0, 0.0), look='e03253')
        elif phase == 1:
            if frame >= 29:
                phase = 2
                arm.sinks(end - 29)
        elif frame >= end or fighter.m_action.m_finished:
            fighter.come_to_rest()


MINE_LEAVES, MINE_ENDS, MINE_WAITS = (5, 7), (40, 38), 90       # 0x47E620


def mine(fighter, heavy):
    """0x1FF090, 0x1FF180: held back it lasts longer and hits once more."""
    low, slot = fighter.m_stance == GROUND, slot_of(fighter, 17)
    button = HEAVY if heavy else LIGHT
    fighter.face()
    fighter.play(slot, 4 if heavy else 0, 0.02)
    shouts(fighter)
    fighter.gain(3)
    phase = held = 0
    while True:
        yield
        holds = bool(fighter.m_seen[0][0] & button)
        if phase == 1 and holds:
            held += 1
        fighter.advance(1 + held / MINE_WAITS if (
            phase == 1 and holds) else 1.0)
        fighter.drift()
        if phase == 0:
            if not fighter.m_action.m_finished:
                continue
            if holds:
                phase = 1
                fighter.play(slot, 1, 0.02)
                fighter.sound(57)
            else:
                phase = 2
                fighter.play(slot, 5 if heavy else 2, 0.02)
        elif phase == 1:
            if not holds or held >= MINE_WAITS:
                phase = 2
                fighter.play(slot, 5 if heavy else 2, 0.02)
        elif phase == 2:
            if fighter.m_action.frame >= MINE_LEAVES[heavy]:
                phase = 3
                shouts(fighter, 1)
                fighter.sound(58)
                shoot(fighter, c_mine, 0x4ABC30 + 72 * (
                    2 * heavy + (held >= MINE_WAITS)), MIDDLE,
                    heavy=heavy, held=held, look='e03254')
        elif fighter.m_action.frame > MINE_ENDS[not low]:
            fighter.come_to_rest()


def quick_mine(fighter, heavy):
    """0x235D90, 0x235EF0: that of King Piccolo, who does not hold it back."""
    slot, phase = slot_of(fighter, 92), 0
    fighter.face()
    fighter.play(slot, 3 * heavy, 0.02)
    fighter.gain(7)
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if phase == 0:
            if fighter.m_action.m_finished:
                phase = 1
                fighter.play(slot, 4 if heavy else 1, 0.02)
        elif phase == 1:
            if fighter.m_action.frame >= 5:
                phase = 2
                fighter.sound(13, VOICE)
                fighter.sound(58)
                shoot(fighter, c_mine, 0x4ABD50 + 72 * heavy, MIDDLE,
                      heavy=heavy, held=0, look='e03254')
        elif fighter.m_action.frame > 47:
            fighter.come_to_rest()


DRILL_WAITS, DRILL_LARGER = 160, 70
DRILL_SINKS, DRILL_ENDS = (75, 72), (90, 89)


def drill(fighter, heavy):
    """0x21C930, 0x21CA30: the longer it is held, the larger the beam."""
    low, slot = fighter.m_stance == GROUND, slot_of(fighter, 106)
    button, arm = HEAVY if heavy else LIGHT, c_arm(fighter)
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.keep_safe(11)
    phase = held = 0
    while True:
        yield
        holds = bool(fighter.m_seen[0][0] & button)
        speed = 1.0
        if 1 <= phase <= 4 and holds:
            held += 1
            speed = 2.8 if held >= 140 else 1.5 if held >= 70 else 0.5
        fighter.advance(speed)
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0:
            if fighter.m_action.m_finished:
                phase = 1
                fighter.play(slot, 1, 0.02)
                fighter.stop_time('Head')
                fighter.spend(80)
                fighter.sound(22, VOICE)
            continue
        if phase == 1:
            phase = 2
            fighter.sound(68)
        if phase == 2 and held >= DRILL_WAITS - 20:
            phase = 4
            fighter.sound(46)
            fighter.m_tint.begin(4, CHARGED_UP, 5.0, 40.0, 10.0)
        if phase in (2, 4):
            if holds and held < DRILL_WAITS:
                continue
            if held < DRILL_WAITS:
                fighter.m_tint.end(4)
            phase, frame = 5, 0
            fighter.play(slot, 2, 0.02)
            fighter.sound(23, VOICE)
            arm.raise_()
            x, _y, z = (b - a for a, b in zip(
                fighter.m_position, fighter.m_other.m_position))
            way = math.atan2(x, z)
            off = wrap(fighter.m_angle - way)
            if abs(off) > math.pi / 3:
                way = wrap(way + math.copysign(math.pi / 3, off))
            fighter.m_angle = way
        if phase == 5 and frame >= 3:
            phase = 6
            kind = 2 if held >= DRILL_WAITS else held >= DRILL_LARGER
            shoot(fighter, c_drill, 0x4AD7B0 + 72 * kind, LEFT_HAND,
                  level=kind + 1, look='e03343')
            fighter.sound(32, OWN)
            arm.sinks(DRILL_ENDS[not low] - DRILL_SINKS[not low])
        arm.step(phase == 6 and frame >= DRILL_SINKS[not low])
        if phase == 6 and (frame >= DRILL_ENDS[not low]
                           or fighter.m_action.m_finished):
            fighter.come_to_rest()


# When an arm begins to grow, is longest, shrinks, and is back; how long it is
# (0x47E110, 0x485020): light, heavy, and with both buttons.
REACHES = {3: (((35, 40, 53, 59), 4.8), ((43, 48, 61, 67), 8.0),
               ((58, 63, 76, 82), 8.0)),
           30: (((36, 41, 54, 60), 4.0), ((40, 45, 58, 64), 7.2),
                ((58, 63, 76, 82), 8.0))}
# Its voices and own sounds (0x4E5420, 0x4E6A80).
REACHING = {3: (11, 10, 29, 30, 33), 30: (16, 17, 27, 28, 29)}
SHRINKS = 0.75


class c_long_arm(c_arm):
    """An arm that grows and takes the opponent by a foot."""
    BONE = 'RBicep'

    def __init__(self, fighter, heavy):
        super().__init__(fighter)
        self.m_grip, self.m_heavy = c_grip(fighter), heavy
        self.m_slot = slot_of(fighter, 15)
        self.m_long, self.m_got = 1.0, False
        self.raise_()

    def step(self, sinking=False):
        super().step(sinking)
        self.m_fighter.m_stretch = self.m_long

    def take(self, two):
        """0x1FCA10"""
        me = self.m_fighter
        two.enter(HELD)
        two.m_angle = wrap(me.m_angle + math.pi)
        two.follow(me, self.m_slot, 7, 0.17)
        two.advance()
        me.sound(42)
        for hit in me.hits()[:1]:
            me.spark(hit.m_spark, me.reach(me, 'RHand', (0.0, 0.0, 0.0)))
        me.m_clutch, self.m_got = None, True

    def carry(self, keeps=False):
        """0x1FE620: its foot is where the hand is."""
        me, it = self.m_fighter, self.m_grip.m_it
        it.advance()
        self.m_grip.drift(it, False)
        it.m_still = True
        if me.m_reach is not None:
            it.m_position = [a + b - c for a, b, c in zip(
                it.m_position, me.reach(me, 'RHand', (0.0, 0.0, 0.0)),
                me.reach(it, 'LFoot', (0.0, 0.0, 0.0)))]
        if keeps:
            self.m_grip.keep()
        self.m_grip.guard()

    def shrinks(self):
        self.m_long = max(1.0, self.m_long - SHRINKS)
        return self.m_long <= 1.0


def reach_out(fighter, heavy):
    """0x1FC2E0, 0x1FC560: an arm that grows; what it takes is thrown."""
    number = fighter.m_moves.m_number
    word, shout, grows, spits, more = REACHING[number]
    both = LIGHT | HEAVY
    twice = not fighter.m_once and (
        fighter.m_specials.m_used.m_buttons & both == both)
    kind = 2 if twice else int(heavy)
    times, much = REACHES[number][kind]
    fighter.face()
    fighter.halt()
    arm = c_long_arm(fighter, heavy)
    slot, it = arm.m_slot, fighter.m_other
    fighter.play(slot, kind, 0.02)
    if number == 30:
        fighter.gain(6)
    fighter.sound(word, VOICE)
    fighter.m_clutch, fighter.m_reaches = arm.take, FLYING
    phase = time = 0
    while not arm.m_got:                            # 0x1FD230
        yield
        if arm.m_got:
            break
        fighter.advance()
        fighter.drift()
        time += 1
        if phase == 0 and time >= times[0]:
            phase = 1
            fighter.play(slot, 3, 0.02)
            fighter.sound(grows, OWN)
        elif phase in (1, 2, 3):
            arm.m_long = grown(times, much, time)
            if time >= times[phase]:
                phase += 1
                if phase == 4:
                    fighter.play(slot, 4, 0.02)
        elif phase == 4 and fighter.m_action.m_finished:
            fighter.come_to_rest()
        arm.step()
    arm.m_long = grown(times, much, time)
    first = True
    while True:                                     # 0x1FD630: pulls it in
        if not first:
            yield
        first = False
        fighter.advance()
        fighter.drift()
        arm.step()
        arm.carry()
        if arm.shrinks():
            break
    if fighter.holds(BACK):
        yield from _hurls(fighter, it, arm, twice)
    else:
        yield from _swings(fighter, it, arm, twice)


def _hurls(fighter, it, arm, twice):
    """0x1FD9B0: turns round and throws it over the floor."""
    slot, grip, gone, turns = arm.m_slot, arm.m_grip, False, False
    fighter.play(slot, 9, 0.02)
    it.follow(fighter, slot, 12, 0.17)
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        fighter.m_unpushed = it.m_unpushed = 1
        if not gone:
            arm.carry(True)
            if frame >= 7:
                gone, it.m_still = True, False
                it.m_pull, it.m_drag = [0.0, -0.1, 0.0], [0.0] * 3
                grip.m_hits = fighter.motion_hits()
                grip.push(-3.0, 10.0)
                it.enter(HIT, (SKIPS, slot, grip.damage(int(twice))))
        elif not turns:
            turns = frame >= 24
        else:
            fighter.m_angle = wrap(fighter.m_angle - math.pi / (
                fighter.m_action.length - 25))
            if fighter.m_action.m_finished:
                fighter.come_to_rest()


def _swings(fighter, it, arm, twice):
    """0x1FDF40: throws it up, and spits after it."""
    _word, shout, _grows, spits, more = REACHING[fighter.m_moves.m_number]
    slot, grip, phase = arm.m_slot, arm.m_grip, 0
    fighter.play(slot, 5, 0.02)
    it.follow(fighter, slot, 10, 0.17)
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0:
            arm.carry(True)
            if frame >= 36:
                phase, it.m_still = 1, False
                grip.let_go(2.5, 80.0, -0.1)
        elif phase == 1:
            phase = 2
            fighter.play(slot, 11, 0.17)
        elif phase == 2 and frame >= 25:
            phase = 3
            fighter.sound(shout, VOICE)
            fighter.sound(more if twice else spits, OWN)
            fighter.m_once = fighter.m_once or twice
            shoot(fighter, c_spit, 0x4AE120 if twice else 0x4AE030, HEAD,
                  level=2 if twice else 1, look='e03252')
        elif phase == 3 and fighter.m_action.m_finished:
            fighter.come_to_rest()


def disc(fighter, heavy):
    """0x2023D0, 0x202490: held up for longer it cuts deeper."""
    slot = slot_of(fighter, 31)
    fighter.face()
    fighter.play(slot, int(heavy), 0.02)
    fighter.gain(2)
    phase, shot, aimed = 0, None, None
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0:
            if fighter.m_action.m_finished:
                phase, hits = 2, fighter.hits()
                fighter.play(slot, 2 + heavy, 0.02)
                fighter.advance()
                shot = shoot(fighter, c_disc, 0x4AE570, MIDDLE,
                             (0.0, 10.5, -1.5), hits=hits, look='e04268',
                             spin=(0, 8, 0))
                fighter.sound(54)
                shouts(fighter)
        elif phase == 2:
            if frame >= 42:
                shot.charge()
                fighter.sound(46)
                fighter.m_tint.begin(4, CHARGED_UP, 5.0, 50.0, 10.0)
            elif holds_on(fighter, 0, 0):
                continue
            phase = 10
            fighter.play(slot, 4, 0.02)
            fighter.advance()
        elif phase == 10:
            if frame >= 6:
                phase = 11
        elif phase == 11:
            if frame >= 18:
                phase = 20
                record = RECORDS[0x4AE5B8 + 72 * heavy]
                aimed = shot.aims(record.m_cone)
        elif phase == 20:
            off = wrap(aimed[1] - fighter.m_angle)
            fighter.turn_by(max(-math.pi / 6, min(math.pi / 6, off)))
            if frame >= 24:
                phase = 30
                shot.throw(RECORDS[0x4AE5B8 + 72 * heavy], aimed)
                fighter.sound(55)
                shouts(fighter, 1)
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()


def scatter(fighter, heavy):
    """0x202D80, 0x202EB0: up, apart, and down as fire."""
    slot = slot_of(fighter, 32)
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.gain(2)
    side, phase, waits = fighter.m_specials.which(), 0, 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0 and frame >= 14:
            phase = 1
            shot = shoot(
                fighter, c_lob, 0x4AE690 + 72 * heavy, AT_FEET,
                (0.0, 15.0, 5.0), side=side, falls=RECORDS[0x4AE730],
                burns=RECORDS[0x4AC020], look='e04269', spin=20,
                pitch=math.radians(-31.5 if heavy else -40))
            fighter.m_out = [shot]
            fighter.sound(19, VOICE)
            fighter.sound(31, OWN)
        if phase == 0 or phase == 1:
            if fighter.m_action.m_finished:
                phase = 10
                fighter.play(slot, 1 + heavy, 0.0)
        elif phase == 10:
            if frame >= 2:
                phase = 11
                if not burning(fighter):
                    phase, waits = 30, 24
                    fighter.play(101, 0, 2.0)
        elif phase == 11:
            if frame >= 24:
                phase = 20
                fighter.sound(20, VOICE)
        elif phase == 20:
            if fighter.m_action.m_finished:
                fighter.come_to_rest()
        else:
            waits -= 1
            if waits < 0:
                fighter.come_to_rest()


def burning(fighter):
    """0x203330: whether anything of the last one is left."""
    fighter.m_out = [one for one in fighter.m_out if one.busy()]
    return bool(fighter.m_out)


CIRCLERS, CIRCLES_EVERY = 10, 9


def circle_of_discs(fighter, _heavy):
    """0x21E720, 0x21E7F0: ten discs around him, and then all at once."""
    slot = slot_of(fighter, 111)
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.keep_safe(10)
    phase = held = made = gone = 0
    make = leave = 0
    discs, charged = [], False
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame, over = fighter.m_action.frame, fighter.m_action.m_finished
        if phase == 0:
            if over:
                phase, hits = 10, fighter.hits()
                fighter.play(slot, 1, 0.02)
                fighter.advance()
                fighter.sound(16, VOICE)
                fighter.stop_time('RHand')
                fighter.spend(80)
                continue
        elif phase in (10, 11):
            if held >= 70:
                phase = 11
            if fighter.m_seen[0][0] & (LIGHT | HEAVY) and held < 90:
                held += 1
            else:
                phase = 15
                fighter.play(slot, 3, 0.17)
                if held >= 90:
                    charged = True
                    fighter.sound(46)
                    fighter.m_tint.begin(4, CHARGED_UP, 5.0, 125.0, 10.0)
        elif phase == 15:
            if frame >= 6:
                phase = 16
        elif phase == 16:
            if over:
                phase = 20
                fighter.play(slot, 4, 0.02)
                fighter.advance()
        elif phase == 20:
            if gone >= 2:
                phase = 21
                fighter.sound(26, VOICE)
        elif phase == 21:
            if gone >= CIRCLERS:
                phase = 30
                fighter.play(slot, 2, 0.02)
                fighter.advance()
        elif over:
            fighter.come_to_rest()
        if made < CIRCLERS and phase >= 10:
            make -= 1
            if make <= 0:
                make = CIRCLES_EVERY
                discs.append(shoot(
                    fighter, c_circler, 0x4B0420, MIDDLE,
                    (10.0 if made % 2 else -10.0, 9.5, -7.0), hits=hits,
                    index=made,
                    thrown=RECORDS[0x4B0468], look='e04268', spin=(0, 8, 0)))
                if phase == 10:
                    fighter.sound(54)
                made += 1
        if gone < CIRCLERS and phase >= 16:
            leave -= 1
            if leave <= 0:
                leave, gone = CIRCLES_EVERY, gone + 1
                fighter.turn(math.pi)
        for index, one in enumerate(discs):
            if charged and one.m_held and not one.m_more:
                one.charge()
            one.m_leaves = index < gone


def masenko_beam(fighter, heavy):
    """0x1FF8C0, 0x1FFA00: thicker as a Super Saiyan."""
    slot = slot_of(fighter, 18)
    fighter.face()
    fighter.play(slot, 2 if heavy else 0, 0.02)
    fighter.gain(3)
    turns, leaves = math.degrees(0.02908882 if heavy else 0.03739991), False
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if not leaves:
            _turns(fighter, turns)
            if fighter.m_action.m_finished:
                leaves, golden = True, fighter.m_super_form
                hits = fighter.hits()
                fighter.play(slot, 6 if heavy else 4, 0.02)
                shoot(fighter, c_beamlet, 0x4AE180 + 72 * (
                    heavy + 2 * golden), RIGHT_HAND, level=1 + golden,
                    hits=hits, look='e05255', spin=20)
                older = fighter.m_moves.m_number == 27
                fighter.sound(2 if older else 25, OWN)
                fighter.sound(17 if older else 14, VOICE)
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()


# How fast, how long it gets ready, how long it flies, how often it may hit
# (0x481230): light and heavy.
CHARGES = (2.0, 13, 15, 2), (3.0, 15, 17, 2)
CHARGE_STOPS, CHARGE_WAITS = 6, 4


class c_charge:
    """The flight of a charge (0x214590): what each hit does to it."""

    def __init__(self, fighter, slot):
        self.m_fighter, self.m_slot = fighter, slot
        self.m_goes = False
        self.m_left = self.m_still = self.m_waits = 0
        self.m_index, self.m_end, self.m_comet = 0, 0, None

    def hits(self):
        """Once when it meets somebody, and again when it stopped a shot."""
        if not self.m_goes:
            return False
        fighter = self.m_fighter
        self.m_left -= 1
        if self.m_left > 0:
            fighter.play(self.m_slot, self.m_index, 0.02)
        else:
            self.m_goes = False
            fighter.play(self.m_slot, self.m_end, 0.02)
            self.m_comet.m_done = 2
        self.m_still = CHARGE_STOPS
        if fighter.m_caught:
            fighter.gain(3)
            fighter.m_caught = False
            self.m_waits = CHARGE_WAITS
        return True


def charge(fighter, heavy):
    """0x213E70, 0x213F90: head first; light or heavy once more goes on."""
    slot = slot_of(fighter, 71)
    fly = c_charge(fighter, slot)
    fighter.face()
    fighter.play(slot, 0, 0.02)
    speed, ready, lasts, times = CHARGES[heavy]
    fly.m_index, fly.m_end = 1 + heavy, 3 + heavy
    shouts(fighter)
    fighter.gain(6)
    fighter.m_touch, first, phase = fly.hits, True, 0
    left = 0

    def ends():
        fighter.halt()
        fighter.m_tumble = 0.0
        fly.m_comet.m_done = fly.m_comet.m_done or 1
    while True:
        yield
        if phase == 0:
            fighter.advance()
            fighter.turn(math.radians(0.5))
            fighter.drift()
            if fighter.m_action.frame < ready:
                continue
            phase, left = 10, lasts
            fly.m_still = fly.m_waits = 0
            fly.m_left, fly.m_goes = times, True
            pitch, yaw = aim(fighter)
            if first:
                pitch = max(-math.pi / 4, min(math.pi / 4, pitch))
            fighter.m_angle, fighter.m_tumble = yaw, pitch
            along(fighter, pitch, speed, 0.0)
            fighter.m_careful = True
            fighter.play(slot, fly.m_index, 0.02)
            fly.m_comet = shoot(fighter, c_comet, 0x4B0010, MIDDLE,
                                level=0, hits=(), look='e05308')
            fighter.sound(53)
        elif phase == 10:
            fighter.m_unpushed = 1
            if fly.m_still > 0:
                fly.m_still -= 1
            else:
                fighter.advance()
            fighter.turn(math.radians(0.5))
            if fly.m_waits > 0:
                fly.m_waits -= 1
            else:
                fighter.drift()
            if fighter.m_caught and fly.hits():
                continue
            pressed = fighter.pressed(LIGHT | HEAVY) if first else 0
            if pressed:
                phase, first, fly.m_goes = 0, False, False
                fighter.face()
                again = heavy = not pressed & LIGHT
                speed, _ready, lasts, times = CHARGES[again]
                fly.m_index, fly.m_end = 5 + again, 7 + again
                fighter.play(slot, 0, 0.02)
                ends()
                fighter.advance()
                continue
            left -= 1
            if left <= 0:
                phase, fly.m_goes = 30, False
        else:
            if phase == 30:
                phase = 31
                ends()
                fighter.m_careful = False
                fighter.play(slot, 9 + heavy, 0.02)
            fighter.advance()
            fighter.turn(math.radians(0.5))
            fighter.drift()
            if fighter.m_action.m_finished:
                fighter.come_to_rest()


POWERED = 900


def power_up(fighter, heavy):
    """0x21DF30, 0x21E000: light for more power, heavy for more speed."""
    fighter.face()
    fighter.play(slot_of(fighter, 108), 0, 0.02)
    fighter.keep_safe(16)
    phase = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if phase == 0:
            if fighter.m_action.frame >= 6:
                phase = 10
                fighter.stop_time('Head')
                fighter.spend(80)
                fighter.sound(19, VOICE)
        elif phase == 10:
            phase = 30
            fighter.sound(58)
            fighter.m_boosts[heavy] = POWERED
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()


def parry(fighter, _heavy):
    """0x1F9D20: it waits for a blow, and stops it."""
    slot = slot_of(fighter, 10 if fighter.m_kind == 10 else 91)
    elder = fighter.m_kind == 91
    fighter.face()
    fighter.play(slot, 0, 0.02)
    shouts(fighter, 0, 10 if elder else 9)
    if not elder and fighter.m_moves.m_number == 2:
        fighter.gain(1)
    phase = 0
    while True:
        yield
        frame = fighter.m_action.frame
        if phase == 0 and fighter.m_parried:
            phase = 1
            fighter.play(slot, 2, 0.02)
            shouts(fighter, 1, 17)
            fighter.advance()
            fighter.drift()
            continue
        if phase == 1 and frame >= 5:
            phase = 2
            fighter.sound(22)
        fighter.advance()
        fighter.drift()
        if fighter.m_action.m_finished if phase == 0 else (
                phase == 2 and fighter.m_action.frame >= 41):
            fighter.come_to_rest()


RIDE_SPEED, RIDE_TURNS = 1.1, math.radians(4)
RIDE_KI = {True: 1 / 3, False: 1 / 6}               # on the ground or not
# To which side of the opponent it goes, by up, down, back and ahead.
RIDE_WAYS = {UP: 90, DOWN: 270, BACK: 180, UP | BACK: 135, DOWN | BACK: 225,
             AHEAD: 0, UP | AHEAD: 45, DOWN | AHEAD: 315}


def ride(fighter, _heavy):
    """0x1FA0D0, 0x1FA370: glides around for as long as the ki lasts."""
    slot, low = slot_of(fighter, 11), fighter.m_stance == GROUND
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.m_specials.reset()
    says(fighter, 8)
    fighter.pay(20.0)
    fighter.gain(3)
    phase = frames = 0
    way, waits, hums, hits = fighter.m_angle, 20, 15, ()
    computer, pause = fighter.m_computer is not None, 0
    curve = random.choice((UP, DOWN))               # 0x1FA2B8

    def goes():
        fighter.m_speed = [RIDE_SPEED * math.sin(way), 0.0,
                           RIDE_SPEED * math.cos(way)]
    while True:
        yield
        if phase == 1:
            if low:
                hums -= 1
                if hums <= 0:
                    hums = 15
                    fighter.sound(2, OWN)
            fighter.pay(RIDE_KI[low])
            fighter.m_ki = float(np.float32(fighter.m_ki))
            if fighter.m_ki <= 0:
                phase = 2
                fighter.halt()
                fighter.play(slot, 4, 0.02)
                fighter.advance()
                fighter.drift()
                fighter.m_glides = fighter.m_open = False
                continue
            held = curve if computer else fighter.m_seen[0][1]
            if held & 15 in RIDE_WAYS and not held & GUARD:
                goal = wrap(aim(fighter)[1] + math.radians(
                    RIDE_WAYS[held & 15]))
                off = math.fmod(goal - way, math.tau)   # so it may overshoot
                way = goal if abs(off) <= RIDE_TURNS else (
                    way + RIDE_TURNS * (
                        1 if off % math.tau < math.pi else -1))
                goes()
        fighter.advance()
        fighter.drift()
        if phase == 0:
            frames += 1
            if frames >= 8:
                phase = 1
                fighter.m_glides = fighter.m_open = True
                hits = fighter.hits()
                goes()
        elif phase == 1:
            fighter.m_angle = wrap(way)
            waits -= 1
            pressed = 0 if computer else fighter.pressed(LIGHT | HEAVY)
            if computer and waits <= 0:             # 0x1FA70C
                pause -= 1
                if pause <= 0:
                    pressed, pause = LIGHT, int(30 * random.random())
            if waits <= 0 and pressed:
                waits = 25
                shoot(fighter, c_seeker, 0x4ADD90 + 72 * (
                    not pressed & LIGHT), HEAD, (1.3, -1.7, 0.0), hits=hits,
                    turn=aim(fighter)[1] - way, look='e09248')
                fighter.sound(37)
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()


# When each of the five leaves the ground, and how far ahead (0x4F81B0,
# 0x47E0C8); how much earlier the motion ends, by stance and strength.
RISING = (22, 14.0), (26, 10.0), (30, 6.0), (34, 12.0), (38, 8.0)
RISING_ENDS = -2, -1, -4, -3


def rising(fighter, heavy):
    """0x1FBC00, 0x1FBDF0: five from below that wait, and go."""
    low = fighter.m_stance == GROUND
    fighter.face()
    fighter.play(slot_of(fighter, 14), 3 * heavy, 0.02)
    fighter.gain(2)
    done, fighter.m_out = 0, []
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if done < len(RISING) and frame >= RISING[done][0]:
            fighter.m_out.append(shoot(
                fighter, c_rises, 0x4ADED0 + 72 * heavy, AT_FEET,
                (0.0, 0.0, RISING[done][1]), index=done, late=heavy,
                look='e09251'))
            taught = fighter.m_moves.m_number == 22     # 0x1FBAF0
            if not done and taught:
                fighter.sound(13, VOICE)
            elif not done:
                says(fighter, 11)
            fighter.sound(25 if taught else 3, OWN)
            done += 1
        elif done == len(RISING) and (
                frame >= fighter.m_action.length + RISING_ENDS[
                    heavy + 2 * (not low)] or fighter.m_action.m_finished):
            fighter.come_to_rest()


STALKERS = 12, 20, 28                               # 0x4F8308


def stalkers(fighter, heavy):
    """0x211430, 0x211670: they turn when they are under the opponent."""
    one = fighter.m_kind == 93
    fighter.face()
    fighter.play(slot_of(fighter, fighter.m_kind), 2 * heavy, 0.02)
    fighter.gain(2 if one else 3)
    done = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if done < (1 if one else 3):
            if fighter.m_action.frame >= STALKERS[done]:
                if one:
                    fighter.sound(22, VOICE)
                elif not done:
                    shouts(fighter)
                shoot(fighter, c_under, 0x4AF140 + 72 * heavy, RIGHT_HAND,
                      (0.0, 0.0, -2.0), waits=14 if one else 10,
                      look='e09304', spin=20)
                fighter.sound(52)
                done += 1
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()


def bomb(fighter, heavy):
    """0x22BAB0, 0x22BC80: throws one, and the next time it goes off."""
    slot = slot_of(fighter, 35)
    fighter.halt()
    if burning(fighter):
        fighter.play(slot, 6, 0.02)
        shouts(fighter, 1)
        told = False
        while True:
            yield
            fighter.advance()
            fighter.drift()
            if not told and fighter.m_action.frame >= 6:
                told = True
                for one in fighter.m_out:
                    one.m_told = True
                fighter.sound(62)
            elif told and fighter.m_action.m_finished:
                fighter.come_to_rest()
    fighter.face()
    fighter.play(slot, 3 * heavy, 0.02)
    shouts(fighter)
    fighter.gain(3)
    thrown = False
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if not thrown:
            if fighter.m_action.frame >= 14:
                thrown, record = True, 0x4B1270 + 144 * heavy
                fighter.m_out = [shoot(
                    fighter, c_bomb, record, RIGHT_HAND, (0.5, 1.0, 0.0),
                    burst=RECORDS[record + 72], look='e11272',
                    spin=(0, 4, 0),
                    pitch=math.radians(-50 if heavy else -70))]
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()


GLIDES_OUT = -0.02857143                            # 0xBCEA0EA1


def cuts(fighter, heavy):
    """0x2042A0, 0x204460: three cuts, and with heavy two more."""
    slot, own = slot_of(fighter, 37), fighter.m_moves.m_number == 12
    fighter.face()
    other = fighter.m_sword.m_other                 # 0x38AB60
    fighter.play(slot, int(other), 0.02)
    fighter.sword(DRAWN)
    fighter.sword(SHINES)
    fighter.gain(5)
    fighter.sound(25 if own else 18, VOICE)
    phase, whooshes, shouts = 0, [8, 18, 29], own

    def whoosh():
        if whooshes and fighter.m_action.frame >= whooshes[0]:
            whooshes.pop(0)
            fighter.sound(*(1, OWN) if own else (22,))
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if phase == 0:
            fighter.sword(SHINES, 6)
            whoosh()
            if fighter.m_action.m_finished:
                phase, whooshes = 1, [8, 28]
                fighter.play(slot, 4 + 2 * other if heavy else 3, 0.02)
                fighter.advance()
            continue
        fighter.sword(FADES, 30 if heavy else 6)
        if heavy:
            if shouts and fighter.m_action.frame >= 28:
                shouts = False
                fighter.sound(19, VOICE)
            whoosh()
        fighter.sword(SHEATHED, 57 if heavy else 23)
        if fighter.m_action.m_finished:
            fighter.come_to_rest()


def waves(fighter, heavy):
    """0x2038A0, 0x203B00: a wave out of the sword; two with both buttons."""
    slot, golden = slot_of(fighter, 36), fighter.m_super_form
    both = fighter.m_seen[0][0] & (LIGHT | HEAVY) == LIGHT | HEAVY
    fighter.face()
    fighter.play(slot, 6 if both else 3 if heavy else 0, 0.05)
    fighter.sword(DRAWN)
    fighter.gain(3)
    phase, whistled = 0, False

    def leaves(way):
        shoot(fighter, c_wave, 0x4AE7B0 + 72 * (heavy + 2 * golden), HEAD,
              (1.3, 1.7 if way & 1 else -1.7, 0.0), 1 + golden, way=way,
              look='e12273')
        fighter.sound(31)
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0:
            if both:
                phase = 1
                continue
            phase = int(frame >= 4)
            first, second = (HEAVY, LIGHT) if heavy else (LIGHT, HEAVY)
            if fighter.m_seen[0][0] & first and fighter.pressed(second):
                both = True
                fighter.play(slot, 6, 0.02)
                phase += 1
        elif phase == 1:
            fighter.sword(SHINES, 3)
            if both:
                fighter.sword(FADES, 22)
            if not whistled and frame >= (22 if both else 11):
                whistled = True
                fighter.sound(1, OWN)
            if frame >= (25 if both else 13):
                for way in (2, 3) if both else (int(heavy),):
                    leaves(way)
                fighter.sound(24, VOICE)
                phase = 3 if both else 2
        elif phase == 2:
            fighter.sword(FADES, 15)
            fighter.sword(SHEATHED, 47)
            if frame >= 50:
                fighter.come_to_rest()
        else:
            fighter.sword(SHEATHED, 52)
            if fighter.m_action.m_finished:
                fighter.come_to_rest()


# How long it lasts, how far it gets, and how often it hits.
THROUGH = (10, 32.0, 2), (14, 45.0, 4)


def through(fighter, heavy):
    """0x216DA0, 0x216F50: a dash that goes through the opponent."""
    slot = slot_of(fighter, 82)
    fighter.face()
    fighter.play(slot, 0, 0.02)
    shouts(fighter)
    fighter.gain(5)
    phase, waits, seen, speed = 0, False, None, None
    time, far, times = THROUGH[heavy]

    def ends():
        fighter.halt()
        fighter.play(slot, 2, 0.02)
        fighter.m_careful, seen.m_done = False, True
        return 10
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if phase == 0:
            if fighter.m_action.m_finished:
                phase, fighter.m_careful = 1, True
                fighter.play(slot, 1, 0.02)
                speed = [part * far / time for part in (
                    fighter.toward_opponent(0.2094395))]
                fighter.m_speed = list(speed)
        elif phase == 1:
            phase = 2
            fighter.sound(53)
            seen = shoot(fighter, c_dashes, 0x4B0190, HEAD,
                         (1.3, -1.7, 0.0), look='e12319')
        elif phase < 10:
            if phase == 3:
                if waits and fighter.m_action.frame > 6:
                    fighter.m_speed, waits = list(speed), False
                if fighter.m_action.m_finished:
                    phase = 2
                    fighter.play(slot, 1, 0.02)
                    fighter.m_caught = fighter.m_landed = False
            if time <= 0:
                phase = ends()
            elif fighter.m_caught or fighter.m_landed:
                times -= 1
                if times <= 0:
                    phase = ends()
                else:
                    phase = 3
                    fighter.play(slot, 3, 0.02)
                    if fighter.m_caught:
                        fighter.halt()
                        waits = True
                    fighter.m_caught = fighter.m_landed = False
            if not waits:
                time -= 1
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()


FIVE_CUTS = 2, 13, 22, 29, 40


def cross_cut(fighter, heavy):
    """0x21F060, 0x21F1A0: five cuts, and when one hit a great one."""
    slot, golden = slot_of(fighter, 112), fighter.m_super_form
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.sword(DRAWN)
    fighter.sword(FADES)
    fighter.keep_safe(12)
    phase, whooshes, hit = 0, [10], False
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame, over = fighter.m_action.frame, fighter.m_action.m_finished
        if phase == 0:
            if frame >= 4:
                phase = 1
                fighter.stop_time('Head')
                fighter.spend(80)
                fighter.sound(28, VOICE)
        elif phase in (1, 2):
            if phase == 1:
                fighter.sword(SHINES, 8)
            else:
                hit = hit or fighter.m_landed
            if whooshes and frame >= whooshes[0]:
                whooshes.pop(0)
                fighter.sound(1, OWN)
            if over and phase == 1:
                phase, whooshes = 2, list(FIVE_CUTS)
                fighter.play(slot, 3, 0.02)
                fighter.advance()
                fighter.sound(25, VOICE)
            elif over:
                fighter.sword(FADES)
                phase = 3 if hit else 5
                fighter.play(slot, 7 if hit else 6, 0.02)
                fighter.advance()
        elif phase == 3:
            if frame >= 21:
                phase = 4
                fighter.sound(58)
                fighter.sound(19, VOICE)
                shoot(fighter, c_cross, 0x4AC510 + 72 * (heavy + 2 * golden),
                      HEAD, (1.3, -1.7, 0.0), 1 + golden, look='e12349')
        else:
            fighter.sword(SHEATHED, 61 if phase == 4 else 19)
            if over:
                fighter.come_to_rest()


# When it shoots; from when it brakes, and when it ends (0x47F890).
ASIDE_SHOTS, ASIDE_ENDS = (14, 22, 30, 38, 999), ((26, 73), (42, 74))


def aside(fighter, heavy):
    """0x206760, 0x2068F0: around where the opponent was, and shoots."""
    slot, which = slot_of(fighter, 40), fighter.m_specials.which()
    brakes, ends = ASIDE_ENDS[heavy]
    side = -1 if which else 1
    fighter.face()
    x, y, z = fighter.m_other.m_position
    goal = x, y - fighter.m_other.m_moves.m_height + 10, z
    fighter.play(slot, 3 * which, 0.02)
    fighter.gain(3)
    phase = done = 0
    while True:
        yield
        fighter.advance()
        frame = fighter.m_action.frame
        if phase == 0:
            fighter.drift()
            if frame >= 10:
                phase = 1
                shouts(fighter)
            continue
        if phase == 1:
            fighter.turn_by(math.radians(-3 * side))
            way = fighter.m_angle + side * math.pi / 2
            fighter.m_speed = [3 * math.sin(way), 0.0, 3 * math.cos(way)]
            fighter.drift()
            if frame >= ASIDE_SHOTS[done]:
                done += 1
                shoot(fighter, c_past, 0x4AE960 + 72 * heavy,
                      14 if which else 11, (3.0, 0.0, 0.0), goal=goal,
                      look='e22276', spin=5)
                fighter.sound(37)
                continue
            if frame < brakes:
                continue
            phase = 2
            fighter.m_drag = [-0.1 * part for part in fighter.m_speed]
            fighter.play(slot, 3 * which + 2, 0.02)
            continue
        fighter.drift()
        if fighter.m_action.frame >= ends:
            fighter.come_to_rest()


class c_tail:
    """The tail of Cell, and whom it holds (0x207020, 0x208460)."""
    FAR, RAISED, KEEPS, DRAINS = 11.0, math.radians(40), 80, 40
    THROWN, GUARDS = (1.0, 45.0, -0.11), 44

    def __init__(self, fighter, heavy):
        self.m_fighter, self.m_it = fighter, fighter.m_other
        self.m_slot, self.m_grip = slot_of(fighter, 41), None
        self.m_long, self.m_bent, self.m_left = 1.0, 0.0, 0.0
        self.m_missed = self.m_got = False
        self.m_raised = max(-self.RAISED, min(self.RAISED, self._up()))
        self.m_back = 0

    def _up(self):
        """0x208150: how far up or down the opponent's chest is."""
        me, it = self.m_fighter, self.m_it
        x, y, z = (b - a for a, b in zip(me.m_position, it.m_position))
        size, wide = me.m_moves.m_size, it.m_moves.m_size
        return math.atan2(y + 13 * wide - 7 * size, max(
            1e-3, math.hypot(x, z) + size))

    def show(self):
        self.m_left = max(0.0, self.m_left - 1 / 30)
        self.m_fighter.m_tail = (
            self.m_long, self.m_bent, self.m_raised, self.m_left)

    def pulls_in(self):
        """0x207F20"""
        self.m_back = min(30, self.m_back + 1) if (
            self.m_fighter.m_action.frame >= 12) else 0
        self.m_bent = -20 * math.sin(math.tau * self.m_back / 30)
        self.m_long = max(1.0, self.m_long - 1 / 3)

    def touch(self):
        me, it = self.m_fighter, self.m_it
        if self.m_missed or self.m_got:
            return
        if not it.m_health or me.m_met or it.m_state == self.GUARDS:
            self.m_missed = True
            return
        self.m_grip, self.m_got = c_grip(me), True
        me.face()
        me.play(self.m_slot, 2, 0.02)
        me.advance()
        it.face()
        it.enter(HELD)
        it.follow(me, self.m_slot, 5, 0.02)
        it.advance()
        self.carry()
        self.m_raised = self._up()
        me.keep_safe()
        it.keep_safe()
        me.sound(18, VOICE)

    def carry(self):
        """0x208050: a little in front of the tip."""
        me, it = self.m_fighter, self.m_it
        tip, ahead = me.reach(me, TIP, (0.0, 0.0, 0.0)), me.ahead()
        it.m_position = [tip[0] + 2 * ahead[0], it.m_position[1],
                         tip[2] + 2 * ahead[2]]
        self.m_grip.keep()

    def lets_go(self):
        """0x207C50"""
        me, it, grip = self.m_fighter, self.m_it, self.m_grip
        me.play(self.m_slot, 3, 0.17)
        me.advance()
        self.m_back = 0
        grip.release()
        grip.let_go(*self.THROWN)
        it.keep_safe(240)
        it.play(458, 0, 0.17)
        it.advance()


def drain(fighter, heavy):
    """0x207020, 0x207210, 0x2076B0: a tail that takes hold, and drinks.

    Light takes ki, heavy the super gauge, and both would take a command.
    """
    pressed = fighter.m_specials.m_used.m_buttons & (LIGHT | HEAVY)
    kind = 3 if pressed == LIGHT | HEAVY else 1 if pressed == HEAVY else 2
    fighter.face()
    tail, slot = c_tail(fighter, heavy), slot_of(fighter, 41)
    fighter.play(slot, int(heavy), 0.02)
    fighter.gain(5)
    fighter.m_touch = tail.touch
    phase = time = 0
    while not tail.m_got:
        yield
        if tail.m_got:
            break
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0 and frame >= 12:
            phase = 1
            fighter.sound(13, VOICE)
        if phase in (0, 1):
            tail.m_bent = max(-30.0, tail.m_bent - 1.875)
            tail.m_long = min(3.0, tail.m_long + 0.125)
            time += 1
            if time >= 16:
                time, phase, tail.m_left = 0, phase + 1, 1.0
                fighter.sound(24, OWN)
        elif phase == 2:
            tail.m_bent = min(0.0, tail.m_bent + 15.0)
            tail.m_long = min(tail.FAR, tail.m_long + 8 / 9)
            if tail.m_missed:
                phase = 10
                fighter.play(slot, 3, 0.17)
                fighter.advance()
            else:
                time += 1
                if time >= 9:
                    time, phase = 0, 3
        elif phase == 3:
            time += 1
            if time >= 15:
                phase = 10
                fighter.play(slot, 3, 0.17)
                fighter.advance()
        else:
            tail.pulls_in()
            if frame >= 42:
                fighter.come_to_rest()
        tail.show()
    yield from _drinks(fighter, tail, kind)


def _drinks(fighter, tail, kind):
    """0x2076B0"""
    it, grip, slot = tail.m_it, tail.m_grip, tail.m_slot
    phase, drunk, shows, waits, moves = 0, 0, 0, 0, 1
    tail.m_bent = 0.0
    while True:
        grip.move()
        if phase == 0:
            if grip.its_over():
                phase = 1
                it.follow(fighter, slot, 6, 0.02)
        elif phase == 1:
            moves -= 1
            more = True
            if kind == 2:
                more = it.m_ki > 0 and drunk < tail.KEEPS
                if more:
                    it.pay(1.0, 45)
                    fighter.m_ki = min(fighter.m_most_ki, fighter.m_ki + 1)
                    drunk += 1
            elif kind == 1:
                waits -= 1
                if waits <= 0:
                    waits = 2
                    more = it.m_super > 0 and drunk < tail.DRAINS
                    if more:
                        it.spend(1)
                        fighter.gain(1)
                        drunk += 1
            else:
                drunk += 1
                more = drunk < tail.KEEPS
            if more:
                shows -= 1
                if shows <= 0:
                    shows += 60
                    fighter.m_flares.append(('eff/e22/e22278', list(
                        fighter.reach(fighter, 'WeaponNull', (
                            0.0, 0.0, 0.0))), kind))
            else:
                phase = 2
                tail.lets_go()
        elif fighter.m_action.frame >= 42:
            fighter.come_to_rest()
            yield
        if moves <= 0:
            moves, tail.m_left = moves + 30, 1.0
            fighter.sound(26, OWN)
        if phase == 2:
            tail.pulls_in()
        else:
            tail.carry()
            tail.m_raised = tail._up()
        tail.show()
        yield


# How much earlier a shot of the androids ends: by stance, strength, who.
PHOTON_ENDS = (-2, -1, -3, -2), (-4, -3, -5, -4)


def photon(fighter, heavy):
    """0x208810, 0x208A50: one straight shot."""
    low, second = fighter.m_stance == GROUND, fighter.m_moves.m_number == 25
    fighter.face()
    fighter.play(slot_of(fighter, 42), int(heavy), 0.02)
    fighter.gain(2)
    fired, until = False, PHOTON_ENDS[second][heavy + 2 * (not low)]
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if not fired:
            if fighter.m_action.frame < 15:
                continue
            fired = True
            shoot(fighter, c_pulses, 0x4AEB70 + 72 * heavy, LEFT_ARM,
                  (2.0, 0.0, 0.0), look='e25352')
            fighter.sound(37)
            says(fighter, 8)
            until += fighter.m_action.length
        if fighter.m_action.frame >= until or fighter.m_action.m_finished:
            fighter.come_to_rest()


def photon_storm(fighter, _heavy):
    """0x220120, 0x220310: shots from both hands; pressing hurries them."""
    slot, low = slot_of(fighter, 115), fighter.m_stance == GROUND
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.keep_safe(12)
    phase = time = fired = 0
    waits, until, hits = 13, 0, ()
    mash = c_mash(fighter)
    while True:
        yield
        fighter.advance()
        fighter.drift()
        time += 1
        waits -= 1
        if fired and mash.takes():
            waits -= 3
        if phase == 0:
            if fighter.m_action.frame >= 5:
                phase, hits, mash = 1, fighter.hits(), c_mash(fighter)
                fighter.stop_time('Head')
                fighter.spend(80)
                says(fighter, 17)
        elif phase == 1:
            if waits > 0:
                continue
            shoot(fighter, c_pulses, 0x4B0500,
                  LEFT_ARM if fired % 2 else RIGHT_ARM, (3.5, 0.0, 0.0),
                  2 if fired else 1, hits=hits, look='e25352')
            fighter.sound(37)
            fired, phase = fired + 1, 2
        elif phase == 2:
            phase, waits = 1, 4
            if time >= 45:
                phase = 3
                fighter.play(slot, 2, 0.02)
                until = 53 if low else 52
                if fighter.m_other.m_state == HIT:
                    says(fighter, 18)
        elif fighter.m_action.frame >= until or fighter.m_action.m_finished:
            fighter.come_to_rest()


def barrier(fighter, _heavy):
    """0x220EB0, 0x220F90: for all of the super gauge."""
    fighter.face()
    fighter.play(slot_of(fighter, 117), 0, 0.02)
    fighter.sound(24, VOICE)
    fighter.keep_safe(13)
    phase, hurt = 0, False
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0:
            if frame >= 8:
                phase = 1
                fighter.spend(240)
                fighter.stop_time('Head')
        elif phase == 1:
            if frame >= 12:
                phase = 2
                shoot(fighter, c_barrier, 0x4ACC10, MIDDLE, look='e24354')
                fighter.sound(1, OWN)
        else:
            if phase == 2 and frame >= 14:
                phase = 3
                if fighter.m_other.m_state == HIT:
                    hurt = True
                    fighter.sound(25, VOICE)
            elif phase == 3 and fighter.m_action.m_finished:
                if hurt:
                    fighter.sound(26, VOICE)
                fighter.come_to_rest()


# How far a tackle gets in how many frames, and when it leaves.
TACKLES = (30.0, 8, 20), (45.0, 12, 28)


def tackle(fighter, heavy):
    """0x20AAE0, 0x20AC50: with the shoulder, and dust behind."""
    slot = slot_of(fighter, 46)
    fighter.face()
    fighter.play(slot, 3 * heavy, 0.02)
    fighter.m_careful = fighter.m_still = True
    fighter.gain(8)
    shouts(fighter)
    far, time, leaves = TACKLES[heavy]
    phase, waits, every, size = 0, 0, 3, 1.5

    def dust():
        nonlocal waits, every, size
        waits -= 1
        if waits <= 0:
            waits, every, size = every, every + 1, size - 0.2
            fighter.effect(25, size=size + 0.4 * random.random(), group=1)
    while True:
        yield
        fighter.advance()
        fighter.follow_motion(0.2, fighter.m_angle)
        fighter.drift()
        over = fighter.m_action.m_finished
        if phase == 0:
            if fighter.m_action.frame >= leaves:
                phase = 1
                way = fighter.toward_opponent(math.pi / 4)
                fighter.m_speed = [part * far / time for part in way]
                fighter.m_drag = [
                    -part / (2 * time) for part in fighter.m_speed]
                fighter.sound(53)
        elif phase == 1:
            time -= 1
            if over:
                phase = 10
                fighter.play(slot, 1, 0.02)
                fighter.advance()
        elif phase == 10:
            dust()
            time -= 1
            if time <= 0:
                phase, fighter.m_speed = 30, [0.0] * 3
                fighter.play(slot, 2, 0.02)
                fighter.advance()
        else:
            if phase == 30:
                dust()
                phase += fighter.m_action.frame >= 17
            if over:
                fighter.come_to_rest()


def stomp(fighter, heavy):
    """0x20B8B0, 0x20B9C0: straight down out of the air."""
    slot, down = slot_of(fighter, 47), False
    fighter.play(slot, 0, 0.02)
    fighter.gain(12)
    fighter.sound(17, VOICE)
    while not fighter.m_action.m_finished:
        yield
        fighter.advance()
        fighter.drift()
    fighter.m_speed = [0.0, -1.5, 0.0]
    fighter.m_pull = [0.0, -0.147, 0.0]
    fighter.play(slot, 1, 0.02)
    fighter.advance()
    fighter.sound(44)
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if not down:
            if fighter.m_grounded:
                down, fighter.m_speed = True, [0.0] * 3
                fighter.play(slot, 2, 0.02)
                fighter.advance()
                fighter.shake(1, 1.0)               # 0x2F03F0
                fighter.sound(45)
        elif fighter.m_action.m_finished or (
                not heavy and fighter.m_action.frame >= 55):
            fighter.come_to_rest()


def hell_burst(fighter, _heavy):
    """0x220810, 0x220930: takes the hands off, and shoots into the floor."""
    slot = slot_of(fighter, 116)
    until = 53 if fighter.m_stance == GROUND else 52
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.keep_safe(16)
    phase = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame, over = fighter.m_action.frame, fighter.m_action.m_finished
        if phase == 0:
            if frame:
                phase = 10
                fighter.stop_time('Head')
                fighter.spend(80)
        elif phase == 10:
            if over:
                phase = 30
                fighter.play(slot, 1, 0.02)
                fighter.advance()
                shoot(fighter, c_flash_down, 0x4AC7B0, RIGHT_ARM,
                      (5.5, 1.0, -2.0), pitch=math.radians(45),
                      burst=RECORDS[0x4ACBC0], look='e23353')
                fighter.sound(37)
                fighter.sound(21, VOICE)
        elif frame >= until or over:
            fighter.come_to_rest()


# Of the leaps of Android 17: how fast, the brake, how fast up, the pull.
LEAPS = (1.3, -0.05, 1.9, -0.15), (1.8, -0.05, 2.2, -0.15)
SPRINGS = (1.5, -0.03, 2.0, -0.11), (-1.0, 0.03, 2.0, -0.11)
FALLS_ON, GOES_ON, MAY_DIVE, DIVES = -0.11, 3, 10, 3.0


def leap_kick(fighter, heavy):
    """0x20E7C0, 0x20EB30: a kick on the way up that may go on twice."""
    slot = slot_of(fighter, 49)
    fighter.face()
    fighter.play(slot, 4 * heavy, 0.02)
    fighter.m_careful = True
    fighter.gain(5)
    ends, phase, waits, back = 7 if heavy else 3, 0, 0, False

    def goes(numbers):
        speed, brake, up, pull = numbers
        x, _y, z = fighter.ahead()
        fighter.m_speed = [speed * x, up, speed * z]
        fighter.m_drag = [brake * x, 0.0, brake * z]
        fighter.m_pull = [0.0, pull, 0.0]

    def struck():
        """0x20FC60: light or heavy now goes on."""
        nonlocal waits
        waits = GOES_ON
        fighter.expect((LIGHT | HEAVY,))

    def lands(index):
        fighter.m_tumble = 0.0
        fighter.sound(12)
        fighter.play(slot, index, 0.0)
        fighter.advance()
        return 100
    fighter.m_touch = struck
    while True:
        yield
        frame = fighter.m_action.frame
        if phase == 0:
            fighter.advance()
            fighter.turn(math.radians(0.5))
            fighter.drift()
            if fighter.m_action.frame > 0:
                phase = 1
                goes(LEAPS[heavy])
                shouts(fighter)
                fighter.sound(11)
        elif phase in (1, 2, 3):
            if phase == 1 and frame >= 17:
                phase = 2
                fighter.sound(14)
            if phase == 2 and frame >= 22:
                phase = 3
            if waits > 0:
                if fighter.m_presses and goes_on(fighter):
                    phase, back = 10, fighter.holds(BACK) if (
                        fighter.m_computer is None) else (  # 0x20F67C
                            random.random() < 0.5)
                    delay = 10
                    fighter.play(slot, 11 if back else 8, 0.0)
                    fighter.advance()
                    continue
                waits -= 1
            fighter.advance()
            fighter.turn(math.radians(0.5))
            fighter.drift()
            if fighter.m_speed[1] <= 0 and fighter.m_grounded:
                phase = lands(ends)
            elif fighter.m_action.m_finished:
                phase = 30
                fighter.m_pull = [0.0, FALLS_ON, 0.0]
                fighter.play(slot, 22, 0.17)
        elif phase == 10:
            fighter.advance()
            if fighter.m_action.m_finished:
                phase, waits = 11, MAY_DIVE
                fighter.play(slot, 12 if back else 9, 0.0)
                goes(SPRINGS[back])
                fighter.sound(11)
        elif phase == 11:
            button = 0
            if waits > 0:
                waits -= 1
            elif fighter.m_computer is None:
                button = fighter.pressed(LIGHT | HEAVY)
            else:                                   # 0x20F840
                delay -= 1
                button = LIGHT if delay <= 0 else 0
            if button:
                phase = 20
                pitch, yaw = aim(fighter)
                fighter.m_angle, fighter.m_tumble = yaw, pitch
                along(fighter, pitch, DIVES, 0.0)
                fighter.m_pull = [0.0] * 3
                ends = 17 if button & LIGHT else 21
                fighter.play(slot, 14 if button & LIGHT else 18, 0.0)
                continue
            fighter.advance()
            fighter.drift()
            if fighter.m_grounded:
                phase = lands(10)
        elif phase == 20:
            fighter.advance()
            if fighter.m_action.frame >= 13:
                phase = 21
                shouts(fighter, 1)
                fighter.sound(14)
        elif phase == 21:
            fighter.advance()
            fighter.turn(math.radians(0.5))
            fighter.drift()
            if fighter.m_grounded:
                phase = lands(ends)
            elif fighter.m_action.frame >= 23:
                phase = 22
                fighter.m_speed = [0.0, min(0.0, fighter.m_speed[1]), 0.0]
                fighter.m_pull = [0.0, FALLS_ON, 0.0]
        elif phase in (22, 23, 30):
            if phase == 22:
                pitch = fighter.m_tumble
                fighter.m_tumble = math.copysign(
                    max(0.0, abs(pitch) - math.radians(5)), pitch)
                if not fighter.m_tumble:
                    phase = 23
            fighter.advance()
            fighter.drift()
            if phase != 30 and fighter.m_action.m_finished:
                phase = 30
                fighter.play(slot, 22, 0.17)
            if fighter.m_grounded:
                phase = lands(ends)
        else:
            fighter.advance()
            if fighter.m_action.m_finished:
                fighter.come_to_rest()


OWN_SCRIPTS = {(29, 9): flurry_of_29, (30, 17): quick_mine}


# How far apart 16 and what it lifts stand, and how fast they go up; a stop
# for each of its throws (0x4F8294 to 0x4F82E0).
LIFTS, FALLS, SLAMS = 2.9, -0.11, (0.0, -2.0, 0.0)


class c_driver:
    """0x20BFB0, 0x20C4D0, 0x20D420: up in the air and down on the head.

    The first time one, the second time two and the third time three.
    """

    def __init__(self, fighter):
        self.m_fighter, self.m_times, self.m_got = fighter, 0, False
        self.m_slot = slot_of(fighter, 48)

    def take(self, two):
        """0x20E320"""
        me = self.m_fighter
        self.m_got, me.m_clutch = True, None
        self.m_grip = grip = c_grip(me)
        grip.m_slot, grip.m_spins = self.m_slot, True
        grip.begin(4, 1, 5.6, 0.1)
        grip.careful(True, True)
        two.m_unwalled = True
        me.sound(42)
        if two.m_health > 0:
            self.m_times = me.m_drivers
            me.m_drivers = (me.m_drivers + 1) % 3

    def frames(self, phase=None):
        """One more frame of both, and which of the motion it is."""
        self.m_grip.move()
        return self.m_grip.frame()

    def up(self, speed, pull, *who):
        for one in who:
            one.m_speed, one.m_pull = [0.0, speed, 0.0], [0.0, pull, 0.0]

    def tosses(self, along, up, its_blend, ring):
        """The other one goes up first, a bit further back."""
        me, it = self.m_fighter, self.m_grip.m_it
        me.sound(ring)
        me.shake(1, 1.0)                            # 0x2F03F0
        x, _y, z = me.toward_opponent()
        it.m_speed = [along * x, up, along * z]
        it.m_pull = [0.0, -0.08, 0.0]
        self.m_grip.its(18, its_blend)
        it.m_careful = True

    def drops(self, hits, index, loud):
        """0x20E0E0: let go, straight down on the floor."""
        it = self.m_grip.m_it
        self.m_grip.release()
        it.m_speed, it.m_pull = list(SLAMS), [0.0, FALLS, 0.0]
        it.m_careful = it.m_unwalled = False
        it.enter(HIT, (SLAMMED, loud, self.m_grip.damage(index, hits)))

    def halts(self):
        self.m_fighter.halt()
        self.m_grip.m_it.halt()

    def ends(self):
        """What is left once the other one flies."""
        me = self.m_fighter
        while True:
            yield
            self.m_grip.move()
            if me.m_action.m_finished:
                me.come_to_rest()

    def first(self):
        """0x20BFB0"""
        me, grip = self.m_fighter, self.m_grip
        it, hits, phase = grip.m_it, me.motion_hits(), 0
        while phase < 30:
            yield
            frame = self.frames()
            if phase == 0:
                phase = 1
                me.sound(13, VOICE)
            if phase == 1 and frame >= 20:
                phase = 10
                self.up(LIFTS, FALLS, me, it)
                me.sound(10)
            elif phase == 10 and frame >= 50:
                phase = 11
                grip.careful(False, False)
                it.m_unwalled = False
            elif phase == 11 and (me.m_grounded or it.m_grounded):
                phase = 20
                self.halts()
                grip.mine(6, advance=False)
                grip.its(3, advance=False)
                me.sound(10, VOICE)
                if self.m_times:
                    grip.hurt(self.m_times, hits)
                    yield from self.second()
                    return
            elif phase == 20 and frame >= 2:
                phase = 30
                self.drops(hits, 0, 0)
        yield from self.ends()

    def second(self):
        """0x20C4D0"""
        me, grip = self.m_fighter, self.m_grip
        it, phase, waits, hits = grip.m_it, 1, 0, ()
        while phase < 31:
            yield
            frame = self.frames()
            if phase == 1 and frame >= 3:
                phase = 2
                self.tosses(-0.25, 3.65, 0.0, 45)
                x, _y, z = me.ahead()
                far = 7.5 * me.m_moves.m_size
                it.m_position = [me.m_position[0] + far * x, me.m_position[1],
                                 me.m_position[2] + far * z]
            elif phase == 2 and frame >= 5:
                phase, waits = 3, 0
                grip.mine(10, 0.03333334)
                hits, me.m_careful = me.motion_hits(), True
            elif phase == 3:
                waits += 1
                if waits >= 10:
                    phase, waits = 10, 0
                    self.up(3.75, FALLS, me)
                    me.sound(14, VOICE)
                    me.sound(10)
            elif phase == 10:
                waits += 1
                if waits >= 15:
                    phase = 11
                    it.enter(HELD)
                    it.m_speed, it.m_pull = list(me.m_speed), list(me.m_pull)
                    grip.mine(15, 0.05, False)
                    grip.its(7, 0.05, False)
                    grip.careful(False, False)
                    me.sound(42)
            elif phase == 11 and frame >= 3:
                phase = 20
                s, _y, c = me.ahead()
                size = me.m_moves.m_size
                it.m_position = [
                    me.m_position[0] + size * (1.2 * s + 1.65 * c),
                    me.m_position[1] + size * 18.74,
                    me.m_position[2] + size * (1.2 * c - 1.65 * s)]
            elif phase == 20 and frame >= 12:
                phase = 21
                me.sound(43)
            elif phase == 21 and (me.m_grounded or it.m_grounded):
                phase = 22
                self.halts()
                grip.mine(17, advance=False)
                grip.its(9, advance=False)
                me.sound(13, VOICE)
            elif phase == 22:
                phase = 30
                grip.turn()
                if self.m_times >= 2:
                    grip.hurt(1, hits)
                    yield from self.third()
                    return
            elif phase == 30 and (frame >= 4 or grip.its_over()):
                phase = 31
                self.drops(hits, 0, 1)
        yield from self.ends()

    def third(self):
        """0x20D420"""
        me, grip = self.m_fighter, self.m_grip
        it, phase, waits, hits = grip.m_it, 1, 0, ()
        while phase < 31:
            yield
            frame = self.frames()
            if phase == 1 and frame >= 4:
                phase = 2
                self.tosses(-0.55, 3.0, 0.5, 79)
            elif phase == 2 and frame >= 15:
                phase = 3
                grip.mine(19)
                hits, me.m_careful = me.motion_hits(), True
            elif phase == 3 and (frame >= 5 or grip.over()):
                phase, waits = 10, 0
                self.up(LIFTS, FALLS, me)
                me.sound(15, VOICE)
                me.sound(10)
            elif phase == 10:
                waits += 1
                if waits >= 14:
                    phase = 20
                    it.enter(HELD)
                    it.m_speed, it.m_pull = list(me.m_speed), list(me.m_pull)
                    grip.mine(21, 0.05)
                    grip.its(12, 0.05)
                    x, y, z = me.m_position
                    it.m_position = [x, y + 18.1 * me.m_moves.m_size, z]
                    grip.careful(False, False)
                    me.sound(42)
            elif phase == 20 and me.m_grounded:
                phase = 21
                self.halts()
                grip.mine(23, advance=False)
                grip.its(14, advance=False)
                me.effect(21, size=2.5)
                me.shake(1, 1.0)                    # 0x2F03F0
                me.sound(80)
                me.sound(17)
                me.sound(16, VOICE)
                grip.hurt(0, hits)
            elif phase == 21:
                phase = 22
                grip.turn()
            elif phase == 22 and frame >= 49:
                phase = 30
                x, _y, z = me.ahead()
                it.m_speed = [2.0 * x, 1.2, 2.0 * z]
                it.m_pull = [0.0, FALLS, 0.0]
                me.sound(43)
            elif phase == 30 and grip.its_over():
                phase = 31
                grip.release()
                it.m_careful = it.m_unwalled = False
                it.play(158, 1, 1.0)
                it.enter(HIT, (THROWN, 19, 0))
                it.keep_safe(480)
        yield from self.ends()


def driver(fighter, heavy):
    """0x20BD80, 0x20BF10: a grab with both arms."""
    fighter.m_careful = False
    fighter.face()
    arms = c_driver(fighter)
    fighter.play(arms.m_slot, 24 if heavy else 0, 0.02)
    fighter.sound(6, VOICE)
    fighter.m_clutch = arms.take
    while True:
        yield
        if arms.m_got:
            break
        fighter.advance()
        fighter.drift()
        if fighter.m_action.m_finished:
            fighter.come_to_rest()
    once = arms.first()
    next(once)
    yield from once


# How fast 18 flies, how far up or down it goes, and how fast it turns there.
FLIES, STEEPEST = (2.0, 2.5), math.pi / 4
STEEPER, LEVELS = math.radians(9), math.radians(6)


def nears(angle, goal, step):
    """0x2099A0"""
    angle = min(goal, angle + step) if angle < goal else (
        max(goal, angle - step))
    return max(-STEEPEST, min(STEEPEST, angle))


def crush(fighter, heavy):
    """0x2091A0, 0x2094B0: flies at the opponent and takes it down."""
    slot, speed = slot_of(fighter, fighter.m_kind), FLIES[heavy]
    fighter.face()
    fighter.play(slot, 4 if heavy else 0, 0.02)
    fighter.m_careful = True
    if fighter.m_kind == 94:                        # 0x238CA0, 0x209420
        says(fighter, 11)
        fighter.gain(3)
    else:
        shouts(fighter)
    grips = []

    def take(two):
        """0x20A070"""
        grip = c_grip(fighter)
        fighter.m_clutch, fighter.m_tumble = None, 0.0
        grip.m_slot, grip.m_spins = slot, True
        grip.begin(11, 8, 9.0, turns=True)
        fighter.advance()
        grip.careful(True, True)
        fighter.sound(42)
        grips.append(grip)
    fighter.m_clutch, fighter.m_reaches = take, RIDDEN
    phase, pitch = 0, 0.0
    while True:                                     # 0x2094B0
        yield
        if grips:
            break
        if phase == 2:
            goal = fighter.above()
            pitch = nears(pitch, goal, STEEPER)
            along(fighter, pitch, speed, 0.0)
            fighter.m_tumble = nears(fighter.m_tumble, goal, STEEPER)
        elif phase == 10:
            left = abs(fighter.m_tumble) - LEVELS
            fighter.m_tumble = math.copysign(max(0.0, left), fighter.m_tumble)
            phase += left <= 0
        fighter.advance()
        if phase:
            fighter.turn(math.radians(0.5))
        fighter.drift()
        if phase == 0 and fighter.m_action.frame >= 9:
            phase = 1
        elif phase == 1 and fighter.m_action.m_finished:
            phase = 2
            fighter.face()
            pitch = max(-STEEPEST, min(STEEPEST, fighter.above()))
            along(fighter, pitch, speed, 0.0)
            fighter.play(slot, 5 if heavy else 1, 0.02)
            fighter.sound(53)
        elif phase == 2 and fighter.m_action.frame >= 25:
            phase = 10
            now = list(fighter.m_speed)
            along(fighter, fighter.m_tumble, speed, speed / 10)
            fighter.m_speed = now
        elif phase in (10, 11) and fighter.m_action.m_finished:
            fighter.come_to_rest()
    yield from _crushes(fighter, *grips)


def _crushes(fighter, grip):
    """0x209A30"""
    it, phase, first = grip.m_it, 0, True
    while True:
        if not first:
            yield
        first = False
        grip.move()
        if phase == 0 and grip.frame() >= 15:
            phase = 1
            if fighter.m_kind == 94:
                says(fighter, 12)
            else:
                shouts(fighter, 1)
        elif phase == 1 and grip.frame() >= 70:
            phase = 2
            fighter.m_speed, it.m_speed = [0.0, -5.0, 0.0], [0.0, -5.0, 0.0]
            grip.careful(False, False)
        elif phase == 2 and (fighter.m_grounded or it.m_grounded):
            phase = 3
            fighter.m_speed = [0.0, -0.1, 0.0]
            grip.mine(13)
            it.m_speed, it.m_pull = [0.0, 1.5, 0.0], [0.0, -0.15, 0.0]
            it.m_careful = it.m_rising = False
            it.enter(HIT, (THROWN, FLOORED, 0))
            grip.its(10)
            grip.hurt(0, fighter.motion_hits())
            fighter.effect(2)
            fighter.shake(0, 1.0)
            fighter.sound(9)
            grip.release()
        elif phase == 3 and grip.over():
            fighter.come_to_rest()


# Around the opponent, by the way (0x481B70): how fast, how much slower each
# frame at the end, for how long, and which way at first; what that and the
# fighter turn in a frame.
ARCS = ((2.0, 0.2, 25, 1.396263, -0.0907571, -0.1256637),
        (2.0, 0.2, 25, -1.396263, 0.0907571, 0.1256637))


def around(fighter, _heavy):
    """0x218F10, 0x219160: in an arc to the side, and a blow on the way."""
    slot, which = slot_of(fighter, 84), fighter.m_specials.which()
    speed, brake, left, aside, bends, turns = ARCS[which]
    fighter.face()
    fighter.play(slot, 3 * which, 0.02)
    fighter.m_still = True
    way = wrap(fighter.m_angle + aside)
    phase, ready, waits, every, size = 0, False, 0, 2, 0.7
    says(fighter, 13)

    def goes():
        fighter.m_speed = [speed * math.sin(way), 0.0, speed * math.cos(way)]
    while True:
        yield
        button = fighter.pressed(LIGHT | HEAVY) if ready else 0
        if ready and fighter.m_computer is not None:    # 0x219198
            button = 0 if left > 5 else (
                HEAVY if fighter.m_specials.m_used.m_strength else LIGHT)
        if button:                                  # 0x2191D4, 0x2192B4
            ready, heavy = False, bool(button & HEAVY)
            phase = 20 if heavy else 10
            fighter.halt()
            fighter.face()
            fighter.play(slot, 7 if heavy else 6, 0.0)
            fighter.advance()
            fighter.drift()
            whistle = c_whistle(fighter, 22)
            says(fighter, 14)
            fighter.gain(4)
            continue
        if phase == 0:
            fighter.advance()
            if fighter.m_action.frame >= 5:
                phase = 1
                fighter.sound(0, OWN)
        elif phase in (1, 2):
            way = wrap(way + bends)                 # 0x2198B0
            goes()
            fighter.m_angle = wrap(fighter.m_angle + turns)
            waits -= 1                              # 0x219B20
            if waits <= 0:
                waits, every, size = every, every + 1, size - 0.1
                fighter.effect(29, size=size + 0.2 * random.random())
            left -= 1
            fighter.advance()
            fighter.drift()
            if phase == 1:
                if fighter.m_action.m_changed:
                    phase, ready = 2, True
                continue
            stops = fighter.m_moves.m_number == 28 and (
                fighter.m_buttons & GUARD)
            if stops:
                ready = False
            if stops or left <= 0:
                phase, left = 3, 10
                fighter.play(slot, 5 if which else 2, 0.0)
                fighter.m_still = True
        elif phase == 3:
            speed = max(0.0, speed - brake)
            goes()
            left -= 1
            fighter.advance()
            fighter.drift()
            if left <= 0:
                fighter.come_to_rest()
        else:
            fighter.advance()
            fighter.drift()
            whistle.step()
            if fighter.m_action.m_finished or (
                    phase == 20 and fighter.m_action.frame >= 51):
                fighter.come_to_rest()


# The kicks out of the air (0x4F8470 to 0x4F84A8): how fast one goes there and
# for how long at most and at least, how near is enough, then each kick.
NEARS, NEAR = ((1.6, 10, 7), (1.8, 15, 9)), 25.0
KICKS_ON, KICK_BRAKE, KICK_FALLS = 1.5, -0.05, -0.05
LAST_KICK, LAST_KICK_UP, LAST_FALLS = -1.0, 1.5, -0.1


def flying_kicks(fighter, heavy):
    """0x230C10, 0x230DC0: up to three kicks, each when one presses on."""
    slot, (speed, most, least) = slot_of(fighter, 50), NEARS[heavy]
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.m_careful = fighter.m_still = True
    fighter.gain(4)
    phase, time, pitch, goal, brake = 0, 0, 0.0, 0.0, KICK_BRAKE
    both = (LIGHT | HEAVY,)

    def goes(angle):
        nonlocal speed
        along(fighter, angle, speed, -brake)
        speed += brake

    def kicks(index, moves=True):
        fighter.play(slot, index, 0.02)
        fighter.m_still = True
        if moves:
            fighter.advance()
        return c_whistle(fighter)

    def level():
        """0x231D60"""
        fighter.m_tumble = math.copysign(max(
            0.0, abs(fighter.m_tumble) - LEVELS), fighter.m_tumble)

    def falls():
        """Until it is over, or the floor is there (0x23127C)."""
        nonlocal phase
        if fighter.m_action.m_finished:
            fighter.come_to_rest()
        elif fighter.m_grounded:
            phase, fighter.m_tumble = 100, 0.0
            fighter.sound(12)
            fighter.play(slot, 4, 0.02)
            fighter.advance()
    while True:
        yield
        frame = fighter.m_action.frame
        if phase in (0, 1):
            if phase == 0:
                phase = 1
                fighter.face()
                goal = max(-STEEPEST, min(STEEPEST, fighter.above()))
                fighter.m_tumble = pitch = goal
            goal = fighter.above()
            pitch = nears(pitch, goal, STEEPER)
            along(fighter, pitch, speed, 0.0)
            fighter.m_tumble = nears(fighter.m_tumble, goal, STEEPER)
            fighter.advance()
            fighter.turn(math.radians(0.5))
            fighter.drift()
            time += 1
            if time >= least and math.dist(
                    fighter.m_position, fighter.m_other.m_position) <= NEAR:
                time = most
            if time >= most:
                phase, speed = 10, KICKS_ON
                whistle = kicks(1, False)
                shouts(fighter)
        elif phase == 10:
            whistle.step()
            fighter.turn(math.radians(0.5))
            fighter.advance()
            if fighter.m_action.frame < 35:
                goes(wrap(fighter.m_tumble - math.radians(35)))
            else:
                phase = 11
                fighter.expect(both)
                goes(fighter.m_tumble)
            fighter.drift()
        elif phase in (11, 20, 21):
            if phase == 20:
                goes(fighter.m_tumble)
                if frame >= 11:
                    phase = 21
                    fighter.expect(both)
            if phase != 11:
                whistle.step()
            fighter.turn(math.radians(0.5))
            if phase != 20 and frame >= (49 if phase == 11 else 22):
                if goes_on(fighter):
                    if phase == 11:
                        phase, speed = 20, KICKS_ON
                        along(fighter, fighter.m_tumble, speed, -brake)
                        whistle = kicks(2)
                        fighter.drift()
                        shouts(fighter)
                    else:
                        phase = 30
                        whistle = kicks(3)
                        fighter.m_speed = [0.0] * 3
                    continue
                phase += 1
                fighter.m_pull = [0.0, KICK_FALLS, 0.0]
            fighter.advance()
            fighter.drift()
        elif phase in (12, 22):
            fighter.turn(math.radians(0.5))
            level()
            fighter.advance()
            fighter.drift()
            falls()
        elif phase == 30:
            pitch = nears(pitch, 0.0, STEEPER)
            goes(pitch)
            fighter.m_tumble = nears(fighter.m_tumble, 0.0, STEEPER)
            fighter.advance()
            if fighter.m_action.frame >= 9:
                phase = 31
                along(fighter, fighter.m_tumble, KICKS_ON, -LAST_KICK)
                fighter.m_speed[1] += LAST_KICK_UP
                fighter.m_pull = [0.0, LAST_FALLS, 0.0]
                shouts(fighter, 1)
            fighter.turn(math.radians(0.5))
            fighter.drift()
        elif phase == 31:
            whistle.step()
            if frame >= 20:
                level()
            fighter.turn(math.radians(0.5))
            fighter.advance()
            fighter.drift()
            falls()
        else:
            fighter.advance()
            fighter.turn(math.radians(0.5))
            fighter.drift()
            if fighter.m_action.m_finished:
                fighter.come_to_rest()


# Of each blow with the staff: how it grows (0x47ED00), by the frame.
STAFFS = (((77, 0.0), (81, 1.0), (84, 1.0), (90, 0.0), (999, 0.0)),
          ((77, 0.0), (81, 1.0), (90, 1.0), (97, 0.0), (999, 0.0)),
          ((10, 0.0), (12, 1.0), (15, 1.0), (20, 0.0), (999, 0.0)),
          ((10, 0.0), (14, 1.0), (23, 1.0), (27, 0.0), (999, 0.0)))


# What one looks like who is charged up (0x47F100, 0x481D00), and who is
# caught in a ball (0x480EA0).
CHARGED_UP = 1.0, 0.5, 0.5, 1.0
IN_A_BALL = 0.973, 0.235, 0.863, 1.0


class c_staff:
    """0x2D9900, 0x2D9DA0: in the hand, and how much longer it is."""

    def __init__(self, fighter, keys):
        self.m_fighter, self.m_grows = fighter, 0.0
        fighter.m_staff = 1.0
        self.swing(keys)

    def swing(self, keys):
        self.m_keys, self.m_at, self.m_long, self.m_slope = keys, 0, 0.0, 0.0

    def step(self):
        """0x2017F0"""
        if self.m_fighter.m_action.frame >= self.m_keys[self.m_at][0]:
            (start, self.m_long), (end, value) = self.m_keys[
                self.m_at:self.m_at + 2]
            self.m_at += 1
            self.m_slope = (value - self.m_long) / (end - start)
        self.m_long += self.m_slope
        self.m_fighter.m_staff = 1.0 + self.m_grows * self.m_long

    def away(self):
        self.m_fighter.m_staff = None


def staff(fighter, heavy):
    """0x200D50, 0x200F40: a blow that grows while held, and two more."""
    slot, index = slot_of(fighter, 21), 7 * heavy
    fighter.face()
    fighter.play(slot, index, 0.02)
    pole, phase = c_staff(fighter, STAFFS[heavy]), 0
    fighter.gain(2)
    both, humming = (LIGHT | HEAVY,), False
    fighter.expect(both)

    def strikes(more, angle, blend):
        nonlocal index
        index += more
        fighter.turn(math.radians(angle))
        fighter.play(slot, index, blend)
        fighter.advance()
    while True:
        yield
        fighter.advance()
        fighter.turn(math.radians(0.5))
        fighter.drift()
        frame = fighter.m_action.frame
        more = goes_on(fighter)
        if phase == 0:
            if frame < 8:
                continue
            if fighter.m_buttons & (LIGHT | HEAVY):     # 0x201730
                pole.m_grows += 1 / 15
                if not humming:
                    humming = True
                    fighter.sound(49)
                if frame < 77:
                    continue
            phase = 1
            fighter.sound(33, VOICE)
            fighter.sound(1, OWN)
            strikes(1, 30, 0.02)
        elif phase == 1:
            pole.step()
            if fighter.m_action.m_changed:
                phase = 2
            elif frame >= 90 and more:
                phase = 20
                strikes(2, 10, 0.0)
                fighter.expect(both)
                fighter.m_staff = 1.0
                fighter.gain(2)
        elif phase == 2:
            if frame >= (110 if heavy else 13):
                phase = 3
                pole.away()
        elif phase == 3:
            if fighter.m_action.m_finished or not heavy and frame >= 18:
                fighter.come_to_rest()
        elif phase in (20, 30):
            if frame >= 9:
                pole.swing(STAFFS[2 if phase == 20 else 3])
                fighter.sound(33 if phase == 20 else 26, VOICE)
                fighter.sound(1, OWN)
                phase += 1
        elif phase == 21:
            pole.step()
            if fighter.m_action.m_changed:
                phase = 22
            elif frame >= 20 and more:
                phase = 30
                strikes(2, 10, 0.0)
                fighter.expect(both)
                fighter.m_staff = 1.0
                fighter.gain(2)
        elif phase == 31:
            pole.step()
            phase += fighter.m_action.m_changed
        elif phase in (22, 32):
            if frame >= (9 if phase == 22 else 14):
                phase = 40
                pole.away()
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()


def blade(fighter, heavy):
    """0x201A90, 0x201B80: throws a blade; it comes back."""
    fighter.face()
    fighter.play(slot_of(fighter, 22), 3 * heavy, 0.02)
    fighter.gain(3)
    thrown, record = False, 0x4AE3C0 + 72 * heavy
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if not thrown:
            if fighter.m_action.frame >= 13:
                thrown = True
                shoot(fighter, c_blade, record, AT_FEET, (0.0, 10.0, 8.0),
                      back=RECORDS[record + 144], look='e10346',
                      spin=(30, 0, 0))
                shouts(fighter)
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()


def whirlwind(fighter, heavy):
    """0x201F40, 0x202010: a wind that is slow at first, or at last."""
    fighter.face()
    fighter.play(slot_of(fighter, 23), 3 * heavy, 0.02)
    fighter.gain(2)
    phase = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0 and frame >= 2:
            phase, fighter.m_fan = 1, True
        if phase == 1 and frame >= 21:
            phase = 2
            fighter.sound(4, OWN)
        if phase == 2 and frame >= 22:
            phase = 3
            shoot(fighter, c_gust, 0x4AE4E0 + 72 * heavy, AT_FEET,
                  (0.0, 10.0, 8.0), 2, look='e10260', heavy=heavy,
                  burst=RECORDS[0x4AFF70 + 72 * heavy])
            fighter.sound(36, VOICE)
            fighter.sound(5, OWN)
        elif phase == 3 and frame >= 52:
            phase, fighter.m_fan = 4, False
        if frame >= 55:
            fighter.come_to_rest()


def shout(fighter, _heavy):
    """0x2308A0, 0x230920: a super that hits in front again and again."""
    fighter.face()
    fighter.play(slot_of(fighter, 118), 0, 0.02)
    fighter.m_still = True
    fighter.sound(25, VOICE)
    fighter.keep_safe(11)
    phase = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0:
            if frame >= 4:
                phase = 1
                fighter.spend(80)
                fighter.stop_time('Head')
        elif phase == 1:
            if frame >= 12:
                phase = 2
                shoot(fighter, c_shout, 0x4B19E0, AT_FEET, (0.0, 10.0, 10.0))
                fighter.sound(50)
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()


# How long before a blow of 27 he is gone, how far that takes him (0x4F8458
# of his class), and when it is over.
FLASHES, FLASH_FAR, FLASH_ENDS = (16, 20), (30.0, 60.0), 36


def flash_blow(fighter, heavy):
    """0x236350, 0x236440: suddenly he is there, and strikes."""
    slot, leaves = slot_of(fighter, 57), FLASHES[heavy]
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.m_careful = True
    fighter.gain(5)
    phase = 0

    def flare(bone, down=0.0, group=1):
        x, y, z = fighter.reach(fighter, bone, (0.0, 0.0, 0.0))
        fighter.m_flares.append(('eff/e27/e27294', [x, y - down, z], group))
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame, over = fighter.m_action.frame, fighter.m_action.m_finished
        if phase == 0:
            if frame >= leaves - 8:
                phase = 1
                flare('HipBone')
        elif phase == 1:
            if frame >= leaves or over:
                phase = 2
                far = FLASH_FAR[heavy]
                fighter.m_position = [a + far * b for a, b in zip(
                    fighter.m_position, fighter.toward_opponent())]
                fighter.settle()
                fighter.play(slot, 1, 0.02)
                shouts(fighter)
        elif phase == 2:
            phase = 3
            flare('HipBone')
            fighter.sound(14)
        elif phase == 3:
            if frame >= 4 or over:
                phase = 4
                if fighter.m_grounded:
                    flare('LFoot', 1.0, 0)
        elif frame >= FLASH_ENDS or over:
            fighter.m_careful = False
            fighter.come_to_rest()


def other_sword(fighter, _heavy):
    """0x236A50, 0x236B80: changes his sword; with the other he is slow."""
    fighter.face()
    fighter.m_sword.change()
    fighter.sword(DRAWN)
    fighter.play(slot_of(fighter, 58), 2 * fighter.m_sword.m_other, 0.17)
    fighter.gain(1)
    phase = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if phase == 0:
            phase = 1
            fighter.sound(20, VOICE)
        elif phase == 1:
            if fighter.m_action.frame >= 20:
                phase = 2
                fighter.m_flares.append(('eff/e27/e27295', list(
                    fighter.reach(fighter, 'RHand', (0.0, 0.0, 0.0)))))
        elif fighter.m_action.frame >= 35 or fighter.m_action.m_finished:
            fighter.sword(SHEATHED)
            fighter.come_to_rest(STAND)


# When each of two shots leaves, and how much before the end of the motion one
# may move again: after one or two, by stance and strength (0x484B70).
SPITS = 14, 10
SPITS_END = (-4, -3, -6, -5), (-9, -8, -11, -10)


def two_shots(fighter, heavy):
    """0x234590, 0x234740: one, and another when one presses again."""
    slot, kind = slot_of(fighter, 55), heavy + 2 * (not fighter.m_grounded)
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.gain(2)
    phase, time, fired, waits, end, hits = 0, -1, 0, 0, 0, ()
    light, strong = fighter.expect((LIGHT,), (HEAVY,))
    if fighter.m_computer is not None and random.random() < 0.8:
        (strong if heavy else light).m_count = 1    # 0x2346F4
    while True:
        yield
        time += 1
        if phase in (0, 2):
            fighter.advance()
            fighter.drift()
            if time < SPITS[fired]:
                continue
            if not fired:
                hits = fighter.hits()
            shoot(fighter, c_spat, 0x4B1FB0 + 72 * heavy,
                  LEFT_HAND if fired else RIGHT_HAND, level=1 + heavy,
                  hits=hits)
            fighter.sound(15, VOICE)
            fighter.sound(31)
            end = fighter.m_action.length + SPITS_END[fired][kind]
            fired, waits = fired + 1, 30
            phase = 1 if fired < 2 else 100
            continue
        if phase == 1:
            if fighter.m_action.frame >= 15 and (
                    light.m_count or strong.m_count):
                phase, time, heavy = 2, 0, not light.m_count
                fighter.play(slot, 1, 0.17)
                fighter.advance()
                fighter.gain(1)
                continue
            waits -= 1
            if waits <= 0:
                phase = 100
        fighter.advance()
        fighter.drift()
        if fighter.m_action.frame >= end or fighter.m_action.m_finished:
            fighter.come_to_rest()


# How far a kick gets in how many frames (0x235930).
DARTS = 33.75, 15


def dart(fighter, heavy):
    """0x235250, 0x2353D0: a kick through the air, and with heavy one more."""
    slot, phase = slot_of(fighter, 56), 0
    fighter.face()
    fighter.play(slot, int(heavy), 0.02)
    fighter.m_careful = fighter.m_still = True
    fighter.m_skills.armour(ALL_HITS)
    fighter.gain(5)
    last, whistle = 0, None
    while True:
        yield
        fighter.advance()
        fighter.turn(math.radians(0.5))
        fighter.drift()
        frame, over = fighter.m_action.frame, fighter.m_action.m_finished
        if phase == 0:
            phase, last = 1, max([hit.m_last for hit in fighter.hits()[:1]],
                                 default=0)
        if phase == 1:
            if frame >= 16:
                phase, (far, time) = 2, DARTS
                fighter.m_speed = [part * far / time for part in (
                    fighter.toward_opponent(math.pi / 4))]
                fighter.m_drag = [
                    -part / (2 * time) for part in fighter.m_speed]
                shouts(fighter)
                fighter.sound(53)
                whistle = c_whistle(fighter)
        elif phase == 2:
            whistle.step()
            if frame >= last:
                fighter.m_skills.armour(0)
                phase = 20 if heavy else 10
        elif phase == 10:
            if frame >= 55 or over:
                fighter.come_to_rest()
        elif phase == 20:
            if over:
                phase = 30
                fighter.play(slot, 4, 0.02)
                fighter.advance()
                fighter.m_still = False
                shouts(fighter)
                fighter.gain(2)
                whistle = c_whistle(fighter)
        else:
            whistle.step()
            if frame >= 47 or over:
                fighter.come_to_rest()


def gale(fighter, _heavy):
    """0x234D90, 0x234E90: a breath that hits again and again."""
    fighter.face()
    fighter.play(slot_of(fighter, 120), 0, 0.02)
    fighter.sound(22, VOICE)
    fighter.keep_safe(10)
    phase = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0:
            if frame >= 5:
                phase = 1
                fighter.spend(80)
                fighter.stop_time('Head')
        elif phase == 1:
            if frame >= 11:
                phase = 2
                fighter.sound(66)
                shoot(fighter, c_gale, 0x4B2040, RIGHT_HAND,
                      (-2.0, -5.0, 0.0), look='e03253')
        elif phase == 2:
            if frame >= 19:
                phase = 3
                fighter.sound(21, VOICE)
        elif frame >= 60 or fighter.m_action.m_finished:
            fighter.come_to_rest()


def steep(here, there, most=math.pi / 4):
    """0x3DC430: how far down, but it is never nearer than five."""
    x, y, z = (b - a for a, b in zip(here, there))
    return max(-most, min(most, math.atan2(-y, max(5.0, math.hypot(x, z)))))


def globe(fighter, heavy):
    """0x22DA10, 0x22DBF0: grows while held, and is thrown."""
    slot, phase, time = slot_of(fighter, 51), 0, 14
    fighter.face()
    fighter.play(slot, 2 * heavy, 0.02)
    fighter.gain(3)
    hits, ball, held, pitch = (), None, True, 0.0
    long = int(60 * random.random())                # 0x22DB54
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if phase == 0:
            phase, hits = 1, fighter.hits()
        if phase == 1:
            time -= 1
            if time <= 0:
                phase, time = 10, 0
                ball = shoot(fighter, c_globe, 0x4B1BF0, AT_FEET,
                             (0.0, 10.0, 17.0), hits=hits)
                fighter.sound(49)
        elif phase == 10:
            time += 1
            if not holds_on(fighter, long, time):
                held = False
            if time >= 60:
                time, held = 60, False
            if held:
                continue
            phase = 20
            if ball.m_place is not None:
                pitch = steep(ball.m_place, ball._goal())
            fighter.play(slot, 4, 0.02)
            fighter.advance()
        elif phase == 20:
            if fighter.m_action.frame >= 10:
                phase = 30
                if ball.m_held and ball.m_state in ('flies', 'hits'):
                    ball.throw(RECORDS[0x4B1C38 + 72 * heavy], pitch,
                               fighter.m_angle, time / 60)
                fighter.sound(50)
                fighter.sound(24, VOICE)
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()


# Which hit each of the five lumps is, and how far aside they go (0x483EE0).
LUMPS, LUMPS_ASIDE = (3, 3, 1, 3, 3), (-50, -25, 0, 25, 50)


def lumps(fighter, heavy):
    """0x22E150, 0x22E2A0: five of them, larger the longer one holds on."""
    way = fighter.m_specials.which()
    slot, index = slot_of(fighter, 52), 5 * way
    fighter.face()
    fighter.play(slot, index, 0.02)
    fighter.gain(2)
    phase = time = gone = 0
    next_one, pitch = 5, 0.0
    long = int(120 * random.random())               # 0x22E290
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if phase < 10:
            if phase == 0 and time >= 20:
                phase = 1
                fighter.sound(25, VOICE)
            time += 1
            if time < 10 or time < 120 and holds_on(fighter, long, time):
                continue
            phase = 10
            fighter.play(slot, index + 1, 0.02)
            pitch = steep(fighter.reach(fighter, 'Ground', (0.0, 9.0, 10.0)),
                          fighter.reach(fighter.m_other, 'Ground',
                                        (0.0, 0.0, 0.0)))
            if not heavy:
                pitch += math.radians(7)
            fighter.sound(26, VOICE)
        elif gone < 5:
            if fighter.m_action.frame < next_one:
                continue
            if not gone:
                fighter.makes(ANGRY, 0.0, 0.7, 0.25)
            aside = math.radians(LUMPS_ASIDE[gone]) * (-1 if way else 1)
            fighter.sound(1, OWN)
            shoot(fighter, c_lump, 0x4B1CD0 + 72 * heavy, AT_FEET,
                  (10 * math.sin(aside), 9.0, 10 * math.cos(aside)),
                  LUMPS[gone], pitch=pitch, turn=aside, power=time / 120,
                  burst=RECORDS[0x4B1D60 + 72 * heavy], look='e26289')
            next_one, gone = next_one + 2, gone + 1
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()


# How fast and how long he runs, what it costs, and how he can turn.
RUNS, RUN_TIMES, RUN_KI, RUN_TURNS = 2.6, (23, 37), 1.621622, 0.05235988


def runs(fighter, heavy):
    """0x22E990, 0x22EAE0: runs, and it bursts where he was."""
    slot, index = slot_of(fighter, 53), 3 * heavy
    fighter.face()
    fighter.play(slot, index, 0.02)
    shouts(fighter)
    fighter.gain(3)
    phase, time, calls, every, prints = 0, 16, 10, 0, 0
    way, hits = fighter.m_angle, ()

    def goes():
        fighter.m_speed = [RUNS * math.sin(way), 0.0, RUNS * math.cos(way)]
    while True:
        yield
        if phase == 0:
            fighter.advance()
            fighter.drift()
            time -= 1
            if time <= 0:
                phase, time, hits = 1, RUN_TIMES[heavy], fighter.hits()
                goes()
                fighter.m_still = True
                fighter.sound(53)
        elif phase in (1, 2):
            if phase == 1:
                calls -= 1
                if calls < 0:
                    phase = 2
                    shouts(fighter, 1)
            fighter.m_unpushed = 1
            fighter.pay(RUN_KI)
            if prints >= 2 and fighter.m_ki <= 0:
                time = 0
            time -= 1
            if time <= 0:
                phase = 10
                fighter.m_speed = [0.0] * 3
                fighter.play(slot, index + 2, 0.02)
                fighter.advance()
                fighter.drift()
                continue
            held = fighter.m_turned
            if held & 3:
                way = wrap(way + (RUN_TURNS if held & UP else -RUN_TURNS))
                goes()
            fighter.advance()
            fighter.drift()
            fighter.m_angle = way
            every -= 1
            if every <= 0:
                every, prints = 7, prints + 1
                shoot(fighter, c_print, 0x4B1E00, AT_FEET, hits=hits,
                      pitch=0.0)
        else:
            fighter.advance()
            fighter.drift()
            if fighter.m_action.m_finished:
                fighter.come_to_rest()


def howl(fighter, _heavy):
    """0x22FF40, 0x22FFF0: a super that hits all around, again and again."""
    fighter.face()
    fighter.play(slot_of(fighter, 119), 0, 0.02)
    fighter.m_still = True
    fighter.sound(31, VOICE)
    fighter.keep_safe(13)
    phase = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0:
            if frame >= 8:
                phase = 1
                fighter.spend(80)
                fighter.stop_time('Head')
        elif phase == 1:
            if frame >= 14:
                phase = 2
                shoot(fighter, c_howl, 0x4B1F10, MIDDLE)
                fighter.sound(32, VOICE)
                fighter.sound(3, OWN)
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()


# The blows: how fast, the brake, the part of the motion, when it goes ahead,
# from when to when the next button is awaited, and when that follows
# (0x484A00). Pressed too early nothing follows.
BITES = ((1.2, 0.0, 0, 10, 14, 20, 20, LIGHT),
         (0.7, -0.05, 2, 6, 11, 17, 17, LIGHT),
         (0.7, -0.05, 4, 6, 12, 18, 18, LIGHT),
         (0.5, -0.05, 6, 7, 19, 21, 25, HEAVY),
         (1.0, -0.06, 7, 13, 13, 15, 20, HEAVY))
BITE_TURN, BITTEN = 0.008726646, 'eff/e00/e00326'


def bites(fighter, _heavy):
    """0x233CA0, 0x233DC0: each button in time brings one more blow."""
    slot, place, phase = slot_of(fighter, 89), 0, 0
    fighter.face()
    presses = whistle = None

    def begin():
        nonlocal presses, whistle
        fighter.halt()
        fighter.play(slot, BITES[place][2], 0.02)
        presses, = fighter.expect((BITES[place][7],))
    begin()
    fighter.gain(5)
    while True:
        yield
        fighter.advance()
        fighter.turn(BITE_TURN)
        fighter.drift()
        speed, brake, _part, goes, first, last, follows, _button = BITES[place]
        frame = fighter.m_action.frame
        if phase == 0:
            phase, whistle = 1, c_whistle(fighter)
            continue
        if phase == 1 and frame >= goes:
            phase = 2
            if not place:
                fighter.m_still = True
            x, _y, z = fighter.ahead()
            fighter.m_speed = [speed * x, 0.0, speed * z]
            fighter.m_drag = [brake * x, 0.0, brake * z]
            shouts(fighter, int(place == 4))
            if place < 4:
                whistle.step()
                continue
        if place == 4 and phase == 2:
            if frame >= first:
                phase = 5
                fighter.m_flares.append((BITTEN, list(
                    fighter.m_position), 0))
        elif phase == 2:
            if frame >= first:
                phase = 5 if presses.m_count else 3
        elif phase in (3, 4):
            if phase == 3 and frame >= last:
                phase = 4 if presses.m_count else 5
            if phase != 5 and frame >= follows:
                place, phase = place + 1, 0
                begin()
        elif phase == 5:
            if place or frame >= 30:
                phase = 6
                if not place:
                    fighter.m_still = False
                    fighter.halt()
            if fighter.m_action.m_finished:
                fighter.come_to_rest()
                continue
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()
            continue
        whistle.step()


def pillar_of_fire(fighter, _heavy):
    """0x233860, 0x233980: far ahead, or nearer, by the command."""
    slot, near = slot_of(fighter, 90), fighter.m_specials.which() == 0
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.gain(4)
    burns = False
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if not burns:
            if fighter.m_action.frame >= 24:
                burns = True
                shouts(fighter)
                shoot(fighter, c_fire, 0x4B1F60, 0, scale=0.7,
                      far=50.0 if near else 80.0, look='e11379')
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()



# What Goku shouts in his flurry, and when (0x483268).
FISTS = (8, 30), (24, 30), (39, 31), (83, 22)


def blast_flurry(fighter, _heavy):
    """0x229040, 0x229130: more and more blows."""
    slot, phase, words = slot_of(fighter, 147), 0, list(FISTS)
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.keep_safe(10)
    whistle = None
    while True:
        yield
        fighter.advance()
        fighter.turn(BITE_TURN)
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0:
            phase, whistle = 1, c_whistle(fighter)
            whistle.m_firsts = whistle.m_firsts[1:]
        if phase == 1:
            if frame >= 5:
                phase = 2
                fighter.stop_time('Head')
                fighter.spend(80)
                fighter.sound(27, VOICE)
        elif phase in (2, 3):
            if phase == 2 and frame >= 9:
                phase = 3
                fighter.sound(30, VOICE)
            if fighter.m_action.m_finished:
                phase = 4
                fighter.play(slot, 1, 0.02)
                fighter.advance()
                whistle = c_whistle(fighter)
        else:
            if words and frame >= words[0][0]:
                fighter.sound(words.pop(0)[1], VOICE)
            if fighter.m_action.m_finished:
                fighter.come_to_rest()
                continue
        whistle.step()


# From where one looks at the opponent: how far up and ahead (0x481E70).
TELEPORTS = (30.0, 15.0), (-25.0, 15.0), (0.0, 15.0), (0.0, 30.0)
TELEPORT = 'eff/e01/e01323'


def teleport(fighter, _heavy):
    """0x21AA90, 0x21ABA0: to one of four places by the command."""
    slot, phase = slot_of(fighter, 86), 0
    up, ahead = TELEPORTS[fighter.m_specials.which()]
    fighter.play(slot, 0, 0.17)
    fighter.m_careful = True
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if phase == 0:
            if fighter.m_action.frame >= 12:
                phase = 1
                fighter.m_flares.append((TELEPORT, list(
                    fighter.m_position), 0))
                fighter.sound(
                    23 if fighter.m_moves.m_number == 22 else 2, OWN)
        elif phase == 1:
            if fighter.m_action.m_finished:
                phase = 2
                x, _y, z = (a - b for a, b in zip(
                    fighter.m_last, fighter.m_other.m_last))
                yaw = math.atan2(x, z)
                fighter.m_position = [a + b for a, b in zip(
                    fighter.m_other.m_position, (
                        ahead * math.sin(yaw), up, ahead * math.cos(yaw)))]
                fighter.settle()
                fighter.face()
                fighter.play(slot, 1, 0.17)
        elif fighter.m_action.frame >= 18:
            fighter.m_careful = False
            fighter.come_to_rest()



def free_hands(fighter, buttons):
    """0x2107F0: light is the left hand; each may only have one wave."""
    waves = [shot for shot in fighter.m_out if (
        isinstance(shot, c_guided) and shot.m_state != 'gone')]
    return [button for button in (LIGHT, HEAVY) if buttons & button and all(
        shot.m_button != button for shot in waves)]


def guided_wave(fighter, _heavy):
    """0x210270, 0x210430: out of one hand or both."""
    slot = slot_of(fighter, 64)
    hands = free_hands(fighter, fighter.m_specials.m_used.m_buttons)
    fighter.face()
    fighter.play(slot, 4 if len(hands) > 1 else 2 * (HEAVY in hands), 0.02)
    fighter.gain(3)
    leaves, thrown = 35 if len(hands) > 1 else 25, False
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if not thrown:
            if frame >= leaves:
                thrown, golden = True, fighter.m_super_form
                fighter.m_out = [shot for shot in fighter.m_out if (
                    shot.m_state != 'gone')]
                for button in hands:
                    fighter.m_out.append(shoot(
                        fighter, c_guided, 0x4AECC0 + 72 * golden,
                        LEFT_ARM if button == LIGHT else RIGHT_ARM,
                        (6.5, 0.0, 0.0), 1 + golden, button=button,
                        look='e01301'))
                fighter.sound(1, OWN)
                fighter.sound(18, VOICE)
        elif fighter.m_action.m_finished or frame >= (
                fighter.m_action.length - (
                    1 if fighter.m_stance == GROUND else 6)):
            fighter.come_to_rest()



def kiai(fighter, heavy):
    """0x20FD70, 0x20FEA0"""
    slot, thrown = slot_of(fighter, 63), False
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.gain(4)
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if not thrown:
            if frame >= 28:
                thrown, golden = True, fighter.m_super_form
                shoot(fighter, c_kiai, 0x4AC2A0 + 72 * (heavy + 2 * golden),
                      AT_FEET, level=1 + 2 * golden, heavy=heavy,
                      golden=golden, look='e01300')
                fighter.sound(18, VOICE)
                fighter.sound(40)
        elif fighter.m_action.m_finished or frame >= (
                fighter.m_action.length - (
                    1 if fighter.m_stance == GROUND else 4)):
            fighter.come_to_rest()



# How much before its motion ends one goes on, by stance and strength.
BANG_ENDS, STALK_ENDS = (-2, -1, -4, -3), (59, 60, 57, 58)  # 0x4F82F8


def big_bang(fighter, heavy):
    """0x2108E0, 0x210A40"""
    slot, thrown = slot_of(fighter, 65), False
    ends = BANG_ENDS[heavy + 2 * (fighter.m_stance != GROUND)]
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.gain(2)
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if not thrown:
            if frame >= 20:
                thrown, golden = True, fighter.m_super_form
                record = 0x4AED50 + 144 * (heavy + 2 * golden)
                shoot(fighter, c_big_bang, record, AT_FEET, (0.0, 10.0, 8.0),
                      1 + 2 * golden, burst=RECORDS[record + 72],
                      look='e02302', spin=(10 if heavy else 8, 0, 0))
                fighter.sound(40)
                fighter.sound(18, VOICE)
        elif fighter.m_action.m_finished or frame >= (
                fighter.m_action.length + ends):
            fighter.come_to_rest()


def stalk_energy(fighter, heavy):
    """0x210F20, 0x211060: Krillin has one with other numbers."""
    krillin = fighter.m_moves.m_number == 4
    slot, thrown = slot_of(fighter, 66), False
    ends = 999 if krillin else STALK_ENDS[
        heavy + 2 * (fighter.m_stance != GROUND)]
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.gain(3)
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if not thrown:
            if frame >= (29 if krillin else 24):
                thrown, golden = True, fighter.m_super_form
                look = 'e04314' if krillin else 'e02303'
                shoot(fighter, c_stalks, (
                    0x4AF0B0 if krillin else 0x4AEF90) + 72 * (
                        heavy + 2 * golden), AT_FEET, (0.0, 10.0, 20.0),
                    1 + golden, heavy=heavy, look=look, light=model(look))
                fighter.sound(*(33, OWN) if krillin else (52,))
                fighter.sound(23 if krillin else 11, VOICE)
        elif fighter.m_action.m_finished or frame >= ends:
            fighter.come_to_rest()




# How long the last flash goes on, and until which frame (0x228430).
FINAL_LASTS, FINAL_END, FLASH_EACH = 70, 84, 8


def last_flash(fighter, _heavy):
    """0x228330, 0x228500: rays one after the other; pressing brings more."""
    slot, phase, left = slot_of(fighter, 145), 0, FINAL_LASTS
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.keep_safe(20)
    presses, = fighter.expect((LIGHT | HEAVY,) * 99)    # also while it waits
    used, wait, fired, pitch, ends = 0, 0.0, 0, 0.0, 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame, golden = fighter.m_action.frame, fighter.m_super_form
        data = RECORDS[0x4AD400 + 72 * golden]
        if phase == 0:
            if frame >= 5:
                phase = 2
                fighter.spend(cost_of(145))
                fighter.stop_time('Head')
                fighter.sound(25, VOICE)
            continue
        if phase == 2:
            if fighter.m_action.m_index != 1:
                continue
            phase = 3
            pitch = steep(fighter.m_position, fighter.m_other.m_position)
        elif phase in (3, 4):
            if phase == 3:
                left -= 1
                if left <= 0:
                    phase = 4
                    if fighter.m_other.m_state == HIT:
                        fighter.sound(24, VOICE)
            if presses.m_count > used:
                used, wait = used + 1, wait - 1
            wait -= 1
            if wait <= 0:
                wait += FLASH_EACH
                ray = shoot(
                    fighter, c_ray, 0x4AD400 + 72 * golden, RIGHT_HAND,
                    level=1 + 2 * golden + (fired > 0), look='e02340')
                ray.m_pitch, ray.m_aims = pitch, False
                fired += 1
                fighter.sound(0, OWN)
            if frame >= FINAL_END:
                phase += 1
                ends = fighter.m_action.length - (
                    1 if fighter.m_stance == GROUND else 3)
        elif fighter.m_action.m_finished or frame >= ends:
            fighter.come_to_rest()
        held = fighter.m_seen[0][1]
        if held & 3:
            fighter.m_angle = wrap(fighter.m_angle + data.m_steers * (
                1 if held & 1 else -1))




# Where one dashes by the directions, a button held or not: how steep, and
# how far aside (0x4829F0, 0x4C1C40).
SIDES = {8: 0, 9: 45, 1: 90, 5: 135, 4: 180, 6: 225, 2: 270, 10: 315}
STEEPS = {8: (0, 0), 9: (-45, 0), 1: (-90, 0), 5: (-45, 180), 4: (0, 180),
          6: (45, 180), 2: (90, 0), 10: (45, 0)}
ENDIVES, DIVE, DIVE_SPEED = (3, 7, 11), 30, 3.0


def endive(fighter, _heavy):
    """0x222220, 0x2223F0: three dashes in a light, each where one wants."""
    number, slot = fighter.m_moves.m_number, slot_of(fighter, 135)
    phase = part = time = again = used = 0
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.m_careful = True
    fighter.keep_safe(13)
    presses, = fighter.expect((LIGHT | HEAVY,) * 99)

    def follows():
        nonlocal phase, part
        phase, part = phase + 1, part + 1
        fighter.play(slot, part, 0.02)
    while True:
        yield
        fighter.advance()
        if phase == 0:
            if fighter.m_action.frame >= 5:
                phase = 1
                fighter.stop_time('Head')
                fighter.spend(80)
                if number == 22:
                    fighter.sound(13, VOICE)
                else:
                    says(fighter, 11)
            continue
        if phase in (1, 5, 9):
            if phase > 1:
                fighter.m_tumble, fighter.m_angle = aim(fighter)
            phase += 1
        if phase in (2, 6, 10):
            if fighter.m_action.frame < 11:
                continue
            phase, time, again = phase + 1, 0, 0
            pitch, yaw = aim(fighter)
            near, far = fighter.m_seen[0]
            if near & (LIGHT | HEAVY):
                if far & 0xF in SIDES:
                    pitch, yaw = 0.0, yaw + math.radians(SIDES[far & 0xF])
            elif near & 0xF in STEEPS:
                steep_, side = STEEPS[near & 0xF]
                pitch, yaw = math.radians(steep_), yaw + math.radians(side)
            fighter.m_angle, fighter.m_tumble = wrap(yaw), pitch
            along(fighter, pitch, DIVE_SPEED, 0.0)
            fighter.m_worn = c_worn(fighter, 'e02372')
            presses, = fighter.expect((LIGHT | HEAVY,) * 99)
            used = 0
            fighter.sound(53)
            if number == 29 and phase in (7, 11):
                fighter.sound(21 if phase == 7 else 22, VOICE)
        elif phase in ENDIVES:
            if phase == 11:
                if presses.m_count > used:
                    used, again = used + 1, again + 1 + (number == 29)
                again += 1
                if again >= 5:
                    again = 0
                    fighter.m_hit, fighter.m_struck = 0, False
            fighter.m_unpushed = 1
            fighter.drift()
            fighter.m_worn.step()
            time += 1
            if time >= DIVE:
                if phase == 11:
                    fighter.m_tumble = 0.0
                follows()
                fighter.m_worn = None
                fighter.halt()
        elif fighter.m_action.m_finished:
            if phase == 12:
                fighter.face()
                fighter.come_to_rest()
            else:
                follows()




SPIRIT_TURN = 0.2094395                 # in a frame, to throw it


def spirit_bomb(fighter, heavy):
    """0x221350, 0x2214E0: grows until the button is let go."""
    slot, button = slot_of(fighter, 133), HEAVY if heavy else LIGHT
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.keep_safe(18)
    phase, ball, wanted, patience = 0, None, 0.0, 180
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0:
            if frame >= 16:
                phase = 1
                fighter.spend(240)
                fighter.stop_time('Head')
                fighter.sound(29, VOICE)
        elif phase == 1:
            if frame >= 17:
                phase = 10
                fighter.m_next = lambda: 18 if (    # 0x221B70: runs away
                    fighter._dash() == 18) else None
                ball = shoot(
                    fighter, c_spirit, 0x4B0560, AT_FEET, (0.0, 18.0, 0.0), 2,
                    golden=fighter.m_super_form,
                    hovers=fighter.m_stance == HOVERING, look='e01370',
                    records=(RECORDS[0x4B05A8], RECORDS[0x4B05F0]))
        elif phase in (10, 11):
            if phase == 10 and fighter.m_action.m_finished:
                phase = 11
                fighter.play(slot, 1, 0.17)
            holds = ball.m_state != 'gone'
            if fighter.m_computer is not None:
                patience -= 1
                holds = holds and patience > 0
            elif not fighter.m_seen[0][0] & button:
                holds = False
            if holds and ball.m_power < ball.MOST:
                continue
            phase, ball.m_grows, fighter.m_next = 20, False, None
            fighter.play(slot, 2, 0.17)
            wanted = fighter.m_angle if ball.m_state == 'gone' or (
                ball.m_place is None) else ball.aim()
        else:
            if phase == 20:
                off = wrap(wanted - fighter.m_angle)
                if abs(off) <= SPIRIT_TURN:
                    phase, fighter.m_angle = 21, wanted
                else:
                    fighter.m_angle = wrap(fighter.m_angle + math.copysign(
                        SPIRIT_TURN, off))
            if phase == 21 and frame >= 15:
                phase = 30
                if ball.m_state != 'gone':
                    ball.throw()
                fighter.sound(20, VOICE)
            if fighter.m_action.m_finished:
                fighter.come_to_rest()




# Until when it goes on (0x480F00), by stance and strength.
CALL_ENDS, SPIRAL_ENDS = (50, 52, 48, 50), (67, 72, 64, 69)
# Voice and sound of the ball, and of its call; the last are those of 30.
CALLS = ((20, 28), (10, 27)), ((19, 26), (20, 25))


def _calls(fighter, again):
    voice, sound = CALLS[fighter.m_moves.m_number == 30][again]
    fighter.sound(voice, VOICE)
    fighter.sound(sound, OWN)


def called_ball(fighter, heavy):
    """0x213180, 0x213320: one ball, which the same move calls back."""
    slot, up = slot_of(fighter, 69), fighter.m_stance != GROUND
    ball, wide = fighter.m_ball, fighter.m_moves.m_number == 30
    again, called = ball is not None and ball.m_state != 'gone', False
    fighter.face()
    fighter.play(slot, 3 if again else int(heavy), 0.02)
    fighter.gain(3)
    thrown = None
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if again:
            if not called:
                if frame >= 2:
                    called = True
                    if fighter.m_ball.m_state != 'gone':
                        fighter.m_ball.call()
                    _calls(fighter, 1)
            elif frame >= 22:
                fighter.come_to_rest()
        elif thrown is None:
            if frame >= 14:
                thrown = fighter.m_ball = shoot(
                    fighter, c_called, 0x4AF340 + 72 * (
                        heavy + 2 * wide), RIGHT_HAND, look='e03306',
                    eager=wide, heavy=heavy)
                _calls(fighter, 0)
        elif fighter.m_action.m_finished or (
                frame >= CALL_ENDS[2 * up + heavy]):
            fighter.come_to_rest()


def spiral(fighter, heavy):
    """0x2139B0, 0x213B10"""
    slot, up, thrown = slot_of(fighter, 70), fighter.m_stance != GROUND, False
    fighter.face()
    fighter.play(slot, int(heavy), 0.02)
    fighter.gain(2)
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if not thrown:
            if frame >= 27:
                thrown = True
                shoot(fighter, c_shot, 0x4AF650 + 72 * heavy, HEAD, (
                    2.3, -2.0, 0.0), look='e03307')
                fighter.sound(31, OWN)
                fighter.sound(18, VOICE)
        elif fighter.m_action.m_finished or (
                frame >= SPIRAL_ENDS[2 * up + heavy]):
            fighter.come_to_rest()




# 0x482B20: the punches, how the opponent takes them and where they flash.
PUNCHES = 11, 12, 13, 14, 15, 16, 15
TAKES = 150, 151, 151, 153, 154, 154
GIANT_FISTS = 'LHand', 'RFoot', 'RShin', 'LFoot', 'LHand', 'RHand', 'LHand'
HARDEST, HARDER, PUNCHES_FOR = 4.2, 0.15, 85
# How much larger, by the finish, and the frames of the last one (0x482EC0).
GIANTS, BREATHS = (1.0, 1.5, 2.0), ((19, 22), (35, 39), (75, 86))
# Voices of 3 and of 30, and the sound of the breath.
TAKEN = 44                              # a blow, on the guard
GIANT_SAYS = ((26, 14, 10, 24, 25, 30), (22, 23, 17, 24, 17, 28))


class c_giant:
    """0x223A30 to 0x225440: many punches, and then he grows."""

    def __init__(self, fighter):
        self.m_fighter, self.m_got = fighter, False
        self.m_slot = slot_of(fighter, 137)
        self.m_says = GIANT_SAYS[fighter.m_moves.m_number == 30]

    def take(self, two):
        """0x223A30"""
        me = self.m_fighter
        self.m_got, me.m_touch, me.m_tumble = True, None, 0.0
        me._lands_first()
        me.m_specials.reset()
        self.m_grip = grip = c_grip(me)
        grip.m_slot, grip.m_spins = self.m_slot, True
        me.face()
        x, _y, z = me.ahead()
        far = 8.5 * me.m_moves.m_size
        two.m_position = [me.m_position[0] + x * far, me.m_position[1],
                          me.m_position[2] + z * far]
        two.face()
        two.enter(HELD)
        grip.mine(PUNCHES[0], 0.02)
        two.play(151, 0, 0.17)
        two.advance()
        grip.careful(True, True)
        me.sound(self.m_says[1], VOICE)
        me.m_news.append(('film', 6 + me.m_mirrored))       # 0x22595C
        self.m_presses, = me.expect((LIGHT | HEAVY,) * 9)   # 0x4F83A0

    def frames(self, speed=1.0, held=False):
        """One more frame of both, and which of the motion it is."""
        me, grip = self.m_fighter, self.m_grip
        it = grip.m_it
        me.advance(speed)
        grip.drift(me)
        if grip.m_held:
            it.advance()
            grip.drift(it, False)
            if held:
                self.lifts()
            grip.keep()
        grip.guard()
        return grip.frame()

    def lifts(self):
        """0x225520: the chest of the other one in his right hand."""
        me, it = self.m_fighter, self.m_grip.m_it
        size = me.m_grown * me.m_moves.m_size
        it.m_rising = True
        hand = me.reach(me, 'RHand', (0.0, 0.0, 0.0))
        chest = me.reach(it, 'Chest', (0.0, 0.0, 0.0))
        x, _y, z = me.ahead()
        it.m_position = [a - b + c + size * d for a, b, c, d in zip(
            it.m_position, chest, hand, (0.8 * x, 0.6, 0.8 * z))]

    def hits(self, index, bone, one):
        """The blow, with its sound and its flash."""
        me, grip = self.m_fighter, self.m_grip
        hit = me.motion_hits()[index]
        me.spark(hit.m_spark, me.reach(one, bone, (0.0, 0.0, 0.0)))
        grip.m_it.struck(hit.m_sound)
        grip.hurt(index, me.motion_hits())

    def punches(self):
        """0x223EA0"""
        me, grip = self.m_fighter, self.m_grip
        it, power, time, which, done = grip.m_it, 1.0, 0, 0, 0
        phase = 0
        while True:
            yield
            frame = self.frames(power if phase < 10 else 1.0)
            time += 1
            if phase == 0:
                more = self.m_presses.m_count
                if me.m_computer is not None:
                    skill = it.m_rating.m_skill if it.m_rating else 0
                    more = skill >= 20 or skill >= 10 and not time % 4
                if more:
                    power = min(HARDEST, power + HARDER)
                    self.m_presses.m_count = max(
                        0, self.m_presses.m_count - 1)
                hits = me.motion_hits()
                if done < len(hits) and frame >= hits[done].m_first:
                    it.play(TAKES[hits[done].m_kind % 6], 0, 0.0)
                    self.hits(done, GIANT_FISTS[which], me)
                    done += 1
                if not me.m_action.m_finished:
                    continue
                if time < PUNCHES_FOR:
                    which, done = (which + 1) % 7, 0
                    me.play(self.m_slot, PUNCHES[which], 0.02)
                    continue
                phase = 10
                grip.mine(3, 0.02, False)
                grip.its(4, 0.02, False)
            elif frame >= 18:
                me.sound(42)
                it.m_rising = me.m_rising = False
                me.m_news.append(('film', 8 + me.m_mirrored))
                return 0 if power < 3 else 1 if power < HARDEST else 2

    def finishes(self, which):
        """0x224390, 0x2248B0, 0x224E20"""
        me, grip, says = self.m_fighter, self.m_grip, self.m_says
        phase, breath, more = 0, 0, GIANTS[which]
        while True:
            yield
            frame = self.frames(held=which > 0 or phase < 20)
            if phase == 0:
                if frame >= 33:
                    phase = 10
            elif phase == 10:
                if me.m_action.m_finished:
                    phase = 11
                    me.m_news.append(('film', 10 + which))  # 0x225A64
                    grip.mine(5 + 2 * which, advance=False)
                    grip.its(6 + 2 * which, advance=False)
                    me.m_rising = False
                else:
                    me.m_grown += more / 50
            elif phase == 11 and which == 2:        # 0x2250A0
                begins, ends = BREATHS[breath]
                if frame == begins:
                    me.makes(ANGRY, 0.5, 3.0, 0.5)
                if breath == 2 and frame == begins - 15:
                    me.sound(says[3], VOICE)
                if frame >= ends:
                    breath += 1
                    self.hits(breath > 2, 'Chest', grip.m_it)
                    self.shouts(breath > 2)
                    if breath > 2:
                        phase = 21
                        self.throws()
                    else:
                        me.sound(says[4], VOICE)
            elif phase == 11:
                if which and frame >= 20:
                    phase = 12
                    me.sound(says[3], VOICE)
                elif not which and frame >= 39:
                    phase = 21
                    self.hits(0, 'LHand', me)
                    me.sound(says[2], VOICE)
                    self.throws()
            elif phase == 12:
                if frame == 35:
                    me.makes(ANGRY, 0.5, 2.5, 1.0)
                if frame >= 42:
                    phase = 21
                    self.hits(0, 'Chest', grip.m_it)
                    self.shouts(0)
                    self.throws()
            elif phase == 21:
                if me.m_action.m_finished:
                    phase = 30
                    grip.mine(17, 0.17, False)
            elif phase == 30:
                smaller = me.m_grown - more / 25
                if smaller > 1:
                    me.m_grown = smaller
                else:
                    me.play(self.m_slot, 18, 0.02)
                    me.m_news.append(('cut',))
                    me.come_to_rest()

    def shouts(self, large):
        """0x2256E0"""
        me = self.m_fighter
        shoot(me, c_shouted, 0x4ACE30 + 72 * large, HEAD, (0.0, -1.5, 0.0),
              0, look='e03253', pitch=math.pi / 6, spin=20)
        me.sound(self.m_says[5], OWN)

    def throws(self):
        """0x1CB7C0: fast and down, and up again from the floor."""
        me, it = self.m_fighter, self.m_grip.m_it
        self.m_grip.release()
        it.m_careful = it.m_rising = False
        x, _y, z = me.ahead()
        it.m_speed, it.m_pull = [5.0 * x, -3.0, 5.0 * z], [0.0, -0.11, 0.0]
        it.m_drag = [0.0] * 3
        it.play(158, 0, 0.02)
        it.advance()
        it.enter(HIT, (THROWN, BOUNCES, 0))
        it.keep_safe(240)


def giant(fighter, _heavy):
    """0x223560, 0x223BF0: flies at the opponent and takes it."""
    arms = c_giant(fighter)
    fighter.face()
    fighter.play(arms.m_slot, 0, 0.02)
    fighter.sound(arms.m_says[0], VOICE)
    fighter.keep_safe(10)
    phase = time = 0

    def touches():
        """0x223920: takes hold, but not of who blocks or hits as well."""
        two = fighter.m_other
        if fighter.m_met or two.m_state == TAKEN:
            stops()
        else:
            arms.take(two)
    fighter.m_touch = touches

    def stops():
        """0x223E00"""
        nonlocal phase
        phase, fighter.m_touch = 30, None
        fighter.halt()
        fighter.m_tumble, fighter.m_careful = 0.0, False
        fighter.play(arms.m_slot, 2, 0.0)
    while True:
        yield
        if arms.m_got:
            break
        fighter.advance()
        fighter.drift()
        time += 1
        if phase == 0:
            if fighter.m_action.frame >= 3:
                phase = 1
                fighter.spend(240)
                fighter.stop_time('Head')
        elif phase == 1:
            phase = 2
            pitch, fighter.m_angle = aim(fighter)
            fighter.m_tumble, fighter.m_careful = pitch, True
            along(fighter, pitch, 3.5, 0.0)
            fighter.play(arms.m_slot, 1, 0.0)
            fighter.sound(8)
        elif phase == 2:
            if time >= 60:
                stops()
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()
    which = yield from _begun(arms.punches())
    yield from arms.finishes(which)


def _begun(script):
    """The frame in which it takes hold is the first one already."""
    next(script)
    return (yield from script)




def solar_flare(fighter, _heavy):
    """0x226C70, 0x226D90: a light that dazzles."""
    slot, phase = slot_of(fighter, 141), 0
    cell = fighter.m_moves.m_number == 22
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.keep_safe(17)
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0:
            if frame >= 5:
                phase = 1
                fighter.sound(13 if cell else 27, VOICE)
                fighter.stop_time('Head')
                fighter.spend(80)
        elif phase == 1:
            if frame >= 13:
                phase = 2
                fighter.m_flares.append(('eff/e04/e04378', fighter.reach(
                    fighter, 'Head', (0.0, 5.0, -3.5)), 0))
                fighter.sound(28 if cell else 34, OWN)
                if not cell:
                    fighter.sound(28, VOICE)
        elif phase == 2:
            if frame >= 27:
                phase = 20
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()


WAITS_FOR = 39                          # frames, for a blow
COMES_DOWN, FALLING = 11, 35            # states


def swoop(fighter, _heavy):
    """0x215960, 0x215A70: who hits him finds him gone, and above."""
    slot, phase, time = slot_of(fighter, 78), 0, 0
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.gain(1)

    def above(up):
        two = fighter.m_other
        x, y, z = two.m_position
        ahead, _up, side = two.ahead()
        fighter.m_position = [x + 0.2 * ahead, y + up, z + 0.2 * side]
        fighter.settle()
    while True:
        yield
        if phase == 30 and fighter.m_landed:        # it hit: off again
            phase = 40
            fighter.play(slot, 4, 0.0)
            x, _y, z = fighter.ahead()
            fighter.m_speed = [-0.7 * x, 1.2, -0.7 * z]
            fighter.m_pull = [0.0, -0.07, 0.0]
            fighter.m_drag = [0.005 * x, 0.0, 0.005 * z]
            fighter.m_careful = True
        fighter.advance()
        fighter.drift()
        if phase == 0:
            if fighter.m_action.frame >= 5:
                phase = 10
                fighter.makes(TEASES, 0.5)
        elif phase in (10, 11):
            if phase == 10 and fighter.m_action.m_finished:
                phase = 11
                fighter.play(slot, 1, 0.02)
                fighter.advance()
                fighter.sound(24, VOICE)
            if fighter.m_parried:                   # 0x216130
                phase, time, fighter.m_parried = 20, 0, False
                fighter.keep_safe(11)
                shoot(fighter, c_left_behind, 0x4B0010, AT_FEET)
                fighter.sound(29, OWN)
            elif phase == 11 and fighter.m_action.frame >= WAITS_FOR:
                phase = 15
                fighter.makes(RESTS, 2.0)
                fighter.play(slot, 2, 0.02)
                fighter.advance()
        elif phase == 15:
            if fighter.m_action.m_finished:
                fighter.come_to_rest()
        elif phase in (20, 22):
            time += 1
            fighter.m_unseen = True
            if phase == 20 and time >= 2:
                phase = 22
                above(40)
            elif phase == 22 and time >= 9:
                phase, fighter.m_unseen = 30, False
                fighter.m_landed = False
                above(35)
                fighter.m_speed = [0.0, -7.0, 0.0]
                fighter.play(slot, 3, 0.02)
                fighter.advance()
                fighter.sound(25, VOICE)
                fighter.m_careful = False
        elif phase == 30:
            if fighter.m_grounded:
                fighter.enter(COMES_DOWN)
        elif fighter.m_action.m_finished:
            fighter.m_careful = False
            fighter.enter(FALLING)




def charged_ball(fighter, heavy):
    """0x1FFFE0, 0x200150: faster the longer it is held; may be set off."""
    slot, button = slot_of(fighter, 19), HEAVY if heavy else LIGHT
    first, phase, power, ball = 4 * heavy, 0, 0, None
    voices = (17, 9) if fighter.m_moves.m_number == 5 else (None, 22)
    fighter.face()
    fighter.play(slot, first, 0.02)
    fighter.gain(4)
    if voices[0] is not None:
        fighter.sound(voices[0], VOICE)
    while True:
        yield
        fighter.advance()
        fighter.drift()
        over = fighter.m_action.m_finished
        if phase == 0:
            if over:
                phase = 1
                fighter.sound(57)
                fighter.play(slot, first + 1, 0.02)
        elif phase == 1:
            if fighter.m_seen[0][0] & button and not over:
                power += 1
            else:
                phase = 10
                fighter.face()
                fighter.sound(voices[1], VOICE)
                fighter.play(slot, first + 2, 0.02)
        elif phase == 10:
            if fighter.m_action.frame >= 9:
                phase, golden = 30, fighter.m_super_form
                ball = shoot(
                    fighter, c_charged, 0x4AE2A0 + 72 * (heavy + 2 * golden),
                    LEFT_HAND, level=1 + 2 * golden, look='e05256', spin=(
                        10.0, 0.0, 0.0), power=power, burst=RECORDS[
                            0x4ABEF0 + 72 * heavy])
                fighter.sound(40)
        else:
            if fighter.pressed(LIGHT | HEAVY):
                ball.m_told = True
            if over:
                fighter.come_to_rest()


# How each ball of a volley bends (0x481400), and where it leaves.
BOWS = 0.0698, -0.0698, 0.0611, -0.0611, 0.0541, -0.0541, 0.0489, -0.0489
BOW_SIDES = ((-8.0, 0.0, 5.0), -15), ((8.0, 0.0, 5.0), 15)


def bowed_volley(fighter, heavy):
    """0x214870, 0x214A30: six from both sides, or eight."""
    slot, golden = slot_of(fighter, 72), fighter.m_super_form
    most, phase, thrown, waits = 8 if golden else 6, 0, 0, 4
    hits = None                                     # those of the first
    fighter.face()
    fighter.play(slot, int(heavy), 0.02)
    fighter.gain(3)
    x, y, z = fighter.m_other.m_last
    goal = x, y - fighter.m_other.m_moves.m_height + 10, z

    def throws():
        """0x214D60"""
        nonlocal thrown, hits
        hits = fighter.hits() if hits is None else hits
        place, turn = BOW_SIDES[thrown & 1]
        faster = 1.4 if fighter.holds(AHEAD) else 0.6 if (
            fighter.holds(BACK)) else 1.0
        level = (3 if golden else 1) if thrown < 2 else 5 if golden else 2
        shoot(fighter, c_bent, 0x4AF6F0 + 72 * (heavy + 2 * golden), MIDDLE,
              place, level, hits, turn=math.radians(turn), look='e05309',
              bend=BOWS[thrown], goal=goal, faster=faster)
        fighter.sound(31)
        thrown += 1
    while True:
        yield
        fighter.advance()
        fighter.drift()
        action = fighter.m_action
        if phase == 0:
            if action.frame >= 14:
                phase = 1
                throws()
                fighter.sound(16, VOICE)
        elif phase == 1:
            if action.m_finished:
                phase = 50
                fighter.play(slot, 4 if golden else 2, 0.02)
        elif phase in (50, 51):
            if action.frame >= waits:
                throws()
                phase, waits = phase + 1, 13 if phase == 50 else 4
                if phase == 52 and thrown >= most - 1:
                    phase = 10
        elif phase == 52:
            if action.frame < waits:
                phase = 50
        elif phase == 10:
            if action.m_changed:
                phase = 30
                fighter.play(slot, 6 + 2 * heavy, 0.02)
        elif phase == 30:
            if action.frame >= 4:
                phase = 31
                throws()
        elif action.m_finished:
            fighter.come_to_rest()




class c_presses_of:
    """A command that is looked for while a move goes on (0x1CD830)."""

    def __init__(self, fighter, row):
        self.m_fighter, self.m_command = fighter, c_command(row)
        fighter.m_presses = [self]

    def step(self, _seen):
        self.m_command.step(self.m_fighter.m_specials.m_pad)

    def done(self):
        return bool(self.m_command.m_buttons)


def takes(fighter, slot, mine, its, far, safe=True):
    """What the hits of three moves do: hold it in front (0x30D180)."""
    two = fighter.m_other
    fighter.m_clutch = None
    fighter.face()
    grip = c_grip(fighter)
    grip.m_slot = slot
    x, _y, z = fighter.ahead()
    if far:
        two.m_position = [
            fighter.m_position[0] + x * far, fighter.m_position[1],
            fighter.m_position[2] + z * far]
    two.halt()
    two.enter(HELD)
    two.face()
    grip.mine(mine, 0.02, False)
    grip.its(its, 0.02, False)
    grip.careful(True, True)
    if safe:
        grip.guard()
    fighter.m_news.append(('film', 6 + fighter.m_mirrored))
    return grip


# 0x481AC0: how each of two blows of the volley of kicks goes.
KICKED_UP = 16, -85, 2.0, -0.05
KICKED_DOWN = 8, 90, 8.0, -0.1
ENDS_HARDER = 0, 1, UP, DOWN, LIGHT | HEAVY     # 0x481B10


def kicked(fighter, pitch, speed, pull):
    """0x218810"""
    two, pitch = fighter.m_other, math.radians(pitch)
    x, _y, z = fighter.ahead()
    flat = speed * math.cos(pitch)
    two.m_speed = [flat * x, -speed * math.sin(pitch), flat * z]
    two.m_pull = [0.0, pull, 0.0]


def juggle(fighter, heavy):
    """0x217A80, 0x217CD0: up, after it and down; harder with a command."""
    slot, grip = slot_of(fighter, 83), None
    fighter.face()
    fighter.play(slot, int(heavy), 0.02)
    more = c_presses_of(fighter, ENDS_HARDER)

    def take(two):
        """0x218B00"""
        nonlocal grip
        grip = takes(fighter, slot, 3, 2, 9 * fighter.m_moves.m_size)
        fighter.m_keeps_view = True
        fighter.sound(42)
        fighter.sound(13, VOICE)
    fighter.m_clutch = take
    while grip is None:
        yield
        if grip is not None:
            break
        fighter.advance()
        fighter.drift()
        if fighter.m_action.m_finished:
            fighter.come_to_rest()
    phase, two = 0, fighter.m_other

    def goes(floor=False):
        two.advance()
        two.drift(floor)
        if not floor:
            grip.keep()
        two.m_unpushed = 1
    while True:
        fighter.advance()
        fighter.drift()
        fighter.m_unpushed = 1
        fighter.keep_safe()
        two.keep_safe()
        frame = fighter.m_action.frame
        if phase == 0:
            goes()
            if frame >= KICKED_UP[0]:
                phase = 1
                kicked(fighter, *KICKED_UP[1:])
                two.m_angle = fighter.m_angle
                two.turn_round()
                grip.hurt(0, fighter.motion_hits())
                fighter.sound(17)
                fighter.spark(9, two.m_position)
        elif phase == 1:
            goes(True)
            if frame >= 25:                         # 0x4F8334
                phase = 2
                x, _y, z = two.ahead()
                a, b, c = two.m_position
                fighter.m_position = [a - 25 * x, b, c - 25 * z]
                fighter.settle()
                fighter.m_position[1] = b + 30
                fighter.m_angle = two.m_angle
                fighter.play(slot, 6, 0.0)
                fighter.advance()
                fighter.sound(23, OWN)
        elif phase == 2:
            goes(True)
            if fighter.m_action.m_finished:
                phase = 3
                two.halt()
                two.m_angle = fighter.m_angle
                two.turn_round()
                fighter.m_position = list(two.m_position)
                fighter.settle()
                fighter.play(slot, 8, 0.0)
                fighter.advance()
                fighter.drift()
                grip.its(7, 0.0, False)
                goes()
                fighter.m_news.append(('film', 8 + fighter.m_mirrored))
        elif phase == 3:
            goes()
            if frame >= KICKED_DOWN[0]:
                phase = 4
                fighter.sound(27, OWN)
                hits, harder = fighter.motion_hits(), more.done() or (
                    fighter.m_computer is not None)
                grip.hurt(harder, hits)
                if harder:
                    fighter.sound(19, VOICE)
                fighter.spark(hits[harder].m_spark, two.m_position)
                fighter.shake(2, 3.0)               # 0x2D5220
                fighter.m_news.append(('slow', 30))
        elif phase == 4:
            goes()
            if fighter.m_action.m_finished:
                kicked(fighter, *KICKED_DOWN[1:])
                two.m_careful = two.m_rising = False
                two.enter(HIT, (THROWN, 19, 0))
                two.keep_safe(300)
                fighter.m_news.append(('cut',))
                fighter.enter(FALLING)
                fighter.play(736, 2, 0.8)
        yield


def finishing_burst(fighter, heavy):
    """0x227190, 0x227320: a kick up, and a blast from below."""
    slot, grip, humming = slot_of(fighter, 143), None, False
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.keep_safe(11)
    fighter.m_keeps_view = True
    phase = 0

    def take(_two):
        """0x227BC0"""
        nonlocal grip
        grip = takes(fighter, slot, 2, 1, 9, False)
        grip.m_spins = True
        grip.m_it.m_rising = True
        fighter.sound(42)
    fighter.m_clutch = take
    while grip is None:
        yield
        if grip is not None:
            break
        fighter.advance()
        fighter.drift()
        if phase == 0:
            if fighter.m_action.frame >= 7:
                phase = 1
                fighter.spend(240)
                fighter.stop_time('Head')
                fighter.sound(29, VOICE)
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()
    two, phase, time, swings = fighter.m_other, 2, 0, [30, 70]
    still = False
    while True:
        fighter.advance()
        fighter.drift()
        fighter.m_unpushed = two.m_unpushed = 1
        if phase == 2:
            frame = fighter.m_action.frame
            two.advance()
            two.drift(False)
            grip.keep()
            two.spin()
            if swings and frame >= swings[0]:
                fighter.sound(43)
                del swings[0]
            if fighter.m_action.m_finished:
                phase = 3
                fighter.play(slot, 3, 0.02)
                still = fighter.m_still = True
                two.m_careful = two.m_rising = False
            if not humming and two.m_action.m_finished:
                humming = True
                two.halt()
                two.m_speed, two.m_pull = [0.0, 1.35, 0.0], [0.0, -0.04, 0.0]
                fighter.sound(57, OWN)
                fighter.sound(30, VOICE)
            fighter.keep_safe()
            two.keep_safe()
        elif phase == 3:
            two.advance()
            two.drift()
            fighter.keep_safe()
            if still:
                still, fighter.m_still = False, True
            if time >= 11:
                phase, still = 4, True
                golden = fighter.m_super_form
                shoot(fighter, c_column, 0x4ACEF0 + 72 * (heavy + 2 * golden),
                      AT_FEET, level=1 + 2 * golden, look='e12349')
                fighter.sound(58)
            time += 1
        elif phase == 4:
            if time >= 86:
                phase = 5
                fighter.play(slot, 4, 0.02)
                fighter.m_still = True
            time += 1
        else:
            if still:
                still, fighter.m_still = False, True
            if fighter.m_action.m_finished:
                fighter.m_news.append(('cut',))
                if two.m_state == HELD:             # 0x2278E0
                    two.m_careful = two.m_rising = False
                    two.settle()
                    two.enter(FALLING if not two.m_grounded else 0)
                fighter.come_to_rest()
        yield


def cage(fighter, _heavy):
    """0x211A20, 0x211CA0: caught in a ball, and thrown down in it."""
    slot, grip = slot_of(fighter, 68), None
    fighter.face()
    fighter.play(slot, 0, 0.02)
    ball = fighter.m_worn = c_cage(fighter, 'e09305')
    phase = 0

    def take(two):
        """0x212D30"""
        nonlocal grip
        grip = takes(fighter, slot, 2, 4, 0)
        fighter.advance()
        two.advance()
        ball.m_large = 0.4
        ball.closes(two)
        two.m_worn, fighter.m_worn = ball, None
        two.m_careful = False
        fighter.sound(68)
        says(fighter, 13)
    fighter.m_clutch = take
    while grip is None:
        yield
        if grip is not None:
            break
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0 and frame >= 7:
            phase = 1
            fighter.sound(1, OWN)
        if phase == 1:
            ball.m_large = min(0.4, ball.m_large + 0.4 / 3)
            phase += ball.m_large >= 0.4
        elif phase == 2:
            phase += frame >= 15
        elif phase == 3:
            ball.m_large = max(0.0, ball.m_large - 1 / 30)
            phase += not ball.m_large
        elif phase == 4 and fighter.m_action.m_finished:
            fighter.come_to_rest()
    two = fighter.m_other
    x, _y, z = fighter.distance()
    apart, phase, time, holds = math.hypot(x, z), 0, 0, True

    def place():
        x, _y, z = fighter.ahead()
        return [fighter.m_position[0] + x * apart, two.m_position[1],
                fighter.m_position[2] + z * apart]
    while True:
        fighter.advance()
        fighter.drift()
        fighter.m_unpushed = 1
        fighter.keep_safe()
        if holds:
            two.advance()
            two.drift(False)
            two.m_unpushed = 1
            two.keep_safe()
        frame = fighter.m_action.frame
        if 1 < phase < 5:
            ball.turn()
        if phase in (0, 1):
            if phase == 0:
                two.m_tint.begin(4, IN_A_BALL, 10.0)
            phase = 1
            if apart < 15:
                apart = min(15.0, apart + 0.5)
                two.m_position = place()
                two.m_position[1] = fighter.m_position[1]
            ball.m_large = min(1.0, ball.m_large + 0.06)
            if frame >= 34:
                phase = 2
                fighter.m_speed, two.m_speed = [0.0, 1.5, 0.0], [
                    0.0, 1.5, 0.0]
                grip.careful(True, True)
        elif phase == 2:
            held = fighter.m_seen[0][1] & (UP | DOWN)
            if held:                                # 0x2125E0
                x, _y, z = fighter.distance()
                fighter.turn_by(math.radians(-3 if held & DOWN else 3))
                apart = math.hypot(x, z)
                two.m_position = place()
                two.face()
            time += 1
            if time >= 60:
                phase = 3
                fighter.m_pull, two.m_pull = [0.0, -0.1, 0.0], [
                    0.0, -0.1, 0.0]
        elif phase == 3:
            if fighter.m_speed[1] <= 0:
                phase = 4
                for one in (fighter, two):
                    one.m_speed, one.m_pull = [0.0] * 3, [0.0] * 3
                fighter.play(slot, 3, 0.17)
        elif phase == 4:
            if frame >= 30:
                phase, holds = 5, False
                x, _y, z = fighter.ahead()
                fighter.m_speed = [-2 * x, 2.0, -2 * z]
                fighter.m_drag = [0.06 * x, 0.0, 0.06 * z]
                fighter.m_pull = [0.0, -0.105, 0.0]
                two.m_speed = [3 * x, -4.0, 3 * z]
                two.m_careful = False
                two.enter(HIT, (CAGED, None, 0.0))
                grip.its(6, 0.0, False)
                grip.hurt(0, fighter.motion_hits())
                says(fighter, 14)
                fighter.sound(31)
        elif phase == 5:
            if fighter.m_speed[1] <= 0:
                phase = 6
                fighter.m_speed = [0.0, fighter.m_speed[1], 0.0]
                fighter.m_drag = [0.0] * 3
        elif fighter.m_action.m_finished:
            fighter.m_news.append(('cut',))
            fighter.enter(FALLING)
            fighter.play(736, 2, 0.17)
        if holds:
            grip.keep()
        yield




def standing_wind(fighter, heavy):
    """0x215150, 0x215290: a wind that stays; only one of them."""
    fighter.face()
    fighter.play(slot_of(fighter, 73), 4 * heavy, 0.02)
    fighter.gain(3)
    phase = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0 and frame >= 2:
            phase, fighter.m_fan = 1, True
        if phase == 1 and frame >= 21:
            phase = 2
            fighter.sound(4, OWN)
        if phase == 2 and frame >= 22:
            phase = 3
            if fighter.m_eye is not None:
                fighter.m_eye.ends()
            fighter.m_eye = shoot(
                fighter, c_eye, 0x4AFCE0 + 72 * heavy, AT_FEET,
                (0.0, 10.0, 8.0), 2, look='e10310')
            fighter.sound(37, VOICE)
        elif phase == 3 and frame >= 37:
            phase, fighter.m_fan = 4, False
        if phase > 2 and fighter.m_action.m_finished:
            fighter.come_to_rest()


def waves_fan(fighter, heavy):
    """0x215590, 0x2156D0: a wind in the air becomes a tall one."""
    fighter.face()
    fighter.play(slot_of(fighter, 74), int(heavy), 0.02)
    fighter.gain(3)
    phase = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0 and frame >= 3:
            phase, fighter.m_fan = 1, True
        if phase == 1 and frame >= 19:
            phase = 2
            fighter.sound(4, OWN)
        if phase == 2 and frame >= 20:
            phase, fighter.m_waves = 3, True
            fighter.sound(38, VOICE)
        elif phase == 3 and frame >= 44:
            phase, fighter.m_fan = 4, False
        if phase > 2 and fighter.m_action.m_finished:
            fighter.come_to_rest()




def shells(fighter, heavy):
    """0x22B2A0, 0x22B6B0: one that splits into four, or one that bursts."""
    splits = fighter.m_kind == 79
    fighter.face()
    fighter.play(slot_of(fighter, fighter.m_kind), 3 * heavy, 0.02)
    says(fighter, 20 if splits else 21)
    fighter.gain(3 if splits else 4)
    thrown = False
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if not thrown:
            if fighter.m_action.frame >= (16 if splits else 20):
                thrown = True
                record = (0x4B1050 if splits else 0x4B1390) + 144 * heavy
                more = dict(burst=RECORDS[record + 72])
                if splits:
                    shoot(fighter, c_splits, record, CHEST, (2.0, 10.0, -3.0),
                          look='e11316', **more)
                    fighter.sound(34)
                else:
                    shoot(fighter, c_shell, record, AT_FEET, (3.0, 10.0, 6.0),
                          look='e11317', **more)
                    fighter.sound(31)
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()




MINES_AT = 9, 10, 11, 12, 13                # 0x4838C8


def strews(fighter, _heavy):
    """0x22C030, 0x22C110: a super that strews five mines."""
    fighter.face()
    fighter.play(slot_of(fighter, 142), 0, 0.02)
    fighter.keep_safe(8)
    begun, thrown = False, 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if not begun and frame >= 2:
            begun = True
            fighter.stop_time('Head')
            fighter.spend(80)
            says(fighter, 22)
        if thrown < len(MINES_AT):
            if frame >= MINES_AT[thrown]:
                if not thrown:
                    fighter.sound(43)
                shoot(fighter, c_strewn, 0x4B14B0, AT_FEET, (0.0, 10.0, 8.0),
                      look='e11379', index=thrown, burst=RECORDS[0x4B14F8])
                thrown += 1
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()


def storm(fighter, _heavy):
    """0x228C60, 0x228DE0: a super of many blows, of 24, 25 and 28."""
    fighter.face()
    fighter.play(slot_of(fighter, 146), 0, 0.02)
    fighter.keep_safe(13)
    phase, whistle = 0, None
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if whistle is None:
            whistle = c_whistle(fighter, 22)
            whistle.m_firsts[:1] = []               # not before the first
        frame = fighter.m_action.frame
        if phase == 0:
            if frame >= 5:
                phase = 1
                fighter.stop_time('Head')
                fighter.spend(80)
                says(fighter, 19)
                fighter.m_careful = True
        elif frame >= 52:
            fighter.come_to_rest()
        whistle.step()


def lance(fighter, _heavy):
    """0x232310, 0x232440: a super that goes through everything."""
    fighter.face()
    fighter.play(slot_of(fighter, 152), 0, 0.02)
    fighter.keep_safe(13)
    phase = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0:
            if frame >= 7:
                phase = 1
                fighter.spend(80)
                fighter.stop_time('Head')
                fighter.sound(24, VOICE)
        elif phase == 1:
            if frame >= 14:
                phase = 2
                shoot(fighter, c_lance, 0x4B21C0, LEFT_ARM, (1.0, 0.0, 0.0),
                      look='e29389')
                fighter.sound(0, OWN)
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()




QUICK_FOR, BEARS_FOR = 600, 480             # 0x4F9610, 0x4F9618


def changes(fighter, _heavy):
    """0x2294C0, 0x2298B0: much faster, or not to be moved by blows."""
    quick = fighter.m_kind == 148
    fighter.face()
    fighter.play(slot_of(fighter, fighter.m_kind), 0, 0.02)
    fighter.keep_safe(16)
    phase = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0:
            if frame >= (8 if quick else 10):
                phase = 1
                fighter.stop_time('Head')
                fighter.spend(80)
                fighter.sound(22 if quick else 23, VOICE)
        elif phase == 1:
            if frame >= 15:
                phase = 2
                fighter.m_quick = QUICK_FOR if quick else 0
                fighter.m_bears = 0 if quick else BEARS_FOR
                fighter.m_skills.armour(0 if quick else ALL_HITS)
                fighter.m_flares.append((
                    'eff/e23/e23385' if quick else 'eff/e23/e23386',
                    (fighter.reach(fighter, 'Center', (
                        0.0, 0.0, 0.0 if quick else 3.0)), 0.0, 0.0,
                     1.0 if quick else 3.0), 0))
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()




def outburst(fighter, _heavy):
    """0x227ED0, 0x227FB0: an ultimate one while he is hit, and only then."""
    fighter.face()
    fighter.play(slot_of(fighter, 144), 0, 0.02)
    fighter.keep_safe(13)
    phase = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0:
            if frame >= 8:
                phase = 1
                fighter.spend(240)
                fighter.stop_time('Head')
                fighter.sound(20, VOICE)
        elif phase == 1:
            if frame >= 12:
                phase = 2
                shoot(fighter, c_outburst, 0x4AD320, MIDDLE, look='e22381',
                      lasts=48)
                fighter.sound(29, OWN)
                fighter.sound(22, VOICE)
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()




def ring(fighter, heavy):
    """0x22FAA0, 0x22FC10: whom it hits is shut in for a while."""
    fighter.face()
    fighter.play(slot_of(fighter, 88), 2 * heavy, 0.02)
    fighter.sound(30, VOICE)
    fighter.gain(3)
    thrown, fighter.m_flesh = False, True           # 0x35C370
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if not thrown:
            if fighter.m_action.frame >= 19:
                thrown, fighter.m_flesh = True, False
                shoot(fighter, c_ring, 0x4B1E80 + 72 * heavy, RIGHT_HAND,
                      look='e26325', heavy=heavy)
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()




# How long he is gone, and where he is then: up, and ahead (0x484310).
MELTS, MELTED = 2, (30.0, 0.2)


def dives(fighter, heavy):
    """0x22F320, 0x22F460: is gone, and falls on the opponent."""
    slot, first = slot_of(fighter, 87), 4 * heavy
    seen = 'eff/e26/e26324'
    fighter.face()
    fighter.play(slot, first, 0.02)
    fighter.gain(7)
    phase = time = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        action = fighter.m_action
        if phase == 0 and action.frame >= 10:
            phase = 1
            fighter.m_flares.append((seen, list(fighter.m_position), 0))
            fighter.sound(2, OWN)
        if phase == 1:
            if action.m_finished:
                phase = 10
                fighter.sound(29, VOICE)
        elif phase == 10:
            fighter.m_unseen = True
            time += 1
            if time < MELTS:
                fighter.keep_safe()
                continue
            phase, fighter.m_unseen = 20, False
            two = fighter.m_other
            x, _y, z = two.ahead()
            up, far = MELTED
            fighter.m_position = [part + more for part, more in zip(
                two.m_position, (far * x, up, far * z))]
            fighter.m_careful = True
            fighter.play(slot, first + 1, 0.02)
            fighter.advance()
            fighter.m_still = True
        elif phase == 20:
            if action.m_finished:
                phase = 30
                fighter.m_speed = [0.0, -3.0, 0.0]
                fighter.play(slot, first + 2, 0.02)
                fighter.advance()
                fighter.sound(8)
                fighter.m_careful = False
        elif phase == 30:
            if fighter.m_grounded:
                phase = 31
                fighter.play(slot, first + 3, 0.02)
                fighter.advance()
                fighter.shake(0, 1.0)
                fighter.sound(45)
        elif phase in (31, 32):
            if phase == 31:
                phase = 32
                fighter.m_flares.append((seen, list(fighter.reach(
                    fighter, 'Ground', (0.0, 0.0, 0.0))), 1))
            if action.m_finished:
                fighter.come_to_rest()




FEINTS, LUNGES = (8, 18), ((2.0, 0.15), (4.0, 0.25))        # 0x481CF0


def lunge(fighter, heavy):
    """0x219E20, 0x21A140: a slow blow that one may break off at first."""
    slot, seen = slot_of(fighter, 85), 'eff/e25/e25322'
    fighter.face()
    fighter.play(slot, 3 * heavy, 0.02)
    says(fighter, 15)
    phase, waits, breaks = 0, True, False

    def feints():
        """0x21A7D0: into a dash, a jump or a walk."""
        nonlocal waits
        if fighter.pressed(JUMP | 0xF):
            waits = False
        return None if waits or not breaks else fighter._first(
            fighter._dash, fighter._jump, fighter._walk)
    fighter.m_next = feints
    while True:
        yield
        fighter.advance()
        fighter.drift()
        frame = fighter.m_action.frame
        if phase == 0:
            if frame >= FEINTS[0]:
                phase, breaks = 1, True
        elif phase == 1:
            if frame >= 9:
                phase = 2
                fighter.m_flares.append((seen, (fighter.reach(
                    fighter, 'Ground', (0.0, 0.0, 0.0)), fighter.m_angle,
                    0.0, 1.0), 0))
        elif phase == 2:
            if frame >= 10:
                phase = 3
                fighter.sound(46)
                fighter.m_tint.begin(4, CHARGED_UP)
        elif phase == 3:
            if frame >= FEINTS[1]:
                phase, breaks = 4, False
        elif phase == 4:
            if frame >= 27:
                phase = 5
                says(fighter, 16)
                fighter.m_still = True
                along(fighter, 0.0, *LUNGES[heavy])
        elif phase == 5:
            if frame >= 29:
                phase = 6
                fighter.sound(22)
                fighter.m_worn = c_flash_of_a_fist(fighter, 'e25322')
        elif phase == 6:
            fighter.m_worn.step()
            if frame >= 33:
                phase, fighter.m_worn = 7, None
        elif phase == 7:
            phase += frame >= 43
        elif phase < 18:                            # its colour goes back
            phase += 1
            part = (phase - 8) / 10
            if part < 1:
                fighter.m_tint.begin(4, tuple(
                    a + (1 - a) * part for a in CHARGED_UP))
            else:
                fighter.m_tint.end(4)
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()




# 0x4834B0: when it swishes; 0x4F842C: up, the pull, how high above him the
# other one is, and where while they turn; 0x496B50: how he leaps off.
SWISHES = 39, 48, 59, 72, 89, 108, 135, 158, 171, 255
PILED, ABOVE, WHIRLS = (4.0, -0.048), 17.6, (-1.0, 2.0, math.pi / 4)
LEAPS_OFF = 0.85, 3.32, -0.105


def pile_driver(fighter, _heavy):
    """0x229D00, 0x229F50: up with the other one, round and down."""
    slot, grip = slot_of(fighter, 150), None
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.sound(6, VOICE)
    fighter.keep_safe(14)
    phase = 0

    def take(_two):
        """0x22AE00"""
        nonlocal grip
        grip = takes(fighter, slot, 2, 5, 6.6 * fighter.m_moves.m_size,
                     False)
        grip.mine(2, 0.1, False)
        fighter.m_keeps_view = True
        fighter.sound(42)
    fighter.m_clutch = take
    while grip is None:
        yield
        if grip is not None:
            break
        fighter.advance()
        fighter.drift()
        if phase == 0:
            if fighter.m_action.frame >= 5:
                phase = 1
                fighter.stop_time('Head')
                fighter.spend(80)
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()
    two, phase, swishes, wait = fighter.m_other, 0, list(SWISHES), 0
    hits = fighter.motion_hits()
    while True:
        fighter.advance()
        fighter.drift()
        fighter.m_unpushed = 1
        fighter.keep_safe()
        if phase != 21:
            fighter.spin()
        if phase < 30:
            two.advance()
            two.drift(False)
            if phase != 21:
                two.spin()
            grip.keep()
            two.m_unpushed = 1
            two.keep_safe()
        frame = fighter.m_action.frame
        if phase == 21:
            wait -= 1
            if wait <= 0:
                wait = 9
                fighter.sound(43)
        elif phase < 22 and swishes and frame >= swishes[0]:
            swishes.pop(0)
            fighter.sound(43)
        if phase == 0:
            if frame >= 37:
                phase = 10
                for one in (fighter, two):
                    one.m_speed = [0.0, PILED[0], 0.0]
                    one.m_pull = [0.0, PILED[1], 0.0]
                fighter.sound(25, VOICE)
        elif phase == 10:
            if frame >= 49:
                phase, two.m_rising = 11, True
        elif phase < 22:
            if phase == 11:
                x, y, z = fighter.m_position
                two.m_position = [x, y + ABOVE, z]
                if fighter.m_speed[1] <= -0.5:
                    phase = 20
            if phase != 21 and fighter.m_action.m_finished:
                phase = 21
                fighter.play(slot, 3, 0.0)
                grip.its(6, 0.0, False)
                fighter.advance()
                two.advance()
                fighter.m_still = two.m_still = True
                two.m_rising = False
            if fighter.m_speed[1] <= 0 and (
                    fighter.m_grounded or two.m_grounded):
                phase = 22
                for one in (fighter, two):
                    one.m_speed, one.m_pull = [0.0] * 3, [0.0] * 3
                two.turn_round()
                fighter.m_still = two.m_still = False
                fighter.play(slot, 4, 0.0)
                grip.its(7, 0.0, False)
                fighter.advance()
                two.advance()
                fighter.effect(21, size=6.0)
                fighter.shake(1, 1.0)
                fighter.sound(46)
                fighter.sound(26, VOICE)
            elif phase == 21:
                far, up, turn = WHIRLS
                fighter.turn_by(turn)
                two.turn_by(turn)
                size = fighter.m_moves.m_size
                x, _y, z = fighter.ahead()
                two.m_position = [part + more * size for part, more in zip(
                    fighter.m_position, (far * x, up, far * z))]
        elif phase == 22:
            if frame >= 4 or fighter.m_action.m_finished:
                phase = 30
                x, _y, z = fighter.ahead()
                back, up, pull = LEAPS_OFF
                fighter.m_speed = [-back * x, up, -back * z]
                fighter.m_pull = [0.0, pull, 0.0]
                fighter.play(737, 0, 0.0)
                fighter.m_careful, fighter.m_keeps_view = True, False
                two.m_careful = two.m_rising = two.m_still = False
                two.m_speed, two.m_pull = [0.0, -2.0, 0.0], [
                    0.0, -0.11, 0.0]
                two.enter(HIT, (SLAMMED, None, grip.damage(0, hits)))
        elif phase in (30, 31):
            if phase == 30 and fighter.m_speed[1] <= 0:
                phase, fighter.m_careful = 31, False
            if fighter.m_speed[1] <= 0 and fighter.m_grounded:
                phase = 32
                fighter.play(737, 3, 0.02)
        elif frame >= 4:
            fighter.come_to_rest()
        yield




# How far the shot pushes him back in each frame from 26 on (0x4817A0), how
# long it is charged at most, and how steep it goes down.
RECOILS = 2.0, 2.0, 2.0, 0.6, 0.4, 0.2, 0.2, 0.1, 0.04, 0.02
CHARGED, DOWNWARD = 64, (33, 22)


def loaded(fighter, heavy):
    """0x216420, 0x216570: charged as long as it is held; up and down turn."""
    slot, button = slot_of(fighter, 81), HEAVY if heavy else LIGHT
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.gain(2)
    phase = time = 0
    while True:
        yield
        fighter.advance()
        action = fighter.m_action
        frame = action.frame
        if phase == 3 and 26 <= frame < 36:
            x, _y, z = fighter.ahead()
            back = RECOILS[frame - 26]
            fighter.m_position[0] -= back * x
            fighter.m_position[2] -= back * z
        fighter.drift()
        if phase == 0:
            if action.m_finished:
                phase = 1
                fighter.play(slot, 1, 0.02)
                fighter.sound(3, OWN)
        elif phase == 1:
            if not fighter.m_seen[0][0] & button or time >= CHARGED:
                phase = 2
                fighter.play(slot, 2 + heavy, 0.02)
            time += 1
        elif phase == 2:
            if action.m_finished:
                phase = 3
                fighter.play(slot, 4, 0.0)
                held, golden = fighter.m_seen[0][1], fighter.m_super_form
                shoot(fighter, c_loaded, 0x4B0060 + 72 * (
                    heavy + 2 * golden), AT_FEET, (0.0, 10.0, 8.0),
                      1 + golden, look='e12318', spin=(
                          10.0 if heavy else 8.0, 0.0, 0.0),
                      pitch=math.radians(DOWNWARD[heavy]),
                      power=100 * time // 64, heavy=heavy, aside=1 if (
                          held & UP) else 2 if held & DOWN else 0,
                      burst=RECORDS[0x4AC3C0 + 72 * heavy])
                fighter.sound(40)
                fighter.sound(21, VOICE)
        elif phase == 3:
            phase += frame >= 36
        elif action.m_finished:
            fighter.come_to_rest()




# What a direction adds to the way to the opponent; how fast he goes, how
# far that turns in a frame, and how long he spins (0x4F8544, 0x4FCCE4).
STEERS = {AHEAD: 0, AHEAD | UP: 1, UP: 2, BACK | UP: 3, BACK: 4,
          BACK | DOWN: 5, DOWN: 6, AHEAD | DOWN: 7}
WHIRL_SPEED, WHIRL_TURNS, WHIRLS_FOR = 1.5, math.radians(4), 116
WHIRL_SPINS = 0.5009132                             # 0x4F8550


def _around(angle):
    return math.remainder(angle, 2 * math.pi)


def _steer(fighter):
    """0x237930: the held direction leads him; without one he slows down."""
    way = AHEAD if fighter.m_computer else fighter.m_seen[0][1] & 0xF
    if way not in STEERS:
        return
    goal = _around(aim(fighter)[1] + math.pi / 4 * STEERS[way])
    if any(abs(part) > 1e-5 for part in fighter.m_speed):
        now = math.atan2(fighter.m_speed[0], fighter.m_speed[2])
        off = _around(goal - now)
        if abs(off) > WHIRL_TURNS:
            goal = _around(now + math.copysign(WHIRL_TURNS, off))
    x, z = math.sin(goal), math.cos(goal)
    fighter.m_speed = [WHIRL_SPEED * x, 0.0, WHIRL_SPEED * z]
    fighter.m_drag = [-WHIRL_SPEED / 60 * x, 0.0, -WHIRL_SPEED / 60 * z]


def whirl(fighter, _heavy):
    """0x2371F0, 0x237310: spins with the sword, a blow in each 9 frames."""
    fighter.halt()
    fighter.face()
    fighter.play(slot_of(fighter, 153), 0, 0.02)
    fighter.keep_safe(13)
    fighter.sword(DRAWN)
    fighter.m_sword.m_both = True
    phase = since = spun = age = 0

    def flare(group):
        fighter.m_flares.append(('eff/e27/e27390', list(
            fighter.reach(fighter, 'Ground', (0.0, 15.0, 0.0))), group))
    while True:
        yield
        fighter.advance()
        fighter.drift()
        action = fighter.m_action
        age += 1
        fighter.m_glow = (
            'eff/e27/e27390', 'Ground', (0.0, 15.0, 0.0), 1) if (
                phase == 3 and age >= 25) else None
        if phase == 0:
            if action.frame >= 5:
                phase = 1
                fighter.spend(FOR_SUPERS)
                fighter.stop_time('Head')
                fighter.sound(25, VOICE)
        elif phase in (1, 2):
            if phase == 1:
                phase = 2
                flare(0)
                fighter.sound(3, OWN)
            if action.m_changed:
                phase = 3
                fighter.sound(16, VOICE)
                fighter.sound(22)
        elif phase == 3:
            spun += 1
            fighter.m_angle = _around(fighter.m_angle + WHIRL_SPINS)
            _steer(fighter)
            since += 1
            if since >= 9:
                since = 0
                fighter.m_hit, fighter.m_struck = 0, False
                fighter.sound(22)
            if spun >= WHIRLS_FOR:
                phase = 4
                fighter.play(slot_of(fighter, 153), 2, 0.02)
                fighter.m_drag = [10 * part for part in fighter.m_drag]
                flare(2)
        elif phase == 4:
            if action.frame >= 1:
                phase = 5
                fighter.sound(15, VOICE)
        elif phase == 5:
            if action.frame >= 28:
                phase = 6
                fighter.sword(SHEATHED)
        elif action.m_finished:
            fighter.come_to_rest()




# How many frames a turn of the staff's wheel lasts and how many follow the
# first; for the presses in one (0x4F8414, 0x4F8408, 0x4F8418): frames from
# blow to blow, how fast she rises, and how the wheel grows.
WHEEL_LASTS, WHEEL_TURNS, WHEEL_PRESSES = 30, 5, (0, 3, 6)
WHEEL_BLOWS, WHEEL_RISES = (12, 11, 10, 9), (0.0, -0.15, 0.0, 0.3)
WHEEL_GROWS = 0.0, -0.5 / 30, 0.0, 0.5 / 30
WHEEL_LEADS = 0.3                                   # 0x4F8410


def wheel(fighter, _heavy):
    """0x225C70, 0x225F10: turns the staff; presses keep it up, and rise."""
    slot = slot_of(fighter, 139)
    fighter.halt()
    fighter.face()
    fighter.play(slot, 0, 0.02)
    fighter.m_careful = True
    fighter.keep_safe(13)
    fighter.m_staff = 1.0
    phase = time = 0
    size, level, wait, left, leads = 1.0, 1, 12, WHEEL_TURNS, False
    grows = rises = 0.0

    def spin():
        """0x2264A0"""
        nonlocal size
        size = min(2.0, max(1.0, size + grows))
        fighter.m_staff = 1.8 * size
        if fighter.m_worn is not None:
            fighter.m_worn.step()
            fighter.m_worn.m_size = 1.0, 1.0, size

    def lead():
        """0x226710"""
        if not leads:
            return
        way = 0 if fighter.m_computer else fighter.m_seen[0][1] & 0xF
        x = z = 0.0
        if way:
            yaw = aim(fighter)[1] + math.pi / 4 * STEERS.get(way, 0)
            x, z = (WHEEL_LEADS * math.sin(yaw), WHEEL_LEADS * math.cos(yaw))
        fighter.m_speed = [x, rises, z]

    def turns():
        """0x226960: whether there is one more."""
        nonlocal left, level, grows, rises, leads
        if not left:
            return False
        left -= 1
        if fighter.m_computer:
            level = 3 if fighter.m_computer.m_skill >= 15 else 2
        else:
            level = sum(presses.m_count > most for most in WHEEL_PRESSES)
        rises = WHEEL_RISES[level]
        if not level:
            leads = False
            return False
        grows = WHEEL_GROWS[level]
        if level == 3:
            leads, fighter.m_stance = True, AIR
        presses.m_count = 0
        return True
    while True:
        yield
        fighter.advance()
        action = fighter.m_action
        if phase == 0:
            if action.frame >= 6:
                phase = 1
                fighter.stop_time('Head')
                fighter.spend(FOR_SUPERS)
                fighter.sound(41, VOICE)
        elif phase in (1, 2):
            if phase == 1 and action.frame >= 12:
                phase = 2
                fighter.sound(1, OWN)
            if action.frame >= 17:
                phase, fighter.m_staff = 3, 1.8
        elif phase == 3:
            spin()
            if action.m_changed:
                phase = 4
                fighter.sound(42, VOICE)
                fighter.sound(43)
                presses, = fighter.expect((LIGHT | HEAVY,) * 255)
                fighter.m_worn = c_wheel(fighter, 'e10376')
                fighter.m_hit, fighter.m_struck = 0, False
        elif phase == 4:
            time += 1
            if time >= WHEEL_LASTS and not turns():
                phase, fighter.m_staff = 5, 1.0
                fighter.m_worn = None
                fighter.m_speed = [0.0] * 3
                fighter.play(slot, 2, 0.02)
            else:
                time %= WHEEL_LASTS
                wait -= 1
                if wait <= 0:
                    wait = WHEEL_BLOWS[level]
                    fighter.m_hit, fighter.m_struck = 0, False
                    fighter.sound(43)
                spin()
                lead()
        elif phase == 5:
            if action.frame >= 21:
                fighter.m_staff = None
            if action.m_finished:
                fighter.m_careful = False
                fighter.come_to_rest()
                continue
        fighter.drift()
        if fighter.m_grounded:
            leads = False
            fighter.m_speed = [0.0] * 3




WHIP_CHARGES, WHIP_ENDS = 60, (3, 1)                # in the air, on the floor


def whip(fighter, heavy):
    """0x222CC0, 0x222EE0: longer the longer it is held, up to a second."""
    slot, index = slot_of(fighter, 136), 2 * heavy
    fighter.face()
    fighter.play(slot, index, 0.02)
    fighter.keep_safe(15)
    phase = time = 0
    while True:
        yield
        fighter.advance()
        fighter.drift()
        action = fighter.m_action
        if phase == 0:
            if action.frame >= 5:
                phase = 1
                fighter.stop_time('Head')
                fighter.spend(FOR_SUPERS)
                says(fighter, 17)
                shot = shoot(fighter, c_whip, 0x4B0AB0 + 72 * heavy, AT_FEET,
                             (0.0, 10.0, 8.0), 2, look='e09373')
        elif phase in (1, 2):
            if phase == 1:
                phase = 2
                fighter.sound(68)
            time += 1
            if time > 8:
                phase, time = 3, 0
        elif phase == 3:
            held = fighter.m_seen[0][0] & (LIGHT | HEAVY)
            if held:
                time = min(WHIP_CHARGES, time + 1)
            if not held or time >= WHIP_CHARGES:
                phase = 4
                shot.let_go(0.28 + 0.3 * time / WHIP_CHARGES)
                fighter.sound(4, OWN)
                says(fighter, 18)
                fighter.play(slot, index + 1, 0.02)
                fighter.advance()
                ends = fighter.m_action.length - WHIP_ENDS[
                    fighter.m_grounded]
        elif action.frame >= ends or action.m_finished:
            fighter.come_to_rest()




# Of the leap (0x4F8200 and on), light and heavy: how fast it rises, when the
# button may be pressed for the dive, when it would fall slower; how steep a
# dive is by the button. In it he turns so far each frame, for so long.
RISES_BY, DIVES_AT, HANGS_AT = (2.7, 3.2), (24, 30), (25, 29)
STEEP, ROLLS, ROLLS_FOR = (math.pi / 3, math.radians(35)), math.pi / 5, 43
ROLL_WHIRS, ROLL_BLOWS, LOWER = 5, 2, -20.0


def rolls(fighter, heavy):
    """0x204A10, 0x204C70: leaps, and with a button dives, rolling."""
    slot, own = slot_of(fighter, 38), fighter.m_moves.m_number == 12
    other = 0 if own else int(fighter.m_sword.m_other)
    hovers = fighter.m_stance == HOVERING
    fighter.halt()
    fighter.face()
    fighter.m_careful = fighter.m_still = True
    fighter.play(slot, other, 0.02)
    way, high = fighter.m_angle, fighter.m_position[1] - LOWER
    fighter.sword(DRAWN)
    fighter.gain(4)
    fighter.sound(23 if own else 13, VOICE)
    phase = rolled = since = blows = 0
    whirred, risen = [], 0.0

    def whir(which=None):
        """0x205BE0"""
        if which is not None:
            if which in whirred or fighter.m_action.frame < (8, 4)[which]:
                return
            whirred.append(which)
        if own:
            fighter.sound(1, OWN)
        else:
            fighter.sound(22)

    def down():
        return fighter.m_grounded or (
            hovers and fighter.m_position[1] < high)

    def lands():
        """0x205914: one who hovered goes on to do so."""
        nonlocal phase
        fighter.play(slot, 8, 0.02)
        fighter.halt()
        phase = 6

    def ends():
        fighter.m_tumble = 0.0
        fighter.m_careful = fighter.m_still = False
        fighter.sword(SHEATHED)
        fighter.come_to_rest()
    while True:
        yield
        fighter.advance()
        fighter.drift()
        action = fighter.m_action
        frame = action.frame
        if phase == 0:
            fighter.face()
            fighter.sword(SHINES, 2)
            whir(0)
            if frame >= 11:
                phase, risen = 1, fighter.m_position[1]
                if heavy:
                    along(fighter, 0.0, 1.5, 0.0)
                else:
                    fighter.halt()
                fighter.m_speed[1] = RISES_BY[heavy]
                x, _y, z = fighter.ahead()
                fighter.m_drag = [-0.1 * x, 0.0, -0.1 * z]
                fighter.m_pull = [0.0, -0.18, 0.0]
        elif phase == 1:
            fighter.sword(FADES, 22)
            if frame >= 24:
                fighter.m_careful = False
            if frame >= HANGS_AT[heavy]:
                fighter.m_pull = [0.0, -0.07, 0.0]
            if fighter.m_grounded or (
                    hovers and fighter.m_position[1] <= risen):
                if fighter.m_grounded:
                    fighter.sound(12)
                fighter.halt()
                fighter.play(slot, 3, 0.02)
                phase = 2
            elif abs(frame - DIVES_AT[heavy]) <= 5:
                button = random.choice((LIGHT, HEAVY)) if (
                    fighter.m_computer) else fighter.pressed(HEAVY) or (
                        fighter.pressed(LIGHT))
                if button:
                    phase = 3
                    fighter.m_angle = way
                    fighter.play(slot, 4 + other, 0.02)
                    along(fighter, STEEP[button == HEAVY], 4 / 3, 0.0)
                    fighter.m_pull = [0.0] * 3
                    fighter.sound(19 if own else 21, VOICE)
        elif phase == 2:
            fighter.sword(SHEATHED, 25)
            if action.m_finished:
                ends()
        elif phase == 3:
            whir(1)
            if action.m_finished:
                phase = 4
                fighter.sword(SHINES)
                fighter.m_careful = False
        elif phase == 4:
            fighter.m_tumble = _around(fighter.m_tumble + ROLLS)
            if rolled % ROLL_WHIRS == 0:
                whir()
            if fighter.m_landed:
                since += 1
                if blows < ROLL_BLOWS and since >= 5:
                    blows, since = blows + 1, 0
                    fighter.m_hit, fighter.m_struck = 0, False
                    fighter.m_landed = False
            rolled += 1
            if fighter.m_grounded or rolled > ROLLS_FOR + 1:
                fighter.m_tumble = 0.0
                if down():
                    lands()
                    fighter.sword(SHEATHED)
                    if hovers:
                        phase, since = 20, 20
                        fighter.play(401, 0, 0.8333334)
                else:
                    phase = 5
                    fighter.halt()
                    fighter.m_pull = [0.0, -0.18, 0.0]
                    fighter.play(slot, 7, 0.02)
                    fighter.sword(SHEATHED if slot == 275 else FADES)
        elif phase == 5:
            if down() and action.m_finished:
                lands()
                if hovers:
                    fighter.sword(SHEATHED)
        elif phase == 6:
            fighter.sword(SHEATHED, 2)
            if action.m_finished:
                ends()
        else:
            since -= 1
            if since <= 0:
                ends()




def builds(fighter, _heavy):
    """0x2302D0, 0x2303C0: shuts the other one in a house for ten seconds."""
    fighter.halt()
    fighter.face()
    fighter.play(slot_of(fighter, 151), 0, 0.02)
    fighter.keep_safe(9)
    waits = [(4, None), (10, 'house'), (35, 18), (38, 0), (44, 0)]
    while True:
        yield
        fighter.advance()
        fighter.drift()
        if waits:
            if fighter.m_action.frame < waits[0][0]:
                continue
            frame, what = waits.pop(0)
            if what is None:
                fighter.spend(FOR_SUPERS)
                fighter.stop_time('Head')
                fighter.sound(33, VOICE)
            elif what == 'house':
                fighter.m_house = shoot(
                    fighter, c_house, 0x4B0010, 0, level=0,
                    look='e26388')
            else:
                fighter.sound(*(what, VOICE) if frame == 35 else (what,))
        elif fighter.m_action.m_finished:
            fighter.come_to_rest()


def _no_house(fighter):
    """0x230680: there is one at a time."""
    return all(one.m_house is None or one.m_house.m_state == 'gone'
               for one in (fighter, fighter.m_other))



SCRIPTS = {3: wave(3), 4: rise, 5: rush, 6: trade, 7: volley, 8: fan,
           9: flurry, 10: parry, 11: ride, 12: vanish, 13: cutter,
           14: rising, 15: reach_out, 16: breath, 17: mine, 18: masenko_beam,
           20: combination, 21: staff, 22: blade,
           23: whirlwind, 31: disc, 32: scatter, 33: wave(33),
           34: afterimage, 35: bomb, 36: waves, 37: cuts, 39: cells_shots,
           40: aside, 41: drain, 42: photon, 43: twins_kick, 44: crush,
           45: hell_flash, 46: tackle, 47: stomp, 48: driver,
           49: leap_kick, 50: flying_kicks, 51: globe,
           52: lumps, 53: runs, 54: burst_ball, 55: two_shots, 56: dart,
           57: flash_blow, 58: other_sword,
           63: kiai, 64: guided_wave, 67: stalkers, 71: charge,
           82: through, 84: around,
           86: teleport, 91: parry,
           93: stalkers, 94: crush,
           89: bites, 90: pillar_of_fire, 95: fan, 103: final_flash,
           104: great_wave, 105: death_ball,
           106: drill, 107: masenko, 108: power_up, 109: returning,
           111: circle_of_discs, 112: cross_cut, 114: cells_storm,
           115: photon_storm, 116: hell_burst, 117: barrier, 118: shout,
           119: howl, 120: gale, 134: transform,
           65: big_bang,
           66: stalk_energy,
           145: last_flash,
           135: endive,
           133: spirit_bomb,
           69: called_ball,
           70: spiral,
           137: giant,
           141: solar_flare,
           78: swoop,
           19: charged_ball,
           72: bowed_volley,
           68: cage,
           83: juggle,
           143: finishing_burst,
           73: standing_wind,
           74: waves_fan,
           79: shells,
           80: shells,
           142: strews,
           146: storm,
           152: lance,
           148: changes,
           149: changes,
           144: outburst,
           88: ring,
           87: dives,
           85: lunge,
           150: pile_driver,
           81: loaded,
           153: whirl,
           139: wheel,
           136: whip,
           38: rolls,
           151: builds,
           147: blast_flurry,
           210: parry}                          # 10, as a card teaches it
ESCAPES_FOR = 11                        # frames nothing hits it, 0x4F80CC
FOR_SUPERS = 80                         # of the super gauge
SUPERS = {103, 104, 105, 106, 107, 108, 109, 111, 112, 114, 115, 116, 118,
          119, 120, 134, 135, 136, 139, 141, 142, 146, 147, 148, 149, 150,
          151, 152, 153}
ALL_OF_IT = {117, 133, 137, 144, 145, (5, 104)}   # an ultimate one takes 240
VANISHES = 'eff/e09/e09249'
GLOWS = 'eff/e01/e01243', 'eff/e01/e01240', VANISHES
NEEDS = {69: lambda fighter: not (                  # 0x213420
             fighter.m_ball and fighter.m_ball.m_state != 'gone' and (
                 fighter.m_ball.m_call)),
         64: lambda fighter: bool(free_hands(fighter, LIGHT | HEAVY)),
         6: lambda fighter: fighter.m_health >= 2,
         11: lambda fighter: fighter.m_ki >= 20 and not (
             fighter.m_state == SPECIAL and fighter.m_kind == 11),
         14: lambda fighter: not burning(fighter),
         32: lambda fighter: not burning(fighter),
         47: lambda fighter: not fighter.m_grounded,
         84: lambda fighter: not (
             fighter.m_state == SPECIAL and fighter.m_kind == 84),
         134: lambda fighter: not fighter.m_super_form,
         151: _no_house,
         148: lambda fighter: not fighter.m_quick,
         149: lambda fighter: not fighter.m_bears}
