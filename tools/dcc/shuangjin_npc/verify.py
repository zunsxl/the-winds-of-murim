"""Open the delivery files in a clean Blender session, test the skins and compare extents."""
import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import frames
import studio
from build import pose, rotate
from deliver import read_binary
from figure import Figure
from roster import PEOPLE
from survey import positions
from tailoring import aim, axis_turn, layers, neighbours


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


# Share of the skin, in percent, that a pose may stretch beyond double length
# or fold flat. A handprint is one percent of a person. Everyday movement may
# spoil a fifth of one, which is a patch two fingers wide. The full stride and
# the crouch may spoil one handprint. A crouch closes hips, knees and hem, so
# whole creases are natural there.
SMEAR = {'everyday': .2, 'extreme': 1.}
FOLDED = {'everyday': 1., 'extreme': 2.5}
# Cloth that a sharp fold spoils on either side, in metres. Counting whole
# triangles instead would blame a coarse mesh for the size of its triangles.
CREASE = .005
# Cloth over the legs that falls behind them by more than four millimetres,
# as a share of the skin. Coats must hide the knee in a walk.
THROUGH = {'everyday': 1., 'extreme': 2.5}
# Total length of cloth, in millimetres, where a joint ends so abruptly that
# its loss alone moves one side by more than two edges. A tear longer than a
# hand reads as a rip.
SEAM = 180.
# Feet are most of a metre apart in a full stride. Two percent of that is a
# centimetre and a half, which a shin can hide. Any more visibly thins it.
OPPOSITE = .02
EXTREME = ('stride_l', 'stride_r', 'crouch')
# Reported without a limit. Cloth cut for lowered arms cannot follow them
# overhead with skin weights alone.
REPORTED = ('overhead',)


def exercises(f):
    """Working poses as rest-space rotations. Rest and idle are added by the caller."""
    x, y, z = np.eye(3)
    def legs(lead, trail, front, back):
        out = {}
        for tail, (thigh, calf, foot) in ((lead, front), (trail, back)):
            out.update({'thigh' + tail: axis_turn(x, -thigh), 'calf' + tail: axis_turn(x, calf),
                        'foot' + tail: axis_turn(x, foot)})
        return out
    poses = {'walk': legs('_l', '_r', (14., 4., 10.), (-14., 19., 5.))}
    for lead, trail in (('_l', '_r'), ('_r', '_l')):
        poses['stride' + lead] = legs(lead, trail, (32., 8., 24.), (-22., 18., 20.))
    poses['reach'] = aim(f, np.array([.12, -1., 0.]))
    poses['elbow'] = aim(f, np.array([.35, 0., -1.]), np.array([.1, -.9, .45]))
    crouch = aim(f, np.array([.3, -.5, -1.]), np.array([.05, -1., -.1]))
    crouch.update({'spine_01': axis_turn(x, 15.), 'spine_03': axis_turn(x, 12.)})
    for tail in ('_l', '_r'):
        crouch.update({'thigh' + tail: axis_turn(x, -85.), 'calf' + tail: axis_turn(x, 105.),
                       'foot' + tail: axis_turn(x, -20.)})
    poses['crouch'] = crouch
    poses['twist'] = {f'spine_0{i}': axis_turn(z, 11.) for i in range(1, 5)}
    poses['twist'].update({'neck_01': axis_turn(z, 15.), 'neck_02': axis_turn(z, 15.),
                           'head': axis_turn(z, 25.)})
    overhead = aim(f, np.array([.25, -.15, 1.]))
    for side, tail in ((1, '_l'), (-1, '_r')):
        overhead['clavicle' + tail] = axis_turn(y, -side * 20.)
    poses['overhead'] = overhead
    poses['flexed'] = {}
    for side, tail in ((1, '_l'), (-1, '_r')):
        wrist, tip = f.arms[side][-2:]
        dorsal = side * np.cross((0., -1., 0.), tip - wrist)
        across = np.cross(tip - wrist, -dorsal)
        for finger in ('index', 'middle', 'ring', 'pinky'):
            for n, bend in enumerate((28., 43., 19.), 1):
                poses['flexed'][f'{finger}_0{n}' + tail] = axis_turn(across, bend)
    return poses


