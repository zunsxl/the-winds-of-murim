"""How far the cloth joints move in every frame, so that skirts, coats, aprons, mantles and belt things lie outside legs, hands, seat and ground.

    python -B tools/dcc/resident_moves/cloth_solve.py [--ids 5] [--moves PickUp]      reads clips_body and writes clips

The delivered weights say where the cloth would be. What the body pushes into is moved out of it, layer by layer from the inside, and
the cloth round it follows. A shift goes along with the body from frame to frame and dies away where nothing pushes any more. On
somebody who lies the skirt also sinks onto the legs. In the stance every shift is zero. Runs on the graphics card (NVIDIA Warp).
"""
import argparse
import json
from pathlib import Path
import re
import sys

import numpy as np
from scipy.spatial import cKDTree
import warp as wp

import cloth_design
import under
from clips import OUT as BODIES
from person import IDS, ROOT, Person

sys.path.insert(0, str(Path(__file__).resolve().parent))            # person.py puts another check.py first
import check  # noqa: E402
import cloth_join  # noqa: E402

OUT = ROOT / 'Saved/ResidentMoves/clips'

GRID = .011             # metres between the points that are looked at
GAP = .010              # metres that cloth keeps from the skin, if it does so in the stance
DEEPEST = .055          # metres. Nothing gets deeper into the body from one frame to the next, so a deeper point is on the wrong side of a hole
ROUNDS, CALM = 20, 11    # per frame and layer, and how many of them only push
STEP = 1.1              # share of a push that is taken in one round
FALL = .012             # metres a round that cloth sinks on somebody who lies: what stood off the legs comes down on them
QUICK = .02             # metres that a push may move a cell in one round
WAIST, HEM, DEEP = .025, .11, .38                     # and in all: where the cloth is held, where it hangs, and down onto the legs of somebody who lies
LEG = .30               # metres over a point where the upper side of a leg is looked for
SPAN, SAG = .09, .03    # metres. The front of a skirt spans from leg to leg and beyond them, and hangs through that far
PLEATED = 5, 9, 10, 12, 13, 21, 22   # their skirts sink on level thighs too, or one looks into the hem while the legs swing. Other cloth crumples from it
STOOPS = {5: ('PickUp', 'PutDown'), 12: ('TakeOff', 'PutOn', 'PickUp', 'PutDown')}         # whose robe also falls behind level thighs in a crouch, or it stands open like a shelf
SLIPPED = .25           # share of a panel's front that has to lie too low before it comes up
SPREAD, KEEP = .5, .93  # how much of a shift goes over to the cloth round it in one round, and what is left of it
BLUR = .13              # metres over which a push spreads along the cloth
RAMP = 7                # frames from the stance into the solution and back
HASTE = .022            # metres that a shift may change from one frame to the next, beside what the body does
SLOW, SLOWER = 1.6, 2.6 # smoothing over time in frames, and for moves that lie down

wp.config.quiet = True
v3, v4 = wp.vec3f, wp.vec4f


@wp.kernel
def skin(m: wp.array3d(dtype=wp.vec4f), v: wp.array(dtype=wp.vec3f), ids: wp.array(dtype=wp.vec4i), w: wp.array(dtype=wp.vec4f), offset: int, out: wp.array2d(dtype=wp.vec3f)):
    c, i = wp.tid()
    q = wp.vec4f(v[i][0], v[i][1], v[i][2], 1.)
    p = wp.vec3f(0.)
    for k in range(4):
        if w[i][k] > 0.:
            j = ids[i][k]
            p += w[i][k] * wp.vec3f(wp.dot(m[c, j, 0], q), wp.dot(m[c, j, 1], q), wp.dot(m[c, j, 2], q))
    out[c, offset + i] = p


@wp.kernel
def shifted(goal: wp.array2d(dtype=wp.vec3f), cell: wp.array2d(dtype=wp.int32), w: wp.array2d(dtype=wp.float32), offset: int, shift: wp.array2d(dtype=wp.vec3f), x: wp.array2d(dtype=wp.vec3f)):
    c, i = wp.tid()
    d = wp.vec3f(0.)
    for k in range(8):
        if w[i, k] > 0.:
            d += w[i, k] * shift[c, cell[i, k]]
    x[c, offset + i] = goal[c, i] + d


