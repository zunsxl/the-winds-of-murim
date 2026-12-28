"""Steps of 17's own. First: the rim of the sculpted right sleeve bends into the cuff, where it shows beside the thumb."""
from functools import partial
import heapq

import numpy as np

import costume_shell as shell
from costume_press import even_weave, order, pulled, relax
import garment as g


def sleeve_rim(w, side='r', along=(.092, .140), at=(-.463, -.070, 1.061), wide=40., under=.0025):
    """Lay the inward bent rim of a sleeve against the outer cloth. Points move outward, no face goes.

    along: metres from the elbow. at: a place on the rim, in the bind pose. wide: degrees round the arm to both sides of it.
    """
    b = w.body
    elbow, wrist = b.joint('lowerarm_' + side), b.joint('hand_' + side)
    axis = g.unit(wrist - elbow)
    first = np.array(at) - elbow
    first = g.unit(first - axis * (first @ axis))
    second = np.cross(axis, first)
    d = b.v - elbow
    far, x, y = d @ axis, d @ first, d @ second
    radius, angle = np.hypot(x, y), np.degrees(np.arctan2(y, x))
    sleeve = (b.arm > .5) & (b.share('hand', 'thumb', 'index') < .5) & (radius < .11) & (radius > .045)
    mine = np.flatnonzero(sleeve & (far > along[0]) & (far < along[1]) & (abs(angle) < wide))
    out = np.zeros(len(b.v))
    for k in mine:
        beside = sleeve & (abs(angle - angle[k]) < 7.) & (abs(far - far[k]) < .012)
        out[k] = max(radius[beside].max() - under - radius[k], 0.) * g.step(wide, .6 * wide, abs(angle[k]))
    v = b.v + ((x[:, None] * first + y[:, None] * second) / np.maximum(radius, 1e-6)[:, None]) * out[:, None]
    b.reshape(v)
    print(f'SLEEVE RIM {side}: {(out > 1e-4).sum()} points, at most {1000. * out.max():.1f} mm outward', flush=True)


