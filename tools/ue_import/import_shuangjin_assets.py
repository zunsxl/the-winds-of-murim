"""ARCH-006: run via -ExecutePythonScript on Template_Default after lint_art.py.

The technical spec's per-file table is the manifest (including the Part 3
package redirects Kits -> Architecture, Vista -> Water and Terrain -> Ground).
Rebuild materials after this step. Never run the valley batch over these assets.
"""
from __future__ import annotations

import gc
import itertools
import math
import os
import re
import struct
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/ue_import'))
import import_all_assets as legacy
from gates.art_quality_gate import parse_art_contract

ue = legacy.unreal
CITY = '/Game/Environment/Shuangjin/'
DRY = 'T_Shuangjin_Mask_InteriorDry'
DEBRIS = {'SM_Debris_GroundStone_01', 'SM_Debris_CobbleScatter_01'}
RETIRED = {
    'HUD': ('Icon_Clock_Pause', 'Icon_Clock_Normal', 'Icon_Clock_Fast', 'Icon_Clock_Fastest', 'Icon_Menu'),
    'Panels': ('CompassBase', 'CompassNeedle', 'Cursor_CameraDrag'),
}


def manifest():
    text = (ROOT / 'docs/specs/v0.2.0-technical-spec.md').read_text(encoding='utf-8')
    rows = text.splitlines()
    textures, meshes = {}, {}
    for item in parse_art_contract(text).deliverables:
        stem = Path(item.filename).stem
        dest = item.ue_package_dir
        if not (dest.startswith(CITY) or stem == DRY or dest in ('/Game/UI/Textures/HUD', '/Game/UI/Textures/Panels')):
            continue
        if item.texture_rule:
            textures[stem] = item
            continue
        row = rows[item.source_line - 1]
        flag = re.search(r'Nanite (on|off)\b', row)
        if not flag or item.filename not in row:
            raise ValueError(f'Missing Nanite contract: {item.filename}')
        hull = re.search(r'(U(?:CX|BX|CP|SP))_SM_', row)
        meshes[stem] = (item, flag[1] == 'on', hull[1] if hull else None)
    if (len(textures), len(meshes)) != (112, 65):
        raise ValueError(f'Incomplete Shuangjin manifest: {len(textures)} textures, {len(meshes)} meshes')
    return textures, meshes


def task_for(item, source):
    legacy._ensure_dir(item.ue_package_dir)
    task = ue.AssetImportTask()
    task.filename = str(source)
    task.destination_path = item.ue_package_dir
    task.destination_name = source.stem
    task.replace_existing = task.replace_existing_settings = True
    task.automated = True
    task.save = False
    return task


def result(task, cls):
    path = f'{task.destination_path}/{task.destination_name}'
    if not task.imported_object_paths:
        raise RuntimeError(f'{path}: no objects imported')
    obj = ue.EditorAssetLibrary.load_asset(path)
    if not isinstance(obj, cls):
        raise RuntimeError(f'{path}: expected {cls}, imported {task.imported_object_paths}')
    return obj


def save(asset):
    if not ue.EditorAssetLibrary.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f'Could not save {asset.get_path_name()}')


def import_textures(textures):
    tasks = {name: task_for(item, ROOT / item.rel_path) for name, item in textures.items()}
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks(list(tasks.values()))
    for name, task in tasks.items():
        tex = result(task, ue.Texture2D)
        rule = textures[name].texture_rule
        s = rule.import_settings
        compression = (ue.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP if name == DRY
                       else legacy._compression_enum(s['compression']))
        props = dict(compression_settings=compression, srgb=s['srgb'], lod_group=legacy._group_enum(s['texture_group']),
                     mip_gen_settings=legacy._mip_enum(s['mipmaps']), address_x=legacy._address_enum(s['address_x']),
                     address_y=legacy._address_enum(s['address_y']), compression_no_alpha=False,
                     filter=ue.TextureFilter.TF_NEAREST if name == DRY else legacy._filter_enum(s['filter']))
        if name == DRY:
            props['never_stream'] = True
        for key, value in props.items():
            tex.set_editor_property(key, value)
        if any(tex.get_editor_property(k) != v for k, v in props.items()):
            raise RuntimeError(f'{name}: texture settings readback mismatch')
        save(tex)
    ue.log(f'[SJ] Imported {len(tasks)} textures including uncompressed nearest InteriorDry')


