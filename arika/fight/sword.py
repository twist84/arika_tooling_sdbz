"""The swords of Trunks and Ultimate Gohan: on the back, or in the hand.

That of Trunks also goes up in the air. They draw a streak behind them in some
cuts. Both only matter for the picture; the blows are those of the motions.
From 0x2E7710, 0x2E6A60, 0x2E6FB0 and 0x38AC90; see
`research/NATIVE_FIGHT_THROWS.md`.
"""
import math

# Which mesh the blade is, and the color of its streak (0x360E20, 0x4A95A0).
SWORDS = {12: ('MeshSwordA', (1.0, 1.0, 1.0)),
          27: ('MeshWeaponB', (1.0, 0.5, 0.5))}
OTHER = 'MeshWeaponA', (0.5, 0.5, 1.0)  # of 27, after his move 58
LONGER = 2.5                            # and so much its streak (0x4A9580)
HEAVIER, SLOWER = -0.3, 0.5             # a walk with it (0x4FA3A0, 0x4FA934)
# The byte at +0x64. A caught one is in the hand until it is asked for again.
CAUGHT, SHEATHED, DRAWN, RISES, WAITS, CALLED, FALLS = 0, 1, 2, 4, 8, 16, 32
GLOWS, FADES = 0x40, 0x80               # the streak, at the same place
SPEED, FRAMES = 4.5, 15                 # 0x4F95A0, 0x4F95A4, 0x4F95A8
HAND, BACK = 'RHand', 'WeaponNull'      # what it hangs on
LEFT = 'LHand'                          # the second one of 27 (0x36106C)
# The streak (0x2EC280): where it begins on the blade, and how long it is.
GRIP, LENGTH = (1.25, 0.0, 1.0), 9.0
TIP = GRIP[0], GRIP[1], GRIP[2] + LENGTH
KEPT, PIECES, PART, ORDER, FULL = 7, 21, 2 / 7, 3, 10
KNOTS = tuple(max(0, index - 3) for index in range(KEPT + 4))
STREAK = 'eff/e12/e12274t02.pix'


def basis(index, order, time):
    """0x30B9E0: how much a point of a B-spline counts."""
    if order == 1:
        return float(KNOTS[index] <= time < KNOTS[index + 1])
    low, high = KNOTS[index:index + 2]
    first, last = KNOTS[index + order - 1:index + order + 1]
    return ((time - low) / (first - low) * basis(index, order - 1, time)
            if first != low else 0.0) + (
        (last - time) / (last - high) * basis(index + 1, order - 1, time)
        if last != high else 0.0)


def _shares():
    """0x30BB70: what each kept place adds to each edge of the streak."""
    out = []
    for edge in range(PIECES):
        row = [basis(index, ORDER, edge * PART) for index in range(KEPT)]
        out.append([share / sum(row) for share in row])
    return out


SHARES = _shares()


class c_streak:
    """0x2EC7A0: a band through the last places of a blade."""

    def __init__(self):
        self.m_places, self.m_strength = None, 0

    def begin(self):
        """0x2ED140: it is there from now on, but not seen yet."""
        if self.m_places is None:
            self.m_places, self.m_strength = [], 0

    def end(self):
        self.m_places = None

    def step(self, blade, way):
        """`blade` is where grip and tip are; `way` is 1, 0 or -1."""
        self.m_strength = max(0, min(FULL, self.m_strength + way))
        if self.m_places is None:
            return
        places = [[float(part) for part in one] for one in blade]
        if not self.m_places:
            self.m_places = [places] * KEPT
        self.m_places = self.m_places[1:] + [places]

    def seen(self):
        return self.m_places is not None and bool(self.m_places) and (
            self.m_strength > 0)

    def edges(self):
        """Grip and tip along the band, from the oldest to the newest."""
        return [[[sum(share * places[side][axis] for share, places in zip(
            shares, self.m_places)) for axis in range(3)]
            for side in range(2)] for shares in SHARES]


class c_sword:
    """`m_place` is where it is while nobody holds it, else None.

    In the air it points up, turned like the fighter.
    """

    def __init__(self, number=12):
        self.m_blade, self.m_color = SWORDS[number]
        self.m_state, self.m_age, self.m_place = SHEATHED, 0, None
        self.m_tip = TIP
        self.m_streak, self.m_way, self.m_other = c_streak(), -1, False
        self.m_both = False                     # one in each hand

    def change(self):
        """0x361240: to his other sword, and back."""
        self.m_other = not self.m_other
        self.m_blade, self.m_color = OTHER if self.m_other else SWORDS[27]
        self.m_tip = *TIP[:2], TIP[2] + LONGER * self.m_other

    def in_hand(self):
        return self.m_state in (DRAWN, CAUGHT)

    def ask(self, what, hand, reached=True):
        """0x2E7710: once the motion is that far, unless it is so already."""
        if not reached or self.m_state & what:
            return
        if what in (GLOWS, FADES):
            self.m_way = 1 if what == GLOWS else -1
            return
        self.m_age = 0
        if what == CALLED:
            self.m_state |= CALLED
            return
        self.m_state, self.m_both = what, False
        self.m_way = -1 if what in (SHEATHED, DRAWN) else 0
        if what == SHEATHED:
            self.m_streak.end()
        else:
            self.m_streak.begin()
        if what in (SHEATHED, DRAWN):
            self.m_place = None
        elif what == RISES or self.m_place is None:
            self.m_place = [float(part) for part in hand]

    def step(self, hand):
        """One frame; `hand` is where the right hand is."""
        if self.m_place is None:
            return
        before = list(self.m_place)
        if self.m_state & RISES:
            self.m_place[1] += SPEED
        elif self.m_state & (FALLS | CALLED):
            self.m_place[0], self.m_place[2] = float(hand[0]), float(hand[2])
            if self.m_state & FALLS:
                self.m_place[1] -= SPEED
        else:
            return
        self.m_age += 1
        if self.m_age <= FRAMES:
            return
        self.m_age = 0
        if self.m_state & RISES:
            self.m_state, self.m_way = WAITS, 0
        elif self.m_state & FALLS:
            self.m_state, self.m_place, self.m_way = CAUGHT, None, 0
        else:                           # from where it was drawn last
            self.m_state, self.m_place, self.m_way = FALLS, before, 0

    def trail(self, blade, angle, size):
        """After each frame: `blade` is where grip and tip are in the hand."""
        if self.m_place is not None:            # it points up, 0x2E6FB0
            x, y, z = self.m_place
            aside = GRIP[0] * size
            grip = [x + aside * math.cos(angle), y + GRIP[2] * size,
                    z - aside * math.sin(angle)]
            blade = grip, [grip[0], y + TIP[2] * size, grip[2]]
        self.m_streak.step(blade, self.m_way)
