"""Loose parts: a bit of gear or cloth that lies on nothing, in the stance or in motion. For check.py, inside Blender.

A separate piece is what hangs together by its triangles: a rivet, a seal, a clump of straw, a skirt. Each one must have
another surface within NEAR of some place of it, in every pose. A strap that swings still touches its ring, and a rivet
stays on its belt. What touches nothing floats in the air, whatever the numbers for stretch say.
"""
import numpy as np

import rig_skin as skins
import rig_weights as weights

NEAR = .005                                 # metres
MOVING, STITCH = .008, .008                 # metres in motion, where layers of cloth slide, and for stitches, which stand on their quilt
BIG = .30                                   # metres. A longer garment piece, such as a trouser leg in a skirt, need not touch anything
LOOKS = 1500                                # places of a piece that are asked before it counts as loose


def _pieces(solid):
    """All triangles, the number of the separate piece of every point, and (part, number in it) of every piece."""
    tri, island, owner, base, start = [], [], [], 0, 0
    for part in solid:
        mine = weights.label(len(part.v), skins.edges(part.tri)) if part.name != 'Body' else np.zeros(len(part.v), int)
        tri.append(part.tri + start)
        island.append(mine + base)
        owner += [(part.name, k) for k in range(mine.max() + 1)]
        base, start = base + mine.max() + 1, start + len(part.v)
    return np.concatenate(tri), np.concatenate(island), owner


def _places(rng, x, pieces):
    """Fixed places on every piece, as corners and shares, so that all poses ask the same ones. Also where each piece begins."""
    corner, share, begin = [], [], [0]
    for its in pieces:
        a, b, c = x[its].transpose(1, 0, 2)
        area = np.linalg.norm(np.cross(b - a, c - a), axis=1) + 1e-12
        many = int(np.clip(area.sum() / 2. / 9e-6, 24, LOOKS))
        pick = rng.choice(len(its), many, p=area / area.sum())
        u = np.sort(rng.random((many, 2)), axis=1)
        places = np.stack((u[:, 0], u[:, 1] - u[:, 0], 1. - u[:, 1]), axis=1)
        near_corner = np.arange(many) % 3 == 0          # rings and tips touch with their corners
        places[near_corner] = np.eye(3)[rng.integers(0, 3, near_corner.sum())]
        corner.append(its[pick])
        share.append(places)
        begin.append(begin[-1] + many)
    return np.concatenate(corner), np.concatenate(share), begin


