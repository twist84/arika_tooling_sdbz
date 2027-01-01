"""Execute the actual EU-beta options menu against the Python model.

Runs `CMenuFuncMng` and `CMenuOption` with their original update and draw code
in the test-only R5900 interpreter, feeds both sides the same button presses,
and compares every sprite, text line and sound of every frame. The ELF is
supplied locally.

Replaced: memory pools, texture handles, the final sprite and glyph drawing,
sound playback and chip commands, button reading, the C library's
fmod/memset/sprintf, unlock checks, and the memory card dialogs.
"""
import argparse
import json
import math
from pathlib import Path
import random
import re
import struct

import folders  # noqa: F401, finds the tools
from arika.screens.native_options_data import NARRATORS
from arika.screens.native_options_menu import INPUTS, c_native_options_menu
from menu_strip_oracle import bits, real, signed
from stage_break_oracle import c_break_oracle

FONT_POINTER, FONT_VTABLE, FONT_SCALE = 0x4FD934, 0x4E3390, 0x4F9A4C
TITLE_POINTER, PLAIN_SPRITE, TURNED_SPRITE = 0x4FDCFC, 0x4EDCF0, 0x4EDCB0
BUTTONS = {
    'confirm': 0x336420, 'cancel': 0x336430, 'select': 0x336440,
    'up': 0x336450, 'down': 0x336460, 'left': 0x336470, 'right': 0x336480}
HELD_POINTERS, HELD_MASKS = 0x4FE4D8, {'upper': 0x100, 'lower': 0x200}
PAD_POINTERS = 0x5664E0     # each pad keeps its vibration flag at +0x41
SPEAKERS, EFFECT_OUTPUT = 0x4F7454, 0x4F743C
GAME_DEFAULTS, KEY_CONFIGS = 0x48ECC8, 0x5B0E80
# Fixed handles stand in for loaded textures; each knows its size.
HANDLES = {
    0xE00000: ('window', 128), 0xE00020: ('buttons', 64),
    0xE00040: ('icons', 256), 0xE00060: ('titles_a', 256),
    0xE00080: ('titles_b', 256), 0xE000A0: ('gauges_a', 256),
    0xE000C0: ('gauges_b', 256), 0xE000E0: ('balls', 64),
    0xE00100: ('unused', 64)}
HANDLE_VTABLE, HANDLE_WIDTH, HANDLE_HEIGHT = 0xE01000, 0xE01100, 0xE01110
STATE, HELD = 0xE02000, 0xE03000
# The fight's gauges: static constructor, set-up, and waiting for their files.
MAKE_GAUGES, START_GAUGES, LOAD_GAUGES = 0x4DF4C0, 0x307870, 0x307AE0
GAUGE_FILES = {'dis/d01/d01t0401': 0xE000A0, 'dis/d01/d01t0402': 0xE000C0}
PAGES = ('list', 'keys', 'game', 'sound', 'monitor', 'position', 'layout',
         'memory_card')


