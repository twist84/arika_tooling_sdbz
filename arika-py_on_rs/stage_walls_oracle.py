"""Run the original sweep of a ball beside `arika_stage_walls.py`.

0x1A4F90 of the EU-beta ELF and all of its polygon code (0x1A5FC0, 0x1A7280,
0x1A6A60, 0x1A79D0) go over the objects of a real stage, which the model has
already put in place. ELF and stage files are supplied locally.
"""
import argparse
import math
from pathlib import Path
import random
import struct

from arika_stage_walls import FLOOR, WALL, read_walls
from arika_stages import parse_hit, parse_stg
from stage_break_oracle import STACK, c_break_oracle

SWEEP, OBJECT_SWEEP, RESET = 0x1A4F90, 0x1A5FC0, 0x1A5B30
SHOT_SWEEP, SHOT = 0x1A9DC0, 0x10004            # and what a shot asks with
MASKS = {FLOOR: (0x300, 0x80022), WALL: (0x500, 0x80011)}


class c_native_walls:
    def __init__(self, elf):
        self.m_ee = ee = c_break_oracle(elf)
        self.m_world, table = ee.allocate(0x40), ee.allocate(0x40)
        ee.write_int(table + 0x20, OBJECT_SWEEP, 4)
        self.m_table, self.m_placed = table, {}
        matrix = ee.allocate(0x40)
        for index in range(4):
            ee.write_float(matrix + 20 * index, 1.0)
        self.m_points = [ee.allocate(16) for _ in range(5)]
        ee.m_stubs.update({
            0x1A0A30: lambda *_: matrix, 0x1A86D0: lambda *_: matrix,
            0x1A99D0: lambda *_: 0, 0x1A2E10: self._copy})

    def _copy(self, _matrix, source, target, *_):
        self.m_ee.write(target, self.m_ee.read(source, 16))

    def _place(self, one):
        ee = self.m_ee
        if one in self.m_placed:
            return self.m_placed[one]
        at = self.m_placed[one] = ee.allocate(0x100)
        points = [point for polygon in one.m_polygons
                  for point in polygon.m_points]
        corners = ee.allocate(16 * len(points))
        polygons = ee.allocate(32 * len(one.m_polygons))
        ee.write(corners, b''.join(
            struct.pack('<4f', *point, 1) for point in points))
        first = 0
        for index, polygon in enumerate(one.m_polygons):
            ee.write(polygons + 32 * index, struct.pack(
                '<4I4f', len(polygon.m_points), first, 0, 0,
                *polygon.m_normal, 1))
            first += len(polygon.m_points)
        for offset, value in ((0, self.m_table), (12, len(one.m_polygons)),
                              (16, corners), (20, polygons),
                              (0xC0, one.m_kind)):
            ee.write_int(at + offset, value, 4)
        ee.write(at + 0xCC, struct.pack('<5f', one.m_radius,
                                        *one.m_center, 1))
        return at

    def strikes(self, one, start, end, radius):
        """0x1A9DC0: where a shot touches one object, or None."""
        ee, at = self.m_ee, self._place(one)
        first, last, stop, touch, normal = self.m_points
        ee.write(first, struct.pack('<4f', *start, 1))
        ee.write(last, struct.pack('<4f', *end, 1))
        met = ee.call(SHOT_SWEEP, at, SHOT, first, last, stop, touch, normal,
                      floats=(radius,))
        return struct.unpack('<3f', ee.read(touch, 12)) if met else None

    def sweep(self, kind, objects, start, end, radius):
        """Where the ball stops, which way that faces, and on what."""
        ee, link = self.m_ee, self.m_world + 4
        for one in objects:
            at = self._place(one)
            ee.write_int(link, at, 4)
            link = at + 8
        ee.write_int(link, 0, 4)
        ee.call(RESET, self.m_world)
        one, two, stop, touch, normal = self.m_points
        ee.write(one, struct.pack('<4f', *start, 1))
        ee.write(two, struct.pack('<4f', *end, 1))
        ee.write_int(STACK, touch, 4)
        ee.write_int(STACK + 8, normal, 4)
        mask, flags = MASKS[kind]
        met = ee.call(SWEEP, self.m_world, mask, kind, 0, flags, one, two,
                      stop, floats=(radius,))
        if not met:
            return None
        return (*(struct.unpack('<3f', ee.read(at, 12))
                  for at in (stop, normal)), next(
                      one for one in objects if self._place(one) == met))


def compare(elf, walls, count=300, seed=0, tolerance=0.02):
    """Random balls near the polygons of a stage; returns what they met.

    At a corner of two faces the last bit of a number decides whether the ball
    touches both in one point. Those cases, where the results are less than 1
    apart, are counted as `rounding`.
    """
    chooser, native = random.Random(seed), c_native_walls(elf)
    met = dict(floors=0, walls=0, nothing=0, rounding=0, turned=0)
    for _ in range(count):
        kind = chooser.choice((FLOOR, WALL))
        radius = {FLOOR: 1.5, WALL: 3.5}[kind]
        one = chooser.choice(walls.m_kinds[kind][0])
        points = chooser.choice(one.m_polygons).m_points
        parts = [chooser.random() for _ in points]
        x, y, z = (sum(part * point[axis] for part, point in zip(
            parts, points)) / sum(parts) for axis in range(3))
        angle = chooser.uniform(0, 2 * math.pi)
        step = chooser.choice((0, 0.5, 2.5))
        dx, dz = step * math.cos(angle), step * math.sin(angle)
        if kind == FLOOR:
            start = x, y + chooser.uniform(5, 15), z
            end = x + dx, y - chooser.uniform(-3, 9), z + dz
        else:
            away = chooser.uniform(0, 5)
            start = (x + away * math.cos(angle), y + chooser.uniform(-3, 3),
                     z + away * math.sin(angle))
            turn = angle + chooser.uniform(-2, 2) + math.pi
            end = (start[0] + step * math.cos(turn), start[1] + chooser.choice(
                (0, 0, 1, -2)), start[2] + step * math.sin(turn))
        near = [thing for thing in walls._around(kind, start, end, radius)]
        left = native.sweep(kind, near, start, end, radius)
        right = (walls.floor if kind == FLOOR else walls.wall)(
            start, end, radius)
        apart = 0.0 if left is right else math.inf if (
            left is None or right is None) else math.dist(left[0], right)
        if apart > (1 if kind == WALL else tolerance):
            raise AssertionError('%s from %r to %r: %r, not %r' % (
                {FLOOR: 'floor', WALL: 'wall'}[kind], start, end, left, right))
        if apart > tolerance:
            met['rounding'] += 1
            continue
        if left is not None and (left[2].m_flags != right.m_flags or math.dist(
                left[1], right.m_normal) > tolerance):
            met['turned'] += 1
        met['nothing' if left is None else
            {FLOOR: 'floors', WALL: 'walls'}[kind]] += 1
    return met


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('elf', type=Path)
    parser.add_argument('stage', type=Path, help='the .stg beside its .hit')
    parser.add_argument('--count', type=int, default=300)
    args = parser.parse_args()
    walls = read_walls(parse_stg(args.stage.read_bytes()),
                       parse_hit(args.stage.with_suffix('.hit').read_bytes()))
    print(compare(args.elf.read_bytes(), walls, args.count))


if __name__ == '__main__':
    main()
