"""Execute actual EU-beta stage break effects against the Python debris model.

Extends the test-only R5900 interpreter with the FPU accumulator and VU0 macro
instructions these routines use, then runs the original creation and update
code beside the model with the same nodes, hit position and random seed. The
ELF and any STG files are supplied locally.

Scene-graph calls (cloning, linking, name lookup, world matrices), particle
starts and memory pools are replaced by the small helpers in c_native_break.
Vector, matrix, quaternion, sine and random-number code is the original.
Arithmetic uses host float32, so results are compared with a tolerance.
"""
import argparse
import json
import math
from pathlib import Path
import random
import struct

from arika_native_stage_break_effects import (
    DEBRIS_CLASSES, PARTICLE_FUNCTION, SHAKE_START, SHAKE_UPDATE,
    native_break_class)
from arika_native_stage_break_runtime import (
    c_native_random, c_native_stage_shake, quaternion_matrix,
    quaternion_product)
from arika_native_stage_debris_motion import (
    LEAVES, SOLID, create_native_stage_debris, group_is_level, group_shrink)
from arika_native_stage_debris_tables import PIECES
from menu_strip_oracle import bits, real, signed
from stage_damage_oracle import (
    GP, MASK64, RETURN, SCENE_NODE_VTABLE, STACK, c_stage_damage_oracle)

RANDOM_STATE_POINTER = 0x462C50
WIDE_MULTIPLY = 0x195E08
FRAME_POINTER = GP - 0xE70
BRANCHES = {4, 5, 6, 7, 0x14, 0x15, 0x16, 0x17}


