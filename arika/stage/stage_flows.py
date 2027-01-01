"""What flows, burns and flashes in a stage: pictures that move on a part.

A part shows a piece of its picture, and the game moves that piece
(`+0x214`, `+0x218` of a node). Some parts stay where they are; of others it
sets up several copies in places of a list. See
`research/NATIVE_VU_PROGRAMS.md`.
"""
import math
import random

from arika.formats.models import quaternion
from arika.stage import native_stage_flow_data as data

RIVER, SEA, SKY = '_4UVsgmk0500', '_8UVsgmk0501', '_2sky00'
SPREAD = tuple((column / 4, row / 2) for row in (0, 1) for column in range(4))
DOWNWARDS = tuple((column / 4, row / 2) for column in range(4)
                  for row in (0, 1))
_SEA = tuple((index % 2 / 2, index // 2 / 4) for index in range(8))
# Frames that each place lasts, and the places.
STEPS = {
    SEA: (10, _SEA + _SEA[-2:0:-1]),                    # 0x287740
    '_8AFUVsgmk0800': (8, DOWNWARDS),                   # 0x241BC0: a fountain
    '_5UVsgmk0801': (8, SPREAD),
    '_1AFUVsgmk1100': (8, (                             # 0x2796C0: a fire
        (0.0, 0.0), (0.5, 0.0), (0.0, 0.5), (0.5, 0.5))),
    '_1UVsgmk1500': (8, (                               # 0x252A80: souls
        (0.0, 0.0), (0.0, 0.5), (0.5, 0.0), (0.5, 0.5))),
}
STEPS['_1UVsgmk1501'] = STEPS['_1UVsgmk1500']
SPRAY = '_8AFUVsgmk09'
MOVING = RIVER, *STEPS
ONCE = 1536                             # frames in which the river goes round
TURNS_IN = 1, 11                        # whose sky turns, 0x288A80, 0x29AB60
TURN = 2.4e-3 / 60                      # in a frame
COPIES = 8


def moved(name, frame):
    """How far the picture of a part that stays in its place is moved."""
    if name == RIVER:
        return 0.0, -(frame / ONCE % 1.0)
    if name not in STEPS:
        return 0.0, 0.0
    lasts, places = STEPS[name]
    return places[frame // lasts % len(places)]


def sprayed(age):
    """0x248090: the water of a hydrant, as long as it has been broken."""
    steps = (age + 4) // 5                          # the first after one
    return (steps if steps < 2 else 2 + steps % 2) / 4, 0.0


def sky_turn(stage, frame):
    """The turn of the sky, as a quaternion, or None where it rests."""
    half = TURN * frame / 2
    return (0.0, math.sin(half), 0.0, math.cos(half)) if (
        stage in TURNS_IN) else None


class _c_copy:
    """One that shows its pictures and then goes to another place."""

    def __init__(self, place, picture, waits):
        self.m_place, self.m_picture, self.m_waits = place, picture, waits
        self.m_time = 0


class _c_copies:
    """One part in several places."""
    FACES = False                       # does it turn to who looks?
    SIZE = 1.0, 1.0, 1.0

    def shown(self):
        """Name, place, turn, size and how far the picture is moved."""
        return [(self.m_name, place, turn, self.SIZE, shift)
                for place, turn, shift in self.seen()]


class c_strikes(_c_copies):
    """0x273B40, 0x274280: lightning, 2 frames for each picture."""
    LASTS, SEEN, PICTURES = 2, 7, 8     # as the last comes, it goes on
    SHIFTS = SPREAD

    def __init__(self, name, places, turns, chooser=random):
        self.m_name, self.m_places, self.m_chooser = name, places, chooser
        self.m_turns = [quaternion(turn) for turn in turns]
        first = chooser.randrange(len(places))
        self.m_copies = [_c_copy(
            (first + index) % len(places), self._first(), self._waits())
            for index in range(COPIES)]

    def _first(self):
        return -1

    def _waits(self):
        """A tenth of a second, or up to two."""
        return self.m_chooser.uniform(6.0, 12.0)

    def _moves(self, copy):
        """To the next place of the list where no other one is."""
        taken = {one.m_place for one in self.m_copies if one is not copy}
        count = len(self.m_places)
        copy.m_place = next(
            place for place in (
                (copy.m_place + more) % count for more in range(1, count + 1))
            if place not in taken)

    def step(self):
        for copy in self.m_copies:
            if copy.m_waits > 0:
                copy.m_waits -= 1
                continue
            copy.m_time += 1
            if copy.m_time < self.LASTS:
                continue
            copy.m_time, copy.m_picture = 0, copy.m_picture + 1
            if copy.m_picture >= self._ends():
                self._moves(copy)
                copy.m_picture, copy.m_waits = self._first(), self._waits()

    def _ends(self):
        return self.SEEN

    def seen(self):
        """Where each one is, its turn, and how far its picture is moved."""
        return [(self.m_places[copy.m_place], self.m_turns[copy.m_place],
                 self.SHIFTS[copy.m_picture])
                for copy in self.m_copies if 0 <= copy.m_picture < self.SEEN]


class c_spouts(c_strikes):
    """0x2748F0, 0x274EE0: water, seen in half of the time."""
    LASTS, SEEN = 5, 4

    def __init__(self, name, places, turns, chooser=random, begins=0):
        self.m_begins = begins
        super().__init__(name, places, turns, chooser)
        self.m_begins = 0

    def _first(self):
        return self.m_begins

    def _waits(self):
        return 0

    def _ends(self):
        return self.PICTURES


class c_smoke(_c_copies):
    """0x290810: a column of smoke that turns to who looks."""
    LASTS, SHIFTS, FACES = 7, DOWNWARDS, True

    def __init__(self, name, places, chooser=random):
        self.m_name, self.m_places, self.m_time = name, places, 0
        self.m_first = [chooser.randrange(8) for _place in places]

    def step(self):
        self.m_time += 1

    def seen(self):
        return [(place, (0.0, 0.0, 0.0, 1.0), self.SHIFTS[
            (first + self.m_time // self.LASTS) % 8])
                for place, first in zip(self.m_places, self.m_first)]


class _c_splash:
    """Some pictures, one after the other, each time that it starts."""

    def __init__(self, name, lasts, shifts):
        self.m_name, self.m_lasts, self.m_shifts = name, lasts, shifts
        self.m_place, self.m_turn, self.m_age = None, None, None

    def start(self, place, turn):
        self.m_place, self.m_turn, self.m_age = place, quaternion(turn), 0

    def step(self):
        if self.m_age is not None:
            self.m_age += 1
            if self.m_age > self.m_lasts * (len(self.m_shifts) - 1):
                self.m_age = None       # the last one is never seen

    def shift(self):
        return self.m_shifts[max(0, self.m_age - 1) // self.m_lasts]


class c_fish:
    """0x2A4650: a large fish that leaps out of the water and back into it.

    It swings around `PLACE`, from -95 to 110 degrees; above 75 it is in the
    water again.
    """
    FACES, FILE = False, '_1sgmk3400'
    PLACE, TURNED = (-350.0, 26.5, 230.0), math.radians(-75)
    BEGINS, DIVES, ENDS = -95.0, 75.0, 110.0
    FAST, SLOW, SLOWER, AFTER = 0.05, 0.02, 0.001, 78       # 1.3 seconds
    OUT = (((10.0, 13.5, 24.0), (45, -74, -48)),
           ((20.0, 13.5, 20.0), (45, -74, -48)),
           ((8.5, 14.8, 29.0), (0, 0, 0)))
    IN = (((-5.0, 13.5, -27.0), (194, 65, -166)),
          ((-10.0, 13.5, -30.0), (194, 65, -166)),
          ((-9.5, 14.8, -35.0), (0, 0, 0)))

    def __init__(self, chooser=random):
        self.m_chooser = chooser
        quarters = tuple((half / 2, row / 2) for row in (0, 1)
                         for half in (0, 1))
        rings = tuple((column / 4, row / 4) for row in (0, 1)
                      for column in range(4))
        self.m_splashes = [
            _c_splash('_1AFUVsgmk2000', 5, quarters),
            _c_splash('_1AFUVsgmk2000', 5, quarters),
            _c_splash('_1AFUVsgmk2100', 9, rings)]
        self._rest()

    def _rest(self):
        """Under water for two or three seconds."""
        self.m_phase, self.m_waits = 'rests', self.m_chooser.uniform(120, 180)
        self.m_angle = self.BEGINS
        self.m_speed, self.m_more = self.FAST, -self.SLOWER

    def _splash(self, places):
        for splash, (place, turn) in zip(self.m_splashes, places):
            splash.start(place, turn)

    def _swing(self):
        """Slower as it rises, and then faster again."""
        if self.m_speed <= self.FAST:
            self.m_speed += self.m_more
            if self.m_speed < self.SLOW:
                self.m_more = self.SLOWER
        self.m_angle += 90 * self.m_speed

    def step(self):
        if self.m_phase == 'rests':
            self.m_waits -= 1
            if self.m_waits < 0:
                self.m_phase = 'leaps'
                self._splash(self.OUT)
        elif self.m_phase == 'leaps':
            before = self.m_angle
            self._swing()
            if before > self.DIVES:
                self.m_phase, self.m_waits = 'dives', self.AFTER
                self._splash(self.IN)
        else:
            if self.m_angle < self.ENDS:
                self._swing()
            self.m_waits -= 1
            if self.m_waits < 0:
                self._rest()
        for splash in self.m_splashes:
            splash.step()

    def _turn(self):
        """Around the vertical, and then around its own side."""
        y, z = self.TURNED / 2, math.radians(self.m_angle) / 2
        return (math.sin(y) * math.sin(z), math.sin(y) * math.cos(z),
                math.cos(y) * math.sin(z), math.cos(y) * math.cos(z))

    def shown(self):
        out = [] if self.m_phase == 'rests' else [(
            self.FILE, self.PLACE, self._turn(), (1.0,) * 3, (0.0, 0.0))]
        return out + [(
            one.m_name, tuple(map(sum, zip(self.PLACE, one.m_place))),
            one.m_turn, (2.0,) * 3, one.shift())
            for one in self.m_splashes if one.m_age is not None]


def copies(stage, chooser=random):
    """What a stage sets up in several places."""
    if stage == 5:
        return [
            *(c_strikes(name, data.BOLTS_AT, data.BOLTS_TURNED, chooser)
              for name in ('_1UVsgmk1700', '_1UVsgmk1701')),
            *(c_strikes(name, data.SPARKS_AT, data.SPARKS_TURNED, chooser)
              for name in ('_1AFUVsgmk1800', '_1AFUVsgmk1802')),
            c_spouts('_1AFUVsgmk1900', data.SPOUTS_AT, data.SPOUTS_TURNED,
                     chooser, 4),
            c_spouts('_1AFUVsgmk1901', data.TALL_SPOUTS_AT,
                     data.TALL_SPOUTS_TURNED, chooser),
            c_fish(chooser)]
    if stage == 7:
        return [c_smoke(name, data.SMOKE_AT[first:last], chooser)
                for name, first, last in (
                    ('_8UVsgmk2800', 0, 5), ('_8UVsgmk2801', 5, 9),
                    ('_8UVsgmk2802', 9, 10))]
    return []