class c_native_options:
    """The original option pages in synthetic memory."""

    def __init__(self, elf, wallpapers=False, narrators=()):
        ee = self.m_ee = c_break_oracle(elf)
        self.m_pressed, self.m_out, self.m_sounds = ((), ()), [], []
        self.m_events = []
        files = {}
        for number in (0x111020, 0x1BB7B0, 0x34AF80, 0x2FB860,
                       0x2C0C70, 0x1BF1B0):
            ee.m_stubs[number] = lambda *_: 0
        ee.m_stubs.update({
            0x1110C0: lambda size, *_: self._allocate(size),
            0x18E168: self._memset, 0x190D50: self._sprintf,
            0x185E50: self._fmod,
            0x2FD8A0: self._sprite, 0x2CDCA0: self._text,
            0x2FC680: lambda bank, number, *_:
                self.m_sounds.append((bank, number)),
            0x2FC840: lambda *_: self.m_events.append('voice_sample'),
            0x364EA0: lambda *_: self.m_events.append('vibrate'),
            # Sound chip commands; keep only the setting they remember.
            0x1BB6D0: lambda mode, *_: ee.write_int(SPEAKERS, mode, 1),
            0x1BAD60: lambda mode, *_: ee.write_int(EFFECT_OUTPUT, mode, 1),
            0x2FB960: lambda file, *_: files.get(file, file),
            0x2FB8C0: lambda *_: 1, 0x2FB9B0: lambda file, *_: file,
            0x2FB850: lambda file, name, *_: files.update({
                file: GAUGE_FILES.get(self._string(name).decode(), 0xE00100)}),
            0x110950: lambda _pool, size, *_: self._allocate(size),
            0x1915F8: lambda text, *_: len(self._string(text)),
            0x191398: lambda one, two, *_: int(
                self._string(one) != self._string(two)),
            0x3EAC90: lambda *_: 0xFFFFFFFF,    # nobody fights
            0x2CB910: lambda slot, *_: {
                2: 0xE000E0, 5: 0xE00020, 6: 0xE00000}.get(slot, 0xE00100),
            0x3725E0: lambda _file, image, *_: 0xE00040 + 0x20 * image,
            HANDLE_WIDTH: lambda handle, *_: HANDLES[handle][1],
            HANDLE_HEIGHT: lambda handle, *_: HANDLES[handle][1],
            0x32A510: lambda *_: STATE, 0x32A5E0: lambda *_: 7,
            0x381F70: lambda *_: int(wallpapers),
            0x33B530: lambda _page, index, *_:
                int(index == 0 or index in narrators),
            0x358BD0: self._dialog, 0x358CE0: self._dialog,
        })
        for name, address in BUTTONS.items():
            ee.m_stubs[address] = lambda pad, *_, name=name: int(
                name in self.m_pressed[pad])
        for handle in HANDLES:
            ee.write_int(handle, HANDLE_VTABLE, 4)
        ee.write_int(HANDLE_VTABLE + 0x40, HANDLE_WIDTH, 4)
        ee.write_int(HANDLE_VTABLE + 0x44, HANDLE_HEIGHT, 4)
        for pad in range(2):
            ee.write_int(HELD_POINTERS + 4 * pad, HELD + 0x100 * pad, 4)
            ee.write_int(PAD_POINTERS + 4 * pad, HELD + 0x800 + 0x100 * pad, 4)
        font = self._allocate(0x40)
        ee.write_int(font, FONT_VTABLE, 4)
        ee.write_int(font + 4, bits(24.0), 4)
        ee.write_int(font + 8, bits(24.0), 4)
        ee.call(0x338BF0, font, floats=(0.75,))
        ee.call(0x4E1710)               # label colours
        ee.m_stubs[0x171CF0] = lambda *_: 0
        ee.call(0x4D9A30)               # the page that stands for "none"
        ee.call(0x3A2780)               # text blocks
        ee.call(0x2AFDB0, GAME_DEFAULTS)
        for pad in range(2):
            ee.call(0x22C530, ee.call(0x22C470, pad))
        ee.call(0x3A2650)
        ee.call(0x3A2240)
        ee.call(MAKE_GAUGES)
        ee.call(START_GAUGES)
        while not ee.call(LOAD_GAUGES):
            pass
        self.m_title = ee.word(TITLE_POINTER)
        self.m_manager = self._allocate(0x10)
        ee.call(0x333EA0, self.m_manager)
        self.m_option = self._allocate(0x2840)
        ee.call(0x335310, self.m_option)
        self.start()

    def start(self):
        self.m_ee.call(0x333EE0, self.m_manager, self.m_option, 0,
                       floats=(32.0, 96.0))

    def _allocate(self, size):
        address = self.m_ee.allocate(size)
        self.m_ee.write(address, b'\xCD' * size)  # nothing may rely on zeros
        return address

    def _memset(self, address, value, size, *_):
        self.m_ee.write(address, bytes([value & 0xFF]) * size)
        return address

    def _string(self, address):
        data = self.m_ee.m_ram
        return bytes(data[address:data.index(b'\0', address)])

    def _sprintf(self, target, pattern, *_):
        registers, position = self.m_ee.m_registers, [6]

        def replace(match):
            value = registers[position[0]]
            position[0] += 1
            return (match[0] % self._string(value & 0xFFFFFFFF).decode('cp932')
                    if match[0].endswith('s')
                    else match[0] % signed(value, 32))
        text = re.sub('%[0-9]*[ds]', replace,
                      self._string(pattern).decode('cp932')).encode('cp932')
        self.m_ee.write(target, text + b'\0')
        return len(text)

    def _fmod(self, *_):
        floats = self.m_ee.m_floats
        floats[0] = bits(math.fmod(real(floats[12]), real(floats[13])))

    def _floats(self, address, count):
        return struct.unpack('<%df' % count, self.m_ee.read(address, 4 * count))

    def _sprite(self, address, *_):
        ee = self.m_ee
        turned = ee.word(address) == TURNED_SPRITE
        assert turned or ee.word(address) == PLAIN_SPRITE
        left, right, top, bottom = struct.unpack(
            '<4h', ee.read(address + 0x28, 8))
        self.m_out.append((
            'sprite', HANDLES[ee.word(address + 0x44)][0],
            *self._floats(address + 0x10, 3), (left, top, right, bottom),
            self._floats(address + 0x30, 4), self._floats(address + 0x20, 2),
            self._floats(address + 0x84, 1)[0] if turned else 0.0,
            ee.word(address + 0x80) if turned else 1))

    def _text(self, _font, color, _shadow, text):
        x, y, scale = (real(self.m_ee.m_floats[index])
                       for index in (12, 13, 14))
        self.m_out.append((
            'text', x, y, scale, self._string(text).decode('cp932'),
            self._floats(color, 4)))

    def _dialog(self, page, *_):
        """The card dialogs start once the window has gone; end them at once."""
        return int(self.m_ee.word(page + 0x24) == 0)

    def _method(self, address, slot):
        ee = self.m_ee
        return ee.call(ee.word(ee.word(address) + slot), address)

    def step(self, pressed, second=()):
        ee = self.m_ee
        self.m_pressed, self.m_sounds = (tuple(pressed), tuple(second)), []
        self.m_events = []
        for pad, names in enumerate(self.m_pressed):
            ee.write_int(HELD + 0x100 * pad + 0x1E,
                         sum(HELD_MASKS.get(name, 0) for name in names), 2)
        self._method(self.m_manager, 0x18)
        ee.call(0x3A2470, self.m_title, floats=(1.0,))
        return tuple(self.m_sounds)

    def draw(self):
        self.m_out = []
        self._method(self.m_manager, 0x1C)
        self.m_ee.call(0x3A2510, self.m_title)
        return self.m_out

    def finished(self):
        return not self.m_ee.call(0x333FA0, self.m_manager)

    def result(self):
        return self.m_ee.word(self.m_option + 0x380)


