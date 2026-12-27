"""Deliver finished people: packed .blend, GLB in the stance, centimetre FBX in the bind pose, clips.

    python -B slot.py blender deliver.py -- --ids 10 19 24 [--scenes DIR] [--only blend glb fbx clips]

Writes ArtSource/Characters/ShuangjinR2/rig/<stem>.blend and, in Staging/Characters/ShuangjinR2,
GLB/<stem>.glb, FBX/<stem>.fbx, Clips/A_<stem>_<Clip>.fbx and Textures/. The working scene stays as it is.

The GLB opens in the delivered stance and keeps the bind matrices. glTF has no detail weave, so the body shows
its own maps only. Shared tiles sit on the second UV set, scaled to their real width.
"""
import argparse
import json
from pathlib import Path
import re
import shutil
import struct
import sys
import time

import bpy
from mathutils import Matrix
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import core  # noqa: E402
from pose_rig import Rig  # noqa: E402

first = core.first_pass('deliver')
SHARED = 89
CARDS = ('Fray', 'Straw', 'Hair', 'Lash')
FBX = dict(use_selection=True, apply_unit_scale=True, apply_scale_options='FBX_SCALE_NONE', axis_forward='-Z',
           axis_up='Y', use_space_transform=True, bake_space_transform=False, add_leaf_bones=False,
           use_armature_deform_only=False)


# ------------------------------------------------------------------ clean parts

def parts(ctx):
    return [o for o in ctx.arm.children if o.type == 'MESH' and len(o.data.polygons)]


def one_name_per_slot(ctx):
    """Merge copies such as M_SJ2_Iron.001 and drop slots that no face uses."""
    for obj in parts(ctx):
        mesh = obj.data
        index = np.empty(len(mesh.polygons), 'i')
        mesh.polygons.foreach_get('material_index', index)
        names = [re.sub(r'\.\d{3}$', '', m.name) if m else '' for m in mesh.materials]
        used = list(dict.fromkeys(names[k] for k in np.unique(index)))
        if '' in used:
            raise ValueError(f'{obj.name} has faces without a material')
        kept = [bpy.data.materials.get(n) or mesh.materials[names.index(n)] for n in used]
        new = np.array([used.index(n) if n in used else 0 for n in names], 'i')[index]
        mesh.materials.clear()
        for mat, name in zip(kept, used):
            mat.name = name
            mesh.materials.append(mat)
        mesh.polygons.foreach_set('material_index', new)
        mesh.update()


def fresh(path, since, least=1000):
    """Stop unless this file was written after `since` and holds something. Blender can fail on a full disk without a word."""
    if not path.is_file():
        raise RuntimeError(f'{path} was not written')
    size, late = path.stat().st_size, since - path.stat().st_mtime
    if size < least or late > 2.:                       # file times are coarser than the clock
        raise RuntimeError(f'{path} is {size} bytes and {max(0., late):.0f} s older than this run. Is the disk full?')
    return path


def cloth_normals(obj):
    """Costume's smooth normals once more, after weights moved points and `sound` rebuilt faces."""
    if 'kinds' not in obj or 'Piece' not in obj.data.attributes:
        return
    import costume
    import garment
    kinds, piece = json.loads(obj['kinds']), np.empty(len(obj.data.vertices), 'i')
    obj.data.attributes['Piece'].data.foreach_get('value', piece)
    garment.even_normals(obj.data, np.isin(piece, [k for k, kind in enumerate(kinds) if kind in costume.SOFT]))


