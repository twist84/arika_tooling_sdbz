"""Shots of special moves, after the class at 0x4F5160 of the EU-beta ELF.

A shot starts at a bone, looks up or down at the opponent, and flies on. By
its record it can be steered with up and down, turn after the opponent, or hit
more than once: then it does nothing for some frames after each hit.
"""
import copy
import math

import numpy as np

from arika.fight.native_shot_curves import CURVES, HUES
from arika.fight.native_special_data import CARD_MOVES, SHARED
from arika.fight.shot_blend import LONGEST


STARTS, FLIES, HITS, FADES, ENDS, GONE = (
    'starts', 'flies', 'hits', 'fades', 'ends', 'gone')
# Of a record (0x4AD490 and on): what the shot can do.
STEERED, FOLLOWS = 0x400, 0x800
HIT, THROWN, GUARDS = 36, 51, (43, 44)  # states of a fighter
SPECIAL = 54
CLEAR = 2.0                             # 256 of 128: goes around (8 bits)
NEAR = 10.0                             # so close it does not turn
HIGH = 10.0                             # what it aims at, above the feet


def follow(angle, wanted, step, widest):
    """0x3DC330: the numbers as they are, so not across half a turn."""
    if abs(wanted - angle) > widest:
        return angle
    way = math.fmod(wanted - angle, math.tau)
    if abs(way) <= step:
        return wanted
    return angle + (step if way % math.tau < math.pi else -step)


# The models of the shots of each fighter: named after the motions.
MODELS = {2: ('e02244', 'e02245', 'e02340'),
          3: ('e03252', 'e03253', 'e03254', 'e03343'),
          4: ('e04268', 'e04269'),
          5: ('e05255', 'e05308', 'e05344'),
          9: ('e09248', 'e09250', 'e09251', 'e09304', 'e09342'),
          10: ('e10260', 'e10346', 'e10401'),
          11: ('e09250', 'e09304', 'e09342', 'e11272'),
          12: ('e12273', 'e12319', 'e12349'),
          22: ('e22276',), 23: ('e23282', 'e23353'),
          24: ('e25352', 'e24286', 'e24354'), 25: ('e25352',),
          26: ('e26289',),
          27: ('e05255', 'e05344'),
          29: ('e02244', 'e02245', 'e02340', 'e29291'),
          30: ('e03252', 'e03253')}
# Effects of special moves that run where, or along with what, begins them.
FLARES = {22: ('eff/e22/e22278',),
          26: ('eff/e26/e26288', 'eff/e26/e26290', 'eff/e26/e26356'),
          27: ('eff/e27/e27294', 'eff/e27/e27295'),
          28: ('eff/e28/e28355',), 30: ('eff/e30/e30292',)}
THINNER = 1.0, 0.8, 0.5                 # of a row, one after the other


def model(name):
    return 'eff/%s/%s' % (name[:3], name)


# The same for the moves that a card teaches.
TAUGHT_MODELS = {
    8: 'e02245', 14: 'e09251', 17: 'e03254', 19: 'e05256', 22: 'e10346',
    31: 'e04268', 35: 'e11272', 40: 'e22276', 63: 'e01300', 64: 'e01301',
    65: 'e02302', 67: 'e09304', 68: 'e09305', 69: 'e03306', 70: 'e03307',
    71: 'e05308', 72: 'e05309', 73: 'e10310', 74: 'e10311', 79: 'e11316',
    80: 'e11317', 81: 'e12318', 82: 'e12319', 85: 'e25322', 88: 'e26325',
    90: 'e11379', 133: 'e01370', 135: 'e02372', 136: 'e09373', 137: 'e03253',
    139: 'e10376', 142: 'e11379', 143: 'e12349', 144: 'e22381',
    145: 'e02340', 151: 'e26388', 152: 'e29389', (2, 66): 'e02303',
    (4, 66): 'e04314'}
TAUGHT_FLARES = {
    57: 'eff/e27/e27294', 78: 'eff/e04/e04315', 79: 'eff/e11/e11316',
    85: 'eff/e25/e25322', 86: 'eff/e01/e01323', 87: 'eff/e26/e26324',
    88: 'eff/e26/e26325', 89: 'eff/e00/e00326', 133: 'eff/e01/e01370',
    141: 'eff/e04/e04378', 148: 'eff/e23/e23385', 149: 'eff/e23/e23386',
    151: 'eff/e26/e26388', 153: 'eff/e27/e27390', (2, 66): 'eff/e02/e02303',
    (4, 66): 'eff/e04/e04314'}


def _taught(table, number, shared, own):
    kinds = [kind for moves, bits in (
        (SHARED, shared), (CARD_MOVES.get(number, ()), own))
             for place, (kind, *_rest) in enumerate(moves) if (
                 bits >> place & 1)]
    return [table[key] for kind in kinds for key in (kind, (number, kind)) if (
        key in table)]


def models(number, shared=0, own=0):
    """What its shots look like, and those of the moves that it was taught."""
    return {*MODELS.get(number, ()), *_taught(
        TAUGHT_MODELS, number, shared, own)}


def flares(number, shared=0, own=0):
    return {*FLARES.get(number, ()), *_taught(
        TAUGHT_FLARES, number, shared, own)}


class c_shot_kind:
    """72 bytes of the ELF, in their order."""

    def __init__(self, flags, speed, radius, wide, stage, cone, looks, turns,
                 widest, steers=0.0, count=1, pause=4, life=180, at=None):
        self.m_at = at                              # where in the ELF
        self.m_flags, self.m_speed = flags, speed
        self.m_radius, self.m_wide, self.m_stage = radius, wide, stage
        self.m_cone, self.m_looks = cone, looks
        self.m_turns, self.m_widest, self.m_steers = turns, widest, steers
        self.m_count, self.m_pause, self.m_life = count, pause, life


