"""Plays the game's particle effects, the `.ebz` files (EU beta, 0x38A200).

A file schedules emitters (`arika/formats/ebz.py` lists it raw). An emitter
copies one small model again and again: a shape gives each copy a direction,
and curves move, turn, grow and tint it, frame by frame. `c_effect` keeps the
copies and says where they are; nothing here draws. The offsets are those of
the emitter.
"""
from collections import namedtuple
import math
import random
import struct
import zlib

import numpy as np

from arika.formats import arcade

TRACKS, TRACK_SIZE, NAMES = 0x20, 144, 8
SPEED, STEP, VALUE = 1, 2, 4            # what a key of a curve sets
FLAT, FACING = 0, 1                     # how a copy is turned (0x4AA8A0)
SOLID, CLEAR, ADDS, DARKENS = range(4)  # how it is mixed in (0x4630F0)
AXES = {'x': (0, (1, 0, 0)), 'y': (1, (0, 1, 0)), 'z': (2, (0, 0, 1))}
# About which axes a new copy is turned, by the shape (0x4CCB90), and in which
# order the shapes draw their lots.
SHAPES = ('x', 'y', 'z', 'xy', 'xz', 'yx', 'yz', 'zx', 'zy', 'xyz', 'xzy',
          'yxz', 'yzx', 'zxy', 'zyx')
# What is drawn: the model, its place and size, the color, how it is mixed in,
# whether it faces the camera, and which part of its picture shows.
c_copy = namedtuple('c_copy', 'name matrix size tint mode faces cell hides')


def _keys(data, offset, layout):
    """The keys of a curve by frame: {frame: (flags, values)}."""
    size, result = struct.calcsize(layout), {}
    while True:
        frame, flags, *values = struct.unpack_from(layout, data, offset)
        if frame < 0:
            return result
        result[frame] = flags, values
        offset += size


def turn_matrix(q):
    """3x3 for column vectors, of (x, y, z, w)."""
    x, y, z, w = q
    return np.array((
        (1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)),
        (2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)),
        (2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y))))


def multiply_turns(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
            aw * bw - ax * bx - ay * by - az * bz)


def _about(axis, angle):
    s = math.sin(angle / 2)
    return tuple(s * value for value in axis) + (math.cos(angle / 2),)


class c_emitter:
    """One emitter as the file describes it."""

    def __init__(self, data, offset, name):
        word = lambda at: struct.unpack_from('<i', data, offset + at)[0]
        real = lambda at: struct.unpack_from('<f', data, offset + at)[0]
        self.m_offset = offset
        self.m_name, self.m_life = name, word(4)
        self.m_mode = word(8)
        if self.m_mode not in (SOLID, CLEAR, ADDS, DARKENS):
            raise ValueError('blend %d is not reproduced' % self.m_mode)
        self.m_hides = word(0xC) == 3       # behind what is nearer
        self.m_cells = word(0x1C), word(0x20)
        self.m_pivot = np.array([real(at) for at in (0x60, 0x64, 0x68)])
        self.m_align, self.m_times = word(0x14), word(0x24)
        self.m_every, self.m_count = word(0x2C), word(0x30)
        self.m_reach, self.m_axis = (real(0x34), real(0x38)), word(0x3C)
        self.m_shape = word(0x40)
        self.m_spread = [real(0x44 + 4 * index) for index in range(6)]
        curves = [offset + word(0x70 + 4 * index) for index in range(7)]
        if self.m_align not in (FLAT, FACING):
            raise ValueError('an effect of a kind that is not reproduced')
        self.m_path = _keys(data, curves[0], '<iIff4f')
        self.m_drift = _keys(data, curves[1], '<iIff4f')
        self.m_spin = _keys(data, curves[2], '<iIff4f')
        self.m_swing = _keys(data, curves[3], '<iIff4f')
        self.m_size = _keys(data, curves[4], '<iI2f4f4f4f')
        self.m_frames = _keys(data, curves[5], '<iI2i')
        self.m_tint = _keys(data, curves[6], '<iI2f4f4f')

    def direction(self, chooser):
        """The turn of a new copy, by the emitter's shape (0x38CEC4)."""
        turn = 0.0, 0.0, 0.0, 1.0
        for axis in reversed(SHAPES[self.m_shape]):     # the last one first
            index, axle = AXES[axis]
            base, more = self.m_spread[2 * index:2 * index + 2]
            turn = multiply_turns(turn, _about(
                axle, base + more * chooser.random()))
        return turn


