"""Two lighter versions of each person as centimetre FBX: LOD1 near 45% and LOD2 near 15% of the triangles.

    python -B slot.py blender levels_r2.py -- --ids 10 19 24 [--levels 1 2] [--scenes DIR]

An owner may offer reduce(ctx, level) in hair, costume or face. It returns new objects, or None after it has
thinned its own part in place. Everything else is decimated here. Weights and face shapes are then read off the full surface, so a level
moves like the full model. LOD1 keeps the face shapes. LOD2 drops them with the mouth, the lashes, the lacing and
the frays, which are smaller than a pixel where it appears.

Reports go to Saved/ShuangjinR2/rig/levels/<stem>.json.
"""
import argparse
import importlib
import json
from pathlib import Path
import sys
import time

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import core  # noqa: E402
import deliver  # noqa: E402
import lod_normals  # noqa: E402
import rig_gear  # noqa: E402
import rig_skin as skins  # noqa: E402
import rig_weights as weights  # noqa: E402
from pose_rig import Rig  # noqa: E402

KEEP = {1: {'Body': .46, 'Garments': .46, 'Equipment': .55, 'Eyes': .5, 'Mouth': .45, 'Lashes': 1., 'Hair': .45},
        2: {'Body': .145, 'Garments': .17, 'Equipment': .27, 'Eyes': .5, 'Hair': .15}}       # with fewer the irises lose their dye
NEAR = {1: .021, 2: .017}       # metres round the middle of an eyeball, seen from the front, where the skin never changes
BEND = .055                     # metres round elbows and knees that keep most of their points
LIMBS = 'upperarm', 'lowerarm', 'thigh', 'calf'
DROP = {1: (), 2: ('lace', 'hole', 'fray')}             # kinds of garment pieces that a level leaves out


class Surface:
    """The finished skin and face shapes, read at the nearest point of the full mesh."""

    def __init__(self, obj, names):
        self.v, self.tri = core.vertices(obj), skins.triangles(obj)
        self.tree = BVHTree.FromPolygons(self.v.tolist(), self.tri.tolist(), all_triangles=True)
        self.full = skins.dense(*skins.table(obj, names), len(names))
        self.shapes = {}
        keys = obj.data.shape_keys
        if keys:
            for block in keys.key_blocks[1:]:
                at = np.empty(3 * len(self.v), 'f')
                block.data.foreach_get('co', at)
                move = at.reshape(-1, 3) - self.v
                if np.abs(move).max() > 1e-6:
                    self.shapes[block.name] = move
            self.basis = keys.key_blocks[0].name

    def at(self, points):
        """Corners of the nearest triangles and the weight of each corner."""
        found = [self.tree.find_nearest(p) for p in points.tolist()]
        hit, face = np.array([list(f[0]) for f in found]), self.tri[[f[2] for f in found]]
        a, b, c = self.v[face].transpose(1, 0, 2)
        n = np.cross(b - a, c - a)
        k = np.maximum(np.einsum('ij,ij->i', n, n), 1e-26)
        s = np.einsum('ij,ij->i', np.cross(hit - a, c - a), n) / k
        t = np.einsum('ij,ij->i', np.cross(b - a, hit - a), n) / k
        bary = np.clip(np.stack((1. - s - t, s, t), axis=1), 0., 1.)
        return face, bary / bary.sum(axis=1, keepdims=True)

    def dress(self, obj, names, shapes):
        points = core.vertices(obj)
        face, bary = self.at(points)
        ids, w = skins.sparse(np.einsum('nk,nkj->nj', bary, self.full[face]))
        skins.write(skins.Part(obj.name, obj, points, None, ids, w), names)
        if obj.data.shape_keys:
            obj.shape_key_clear()
        if shapes and self.shapes:
            obj.shape_key_add(name=self.basis, from_mix=False)
            for name, move in self.shapes.items():
                block = obj.shape_key_add(name=name, from_mix=False)
                block.data.foreach_set('co', (points + np.einsum('nk,nkj->nj', bary, move[face])).astype('f').ravel())


