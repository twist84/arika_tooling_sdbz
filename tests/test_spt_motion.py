import unittest

from arika.formats.spt_motion import MotionSegment


class MotionSegmentTests(unittest.TestCase):
    def test_endpoints_and_clamping(self):
        s = MotionSegment(10, 20, ((1, 2, 3), (4, 5, 6),
                                   (7, 8, 9), (10, 11, 12)))
        for t in (0, 10):
            self.assertEqual(s.evaluate(t), (1, 2, 3))
        for t in (20, 30):
            self.assertEqual(s.evaluate(t), (10, 11, 12))

    def test_cubic_midpoint(self):
        s = MotionSegment(0, 8, ((0, 0, 0), (8, 0, 4),
                                 (0, 8, 4), (0, 0, 0)))
        self.assertEqual(s.evaluate(4), (3, 3, 3))

    def test_invalid_segment(self):
        with self.assertRaises(ValueError):
            MotionSegment(1, 1, ((0, 0, 0),) * 4)
        with self.assertRaises(ValueError):
            MotionSegment(0, 1, ((0, 0, 0),) * 3)
        with self.assertRaises(ValueError):
            MotionSegment(0, 1, ((float("nan"), 0, 0),) * 4)

    def test_invalid_time(self):
        s = MotionSegment(0, 1, ((0, 0, 0),) * 4)
        with self.assertRaises(ValueError):
            s.evaluate(float("inf"))
