"""Compare the boot screens with apps 5, 1, 4, 7 and 3 of the EU-beta ELF."""
import argparse
import random
import struct
from types import SimpleNamespace

import folders  # noqa: F401, finds the tools
from arika.boot.native_boot import MENU, TEXTURES, c_native_boot
from arika.boot.title_ranking import TITLE, c_title_ranking
from arika.fight.demo import TEXTURES as DEMO, c_demo_clock, c_demo_fight
from arika.screens.native_ranking import TEXTURES as RANKING
from ranking_oracle import (
    RECORDS, RECORDS_READY, SCREEN_HEIGHT, STATIC_ENTRIES, STATIC_SPRITES)
from arika.fight.survivor import (
    TEXTURES as SURVIVOR, c_congratulations)
from native_app_oracle import (
    DIRECTIONS, FADE_UPDATE, PRESS_MASKS, UNLOAD, c_native_app)
from summoning_oracle import compare_commands

CLOCK, FREE_CLOCK, MANAGER = 0x1BF1F0, 0x1BF1B0, 0x199C60
MAKE_FILE, OPEN_FILE, FILE_READY, FILE_PICTURE, CLOSE_FILE = (
    0x2FB9B0, 0x2FB850, 0x2FB8C0, 0x2FB960, 0x2FB860)
NEXT_APP, FIND_APP, LOAD_SOFDEC = 0x3DFB00, 0x3F1C40, 0x3F8780
MAKE_AUTOLOAD, START_AUTOLOAD, AUTOLOAD_DONE, END_AUTOLOAD = (
    0x405AE0, 0x405BB0, 0x405CA0, 0x405DC0)
BLINK = 0x2E4E10
SKIP_DEMO, FADE_COLOR = 0x3E0B00, 0x2C0C90
FRAME = 1.0 / 60.0
SCREENS = c_native_boot.SCREENS | {'ranking': c_title_ranking}
APPS = {'video': 0x41ECA0, 'health': 0x3FA9A0, 'logos': 0x41E620,
        'movie': 0x3E1BD0, 'title': 0x3F7150, 'ranking': 0x3E2160,
        'fight': 0x3E0DF0, 'congratulations': 0x3E33F0}
SIZES = {'video': 0xC0, 'health': 0xB0, 'logos': 0xC0, 'movie': 0x40,
         'title': 0x180, 'ranking': 0x80, 'fight': 0xC0,
         'congratulations': 0xA0}
WORLD = 0x4FF370 - 0xE70                # what holds the stage and fighters


