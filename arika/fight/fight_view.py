"""Draws a match of `fight.py` with WebGPU, from any camera.

The stage stands as it is before anything breaks, but for what Cell breaks
when he arrives for the last match (`c_breaks`). The fighters hold the pose
of their motions, one flowing into the next, with the hands these ask for.
"""
from itertools import zip_longest
import math
from pathlib import Path
import tempfile

import numpy as np
from PIL import Image

from arika.fight import aura as arika_aura
from arika.motion.actions import resolve_hands, sample_hands
from arika.stage.breaks import FILES as PUFFS, puff_look
from arika.stage.crates import CRATE
from arika.formats.face_bake import resolve_faces
from arika.fight.beams import JOINTS, LOOK, c_beam
from arika.fight.blasts import OWN_SPIN, SPIN, SWELL, SWELLS, THROWERS, look
from arika.formats.dat import container, tim2_rgba
from arika.formats import arcade
from arika.fight.effects import ADDS, CLEAR, DARKENS, SOLID, arcade_name
from arika.fight.fight_body import MIDDLE, many_turned, turned
from arika.fight.fight import c_eyes, fighter_file, stage_files
from arika.fight.fight_flashes import MODEL, c_flashes
from arika.fight.gaze import HEAD as LOOKS
from arika.fight.last_fight import (
    MODELS as LAST_MODELS, PIECES as COME_AND_GO, RING)
from arika.fight.launch import c_drilled, c_launch
from arika.fight.limbs import CHICHI, STAFF, TAIL, staff
from arika.fight.fighter_specials import GLOWS
from arika.formats.models import build_gltf, parse_model, parse_motions
from arika.fight.outline import c_outline
from arika.fight.shade import AHEAD, follow
from arika.fight import shadow as arika_shadow
from arika.stage.planet import part_of
from arika.editor.stage_background import STAGE_CLASS_RGB
from arika.editor.stage_break_preview import c_stage_break_preview
from arika.stage.ruin import STAGE as RUIN, flow, flows, layouts
from arika.stage.stage_areas import AREAS, MODEL as EDGE_MODEL
from arika.stage.stage_flows import SKY, SPRAY, moved, sky_turn, sprayed
from arika.formats.stages import build_stage_gltf, parse_stg
from arika.fight.shot_blend import (
    COVERS as HIDES_LESS, SOLID as HIDES, further, layers, way)
from arika.fight.sight import c_sight
from arika.fight.shots import (
    c_whip, flares, model as shot_model, models as shot_models)
from arika.fight.sword import FULL, HAND, LEFT, OTHER, PIECES, STREAK, SWORDS
from arika.screens.wish_view import (
    c_actor, c_renderer, camera_matrix, place_matrix, shown_parts)

HEAD = 'Head'
# What is on a head, and would hang before one's own eyes.
GOLDEN, GOLDEN_FACE = 'MeshHairS', 'ShapeHeadSAD'       # as a Super Saiyan
FAN = 'MeshWeaponC'                     # of Chi-Chi
ON_HEAD = ('MeshHair', GOLDEN, 'LMeshTentacle', 'RMeshTentacle',
           'MeshTentacle',
           'MeshLEarring', 'MeshREarring', 'MeshPotara')
# How the light of effects is mixed in.
MIXED = {(CLEAR, True): 'clear', (ADDS, True): 'light',
         (DARKENS, True): 'dark', (CLEAR, False): 'clear over',
         (ADDS, False): 'over', (DARKENS, False): 'dark over',
         (SOLID, True): 'solid', (SOLID, False): 'solid'}


