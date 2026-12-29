"""Blender: add the loose hair chains to a copy of the pinned Hua Yan study, save it and export the skeletal FBX.

  python tools/shuangjin/common/dcc.py blender tools/dcc/hero/character/build_rig.py

Run read_source.py, hair_weights.py, sandal_weights.py, hip_weights.py and shading_data.py first. Loose hair gets
joints and weights. The sandals and ankles keep the heel on the foot, and the hip blend keeps the legs independent.
Use --no-sandals to omit the sandal edit from the export.
"""
import json
import re
import struct
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from clean_blend import clean  # noqa: E402
SOURCE = ROOT / 'ArtSource/Characters/Shuangjin/HuaYan/SK_HuaYan_Shuangjin.blend'
DEST = ROOT / 'ArtSource/Characters/HuaYanHero/SK_HuaYan.blend'
FBX = ROOT / 'Staging/Characters/HuaYan/SK_HuaYan.fbx'
PROXY = ROOT / 'Staging/Characters/HuaYan/SK_HuaYan_Collision.fbx'
COLLIDERS = ('pelvis', 'spine_03', 'spine_05', 'neck_01', 'head',
             *(f'{joint}_{side}' for joint in ('upperarm', 'lowerarm', 'thigh', 'calf', 'foot') for side in 'lr'))
WORK = ROOT / 'Saved/HeroTeam/character/work'
PARTS = {'BodyClean': 'body', 'HuaYan_Lashes': 'strands'}


def add_joints(arm, rows):
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    bones = arm.data.edit_bones
    for name, parent, head, tail in rows:
        bone = bones.new(name)
        bone.head, bone.tail = Vector(head), Vector(tail)
        bone.align_roll(Vector((0., 1., 0.)))
        bone.parent = bones[parent]
        bone.use_connect = False
        bone.use_deform = True
    bpy.ops.object.mode_set(mode='OBJECT')
    group = arm.data.collections.new('Loose hair')
    for name, *_ in rows:
        group.assign(arm.data.bones[name])


def set_weights(obj, weights, loose, names):
    for name in names:
        if name not in obj.vertex_groups:
            obj.vertex_groups.new(name=name)
    groups = [obj.vertex_groups[name] for name in names]
    index = {group.index: group for group in obj.vertex_groups}
    for vert in np.nonzero(loose)[0].tolist():
        for old in [entry.group for entry in obj.data.vertices[vert].groups]:
            index[old].remove([vert])
        for joint in np.nonzero(weights[vert])[0].tolist():
            groups[joint].add([vert], float(weights[vert, joint]), 'REPLACE')


def refine(path, parts, joints):
    """Write exact float64 bind matrices. The exporter's float32 inverses make the FBX SDK rebuild the pose.

    Same method as tools/dcc/shuangjin_npc/fbx_pose.py, for any joint count.
    """
    raw = bytearray(path.read_bytes())
    tables = []
    for label in (b'Transform', b'TransformLink', b'TransformAssociateModel', b'Matrix'):
        key = bytes([len(label)]) + label + b'd' + struct.pack('<III', 16, 0, 128)
        found = [m.end() for m in re.finditer(re.escape(key), raw)]
        if len(found) != parts * (joints + 2 if label == b'Matrix' else joints):
            raise ValueError(f'Unexpected {label} count {len(found)}')
        tables.append(found)

    def read(where):
        return np.array([np.frombuffer(raw, '<f8', 16, offset=i).reshape(4, 4).T for i in where])

    inverse, link, model, pose = tables
    joint, base = read(link), read(model)
    pose = np.array(pose).reshape(parts, joints + 2)[:, 2:].ravel()
    if not np.allclose(joint, read(pose), atol=1e-8):
        raise ValueError('Pose order differs from cluster order')
    a, scale, b = np.linalg.svd(joint[:, :3, :3])
    if np.max(np.abs(scale - 1.)) > .0005:
        raise ValueError('Unexpected bone scale')
    joint[:, :3, :3] = a @ b
    exact = np.linalg.solve(joint, base)
    if np.max(np.abs(read(inverse) - exact)) > .05:
        raise ValueError('Unexpected bind deviation')
    for where, values in ((pose, joint), (link, joint), (inverse, exact)):
        for offset, matrix in zip(where, values):
            raw[offset:offset + 128] = matrix.T.astype('<f8').tobytes()
    path.write_bytes(raw)


