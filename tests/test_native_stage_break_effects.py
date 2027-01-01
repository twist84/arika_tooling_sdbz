"""Break-effect catalogue, debris and shake motion, and the editor preview."""

import base64
import copy
import importlib.util
import os
from pathlib import Path
import struct
import unittest

from arika.stage.native_stage_break_effects import (
    DEBRIS_CLASSES, FAMILIES, HANDLER_CLASSES, STAGE_HANDLERS, UNUSED_CLASSES,
    native_break_class, native_break_handler, stage_number,
    verify_native_stage_break_effects_elf,
)
from arika.stage.native_stage_break_runtime import (
    LIFE, c_native_random, c_native_stage_shake,
)
from arika.stage.native_stage_debris_motion import (
    LEAVES, SOLID, create_native_stage_debris, debris_piece_names,
    group_is_level, group_shrink)
from arika.stage.native_stage_debris_objects import MODELS
from arika.stage.native_stage_debris_tables import (
    GUSTS, NUMBERS, OBJECT_NUMBERS, PIECES, number_family)

# Families, besides the bushes, that start no particle effect.
QUIET = ('coconut', 'lizard', 'mouse')
STILL = {'translation': [0, 0, 0], 'rotation': [0, 0, 0, 1], 'scale': [1, 1, 1]}


def poses(class_name, height=20.0):
    names = dict.fromkeys(debris_piece_names(
        native_break_class(class_name), ['first', 'second', 'third']))
    return {name: {'translation': [5.0 * index + 1, height, 0.0], 'radius': 2.0,
                   'rotation': [0, 0, 0, 1]} for index, name in enumerate(names)}


