"""Compare the character select model with app 11 of the EU-beta ELF.

Runs the original code through `native_app_oracle.py` beside
`arika/screens/native_select.py` and compares sounds, the fade, every sprite
and text of each frame, and where the screen leads.
"""
import argparse
import copy
import random
import struct

import folders  # noqa: F401, finds the tools
from arika.screens.native_cards import CARDS_PER_SAVE
from arika.screens.native_select import (
    ORIGINAL, TRAINING, VERSUS, Z_SURVIVOR, c_native_select_screen)
from arika.screens.native_select_data import FIGHTERS, LOCKED
from native_app_oracle import CARDS, CARD_SIZE, c_native_app
from summoning_oracle import (
    CLOSE_DIALOG, DIALOG_DONE, DRAW_DIALOG, NEW_SAVE, NEXT_APP, OPEN_DIALOG,
    TEXTS, compare_commands, random_card)

APP, APP_SIZE = 0x3FAEF0, 0x80
RESET_PLAYERS, FIRST_PLAYER, SECOND_PLAYER = 0x3EAF70, 0x3EB040, 0x3EB2C0
SET_OPTIONS, DEFAULT_OPTIONS = 0x2AFDB0, 0x2AFE70
MODE, UNLOCKED = 0x32A5E0, 0x32A680
SOUND_BANK, STANDS, SCREEN = 0x2E4B30, 0x621730, 0x4FE500
STAND_UP = 0xF0D000                     # +164 of a fighter, by itself
SAVE_SIZE = 4924
RESULTS = {12: 'ladder', 13: 'stage'}
# Voices, and what the matches keep.
SILENT = (0x2E52D0, 0x2E5350, 0x2E54F0, 0x2E5560, 0x2FC320, 0x1E60A0,
          0x1ED9E0, 0x1EDB00, 0x1ECD30, 0x1ECE50, 0x1F5A60, 0x1F5B10, 0x22CB50,
          0x22CCE0)
# The 3D fighters behind the grid, for the screens that have none here.
FIGHTERS_3D, NO_MODEL = 0x3ECDA0, 0x3EF080
QUIET = SILENT + (0x3ECF30, 0x3ECF70, 0x3ED110, 0x3ED3F0, 0x3ED440, 0x3ED480,
                  0x3EF0D0, 0x1D3D70)


class c_native_select(c_native_app):
    """The original screen in one mode, with the given cards in the save."""

    def __init__(self, elf, mode=ORIGINAL, cards=(), second=False,
                 fighters=FIGHTERS - LOCKED, player=0, others=()):
        super().__init__(elf)
        ee = self.m_ee
        self.m_next = None
        self.m_dialog = self.m_changed = False
        ee.m_stubs.update({
            OPEN_DIALOG: self._open_dialog, DIALOG_DONE: self._dialog_done,
            CLOSE_DIALOG: lambda *_: 0, DRAW_DIALOG: lambda *_: 0,
            NEXT_APP: lambda _app, number, *_: setattr(
                self, 'm_next', RESULTS[number]),
            MODE: lambda *_: mode,
            UNLOCKED: lambda _save, fighter, *_: int(fighter in fighters),
            SOUND_BANK: lambda *_: 0xF0B000, **self._fighters(),
            **{address: lambda *_: 0 for address in SILENT}})
        ee.call(TEXTS)
        ee.call(NEW_SAVE)
        ee.call(SET_OPTIONS, ee.call(DEFAULT_OPTIONS))
        for save, held in enumerate((cards, others)):
            self._put(save, held)

        def before():
            ee.call(RESET_PLAYERS)
            ee.call(FIRST_PLAYER, player, 0)
            if second:
                ee.call(SECOND_PLAYER)
        self.begin(APP, APP_SIZE, player, before)

    def _fighters(self):
        """The 3D fighters: as numbers, whose files are read at once."""
        ee, nothing, self.m_there = self.m_ee, lambda *_: 0, [0, 0]
        kind = self.allocate(0x200, 0)
        ee.write_int(kind + 164, STAND_UP, 4)
        screen = self.allocate(0x100, 0)
        ee.write_int(screen + 108, self.allocate(0x100, 0), 4)
        ee.write_int(SCREEN, screen, 4)

        def made(_all, number, player, _color, *_):
            fighter = self.allocate(0x600, 0)
            ee.write_int(fighter, kind, 4)
            ee.write_int(fighter + 0x528, number, 4)
            self.m_there[player] = fighter
            return fighter

        def gone(_all, fighter, *_):
            self.m_there = [one * (one != fighter) for one in self.m_there]
            return 0
        return {0x1D3D70: lambda _all, player, *_: self.m_there[player],
                0x1D3D00: gone, 0x1D39A0: made, 0x1D3BA0: nothing,
                0x1D3C90: nothing, 0x1E7F90: nothing, 0x1EB470: nothing,
                0x1EB120: lambda *_: 1, 0x1EB150: nothing,
                0x1CB640: lambda *_: 1, STAND_UP: nothing}

    def stands(self):
        """Number, costume, state, wait, whether hidden, and who is there."""
        ee, out = self.m_ee, []
        for player, there in enumerate(self.m_there):
            place = STANDS + 16 * player
            number, color = struct.unpack('<bb', ee.read(place, 2))
            out.append((number, color, *ee.read(place + 4, 2), bool(
                ee.word(place + 8) & 16), ee.word(
                    there + 0x528) if there else 0))
        return out

    def _open_dialog(self, *_):
        self.m_dialog = True

    def _dialog_done(self, _dialog, answer, *_):
        if self.m_dialog:
            return 0
        self.m_ee.write_int(answer, int(self.m_changed), 1)
        return 1

    def _put(self, save, cards):
        first = CARDS + 4 + SAVE_SIZE * save
        self.m_ee.write(first, bytes(CARD_SIZE * CARDS_PER_SAVE))
        for index, card in enumerate(cards):
            self.m_ee.write(first + CARD_SIZE * index, card.pack())

    def loaded(self, cards=None, others=()):
        """End the dialog, with other cards in the saves if there are any."""
        self.m_dialog, self.m_changed = False, cards is not None
        if cards is not None:
            self._put(0, cards)
            self._put(1, others)

    def result(self):
        return self.m_next or ('menu' if self.m_ended else None)


