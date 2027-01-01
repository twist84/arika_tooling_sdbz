"""Stage 5, before and after enough of it broke."""
import os
import random
import unittest
from pathlib import Path

from arika.stage import ruin

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
DATA = os.environ.get('SDBZ_EU_BETA_DATA')


def node(name, children=(), high=None):
    out = {'name': name, 'children': list(children)}
    if high is not None:
        out['translation'] = [1.0, high, 2.0]
    return out


def scene():
    nodes = [node('STAGE', (1, 2, 3, 5)), node('_2anfield'),
             node('_2bnfield'), node('Figm05', (4, 6), 15.5),
             node('Figm15', (7,), 6.7), node('Figm06', (), 0.0),
             node('HitBncy04'), node('Brk')]
    return {'stage_root': 0, 'nodes': nodes}


class c_rule_tests(unittest.TestCase):
    def test_the_two_looks(self):
        whole = scene()
        before, after = ruin.layouts(whole)
        self.assertEqual(before['nodes'][0]['children'], [1, 3, 5])
        self.assertEqual(after['nodes'][0]['children'], [2, 3, 5])
        self.assertEqual(before['nodes'][3]['children'], [4])
        self.assertEqual(after['nodes'][3]['children'], [4, 6])
        self.assertEqual(before['nodes'][3]['translation'], [0.0] * 3)
        self.assertEqual(after['nodes'][3]['translation'][1], 15.5)
        self.assertEqual(whole, scene())        # which is left alone
        self.assertEqual(after['parts'], {
            3: 'Figm05', 4: 'Figm15', 6: 'Figm05', 7: 'Figm15'})

    def test_what_breaks_counts(self):
        one = ruin.c_ruin(ruin.layouts(scene())[1])
        for handler in (1, 13, 5, 4, 19, 0):    # a tree, a house, a rock
            one.broke(handler)
        self.assertEqual((one.m_count, one.ruined()), (9, False))
        one.broke(3)
        self.assertTrue(one.ruined())
        one.restart()
        self.assertFalse(one.ruined())

    def test_a_piece_rises_with_the_one_below(self):
        one = ruin.c_ruin(ruin.layouts(scene())[1])
        self.assertAlmostEqual(one.parts()['Figm05'][1, 3], -15.5)
        self.assertAlmostEqual(one.parts()['Figm15'][1, 3], -22.2)
        for _frame in range(200):
            one.step(False)                     # not while nobody fights
        self.assertEqual((one.m_time, one.m_group), (0, 0))
        for _frame in range(61 * 60):
            one.step(True)
        self.assertEqual((one.m_group, one.parts()), (5, {}))


