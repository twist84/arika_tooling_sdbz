"""The line around a fighter: its own model, a little larger, seen from inside.

The original draws it in black, or in the color of `arika_tint.py` (0x2F4030),
and the thicker the further away the camera is (0x2F4070). How its microcode
makes the line was not read; here each corner goes outward by that much.
"""
import math

import numpy as np

THIN, NEAR, FULL, WIDEST = 0.025, 0.02, 60.0, 0.2
WIDE = 0.1                                  # 0x1CEB48


def thickness(distance, size=1.0):
    """0x2F4070: in units of the world."""
    part = distance / FULL
    return max(THIN, min(WIDEST, WIDE / size * (part + NEAR * (1 - part))))


def outward(positions, ids):
    """Which way each corner looks; those at one place look the same way."""
    _places, same = np.unique(
        np.round(positions, 4), axis=0, return_inverse=True)
    same = same.reshape(-1)
    corners = ids.reshape(-1, 3)
    a, b, c = (positions[corners[:, k]] for k in range(3))
    faces = np.cross(b - a, c - a)
    out = np.zeros((same.max() + 1, 3))
    for corner in range(3):
        np.add.at(out, same[corners[:, corner]], faces)
    out /= np.maximum(np.linalg.norm(out, axis=1), 1e-9)[:, None]
    return out[same]


class c_outline:
    """Of all parts of one model; `actor` has bent them already."""

    def __init__(self, renderer, actor):
        self.m_renderer, self.m_actor, self.m_parts = renderer, actor, []
        for batch in actor.m_batches:
            one = renderer.batch(batch['positions'], batch['uvs'],
                                 batch['colors'], batch['ids'],
                                 batch['texture'])
            one.update(uvs=batch['uvs'], colors=batch['colors'])
            self.m_parts.append((batch, one, outward(
                batch['positions'].astype(float), batch['ids']).astype('f4')))

    def draw(self, shown, matrix, world, eye, middle, size, color):
        """`world` is where the model is, `middle` where the fighter is."""
        wide = thickness(math.dist(eye, middle), size) / max(
            float(np.linalg.norm(world[:3, 1])), 1e-6)
        worlds = self.m_actor.m_worlds
        for batch, one, ways in self.m_parts:
            if batch['name'] not in shown:
                continue
            place = matrix @ world
            if 'bones' in batch:
                places = batch['moved'] + wide * np.einsum(
                    'nij,nj->ni', batch['moves'][:, :, :3], ways)
            else:
                places = batch.get('bent', batch['positions']) + wide * ways
                place = place @ worlds[batch['node']]
            one['texture'] = batch['texture']
            self.m_renderer.write(one, places)
            self.m_renderer.draw(one, place, color, 'line', 0.5)
