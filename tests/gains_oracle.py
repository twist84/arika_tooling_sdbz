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
from arika.screens.native_gains import (
    c_card_results, c_gains, c_survivor_results, gains_of_two)
from arika.screens.native_results import c_versus_results
from arika.fight.rewards import (
    c_record, c_stake, reward, reward_survivor)
from arika.fight.native_survivor_data import FIGHTERS, LAST
from arika.fight.survivor import STRONG, c_challenger, c_survivor, c_wheel
from native_app_oracle import (
    FADE_STATE, FADE_VALUE, PLAYER_SIZE, PLAYERS, PRESS_MASKS)
from options_menu_oracle import BUTTONS, FONT_VTABLE
from results_oracle import (
    DRAWS, VERSUS, VERSUS_SIZE, WINS_OF, c_native_versus)
from rewards_oracle import SURVIVORS, WINNER, c_dice, c_native_rewards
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


class c_native_survivor(c_native_gains):
    """App 36, and the heading that app 34 draws."""

    APP, APP_SIZE, HEADING, HEADING_SIZE = 0x40F1A0, 0x940, 0x40ECA0, 0x1E0

    def __init__(self, elf, cards, record, place, won, final, beaten, seed):
        """`place` is the number of the match, from 0."""
        self.m_place = place
        super().__init__(elf, cards, [record, c_record()], int(not won),
                         'survivor', None, seed)
        ee = self.m_ee
        for start in 0x4E17C0, 0x4E17E0:        # numbers of both screens
            ee.call(start)

        def before():
            ee.write_int(PLAYERS, 1, 1)
            ee.write_int(PLAYERS + 3, place + won, 1)
            ee.write_int(LAST_PLACE, 10, 1)
            ee.write_int(WINNER, int(not won), 1)
            run = ee.call(SURVIVORS, 0)
            ee.write_int(run + 0x54, place, 4)
            ee.write(run + 0x60, bytes(beaten) + bytes(10 - len(beaten)))
            if place == 8 and won and not final:
                ee.write_int(run + 0x58, 1, 4)  # the last one is taken on
            self.in_sight()
        self.m_heading = self.allocate(self.HEADING_SIZE, 0)
        ee.m_stubs.update({
            0x3F5520: lambda *_: place + won if won else place + 1,
            0x4030F0: lambda *_: 0, 0x4031E0: lambda *_: 0,
            0x403350: lambda *_: 1, 0x403480: lambda *_: 0})
        self.begin(self.APP, self.APP_SIZE, 0, before)
        ee.call(0x40E7A0, self.m_heading)
        ee.write_int(self.m_heading + 0x1D1, int(final), 1)
        ee.call(self.HEADING, self.m_heading)

    def run(self):
        self.m_ee.write_int(PLAYERS + 3, self.m_place, 1)
        self.m_ee.write_int(LAST_PLACE, 10, 1)
        super().run()

    def _picture(self, file, index, *_):
        return super()._picture(file, index) if index in (0, 22, 26) else (
            self.image('face %d' % index, 64, 64))

    def draw(self):
        self.m_out = []
        self.m_ee.call(0x34DA30, self.m_heading + 0x30)
        self.method(0x50)
        return self.m_out


class c_native_wheel(c_native_survivor):
    """App 37, for somebody with these points."""

    APP, APP_SIZE, WHEEL = 0x40FB70, 0x890, 0x30
    NAMES = {1: 'wheel', 2: 'prizes', 22: 'balls', 23: 'ball light'}

    def __init__(self, elf, cards, place, points, seed):
        self.m_points = points
        super().__init__(elf, cards, c_record(), place, True, False, (),
                         seed)

    def _picture(self, _file, index, *_):
        return self.image(self.NAMES[index], 256, 256) if (
            index in self.NAMES) else super()._picture(_file, index)

    def in_sight(self):
        self.m_ee.write_int(
            self.m_ee.call(SURVIVORS, 0) + 0x48, self.m_points, 4)
        for place in STRONG:
            self.m_ee.write_int(PLAYERS + 0x18 + place, 0x80, 1)
        super().in_sight()
        self.m_dice = c_dice(self.m_seed)

    def drawn(self):
        """What it stands on, and the prizes of all seven."""
        word = self.m_ee.word
        at = self.m_app + self.WHEEL + 0x6D0
        return word(at), [word(at + 4 + 4 * ball) for ball in range(7)]

    def draw(self):
        self.m_out = []
        self.method(0x50)
        return self.m_out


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


