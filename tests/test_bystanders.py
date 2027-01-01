"""Those who live on the stages and watch the match."""
import math
import os
import random
import struct
import unittest

import numpy as np

from arika.fight.bystanders import (
    bystanders, c_announcer, c_upa, c_bubbles, c_popo, c_chiaotzu,
    c_oolong, c_suppaman, c_namekian, c_satan)
from arika.fight.fight_view import c_bystander_body
from arika.screens.wish_view import camera_matrix

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
FAR = [(-10.0, 0.0, 0.0), (10.0, 0.0, 0.0)]
NEAR = [(-60.0, 0.0, -180.0), (10.0, 0.0, 0.0)]


class c_satan_tests(unittest.TestCase):
    def setUp(self):
        self.m_satan = c_satan(random.Random(4))

    def _play(self, frames, places=FAR):
        seen = []
        for _ in range(frames):
            self.m_satan.step(places)
            if self.m_satan.m_motion not in seen[-1:]:
                seen.append(self.m_satan.m_motion)
        return seen

    def test_he_laughs_most_of_the_time(self):
        seen = self._play(60 * 120)
        self.assertEqual(set(seen), {
            'msgmk3101a', 'msgmk3101l', 'msgmk3102a', 'msgmk3102l',
            'msgmk3103'})
        for one, then in zip(seen, seen[1:]):
            if one.endswith('a'):
                self.assertEqual(then, one[:-1] + 'l')
        self.assertEqual(self.m_satan.m_position, c_satan.PLACE)

    def test_he_looks_at_the_fight(self):
        self._play(30)
        _x, sine, _z, cosine = self.m_satan.m_rotation
        x, z = math.sin(2 * math.atan2(sine, cosine)), math.cos(
            2 * math.atan2(sine, cosine))
        self.assertAlmostEqual(x / z, 110 / 220)
        self.assertGreater(z, 0)

    def test_he_cowers_while_somebody_is_near(self):
        self._play(90)
        self.assertEqual(self._play(600, NEAR)[-1], 'msgmk3104')
        self.assertEqual(self._play(600, NEAR), ['msgmk3104'])
        self.assertNotIn('msgmk3104', self._play(600)[1:])


class c_breaking_tests(unittest.TestCase):
    def test_satan_runs_when_the_plane_breaks(self):
        satan = c_satan(random.Random(1))
        satan.broke('_1scims10B')
        satan.step(FAR)
        self.assertEqual(satan.m_position, satan.PLACE)
        satan.broke(satan.PLANE)
        for _ in range(60 * 20):
            satan.step(FAR)
        self.assertEqual(satan.m_position, satan.HAVENS[-1])
        self.assertIn(satan.m_motion[:9], ('msgmk3101', 'msgmk3102',
                                           'msgmk3103'))
        satan.broke(satan.PLANE)                    # he stays there
        self.assertFalse(satan.m_flees)

    def test_suppaman_comes_out_of_the_box_each_time(self):
        suppaman = c_suppaman(random.Random(1))
        for _ in range(2):
            self.assertEqual(suppaman.m_shown, 0.0)
            suppaman.broke(suppaman.BOX)
            seen, high = [], 0
            for _ in range(60 * 8):
                suppaman.step(FAR)
                high = max(high, suppaman.m_position[1])
                if suppaman.m_motion not in seen[-1:]:
                    seen.append(suppaman.m_motion)
            self.assertEqual(seen, ['msgmk2700', 'msgmk2701a', 'msgmk2701l'])
            self.assertAlmostEqual(high, suppaman.PLACE[1] + 7.0)
            self.assertGreater(suppaman.m_position[2], suppaman.PLACE[2] + 150)

    def test_oolong_gets_up_once(self):
        oolong = c_oolong(random.Random(1))
        oolong.broke('_4postB')
        self.assertEqual(oolong.m_shown, 0.0)
        oolong.broke('_1taxi01B')
        seen = []
        for _ in range(60 * 14):
            oolong.step(FAR)
            if oolong.m_motion not in seen[-1:]:
                seen.append(oolong.m_motion)
        self.assertEqual(seen, [does[0] for does in oolong.DOES])
        self.assertEqual(oolong.m_shown, 0.0)
        self.assertGreater(oolong.m_position[0], oolong.PLACE[0] + 100)
        oolong.broke('_1taxi01B')
        self.assertEqual(oolong.m_shown, 0.0)