class c_body:
    """The model of a fighter and the pose it is in."""

    def __init__(self, renderer, files, number, skeleton, color='a'):
        self.m_renderer = renderer
        name = fighter_file(number) + color
        model = parse_model(files[name + '.mdl'])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'model.pix'       # it wants a file
            path.write_bytes(files[name + '.pix'])
            document = build_gltf(model, texture_path=path,
                                  clamp_skin_weights=True)
        self.m_actor = c_actor(renderer, document.to_document(), lit=True)
        self.m_outline = c_outline(renderer, self.m_actor)
        self.m_skeleton = skeleton
        self.m_motions = skeleton.m_motions
        self.m_hands, self.m_open = resolve_hands(model), (0, 0)
        self.m_shown = shown_parts(self.m_actor.names(), number)
        if number == CHICHI:                        # 0x2D92B0
            self.m_shown |= {*STAFF, FAN}
        self.m_faces, self.m_makes = resolve_faces(model), None
        # A Super Saiyan has one face, which changes into one other.
        self.m_golden_faces = resolve_faces(model, GOLDEN_FACE in (
            self.m_actor.names()))
        self.m_hands_off = set()
        self.express(None)
        self.m_parents, self.m_order, nodes = {}, [], (
            self.m_actor.m_document['nodes'])
        for index, node in enumerate(nodes):
            for child in node.get('children', ()):
                self.m_parents[child] = index
        self.m_order = list(self.m_actor.m_order)
        self.m_rest = {}
        for index, node in enumerate(nodes):
            self.m_rest[index] = dict(
                translation=node.get('translation', (0, 0, 0)),
                rotation=node.get('rotation', (0, 0, 0, 1)),
                scale=node.get('scale', (1, 1, 1)))
        self.m_names = {node.get('name'): index
                        for index, node in enumerate(nodes)}
        self.m_still = {index: self._matrix(self.m_rest[index])
                        for index in self.m_rest}
        # Those that hang on the ones before them, to place them together.
        depths, rows = {}, {}
        for index in self.m_order:
            parent = self.m_parents.get(index)
            depths[index] = 0 if parent is None else depths[parent] + 1
            rows.setdefault(depths[index], []).append(index)
        self.m_levels = [(np.array(row), np.array([
            self.m_parents[index] for index in row])) for depth, row in sorted(
                rows.items()) if depth]
        self.m_locals = np.zeros((len(nodes), 4, 4))
        for index, local in self.m_still.items():
            self.m_locals[index] = local
        # How the bone of the head lies in the model, which looks along z.
        head = self.m_actor.m_worlds[self.m_names[HEAD]]
        self.m_upright = np.linalg.inv(head[:3, :3])
        self.restart()

    _matrix = staticmethod(turned)

    def express(self, shows):
        """Bend the face: one of six pairs, and how far to its second end."""
        index, blend, end, golden = (0, 0.0, 0, False) if shows is None else (
            shows['pair_index'], shows['blend'], shows['texture_endpoint'],
            shows['super_form'])
        if (index, blend, end, golden) == self.m_makes:
            return
        self.m_makes, face = (index, blend, end, golden), (
            self.m_golden_faces if golden else self.m_faces)[index]
        self.m_face = face['mesh']['name']
        for batch in self.m_actor.m_batches:
            if batch['name'] == self.m_face:
                batch['texture'] = self.m_actor.m_pictures[
                    face['materials'][min(1, max(0, end))]]
                if 'morph' in batch:
                    batch['bent'] = batch['positions'] + (
                        blend * batch['morph'])
                    batch['turned'] = batch['colors'][:, :3] + (
                        blend * batch['turns'])
                    if 'bones' not in batch:
                        self.m_renderer.write(
                            batch, batch['bent'], batch['turned'])

    def restart(self):
        self.m_open, self.m_golden, self.m_swords = (0, 0), False, None

    def step(self, fighter):
        """Follow the action of the fighter by one frame, with the hands."""
        action = fighter.m_action
        record = action.m_segments[action.m_index]['record']
        motion = self.m_skeleton.motions(fighter).m_motions[
            record['motion_id'], record['variant']]
        hands = sample_hands(motion, [action.m_state['sample_time']],
                             initial=self.m_open)[0]
        self.m_open = hands['left'], hands['right']
        self.m_golden, self.m_flesh = fighter.m_super_form, fighter.m_flesh
        self.m_tint, self.m_line = fighter.m_tint.m_now, fighter.m_line.m_now
        self.m_hands_off = fighter.m_hands_off
        self.m_swords = set() if fighter.m_sword is None else {
            fighter.m_sword.m_blade} | (
                {SWORDS[27][0], OTHER[0]} if fighter.m_sword.m_both else set())

    def place(self, fighter):
        """Where the bones are in the world; returns the matrix of the head."""
        self.m_world = self.m_skeleton.world(fighter)
        poses = self.m_skeleton.m_pose.m_pose
        names = [name for name in poses if name in self.m_names and (
            self.m_motions.m_bones.get(name, 0) & 7)]
        worlds = self.m_locals.copy()
        if names:
            worlds[[self.m_names[name] for name in names]] = many_turned(
                [poses[name] for name in names])
        arm = self.m_skeleton.m_arm
        for name in (MIDDLE, LOOKS, *self.m_skeleton.m_limbs, *(
                arm or ())[:1], *(
                TAIL if self.m_skeleton.m_tail is not None else ())):
            index = self.m_names.get(name)
            if index is not None:
                worlds[index] = self.m_skeleton.shaped(name, worlds[index])
        for row, parents in self.m_levels:
            worlds[row] = worlds[parents] @ worlds[row]
        if fighter.m_sword is not None:
            self._place_sword(fighter.m_sword, fighter, worlds)
        if fighter.m_moves.m_number == CHICHI:
            self._place_staff(fighter, worlds)
        self.m_actor.m_worlds = worlds
        head = self.m_world @ worlds[self.m_names[HEAD]]
        turn = head[:3, :3] @ self.m_upright
        head[:3, :3] = turn / np.linalg.norm(turn, axis=0)
        return head

    def bone(self, name):
        """Where a bone is in the world."""
        return (self.m_world @ self.m_actor.m_worlds[self.m_names[name]])[
            :3, 3]

    def _place_sword(self, sword, fighter, worlds):
        """In the hand, or in the air and then pointing up."""
        if sword.in_hand():
            place = worlds[self.m_names[HAND]]
        elif sword.m_place is not None:
            half, up = fighter.m_angle / 2, math.sqrt(0.5)
            place = np.linalg.inv(self.m_world) @ place_matrix(
                sword.m_place, (0, math.sin(half), 0, math.cos(half)),
                (fighter.m_moves.m_size,) * 3) @ place_matrix(
                    (0, 0, 0), (-up, 0, 0, up))
        else:
            return
        if sword.m_both:
            self._hang(worlds, SWORDS[27][0], place)
            self._hang(worlds, OTHER[0], worlds[self.m_names[LEFT]])
            return
        for batch in self.m_actor.m_batches:
            if batch['name'] == sword.m_blade:
                worlds[batch['node']] = place

    def _place_staff(self, fighter, worlds):
        """0x2D9900, 0x2D9EA0: on the back and the hip, or in the hand."""
        for name in STAFF:
            bone, place = staff(name, fighter.m_staff)
            self._hang(worlds, name, worlds[self.m_names[bone]] @ (
                self._matrix(place)))
        if fighter.m_fan:
            self._hang(worlds, FAN, worlds[self.m_names[HAND]])

    def _hang(self, worlds, name, place):
        for batch in self.m_actor.m_batches:
            if batch['name'] == name:
                worlds[batch['node']] = place

    def parts(self, headless=False):
        shown = self.m_shown | {hand['name'] for side, hand in (
            ('L', self.m_hands['L'][self.m_open[0]]),
            ('R', self.m_hands['R'][self.m_open[1]])) if (
                hand and side not in self.m_hands_off)}
        # All that hangs on the bone `RForearm` or `LForearm` (0x2F1104).
        shown = shown - {'Mesh%sArm' % side for side in self.m_hands_off}
        if self.m_flesh:                            # 0x35C370
            shown = shown | {'MeshFlesh'}
        if self.m_golden and GOLDEN in self.m_actor.names():
            shown = shown - {'MeshHair'} | {GOLDEN}
        if self.m_swords and OTHER[0] in self.m_swords:     # 0x361240
            shown = shown - {SWORDS[27][0]} | self.m_swords
        if self.m_skeleton.m_tail is not None:      # 0x2EDEF0
            shown = shown - {'MeshTailA'} | {'MeshTailB'}
        if headless:
            return shown.difference(ON_HEAD)
        return shown | {self.m_face}

    def draw(self, shown, matrix, light):
        """All of `shown`; `light` is where that goes in the world."""
        actor = self.m_actor
        actor.bend(shown)
        for batch in actor.m_batches:
            if batch['name'] in shown:
                world = self.m_world
                if 'bones' not in batch:
                    world = world @ actor.m_worlds[batch['node']]
                falls = np.dot(light, world[:3, :3])
                self.m_renderer.draw(
                    batch, matrix @ world, self.m_tint, 'lit', 0.5,
                    light=falls / (np.linalg.norm(falls) or 1.0))

    def draw_piece(self, name, matrix, world, light):
        """A part that came off, somewhere else."""
        falls = np.dot(light, world[:3, :3])
        for batch in self.m_actor.m_batches:
            if batch['name'] == name:
                self.m_renderer.draw(
                    batch, matrix @ world, self.m_tint, 'lit', 0.5,
                    light=falls / (np.linalg.norm(falls) or 1.0))


