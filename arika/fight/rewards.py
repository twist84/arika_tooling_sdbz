"""What a match gives to a card, after 0x3E9B10 of the EU-beta ELF.

`c_record` is what the game remembers of a player from match to match
(0x1ECD30, 0x1ED9E0). `reward` changes a card and tells what for, which the
screens after a match show.
"""
from dataclasses import dataclass
import random
import struct

from arika.screens.native_card_data import (
    ALL_BALLS, FIGHTERS, YOUNG_LEVEL, YOUNG_PLACES)
from arika.screens.native_cards import c_card

MOST_POWER, MOST_COUNT = 10 ** 12 - 1, 99999
FOUGHT, SPECIAL, MANY_HITS = 150, 12, 126           # 0x1ED660, 0x1ED6F0
# For winning so often in a row, and against somebody (0x47C2E0, 0x47C280).
IN_A_ROW = ((10, 82), (9, 78), (8, 74), (6, 70), (5, 64), (4, 58), (3, 50),
            (2, 40), (1, 30))
AGAINST = ((20, 25), (18, 23), (15, 21), (12, 19), (10, 18), (8, 17),
           (6, 15), (5, 14), (4, 13), (3, 12), (2, 11), (1, 10))
LUCK = 4, 6, 10, 14, 16, 16, 14, 10, 6, 4           # in a hundred, 0x47C250
# By level: the least power, and what is won and lost (0x47C330).
POWER = ((0, 0, 0), (0, 250, -25), (1000, 700, -32), (2500, 1500, -60),
         (5000, 3500, -100), (10000, 7000, -250), (30000, 12000, -400),
         (65000, 17000, -650), (100000, 20000, -1000))
STRONGER = (-400, -150, -100, -50, 0, 15, 30, 50, 100, 200, 300, 450, 600,
            800, 1000)                              # by levels, 0x4C1740
ALONE, TOGETHER = 0.4, 0.6                          # 0x4F8118
FEWER = 5000                                        # matches, 0x4F8140
# What the bonus roulette stops at: more experience, power, or balls.
NO_PRIZE = -1
EXPERIENCE, MORE_POWER, BALLS = {0: 1.5, 1: 2.0, 2: 3.0}, {
    3: 2.0, 4: 3.0, 5: 4.0}, {6: 1, 7: 2, 8: 3}
# Of a thousand by the place on the way: how likely, which, and how many balls
# one has to lack (0x47C3C0, 0x47C430).
PRIZES = {
    2: ((5, 8, 3), (10, 7, 2), (15, 6, 1), (70, 5, 0), (100, 4, 0),
        (200, 3, 0), (100, 2, 0), (200, 1, 0), (300, 0, 0)),
    5: ((5, 8, 3), (10, 7, 2), (15, 6, 1), (100, 5, 0), (200, 4, 0),
        (300, 3, 0), (70, 2, 0), (100, 1, 0), (200, 0, 0))}

# What the wheel of Z Survivor gives to a card (0x4F8448, 0x4F8450).
WHEEL_BALLS, WHEEL_POINTS, WHEEL_POWER = {0: 1, 1: 2, 2: 3}, {
    6: 25, 7: 60}, {17: 2000, 18: 10000}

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


def _part(value, scale):
    """At least one, if there is anything at all."""
    value = _single(value * _single(scale))
    return 1 if 0 < value < 1 else max(0, int(value))


def _places(card):
    """0x2CB110: how many ranks a young card can still use."""
    learned = sum(bin(value).count('1') for value in (
        card.own_skills, card.other_skill, card.second_skills,
        card.third_skills))
    return max(0, YOUNG_PLACES.get(card.fighter, 5) - learned)


def learn(card, points):
    """0x1EE6C0: the points turn into ranks."""
    extra = card.extra              # counted along, but not kept
    card.points += points
    while card.points >= card.needed() or (
            card.level < YOUNG_LEVEL and card.rank >= _places(card)):
        need = card.needed()
        if card.level >= YOUNG_LEVEL:
            card.points = need
            break
        if card.rank >= _places(card):
            card.points = 0
            break
        card.points -= need
        card.extra, card.rank = card.extra + 1, card.rank + 1
        if card.rank >= _places(card):
            card.points = 0
    card.extra = extra


def _experience(card, record, alone, prize, chooser):
    """0x1ED060; the loser learns as much."""
    scale = ALONE if alone else TOGETHER
    luck = chooser.randrange(100)
    luck = 1 + next(index for index in range(len(LUCK)) if (
        luck < sum(LUCK[:index + 1])))
    wins = record.row if alone else record.against
    row = next((points for count, points in (
        IN_A_ROW if alone else AGAINST) if wins >= count), 0)
    if row:
        luck //= 2
        row += luck
    special = SPECIAL * sum((
        record.first > 0, record.perfect > 0, record.narrow > 0,
        record.combo >= MANY_HITS)) + luck
    out = c_reward(card.points, card.rank, card.power, prize,
                   _part(FOUGHT, scale), _part(row, scale),
                   _part(special, scale))
    out.prize_points = int(_single(
        out.experience() * EXPERIENCE.get(prize, 0)))
    return out


def _strength(card, other, won):
    """0x1EEF20: from how many matches each has won."""
    if any(one is not None and one.wins + one.losses < 25 for one in (
            card, other)):
        return 0.5
    mine, theirs = (0.5 if one is None else _single(
        one.wins / _single(one.wins + one.losses)) for one in (card, other))
    more = theirs - mine if won else mine - theirs
    theirs = theirs if won else 1 - theirs
    return 0.5 + 2.5 * 0.5 * _single(max(0.0, _single(more)) + theirs)


