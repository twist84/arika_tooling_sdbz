"""The 3D wish scene: its paths, its parts, and the original code beside it."""
from concurrent.futures import ProcessPoolExecutor
import math
import os
from pathlib import Path
import random
import struct
import unittest

from arika.screens import wish_stage as stage
from arika.screens.native_wish_scene import c_native_wish_scene
from arika.screens.native_wishes import c_wish_book, c_wish_save
from arika.screens.wish_paths import (
    CAMERAS, OPEN, WIDEST, c_jaw, c_path, c_paths)

ELF = os.environ.get('SDBZ_EU_BETA_ELF')
ARCHIVE = os.environ.get('SDBZ_EU_BETA_DATA')       # folder of INFO.DAT
LENGTHS = {0: 90, 1: 853, 2: 913, 3: 972, 4: 100, 5: 250, 6: 180, 7: 160,
           8: 138, 9: 90, 10: 160, 11: 340, 12: 635, 13: 315}


def keys(rows):
    return b''.join(struct.pack('<i%df' % (len(row) - 1), *row)
                    for row in rows) + struct.pack('<i', -100)


def made_up_paths():
    """A file like shen.pas: each path stands still at its own number."""
    count = 59
    table, body = b'', b''
    start = 16 + 32 * count
    for index in range(count):
        offsets = []
        for width in (3, 3, 1 if index < CAMERAS else 3, 1):
            offsets.append(start + len(body))
            values = [float(index)] * width
            body += keys([(-1, *values), (0, *values), (1000, *values)])
        table += struct.pack('<8I', 1, 0, 0, LENGTHS.get(index, 60), *offsets)
    return struct.pack('<4I', count, 0, 0, 0) + table + body


class c_path_tests(unittest.TestCase):
    def test_straight_between_keys_and_still_outside(self):
        path = c_path(keys([(0, 1, 2, 3), (4, 5, 2, -1)]), 0, 3)
        self.assertEqual(path.at(-5), (1, 2, 3))
        self.assertEqual(path.at(1), (2, 2, 2))
        self.assertEqual(path.at(9), (5, 2, -1))

    def test_the_camera_bends_through_a_gap(self):
        path = c_path(keys([(t, t * t) for t in (0, 1, 2, 4, 5)]), 0, 1)
        self.assertEqual(path.bend(2), (4,))
        self.assertAlmostEqual(path.bend(3)[0], 9, delta=0.4)
        self.assertNotEqual(path.bend(3), path.at(3))

    def test_keys_must_be_in_order(self):
        with self.assertRaises(ValueError):
            c_path(keys([(4, 1), (2, 1)]), 0, 1)

    def test_records(self):
        paths = c_paths(made_up_paths())
        self.assertEqual(paths.length(12), 635)
        self.assertEqual(paths.camera(3, 7), ((3,) * 3, (3,) * 3, 3, 3))
        self.assertEqual(paths.object(20, 7), [(20,) * 3] * 3)

    def test_the_jaw_closes_between_words(self):
        # One line: wide open, a pause, half open for a moment, the end.
        cues = [(0.0, 0, 4, 0), (1.0, 0, 3, 0), (1.1, 0, 0, 0x1000)]
        body = b''.join(struct.pack('<fBBH', *cue) for cue in cues)
        jaw = c_jaw(struct.pack('<10I', 3, 0, 0, 0, 0, 0, 1, 40, 0, 0) +
                    struct.pack('<I', 44) + body)
        self.assertEqual(jaw.at(0, 0), 0)
        self.assertAlmostEqual(jaw.at(0, OPEN / 2), WIDEST / 2)
        self.assertAlmostEqual(jaw.at(0, 0.5), WIDEST)
        self.assertAlmostEqual(jaw.at(0, 0.9), WIDEST / 2)
        self.assertAlmostEqual(jaw.at(0, 1.05), WIDEST / 8)
        self.assertEqual(jaw.at(0, 1.2), 0)


