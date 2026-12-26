"""Build and re-open the two optional crowd FBX levels from each packed source."""
import argparse
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import studio
from build import bind, pose, reduce_mesh, repair_uv
from clearance import contacts
from deliver import fbx
from figure import Figure
from roster import PEOPLE
from survey import positions
from tailoring import limit, settle, under_load
from verify import arrays, bounds, check_weights, motion, structure, topology


# Body triangle target, retained equipment fraction, include fine alpha strands.
LEVELS = {1: (29900, .529, True), 2: (10800, .276, False)}


class SurfaceWeights:
    """Transfer the finished skin from a point on the high-resolution surface.

    A low-poly hem has much longer edges than its source. Repeating the ankle
    solve on this coarser graph would change which vertices follow the shoes.
    """
    def __init__(self, obj, figure):
        self.v = positions(obj.data).astype('d')
        self.faces = np.empty((len(obj.data.loop_triangles), 3), dtype='i')
        obj.data.loop_triangles.foreach_get('vertices', self.faces.ravel())
        self.tree = BVHTree.FromPolygons(self.v.tolist(), self.faces.tolist(), all_triangles=True)
        self.ids = np.zeros((len(self.v), 4), dtype='i')
        self.w = np.zeros_like(self.ids, dtype='f')
        self.figure = figure
        self.count = len(figure.names)
        mapping = [figure.ids[group.name] for group in obj.vertex_groups]
        for vertex in obj.data.vertices:
            for j, g in enumerate(vertex.groups):
                self.ids[vertex.index, j] = mapping[g.group]
                self.w[vertex.index, j] = g.weight

    def sample(self, points):
        face = np.empty(len(points), dtype='i')
        near = np.empty(points.shape, dtype='d')
        for i, pt in enumerate(points.tolist()):
            hit, _, j, _ = self.tree.find_nearest(pt)
            face[i] = j
            near[i] = hit
        vertices = self.faces[face]
        a, b, c = self.v[vertices].transpose(1, 0, 2)
        ab, ac, aq = b - a, c - a, near - a
        normal = np.cross(ab, ac)
        def dot(u, w):
            return np.einsum('ij,ij->i', u, w)
        area = np.maximum(1.e-26, dot(normal, normal))
        u = dot(np.cross(aq, ac), normal) / area
        v = dot(np.cross(ab, aq), normal) / area
        coeff = np.clip(np.stack((1. - u - v, u, v), axis=1), 0., 1.)
        table = np.zeros((len(points), self.count), dtype='f')
        rows = np.arange(len(points))
        np.add.at(table, (rows[:, None, None], self.ids[vertices]),
                  coeff[:, :, None] * self.w[vertices])
        if np.min(table.sum(axis=1)) < .1:
            raise ValueError('Missing surface weights')
        # Three corners can bring twelve joints. Fade out the weakest, as the
        # primary skin does, instead of cutting the list at four.
        ids, w = limit(self.figure, table.T, 4)
        result = np.rint(1024 * w).astype('i')
        result[rows, np.argmax(w, axis=1)] += 1024 - result.sum(axis=1)
        return ids, result


def level_weights(f, points, triangles, frames, ids, weights):
    """Even out what the longer edges of a level stretch. Joints do not change."""
    edges = np.sort(np.concatenate((triangles[:, :2], triangles[:, 1:], triangles[:, ::2])), axis=1)
    edges = np.unique(edges, axis=0)
    w = weights / 1024.
    held = ((ids == f.ids['head']) * w).sum(axis=1) > .98
    # What hardly follows the other leg below the knee must not come to lean on it.
    left, right = (np.where(np.array([n.startswith(('thigh', 'calf', 'foot', 'ball')) and n.endswith(tail)
                                      for n in f.names])[ids], w, 0.).sum(axis=1) for tail in ('_l', '_r'))
    held |= (points[:, 2] < f.legs[1][1][2]) & (np.minimum(left, right) < .02)
    w = settle(f, points, edges, frames, ids, w, np.flatnonzero(held), 200, 1.6)
    w[w < .002] = 0.
    w /= w.sum(axis=1, keepdims=True)
    result = np.rint(1024 * w).astype('i')
    result[np.arange(len(w)), w.argmax(axis=1)] += 1024 - result.sum(axis=1)
    return result


