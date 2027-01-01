"""What is done in bulk gives the same as one by one."""
import random
import struct
from types import SimpleNamespace
import unittest

import numpy as np

from arika.formats.dat import tim2_rgba
from arika.fight.fight_body import c_skeleton
from arika.formats.importing import c_gltf_reader
from arika.formats.models import c_gltf, local_matrix
from arika.rules import sample_native_track


def tim2(kind, width, height, image, palette=b'', colors=0, clut=3):
    head = struct.pack('<IIIHHBBBBHH', 48 + len(image) + len(palette),
                       len(palette), len(image), 48, colors, 0, 1, clut, kind,
                       width, height)
    return b'TIM2\x04\x00\x01\x00' + bytes(8) + head.ljust(
        48, b'\0') + image + palette


def pixels(entries):
    return b''.join(entry[:3] + bytes([min(255, 2 * entry[3])])
                    for entry in entries)


class c_tests(unittest.TestCase):
    def setUp(self):
        self.m_lot = random.Random(4)

    def test_pictures(self):
        lot = self.m_lot
        palette = [lot.randbytes(4) for _each in range(256)]
        image = lot.randbytes(16 * 4)
        self.assertEqual(tim2_rgba(tim2(3, 4, 4, image)), (4, 4, pixels(
            image[at:at + 4] for at in range(0, 64, 4))))
        image = lot.randbytes(8 * 5)
        for clut, place in ((0x83, lambda one: one), (3, lambda one: (
                one & ~0x18 | (one & 8) << 1 | (one & 16) >> 1))):
            self.assertEqual(tim2_rgba(tim2(
                5, 8, 5, image, b''.join(palette), 256, clut))[2], pixels(
                    palette[place(one)] for one in image))
        image = lot.randbytes(8)                # 15 pixels: a half is left
        self.assertEqual(tim2_rgba(tim2(
            4, 5, 3, image, b''.join(palette[:16]), 16))[2], pixels(
                palette[image[index // 2] >> 4 * (index % 2) & 15]
                for index in range(15)))
        with self.assertRaisesRegex(ValueError, 'palette index'):
            tim2_rgba(tim2(5, 1, 1, b'\x20', bytes(64), 16))

    def test_numbers_of_a_model(self):
        gltf = c_gltf()
        rows = [[self.m_lot.uniform(-9, 9) for _each in range(3)]
                for _row in range(20)]
        wanted = [gltf.array(rows, 'VEC3'),
                  gltf.array(list(range(9)), 'SCALAR', 5125),
                  gltf.array([[1, 2, 3, 4]] * 3, 'VEC4', 5123)]
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'one.gltf'
            path.write_text(json.dumps(gltf.to_document()))
            reader = c_gltf_reader(path)
            for index in wanted:
                np.testing.assert_array_equal(
                    reader.array(index), reader.accessor(index))

    def test_places(self):
        lot = self.m_lot
        for _time in range(50):
            place = dict(translation=[lot.uniform(-9, 9) for _ in range(3)],
                         rotation=[lot.gauss(0, 1) for _ in range(4)],
                         scale=[lot.uniform(0.1, 3) for _ in range(3)])
            bones = c_skeleton([dict(place, name='one', parent=-1)],
                               SimpleNamespace(m_bones={}))
            np.testing.assert_allclose(
                bones.bone('one'), local_matrix(place))

    def test_a_track(self):
        times = [index / 30 for index in range(40)]
        track = dict(times=times, values=[[index, -index, 0.5]
                                          for index in range(40)])
        for time in (0, 1e-6, 0.5, 0.51, 1.2999, 1.3, 7.0):
            self.assertAlmostEqual(sample_native_track(
                track, time, 'translation')[0], min(39, 30 * time), 3)


if __name__ == '__main__':
    unittest.main()
