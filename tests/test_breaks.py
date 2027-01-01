"""What breaks in a match: by blows and shots, and the original beside it."""
import math
import os
from pathlib import Path
import unittest

from arika.stage.breaks import (
    ALL_OF_IT, FILES, PUFFS, c_stage_things, puff_file, puff_files, puff_look)
from arika.fight.fight import c_fight, needed
from arika.fight.fighter import HEAVY, LIGHT
from arika.fight.native_sound_data import LANDS, OWN_CUES, STAGE_CUES
from arika.stage.native_stage_break_effects import (
    STAGE_HANDLERS, native_break_class, native_break_handler)
from arika.stage.stage_walls import c_polygon, read_walls
from arika.formats.stages import parse_hit, parse_stg
from arika.fight.training import c_training
from test_fight import read_files

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
DATA = os.environ.get('SDBZ_EU_BETA_DATA')
STAGES = {1: 0x4EA100, 2: 0x4E7150, 3: 0x4E9930, 4: 0x4E7F90, 5: 0x4E9100,
          6: 0x4E8660, 7: 0x4E8250, 8: 0x4EA040, 9: 0x4E8190, 10: 0x4EA950,
          12: 0x4EACD0}                         # the methods of each


class c_reach_tests(unittest.TestCase):
    def setUp(self):
        self.m_square = c_polygon([
            (-5.0, 0.0, -5.0), (-5.0, 0.0, 5.0), (5.0, 0.0, 5.0),
            (5.0, 0.0, -5.0)], (0.0, 1.0, 0.0))

    def test_a_ball_close_to_it(self):
        reached = self.m_square.reached
        self.assertTrue(reached((0, 20, 0), (0, 2, 0), 3))
        self.assertFalse(reached((0, 20, 0), (0, 4, 0), 3))
        self.assertTrue(reached((7, 3, 0), (6, 0, 0), 2))
        self.assertFalse(reached((12, 3, 0), (9, 0, 0), 2))

    def test_something_between_the_hand_and_the_ball(self):
        self.assertTrue(self.m_square.reached((0, 9, 0), (0, -9, 0), 1))
        self.assertFalse(self.m_square.reached((0, -9, 0), (0, -5, 0), 1))


class c_puff_tests(unittest.TestCase):
    def test_files(self):
        self.assertEqual(puff_file(7, 3), 'eff/se00/se00030')
        self.assertIsNone(puff_file(7, 99))
        self.assertIsNone(puff_file(11, 0))
        self.assertEqual(puff_look(FILES[2]), 'eff/se00/se00028z')
        self.assertEqual(puff_look(FILES[8]), 'eff/se00/se00067z')
        self.assertEqual(puff_files(11), [])

    def test_each_thing_has_its_dust(self):
        for stage in PUFFS:
            name = '%02d' % stage
            for index in range(1, len(STAGE_HANDLERS[name][1]) + 1):
                info = native_break_handler(name, index)
                for effect in info['particles'] if info else ():
                    self.assertIsNotNone(puff_file(stage, effect), (
                        stage, info['class']))