def opposite_leg(arm, points, load):
    """Strongest pull of the other leg on the lower shin, boot or wrap."""
    near, along = [], []
    for tail in ('_l', '_r'):
        ankle, knee = (np.array(arm.data.bones[k + tail].head_local) for k in ('foot', 'calf'))
        axis = knee - ankle
        t = (points - ankle) @ axis / (axis @ axis)
        near.append(np.linalg.norm(points - ankle - t[:, None] * axis, axis=1))
        along.append(t)
    near = np.array(near)
    own = near.argmin(axis=0)
    t = np.where(own == 0, *along)
    shaft = (near.min(axis=0) < .06) & (near.min(axis=0) < .6 * near.max(axis=0)) \
        & (t > 0.) & (t < .35)
    if not shaft.any():
        raise ValueError('No shin found on ' + arm.name)
    return float(np.where(own == 0, load[1], load[0])[shaft].max())


def strain(body):
    """Stretch of the current pose against the bind mesh."""
    tri = np.empty(3 * len(body.data.loop_triangles), dtype='i')
    body.data.loop_triangles.foreach_get('vertices', tri)
    a = tri.reshape(-1, 3)
    b = np.roll(a, -1, axis=1)
    v, x = arrays(body).astype('d'), arrays(body, evaluated=True).astype('d')
    length, now = (np.linalg.norm(k[a] - k[b], axis=2) for k in (v, x))
    torn = (now > 2. * length) & (now - length > .004)
    area = np.linalg.norm(np.cross(v[a[:, 1]] - v[a[:, 0]], v[a[:, 2]] - v[a[:, 0]]), axis=1)
    # Every edge has two sides on a closed mesh.
    return {'edges_over_2x': int(torn.sum() + 1) // 2,
            'stretched_percent': round(float(100. * area[torn.any(axis=1)].sum() / area.sum()), 3)}


