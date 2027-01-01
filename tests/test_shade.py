"""The two tones of the fighters, and the light that makes them."""
import os
from pathlib import Path
import struct
import unittest

from arika.formats import dat as arika_dat
from arika.fight import shade

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
DATA = os.environ.get('SDBZ_EU_BETA_DATA')


class c_rule_tests(unittest.TestCase):
    def test_tones(self):
        self.assertEqual([shade.tone(light) for light in (
            -1, 0, 0.03, 0.04, 0.4, 0.41, 1)], [
                shade.NONE] * 3 + [shade.LITTLE] * 2 + [shade.FULL] * 2)

    def test_the_light_comes_from_the_left_of_the_camera(self):
        light = shade.AHEAD
        for _frame in range(20):
            light = shade.follow(light, (0, 0, 50), (0, 0, 0))
        for value, wanted in zip(light, (0.5 ** 0.5, 0, -0.5 ** 0.5)):
            self.assertAlmostEqual(value, wanted, 4)
        for _frame in range(20):                # and goes along with it
            light = shade.follow(light, (50, 0, 0), (0, 0, 0))
        for value, wanted in zip(light, (-0.5 ** 0.5, 0, -0.5 ** 0.5)):
            self.assertAlmostEqual(value, wanted, 4)

    def test_it_can_turn_around(self):
        self.assertAlmostEqual(sum(value ** 2 for value in shade.follow(
            (-0.5 ** 0.5, 0, 0.5 ** 0.5), (0, 0, 9), (0, 0, 0))), 1)

    def test_only_some_stages_have_a_color(self):
        self.assertEqual(shade.color_of(3), shade.WHITE)
        self.assertEqual(shade.color_of(5), shade.WHITE)
        self.assertLess(shade.color_of(8)[0], 0.6)


@unittest.skipUnless(ELF, 'needs the ELF of the EU beta')
class c_elf_tests(unittest.TestCase):
    def test_the_numbers_of_the_original(self):
        elf = Path(ELF).read_bytes()

        def floats(address, count):
            return struct.unpack_from('<%df' % count, elf, address - 0xFFF80)
        self.assertEqual(floats(0x4B2460, 2), (0.0, 45.0))
        for (stage, area), address in (
                ((5, 0), 0x488120), ((5, 1), 0x488130), ((8, 0), 0x48AB80),
                ((9, 0), 0x4870A0), ((3, 0), 0x48A3D0), ((4, 1), 0x486A20)):
            for one, two in zip(floats(address, 4),
                                shade.color_of(stage, area)):
                self.assertAlmostEqual(one, two, 4)


@unittest.skipUnless(DATA, 'needs SDBZ_EU_BETA_DATA')
class c_data_tests(unittest.TestCase):
    def test_the_picture_of_the_tones(self):
        folder = Path(DATA)
        folder = folder if folder.is_dir() else folder.parent
        entry = next(one for one in arika_dat.Archive(
            str(folder / 'INFO.DAT'), str(folder / 'GAME.DAT')).entries
            if one.name.replace('\\', '/').lower().strip('/') == (
                'dis/toon.pix'))
        with open(folder / 'GAME.DAT', 'rb') as data:
            data.seek(entry.offset)
            data = data.read(entry.size)
        width, height, pixels = arika_dat.tim2_rgba(
            data[data.index(b'TIM2'):])
        self.assertEqual(width, shade.COLUMNS)
        for row in range(height):
            for column in range(width):
                *color, clear = pixels[4 * (row * width + column):][:4]
                self.assertEqual(color, [0, 0, 0])
                self.assertAlmostEqual(1 - clear / 256, shade.tone(
                    (column + 0.5) / width), 6)


if __name__ == '__main__':
    unittest.main()
