"""Compare the Customize model with app 45 of the EU-beta ELF.

Runs the original code through `native_app_oracle.py` beside
`arika_native_customize.py` and compares sounds, the fade, every sprite and
text of each frame, the cards in both saves, and where the screen leads. A run
ends early at the first line of the menu, which the model does not have.
"""
import argparse
import copy
import random

from arika_native_customize import c_native_customize_screen
from arika_native_select_data import FIGHTERS, LOCKED
from native_app_oracle import CARDS, CARD_SIZE, c_native_app
from select_oracle import (
    DEFAULT_OPTIONS, FIGHTERS_3D, FIRST_PLAYER, NO_MODEL, QUIET, RESET_PLAYERS,
    SET_OPTIONS, UNLOCKED)
from summoning_oracle import (
    NEW_SAVE, NEXT_APP, TEXTS, compare_commands, random_card)

APP, APP_SIZE, SAVE_SIZE, SERIAL = 0x409930, 0x80, 4924, 0x8B
MAKE_DIALOG, SET_DIALOG, ASK_DIALOG, DRAW_DIALOG, END_DIALOG = (
    0x411FA0, 0x410F30, 0x412140, 0x411180, 0x411190)
DIALOG_VTABLE, DIALOG_DONE = 1024, 0xF0D000
BACKGROUND, STAGE_READY, SOUNDS_READY = 0x3FA070, 0x3F14D0, 0x354400
CLOCK, MANAGER = 0x1BF1F0, 0x199C60
SHOW_FIGHTER, MOVE_FIGHTER = 0x40D8A0, 0x40D8E0    # the 3D fighter
FIGHTER_AT_REST, FIGHTER_GONE = 0x3ED110, 0x3EEC00


class c_native_customize(c_native_app):
    """The original screens with the given cards in the two saves."""

    def __init__(self, elf, cards=(), others=(),
                 fighters=FIGHTERS - LOCKED):
        super().__init__(elf)
        ee = self.m_ee
        self.m_next, self.m_dialog = None, None
        objects = {name: self.allocate(256, 0) for name in ('clock', 'manager')}
        ee.write_int(objects['manager'], 0xF0E000, 4)
        ee.write_int(0xF0E000 + 36, 0xF0E100, 4)
        nothing = lambda *_: 0
        ee.m_stubs.update({
            **{address: nothing for address in QUIET},
            0xF0E100: nothing, 0x3543B0: nothing, 0x3EF050: nothing,
            0x3FA7F0: nothing, 0x3FA290: nothing,
            SHOW_FIGHTER: nothing, MOVE_FIGHTER: nothing, 0x3EEAE0: nothing,
            0x2D4A70: nothing,
            FIGHTER_AT_REST: lambda *_: 1, FIGHTER_GONE: lambda *_: 1,
            CLOCK: lambda *_: objects['clock'],
            MANAGER: lambda *_: objects['manager'],
            BACKGROUND: lambda *_: 0xF0B000, STAGE_READY: lambda *_: 1,
            SOUNDS_READY: lambda *_: 1,
            NEXT_APP: lambda _app, number, *_: setattr(
                self, 'm_next', {0x2A: 'menu'}[number]),
            UNLOCKED: lambda _save, fighter, *_: int(fighter in fighters),
            NO_MODEL: lambda *_: -1, FIGHTERS_3D: lambda *_: 0xF0A000,
            MAKE_DIALOG: self._dialog, SET_DIALOG: nothing,
            ASK_DIALOG: self._ask, DRAW_DIALOG: nothing, END_DIALOG: nothing,
            DIALOG_DONE: lambda *_: int(self.m_dialog is None),
        })
        ee.call(TEXTS)
        ee.call(NEW_SAVE)
        ee.call(SET_OPTIONS, ee.call(DEFAULT_OPTIONS))
        for save, held in enumerate((cards, others)):
            for index, card in enumerate(held):
                ee.write(CARDS + 4 + SAVE_SIZE * save + CARD_SIZE * index,
                         card.pack())

        def before():
            ee.call(RESET_PLAYERS)
            ee.call(FIRST_PLAYER, 0, 0)
        self.begin(APP, APP_SIZE, 0, before)

    def _dialog(self, address, *_):
        """A dialog object whose destructor does nothing."""
        table = self.allocate(32)
        self.m_ee.write_int(table + 8, DIALOG_DONE, 4)
        self.m_ee.write_int(table + 16, 0x111020, 4)
        self.m_ee.write_int(address + DIALOG_VTABLE, table, 4)
        return address

    def _ask(self, _dialog, save, *_):
        self.m_dialog = save & 0xFF

    def saves(self):
        """The bytes of every valid card."""
        found = []
        for save in range(2):
            for index in range(30):
                data = self.m_ee.read(
                    CARDS + 4 + SAVE_SIZE * save + CARD_SIZE * index, CARD_SIZE)
                if data[4] & 4:
                    found.append((save, index, data))
        return without_serials(found)