def city_fbx(source):
    """Preserve authored numeric XYZ, including asymmetric sill and canal coordinates.

    The SDK reverses handedness (Y) even with Convert Scene off. Reflect Y
    once at the FBX Model template in a disposable import copy. FbxFactory
    then handles winding, tangents and collision together. No scale on actors.
    Only accept the pinned Blender export with identity transforms.
    """
    raw = source.read_bytes()
    scale = b'Lcl ScalingS\x00\x00\x00\x00S\x01\x00\x00\x00A'
    unit = b'D' + struct.pack('<d', 1.0)
    if raw.count(b'Lcl Scaling') != 2 or raw.count(scale + unit * 3) != 1:
        raise ValueError(f'{source.name}: expected one identity scale template')
    target = ROOT / 'Saved' / 'ShuangjinImport' / source.name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw.replace(scale + unit * 3, scale + unit + b'D' + struct.pack('<d', -1.0) + unit))
    return target


def expected_hulls(source, kind):
    # Undo the valley reader's (-Y,-X,Z) basis transform.
    hulls, _ = legacy._staged_manifest(source, False)
    if {k for k, _ in hulls} != ({kind} if kind else set()):
        raise ValueError(f'{source.name}: expected {kind} hulls, found {[k for k, _ in hulls]}')
    return [(k, ((-x[1], -x[0]), (-y[1], -y[0]), z)) for k, (y, x, z) in hulls]


def box_from_corners(points):
    """Recover three orthogonal edges, never approximate a pitched box by its AABB."""
    if len(points) != 8:
        raise ValueError('UBX must have eight corners')
    origin = points[0]
    vectors = [tuple(v - o for v, o in zip(p, origin)) for p in points[1:]]
    for axes in itertools.combinations(vectors, 3):
        sizes = [math.hypot(*a) for a in axes]
        if min(sizes) <= 0:
            continue
        if any(abs(sum(x*y for x, y in zip(a, b))) > .0005 * math.hypot(*a) * math.hypot(*b)
               for a, b in itertools.combinations(axes, 2)):
            continue
        corners = [tuple(o + a*i + b*j + c*k for o, a, b, c in zip(origin, *axes))
                   for i, j, k in itertools.product((0, 1), repeat=3)]
        if all(min(math.dist(p, c) for c in corners) < .002 for p in points):
            return tuple(sum(a)/8 for a in zip(*points)), axes, sizes
    raise ValueError(f'Non-rectangular UBX: {points}')


def import_boxes(mesh, source):
    # 5.8 AddBoxGeomFromTris rejects thin/rotated UBX planes on this kit.
    # Import their analytic FKBoxElems directly, one per staged UBX, then
    # apply the identical type/count/envelope audit used for SDK imports.
    raw = source.read_bytes()
    nodes = legacy._parse_fbx_nodes(raw, 27, len(raw), struct.unpack_from('<I', raw, 23)[0])
    boxes = []
    for geom in next(n for n in nodes if n.name == 'Objects').children:
        if geom.name != 'Geometry' or not geom.props[1].startswith('UBX_'):
            continue
        coords = next(n.props[0] for n in geom.children if n.name == 'Vertices')
        center, axes, sizes = box_from_corners(list(zip(*[iter(coords)] * 3)))
        box = ue.KBoxElem()
        box.set_editor_property('center', ue.Vector(*center))
        box.set_editor_property('rotation', ue.MathLibrary.make_rot_from_xy(ue.Vector(*axes[0]), ue.Vector(*axes[1])))
        for key, size in zip('xyz', sizes):
            box.set_editor_property(key, size)
        boxes.append(box)
    body = mesh.get_editor_property('body_setup')
    agg = body.get_editor_property('agg_geom')
    agg.set_editor_property('box_elems', boxes)
    body.set_editor_property('agg_geom', agg)


def check_mesh(mesh, item, nanite, hulls, editor):
    name = mesh.get_name()
    rule = item.model_rule
    box = mesh.get_bounding_box()
    height = box.max.z / 100
    target = rule.height_m or 0.0
    if abs(height - target) > target * .10 or (not target and abs(box.min.z) > .001):
        raise ValueError(f'{name}: Z={height}m vs {target}m ±10%')
    if not target and max(box.max.x - box.min.x, box.max.y - box.min.y) < rule.max_radius_m * 50:
        raise ValueError(f'{name}: water XY collapsed: {box}')
    if editor.get_nanite_settings(mesh).enabled != nanite:
        raise ValueError(f'{name}: Nanite mismatch')
    if not 1 <= len(mesh.get_editor_property('static_materials')) <= rule.max_materials:
        raise ValueError(f'{name}: invalid material slot count')
    if hulls:
        legacy._verify_collision(mesh, editor, hulls)
    elif editor.get_simple_collision_count(mesh) or editor.get_convex_collision_count(mesh):
        raise ValueError(f'{name}: unexpected collision')
    ue.log(f'[SJ] {name} Z={height:.3f}/{target}m hulls={len(hulls)} Nanite={nanite}')


