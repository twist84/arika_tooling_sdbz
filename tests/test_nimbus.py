"""The cloud that Chi-Chi stands on in the air."""
import os
from pathlib import Path
import struct
from types import SimpleNamespace
import unittest

from arika.fight.nimbus import (
    BREATH, CHICHI, HOVERING, PUFFS, SWELLS, c_nimbus, mount, ride)

ELF = os.environ.get('SDBZ_EU_BETA_ELF')


def somebody(number=CHICHI, stance=HOVERING):
    heard = []
    return SimpleNamespace(
        m_moves=SimpleNamespace(m_number=number), m_stance=stance,
        m_clouds=[], m_angle=1.0, m_heard=heard,
        sound=lambda what, channel: heard.append((channel, what)),
        reach=lambda *_: (1.0, 2.0, 3.0))


class c_nimbus_tests(unittest.TestCase):
    def test_it_comes_under_her_feet_and_goes(self):
        her = somebody()
        mount(her)
        mount(her)
        self.assertEqual((len(her.m_clouds), her.m_heard), (1, [('own', 0)]))
        for _frame in range(8):
            ride(her)
        cloud = her.m_clouds[0]
        self.assertEqual((cloud.m_shown, cloud.m_place), (
            1.0, (1.0, 2.0, 3.0)))
        her.m_stance = 0
        for frame in range(20):
            ride(her)
            if not her.m_clouds:
                break
        self.assertEqual(frame, 10)

    def test_a_second_one_while_the_first_fades(self):
        her = somebody()
        mount(her)
        her.m_stance = 1
        ride(her)
        her.m_stance = HOVERING
        mount(her)
        self.assertEqual(len(her.m_clouds), 2)

    def test_nobody_else_has_one(self):
        for one in (somebody(1), somebody(stance=0)):
            mount(one)
            self.assertFalse(one.m_clouds or one.m_heard)

    def test_the_puffs_breathe_by_turns(self):
        cloud = c_nimbus(somebody())
        cloud.m_age = BREATH // 4
        sizes = [cloud.seen(name)[0][2][0] for name in PUFFS]
        self.assertGreater(sizes[0], 1)
        self.assertEqual(sizes[::2], [sizes[0]] * 3)
        self.assertAlmostEqual(sizes[0] + sizes[1], 2)

    @unittest.skipUnless(ELF, 'needs the EU-beta ELF')
    def test_the_numbers(self):
        from stage_break_oracle import c_break_oracle
        ee = c_break_oracle(Path(ELF).read_bytes())
        breath, swells = struct.unpack('<2f', ee.read(0x4FC670, 8))
        self.assertEqual(breath, BREATH)
        self.assertAlmostEqual(swells, SWELLS, 6)


if __name__ == '__main__':
    unittest.main()