def lids(ctx, v, near):
    """The skin round both eyes. The rims of the lids are the shortest edges of the face, so a collapse takes them first:
    the eyes then stand open and do not close in a blink."""
    e, out = core.vertices(ctx.object('Eyes')), np.zeros(len(v), bool)
    between = (e[:, 0].min() + e[:, 0].max()) / 2.          # not 0: a head may stand beside the middle
    for side in (-1., 1.):
        c = e[side * (e[:, 0] - between) > 0.]
        c = (c.min(axis=0) + c.max(axis=0)) / 2.
        out |= (np.hypot(v[:, 0] - c[0], 1.4 * (v[:, 2] - c[2])) < near) & (v[:, 1] < c[1] + .012)
    return out


def fine(ctx, obj, level=None, poses=()):
    """1 where detail counts most: face, hands, collar and the outline of head and feet.

    Even a little of it weighs more than the shape in the collapse, so what is left out here ends up very coarse.
    The lids, and in LOD1 what stands out furthest on arms and legs, get 1 / .55, which shrink() turns into the weight 0: those
    points never move.
    """
    v = core.vertices(obj)
    h = ctx.p.height
    neck = ctx.arm.data.bones['neck_02'].head_local[2]
    out = np.clip((v[:, 2] - neck) / (.02 * h), 0., 1.)
    out = np.maximum(out, np.clip((.075 * h - v[:, 2]) / (.02 * h), 0., 1.) * .6)
    # The collar lies open below the neck. Without this its crossing edges fold into dark spikes.
    root = np.array(ctx.arm.data.bones['neck_01'].head_local)
    out = np.maximum(out, .8 * np.clip((v[:, 2] - neck + .075 * h) / (.015 * h), 0., 1.)
                     * np.clip((.075 * h - np.linalg.norm(v[:, :2] - root[:2], axis=1)) / (.015 * h), 0., 1.))
    for tail in 'lr':
        wrist = np.array(ctx.arm.data.bones['hand_' + tail].head_local)
        way = np.array(ctx.arm.data.bones['middle_01_' + tail].head_local) - wrist
        out = np.maximum(out, np.clip(((v - wrist) @ way / (way @ way) + .3) / .2, 0., 1.))
        # Arms and legs are straight here, so elbows and knees look smooth and lose their points. Bent, they are the outermost corners.
        for joint in ('lowerarm_', 'calf_'):
            far = np.linalg.norm(v - np.array(ctx.arm.data.bones[joint + tail].head_local), axis=1)
            out = np.maximum(out, .8 * np.clip((BEND + .025 - far) / .025, 0., 1.))
    if level is not None:
        out[lids(ctx, v, NEAR[level])] = 1. / .55
    if level == 1 and poses:                                # LOD2 has no points to spare, and its limit is wider
        still = standing_out(obj, *poses)
        print('OUTLINE', obj.name, len(still), 'of', len(v), 'points stay', flush=True)
        out[still] = 1. / .55
    return out


def standing_out(obj, names, poses, count=240):
    """The points of each limb that reach furthest in some direction, at rest or in some pose (matrices by joint, in the order of names). The outline is made of them: on 04 it lost 3.0 mm
    behind the shin, on 01 3.3 mm at a trouser fold that lies 115 mm from the knee and stands out only when the knee is bent."""
    ids, w = skins.table(obj, names)
    main = ids[np.arange(len(ids)), w.argmax(axis=1)]
    part = skins.Part('Body', obj, core.vertices(obj), skins.triangles(obj), ids, w)
    shapes = [part.v] + [part.posed(m) for m in poses]
    k = np.arange(count) + .5
    z, turn = 1. - 2. * k / count, np.pi * (1. + 5. ** .5) * k
    ways = np.stack((np.sqrt(1. - z * z) * np.cos(turn), np.sqrt(1. - z * z) * np.sin(turn), z))
    out = []
    for limb in LIMBS:
        for tail in 'lr':
            mine = [j for j, n in enumerate(names) if n == f'{limb}_{tail}' or n.startswith(f'{limb}_twist') and n.endswith('_' + tail)]
            rows = np.flatnonzero(np.isin(main, mine))
            if len(rows):
                out += [rows[np.unique((x[rows] @ ways).argmax(axis=0))] for x in shapes]
    return np.unique(np.concatenate(out)) if out else np.zeros(0, int)


