"""Training: a fight without an end, and who one trains with.

App 15 of the EU beta (0x406F20 and on) runs the same match without rounds, a
clock or a knockout. Health comes back when nobody was hurt for a while. The
opponent does what the pages of the pause menu tell (0x407D60 and others), or
is played by somebody.
"""
from arika.fight.computer import (
    GUARDED, GUARDS, HELD, HIT, UP_AGAIN, c_computer, can_guard)
from arika.stage.crates import crates
from arika.fight.native_computer_data import ESCAPES, RISES
from arika.screens.native_options_data import WHITE
from arika.screens.native_options_menu import CENTRE, sprite
from arika.fight.rounds import FIGHT, c_rounds

LIGHT, HEAVY = 0x100, 0x40
COMPUTER, PLAYER = 0, 1                         # who is the opponent
# What it does after something: the rows of its page.
ROWS = (AFTER_HIT, GUARDING, AFTER_GUARD, ESCAPING, AFTER_ESCAPE, RISING,
        AFTER_RISING) = ('after hit', 'guarding', 'after guard', 'escaping',
                         'after escape', 'rising', 'after rising')
NOTHING, LIGHTLY, HARD, SUPER, ULTIMATE = range(5)
AUTO, NEVER, ALWAYS = range(3)
RANDOM = 5
ESCAPE_WAYS = None, 79, 80, 82, 81              # 0x4C1910
RISE_WAYS = UP_AGAIN, 39, 40, 42, 41            # 0x4C11E0
# The special moves of both kinds, by fighter (0x4B39F0, 0x4B3A30).
SUPERS = {1: 4, 2: 7, 3: 17, 4: 33, 5: 20, 9: 67, 10: 21, 11: 13, 12: 37,
          22: 39, 23: 46, 24: 49, 25: 43, 26: 51, 27: 57, 28: 84, 29: 91,
          30: 56}
ULTIMATES = {1: 104, 2: 103, 3: 106, 4: 111, 5: 107, 9: 105, 10: 109, 11: 105,
             12: 112, 22: 114, 23: 116, 24: 115, 25: 115, 26: 119, 27: 107,
             28: 118, 29: 103, 30: 120}
# What a gauge does, and what is written over the picture.
DEFAULT, ENDLESS, EMPTY = range(3)
ALL, ATTACKS, HISTORY, OFF = range(4)
MOST_SUPER, HEALTH = 240, 250
STAGE = 10                              # always (0x3F5F94)
ROOM = 'spread', 'shape', 'strength'    # what stands there
QUIET, COMES_BACK = 20, 3               # 0x1D0304, 0x407C80
FLASHES = 30
MOST_ROWS = 20
# The arrow of a direction, and the four buttons by those that are held: parts
# of a picture, some of them mirrored (0x4B3930, 0x4B3970).
ARROWS = {1: (24, 88, 47, 111), 2: (24, 111, 47, 88), 4: (72, 88, 95, 111),
          8: (95, 88, 72, 111), 5: (48, 88, 71, 111), 6: (48, 111, 71, 88),
          9: (71, 88, 48, 111), 10: (71, 112, 48, 88)}
PRESSED = (
    (23, 64, 0, 87), (23, 64, 0, 87), (0, 87, 23, 64), (95, 64, 72, 87),
    (0, 64, 23, 87), (24, 64, 47, 87), (48, 64, 71, 87), (96, 64, 119, 87),
    (23, 87, 0, 64), (71, 64, 48, 87), (24, 87, 47, 64), (119, 87, 96, 64),
    (72, 64, 95, 87), (119, 64, 96, 87), (96, 87, 119, 64), (0, 88, 23, 111))
RECORD = 1.0, 0.0, 0.0, 1.0             # 0x439FD0
BEHIND = 24 / 255, 24 / 255, 48 / 255, 160 / 255
STATES_AT_REST = 0, 32, 39, 55
GUARD_OUT = 55
UPSET = 76, 77, 78, 60, GUARDED, 37, HELD, HIT


