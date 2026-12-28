"""Steps of 02's own: the straw hangs over the sash, the ends of the sash lie on the skirt, and the armpit of the cape is whole."""
import numpy as np

import core
from costume_press import triangles as _triangles
import garment as g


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


def comb_straw(w, name, on, gap=.010, lean=25., bent=35., comb=(158., 232.), turn=(185., 262.), high=(1.10, 1.26), roots=1.42, tips=(1.065, 1.115), bare=.020, step=.026, seed=5, pose='stance'):
    """Comb a straw cape: bundles that stand away or lie across hang down again, and a bare place of the base gets bundles of its own.

    on: the base under it. gap: metres of straw off the base. lean: degrees off its way down from which a bundle counts as astray, bent: the same for one part of it.
    comb: degrees round the body between which bundles are laid down, roots: none that starts above this height. turn, high: where bare
    places are looked for, degrees and heights in the pose. tips: heights between which the new bundles end. bare: metres to the next straw.
    step: distance of the new bundles.
    """
    b, piece, base = w.body, w.named(name)[0], w.named(on)[0]
    rows, cols, one = 5, 3, 15
    table = g.dense(piece.w)
    p = b.move(piece.v, table, pose).reshape(-1, rows, cols, 3)
    skin = g.Skin(b.move(base.v, g.dense(base.w), pose), _triangles(base), g.dense(base.w))
    middle = b.move(b.joint('spine_03')[None], _one(b, 'spine_03'), pose)[0]

    def hang(line, long):
        """Rows of a bundle from its root down over the base. line: roots (n, 3), long: (n,) metres."""
        out = [line]
        for _ in range(rows - 1):
            here = out[-1]
            _, n, _, _ = skin.nearest(here)
            n = n * np.sign(np.maximum(np.einsum('ij,ij->i', n, (here - middle) * [1., 1., .3]), 0.) - 1e-9)[:, None]
            way = np.array([0., 0., -1.]) + .10 * g.unit((here - middle) * [1., 1., 0.])
            way = g.unit(way - n * np.minimum(np.einsum('ij,ij->i', way, n), 0.)[:, None])
            out.append(g.clear(here + way * (long / (rows - 1))[:, None], skin, gap, .05, 2))
        return np.stack(out, axis=1)

    def across(line, wide):
        """What the points of flat bundles of this width stand off their middle lines."""
        way = g.unit(np.cross(line[:, -1] - line[:, 0], line[:, 0] - middle))
        return way[:, None, None] * (wide[:, None, None, None] * np.linspace(-.5, .5, cols)[None, None, :, None])

    def outside(q, faces):
        """These bundles with their faces outwards. faces: theirs, numbered from the first of them."""
        v, t = q.reshape(-1, 3), np.where(faces < 0, faces[:, :1], faces)[:, :3]
        n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
        way = np.bincount(t[:, 0] // one, np.einsum('ij,ij->i', n, (v[t[:, 0]] - middle) * [1., 1., .3]), len(q))
        return np.where((way < 0.)[:, None, None, None], q[:, :, ::-1], q)

    line = p.mean(axis=2)
    long = np.linalg.norm(np.diff(line, axis=1), axis=2).sum(axis=1)
    way = g.unit(line[:, -1] - line[:, 0])
    best = hang(line[:, 0], long)
    off = np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i', way, g.unit(best[:, -1] - best[:, 0])), -1., 1.)))
    part = np.einsum('ijk,ijk->ij', g.unit(np.diff(line, axis=1)), g.unit(np.diff(best, axis=1)))
    off = np.where(np.degrees(np.arccos(np.clip(part.min(axis=1), -1., 1.))) > bent, 180., off)
    side = np.degrees(np.arctan2(line[:, 0, 0] - middle[0], -(line[:, 0, 1] - middle[1]))) % 360.
    astray = np.flatnonzero((off > lean) & (long > .03) & (side > comb[0]) & (side < comb[1]) & (line[:, 0, 2] < roots))
    size = np.linalg.norm(p[astray, 1:-1, -1] - p[astray, 1:-1, 0], axis=2).mean(axis=1)
    p[astray] = best[astray][:, :, None] + across(best[astray], size)
    p[astray] = outside(p, piece.faces)[astray]
    # Bare places of the base, seen from outside.
    c = skin.v[skin.tri].mean(axis=1)
    n = g.unit(np.cross(skin.v[skin.tri[:, 1]] - skin.v[skin.tri[:, 0]], skin.v[skin.tri[:, 2]] - skin.v[skin.tri[:, 0]]))
    round_ = np.degrees(np.arctan2(c[:, 0] - middle[0], -(c[:, 1] - middle[1]))) % 360.
    some = np.flatnonzero((round_ > turn[0]) & (round_ < turn[1]) & (c[:, 2] > high[0]) & (c[:, 2] < high[1]) & (np.einsum('ij,ij->i', n, (c - middle) * [1., 1., 0.]) > 0.))
    every = np.concatenate([p[:, k] * (1. - t) + p[:, k + 1] * t for k in range(rows - 1) for t in (0., .5)]).reshape(-1, 3)
    every = every[(np.abs(every - c[some].mean(axis=0)) < .30).all(axis=1)]
    far = _close(c[some], every)[0][:, 0]
    rng, spots = np.random.default_rng(seed), []
    for k in some[np.argsort(-far)]:
        if far[np.flatnonzero(some == k)[0]] < bare:
            break
        if all(np.linalg.norm(c[k] - q) > step for q in spots):
            spots.append(c[k])
    if spots:
        root = np.array(spots) + n[[np.argmin(np.linalg.norm(c - q, axis=1)) for q in spots]] * gap + [0., 0., .055]
        root = g.clear(root + rng.uniform(-.008, .008, root.shape), skin, gap, .06, 2)
        size = np.percentile(long, 60) * rng.uniform(.8, 1.1, len(root))
        size = np.clip(root[:, 2] - rng.uniform(*tips, len(root)), .05, size)
        new = hang(root, size)
        like = rng.choice(np.setdiff1d(np.arange(len(p)), astray), len(root))
        wide = np.linalg.norm(p[like, 2, -1] - p[like, 2, 0], axis=1)
        q = new[:, :, None] + across(new, wide)
        first = len(p)
        which = np.repeat(like * one, one).reshape(-1, one) + np.arange(one)
        pick = np.concatenate([np.flatnonzero(piece.faces[:, 0] // one == k) for k in like])
        count = [int((piece.faces[:, 0] // one == k).sum()) for k in like]
        shift = np.repeat((first + np.arange(len(like)) - like) * one, count)[:, None]
        faces = np.where(piece.faces[pick] < 0, -1, piece.faces[pick] + shift)
        q = outside(q, np.where(faces < 0, -1, faces - first * one))
        piece.faces, piece.uv = np.concatenate((piece.faces, faces)), np.concatenate((piece.uv, piece.uv[pick]))
        piece.dye = np.concatenate((piece.dye, piece.dye[which.ravel()]))
        rest = np.repeat(skin.weigh(new.mean(axis=1)), one, axis=0)
        table, p = np.concatenate((table, rest)), np.concatenate((p, q))
    piece.w, piece.near = table, None
    piece.v = b.unpose(p.reshape(-1, 3), table, pose)
    print(f'COMB STRAW {name}: {len(astray)} of {len(long)} bundles laid down, {len(spots)} new ones over bare places', flush=True)


def calm_straw(w, name, widest=.16, pose='stance'):
    """Bundles of straw that are flat bands: the middle point of each row comes into line with its two ends. The levels make 5 triangles of
    the 16 of a bundle. Bent ones turned over there and showed their inside, and one was pushed 11 mm out. Nothing else moves: turned or
    straightened bundles left the cape open. A bundle broader than `widest` metres stays bent round the arm, or its edge leaves the outline.
    """
    b, piece = w.body, w.named(name)[0]
    table = g.dense(piece.w)
    p = b.move(piece.v, table, pose).reshape(-1, 5, 3, 3)
    off, wide = p[:, :, 2] - p[:, :, 0], np.linalg.norm(p[:, :, 2] - p[:, :, 0], axis=2)[:, :, None]
    new = p.mean(axis=2)[:, :, None] + (g.unit(off) * wide)[:, :, None] * np.array([-.5, 0., .5])[:, None]
    new = np.where((wide.max(axis=1) < widest)[:, None, None], new, p)
    piece.v, piece.near = b.unpose(new.reshape(-1, 3), table, pose), None
    moved = np.linalg.norm(new - p, axis=3)
    print(f'CALM STRAW {name}: {len(p)} bundles, half of the points by {1000. * np.median(moved):.0f} mm, {int((moved.max(axis=(1, 2)) > .010).sum())} bundles by more than 10, at most {1000. * moved.max():.0f} mm', flush=True)


def tidy_straw(w, name, on, out=(), turn=(195., 240.), high=(1.15, 1.28), kink=28., clear=.004, broad=9., fine=(), pose='stance'):
    """Take single bundles out of a straw cape, and let others run in one line that jump aside in a sharp bend where a sleeve pushed them.

    out: a place on each bundle that goes, in the pose. turn, high: degrees round the body and heights in the pose between
    which the roots of bundles lie that are laid straight, those over the right sleeve. kink: from which
    bend on. on: what lies under them. broad: metres a bundle there is wide at most. The straws of one that fans out farther look as thick as twigs.
    fine: a place on each bundle that lies flat and takes the densest straws of the sheet, for one that is twisted and shows few and thick ones.
    """
    b, piece = w.body, w.named(name)[0]
    table = g.dense(piece.w)
    p = b.move(piece.v, table, pose).reshape(-1, 5, 3, 3)
    gone = [int(np.linalg.norm(p - np.asarray(q), axis=3).reshape(len(p), -1).min(axis=1).argmin()) for q in out]
    middle = b.move(b.joint('spine_03')[None], _one(b, 'spine_03'), pose)[0]
    line = p.mean(axis=2)
    way = g.unit(np.diff(line, axis=1))
    bend = np.degrees(np.arccos(np.clip(np.einsum('ijk,ijk->ij', way[:, 1:], way[:, :-1]), -1., 1.))).max(axis=1)
    side = np.degrees(np.arctan2(line[:, 0, 0] - middle[0], -(line[:, 0, 1] - middle[1]))) % 360.
    some = np.flatnonzero((bend > kink) & (side > turn[0]) & (side < turn[1]) & (line[:, 0, 2] > high[0]) & (line[:, 0, 2] < high[1]))
    t = np.linspace(0., 1., 5)
    fit = np.stack((t, t * t), axis=1)                                      # root and course stay, one even bow
    bow = np.einsum('kr,irc->ikc', np.linalg.pinv(fit), line[some] - line[some, :1])
    new = line[some, :1] + np.einsum('rk,ikc->irc', fit, bow)
    skin = g.Skin(*_joined([(b.move(q.v, g.dense(q.w), pose), _triangles(q)) for q in w.named(on)]))
    _, n, _, d = skin.nearest(new.reshape(-1, 3))
    d, n = d.reshape(new.shape[:2]), n.reshape(new.shape)
    need = np.where(d > -.03, clear - d, 0.).clip(0.)
    most = need.argmax(axis=1)
    lift = n[np.arange(len(some)), most] * need[np.arange(len(some)), most][:, None]
    new = new + lift[:, None] * np.minimum(t / np.maximum(t[most], .25)[:, None], 1.)[:, :, None]          # it leans out as a whole
    p[some] += (new - line[some])[:, :, None]
    there = (side > turn[0]) & (side < turn[1]) & (line[:, 0, 2] > high[0]) & (line[:, 0, 2] < high[1])
    wide = np.linalg.norm(p[:, :, 2] - p[:, :, 0], axis=2)
    fan = np.where(there[:, None], np.minimum(broad / np.maximum(wide, 1e-6), 1.), 1.)[:, :, None, None]
    middle = p.mean(axis=2, keepdims=True)
    p = middle + (p - middle) * fan
    flat = [int(np.linalg.norm(p - np.asarray(q), axis=3).reshape(len(p), -1).min(axis=1).argmin()) for q in fine]
    for k in flat:
        mid, across = p[k].mean(axis=1), p[k][:, 2] - p[k][:, 0]
        mid = mid[:1] + fit @ (np.linalg.pinv(fit) @ (mid - mid[:1]))
        along, size = g.unit(np.gradient(mid, axis=0)), np.linalg.norm(across, axis=1).clip(.07, .115)
        across = across.mean(axis=0)
        across = g.unit(across - (along @ across)[:, None] * along) * size[:, None]
        new = mid[:, None] + across[:, None] * np.array((-.5, 0., .5))[None, :, None]
        _, n, _, d = skin.nearest(new.reshape(-1, 3))
        p[k] = new + (n * np.where(d > -.03, clear - d, 0.).clip(0.)[:, None]).reshape(5, 3, 3)
    piece.v, piece.near = b.unpose(p.reshape(-1, 3), table, pose), None
    first = np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)[:, 0] // 15
    for k in flat:                                              # the first of the eight columns of the sheet is the densest
        piece.uv[first == k, :, 0] -= np.floor(np.median(piece.uv[first == k, :, 0]) * 8.) / 8.
    keep = ~np.isin(np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)[:, 0] // 15, gone)
    piece.faces, piece.uv = piece.faces[keep], piece.uv[keep]
    print(f'TIDY STRAW {name}: {len(gone)} bundles out, {len(some)} laid in one line, {int((fan < 1.).any(axis=(1, 2, 3)).sum())} made narrower', flush=True)


def _joined(parts):
    """Points and triangles of several pieces as one."""
    base = np.cumsum([0] + [len(v) for v, _ in parts])
    return np.concatenate([v for v, _ in parts]), np.concatenate([t + k for (_, t), k in zip(parts, base)])


def _on_sash(v, loop, hip, turn, down, into, tilt):
    """Points of a belt thing moved as one: round the hip, tilted about the top of its loop, down and in. Returns them and its ways out and across."""
    middle = v.mean(axis=0) - hip
    at = np.arctan2(middle[0], -middle[1]) + np.radians(turn)
    r = np.radians(turn)
    v = (v - hip) @ np.array([[np.cos(r), -np.sin(r), 0.], [np.sin(r), np.cos(r), 0.], [0., 0., 1.]]).T + hip
    out, across = np.array([np.sin(at), -np.cos(at), 0.]), np.array([np.cos(at), np.sin(at), 0.])
    top = v[loop][np.argmax(v[loop][:, 2])]
    k = np.array([[0., -across[2], across[1]], [across[2], 0., -across[0]], [-across[1], across[0], 0.]])
    q = np.radians(tilt)
    return (v - top) @ (np.eye(3) + np.sin(q) * k + (1. - np.cos(q)) * k @ k).T + top - out * into - [0., 0., down], out, across


def _sash_strap(loop, sash, hip, out, across, wide=.016, thick=.0022, colour='5E432C', seed=79):
    """A strap that is tucked behind the upper edge of the sash, runs down its face, through the eye of the loop and back up on itself.
    loop: points of the hanger's loop, sash: points of the sash, all in the bind pose."""
    middle, high = loop.mean(axis=0), loop[:, 2].max()
    aside, rise = (sash - middle) @ across, sash[:, 2]
    near = np.abs(aside) < .012
    top = np.percentile(rise[near], 99.)
    face = lambda z: ((sash[near & (np.abs(rise - z) < .007)] - hip) @ out).max()
    a = .5 * thick + .0008
    down = [(face(min(z, top - .006)) + a, z) for z in np.linspace(top - .002, high + .001, 5)]
    crown = loop[loop[:, 2] > high - .010]
    eye = (((crown - hip) @ out).mean(), high - .006)
    path = [(down[0][0] - .012, top - .022), (down[0][0] - .010, top - .004), (down[0][0] - .004, top + .003)] + down + [eye]
    path += [(max(x + thick + .0010, eye[0] + .0045 * (k < 1)), z + .003) for k, (x, z) in enumerate(down[::-1][:4])]
    path = np.array(path)
    run = g.lengths(np.c_[path, np.zeros(len(path))])
    at = np.linspace(0., run[-1], int(run[-1] / .005) + 1)
    r, z = (np.interp(at, run, path[:, k]) for k in (0, 1))
    side = (middle - hip) @ across
    line = hip * [1., 1., 0.] + r[:, None] * out + side * across + z[:, None] * [0., 0., 1.]
    line[1:-1] = .25 * line[:-2] + .5 * line[1:-1] + .25 * line[2:]
    cols = 4
    p = line[:, None] + across * np.linspace(-.5 * wide, .5 * wide, cols)[None, :, None]
    n = g.unit(np.cross(np.gradient(line, axis=0), across))
    n = n * np.sign(n[len(n) // 3] @ out)
    u, v = np.tile(np.linspace(0., wide, cols), (len(at), 1)), np.tile(at[:, None], (1, cols))
    return g.sheet('Fid strap', 'Leather', p, u, v, g.paint(p, colour, seed), thick, .0003, wear=.35, out=np.repeat(n[:, None], cols, axis=1), kind='strap')


def hang_on_sash(w, group, sash, loop='Turned belt loop', turn=3., down=.060, into=.034, tilt=-7.):
    """Hang a splicing fid with its loop flat on the sash, on a strap that comes from behind the sash's upper edge. It rested on the tips of
    the straw, 4 cm off the sash, and nothing held it. It hangs so low that loop and strap show between the straw and the coil. The numbers keep it clear of skirt, coil and sash tail in the stance and in all six steps
    of the walk, as one stiff thing on the hips: rig.json, "gear".
    """
    import core
    import strip
    b, gear = w.body, w.ctx.gear
    v, pick = core.vertices(gear), strip.pick(w.ctx, [group + '/*'])
    ring, hip = strip.pick(w.ctx, [f'{group}/{loop}'])[pick], b.joint('pelvis') * [1., 1., 0.]
    new, out, across = _on_sash(v[pick], ring, hip, turn, down, into, tilt)
    # Rig gives it the hips and keeps it where it is in the stance. Until then it has weights of the legs.
    v[pick] = b.unpose(b.move(new, np.repeat(_one(b, 'pelvis'), len(new), axis=0), 'stance'), g.weights_of(gear, b.names)[pick], 'stance')
    gear.data.vertices.foreach_set('co', v.astype('f').ravel())
    gear.data.update()
    w.add(g.rigid(_sash_strap(new[ring], w.named(sash)[0].v, hip, out, across), _one(b, 'pelvis')[0]))
    print(f'HANG ON SASH {group}', flush=True)


def at_sash(w, name, sash, new, near=.05, fade=.20, pose='stance'):
    """Bundles of straw that hang over the sash become a piece of their own. Their roots follow the cape across the chest and
    their tips follow the sash. Rig keeps the cape's other bundles stiff.

    new: the name of that piece, for rig.json. near: metres in front of the sash that still count. fade: height above it over which
    the bundles change over.
    """
    b, piece, band = w.body, w.named(name)[0], w.named(sash)[0]
    one, table = 15, g.dense(piece.w)
    p = b.move(piece.v, table, pose)
    skin = g.Skin(b.move(band.v, g.dense(band.w), pose), _triangles(band), g.dense(band.w))
    top = np.percentile(skin.v[:, 2], 99.)
    far = np.linalg.norm(skin.nearest(p)[0] - p, axis=1)
    over = ((far < near) & (p[:, 2] < top + .01)).reshape(-1, one).any(axis=1)
    mine = np.repeat(over, one)
    k = g.step(top + fade, top, p[mine, 2])[:, None]
    # A row of three points moves as one, so that no bundle is spread or twisted.
    k = np.repeat(k.reshape(-1, 3).mean(axis=1), 3)[:, None]
    goal = np.repeat(skin.weigh(p[mine]).reshape(-1, 3, table.shape[1]).mean(axis=1), 3, axis=0)
    root = np.repeat(table[mine].reshape(-1, one, table.shape[1])[:, :3].mean(axis=1), one, axis=0)
    # A lowered arm can be the nearest surface at the root. Give its share to the chest so the arm can swing past the straw.
    arm = np.array([n.startswith(('upperarm', 'lowerarm')) for n in b.names])
    root[:, b.col['spine_03']] += root[:, arm].sum(axis=1)
    root[:, arm] = 0.
    # Undo the pose with the same four weights per point that will put the straw back on the sash.
    changed = g.dense(g.lerp(root, goal, k))
    place = np.cumsum(mine) - 1
    of = mine[piece.faces[:, 0]]
    own = g.Piece(new, piece.tile, b.unpose(p[mine], changed, pose), np.where(piece.faces[of] < 0, -1, place[piece.faces[of]]), piece.uv[of],
                  piece.dye[mine], changed, kind=piece.kind)
    rest = np.cumsum(~mine) - 1
    piece.faces, piece.uv = np.where(piece.faces[~of] < 0, -1, rest[piece.faces[~of]]), piece.uv[~of]
    piece.v, piece.dye, piece.w, piece.near = piece.v[~mine], piece.dye[~mine], table[~mine], None
    w.add(own)
    print(f'AT SASH {new}: {int(over.sum())} of {len(over)} bundles', flush=True)


def mend_edge(w, name, start, rows=7, passes=6):
    """Lay a pulled inner edge of a collar piece back on its line. One point of it had caught on what is left of the old collar, 6 cm in
    front of the neck, and drew a fold with a slit under her chin.

    start: share of the way round from which the edge runs straight to its end. rows: how many rows below follow it.
    """
    b, piece = w.body, w.named(name)[0]
    table = g.dense(piece.w)
    v = b.move(piece.v, table, 'stance')
    high, wide = piece.notes['grid'][:2]
    face, first, last = high * wide, round(start * (wide - 1)), wide - 1
    p = v[:face].reshape(-1, wide, 3)
    new, t = p.copy(), np.linspace(0., 1., last - first + 1)[:, None]
    move = np.zeros((wide, 3))
    move[first:last + 1] = p[0, first] * (1. - t) + p[0, last] * t - p[0, first:last + 1]
    for r in range(rows):
        new[r] += move * np.cos(.5 * np.pi * r / rows) ** 2
    for _ in range(passes):
        q = np.pad(new, ((1, 1), (1, 1), (0, 0)), 'edge')
        mean = .25 * (q[:-2, 1:-1] + q[2:, 1:-1] + q[1:-1, :-2] + q[1:-1, 2:])
        new[1:rows + 2, first - 2:last] += .5 * (mean - new)[1:rows + 2, first - 2:last]
    move = (new - p).reshape(-1, 3)
    move = np.concatenate((move, move))                                       # the lining goes with the side that is seen, the rim with both
    move = np.concatenate((move, move[_close(v[2 * face:], v[:2 * face])[1][:, 0]]))
    piece.v, piece.near = b.unpose(v + move, table, 'stance'), None
    print(f'MEND EDGE {name}: {int((np.linalg.norm(move, axis=1) > 1e-4).sum())} points, at most {1000. * np.linalg.norm(move, axis=1).max():.0f} mm', flush=True)
    # The piece runs lower there now. What is left of the old collar under it must not stand out of it.
    front = _triangles(piece)
    front = front[(front < face).all(axis=1)]
    clay = b.move(b.v, b.w, 'stance')
    moved = new.reshape(-1, 3)[np.linalg.norm(move[:face], axis=1) > 1e-4]
    near = np.flatnonzero((np.abs(clay - moved.mean(axis=0)) < np.abs(moved - moved.mean(axis=0)).max(axis=0) + .04).all(axis=1))
    co, _, _, d = g.Skin(new.reshape(-1, 3), front).nearest(clay[near])
    rim = np.linalg.norm(co[:, None] - new[0][None], axis=2).min(axis=1)
    out = np.zeros(len(b.v), bool)
    out[near] = (d > -.002) & (d < .015) & (rim > .004)
    lost = out[b.tri].any(axis=1) & ~b.gone & ~b.face
    b.gone = b.gone | lost
    print(f'MEND EDGE {name} clay: {int(lost.sum())} triangles go', flush=True)


# One step for several people: folds that start under the belt.
OWN = {'mend_edge': mend_edge, 'tidy_straw': tidy_straw, 'tuck_top': core.hook(16, 'costume').tuck_top, 'hang_on_sash': hang_on_sash, 'calm_straw': calm_straw, 'comb_straw': comb_straw, 'at_sash': at_sash, 'pulled_folds': core.hook(16, 'costume').pulled_folds, 'over': over, 'armpit': armpit}