def outermost(parts, poses, count=900, near=.004):
    """{part: points} that make the outline of the whole figure, at rest or in some pose. Seen from `count` directions, a part's furthest
    point counts where it reaches as far as the figure does, or up to `near` metres less. On 14 the sheath at the belt is the foremost thing
    at rest, and without this its lower edge went back 11 mm."""
    k = np.arange(count) + .5
    z, turn = 1. - 2. * k / count, np.pi * (1. + 5. ** .5) * k
    ways = np.stack((np.sqrt(1. - z * z) * np.cos(turn), np.sqrt(1. - z * z) * np.sin(turn), z))
    out = {p.name: [] for p in parts}
    for m in (None, *poses):
        far = [(p.v if m is None else p.posed(m)) @ ways for p in parts]
        most = np.max([f.max(axis=0) for f in far], axis=0)
        for p, f in zip(parts, far):
            out[p.name].append(f.argmax(axis=0)[f.max(axis=0) > most - near])
    return {n: np.unique(np.concatenate(q)) for n, q in out.items()}


def held(obj, names, level, edge=(), always=False):
    """Guard for the gear: a tool in the hand stands out from the figure, so every collapsed corner of it shows in the outline.
    `edge`: points of other gear that make the outline of the figure. In LOD1 they never move. In LOD2 they stay only for a person whose
    cast/<NN>/rig.json says "hold_outline": true (`always`), such as 23 with the flag poles on the back."""
    ids, w = skins.table(obj, names)
    hand = np.array([n.startswith('hand') for n in names])
    out = np.where(np.where(hand[ids], w, 0.).sum(axis=1) > .5, 1. / .55 if level == 1 else 1., 0.)
    if (level == 1 or always) and len(edge):
        out[edge] = 1. / .55
        print('OUTLINE', obj.name, len(edge), 'of', len(out), 'points stay', flush=True)
    return out


def weave(obj):
    """The second UV set at the three corners of every triangle, (triangles, 3, 2), or None."""
    mesh = obj.data
    if 'Detail' not in mesh.uv_layers:
        return None
    mesh.calc_loop_triangles()
    uv, loops = np.empty(2 * len(mesh.loops), 'f'), np.empty(3 * len(mesh.loop_triangles), 'i')
    mesh.uv_layers['Detail'].uv.foreach_get('vector', uv)
    mesh.loop_triangles.foreach_get('loops', loops)
    return uv.reshape(-1, 2)[loops].reshape(-1, 3, 2)


def both_sides(uv, tiny=1e-5):
    """Triangles with both signs of U. Costume ends the folds of a panel by a negative U, so such a triangle would squeeze the weave."""
    return np.zeros(0, bool) if uv is None else (uv[..., 0].max(axis=1) > tiny) & (uv[..., 0].min(axis=1) < -tiny)


