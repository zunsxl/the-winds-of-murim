"""Cut, drape, sew and bind real cloth on a resident. Metres, bind pose, forward -Y.

A garment is built from grids: P[r, c] with the warp down the rows and the weft
along the columns, and the flat pattern lengths U and V in metres. Work in this
order: measure the Wearer, lay out a grid, drape() it, finish it with sheet(),
weigh it, then hand the Pieces to assemble(). Needs Blender for bpy, mathutils
and the cloth solver. Everything is seeded, and drapes are cached by content.
"""
from dataclasses import dataclass, field
import hashlib
import json
import os

import bpy
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import numpy as np

import core
import strip

CACHE = core.WORK / 'costume' / 'cache'
TILES = ('Hemp', 'Linen', 'Silk', 'Quilt', 'Leather', 'Lacquer', 'Iron', 'Bronze', 'Timber', 'Rope',
         'Ceramic', 'Fray', 'Straw', 'Brocade', 'Damask')


# ---------------------------------------------------------------- small helpers

def step(a, b, x):
    t = np.clip((np.asarray(x, 'd') - a) / (b - a), 0., 1.)
    return t * t * (3. - 2. * t)


def lerp(a, b, t):
    return a + (b - a) * t


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def dot(a, b):
    return np.einsum('...i,...i->...', a, b)


def linear(colour):
    """sRGB hex to linear RGB."""
    c = np.array([int(colour[k:k + 2], 16) for k in (0, 2, 4)]) / 255.
    return np.where(c > .04045, ((c + .055) / 1.055) ** 2.4, c / 12.92)


def noise(p, size, seed=0):
    """Smooth value noise in -1..1 with features of the given size."""
    q = np.asarray(p, 'd') / size + 1000.
    i = np.floor(q).astype('int64')
    t = q - i
    t = t * t * (3. - 2. * t)
    out = 0.
    for corner in np.ndindex(*(2,) * q.shape[-1]):
        c = np.array(corner)
        k = i + c
        h = np.full(k.shape[:-1], seed * 7919 + 13, 'uint64')
        for axis in range(q.shape[-1]):
            h = (h ^ k[..., axis].astype('uint64')) * np.uint64(0x9E3779B97F4A7C15)
            h ^= h >> np.uint64(29)
        value = (h >> np.uint64(12)).astype('d') / 2. ** 52
        out = out + value * np.prod(np.where(c, t, 1. - t), axis=-1)
    return 2. * out - 1.


def fbm(p, size, seed=0, octaves=3):
    return sum(noise(p, size / 2 ** k, seed + k) / 2 ** k for k in range(octaves)) / 1.75


def curve(points, n, closed=False):
    """Even samples along a Catmull-Rom curve through the points."""
    p = np.asarray(points, 'd')
    if closed:
        p = np.concatenate((p[-1:], p, p[:2]))
    else:
        p = np.concatenate((2 * p[:1] - p[1:2], p, 2 * p[-1:] - p[-2:-1]))
    t = np.linspace(0., 1., 13)[:-1, None]
    a, b, c, d = p[:-3, None], p[1:-2, None], p[2:-1, None], p[3:, None]
    dense = .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3)
    dense = np.concatenate((dense.reshape(-1, p.shape[1]), p[-2:-1]))
    s = np.r_[0., np.cumsum(np.linalg.norm(np.diff(dense, axis=0), axis=1))]
    at = np.linspace(0., s[-1], n + 1)[:-1] if closed else np.linspace(0., s[-1], n)
    return np.stack([np.interp(at, s, dense[:, k]) for k in range(p.shape[1])], axis=1)


def lengths(p):
    """Running length along the first axis."""
    d = np.linalg.norm(np.diff(p, axis=0), axis=-1)
    return np.concatenate((np.zeros((1,) + d.shape[1:]), np.cumsum(d, axis=0)))


def resample(a, rows, cols):
    """Catmull-Rom samples of a grid at fractional row and column numbers."""
    def along(a, at):
        n = len(a)
        i = np.clip(np.floor(at).astype(int), 0, n - 2)
        t = (at - i).reshape((-1,) + (1,) * (a.ndim - 1))
        q = lambda k: a[np.clip(i + k, 0, n - 1)]
        p0, p1, p2, p3 = q(-1), q(0), q(1), q(2)
        p0 = np.where((i == 0).reshape(t.shape), 2 * p1 - p2, p0)
        p3 = np.where((i == n - 2).reshape(t.shape), 2 * p2 - p1, p3)
        return .5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2
                     + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3)
    a = np.asarray(a, 'd')
    out = along(a, np.asarray(rows, 'd'))
    return np.swapaxes(along(np.swapaxes(out, 0, 1), np.asarray(cols, 'd')), 0, 1)


def normals(p):
    """Grid normals, warp cross weft."""
    du, dv = np.gradient(p, axis=1), np.gradient(p, axis=0)
    return unit(np.cross(du, dv))


# ------------------------------------------------------------------ the wearer

def weights_of(obj, names):
    """Dense skin weights of a mesh, one column per name."""
    col = {n: k for k, n in enumerate(names)}
    cols = [col[g.name] for g in obj.vertex_groups]
    out = np.zeros((len(obj.data.vertices), len(names)), 'f')
    for v in obj.data.vertices:
        for g in v.groups:
            out[v.index, cols[g.group]] = g.weight
    return out / np.maximum(out.sum(axis=1, keepdims=True), 1e-9)


def face_triangles(obj):
    """Which triangles of the body belong to the face material."""
    mesh = obj.data
    mesh.calc_loop_triangles()
    slot = np.empty(len(mesh.loop_triangles), 'i')
    mesh.loop_triangles.foreach_get('material_index', slot)
    return np.isin(slot, [k for k, m in enumerate(mesh.materials) if m and '_Face' in m.name])