def sound(ctx):
    """Remove faces without area, part edges that more than two faces share, and open up UV triangles without area."""
    repair = core.first_pass('build').repair_uv
    counts = {}
    for obj in parts(ctx):
        mesh = obj.data
        v = core.vertices(obj)
        mesh.calc_loop_triangles()
        tri = np.empty(3 * len(mesh.loop_triangles), 'i')
        mesh.loop_triangles.foreach_get('vertices', tri)
        a, b, c = v[tri.reshape(-1, 3)].transpose(1, 0, 2)
        area = .5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
        owner = np.empty(len(mesh.loop_triangles), 'i')
        mesh.loop_triangles.foreach_get('polygon_index', owner)
        thin = np.unique(owner[area <= 1e-13])
        used = np.empty(len(mesh.loops), 'i')
        mesh.loops.foreach_get('edge_index', used)
        crowded = np.flatnonzero(np.bincount(used) > 2)
        gone = 0
        if len(thin) or len(crowded):
            import bmesh
            bm = bmesh.new()
            bm.from_mesh(mesh)
            bm.faces.ensure_lookup_table()
            bm.edges.ensure_lookup_table()
            # Part surfaces that share one edge. Two faces at an edge are what every exporter and normal expects.
            crowded = [bm.edges[k] for k in crowded.tolist()]
            cut = [bm.faces[k] for k in thin.tolist()]
            if any(len(f.verts) > 3 for f in cut):
                # Another diagonal often saves a corner that lies on a straight side.
                cut = bmesh.ops.triangulate(bm, faces=cut, quad_method='BEAUTY', ngon_method='BEAUTY')['faces']
            flat = [f for f in cut if f.calc_area() <= 1e-13]
            gone = len(flat)
            bmesh.ops.delete(bm, geom=flat, context='FACES')
            crowded = [e for e in crowded if e.is_valid and len(e.link_faces) > 2]
            if crowded:
                bmesh.ops.split_edges(bm, edges=crowded)
            bm.to_mesh(mesh)
            bm.free()
            mesh.calc_loop_triangles()
        for layer in mesh.uv_layers:
            mesh.uv_layers.active = layer
            repair(mesh)
        mesh.uv_layers.active = mesh.uv_layers['UVMap']
        mesh.uv_layers['UVMap'].active_render = True
        if 'Dye' in mesh.color_attributes:
            mesh.color_attributes.active_color = mesh.color_attributes['Dye']
            mesh.color_attributes.render_color_index = mesh.color_attributes.active_color_index
        counts[obj.name] = gone
        cloth_normals(obj)
    return counts


def ready(ctx):
    """Bring a working scene into the state that every export starts from."""
    for obj in list(ctx.arm.children):
        if obj.type != 'MESH' or not len(obj.data.polygons):
            bpy.data.objects.remove(obj, do_unlink=True)
    one_name_per_slot(ctx)
    gone = sound(ctx)
    ctx.arm.data.pose_position = 'POSE'
    if ctx.arm.animation_data:
        ctx.arm.animation_data.action = None
    for obj in parts(ctx):
        if obj.data.shape_keys:
            obj.data.shape_keys.animation_data_clear()
            for block in obj.data.shape_keys.key_blocks[1:]:
                block.value = 0.
    bpy.context.view_layer.update()
    return gone


# ------------------------------------------------------------------ textures

def maps_of(slot, p):
    """Working maps of a slot by tag, with the scale of its second UV set or None."""
    name = slot.removeprefix('M_SJ2_')
    if name in (p.key, p.key + '_Face'):
        face = name.endswith('_Face')
        found = {t: core.map_path(p, t, face) for t in ('D', 'N', 'ORM', 'MSK', 'CLS')}
        return {t: f for t, f in found.items() if f.is_file()}, None
    found = {t: core.MAPS / f'T_SJ2_{name}_{t}.png' for t in ('D', 'DA', 'N', 'ORM', 'HRT', 'FLOW')}
    tiles = json.loads((core.MAPS / 'tiles.json').read_text(encoding='utf-8'))
    scale = .1 / tiles[name]['width_m'] if name in tiles and name not in CARDS else None
    return {t: f for t, f in found.items() if f.is_file()}, scale


FOLDS = [f'T_SJ2_{kind}_{tag}.png' for kind in ('Drape', 'Hide') for tag in ('N', 'ORM')]


