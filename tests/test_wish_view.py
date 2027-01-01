"""The picture of the 3D wish scene: its camera, its lights, and real files."""
import importlib.util
import os
import unittest

import numpy as np

from arika.stage import stage_flows as flows
from arika.screens.wish_stage import c_wish_stage
from arika.screens import wish_view as view

ARCHIVE = os.environ.get('SDBZ_EU_BETA_DATA')       # folder of INFO.DAT
HAS_WGPU = importlib.util.find_spec('wgpu') is not None


class c_picture_tests(unittest.TestCase):
    def _see(self, point, **camera):
        camera = dict(dict(eye=(0, 0, 10), target=(0, 0, 0), roll=0, view=90),
                      **camera)
        x, y, z, w = view.camera_matrix(**camera) @ (*point, 1.0)
        return x / w, y / w, z / w

    def test_the_camera_looks_at_its_target(self):
        for target in ((0, 0, 0), (3, -2, 1)):
            x, y, depth = self._see(target, target=target)
            self.assertAlmostEqual(x, 0)
            self.assertAlmostEqual(y, 0)
            self.assertTrue(0 < depth < 1)

    def test_the_angle_is_from_top_to_bottom(self):
        self.assertAlmostEqual(self._see((0, 10, 0))[1], 1)
        self.assertAlmostEqual(self._see((10 * 4 / 3, 0, 0))[0], 1)

    def test_roll_turns_the_picture(self):
        x, y, _depth = self._see((0, 5, 0), roll=90)
        self.assertAlmostEqual(y, 0)
        self.assertAlmostEqual(abs(x), 0.375)

    def test_the_glow_flares_up_and_then_breathes(self):
        self.assertEqual(view.flare(0), (4.0, 64 / 255))
        self.assertAlmostEqual(view.flare(40)[0], 20.0)
        self.assertEqual(view.flare(41)[1], 1.0)
        later = [view.flare(age) for age in range(90, 400, 5)]
        self.assertTrue(all(3.9 < size <= 7.0 for size, _light in later))
        self.assertEqual({light for _size, light in later}, {0.5})

    def test_the_sky_turns_and_the_water_flows(self):
        self.assertEqual(view.drift('_3flrall', 99), (None, (0, 0)))
        turn, shift = view.drift(view.SKY, 60)
        self.assertAlmostEqual(turn[0][2], 2.4e-3, 6)
        self.assertEqual(shift, (0, 0))
        self.assertAlmostEqual(view.drift(flows.RIVER, 384)[1][1], -0.25)
        steps = [view.drift(flows.SEA, 10 * step)[1] for step in range(15)]
        self.assertEqual(steps[:3], [(0, 0), (0.5, 0), (0, 0.25)])
        self.assertEqual(steps[7:9], [(0.5, 0.75), (0, 0.75)])
        self.assertEqual((steps[13], steps[14]), ((0.5, 0), (0, 0)))

    def test_faces_and_hands_are_chosen_later(self):
        self.assertEqual(view.shown_parts({
            'MeshBody', 'MeshHair', 'MeshHairS', 'MeshBelt', 'MeshLHandA',
            'HeadTexAB', 'ShapeHeadAB', 'ShapeHeadBD'}),
            {'MeshBody', 'MeshHair', 'MeshBelt'})
        parts = {'MeshBody', 'MeshWeaponA', 'MeshWeaponB', 'MeshSwordA',
                 'MeshSwordB', 'MeshTailA', 'MeshTailB', 'MeshFlesh'}
        rest = {'MeshBody', 'MeshSwordA', 'MeshTailA'}
        self.assertEqual(view.shown_parts(parts), rest)
        self.assertEqual(view.shown_parts(parts, 27), rest | {'MeshWeaponB'})

    def test_missing_files_are_named(self):
        with self.assertRaisesRegex(ValueError, 's11a.stg'):
            view.c_wish_view({})