class Wearer:
    """The body, its skin, its joints and its working poses, in metres."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.f = core.figure(ctx)
        self.h = ctx.p.height
        self.v = core.vertices(ctx.body)
        self.tri = strip.triangles(ctx.body.data)
        bones = ctx.arm.data.bones
        self.names = [b.name for b in bones]
        self.col = {n: k for k, n in enumerate(self.names)}
        self.parent = [self.col[b.parent.name] if b.parent else -1 for b in bones]
        self.heads = np.array([b.head_local for b in bones])
        self.w = self.table(ctx.body)
        self.n = self.vertex_normals(self.v, self.tri)
        self.frames = {'bind': np.tile(np.eye(4), (len(bones), 1, 1))}
        self.frames['idle'] = np.array([np.array(ctx.arm.pose.bones[n].matrix @ bones[n].matrix_local.inverted())
                                        for n in self.names])
        self.frames['stance'] = self.given(ctx.settings('costume').get('stance', {}))
        limb = ('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky')
        self.reach = np.array([1. if n.startswith(limb) else .1 if n.startswith('clavicle') else 0. for n in self.names])
        self.arm = self.w @ self.reach
        self.leg = self.share('thigh', 'calf', 'foot', 'ball')
        self.gone = np.zeros(len(self.tri), bool)     # faces the costume removes
        self.face = face_triangles(ctx.body)          # triangles of the face material
        self.head = self.w[:, self.below('head')].sum(axis=1) > .01       # points no garment may move: face and head
        self.head[self.tri[self.face]] = True
        self.neck = self.share('neck')                # how much of a point belongs to the neck, which is bare skin in front
        self.layers = []                              # (points, triangles, weights, tight) of finished garments
        self.trees = {}

    def table(self, obj):
        return weights_of(obj, self.names)

    def below(self, name):
        """Columns of a joint and of all that hang from it."""
        out = []
        for k in range(len(self.names)):
            j = k
            while j >= 0 and self.names[j] != name:
                j = self.parent[j]
            if j >= 0:
                out.append(k)
        return out

    def from_head(self, reach):
        """Metres from the nearest point of the head, for all points up to `reach`. Everything further away gets `reach`."""
        tree = KDTree(int(self.head.sum()))
        for k, p in enumerate(self.v[self.head].tolist()):
            tree.insert(p, k)
        tree.balance()
        out = np.full(len(self.v), float(reach))
        near = np.flatnonzero(self.v[:, 2] > self.v[self.head, 2].min() - reach)
        out[near] = [min(tree.find(p)[2], reach) for p in self.v[near].tolist()]
        return out

    def share(self, *starts, tail=''):
        pick = [k for k, n in enumerate(self.names) if n.startswith(starts) and n.endswith(tail)]
        return self.w[:, pick].sum(axis=1)

    @staticmethod
    def vertex_normals(v, tri):
        a, b, c = v[tri].transpose(1, 0, 2)
        n = np.repeat(np.cross(b - a, c - a), 3, axis=0)
        return unit(np.stack([np.bincount(tri.ravel(), n[:, k], len(v)) for k in range(3)], axis=1))

    def joint(self, name):
        return self.heads[self.col[name]].copy()

    # ---- poses

    def chain(self, turns):
        """Rest-space rotations per joint to one matrix per joint."""
        out = np.empty((len(self.names), 4, 4))
        for k, name in enumerate(self.names):
            m = np.eye(4)
            if name in turns:
                m[:3, :3] = turns[name]
                m[:3, 3] = self.heads[k] - turns[name] @ self.heads[k]
            out[k] = out[self.parent[k]] @ m if self.parent[k] >= 0 else m
        return out

    def given(self, rows):
        """The final stance from costume.json: rest to stance as three rows per joint. A joint that is not listed moves with its parent."""
        out = np.tile(np.eye(4), (len(self.names), 1, 1))
        for k, name in enumerate(self.names):
            if name in rows:
                out[k, :3] = rows[name]
            elif self.parent[k] >= 0:
                out[k] = out[self.parent[k]]
        return out

    def frame(self, pose):
        if pose not in self.frames:
            self.frames.update({k: self.chain(t) for k, t in core.first_pass('verify').exercises(self.f).items()})
        return self.frames[pose]

    def move(self, points, weights, pose):
        m = np.einsum('nk,kij->nij', weights, self.frame(pose)[:, :3])
        return np.einsum('nij,nj->ni', m[:, :, :3], points) + m[:, :, 3]

    def unpose(self, points, weights, pose):
        """Bind-pose positions whose skinned copy lands on the given points."""
        m = np.einsum('nk,kij->nij', weights, self.frame(pose))
        return np.einsum('nij,nj->ni', np.linalg.inv(m)[:, :3], np.c_[points, np.ones(len(points))])

    # ---- surfaces

    def tree(self, faces=None, pose='bind'):
        """BVH over some body faces. `faces` is a mask, or None for all that remain."""
        faces = ~self.gone if faces is None else faces
        key = pose, faces.tobytes()
        if key not in self.trees:
            v = self.v if pose == 'bind' else self.move(self.v, self.w, pose)
            pick = np.flatnonzero(faces)
            self.trees[key] = Skin(v, self.tri[pick], self.w)
        return self.trees[key]

    def faces(self, vertex_mask):
        return vertex_mask[self.tri].all(axis=1)

    def sound(self):
        """Faces that belong to the form a garment is cut on: not those taken off that now span from an arm to the trunk."""
        p = self.v[self.tri]
        far = np.linalg.norm(p - np.roll(p, 1, axis=1), axis=2).max(axis=1)
        return ~(self.gone & (far > .06) & (np.ptp(self.arm[self.tri], axis=1) > .25))

    def outer(self, zone='all'):
        """All that is dressed so far as one surface. zone: all below the head, trunk, l or r for one side's arm, or neck: all with the bare neck."""
        key = 'outer', zone, len(self.layers), int(self.gone.sum())
        if key not in self.trees:
            base = np.cumsum([0, len(self.v)] + [len(q[0]) for q in self.layers])
            v = np.concatenate([self.v] + [q[0] for q in self.layers])
            tri = np.concatenate([self.tri[~self.gone]] + [q[1] + base[k + 1] for k, q in enumerate(self.layers)])
            w = np.concatenate([self.w] + [q[2] for q in self.layers])
            arm = w @ self.reach
            top = ('head',) if zone == 'neck' else ('head', 'neck_02')
            head = w[:, [k for k, n in enumerate(self.names) if n.startswith(top)]].sum(axis=1)
            tri = tri[(head[tri] < .5).all(axis=1)]
            if zone == 'trunk':
                tri = tri[(arm[tri] < .34).all(axis=1)]
            elif zone in ('l', 'r'):
                side = v[:, 0] > 0. if zone == 'l' else v[:, 0] < 0.
                tri = tri[((arm[tri] > .02) & side[tri]).all(axis=1)]
            self.trees[key] = Skin(v, tri, w)
        return self.trees[key]

    def press(self, mask, depth, passes=40, fade=True):
        """Flatten sculpted relief under a new layer and sink it a little. fade=False: right up to the head, see press()."""
        e = edges_of(self.tri)
        count = np.maximum(np.bincount(e.ravel(), minlength=len(self.v)), 1)[:, None]
        # The head and the neck never move. Towards them the pressing fades out.
        v = self.v.copy()
        near = step(0., .035, self.from_head(.035)) * step(.60, .45, self.neck) if fade else ~self.head
        k = (np.clip(mask, 0., 1.) * near)[:, None]
        for _ in range(passes):
            total = np.stack([np.bincount(e[:, 0], v[e[:, 1], a], len(v)) + np.bincount(e[:, 1], v[e[:, 0], a], len(v))
                              for a in range(3)], axis=1)
            v += .6 * k * (total / count - v)
        self.reshape(v - self.vertex_normals(v, self.tri) * depth * k)

    def reshape(self, v):
        """Give the body new bind-pose points, in all its shape keys too: after the face stage those are what is drawn."""
        mesh, move = self.ctx.body.data, (v - self.v).astype('f')
        self.v, self.n = v, self.vertex_normals(v, self.tri)
        self.trees.clear()
        mesh.vertices.foreach_set('co', self.v.astype('f').ravel())
        for block in mesh.shape_keys.key_blocks if mesh.shape_keys else ():
            q = np.empty(3 * len(v), 'f')
            block.data.foreach_get('co', q)
            block.data.foreach_set('co', q + move.ravel())
        mesh.update()

    def conceal(self, rings=4, reach=.05):
        """Mark body faces that lie deep under a close-fitting layer.

        A layer keeps some rings of faces along its edges, or, when `tight` is a
        length, all that lies nearer to its edge than that.
        """
        e = edges_of(self.tri)
        for v, tri, _, tight in self.layers:
            if not tight:
                continue
            if isinstance(tight, float):
                co, _, _, d = Skin(v, tri).nearest(self.v)
                side = np.concatenate((tri[:, :2], tri[:, 1:], tri[:, [2, 0]]))
                _, first, count = np.unique(np.sort(side, axis=1) @ np.array([1, 1 << 32]), return_index=True, return_counts=True)
                rim = v[np.unique(side[first[count == 1]])]
                deep = (d < -.0005) & (d > -.09)
                far = np.array([np.linalg.norm(rim - p, axis=1).min() for p in co[deep]])
                under = np.zeros(len(self.v), bool)
                under[deep] = far > tight
                self.gone |= under[self.tri].all(axis=1)
                continue
            hit, _ = Skin(v, tri).ray(self.v - .004 * self.n, self.n, reach)
            under = np.isfinite(hit[:, 0])
            for _ in range(rings if tight is True else tight):
                bare = np.zeros(len(self.v), bool)
                bare[e[~under[e].all(axis=1)]] = True
                under &= ~bare
            self.gone |= under[self.tri].all(axis=1)
        self.sweep()
        self.gone &= ~self.face                        # a hood or a scarf may cover the face, not cut it

    def sweep(self, crumb=120, whole=2000):
        """Drop the loose crumbs that hiding leaves of a large part, such as a patch of old sleeve in an armpit."""
        if not self.gone.any():
            return
        size = lambda label, tri: np.bincount(label[tri[:, 0]], minlength=label.max() + 1)
        first = strip.islands(len(self.v), self.tri)
        rest = self.tri[~self.gone]
        now = strip.islands(len(self.v), rest)
        small = size(now, rest)[now[self.tri[:, 0]]] < crumb
        large = size(first, self.tri)[first[self.tri[:, 0]]] > whole
        swept = ~self.gone & small & large
        if swept.any():
            print(f'SWEPT {swept.sum()} loose body triangles', flush=True)
        self.gone |= swept


class Skin:
    """Nearest-point and ray queries on a triangle mesh with skin weights."""

    def __init__(self, v, tri, w=None):
        self.v, self.tri, self.w = np.asarray(v, 'd'), np.asarray(tri), w
        self.bvh = BVHTree.FromPolygons(self.v.tolist(), self.tri.tolist(), all_triangles=True)

    def nearest(self, points):
        """Closest point, its normal, its face and the signed distance (positive outside)."""
        co, n, face = np.empty((len(points), 3)), np.empty((len(points), 3)), np.empty(len(points), 'i')
        for k, p in enumerate(np.asarray(points, 'd').tolist()):
            a, b, face[k], _ = self.bvh.find_nearest(p)
            co[k], n[k] = a, b
        d = points - co
        size = np.linalg.norm(d, axis=1)
        return co, n, face, np.where(dot(d, n) < 0., -size, size)

    def ray(self, origins, directions, reach=2.):
        out = np.full((len(origins), 3), np.nan)
        n = np.full((len(origins), 3), np.nan)
        for k, (o, d) in enumerate(zip(np.asarray(origins, 'd').tolist(), np.asarray(directions, 'd').tolist())):
            hit, m, _, _ = self.bvh.ray_cast(o, d, reach)
            if hit is not None:
                out[k], n[k] = hit, m
        return out, n

    def weigh(self, points):
        """Interpolated skin weights at the closest point."""
        co, _, face, _ = self.nearest(points)
        ids = self.tri[face]
        a, b, c = self.v[ids].transpose(1, 0, 2)
        ab, ac, aq = b - a, c - a, co - a
        n = np.cross(ab, ac)
        area = np.maximum(dot(n, n), 1e-26)
        u, v = dot(np.cross(aq, ac), n) / area, dot(np.cross(ab, aq), n) / area
        k = np.clip(np.stack((1. - u - v, u, v), axis=1), 0., 1.)
        out = np.einsum('nk,nkj->nj', k, self.w[ids])
        return out / np.maximum(out.sum(axis=1, keepdims=True), 1e-9)


