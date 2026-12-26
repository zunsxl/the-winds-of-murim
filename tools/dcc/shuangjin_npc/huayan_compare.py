"""Run with Blender -b --factory-startup --python-exit-code 1 -P huayan_compare.py.

Read both native files without saving either. Regions and materials come from
the approved body, so moving or renaming anything in the delivery cannot exempt
it. The outfit may not change shape, UVs or slots at all. Skin weights may only
change inside huayan_weights.REGIONS, on the listed bones and up to its limit,
and the result has to pass poses in which the original weights must fail.
"""
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import huayan_joints
import huayan_pose
import huayan_weights

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / 'ArtSource/Characters/CHAR_PeachVale_HuaYan/rig/SK_HuaYan.blend'
DELIVERY = ROOT / 'ArtSource/Characters/Shuangjin/HuaYan/SK_HuaYan_Shuangjin.blend'
REPORT = ROOT / 'Saved/ShuangjinNPC/huayan/comparison.json'
CHANGES = REPORT.with_name('weight_changes.json')
CUTOFF = 1.35
# Source material slots of BodyClean.
HAIR, GOLD, JEWELRY, CARDS = 2, 3, 4, 5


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


def arrays(obj, scale=1.):
    """Positions, triangles, UVs, corner normals and slots of a mesh."""
    mesh = obj.data
    tri = np.empty((len(mesh.polygons), 3), dtype=np.int32)
    if len(mesh.loops) != tri.size or len(mesh.uv_layers) != 1:
        raise ValueError('Expected one UV layer and triangles on ' + obj.name)
    uv = np.empty((*tri.shape, 2), dtype=np.float32)
    normal = np.empty((*tri.shape, 3), dtype=np.float32)
    slot = np.empty(len(tri), dtype=np.int32)
    mesh.loops.foreach_get('vertex_index', tri.ravel())
    mesh.uv_layers[0].uv.foreach_get('vector', uv.ravel())
    mesh.corner_normals.foreach_get('vector', normal.ravel())
    mesh.polygons.foreach_get('material_index', slot)
    return positions(mesh)*scale, tri, uv, normal.astype(float), slot


def weights(obj, names):
    """Dense skin weights in the joint order of the reference rig."""
    table = np.array([names.index(group.name) for group in obj.vertex_groups])
    result = np.zeros((len(obj.data.vertices), len(names)))
    for vert in obj.data.vertices:
        for g in vert.groups:
            result[vert.index, table[g.group]] = g.weight
    return result


def check_surface(old, new, report, errors):
    """Compare every source vertex and triangle with its delivered copy."""
    from mathutils.bvhtree import BVHTree
    a, tri, uv, normal, mat = old
    b, tri2, uv2, normal2, slot = new
    count, faces = len(a), len(tri)
    report['vertex_counts'] = [count, len(b)]
    report['triangle_counts'] = [faces, len(tri2)]
    if len(b) < count or len(tri2) < faces:
        errors.append('Source vertices or triangles missing')
        return
    used = {m: np.isin(np.arange(count), tri[mat == m]) for m in range(6)}
    low = a[:, 2] < CUTOFF
    # Everything worn, at any height, and all skin and fused hair below the
    # cutoff. Only the loose strips of hair may be reshaped there.
    fixed = used[GOLD] | used[JEWELRY] | (low & ~used[CARDS])
    distance = np.linalg.norm(b[:count]-a, axis=1)
    report['outfit_vertices'] = int(fixed.sum())
    report['max_outfit_delta_m'] = float(distance[fixed].max())
    if not np.all(distance[fixed] <= 1.e-6):
        errors.append('Outfit vertex positions changed')
    moved = distance > 1.e-6
    report['changed_head_vertices'] = int((moved & ~low & ~used[CARDS]).sum())
    report['changed_hair_card_vertices'] = int((moved & used[CARDS]).sum())

    # New knee triangles replace bare skin only, inside the original edges.
    same = np.all(tri == tri2[:faces], axis=1)
    centre = a[tri].mean(1)
    span = huayan_joints.SPLIT
    margin = .05
    knee = (mat == 0) & (centre[:, 2] > span[0]-margin) & (centre[:, 2] < span[1]+margin)
    outside = ~same & ~knee & (mat != CARDS)
    report['split_knee_triangles'] = int((~same & knee).sum())
    if outside.any():
        errors.append('Triangles changed outside the knees and hair cards')
    worn = same & (mat != CARDS) & fixed[tri].any(1)
    corners = np.any(uv[worn] != uv2[:faces][worn], axis=2) & fixed[tri[worn]]
    report['outfit_corners'] = int(fixed[tri[worn]].sum())
    report['changed_outfit_uvs'] = int(corners.sum())
    if corners.any():
        errors.append('Outfit UVs changed')
    expected = np.array([0, 0, 0, 0, 1, 2])[mat]
    report['changed_slots'] = int((expected != slot[:faces]).sum())
    if report['changed_slots']:
        errors.append('Material slots changed')
    keep = fixed[tri[worn]]
    turn = (normal[worn]*normal2[:faces][worn]).sum(2)[keep]
    turn /= np.linalg.norm(normal[worn], axis=2)[keep]*np.linalg.norm(normal2[:faces][worn], axis=2)[keep]
    report['max_outfit_normal_degrees'] = round(float(np.degrees(np.arccos(turn.clip(-1., 1.))).max()), 4)
    if report['max_outfit_normal_degrees'] > .5:
        errors.append('Outfit normals changed')

    # Every added vertex sits on the knee skin or on a hair card.
    owner = np.full(len(b), -1)
    owner[tri2.ravel()] = np.repeat(slot, 3)
    extra = np.arange(count, len(b))
    skin = extra[owner[extra] == 0]
    if not np.isin(owner[extra], [0, 2]).all():
        errors.append('New vertices on the jewelry')
    tree = BVHTree.FromPolygons(a[:, :].tolist(), tri[knee].tolist())
    lift = max((tree.find_nearest(b[i].tolist())[3] for i in skin), default=0.)
    report['added_vertices'] = dict(knees=len(skin), hair_cards=int(len(extra)-len(skin)))
    report['max_knee_lift_mm'] = round(lift*1000., 3)
    # Source edges here are up to 80 mm long, so their arcs rise a few millimetres.
    if lift > .0055 or np.any((b[skin, 2] < span[0]-margin) | (b[skin, 2] > span[1]+margin)):
        errors.append('Knee skin left its original form')


