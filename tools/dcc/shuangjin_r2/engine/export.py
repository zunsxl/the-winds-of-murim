"""Blender 5.2: what the lab needs from a person besides the delivered FBX.

    python -B ../slot.py blender engine/export.py -- --pinned --ids 10 19 24
    python -B ../slot.py blender engine/export.py -- --ids 24 [--scenes DIR] [--mesh] [--act]

Writes to Saved/ShuangjinR2/engine/fbx: the bind pose and the standing pose as one-frame clips,
every other action in the scene as its own clip, and landmarks measured on the posed mesh.
--mesh also exports the working scene itself, for people without a delivery yet, and beside it
<name>_Bare: the same person without equipment, with the brows in a slot of their own, so that
a picture can hide the hair and leave them.
--act performs the acting clip of face_act.py on a scene that does not hold it yet.
"""
import argparse
import json
from math import cos, pi, radians, sin
from pathlib import Path
import sys

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import core  # noqa: E402
import views  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
import guest  # noqa: E402

DEST = core.WORK / 'engine' / 'fbx'
COMMON = dict(use_selection=True, apply_unit_scale=True, apply_scale_options='FBX_SCALE_NONE', axis_forward='-Z',
              axis_up='Y', use_space_transform=True, bake_space_transform=False, add_leaf_bones=False,
              use_armature_deform_only=False)


def select(*objects):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]


def flip(v):
    """Centimetres in Unreal axes: Blender's Y is mirrored, the person faces +Y."""
    return [round(100 * v.x, 3), round(-100 * v.y, 3), round(100 * v.z, 3)]


def joints(arm):
    return {b.name: flip(arm.matrix_world @ b.head) for b in arm.pose.bones}


