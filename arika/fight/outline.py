"""The line around a fighter: its own model, a little larger, seen from inside.

The original draws it in black, or in the color of `tint.py` (0x2F4030),
and the thicker the further away the camera is (0x2F4070). Each corner goes
that far in the way that it looks (0x42E2A0).
"""
import math

import numpy as np

THIN, NEAR, FULL, WIDEST = 0.025, 0.02, 60.0, 0.2
WIDE = 0.1                                  # 0x1CEB48


def thickness(distance, size=1.0):
    """0x2F4070: in units of the world."""
    part = distance / FULL
    return max(THIN, min(WIDEST, WIDE / size * (part + NEAR * (1 - part))))


def turned_away(places, ids, eye):
    """Which triangles show their back to `eye`; one without area does not.

    Only they are drawn, by how they are before they grow (0x42E378).
    """
    one, two, three = ids.reshape(-1, 3).T
    x, y, z = np.subtract(places, eye, dtype=places.dtype).T
    cx, cy, cz = -x[one], -y[one], -z[one]
    ax, ay, az = x[two] + cx, y[two] + cy, z[two] + cz
    bx, by, bz = x[three] + cx, y[three] + cy, z[three] + cz
    return (ay * bz - az * by) * cx + (az * bx - ax * bz) * cy + (
        ax * by - ay * bx) * cz < 0


class c_outline:
    """Of all parts of one model; `actor` has bent them already."""

    def __init__(self, renderer, actor):
        self.m_renderer, self.m_actor, self.m_parts = renderer, actor, []
        for batch in actor.m_batches:
            one = renderer.batch(batch['positions'], batch['uvs'],
                                 batch['colors'], batch['ids'],
                                 batch['texture'])
            one.update({name: batch[name] for name in (
                'positions', 'uvs', 'colors', 'ids')})
            self.m_parts.append((batch, one))
        if self.m_parts:
            renderer.share([one for _batch, one in self.m_parts])
        bent = [batch for batch in actor.m_batches if 'bones' in batch]
        if bent:
            renderer.share(bent)

    def draw(self, shown, matrix, world, eye, middle, size, color):
        """`world` is where the model is, `middle` where the fighter is."""
        wide = thickness(math.dist(eye, middle), size) / max(
            float(np.linalg.norm(world[:3, 1])), 1e-6)
        worlds = self.m_actor.m_worlds
        for batch, one in self.m_parts:
            if batch['name'] not in shown:
                continue
            if 'bones' in batch:
                place, places, looks = world, batch['moved'], batch['looks']
            else:
                place = world @ worlds[batch['node']]
                places = batch.get('bent', batch['positions'])
                looks = batch.get('turned', batch['colors'][:, :3])
            self.m_renderer.pick(one, batch['ids'], turned_away(
                places, batch['ids'], (np.linalg.inv(place) @ (*eye, 1))[:3]))
            place, places = matrix @ place, places + wide * looks
            one['texture'] = batch['texture']
            self.m_renderer.write(one, places)
            self.m_renderer.draw(one, place, color, 'line', 0.5)
