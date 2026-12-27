"""Skins as numbers: every part of a person, moved through the working poses and measured.

rig.py uses these measures to repair weights and check.py to judge a delivery,
so both speak of the same faults. Metres, bind pose, no Blender poses needed.
"""
from dataclasses import dataclass, field

import numpy as np

import core
from pose_rig import Rig

SOLID = ('Body', 'Garments', 'Equipment')
EXTREME = ('stride_l', 'stride_r', 'crouch')
REPORTED = ('overhead',)
FLAT = np.cos(np.radians(150.))


@dataclass
class Part:
    name: str
    obj: object
    v: np.ndarray
    tri: np.ndarray
    ids: np.ndarray                 # (n, 4) joints of the rig, strongest first
    w: np.ndarray                   # (n, 4)
    notes: dict = field(default_factory=dict)

    def posed(self, m):
        """Skinned points for one 4 x 4 matrix per joint."""
        out = np.zeros_like(self.v)
        for k in range(self.ids.shape[1]):
            q = m[self.ids[:, k]]
            out += self.w[:, k, None] * (np.einsum('nij,nj->ni', q[:, :3, :3], self.v) + q[:, :3, 3])
        return out


def triangles(obj):
    obj.data.calc_loop_triangles()
    out = np.empty(3 * len(obj.data.loop_triangles), 'i')
    obj.data.loop_triangles.foreach_get('vertices', out)
    return out.reshape(-1, 3)


def inward(v, tri):
    """(island of each triangle, volume of each island, which islands are closed and look inward). Unreal draws those black or not at all."""
    from rig_weights import label
    island = label(len(v), edges(tri))[tri[:, 0]]
    e = np.sort(np.stack((tri.ravel(), np.roll(tri, -1, axis=1).ravel()), axis=1), axis=1)
    _, back, count = np.unique(e, axis=0, return_inverse=True, return_counts=True)
    open_ = np.bincount(np.repeat(island, 3), count[back.ravel()] != 2, island.max() + 1) > 0
    a, b, c = (v[tri] - v.mean(axis=0)).transpose(1, 0, 2)
    volume = np.bincount(island, np.einsum('ij,ij->i', a, np.cross(b, c)) / 6., island.max() + 1)
    return island, volume, ~open_ & (volume < -1e-12)


def table(obj, names):
    """Joint ids and weights as stored, up to eight, strongest first."""
    lookup = {n: k for k, n in enumerate(names)}
    cols = [lookup.get(g.name, -1) for g in obj.vertex_groups]
    ids, w = np.zeros((len(obj.data.vertices), 8), 'i'), np.zeros((len(obj.data.vertices), 8))
    for vertex in obj.data.vertices:
        row = sorted(((g.weight, cols[g.group]) for g in vertex.groups if g.weight > 0. and cols[g.group] >= 0),
                     reverse=True)[:8]
        for k, (weight, joint) in enumerate(row):
            ids[vertex.index, k], w[vertex.index, k] = joint, weight
    return ids, w


def gather(ctx, names, parts=None):
    """The person's skinned parts in a fixed order."""
    out = []
    for part in parts or ('Body', 'Garments', 'Equipment', 'Hair', 'Eyes', 'Mouth', 'Lashes'):
        obj = ctx.object(part)
        if obj is not None and len(obj.data.vertices):
            ids, w = table(obj, names)
            out.append(Part(part, obj, core.vertices(obj), triangles(obj), ids, w))
    return out


def dense(ids, w, count):
    out = np.zeros((len(ids), count))
    np.add.at(out, (np.arange(len(ids))[:, None], ids), w)
    return out