def gear_level(obj, fraction, f, arm):
    obj.modifiers.clear()
    bpy.context.view_layer.objects.active = obj
    mod = obj.modifiers.new('Reduce hardware', 'DECIMATE')
    mod.ratio = fraction
    mod.use_collapse_triangulate = True
    if f.p.i == 2 and fraction < .3:
        # Keep the pilot's tiny bronze fastener. Losing the complete section
        # would cause the engine importer to omit the metal material on LOD2.
        keep = obj.vertex_groups.new(name='Hardware')
        keep.add(list(range(len(obj.data.vertices))), 1., 'REPLACE')
        tiny = {v for poly in obj.data.polygons
                if obj.material_slots[poly.material_index].name == 'M_SJ_Bronze'
                for v in poly.vertices}
        keep.add(list(tiny), .001, 'REPLACE')
        mod.vertex_group = keep.name
        mod.vertex_group_factor = .93
    bpy.ops.object.modifier_apply(modifier=mod.name)
    if 'Hardware' in obj.vertex_groups:
        obj.vertex_groups.remove(obj.vertex_groups['Hardware'])
    if set(poly.material_index for poly in obj.data.polygons) != set(range(len(obj.material_slots))):
        raise ValueError(f'Empty hardware material slot on {f.p.stem}')
    # A sub-pixel thread can reduce all the way to a pair of coincident
    # triangles. The FBX reader discards one of them. Drop the whole remnant.
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    redundant = {v for face in bm.faces if len(face.verts) == 3
                 and all(len(v.link_faces) == 2 for v in face.verts) for v in face.verts}
    if redundant:
        bmesh.ops.delete(bm, geom=list(redundant), context='VERTS')
        bm.to_mesh(obj.data)
        obj.data.update()
    bm.free()
    repair_uv(obj.data)
    # Preserve the rigid assignment on small detached pieces and restore the
    # normalized weights interpolated at the collapsed harness vertices.
    names = [f.ids[g.name] for g in obj.vertex_groups]
    table = np.zeros((len(f.names), len(obj.data.vertices)), dtype='f')
    for vert in obj.data.vertices:
        for g in vert.groups:
            table[names[g.group], vert.index] = g.weight
    if not table.any(axis=0).all():
        raise ValueError('Unbound equipment on ' + f.p.stem)
    ids, weights = limit(f, table, 4)
    weights = np.rint(1024 * weights).astype('i')
    weights[np.arange(len(weights)), weights.argmax(axis=1)] += 1024 - weights.sum(axis=1)
    obj.vertex_groups.clear()
    bind(obj, arm, f, ids, weights)


