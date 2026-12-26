"""Unreal 5.8 Python commandlet for the isolated Shuangjin FBX review project."""
import json
import os
from pathlib import Path
import sys

import unreal as ue

ROOT = Path(__file__).resolve().parents[3]
ART = ROOT / 'ArtSource' / 'Characters' / 'Shuangjin'
STAGE = ROOT / 'Staging' / 'Characters' / 'Shuangjin'
LAB = ROOT / 'Saved' / 'ShuangjinNPC' / 'Lab'
HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from roster import PEOPLE


def import_one(person, folder):
    asset = person.stem
    task = ue.AssetImportTask()
    task.filename = str(STAGE / 'FBX' / (asset + '.fbx'))
    task.destination_path = folder
    task.destination_name = asset
    task.automated = True
    task.save = True
    task.replace_existing = True
    task.replace_existing_settings = True
    options = ue.FbxImportUI()
    options.automated_import_should_detect_type = False
    options.mesh_type_to_import = ue.FBXImportType.FBXIT_SKELETAL_MESH
    options.import_as_skeletal = True
    options.import_mesh = True
    options.import_textures = False
    options.import_materials = False
    options.import_animations = False
    options.create_physics_asset = False
    data = options.skeletal_mesh_import_data
    data.convert_scene = True
    data.convert_scene_unit = True
    data.force_front_x_axis = False
    data.import_uniform_scale = 1.
    data.import_mesh_lods = False
    data.vertex_color_import_option = ue.VertexColorImportOption.REPLACE
    data.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    task.options = options
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    objects = [obj for obj in task.get_objects() if isinstance(obj, ue.SkeletalMesh)]
    if len(objects) != 1:
        raise ValueError(f'{asset} imported {len(objects)} skeletal meshes')
    mesh = objects[0]
    editor = ue.get_editor_subsystem(ue.SkeletalMeshEditorSubsystem)
    for level in (1, 2):
        path = STAGE / f'LOD{level}' / (asset + '.fbx')
        imported = editor.import_lod(mesh, level, str(path))
        if imported != level:
            raise ValueError(f'{asset} failed to attach LOD{level}, got {imported}')
    for package in (mesh.skeleton, mesh):
        if not ue.EditorAssetLibrary.save_loaded_asset(package, only_if_is_dirty=False):
            raise RuntimeError('Cannot save scratch asset ' + package.get_name())
    return mesh


def inspect(person, mesh):
    if not isinstance(mesh, ue.SkeletalMesh):
        raise ValueError('No skeletal asset for ' + person.stem)
    editor = ue.get_editor_subsystem(ue.SkeletalMeshEditorSubsystem)
    bones = [str(n) for n in ue.AnimPoseExtensions.get_bone_names(mesh.skeleton.get_reference_pose())]
    count = editor.get_lod_count(mesh)
    vertices = [editor.get_num_verts(mesh, i) for i in range(count)]
    box = mesh.get_bounds()
    extent = box.box_extent
    centre = box.origin
    slots = [str(m.material_slot_name) for m in mesh.materials]
    sections = [[editor.get_lod_material_slot(mesh, lod, section)
                 for section in range(editor.get_num_sections(mesh, lod))]
                for lod in range(count)]
    metrics = dict(asset=person.stem, mesh=mesh.get_name(), joints=len(bones), lods=count,
                   root=bones[0], twists=sum('_twist_' in name for name in bones),
                   vertices=vertices, material_slots=slots, section_slots=sections,
                   vertex_colours=bool(mesh.has_vertex_colors),
                   bounds_cm=[round(float(v), 3) for v in
                              [extent.x*2, extent.y*2, extent.z*2]],
                   centre_cm=[round(float(v), 3) for v in [centre.x, centre.y, centre.z]])
    ue.log('SJ_RESULT ' + json.dumps(metrics))
    if len(bones) != 89 or bones[0] != 'root' or metrics['twists'] != 16:
        raise ValueError('Unexpected bone hierarchy ' + str(bones))
    if count != 3 or not vertices[0] > vertices[1] > vertices[2] > 0:
        raise ValueError('Unexpected LOD data for ' + person.stem)
    if not metrics['vertex_colours'] or mesh.get_name() != person.stem:
        raise ValueError('Unexpected mesh name or missing vertex colours on ' + person.stem)
    if 'M_SJ_' + person.key not in slots or len(set(slots)) != len(slots):
        raise ValueError('Unexpected material slots on ' + person.stem)
    for lod, assignment in enumerate(sections):
        expected = set(range(len(slots)))
        if lod == 2 and 'M_SJ_Fibres' in slots:
            expected.remove(slots.index('M_SJ_Fibres'))
        if set(assignment) != expected:
            raise ValueError(f'{person.stem} LOD{lod} invalid section slots {assignment}')
    return metrics


def run():
    project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
    if project != LAB.resolve():
        raise RuntimeError('Use only the disposable project in Saved/ShuangjinNPC/Lab')
    ue.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
    selected = set(map(int, os.getenv('SJ_SELECT', '').split()))
    reopen = os.getenv('SJ_REOPEN', '0') == '1'
    results = []
    for p in PEOPLE:
        if selected and p.i not in selected:
            continue
        folder = f'/Game/Residents/{p.key}'
        if reopen:
            mesh = ue.EditorAssetLibrary.load_asset(folder + '/' + p.stem)
        else:
            mesh = import_one(p, folder)
        results.append(inspect(p, mesh))
    name = 'reopened' if reopen else 'imported'
    data = dict(engine=ue.SystemLibrary.get_engine_version(), validation=name, residents=results)
    (LAB.parent / f'ue_{name}.json').write_text(json.dumps(data, indent=2) + '\n', encoding='utf8')
    ue.log(f'SJ_OK {len(results)} residents {name}')


if __name__ == '__main__':
    run()
