"""Steps that keep layers in order: hair over a collar, panel tops under a sash, leaves beside a sleeve.

They run like every other row of "garments" in costume.json.
"""
import bpy
import numpy as np

import core
import garment as g
import strip


def _mean(e, count, a):
    return np.stack([np.bincount(e[:, 0], a[e[:, 1], k], len(a)) + np.bincount(e[:, 1], a[e[:, 0], k], len(a)) for k in range(3)], axis=1) / count


def _painted(w):
    """How much of the skin mask's skin and hair every point of the sculpt has."""
    mesh = w.ctx.body.data
    image = bpy.data.images.load(str(core.map_path(w.p, 'MSK')), check_existing=True)
    wide, high = image.size
    pixels = np.empty(wide * high * 4, 'f')
    image.pixels.foreach_get(pixels)
    pixels = pixels.reshape(high, wide, 4)
    uv, corner = np.empty(2 * len(mesh.loops), 'f'), np.empty(len(mesh.loops), 'i')
    mesh.uv_layers['UVMap'].uv.foreach_get('vector', uv)
    mesh.loops.foreach_get('vertex_index', corner)
    x, y = (np.clip((uv.reshape(-1, 2) % 1.).T * [[wide], [high]], 0, [[wide - 1], [high - 1]])).astype(int)
    slot, count = np.empty(len(mesh.polygons), 'i'), np.empty(len(mesh.polygons), 'i')
    mesh.polygons.foreach_get('material_index', slot)
    mesh.polygons.foreach_get('loop_total', count)
    on_body = np.repeat(slot, count) == 0
    count = np.maximum(np.bincount(corner[on_body], minlength=len(w.body.v)), 1)
    return [np.bincount(corner[on_body], pixels[y[on_body], x[on_body], k], len(w.body.v)) / count for k in (0, 2)]


def hair_off(w, below, grow=3, passes=400, sink=.012):
    """Cut the next clothes as if the long hair were not there: close the sculpt over its foot. The mesh itself stays.

    below: height under which the hair is set aside. sink: how much deeper the cloth lies under the hair, softly towards its
    edge. New cloth is about 8 mm thicker than the sculpted one, and without this it would bury half of the hair.
    """
    b = w.body
    skin, hair = _painted(w)
    e, free = g.edges_of(b.tri), (hair > .4) & (b.v[:, 2] < below)
    w.bare = (skin > .3) | b.head
    w.hair, w.kept = free.copy(), b.gone.copy()
    for _ in range(grow):
        free[e[free[e].any(axis=1)]] = True
    free &= b.v[:, 2] < below + .02
    w.foot = free.copy()
    near = e[free[e].any(axis=1)]
    count = np.maximum(np.bincount(near.ravel(), minlength=len(b.v)), 1)[:, None]
    w.combed, v = b.v, b.v.copy()
    for _ in range(passes):
        v[free] = _mean(near, count, v)[free]
    soft, beside = free.astype('d'), np.maximum(np.bincount(e.ravel(), minlength=len(v)), 1)
    for _ in range(10):
        soft = .5 * soft + .5 * (np.bincount(e[:, 0], soft[e[:, 1]], len(v)) + np.bincount(e[:, 1], soft[e[:, 0]], len(v))) / beside
    v -= b.vertex_normals(v, b.tri) * (sink * soft * (b.v[:, 2] < below + .03))[:, None]
    b.v = v
    b.trees.clear()
    print(f'HAIR OFF {int(free.sum())} points set aside, up to {np.linalg.norm(v - w.combed, axis=1).max() * 1000:.0f} mm', flush=True)


