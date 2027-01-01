"""The head of a fighter that looks at the other, beside the original ELF.

`0x1E6440` lets it look, `0x1E62E0` lets go and `0x1E6550` is one frame, which
turns the head with `0x1D5C40` and back with `0x1D6570`.
"""
import math
import random
import struct

import numpy as np

from arika.fight.gaze import LIMITS, c_gaze
from stage_break_oracle import c_break_oracle

SIZE, LOOKS, RESTS, FRAME = 0x800, 0x1E6440, 0x1E62E0, 0x1E6550
BEGIN, LIMITS_OF = 0x1E6480, 0x4A00F0
RANDOM, SHOW = 0x190450, 0x1D5A50
# Of a model: the nodes of `Center`, `HeadRoot` and `HeadB`.
CENTER, ROOT, HEAD = 0x20, 0x78, 0x7C
PARENT, TURN, PLACE, TURNED = 0xC, 0x40, 0x70, 0x80


def rotation(quaternion):
    x, y, z, w = quaternion
    return np.array((
        (1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
        (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
        (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y))))


class c_gaze_oracle(c_break_oracle):
    def __init__(self, elf):
        super().__init__(elf)
        self.m_stubs = {
            RANDOM: lambda *_: 0, SHOW: lambda *_: 0,
            0x185AB0: self._of(abs), 0x185E08: self._of(math.acos),
            0x185E38: self._of(math.atan2, 2),
            0x185E50: self._of(math.fmod, 2)}
        self.m_this = self.allocate(SIZE)
        self.m_model, self.m_other = (self.allocate(0x300) for _ in range(2))
        self.m_root, self.m_head, self.m_neck, self.m_far, self.m_center = (
            self.allocate(0x100) for _ in range(5))

    def _of(self, function, count=1):
        def call(*_):
            values = [struct.unpack('<f', struct.pack(
                '<I', self.m_floats[12 + index]))[0]
                for index in range(count)]
            self.m_floats[0], = struct.unpack(
                '<I', struct.pack('<f', function(*values)))
        return call

    def _put(self, address, *values):
        self.write(address, struct.pack('<%df' % len(values), *values))

    def _get(self, address, count):
        return struct.unpack('<%df' % count, self.read(address, 4 * count))

    def _link(self, address, value):
        self.write(address, struct.pack('<I', value))

    def begin(self, number):
        self.call(BEGIN, self.m_this)
        self._link(self.m_this + 0x4EC, 0)
        for model in self.m_model, self.m_other:
            self._link(model + HEAD, self.m_head if (
                model == self.m_model) else self.m_far)
        self._link(self.m_model + ROOT, self.m_root)
        self._link(self.m_other + CENTER, self.m_center)
        self._link(self.m_head + PARENT, self.m_neck)
        limits, = struct.unpack('<I', self.read(LIMITS_OF + 4 * number, 4))
        self._link(self.m_model + 0x2B4, limits)
        self._link(self.m_this + 0x7B0, self.m_model)
        self._put(self.m_head + TURN, 0.0, 0.0, 0.0, 1.0)
        self.m_enemy = self.allocate(SIZE)
        self._link(self.m_enemy + 0x7B0, self.m_other)
        return self._get(limits, 4)

    def looks(self, rate):
        self.call(LOOKS, self.m_this, self.m_enemy, floats=(rate,))

    def rests(self, seconds):
        self.call(RESTS, self.m_this, floats=(seconds,))

    def step(self, root, neck, place, target):
        """`root` and `neck` are quaternions."""
        self._put(self.m_root + TURNED, *root)
        self._put(self.m_neck + TURNED, *neck)
        self._put(self.m_head + PLACE, *place, 1.0)
        # High is where the head is, and where is where the middle is.
        self._put(self.m_far + PLACE, 9.0, target[1], 9.0, 1.0)
        self._put(self.m_center + PLACE, target[0], 9.0, target[2], 1.0)
        self.call(FRAME, self.m_this, floats=(1.0,))
        return self._get(self.m_head + TURN, 4)


def body(chooser):
    """How a fighter stands: turned anywhere, and bent a little."""
    yaw, parts = chooser.uniform(-math.pi, math.pi), []
    for bend in 0.5, 0.3:
        axis = np.array([chooser.gauss(0, 1) for _ in range(3)])
        x, y, z = axis / np.linalg.norm(axis) * math.sin(bend / 2)
        w, s, c = math.cos(bend / 2), math.sin(yaw / 2), math.cos(yaw / 2)
        parts.append((c * x + s * z, c * y + s * w, c * z - s * x,
                      c * w - s * y))
    return yaw, parts


def compare(elf, number, seed, frames=300):
    """Returns in how many frames it looked, and the largest difference."""
    chooser, ee, model = random.Random(seed), c_gaze_oracle(elf), c_gaze(
        number)
    if not np.allclose(ee.begin(number), LIMITS[number], atol=1e-5):
        raise AssertionError('limits of %d' % number)
    looked, worst = 0, 0.0
    _yaw, (root, neck) = body(chooser)
    place, target = (0.0, 10.0, 0.0), (0.0, 10.0, 20.0)
    for frame in range(frames):
        if chooser.random() < 0.1:
            _yaw, (root, neck) = body(chooser)
        if chooser.random() < 0.1:
            place = [chooser.uniform(-40, 40) for _ in range(3)]
            target = [chooser.uniform(-40, 40) for _ in range(3)]
        does = chooser.choice((
            ('looks', 0.15), ('looks', 1.0), ('rests', 0.3),
            ('rests', 1 / 30))) if chooser.random() < 0.1 else None
        if does is not None:
            for one in ee, model:
                getattr(one, does[0])(does[1])
        mine = rotation(root), rotation(neck), place, target
        native = np.array(ee.step(root, neck, place, target))
        model.step(*mine)
        # A rotation and its opposite are the same.
        off = min(np.abs(native - model.m_turn).max(),
                  np.abs(native + model.m_turn).max())
        worst = max(worst, off)
        if off > 1e-3:
            raise AssertionError('ELF divergence, %d, seed %d, frame %d: '
                                 '%r != %r' % (number, seed, frame,
                                               native, model.m_turn))
        looked += bool(model.m_rate)
    return looked, worst