@wp.kernel
def pushes(x: wp.array2d(dtype=wp.vec3f), old: wp.array2d(dtype=wp.vec3f), hit: wp.array2d(dtype=wp.float32), cell: wp.array2d(dtype=wp.int32), w: wp.array2d(dtype=wp.float32),
           alive: wp.array(dtype=wp.int32), total: wp.array2d(dtype=wp.float32), sums: wp.array2d(dtype=wp.vec3f)):
    c, i = wp.tid()
    if alive[i] == 0 or hit[c, i] == 0.:
        return
    d = x[c, i] - old[c, i]
    much = wp.length(d)                                     # the deepest points count most, or a knee would only half come out
    for k in range(8):
        if w[i, k] > .05:
            s = w[i, k] * w[i, k] * (much + 1.e-4)
            wp.atomic_add(total, c, cell[i, k], s)
            wp.atomic_add(sums, c, cell[i, k], s * d)


@wp.kernel
def push(mesh: wp.array(dtype=wp.uint64), rim: wp.array(dtype=wp.int32), x: wp.array2d(dtype=wp.vec3f), keep: wp.array(dtype=wp.float32), alive: wp.array(dtype=wp.int32),
         box: wp.array2d(dtype=wp.vec3f), boxes: wp.array(dtype=wp.int32), floor: float, hit: wp.array2d(dtype=wp.float32)):
    c, i = wp.tid()
    if alive[i] == 0:
        return
    p = x[c, i]
    touched = 0.
    q = wp.mesh_query_point_sign_normal(mesh[c], p, .066)
    if q.result and rim[q.face] == 0:                      # at an open edge there is no inside
        near = wp.mesh_eval_position(mesh[c], q.face, q.u, q.v)
        way = p - near
        far = wp.length(way) * q.sign
        if far < keep[i] and far > -DEEPEST:
            n = wp.mesh_eval_face_normal(mesh[c], q.face)
            if wp.length(way) > 1.e-4:
                n = wp.normalize(way) * q.sign
            p = p + n * (keep[i] - far)
            touched = 1.
    for b in range(boxes[c]):                               # low and high corner of seat, legs of a stool, bed
        low, high = box[c, 2 * b], box[c, 2 * b + 1]
        if p[0] > low[0] and p[0] < high[0] and p[1] > low[1] and p[1] < high[1] and p[2] > low[2] and p[2] < high[2]:
            best, axis, side = high[2] - p[2], 2, 1.        # up is the cheapest way out of a seat
            best = best * .5
            for a in range(2):
                if p[a] - low[a] < best:
                    best, axis, side = p[a] - low[a], a, -1.
                if high[a] - p[a] < best:
                    best, axis, side = high[a] - p[a], a, 1.
            if axis == 2:
                p = wp.vec3f(p[0], p[1], high[2] + .002)
            elif axis == 0:
                p = wp.vec3f(wp.where(side > 0., high[0], low[0]), p[1], p[2])
            else:
                p = wp.vec3f(p[0], wp.where(side > 0., high[1], low[1]), p[2])
            touched = 1.
    if p[2] < floor:
        p = wp.vec3f(p[0], p[1], floor)
        touched = 1.
    x[c, i] = p
    hit[c, i] = touched


@wp.kernel
def slipped(mesh: wp.array(dtype=wp.uint64), fall: wp.array(dtype=wp.float32), front: wp.array(dtype=wp.float32), alive: wp.array(dtype=wp.int32), x: wp.array2d(dtype=wp.vec3f),
            cell: wp.array2d(dtype=wp.int32), up: wp.array2d(dtype=wp.float32), part: wp.array2d(dtype=wp.float32), every: wp.array2d(dtype=wp.float32)):
    """How far the front of a skirt lies under the upper side of legs and belly, on somebody who lies."""
    c, i = wp.tid()
    up[c, i] = 0.
    if alive[i] == 0 or fall[c] <= 0. or front[i] <= 0.:
        return
    wp.atomic_add(every, c, cell[i, 0], front[i])
    top = -1.                                               # metres that the highest leg nearby stands over this point
    for k in range(5):
        away = wp.vec3f(0., 0., LEG)
        if k > 0:
            away = wp.vec3f(wp.where(k < 3, 1., 0.), wp.where(k < 3, 0., 1.), 0.) * wp.where(k % 2 == 1, SPAN, -SPAN) + away
        q = wp.mesh_query_ray(mesh[c], x[c, i] + away, wp.vec3f(0., 0., -1.), LEG + .004)
        if q.result and q.sign > 0.:
            top = wp.max(top, LEG + .004 - q.t - wp.where(k > 0, SAG, 0.))
    if top > 0.:
        up[c, i] = wp.min(top, QUICK) * front[i] * wp.min(1., fall[c] / FALL)
        wp.atomic_add(part, c, cell[i, 0], front[i])