def clear(points, skin, gap, reach=.08, passes=2):
    """Push points out until they stand `gap` off the surface."""
    p = np.array(points, 'd')
    for _ in range(passes):
        co, n, _, d = skin.nearest(p)
        low = (d < gap) & (d > -reach)
        p[low] += n[low] * (gap - d[low])[:, None]
    return p


def lie(p, skin, lift, passes=4, reach=.02):
    """Raise a grid until its points and the middles of its cells all stand `lift` off a faceted surface.

    lift is one height or one per row.
    """
    p = np.array(p, 'd')
    rows, cols = p.shape[:2]
    lift = np.broadcast_to(lift, rows)
    for _ in range(passes):
        for i, j in ((0, 0), (1, 1), (1, 0), (0, 1)):
            q = p if not i + j else (p[:rows - i, :cols - j] + p[i:, j:] + p[:rows - i, j:] + p[i:, :cols - j]) / 4.
            _, n, _, d = skin.nearest(q.reshape(-1, 3))
            short = np.where(d > -reach, np.maximum(np.repeat(lift[:rows - i], cols - j) - d, 0.), 0.)
            push = (n * short[:, None]).reshape(q.shape)
            for a in {0, i}:
                for b in {0, j}:
                    p[a:rows - i + a, b:cols - j + b] += push * (1. if not i + j else .6)
    return p


def edges_of(tri):
    e = np.sort(np.concatenate((tri[:, :2], tri[:, 1:], tri[:, ::2])), axis=1)
    return np.unique(e, axis=0)


def relax(v, tri, passes, hold=None, keep=.0):
    """Taubin smoothing. Takes off relief and leaves the volume."""
    e = edges_of(tri)
    count = np.maximum(np.bincount(e.ravel(), minlength=len(v)), 1)[:, None]
    out = np.array(v, 'd')
    free = np.ones(len(v)) if hold is None else 1. - np.asarray(hold, 'd')
    for k in range(2 * passes):
        total = np.stack([np.bincount(e[:, 0], out[e[:, 1], a], len(v))
                          + np.bincount(e[:, 1], out[e[:, 0], a], len(v)) for a in range(3)], axis=1)
        out += (.5 if k % 2 == 0 else -.5 + keep) * free[:, None] * (total / count - out)
    return out


def closing(v, tri, gap, ease=0., voxel=.007):
    """The surface `ease` outside a body once every hollow narrower than twice `gap` is bridged, as thick cloth does.

    Holes and handles of the sculpt disappear, and the points are evenly spaced.
    """
    import openvdb
    move = openvdb.createLinearTransform(voxelSize=voxel)

    def offset(p, t, q, far):
        grid = openvdb.FloatGrid.createLevelSetFromPolygons(
            np.asarray(p, 'f'), triangles=np.asarray(t, 'uint32').reshape(-1, 3), quads=np.asarray(q, 'uint32').reshape(-1, 4),
            transform=move, halfWidth=abs(far) / voxel + 3.)
        return grid.convertToPolygons(isovalue=far)

    p, t, q = offset(v, tri, [], gap)
    p, t, q = offset(p, t, q, ease - gap)
    f = np.concatenate((np.asarray(t, 'int64').reshape(-1, 3), np.asarray(q, 'int64')[:, [0, 1, 2]], np.asarray(q, 'int64')[:, [0, 2, 3]]))
    p = np.asarray(p, 'd')
    # Keep the outside only, facing outwards.
    part = strip.islands(len(p), f)
    top = part[int(np.argmax(np.bincount(part)[part]))]
    f = f[part[f[:, 0]] == top]
    ids, f = np.unique(f, return_inverse=True)
    p, f = p[ids], f.reshape(-1, 3)
    a, b, c = p[f].transpose(1, 0, 2)
    return p, f if dot(a, np.cross(b, c)).sum() > 0. else f[:, ::-1]


def unfold(v, tri, label, cut, down):
    """Lay sewn panels out flat with little stretch. Returns metres per corner, V along `down`.

    Panels are parted where the label changes and at the edges in `cut`, a list of
    sorted point pairs. down is the warp direction at every triangle.
    """
    code = lambda e: np.sort(e, axis=1) @ np.array([1, 1 << 32])
    side = np.concatenate((tri[:, :2], tri[:, 1:], tri[:, ::2]))
    own = np.tile(np.arange(len(tri)), 3)
    order = np.argsort(code(side), kind='stable')
    c, own = code(side)[order], own[order]
    pair = np.flatnonzero(c[1:] == c[:-1])
    seam = c[pair[label[own[pair]] != label[own[pair + 1]]]]
    seam = np.r_[seam, code(np.asarray(cut, int).reshape(-1, 2))]
    joined = pair[~np.isin(c[pair], seam)]
    mesh = bpy.data.meshes.new('Pattern')
    mesh.from_pydata(v.tolist(), [], tri.tolist())
    ends = np.empty(2 * len(mesh.edges), 'i')
    mesh.edges.foreach_get('vertices', ends)
    mesh.edges.foreach_set('use_seam', np.isin(code(ends.reshape(-1, 2).astype('int64')), seam))
    mesh.uv_layers.new(name='UVMap')
    obj = bpy.data.objects.new('Pattern', mesh)
    bpy.context.scene.collection.objects.link(obj)
    for other in bpy.context.selected_objects:
        other.select_set(False)
    keep = bpy.context.view_layer.objects.active
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.unwrap(method='MINIMUM_STRETCH', iterations=40, no_flip=True, margin=.001)
    bpy.ops.object.mode_set(mode='OBJECT')
    uv = np.empty(6 * len(tri), 'f')
    obj.data.uv_layers['UVMap'].uv.foreach_get('vector', uv)
    bpy.data.objects.remove(obj)
    bpy.data.meshes.remove(mesh)
    bpy.context.view_layer.objects.active = keep
    uv = uv.reshape(-1, 3, 2).astype('d')
    # Turn every panel to the grain and give it its real size.
    panel = strip.islands(len(tri), np.stack((own[joined], own[joined + 1], own[joined + 1]), axis=1))
    a, b, d = v[tri].transpose(1, 0, 2)
    n = np.cross(b - a, d - a)
    area = np.linalg.norm(n, axis=1) / 2.
    e, f = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    flat = (e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]) / 2.
    way = unit(down - unit(n) * dot(down, unit(n))[:, None])
    g1, g2 = dot(np.cross(way, d - a), unit(n)) / (2. * area), dot(np.cross(b - a, way), unit(n)) / (2. * area)
    run = g1[:, None] * e + g2[:, None] * f
    for k in np.unique(panel):
        q = panel == k
        size = np.sqrt(area[q].sum() / max(abs(flat[q].sum()), 1e-12))
        lead = (unit(run[q]) * area[q, None]).sum(axis=0)
        t = np.arctan2(lead[0], lead[1])                     # brings the warp to +V
        turn = np.array([[np.cos(t), np.sin(t)], [-np.sin(t), np.cos(t)]])
        x = (uv[q] - uv[q].mean(axis=(0, 1))) @ turn * size
        uv[q] = x
        worst = area[q] / np.maximum(abs(flat[q]) * size * size, 1e-12)
        print(f'UNFOLD panel {k}: {q.sum()} triangles, {area[q].sum() * 1e4:.0f} cm2, stretch {np.percentile(worst, 5):.2f} to {np.percentile(worst, 95):.2f}')
    return uv


