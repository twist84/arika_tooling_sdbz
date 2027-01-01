"""The flames of a Super Saiyan, shadows, and the ball a beam comes from."""
import os
from pathlib import Path
import random
import struct
from types import SimpleNamespace
import unittest

import numpy as np

from arika.fight import aura as arika_aura
from arika.fight import shadow as arika_shadow
from arika.fight.beams import GROWS, HITS, WHOLE, c_beam
from arika.fight.blasts import c_mouth
from arika.fight.native_shot_data import RECORDS
from arika.fight.fight_view import c_fight_view
from arika.fight.fighter import c_fighter
from arika.fight.nimbus import c_nimbus
from arika.fight.shots import (
    c_cage, c_flash_of_a_fist, c_spirit, c_wheel, c_worn)
from arika.stage.stage_walls import c_stop

ELF = os.environ.get('SDBZ_EU_BETA_ELF')


class c_shadow_tests(unittest.TestCase):
    def _below(self, high, normal=(0.0, 1.0, 0.0)):
        return arika_shadow.shadow(
            (1.0, high, 2.0), 1, lambda _start, _end, _radius: c_stop(
                (1.0, 0.0, 2.0), normal))

    def test_smaller_when_high_up(self):
        for high, size in ((0, 14.8), (15, 7.4), (200, 7.4)):
            matrix = self._below(high)
            np.testing.assert_allclose(matrix[:3, 3], (1, 0.5, 2))
            self.assertAlmostEqual(np.linalg.norm(matrix[:3, 0]), size)

    def test_it_lies_on_the_ground(self):
        for normal in ((0.6, 0.8, 0.0), (0.0, 0.8, 0.6), (0.0, 0.8, -0.6)):
            up = self._below(0, normal)[:3, 1]
            np.testing.assert_allclose(up / np.linalg.norm(up), normal)

    def test_none_without_ground(self):
        self.assertIsNone(self._below(-1.0))
        self.assertIsNone(arika_shadow.shadow(
            (0, 0, 0), 1, lambda *_: None))


class c_flame_tests(unittest.TestCase):
    def test_it_rises_fades_and_comes_again(self):
        flame, clear, came = arika_aura.c_flame(2.0, random.Random(1)), [], 0
        for _frame in range(20):
            flame.step()
            clear.append(flame.m_clear)
        self.assertEqual(clear, sorted(clear, reverse=True))
        self.assertAlmostEqual(flame.m_rise, 9.5)
        self.assertFalse(flame.seen())
        for _frame in range(200):
            before = flame.seen()
            flame.step()
            came += flame.seen() and not before
        self.assertGreater(came, 3)

    def test_they_look_at_the_camera(self):
        aura = arika_aura.c_aura(arika_aura.SUPER, 1.0, random.Random(2))
        aura.step()
        drawn = list(aura.draw(lambda _bone: (0, 10, 0), (30, 10, 0)))
        self.assertEqual(len(drawn), 24)
        for matrix, color in drawn:
            np.testing.assert_allclose(matrix[:3, 2], (1, 0, 0))
            self.assertEqual(color[:3], arika_aura.GOLD)


class c_mouth_tests(unittest.TestCase):
    def test_it_stays_while_the_beam_comes_out(self):
        beam = SimpleNamespace(
            m_number=1, m_kind='beam', m_place=(0, 0, 0), m_pitch=0, m_yaw=0,
            m_data=SimpleNamespace(m_looks=2.0), m_grows=GROWS, m_state=HITS)
        beam.feeds = lambda: c_beam.feeds(beam)
        mouth = c_mouth(beam)
        for _frame in range(50):
            mouth.m_age += 1
            self.assertLess(mouth.m_age, mouth.m_lasts)
        self.assertEqual((mouth.m_shown, mouth.part('FiAA')[2]),
                         (1.0, (2.0,) * 3))
        beam.m_grows, left = WHOLE, 0
        while mouth.m_age < mouth.m_lasts:
            mouth.m_age, left = mouth.m_age + 1, left + 1
        self.assertEqual((left, mouth.m_shown), (10, 0.0))


