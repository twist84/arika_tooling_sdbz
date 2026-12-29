"""Particle effects: schedules, shapes, curves, and the original update."""
import os
from pathlib import Path
import random
import struct
import unittest

import numpy as np

from arika_effects import c_effect
import arika_wish_stage as stage

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
ARCHIVE = os.environ.get('SDBZ_EU_BETA_DATA')       # folder of INFO.DAT
IDENTITY = (1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)
END = struct.pack('<i', -1).ljust(64, b'\0')


def emitter(life=5, times=1, every=1, count=1, shape=0, spread=(0,) * 6,
            reach=(0, 0), curves=()):
    """An emitter; `curves` are (number, bytes of its keys)."""
    head = struct.pack('<12i', 0, life, 2, 0, 0, 0, 1, 0, 0, times, 0, every)
    head += struct.pack('<i2f2i6f', count, *reach, 2, shape, *spread)
    head = head.ljust(0x70, b'\0')
    body, offsets = END, [0x90] * 7
    for number, keys in curves:
        offsets[number] = 0x90 + len(body)
        body += keys + END
    return head + struct.pack('<7I', *offsets) + bytes(4) + body


def effect(*emitters, starts=None, masks=None, faces=0, move=(0, 0, 0)):
    """A file with one track for each emitter."""
    count = len(emitters)
    head = 0x20 + 144 * count
    data = struct.pack('<4s2HIf4I', b' ZBE', 1, 1, head, 100.0, faces, 0, 0,
                       count)
    for index in range(count):
        data += struct.pack(
            '<4I', index, (masks or [1] * count)[index],
            (starts or [0] * count)[index], 0)
        data += struct.pack('<16f', *IDENTITY[:12], *move, 1)
        data += struct.pack('<16f', *IDENTITY)
    offsets, at = [], head + 0x108 + 4 * count
    for part in emitters:
        offsets.append(at)
        at += len(part)
    names = struct.pack('<2I8s8x', 288, 1, b'LIGHT').ljust(0x108, b'\0')
    return data + names + struct.pack('<%dI' % count, *offsets) + b''.join(
        emitters)


class c_effect_tests(unittest.TestCase):
    def _run(self, data, frames, **more):
        running = c_effect(data, chooser=random.Random(1), **more)
        counts = []
        for _ in range(frames):
            alive = running.step()
            counts.append(len(list(running.copies())))
        return running, counts, alive

    def test_a_track_waits_for_its_frame_and_its_mask(self):
        data = effect(emitter(life=1), emitter(life=1), starts=[0, 4],
                      masks=[1, 2])
        self.assertEqual(self._run(data, 8)[1], [1, 1, 0, 0, 0, 0, 0, 0])
        self.assertEqual(self._run(data, 8, mask=3)[1],
                         [1, 1, 0, 0, 1, 1, 0, 0])
        self.assertFalse(self._run(data, 8, mask=3)[2])

    def test_rounds(self):
        three = effect(emitter(life=0, times=3, every=2, count=2))
        self.assertEqual(self._run(three, 8)[1], [2, 0, 2, 0, 2, 0, 0, 0])
        endless = effect(emitter(life=0, times=-1, every=3))
        running, counts, alive = self._run(endless, 300)
        self.assertEqual((sum(counts), alive), (100, True))

    def test_curves_move_turn_grow_and_fade(self):
        data = effect(emitter(curves=(
            (0, struct.pack('<iIff4f', 0, 7, 2.0, 0.5, 0, 1, 0, 1)),
            (2, struct.pack('<iIff4f', 0, 5, np.pi / 2, 0, 0, 1, 0, 1)),
            (4, struct.pack('<iI14f', 0, 5, 0, 0, 1, 0, 0, 1, 0, 0, 0, 1,
                            3, 3, 3, 1)),
            (6, struct.pack('<iI10f', 0, 3, 0, 0, 0, 0, 0, -0.25,
                            1, 1, 1, 1)))), move=(0, 10, 0))
        running, _counts, _alive = self._run(data, 2)
        (name, matrix, size, tint, adds, faces), = running.copies()
        self.assertEqual((name, adds, faces), ('LIGHT', True, False))
        np.testing.assert_allclose(matrix[:3, 3], (0, 14.5, 0))
        np.testing.assert_allclose(matrix[:3, 0], (-1, 0, 0), atol=1e-6)
        np.testing.assert_allclose(size, (5, 3, 3))
        self.assertEqual(tint[3], 0.5)

    def test_the_shape_throws_copies_in_a_cone(self):
        data = effect(emitter(
            count=200, shape=9, reach=(50, 0),
            spread=(0, 0, 0.5, 0.5, np.pi, -2 * np.pi)))
        running, _counts, _alive = self._run(data, 1)
        places = np.array([copy[1][:3, 3] for copy in running.copies()])
        np.testing.assert_allclose(np.linalg.norm(places, axis=1), 50)
        tilt = np.arccos(places[:, 2] / 50)
        self.assertTrue(0.5 <= tilt.min() < 0.55 and 0.95 < tilt.max() <= 1)
        self.assertLess(abs(places[:, :2].mean()), 6)

    def test_unknown_kinds_are_refused(self):
        with self.assertRaises(ValueError):
            c_effect(b'nonsense')
        with self.assertRaisesRegex(ValueError, 'shape 5'):
            self._run(effect(emitter(shape=5, spread=(1,) * 6)), 1)

    def test_the_scene_starts_and_ends_them(self):
        from arika_wish_paths import c_paths
        from test_arika_wish_stage import made_up_paths
        model = stage.c_wish_stage(
            c_paths(made_up_paths()), 28, chooser=random.Random(1), effects={
                stage.BURST: effect(emitter(life=20)),
                stage.RUSH: effect(emitter(times=-1, every=3), masks=[2])})
        model.play('summon')
        seen = {}
        for frame in range(1000):
            model.step()
            for kind in model.m_effects:
                seen.setdefault(kind, []).append(frame - 91)
        self.assertEqual(
            {kind: (frames[0], frames[-1]) for kind, frames in seen.items()},
            {stage.BURST: (466, 486), stage.RUSH: (710, 779)})


@unittest.skipUnless(ELF and ARCHIVE, 'SDBZ_EU_BETA_ELF or _DATA not set')
class c_original_code_tests(unittest.TestCase):
    def test_every_particle_of_the_wish_scene_matches(self):
        from arika_dat import Archive
        from effect_oracle import compare_effect
        files = {}
        with open(ARCHIVE + '/GAME.DAT', 'rb') as data:
            for entry in Archive(ARCHIVE + '/INFO.DAT',
                                 ARCHIVE + '/GAME.DAT').entries:
                if entry.name in ('stg/sgmk36/sgmk36eff.ebz',
                                  'eff/e00/e00099.ebz'):
                    data.seek(entry.offset)
                    files[entry.name] = data.read(entry.size)
        elf = Path(ELF).read_bytes()
        frames = [compare_effect(elf, data)
                  for _name, data in sorted(files.items())]
        self.assertEqual([[count for _name, count in effect]
                          for effect in frames],
                         [[21, 21], [108, 108, 108, 101, 21, 41]])


if __name__ == '__main__':
    unittest.main()