def motion(f, arm, body, reduced=False):
    """Put a skin through its working poses and hold it to the limits above.

    A pleat of a reduced level is two or three triangles wide, and shuts whole
    when the hips close. Its folds in the crouch are reported without a limit.
    """
    names = [g.name for g in body.vertex_groups]
    ids = np.zeros((len(body.data.vertices), 4), dtype='i')
    w = np.zeros_like(ids, dtype='d')
    for vertex in body.data.vertices:
        for j, g in enumerate(g for g in vertex.groups if g.weight > 0.):
            ids[vertex.index, j], w[vertex.index, j] = g.group, g.weight
    v = arrays(body).astype('d')
    count = len(v)
    tri = np.empty(3 * len(body.data.loop_triangles), dtype='i')
    body.data.loop_triangles.foreach_get('vertices', tri)
    tri = tri.reshape(-1, 3)
    first, second = neighbours(tri, count)
    # Area beside the edge that each pair of triangles shares.
    corners = tri[first]
    shared = (corners[:, :, None] == tri[second][:, None]).any(axis=2)
    side = np.linalg.norm(v[corners] - v[np.roll(corners, -1, axis=1)], axis=2)
    width = CREASE * np.max(side * (shared & np.roll(shared, -1, axis=1)), axis=1)
    def facing(points):
        n = np.cross(points[tri[:, 1]] - points[tri[:, 0]], points[tri[:, 2]] - points[tri[:, 0]])
        return n / np.maximum(np.linalg.norm(n, axis=1), 1e-20)[:, None], np.linalg.norm(n, axis=1) * .5
    normal, area = facing(v)
    percent = 100. / area.sum()
    flat = np.cos(np.radians(150.))
    creased = np.einsum('ij,ij->i', normal[first], normal[second]) < flat
    p, q = np.unique(np.sort(np.stack((tri.ravel(), np.roll(tri, -1, axis=1).ravel()), axis=1), axis=1), axis=0).T
    rest = np.linalg.norm(v[p] - v[q], axis=1)
    lift = np.concatenate((v, np.ones((count, 1))), axis=1)
    # Joints of one end that the other end lacks.
    lost = [((ids[i][:, :, None] != ids[j][:, None]) | (w[j][:, None] <= 0.)).all(axis=2)
            & (w[i] > 0.) for i, j in ((p, q), (q, p))]
    legs = [np.where(np.array([n.startswith(('thigh', 'calf', 'foot', 'ball')) and n.endswith(tail)
                               for n in names])[ids], w, 0.).sum(axis=1) for tail in ('_l', '_r')]
    height = f.p.height
    low = np.array([n.startswith(('pelvis', 'thigh', 'calf', 'foot', 'ball')) for n in names])
    outer, inner, _, away = layers(v / height, tri, np.where(low[ids], w, 0.).sum(axis=1) > .6)
    cover = (np.bincount(tri.ravel(), np.repeat(area, 3), count) / 3.)[outer]
    result = {'opposite_leg': round(opposite_leg(arm, v, legs), 4), 'poses': {}}
    faults = []
    if result['opposite_leg'] > OPPOSITE:
        faults.append(('opposite_leg', result['opposite_leg']))
    for name, turns in {'rest': {}, 'idle': None, **exercises(f)}.items():
        for joint in arm.pose.bones:
            joint.matrix_basis = Matrix.Identity(4)
        if turns is None:
            pose(arm, f)
        else:
            for key, turn in turns.items():
                rotate(arm, key, Matrix(turn.tolist()).to_quaternion())
            bpy.context.view_layer.update()
        x = arrays(body, evaluated=True).astype('d')
        if not np.isfinite(x).all():
            raise ValueError('Non-finite pose ' + name)
        n, _ = facing(x)
        fold = (np.einsum('ij,ij->i', n[first], n[second]) < flat) & ~creased
        band = np.bincount(np.r_[first[fold], second[fold]], np.tile(width[fold], 2), len(tri))
        m = np.stack([np.array(arm.pose.bones[k].matrix @ arm.pose.bones[k].bone.matrix_local.inverted())
                      for k in names])[:, :3]
        pull = np.einsum('nkij,nj->nki', m[ids], lift) - x[:, None]
        step = np.max([np.linalg.norm(((pull[i] * w[i][:, :, None]) * gone[:, :, None]).sum(axis=1), axis=1)
                       for i, gone in zip((p, q), lost)], axis=0)
        turned = np.einsum('nk,nkij,nj->ni', w[inner], m[ids[inner]][:, :, :, :3], away)
        turned /= np.maximum(np.linalg.norm(turned, axis=1), 1e-6)[:, None]
        behind = np.einsum('ij,ij->i', x[outer] - x[inner], turned) < -.004
        abrupt = (step > 2. * rest) & (step > .004)
        row = {**strain(body),
               'folded_percent': round(float(np.minimum(band, area).sum() * percent), 3),
               'through_percent': round(float(cover[behind].sum() * percent), 3),
               'abrupt_seam_mm': round(1000. * float(rest[abrupt].sum()), 1)}
        result['poses'][name] = row
        kind = 'extreme' if name in EXTREME else 'everyday'
        if name not in REPORTED:
            for key, limit in (('stretched_percent', SMEAR[kind]), ('folded_percent', FOLDED[kind]),
                               ('through_percent', THROUGH[kind]), ('abrupt_seam_mm', SEAM)):
                if reduced and (name, key) == ('crouch', 'folded_percent'):
                    continue
                if row[key] > limit:
                    faults.append((name, key, row[key]))
    for joint in arm.pose.bones:
        joint.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    if faults:
        raise ValueError(f'{f.p.stem} deforms badly {faults}')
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
        record['motion_test'] = motion(Figure(p, fit['v']), arm, body)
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