def hair_on(w, over, flat=.007, rim=.045, sewn=.014):
    """Put the hair back on the new clothes. The old cloth round its foot goes, or its edge would show beside the hair.

    over: the garment it falls on. flat: clay of the hair that rises less than this over it goes too, for it would lie there
    as a black web. rim: how far behind the edge of the garment the old surface stays, because one can look in there.
    sewn: how far from the edge a sewn collar covers old cloth, so that it may stay.
    """
    b = w.body
    sunk = np.linalg.norm(b.v - w.combed, axis=1) > .001
    b.v = w.combed
    b.trees.clear()
    whole = w.hair[b.tri].all(axis=1)
    b.gone[whole] = w.kept[whole]
    made = w.shells[over]
    edge = made['v'][np.concatenate(made['loops'])]
    rows = np.flatnonzero(sunk | w.foot | w.hair)
    co, n, _, d = made['skin'].nearest(b.v[rows])
    beside, height, seen = np.ones(len(b.v), bool), np.zeros(len(b.v)), np.zeros(len(b.v), bool)
    beside[rows], height[rows] = np.linalg.norm(b.v[rows] - co - n * d[:, None], axis=1) >= .003, d
    # Behind the edge at the neck one looks in from above, as far as the collar stands off. What lies there is not hidden.
    seen[rows] = [q < -.0005 and np.linalg.norm(edge - p, axis=1).min() < rim for p, q in zip(co, d)]
    seen &= ~beside

    def lies(rows, low, high):
        """Which of these points lie on or in the garment, not beside its edge, where a neck comes out of it."""
        out = np.zeros(len(b.v), bool)
        out[rows] = ~beside[rows] & (height[rows] > low) & (height[rows] < high)
        return out

    # Old cloth beside the foot of the hair, where the garment went deeper as well. Skin never goes: that would be a hole in the neck.
    old = lies(np.flatnonzero((sunk | w.foot) & ~w.hair & ~w.bare), -.03, .03)
    # Close to the edge the sewn collar covers it. Without it one would look into the garment beside the collar.
    close = np.flatnonzero(old)
    old[close] = [np.linalg.norm(edge - p, axis=1).min() > sewn or h > .010 for p, h in zip(b.v[close], height[close])]
    b.gone |= old[b.tri].any(axis=1) & ~w.bare[b.tri].any(axis=1) & ~whole
    low = np.flatnonzero(w.hair & w.foot)
    web = lies(low, -.03, flat)
    b.gone |= web[b.tri].all(axis=1)
    # The clothes were cut over the sculpt without hair. So the seam between hair and neck went as well, and the inside of the collar.
    mixed = w.hair[b.tri].any(axis=1) & (beside | seen | w.hair & (height >= flat))[b.tri].all(axis=1)
    back = (mixed | seen[b.tri].all(axis=1)) & (sunk | w.foot | w.hair)[b.tri].any(axis=1) & b.gone & ~w.kept
    b.gone[back] = False
    print(f'HAIR ON {over}: {int(back.sum())} triangles behind its edge and along the hair stay', flush=True)
    print(f'HAIR ON {over}: {int(old.sum())} points of old cloth beside it and {int(web.sum())} of {len(low)} points of flat clay went', flush=True)


def under_sash(w, name, sash, gap=.002, soft=.006, reach=.016):
    """Keep the tops of finished panels inside the sash that holds them. They sink under it and move with it.

    name: the panels. The sash turns half with the chest and half with the hips. A panel that turns with the hips alone comes
    out through its lower edge.
    """
    b, band = w.body, w.named(sash)[0]
    rows, cols, _ = band.notes['ring']
    count = rows * cols
    face, near, table = band.v[:count], band.near[:count], g.dense(band.w)[:count]
    q = g.grid_faces(rows, cols, closed=True)
    tri = np.concatenate((q[:, :3], q[:, [0, 2, 3]]))
    middle = w.spine(near[:, 2])
    tri = tri if g.dot(b.vertex_normals(near, tri), near - middle).sum() > 0. else tri[:, ::-1]
    skin = g.Skin(near, tri, table)
    grid = near.reshape(rows, cols, 3)
    rims = np.concatenate([g.lerp(r, np.roll(r, -1, axis=0), t) for r in (grid[0], grid[-1]) for t in np.arange(6) / 6.])
    for piece in w.named(name):
        co, n, _, d = skin.nearest(piece.v)
        covered = (np.linalg.norm(piece.v - co - n * d[:, None], axis=1) < .004) & (abs(d) < reach)
        edge = np.full(len(piece.v), 0.)
        edge[covered] = [np.linalg.norm(rims - p, axis=1).min() for p in co[covered]]
        # What stands far out is no top that slipped, but a fold. Moving it alone would leave a notch.
        sink = np.clip(d + .001 + gap, 0., reach) * covered * g.step(-soft, soft, edge) * g.step(reach, .55 * reach, d)
        piece.v = piece.v - n * sink[:, None]
        k = (g.step(0., .018, edge) * covered)[:, None]
        piece.w = g.lerp(g.dense(piece.w), skin.weigh(piece.v), k)
        print(f'UNDER {sash}: {piece.name} {int(covered.sum())} points, sunk by at most {1000. * sink.max():.1f} mm', flush=True)


