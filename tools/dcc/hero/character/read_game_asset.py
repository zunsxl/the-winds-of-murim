"""Unreal, reading only: write down what the saved SK_HuaYan holds, so costume_proof.py can judge the game asset itself.

  python tools/ue_import/import_hero_character.py export

Two readings of the same package: the mesh description Unreal keeps and builds from, and Unreal's own FBX
export. Also every approved texture as Unreal stores it, and every material: its graph, numbers, colours and
textures. Everything goes to Saved/HeroTeam/character/work/game.
"""
import array
import hashlib
import json

import unreal as ue


def digest(path):
    with open(path, 'rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def dump(path, kind, values):
    with open(path, 'wb') as stream:
        array.array(kind, values).tofile(stream)
    return len(values)


def import_record(path):
    """Source file name and MD5 that Unreal stored in the asset when it was imported."""
    data = ue.EditorAssetLibrary.find_asset_data(path)
    record = json.loads(str(data.get_tag_value('AssetImportData')))
    return [dict(file=str(row['RelativeFilename']).replace('\\', '/').rsplit('/', 1)[-1], md5=row['FileMD5']) for row in record]


def description(mesh, out):
    """Positions, triangles, corner UVs and normals, slots and weights from the stored mesh description."""
    holder = ue.DynamicMesh()
    lod = ue.GeometryScriptMeshReadLOD()
    lod.set_editor_property('lod_type', ue.GeometryScriptLODType.SOURCE_MODEL)
    lod.set_editor_property('lod_index', 0)
    options = ue.GeometryScriptCopyMeshFromAssetOptions()
    for key, value in dict(apply_build_settings=False, request_tangents=False, ignore_remove_degenerates=True).items():
        options.set_editor_property(key, value)
    result = ue.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(mesh, holder, options, lod)
    if 'SUCCESS' not in str(result):
        raise RuntimeError(f'Cannot read the mesh description: {result}')
    count = holder.get_triangle_count()
    points, corners, uvs, normals, slots, colours = [], [], [], [], [], []
    query = ue.GeometryScript_MeshQueries
    vertices = query.get_num_vertex_i_ds(holder) if hasattr(query, 'get_num_vertex_i_ds') else holder.get_vertex_count()
    for i in range(vertices):
        at = query.get_vertex_position(holder, i)
        at = at[0] if isinstance(at, tuple) else at
        points += (at.x, at.y, at.z)
    for i in range(count):
        ids = query.get_triangle_indices(holder, i)
        ids = ids[0] if isinstance(ids, tuple) else ids
        corners += (ids.x, ids.y, ids.z)
        three = query.get_triangle_u_vs(holder, 0, i)
        for one in [v for v in three if isinstance(v, ue.Vector2D)][:3]:
            uvs += (one.x, one.y)
        three = query.get_triangle_normals(holder, i)
        for one in [v for v in three if isinstance(v, ue.Vector)][:3]:
            normals += (one.x, one.y, one.z)
        three = query.get_triangle_vertex_colors(holder, i)
        if not three[-1]:
            raise RuntimeError(f'Triangle {i} has no vertex colours')
        for one in [v for v in three if isinstance(v, ue.LinearColor)][:3]:
            colours += (one.r, one.g, one.b, one.a)
        slot = ue.GeometryScript_Materials.get_triangle_material_id(holder, i)
        slots.append(slot[0] if isinstance(slot, tuple) else slot)
    sizes = dict(points=dump(out / 'points.f64', 'd', points), corners=dump(out / 'corners.i32', 'i', corners),
                 uvs=dump(out / 'uvs.f64', 'd', uvs), normals=dump(out / 'normals.f64', 'd', normals),
                 slots=dump(out / 'slots.i32', 'i', slots), colours=dump(out / 'colours.f64', 'd', colours))
    reader = ue.SkinWeightModifier()
    if not reader.set_skeletal_mesh(mesh):
        raise RuntimeError('Cannot read the stored skin weights')
    names = [str(n) for n in reader.get_all_bone_names()]
    index = {n: i for i, n in enumerate(names)}
    rows = []
    for vertex in range(reader.get_num_vertices()):
        for bone, weight in reader.get_vertex_weights(vertex).items():
            rows += (float(vertex), float(index[str(bone)]), float(weight))
    sizes['weights'] = dump(out / 'weights.f64', 'd', rows)
    return dict(vertices=vertices, weightedVertices=reader.get_num_vertices(), triangles=count, bones=names, sizes=sizes)


def export(mesh, out):
    task, options = ue.AssetExportTask(), ue.FbxExportOption()
    for key, value in dict(ascii=False, vertex_color=True, level_of_detail=False, collision=False, export_morph_targets=False,
                           force_front_x_axis=False).items():
        options.set_editor_property(key, value)
    for key, value in dict(object=mesh, filename=str(out / 'exported.fbx'), automated=True, prompt=False, replace_identical=True,
                           exporter=ue.SkeletalMeshExporterFBX(), options=options).items():
        task.set_editor_property(key, value)
    if not ue.Exporter.run_asset_export_task(task):
        raise RuntimeError('Cannot export the mesh')


def picture(texture, out):
    task = ue.AssetExportTask()
    for key, value in dict(object=texture, filename=str(out / (texture.get_name() + '.png')), automated=True, prompt=False,
                           replace_identical=True, exporter=ue.TextureExporterPNG()).items():
        task.set_editor_property(key, value)
    if not ue.Exporter.run_asset_export_task(task):
        raise RuntimeError('Cannot export ' + texture.get_name())


FIELDS = ('code', 'output_type', 'parameter_name', 'default_value', 'texture', 'sampler_type', 'r', 'g', 'b', 'a', 'constant',
          'coordinate_index', 'sub_surface_type')
ENDS = ('FRONT_MATERIAL', 'OPACITY_MASK', 'AMBIENT_OCCLUSION', 'WORLD_POSITION_OFFSET')


def plain(value):
    if isinstance(value, ue.LinearColor):
        return [round(v, 6) for v in (value.r, value.g, value.b, value.a)]
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, ue.Object):
        return value.get_name()
    return value if isinstance(value, (int, bool)) else str(value)


