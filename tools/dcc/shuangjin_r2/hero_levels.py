"""Hua Yan's lighter versions: LOD1 near 45% and LOD2 near 15% of the triangles, same rig and outline.

    python -B slot.py blender hero_levels.py -- [--levels 1 2] [--views portrait hair_back] [--folder hero_lod]

Everything is reduced by collapsing edges, so the costume is thinned and never redrawn, and materials and maps stay
the ones of the full model. The hair drops cards by hair.LEVELS and the loose strands drop whole hairs. Weights, face
shapes and shading normals are then read off the full surface. LOD1 keeps the face shapes. LOD2 leaves them out with
the mouth and the lashes, which are smaller than a pixel where it appears. Writes stage/25_LOD<n>.blend and
levels.json with triangles, bounds and the outline against the full model.
"""
import argparse
import json
from pathlib import Path
import sys

import bpy
from mathutils.kdtree import KDTree
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import core
import face_chart as fc
import hero_act
import hero_core as hc
import hero_hair
import levels_r2 as levels
import rig_skin as skins

SHARE = {1: .45, 2: .15}
KEEP = {1: {'Eyes': .5, 'Mouth': .45, 'Lashes': 1., 'Strands': .65}, 2: {'Eyes': .14, 'Strands': .40}}
PLACES = {1: (.52, .50), 2: (.19, .22)}    # share that stays of the face and of the jewellery, which are finer than the rest
THIN = {1: .34, 2: .13}                 # share of the triangles that stay on each loose hair that is kept
MOVE = {1: 3., 2: 7.2}                  # millimetres the outline may move: one pixel where the level appears
ANGLES = (0., 45., 90., 135., 180., -45., -90., -135.)


def part(obj):
    return obj.name.removeprefix(hc.STEM + '_').split('_')[0].split('.')[0]


def meshes(ctx):
    return {part(o): o for o in ctx.arm.children if o.type == 'MESH' and len(o.data.polygons)}


def solid(found):
    """All points and triangles of a level at rest."""
    v, tri, n = [], [], 0
    for obj in found.values():
        v.append(core.vertices(obj))
        tri.append(skins.triangles(obj) + n)
        n += len(v[-1])
    return np.concatenate(v), np.concatenate(tri)


def with_locks(body, level):
    """The body and the wide hair cards as one shape. Single flying hairs are left out."""
    (v, tri), (w, more, _) = solid({'Body': body}), hero_hair.locks(level)
    return np.concatenate((v, w)), np.concatenate((tri, more + len(v)))


def outline(v, tri, angle, cell=.001):
    a = np.radians(angle)
    flat = np.stack((v@np.array((np.cos(a), np.sin(a), 0.)) + 1., v[:, 2] + .1), 1)/cell
    mask = np.zeros((1900, 2000), bool)
    for _, r, c, _ in fc.raster(flat[tri], mask.shape):
        mask[r, c] = True
    return mask


def gap(full, now):
    """Mean distance between two outlines in millimetres, and the share of the area that differs."""
    edge = sum((full ^ np.roll(full, 1, k)).sum() for k in (0, 1))*.79
    return round(float((full ^ now).sum()/edge), 3), round(float(100.*(full ^ now).sum()/full.sum()), 3)


def reach(a, b, most=40):
    """How far, in cells, any part of the shape `a` lies outside the shape `b`, and the cells that lie furthest out."""
    rest, grown, k = a & ~b, b.copy(), 0
    rings = [rest]
    while rest.any() and k < most:
        now = grown.copy()
        now[1:] |= grown[:-1]
        now[:-1] |= grown[1:]
        now[:, 1:] |= grown[:, :-1]
        now[:, :-1] |= grown[:, 1:]
        if k % 2:                                       # every other step also goes across, so that it grows round
            now[1:, 1:] |= grown[:-1, :-1]
            now[:-1, :-1] |= grown[1:, 1:]
            now[1:, :-1] |= grown[:-1, 1:]
            now[:-1, 1:] |= grown[1:, :-1]
        grown, k = now, k + 1
        rest = rest & ~grown
        rings = [rings[-1], rest]
    return k, rings[0]


