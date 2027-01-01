"""Those who live on a stage and watch the match.

They have models of their own, `stg/sgmk..`, next to those of the stages. Some
wait until a thing of the stage breaks. See `research/NATIVE_BYSTANDERS.md`.
"""
import math
import random

import numpy as np

from arika.formats.models import local_matrix

SECOND = 60.0                           # frames
TURNS = 0.1                             # of the rest of a turn, in a frame
FADES, PULL = 0.05, 0.25                # in a frame
STILL = 0.0, 0.0, 0.0, 1.0


def facing(x, z):
    """The rotation of somebody who looks that way."""
    half = math.atan2(x, z) / 2
    return 0.0, math.sin(half), 0.0, math.cos(half)


class c_bystander:
    """Where one is, which motion it makes, and for how long already."""
    FILE, AREA = None, 0                # of the stage, when it has two
    SUFFIX, SIZE = '', 1.0               # another model with the same motions
    LASTS = 2.0, 2.0                    # seconds, and how many more at most

    def __init__(self, place, motion, chooser):
        self.m_chooser = chooser
        self.m_position, self.m_rotation = place, STILL
        self.m_motion, self.m_seconds = motion, 0.0
        self.m_shown, self.m_within = 1.0, None     # what carries it

    def _how_long(self):
        """How long it goes on with something."""
        least, more = self.LASTS
        return least + more * self.m_chooser.random()

    def broke(self, name):
        """A thing of the stage broke: the name of its whole half."""

    def _near(self, places, far):
        x, _y, z = self.m_position
        return any(math.hypot(one[0] - x, one[2] - z) <= far
                   for one in places)

    def _turn(self, wanted):
        """A tenth of what is left of the way to another rotation."""
        now = self.m_rotation
        if sum(a * b for a, b in zip(now, wanted)) < 0:     # the short way
            wanted = tuple(-part for part in wanted)
        turned = [(1 - TURNS) * a + TURNS * b for a, b in zip(now, wanted)]
        length = math.sqrt(sum(part * part for part in turned))
        self.m_rotation = tuple(part / length for part in turned)

    def _play(self, motion):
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
    COWERS, RUNS, PACE = 'msgmk3104', 'msgmk3107', 0.5
    PLANE = '_1scims21B'
    HAVENS = (-300.0, 12.0, -200.0), (-500.0, 12.0, -105.0)
    # What he does out of 16 times: how it begins and for how long, and how
    # it goes on (0x48DEC0).
    LAUGHS = 'msgmk3101a', 0.43, 'msgmk3101l'
    BOASTS = 'msgmk3102a', 0.566, 'msgmk3102l'
    OTHER = 'msgmk3103', None, None
    CHOICES = (LAUGHS,) * 12 + (BOASTS,) * 2 + (OTHER,) * 2

    def __init__(self, chooser=random):
        super().__init__(self.PLACE, self.LAUGHS[2], chooser)
        self.m_does, self.m_begins, self.m_left = self.LAUGHS, False, 0.0
        self.m_flees, self.m_safe = [], False

    def broke(self, name):
        """0x25B030: once the plane beside him breaks, he runs away."""
        if name == self.PLANE and not self.m_flees and not self.m_safe:
            self.m_flees = [*self.HAVENS]
            self._play(self.RUNS)

    def _runs(self):
        x, y, z = self.m_position
        goal = self.m_flees[0]
        far = math.hypot(goal[0] - x, goal[2] - z)
        if far > 1.5:
            self.m_rotation = facing(goal[0] - x, goal[2] - z)
            self.m_position = (x + self.PACE * (goal[0] - x) / far, y,
                               z + self.PACE * (goal[2] - z) / far)
            return
        self.m_flees.pop(0)
        if not self.m_flees:                        # and laughs on there
            self.m_position, self.m_safe = goal, True
            self.m_rotation = facing(-goal[0], -goal[2])
            self.m_does, self.m_begins = self.LAUGHS, True
            self.m_left = self.LAUGHS[1]
            self._play(self.LAUGHS[0])

    def step(self, places):
        super().step(places)
        if self.m_flees:
            self._runs()
            return
        near = self._near(places, self.NEAR)
        if self.m_motion == self.COWERS:
            if not near:
                self._next(places)
            return
        self.m_left -= 1 / SECOND
        if self.m_begins:
            if self.m_left < 0:
                self.m_begins, self.m_left = False, self._how_long()
                self._play(self.m_does[2])
        elif self.m_left < 0:
            self._next(places)
        elif near:
            self._play(self.COWERS)

    def _next(self, places):
        """He goes on with the same without beginning it again."""
        before = self.m_does if self.m_motion != self.COWERS else None
        self.m_does = self.m_chooser.choice(self.CHOICES)
        begins, lasts, _then = self.m_does
        if self.m_does is not before:
            self._play(begins)
        self.m_begins = lasts is not None
        self.m_left = lasts if self.m_begins else self._how_long()
        if not self.m_safe:
            self.m_rotation = self._sight(places)


