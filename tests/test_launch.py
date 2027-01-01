"""The lights where shots begin, beside the original code."""
import math
import os
from pathlib import Path
import struct
import unittest

from arika.fight.launch import KINDS, RECORDS, lasts, pose
from arika.fight.native_shot_data import RECORDS as SHOTS
from stage_break_oracle import c_break_oracle

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
CLASSES = {0: 0x4EB9F0, 1: 0x4EBC30, 6: 0x4EBB70, 7: 0x4EBAB0, 8: 0x4EBC70,
           9: 0x4EBCB0, 10: 0x4EBCF0, 11: 0x4EBBB0, 12: 0x4EBBF0,
           14: 0x4EBD30, 15: 0x4EBDB0, 16: 0x4EBDF0, 17: 0x4EF570,
           19: 0x4EF5F0}


class c_launch_tests(unittest.TestCase):
    def test_most_shots_have_none(self):
        self.assertIsNone(pose(None, 'FiAA', 0))
        self.assertEqual(lasts(None), 0)

    def test_the_records_are_those_of_shots(self):
        self.assertLessEqual(set(RECORDS), set(SHOTS))
        self.assertLessEqual(set(RECORDS.values()), set(KINDS))


@unittest.skipUnless(ELF, 'needs the ELF of the EU beta')
class c_original_launch_tests(unittest.TestCase):
    def test_each_frame_of_each_kind(self):
        elf = Path(ELF).read_bytes()
        self.assertEqual(set(CLASSES), set(KINDS))
        for kind, control in CLASSES.items():
            with self.subTest(kind=kind):
                self._compare(elf, kind, control)

    def _compare(self, elf, kind, control):
        ee, nodes, over = c_break_oracle(elf), {}, []
        at, model, who, clock = (ee.allocate(size) for size in (
            0x100, 0x400, 0x2000, 0x40))

        def find(_model, name, *_):
            name = ee.read(name, 4).decode()
            if name not in nodes:
                last = nodes[name] = node = ee.allocate(0x400)
                ee.write(node + 48, struct.pack(
                    '<8f', 0, 0, 0, 1, 0, 0, 0, 1))
                ee.write_float(node + 488, 1.0)
                for _each in range(8):              # those beside it
                    new = ee.allocate(0x400)
                    ee.write_int(last + 8, new, 4)
                    last = new
            return nodes[name]
        ee.m_stubs.update({0x19E2F0: find,
                           0x2B86A0: lambda *_: over.append(1) or 0})
        for place, value in ((at, control), (at + 0x54, who),
                             (at + 0x58, model), (who + 0x1864, clock)):
            ee.write_int(place, value, 4)
        ee.write_float(clock + 12, 1.0)
        ee.call(ee.word(control + 44), at, 0)
        for age in range(lasts(kind) + 1):
            ee.call(ee.word(control + 52), at)
            if over:
                break
            for name, node in nodes.items():
                place, turn, size, clear = (struct.unpack(
                    '<%df' % count, ee.read(node + offset, 4 * count))
                    for offset, count in ((48, 3), (64, 4), (96, 3),
                                          (488, 1)))
                ours = pose(kind, name, age)
                if ours is None:                    # as small as nothing
                    self.assertEqual(max(map(abs, size)), 0, (name, age))
                    continue
                if age == lasts(kind):
                    self.assertLessEqual(clear[0], 1e-5)
                    continue
                axis, angle = ours[1]
                half = [0.0, 0.0, 0.0, math.cos(angle / 2)]
                half[axis] = math.sin(angle / 2)
                if sum(a * b for a, b in zip(half, turn)) < 0:
                    half = [-part for part in half]
                for one, two in ((place, ours[0]), (turn, half),
                                 (size, ours[2]), (clear, ours[3:])):
                    for a, b in zip(one, two):
                        self.assertAlmostEqual(a, b, delta=0.012, msg=(
                            name, age, one, two))
        if kind != 7:                               # that one never tells
            self.assertEqual(age, lasts(kind))


if __name__ == '__main__':
    unittest.main()
