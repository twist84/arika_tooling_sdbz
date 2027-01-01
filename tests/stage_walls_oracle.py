"""Run the original sweep of a ball beside `arika/stage/stage_walls.py`.

0x1A4F90 of the EU-beta ELF and all of its polygon code (0x1A5FC0, 0x1A7280,
0x1A6A60, 0x1A79D0) go over the objects of a real stage, which the model has
already put in place. ELF and stage files are supplied locally.
"""
import argparse
import math
from pathlib import Path
import random
import struct

import folders  # noqa: F401, finds the tools
from arika.stage.stage_walls import BREAKS, EVENT, FLOOR, WALL, read_walls
from arika.formats.stages import parse_hit, parse_stg
from stage_break_oracle import STACK, c_break_oracle

SWEEP, OBJECT_SWEEP, RESET = 0x1A4F90, 0x1A5FC0, 0x1A5B30
SHOT_SWEEP = 0x1A9DC0                           # that of shots
IN_THE_WAY = 0x1AB230                           # that of the camera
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
        flags = one.m_flags                         # as 0x23CE38 marks it
        mark = (flags & 2 and 0x100000) | (flags & 4 and 0x80000)
        if not flags & 1 and one.m_kind & 4:
            mark |= 0x180000
        ee.write_int(at + 0xC4, mark, 4)
        ee.write(at + 0xCC, struct.pack('<5f', one.m_radius,
                                        *one.m_center, 1))
        return at

    def strikes(self, objects, start, end, radius):
        """0x3D1450 and 0x3D1790: all that a shot meets on its way, and where.

        First what breaks, then walls and floors, as 0x2AE540 asks for them.
        """
        ee = self.m_ee
        ee.write_int(self.m_table + 0x1C, SHOT_SWEEP, 4)
        shot, piece, contact, control, breaks, solid = (
            ee.allocate(0x600) for _each in range(6))
        methods = ee.allocate(0x200)
        ee.write_int(breaks, 0x4E3940, 4)
        ee.write_int(solid, 0x4E3940, 4)
        ee.write_int(shot, methods, 4)
        ee.write_int(methods + 0x78, 0xF60000, 4)
        ee.m_stubs[0xF60000] = lambda *_: contact + 0x200
        ee.m_stubs[0x3CFB50] = lambda *_: 0
        ee.write(shot + 0x565, b'\1')
        ee.write_int(shot + 0x560, piece, 4)
        ee.write_int(shot + 0x500, 4, 4)
        ee.write_int(shot + 0x558, contact + 0x300, 4)
        ee.write(shot + 0x2D0, struct.pack('<4f', *(
            b - a for a, b in zip(start, end)), 1))
        ee.write(piece, struct.pack('<8f', *start, 1, *end, 1))
        ee.write(piece + 0x24, struct.pack('<3f', *[radius] * 3))
        links = {breaks: breaks + 4, solid: solid + 4}
        for one in objects:
            at = self._place(one)
            ee.write_int(at + 0xC8, 0x10000, 4)
            world = breaks if one.m_flags & 1 else solid
            ee.write_int(links[world], at, 4)
            links[world] = at + 8
            ee.write_int(at + 8, 0, 4)
        met = []
        for function, world, more in (
                (0x3D1450, breaks, (0, 2, contact)),
                (0x3D1790, solid, (contact,))):
            while True:
                found = ee.call(function, control, shot, world, *more)
                if not found:
                    break
                met.append((next(one for one in objects if (
                    self._place(one) == found)), struct.unpack(
                        '<3f', ee.read(contact + 0x20, 12))))
        return met

    def reached(self, one, start, middle, radius):
        """0x1AB230: is an object in the way of a ball? For the camera."""
        ee, at = self.m_ee, self._place(one)
        first, second, *_rest = self.m_points
        ee.write(first, struct.pack('<4f', *start, 1))
        ee.write(second, struct.pack('<4f', *middle, 1))
        return bool(ee.call(IN_THE_WAY, at, 0, second, first,
                            floats=(radius,)) & 0xFF)

    def smashed(self, things, middle, hand, radius):
        """0x1A4C10, as 0x2AE200 asks: the first that a blow meets, where."""
        ee, link = self.m_ee, self.m_world + 4
        ee.write_int(self.m_world, 0x4E3940, 4)
        ee.write_int(self.m_table + 0x1C, SHOT_SWEEP, 4)
        one, two, spot, normal, _more = self.m_points
        ee.write(one, struct.pack('<4f', *middle, 1))
        ee.write(two, struct.pack('<4f', *hand, 1))
        for thing in things:
            at = self._place(thing)
            ee.write_int(at + 0xC8, 0x10000, 4)
            ee.write_int(link, at, 4)
            link = at + 8
        ee.write_int(link, 0, 4)
        met = self._blow(one, two, spot, normal, radius)
        return met and (next(thing for thing in things if (
            self._place(thing) == met)), struct.unpack(
                '<3f', ee.read(spot, 12)))

    def _blow(self, one, two, spot, normal, radius):
        """Its last arguments are in registers that `call` does not fill."""
        ee = self.m_ee
        code = ee.allocate(0x40)
        for index, (register, value) in enumerate((
                (8, one), (9, two), (10, spot), (11, normal))):
            ee.write_int(code + 8 * index, 0x3C000000 | register << 16 | (
                value >> 16), 4)
            ee.write_int(code + 8 * index + 4, 0x34000000 | register << 21 | (
                register << 16) | value & 0xFFFF, 4)
        ee.write_int(code + 32, 0x08000000 | 0x1A4C10 >> 2, 4)
        ee.write_int(code + 36, 0, 4)
        return ee.call(code, self.m_world, 4, 0, 0, floats=(radius,))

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
        one = chooser.choice([
            one for one in walls.m_objects if one.m_kind & kind])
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