class c_chiaotzu(c_bystander):
    """0x2A30F0, 0x2A3390: flies around the palace of stage 4, and watches."""
    FILE, FLIES = 'stg/sgmk33/sgmk33', 'msgmk3300'
    CHEERS = FLIES, 'msgmk3301', 'msgmk3302', 'msgmk3303'   # 0x48E820
    CHEERS_FOR, LASTS, PACE = 4.0, (5.0, 5.0), 0.5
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

    def _stands(self):
        self.m_flies, self.m_left = False, self._how_long()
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
                self.m_flies, self.m_left = True, self._how_long()
                self._play(self.FLIES)
                self._goes()
            elif self.m_cheer < 0:
                self.m_cheer = self.CHEERS_FOR
                self._play(self.m_chooser.choice(self.CHEERS))
        self._turn(self.m_wanted)


class c_announcer(c_bystander):
    """0x266DA0, 0x267000: the announcer of the tournament, stage 6.

    He walks up and down a little, and steps aside from who comes near.
    """
    FILE, PLACE, NEAR = 'stg/sgmk20/sgmk20', (0.0, 24.0, -115.0), 50.0
    STANDS, STARTLED, WALKS = 'msgmk2000', 'msgmk2001', 'msgmk2002'
    ASIDE = 'msgmk2004', 'msgmk2003'            # to the left, to the right
    STROLLS = 16                                # once in so many times
    FAR, AWAY, BACK = 13.0, 17.0, 0.7

    def __init__(self, chooser=random):
        super().__init__(self.PLACE, self.STANDS, chooser)
        self.m_state, self.m_left, self.m_way = 'choose', 0.0, 1.0

    def _walks(self):
        self.m_way = -self.m_way
        self._heads()
        if self.m_motion != self.WALKS:
            self._play(self.WALKS)

    def _heads(self):
        self.m_rotation = facing(self.m_way, 0.0)

    def _stands(self):
        x, y, z = self.PLACE
        self.m_position, self.m_rotation = (x, y, z), STILL
        self.m_state, self.m_left = 'stands', self._how_long()
        if self.m_motion != self.STANDS:
            self._play(self.STANDS)

    def step(self, places):
        super().step(places)
        x, home = self.m_position[0], self.PLACE[0]
        near = any(math.hypot(one[0] - home, one[2] - self.PLACE[2]) <= (
            self.NEAR) for one in places)
        if self.m_state in ('strolls', 'flees', 'returns'):
            x += self.m_way
            self.m_position = x, *self.PLACE[1:]
        self.m_left -= 1 / SECOND
        far = abs(x - home)
        if self.m_state == 'choose':
            if self.m_chooser.randrange(self.STROLLS):
                self._stands()
            else:
                self.m_state, self.m_left = 'strolls', self._how_long()
                self._walks()
        elif self.m_state == 'stands':
            if self.m_left < 0:
                self.m_state = 'choose'
            elif near:
                self.m_state, self.m_left = 'startled', 0.5
                self._play(self.STARTLED)
        elif self.m_state == 'strolls':
            if far >= self.FAR:
                self.m_way = math.copysign(1.0, home - x)
                self._heads()
            if self.m_left < 0 and far < self.BACK:
                self.m_state = 'choose'
                self.m_position, self.m_rotation = self.PLACE, STILL
        elif self.m_state == 'startled':
            if self.m_left < 0:
                self.m_state = 'flees'
                self._walks()
        elif self.m_state == 'flees':
            if far >= self.AWAY:
                self.m_state, self.m_left = 'aside', 1.0
                self.m_rotation = STILL
                self._play(self.ASIDE[x > home])
        elif self.m_state == 'aside':
            if near:
                self.m_left += 1 / SECOND           # he waits
            elif self.m_left < 0:
                self.m_state = 'returns'
                self._walks()
        elif far < self.BACK:                       # he is back
            self._stands()


