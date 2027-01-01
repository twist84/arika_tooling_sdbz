"""Draws the 3D wish scene of `wish_stage.py` with WebGPU.

The stage, the dragon, the night sky, the balls and the fighter come from the
opened archive. Colours are blended as they are stored, like the console does.
The stage never moves, so its thousands of pieces become a few big ones.
"""
import base64
import io
import json
import math
import re
from pathlib import Path
import tempfile
import weakref

import numpy as np
from PIL import Image

from arika.fight import shade
from arika.editor import webgpu as arika_webgpu
from arika.motion.actions import resolve_hands, sample_hands
from arika.editor.animation_preview import c_animation_preview
from arika.fight.effects import ADDS
from arika.formats.face_bake import resolve_faces
from arika.formats.importing import c_gltf_reader
from arika.formats.models import (
    build_gltf, local_matrix, parse_model, parse_motions)
from arika.editor.stage_background import STAGE_CLASS_RGB
from arika.stage.stage_flows import MOVING, SKY, moved, sky_turn
from arika.formats.stages import build_stage_gltf, parse_stg
from arika.screens.wish_paths import c_jaw, c_paths
from arika.screens.wish_stage import (
    BURST, DRAGON_MOTIONS, FIGHTER_MOTIONS, NODES, OOLONG_MOTIONS, POSE_TIMES,
    RUSH)

STAGE, DRAGON = 'stg/s11/s11a', 'stg/sgmk36/sgmk36'
LIGHTS, NIGHT = 'stg/sgmk36/sgmk36eff', 'stg/sgmk43/sgmk43'
PATHS, LIPS = 'stg/s11/shen.pas', 'stg/s11/shen.ani'
POSES = 'ply/snr/snr.pmt'
BURST_FILE, RUSH_FILE = LIGHTS + '.ebz', 'eff/e00/e00099.ebz'
RUSH_MODEL = 'eff/e00/e00z'         # with all common effects; one is used
OOLONG, OOLONG_SIZE = 'stg/sgmk40/sgmk40', 0.4    # 0x29FF80
FILES = (STAGE + '.stg', STAGE + '.mdl', STAGE + '.pix', DRAGON + '.mdl',
         DRAGON + '.pix', DRAGON + '.pmt', LIGHTS + '.mdl', LIGHTS + '.pix',
         NIGHT + '.mdl', NIGHT + '.pix', PATHS, LIPS,
         POSES, BURST_FILE, RUSH_FILE, RUSH_MODEL + '.mdl',
         RUSH_MODEL + '.pix', OOLONG + '.mdl', OOLONG + '.pix', OOLONG + '.pmt')
WIDTH, HEIGHT, ASPECT = 512, 448, 4 / 3
NEAR, FAR = 0.5, 4000.0
GROUND = '_3flrall'
WISH = 11                           # the stage of the scene
# Parts of a stage that are seen from behind, too: leaves, flags and grass.
# Their meshes have the programs 6 and 8 (`research/NATIVE_VU_PROGRAMS.md`).
BOTH_SIDES = re.compile('_[0-9]AF')
GLOW = 'BLBF'                       # what lights up around each ball
FRAMES = 60.0
# Of each draw: how much the shader reads, and how far apart they are. So many
# are recorded together, and so many recordings kept.
THING, APART, TOGETHER, KEPT = 112, 256, 32, 256
ALONE = 90000                       # multiplications in one thread
SHADER = '''
struct Thing { matrix: mat4x4<f32>, color: vec4<f32>, limit: vec4<f32>,
 light: vec4<f32> };
@group(0) @binding(0) var<uniform> thing: Thing;
@group(0) @binding(1) var smooth_sampler: sampler;
@group(0) @binding(2) var picture: texture_2d<f32>;
struct Out {
 @builtin(position) position: vec4<f32>,
 @location(0) uv: vec2<f32>, @location(1) color: vec4<f32> };
@vertex fn vs(@location(0) position: vec3<f32>, @location(1) uv: vec2<f32>,
              @location(2) color: vec4<f32>) -> Out {
 var out: Out;
 out.position = thing.matrix * vec4(position, 1.0);
 out.uv = uv; out.color = color;
 return out;
}
@fragment fn fs(in: Out) -> @location(0) vec4<f32> {
 let color = in.color * textureSample(
  picture, smooth_sampler, in.uv + thing.limit.yz);
 if color.a < thing.limit.x { discard; }
 return color * thing.color;
}
// With light: instead of a color each corner has the way that it looks.
@vertex fn lit(@location(0) position: vec3<f32>, @location(1) uv: vec2<f32>,
               @location(2) way: vec4<f32>) -> Out {
 var out: Out;
 out.position = thing.matrix * vec4(position, 1.0);
 let length = max(length(way.xyz), 1e-6);
 out.color = vec4(max(0.0, -dot(way.xyz, thing.light.xyz) / length));
 out.uv = uv;
 return out;
}
@fragment fn tones(in: Out) -> @location(0) vec4<f32> {
 let color = textureSample(picture, smooth_sampler, in.uv + thing.limit.yz);
 if color.a < thing.limit.x { discard; }
 let column = floor(in.color.x * COLUMNS);
 let tone = select(select(LITTLE, FULL, column >= LIT), NONE, column < 1.0);
 return vec4(color.rgb * tone, color.a) * thing.color;
}
@fragment fn line(in: Out) -> @location(0) vec4<f32> {
 if (in.color.a * textureSample(picture, smooth_sampler, in.uv).a
  < thing.limit.x) { discard; }
 return thing.color;
}
''' + ''.join('const %s = %.6f;\n' % pair for pair in (
    ('COLUMNS', shade.COLUMNS), ('LIT', shade.LIT), ('NONE', shade.NONE),
    ('LITTLE', shade.LITTLE), ('FULL', shade.FULL)))


