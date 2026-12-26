"""Bind PBR materials to the isolated Unreal imports. This script refuses game projects."""
import json
import os
from pathlib import Path
import sys

import unreal as ue

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from engine_check import LAB, STAGE, PEOPLE, inspect


EDIT = ue.MaterialEditingLibrary
ASSET = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
BASE = '/Game/Residents'
MATS = BASE + '/Surfaces'
TEX = BASE + '/Textures'
LOAD = os.getenv('SJ_REOPEN', '0') == '1'
COLOUR = ('D','DA')


def saved(asset):
    if not ASSET.save_loaded_asset(asset, only_if_is_dirty=False):
        raise ValueError('Cannot save ' + asset.get_name())
    return asset


def create(name, kind, factory):
    where = MATS + '/' + name
    if ASSET.does_asset_exist(where):
        result = ASSET.load_asset(where)
    elif LOAD:
        raise ValueError('Missing asset ' + name)
    else:
        result = TOOLS.create_asset(name, MATS, kind, factory())
    if not isinstance(result, kind):
        raise ValueError('Cannot obtain ' + name)
    return result


def ingest(source):
    stem = source.stem
    param = stem.rsplit('_',1)[1]
    if LOAD:
        tex = ASSET.load_asset(TEX + '/' + stem)
    else:
        task = ue.AssetImportTask()
        task.filename = str(source)
        task.destination_name = stem
        task.destination_path = TEX
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.save = False
        task.factory = ue.TextureFactory()
        TOOLS.import_asset_tasks([task])
        tex, = [obj for obj in task.get_objects() if isinstance(obj,ue.Texture2D)]
    if not isinstance(tex, ue.Texture2D) or tex.get_name() != stem:
        raise ValueError('Missing map ' + stem)
    compression = ue.TextureCompressionSettings
    packing = compression.TC_DEFAULT if param in COLOUR else (
        compression.TC_NORMALMAP if param == 'N' else compression.TC_MASKS)
    props = dict(compression_settings=packing, srgb=param in COLOUR, flip_green_channel=param=='N')
    if not LOAD:
        for key,value in props.items():
            tex.set_editor_property(key,value)
        saved(tex)
    for key,value in props.items():
        if tex.get_editor_property(key) != value:
            raise ValueError(f'{stem} texture setting {key} mismatch')
    return tex


def expression(mat, kind, x, y, **fields):
    node = EDIT.create_material_expression(mat, getattr(ue,'MaterialExpression'+kind),x,y)
    if node is None:
        raise ValueError('Could not create ' + kind)
    for field,value in fields.items():
        node.set_editor_property(field,value)
    return node


def feed(src, output, dest, socket):
    if not EDIT.connect_material_expressions(src,output,dest,socket):
        raise ValueError(f'Cannot connect {src.get_name()}.{output} to {dest.get_name()}.{socket}')


def write(node, output, prop):
    if not EDIT.connect_material_property(node, output, getattr(ue.MaterialProperty, 'MP_'+prop)):
        raise ValueError(f'Cannot connect {node.get_name()}.{output} to {prop}')


def master(family, textures):
    mat = create('M_SJ_Base_'+family, ue.Material, ue.MaterialFactoryNew)
    body = family == 'Resident'
    fibre = family == 'Fibre'
    if not LOAD:
        EDIT.delete_all_material_expressions(mat)
        mat.set_editor_property('two_sided', not body)
        EDIT.set_base_material_usage(mat,ue.MaterialUsage.MATUSAGE_SKELETAL_MESH)
        if fibre:
            mat.set_editor_property('blend_mode',ue.BlendMode.BLEND_MASKED)
            mat.set_editor_property('opacity_mask_clip_value', .32)
        maps = {}
        for param,y in (('D',-800),('DA',-800),('ORM',-77),('N',294),('MSK',660)):
            if param not in textures:
                continue
            kind = 'COLOR' if param in COLOUR else ('NORMAL' if param=='N' else 'MASKS')
            sampler = getattr(ue.MaterialSamplerType,'SAMPLERTYPE_'+kind)
            maps[param] = expression(mat,'TextureSampleParameter2D',-995,y,
                                     texture=textures[param], parameter_name=param,
                                     sampler_type=sampler)
        diffuse = maps['DA' if fibre else 'D']
        if body:
            write(diffuse,'RGB','BASE_COLOR')
            # Separate body and face charts share the same shader. Use the
            # fitted masks to keep the eyes reflective and hair restrained.
            face = expression(mat,'Multiply',-584,604,const_b=.084)
            eye = expression(mat,'Multiply',-585,777,const_b=-.345)
            hair = expression(mat,'Multiply',-585,947,const_b=-.071)
            feed(maps['MSK'],'R',face,'A')
            feed(maps['MSK'],'G',eye,'A')
            feed(maps['MSK'],'B',hair,'A')
            pair = expression(mat,'Add',-390,642)
            feed(face,'',pair,'A')
            feed(eye,'',pair,'B')
            shift = expression(mat,'Add',-385,903,const_b=.302)
            feed(hair,'',shift,'A')
            total = expression(mat,'Add',-168,756)
            feed(pair,'',total,'A')
            feed(shift,'',total,'B')
            write(total,'','SPECULAR')
        else:
            tint = expression(mat,'VertexColor',-993,-441)
            dye = expression(mat,'Multiply',-465,-645)
            feed(diffuse,'RGB',dye,'A')
            feed(tint,'',dye,'B')
            write(dye,'','BASE_COLOR')
        if fibre:
            write(diffuse,'A','OPACITY_MASK')
            write(expression(mat,'Constant',-457,-114,r=.46),'','ROUGHNESS')
        else:
            write(maps['N'],'RGB','NORMAL')
            write(maps['ORM'],'R','AMBIENT_OCCLUSION')
            write(maps['ORM'],'G','ROUGHNESS')
            write(maps['ORM'],'B','METALLIC')
        EDIT.recompile_material(mat)
        saved(mat)
    if EDIT.get_num_material_expressions(mat) < 4:
        raise ValueError('Missing material graph ' + mat.get_name())
    if bool(mat.get_editor_property('two_sided')) == body:
        raise ValueError('Incorrect culling ' + mat.get_name())
    if fibre and mat.get_editor_property('blend_mode') != ue.BlendMode.BLEND_MASKED:
        raise ValueError('Missing alpha clip')
    return mat