@wp.kernel
def drape(cell: wp.array2d(dtype=wp.int32), up: wp.array2d(dtype=wp.float32), part: wp.array2d(dtype=wp.float32), every: wp.array2d(dtype=wp.float32), x: wp.array2d(dtype=wp.vec3f),
          hit: wp.array2d(dtype=wp.float32)):
    """Falling cloth could slip past a thin shin. What mostly did comes up again. A few low points beside the legs do not lift the whole panel."""
    c, i = wp.tid()
    k = cell[i, 0]
    if up[c, i] > 0. and part[c, k] > SLIPPED * every[c, k]:
        x[c, i] = x[c, i] + wp.vec3f(0., 0., up[c, i])
        hit[c, i] = 1.


@wp.kernel
def sort_of_far(mesh: wp.uint64, rim: wp.array(dtype=wp.int32), x: wp.array2d(dtype=wp.vec3f), out: wp.array(dtype=wp.float32)):
    i = wp.tid()
    q = wp.mesh_query_point_sign_normal(mesh, x[0, i], .3)
    out[i] = 1.
    if q.result and rim[q.face] == 0:
        out[i] = wp.length(x[0, i] - wp.mesh_eval_position(mesh, q.face, q.u, q.v)) * q.sign


@wp.kernel
def depth(mesh: wp.array(dtype=wp.uint64), rim: wp.array(dtype=wp.int32), x: wp.array2d(dtype=wp.vec3f), keep: wp.array(dtype=wp.float32), alive: wp.array(dtype=wp.int32), out: wp.array2d(dtype=wp.float32)):
    c, i = wp.tid()
    out[c, i] = 0.
    if alive[i] == 0:
        return
    q = wp.mesh_query_point_sign_normal(mesh[c], x[c, i], .066)
    if q.result and rim[q.face] == 0:
        far = wp.length(x[c, i] - wp.mesh_eval_position(mesh[c], q.face, q.u, q.v)) * q.sign
        out[c, i] = wp.max(0., wp.min(keep[i], 0.) - far)


@wp.kernel
def moved(fall: wp.array(dtype=wp.float32), loose: wp.array(dtype=wp.float32), total: wp.array2d(dtype=wp.float32), sums: wp.array2d(dtype=wp.vec3f), group: wp.array(dtype=wp.int32), now: int, share: float, shift: wp.array2d(dtype=wp.vec3f)):
    c, j = wp.tid()
    if group[j] == now and total[c, j] > 1.e-9:
        d = share * sums[c, j] / total[c, j]
        shift[c, j] = shift[c, j] + d * wp.min(1., QUICK / wp.max(wp.length(d), 1.e-6))
        e = shift[c, j]
        sunk = 0.
        if fall[c] > 0. and e[2] < 0.:                      # down onto the legs as far as it takes
            sunk = wp.max(e[2], -DEEP * wp.min(1., 2. * loose[j]))
            e = wp.vec3f(e[0], e[1], e[2] - sunk)
        most = WAIST + (HEM - WAIST) * loose[j]
        far = wp.length(e)
        if far > most:
            e = e * (most / far)
        shift[c, j] = e + wp.vec3f(0., 0., sunk)


@wp.kernel
def spread_out(fall: wp.array(dtype=wp.float32), loose: wp.array(dtype=wp.float32), near: wp.array2d(dtype=wp.float32), group: wp.array(dtype=wp.int32), now: int, share: float, keep: float, old: wp.array2d(dtype=wp.vec3f), shift: wp.array2d(dtype=wp.vec3f)):
    c, j = wp.tid()
    if group[j] != now:
        return
    d = wp.vec3f(0.)
    for k in range(near.shape[1]):
        if near[j, k] > 0.:
            d += near[j, k] * old[c, k]
    d = (1. - share) * old[c, j] + share * d
    if fall[c] > 0. and d[2] < 0.:                          # what has sunk stays down
        down = wp.max(d[2] - fall[c] * loose[j], -DEEP * wp.min(1., 2. * loose[j]))
        shift[c, j] = wp.vec3f(keep * d[0], keep * d[1], down)
    else:
        shift[c, j] = keep * d - wp.vec3f(0., 0., fall[c] * loose[j])


