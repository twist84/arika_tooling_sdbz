import os
import struct
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from arika.fight.fight_body import c_skeleton
from arika.formats.hits import on_bones
from arika.fight.limbs import LIMBS, STAFF, grown, limbs, staff

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
# The records of the game, by fighter and motion.
ARMS = {(201, 0): (0x4A2760,), (216, 0): (0x4A2780,),
        (216, 1): (0x4A27A0, 0x4A27C0), (800, 0): (0x4A2870,),
        (801, 0): (0x4A2830, 0x4A2850)}
SWELLS = {(201, 0): (0x4A75D0,), (205, 0): (0x4A6B30,),
          (206, 0): (0x4A9AA0,), (215, 2): (0x4A6AF0,),
          (216, 0): (0x4A75F0,), (226, 1): (0x4A9AE0,),
          (801, 0): (0x4A6AB0, 0x4A6AD0)}


class c_limb_tests(unittest.TestCase):
    def test_it_grows_and_shrinks(self):
        self.assertEqual([grown((10, 14, 20, 24), 5.0, frame) for frame in (
            9, 10, 12, 14, 19, 20, 22, 24, 25)], [1, 1, 3, 5, 5, 5, 3, 1, 1])

    def test_the_hand_at_the_end_of_an_arm_keeps_its_size(self):
        sizes = limbs(3, (201, 0), 15)
        self.assertEqual(sizes, {'RBicep': (5, 1, 1), 'RHand': (0.2, 1, 1)})
        self.assertEqual(limbs(26, (205, 0), 20), {'LHand': (5, 5, 5)})
        for number, motion in ((1, (201, 0)), (3, (200, 0)), (30, (800, 0))):
            self.assertEqual(limbs(number, motion, 15), {})

    def test_the_bones_behind_it_move_away(self):
        def node(name, parent, x):
            return dict(name=name, parent=parent, translation=[x, 0, 0],
                        rotation=[0, 0, 0, 1], scale=[1, 1, 1])
        nodes = [node('RBicep', -1, 1.0), node('RForearm', 0, 3.0),
                 node('RHand', 1, 2.0)]
        motion = dict(nodes=[], frame_count=40, duration=40 / 60)
        skeleton = c_skeleton(nodes, SimpleNamespace(
            m_bones={}, m_motions={(201, 0): motion}))
        skeleton.m_pose = SimpleNamespace(m_pose={}, apply=lambda *_: None)
        action = SimpleNamespace(
            frame=15, m_index=0, m_segments=[{'record': dict(
                motion_id=201, variant=0)}], m_state=dict(
                    sample_time=0.25, blend_remaining=0, blend_weight=1))
        fighter = SimpleNamespace(
            m_moves=SimpleNamespace(m_number=3, m_size=1.0), m_angle=0.0,
            m_position=[0.0, 5.8, 0.0], m_bob=0.0, m_tumble=0.0, m_grown=1.0,
            m_borrowed=None, m_action=action, m_state=53, m_arm=None,
            m_stretch=1.0, m_turn=None, m_tail=None, m_staff=None)
        for state, far in ((53, 1 + 5 * 5), (0, 1 + 5)):
            fighter.m_state, skeleton.m_action = state, None
            skeleton.step(fighter)
            self.assertAlmostEqual(skeleton.point(fighter, 'RHand')[0], far)
        # Who has moved since then leaves the bone where it was seen.
        fighter.m_position = [9.0, 5.8, 0.0]
        self.assertAlmostEqual(skeleton.point(fighter, 'RHand')[0], 6)
        skeleton.step(fighter)
        self.assertAlmostEqual(skeleton.point(fighter, 'RHand')[0], 15)


