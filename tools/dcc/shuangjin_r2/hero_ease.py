"""Ease the skin weights of Hua Yan's bare waist and armpits, so that her skin does not tear in the reach and the crouch.

    python -B hero_ease.py          Python 3.12: ease.npz for hero_build.py, ease.json for the report

In the pinned rig her thighs hold a tenth to a fifth of the skin of the waist, and the shoulders pull the skin under the
arms. hero_build.py writes the pinned weights and the working poses to poses.npz. The solver looks for the smallest move of the skin that keeps every edge of it under the limit of the audit. It only
frees points of bare skin near a tear. A point that belongs to a costume face or touches one keeps its weights, so the
costume stays where it is in every pose. Then run hero_build.py again. Its --pinned-weights leaves all this out.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from scipy.sparse import csr_matrix, diags
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hero_core as hc
import rig_skin as skins

REPAIR = ('reach', 'crouch')                    # the poses over the limit
STRETCH, GROWTH = 1.94, .0038                   # an edge may grow to this many times its length, or by this many metres
CLOSE = .0005                                   # metres: skin that stood further off the costume may not come nearer than this
RINGS, STEPS, STILL, COSTUME = 3, 400, .05, 40.


class Figure:
    """Her body in the bind pose with one row of weights for every place. Seams of the map part points, not places."""

    def __init__(self, path):
        with np.load(path) as data:
            d = {k: data[k] for k in data.files}
        self.names, self.poses, self.moves = d['names'].tolist(), d['poses'].tolist(), d['m']
        self.part = skins.Part('Body', None, d['v'], d['tri'], d['ids'], d['w'])
        self.strain, self.skin, self.costume = skins.Strain(self.part), d['skin'], d['costume']
        count = len(self.part.v)
        full = np.zeros((count, len(self.names)))
        np.add.at(full, (np.arange(count)[:, None], self.part.ids), self.part.w)
        _, first, place = np.unique(self.part.v.round(6), axis=0, return_index=True, return_inverse=True)
        self.first, self.place = first, place.ravel()
        self.p, self.w = self.part.v[first], full[first]
        self.tri = self.place[self.part.tri]
        self.held = np.zeros(len(first), bool)
        self.held[self.tri[~self.skin]] = True

    def posed(self, w, k):
        """Every place in pose k with the weights w."""
        turn = (w @ self.moves[k][:, :3].reshape(len(self.names), 12)).reshape(-1, 3, 4)
        return np.einsum('nij,nj->ni', turn[..., :3], self.p) + turn[..., 3]

    def stretched(self, w):
        """Percent of the skin and of the costume on edges past twice their length, for every pose."""
        out = {}
        for k, name in enumerate(self.poses):
            torn = self.strain.torn(self.posed(w, k)[self.place])
            out[name] = [round(100.*float(self.strain.area[torn & own].sum()/self.strain.area[own].sum()), 3) for own in (self.skin, self.costume)]
        return out


def solve(f):
    """New weights for every place."""
    edge = np.unique(np.sort(f.tri[f.skin][:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), 1), axis=0)
    edge = edge[edge[:, 0] != edge[:, 1]]
    size, n = np.linalg.norm(f.p[edge[:, 0]] - f.p[edge[:, 1]], axis=1), len(f.p)
    most = np.maximum(STRETCH*size, size + GROWTH)
    repair = [f.poses.index(name) for name in REPAIR]
    near = np.zeros(n, bool)
    for k in repair:
        q = f.posed(f.w, k)
        near[edge[np.linalg.norm(q[edge[:, 0]] - q[edge[:, 1]], axis=1) > most]] = True
    link = csr_matrix((np.ones(2*len(edge)), (edge.T.ravel(), edge[:, ::-1].T.ravel())), shape=(n, n))
    for _ in range(RINGS):
        near |= link @ near > 0
    free = np.flatnonzero(near & ~f.held)
    touched = np.isin(edge, free).any(1)
    edge, size, most = edge[touched], size[touched], most[touched]
    ring = np.unique(np.r_[edge.ravel(), free])             # the free places and those beside them
    a, b, at = (np.searchsorted(ring, k) for k in (edge[:, 0], edge[:, 1], free))
    side = csr_matrix((np.ones(2*len(edge)), (np.r_[a, b], np.r_[b, a])), shape=(len(ring),)*2)
    mean = (diags(1./np.maximum(np.asarray(side.sum(1)).ravel(), 1.)) @ side).tocsr()[at]
    allow = (link @ (link @ (f.w > .01).astype('f')) + f.w)[free] > 0.
    far = cKDTree(f.p[np.unique(f.tri[f.costume])]).query(f.p[free])[0]
    still = STILL*(1. + COSTUME*np.exp(-(far/.008)**2))[:, None]             # skin beside the costume moves least
    point = np.c_[f.p[ring], np.ones(len(ring))]
    turn = [m[:, :3] for m in f.moves]
    alone = [np.einsum('jab,nb->nja', m, point[at]) for m in turn]            # where each joint alone would take a point
    w = f.w[ring]
    pose = lambda k: np.einsum('nij,nj->ni', (w @ turn[k].reshape(len(f.names), 12)).reshape(-1, 3, 4), point)
    start = [pose(k)[at] for k in range(len(turn))]
    push, square = np.zeros((len(free), len(f.names))), 0.
    for step in range(1, STEPS + 1):
        slope = np.zeros_like(push)
        for k in range(len(turn)):
            q = pose(k)
            pull = 2.*still*(q[at] - start[k])
            if k in repair:
                way = q[a] - q[b]
                now = np.linalg.norm(way, axis=1)
                force = (2e-4*np.maximum(now - most, 0.)/np.maximum(now, 1e-9)/size**2)[:, None]*way
                pull += np.stack([np.bincount(a, force[:, i], len(ring)) - np.bincount(b, force[:, i], len(ring)) for i in range(3)], 1)[at]
            slope += np.einsum('nja,na->nj', alone[k], pull)
        x = w[at]
        slope += 1e-6*(x - mean @ w)
        slope = np.where(allow, slope - (slope*allow).sum(1, keepdims=True)/allow.sum(1, keepdims=True), 0.)
        push, square = .9*push + .1*slope, .99*square + .01*(slope**2).mean(1, keepdims=True)
        x = x - (.01 if step < .8*STEPS else .002)*push/(1. - .9**step)/np.sqrt(square/(1. - .99**step) + 1e-20)
        x = np.where(allow, x, 0.).clip(0.)
        if step == int(.6*STEPS):                           # four joints at most, then the rest settles
            np.put_along_axis(x, np.argsort(-x, 1)[:, 4:], 0., 1)
            allow = x > 0.
        w[at] = x/x.sum(1, keepdims=True)
    out = f.w.copy()
    out[free] = w[at]
    return out


def gaps(q, tri, most=.003):
    """Distance of every point to the nearest triangle, or infinity beyond `most`."""
    middle = tri.mean(1)
    reach = np.linalg.norm(tri - middle[:, None], axis=2).max(1)
    out = np.full(len(q), np.inf)
    for low, high in ((0., .004), (.004, .01), (.01, 1.)):             # a few large triangles must not slow the many small ones
        some = np.flatnonzero((reach > low) & (reach <= high))
        if len(some):
            for k, hit in enumerate(cKDTree(middle[some]).query_ball_point(q, most + reach[some].max())):
                if hit:
                    out[k] = min(out[k], np.sqrt(((hc.closest(q[k], tri[some[hit]]) - q[k])**2).sum(1).min()))
    return np.where(out < most, out, np.inf)


def crossings(edge, tri, own, other):
    """Pairs (edge, triangle) that cross. own and other hold the places of both, and a shared place is no crossing."""
    middle, half = edge.mean(1), np.linalg.norm(edge[:, 1] - edge[:, 0], axis=1).max()/2.
    centre = tri.mean(1)
    reach = np.linalg.norm(tri - centre[:, None], axis=2).max(1)
    found = []
    for low, high in ((0., .004), (.004, .01), (.01, 1.)):
        some = np.flatnonzero((reach > low) & (reach <= high))
        if not len(some):
            continue
        hits = cKDTree(centre[some]).query_ball_point(middle, half + reach[some].max())
        i = np.repeat(np.arange(len(edge)), [len(h) for h in hits])
        j = some[np.concatenate([np.asarray(h, 'i8') for h in hits])] if len(i) else i
        keep = ~(own[i][:, :, None] == other[j][:, None]).any((1, 2))
        i, j = i[keep], j[keep]
        o, way = edge[i, 0], edge[i, 1] - edge[i, 0]
        u, v = tri[j, 1] - tri[j, 0], tri[j, 2] - tri[j, 0]
        h = np.cross(way, v)
        size = (u*h).sum(1)
        flat = abs(size) < 1e-16
        size = np.where(flat, 1., size)
        s = o - tri[j, 0]
        x, r = (s*h).sum(1)/size, np.cross(s, u)
        y, t = (way*r).sum(1)/size, (v*r).sum(1)/size
        cross = ~flat & (x >= 0.) & (y >= 0.) & (x + y <= 1.) & (t >= 0.) & (t <= 1.)
        found.append(np.c_[i[cross], j[cross]])
    return np.concatenate(found) if found else np.zeros((0, 2), 'i8')


def beside_costume(f, new):
    """Skin against costume in every pose: does it come through anywhere, or nearer than CLOSE, where it did not before?"""
    moved = np.zeros(len(f.p), bool)
    for k in range(len(f.poses)):
        moved |= np.linalg.norm(f.posed(f.w, k) - f.posed(new, k), axis=1) > 1e-6
    skin, cloth = f.tri[f.skin & moved[f.tri].any(1)], f.tri[f.costume]
    points, edges = np.flatnonzero(moved), np.unique(np.sort(skin[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), 1), axis=0)
    seams = np.unique(np.sort(cloth[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), 1), axis=0)
    rim = np.setdiff1d(np.unique(cloth), np.unique(skin))
    out = {}
    for k, name in enumerate(f.poses):
        seen = []
        for w in (f.w, new):
            q = f.posed(w, k)
            low, high = q[skin].min((0, 1)) - .02, q[skin].max((0, 1)) + .02
            by = lambda t: t[((q[t] > low) & (q[t] < high)).all(2).any(1)]
            c, s, r = by(cloth), by(seams), by(rim[:, None])[:, 0]
            one, two = crossings(q[edges], q[c], edges, c), crossings(q[s], q[skin], s, skin)
            through = {(*edges[i], *c[j]) for i, j in one} | {(*s[i], *skin[j]) for i, j in two}
            gap = np.full(len(f.p), np.inf)
            gap[points] = gaps(q[points], q[c])
            back = np.full(len(f.p), np.inf)
            back[r] = gaps(q[r], q[skin])
            seen.append((through, np.minimum(gap, back), q))
        (was, before, _), (now, after, q) = seen
        worse = np.flatnonzero((after < CLOSE) & (before >= CLOSE))
        spots = np.array([q[list(x)].mean(0) for x in now - was]).reshape(-1, 3)
        old = np.array([seen[0][2][list(x)].mean(0) for x in was]).reshape(-1, 3)
        fresh = spots if not len(old) else spots[cKDTree(old).query(spots)[0] > .01] if len(spots) else spots
        out[name] = {'crossings before': len(was), 'crossings after': len(now), 'crossings where there were none within 10 mm': len(fresh),
                     'points nearer than 0.5 mm that were not': len(worse), 'places': np.round(np.r_[fresh, q[worse]][:4], 3).tolist()}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--poses', type=Path, default=hc.POSES)
    ap.add_argument('--out', type=Path, default=hc.EASE)
    args = ap.parse_args()
    f = Figure(args.poses)
    new = solve(f)
    change = abs(new - f.w).max(1)
    rows = np.flatnonzero(change > 0.)
    if f.held[rows].any():
        raise ValueError('A point of the costume would change its weights')
    top = np.argsort(-new[rows], 1)[:, :4]
    np.savez(args.out, p=f.p[rows], joint=np.array(f.names)[top], w=np.take_along_axis(new[rows], top, 1))
    before, after = f.stretched(f.w), f.stretched(new)
    shift = {name: np.linalg.norm(f.posed(f.w, k) - f.posed(new, k), axis=1)*1000. for k, name in enumerate(f.poses)}
    report = dict(points=len(rows), changed_by_more_than_half_a_percent=int((change > .005).sum()), largest_change=round(float(change.max()), 3),
                  height_m=np.round([f.p[rows, 2].min(), f.p[rows, 2].max()], 3).tolist(), poses={
                      name: {'skin % before': before[name][0], 'skin % after': after[name][0], 'costume % before': before[name][1],
                             'costume % after': after[name][1], 'largest move of skin, mm': round(float(shift[name].max()), 2),
                             'largest move of costume, mm': round(float(shift[name][f.held].max()), 4)} for name in f.poses})
    for name, row in beside_costume(f, new).items():
        report['poses'][name].update(row)
    args.out.with_suffix('.json').write_text(json.dumps(report, indent=1), encoding='utf-8')
    print({k: v for k, v in report.items() if k != 'poses'})
    for name, row in report['poses'].items():
        print(name, list(row.values()))


if __name__ == '__main__':
    main()