class c_native_boot_app(c_native_app):
    """One of the apps with its files ready at once."""

    EDGES = PRESS_MASKS | DIRECTIONS

    def __init__(self, elf, name):
        super().__init__(elf)
        ee = self.m_ee
        self.m_next, self.m_files, self.m_skipped = None, {}, False
        self.m_white = self.m_over = False  # whether the movie has ended
        clock, manager, other = (self.allocate(256, 0) for _ in range(3))
        ee.write(clock + 4, struct.pack('<f', FRAME))
        for thing in (manager, other):
            ee.write_int(thing, 0xF0E000, 4)
        for slot in range(0, 128, 4):
            ee.write_int(0xF0E000 + slot, 0xF0E100, 4)
        nothing = lambda *_: 0
        title = self.allocate(64, 0)
        for index in range(3):
            ee.write_int(title + 0x10 + 4 * index,
                         self.image('title%d' % index, 512, 512), 4)
        self.m_blink = other
        ee.m_stubs.update({
            0xF0E100: nothing, CLOCK: lambda *_: clock, FREE_CLOCK: nothing,
            MANAGER: lambda *_: manager, FIND_APP: lambda *_: other,
            LOAD_SOFDEC: nothing, CLOSE_FILE: nothing,
            MAKE_FILE: lambda this, *_: this,
            OPEN_FILE: self._open, FILE_READY: lambda *_: 1,
            FILE_PICTURE: lambda this, *_: self.m_files.get(this, this),
            NEXT_APP: lambda _app, number, *_: setattr(
                self, 'm_next', number),
            MAKE_AUTOLOAD: lambda this, *_: this, START_AUTOLOAD: nothing,
            AUTOLOAD_DONE: lambda *_: 1, END_AUTOLOAD: nothing,
            SKIP_DEMO: lambda *_: setattr(self, 'm_skipped', True),
            0x405AC0: self._autoload,
            0x2E4B30: lambda *_: other,
            0x3EF140: lambda *_: title,
            0x32A510: lambda *_: other, 0x32A740: nothing,
            0x1BF560: nothing, 0x1998A0: nothing,
            FADE_COLOR: lambda white, *_: setattr(
                self, 'm_white', bool(white & 0xFF)),
            0x2FBB60: nothing, 0x3EF6B0: nothing, 0x409180: nothing,
            0x3EF6C0: lambda *_: 1, 0x3EF800: lambda *_: 1,
            0x2FC990: lambda bank, number, *_: self.m_sounds.append(
                (bank, number)),
            0x2FC840: lambda bank, number, *_: self.m_sounds.append(
                (bank, number)),
        })
        if name == 'movie':
            ee.m_stubs.update({
                0x113760: lambda *_: int(self.m_over), 0x113AA0: nothing,
                0x3EB860: nothing, 0x2FBB50: nothing,
                0x110A90: nothing, 0x103D00: nothing, 0x113D10: nothing,
                0x113B70: nothing, 0x1138E0: nothing, 0x1135F0: nothing,
                0x113560: nothing, 0x2FBA80: nothing, 0x2FBA50: nothing,
                0x2AFD30: nothing, 0x2AFAD0: lambda pad, *_: 1})
        if name == 'ranking':
            self._rank()
        if name == 'congratulations':
            self.m_music = []
            self.m_ee.m_stubs.update({
                0x3EB240: lambda *_: 0, 0x2FBAA0: lambda number, *_: (
                    self.m_music.append(number))})
        if name == 'fight':
            self._fight()
        self.begin(APPS[name], SIZES[name])

    def _fight(self):
        """App 9, for which everything of the match itself is left out."""
        ee, nothing = self.m_ee, lambda *_: 0
        nobody, world = self.allocate(0x1900, 0), self.allocate(256, 0)
        ee.write_int(WORLD, world, 4)
        for place in (0x68, 0x6C):
            ee.write_int(world + place, nobody, 4)
        ee.write_int(nobody + 0x68, nobody, 4)
        words = self.allocate(64, 0)
        ee.write_int(words + 0x10, self.image('dis/d00/d00t0101', 128, 128), 4)
        ee.m_stubs.update({
            0x3EF140: lambda *_: words, 0x3EF380: lambda *_: 1,
            0x2DFA20: lambda *_: 1, 0x2AFAD0: lambda pad, *_: 1,
            0x1D3D70: lambda *_: nobody, 0x1D3E00: lambda *_: nobody,
            0x3E0B60: self._picks, 0x190450: nothing, **dict.fromkeys((
                0x171A10, 0x2D4820, 0x2AFD30, 0x1CAB50, 0x3EF890, 0x3EF370,
                0x3EF480, 0x2D4640, 0x23AC90, 0x1CB5E0, 0x2D4500, 0x1CB590,
                0x1D2430, 0x1D4150, 0x1D2730, 0x2B58B0, 0x1CBD10), nothing)})

    def _picks(self, _app, out, *_):
        self.m_ee.write(out, struct.pack('<2I', 1, 2))

    def _rank(self):
        """What app 8 needs beside that, as in `ranking_oracle.py`."""
        ee, nothing = self.m_ee, lambda *_: 0
        ee.write_int(SCREEN_HEIGHT, 448, 4)
        ee.call(STATIC_SPRITES)
        ee.call(STATIC_ENTRIES, RECORDS)
        ee.write_int(RECORDS_READY, 1, 1)
        world, stage = self.allocate(256, 0), self.allocate(256, 0)
        ee.write_int(WORLD, world, 4)
        ee.write_int(world + 0x68, stage, 4)
        ee.m_stubs.update({
            0x2D4820: nothing, 0x3F0310: nothing, 0x3F0560: nothing,
            0x3EF900: nothing, 0x3EFCE0: nothing, 0x3E0EA0: nothing,
            0x2AFD30: nothing, 0x2AFAD0: lambda pad, *_: 1,
            CLOCK: nothing})

    def step(self, pressed=(), second=()):
        sounds = super().step(pressed, second)
        self.m_ee.call(BLINK, self.m_blink, floats=(FRAME,))
        return sounds

    def unload(self):
        """What the app manager calls while an app is going."""
        self.m_ee.call(FADE_UPDATE)
        over = bool(self.method(UNLOAD))
        self.m_ee.call(BLINK, self.m_blink, floats=(FRAME,))
        return over

    def _autoload(self, size, *_):
        dialog = self.allocate(size, 0)
        self.m_ee.write_int(dialog + 1032, 0xF0E000, 4)
        return dialog

    def _open(self, this, name, *_):
        self.m_files[this] = self.image(
            self.string(name).decode('ascii').strip(), 512, 512)