def furthest(one, two, angle, cell=.001):
    """How far in millimetres the outline of either shape lies outside the other.

    The cells of `outline` find the place. There the edges of the one shape are measured to the faces of the other.
    """
    a, worst = np.radians(angle), 0.
    flat = [(np.stack((v@np.array((np.cos(a), np.sin(a), 0.)), v[:, 2], 0.*v[:, 0]), 1), tri) for v, tri in (one, two)]
    masks = [outline(*shape, angle, cell) for shape in (one, two)]
    for mine, other in ((0, 1), (1, 0)):
        _, far = reach(masks[mine], masks[other])
        if not far.any():
            continue
        p, faces = (flat[k][0][flat[k][1]] for k in (mine, other))
        low, high = faces.min(1)[:, :2] - .02, faces.max(1)[:, :2] + .02
        around = lambda q: faces[((low < q[:2]) & (high > q[:2])).all(1)]
        away = lambda q, near: float(np.linalg.norm(hc.closest(q, near) - q, axis=1).min())
        r, c = np.nonzero(far)
        spot = np.stack((c*cell - 1., r*cell - .1, 0.*c), 1)             # as `outline` places its cells
        spot = spot[::max(1, len(spot)//60)]
        for q in spot[np.argsort([-away(q, around(q)) for q in spot])[:6]]:
            near = around(q)
            mine_here = p[((p[..., :2].min(1) < q[:2] + cell) & (p[..., :2].max(1) > q[:2] - cell)).all(1)]
            for s, e in mine_here[:, (0, 1, 1, 2, 2, 0)].reshape(-1, 2, 3):
                line = s + (e - s)*np.linspace(0., 1., 2 + int(np.linalg.norm(e - s)/.0002))[:, None]
                line = line[(abs(line - q) < cell).all(1)]
                worst = max([worst] + [away(point, near) for point in line[np.linspace(0, len(line) - 1, min(len(line), 7)).astype(int)]])
    return round(1000.*worst, 2)


def shading(obj, full, normals, turn=False):
    """Corner normals of the full surface. Where the nearest place faces another way the plain normal stays.

    With `turn` the full normal stays there too, turned to the side the face looks to: for loose strands.
    """
    mesh = obj.data
    v, tri = core.vertices(obj), skins.triangles(obj)
    p = v[tri]
    points = (p*.94 + p.mean(1, keepdims=True)*.06).reshape(-1, 3)
    near, bary = full.at(points)
    own = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    own = np.repeat(own/np.maximum(np.linalg.norm(own, axis=1, keepdims=True), 1e-20), 3, 0)
    place = full.v[near]
    side = np.cross(place[:, 1] - place[:, 0], place[:, 2] - place[:, 0])
    plain = np.empty(3*len(mesh.loops), 'f')
    mesh.corner_normals.foreach_get('vector', plain)
    out = np.einsum('nk,nkj->nj', bary, normals[near])
    wrong = ((side*own).sum(1) <= 0.) | ((out*own).sum(1) <= .1)
    if turn:
        out *= np.where((out*own).sum(1, keepdims=True) < 0., -1., 1.)
        out += own*np.maximum(.35 - (out*own).sum(1, keepdims=True), 0.)
    else:
        out[wrong] = plain.reshape(-1, 3)[wrong]
    mesh.normals_split_custom_set((out/np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)).tolist())
    return float(wrong.mean())


def corner_normals(obj):
    """Mean shading normal at every vertex of the full mesh."""
    n = np.empty(3*len(obj.data.loops), 'f')
    obj.data.corner_normals.foreach_get('vector', n)
    out = np.zeros((len(obj.data.vertices), 3))
    corner = np.empty(len(obj.data.loops), 'i')
    obj.data.loops.foreach_get('vertex_index', corner)
    np.add.at(out, corner, n.reshape(-1, 3))
    return out/np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)


def fewer(obj, share):
    """Keep the longest hairs of the strand object and leave the others out whole."""
    import bmesh
    n = len(obj.data.vertices)
    edge = np.empty(2*len(obj.data.edges), 'i')
    obj.data.edges.foreach_get('vertices', edge)
    a, b = edge.reshape(-1, 2).T
    label = np.arange(n)
    while True:                                         # the lowest number spreads through each hair
        low = label.copy()
        np.minimum.at(low, a, label[b])
        np.minimum.at(low, b, label[a])
        low = low[low]
        if (low == label).all():
            break
        label = low
    v = core.vertices(obj)
    _, label = np.unique(label, return_inverse=True)
    count = np.bincount(label)
    low, high = (np.stack([getattr(np, f).reduceat(v[np.argsort(label, kind='stable'), k], np.cumsum(count) - count)
                           for k in range(3)], 1) for f in ('minimum', 'maximum'))
    order = np.argsort(-np.linalg.norm(high - low, axis=1), kind='stable')
    keep = np.zeros(len(count), bool)
    keep[order[np.cumsum(count[order]) <= share*n]] = True
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[k] for k in np.flatnonzero(~keep[label])], context='VERTS')
    bm.to_mesh(obj.data)
    bm.free()
    return int(keep.sum()), len(keep)


