"""Open the delivery files in a clean Blender session, test the skins and compare extents."""
import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import frames
import studio
from build import pose
from deliver import read_binary
from figure import Figure
from roster import PEOPLE
from survey import positions


def arrays(obj, evaluated=False):
    if evaluated:
        obj = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    v = positions(obj.data)
    m = np.array(obj.matrix_world)
    return v @ m[:3, :3].T + m[:3, 3]


def bounds(v):
    return [round(float(x), 6) for x in np.concatenate((np.min(v, 0), np.max(v, 0)))]


def check_weights(obj, tol):
    counts = []
    total = []
    used = set()
    for vertex in obj.data.vertices:
        values = [g.weight for g in vertex.groups if g.weight > .000001]
        counts.append(len(values))
        total.append(sum(values))
        used.update(g.group for g in vertex.groups if g.weight > .000001)
    if not 1 <= min(counts) <= max(counts) <= 4:
        raise ValueError(f'{obj.name} influence range {min(counts)}, {max(counts)}')
    err = float(np.max(abs(np.array(total) - 1.)))
    if not err < tol:
        raise ValueError(f'{obj.name} normalization error {err}')
    twists = [g.name for g in obj.vertex_groups if g.index in used and '_twist_' in g.name]
    if obj.name.endswith('_Body') and len(twists) != 16:
        raise ValueError(f'{obj.name} twist weights {twists}')
    return {'range': [min(counts), max(counts)], 'max_error': round(err, 8), 'twists': len(twists)}


def structure(person, fmt):
    bpy.context.view_layer.update()
    objects = list(bpy.context.scene.objects)
    rig, = [o for o in objects if o.type == 'ARMATURE']
    if set(rig.data.bones.keys()) != set(frames.reference()):
        raise ValueError('Unexpected hierarchy in ' + fmt)
    for bone in rig.data.bones:
        parent = bone.parent.name if bone.parent else None
        if frames.reference()[bone.name][0] != parent:
            raise ValueError('Mismatched parent for ' + bone.name)
    meshes = [o for o in objects if o.type == 'MESH' and o.name.startswith(person.stem)]
    body, = [obj for obj in meshes if obj.name.endswith('_Body')]
    if not any(obj.name.endswith('_Equipment') for obj in meshes):
        raise ValueError('No equipment')
    for obj in meshes:
        if not obj.data.uv_layers or not obj.data.materials:
            raise ValueError('Missing UVs or material slots in ' + obj.name)
        if not any(m.type == 'ARMATURE' and m.object == rig for m in obj.modifiers):
            raise ValueError('Unbound part ' + obj.name)
    return rig, meshes, body


def topology(obj):
    data = obj.data
    vertex = positions(data)
    if not np.isfinite(vertex).all():
        raise ValueError('Non-finite coordinate in ' + obj.name)
    loop_edges = np.empty(len(data.loops), 'i')
    data.loops.foreach_get('edge_index', loop_edges)
    incidence = np.bincount(loop_edges, minlength=len(data.edges))
    uv = np.empty(len(data.loops) * 2, 'f')
    data.uv_layers.active.uv.foreach_get('vector', uv)
    if not np.isfinite(uv).all():
        raise ValueError('Invalid texel in ' + obj.name)
    tris = data.loop_triangles
    tri = np.empty(len(tris) * 3, 'i')
    tris.foreach_get('vertices', tri)
    a, b, c = vertex[tri.reshape(-1, 3)].transpose(1, 0, 2).astype('d')
    areas = np.linalg.norm(np.cross(b - a, c - a), axis=1) * .5
    result = dict(vertices=len(vertex), triangles=len(tris), open_edges=int((incidence == 1).sum()),
                  overfull_edges=int((incidence > 2).sum()), degenerate=int((areas <= 1e-14).sum()))
    if result['degenerate'] or result['overfull_edges']:
        raise ValueError(f'{obj.name} bad topology {result}')
    if obj.name.endswith('_Body') and result['open_edges']:
        raise ValueError(f'{obj.name} open body {result}')
    return result


