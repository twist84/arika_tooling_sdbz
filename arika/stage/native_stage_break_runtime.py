"""Debris and shake motion for EU-beta stage objects, in memory only.

Reproduces the 'wall' and 'inner_wall' break families: creation 0x26AD30 and
0x26BCC0, update 0x26B8D0 and its identical copy 0x26C910. Shaking reproduces
0x241310 and 0x2413A0. tests/stage_break_oracle.py runs the original code beside
this model.

Motion is rounded to float32 like the original, because a piece that bounces
once falls back to almost exactly zero height, and rounding decides whether it
bounces again there. The console truncates instead of rounding, so such a
piece can still settle one bounce sooner or later than on real hardware.

Pieces live in the space of their group. The group is placed exactly like the
broken object's first mesh node, and height zero of that space is the ground
the pieces bounce on. Particles are reported as an ID, a position and a scale.
"""
import math
import struct

from arika.stage.native_stage_break_effects import (
    SPEED_VALUES, SPIN_VALUES, native_break_class)

PIECE_SLOTS = 8
LIFE = 120.0
FADE_LIFE = 20.0
RANDOM_MULTIPLIER = 0x5851F42D4C957F2D
MASK64 = 0xFFFFFFFFFFFFFFFF
UNIT = 2.0 ** -14 + 2.0 ** -29  # 0x38800100, about 2/32767
NEAR_ZERO = 1e-5
BOUNCE = -0.25
SLIDE = 0.30000001192092896  # also the slowest bounce that keeps moving
SHAKE_AMPLITUDE, SHAKE_DECAY, SHAKE_FREQUENCY = 0.4, 0.035, 25.0


