"""The wishes that Shenron can grant (EU beta).

Nineteen belong to a character card, twelve to the whole save. `c_wish_book`
says which are on offer and in what state (0x3864A0), and grants one
(0x386F20). States: 1 was granted before, 2 is new, 3 is out of reach and 4 is
still a secret; 0 is any other wish on offer.
"""
import dataclasses

from arika.formats import builds
from arika.screens.native_card_data import FIGHTERS
from arika.screens.native_wish_data import NAMES, PASSED_ON, TEXTS

OPEN, GRANTED, NEW, CLOSED, SECRET = range(5)
MOST_WISHES = 20
# Pages of the menu: of the card, then of the save (0x4FA4DC).
GENRES = (0, 1, 2), (3, 4, 5)
# The locked fighters that a wish frees, with its number.
FREES = {29: 0, 30: 1, 27: 2, 28: 3, 11: 4}
# The narrators: fighter -> number of the wish and its bit (0x5E8470).
NARRATORS = {2: (5, 0x10), 30: (6, 0x20), 1: (7, 0x40), 26: (8, 0x80),
             28: (9, 0x100)}
OPENED = {26: 0x4, 28: 0x8}             # bits that have to be set before
KRILLIN = 4
OUTFITS, FINISHERS = {1, 2, 3, 4, 10, 12, 25, 28}, {1, 2, 5, 9, 22, 29}
# How far a reset card can go up at once (0x1EF4D0).
RANKS = {11: 8, 22: 8, 23: 6, 27: 8, 29: 6, 30: 6}


@dataclasses.dataclass
class c_wish_save:
    """What a save keeps besides its cards (0x5E8470)."""

    bits: int = 0
    states: list = dataclasses.field(default_factory=lambda: [
        OPEN, OPEN, OPEN, SECRET, SECRET, OPEN, OPEN, OPEN, SECRET, SECRET,
        SECRET, SECRET])        # 0x381A60
    # +0x10: how often the original game was finished, up to five, after which
    # one may wish for King Kai's planet (0x381DB0).
    finished: int = 0
    wishes: int = 0                     # +0x11, how many were granted
    fighters: set = dataclasses.field(
        default_factory=lambda: set(FIGHTERS) - {11, 26, 27, 28, 29, 30})


def follow_state(state, offered):
    """What a wish becomes when the menu opens (0x381C40)."""
    if state == SECRET:
        return NEW if offered else SECRET
    if not offered:
        return CLOSED
    return GRANTED if state == CLOSED else state


class c_wish:
    """One line of the menu."""

    def __init__(self, book, number, shared, text, result, *names, red=(),
                 told=None):
        self.m_book, self.m_number, self.m_shared = book, number, shared
        self.m_lines = _fill(builds.message(TEXTS[text]), names)
        self.m_red = frozenset(red)         # its lines in red
        self.m_result = _fill(builds.message(TEXTS[result]),
                              names if told is None else told)
        self.m_state = OPEN             # as it was when the menu opened

    def states(self):
        return (self.m_book.m_save.states if self.m_shared
                else self.m_book.m_states)

    def state(self):
        return self.m_state

    def title(self):
        """The line in the list; a secret one shows question marks."""
        return (builds.message(TEXTS[154]) if self.state() == SECRET else (
            self.m_lines))[0]

    def describe(self):
        return (builds.message(TEXTS[154]) if self.state() == SECRET else (
            self.m_lines))[1:]

    def announce(self):
        """How the menu presents a new one (0x381B10)."""
        return _fill(builds.message(TEXTS[155]), self.m_lines[:1])


def _fill(lines, names):
    names = iter(names)
    return tuple(line.replace('%s', next(names)) if '%s' in line else line
                 for line in lines)