def without_serials(cards):
    """Leave out the sixteen digits that are drawn at random."""
    for _save, _index, data in cards:
        if max(data[SERIAL:SERIAL + 16]) > 9:
            raise AssertionError('a serial number that has no digits')
    return [(save, index, data[:SERIAL] + data[SERIAL + 16:])
            for save, index, data in cards]


def model_saves(model):
    return without_serials([(save, index, card.pack())
                            for save, cards in enumerate(model.m_saves)
                            for index, card in enumerate(cards)])


def random_pads(chooser, frames, leave=0.03):
    """Presses with rests in between."""
    presses = [()] * 30
    while len(presses) < frames:
        kind = chooser.random()
        if kind < leave:
            presses.append(('cancel',))
        elif kind < 0.35:
            presses.append(('confirm',))
        elif kind < 0.93:
            presses.append((chooser.choice(('left', 'right', 'up', 'down')),))
        else:
            presses.append(tuple(chooser.sample(
                ('left', 'right', 'up', 'down', 'confirm', 'cancel', 'select',
                 'start'), 2)))
        presses += [()] * chooser.choice((0, 1, 7, 20, 45))
    return presses[:frames]


def compare_customize(elf, presses, cards=(), others=(),
                      fighters=FIGHTERS - LOCKED):
    """Feed the same buttons to both; returns (result, frames, commands)."""
    native = c_native_customize(elf, cards, others, fighters)
    model = c_native_customize_screen(
        copy.deepcopy(list(cards)), copy.deepcopy(list(others)),
        fighters=fighters)
    commands, dialogs = 0, 0
    for frame, pressed in enumerate(presses):
        where = 'frame %d after %s' % (frame, sorted(pressed))
        answer = model.step(pressed)
        if any(name == 'missing' for name, _line in model.m_events):
            return 'missing', frame, commands, dialogs
        sounds = native.step(pressed), answer
        if sounds[0] != sounds[1]:
            raise AssertionError('ELF divergence in sounds, %s: %r != %r' % (
                (where,) + sounds))
        if abs(native.fade() - model.fade()) > 1e-4:
            raise AssertionError('ELF divergence in the fade, %s: %r != %r' % (
                where, native.fade(), model.fade()))
        if native.m_next != model.m_result:
            raise AssertionError('ELF divergence in the end, %s: %r != %r' % (
                where, native.m_next, model.m_result))
        asked = next((number for name, number in model.m_events
                      if name == 'save'), None)
        if native.m_dialog != asked:
            raise AssertionError('ELF divergence in the dialog, %s: %r != %r' % (
                where, native.m_dialog, asked))
        if native.saves() != model_saves(model):
            raise AssertionError('ELF divergence in the cards, ' + where)
        lists = native.draw(), model.draw()
        compare_commands(*lists, where)
        commands += len(lists[0])
        if asked is not None:
            dialogs += 1
            native.m_dialog = None
            model.saved()
        if model.m_result:
            return model.m_result, frame + 1, commands, dialogs
    return None, len(presses), commands, dialogs


def random_run(elf, seed, frames, first=()):
    """Random cards and presses; `first` are presses that lead somewhere."""
    chooser = random.Random(seed)
    saves = [[random_card(chooser) for _ in range(chooser.randrange(most))]
             for most in (6, 3)]
    return compare_customize(
        elf, list(first) + random_pads(chooser, frames), *saves,
        fighters=FIGHTERS - (LOCKED if seed & 4 else frozenset()))


def presses_to(line):
    """The presses that open one line of the first menu."""
    return ([()] * 40 + [('down',), ()] * line + [()] * 5 + [('confirm',)])


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('elf', help='EU beta SLES_541.61')
    parser.add_argument('--first', type=int, default=0, help='first seed')
    parser.add_argument('--runs', type=int, default=6)
    parser.add_argument('--frames', type=int, default=500)
    parser.add_argument('--line', type=int, choices=(1, 2),
                        help='open this line of the menu first')
    arguments = parser.parse_args()
    with open(arguments.elf, 'rb') as stream:
        elf = stream.read()
    first = () if arguments.line is None else presses_to(arguments.line)
    for seed in range(arguments.first, arguments.first + arguments.runs):
        print(seed, *random_run(elf, seed, arguments.frames, first), flush=True)


if __name__ == '__main__':
    main()
