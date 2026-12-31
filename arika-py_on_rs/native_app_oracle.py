"""Run one of the EU-beta menu apps from the actual ELF, frame by frame.

`c_native_app` holds what the oracles of the menu screens share: it starts an
app object with its original constructor, load, create, update and draw code
in the test-only R5900 interpreter and records what the app draws and plays.
The ELF is supplied locally.

Replaced: file loading, texture handles, the final sprite and glyph drawing,
sound playback, button reading, memory pools and the C library.
"""
import math
import re
import struct

from menu_strip_oracle import bits, real, signed
from options_menu_oracle import (
    BUTTONS, HELD_MASKS, HELD_POINTERS, PAD_POINTERS, PLAIN_SPRITE,
    TURNED_SPRITE)
from stage_break_oracle import c_break_oracle

HANDLES, HANDLE_STEP = 0xF00000, 0x20
HANDLE_VTABLE, HANDLE_WIDTH, HANDLE_HEIGHT = 0xF08000, 0xF08100, 0xF08110
HELD, PADS = 0xF09000, 0xF09800
FADE_STATE, FADE_UPDATE, FADE_VALUE = 0x4FD0B8, 0x2C0730, 0x5C9B1C
PLAYERS, PLAYER_SIZE = 0x621680, 47         # one record a player (0x3EB240)
DIRECTIONS = {'up': 1, 'down': 2, 'left': 4, 'right': 8}
PRESS_MASKS = {'start': 0x10, 'select': 0x20, 'cancel': 0x40, 'confirm': 0x80}
FONT, FONT_VTABLE, FONT_SIZE = 0xF0C000, 0xF0C100, 0xF0C200
FONT_POINTER = 0x4FE4E0
CARDS, CARD_SIZE = 0x5E3CE0, 164           # the first save's cards
CUSTOM_TABLE = 0x5C9BA0                     # pictures of dis/custom.pix or dis/d02.pix
BACKGROUND_SPRITE = 0x4DE180                # its static constructor
START, LOAD, CREATE, UPDATE, UNLOAD, LEAVE, DRAW = (
    0x34, 0x38, 0x3C, 0x40, 0x44, 0x4C, 0x50)


