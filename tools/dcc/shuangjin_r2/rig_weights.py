"""What rig.py needs to know about cloth before and after rig_fit.py solves its weights: seams between panels, skirts shared
by both legs, skin that follows the garment over it, old clothing to bury, and stiff or loose bits that ride on cloth.
"""
import json
import re

import numpy as np

import rig_skin as skins

STIFF = ('plate', 'lace', 'hole', 'small', 'solid', 'metal')      # kinds that ride on the cloth under them
EDGE = ('fray', 'trim', 'hem')                                    # kinds sewn along an edge
TAIL = re.compile(r'(tail|tassel|thong end|turned end|tongue)( \d+)?( fray| edge.*)?$')   # loose ends, by name
LONGEST = .085                                                    # an island no longer than this moves as one


class Graph:
    """All cloth of a person as one net: mesh edges, welded doubles and stitches between stacked layers."""

    def __init__(self, v, tri, link=.011):
        self.v, self.tri = v, tri
        self.edge = skins.edges(tri)
        self.rest = np.maximum(np.linalg.norm(self.v[self.edge[:, 0]] - self.v[self.edge[:, 1]], axis=1), 1e-5)
        self.n = skins.vertex_normals(v, tri)
        self.island = label(len(self.v), self.edge)
        self.link(link)

    def link(self, reach):
        """Tie each point to the nearest point of another island that faces the same way."""
        order = np.lexsort(np.floor(self.v / reach).astype(int).T)
        cell = np.floor(self.v / reach).astype(int)
        code = (cell[:, 0] + 512) * 1048576 + (cell[:, 1] + 512) * 1024 + cell[:, 2] + 512
        order = np.argsort(code, kind='stable')
        codes = code[order]
        best, near = np.full(len(self.v), np.inf), np.full(len(self.v), -1)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    want = code + dx * 1048576 + dy * 1024 + dz
                    low = np.searchsorted(codes, want, 'left')
                    count = np.searchsorted(codes, want, 'right') - low
                    # A handful of candidates per cell is plenty to find a neighbour layer.
                    for k in range(min(14, int(count.max()) if len(count) else 0)):
                        i = np.flatnonzero(count > k)
                        j = order[low[i] + k]
                        d = np.linalg.norm(self.v[i] - self.v[j], axis=1)
                        ok = (self.island[i] != self.island[j]) & (d < np.minimum(best[i], reach)) \
                            & (np.einsum('ij,ij->i', self.n[i], self.n[j]) > .35)
                        best[i[ok]], near[i[ok]] = d[ok], j[ok]
        i = np.flatnonzero(near >= 0)
        self.near = near
        self.stitch = np.stack((i, near[i]), axis=1)

    def sewn(self, reach=.002):
        """Pairs of points at a seam between two panels."""
        pairs = self.stitch[np.linalg.norm(self.v[self.stitch[:, 0]] - self.v[self.stitch[:, 1]], axis=1) < reach]
        return np.unique(np.sort(pairs, axis=1), axis=0)

def label(count, edge):
    """Island number of every point."""
    out = np.arange(count)
    a, b = edge.T
    while True:
        low = np.minimum(out[a], out[b])
        new = out.copy()
        np.minimum.at(new, a, low)
        np.minimum.at(new, b, low)
        new = new[new]
        if np.array_equal(new, out):
            return np.unique(out, return_inverse=True)[1]
        out = new