class Chart:
    """Polar map of a trunk or a limb: radius over angle and height along an axis.

    Angle 0 looks along `front`, and grows towards `side` = axis x front. Missing
    rays, such as an armhole, are bridged from their neighbours.
    """

    def __init__(self, skin, a, b, front, rows=48, columns=96, reach=.6, smooth=2, outside=True, centre=None):
        a, b = np.asarray(a, 'd'), np.asarray(b, 'd')
        self.a, self.b = a, b
        self.length = np.linalg.norm(b - a)
        self.axis = (b - a) / self.length
        front = np.asarray(front, 'd')
        self.front = unit(front - self.axis * dot(front, self.axis))
        self.side = np.cross(self.axis, self.front)
        self.t = np.linspace(0., 1., rows)
        self.angle = np.linspace(-np.pi, np.pi, columns, endpoint=False)
        self.centre = a + self.t[:, None] * (b - a) if centre is None else np.asarray(centre, 'd')
        d = np.cos(self.angle)[:, None] * self.front + np.sin(self.angle)[:, None] * self.side
        o = np.repeat(self.centre, columns, axis=0)
        way = np.tile(d, (rows, 1))
        if outside:
            hit, n = skin.ray(o + way * reach, -way, reach)
            r = reach - np.linalg.norm(hit - o - way * reach, axis=1)
        else:
            hit, n = skin.ray(o, way, reach)
            r = np.linalg.norm(hit - o, axis=1)
        r[~(dot(n, way) > .05)] = np.nan
        r = r.reshape(rows, columns)
        for row in r:
            good = np.isfinite(row)
            if good.sum() > columns // 6:
                row[~good] = np.interp(self.angle[~good], self.angle[good], row[good], period=2 * np.pi)
        bad = ~np.isfinite(r).all(axis=1)
        if bad.all():
            raise ValueError('No surface around this axis')
        for c in range(columns):
            r[bad, c] = np.interp(self.t[bad], self.t[~bad], r[~bad, c])
        self.raw = r
        self.r = self.blur(r, smooth)

    @staticmethod
    def blur(r, passes):
        r = r.copy()
        for _ in range(passes):
            r = .5 * r + .25 * (np.roll(r, 1, 1) + np.roll(r, -1, 1))
            pad = np.concatenate((r[:1], r, r[-1:]))
            r = .5 * r + .25 * (pad[:-2] + pad[2:])
        return r

    def swell(self, passes=6):
        """Smooth envelope that never dips under the raw surface."""
        r = self.r
        for _ in range(passes):
            r = np.maximum(self.blur(r, 3), self.raw)
        self.r = self.blur(r, 2)
        return self

    def skirt(self, ease=.004):
        """Turn the map into a dress form: convex all round, and never narrower further down."""
        a = self.angle
        c = np.cos(a[:, None] - a[None])
        c = np.where(c > .05, c, np.nan)
        out = np.empty_like(self.r)
        for k, row in enumerate(self.r):
            reach = np.nanmax(row[None] * c, axis=1)                 # support line in every direction
            out[k] = np.nanmin(reach[None] / c, axis=1)
        order = np.argsort(-self.t)                                  # from the top down
        out[order] = np.maximum.accumulate(out[order], axis=0)
        self.r = self.blur(out, 3) + ease
        return self

    def mesh(self):
        """Closed points and triangles of the map, for a cloth collider."""
        rows, cols = self.r.shape
        p = self.point(self.angle[None], self.t[:, None]).reshape(-1, 3)
        f = grid_faces(rows, cols, closed=True)
        tri = np.concatenate((f[:, :3], f[:, [0, 2, 3]]))
        k = np.arange(cols)
        caps = [np.stack((base + (k + 1) % cols, base + k, np.full(cols, rows * cols + n)), axis=1)[:, ::s]
                for n, (base, s) in enumerate(((0, 1), ((rows - 1) * cols, -1)))]
        p = np.concatenate((p, self.centre[:1], self.centre[-1:]))
        tri = np.concatenate((tri, *caps))
        q = p[tri[0]]
        if dot(np.cross(q[1] - q[0], q[2] - q[0]), q[0] - self.centre[0]) < 0.:
            tri = tri[:, ::-1]
        return p, tri

    def radius(self, angle, t):
        rows, cols = self.r.shape
        x = (np.asarray(angle, 'd') + np.pi) / (2 * np.pi) * cols
        y = np.clip(np.asarray(t, 'd'), 0., 1.) * (rows - 1)
        i, j = np.floor(x).astype(int), np.clip(np.floor(y).astype(int), 0, rows - 2)
        u, v = x - i, y - j
        a, b = i % cols, (i + 1) % cols
        return (1 - v) * ((1 - u) * self.r[j, a] + u * self.r[j, b]) \
            + v * ((1 - u) * self.r[j + 1, a] + u * self.r[j + 1, b])

    def direction(self, angle):
        angle = np.asarray(angle, 'd')[..., None]
        return np.cos(angle) * self.front + np.sin(angle) * self.side

    def middle(self, t):
        t = np.asarray(t, 'd')
        return np.stack([np.interp(t, self.t, self.centre[:, k]) for k in range(3)], axis=-1)

    def point(self, angle, t, off=0.):
        angle, t = np.broadcast_arrays(np.asarray(angle, 'd'), np.asarray(t, 'd'))
        return self.middle(t) + self.direction(angle) * (self.radius(angle, t) + off)[..., None]

    def off(self, points, gap):
        """Move points that stand closer than gap to the map straight out from the axis."""
        q = np.asarray(points, 'd') - self.a
        t = q @ self.axis / self.length
        c = self.middle(np.clip(t, 0., 1.))
        d = points - c
        d -= self.axis * dot(d, self.axis)[..., None]
        r = np.linalg.norm(d, axis=-1)
        need = self.radius(np.arctan2(d @ self.side, d @ self.front), t) + gap
        return points + d / np.maximum(r, 1e-9)[..., None] * np.maximum(need - r, 0.)[..., None]

    def near(self, points, loose):
        """Draw in points that stand further off the map than about `loose`."""
        q = np.asarray(points, 'd') - self.a
        t = q @ self.axis / self.length
        d = points - self.middle(np.clip(t, 0., 1.))
        d -= self.axis * dot(d, self.axis)[..., None]
        r = np.linalg.norm(d, axis=-1)
        past = r - self.radius(np.arctan2(d @ self.side, d @ self.front), t)
        want = np.where(past > 0., loose * np.tanh(past / loose), past)
        return points + d / np.maximum(r, 1e-9)[..., None] * (want - past)[..., None]

    def at(self, z):
        """Axis fraction of a height, for upright charts."""
        return (np.asarray(z, 'd') - self.a[2]) / (self.b[2] - self.a[2])


class Bed:
    """A fitted grid that other work is laid on. Metres: u across from the middle, v down from the top."""

    def __init__(self, p, w=None, away=None):
        rows, cols = p.shape[:2]
        self.p, self.w = p, w
        self.v = lengths(p).mean(axis=1)
        u = lengths(np.swapaxes(p, 0, 1)).T
        self.u = u - (u[:, :1] + u[:, -1:]) / 2.
        self.n = normals(p)
        if away is not None and np.mean(dot(self.n, p - np.asarray(away))) < 0.:
            self.n = -self.n

    def cell(self, u, v):
        rows, cols = self.p.shape[:2]
        r = np.interp(v, self.v, np.arange(rows))
        i = np.clip(r.astype(int), 0, rows - 2)
        f = r - i
        line = lerp(self.u[i], self.u[i + 1], f[:, None])
        c = np.array([np.interp(a, row, np.arange(cols)) for a, row in zip(u, line)])
        j = np.clip(c.astype(int), 0, cols - 2)
        return i, j, f[:, None], (c - j)[:, None]

    def take(self, grid, u, v):
        i, j, f, g = self.cell(np.atleast_1d(np.asarray(u, 'd')), np.atleast_1d(np.asarray(v, 'd')))
        return (1 - f) * ((1 - g) * grid[i, j] + g * grid[i, j + 1]) \
            + f * ((1 - g) * grid[i + 1, j] + g * grid[i + 1, j + 1])

    def at(self, u, v, off=0.):
        n = unit(self.take(self.n, u, v))
        return self.take(self.p, u, v) + n * np.reshape(off, (-1, 1)), n

    def span(self, v):
        """Left and right limits of the bed at a depth."""
        return np.interp(v, self.v, self.u[:, 0]), np.interp(v, self.v, self.u[:, -1])


def soften(w, passes):
    """Smooth a (rows, cols, joints) table along the cloth."""
    w = np.asarray(w, 'd').copy()
    for _ in range(passes):
        q = np.concatenate((w[:1], w, w[-1:]))
        w = .5 * w + .25 * (q[:-2] + q[2:])
        q = np.concatenate((w[:, :1], w, w[:, -1:]), axis=1)
        w = .5 * w + .25 * (q[:, :-2] + q[:, 2:])
    return w


def taut(points, skin, gap=.004, spacing=.012, passes=160, hold=True):
    """Pull a line tight over a surface between its way points."""
    q = np.asarray(points, 'd')
    s = lengths(q)
    n = max(int(round(s[-1] / spacing)), 4) + 1
    at = np.linspace(0., s[-1], n)
    p = np.stack([np.interp(at, s, q[:, k]) for k in range(3)], axis=1)
    held = np.zeros(n, bool)
    held[[0, -1]] = True
    if hold:
        held[[int(np.argmin(abs(at - k))) for k in s]] = True
    p = clear(p, skin, gap, .12, 3)
    for k in range(passes):
        mean = np.r_[p[:1], (p[:-2] + p[2:]) / 2., p[-1:]]
        p = np.where(held[:, None], p, lerp(p, mean, .6))
        if k % 6 == 5:
            p = clear(p, skin, gap, .12, 1)
    for _ in range(4):
        p[1:-1] = .5 * p[1:-1] + .25 * (p[:-2] + p[2:])
    return clear(p, skin, gap, .12, 2)


# ---------------------------------------------------------------------- pieces

@dataclass
class Piece:
    name: str
    tile: str
    v: np.ndarray
    faces: np.ndarray                       # (m, 4), -1 in the last column for a triangle
    uv: np.ndarray                          # (m, 4, 2) metres, weft then warp
    dye: np.ndarray                         # (n, 4) linear RGB and wear
    w: np.ndarray | None = None             # (n, joints)
    kind: str = 'cloth'                     # what a lower level does with it
    smooth: bool = True
    near: np.ndarray | None = None          # points to take the weights from
    notes: dict = field(default_factory=dict)


SAME, FLIP = [0, 1, 2, 3], [0, 3, 2, 1]


def grid_faces(rows, cols, start=0, closed=False, flip=False):
    a = np.arange(rows - 1)[:, None] * cols
    c = np.arange(cols if closed else cols - 1)[None]
    d = (c + 1) % cols
    f = np.stack((a + c, a + d, a + cols + d, a + cols + c), axis=-1).reshape(-1, 4) + start
    return f[:, [0, 3, 2, 1]] if flip else f     # same diagonal either way


