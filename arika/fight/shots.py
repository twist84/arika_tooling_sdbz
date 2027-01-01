"""What the shots of special moves look like, by the class of each kind.

How they fly and what they do is in Rust: see `arika_rules::shots`.
"""
import math

import numpy as np

from arika.fight.native_special_data import CARD_MOVES, SHARED
from arika.fight.shot_blend import LONGEST
from arika.rules import KIAI, c_flight

STARTS, FLIES, HITS, FADES, ENDS, GONE = (
    'starts', 'flies', 'hits', 'fades', 'ends', 'gone')
CLEAR = 2.0                             # 256 of 128: goes around (8 bits)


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


class c_shot(c_flight):
    __slots__ = ()
    m_kind, m_flash = 'shot', None      # as others of `c_blasts` have them
    m_carries = None                    # a part of its owner, and how it lies
    PARTS = None

    def shows(self, name):
        """Whether a part of its model is to be seen now."""
        if name.startswith(('Fi', 'Fl')):           # at the hand
            return False
        if self.PARTS is None or not name.startswith(self.PARTS[0]):
            return True
        letters, frames = self.PARTS[1:]
        return name[-1] == letters[self.m_age // frames % len(letters)]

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


class c_ray(c_shot):
    """0x3B1CA0: part of a row that turns along with who fires it."""
    __slots__ = ()


class c_first(c_shot):
    """0x3BFE60: its first hit is another one than the rest."""
    __slots__ = ()
    # The fist of 16, and how it lies in the light: a quarter about x, then
    # about y (0x4AEC10).
    FIST = 'MeshRWeapon', (0.0, 0.0, -1.0), (-0.5, -0.5, -0.5, 0.5)

    @property
    def m_carries(self):
        return self.FIST if getattr(self, 'm_fist', False) else None


class c_lengthens(c_first):
    """0x3C98A0: looks longer the further it is from where it began."""
    __slots__ = ()


class c_corner(c_shot):
    """0x3B8150: beside the opponent it stops, and goes on toward it."""
    __slots__ = ()


class c_guided(c_shot):
    """0x3C0680: waits while the button is held, then goes for the other."""
    __slots__ = ()


class c_kiai(c_shot):
    """0x3A85F0, 0x3A8EF0: a gust that is there at once, in four balls."""
    __slots__ = ()
    BALLS, SHOWS, HIGH = KIAI, 4, 13.0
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
    __slots__ = ()


class c_grows(c_shot):
    """0x3C8D80: over the hand as long as it is held, and then thrown."""
    __slots__ = ()
    PARTS = 'BdA', 'ABCDEFGH', 2        # one of them at a time, for 2 frames


class c_late(c_shot):
    """0x3DEAF0: what bursts where another ended; it hurts a little later."""
    __slots__ = ()


class c_bursts(c_shot):
    """0x3DE390: waits in the air, flies, and bursts wherever it ends."""
    __slots__ = ()


class c_big_burst(c_late):
    """0x3A9210, 0x3A93E0: the burst of the Big Bang Attack, which grows."""
    __slots__ = ()
    BEATS, SWELLS = 5, 0.1

    def shows(self, name):
        return name in ('BlAB', 'BlAC', 'BdCA')

    def part(self, _name):
        beat = math.sin(math.pi * (self.m_age % self.BEATS) / self.BEATS)
        return 0.0, (1 + self.SWELLS * beat,) * 3, 1.0


class c_big_bang(c_shot):
    """0x3C0AD0: bursts wherever it ends."""
    __slots__ = ()

    def shows(self, name):
        return name in ('BlAA', 'BdAA')


class c_stalks(c_shot):
    """0x3C0E30, 0x3C1170: a light one gets faster, a heavy one slower."""
    __slots__ = ()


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


class c_field(c_shot):
    """What stays where it is; its parts grow, turn and fade by curves."""
    __slots__ = ()

    def part(self, name):
        for names, (turn, size, clear) in self.m_parts:
            if name in names:
                return turn or 0.0, (1.0 if size is None else size,) * 3, (
                    1.0 if clear is None else min(1.0, clear % CLEAR))
        return super().part(name)


class c_breath(c_field):
    """0x3A3F10: a burst out of the mouth; it takes other shots along."""
    __slots__ = ()


class c_mine(c_field):
    """0x3A4E00: longer and larger the longer it was held back."""
    __slots__ = ()


class c_drill(c_shot):
    """0x3B4EE0: a long beam that goes through everybody."""
    __slots__ = ()
    WHOLE, LEAVES = 182.6, 80.0
    RINGS, APART, LATER = 'BdBA', 13.0, 4

    @property
    def m_like(self):
        return LONGEST if self.m_began == 3 else None

    def whole(self):
        """0x3B5A48: does it leave the hand soon?"""
        return self.m_place is not None and (
            self.m_far >= self.WHOLE - self.LEAVES)

    def over(self):
        return self.m_state in (FADES, ENDS, GONE)

    def part(self, name):
        """0x3B5560, 0x3B58F0"""
        if name == self.RINGS:
            return math.radians(13.33) * self.m_age, (1.0,) * 3, 1.0
        long = min(1.0, self.m_far / (self.WHOLE * self.m_data.m_looks))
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
    __slots__ = ()

    def shows(self, name):
        return name == ('HdBA' if self.m_began == 2 else 'HdAA')


class c_beamlet(c_shot):
    """0x3BAA50: as long as it has come, and shorter with each hit."""
    __slots__ = ()


class c_held(c_shot):
    """A disc that stays with who throws it, until it is thrown."""
    __slots__ = ()

    def shows(self, name):
        """0x3BD380"""
        return name == ('BdAB' if self.m_more else 'BdAA')


class c_disc(c_held):
    """0x3BCFA0: cuts through everybody."""
    __slots__ = ()


class c_circler(c_held):
    """0x3CB080: circles around who made it, wider and wider."""
    __slots__ = ()


class c_falling(c_shot):
    """With a weight: it only goes on, and falls."""
    __slots__ = ()


class c_lob(c_falling):
    """0x3BD7B0: a ball that comes apart in the air."""
    __slots__ = ()

    def shows(self, name):
        return name == 'BdAA'


class c_scatters(c_falling):
    """0x3BE090: falls, and burns where it lands."""
    __slots__ = ()

    def shows(self, name):
        return name == 'HdAA'


class c_pillar(c_shot):
    """0x3A7DB0: fire that rises from the ground."""
    __slots__ = ()

    def shows(self, name):
        return name == 'BdBA'


class c_fire(c_shot):
    """0x3D70E0, 0x3D79C0, 0x3DF580: fire on the spot, at three heights."""
    __slots__ = ()
    # From which frame on a part of it is so large and grows (0x4B1700).
    RINGS = ((0, (3, 0.1, 3), (0, 0.58, 0)), (5, (3, 3, 3), (0.5, 0.2, 0.5)),
             (15, (8, 5, 8), (0.4, -0.266, 0.4)))
    FLAMES = ((0, (3, 0.1, 3), (0, 0.326, 0)),
              (15, (3, 5, 3), (0.36, -0.266, 0.36)))
    CLEAR, CLEARER, AGAIN = 0.502, 0.01675, 30          # 0x4B1800
    GROWS = {'BdAB': (RINGS, (0, 5, 10)), 'BdBA': (FLAMES, (5, 10)),
             'BdBB': (FLAMES, (15, 20))}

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
    __slots__ = ()
    LATE, LASTS = (5, 10, 15, 20), 20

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
    __slots__ = ()

    def shows(self, name):
        return name in ('BdA' + self.m_shape, 'BlA' + self.m_shape)


class c_under(c_shot):
    """0x3C1260: under or over the opponent it turns to it."""
    __slots__ = ()


class c_seeker(c_shot):
    """0x3B7BB0: straight at the opponent, and longer the further it is."""
    __slots__ = ()

    def part(self, name):
        if name == 'BdAA':
            return 0.0, (1.0, 1.0, max(0.01, self.m_far)), 1.0
        if name == 'BdBA':
            return 0.0, (2 * (1 - self.m_far),) * 3, 1.0
        return super().part(name)


class c_bomb(c_falling):
    """0x3D3B10: sticks to whom it meets, and waits for a word."""
    __slots__ = ()
    HURRIES = 180                       # frames before its end

    def shows(self, name):
        return name == 'BdAA'

    def hue(self):
        """0x3D4D44: it beats red, and faster near its end."""
        less = abs(math.sin(math.pi * self.m_time / (
            60 if self.m_left > self.HURRIES else 15))) if (
                self.m_phase == 'sticks') else 0.0
        return 1.0, 1.0 - less, 1.0 - less, 1.0


class c_blown(c_field):
    """0x3D3610: the burst of the bomb; its hit ends before it does."""
    __slots__ = ()
    # 0x3D36F0: a dark copy of its part, and two that turn and change color.
    BEGINS, TURNS = 5, math.radians(40)

    def layers(self, name):
        out = [(*one, (1.0,) * 4, 'dark') for one in self.seen(name)] if (
            self.m_time > self.BEGINS) else []
        return out + [
            (0.0, self.TURNS * (self.m_time - begins), (size,) * 3, 1.0,
             tuple(hue), 'clear')
            for begins, size, hue, over in self.m_glows
            if self.m_time > begins and not over]


class c_shell_burst(c_blown):
    """0x3D3610, where a shell ends."""
    __slots__ = ()

    def shows(self, name):
        return name == 'BdAB'


class c_shell(c_shot):
    """0x3D4230, 0x3D8460: bursts wherever it ends."""
    __slots__ = ()

    def shows(self, name):
        return name == 'BdAA'


class c_splinter(c_shot):
    """0x3D6CB0, 0x3D6550: turned aside at first, and straight again."""
    __slots__ = ()

    def shows(self, name):
        return name in ('BdAB', 'Hdaa', 'BdBE')


class c_splits(c_shot):
    """0x3D4480, 0x3D53E0: into four, at a word or at its end."""
    __slots__ = ()

    def shows(self, name):
        return name in ('BdAA', 'Hdaa', 'BdBE')


class c_tall_burst(c_shot):
    """0x3D70E0, 0x3D79C0: where a mine goes off; higher in each frame."""
    __slots__ = ()
    HURTS = 35                          # frames

    def shows(self, name):
        return name in ('BdBA', 'BdAB', 'BdBB')

    def part(self, _name):
        large = min(1.0, self.m_age / 5)
        return 0.0, (large,) * 3, max(0.0, 1 - self.m_age / self.HURTS)


class c_strewn(c_falling):
    """0x3D47A0, 0x3D5D10: a mine that falls, lies, blinks and goes off."""
    __slots__ = ()

    @property
    def m_lies(self):
        return self.m_phase > 0

    def shows(self, name):
        return name == 'BdAA'

    def hue(self):
        """0x3D5F2C: red and plain in turn, each for 5 frames."""
        red = self.m_phase == 2 and self.m_time and not (
            (self.m_time - 1) // 5 % 2)
        return (1.0, 0.0, 0.0, 1.0) if red else (1.0,) * 4


class c_lance(c_shot):
    """0x3DD910, 0x3DDE20: longer and longer, and it goes through."""
    __slots__ = ()
    PALES = 0.1215686, 0.0431373, 0.1498039     # green, blue, how strong

    def hue(self):
        """0x3DDEE8: it pales at first."""
        since = min(4, max(0, self.m_age - 1))
        return (1.0, *(1.0 - since * less for less in self.PALES))


class c_whip(c_shot):
    """0x3CEA70, 0x3CF100: five pieces that hang on the hand and swing."""
    __slots__ = ()
    PART, BENDS = 38.18076, math.radians(40)
    LEVELS = 2, 2, 3, 3, 3              # the hit of each piece, 0x4FC778

    def shows(self, _name):
        return False                                # `_draw_whip` does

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


class c_house(c_shot):
    """0x3D8B40, 0x3D9220: comes down around the other one, who cannot leave.

    Its walls stop everybody but its owner, and its floor carries both.
    """
    __slots__ = ()


class c_ring(c_shot):
    """0x3DB590, 0x3DBB50: spins, and follows to the sides or up and down."""
    __slots__ = ()

    def part(self, _name):
        return (math.pi / 2 if self.m_heavy else 0.0), (
            0.5, 0.5, self.m_long), 1.0


class c_sphere(c_shot):
    """0x3A98C0, 0x3A9C40: what is left of a charged one; it stays."""
    __slots__ = ()

    def shows(self, name):
        return name.startswith(('BdC', 'BdD', 'BlAC', 'BlAB'))


class c_loaded(c_shot):
    """0x3C82E0, 0x3C86F0: down, or up a little; it bursts where it ends."""
    __slots__ = ()

    def shows(self, name):
        return name in ('BdAA', 'BdBB', 'BdBA', 'BlAA')


class c_wave(c_shot):
    """0x3BE700: out of a sword; it lies flat, stands up, or both cross."""
    __slots__ = ()
    LIES = 0, 2                         # which of them lie flat

    def part(self, name):
        turn, size, clear = super().part(name)
        return turn + (math.pi / 2 if self.m_way in self.LIES else 0.0), (
            size), clear


class c_past(c_shot):
    """0x3BEF70: at where the opponent was when the move began."""
    __slots__ = ()


class c_dashes(c_shot):
    """0x3C8830: what is seen around who dashes; it does nothing."""
    __slots__ = ()


class c_cross(c_shot):
    """0x3AA060: a great cut that stays, and grows before it is gone."""
    __slots__ = ()

    def part(self, name):
        return self.m_turn, (
            self.m_wide if name == 'HdAA' else self.m_tall,) * 3, 1.0


class c_pulses(c_shot):
    """0x3BF330: three of its shape, one behind the other."""
    __slots__ = ()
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
    __slots__ = ()


class c_outburst(c_barrier):
    """0x3AF740: the same, around somebody who breaks out."""
    __slots__ = ()


class c_flash_down(c_shot):
    """0x3AAD70: out of an arm into the floor, where it bursts."""
    __slots__ = ()

    def shows(self, name):
        return name in ('HdAA', 'HdAB')


class c_crater(c_field):
    """0x3ABC10: the burst of a shot that went into the floor."""
    __slots__ = ()

    def shows(self, name):
        return name in ('HdBA', 'HdBB', 'BlAA', 'BlAB')


class c_gust(c_shot):
    """0x3BC2F0: a wind that a light one speeds up, and a heavy one slows."""
    __slots__ = ()


class c_eye(c_shot):
    """0x3C4450: a wind that comes to stand, and others make it larger."""
    __slots__ = ()
    LARGEST = 4                         # how many winds are in it
    TURNS = {'Bd': 70, 'Bl': 50}            # degrees in a frame

    def shows(self, name):
        if name.startswith('Bl'):                   # the last ones in turn
            return self.m_wound >= self.LARGEST and (
                name == ('BlAA', 'BlAB', 'BlBA', 'BlBB', 'BlBC', 'BlBD',
                         'BlBE')[self.m_age // 2 % 7])
        return super().shows(name)

    def part(self, name):
        tall = 1.5 - 0.025 * self.m_age if self.m_age < 20 else (
            1.1 + 0.1 * math.cos(self.m_age / 20 * math.pi))
        return math.radians(self.TURNS.get(name[:2], 0)) * self.m_age, (
            1.0, tall, 1.0), 1.0


class c_twister(c_shot):
    """0x3C6890: a tall one, where a flying one was when she waved."""
    __slots__ = ()


class c_blade(c_returns):
    """0x3BB5C0: a blade, and faintly where it was some frames before."""
    __slots__ = ()
    BEFORE = (2, 50 / 255), (5, 30 / 255)

    def seen(self, name):
        (_ahead, turned, size, clear), = super().seen(name)
        return [(0.0, turned, size, clear)] + [
            (-math.dist(self.m_place, self.m_places[index]), turned, size,
             clear * part) for index, part in self.BEFORE]


class c_shout(c_barrier):
    """0x3D8880: in front of who shouts, and it hits again and again."""
    __slots__ = ()


class c_shouted(c_shot):
    """0x3AE0B0, 0x3AE390: out of the mouth of a giant, and stays there."""
    __slots__ = ()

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
    __slots__ = ()


class c_set_off(c_shot):
    """0x3A68C0, 0x3A6E80: what is left of a charged ball."""
    __slots__ = ()


class c_charged(c_shot):
    """0x3BB180: goes off wherever it ends, or when it is told to."""
    __slots__ = ()


class c_column(c_shot):
    """0x3AEB30, 0x3AF070: goes off high above the feet."""
    __slots__ = ()
    UPRIGHT = True

    def part(self, name):
        place, sizes = 2 * 'ABCD'.find(name[-1]), self.m_sizes
        across, along = sizes[place:place + 2] if place >= 0 else (1.0, 1.0)
        return 2 * self.m_age, (max(0.0, across),) * 2 + (
            along,), self.m_shown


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
    __slots__ = ()


class c_called(c_shot):
    """0x3C1780, 0x3C1FB0: turns to the opponent when it is called again."""
    __slots__ = ()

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
                    -2 - age * self.m_pace / 2, 0.0,
                    (0.5 + rises / 10 - falls / 50,) * 3,
                    max(0.0, 0.502 + 0.0941 * rises - 0.029 * falls)))
        return out


class c_spirit(c_shot):
    """0x3CBD90, 0x3CCC10: grows overhead, is thrown, or stays there alone."""
    __slots__ = ()
    LEFT = 2                            # its phase
    # What shines around it, and how much larger that is seen once more.
    SHINES, GOLD, AGAIN = 'BlBA', (0.7451, 0.5451, 0.0), 1.15
    BLUE = 0.0, 0.1686, 0.6275              # once it is alone, 0x3CC470

    def seen(self, name):
        seen = super().seen(name)
        return seen + [
            (ahead, turn, tuple(self.AGAIN * one for one in size), clear)
            for ahead, turn, size, clear in seen if name == self.SHINES]

    def tint(self, name):
        if name != self.SHINES:
            return 1.0, 1.0, 1.0
        return self.BLUE if self.m_phase == self.LEFT else self.GOLD


class c_globe(c_grows):
    """0x3D9AD0: in front of who holds it, and larger the longer that is."""
    __slots__ = ()


class c_splash(c_late):
    """0x3DAB00: what a lump leaves where it ends."""
    __slots__ = ()


class c_lump(c_shot):
    """0x3DA660: larger the longer it was held back."""
    __slots__ = ()


class c_print(c_splash):
    """0x3DB220: where somebody ran; it bursts a little later."""
    __slots__ = ()


class c_howl(c_shout):
    """0x3DBFB0: all around who howls."""
    __slots__ = ()


class c_gale(c_breath):
    """0x3DF730: the breath of a super, which hits again and again."""
    __slots__ = ()


class c_spat(c_first):
    """0x3DD350: a shot of which only its two effects are seen."""
    __slots__ = ()