def round_skirt(graph, full, rows, legs, middle, hold):
    """Share a closed skirt between the legs evenly over its whole width.

    With a narrow blend a step would pull the strip between the legs apart. Coats with a split and aprons keep
    their weights: each panel follows its own leg. `legs` lists the joints of the left leg and their right twins.
    """
    v, some = graph.v[rows], []
    centre = middle(v)
    for k in np.unique(graph.island[rows]):
        mine = np.flatnonzero(graph.island[rows] == k)
        z = v[mine][:, 2]
        low = mine[z < np.quantile(z, .4)]
        turn = np.arctan2(*(v[low] - centre[low])[:, :2].T)
        around = np.unique(np.floor((turn + np.pi) / (2. * np.pi) * 24.).clip(0, 23))
        if len(mine) < 200 or len(around) < 21:
            continue
        x = v[mine][:, 0] - centre[mine][:, 0]
        row = np.floor((z - z.min()) / .04).astype(int)
        wide = np.zeros(row.max() + 1)
        np.maximum.at(wide, row, abs(x))
        u = np.clip(x / np.maximum(np.interp((z - z.min()) / .04 - .5, np.arange(len(wide)), wide), .03), -1., 1.)
        left = .5 + .5 * (1.2 * u - .2 * u ** 3)
        at, k = rows[mine], hold[rows[mine]]
        for a, b in legs:
            both = full[at, a] + full[at, b]
            full[at, a] += k * (both * left - full[at, a])
            full[at, b] += k * (both * (1. - left) - full[at, b])
        some.append(at)
    return np.concatenate(some) if some else np.zeros(0, int)


def tuck(graph, full, skin, hold, reach=.05):
    """Skin under a garment moves with that garment, so the old sculpt cannot come through it.

    The change starts a little way inside the covered area. Skin that shows keeps its weights.
    """
    from mathutils.bvhtree import BVHTree
    tri = graph.tri[~skin[graph.tri].any(axis=1)]
    rows = np.flatnonzero(skin & (hold > 0.))
    if not len(tri) or not len(rows):
        return full
    tree = BVHTree.FromPolygons(graph.v.tolist(), tri.tolist(), all_triangles=True)
    covered, found = np.zeros(len(full)), []
    for i in rows.tolist():
        at, way = graph.v[i] - .004 * graph.n[i], graph.n[i]
        hit, face, f, d = tree.ray_cast(at.tolist(), way.tolist(), reach)
        if hit is not None:
            covered[i] = 1.
            found.append((i, f, *hit))
    if not found:
        return full
    found = np.array(found, 'd')
    index, face, at = found[:, 0].astype(int), tri[found[:, 1].astype(int)], found[:, 2:]
    a, b, c = graph.v[face].transpose(1, 0, 2)
    near = 1. / np.maximum(np.stack([np.linalg.norm(at - q, axis=1) for q in (a, b, c)], axis=1), 1e-5)
    over = np.einsum('nk,nkj->nj', near / near.sum(axis=1, keepdims=True), full[face])
    # Shrink the covered area by a few rings, then fade.
    mask = covered.copy()
    p, q = np.concatenate((graph.edge, graph.edge[:, ::-1])).T
    both = skin[p] & skin[q]
    p, q = p[both], q[both]
    for _ in range(4):
        low = mask.copy()
        np.minimum.at(low, p, mask[q])
        mask = low
    count = np.maximum(np.bincount(p, minlength=len(full)), 1)
    for _ in range(4):
        mask = np.minimum(.4 * mask + .6 * np.bincount(p, mask[q], len(full)) / count, covered)
    k = (mask[index] * hold[index])[:, None]
    full[index] = ((1. - k) * full[index] + k * over).astype(full.dtype)
    # The covering cloth jumps from one garment to the next. Even that out on the skin.
    some = index[k[:, 0] > .02]
    if len(some):
        start = np.zeros(len(full), bool)
        start[some] = True
        both = start[p]
        p, q = p[both], q[both]
        used, a = np.unique(p, return_inverse=True)
        n = np.bincount(a)[:, None]
        for _ in range(8):
            total = np.zeros((len(used), full.shape[1]), full.dtype)
            np.add.at(total, a, full[q])
            full[used] = .5 * full[used] + .5 * total / n
    return full


