"""Build, fit, pose and inspect the local Shuangjin sculpts in Blender 5.2."""
import argparse
from math import atan2, radians, sin
from pathlib import Path
import sys

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector
import numpy as np

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import studio
import survey
from figure import Figure, suffix
from roster import PEOPLE


def armature(figure, collection):
    from frames import orient
    frames = orient(figure)
    label = 'Armature'
    data = bpy.data.armatures.new(label)
    arm = bpy.data.objects.new(label, data)
    collection.objects.link(arm)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        for key, (parent, a, b) in figure.bones.items():
            bone = data.edit_bones.new(key)
            bone.tail = (0., .05, 0.)
            bone.matrix = frames[key]
            bone.length = min(.057, .75 * float(np.linalg.norm(b - a)) * figure.p.height)
            if parent:
                bone.parent = data.edit_bones[parent]
            bone.use_deform = not (key.startswith('ik_') or key in ('interaction', 'center_of_mass'))
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')
    arm.data.display_type = 'STICK'
    arm.show_in_front = False
    arm.select_set(False)
    return arm


def bind(obj, arm, f, ids, weights):
    """Batch vertices by joint and by their exact, quantized influence."""
    assert len(ids) == len(obj.data.vertices)
    assert np.all(weights.sum(axis=1) == 1024)
    if np.min(weights) < 0 or np.max(weights) > 1024:
        raise ValueError('Invalid skin coefficients')
    flat = (ids * 1025 + weights).ravel()
    order = np.argsort(flat)
    sorted_codes = flat[order]
    stops = np.r_[0, np.flatnonzero(np.diff(sorted_codes)) + 1, len(order)]
    groups = {}
    for a, b in zip(stops, stops[1:]):
        key, value = divmod(int(sorted_codes[a]), 1025)
        if not value:
            continue
        name = f.names[key]
        if name not in groups:
            groups[name] = obj.vertex_groups.new(name=name)
        groups[name].add((order[a:b] // ids.shape[1]).tolist(), value / 1024., 'REPLACE')
    obj.parent = arm
    obj.modifiers.new('Deform', 'ARMATURE').object = arm


def repair_uv(mesh, smallest=2.e-13):
    """Unpin zero-area atlas corners left by edge collapses.

    Move only the repeated UV loop on the collapsed triangle. The correction
    is below a single 4K texel and leaves the other side of each seam alone.
    """
    corners = np.empty((len(mesh.loop_triangles), 3), dtype='i')
    mesh.loop_triangles.foreach_get('loops', corners.ravel())
    layer = mesh.uv_layers.active.uv
    uv = np.empty((len(mesh.loops), 2), dtype='f')
    layer.foreach_get('vector', uv.ravel())
    a, b, c = uv[corners].astype('d').transpose(1, 0, 2)
    ab, ac = b - a, c - a
    area = ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0]
    invalid = np.flatnonzero(abs(area) < smallest)
    if not invalid.size:
        return
    direction = 1. if np.count_nonzero(area > 0) > .5 * len(area) else -1.
    for row in invalid:
        ids = corners[row]
        tri = uv[ids].astype('d')
        seg = np.roll(tri, -1, axis=0) - tri
        lengths = np.linalg.norm(seg, axis=1)
        j = np.argmax(lengths)
        if lengths[j] < 1.e-6:
            uv[ids[1]] += (.000102, 0.)
            uv[ids[2]] += (0., direction * .000102)
        else:
            u, v = seg[j] / lengths[j]
            uv[ids[(j+2) % 3]] += np.array([-v, u]) * .000109 * direction
    layer.foreach_set('vector', uv.ravel())
    mesh.update()


def read_mesh(mesh):
    v = survey.positions(mesh)
    tri = np.empty((len(mesh.polygons),3),dtype='i')
    mesh.loops.foreach_get('vertex_index',tri.ravel())
    uv = np.empty((len(tri),3,2),dtype='f')
    mesh.uv_layers.active.uv.foreach_get('vector',uv.ravel())
    slots = np.empty(len(tri), dtype='i')
    mesh.polygons.foreach_get('material_index', slots)
    return v, tri, uv, slots


def write_mesh(mesh, v, tri, uv, slots):
    v, tri, uv = v.astype('f'), tri.astype('i'), uv.astype('f')
    mesh.clear_geometry()
    mesh.vertices.add(len(v))
    mesh.vertices.foreach_set('co', v.ravel())
    mesh.loops.add(3*len(tri))
    mesh.loops.foreach_set('vertex_index',tri.ravel())
    mesh.polygons.add(len(tri))
    mesh.polygons.foreach_set('loop_start',np.arange(0,3*len(tri),3,dtype='i'))
    mesh.polygons.foreach_set('use_smooth',np.ones(len(tri),dtype=bool))
    mesh.polygons.foreach_set('material_index',slots)
    mesh.update(calc_edges=True)
    layer = mesh.uv_layers.active or mesh.uv_layers.new(name='UVMap')
    layer.uv.foreach_set('vector',uv.ravel())
    if mesh.validate(clean_customdata=False) or not mesh.materials:
        raise ValueError('Unexpected topology change after rebuilding the mesh')
    mesh.update()


def reinforce(mesh, height):
    """Split long garment edges without changing the surface or its UV seams.

    The mask bits indicate a cut on AB, BC or CA. Each case uses the same
    midpoint on both sides of its edge but interpolates its own UV pair.
    """
    cuts = {
        1: [(0,3,2),(3,1,2)], 2: [(1,4,0),(4,2,0)], 4: [(2,5,1),(5,0,1)],
        3: [(3,1,4),(0,3,2),(3,4,2)], 6: [(4,2,5),(1,4,0),(4,5,0)],
        5: [(5,0,3),(2,5,1),(5,3,1)], 7: [(0,3,5),(1,4,3),(2,5,4),(3,4,5)]
    }
    v, tri, uv, slots = read_mesh(mesh)
    for _ in range(3):
        other = np.roll(tri,-1,axis=1)
        lengths = np.linalg.norm(v[tri]-v[other],axis=-1)*height
        split = lengths > .071
        if not split.any():
            break
        flags = split.astype('i') @ np.array([1,2,4],dtype='i')
        p, q = tri[split],other[split]
        keys = np.minimum(p,q).astype('int64')*len(v) + np.maximum(p,q)
        ids, remap = np.unique(keys, return_inverse=True)
        mid = np.full_like(tri, -1)
        mid[split] = remap.ravel() + len(v)
        point = (v[ids//len(v)] + v[ids%len(v)]) * .5
        v = np.concatenate((v,point))
        pieces,tex = [tri[flags==0]], [uv[flags==0]]
        assignments = [slots[flags==0]]
        for key,pattern in cuts.items():
            chosen = flags == key
            if not chosen.any():
                continue
            corners = np.column_stack((tri[chosen],mid[chosen]))
            coords = uv[chosen]
            mid_uv = .5*(coords + np.roll(coords,-1,axis=1))
            values = np.concatenate((coords,mid_uv),axis=1)
            for indices in pattern:
                pieces.append(corners[:,indices])
                tex.append(values[:,indices])
                assignments.append(slots[chosen])
        slots = np.concatenate(assignments)
        tri,uv = np.concatenate(pieces),np.concatenate(tex)
        if tri.min()<0:
            raise ValueError('Missing midpoint in garment')
    write_mesh(mesh, v, tri, uv, slots)


def part_shins(mesh, f):
    """Ring and taper the calves inside a sealed skirt, so they leave it cleanly."""
    import tread
    from figure import SEALED
    if f.p.i in SEALED:
        v, tri, uv, slots = tread.rings(f, *read_mesh(mesh))
        write_mesh(mesh, tread.slim(f, v, tri), tri, uv, slots)
        # A ring can cut a corner off very close to an edge of the atlas.
        repair_uv(mesh, 2.1e-11)


def open_folds(mesh, f):
    """Clear the folds left by the collapse. The face, soles and bounds are held."""
    from tailoring import unfold
    v = survey.positions(mesh)
    tri = np.empty(len(mesh.loops), dtype='i')
    mesh.loops.foreach_get('vertex_index', tri)
    tri = tri.reshape(-1, 3)
    edges = np.empty(len(mesh.edges) * 2, dtype='i')
    mesh.edges.foreach_get('vertices', edges)
    slots = np.empty(len(tri), dtype='i')
    mesh.polygons.foreach_get('material_index', slots)
    fixed = ((v < v.min(axis=0) + .0005) | (v > v.max(axis=0) - .0005)).any(axis=1)
    fixed |= v[:, 2] < .004
    fixed[tri[slots == 1]] = True
    result = v
    for reach in (.0025, .005):
        result = unfold(result, tri, edges.reshape(-1, 2), fixed, reach / f.p.height)
    mesh.vertices.foreach_set('co', result.astype('f').ravel())
    mesh.update()


def reduce_mesh(obj, f, target, scale=1.):
    """Preserve silhouette detail around the face, hands, hat and feet."""
    mesh = obj.data
    if not target or len(mesh.polygons) <= target:
        return
    x, y, z = (survey.positions(mesh) / scale).T
    mask = ((z > f.p.shoulder + .06) | (z < .078))
    for side in (1, -1):
        mask |= side * (x - f.arms[side][2][0]) > -.019
    group = obj.vertex_groups.new(name='Keep')
    group.add(np.flatnonzero(~mask).tolist(), 1., 'REPLACE')
    bias = .065 if scale == 1. else .89
    group.add(np.flatnonzero(mask).tolist(), bias, 'REPLACE')
    # Even a low collapse weight can move a lip or eyelid across a UV seam.
    # Keep the entire detailed facial atlas fixed in the primary mesh.
    protected = None
    if scale == 1. and len(mesh.materials)>1 and mesh.materials[1].name.endswith('_Face'):
        slots = np.empty(len(mesh.polygons),dtype='i')
        mesh.polygons.foreach_get('material_index', slots)
        loops = np.empty(len(mesh.loops),dtype='i')
        mesh.loops.foreach_get('vertex_index',loops)
        protected = int(np.count_nonzero(slots==1))
        group.add(np.unique(loops.reshape((-1,3))[slots==1]).tolist(),0.,'REPLACE')
        import collar_repair
        collar_repair.protect(group, f, x, y, z)
    mod = obj.modifiers.new('NPC triangle budget', 'DECIMATE')
    mod.ratio = target / len(mesh.polygons)
    mod.use_collapse_triangulate = True
    mod.vertex_group = group.name
    mod.vertex_group_factor = 1.5 if scale == 1. else .023
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.vertex_groups.clear()
    if protected:
        slots = np.empty(len(obj.data.polygons),dtype='i')
        obj.data.polygons.foreach_get('material_index',slots)
        if np.count_nonzero(slots==1) != protected:
            raise ValueError('Detailed face triangles were lost on ' + f.p.stem)
        print('Protected',protected,'face triangles',flush=True)
    if scale == 1.:
        reinforce(obj.data, f.p.height)
        part_shins(obj.data, f)
        open_folds(obj.data, f)
    repair_uv(obj.data)


def create(person, collection, args):
    if args.raw:
        obj = survey.load(person.i)
        for col in list(obj.users_collection):
            col.objects.unlink(obj)
        collection.objects.link(obj)
        obj.name = obj.data.name = person.stem + '_Body'
        obj.data.materials[0].name = 'M_SJ_' + person.key
        f = Figure(person, survey.positions(obj.data))
    else:
        import articulate
        import cornea
        # Reuse one measured vertex order. A fresh glTF import can reorder
        # coincident seam vertices while merging the source atlas.
        survey_data = np.load(survey.WORK / f'fit_{person.i:02d}.npz')
        f = Figure(person, survey_data['v'])
        import faceform
        vertices = cornea.refine(f, survey_data['e'])
        vertices = faceform.refine(f, survey_data['e'], vertices)
        import refine_form
        vertices = refine_form.refine(f, survey_data['tri'], vertices)
        if person.i in (1,24):
            import jaw_tips
            vertices = jaw_tips.refine(f, survey_data['tri'], vertices)
        if person.i == 19:
            import pot_beard
            vertices = pot_beard.refine(f,vertices)
        import tread
        vertices = tread.plant(f,vertices,survey_data['e'])
        if person.i == 1:
            import press
            vertices = press.flatten(f, vertices, survey_data['tri'])
        vertices = tread.part(f,vertices,survey_data['e'])
        vertices = tread.hollow(f,vertices,survey_data['tri'],survey_data['e'])
        obj = articulate.create(collection, f, vertices)
    reduce_mesh(obj, f, args.tris)
    mesh = obj.data
    vertices = survey.positions(mesh)
    edges = np.empty(len(mesh.edges) * 2, 'i')
    mesh.edges.foreach_get('vertices', edges)
    from tailoring import under_load
    arm = armature(f, collection)
    frames = under_load(arm, f, pose)
    face_vertices = None
    if not args.raw:
        face_vertices = np.unique([j for poly in mesh.polygons
                                   if poly.material_index == 1 for j in poly.vertices])
    triangles = np.empty(len(mesh.polygons) * 3, 'i')
    mesh.loops.foreach_get('vertex_index', triangles)
    ids, weights = f.weights(vertices, edges.reshape(-1, 2), frames, face_vertices,
                             triangles.reshape(-1, 3))
    mesh.transform(Matrix.Scale(person.height, 4))
    mesh.update()
    bind(obj, arm, f, ids, weights)
    if not args.bare:
        import gear
        gear.fit(arm, f, obj, collection, bind, pose)
    if not args.raw:
        import groom
        groom.fit(arm, f, obj, collection, bind)
    bpy.context.view_layer.update()
    print(person.stem, 'body', len(vertices), len(mesh.polygons), 'skin groups', len(obj.vertex_groups))
    return arm, f


def rotate(arm, key, q):
    if isinstance(q, tuple):
        q = Euler(tuple(map(radians, q))).to_quaternion()
    rest = arm.data.bones[key].matrix_local.to_quaternion()
    bone = arm.pose.bones[key]
    bone.rotation_mode = 'QUATERNION'
    bone.rotation_quaternion = rest.inverted() @ q @ rest


def pose(arm, f, stride=0.):
    """A soft standing pose, with a restrained arm swing for testing deformation."""
    p = f.p
    pan = 5.3 * sin(p.i * 1.3)
    turn = 1.05 * sin(p.i * 3.45) + {1: 2.25, 6: 1.6, 8: 1.4, 17: 1.08,
                                      19: 1.32, 20: 2.12, 21: 1.22}.get(p.i, 0.)
    if p.i == 20:
        turn += 4.55
    rotate(arm, 'spine_03', (turn, -.12 * pan, -pan * .61 + stride * 2.))
    rotate(arm, 'neck_01', (-turn * .68, 0., .32 * pan))
    rotate(arm, 'head', (-.65, -pan * .34, 1.48 * pan + 1.))
    for s in (-1, 1):
        tail = suffix(s)
        sh, el, wr, tip = map(Vector, f.arms[s])
        ease = {1: .28, 2: .39, 4: .241, 5: .41, 6: .345, 8: .305, 11: .32,
                12: .86, 13: .37, 15: .28, 16: .277, 17: .36, 19: .391,
                20: .305, 22: .961, 23: .374, 24: .34}.get(p.i, .304)
        ease += s * .047 * sin(p.i)
        forward = -.282 + .039 * s * pan - .22 * stride * s - .035 * sin(p.i)
        v1 = Vector((s * ease, .055 - .029 * s * pan - .44 * stride * s, -.96))
        v2 = Vector((s * .049, forward, -.98))
        formal = p.i in (12, 22)
        welcome = {9: -1, 10: 1, 13: 1, 15: -1}.get(p.i) == s
        belt = {1: -1, 4: 1, 6: 1, 20: -1, 21: 1}.get(p.i) == s
        if welcome:
            v1 = Vector((s * (.293 + .037 * sin(p.i)), -.198, -.98))
            v2 = Vector((-s * .932, -.89, -.47 + .312 * sin(p.i * 2.)))
        if belt:
            v1 = Vector((s * .513, .146, -.967))
            v2 = Vector((-s * .655, -.971, -.633))
        if p.i == 13 and welcome:
            # An open outward invitation, away from the teapot carrier.
            v1 = Vector((.416, -.259, -.975))
            v2 = Vector((.562, -1.07, -.283))
        if p.i == 15 and welcome:
            v1 = Vector((-.355, -.121, -.966))
            v2 = Vector((.33, -.816, -.919))
        if p.i == 20 and belt:
            # Raise the hand from the hip to the loaded shoulder strap.
            v1 = Vector((-.411, -.166, -.98))
            v2 = Vector((.696, -.883, .669))
        if formal:
            v1 = Vector((s * (.236 if p.i == 12 else .238), -.417 - .065 * s, -.947))
            v2 = Vector((-s * 1.007, -.826 - .084 * s, (-.307 if p.i == 12 else -.122) + .087 * s))
        lift = (el - sh).rotation_difference(v1)
        bend = (wr - el).rotation_difference(lift.inverted() @ v2)
        if formal:
            # Let the broad cuffs hang under gravity. A shortest rotation
            # alone would turn the hem through the elbow as the arms fold.
            axis = v2.normalized()
            down = Vector((0., 0., -1.))
            a = (lift @ bend) @ down
            a = (a - axis * a.dot(axis)).normalized()
            b = (down - axis * down.dot(axis)).normalized()
            roll = Quaternion(axis, atan2(axis.dot(a.cross(b)), a.dot(b)))
            bend = lift.inverted() @ roll @ lift @ bend
        palm = Vector((s * .018, forward * .47 - .075, -1.)).normalized()
        if belt:
            palm = Vector((-s * .684, -.266, -.887)).normalized()
        if welcome:
            palm = Vector((-s * .868, -.318, -.325)).normalized()
        if p.i == 13 and welcome:
            palm = Vector((.42,-.945,.067)).normalized()
        if p.i == 15 and welcome:
            palm = Vector((.291,-.455,-.82)).normalized()
        if p.i == 20 and belt:
            palm = Vector((.81,-.09,.49)).normalized()
        if formal:
            palm = Vector((-s, -.053, -.198 + .034 * s)).normalized()
        hand = (tip - wr).rotation_difference((lift @ bend).inverted() @ palm)
        dorsal = Vector((0., -1., 0.)).cross(tip - wr).normalized() * s
        current = (lift @ bend @ hand) @ dorsal
        target = Vector((s * .889, -.408 - .114 * sin(p.i), 0.))
        if welcome or belt:
            target = Vector((s * .58, -.795, .22))
        if p.i == 13 and welcome:
            target = Vector((.45, -.32, -.80))
        if p.i == 20 and belt:
            target = Vector((-.35,-1.,.25))
        if formal:
            target = Vector((s * .214, -.681, .411 + .083 * s))
        target = (target - palm * palm.dot(target)).normalized()
        turn_hand = atan2(palm.dot(current.cross(target)), current.dot(target))
        turn_hand = max(-.863, min(.863, turn_hand))
        desired = Quaternion(palm, turn_hand) @ lift @ bend @ hand
        bend = bend @ Quaternion((wr - el).normalized(), turn_hand * (.0 if formal else .518))
        # Additional forward swing in degrees, measured against the actual
        # clothing and trade equipment. Positive side is the wearer's left.
        fitting = {(1, -1): 5.02, (3, 1): 4.55, (4, 1): 4.4, (6, 1): 7.28, (8, -1): 4.,
                   (9, -1): .75, (10, 1): -4.8,
                   (12, 1): 1.27, (13, 1): 4.46, (14, -1): 6., (15, -1): -.95, (17, 1): 8.94,
                   (20, -1): .94, (21, 1): 6.1, (22, 1): 4.15, (22, -1): 3.84}
        offset = Quaternion((1., 0., 0.), -radians(fitting.get((p.i, s), 0.)))
        rotate(arm, 'upperarm' + tail, offset @ lift)
        rotate(arm, 'lowerarm' + tail, bend)
        rotate(arm, 'hand' + tail, (lift @ bend).inverted() @ desired)
        from articulate import relax
        relax(arm, f, s, rotate, belt, welcome, formal)
        if stride:
            rotate(arm, 'thigh' + tail, (-stride * s * 14., 0., 0.))
            rotate(arm, 'calf' + tail, (max(0., s * stride) * 19., 0., 0.))
    bpy.context.view_layer.update()


def arguments():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', type=int, nargs='+', default=list(range(1, 25)))
    ap.add_argument('--angles', type=int, nargs='+', default=[-17])
    ap.add_argument('--pixels', type=int, default=1100)
    ap.add_argument('--samples', type=int, default=12)
    ap.add_argument('--stride', type=float, default=0.)
    ap.add_argument('--label', default='fit')
    ap.add_argument('--tris', type=int, default=82000)
    ap.add_argument('--deliver', action='store_true')
    ap.add_argument('--no-render', action='store_true')
    ap.add_argument('--raw', action='store_true')
    ap.add_argument('--rest', action='store_true')
    ap.add_argument('--bare', action='store_true')
    ap.add_argument('--bust', action='store_true')
    return ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


def main():
    args = arguments()
    for i in args.ids:
        scene = studio.setup(args.samples, True)
        p = PEOPLE[i - 1]
        collection = bpy.data.collections.new(p.stem)
        scene.collection.children.link(collection)
        arm, figure = create(p, collection, args)
        if not args.rest:
            pose(arm, figure, args.stride)
        if args.deliver:
            if args.raw or args.bare or args.rest or args.stride:
                raise ValueError('Delivery requires a dressed, refined, idle model')
            from deliver import deliver
            deliver(p, arm)
        if args.no_render:
            continue
        studio.rig_lights(scene)
        for a in args.angles:
            dest = studio.REVIEW / f'{args.label}_{i}_{a}.png'
            if args.bust:
                h = p.height * (p.shoulder + .064)
                studio.photo(scene, dest, (0, 0, h), 2., a, 1.75, args.pixels, args.pixels, .605)
            else:
                ratio = 1.03 if args.rest else .64
                tall = i in (15, 23, 24) and not args.bare
                studio.photo(scene, dest, (0, 0, p.height * (.542 if tall else .5)), 4.6, a,
                             5.2, round(args.pixels * ratio), args.pixels, p.height * (1.18 if tall else 1.106))


if __name__ == '__main__':
    main()
