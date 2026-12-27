"""Steps of 02's own: the straw hangs over the sash, the ends of the sash lie on the skirt, and the armpit of the cape is whole."""
import numpy as np

import garment as g


def _triangles(piece):
    q = np.asarray(piece.faces)
    return np.concatenate((q[:, :3], q[q[:, 3] >= 0][:, [0, 2, 3]]))


def _lower(w, on, low, high, beneath, pose):
    """The lower layer in this pose between two heights, and what lies on top of both, or None."""
    b = w.body
    under = [p for p in w.pieces if p.name.startswith(on) and 'fray' not in p.name]
    v, tri, count = [], [], 0
    for p in under:
        t, home = _triangles(p), np.asarray(p.v)[:, 2]
        t = t[(home[t].min(axis=1) > low) & (home[t].max(axis=1) < high)]
        v.append(b.move(p.v, g.dense(p.w), pose)), tri.append(t + count)
        count += len(p.v)
    skin = g.Skin(np.concatenate(v), np.concatenate(tri))
    lid = None
    if beneath:
        on_top = [p for p in w.pieces if p.name in beneath]
        first = np.cumsum([0] + [len(p.v) for p in on_top])
        lid = g.Skin(np.concatenate([b.move(p.v, g.dense(p.w), pose) for p in on_top]), np.concatenate([_triangles(p) + k for p, k in zip(on_top, first)]))
    return skin, lid


def _give(s, t, a, edge, count, passes, hang):
    """How far every point moves so that the places s of the triangles t get what they miss."""
    move = np.zeros(count)
    for c in range(3):                                   # a corner gives way as far as it carries the place
        np.maximum.at(move, t[:, c], (s.reshape(len(t), -1) * np.minimum(1.5 * a[:, c], 1.)).max(axis=1))
    for _ in range(passes):
        near = np.zeros(count)
        np.maximum.at(near, edge[:, 0], move[edge[:, 1]]), np.maximum.at(near, edge[:, 1], move[edge[:, 0]])
        move = np.maximum(move, (.12 if hang else .8) * near)
    if hang:                                             # bundles of five rows by three, root first
        r = move.reshape(-1, 5, 3)
        for k in range(1, 5):
            r[:, k] = np.maximum(r[:, k], hang * r[:, k - 1])
        move = r.ravel()
    return move


def over(w, name, on, gap=.004, reach=.03, low=0., high=9., pose='stance', passes=3, hang=0., beneath=()):
    """Lift a finished upper layer off the one below it, where the two run through each other in a pose.

    name: begins the names of the upper pieces. on: begins the names of the lower ones. gap: metres they are apart afterwards.
    low and high: only this height of the lower layer, bind pose. passes: how many rings of points give way with a lifted one.
    beneath: names of what lies on top of both. Nothing is lifted where that covers the place.
    hang: a straw keeps this share of the lift from there down to its tip, so that it does not dip back.
    """
    b = w.body
    skin, lid = _lower(w, on, low, high, beneath, pose)
    centre = b.move(b.joint('pelvis')[None], b.w[:1] * 0. + _one(b, 'pelvis'), pose)[0]
    a = np.array([(1. - i / 4. - j / 4., i / 4., j / 4.) for i in range(5) for j in range(5 - i)])
    for piece in [p for p in w.pieces if p.name.startswith(name)]:
        t, table = _triangles(piece), g.dense(piece.w)
        p = b.move(piece.v, table, pose)
        edge = np.concatenate((g.edges_of(t), _pairs(p, .007) if not hang else np.zeros((0, 2), int)))
        lo, hi = skin.v.min(axis=0) - reach, skin.v.max(axis=0) + reach
        t = t[((p[t].max(axis=1) > lo) & (p[t].min(axis=1) < hi)).all(axis=1)]
        for _ in range(14 if len(t) else 0):
            spot = np.einsum('kc,tcx->tkx', a, p[t]).reshape(-1, 3)
            out = g.unit((spot - centre) * [1., 1., 0.])
            hit = skin.ray(spot + out * reach, -out, 2. * reach)[0]
            s = np.nan_to_num(np.einsum('ij,ij->i', hit - spot, out) + gap, nan=0.).clip(0., None)      # how much is missing
            s[s > reach + gap - 1e-4] = 0.
            if lid is not None:
                look = np.flatnonzero(s > 0.)
                s[look[np.isfinite(lid.ray(hit[look], out[look], .08)[0][:, 0])]] = 0.
            if s.max() < .0003:
                break
            move = _give(s, t, a, edge, len(p), passes, hang)
            p = p + g.unit((p - centre) * [1., 1., 0.]) * move[:, None]
        old = np.asarray(piece.v).copy()
        piece.v = b.unpose(p, table, pose)
        print(f'OVER {piece.name}: {int((np.linalg.norm(piece.v - old, axis=1) > 1e-4).sum())} points give way by at most {1000. * np.linalg.norm(piece.v - old, axis=1).max():.1f} mm', flush=True)