def bury(rig, body, over, poses, hold, middle, calm, reach=.07, margin=.025, deep=.001):
    """Triangles of the body that a garment hides at rest and that come through it in a pose.

    The sculpt still has its old skirts and sleeves under the new clothes. What pokes out can go: it lies at
    least `margin` metres inside the covered area, so no gap shows beside a collar or a hem.
    What pokes out closer to a hem in one of the `calm` poses is pressed in instead, by 8 mm at most. Returns both.
    """
    from mathutils.bvhtree import BVHTree
    v = body.v
    n = skins.vertex_normals(v, body.tri)
    out = v - middle(v)
    out[:, 2] = 0.
    out /= np.maximum(np.linalg.norm(out, axis=1), 1e-6)[:, None]
    tree = BVHTree.FromPolygons(over.v.tolist(), over.tri.tolist(), all_triangles=True)
    used, covered, found = np.unique(body.tri), np.zeros(len(v), bool), []
    for i in used[hold[used] > 0.].tolist():
        # Straight out of the skin, or away from the trunk for the inner side of an old skirt.
        for way in (n[i], out[i]):
            hit, _, f, d = tree.ray_cast((v[i] - .002 * way).tolist(), way.tolist(), reach)
            if hit is not None:
                covered[i] = True
                found.append((i, f, *hit, *way))
                break
    if not found:
        return np.zeros(0, int), np.zeros_like(v)
    found = np.array(found, 'd')
    index, face, at, way = found[:, 0].astype(int), over.tri[found[:, 1].astype(int)], found[:, 2:5], found[:, 5:]
    near = 1. / np.maximum(np.stack([np.linalg.norm(at - over.v[face[:, k]], axis=1) for k in range(3)], axis=1), 1e-5)
    near /= near.sum(axis=1, keepdims=True)
    side = np.sign(np.einsum('ij,ij->i', skins.normals(over.v, over.tri)[0][found[:, 1].astype(int)], way))
    bad, out_by = np.zeros(len(v), bool), np.zeros(len(index))
    for m, everyday in zip(poses, calm):
        x, y = body.posed(m)[index], over.posed(m)
        a, b, c = y[face].transpose(1, 0, 2)
        up = np.cross(b - a, c - a) * side[:, None]
        up /= np.maximum(np.linalg.norm(up, axis=1), 1e-12)[:, None]
        q = np.einsum('nk,nkj->nj', near, y[face])
        depth = np.einsum('ij,ij->i', x - q, up)
        bad[index[depth > -deep]] = True
        if everyday:
            out_by = np.maximum(out_by, depth + 2. * deep)
    p, q = np.concatenate([a for a in (skins.edges(body.tri), skins.edges(body.tri)[:, ::-1])]).T
    def grow(mask, rings):
        for _ in range(rings):
            mask = mask | (np.bincount(p, mask[q], len(v)) > 0)
        return mask
    # The garment itself may end here, so skin near anything that shows stays.
    shown = np.flatnonzero(~covered & np.isin(np.arange(len(v)), used))
    safe = np.ones(len(v), bool)
    if len(shown):
        from mathutils.kdtree import KDTree
        near_shown = KDTree(len(shown))
        for k, i in enumerate(shown.tolist()):
            near_shown.insert(v[i].tolist(), k)
        near_shown.balance()
        safe[used] = [near_shown.find(v[i].tolist())[2] > margin for i in used.tolist()]
    gone = grow(bad & safe, 2) & safe
    # Fade the pressed place out over its surroundings, or it would leave a step.
    push = np.zeros(len(v))
    push[index] = np.clip(np.where(out_by > 2. * deep, out_by, 0.), 0., .008)
    count, wide = np.maximum(np.bincount(p, minlength=len(v)), 1), push.copy()
    for _ in range(6):
        wide = np.maximum(wide, .9 * np.bincount(p, wide[q], len(v)) / count)
    inward = np.zeros_like(v)
    inward[index] = -way
    return np.flatnonzero(gone[body.tri].all(axis=1)), inward * (wide * covered * hold)[:, None]


