"""The floors and walls of a stage, as a fighter meets them.

A `.hit` file holds small objects of flat polygons, and the `.stg` file says
where they are. A ball going from one point to another is stopped by them:
`floor` rests it on top, `wall` pushes it out sideways, so it slides along.
From 0x1A4F90 and 0x1A5FC0; see `research/NATIVE_FIGHT_MOVEMENT.md`. What a
ball meets is worked out in Rust (`arika-rs/arika_rules/src/walls.rs`).
"""
import math

import numpy as np

from arika.rules import c_hit_object, c_polygon, c_stage_things
from arika.stage.crates import crate_of
from arika.formats.models import local_matrix, quaternion
from arika.stage.planet import part_of

WALL, FLOOR, EVENT = 1, 2, 4        # EVENT: what shots meet
# Of a reference in the `.stg` file: nobody is slammed on it (0x30D8C0), and
# one is moved up or down by it even when going level (0x1D0BB0).
SOFT, LIFTS = 0x20, 0x80
# Also there (0x23CE38): it breaks; shots, or fighters, do not meet it.
BREAKS, NOT_SHOTS, NOT_FIGHTERS = 1, 2, 4
NOT_IN_THE_WAY, FADES = 0x40, 0x100     # of the camera, and how it goes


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


class c_stage_walls(c_stage_things):
    """All objects of a stage, and how a fighter is stopped by them.

    `m_gone` has the names of those that are not there now, and `m_broken` the
    nodes that broke, which the match fills.
    """

    def floor(self, start, end, radius=1.5):
        stop = self.rests_on(start, end, radius)
        return None if stop is None else c_stop(*stop)

    def wall(self, start, end, radius=3.5, side=None):
        stop = self.slides_along(start, end, radius, side)
        return None if stop is None else c_stop(*stop)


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


def unit(way):
    x, y, z = way.tolist()
    length = math.sqrt(x * x + y * y + z * z)       # `sum` rounds otherwise
    return (x / length, y / length, z / length) if length else (x, y, z)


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
            unit(world[:3, :3] @ polygon['normal'][:3])))
    size = float(np.linalg.norm(world[:3, :3], axis=0).max())
    return c_hit_object(one['name'], one['flags'], point(one['vectors'][0]),
                        one['radius'] * size, polygons, flags)