class c_look_tests(unittest.TestCase):
    def test_the_spirit_bomb_shines_golden(self):
        owner = SimpleNamespace(
            m_moves=SimpleNamespace(m_number=1), m_angle=0.0, m_attack=None)
        owner.m_other = owner
        ball = c_spirit(owner, RECORDS[0x4B0560], (), 4)
        self.assertEqual(ball.tint('BlAB'), (1.0, 1.0, 1.0))
        self.assertEqual(ball.tint('BlBA'), (0.7451, 0.5451, 0.0))
        self.assertEqual([size for _ahead, _turn, size, _clear in ball.seen(
            'BlBA')], [(1.0,) * 3, (1.15,) * 3])
        self.assertEqual(len(ball.seen('BlAB')), 1)

    def test_supers_in_a_row_flash_in_other_colors(self):
        for count, group in ((0, 0), (1, 0), (2, 1), (3, 2), (5, 2)):
            told = []
            c_fighter.stop_time(SimpleNamespace(
                m_news=[], rate=told.append, sound=told.append,
                m_specials=SimpleNamespace(reset=lambda: None),
                m_skills=SimpleNamespace(m_cancelled=count),
                effect=lambda *what, group: told.append((*what, group))),
                'Head')
            self.assertIn((3, 'Head', group), told)


class c_drawn_tests(unittest.TestCase):
    def test_what_a_fighter_wears_or_holds_is_drawn(self):
        """They are no shots, but are drawn like one."""
        fighter = SimpleNamespace(
            m_position=[0.0, 0.0, 0.0], m_angle=0.0, m_tumble=0.0,
            m_moves=SimpleNamespace(m_number=10), m_stance=2,
            reach=lambda *_: (0.0, 0.0, 0.0))
        cage = c_cage(fighter, 'look')
        cage.m_large = 1.0
        cloud = c_nimbus(fighter)
        cloud.step(fighter)
        things = (c_worn(fighter, 'look'), c_wheel(fighter, 'look'),
                  c_flash_of_a_fist(fighter, 'look'), cage, cloud)
        for thing in things:
            thing.m_look, drawn = 'look', []
            actor = SimpleNamespace(
                m_batches=[{'name': 'BlAA', 'node': 0}],
                m_worlds=[np.eye(4)])
            view = SimpleNamespace(
                m_shots={'look': actor}, _aimed=c_fight_view._aimed,
                _facing=lambda: np.eye(4),
                _draw_part=lambda *what: drawn.append(what))
            c_fight_view._draw_shot(view, np.eye(4), thing)
            self.assertTrue(drawn, type(thing).__name__)


@unittest.skipUnless(ELF, 'needs the ELF of the EU beta')
class c_elf_tests(unittest.TestCase):
    def test_the_numbers_of_the_original(self):
        elf = Path(ELF).read_bytes()

        def floats(address, count):
            return struct.unpack_from('<%df' % count, elf, address - 0xFFF80)
        for one, two in (
                (floats(0x4F8D50, 6), (
                    arika_aura.LIVES, arika_aura.WAITS, arika_aura.GROWS,
                    arika_aura.SLOWER, arika_aura.FASTER,
                    arika_aura.MORE_OR_LESS)),
                (floats(0x494940, 4), (*arika_aura.GOLD, arika_aura.CLEAR)),
                (floats(0x491380, 3), arika_shadow.COLOR[:3])):
            np.testing.assert_allclose(one, two, atol=1e-4)
        for index, (_bone, wide, high, _color) in enumerate(arika_aura.SUPER):
            np.testing.assert_allclose(
                floats(0x494840 + 16 * index, 3), (wide, high, wide))
        for number in range(1, 31):
            at = struct.unpack_from('<I', elf, 0x49FDF0 - 0xFFF80 + (
                4 * number))[0]
            if 0x400000 < at < 0x500000 and number in (
                    1, 2, 3, 4, 5, 9, 10, 11, 12, *range(22, 31)):
                self.assertAlmostEqual(floats(at + 4, 1)[0], (
                    arika_shadow.SIZES.get(number, arika_shadow.SIZE)), 4)


if __name__ == '__main__':
    unittest.main()