def _power(card, other, alone, won, prize):
    """0x1EE180: how much, and how much of that is the prize."""
    amount = float(POWER[card.level][1 if won else 2])
    if other is None:
        amount *= _single(_single(0.2) * _strength(card, None, won))
    else:
        amount += STRONGER[max(0, min(
            len(STRONGER) - 1, other.level - card.level + 7))]
        fought = [one.wins + one.losses for one in (card, other)]
        fewer = max(0, min(FEWER, (fought[1] - fought[0]) * (
            1 if won else -1)))
        amount *= _single(_single(0.5 + 4.5 * _single(fewer / FEWER)) +
                          _strength(card, other, won))
    amount = _single(amount)
    scale = _single(ALONE if alone else 1.0)
    more = _single(_single(amount * MORE_POWER.get(prize, 0)) * scale)
    amount = _single(amount * scale)
    if 0 < amount < 1:
        amount = 1.0
    return int(_single(amount + more)), int(more)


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
    """0x1EF2A0: where the roulette will stop, by the place on the way."""
    rows = PRIZES.get(place)
    if rows is None:
        return NO_PRIZE
    lacks = 7 - bin(card.balls & ALL_BALLS).count('1')
    lacks -= other is not None and other.balls > 0      # it brings one
    skipped = 0
    while skipped < len(rows) and 0 < rows[skipped][2] > lacks:
        skipped += 1
    more = sum(row[0] for row in rows[:skipped]) // (len(rows) - skipped)
    drawn, so_far = chooser.randrange(1000), 0
    for chance, prize, _lacks in rows[skipped:]:
        so_far += chance
        if drawn < so_far + more:
            return prize
    return rows[-1][1]


def _more_balls(card, other, prize, reward, chooser):
    """0x1EF110: those of the loser, and what the roulette gives."""
    if other is None or not other.balls & ALL_BALLS:
        return
    reward.balls = other.balls & ~card.balls & 0xFF
    card.balls |= reward.balls
    for _ball in range(BALLS.get(prize, 0)):
        lacks = [ball for ball in range(7) if not card.balls >> ball & 1]
        if not lacks:
            return
        ball = 1 << chooser.choice(lacks)
        reward.prize_balls |= ball
        reward.balls |= ball
        card.balls |= ball


def _count(card, won):
    """0x1EEB80, 0x1EEBF0"""
    if won:
        card.wins = min(MOST_COUNT, card.wins + 1)
    else:
        card.losses = min(MOST_COUNT, card.losses + 1)


def _gain_power(card, other, alone, won, out):
    gained, out.prize_power = _power(card, other, alone, won, out.prize)
    power = max(0, min(MOST_POWER, card.power + gained))
    least = POWER[card.level][0]                    # 0x1EF660
    out.gained_power = gained + max(0, least - power)
    card.power = max(power, least)


def reward(card, other, record, won, place=None, chooser=random):
    """0x3E9B10 after a match with the computer; changes the card.

    `other` is the card that the computer has. With a `place` on the way of
    the original game the opponent there is a strong one, and the bonus
    roulette may turn.
    """
    prize = draw_prize(card, other, place, chooser) if won else NO_PRIZE
    if won:
        record.row = min(MOST_COUNT, record.row + 1)
    out = _experience(card, record, True, prize, chooser)
    learn(card, out.experience())
    if won:
        _more_balls(card, other, prize, out, chooser)
    _count(card, won)
    _gain_power(card, other, True, won, out)
    return out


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
    if not last:
        out = reward(card, other, record, won, None, chooser)
        stake.learned += out.experience()
        return out
    out = c_reward(card.points, card.rank, card.power)
    if won:
        record.row = min(MOST_COUNT, record.row + 1)
        out.prize_points = stake.learned
        learn(card, stake.learned)
        stake.learned *= 2
        out.gained_power = card.power - stake.power
        card.power = max(0, min(MOST_POWER, card.power + out.gained_power))
        card.power = max(card.power, POWER[card.level][0])
    else:
        card.points, card.rank = stake.points, stake.rank
        card.power, card.balls = stake.power, stake.balls
        stake.learned = 0
    _count(card, won)
    return out


def take_prize(card, prize, stake, chooser=random):
    """0x22D1B0: what the wheel of Z Survivor gives to a card."""
    for _ball in range(WHEEL_BALLS.get(prize, 0)):          # 0x22D600
        lacks = [ball for ball in range(7) if not card.balls >> ball & 1]
        if lacks:
            card.balls |= 1 << chooser.choice(lacks)
    if prize in WHEEL_POINTS:                               # 0x22D750
        learn(card, WHEEL_POINTS[prize])
        stake.learned += WHEEL_POINTS[prize]
    if prize in WHEEL_POWER:                                # 0x22D8E0
        card.power = max(0, min(MOST_POWER, card.power + WHEEL_POWER[prize]))
        card.power = max(card.power, POWER[card.level][0])


def reward_both(cards, records, winner, chooser=random):
    """The same after a match of two players; no balls change hands.

    One of the cards may be None, and its record. Returns a `c_reward` or
    None for each.
    """
    if records[winner] is not None:
        records[winner].against = min(
            MOST_COUNT, records[winner].against + 1)
    out = [None, None]
    for player, card in enumerate(cards):
        if card is not None:
            out[player] = _experience(
                card, records[player], False, NO_PRIZE, chooser)
            learn(card, out[player].experience())
    for player, card in enumerate(cards):
        if card is not None:
            _count(card, player == winner)
    for player, card in enumerate(cards):
        if card is not None:
            _gain_power(card, cards[1 - player], False, player == winner,
                        out[player])
    return out
