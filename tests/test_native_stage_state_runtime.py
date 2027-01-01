"""Deterministic tests for the evidence-bounded EU-beta kind-6 model."""

import copy
import importlib.util
import json
import os
from pathlib import Path
import struct
import unittest

from arika.stage.native_stage_damage import (
    CASCADE_DAMAGE, ELF_DAMAGE_POINTERS, ELF_DAMAGE_WORDS, HIT_POINTS,
    native_stage_hit_points, verify_native_stage_damage_elf,
)
from arika.stage.native_stage_state_runtime import c_native_stage_state_runtime
from arika.stage.native_stage_controls import (
    ELF_INITIAL_WORDS, native_initial_preview_hidden_nodes,
)
from arika.stage.native_stage_state_switch import (
    ELF_LIFECYCLE_WORDS, ELF_SWITCH_WORDS, ELF_VTABLE_WORDS,
)
from arika.formats.stages import parse_stg
from test_native_stage_controls import (
    controlled_stage_fixture, gltf_stage_nodes,
)
from folders import RESEARCH


EVIDENCE = {
    address for table in (
        ELF_INITIAL_WORDS, ELF_SWITCH_WORDS, ELF_LIFECYCLE_WORDS,
        ELF_VTABLE_WORDS, ELF_DAMAGE_WORDS, ELF_DAMAGE_POINTERS)
    for address in table}


def independent_controls_scene():
    scene = parse_stg(controlled_stage_fixture())
    source = scene['nodes']
    second = copy.deepcopy(source[2])
    first_target = copy.deepcopy(source[3])
    second_target = copy.deepcopy(source[4])
    second.update(index=5, name='SWITCH_2', offset=0x150, children=[6, 7])
    second['state_control'].update(
        primary_name='LIVE_2', primary_node=6,
        secondary_name='SWAPPED_2', secondary_node=7,
    )
    first_target.update(index=6, name='LIVE_2', offset=0x180, children=[])
    second_target.update(index=7, name='SWAPPED_2', offset=0x1B0, children=[])
    scene['nodes'][1]['children'].append(5)
    scene['nodes'].extend((second, first_target, second_target))
    return scene


def nested_stage():
    """Breakable A: intact half holds breakable B, wreck holds C and D."""
    tree = [
        ('EFFECT', 1, None, []),
        ('STAGE', 1, None, [
            ('CTRL_A', 6, ('A_LIVE', 'A_WRECK', 1), [
                ('A_LIVE', 1, None, [
                    ('A_HIT', 3, None, []),
                    ('CTRL_B', 6, ('B_LIVE', 'B_WRECK', 3), [
                        ('B_LIVE', 2, None, []), ('B_WRECK', 2, None, [])]),
                ]),
                ('A_WRECK', 1, None, [
                    ('W_HIT', 3, None, []),
                    ('CTRL_C', 6, ('C_LIVE', 'C_WRECK', 15), [
                        ('C_LIVE', 2, None, []), ('C_WRECK', 2, None, [])]),
                    ('CTRL_D', 6, ('D_LIVE', 'D_WRECK', 0), [
                        ('D_LIVE', 3, None, []), ('D_WRECK', 3, None, [])]),
                ]),
            ]),
        ]),
    ]
    names = []

    def collect(nodes):
        for name, _, _, children in nodes:
            names.append(name)
            collect(children)

    def encode(nodes):
        data = b''
        for i, (name, kind, control, children) in enumerate(nodes):
            links = bool(children) | (2 if i + 1 < len(nodes) else 0)
            data += struct.pack('<4BI', kind, 0, links, 0, names.index(name))
            if kind == 6:
                data += bytes(36) + struct.pack(
                    '<4i', names.index(control[0]), names.index(control[1]),
                    control[2], 0)
            else:
                data += struct.pack('<9f', 0, 0, 0, 0, 0, 0, 1, 1, 1)
            data += encode(children)
        return data

    collect(tree)
    # The two roots are separate records, not siblings.
    scene = parse_stg(
        b'\x00\x01\x00\x00STG ' + struct.pack('<2I', len(names), 0) +
        b''.join(name.encode().ljust(16, b'\x00') for name in names) +
        b''.join(encode([root]) for root in tree))
    return scene, {node['name']: node['index'] for node in scene['nodes']}


class NativeStageRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.scene = parse_stg(controlled_stage_fixture())
        self.document = gltf_stage_nodes(self.scene)

    def test_constructor_and_loader_masks_use_original_target_roles(self):
        runtime = c_native_stage_state_runtime(self.scene)
        state = runtime.snapshot()
        self.assertEqual(state['controllers'][2]['phase'], 0)
        self.assertEqual(state['controllers'][2]['hit_points'], 1)
        self.assertEqual(state['controllers'][2]['max_hit_points'], 1)
        self.assertEqual(state['target_flags'], {3: 0, 4: 0x300})
        self.assertFalse(state['original_runtime_executed'])
        self.assertEqual(runtime.preview(self.document)['hidden_gltf_nodes'], [4])

    def test_break_then_update_pass_switches_exactly_once(self):
        runtime = c_native_stage_state_runtime(self.scene)
        self.assertFalse(runtime.switch(2)['applied'])
        self.assertEqual(runtime.advance()['switched_controllers'], [])
        hit = runtime.apply_damage(2, 1)
        self.assertEqual(hit['outcome'], 'broken')
        self.assertEqual(runtime.snapshot()['controllers'][2]['phase'], 1)
        # Breaking alone changes nothing on screen.
        self.assertEqual(runtime.preview(self.document)['hidden_gltf_nodes'], [4])
        self.assertEqual(runtime.advance()['switched_controllers'], [2])
        self.assertEqual(runtime.snapshot()['controllers'][2]['phase'], 2)
        self.assertEqual(runtime.snapshot()['target_flags'], {3: 0x300, 4: 0})
        self.assertEqual(runtime.preview(self.document)['hidden_gltf_nodes'], [3])
        self.assertEqual(runtime.advance(5)['switched_controllers'], [])
        self.assertEqual(runtime.apply_damage(2, 100)['outcome'], 'ignored')
        self.assertEqual(runtime.snapshot()['controllers'][2]['phase'], 2)

    def test_restore_is_separate_from_gate_and_reset_is_editor_only(self):
        runtime = c_native_stage_state_runtime(self.scene)
        runtime.apply_damage(2, 1)
        runtime.switch(2)
        self.assertTrue(runtime.restore(2)['applied'])
        self.assertEqual(runtime.snapshot()['target_flags'], {3: 0, 4: 0x300})
        self.assertEqual(runtime.snapshot()['controllers'][2]['phase'], 2)
        state = runtime.reset_to_initial()
        self.assertEqual(state['controllers'][2]['phase'], 0)
        self.assertEqual(state['event_count'], 0)
        self.assertEqual(runtime.preview(self.document)['hidden_gltf_nodes'], [4])

    def test_damage_accumulates_and_passes_alone_never_break(self):
        self.scene['nodes'][2]['state_control']['parameter_index'] = 1
        runtime = c_native_stage_state_runtime(self.scene)
        before = runtime.snapshot()['controllers']
        self.assertFalse(runtime.advance(1000)['original_clock_emulated'])
        self.assertEqual(runtime.snapshot()['controllers'], before)
        self.assertEqual(runtime.apply_damage(2, 12)['outcome'], 'survived')
        self.assertEqual(runtime.snapshot()['controllers'][2]['hit_points'], 8)
        self.assertEqual(runtime.snapshot()['controllers'][2]['phase'], 0)
        # Exactly zero breaks (0x2403F0 is blez).
        self.assertEqual(runtime.apply_damage(2, 8)['outcome'], 'broken')
        with self.assertRaises(ValueError):
            runtime.advance(0)

    def test_zero_hit_points_are_unbreakable(self):
        self.scene['nodes'][2]['state_control']['parameter_index'] = 15
        runtime = c_native_stage_state_runtime(self.scene)
        result = runtime.apply_damage(2, CASCADE_DAMAGE)
        self.assertEqual(result['outcome'], 'ignored')
        self.assertIn('unbreakable', result['reason'])
        self.assertEqual(runtime.advance()['switched_controllers'], [])

    def test_index_outside_native_table_is_reported_not_guessed(self):
        self.scene['nodes'][2]['state_control']['parameter_index'] = 17
        runtime = c_native_stage_state_runtime(self.scene)
        self.assertEqual(runtime.apply_damage(2, 1)['outcome'], 'unknown')
        self.assertTrue(runtime.snapshot()['unresolved'])

    def test_break_cascades_through_intact_half_only(self):
        scene, node = nested_stage()
        runtime = c_native_stage_state_runtime(scene)
        hit = runtime.apply_damage(node['CTRL_A'], 20)
        self.assertEqual(hit['broken_controllers'],
                         [node['CTRL_A'], node['CTRL_B']])
        controllers = runtime.snapshot()['controllers']
        self.assertEqual(controllers[node['CTRL_B']]['hit_points'],
                         50 - CASCADE_DAMAGE)
        self.assertEqual(controllers[node['CTRL_D']]['hit_points'], 1)
        # A hides B's parent first, so B stays broken without switching.
        step = runtime.advance()
        self.assertEqual(step['switched_controllers'], [node['CTRL_A']])
        self.assertEqual(step['waiting_controllers'], [node['CTRL_B']])
        # D sits in the revealed wreck and can now be broken in turn.
        runtime.apply_damage(node['CTRL_D'], 1)
        self.assertEqual(runtime.advance()['switched_controllers'],
                         [node['CTRL_D']])

    def test_hidden_parent_hides_nested_visible_primary(self):
        scene, node = nested_stage()
        document = gltf_stage_nodes(scene)
        runtime = c_native_stage_state_runtime(scene)
        hidden = set(runtime.preview(document)['hidden_gltf_nodes'])
        self.assertLessEqual({node['A_WRECK'], node['C_LIVE']}, hidden)
        self.assertNotIn(node['B_LIVE'], hidden)
        self.assertEqual(hidden, set(native_initial_preview_hidden_nodes(
            scene, document)['hidden_gltf_nodes']))
        runtime.apply_damage(node['CTRL_A'], 20)
        runtime.advance()
        hidden = set(runtime.preview(document)['hidden_gltf_nodes'])
        self.assertLessEqual({node['A_LIVE'], node['B_LIVE']}, hidden)
        self.assertNotIn(node['C_LIVE'], hidden)
        self.assertIn(node['C_WRECK'], hidden)

    def test_collision_follows_the_visible_half(self):
        scene, node = nested_stage()
        runtime = c_native_stage_state_runtime(scene)
        self.assertEqual(runtime.snapshot()['hit_disabled_nodes'], sorted(
            [node['W_HIT'], node['D_LIVE'], node['D_WRECK']]))
        runtime.apply_damage(node['CTRL_A'], 20)
        runtime.advance()
        self.assertEqual(runtime.snapshot()['hit_disabled_nodes'], sorted(
            [node['A_HIT'], node['D_WRECK']]))

    def test_stage_reset_reseats_outermost_controls_only(self):
        scene, node = nested_stage()
        runtime = c_native_stage_state_runtime(scene)
        initial = runtime.snapshot()
        runtime.apply_damage(node['CTRL_A'], 20)
        runtime.advance()
        runtime.apply_damage(node['CTRL_D'], 1)
        runtime.advance()
        self.assertTrue(runtime.stage_reset()['applied'])
        state = runtime.snapshot()
        self.assertEqual(state['controllers'], initial['controllers'])
        self.assertEqual(state['target_flags'][node['A_LIVE']], 0)
        self.assertEqual(state['target_flags'][node['A_WRECK']], 0x300)
        # D is inside the hidden wreck: 0x240910 does not reach its targets...
        self.assertEqual(state['target_flags'][node['D_LIVE']], 0x300)
        # ...but revealing the wreck again re-seats it.
        runtime.apply_damage(node['CTRL_A'], 20)
        runtime.advance()
        self.assertEqual(
            runtime.snapshot()['target_flags'][node['D_LIVE']], 0)
        self.assertEqual(runtime.reset_to_initial(), initial)

    def test_independent_controller_phases_and_flags(self):
        scene = independent_controls_scene()
        document = gltf_stage_nodes(scene)
        runtime = c_native_stage_state_runtime(scene)
        self.assertEqual(set(runtime.snapshot()['controllers']), {2, 5})
        self.assertEqual(runtime.preview(document)['hidden_gltf_nodes'], [4, 7])
        runtime.apply_damage(5, 1)
        runtime.switch(5)
        state = runtime.snapshot()
        self.assertEqual(state['controllers'][2]['phase'], 0)
        self.assertEqual(state['controllers'][5]['phase'], 2)
        self.assertEqual(state['target_flags'], {
            3: 0, 4: 0x300, 6: 0x300, 7: 0})
        self.assertEqual(runtime.preview(document)['hidden_gltf_nodes'], [4, 6])

    def test_unresolved_targets_do_not_crash_or_hide_other_geometry(self):
        scene = copy.deepcopy(self.scene)
        scene['nodes'][2]['state_control'].update(
            secondary_node=None, secondary_name='NOT_FOUND')
        runtime = c_native_stage_state_runtime(scene)
        self.assertEqual(runtime.snapshot()['target_flags'], {3: 0})
        runtime.apply_damage(2, 1)
        runtime.switch(2)
        self.assertEqual(runtime.snapshot()['target_flags'], {3: 0x300})
        self.assertEqual(runtime.preview(self.document)['hidden_gltf_nodes'], [3])
        self.assertTrue(runtime.snapshot()['unresolved'])

    def test_shared_target_conflicts_never_hide_ambiguous_geometry(self):
        scene = copy.deepcopy(self.scene)
        scene['nodes'][2]['state_control']['secondary_node'] = 3
        runtime = c_native_stage_state_runtime(scene)
        self.assertEqual(runtime.preview(self.document)['hidden_gltf_nodes'], [])
        runtime.apply_damage(2, 1)
        runtime.switch(2)
        self.assertEqual(runtime.preview(self.document)['hidden_gltf_nodes'], [])

    def test_flag_preservation_and_document_immutability(self):
        source_before = copy.deepcopy(self.scene)
        doc_before = copy.deepcopy(self.document)
        runtime = c_native_stage_state_runtime(
            self.scene, initial_target_flags={
                3: 0xA0000123, 4: 0x4000020A,
            })
        self.assertEqual(runtime.snapshot()['target_flags'][3], 0xA0000023)
        self.assertEqual(runtime.snapshot()['target_flags'][4], 0x4000030A)
        runtime.apply_damage(2, 1)
        runtime.switch(2)
        self.assertEqual(runtime.snapshot()['target_flags'][3], 0xA0000323)
        self.assertEqual(runtime.snapshot()['target_flags'][4], 0x4000000A)
        runtime.preview(self.document)
        self.assertEqual(self.scene, source_before)
        self.assertEqual(self.document, doc_before)

    def test_source_offset_mapping_rejects_duplicates_and_collision_clones(self):
        runtime = c_native_stage_state_runtime(self.scene)
        changed = copy.deepcopy(self.document)
        changed['nodes'].append(copy.deepcopy(changed['nodes'][4]))
        result = runtime.preview(changed)
        self.assertEqual(result['hidden_gltf_nodes'], [])
        self.assertEqual(len(result['skipped_mappings']), 1)
        changed['nodes'][5]['name'] = 'collision:SWAPPED'
        result = runtime.preview(changed)
        self.assertEqual(result['hidden_gltf_nodes'], [4])

    def test_reject_malformed_input_and_controller_keys(self):
        with self.assertRaises(ValueError):
            c_native_stage_state_runtime(self.scene, initial_target_flags={999: 0})
        runtime = c_native_stage_state_runtime(self.scene)
        for func in (runtime.switch, runtime.restore):
            with self.assertRaises(ValueError):
                func(999)
        for amount in (-1, 1.5, True, 0x80000000):
            with self.assertRaises(ValueError):
                runtime.apply_damage(2, amount)

    def test_machine_readable_graph_has_provenance_and_unknowns(self):
        graph = json.loads((RESEARCH / 'native_stage_kind6_transitions.json').read_text())
        self.assertEqual(graph['target']['region'], 'EU beta')
        self.assertFalse(graph['provenance']['live_ee_trace'])
        by_id = {node['id']: node for node in graph['transitions']}
        self.assertEqual(by_id['phase_gated_switch']['predicate'],
                         'controller+0x54 == 1')
        self.assertEqual(by_id['break']['predicate'],
                         'controller+0x60 > 0 and controller+0x60 - damage <= 0')
        self.assertTrue(graph['unresolved'])
        for transition in graph['transitions']:
            for address in transition['evidence']:
                self.assertIn(int(address, 16), EVIDENCE, transition['id'])

    def test_hit_point_table_and_elf_guard(self):
        self.assertEqual(len(HIT_POINTS), 17)
        self.assertEqual(native_stage_hit_points(16), 1)
        self.assertIsNone(native_stage_hit_points(17))
        self.assertIsNone(native_stage_hit_points(-1))
        self.assertEqual(CASCADE_DAMAGE, 165000)
        self.assertEqual(ELF_DAMAGE_WORDS[0x2403EC], 0x00451023)
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            verify_native_stage_damage_elf(b'incorrect ELF')

    def test_optional_exact_eu_beta_damage_oracle(self):
        path = os.environ.get('SDBZ_EU_BETA_ELF')
        if not path:
            self.skipTest('exact original EU-beta ELF not distributed in CI')
        result = verify_native_stage_damage_elf(Path(path).read_bytes())
        self.assertEqual(result['verified_damage_words'], len(ELF_DAMAGE_WORDS))
        self.assertEqual(result['verified_hit_point_entries'], 17)
        self.assertFalse(result['original_runtime_executed'])

    def test_optional_original_code_matches_model(self):
        path = os.environ.get('SDBZ_EU_BETA_ELF')
        if not path:
            self.skipTest('exact original EU-beta ELF not distributed in CI')
        from stage_damage_oracle import compare_stage
        elf = Path(path).read_bytes()
        for seed in range(4):
            result = compare_stage(elf, nested_stage()[0], 150, seed)
            self.assertEqual(result['controls'], 4)
            self.assertEqual(set(result['states_compared']), {
                'load', 'damage', 'update_pass', 'stage_reset', 'restore'})


    @unittest.skipUnless(
        all(importlib.util.find_spec(name) for name in
            ('PySide6', 'wgpu', 'rendercanvas')),
        'Qt/WebGPU scene-editor dependencies required')
    def test_editor_runtime_overlay_is_opt_in_and_nonpersistent(self):
        from types import SimpleNamespace
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        from PySide6 import QtWidgets as W
        from arika.editor.editor import c_scene_editor

        app = W.QApplication.instance() or W.QApplication([])
        editor = c_scene_editor()
        document = copy.deepcopy(self.document)
        project = SimpleNamespace(
            m_stage=SimpleNamespace(m_scene=self.scene),
            m_document=document,
            m_background_preset=None,
            background_rgba=lambda: None,
        )
        before = copy.deepcopy(document)
        try:
            editor.m_project = project
            for view in (editor.m_view, editor.m_object_view):
                view.set_project(project)
            editor.m_native_runtime_action.setChecked(True)
            self.assertEqual(editor.m_view.effective_hidden_nodes(), {4})
            result = editor.native_stage_runtime_event('advance')
            self.assertEqual(result['switched_controllers'], [])
            self.assertEqual(editor.m_view.effective_hidden_nodes(), {4})
            result = editor.native_stage_runtime_event('damage', amount=0)
            self.assertEqual(result['outcome'], 'survived')
            editor.native_stage_runtime_event('break')
            self.assertEqual(editor.m_view.effective_hidden_nodes(), {4})
            self.assertIn('1 broken and waiting',
                          editor.statusBar().currentMessage())
            editor.native_stage_runtime_event('advance')
            self.assertEqual(editor.m_view.effective_hidden_nodes(), {3})
            self.assertEqual(editor.m_object_view.effective_hidden_nodes(), {3})
            self.assertIn('1 switched', editor.statusBar().currentMessage())
            editor.native_stage_runtime_event('stage_reset')
            self.assertEqual(editor.m_view.effective_hidden_nodes(), {4})
            editor.m_native_runtime_action.setChecked(False)
            self.assertEqual(editor.m_view.effective_hidden_nodes(), {4})
            editor.m_native_stage_state_action.setChecked(False)
            self.assertEqual(editor.m_view.effective_hidden_nodes(), set())
            self.assertEqual(document, before)
        finally:
            editor.m_project = None
            editor.close()
            app.processEvents()


if __name__ == '__main__':
    unittest.main()