def generate(p, level, render):
    tag = f'LOD{level}'
    target, fraction, fibres = LEVELS[level]
    file = studio.ART / 'rig' / (p.stem + '.blend')
    bpy.ops.wm.open_mainfile(filepath=str(file), load_ui=False, use_scripts=False)
    arm, pieces, body = structure(p, 'source')
    original = np.array(bounds(arrays(body)))
    expected = {m.name for obj in pieces for m in obj.material_slots}
    total = sum(len(obj.data.loop_triangles) for obj in pieces)
    f = Figure(p, np.load(studio.REVIEW / f'fit_{p.i:02d}.npz')['v'])
    fitted = SurfaceWeights(body, f)
    frames = under_load(arm, f, pose)
    arm.data.pose_position = 'REST'
    bpy.context.view_layer.update()
    if not fibres:
        for part in pieces:
            if part.name.endswith('_Fibres'):
                bpy.data.objects.remove(part, do_unlink=True)
        expected.discard('M_SJ_Fibres')
    body.modifiers.clear()
    body.vertex_groups.clear()
    reduce_mesh(body, f, target, p.height)
    v = positions(body.data)
    # Keep the two soles grounded even where an extremal vertex was collapsed.
    for side in (-1., 1.):
        region = side * v[:, 0] > 0.
        error = float(np.min(v[region, 2]))
        fade = np.clip((.194 - v[region, 2]) / .122, 0., 1.)
        v[region, 2] -= error * fade * fade * (3. - 2. * fade)
    body.data.vertices.foreach_set('co', v.ravel())
    body.data.update()
    indices, weights = fitted.sample(v)
    tri = np.empty(3 * len(body.data.loop_triangles), dtype='i')
    body.data.loop_triangles.foreach_get('vertices', tri)
    weights = level_weights(f, v.astype('d') / p.height, tri.reshape(-1, 3), frames, indices, weights)
    bind(body, arm, f, indices, weights)
    gear = next(obj for obj in arm.children if obj.name.endswith('_Equipment'))
    gear_level(gear, fraction, f, arm)
    arm.data.pose_position = 'POSE'
    pose(arm, f)
    count = 0
    source_counts = {}
    for obj in arm.children:
        stats = topology(obj)
        count += stats['triangles']
        source_counts[obj.name] = stats['triangles']
        check_weights(obj, 1e-6)
        if not obj.name.endswith('_Fibres') and stats['open_edges']:
            raise ValueError('Unsealed reduction ' + obj.name)
    if count > total * (.54 if level == 1 else .25):
        raise ValueError('Unexpected triangle budget')
    touches = contacts(f, body, gear)
    if any(touches):
        raise ValueError(f'{p.stem} {tag} idle hand intersections {touches}')
    moves = motion(f, arm, body, reduced=True)
    pose(arm, f)
    fbx(p, arm, tag)
    if render:
        scene = bpy.context.scene
        scene.cycles.samples = 10
        studio.rig_lights(scene)
        for angle in (-17, 138):
            path = studio.REVIEW / f'{tag}_{p.i}_{angle}.png'
            studio.photo(scene, path, (0, 0, 1.), 6., angle, 5., 584, 876, 2.211)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    src = studio.STAGE / tag / (p.stem + '.fbx')
    bpy.ops.wm.fbx_import(filepath=str(src), use_anim=False)
    rig, parts, body = structure(p, tag)
    if sum(len(obj.data.loop_triangles) for obj in parts) != count:
        after = {obj.name: len(obj.data.loop_triangles) for obj in parts}
        raise ValueError(f'Reduced FBX counts {source_counts} => {after}')
    if expected != {m.name for obj in parts for m in obj.material_slots}:
        raise ValueError('Reduced FBX slot mismatch')
    for obj in parts:
        check_weights(obj, 1e-4)
        if obj != body and not obj.data.color_attributes:
            raise ValueError(f'Lost vertex colour {obj.name}')
    delta = float(np.max(abs(original - bounds(arrays(body, True)))))
    if delta > .012:
        raise ValueError(f'Excessive bounds drift {delta}')
    return {'triangles': count, 'retained_percent': round(count * 100 / total, 2),
            'max_body_bounds_change_mm': round(1000 * delta, 3),
            'idle_hand_intersections': sum(touches), 'joints': len(rig.data.bones),
            'motion_test': moves,
            'materials': sorted(expected)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ids', type=int, nargs='*')
    ap.add_argument('--render', action='store_true')
    ap.add_argument('--levels', type=int, choices=(1, 2), nargs='+', default=[1, 2])
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    folder = studio.REVIEW / 'quality'
    folder.mkdir(parents=True, exist_ok=True)
    studio.setup()
    results = []
    for i in args.ids or range(1, 25):
        person = PEOPLE[i - 1]
        row = {'asset': person.stem}
        for level in args.levels:
            report = generate(person, level, args.render)
            row[f'LOD{level}'] = report
            print('PASS', person.stem, level, report['triangles'], report['idle_hand_intersections'],
                  flush=True)
        (folder / f'{person.stem}.json').write_text(json.dumps(row, indent=2) + '\n', encoding='utf8')
        results.append(row)
    if len(results) == 24 and len(args.levels) == 2:
        (studio.ART / 'levels.json').write_text(json.dumps(results, indent=2) + '\n', encoding='utf8')


if __name__ == '__main__':
    main()