def compare_app(elf, name, presses, ends=None):
    """Run one app on both sides; returns (next app, frames).

    The movie is over in frame `ends`.
    """
    native, model = c_native_boot_app(elf, name), SCREENS[name]()
    going = over = False                # the title fades while it goes
    for frame, pressed in enumerate(presses):
        where = '%s, frame %d after %s' % (name, frame, sorted(pressed))
        if frame == ends:
            native.m_over = model.m_ended = True
        if going:
            over = native.unload()
            sounds = (), model.step()
        else:
            sounds = native.step(pressed), model.step(pressed)
            going = name == 'title' and native.m_next == MENU
        state = [(round(side.fade(), 4) if side is native else
                  round(side.m_fade.m_value, 4), side.m_white)
                 for side in (native, model)]
        # The logos are a child of the demo: they end without a wish.
        wish = native.m_next or (model.FOLLOWS if native.m_ended else None)
        if name == 'ranking' and native.m_skipped:
            wish = TITLE                # app 6 goes there
        state[0] += (None if going and not over else wish,)
        state[1] += (model.m_next,)
        # Which voice speaks is drawn by lot.
        said = [[8 if sound[0] == 8 else sound for sound in side]
                for side in sounds]
        if said[0] != said[1] or state[0] != state[1]:
            raise AssertionError('ELF divergence in %s: %r != %r' % (
                where, (sounds[0], state[0]), (sounds[1], state[1])))
        drawn = [one for one in native.draw() if one[1] is not None]
        compare_commands(drawn, rename(model.draw()), where)
        if model.m_next is not None:
            return model.m_next, frame + 1
    return None, len(presses)


def compare_demo_fight(elf):
    """The fades and the words of app 9; the frame in which both are over."""
    native, clock = c_native_boot_app(elf, 'fight'), c_demo_clock()
    frame = 0
    while not clock.over():
        native.step()
        clock.step()
        state = [(round(native.fade(), 4), native.m_ended),
                 (round(clock.m_fade.m_value, 4), clock.over())]
        if state[0] != state[1]:
            raise AssertionError('ELF divergence in frame %d: %r != %r' % (
                frame, *state))
        compare_commands(native.draw(), rename(
            c_demo_fight.letters(SimpleNamespace(m_before=None))), 'demo fight, frame %d' % frame)
        frame += 1
    return frame - 1


def compare_congratulations(elf, presses):
    """App 40 until it is over; its music and how many frames it took."""
    native, model = c_native_boot_app(elf, 'congratulations'), (
        c_congratulations())
    for frame, pressed in enumerate(presses):
        native.step(pressed)
        model.step(pressed)
        state = [(round(native.fade(), 4), native.m_ended),
                 (round(model.shade(), 4), model.m_over)]
        if state[0] != state[1] or native.m_white:
            raise AssertionError('ELF divergence in frame %d: %r != %r' % (
                frame, *state))
        compare_commands(native.draw(), rename(model.letters()),
                         'congratulations, frame %d' % frame)
        if model.m_over:
            break
    return native.m_music, frame


def rename(commands):
    """The original's files instead of the model's names for them."""
    names = {name: path[:-4] for name, (path, _index) in (
                 TEXTURES | RANKING | DEMO | SURVIVOR).items()
             if not name.startswith('title')}
    return [(command[0], names.get(command[1], command[1]), *command[2:])
            if command[0] == 'sprite' else command for command in commands]


def random_presses(chooser, name, frames):
    presses = []
    while len(presses) < frames:
        presses += [()] * chooser.choice((1, 10, 40, 150))
        presses.append((chooser.choice({
            'video': ('up', 'down', 'down', 'confirm'), 'health': ('start',),
            'logos': ('start', 'confirm'), 'movie': ('start', 'confirm'),
            'title': ('up', 'confirm', 'start'),
            'ranking': ('up', 'confirm', 'start')}[name]),))
    return presses[:frames]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('elf', help='EU beta SLES_541.61')
    parser.add_argument('--runs', type=int, default=3)
    parser.add_argument('--frames', type=int, default=1300)
    arguments = parser.parse_args()
    with open(arguments.elf, 'rb') as stream:
        elf = stream.read()
    print('demo fight', compare_demo_fight(elf), flush=True)
    for name in SCREENS:
        print(name, 'alone', *compare_app(
            elf, name, [()] * arguments.frames), flush=True)
        for seed in range(arguments.runs):
            print(name, seed, *compare_app(elf, name, random_presses(
                random.Random(seed), name, arguments.frames)), flush=True)


if __name__ == '__main__':
    main()
