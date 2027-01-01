"""Compare the Customize model with app 45 of the EU-beta ELF.

Runs the original code through `native_app_oracle.py` beside
`arika/screens/native_customize.py` and compares sounds, the fade, every sprite
and text of each frame, the cards in both saves, and where the screen leads.
"""
import argparse
import copy
import random

import folders  # noqa: F401, finds the tools
from arika.screens.native_card_data import RANK_POINTS
from arika.screens.native_customize import c_native_customize_screen
from arika.screens.native_customize_change import c_change_screen
from arika.screens.native_select_data import FIGHTERS, LOCKED
from arika.screens.native_skill_tree import c_skill_tree, learn
from native_app_oracle import CARDS, CARD_SIZE, c_native_app
from select_oracle import (
    DEFAULT_OPTIONS, FIGHTERS_3D, FIRST_PLAYER, NO_MODEL, QUIET, RESET_PLAYERS,
    SET_OPTIONS, UNLOCKED)
from summoning_oracle import (
    CLOSE_DIALOG, DIALOG_DONE as LOADED, DIALOG_VTABLE as LOAD_VTABLE,
    DRAW_DIALOG as DRAW_LOAD, NEW_SAVE, NEXT_APP, OPEN_DIALOG, TEXTS,
    compare_commands, random_card)

APP, APP_SIZE, SAVE_SIZE = 0x409930, 0x80, 4924
NAME, NAME_END, SERIAL = 0x0A, 0x1A, 0x8B       # places in a card
MAKE_DIALOG, SET_DIALOG, ASK_DIALOG, DRAW_DIALOG, END_DIALOG = (
    0x411FA0, 0x410F30, 0x412140, 0x411180, 0x411190)
DIALOG_VTABLE, DIALOG_DONE = 1024, 0xF0D000
BACKGROUND, STAGE_READY, SOUNDS_READY = 0x3FA070, 0x3F14D0, 0x354400
CLOCK, MANAGER = 0x1BF1F0, 0x199C60
SHOW_FIGHTER, MOVE_FIGHTER = 0x40D8A0, 0x40D8E0    # the 3D fighter
FIGHTER_AT_REST, FIGHTER_GONE = 0x3ED110, 0x3EEC00
# The 3D fighter of the screen that changes a card, and its files.
FIGHTER_PARTS = 0x3ECE90, 0x2D49D0
SAVE_ALL, SAVED_ALL, CLOSE_SAVE_ALL, DRAW_SAVE_ALL = (
    0x4031E0, 0x403350, 0x403490, 0x403480)
MUSIC = 0x2FBAA0                            # number 37 for a new skill
LONG_SOUND = 0x2FC840                       # one that can be stopped
MAKE_SAVE_ALL, MAKE_LOAD = 0x403110, 0x404480


class c_native_customize(c_native_app):
    """The original screens with the given cards in the two saves."""

    def __init__(self, elf, cards=(), others=(),
                 fighters=FIGHTERS - LOCKED):
        super().__init__(elf)
        ee = self.m_ee
        self.m_next, self.m_dialog = None, None
        self.m_read = False         # whether the last dialog read a save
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
            **{address: nothing for address in FIGHTER_PARTS},
            MUSIC: nothing,
            LONG_SOUND: lambda bank, number, *_: self.m_sounds.append(
                (bank, number)),
            MAKE_SAVE_ALL: lambda address, *_: address,
            MAKE_LOAD: self._load_dialog,
            SAVE_ALL: self._save_all, CLOSE_SAVE_ALL: nothing,
            SAVED_ALL: lambda *_: int(self.m_dialog is None),
            DRAW_SAVE_ALL: nothing, OPEN_DIALOG: self._load,
            LOADED: self._loaded, CLOSE_DIALOG: nothing, DRAW_LOAD: nothing,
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

    def _load_dialog(self, address, *_):
        table = self.allocate(16)
        self.m_ee.write_int(table + 8, 0x111020, 4)
        self.m_ee.write_int(address + LOAD_VTABLE, table, 4)
        return address

    def _load(self, *_):
        self.m_dialog = 'load'

    def _loaded(self, _dialog, answer, *_):
        if self.m_dialog is not None:
            return 0
        self.m_ee.write_int(answer, int(self.m_read), 1)
        return 1

    def _save_all(self, _dialog, _player, changed, *_):
        self.m_dialog = 'all %d' % self.m_ee.read(changed & 0xFFFFFFFF, 1)[0]

    def saves(self):
        """The bytes of every valid card."""
        found = []
        for save in range(2):
            for index in range(30):
                data = self.m_ee.read(
                    CARDS + 4 + SAVE_SIZE * save + CARD_SIZE * index, CARD_SIZE)
                if data[4] & 4:
                    found.append((save, index, data))
        return comparable(found)


def comparable(cards):
    """Leave out what says nothing: the sixteen digits that are drawn at
    random, and old letters behind the end of a shorter name."""
    for _save, _index, data in cards:
        if max(data[SERIAL:SERIAL + 16]) > 9:
            raise AssertionError('a serial number that has no digits')
    return [(save, index, data[:NAME], data[NAME:NAME_END].split(b'\0')[0],
             data[NAME_END:SERIAL], data[SERIAL + 16:])
            for save, index, data in cards]