def paint(p, colour, seed=0, fade=None, fade_at=0., dirt=None, dirt_at=0., mottle=.10, wear=0.):
    """Dye that took unevenly, bleached by `fade_at` and soiled by `dirt_at` (0 to 1)."""
    base = linear(colour)
    p = np.asarray(p, 'd').reshape(-1, 3)
    tone = 1. + mottle * (1.1 * fbm(p, .16, seed) + .55 * noise(p, .035, seed + 5))
    out = base[None] * tone[:, None]
    if fade is not None:
        k = np.clip(np.broadcast_to(fade_at, len(p)) * (.75 + .5 * noise(p, .05, seed + 9)), 0., 1.)[:, None]
        out = lerp(out, linear(fade)[None], k)
    if dirt is not None:
        k = np.clip(np.broadcast_to(dirt_at, len(p)) * (.7 + .6 * noise(p, .04, seed + 11)), 0., 1.)[:, None]
        out = lerp(out, linear(dirt)[None], k)
    return np.c_[np.clip(out, 0., 1.), np.clip(np.broadcast_to(wear, len(p)), 0., 1.)]


def sheet(name, tile, p, u, v, dye, thick=.0022, hem=.0, hem_width=.013, lining=None, wear=.5, out=None,
          bump=None, kind='cloth', lined=True):
    """Give a grid a face, a lining, rounded edges and a turned hem.

    `out` is a rough outward direction or a point inside the wearer. `dye` and
    `lining` are (rows, cols, 4). `hem` is the extra thickness of the turning.
    """
    rows, cols = p.shape[:2]
    n = normals(p)
    if out is not None:
        out = np.asarray(out, 'd')
        away = p - out if out.shape != p.shape and not np.isclose(np.linalg.norm(out), 1.) else out
        if np.mean(dot(n, np.broadcast_to(away, p.shape))) < 0.:
            n = -n
    flip = np.mean(dot(n, normals(p))) > 0.
    edge = np.minimum(np.minimum(u - u.min(axis=1, keepdims=True), u.max(axis=1, keepdims=True) - u),
                      np.minimum(v - v.min(axis=0, keepdims=True), v.max(axis=0, keepdims=True) - v))
    rise = thick * .5 + hem * step(hem_width + .003, hem_width - .001, edge)
    if bump is not None:
        rise = rise + bump
    face, back = p + n * rise[..., None], p - n * (thick * .5 + .6 * (rise - thick * .5).clip(0.))[..., None]
    ring = np.r_[np.arange(cols), np.arange(1, rows) * cols + cols - 1,
                 (rows - 1) * cols + np.arange(cols - 2, -1, -1), np.arange(rows - 2, 0, -1) * cols]
    flat, nf = p.reshape(-1, 3), n.reshape(-1, 3)
    along = np.roll(flat[ring], -1, axis=0) - np.roll(flat[ring], 1, axis=0)
    outward = unit(np.cross(along, nf[ring]))
    mid = flat.mean(axis=0)
    if np.mean(dot(outward, flat[ring] - mid)) < 0.:
        outward = -outward
    lip = flat[ring] + outward * (thick * .45 + .5 * hem)
    size = rows * cols
    points = np.concatenate((face.reshape(-1, 3), back.reshape(-1, 3), lip))
    front = grid_faces(rows, cols, 0, flip=not flip)
    rear = grid_faces(rows, cols, size, flip=flip)
    k = np.arange(len(ring))
    j = (k + 1) % len(ring)
    a = np.stack((ring[k], ring[j], 2 * size + j, 2 * size + k), axis=1)
    b = np.stack((2 * size + k, 2 * size + j, size + ring[j], size + ring[k]), axis=1)
    side = np.concatenate((a, b))
    # Match the winding of the rim to the outward direction.
    q = points[side]
    turn = dot(np.cross(q[:, 1] - q[:, 0], q[:, 3] - q[:, 0]), outward[np.tile(k, 2)])
    side[turn < 0.] = side[turn < 0.][:, ::-1]
    faces = np.concatenate((front, rear, side) if lined else (front, side))
    uv = np.stack((u, v), axis=-1).reshape(-1, 2)
    uv = np.concatenate((uv, uv, uv[ring] + .0012))
    dye = np.asarray(dye, 'd').reshape(rows, cols, 4).copy()
    scuffed = step(.010, .001, edge) * wear
    dye[..., 3] = np.maximum(dye[..., 3], scuffed)
    under = dye.copy() if lining is None else np.asarray(lining, 'd').reshape(rows, cols, 4).copy()
    under[..., 3] *= .5
    rim = dye.reshape(-1, 4)[ring].copy()
    rim[:, 3] = np.maximum(rim[:, 3], wear)
    colours = np.concatenate((dye.reshape(-1, 4), under.reshape(-1, 4), rim))
    piece = Piece(name, tile, points, faces, uv[faces], colours, kind=kind)
    piece.near = np.concatenate((flat, flat, flat[ring]))
    piece.notes['grid'] = rows, cols, ring
    if lined:
        piece.notes['inside'] = size, 2 * size
    return piece


def spread(piece, w):
    """Give a sheet() piece the weights of its grid."""
    rows, cols, ring = piece.notes['grid']
    w = np.asarray(w).reshape(rows * cols, -1)
    piece.w = np.concatenate((w, w, w[ring]))
    return piece


def hems(u, v, inset=(.004, .014)):
    """Fractional rows and columns that put edge loops where a turned hem needs them."""
    def lines(s):
        n = len(s)
        own = np.arange(n, dtype='d')
        extra = []
        for d in inset:
            if s[-1] > 6 * d:
                extra += [np.interp(d, s, own), np.interp(s[-1] - d, s, own)]
        keep = [k for k in own if k in (0, n - 1) or all(abs(k - e) > .3 for e in extra)]
        return np.unique(np.r_[keep, extra])
    return lines(v.mean(axis=1) - v.mean(axis=1)[0]), lines(u.mean(axis=0) - u.mean(axis=0)[0])


def tube(name, tile, path, radius, colour, sides=8, closed=False, caps=True, up=None, profile=None,
         twist=0., seed=0, wear=.2, kind='rope', mottle=.10, face=None):
    """A cord, a rolled edge or a rod along a path. `profile` maps angle to a radius factor.

    `face` gives a normal per path point, for flat sections that lie on a surface.
    """
    p = np.asarray(path, 'd')
    n = len(p)
    r = np.broadcast_to(np.asarray(radius, 'd'), n)
    t = np.roll(p, -1, 0) - np.roll(p, 1, 0) if closed else np.gradient(p, axis=0)
    t = unit(t)
    first = np.array([0., 0., 1.]) if up is None else np.asarray(up, 'd')
    if abs(dot(first, t[0])) > .95:
        first = np.array([0., 1., 0.])
    a = np.empty_like(p)
    a[0] = unit(first - t[0] * dot(first, t[0]))
    for k in range(1, n):
        c = a[k - 1] - t[k] * dot(a[k - 1], t[k])
        a[k] = c / max(np.linalg.norm(c), 1e-9)
    if face is not None:
        a = unit(np.asarray(face) - t * dot(np.asarray(face), t)[:, None])
    s = lengths(p)
    spin = np.broadcast_to(twist, n) * s
    if closed and face is None:
        last = a[-1] - t[0] * dot(a[-1], t[0])
        gap = np.arctan2(dot(np.cross(last, a[0]), t[0]), dot(last, a[0]))
        spin = spin + gap * np.arange(n) / n
    b = np.cross(t, a)
    phi = np.linspace(0., 2 * np.pi, sides, endpoint=False)
    shape = np.ones(sides) if profile is None else np.array([profile(x) for x in phi])
    ang = phi[None] + spin[:, None]
    v = p[:, None] + (r[:, None] * shape)[..., None] * (np.cos(ang)[..., None] * a[:, None]
                                                        + np.sin(ang)[..., None] * b[:, None])
    faces = grid_faces(n, sides, closed=True)
    around = 2 * np.pi * r.mean()
    j, c = np.divmod(np.arange(len(faces)), sides)
    U = np.stack((c, c + 1, c + 1, c), axis=1) / sides * around
    V = np.stack((s[j], s[j], s[j + 1], s[j + 1]), axis=1)
    v = v.reshape(-1, 3)
    if closed:
        c = np.arange(sides)
        last = np.stack(((n - 1) * sides + c, (n - 1) * sides + (c + 1) % sides, (c + 1) % sides, c), axis=1)
        faces = np.concatenate((faces, last))
        U = np.concatenate((U, np.stack((c, c + 1, c + 1, c), axis=1) / sides * around))
        end = s[-1] + np.linalg.norm(p[0] - p[-1])
        V = np.concatenate((V, np.tile([s[-1], s[-1], end, end], (sides, 1))))
    elif caps:
        v = np.concatenate((v, p[:1] - t[:1] * r[0] * .35, p[-1:] + t[-1:] * r[-1] * .35))
        c = np.arange(sides)
        none = np.full(sides, -1)
        faces = np.concatenate((faces, np.stack(((c + 1) % sides, c, np.full(sides, n * sides), none), axis=1),
                                np.stack(((n - 1) * sides + c, (n - 1) * sides + (c + 1) % sides,
                                          np.full(sides, n * sides + 1), none), axis=1)))
        U = np.concatenate((U, np.tile([0., around / sides, 0., 0.], (2 * sides, 1))))
        V = np.concatenate((V, np.tile([0., 0., r.mean(), 0.], (2 * sides, 1))))
    # The first ring runs clockwise about the path, so turn every face outwards.
    faces = np.where(faces[:, 3:] < 0, np.c_[faces[:, [0, 1, 2]], faces[:, 3]], faces)
    piece = Piece(name, tile, v, faces, np.stack((U, V), axis=-1),
                  paint(v, colour, seed, mottle=mottle, wear=wear), kind=kind)
    piece.near = np.concatenate((np.repeat(p, sides, axis=0), p[:1], p[-1:])) if caps and not closed \
        else np.repeat(p, sides, axis=0)
    return piece


