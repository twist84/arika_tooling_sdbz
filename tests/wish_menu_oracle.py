"""Compare the wish menu with the original code of the EU-beta ELF.

Runs `CMenuShenMain` (0x36E080) with the wishes that 0x3864A0 builds beside
`arika/screens/native_wish_menu.py` and `arika/screens/native_wishes.py`. Every
sprite, text and sound of each frame is compared, then what the granted wish
did to the card and the save. The ELF is supplied locally; replaced are the
same parts as in `options_menu_oracle.py`, and the random numbers.
"""
import argparse
import copy
import random

import folders  # noqa: F401, finds the tools
import options_menu_oracle as options
from arika.screens.native_card_data import FIGHTERS
from arika.screens.native_wish_menu import c_native_wish_menu
from arika.screens.native_wishes import (
    FREES, MOST_WISHES, NEW, OPEN, SECRET, c_wish_book, c_wish_save)
from summoning_oracle import compare_commands, random_card

MENU, MENU_SIZE, BUILD, GRANT = 0x36E080, 0x1530, 0x3864A0, 0x386F20
MANAGER, START, BUSY, RESULT = 0x333EA0, 0x333EE0, 0x333FA0, 0x387140
WHITE_ROWS = 0x4E2350                   # static constructor of a colour
SAVE, NEW_SAVE, GAME = 0x5E8470, 0x32CB10, 0x32A510
# Bits of the game's flags that free a fighter (0x32A680).
FREE = {11: 0x30, 27: 0xC0, 28: 0x300, 30: 0xC00, 29: 0x3000, 26: 0xC000}
PICTURES = {0xE00200 + 0x20 * index: ('wish%d' % index, 512)
            for index in range(3)}


class c_native_wishes(options.c_native_options):
    """The original menu over a card and a save of its own."""

    def __init__(self, elf, card, save, rolls):
        options.HANDLES.update(PICTURES)
        super().__init__(elf)
        ee, self.m_rolls = self.m_ee, list(rolls)
        for address in (GAME, 0x32A5E0):
            ee.m_stubs.pop(address, None)
        nothing = lambda *_: 0
        self.m_card = self._allocate(0xA4)
        ee.write(self.m_card, card.pack())
        ee.m_stubs.update({
            0x363DB0: lambda *_: 0xF0A000,
            0x3725E0: lambda _file, index, *_: 0xE00200 + 0x20 * index,
            0x2C9AC0: lambda *_: self.m_card, 0x190450: self._random,
            0x2FBAA0: nothing, 0x2FBB60: nothing, 0x110820: nothing,
            0x2FCB30: nothing, 0x18DFB0: self._copy,
            0x1918E0: lambda one, two, size, *_: int(
                self._string(one)[:size] != self._string(two)[:size]),
            0x191208: lambda text, letter, *_: text + self._string(text).find(
                bytes([letter & 0xFF])) if bytes([letter & 0xFF]) in
                self._string(text) else 0,
            0x1110C0: lambda size, *_: self._allocate(size)})
        for handle in PICTURES:
            ee.write_int(handle, options.HANDLE_VTABLE, 4)
        ee.call(WHITE_ROWS)
        flags = ee.call(GAME) & 0xFFFFFFFF
        ee.write_int(flags, sum(FREE[fighter] for fighter in FREE
                                if fighter in save.fighters), 4)
        self.m_flags = flags
        ee.write_int(SAVE, save.bits, 4)
        ee.write(SAVE + 4, bytes(save.states))
        ee.write(SAVE + 16, bytes((save.finished, save.wishes)))
        ee.call(BUILD, self.m_card)
        self.m_wish_manager = self._allocate(0x20)
        ee.call(MANAGER, self.m_wish_manager)
        self.m_menu = self._allocate(MENU_SIZE)
        ee.call(MENU, self.m_menu)
        ee.call(START, self.m_wish_manager, self.m_menu, 0,
                floats=(0.0, 0.0))

    def _random(self, *_):
        return self.m_rolls.pop(0) << 5

    def _copy(self, target, source, size, *_):
        self.m_ee.write(target, self.m_ee.read(source, size))
        return target

    def step(self, pressed=(), second=()):
        self.m_pressed, self.m_sounds = (tuple(pressed), ()), []
        self._method(self.m_wish_manager, 0x18)
        return tuple(self.m_sounds)

    def draw(self):
        self.m_out = []
        self._method(self.m_wish_manager, 0x1C)
        return self.m_out

    def done(self):
        return not self.m_ee.call(BUSY, self.m_wish_manager)

    def card(self):
        data = bytes(self.m_ee.read(self.m_card, 0xA4))
        # A new name leaves the end of a longer old one behind its zero.
        name = data[0x0A:0x1A].split(b'\0')[0]
        return data[:0x0A] + name.ljust(0x11, b'\0') + data[0x1B:]

    def save(self):
        ee = self.m_ee
        flags = ee.word(self.m_flags)
        return (ee.word(SAVE), list(ee.read(SAVE + 4, 12)),
                *ee.read(SAVE + 16, 2),
                {fighter for fighter in FREE if flags & FREE[fighter]})

    def result(self):
        """The lines that Shenron says about the granted wish."""
        text = self.m_ee.call(RESULT) & 0xFFFFFFFF
        return tuple(self._string(text + 2 + 100 * line).decode('cp932')
                     for line in range(self.m_ee.read(text + 1, 1)[0]))