def debris(class_name, seed=1, **options):
    return create_native_stage_debris(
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
            # The two others make no debris at all.
            self.assertEqual(info['motion_recovered'],
                             not info['family'].startswith('no_debris'))
        self.assertEqual({'wall', 'inner_wall', 'no_debris', 'no_debris_karin',
                          *SOLID, *LEAVES, *MODELS}, set(FAMILIES))
        for names, count, crumbling in DEBRIS_CLASSES.values():
            self.assertEqual(len(names), 8)
            self.assertLessEqual(max(count, crumbling), 8)
        for name in PIECES:
            info = native_break_class(name)
            if not info['pieces']:
                self.assertTrue(info['ordered_pieces'] or
                                info['family'] == 'rocket', name)
                continue
            if info['family'] in MODELS:
                numbers = OBJECT_NUMBERS.get(info['family'], {})
                rows = [row for kind in ('speed', 'spin')
                        for _, row in numbers.get(kind, ())]
            else:
                numbers = NUMBERS[number_family(info['family'])]
                rows = numbers[1] + numbers[3]
            for row in rows:
                self.assertGreaterEqual(len(row), len(info['pieces']), name)
            originals = info['pieces'][:info['piece_count']]
            self.assertEqual(len(set(originals)), len(originals), name)
            self.assertLessEqual(set(info['pieces']), set(originals), name)
            self.assertTrue(info['particles'] or 'bush' in info['family'] or
                            info['family'] in QUIET, name)
        self.assertEqual(set(GUSTS), set(LEAVES))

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
            create_native_stage_debris(
                'CStg03KarinTowerFunc', {}, STILL, [0, 0, 0])

    def test_shake_fades_and_returns_to_the_start(self):
        shake = c_native_stage_shake(4.0)
        heights = []
        while shake.update():
            heights.append(shake.m_height)
        self.assertEqual(len(heights), 11)
        self.assertEqual(shake.m_height, 4.0)
        self.assertTrue(any(abs(height - 4) > 0.1 for height in heights))


def run(effect):
    """Step an effect to its end; yield it after every update."""
    while effect.update():
        yield effect


class SolidDebrisTests(unittest.TestCase):
    def test_every_class_runs_its_full_life(self):
        for name in PIECES:
            if native_break_class(name)['family'] in MODELS:
                continue
            effect = debris(name, hit=[30.0, 10.0, 100.0])
            solid = native_break_class(name)['family'] in SOLID
            if solid:
                life = 120
            else:
                life = 240 if 'bush' in effect.m_info['family'] else 300
            self.assertEqual(sum(1 for _ in run(effect)), life - 1, name)
            # Pieces that never land only fade over the last ten steps.
            self.assertLess(effect.m_alpha, 0.51, name)

    def test_boxes_fly_away_from_the_hit_and_come_to_rest(self):
        effect = debris('CStg10BoxL00Func', hit=[0.0, 10.0, 1000.0])
        self.assertTrue(all(p['velocity'][2] < 0 for p in effect.m_pieces))
        self.assertEqual([row['effect'] for row in effect.m_particles], [14])
        for _ in run(effect):
            for piece in effect.m_pieces:
                self.assertGreaterEqual(piece['translation'][1], 1.0)
        self.assertTrue(all(p['velocity'] == [0, 0, 0] and p['spin'] == 0
                            for p in effect.m_pieces))

    def test_fade_starts_after_landing(self):
        effect = debris('CStg10BoxL00Func')
        while effect.update() and effect.m_alpha == 1.0:
            pass
        self.assertTrue(effect.m_landed)
        self.assertGreater(effect.m_landing_life - effect.m_life, 20)
        self.assertEqual({p['alpha'] for p in effect.m_pieces}, {effect.m_alpha})

    def test_jars_burst_outward_whatever_the_hit(self):
        first, second = (debris('CStg12JarFunc', hit=hit)
                         for hit in ([0.0, 0.0, 90.0], [90.0, 0.0, 0.0]))
        steady = native_break_class('CStg12JarFunc')['values'][1]
        for a, b in list(zip(first.m_pieces, second.m_pieces))[:steady]:
            self.assertEqual(a['velocity'], b['velocity'])

    def test_smaller_copy_of_the_itif_group(self):
        self.assertEqual(
            [group_shrink(name) for name in ('itif_1', 'itif_2')], [0.7, 1.0])


class LeafDebrisTests(unittest.TestCase):
    def test_leaves_never_fall_faster_than_their_limit(self):
        effect = debris('CStgBush01Func')
        for _ in run(effect):
            for piece in effect.m_pieces:
                self.assertGreaterEqual(piece['velocity'][1], piece['fall_limit'])
        self.assertTrue(all(-0.25 <= p['fall_limit'] <= -0.2
                            for p in effect.m_pieces))

    def test_gusts_carry_leaves_sideways_once_they_slow_down(self):
        effect = debris('CStgBush01Func')
        gusts = {round(value, 5) for value in GUSTS['bush'][1]}
        seen = {round(piece['velocity'][0], 5) for _ in run(effect)
                for piece in effect.m_pieces}
        self.assertLessEqual(gusts, seen)

    def test_trunk_topples_away_from_the_hit_and_fades_first(self):
        effect = debris('CStg06T01TreeFunc', hit=[0.0, 0.0, 100.0])
        trunk, leaf = effect.m_pieces[:2]
        self.assertLess(trunk['velocity'][2], 0)
        self.assertEqual([abs(round(v, 6)) for v in trunk['axis']], [1, 0, 0])
        self.assertGreater(leaf['translation'][1], trunk['translation'][1] + 9)
        for _ in range(100):
            effect.update()
        self.assertLess(trunk['alpha'], 0.6)
        self.assertEqual(leaf['alpha'], 1.0)
        # The top leans the way the trunk slides.
        x, y, z, w = trunk['rotation']
        top_z = 2 * (y * z + w * x)
        self.assertLess(top_z, 0)

    def test_only_some_trees_put_their_group_at_height_zero(self):
        level = {name for name in FAMILIES if group_is_level(name)}
        self.assertEqual(level, {
            'tree_02', 'tree_03', 'tree_06', 'tower_03', 'tower_07'})


class ObjectDebrisTests(unittest.TestCase):
    def test_every_class_runs_to_its_end(self):
        lives = {'car_12': 150, 'spaceship': 60, 'bu_06': 120, 'mouse': 60,
                 'fire_hydrant': 240, 'yellow_car': 110, 'rocket': 0}
        for name in PIECES:
            family = native_break_class(name)['family']
            if family not in MODELS:
                continue
            effect = debris(name, hit=[30.0, 10.0, 100.0])
            life = 0 if name == 'CStg02TaxiFunc' else lives.get(
                family, effect.m_life)
            self.assertEqual(effect.m_life, life, name)
            self.assertEqual(not effect.m_particles, family in QUIET, name)
            steps = sum(1 for _ in run(effect))
            if family != 'tent':  # ends soon after it comes down
                self.assertEqual(steps, max(life - 1, 0), name)
            self.assertFalse(effect.update())

    def test_car_is_thrown_along_the_attack_and_bounces_at_its_radius(self):
        effect = debris('CStg02Fiat1Func', direction=[0.0, 0.0, 1.0])
        for piece in effect.m_pieces:
            self.assertGreater(piece['velocity'][2], 0)
        wheel, lowest = effect.m_pieces[1], 100
        for _ in run(effect):
            lowest = min(lowest, wheel['translation'][1])
        self.assertEqual(lowest, 2.0)

    def test_taxi_and_rocket_debris_stays_hidden(self):
        for name in ('CStg02TaxiFunc', 'CStg07RocketFunc'):
            effect = debris(name)
            self.assertTrue(effect.m_hidden)
            self.assertFalse(effect.update())
        self.assertFalse(debris('CStg02Fiat1Func').m_hidden)

    def test_tower_sections_stop_where_they_land(self):
        effect = debris('CStg03TowerStoulFunc')
        started = len(effect.m_particles)
        for _ in run(effect):
            pass
        landed = [p for p in effect.m_pieces if p['landed']]
        self.assertTrue(landed)
        self.assertEqual({p['translation'][1] for p in landed}, {6.0})
        # Three of them raise dust.
        self.assertEqual(len(effect.m_particles) - started, 3)

    def test_street_light_takes_its_pieces_from_the_group(self):
        info = native_break_class('CStg02GaitouFunc')
        self.assertEqual(info['pieces'], ())
        self.assertEqual(
            debris_piece_names(info, map(str, range(9))), tuple('0123456'))
        effect = debris('CStg02GaitouFunc', hit=[0.0, 0.0, 100.0])
        for _ in range(60):
            effect.update()
        x, y, z, w = effect.m_pieces[0]['rotation']
        self.assertLess(2 * (y * z + w * x), 0)  # the pole leans away

    def test_animals_come_out_and_show_one_pose_at_a_time(self):
        self.assertEqual(debris('CStg02DustBoxFunc').m_creature,
                         'CStg02MouseFunc')
        found = {debris('CStg01Lrock01Func', seed).m_creature
                 for seed in range(20)}
        self.assertEqual(found, {None, 'CStg01LizardFunc'})
        for name in ('CStg01LizardFunc', 'CStg02MouseFunc'):
            effect = debris(name)
            shown = set()
            for _ in run(effect):
                visible = [p['slot'] for p in effect.m_pieces if p['visible']]
                self.assertEqual(len(visible), 1)
                shown.update(visible)
            self.assertLessEqual({0, 1}, shown)

    def test_hydrant_stays_put_while_its_water_moves(self):
        effect = debris('CStg02FireplugFunc')
        before = [p['translation'] for p in effect.m_pieces]
        shifts = {effect.m_pieces[1]['texture_shift'] for _ in run(effect)
                  if 'texture_shift' in effect.m_pieces[1]}
        self.assertEqual([p['translation'] for p in effect.m_pieces], before)
        self.assertEqual(shifts, {0.25, 0.5, 0.75})


def preview_stage():
    """A stage 06 scene with a wall, a tree and their debris groups."""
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
    names = dict.fromkeys(native_break_class('CStg06T01TreeFunc')['pieces'])
    leaves = [add(name, 2, translation=[0.0, 4.0, 0.0]) for name in names]
    effect_root = add('EFFECT', 1, [
        add('efk05', 1, pieces, [0, 0, 0]),
        add('eft01', 1, leaves, [0, 0, 0])], [0, 0, 0])
    intact = add('intact', 2, translation=[100.0, 0.0, 50.0])
    broken = add('broken', 2, translation=[100.0, 0.0, 50.0])
    # The original looks through a LOD node for the first transform.
    wall = add('wall', 6, [add('lod', 5, [intact]), broken], control={
        'handler_index': 16, 'parameter_index': 1,
        'primary_name': 'intact', 'primary_node': intact,
        'secondary_name': 'broken', 'secondary_node': broken})
    leaf = add('leaf', 2, translation=[0, 1, 0])
    trunk = add('trunk', 2, [leaf], [7.0, 3.0, 0.0])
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
                             'leaf': leaf, 'intact': intact, 'pieces': pieces,
                             'leaves': leaves}