class c_arcade_emitter(c_emitter):
    """An element of the arcade disc. Its keys always tell everything."""

    def __init__(self, element, name):
        self.m_name, self.m_life, self.m_mode = (
            name, element.life, element.mode)
        self.m_hides, self.m_align = element.depth == 3, element.faces
        self.m_cells, self.m_times = element.cells, element.times
        self.m_every, self.m_count = element.every, element.count
        self.m_reach, self.m_axis = element.reach, element.axis
        self.m_shape, self.m_spread = element.shape, element.spread
        self.m_pivot = np.array(element.pivot)
        every, curves = SPEED | STEP | VALUE, element.curves
        self.m_path, self.m_drift, self.m_spin, self.m_swing = (
            {frame: (every, (*key[3:5], *key[:3], 1.0))
             for frame, key in curves.get(part, {}).items()}
            for part in ('LMOVE', 'EMOVE', 'LROT', 'EROT'))
        self.m_size = {
            frame: (every, (0.0, 0.0, *key[3:6], 1.0, *key[6:9], 1.0,
                            *key[:3], 1.0))
            for frame, key in curves.get('LSIZE', {}).items()}
        self.m_frames = {frame: (every, key) for frame, key in curves.get(
            'TEXANIM', {}).items()}
        # Of each corner, but all four of them are alike in every file.
        self.m_tint = {
            frame: (every, (0.0, 0.0, *key[5:8], key[4], *key[1:4], key[0]))
            for frame, key in curves.get('VTXCOL0', {}).items()}


def arcade_name(data, element):
    """What one element of a file is called, unlike those of any other."""
    return '%08x.%d' % (zlib.crc32(data), element)


class c_particle:
    """One copy; `step` is 0x38EEA0."""

    def __init__(self, emitter, chooser):
        self.m_emitter, self.m_age = emitter, -1
        turn = turn_matrix(emitter.direction(chooser))
        base, more = emitter.m_reach
        self.m_start = np.eye(4)
        self.m_start[:3, :3] = turn
        self.m_start[:3, 3] = turn[:, emitter.m_axis] * (
            base + more * chooser.random())
        self.m_place, self.m_way = np.zeros(3), np.zeros(3)
        self.m_pace = [0.0, 0.0]
        self.m_turn, self.m_axle = (0.0, 0.0, 0.0, 1.0), np.zeros(3)
        self.m_spin = [0.0, 0.0]
        # The same once more, for all of it: along, and around a point.
        self.m_shift, self.m_drift = np.zeros(3), np.zeros(3)
        self.m_rate = [0.0, 0.0]
        self.m_swung, self.m_hinge = (0.0, 0.0, 0.0, 1.0), np.zeros(3)
        self.m_swing = [0.0, 0.0]
        self.m_frame, self.m_wait, self.m_waited = 0, -1, 0
        self.m_size, self.m_growth = np.ones(3), np.zeros(3)
        self.m_push = np.zeros(3)
        self.m_tint, self.m_fading = np.ones(4), np.zeros(4)

    def step(self):
        """One frame; false when its life is over."""
        emitter = self.m_emitter
        if self.m_age >= emitter.m_life:
            return False
        self.m_age += 1
        for curve, pace, way in ((emitter.m_path, self.m_pace, 'm_way'),
                                 (emitter.m_drift, self.m_rate, 'm_drift'),
                                 (emitter.m_spin, self.m_spin, 'm_axle'),
                                 (emitter.m_swing, self.m_swing, 'm_hinge')):
            if self.m_age in curve:
                flags, (speed, step, *value) = curve[self.m_age]
                if flags & VALUE:
                    setattr(self, way, np.array(value[:3]))
                if flags & SPEED:
                    pace[0] = speed
                if flags & STEP:
                    pace[1] = step
        if emitter.m_path:
            self.m_place = self.m_place + self.m_way * self.m_pace[0]
            self.m_pace[0] += self.m_pace[1]
        if emitter.m_drift:
            self.m_shift = self.m_shift + self.m_drift * self.m_rate[0]
            self.m_rate[0] += self.m_rate[1]
        if emitter.m_spin:
            self.m_turn = multiply_turns(
                _about(self.m_axle, self.m_spin[0]), self.m_turn)
            self.m_spin[0] += self.m_spin[1]
        if emitter.m_swing:
            self.m_swung = multiply_turns(
                _about(self.m_hinge, self.m_swing[0]), self.m_swung)
            self.m_swing[0] += self.m_swing[1]
        if self.m_age in emitter.m_size:
            flags, value = emitter.m_size[self.m_age]
            if flags & VALUE:
                self.m_size = np.array(value[10:13])
            if flags & SPEED:
                self.m_growth = np.array(value[2:5])
            if flags & STEP:
                self.m_push = np.array(value[6:9])
        self.m_size = self.m_size + self.m_growth
        self.m_growth = self.m_growth + self.m_push
        if emitter.m_frames:                    # 0x38F214
            if self.m_age in emitter.m_frames:
                flags, (frame, wait) = emitter.m_frames[self.m_age]
                self.m_frame = frame if flags & SPEED else self.m_frame
                self.m_wait = wait if flags & STEP else self.m_wait
                self.m_waited = 0
            self.m_waited += 1
            if self.m_waited == self.m_wait:
                self.m_waited, self.m_frame = 0, self.m_frame + 1
        if self.m_age in emitter.m_tint:
            _flags, value = emitter.m_tint[self.m_age]
            self.m_fading, self.m_tint = (
                np.array(value[2:6]), np.array(value[6:10]))
        self.m_tint = self.m_tint + self.m_fading
        return True

    def matrix(self):
        """Where it is, before the size (0x38F490)."""
        own = np.eye(4)
        own[:3, :3], own[:3, 3] = turn_matrix(self.m_turn), self.m_place
        turn, pivot = np.eye(4), self.m_emitter.m_pivot
        if self.m_emitter.m_swing:
            turn[:3, :3] = turn_matrix(self.m_swung)
            turn[:3, 3] = pivot - turn[:3, :3] @ pivot
        turn[:3, 3] += self.m_shift
        return turn @ self.m_start @ own

    def cell(self):
        """How far its part of the picture is from the first (0x38FA80)."""
        if not self.m_emitter.m_frames:
            return 0.0, 0.0
        across, down = self.m_emitter.m_cells
        return self.m_frame % across / across, self.m_frame // down / down


