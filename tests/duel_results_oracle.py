"""Compare the results of two players in the original game with app 30.

A match with random cards goes through `rewards_oracle.py` first, as for the
other screens in `gains_oracle.py`.
"""
import copy
import random

from arika.fight.rewards import c_record
from arika.screens.native_gains import gains_of_two
from arika.screens.native_results import c_duel_results
from gains_oracle import _compare, c_native_gains
from native_app_oracle import PLAYER_SIZE, PLAYERS, PRESS_MASKS
from rewards_oracle import WINNER, c_dice
from summoning_oracle import random_card

DUEL, DUEL_SIZE, MODE = 0x40AAA0, 0xC00, 0x32A5E0


def seen(commands):
    """Who has no card gets points as well, but beside the screen."""
    return [one for one in commands if one[1] != 'small' or (
        one[2] < 512 and one[7][0])]


class c_native_duel(c_native_gains):
    LEVELS = PRESS_MASKS

    def __init__(self, elf, cards, records, winner, seed):
        super().__init__(elf, cards, records, winner, False, None, seed)
        ee = self.m_ee
        ee.call(0x4E179C)                       # how long the points slide
        ee.m_stubs.update({MODE: lambda *_: 1, 0x2FBDF0: lambda *_: 0})

        def before():
            for player in range(2):
                ee.write_int(PLAYERS + PLAYER_SIZE * player, 1 + player, 1)
            ee.write_int(WINNER, winner, 1)
            self.in_sight()
            ee.call(0x2C08A0, 4, 30, floats=(-1.0, 0.5))
        self.begin(DUEL, DUEL_SIZE, 0, before)

    def draw(self):
        return seen(super().draw())

    def shade(self):
        return self.floats(0x5C9B1C + 0x60, 1)[0]


def a_match(seed):
    """Random cards of both, one of whom may have none; none before 0."""
    chooser = random.Random(seed)
    cards = [random_card(chooser) for _player in range(2)]
    for card in cards:
        card.level = max(1, card.level)
        card.wins, card.losses = chooser.randrange(60), chooser.randrange(60)
        if card.level < 5:
            card.points = min(card.points, card.needed() - 1)
        if card.power % 7 == 0:             # it cannot fall below nought
            card.power = 3
    if seed < 0:
        cards = [None, None]
    elif chooser.random() < 0.4:
        cards[chooser.randrange(2)] = None
    records = [c_record(0, chooser.randrange(22), chooser.randrange(2),
                        chooser.randrange(2)) for _player in range(2)]
    return chooser, cards, records, chooser.randrange(2)


def compare(elf, seed, frames=1500):
    """Returns how long it took."""
    chooser, cards, records, winner = a_match(seed)
    native = c_native_duel(elf, cards, [copy.copy(one) for one in records],
                           winner, seed)
    gains = gains_of_two(cards, records, winner, c_dice(seed))
    model = c_duel_results(winner, gains)
    model.draw = lambda draw=model.draw: seen(draw())
    return _compare(native, model, chooser, frames, seed)