def one_side(v, tri, uv, piece, full):
    """New corners in the second UV set for the triangles that an edge collapse left across a fold border.

    Each takes the weave of the full triangle it stands for: the nearest one of the same piece that looks the same way, carried on
    over its plane. full: (points, triangles, their weave, the piece of each triangle). Returns (rows, their weave).
    """
    rows = np.flatnonzero(both_sides(uv))
    out = np.empty((len(rows), 3, 2))
    points, corners, plan, owner = full
    n, whole = skins.normals(v, tri)[0], skins.normals(points, corners)[0]
    good = ~both_sides(plan)
    middle = points[corners].mean(axis=1)
    for k, t in enumerate(rows):
        its = np.flatnonzero((owner == piece[t]) & good)
        x = v[tri[t]]
        far = np.linalg.norm(middle[its] - x.mean(axis=0), axis=1) + .02 * (whole[its] @ n[t] < .3)
        for f in its[np.argsort(far)[:12]]:
            a, b, c = points[corners[f]]
            side = np.stack((b - a, c - a), axis=1)
            if np.linalg.norm(np.cross(b - a, c - a)) > 1e-9:
                break                                       # not a sliver
        share = np.linalg.lstsq(side, (x - a).T, rcond=None)[0].T
        out[k] = plan[f][0] + share @ (plan[f][1:] - plan[f][0])
        up = plan[f][:, 0].mean() > 0.
        out[k][:, 0] = np.maximum(out[k][:, 0], 1e-3) if up else np.minimum(out[k][:, 0], -1e-3)
    return rows, out


def piece_of(obj, tri):
    if 'Piece' not in obj.data.attributes:
        return np.zeros(len(tri), 'i')
    owner = np.empty(len(obj.data.vertices), 'i')
    obj.data.attributes['Piece'].data.foreach_get('value', owner)
    return owner[tri[:, 0]]


def keep_border(obj, full):
    """Every triangle of reduced cloth lies on one side of the fold border again."""
    mesh = obj.data
    tri = skins.triangles(obj)
    uv = weave(obj)
    if uv is None or full is None or not both_sides(uv).any():
        return
    rows, new = one_side(core.vertices(obj), tri, uv, piece_of(obj, tri), full)
    loops = np.empty(3 * len(tri), 'i')
    mesh.loop_triangles.foreach_get('loops', loops)
    flat = np.empty(2 * len(mesh.loops), 'f')
    mesh.uv_layers['Detail'].uv.foreach_get('vector', flat)
    flat = flat.reshape(-1, 2)
    flat[loops.reshape(-1, 3)[rows]] = new
    mesh.uv_layers['Detail'].uv.foreach_set('vector', flat.ravel())
    mesh.update()
    print('BORDER', obj.name, len(rows), 'triangles put on one side, left', int(both_sides(weave(obj)).sum()), flush=True)


def shrink(obj, ratio, guard=None):
    """Collapse edges down to a share of the triangles. `guard` runs from 0, free, to 1, protected."""
    bpy.context.view_layer.objects.active = obj
    if obj.data.shape_keys:
        obj.shape_key_clear()
    obj.modifiers.clear()
    obj.vertex_groups.clear()
    mod = obj.modifiers.new('Level', 'DECIMATE')
    mod.ratio, mod.use_collapse_triangulate = ratio, True
    if guard is not None:
        group = obj.vertex_groups.new(name='Free')
        step = np.rint((1. - .55 * guard) * 20.) / 20.
        for value in np.unique(step):
            group.add(np.flatnonzero(step == value).tolist(), float(value), 'REPLACE')
        mod.vertex_group, mod.vertex_group_factor = group.name, .35
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.vertex_groups.clear()


def whole_gear(ctx, obj, tri, few=600):
    """Points of gear that LOD1 keeps as it is.

    Every solid of at most `few` triangles. All the gear of a person has 3,000 to 7,600, so there is little to save, and a collapse tears thin
    solids: the sheath of 14 and the pockets of 19 (44 and 96 triangles) became wedges that showed their inside, the folded towel of 13 (540) too.
    And by name what cast/<NN>/rig.json lists, "whole": ["Over under willow"], beginnings of piece names, for larger wickerwork (the basket of 06)."""
    wish = ctx.settings('rig').get('whole', [])
    names = np.array([str(n).split('/')[-1] for n in rig_gear.piece_names(skins.Part('Equipment', obj, core.vertices(obj), None, None, None))])
    out = np.array([any(n.startswith(q) for q in wish) for n in names], bool)
    lost = [q for q in wish if not any(n.startswith(q) for n in np.unique(names))]
    if lost:
        raise ValueError(f'"whole" in rig.json names gear that the figure does not have: {lost}. It has {sorted(set(names.tolist()))}')
    island = weights.label(len(names), skins.edges(tri))
    return out | (np.bincount(island[tri[:, 0]], minlength=island.max() + 1) <= few)[island]