class c_native_app:
    """An app object in synthetic memory, with recording stand-ins."""

    # The buttons that an app reads from the pad itself when they go down.
    EDGES = PRESS_MASKS
    LEVELS = HELD_MASKS                     # and while they are down
    # Image number in dis/custom.pix -> width and height.
    CUSTOM_SIZES = {**{index: (64, 64) for index in range(20)}, 20: (128, 128),
                    21: (128, 128), 22: (64, 64), 23: (128, 128), 24: (64, 64),
                    26: (128, 128), 27: (64, 64), 33: (512, 512),
                    34: (128, 128), 36: (512, 512), 37: (512, 512),
                    39: (128, 128), 42: (128, 128), 43: (128, 128),
                    44: (512, 512), 45: (512, 512), 46: (512, 512),
                    47: (512, 512)}
    # System texture slot (0x2CB910) -> name, width and height.
    SYSTEM = {5: ('buttons', 64, 64), 6: ('window', 128, 128)}

    def __init__(self, elf):
        ee = self.m_ee = c_break_oracle(elf)
        self.m_pressed, self.m_out, self.m_sounds = ((), ()), [], []
        self.m_names, self.m_sizes, self.m_running = {}, {}, False
        self.m_images, self.m_app, self.m_ended = {}, 0, False
        nothing = lambda *_: 0
        for address in (0x111020, 0x110820, 0x171CF0, 0x1BF1F0, 0x1BF1B0):
            ee.m_stubs[address] = nothing
        ee.m_stubs.update({
            0x1110C0: lambda size, *_: self.allocate(size),
            0x110950: lambda _pool, size, *_: self.allocate(size),
            0x18E168: self._memset, 0x18DFB0: self._memcpy,
            0x197C20: self._widen, 0x185DF0: self._double_fmod,
            0x198600: self._double_compare,
            0x1915F8: lambda text, *_: len(self.string(text)),
            0x1918E0: self._strncmp, 0x190D50: self._sprintf,
            0x185E50: self._fmod, 0x185C78: self._sine,
            FONT_SIZE: self._measure,
            0x2FD8A0: self._sprite, 0x2CDCA0: self._text,
            0x2FC680: lambda bank, number, *_:
                self.m_sounds.append((bank, number)),
            0x2FB960: lambda handle, *_: handle,
            0x2CB910: lambda slot, *_: self.image(*self.SYSTEM[slot]),
            # Files of the apps and of the shared picture set are ready.
            0x2C1340: lambda *_: 1, 0x2C14A0: nothing,
            0x2FBCC0: nothing, 0x2FBDC0: nothing,
            0x2FBE30: lambda *_: 1, 0x2FBEB0: lambda *_: 1,
            HANDLE_WIDTH: lambda handle, *_: self.m_sizes[handle][0],
            HANDLE_HEIGHT: lambda handle, *_: self.m_sizes[handle][1],
        })
        for name, address in BUTTONS.items():
            ee.m_stubs[address] = lambda pad, *_, name=name: int(
                0 <= signed(pad, 32) < 2 and name in self.m_pressed[pad])
        ee.write_int(HANDLE_VTABLE + 0x40, HANDLE_WIDTH, 4)
        ee.write_int(HANDLE_VTABLE + 0x44, HANDLE_HEIGHT, 4)
        ee.write_int(FONT_POINTER, FONT, 4)
        ee.write_int(FONT, FONT_VTABLE, 4)
        ee.write_int(FONT_VTABLE + 16, FONT_SIZE, 4)
        for pad in range(2):
            ee.write_int(HELD_POINTERS + 4 * pad, HELD + 0x100 * pad, 4)
            ee.write_int(PAD_POINTERS + 4 * pad, PADS + 0x100 * pad, 4)
            for stick in (0x2A, 0x2C):          # both sticks rest
                ee.write_int(HELD + 0x100 * pad + stick, 0x8080, 2)
        ee.call(BACKGROUND_SPRITE)
        for index in range(85):
            ee.write_int(CUSTOM_TABLE + 4 * index, self._custom(index), 4)
        # Apps start after a complete fade-out.
        ee.write_int(FADE_STATE, 5, 1)
        ee.write(FADE_VALUE, struct.pack('<f', 1.0))

    # -- stand-ins ----------------------------------------------------------

    def allocate(self, size, filler=0xCD):
        """Memory that is not cleared: nothing may rely on zeros."""
        address = self.m_ee.allocate(size)
        self.m_ee.write(address, bytes([filler]) * size)
        return address

    def image(self, name, width, height):
        """The handle that stands for one texture."""
        if name not in self.m_images:
            handle = HANDLES + HANDLE_STEP * len(self.m_images)
            self.m_ee.write_int(handle, HANDLE_VTABLE, 4)
            self.m_images[name] = handle
            self.m_names[handle] = name
            self.m_sizes[handle] = width, height
        return self.m_images[name]

    def _custom(self, index, *_):
        return self.image('custom%d' % index,
                          *self.CUSTOM_SIZES.get(index, (256, 256)))

    def _memset(self, address, value, size, *_):
        self.m_ee.write(address, bytes([value & 0xFF]) * size)
        return address

    def _memcpy(self, target, source, size, *_):
        self.m_ee.write(target, self.m_ee.read(source, size))
        return target

    def string(self, address):
        data = self.m_ee.m_ram
        return bytes(data[address:data.index(b'\0', address)])

    def _strncmp(self, one, two, size, *_):
        return int(self.string(one)[:size] != self.string(two)[:size])

    def _sprintf(self, target, pattern, *_):
        registers, position = self.m_ee.m_registers, [6]

        def replace(match):
            value = registers[position[0]]
            position[0] += 1
            return (match[0] % self.string(value & 0xFFFFFFFF).decode('cp932')
                    if match[0].endswith('s')
                    else match[0] % signed(value, 32))
        text = re.sub('%[0-9]*[ds]', replace,
                      self.string(pattern).decode('cp932')).encode('cp932')
        self.m_ee.write(target, text + b'\0')
        return len(text)

    def _fmod(self, *_):
        floats = self.m_ee.m_floats
        floats[0] = bits(math.fmod(real(floats[12]), real(floats[13])))

    def _sine(self, *_):
        floats = self.m_ee.m_floats
        floats[0] = bits(math.sin(real(floats[12])))

    def _measure(self, _font, size, text, *_):
        """The font's answer: 12 for a letter, 24 for a full-width one."""
        scale = real(self.m_ee.m_floats[12])
        width = sum(12 if ord(letter) < 128 else 24
                    for letter in self.string(text).decode('cp932'))
        self.m_ee.write(size, struct.pack('<2f', width * scale, 24 * scale))
        return size

    # Double-precision numbers travel in the integer registers.
    def _widen(self, *_):
        return self._double(real(self.m_ee.m_floats[12]))

    @staticmethod
    def _double(value):
        return struct.unpack('<Q', struct.pack('<d', value))[0]

    def _doubles(self):
        return [struct.unpack('<d', struct.pack(
            '<Q', self.m_ee.m_registers[index] & 0xFFFFFFFFFFFFFFFF))[0]
            for index in (4, 5)]

    def _double_fmod(self, *_):
        return self._double(math.fmod(*self._doubles()))

    def _double_compare(self, *_):
        left, right = self._doubles()
        return (left > right) - (left < right)

    def floats(self, address, count):
        return struct.unpack('<%df' % count, self.m_ee.read(address, 4 * count))

    def _sprite(self, address, *_):
        ee = self.m_ee
        turned = ee.word(address) == TURNED_SPRITE
        if not turned and ee.word(address) != PLAIN_SPRITE:
            raise AssertionError('unknown sprite class 0x%X at 0x%X' % (
                ee.word(address), address))
        left, right, top, bottom = struct.unpack(
            '<4h', ee.read(address + 0x28, 8))
        texture = ee.word(address + 0x44)
        self.m_out.append((
            'sprite', self.m_names[texture] if texture else None,
            *self.floats(address + 0x10, 3), (left, top, right, bottom),
            self.floats(address + 0x30, 4), self.floats(address + 0x20, 2),
            self.floats(address + 0x84, 1)[0] if turned else 0.0,
            ee.word(address + 0x80) if turned else 1))

    def _text(self, _font, color, _shadow, text):
        x, y, scale = (real(self.m_ee.m_floats[index])
                       for index in (12, 13, 14))
        self.m_out.append((
            'text', x, y, scale, self.string(text).decode('cp932'),
            self.floats(color, 4) if color else (1.0,) * 4))

    # -- running ------------------------------------------------------------

    def method(self, slot, this=None):
        ee, this = self.m_ee, self.m_app if this is None else this
        return ee.call(ee.word(ee.word(this) + slot), this) & 0xFF

    def begin(self, constructor, size, player=0, before=None):
        """Construct, load and create an app."""
        self.m_app = self.m_ee.allocate(size)   # apps are static, so cleared
        self.m_ee.call(constructor, self.m_app)
        if before:                              # what the menu has set up
            before()
        self.method(START)
        # The menu before this one has set who is choosing.
        self.m_ee.write_int(PLAYERS + PLAYER_SIZE * player, 1, 1)
        for slot in (LOAD, CREATE):
            for _frame in range(200):
                if self.method(slot):
                    break
            else:
                raise AssertionError('the original never finished loading')

    def step(self, pressed=(), second=()):
        ee = self.m_ee
        self.m_pressed, self.m_sounds = (tuple(pressed), tuple(second)), []
        for pad, names in enumerate(self.m_pressed):
            ee.write_int(HELD + 0x100 * pad + 0x1E,
                         sum(self.LEVELS.get(name, 0) | DIRECTIONS.get(name, 0)
                             for name in names), 2)
            ee.write_int(HELD + 0x100 * pad + 0x22,
                         sum(self.EDGES.get(name, 0) for name in names), 2)
        if self.m_running:              # the main loop fades first (0x326F88)
            ee.call(FADE_UPDATE)
        self.m_running = True
        self.m_ended = bool(self.method(UPDATE))
        return tuple(self.m_sounds)

    def draw(self):
        self.m_out = []
        self.method(DRAW)
        return self.m_out

    def fade(self):
        return self.floats(FADE_VALUE, 1)[0]
