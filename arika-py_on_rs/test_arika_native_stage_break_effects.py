"""Break-effect catalogue, debris and shake motion, and the editor preview."""

import copy
import importlib.util
import os
from pathlib import Path
import unittest

from arika_native_stage_break_effects import (
    DEBRIS_CLASSES, FAMILIES, HANDLER_CLASSES, STAGE_HANDLERS, UNUSED_CLASSES,
    native_break_class, native_break_handler, stage_number,
    verify_native_stage_break_effects_elf,
)
from arika_native_stage_break_runtime import (
    LIFE, c_native_random, c_native_stage_debris, c_native_stage_shake,
)

STILL = {'translation': [0, 0, 0], 'rotation': [0, 0, 0, 1], 'scale': [1, 1, 1]}


def poses(class_name, height=20.0):
    names = dict.fromkeys(DEBRIS_CLASSES[class_name][0])
    return {name: {'translation': [5.0 * index, height, 0.0],
                   'rotation': [0, 0, 0, 1]} for index, name in enumerate(names)}


def debris(class_name, seed=1, **options):
    return c_native_stage_debris(
        class_name, poses(class_name), options.pop('placement', STILL),
        options.pop('hit', [0.0, 10.0, 100.0]), c_native_random(seed), **options)


class BreakCatalogueTests(unittest.TestCase):
    def test_index_zero_and_past_the_table_mean_no_effect(self):
        self.assertIsNone(native_break_handler('06', 0))
        self.assertIsNone(native_break_handler('05', 19))
        self.assertIsNone(native_break_handler('00', 1))
        self.assertEqual(native_break_handler('06', 18)['class'], 'CStg06Out0Func')
        for bad in (-1, True, 1.0, None):
            with self.assertRaises(ValueError):
                native_break_handler('06', bad)
        with self.assertRaises(ValueError):
            native_break_handler('13', 1)

    def test_catalogue_is_complete_and_consistent(self):
        used = {name for _, names in STAGE_HANDLERS.values() for name in names}
        self.assertEqual(used, set(HANDLER_CLASSES))
        self.assertEqual(
            {row[1] for row in HANDLER_CLASSES.values()}, set(FAMILIES))
        self.assertEqual(
            {name for name, row in HANDLER_CLASSES.items()
             if row[2] is None and not row[1].startswith('no_debris')},
            set(UNUSED_CLASSES))
        for name in HANDLER_CLASSES:
            info = native_break_class(name)
            self.assertEqual(info['motion_recovered'],
                             info['family'] in ('wall', 'inner_wall'))
        for names, count, crumbling in DEBRIS_CLASSES.values():
            self.assertEqual(len(names), 8)
            self.assertLessEqual(max(count, crumbling), 8)

    def test_stage_number_comes_from_the_file_name(self):
        self.assertEqual(stage_number('stg/s06/s06a.stg'), '06')
        self.assertEqual(stage_number('C:\\game\\S11A.stg'), '11')
        for name in ('stage.stg', 's99a.stg', '', None):
            self.assertIsNone(stage_number(name))


