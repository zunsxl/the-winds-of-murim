"""Key the built poses on the rig, export one FBX per clip and read each file back. The rig file is never saved.

  python tools/shuangjin/common/dcc.py blender tools/dcc/hero/animation/export_clips.py <rig.blend> <work folder> <output folder> [clips]
"""
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

FPS = 60
TO_BLENDER = np.array([[0., 1., 0.], [-1., 0., 0.], [0., 0., 1.]])
FOLLOW = {"ik_foot_l": "foot_l", "ik_foot_r": "foot_r", "ik_hand_gun": "hand_r", "ik_hand_l": "hand_l", "ik_hand_r": "hand_r"}


def pose_matrices(names, rest, turn, at):
    """Armature-space joint matrices in centimetres, frames x joints x 4 x 4."""
    out = np.zeros((*turn.shape[:2], 4, 4))
    out[..., :3, :3] = TO_BLENDER @ turn @ TO_BLENDER.T @ rest[:, :3, :3]
    out[..., :3, 3] = at @ TO_BLENDER.T
    out[..., 3, 3] = 1.
    for bone, source in FOLLOW.items():
        out[:, names.index(bone)] = out[:, names.index(source)]
    return out


def quaternions(m):
    q = np.array([Matrix(k.tolist()).to_quaternion() for k in m])
    for i in range(1, len(q)):
        if q[i] @ q[i - 1] < 0:
            q[i] *= -1
    return q


def key(arm, names, rest, world, action_name):
    parents = [names.index(arm.data.bones[n].parent.name) if arm.data.bones[n].parent else -1 for n in names]
    action = bpy.data.actions.new(action_name)
    arm.animation_data_create().action = action
    frames = np.arange(len(world), dtype="f4")
    inverse = np.linalg.inv(rest)
    for j, name in enumerate(names):
        p = parents[j]
        local_rest = rest[j] if p < 0 else inverse[p] @ rest[j]
        local = world[:, j] if p < 0 else np.linalg.inv(world[:, p]) @ world[:, j]
        basis = np.linalg.inv(local_rest) @ local
        moves = name == "pelvis" or name in FOLLOW
        if not moves and np.abs(basis[:, :3, 3]).max() > 1e-3:
            raise ValueError(f"{action_name} stretches {name}")
        channels = [("rotation_quaternion", quaternions(basis[:, :3, :3]))]
        if moves:
            channels.append(("location", basis[:, :3, 3]))
        arm.pose.bones[name].rotation_mode = "QUATERNION"
        for path, values in channels:
            for i in range(values.shape[1]):
                curve = action.fcurve_ensure_for_datablock(arm, f'pose.bones["{name}"].{path}', index=i)
                curve.keyframe_points.add(len(frames))
                curve.keyframe_points.foreach_set("co", np.stack([frames, values[:, i]], 1).astype("f4").ravel())
                curve.keyframe_points.foreach_set("interpolation", [1] * len(frames))  # linear between baked frames
                curve.update()
    return action


def export(arm, path, frames):
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 0, frames - 1
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    result = bpy.ops.export_scene.fbx(
        filepath=str(path), use_selection=True, object_types={"ARMATURE"}, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Z", axis_up="Y", use_space_transform=True, bake_space_transform=False, add_leaf_bones=False,
        use_armature_deform_only=False, bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_step=1., bake_anim_simplify_factor=0.)
    if result != {"FINISHED"}:
        raise RuntimeError(f"Export failed for {path.name}")


def forget_paths(path):
    """Blender writes the full path of the open file into the FBX. Keep the file name and blank the folders, at the same length."""
    raw = path.read_bytes()
    full = bpy.data.filepath.encode("utf8")
    raw = raw.replace(full, Path(bpy.data.filepath).name.encode("utf8").ljust(len(full)))
    if str(Path.home()).encode("utf8") in raw:
        raise ValueError(f"{path.name} still holds a local path")
    path.write_bytes(raw)


def read_back(path, names, rest, frames, out):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=True, anim_offset=0.)
    arm = next(o for o in set(bpy.data.objects) - before if o.type == "ARMATURE")
    scene = bpy.context.scene
    got = np.zeros((frames, len(names), 4, 4))
    for f in range(frames):
        scene.frame_set(f)
        world = arm.matrix_world
        for j, name in enumerate(names):
            got[f, j] = world @ arm.pose.bones[name].matrix
    missing = [b.name for b in arm.data.bones if b.name not in names]
    # The importer works in metres through its object scale. Compare in centimetres and as pure rotations.
    size = np.linalg.norm(got[0, 0, :3, 0])
    got[..., :3, :3] /= size
    got[..., :3, 3] /= size
    turn = TO_BLENDER.T @ (got[..., :3, :3] @ np.swapaxes(rest[:, :3, :3], -1, -2)) @ TO_BLENDER
    np.savez(out, turn=turn, at=got[..., :3, 3] @ TO_BLENDER)
    for o in set(bpy.data.objects) - before:
        bpy.data.objects.remove(o, do_unlink=True)
    return missing


def main(rig, work, dest, only=""):
    work, dest = Path(work), Path(dest)
    (work / "exported").mkdir(exist_ok=True)
    dest.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=rig, load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    for obj in [o for o in bpy.data.objects if o is not arm]:
        bpy.data.objects.remove(obj, do_unlink=True)
    for action in list(bpy.data.actions):
        bpy.data.actions.remove(action)
    # Loose hair moves on its own in the game, so no clip may carry a track for it.
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for bone in [b for b in arm.data.edit_bones if b.name.startswith("hair_")]:
        arm.data.edit_bones.remove(bone)
    bpy.ops.object.mode_set(mode="OBJECT")
    # Centimetres in the joints themselves, exactly as the mesh FBX is written, so the root carries no scale.
    arm.data.transform(Matrix.Scale(100., 4))
    scene.unit_settings.scale_length = .01
    scene.render.fps, scene.render.fps_base = FPS, 1.
    names = [k["name"] for k in json.loads((work / "rig.json").read_text(encoding="utf8"))]
    rest = np.array([arm.data.bones[n].matrix_local for n in names], float)
    for source in sorted((work / "poses").glob("*.npz")):
        if only and not any(source.stem.startswith(k) for k in only.split(",")):
            continue
        data = np.load(source)
        world = pose_matrices(names, rest, data["turn"], data["at"])
        name = f"A_HuaYan_{source.stem}"
        action = key(arm, names, rest, world, name)
        path = dest / f"{name}.fbx"
        export(arm, path, len(world))
        forget_paths(path)
        extra = read_back(path, names, rest, len(world), work / "exported" / source.name)
        if extra:
            raise ValueError(f"{name} carries joints it must not key: {extra[:4]}")
        arm.animation_data.action = None
        bpy.data.actions.remove(action)
        print("EXPORTED", name, len(world), "frames", path.stat().st_size // 1024, "KiB", flush=True)


main(*sys.argv[sys.argv.index("--") + 1:])