class c_namekian(c_bystander):
    """0x297C80, 0x297F50: a Namekian of stage 5, who walks between four
    places, and is startled by who comes near.
    """
    FILE, NEAR, PACE = 'stg/sgmk30/sgmk30', 50.0, 0.5
    WAY = (                                                 # 0x48DE50
        (-205.0, 60.82, -228.0), (-30.0, 60.82, -228.0),
        (-30.0, 60.82, -143.0), (-205.0, 60.82, -143.0))
    STANDS, LOOKS_ON, WALKS, STARTLED = (
        'msgmk3000l', 'msgmk3001l', 'msgmk3002l', 'msgmk3003')
    CHOICES = (STANDS,) * 10 + (LOOKS_ON,) * 5 + (WALKS,)      # 0x48DEA0

    def __init__(self, chooser=random):
        super().__init__(self.WAY[0], self.STANDS, chooser)
        self.m_at, self.m_way, self.m_left = 0, 1, 0.0
        self.m_wanted = self.m_rotation

    def _does(self, motion, seconds=None):
        if motion != self.m_motion:
            self._play(motion)
        self.m_left = self._how_long() if seconds is None else seconds
        if motion == self.WALKS:
            self._goes()

    def _goes(self):
        if self.m_at <= 0:
            self.m_way = 1
        elif self.m_at >= len(self.WAY) - 1:
            self.m_way = -1
        elif not self.m_chooser.randrange(4):
            self.m_way = self.m_chooser.choice((-1, 1))
        here, there = self.WAY[self.m_at], self.WAY[self.m_at + self.m_way]
        way = there[0] - here[0], there[2] - here[2]
        self.m_position, self.m_wanted = here, facing(*way)
        length = math.hypot(*way)
        self.m_step = [self.PACE * part / length for part in way]

    def step(self, places):
        super().step(places)
        self.m_left -= 1 / SECOND
        if self.m_motion == self.WALKS:
            x, y, z = self.m_position
            self.m_position = x + self.m_step[0], y, z + self.m_step[1]
            goal = self.WAY[self.m_at + self.m_way]
            if math.dist(self.m_position, goal) < 1.0:
                self.m_at += self.m_way
                if self.m_left < 0:
                    self.m_position = goal
                    self._does(self.m_chooser.choice(self.CHOICES))
                else:
                    self._goes()
        elif self.m_motion == self.STARTLED:
            if self.m_left < 0:
                self._does(self.WALKS)
        else:
            self.m_wanted = self._sight(places)
            if self.m_left < 0:
                self._does(self.m_chooser.choice(self.CHOICES))
            elif self._near(places, self.NEAR):
                self._does(self.STARTLED, 1.33)
        self._turn(self.m_wanted)