def _same(native, model):
    if type(native) is tuple:
        return len(native) == len(model) and all(map(_same, native, model))
    if type(native) is float:
        return abs(native - model) <= 2e-3
    return native == model


def compare_options(elf, presses, second=(), wallpapers=False, narrators=()):
    """Feed one set of buttons per frame to both; raise on a difference.

    `second` does the same for the second controller.
    """
    native = c_native_options(elf, wallpapers, narrators)
    model = c_native_options_menu(wallpapers=wallpapers, narrators=narrators)
    commands = 0
    for frame, pressed in enumerate(presses):
        other = second[frame] if frame < len(second) else ()
        sounds = native.step(pressed, other), model.step(pressed, other)
        lists = native.draw(), model.draw()
        where = 'frame %d after %s and %s' % (
            frame, sorted(pressed), sorted(other))
        if sounds[0] != sounds[1]:
            raise AssertionError('ELF divergence in sounds, %s: %r != %r' % (
                (where,) + sounds))
        events = native.m_events, [
            name for name, _value in model.m_events
            if name in ('voice_sample', 'vibrate')]
        if events[0] != events[1]:
            raise AssertionError('ELF divergence in events, %s: %r != %r' % (
                (where,) + events))
        for index in range(max(map(len, lists))):
            pair = [side[index] if index < len(side) else None
                    for side in lists]
            if None in pair or not _same(*pair):
                raise AssertionError(
                    'ELF divergence in command %d, %s: %r != %r' % (
                        index, where, *pair))
        commands += len(lists[0])
        if native.finished() != model.finished():
            raise AssertionError('ELF divergence in the ending, ' + where)
        if model.finished():
            expected = {'ranking': 4, 'main_menu': 6}[model.m_result]
            if native.result() != expected:
                raise AssertionError('ELF divergence in the result, ' + where)
            native.start()
            model.start()
    return {'frames': len(presses), 'draw_commands': commands,
            'instructions_executed': native.m_ee.m_steps}


def open_page(name):
    """Presses that open one page from the start."""
    row = ('game', 'keys', 'sound', 'monitor', 'ranking', 'memory_card').index(
        'monitor' if name in ('position', 'layout') else name)
    presses = [()] * 9
    for _ in range(row):
        presses += [('down',), ()]
    presses += [('confirm',)] + [()] * 16
    if name in ('position', 'layout'):
        presses += [('down',), ()] * (name == 'layout')
        presses += [('confirm',)] + [()] * 16
    return presses


def random_presses(chooser, frames, leave=0.02):
    """Mostly single directions, with rests long enough for windows to open."""
    presses = []
    names = ('up', 'down', 'left', 'right')
    while len(presses) < frames:
        kind = chooser.random()
        if kind < leave:
            presses += [('cancel',)] + [()] * chooser.randrange(14)
        elif kind < 0.16:
            presses += [('confirm',)] + [()] * chooser.randrange(14)
        elif kind < 0.2:
            presses.append(('select',))
        elif kind < 0.25:
            presses.append(tuple(chooser.sample(INPUTS, 3)))
        elif kind < 0.4:
            presses += [(chooser.choice(('upper', 'lower')),
                         chooser.choice(names))] * chooser.randrange(1, 6)
        elif kind < 0.9:
            presses.append((chooser.choice(names),))
        else:
            presses.append(())
    return presses[:frames]


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('elf', type=Path)
    parser.add_argument('--frames', type=int, default=300)
    parser.add_argument('--seed', type=int, default=0)
    args = parser.parse_args()
    elf = args.elf.read_bytes()
    for name in PAGES:
        chooser = random.Random('%s %d' % (name, args.seed))
        start = [] if name == 'list' else open_page(name)
        second = random_presses(chooser, len(start) + args.frames, leave=0.01)
        result = compare_options(
            elf, start + random_presses(chooser, args.frames), second,
            wallpapers=chooser.random() < 0.5,
            narrators=tuple(sorted(chooser.sample(
                range(1, len(NARRATORS)), chooser.randrange(3)))))
        print(json.dumps(dict(page=name, **result)), flush=True)


if __name__ == '__main__':
    main()