def coarse(obj):
    """1 where the full surface has large faces already: smooth skin, whose outline would show corners first."""
    v = core.vertices(obj)
    edge = np.empty(2*len(obj.data.edges), 'i')
    obj.data.edges.foreach_get('vertices', edge)
    a, b = edge.reshape(-1, 2).T
    far = np.linalg.norm(v[a] - v[b], axis=1)
    count = np.maximum(np.bincount(a, minlength=len(v)) + np.bincount(b, minlength=len(v)), 1)
    mean = (np.bincount(a, far, len(v)) + np.bincount(b, far, len(v)))/count
    return np.clip((mean - .003)/.004, 0., 1.)


def places(ctx, body):
    """The rest, the face and the jewellery as 0, 1 and 2 for every point, and the points that never move.

    The jewellery is the material of that name. The face runs from the brows to under the chin. Fixed are the rims of
    the lids and lips, where the eyes and the mouth begin, and the small pendants of the costume. The third value is 1
    beside those rims, which are thinned last.
    """
    v, tri, slot = core.vertices(body), skins.triangles(body), np.empty(len(body.data.polygons), 'i')
    body.data.polygons.foreach_get('material_index', slot)
    jewel = np.zeros(len(v), bool)
    jewel[tri[['Jewelry' in body.data.materials[k].name for k in slot]]] = True
    head = np.array(ctx.arm.data.bones['head'].head_local)
    eyes = np.concatenate([core.vertices(o) for k, o in meshes(ctx).items() if k == 'Eyes'])
    middle, low = eyes.mean(0), head[2] - .045
    face = ~jewel & (abs(v[:, 0]) < .075) & (v[:, 1] < middle[1] + .055) & (v[:, 2] > low) & (v[:, 2] < middle[2] + .035)
    edge = np.sort(np.concatenate((tri[:, :2], tri[:, 1:], tri[:, ::2])), 1)
    edge, times = np.unique(edge, axis=0, return_counts=True)
    rim = np.zeros(len(v), bool)
    rim[edge[times == 1]] = True
    fixed = (face & rim) | (jewel & (v[:, 2] < low - .05))
    near = np.array([d for _, _, d in map(tree_of(v[face & rim]).find, v.tolist())])
    return np.where(jewel, 2, face.astype(int)), fixed, face*np.clip(1.5 - near/.006, 0., 1.)


def tree_of(points):
    out = KDTree(len(points))
    for k, p in enumerate(points.tolist()):
        out.insert(p, k)
    out.balance()
    return out


def by_place(ctx, body, share, level):
    """Reduce the face, the jewellery and the rest each to its own share, so that all of it comes to `share`."""
    whole = levels.count(body)
    for place, keep in ((1, PLACES[level][0]), (2, PLACES[level][1]), (0, None)):
        kind, fixed, beside = places(ctx, body)
        free = (kind == place) & ~fixed
        here = int(free[skins.triangles(body)].all(1).sum())
        now = levels.count(body)
        ratio = share*whole/now if keep is None else 1. - (1. - keep)*here/now
        guard = np.maximum(levels.fine(ctx, body), coarse(body)) if place == 0 else beside
        shrink(body, ratio, guard, free)
        print('LEVEL place', place, 'free', here, 'body', now, 'to', levels.count(body), flush=True)


def shrink(obj, ratio, guard, free):
    """levels_r2.shrink for a part of a mesh: a point without weight never moves."""
    bpy.context.view_layer.objects.active = obj
    if obj.data.shape_keys:
        obj.shape_key_clear()
    obj.modifiers.clear()
    obj.vertex_groups.clear()
    group, step = obj.vertex_groups.new(name='Free'), np.where(free, np.rint((1. - .55*guard)*20.)/20., 0.)
    for value in np.unique(step):
        group.add(np.flatnonzero(step == value).tolist(), float(value), 'REPLACE')
    mod = obj.modifiers.new('Level', 'DECIMATE')
    mod.ratio, mod.use_collapse_triangulate = ratio, True
    mod.vertex_group, mod.vertex_group_factor = group.name, .35
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.vertex_groups.clear()


def moved(level, body, shown, now, firm, held):
    """How far the outline of a level is from that of the full figure."""
    return {'outline off, mm and % of the area': {f'{a:.0f}': gap(shown[a], outline(*now, a)) for a in ANGLES},
            'body_outline_mm': max(furthest(firm, solid({'Body': body}), a) for a in ANGLES),
            'outline_mm': max(furthest(held, with_locks(body, level), a) for a in ANGLES), 'outline_limit_mm': MOVE[level],
            'furthest move with flying hairs, mm': max(max(reach(shown[a], b)[0], reach(b, shown[a])[0]) for a in ANGLES
                                                       for b in [outline(*now, a)])}