def back_on(obj, full, owner, off=.001):
    """Every point that a collapse has set beside the thing goes back to the nearest place of its own piece. `owner`: the piece of each full triangle.

    A collapse puts the point that is left where the planes round it meet best. On something thin and woven that can lie far outside:
    15 mm on the fish basket of 06, which then stood out further than the full one.
    """
    v, tri = core.vertices(obj), skins.triangles(obj)
    piece = np.zeros(len(v), 'i')
    if 'Piece' in obj.data.attributes:
        obj.data.attributes['Piece'].data.foreach_get('value', piece)
    before, _ = skins.normals(v, tri)
    new, most = v.astype('d').copy(), 0.
    for k in np.unique(piece):
        own = full.tri[owner == k]
        tree = BVHTree.FromPolygons(full.v.tolist(), own.tolist(), all_triangles=True) if len(own) else full.tree
        for j in np.flatnonzero(piece == k).tolist():
            hit, _, _, away = tree.find_nearest(v[j].tolist())
            if away > off:
                new[j], most = hit, max(most, away)
    moved = np.flatnonzero((new != v).any(axis=1))
    if len(moved):
        obj.data.vertices.foreach_set('co', new.astype('f').ravel())
        obj.data.update()
    after, area = skins.normals(new, tri)
    over = int(((before * after).sum(axis=1)[area > 1e-7] < 0.).sum())
    print('BACK ON', obj.name, len(moved), 'of', len(v), f'points, at most {1000. * most:.1f} mm, triangles that turned over {over}', flush=True)


def folds(obj, full):
    """Places where a reduced skin folds over or cuts a corner, as (triangle corners and middle, ...).

    A triangle counts if it looks away from the skin it stands for, or if its middle lies off it by a good part of its
    own size. Such a triangle shows its dark back as a spike, mostly at a cut edge or a collar.
    """
    v, tri = core.vertices(obj), skins.triangles(obj)
    n, area = skins.normals(v, tri)
    whole, _ = skins.normals(full.v, full.tri)
    out = []
    for k in np.flatnonzero(area > 8e-6).tolist():
        corner = v[tri[k]]
        middle = corner.mean(axis=0)
        _, _, face, away = full.tree.find_nearest(middle.tolist())
        long = np.linalg.norm(corner - np.roll(corner, 1, axis=0), axis=1).max()
        if n[k] @ whole[face] < -.2 or away > max(.006, .12 * long):
            out += [*corner, middle]
    return np.array(out).reshape(-1, 3)


def reduce_skin(ctx, obj, level, ratio, full, rounds=4, poses=()):
    """Collapse the body, look for folds, protect the skin round them and begin again from the full mesh."""
    mesh, guard, best = obj.data.copy(), fine(ctx, obj, level, poses), None
    v = core.vertices(obj)
    for k in range(rounds):
        if k:
            obj.data = mesh.copy()
        shrink(obj, ratio, guard)
        bad = folds(obj, full)
        print('FOLDS', obj.name, 'round', k + 1, len(bad) // 4, bad[3::4][:3].round(3).tolist(), flush=True)
        if best is not None and len(bad) >= best[0]:
            break                                           # what is left lies in folds of the full skin, such as the lips
        best = len(bad), obj.data
        if not len(bad):
            break
        near = np.min([np.linalg.norm(v - p, axis=1) for p in bad], axis=0)
        guard = np.maximum(guard, np.clip(1.6 - near / .02, 0., 1.))
    obj.data = best[1]


def leave_out(obj, kinds):
    """Delete the pieces of some kinds, and what a collapse left without thickness."""
    import bmesh
    names = np.array(json.loads(obj['kinds']))
    layer = obj.data.attributes.get('Piece')
    if layer is None:
        return
    owner = np.empty(len(obj.data.vertices), 'i')
    layer.data.foreach_get('value', owner)
    gone = np.flatnonzero(np.isin(names[np.clip(owner, 0, None)], kinds))
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[k] for k in gone.tolist()], context='VERTS')
    bm.to_mesh(obj.data)
    bm.free()