@unittest.skipUnless(ELF and DATA, 'needs SDBZ_EU_BETA_ELF and _DATA')
class c_original_code_tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from arika.formats.dat import Archive
        from arika.formats.stages import parse_stg
        folder = Path(DATA)
        with open(folder / 'GAME.DAT', 'rb') as data:
            for entry in Archive(str(folder / 'INFO.DAT'),
                                 str(folder / 'GAME.DAT')).entries:
                if entry.name == 'stg/s05/s05a.stg':
                    data.seek(entry.offset)
                    cls.m_scene = parse_stg(data.read(entry.size))
        cls.m_looks = ruin.layouts(cls.m_scene)
        cls.m_elf = Path(ELF).read_bytes()

    def _native(self, seed=1):
        from ruin_oracle import c_native_ruin
        places = {node['name']: node['translation'] for node in (
            self.m_scene['nodes']) if 'translation' in node}
        chooser = random.Random(seed)
        return c_native_ruin(self.m_elf, places, lambda: (
            chooser.randrange(60))), places

    def _names(self, look):
        nodes, waiting, names = look['nodes'], [look['stage_root']], set()
        while waiting:
            node = nodes[waiting.pop()]
            names.add(node['name'])
            waiting += node['children']
        return names

    def test_which_pieces_there_are(self):
        native, places = self._native()
        everything = self._names(self.m_scene)
        for ruins, look in enumerate(self.m_looks):
            native.show(ruins)
            gone = everything - self._names(look)
            looked_up = set(native.m_nodes) & everything
            self.assertEqual(
                {name for name in gone if not name.startswith('Hit')},
                native.hidden() & everything)
            self.assertFalse(looked_up - native.hidden() - self._names(
                look) - {name for name in looked_up if name.startswith(
                    'Hit')})
            for name in looked_up:
                if name.startswith('Figm') and not ruins:
                    self.assertEqual(native.place(name), (0.0, 0.0, 0.0))
        moved = {name for name in native.m_nodes if name.startswith('Figm')}
        self.assertEqual(moved, {name for name in everything if (
            name.startswith('Figm'))})

    def test_a_minute_in_the_ruins(self):
        native, places = self._native(7)
        ours = ruin.c_ruin(self.m_looks[1], random.Random(7))
        native.show(True)
        self.assertEqual(native.m_quakes, [ruin.ALWAYS])
        chooser, names = random.Random(2), sorted(ours.m_high)
        water = ruin.flows(self.m_looks[1])
        frame = 0
        while ours.m_group < len(ruin.RISES) or frame < 4000:
            fights = frame % 900 > 100
            quakes = ours.step(fights)
            self.assertEqual(sorted(native.step(True, fights)),
                             sorted(quakes), frame)
            frame += 1
            if frame % 40 and not (ours.m_up and not chooser.randrange(9)):
                continue
            for name in names:
                x, y, z = places[name]
                for a, b in zip((x, y + ours._low(name), z),
                                native.place(name)):
                    self.assertAlmostEqual(a, b, delta=0.02, msg=(
                        frame, name))
            for name in water & set(native.m_nodes):
                if name != '_1UVbnsgmk1904':
                    self.assertIn(native.flow(name), {
                        ruin.flow(name, tick) for tick in range(80)})

    def test_when_it_is_ruined(self):
        native, _places = self._native()
        ours = ruin.c_ruin(self.m_looks[1])
        native.show(False)
        chooser = random.Random(3)
        while not ours.ruined():
            self.assertIsNone(native.begins())
            handler = chooser.randrange(20)
            ours.broke(handler)
            native.count(ruin.COUNTS.get(handler, 0))
        self.assertEqual(native.begins(), 1)
        native.show(True)
        self.assertIsNone(native.begins())      # once


@unittest.skipUnless(DATA, 'needs SDBZ_EU_BETA_DATA')
class c_match_tests(unittest.TestCase):
    @staticmethod
    def _fights(match):
        while match.m_rounds.m_phase != 'fight' or (
                match.m_fighters[0].m_held):
            match.step()

    def test_the_next_round_is_in_the_ruins(self):
        from arika.formats.dat import Archive
        from arika.fight.fight import c_fight, needed
        folder, files, wanted = Path(DATA), {}, set(needed(5, (1, 2)))
        with open(folder / 'GAME.DAT', 'rb') as data:
            for entry in Archive(str(folder / 'INFO.DAT'),
                                 str(folder / 'GAME.DAT')).entries:
                if entry.name in wanted:
                    data.seek(entry.offset)
                    files[entry.name] = data.read(entry.size)
        match = c_fight(files, 5, (1, 2))
        self._fights(match)
        self.assertEqual((match.m_area, match.lifts()), (0, {}))
        rocks = [index for index, node in enumerate(match.m_things.m_nodes)
                 if (node.get('state_control') or {}).get(
                     'handler_index') in range(5, 13)][:2]
        blows = list(rocks)

        def meet():
            while blows:                        # as a blast would do it
                match.m_things.hurt(
                    blows.pop(), 10 ** 6, (0, 0, 0), (0, 0, 1), 1)
        match.m_blasts.meet = meet
        match.step()
        # Two rocks, and a tree that stands on one of them.
        self.assertEqual((match.m_ruin.m_count, match.m_area), (11, 0))
        match._begin()
        self.assertEqual(match.m_area, 1)
        self.assertTrue(set(rocks) <= match.m_walls.m_broken)
        self._fights(match)
        self.assertEqual(len(match.lifts()), 14)
        one = match.m_fighters[0]
        self.assertTrue(one.m_grounded)
        match.m_ruin.m_group = len(ruin.RISES)
        match.step()
        self.assertEqual(match.lifts(), {})
        self.assertIsNotNone(match.m_walls.floor(
            (-30.0, 100.0, 30.0), (-30.0, 70.0, 30.0)))     # it is up
        match.restart()
        self.assertEqual((match.m_area, match.m_ruin.m_count), (0, 0))
        self.assertFalse(match.m_walls.m_broken)
        self.assertIsNone(match.m_walls.floor(
            (-30.0, 100.0, 30.0), (-30.0, 70.0, 30.0)))


if __name__ == '__main__':
    unittest.main()