def compare_survivor(elf, seed, frames=900):
    """One match of a run; returns how long it took and what was said."""
    chooser = random.Random(seed)
    cards = [random_card(chooser) for _player in range(2)]
    for card in cards:
        card.level = max(1, card.level)
        card.wins, card.losses = chooser.randrange(60), chooser.randrange(60)
        if card.level < 5:
            card.points = min(card.points, card.needed() - 1)
    cards[1].balls = 0
    place, won = chooser.choice((0, 2, 4, 6, 7, 8, 8, 9, 9, 9)), (
        chooser.random() < 0.6)
    beaten = chooser.sample(FIGHTERS, min(9, place + won)) + [
        chooser.choice(LAST)] * (place == 9 and won)
    final = not won or place == 9 or place == 8 and chooser.random() < 0.5
    record = c_record(place, 0, chooser.randrange(2), chooser.randrange(2))
    native = c_native_survivor(elf, cards, copy.copy(record), place, won,
                               final, beaten, seed)
    before, stake = copy.copy(cards[0]), c_stake.of(cards[0])
    got = reward_survivor(cards[0], cards[1], record, won, stake, place == 9,
                          c_dice(seed))
    before.points, before.rank = got.points, got.rank
    model = c_survivor_results(c_gains(before, got), place + 1, won, final,
                               beaten)
    often = chooser.choice((0, 0.01, 0.05))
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
            return frame + 1, model.m_final and model.m_faces.m_text
        compare_commands(native.draw(), model.draw(), where)
    raise AssertionError('it does not end')


class c_shifted_dice(c_dice):
    def randrange(self, most):
        return (self.next() >> 5) % most


def compare_wheel(elf, seed, frames=2400):
    """The bonus roulette of Z Survivor, and when somebody stops it."""
    chooser = random.Random(seed)
    cards = [random_card(chooser) for _player in range(2)]
    place, points = chooser.randrange(9), chooser.randrange(500)
    native = c_native_wheel(elf, cards, place, points, seed)
    run = c_survivor(1, chooser=chooser)
    run.m_place, run.m_points = place + 1, points
    run.m_chooser = c_shifted_dice(seed)
    model = c_wheel(run)
    if (model.m_chosen, model.m_prizes) != native.drawn():
        raise AssertionError('ELF divergence in the prizes of %d: %r' % (
            seed, (native.drawn(), model.m_chosen, model.m_prizes)))
    press = chooser.choice((60, 300, 412, 413, 900, None))
    for frame in range(frames):
        pressed = ('confirm',) if frame == press else ()
        where = 'frame %d of %d' % (frame, seed)
        sounds = tuple(native.step(pressed)), model.step(pressed)
        if sounds[0] != sounds[1]:
            raise AssertionError('ELF divergence in sounds, %s: %r != %r' % (
                (where,) + sounds))
        if abs(native.fade() - model.fade()) > 1e-4 or (
                native.m_ended != (model.m_result is not None)):
            raise AssertionError('ELF divergence, %s: %r' % (where, (
                native.fade(), model.fade(), native.m_ended,
                model.m_result)))
        if native.m_ended:
            return frame + 1
        compare_commands(native.draw(), model.draw(), where)
    raise AssertionError('it does not end')


class c_native_challenge(c_native_survivor):
    """App 35, after the ninth of a run."""

    APP, APP_SIZE = 0x40ED40, 0x640
    NAMES = {1: 'wheel', 25: 'encounter'}

    def __init__(self, elf, cards, number, seed):
        self.m_number = number
        super().__init__(elf, cards, c_record(), 8, True, False, (), seed)

    def _picture(self, _file, index, *_):
        return self.image(self.NAMES.get(
            index, 'shadow %d' % self.m_number), 256, 256)

    def in_sight(self):
        super().in_sight()
        opened = {}
        self.m_ee.write_int(self.m_ee.call(SURVIVORS, 0) + 0x58, 0, 4)
        self.m_ee.call(0x4E1E24)                # the place of the heading
        self.m_ee.m_stubs.update({
            0x2FB9B0: lambda this, *_: this, 0x2FB8C0: lambda *_: 1,
            0x2FB850: lambda this, name, *_: opened.update({
                this: self.image(self.string(name).decode(), 256, 256)}),
            0x2FB960: lambda this, *_: opened.get(this, this)})

    def draw(self):
        self.m_out = []
        self.method(0x50)
        return self.m_out


def compare_challenge(elf, seed, frames=400):
    """Is the last one taken on? Returns how long that took."""
    chooser = random.Random(seed)
    run = c_survivor(1, chooser=chooser)
    run.m_place = 9
    native = c_native_challenge(
        elf, [random_card(chooser) for _player in range(2)],
        run.m_opponents[9], seed)
    model = c_challenger(run)
    for frame in range(frames):
        pressed = (chooser.choice(('confirm', 'cancel', 'down', 'up')),) if (
            chooser.random() < 0.15) else ()
        where = 'frame %d of %d after %s' % (frame, seed, pressed)
        seen = [(tuple(one.step(pressed)), ended()) for one, ended in (
            (native, lambda: native.m_ended),
            (model, lambda: model.m_result is not None))]
        if seen[0] != seen[1]:
            raise AssertionError('ELF divergence, %s: %r' % (where, seen))
        if native.m_ended:
            taken = native.m_ee.word(native.m_ee.call(SURVIVORS, 0) + 0x58)
            if bool(taken) != model.m_result:
                raise AssertionError('ELF divergence in the answer of %d: '
                                     '%r' % (seed, taken))
            return frame + 1, model.m_result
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
