"""The floors and walls of a stage, as a fighter meets them.

A `.hit` file holds small objects of flat polygons, and the `.stg` file says
where they are. A ball going from one point to another is stopped by them:
`floor` rests it on top, `wall` pushes it out sideways, so it slides along.
From 0x1A4F90 and 0x1A5FC0; see `research/NATIVE_FIGHT_MOVEMENT.md`.
"""
import math

import numpy as np

from arika.stage.crates import crate_of
from arika.formats.models import local_matrix, quaternion
from arika.stage.planet import part_of

WALL, FLOOR, EVENT = 1, 2, 4        # EVENT: what shots meet
HIDES = 8                           # of these, what may hide a fighter
TINY = 1e-5
# Of a reference in the `.stg` file: nobody is slammed on it (0x30D8C0), and
# one is moved up or down by it even when going level (0x1D0BB0).
SOFT, LIFTS = 0x20, 0x80
# Also there (0x23CE38): it breaks; shots, or fighters, do not meet it.
BREAKS, NOT_SHOTS, NOT_FIGHTERS = 1, 2, 4
NOT_IN_THE_WAY, FADES = 0x40, 0x100     # of the camera, and how it goes


def sub(a, b):
    return a[0] - b[0], a[1] - b[1], a[2] - b[2]


def add(a, b, scale=1.0):
    return a[0] + b[0] * scale, a[1] + b[1] * scale, a[2] + b[2] * scale


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def unit(a):
    length = math.sqrt(dot(a, a))
    return (a[0] / length, a[1] / length, a[2] / length) if length else a


def nearest(point, start, end):
    """The point of a line that is closest to another one."""
    # Written out, as it is asked for thousands of times in a second.
    px, py, pz = point
    x, y, z = start
    ax, ay, az = end
    ax, ay, az = ax - x, ay - y, az - z
    square = ax * ax + ay * ay + az * az
    if square <= TINY * TINY:
        return start
    part = ((px - x) * ax + (py - y) * ay + (pz - z) * az) / square
    return (x + ax * part, y + ay * part, z + az * part) if (
        0 <= part <= 1) else start if part < 0 else end


def meets(start, end, origin, normal):
    """Where a line goes through a plane from the front, or None."""
    height, down = dot(sub(start, origin), normal), dot(
        sub(end, start), normal)
    if height < TINY or abs(down) < TINY or not 0 <= -height / down <= 1:
        return None
    return add(start, sub(end, start), -height / down)


class c_stop(list):
    """Where a ball stops, which way that side faces, and flags of it."""

    def __init__(self, place, normal=(0.0, 1.0, 0.0), flags=0):
        super().__init__(place)
        self.m_normal, self.m_flags = tuple(normal), flags


def side_of(stop):
    """Which way something that stopped one faces, and its flags."""
    return None if stop is None else (
        getattr(stop, 'm_normal', (0.0, 1.0, 0.0)), getattr(
            stop, 'm_flags', 0))