def model_saves(model):
    return comparable([(save, index, card.pack())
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


class c_guide:
    """Presses that go through every line of a card's menu.

    It looks at the model to move the pointer to the line it wants, and
    presses at random in the screens behind. Both sides get the same presses.
    """

    def __init__(self, chooser, lines=range(6)):
        self.m_chooser, self.m_lines = chooser, tuple(lines)
        self.m_line, self.m_rest = None, 0

    def __call__(self, model):
        chooser, screen = self.m_chooser, model.m_screen
        self.m_rest -= 1
        if self.m_rest > 0:
            return ()
        self.m_rest = chooser.choice((2, 5, 12, 30))
        if not isinstance(screen, c_change_screen):
            return ('confirm',)
        if (screen.m_stage, screen.m_part) == (screen.CONTENTS, 2):
            message = screen.m_message
            if message.m_state != message.WAITING:
                return ()
            if self.m_line is None:
                self.m_line = chooser.choice(self.m_lines)
            if message.m_choice != self.m_line:
                return ('down' if message.m_choice < self.m_line else 'up',)
            dim = message.m_marks.get(1 + self.m_line)
            self.m_line = None
            return ('cancel',) if dim and chooser.random() < 0.4 else (
                'confirm',)
        self.m_line = None
        return (chooser.choice(
            ('confirm',) * 9 + ('left', 'right', 'up', 'down') * 2 +
            ('cancel',) * 2 + ('select',) * (chooser.random() < 0.3)),)


def compare_customize(elf, presses, cards=(), others=(),
                      fighters=FIGHTERS - LOCKED, frames=0):
    """Feed the same buttons to both; returns (result, frames, commands).

    `presses` are the buttons of each frame, or a `c_guide` for `frames`.
    """
    native = c_native_customize(elf, cards, others, fighters)
    model = c_native_customize_screen(
        copy.deepcopy(list(cards)), copy.deepcopy(list(others)),
        fighters=fighters)
    commands, dialogs = 0, 0
    for frame in range(frames or len(presses)):
        pressed = presses(model) if callable(presses) else presses[frame]
        where = 'frame %d after %s' % (frame, sorted(pressed))
        sounds = native.step(pressed), model.step(pressed)
        if sounds[0] != sounds[1]:
            raise AssertionError('ELF divergence in sounds, %s: %r != %r' % (
                (where,) + sounds))
        if abs(native.fade() - model.fade()) > 1e-4:
            raise AssertionError('ELF divergence in the fade, %s: %r != %r' % (
                where, native.fade(), model.fade()))
        if native.m_next != model.m_result:
            raise AssertionError('ELF divergence in the end, %s: %r != %r' % (
                where, native.m_next, model.m_result))
        asked = next((number if name == 'save' else
                      'load' if name == 'load' else 'all %d' % number
                      for name, number in model.m_events), None)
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
            if asked == 'load':
                native.m_read = dialogs % 2 == 1
                model.loaded(copy.deepcopy(model.saves())
                             if native.m_read else None)
            else:
                model.saved()
        if model.m_result:
            return model.m_result, frame + 1, commands, dialogs
    return None, frame + 1, commands, dialogs


def trained_card(chooser):
    """A card that learned its skills the way the game teaches them."""
    card = random_card(chooser)
    card.level, card.extra, card.path = 1, 0, bytes(40)
    card.own_skills = card.other_skill = 0
    card.second_skills = card.third_skills = 0
    for _ in range(chooser.choice((0, 1, 2, 3, 4, 5, 6, 7, 8, 8, 8))):
        tree = c_skill_tree(card.fighter, card.path)
        tree.advance(RANK_POINTS, card.extra, 0)
        if not tree.m_options:
            break
        if len(tree.m_options) > 1:
            tree.choose(chooser.randrange(len(tree.m_options)))
            tree.take()
        card.path = bytes(tree.m_path)
        learn(card, tree.option())
    card.rank = chooser.choice((0, 0, 1, 2))
    card.points = chooser.choice((0, chooser.randrange(1800), 1800))
    card.colors = 1 << chooser.randrange(8) | chooser.randrange(1024)
    card.record = chooser.random() < 0.5
    card.wins, card.losses = chooser.randrange(99), chooser.randrange(1200)
    return card


def random_run(elf, seed, frames, first=(), trained=False):
    """Random cards and presses; `first` are presses that lead somewhere."""
    chooser = random.Random(seed)
    make = trained_card if trained else random_card
    saves = [[make(chooser) for _ in range(chooser.randrange(most))]
             for most in (6, 3)]
    return compare_customize(
        elf, list(first) + random_pads(chooser, frames), *saves,
        fighters=FIGHTERS - (LOCKED if seed & 4 else frozenset()))


def guided_run(elf, seed, frames, lines=range(6)):
    """Change trained cards; `lines` of their menu are chosen from."""
    chooser = random.Random(seed)
    saves = [[trained_card(chooser) for _ in range(count)]
             for count in (4, 2)]
    return compare_customize(elf, c_guide(chooser, lines), *saves,
                             frames=frames)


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
    parser.add_argument('--line', type=int, choices=range(3),
                        help='open this line of the menu first')
    parser.add_argument('--guided', action='store_true',
                        help='go through the menu of the first line')
    arguments = parser.parse_args()
    with open(arguments.elf, 'rb') as stream:
        elf = stream.read()
    first = () if arguments.line is None else presses_to(arguments.line)
    for seed in range(arguments.first, arguments.first + arguments.runs):
        print(seed, *(
            guided_run(elf, seed, arguments.frames) if arguments.guided else
            random_run(elf, seed, arguments.frames, first,
                       arguments.line == 0)), flush=True)


if __name__ == '__main__':
    main()
