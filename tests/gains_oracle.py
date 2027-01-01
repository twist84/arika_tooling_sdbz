"""Compare the results of cards with apps 29 and 38 of the EU-beta ELF.

A match with random cards goes through `rewards_oracle.py` first; then the
original screen runs beside `arika/screens/native_gains.py`: sounds, the fade,
every sprite and text of each frame.
"""
import argparse
import copy
from pathlib import Path
import random

import folders  # noqa: F401, finds the tools
from arika.screens.native_gains import c_card_results, c_gains, gains_of_two
from arika.screens.native_results import c_versus_results
from arika.fight.rewards import c_record, reward
from native_app_oracle import (
    FADE_STATE, FADE_VALUE, PLAYER_SIZE, PLAYERS, PRESS_MASKS)
from options_menu_oracle import BUTTONS, FONT_VTABLE
from results_oracle import (
    DRAWS, VERSUS, VERSUS_SIZE, WINS_OF, c_native_versus)
from rewards_oracle import WINNER, c_dice, c_native_rewards
from menu_strip_oracle import bits
from summoning_oracle import compare_commands, random_card

ALONE, ALONE_SIZE = 0x40A160, 0x700
NEXT_APP, LAST_PLACE = 0x40BD30, 0x4FE3A8


class c_native_gains(c_native_rewards):
    """What the screens after a match of cards share."""

    SYSTEM = c_native_versus.SYSTEM

    def __init__(self, elf, cards, records, winner, alone, place, seed):
        super().__init__(elf, cards, records, winner, alone, place, seed)
        self.run()
        ee, nothing = self.m_ee, lambda *_: 0
        ee.m_stubs.update({
            0x2D12C0: nothing, 0x2CF740: lambda *_: 0xF0A000,
            0x372530: lambda *_: 1, 0x2E4B30: lambda *_: 0xF0B000,
            0x3725E0: self._picture, NEXT_APP: nothing,
            0x309200: nothing, 0x3092E0: lambda *_: 1, 0x2E5E50: nothing,
            0x2FC320: lambda bank, number, *_:
                self.m_sounds.append((bank, number)),
            0x2FBAA0: lambda number, *_:
                self.m_sounds.append(('music', number)),
            0x2FBB60: lambda *_: self.m_sounds.append(('music', None))})
        font = self.allocate(0x40)
        ee.write_int(font, FONT_VTABLE, 4)
        for offset in (4, 8):
            ee.write_int(font + offset, bits(24.0), 4)
        ee.call(0x338BF0, font, floats=(0.75,))
        for start in (0x4E1710, 0x4D9A30, 0x4E258C):
            ee.call(start)
        ee.write_int(0x4FE50E, 1, 1)

    def in_sight(self):
        """The match is over and still to be seen."""
        self.m_ee.call(0x3546A0)
        self.m_ee.write_int(FADE_STATE, 0, 1)
        self.m_ee.write_int(FADE_VALUE, 0, 4)

    def _picture(self, _file, index, *_):
        """Of dis/result.pix, and after those what all screens share."""
        names = {0: 'small', 22: 'ball_icons'}
        return self.image(names[index], 128, 128) if index in names else (
            self.image(*self.SYSTEM[{26: 10}[index]]))


class c_native_alone(c_native_gains):
    """App 29."""

    def __init__(self, elf, cards, record, winner, place, seed, last=8):
        super().__init__(elf, cards, [record, c_record()], winner, True,
                         place, seed)
        ee = self.m_ee

        def before():
            ee.write_int(PLAYERS, 1, 1)             # `begin` forgets these
            ee.write_int(PLAYERS + 3, place, 1)
            ee.write_int(LAST_PLACE, last, 1)
            ee.write_int(WINNER, winner, 1)
            self.in_sight()
        self.begin(ALONE, ALONE_SIZE, 0, before)


class c_native_both(c_native_gains):
    """App 38 with one or two cards."""

    LEVELS = PRESS_MASKS

    def __init__(self, elf, cards, records, winner, seed, wins, draws):
        super().__init__(elf, cards, records, winner, False, None, seed)
        ee = self.m_ee
        ee.m_stubs.update({
            address: c_native_versus._button(self, name)
            for name, address in BUTTONS.items()})

        def before():
            for player in range(2):
                ee.write_int(PLAYERS + PLAYER_SIZE * player, 1 + player, 1)
                ee.write_int(WINS_OF + PLAYER_SIZE * player, wins[player], 1)
            ee.write_int(WINNER, winner, 1)
            ee.write_int(DRAWS, draws, 1)
            self.in_sight()
            ee.call(0x2C08A0, 4, 30, floats=(-1.0, 0.5))
        self.begin(VERSUS, VERSUS_SIZE, 0, before)

    shade, answer = c_native_versus.shade, c_native_versus.answer


