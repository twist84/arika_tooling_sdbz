"""Compare what cards gain with 0x3E9B10 of the EU-beta ELF.

Runs the original code after a match between two players, or one player and
the computer, with random cards, records and dice, and compares both cards,
what the record remembers of the gains, and how much of it is a prize.
"""
import argparse
from pathlib import Path
import random
import struct

import folders  # noqa: F401, finds the tools
from arika.fight.rewards import (
    c_record, c_stake, reward, reward_both, reward_survivor, take_prize)
from native_app_oracle import CARD_SIZE, PLAYERS, c_native_app
from select_oracle import (
    DEFAULT_OPTIONS, FIRST_PLAYER, RESET_PLAYERS, SECOND_PLAYER, SET_OPTIONS)
from summoning_oracle import NEW_SAVE, TEXTS, random_card

GAME_MODE, WINNER = 0x32A5E0, 0x4FE3A4
IN_FIGHT, HAS_CARD, HAS_CARD_STEP = 6088816, 6089808, 33
RECORDS, GAINS, NEW_RECORD, NEW_MATCH = (
    0x5B06A0, 0x5B07B0, 0x1ECE50, 0x1ECDE0)
LUCK, BEGIN_GAINS, REWARD, SCREEN = 0x1ECCB0, 0x1EDB00, 0x3E9B10, 0x4FE500
MODES = {True: 1, False: 3, 'survivor': 2}
LAST_PLACE, SURVIVORS, TAKE = 0x4FE3A8, 0x22CB50, 0x22D1B0


class c_dice:
    """The same numbers for both, as the original takes them apart."""

    def __init__(self, seed):
        self.m_chooser = random.Random(seed)

    def next(self, *_):
        return self.m_chooser.randrange(1 << 31)

    def randrange(self, most):
        drawn = self.next()
        return (drawn >> 5 if most == 1000 else drawn) % most

    def choice(self, some):
        return some[self.next() % len(some)]


class c_wheel_dice(c_dice):
    """0x30E5A0 takes them apart in another way."""

    def choice(self, some):
        return some[(self.next() >> 5) % len(some)]


class c_native_rewards(c_native_app):
    """One match, `cards` being None for who has none."""

    def __init__(self, elf, cards, records, winner, alone, place, seed):
        super().__init__(elf)
        ee, nothing = self.m_ee, lambda *_: 0
        self.m_dice, self.m_seed = c_dice(seed), seed
        people = [self.allocate(0x2000, 0) for _player in range(2)]
        for player, at in enumerate(people):
            who = self.allocate(16, 0)
            ee.write_int(who + 8, player, 4)
            ee.write_int(at + 0x534, who, 4)
        ee.m_stubs.update({
            GAME_MODE: lambda *_: MODES[alone],
            0x190450: lambda *_: self.m_dice.next(),
            0x1D3E00: lambda _all, player, *_: people[player],
            0x1F5A60: nothing, 0x1F5B60: nothing, 0x381DB0: nothing})
        ee.write_int(SCREEN, self.allocate(0x100, 0), 4)
        ee.call(LUCK)
        ee.call(TEXTS)
        ee.call(NEW_SAVE)
        ee.call(SET_OPTIONS, ee.call(DEFAULT_OPTIONS))
        ee.call(RESET_PLAYERS)
        ee.call(FIRST_PLAYER, 0, 0)
        if not alone:
            ee.call(SECOND_PLAYER)
        ee.write_int(WINNER, winner, 1)
        for player, card in enumerate(cards):
            ee.write_int(HAS_CARD + HAS_CARD_STEP * player,
                         card is not None, 1)
            if card is not None:
                ee.write(IN_FIGHT + CARD_SIZE * player, card.pack())
        # The place on the way, and that the opponent there is strong.
        if place is not None:
            ee.write_int(PLAYERS + 3, place, 1)
            ee.write_int(PLAYERS + 10 + place, 0x81, 1)
        for player, record in enumerate(records):
            at = self.record(player)
            ee.write_int(self.gains(player) + 4, player, 4)
            ee.call(NEW_RECORD, at, player)
            ee.call(BEGIN_GAINS, self.gains(player))
            for offset, value in (
                    (8, record.row), (0x20, record.against),
                    (0x1C, record.perfect), (0x24, record.first),
                    (0x28, record.narrow), (0x30, record.combo)):
                ee.write_int(at + offset, value, 4)

    def record(self, player):
        return self.m_ee.call(0x1ECD30, player)

    def gains(self, player):
        return self.m_ee.call(0x1ED9E0, player)

    def run(self):
        self.m_dice = c_dice(self.m_seed)
        self.m_ee.call(REWARD, 0)

    def card(self, player):
        return self.m_ee.read(IN_FIGHT + CARD_SIZE * player, CARD_SIZE)

    def result(self, player):
        """What `c_reward` tells."""
        ee = self.m_ee
        word = lambda at: struct.unpack('<i', ee.read(at, 4))[0]
        record, gains = self.record(player), self.gains(player)
        return dict(
            points=word(record + 0x58), rank=word(record + 0x5C),
            fought=word(record + 0x40), in_a_row=word(record + 0x44),
            special=word(record + 0x48), prize_points=word(record + 0x54),
            prize=word(gains + 0x40), gained_power=word(gains + 0x2C),
            prize_power=word(gains + 0x3C),
            balls=ee.read(gains + 0x4D, 1)[0],
            prize_balls=ee.read(gains + 0x4E, 1)[0])