def import_mesh(name, item, nanite, kind):
    source = ROOT / item.rel_path
    hulls = expected_hulls(source, kind)
    path = f'{item.ue_package_dir}/{name}'
    if ue.EditorAssetLibrary.does_asset_exist(path) and not legacy._clear_stale_mesh_for_fresh_import(path):
        raise RuntimeError(f'{path}: cannot replace loaded mesh; start on Template_Default')
    task = task_for(item, city_fbx(source))
    spec = legacy.MeshSpec(item.rel_path, item.ue_package_dir, item.model_rule.height_m, nanite)
    opts = legacy._build_fbx_import_options(spec, defer_nanite=True)
    opts.static_mesh_import_data.set_editor_property('convert_scene', False)
    opts.static_mesh_import_data.set_editor_property('import_uniform_scale', 1.0)
    task.options = opts
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh = result(task, ue.StaticMesh)
    editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
    if kind == 'UBX':
        import_boxes(mesh, source)
    legacy._enforce_lod_build_settings(editor, mesh, True, 1.0 if kind else 0.0)
    settings = editor.get_nanite_settings(mesh)
    settings.enabled = nanite
    if nanite:
        # Retain fine roof lips, forged details and the long quay edges through reduction.
        settings.set_editor_property('max_edge_length_factor', 1.)
    editor.set_nanite_settings(mesh, settings, apply_changes=True)
    profile = 'MurimDoorLeaf' if name.startswith('SM_Door_') else 'BlockAll'
    legacy._configure_collision_profile(mesh, profile if hulls else 'NoCollision')
    check_mesh(mesh, item, nanite, hulls, editor)
    save(mesh)


def retire_ui():
    for folder, names in RETIRED.items():
        for suffix in names:
            stem = 'T_UI_' + suffix
            path = f'/Game/UI/Textures/{folder}/{stem}'
            if (ROOT / 'Staging/UI' / folder / (stem + '.png')).exists():
                raise ValueError(f'{path} is still staged')
            if ue.EditorAssetLibrary.does_asset_exist(path) and not ue.EditorAssetLibrary.delete_asset(path):
                raise RuntimeError(f'Cannot retire {path}')
            # With source control disabled 5.8 can unregister the object yet
            # leave its package on NTFS. Restrict cleanup to these eight names.
            (ROOT / 'Content/UI/Textures' / folder / (stem + '.uasset')).unlink(missing_ok=True)


def mesh_patch(meshes, names):
    """MURIM_ONLY_MESHES from a staging diff: never run UI/debris steps for a mesh repair."""
    willows = [s for s in legacy.build_manifests(False)[1]
               if Path(s.rel_src).stem in names and Path(s.rel_src).stem in {'SM_Tree_Willow_01', 'SM_Tree_Willow_02'}]
    city = names.intersection(meshes)
    if not names or len(city) + len(willows) != len(names):
        raise ValueError(f'Invalid Shuangjin mesh selection: {names - city}')
    for name in sorted(city):
        import_mesh(name, *meshes[name])
    # Trees retain their original FBX basis, bent split normals, UCP and willow_5lod profile.
    if willows:
        errors = legacy.import_meshes(willows, force_reimport=True)
        if errors:
            raise RuntimeError(f'Willow import failed: {errors}')
    ue.log(f'[SJ] Mesh patch complete: {len(city)} city, {len(willows)} willow')


def main():
    textures, meshes = manifest()
    ue.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
    gc.collect()
    ue.SystemLibrary.collect_garbage()
    if 'MURIM_ONLY_MESHES' in os.environ:
        mesh_patch(meshes, set(os.environ['MURIM_ONLY_MESHES'].split(',')))
        return
    for name, spec in sorted(meshes.items(), key=lambda pair: not pair[1][2]):
        import_mesh(name, *spec)
    debris = [replace(s, preserve_custom_collision=True) for s in legacy.build_manifests(False)[1]
              if Path(s.rel_src).stem in DEBRIS]
    errors = legacy.import_meshes(debris, force_reimport=True)
    if errors or len(debris) != len(DEBRIS):
        raise RuntimeError(f'Debris import: {errors}, count={len(debris)}')
    import_textures(textures)
    retire_ui()
    ue.log('[SJ] Batch import complete')


if __name__ == '__main__':
    main()