def object_stage(stage, class_name, children=None, creature=None):
    """A scene with one breakable object and the debris groups it needs.

    Every mesh is a pair of points four apart, so its radius is 2.
    """
    nodes, groups = [], []

    def add(name, kind, children=(), translation=(0.0, 0.0, 0.0)):
        nodes.append({'index': len(nodes), 'offset': 0x100 + len(nodes),
                      'name': name, 'kind': kind, 'children': list(children),
                      'translation': list(translation)})
        return len(nodes) - 1

    for name in filter(None, (class_name, creature)):
        info = native_break_class(name)
        names = children if children and name == class_name else (
            dict.fromkeys(debris_piece_names(info, ['first'])))
        groups.append(add(info['group'], 1, [
            add(child, 2, translation=(index + 1.0, 5.0, 0.0))
            for index, child in enumerate(names)]))
    effect_root = add('EFFECT', 1, groups)
    intact = add('intact', 2, translation=(100.0, 3.0, 50.0))
    control = add('object', 6, [intact])
    nodes[control]['state_control'] = {
        'handler_index': STAGE_HANDLERS[stage][1].index(class_name) + 1,
        'parameter_index': 1, 'primary_name': 'intact', 'primary_node': intact,
        'secondary_name': None, 'secondary_node': None}
    stage_root = add('STAGE', 1, [control])
    points = struct.pack('<6f', 0, 0, 0, 0, 4, 0)
    document = {
        'nodes': [{
            'name': node['name'], 'translation': node['translation'],
            'children': node['children'],
            'extras': {'stg_offset': node['offset'], 'kind': node['kind']},
            **({'mesh': node['index']} if node['kind'] == 2 else {}),
        } for node in nodes],
        'meshes': [{'primitives': [{'attributes': {'POSITION': 0}}]}
                   for _ in nodes],
        'accessors': [{'bufferView': 0, 'componentType': 5126, 'count': 2,
                       'type': 'VEC3'}],
        'bufferViews': [{'buffer': 0, 'byteLength': len(points)}],
        'buffers': [{'byteLength': len(points), 'uri': (
            'data:application/octet-stream;base64,' +
            base64.b64encode(points).decode())}]}
    scene = {'format': 'ARIKA_STG', 'nodes': nodes, 'effect_root': effect_root,
             'stage_root': stage_root}
    return scene, document, control