class Cloth:
    """One person: what is looked at, what it can touch, and the solver over many clips at once."""

    def __init__(self, i):
        self.person = p = Person(i)
        self.watch = None                                  # ([], []) collects how deep the points lie before and after
        rig, first = p.rig, p.bones
        self.count = int(p.cell.max()) + 1
        still = p.start().world().copy()
        x0 = p.posed(still)
        rank = under.piece_ranks(p)
        figure = check.ready(p).figure                     # only the outer sheet of a cloth pushes. Between two sheets there is no telling out from in
        outer = (figure.kind & check.gpu.OUTER) > 0
        outside, begin = {}, 0
        for name, q in p.parts.items():
            outside[name], begin = outer[begin:begin + len(q.tri)], begin + len(q.tri)
        v, ids, w, cell, share, order, tri, base = [], [], [], [], [], [], [], 0
        for name, (which, i0, w0) in p.delivered.items():
            q = p.parts[name]
            v.append(q.v[which]), ids.append(i0), w.append(w0)
            order.append(np.floor(rank[name] + .01)[q.piece[which]])           # panels that are sewn together are one layer
            own = q.ids[which] - first
            cell.append(np.where(own >= 0, p.cell[np.maximum(own, 0)], 0)), share.append(np.where(own >= 0, q.w[which], 0.))
            number = np.full(len(q.v), -1)
            number[which] = np.arange(len(which)) + base
            t = number[q.tri[outside[name]]]
            tri.append(t[(t >= 0).all(axis=1)])
            base += len(which)
        self.v, self.ids, self.w, self.cell, self.share, order, self.tri = (np.concatenate(k) for k in (v, ids, w, cell, share, order, tri))
        x = np.concatenate([x0[n][p.delivered[n][0]] for n in p.delivered])
        self.few = np.unique(np.c_[np.round(x / GRID).astype(int), (order * 10).astype(int)], axis=0, return_index=True)[1]
        # Cells belong to the layer of most of their points.
        self.ranks = sorted(set(order), reverse=True)
        level = np.searchsorted(-np.array(self.ranks), -order)
        votes = np.zeros((self.count, len(self.ranks)))
        for k in range(8):
            np.add.at(votes, (self.cell[:, k], level), self.share[:, k])
        self.group = votes.argmax(axis=1)
        self.level = self.group[self.cell[np.arange(len(x)), self.share.argmax(axis=1)]]
        self.tri_level = self.level[self.tri[:, 0]]
        self._body(x0, outside, rank)
        self._cells(x, still)

    def _body(self, x0, outside, rank):
        """Skin without the head, and garments that get no joints. A garment only touches the layers that lie over it."""
        p, rig = self.person, self.person.rig
        bv, bi, bw, bt, br, base = [], [], [], [], [], 0
        lead = lambda q: q.ids[np.arange(len(q.v)), q.w.argmax(axis=1)]
        arm = np.zeros(len(rig.names), bool)               # with the helpers of the sleeves
        for k in rig.order:
            arm[k] = rig.names[k].startswith('upperarm') or (rig.parent[k] >= 0 and arm[rig.parent[k]])
        head = [k for k, n in enumerate(rig.names) if n.split('_')[0] in ('head', 'neck')]
        for name in ('Body', 'Garments'):
            q = p.parts[name]
            t, r = q.tri[outside[name]], None
            if name == 'Garments':
                gone = np.zeros(len(q.v), bool)
                gone[p.delivered[name][0]] = True
                t = t[~gone[t].any(axis=1)]
                r = np.floor(rank[name] + .01)[q.piece[t[:, 0]]]
                r = np.where(arm[lead(q)][t[:, 0]], np.minimum(r, .5), r)      # a sleeve only carries a mantle
                ok = r > min(self.ranks)
                t, r = t[ok], r[ok]
            else:
                t = t[~np.isin(lead(q), head)[t].any(axis=1)]
                r = np.full(len(t), 99.)
            use = np.unique(t)
            number = np.full(len(q.v), -1)
            number[use] = np.arange(len(use)) + base
            bt.append(number[t]), br.append(r), bv.append(q.v[use]), bi.append(q.ids[use, :4]), bw.append(q.w[use, :4])
            base += len(use)
        self.body = [np.concatenate(k) for k in (bv, bi, bw)]
        self.body_tri, self.body_rank = np.concatenate(bt), np.concatenate(br)
        fore = np.isin([rig.names[k].split('_')[0] for k in self.body[1][np.arange(len(self.body[1])), self.body[2].argmax(axis=1)]],
                       ('hand', 'lowerarm', 'upperarm', 'thumb', 'index', 'middle', 'ring', 'pinky'))
        self.arm_tri = fore[self.body_tri].any(axis=1)

    def _cells(self, x, still):
        p, rig, first = self.person, self.person.rig, self.person.bones
        at, lead, carried = np.zeros((self.count, 3)), np.zeros(self.count, int), np.zeros((self.count, first))
        mine = np.zeros(self.count)
        for k in range(8):
            np.add.at(at, self.cell[:, k], self.share[:, k, None] * x)
            np.add.at(mine, self.cell[:, k], self.share[:, k])
        at /= np.maximum(mine, 1e-9)[:, None]
        for k in range(4):
            for e in range(8):
                np.add.at(carried, (self.cell[:, e], self.ids[:, k]), self.w[:, k] * self.share[:, e])
        self.lead = carried.argmax(axis=1)                 # the joint whose turns a shift goes along with
        self.loose = np.clip((rig.posed('thigh_l')[2] - .03 - at[:, 2]) / .18, 0., 1.)      # the waistband holds
        # How much a point of the cloth faces forward in the stance.
        n = np.zeros((len(x), 3))
        face = np.cross(x[self.tri[:, 1]] - x[self.tri[:, 0]], x[self.tri[:, 2]] - x[self.tri[:, 0]])
        for k in range(3):
            np.add.at(n, self.tri[:, k], face)
        size = np.linalg.norm(n, axis=1)
        known = size > 1e-12
        n[known] /= size[known, None]
        n = n[known][cKDTree(x[known]).query(x)[1]]
        way = np.zeros((self.count, 3))
        for k in range(8):
            np.add.at(way, self.cell[:, k], self.share[:, k, None] * n)
        way /= np.maximum(np.linalg.norm(way, axis=1), 1e-9)[:, None]
        near = np.exp(-(np.linalg.norm(at[:, None] - at[None], axis=2) / BLUR) ** 2) * (self.group[:, None] == self.group[None])
        near *= np.clip(way @ way.T + .3, 0., 1.)          # the front does not follow the back
        np.fill_diagonal(near, 1.)
        self.spread = near / near.sum(axis=1, keepdims=True)
        self.front = np.clip((-n[:, 1] - .4) / .3, 0., 1.) * np.clip((rig.posed('thigh_l')[2] - .03 - x[:, 2]) / .15, 0., 1.)

    def rim(self, tri, body):
        """1 for triangles at an open edge, and for their neighbours."""
        v = np.concatenate((self.body[0], self.v))
        weld = np.unique(np.round(v, 4), axis=0, return_inverse=True)[1].reshape(-1)
        t = weld[tri]
        edge = np.sort(np.concatenate((t[:, :2], t[:, 1:], t[:, [2, 0]])), axis=1)
        _, which, many = np.unique(edge, axis=0, return_inverse=True, return_counts=True)
        open_ = (many[which.reshape(-1)] == 1).reshape(3, -1).any(axis=0)
        for _ in range(2):
            near = np.zeros(weld.max() + 1, bool)
            near[t[open_]] = True
            open_ = near[t].any(axis=1)
        return open_.astype('i4')

    def solve(self, worlds, boxes, loop, start, lies):
        """worlds: list of (frames, joints, 4, 4), start: shifts to begin with. lies: 1 for somebody who lies, 2 for a stoop, or 0. Returns the shift of every cell, (frames, cells, 3) for each clip."""
        many, long, count, layers = len(worlds), max(len(w) for w in worlds), self.count, len(self.ranks)
        arr = lambda a, t: wp.array(np.ascontiguousarray(a), dtype=t)
        fv, fi, fw = arr(self.v[self.few].astype('f4'), v3), arr(self.ids[self.few].astype('i4'), wp.vec4i), arr(self.w[self.few].astype('f4'), v4)
        cv, ci, cw = arr(self.v.astype('f4'), v3), arr(self.ids.astype('i4'), wp.vec4i), arr(self.w.astype('f4'), v4)
        bv, bi, bw = (arr(k.astype(t), d) for k, t, d in zip(self.body, ('f4', 'i4', 'f4'), (v3, wp.vec4i, v4)))
        fc, fs = arr(self.cell[self.few].astype('i4'), wp.int32), arr(self.share[self.few].astype('f4'), wp.float32)
        cc, cs = arr(self.cell.astype('i4'), wp.int32), arr(self.share.astype('f4'), wp.float32)
        nb, nc, ns = len(self.body[0]), len(self.v), len(self.few)
        points, whole = wp.zeros((many, nb + nc), dtype=v3), wp.zeros((many, nc), dtype=v3)
        x, now, goal = (wp.zeros((many, ns), dtype=v3) for _ in range(3))
        hit, deep = (wp.zeros((many, ns), dtype=wp.float32) for _ in range(2))
        total, sums = wp.zeros((many, count), dtype=wp.float32), wp.zeros((many, count), dtype=v3)
        shift, aside = arr(np.stack(start).astype('f4'), v3), wp.zeros((many, count), dtype=v3)
        group, near = arr(self.group.astype('i4'), wp.int32), arr(self.spread.astype('f4'), wp.float32)
        part, every, up = (wp.zeros((many, n), dtype=wp.float32) for n in (count, count, ns))
        fm = arr(np.take_along_axis(self.cell[self.few], self.share[self.few].argmax(axis=1)[:, None], 1).astype('i4'), wp.int32)      # the cell that carries most of a point
        loose, front = arr(self.loose.astype('f4'), wp.float32), arr(self.front[self.few].astype('f4'), wp.float32)
        top = max((len(k) for k in boxes), default=0) or 1
        corner = np.zeros((many, 2 * top, 3), 'f4')
        for k, rows in enumerate(boxes):
            for j, (low, high) in enumerate(rows):
                corner[k, 2 * j], corner[k, 2 * j + 1] = low, high
        corner, held = arr(corner, v3), arr(np.array([len(k) for k in boxes], 'i4'), wp.int32)
        alive = [arr((self.level[self.few] == g).astype('i4'), wp.int32) for g in range(layers)]

        def body(m, move):
            wp.launch(skin, dim=(many, nb), inputs=[m, bv, bi, bw, 0, points])
            wp.launch(skin, dim=(many, nc), inputs=[m, cv, ci, cw, 0, whole])
            wp.launch(shifted, dim=(many, nc), inputs=[whole, cc, cs, nb, move, points])

        # One surface per clip and layer: skin, garments further in, and the cloth layers further in.
        still = arr(np.stack([self.person.start().world()[:, :3]] * many).astype('f4'), v4)
        body(still, wp.zeros((many, count), dtype=v3))
        wp.launch(skin, dim=(many, ns), inputs=[still, fv, fi, fw, 0, x])
        flat = [wp.array(ptr=points.ptr + c * points.strides[0], shape=(nb + nc,), dtype=v3, device=points.device) for c in range(many)]
        mesh, keep, rims, legs = [], [], [], []
        for g in range(layers):
            mine = self.body_rank > self.ranks[g]
            t = np.concatenate((self.body_tri[mine], self.tri[self.tri_level < g] + nb)).astype('i4')
            index = arr(t.reshape(-1), wp.int32)
            rims.append(arr(self.rim(t, nb), wp.int32))
            mesh.append([wp.Mesh(points=k, indices=index) for k in flat])
            if any(lies):                                   # the same without arms, which lie on top of a skirt
                index = arr(np.concatenate((self.body_tri[mine & ~self.arm_tri], self.tri[self.tri_level < g] + nb)).astype('i4').reshape(-1), wp.int32)
                legs.append([wp.Mesh(points=k, indices=index) for k in flat])
            far = wp.zeros(ns, dtype=wp.float32)
            wp.launch(sort_of_far, dim=ns, inputs=[mesh[g][0].id, rims[g], x, far])
            keep.append(arr(np.minimum(far.numpy() - .001, GAP).astype('f4'), wp.float32))
        handles = [arr(np.array([k.id for k in row], 'u8'), wp.uint64) for row in mesh]
        beneath = [arr(np.array([k.id for k in row], 'u8'), wp.uint64) for row in (legs or mesh)]

        out, before, hips = np.zeros((long, many, count, 3), 'f4'), None, self.person.rig.ids['pelvis']
        legs_ = [self.person.rig.ids[f'{k}_{t}'] for k in ('thigh', 'calf') for t in 'lr']
        lies, stoops = np.array(lies), np.array(lies) > 1.
        for lap in range(2 if any(loop) else 1):
            for f in range(long):
                pose = np.stack([w[min(f, len(w) - 1)][:, :3] for w in worlds])
                m = arr(pose.astype('f4'), v4)
                level = np.clip((.5 - pose[:, hips, 2, 2]) / .4, 0., 1.)
                if self.person.i in PLEATED:
                    level = np.maximum(level, np.clip((.6 - pose[:, legs_, 2, 2].max(axis=1)) / .4, 0., 1.))      # not over shins that hang from a seat
                bent = np.clip((.75 - pose[:, legs_[:2], 2, 2].max(axis=1)) / .5, 0., 1.)
                fall = arr((FALL * np.where(stoops, bent, level * lies)).astype('f4'), wp.float32)      # on hips or thighs that lie level
                turn = pose[:, self.lead, :, :3]
                if before is not None:                      # a shift goes along with the body
                    shift = arr(np.einsum('cjab,cjb->cja', turn @ np.swapaxes(before, -1, -2), shift.numpy()).astype('f4'), v3)
                before = turn
                come = shift.numpy()
                wp.launch(skin, dim=(many, ns), inputs=[m, fv, fi, fw, 0, goal])
                body(m, shift)
                for g in range(layers):
                    for k in mesh[g] + (legs[g] if legs else []):
                        k.refit()
                    if self.watch is not None:
                        wp.launch(depth, dim=(many, ns), inputs=[handles[g], rims[g], goal, keep[g], alive[g], deep])
                        self.watch[0].append(deep.numpy())
                    rounds = ROUNDS + (20 if f == 0 and lap == 0 else 0)
                    for r in range(rounds):
                        if r < rounds - CALM:
                            wp.copy(aside, shift)
                            wp.launch(spread_out, dim=(many, count), inputs=[fall, loose, near, group, g, SPREAD, KEEP, aside, shift])
                        wp.launch(shifted, dim=(many, ns), inputs=[goal, fc, fs, 0, shift, x])
                        wp.copy(now, x)
                        hit.zero_()
                        wp.launch(push, dim=(many, ns), inputs=[handles[g], rims[g], x, keep[g], alive[g], corner, held, .004, hit])
                        if legs:
                            part.zero_(), every.zero_()
                            wp.launch(slipped, dim=(many, ns), inputs=[beneath[g], fall, front, alive[g], x, fm, up, part, every])
                            wp.launch(drape, dim=(many, ns), inputs=[fm, up, part, every, x, hit])
                        total.zero_(), sums.zero_()
                        wp.launch(pushes, dim=(many, ns), inputs=[x, now, hit, fc, fs, alive[g], total, sums])
                        wp.launch(moved, dim=(many, count), inputs=[fall, loose, total, sums, group, g, STEP, shift])
                    if self.watch is not None:
                        wp.launch(shifted, dim=(many, ns), inputs=[goal, fc, fs, 0, shift, x])
                        wp.launch(depth, dim=(many, ns), inputs=[handles[g], rims[g], x, keep[g], alive[g], deep])
                        self.watch[1].append(deep.numpy())
                    if g + 1 < layers:
                        wp.launch(shifted, dim=(many, nc), inputs=[whole, cc, cs, nb, shift, points])
                now_ = shift.numpy()
                if f or lap:
                    way = now_ - come
                    far = np.linalg.norm(way, axis=2, keepdims=True)
                    now_ = come + way * np.minimum(1., HASTE / np.maximum(far, 1e-9))
                    shift = arr(now_.astype('f4'), v3)
                out[f] = now_
        return [out[:len(w), k] for k, w in enumerate(worlds)]