def compare_reward(elf, seed):
    """One random match; returns what the winner or the player got."""
    chooser = random.Random(seed)
    alone = chooser.random() < 0.6
    cards = [random_card(chooser) for _player in range(2)]
    for card in cards:
        card.level = max(1, card.level)
        card.wins, card.losses = (
            chooser.choice((0, chooser.randrange(60), chooser.randrange(
                99999))) for _count in range(2))
        if card.level < 5:
            card.points = min(card.points, card.needed() - 1)
    if not alone and chooser.random() < 0.3:
        cards[chooser.randrange(2)] = None
    records = [c_record(*(
        chooser.choice((0, chooser.randrange(25))) for _one in range(2)),
        *(chooser.randrange(2) for _one in range(3)),
        chooser.choice((0, 125, 126))) for _player in range(2)]
    winner = chooser.randrange(2)
    place = chooser.choice((None, 0, 2, 2, 5, 5)) if alone else None
    native = c_native_rewards(elf, cards, records, winner, alone, place, seed)
    native.run()
    dice = c_dice(seed)
    if alone:
        got = [reward(cards[0], cards[1], records[0], winner == 0, place,
                      dice)]
    else:
        got = reward_both(cards, records, winner, dice)
    for player, one in enumerate(got):
        if one is not None:
            _same(native, player, cards[player], one)
    return got[0]


def compare_run(elf, seed):
    """A whole run of Z Survivor with its wheels; tells how it ended."""
    chooser = random.Random(seed)
    card = random_card(chooser)
    card.level = max(1, card.level)
    card.wins, card.losses = chooser.randrange(60), chooser.randrange(60)
    if card.level < 5:
        card.points = min(card.points, card.needed() - 1)
    others = [random_card(chooser) for _match in range(10)]
    for other in others:
        other.level, other.balls = max(1, other.level), 0
    record, stake = c_record(), c_stake.of(card)
    native = c_native_rewards(elf, [card, others[0]], [record, c_record()],
                              0, 'survivor', None, seed)
    ee, dice = native.m_ee, c_wheel_dice(seed)
    ee.write_int(LAST_PLACE, 10, 1)
    native.m_dice, loses = c_dice(seed), chooser.choice((3, 9, 9, 10, 10, 10))
    for place, other in enumerate(others):
        won = place != loses
        record.begin()
        record.first, record.perfect = (
            chooser.randrange(2) for _one in range(2))
        at = native.record(0)
        ee.call(NEW_MATCH, at)
        for offset, value in ((0x1C, record.perfect), (0x24, record.first)):
            ee.write_int(at + offset, value, 4)
        ee.write_int(native.gains(0) + 0x4D, 0, 1)
        ee.write(IN_FIGHT + CARD_SIZE, other.pack())
        ee.write_int(PLAYERS + 3, place, 1)
        ee.write_int(WINNER, int(not won), 1)
        ee.call(REWARD, 0)
        got = reward_survivor(card, other, record, won, stake, place == 9,
                              dice)
        theirs = native.result(0)
        for name in ('fought', 'in_a_row', 'special', 'prize_points',
                     'gained_power', 'balls'):
            if theirs[name] != getattr(got, name):
                raise AssertionError('ELF divergence in match %d: %s %r' % (
                    place, name, (theirs[name], getattr(got, name))))
        _same_card(native, 0, card)
        if not won:
            break
        prize = chooser.choice((0, 1, 2, 6, 7, 17, 18))
        ee.call(TAKE, ee.call(SURVIVORS, 0), prize)
        take_prize(card, prize, stake, dice)
        _same_card(native, 0, card)
    return place + won, stake.learned


def _same(native, player, card, got):
    theirs = native.result(player)
    ours = {name: getattr(got, name) for name in theirs}
    if theirs != ours:
        raise AssertionError('ELF divergence: %r' % {
            name: (theirs[name], ours[name]) for name in ours
            if theirs[name] != ours[name]})
    _same_card(native, player, card)


def _same_card(native, player, card):
    one, two = native.card(player), card.pack()
    if one != two:
        raise AssertionError('ELF divergence in a card: %r' % [
            (hex(at), a, b) for at, (a, b) in enumerate(zip(one, two))
            if a != b])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('elf', type=Path)
    parser.add_argument('--runs', type=int, default=200)
    options = parser.parse_args()
    elf, prizes, bad = options.elf.read_bytes(), {}, 0
    for seed in range(options.runs):
        try:
            got = compare_reward(elf, seed)
        except AssertionError as error:
            bad += 1
            if bad < 12:
                print(seed, error)
            continue
        if got is not None:
            prizes[got.prize] = prizes.get(got.prize, 0) + 1
    print(bad, 'differ;', prizes)


if __name__ == '__main__':
    main()
