"""Play recovered break debris and shaking in the editor viewport.

Turns the stage model's hits and breaks into extra mesh draws and temporary
offsets. Nothing is written to the STG scene, the glTF document or a project.

Not original: the default hit position and direction, which the editor takes
from the camera because no attack exists here, and the 60 updates a second.
Several families add velocity once per update, so the game's own frame rate sets
their real speed. The scrolling texture of a fire hydrant's water is not shown.
"""
import base64
import math

import numpy as np

from arika_gizmo import quaternion_from_matrix
from arika_models import local_matrix
from arika_native_stage_break_effects import (
    native_break_class, native_break_handler)
from arika_native_stage_break_runtime import (
    c_native_random, c_native_stage_shake)
from arika_native_stage_controls import document_matches, document_offsets
from arika_native_stage_debris_motion import (
    create_native_stage_debris, debris_piece_names, group_is_level, group_shrink)

UPDATES_PER_SECOND = 60
HIT_MARGIN = 10.0
# Only these bounce their parts at the height of the part's radius.
VEHICLES = ('car', 'car_12', 'sky_car_03', 'tank_07')


def _descendants(nodes, root):
    pending, found = [root], []
    while pending:
        index = pending.pop()
        found.append(index)
        pending.extend(reversed(nodes[index].get('children', [])))
    return found


def _placement(matrix):
    """Split a world matrix into translation, rotation and scale."""
    scale = [float(np.linalg.norm(matrix[:3, axis])) for axis in range(3)]
    if min(scale) <= 1e-9:
        raise ValueError('object has a zero scale')
    return {'translation': matrix[:3, 3].tolist(), 'scale': scale,
            'rotation': [float(v) for v in quaternion_from_matrix(
                matrix[:3, :3] / np.asarray(scale))]}