class c_polygon:
    def __init__(self, points, normal):
        self.m_points, self.m_normal = points, normal
        across, deep = [x for x, _y, _z in points], [z for _x, _y, z in points]
        self.m_box = min(across), max(across), min(deep), max(deep)

    def beside(self, start, end, radius):
        """Seen from above, is it out of reach of a ball on that way?"""
        left, right, back, front = self.m_box
        return (start[0] < left - radius and end[0] < left - radius) or (
            start[0] > right + radius and end[0] > right + radius) or (
            start[2] < back - radius and end[2] < back - radius) or (
            start[2] > front + radius and end[2] > front + radius)

    def height(self, point):
        (x, y, z), (a, b, c) = self.m_points[0], self.m_normal
        return (point[0] - x) * a + (point[1] - y) * b + (point[2] - z) * c

    def covers(self, point):
        """Is a point of its plane inside of it (0x1A8FB0)?"""
        (px, py, pz), (nx, ny, nz) = point, self.m_normal
        x, y, z = self.m_points[-1]
        ax, ay, az = x - px, y - py, z - pz
        for x, y, z in self.m_points:
            bx, by, bz = x - px, y - py, z - pz
            if (ay * bz - az * by) * nx + (az * bx - ax * bz) * ny + (
                    ax * by - ay * bx) * nz < 0:
                return False
            ax, ay, az = bx, by, bz
        return True

    def edges(self):
        return zip(self.m_points, self.m_points[1:] + self.m_points[:1])

    def closest(self, point):
        """The point of it that is closest, and whether that is inside."""
        spot = add(point, self.m_normal, -self.height(point))
        if self.covers(spot):
            return spot, True
        return min((nearest(point, *edge) for edge in self.edges()),
                   key=lambda one: math.dist(point, one)), False

    def reached(self, start, middle, radius):
        """0x1AB230: is it met on the way from a point to a ball?"""
        near = self.height(middle)
        if abs(near) <= radius and self.covers(
                add(middle, self.m_normal, -near)):
            return True
        far = self.height(start)
        if near > 0 and far > radius or near < 0 and far < -radius:
            return False
        foot, begins = add(start, self.m_normal, -far), start
        if not (near < 0 and far < 0 or near > 0 and far > 0 or (
                near == far == 0)):
            along = sub(middle, start)
            down = dot(along, self.m_normal)
            if abs(down) >= TINY and 0 <= -far / down <= 1:
                foot = begins = add(start, along, -far / down)
        if self.covers(foot):
            return True
        # 0x1AAD70: only where its border is closest to the beginning counts.
        border = min((nearest(begins, *edge) for edge in self.edges()),
                     key=lambda one: math.dist(begins, one))
        return math.dist(border, nearest(border, middle, start)) <= radius

    def touched(self, start, way, last, radius):
        """How far along its way a ball first touches it, where, and whether
        that is inside; or None."""
        def far(part):
            point = add(start, way, part)
            return math.dist(point, self.closest(point)[0])
        steps = max(2, math.ceil(math.sqrt(dot(way, way)) * last))
        before = 0.0
        for step in range(steps + 1):
            part = last * step / steps
            if far(part) <= radius:
                break
            before = part
        else:
            return None
        if not part and not self.closest(start)[1] and far(last) > radius:
            return None                     # it leaves an edge
        if part:
            for _half in range(16):
                middle = (before + part) / 2
                if far(middle) <= radius:
                    part = middle
                else:
                    before = middle
        return part, *self.closest(add(start, way, part))


class c_hit_object:
    def __init__(self, name, kind, center, radius, polygons, flags=0):
        self.m_name, self.m_kind, self.m_flags = name, kind, flags
        self.m_center, self.m_radius = center, radius
        self.m_polygons, self.m_part = polygons, None
        self.m_control = None           # the node that breaks with it
        self.m_crate = None             # what stands in the training room
        self.m_halves = ()              # (node, is it there once that broke)
        self.m_group = None             # the node that it hangs with

    def moved(self, matrix):
        """The same, taken elsewhere by a matrix that keeps its shape."""
        turn, way = matrix[:3, :3].T, matrix[:3, 3]
        polygons = [c_polygon(
            [tuple(point) for point in (
                np.array(one.m_points) @ turn + way).tolist()],
            tuple((np.array(one.m_normal) @ turn).tolist()))
            for one in self.m_polygons]
        out = c_hit_object(self.m_name, self.m_kind, tuple((np.array(
            self.m_center) @ turn + way).tolist()), self.m_radius, polygons,
            self.m_flags)
        out.m_part, out.m_control = self.m_part, self.m_control
        return out

    def near(self, start, end, radius):
        gap = sub(self.m_center, nearest(self.m_center, start, end))
        return dot(gap, gap) <= (2 * radius + self.m_radius) ** 2

    def hides(self, start, middle, radius):
        """0x1AB230: is it in the way from a point to a ball?"""
        return self.near(start, middle, radius) and any(
            polygon.reached(start, middle, radius)
            for polygon in self.m_polygons)

    def rest(self, start, end, radius):
        """0x1A5FC0 for floors: the ball sits on top, or None."""
        found = touch = facing = None
        for polygon in self.m_polygons:
            normal, origin = polygon.m_normal, polygon.m_points[0]
            if polygon.beside(start, end, radius + 0.01) or (
                    polygon.height(start) < 0):
                continue
            height = polygon.height(end)
            if height > radius:
                continue
            if height < 0:
                spot = meets(start, end, origin, normal)
                if spot is None:
                    continue
            else:                               # straight up or down to it
                spot = (meets(add(end, (0, radius, 0)),
                              add(end, (0, -radius, 0)), origin, normal) or
                        (end[0], end[1] - radius, end[2]))
            above = add(spot, (0, 100.0, 0))
            middle = meets(above, spot, add(origin, normal, radius), normal)
            foot = middle and add(middle, normal, -radius)
            if middle is None or not polygon.covers(foot):
                middle, foot = self._on_edge(
                    polygon, spot, start, end, above, radius)
                # Two faces that meet there count as one.
                if middle and touch and dot(
                        sub(foot, touch), sub(foot, touch)) < TINY:
                    normal = unit(add(facing, normal))
            if middle is not None:
                end, touch, facing = middle, foot, normal
                found = middle, normal
        return found

    @staticmethod
    def _on_edge(polygon, spot, start, end, above, radius):
        """0x1A8A00, then 0x1A86F0: the ball sits on an edge, and where."""
        square, best, first, touch = radius * radius, 1e7, 1e7, None
        for one, two in polygon.edges():
            gap = sub(start, nearest(start, one, two))
            far = dot(gap, gap)
            if first <= far:
                continue
            point = nearest(spot, one, two)
            gap = sub(point, nearest(point, start, end))
            close = dot(gap, gap)
            if close > square:
                if best < square:
                    continue
            else:
                first = far
            best, touch = close, point
        if best > square:
            return None, None
        way, back = sub(spot, above), sub(above, touch)
        a, b = dot(way, way), 2 * dot(back, way)
        inside = b * b - 4 * a * (dot(back, back) - square)
        if inside < 0:
            return None, None
        part = (-b - math.sqrt(inside)) / (2 * a)
        return add(above, way, part) if 0 <= part <= 1 else None, touch