def bend_clear(w, group, on, pose='stance', gap=.008, reach=.05):
    """Bend leaves and stalks of a prop out of a garment they would come through in a pose. Every leaf turns from its foot.

    group: a slot or a piece of the old equipment. on: the garment, one that shell() made.
    """
    b, gear, made = w.body, w.ctx.gear, w.shells[on]
    v, table, tri = core.vertices(gear), g.weights_of(gear, b.names), strip.triangles(gear.data)
    pick = strip.pick(w.ctx, [group])
    if not pick.any():
        raise ValueError(f'{w.p.i:02d} has no equipment {group}')
    label = strip.islands(len(v), tri)
    skin = g.Skin(b.move(made['v'], made['w'], pose), made['tri'])
    x, bent, most = b.move(v, table, pose), 0, 0.
    for k in np.unique(label[pick]):
        rows = np.flatnonzero(label == k)
        p = x[rows]
        foot = p[np.argmin(p[:, 2])]
        k = g.step(0., 1., np.linalg.norm(p - foot, axis=1) / np.linalg.norm(p - foot, axis=1).max())[:, None]
        for _ in range(12):
            _, n, _, d = skin.nearest(p)
            deep = np.where(d > -reach, gap - d, 0.)
            worst = int(np.argmax(deep * (k[:, 0] > .05)))
            if deep[worst] <= .0005:
                break
            p = p + k * n[worst] * deep[worst] / max(k[worst, 0], .3)
        far = np.linalg.norm(p - x[rows], axis=1).max()
        if far > .0005:
            bent, most = bent + 1, max(most, far)
            x[rows] = p
    v = b.unpose(x, table, pose)
    gear.data.vertices.foreach_set('co', v.astype('f').ravel())
    gear.data.update()
    print(f'BEND {group}: {bent} pieces turned aside, by at most {1000. * most:.0f} mm', flush=True)


def dust(w, name, colour='6E6452', low=.2, high=.48, much=.7, seed=71):
    """Dry road dust in the dye of finished pieces, thick at one height and gone at another. The cloth keeps its own fading.

    low, high: where it is thickest and where it ends, in metres above the ground. much: how much of the dye it hides at most.
    It climbs unevenly and settles in the hollows of the weave, so no line shows.
    """
    for piece in w.named(name):
        v = piece.v
        shore = (high - low) * .28 * g.fbm(v * [1., 1., .6], .07, seed, 2)
        k = g.step(high, low, v[:, 2] + shore) * (.75 + .35 * g.noise(v, .018, seed + 1))
        piece.dye[:, :3] = g.lerp(piece.dye[:, :3], g.linear(colour)[None], np.clip(much * k, 0., 1.)[:, None])


