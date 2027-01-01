"""Pictures that move on the parts of a stage, alone and beside the ELF."""
import math
import os
from pathlib import Path
import random
import struct
import unittest

import arika_native_stage_flow_data as data
import arika_stage_flows as flows

ELF = os.environ.get('SDBZ_EU_BETA_ELF')


class c_flow_tests(unittest.TestCase):
    def test_the_river_flows_and_the_sea_goes_there_and_back(self):
        self.assertEqual(flows.moved(flows.RIVER, 384), (0.0, -0.25))
        sea = [flows.moved(flows.SEA, 10 * step) for step in range(15)]
        self.assertEqual(sea[7], (0.5, 0.75))
        self.assertEqual(sea[1:8], sea[13:6:-1])
        self.assertEqual(sea[14], sea[0])

    def test_others_stand_still(self):
        self.assertEqual(flows.moved('', 99), (0.0, 0.0))

    def test_only_two_skies_turn(self):
        self.assertIsNone(flows.sky_turn(8, 600))
        for stage in flows.TURNS_IN:
            self.assertAlmostEqual(
                flows.sky_turn(stage, 600)[1], math.sin(0.012))

    def test_lightning_strikes_and_goes_elsewhere(self):
        for one in flows.copies(5, random.Random(3))[:4]:
            been, most = set(), 0
            for _ in range(600):
                one.step()
                places = [copy.m_place for copy in one.m_copies]
                self.assertEqual(len(set(places)), flows.COPIES)
                been |= set(places)
                most = max(most, len(one.seen()))
            self.assertEqual(len(been), len(one.m_places))
            self.assertEqual(most, flows.COPIES)

    def test_a_bolt_lasts_fourteen_frames(self):
        bolts = flows.copies(5, random.Random(1))[0]
        bolts.m_copies, seen = bolts.m_copies[:1], []
        for _ in range(60):
            bolts.step()
            seen.append(len(bolts.seen()))
        first = seen.index(1)
        self.assertIn(first, range(7, 14))
        self.assertEqual(seen[first:first + 15], [1] * 14 + [0])

    def test_the_spouts_take_turns(self):
        low, high = flows.copies(5, random.Random(1))[4:]
        for frame in range(1, 200):
            low.step()
            high.step()
            self.assertEqual(bool(low.seen()), not high.seen(), frame)

    def test_smoke_stays(self):
        smoke = flows.copies(7, random.Random(1))
        self.assertEqual([len(one.seen()) for one in smoke], [5, 4, 1])
        before = smoke[0].seen()
        for _ in range(smoke[0].LASTS):
            smoke[0].step()
        for old, new in zip(before, smoke[0].seen()):
            self.assertEqual(old[0], new[0])
            self.assertNotEqual(old[2], new[2])


@unittest.skipUnless(ELF, 'SDBZ_EU_BETA_ELF missing')
class c_original_tests(unittest.TestCase):
    def setUp(self):
        self.m_elf = Path(ELF).read_bytes()

    def _rows(self, place, count, width):
        return [struct.unpack_from(
            '<%df' % width, self.m_elf, place - 0xFFF80 + 4 * width * row)
            for row in range(count)]

    def _same(self, ours, theirs):
        self.assertEqual(len(ours), len(theirs))
        for one, two in zip(ours, theirs):
            for mine, its in zip(one, two):
                self.assertAlmostEqual(mine, its, 3)

    def test_places_and_turns(self):
        for at, turned, place, turn in (
                (data.BOLTS_AT, data.BOLTS_TURNED, 0x4884E0, 0x4886A0),
                (data.SPARKS_AT, data.SPARKS_TURNED, 0x4888A0, 0x4889B0),
                (data.SPOUTS_AT, data.SPOUTS_TURNED, 0x488B00, 0x488C50),
                (data.TALL_SPOUTS_AT, data.TALL_SPOUTS_TURNED,
                 0x488DC0, 0x488E50)):
            self._same(at, self._rows(place, len(at), 4))
            for one, two in zip(turned, self._rows(turn, len(at), 4)):
                for mine, its in zip(one, two):
                    self.assertAlmostEqual(math.radians(mine), its, 1)
        self._same(data.SMOKE_AT, self._rows(0x48B500, 10, 4))

    def test_steps(self):
        steps = flows.STEPS
        for place, ours in (
                (0x4860D0, steps['_8AFUVsgmk0800'][1]),
                (0x486110, steps['_5UVsgmk0801'][1]),
                (0x487150, steps['_8AFUVsgmk0800'][1]),
                (0x487190, steps['_5UVsgmk0801'][1]),
                (0x48A440, steps['_1AFUVsgmk1100'][1]),
                (0x486A40, steps['_1UVsgmk1500'][1]),
                (0x48AD10, steps[flows.SEA][1]),
                (0x48AFC0, steps[flows.SEA][1]),
                (0x48E080, steps[flows.SEA][1]),
                (0x488860, flows.SPREAD), (0x488AC0, flows.SPREAD),
                (0x488DA0, flows.SPREAD[:4]), (0x488EE0, flows.SPREAD[:4]),
                (0x48B5E0, flows.DOWNWARDS)):
            self._same(ours, self._rows(place, len(ours), 2))


if __name__ == '__main__':
    unittest.main()