class BreakMotionTests(unittest.TestCase):
    def test_same_seed_gives_the_same_debris(self):
        first, second, other = (
            debris('CStg06BlockFunc', seed) for seed in (7, 7, 8))
        for _ in range(60):
            for effect in (first, second, other):
                effect.update()
        self.assertEqual(first.m_pieces, second.m_pieces)
        self.assertNotEqual(first.m_pieces, other.m_pieces)

    def test_effect_fades_and_ends_after_two_seconds(self):
        effect = debris('CStg06Out0Func')
        alphas = []
        while effect.update():
            alphas.append(effect.m_alpha)
        self.assertEqual(len(alphas), LIFE - 1)
        self.assertEqual(alphas[98], 1.0)
        self.assertLess(alphas[100], 1.0)
        self.assertEqual(alphas[-1], 1 / 20)
        self.assertFalse(effect.update())

    def test_pieces_land_and_rest_on_the_ground(self):
        effect = debris('CStg06Out0Func')
        while effect.update():
            for piece in effect.m_pieces:
                self.assertGreaterEqual(piece['translation'][1], 0.0)
        self.assertTrue(any(
            piece['translation'][1] == 0 and piece['velocity'] == [0, 0, 0]
            for piece in effect.m_pieces))

    def test_delayed_pieces_wait_their_turn(self):
        effect = debris('CStg06Out0Func')
        delays = [piece['delay'] for piece in effect.m_pieces]
        self.assertEqual(delays, sorted(delays))
        self.assertGreaterEqual(delays[0], 5)
        before = list(effect.m_pieces[-1]['translation'])
        effect.update()
        self.assertEqual(effect.m_pieces[-1]['translation'], before)

    def test_repeated_names_become_copies_that_move_alone(self):
        pieces = debris('CStg06Inner5Func').m_pieces
        self.assertEqual([piece['copy'] for piece in pieces], [False] * 4 + [True] * 4)
        self.assertEqual({piece['name'] for piece in pieces[4:]}, {'_1skabef18'})
        self.assertNotEqual(pieces[4]['translation'], pieces[5]['translation'])

    def test_flying_pieces_head_for_the_hit_position(self):
        pieces = debris('CStg06BlockFunc', hit=[10.0, 0.0, 1000.0]).m_pieces
        self.assertTrue(all(piece['velocity'][2] > 0 for piece in pieces))
        # Turning the group turns its local velocity the other way.
        turned = dict(STILL, rotation=[0, 1, 0, 0])
        pieces = debris(
            'CStg06BlockFunc', hit=[10.0, 0.0, 1000.0], placement=turned).m_pieces
        self.assertTrue(all(piece['velocity'][2] < 0 for piece in pieces))

    def test_unrecovered_motion_is_refused(self):
        with self.assertRaisesRegex(ValueError, 'not recovered'):
            c_native_stage_debris('CStgTree01Func', {}, STILL, [0, 0, 0])

    def test_shake_fades_and_returns_to_the_start(self):
        shake = c_native_stage_shake(4.0)
        heights = []
        while shake.update():
            heights.append(shake.m_height)
        self.assertEqual(len(heights), 11)
        self.assertEqual(shake.m_height, 4.0)
        self.assertTrue(any(abs(height - 4) > 0.1 for height in heights))


def preview_stage():
    """A stage 06 scene with a wall, a shaking tree and one debris group."""
    nodes = []

    def add(name, kind, children=(), translation=None, control=None):
        node = {'index': len(nodes), 'offset': 0x100 + len(nodes), 'name': name,
                'kind': kind, 'children': list(children)}
        if translation is not None:
            node.update(translation=translation)
        if control is not None:
            node['state_control'] = control
        nodes.append(node)
        return node['index']

    names = list(dict.fromkeys(DEBRIS_CLASSES['CStg06Inner5Func'][0]))
    pieces = [add(name, 2, translation=[index, 5.0, 0.0])
              for index, name in enumerate(names)]
    effect_root = add('EFFECT', 1, [add('efk05', 1, pieces, [0, 0, 0])], [0, 0, 0])
    intact = add('intact', 2, translation=[100.0, 0.0, 50.0])
    broken = add('broken', 2, translation=[100.0, 0.0, 50.0])
    # The original looks through a LOD node for the first transform.
    wall = add('wall', 6, [add('lod', 5, [intact]), broken], control={
        'handler_index': 16, 'parameter_index': 1,
        'primary_name': 'intact', 'primary_node': intact,
        'secondary_name': 'broken', 'secondary_node': broken})
    leaf = add('leaf', 2, translation=[0, 1, 0])
    trunk = add('trunk', 2, [leaf], [7.0, 0.0, 0.0])
    tree = add('tree', 6, [trunk], control={
        'handler_index': 3, 'parameter_index': 1,
        'primary_name': 'trunk', 'primary_node': trunk,
        'secondary_name': None, 'secondary_node': None})
    stage_root = add('STAGE', 1, [wall, tree], [0, 0, 0])
    document = {'nodes': []}
    for node in nodes:
        out = {'name': node['name'], 'extras': {
            'stg_offset': node['offset'], 'kind': node['kind']}}
        if 'translation' in node:
            out['translation'] = node['translation']
        if node['kind'] == 2:
            out['mesh'] = node['index']
        if node['children']:
            out['children'] = node['children']
        document['nodes'].append(out)
    scene = {'format': 'ARIKA_STG', 'nodes': nodes, 'effect_root': effect_root,
             'stage_root': stage_root}
    return scene, document, {'wall': wall, 'tree': tree, 'trunk': trunk,
                             'leaf': leaf, 'intact': intact, 'pieces': pieces}