def random_pads(chooser, frames, leave=0.01, load=0.0):
    """Presses of both players with rests in between."""
    def one():
        presses = [()] * chooser.randrange(28, 90)
        while len(presses) < frames:
            kind = chooser.random()
            if kind < leave:
                presses.append(('cancel',))
            elif kind < leave + load:
                presses.append(('select',))
            elif kind < 0.1:
                presses.append(('confirm',))
            elif kind < 0.8:
                name = chooser.choice(('left', 'right', 'up', 'down'))
                presses += [(name,)] * chooser.choice((1, 1, 1, 3))
            elif kind < 0.9:
                presses.append(('start',))
            else:
                presses.append(tuple(chooser.sample(
                    ('left', 'right', 'up', 'down', 'confirm', 'start'), 2)))
            presses += [()] * chooser.choice((0, 0, 1, 7, 30))
        return presses[:frames]
    return list(zip(one(), one()))


def compare_select(elf, pads, reload=(), **options):
    """Feed the same buttons to both.

    Returns the result, the frames, the drawn commands and the dialogs.
    """
    native = c_native_select(elf, **options)
    model = c_native_select_screen(**copy.deepcopy(options))
    commands = dialogs = 0
    for frame, (first, second) in enumerate(pads):
        where = 'frame %d after %s and %s' % (frame, first, second)
        sounds = native.step(first, second), model.step(first, second)
        if sounds[0] != sounds[1]:
            raise AssertionError('ELF divergence in sounds, %s: %r != %r' % (
                (where,) + sounds))
        if abs(native.fade() - model.fade()) > 1e-4:
            raise AssertionError('ELF divergence in the fade, %s: %r != %r' % (
                where, native.fade(), model.fade()))
        if native.result() != model.m_result:
            raise AssertionError('ELF divergence in the end, %s: %r != %r' % (
                where, native.result(), model.m_result))
        if model.m_result:
            return model.m_result, frame + 1, commands, dialogs
        places = [(place.m_number, place.m_color, place.m_state,
                   place.m_waits, place.m_hidden, model.m_stands.number(
                       player)) for player, place in enumerate(
                           model.m_stands.m_places)]
        if native.stands() != places:
            raise AssertionError('ELF divergence behind the grid, %s: %r != '
                                 '%r' % (where, native.stands(), places))
        lists = native.draw(), model.draw()
        compare_commands(*lists, where)
        if native.m_dialog != any(name == 'load'
                                  for name, _player in model.m_events):
            raise AssertionError('ELF divergence in the dialog, ' + where)
        if native.m_dialog:
            dialogs += 1
            saves = reload.pop(0) if reload else (None,)
            native.loaded(*saves)
            model.loaded(*copy.deepcopy(saves))
        commands += len(lists[0])
    return None, len(pads), commands, dialogs


def random_options(seed):
    chooser = random.Random(seed)
    mode = (ORIGINAL, VERSUS, TRAINING, Z_SURVIVOR)[seed % 4]
    fighters = FIGHTERS - (LOCKED if seed & 4 else frozenset())
    options = {'mode': mode, 'fighters': fighters,
               'second': mode != TRAINING and chooser.random() < 0.4,
               'player': seed >> 3 & 1}
    if mode == Z_SURVIVOR or seed & 16:
        options['cards'] = [random_card(chooser)
                            for _ in range(chooser.randrange(1, 7))]
    if seed & 128:
        options['others'] = [random_card(chooser)
                             for _ in range(chooser.randrange(1, 5))]
    if seed & 64:                   # Select, with and without other cards
        cards = lambda: [random_card(chooser)
                         for _ in range(chooser.randrange(4))]
        options['reload'] = [chooser.choice(((None,), (cards(), cards())))
                             for _ in range(3)]
        if seed & 32:
            options['cards'] = []
    return chooser, options


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('elf', help='EU beta SLES_541.61')
    parser.add_argument('--first', type=int, default=0)
    parser.add_argument('--runs', type=int, default=8)
    parser.add_argument('--frames', type=int, default=600)
    arguments = parser.parse_args()
    with open(arguments.elf, 'rb') as stream:
        elf = stream.read()
    for seed in range(arguments.first, arguments.first + arguments.runs):
        chooser, options = random_options(seed)
        print(seed, options['mode'], options['second'], options['player'],
              *compare_select(elf, random_pads(
                  chooser, arguments.frames, load=0.03 if seed & 64 else 0.0),
                  **options))


if __name__ == '__main__':
    main()