def sparse(full, count=4, grain=1024):
    """The strongest joints of each row in steps of 1/1024, faded so that none drops out abruptly."""
    full = np.maximum(full, 0.)
    order = np.argsort(-full, axis=1, kind='stable')
    top = np.take_along_axis(full, order[:, :count + 1], axis=1)
    if top.shape[1] <= count:
        top = np.pad(top, ((0, 0), (0, count + 1 - top.shape[1])))
    val = top[:, :count]
    faded = val * (1. - (top[:, count:count + 1] / np.maximum(val, 1e-9)) ** 2)
    val = np.where(faded.sum(axis=1, keepdims=True) > 1e-4, faded, val)
    val = val / np.maximum(val.sum(axis=1, keepdims=True), 1e-12)
    val = np.where(val < .004, 0., val)
    val /= val.sum(axis=1, keepdims=True)
    q = np.rint(val * grain).astype(int)
    q[:, 0] += grain - q.sum(axis=1)
    return order[:, :count].astype('i'), q / grain


def write(part, names):
    """Store a part's weights on its object."""
    obj = part.obj
    obj.vertex_groups.clear()
    q = np.rint(part.w * 1024).astype(int)
    codes = (part.ids * 1025 + q).ravel()
    order = np.argsort(codes, kind='stable')
    codes = codes[order]
    stops = np.r_[0, np.flatnonzero(np.diff(codes)) + 1, len(codes)]
    groups = {}
    for a, b in zip(stops, stops[1:]):
        joint, value = divmod(int(codes[a]), 1025)
        if value:
            if joint not in groups:
                groups[joint] = obj.vertex_groups.new(name=names[joint])
            groups[joint].add((order[a:b] // part.ids.shape[1]).tolist(), value / 1024., 'REPLACE')


# ------------------------------------------------------------------ poses

def closed_figure(ctx, rig):
    """Landmarks of the first pass from the closed pinned skin, whatever Costume has cut away."""
    from figure import Figure
    import pose
    return Figure(ctx.p, pose.closed_body(ctx, rig)[0] / ctx.p.height)


def exercises(ctx, rig, stance=None):
    """The first pass's working poses, and the delivered stance, as one matrix per joint."""
    out = {'rest': np.tile(np.eye(4), (len(rig.names), 1, 1))}
    if stance is not None:
        out['stance'] = stance
    work = rig.twin()
    for name, turns in core.first_pass('verify').exercises(closed_figure(ctx, rig)).items():
        work.reset()
        for joint, r in turns.items():
            work.set(joint, np.asarray(r, 'd'))
        out[name] = work.world().copy()
    return out


# ------------------------------------------------------------------ measures

def normals(v, tri):
    n = np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]])
    size = np.linalg.norm(n, axis=1)
    return n / np.maximum(size, 1e-20)[:, None], .5 * size


def vertex_normals(v, tri):
    n = np.repeat(np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]]), 3, axis=0)
    out = np.stack([np.bincount(tri.ravel(), n[:, k], len(v)) for k in range(3)], axis=1)
    return out / np.maximum(np.linalg.norm(out, axis=1), 1e-20)[:, None]


def edges(tri):
    return np.unique(np.sort(np.stack((tri.ravel(), np.roll(tri, -1, axis=1).ravel()), axis=1), axis=1), axis=0)


def pairs(tri):
    """Triangles that share an edge, with that edge."""
    e = np.sort(np.stack((tri.ravel(), np.roll(tri, -1, axis=1).ravel()), axis=1), axis=1)
    owner = np.repeat(np.arange(len(tri)), 3)
    order = np.lexsort((e[:, 1], e[:, 0]))
    e, owner = e[order], owner[order]
    same = np.flatnonzero((e[1:] == e[:-1]).all(axis=1))
    return owner[same], owner[same + 1], e[same]