class c_popo(c_bystander):
    """0x27BC90, 0x27BED0: Mr. Popo flies around the lookout on a carpet."""
    FILE, FAR, HIGH, PACE = 'stg/sgmk13/sgmk13', 400.0, 14.0, -0.001

    def __init__(self, chooser=random):
        super().__init__((self.FAR, self.HIGH, 0.0), 'msgmk1300', chooser)
        self.m_angle = 0.0

    def step(self, places):
        super().step(places)
        self.m_angle += self.PACE
        sine, cosine = math.sin(self.m_angle), math.cos(self.m_angle)
        self.m_position = self.FAR * cosine, self.HIGH, -self.FAR * sine
        self.m_rotation = facing(sine, cosine)


class c_upa(c_bystander):
    """0x27A690, 0x27A990: Upa runs in a circle below the lookout of
    stage 3, and watches from there.
    """
    FILE, AREA, SIZE = 'stg/sgmk10/sgmk10', 1, 0.33
    MIDDLE, FAR, NEAR = (-55.0, 4.62, -310.0), 25.0, 40.0
    LASTS, LOOKS_FOR, PACE = (5.0, 5.0), 1.65, 0.02
    STANDS, RUNS = 'msgmk1000', 'msgmk1001'
    SIDES = 'msgmk1003', 'msgmk1004'                        # 0x48A470

    def __init__(self, chooser=random):
        super().__init__(self.MIDDLE, self.STANDS, chooser)
        self.m_angle, self.m_pace, self.m_rises = 0.0, self.PACE, 0.0
        self.m_state, self.m_high = 'watches', 0.0
        self.m_left, self.m_look = self._how_long(), self.LOOKS_FOR
        self._stays()

    def _stays(self):
        x, y, z = self.MIDDLE
        self.m_position = (x + self.FAR * math.sin(self.m_angle),
                           y + self.m_high,
                           z + self.FAR * math.cos(self.m_angle))

    def _runs(self, pace, seconds):
        self.m_state, self.m_pace, self.m_left = 'runs', pace, seconds
        self._play(self.RUNS)

    def _watches(self, places):
        self.m_rotation = self._sight(places)
        self.m_left -= 1 / SECOND
        self.m_look -= 1 / SECOND
        if self._near(places, self.NEAR):
            self.m_state, self.m_rises = 'jumps', 2.0
            self._play(self.STANDS)
        elif self.m_left < 0:
            self._runs(self.PACE, self._how_long())
        elif self.m_look < 0:
            self.m_look = self.LOOKS_FOR
            x, _y, z = ((a + b) / 2 for a, b in zip(*places))
            x, z = x - self.MIDDLE[0], z - self.MIDDLE[2]
            here, there = math.sin(self.m_angle), math.cos(self.m_angle)
            self._play(self.STANDS if x * here + z * there < 0 else (
                self.SIDES[x * there - z * here <= 0]))

    def step(self, places):
        super().step(places)
        if self.m_state == 'watches':
            self._watches(places)
        elif self.m_state == 'jumps':
            self.m_rises -= PULL
            self.m_high += self.m_rises
            if self.m_high < 0:
                self.m_high = 0.0
                self._runs(-self.PACE, 1.5)
        else:
            self.m_angle += self.m_pace
            way = math.copysign(1.0, self.m_pace)
            self.m_rotation = facing(way * math.cos(self.m_angle),
                                     -way * math.sin(self.m_angle))
            self.m_left -= 1 / SECOND
            if self.m_left < 0:
                self.m_state, self.m_look = 'watches', 0.0
                self.m_left = self._how_long()
        self._stays()