def camera_matrix(eye, target, roll, view):
    """World to clip space; the angles in degrees, `view` from top to bottom."""
    eye = np.asarray(eye, float)
    back = eye - np.asarray(target, float)
    back /= np.linalg.norm(back) or 1.0
    right = np.cross((0.0, 1.0, 0.0), back)
    right /= np.linalg.norm(right) or 1.0
    up = np.cross(back, right)
    c, s = math.cos(math.radians(roll)), math.sin(math.radians(roll))
    turn = np.eye(4)
    turn[:3, :3] = (c * right + s * up, c * up - s * right, back)
    turn[:3, 3] = -turn[:3, :3] @ eye
    lens = np.zeros((4, 4))
    lens[1, 1] = 1 / math.tan(math.radians(view) / 2)
    lens[0, 0] = lens[1, 1] / ASPECT
    lens[2, 2] = FAR / (NEAR - FAR)
    lens[2, 3], lens[3, 2] = FAR * NEAR / (NEAR - FAR), -1
    return lens @ turn


def product(one, two):
    """`one @ two` in pieces so small that numpy uses no other threads.

    Those would go on waiting for more, and hold up all that runs.
    """
    rows = max(1, ALONE // two.size)
    return np.concatenate([
        one[first:first + rows] @ two for first in range(0, len(one), rows)])


def place_matrix(position, rotation=(0, 0, 0, 1), scale=(1, 1, 1)):
    return np.array(local_matrix(dict(
        translation=position, rotation=rotation, scale=scale)), float)


def drift(name, age):
    """(turn, shift of the picture) of the sky and the water (0x29AB60)."""
    if name == SKY:
        return place_matrix((0, 0, 0), sky_turn(WISH, age)), (0, 0)
    return None, moved(name, age)


def flare(age):
    """(size, strength) of the glow around the balls (0x29C670)."""
    size, strength = 4.0, 64 / 255
    rising = True
    for frame in range(age):
        if frame < 40:
            size += 0.4
        elif frame < 80:
            size -= 0.65 if frame < 60 else 0.15
        elif rising:
            size += 0.15
            if size >= 7:
                size, rising = 7.0, False
        else:
            size -= 0.15
            if size <= 4:
                size, rising = 4.0, True
        if 30 <= frame < 41:
            strength = min(1.0, strength + 0.07490196)
        elif frame >= 41:
            strength = max(0.5, strength - 0.08333)
    return size, strength


PRIZE = 'BLAA'                      # the underpants, a flat picture
# Trunks wears one of three swords (0x2E6510), Cell's long tail (0x2EDEF0) and
# Buu's lump of flesh (0x35C370) are for special moves; the rest are effects.
OTHERS = {'MeshCaseB', 'MeshCaseC', 'MeshSwordB', 'MeshSwordC', 'BdAA', 'HdAA',
          'MeshTailB', 'MeshFlesh'}
# Gohan keeps one of his two on (0x3614C0, 0x360E20).
SWORDSMAN, SWORD = 27, 'MeshWeaponB'


def in_turn(names, seconds, first):
    """(motion, seconds into it) of one motion, or of one and then another."""
    if len(names) > 1 and seconds >= first:
        return names[1], seconds - first
    return names[0], seconds


def shown_parts(names, fighter=0):
    """A fighter's meshes without the hands and faces, which change.

    The weapons of the others come off (0x2D92B0, 0x2F1060) or have to be
    learned first (0x32B6A0).
    """
    return {name for name in names if not (
        name in OTHERS or 'Weapon' in name and (
            fighter, name) != (SWORDSMAN, SWORD) or
        name.startswith(('HeadTex', 'ShapeHead', 'MeshHead', 'MeshLHand',
                         'MeshRHand', 'MeshHairS')))}


class c_actor:
    """One model: its document, its meshes, and maybe its motions."""

    def __init__(self, renderer, document, flat=False, part=None, lit=False):
        """`part` tells of a node what must stay apart when `flat`.

        With `lit` the corners carry the way they look instead of a color.
        """
        self.m_lit = lit
        self.m_document, self.m_renderer = document, renderer
        self.m_part = part or (lambda _index: None)
        self.m_batches, self.m_worlds, self.m_skins = [], {}, []
        self.m_motions = {}
        for index, animation in enumerate(document.get('animations', ())):
            self.m_motions[animation['name'].removesuffix('.mot')] = index
        self.m_previews = {}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'model.gltf'
            path.write_text(json.dumps(document), encoding='utf-8')
            self.m_reader = c_gltf_reader(path)
            self._read(flat)

    def _array(self, index, kind='f4'):
        return self.m_reader.array(index).astype(kind)

    def _read(self, flat):
        document = self.m_document
        pictures = [self.m_renderer.texture(Image.open(io.BytesIO(
            base64.b64decode(document['images'][entry['source']]['uri']
                             .split(',', 1)[1]))))
            for entry in document.get('textures', ())]
        self.m_pictures = [None if picture < 0 else pictures[picture]
                           for picture in (
            material['pbrMetallicRoughness'].get(
                'baseColorTexture', {}).get('index', -1)
            for material in document['materials'])]
        self.pose()
        merged = {}
        for index in self.m_order:
            node = document['nodes'][index]
            if 'mesh' not in node:
                continue
            for part in document['meshes'][node['mesh']]['primitives']:
                if part.get('mode', 4) != 4:
                    continue
                names = part['attributes']
                positions = self._array(names['POSITION'])
                count = len(positions)
                uvs = self._array(names['TEXCOORD_0']) if (
                    'TEXCOORD_0' in names) else np.zeros((count, 2), 'f4')
                colors = self._array(names['COLOR_0']) if (
                    flat and 'COLOR_0' in names) else np.ones((count, 4), 'f4')
                if colors.shape[1] == 3:
                    colors = np.hstack((colors, np.ones((count, 1), 'f4')))
                if self.m_lit:
                    colors[:, :3] = self._array(names['NORMAL'])
                ids = self._array(part['indices'], 'u4').reshape(-1)
                material = document['materials'][part['material']]
                picture = material['pbrMetallicRoughness'].get(
                    'baseColorTexture', {}).get('index', -1)
                texture = pictures[picture] if picture >= 0 else None
                if flat:
                    world = self.m_worlds[index]
                    positions = positions @ world[:3, :3].T + world[:3, 3]
                    name = document['meshes'][node['mesh']]['name']
                    both = BOTH_SIDES.match(name) is not None
                    name = name if name == SKY or name in MOVING else ''
                    merged.setdefault(
                        (name, picture, self.m_part(index), both),
                        (texture, []))[1].append(
                            (positions, uvs, colors, ids))
                    continue
                batch = self.m_renderer.batch(
                    positions, uvs, colors, ids, texture)
                batch.update(node=index, name=document['meshes'][
                    node['mesh']]['name'], positions=positions, uvs=uvs,
                    colors=colors, ids=ids)
                if part.get('targets'):
                    batch.update(morph=self._array(
                        part['targets'][0]['POSITION']))
                    if self.m_lit:
                        batch.update(turns=self._array(
                            part['targets'][0]['NORMAL']))
                if 'skin' in node and 'JOINTS_0' in names:
                    skin = document['skins'][node['skin']]
                    batch.update(
                        joints=self._array(names['JOINTS_0'], 'i4'),
                        weights=self._array(names['WEIGHTS_0']),
                        bones=skin['joints'], binds=[
                            np.reshape(matrix, (4, 4)).T for matrix in
                            self.m_reader.accessor(
                                skin['inverseBindMatrices'])])
                self.m_batches.append(batch)
        for (name, picture, part, both), (
                texture, parts) in merged.items():
            starts = np.cumsum([0] + [len(part[0]) for part in parts])
            self.m_batches.append(self.m_renderer.batch(
                *(np.vstack([part[k] for part in parts]) for k in range(3)),
                np.concatenate([part[3] + start for part, start in zip(
                    parts, starts)]), texture))
            self.m_batches[-1].update(
                name=name, part=part, picture=picture, both=both)

    def mesh(self, index):
        """The batches of one mesh of the document, with its colors."""
        batches = []
        for part in self.m_document['meshes'][index]['primitives']:
            names = part['attributes']
            positions = self._array(names['POSITION'])
            count = len(positions)
            uvs = self._array(names['TEXCOORD_0']) if (
                'TEXCOORD_0' in names) else np.zeros((count, 2), 'f4')
            colors = self._array(names['COLOR_0']) if (
                'COLOR_0' in names) else np.ones((count, 4), 'f4')
            if colors.shape[1] == 3:
                colors = np.hstack((colors, np.ones((count, 1), 'f4')))
            batches.append(self.m_renderer.batch(
                positions, uvs, colors,
                self._array(part['indices'], 'u4').reshape(-1),
                self.m_pictures[part['material']]))
        return batches

    def names(self):
        return {batch['name'] for batch in self.m_batches}

    def pose(self, motion=None, seconds=0.0, turns=None):
        """Place the nodes as the motion has them at a time.

        `turns` are rotations by name that replace the motion's own.
        """
        nodes = self.m_document['nodes']
        if motion in self.m_motions:
            if motion not in self.m_previews:
                self.m_previews[motion] = c_animation_preview(
                    self.m_document, self.m_motions[motion])
            preview = self.m_previews[motion]
            length = preview.m_duration + 1 / FRAMES
            loops = motion.endswith('l')
            preview.seek(seconds % length if loops else seconds)
            nodes = preview.m_document['nodes']
        self.m_worlds, self.m_order = {}, []

        def walk(index, parent):
            node = nodes[index]
            world = self.m_worlds[index] = parent @ place_matrix(
                node.get('translation', (0, 0, 0)),
                (turns or {}).get(
                    node.get('name'), node.get('rotation', (0, 0, 0, 1))),
                node.get('scale', (1, 1, 1)))
            self.m_order.append(index)
            for child in node.get('children', ()):
                walk(child, world)
        document = self.m_document
        for root in document['scenes'][document.get('scene', 0)]['nodes']:
            walk(root, np.eye(4))

    def bend(self, shown):
        """Move the skinned meshes along with their bones."""
        for batch in self.m_batches:
            if 'bones' not in batch or shown and batch['name'] not in shown:
                continue
            if 'unbinds' not in batch:
                batch['unbinds'] = np.array(batch['binds'])
            bones = np.array([self.m_worlds[bone] for bone in batch[
                'bones']]) @ batch['unbinds']
            if 'shares' not in batch:               # it checks them, too
                arika_webgpu.skin_vertices(
                    batch['positions'], batch['joints'], batch['weights'],
                    bones)
                batch['shares'] = (batch['weights'] / batch['weights'].sum(
                    1, keepdims=True)).astype('f4')
                every = np.zeros((len(batch['joints']), len(bones)), 'f4')
                np.add.at(every, (np.arange(len(every))[:, None], batch[
                    'joints']), batch['shares'])
                batch['every'] = every
            # How each corner moves, which the line around it needs, too.
            batch['moves'] = product(batch['every'], bones[:, :3].astype(
                'f4').reshape(-1, 12)).reshape(-1, 3, 4)
            batch['moved'] = np.einsum(
                'nij,nj->ni', batch['moves'][:, :, :3], batch.get(
                    'bent', batch['positions'])) + batch['moves'][:, :, 3]
            if self.m_lit:
                batch['looks'] = np.einsum(
                    'nij,nj->ni', batch['moves'][:, :, :3], batch.get(
                        'turned', batch['colors'][:, :3]))
            self.m_renderer.write(batch, batch['moved'], batch.get('looks'))


class c_renderer:
    """The few WebGPU calls that the scene needs."""

    def __init__(self, scale=1):
        wgpu = self.m_wgpu = arika_webgpu.wgpu
        if wgpu is None:
            raise RuntimeError('this 3D view needs the wgpu package')
        adapter = wgpu.gpu.request_adapter_sync(
            power_preference='high-performance')
        self.m_device = device = adapter.request_device_sync()
        self.set_scale(scale)
        stages = wgpu.ShaderStage
        self.m_layout = device.create_bind_group_layout(entries=[
            dict(binding=0, visibility=stages.VERTEX | stages.FRAGMENT,
                 buffer=dict(type='uniform', has_dynamic_offset=True,
                             min_binding_size=THING)),
            dict(binding=1, visibility=stages.FRAGMENT,
                 sampler=dict(type='filtering')),
            dict(binding=2, visibility=stages.FRAGMENT, texture=dict(
                sample_type='float', view_dimension='2d',
                multisampled=False))])
        self.m_sampler = device.create_sampler(
            address_mode_u='repeat', address_mode_v='repeat',
            mag_filter='linear', min_filter='linear', mipmap_filter='linear',
            max_anisotropy=16)          # the far ground stays sharp
        shader = device.create_shader_module(code=SHADER)
        layout = device.create_pipeline_layout(
            bind_group_layouts=[self.m_layout])
        self.m_pipelines = {
            name: self._pipeline(shader, layout, *kind)
            for name, *kind in (
                ('solid', 'one-minus-src-alpha', True),
                ('front', 'one-minus-src-alpha', True, 'back'),
                ('lit', 'one-minus-src-alpha', True, 'back', 'less-equal',
                 'add', 'tones', 'lit'),
                ('line', 'one-minus-src-alpha', True, 'none', 'less-equal',
                 'add', 'line'),
                ('clear', 'one-minus-src-alpha', False),
                ('clear front', 'one-minus-src-alpha', False, 'back'),
                ('light', 'one', False),
                ('dark', 'one', False, 'none', 'less-equal',
                 'reverse-subtract'),
                # Effects are not hidden by anything (+0x1CE is 0, not 3).
                ('over', 'one', False, 'none', 'always'),
                ('clear over', 'one-minus-src-alpha', False, 'none',
                 'always'),
                ('dark over', 'one', False, 'none', 'always',
                 'reverse-subtract'))}
        self.m_full = weakref.WeakSet()             # pictures without holes
        self.m_white = self.texture(Image.new('RGBA', (1, 1), 'white'))
        self.m_draws, self.m_things, self.m_room = [], None, 0
        self.m_groups, self.m_recorded, self.m_changed = {}, {}, {}

    def set_scale(self, scale):
        """How many times the size of the console's picture."""
        usage = self.m_wgpu.TextureUsage
        self.m_size = WIDTH * scale, HEIGHT * scale, 1
        self.m_target = self.m_device.create_texture(
            size=self.m_size, format='rgba8unorm',
            usage=usage.RENDER_ATTACHMENT | usage.COPY_SRC)
        self.m_depth = self.m_device.create_texture(
            size=self.m_size, format='depth24plus',
            usage=usage.RENDER_ATTACHMENT)

    def _pipeline(self, shader, layout, blend, solid, cull='none',
                  test='less-equal', operation='add', entry='fs',
                  corners='vs'):
        attributes, offset = [], 0
        for location, count in enumerate((3, 2, 4)):
            attributes.append(dict(shader_location=location, offset=offset,
                                   format='float32x%d' % count))
            offset += 4 * count
        mix = dict(src_factor='src-alpha', dst_factor=blend,
                   operation=operation)
        return self.m_device.create_render_pipeline(
            layout=layout, vertex=dict(
                module=shader, entry_point=corners, buffers=[dict(
                    array_stride=offset, step_mode='vertex',
                    attributes=attributes)]),
            primitive=dict(topology='triangle-list', cull_mode=cull),
            depth_stencil=dict(
                format='depth24plus', depth_write_enabled=solid,
                depth_compare=test),
            fragment=dict(module=shader, entry_point=entry, targets=[dict(
                format='rgba8unorm', blend=dict(color=mix, alpha=dict(
                    src_factor='one', dst_factor='one',
                    operation='add')))]))

    def texture(self, image):
        usage, image = self.m_wgpu.TextureUsage, image.convert('RGBA')
        width, height = image.size
        full = image.getextrema()[3][0] == 255
        levels = int(math.log2(max(width, height))) + 1
        texture = self.m_device.create_texture(
            size=(width, height, 1), format='rgba8unorm',
            mip_level_count=levels,
            usage=usage.TEXTURE_BINDING | usage.COPY_DST)
        for level in range(levels):
            part = image.resize((max(1, width >> level),
                                 max(1, height >> level)),
                                Image.Resampling.BILINEAR)
            self.m_device.queue.write_texture(
                dict(texture=texture, mip_level=level), part.tobytes(),
                dict(bytes_per_row=part.width * 4,
                     rows_per_image=part.height),
                (part.width, part.height, 1))
        if full:
            self.m_full.add(texture)
        return texture

    def is_full(self, batch):
        """Is its picture clear nowhere?"""
        return batch['texture'] is None or batch['texture'] in self.m_full

    def batch(self, positions, uvs, colors, ids, texture):
        usage = self.m_wgpu.BufferUsage
        data = np.hstack((positions, uvs, colors)).astype('f4')
        return dict(
            name='', node=None, texture=texture, count=len(ids),
            vertices=self.m_device.create_buffer_with_data(
                data=data, usage=usage.VERTEX | usage.COPY_DST),
            indices=self.m_device.create_buffer_with_data(
                data=ids.astype('u4'), usage=usage.INDEX | usage.COPY_DST))

    def share(self, batches):
        """Put what changes together into one buffer, written in one go."""
        usage = self.m_wgpu.BufferUsage
        data = np.vstack([np.hstack((
            batch['positions'], batch['uvs'], batch['colors']))
            for batch in batches]).astype('f4')
        picks = np.concatenate([batch['ids'] for batch in batches]).astype(
            'u4')
        group = dict(data=data, picks=picks, vertices=(
            self.m_device.create_buffer_with_data(
                data=data, usage=usage.VERTEX | usage.COPY_DST)), indices=(
            self.m_device.create_buffer_with_data(
                data=picks, usage=usage.INDEX | usage.COPY_DST)))
        corner = first = 0
        for batch in batches:
            count = len(batch['positions'])
            batch.update(
                group=group, vertices=group['vertices'],
                corners=(corner * data.strides[0], count * data.strides[0]),
                indices=group['indices'],
                range=(4 * first, 4 * batch['count']),
                data=data[corner:corner + count],
                picks=picks[first:first + batch['count']].reshape(-1, 3))
            corner, first = corner + count, first + batch['count']

    def _write_shared(self):
        for group, kinds in self.m_changed.values():
            for kind, buffer in (('data', 'vertices'), ('picks', 'indices')):
                if kind in kinds:
                    self.m_device.queue.write_buffer(
                        group[buffer], 0, group[kind])
        self.m_changed = {}

    def _changes(self, batch, kind):
        group = batch['group']
        self.m_changed.setdefault(id(group), (group, set()))[1].add(kind)

    def pick(self, batch, ids, picked):
        """Draw only the triangles that are `picked`, one flag for each."""
        ids = ids.reshape(-1, 3)
        if 'group' in batch:
            np.multiply(ids, picked[:, None], out=batch['picks'],
                        casting='unsafe')
            self._changes(batch, 'picks')
            return
        self.m_device.queue.write_buffer(batch['indices'], 0, np.where(
            picked[:, None], ids, 0).astype('u4'))

    def write(self, batch, positions, looks=None):
        if 'data' not in batch:
            batch['data'] = np.hstack((
                positions, batch['uvs'], batch['colors'])).astype('f4')
        batch['data'][:, :3] = positions
        if looks is not None:
            batch['data'][:, 5:8] = looks
        if 'group' in batch:
            self._changes(batch, 'data')
            return
        self.m_device.queue.write_buffer(batch['vertices'], 0, batch['data'])

    def draw(self, batch, matrix, color=(1, 1, 1, 1), how='solid',
             limit=0.02, shift=(0, 0), light=(0, 0, 0)):
        """Note one thing to draw in this frame; `shift` moves its picture.

        `light` is where that goes, as seen by the batch, when it is 'lit'.
        """
        if batch.get('both'):
            how = {'front': 'solid', 'clear front': 'clear'}.get(how, how)
        self.m_draws.append((batch, matrix, color, how, (
            limit, *shift, 0, *light, 0)))

    def _make_room(self, count):
        """One buffer has the matrix and the color of each draw."""
        if count <= self.m_room:
            return
        self.m_room = max(count, 2 * self.m_room, 512)
        usage = self.m_wgpu.BufferUsage
        self.m_things = self.m_device.create_buffer(
            size=APART * self.m_room, usage=usage.UNIFORM | usage.COPY_DST)
        self.forget()

    def _group(self, texture):
        if id(texture) not in self.m_groups:    # held, so its id stays taken
            self.m_groups[id(texture)] = (
                texture, self.m_device.create_bind_group(
                    layout=self.m_layout, entries=[
                        dict(binding=0, resource=dict(
                            buffer=self.m_things, offset=0, size=THING)),
                        dict(binding=1, resource=self.m_sampler),
                        dict(binding=2, resource=texture.create_view())]))
        return self.m_groups[id(texture)][1]

    def _record(self, first, draws):
        """The commands of some draws, which are kept as long as they recur.

        Only what is drawn how counts; where, comes from the buffer.
        """
        key = first, *((id(batch), id(batch['texture']), how)
                       for batch, _matrix, _color, how, _limit in draws)
        if key in self.m_recorded:
            self.m_recorded[key] = found = self.m_recorded.pop(key)
            return found[0]
        bundle = self.m_device.create_render_bundle_encoder(
            color_formats=['rgba8unorm'], depth_stencil_format='depth24plus')
        last = None
        for index, (batch, _matrix, _color, how, _limit) in enumerate(
                draws, first):
            if how != last:
                bundle.set_pipeline(self.m_pipelines[how])
                last = how
            bundle.set_bind_group(0, self._group(
                batch['texture'] or self.m_white), [APART * index])
            bundle.set_vertex_buffer(0, batch['vertices'], *batch.get(
                'corners', ()))
            bundle.set_index_buffer(batch['indices'], 'uint32', *batch.get(
                'range', ()))
            bundle.draw_indexed(batch['count'])
        while len(self.m_recorded) >= KEPT:
            del self.m_recorded[next(iter(self.m_recorded))]
        # Holds the batches, too, so that their ids stay taken.
        self.m_recorded[key] = bundle.finish(), [draw[0] for draw in draws]
        return self.m_recorded[key][0]

    def forget(self):
        """Let go of the pictures of models that are gone."""
        self.m_groups, self.m_recorded = {}, {}

    def finish(self, behind=(0, 0, 0)):
        """Draw everything noted; returns the RGBA bytes of the picture.

        A fourth number in `behind` is its alpha: with 0 the picture may lie
        over another one, its colours already multiplied.
        """
        device, draws, self.m_draws = self.m_device, self.m_draws, []
        self._make_room(len(draws))
        self._write_shared()
        if draws:
            things = np.zeros((len(draws), APART // 4), 'f4')
            _batches, matrices, colors, _how, limits = zip(*draws)
            things[:, :16] = np.array(matrices).transpose(0, 2, 1).reshape(
                -1, 16)
            things[:, 16:20], things[:, 20:28] = colors, limits
            device.queue.write_buffer(self.m_things, 0, things.tobytes())
        encoder = device.create_command_encoder()
        render = encoder.begin_render_pass(color_attachments=[dict(
            view=self.m_target.create_view(), resolve_target=None,
            clear_value=(*behind, 1)[:4], load_op='clear', store_op='store')],
            depth_stencil_attachment=dict(
                view=self.m_depth.create_view(), depth_clear_value=1,
                depth_load_op='clear', depth_store_op='store'))
        if draws:
            render.execute_bundles([
                self._record(first, draws[first:first + TOGETHER])
                for first in range(0, len(draws), TOGETHER)])
        render.end()
        device.queue.submit([encoder.finish()])
        width, height, _one = self.m_size
        return bytes(device.queue.read_texture(
            dict(texture=self.m_target),
            dict(bytes_per_row=4 * width, rows_per_image=height),
            self.m_size))


class c_wish_view:
    """The models of the scene; `picture` draws one state of the stage."""

    def __init__(self, files, scale=1):
        missing = [name for name in FILES if name not in files]
        if missing:
            raise ValueError('not in the archive: ' + ', '.join(missing))
        self.m_files = files
        self.m_paths, self.m_jaw = c_paths(files[PATHS]), c_jaw(files[LIPS])
        self.m_oolong_jaw = c_jaw(files[LIPS], 2)
        self.m_renderer = c_renderer(scale)
        document, _report = build_stage_gltf(
            Path(STAGE + '.stg'), scene=parse_stg(files[STAGE + '.stg']),
            model_data=files[STAGE + '.mdl'],
            texture_data=files[STAGE + '.pix'])
        self.m_stage = c_actor(self.m_renderer, document.to_document(), True)
        self.m_dragon = self._model(DRAGON, files[DRAGON + '.pmt'])
        self.m_lights, self.m_night = self._model(LIGHTS), self._model(NIGHT)
        self.m_rush = self._model(RUSH_MODEL, only=('e00099*',))
        self.m_effects = {BURST: files[BURST_FILE], RUSH: files[RUSH_FILE]}
        self.m_oolong = self._model(OOLONG, files[OOLONG + '.pmt'])
        self.m_steps = parse_motions(files[OOLONG + '.pmt'])['motions']
        self.m_floor = self._floor(document.to_document())
        self.m_fighter, self.m_fighter_name = None, None
        self.m_sky = [value / 255 for value in STAGE_CLASS_RGB['CStage11'][0]]

    @staticmethod
    def _floor(document):
        """The triangles of the ground, for `ground`."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'stage.gltf'
            path.write_text(json.dumps(document), encoding='utf-8')
            reader = c_gltf_reader(path)
            index = next(index for index, node in enumerate(
                document['nodes']) if node['name'] == GROUND)
            world = np.array(reader.world(index), float)
            parts = []
            for part in document['meshes'][document['nodes'][index][
                    'mesh']]['primitives']:
                points = np.array(reader.accessor(
                    part['attributes']['POSITION']), float)
                ids = np.array(reader.accessor(part['indices']), int)
                parts.append((points @ world[:3, :3].T + world[:3, 3])[
                    ids.reshape(-1, 3)])
        return np.concatenate(parts)

    def ground(self, x, z):
        """How high the ground is at a place; None beside it."""
        a, b, c = np.moveaxis(self.m_floor, 1, 0)
        one, two = b - a, c - a
        area = one[:, 0] * two[:, 2] - two[:, 0] * one[:, 2]
        flat = np.abs(area) > 1e-9
        a, one, two, area = a[flat], one[flat], two[flat], area[flat]
        dx, dz = x - a[:, 0], z - a[:, 2]
        u = (dx * two[:, 2] - two[:, 0] * dz) / area
        v = (one[:, 0] * dz - dx * one[:, 2]) / area
        inside = (u >= 0) & (v >= 0) & (u + v <= 1)
        heights = (a[:, 1] + u * one[:, 1] + v * two[:, 1])[inside]
        return float(heights.max()) if len(heights) else None

    def _model(self, name, motions=None, model=None, only=()):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'model.pix'       # it wants a file
            path.write_bytes(self.m_files[name + '.pix'])
            document = build_gltf(
                model or parse_model(self.m_files[name + '.mdl']),
                motions=parse_motions(motions)['motions'] if motions else (),
                texture_path=path, clamp_skin_weights=True, patterns=only)
        return c_actor(self.m_renderer, document.to_document())

    def set_fighter(self, number, color=0):
        """Load a fighter; false, and nobody there, without the files."""
        name = 'ply/p%02d/p%02d%s' % (number, number, chr(ord('a') + color))
        if name == self.m_fighter_name:
            return True
        self.m_fighter = self.m_fighter_name = None
        self.m_renderer.forget()
        if not all(name + kind in self.m_files for kind in ('.mdl', '.pix')):
            return False
        model = parse_model(self.m_files[name + '.mdl'])
        self.m_fighter = self._model(name, self.m_files[POSES], model)
        self.m_hands, self.m_faces = resolve_hands(model), resolve_faces(model)
        self.m_poses = {
            motion['name'].removesuffix('.mot'): motion for motion in
            parse_motions(self.m_files[POSES])['motions']}
        self.m_body = shown_parts(self.m_fighter.names(), number)
        self.m_fighter_name = name
        return True

    def picture(self, stage):
        """The scene as RGBA bytes, WIDTH x HEIGHT times the scale."""
        # Night falls on the stage and the sky, not on who is there (0x23A2D0).
        render, light = self.m_renderer, stage.light()
        camera = camera_matrix(*stage.m_view)
        for batch in self.m_stage.m_batches:
            spin, shift = drift(batch['name'], stage.m_age)
            render.draw(batch, camera @ spin if spin is not None else camera,
                        (light, light, light, 1), 'front', 0.5, shift)
        if stage.m_night > 0:
            for batch in self.m_night.m_batches:
                render.draw(batch, camera, (1, 1, 1, stage.m_night), 'clear')
        if stage.m_fighter.m_shown and self.m_fighter is not None:
            self._draw_fighter(stage, camera)
        if stage.m_dragon.m_shown:
            self._draw_dragon(stage, camera)
        if stage.m_oolong.m_shown:
            self._draw_oolong(stage, camera)
        self._draw_lights(stage, camera)
        self._draw_effects(stage, camera)
        # The sky is open between its clouds.
        return render.finish([light * (1 - stage.m_night) * value
                              for value in self.m_sky])

    def _draw_dragon(self, stage, camera):
        place, actor = stage.m_dragon, self.m_dragon
        actor.pose(
            DRAGON_MOTIONS[stage.m_motion], stage.m_dragon_age / FRAMES,
            self._jaw(self.m_jaw, stage.m_line, stage.m_line_age))
        self._draw_body(actor, None, camera @ place_matrix(
            place.m_position, place.m_rotation or (0, 0, 0, 1)),
            (stage.m_shade,) * 3 + (1,))

    def _draw_fighter(self, stage, camera):
        names, seconds = FIGHTER_MOTIONS[stage.m_pose], (
            stage.m_pose_age / FRAMES)
        motion, seconds = in_turn(names, seconds, POSE_TIMES.get(
            stage.m_pose, self.m_poses[names[0]]['duration']))
        self.m_fighter.pose(motion, seconds)
        hands = sample_hands(self.m_poses[motion], [seconds],
                             motion.endswith('l'))[0]
        shown = self.m_body | {
            hand['name'] for hand in (self.m_hands['L'][hands['left']],
                                      self.m_hands['R'][hands['right']])
            if hand}
        shown.add(self._make_face(stage.m_expression))
        x, y, z = stage.m_fighter.m_position
        y += stage.m_base[1] - stage.m_middle[1]    # his feet, not his middle
        self._draw_body(self.m_fighter, shown, camera @ place_matrix(
            (x, y, z), stage.m_fighter.m_rotation or (0, 0, 0, 1)))

    def _make_face(self, expression):
        """Bend the head to an expression; returns the mesh to show."""
        index, blend, end = (0, 0.0, 0) if expression is None else (
            expression['pair_index'], expression['blend'],
            expression['texture_endpoint'])
        face = self.m_faces[index]
        name = face['mesh']['name']
        for batch in self.m_fighter.m_batches:
            if batch['name'] == name:
                batch['texture'] = self.m_fighter.m_pictures[
                    face['materials'][min(1, max(0, end))]]
                if 'morph' in batch:
                    batch['bent'] = batch['positions'] + blend * batch['morph']
                    if 'bones' not in batch:
                        self.m_renderer.write(batch, batch['bent'])
        return name

    def _draw_oolong(self, stage, camera):
        place, actor = stage.m_oolong, self.m_oolong
        names = OOLONG_MOTIONS[stage.m_oolong_motion]
        actor.pose(*in_turn(names, stage.m_oolong_age / FRAMES, sum(
            motion['duration'] for motion in self.m_steps
            if motion['name'] == names[0] + '.mot')), self._jaw(
                self.m_oolong_jaw, stage.m_oolong_line, stage.m_oolong_line_age)
            if stage.m_oolong_line else None)
        self._draw_body(actor, {
            'MeshBody', 'LMeshHandA', 'RMeshHandA'}, camera @ place_matrix(
                place.m_position, place.m_rotation or (0, 0, 0, 1),
                (OOLONG_SIZE,) * 3))
        if stage.m_prize.m_shown:
            prize = next(batch for batch in actor.m_batches
                         if batch['name'] == PRIZE)
            self.m_renderer.draw(prize, camera @ place_matrix(
                stage.m_prize.m_position) @ self._facing(stage) @ place_matrix(
                    (0, 0, 0), scale=stage.m_prize.m_scale or (1, 1, 1)),
                how='clear')

    @staticmethod
    def _jaw(lines, line, age):
        jaw = -math.pi + lines.at(line, age / FRAMES)
        return {'AgoRoot': (0, 0, math.sin(jaw / 2), math.cos(jaw / 2))}

    @staticmethod
    def _facing(stage):
        """The turn that makes a flat picture look at the camera."""
        eye, target = (np.array(point) for point in stage.m_view[:2])
        back = eye - target
        back /= np.linalg.norm(back) or 1.0
        right = np.cross((0.0, 1.0, 0.0), back)
        right /= np.linalg.norm(right) or 1.0
        facing = np.eye(4)
        facing[:3, 0], facing[:3, 1], facing[:3, 2] = (
            right, np.cross(back, right), back)
        return facing

    def _draw_body(self, actor, shown, matrix, color=(1, 1, 1, 1)):
        actor.bend(shown)
        for batch in actor.m_batches:
            if shown and batch['name'] not in shown:
                continue
            self.m_renderer.draw(
                batch, matrix if 'bones' in batch else
                matrix @ actor.m_worlds[batch['node']], color, limit=0.5)

    def _draw_effects(self, stage, camera):
        """The copies of the running effects (0x38F490)."""
        facing = self._facing(stage)
        for kind, (effect, position) in stage.m_effects.items():
            place = place_matrix(position)
            if effect.m_faces:
                place = place @ facing
            batches = (self.m_rush if kind == RUSH
                       else self.m_lights).m_batches
            for name, matrix, size, tint, mode, faces, *_more in (
                    effect.copies()):
                batch = next(batch for batch in batches
                             if batch['name'].startswith(name))
                matrix = place @ matrix
                if faces:
                    matrix = place_matrix(matrix[:3, 3]) @ facing
                self.m_renderer.draw(
                    batch, camera @ matrix @ np.diag((*size, 1.0)),
                    np.clip(tint, 0, 1), 'over' if mode == ADDS else 'clear',
                    0.0)

    def _draw_lights(self, stage, camera):
        """The balls look at the camera; rings and glows only add light."""
        facing = self._facing(stage)
        batches = {batch['name']: batch for batch in self.m_lights.m_batches}
        nodes = self.m_lights.m_document['nodes']
        for name, place in zip(NODES, stage.m_nodes):
            if not place.m_shown:
                continue
            name = name.split()[0]
            own = next(node for node in nodes if node['name'] == name)
            matrix = place_matrix(place.m_position)
            if name.startswith('BL'):
                matrix = camera @ matrix @ facing @ place_matrix(
                    (0, 0, 0), scale=own['scale'])
                self.m_renderer.draw(batches[name], matrix, how='clear')
                if stage.m_flare:
                    size, strength = flare(stage.m_flare)
                    self.m_renderer.draw(
                        batches[GLOW], matrix @ place_matrix(
                            (0, 0, 0), scale=(size,) * 3),
                        (1, 1, 1, strength), 'light')
            else:
                self.m_renderer.draw(batches[name], camera @ place_matrix(
                    place.m_position, place.m_rotation or own['rotation'],
                    place.m_scale or own['scale']), how='over')