class c_break_oracle(c_stage_damage_oracle):
    """Scalar interpreter plus COP1 accumulator, HI/LO and VU0 macro mode."""

    def __init__(self, elf):
        super().__init__(elf)
        self.m_vectors = [[0.0, 0.0, 0.0, 0.0] for _ in range(32)]
        self.m_vectors[0][3] = 1.0
        self.m_vector_accumulator = [0.0] * 4
        self.m_quotient = 0.0
        self.m_integers = [0] * 32
        self.m_high = self.m_low = 0
        self.m_stubs = {}

    # -- scalar additions ---------------------------------------------------

    def scalar(self, word):
        r, f = self.m_registers, self.m_floats
        op, fn = word >> 26, word & 63
        rs, rt, rd = word >> 21 & 31, word >> 16 & 31, word >> 11 & 31
        shift = word >> 6 & 31
        if op == 0x11 and rs == 0x10 and self._fpu(word):
            return
        if op == 0x12:
            return self._vector(word)
        if op in (0x36, 0x3E):
            address = r[rs] + signed(word & 0xFFFF, 16) & 0xFFFFFFF0
            if op == 0x36:
                if rt:
                    self.m_vectors[rt] = list(struct.unpack(
                        '<4f', self.read(address, 16)))
            else:
                self.write(address, struct.pack('<4f', *self.m_vectors[rt]))
            return
        if op == 0 and fn in (0x18, 0x19, 0x1A, 0x10, 0x12):
            if fn == 0x10:
                r[rd] = self.m_high
            elif fn == 0x12:
                r[rd] = self.m_low
            elif fn == 0x1A:
                a, b = signed(r[rs], 32), signed(r[rt], 32)
                quotient = abs(a) // abs(b) * (1 if a * b >= 0 else -1)
                self.m_low, self.m_high = quotient, a - quotient * b
            else:
                self._multiply(rs, rt, rd, fn)
        elif op == 8:  # addi
            r[rt] = signed(r[rs] + signed(word & 0xFFFF, 16), 32)
        elif op == 0x1C and fn in (0x18, 0x19):  # second multiplier's results
            saved = self.m_high, self.m_low
            self._multiply(rs, rt, rd, fn)
            self.m_high, self.m_low = saved
        elif op == 0 and fn in (0x0A, 0x0B):  # movz, movn
            if (r[rt] == 0) == (fn == 0x0A):
                r[rd] = r[rs]
        elif op == 0 and fn in (0x38, 0x3C, 0x3F, 0x04, 0x06, 0x07):
            a = r[rt] & MASK64
            r[rd] = {
                0x38: lambda: signed(a << shift),
                0x3C: lambda: signed(a << (shift + 32)),
                0x3F: lambda: signed(a) >> (shift + 32),
                0x04: lambda: signed(a << (r[rs] & 31), 32),
                0x06: lambda: signed((a & 0xFFFFFFFF) >> (r[rs] & 31), 32),
                0x07: lambda: signed(a, 32) >> (r[rs] & 31),
            }[fn]()
        else:
            return super().scalar(word)
        r[0] = 0

    def _multiply(self, rs, rt, rd, fn):
        a, b = (self.m_registers[index] & 0xFFFFFFFF for index in (rs, rt))
        if fn == 0x18:
            a, b = signed(a, 32), signed(b, 32)
        product = a * b
        self.m_low, self.m_high = signed(product, 32), signed(product >> 32, 32)
        if rd:
            self.m_registers[rd] = self.m_low

    def _fpu(self, word):
        f, fn = self.m_floats, word & 63
        a, b = real(f[word >> 11 & 31]), real(f[word >> 16 & 31])
        target, accumulator = word >> 6 & 31, real(self.m_accumulator)
        product = real(bits(a * b))
        if fn in (0x18, 0x19, 0x1A, 0x1E, 0x1F):
            self.m_accumulator = bits({
                0x18: a + b, 0x19: a - b, 0x1A: a * b,
                0x1E: accumulator + product, 0x1F: accumulator - product}[fn])
        elif fn in (0x1C, 0x1D):
            f[target] = bits(accumulator + (product if fn == 0x1C else -product))
        elif fn == 4:
            f[target] = bits(math.sqrt(abs(b)))
        elif fn == 5:
            f[target] = bits(abs(a))
        elif fn == 0x32:
            self.m_condition = a == b
        else:
            return False
        return True

    # -- VU0 macro mode -----------------------------------------------------

    def _vector(self, word):
        r, v = self.m_registers, self.m_vectors
        mode, rt, rd = word >> 21 & 31, word >> 16 & 31, word >> 11 & 31
        if mode < 16:
            if mode == 1:  # qmfc2
                r[rt] = signed(int.from_bytes(struct.pack('<4f', *v[rd]), 'little'), 128)
            elif mode == 2:  # cfc2
                r[rt] = self.m_integers[rd]
            elif mode == 5:  # qmtc2
                v[rd] = list(struct.unpack('<4f', (
                    r[rt] & (1 << 128) - 1).to_bytes(16, 'little')))
            elif mode == 6:  # ctc2
                self.m_integers[rd] = r[rt] & 0xFFFF
            else:
                raise AssertionError('unsupported COP2 move 0x%08X' % word)
            r[0] = 0
            return
        lanes = [lane for lane in range(4) if word >> 24 - lane & 1]
        ft, fs, fd, fn = v[rt], v[rd], word >> 6 & 31, word & 63
        single = lambda value: real(bits(value))
        if fn < 0x3C:
            if fn in (0x30, 0x32, 0x34):
                i = self.m_integers
                if fn == 0x32:
                    i[rt] = i[rd] + signed(fd, 5) & 0xFFFF
                else:
                    i[fd] = (i[rd] + i[rt] if fn == 0x30 else i[rd] & i[rt]) & 0xFFFF
                return
            group, lane = fn >> 2, fn & 3
            acc = self.m_vector_accumulator
            if fn < 0x1C:
                other = [ft[lane]] * 4
            elif fn in (0x1C, 0x20, 0x21, 0x24, 0x25):
                other = [self.m_quotient] * 4
                group = {0x1C: 6, 0x20: 0, 0x21: 2, 0x24: 1, 0x25: 3}[fn]
            elif fn == 0x2E:  # opmsub
                values = [acc[0] - single(fs[1] * ft[2]),
                          acc[1] - single(fs[2] * ft[0]),
                          acc[2] - single(fs[0] * ft[1])]
                v[fd][:3] = [single(value) for value in values]
                return
            else:
                other = ft
                group = {0x28: 0, 0x29: 2, 0x2A: 6, 0x2C: 1, 0x2D: 3}.get(fn)
            result = self._lanes(group, fs, other, word)
            if fd:
                for lane in lanes:
                    v[fd][lane] = result[lane]
            return
        code = fd << 2 | fn & 3
        if code < 0x10 or 0x18 <= code < 0x1C or code in (0x28, 0x29, 0x2A, 0x2C, 0x2D):
            if code < 0x1C:
                other, group = [ft[code & 3]] * 4, code >> 2
            else:
                other, group = ft, {0x28: 0, 0x29: 2, 0x2A: 6, 0x2C: 1, 0x2D: 3}[code]
            result = self._lanes(group, fs, other, word)
            for lane in lanes:
                self.m_vector_accumulator[lane] = result[lane]
        elif code in (0x10, 0x14):  # itof0, ftoi0: integers live as raw bits
            for lane in lanes:
                v[rt][lane] = (float(signed(bits(fs[lane]), 32))
                               if code == 0x10 else real(int(fs[lane])))
        elif code == 0x2E:  # opmula
            self.m_vector_accumulator[:3] = [
                single(fs[1] * ft[2]), single(fs[2] * ft[0]), single(fs[0] * ft[1])]
        elif code in (0x2F, 0x3B):  # nop, waitq
            pass
        elif code in (0x30, 0x31):  # move, mr32
            source = fs if code == 0x30 else fs[1:] + fs[:1]
            if rt:
                v[rt] = [source[lane] if lane in lanes else v[rt][lane]
                         for lane in range(4)]
        elif code in (0x38, 0x39, 0x3A):
            top, bottom = fs[word >> 21 & 3], ft[word >> 23 & 3]
            if code == 0x39:
                self.m_quotient = single(math.sqrt(abs(bottom)))
            else:
                divisor = bottom if code == 0x38 else math.sqrt(abs(bottom))
                self.m_quotient = (single(top / divisor) if divisor
                                   else math.copysign(real(0x7F7FFFFF), top))
        elif code == 0x3C:  # mtir
            self.m_integers[rt] = bits(fs[word >> 21 & 3]) & 0xFFFF
        elif code == 0x3D:  # mfir
            for lane in lanes:
                v[rt][lane] = real(signed(self.m_integers[rd], 16))
        else:
            raise AssertionError('unsupported VU0 word 0x%08X' % word)

    def _lanes(self, group, left, right, word):
        acc = self.m_vector_accumulator
        single = lambda value: real(bits(value))
        operation = {
            0: lambda a, b, c: a + b, 1: lambda a, b, c: a - b,
            2: lambda a, b, c: c + single(a * b),
            3: lambda a, b, c: c - single(a * b),
            6: lambda a, b, c: a * b}.get(group)
        if operation is None:
            raise AssertionError('unsupported VU0 word 0x%08X' % word)
        return [single(operation(*row)) for row in zip(left, right, acc)]

    # -- control flow -------------------------------------------------------

    def call(self, function, *arguments, floats=()):
        r = self.m_registers = [0] * 32
        r[28], r[29], r[31] = GP, STACK, RETURN
        r[4:4 + len(arguments)] = arguments
        for index, value in enumerate(floats):
            self.m_floats[12 + index] = bits(value)
        pc = function
        for _ in range(4000000):
            if pc == RETURN:
                return r[2]
            stub = self.m_stubs.get(pc)
            if stub is not None:
                value = stub(*(r[index] & 0xFFFFFFFF for index in range(4, 8)))
                r[2] = 0 if value is None else value
                pc = r[31] & 0xFFFFFFFF
                continue
            self.m_steps += 1
            word = self.word(pc)
            op, fn, rt = word >> 26, word & 63, word >> 16 & 31
            a, b = r[word >> 21 & 31], r[rt]
            if op in BRANCHES:
                condition = {0: a == b, 1: a != b, 2: a <= 0, 3: a > 0}[op & 3]
                likely = op & 0x10
            elif op == 1 and rt < 4:
                condition, likely = (a < 0) == (not rt & 1), rt & 2
            elif op == 0x11 and word >> 21 & 31 == 8:
                condition, likely = self.m_condition == bool(rt & 1), rt & 2
            else:
                condition = None
            if condition is not None:
                target = pc + 4 + signed(word & 0xFFFF, 16) * 4
                if condition or not likely:
                    self.scalar(self.word(pc + 4))
                pc = target if condition else pc + 8
            elif op in (2, 3) or op == 0 and fn in (8, 9):
                target = ((word & 0x3FFFFFF) << 2 if op else a) & 0xFFFFFFFF
                if op == 3:
                    r[31] = pc + 8
                elif op == 0 and fn == 9:
                    r[word >> 11 & 31] = pc + 8
                self.scalar(self.word(pc + 4))
                pc = target
            else:
                self.scalar(word)
                pc += 4
        raise AssertionError('break oracle instruction bound exceeded')


