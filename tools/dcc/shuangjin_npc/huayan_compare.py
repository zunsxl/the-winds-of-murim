"""Run with Blender -b --factory-startup --python-exit-code 1 -P huayan_compare.py.

Read both native files without saving either. The protected region is defined
on the approved body, so moving a point above the cutoff cannot exempt it.
"""
import json
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / 'ArtSource/Characters/CHAR_PeachVale_HuaYan/rig/SK_HuaYan.blend'
DELIVERY = ROOT / 'ArtSource/Characters/Shuangjin/HuaYan/SK_HuaYan_Shuangjin.blend'
REPORT = ROOT / 'Saved/ShuangjinNPC/huayan/comparison.json'
CUTOFF = 1.35


def positions(mesh):
    points = np.empty((len(mesh.vertices), 3), dtype=np.float32)
    mesh.vertices.foreach_get('co', points.ravel())
    return points.astype(float)


def check_delivery(report, errors):
    # Inspect all objects, including hidden ones, before appending the reference.
    objects = list(bpy.data.objects)
    report['objects'] = [obj.name for obj in objects]
    names = report['objects'] + [m.name for m in bpy.data.meshes]
    names += [m.name for m in bpy.data.materials] + [im.name for im in bpy.data.images]
    report['weapon_matches'] = [s for s in names if any(
        word in s.lower() for word in ('sword', 'weapon', 'scabbard', 'sheath', 'blade', 'jian'))]
    if report['weapon_matches']:
        errors.append('Weapon assets present')
    for obj in objects:
        if obj.name == 'BodyClean' or obj.type in {'LIGHT', 'CAMERA', 'ARMATURE'}:
            continue
        if obj.type == 'EMPTY' and obj.instance_type == 'NONE':
            continue
        if obj.type == 'MESH' and 'lash' in obj.name.lower() and len(obj.data.vertices):
            world = np.asarray(obj.matrix_world)
            xyz = positions(obj.data) @ world[:3, :3].T + world[:3, 3]
            if np.all(xyz[:, 2] > CUTOFF) and np.all(abs(xyz[:, 0]) < .12):
                continue
        errors.append('Unexpected prop or geometry ' + obj.name)

    missing = []
    images = set()
    for mat in bpy.data.materials:
        if not mat.node_tree:
            continue
        for node in mat.node_tree.nodes:
            if node.type == 'TEX_IMAGE':
                if node.image:
                    images.add(node.image)
                else:
                    missing.append(mat.name + '/' + node.name)
    images.update(im for im in bpy.data.images if im.source == 'FILE' and im.users)
    for im in images:
        path = bpy.path.abspath(im.filepath, library=im.library)
        if not im.packed_file and not Path(path).is_file():
            missing.append(im.name)
        elif min(im.size) <= 0:
            missing.append(im.name)
    report['textures'] = sorted(im.name for im in images)
    report['missing_textures'] = missing
    if missing or not images:
        errors.append('Missing or unreadable texture references')


def check_rig(original, current, report, errors):
    old, new = original.data.bones, current.data.bones
    report['joints'] = len(new)
    if len(new) != 89 or set(old.keys()) != set(new.keys()):
        errors.append('Expected the original 89 joint names')
        return
    maximum = 0.
    for ref in old:
        bone = new[ref.name]
        if getattr(ref.parent, 'name', None) != getattr(bone.parent, 'name', None):
            errors.append('Changed parent of ' + ref.name)
        expected = np.array(ref.matrix_local)
        expected[:3, 3] *= .01
        delta = float(abs(np.asarray(bone.matrix_local) - expected).max())
        maximum = max(maximum, delta)
        if not delta <= 5.e-5:
            errors.append('Changed rest matrix of ' + ref.name)
    report['max_rest_matrix_delta'] = maximum


def weights(obj, indices):
    names = [group.name for group in obj.vertex_groups]
    vertices = obj.data.vertices
    for i in indices:
        yield {names[g.group]: g.weight for g in vertices[int(i)].groups}


