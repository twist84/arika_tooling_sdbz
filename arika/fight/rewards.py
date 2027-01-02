"""What a match gives to a card, after 0x3E9B10 of the EU-beta ELF.

`c_record` is what the game remembers of a player from match to match
(0x1ECD30, 0x1ED9E0). `reward` changes a card and tells what for, which the
screens after a match show. The rules are in `arika_rules::rewards`.
"""
from dataclasses import dataclass
import random
import struct

from arika import rules
from arika.rules import MORE_POWER, NO_PRIZE, POWER  # noqa: F401
from arika.screens.native_card_data import FIGHTERS, YOUNG_PLACES
from arika.screens.native_cards import c_card

# The cards of the opponents (0x475450): level, wins, losses and power.
OPPONENTS = (
    (1, 20, 30, 1000), (2, 40, 40, 20000), (3, 52, 43, 40000),
    (4, 81, 44, 60000), (5, 98, 42, 80000), (5, 116, 39, 100000),
    (6, 170, 30, 120000), (7, 200, 35, 1000000), (7, 360, 40, 1500000),
    (8, 460, 40, 2000000), (7, 360, 40, 1500000), (8, 460, 40, 2000000))


def _single(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


@dataclass
class c_record:
    """A player since choosing a card."""

    row: int = 0                # matches won one after the other, alone
    against: int = 0            # and won against somebody
    # Of the match: rounds won without a scratch, first hits, rounds won with
    # next to no health, and the longest combo (0x3E98D0, 0x30DEE0, 0x1CBE74).
    perfect: int = 0
    first: int = 0
    narrow: int = 0
    combo: int = 0

    def begin(self):
        """0x1ECDE0: another match."""
        self.perfect = self.first = self.narrow = self.combo = 0

    def watch(self, own, others):
        """The news of both fighters in one frame."""
        self.first += sum(what == 'first' for what, *_rest in own)
        self.combo = max([self.combo] + [
            rest[0] for what, *rest in others if what == 'hits'])

    def won_round(self, health):
        self.perfect += health >= 250
        self.narrow += 0 < health < 3


@dataclass
class c_reward:
    """What there was before, and what was added."""

    points: int = 0             # experience before the match, and the rank
    rank: int = 0
    power: int = 0
    prize: int = NO_PRIZE
    fought: int = 0
    in_a_row: int = 0
    special: int = 0
    prize_points: int = 0
    prize_power: int = 0
    gained_power: int = 0
    balls: int = 0              # new ones, by their bits
    prize_balls: int = 0

    def experience(self):
        """0x1ED470"""
        return self.fought + self.in_a_row + self.special + self.prize_points


def _places(card):
    """0x2CB110: how many ranks a young card can still use."""
    learned = sum(bin(value).count('1') for value in (
        card.own_skills, card.other_skill, card.second_skills,
        card.third_skills))
    return max(0, YOUNG_PLACES.get(card.fighter, 5) - learned)


def learn(card, points):
    """0x1EE6C0: the points turn into ranks."""
    rules.learn(card, points)


def opponent_card(number, which, card, chooser=random):
    """0x3E8300: it brings a Dragon Ball that `card` lacks (0x30E5A0)."""
    level, wins, losses, power = OPPONENTS[which]
    lacks = [ball for ball in range(7) if not card.balls >> ball & 1]
    return c_card(
        fighter=number, level=level, wins=wins, losses=losses, power=power,
        balls=1 << chooser.choice(lacks) if lacks else 0)


def brought_card(number, skills):
    """0x1CAB50: the card of an opponent, with what it has learned."""
    level, wins, losses, power = OPPONENTS[skills.m_which]
    return c_card(
        name=FIGHTERS[number], fighter=number, level=level, wins=wins,
        losses=losses, power=power, own_skills=skills.m_own,
        first_skills=skills.m_shared, second_skills=skills.m_stats,
        third_skills=skills.m_system)


def draw_prize(card, other, place, chooser=random):
    """0x1EF2A0: the bonus that is drawn, by the place on the way."""
    return rules.draw_prize(card, other, place, chooser)


def reward(card, other, record, won, place=None, chooser=random):
    """0x3E9B10 after a match with the computer; changes the card.

    `other` is the card that the computer has. With a `place` on the way of
    the original game the opponent there is a strong one, and a bonus
    may be drawn.
    """
    return c_reward(*rules.reward(card, other, record, won, place, chooser))


@dataclass
class c_stake:
    """What a card had when a run of Z Survivor began, and learned since."""

    points: int
    rank: int
    power: int
    balls: int
    learned: int = 0

    @classmethod
    def of(cls, card):
        return cls(card.points, card.rank, card.power, card.balls)


def reward_survivor(card, other, record, won, stake, last, chooser=random):
    """0x3E9B10 in Z Survivor; changes the card, and its `stake`.

    The `last` opponent doubles all that was won in the run (0x1ED490,
    0x1EE530), or takes it back (0x1EEAD0, 0x1EE650).
    """
    return c_reward(*rules.reward_survivor(
        card, other, record, won, stake, last, chooser))


def take_prize(card, prize, stake, chooser=random):
    """0x22D1B0: what the wheel of Z Survivor gives to a card."""
    rules.take_prize(card, prize, stake, chooser)


def reward_both(cards, records, winner, chooser=random):
    """The same after a match of two players; no balls change hands.

    One of the cards may be None, and its record. Returns a `c_reward` or
    None for each.
    """
    return [None if got is None else c_reward(*got)
            for got in rules.reward_both(cards, records, winner, chooser)]
