"""The bones of a fighter in a match, and the spheres that hang on them.

The pose follows the action frame by frame, each motion flowing into the next.
Blows and bodies meet by it, and `fight_view.py` draws it.
"""
import math

import numpy as np

from arika.formats.hits import ALWAYS, BODY, on_bones
from arika.fight.gaze import HEAD, ROOT, STILL, c_gaze
from arika.fight.limbs import CHICHI, STAFF, TAIL, limbs, staff, tail
from arika.formats.models import parse_model
from arika.motion.pose import c_native_pose

MIDDLE = 'Center'                       # turns over with all else (0x3228C0)
BLOWS = 50, 53                          # states: throwing, and a blow
FEET = 5.8                              # below the middle of a body (0x1CED30)


def turned(place):
    """`local_matrix` in one go: there are fifty of these in each frame."""
    (tx, ty, tz), (x, y, z, w), (a, b, c) = (
        place['translation'], place['rotation'], place['scale'])
    return np.array((
        ((1 - 2 * (y * y + z * z)) * a, 2 * (x * y - z * w) * b,
         2 * (x * z + y * w) * c, tx),
        (2 * (x * y + z * w) * a, (1 - 2 * (x * x + z * z)) * b,
         2 * (y * z - x * w) * c, ty),
        (2 * (x * z - y * w) * a, 2 * (y * z + x * w) * b,
         (1 - 2 * (x * x + y * y)) * c, tz),
        (0.0, 0.0, 0.0, 1.0)))


def many_turned(places):
    """The matrices of many places at once."""
    x, y, z, w = np.array([place['rotation'] for place in places]).T
    out = np.zeros((len(places), 4, 4))
    out[:, 0, 0], out[:, 1, 1] = 1 - 2 * (y * y + z * z), 1 - 2 * (
        x * x + z * z)
    out[:, 2, 2], out[:, 3, 3] = 1 - 2 * (x * x + y * y), 1.0
    out[:, 0, 1], out[:, 1, 0] = 2 * (x * y - z * w), 2 * (x * y + z * w)
    out[:, 0, 2], out[:, 2, 0] = 2 * (x * z + y * w), 2 * (x * z - y * w)
    out[:, 1, 2], out[:, 2, 1] = 2 * (y * z - x * w), 2 * (y * z + x * w)
    out[:, :3, :3] *= np.array([place['scale'] for place in places])[:, None]
    out[:, :3, 3] = [place['translation'] for place in places]
    return out