def pack_save(save):
    return (save.bits, save.states, save.finished, save.wishes,
            save.fighters & set(FREE))


class c_guide:
    """Presses that lead to one wish, for `frames` frames."""

    def __init__(self, kind, genre, row, frames=1500):
        self.m_goal, self.m_frames = (genre, row), frames
        self.m_kind, self.m_rest = kind, 0

    def __len__(self):
        return self.m_frames

    def __call__(self, menu):
        self.m_rest = (self.m_rest + 1) % 4
        if self.m_rest:
            return ()
        if menu.m_step == menu.KIND:
            return (('confirm',) if menu.m_kinds.m_choice == self.m_kind
                    else ('down',))
        if menu.m_step != menu.LIST:
            return ('confirm',)
        page, (genre, row) = menu.m_list, self.m_goal
        return ('right',) if page.m_genre != genre else (
            ('down',) if page.m_row != row else ('confirm',))


def compare_wishes(elf, card, save, rolls, presses):
    """Feed the same buttons to both; returns (the result, frames).

    `presses` are the buttons of each frame, or a `c_guide`.
    """
    native = c_native_wishes(elf, card, save, rolls)
    card, save, rolls = copy.deepcopy(card), copy.deepcopy(save), list(rolls)
    book = c_wish_book(card, save, lambda count: rolls.pop(0) % count)
    model = c_native_wish_menu(book)
    for frame in range(len(presses)):
        pressed = presses(model) if callable(presses) else presses[frame]
        where = 'frame %d after %s' % (frame, pressed)
        sounds = native.step(pressed), model.step(pressed)
        if sounds[0] != sounds[1]:
            raise AssertionError('ELF divergence in sounds, %s: %r != %r' % (
                (where,) + sounds))
        compare_commands(native.draw(), model.draw(), where)
        if model.done():
            said = book.grant(model.m_wish)
            native.step()
            if not native.done():
                raise AssertionError('the original goes on, ' + where)
            for name, pair in (
                    ('the words', (native.result(), said)),
                    ('the save', (native.save(), pack_save(save))),
                    ('the card', (native.card(), card.pack()))):
                if pair[0] != pair[1]:
                    raise AssertionError('ELF divergence in %s of %r:\n %r\n '
                                         '%r' % ((name, said) + pair))
            return said, frame + 1
    return None, len(presses)


def random_case(seed):
    """A card, a save and random numbers."""
    chooser = random.Random(seed)
    card = random_card(chooser)
    card.wins, card.losses = chooser.randrange(80), chooser.randrange(60)
    card.taken = chooser.randrange(2)
    card.record = chooser.random() < 0.5
    card.colors = 3 | chooser.randrange(1 << 10)
    card.power = chooser.choice((900, 250000, 1000000, 1500000, 6000000))
    card.marks = 4 * chooser.randrange(32)
    card.finish = chooser.randrange(2)
    states = lambda count: [chooser.choice((OPEN, OPEN, 1, NEW, 3, SECRET))
                            for _ in range(count)]
    if chooser.random() < 0.7:
        card.wishes = bytes(states(19))
    save = c_wish_save()
    save.wishes = chooser.choice((0, 1, 2, 7, 9, 12, MOST_WISHES))
    save.finished = chooser.choice((0, 5))
    save.bits = chooser.randrange(0x800)
    if chooser.random() < 0.7:
        save.states = states(12)
    save.fighters |= {fighter for fighter in (*FREES, 26)
                      if chooser.random() < 0.5}
    return chooser, card, save, [chooser.randrange(1000) for _ in range(200)]


def random_presses(chooser, frames):
    presses = [()] * 95 + [('down',)] * chooser.randrange(2)
    while len(presses) < frames:
        presses += [()] * chooser.choice((0, 1, 3, 12, 40))
        presses.append((chooser.choice((
            'down', 'down', 'down', 'up', 'left', 'right', 'right', 'confirm',
            'confirm', 'cancel')),))
    return presses[:frames]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('elf', help='EU beta SLES_541.61')
    parser.add_argument('--first', type=int, default=0)
    parser.add_argument('--runs', type=int, default=6)
    parser.add_argument('--frames', type=int, default=1200)
    arguments = parser.parse_args()
    with open(arguments.elf, 'rb') as stream:
        elf = stream.read()
    for seed in range(arguments.first, arguments.first + arguments.runs):
        chooser, card, save, rolls = random_case(seed)
        print(seed, FIGHTERS[card.fighter], *compare_wishes(
            elf, card, save, rolls,
            random_presses(chooser, arguments.frames)), flush=True)


if __name__ == '__main__':
    main()
