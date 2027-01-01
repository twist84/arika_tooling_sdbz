"""Those who live on a stage and watch the match.

They have models of their own, `stg/sgmk..`, next to those of the stages.
"""
import math
import random

SECOND = 60.0                           # frames
TURNS = 0.1                             # of the rest of a turn, in a frame


def facing(x, z):
    """The rotation of somebody who looks that way."""
    half = math.atan2(x, z) / 2
    return 0.0, math.sin(half), 0.0, math.cos(half)


class c_bystander:
    """Where one is, which motion it makes, and for how long already."""
    FILE, AREA = None, 0                # of the stage, when it has two

    def __init__(self, place, motion, chooser):
        self.m_chooser = chooser
        self.m_position, self.m_rotation = place, (0.0, 0.0, 0.0, 1.0)
        self.m_motion, self.m_seconds = motion, 0.0

    def _moves(self, motion):
        self.m_motion, self.m_seconds = motion, 0.0

    def step(self, places):
        """`places` are those of the fighters."""
        self.m_seconds += 1 / SECOND

    def _sight(self, places):
        """The rotation with which it looks between the fighters."""
        x, _y, z = ((a + b) / 2 for a, b in zip(*places))
        return facing(x - self.m_position[0], z - self.m_position[2])


class c_satan(c_bystander):
    """0x298CD0, 0x298F70: beside the ring of stage 7. He laughs, and cowers
    while a fighter is near him.
    """
    FILE, PLACE, NEAR = 'stg/sgmk31/sgmk31', (-110.0, 12.0, -220.0), 100.0
    COWERS, AGAIN = 'msgmk3104', (2.0, 2.0)
    # What he does out of 16 times: how it begins and for how long, and how
    # it goes on (0x48DEC0).
    LAUGHS = 'msgmk3101a', 0.43, 'msgmk3101l'
    BOASTS = 'msgmk3102a', 0.566, 'msgmk3102l'
    OTHER = 'msgmk3103', None, None
    WHAT = (LAUGHS,) * 12 + (BOASTS,) * 2 + (OTHER,) * 2

    def __init__(self, chooser=random):
        super().__init__(self.PLACE, self.LAUGHS[2], chooser)
        self.m_does, self.m_begins, self.m_left = self.LAUGHS, False, 0.0

    def _for(self):
        least, more = self.AGAIN
        return least + more * self.m_chooser.random()

    def step(self, places):
        super().step(places)
        near = any(math.hypot(x - self.PLACE[0], z - self.PLACE[2]) <= (
            self.NEAR) for x, _y, z in places)
        if self.m_motion == self.COWERS:
            if not near:
                self._next(places)
            return
        self.m_left -= 1 / SECOND
        if self.m_begins:
            if self.m_left < 0:
                self.m_begins, self.m_left = False, self._for()
                self._moves(self.m_does[2])
        elif self.m_left < 0:
            self._next(places)
        elif near:
            self._moves(self.COWERS)

    def _next(self, places):
        """He goes on with the same without beginning it again."""
        before = self.m_does if self.m_motion != self.COWERS else None
        self.m_does = self.m_chooser.choice(self.WHAT)
        begins, lasts, _then = self.m_does
        if self.m_does is not before:
            self._moves(begins)
        self.m_begins = lasts is not None
        self.m_left = lasts if self.m_begins else self._for()
        self.m_rotation = self._sight(places)


class c_chiaotzu(c_bystander):
    """0x2A30F0, 0x2A3390: flies around the palace of stage 4, and watches."""
    FILE, FLIES = 'stg/sgmk33/sgmk33', 'msgmk3300'
    CHEERS = FLIES, 'msgmk3301', 'msgmk3302', 'msgmk3303'   # 0x48E820
    CHEERS_FOR, LEAST, MORE, PACE = 4.0, 5.0, 5.0, 0.5
    WAY = (                                                 # 0x48E6D0
        (-381.9, 59.5, 37.0), (-405.9, 59.5, -29.5), (-405.9, 53.0, -94.5),
        (-382.9, 51.0, -154.5), (-338.9, 51.0, -197.5),
        (-277.9, 54.5, -223.5), (-231.4, 57.0, -269.0),
        (-198.4, 57.0, -326.0), (-152.4, 43.5, -375.0),
        (-90.9, 34.0, -412.5), (-20.9, 34.0, -428.5), (48.6, 34.0, -427.5),
        (112.1, 34.0, -411.0), (158.1, 34.0, -381.0), (194.6, 37.5, -331.5),
        (216.1, 43.5, -270.0), (239.6, 50.0, -207.5), (269.1, 56.0, -153.0),
        (311.1, 63.5, -106.5), (357.6, 63.5, -61.0))

    def __init__(self, chooser=random):
        self.m_at, self.m_way = chooser.randrange(len(self.WAY)), 1
        super().__init__(self.WAY[self.m_at], self.FLIES, chooser)
        self.m_wanted = self.m_rotation
        self._stands()

    def _for(self):
        """How long he does something: 5 to 10 seconds."""
        return self.LEAST + self.MORE * self.m_chooser.random()

    def _stands(self):
        self.m_flies, self.m_left = False, self._for()
        self.m_cheer = self.CHEERS_FOR
        self.m_position = self.WAY[self.m_at]

    def _goes(self):
        """On to the next place; sometimes he turns back before an end."""
        if self.m_at <= 0:
            self.m_way = 1
        elif self.m_at >= len(self.WAY) - 1:
            self.m_way = -1
        elif not self.m_chooser.randrange(4):
            self.m_way = self.m_chooser.choice((-1, 1))
        self.m_position = here = self.WAY[self.m_at]
        way = [b - a for a, b in zip(here, self.WAY[self.m_at + self.m_way])]
        self.m_wanted = facing(way[0], way[2])
        length = math.hypot(*way)
        self.m_step = [self.PACE * part / length for part in way]

    def step(self, places):
        super().step(places)
        self.m_left -= 1 / SECOND
        if self.m_flies:
            self.m_position = tuple(map(sum, zip(
                self.m_position, self.m_step)))
            if math.dist(self.m_position, self.WAY[
                    self.m_at + self.m_way]) < 1.0:
                self.m_at += self.m_way
                if self.m_left < 0:
                    self._stands()
                else:
                    self._goes()
        else:
            self.m_wanted = self._sight(places)
            self.m_cheer -= 1 / SECOND
            if self.m_left < 0:
                self.m_flies, self.m_left = True, self._for()
                self._moves(self.FLIES)
                self._goes()
            elif self.m_cheer < 0:
                self.m_cheer = self.CHEERS_FOR
                self._moves(self.m_chooser.choice(self.CHEERS))
        self._turn()

    def _turn(self):
        now, wanted = self.m_rotation, self.m_wanted
        if sum(a * b for a, b in zip(now, wanted)) < 0:     # the short way
            wanted = tuple(-part for part in wanted)
        turned = [(1 - TURNS) * a + TURNS * b for a, b in zip(now, wanted)]
        length = math.sqrt(sum(part * part for part in turned))
        self.m_rotation = tuple(part / length for part in turned)


ON_STAGE = {4: (c_chiaotzu,), 7: (c_satan,)}


def bystanders(stage, chooser=random):
    return [kind(chooser) for kind in ON_STAGE.get(stage, ())]
