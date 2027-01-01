"""Ki blasts in flight, after the "shells" of the EU-beta ELF.

A blow lets go of one at some frame (0x312E90). It starts at a hand, looks up
or down to the opponent, flies on while turning a little, and is gone when it
meets somebody, something or another blast, or after some time. Some blows
send it back, stronger and faster each time (0x3B7200). How it flies is in
Rust: see `arika_rules::blasts`.
"""
import math

import numpy as np

from arika.fight.beams import BONES, FLIES as BEAMS, GONE as OVER, c_beam
from arika.fight.launch import c_drilled, c_launch
from arika.fight.native_sound_data import LANDS, SPARK
from arika.fight.shot_blend import ADDS, TAKES, way_of
from arika.fight.shots import c_drill, c_shot
from arika.rules import apart, c_blast_flight

FLIES, WAITS, FADES, GONE = 'flies', 'waits', 'fades', 'gone'
# Of light and heavy ones: units in a frame, and how many frames (0x4AD910).
SPEEDS, LIVES = (1.3, 1.5), (140, 110)
OWN_SPEEDS = {22: (2.3, 3.25)}                      # 0x4ADA30
# Where it starts: a bone, and a place on it in the size of the fighter.
HANDS = {10: ('Ground', (0.0, 10.0, 8.0)), 22: ('LForearm', (2.0, 0.5, -0.5)),
         23: ('LForearm', (0.0, 0.0, 0.0)), 24: ('LForearm', (3.5, 0.0, 0.0)),
         25: ('LForearm', (3.5, 0.0, 0.0)),
         26: ('RHand', (3.0, 0.0, 0.0)), 28: ('LForearm', (3.5, 0.0, 0.0))}
ONLY_LEFT = {4, 9, 11, 12}                          # others: heavy, the right
# In radians: up or down at first, a frame, and what it does not follow.
CONE, TURN, WIDEST = math.pi / 4, math.pi / 720, math.pi / 4
RADIUS, WIDE = 2.0, 4.0             # for bodies and blasts; for the stage
# What they look like, and how these turn and swell (0x3B7710, 0x3130C0).
LOOKS = {9: 'e09210', 10: 'e10210', 11: 'e09210', 22: 'e09210',
         24: 'e09210', 25: 'e09210', 26: 'e09210'}
LOOK, SPIN, OWN_SPIN, SWELL, SWELLS = (
    'e01210', math.radians(5), {10: math.radians(40)}, 0.02, 10)
# The flash at the hand (0x2B92A0, 0x2BD180, 0x2BC590): frames, turn in one.
FLASHES, FLASH_TURN = 11, math.radians(15)
# Those of throws: speed, life, which hit, how thick for bodies and for the
# stage, how far they turn in a frame, the steepest aim, where they start and
# what they look like (0x4A1C20, 0x4AE030, 0x4963A0).
THROWN = {
    'vegeta': (3.0, 60, 0, 3.0, 4.0, math.pi / 2, math.pi / 2,
               ('RForearm', (5.0, 0.0, 0.0)), 'e02245'),
    'piccolo': (3.0, 60, 1, 4.0, 1.65, 0.0, None,
                ('Head', (0.0, 0.0, 0.0)), 'e03252'),
    'cell': (0.0, 20, None, 0.0, 0.0, 0.0, None,
             ('RForearm', (2.0, 0.0, 0.5)), 'e03253')}
THROWERS = {2: 'vegeta', 29: 'vegeta', 3: 'piccolo', 30: 'piccolo', 22: 'cell'}
UPWARD = math.radians(-50)              # how that of 3 leaves
SENDS_BACK, BREAKS = 0x2000000, 0x2010000           # flags of a hit
MOST = 16
LEANS = 0x800000                        # a hit that goes where the blast went


def hand(number, heavy):
    """0x3CFDC0: where a blast of a fighter starts."""
    if number in HANDS:
        return HANDS[number]
    return ('RHand' if heavy and number not in ONLY_LEFT else 'LHand',
            (0.0, 0.0, 0.0))


def look(number, kind=None):
    """The model without its ending (0x49FF70), also of a throw."""
    name = THROWN[kind][-1] if kind else LOOKS.get(number, LOOK)
    return 'eff/%s/%s' % (name[:3], name)