def deform(p, arm, body):
    fit = np.load(studio.REVIEW / f'fit_{p.i:02d}.npz')
    f = Figure(p, fit['v'])
    indices = np.empty(len(body.data.edges) * 2, 'i')
    body.data.edges.foreach_get('vertices', indices)
    a, b = indices.reshape(-1, 2).T
    points = arrays(body)
    rest = np.linalg.norm(points[a] - points[b], axis=1)
    if not np.isfinite(rest).all() or np.min(rest) <= 0:
        raise ValueError('Invalid rest edge')
    result = []
    for phase in (0., -.75, .75):
        pose(arm, f, phase)
        v = arrays(body, evaluated=True)
        lengths = np.linalg.norm(v[a] - v[b], axis=1)
        delta = lengths - rest
        if not np.isfinite(delta).all():
            raise ValueError('Non-finite pose')
        result.append({'stride': phase, 'p99_edge_ratio': round(float(np.quantile(lengths / rest, .99)), 4),
                       'peak_edge_growth_mm': round(1000. * float(np.max(delta)), 3)})
    return result


def verify(p, stress):
    dest = studio.ART / 'rig' / (p.stem + '.blend')
    bpy.ops.wm.open_mainfile(filepath=str(dest), load_ui=False, use_scripts=False)
    arm, meshes, body = structure(p, 'blend')
    images = [im for im in bpy.data.images if im.source == 'FILE' and im.users and im.name != 'Render Result']
    if not all(im.packed_file for im in images):
        raise ValueError('Unpacked textures')
    record = {'asset': p.stem, 'joints': len(arm.data.bones), 'packed_images': len(images),
              'parts': {}, 'materials': sorted(set(s.name for o in meshes for s in o.material_slots))}
    total = 0
    expected = {}
    for obj in meshes:
        stats = topology(obj)
        stats['weights'] = check_weights(obj, 1e-6)
        total += stats['triangles']
        record['parts'][obj.name.removeprefix(p.stem + '_')] = stats
        expected[obj.name] = np.array(bounds(arrays(obj, evaluated=True)))
    record['triangles'] = total
    facial = np.load(studio.REVIEW / f'face_{p.i:02d}.npz')
    skin_slots = [slot.name for slot in body.material_slots]
    if skin_slots != ['M_SJ_' + p.key, 'M_SJ_' + p.key + '_Face']:
        raise ValueError('Face material missing on ' + p.stem)
    slots = np.empty(len(body.data.polygons), dtype='i')
    body.data.polygons.foreach_get('material_index', slots)
    if np.count_nonzero(slots) != len(facial['indices']) or np.any(slots > 1):
        raise ValueError('Invalid face topology on ' + p.stem)
    # Verify the original facial UVs on the saved mesh. Allow sub-texel
    # repairs of the seven zero-area source UV triangles in the full cast.
    uv = np.empty((len(slots),3,2),dtype='f')
    body.data.uv_layers.active.uv.foreach_get('vector',uv.ravel())
    target = facial['uv']
    def ordered(points):
        return np.sort(points.reshape(-1,2).copy().view('complex64').ravel())
    unique, counts = np.unique(ordered(target),return_counts=True)
    actual, freq = np.unique(ordered(uv[slots==1]),return_counts=True)
    shared, t, a = np.intersect1d(unique,actual,assume_unique=True,return_indices=True)
    moved = len(target)*3 - int(np.minimum(counts[t],freq[a]).sum())
    u,v,w = target.astype('d').transpose(1,0,2)
    s,h = v-u, w-u
    degenerate = np.count_nonzero(abs(s[:,0]*h[:,1]-s[:,1]*h[:,0]) < 2e-13)
    if moved > 2*degenerate:
        raise ValueError(f'Unexpected face UV changes on {p.stem}: {moved}')
    facial_vertices = {j for poly in body.data.polygons if poly.material_index == 1
                       for j in poly.vertices}
    head_group = body.vertex_groups['head']
    if any(abs(head_group.weight(j) - 1.) > 1.e-6 for j in facial_vertices):
        raise ValueError('Facial vertex follows a non-head joint on ' + p.stem)
    resolution = int(facial['resolution'])
    maps = [im for im in images if '_Face_' in im.name]
    if len(maps) != 4 or any(tuple(im.size) != (resolution, resolution) for im in maps):
        raise ValueError('Packed facial texture dimensions do not match on ' + p.stem)
    record['face'] = dict(triangles=int(np.count_nonzero(slots)),source_triangles=len(target),
                          corrected_uv_corners=moved, head_vertices=len(facial_vertices),
                          chart_resolution=resolution, linear_density=round(float(facial['density']),3),
                          uv_coverage=round(float(facial['coverage']),4))
    xyz = arrays(body)
    low, high = xyz[:, 2].min(), xyz[:, 2].max()
    if abs(low) > .0001 or abs(high - p.height) > .0001:
        raise ValueError(f'Incorrect height or ground contact {p.stem} {low} {high}')
    record['height_m'] = round(float(high - low), 5)
    record['sole_error_mm'] = [round(1000 * abs(float(np.min(xyz[xyz[:, 0] * s > 0., 2]))), 4)
                               for s in (-1, 1)]
    if max(record['sole_error_mm']) > .1:
        raise ValueError(f'{p.stem} one or both soles above ground')
    from clearance import contacts, grip_test
    fit = np.load(studio.REVIEW / f'fit_{p.i:02d}.npz')
    equipment = next(obj for obj in meshes if obj.name.endswith('_Equipment'))
    touch = contacts(Figure(p, fit['v']), body, equipment)
    record['idle_hand_intersections'] = sum(touch)
    if any(touch):
        raise ValueError(f'{p.stem} idle hand intersections {touch}')
    if stress:
        grip = grip_test(Figure(p, fit['v']), arm, body)
        if any(any(counts) for counts in grip.values()):
            raise ValueError(f'{p.stem} hand self-contact {grip}')
        record['hand_self_intersections'] = grip
        record['bend_test'] = deform(p, arm, body)
    # Load the portable file as a separate consumer. Compare evaluated extents
    # of every part, including rigid gear, to those in the native scene.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    src = studio.STAGE / 'GLB' / (p.stem + '.glb')
    doc, _ = read_binary(src)
    if len(doc['skins']) != 1 or len(doc['skins'][0]['joints']) != 89:
        raise ValueError('Missing skin or helper bones')
    for stream in (*doc['images'], *doc['buffers']):
        if 'uri' in stream:
            raise ValueError('External resource in binary glTF')
    for part in doc['meshes']:
        for prim in part['primitives']:
            if 'TANGENT' not in prim['attributes']:
                raise ValueError('Tangent generation failed')
    bpy.ops.import_scene.gltf(filepath=str(src), merge_vertices=True)
    arm, items, body = structure(p, 'glb')
    discrepancies = []
    for obj in items:
        compare = np.array(bounds(arrays(obj, evaluated=True)))
        discrepancies.append(float(np.max(abs(compare - expected[obj.name]))))
        check_weights(obj, 1e-4)
    if len(expected) != len(items) or max(discrepancies) > .00025:
        raise ValueError(f'Incorrect posed extents {p.stem}: {discrepancies}')
    record['glb_pose_difference_mm'] = round(max(discrepancies) * 1000, 4)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    src = studio.STAGE / 'FBX' / (p.stem + '.fbx')
    bpy.ops.wm.fbx_import(filepath=str(src), use_anim=False)
    arm, items, body = structure(p, 'fbx')
    extents = np.array(bounds(arrays(body, evaluated=True)))
    record['fbx_bounds_m'] = extents.tolist()
    if not np.allclose(bounds(xyz), extents, atol=.0002):
        raise ValueError(f'FBX dimensions differ {bounds(xyz)} {extents}')
    for obj in items:
        check_weights(obj, 1e-4)
    if sum(len(o.data.loop_triangles) for o in items) != total:
        raise ValueError('FBX triangle count changed')
    return record


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ids', nargs='*', type=int)
    ap.add_argument('--skip-stress', action='store_true')
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    checks = []
    folder = studio.REVIEW / 'qa'
    folder.mkdir(parents=True, exist_ok=True)
    for i in args.ids or range(1, 25):
        p = PEOPLE[i - 1]
        record = verify(p, not args.skip_stress)
        print('PASS', p.stem, record['triangles'], record['glb_pose_difference_mm'], flush=True)
        (folder / f'{p.stem}.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
        checks.append(record)
    if len(checks) == 24:
        (studio.ART / 'validation.json').write_text(json.dumps(checks, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