def solid(name, tile, part, colour, seed=0, wear=.2, kind='metal', smooth=None, mottle=.06):
    """A Piece from a Part of the first pass's small mesh builder."""
    v = np.array(part.verts, 'd')
    rows = [f for f in part.faces if len(f) <= 4]
    for f in part.faces:
        if len(f) > 4:
            rows += [(f[0], f[k], f[k + 1]) for k in range(1, len(f) - 1)]
    faces = np.array([tuple(f) + (-1,) * (4 - len(f)) for f in rows])
    uv = np.empty((len(faces), 4, 2))
    for k, f in enumerate(faces):
        ids = f if f[3] >= 0 else f[[0, 1, 2, 2]]
        n = np.cross(v[f[1]] - v[f[0]], v[f[2]] - v[f[0]])
        a = int(np.argmax(abs(n)))
        uv[k] = v[ids][:, [(a + 1) % 3, (a + 2) % 3]]
    return Piece(name, tile, v, faces, uv, paint(v, colour, seed, mottle=mottle, wear=wear), kind=kind,
                 smooth=part.smooth if smooth is None else smooth, near=v.copy())


def rigid(piece, w):
    """One set of influences for a hard object."""
    piece.w = np.repeat(np.asarray(w, 'f').reshape(1, -1), len(piece.v), axis=0)
    return piece


# --------------------------------------------------------------------- draping

def drape(p, pins, colliders, name='cloth', frames=70, mass=.32, tension=22., shear=9., bend=.6, damping=5.,
          gap=.004, friction=12., quality=9, self_gap=0., start=None, settle=0):
    """Let a grid fall under gravity onto closed colliders with Blender's cloth solver.

    p is (rows, cols, 3) in the position the maker holds it. Its lengths are the
    lengths of the cloth. pins is (rows, cols) from 0 free to 1 held. Colliders
    are (points, triangles). The result is cached by the content of the inputs.
    """
    p = np.asarray(p, 'd')
    rows, cols = p.shape[:2]
    h = hashlib.sha1(repr((frames, mass, tension, shear, bend, damping, gap, friction, quality, self_gap, 3)).encode())
    for a in (p, pins, *[x for c in colliders for x in c]):
        h.update(np.round(np.asarray(a, 'd'), 6).tobytes())
    path = CACHE / f'{name}_{h.hexdigest()[:16]}.npy'
    if path.is_file():
        return np.load(path)
    scene = bpy.context.scene
    made = []

    def add(label, v, f):
        mesh = bpy.data.meshes.new(label)
        mesh.from_pydata(np.asarray(v).reshape(-1, 3).tolist(), [], np.asarray(f).tolist())
        obj = bpy.data.objects.new(label, mesh)
        scene.collection.objects.link(obj)
        made.append(obj)
        return obj

    low, high = p.reshape(-1, 3).min(axis=0) - .12, p.reshape(-1, 3).max(axis=0) + .12
    low[2] -= .1
    for v, f in colliders:
        v, f = np.asarray(v), np.asarray(f)
        near = ((v[f] > low).all(axis=2) & (v[f] < high).all(axis=2)).any(axis=1)
        if not near.any():
            continue
        ids, f = np.unique(f[near], return_inverse=True)
        body = add('Drape collider', v[ids], f.reshape(-1, 3))
        body.modifiers.new('Collision', 'COLLISION')
        c = body.collision
        c.thickness_outer, c.thickness_inner = gap, .02
        c.cloth_friction, c.damping = friction, .6
    cloth = add('Drape', p, grid_faces(rows, cols))
    group = cloth.vertex_groups.new(name='Pin')
    flat = np.asarray(pins, 'd').ravel()
    for k in np.flatnonzero(flat > 0.):
        group.add([int(k)], float(flat[k]), 'REPLACE')
    mod = cloth.modifiers.new('Cloth', 'CLOTH')
    s, c = mod.settings, mod.collision_settings
    s.quality, s.mass, s.time_scale = quality, mass, 1.
    s.tension_stiffness = s.compression_stiffness = tension
    s.shear_stiffness, s.bending_stiffness = shear, bend
    s.tension_damping = s.compression_damping = s.shear_damping = damping
    s.air_damping = 1.6
    s.vertex_group_mass, s.pin_stiffness = 'Pin', 2.
    c.use_collision, c.collision_quality, c.distance_min = True, 4, gap * .5
    c.use_self_collision = self_gap > 0.
    if self_gap:
        c.self_distance_min = self_gap
    mod.point_cache.frame_start, mod.point_cache.frame_end = 1, frames
    keep = scene.frame_start, scene.frame_end, scene.frame_current
    scene.frame_start, scene.frame_end = 1, frames
    for n in range(1, frames + 1):
        scene.frame_set(n)
    done = cloth.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    out = np.empty(3 * rows * cols, 'f')
    done.vertices.foreach_get('co', out)
    for obj in made:
        mesh = obj.data
        bpy.data.objects.remove(obj)
        bpy.data.meshes.remove(mesh)
    scene.frame_start, scene.frame_end = keep[:2]
    scene.frame_set(keep[2])
    out = out.reshape(rows, cols, 3).astype('d')
    if not np.isfinite(out).all() or np.abs(out - p).max() > 1.2:
        raise ValueError(f'The drape of {name} blew up')
    CACHE.mkdir(parents=True, exist_ok=True)
    # Written beside its place and then moved, so that a crash never leaves half a drape behind.
    part = path.with_suffix(f'.{os.getpid()}.part.npy')
    np.save(part, out)
    os.replace(part, path)
    return out


def wear_layer(wearer, p, w, tight=False, closed=False):
    """Remember a finished grid so later pieces lie on top of it. tight: the body under it may go."""
    rows, cols = p.shape[:2]
    q = grid_faces(rows, cols, closed=closed)
    tri = np.concatenate((q[:, :3], q[:, [0, 2, 3]]))
    a, b, c = p.reshape(-1, 3)[tri].transpose(1, 0, 2)
    n = np.cross(b - a, c - a)
    middle = np.array([0., 0., 0.]) + p.reshape(-1, 3).mean(axis=0) * [0., 0., 1.]
    if closed:
        middle = p.reshape(-1, 3).mean(axis=0)
    if dot(n, a - middle).sum() < 0.:
        tri = tri[:, ::-1]
    wearer.layers.append((p.reshape(-1, 3), tri, np.asarray(w).reshape(rows * cols, -1), tight))


# -------------------------------------------------------------------- assembly

def limit(w, count=4):
    """The strongest joints of every row, faded so that none drops out abruptly."""
    w = np.maximum(np.asarray(w, 'd'), 0.)
    order = np.argsort(-w, axis=1, kind='stable')
    top = np.take_along_axis(w, order[:, :count + 1], axis=1)
    cut = top[:, count:count + 1]
    ids, val = order[:, :count], top[:, :count]
    faded = val * (1. - (cut / np.maximum(val, 1e-9)) ** 2)
    val = np.where(faded.sum(axis=1, keepdims=True) > 1e-4, faded, val)
    val = np.where(val < .004 * val.sum(axis=1, keepdims=True), 0., val)
    val = val / val.sum(axis=1, keepdims=True)
    q = np.rint(val * 1024.).astype(int)
    q[:, 0] += 1024 - q.sum(axis=1)
    return ids, q


