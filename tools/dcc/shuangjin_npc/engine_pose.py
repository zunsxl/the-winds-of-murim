"""Inspect the Blender standing poses in the private Unreal study project."""
import json
from math import dist
import os
from pathlib import Path
import sys

import unreal as ue

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from engine_check import LAB, PEOPLE

BASE = '/Game/Residents'
FOLDER = LAB.parent / 'pose'
ASSET = ue.EditorAssetLibrary


def name(p):
    return 'A_' + p.stem.removeprefix('SK_')


def component_point(pose, key):
    bone = ue.AnimPoseExtensions.get_bone_pose(pose, key, ue.AnimPoseSpaces.WORLD)
    xyz = bone.translation
    return [xyz.x, xyz.y, xyz.z]


def ingest(p, mesh):
    label = name(p)
    task = ue.AssetImportTask()
    task.filename = str(FOLDER / (label + '.fbx'))
    task.destination_path = BASE + '/Inspection'
    task.destination_name = label
    task.automated = task.save = task.replace_existing = task.replace_existing_settings = True
    ui = ue.FbxImportUI()
    ui.automated_import_should_detect_type = False
    ui.mesh_type_to_import = ue.FBXImportType.FBXIT_ANIMATION
    ui.skeleton = mesh.skeleton
    ui.import_mesh = False
    ui.import_animations = True
    ui.import_materials = ui.import_textures = ui.create_physics_asset = False
    data = ui.anim_sequence_import_data
    data.convert_scene = data.convert_scene_unit = True
    data.force_front_x_axis = False
    data.import_uniform_scale = 1.
    task.options = ui
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    result, = [a for a in task.get_objects() if isinstance(a, ue.AnimSequence)]
    if result.get_name() != label or not ASSET.save_loaded_asset(result, only_if_is_dirty=False):
        raise ValueError('Unexpected asset ' + result.get_name())
    return result


def inspect(p, sample):
    xyz = json.loads((FOLDER / (p.stem + '.json')).read_text(encoding='utf8'))
    opts = ue.AnimPoseEvaluationOptions()
    pose = ue.AnimPoseExtensions.get_anim_pose_at_frame(sample, 0, opts)
    names = {str(b) for b in ue.AnimPoseExtensions.get_bone_names(pose)}
    if names != set(xyz):
        raise ValueError('Unexpected bones ' + str(names.symmetric_difference(xyz)))
    delta = {}
    for k, (x,y,z) in xyz.items():
        point = component_point(pose,k)
        # The FBX conversion reverses Blender's Y coordinate.
        delta[k] = dist(point, [x,-y,z]) * 10.
        if k == 'hand_l':
            ue.log(f'SJ_HAND {p.stem} {x,y,z} -> {point}')
    key = max(delta,key=delta.get)
    if delta[key] > 1.:
        raise ValueError(f'{p.stem} {key} diverged by {delta[key]} mm')
    return dict(asset=p.stem, joints=len(names), max_joint_error_mm=round(delta[key],4))


def run():
    project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
    if project != LAB.resolve():
        raise RuntimeError('Use the private inspection project')
    selected = set(map(int,os.getenv('SJ_SELECT','').split()))
    check = os.getenv('SJ_REOPEN','0') == '1'
    records = []
    for p in PEOPLE:
        if selected and p.i not in selected:
            continue
        mesh = ASSET.load_asset(f'{BASE}/{p.key}/{p.stem}')
        if check:
            sample = ASSET.load_asset(f'{BASE}/Inspection/{name(p)}')
        else:
            sample = ingest(p,mesh)
        if not isinstance(sample,ue.AnimSequence) or sample.get_editor_property('skeleton') != mesh.skeleton:
            raise ValueError('Missing pose on ' + p.stem)
        row = inspect(p,sample)
        ue.log('SJ_POSE ' + json.dumps(row))
        records.append(row)
    dest = 'ue_pose_reopen.json' if check else 'ue_pose_import.json'
    (LAB.parent / dest).write_text(json.dumps(records,indent=2) + '\n',encoding='utf8')
    ue.log(f'SJ_OK {len(records)} inspected poses')


if __name__ == '__main__':
    run()
