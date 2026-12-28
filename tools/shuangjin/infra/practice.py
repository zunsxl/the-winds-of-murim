"""The north face of the south practice wall: fallen lime over brick at its foot, and the marks of blades and staves.

The original grid follows the convexities of the plaster. UV coordinates here are
metres from the west end of the wall and metres above the survey zero.
"""
from __future__ import annotations

import numpy as np

from tools.shuangjin.infra import stone as st

STEP = .008  # lattice on which the outline of a break is drawn
BRICK = (.27, .066, .0095)  # running bond of the city's plastered walls: length and height with the joint, and the joint


class Crumble:
    """One coat of lime broken away from a wall, in place of the plain cut that walls.plaster() makes.

    The lime ends in small bites. Under it a darker scratch coat holds on a little further, then the bedded brick shows.
    Whole cells of the plaster grid stay as they are. `patch` marks the cells laid again here."""

    def __init__(self, us, zs, fallen, seed):
        from scipy import ndimage

        self.nd, self.us, self.zs, self.seed = ndimage, us, zs, seed
        x = np.arange(us[0], us[-1] + STEP, STEP)
        z = np.arange(zs[0], zs[-1] + STEP, STEP)
        q = np.stack(np.meshgrid(x, z), -1)
        # Lime snaps off in flat chips with corners, some as wide as a hand and some of a finger. Then come single grains.
        f = fallen(q) + self._chips(q, .085, seed + 11) * .13 + self._chips(q, .034, seed + 20) * .085 + .045 * st.fbm(q, 60., seed + 21, 2)
        # A flake smaller than a palm reads as a peg or a hole for one. Loose crumbs of lime do not stay up either.
        # No spike or neck narrower than two fingers either.
        r = np.hypot(*np.mgrid[-1:2, -1:2]) < 1.5
        gone = ndimage.binary_opening(self._only(f > 0, .016), r)
        gone = ~self._only(~self._only(gone, .045), .060)
        gone = ~(ndimage.binary_opening(np.pad(~gone, 4, mode="edge"), r)[4:-4, 4:-4])
        gone = ~self._only(~self._only(gone, .045), .060)
        d = ndimage.distance_transform_edt(gone) - ndimage.distance_transform_edt(~gone)
        self.lime = ndimage.gaussian_filter(d * STEP, .45)
        # The scratch coat keeps between a finger and a palm more. It leaves a few smears on the brick.
        w = .004 + .075 * st.smooth(-.10, .75, st.fbm(q, 5.2, seed + 22, 2)) + .020 * self._chips(q, .040, seed + 23)
        self.render = ndimage.gaussian_filter(d * STEP - np.maximum(w, .005), .7)
        lo = np.stack(np.meshgrid(us[:-1], zs[:-1]), -1)
        cell = np.array([us[1] - us[0], zs[1] - zs[0]])
        s = np.linspace(0, 1, 11)
        inside = np.stack(np.meshgrid(s, s), -1).reshape(-1, 2) * cell
        reach = self.at(self.lime, (lo[:, :, None] + inside).reshape(-1, 2)).reshape(*lo.shape[:2], -1).max(-1)
        self.patch = ndimage.binary_dilation(reach > -.012, np.ones((3, 3)))

    @staticmethod
    def _chips(q, size, seed):
        """One level, from -1 to 1, for each straight-sided chip of about this size."""
        from scipy.spatial import cKDTree

        flat = q.reshape(-1, 2)
        lo, hi = flat.min(0) - size, flat.max(0) + size
        rng = np.random.default_rng(seed)
        n = int(np.prod((hi - lo) / size))
        level = rng.uniform(-1, 1, n)
        # A chip is wider than it is high. Its sides bend a little.
        bend = .10 * size * np.stack([st.noise(flat, 1.6 / size, seed + 1), st.noise(flat, 1.6 / size, seed + 2)], 1)
        near = cKDTree(rng.uniform(lo, hi, (n, 2)) * [.75, 1.]).query((flat + bend) * [.75, 1.])[1]
        return level[near].reshape(q.shape[:2])

    def _only(self, mask, area):
        lab, n = self.nd.label(mask)
        size = np.bincount(lab.ravel(), minlength=n + 1) * STEP ** 2
        size[0] = 0
        return size[lab] > area

    def at(self, a, uv):
        uv = np.asarray(uv, float)
        return self.nd.map_coordinates(a, np.stack([(uv[:, 1] - self.zs[0]) / STEP, (uv[:, 0] - self.us[0]) / STEP]), order=1, mode="nearest")

    def inward(self, a, uv):
        """Unit direction into the break."""
        e = 1.5 * STEP
        g = np.stack([self.at(a, uv + [e, 0]) - self.at(a, uv - [e, 0]), self.at(a, uv + [0, e]) - self.at(a, uv - [0, e])], 1)
        return g / np.maximum(np.linalg.norm(g, axis=1), 1e-9)[:, None]

    def outline(self, a, every):
        """Points on a = 0, one for each square of the given size."""
        pts = []
        for ax, (p, q) in enumerate(((a[:, :-1], a[:, 1:]), (a[:-1], a[1:]))):
            j, i = np.nonzero((p < 0) != (q < 0))
            t = p[j, i] / (p[j, i] - q[j, i])
            pts.append(np.stack([i + t * (ax == 0), j + t * (ax == 1)], 1))
        pts = np.vstack(pts) * STEP + [self.us[0], self.zs[0]]
        first = np.unique(np.floor(pts / every).astype(int), axis=0, return_index=True)[1]
        return pts[np.sort(first)]

    def _grid(self, nodes, uv):
        """Plaster grid values between their four nodes, as the renderer draws the whole cells."""
        du, dz = self.us[1] - self.us[0], self.zs[1] - self.zs[0]
        a = np.stack([(uv[:, 1] - self.zs[0]) / dz, (uv[:, 0] - self.us[0]) / du])
        if nodes.ndim == 2:
            return self.nd.map_coordinates(nodes, a, order=1, mode="nearest")
        return np.stack([self.nd.map_coordinates(nodes[..., k], a, order=1, mode="nearest") for k in range(nodes.shape[-1])], 1)

    def _in_patch(self, uv):
        i = np.clip(((uv[:, 0] - self.us[0]) / (self.us[1] - self.us[0])).astype(int), 0, self.patch.shape[1] - 1)
        j = np.clip(((uv[:, 1] - self.zs[0]) / (self.zs[1] - self.zs[0])).astype(int), 0, self.patch.shape[0] - 1)
        return self.patch[j, i]

    def _spread(self, every, keep):
        """Loose lattice of extra points inside the patch where keep(uv) holds."""
        x, z = np.meshgrid(np.arange(self.us[0] + every / 2, self.us[-1], every), np.arange(self.zs[0] + every / 2, self.zs[-1], every))
        q = np.stack([x + every * .5 * (np.arange(len(x)) % 2)[:, None], z], -1).reshape(-1, 2)
        q = q + .22 * every * np.stack([st.noise(q, 37., self.seed + 24), st.noise(q, 37., self.seed + 25)], 1)
        inner = [self._in_patch(q + d) for d in ((.006, 0), (-.006, 0), (0, .006), (0, -.006))]
        ok = np.all(inner, 0) & (q[:, 0] > self.us[0] + .006) & (q[:, 0] < self.us[-1] - .006) & (q[:, 1] > self.zs[0] + .006)
        return q[ok & keep(q)]

    def _clear(self, uv):
        """Leave the outer edge of the patch to the shared grid nodes, or its triangles would not meet the whole cells."""
        return uv[np.all([self._in_patch(uv + d) for d in ((.005, 0), (-.005, 0), (0, .005), (0, -.005))], 0)]

    def lay(self, m, pt, want, node, out, colour, mat):
        from scipy.spatial import Delaunay

        way = 1 if want else -1
        lime, render, seed = self.lime, self.render, self.seed

        def turn(tri):
            return tri if want else tri[:, ::-1]

        def points(uv, o):
            return pt(uv[:, 0], o, uv[:, 1])

        # 1. The lime. Shared nodes keep the vertex of the whole cell beside them, so shading runs on.
        full = np.zeros(node.shape, bool)
        for dj in (0, 1):
            for di in (0, 1):
                full[dj:dj + self.patch.shape[0], di:di + self.patch.shape[1]] |= self.patch
        jj, ii = np.nonzero(full)
        old = np.stack([self.us[ii], self.zs[jj]], 1)
        edge = self._clear(self.outline(lime, .0105))
        near = self._spread(.020, lambda q: np.abs(self.at(lime, q) + .017) < .009)
        uv = np.vstack([old, edge, near])
        d = self.at(lime, uv)
        d[len(old):len(old) + len(edge)] = 0
        o = self._grid(out, uv)
        # A blown edge stands a little off the brick.
        lift = np.exp(np.minimum(d, 0) / .030) * (.0030 + .0035 * st.fbm(uv, 7., seed + 26, 2))
        lift[:len(old)] = 0
        o = o + lift
        pos = points(uv, o)
        col = self._grid(colour, uv)
        rag = np.exp(np.minimum(d, 0) / .012)
        rag[:len(old)] = 0
        col[:, 0] = col[:, 0] * (1 - .55 * rag)
        col[:, 1] += .22 * rag
        tri = Delaunay(uv).simplices
        mid = uv[tri].mean(1)
        a, b = uv[tri[:, 1]] - uv[tri[:, 0]], uv[tri[:, 2]] - uv[tri[:, 0]]
        cross = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
        tri = tri[self._in_patch(mid) & (self.at(lime, mid) < 0) & (np.abs(cross) > 1e-8)]
        ids = node[jj, ii]
        ref = np.concatenate([ids, np.full(len(uv) - len(old), -1)])
        new = np.unique(tri[ref[tri] < 0])
        first = m.count
        m.v.append(pos[new])
        m.c.append(np.clip(col[new], 0, 1))
        m.count += len(new)
        ref[new] = first + np.arange(len(new))
        slot = m.slot(mat)
        face = turn(tri)
        m.faces += list(map(tuple, ref[face].tolist()))
        m.fuv += list(uv[face])
        m.fmat += [slot] * len(face)
        # 2. Its broken side: a chalky arris, then two steps down on to the scratch coat.
        bed = lambda q: -.0125 + .0030 * st.fbm(q, 17., seed + 27, 2) + .0016 * st.fbm(q, 60., seed + 28)  # noqa: E731
        rim = self._rim(tri, old)
        self._side(m, points, way, rim, uv, o, self.inward(lime, uv), mat, (
            (lambda q: .0022 + .0016 * st.noise(q, 80., seed + 29), lambda q, top: top - .0042),
            (lambda q: .0045 + .0040 * st.noise(q, 46., seed + 30), lambda q, top: bed(q) - .004)),
            ((.05, .55, 0, .3), (.03, .62, 0, .3), (.30, .20, .05, .3)))

        # 3. The scratch coat between both outlines, tucked under the lime.
        a = self._clear(self.outline(np.maximum(render, -lime - .010), .0125))
        b = self._spread(.017, lambda q: (self.at(render, q) < -.005) & (self.at(lime, q) > -.012))
        uv = np.vstack([a, b])
        if len(uv) > 3:
            tri = Delaunay(uv).simplices
            mid = uv[tri].mean(1)
            size = np.max([np.linalg.norm(uv[tri[:, i]] - uv[tri[:, i - 1]], axis=1) for i in range(3)], 0)
            tri = tri[(self.at(render, mid) < 0) & (self.at(lime, mid) > -.011) & (size < .05)]
            o = bed(uv)
            damp = .5 + .5 * st.fbm(uv, 5., seed + 31, 2)
            col = np.stack([.34 + .22 * damp, .10 + .25 * (1 - damp), .10 * damp, .3 + 0 * damp], 1)
            m.add(points(uv, o), turn(tri).tolist(), "Plaster_Damp", color=col, uvs=list(uv[turn(tri)]))
            rim = self._rim(tri, uv[:0])
            keep = self.at(lime, uv[rim].mean(1)) > -.004
            self._side(m, points, way, rim[keep], uv, o, self.inward(render, uv), "Plaster_Damp", (
                (lambda q: .0035 + .0030 * st.noise(q, 60., seed + 32), lambda q, top: top - .006),
                (lambda q: .0085 + .0060 * st.noise(q, 40., seed + 33), lambda q, top: np.full(len(q), -.0335))),
                ((.24, .36, .02, .3), (.38, .20, .06, .3), (.55, .05, .14, .3)))
        self._brickwork(m, pt, way)

    @staticmethod
    def _rim(tri, fixed):
        """Open edges of a skin, without those between two shared grid nodes."""
        e = {(a, b) for t in tri.tolist() for a, b in zip(t, t[1:] + t[:1])}
        n = len(fixed)
        return np.array(sorted(x for x in e if x[::-1] not in e and not (x[0] < n and x[1] < n)), int).reshape(-1, 2)

    @staticmethod
    def _side(m, points, way, rim, uv, top, into, mat, rows, tints):
        if not len(rim):
            return
        ids, k = np.unique(rim, return_inverse=True)
        k = k.reshape(-1, 2)
        ring, at = [points(uv[ids], top[ids])], [uv[ids]]
        for step, level in rows:
            q = uv[ids] + into[ids] * np.maximum(step(uv[ids]), .0006)[:, None]
            at.append(q)
            ring.append(points(q, level(q, top[ids])))
        n, down = len(ids), (0, .006, .016)
        faces, uvs = [], []
        for r in range(len(rows)):
            quad = np.stack([r * n + k[:, 1], r * n + k[:, 0], (r + 1) * n + k[:, 0], (r + 1) * n + k[:, 1]], 1)
            flat = np.vstack([at[0] + into[ids] * d for d in down[:len(rows) + 1]])
            quad = quad if way > 0 else quad[:, ::-1]
            faces += list(map(tuple, quad.tolist()))
            uvs += list(flat[quad])
        m.add(np.vstack(ring), faces, mat, color=np.repeat(np.array(tints, float), n, 0), uvs=uvs)

    def _brickwork(self, m, pt, way):
        """Old bricks in full joints. The mortar stands almost level with them and has weathered back a few millimetres."""
        from tools.shuangjin.infra.walls import drawn_brick

        bl, bh, joint = BRICK
        rng = np.random.default_rng(self.seed + 40)
        z0, seed = self.zs[0], self.seed
        x = np.arange(self.us[0], self.us[-1] + .03, .030)
        x[-1] = self.us[-1]
        z = np.arange(z0, self.zs[-1], bh / 3)
        q = np.stack(np.meshgrid(x, z), -1)
        open_ = self.at(self.render, q.reshape(-1, 2)).reshape(q.shape[:2])
        show = np.max([open_[:-1, :-1], open_[1:, :-1], open_[:-1, 1:], open_[1:, 1:]], 0) > -.030
        idx = np.arange(q[..., 0].size).reshape(q.shape[:2])
        cells = np.stack([idx[:-1, :-1][show], idx[:-1, 1:][show], idx[1:, 1:][show], idx[1:, :-1][show]], 1)
        flat = q.reshape(-1, 2)
        n = st.fbm(flat, 6., seed + 41, 2)
        o = -.0295 + .0020 * n + .0016 * st.fbm(flat, 31., seed + 42, 2)
        used, inv = np.unique(cells if way > 0 else cells[:, ::-1], return_inverse=True)
        inv = inv.reshape(-1, 4)
        shade = np.stack([.42 + .22 * n, .05 + 0 * n, .16 + .14 * n, .25 + 0 * n], 1)
        m.add(pt(flat[used, 0], o[used], flat[used, 1]), inv.tolist(), "Plaster_Damp", color=np.clip(shade[used], 0, 1), uvs=list(flat[used][inv]))
        k = 0
        for r in range(int((self.zs[-1] - z0) / bh)):
            for b in range(int(self.us[-1] / bl) + 2):
                k += 1
                u0 = b * bl - (r % 2) * bl / 2
                lo = np.array([max(self.us[0], u0 + joint / 2), z0 + r * bh + joint / 2])
                hi = np.array([min(self.us[-1], u0 + bl - joint / 2), z0 + (r + 1) * bh - joint / 2])
                if hi[0] - lo[0] < .04:
                    continue
                t = np.stack(np.meshgrid(np.linspace(0, 1, 7), np.linspace(0, 1, 4)), -1).reshape(-1, 2)
                if self.at(self.render, lo + t * (hi - lo)).max() < -.012:
                    continue
                self._brick(m, pt, way, lo, hi, k, r, rng, drawn_brick)

    def _brick(self, m, pt, way, lo, hi, k, row, rng, drawn):
        """One soft-edged face, 11 x 5 points. Its arris dies into the joint, so no side is ever seen."""
        s = np.array([0, .018, .06, .2, .36, .5, .64, .8, .94, .982, 1.])
        t = np.array([0, .10, .5, .90, 1.])
        size = hi - lo
        T, S = np.meshgrid(t, s, indexing="ij")
        tilt = rng.normal(0, .0035, 2)
        q = lo + np.stack([S, T], -1) * size
        rim = np.minimum(np.minimum(S, 1 - S) * size[0], np.minimum(T, 1 - T) * size[1])
        wander = .0026 * np.stack([st.noise(q, 33., k + 7), st.noise(q, 33., k + 8)], -1)
        q = q + wander + (.5 * size + lo - q) * (rng.uniform(.0, .035) * (np.abs(S - .5) > .45) * (np.abs(T - .5) > .3))[..., None]
        kind = rng.random()
        face = -.0245 + rng.uniform(-.0022, .0016) + tilt[0] * (S - .5) + .3 * tilt[1] * (T - .5)
        o = face + .0012 * st.fbm(q, 24., k + 9, 2)
        if kind < .16:  # the skin of an underburnt brick has gone to powder
            o = o - .0065 * st.smooth(-.35, .25, st.fbm(q, 13., k + 10, 2))
        o = np.where(rim < 1e-9, -.0335, np.where(rim < .008, o - .0016, o))
        tone = rng.normal(0, .15) + (.20 if kind < .16 else 0) + (.22 if kind > .90 else 0)
        damp = np.exp(-(q[..., 1] - self.zs[0]) / .16)
        chalk = .5 + .5 * st.fbm(q, 10., k + 11, 2)  # lime left in the pores
        col = np.stack([.30 + tone + .22 * damp, .06 + .26 * chalk * (kind > .3) + .10 * (rim < .008), .05 + .24 * damp, .25 + 0 * T], -1)
        n = len(s)
        idx = np.arange(S.size).reshape(S.shape)
        quad = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
        quad = quad if way > 0 else quad[:, ::-1]
        centre = (lo + hi) / 2
        rel = q.reshape(-1, 2) - centre
        uv = drawn(rel[:, 0], rel[:, 1], int(k + row * 31 + self.seed), size)
        assert n * len(t) == len(uv)
        m.add(pt(q[..., 0].ravel(), o.ravel(), q[..., 1].ravel()), quad.tolist(), "Brick_Grey", color=np.clip(col.reshape(-1, 4), 0, 1), uvs=list(uv[quad]))