def _single(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


class c_native_random:
    """The game's generator, 0x190450: a 64-bit LCG returning bits 32 to 62."""

    def __init__(self, state=0):
        self.m_state = state & MASK64

    def next(self):
        self.m_state = self.m_state * RANDOM_MULTIPLIER + 1 & MASK64
        return self.m_state >> 32 & 0x7FFFFFFF

    def fraction(self):
        """Zero to one."""
        return (self.next() & 0x7FFF) * UNIT / 2

    def spread(self):
        """Minus one to one."""
        return (self.next() & 0x7FFF) * UNIT - 1

    def choose(self, count):
        return (self.next() >> 5) % count


def quaternion_product(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return [aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
            aw * bw - ax * bx - ay * by - az * bz]


def quaternion_matrix(quaternion):
    """Rotation matrix rows for column vectors."""
    x, y, z, w = quaternion
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]


def _rotate(rows, vector):
    return [sum(a * b for a, b in zip(row, vector)) for row in rows]


def _unrotate(rows, vector):
    return [sum(rows[k][i] * vector[k] for k in range(3)) for i in range(3)]


def _nonzero(vector):
    return any(abs(value) > NEAR_ZERO for value in vector)


def turn_piece(piece, step):
    """0x2443E0 and 0x244350: spin about the piece's own axis, unnormalised."""
    half = piece['spin'] * step / 2
    turned = quaternion_product(piece['rotation'], [
        value * math.sin(half) for value in piece['axis']] + [math.cos(half)])
    length = math.sqrt(sum(value * value for value in turned))
    piece['rotation'] = [value / length if length else 0.0 for value in turned]


class c_native_stage_debris:
    """One broken object's debris.

    `pieces` maps each name in the class's piece table to its translation and
    rotation in the group. `placement` is the group in the world: translation,
    rotation quaternion and scale. `hit` is the world position of the hit.
    """

    def __init__(self, class_name, pieces, placement, hit, random=None, power=1.0):
        info = native_break_class(class_name)
        if not info['motion_recovered']:
            raise ValueError('debris motion of %s is not recovered' % class_name)
        self.m_info = info
        self.m_random = random or c_native_random()
        self.m_translation = [float(v) for v in placement['translation']]
        self.m_scale = [float(v) for v in placement['scale']]
        self.m_rotation = quaternion_matrix(placement['rotation'])
        self.m_life = LIFE
        self.m_alpha = 1.0
        self.m_running = True
        self.m_particles = []
        self.m_pieces = []
        # As in the other models: a hidden group, an animal let loose.
        self.m_hidden, self.m_creature = False, None
        inner = info['family'] == 'inner_wall'
        originals = {}
        delay = 0.0
        for slot, name in enumerate(info['pieces']):
            source = originals.get(name)
            if source is None:
                source = {
                    'translation': [float(v) for v in pieces[name]['translation']],
                    'rotation': [float(v) for v in pieces[name]['rotation']],
                    # Never refreshed while creating: jitter leaves it alone.
                    'world': self._world(pieces[name]['translation'])}
                originals[name] = source
            piece = source
            if slot >= info['piece_count']:
                piece = {'translation': list(source['translation']),
                         'rotation': list(source['rotation']),
                         'world': list(source['world'])}
            piece.update(name=name, slot=slot, copy=piece is not source)
            crumbles = slot < info['crumble_count']
            if crumbles:
                delay = self._crumble(piece, slot, delay, inner)
            else:
                self._fly(piece, slot, hit, power, inner)
                delay = 0.0
            side = self.m_random.spread()
            piece['axis'] = [1.0, side, 0.0]
            if inner and not self.m_random.choose(2):
                piece['axis'][0] = -1.0
            piece['spin'] = 0.05 + SPIN_VALUES[crumbles][slot] * (
                0.1 * (self.m_random.choose(10) + 1))
            for key in ('translation', 'velocity', 'gravity', 'drag', 'axis'):
                piece[key] = [_single(value) for value in piece[key]]
            piece['spin'] = _single(piece['spin'])
            self.m_pieces.append(piece)
        if not inner:
            self._particle(list(hit))

    def _world(self, translation):
        scaled = [a * b for a, b in zip(translation, self.m_scale)]
        return [a + b for a, b in zip(
            _rotate(self.m_rotation, scaled), self.m_translation)]

    def _particle(self, position, drop=0.0, scale=1.0):
        position[1] -= drop
        self.m_particles.append({
            'effect': self.m_info['particles'][0], 'position': position,
            'scale': scale})

    def _fly(self, piece, slot, hit, power, inner):
        random = self.m_random
        for axis in (2, 1, 0):
            piece['translation'][axis] += 2 * random.spread()
        away = inner and not random.choose(2)
        flat = [hit[0] - piece['world'][0], 0.0, hit[2] - piece['world'][2]]
        length = math.hypot(flat[0], flat[2])
        if length:
            flat = [value / length * (-1 if away else 1) for value in flat]
        turn = math.pi / 4 * random.spread()
        speed = power * SPEED_VALUES[self.m_info['family']][slot]
        velocity = [
            (math.cos(turn) * flat[0] - math.sin(turn) * flat[2]) * speed,
            2 + 1.5 * random.fraction(),
            (math.cos(turn) * flat[2] + math.sin(turn) * flat[0]) * speed]
        piece['velocity'] = _unrotate(self.m_rotation, velocity)
        piece['gravity'] = [0.0, -0.15, 0.0]
        piece['drag'] = [value * -0.001 for value in piece['velocity']]
        piece['delay'] = 0.0
        piece['crumbles'] = False
        if not inner and slot == 0:
            self._particle(list(piece['world']), 8.0)

    def _crumble(self, piece, slot, previous, inner):
        random = self.m_random
        forward = 0.234 * random.fraction()
        piece['velocity'] = [0.002 * random.spread(), 0.0, forward]
        piece['gravity'] = [0.0, -0.025, 0.0]
        piece['drag'] = [0.0, -0.04, 0.014]
        piece['delay'] = previous + (
            random.choose(5) if inner else random.choose(10) + 5)
        piece['crumbles'] = True
        if inner and slot % 4:
            self._particle(list(piece['world']), 8.0, 0.7)
        elif not inner and slot % 4 == 0:
            self._particle(list(piece['world']), 8.0)
        return piece['delay']

    def update(self, frame_seconds=1 / 60):
        """Run one update; False once the effect has ended."""
        if not self.m_running:
            return False
        step = _single(60 * _single(frame_seconds))
        self.m_life = _single(self.m_life - step)
        if self.m_life <= 0:
            self.m_running = False
            return False
        for piece in self.m_pieces:
            if piece['delay'] > 0:
                piece['delay'] = _single(piece['delay'] - step)
            else:
                self._move(piece, step)
        if self.m_life <= FADE_LIFE:
            self.m_alpha = max(0.0, self.m_life / FADE_LIFE)
        return True

    @staticmethod
    def _move(piece, step):
        velocity = piece['velocity']
        for force in (piece['gravity'], piece['drag']):
            if _nonzero(force):
                for axis in range(3):
                    velocity[axis] = _single(
                        velocity[axis] + _single(force[axis] * step))
        # The original adds the velocity once per update, whatever the step.
        position = [_single(a + b) for a, b in zip(piece['translation'], velocity)]
        if position[1] < 0:
            position[1] = 0.0
            for axis, factor in enumerate((SLIDE, BOUNCE, SLIDE)):
                velocity[axis] = _single(velocity[axis] * factor)
            piece['drag'][0] = piece['drag'][2] = 0.0
            piece['spin'] = _single(piece['spin'] * _single(0.4))
            if velocity[1] < SLIDE:
                piece['spin'] = 0.0
                piece['velocity'] = [0.0] * 3
                piece['gravity'] = [0.0] * 3
                piece['drag'] = [0.0] * 3
                piece['crumbles'] = False
        piece['translation'] = position
        turn_piece(piece, step)


class c_native_stage_shake:
    """Vertical shake of a hit object: a fading 25 Hz sine on its height."""

    def __init__(self, height=0.0):
        self.m_base = height
        self.m_time = 0.0
        self.m_amplitude = SHAKE_AMPLITUDE
        self.m_height = height
        self.m_running = True

    def update(self, frame_seconds=1 / 60):
        if not self.m_running:
            return False
        self.m_time += frame_seconds
        self.m_amplitude = max(0.0, self.m_amplitude - SHAKE_DECAY)
        if self.m_amplitude <= 0:
            self.m_height = self.m_base
            self.m_running = False
        else:
            self.m_height = self.m_base + self.m_amplitude * math.sin(
                2 * math.pi * SHAKE_FREQUENCY * self.m_time)
        return self.m_running
