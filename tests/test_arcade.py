"""The arcade disc: its file names, its effects and what it lacks."""
import os
import random
import struct
import unittest

import numpy as np

from arika.fight import fight
from arika.fight.effects import ADDS, c_effect
from arika.fight.fighter import c_moves
from arika.formats import arcade, builds

DATA = os.environ.get('SDBZ_ARCADE_DATA')       # the folder of its INFO.DAT
FIGHTERS = 1, 2, 3, 4, 5, 9, 10, 12, 22, 23, 24, 25


def part(name, layout='', *values):
    return name.encode().ljust(8, b'\0') + struct.pack('<' + layout, *values)


def curve(name, *keys):
    layout = '%dfi' % (arcade.KEYS[name] - 1)
    return part(name, '2I', len(keys), len(keys)) + b''.join(
        struct.pack('<' + layout, *key) for key in keys)


def an_effect():
    """One element: a square that moves ahead, grows and fades."""
    corners = ((-1, -1, 0, 0, 1), (-1, 1, 0, 0, 0), (1, -1, 0, 1, 1),
               (1, 1, 0, 1, 0))
    element = (
        struct.pack('<I4s2I', 0, b'ELE', 0, 65538) +
        part('EMITTER', '2H4h2f2I6f3f', 1, 1, 1, 0, 5, 2, 0, 0, 0, 2,
             *(0,) * 9) +
        part('OBJECT', '6I', 11, 11, ADDS, 3, 0, 1) +
        b''.join(struct.pack('<5f', *corner) for corner in corners) +
        part('TEXTURE') + b'e00027t01.gsm\0\0\0' + struct.pack('<2H', 2, 2) +
        curve('LMOVE', (0, 0, 1, 0.5, 0, 0)) +
        curve('LSIZE', (1, 1, 1, 0.1, 0.1, 0.1, 0, 0, 0, 0)) +
        curve('VTXCOL0', (1, 0.5, 0.25, 0, -0.1, 0, 0, 0, 0)) + b'END\0')
    return (struct.pack('<4sII', b'EFF', 0, 65538) + part('REFELE', 'I', 1) +
            element + part('ELEDATA', 'f2I', 20, 0, 1) + struct.pack(
                '<2I10fI', 0, 1, 1, 1, 1, 0, 0, 0, 1, 0, 4, 0, 3) + b'END\0')


class c_arcade_tests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(builds.use, {})

    def test_its_files_get_the_later_names(self):
        files = arcade.as_later({
            'bgm/end.ams': b'1', 'stg/se00/se00028.eb3': b'2',
            'eff\\E00\\e00027.eb3': b'3', 'ply/p01/p01a.mdl': b'4'})
        self.assertEqual(files, {
            'sqm/end.ams': b'1', 'eff/se00/se00028.ebz': b'2',
            'eff/e00/e00027.ebz': b'3', 'ply/p01/p01a.mdl': b'4'})

    def test_an_effect_plays(self):
        effect = c_effect(an_effect(), chooser=random.Random(1))
        for _frame in range(3):
            effect.step()
        self.assertEqual(list(effect.copies()), [])     # it begins at 3
        effect.step()
        effect.step()
        copies = list(effect.copies())
        self.assertEqual(len(copies), 2)
        one = copies[0]
        np.testing.assert_allclose(one.matrix[:3, 3], (0, 4, 1), atol=1e-6)
        np.testing.assert_allclose(one.size, (1.2,) * 3, atol=1e-6)
        np.testing.assert_allclose(one.tint, (0.5, 0.25, 0, 0.8), atol=1e-6)
        self.assertEqual((one.mode, one.faces, one.hides), (ADDS, True, True))
        self.assertEqual(list(c_effect(an_effect(), 2).copies()), [])
        frames = 5
        while effect.step():
            frames += 1
        self.assertEqual(frames, 3 + 11)

    def test_something_else_is_refused(self):
        for data in (an_effect()[:-4], an_effect() + b'more',
                     an_effect().replace(b'LMOVE', b'OTHER')):
            with self.assertRaises((ValueError, struct.error)):
                arcade.parse_effect(data)

    def test_parts_of_a_move_that_are_not_there(self):
        moves = c_moves(1, {})
        records = moves.m_actions[101]
        stands = records[0]['motion_id'], records[0]['variant']
        slot, more = next(
            (slot, more) for slot, more in moves.m_actions.items()
            if len({(one['motion_id'], one['variant']) for one in more}) > 2
            and slot != 101)
        first = more[0]['motion_id'], more[0]['variant']
        moves.m_lengths.update({stands: 30, first: 10})
        last = max(index for index, one in enumerate(more) if (
            one['motion_id'], one['variant']) == first)
        self.assertEqual(moves.action(slot, len(more) - 1).m_index, last)
        del moves.m_lengths[first]
        self.assertIs(moves.action(slot, 2).m_records, records)

    def test_what_may_be_missing(self):
        builds.use({})
        everything = fight.lacking({}, 1, (1, 2))
        builds.use({builds.ARCADE_EFFECT: b''})
        less = fight.lacking({}, 1, (1, 2))
        self.assertLess(set(less), set(everything))
        self.assertIn('ply/p01/p01a.mdl', less)
        self.assertNotIn('eff/se00/se00028.ebz', less)


@unittest.skipUnless(DATA, 'needs SDBZ_ARCADE_DATA')
class c_disc_tests(unittest.TestCase):
    def setUp(self):
        from arika.formats.dat import Archive
        self.addCleanup(builds.use, {})
        archive = Archive(DATA + '/INFO.DAT', DATA + '/GAME.DAT')
        files = {}
        with open(DATA + '/GAME.DAT', 'rb') as game:
            for entry in archive.entries:
                if entry.name.startswith(('ply/p', 'eff/', 'stg/', 'spt/')):
                    game.seek(entry.offset)
                    files[entry.name] = game.read(entry.size)
        builds.use(files)
        self.m_files = arcade.as_later(files)

    def test_all_effects_are_read(self):
        effects = [data for data in self.m_files.values()
                   if data[:4] == arcade.MAGIC]
        self.assertEqual(len(effects), 53)
        for data in effects:
            for element in arcade.parse_effect(data).elements:
                keys = element.curves
                self.assertTrue(all(keys.get('VTXCOL%d' % corner) == keys.get(
                    'VTXCOL0') for corner in range(4)))
            c_effect(data).step()

    def test_all_fighters_fight(self):
        random.seed(4)
        for stage, pair in enumerate(zip(FIGHTERS[::2], FIGHTERS[1::2]), 1):
            match = fight.c_fight(self.m_files, stage, pair, computers=(8, 8))
            for _frame in range(400):
                match.step()


if __name__ == '__main__':
    unittest.main()
