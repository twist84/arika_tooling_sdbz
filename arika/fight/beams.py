"""What beams like the Kamehameha look like (0x4F3A20 of the EU-beta ELF).

How they fly and lose a piece with each hit is in Rust: see
`arika_rules::beams`.
"""
import math

import numpy as np

from arika.rules import c_beam_flight

STARTS, FLIES, HITS, ENDS, GONE = 'starts', 'flies', 'hits', 'ends', 'gone'
GROWS, WHOLE = 1, 2
# By 0x3CFDC0.
BONES = {4: 'Ground', 5: 'Center', 7: 'Head', 11: 'LForearm', 12: 'LHand',
         14: 'RForearm', 15: 'RHand'}
CONE = math.pi / 4
SPIN = math.radians(6)                  # of the head, in a frame


LOOK = 'eff/e01/e01240b'                # also that of the others
JOINTS = 'ABCDEFGHIJKL'


class c_beam_kind:
    """72 bytes of 0x4AD490 and on."""

    def __init__(self, speed, radius, wide, looks, bends=math.radians(1.5),
                 most=6, life=180, frames=8, charge=26, cone=CONE, stage=4.0):
        self.m_speed, self.m_radius, self.m_wide = speed, radius, wide
        self.m_looks, self.m_bends, self.m_most = looks, bends, most
        self.m_life, self.m_frames, self.m_charge = life, frames, charge
        self.m_cone, self.m_stage = cone, stage


class c_beam(c_beam_flight):
    __slots__ = ()
    m_kind, m_flash = 'beam', None      # as others of `c_blasts` have them

    @property
    def m_number(self):
        return self.m_owner.m_moves.m_number

    def feeds(self):
        """Does more of it still come out of the hands?"""
        return self.m_grows != WHOLE and self.m_state not in (ENDS, GONE)

    def joints(self):
        """0x3B2CB0: the head, and each joint of the model along the row."""
        turned, wide = np.array(self.turned()), self.m_data.m_looks

        def place(at, along, size):
            along = along / (np.linalg.norm(along) or 1.0)
            side = np.cross((0.0, 1.0, 0.0), along)
            side = side / (np.linalg.norm(side) or 1.0)
            out = np.eye(4)
            out[:3, :3] = np.stack((along, np.cross(along, side), side),
                                   1) * size
            out[:3, 3] = at
            return out
        points = [self.m_place + turned @ np.array(point)
                  for point in self.m_points]
        ways = [b - a for a, b in zip(points, points[1:])] or [-turned[:, 2]]
        ways = [way if np.linalg.norm(way) > 1e-6 else -turned[:, 2]
                for way in ways]
        ways.append(ways[-1])
        head = place(points[0], -ways[0], wide)     # its tip lies along x
        spin = SPIN * (self.m_data.m_life - self.m_life)
        c, s = math.cos(spin), math.sin(spin)
        head[:3, :3] = head[:3, :3] @ ((1, 0, 0), (0, c, -s), (0, s, c))
        last = len(points) - 1
        return head, [place(points[min(index, last)], ways[min(index, last)],
                            wide) for index in range(len(JOINTS))]