def check_weights(a, b, first, second, names, report, errors):
    """Confine changes to the stated regions, bones and limits."""
    counts = (second > 0.).sum(1)
    total = abs(second.sum(1)-1.).max()
    report['influences'] = [int(counts.min()), int(counts.max())]
    report['max_weight_sum_error'] = float(total)
    if counts.min() < 1 or counts.max() > 4 or total > 1.e-4:
        errors.append('Invalid skin weights')
    # The source is stored with a small rounding error on its totals.
    change = abs(second[:len(a)]-first)
    exchange = change.sum(1)*.5
    left = change.max(1) > 1.e-6
    report['changed_weights'] = int(left.sum())
    lists, stats = {}, {}
    for name, region in huayan_weights.REGIONS.items():
        ids = np.flatnonzero(left & huayan_weights.inside(name, a))
        left[ids] = False
        other = [i for i, bone in enumerate(names) if not bone.startswith(region['bones'])]
        stray = float(change[ids][:, other].max(initial=0.))
        peak = float(exchange[ids].max(initial=0.))
        stats[name] = dict(vertices=len(ids), limit=region['limit'], max_exchange=round(peak, 4),
                           median_exchange=round(float(np.median(exchange[ids])), 4),
                           other_bones=round(stray, 5))
        lists[name] = ids.tolist()
        # Renormalising may shift an untouched bone by a rounding step.
        if peak > region['limit']+1.e-6 or stray > .012:
            errors.append('Weight change over the limit at ' + name)
    report['weight_regions'] = stats
    report['weights_outside_regions'] = int(left.sum())
    if left.any():
        errors.append('Skin weights changed outside the listed regions')
    CHANGES.write_text(json.dumps(lists)+'\n', encoding='utf-8')


def check_body(original, current, rig, report, errors):
    old, new = arrays(original, .01), arrays(current)
    check_surface(old, new, report, errors)
    bones = rig.data.bones
    names = [bone.name for bone in bones]
    parents = [names.index(bone.parent.name) if bone.parent else -1 for bone in bones]
    heads = np.array([bone.head_local for bone in bones], dtype=float)
    first, second = weights(original, names), weights(current, names)
    if len(new[0]) < len(old[0]):
        return
    check_weights(old[0], new[0], first, second, names, report, errors)

    # Pose both versions. The hair of the delivery shares the body slot, so
    # carry the source material over to the triangles that already existed.
    scores = {}
    for label, (v, tri, _, _, slot), skin in (('original', old, first), ('repaired', new, second)):
        mat = slot.copy()
        if label == 'repaired':
            mat[:len(old[4])] = old[4]
        part = huayan_weights.islands(tri, len(v))
        main = part == np.bincount(part).argmax()
        scores[label] = huayan_pose.measure(v, tri, mat, skin, main, names, parents, heads)
    report['poses'] = scores
    report['pose_limits'] = {k: v[0] for k, v in {**huayan_pose.TORSO, **huayan_pose.JOINTS}.items()}
    bad = huayan_pose.faults(scores['repaired'])
    if bad:
        errors.append('Torn or folded skin in ' + ' and '.join(bad))
    if not huayan_pose.control(scores['original']):
        errors.append('The pose check no longer detects the original tearing')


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
        check_body(original_body, body, rig, report, errors)
        if '--body-only' not in sys.argv:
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