def stand_in(tile):
    """A dyed tile under the shared slot name, until Surface dresses it."""
    name = f'M_SJ2_{tile}'
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    card = tile in ('Fray', 'Straw')
    table = core.MAPS / 'tiles.json'
    info = json.loads(table.read_text(encoding='utf-8')).get(tile, {}) if table.is_file() else {}
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat['stand_in'] = True
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    shader = nodes['Principled BSDF']
    shader.inputs['Roughness'].default_value = {'Silk': .5, 'Leather': .56, 'Lacquer': .34, 'Iron': .46}.get(tile, .88)
    shader.inputs['Metallic'].default_value = float(tile in ('Iron', 'Bronze'))
    dye = nodes.new('ShaderNodeVertexColor')
    dye.layer_name = 'Dye'
    if not info:
        link(dye.outputs['Color'], shader.inputs['Base Color'])
        return mat
    uv = nodes.new('ShaderNodeUVMap')
    uv.uv_map = 'UVMap' if card else 'Detail'
    scale = nodes.new('ShaderNodeVectorMath')
    scale.operation = 'SCALE'
    scale.inputs['Scale'].default_value = 1. if card else .1 / info['width_m']
    link(uv.outputs['UV'], scale.inputs[0])

    def image(tag, colour):
        node = nodes.new('ShaderNodeTexImage')
        node.image = bpy.data.images.load(str(core.MAPS / f'T_SJ2_{tile}_{tag}.png'), check_existing=True)
        node.image.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'
        link(scale.outputs[0], node.inputs['Vector'])
        return node

    base = image('DA' if card else 'D', True)
    mix = nodes.new('ShaderNodeVectorMath')
    mix.operation = 'MULTIPLY'
    link(base.outputs['Color'], mix.inputs[0])
    link(dye.outputs['Color'], mix.inputs[1])
    level = nodes.new('ShaderNodeVectorMath')
    level.operation = 'SCALE'
    link(mix.outputs[0], level.inputs[0])
    # Worn edges show paler thread or bare metal.
    worn = nodes.new('ShaderNodeMath')
    worn.operation = 'MULTIPLY_ADD'
    worn.inputs[1].default_value = 1.2 if tile in ('Iron', 'Bronze') else .45
    worn.inputs[2].default_value = 1. / max(np.mean(info.get('mean_linear', [.6])), .2)
    link(dye.outputs['Alpha'], worn.inputs[0])
    link(worn.outputs[0], level.inputs['Scale'])
    link(level.outputs[0], shader.inputs['Base Color'])
    if card:
        link(base.outputs['Alpha'], shader.inputs['Alpha'])
        return mat
    orm = nodes.new('ShaderNodeSeparateColor')
    link(image('ORM', False).outputs['Color'], orm.inputs[0])
    link(orm.outputs[1], shader.inputs['Roughness'])
    link(orm.outputs[2], shader.inputs['Metallic'])
    bump = nodes.new('ShaderNodeNormalMap')
    bump.uv_map = 'Detail'
    link(image('N', False).outputs['Color'], bump.inputs['Color'])
    link(bump.outputs[0], shader.inputs['Normal'])
    return mat


def pieces_of(mesh):
    """The piece number of every face, and of every point."""
    point = np.empty(len(mesh.vertices), 'i')
    mesh.attributes['Piece'].data.foreach_get('value', point)
    first, corner = np.empty(len(mesh.polygons), 'i'), np.empty(len(mesh.loops), 'i')
    mesh.polygons.foreach_get('loop_start', first)
    mesh.loops.foreach_get('vertex_index', corner)
    return point[corner[first]], point


def face_normals(mesh):
    out = np.empty(3 * len(mesh.polygons), 'f')
    mesh.polygons.foreach_get('normal', out)
    return out.reshape(-1, 3).astype('d')


def even_normals(mesh, points):
    """Smooth normals of these points that follow the large faces around them.

    By default a rim of a few millimetres counts as much as the cloth beside it. It bends the shading of a whole row of
    cells at every hem and opening, and an engine then draws ragged shadows there.
    """
    count, area = np.empty(len(mesh.polygons), 'i'), np.empty(len(mesh.polygons), 'f')
    mesh.polygons.foreach_get('loop_total', count)
    mesh.polygons.foreach_get('area', area)
    corner = np.empty(len(mesh.loops), 'i')
    mesh.loops.foreach_get('vertex_index', corner)
    face = np.repeat(np.arange(len(count)), count)
    n = np.zeros((len(mesh.vertices), 3))
    np.add.at(n, corner, face_normals(mesh)[face] * area[face, None])
    long = np.linalg.norm(n, axis=1)
    n[(long < 1e-12) | ~points] = 0.                       # a zero keeps the normal as it is
    mesh.normals_split_custom_set_from_vertices((n / np.maximum(long, 1e-12)[:, None]).tolist())


def parts_of(mesh, same=None):
    """The connected part of every face, and for each part whether it is open: some edge has only one face.

    same: a number per point. Points with the same number count as one.
    """
    count = len(mesh.polygons)
    start, size, corner = np.empty(count, 'i'), np.empty(count, 'i'), np.empty(len(mesh.loops), 'i')
    mesh.polygons.foreach_get('loop_start', start)
    mesh.polygons.foreach_get('loop_total', size)
    mesh.loops.foreach_get('vertex_index', corner)
    corner = corner if same is None else same[corner]
    top = corner.max() + 1
    label = strip.islands(top, np.stack([corner[start + np.minimum(k, size - 1)] for k in range(4)], axis=1))
    label = np.unique(label[corner[start]], return_inverse=True)[1].ravel()
    after = np.arange(len(corner)) + 1
    after[start + size - 1] = start
    a, b = corner, corner[after]
    _, line, used = np.unique(np.minimum(a, b).astype('i8') * top + np.maximum(a, b), return_inverse=True, return_counts=True)
    return label, np.bincount(np.repeat(label, size)[used[line.ravel()] == 1], minlength=label.max() + 1) > 0


def facing(mesh, wearer):
    """Whether each face belongs to a part that looks away from the body: above 0 yes, below 0 no, 0 not to be told.

    Points of a piece that lie on each other count as one, as where a roll of cloth meets itself. A closed part is judged by
    its volume. The open parts of a piece, such as plates or fringes, are judged together by the body surface nearest to them,
    because a single one that hangs low may be nearest to the other leg. A tassel or a double trouser leg shows the body as
    many faces as it turns away. Then its own round shape decides, and if that says nothing either, the way it was built.
    Returns the score of each face, the part it belongs to, whether that part is open, and its area.
    """
    count = len(mesh.polygons)
    piece, point = pieces_of(mesh)
    v, c, area = np.empty(3 * len(mesh.vertices), 'f'), np.empty(3 * count, 'f'), np.empty(count, 'f')
    mesh.vertices.foreach_get('co', v)
    mesh.polygons.foreach_get('center', c)
    mesh.polygons.foreach_get('area', area)
    n, c = face_normals(mesh), c.reshape(-1, 3).astype('d')
    label, rim = parts_of(mesh, np.unique(np.c_[np.round(v.reshape(-1, 3).astype('d') * 1e5), point], axis=0, return_inverse=True)[1].ravel())
    parts = len(rim)
    middle = np.stack([np.bincount(label, c[:, k] * area, parts) for k in range(3)], axis=1) \
        / np.maximum(np.bincount(label, area, parts), 1e-12)[:, None]
    score = np.bincount(label, dot(n, c - middle[label]) * area, parts)[label]
    look = np.flatnonzero(rim[label])
    if len(look):
        _, out, _, _ = wearer.tree(np.ones(len(wearer.tri), bool)).nearest(c[look])
        share = lambda own, value, most: np.bincount(own, value, own.max() + 1) / np.maximum(np.bincount(own, most, own.max() + 1), 1e-15)
        body = share(piece[look], dot(n[look], out) * area[look], area[look])[piece[look]]
        away = c[look] - middle[label[look]]
        shape = share(label[look], dot(n[look], away) * area[look], np.linalg.norm(away, axis=1) * area[look])[label[look]]
        score[look] = np.where(abs(body) > .3, body, np.where(abs(shape) > .2, shape, 0.))
    return score, label, rim[label], area