def ground(ctx, obj):
    """Put both soles back on the floor where a lowest point was collapsed."""
    v = core.vertices(obj)
    for side in (-1., 1.):
        rows = side * v[:, 0] > 0.
        fade = np.clip((.19 - v[rows, 2]) / .12, 0., 1.)
        v[rows, 2] -= v[rows, 2].min() * fade * fade * (3. - 2. * fade)
    obj.data.vertices.foreach_set('co', v.astype('f').ravel())
    obj.data.update()


def extremes(obj, low, high):
    """Move the outermost points back to the bounds of the full body."""
    v = core.vertices(obj)
    for k in range(3):
        for edge, pick in ((low, np.argmin), (high, np.argmax)):
            at = pick(v[:, k])
            gap = edge[k] - v[at, k]
            near = np.clip(1. - np.linalg.norm(v - v[at], axis=1) / .03, 0., 1.)
            v[:, k] += gap * near
    obj.data.vertices.foreach_set('co', v.astype('f').ravel())
    obj.data.update()


def offered(ctx, level):
    """Objects that their owners reduce better than a collapse can, by part."""
    out, before = {}, {o.name: count(o) for o in deliver.parts(ctx)}
    for owner in ('hair', 'costume', 'face'):
        if not core.owns(owner):
            continue
        module = importlib.import_module(owner)
        if hasattr(module, 'reduce'):
            try:
                made = module.reduce(ctx, level)
            except Exception as fault:                      # a plain collapse would still give a level, but a worse one that nobody notices
                raise RuntimeError(f'LEVEL {ctx.p.i:02d} {owner}.reduce failed: {fault!r}') from fault
            for obj in made if isinstance(made, (list, tuple)) else [made] if made else []:
                out[obj.name.removeprefix(core.stem(ctx.p) + '_').split('_')[0].split('.')[0]] = obj
    for obj in deliver.parts(ctx):
        if count(obj) < before.get(obj.name, 0):
            out[obj.name.rsplit('_', 1)[-1]] = obj
    return out