# Pools, effect nodes and class-specific node cloning, replaced below.
POOL_ALLOCATE, EFFECT_ALLOCATE, EFFECT_ATTACH = 0x110950, 0x23C1B0, 0x23C330
POOL_FREE = 0x110820
CLONE_STUB, COPY_STUB = 0xF00100, 0xF00110
NODE_VTABLE_SIZE, NODE_SIZE = 0x40, 0x200
UPDATE_WORLD, UPDATE_CHILD_WORLDS = 0x1C3A40, 0x1C3FD0
WORLD_MATRICES = 0x1A08B0
# itif_1 and itif_2 may also start a lizard: its one-time setup and its start.
LIZARD_SETUP, LIZARD_START = 0x171CF0, 0x28C8B0
# Several families start particles in place: new effect, then its settings.
PARTICLE_NEW, PARTICLE_POSITION = 0x3899D0, 0x38A120
PARTICLE_ROTATION, PARTICLE_SCALE, PARTICLE_START = 0x38A150, 0x38A180, 0x38A0B0
OWN_ALPHA, NODE_ALPHA = 0x1D8, 0x1E8


def _layout(family):
    """Where a family's block keeps its state; None where it has none."""
    if family not in SOLID and family not in LEAVES:
        return {'stride': 0x60, 'spin': 0x64, 'node': 0x6C, 'delay': 0x60,
                'crumbles': 0x68, 'life': 4, 'alpha': 8}
    layout = {'stride': 0x50, 'spin': 0x60, 'node': 0x64, 'life': 8,
              'alpha': 0xC, 'variant': 4}
    if family in LEAVES and 'life' in LEAVES[family]:
        layout.update(node=0x68, fall_limit=0x64, life=4, variant=8)
    elif family in LEAVES:
        layout['trunk_alpha'] = 0x10
    else:
        if family in ('board', 'barrel'):
            layout['stride'] = 0x60
        timed = SOLID[family]['timed']
        layout.update(landed=0x10 if timed else 0x14,
                      landing_life=0x14 if timed else 0x18)
    return layout