class c_training(dict):
    """The choices of the pause menu; they stay from fight to fight."""

    def __init__(self):
        super().__init__(opponent=COMPUTER, display=ALL, super=DEFAULT,
                         ki=DEFAULT, **{row: NOTHING for row in (
                             *ROWS, *ROOM)})

    def crates(self):
        return crates(*(self[one] for one in ROOM))

    def partner(self):
        """Is the opponent played by nobody?"""
        return self['opponent'] == COMPUTER


class c_no_words:
    """Nothing is written over the picture."""

    m_what, m_value, m_age = None, 0, 0

    def step(self):
        pass

    def done(self):
        return True

    def sprites(self):
        return []


class c_partner(c_computer):
    """Who stands there and answers as it was told."""

    def __init__(self, fighter, training, chance=None):
        super().__init__(fighter, chance=chance)
        self.m_training = training
        self.m_now, self.m_last = fighter.m_state, None     # its states

    @property
    def m_skill(self):
        """None: it hurts, and is hurt, like a player (0x30DD40)."""

    def _does(self, row):
        return self.m_training[row]

    def rest(self):
        super().rest()
        state = self.m_fighter.m_state
        if state != self.m_now:
            self.m_last, self.m_now = self.m_now, state

    def step(self, seconds=None, shots=()):
        """0x1CA080, 0x407D60"""
        self.m_order, fighter = None, self.m_fighter
        state = fighter.m_state
        if state in (GUARDED, HELD, HIT) or fighter.m_held or (
                state not in STATES_AT_REST):
            return 0
        last = self.m_last
        if last == HIT:
            what = self._does(AFTER_HIT)
        elif last == GUARDED:
            what, self.m_last = self._does(AFTER_GUARD), GUARD_OUT
        elif last in (79, 80, 81, 82):
            what = self._does(AFTER_ESCAPE)
        elif last is not None and 37 <= last <= 42:
            what = self._does(AFTER_RISING)
        else:
            return 0
        number = fighter.m_moves.m_number
        if what in (LIGHTLY, HARD):
            return 0 if state == 39 else LIGHT if what == LIGHTLY else HEAVY
        if what in (SUPER, ULTIMATE):
            kinds = SUPERS if what == SUPER else ULTIMATES
            self.m_order = kinds[number], 0, LIGHT
        return 0

    def guards(self):
        """0x1CA310"""
        does = self._does(GUARDING)
        return can_guard(self.m_fighter) and bool(self._allows(GUARDS)) and (
            does == ALWAYS or does == AUTO and self.m_careful > 0)

    def escapes(self):
        """0x1F4878"""
        does = self._does(ESCAPING)
        return ESCAPES[self.m_chance() >> 5 & 3] if does == RANDOM else (
            ESCAPE_WAYS[does])

    def rises(self):
        """0x1DD270"""
        does = self._does(RISING)
        if does != RANDOM:
            return RISE_WAYS[does]
        place = (self.m_chance() >> 5) % 5
        return UP_AGAIN if place == 4 else RISES[place]


class c_counts:
    """How much the hits of the player take: the last one, and the most."""

    def __init__(self):
        self.m_one = self.m_most = self.m_all = self.m_most_all = 0
        self.m_flash = self.m_flash_all = 0

    def hit(self, damage):
        """0x407D00"""
        self.m_one = damage
        if damage > self.m_most:
            self.m_most, self.m_flash = damage, FLASHES

    def string(self, damage):
        """0x407D30: several in a row, once they are over."""
        self.m_all = damage
        if damage > self.m_most_all:
            self.m_most_all, self.m_flash_all = damage, FLASHES

    def step(self):
        self.m_flash = max(0, self.m_flash - 1)
        self.m_flash_all = max(0, self.m_flash_all - 1)

    def letters(self):
        """0x4072A0: both lines; a new record blinks."""
        return [sprite('window', 120.0, 84.0, 60, (0, 112, 48, 118), BEHIND,
                       (5.8, 8.0))] + [
                ('text', 160.0, y, 0.8, text, RECORD if flash & 1 else WHITE)
                for y, text, flash in (
                    (90.0, 'ATK        %3d(%3d)' % (
                        self.m_one, self.m_most), self.m_flash),
                    (110.0, 'Total ATK  %3d(%3d)' % (
                        self.m_all, self.m_most_all), self.m_flash_all))]