def count(obj):
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def generate(i, level, scenes):
    ctx = core.open_person(i, scenes / f'{i:02d}.blend')
    deliver.ready(ctx)
    rig = Rig.of(ctx.arm)
    stance = rig.read(ctx.arm).world().copy()
    bent = [m for k, m in skins.exercises(ctx, rig, stance).items() if k in ('stance', 'stride_l', 'stride_r', 'crouch')]
    edge = outermost([p for p in skins.gather(ctx, rig.names) if p.name in skins.SOLID], bent)
    ctx.arm.data.pose_position = 'REST'
    names = [b.name for b in ctx.arm.data.bones]
    full = {o.name.rsplit('_', 1)[-1]: o for o in deliver.parts(ctx)}
    before = {k: count(o) for k, o in full.items()}
    source = {k: Surface(o, names) for k, o in full.items()}
    cloth = full.get('Garments')
    cloth = cloth and (source['Garments'].v, source['Garments'].tri, weave(cloth), piece_of(cloth, source['Garments'].tri))
    v = source['Body'].v
    low, high = v.min(axis=0), v.max(axis=0)
    ctx.notes['outline'] = edge                             # costume.reduce keeps these points of the garments
    ready = offered(ctx, level)
    for part, obj in full.items():
        if part not in KEEP[level]:
            for old in {obj, ready.get(part, obj)}:
                bpy.data.objects.remove(old, do_unlink=True)
            continue
        if ready.get(part) is obj:
            obj.shape_key_clear() if obj.data.shape_keys else None
        elif part in ready:
            name = obj.name
            bpy.data.objects.remove(obj, do_unlink=True)
            obj = ready[part]
            obj.name = obj.data.name = name
        else:
            if part == 'Garments' and DROP[level]:
                leave_out(obj, DROP[level])
            ratio = min(1., KEEP[level][part] * before[part] / count(obj))
            if part == 'Body':
                reduce_skin(ctx, obj, level, ratio, source[part], poses=(rig.names, bent))
            elif part == 'Equipment':
                owner, guard = piece_of(obj, source[part].tri), held(obj, names, level, edge.get('Equipment', ()), ctx.settings('rig').get('hold_outline', False))
                if level == 1:
                    whole = whole_gear(ctx, obj, source[part].tri)
                    share = float(whole[source[part].tri[:, 0]].mean())
                    ratio, guard = share + (1. - share) * ratio, np.where(whole, 1. / .55, guard)
                    if share:
                        print('WHOLE', obj.name, f'{100. * share:.0f} % of the gear stays as it is', flush=True)
                shrink(obj, ratio, guard)
                back_on(obj, source[part], owner, (.001, .006)[level - 1])     # in LOD2 only what lies far out: points a little outside make up for the corners it lost (23)
            else:
                shrink(obj, ratio)
        if part == 'Garments':
            keep_border(obj, cloth)
        if part == 'Body':
            ground(ctx, obj)
            extremes(obj, low, high)
        obj.modifiers.clear()
        source[part].dress(obj, names, level == 1)
        obj.parent = ctx.arm
        obj.modifiers.new('Deform', 'ARMATURE').object = ctx.arm
    deliver.ready(ctx)
    after = {o.name.rsplit('_', 1)[-1]: count(o) for o in deliver.parts(ctx)}
    dest = deliver.fbx(ctx, core.STAGE / f'LOD{level}' / f'{core.stem(ctx.p)}.fbx')
    repaired = lod_normals.repair(dest)
    now = core.vertices(ctx.object('Body'))
    drift = max(np.abs(now.min(axis=0) - low).max(), np.abs(now.max(axis=0) - high).max())
    row = {'triangles': sum(after.values()), 'retained_percent': round(100. * sum(after.values()) / sum(before.values()), 1),
           'parts': after, 'body_bounds_change_mm': round(1000. * float(drift), 3), 'file': dest.name,
           'made_by_owner': sorted(ready), 'repaired_corner_normals': repaired}
    print('LEVEL', f'{i:02d}', level, row, flush=True)
    return ctx, row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', type=int, nargs='+', required=True)
    ap.add_argument('--levels', type=int, nargs='+', choices=(1, 2), default=[1, 2])
    ap.add_argument('--scenes', type=Path, default=core.SCENES)
    ap.add_argument('--keep', type=Path, help='Also save the reduced scenes in this folder')
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    folder = core.WORK / 'rig' / 'levels'
    folder.mkdir(parents=True, exist_ok=True)
    for i in args.ids:
        for level in args.levels:
            ctx, row = generate(i, level, args.scenes)
            path = folder / f'{core.stem(ctx.p)}.json'
            report = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
            report[f'LOD{level}'] = row
            begun = time.time()
            path.write_text(json.dumps(report, indent=1) + '\n', encoding='utf-8', newline='\n')
            deliver.fresh(path, begun, 100)
            if args.keep:
                deliver.fresh(core.save(ctx, args.keep / f'{i:02d}_LOD{level}.blend'), begun)


if __name__ == '__main__':
    main()
