"""The colors of a fighter and the line around it, beside the original."""
import os
from pathlib import Path
import random
import struct
import unittest

import numpy as np

from arika.fight.outline import THIN, WIDEST, thickness, turned_away
from arika.fight.tint import BLACK, PLAIN, c_tint
from stage_break_oracle import c_break_oracle

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
RED, BLUE = (1.0, 0.0, 0.0, 1.0), (0.0, 0.0, 1.0, 1.0)


class c_tint_tests(unittest.TestCase):
    def test_there_and_back(self):
        tint = c_tint()
        tint.begin(4, RED, 2.0, 3.0, 2.0)
        seen = []
        for _frame in range(9):
            tint.step()
            seen.append(tint.m_now[1])
        self.assertEqual(seen, [0.5, 0, 0, 0, 0, 0.5, 1, 1, 1])

    def test_the_first_slot_counts(self):
        tint = c_tint(BLACK)
        tint.begin(5, RED)
        tint.begin(2, BLUE)
        tint.step()
        self.assertEqual(tint.m_now, BLUE)
        tint.end(2)
        tint.step()
        self.assertEqual(tint.m_now, RED)
        tint.end()
        tint.step()
        self.assertEqual(tint.m_now, BLACK)


class c_outline_tests(unittest.TestCase):
    def test_only_the_far_sides_are_drawn(self):
        places = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1)
                           for z in (-1, 1)], float)
        ids = np.array([(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5),
                        (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6),
                        (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)])
        away = turned_away(places, ids.reshape(-1), np.array((9.0, 0, 0)))
        self.assertEqual(list(away), [True] * 2 + [False] * 2 + [True] * 8)
        flat = turned_away(places, np.array([0, 1, 1]), np.zeros(3))
        self.assertFalse(flat.any())

    def test_thicker_when_far(self):
        self.assertEqual(thickness(0), THIN)
        self.assertAlmostEqual(thickness(60), 0.1)
        self.assertEqual(thickness(500), WIDEST)


@unittest.skipUnless(ELF, 'needs the ELF of the EU beta')
class c_original_tint_tests(unittest.TestCase):
    def _compare(self, seed, plain):
        """0x1F1970 and 0x1F1DE0, or for the line 0x1F19A0 and 0x1F1F40."""
        line, chance = plain == BLACK, random.Random(seed)
        ee, mine = c_break_oracle(Path(ELF).read_bytes()), c_tint(plain)
        at, color, engine = (ee.allocate(size) for size in (
            0x400, 16, 0x100))
        ee.m_stubs[0x2D60E0] = lambda *_: engine
        ee.write(at + 0x2DC, struct.pack('<8f', *PLAIN, *BLACK))
        for slot in range(14):
            ee.call(0x1F22E0, at, at + 4 + 52 * slot)
        for frame in range(300):
            if chance.random() < 0.04:
                slot = chance.randrange(7)
                new = tuple(round(chance.random(), 2) for _ in range(4))
                times = (chance.choice((0.0, 3.0, 5.0)),
                         chance.choice((-1.0, 7.0, 20.0)),
                         chance.choice((0.0, 3.0, 10.0)))
                blinks = not line and chance.random() < 0.3
                ee.write(color, struct.pack('<4f', *new))
                ee.call(0x1F19A0 if line else 0x1F1970, at, slot, color,
                        int(blinks), floats=times)
                mine.begin(slot, new, *times, blinks)
            if chance.random() < 0.02:
                slot = chance.randrange(8)
                ee.call(0x1F1AC0 if line else 0x1F1A10, at, slot)
                mine.end(None if slot == 7 else slot)
            ee.call(0x1F1F40 if line else 0x1F1DE0, at, floats=(1.0,))
            mine.step()
            theirs = struct.unpack('<4f', ee.read(
                at + (0x2EC if line else 0x2DC), 16))
            for one, two in zip(theirs, mine.m_now):
                self.assertAlmostEqual(one, two, 3, (seed, frame))

    def test_the_body(self):
        for seed in range(12):
            self._compare(seed, PLAIN)

    def test_the_line(self):
        for seed in range(12):
            self._compare(seed, BLACK)


if __name__ == '__main__':
    unittest.main()