class Strain:
    """How one part stretches, folds and tears between the bind pose and another."""

    def __init__(self, part):
        self.part, tri, v = part, part.tri, part.v
        self.b = np.roll(tri, -1, axis=1)
        self.length = np.linalg.norm(v[tri] - v[self.b], axis=2)
        self.normal, self.area = normals(v, tri)
        self.first, self.second, e = pairs(tri)
        self.width = .005 * np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1)
        self.creased = np.einsum('ij,ij->i', self.normal[self.first], self.normal[self.second]) < FLAT
        self.p, self.q = edges(tri).T
        self.rest = np.linalg.norm(v[self.p] - v[self.q], axis=1)
        same = part.ids[self.p][:, :, None] == part.ids[self.q][:, None]
        wp, wq = part.w[self.p], part.w[self.q]
        self.lost = [~(same & (wq[:, None] > 0.)).any(axis=2) & (wp > 0.),
                     ~(same.transpose(0, 2, 1) & (wp[:, None] > 0.)).any(axis=2) & (wq > 0.)]

    def torn(self, x):
        now = np.linalg.norm(x[self.part.tri] - x[self.b], axis=2)
        return ((now > 2. * self.length) & (now - self.length > .004)).any(axis=1)

    def measure(self, x, m):
        part = self.part
        torn = self.torn(x)
        n, _ = normals(x, part.tri)
        fold = (np.einsum('ij,ij->i', n[self.first], n[self.second]) < FLAT) & ~self.creased
        band = np.bincount(np.r_[self.first[fold], self.second[fold]], np.tile(self.width[fold], 2), len(part.tri))
        step = np.zeros(len(self.p))
        place = lambda i, joints: np.einsum('nkij,nj->nki', m[joints][:, :, :3, :3], part.v[i]) + m[joints][:, :, :3, 3]
        for i, j, gone in zip((self.p, self.q), (self.q, self.p), self.lost):
            some = np.flatnonzero(gone.any(axis=1))
            if len(some):
                k, other = i[some], j[some]
                mine, theirs = place(k, part.ids[k]), place(k, part.ids[other])
                # Twist joints and helpers often move just like their parent. Then the neighbour lacks only a name.
                twin = (abs(mine[:, :, None] - theirs[:, None]).max(axis=3) < 1e-4) & (part.w[other][:, None] > 0.)
                gone = gone[some] & ~twin.any(axis=2)
                loss = (((mine - x[k][:, None]) * part.w[k][:, :, None]) * gone[:, :, None]).sum(axis=1)
                step[some] = np.maximum(step[some], np.linalg.norm(loss, axis=1))
        abrupt = (step > 2. * self.rest) & (step > .004)
        return {'stretched': float(self.area[torn].sum()), 'folded': float(np.minimum(band, self.area).sum()),
                'abrupt_mm': 1000. * float(self.rest[abrupt].sum()), 'edges_over_2x': int(torn.sum())}


class Layers:
    """Which surface lies over which in the bind pose, to catch one passing through the other."""

    def __init__(self, parts, reach=.11, most=14000, seed=5, without=()):
        from mathutils.bvhtree import BVHTree
        from rig_weights import names_of
        # Laces run through the plates they hold, so both count as one board.
        piece = np.char.replace(np.concatenate([names_of(p) for p in parts]).astype('U40'), ' lacing', '')
        base = np.cumsum([0] + [len(p.v) for p in parts])
        self.parts, self.base = parts, base
        v = np.concatenate([p.v for p in parts])
        tri = np.concatenate([p.tri + base[k] for k, p in enumerate(parts)])
        owner = np.repeat(np.arange(len(parts)), [len(p.v) for p in parts])
        # Single straws cross each other and an arm without a fault. A ray goes through them to the cloth below.
        tri = tri[~np.isin(piece[tri[:, 0]], list(without))]
        tree = BVHTree.FromPolygons(v.tolist(), tri.tolist(), all_triangles=True)
        n = np.concatenate([vertex_normals(p.v, p.tri) for p in parts])
        face, _ = normals(v, tri)
        rng = np.random.default_rng(seed)
        used = np.unique(tri)
        pick = np.sort(rng.choice(used, min(most, len(used)), replace=False))
        rows = []
        for i in pick.tolist():
            start = v[i] + .0006 * n[i]
            hit, _, f, d = tree.ray_cast(start.tolist(), n[i].tolist(), reach)
            # Lying under a layer means the ray meets its back.
            # Plates of one board overlap and slide by design.
            if hit is None or d < .0008 or piece[i] == piece[tri[f, 0]]:
                continue
            rows.append((i, f, *hit))
        rows = np.array(rows) if rows else np.zeros((0, 5))
        self.under, f = rows[:, 0].astype(int), rows[:, 1].astype(int)
        self.over = tri[f]
        a, b, c = v[self.over].transpose(1, 0, 2)
        ab, ac, ap = b - a, c - a, rows[:, 2:] - a
        g = np.cross(ab, ac)
        k = np.maximum(np.einsum('ij,ij->i', g, g), 1e-26)
        s, t = np.einsum('ij,ij->i', np.cross(ap, ac), g) / k, np.einsum('ij,ij->i', np.cross(ab, ap), g) / k
        self.bary = np.stack((1. - s - t, s, t), axis=1)
        self.sign = np.sign(np.einsum('ij,ij->i', n[self.under], face[f]))
        self.count, self.owner = len(pick), owner

    def measure(self, xs, deep=.0025):
        """Share of sampled points that a layer over them has fallen behind, and where."""
        if not len(self.under):
            return {'through_percent': 0., 'deepest_mm': 0.}, np.zeros(0, bool)
        x = np.concatenate(xs)
        a, b, c = x[self.over].transpose(1, 0, 2)
        n = np.cross(b - a, c - a)
        n /= np.maximum(np.linalg.norm(n, axis=1), 1e-20)[:, None]
        q = np.einsum('ij,ijk->ik', self.bary, x[self.over])
        d = np.einsum('ij,ij->i', q - x[self.under], n) * self.sign
        bad = d < -deep
        return {'through_percent': round(100. * float(bad.sum()) / self.count, 3),
                'deepest_mm': round(1000. * float(max(0., -d.min())), 1)}, bad


