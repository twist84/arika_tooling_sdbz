"""The bones of a fighter in a match, and the spheres that hang on them.

The pose follows the action frame by frame, each motion flowing into the next.
Blows and bodies meet by it, and `fight_view.py` draws it. What is worked out
is in `arika-rs/arika_rules/src/bones.rs`; here is what it is asked for.
"""
import numpy as np

from arika import rules
from arika.formats.hits import ALWAYS, BODY, on_bones
from arika.fight.gaze import c_gaze
from arika.fight.limbs import CHICHI, limbs
from arika.formats.models import parse_model

BLOWS = 50, 53                          # states: throwing, and a blow


def matrices(data):
    """What Rust gives, for numpy; the last one is often the only one."""
    return np.frombuffer(data, float).reshape(-1, 4, 4)


class c_skeleton:
    def __init__(self, nodes, motions, others=None):
        """`others` has the motions of each fighter, for who is thrown."""
        self.m_motions, self.m_others = motions, others or {}
        self.m_bones = rules.c_bones(nodes, {
            name: flags for name, flags in motions.m_bones.items()
            if name != 'Trans'})
        self.m_gaze = c_gaze()
        self.restart()

    @classmethod
    def of(cls, model, motions, others=None):
        return cls(parse_model(model)['nodes'], motions, others)

    def restart(self):
        self.m_bones.restart()
        self.m_action = self.m_time = self.m_tail = None

    def step(self, fighter):
        """Follow the action of the fighter by one frame."""
        bones, action = self.m_bones, fighter.m_action
        bones.stay(self.stand(fighter))
        record = action.m_segments[action.m_index]['record']
        longer = limbs(fighter.m_moves.m_number, (
            record['motion_id'], record['variant']), action.frame) if (
                fighter.m_state in BLOWS) else {}
        if fighter.m_stretch != 1.0:                # 0x31D500
            longer = {'RBicep': (fighter.m_stretch, 1.0, 1.0),
                      'RHand': (1 / fighter.m_stretch, 1.0, 1.0)}
        self.m_tail = fighter.m_tail
        bones.shape(longer, fighter.m_arm, fighter.m_tail, fighter.m_tumble,
                    fighter.m_moves.m_number == CHICHI, fighter.m_staff)
        state = action.m_state
        time = state['sample_time'], state['blend_remaining']
        if action is self.m_action and time == self.m_time:
            return                                  # it stands still
        self.m_action, self.m_time = action, time
        bones.play(self.motions(fighter).m_motions[
            record['motion_id'], record['variant']], state['sample_time'],
            state['blend_weight'], state['blend_remaining'] > 0)

    def look(self, fighter, target):
        """Turn the head by one frame to where the other one is, or back."""
        for what, much in fighter.m_gazes:
            getattr(self.m_gaze, what)(much)
        fighter.m_gazes = []
        self.m_bones.look(self.m_gaze, self.stand(fighter), target)

    def look_ahead(self):
        """At once."""
        self.m_gaze.reset()
        self.m_bones.face(self.m_gaze)

    def motions(self, fighter):
        """Its own, or those of who throws it."""
        if fighter.m_borrowed is None:
            return self.m_motions
        return self.m_others.get(fighter.m_borrowed.m_number, self.m_motions)

    @staticmethod
    def stand(fighter):
        """Its place, turn and size."""
        return (fighter.m_position, fighter.m_angle, fighter.m_turn,
                fighter.m_bob, fighter.m_moves.m_size * fighter.m_grown)

    def world(self, fighter):
        """The matrix of the whole fighter."""
        return matrices(rules.stands(self.stand(fighter)))[0]

    def bone(self, name):
        """A bone in the model."""
        return matrices(self.m_bones.bone(name))[0]

    def spheres(self, fighter, wanted):
        """Middle and radius in the world of (x, y, z, radius, bone name)."""
        return self.m_bones.spheres(
            self.stand(fighter), fighter.m_moves.m_size, fighter.m_grown,
            wanted)

    def point(self, fighter, name, offset=(0.0, 0.0, 0.0)):
        """A place on a bone in the world, by the last pose.

        Who has moved or turned since then does not take the bone along yet.
        """
        return np.array(self.m_bones.point(name, offset, self.stand(fighter)))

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