class c_skeleton:
    m_armed = False                     # with the staff of Chi-Chi

    def __init__(self, nodes, motions, others=None):
        """`others` has the motions of each fighter, for who is thrown."""
        self.m_nodes, self.m_motions = nodes, motions
        self.m_others = others or {}
        self.m_index = {node['name']: index for index, node in enumerate(
            nodes)}
        self.m_still = [turned(node) for node in nodes]
        self.m_gaze = c_gaze()
        self.restart()

    @classmethod
    def of(cls, model, motions, others=None):
        return cls(parse_model(model)['nodes'], motions, others)

    def restart(self):
        rest = {node['name']: {key: list(node[key]) for key in (
            'translation', 'rotation', 'scale')} for node in self.m_nodes}
        self.m_pose = c_native_pose(rest, {
            name: flags for name, flags in self.m_motions.m_bones.items()
            if name in rest and name != 'Trans'})
        self.m_playing, self.m_action, self.m_time = None, None, None
        self.m_tumble, self.m_last, self.m_limbs = 0.0, None, {}
        self.m_arm = self.m_tail = self.m_staff = None
        self.m_gaze.reset()

    def step(self, fighter):
        """Follow the action of the fighter by one frame."""
        self.m_tumble, self.m_arm = fighter.m_tumble, fighter.m_arm
        self.m_tail, self.m_last = fighter.m_tail, self.world(fighter)
        self.m_staff = fighter.m_staff
        self.m_armed = fighter.m_moves.m_number == CHICHI
        action = fighter.m_action
        record = action.m_segments[action.m_index]['record']
        self.m_limbs = limbs(fighter.m_moves.m_number, (
            record['motion_id'], record['variant']), action.frame) if (
                fighter.m_state in BLOWS) else {}
        if fighter.m_stretch != 1.0:                # 0x31D500
            long = fighter.m_stretch
            self.m_limbs = {'RBicep': (long, 1.0, 1.0),
                            'RHand': (1 / long, 1.0, 1.0)}
        state, motion = action.m_state, self.motions(fighter).m_motions[
            record['motion_id'], record['variant']]
        time = state['sample_time'], state['blend_remaining']
        if action is self.m_action and time == self.m_time:
            return                                  # it stands still
        self.m_action, self.m_time = action, time
        blends = state['blend_remaining'] > 0 and self.m_playing is not None
        self.m_pose.apply(motion, state['sample_time'],
                          state['blend_weight'] if blends else 1.0, blends)
        self.m_playing = motion

    def look(self, fighter, target):
        """Turn the head by one frame to where the other one is, or back."""
        for what, much in fighter.m_gazes:
            getattr(self.m_gaze, what)(much)
        fighter.m_gazes = []
        if not {ROOT, HEAD} <= set(self.m_index):
            return
        world, known = self.world(fighter), {}
        neck = self.m_nodes[self.m_nodes[self.m_index[HEAD]]['parent']]
        root, neck, head = (world @ self.bone(name, known) for name in (
            ROOT, neck['name'], HEAD))
        self.m_gaze.step(*(one[:3, :3] / np.linalg.norm(
            one[:3, :3], axis=0) for one in (root, neck)), head[:3, 3],
                         target)

    def motions(self, fighter):
        """Its own, or those of who throws it."""
        if fighter.m_borrowed is None:
            return self.m_motions
        return self.m_others.get(fighter.m_borrowed.m_number, self.m_motions)

    def shaped(self, name, local):
        """0x2D87B8, 0x322C08: some throwers turn head over heels.

        And some limbs grow for a while (`limbs.py`).
        """
        if self.m_arm is not None and name == self.m_arm[0]:    # 0x1FC900
            half = self.m_arm[1] / 2
            local = local @ turned(dict(
                translation=(0, 0, 0), scale=(1, 1, 1),
                rotation=(0, math.sin(half), 0, math.cos(half))))
        if name == HEAD and self.m_gaze.m_turn != STILL:
            return local @ turned(dict(
                translation=(0, 0, 0), scale=(1, 1, 1),
                rotation=self.m_gaze.m_turn))
        if self.m_tail is not None and name in TAIL:
            return tail(name, local, self.m_tail)
        if name in self.m_limbs:
            return local @ np.diag((*self.m_limbs[name], 1.0))
        if name != MIDDLE or not self.m_tumble:
            return local
        half = self.m_tumble / 2
        return local @ turned(dict(
            translation=(0, 0, 0), scale=(1, 1, 1),
            rotation=(math.sin(half), 0, 0, math.cos(half))))

    def world(self, fighter):
        """The matrix of the whole fighter: its place, turn and size."""
        x, y, z = fighter.m_position
        size = fighter.m_moves.m_size * fighter.m_grown
        half = fighter.m_angle / 2
        if fighter.m_turn is not None:              # around its middle
            return turned(dict(
                translation=(x, y, z), rotation=fighter.m_turn,
                scale=(size,) * 3)) @ turned(dict(
                    translation=(0, (fighter.m_bob - FEET) / size, 0),
                    rotation=(0, 0, 0, 1), scale=(1, 1, 1)))
        return turned(dict(
            translation=(x, y - FEET + fighter.m_bob, z),
            rotation=(0, math.sin(half), 0, math.cos(half)),
            scale=(size,) * 3))

    def bone(self, name, known):
        """A bone in the model; `known` keeps what was worked out."""
        if self.m_armed and name in STAFF:
            bone, place = staff(name, self.m_staff)
            return self.bone(bone, known) @ turned(place)
        if name not in known:
            index = self.m_index[name]
            node, pose = self.m_nodes[index], self.m_pose.m_pose.get(name)
            local = turned(pose) if pose is not None and (
                self.m_motions.m_bones.get(name, 0) & 7) else (
                    self.m_still[index])
            local = self.shaped(name, local)
            parent = node['parent']
            known[name] = local if parent < 0 else (
                self.bone(self.m_nodes[parent]['name'], known) @ local)
        return known[name]

    def spheres(self, fighter, wanted):
        """Middle and radius in the world of (x, y, z, radius, bone name)."""
        world, known, out = self.world(fighter), {}, []
        for x, y, z, radius, name in wanted:
            if name in self.m_index:
                bone = world @ self.bone(name, known)
                out.append(((bone @ (x, y, z, 1.0))[:3],
                            radius * fighter.m_moves.m_size * (
                                fighter.m_grown)))
        return out

    def point(self, fighter, name, offset=(0.0, 0.0, 0.0)):
        """A place on a bone in the world, by the last pose.

        Who has moved or turned since then does not take the bone along yet.
        """
        world = self.world(fighter) if self.m_last is None else self.m_last
        return (world @ self.bone(name, {}) @ (
            *offset, 1.0))[:3]

    def blow(self, fighter, hit):
        return self.spheres(fighter, on_bones(
            fighter.m_moves.m_number, hit.m_spheres))

    def body(self, fighter, hits, rests=None):
        """0x1CF410, 0x1CF8A0, 0x1CFF30: what of it can be hit now.

        `rests` belong to the motion, which may be another fighter's.
        """
        rests = hits.m_rests if rests is None else rests
        record = fighter.m_action.m_records[max(0, min(
            fighter.m_action.m_index, len(fighter.m_action.m_records) - 1))]
        key, frame = (record['motion_id'], record['variant']), (
            fighter.m_action.frame)
        resting = 0
        for mask, first, last in rests.get(key, ()):
            if first <= frame <= last:
                resting |= mask
        wanted = [(*sphere, BODY[part][0]) for part, *sphere in hits.m_body
                  if not resting >> part & 1]
        for first, last, more in hits.m_more.get(key, ()):
            if (first, last) == ALWAYS or first <= frame <= last:
                wanted += on_bones(fighter.m_moves.m_number, more)
        return self.spheres(fighter, wanted)
