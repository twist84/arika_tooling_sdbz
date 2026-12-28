"""Play recovered break debris and shaking in the editor viewport.

Turns the stage model's hits and breaks into extra mesh draws and temporary
offsets. Nothing is written to the STG scene, the glTF document or a project.

Not original: the default hit position and direction, which the editor takes
from the camera because no attack exists here, and the 60 updates a second.
Several families add velocity once per update, so the game's own frame rate sets
their real speed.
"""
import math

import numpy as np

from arika_gizmo import quaternion_from_matrix
from arika_models import local_matrix
from arika_native_stage_break_effects import native_break_handler
from arika_native_stage_break_runtime import (
    c_native_random, c_native_stage_shake)
from arika_native_stage_controls import document_matches, document_offsets
from arika_native_stage_debris_motion import (
    create_native_stage_debris, group_is_level, group_shrink)

UPDATES_PER_SECOND = 60
HIT_MARGIN = 10.0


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
        """Document nodes of the debris group's pieces, or what is missing."""
        for child in _descendants(self.m_nodes, self.m_effect_root):
            if self.m_nodes[child]['name'] == info['group']:
                break
        else:
            return None, 'debris group %s is not in this stage' % info['group']
        found = {}
        for node in _descendants(self.m_nodes, child):
            name = self.m_nodes[node]['name']
            if name in info['pieces'] and name not in found:
                found[name] = self._document_node(node)
        missing = [name for name in dict.fromkeys(info['pieces'])
                   if found.get(name) is None]
        if missing:
            return None, 'debris piece %s is not in this stage' % missing[0]
        return found, None

    def start_break(self, controller, worlds, toward=(0, 0, 1), hit=None,
                    seed=0):
        """Start one broken control's effect; return a report."""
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
        pieces, report['reason'] = self._pieces(info)
        target = self._object(controller)
        source = None if target is None else self._document_node(target)
        if pieces is None:
            return report
        if source is None:
            report['reason'] = 'the broken object is not in this document'
            return report
        nodes = self.m_document['nodes']
        matrix = np.array(worlds[source], dtype=float)
        if group_is_level(info['family']):
            height = nodes[source].get('translation', [0, 0, 0])[1]
            matrix[:3, 3] -= self._parent_up(source, worlds) * height
        poses = {name: {
            'translation': nodes[index].get('translation', [0, 0, 0]),
            'rotation': nodes[index].get('rotation', [0, 0, 0, 1])}
            for name, index in pieces.items()}
        try:
            placement = _placement(matrix)
        except ValueError as error:
            report['reason'] = str(error)
            return report
        if hit is None:
            hit = self._default_hit(matrix, poses, toward)
        debris = create_native_stage_debris(
            info['class'], poses, placement, hit, c_native_random(seed))
        matrix[:3, :3] *= group_shrink(info['family'])
        self.m_count += 1
        self.m_debris.append((self.m_count, debris, matrix, pieces))
        report.update(playing=True, hit=list(hit), particles=debris.m_particles)
        return report

    @staticmethod
    def _default_hit(matrix, poses, toward):
        """Just outside the pieces on the viewer's side, at their mid height."""
        points = np.array([
            (matrix @ [*pose['translation'], 1.0])[:3] for pose in poses.values()])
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
        for number, debris, matrix, pieces in self.m_debris:
            for piece in debris.m_pieces:
                node = nodes[pieces[piece['name']]]
                if 'mesh' not in node:
                    continue
                local = local_matrix({
                    'translation': piece['translation'],
                    'rotation': piece['rotation'],
                    'scale': node.get('scale', [1, 1, 1])})
                yield {'key': (number, piece['slot']), 'mesh': node['mesh'],
                       'matrix': matrix @ np.asarray(local, dtype=float),
                       # A tree's trunk fades before its leaves.
                       'alpha': piece.get('alpha', debris.m_alpha)}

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
        ': debris playing' if report['playing'] else ': ' + report['reason'])
    if info['break_sounds']:
        text += '; sound ' + ', '.join(
            '%d/%d' % sound[:2] for sound in info['break_sounds'])
    if info['particles']:
        text += '; particle effect %s not shown' % ', '.join(
            map(str, info['particles']))
    return text + '.'