def forget_folder(path):
    """Replace this computer's project folder in the file by a relative path of the same length, so no offset moves."""
    raw = path.read_bytes()
    for folder in {str(ROOT), ROOT.as_posix()}:
        plain = folder.encode() + folder[2:3].encode()
        neutral = (b'.' + folder[2:3].encode()) * (len(plain) // 2) + folder[2:3].encode() * (len(plain) % 2)
        raw = raw.replace(plain, neutral)
    if str(Path.home()).encode() in raw or Path.home().as_posix().encode() in raw:
        raise ValueError(f'{path.name} still names a personal folder')
    path.write_bytes(raw)


def split_sections(shading):
    """Give eyes, solid hair and fine strands their own section in the export only. The saved rig keeps the source slots."""
    for name, rules in (('BodyClean', (('M_SJ_HuaYan_Hair', shading['hair']), ('M_SJ_HuaYan_Eye', shading['eye']))),
                        ('HuaYan_Lashes', (('M_SJ_HuaYan_Strands', ~shading['lash']),))):
        mesh = bpy.data.objects[name].data
        mesh.calc_loop_triangles()
        owner = np.empty(len(mesh.loop_triangles), 'i4')
        mesh.loop_triangles.foreach_get('polygon_index', owner)
        for slot, chosen in rules:
            mesh.materials.append(bpy.data.materials.new(slot))
            for face in np.unique(owner[chosen]).tolist():
                mesh.polygons[face].material_index = len(mesh.materials) - 1
    body = bpy.data.objects['BodyClean'].data
    flow = body.color_attributes.new('Flow', 'FLOAT_COLOR', 'CORNER')  # strand direction, see shading_data.py
    flow.data.foreach_set('color', shading['colour'].ravel())
    body.color_attributes.active_color = flow


def collision_proxy(arm, joints):
    """One small box per colliding joint. Unreal makes exactly these bodies, then the importer sizes them."""
    half, verts, faces, owner = 14., [], [], []
    corners = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    for name in joints:
        centre, base = arm.data.bones[name].head_local, len(verts)
        verts += [tuple(centre[i] + half * c[i] for i in range(3)) for c in corners]
        faces += [tuple(base + i for i in face) for face in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6),
                                                             (0, 2, 6, 4), (1, 5, 7, 3))]
        owner += [name] * 8
    mesh = bpy.data.meshes.new('Collision')
    mesh.from_pydata(verts, [], faces)
    mesh.uv_layers.new(name='UVMap')
    mesh.materials.append(bpy.data.materials.new('Collision'))
    obj = bpy.data.objects.new('Collision', mesh)
    bpy.context.scene.collection.objects.link(obj)
    for i, name in enumerate(owner):
        (obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)).add([i], 1., 'REPLACE')
    obj.modifiers.new('Armature', 'ARMATURE').object = arm
    return obj


def write_fbx(path, pieces, parts, joints):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in pieces:
        obj.select_set(True)
    bpy.ops.export_scene.fbx(
        filepath=str(path), use_selection=True, object_types={'ARMATURE', 'MESH'}, apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_NONE', axis_forward='-Z', axis_up='Y', use_space_transform=True,
        bake_space_transform=False, use_mesh_modifiers=True, use_triangles=True, mesh_smooth_type='FACE',
        colors_type='LINEAR', prioritize_active_color=True, add_leaf_bones=False, use_armature_deform_only=False,
        bake_anim=False, path_mode='STRIP', embed_textures=False)
    refine(path, parts, joints)
    forget_folder(path)


def export(arm):
    """Centimetres in both skeleton and skin, so the root carries no scale."""
    FBX.parent.mkdir(parents=True, exist_ok=True)
    skins = list(arm.children)
    for obj in (arm, *skins):
        obj.data.transform(Matrix.Scale(100., 4))
    bpy.context.view_layer.objects.active = arm
    bpy.context.scene.unit_settings.scale_length = .01
    arm.data.pose_position = 'REST'
    bpy.context.view_layer.update()
    count = len(arm.data.bones)
    write_fbx(FBX, [arm, *skins], len(skins), count)
    proxy = collision_proxy(arm, COLLIDERS)
    proxy.parent = arm
    write_fbx(PROXY, [arm, proxy], 1, count)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    arm = bpy.data.objects['Armature']
    rows = json.loads((WORK / 'joints.json').read_text(encoding='utf8'))
    data = np.load(WORK / 'weights.npz')
    if 'body_hip' not in data:
        raise SystemExit('Run hip_weights.py after sandal_weights.py before building the playable rig')
    names = [str(n) for n in data['names']]
    add_joints(arm, rows)
    for name, key in PARTS.items():
        set_weights(bpy.data.objects[name], data[key], data[key + '_loose'], names)
    if '--no-sandals' not in sys.argv:
        set_weights(bpy.data.objects['BodyClean'], data['body'], data['body_sandal'], names)
    set_weights(bpy.data.objects['BodyClean'], data['body'], data['body_hip'], names)
    DEST.parent.mkdir(parents=True, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(DEST), compress=True, relative_remap=True)
    clean(DEST)
    split_sections(np.load(WORK / 'shading.npz'))
    export(arm)
    print('HERO rig', len(arm.data.bones), 'joints', DEST.name, FBX.name, FBX.stat().st_size, flush=True)


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    main()
