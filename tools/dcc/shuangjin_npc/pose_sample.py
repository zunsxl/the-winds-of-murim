"""Export the standing study as inspection data inside the temporary lab only."""
import argparse
import json
from pathlib import Path
import sys

import bpy
from mathutils import Matrix

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from roster import PEOPLE
import studio


def sample(person):
    source = studio.ART / 'rig' / (person.stem + '.blend')
    folder = studio.REVIEW / 'pose'
    folder.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
    arm, = [item for item in bpy.context.scene.objects if item.type == 'ARMATURE']
    if arm.name != 'Armature' or arm.data.pose_position != 'POSE':
        raise ValueError('Unexpected native pose ' + person.stem)
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end, sc.render.fps = 1, 2, 30
    sc.frame_set(1)
    # Measure the actual posed skeleton independently of export or unit conversion.
    original = {b.name: [round(100 * i, 6) for i in b.head] for b in arm.pose.bones}
    (folder / (person.stem + '.json')).write_text(json.dumps(original), encoding='utf8')
    sc.unit_settings.scale_length = .01
    arm.data.transform(Matrix.Scale(100., 4))
    for b in arm.pose.bones:
        b.location *= 100
    bpy.context.view_layer.update()
    path = folder / ('A_' + person.stem.removeprefix('SK_') + '.fbx')
    result = bpy.ops.export_scene.fbx(
        filepath=str(path), use_selection=True, object_types={'ARMATURE'},
        apply_unit_scale=True, apply_scale_options='FBX_SCALE_NONE', axis_forward='-Z',
        axis_up='Y', use_space_transform=True, bake_space_transform=False,
        add_leaf_bones=False, use_armature_deform_only=False, bake_anim=True,
        bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True, bake_anim_use_all_bones=True,
        bake_anim_simplify_factor=0., path_mode='STRIP')
    if result != {'FINISHED'}:
        raise ValueError('Sample export failed ' + path.stem)
    print('POSE', person.stem, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ids', type=int, nargs='*')
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    for i in args.ids or range(1, 25):
        sample(PEOPLE[i-1])


if __name__ == '__main__':
    main()