class c_stage_walls:
    """All objects of a stage; those in `m_gone` are not there now.

    `m_broken` has the nodes that broke, which the match fills.
    """

    def __init__(self, objects):
        everything, self.m_gone, self.m_broken = list(objects), set(), set()
        self.m_objects = [one for one in everything if self._whole(one)]
        self.m_crates = frozenset()     # those that are there
        self.m_houses = []              # what fighters put up, and whose
        self.m_marked = all(one.m_flags & NOT_FIGHTERS for one in (
            self.m_objects) if one.m_kind & FLOOR)
        self.m_kinds, self.m_parts, self.m_moved = {}, {}, {}
        hide = [one for one in everything if one.m_group is not None and (
            not one.m_flags & NOT_IN_THE_WAY)]
        for kind in (WALL, FLOOR, EVENT, HIDES):
            mine = [one for each in (WALL, FLOOR, EVENT) for one in hide
                    if one.m_kind & each] if kind == HIDES else [
                        one for one in everything if one.m_kind & kind]
            self.m_kinds[kind] = mine, np.array(
                [one.m_center for one in mine], float).reshape(-1, 3), np.array(
                [one.m_radius for one in mine], float)

    def groups(self):
        """The nodes that a part of the stage hangs with."""
        return {one.m_group for objects, *_rest in self.m_kinds.values()
                for one in objects if one.m_group is not None and (
                    not one.m_flags & NOT_IN_THE_WAY)}

    def move(self, parts):
        """Take the objects of some parts elsewhere, by a matrix for each."""
        self.m_parts, self.m_moved = parts, {}

    def _around(self, kind, start, end, radius):
        objects, centers, radii = self.m_kinds[kind]
        if self.m_parts:
            centers = centers.copy()
            for part, matrix in self.m_parts.items():
                mine = [one.m_part == part for one in objects]
                centers[mine] = centers[mine] @ matrix[:3, :3].T + (
                    matrix[:3, 3])
        start, along = np.array(start, float), np.subtract(end, start)
        square = float(along @ along)
        gaps = centers - start
        if square > 0:
            parts = np.minimum(np.maximum(gaps @ along / square, 0), 1)
            gaps -= parts[:, None] * along
        gaps *= gaps
        near = gaps.sum(1) <= (2 * radius + radii) ** 2
        return [self._now(objects[index]) for index in near.nonzero()[0]
                if self._there(objects[index])]

    def _whole(self, one):
        """Is it part of the half that shows now?"""
        return all((node in self.m_broken) == later
                   for node, later in one.m_halves)

    def _there(self, one):
        return one.m_name not in self.m_gone and self._whole(one) and (
            one.m_crate is None or one.m_crate in self.m_crates)

    def _now(self, one):
        matrix = self.m_parts.get(one.m_part)
        if matrix is None:
            return one
        if one not in self.m_moved:
            self.m_moved[one] = one.moved(matrix)
        return self.m_moved[one]

    def strike(self, start, end, radius):
        """What a shot meets on its way, and where: 0x3D1450, 0x3D1790.

        First what breaks, else walls and floors. It has to come from behind
        a face, or move against it.
        """
        way = sub(end, start)
        met = [found for one in self._around(EVENT, start, end, radius)
               if one.m_flags & BREAKS and not self._spared(one, NOT_SHOTS)
               for found in self._struck(one, start, end, radius, way)]
        if met:
            return met
        return [found for kind in (WALL, FLOOR)
                for one in self._around(kind, start, end, radius)
                if not self._spared(one, NOT_SHOTS)
                for found in self._struck(one, start, end, radius, way)]

    def smash(self, middle, hand, radius):
        """What the ball of a blow meets on the way to a hand: things that
        break, and where (0x2AE3E0)."""
        for one in self._around(EVENT, middle, hand, radius):
            met = one.m_flags & BREAKS and self._touched(
                one, middle, hand, radius)
            if met:
                yield one, met[0]

    def crowded(self, place, radius):
        """Is anything so close?"""
        return any(math.dist(place, polygon.closest(place)[0]) <= radius
                   for kind in (WALL, FLOOR, EVENT)
                   for one in self._around(kind, place, place, radius)
                   for polygon in one.m_polygons)

    def _spared(self, one, mark):
        """Does it let these through? On the planet all have both marks,
        and what the game does there instead was not looked up."""
        return one.m_flags & mark and not self.m_marked

    def _struck(self, one, start, end, radius, way):
        """0x3D1450: a shot comes from behind a face, or moves against it."""
        met = self._touched(one, start, end, radius)
        if met and (dot(met[1], sub(start, met[0])) < 0 or (
                dot(met[1], way) < 0)):
            yield one, met[0]

    @staticmethod
    def _touched(one, start, end, radius):
        """0x1A9DC0: where a ball meets it, and which way that faces.

        Each polygon that is touched ends the way earlier.
        """
        if not one.near(start, end, radius):
            return None
        way, last, spot, normal = sub(end, start), 1.0, None, None
        for polygon in one.m_polygons:
            heights = polygon.height(start), polygon.height(end)
            if min(heights) > radius or max(heights) < -radius:
                continue
            found = polygon.touched(start, way, last, radius)
            if found is None:
                continue
            last, touch, inside = found
            if not inside and spot is not None and (
                    math.dist(touch, spot) < TINY ** 0.5):
                normal = unit(add(normal, polygon.m_normal))
            else:
                normal = polygon.m_normal
            spot = touch
        return None if spot is None else (spot, normal)

    def _built(self, kind, side):
        """0x3D94D0: its owner goes through the walls of a house."""
        return [one for owner, objects in self.m_houses for one in objects
                if one.m_kind & kind and (kind == FLOOR or owner != side)]

    def floor(self, start, end, radius=1.5):
        start, end, found = tuple(start), tuple(end), None
        for one in self._around(FLOOR, start, end, radius) + (
                self._built(FLOOR, None)):
            if not self._spared(one, NOT_FIGHTERS) and one.near(start, end, radius):
                stop = one.rest(start, end, radius)
                if stop is not None:
                    end = stop[0]
                    found = c_stop(*stop, one.m_flags)
        return found

    def wall(self, start, end, radius=3.5, side=None):
        """Up to three passes: faces, faces again, then edges alone."""
        start, end = tuple(start), tuple(end)
        goal, hit, touch, normal = end, None, end, (0.0, 0.0, 0.0)
        near = [(one, set(range(len(one.m_polygons)))) for one in
                self._around(WALL, start, end, radius)
                if not self._spared(one, NOT_FIGHTERS)] + [
                    (one, set(range(len(one.m_polygons))))
                    for one in self._built(WALL, side)
                    if one.near(start, end, radius)]
        edges, corner, flags = [], False, 0
        for turn in range(2):
            for one, left in near:
                missed = False
                for index in sorted(left):
                    polygon = one.m_polygons[index]
                    if turn == 0 and polygon.height(start) < 0:
                        left.discard(index)
                        continue
                    height = polygon.height(end)
                    if height > radius:
                        left.discard(index)
                        continue
                    spot = self._foot(polygon, start, end, height, radius)[0]
                    if not polygon.covers(spot):
                        missed = True
                        continue
                    touch, normal = spot, polygon.m_normal
                    flags = one.m_flags
                    hit = end = add(spot, normal, radius)
                    left.discard(index)
                if turn == 1 and missed:
                    edges.append((one, left))
        if hit is None:
            for one, left in edges:
                found = self._corners(one, left, start, end, radius)
                if found is None:
                    continue
                point, end, side = found
                normal = unit(add(normal, side)) if corner and dot(
                    sub(touch, point), sub(touch, point)) < TINY else side
                touch, hit, corner, flags = point, end, True, one.m_flags
        if corner:
            way = unit(add(unit(sub(goal, start)), normal))
            gap = sub(hit, goal)
            out = add(hit, way, min(radius, math.sqrt(dot(gap, gap))))
            hit = add(touch, unit(sub(out, touch)), radius + 0.1)
        return c_stop(hit, normal, flags) if hit else None

    @staticmethod
    def _foot(polygon, start, end, height, radius):
        """Where the ball touches the plane, and up to where it went."""
        normal = polygon.m_normal
        if height >= 0:
            return add(end, normal, -height), end
        spot = meets(start, end, polygon.m_points[0], normal)
        return (spot, spot) if spot is not None else (
            add(end, normal, -height), end)

    def _corners(self, one, left, start, end, radius):
        """0x1A79D0"""
        found, normal, touch = None, None, None
        for index in sorted(left):
            polygon = one.m_polygons[index]
            height = polygon.height(end)
            if height > radius:
                continue
            spot, reach = self._foot(polygon, start, end, height, radius)
            best = 1e7
            for side in polygon.edges():
                place = nearest(spot, *side)
                gap = sub(spot, place)
                if dot(gap, gap) < best:
                    best, point = dot(gap, gap), place
            way = sub(nearest(point, start, reach), point)
            if dot(way, way) > radius * radius:
                continue
            way = unit(way) if dot(way, way) > TINY else polygon.m_normal
            same = touch is not None and max(
                abs(a - b) for a, b in zip(touch, point)) <= TINY
            normal = unit(add(normal, polygon.m_normal)) if same else (
                polygon.m_normal)
            touch, end = point, add(point, way, radius)
            found = touch, end, normal
        return found