def graph(material):
    """Every node that reaches the picture, one line each, with what feeds it."""
    lib, lines, seen = ue.MaterialEditingLibrary, [], {}

    def visit(node):
        if node is None:
            return '-'
        key = node.get_path_name()
        if key in seen:
            return seen[key]
        own = []
        for field in FIELDS:
            try:
                own.append(f'{field}={plain(node.get_editor_property(field))}')
            except Exception:  # this kind of node has no such field
                continue
        feeds = zip(lib.get_material_expression_input_names(node), lib.get_inputs_for_material_expression(material, node))
        feeds = [f'{name}:{visit(source)}' + (f'.{lib.get_input_node_output_name_for_material_expression(node, source)}' if source else '')
                 for name, source in feeds if source]
        seen[key] = f'#{len(lines)}'
        kind = node.get_class().get_name().removeprefix('MaterialExpression')
        lines.append(' '.join([seen[key], kind, *own, *feeds]))
        return seen[key]

    for end in ENDS:
        prop = getattr(ue.MaterialProperty, 'MP_' + end)
        top = lib.get_material_property_input_node(material, prop)
        name = visit(top)
        lines.append(f'{end}: {name}.{lib.get_material_property_input_node_output_name(material, prop)}')
    return lines


def materials(folder):
    lib, out = ue.MaterialEditingLibrary, {}
    for path in ue.EditorAssetLibrary.list_assets(folder + '/Materials'):
        asset = ue.EditorAssetLibrary.load_asset(path.split('.')[0])
        if isinstance(asset, ue.Material):
            settings = {k: plain(asset.get_editor_property(k)) for k in ('two_sided', 'blend_mode', 'opacity_mask_clip_value')}
            row = dict(settings=settings, nodes=lib.get_num_material_expressions(asset), graph=graph(asset))
        else:
            row = dict(parent=dict(name=asset.get_editor_property('parent').get_name()),
                       scalars={str(n): plain(lib.get_material_instance_scalar_parameter_value(asset, n))
                                for n in lib.get_scalar_parameter_names(asset)},
                       vectors={str(n): plain(lib.get_material_instance_vector_parameter_value(asset, n))
                                for n in lib.get_vector_parameter_names(asset)},
                       textures={str(n): plain(lib.get_material_instance_texture_parameter_value(asset, n))
                                 for n in lib.get_texture_parameter_names(asset)})
        out[asset.get_name()] = row
    return out


def read(root, folder, content, work):
    out = work / 'game'
    out.mkdir(parents=True, exist_ok=True)
    mesh = ue.EditorAssetLibrary.load_asset(folder + '/SK_HuaYan')
    data = dict(engine=ue.SystemLibrary.get_engine_version(), slotNames=[str(m.material_slot_name) for m in mesh.materials],
                importedFrom=import_record(folder + '/SK_HuaYan'), description=description(mesh, out))
    export(mesh, out)
    data['textures'] = {}
    for path in ue.EditorAssetLibrary.list_assets(folder + '/Textures'):
        path = path.split('.')[0]
        picture(ue.EditorAssetLibrary.load_asset(path), out)
        data['textures'][path.rsplit('/', 1)[1]] = import_record(path)
    data['materials'] = materials(folder)
    files = [content / 'SK_HuaYan.uasset', content / 'SKEL_HuaYan.uasset', *sorted((content / 'Textures').glob('*.uasset')),
             *sorted((content / 'Materials').glob('*.uasset'))]
    data['assetSha256'] = {f.relative_to(root).as_posix(): digest(f) for f in files}
    (out / 'game.json').write_text(json.dumps(data, indent=1), encoding='utf8')
    return data
