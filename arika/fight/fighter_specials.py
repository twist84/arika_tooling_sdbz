"""Special moves: a command, and then a script of its own (state 54).

Every fighter has some, asked in the order of their rank each frame, before
all else (0x1CBAA0). A command that is complete still needs a fitting state,
and some moves fill of the super gauge (0x22B0D0). `arika_rules::specials` has
the scripts; a move without one is never begun, and its command does not stand
in the way of others.
"""
import math

from arika.fight.beams import c_beam, c_beam_kind
from arika.fight.native_shot_data import RECORDS
from arika.fight.native_sound_data import SHOUTS, VOICE, VOICES
from arika.fight.native_special_data import (
    CARD_MOVES, OWN_SPECIAL_ACTIONS, RANKS, SHARED, SPECIAL_ACTIONS, SPECIALS)
from arika.fight.nimbus import mount
from arika.fight import shots
from arika.fight.shots import (
    c_cage, c_flash_of_a_fist, c_guided, c_wheel, c_worn)
from arika.rules import (
    c_command, c_pad, has_special, special as play_special, strength)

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
TAKEN = 44                              # the state after a guarded blow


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
                has_special(kind) and (only is None or kind in only))]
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
    heavy = bool(fighter.m_specials.m_used.m_strength)
    script = play_special(fighter, kind, heavy)
    next(script)
    fighter.rate(1)
    if fighter.m_reversal:
        fighter.rate(1)
        fighter.gain(REVERSAL)
        fighter.m_news.append(('reversal', REVERSAL))
    mount(fighter)                                  # 0x327660
    return script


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


def shouts(fighter, which=0, other=-1):
    """What everybody shouts in a move of these, or `other` in the rest."""
    words = SHOUTS.get(fighter.m_kind)
    word = other if words is None else words[fighter.m_moves.m_number][which]
    if word >= 0:
        fighter.sound(word, VOICE)


def fire_beam(fighter, what, start):
    """0x3D0690: a beam, which one steers while the move goes on."""
    move, heavy, golden = what
    kind = GREAT[heavy] if move == 104 else (
        STRONGER if golden else BEAMS)[move][heavy]
    pieces, bone, offset, level = start
    move = fighter.m_attack
    beam = c_beam(fighter, kind, pieces, fighter.hits(), bone, offset, level,
                  lambda: fighter.m_attack is move)
    fighter.m_thrown.append((beam, None))
    return beam


def says(fighter, which):
    """One of the shouts of a fighter (0x31BBA0, 0x2D66D0, 0x2DC960)."""
    fighter.sound(VOICES[fighter.m_moves.m_number][which], VOICE)


def throw_shot(fighter, what, start, hits, records, more):
    """One that a move in Rust asks for, by the name of its class."""
    return shoot(fighter, getattr(shots, what[0]), what[1], *start, hits, **{
        name: tuple(map(RECORDS.get, at)) if isinstance(at, tuple) else (
            RECORDS[at]) for name, at in records.items()}, **more)


def throw_globe(fighter, ball, record, pitch, power):
    """What was held up, if it still is."""
    if ball.m_held and ball.m_state in ('flies', 'hits'):
        ball.send(RECORDS[record], (pitch, fighter.m_angle), power)


def wear(fighter, look):
    fighter.m_worn = None if look is None else c_worn(fighter, look)


def wear_fist(fighter, look):
    fighter.m_worn = c_flash_of_a_fist(fighter, look)


def wear_wheel(fighter, look):
    fighter.m_worn = c_wheel(fighter, look)


def wear_cage(fighter, look):
    fighter.m_worn = ball = c_cage(fighter, look)
    return ball


def close_cage(fighter, ball):
    two = fighter.m_other
    ball.closes(two)
    two.m_worn, fighter.m_worn = ball, None


class c_presses_of:
    """A command that is looked for while a move goes on (0x1CD830)."""

    def __init__(self, fighter, row):
        self.m_fighter, self.m_command = fighter, c_command(row)
        fighter.m_presses = [self]

    def step(self, _seen):
        self.m_command.step(self.m_fighter.m_specials.m_pad)

    def done(self):
        return bool(self.m_command.m_buttons)


def forget_gone_shots(fighter):
    fighter.m_out = [shot for shot in fighter.m_out if shot.m_state != 'gone']


def shoot(fighter, kind, record, bone, offset=(0.0, 0.0, 0.0), level=1,
          hits=None, **more):
    """0x3D0690: one shot of a record of `native_shot_data.py`."""
    shot = kind(fighter, RECORDS[record], fighter.hits() if hits is None else (
        hits), bone, offset, level, **more)
    fighter.m_thrown.append((shot, None))
    return shot


def burning(fighter):
    """0x203330: whether anything of the last one is left."""
    fighter.m_out = [one for one in fighter.m_out if one.busy()]
    return bool(fighter.m_out)


GLIDES_OUT = -0.02857143                            # 0xBCEA0EA1


def free_hands(fighter, buttons):
    """0x2107F0: light is the left hand; each may only have one wave."""
    waves = [shot for shot in fighter.m_out if (
        isinstance(shot, c_guided) and shot.m_state != 'gone')]
    return [button for button in (LIGHT, HEAVY) if buttons & button and all(
        shot.m_button != button for shot in waves)]


def _no_house(fighter):
    """0x230680: there is one at a time."""
    return all(one.m_house is None or one.m_house.m_state == 'gone'
               for one in (fighter, fighter.m_other))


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