class c_native_break:
    """One control, its broken object, and a debris group in original memory."""

    def __init__(self, elf, class_name, pieces, nodes, seed):
        ee = self.m_ee = c_break_oracle(elf)
        self.m_info = native_break_class(class_name)
        self.m_layout = _layout(self.m_info['family'])
        self.m_particles = []
        self.m_lizards = 0
        clock = ee.allocate(0x10)
        engine = ee.allocate(0x100)
        ee.write_int(FRAME_POINTER, engine, 4)
        ee.write_int(engine + 0x94, clock, 4)
        self.m_clock = clock + 4
        self.m_random = ee.allocate(0x100)
        ee.write_int(RANDOM_STATE_POINTER, self.m_random, 4)
        ee.write_int(self.m_random + 0xA8, seed, 8)
        self.m_vtable = ee.allocate(NODE_VTABLE_SIZE)
        ee.write(self.m_vtable, ee.read(SCENE_NODE_VTABLE, NODE_VTABLE_SIZE))
        for slot, function in ((0x14, CLONE_STUB), (0x10, COPY_STUB),
                               (0x28, WORLD_MATRICES)):
            ee.write_int(self.m_vtable + slot, function, 4)
        ee.m_stubs = {
            POOL_ALLOCATE: self._pool, POOL_FREE: lambda *_: 0,
            CLONE_STUB: self._clone, COPY_STUB: lambda *_: 0,
            EFFECT_ALLOCATE: lambda *_: ee.allocate(0x60),
            EFFECT_ATTACH: lambda *_: 0,
            PARTICLE_FUNCTION: self._particle,
            PARTICLE_NEW: self._particle_new,
            PARTICLE_POSITION: self._particle_position,
            PARTICLE_ROTATION: lambda *_: 0,
            PARTICLE_SCALE: self._particle_scale,
            PARTICLE_START: lambda *_: 0,
            LIZARD_SETUP: lambda *_: 0, LIZARD_START: self._lizard}
        parent = self._node('parent', nodes['parent'])
        self.m_control = self._node('control', None)
        self.m_object = self._node('object', nodes['object'])
        self._link(parent, [self.m_control])
        self._link(self.m_control, [self.m_object])
        group = self._node('group', IDENTITY)
        self._link(group, [
            self._node(*item, drawn=True) for item in pieces.items()])
        ee.write_int(self._group_variable(), group, 4)
        ee.call(UPDATE_WORLD, parent, 0)
        ee.call(UPDATE_CHILD_WORLDS, parent)
        self.m_handler = ee.allocate(0x10)
        ee.write_int(self.m_handler, self.m_info['vtable'], 4)
        ee.write_int(self.m_handler + 4, self.m_control, 4)

    def _group_variable(self):
        getter = self.m_ee.word(self.m_info['vtable'] + 0x34)
        return GP + signed(self.m_ee.word(getter + 4) & 0xFFFF, 16)

    def _node(self, name, transform, drawn=False):
        """A transform node, or a plain control when there is no transform."""
        ee, address = self.m_ee, self.m_ee.allocate(NODE_SIZE)
        ee.write_int(address, self.m_vtable, 4)
        ee.write(address + 0x14, name.encode('ascii')[:15] + b'\0')
        ee.write_int(address + 0x24, (
            2 | (4 if drawn else 0)) if transform else 0x08000000, 4)
        ee.write_int(address + 0x28, 7, 4)
        for offset in (OWN_ALPHA, NODE_ALPHA):
            ee.write_int(address + offset, bits(1.0), 4)
        if transform:
            for offset, key, last in ((0x30, 'translation', 1.0),
                                      (0x40, 'rotation', None), (0x60, 'scale', 1.0)):
                values = list(transform[key]) + ([] if last is None else [last])
                ee.write(address + offset, struct.pack('<4f', *values))
        return address

    def _link(self, parent, children):
        ee = self.m_ee
        ee.write_int(parent + 0x10, children[0], 4)
        for child in children:
            ee.write_int(child + 0xC, parent, 4)
        for previous, following in zip(children, children[1:]):
            ee.write_int(previous + 8, following, 4)
            ee.write_int(following + 4, previous, 4)

    def _pool(self, _pool, size, *_):
        address = self.m_ee.allocate(size)
        self.m_ee.write(address, b'\xCD' * size)  # nothing may rely on zeros
        return address

    def _clone(self, node, *_):
        address = self.m_ee.allocate(NODE_SIZE)
        self.m_ee.write(address, self.m_ee.read(node, NODE_SIZE))
        self.m_ee.write(address + 4, bytes(0x10))
        return address

    def _particle(self, _first, effect, position, _rotation):
        scale = self.m_ee.m_registers[8] & 0xFFFFFFFF
        self.m_particles.append((
            effect, self._floats(position, 3), self._floats(scale, 3)))

    def _particle_new(self, _pool, effect, *_):
        self.m_particles.append((effect, None, None))
        return len(self.m_particles)

    def _particle_position(self, handle, position, *_):
        effect, _, scale = self.m_particles[handle - 1]
        self.m_particles[handle - 1] = effect, self._floats(position, 3), scale

    def _particle_scale(self, handle, scale, *_):
        effect, position, _ = self.m_particles[handle - 1]
        self.m_particles[handle - 1] = effect, position, self._floats(scale, 3)

    def _lizard(self, *_):
        """Stand in for the lizard's own effect, whose create does nothing."""
        ee = self.m_ee
        self.m_lizards += 1
        handler, vtable = ee.allocate(0x10), ee.allocate(0x40)
        ee.write_int(handler, vtable, 4)
        ee.write_int(vtable + 0x28, COPY_STUB, 4)
        return handler

    def _floats(self, address, count):
        return struct.unpack('<%df' % count, self.m_ee.read(address, count * 4))

    def create(self, hit, power, direction=(0, 0, 0)):
        vector = self.m_ee.allocate(0x20)
        self.m_ee.write(vector, struct.pack('<8f', *hit, 1.0, *direction, 1.0))
        self.m_ee.call(self.m_info['create'], self.m_handler, vector,
                       vector + 0x10, floats=(power,))
        self.m_block = self.m_ee.word(self.m_handler + 8)

    def update(self, frame_seconds):
        self.m_ee.write_int(self.m_clock, bits(frame_seconds), 4)
        return self.m_ee.call(self.m_info['update'], self.m_handler) != 0

    def state(self, key):
        """A float of the block, or None when this family has no such state."""
        offset = self.m_layout.get(key)
        return None if offset is None else self._floats(self.m_block + offset, 1)[0]

    def pieces(self):
        layout = self.m_layout
        for slot in range(len(self.m_info['pieces'])):
            base = self.m_block + slot * layout['stride']
            node = self.m_ee.word(base + layout['node'])
            piece = {
                'node': node,
                'translation': self._floats(node + 0x30, 3),
                'rotation': self._floats(node + 0x40, 4),
                'alpha': self._floats(node + NODE_ALPHA, 1),
                'velocity': self._floats(base + 0x20, 3),
                'drag': self._floats(base + 0x30, 3),
                'gravity': self._floats(base + 0x40, 3),
                'axis': self._floats(base + 0x50, 3)}
            for key in ('delay', 'spin', 'fall_limit'):
                if key in layout:
                    piece[key] = self._floats(base + layout[key], 1)
            if 'crumbles' in layout:
                piece['crumbles'] = self.m_ee.word(base + layout['crumbles'])
            yield piece