class c_history:
    """The last buttons of the player, along the bottom (0x407450)."""

    def __init__(self):
        self.m_rows, self.m_held = [], None

    def step(self, held):
        """Another row each time that the player holds something else."""
        if self.m_held is not None and held != self.m_held:
            self.m_rows = [*self.m_rows, held][-MOST_ROWS:]
        self.m_held = held

    def letters(self):
        out = []
        for place, held in enumerate(self.m_rows):
            x = 27.0 + 24 * place
            arrow, buttons = ARROWS.get(held & 15), held >> 6 & 15
            if arrow is not None:
                out.append(sprite('window', x, 388.0, 70, arrow,
                                  anchor=CENTRE))
            if buttons:
                out.append(sprite('window', x, 413.0, 70, PRESSED[buttons],
                                  anchor=CENTRE))
        return out


class c_training_rounds(c_rounds):
    """One round that goes on until somebody leaves (0x3E8DBC, 0x3E8F8C)."""

    KIND = 'endless'

    def __init__(self, training):
        super().__init__(None, 0)
        self.m_training, self.m_counts = training, c_counts()
        self.m_history = c_history()
        self.m_quiet = self.m_string = 0

    def begin(self, fighters):
        super().begin(fighters)
        self.m_words = c_no_words()
        self.m_quiet = self.m_string = 0
        for fighter in fighters:
            fighter.m_held, fighter.m_counts = False, True
            fighter.m_unbeaten = True
        self.tell()
        self.reset()
        self.go(FIGHT)

    def letters(self):
        """0x4071F8"""
        shows = self.m_training['display']
        return [*(self.m_counts.letters() if shows in (ALL, ATTACKS) else ()),
                *(self.m_history.letters() if (
                    shows in (ALL, HISTORY)) else ())]

    def tell(self):
        """What the gauges do now (0x33E9B0)."""
        for fighter in self.m_fighters:
            fighter.m_endless_super = self.m_training['super'] == ENDLESS
            fighter.m_endless_ki = self.m_training['ki'] == ENDLESS

    def fill_super(self):
        for fighter in self.m_fighters:
            fighter.m_super = 0 if self.m_training['super'] == EMPTY else (
                MOST_SUPER)

    def reset(self):
        """0x4079D0: the numbers, and all gauges."""
        self.m_counts, self.m_history = c_counts(), c_history()
        self.m_quiet = self.m_string = 0
        self.fill_super()
        for fighter in self.m_fighters:
            fighter.m_health = HEALTH
            fighter.m_ki = fighter.m_most_ki

    def step(self, moved=True):
        self._recover()
        super().step(moved)

    def _recover(self):
        """What the hits took is told, and comes back."""
        _player, other = self.m_fighters
        for fighter in self.m_fighters:
            for what, *rest in fighter.m_news:
                if what == 'hurt':
                    self.m_quiet = QUIET
                    if fighter is other:
                        damage = max(0, rest[0] - fighter.m_health)
                        self.m_counts.hit(damage)
                        self.m_string += damage
                elif what == 'free' and fighter is other and self.m_string:
                    self.m_counts.string(self.m_string)
                    self.m_string = 0
        self.m_counts.step()
        if not self.m_quiet:                        # 0x407C80
            for fighter in self.m_fighters:
                fighter.m_health = min(HEALTH, fighter.m_health + COMES_BACK)
                if self.m_training['super'] == DEFAULT:
                    fighter.m_super = min(
                        MOST_SUPER, fighter.m_super + COMES_BACK)
        elif not any(fighter.m_stop > 0 or fighter.m_state in UPSET
                     for fighter in self.m_fighters):       # 0x407B60
            self.m_quiet -= 1