def prepare(slot, resident, bases):
    name = slot.removeprefix('M_SJ_')
    skin = name in (resident, resident + '_Face')
    family = 'Resident' if skin else ('Fibre' if name=='Fibres' else 'Hardware')
    folder = STAGE / 'Textures'
    if family=='Resident':
        folder = folder / resident
    tags = {'Resident':('D','ORM','N','MSK'), 'Hardware':('D','ORM','N'), 'Fibre':('DA',)}[family]
    maps = {tag: ingest(folder / f'T_SJ_{name}_{tag}.png') for tag in tags}
    if family not in bases:
        bases[family] = master(family,maps)
    parent = bases[family]
    instance = create('MI_SJ_'+name, ue.MaterialInstanceConstant,ue.MaterialInstanceConstantFactoryNew)
    if not LOAD:
        EDIT.set_material_instance_parent(instance,parent)
        for tag,tex in maps.items():
            # An assignment that matches the parent can be a no-op. Validate
            # the actual resolved parameter below, after the instance updates.
            EDIT.set_material_instance_texture_parameter_value(instance,tag,tex)
        EDIT.update_material_instance(instance)
        saved(instance)
    if instance.get_editor_property('parent') != parent:
        raise ValueError('Missing material parent')
    for tag,tex in maps.items():
        if EDIT.get_material_instance_texture_parameter_value(instance,tag) != tex:
            raise ValueError(f'Incorrect {name} {tag}')
    return instance, [tex.get_name() for tex in maps.values()]


def run():
    project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
    if project != LAB.resolve():
        raise RuntimeError('Only the scratch project is supported')
    ue.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.Texture 0')
    selected = set(map(int,os.getenv('SJ_SELECT','').split()))
    bones, bases, materials, recipes = [], {}, {}, {}
    for p in PEOPLE:
        if selected and p.i not in selected:
            continue
        mesh = ASSET.load_asset(f'{BASE}/{p.key}/{p.stem}')
        if not isinstance(mesh, ue.SkeletalMesh):
            raise ValueError('Import all FBX levels before assigning materials')
        slots = list(mesh.materials)
        for slot in slots:
            label = str(slot.material_slot_name)
            if label not in materials:
                materials[label], recipes[label] = prepare(label,p.key,bases)
            if not LOAD:
                slot.set_editor_property('material_interface',materials[label])
        if not LOAD:
            mesh.set_editor_property('materials',slots)
            saved(mesh)
        for slot in mesh.materials:
            label = str(slot.material_slot_name)
            if slot.get_editor_property('material_interface') != materials[label]:
                raise ValueError(f'{p.stem} {label} binding lost')
        bones.append(inspect(p,mesh))
    name = 'verified' if LOAD else 'shaded'
    data = dict(engine=ue.SystemLibrary.get_engine_version(), validation=name,
                residents=bones, textures=recipes)
    (LAB.parent / f'ue_{name}.json').write_text(json.dumps(data, indent=2)+'\n', encoding='utf8')
    ue.log(f'SJ_OK {len(bones)} residents {name}, {len(materials)} material instances')


if __name__ == '__main__':
    run()
