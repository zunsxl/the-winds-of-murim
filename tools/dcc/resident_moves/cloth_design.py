"""Where the cloth joints of a resident sit, and which points they carry. See CLOTH.md.

    python -B tools/dcc/resident_moves/cloth_design.py [--ids 5 9]      writes Staging/Characters/Residents/Cloth/<NN>.npz

Everything that is bound to the thighs and is no legwear counts as hanging: skirts, coats, aprons, plates, tails, what is tied to
the belt, and the mantles. Cells are spread evenly over it, measured along the cloth and not through the air. A point takes the
four nearest. Both sheets of a cloth and both sides of a seam share them, or they would come apart. Every delivered joint that
carries a cell gets a child there. The children rest in everything that was delivered, so nothing approved can change.
"""
import argparse
import re

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

from person import IDS, ROOT, Person

OUT = ROOT / 'Staging/Characters/Residents/Cloth'
LEGWEAR = r'trouser|wrap (top|band)|^(left|right) wrap|ankle wrap|garter|^(left|right) boot|boot welt|cuff hem'
NEVER = r'sleeve|strap|sash$|jacket$|padded jacket|facing$'
ALWAYS = r'mantle|weather cape|tasset|tail|tassel|under coat front fold|document case|robe front|robe border|coat .*border|pleat'
BELT = r'^belt_|^hip_'
MOST = 80
SPACE = .095            # metres between joints at the most, along the cloth
SHEET = .007            # two sheets of one cloth lie nearer to each other than this
SMALL = .16             # a part shorter than this hangs on one joint and stays stiff


def hangs(person):
    """{part: mask of the points that get new weights}, and a name for the garment of each point."""
    rig = person.rig
    leg = [k for k, n in enumerate(rig.names) if n.startswith(('thigh', 'calf'))]
    out = {}
    for part in ('Garments', 'Equipment'):
        q = person.parts.get(part)
        if q is None:
            continue
        bound = (np.isin(q.ids, leg) * q.w).sum(axis=1) > .05
        take = np.zeros(len(q.v), bool)
        for k, name in enumerate(q.pieces):
            mine = q.piece == k
            if not mine.any() or re.search(LEGWEAR, name, re.I) or (q.held[mine][0] != 0):
                continue
            if part == 'Equipment':
                take |= mine & bool(re.search(BELT, name))
            elif re.search(ALWAYS, name, re.I) or (bound[mine].mean() > .45 and not re.search(NEVER, name, re.I)):
                take |= mine
        # Trims lie on their cloth: stitches, fray, patches and rivets go where most of what is next to them goes.
        if part == 'Garments':
            for k, name in enumerate(q.pieces):
                mine = q.piece == k
                if mine.any() and re.search(r'stitch|fray|patch|rivet|darn|mend|lacing|holes|edge|border|band|gold', name, re.I) and not re.search('sleeve', name, re.I):
                    base = ~np.isin(q.piece, [j for j, n in enumerate(q.pieces) if re.search(r'stitch|fray|patch|rivet|darn|mend|lacing|holes', n, re.I)])
                    near = cKDTree(q.v[base]).query(q.v[mine])[1]
                    take[mine] = take[base][near].mean() > .5
        out[part] = take
    return out