def strikes(rng):
    """All 26 blade cuts in the original order, even where the plaster has fallen."""
    for _ in range(26):
        centre = np.array([2.2 + rng.random() * 6.5, 10.9 + rng.random() * 1.15])
        angle = rng.uniform(-.9, .9)
        yield centre, np.array([np.cos(angle), np.sin(angle)]), 1.2 * rng.uniform(.10, .34)


# Where pupils stand to strike: (east, height) of each bout on the wall. The floor is at 10.0, so these lie between the
# hip and the brow. Each keeps the sweeps of one staff, drawn round the same shoulder again and again.
BOUTS = ((3.75, 11.34, 5), (5.62, 11.55, 6), (7.45, 11.30, 4))


def groove(index, centre, along, length, bend=0., wide=(.0068, .0112), deep=(.0042, .0078)):
    """A tapered hollow between chipped lips. The incoming end bites deeper. bend: metres the middle stands off the chord."""
    rng = np.random.default_rng(900 + index)
    width, depth = rng.uniform(*wide), rng.uniform(*deep)
    t = np.linspace(0., 1., 3 + int(length / .027))
    taper = np.sin(np.pi * t) ** .66 * rng.uniform(.75, 1.15, len(t)) * (1.25 - .5 * t)
    side = np.array([-along[1], along[0]])
    path = centre + (t[:, None] - .5) * length * along + bend * (4 * t * (1 - t))[:, None] * side
    path += side * (rng.uniform(-.001, .001, len(t)) * taper)[:, None]
    a = rng.uniform(.8, 1.2, len(t))
    b = rng.uniform(.74, 1.12, len(t))
    across = np.column_stack([-1.58 * a, -.76 * a, np.zeros(len(t)), .77 * b, 1.56 * b])
    grid = path[:, None, :] + side * (across * width * taper[:, None])[:, :, None]
    relief = taper[:, None] * np.array([0., .00040, -depth, .00085, 0.])
    return np.vstack([path[0], grid[1:-1].reshape(-1, 2), path[-1]]), np.r_[0., relief[1:-1].ravel(), 0.]