class c_stage_break_preview:
    def __init__(self, scene, document, stage):
        self.m_nodes = scene['nodes']
        self.m_effect_root = scene['effect_root']
        self.m_document = document
        self.m_stage = stage
        self.m_offsets = document_offsets(document['nodes'])
        self.m_debris = []
        self.m_shakes = []
        self.m_count = 0
        self.m_radii = {}
        self.m_buffers = {}

    def handler(self, controller):
        control = self.m_nodes[controller]['state_control']
        return native_break_handler(self.m_stage, control['handler_index'])

    @property
    def running(self):
        return bool(self.m_debris or self.m_shakes)

    def clear(self):
        self.m_debris = []
        self.m_shakes = []

    def _document_node(self, index):
        matches = document_matches(
            self.m_nodes[index], self.m_document['nodes'], self.m_offsets)
        return matches[0] if len(matches) == 1 else None

    def _first_transform(self, index):
        """0x1BE3B0 with type bit 2: preorder over a node and its siblings."""
        for node in _descendants(self.m_nodes, index):
            if 'translation' in self.m_nodes[node]:
                return node
        return None

    def _object(self, controller):
        """The node whose placement the original copies to the debris group."""
        for child in self.m_nodes[controller]['children']:
            node = self._first_transform(child)
            if node is not None:
                return node
        return None

    def _pieces(self, info):
        """Document nodes of a debris group, or what is missing.

        The first result maps each piece's name to its node. The second has
        the other nodes with a mesh by the name of the piece that carries them;
        those under None hang from the group itself and never move.
        """
        for group in _descendants(self.m_nodes, self.m_effect_root):
            if self.m_nodes[group]['name'] == info['group']:
                break
        else:
            return None, 'debris group %s is not in this stage' % info['group']
        found, carried = {}, {}
        names = debris_piece_names(info, [
            self.m_nodes[child]['name']
            for child in self.m_nodes[group].get('children', [])])
        for parent in _descendants(self.m_nodes, group):
            owner = self.m_nodes[parent]['name'] if parent != group else None
            for node in self.m_nodes[parent].get('children', []):
                name, index = self.m_nodes[node]['name'], self._document_node(node)
                if name in names and name not in found:
                    found[name] = index
                elif (index is not None and (owner is None or owner in names) and
                      'mesh' in self.m_document['nodes'][index]):
                    carried.setdefault(owner, []).append(index)
        missing = [name for name in dict.fromkeys(names)
                   if found.get(name) is None]
        if missing:
            return None, 'debris piece %s is not in this stage' % missing[0]
        # Pieces taken by position depend on this order.
        return ({name: found[name] for name in dict.fromkeys(names)}, carried), None

    def _radius(self, index):
        """Radius of a node's mesh as its model file gives it: the farthest
        vertex from the centre of the bounding box."""
        document = self.m_document
        mesh = document['nodes'][index].get('mesh')
        if mesh is None:
            return 0.0
        if mesh not in self.m_radii:
            points = np.concatenate([
                self._positions(primitive['attributes']['POSITION'])
                for primitive in document['meshes'][mesh]['primitives']])
            centre = (points.min(axis=0) + points.max(axis=0)) / 2
            self.m_radii[mesh] = float(
                np.linalg.norm(points - centre, axis=1).max())
        return self.m_radii[mesh]

    def _positions(self, index):
        accessor = self.m_document['accessors'][index]
        view = self.m_document['bufferViews'][accessor['bufferView']]
        number = view['buffer']
        if number not in self.m_buffers:
            uri = self.m_document['buffers'][number]['uri']
            self.m_buffers[number] = base64.b64decode(uri.split(',', 1)[1])
        stride = view.get('byteStride', 12)
        rows = np.ndarray(
            (accessor['count'], 3), '<f4', self.m_buffers[number],
            view.get('byteOffset', 0) + accessor.get('byteOffset', 0),
            (stride, 4))
        return rows.astype(float)

    def start_break(self, controller, worlds, toward=(0, 0, 1), hit=None,
                    seed=0, **attack):
        """Start one broken control's effect; return a report.

        `attack` may tell the `direction` and `power` of what broke it.
        """
        info = self.handler(controller)
        report = {'controller': controller, 'handler': info, 'playing': False,
                  'reason': None}
        if info is None:
            report['reason'] = 'no break effect'
            return report
        control = self.m_nodes[controller]['state_control']
        if info['shakes_when_broken']:
            self._shake(control.get('secondary_node'), worlds)
        if not info['motion_recovered']:
            report['reason'] = (
                'debris motion not recovered' if info['group'] else 'no debris')
            return report
        target = self._object(controller)
        source = None if target is None else self._document_node(target)
        found, report['reason'] = self._pieces(info)
        if found is None:
            return report
        if source is None:
            report['reason'] = 'the broken object is not in this document'
            return report
        nodes = self.m_document['nodes']
        matrix = np.array(worlds[source], dtype=float)
        if group_is_level(info['family']):
            height = nodes[source].get('translation', [0, 0, 0])[1]
            matrix[:3, 3] -= self._parent_up(source, worlds) * height
        try:
            placement = _placement(matrix)
        except ValueError as error:
            report['reason'] = str(error)
            return report
        placement['local'] = nodes[source].get('translation', [0, 0, 0])
        if hit is None:
            hit = self._default_hit(matrix, self._poses(info, found[0]), toward)
        random = c_native_random(seed)
        debris = self._start(
            info, found, matrix, placement, hit, random, **attack)
        if debris.m_creature is not None:
            animal = native_break_class(debris.m_creature)
            found, _ = self._pieces(animal)
            if found is not None:
                self._start(
                    animal, found, matrix, placement, hit, random, **attack)
        report.update(playing=True, hit=list(hit),
                      particles=debris.m_particles)
        if debris.m_hidden:
            report['reason'] = 'its debris is never drawn'
        return report

    def _start(self, info, found, matrix, placement, hit, random, **attack):
        pieces, carried = found
        debris = create_native_stage_debris(
            info['class'], self._poses(info, pieces), placement, hit, random,
            **attack)
        matrix = matrix.copy()
        matrix[:3, :3] *= group_shrink(info['family'])
        self.m_count += 1
        self.m_debris.append((self.m_count, debris, matrix, pieces, carried))
        return debris

    def _poses(self, info, pieces):
        nodes = self.m_document['nodes']
        poses = {name: {
            'translation': nodes[index].get('translation', [0, 0, 0]),
            'rotation': nodes[index].get('rotation', [0, 0, 0, 1])}
            for name, index in pieces.items()}
        if info['family'] in VEHICLES:
            for name, index in pieces.items():
                poses[name]['radius'] = self._radius(index)
        return poses

    @staticmethod
    def _default_hit(matrix, poses, toward):
        """Just outside the pieces on the viewer's side, at their mid height."""
        points = np.array([
            (matrix @ [*pose['translation'], 1.0])[:3] for pose in poses.values()
        ] or [matrix[:3, 3]])
        centre = points.mean(axis=0)
        flat = np.array([toward[0], 0.0, toward[2]], dtype=float)
        length = np.linalg.norm(flat)
        flat = flat / length if length > 1e-6 else np.array([0.0, 0.0, 1.0])
        reach = np.linalg.norm((points - centre)[:, [0, 2]], axis=1).max()
        return (centre + flat * (reach + HIT_MARGIN)).tolist()

    def start_hit(self, controller, worlds):
        """Start the shake of an object that was hit but survived."""
        info = self.handler(controller)
        control = self.m_nodes[controller]['state_control']
        return bool(info and info['shakes_when_hit'] and
                    self._shake(control.get('primary_node'), worlds))

    def _parent_up(self, index, worlds):
        """World offset of one unit of height in a document node's parent."""
        parent = next((worlds[i] for i, item in enumerate(self.m_document['nodes'])
                       if index in item.get('children', [])), np.eye(4))
        return np.asarray(parent, dtype=float)[:3, 1]

    def _shake(self, target, worlds):
        node = None if target is None else self._first_transform(target)
        index = None if node is None else self._document_node(node)
        if index is None:
            return False
        nodes = self.m_document['nodes']
        self.m_shakes.append((c_native_stage_shake(), _descendants(nodes, index),
                              self._parent_up(index, worlds)))
        return True

    def update(self, updates=1):
        for _ in range(updates):
            self.m_debris = [
                item for item in self.m_debris
                if item[1].update(1 / UPDATES_PER_SECOND)]
            self.m_shakes = [
                item for item in self.m_shakes
                if item[0].update(1 / UPDATES_PER_SECOND)]
        return self.running

    def draws(self):
        """Extra meshes to draw: key, mesh index, world matrix, alpha."""
        nodes = self.m_document['nodes']
        for number, debris, matrix, pieces, carried in self.m_debris:
            if debris.m_hidden:
                continue
            for index in carried.get(None, ()):
                yield from self._draw((number, 'still', index), index, matrix,
                                      {}, debris.m_alpha)
            for piece in debris.m_pieces:
                if piece.get('visible', True):
                    # A tree's trunk fades before its leaves.
                    yield from self._draw(
                        (number, piece['slot']), pieces[piece['name']], matrix,
                        piece, piece.get('alpha', debris.m_alpha),
                        carried.get(piece['name'], ()))

    def _draw(self, key, index, matrix, pose, alpha, carried=()):
        """A mesh and those it carries; what `pose` leaves out stays as is."""
        node = self.m_document['nodes'][index]
        size = pose.get('size')
        local = local_matrix({
            'translation': pose.get(
                'translation', node.get('translation', [0, 0, 0])),
            'rotation': pose.get('rotation', node.get('rotation', [0, 0, 0, 1])),
            'scale': [size] * 3 if size else node.get('scale', [1, 1, 1])})
        matrix = matrix @ np.asarray(local, dtype=float)
        if 'mesh' in node:
            yield {'key': key, 'mesh': node['mesh'], 'alpha': alpha,
                   'matrix': matrix}
        for child in carried:
            yield from self._draw((*key, child), child, matrix, {}, alpha)

    def shifts(self):
        """Temporary world offsets by glTF node index."""
        result = {}
        for shake, nodes, up in self.m_shakes:
            for index in nodes:
                result[index] = result.get(index, 0) + up * shake.m_height
        return result


def describe_break(report):
    """One status line for a break report."""
    info = report['handler']
    if info is None:
        return 'No break effect.'
    text = info['class'] + (
        ': ' + (report['reason'] or 'debris playing'))
    if info['break_sounds']:
        text += '; sound ' + ', '.join(
            '%d/%d' % sound[:2] for sound in info['break_sounds'])
    if info['particles']:
        text += '; particle effect %s not shown' % ', '.join(
            map(str, info['particles']))
    return text + '.'