def compare_both(elf, seed, frames=1500):
    """A match of two players, one of whom may have no card."""
    chooser = random.Random(seed)
    cards = [random_card(chooser) for _player in range(2)]
    for card in cards:
        card.level = max(1, card.level)
        card.wins, card.losses = chooser.randrange(60), chooser.randrange(60)
        if card.level < 5:
            card.points = min(card.points, card.needed() - 1)
        if card.power % 7 == 0:         # it cannot fall below nought
            card.power = 3
    if chooser.random() < 0.3:
        cards[chooser.randrange(2)] = None
    records = [c_record(0, chooser.randrange(22), chooser.randrange(2),
                        chooser.randrange(2)) for _player in range(2)]
    winner, wins, draws = chooser.randrange(2), [
        chooser.randrange(1, 100) for _player in range(2)], (
            chooser.randrange(100))
    native = c_native_both(elf, cards, [copy.copy(one) for one in records],
                           winner, seed, wins, draws)
    gains = gains_of_two(cards, records, winner, c_dice(seed))
    model = c_versus_results(winner, wins, draws, gains)
    return _compare(native, model, chooser, frames, seed), [
        one and one.reward for one in gains]


def _compare(native, model, chooser, frames, seed):
    """Two players, who press now and then; returns how long it took."""
    often = chooser.choice((0.004, 0.01, 0.05))
    for frame in range(frames):
        pads = [(chooser.choice(('confirm', 'cancel', 'start', 'down')),) if (
            chooser.random() < often) else () for _player in range(2)]
        where = 'frame %d of %d after %s' % (frame, seed, pads)
        sounds = tuple(native.step(*pads)), model.step(*pads)
        if sounds[0] != sounds[1]:
            raise AssertionError('ELF divergence in sounds, %s: %r != %r' % (
                (where,) + sounds))
        fades = [(one.fade(), one.shade()) for one in (native, model)]
        if any(abs(one - two) > 1e-4 for one, two in zip(*fades)):
            raise AssertionError('ELF divergence in a fade, %s: %r' % (
                where, fades))
        if native.m_ended != (model.m_result is not None):
            raise AssertionError('ELF divergence in the end, %s: %r' % (
                where, (native.m_ended, model.m_result)))
        if native.m_ended:
            return frame + 1
        compare_commands(native.draw(), model.draw(), where)
    return frames


def compare_alone(elf, seed, frames=1200):
    """Returns how many frames there were and what the card got."""
    chooser = random.Random(seed)
    cards = [random_card(chooser) for _player in range(2)]
    for card in cards:
        card.level = max(1, card.level)
        card.wins, card.losses = chooser.randrange(60), chooser.randrange(60)
        if card.level < 5:
            card.points = min(card.points, card.needed() - 1)
    record = c_record(chooser.randrange(12), 0, chooser.randrange(2),
                      chooser.randrange(2))
    winner, place = int(chooser.random() < 0.3), chooser.choice((1, 2, 2, 5))
    last = chooser.choice((place, 8))
    native = c_native_alone(elf, cards, copy.copy(record), winner, place,
                            seed, last)
    before = copy.copy(cards[0])
    got = reward(cards[0], cards[1], record, winner == 0, place, c_dice(seed))
    before.points, before.rank = got.points, got.rank
    model = c_card_results(c_gains(before, got), place, winner == 0,
                           place >= last)
    often = chooser.choice((0, 0, 0.01, 0.05))
    for frame in range(frames):
        pressed = (chooser.choice(('confirm', 'cancel', 'start')),) if (
            chooser.random() < often) else ()
        where = 'frame %d of %d after %s' % (frame, seed, pressed)
        sounds = tuple(native.step(pressed)), model.step(pressed)
        if sounds[0] != sounds[1]:
            raise AssertionError('ELF divergence in sounds, %s: %r != %r' % (
                (where,) + sounds))
        if abs(native.fade() - model.fade()) > 1e-4:
            raise AssertionError('ELF divergence in the fade, %s: %r' % (
                where, (native.fade(), model.fade())))
        if native.m_ended != (model.m_result is not None):
            raise AssertionError('ELF divergence in the end, %s: %r' % (
                where, (native.m_ended, model.m_result)))
        if native.m_ended:
            return frame + 1, got
        compare_commands(native.draw(), model.draw(), where)
    raise AssertionError('it does not end')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('elf', type=Path)
    parser.add_argument('--runs', type=int, default=20)
    parser.add_argument('--both', action='store_true')
    parser.add_argument('--first', type=int, default=0)
    options = parser.parse_args()
    elf = options.elf.read_bytes()
    for seed in range(options.first, options.first + options.runs):
        try:
            print(seed, *(compare_both if options.both else compare_alone)(
                elf, seed))
        except AssertionError as error:
            print(seed, error)


if __name__ == '__main__':
    main()