class c_shot:
    m_kind, m_rises = 'shot', 'last'        # at which hit the next level
    FADE = 0.1                              # less to be seen in a frame
    STAYS = False                           # goes on after its last hit
    m_carries = None                    # a part of its owner, and how it lies

    def __init__(self, owner, data, hits, bone, offset=(0.0, 0.0, 0.0),
                 level=1, look=None, turn=0.0, pitch=None, spin=0.0):
        """`look` is its model, `turn` how it is turned at first."""
        self.m_owner, self.m_target = owner, owner.m_other
        self.m_number, self.m_data = owner.m_moves.m_number, data
        self.m_hits, self.m_level, self.m_began = hits, level, level
        self.m_bone, self.m_offset, self.m_look = bone, offset, look
        self.m_pitch = self.m_tilt = 0.0 if pitch is None else pitch
        self.m_yaw, self.m_turned = owner.m_angle + turn, turn
        self.m_aims = data.m_cone and pitch is None
        # How it turns about its axes in a frame, or only about its way.
        self.m_spin = spin if isinstance(spin, tuple) else (0.0, 0.0, spin)
        self.m_age, self.m_hit_before, self.m_after = 0, False, []
        self.m_aim = self.m_target          # whom it follows
        self.m_life, self.m_count = data.m_life, data.m_count
        self.m_flags = data.m_flags         # stay when the record changes
        self.m_state, self.m_solid, self.m_wait = STARTS, True, 0
        self.m_spent = self.m_firm = False
        self.m_deaf = 0                     # so long the stage is not met
        self.m_slower = 1.0
        self.m_shown, self.m_size = 1.0, (data.m_looks,) * 3
        self.m_place = self.m_from = None

    def fired(self):
        """What the comparison with the original looks at."""
        return (self.m_data.m_at, self.m_began, self.m_bone, *self.m_offset,
                self.m_tilt, self.m_turned)

    def flare(self, name, group=0, along=False):
        """0x389B10: an effect where it is, which maybe goes along."""
        self.m_owner.m_flares.append((
            name, self if along else self.lies(), group))

    def lies(self):
        return self.m_place, self.m_yaw, self.m_pitch, self.m_size[0]

    # -- the way it goes ----------------------------------------------------

    def start(self, place):
        """0x3D1C90"""
        x, _y, z = self.m_owner.m_position
        self.m_place = np.array(place, float)
        self.m_from = np.array((x, self.m_place[1], z), float)
        if self.m_aims:                             # 0x3D1280
            there = self._there()
            way = (there[0] - x, self._goal()[1] - self.m_place[1],
                   there[2] - z)
            cone = self.m_data.m_cone
            self.m_pitch = max(-cone, min(cone, math.atan2(-way[1], max(
                5.0, math.hypot(way[0], way[2])))))
        self.m_state = FLIES

    def _there(self):
        return self.m_target.m_position

    def _goal(self):
        x, y, z = self.m_aim.m_position
        return np.array((x, y - self.m_aim.m_moves.m_height + HIGH, z))

    def ahead(self):
        flat = math.cos(self.m_pitch)
        return np.array((flat * math.sin(self.m_yaw), -math.sin(self.m_pitch),
                         flat * math.cos(self.m_yaw)))

    def step(self):
        """0x3D0D70"""
        self.m_age += 1
        if self.m_state in (FLIES, HITS):
            self.fly()
            if self.m_state == HITS:                # 0x3B6C80
                self.m_wait -= 1
                if self.m_wait <= 0:
                    self.m_state, self.m_solid = FLIES, True
                    self.m_slower = 1.0
        elif self.m_state == FADES:
            self.m_shown -= self.FADE
            if self.m_shown <= 1e-6:
                self.m_state = GONE
        elif self.m_state == ENDS:
            self.m_state = GONE
        self.m_life -= 1

    def fly(self):
        """0x3B6DF0"""
        held = self.m_owner.m_seen[0][1] if (
            self.m_flags & STEERED) else 0
        if held & 3 and self.m_state != HITS:       # 0x3D1350
            self.m_yaw += self.m_data.m_steers * (1 if held & 1 else -1)
        elif self.m_flags & FOLLOWS and not held & 3:
            self._follow()
        self.m_from = self.m_place if self.m_age > 1 else self.m_from
        self.m_place = self.m_place + self.ahead() * (
            self._pace() * self.m_slower)
        if self.m_life <= 0:
            self.m_state = FADES
            self.m_solid = False

    def _follow(self):
        """0x3D1070"""
        x, y, z = self._goal() - self.m_place
        if math.hypot(x, z) >= NEAR:
            (rises, turns), widest = self._turns(), self.m_data.m_widest
            self.m_pitch = follow(self.m_pitch, math.atan2(
                -y, math.hypot(x, z)), rises, widest)
            self.m_yaw = follow(
                self.m_yaw, math.atan2(x, z), turns, widest)

    def _pace(self):
        return self.m_data.m_speed

    def _turns(self):
        """How fast it follows up and down, and to the sides."""
        return self.m_data.m_turns, self.m_data.m_turns

    # -- what it meets ------------------------------------------------------

    def meet(self, stage=False, body=False):
        """0x3B6BE0, 0x3DF930: a body, the stage, or else a blow or shot."""
        self.m_firm = stage or body
        self.m_level = self.rise()
        self.m_hit_before = self.m_hit_before or self.m_firm or (
            self.m_rises == 'last')
        self.m_count -= 1
        self.m_solid = False
        if self.m_count > 0:
            self.m_state, self.m_wait = HITS, self.m_data.m_pause
            self.m_slower = 0.0 if stage else 0.1
        elif self.STAYS:                            # 0x3DC620
            self.m_solid = True
        else:
            self.m_state = ENDS

    PARTS = None

    def shows(self, name):
        """Whether a part of its model is to be seen now."""
        if name.startswith(('Fi', 'Fl')):           # at the hand
            return False
        if self.PARTS is None or not name.startswith(self.PARTS[0]):
            return True
        letters, frames = self.PARTS[1:]
        return name[-1] == letters[self.m_age // frames % len(letters)]

    def rise(self):
        """The hit after this one."""
        first = not self.m_hit_before
        if self.m_rises == 'last':
            first = 2 <= self.m_data.m_count == self.m_count
        return self.m_level + first

    def hit(self):
        return self.m_hits[self.m_level] if not self.m_spent and (
            self.m_level < len(self.m_hits)) else None

    def touch(self):
        """0x3CFA20: whom it hurt last is not hurt again."""
        self.m_spent = self.STAYS and self.m_count <= 1

    def part(self, _name):
        """How a part of its model is turned, how large it is, how clear."""
        return 0.0, (1.0,) * 3, 1.0

    def copies(self, _name):
        """How far ahead of its place a part of its model is seen."""
        return (0.0,)

    def seen(self, name):
        """How far ahead, turned, how large and how clear, for each copy."""
        part = self.part(name)
        return [(ahead, *part) for ahead in self.copies(name)]

    def pieces(self):
        return [] if self.m_place is None else [(self.m_from, self.m_place)]


class c_ray(c_shot):
    """0x3B1CA0: part of a row that turns along with who fires it."""
    m_phase, m_guided = 0, True

    def start(self, place):
        aimed, self.m_pitch = self.m_pitch, 0.0
        self.m_way = self.ahead()                   # not up or down yet
        self.m_pitch = aimed
        super().start(place)
        self.m_begin, self.m_frames = self.m_place, 0
        self.m_move = self.m_owner.m_attack
        thin = THINNER[min(self.m_phase, 2)] * self.m_data.m_looks
        self.m_size = thin, thin, self.m_data.m_looks

    def fly(self):
        """0x3B1AC0"""
        self.m_frames += 1
        self.m_from = self.m_place if self.m_frames > 1 else self.m_from
        self.m_place = self.m_begin + self.m_way * (
            self.m_frames * self.m_data.m_speed)
        # Until its owner is out of the move, and then never again.
        self.m_guided = self.m_guided and (
            self.m_owner.m_state == SPECIAL and (
                self.m_owner.m_attack is self.m_move))
        if self.m_guided:
            self.m_yaw = self.m_owner.m_angle
        self.m_way = self.ahead()                   # seen a frame later
        if self.m_life <= 0:
            self.m_state, self.m_solid = ENDS, False


class c_first(c_shot):
    """0x3BFE60: its first hit is another one than the rest."""
    m_rises = 'first'
    # The fist of 16, and how it lies in the light: a quarter about x, then
    # about y (0x4AEC10).
    FIST = 'MeshRWeapon', (0.0, 0.0, -1.0), (-0.5, -0.5, -0.5, 0.5)

    def rise(self):
        return super().rise() if self.m_firm else self.m_level

    def carry_fist(self):
        self.m_carries = self.FIST


class c_lengthens(c_first):
    """0x3C98A0: looks longer the further it is from where it began."""

    def start(self, place):
        super().start(place)
        self.m_begin, self.m_long = self.m_place, 0.0
        self.m_size = (self.m_data.m_looks,) * 2 + (0.0,)

    def fly(self):
        super().fly()
        self.m_long = min(1.0, float(np.linalg.norm(
            self.m_place - self.m_begin)) / (40 * self.m_data.m_looks))
        self.m_size = (*self.m_size[:2], self.m_data.m_looks * self.m_long)


class c_corner(c_shot):
    """0x3B8150: beside the opponent it stops, and goes on toward it."""
    NEAR, FROM, TO, WAITS = 4.0, math.radians(80), math.radians(100), 10

    def start(self, place):
        super().start(place)
        self.m_phase, self.m_still = 0, 0

    def fly(self):
        """0x3B83B0"""
        if self.m_phase == 0:
            x, _y, z = np.array(self.m_aim.m_position) - self.m_place
            off = math.remainder(self.m_yaw - math.atan2(x, z), math.tau)
            if math.hypot(x, z) > self.NEAR and (
                    self.FROM <= abs(off) <= self.TO):
                self.m_phase, self.m_still = 1, self.WAITS
                self.m_yaw = math.remainder(self.m_yaw - math.copysign(
                    math.pi / 2, off), math.tau)
        elif self.m_phase == 1:
            self.m_still -= 1
            if self.m_still <= 0:
                self.m_phase = 2
        slower = self.m_slower
        if self.m_phase == 1:
            self.m_slower = 0.0
        super().fly()
        self.m_slower = slower


class c_guided(c_shot):
    """0x3C0680: waits while the button is held, then goes for the other."""
    WAITS, FAR, LEFT = 45, 110.0, 300
    BEATS, SWELLS = 0.05235988, 0.2
    LOST = 36, 51                           # hit, or thrown

    def __init__(self, *arguments, button=0, **more):
        super().__init__(*arguments, **more)
        self.m_button, self.m_held, self.m_let_go = button, True, False
        self.m_beat = 0.0

    def rise(self):
        return self.m_level

    def fly(self):
        owner = self.m_owner
        if not owner.m_seen[0][0] & self.m_button:
            self.m_held = False
        if self.m_let_go:
            super().fly()
        elif owner.m_state in self.LOST:
            self.m_state, self.m_solid = FADES, False
            return
        elif self.m_age >= self.WAITS and not self.m_held:
            self.m_let_go, self.m_life = True, self.LEFT
            x, y, z = self._there() - self.m_place
            self.m_yaw = math.atan2(x, z)
            self.m_pitch = math.atan2(-y, math.hypot(x, z))
            owner.sound_far(52)
        elif self.m_life <= 0 or math.dist(
                self.m_place, owner.m_position) >= self.FAR:
            self.m_state, self.m_solid = FADES, False
        self.m_beat = (self.m_beat + self.BEATS) % math.pi
        self.m_size = (self.m_data.m_looks * (
            1 + self.SWELLS * math.sin(self.m_beat)),) * 3


class c_kiai(c_shot):
    """0x3A85F0, 0x3A8EF0: a gust that is there at once, in four balls."""
    STAYS, m_rises, SHOWS, OVER, HIGH = True, None, 4, 15, 13.0
    # How far ahead each ball is, how large, light, heavy and as a Super
    # Saiyan (0x4AC1F0, 0x4AC230), and how much larger both are in the world.
    BALLS = (((10.0, 20.0, 29.0, 50.0), (15.0, 15.0, 19.0, 30.0)),
             ((12.0, 30.0, 55.0, 90.0), (20.0, 20.0, 25.0, 30.0)),
             ((13.0, 26.0, 38.0, 62.0), (19.5, 19.5, 24.7, 39.0)),
             ((15.0, 36.0, 64.0, 102.0), (26.0, 26.0, 32.5, 39.0)))
    PART = 0.445, 0.39
    # Of its rings: how far ahead, and how large (0x4AC130, 0x4AC070).
    RINGS = (
        ((0.53, (4.0, 4.06, -20.52)), (1.07, (6.2, 9.94, -12.36)),
         (5.87, (4.33, 5.02, -19.98)), (6.5, (10.74, 11.42, -12.98)),
         (11.3, (5.7, 6.77, -25.36)), (12.91, (15.18, 12.32, -14.65)),
         (19.35, (7.1, 7.93, -32.92)), (20.46, (18.11, 13.18, -18.66))),
        ((7.46, (1.98, 3.98, -29.65)), (8.07, (4.55, 10.18, -21.25)),
         (18.19, (2.65, 5.05, -31.45)), (19.29, (7.36, 11.93, -21.25)),
         (29.25, (3.37, 5.75, -32.27)), (30.51, (10.09, 13.06, -21.25)),
         (41.35, (4.08, 6.33, -33.63)), (40.47, (12.54, 13.23, -29.88))))
    FURTHER, LARGER = (1.0, 2.0), (1.0, 1.25)       # 0x4FC630

    def __init__(self, *arguments, heavy=False, golden=False, **more):
        super().__init__(*arguments, **more)
        self.m_heavy, self.m_golden = heavy, golden
        self.m_balls = self.BALLS[heavy + 2 * golden]

    def rise(self):
        return self.m_level

    def fly(self):
        self.m_from = self.m_place
        if self.m_age >= self.OVER:
            self.m_state = ENDS

    def radii(self):
        return [wide * self.PART[self.m_heavy] for wide in self.m_balls[1]]

    def pieces(self):
        """0x3A89F0"""
        part, way = self.PART[self.m_heavy], self.ahead()
        balls = [self.m_place + way * far * part + (0.0, wide * part, 0.0)
                 for far, wide in zip(*self.m_balls)]
        return [(ball, ball) for ball in balls]

    def shows(self, name):
        return name == 'BdAA'

    def seen(self, _name):
        shown = 2 * max(1, min(self.SHOWS, self.m_age))
        clear = 1.0 if self.m_age < self.SHOWS else max(
            0.0, 1 - (self.m_age - self.SHOWS) / 8)
        far, large = self.FURTHER[self.m_golden], self.LARGER[self.m_golden]
        return [((self.HIGH, ahead * far), 0.0, tuple(
            part * large for part in size), clear)
                for ahead, size in self.RINGS[self.m_heavy][:shown]]


class c_returns(c_first):
    """0x3CA040: flies, stops, and comes back to who threw it."""
    AWAY, LESS, MORE, FAST, CLOSE = 60, 0.1, 0.1, 1.5, 5.0

    def __init__(self, owner, data, hits, bone, offset, level, back, **more):
        super().__init__(owner, data, hits, bone, offset, level, **more)
        self.m_back, self.m_phase, self.m_time = back, 0, self.AWAY
        self.m_fast = data.m_speed

    def rise(self):
        return 2 if self.m_firm and not self.m_hit_before else self.m_level

    def fly(self):
        """0x3CA8A0"""
        if self.m_owner.m_state in (HIT, THROWN):
            self.m_state, self.m_solid = FADES, False
            return
        if self.m_phase in (0, 1):
            self.m_time -= self.m_phase or 0
            self.m_phase = self.m_phase or 1
            if self.m_time <= 0:
                self.m_phase = 3
        elif self.m_phase == 3:
            self.m_fast -= self.LESS
            if self.m_fast <= 0:
                self.m_fast, self.m_phase = 0.0, 4
                self.m_aim, self.m_data = self.m_owner, self.m_back
                self.m_life = self.m_data.m_life
                x, y, z = np.array(self.m_owner.m_position) - self.m_place
                self.m_yaw = math.atan2(x, z)
                self.m_pitch = math.atan2(-y - HIGH, math.hypot(x, z))
        elif self.m_phase == 4:
            self.m_fast += self.MORE
            if self.m_fast >= self.FAST:
                self.m_fast, self.m_phase = self.FAST, 5
        elif np.linalg.norm(np.array(
                self.m_owner.m_position) - self.m_place) <= self.CLOSE:
            self.m_state, self.m_solid = FADES, False
            return
        slower = self.m_slower
        self.m_slower *= self.m_fast / self.m_data.m_speed
        super().fly()
        self.m_slower = slower


class c_grows(c_shot):
    """0x3C8D80: over the hand as long as it is held, and then thrown."""
    SMALL, MOST, MORE = 4.0, 40.0, 0.3
    PARTS = 'BdA', 'ABCDEFGH', 2        # one of them at a time, for 2 frames

    def __init__(self, owner, data, hits, bone, offset, level, thrown,
                 goes_on, **more):
        super().__init__(owner, data, hits, bone, offset, level, **more)
        self.m_first, self.m_thrown = data, thrown
        self.m_goes_on, self.m_held = goes_on, True
        self.m_wide, self.m_move, self.m_off = self.SMALL, owner.m_attack, None
        self._grown()

    def _grown(self):
        size = self.m_wide / 4
        self.m_data = data = copy.copy(self.m_first)
        data.m_radius *= size
        data.m_wide *= size
        data.m_stage *= size
        self.m_size = (size,) * 3

    def _grows(self):
        if self.m_wide <= self.MOST:
            self.m_wide = min(self.MOST, self.m_wide + self.MORE)

    def rise(self):
        return 4 if self.m_firm and not (
            self.m_held or self.m_hit_before) else self.m_level

    def let_fly(self):
        """When the button is let go, unless it is gone by then."""
        if self.m_held and self.m_state in (FLIES, HITS):
            self.throw()

    def throw(self):
        """0x3C9020, 0x3C90F0: at the opponent, not too steeply."""
        x, y, z = self._goal() - self.m_place
        cone = self.m_thrown.m_cone
        self.m_yaw = math.atan2(x, z)
        self.m_pitch = max(-cone, min(cone, math.atan2(
            -y, math.hypot(x, z))))
        self.m_held, self.m_hit_before, self.m_level = False, False, 3
        self.m_first = self.m_thrown
        self.m_life, self.m_count = self.m_first.m_life, self.m_first.m_count

    def fly(self):
        """0x3C94C0"""
        owner = self.m_owner
        if self.m_held:
            if self.m_off is None:
                self.m_off = self.m_place - owner.m_position
            if owner.m_attack is not self.m_move:
                self.m_state, self.m_solid = FADES, False
                return
            self._grows()
            self.m_deaf = 5
            self.m_from = self.m_place
            self.m_place = self.m_off + owner.m_position
            if self.m_life <= 0:
                self.m_state, self.m_solid = FADES, False
        else:
            if self.m_goes_on:
                self._grows()
            super().fly()
        self._grown()

    def pieces(self):
        """Its middle is above the hand."""
        up = np.array((0.0, 2 * self.m_size[0], 0.0))
        return [(a + up, b + up) for a, b in super().pieces()]


class c_late(c_shot):
    """0x3DEAF0: what bursts where another ended; it hurts a little later."""
    WAITS = 10

    def start(self, place):
        super().start(place)
        self.m_solid, self.m_time = False, 0

    def fly(self):
        """0x3DEA30"""
        self.m_time += 1
        if self.m_time == self.WAITS:
            self.m_solid = True
        super().fly()


class c_bursts(c_shot):
    """0x3DE390: waits in the air, flies, and bursts wherever it ends."""
    WAITS = 12

    def __init__(self, owner, data, hits, bone, offset, level, burst, **more):
        super().__init__(owner, data, hits, bone, offset, level, **more)
        self.m_burst, self.m_time = burst, 0

    def start(self, place):
        super().start(place)
        self.m_solid = False

    def fly(self):
        """0x3DED90"""
        if self.m_time < self.WAITS:
            if self.m_owner.m_state in (HIT, THROWN):
                self.m_state = GONE
                return
            self.m_time += 1
            if self.m_time == self.WAITS:
                self.m_solid = True
                self.m_owner.sound_far(40)
        slower = self.m_slower
        if self.m_time < self.WAITS:
            self.m_slower = 0.0
        super().fly()
        self.m_slower = slower
        self.m_size = (self.m_data.m_looks * self.m_time / self.WAITS,) * 3
        if self.m_state == FADES:
            self._end()

    def meet(self, stage=False, body=False):
        super().meet(stage, body)
        self._end()

    def _end(self):
        """0x3DE6F0"""
        self.m_state = ENDS
        self.m_after.append(c_late(
            self.m_owner, self.m_burst, self.m_hits, self.m_bone, level=2,
            pitch=0.0))
        self.m_owner.sound_far(40)


class c_big_burst(c_late):
    """0x3A9210, 0x3A93E0: the burst of the Big Bang Attack, which grows."""
    STAYS, m_rises = True, None
    BEATS, SWELLS = 5, 0.1

    def start(self, place):
        super().start(place)
        self.m_size = (0.0,) * 3

    def shows(self, name):
        return name in ('BlAB', 'BlAC', 'BdCA')

    def part(self, _name):
        beat = math.sin(math.pi * (self.m_age % self.BEATS) / self.BEATS)
        return 0.0, (1 + self.SWELLS * beat,) * 3, 1.0

    def rise(self):
        return self.m_level

    def fly(self):
        super().fly()
        self.m_size = (self.m_data.m_looks * min(
            1.0, self.m_time / self.WAITS),) * 3


class c_big_bang(c_shot):
    """0x3C0AD0: bursts wherever it ends."""

    def shows(self, name):
        return name in ('BlAA', 'BdAA')

    def fly(self):
        super().fly()
        if self.m_state == FADES:
            self._end()

    def meet(self, stage=False, body=False):
        super().meet(stage, body)
        self._end()

    def __init__(self, owner, data, hits, bone, offset, level, burst, **more):
        super().__init__(owner, data, hits, bone, offset, level, **more)
        self.m_burst = burst

    def _end(self):
        """0x3C0C60"""
        self.m_state = ENDS
        self.m_after.append(c_big_burst(
            self.m_owner, self.m_burst, self.m_hits, self.m_bone,
            level=self.m_level + 1, look=self.m_look, pitch=0.0))
        self.m_owner.sound_far(40)


class c_stalks(c_shot):
    """0x3C0E30, 0x3C1170: a light one gets faster, a heavy one slower."""
    CHANGES = (0.01, 3.0), (-0.005, 0.5)            # 0x4FC6EC

    def __init__(self, *arguments, heavy=False, light=None, **more):
        """`light` is the effect that goes along."""
        super().__init__(*arguments, **more)
        self.m_heavy, self.m_pace, self.m_light = heavy, 1.0, light

    def rise(self):
        return self.m_level

    def start(self, place):
        super().start(place)
        if self.m_light:
            self.flare(self.m_light, 0, True)

    def fly(self):
        more, most = self.CHANGES[self.m_heavy]
        self.m_pace = (max if self.m_heavy else min)(
            most, self.m_pace + more)
        super().fly()

    def _pace(self):
        return self.m_data.m_speed * self.m_pace


class c_worn:
    """0x222220: a light around a fighter who dashes in it; it hits nobody."""
    SPIN = math.radians(5)                  # about the way it goes
    AHEAD, m_state, m_shown = 5.0, FLIES, 1.0
    m_spin, m_size = (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)

    def __init__(self, fighter, look):
        self.m_fighter, self.m_look, self.m_age = fighter, look, 0

    m_place = property(lambda self: tuple(self.m_fighter.m_position))
    m_yaw = property(lambda self: self.m_fighter.m_angle)
    m_pitch = property(lambda self: self.m_fighter.m_tumble)

    def step(self):
        self.m_age += 1

    def shows(self, name):
        return not name.startswith('Fi')

    def seen(self, _name):
        return [(self.AHEAD, self.SPIN * self.m_age, (1.0, 1.0, 1.0), 1.0)]


class c_wheel(c_worn):
    """0x2264A0: what a turning staff looks like, around her."""
    TURNS, UP = math.radians(30), 18.0      # 0x4F83E8
    m_pitch = 0.0

    @property
    def m_place(self):
        return tuple(self.m_fighter.reach(
            self.m_fighter, 'Ground', (0.0, self.UP, 0.0)))

    @property
    def m_yaw(self):
        return self.m_fighter.m_angle + self.TURNS * self.m_age

    def seen(self, _name):
        return [(0.0, 0.0, (1.0, 1.0, 1.0), 1.0)]


class c_curve:
    """0x3A4660: a number that changes by key frames."""
    VALUE, SPEED, MORE, LAST, AGAIN = 2, 4, 8, 1, 16

    def __init__(self, keys):
        self.m_keys, self.m_next, self.m_time = keys, 0, 0
        self.m_value = self.m_speed = self.m_more = 0.0

    def step(self):
        if self.m_next < len(self.m_keys):
            value, speed, more, since, flags = self.m_keys[self.m_next]
            if self.m_time >= since:
                if flags & self.VALUE:
                    self.m_value = value
                if flags & self.SPEED:
                    self.m_speed = speed
                if flags & self.MORE:
                    self.m_more = more
                self.m_next += 1
                if flags & self.LAST and flags & self.AGAIN:
                    self.m_next = self.m_time = 0
        self.m_value += self.m_speed
        self.m_speed += self.m_more
        self.m_time += 1


class c_hue:
    """0x3D3408: a color that changes by key frames, and then is gone."""

    def __init__(self, keys):
        self.m_keys, self.m_next, self.m_time = keys, 0, 0
        self.m_value, self.m_speed, self.m_over = [0.0] * 4, (0.0,) * 4, False

    def step(self):
        if self.m_over:
            return
        value, speed, since = self.m_keys[self.m_next]
        if self.m_time >= since:
            self.m_value, self.m_speed = [*value], speed
            self.m_next += 1
            self.m_over = self.m_next == len(self.m_keys)
        else:
            self.m_value = [
                one + more for one, more in zip(self.m_value, self.m_speed)]
        self.m_time += 1


class c_field(c_shot):
    """What stays where it is; its parts grow, turn and fade by curves."""
    PARTS_BY = ()                   # names, and curves: turn, size, how clear

    def __init__(self, *arguments, **more):
        super().__init__(*arguments, **more)
        self.m_parts = []
        self._by(self.PARTS_BY)

    def _by(self, parts):
        self.m_parts = [(names, [None if place is None else c_curve(
            CURVES[place]) for place in places]) for names, *places in parts]

    def fly(self):
        super().fly()
        self._curves()

    def _curves(self):
        for _names, curves in self.m_parts:
            for curve in curves:
                if curve is not None:
                    curve.step()

    def part(self, name):
        for names, (turn, size, clear) in self.m_parts:
            if name in names:
                return (turn.m_value if turn else 0.0, (
                    size.m_value,) * 3 if size else (1.0,) * 3, min(
                        1.0, clear.m_value % CLEAR) if clear else 1.0)
        return super().part(name)


class c_breath(c_field):
    """0x3A3F10: a burst out of the mouth; it takes other shots along."""
    STAYS, WEAK = True, 5
    PARTS_BY = (
        (('HdAA', 'HdBA'), None, 0x4AB5E0, 0x4AB6E0),
        (('HdAB', 'HdAC', 'HdAD', 'HdAE', 'HdBB', 'HdBC', 'HdBD', 'HdBE'),
         None, 0x4AB660, 0x4AB6E0))

    def fly(self):
        super().fly()
        if self.m_life <= self.WEAK:
            self.m_solid = False
        if self.m_life <= 0:
            self.m_state = ENDS


class c_mine(c_field):
    """0x3A4E00: longer and larger the longer it was held back."""
    FADE, GROWS, m_rises = 1 / 15, 0.62, None
    LIGHT = ((('HdAA',), 0x4AB8B0, 0x4AB8F0, 0x4ABA30),
             (('HdBA',), None, 0x4AB9B0, 0x4ABA60))
    HEAVY = ((('HdAA',), 0x4AB8B0, 0x4AB8F0, 0x4ABA90),
             (('HdBA',), None, 0x4AB9B0, 0x4ABAC0))
    AWAY = ((('HdAA',), 0x4B2090, 0x4B20D0, None),
            (('HdBA',), None, 0x4B2150, 0x4B2190))

    def __init__(self, owner, data, hits, bone, offset, level, heavy, held,
                 **more):
        super().__init__(owner, data, hits, bone, offset, level, **more)
        self._by(self.HEAVY if heavy else self.LIGHT)
        least = 50 if heavy else 40
        self.m_life = least + 5 * (held // 6)
        self.m_size = (data.m_looks + self.GROWS * (
            self.m_life - least) / least,) * 3
        self.m_gone = False

    def rise(self):
        return self.m_level

    def step(self):
        super().step()
        if self.m_state == ENDS:                    # 0x3DC760
            self.m_state = FADES
        if self.m_state == FADES:
            if not self.m_gone:
                self.m_gone = True
                clear = self.m_parts[0][1][2]
                self._by(self.AWAY)
                self.m_parts[0][1][2] = clear       # goes down with it
            self._curves()


class c_drill(c_shot):
    """0x3B4EE0: a long beam that goes through everybody."""
    STAYS, FADE, LONG, WHOLE = True, 1 / 30, 97.6, 182.6
    LEAVES = 80.0
    RINGS, APART, LATER = 'BdBA', 13.0, 4

    def __init__(self, *arguments, **more):
        super().__init__(*arguments, **more)
        self.m_like = LONGEST if self.m_level == 3 else None

    def start(self, place):
        super().start(place)
        self.m_begin = self.m_place

    def rise(self):
        return self.m_level + (0 if self.m_hit_before else 3)

    def step(self):
        super().step()
        if self.m_state == FADES:                   # 0x3B5DB0: goes on
            self.m_place = self.m_place + self.ahead() * self.m_data.m_speed

    def _far(self):
        return float(np.linalg.norm(self.m_place - self.m_begin))

    def whole(self):
        """0x3B5A48: does it leave the hand soon?"""
        return self.m_place is not None and (
            self._far() >= self.WHOLE - self.LEAVES)

    def over(self):
        return self.m_state in (FADES, ENDS, GONE)

    def pieces(self):
        """0x3B5AA0: as long as it has come, up to its whole length."""
        if self.m_place is None:
            return []
        most = self.LONG * self.m_data.m_looks
        tail = self.m_begin if self._far() < most else (
            self.m_place - self.ahead() * most)
        return [(tail, self.m_place)]

    def part(self, name):
        """0x3B5560, 0x3B58F0"""
        if name == self.RINGS:
            return math.radians(13.33) * self.m_age, (1.0,) * 3, 1.0
        long = min(1.0, self._far() / (self.WHOLE * self.m_data.m_looks))
        return math.radians(10) * self.m_age, (1.0, 1.0, (
            long if name.startswith('Bd') else 1.0)), 1.0

    def copies(self, name):
        """0x3B5870: rings behind its head, one after the other."""
        if name != self.RINGS:
            return super().copies(name)
        most, wait = (6, 5) if self.m_level == 3 else (8, self.LATER)
        return [-self.APART * ring for ring in range(
            min(most, 1 + self.m_age // wait))]


class c_spit(c_shot):
    """0x3B9000, 0x3B9C20: out of the mouth, up at an angle."""

    def shows(self, name):
        return name == ('HdBA' if self.m_began == 2 else 'HdAA')

    def start(self, place):
        super().start(place)
        self.m_pitch = math.radians(-50)


class c_beamlet(c_shot):
    """0x3BAA50: as long as it has come, and shorter with each hit."""
    m_rises, LONG = None, 65.0

    def start(self, place):
        super().start(place)
        self.m_begin, self.m_size = self.m_place, self.m_size[:2] + (0.0,)

    def rise(self):
        return self.m_level

    def fly(self):
        super().fly()
        looks = self.m_data.m_looks
        left = max(0, self.m_count) / self.m_data.m_count
        self.m_size = looks, looks, looks * min(left, float(np.linalg.norm(
            self.m_place - self.m_begin)) / (self.LONG * looks))


class c_held(c_shot):
    """A disc that stays with who throws it, until it is thrown."""
    BIGGER, m_rises = 0.25, None

    def __init__(self, *arguments, **more):
        super().__init__(*arguments, **more)
        self.m_held, self.m_more = True, 0          # one that was held long
        self.m_move, self.m_off = self.m_owner.m_attack, None
        self.m_shown_size = 0.0

    def rise(self):
        return self.m_level

    def shows(self, name):
        """0x3BD380"""
        return name == ('BdAB' if self.m_more else 'BdAA')

    def stays(self):
        """Whether its owner still does the move."""
        if self.m_owner.m_attack is not self.m_move:
            self.m_state, self.m_solid = FADES, False
        return self.m_state != FADES

    def grows(self):
        if self.m_shown_size < 1:
            self.m_shown_size += self.BIGGER
        self.m_size = self.m_shown_size, 0.5, self.m_shown_size

    def charge(self):
        self.m_more = 1
        self.m_level += 1

    def go(self, record, level, pitch, yaw):
        self.m_held, self.m_data = False, record
        self.m_level, self.m_flags = level, self.m_flags | record.m_flags
        self.m_life, self.m_count = record.m_life, record.m_count
        self.m_pitch, self.m_yaw = pitch, yaw
        self.m_spin, self.m_spent, self.m_solid = (0.0, 8.0, 0.0), False, True

    def aims(self, cone):
        """0x3BD190: up or down, and to the side."""
        x, y, z = self._goal() - self.m_place
        return max(-cone, min(cone, math.atan2(
            -y, math.hypot(x, z)))), math.atan2(x, z)


class c_disc(c_held):
    """0x3BCFA0: cuts through everybody."""
    STAYS, DEAF = True, 5

    def fly(self):
        """0x3BD600"""
        if self.m_held:
            if not self.stays():
                return
            if self.m_off is None:
                self.m_off = self.m_place - self.m_owner.m_position
            self.grows()
            self.m_place = self.m_off + self.m_owner.m_position
        super().fly()

    def meet(self, stage=False, body=False):
        super().meet(stage, body)
        if self.m_held:                             # 0x3BD530: once more
            self.m_off = self.m_place - self.m_owner.m_position

    def throw(self, record, aimed):
        """0x3BD270"""
        self.go(record, 3 + self.m_more, *aimed)
        self.m_deaf = self.DEAF


class c_circler(c_held):
    """0x3CB080: circles around who made it, wider and wider."""
    DEAF, SPEED = 10, math.radians(10.25)

    def __init__(self, owner, data, hits, bone, offset, level, index, thrown,
                 **more):
        super().__init__(owner, data, hits, bone, offset, level, **more)
        self.m_index, self.m_far, self.m_round = index, 0.0, 0.0
        self.m_leaves, self.m_next = False, thrown
        self.m_level += 2 * (index > 0)

    def fly(self):
        """0x3CB760"""
        if not self.m_held:
            return super().fly()
        if not self.stays():
            return None
        owner = self.m_owner
        if self.m_off is None:
            self.m_off = self.m_place - owner.m_position
            self.m_old = owner.m_angle
        self.m_far += self.m_data.m_speed * self.m_slower
        self.m_round += self.SPEED * (-1 if self.m_index % 2 else 1)
        turn = owner.m_angle - self.m_old
        if turn:
            x, y, z = self.m_off
            sine, cosine = math.sin(turn), math.cos(turn)
            self.m_off = np.array((x * cosine + z * sine, y,
                                   z * cosine - x * sine))
            self.m_old = owner.m_angle
        way = owner.m_angle + self.m_round
        self.m_from = self.m_place
        self.m_place = self.m_off + owner.m_position + np.array((
            self.m_far * math.sin(way), 0.0, self.m_far * math.cos(way)))
        self.grows()
        self.m_deaf = self.DEAF
        if self.m_leaves:
            self._throw(self.m_next)
        return None

    def _throw(self, record):
        """0x3CB2A0: each at the opponent, but not too steeply."""
        if self.m_held and self.m_state in (FLIES, HITS):
            _pitch, yaw = self.aims(record.m_cone)
            self.go(record, 3 + 2 * (self.m_index > 0) + self.m_more,
                    _pitch, yaw)
            self.m_owner.sound_far(55)


class c_falling(c_shot):
    """With a weight: it only goes on, and falls."""
    PULL = 0.0

    def start(self, place):
        super().start(place)
        self.m_move = self.ahead() * self.m_data.m_speed
        self.m_brake = np.zeros(3)

    def fly(self):
        self.m_from = self.m_place if self.m_age > 1 else self.m_from
        self.m_place = self.m_place + self.m_move * self.m_slower
        self.m_move = self.m_move + self.m_brake
        stopped = self.m_move * self.m_brake > 0
        self.m_move[stopped] = self.m_brake[stopped] = 0.0
        self.m_move[1] += self.PULL
        if self.m_life <= 0:
            self.m_state, self.m_solid = FADES, False

    def busy(self):
        return self.m_state != GONE


class c_lob(c_falling):
    """0x3BD7B0: a ball that comes apart in the air."""
    PULL, EVERY, PARTS_OF, m_rises = -0.04, 5, 5, None
    # To which side each of them goes, by the command (0x4AE6F0).
    WAYS = tuple(math.radians(-35 * part) for part in range(5))

    def __init__(self, owner, data, hits, bone, offset, level, side, falls,
                 burns, **more):
        super().__init__(owner, data, hits, bone, offset, level, **more)
        self.m_side, self.m_falls, self.m_burns = side, falls, burns
        self.m_gone, self.m_time = 0, 0

    def rise(self):
        return self.m_level

    def fired(self):
        return (*super().fired()[:-1], self.m_yaw)

    def shows(self, name):
        return name == 'BdAA'

    def step(self):
        """0x3BDBE0"""
        if self.m_state != FADES:
            super().step()
            if self.m_state == FADES:
                self.m_owner.sound_far(32, True)
            return
        self.m_age += 1
        self.m_shown = 0.0
        self.m_time -= 1
        if self.m_time > 0:
            return
        self.m_time = self.EVERY
        way = self.WAYS[self.m_gone] * (-1 if self.m_side else 1)
        self.m_after.append(c_scatters(
            self.m_owner, self.m_falls, self.m_hits, self.m_bone,
            (0.0, 0.0, 0.0), self.m_gone + 2, burns=self.m_burns,
            index=self.m_gone, look=self.m_look, spin=20,
            yaw=self.m_yaw + way))
        self.m_gone += 1
        if self.m_gone == self.PARTS_OF:
            self.m_state = GONE


class c_scatters(c_falling):
    """0x3BE090: falls, and burns where it lands."""
    PULL, m_rises = -0.5, None

    def __init__(self, owner, data, hits, bone, offset, level, burns, index,
                 yaw=None, **more):
        super().__init__(owner, data, hits, bone, offset, level,
                         pitch=math.radians(122), **more)
        self.m_burns, self.m_index = burns, index
        if yaw is not None:
            self.m_yaw = yaw

    def rise(self):
        return self.m_level

    def shows(self, name):
        return name == 'HdAA'

    def start(self, place):
        super().start(place)
        self.m_move[1] = 0.0
        self.m_brake = self.m_move * -0.04

    def fly(self):
        super().fly()
        x, y, z = self.m_move
        self.m_pitch = math.atan2(-y, math.hypot(x, z))
        self.m_yaw = math.atan2(x, z)

    def meet(self, stage=False, body=False):
        super().meet(stage, body)
        if stage or body:                           # 0x3BE380
            self.m_state = ENDS
            self.m_place = self.m_place - (0.0, 4.0, 0.0)
            self.m_after.append(c_pillar(
                self.m_owner, self.m_burns, self.m_hits, self.m_bone,
                (0.0, 0.0, 0.0), self.m_index + 7, look=self.m_look,
                pitch=0.0, spin=(0, 40, 0)))


class c_pillar(c_shot):
    """0x3A7DB0: fire that rises from the ground."""
    STAYS, m_rises, LOW, HIGH = True, None, 7.0, 11.5
    OVER, SINKS, FULL, EARLY = 45, 10, 90, 15

    def start(self, place):
        super().start(place)
        self.m_tall, self.m_more, self.m_top = 1.3, 0.027, False
        self.m_size = 2.75, 1.3, 2.75

    def rise(self):
        return self.m_level

    def shows(self, name):
        return name == 'BdBA'

    def busy(self):
        return self.m_state != GONE and self.m_life > self.OVER

    def fly(self):
        """0x3A82F0"""
        if self.m_life > self.FULL:
            self.m_tall += self.m_more
            self.m_more -= 0.0005
        elif self.m_life <= self.SINKS:
            self.m_tall -= 0.09
        self.m_size = 2.75, max(0.0, self.m_tall), 2.75
        self.m_top = not self.m_top
        self.m_from = self.m_place
        if self.m_life <= 0:
            self.m_state = ENDS

    def pieces(self):
        """0x3A80E0: every other frame it is higher up."""
        up = self.HIGH * self.m_tall if (
            self.m_top and self.m_life > self.EARLY) else self.LOW
        middle = self.m_place + (0.0, up, 0.0)
        return [(middle, middle)]


class c_fire(c_shot):
    """0x3D70E0, 0x3D79C0, 0x3DF580: fire on the spot, at three heights."""
    STAYS, m_rises = True, None
    LOW, TALL, SMALLER, OVER = 15.0, 10.0, 25, 35
    # From which frame on a part of it is so large and grows (0x4B1700).
    RINGS = ((0, (3, 0.1, 3), (0, 0.58, 0)), (5, (3, 3, 3), (0.5, 0.2, 0.5)),
             (15, (8, 5, 8), (0.4, -0.266, 0.4)))
    FLAMES = ((0, (3, 0.1, 3), (0, 0.326, 0)),
              (15, (3, 5, 3), (0.36, -0.266, 0.36)))
    CLEAR, CLEARER, AGAIN = 0.502, 0.01675, 30          # 0x4B1800
    GROWS = {'BdAB': (RINGS, (0, 5, 10)), 'BdBA': (FLAMES, (5, 10)),
             'BdBB': (FLAMES, (15, 20))}

    def __init__(self, *arguments, scale=1.0, far=0.0, **more):
        super().__init__(*arguments, **more)
        self.m_far = far                            # ahead on the ground
        self.m_size, self.m_tall = (scale,) * 3, self.TALL * scale
        self.m_step = -1

    def start(self, _place):
        owner = self.m_owner
        x, y, z = owner.m_position
        ahead, _up, aside = owner.ahead()
        super().start((x + self.m_far * ahead, y - owner.m_moves.m_height,
                       z + self.m_far * aside))

    def rise(self):
        return self.m_level

    def fly(self):
        self.m_from, self.m_step = self.m_place, (self.m_step + 1) % 3
        if self.m_age > self.SMALLER:
            self.m_tall -= 1
        if self.m_age == self.OVER:                 # 0x3D1020
            self.m_solid = False
        if self.m_life <= 0:
            self.m_state = FADES

    def pieces(self):
        """0x3DF620"""
        middle = self.m_place + (0.0, self.LOW + self.m_tall * max(
            0, self.m_step), 0.0)
        return [(middle, middle)]

    def seen(self, name):
        if name not in self.GROWS:
            return super().seen(name)
        (steps, begins), out = self.GROWS[name], []
        for begin in begins:
            age = self.m_age - begin
            if age < 0:
                continue
            since, size, more = [step for step in steps if step[0] <= age][-1]
            out.append((0.0, 0.0, tuple(
                max(0.01, one + (age - since) * two)
                for one, two in zip(size, more)), max(
                    0.0, self.CLEAR - self.CLEARER * (age % self.AGAIN))))
        return out


class c_comet(c_shot):
    """0x3D1E70: rings around who flies; they do nothing."""
    LATE, LASTS = (5, 10, 15, 20), 20

    def start(self, place):
        super().start(place)
        self.m_solid, self.m_done = False, 0

    def hit(self):
        return None

    def step(self):
        """0x3D26A0"""
        self.m_age += 1
        if self.m_state == FLIES:
            if self.m_done == 2:
                self.m_state = GONE
            elif self.m_done:
                self.m_state = FADES
            else:
                self.m_place = np.array(self.m_owner.reach(
                    self.m_owner, 'Center', self.m_offset))
                self.m_yaw = self.m_owner.m_angle
                self.m_pitch = self.m_owner.m_tumble
        else:
            self.m_shown -= self.FADE
            if self.m_shown <= 1e-6:
                self.m_state = GONE

    def seen(self, name):
        """0x3D2160: they grow and then shrink, one after the other."""
        rings = []
        for late in self.LATE:
            age = (self.m_age - late) % (self.LASTS + late)
            if self.m_age >= late and age < self.LASTS:
                wide = age * 0.15 - 0.0075 * age * (age - 1)
                long = age * 0.05 + 0.0075 * age * (age - 1)
                rings.append((0.0, -0.1 * age, (wide, wide, long), 1.0))
        return rings


class c_rises(c_shot):
    """0x3B88B0: comes up in front, waits, and goes where the other was."""
    # How many frames it goes up, how much sooner it is ready, and which of
    # its shapes it has (0x4ADEF0); after how many frames it goes.
    ROWS = (10, 0, 'A'), (12, 4, 'B'), (8, 8, 'C'), (4, 12, 'A'), (6, 16, 'B')
    LEAVES, UP, SWINGS, TURN = (60, 20), 1.1, 2.0, math.radians(5)
    m_rises = None

    def __init__(self, *arguments, index=0, late=False, **more):
        super().__init__(*arguments, **more)
        self.m_grows, sooner, self.m_shape = self.ROWS[index]
        self.m_leaves = self.LEAVES[late]
        self.m_ready = self.m_leaves - sooner
        self.m_phase = self.m_time = 0
        self.m_low = self.m_angle = 0.0
        self.m_going = None

    def fired(self):
        return (self.m_data.m_at, self.m_began, 0, *(0.0,) * 5)

    def rise(self):
        return self.m_level

    def start(self, place):
        super().start(place)
        self.m_solid = False

    def shows(self, name):
        return name in ('BdA' + self.m_shape, 'BlA' + self.m_shape)

    def busy(self):
        return self.m_state != GONE

    def fly(self):
        """0x3B8CE0"""
        if self.m_owner.m_state in (HIT, THROWN):
            self.m_state, self.m_solid = FADES, False
            return
        self.m_time += 1
        if self.m_phase == 3:
            super().fly()
            return
        x, y, z = self.m_from = self.m_place
        if self.m_phase == 0:
            y += self.UP
            if self.m_time >= self.m_grows:
                self.m_phase, self.m_low, self.m_solid = 1, y, True
        else:
            if self.m_phase == 1 and self.m_time >= self.m_ready:
                self.m_phase, self.m_going = 2, self._goal()
            self.m_angle += self.TURN
            y = self.m_low + self.SWINGS * math.sin(self.m_angle)
        self.m_place = np.array((x, y, z))
        if self.m_phase == 2 and self.m_time >= self.m_leaves:
            self.m_phase = 3
            x, y, z = self.m_going - self.m_place
            self.m_pitch = math.atan2(-y, math.hypot(x, z))
            self.m_yaw = math.atan2(x, z)


class c_under(c_shot):
    """0x3C1260: under or over the opponent it turns to it."""
    NEAR, m_rises = 4.0, None

    def __init__(self, *arguments, waits=10, **more):
        super().__init__(*arguments, **more)
        self.m_phase, self.m_waits, self.m_stands = 0, waits, False

    def rise(self):
        return self.m_level

    def fly(self):
        slower = self.m_slower
        self.m_slower = 0.0 if self.m_stands else slower
        super().fly()
        self.m_slower = slower

    def step(self):
        """0x3C1470: first where to, and then the way."""
        if self.m_state == FLIES:
            if self.m_phase == 0:
                x, y, z = self._goal() - self.m_place
                if math.hypot(x, z) <= self.NEAR:
                    self.m_phase, self.m_stands = 1, True
                    self.m_pitch = math.pi / 2 * (-1 if y >= 0 else 1)
            elif self.m_phase == 1:
                self.m_waits -= 1
                if self.m_waits <= 0:
                    self.m_phase, self.m_stands = 2, False
        super().step()


class c_seeker(c_shot):
    """0x3B7BB0: straight at the opponent, and longer the further it is."""
    LONG, m_rises = 42.5, None

    def fired(self):
        return (*super().fired()[:-1], 0.0)

    def __init__(self, *arguments, **more):
        super().__init__(*arguments, **more)
        self.m_far = 0.0

    def rise(self):
        return self.m_level

    def start(self, place):
        super().start(place)
        self.m_begin = self.m_place

    def fly(self):
        """0x3B7FF0"""
        super().fly()
        self.m_far = min(1.0, float(np.linalg.norm(
            self.m_place - self.m_begin)) / self.LONG)

    def part(self, name):
        if name == 'BdAA':
            return 0.0, (1.0, 1.0, max(0.01, self.m_far)), 1.0
        if name == 'BdBA':
            return 0.0, (2 * (1 - self.m_far),) * 3, 1.0
        return super().part(name)


class c_bomb(c_falling):
    """0x3D3B10: sticks to whom it meets, and waits for a word."""
    PULL, LASTS, HURRIES, m_rises = -0.08, 600, 180, None
    FALLS, WAITS = 0.8, 12              # how fast it falls off, how long

    def __init__(self, *arguments, burst=None, **more):
        super().__init__(*arguments, **more)
        self.m_burst, self.m_told, self.m_phase = burst, False, 'flies'
        self.m_left, self.m_time, self.m_next = self.LASTS, 0, 60

    def fired(self):
        return (*super().fired()[:-2], 0.0, self.m_turned)

    def rise(self):
        return self.m_level

    def shows(self, name):
        return name == 'BdAA'

    def hue(self):
        """0x3D4D44: it beats red, and faster near its end."""
        less = abs(math.sin(math.pi * self.m_time / (
            60 if self.m_left > self.HURRIES else 15))) if (
                self.m_phase == 'sticks') else 0.0
        return 1.0, 1.0 - less, 1.0 - less, 1.0

    def bursts(self, late=0):
        """0x3D3F80"""
        self.m_state, self.m_solid = GONE, False
        self.m_after.append(c_blown(
            self.m_owner, self.m_burst, self.m_hits, self.m_bone,
            (0.0, 0.0, 0.0), self.m_level + 1, waits=late,
            look=self.m_look, pitch=0.0))
        self.m_owner.sound_far(33)

    def meet(self, stage=False, body=False):
        """0x3D4B90"""
        super().meet(stage, body)
        if body:
            self.m_state, self.m_phase = FLIES, 'met'
        else:
            self.bursts(10 if stage else 0)

    def step(self):
        """0x3D8820, 0x3D4BE0"""
        if self.m_state != FLIES:
            super().step()
        elif self.m_phase == 'flies':
            if self.m_told:
                self.bursts()
            else:
                super().step()
        elif self.m_phase == 'falls':
            self._falls()
        elif self.m_phase == 'drops':
            self._drops()
        else:
            self._sticks()

    def _sticks(self):
        one = self.m_target
        if self.m_phase == 'met':
            if one.m_state in GUARDS:
                self._falls()
                return
            self.m_phase = 'sticks'
            one.sound_far(60)
        self.m_from = self.m_place = np.array(self.m_owner.reach(
            one, 'Chest', (0.0, -1.5, 0.0)))
        self.m_time += 1
        if self.m_next < self.m_time:
            self.m_next += 60 if self.m_left > self.HURRIES else 15
            one.sound_far(61)
        if self.m_owner.m_state in (HIT, THROWN):
            self.m_phase = 'falls'
            return
        self.m_left -= 1
        if self.m_told or self.m_left <= 0:
            self.bursts()

    def _falls(self):
        """0x3D4F04: off somebody who guards, or when its owner is hit."""
        self.m_phase, self.m_life = 'drops', self.WAITS
        self.m_yaw = self.m_target.m_angle + math.pi
        self.m_pitch = math.radians(-60)
        self.m_move = self.ahead() * self.FALLS
        self._drops()

    def _drops(self):
        super().fly()
        self.m_life -= 1


class c_blown(c_field):
    """0x3D3610: the burst of the bomb; its hit ends before it does."""
    STAYS, OVER, m_rises = True, 25, None
    # 0x3D36F0: a dark copy of its part, and two that turn and change color.
    BEGINS, TURNS, GLOWS = 5, math.radians(40), (
        (5, 0x4B0D60, 0x4B0E30), (10, 0x4B0D60, 0x4B0F30))
    PARTS_BY = ((('Bdab',), None, 0x4B0CB0, 0x4B0D30),)

    def __init__(self, *arguments, waits=0, **more):
        super().__init__(*arguments, **more)
        self.m_waits, self.m_time, self.m_solid = waits, 0, False
        self.m_glows = [(begins, c_curve(CURVES[size]), c_hue(HUES[hue]))
                        for begins, size, hue in self.GLOWS]

    def rise(self):
        return self.m_level

    def _curves(self):
        if self.m_time > self.BEGINS:
            super()._curves()
        for begins, size, hue in self.m_glows:
            if self.m_time > begins:
                size.step()
                hue.step()

    def layers(self, name):
        out = [(*one, (1.0,) * 4, 'dark') for one in self.seen(name)] if (
            self.m_time > self.BEGINS) else []
        return out + [
            (0.0, self.TURNS * (self.m_time - begins), (size.m_value,) * 3,
             1.0, tuple(hue.m_value), 'clear')
            for begins, size, hue in self.m_glows
            if self.m_time > begins and not hue.m_over]

    def fly(self):
        """0x3D28A0"""
        self.m_time += 1
        self.m_solid = self.m_waits <= self.m_time < self.OVER
        super().fly()
        if self.m_life <= 0:
            self.m_state = ENDS


class c_shell_burst(c_blown):
    """0x3D3610, where a shell ends."""
    PARTS_BY = ((('BdAB',), None, 0x4B0CB0, 0x4B0D30),)

    def shows(self, name):
        return name == 'BdAB'


class c_shell(c_shot):
    """0x3D4230, 0x3D8460: bursts wherever it ends."""

    def __init__(self, *arguments, burst, **more):
        super().__init__(*arguments, **more)
        self.m_burst = burst

    def shows(self, name):
        return name == 'BdAA'

    def fly(self):
        super().fly()
        if self.m_state == FADES:
            self._goes_off()

    def meet(self, stage=False, body=False):
        super().meet(stage, body)
        self._goes_off()

    def _goes_off(self):
        self.m_state, self.m_solid = ENDS, False
        self.m_after.append(c_shell_burst(
            self.m_owner, self.m_burst, self.m_hits, self.m_bone,
            level=self.m_began + 1, waits=10, look=self.m_look, pitch=0.0))
        self.m_owner.sound_far(33)


class c_splinter(c_shot):
    """0x3D6CB0, 0x3D6550: turned aside at first, and straight again."""
    ASIDE = (45, 0), (0, 45), (-45, 0), (0, -45)
    STRAIGHT = 30

    def __init__(self, *arguments, index, course, **more):
        super().__init__(*arguments, pitch=course[0], **more)
        self.m_course, self.m_aside = course, [
            math.radians(angle) for angle in self.ASIDE[index]]

    def shows(self, name):
        return name in ('BdAB', 'Hdaa', 'BdBE')

    def fly(self):
        left = max(0.0, 1 - self.m_age / self.STRAIGHT)
        self.m_pitch, self.m_yaw = (
            way + angle * left for way, angle in zip(
                self.m_course, self.m_aside))
        super().fly()


class c_splits(c_shot):
    """0x3D4480, 0x3D53E0: into four, at a word or at its end."""
    SEEN = 'eff/e11/e11316'

    def __init__(self, *arguments, burst, **more):
        super().__init__(*arguments, **more)
        self.m_burst = burst

    def start(self, place):
        super().start(place)
        self.flare(self.SEEN, 1, True)

    def shows(self, name):
        return name in ('BdAA', 'Hdaa', 'BdBE')

    def fly(self):
        """0x3D6060"""
        if self.m_owner.presses(0x140):             # light or heavy
            self.m_from = self.m_place
            self.m_state = FADES
        else:
            super().fly()
        if self.m_state == FADES:
            self._splits()

    def _splits(self):
        self.m_solid = False
        self.flare(self.SEEN)
        self.m_after += [c_splinter(
            self.m_owner, self.m_burst, self.m_hits, self.m_bone,
            level=self.m_began + 1, look=self.m_look, index=index,
            course=(self.m_pitch, self.m_yaw)) for index in range(4)]
        self.m_owner.sound_far(32)


class c_tall_burst(c_shot):
    """0x3D70E0, 0x3D79C0: where a mine goes off; higher in each frame."""
    STAYS, m_rises, HURTS = True, None, 35
    HIGHS = 5.0, 15.0, 25.0                 # 0x3D77D0

    def start(self, place):
        super().start(place)
        self.m_owner.sound_far(33)

    def rise(self):
        return self.m_level

    def shows(self, name):
        return name in ('BdBA', 'BdAB', 'BdBB')

    def part(self, _name):
        large = min(1.0, self.m_age / 5)
        return 0.0, (large,) * 3, max(0.0, 1 - self.m_age / self.HURTS)

    def fly(self):
        self.m_from = self.m_place
        self.m_solid = self.m_age < self.HURTS
        if self.m_life <= 0:
            self.m_state = ENDS

    def pieces(self):
        middle = self.m_place + (
            0.0, self.HIGHS[max(0, self.m_age - 1) % 3], 0.0)
        return [(middle, middle)]


class c_strewn(c_falling):
    """0x3D47A0, 0x3D5D10: a mine that falls, lies, blinks and goes off."""
    PULL, NEAR_FLOOR, LIES, BLINKS = -0.08, 4.0, 240, 40
    m_lies = False
    m_rises, WAYS = None, tuple(
        math.radians(angle) for angle in (-50, -25, 0, 25, 50))

    def __init__(self, *arguments, index, burst, **more):
        super().__init__(*arguments, pitch=math.radians(-50),
                         turn=self.WAYS[index], **more)
        self.m_burst, self.m_phase, self.m_time = burst, 0, 0

    def fired(self):
        return (*super().fired()[:-2], 0.0, 0.0)    # turns itself

    def rise(self):
        return self.m_level

    def shows(self, name):
        return name == 'BdAA'

    def hue(self):
        """0x3D5F2C: red and plain in turn, each for 5 frames."""
        red = self.m_phase == 2 and self.m_time and not (
            (self.m_time - 1) // 5 % 2)
        return (1.0, 0.0, 0.0, 1.0) if red else (1.0,) * 4

    def fly(self):
        if self.m_phase == 0:
            super().fly()
            floor = self.m_owner.floor_below(self.m_place)
            if floor is not None and self.m_place[1] - floor <= (
                    self.NEAR_FLOOR):
                self.m_phase, self.m_life = 1, self.LIES
                self.m_place[1] = floor + 1
                self.m_deaf, self.m_lies = 999, True    # only seen so
                self.m_owner.sound_far(41)
            elif self.m_state == FADES:
                self._goes_off()
            return
        self.m_from, self.m_deaf = self.m_place, 999
        if self.m_phase == 1:
            if self.m_life <= 0:
                self.m_phase = 2
        else:
            self.m_time += 1
            if self.m_time >= self.BLINKS:
                self._goes_off()

    def meet(self, stage=False, body=False):
        super().meet(stage, body)
        self._goes_off()

    def _goes_off(self):
        """0x3D8280"""
        self.m_state, self.m_solid = ENDS, False
        self.m_after.append(c_tall_burst(
            self.m_owner, self.m_burst, self.m_hits, self.m_bone,
            level=self.m_began + 1, look=self.m_look, pitch=0.0))


class c_lance(c_shot):
    """0x3DD910, 0x3DDE20: longer and longer, and it goes through."""
    STAYS, m_rises = True, None
    WIDER, LONGER = 0.19, 0.49
    PALES = 0.1215686, 0.0431373, 0.1498039     # green, blue, how strong

    def __init__(self, *arguments, **more):
        super().__init__(*arguments, spin=20, **more)
        self.m_size = (0.1,) * 3

    def rise(self):
        return self.m_level + (self.m_count == self.m_data.m_count)

    def fly(self):
        if self.m_age > 10:
            self.m_size = 2.0, 2.0, 5.0
        elif self.m_age > 1:
            wide = 0.1 + self.WIDER * (self.m_age - 1)
            self.m_size = wide, wide, 0.1 + self.LONGER * (self.m_age - 1)
        super().fly()

    def hue(self):
        """0x3DDEE8: it pales at first."""
        since = min(4, max(0, self.m_age - 1))
        return (1.0, *(1.0 - since * less for less in self.PALES))

    def pieces(self):
        """0x3DD9A0"""
        return [(self.m_place + self.ahead() * 10 * self.m_size[2],
                 self.m_place)]


class c_whip(c_shot):
    """0x3CEA70, 0x3CF100: five pieces that hang on the hand and swing."""
    STAYS, m_rises, LOST = True, None, 36
    PART, GROWS, LASTS, SHRINKS = 38.18076, 8, 15, 15
    BENDS, CALMS = math.radians(40), math.radians(40) / 60
    SWINGS, LEVELS = 2 * math.pi / 100, (2, 2, 3, 3, 3)     # 0x4FC778

    def __init__(self, *arguments, **more):
        super().__init__(*arguments, **more)
        self.m_most, self.m_wide, self.m_time = None, 0.0, 0
        self.m_phase, self.m_solid = 'waits', False
        self.m_swung, self.m_bends, self.m_bend = 0, self.BENDS, self.BENDS

    def let_go(self, width):
        self.m_most = width

    def rise(self):
        return self.m_level

    def step(self):
        self.m_age += 1
        self.m_from = self.m_place
        if self.m_state == GONE:
            return
        if self.m_owner.m_state == self.LOST:
            self.m_state, self.m_solid = GONE, False
        elif self.m_most is None:
            self.m_solid = False
        else:
            self._swing()

    def _swing(self):
        if self.m_phase == 'waits':
            self.m_phase, self.m_solid = 'grows', True
        if self.m_phase == 'grows':
            self.m_time += 1
            self.m_wide = self.m_most * math.sin(
                math.pi / 2 * self.m_time / self.GROWS)
            if self.m_time >= self.GROWS:
                self.m_phase, self.m_time = 'lasts', 0
        elif self.m_phase == 'lasts':
            self.m_time += 1
            if self.m_time >= self.LASTS:
                self.m_phase, self.m_time = 'shrinks', 0
                self.m_solid = False
        else:
            self.m_time += 1
            if self.m_time >= self.SHRINKS:
                self.m_state = GONE
                return
            self.m_wide = self.m_most * (1 - math.sin(
                math.pi / 2 * self.m_time / self.SHRINKS))
        self.m_swung += 1
        self.m_bends = max(0.0, self.m_bends - self.CALMS)
        self.m_bend = self.m_bends * math.cos(self.SWINGS * self.m_swung)

    def joints(self):
        """Where they are, by the hand: along it, and to the side."""
        far = side = 0.0
        out = [(far, side)]
        for index in range(len(self.LEVELS)):
            far += self.PART * math.cos(index * self.m_bend)
            side += self.PART * math.sin(index * self.m_bend)
            out.append((far, side))
        return [np.array(self.m_owner.reach(self.m_owner, 'RHand', (
            self.m_wide * far, 0.0, 2 + self.m_wide * side)))
                for far, side in out]

    def bones(self):
        """0x3CF460: the places of its joints, for the picture."""
        def turn(axis, angle):
            out, (one, two) = np.eye(4), [(1, 2), (2, 0), (0, 1)][axis]
            out[one, one] = out[two, two] = math.cos(angle)
            out[two, one] = math.sin(angle)
            out[one, two] = -out[two, one]
            return out

        def ahead(x, z=0.0):
            out = np.eye(4)
            out[0, 3], out[2, 3] = x, z
            return out
        hand, middle = np.eye(4), np.array(self.m_owner.reach(
            self.m_owner, 'RHand', (0.0, 0.0, 0.0)))
        for axis in range(3):
            hand[:3, axis] = self.m_owner.reach(
                self.m_owner, 'RHand', np.eye(3)[axis]) - middle
        hand[:3, 3], quarter = middle, math.pi / 2
        out = {'BdBA': hand @ ahead(0.0, 2.0) @ turn(1, quarter) @ turn(
            2, quarter) @ np.diag((1.0, self.m_wide, self.m_wide, 1.0))}
        out['SkRoot'] = out['SkBA'] = last = out['BdBA'] @ turn(1, -quarter)
        for letter in 'BCDEF':
            last = out['SkB' + letter] = last @ ahead(self.PART) @ turn(
                2, self.m_bend)
        out['SkBG'] = last @ ahead(self.PART)
        return out

    def pieces(self):
        """0x3CED20"""
        if self.m_most is None or self.m_state == GONE:
            return []
        joints = self.joints()
        return list(zip(joints, joints[1:]))

    def shows(self, _name):
        return False                                # `_draw_whip` does


class c_house(c_shot):
    """0x3D8B40, 0x3D9220: comes down around the other one, who cannot leave.

    Its walls stop everybody but its owner, and its floor carries both.
    """
    FADE, LOST, SIZE, GROWS, LASTS = 0.05, (50, 51), 1.5, 35, 600
    CLEAR, SLOWER, TURNS, SLOWS = 45, 40, math.radians(5), math.radians(2.5)

    def __init__(self, *arguments, **more):
        super().__init__(*arguments, **more)
        self.m_solid, self.m_life, self.m_shown = False, self.LASTS, 0.0
        self.m_lit = True                   # its light goes on
        self.m_grown, self.m_stands, self.m_faced = 0.0, False, self.m_yaw

    def lies(self):
        return self.m_place, self.m_faced, 0.0, 1.0

    def start(self, place):
        super().start(self.m_owner.reach(
            self.m_target, 'Ground', (0.0, 0.0, 0.0)))
        self.m_from = self.m_place
        self.m_owner.m_flares.append(          # 0x3D8F60: and then the next
            ('eff/e26/e26388', self, 0, 1))
        self.m_owner.sound_far(0, True)

    def fly(self):
        if self.m_owner.m_state in self.LOST or self.m_life <= 0:
            self.m_state, self.m_stands, self.m_lit = FADES, False, False
            self.flare('eff/e26/e26388', 2)
            return
        self.m_grown = min(1.0, self.m_age / self.GROWS)
        self.m_stands = self.m_age >= self.GROWS
        self.m_shown = min(1.0, self.m_age / self.CLEAR)
        self.m_yaw += self.TURNS if self.m_age < self.SLOWER else self.SLOWS
        self.m_size = (self.SIZE * self.m_grown, self.SIZE,
                       self.SIZE * self.m_grown)

    def pieces(self):
        return []


class c_ring(c_shot):
    """0x3DB590, 0x3DBB50: spins, and follows to the sides or up and down."""
    SPREAD, WHIRS = 6.0, 15

    def __init__(self, *arguments, heavy=False, **more):
        super().__init__(*arguments, **more)
        self.m_heavy, self.m_long, self.m_time = heavy, 0.5, 0

    def fly(self):
        self.m_long = min(1.25, self.m_long + 0.025)
        self.m_time -= 1
        if self.m_time <= 0:
            self.m_time = self.WHIRS
            self.m_owner.sound_far(22)
        x, y, z = self._goal() - self.m_place
        if math.hypot(x, z) >= NEAR:
            how = self.m_data.m_turns, self.m_data.m_widest
            if self.m_heavy:
                self.m_pitch = follow(self.m_pitch, math.atan2(
                    -y, math.hypot(x, z)), *how)
            else:
                self.m_yaw = follow(self.m_yaw, math.atan2(x, z), *how)
        super().fly()

    def part(self, _name):
        return (math.pi / 2 if self.m_heavy else 0.0), (
            0.5, 0.5, self.m_long), 1.0

    def pieces(self):
        """0x3DB720: it is as wide as it is long, on one axis."""
        far = self.SPREAD * self.m_long
        if self.m_heavy:
            side = np.array((
                math.sin(self.m_pitch) * math.sin(self.m_yaw),
                math.cos(self.m_pitch),
                math.sin(self.m_pitch) * math.cos(self.m_yaw)))
        else:
            side = np.array((math.cos(self.m_yaw), 0.0, -math.sin(
                self.m_yaw)))
        return [*super().pieces(), (self.m_place, self.m_place + far * side),
                (self.m_place, self.m_place - far * side)]


class c_sphere(c_shot):
    """0x3A98C0, 0x3A9C40: what is left of a charged one; it stays."""
    STAYS, m_rises, GROWS, HURTS_FROM = True, None, 10, 10

    def __init__(self, *arguments, power=0, heavy=False, **more):
        super().__init__(*arguments, **more)
        self.m_most = (0.5 if heavy else 0.35) * self.m_data.m_looks + (
            0.4 * power / 100)
        self.m_solid = False

    def start(self, place):
        super().start(place)
        self.m_solid = False
        self.m_owner.sound_far(8)

    def rise(self):
        return self.m_level

    def _now(self):
        return self.m_most * math.sin(math.pi / 2 * min(
            1.0, self.m_age / self.GROWS))

    def fly(self):
        if self.m_age == self.HURTS_FROM:
            self.m_solid = True
        self.m_size = (self._now(),) * 3
        super().fly()

    def shows(self, name):
        return name.startswith(('BdC', 'BdD', 'BlAC', 'BlAB'))

    def radii(self):
        return (self.m_data.m_wide * self._now(),)


class c_loaded(c_shot):
    """0x3C82E0, 0x3C86F0: down, or up a little; it bursts where it ends."""
    ASIDE = {1: math.pi / 6, 2: -math.pi / 6, 0: 0.0}

    def __init__(self, *arguments, power, aside=0, heavy=False, burst=None,
                 **more):
        super().__init__(*arguments, **more)
        self.m_power, self.m_heavy, self.m_burst = power, heavy, burst
        self.m_yaw += self.ASIDE[aside]

    def shows(self, name):
        return name in ('BdAA', 'BdBB', 'BdBA', 'BlAA')

    def fly(self):
        super().fly()
        if self.m_state == FADES:
            self._goes_off()

    def meet(self, stage=False, body=False):
        super().meet(stage, body)
        self._goes_off()

    def _goes_off(self):
        self.m_state, self.m_solid = ENDS, False
        self.m_after.append(c_sphere(
            self.m_owner, self.m_burst, self.m_hits, self.m_bone,
            level=self.m_began, look=self.m_look, pitch=0.0,
            power=self.m_power, heavy=self.m_heavy))


class c_wave(c_shot):
    """0x3BE700: out of a sword; it lies flat, stands up, or both cross."""
    m_rises, LIES = None, (0, 2)        # which of them lie flat
    SLOWLY = 1 / 6                      # turns that way

    def __init__(self, *arguments, way=0, **more):
        super().__init__(*arguments, **more)
        self.m_way = way

    def rise(self):
        return self.m_level

    def _turns(self):
        """How fast up and down, and to the sides."""
        turns = self.m_data.m_turns
        return (turns * self.SLOWLY if self.m_way == 0 else turns,
                turns * self.SLOWLY if self.m_way == 1 else turns)

    def part(self, name):
        turn, size, clear = super().part(name)
        return turn + (math.pi / 2 if self.m_way in self.LIES else 0.0), (
            size), clear


class c_past(c_shot):
    """0x3BEF70: at where the opponent was when the move began."""

    def __init__(self, *arguments, goal, **more):
        super().__init__(*arguments, **more)
        self.m_spot = goal

    def _there(self):
        return self.m_spot

    def _goal(self):
        return np.array(self.m_spot, float)

    def start(self, place):
        super().start(place)
        x, _y, z = self._goal() - self.m_place
        self.m_yaw = math.atan2(x, z)


class c_dashes(c_shot):
    """0x3C8830: what is seen around who dashes; it does nothing."""

    def __init__(self, *arguments, **more):
        super().__init__(*arguments, **more)
        self.m_move, self.m_done = self.m_owner.m_attack, False

    def start(self, place):
        super().start(place)
        self.m_solid = False

    def hit(self):
        return None

    def fly(self):
        """0x3C8B90"""
        if self.m_done or self.m_owner.m_attack is not self.m_move:
            self.m_state = GONE
            return
        self.m_from = self.m_place = np.array(self.m_owner.reach(
            self.m_owner, 'Head', self.m_offset))
        if self.m_life <= 0:
            self.m_state = FADES


class c_cross(c_shot):
    """0x3AA060: a great cut that stays, and grows before it is gone."""
    STAYS, m_rises = True, None
    # How fast it grows in its three parts, until when, and how fast it goes.
    GROWS = (5, 0.6, 0.6, 0.1), (15, 0.15, 0.09, 0.025), (20, None, None, 0.05)
    LESS, TURN = 0.03, 0.0305

    def start(self, place):
        super().start(place)
        self.m_wide, self.m_tall = [1.0] * 3, [1.0] * 3
        self.m_time = self.m_part = 0
        self.m_fast = [0.6, 0.6]
        self.m_turn = 0.0

    def rise(self):
        return self.m_level

    def fly(self):
        """0x3AA660"""
        self.m_time += 1
        self.m_from = self.m_place
        if self.m_life <= 0:
            self.m_state = ENDS
            return
        until, _wide, _tall, less = self.GROWS[self.m_part]
        if self.m_part:
            self.m_fast = [fast - self.LESS for fast in self.m_fast]
        self.m_shown = max(0.0, self.m_shown - less)
        self.m_wide, self.m_tall = (
            [max(0.0, size + fast) for size in sizes] for sizes, fast in zip(
                (self.m_wide, self.m_tall), self.m_fast))
        self.m_turn += self.TURN
        if self.m_time >= until and self.m_part < 2:
            self.m_part += 1
            self.m_fast = list(self.GROWS[1][1:3]) if (
                self.m_part == 1) else self.m_fast

    def part(self, name):
        return self.m_turn, tuple(
            self.m_wide if name == 'HdAA' else self.m_tall), 1.0


class c_pulses(c_shot):
    """0x3BF330: three of its shape, one behind the other."""
    LATER, FAR = 3, -3.0
    # How long each looks, by its age (0x4AE9F0): from when, and how fast.
    LONG = (0, 0.0, 0.15), (13, 2.0, -0.3), (16, 1.5, 0.16)

    def seen(self, name):
        if name != 'BdAA':
            return super().seen(name)
        out = []
        for index in range(3):
            age = self.m_age - 1 - index * self.LATER
            if age >= 0:
                since, long, faster = next(
                    key for key in reversed(self.LONG) if age >= key[0])
                out.append((index * self.FAR * self.m_data.m_speed, 0.0, (
                    1.0, 0.5, max(0.01, long + faster * (age - since + 1))),
                    1.0))
        return out


class c_barrier(c_field):
    """0x3ADCE0: a ball around who makes it, that hits again and again."""
    STAYS, m_rises = True, None
    PARTS_BY = ((('HdAA', 'BlAA', 'BlBA'), None, 0x4AD050, 0x4AD190),
                (('HdAB', 'BlAB', 'BlBB'), None, 0x4AD110, 0x4AD1C0))

    def __init__(self, *arguments, lasts=90, **more):
        super().__init__(*arguments, **more)
        self.m_life = lasts

    def rise(self):
        return self.m_level + (self.m_count == self.m_data.m_count)


class c_outburst(c_barrier):
    """0x3AF740: the same, around somebody who breaks out."""

    def rise(self):
        return self.m_level

    def start(self, place):
        super().start(place)
        if self.m_number == 22:                     # 0x3B0680
            self.m_owner.sound_far(30, True)


class c_flash_down(c_shot):
    """0x3AAD70: out of an arm into the floor, where it bursts."""
    STAYS, m_rises = True, None

    def __init__(self, *arguments, burst=None, **more):
        super().__init__(*arguments, **more)
        self.m_burst = burst

    def shows(self, name):
        return name in ('HdAA', 'HdAB')

    def rise(self):
        return self.m_level

    def fired(self):
        return (*super().fired()[:-1], self.m_yaw)

    def step(self):
        super().step()
        if self.m_state == FADES and self.m_burst is not None:  # 0x3AB3C0
            self.m_after.append(c_crater(
                self.m_owner, self.m_burst, self.m_hits, self.m_bone,
                (0.0, 0.0, 0.0), 2, look=self.m_look, pitch=0.0))
            self.m_burst = None


class c_crater(c_field):
    """0x3ABC10: the burst of a shot that went into the floor."""
    STAYS, m_rises = True, None

    def shows(self, name):
        return name in ('HdBA', 'HdBB', 'BlAA', 'BlAB')

    def rise(self):
        return self.m_level


class c_gust(c_shot):
    """0x3BC2F0: a wind that a light one speeds up, and a heavy one slows."""
    CHANGES = (0.02, 1.2), (-0.07, 0.3)
    JOINED = 10.0                           # 0x4FC6B8

    def __init__(self, *arguments, heavy=False, burst=None, **more):
        super().__init__(*arguments, **more)
        self.m_burst, self.m_does, self.m_phase = burst, None, 0
        self.m_fast, self.m_heavy = self.m_data.m_speed, heavy

    def fly(self):
        """0x3BCEC0"""
        if self.m_does == 'called':
            return self._bursts()
        if self.m_owner.m_waves:                    # 0x3BC890, 0x3BCAF0
            self._does('called')
            return None
        eye = self.m_owner.m_eye
        eye = None if eye is None or eye.m_state not in (FLIES, HITS) else eye
        if self.m_does == 'joins':
            return self._joins(eye)
        change, end = self.CHANGES[self.m_heavy]
        self.m_fast += change
        if (end - self.m_fast) * change <= 0:
            self.m_fast = end
        if eye is not None:
            self._does('joins')
            return None
        return super().fly()

    def _does(self, what):
        self.m_does, self.m_phase = what, 0
        self.m_from = self.m_place
        if what == 'called':
            self.m_fast = 0.0

    def _bursts(self):
        """0x3BC950: four frames later it is another one."""
        self.m_from = self.m_place
        self.m_phase += 1
        if self.m_phase >= 4:
            self.m_state, self.m_solid = GONE, False
            self.m_after.append(c_twister(
                self.m_owner, self.m_burst, self.m_hits, self.m_bone,
                level=3, look='e10311', pitch=0.0))
            self.m_owner.sound_far(7, True)

    def _joins(self, eye):
        """0x3BCAF0: waits, and then into the one that stands there."""
        self.m_from = self.m_place
        if eye is not None and np.linalg.norm(
                eye.m_place - self.m_place) < self.JOINED:
            eye.grow()
            self.m_state, self.m_solid = FADES, False
            return
        if self.m_phase == 0:
            self.m_fast = 0.0
        self.m_phase += 1
        if self.m_phase >= 10:
            most = (math.tau, math.tau) if self.m_phase == 10 else (
                self.m_data.m_turns, self.m_data.m_widest)
            if eye is not None:
                x, y, z = eye.m_place - self.m_place
                if math.hypot(x, z) >= NEAR:
                    self.m_pitch = follow(self.m_pitch, math.atan2(
                        -y, math.hypot(x, z)), *most)
                    self.m_yaw = follow(self.m_yaw, math.atan2(x, z), *most)
            if self.m_phase == 10:
                self.m_fast = 0.8
            else:
                self.m_place = self.m_place + self.ahead() * (
                    self.m_fast * self.m_slower)
        if self.m_life <= 0:
            self.m_state, self.m_solid = FADES, False

    def _pace(self):
        return self.m_fast


class c_eye(c_shot):
    """0x3C4450: a wind that comes to stand, and others make it larger."""
    SLOWER, FADE, LARGEST = 0.07, 1 / 60, 4
    TURNS = {'Bd': 70, 'Bl': 50}            # degrees in a frame
    m_rises = None

    def __init__(self, *arguments, **more):
        super().__init__(*arguments, **more)
        self.m_fast, self.m_large, self.m_wound = self.m_data.m_speed, 1.0, 1

    def rise(self):
        return self.m_level

    def _pace(self):
        return self.m_fast

    def fly(self):
        """0x3C5AE0"""
        self.m_fast = max(0.0, self.m_fast - self.SLOWER)
        super().fly()

    def ends(self):
        if self.m_state in (FLIES, HITS):
            self.m_state, self.m_solid = FADES, False

    def grow(self):
        """0x3C4B40"""
        if self.m_wound < self.LARGEST:
            self.m_wound += 1
            if self.m_count > 0:
                self.m_count += 1
                self.m_large += 0.2
                self.m_size = (self.m_large,) * 3

    def part(self, name):
        tall = 1.5 - 0.025 * self.m_age if self.m_age < 20 else (
            1.1 + 0.1 * math.cos(self.m_age / 20 * math.pi))
        return math.radians(self.TURNS.get(name[:2], 0)) * self.m_age, (
            1.0, tall, 1.0), 1.0

    def shows(self, name):
        if name.startswith('Bl'):                   # the last ones in turn
            return self.m_wound >= self.LARGEST and (
                name == ('BlAA', 'BlAB', 'BlBA', 'BlBB', 'BlBC', 'BlBD',
                         'BlBE')[self.m_age // 2 % 7])
        return super().shows(name)

    def start(self, place):
        super().start(place)
        self.m_owner.sound_far(6, True)

    def pieces(self):
        """0x3C49F0: where it is, and higher up a wider one."""
        up = np.array((0.0, 12.0 * self.m_large, 0.0))
        return super().pieces() + [
            (a + up, b + up) for a, b in super().pieces()]

    def radii(self):
        wide = self.m_data.m_wide * self.m_large
        return wide, 1.7 * wide


class c_twister(c_shot):
    """0x3C6890: a tall one, where a flying one was when she waved."""
    HIGH, m_rises = 85.0, None

    def rise(self):
        return self.m_level

    def pieces(self):
        """0x3C6B10"""
        return [(self.m_place + (0.0, self.HIGH, 0.0), self.m_place)]


class c_blade(c_returns):
    """0x3BB5C0: a blade, and faintly where it was some frames before."""
    BEFORE = (2, 50 / 255), (5, 30 / 255)

    def start(self, place):
        super().start(place)
        self.m_places = [self.m_place] * 6

    def rise(self):
        return self.m_level

    def fly(self):
        super().fly()
        self.m_places = [self.m_place, *self.m_places[:5]]

    def seen(self, name):
        (_ahead, turned, size, clear), = super().seen(name)
        return [(0.0, turned, size, clear)] + [
            (-math.dist(self.m_place, self.m_places[index]), turned, size,
             clear * part) for index, part in self.BEFORE]


class c_shout(c_barrier):
    """0x3D8880: in front of who shouts, and it hits again and again."""
    PARTS_BY, SEEN = (), 'eff/e28/e28355'

    def __init__(self, *arguments, **more):
        super().__init__(*arguments, **more)
        self.m_life = self.m_data.m_life

    def start(self, place):
        """0x3DE1D0"""
        super().start(place)
        self.flare(self.SEEN)


class c_shouted(c_shot):
    """0x3AE0B0, 0x3AE390: out of the mouth of a giant, and stays there."""

    def fly(self):
        self.m_from = self.m_place
        if self.m_life <= 0:
            self.m_state = GONE

    def part(self, name):
        """0x4ACC60, 0x4ACCE0, 0x4ACD60"""
        late, inner = self.m_age - 5, name in ('HdAA', 'HdBA')
        if late < 0:
            return 0.0, (0.2 * self.m_age,) * 3, 0.502
        wide = max(0.0, 1 + (0.05 if inner else 0.03) * late - (
            0.005 * late * late))
        return 0.0, (wide, wide, 1 + 0.05 * late), max(
            0.0, 0.502 - 0.034 * late)


class c_bent(c_shot):
    """0x3C3DC0, 0x3C3F90: in a bow to where the opponent was."""
    LESS = 0.0013962634                     # 0x4FC728, in a frame

    def __init__(self, *arguments, bend, goal, faster=1.0, **more):
        super().__init__(*arguments, **more)
        self.m_bend, self.m_faster, self.m_goal = bend, faster, goal

    def _there(self):
        return self.m_goal

    def _goal(self):
        return np.array(self.m_goal, float)

    def _pace(self):
        return self.m_data.m_speed * self.m_faster

    def rise(self):
        return self.m_level + (not self.m_hit_before)

    def fly(self):
        self.m_yaw += self.m_bend
        self.m_bend = math.copysign(
            max(0.0, abs(self.m_bend) - self.LESS), self.m_bend)
        super().fly()


class c_set_off(c_shot):
    """0x3A68C0, 0x3A6E80: what is left of a charged ball."""
    LASTS, m_rises = 30, None

    def __init__(self, *arguments, power=0, **more):
        super().__init__(*arguments, **more)
        size = self.m_data.m_looks + power / 2
        self.m_data = data = copy.copy(self.m_data)
        data.m_radius, data.m_wide, data.m_stage = (
            part * size for part in (
                data.m_radius, data.m_wide, data.m_stage))
        self.m_most, self.m_size = size, (0.0,) * 3

    def rise(self):
        return self.m_level

    def fly(self):
        self.m_from = self.m_place
        grown = min(1.0, self.m_age / 5)
        self.m_size = (self.m_most * grown,) * 3
        self.m_shown = max(0.0, 0.5 * (1 - self.m_age / self.LASTS))
        if self.m_age >= self.LASTS:
            self.m_state = GONE


class c_charged(c_shot):
    """0x3BB180: goes off wherever it ends, or when it is told to."""

    def __init__(self, *arguments, power, burst, **more):
        super().__init__(*arguments, **more)
        self.m_power, self.m_burst = int(power / 105), burst
        self.m_told = False

    def _pace(self):
        return self.m_data.m_speed * (1 + self.m_power)

    def fly(self):
        """0x3BB370"""
        if self.m_told:
            self._goes_off()
            return
        super().fly()
        if self.m_state == FADES:
            self._goes_off()

    def meet(self, stage=False, body=False):
        super().meet(stage, body)
        self._goes_off()

    def _goes_off(self):
        """0x3BB4A0"""
        self.m_state, self.m_solid = ENDS, False
        self.m_after.append(c_set_off(
            self.m_owner, self.m_burst, self.m_hits, self.m_bone,
            level=self.m_began + 1, look='e03254', pitch=0.0,
            power=self.m_power))
        self.m_owner.sound_far(58)


class c_column(c_shot):
    """0x3AEB30, 0x3AF070: goes off high above the feet."""
    STAYS, m_rises, HIGH, UPRIGHT = True, None, 70.0, True

    def __init__(self, *arguments, **more):
        super().__init__(*arguments, **more)
        self.m_data = data = copy.copy(self.m_data)
        data.m_radius = data.m_wide = 30.0          # 0x3AEE40
        data.m_stage = 10.0
        self.m_shown, self.m_phase = 0.5, 0
        self.m_sizes = {name: [1.0, 1.0] for name in 'ABCD'}
        self.m_more = {name: [1.0, 1.0] for name in 'ABCD'}

    def rise(self):
        return self.m_level + (self.m_count == self.m_data.m_count)

    def fly(self):
        self.m_from = self.m_place
        if self.m_life <= 0:
            self.m_state = GONE
        elif self.m_phase != 2:
            self._widens()
        elif self.m_age >= 45:
            self.m_phase = 3

    def _widens(self):
        first = not self.m_phase
        self.m_shown = max(0.0, self.m_shown - (0.05 if first else 0.0125))
        for name, more in self.m_more.items():
            if not first:
                more[0] -= 0.05
            for axis in (0, 1):
                self.m_sizes[name][axis] += more[axis]
        if first and self.m_age >= 5:
            self.m_phase, self.m_more = 1, {
                'A': [0.25, 0.25], 'B': [0.15, 0.1], 'C': [0.15, 0.1],
                'D': [0.15, 0.5]}
        elif self.m_age >= {1: 15, 3: 55}.get(self.m_phase, math.inf):
            self.m_phase += 1

    def part(self, name):
        across, along = self.m_sizes.get(name[-1], (1.0, 1.0))
        return 2 * self.m_age, (max(0.0, across),) * 2 + (
            along,), self.m_shown

    def pieces(self):
        middle = self.m_place + (0.0, self.HIGH, 0.0)
        return [(middle, middle)]


class c_flash_of_a_fist:
    """0x219E20: seen for some frames at the arm, and wider in each."""

    def __init__(self, fighter, look):
        self.m_fighter, self.m_look, self.m_age = fighter, look, 0
        self.m_state, self.m_shown, self.m_pitch = FLIES, 1.0, 0.0
        self.m_spin, self.m_size = (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)
        self.m_wide, self.m_more = [2.0, 0.5, 1.0], [1.0, 0.1]

    m_place = property(lambda self: self.m_fighter.reach(
        self.m_fighter, 'RForearm', (3.0, 0.0, 0.0)))
    m_yaw = property(lambda self: self.m_fighter.m_angle)

    def step(self):
        self.m_age += 1
        for axis, faster in enumerate((0.3, 0.2)):
            self.m_wide[axis] += self.m_more[axis]
            self.m_more[axis] += faster

    def shows(self, name):
        return not name.startswith('Fi')

    def seen(self, _name):
        return [(0.0, 0.0, tuple(self.m_wide), 1.0)]


class c_cage:
    """0x211A20: a ball, at first over who makes it and then around who is
    caught."""
    TURNS = math.radians(2.5)               # about each axis, in a frame

    def __init__(self, fighter, look):
        self.m_fighter, self.m_look = fighter, look
        self.m_bone, self.m_offset = 'Ground', (0.0, 11.0, 8.0)
        self.m_large, self.m_yaw, self.m_pitch = 0.0, 0.0, 0.0
        self.m_age = 0
        self.m_state, self.m_shown = FLIES, 1.0
        self.m_spin, self.m_size = (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)

    m_place = property(lambda self: self.m_fighter.reach(
        self.m_fighter, self.m_bone, self.m_offset))

    def closes(self, fighter):
        """Around somebody."""
        self.m_fighter, self.m_bone = fighter, 'Center'
        self.m_offset = 0.0, 0.0, 0.0

    def turn(self):
        self.m_yaw += self.TURNS
        self.m_pitch += self.TURNS

    def shows(self, name):
        return self.m_large > 0 and not name.startswith('Fi')

    def seen(self, _name):
        return [(0.0, 0.0, (self.m_large,) * 3, 1.0)]


class c_left_behind(c_shot):
    """0x3C7C70: only an effect, where somebody was."""
    LASTS, SEEN = 30, 'eff/e04/e04315'

    def start(self, place):
        super().start(place)
        self.m_solid = False
        self.flare(self.SEEN)

    def fly(self):
        self.m_from = self.m_place
        if self.m_age >= self.LASTS:
            self.m_state = GONE


class c_called(c_shot):
    """0x3C1780, 0x3C1FB0: turns to the opponent when it is called again."""
    FIRST, LEAST, SLOWER = 1.1, 0.6, 0.0423077
    TURNS, BY, EAGER = 20, math.radians(14), 1.4    # 0x4FC708

    def __init__(self, *arguments, eager=False, heavy=False, **more):
        super().__init__(*arguments, **more)
        self.m_eager, self.m_steered, self.m_fast = eager, True, 13 - heavy
        self.m_call, self.m_turning, self.m_left = False, False, 0
        self.m_speed, self.m_to = self.FIRST, None

    def call(self):
        self.m_call = True

    def shows(self, name):
        """One of seven sparks for 3 frames, and then none for 3."""
        beat = self.m_age // 3
        return super().shows(name) and (not name.startswith('BlB') or bool(
            beat % 2) and name[-1] == 'ABCDEFG'[beat * 5 % 7])

    def seen(self, name):
        """Six more of its light stay behind, one after the other."""
        out = super().seen(name)
        for late in range(4, 28, 4) if name == 'BlAA' else ():
            age = (self.m_age - late) % 32 if self.m_age >= late else 0
            if age:
                rises, falls = min(age, 4), max(0, age - 4)
                out.append((
                    -2 - age * self._pace() / 2, 0.0,
                    (0.5 + rises / 10 - falls / 50,) * 3,
                    max(0.0, 0.502 + 0.0941 * rises - 0.029 * falls)))
        return out

    def _turn(self):
        x, y, z = self.m_to - self.m_place
        wanted = [math.atan2(-y, math.hypot(x, z)), math.atan2(x, z)]
        self.m_left -= 1
        done, ways = self.m_left < 0, [self.m_pitch, self.m_yaw]
        if done:
            ways = wanted
        else:
            for axis, way in enumerate(ways):
                off = math.remainder(wanted[axis] - way, math.tau)
                done = abs(off) < self.BY           # the last one says so
                if not done:
                    off = self.BY if off > 0 else -self.BY
                ways[axis] = math.remainder(way + off, math.tau)
        self.m_pitch, self.m_yaw = ways
        if done:
            self.m_call = self.m_turning = False

    def fly(self):
        if self.m_call and not self.m_turning:
            self.m_turning, self.m_left = True, self.TURNS
            self.m_to, self.m_life = self._goal(), self.m_data.m_life
            self.m_speed = self.FIRST * (self.EAGER if self.m_eager else 1)
        if self.m_turning:
            self._turn()
        if self.m_life <= self.m_data.m_life - self.m_fast:
            self.m_speed = max(self.LEAST, self.m_speed - self.SLOWER)
        held = self.m_owner.m_seen[0][1] if self.m_steered else 0
        if held & 3:
            self.m_yaw += self.m_data.m_steers * (1 if held & 1 else -1)
        self._follow()
        self.m_from = self.m_place if self.m_age > 1 else self.m_from
        self.m_place = self.m_place + self.ahead() * (
            self._pace() * self.m_slower)
        if self.m_life <= 0:
            self.m_state, self.m_solid = FADES, False

    def _pace(self):
        return self.m_data.m_speed * self.m_speed


class c_spirit(c_shot):
    """0x3CBD90, 0x3CCC10: grows overhead, is thrown, or stays there alone."""
    LEAST, MOST, MORE, HIGH = 15.0, 100.0, 0.225, 5.0
    HOVERS, A_HIT, FADES_BY, GONE_AT = 1.05, 3.0, 0.15, 3.0
    HELD, THROWN, LEFT, SEEN = 0, 1, 2, 'eff/e01/e01370'
    # What shines around it, and how much larger that is seen once more.
    SHINES, GOLD, AGAIN = 'BlBA', (0.7451, 0.5451, 0.0), 1.15
    BLUE = 0.0, 0.1686, 0.6275              # once it is alone, 0x3CC470

    def __init__(self, owner, data, hits, bone, offset, level=2, golden=False,
                 hovers=False, records=(), index=1, **more):
        """`records` are those of a thrown one, and of one that is left."""
        super().__init__(owner, data, hits, bone, offset, level, **more)
        self.m_first, self.m_records, self.m_grows = data, records, bool(index)
        self.m_phase, self.m_power = self.HELD, self.LEAST
        self.m_more = self.MORE * (1 + golden) * (
            self.HOVERS if hovers else 1)
        self.m_move, self.m_off = owner.m_attack, None
        self.m_strong = level                       # which hit it is
        self._grown()

    def hit(self):
        """0x3CC870"""
        return self.m_hits[self.m_strong] if not self.m_spent and (
            self.m_strong < len(self.m_hits)) else None

    def _grown(self):
        size = self.m_power / 10
        self.m_data = data = copy.copy(self.m_first)
        data.m_radius, data.m_wide = data.m_radius * size, data.m_wide * size
        data.m_stage = max(5.0, data.m_stage * size)
        self.m_size = (size,) * 3

    def tint(self, name):
        if name != self.SHINES:
            return 1.0, 1.0, 1.0
        return self.BLUE if self.m_phase == self.LEFT else self.GOLD

    def seen(self, name):
        seen = super().seen(name)
        return seen + [
            (ahead, turn, tuple(self.AGAIN * one for one in size), clear)
            for ahead, turn, size, clear in seen if name == self.SHINES]

    def start(self, place):
        super().start(place)
        self.flare(self.SEEN, 0, True)

    def _goes_on(self, phase, level):
        self.m_phase, self.m_strong = phase, level
        self.m_first = self.m_records[phase - 1]
        self.m_life = self.m_first.m_life
        self.m_count = int(self.m_power / self.A_HIT)
        self._grown()

    def aim(self):
        """0x3CC2E0: at the opponent; returns which way that is."""
        x, y, z = self._there() - self.m_place
        self.m_pitch = math.atan2(-y, math.hypot(x, z))
        self.m_yaw = math.atan2(x, z)
        return self.m_yaw

    def throw(self):
        """0x3CC3A0: up and down steer it as long as the move goes on."""
        if self.m_phase == self.HELD:
            self._goes_on(self.THROWN, 3)
            self.m_flags |= STEERED

    def _leave(self):
        """0x3CC470: who held it does something else, or was hit."""
        if self.m_owner.m_state == HIT:
            self.m_power = 10 + (self.m_power - 10) / 2
        self._goes_on(self.LEFT, 4)

    def rise(self):
        return self.m_level

    def fly(self):
        owner = self.m_owner
        if self.m_phase == self.HELD:
            if self.m_off is None:
                self.m_off = self.m_place - owner.m_position
            self.m_from = self.m_place = self.m_off + owner.m_position
            if owner.m_attack is not self.m_move or owner.m_state != 54:
                self._leave()
            elif self.m_grows:
                self.m_power = min(self.MOST, self.m_power + self.m_more)
        else:
            if owner.m_attack is not self.m_move:
                self.m_flags &= ~STEERED
            super().fly()
            if self.m_phase == self.LEFT:
                self.m_power -= self.FADES_BY
                self.m_count = int(self.m_power / self.A_HIT)
                if self.m_power <= self.GONE_AT:
                    self.m_state = GONE
        self._grown()

    def meet(self, stage=False, body=False):
        """0x3CCA60: smaller by each hit."""
        if self.m_phase != self.HELD:
            self.m_power -= self.A_HIT
            self.m_count = int(self.m_power / self.A_HIT)
            self._grown()
        super().meet(stage, body)

    def pieces(self):
        if self.m_place is None:
            return []
        up = (0.0, self.HIGH * self.m_size[1], 0.0)
        return [(self.m_from + up, self.m_place + up)]


class c_globe(c_grows):
    """0x3D9AD0: in front of who holds it, and larger the longer that is."""
    SMALL, MOST, MORE, SEEN = 8.0, 16.0, 4 / 30, 'eff/e26/e26288'

    def __init__(self, owner, data, hits, bone, offset, level=1, **more):
        super().__init__(owner, data, hits, bone, offset, level, None, False,
                         **more)

    def start(self, place):
        super().start(place)
        self.flare(self.SEEN, along=True)

    def rise(self):
        """0x3D96F0"""
        return self.m_level if self.m_hit_before else 2 if self.m_held else 4

    def throw(self, record, pitch, yaw, power):
        """0x3D9F30"""
        self.m_pitch, self.m_yaw, self.m_first = pitch, yaw, record
        self.m_held, self.m_hit_before, self.m_level = False, False, 3
        self.m_life, self.m_count = record.m_life, int(3 * power) + 2
        self.m_flags = record.m_flags
        self.flare(self.SEEN, 1)

    def pieces(self):
        return c_shot.pieces(self)


class c_splash(c_late):
    """0x3DAB00: what a lump leaves where it ends."""
    STAYS, WAITS = True, 5

    def rise(self):
        return self.m_level


class c_lump(c_shot):
    """0x3DA660: larger the longer it was held back."""
    FASTER, LARGER = 4.0, 0.8

    def __init__(self, owner, data, hits, bone, offset, level, power, burst,
                 **more):
        super().__init__(owner, data, hits, bone, offset, level, **more)
        self.m_power, self.m_burst = power, burst
        self._swells(0)

    def _swells(self, frame):
        """0x3DD0F0: from small to wide and long, in ten frames."""
        wide, long = (0.1 + min(10, frame) * more for more in (0.19, 0.49))
        size = 0.5 + 0.5 * self.m_power
        self.m_size = wide * size, wide * size, long * size

    def _pace(self):
        return self.m_data.m_speed + self.FASTER

    def fly(self):
        super().fly()
        self._swells(self.m_age)
        if self.m_state == FADES:
            self._end()

    def meet(self, stage=False, body=False):
        super().meet(stage, body)
        self._end()

    def _end(self):
        """0x3DA340"""
        self.m_state = ENDS
        data = copy.copy(self.m_burst)
        size = data.m_looks + self.LARGER * self.m_power
        data.m_radius *= size
        data.m_wide *= size
        data.m_stage *= size
        data.m_looks = size
        self.m_after.append(c_splash(
            self.m_owner, data, self.m_hits, self.m_bone,
            level=self.m_began + 1, pitch=0.0))
        self.m_owner.sound_far(40)


class c_print(c_splash):
    """0x3DB220: where somebody ran; it bursts a little later."""
    WAITS = 11

    def fly(self):
        """0x3DAF00"""
        super().fly()
        if self.m_time == self.WAITS:
            self.m_owner.sound_far(33)
            self.flare('eff/e26/e26290')


class c_howl(c_shout):
    """0x3DBFB0: all around who howls."""
    SEEN = 'eff/e26/e26356'


class c_gale(c_breath):
    """0x3DF730: the breath of a super, which hits again and again."""
    WEAK, m_rises = 6, None

    def rise(self):
        """0x3DC620"""
        return self.m_level


class c_spat(c_first):
    """0x3DD350: a shot of which only its two effects are seen."""

    def start(self, place):
        super().start(place)
        for group in (1, 0):
            self.flare('eff/e30/e30292', group, True)