class c_stage_tests(unittest.TestCase):
    def _play(self, scene, model, watch=lambda _frame: None):
        model.play(scene)
        frame, sounds = 0, []
        while True:
            sounds += [(frame, sound) for sound in model.step()]
            if model.done():
                return frame, sounds
            watch(frame)
            frame += 1

    def test_the_dragon_comes_out_of_the_balls(self):
        model = stage.c_wish_stage(c_paths(made_up_paths()), 28)
        seen = {}

        def watch(frame):
            for name, value in (
                    ('balls', model.m_nodes[5].m_shown),
                    ('rings', model.m_nodes[14].m_shown),
                    ('dragon', model.m_dragon.m_shown),
                    ('night', model.m_night == 1.0)):
                if value:
                    seen.setdefault(name, frame)
        frames, sounds = self._play('summon', model, watch)
        self.assertEqual(seen, {
            'balls': 91, 'night': 326, 'rings': 664, 'dragon': 777})
        self.assertEqual(frames, 91 + 854 + 101 + 251 + 181)
        self.assertIn((777, (7, 9)), sounds)
        self.assertFalse(any(node.m_shown for node in model.m_nodes))
        self.assertAlmostEqual(model.light(), 0.2)

    def test_hums_come_and_go(self):
        model = stage.c_wish_stage(c_paths(made_up_paths()), 28)
        humming = {}

        def watch(_frame):
            for channel, *change in model.m_hums:
                if len(change) == 3:
                    humming[channel] = change[1:]
                elif channel is None:
                    humming.clear()
                else:
                    humming.pop(channel, None)
        self._play('summon', model, watch)
        self.assertEqual(humming, {
            stage.BREATH: [13, 0.15], stage.ROAR: [15, 1.0]})
        self._play('leave', model, watch)
        self.assertEqual(humming, {})
        model.play('summon')
        model.skip()
        watch(0)
        self.assertEqual(len(humming), 2)

    def test_the_caller_moves_his_lips(self):
        talk = struct.pack('<fBBHfBBH', 0.0, 0, 4, 0, 1.0, 0, 0, 0x1000)
        lists = [struct.pack('<I', 40 + 4 * 48)] * 48
        lips = struct.pack('<10I', 3, 0, 0, 0, 40, 40, 4, 40, 4, 40)
        lips = lips + b''.join(lists) + talk
        model = stage.c_wish_stage(c_paths(made_up_paths()), 28, lips=lips)
        shown = {}

        def watch(frame):
            shown[frame] = model.m_expression
            if model.m_spoken:
                shown['spoken'] = frame, model.m_spoken
        self._play('summon', model, watch)
        self.assertEqual(shown['spoken'], (91 + 14, (0, 28)))
        self.assertEqual(shown[135]['pair'], 'AC')
        self.assertGreater(shown[135]['blend'], 0.9)

    def test_a_long_speech_makes_everything_wait(self):
        ends = [self._play('summon', stage.c_wish_stage(
            c_paths(made_up_paths()), fighter))[0] for fighter in (28, 4, 1)]
        self.assertEqual([end - ends[0] for end in ends], [0, 60, 119])

    def test_he_leaves_in_a_flash_and_the_day_returns(self):
        model = stage.c_wish_stage(c_paths(made_up_paths()))
        model.play('summon')
        model.skip()
        self.assertTrue(model.m_dragon.m_shown)
        self.assertEqual(model.m_night, 1.0)
        shades = {}

        def watch(frame):
            shades[frame] = model.m_shade
            if frame == 321:
                self.assertEqual(model.m_flash, 15)
        self._play('leave', model, watch)
        self.assertEqual((shades[240], shades[270], shades[300]), (1, 0.5, 0))
        self.assertFalse(model.m_dragon.m_shown)
        self.assertEqual((model.m_night, model.light()), (0.0, 1.0))

    def test_the_words_wait_for_the_dragon(self):
        from wish_menu_oracle import c_guide, random_case
        chooser, card, _save, _rolls = random_case(3)
        shenron = stage.c_wish_stage(c_paths(made_up_paths()), 28)
        scene = c_native_wish_scene(c_wish_book(
            card, c_wish_save(), chooser.randrange), random.Random(1), shenron)
        guide, voices, fades = c_guide(0, 0, 1), [], []
        for frame in range(6000):
            sounds = scene.step(
                guide(scene.m_menu) if scene.m_step == scene._choose else
                ('confirm',) if frame % 30 == 0 else ())
            voices += [(frame, number) for bank, number in sounds if bank == 8]
            fades.append((scene.fade(), scene.flash()))
            if scene.m_state == 'done':
                break
        self.assertEqual(scene.m_result, 'granted')
        self.assertEqual([number for _frame, number in voices], [0, 1, 2])
        self.assertEqual(voices[0][0], 1 + 91 + 854 + 101 + 251)
        self.assertEqual(fades[-1][0], 1.0)
        self.assertEqual(sum(flash == 1.0 for _fade, flash in fades), 2)

    def test_oolong_spoils_the_popular_wish(self):
        from arika.screens.native_cards import c_card
        from wish_menu_oracle import c_guide
        card = c_card('K', 4, 1, balls=0x7F, marks=0x40)
        shenron = stage.c_wish_stage(
            c_paths(made_up_paths()), 4, ground=lambda _x, _z: 20.5)
        scene = c_native_wish_scene(c_wish_book(
            card, c_wish_save(), random.Random(1).randrange),
            random.Random(1), shenron)
        row = [wish.m_number for wish in scene.m_book.m_genres[2]].index(13)
        guide, said, seen = c_guide(0, 2, row), [], set()
        for frame in range(6000):
            sounds = scene.step(
                guide(scene.m_menu) if scene.m_step == scene._choose else
                ('start',) if scene.m_step == scene._ask else ())
            said += [sound for sound in sounds if sound[0] in (8, 15)]
            if shenron.m_oolong.m_shown:
                seen.add('oolong')
                self.assertEqual(shenron.m_oolong.m_position[1], 20.5)
            if shenron.m_prize.m_shown:
                seen.add('prize')
            if scene.m_state == 'done':
                break
        self.assertEqual(scene.m_result, 'granted')
        self.assertEqual((card.balls, card.wishes[13]), (0, 1))
        self.assertIsNone(scene.m_answer)       # no window this time
        self.assertEqual(seen, {'oolong', 'prize'})
        self.assertFalse(shenron.m_oolong.m_shown)
        self.assertEqual([sound[1] for sound in said if sound[0] == 8],
                         [1, 2])
        self.assertIn(said[-1], ((15, 5), (15, 7)))

    def test_start_skips_the_arrival(self):
        shenron = stage.c_wish_stage(c_paths(made_up_paths()), 28)
        scene = c_native_wish_scene(None, random, None)
        scene.m_stage = shenron
        scene.m_menu.step = lambda _pressed: ()
        for frame in range(40):
            scene.step(('start',) if frame == 30 else ())
        self.assertEqual(scene.m_step, scene._choose)
        self.assertTrue(shenron.m_dragon.m_shown)

    @unittest.skipUnless(ELF, 'SDBZ_EU_BETA_ELF not set')
    def test_poses_are_those_of_the_game(self):
        from arika.motion.actions import common_tables
        numbers = {'msnr0001l': (1, 0), 'msnr0002a': (2, 0),
                   'msnr0002l': (2, 1), 'msnr0003l': (3, 0),
                   'msnr0010l': (10, 0), 'msnr0011': (11, 0),
                   'msnr0012a': (12, 0), 'msnr0012l': (12, 1),
                   'msnr0013': (13, 0), 'msnr0014l': (14, 0),
                   'msnr0014z': (14, 1)}
        actions = {action['slot']: [
            (record['motion_id'], record['variant']) for record in
            action['records']] for action in common_tables(
                Path(ELF).read_bytes())['actions']}
        for pose, names in stage.FIGHTER_MOTIONS.items():
            self.assertEqual([numbers[name] for name in names], actions[pose])

    def test_quaternions(self):
        turn = stage.quaternion((0, 180, 0))
        for value, wanted in zip(turn, (0, 1, 0, 0)):
            self.assertAlmostEqual(value, wanted)
        self.assertAlmostEqual(sum(
            part * part for part in stage.quaternion((10, 20, 30))), 1)
        self.assertAlmostEqual(stage.quaternion((90, 0, 0))[0], math.sqrt(0.5))


