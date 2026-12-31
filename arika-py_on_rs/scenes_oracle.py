"""Runs scene scripts with the interpreter and camera of a supplied ELF."""
import math
import struct

from stage_break_oracle import c_break_oracle

ENGINE, START, CONTEXT, PLACE = 0x4FE500, 0x2DEEB0, 0x2E28B0, 0x5D16C0
CAMERA = (0x2B0EC0, 0x2B10C0, 0x2B1680, 0x2B12D0, 0x2B1740, 0x2B14D0, 0x2B1880)


def number(bits):
    return struct.unpack('<f', struct.pack('<I', bits & 0xFFFFFFFF))[0]


def bits(value):
    return struct.unpack('<I', struct.pack('<f', value))[0]


class c_native_scene:
    """One script; `m_log` has what it asked for besides the camera.

    `fighters` are (middle, angle, head); `played(index)` and `busy()` answer
    whether a motion is over and whether the picture still fades.
    """

    def __init__(self, elf, script, fighters, mine, camera, played, busy,
                 flags=()):
        self.m_ee = ee = c_break_oracle(elf)
        self.m_log, self.m_heap = [], ee
        self.m_people = [self._person(*one) for one in fighters]
        nothing = lambda *_: 0
        engine, self.m_camera = ee.allocate(0x200), ee.allocate(0x500)
        ee.write_int(ENGINE, engine, 4)
        ee.write_int(engine + 140, self.m_camera, 4)
        ee.write_int(engine + 108, engine, 4)
        clock = ee.allocate(16)
        ee.write_int(engine + 0x94, clock, 4)
        ee.write_float(clock + 8, 1.0)          # frames that went by
        ee.m_stubs.update({address: nothing for address in (
            0x171CF0, 0x110820, 0x111020, 0x2D4B50, 0x2D4BA0, 0x2B3130,
            0x18F9D8, 0x2B0380, 0x2FCC00, 0x190450, 0x2C0C90, 0x1C4550)})
        ee.m_stubs.update({
            0x110950: lambda _heap, size, *_: ee.allocate(max(16, size)),
            0x1110C0: lambda size, *_: ee.allocate(max(16, size)),
            0x2F41D0: lambda size, *_: ee.allocate(max(16, size)),
            0x2E1240: lambda _all, who, *_: self._say(
                'carry', self._text(who)),
            0x2E0EC0: nothing,                      # no button is held
            0x2E0320: lambda *_: self._say('calm'),
            0x2B58B0: lambda *_: self.m_data,
            0x18E168: self._fill, 0x18DFB0: self._copy,
            0x191398: self._compare,
            0x1D3D70: lambda _all, index, *_: self.m_people[index],
            0x1CDAE0: lambda who, *_: int(played(self.m_people.index(who))),
            0x1CB5E0: lambda who, flag, on, *_: self._say(
                'hide', self.m_people.index(who), flag, on),
            0x1D9880: lambda _who, slot, index, *_: self._say(
                'play', slot, index),
            0x2C08A0: lambda way, frames, *_: self._say(
                'fade', way, frames),
            0x2C0C20: lambda *_: int(busy()),
            # The sway of the eye, in software doubles: it is always 0.
            0x197C20: nothing, 0x1854F8: nothing, 0x198118: nothing,
            0x1987D8: self._nought, 0x185E50: self._nought,
            0x185D60: self._tangent, 0x185C78: self._sine,
            0x1859D8: self._cosine})
        ee.call(START)                  # makes the functions of the language
        self.m_context = ee.call(CONTEXT)
        ee.write_int(self.m_context + 0x150, mine, 1)
        ee.write_int(self.m_context + 0x48 + mine, 1, 1)    # 0x2E0E20
        ee.write_int(self.m_context + 0x44, sum(
            1 << flag for flag in flags), 4)
        self.m_data = self.m_camera + 0x10
        ee.write_int(0x63BEE8, self.m_data, 4)
        eye, target, roll, view = camera
        for offset, values in ((0x150, (*eye, 1)), (0x160, (*target, 1)),
                               (0x1A4, (math.radians(roll),)),
                               (0x1C8, (math.radians(view),))):
            for place, value in enumerate(values):
                ee.write_float(self.m_data + offset + 4 * place, value)
        for offset, state in ((0x344, 4), (0x40C, 11), (0x418, 15),
                              (0x424, 19), (0x430, 8)):
            ee.write_int(self.m_camera + offset, state, 1)
        place = ee.allocate(len(script) + 16)
        ee.write(place, script)
        self.m_script = ee.allocate(0x100)
        ee.call(0x2E0000, self.m_script)
        ee.call(0x2E01D0, self.m_script, PLACE, place)
        self.m_methods = ee.word(self.m_script + 0x94)
        self.m_phase = 0

    def _person(self, middle, angle, head):
        ee = self.m_ee
        at, nodes, node = (ee.allocate(size) for size in (0x1A00, 64, 512))
        c, s = math.cos(angle), math.sin(angle)
        ee.write(at + 0xF0, struct.pack(
            '<16f', c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, *middle, 1))
        ee.write_int(at + 0x7B0, nodes, 4)
        ee.write_int(nodes + 40, node, 4)
        ee.write(node + 288, struct.pack('<4f', *head, 1))
        return at

    def _say(self, *what):
        self.m_log.append(what)
        return 0

    def _fill(self, place, value, size, *_):
        self.m_ee.write(place, bytes([value & 0xFF]) * size)
        return place

    def _copy(self, place, source, size, *_):
        self.m_ee.write(place, self.m_ee.read(source, size))
        return place

    def _text(self, place):
        out = b''
        while True:
            letter = self.m_ee.read(place + len(out), 1)
            if letter == b'\0':
                return out
            out += letter

    def _compare(self, one, two, *_):
        return int(self._text(one) != self._text(two))

    def _nought(self, *_):
        self.m_ee.m_floats[0] = 0
        return 0

    def _give(self, function):
        ee = self.m_ee
        ee.m_floats[0] = bits(function(number(ee.m_floats[12])))
        return 0

    def _tangent(self, *_):
        return self._give(math.tan)

    def _sine(self, *_):
        return self._give(math.sin)

    def _cosine(self, *_):
        return self._give(math.cos)

    def step(self):
        """One frame like 0x2DF2D0; true once it is over."""
        ee, self.m_log = self.m_ee, []
        ee.write_int(self.m_data + 0x1D0, 1, 1)
        ee.call(0x1C4770, self.m_data)          # its view, for place C
        while self.m_phase < 4:
            done = ee.call(ee.word(self.m_methods + 8 + 4 * self.m_phase),
                           self.m_script)
            if not done:
                break
            self.m_phase += 1
        for function in CAMERA:
            ee.call(function, self.m_camera, self.m_data)
        return self.m_phase == 4

    def camera(self):
        read = lambda offset, count: struct.unpack(
            '<%df' % count, self.m_ee.read(self.m_data + offset, 4 * count))
        roll, = read(0x1A4, 1)
        view, = read(0x1C8, 1)
        return (*read(0x150, 3), *read(0x160, 3), math.degrees(roll),
                math.degrees(view))