class c_flash:
    """0x3D0CF0: the parts "Fi.." stay where a blast began, for a moment."""
    m_lasts = FLASHES

    def __init__(self, blast, place=None, pitch=None, yaw=None):
        """Where the blast is, or was as it began."""
        self.m_number, self.m_kind = blast.m_number, blast.m_kind
        self.m_look = getattr(blast, 'm_look', None)
        self.m_place = np.array(blast.m_place if place is None else place)
        self.m_pitch = blast.m_pitch if pitch is None else pitch
        self.m_yaw = blast.m_yaw if yaw is None else yaw
        self.m_age = 0
        self.m_way = TAKES if blast.m_kind == 'piccolo' else ADDS   # 0x2BC4B0

    @property
    def m_shown(self):
        return min(1.0, 1.1 - 0.1 * self.m_age)

    def part(self, name):
        """How far ahead a part is, how it is turned, and its size."""
        age, turn = self.m_age, FLASH_TURN * (self.m_age + 1)
        if name == 'FiAB':
            wide, long = (1 + 0.1 * age, 0.5 + 0.1 * age) if age else (1.5, 1)
            return 0.6 if age else 0.3, turn, (wide, wide, long)
        return 0.0, turn, (1.5 + 0.1 * age if age else 1.0,) * 3


class c_mouth(c_flash):
    """0x2B9E00, 0x2B9F50: the ball at the hands that a beam comes out of.

    It stays as it is for as long as more of the beam follows, and then fades.
    """
    FADES = 10

    def __init__(self, beam):
        super().__init__(beam)
        self.m_beam, self.m_since = beam, 0

    @property
    def m_lasts(self):
        if self.m_beam.feeds():
            self.m_since = self.m_age
        return self.m_since + self.FADES

    @property
    def m_shown(self):
        return max(0.0, 1 - (self.m_age - self.m_since) / self.FADES)

    def part(self, _name):
        return 0.0, 0.0, (self.m_beam.m_data.m_looks,) * 3


class c_blast(c_blast_flight):
    """One of them. `hits` are those of the motion that threw it."""
    __slots__ = 'm_kind', 'm_heavy', 'm_number'

    def __new__(cls, owner, heavy, place, hits):
        number = owner.m_moves.m_number
        kind = heavy if heavy in THROWN else None
        heavy = 0 if kind else heavy
        data, level = (
            OWN_SPEEDS.get(number, SPEEDS)[heavy], LIVES[heavy], RADIUS,
            WIDE, TURN, WIDEST, CONE), 1
        if kind:
            speed, life, level, radius, wide, turn, cone = THROWN[kind][:7]
            data = speed, life, radius, wide, turn, WIDEST, cone
        one = super().__new__(cls, owner, data, level, UPWARD if (
            kind == 'piccolo') else 0.0, place, hits)
        one.m_kind, one.m_heavy, one.m_number = kind, heavy, number
        return one

    def way(self, name):
        """That of 3 is the one of its special move (0x31FA60)."""
        return way_of('c_spit' if self.m_kind == 'piccolo' else 'c_shot',
                      name)

    def launched(self):
        """Its flash, in the frame in which it began."""
        begun = self.take_launch()
        return None if begun is None else c_flash(self, *begun)