def marks(cuts):
    """Every mark on the wall as (points, relief), oldest first: the sweeps of stave tips, then blades."""
    rng = np.random.default_rng(271)
    out = []
    for i, (x, z, count) in enumerate(BOUTS):
        lean = rng.uniform(.45, .80) * (1 if i % 2 else -1)
        for k in range(count):
            # A tip comes down on an arc and leaves a broad, shallow graze. The next one lands beside it, never quite level.
            angle = lean + rng.normal(0, .07)
            along = np.array([np.cos(angle), np.sin(angle)])
            side = np.array([-along[1], along[0]])
            centre = np.array([x, z]) + side * ((k - (count - 1) / 2) * .088 + rng.normal(0, .014)) + along * rng.normal(0, .075)
            out.append(groove(60 + 8 * i + k, centre, along, rng.uniform(.40, .78), rng.uniform(.060, .090), (.0085, .0135), (.0030, .0046)))
    return out + [groove(i, *cut) for i, cut in enumerate(cuts)]


class Coat:
    """Full cells only, so the original ragged edges and bare brick stay untouched."""
    def __init__(self, m, faces):
        self.index = np.array(faces)
        self.uv = q = np.array([m.fuv[j] for j in faces])
        self.faces = np.array([m.faces[j] for j in faces])
        self.origin = q.min((0, 1))
        self.cell = np.ptp(q[0], axis=0)
        lower = np.rint((q.min(1) - self.origin) / self.cell).astype(int)
        self.lookup = np.full(lower.max(0) + 1, -1, int)
        self.lookup[tuple(lower.T)] = np.arange(len(faces))

    def cells(self, q):
        return np.floor((q - self.origin) / self.cell).astype(int)

    def under(self, uv):
        # Reserve half a cell around the cut, preserving the edges of this patch
        # when the new triangles are fitted to the original corners.
        margin = .54 * self.cell
        a, b = self.cells(uv.min(0) - margin)
        c, d = self.cells(uv.max(0) + margin)
        if a < 0 or b < 0 or c >= self.lookup.shape[0] or d >= self.lookup.shape[1]:
            return None
        touch = self.lookup[a:c + 1, b:d + 1]
        return touch.ravel() if touch.min() >= 0 else None

    def sample(self, uv, values):
        """Interpolate position, colour or shelter on the original four corners."""
        idx = self.lookup[tuple(self.cells(uv).T)]
        weight = np.prod(1. - np.abs(self.uv[idx] - uv[:, None, :]) / self.cell, axis=-1)
        return (weight[..., None] * values[self.faces[idx]]).sum(1)


