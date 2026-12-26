"""Import and shade only Hua Yan in SJStudy. Run again with SJ_REOPEN=1 to verify."""
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import sys

import unreal as ue

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from engine_check import LAB, STAGE

FOLDER = '/Game/Residents/HuaYan'
STEM = 'SK_HuaYan_Shuangjin'
SOURCE = STAGE / 'HuaYan'
REQUIRED = {'M_SJ_HuaYan_Body', 'M_SJ_HuaYan_Jewelry', 'M_SJ_HuaYan_HairCard'}
LASH = 'M_SJ_Damask'


def private_helpers(reopen):
    # The resident helpers use module-level destinations. Keep a private module
    # namespace so even a repeated run cannot redirect shared NPC operations.
    spec = spec_from_file_location('hero_materials', HERE / 'engine_materials.py')
    helper = module_from_spec(spec)
    spec.loader.exec_module(helper)
    helper.MATS = FOLDER + '/Surfaces'
    helper.TEX = FOLDER + '/Textures'
    helper.LOAD = reopen
    return helper


def import_mesh():
    task = ue.AssetImportTask()
    task.filename = str(SOURCE / (STEM + '.fbx'))
    task.destination_name = STEM
    task.destination_path = FOLDER
    task.automated = task.replace_existing = task.replace_existing_settings = True
    task.save = False
    ui = ue.FbxImportUI()
    ui.automated_import_should_detect_type = False
    ui.mesh_type_to_import = ue.FBXImportType.FBXIT_SKELETAL_MESH
    ui.import_mesh = ui.import_as_skeletal = True
    ui.import_textures = ui.import_materials = ui.import_animations = False
    ui.create_physics_asset = False
    data = ui.skeletal_mesh_import_data
    data.convert_scene = data.convert_scene_unit = True
    data.force_front_x_axis = data.import_mesh_lods = False
    data.import_uniform_scale = 1.
    data.vertex_color_import_option = ue.VertexColorImportOption.REPLACE
    data.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    task.options = ui
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh, = [obj for obj in task.get_objects() if isinstance(obj, ue.SkeletalMesh)]
    return mesh


def inspect(mesh):
    if not isinstance(mesh, ue.SkeletalMesh) or mesh.get_path_name() != f'{FOLDER}/{STEM}.{STEM}':
        raise ValueError('Missing isolated Hua Yan mesh')
    if not mesh.skeleton or not mesh.skeleton.get_path_name().startswith(FOLDER + '/'):
        raise ValueError('Expected a dedicated Hua Yan skeleton')
    pose = mesh.skeleton.get_reference_pose()
    bones = [str(name) for name in ue.AnimPoseExtensions.get_bone_names(pose)]
    twists = sum('_twist_' in bone for bone in bones)
    if len(bones) != 89 or bones[0] != 'root' or twists != 16:
        raise ValueError('Unexpected Hua Yan hierarchy ' + str(bones))
    editor = ue.get_editor_subsystem(ue.SkeletalMeshEditorSubsystem)
    if editor.get_lod_count(mesh) != 1 or editor.get_num_verts(mesh, 0) <= 0:
        raise ValueError('Expected one populated LOD')
    labels = [str(slot.material_slot_name) for slot in mesh.materials]
    if len(set(labels)) != len(labels) or set(labels) not in (REQUIRED, REQUIRED | {LASH}):
        raise ValueError('Unexpected Hua Yan materials ' + str(labels))
    if LASH in labels and not mesh.has_vertex_colors:
        raise ValueError('Missing lash vertex dye')
    sections = [editor.get_lod_material_slot(mesh, 0, i)
                for i in range(editor.get_num_sections(mesh, 0))]
    if set(sections) != set(range(len(labels))):
        raise ValueError('Invalid section mapping ' + str(sections))
    bounds = mesh.get_bounds()
    extent, centre = bounds.box_extent, bounds.origin
    if not 140 < extent.z * 2 < 210:
        raise ValueError(f'Unexpected character height {extent.z * 2} cm')
    return dict(asset=STEM, mesh=mesh.get_name(), joints=len(bones), root=bones[0],
                twists=twists, lods=1, vertices=[editor.get_num_verts(mesh, 0)],
                material_slots=labels, section_slots=[sections],
                vertex_colours=bool(mesh.has_vertex_colors),
                bounds_cm=[round(2*v, 3) for v in (extent.x, extent.y, extent.z)],
                centre_cm=[round(v, 3) for v in (centre.x, centre.y, centre.z)])