@unittest.skipUnless(importlib.util.find_spec('numpy'), 'numpy required')
class ObjectPreviewTests(unittest.TestCase):
    def start(self, stage, class_name, seed=1, **options):
        import numpy as np
        from arika.editor.stage_break_preview import c_stage_break_preview
        scene, document, control = object_stage(stage, class_name, **options)
        before = copy.deepcopy((scene, document))
        preview = c_stage_break_preview(scene, document, stage)
        worlds = {}
        for index, node in enumerate(document['nodes']):
            worlds[index] = np.eye(4)
            worlds[index][:3, 3] = node['translation']
        report = preview.start_break(control, worlds, seed=seed)
        self.assertEqual((scene, document), before)
        return preview, report

    def test_vehicle_parts_get_the_radius_of_their_mesh(self):
        preview, report = self.start('02', 'CStg02Fiat1Func')
        self.assertTrue(report['playing'], report)
        pieces = preview.m_debris[0][1].m_pieces
        self.assertEqual([p['ground'] for p in pieces[1:3]], [2, 2])

    def test_street_light_plays_whatever_its_group_holds(self):
        preview, report = self.start(
            '02', 'CStg02GaitouFunc', children=['pole', 'lamp', 'glass'])
        self.assertTrue(report['playing'], report)
        self.assertEqual([p['name'] for p in preview.m_debris[0][1].m_pieces],
                         ['pole', 'lamp', 'glass'])
        self.assertEqual(len(list(preview.draws())), 3)

    def test_unlisted_parts_of_the_group_stay_in_place(self):
        names = list(dict.fromkeys(
            native_break_class('CStg03TowerStoulFunc')['pieces']))
        preview, _ = self.start(
            '03', 'CStg03TowerStoulFunc', children=['base', *names])
        first = next(preview.draws())
        self.assertEqual(first['key'][1], 'still')
        preview.update(30)
        self.assertEqual(next(preview.draws())['matrix'].tolist(),
                         first['matrix'].tolist())

    def test_parts_hanging_from_a_piece_follow_it(self):
        import numpy as np
        preview, _ = self.start('03', 'CStg03TowerStoulFunc')
        _, debris, matrix, pieces, carried = preview.m_debris[0]
        name = debris.m_pieces[0]['name']
        index = pieces[debris.m_pieces[1]['name']]
        carried[name] = [index]
        offset = preview.m_document['nodes'][index]['translation']
        for _ in range(2):
            preview.update(10)
            draws = {draw['key']: draw for draw in preview.draws()}
            self.assertTrue(np.allclose(
                draws[1, 0, index]['matrix'][:3, 3],
                (draws[1, 0]['matrix'] @ [*offset, 1])[:3]))

    def test_hidden_debris_is_not_drawn(self):
        from arika.editor.stage_break_preview import describe_break
        preview, report = self.start('02', 'CStg02TaxiFunc')
        self.assertEqual(list(preview.draws()), [])
        self.assertIn('its debris is never drawn', describe_break(report))
        self.assertTrue(report['particles'])

    def test_mouse_runs_out_of_the_dust_box(self):
        preview, report = self.start(
            '02', 'CStg02DustBoxFunc', creature='CStg02MouseFunc')
        self.assertTrue(report['playing'], report)
        self.assertEqual([row[1].m_info['class'] for row in preview.m_debris],
                         ['CStg02DustBoxFunc', 'CStg02MouseFunc'])
        mouse = preview.m_debris[1][0]
        self.assertEqual(
            len([d for d in preview.draws() if d['key'][0] == mouse]), 1)
        # Without its models the dust box still breaks.
        preview, report = self.start('02', 'CStg02DustBoxFunc')
        self.assertTrue(report['playing'], report)
        self.assertEqual(len(preview.m_debris), 1)