@unittest.skipUnless(importlib.util.find_spec('numpy'), 'numpy required')
class BreakPreviewTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        from arika_stage_break_preview import c_stage_break_preview
        self.np = np
        self.scene, self.document, self.node = preview_stage()
        self.preview = c_stage_break_preview(self.scene, self.document, '06')
        self.worlds = {}

        def walk(index, parent):
            matrix = np.eye(4)
            matrix[:3, 3] = self.document['nodes'][index].get('translation', [0] * 3)
            self.worlds[index] = parent @ matrix
            for child in self.document['nodes'][index].get('children', ()):
                walk(child, self.worlds[index])
        for root in (self.scene['effect_root'], self.scene['stage_root']):
            walk(root, np.eye(4))

    def test_debris_starts_on_the_object_and_leaves_the_document_alone(self):
        before = copy.deepcopy((self.scene, self.document))
        report = self.preview.start_break(self.node['wall'], self.worlds, seed=3)
        self.assertTrue(report['playing'], report)
        # On the viewer's side, which defaults to +Z.
        self.assertGreater(report['hit'][2], 50)
        draws = list(self.preview.draws())
        self.assertEqual(len({draw['key'] for draw in draws}), 8)
        self.assertEqual({draw['mesh'] for draw in draws}, set(self.node['pieces']))
        for draw in draws:
            offset = draw['matrix'][:3, 3] - [100, 5, 50]
            self.assertLess(self.np.abs(offset).max(), 6)
        self.preview.update(110)
        self.assertLess(next(self.preview.draws())['alpha'], 1)
        self.assertFalse(self.preview.update(20))
        self.assertEqual(list(self.preview.draws()), [])
        self.assertEqual((self.scene, self.document), before)

    def test_missing_debris_is_reported_not_guessed(self):
        self.document['nodes'][self.node['pieces'][0]]['name'] = 'renamed'
        report = self.preview.start_break(self.node['wall'], self.worlds)
        self.assertFalse(report['playing'])
        self.assertIn('not in this stage', report['reason'])
        self.scene['nodes'][self.scene['effect_root']]['children'] = []
        report = self.preview.start_break(self.node['wall'], self.worlds)
        self.assertIn('efk05', report['reason'])

    def test_unrecovered_and_absent_effects_say_so(self):
        from arika_stage_break_preview import describe_break
        report = self.preview.start_break(self.node['tree'], self.worlds)
        self.assertIn('CStg06T01TreeFunc: debris motion not recovered',
                      describe_break(report))
        control = self.scene['nodes'][self.node['tree']]['state_control']
        control['handler_index'] = 0
        report = self.preview.start_break(self.node['tree'], self.worlds)
        self.assertEqual(describe_break(report), 'No break effect.')
        self.assertFalse(self.preview.running)

    def test_hit_shakes_the_tree_and_its_children_only(self):
        self.assertFalse(self.preview.start_hit(self.node['wall'], self.worlds))
        self.assertTrue(self.preview.start_hit(self.node['tree'], self.worlds))
        self.preview.update()
        shifts = self.preview.shifts()
        self.assertEqual(set(shifts), {self.node['trunk'], self.node['leaf']})
        self.assertNotEqual(shifts[self.node['trunk']][1], 0)
        self.assertFalse(self.preview.update(12))
        self.assertEqual(self.preview.shifts(), {})

    @unittest.skipUnless(
        all(importlib.util.find_spec(name) for name in
            ('PySide6', 'rendercanvas', 'wgpu')),
        'Qt/WebGPU scene-editor dependencies required')
    def test_editor_plays_debris_then_swaps_the_halves(self):
        from types import SimpleNamespace
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        from PySide6 import QtWidgets as W
        from arika_scene_editor import c_scene_editor

        app = W.QApplication.instance() or W.QApplication([])
        editor = c_scene_editor()
        project = SimpleNamespace(
            m_stage=SimpleNamespace(m_scene=self.scene, m_path=Path('s06a.stg')),
            m_document=self.document, m_background_preset=None,
            background_rgba=lambda: None)
        before = copy.deepcopy(self.document)
        try:
            editor.m_project = project
            for view in (editor.m_view, editor.m_object_view):
                view.set_project(project)
            chosen = self.node['wall']
            editor._native_stage_runtime_controller = lambda runtime: chosen
            editor.native_stage_runtime_event('break')
            self.assertIn('CStg06Inner5Func: debris playing',
                          editor.statusBar().currentMessage())
            preview = editor.m_view.m_break_preview
            self.assertIs(preview, editor.m_object_view.m_break_preview)
            self.assertNotIn(self.node['intact'],
                             editor.m_view.effective_hidden_nodes())
            editor.m_break_clock = SimpleNamespace(
                start=lambda: None, elapsed=lambda: 50)
            editor.break_effect_tick()
            self.assertIn(self.node['intact'],
                          editor.m_view.effective_hidden_nodes())
            self.assertEqual(preview.m_debris[0][1].m_life, LIFE - 3)
            editor.native_stage_runtime_event('stage_reset')
            self.assertIsNone(editor.m_view.m_break_preview)
            self.assertFalse(editor.m_break_timer.isActive())
            chosen = self.node['tree']
            editor.native_stage_runtime_event('damage', amount=1)
            self.assertTrue(editor.m_view.m_break_preview.shifts())
            editor.m_native_runtime_action.setChecked(False)
            self.assertFalse(editor.m_break_timer.isActive())
            self.assertEqual(self.document, before)
        finally:
            editor.m_project = None
            editor.close()
            app.processEvents()