class c_blasts:
    """All blasts of a match.

    `place(fighter, bone, offset)` tells where a bone was when last seen;
    `body` and `blow` give spheres as in `fight_body.py`.
    """

    def __init__(self, fighters, place, body, blow, strike=None,
                 hurt=None):
        self.m_fighters, self.m_place = fighters, place
        self.m_body, self.m_blow = body, blow
        self.m_strike, self.m_hurt = strike or (lambda *_: ()), hurt
        self.m_landed = []                  # sounds: which, how far, where
        self.m_sparks = []                  # as a fighter has them
        self.m_blasts, self.m_met, self.m_flashes = [], [], []
        self.m_fresh = []                           # to begin once more
        self.m_beams = []

    def quiet(self):
        """A frame in which nothing moves."""
        self.m_landed, self.m_sparks = [], []

    def step(self):
        """After the fighters moved: new ones, and all fly on."""
        self.m_met, self.m_landed = [], []          # who was hit, by what
        self.m_sparks = []
        for fighter in self.m_fighters:
            for heavy, hits in fighter.m_thrown:
                if hasattr(heavy, 'pieces'):        # a beam or other shot
                    heavy.start(self.m_place(
                        fighter, BONES.get(heavy.m_bone, 'Ground'),
                        heavy.m_offset))
                    self.m_beams.append(heavy)
                    if isinstance(heavy, c_drill):
                        self.m_fresh.append(heavy)
                    self.m_flashes.append(c_drilled(heavy) if isinstance(
                        heavy, c_drill) else c_launch(heavy) if isinstance(
                            heavy, c_shot) else c_mouth(heavy) if isinstance(
                            heavy, c_beam) else c_flash(heavy))
                    continue
                mine = sum(one.m_owner is fighter for one in self.m_blasts)
                if mine < MOST and fighter.m_other is not None:
                    self.m_blasts.append(c_blast(
                        fighter, heavy, self.m_place(
                            fighter, *(THROWN[heavy][7] if heavy in THROWN
                                       else hand(fighter.m_moves.m_number,
                                                 heavy))),
                        hits))
        for flash in self.m_flashes:
            flash.m_age += 1
        self.m_flashes = [one for one in self.m_flashes
                          if one.m_age < one.m_lasts]
        for blast in self.m_blasts:
            blast.step()
            flash = blast.launched()
            if flash is not None:
                self.m_flashes.append(flash)
        for beam in list(self.m_beams):
            beam.step()
            self._follow(beam)
        self._sweep()

    def settle(self):
        """0x3CFE10, after the pose: it begins where the hand is by now."""
        for shot in self.m_fresh:
            shot.start(self.m_place(
                shot.m_owner, BONES[shot.m_bone], shot.m_offset))
            for flash in self.m_flashes:
                if getattr(flash, 'm_drill', None) is shot:
                    flash.m_place = np.array(shot.m_place)
        self.m_fresh = []

    def _follow(self, beam):
        """What comes where it ended."""
        for one in beam.take_after() if hasattr(beam, 'take_after') else ():
            one.start(beam.m_place)
            self.m_beams.append(one)

    def _sweep(self):
        for beam in list(self.m_beams):
            if beam.m_state == OVER:        # it may end as it meets something
                self._follow(beam)
        self.m_beams = [one for one in self.m_beams if one.m_state != OVER]
        self.m_blasts = [one for one in self.m_blasts if one.m_state != GONE]

    def of(self, fighter):
        """What those of a fighter do now, and where they are."""
        return [(one.hit(), one.m_place) for one in (
            *self.m_blasts, *self.m_beams) if one.m_owner is fighter]

    def flying(self):
        return [one for one in self.m_blasts if one.m_state == FLIES]

    def meet(self):
        """0x2ADEA0, 0x2AE540: blows, blasts, bodies and the stage."""
        for fighter in self.m_fighters:
            hit = fighter.strikes(True)
            if hit is None or not hit.m_flags & BREAKS:
                continue
            for blast in self.flying():
                if blast.m_owner is not fighter and self._touches(
                        blast, self.m_blow(fighter, hit)):
                    fighter.m_caught = True         # 0x2ADEA0
                    blast.m_owner.sound(41 if hit.m_flags & SENDS_BACK
                                        else 20)    # 0x2AECF0
                    if hit.m_flags & SENDS_BACK:
                        blast.send_back()
                    else:
                        blast.m_state = GONE
            for beam in self._solid():
                if beam.m_owner is not fighter and self._crosses(
                        beam, self.m_blow(fighter, hit),
                        beam.m_data.m_radius) is not None:
                    fighter.m_caught = True
                    beam.m_owner.sound(41 if hit.m_flags & SENDS_BACK
                                       else 20)
                    beam.meet()
        self._beams_meet()
        flying = self.flying()
        for index, one in enumerate(flying):
            for two in flying[index + 1:]:
                if one.m_owner is not two.m_owner and apart(
                        one.m_from, one.m_place, two.m_from,
                        two.m_place) < one.m_radius + two.m_radius:
                    one.m_state = two.m_state = GONE
        for blast in self.flying():
            fighter, hit = blast.m_target, blast.hit()
            if hit is not None and not fighter.m_safe and self._touches(
                    blast, self.m_body(fighter)):
                self.m_met.append((fighter, hit, blast.m_owner, blast.m_yaw,
                                   blast.m_pitch))
                fighter.take(hit, blast.m_owner, blast.m_yaw, True,
                             blast.m_place, blast.m_pitch if (
                                 hit.m_flags & LEANS) else 0.0)
                blast.m_state = GONE
            elif self._lands(blast, blast.m_from, blast.m_place,
                             blast.m_wide):
                blast.m_state = GONE
        for beam in self._solid():
            self._beam_meets(beam)
        self._sweep()

    def _solid(self):
        return [one for one in self.m_beams if (
            one.m_state == BEAMS and one.m_solid)]

    @staticmethod
    def _wide(beam, radius):
        """Its pieces, and how wide each is; only some have their own."""
        own = beam.radii() if hasattr(beam, 'radii') else ()
        pieces = beam.pieces()
        return list(zip(pieces, own or [radius] * len(pieces)))

    @classmethod
    def _crosses(cls, beam, spheres, radius):
        return next((middle for (start, end), own in cls._wide(beam, radius)
                     for middle, wide in spheres if apart(
                         start, end, middle, middle) < own + wide), None)

    def _beams_meet(self):
        """0x2AE540: beams on each other and on blasts."""
        beams, met = self._solid(), []
        for index, one in enumerate(beams):
            for two in beams[index + 1:]:
                if one.m_owner is not two.m_owner and any(
                        apart(*a, *b) < own + other
                        for a, own in self._wide(one, one.m_data.m_wide)
                        for b, other in self._wide(
                            two, two.m_data.m_wide)):
                    met += [one, two]
            for blast in self.flying():
                if blast.m_owner is not one.m_owner and any(
                        apart(*piece, blast.m_from, blast.m_place) < (
                            own + blast.m_radius)
                        for piece, own in self._wide(
                            one, one.m_data.m_wide)):
                    met.append(one)
                    blast.m_state = GONE
        for beam in {id(one): one for one in met}.values():
            beam.meet()

    def _which_piece(self, beam):
        """0x3CEEB0: each piece of a whip has its own hit."""
        for level, ((start, end), own) in zip(beam.LEVELS, self._wide(
                beam, beam.m_data.m_radius)):
            if any(apart(start, end, middle, middle) < own + wide
                   for middle, wide in self.m_body(beam.m_target)):
                beam.m_level = level
                return

    def _beam_meets(self, beam):
        if getattr(beam, 'LEVELS', None):
            self._which_piece(beam)
        fighter, hit = beam.m_target, beam.hit()
        point = None if hit is None or fighter.m_safe else self._crosses(
            beam, self.m_body(fighter), beam.m_data.m_radius)
        if point is not None:
            pitch = beam.m_pitch if hit.m_flags & LEANS else 0.0
            self.m_met.append((fighter, hit, beam.m_owner, beam.m_yaw, pitch))
            fighter.take(hit, beam.m_owner, beam.m_yaw, True, point, pitch)
            if hasattr(beam, 'touch'):
                beam.touch()
        if point is not None:
            beam.meet(False, True)
        elif getattr(beam, 'm_deaf', 0) > 0:        # 0x2AE800
            beam.m_deaf -= 1
        elif any(self._lands(beam, *piece, beam.m_data.m_stage)
                 for piece in beam.pieces()):
            beam.meet(True)

    @staticmethod
    def _touches(blast, spheres):
        return any(apart(blast.m_from, blast.m_place, middle, middle) < (
            blast.m_radius + radius) for middle, radius in spheres)

    def _lands(self, shot, start, end, radius):
        """0x2AEBA0, 0x2AEC50, 0x2AF1C0: a spark at all that it meets."""
        met = self.m_strike(tuple(start), tuple(end), radius)
        hit = shot.hit() if met else None
        for one, spot in met:
            if self.m_hurt is not None and hit is not None and (
                    one.m_control is not None):
                self.m_hurt(shot.m_owner, hit, one.m_control, spot, [
                    b - a for a, b in zip(start, end)])
            if hit is not None:
                self.m_sparks.append((
                    SPARK, hit.m_spark, 0, tuple(spot), 1.0, 0.0))
            self.m_landed.append((*LANDS, tuple(spot)))
        return bool(met)