def lay_sleeves(w, name, rounds=40):
    """Lay the weave of a shell's sleeves out along the arm again, open along the underside, where the cut has left them a closed ring
    and the thread ran in circles. Only sleeves that are off by more than a third get it. No point moves.
    """
    piece, count = w.named(name)[0], len(w.shells[name]['v'])
    v, faces, uv = np.asarray(piece.v, 'd'), np.asarray(piece.faces), np.asarray(piece.uv, 'd').copy()
    mine = np.flatnonzero((faces[:, :3] < count).all(axis=1) & (faces[:, 3] < 0))
    tri, flat = faces[mine][:, :3], uv[mine][:, :3]
    _, corner = np.unique(np.concatenate((tri.reshape(-1, 1), flat.reshape(-1, 2).round(6)), axis=1), axis=0, return_inverse=True)
    corner = corner.reshape(tri.shape)
    part = np.arange(corner.max() + 1)
    while True:                                                 # the panels: what hangs together in the weave
        low, least = part.copy(), part[corner].min(axis=1)
        for k in range(3):
            np.minimum.at(low, corner[:, k], least)
        if (low == part).all():
            break
        part = low
    panel = part[corner[:, 0]]
    s, turn, _ = shell._arm(w, v[:count])
    a, b, c = v[tri].transpose(1, 0, 2)
    real = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    size = np.maximum(np.linalg.norm(b - a, axis=1), 1e-9)
    run, high = g.dot(c - a, b - a) / size, np.maximum(real / size, 1e-9)

    def scale(q):
        """The coarsest and the finest direction of the weave, and which way round it lies."""
        first = (q[:, 1] - q[:, 0]) / size[:, None]
        second = ((q[:, 2] - q[:, 0]) - first * run[:, None]) / high[:, None]
        total, twist = g.dot(first, first) + g.dot(second, second), first[:, 0] * second[:, 1] - first[:, 1] * second[:, 0]
        root = np.sqrt(np.maximum(total ** 2 - 4. * twist ** 2, 0.))
        return np.sqrt((total + root) / 2.), np.sqrt(np.maximum((total - root) / 2., 0.)), np.sign(twist)

    def mean_off(q, k):
        wide, fine, _ = scale(q)
        return float((np.log(np.maximum(wide, 1e-3) / np.maximum(fine, 1e-3)) @ (real * k)) / real[k].sum())

    side = np.sign(scale(flat)[2] @ real)
    for k in np.unique(panel):
        own = panel == k
        if real[own].sum() < .02 or np.median(s[tri[own]]) < .06 or np.ptp(turn[tri[own]]) < 5. or mean_off(flat, own) < np.log(1.33):
            continue
        t = tri[own]
        angle = turn[t]
        angle = np.where((np.ptp(angle, axis=1) > np.pi)[:, None] & (angle < 0.), angle + 2. * np.pi, angle)
        wide = real[own].sum() / 2. / np.ptp(s[t])               # how much cloth goes round the arm
        q = np.stack((angle * wide / (2. * np.pi), s[t]), axis=2)
        new = flat.copy()
        new[own] = q
        if scale(new)[2][own] @ real[own] * side < 0.:
            q[..., 0] *= -1.
        # Relax it: every triangle finds its true size, neighbours stay together, the seam stays open.
        key = np.concatenate((t.reshape(-1, 1), q.reshape(-1, 2).round(6)), axis=1)
        _, first, ids = np.unique(key, axis=0, return_index=True, return_inverse=True)
        p = relax(q.reshape(-1, 2)[first], ids.reshape(-1, 3), t, v, np.full(len(t), side), real[own], 1., real[own] > 1e-9, np.ones(len(t), bool), rounds, whole=True)
        new[own] = q
        best = mean_off(new, own)
        if p is not None:
            loose = new.copy()
            loose[own] = p[ids.reshape(-1, 3)]
            if mean_off(loose, own) < best and (scale(loose)[2][own] * side < 0.).sum() <= (scale(new)[2][own] * side < 0.).sum():
                new, best = loose, mean_off(loose, own)
        print(f'LAY SLEEVES {name}: {own.sum()} triangles, coarsest to finest {np.exp(mean_off(flat, own)):.2f} before, {np.exp(best):.2f} now, '
              f'{int((scale(new)[2][own] * side < 0.).sum())} turned', flush=True)
        flat = new
    uv[mine[:, None], np.arange(3)[None]] = flat
    uv[mine, 3] = flat[:, 2]
    piece.uv = uv


