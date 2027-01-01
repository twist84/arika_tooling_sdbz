"""Compare the boot screens with apps 5, 1, 4, 7 and 3 of the EU-beta ELF."""
import argparse
import random
import struct

import folders  # noqa: F401, finds the tools
from arika.boot.native_boot import MENU, TEXTURES, c_native_boot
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
APPS = {'video': 0x41ECA0, 'health': 0x3FA9A0, 'logos': 0x41E620,
        'movie': 0x3E1BD0, 'title': 0x3F7150}
SIZES = {'video': 0xC0, 'health': 0xB0, 'logos': 0xC0, 'movie': 0x40,
         'title': 0x180}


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
        self.begin(APPS[name], SIZES[name])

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
    native, model = c_native_boot_app(elf, name), c_native_boot.SCREENS[name]()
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
        wish = native.m_next or (MENU if native.m_ended else None)
        state[0] += (None if going and not over else wish,)
        state[1] += (model.m_next,)
        # Which voice speaks is drawn by lot.
        said = [[8 if sound[0] == 8 else sound for sound in side]
                for side in sounds]
        if said[0] != said[1] or state[0] != state[1]:
            raise AssertionError('ELF divergence in %s: %r != %r' % (
                where, (sounds[0], state[0]), (sounds[1], state[1])))
        compare_commands(native.draw(), rename(model.draw()), where)
        if model.m_next is not None:
            return model.m_next, frame + 1
    return None, len(presses)


def rename(commands):
    """The original's files instead of the model's names for them."""
    names = {name: path[:-4] for name, (path, _index) in TEXTURES.items()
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
            'title': ('up', 'confirm', 'start')}[name]),))
    return presses[:frames]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('elf', help='EU beta SLES_541.61')
    parser.add_argument('--runs', type=int, default=3)
    parser.add_argument('--frames', type=int, default=1300)
    arguments = parser.parse_args()
    with open(arguments.elf, 'rb') as stream:
        elf = stream.read()
    for name in APPS:
        print(name, 'alone', *compare_app(
            elf, name, [()] * arguments.frames), flush=True)
        for seed in range(arguments.runs):
            print(name, seed, *compare_app(elf, name, random_presses(
                random.Random(seed), name, arguments.frames)), flush=True)


if __name__ == '__main__':
    main()