def stage_textures(ctx):
    """Copy every map that a slot of this person needs, and what no slot names: the folds of new cloth and leather and
    the widths of all tiles."""
    done = []
    shared = core.STAGE / 'Textures'
    shared.mkdir(parents=True, exist_ok=True)
    for name in FOLDS:
        shutil.copyfile(core.MAPS / name, shared / name)
        done.append(name)
    (shared / 'tiles.json').write_bytes((core.MAPS / 'tiles.json').read_bytes().replace(b'\r\n', b'\n'))   # as Git stores it
    done.append('tiles.json')
    for slot in sorted({m.name for o in parts(ctx) for m in o.data.materials}):
        found, _ = maps_of(slot, ctx.p)
        own = slot.removeprefix('M_SJ2_').startswith(ctx.p.key)
        folder = core.STAGE / 'Textures' / (ctx.p.key if own else '')
        folder.mkdir(parents=True, exist_ok=True)
        for source in found.values():
            dest = folder / source.name
            if not dest.is_file() or dest.stat().st_size != source.stat().st_size \
                    or dest.read_bytes() != source.read_bytes():
                shutil.copyfile(source, dest)
            done.append(dest.name)
    return done


# ------------------------------------------------------------------ glTF

def stream(doc, buf, index):
    """An editable view of an accessor."""
    accessor = doc['accessors'][index]
    view = doc['bufferViews'][accessor['bufferView']]
    width = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}[accessor['type']]
    kind = {5121: 'u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}[accessor['componentType']]
    size = np.dtype(kind).itemsize
    return np.ndarray((accessor['count'], width), kind, buf,
                      offset=view.get('byteOffset', 0) + accessor.get('byteOffset', 0),
                      strides=(view.get('byteStride', width * size), size))


def pack_materials(doc, buf, p):
    """glTF materials from the slot names, with every map inside the file."""
    doc.update(samplers=[{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 10497, 'wrapT': 10497}], textures=[], images=[])
    for key in ('extensionsUsed', 'extensionsRequired', 'extensions'):
        doc.pop(key, None)
    known, used = {}, set()

    def include(path):
        if path not in known:
            content = path.read_bytes()
            buf.extend(b'\0' * (-len(buf) % 4))
            doc['bufferViews'].append({'buffer': 0, 'byteLength': len(content), 'byteOffset': len(buf)})
            buf.extend(content)
            known[path] = len(doc['images'])
            doc['images'].append({'bufferView': len(doc['bufferViews']) - 1, 'mimeType': 'image/png', 'name': path.stem})
            doc['textures'].append({'sampler': 0, 'source': known[path]})
        return {'index': known[path]}

    def place(path, scale):
        out = include(path)
        if scale:
            used.add('KHR_texture_transform')
            # glTF counts V from the top, so the scale needs a shift to keep the weave in phase.
            out.update(texCoord=1, extensions={'KHR_texture_transform': {
                'offset': [0., round((1. - scale) % 1., 6)], 'scale': [round(scale, 6)] * 2}})
        return out

    for mat in doc['materials']:
        slot = mat['name']
        name = slot.removeprefix('M_SJ2_')
        found, scale = maps_of(slot, p)
        mat.clear()
        mat['name'] = slot
        pbr = mat['pbrMetallicRoughness'] = {}
        if name == 'EyeWet':
            pbr.update(baseColorFactor=[1., 1., 1., 1.], metallicFactor=0., roughnessFactor=.07)
            mat['alphaMode'] = 'BLEND'
            continue
        cards = 'DA' in found
        colour = found.get('DA') or found.get('D')
        if colour is None:
            raise ValueError(f'No colour map for {slot}')
        pbr['baseColorTexture'] = place(colour, scale)
        if 'ORM' in found:
            pbr['metallicRoughnessTexture'] = place(found['ORM'], scale)
            mat['occlusionTexture'] = {**place(found['ORM'], scale), 'strength': .68}
        else:
            pbr.update(metallicFactor=0., roughnessFactor={'Eye': .42, 'Hair': .46, 'Lash': .55}.get(name, .8))
        if 'N' in found:
            mat['normalTexture'] = place(found['N'], scale)
        if cards:
            mat.update(alphaMode='MASK', alphaCutoff=.32)
        mat['doubleSided'] = name not in (p.key, p.key + '_Face', 'Eye', 'Mouth')
        if name == p.key + '_Face' and 'MSK' in found:
            used.add('KHR_materials_specular')
            mat['extensions'] = {'KHR_materials_specular': {'specularFactor': .606, 'specularTexture': include(found['MSK'])}}
    if used:
        doc['extensionsUsed'] = sorted(used)
    plain_alpha(doc, buf)
    return len(known)


def plain_alpha(doc, buf):
    """Dye alpha means wear here and coverage in glTF. Turn it into coverage where glTF reads it."""
    done = set()
    for mesh in doc['meshes']:
        for prim in mesh['primitives']:
            index = prim['attributes'].get('COLOR_0')
            mat = doc['materials'][prim['material']]
            if index is None or index in done or 'alphaMode' not in mat:
                continue
            done.add(index)
            colour = stream(doc, buf, index)
            if colour.shape[1] != 4:
                continue
            full = 1. if colour.dtype.kind == 'f' else np.iinfo(colour.dtype).max
            if mat['alphaMode'] == 'BLEND':
                # The tear line darkens what the lids shade and shows a faint gloss.
                dark = colour[:, 3] / full * (1. - colour[:, :3].mean(axis=1) / full)
                colour[:, :3] = 0
                colour[:, 3] = np.clip(dark, .04, .9) * full
            else:
                colour[:, 3] = full


def tangents_from(ctx, layer):
    """Tangents follow the UV set that carries the normal map: Detail for tiles, UVMap for everything else."""
    for obj in parts(ctx):
        layers = obj.data.uv_layers
        own = any(m.name.startswith('M_SJ2_' + ctx.p.key) for m in obj.data.materials)
        name = layer if layer in layers and not own else 'UVMap'
        layers.active = layers[name]
        layers[name].active_render = True


def glb(ctx, dest=None):
    dest = dest or core.STAGE / 'GLB' / f'{core.stem(ctx.p)}.glb'
    tmp = core.WORK / 'rig' / f'{core.stem(ctx.p)}_export.glb'
    tmp.parent.mkdir(parents=True, exist_ok=True)
    arm = ctx.arm
    first.choose(arm)
    arm.data.pose_position = 'REST'
    tangents_from(ctx, 'Detail')
    bpy.context.view_layer.update()
    begun = time.time()
    result = bpy.ops.export_scene.gltf(
        filepath=str(tmp), export_format='GLB', use_selection=True, export_image_format='NONE', export_skins=True,
        export_animations=False, export_yup=True, export_apply=False, export_tangents=True, export_normals=True,
        export_texcoords=True, export_vertex_color='ACTIVE', export_all_vertex_colors=False, export_morph=True,
        export_morph_normal=True, export_morph_tangent=False, export_try_sparse_sk=True,
        export_rest_position_armature=True, export_leaf_bone=False, export_armature_object_remove=True,
        export_influence_nb=4, export_all_influences=False)
    tangents_from(ctx, 'UVMap')
    arm.data.pose_position = 'POSE'
    bpy.context.view_layer.update()
    if result != {'FINISHED'}:
        raise RuntimeError('glTF export failed')
    fresh(tmp, begun)
    doc, buf = first.read_binary(tmp)
    tmp.unlink()
    first.pose_nodes(doc, arm)
    first.tangent_frame(doc, buf)
    images = pack_materials(doc, buf, ctx.p)
    doc['asset']['extras'] = {'resident': ctx.p.role, 'metres': ctx.p.height,
                              'source': 'Tripo Studio MCP and local Blender finishing, second pass'}
    first.write_binary(dest, doc, buf)
    fresh(dest, begun)
    print('GLB', dest.name, images, 'images', round(dest.stat().st_size / 1e6, 1), 'MB', flush=True)
    return dest


# ------------------------------------------------------------------ FBX

def refine(path, count, joints):
    """The first pass's exact inverse binds, for any number of joints and parts.

    Blender evaluates them in float32. In centimetres the round-off makes the FBX SDK rebuild the pose. Only the
    16 doubles of each matrix change, so every offset in the file stays valid.
    """
    raw = bytearray(path.read_bytes())
    where = {}
    for label, each in (('Transform', joints), ('TransformLink', joints), ('TransformAssociateModel', joints),
                        ('Matrix', joints + 2)):
        key = bytes([len(label)]) + label.encode() + b'd' + struct.pack('<III', 16, 0, 128)
        where[label] = [m.end() for m in re.finditer(re.escape(key), raw)]
        if label == 'Matrix':
            # A part with face shapes adds a pose of its own that holds one matrix.
            poses = np.searchsorted([m.start() for m in re.finditer(b'BindPose', raw)], where[label])
            whole = np.bincount(poses) >= each
            where[label] = [at for at, pose in zip(where[label], poses) if whole[pose]]
        if len(where[label]) != count * each:
            raise ValueError(f'{path.stem}: {len(where[label])} {label} matrices for {count} parts and {joints} joints')
    read = lambda at: np.array([np.frombuffer(raw, '<f8', 16, offset=i).reshape(4, 4).T for i in at])
    old, joint, model = (read(where[k]) for k in ('Transform', 'TransformLink', 'TransformAssociateModel'))
    if np.max(np.abs(joint @ old - model)) > .0003:
        raise ValueError('The meshes are not bound at the origin')
    poses = np.array(where['Matrix']).reshape(count, joints + 2)[:, 2:].ravel()
    if not np.allclose(joint, read(poses), atol=1e-7):
        raise ValueError('Pose order differs from cluster order')
    a, scale, b = np.linalg.svd(joint[:, :3, :3])
    if np.max(np.abs(scale - 1.)) > .0005:
        raise ValueError('Unexpected bone scale')
    joint[:, :3, :3] = a @ b
    exact = np.linalg.solve(joint, model)
    if not np.isfinite(exact).all() or np.max(np.abs(old - exact)) > .05:
        raise ValueError('Unexpected bind deviation')
    for pose, link, move, m, inverse in zip(poses, where['TransformLink'], where['Transform'], joint, exact):
        raw[pose:pose + 128] = raw[link:link + 128] = m.T.astype('<f8').tobytes()
        raw[move:move + 128] = inverse.T.astype('<f8').tobytes()
    path.write_bytes(raw)


def without_paths(path):
    """Take the folders of this computer, and with them the name of its user, out of an FBX. File names stay.

    Blender writes them for every texture and for the file itself. The format counts bytes, so each path keeps its
    length: a row of ".\\" still means the folder of the file.
    """
    raw, found = bytearray(path.read_bytes()), 0
    for m in re.finditer(rb'S(.{4})(?=[A-Za-z]:[\\/])', bytes(raw), re.S):
        size, at = struct.unpack('<I', m[1])[0], m.end()
        text = bytes(raw[at:at + size])
        if not 3 < size < 1024 or min(text) < 32:
            continue
        name = re.split(rb'[\\/]', text)[-1]
        fill = size - len(name)
        raw[at:at + size] = b'.\\' * (fill // 2) + b'\\' * (fill % 2) + name
        found += 1
    path.write_bytes(raw)
    return found


class SameLight:
    """The meshes keep their shading normals, corner by corner, for the length of a with block.

    Blender stores a custom normal by its angle to the mean of the faces round the point. Where a hem folds back on itself that mean is
    nothing but rounding, so scaling the mesh for a file turned such normals over: 14 had 0.35 cm2 at the collar in the FBX and none in the
    GLB. Plain directions, as Blender also accepts them in the same attribute, do not depend on anything. Afterwards the old ones are back.
    """
    NAME = 'custom_normal'

    def __init__(self, objects):
        self.meshes = [o.data for o in objects if o.type == 'MESH' and self.NAME in o.data.attributes]

    def __enter__(self):
        import numpy as np
        self.old, self.light, self.place = [], [core.corners(m)[2].copy() for m in self.meshes], []
        for mesh in self.meshes:                            # scaling to centimetres and back leaves rounding, and the native file is saved after this
            for layer in (mesh.vertices, *(b.data for b in mesh.shape_keys.key_blocks)) if mesh.shape_keys else (mesh.vertices,):
                co = np.empty(3 * len(mesh.vertices), 'f')
                layer.foreach_get('co', co)
                self.place.append((layer, co))
        for mesh in self.meshes:
            layer = mesh.attributes[self.NAME]
            if layer.data_type != 'INT16_2D' or layer.domain != 'CORNER':
                raise RuntimeError(f'{mesh.name}: custom normals are {layer.data_type} by {layer.domain}, nobody has tried that')
            values = np.empty(2 * len(mesh.loops), 'i')
            layer.data.foreach_get('value', values)
            self.old.append(values)
        return self

    def plain(self):
        """Call it when the meshes have their shape for the file."""
        for mesh, light in zip(self.meshes, self.light):
            mesh.attributes.remove(mesh.attributes[self.NAME])
            mesh.attributes.new(self.NAME, 'FLOAT_VECTOR', 'CORNER').data.foreach_set('vector', light.ravel())
            mesh.update()

    def __exit__(self, *_):
        for layer, co in self.place:
            layer.foreach_set('co', co)
        for mesh, values in zip(self.meshes, self.old):
            mesh.attributes.remove(mesh.attributes[self.NAME])
            mesh.attributes.new(self.NAME, 'INT16_2D', 'CORNER').data.foreach_set('value', values)
            mesh.update()


class Centimetres:
    """The person in centimetres for the length of a with block, joints and skins alike."""

    def __init__(self, ctx, meshes=True):
        self.ctx, self.items = ctx, [ctx.arm, *(parts(ctx) if meshes else [])]

    def scale(self, k):
        for obj in self.items:
            if obj.type == 'MESH':
                obj.data.transform(Matrix.Scale(k, 4), shape_keys=True)
            else:
                obj.data.transform(Matrix.Scale(k, 4))
                for bone in obj.pose.bones:         # Offsets that no clip keys, such as the hips of a stance.
                    bone.location = bone.location * k
                # Without this the pose keeps the old joint distances, and a clip comes out with its bones in one heap.
                obj.data.update_tag()
                obj.update_tag(refresh={'DATA'})
        bpy.context.view_layer.update()

    def __enter__(self):
        self.scale(100.)
        bpy.context.scene.unit_settings.scale_length = .01

    def __exit__(self, *_):
        self.scale(.01)
        bpy.context.scene.unit_settings.scale_length = 1.
        self.ctx.arm.data.pose_position = 'POSE'
        bpy.context.view_layer.update()


def fbx(ctx, dest=None):
    """The bind pose with both UV sets, Dye and every face shape."""
    dest = dest or core.STAGE / 'FBX' / f'{core.stem(ctx.p)}.fbx'
    dest.parent.mkdir(parents=True, exist_ok=True)
    first.choose(ctx.arm)
    ctx.arm.data.pose_position = 'REST'
    core.triangles(parts(ctx))
    begun = time.time()
    with SameLight(parts(ctx)) as same, Centimetres(ctx):
        same.plain()
        bpy.context.view_layer.update()
        if bpy.ops.export_scene.fbx(
                filepath=str(dest), object_types={'ARMATURE', 'MESH'}, use_mesh_modifiers=True, use_triangles=False,
                mesh_smooth_type='FACE', colors_type='LINEAR', prioritize_active_color=True, bake_anim=False,
                path_mode='STRIP', embed_textures=False, **FBX) != {'FINISHED'}:
            raise RuntimeError('FBX export failed')
    fresh(dest, begun)
    refine(dest, len(parts(ctx)), len(ctx.arm.data.bones))
    without_paths(dest)
    fresh(dest, begun)
    print('FBX', dest.relative_to(core.STAGE).as_posix(), round(dest.stat().st_size / 1e6, 1), 'MB', flush=True)
    return dest


def body_slot(action):
    """The slot of an action that moves the skeleton."""
    return next((s for s in action.slots if s.target_id_type in ('OBJECT', 'UNSPECIFIED')), None)


def performances(ctx):
    """Every clip in the scene, under the person's own name. Adds the acting clip if pose.json asks for it."""
    asked = ctx.settings('pose').get('clips', {}).get('act')
    if asked and not any(s.target_id_type == 'KEY' for a in bpy.data.actions for s in a.slots):
        import face_act
        action = face_act.apply(ctx)
        action.name = f'A_{core.stem(ctx.p)}_{action.name.rsplit("_", 1)[-1]}'
        # The delivered files stand still, with the face at rest.
        rig = Rig.of(ctx.arm).read(ctx.arm)
        ctx.arm.animation_data.action = None
        rig.write(ctx.arm)
        for obj in parts(ctx):
            keys = obj.data.shape_keys
            if keys:
                keys.animation_data_clear()
                for block in keys.key_blocks[1:]:
                    block.value = 0.
    return [a for a in bpy.data.actions if a.name.startswith(f'A_{core.stem(ctx.p)}_') and body_slot(a)]


def expressions(action):
    """The face curves of an action as {shape: curve}. Every part of a face carries the same ones."""
    return {c.data_path.split('"')[1]: c for layer in action.layers for strip in layer.strips for bag in strip.channelbags
            for c in bag.fcurves if c.data_path.startswith('key_blocks[')}


def carrier(arm, curves, start, end):
    """One triangle that holds the curves of the face shapes, because an FBX has no other place for them.

    Unreal matches a curve to the shapes of the same name, whatever part they belong to: skin, hair, eyes or mouth.
    """
    mesh = bpy.data.meshes.new('FaceCurves')
    mesh.from_pydata([(0., 0., 0.), (1., 0., 0.), (0., 1., 0.)], [], [(0, 1, 2)])
    obj = bpy.data.objects.new('FaceCurves', mesh)
    arm.users_collection[0].objects.link(obj)
    obj.parent = arm
    obj.vertex_groups.new(name=arm.data.bones[0].name).add((0, 1, 2), 1., 'REPLACE')
    obj.modifiers.new('Deform', 'ARMATURE').object = arm
    obj.shape_key_add(name='Basis')
    for name, curve in curves.items():
        block = obj.shape_key_add(name=name)
        block.data[2].co.z += 1.
        for frame in range(start, end + 1):
            block.value = curve.evaluate(frame)
            block.keyframe_insert('value', frame=frame)
    return obj


def clips(ctx):
    """Each action as skeleton animation with its face curves, 30 frames a second, translations in centimetres."""
    arm, scene, out = ctx.arm, bpy.context.scene, []
    found = performances(ctx)
    rig = Rig.of(arm).read(arm)
    folder = core.STAGE / 'Clips'
    folder.mkdir(parents=True, exist_ok=True)
    scene.render.fps, scene.render.fps_base = 30, 1.
    for action in found:
        rig.write(arm)                  # A clip may move a few joints only. The others stand, whatever played before.
        arm.animation_data_create().action = action
        arm.animation_data.action_slot = body_slot(action)
        start, end = (int(round(v)) for v in action.frame_range)
        scene.frame_start, scene.frame_end = start, end
        faces = expressions(action)
        face = carrier(arm, faces, start, end) if faces else None
        first.choose(arm)
        for obj in parts(ctx):
            obj.select_set(obj is face)
        dest = folder / f'{action.name}.fbx'
        curves = [c for layer in action.layers for strip in layer.strips for bag in strip.channelbags for c in bag.fcurves
                  if c.data_path.endswith('location')]
        with Centimetres(ctx, meshes=False):
            stretch(curves, 100.)
            scene.frame_set(start)
            begun = time.time()
            # use_triangles stays off: in Blender 5.2 it flattens every face curve to zero.
            done = bpy.ops.export_scene.fbx(
                filepath=str(dest), object_types={'ARMATURE', 'MESH'}, use_triangles=False, bake_anim=True,
                bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True,
                bake_anim_use_all_bones=True, bake_anim_simplify_factor=0., path_mode='STRIP', **FBX)
            stretch(curves, .01)
        arm.animation_data.action = None
        if face:
            bpy.data.objects.remove(face, do_unlink=True)
        if done != {'FINISHED'}:
            raise RuntimeError(f'Clip export failed: {action.name}')
        without_paths(dest)
        fresh(dest, begun)
        out.append(dest)
        print('CLIP', dest.name, end - start + 1, 'frames', len(faces), 'face curves', flush=True)
    rig.write(arm)                      # back to the stance
    bpy.context.view_layer.update()
    return out


def stretch(curves, k):
    for curve in curves:
        for key in curve.keyframe_points:
            key.co[1] *= k
            key.handle_left[1] *= k
            key.handle_right[1] *= k
        curve.update()


# ------------------------------------------------------------------ native file

def blend(ctx):
    """The editable source with every texture packed."""
    folder = core.ART / 'rig'
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / f'{core.stem(ctx.p)}.blend'
    ctx.arm['occupation'], ctx.arm['height_m'] = ctx.p.role, ctx.p.height
    for obj in list(bpy.data.objects):
        if obj.name.startswith('Shadow'):
            bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.orphans_purge(do_recursive=True)
    ctx.scene.render.filepath = '//'                       # review pictures leave the folder of this computer here
    for image in bpy.data.images:
        if image.source == 'FILE' and image.users:
            if not image.packed_file:
                image.pack()
            image.filepath_raw = f'//textures/{Path(bpy.path.abspath(image.filepath)).name}'
        for packed in image.packed_files:                  # a packed picture remembers the folder it came from
            packed.filepath = f'//textures/{Path(packed.filepath).name}'
    for kind in ('meshes', 'armatures', 'objects', 'materials', 'node_groups', 'actions', 'collections'):
        for block in getattr(bpy.data, kind):              # so does a block that once came from a library
            if getattr(block, 'library_weak_reference', None):
                block.library_weak_reference.filepath = f'//{Path(block.library_weak_reference.filepath).name}'
    for space in (s for screen in bpy.data.screens for area in screen.areas for s in area.spaces):
        if space.type == 'FILE_BROWSER' and space.params:
            space.params.directory = b'/' * 1000           # a shorter text alone leaves the end of the old path in the file
            space.params.directory = b'//'
    begun = time.time()
    core.save(ctx, dest)
    fresh(dest, begun)
    print('BLEND', dest.name, round(dest.stat().st_size / 1e6, 1), 'MB', flush=True)
    return dest


FORMATS = {'glb': glb, 'fbx': fbx, 'clips': clips, 'blend': blend}      # the native file last: it repacks the images


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', type=int, nargs='+', required=True)
    ap.add_argument('--scenes', type=Path, default=core.SCENES)
    ap.add_argument('--only', nargs='+', choices=FORMATS, default=list(FORMATS))
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    for i in args.ids:
        ctx = core.open_person(i, args.scenes / f'{i:02d}.blend')
        gone = ready(ctx)
        if any(gone.values()):
            print('REMOVED faces without area', {k: n for k, n in gone.items() if n})
        stage_textures(ctx)
        for name, write in FORMATS.items():
            if name in args.only:
                write(ctx)


if __name__ == '__main__':
    main()