def check_body(original, current, report, errors):
    a, b = original.data, current.data
    ref, actual = positions(a) * .01, positions(b)
    report['vertex_counts'] = [len(ref), len(actual)]
    if ref.shape != actual.shape:
        errors.append('BodyClean vertex count changed')
        return
    protected = ref[:, 2] < CUTOFF
    indices = np.flatnonzero(protected)
    distance = np.linalg.norm(actual - ref, axis=1)
    report['outfit_vertices'] = len(indices)
    report['max_outfit_delta_m'] = float(distance[protected].max())
    report['changed_head_vertices'] = int(np.count_nonzero(distance[~protected] > 1.e-6))
    if not np.all(distance[protected] <= 1.e-6):
        errors.append('Outfit vertex positions changed')
    pairs = zip(weights(original, indices), weights(current, indices))
    report['changed_outfit_weights'] = sum(x != y for x, y in pairs)
    if report['changed_outfit_weights']:
        errors.append('Outfit skin weights changed')

    # Blender stores UVs at polygon corners. Include protected corners even
    # on polygons crossing the cutoff and compare every UV layer.
    loops = np.empty(len(a.loops), dtype=np.int32)
    other = np.empty(len(b.loops), dtype=np.int32)
    a.loops.foreach_get('vertex_index', loops)
    b.loops.foreach_get('vertex_index', other)
    if not np.array_equal(loops, other) or len(a.polygons) != len(b.polygons):
        errors.append('BodyClean topology or corner ordering changed')
        return
    mask = protected[loops]
    report['outfit_corners'] = int(mask.sum())
    if not a.uv_layers or len(a.uv_layers) != len(b.uv_layers):
        errors.append('UV layer count changed or missing')
        return
    changes = {}
    for first, second in zip(a.uv_layers, b.uv_layers):
        uv = np.empty((len(loops), 2), dtype=np.float32)
        other_uv = np.empty_like(uv)
        first.uv.foreach_get('vector', uv.ravel())
        second.uv.foreach_get('vector', other_uv.ravel())
        changes[first.name] = int(np.count_nonzero(np.any(uv[mask] != other_uv[mask], axis=1)))
    report['changed_outfit_uvs'] = changes
    if any(changes.values()):
        errors.append('Outfit UVs changed')


def rest_meshes():
    # Blender creates a separate display shape for imported glTF bones.
    # Inspect the two skinned meshes and ignore unbound editor helpers.
    rig, = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE']
    rig.data.pose_position = 'REST'
    bpy.context.view_layer.update()
    meshes = {}
    for obj in bpy.context.scene.objects:
        if obj.type != 'MESH' or obj.find_armature() != rig:
            continue
        matrix = np.asarray(obj.matrix_world)
        points = positions(obj.data) @ matrix[:3, :3].T + matrix[:3, 3]
        obj.data.calc_loop_triangles()
        meshes[obj.name] = (points, len(obj.data.loop_triangles))
    if len(rig.data.bones) != 89 or set(meshes) != {'BodyClean', 'HuaYan_Lashes'}:
        raise ValueError('Unexpected skinned components on reimport')
    return meshes


def surface_error(first, second):
    from mathutils.kdtree import KDTree
    tree = KDTree(len(first))
    for i, p in enumerate(first):
        tree.insert(p, i)
    tree.balance()
    return max(tree.find(p)[-1] for p in second)


def round_trips():
    reference = rest_meshes()
    results = {}
    directory = ROOT / 'Staging/Characters/Shuangjin/HuaYan'
    for extension in ('glb', 'fbx'):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        path = str(directory / f'{DELIVERY.stem}.{extension}')
        if extension == 'glb':
            bpy.ops.import_scene.gltf(filepath=path, merge_vertices=True, import_shading='NORMALS')
        else:
            bpy.ops.wm.fbx_import(filepath=path, use_anim=False)
        rebuilt = rest_meshes()
        stats = {}
        for name, (points, count) in reference.items():
            other, triangles = rebuilt[name]
            gap = max(surface_error(points, other), surface_error(other, points))
            if count != triangles or gap > .00001:
                raise ValueError(f'Bind surface changed in {extension} on {name}')
            stats[name] = dict(triangles=count, max_vertex_error_mm=round(gap * 1000, 7))
        results[extension] = stats
    return results


def main():
    errors = []
    report = dict(source=str(SOURCE.relative_to(ROOT)), delivery=str(DELIVERY.relative_to(ROOT)),
                  cutoff_m=CUTOFF, errors=errors)
    try:
        bpy.ops.wm.open_mainfile(filepath=str(DELIVERY), load_ui=False, use_scripts=False)
        check_delivery(report, errors)
        scene = bpy.context.scene
        body = scene.objects['BodyClean']
        rig, = [obj for obj in scene.objects if obj.type == 'ARMATURE']
        if scene.unit_settings.scale_length != 1.:
            errors.append('Expected metre scene units')
        if body.parent != rig or not any(mod.type == 'ARMATURE' and mod.object == rig
                                         and mod.use_vertex_groups and mod.show_viewport
                                         for mod in body.modifiers):
            errors.append('BodyClean is not bound to the delivered rig')
        with bpy.data.libraries.load(str(SOURCE), link=False) as (_, dst):
            dst.objects = ['Armature', 'BodyClean']
        original_rig, original_body = dst.objects
        for ref, obj in ((original_rig, rig), (original_body, body)):
            expected = np.array(ref.matrix_basis)
            expected[:3, 3] *= .01
            if not np.allclose(expected, obj.matrix_basis, rtol=0., atol=1.e-6):
                errors.append('Changed object transform of ' + obj.name)
        check_rig(original_rig, rig, report, errors)
        check_body(original_body, body, report, errors)
        report['round_trips'] = round_trips()
    except Exception as exc:
        errors.append(f'{type(exc).__name__} {exc}')
        raise
    finally:
        report['passed'] = not errors
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
        print(REPORT, report)
    if errors:
        raise ValueError(', '.join(errors))


if __name__ == '__main__':
    main()