def hua_yan(path):
    """Her scene in the shape of core.open_person."""
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    body = max((o for o in arm.children_recursive if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
    return core.Context(guest.HUA_YAN, bpy.context.scene, arm.users_collection[0], arm, body, None, None)


def nose(ctx):
    """The tip of the nose. Hua Yan's face shares a slot with her body, so hers is the foremost point of the middle face."""
    if ctx.p is not guest.HUA_YAN:
        return views.nose(ctx)
    v = core.vertices(ctx.body)
    v = v[(abs(v[:, 0]) < .018) & (v[:, 2] > .84 * ctx.p.height) & (v[:, 2] < .92 * ctx.p.height)]
    head = ctx.arm.pose.bones['head']
    return ctx.arm.matrix_world @ head.matrix @ head.bone.matrix_local.inverted() @ Vector(v[v[:, 1].argmin()])


def landmarks(ctx):
    bones, world = ctx.arm.pose.bones, ctx.arm.matrix_world
    data = dict(id=ctx.p.i, key=ctx.p.key, height_cm=round(ctx.p.height * 100, 2), nose=flip(nose(ctx)))
    for side in ('l', 'r'):
        data['hand_' + side] = flip(world @ bones['middle_01_' + side].head)
        data['wrist_' + side] = flip(world @ bones['hand_' + side].head)
    data['joints'] = joints(ctx.arm)
    return data


def write(path, **options):
    path.parent.mkdir(parents=True, exist_ok=True)
    if bpy.ops.export_scene.fbx(filepath=str(path), **COMMON, **options) != {'FINISHED'}:
        raise RuntimeError(f'Export failed: {path}')
    print('WROTE', path.name, flush=True)


def outward(obj):
    """Blender draws both sides of a face and Unreal culls the back. Turn an inside-out eye round, and say so."""
    me, turned = obj.data, 0
    for slot, mat in enumerate(me.materials):
        if not mat or mat.name.split('.')[0] not in ('M_SJ2_Eye', 'M_SJ2_EyeWet'):
            continue
        for side in (-1, 1):
            faces = [f for f in me.polygons if f.material_index == slot and f.center.x * side > 0]
            ahead = sorted(faces, key=lambda f: f.center.y)[:max(1, len(faces) // 4)]
            if ahead and sum(f.normal.y for f in ahead) > 0:
                turned += len(faces)
                for f in faces:
                    f.flip()
    if turned:
        me.update()
        print(f'WARNING {obj.name}: {turned} eye faces point into the head. The delivery must be fixed.', flush=True)


def mesh(ctx, stem, tip):
    """The bind pose in centimetres with all UV sets, the Dye colour and face shapes, whole and bare. Returns the
    material slots of both."""
    arm, parts = ctx.arm, [o for o in ctx.collection.objects if o.type == 'MESH' and o.parent == ctx.arm]
    select(arm, *parts)
    arm.data.pose_position = 'REST'
    core.triangles(parts)
    for obj in parts:
        outward(obj)
        obj.data.transform(Matrix.Scale(100., 4), shape_keys=True)
        if 'Dye' in obj.data.color_attributes:
            obj.data.color_attributes.active_color = obj.data.color_attributes['Dye']
    arm.data.transform(Matrix.Scale(100., 4))
    bpy.context.scene.unit_settings.scale_length = .01
    bpy.context.view_layer.update()              # or the joints are written where they were in metres
    whole = person_file(DEST / f'{stem}.fbx', parts)
    parts = [o for o in parts if not o.name.endswith('_Equipment')]
    for obj in parts:
        if obj.name.endswith('_Hair'):
            split_brows(obj, tip)
    select(arm, *parts)
    return whole, person_file(DEST / f'{stem}_Bare.fbx', parts)


def person_file(path, parts):
    write(path, object_types={'ARMATURE', 'MESH'}, use_mesh_modifiers=True, use_triangles=False,
          mesh_smooth_type='FACE', colors_type='LINEAR', prioritize_active_color=True, bake_anim=False,
          path_mode='STRIP', embed_textures=False)
    return sorted({obj.data.materials[f.material_index].name for obj in parts for f in obj.data.polygons})


def split_brows(obj, tip):
    """Cards rooted above the eyes and below the hairline move to a slot of their own. `tip` is the nose in the bind pose."""
    layer = obj.data.attributes.get('root_at')
    if layer is None:
        return
    slot = len(obj.data.materials)
    brow = obj.data.materials[0].copy()
    brow.name = 'M_SJ2_Brow'
    obj.data.materials.append(brow)
    for face in obj.data.polygons:
        x, y, z = Vector(layer.data[face.vertices[0]].vector) - tip
        if abs(x) < .068 and y < .078 and .045 < z < .083:
            face.material_index = slot


def look_around():
    """A stand-in for people without an acting clip: one breath and a slow turn of the head, 4 s."""
    steps = []
    for k in range(121):
        t = k / 120.
        turn, nod = sin(2 * pi * t) * sin(pi * t) ** .5, .5 - .5 * cos(4 * pi * t)
        steps.append(dict(head=(radians(3 * nod), radians(20 * turn), 0.), neck_01=(0., radians(10 * turn), 0.),
                          spine_03=(radians(-1.2 * nod), 0., 0.)))
    return steps


def pace(feet):
    """How fast a walk on the spot would cover the ground, in cm a second: as fast as the standing foot slides back."""
    speeds = []
    for path in zip(*feet):
        low = min(p.z for p in path)
        speeds += [abs(b.y - a.y) * 3000. for a, b in zip(path, path[1:]) if max(a.z, b.z) < low + .008]
    return round(sorted(speeds)[len(speeds) // 2], 1)


def expressions(action, first, last):
    """The face shape curves of an action as {shape: value per frame}. Every part of a face carries the same ones."""
    return {c.data_path.split('"')[1]: [c.evaluate(f) for f in range(first, last + 1)]
            for layer in action.layers for strip in layer.strips for bag in strip.channelbags for c in bag.fcurves
            if c.data_path.startswith('key_blocks[')}


def sample(ctx):
    """Every action as {clip: (poses, face shapes)}, read before the rig is scaled. Joint locations are in metres.
    Then where the joints are halfway through each, which verify.py compares with the clip in Unreal, and the pace."""
    arm, scene, found, speed = ctx.arm, bpy.context.scene, {}, 0.
    halfway = dict(Bind=dict(frame=0, joints={b.name: flip(arm.matrix_world @ b.head_local) for b in arm.data.bones}))
    read = lambda: {b.name: (b.location.copy(), b.matrix_basis.to_quaternion(), b.scale.copy()) for b in arm.pose.bones}
    arm.data.pose_position = 'POSE'
    stand = {b.name: b.matrix_basis.copy() for b in arm.pose.bones}
    found['Bind'] = [{b.name: (Vector(), Quaternion(), Vector((1., 1., 1.))) for b in arm.pose.bones}] * 2, {}
    found['Stand'] = [read()] * 2, {}
    data = arm.animation_data
    current = data.action if data else None
    for action in list(bpy.data.actions):
        if not action.slots or not any(s.target_id_type in ('OBJECT', 'UNSPECIFIED') for s in action.slots):
            continue
        # A clip that keys only some joints, such as the acting clip, must not keep the end of the clip before it.
        arm.animation_data_create().action = None
        for bone in arm.pose.bones:
            bone.matrix_basis = stand[bone.name]
        arm.animation_data.action = action
        arm.animation_data.action_slot = action.slots[0]
        first, last = (int(round(v)) for v in action.frame_range)
        if last <= first:
            continue
        poses, feet = [], []
        for frame in range(first, last + 1):
            scene.frame_set(frame)
            poses.append(read())
            feet.append([arm.matrix_world @ arm.pose.bones[n].head for n in ('foot_l', 'foot_r')])
        name = action.name.removeprefix('A_').split('_')[-1]
        speed = pace(feet) if name == 'Walk' else speed
        found[name] = poses, expressions(action, first, last)
        scene.frame_set(first + len(poses) // 2)
        halfway[name] = dict(frame=len(poses) // 2, joints=joints(arm))
    if arm.animation_data:
        arm.animation_data.action = current
    if len(found) == 2:
        rest, trial = found['Stand'][0][0], []
        for step in look_around():
            pose = dict(rest)
            for name, angles in step.items():
                loc, turn, size = rest[name]
                pose[name] = (loc, turn @ Euler(angles).to_quaternion(), size)
            trial.append(pose)
        found['Look'] = trial, {}
    return found, halfway, speed


def messenger(arm, shapes):
    """One triangle that carries the curves of the face shapes. An FBX file has nowhere else to keep them, and Unreal
    matches them to the face by name."""
    data = bpy.data.meshes.new('Curves')
    data.from_pydata([(0., 0., 0.), (1., 0., 0.), (0., 1., 0.)], [], [(0, 1, 2)])
    obj = bpy.data.objects.new('Curves', data)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = arm
    obj.vertex_groups.new(name=arm.data.bones[0].name).add((0, 1, 2), 1., 'REPLACE')
    obj.modifiers.new('Deform', 'ARMATURE').object = arm
    obj.shape_key_add(name='Basis')
    for name, values in shapes.items():
        key = obj.shape_key_add(name=name)
        key.data[2].co.z += 1.
        key.slider_min = -1.
        for k, value in enumerate(values, 1):
            key.value = value
            key.keyframe_insert('value', frame=k)
    return obj


def clips(ctx, stem, scaled, found):
    """Write each clip at 30 frames a second, face shapes included. Returns the frame counts."""
    arm, scene = ctx.arm, bpy.context.scene
    select(arm)
    arm.data.pose_position = 'POSE'
    if not scaled:
        scene.unit_settings.scale_length = .01
        arm.data.transform(Matrix.Scale(100., 4))
        bpy.context.view_layer.update()
    scene.render.fps, scene.render.fps_base = 30, 1.
    for b in arm.pose.bones:
        b.rotation_mode = 'QUATERNION'
    arm.animation_data_create().action = None
    for name, (poses, shapes) in found.items():
        action = bpy.data.actions.new('Export ' + name)
        arm.animation_data.action = action
        for k, pose in enumerate(poses, 1):
            for b in arm.pose.bones:
                loc, turn, size = pose[b.name]
                if k > 1 and turn.dot(b.rotation_quaternion) < 0:
                    turn = -turn
                b.location, b.rotation_quaternion, b.scale = loc * 100., turn, size
                b.keyframe_insert('location', frame=k)
                b.keyframe_insert('rotation_quaternion', frame=k)
        scene.frame_start, scene.frame_end = 1, len(poses)
        scene.frame_set(1)
        carrier = messenger(arm, shapes) if shapes else None
        select(arm, *([carrier] if carrier else []))
        write(DEST / f'A_{stem}_{name}.fbx', object_types={'ARMATURE', 'MESH'}, bake_anim=True, bake_anim_use_nla_strips=False,
              bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_use_all_bones=True,
              bake_anim_simplify_factor=0., path_mode='STRIP')
        if carrier:
            bpy.data.objects.remove(carrier, do_unlink=True)
    return {name: len(poses) for name, (poses, _) in found.items() if name not in ('Bind', 'Stand')}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', type=int, nargs='+', required=True)
    ap.add_argument('--pinned', action='store_true')
    ap.add_argument('--mesh', action='store_true')
    ap.add_argument('--act', action='store_true')
    ap.add_argument('--scenes', type=Path, default=guest.RIGS)
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    for i in args.ids:
        source = 'pinned' if args.pinned else 'r2'
        path, stem = guest.scene(i, source, args.scenes), guest.stem(i, source)
        ctx = hua_yan(path) if i == guest.HUA_YAN.i else core.open_person(i, path)
        acted = None
        if args.act:
            import face_act
            act = {**face_act.DEFAULT, **ctx.settings('face').get('act', {})}['name']
            if f'A_SJ2_{i:02d}_{act}' not in bpy.data.actions:
                face_act.apply(ctx)
                acted = act
        data = landmarks(ctx)
        data['acted'] = acted                    # the scene did not hold this clip, so a delivered one may act otherwise
        found, data['halfway'], data['pace'] = sample(ctx)
        if args.act and not any(shapes for _, shapes in found.values()):
            raise RuntimeError(f'{stem} has no clip with face shapes')
        for obj in (o for o in ctx.collection.objects if o.type == 'MESH' and o.data.shape_keys):
            obj.data.shape_keys.animation_data_clear()              # the bind pose has a face at rest
            for key in obj.data.shape_keys.key_blocks[1:]:
                key.value = 0.
        data['shapes'] = {name: {k: round(max(map(abs, v)), 4) for k, v in shapes.items()}
                          for name, (_, shapes) in found.items() if shapes}
        if args.mesh:
            head = ctx.arm.pose.bones['head']
            tip = head.bone.matrix_local @ head.matrix.inverted() @ ctx.arm.matrix_world.inverted() @ nose(ctx)
            data['slots'], data['bare_slots'] = mesh(ctx, stem, tip)
        data['frames'] = clips(ctx, stem, args.mesh, found)
        (DEST / f'{stem}.json').write_text(json.dumps(data, indent=1) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