class c_bubbles(c_bystander):
    """0x2AB230, 0x2AB4D0: the monkey on the small planet of stage 12.

    He hops as soon as the fighters are in the air, and runs around the
    planet from who comes near.
    """
    FILE, DEEP, TOP = 'stg/sgmk41/sgmk41', 150.0, 150.0     # of the planet
    HOPS, LEAVES, RUNS = 'msgmk4100', 'msgmk4101', 'msgmk4102'
    BEAT, WAITS, LIFTS = 1.07, 0.23, 7.0
    AWAY, CLOSE = 1000.0, 512.0                 # squares of how far
    SLOW, FAST = math.radians(0.1), math.radians(0.3)

    def __init__(self, chooser=random):
        super().__init__((0.0, self.TOP, 0.0), self.HOPS, chooser)
        self.m_state, self.m_time, self.m_left = 'sits', 0.0, 0.0
        self.m_angle, self.m_way, self.m_wary = 0.0, 1, False
        self.m_carried = np.eye(4)
        self.carry(np.eye(4))

    def carry(self, ball):
        """`ball` is how far the planet is from where the file puts it."""
        self.m_carried = ball
        sine, cosine = math.sin(self.m_angle), math.cos(self.m_angle)
        turn = np.eye(4)
        turn[:2, :2] = (cosine, -sine), (sine, cosine)
        middle = np.array(local_matrix(dict(
            translation=(0.0, -self.DEEP, 0.0), rotation=STILL,
            scale=(1, 1, 1))), float)
        self.m_within = ball @ middle @ turn @ np.linalg.inv(middle)

    def place(self):
        """Where he is in the world."""
        return (self.m_within @ (*self.m_position, 1.0))[:3]

    def step(self, places):
        super().step(places)
        here = self.place()
        near = min(float(np.sum((np.array(one) - here) ** 2))
                   for one in places)
        self.m_left -= 1 / SECOND
        if self.m_state == 'sits':
            high = sum(one[1] for one in places) / 2
            if abs(high - self.TOP) > 0.1:
                self.m_state, self.m_time = 'hops', 0.0
                self.m_wary = False
                self._play(self.HOPS)
        elif self.m_state == 'hops':
            self._hops(near, places, here)
        else:
            self.m_angle += self.m_way * (
                self.SLOW if self.m_state == 'leaves' else self.FAST)
            if self.m_state == 'leaves' and near < self.CLOSE:
                self.m_state, self.m_left = 'runs', 1.0
                self._play(self.RUNS)
            elif near > self.AWAY and self.m_left < 0:
                self.m_state = 'sits'
        self.carry(self.m_carried)

    def _hops(self, near, places, here):
        self.m_time += 1 / SECOND
        if self.m_time > self.BEAT:
            self.m_time = 0.0
        late = (self.m_time - self.WAITS) / (self.BEAT - self.WAITS)
        self.m_position = 0.0, self.TOP + self.LIFTS * math.sin(
            math.pi * max(0.0, late)), 0.0
        # He sees the fighters from where the planet has turned him to.
        x, _y, z = self.m_within[:3, :3].T @ [
            (a + b) / 2 - c for a, b, c in zip(*places, here)]
        self.m_rotation = facing(x, z)
        self.m_wary = self.m_wary or near < self.AWAY
        if self.m_wary and self.m_time < self.WAITS:
            self.m_state, self.m_left = 'leaves', 1.0
            self.m_position = 0.0, self.TOP, 0.0
            self.m_way = self.m_chooser.choice((-1, 1))
            self.m_rotation = facing(-self.m_way, 0.0)
            self._play(self.LEAVES)