IDENTITY = {'translation': (0, 0, 0), 'rotation': (0, 0, 0, 1), 'scale': (1, 1, 1)}


def _random_transform(chooser, reach, scale=1.0):
    rotation = [chooser.gauss(0, 1) for _ in range(4)]
    length = math.sqrt(sum(value * value for value in rotation))
    return {'translation': [chooser.uniform(-reach, reach) for _ in range(3)],
            'rotation': [value / length for value in rotation],
            'scale': [scale] * 3}


def _compose(parent, child):
    """World placement of `child`; both scales are uniform here."""
    rows = quaternion_matrix(parent['rotation'])
    scaled = [value * parent['scale'][0] for value in child['translation']]
    return {
        'translation': [sum(a * b for a, b in zip(row, scaled)) + offset
                        for row, offset in zip(rows, parent['translation'])],
        'rotation': quaternion_product(parent['rotation'], child['rotation']),
        'scale': [a * b for a, b in zip(parent['scale'], child['scale'])]}


def _close(name, native, model, tolerance):
    """Compare relative to the vector's largest component."""
    size = max(1.0, *map(abs, native))
    for a, b in zip(native, model):
        if not abs(a - b) <= tolerance * size:
            raise AssertionError('ELF divergence in %s: %r != %r' % (
                name, native, tuple(model)))