def world_matrix(node, parent):
    if 'translation' not in node:
        return parent
    return parent @ np.array(local_matrix(dict(
        translation=node['translation'], scale=node['scale'], rotation=
        quaternion([math.degrees(angle) for angle in
                    node['rotation_radians']]))), float)


def read_walls(scene, hit):
    """The objects of a stage from `parse_stg` and `parse_hit`.

    The second half of a thing that can break is there once it broke.
    """
    named, objects = {}, []
    for one in hit['objects']:
        named.setdefault(one['name'], one)
    halves = {}
    for node in scene['nodes']:
        control = node.get('state_control') or {}
        for name in ('primary_node', 'secondary_node'):
            if control.get(name) is not None:
                halves[control[name]] = (
                    node['index'], name == 'secondary_node')
    names = [node['name'] for node in scene['nodes']]
    parents = {node['index']: node['parent'] for node in scene['nodes']}
    waiting = [(scene['stage_root'], np.eye(4), None, ())]
    while waiting:
        index, parent, control, half = waiting.pop()
        if index in halves:
            half = *half, halves[index]
        node = scene['nodes'][index]
        world = world_matrix(node, parent)
        if node.get('state_control'):
            control = index
        for reference in node['references']:
            one = named.get(reference['name'])
            if one is not None:
                objects.append(place(one, hit, world, reference['flags']))
                objects[-1].m_part = scene.get('parts', {}).get(
                    index) or part_of(names, parents, index)
                objects[-1].m_control, objects[-1].m_halves = control, half
                objects[-1].m_crate = crate_of(names, parents, index)
                if node['parent'] != scene['stage_root']:
                    objects[-1].m_group = node['parent']
        waiting += [(child, world, control, half)
                    for child in reversed(node['children'])]
    return c_stage_walls(objects)


def house(hit, spot, yaw):
    """0x3D94D0: the floor and the walls that Buu puts up."""
    world = np.eye(4)
    world[0, 0] = world[2, 2] = math.cos(yaw)
    world[0, 2], world[2, 0] = math.sin(yaw), -math.sin(yaw)
    world[:3, 3] = spot
    return [place(one, hit, world, NOT_SHOTS) for one in hit['objects']]


def place(one, hit, world, flags=0):
    def point(vertex):
        return tuple((world[:3, :3] @ vertex[:3] + world[:3, 3]).tolist())
    polygons = []
    for polygon in hit['polygons'][one['first_polygon']:][
            :one['polygon_count']]:
        first = polygon['first_vertex']
        polygons.append(c_polygon(
            [point(vertex) for vertex in hit['vertices'][
                first:first + polygon['vertex_count']]],
            unit(tuple((world[:3, :3] @ polygon['normal'][:3]).tolist()))))
    size = float(np.linalg.norm(world[:3, :3], axis=0).max())
    return c_hit_object(one['name'], one['flags'], point(one['vectors'][0]),
                        one['radius'] * size, polygons, flags)
