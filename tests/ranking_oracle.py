"""Execute the actual EU-beta ranking screen against the Python model.

Runs `CAppOptionRanking` (app 47) with its original start, load, update, draw
and fade code in the test-only R5900 interpreter, feeds both sides the same
buttons, and compares every sprite, name, sound and fade value of every frame.
The ELF is supplied locally.

Replaced: file loading, texture handles, the final sprite and glyph drawing,
sound playback and button reading.
"""
import argparse
import json
from pathlib import Path
import random
import struct

import folders  # noqa: F401, finds the tools
from arika.screens.native_ranking import (
    ENTRIES, FACES, SCORE_DIGITS, TEXTURES, c_native_ranking_screen)
from menu_strip_oracle import real
from options_menu_oracle import PAD_POINTERS, PLAIN_SPRITE, _same
from stage_break_oracle import c_break_oracle

APP_SIZE, HELD_BUTTONS = 0x80, 0xE03000
STATIC_SPRITES, STATIC_ENTRIES, RECORDS = 0x4E27E0, 0x41B180, 0x5D0330
RECORDS_READY = 0x4FD108
FADE_STATE, FADE_UPDATE, FADE_VALUE = 0x4FD0B8, 0x2C0730, 0x5C9B1C
SCREEN_HEIGHT, FAST_BUTTON = 0x4FE510, 0x200
NEW_RESOURCE, LOAD_RESOURCE = 0x2FB9B0, 0x2FB850
FIRST_HANDLE, HANDLE_VTABLE, HANDLE_SIZE = 0xE00000, 0xE01000, 0xE01100
SLOTS = {path.removesuffix('.pix'): slot for slot, (path, _) in TEXTURES.items()}


class c_native_ranking:
    """The original app in synthetic memory."""

    def __init__(self, elf, entries=None):
        ee = self.m_ee = c_break_oracle(elf)
        self.m_pressed, self.m_out, self.m_sounds = ((), ()), [], []
        self.m_handles, self.m_done, self.m_running = {}, False, False
        ee.m_stubs.update({
            0x111020: lambda *_: 0, 0x171CF0: lambda *_: 0,
            0x1110C0: lambda size, *_: self._allocate(size),
            0x1BF1F0: lambda *_: 0, 0x18E168: self._memset,
            NEW_RESOURCE: lambda handle, *_: handle,
            LOAD_RESOURCE: self._load, 0x2FB8C0: lambda *_: 1,
            0x2FB960: lambda handle, *_: handle,
            HANDLE_SIZE: lambda *_: 256,
            0x336430: lambda _pads, *_: int(any(
                'cancel' in names for names in self.m_pressed)),
            0x2FC680: lambda bank, number, *_:
                self.m_sounds.append((bank, number)),
            0x2FD8A0: self._sprite, 0x2CDCA0: self._text,
        })
        for offset in range(0x10, 0x60, 4):
            ee.write_int(HANDLE_VTABLE + offset, HANDLE_SIZE, 4)
        for pad in range(2):
            ee.write_int(PAD_POINTERS + 4 * pad, HELD_BUTTONS + 0x100 * pad, 4)
        ee.write_int(SCREEN_HEIGHT, 448, 4)
        ee.call(STATIC_SPRITES)
        ee.call(STATIC_ENTRIES, RECORDS)
        ee.write_int(RECORDS_READY, 1, 1)
        for index, (name, fighter, score) in enumerate(entries or ()):
            digits = bytes(score // 10 ** place % 10
                           for place in range(SCORE_DIGITS))
            ee.write(RECORDS + 4 + 48 * index,
                     name.encode('ascii').ljust(17, b'\0') +
                     bytes([fighter]) + digits)
        # The options menu has faded out completely by the time files are in.
        ee.write_int(FADE_STATE, 5, 1)
        ee.write(FADE_VALUE, struct.pack('<f', 1.0))
        self.m_app = ee.allocate(APP_SIZE)      # apps are static, so cleared
        ee.call(0x41BF70, self.m_app)
        self._method(0x34)
        for _frame in range(40):
            if self._method(0x38):
                break
        else:
            raise AssertionError('the original never finished loading')

    def _allocate(self, size):
        address = self.m_ee.allocate(size)
        self.m_ee.write(address, b'\xCD' * size)  # nothing may rely on zeros
        return address

    def _memset(self, address, value, size, *_):
        self.m_ee.write(address, bytes([value & 0xFF]) * size)
        return address

    def _string(self, address):
        data = self.m_ee.m_ram
        return bytes(data[address:data.index(b'\0', address)]).decode('cp932')

    def _load(self, resource, name, *_):
        self.m_handles[resource] = SLOTS.get(self._string(name), 'unused')
        self.m_ee.write_int(resource, HANDLE_VTABLE, 4)

    def _method(self, slot):
        ee = self.m_ee
        return ee.call(ee.word(ee.word(self.m_app) + slot), self.m_app) & 0xFF

    def _floats(self, address, count):
        return struct.unpack('<%df' % count, self.m_ee.read(address, 4 * count))

    def _sprite(self, address, *_):
        ee = self.m_ee
        if ee.word(address) != PLAIN_SPRITE:
            raise AssertionError('unknown sprite class at 0x%X' % address)
        texture = ee.word(address + 0x44)
        left, right, top, bottom = struct.unpack(
            '<4h', ee.read(address + 0x28, 8))
        if not texture:                 # a cleared sprite, without a picture
            assert (left, right, top, bottom) == (0, 0, 0, 0)
            return
        self.m_out.append((
            'sprite', self.m_handles[texture],
            *self._floats(address + 0x10, 3), (left, top, right, bottom),
            self._floats(address + 0x30, 4), self._floats(address + 0x20, 2),
            0.0, 1))

    def _text(self, _font, color, _shadow, text):
        x, y, scale = (real(self.m_ee.m_floats[index])
                       for index in (12, 13, 14))
        self.m_out.append(('text', x, y, scale, self._string(text),
                           self._floats(color, 4)))

    def step(self, pressed, second=()):
        ee = self.m_ee
        self.m_pressed, self.m_sounds = (pressed, second), []
        for pad, names in enumerate(self.m_pressed):
            ee.write_int(HELD_BUTTONS + 0x100 * pad + 0x1E,
                         FAST_BUTTON if 'lower' in names else 0, 2)
        if self.m_running:              # the main loop fades first (0x326F88)
            ee.call(FADE_UPDATE)
        self.m_running = True
        self.m_done = bool(self._method(0x40))
        return tuple(self.m_sounds)

    def draw(self):
        self.m_out = []
        self._method(0x50)
        return self.m_out

    def fade(self):
        return self._floats(FADE_VALUE, 1)[0]