def opposite_leg(rig, part):
    """Strongest pull of the other leg on the lower shin, boot or wrap."""
    near, along, load = [], [], []
    for tail in ('_l', '_r'):
        ankle, knee = rig.at('foot' + tail), rig.at('calf' + tail)
        axis = knee - ankle
        t = (part.v - ankle) @ axis / (axis @ axis)
        near.append(np.linalg.norm(part.v - ankle - t[:, None] * axis, axis=1))
        along.append(t)
        mine = np.array([n.startswith(('thigh', 'calf', 'foot', 'ball')) and n.endswith(tail) for n in rig.names])
        load.append(np.where(mine[part.ids], part.w, 0.).sum(axis=1))
    near = np.array(near)
    own = near.argmin(axis=0)
    t = np.where(own == 0, *along)
    shaft = (near.min(axis=0) < .06) & (near.min(axis=0) < .6 * near.max(axis=0)) & (t > 0.) & (t < .35)
    other = np.where(own == 0, load[1], load[0])
    return float(other[shaft].max()) if shaft.any() else 0.


def motion(rig, parts, poses, layers=True, without=()):
    """All measures for all poses. What stretches is a share of body and clothes together, as in the first pass, where
    both were one surface. A second number counts the equipment too. The other shares are of the whole dressed surface.
    Pieces named in "without" are left out of "through a layer" only.
    """
    solid = [p for p in parts if p.name in SOLID]
    strains = [Strain(p) for p in solid]
    whole = sum(float(s.area.sum()) for s in strains)
    worn = [p.name != 'Equipment' for p in solid]
    dressed = sum(float(s.area.sum()) for s, k in zip(strains, worn) if k)
    over = Layers(solid, without=without) if layers else None
    out = {}
    for name, m in poses.items():
        xs = [p.posed(m) for p in solid]
        rows = [s.measure(x, m) for s, x in zip(strains, xs)]
        row = {'stretched_percent': round(100. * sum(r['stretched'] for r, k in zip(rows, worn) if k) / dressed, 3),
               'stretched_with_equipment_percent': round(100. * sum(r['stretched'] for r in rows) / whole, 3),
               'folded_percent': round(100. * sum(r['folded'] for r in rows) / whole, 3),
               'abrupt_seam_mm': round(sum(r['abrupt_mm'] for r in rows), 1),
               'stretched_by_part': {p.name: round(100. * r['stretched'] / (dressed if k else whole), 3)
                                     for p, r, k in zip(solid, rows, worn)},
               'abrupt_by_part': {p.name: round(r['abrupt_mm'], 1) for p, r in zip(solid, rows)}}
        if over:
            row.update(over.measure(xs)[0])
        out[name] = row
    return out