def design(person):
    take = hangs(person)
    parts = [n for n in take if take[n].any()]
    v = np.concatenate([person.parts[n].v[take[n]] for n in parts])
    old_ids = np.concatenate([person.parts[n].ids[take[n]] for n in parts])
    old_w = np.concatenate([person.parts[n].w[take[n]] for n in parts])
    base, tri, piece, called = 0, [], [], []
    for n in parts:
        q, m = person.parts[n], take[n]
        number = np.full(len(m), -1)
        number[m] = np.arange(m.sum()) + base
        t = number[q.tri]
        tri.append(t[(t >= 0).all(axis=1)])
        belt = n == 'Equipment'
        piece.append(np.array([len(called) + (0 if not belt else 0) + k for k in q.piece[m]]))
        called += [f'{n}/{p}' for p in q.pieces]
        base += m.sum()
    tri, piece = np.concatenate(tri), np.concatenate(piece)
    _, weld = np.unique(np.round(v, 4), axis=0, return_inverse=True)
    weld = weld.reshape(-1)
    n = weld.max() + 1
    x, mine = np.zeros((n, 3)), np.zeros(n, int)
    x[weld], mine[weld] = v, piece
    t = weld[tri]
    a, b = np.r_[t[:, 0], t[:, 1], t[:, 2]], np.r_[t[:, 1], t[:, 2], t[:, 0]]
    # The other sheet of the same cloth, and trims on what they lie on.
    near = cKDTree(x).query(x, k=12, distance_upper_bound=SHEET)[1]
    rows = np.repeat(np.arange(n), 12)
    cols = near.reshape(-1)
    ok = (cols < n) & (cols != rows)
    rows, cols = rows[ok], cols[ok]
    trim = np.array([bool(re.search(r'stitch|fray|patch|rivet|darn|mend|lacing|holes|edge|border|gold|facing|backing|pleat|hem', c, re.I)) or c.startswith('Equipment') for c in called])
    host = np.arange(len(called))                                      # a trim belongs to one cloth only, or stitches would sew apron and skirt together
    solid = np.flatnonzero(~trim[mine])
    for c in np.unique(mine):
        if trim[c] and len(solid):
            host[c] = np.bincount(mine[solid][cKDTree(x[solid]).query(x[mine == c])[1]]).argmax()
    # What lies on the belt is one body with all its fittings.
    host = np.where([c.startswith('Equipment') for c in called], len(called), host)
    same = host[mine[rows]] == host[mine[cols]]
    a, b = np.r_[a, rows[same]], np.r_[b, cols[same]]
    long = np.linalg.norm(x[a] - x[b], axis=1) + 1e-6
    graph = coo_matrix((long, (a, b)), shape=(n, n)).tocsr()
    graph = graph.maximum(graph.T)
    # Lost islands of trims and the pieces of one belt thing hang together.
    count, isle = connected_components(graph, directed=False)
    size = np.bincount(isle)
    belt = np.array([called[k].startswith('Equipment') for k in mine])
    links = []
    order = np.argsort(-size)
    main = [k for k in order if np.ptp(x[isle == k], axis=0).max() >= SMALL and not belt[isle == k].all()]
    anchor = np.isin(isle, main)
    for k in order:
        if k in main:
            continue
        own = np.flatnonzero(isle == k)
        others = np.flatnonzero((belt if belt[own].all() else anchor) & (isle != k))
        if len(others):
            far, to = cKDTree(x[others]).query(x[own])
            j = far.argmin()
            if far[j] < (.03 if belt[own].all() else .02):
                links.append((own[j], others[to[j]], far[j] + 1e-6))
    if links:
        i, j, d = (np.array(k) for k in zip(*links))
        graph = graph.maximum(coo_matrix((np.r_[d, d], (np.r_[i, j].astype(int), np.r_[j, i].astype(int))), shape=(n, n)).tocsr())
    count, isle = connected_components(graph, directed=False)
    # Farthest point first, in every island at least one joint in its middle.
    joints, best = [], np.full(n, np.inf)
    for k in range(count):
        own = np.flatnonzero(isle == k)
        middle = x[own].mean(axis=0)
        first = own[np.linalg.norm(x[own] - middle, axis=1).argmin()]
        joints.append(first)
        best = np.minimum(best, dijkstra(graph, directed=False, indices=first))
        if np.ptp(x[own], axis=0).max() < SMALL:
            best[own] = 0.
    while len(joints) < MOST and best.max() > SPACE:
        first = int(best.argmax())
        joints.append(first)
        best = np.minimum(best, dijkstra(graph, directed=False, indices=first))
    way = dijkstra(graph, directed=False, indices=joints)              # (joints, points)
    k = np.argsort(way, axis=0)[:min(5, len(joints))]
    d = np.take_along_axis(way, k, axis=0)
    d = np.where(np.isfinite(d), d, 1e3)
    if len(d) < 5:
        d = np.concatenate((d, np.full((5 - len(d), n), 1e3)))
        k = np.concatenate((k, np.zeros((5 - len(k), n), int)))
    edge = np.maximum(d[4], 1.35 * np.maximum(d[0], .02))              # the fifth joint gets nothing, so weights run out smoothly
    w = np.clip(1. - d[:4] / edge, 0., 1.) ** 2
    w /= w.sum(axis=0, keepdims=True)
    cells, share = k[:4].T[weld], w.T[weld]
    order = np.argsort(-share, axis=1)
    cells, share = np.take_along_axis(cells, order, axis=1), np.take_along_axis(share, order, axis=1)
    ids, w, pairs = split(old_ids, old_w, cells, share, x[joints], len(person.rig.names))
    out, begin = dict(joints=np.array([f'cloth_{j:03d}' for j in range(len(pairs))]), parents=np.array([person.rig.names[a] for a, _ in pairs]),
                      cell=np.array([c for _, c in pairs], 'i4'), at=x[joints][[c for _, c in pairs]].astype('f4')), 0
    for p in parts:
        m = take[p]
        end = begin + m.sum()
        out[f'{p}_which'], out[f'{p}_ids'], out[f'{p}_w'] = np.flatnonzero(m).astype('i4'), ids[begin:end].astype('u2'), w[begin:end].astype('f8')
        begin = end
    return out, count, best.max()