def tuck_rims(body, over, hold, reach=.012, under=.0015, rings=7):
    """Moves that draw the cut edges of the body in under the garment that made the cut necessary.

    Costume cuts skin and old clothing that a garment hides. Where the old shape is wider than the new hem, its rim
    would stand out as a dark slit. The pull fades out over the surface around it.
    """
    from mathutils.bvhtree import BVHTree
    v, tri = body.v, body.tri
    # Edges that lie on each other are closed, even without shared points.
    _, one, same = np.unique(np.round(v, 5), axis=0, return_index=True, return_inverse=True)
    whole = one[same.ravel()][tri]
    e, count = np.unique(np.sort(np.stack((whole.ravel(), np.roll(whole, -1, axis=1).ravel()), axis=1), axis=1), axis=0, return_counts=True)
    rim = np.unique(e[count == 1])
    move, pull = np.zeros_like(v), np.zeros(len(v))
    tree = BVHTree.FromPolygons(over.v.tolist(), over.tri.tolist(), all_triangles=True)
    n = skins.vertex_normals(v, tri)
    for i in rim[hold[rim] > 0.].tolist():
        out, back = n[i].tolist(), (-n[i]).tolist()
        if tree.ray_cast((v[i] + .0002 * n[i]).tolist(), out, .06)[0] is not None:
            continue                                    # the garment covers this place, as it should
        deep, at = 0., v[i] + .0002 * n[i]
        while deep < reach:                             # through the cloth and its lining
            hit, _, _, d = tree.ray_cast(at.tolist(), back, .004 if deep else reach)
            if hit is None:
                break
            deep, at = deep + d + .0004, np.array(hit) - .0004 * n[i]
        if deep:
            move[i], pull[i] = -min(deep + under, reach) * n[i], 1.
    if not pull.any():
        return move
    p, q = np.concatenate((skins.edges(tri), skins.edges(tri)[:, ::-1])).T
    fixed, field = pull > 0., move.copy()
    for step in range(rings):
        near = (np.bincount(p, pull[q] > 0., len(v)) > 0) & ~fixed
        total = np.maximum(np.bincount(p, pull[q] > 0., len(v)), 1)
        spread = np.stack([np.bincount(p, field[q, k] * (pull[q] > 0.), len(v)) for k in range(3)], axis=1) / total[:, None]
        new = near & (pull == 0.)
        field[near] = spread[near] * (1. - 1. / (rings - step + 1))
        pull[new] = 1.
    # Points in the same place move together.
    return (field * hold[:, None])[one[same.ravel()]]