def score(m, faces, strokes):
    """Cut into the existing coat, keeping its old points and all surrounding edges."""
    from scipy.spatial import Delaunay, cKDTree

    if not len(faces):
        return 0
    coat = Coat(m, faces)
    picked, points, heights = [], [], []
    for uv, relief in marks(strokes):
        cells = coat.under(uv)
        if cells is None:
            continue
        # A later mark wipes out what it crosses.
        floor = np.vstack([uv[:1], uv[1:-1].reshape(-1, 5, 2)[:, 2], uv[-1:]])
        t = np.arange(0, len(floor) - 1, .15)
        track = cKDTree(np.stack([np.interp(t, np.arange(len(floor)), floor[:, k]) for k in (0, 1)], 1))
        for k, q in enumerate(points):
            clear = track.query(q)[0] > .015
            points[k], heights[k] = q[clear], heights[k][clear]
        picked.extend(cells)
        points.append(uv)
        heights.append(relief)
    if not picked:
        return 0
    kept = len(points)
    uv, relief = np.vstack(points), np.concatenate(heights)
    pos = coat.sample(uv, np.vstack(m.v))
    col = coat.sample(uv, np.vstack(m.c))
    pos[:, 1] += relief  # north is +Y. The centre recedes and the lips rise less than 1 mm.
    # Red and green together open the earth coat below the lime. A lip is freshly broken, so it is clean and pale.
    shadow = np.clip(-relief / .0045, 0, 1)
    lip = np.clip(relief / .0004, 0, 1)
    col[:, 0] += .52 * shadow - .24 * lip
    col[:, 1] += .85 * shadow + .42 * lip
    col[:, 2] *= 1. - .85 * np.maximum(lip, shadow)

    # Triangulate the touched cells together so intersecting cuts share one skin.
    # Wind clockwise in (east, up) to face the yard. Keep only this patch.
    picked = np.unique(picked)
    old, first = np.unique(coat.faces[picked], return_index=True)
    xy = np.vstack([coat.uv[picked].reshape(-1, 2)[first], uv])
    tri = Delaunay(xy).simplices[:, ::-1]
    base = coat.lookup[tuple(coat.cells(xy[tri].mean(1)).T)]
    tri = tri[np.isin(base, picked)]
    ref = np.r_[old, m.count + np.arange(len(uv))]
    remove = set(coat.index[picked])
    m.faces = [f for i, f in enumerate(m.faces) if i not in remove] + list(map(tuple, ref[tri].tolist()))
    m.fmat = [k for i, k in enumerate(m.fmat) if i not in remove] + [m.slots.index("Plaster_Lime")] * len(tri)
    m.fuv = [q for i, q in enumerate(m.fuv) if i not in remove] + list(xy[tri])
    m.v.append(pos)
    m.c.append(np.clip(col, 0, 1))
    m.count += len(pos)
    return kept
