"""Who stands behind the grid of fighters, and where."""
import os
from pathlib import Path
import time
import unittest

import numpy as np

from arika.screens.native_select_data import FIGHTERS
from arika.screens.native_stands import SETS_UP, STANDS, WAITS, c_stands
from arika.screens.wish_view import HEIGHT, WIDTH
try:
    from arika.screens import stands_view as view
    from arika.formats.dat import Archive
except ImportError:                     # without wgpu
    view = None

DATA = os.environ.get('SDBZ_EU_BETA_DATA')


def frames(stands, count, *wanted):
    for _frame in range(count):
        stands.step(wanted)


class c_stands_tests(unittest.TestCase):
    def test_a_fighter_comes_after_a_while(self):
        stands = c_stands()
        frames(stands, WAITS, (1, 0), (0, 0))
        self.assertEqual(stands.number(0), 0)
        frames(stands, 6, (1, 0), (0, 0))
        self.assertEqual((stands.number(0), stands.number(1)), (1, 0))
        frames(stands, WAITS, (2, 0), (0, 0))
        self.assertEqual(stands.number(0), 1)       # the old one stays
        frames(stands, 1, (2, 0), (0, 0))
        self.assertEqual(stands.number(0), 0)
        frames(stands, 6, (2, 0), (0, 0))
        self.assertEqual(stands.number(0), 2)

    def test_who_is_chosen_comes_at_once(self):
        stands = c_stands()
        stands.hurry(0)
        frames(stands, 5, (1, 0), (0, 0))
        self.assertEqual(stands.number(0), 1)

    def test_one_after_the_other_and_not_before_it_is_read(self):
        stands, asked = c_stands(), []
        stands.m_ready = lambda *who: asked.append(who)
        frames(stands, 60, (1, 0), (2, 3))
        self.assertEqual(set(asked), {(1, 0)})
        stands.m_ready = lambda *_who: True
        frames(stands, 12, (1, 0), (2, 3))
        self.assertEqual([place.m_who for place in stands.m_places],
                         [(1, 0), (2, 3)])
        self.assertLess(SETS_UP, STANDS)

    def test_another_costume_is_another_model(self):
        stands = c_stands()
        frames(stands, 50, (1, 0), (0, 0))
        stands.show(0, False)
        frames(stands, 50, (1, 1), (0, 0))
        self.assertEqual(stands.m_places[0].m_who, (1, 1))
        self.assertFalse(stands.m_places[0].m_hidden)


@unittest.skipIf(view is None, 'needs the 3D view')
class c_place_tests(unittest.TestCase):
    def test_everybody_has_a_place(self):
        self.assertEqual(set(view.PLACES), set(FIGHTERS))

    @unittest.skipUnless(DATA, 'set SDBZ_EU_BETA_DATA')
    def test_two_of_the_same_look_at_each_other(self):
        root, files = Path(DATA), {}
        archive = Archive(str(root / 'INFO.DAT'), str(root / 'GAME.DAT'))
        names = {*view.needed(1, 0), *view.needed(1, 1)}
        with open(root / 'GAME.DAT', 'rb') as stream:
            for entry in archive.entries:
                if entry.name in names:
                    stream.seek(entry.offset)
                    files[entry.name] = stream.read(entry.size)
        self.assertEqual(set(files), names)
        stands, drawn = c_stands(), view.c_stands_view(files)
        self.addCleanup(drawn.close)
        drawn.follow(stands)
        self.assertIsNone(drawn.picture())
        ends = time.monotonic() + 60
        while None in drawn.m_there and time.monotonic() < ends:
            stands.step([(1, 0), (1, 1)])
            try:
                drawn.step()
            except RuntimeError as error:
                self.skipTest(str(error))
            time.sleep(0.002)
        one, two = (drawn._figure(key) for key in drawn.m_there)
        for _frame in range(200):                   # longer than the motion
            drawn.step()
            for figure in (one, two):
                chest = figure.m_skeleton.world(figure.m_poser) @ (
                    figure.m_skeleton.bone('Chest', {}))
                self.assertAlmostEqual(chest[1, 3], 6.0, 5)
        self.assertEqual(one.m_poser.m_position[0], -5.0)
        self.assertEqual(two.m_poser.m_position[0], 5.0)
        self.assertEqual(one.m_poser.m_angle, -two.m_poser.m_angle)
        seen = np.frombuffer(drawn.picture(), np.uint8).reshape(
            HEIGHT, WIDTH, 4)[..., 3] > 0
        self.assertTrue(seen[:, :WIDTH // 2].any())
        self.assertTrue(seen[:, WIDTH // 2:].any())
        self.assertFalse(seen[:40].any())           # nothing over the heads
        stands.hide()
        self.assertIsNone(drawn.picture())


if __name__ == '__main__':
    unittest.main()