def boxes_of(clip, frames):
    """Seat, legs of the stool and bed as low and high corners. Furniture that turns is a door, and cloth is left to the check there."""
    return [(np.array(s.low, 'f4') - .004, np.array(s.high, 'f4') + .004) for s in clip.solids if s.poses is None]


def eased(shift, begins, ends, loop, slow):
    """Steady over time, seen from the joint that the cloth goes along with, and nothing at all where a clip begins or ends in the stance."""
    out, n, r = shift.astype('d'), len(shift), int(np.ceil(3. * slow))
    if loop and n > 4:                                      # the solver comes round a little elsewhere. Lead the end back over the whole loop
        out += (out[0] - out[-1]) * (np.arange(n) / (n - 1.))[:, None, None] ** 2
    if n > 4:
        edge = lambda a, m: np.concatenate((a[-1 - m:-1], a, a[1:1 + m])) if loop and n > m + 1 else np.concatenate((a[:1].repeat(m, 0), a, a[-1:].repeat(m, 0)))
        pad = edge(out, 2)
        out = np.median(np.stack([pad[j:j + n] for j in range(5)]), axis=0)      # one frame that does not fit its neighbours
        k = np.exp(-.5 * (np.arange(-r, r + 1) / slow) ** 2)
        k /= k.sum()
        pad = edge(out, r)
        out = sum(w * pad[j:j + n] for j, w in enumerate(k))
        if loop:
            out[-1] = out[0]
    share = np.ones(n)
    if begins:
        share = np.minimum(share, np.arange(n) / RAMP)
    if ends:
        share = np.minimum(share, np.arange(n)[::-1] / RAMP)
    share = np.clip(share, 0., 1.)
    return out * (share * share * (3. - 2. * share))[:, None, None]