def compare_ranking(elf, presses, second=(), entries=None):
    """Feed one set of buttons per frame to both; raise on a difference."""
    native, model = c_native_ranking(elf, entries), c_native_ranking_screen(entries)
    commands = 0
    for frame, pressed in enumerate(presses):
        other = second[frame] if frame < len(second) else ()
        where = 'frame %d' % frame
        sounds = native.step(pressed, other), model.step(pressed, other)
        if sounds[0] != sounds[1]:
            raise AssertionError('ELF divergence in sounds, %s: %r != %r' % (
                (where,) + sounds))
        if not _same(native.fade(), model.fade()):
            raise AssertionError('ELF divergence in the fade, %s: %r != %r' % (
                where, native.fade(), model.fade()))
        lists = native.draw(), model.draw()
        for index in range(max(map(len, lists))):
            pair = [side[index] if index < len(side) else None for side in lists]
            if None in pair or not _same(*pair):
                raise AssertionError(
                    'ELF divergence in command %d, %s: %r != %r' % (
                        index, where, *pair))
        commands += len(lists[0])
        if native.m_done != (model.m_state == 'done'):
            raise AssertionError('ELF divergence in the ending, ' + where)
        if native.m_done:
            break
    return {'frames': frame + 1, 'draw_commands': commands,
            'finished': native.m_done,
            'instructions_executed': native.m_ee.m_steps}


def random_entries(chooser):
    """Names, fighters and scores of every length."""
    return [(''.join(chooser.choices('ABCXYZ019 .', k=chooser.randrange(17))),
             chooser.choice(sorted(FACES) + [0, 6, 31]),
             chooser.randrange(10 ** chooser.randrange(SCORE_DIGITS + 1)))
            for _ in range(ENTRIES)]


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('elf', type=Path)
    parser.add_argument('--runs', type=int, default=3)
    parser.add_argument('--seed', type=int, default=0)
    args = parser.parse_args()
    elf = args.elf.read_bytes()
    # Untouched, the first place lands after 11 seconds.
    print(json.dumps(compare_ranking(
        elf, [()] * 720 + [('cancel',)] + [()] * 20)), flush=True)
    for run in range(args.runs):
        chooser = random.Random('%d %d' % (args.seed, run))
        length = chooser.randrange(1, 700)
        pads = [[(('lower',) if chooser.random() < 0.3 else ())
                 for _ in range(length)] for _ in range(2)]
        print(json.dumps(compare_ranking(
            elf, pads[0] + [('cancel',)] + [()] * 20, pads[1],
            random_entries(chooser))), flush=True)


if __name__ == '__main__':
    main()