def level_hem(w, name, much=1., sides=1.):
    """Cloth is as long behind as in front. A skirt that swings out behind has its hem higher there, and a lifted heel stays free.

    name: a skirt in one ring, its borders and bands go along. The line in front keeps its length. much: how much of the
    difference is taken, more than 1 lifts the hem further. sides: how much of it at the sides.
    """
    base = next(q for q in w.pieces if q.name == name)
    rows, cols, _ = base.notes['ring'] if 'ring' in base.notes else base.notes['grid']
    grid = base.near[:rows * cols].reshape(rows, cols, 3)
    middle = np.median(grid[0, :, :2], axis=0)
    far = np.linalg.norm(grid[..., :2] - middle, axis=2)
    way = np.arctan2(grid[-1, :, 0] - middle[0], middle[1] - grid[-1, :, 1])            # 0 in front
    order, turn = np.argsort(way), np.sort(way)
    at = np.linspace(-np.pi, np.pi, 73)[:-1]
    even = lambda a: np.stack([np.interp(at, turn, r[order], period=2. * np.pi) for r in a])
    soft = lambda a: np.mean([np.roll(a, k, axis=-1) for k in range(-4, 5)], axis=0)          # folds do not count
    out, high = soft(even(far)), even(grid[..., 2])
    long = np.hypot(np.diff(out, axis=0), np.diff(high, axis=0)).sum(axis=0)
    ahead = long[abs(at) < .6].mean()
    share = soft(1. + much * (np.clip(ahead / long, .8, 1.) - 1.) * g.lerp(sides, 1., g.step(1.4, 2.7, abs(at))))
    top = high[0]

    def lift(p):
        a = np.arctan2(p[:, 0] - middle[0], middle[1] - p[:, 1])
        k, t = (np.interp(a, at, q, period=2. * np.pi) for q in (share, top))
        return np.c_[np.zeros((len(p), 2)), np.maximum(t - p[:, 2], 0.) * (1. - k)]

    # What is made later lies on the lifted skirt.
    b, flat = w.body, grid.reshape(-1, 3).copy()
    b.layers = [(q[0] + lift(q[0]), *q[1:]) if len(q[0]) == len(flat) and abs(q[0] - flat).max() < 1e-4 else q for q in b.layers]
    b.trees.clear()
    for piece in w.pieces:
        if piece.name == name or piece.name.startswith(name + ' '):
            move = lift(piece.near if piece.near is not None else piece.v)
            piece.v = piece.v + move
            if piece.near is not None:
                piece.near = piece.near + move
    print(f'LEVEL HEM {name}: behind {1000. * ((1. - share) * (high[0] - high[-1]))[abs(at) > 2.6].mean():.0f} mm higher', flush=True)


def sleeve_band(w, name, sleeve, on, colour, trim=None, tile='Silk', wide=.046, lift=.0032, columns=64, rows=9, pose='stance', seed=61):
    """A sewn band round the joint of a hanging sleeve and the short sleeve it is sewn to, as robes with set-on sleeves have.

    sleeve: the hanging one, on: the garment it is sewn to. The band lies in the plane of the seam, half on either part, over
    whatever stands out there in the pose. It moves with the seam. trim: colour of a narrow woven line near both its edges.
    """
    import costume_robe
    b = w.body
    arm, robe = (next(q for q in w.pieces if q.name == n) for n in (sleeve, on))
    around = arm.notes['ring'][1]
    table = g.dense(arm.w)
    seam, seam_w = b.move(arm.v[:around], table[:around], pose), table[:around]
    middle = seam.mean(axis=0)
    along = np.linalg.svd(seam - middle)[2][2]
    further = b.move(arm.v[4 * around:5 * around], table[4 * around:5 * around], pose).mean(axis=0) - middle
    along = along * (1. if along @ further > 0. else -1.)
    up = g.unit(np.array([0., 0., 1.]) - along * along[2])
    side = np.cross(along, up)

    def near(piece, rows_):
        """The part of a garment round the joint, in the pose. The flank and what hangs further down stay out."""
        ids = np.asarray(piece.faces)
        tri = np.concatenate((ids[:, :3], ids[ids[:, 3] >= 0][:, [0, 2, 3]]))
        x = b.move(piece.v, g.dense(piece.w), pose)
        far = np.array([np.linalg.norm(seam - q, axis=1).min() for q in x])
        use = far < 1.1 * wide
        if rows_:
            use &= np.arange(len(x)) % (rows_ * around) < 7 * around
        return x, tri[use[tri].all(axis=1)]

    (x, t), (y, r) = near(robe, 0), near(arm, arm.notes['ring'][0])
    skin = g.Skin(np.concatenate((x, y)), np.concatenate((t, r + len(x))))
    turn, at = np.linspace(-np.pi, np.pi, columns, endpoint=False), np.linspace(-.5, .5, rows) * wide
    out = np.sin(turn)[:, None] * side + np.cos(turn)[:, None] * up
    own = np.arctan2((seam - middle) @ side, (seam - middle) @ up)
    order = np.argsort(own)
    base = np.interp(turn, own[order], np.linalg.norm(seam - middle, axis=1)[order], period=2. * np.pi)
    reach = 1.35 * base.max()
    start = middle + at[:, None, None] * along + reach * out[None]
    hit, _ = skin.ray(start.reshape(-1, 3), np.tile(-out, (rows, 1)), reach)
    far = np.linalg.norm(hit.reshape(rows, columns, 3) - (middle + at[:, None, None] * along), axis=2)
    # What stands far out is the hanging part. The band goes round the arm and holds that in.
    far = np.where(np.isfinite(far), np.minimum(far, base + .012), base)
    wrap = np.concatenate((far[:, -2:], far, far[:, :2]), axis=1)
    wrap = np.pad(wrap, ((1, 1), (0, 0)), 'edge')
    far = np.max([wrap[1 + j:rows + 1 + j, 2 + k:columns + 2 + k] for j in (-1, 0, 1) for k in (-1, 0, 1)], axis=0)
    for _ in range(6):
        far = .5 * far + .25 * (np.roll(far, 1, axis=1) + np.roll(far, -1, axis=1))
    far = far + lift + .0008 * np.cos(np.linspace(-np.pi, np.pi, rows))[:, None]
    p = middle + at[:, None, None] * along + far[..., None] * out[None]
    ring = np.stack([np.interp(turn, own[order], seam_w[order, k], period=2. * np.pi) for k in range(seam_w.shape[1])], axis=1)
    for _ in range(4):
        ring = .5 * ring + .25 * (np.roll(ring, 1, axis=0) + np.roll(ring, -1, axis=0))
    weights = np.repeat((ring / ring.sum(axis=1, keepdims=True))[None], rows, axis=0)
    made = [g.spread_ring(g.ring_sheet(name, tile, p, g.paint(p, colour, seed, mottle=.05), .0026, wear=.15, hem=.0005), weights)]
    if trim:
        for k, a in enumerate((.95, rows - 1.95)):
            made.append(costume_robe._ring_band(f'{name} line {k + 1}', 'Brocade', p, weights, a + np.linspace(-.42, .42, 3), .0022, trim, seed + k))
    for piece in made:
        piece.v = b.unpose(piece.v, g.dense(piece.w), pose)
        piece.near = piece.v.copy() if piece.near is not None else None
    w.add(*made)
    print(f'SLEEVE BAND {name}: {200. * np.pi * far.mean():.0f} cm round, stands {1000. * (far - base).max():.0f} mm off the seam at most', flush=True)