class BreakOriginalCodeTests(unittest.TestCase):
    def test_elf_guard(self):
        with self.assertRaises(ValueError):
            verify_native_stage_break_effects_elf(b'not the game')

    @unittest.skipUnless(os.environ.get('SDBZ_EU_BETA_ELF'),
                         'set SDBZ_EU_BETA_ELF to test exact original')
    def test_optional_catalogue_matches_the_elf(self):
        elf = Path(os.environ['SDBZ_EU_BETA_ELF']).read_bytes()
        result = verify_native_stage_break_effects_elf(elf)
        self.assertEqual(result['verified_handler_classes'], len(HANDLER_CLASSES))
        self.assertEqual(result['verified_debris_classes'], len(DEBRIS_CLASSES))

    @unittest.skipUnless(os.environ.get('SDBZ_EU_BETA_ELF'),
                         'set SDBZ_EU_BETA_ELF to test exact original')
    def test_optional_original_code_matches_model(self):
        from stage_break_oracle import compare_debris, compare_shake
        elf = Path(os.environ['SDBZ_EU_BETA_ELF']).read_bytes()
        for frame_seconds in (1 / 60, 1 / 50):
            compare_shake(elf, frame_seconds)
        for class_name in DEBRIS_CLASSES:
            with self.subTest(class_name):
                result = compare_debris(elf, class_name)
                self.assertGreaterEqual(result['updates'], 60)


if __name__ == '__main__':
    unittest.main()
