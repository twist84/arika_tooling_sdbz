"""Shots of special moves, after the class at 0x4F5160 of the EU-beta ELF.

A shot starts at a bone, looks up or down at the opponent, and flies on. By
its record it can be steered with up and down, turn after the opponent, or hit
more than once: then it does nothing for some frames after each hit.
"""
import copy
import math

import numpy as np

from arika_native_shot_curves import CURVES


STARTS, FLIES, HITS, FADES, ENDS, GONE = (
    'starts', 'flies', 'hits', 'fades', 'ends', 'gone')
# Of a record (0x4AD490 and on): what the shot can do.
STEERED, FOLLOWS = 0x400, 0x800
HIT, THROWN = 36, 51                    # states of a fighter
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
          5: ('e05344',),
          9: ('e09250', 'e09342'), 10: ('e10346',),
          11: ('e09250', 'e09342'), 22: ('e22276',), 23: ('e23282',),
          27: ('e05344',), 29: ('e02244', 'e02245', 'e02340', 'e29291'),
          30: ('e03252',)}
THINNER = 1.0, 0.8, 0.5                 # of a row, one after the other


def model(name):
    return 'eff/%s/%s' % (name[:3], name)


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

    def __init__(self, owner, data, hits, bone, offset=(0.0, 0.0, 0.0),
                 level=1, look=None, turn=0.0, pitch=None, spin=0.0):
        """`look` is its model, `turn` how it is turned at first."""
        self.m_owner, self.m_target = owner, owner.m_other
        self.m_number, self.m_data = owner.m_moves.m_number, data
        self.m_hits, self.m_level = hits, level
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
        self.m_spent = False
        self.m_slower = 1.0
        self.m_shown, self.m_size = 1.0, (data.m_looks,) * 3
        self.m_place = self.m_from = None

    def fired(self):
        """What the comparison with the original looks at."""
        return (self.m_data.m_at, self.m_level, self.m_bone, *self.m_offset,
                self.m_tilt, self.m_turned)

    # -- the way it goes ----------------------------------------------------

    def start(self, place):
        """0x3D1C90"""
        x, _y, z = self.m_owner.m_position
        self.m_place = np.array(place, float)
        self.m_from = np.array((x, self.m_place[1], z), float)
        if self.m_aims:                             # 0x3D1280
            there = self.m_target.m_position
            way = (there[0] - x, self._goal()[1] - self.m_place[1],
                   there[2] - z)
            cone = self.m_data.m_cone
            self.m_pitch = max(-cone, min(cone, math.atan2(-way[1], max(
                5.0, math.hypot(way[0], way[2])))))
        self.m_state = FLIES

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
        elif self.m_flags & FOLLOWS and not held & 3:   # 0x3D1070
            x, y, z = self._goal() - self.m_place
            if math.hypot(x, z) >= NEAR:
                turns, widest = self.m_data.m_turns, self.m_data.m_widest
                self.m_pitch = follow(self.m_pitch, math.atan2(
                    -y, math.hypot(x, z)), turns, widest)
                self.m_yaw = follow(
                    self.m_yaw, math.atan2(x, z), turns, widest)
        self.m_from = self.m_place if self.m_age > 1 else self.m_from
        self.m_place = self.m_place + self.ahead() * (
            self.m_data.m_speed * self.m_slower)
        if self.m_life <= 0:
            self.m_state = FADES
            self.m_solid = False

    # -- what it meets ------------------------------------------------------

    def meet(self, stage=False):
        """0x3B6BE0, 0x3DF930"""
        self.m_level = self.rise()
        self.m_hit_before = True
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
        if name.startswith('Fi'):                   # at the hand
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

    def pieces(self):
        return [] if self.m_place is None else [(self.m_from, self.m_place)]


class c_ray(c_shot):
    """0x3B1CA0: part of a row that turns along with who fires it."""
    m_phase = 0

    def start(self, place):
        aimed, self.m_pitch = self.m_pitch, 0.0
        self.m_way = self.ahead()                   # not up or down yet
        self.m_pitch = aimed
        super().start(place)
        self.m_begin, self.m_frames = self.m_place, 0
        thin = THINNER[min(self.m_phase, 2)] * self.m_data.m_looks
        self.m_size = thin, thin, self.m_data.m_looks

    def fly(self):
        """0x3B1AC0"""
        self.m_frames += 1
        self.m_from = self.m_place if self.m_frames > 1 else self.m_from
        self.m_place = self.m_begin + self.m_way * (
            self.m_frames * self.m_data.m_speed)
        if self.m_guided():
            self.m_yaw = self.m_owner.m_angle
        else:
            self.m_guided = lambda: False
        self.m_way = self.ahead()                   # seen a frame later
        if self.m_life <= 0:
            self.m_state, self.m_solid = ENDS, False

    def m_guided(self):
        return False


class c_first(c_shot):
    """0x3BFE60: its first hit is another one than the rest."""
    m_rises = 'first'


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


class c_returns(c_first):
    """0x3CA040: flies, stops, and comes back to who threw it."""
    AWAY, LESS, MORE, FAST, CLOSE = 60, 0.1, 0.1, 1.5, 5.0

    def __init__(self, owner, data, hits, bone, offset, level, back, **more):
        super().__init__(owner, data, hits, bone, offset, level, **more)
        self.m_back, self.m_phase, self.m_time = back, 0, self.AWAY
        self.m_fast = data.m_speed

    def rise(self):
        return self.m_level if self.m_hit_before else 2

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
        return self.m_level if self.m_held or self.m_hit_before else 4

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
            self.m_count = 5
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

    def meet(self, stage=False):
        super().meet(stage)
        self._end()

    def _end(self):
        """0x3DE6F0"""
        self.m_state = ENDS
        self.m_after.append(c_late(
            self.m_owner, self.m_burst, self.m_hits, self.m_bone, level=2,
            pitch=0.0))
        self.m_owner.sound_far(40)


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
    RINGS, APART, LATER = 'BdBA', 13.0, 4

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
    """0x3B9000: out of the mouth, up at an angle."""

    def start(self, place):
        super().start(place)
        self.m_pitch = math.radians(-50)