@unittest.skipUnless(importlib.util.find_spec('numpy'), 'numpy required')
class BreakPreviewTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        from arika.editor.stage_break_preview import c_stage_break_preview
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

    def test_tree_debris_stands_at_height_zero_and_fades_by_piece(self):
        report = self.preview.start_break(self.node['tree'], self.worlds)
        self.assertTrue(report['playing'], report)
        draws = list(self.preview.draws())
        self.assertEqual({draw['mesh'] for draw in draws}, set(self.node['leaves']))
        # The object stands 3 up; its debris does not.
        self.assertEqual(draws[0]['matrix'][:3, 3].tolist(), [7, 4, 0])
        self.preview.update(120)
        alphas = [draw['alpha'] for draw in self.preview.draws()]
        self.assertLess(alphas[0], 1)
        self.assertEqual(set(alphas[1:]), {1.0})

    def test_missing_debris_is_reported_not_guessed(self):
        self.document['nodes'][self.node['pieces'][0]]['name'] = 'renamed'
        report = self.preview.start_break(self.node['wall'], self.worlds)
        self.assertFalse(report['playing'])
        self.assertIn('not in this stage', report['reason'])
        self.scene['nodes'][self.scene['effect_root']]['children'] = []
        report = self.preview.start_break(self.node['wall'], self.worlds)
        self.assertIn('efk05', report['reason'])

    def test_effects_without_debris_say_so(self):
        from arika.editor.stage_break_preview import describe_break
        control = self.scene['nodes'][self.node['tree']]['state_control']
        control['handler_index'] = STAGE_HANDLERS['06'][1].index(
            'CStg06PuarBreakFunc') + 1
        report = self.preview.start_break(self.node['tree'], self.worlds)
        self.assertFalse(report['playing'])
        self.assertIn('CStg06PuarBreakFunc: ', describe_break(report))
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
        from arika.editor.editor import c_scene_editor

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
        self.assertEqual(result['verified_debris_classes'],
                         len(DEBRIS_CLASSES) + len(PIECES))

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

    def compare_families(self, families):
        from stage_break_oracle import compare_debris
        elf = Path(os.environ['SDBZ_EU_BETA_ELF']).read_bytes()
        chosen = {native_break_class(name)['family']: name for name in PIECES}
        self.assertEqual(set(chosen), {*SOLID, *LEAVES, *MODELS})
        chosen['car'] = 'CStg02Fiat1Func'
        for seed, family in enumerate(families, 100):
            with self.subTest(chosen[family]):
                updates = compare_debris(elf, chosen[family], seed)['updates']
                # The rocket's debris is hidden and ends at once.
                self.assertGreaterEqual(updates, 1 if family == 'rocket' else 10)

    @unittest.skipUnless(os.environ.get('SDBZ_EU_BETA_ELF'),
                         'set SDBZ_EU_BETA_ELF to test exact original')
    def test_optional_original_code_matches_thrown_and_leaf_models(self):
        self.compare_families((*SOLID, *LEAVES))

    @unittest.skipUnless(os.environ.get('SDBZ_EU_BETA_ELF'),
                         'set SDBZ_EU_BETA_ELF to test exact original')
    def test_optional_original_code_matches_vehicle_models(self):
        self.compare_families(list(MODELS)[:9])
        # The one car that is only hidden.
        from stage_break_oracle import compare_debris
        elf = Path(os.environ['SDBZ_EU_BETA_ELF']).read_bytes()
        self.assertEqual(compare_debris(elf, 'CStg02TaxiFunc')['updates'], 1)

    @unittest.skipUnless(os.environ.get('SDBZ_EU_BETA_ELF'),
                         'set SDBZ_EU_BETA_ELF to test exact original')
    def test_optional_original_code_matches_street_and_tower_models(self):
        self.compare_families(list(MODELS)[9:19])

    @unittest.skipUnless(os.environ.get('SDBZ_EU_BETA_ELF'),
                         'set SDBZ_EU_BETA_ELF to test exact original')
    def test_optional_original_code_matches_other_object_models(self):
        self.compare_families(list(MODELS)[19:])


if __name__ == '__main__':
    unittest.main()