def hang_on(ctx, full, source, names, level):
    """Give every part of the level the weights and shapes of the full figure and put it on the skeleton."""
    for name, obj in full.items():
        obj.modifiers.clear()
        source[name].dress(obj, names, level == 1)
        for block in obj.data.shape_keys.key_blocks if obj.data.shape_keys else ():
            block.value = 0.                            # Blender 5.2 switches a new key fully on
        obj.parent = ctx.arm
        obj.modifiers.new('Deform', 'ARMATURE').object = ctx.arm


def generate(level):
    ctx = hero_act.open_stage()
    ctx.arm.data.pose_position = 'REST'
    names = [b.name for b in ctx.arm.data.bones]
    full = meshes(ctx)
    before = {k: levels.count(o) for k, o in full.items()}
    source = {k: levels.Surface(o, names) for k, o in full.items()}
    normal = {k: corner_normals(full[k]) for k in ('Body', 'Strands')}
    shown = {a: outline(*solid(full), a) for a in ANGLES}
    firm, held = solid({'Body': full['Body']}), with_locks(full['Body'], 0)
    look = [m.name for m in ctx.body.data.materials]
    hair = hero_hair.reduce(ctx, level)
    bpy.data.objects.remove(full.pop('Hair'), do_unlink=True)
    hair.name = hair.data.name = f'{hc.STEM}_Hair'
    for name in [k for k in full if k != 'Body' and k not in KEEP[level]]:
        bpy.data.objects.remove(full.pop(name), do_unlink=True)
    for name, obj in full.items():
        if name == 'Strands':
            kept, hairs = fewer(obj, KEEP[level][name])
            levels.shrink(obj, THIN[level])
        elif name != 'Body':
            levels.shrink(obj, KEEP[level][name])
    rest = levels.count(hair) + sum(levels.count(o) for k, o in full.items() if k != 'Body')
    body = full['Body']
    by_place(ctx, body, (SHARE[level]*sum(before.values()) - rest)/before['Body'], level)
    low, high = source['Body'].v.min(0), source['Body'].v.max(0)
    levels.extremes(body, low, high)
    hang_on(ctx, full, source, names, level)
    turned = shading(body, source['Body'], normal['Body'])
    shading(full['Strands'], source['Strands'], normal['Strands'], turn=True)
    full['Hair'] = hair
    after = {k: levels.count(o) for k, o in full.items()}
    now = solid(full)
    drift = max(abs(now[0].min(0) - np.min([s.v.min(0) for s in source.values()], 0)).max(),
                abs(now[0].max(0) - np.max([s.v.max(0) for s in source.values()], 0)).max())
    body_v = core.vertices(body)
    off = moved(level, body, shown, now, firm, held)
    row = {'triangles': sum(after.values()), 'retained percent': round(100.*sum(after.values())/sum(before.values()), 1),
           'parts': after, 'full': before,
           'whole bounds change, mm': round(1000.*float(drift), 3),
           'outline off, mm and % of the area': off.pop('outline off, mm and % of the area'),
           'body_bounds_change_mm': round(1000.*float(max(abs(body_v.min(0) - low).max(), abs(body_v.max(0) - high).max())), 1),
           **off,
           'flying hairs left out': f'{hairs - kept} of {hairs} loose strands, {hero_hair.locks(level)[2]} narrow cards',
           'corners with a plain normal, %': round(100.*turned, 2),
           'bones': len(ctx.arm.data.bones), 'materials the same': look == [m.name for m in body.data.materials],
           'face shapes': len(body.data.shape_keys.key_blocks) - 1 if body.data.shape_keys else 0}
    ctx.arm.data.pose_position = 'POSE'
    print('LEVEL', level, json.dumps(row), flush=True)
    return ctx, row


def main():
    import hero_views
    import studio
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--levels', type=int, nargs='+', choices=(1, 2), default=[1, 2])
    ap.add_argument('--views', nargs='*', default=[])
    ap.add_argument('--folder', default='hero_lod')
    ap.add_argument('--samples', type=int, default=48)
    ap.add_argument('--pixels', type=int, default=1440)
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    studio.setup()
    path = hc.HERE/'levels.json'
    for level in args.levels:
        ctx, row = generate(level)
        report = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
        report[f'LOD{level}'] = row
        path.write_text(json.dumps(report, indent=1) + '\n', encoding='utf-8')
        core.save(ctx, hc.HERE/'stage'/f'25_LOD{level}.blend')
        if args.views:
            hero_views.device()
            hero_views.shoot(args.views, f'{args.folder}{level}', args.samples, args.pixels)


if __name__ == '__main__':
    main()
