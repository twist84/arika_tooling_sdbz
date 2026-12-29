"""The sword of Trunks: on his back, in his hand, or up in the air.

It only matters for the picture; the blows are those of the motions. From
0x2E7710, 0x2E6A60 and 0x2E6FB0; see `research/NATIVE_FIGHT_THROWS.md`.
"""
SWORDSMAN = 12
# The byte at +0x64. A caught one is in the hand until it is asked for again.
CAUGHT, SHEATHED, DRAWN, RISES, WAITS, CALLED, FALLS = 0, 1, 2, 4, 8, 16, 32
SPEED, FRAMES = 4.5, 15                 # 0x4F95A0, 0x4F95A4, 0x4F95A8
HAND, BACK = 'RHand', 'WeaponNull'      # what it hangs on
BLADE = 'MeshSwordA'


class c_sword:
    """`m_place` is where it is while nobody holds it, else None.

    In the air it points up, turned like the fighter.
    """

    def __init__(self):
        self.m_state, self.m_age, self.m_place = SHEATHED, 0, None

    def in_hand(self):
        return self.m_state in (DRAWN, CAUGHT)

    def ask(self, what, hand, reached=True):
        """0x2E7710: once the motion is that far, unless it is so already."""
        if not reached or self.m_state & what:
            return
        self.m_age = 0
        if what == CALLED:
            self.m_state |= CALLED
            return
        self.m_state = what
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
            self.m_state = WAITS
        elif self.m_state & FALLS:
            self.m_state, self.m_place = CAUGHT, None
        else:                           # from where it was drawn last
            self.m_state, self.m_place = FALLS, before
