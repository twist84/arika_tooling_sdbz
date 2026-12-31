"""Who stands behind the grid of the character select, in 3D (app 10).

`c_stands` follows 0x3ECF70 and what it calls: a fighter comes once a cursor
has stayed on it for a while, one after the other, and goes when another one
is about to come. `arika_stands_view.py` draws them.
"""
WAITS = 30                              # frames on one fighter, 0x3ECF70
RESTS, GOES, LOADS, SETS_UP, STANDS = 0, 1, 5, 6, 7


class c_stand:
    """The place of one player."""

    def __init__(self):
        self.m_number = self.m_color = -1       # who is wanted here
        self.m_state, self.m_waits = RESTS, 0
        self.m_hidden = False
        self.m_who = None               # the number and costume that is there


class c_stands:
    def __init__(self):
        self.m_places, self.m_turn = [c_stand(), c_stand()], 0
        # Are the files of this number and costume read? Asked every frame.
        self.m_ready = lambda _number, _color: True

    def show(self, player, shown=True):
        """0x3ED440"""
        self.m_places[player].m_hidden = not shown

    def hide(self):
        """0x3ED3F0"""
        for player in range(2):
            self.show(player, False)

    def hurry(self, player):
        """0x3EF0D0: who is chosen need not wait."""
        self.m_places[player].m_waits = WAITS

    def number(self, player):
        """0x3EF080: who is there, seen or not."""
        who = self.m_places[player].m_who
        return who[0] if who else 0

    def step(self, wanted):
        """`wanted` has a number, or 0, and a costume for each player."""
        for place, (number, color) in zip(self.m_places, wanted):
            if place.m_state == SETS_UP or number <= 0 or (
                    (number, color) == (place.m_number, place.m_color)):
                continue
            place.m_waits += 1
            if place.m_waits > WAITS:
                place.m_number, place.m_color = number, color
                place.m_state, place.m_waits = GOES, 0
        if self.m_places[self.m_turn].m_state == RESTS:
            self.m_turn = 1 - self.m_turn
        for _time in range(2):
            self._load(self.m_places[self.m_turn])

    def _load(self, place):
        """0x3ED1B0"""
        if place.m_state == GOES:
            place.m_who, place.m_hidden = None, False
        elif place.m_state == LOADS:
            if not self.m_ready(place.m_number, place.m_color):
                return
            place.m_who = place.m_number, place.m_color
        if place.m_state != RESTS:
            place.m_state = (place.m_state + 1) % (STANDS + 1)