class c_bystander_body:
    """The model of somebody who watches, and its motions."""
    LARGE = 30.0                                # more than any of them

    def __init__(self, renderer, files, name, suffix=''):
        motions = parse_motions(files[name + '.pmt'])['motions']
        name += suffix
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'model.pix'       # it wants a file
            path.write_bytes(files[name + '.pix'])
            document = build_gltf(
                parse_model(files[name + '.mdl']), motions=motions,
                texture_path=path, clamp_skin_weights=True)
        self.m_renderer = renderer
        self.m_actor = c_actor(renderer, document.to_document())
        self.m_lasts = {motion['name'].removesuffix('.mot'): motion[
            'duration'] + 1 / 60 for motion in motions}

    @staticmethod
    def in_sight(matrix, place):
        """Whether somebody of this size could be in the picture."""
        x, y, _z, w = matrix @ (*place, 1.0)
        edge = w + 2 * c_bystander_body.LARGE
        return w > -c_bystander_body.LARGE and abs(x) < edge and abs(y) < edge

    def draw(self, matrix, one, tint):
        if one.m_within is not None:
            matrix = matrix @ one.m_within
        if one.m_shown <= 0 or not self.in_sight(matrix, one.m_position):
            return
        lasts = self.m_lasts.get(one.m_motion, 0)
        self.m_actor.pose(one.m_motion, one.m_seconds % lasts if (
            lasts) else 0.0)
        self.m_actor.bend(None)
        world = matrix @ place_matrix(
            one.m_position, one.m_rotation, (one.SIZE,) * 3)
        tint = *tint[:3], one.m_shown
        for batch in self.m_actor.m_batches:
            self.m_renderer.draw(batch, world if 'bones' in batch else (
                world @ self.m_actor.m_worlds[batch['node']]),
                tint, 'front', 0.5 * one.m_shown)


class c_breaks:
    """What breaks on the stage: the old half goes, and its pieces fly.

    Batches of the stage carry `(node, half)` as their part.
    """

    def __init__(self, scene, document, stage):
        self.m_nodes = scene['nodes']
        self.m_preview = c_stage_break_preview(scene, document, stage)
        self.m_whose, self.m_meshes, self.m_crates = {}, {}, {}
        self.m_now = self.m_gone = None
        self.m_sprays, self.m_spray = {}, next((
            index for index, mesh in enumerate(document['meshes'])
            if mesh.get('name') == SPRAY), None)
        for index, node in enumerate(self.m_nodes):
            if CRATE.match(node['name'] or ''):
                self.m_crates[index] = node['name']
                self.m_whose[index] = index, 'crate'
            control = node.get('state_control')
            if control:
                for half in ('primary_node', 'secondary_node'):
                    if control[half] is not None:
                        self.m_whose[control[half]] = index, half

    def gone(self, broken, crates=()):
        """The halves and crates that are not there now."""
        now = frozenset(broken), frozenset(crates)
        if now == self.m_now:
            return self.m_gone
        gone = set()
        for root, (node, half) in self.m_whose.items():
            if half == 'crate' and self.m_crates[root] not in crates or (
                    half != 'crate' and (half == 'primary_node') == (
                        node in broken)):
                gone.update(self.m_whose[one] for one in self._under(root)
                            if one in self.m_whose)
        self.m_now, self.m_gone = now, gone
        return gone

    def _under(self, root):
        waiting = [root]
        while waiting:
            node = waiting.pop()
            yield node
            waiting += self.m_nodes[node]['children']

    def start(self, struck, worlds):
        """Returns the smoke of what was struck in this frame."""
        puffs = []
        for number, (node, spot, toward, power) in enumerate(struck):
            report = self.m_preview.start_break(
                node, worlds, hit=spot, seed=node + number, direction=toward,
                power=power)
            puffs += report.get('particles', ())
        return puffs

    def shake(self, nodes, worlds):
        for node in nodes:
            self.m_preview.start_hit(node, worlds)

    def shifts(self):
        """How far a half that shakes is moved now."""
        moved = self.m_preview.shifts()
        if not moved:
            return {}
        return {whose: place_matrix(moved[node])
                for root, whose in self.m_whose.items()
                for node in self._under(root) if node in moved}

    def step(self):
        self.m_preview.update()
        self.m_sprays = {piece['key']: self.m_sprays.get(piece['key'], -1) + 1
                         for piece in self.m_preview.draws()
                         if piece['mesh'] == self.m_spray}

    def draw(self, actor, matrix):
        """The pieces that fly."""
        for piece in self.m_preview.draws():
            if piece['mesh'] not in self.m_meshes:
                self.m_meshes[piece['mesh']] = actor.mesh(piece['mesh'])
            shift = sprayed(self.m_sprays[piece['key']]) if (
                piece['key'] in self.m_sprays) else (0, 0)
            for batch in self.m_meshes[piece['mesh']]:
                actor.m_renderer.draw(
                    batch, matrix @ piece['matrix'],
                    (1, 1, 1, piece['alpha']), shift=shift, limit=0.5 if (
                        piece['alpha'] >= 1) else 0.0,
                    **({} if piece['alpha'] >= 1 else {'how': 'clear'}))