class c_wish_book:
    """All wishes for one card. `roll(n)` draws a number below n."""

    def __init__(self, card, save, roll):
        self.m_card, self.m_save, self.m_roll = card, save, roll
        self.m_states = list(card.wishes)
        self.m_genres = [[] for _ in range(6)]
        self._card_wishes()
        self._save_wishes()
        card.wishes = bytes(self.m_states)
        self.m_fresh = [[wish for genre in GENRES[kind]
                         for wish in self.m_genres[genre]
                         if wish.state() == NEW] for kind in (0, 1)]

    def _add(self, genre, number, offered, *texts, **more):
        shared = genre >= 3
        wish = c_wish(self, number, shared, *texts, **more)
        self.m_genres[genre].append(wish)
        if not shared or self.m_save.wishes >= 2:
            states = wish.states()
            states[number] = follow_state(states[number], offered)
        wish.m_state = wish.states()[number]

    def _card_wishes(self):
        card, add = self.m_card, self._add
        fights = card.wins + card.losses
        add(0, 1, True, 135, 169)
        add(0, 0, True, 122, 156, red=(5,))
        add(0, 2, True, 136, 170)
        add(0, 3, True, 137, 171)
        add(0, 4, True, 138, 172)
        add(0, 5, fights >= 50, 139, 173)
        add(0, 6, fights >= 100, 140, 174)
        self.m_teacher = self._teacher()
        add(1, 7, True, 125, 159, FIGHTERS[self.m_teacher], told=(
            FIGHTERS[self.m_teacher], self._passed_on()))
        add(1, 8, card.taken > 0, 141, 175)
        add(1, 9, bool(card.marks & 0x20), 142, 176)
        add(2, 10, True, 123, 157)
        self.m_name = self._new_name()
        add(2, 11, True, 124, 158, self.m_name)
        add(2, 12, True, *((128, 162) if card.record else (127, 161)))
        if card.fighter == KRILLIN:
            add(2, 13, bool(card.marks & 0x40), 143, 177)
        add(2, 14, self._color(2, 8) is not None, 126, 160)
        if card.fighter in OUTFITS:
            add(2, 15, bin(card.colors & 0x3FF).count('1') >= 3 and
                self._color(8, 10) is not None, 144, 178)
        add(2, 16, not card.marks & 4 and card.power > 1000000, 133, 167)
        add(2, 17, not card.marks & 8 and bool(card.marks & 4) and
            card.power > 5000001, 134, 168)
        if card.fighter in FINISHERS:
            add(2, 18, not card.finish & 1 and bool(card.marks & 0x10),
                152, 182)

    def _save_wishes(self):
        save, add = self.m_save, self._add
        for fighter, number in FREES.items():
            free = fighter in save.fighters
            needed = {28: 8, 11: 10}.get(fighter, 0)
            add(3, number, not free and save.wishes >= needed, 145, 179,
                FIGHTERS[fighter], FIGHTERS[fighter],
                told=(FIGHTERS[fighter],))
            if (needed and free and save.wishes < 2 and
                    save.states[number] == SECRET):
                save.states[number] = CLOSED        # the line keeps its marks
        for fighter, (number, bit) in NARRATORS.items():
            opened = OPENED.get(fighter, 0)
            add(4, number, save.bits & opened == opened and
                not save.bits & bit, 150, 180, FIGHTERS[fighter],
                FIGHTERS[fighter], told=(FIGHTERS[fighter],))
        add(5, 10, save.bits & 0x202 == 2, 153, 183)
        add(5, 11, not save.bits & 0x400 and save.finished >= 5, 151, 181)

    def _teacher(self):
        """Another fighter whose move the card does not have yet."""
        order = list(NAMES)
        while True:
            place = self.m_roll(len(order))
            if (order[place] in self.m_save.fighters and
                    order[place] != self.m_card.fighter and
                    not self.m_card.first_skills >> place & 1):
                return order[place]

    def _passed_on(self):
        return PASSED_ON[list(NAMES).index(self.m_teacher)]

    def _new_name(self):
        """Stronger cards get better names (0x3830C0)."""
        count = 2 + (self.m_card.power >= 200000) + (
            self.m_card.power >= 1000000)
        while True:
            name = NAMES[self.m_card.fighter][self.m_roll(count)]
            if name[0] != self.m_card.name[:1]:
                return name

    def _color(self, first, end):
        """The first costume that is still missing."""
        return next((index for index in range(first, end)
                     if not self.m_card.colors >> index & 1), None)

    def fresh(self, kind):
        """The wishes that are new, on the card or in the save."""
        return self.m_fresh[kind]

    def seen(self, kind):
        """New wishes are only new once (0x386FB0)."""
        for genre in GENRES[kind]:
            for wish in self.m_genres[genre]:
                if wish.state() == NEW:
                    wish.states()[wish.m_number] = OPEN
        self.m_card.wishes = bytes(self.m_states)

    def grant(self, wish):
        """Make it true; returns what Shenron says."""
        card, save = self.m_card, self.m_save
        wish.states()[wish.m_number] = wish.m_state = GRANTED
        (self._grant_shared if wish.m_shared else self._grant)(wish.m_number)
        card.wishes = bytes(self.m_states)
        card.balls = 0
        card.granted = min(999, card.granted + 1)
        save.wishes = min(MOST_WISHES, save.wishes + 1)
        return wish.m_result

    def _grant(self, number):
        card = self.m_card
        if number < 7:
            card.fourth_skills = (0x80, 0x400, 0x1000, 0x2000, 0x4000, 0x8000,
                                  0x10000)[number]
        elif number == 7:
            card.first_skills = 1 << list(NAMES).index(self.m_teacher)
        elif number < 10:
            card.first_skills = 1 << number + 10
        elif number == 10:
            total = card.extra + (card.rank if card.level < 5 else 0)
            card.rank = min(RANKS.get(card.fighter, 7) - 2, total)
            card.level, card.extra, card.path = 1, 0, bytes(40)
            card.own_skills = card.other_skill = 0
            card.first_skills = card.second_skills = 0
            card.third_skills = card.fourth_skills = 0
        elif number == 11:
            card.name = self.m_name
        elif number == 12:
            card.record = not card.record
        elif number in (14, 15):
            color = self._color(2, 8) if number == 14 else self._color(8, 10)
            if color is not None:
                card.color, card.colors = color, card.colors | 1 << color
        elif number in (16, 17):
            card.marks |= 4 if number == 16 else 8
        elif number == 18:
            card.finish |= 1

    def _grant_shared(self, number):
        save = self.m_save
        if number < 5:
            save.fighters.add(next(fighter for fighter, place in FREES.items()
                                   if place == number))
        elif number < 10:
            save.bits |= dict(NARRATORS.values())[number]
        else:
            save.bits |= 0x200 << number - 10