class Riders:
    """Stiff bits, frays and bindings that sit on the cloth beneath them. Short islands move as one piece.

    A piece whose name starts with another piece's name ("Breast board lacing")
    rides on that piece. Loose ends lie on the cloth behind them, whatever they are tied to. Everything
    else rides on the nearest cloth.
    """

    def __init__(self, v, edge, kinds, names, movable, tri=None, tails=None, stance=None):
        """tails: {name of a loose end: {"on": [the pieces it lies on], "rounds": how often its weights are evened, 14 without,
        "swing": share of its length, from the lower end, that turns as one piece with what it lies on}}. A strap over scales
        needs that: scales slide over each other, and a strap that follows each of them goes under the next.

        A cord that is tied to gear says "on": ["Equipment"], or ["cloth", "Equipment"] if it leads from the gear over the clothes.
        Then the nearest place in the stance counts (stance: all points there), where Costume has laid the cord.
        """
        self.tails, self.swing, self.stance = tails or {}, {}, v if stance is None else stance
        self.on_gear = np.zeros(len(v), bool)
        self.v, self.names, self.kinds, self.tri = v, names, kinds, tri
        self.island = label(len(v), edge)
        self.count = self.island.max() + 1
        low, top = np.full((self.count, 3), np.inf), np.full((self.count, 3), -np.inf)
        np.minimum.at(low, self.island, v)
        np.maximum.at(top, self.island, v)
        short = ((top - low).max(axis=1) < LONGEST)[self.island]
        self.whole = (short | np.isin(kinds, STIFF)) & movable & (kinds != 'skin')
        self.loose = np.array([n for n in np.unique(names) if TAIL.search(n)])
        self.hang = np.isin(names, self.loose) & movable
        self.mine = self.whole | (np.isin(kinds, EDGE) & movable) | self.hang
        self.mine |= np.isin(names, [n for n, t in self.tails.items() if t.get('on')]) & movable
        self.edge = edge[self.hang[edge].all(axis=1)]
        self.own = {n: edge[(names[edge] == n).all(axis=1)] for n in self.tails}
        self.edge = self.edge[~np.isin(names[self.edge], list(self.tails)).any(axis=1)]

    def nearest(self, rows, among, v=None):
        from mathutils.kdtree import KDTree
        v = self.v if v is None else v
        tree = KDTree(len(among))
        for k, p in enumerate(v[among].tolist()):
            tree.insert(p, k)
        tree.balance()
        return np.array([among[tree.find(p)[1]] for p in v[rows].tolist()], 'i')

    def on_plate(self, rows, among):
        """For holes and laces: a point of the scale that each whole bit lies on. Scales overlap, so the nearest corner is
        often one of the neighbour, and the bit would leave its scale in motion. The nearest surface is the right one."""
        import rig_gear
        from mathutils.kdtree import KDTree
        own = np.zeros(len(self.v), bool)
        own[among] = True
        dots, corner = rig_gear.cover(self.v, self.tri[own[self.tri].all(axis=1)], .003)
        dots, corner = dots[len(self.v):], corner[len(self.v):]
        tree = KDTree(len(dots))
        for k, p in enumerate(dots.tolist()):
            tree.insert(p, k)
        tree.balance()
        isl, where = np.unique(self.island[rows], return_inverse=True)
        host = np.empty(len(isl), 'i')
        for k in range(len(isl)):
            mine = self.v[rows[where == k]]
            near = [tree.find(p) for p in mine[::max(1, len(mine) // 12)].tolist()]
            plates = self.island[corner[[q[1] for q in near]]]
            most = np.bincount(plates).argmax()             # the scale that most of the bit lies on
            host[k] = corner[near[int(np.flatnonzero(plates == most)[0])][1]]
        return host[where]

    def host(self, cloth):
        """Find the points that carry each rider, carriers before the things they carry."""
        every = np.unique(self.names[self.mine])
        pieces = np.unique(self.names)
        parent = {n: '' if n in self.loose and not n.endswith('fray') else
                  max((q for q in pieces if q != n and n.startswith(q + ' ')), key=len, default='') for n in every}
        depth = {}
        for n in every:
            depth[n], q = 0, n
            while parent.get(q):
                depth[n], q = depth[n] + 1, parent[q]
            chain = [n]
            while parent.get(chain[-1]):
                chain.append(parent[chain[-1]])
            if any(self.tails.get(q, {}).get('on') for q in chain):
                depth[n] += 9                               # the scales it lies on have their weights by then
        stiff = set(self.names[self.whole])
        self.turns = []
        free = np.flatnonzero(cloth & ~self.mine)
        for n in sorted(every, key=lambda n: depth[n]):
            rows = np.flatnonzero(self.mine & (self.names == n))
            # A binding runs across many small plates, so it follows their continuous backing.
            on = parent[n] + ' backing' if parent[n] + ' backing' in pieces and n not in stiff else parent[n]
            among = np.flatnonzero(self.names == on) if on else free
            tail = self.tails.get(n, {})
            if tail.get('on') and len(rows):
                under = np.flatnonzero(np.isin(self.names, tail['on']) | ('cloth' in tail['on']) & cloth & ~self.mine)
                if 'swing' in tail:
                    z = self.v[rows, 2]
                    low = rows[z <= z.min() + tail['swing'] * np.ptp(z)]
                    end = low[self.v[low, 2] <= z.min() + tail.get('like', .4) * np.ptp(z)]        # the rows at the belt hardly move
                    self.swing[n] = low, self.nearest(end, under)
                elif 'Equipment' in tail['on']:
                    host = self.nearest(rows, under, self.stance)
                    self.on_gear[rows] = True
                    self.turns.append((rows, host))
                    continue
                else:
                    among = under
            scales = self.tri is not None and on and len(rows) and self.kinds[rows[0]] in ('hole', 'lace') and (self.kinds[among] == 'plate').all()
            self.turns.append((rows, self.on_plate(rows, among) if scales else self.nearest(rows, among)))

    def seat(self, full):
        for rows, on in self.turns:
            full[rows] = full[on]
            name = self.names[rows[0]] if len(rows) else ''
            if name in self.tails:
                if name in self.swing:
                    low, under = self.swing[name]
                    full[low] = full[under].mean(axis=0)
                self.even(full, self.own[name], self.tails[name].get('rounds', 14))
            elif self.hang[rows].any():
                self.even(full, self.edge)
            one = rows[self.whole[rows]]
            if len(one):
                isl = np.unique(self.island[one], return_inverse=True)[1]
                n = np.bincount(isl)
                for j in np.flatnonzero(full[one].any(axis=0)):
                    full[one, j] = (np.bincount(isl, full[one, j]) / n)[isl]
        return full

    @staticmethod
    def even(full, edge, rounds=14):
        """Loose ends cross from one garment to the next, so their weights are smoothed along them."""
        if not len(edge):
            return
        a, b = np.concatenate((edge, edge[:, ::-1])).T
        used, a = np.unique(a, return_inverse=True)
        n = np.bincount(a)[:, None]
        for _ in range(rounds):
            total = np.zeros((len(used), full.shape[1]), full.dtype)
            np.add.at(total, a, full[b])
            full[used] = .4 * full[used] + .6 * total / n


def trunk_only(table, names, kinds, arms, share=.45):
    """Armour laced round the trunk does not follow the arms."""
    laid = np.isin(kinds, ('plate', 'backing'))
    for n in np.unique(names[laid]):
        rows = np.flatnonzero(laid & (names == n))
        part = table[rows][:, arms].sum(axis=1)
        if 0. < part.mean() < share:
            keep = table[rows].copy()
            keep[:, arms] = 0.
            total = keep.sum(axis=1, keepdims=True)
            bare = total[:, 0] < .05
            keep[bare] = keep[~bare].mean(axis=0) if (~bare).any() else table[rows][bare]
            table[rows] = keep / np.maximum(keep.sum(axis=1, keepdims=True), 1e-9)
            yield rows


def kinds_of(part):
    """The kind of every point of a part, from the names Costume gives its pieces."""
    if 'kinds' in part.notes:
        return part.notes['kinds']
    if part.name != 'Garments' or 'Piece' not in part.obj.data.attributes:
        return np.full(len(part.v), 'skin' if part.name == 'Body' else 'gear', dtype='<U8')
    owner = np.empty(len(part.v), 'i')
    part.obj.data.attributes['Piece'].data.foreach_get('value', owner)
    return np.array(json.loads(part.obj['kinds']), dtype='<U8')[np.clip(owner, 0, None)]


def names_of(part):
    if 'names' in part.notes:
        return part.notes['names']
    if part.name != 'Garments' or 'pieces' not in part.obj:
        return np.full(len(part.v), part.name, dtype='<U40')
    owner = np.empty(len(part.v), 'i')
    part.obj.data.attributes['Piece'].data.foreach_get('value', owner)
    return np.array(json.loads(part.obj['pieces']), dtype='<U40')[np.clip(owner, 0, None)]