class c_fight_view:
    """The models of a match; `picture` draws it as it is now."""

    def __init__(self, files, fight, colors='ab', scale=1):
        self.m_fight, self.m_falls = fight, AHEAD   # the match, and its light
        self.m_renderer = render = c_renderer(scale)
        self.m_grounds = [self._ground(files, area) for area in range(
            len(fight.m_grounds))]
        self.m_copied = {}                  # the pieces of `m_copies`
        self._show(fight.m_area)
        self.m_bodies = [
            c_body(render, files, number, skeleton,
                   color if fighter_file(number) + color + '.mdl' in files
                   else 'a')
            for number, skeleton, color in zip_longest(
                fight.m_numbers, fight.m_skeletons, colors[:len(
                    fight.m_numbers)], fillvalue='a')]
        self.m_balls = {(number, kind): self._ball(files, number, kind)
                        for number in set(fight.m_numbers)
                        for kind in {None, THROWERS.get(number)}}
        self.m_dark = self._model(files, arika_shadow.MODEL).m_batches if (
            arika_shadow.MODEL + '.mdl' in files) else ()
        self.m_fires, self.m_auras = (), {}
        if arika_aura.MODEL + '.mdl' in files:      # a picture, and where
            fire = self._model(files, arika_aura.MODEL)
            self.m_fires = [
                (batch, fire.m_worlds[batch['node']])
                for batch in fire.m_batches
                if batch['name'] == arika_aura.MESH]
        self.m_beams = []
        if LOOK + '.mdl' in files:
            self.m_beams = [self._model(files, LOOK) for _each in range(4)]
            for number in fight.m_numbers:
                self.m_balls[number, 'beam'] = self.m_beams[0]
        self.m_shots = {name: self._model(files, shot_model(name))
                        for number, skills in zip(
                            fight.m_numbers, fight.m_skills)
                        for name in shot_models(
                            number, skills.m_shared, skills.m_own)}
        self.m_extras = {
            (index, batch['name']): batch
            for index, names in enumerate({
                RING: LAST_MODELS, 3: ((EDGE_MODEL,),)}.get(
                    fight.m_stage, ()))
            for name in names
            if name + '.mdl' in files
            for batch in self._model(files, name).m_batches}
        self.m_streaks = [
            self._streak(files) if fighter.m_sword is not None and (
                STREAK in files) else None for fighter in fight.m_fighters]
        self.m_flashes = c_flashes(files)
        self.m_lights = {
            (name, batch['name']): batch for name in (MODEL, *{
                puff_look(one) for one in PUFFS}, *(
                name + 'z' for name in {*GLOWS, *(
                    flare for number, skills in zip(
                        fight.m_numbers, fight.m_skills)
                    for flare in flares(
                        number, skills.m_shared, skills.m_own))}))
            if name + '.mdl' in files
            for batch in self._model(files, name).m_batches}
        self.m_squares = self._squares(files)
        self.m_eyes, self.m_seen = c_eyes(), fight.camera()
        self.m_bystanders = [
            (one, c_bystander_body(render, files, one.FILE, one.SUFFIX))
            for one in fight.m_bystanders if all(
                one.FILE + end in files for end in (
                    one.SUFFIX + '.mdl', one.SUFFIX + '.pix', '.pmt'))]
        self.restart()

    def _ground(self, files, area):
        """What is drawn of one area of the stage."""
        fight, render = self.m_fight, self.m_renderer
        ground, looks = stage_files(
            fight.m_stage, AREAS.get(fight.m_stage, 'a')[area])
        scene = parse_stg(files[ground + '.stg'])
        if fight.m_stage == RUIN:
            scene = layouts(scene)[area]
        document, _report = build_stage_gltf(
            Path(ground + '.stg'), scene=scene,
            model_data=files[looks + '.mdl'], texture_data=files[
                looks + '.pix'])
        document, breaks = document.to_document(), None
        document['scenes'], document['scene'] = document['scenes'][:1], 0
        if fight.m_planet is None:
            breaks = c_breaks(scene, document, '%02d' % fight.m_stage)
        rises = scene.get('parts', {})
        whose = self._part(document) if fight.m_planet is not None else (
            self._piece(document, breaks.m_whose, {
                RING: COME_AND_GO, 3: ('_1ksea',),
                RUIN: {*rises.values(), *flows(scene)}}.get(
                    fight.m_stage, ())))
        stage = c_actor(render, document, True, whose)
        # The same in smaller pieces, for where something fades.
        last, groups = self._groups(
            document, fight.m_grounds[area][0].groups())
        apart = {}
        for batch in c_actor(render, document, True, lambda index: (
                whose(index), last.get(index))).m_batches:
            piece, group = batch['part']
            apart.setdefault((
                batch['name'], batch['picture'], piece,
                batch['both']), {})[group] = batch
        colors = STAGE_CLASS_RGB['CStage%02d' % fight.m_stage]
        sky = [value / 255 for value in colors[area]]
        return (stage, breaks, groups, apart, sky,
                c_sight(fight.m_grounds[area][0]), rises,
                {whose(index): part for index, part in rises.items()})

    def _show(self, area):
        self.m_area = area
        (self.m_stage, self.m_breaks, self.m_groups, self.m_apart,
         self.m_sky, self.m_sight, self.m_rises,
         self.m_lifted) = self.m_grounds[area]

    @staticmethod
    def _piece(document, breaks, names):
        """Which pieces of the stage come and go, some by their name.

        What is inside of a half that breaks goes with it.
        """
        nodes, whose = document['nodes'], {}

        def mark(index, name):
            name = nodes[index].get('name') if nodes[index].get(
                'name') in names else name
            name = breaks.get(index, name)
            whose[index] = name
            for child in nodes[index].get('children', ()):
                mark(child, name)
        for root in document['scenes'][0]['nodes']:
            mark(root, None)
        return whose.get

    def _draw_copies(self, matrix, tint):
        """Lightning, water and smoke that are in several places."""
        for one in self.m_fight.m_copies:
            facing = self._facing() if one.FACES else np.eye(4)
            for name, place, turn, size, shift in one.shown():
                key = self.m_area, name
                if key not in self.m_copied:
                    meshes = self.m_stage.m_document['meshes']
                    found = [index for index, mesh in enumerate(meshes)
                             if mesh['name'] == name]
                    # The stages of the arcade disc have fewer pieces.
                    self.m_copied[key] = self.m_stage.mesh(
                        found[0]) if found else ()
                world = matrix @ place_matrix(place, turn, size) @ facing
                for batch in self.m_copied[key]:
                    self.m_renderer.draw(
                        batch, world, tint, 'solid', 0.5, shift)

    def _draw_last(self, matrix, last):
        """What only the two scenes of the last match have."""
        which = int(last is self.m_fight.m_finale)
        for mesh in last.m_meshes:
            batch = self.m_extras.get((which, mesh.m_name))
            if batch is None or not mesh.m_shown or not all(mesh.m_size):
                continue
            at = place_matrix(mesh.m_place, mesh.m_turn, mesh.m_size)
            if mesh.m_on is not None:
                body = self.m_bodies[mesh.m_on]
                at = body.m_world @ body.m_actor.m_worlds[
                    body.m_names['Chest']] @ at
            self.m_renderer.draw(batch, matrix @ at, (1, 1, 1, 1),
                                 mesh.m_how, 0.0)
        for blast in last.m_blasts:
            for batch in self.m_balls[self.m_fight.m_numbers[1],
                                      None].m_batches:
                self.m_renderer.draw(batch, matrix @ place_matrix(
                    blast.m_place), (1, 1, 1, 1), 'light', 0.0)

    def _ball(self, files, number, kind):
        return self._model(files, look(number, kind))

    def _model(self, files, name):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'model.pix'
            path.write_bytes(files[name + '.pix'])
            document = build_gltf(parse_model(files[name + '.mdl']),
                                  texture_path=path)
        return c_actor(self.m_renderer, document.to_document())

    def _squares(self, files):
        """What the effects of the arcade disc copy: each a picture."""
        out, pictures = {}, {
            name.rsplit('/', 1)[-1][:-4]: data for name, data in files.items()
            if name.startswith('eff/') and name.endswith('.pix')}
        for data in files.values():
            if data[:4] != arcade.MAGIC:
                continue
            for index, one in enumerate(arcade.parse_effect(data).elements):
                picture = pictures.get(one.picture)
                if picture is None:
                    continue
                part = container(picture)['chunks'][0]
                width, height, pixels = tim2_rgba(picture[
                    part['offset'] + 32:part['offset'] + part['size']])
                corners = np.array(one.corners)
                out[arcade_name(data, index)] = self.m_renderer.batch(
                    corners[:, :3], corners[:, 3:] / one.cells,
                    np.ones((4, 4)), np.array((0, 1, 2, 2, 1, 3)),
                    self.m_renderer.texture(Image.frombytes(
                        'RGBA', (width, height), bytes(pixels))))
        return out

    def _streak(self, files):
        """0x2EC280: a band of 21 edges, clear at its old end."""
        chunk = files[STREAK]
        part = container(chunk)['chunks'][0]
        width, height, pixels = tim2_rgba(chunk[
            part['offset'] + 32:part['offset'] + part['size']])
        # Nothing to the left, where the picture would begin again.
        picture = Image.new('RGBA', (2 * width, height))
        picture.paste(Image.frombytes(
            'RGBA', (width, height), bytes(pixels)), (width, 0))
        uvs = np.array([(0.5 + edge / PIECES / 2, side) for edge in range(
            PIECES) for side in (1.0, 0.0)])
        ids = np.array([corner + 2 * edge for edge in range(PIECES - 1)
                        for corner in (0, 1, 2, 2, 1, 3)])
        colors = np.ones((2 * PIECES, 4))
        batch = self.m_renderer.batch(
            np.zeros((2 * PIECES, 3)), uvs, colors, ids,
            self.m_renderer.texture(picture))
        batch.update(uvs=uvs, colors=colors)
        return batch

    def _draw_streaks(self, matrix):
        """Its light adds to what is behind it: mode 2 at `+0x1CC`."""
        for batch, fighter in zip(self.m_streaks, self.m_fight.m_fighters):
            streak = batch and fighter.m_sword.m_streak
            if streak and streak.seen() and fighter.visible():
                self.m_renderer.write(batch, np.array(
                    streak.edges()).reshape(-1, 3))
                self.m_renderer.draw(batch, matrix, (
                    *fighter.m_sword.m_color, streak.m_strength / FULL),
                    'light', 0.0)

    @staticmethod
    def _aimed(matrix, one):
        """Along its flight: turned about, then up or down."""
        half, lean = one.m_yaw / 2, 0.0 if getattr(
            one, 'm_lies', False) else one.m_pitch / 2
        return matrix @ place_matrix(one.m_place, (
            0, math.sin(half), 0, math.cos(half))) @ place_matrix(
            (0, 0, 0), (math.sin(lean), 0, 0, math.cos(lean)))

    def _facing(self):
        """Turned toward the camera."""
        eye, target = map(np.asarray, self.m_seen[:2])
        back = eye - target
        back = back / (np.linalg.norm(back) or 1.0)
        right = np.cross((0.0, 1.0, 0.0), back)
        right /= np.linalg.norm(right) or 1.0
        facing = np.eye(4)
        facing[:3, :3] = np.stack((right, np.cross(back, right), back), 1)
        return facing

    def _draw_flashes(self, matrix):
        """The effects of hits and dust (0x38F490)."""
        facing = self._facing()
        for place, copy, model in self.m_flashes.copies():
            batch = self.m_lights.get((model, copy.name)) or (
                self.m_squares.get(copy.name))
            if batch is None:
                continue
            at, size = place @ copy.matrix, np.linalg.norm(place[:3, 0])
            if copy.faces:
                wide = np.linalg.norm(copy.matrix[:3, :3], axis=0)
                at = place_matrix(at[:3, 3]) @ facing @ np.diag(
                    (*(size * wide), 1.0))
            self.m_renderer.draw(
                batch, matrix @ at @ np.diag((*copy.size, 1.0)),
                np.clip(copy.tint, 0, 1), MIXED[
                    copy.mode, copy.hides], 0.0, copy.cell)

    def _draw_launch(self, place, batch, flash):
        """0x2B7430: one part of the light where a shot began."""
        pose = flash.seen(batch['name']) if batch['name'].startswith(
            ('Fi', 'Fl')) else None
        if pose is None or pose[3] <= 0:
            return
        where, (axis, turn), size, clear = pose
        spin = [0.0, 0.0, 0.0, math.cos(turn / 2)]
        spin[axis] = math.sin(turn / 2)
        place = place @ place_matrix(where, spin, size)
        one = batch, place, (1, 1, 1, clear), flash.m_way, 0.0
        if isinstance(flash, c_drilled):            # before its beam
            self.m_clear.append((float(place[3, 3]) + 0.1, one))
        else:
            self.m_renderer.draw(*one)

    def _draw_beams(self, matrix):
        """0x3B2CB0: the head, and a body that bends with the joints."""
        flying = self.m_fight.m_blasts.m_beams
        for shot in flying:
            if isinstance(shot, c_whip):
                self._draw_whip(matrix, shot)
            elif not isinstance(shot, c_beam):
                self._draw_shot(matrix, shot)
        for beam, actor in zip((one for one in flying if isinstance(
                one, c_beam)), self.m_beams):
            head, joints = beam.joints()
            named = {node.get('name'): index for index, node in enumerate(
                actor.m_document['nodes'])}
            actor.pose()
            for letter, joint in zip(JOINTS, joints):
                actor.m_worlds[named['Body' + letter]] = joint
            for name in ('BdAA', 'BdAB', 'BodyRoot'):
                actor.m_worlds[named[name]] = joints[0]
            actor.m_worlds[named['Head']] = head
            actor.bend(None)
            for batch in actor.m_batches:
                if batch['name'].startswith('Fi'):
                    continue
                place = matrix if 'bones' in batch else matrix @ head
                self.m_renderer.draw(batch, place, (1, 1, 1, 1), 'light', 0.0)

    def _draw_whip(self, matrix, whip):
        """0x3CF100: bent along its joints."""
        if whip.m_most is None:
            self._draw_gathering(matrix, whip)
        if whip.m_most is None or whip.m_wide <= 1e-3:
            return
        actor, bones = self.m_shots[whip.m_look], whip.bones()
        for index, node in enumerate(actor.m_document['nodes']):
            if node.get('name') in bones:
                actor.m_worlds[index] = bones[node['name']]
        actor.bend(None)
        for batch in actor.m_batches:
            if not batch['name'].startswith('Fi'):
                self.m_renderer.draw(
                    batch, matrix if 'bones' in batch else matrix @ (
                        actor.m_worlds[batch['node']]),
                    (1, 1, 1, 1), way(whip, batch['name']), 0.0)

    def _draw_gathering(self, matrix, whip):
        """0x32AF70: it beats at the hand while the whip is charged."""
        actor, owner = self.m_shots[whip.m_look], whip.m_owner
        place = matrix @ place_matrix(
            owner.reach(owner, 'RHand', (2.0, 0.0, 0.5)), scale=(
                0.5 + 0.1 * math.sin(math.pi / 5 * whip.m_age),) * 3)
        for batch in actor.m_batches:
            if batch['name'].startswith('Fi'):
                self.m_renderer.draw(batch, place, (1, 1, 1, 1), 'light', 0.0)

    def _draw_shot(self, matrix, shot):
        if shot.m_place is None or shot.m_look is None:
            return
        actor = self.m_shots[shot.m_look]
        spin = np.radians(shot.m_spin) * shot.m_age / 2
        half = float(np.linalg.norm(spin))
        axis = spin / half if half else spin
        place = self._aimed(matrix, shot) @ place_matrix(
            (0, 0, 0), (*(axis * math.sin(half)), math.cos(half)),
            shot.m_size)
        carried = getattr(shot, 'm_carries', None)  # 0x3C0110
        if carried is not None:
            name, *lies = carried
            self.m_bodies[self.m_fight.m_fighters.index(
                shot.m_owner)].draw_piece(name, matrix, self._aimed(
                    np.eye(4), shot) @ np.diag((*shot.m_size, 1.0)) @ (
                        place_matrix(*lies)), self.m_falls)
        if getattr(shot, 'UPRIGHT', False):         # ahead becomes up
            place = place @ place_matrix((0, 0, 0), (
                -math.sqrt(0.5), 0, 0, math.sqrt(0.5)))
        for batch in actor.m_batches:
            if not shot.shows(batch['name']):
                continue
            for ahead, turn, size, clear, (*tint, strong), how in layers(
                    shot, batch['name']):
                up, ahead = ahead if isinstance(ahead, tuple) else (0, ahead)
                part = place_matrix((0, 0, 0), (
                    0, 0, math.sin(turn / 2), math.cos(turn / 2)), size)
                self._draw_part(matrix, place @ place_matrix(
                    (0, up, ahead)) @ actor.m_worlds[batch['node']] @ part,
                    batch, (*tint, strong * clear * max(0.0, shot.m_shown)),
                    how, further(shot, batch['name']))

    def _draw_part(self, matrix, world, batch, color, how='light', more=0.0):
        if batch['name'].startswith('Bl'):          # always seen from ahead
            middle = np.linalg.solve(matrix, world)
            world = matrix @ place_matrix(middle[:3, 3]) @ self._facing() @ (
                np.diag((*np.linalg.norm(middle[:3, :3], axis=0), 1.0)))
        if how == HIDES or how == HIDES_LESS and not more and (
                color[3] >= 1 and self.m_renderer.is_full(batch)):
            self.m_renderer.draw(batch, world, color, HIDES, 0.0)
        else:                                       # the depth is in `w`
            self.m_clear.append((float(world[3, 3]) + more, (
                batch, world, color, how, 0.0)))

    def _draw_clear(self):
        """0x19C6B0: what is further away comes first."""
        for _far, one in sorted(self.m_clear, key=lambda one: -one[0]):
            self.m_renderer.draw(*one)
        self.m_clear = []

    def _draw_blasts(self, matrix):
        """The blasts, and the flashes at the hands that threw them."""
        for blast in self.m_fight.m_blasts.m_blasts:
            ball = self.m_balls[blast.m_number, blast.m_kind]
            spin = OWN_SPIN.get(blast.m_number, SPIN) * blast.m_age / 2
            core = self._aimed(matrix, blast) @ place_matrix(
                (0, 0, 4.0 if blast.m_number == 10 else 0),
                (0, 0, math.sin(spin), math.cos(spin)),
                (1, 1, 1 + SWELL * (blast.m_age % SWELLS)))
            color = 1, 1, 1, max(0.0, blast.m_shown)
            for batch in ball.m_batches:
                if not batch['name'].startswith('Fi'):
                    self.m_renderer.draw(batch, core @ ball.m_worlds[
                        batch['node']], color, blast.way(batch['name']), 0.0)
        self._draw_beams(matrix)
        flashes = self.m_fight.m_blasts.m_flashes
        discs = [one for one in flashes if isinstance(one, c_drilled)]
        self._draw_flares(matrix, discs)
        self._draw_clear()
        self._draw_flares(matrix, [
            one for one in flashes if one not in discs])

    def _draw_flares(self, matrix, flashes):
        """The light at the hands that threw them."""
        for flash in flashes:
            ball = self.m_shots.get(flash.m_look) or self.m_balls.get(
                (flash.m_number, flash.m_kind))
            if ball is None:                        # only its effects
                continue
            place = self._aimed(matrix, flash)
            for batch in ball.m_batches:
                if isinstance(flash, (c_drilled, c_launch)):
                    self._draw_launch(place, batch, flash)
                elif batch['name'].startswith('Fi'):
                    ahead, turn, size = flash.part(batch['name'])
                    self.m_renderer.draw(batch, place @ place_matrix(
                        (0, 0, ahead), (0, 0, math.sin(turn / 2),
                                        math.cos(turn / 2)), size),
                        (1, 1, 1, flash.m_shown), flash.m_way, 0.0)

    @staticmethod
    def _part(document):
        """Which part of the planet a node belongs to."""
        nodes = document['nodes']
        names = [node.get('name') for node in nodes]
        parents = {child: index for index, node in enumerate(nodes)
                   for child in node.get('children', ())}
        return lambda index: part_of(names, parents, index)

    @staticmethod
    def _groups(document, wanted):
        """What fades together: the groups above each node, for some of them.

        Returns the last such group of a node, and all above each group.
        """
        nodes, last, above = document['nodes'], {}, {None: ()}
        waiting = [(index, None) for index in document['scenes'][0]['nodes']]
        while waiting:
            index, group = waiting.pop()
            if index in wanted:
                above[index] = *above[group], index
                group = index
            last[index] = group
            waiting += [(child, group) for child in nodes[index].get(
                'children', ())]
        return last, above

    def restart(self):
        self.m_eyes.reset()
        self.m_flashes.clear()
        self.m_sight.clear()
        for body in self.m_bodies:
            body.restart()
        self.m_auras, self.m_clear = {}, []
        self.step()

    def step(self):
        """After each frame of the match: the poses flow along."""
        if self.m_fight.m_area != self.m_area:
            self._show(self.m_fight.m_area)
        self.m_falls = follow(self.m_falls, *self.m_fight.camera()[:2])
        for body, fighter in zip(self.m_bodies, self.m_fight.m_fighters):
            if not fighter.m_absent:
                body.step(fighter)
        self._burn()
        self.m_flashes.step(
            self.m_fight.m_fighters, self.m_fight.m_blasts.m_sparks)
        fight = self.m_fight
        if fight.m_planet is None and fight.scene() is None and (
                fight.m_leaves is None):
            self.m_sight.step(fight.camera(), [
                one.m_position for one in fight.pair()])
        else:
            self.m_sight.clear()
        if self.m_breaks is not None:
            self.m_breaks.step()
            worlds, lifts = self.m_stage.m_worlds, self.m_fight.lifts()
            if lifts:
                worlds = {index: lifts[self.m_rises[index]] @ world if (
                    self.m_rises.get(index) in lifts) else world
                    for index, world in worlds.items()}
            self.m_breaks.shake(self.m_fight.shaken(), worlds)
            struck = self.m_fight.struck()
            if struck:
                self.m_flashes.smoke(self.m_fight.m_stage, self.m_breaks.start(
                    struck, worlds))

    def _burn(self):
        """The flames of who is a Super Saiyan, or has more power."""
        for index, fighter in enumerate(self.m_fight.m_fighters):
            bones = arika_aura.SUPER if fighter.m_super_form else (
                arika_aura.STRONG if any(fighter.m_boosts) else None)
            aura = self.m_auras.get(index)
            if bones is None:
                self.m_auras.pop(index, None)
            elif aura is None or aura.m_bones is not bones:
                self.m_auras[index] = arika_aura.c_aura(
                    bones, fighter.m_moves.m_size)
            else:
                aura.step()

    def _draw_shadows(self, matrix):
        fight = self.m_fight
        for body, fighter in zip(self.m_bodies, fight.m_fighters):
            if self.m_dark and fighter.visible():
                place = arika_shadow.shadow(
                    body.bone(arika_shadow.BONE), fighter.m_moves.m_number,
                    fight.m_walls.floor)
                if place is not None:
                    for batch in self.m_dark:
                        self.m_renderer.draw(
                            batch, matrix @ place, arika_shadow.COLOR,
                            'clear', 0.0)

    def _draw_auras(self, matrix, eyes):
        eye, _target, roll, _view = self.m_seen
        for index, aura in self.m_auras.items():
            fighter = self.m_fight.m_fighters[index]
            if index == eyes or not fighter.visible():
                continue
            for place, color in aura.draw(
                    self.m_bodies[index].bone, eye, roll):
                for batch, lies in self.m_fires:
                    self.m_renderer.draw(
                        batch, matrix @ place @ lies, color, 'light', 0.0)

    def picture(self, camera=None, eyes=None):
        """RGBA bytes, from a camera, a fighter's eyes, or as in the game."""
        render, fight = self.m_renderer, self.m_fight
        heads = [None if fighter.m_absent else body.place(fighter)
                 for body, fighter in zip(self.m_bodies, fight.m_fighters)]
        if eyes is not None:
            camera = self.m_eyes.camera(fight.m_fighters[eyes], heads[eyes])
        self.m_seen = camera or fight.camera()
        matrix = camera_matrix(*self.m_seen)
        parts = fight.m_planet.parts() if fight.m_planet else {}
        last = fight.last_scene() or fight.m_leaves
        gone = set(last.m_gone if last is not None else ())
        if self.m_breaks is not None:
            gone |= self.m_breaks.gone(
                last.m_broken if hasattr(last, 'm_broken') else (
                    fight.m_broken), fight.m_walls.m_crates)
            parts, lifts = dict(self.m_breaks.shifts()), fight.lifts()
            for piece, name in self.m_lifted.items() if lifts else ():
                if name in lifts:
                    parts[piece] = lifts[name] @ parts.get(piece, np.eye(4))
        faint, light, ruins = [], fight.light(), fight.m_stage == RUIN
        tint = light, light, light, 1.0
        seen = {} if camera is not None else self.m_sight.m_seen
        much = {group: min((seen[one] for one in above if one in seen),
                           default=1.0)
                for group, above in self.m_groups.items()} if seen else {}
        fading = {group for group, part in much.items() if part < 1}
        spin = sky_turn(fight.m_stage, fight.m_age)
        spin = None if spin is None else place_matrix((0, 0, 0), spin)
        for batch in self.m_stage.m_batches:
            piece = batch['part']
            if piece in gone:
                continue
            place = parts.get(piece)
            place = matrix if place is None else matrix @ place
            shift = flow(piece, fight.m_age) if ruins else moved(
                batch['name'], fight.m_age)
            if spin is not None and batch['name'] == SKY:
                place = place @ spin
            apart = self.m_apart[batch['name'], batch['picture'], piece,
                                 batch['both']] if fading else {}
            if fading.isdisjoint(apart):
                render.draw(batch, place, tint, 'front', 0.5, shift)
                continue
            for group, one in apart.items():
                if group in fading:
                    faint.append((one, place, much[group]))
                else:
                    render.draw(one, place, tint, 'front', 0.5, shift)
        self._draw_copies(matrix, tint)
        for one, body in self.m_bystanders:
            if one.AREA == self.m_area:
                body.draw(matrix, one, tint)
        if self.m_breaks is not None:
            self.m_breaks.draw(self.m_stage, matrix)
        if fight.m_leaves is not None:          # 0x23FC20: with the stage
            self._draw_last(matrix, fight.m_leaves)
        self._draw_shadows(matrix)
        for index, body in enumerate(self.m_bodies):
            if not fight.m_fighters[index].visible():
                continue
            body.express(fight.m_faces[index].m_shows)
            shown = body.parts(index == eyes)
            body.draw(shown, matrix, self.m_falls)
            if index != eyes:
                one = fight.m_fighters[index]
                body.m_outline.draw(
                    shown, matrix, body.m_world, self.m_seen[0],
                    one.m_position, one.m_moves.m_size, body.m_line)
        if last is not None and last is not fight.m_leaves:
            self._draw_last(matrix, last)
        for fighter in fight.m_fighters:
            for cloud in fighter.m_clouds:
                self._draw_shot(matrix, cloud)
            if fighter.m_worn is not None:
                self._draw_shot(matrix, fighter.m_worn)
        self._draw_auras(matrix, eyes)
        self._draw_blasts(matrix)
        self._draw_streaks(matrix)
        self._draw_flashes(matrix)
        for batch, place, part in faint:
            if part > 0:
                render.draw(batch, place, (*tint[:3], part), 'clear front',
                            0.0)
        return render.finish([light * part for part in self.m_sky])
