"""Unreal, reading only: write down what the saved SK_HuaYan holds, so costume_proof.py can judge the game asset itself.

  python tools/ue_import/import_hero_character.py export

Two readings of the same package: the mesh description Unreal keeps and builds from, and an FBX export of the vertices it
draws. Also every approved texture as Unreal stores it. Everything goes to Saved/HeroTeam/character/work/game.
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
    points, corners, uvs, normals, slots = [], [], [], [], []
    query, uv, normal = ue.GeometryScript_MeshQueries, ue.GeometryScript_MeshUVs if hasattr(ue, 'GeometryScript_MeshUVs') else None, None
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
        slot = ue.GeometryScript_Materials.get_triangle_material_id(holder, i)
        slots.append(slot[0] if isinstance(slot, tuple) else slot)
    sizes = dict(points=dump(out / 'points.f64', 'd', points), corners=dump(out / 'corners.i32', 'i', corners),
                 uvs=dump(out / 'uvs.f64', 'd', uvs), normals=dump(out / 'normals.f64', 'd', normals),
                 slots=dump(out / 'slots.i32', 'i', slots))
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


def drawn(mesh, out):
    task, options = ue.AssetExportTask(), ue.FbxExportOption()
    for key, value in dict(ascii=False, vertex_color=True, level_of_detail=False, collision=False, export_morph_targets=False,
                           force_front_x_axis=False).items():
        options.set_editor_property(key, value)
    for key, value in dict(object=mesh, filename=str(out / 'drawn.fbx'), automated=True, prompt=False, replace_identical=True,
                           exporter=ue.SkeletalMeshExporterFBX(), options=options).items():
        task.set_editor_property(key, value)
    if not ue.Exporter.run_asset_export_task(task):
        raise RuntimeError('Cannot export the drawn mesh')


def picture(texture, out):
    task = ue.AssetExportTask()
    for key, value in dict(object=texture, filename=str(out / (texture.get_name() + '.png')), automated=True, prompt=False,
                           replace_identical=True, exporter=ue.TextureExporterPNG()).items():
        task.set_editor_property(key, value)
    if not ue.Exporter.run_asset_export_task(task):
        raise RuntimeError('Cannot export ' + texture.get_name())


def read(root, folder, content, work):
    out = work / 'game'
    out.mkdir(parents=True, exist_ok=True)
    mesh = ue.EditorAssetLibrary.load_asset(folder + '/SK_HuaYan')
    data = dict(engine=ue.SystemLibrary.get_engine_version(), slotNames=[str(m.material_slot_name) for m in mesh.materials],
                importedFrom=import_record(folder + '/SK_HuaYan'), description=description(mesh, out))
    drawn(mesh, out)
    data['textures'] = {}
    for path in ue.EditorAssetLibrary.list_assets(folder + '/Textures'):
        path = path.split('.')[0]
        picture(ue.EditorAssetLibrary.load_asset(path), out)
        data['textures'][path.rsplit('/', 1)[1]] = import_record(path)
    files = [content / 'SK_HuaYan.uasset', content / 'SKEL_HuaYan.uasset', *sorted((content / 'Textures').glob('*.uasset'))]
    data['assetSha256'] = {f.relative_to(root).as_posix(): digest(f) for f in files}
    (out / 'game.json').write_text(json.dumps(data, indent=1), encoding='utf8')
    return data