# 0x106AC0 takes the sine from a rounded cosine, so for turns under about 0.002
# radians it is off by up to 3.2e-4. Only starting velocity and drag use it.
TURN_TOLERANCE = 4e-4


def compare_debris(elf, class_name, seed=0):
    """Create and run one effect to its end on both sides."""
    chooser = random.Random('%s %d' % (class_name, seed))
    info = native_break_class(class_name)
    transform = lambda reach, scale=1.0: _random_transform(chooser, reach, scale)
    pieces = {name: transform(20) for name in dict.fromkeys(info['pieces'])}
    for piece in pieces.values():
        piece['translation'][1] = abs(piece['translation'][1])
    nodes = {'parent': transform(100, chooser.uniform(0.5, 2)),
             'object': transform(50, chooser.uniform(0.5, 2))}
    if group_is_level(info['family']):
        nodes['object']['translation'][1] = 0.0
    hit = [chooser.uniform(-150, 150) for _ in range(3)]
    power = chooser.uniform(0.5, 1.5)
    state = chooser.getrandbits(64)
    frame = chooser.choice((1 / 60, 1 / 50, 1 / 30))
    direction = [chooser.uniform(-1, 1) for _ in range(3)]

    native = c_native_break(elf, class_name, pieces, nodes, state)
    if group_is_level(info['family']):
        # The original must do this itself.
        native.m_ee.write_int(
            native.m_object + 0x34, bits(chooser.uniform(1, 50)), 4)
        native.m_ee.call(UPDATE_WORLD, native.m_object, 0)
    native.create(hit, power, direction)
    model = create_native_stage_debris(
        class_name, pieces, _compose(nodes['parent'], nodes['object']),
        hit, c_native_random(state), power, direction=direction)

    def check(where, tolerance):
        ee = native.m_ee
        if ee.read_int(native.m_random + 0xA8, 8) != model.m_random.m_state:
            raise AssertionError('random state divergence ' + where)
        for key in ('life', 'alpha', 'trunk_alpha', 'landing_life'):
            value = native.state(key)
            if value is not None and (key != 'landing_life' or model.m_landed):
                _close('%s %s' % (where, key), [value],
                       [getattr(model, 'm_' + key)], tolerance)
        for key, size in (('variant', 4), ('landed', 1)):
            offset = native.m_layout.get(key)
            if offset is not None and native.m_ee.read_int(
                    native.m_block + offset, size) != getattr(model, 'm_' + key):
                raise AssertionError('%s divergence %s' % (key, where))
        shared = {}
        for piece, actual in zip(native.pieces(), model.m_pieces):
            if shared.setdefault(piece['node'], actual['copy']) != actual['copy']:
                raise AssertionError('piece copies differ ' + where)
            if bool(piece.get('crumbles')) != actual.get('crumbles', False):
                raise AssertionError('crumble flag divergence %s: %r != %r' % (
                    where, piece, actual))
            for key, value in piece.items():
                if key not in ('node', 'crumbles'):
                    if key == 'alpha' and 'crumbles' in piece:
                        continue  # wall pieces share the block's alpha
                    expected = actual[key]
                    turned = key in ('velocity', 'drag')
                    _close('%s piece %d %s' % (where, actual['slot'], key), value,
                           expected if len(value) > 1 else [expected],
                           max(tolerance, TURN_TOLERANCE) if turned else tolerance)

    check('create', 1e-4)
    group = native.m_ee.word(native.m_block)
    _close('group size', native._floats(group + 0x60, 3), [
        value * group_shrink(info['family'])
        for value in nodes['object']['scale']], 1e-5)
    if 'crumbles' not in native.m_layout:
        # Leaves stop when drag has used up their speed, which hangs on the
        # last bit. Start both sides from the same float32 state.
        for piece, actual in zip(native.pieces(), model.m_pieces):
            for key, value in piece.items():
                if key in actual:
                    actual[key] = list(value) if len(value) > 1 else value[0]
    if [row[0] for row in native.m_particles] != [
            row['effect'] for row in model.m_particles]:
        raise AssertionError('particle divergence: %r != %r' % (
            native.m_particles, model.m_particles))
    if native.m_lizards != getattr(model, 'm_lizard', False):
        raise AssertionError('lizard divergence')
    for (_, position, scale), actual in zip(native.m_particles, model.m_particles):
        _close('particle position', position, actual['position'], 1e-4)
        _close('particle scale', scale, [actual['scale']] * 3, 1e-6)
    updates = 0
    while True:
        running = native.update(frame)
        if running != model.update(frame):
            raise AssertionError('effect ended at different updates')
        updates += 1
        if not running:
            break
        check('update %d' % updates, 2e-3)
    return {'updates': updates, 'particles': len(model.m_particles),
            'instructions_executed': native.m_ee.m_steps}