class c_suppaman(c_bystander):
    """0x28FDB0, 0x290150: Suppaman, who comes out when the
    telephone box of stage 2 breaks, and flies away on his skateboard.
    """
    FILE, PLACE = 'stg/sgmk27/sgmk27', (-167.3, 49.7, -124.5)
    BOX = '_1telboxB'
    POSES, STARTS, FLIES = 'msgmk2700', 'msgmk2701a', 'msgmk2701l'

    def __init__(self, chooser=random, suffix=''):
        super().__init__(self.PLACE, self.POSES, chooser)
        self.SUFFIX, self.m_shown, self.m_state = suffix, 0.0, 'away'
        self.m_left = self.m_rises = 0.0

    def broke(self, name):
        if name == self.BOX:                        # 0x290780
            self.m_state, self.m_rises, self.m_shown = 'jumps', 2.0, 1.0
            self.m_position = self.PLACE
            self._play(self.POSES)

    def _ahead(self, pace):
        x, y, z = self.m_position
        self.m_position = x, y, z + pace

    def step(self, places):
        super().step(places)
        self.m_left -= 1 / SECOND
        if self.m_state == 'jumps':
            x, y, z = self.m_position
            self.m_rises -= PULL
            y += self.m_rises
            if y < self.PLACE[1]:
                self.m_state, self.m_left, y = 'poses', 1.0, self.PLACE[1]
            self.m_position = x, y, z
        elif self.m_state == 'poses':
            if self.m_left < 0:
                self.m_state, self.m_left = 'starts', 0.75
                self._play(self.STARTS)
        elif self.m_state == 'starts':
            self._ahead(0.5)
            if self.m_left < 0:
                self.m_state, self.m_left = 'flies', 3.2
                self._play(self.FLIES)
        elif self.m_state == 'flies':
            self._ahead(0.75)
            if self.m_left < 2:
                self.m_shown = max(0.0, self.m_shown - FADES)
            if self.m_left < 0:
                self.m_state = 'away'


class c_oolong(c_bystander):
    """0x2A5AE0, 0x2A5D40: Oolong drives the taxi of stage 2. When a car
    there breaks for the first time, he gets up and runs away.
    """
    FILE, PLACE, PACE = 'stg/sgmk35/sgmk35', (321.512, 50.0, -330.929), 0.5
    CARS = '_1fiatto', '_1taxi', '_1wagon', '_1AFskycar', '_1wg'
    DOES = (('msgmk3502', 0.75, 0.0), ('msgmk3503', 1.0, 1.0),
            ('msgmk3504', 1.0, 1.0), ('msgmk3505', 0.65, 0.0),
            ('msgmk3507', 6.0, 0.0))

    def __init__(self, chooser=random, suffix=''):
        super().__init__(self.PLACE, 'msgmk3500', chooser)
        self.SUFFIX, self.m_shown, self.m_part = suffix, 0.0, None
        self.m_done, self.m_left, self.m_step = False, 0.0, (0.0, 0.0)

    def broke(self, name):
        if name.startswith(self.CARS) and not self.m_done:  # 0x2A64A0
            self.m_done, self.m_part, self.m_shown = True, -1, 1.0
            self._next()

    def _next(self):
        self.m_part += 1
        motion, least, more = self.DOES[self.m_part]
        self.m_left = least + more * self.m_chooser.random()
        self._play(motion)

    def step(self, places):
        super().step(places)
        if self.m_part is None:
            return
        self.m_left -= 1 / SECOND
        if self.m_part < len(self.DOES) - 1:
            if self.m_left < 0:
                self._next()
                if self.m_part == len(self.DOES) - 1:
                    self._runs(places)
            return
        x, y, z = self.m_position
        self.m_position = x + self.m_step[0], y, z + self.m_step[1]
        if self.m_left < 4:
            self.m_shown = max(0.0, self.m_shown - FADES)
        if self.m_left < 0:
            self.m_part = None

    def _runs(self, places):
        """Away from the fighters."""
        x, _y, z = ((a + b) / 2 for a, b in zip(*places))
        way = self.PLACE[0] - x, self.PLACE[2] - z
        self.m_rotation, length = facing(*way), math.hypot(*way) or 1.0
        self.m_step = [self.PACE * part / length for part in way]


ON_STAGE = {2: (c_suppaman, c_oolong), 3: (c_popo, c_upa),
            4: (c_chiaotzu,), 5: (c_namekian,), 6: (c_announcer,),
            7: (c_satan,), 12: (c_bubbles,)}
EVENING, LIKE, SUFFIX = 9, 2, 'b'       # the same with other models


def bystanders(stage, chooser=random):
    if stage == EVENING:
        return [kind(chooser, SUFFIX) for kind in ON_STAGE[LIKE]]
    return [kind(chooser) for kind in ON_STAGE.get(stage, ())]