CHAINS = (('Loaded', 'Frail', 'Snow', 'FrailBare', 'SnowBare', 'WalkBare', 'SitDown', 'SitDownBare', 'Work', 'PickUp', 'PutDown', 'Sweep', 'DoorPush', 'DoorPull', 'DoorSlide',
           'GestureOut', 'Salute', 'StumbleF', 'StumbleB', 'StumbleL', 'StumbleR', 'Rest', 'TakeOff', 'PutOn'),
          ('Sit', 'SitBare', 'Eat', 'StandUp', 'StandUpBare', 'LieDown'), ('Sleep',), ('GetUp',))
AFTER = {'Sit': 'SitDown', 'SitBare': 'SitDownBare', 'Eat': 'SitDownBare', 'StandUp': 'SitDown', 'StandUpBare': 'SitDownBare', 'LieDown': 'SitDownBare', 'Sleep': 'LieDown',
         'GetUp': 'Sleep'}
LYING = 'LieDown', 'Sleep', 'GetUp'


def run(i, moves=None, watch=False):
    cloth = Cloth(i)
    person, first = cloth.person, cloth.person.bones
    cloth.watch = ([], []) if watch else None
    folder, body = OUT / f'{i:02d}', BODIES / f'{i:02d}'
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'moves.json').write_bytes((body / 'moves.json').read_bytes())
    told = json.loads((body / 'moves.json').read_text(encoding='utf8'))['moves']
    stance = person.start().world().copy()
    parents = person.rig.parent[first:]
    wanted = None if not moves else set(moves) | {AFTER.get(m) for m in moves} | {AFTER.get(AFTER.get(m)) for m in moves} | {AFTER.get(AFTER.get(AFTER.get(m))) for m in moves}
    last, depths = {}, []
    for names in CHAINS:
        names = [n for n in names if n in told and (wanted is None or n in wanted)]
        if not names:
            continue
        clips = [check.load(person, n, folder=body) for n in names]
        worlds = [check.worlds_from(person, body / f'{n}.npz') for n in names]
        loops = [bool(told[n].get('loop')) for n in names]
        found = cloth.solve(worlds, [boxes_of(c, len(w)) for c, w in zip(clips, worlds)], loops, [last.get(AFTER.get(n), np.zeros((cloth.count, 3))) for n in names],
                            [1. if n in LYING else 2. if n in STOOPS.get(i, ()) else 0. for n in names])
        if watch:
            deep = [np.array(k).reshape(-1, len(cloth.ranks), len(names), len(cloth.few)) for k in cloth.watch]
            for k, (n, w) in enumerate(zip(names, worlds)):
                depths.append((max(100 * (deep[1][:len(w), :, k] > .01).mean(), 0.), 100 * (deep[0][:len(w), :, k] > .01).mean(), n))
            cloth.watch = ([], [])
        for n, w, d, loop in zip(names, worlds, found, loops):
            last[n] = d[-1]
            near = lambda f: np.abs(w[f, :first] - stance[:first]).max() < .004
            sinks = n in LYING or n in STOOPS.get(i, ())
            for _ in range(2 if sinks else 0):        # panels that lie side by side sink alike, or their seams would gape
                d = .3 * d + .7 * np.einsum('jk,fka->fja', cloth.spread, d)
            lead = w[:, cloth.lead, :3, :3]
            d = np.einsum('fjab,fjb->fja', lead, eased(np.einsum('fjba,fjb->fja', lead, d), near(0), near(-1), loop, SLOWER if sinks else SLOW))
            moved_ = np.einsum('fjba,fjb->fja', w[:, parents, :3, :3], d[:, person.cell])            # along the axes of the joint that each hangs on
            with np.load(body / f'{n}.npz') as data:
                q, s = data['turns'][:, :first], data['moves'][:, :first]
            still = np.zeros((len(w), len(parents), 4))
            still[:, :, 0] = 1.
            np.savez_compressed(folder / f'{n}.npz', turns=np.concatenate((q, still), axis=1).astype('f4'), moves=np.concatenate((s, moved_), axis=1).astype('f4'),
                                joints=np.array(person.rig.names))
    if watch:
        watch = 'Points deeper than 1 cm, percent before and after: ' + ', '.join(f'{n} {b:.2f}>{a:.2f}' for a, b, n in sorted(depths, reverse=True)[:7])
    print(f'{i:02d} {person.key}: cloth solved.', watch or '', flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--ids', type=int, nargs='+', default=list(IDS))
    ap.add_argument('--moves', nargs='+')
    ap.add_argument('--watch', action='store_true', help='tell how deep the cloth lies in the body before and after')
    a = ap.parse_args()
    for i in a.ids:
        run(i, a.moves, a.watch)
        cloth_join.run(i)


if __name__ == '__main__':
    main()