def cuff_ring(w, name, side, at, up, colour, tile='Linen', wide=.015, thick=.0026, floor=.014, columns=56, seed=171):
    """A turned hem round the open mouth of a sculpted cuff: one closed ring with a rolled lip, and a lining that runs down to the arm
    and covers the ragged line where the skin begins. The hems of hands.py look for that mouth beside a sleeve, which a jacket over it
    has taken away.

    at, up: middle of the mouth in the bind pose and the way from there up the arm. floor: metres that the lining goes down.
    """
    b = w.body
    at, up = np.array(at, 'd'), g.unit(np.array(up, 'd'))
    arm = (b.share('hand', 'lowerarm', 'upperarm', tail='_' + side)[b.tri] > .4).all(axis=1)
    skin = g.Skin(b.v, b.tri[arm], b.w)                          # with the faces that the jacket hides
    first = g.unit(np.array((0., -1., 0.)) + up * up[1])
    turn = np.arange(columns) * 2. * np.pi / columns
    way = np.cos(turn)[:, None] * first + np.sin(turn)[:, None] * np.cross(up, first)
    high = np.arange(-.022, .0301, .001)

    def soft(a, waves):
        f = np.fft.rfft(a)
        f[waves + 1:] = 0.
        return np.fft.irfft(f, columns)

    o = np.broadcast_to(at + high[:, None, None] * up + .12 * way, (len(high), columns, 3))
    hit = skin.ray(o.reshape(-1, 3), np.tile(-way, (len(high), 1)), .12)[0].reshape(o.shape)
    outside = g.dot(hit - at, way)
    full = np.nanmedian(outside[high > .010], axis=0)            # how wide the cuff stands behind its mouth
    cloth = np.nan_to_num(outside) > full - .010
    start = np.array([high[np.flatnonzero(~cloth[:, c] & (high < .012)).max(initial=0) + 1] for c in range(columns)])
    edge = soft(start, 3)
    edge = edge - np.clip(np.percentile(edge - start, 95), 0., .003) - .0010
    row = lambda s: np.array([np.interp(s[c], high, outside[:, c]) for c in range(columns)])
    lip = soft(np.maximum(row(edge + .005), row(edge + .009)), 7)
    lip = np.maximum(lip, soft(row(edge + .003), 7))
    top = edge + wide
    ends = np.maximum(soft(row(top), 14), row(top))
    from_arm = np.array([np.nanmax(outside[high < edge[c] - .002, c][-6:]) for c in range(columns)])
    # The sculpted cuff is up to 2 cm thick. Its inside goes out against the outside, so that the rim is as thin as cloth.
    q = b.v - at
    s, x, y = q @ up, q @ way[0], q @ way[columns // 4]
    r, c = np.hypot(x, y), np.arctan2(y, x) % (2. * np.pi) / (2. * np.pi) * columns
    near = np.flatnonzero(np.isin(np.arange(len(q)), b.tri[arm]) & (s > -.012) & (s < floor + .014) & (r < .11))
    around = lambda a: np.interp(c[near], np.arange(columns + 1), np.r_[a, a[0]])
    out = np.array([np.interp(max(k, low), high, outside[:, int(j) % columns]) for k, j, low in zip(s[near], c[near].round(), around(edge + .003))])
    goal, bare = np.minimum(out, around(lip)) - .0022, around(from_arm)
    inside = (s[near] > around(edge) - .002) & (r[near] > bare + .22 * (goal - bare)) & (r[near] < goal)
    push = np.where(inside, goal - r[near], 0.)
    flat = q[near] - s[near][:, None] * up
    v = b.v.copy()
    v[near] += flat / np.maximum(r[near], 1e-6)[:, None] * push[:, None]
    b.reshape(v)
    pushed, cloth = np.zeros(len(v), bool), np.zeros(len(v), bool)
    pushed[near[inside]], cloth[near[r[near] >= goal]] = True, True
    under = arm & pushed[b.tri].any(axis=1) & (~cloth[b.tri].any(axis=1) | (pushed[b.tri].sum(axis=1) > 1))
    b.gone |= under                                              # behind the lining
    inner = np.maximum(lip - .0058, from_arm + .0012)
    rows = [(top + .0012, ends - .0010), (top, ends + .55 * thick)]
    for t in (.72, .46, .22):
        s = g.lerp(edge, top, t)
        rows.append((s, np.maximum(g.lerp(lip, ends, g.step(.15, .8, t)), row(s) + .0002) + thick))
    mid = .5 * (lip + thick + inner - .8 * thick)
    rows += [(edge + .8 * thick, lip + thick), (edge + .15 * thick, lip + .75 * thick), (edge - .25 * thick, mid),
             (edge + .15 * thick, inner - .6 * thick), (edge + .9 * thick, inner - .8 * thick), (edge + .6 * floor, inner - .8 * thick),
             (edge + floor, g.lerp(inner - .8 * thick, from_arm, .35)), (edge + floor + .002, from_arm - .003)]
    p = np.stack([at + s[:, None] * up + r[:, None] * way for s, r in rows])
    n = len(rows)
    u = np.r_[0., np.cumsum(np.linalg.norm(np.roll(p[4], -1, axis=0) - p[4], axis=1))]
    v = g.lengths(p).mean(axis=1)
    dye = g.paint(p, colour, seed, mottle=.07).reshape(n, columns, 4)
    dye[..., :3] *= np.array([1.] * 8 + [.92, .75, .42, .24, .2])[:, None, None]
    dye[..., 3] = np.clip(np.array([0, .02, .02, .03, .06, .22, .42, .40, .2, .05, 0, 0, 0])[:, None] * (1. + .9 * g.noise(p, .02, seed + 3)), 0., 1.)
    j, c = np.divmod(np.arange((n - 1) * columns), columns)
    faces = g.grid_faces(n, columns, 0, True)
    uv = np.stack((np.stack((u[c], u[c + 1], u[c + 1], u[c]), axis=1), np.stack((v[j], v[j], v[j + 1], v[j + 1]), axis=1)), axis=-1)
    i, k, q = p.reshape(-1, 3)[faces[2 * columns, [0, 1, 3]]]
    if np.cross(k - i, q - i) @ way[0] < 0.:
        faces, uv = faces[:, [0, 3, 2, 1]], uv[:, [0, 3, 2, 1]]
    piece = g.Piece(name, tile, p.reshape(-1, 3), faces, uv, dye.reshape(-1, 4), kind='hem')
    hold = skin.weigh(p[3])                                      # cloth, lip and lining go with the cuff, the hidden end with the arm
    weights = np.stack([skin.weigh(q) if k < 3 or k == n - 1 else hold for k, q in enumerate(p)])
    piece.w = weights.reshape(-1, weights.shape[-1])
    w.pieces.append(piece)
    print(f'CUFF RING {name}: mouth {1000. * start.min():.0f} to {1000. * start.max():.0f} mm, lip {1000. * lip.min():.0f} to '
          f'{1000. * lip.max():.0f} mm, lining {1000. * (lip - inner).min():.0f} to {1000. * (lip - inner).max():.0f} mm inside it, '
          f'{1000. * (inner - from_arm).min():.0f} mm off the arm at least', flush=True)

def unwind(w, name, at, rounds=60):
    """Open a sleeve along its underside once more. Where the arm's angle jumps to and fro, lay_sleeves() leaves the seam closed in
    places. The weave then folds over itself, with a star at each end of the fold. Here one line of edges opens it. No point moves.

    at: [x, y, z] on the sleeve in the bind pose.
    """
    piece, count = w.named(name)[0], len(w.shells[name]['v'])
    v, faces, uv = np.asarray(piece.v, 'd'), np.asarray(piece.faces), np.asarray(piece.uv, 'd').copy()
    mine = np.flatnonzero((faces[:, :3] < count).all(axis=1) & (faces[:, 3] < 0))
    tri, flat = faces[mine][:, :3], uv[mine][:, :3]
    corner = np.unique(np.concatenate((tri.reshape(-1, 1), flat.reshape(-1, 2).round(6)), axis=1), axis=0, return_inverse=True)[1].reshape(tri.shape)
    own = np.zeros(len(tri), bool)
    own[np.argmin(np.linalg.norm(v[tri].mean(axis=1) - at, axis=1))] = True
    while True:                                                 # the panel: what hangs together in the weave
        touch = np.zeros(corner.max() + 1, bool)
        touch[corner[own]] = True
        more = touch[corner].any(axis=1)
        if more.sum() == own.sum():
            break
        own = more
    tri, flat, mine = tri[own], flat[own], mine[own]
    a, b, c = v[tri].transpose(1, 0, 2)
    real = np.linalg.norm(np.cross(b - a, c - a), axis=1)

    def drawn(q):
        x, y, z = q.transpose(1, 0, 2)
        return (y - x)[:, 0] * (z - x)[:, 1] - (y - x)[:, 1] * (z - x)[:, 0]

    side = np.sign(drawn(flat).sum())
    ids, t = np.unique(tri, return_inverse=True)
    corner, angle, along = _open(v[ids], t.reshape(-1, 3))
    p = np.stack((side * angle * real.sum() / 2. / np.ptp(along) / (2. * np.pi), along), axis=1)
    if drawn(p[corner]).sum() * side < 0.:
        p[:, 0] *= -1.
    p = relax(p, corner, tri, v, np.full(len(tri), side), real, 1., real > 1e-9, np.ones(len(tri), bool), rounds, whole=True)

    def state(q):
        """Triangles face down, and square centimetres of cloth whose weave has less than half its size."""
        d = drawn(q) * side / np.maximum(real, 1e-12)
        return int((d < 0.).sum()), 5e3 * real[d < .5].sum()

    old, now = state(flat), state(p[corner])
    print(f'UNWIND {name}: {len(tri)} triangles, {old[0]} face down before, {now[0]} now, {old[1]:.0f} cm2 drawn out before, {now[1]:.0f} now', flush=True)
    if now[1] < old[1]:
        uv[mine[:, None], np.arange(3)[None]] = p[corner]
        uv[mine, 3] = p[corner[:, 2]]
        piece.uv = uv


def _open(x, t):
    """The corners of a tube's triangles once it is cut from end to end along its underside, with the angle round it and the way along it."""
    edge = np.sort(np.concatenate((t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]])), axis=1)
    edge, many = np.unique(edge, axis=0, return_counts=True)

    def joined(count, pairs):
        low = np.arange(count)
        while True:
            new, least = low.copy(), low[pairs].min(axis=1)
            np.minimum.at(new, pairs[:, 0], least)
            np.minimum.at(new, pairs[:, 1], least)
            if (new == low).all():
                return low
            low = new

    rim = edge[many == 1]
    loop, on = joined(len(x), rim), np.unique(rim)
    ends, size = np.unique(loop[on], return_counts=True)
    first, last = (on[loop[on] == k] for k in ends[np.argsort(-size)][:2])
    axis = x[last].mean(axis=0) - x[first].mean(axis=0)
    axis /= np.linalg.norm(axis)
    r = x - x[first].mean(axis=0)
    along = r @ axis
    r -= along[:, None] * axis
    stations = np.linspace(along.min(), along.max(), 12)        # the middle of the sleeve, which is bent
    middle = np.array([r[abs(along - k) < .04].mean(axis=0) for k in stations])
    r -= np.stack([np.interp(along, stations, middle[:, k]) for k in range(3)], axis=1)
    down = np.array((0., 0., -1.)) + axis[2] * axis
    down /= np.linalg.norm(down)
    turn = np.arctan2(r @ np.cross(axis, down), r @ down)       # 0 on the underside

    # The cut: the shortest way between both ends that keeps to the underside.
    cost = np.linalg.norm(x[edge[:, 0]] - x[edge[:, 1]], axis=1) * (1. + 20. * abs(turn[edge]).max(axis=1) ** 2)
    near = {}
    for (a, b), far in zip(edge.tolist(), cost.tolist()):
        near.setdefault(a, []).append((b, far))
        near.setdefault(b, []).append((a, far))
    best, back, goal = {a: 0. for a in first.tolist()}, {}, set(last.tolist())
    heap = [(0., a) for a in first.tolist()]
    while True:
        way, a = heapq.heappop(heap)
        if a in goal:
            break
        for b, far in near[a] if way <= best[a] else ():
            if way + far < best.get(b, np.inf):
                best[b], back[b] = way + far, a
                heapq.heappush(heap, (way + far, b))
    cut = set()
    while a in back:
        cut.add((min(a, back[a]), max(a, back[a])))
        a = back[a]

    # Corners of two triangles are one point of the cloth where they share an edge that is not cut.
    across, pairs = {}, []
    for f, face in enumerate(t.tolist()):
        for k in range(3):
            j = (k + 1) % 3
            a, b, one, two = face[k], face[j], 3 * f + k, 3 * f + j
            if a > b:
                a, b, one, two = b, a, two, one
            if (a, b) in cut:
                continue
            if (a, b) in across:
                pairs += zip(across[a, b], (one, two))
            across[a, b] = one, two
    _, first, corner = np.unique(joined(t.size, np.array(pairs)), return_index=True, return_inverse=True)
    of, corner = t.reshape(-1)[first], corner.reshape(-1, 3)
    angle = np.full(len(of), np.nan)                            # it runs on from one point to the next, never over the cut
    angle[0] = turn[of[0]]
    edge = np.concatenate((corner[:, [0, 1]], corner[:, [1, 2]], corner[:, [2, 0]]))
    edge = np.concatenate((edge, edge[:, ::-1]))
    while np.isnan(angle).any():
        a, b = edge[~np.isnan(angle[edge[:, 0]]) & np.isnan(angle[edge[:, 1]])].T
        angle[b] = angle[a] + (turn[of[b]] - turn[of[a]] + np.pi) % (2. * np.pi) - np.pi
    return corner, angle, along[of]


OWN = {'unwind': unwind, 'cuff_ring': cuff_ring, 'lay_sleeves': lay_sleeves, 'even_weave': partial(even_weave, whole=True), 'sleeve_rim': sleeve_rim, 'pulled': pulled, 'order': order}