def compare_shake(elf, frame_seconds, height=3.0):
    class_name = next(iter(DEBRIS_CLASSES))
    native = c_native_break(elf, class_name, {'piece': IDENTITY}, {
        'parent': IDENTITY, 'object': dict(IDENTITY, translation=(1, height, 2))}, 0)
    ee = native.m_ee
    ee.write_int(native.m_clock, bits(frame_seconds), 4)
    effect = ee.allocate(0x40)
    finished = []
    vtable = ee.allocate(0x20)
    ee.write_int(vtable + 0xC, COPY_STUB, 4)
    ee.m_stubs[COPY_STUB] = lambda *_: finished.append(True)
    ee.write_int(effect, vtable, 4)
    ee.call(SHAKE_START, effect, native.m_object)
    model = c_native_stage_shake(height)
    updates = 0
    while not finished:
        ee.call(SHAKE_UPDATE, effect)
        model.update(frame_seconds)
        updates += 1
        _close('shake', native._floats(native.m_object + 0x34, 1),
               [model.m_height], 1e-4)
        if bool(finished) == model.m_running:
            raise AssertionError('shake ended at different updates')
    return {'updates': updates}


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('elf', type=Path)
    parser.add_argument('--runs', type=int, default=3)
    args = parser.parse_args()
    elf = args.elf.read_bytes()
    for frame_seconds in (1 / 60, 1 / 50, 1 / 30):
        print(json.dumps(dict(shake=round(frame_seconds, 4),
                              **compare_shake(elf, frame_seconds))), flush=True)
    for class_name in (*DEBRIS_CLASSES, *PIECES):
        for seed in range(args.runs):
            print(json.dumps(dict(debris=class_name, seed=seed, **compare_debris(
                elf, class_name, seed))), flush=True)


if __name__ == '__main__':
    main()
