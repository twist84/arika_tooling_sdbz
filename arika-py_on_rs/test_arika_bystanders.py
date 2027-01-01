"""Mr. Satan and Chiaotzu, who watch the match."""
import math
import os
import random
import struct
import unittest

from arika_bystanders import bystanders, c_chiaotzu, c_satan
from arika_fight_view import c_onlooker
from arika_wish_view import camera_matrix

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


class c_sight_tests(unittest.TestCase):
    def test_only_who_is_in_the_picture_is_drawn(self):
        matrix = camera_matrix((0, 20, 100), (0, 20, 0), 0.0, 40.0)
        for place, seen in (((0, 12, -200), True), ((90, 12, -200), True),
                            ((400, 12, -200), False), ((0, 12, 300), False)):
            self.assertEqual(c_onlooker.in_sight(matrix, place), seen)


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
                          for stage in (4, 7, 10)],
                         [[c_chiaotzu], [c_satan], []])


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

    def test_what_satan_does(self):
        kinds = {1: c_satan.LAUGHS, 3: c_satan.BOASTS, 5: c_satan.OTHER}
        self.assertEqual(tuple(kinds[one] for one in self._at(
            '16b', 0x48DEC0)), c_satan.WHAT)


if __name__ == '__main__':
    unittest.main()