def compare_shots(elf, walls, count=60, seed=0):
    """Shots that fly on until they meet something: when, what and where.

    Returns how many met something that breaks, a wall or floor, nothing, and
    how many differ, which are those that graze a corner.
    """
    chooser, native = random.Random(seed), c_native_walls(elf)
    met = dict(breaks=0, solid=0, nothing=0, graze=0)
    while sum(met.values()) < count:
        radius = chooser.choice((4.0, 10.0))
        goal = chooser.choice(chooser.choice(chooser.choice(
            walls.m_objects).m_polygons).m_points)
        way = [chooser.uniform(-1, 1), chooser.uniform(-0.6, 0.3),
               chooser.uniform(-1, 1)]
        size = math.hypot(*way) / chooser.choice((2.0, 5.0, 13.0))
        way = [one / size for one in way]
        end = tuple(a + chooser.uniform(-8, 8) - 6 * b
                    for a, b in zip(goal, way))
        if walls.crowded(end, radius):
            continue
        what = 'nothing'
        for frame in range(12):
            start, end = end, tuple(a + b for a, b in zip(end, way))
            near = [one for one in walls.m_objects if math.dist(
                start, one.m_center) < one.m_radius + 50]
            theirs = native.strikes(near, start, end, radius)
            theirs = [one for one in theirs if one[0].m_flags & 1] or theirs
            ours = walls.strike(start, end, radius)
            if {id(one) for one, _spot in theirs} != {
                    id(one) for one, _spot in ours}:
                what = 'graze'
                break
            if ours:
                what = 'breaks' if ours[0][0].m_flags & 1 else 'solid'
                break
        met[what] += 1
    return met


def _balls(walls, count, seed, kinds, flags):
    """Balls near the polygons of some objects, and where they go."""
    chooser = random.Random(seed)
    things = [one for one in walls.m_objects if (
        one.m_kind & kinds and one.m_flags & flags == flags)]
    for _ in range(count):
        one = chooser.choice(things)
        points = chooser.choice(one.m_polygons).m_points
        parts = [chooser.random() for _ in points]
        spot = [sum(part * point[axis] for part, point in zip(
            parts, points)) / sum(parts) for axis in range(3)]
        middle = tuple(a + chooser.uniform(-7, 7) for a in spot)
        yield (one, middle, tuple(a + chooser.uniform(-9, 9) for a in middle),
               chooser.uniform(1, 5))


def compare_blows(elf, walls, count=400, seed=0):
    """Balls of blows near things that break: which meet, and which differ.

    Those are `differs` that graze it, and `elsewhere` those that touch it more
    than 1 from the original's place.
    """
    native = c_native_walls(elf)
    met = dict(hit=0, missed=0, differs=0, elsewhere=0)
    for one, middle, hand, radius in _balls(walls, count, seed, EVENT, BREAKS):
        theirs = native.smashed([one], middle, hand, radius)
        ours = walls._touched(one, middle, hand, radius)
        met['differs' if bool(theirs) != bool(ours) else 'missed' if (
            not ours) else 'hit' if math.dist(
                theirs[1], ours[0]) < 1 else 'elsewhere'] += 1
    return met


def compare_views(elf, walls, count=400, seed=0):
    """What is in the way of the camera."""
    native = c_native_walls(elf)
    met = dict(hit=0, missed=0, differs=0)
    for one, middle, start, radius in _balls(
            walls, count, seed, WALL | FLOOR | EVENT, 0):
        theirs = native.reached(one, start, middle, radius)
        ours = one.hides(start, middle, radius)
        met['differs' if theirs != ours else 'hit' if ours else 'missed'] += 1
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