def back_seen(mesh, wearer, middle, side=9):
    """For each piece alone: the share of rays from outside the person that meet the back of a face first.

    It is measured without facing(), to catch its mistakes. An open piece shows its back through the body, so only rays count
    that come from the side to which the nearest skin looks, and also from the far side of the trunk's axis: under a skirt the
    nearest skin may be the inside of a leg. Correct pieces stay below 40 %, wrong ones reach 99 %.
    """
    v = np.empty(3 * len(mesh.vertices), 'f')
    mesh.vertices.foreach_get('co', v)
    v, owner = v.reshape(-1, 3).astype('d'), pieces_of(mesh)[0]
    polygons = [p.vertices[:] for p in mesh.polygons]
    ways = np.array([(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if x or y], 'd')
    skin = wearer.tree(np.ones(len(wearer.tri), bool))
    out = np.zeros(owner.max() + 1)
    for k in np.unique(owner):
        own = [polygons[f] for f in np.flatnonzero(owner == k)]
        ids, flat = np.unique(np.concatenate(own), return_inverse=True)
        stops = np.cumsum([0] + [len(q) for q in own])
        tree = BVHTree.FromPolygons(v[ids].tolist(), [flat[a:b].tolist() for a, b in zip(stops, stops[1:])])
        rows = []
        for way in unit(ways):
            a = unit(np.cross((0., 0., 1.), way))
            b = np.cross(way, a)
            x, y, z = v[ids] @ a, v[ids] @ b, (v[ids] @ way).max() + .01
            for s in np.linspace(x.min(), x.max(), side + 2)[1:-1]:
                for t in np.linspace(y.min(), y.max(), side + 2)[1:-1]:
                    hit, normal, _, _ = tree.ray_cast((a * s + b * t + way * z).tolist(), (-way).tolist())
                    if hit is not None:
                        rows.append((*hit, *way, np.dot(normal, way)))
        if rows:
            rows = np.array(rows)
            outside = (dot(skin.nearest(rows[:, :3])[1], rows[:, 3:6]) > .2) & (dot(rows[:, :2] - middle(rows[:, 2])[:, :2], rows[:, 3:5]) > 0.)
            out[k] = (rows[outside, 6] < 0.).mean() if outside.any() else 0.
    return out


def turn_out(mesh, wearer):
    """Make the faces of every part agree with each other and face away from the body. Returns which faces turned."""
    import bmesh
    before = face_normals(mesh)
    bm = bmesh.new()
    bm.from_mesh(mesh)

    def flip(wrong):
        if wrong.any():
            bm.faces.ensure_lookup_table()
            bmesh.ops.reverse_faces(bm, faces=[bm.faces[k] for k in np.flatnonzero(wrong).tolist()])
        bm.to_mesh(mesh)
        mesh.update()

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    flip(np.zeros(len(before), bool))
    # An open part has no inside that could tell its direction, so it goes back to how it was built.
    label, rim = parts_of(mesh)
    kept = np.bincount(label, dot(before, face_normals(mesh)) * facing(mesh, wearer)[3])[label]
    flip(rim[label] & (kept < 0.))
    flip(facing(mesh, wearer)[0] < 0.)
    bm.free()
    return dot(before, face_normals(mesh)) < 0.


def assemble(ctx, wearer, pieces, part='Garments'):
    """Join finished pieces into one skinned mesh with UVMap, Detail, Dye and Piece."""
    import armour
    old = ctx.object(part)
    if old:
        bpy.data.objects.remove(old)
    tiles = [t for t in TILES if any(p.tile == t for p in pieces)]
    base = np.cumsum([0] + [len(p.v) for p in pieces])
    v = np.concatenate([p.v for p in pieces])
    faces = np.concatenate([np.where(p.faces < 0, -1, p.faces + base[k]) for k, p in enumerate(pieces)])
    uv = np.concatenate([p.uv for p in pieces])
    slot = np.concatenate([np.full(len(p.faces), tiles.index(p.tile)) for p in pieces])
    smooth = np.concatenate([np.full(len(p.faces), p.smooth) for p in pieces])
    owner = np.concatenate([np.full(len(p.v), k) for k, p in enumerate(pieces)])
    # Drop faces that a pinch reduced to a line.
    q = v[np.where(faces < 0, faces[:, 2:3], faces)]
    area = np.linalg.norm(np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1]), axis=1)
    area = np.where(faces[:, 3] < 0, np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1), area)
    good = area > 2e-10
    faces, uv, slot, smooth = faces[good], uv[good], slot[good], smooth[good]
    used = np.zeros(len(v), bool)
    used[faces[faces >= 0]] = True
    remap = np.cumsum(used) - 1
    keep = faces >= 0
    name = ctx.name(part)
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(int(used.sum()))
    mesh.vertices.foreach_set('co', v[used].astype('f').ravel())
    corner = remap[faces[keep]]
    mesh.loops.add(len(corner))
    mesh.loops.foreach_set('vertex_index', corner.astype('i'))
    size = keep.sum(axis=1)
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set('loop_start', np.r_[0, np.cumsum(size)[:-1]].astype('i'))
    mesh.polygons.foreach_set('material_index', slot.astype('i'))
    mesh.polygons.foreach_set('use_smooth', smooth)
    mesh.update(calc_edges=True)
    # Cloth and metal count tens of centimetres. Cards are laid out on their tile.
    scale = np.where(np.isin(slot, [k for k, t in enumerate(tiles) if t in ('Fray', 'Straw')]), 1., 10.)
    scale = np.repeat(scale[:, None], 4, axis=1)
    for label in ('UVMap', 'Detail'):
        layer = mesh.uv_layers.new(name=label)
        layer.uv.foreach_set('vector', (uv[keep] * scale[keep][:, None]).astype('f').ravel())
    mesh.uv_layers.active = mesh.uv_layers['UVMap']
    dye = mesh.color_attributes.new('Dye', 'FLOAT_COLOR', 'POINT')
    dye.data.foreach_set('color', np.concatenate([p.dye for p in pieces])[used].astype('f').ravel())
    mesh.color_attributes.active_color = dye
    mesh.attributes.new('Piece', 'INT', 'POINT').data.foreach_set('value', owner[used].astype('i'))
    # The place of a point in its armour plate, -2 on the inside of cloth, or -1. The detail levels need it.
    role = np.concatenate([np.arange(len(p.v)) % armour.PLATE if p.kind == 'plate' else np.full(len(p.v), -1) for p in pieces])
    for k, p in enumerate(pieces):
        a, b = p.notes.get('inside', (0, 0))
        role[base[k] + a:base[k] + b] = -2
    mesh.attributes.new('Role', 'INT', 'POINT').data.foreach_set('value', role[used].astype('i'))
    for tile in tiles:
        mesh.materials.append(stand_in(tile))
    if mesh.validate(clean_customdata=False):
        raise ValueError(f'{name} needed a topology correction')
    obj = bpy.data.objects.new(name, mesh)
    obj['pieces'] = json.dumps([p.name for p in pieces])
    obj['kinds'] = json.dumps([p.kind for p in pieces])
    ctx.link(obj)
    write_weights(obj, wearer.names, np.concatenate([p.w for p in pieces])[used])
    return obj


def write_weights(obj, names, w):
    ids, q = limit(w)
    obj.vertex_groups.clear()
    groups = {}
    codes = (ids * 1025 + q).ravel()
    order = np.argsort(codes, kind='stable')
    codes = codes[order]
    stops = np.r_[0, np.flatnonzero(np.diff(codes)) + 1, len(codes)]
    for a, b in zip(stops, stops[1:]):
        key, value = divmod(int(codes[a]), 1025)
        if value:
            if key not in groups:
                groups[key] = obj.vertex_groups.new(name=names[key])
            groups[key].add((order[a:b] // ids.shape[1]).tolist(), value / 1024., 'REPLACE')


def ring_sheet(name, tile, p, dye, thick=.002, wear=.5, lining=None, hem=.0, hem_width=.012, inner=True,
               kind='cloth', v0=0.):
    """sheet() for a grid whose columns close on themselves: a sleeve, a leg, a skirt or a binding."""
    rows, cols = p.shape[:2]
    wrap = np.concatenate((p[:, -1:], p, p[:, :1]), axis=1)
    n = normals(wrap)[:, 1:-1]
    if np.mean(dot(n, p - p.mean(axis=1, keepdims=True))) < 0.:
        n = -n
    flip = np.mean(dot(n, normals(wrap)[:, 1:-1])) > 0.
    du = np.linalg.norm(wrap[:, 2:] - p, axis=-1).mean(axis=0)
    u = np.r_[0., np.cumsum(du)]
    v = lengths(p).mean(axis=1) + v0
    edge = np.minimum(v - v[0], v[-1] - v)[:, None]
    rise = thick * .5 + hem * step(hem_width + .003, hem_width - .001, edge)
    face, back = p + n * rise[..., None], p - n * rise[..., None]
    points = [face.reshape(-1, 3)]
    j, c = np.divmod(np.arange((rows - 1) * cols), cols)
    U, V = np.stack((u[c], u[c + 1], u[c + 1], u[c]), axis=1), np.stack((v[j], v[j], v[j + 1], v[j + 1]), axis=1)
    faces, uvs = [grid_faces(rows, cols, 0, True, not flip)], [np.stack((U, V), axis=-1)[:, SAME if flip else FLIP]]
    size = rows * cols
    if inner:
        down = unit(p[1] - p[0])
        lips = p[0] - down * thick * .45, p[-1] + unit(p[-1] - p[-2]) * thick * .45
        points += [back.reshape(-1, 3), *lips]
        faces.append(grid_faces(rows, cols, size, True, flip))
        uvs.append(np.stack((U, V), axis=-1)[:, FLIP if flip else SAME])
        k = np.arange(cols)
        m = (k + 1) % cols
        top, low = 2 * size + k, 2 * size + cols + k
        top2, low2 = 2 * size + m, 2 * size + cols + m
        last = (rows - 1) * cols
        rim = [(k, m, top2, top), (top, top2, size + m, size + k),
               (low, low2, last + m, last + k), (size + last + k, size + last + m, low2, low)]
        for q in rim:
            q = np.stack(q, axis=1)
            faces.append(q if not flip else q[:, ::-1])
            uvs.append(np.stack((np.stack((u[k], u[k + 1], u[k + 1], u[k]), axis=1),
                                 np.full((cols, 4), v[0]) + [0., 0., .001, .001]), axis=-1))
    dye = np.asarray(dye, 'd').reshape(rows, cols, 4).copy()
    dye[..., 3] = np.maximum(dye[..., 3], step(.010, .001, edge) * wear)
    colours = [dye.reshape(-1, 4)]
    near = [p.reshape(-1, 3)]
    if inner:
        under = dye if lining is None else np.asarray(lining, 'd').reshape(rows, cols, 4)
        colours += [under.reshape(-1, 4), dye[0], dye[-1]]
        near += [p.reshape(-1, 3), p[0], p[-1]]
    piece = Piece(name, tile, np.concatenate(points), np.concatenate(faces), np.concatenate(uvs),
                  np.concatenate(colours), kind=kind)
    piece.near = np.concatenate(near)
    piece.notes['ring'] = rows, cols, inner
    if inner:
        piece.notes['inside'] = size, 2 * size
    return piece


def spread_ring(piece, w):
    rows, cols, inner = piece.notes['ring']
    w = np.asarray(w).reshape(rows, cols, -1)
    flat = w.reshape(rows * cols, -1)
    piece.w = np.concatenate((flat, flat, w[0], w[-1])) if inner else flat
    return piece


def dense(w):
    """The weight table as the engine will see it: at most four joints per point."""
    ids, q = limit(w)
    out = np.zeros(np.shape(w))
    np.put_along_axis(out, ids, q / 1024., axis=1)
    return out