ROOM = {1: (4,), 2: (4, 4), 3: (4, 2, 2), 4: (3, 2, 2, 1)}          # cells for each delivered joint of a point. Unreal takes eight influences
OWN = 999               # what stays with the delivered joint itself, because too little of the cloth hangs on it
JOINTS = 150            # with the delivered ones they must stay below 256
FEW = 1.5               # a joint that carries less than so many points gives them to its neighbour


def split(old_ids, old_w, cells, share, at, first):
    """(numbers in pairs, weights, pairs): each delivered weight of a point goes over to children of that joint, one for each cell near the point.

    A share too small for a joint of its own stays where it was. While the children rest, the point is where the delivered weights have it, because the sum for every delivered joint stays."""
    order = np.argsort(-old_w, axis=1)
    bone, much = np.take_along_axis(old_ids, order, axis=1), np.take_along_axis(old_w, order, axis=1)
    much = np.where(much > 1e-6, much, 0.)
    held = (much > 0.).sum(axis=1)
    n = len(bone)
    a, c, w = np.zeros((n, 8), int), np.zeros((n, 8), int), np.zeros((n, 8))
    for many, room in ROOM.items():
        mine = np.flatnonzero(held == many)
        slot = 0
        for k, r in enumerate(room):
            part = share[mine, :r] / share[mine, :r].sum(axis=1, keepdims=True)
            a[mine, slot:slot + r], c[mine, slot:slot + r], w[mine, slot:slot + r] = bone[mine, k, None], cells[mine, :r], much[mine, k, None] * part
            slot += r
    while True:
        key = a * 1000 + c
        live = (w > 0.) & (c != OWN)
        number, where = np.unique(key[live], return_inverse=True)
        carried = np.bincount(where, w[live])
        best = np.zeros(1000)                              # the strongest child of every cell stays
        np.maximum.at(best, number % 1000, carried)
        limit = max(FEW, np.sort(carried)[-JOINTS] if len(carried) > JOINTS else 0.)
        stay = (carried >= limit) | (carried >= best[number % 1000])
        thin, kept = number[~stay], number[stay]
        moved = False
        for t in thin:
            same = kept[kept // 1000 == t // 1000]
            c[(key == t) & live] = same[np.linalg.norm(at[same % 1000] - at[t % 1000], axis=1).argmin()] % 1000 if len(same) else OWN
            moved = True
        if not moved:
            break
    pairs = [(int(t) // 1000, int(t) % 1000) for t in number]
    ids = np.where(live, first + np.searchsorted(number, np.where(live, a * 1000 + c, number[0])), a)
    for k in range(1, 8):                                  # the same joint twice becomes once
        for j in range(k):
            twice = (ids[:, k] == ids[:, j]) & (w[:, k] > 0.) & (w[:, j] > 0.)
            w[twice, j] += w[twice, k]
            w[twice, k] = 0.
    ids[w <= 0.] = 0
    return ids, w, pairs


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--ids', type=int, nargs='+', default=list(IDS))
    OUT.mkdir(parents=True, exist_ok=True)
    for i in ap.parse_args().ids:
        person = Person(i, cloth=False)
        out, islands, far = design(person)
        np.savez_compressed(OUT / f'{i:02d}.npz', **out)
        print(f"{i:02d} {person.key}: {len(out['joints'])} joints in {len(set(out['cell']))} cells, {islands} parts, at most {100 * far:.0f} cm from a joint, "
              f"{sum(len(out[k]) for k in out if k.endswith('_which'))} points", flush=True)


if __name__ == '__main__':
    main()