class c_others_tests(unittest.TestCase):
    def test_the_announcer_steps_aside_and_comes_back(self):
        one = c_announcer(random.Random(3))
        near = [(5.0, 24.0, -100.0), (200.0, 0.0, 0.0)]
        for _ in range(60 * 10):
            one.step(near)
        self.assertEqual(one.m_state, 'aside')
        self.assertGreaterEqual(abs(one.m_position[0]), one.AWAY)
        for _ in range(60 * 4):
            one.step([(200.0, 0.0, 0.0)] * 2)
        self.assertLess(abs(one.m_position[0]), one.FAR + 1)
        farthest = 0
        for _ in range(60 * 200):
            one.step([(200.0, 0.0, 0.0)] * 2)
            farthest = max(farthest, abs(one.m_position[0]))
        self.assertTrue(one.FAR <= farthest <= one.FAR + 1)

    def test_the_namekian_walks_and_is_startled(self):
        one, been = c_namekian(random.Random(5)), set()
        for _ in range(60 * 300):
            one.step(FAR)
            been.add(one.m_at)
            self.assertEqual(one.m_position[1], one.WAY[0][1])
        self.assertGreater(len(been), 1)
        while one.m_motion not in (one.STANDS, one.LOOKS_ON):
            one.step(FAR)
        one.step([one.m_position] * 2)
        self.assertEqual(one.m_motion, one.STARTLED)
        for _ in range(90):
            one.step(FAR)
        self.assertEqual(one.m_motion, one.WALKS)

    def test_popo_circles(self):
        one = c_popo()
        for _ in range(1000):
            one.step(FAR)
        x, _y, z = one.m_position
        self.assertAlmostEqual(math.hypot(x, z), one.FAR)
        self.assertAlmostEqual(math.atan2(z, x), 1.0)

    def test_upa_keeps_to_his_circle(self):
        one, states = c_upa(random.Random(1)), set()
        for frame in range(60 * 60):
            one.step([one.m_position] * 2 if 900 < frame < 1500 else FAR)
            x, y, z = (a - b for a, b in zip(one.m_position, one.MIDDLE))
            self.assertAlmostEqual(math.hypot(x, z), one.FAR)
            self.assertGreaterEqual(y, 0)
            states.add(one.m_state)
        self.assertEqual(states, {'watches', 'jumps', 'runs'})

    def test_bubbles_runs_on_his_planet(self):
        one = c_bubbles(random.Random(1))
        self.assertEqual(tuple(one.place()), (0.0, 150.0, 0.0))
        fighters = [(-15.0, 152.0, 0.0), (15.0, 152.0, 0.0)]
        for _ in range(600):
            one.carry(np.eye(4))
            one.step(fighters)
        place = one.place() + (0.0, 150.0, 0.0)
        self.assertGreaterEqual(float(np.linalg.norm(place)), 300 - 1e-6)
        self.assertLess(float(np.linalg.norm(place)), 307.1)
        self.assertGreater(min(math.dist(one.place(), other)
                               for other in fighters), math.sqrt(1000) - 1)


class c_sight_tests(unittest.TestCase):
    def test_only_who_is_in_the_picture_is_drawn(self):
        matrix = camera_matrix((0, 20, 100), (0, 20, 0), 0.0, 40.0)
        for place, seen in (((0, 12, -200), True), ((90, 12, -200), True),
                            ((400, 12, -200), False), ((0, 12, 300), False)):
            self.assertEqual(c_bystander_body.in_sight(matrix, place), seen)


class c_chiaotzu_tests(unittest.TestCase):
    def test_he_flies_from_place_to_place(self):
        one = c_chiaotzu(random.Random(2))
        been, stood, before = set(), 0, one.m_position
        for _ in range(60 * 300):
            one.step(FAR)
            been.add(one.m_at)
            moved = math.dist(one.m_position, before)
            self.assertLess(moved, 1.6)
            stood, before = stood + (moved == 0), one.m_position
            self.assertAlmostEqual(
                sum(part * part for part in one.m_rotation), 1.0)
        self.assertGreater(len(been), 5)
        self.assertGreater(stood, 60 * 60)

    def test_who_lives_where(self):
        self.assertEqual([[type(one) for one in bystanders(stage)]
                          for stage in (2, 3, 4, 5, 6, 7, 10, 12)],
                         [[c_suppaman, c_oolong], [c_popo, c_upa],
                          [c_chiaotzu], [c_namekian], [c_announcer], [c_satan],
                          [], [c_bubbles]])
        self.assertEqual([one.SUFFIX for one in bystanders(9)], ['b', 'b'])


@unittest.skipUnless(ELF, 'needs the ELF of the EU beta')
class c_native_tests(unittest.TestCase):
    def setUp(self):
        with open(ELF, 'rb') as file:
            self.m_data = file.read()

    def _at(self, layout, address):
        return struct.unpack_from('<' + layout, self.m_data,
                                  address - 0xFFF80)

    def test_the_way_of_chiaotzu(self):
        for index, place in enumerate(c_chiaotzu.WAY):
            for ours, theirs in zip(place, self._at(
                    '3f', 0x48E6D0 + 16 * index)):
                self.assertAlmostEqual(ours, theirs, 3)
        for index, name in enumerate(c_chiaotzu.CHEERS):
            address, = self._at('I', 0x48E820 + 4 * index)
            self.assertEqual(self._at('9s', address)[0].decode(), name)

    def test_the_places_of_others(self):
        for address, places in (
                (0x48DE50, c_namekian.WAY), (0x48B4F0, (c_suppaman.PLACE,)),
                (0x48E920, (c_oolong.PLACE,))):
            for index, place in enumerate(places):
                for ours, theirs in zip(place, self._at(
                        '3f', address + 16 * index)):
                    self.assertAlmostEqual(ours, theirs, 2)

    def test_how_often_they_do_what(self):
        self.assertEqual(self._at('16b', 0x48DEA0), tuple(
            {c_namekian.STANDS: 1, c_namekian.LOOKS_ON: 2,
             c_namekian.WALKS: 4}[one] for one in c_namekian.CHOICES))
        self.assertEqual(self._at('16b', 0x487BD0).count(3),
                         16 // c_announcer.STROLLS)

    def test_what_satan_does(self):
        kinds = {1: c_satan.LAUGHS, 3: c_satan.BOASTS, 5: c_satan.OTHER}
        self.assertEqual(tuple(kinds[one] for one in self._at(
            '16b', 0x48DEC0)), c_satan.CHOICES)


if __name__ == '__main__':
    unittest.main()