class c_effect:
    """A running effect. `mask` picks the tracks, as in 0x3899D0."""

    def __init__(self, data, mask=1, chooser=random):
        self.m_chooser, self.m_frame = chooser, -1
        self.m_running = []         # [track, waited, rounds, particles]
        if data[:4] == arcade.MAGIC:
            self._of_the_arcade(data, mask)
            return
        if data[:4] != b' ZBE':
            raise ValueError('not an effect file')
        head, = struct.unpack_from('<I', data, 8)
        self.m_faces = struct.unpack_from('<I', data, 0x10)[0] == 1
        count, = struct.unpack_from('<I', data, 0x1C)
        size, names = struct.unpack_from('<2I', data, head)
        names = [data[head + 8 + 16 * index:head + 24 + 16 * index].split(
            b'\0')[0].decode('ascii') for index in range(names)]
        self.m_tracks = []
        for index in range(count):
            at = TRACKS + TRACK_SIZE * index
            number, = struct.unpack_from('<H', data, at)
            wanted, start = struct.unpack_from('<2I', data, at + 4)
            if wanted & mask:
                offset, = struct.unpack_from(
                    '<I', data, head + 0x108 + 4 * number)
                place = np.array(struct.unpack_from(
                    '<16f', data, at + 16)).reshape(4, 4).T
                self.m_tracks.append(
                    (start, place, c_emitter(data, offset, names[number])))

    def _of_the_arcade(self, data, mask):
        effect, self.m_tracks = arcade.parse_effect(data), []
        self.m_faces = effect.whole
        for track in effect.tracks:
            if track.mask & mask:
                place = np.eye(4)
                place[:3, :3] = turn_matrix(track.turn) * track.size
                place[:3, 3] = track.place
                self.m_tracks.append((track.start, place, c_arcade_emitter(
                    effect.elements[track.element],
                    arcade_name(data, track.element))))

    def step(self):
        """One frame; false once nothing is left (0x3905A0, 0x38FE60)."""
        self.m_frame += 1
        self.m_running += [[place, emitter, 0, 0, []] for start, place, emitter
                           in self.m_tracks if start == self.m_frame]
        for running in self.m_running:
            _place, emitter, waited, rounds, particles = running
            if waited >= 0:
                if waited == 0:
                    particles += [c_particle(emitter, self.m_chooser)
                                  for _ in range(emitter.m_count)]
                    rounds += emitter.m_times > 0
                waited += 1
                if waited == emitter.m_every:
                    waited = -1 if rounds == emitter.m_times else 0
            running[2:] = waited, rounds, [
                particle for particle in particles if particle.step()]
        return self.m_frame < max(
            start for start, _place, _emitter in self.m_tracks) or any(
            running[2] >= 0 or running[4] for running in self.m_running)

    def copies(self):
        """A `c_copy` of each."""
        for place, emitter, _waited, _rounds, particles in self.m_running:
            for particle in particles:
                yield c_copy(
                    emitter.m_name, place @ particle.matrix(), particle.m_size,
                    particle.m_tint, emitter.m_mode,
                    emitter.m_align == FACING, particle.cell(),
                    emitter.m_hides)