class c_staff_tests(unittest.TestCase):
    def test_its_hits_hang_on_its_ends(self):
        blow = [(0.0, 0.0, -2.0, 4.0, 20), (0.0, 0.0, 0.0, 4.0, 21)]
        self.assertEqual([name for *_place, name in on_bones(10, blow)],
                         ['AtkA', 'AtkB'])
        self.assertEqual([name for *_place, name in on_bones(22, blow)],
                         ['TailEBone', 'TailCBone'])

    def _end(self, long):
        """Where the end of the half that grows is."""
        def node(name, parent, place=(0.0, 0.0, 0.0)):
            return dict(name=name, parent=parent, translation=place,
                        rotation=(0.0, 0.0, 0.0, 1.0), scale=(1.0,) * 3)
        skeleton = c_skeleton([
            node('Chest', -1), node('RHand', 0, (5.0, 0.0, 0.0)),
            node(STAFF[1], 0), node('AtkB', 2, (0.0, 0.0, 7.0))],
            SimpleNamespace(m_bones={}, m_motions={}))
        skeleton.m_armed, skeleton.m_staff = True, long
        return skeleton.bone('AtkB', {})[:3, 3]

    def test_it_reaches_as_far_as_it_is_long(self):
        grip = np.array((5.0, 0.0, 0.0)) + staff(STAFF[1], 1.0)[1][
            'translation']
        for long in (1.0, 2.5, 6.0):
            self.assertAlmostEqual(float(np.linalg.norm(
                self._end(long) - grip)), 7.0 * long, 4)

    def test_on_the_back_it_is_short(self):
        self.assertAlmostEqual(float(np.linalg.norm(
            self._end(None) - (0.0, -1.0, 0.0))), 7.0 * 0.3, 4)


@unittest.skipUnless(ELF, 'needs SDBZ_EU_BETA_ELF')
class c_original_tests(unittest.TestCase):
    def setUp(self):
        from stage_break_oracle import c_break_oracle
        self.m_ee = c_break_oracle(Path(ELF).read_bytes())

    def _name(self, index):
        """0x47B994: which bone the game keeps at a place of a fighter."""
        text = self.m_ee.read(self.m_ee.word(0x47B994 + 4 * (index - 1)), 12)
        return text.split(b'\0')[0].decode()

    def test_the_records(self):
        """All frames of all of them, by the functions of the game."""
        ee, checked = self.m_ee, set()
        for number, records, table, function in (
                (3, ARMS, 0x4CAB20, 0x31E420),
                (26, SWELLS, 0x4CC050, 0x35C2A0)):
            for motion, places in records.items():
                for frame in range(120):
                    wanted = {}
                    for place in places:
                        ee.call(function, 0, place, frame)
                        size, = struct.unpack('<f', struct.pack(
                            '<I', ee.m_floats[0] & 0xFFFFFFFF))
                        if number == 3:
                            arm, hand = (self._name(ee.word(
                                table + 4 * ee.word(place + offset)))
                                for offset in (0, 4))
                            wanted[arm] = size, 1.0, 1.0
                            wanted[hand] = 1 / size, 1.0, 1.0
                        else:
                            which, = struct.unpack('<h', ee.read(place, 2))
                            wanted[self._name(ee.word(
                                table + 4 * which))] = (size,) * 3
                    ours = limbs(number, motion, frame)
                    for bone, sizes in wanted.items():
                        self.assertTrue(np.allclose(ours.get(
                            bone, (1, 1, 1)), sizes, atol=1e-5), (
                                number, motion, frame, bone))
                    self.assertLessEqual(set(ours), set(wanted))
                checked.add((number, motion))
        for number, motions in LIMBS.items():
            for motion, entries in motions.items():
                low = motion if motion in (ARMS if number != 26 else SWELLS) \
                    else (motion[0] - 300 * (motion[0] in (
                        501, 505, 506, 526)), min(motion[1], 1))
                self.assertIn((3 if number == 30 else number, low), checked)
                self.assertEqual(entries, LIMBS[
                    3 if number == 30 else number][low])

    def test_buu_turns_in_his_heavy_dash_blow(self):
        """0x364E00, with a motion that goes round."""
        from fighter_oracle import AHEAD, HEAVY, compare
        from arika.fight.fighter import c_moves
        from test_fighter import c_lengths
        turns = {(206, 0): ([0.0, 1.0], [
            [0.0, 0.0, 0.0, 1.0], [0.0, 1.0, 0.0, 0.0]])}
        held = [0, 0, 0, AHEAD, AHEAD, 0, 0] + [AHEAD] * 8 + [HEAVY] * 2
        seen = compare(
            Path(ELF).read_bytes(), (26, 2), frames=50, positions=(
                (-30, 0, 0), (30, 0, 0)), meets=lambda *_: False,
            script=lambda index, frame: held[frame] if (
                not index and frame < len(held)) else 0,
            moves=[c_moves(number, c_lengths(), None, None, turns)
                   for number in (26, 2)])
        self.assertIn(53, seen)


if __name__ == '__main__':
    unittest.main()