def _close(p, q, count=1):
    """Distance and number of the nearest `count` points q for every p, in plain numpy: Blender brings no other library."""
    d, i = np.empty((len(p), count)), np.empty((len(p), count), int)
    for part in np.array_split(np.arange(len(p)), len(p) // 500 + 1):
        far = np.linalg.norm(p[part, None] - q[None], axis=2)
        i[part] = np.argsort(far, axis=1, kind='stable')[:, :count]
        d[part] = np.take_along_axis(far, i[part], axis=1)
    return d, i


def _pairs(p, reach):
    """All pairs of points no farther apart than `reach`."""
    out = [np.zeros((0, 2), int)]
    for k in range(len(p) - 1):
        j = np.flatnonzero(np.linalg.norm(p[k + 1:] - p[k], axis=1) <= reach) + k + 1
        out.append(np.stack((np.full(len(j), k), j), axis=1))
    return np.concatenate(out)


def _one(b, bone):
    row = np.zeros((1, b.w.shape[1]))
    row[0, b.col[bone]] = 1.
    return row


def armpit(w, name, at, radius=.09, passes=30, pose='stance', also=('walk', 'reach'), lumps=.05, face=0):
    """Even out the fold of a cape's base in the armpit, where it folds over itself under the hanging arm, and take away what is
    left of the old sculpt beside it.

    at: place in the bind pose. radius: metres round it, along the pose, over which the smoothing fades out. lumps: metres round the
    place in which old cloth that stands out of the cape goes, in that pose and in those of `also`. face: points of the seen side, only where the shell is not at hand.
    """
    b, piece = w.body, w.named(name)[0]
    t, table = _triangles(piece), g.dense(piece.w)
    v = np.asarray(piece.v, 'd')
    p = b.move(v, table, pose)
    near = np.argmin(np.linalg.norm(v - np.asarray(at), axis=1))
    size = len(w.shells[name]['v']) if name in getattr(w, 'shells', {}) else face                 # the side that is seen comes first
    outer = t[(t < size).all(axis=1)]
    e = g.edges_of(outer)
    count = np.maximum(np.bincount(e.ravel(), minlength=len(p)), 1)[:, None]
    pair, times = np.unique(np.sort(np.concatenate([outer[:, [0, 1]], outer[:, [1, 2]], outer[:, [2, 0]]]), axis=1), axis=0, return_counts=True)
    k = g.step(radius, .5 * radius, np.linalg.norm(p - p[near], axis=1))
    k[pair[times == 1].ravel()] = 0.
    k[np.setdiff1d(np.arange(len(p)), outer)] = 0.
    new = p.copy()
    for _ in range(passes):
        mean = np.stack([np.bincount(e[:, 0], new[e[:, 1], c], len(p)) + np.bincount(e[:, 1], new[e[:, 0], c], len(p)) for c in range(3)], axis=1) / count
        new = new + .6 * k[:, None] * (mean - new)
    front, back = np.unique(outer), np.setdiff1d(np.arange(len(p)), outer)
    d, i = _close(v[back], v[front], 3)                       # the lining goes with the side that is seen
    share = 1. / np.maximum(d, 1e-5)
    new[back] += np.einsum('nk,nkx->nx', share / share.sum(axis=1, keepdims=True), (new - p)[front[i]]) * (d[:, 0] < .02)[:, None]
    piece.v = b.unpose(new, table, pose)
    print(f'ARMPIT {name}: {int((k > 0).sum())} points smoothed, at most {1000. * np.linalg.norm(new - p, axis=1).max():.1f} mm', flush=True)
    rims, lost = np.unique(pair[times == 1]), 0
    for turn in (pose, *also):
        cape, body = b.move(piece.v, table, turn), b.move(b.v, b.w, turn)
        far = np.linalg.norm(body - cape[near], axis=1)
        look = np.flatnonzero((far < 4. * lumps) & ~b.head)
        co, _, _, d = g.Skin(cape, outer).nearest(body[look])
        hem = _close(co, cape[rims])[0][:, 0]
        out = np.zeros(len(body), bool)
        inner = np.zeros(len(body), bool)
        inner[look[hem > .015]] = True                                   # not what comes out below the hem, such as a rolled sleeve
        out[look[(d > -.002) & (d < .06)]] = True
        out &= inner
        on = np.flatnonzero(out[b.tri].any(axis=1) & ~b.gone)
        if turn == pose:
            first, still = g.Skin(cape, outer), body
        else:                                                            # there only what the cape hides altogether in the first pose
            on = on[far[b.tri[on]].min(axis=1) < 4. * lumps]
            middle, seen = still[b.tri[on]].mean(axis=1), np.zeros(len(on), bool)
            for way in g.unit(np.array([[np.cos(x), np.sin(x), z] for x in np.arange(8) * np.pi / 4. for z in (0., -.7)] + [[0., 0., -1.]])):
                left = np.flatnonzero(~seen)
                seen[left] = np.isnan(first.ray(middle[left] + way * .0005, np.tile(way, (len(left), 1)), .3)[0][:, 0])
            on = on[~seen]
        taken = np.zeros(len(body), bool)
        hit = far[b.tri[on]].min(axis=1) < (lumps if turn == pose else 2.2 * lumps)
        for _ in range(200):                                             # the whole of a piece goes, or one would look into it
            size = hit.sum()
            taken[b.tri[on[hit]]] = True
            hit |= taken[b.tri[on]].any(axis=1)
            if hit.sum() == size:
                break
        b.gone[on[hit]] = True
        lost += int(hit.sum())
    print(f'ARMPIT {name}: {lost} faces of the old sculpt taken away', flush=True)


OWN = {'over': over, 'armpit': armpit}