class c_side_tests(unittest.TestCase):
    @unittest.skipUnless(ARCHIVE, 'SDBZ_EU_BETA_DATA missing')
    def test_the_names_tell_what_is_seen_from_behind(self):
        """Programs 6 and 8 of the fourth family leave no side out."""
        import re
        import struct
        from arika.formats.dat import Archive, container
        from arika.formats.models import directory, string_list
        seen = {True: 0, False: 0}
        with open(ARCHIVE + '/GAME.DAT', 'rb') as file:
            for entry in Archive(ARCHIVE + '/INFO.DAT',
                                 ARCHIVE + '/GAME.DAT').entries:
                if not re.match(r'stg/s\d\d/s\d\d[ab]\.mdl$', entry.name):
                    continue
                file.seek(entry.offset)
                data = file.read(entry.size)
                chunks = {one['magic']: data[
                    one['offset']:one['offset'] + one['size']]
                    for one in container(data)['chunks']}
                meshes = directory(chunks['DMOD'], b'DMOD')
                for mesh, name in zip(meshes, string_list(
                        chunks['XMON'], len(meshes))):
                    family, program = struct.unpack_from('<2I', mesh, 32)
                    both = family == 4 and program in (6, 8)
                    self.assertEqual(
                        view.BOTH_SIDES.match(name) is not None, both, name)
                    seen[both] += 1
        self.assertGreater(min(seen.values()), 400)

    def test_only_what_hides_its_back_shows_it(self):
        renderer = view.c_renderer.__new__(view.c_renderer)
        renderer.m_draws = []
        for both in (False, True):
            for how in ('front', 'clear front', 'light'):
                renderer.draw(dict(both=both), None, how=how)
        self.assertEqual([one[3] for one in renderer.m_draws], [
            'front', 'clear front', 'light', 'solid', 'clear', 'light'])


@unittest.skipUnless(ARCHIVE and HAS_WGPU, 'SDBZ_EU_BETA_DATA or wgpu missing')
class c_real_file_tests(unittest.TestCase):
    def test_day_night_and_the_dragon(self):
        from arika.formats.dat import Archive
        files = {}
        archive = Archive(ARCHIVE + '/INFO.DAT', ARCHIVE + '/GAME.DAT')
        with open(ARCHIVE + '/GAME.DAT', 'rb') as data:
            for entry in archive.entries:
                if entry.name in view.FILES or entry.name.startswith(
                        ('ply/p28/p28a.', 'ply/p28/p28b.')):
                    data.seek(entry.offset)
                    files[entry.name] = data.read(entry.size)
        scene = view.c_wish_view(files)
        self.assertTrue(scene.set_fighter(28))
        self.assertFalse(scene.set_fighter(5))
        stage = c_wish_stage(scene.m_paths, 28)
        stage.m_camera = 1
        stage._look(0)
        costumes = []
        for color in (0, 1, 0, 1):
            self.assertTrue(scene.set_fighter(28, color))
            costumes.append(scene.picture(stage))
        self.assertEqual(costumes[:2], costumes[2:])
        self.assertNotEqual(costumes[0], costumes[1])
        scene.set_fighter(28)
        stage.play('summon')
        pictures = {}
        for frame in range(1450):
            stage.step()
            if frame in (150, 640, 1440):
                pictures[frame] = np.frombuffer(
                    scene.picture(stage), 'u1').reshape(
                        view.HEIGHT, view.WIDTH, 4)[..., :3].astype(int)
        day, night, dragon = pictures.values()
        self.assertGreater(day.mean(), 2.5 * night.mean())
        red, green, blue = np.moveaxis(dragon, -1, 0)
        self.assertGreater(((green > red + 20) & (green > blue + 40)).mean(),
                           0.2)
        # Krillin's spot, and Oolong in his pose there.
        self.assertAlmostEqual(scene.ground(-170, 12), 22.65, 1)
        self.assertIsNone(scene.ground(1e6, 0))
        stage = c_wish_stage(scene.m_paths, 28, ground=scene.ground)
        stage.play('popular')
        for _ in range(200):
            stage.step()
        with_him = scene.picture(stage)
        stage.m_oolong.m_shown = False
        changed = np.frombuffer(with_him, 'u1') != np.frombuffer(
            scene.picture(stage), 'u1')
        self.assertGreater(changed.mean(), 0.1)


if __name__ == '__main__':
    unittest.main()