@unittest.skipUnless(DATA, 'needs the files of the EU beta')
class c_match_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m_files = read_files(needed(3, (1, 2)) + needed(10, (1, 2)))

    def _match(self, stage, crates=(), **more):
        fight = c_fight(self.m_files, stage, (1, 2), scenes=False, **more)
        fight.m_walls.m_crates = frozenset(crates)
        while fight.m_rounds.m_phase != 'fight' or fight.m_fighters[0].m_held:
            fight.step((0, 0))
        return fight

    def _put(self, fight, thing, away=6.0):
        """Both beside it, one of them close."""
        one, two = fight.m_fighters
        x, y, z = thing.m_center
        for fighter, place in ((one, x - thing.m_radius - away), (
                two, x + 40)):
            floor = fight.m_walls.floor((place, y + 20, z), (place, -80, z))
            fighter.m_position[:] = [place, floor[1] + 4.5, z]
            fighter.enter(0)
        one.m_angle = math.pi / 2

    def _thing(self, fight, node):
        return next(one for one in fight.m_walls.m_objects if (
            one.m_crate == node and one.m_flags & 1))

    def test_a_blow_breaks_a_pillar(self):
        fight = self._match(10, {'bt00_In2'})
        thing = self._thing(fight, 'bt00_In2')
        self._put(fight, thing, -22.0)
        broke = 0
        for frame in range(60):
            fight.step((HEAVY if frame == 3 else 0, 0))
            if fight.struck():
                broke += 1
                node, spot, way, power = fight.struck()[0]
                self.assertEqual(node, thing.m_control)
                self.assertGreater(way[0], 0.9)
                self.assertGreater(power, 1)
                self.assertTrue(any(one[0] in STAGE_CUES for one in (
                    fight.landed())))
                self.assertGreater(fight.m_fighters[0].m_stop, 0)
                self.assertTrue(fight.m_fighters[0].m_sparks)
        self.assertEqual(broke, 1)
        self.assertEqual(fight.m_broken, {thing.m_control})
        x, y, z = thing.m_center
        self.assertNotIn(thing, fight.m_walls._around(
            4, (x, y, z), (x, y, z), 5))

    def test_a_shot_breaks_a_pillar(self):
        fight = self._match(10, {'bt00_In2'})
        thing = self._thing(fight, 'bt00_In2')
        self._put(fight, thing, 25.0)
        for frame in range(90):
            fight.step((LIGHT | 8 if frame == 3 else 0, 0))
        self.assertEqual(fight.m_broken, {thing.m_control})

    def test_a_strong_one_stands_longer(self):
        fight = self._match(10, {'bh00_In2'})
        thing = self._thing(fight, 'bh00_In2')
        full = fight.m_things.left(thing.m_control)
        fight.m_things.hurt(thing.m_control, 30, (0, 0, 0), (0, 0, 1), 2.0)
        self.assertEqual(fight.m_things.left(thing.m_control), full - 30)
        self.assertEqual(fight.struck(), [])
        self.assertTrue(fight.landed())
        fight.m_things.hurt(thing.m_control, full, (0, 0, 0), (0, 0, 1), 2.0)
        fight.m_things.turn()
        self.assertEqual(fight.m_broken, {thing.m_control})

    def test_it_stays_broken_until_the_match_is_over(self):
        fight = self._match(3)
        node = next(one.m_control for one in fight.m_walls.m_objects
                    if one.m_control is not None)
        fight.m_things.hurt(node, ALL_OF_IT, (0, 0, 0), (0, 0, 1), 2.0)
        fight.m_things.turn()
        fight._begin()                              # another round
        self.assertIn(node, fight.m_walls.m_broken)
        fight.restart()
        self.assertEqual(fight.m_walls.m_broken, set())
        self.assertGreater(fight.m_things.left(node), 0)

    def test_select_repairs_the_room(self):
        training = c_training()
        training.update(spread=1, shape=1)
        fight = c_fight(self.m_files, 10, (1, 2), training=training)
        thing = self._thing(fight, 'bt00_In1')
        fight.m_things.hurt(thing.m_control, ALL_OF_IT, (0, 0, 0), (0, 0, 1),
                            2.0)
        fight.m_things.turn()
        self.assertTrue(fight.m_broken)
        fight.back()
        self.assertFalse(fight.m_broken or fight.m_walls.m_broken)

    def test_the_halves_have_walls_of_their_own(self):
        for stage in (3, 10):
            ground = 'stg/s%02d/s%02da' % (stage, stage)
            scene = parse_stg(self.m_files[ground + '.stg'])
            walls = read_walls(scene, parse_hit(self.m_files[
                ground + '.hit']))
            things = c_stage_things(scene, stage)
            for node in things.m_state.m_controllers:
                things.hurt(node, ALL_OF_IT, (0, 0, 0), (0, 0, 1), 2.0)
            things.turn()
            walls.m_broken = things.m_broken
            everything = [one for objects, *_rest in walls.m_kinds.values()
                          for one in objects]
            off = things.m_state.m_hit_disabled
            for one in everything:
                if one.m_flags & 1 and walls._whole(one):
                    self.assertNotIn(one.m_control, things.m_broken)
            self.assertTrue(off)


@unittest.skipUnless(ELF, 'needs the ELF of the EU beta')
class c_original_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m_elf = Path(ELF).read_bytes()

    def test_the_sounds(self):
        from stage_break_oracle import c_break_oracle
        ee = c_break_oracle(self.m_elf)
        for bank, cues in ((0, STAGE_CUES), (2, OWN_CUES[2][1])):
            place = ee.word(0x485F80 + 4 * bank)
            self.assertEqual(tuple(ee.read_int(place + 2 * index, 2)
                                   for index in range(len(cues))), cues)
        for _table, names in STAGE_HANDLERS.values():
            for name in names:
                info = native_break_class(name) if name else None
                for sound in (info['hit_sound'], *info['break_sounds']) if (
                        info) else ():
                    if sound:
                        self.assertIn(sound[0], (0, 2))
                        self.assertLess(sound[1], len(
                            STAGE_CUES) if not sound[0] else 2)
        self.assertEqual(STAGE_CUES[11], LANDS[0])

    def test_the_dust_of_each_stage(self):
        from stage_break_oracle import c_break_oracle
        ee = c_break_oracle(self.m_elf)
        for row, name in enumerate(FILES):
            self.assertEqual(ee.read(
                ee.word(0x48E8C0 + 8 * row), 16).decode(), name)
            self.assertEqual(ee.read(
                ee.word(0x48E8C4 + 8 * row), 17).decode(), puff_look(name))
        for stage, methods in STAGES.items():
            for effect, row in PUFFS[stage].items():
                place = ee.call(ee.word(methods + 0x50), 0x700000, effect)
                self.assertLess(place, ee.call(
                    ee.word(methods + 0x48), 0x700000))
                self.assertEqual(row, ee.call(
                    ee.word(methods + 0x4C), 0x700000, place), (
                        stage, effect))

    @unittest.skipUnless(DATA, 'needs the files of the EU beta')
    def test_what_a_blow_reaches(self):
        from stage_walls_oracle import compare_blows
        for stage in (1, 7):
            ground = 'stg/s%02d/s%02da' % (stage, stage)
            files = read_files([ground + '.stg', ground + '.hit'])
            met = compare_blows(self.m_elf, read_walls(
                parse_stg(files[ground + '.stg']), parse_hit(
                    files[ground + '.hit'])), 200)
            self.assertLess(met['differs'], 8)
            self.assertGreater(met['hit'], met['elsewhere'])


if __name__ == '__main__':
    unittest.main()
