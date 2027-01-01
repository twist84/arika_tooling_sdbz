"""How the picture trembles, also beside the original code."""
import os
from pathlib import Path
import random
import struct
import unittest

from arika.fight.tremble import MOST, ROWS, SIDEWAYS, UP, c_trembles

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
CAMERA = (0.0, 0.0, 0.0), (0.0, 0.0, 10.0), 5.0, 30.0


class c_tremble_tests(unittest.TestCase):
    def test_it_moves_the_eye_and_the_target_alike(self):
        shakes = c_trembles()
        shakes.start(6, 2.0)
        shakes.step()
        self.assertEqual(shakes.shaken(CAMERA), (
            (0.0, 2.0, 0.0), (0.0, 2.0, 10.0), 5.0, 30.0))
        for _frame in ROWS[6][2]:
            shakes.step()
        self.assertIs(shakes.shaken(CAMERA), CAMERA)

    def test_sideways(self):
        shakes = c_trembles()
        shakes.start(1, 1.0)
        for _frame in range(5):
            shakes.step()
        self.assertEqual(shakes.shaken(CAMERA)[0], (1.0, 0.0, 0.0))

    def test_one_row_goes_on_until_it_is_stopped(self):
        shakes = c_trembles()
        shakes.start(3, 1.0)
        for _frame in range(200):
            shakes.step()
        self.assertTrue(shakes.m_running)
        shakes.stop()
        self.assertFalse(shakes.m_running)

    def test_five_at_most(self):
        shakes = c_trembles()
        for _each in range(MOST + 2):
            shakes.start(0, 1.0)
        self.assertEqual(len(shakes.m_running), MOST)


@unittest.skipUnless(ELF, 'needs the EU-beta ELF')
class c_original_tremble_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m_elf = Path(ELF).read_bytes()

    def setUp(self):
        from stage_break_oracle import c_break_oracle
        self.m_ee = c_break_oracle(self.m_elf)

    def test_the_rows(self):
        ee = self.m_ee
        for index, (again, way, values) in enumerate(ROWS):
            at, count, flags = (
                ee.word(0x48F2D0 + 12 * index + 4 * part) for part in range(3))
            self.assertEqual((count, bool(flags & 1)), (len(values), again))
            for frame, value in enumerate(values):
                theirs = struct.unpack('<3f', ee.read(at + 16 * frame, 12))
                for one, two in zip(theirs, (
                        value if way == SIDEWAYS else 0,
                        value if way == UP else 0, 0)):
                    self.assertAlmostEqual(one, two, 3)

    def test_frames_beside_the_original(self):
        """Several at once, begun whenever: 0x2B5970, then 0x2B5A10."""
        ee, chooser = self.m_ee, random.Random(1)
        engine, world, view, mine = (ee.allocate(0x400) for _ in range(4))
        ee.write_int(0x4FE500, engine, 4)
        ee.write_int(engine + 148, world, 4)
        ee.write_float(world + 4, 1 / 60)
        ee.write(view + 0x180, struct.pack('<8f', 0, 0, 1, 1, 1, 0, 0, 1))
        ee.call(0x2B5D40, mine)
        ours = c_trembles()
        for frame in range(400):
            if chooser.random() < 0.08:
                kind, strength = chooser.randrange(7), chooser.choice(
                    (0.5, 1.0, 3.0))
                ours.start(kind, strength)
                ee.call(0x2B5970, mine, kind, floats=(strength,))
            if frame == 300:
                ours.stop()
                ee.call(0x2B58F0, mine)
            ours.step()
            ee.call(0x2B5A10, mine, view)
            theirs = struct.unpack('<3f', ee.read(mine + 0x70, 12))
            moved = ours.shaken(CAMERA)[0]
            for one, two in zip(theirs, moved):
                self.assertAlmostEqual(one, two, 3, frame)


if __name__ == '__main__':
    unittest.main()