def _compare(arguments):
    from wish_stage_oracle import POPULAR, SCENES, compare_stage
    elf, data, fighter, height, popular, seed = arguments
    return compare_stage(elf, data, fighter, height,
                         POPULAR[1:] if popular else SCENES, seed)


@unittest.skipUnless(ELF and ARCHIVE, 'SDBZ_EU_BETA_ELF or _DATA not set')
class c_original_code_tests(unittest.TestCase):
    def test_every_frame_matches(self):
        from arika.formats.dat import Archive
        archive = Archive(ARCHIVE + '/INFO.DAT', ARCHIVE + '/GAME.DAT')
        entry = next(entry for entry in archive.entries
                     if entry.name == 'stg/s11/shen.pas')
        with open(ARCHIVE + '/GAME.DAT', 'rb') as file:
            file.seek(entry.offset)
            data = file.read(entry.size)
        elf = Path(ELF).read_bytes()
        with ProcessPoolExecutor(3) as pool:
            frames = list(pool.map(_compare, [
                (elf, data, fighter, 6.55, False, 0)
                for fighter in (28, 4, 1)] + [
                (elf, data, 4, 6.55, True, seed) for seed in (0, 12345)]))
        self.assertEqual(frames, [2385, 2445, 2504, 1935, 1935])


if __name__ == '__main__':
    unittest.main()