def round_belt(w, group, turn):
    """Move a belt prop round the body, before reseat() lays it on the clothes. group: a slot such as belt_l. turn: degrees
    towards the back.
    """
    gear = w.ctx.gear
    pick = strip.pick(w.ctx, [group + '/*'])
    if not pick.any():
        raise ValueError(f'{w.p.i:02d} has no equipment in {group}')
    v = core.vertices(gear)
    c = w.spine(v[pick, 2].mean())
    a = np.radians(turn) * (1. if v[pick, 0].mean() > c[0] else -1.)
    q = v[pick] - c
    v[pick] = c + np.stack((q[:, 0] * np.cos(a) - q[:, 1] * np.sin(a), q[:, 0] * np.sin(a) + q[:, 1] * np.cos(a), q[:, 2]), axis=1)
    gear.data.vertices.foreach_set('co', v.astype('f').ravel())
    gear.data.update()
    print(f'ROUND BELT {group}: {turn:.0f} degrees to the back, {1000. * np.linalg.norm(q[:, :2], axis=1).mean() * abs(a):.0f} mm', flush=True)


def keep_arms(w, start):
    """Leave the arms in their sleeves. The build takes away what lies deep under a garment, but into a wide cuff one looks
    further than that and would see where the skin ends.

    start: metres down the arm from the shoulder joint. What is there from here on stays.
    """
    from costume_robe import _along
    b, usual = w.body, w.body.conceal
    mine = np.zeros(len(b.v), bool)
    for side, sign in (('l', 1.), ('r', -1.)):
        mine |= (b.arm > .28) & (b.v[:, 0] * sign > 0.) & (_along(b, side, b.v)[0] > start)
    mine = mine[b.tri].all(axis=1)

    def conceal(*a, **k):
        there = ~b.gone & mine
        usual(*a, **k)
        back = there & b.gone
        b.gone[back] = False
        print(f'KEEP ARMS: {int(back.sum())} triangles stay in the sleeves', flush=True)

    b.conceal = conceal