def _nearest(tree, some, of, k):
    """Millimetres from these places of piece k to the nearest other piece, 9000 when none is within .3 m."""
    for reach in (.01, .02, .04, .08, .16, .3):
        far = [d for q in some[::max(1, len(some) // (60 if reach < .05 else 8))].tolist() for _, _, t, d in tree.find_nearest_range(q, reach) if of[t] != k]
        if far:
            return 1000. * min(far)
    return 9000.


def _judged(found, first):
    """The rows with their distance in the stance and whether that is a fault, worst first."""
    for k, row in found.items():
        row['stance_mm'] = round(first.get(k, 0.), 1)
        still = STITCH if 'stitch' in row['piece'].lower() else NEAR
        row['fault'] = not (row['size_mm'] > 1000. * BIG and row['piece'] != 'Equipment') and (row['stance_mm'] > 1000. * still or row['mm'] > 1000. * MOVING)
    return sorted(found.values(), key=lambda r: (not r['fault'], -r['mm']))


def loose(parts, poses, seed=3):
    """[{piece, at, size_mm, pose, mm, stance_mm}] of every piece that is farther than NEAR from all others in some pose, worst first."""
    from mathutils.bvhtree import BVHTree
    rng = np.random.default_rng(seed)
    solid = [p for p in parts if p.name in skins.SOLID and len(p.v)]
    tri, island, owner = _pieces(solid)
    names = np.concatenate([weights.names_of(p) for p in solid])
    of, found, first = island[tri[:, 0]], {}, {}
    x = np.concatenate([p.posed(poses['stance']) for p in solid])
    asked = [k for k in range(len(owner)) if owner[k][0] != 'Body']
    order = np.argsort(of, kind='stable')
    ends = np.searchsorted(of[order], np.arange(len(owner) + 1))
    corner, share, begin = _places(rng, x, [tri[order[ends[k]:ends[k + 1]]] for k in asked])
    good = {}
    for pose in ['stance', *[n for n in poses if n not in ('stance', 'rest', 'flexed', 'overhead', 'elbow', 'raised')]]:
        x = np.concatenate([p.posed(poses[pose]) for p in solid])
        tree = BVHTree.FromPolygons(x.tolist(), tri.tolist(), all_triangles=True)
        dots = np.einsum('nk,nkj->nj', share, x[corner])
        for n, k in enumerate(asked):
            mine = range(begin[n], begin[n + 1])
            hit = next((q for q in ([good[k]] if k in good else []) + list(mine)
                        if any(of[t] != k for _, _, t, _ in tree.find_nearest_range(dots[q].tolist(), NEAR))), None)
            if hit is not None:
                good[k] = hit                           # most likely it touches there in the next pose too
                continue
            mm = _nearest(tree, dots[begin[n]:begin[n + 1]], of, k)
            if pose == 'stance':
                first[k] = mm
            if k not in found or mm > found[k]['mm']:
                its = x[tri[order[ends[k]:ends[k + 1]]]].reshape(-1, 3)
                found[k] = {'piece': str(names[tri[order[ends[k]], 0]]), 'at': its.mean(axis=0).round(3).tolist(),
                            'size_mm': int(1000 * np.linalg.norm(np.ptp(its, axis=0))), 'pose': pose, 'mm': round(mm, 1)}
    return _judged(found, first)


def unheld(parts, poses, near=.003):
    """Groups of gear that touch each other but neither body, clothes nor hair within `near`, in the stance or the walk:
    [{pieces, at, pose, mm}]. A hook must lie on its belt, also when the belt moves."""
    from mathutils.bvhtree import BVHTree
    import rig_gear
    gear = next((p for p in parts if p.name == 'Equipment' and len(p.v)), None)
    if gear is None:
        return []
    pair, island, _ = rig_gear.contacts(gear, poses['stance'], .005, .0045)
    group = weights.label(island.max() + 1, island[pair])[island]
    names, others, found = rig_gear.piece_names(gear), [p for p in parts if p.name != 'Equipment'], {}
    for pose in ['stance', *[n for n in poses if n.startswith('step')]]:
        v, tri, start = [], [], 0
        for p in others:
            v.append(p.posed(poses[pose]))
            tri.append(p.tri + start)
            start += len(p.v)
        tree, x = BVHTree.FromPolygons(np.concatenate(v).tolist(), np.concatenate(tri).tolist(), all_triangles=True), gear.posed(poses[pose])
        for g in np.unique(group):
            mine = group == g
            dots = np.concatenate([x[mine], rig_gear.cover(x, gear.tri[mine[gear.tri].all(axis=1)], .004)[0][len(x):]])
            some = dots[np.random.default_rng(1).permutation(len(dots))].tolist()       # any order finds a hold early. All of them, because 04's knife case holds by one edge
            if any(tree.find_nearest(q, near)[0] is not None for q in some):
                continue
            best = .3
            for q in some[:300]:
                hit = tree.find_nearest(q, best)
                if hit[0] is not None:
                    best = hit[3]
            if 1000. * best > found.get(g, {'mm': 0.})['mm']:
                found[g] = {'pieces': sorted({str(n).split('/')[-1] for n in names[mine]})[:6], 'at': x[mine].mean(axis=0).round(3).tolist(), 'pose': pose,
                            'mm': round(1000. * best, 1)}
    return sorted(found.values(), key=lambda r: -r['mm'])