def surface(h, label):
    family = label.removeprefix('M_SJ_HuaYan_')
    hair = family == 'HairCard'
    if label == LASH:
        # Read shared PNGs, but import private textures, graph and instance.
        return h.prepare(label, 'HuaYan', {})
    tags = ['D', 'N', 'ORM']
    if family == 'Body':
        tags.append('MSK')
    maps = {tag: h.ingest(SOURCE / 'Textures' / f'T_HuaYan_{family}_{tag}.png')
            for tag in tags}
    mat = h.create(label, ue.Material, ue.MaterialFactoryNew)
    blend = ue.BlendMode.BLEND_MASKED if hair else ue.BlendMode.BLEND_OPAQUE
    if not h.LOAD:
        h.EDIT.delete_all_material_expressions(mat)
        h.EDIT.set_base_material_usage(mat, ue.MaterialUsage.MATUSAGE_SKELETAL_MESH)
        mat.set_editor_property('two_sided', True)
        mat.set_editor_property('blend_mode', blend)
        samples = {}
        for i, (tag, tex) in enumerate(maps.items()):
            kind = {'D': 'COLOR', 'N': 'NORMAL'}.get(tag, 'MASKS')
            samples[tag] = h.expression(
                mat, 'TextureSampleParameter2D', -600, -700 + 360*i, texture=tex,
                parameter_name=tag, sampler_type=getattr(ue.MaterialSamplerType, 'SAMPLERTYPE_'+kind))
        h.write(samples['D'], 'RGB', 'BASE_COLOR')
        h.write(samples['N'], 'RGB', 'NORMAL')
        h.write(samples['ORM'], 'R', 'AMBIENT_OCCLUSION')
        h.write(samples['ORM'], 'G', 'ROUGHNESS')
        h.write(samples['ORM'], 'B', 'METALLIC')
        if hair:
            mat.set_editor_property('opacity_mask_clip_value', .32)
            h.write(samples['D'], 'A', 'OPACITY_MASK')
        if family == 'Body':
            h.write(samples['MSK'], 'A', 'SPECULAR')
        h.EDIT.recompile_material(mat)
        h.saved(mat)
    if (h.EDIT.get_num_material_expressions(mat) < len(maps)
            or mat.get_editor_property('blend_mode') != blend
            or not mat.get_editor_property('two_sided')):
        raise ValueError('Invalid material graph ' + label)
    # Resolve the defaults via an instance on both passes to detect lost maps.
    instance = h.create('MI_SJ_HuaYan_' + family, ue.MaterialInstanceConstant,
                        ue.MaterialInstanceConstantFactoryNew)
    if not h.LOAD:
        h.EDIT.set_material_instance_parent(instance, mat)
        h.EDIT.update_material_instance(instance)
        h.saved(instance)
    if instance.get_editor_property('parent') != mat:
        raise ValueError('Missing material parent ' + label)
    for tag, tex in maps.items():
        if h.EDIT.get_material_instance_texture_parameter_value(instance, tag) != tex:
            raise ValueError(f'Incorrect {label} {tag}')
    return instance, [tex.get_name() for tex in maps.values()]


def run():
    project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
    if project != LAB.resolve():
        raise RuntimeError('Use only the disposable project in Saved/ShuangjinNPC/Lab')
    reopen = os.getenv('SJ_REOPEN', '0') == '1'
    h = private_helpers(reopen)
    if reopen:
        mesh = h.ASSET.load_asset(FOLDER + '/' + STEM)
    else:
        for kind in ('FBX', 'Texture'):
            ue.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.' + kind + ' 0')
        mesh = import_mesh()
    metrics = inspect(mesh)
    materials, recipes = {}, {}
    slots = list(mesh.materials)
    for slot in slots:
        label = str(slot.material_slot_name)
        materials[label], recipes[label] = surface(h, label)
        if not reopen:
            slot.set_editor_property('material_interface', materials[label])
    if not reopen:
        mesh.set_editor_property('materials', slots)
        h.saved(mesh.skeleton)
        h.saved(mesh)
    for slot in mesh.materials:
        label = str(slot.material_slot_name)
        if slot.get_editor_property('material_interface') != materials[label]:
            raise ValueError('Lost material binding ' + label)
    phase = 'reopened' if reopen else 'imported'
    data = dict(engine=ue.SystemLibrary.get_engine_version(), validation=phase,
                residents=[metrics], textures=recipes)
    if reopen:
        previous = json.loads((LAB.parent / 'ue_hero_imported.json').read_text(encoding='utf8'))
        if previous != dict(data, validation='imported'):
            raise ValueError('Hua Yan import data changed on reload')
    report = LAB.parent / f'ue_hero_{phase}.json'
    report.write_text(json.dumps(data, indent=2) + '\n', encoding='utf8')
    ue.log('SJ_RESULT ' + json.dumps(metrics))
    ue.log(f'SJ_OK Hua Yan {phase}, {len(materials)} material instances')


if __name__ == '__main__':
    run()
