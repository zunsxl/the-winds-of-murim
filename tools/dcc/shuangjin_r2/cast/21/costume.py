"""The florist's jacket hangs straight from her shoulder blades to the sash. A step only she needs."""
import numpy as np

import core
import costume_rim
import garment as g

import strip

hang, soft_seams, unfold, fresh_weave = (getattr(core.hook(22, 'costume'), k) for k in ('hang', 'soft_seams', 'unfold', 'fresh_weave'))      # the attendant's robe is made the same way


def straight_back(w, low, blades, slack=.014, off=0.):
    """Let the next clothes hang straight from the shoulder blades to the sash. Call it between hair_off and hair_on.

    low: height of the sash, blades: height of the shoulder blades. slack: how far the cloth stands off at the sash.
    off: how far it stands off the back between the two, so that neither ribs nor blades show through it.
    """
    b = w.body
    v, c = b.v.copy(), w.spine(b.v[:, 2])
    back = (v[:, 1] > c[:, 1] + .02) & (b.arm < .45) & (v[:, 2] > low - .03) & (v[:, 2] < blades + .03)
    x, z = np.linspace(-.17, .17, 35), np.linspace(low - .02, blades + .02, 24)
    deep = np.full((len(z), len(x)), -1.)
    i, j = (np.clip(np.rint((q - g_[0]) / (g_[1] - g_[0])).astype(int), 0, len(g_) - 1) for q, g_ in ((v[back, 2], z), (v[back, 0], x)))
    np.maximum.at(deep, (i, j), v[back, 1])
    full = deep > -1.
    for row, seen in zip(deep, full):
        row[~seen] = np.interp(x[~seen], x[seen], row[seen]) if seen.any() else c[:, 1].mean()

    def bridge(line, at):
        """The upper hull of a line: a string laid over its hills."""
        keep = []
        for k in range(len(at)):
            while len(keep) > 1 and (line[keep[-1]] - line[keep[-2]]) * (at[k] - at[keep[-1]]) <= (line[k] - line[keep[-1]]) * (at[keep[-1]] - at[keep[-2]]):
                keep.pop()
            keep.append(k)
        return np.interp(at, at[keep], line[keep])

    goal = deep + slack * g.step(blades, low, z)[:, None] * g.step(.17, .10, np.abs(x))[None]
    goal = np.array([bridge(row, x) for row in goal])
    goal = np.array([bridge(col, z) for col in goal.T]).T
    goal = goal + off * (g.step(low, low + .05, z) * g.step(blades + .03, blades - .04, z))[:, None]
    push = (goal - deep) * g.step(.17, .12, np.abs(x))[None]
    fz, fx = np.interp(v[:, 2], z, np.arange(len(z))), np.interp(v[:, 0], x, np.arange(len(x)))
    i, j = np.minimum(fz.astype(int), len(z) - 2), np.minimum(fx.astype(int), len(x) - 2)
    a, d = fz - i, fx - j
    more = (push[i, j] * (1 - d) + push[i, j + 1] * d) * (1 - a) + (push[i + 1, j] * (1 - d) + push[i + 1, j + 1] * d) * a
    fade = g.step(low - .05, low - .01, v[:, 2]) * g.step(blades + .06, blades, v[:, 2]) * g.step(.01, .05, v[:, 1] - c[:, 1]) * g.step(.5, .25, b.arm)
    v[:, 1] += more * fade
    b.v = v
    b.trees.clear()
    print(f'BACK hangs up to {(more * fade).max() * 1000:.0f} mm off the hollow', flush=True)


def flatten(w, at, radius=.022, passes=90):
    """Smooth a scrap of sculpted cloth down to the skin round it. at: its place, radius: metres that the smoothing reaches."""
    b = w.body
    v = b.v.copy()
    k = g.step(radius, .55 * radius, np.linalg.norm(v - np.asarray(at, 'd'), axis=1))[:, None]
    e = g.edges_of(b.tri)
    e = e[(k[e] > 0.).any(axis=1)[:, 0]]
    count = np.maximum(np.bincount(e.ravel(), minlength=len(v)), 1)[:, None]
    for _ in range(passes):
        mean = np.stack([np.bincount(e[:, 0], v[e[:, 1], j], len(v)) + np.bincount(e[:, 1], v[e[:, 0], j], len(v)) for j in range(3)], axis=1) / count
        v += .5 * k * (mean - v)
    print(f'FLATTEN {np.round(at, 2).tolist()}: {int((k > 0.).sum())} points, moved by at most {1000. * np.linalg.norm(v - b.v, axis=1).max():.0f} mm', flush=True)
    b.reshape(v)


def drop_slivers(w, at, radius=.012, thin=.0003):
    """Take away triangles without a surface at some places of the old body. They stood on the torn web beside the braid and turned the light
    of their points over in the FBX file. The build comes to it last, when the points stand where they stay.

    at: the places, bind pose. radius: metres around them. thin: height in metres below which a triangle is a sliver.
    """
    b, at = w.body, np.asarray(at, 'd')
    usual = b.conceal

    def conceal(*a, **k):
        usual(*a, **k)
        face = np.flatnonzero((np.linalg.norm(b.v[:, None] - at, axis=2).min(axis=1) < radius)[b.tri].any(axis=1) & ~b.gone)
        p = b.v[b.tri[face]]
        long = np.linalg.norm(p - np.roll(p, 1, axis=1), axis=2).max(axis=1)
        high = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) / np.maximum(long, 1e-9)
        b.gone[face[high < thin]] = True
        print(f'DROP SLIVERS: {int((high < thin).sum())} of {len(face)} triangles went, heights in mm {np.round(1000. * np.sort(high)[:6], 2).tolist()}', flush=True)

    b.conceal = conceal


def raise_hem(w, name, much, start=70., full=140.):
    """Lift the hem of a skirt behind, evenly on both sides, so that a lifted heel stays free.

    much: metres at the back. It begins `start` degrees from the front and is whole at `full`. level_hem() measures the cloth
    instead, and made one side of these pleats 5 cm higher than the other.
    """
    b, base = w.body, next(q for q in w.pieces if q.name == name)
    rows, cols, _ = base.notes['ring']
    grid = base.near[:rows * cols].reshape(rows, cols, 3)
    c, top, low = np.median(grid[0, :, :2], axis=0), grid[0, :, 2].mean(), grid[-1, :, 2].mean()

    def lift(p):
        a = abs(np.degrees(np.arctan2(p[:, 0] - c[0], c[1] - p[:, 1])))
        return np.c_[np.zeros((len(p), 2)), much * g.step(start, full, a) * np.clip((top - p[:, 2]) / (top - low), 0., 1.1)]

    flat = grid.reshape(-1, 3).copy()
    b.layers = [(q[0] + lift(q[0]), *q[1:]) if len(q[0]) == len(flat) and abs(q[0] - flat).max() < 1e-4 else q for q in b.layers]
    b.trees.clear()
    for piece in w.pieces:
        if piece.name == name or piece.name.startswith(name + ' '):
            move = lift(piece.near if piece.near is not None else piece.v)
            piece.v = piece.v + move
            if piece.near is not None:
                piece.near = piece.near + move
    print(f'RAISE HEM {name}: {1000. * much:.0f} mm behind', flush=True)


def free_hem(w, name, back, lift, front):
    """Give the calves room in a full step. Spread the back from the knees down and the front only below the apron.

    The pleats, lining and turned edge share the same movement. All distances are in metres.
    """
    skirt = w.named(name)[0]
    y, z = skirt.near[:, 1:].T
    behind = g.step(.025, .145, y) * g.step(.65, .36, z)
    ahead = g.step(-.025, -.145, y) * g.step(.45, .28, z)
    move = np.c_[np.zeros(len(y)), back * behind - front * ahead, lift * behind]
    skirt.v += move
    skirt.near += move


def hug(w, name, leg, gap, reach=.05, whole=False):
    """Draw the upper end of a wrap in to the trouser leg inside it, all the way round, and out where the leg comes through.

    gap: from the leg to the middle of the cloth. reach: how far down this fades out, whole: not at all.
    """
    b, inside = w.body, next(q for q in w.pieces if q.name == leg)
    ids = np.asarray(inside.faces)
    skin = g.Skin(inside.v, np.concatenate((ids[:, :3], ids[ids[:, 3] >= 0][:, [0, 2, 3]])))
    base = next(q for q in w.pieces if q.name == name)
    top, most = base.near[:, 2].max(), 0.
    for piece in w.pieces:
        if piece.name != name and piece.name != name + ' cord':
            continue
        p = piece.near if piece.near is not None else piece.v
        k = np.ones(len(p)) if whole else g.step(top - reach, top - .25 * reach, p[:, 2])
        rows = np.flatnonzero(k > 0.)
        if not len(rows):
            continue
        around = inside.v[abs(inside.v[:, 2] - top + .02) < .03]
        c = np.r_[(around[:, :2].min(axis=0) + around[:, :2].max(axis=0)) / 2., 0.]
        off = (p[rows] - c) * [1., 1., 0.]
        r = np.linalg.norm(off, axis=1)
        way = off / r[:, None]
        hit, _ = skin.ray(c + p[rows] * [0., 0., 1.] + way * .2, -way, .2)
        far = np.linalg.norm((hit - c) * [1., 1., 0.], axis=1) + gap + (.0035 if piece.name != name else 0.)
        move = np.where(np.isfinite(far), far - r, 0.) * k[rows]
        most = max(most, abs(move).max())
        piece.v[rows] += way * move[:, None]
        if piece.near is not None and piece.near is not piece.v:
            piece.near[rows] += way * move[:, None]
    print(f'HUG {name}: by at most {1000. * most:.0f} mm', flush=True)


def slim_inside(w, low, high, much=.004, soft=.012):
    """Draw what the ankle wraps hide, trouser ends and skin, in between these heights. In a long stride specks came through."""
    b, v = w.body, w.body.v.copy()
    k = lambda z: much * g.step(low, low + soft, z) * g.step(high, high - soft, z)
    for tail in ('_l', '_r'):
        piece = next(q for q in w.pieces if q.name == 'Trouser leg' + tail)
        shin = np.flatnonzero((b.share('thigh', 'calf', 'foot', tail=tail) > .5) & (v[:, 2] > low - .01) & (v[:, 2] < high + .01))
        at = np.arange(low, high + .004, .008)
        rows = [v[shin][abs(v[shin, 2] - z) < .009, :2] for z in at]
        rows = [q if len(q) > 5 else piece.near[abs(piece.near[:, 2] - z) < .012, :2] for q, z in zip(rows, at)]
        middle = np.array([(q.min(axis=0) + q.max(axis=0)) / 2. if len(q) > 5 else [np.nan] * 2 for q in rows])
        good = np.isfinite(middle[:, 0])

        def inward(p):
            off = p[:, :2] - np.stack([np.interp(p[:, 2], at[good], middle[good, j]) for j in (0, 1)], axis=1)
            return np.c_[-off / np.maximum(np.linalg.norm(off, axis=1), 1e-6)[:, None] * k(p[:, 2])[:, None], np.zeros(len(p))]

        v[shin] += inward(v[shin])
        move = inward(piece.near)
        piece.v, piece.near = piece.v + move, piece.near + move
    print(f'SLIM INSIDE by {1000. * much:.0f} mm between {low} and {high}: {int((np.linalg.norm(v - b.v, axis=1) > .0005).sum())} points of the body', flush=True)
    b.reshape(v)


def hide_rim(w, on, box, reach=.022, deep=.004, far=.03, strip=None):
    """Let the open edge of sculpted hair end inside the clothes it lies on. It stood off them, and from the side one saw the cut.

    on: names of the garments below it. box: [[left, right], [front, back], [low, high]], bind pose, where the edge runs. reach: how much
    of the hair beside the edge bends in with it. deep: metres below the outer side of the cloth where the edge ends up. far: an edge that
    is further from the cloth than this stays. strip: colour of a narrow strip from the edge into the cloth where the edge belongs to
    head or neck, which no garment may move. The build comes to it last, when all hidden skin has gone and the edge is where it stays.
    """
    def close(b, t, edge, free, skin):
        held = edge[~free[edge].all(axis=1)]
        if len(held):
            _strip(w, on[0] + ' hair end', b, held, skin, deep, strip)

    costume_rim.hide(w, on, box, reach, deep, far, close if strip else None)


def _strip(w, name, b, edge, skin, deep, colour):
    """A strip from every one of these edges to below the outer side of the cloth, seen from both sides."""
    ends = np.unique(edge)
    top = b.v[ends]
    at, n, _, _ = skin.nearest(top)
    low, table = at - n * deep, np.concatenate((b.w[ends], skin.weigh(top)))
    out = g.unit((top - w.spine(top[:, 2])) * [1., 1., 0.])
    k, many = np.searchsorted(ends, edge), len(ends)
    face = np.stack((k[:, 0], k[:, 1], k[:, 1] + many, k[:, 0] + many), axis=1)
    v = np.concatenate((top, low))
    q = v[face]
    wrong = g.dot(np.cross(q[:, 1] - q[:, 0], q[:, 3] - q[:, 0]), out[k].mean(axis=1)) < 0.
    face[wrong] = face[wrong][:, [1, 0, 3, 2]]
    long = np.maximum(np.linalg.norm(q[:, 1] - q[:, 0], axis=1), .002)
    high = np.maximum(np.linalg.norm(q[:, 3] - q[:, 0], axis=1), .002)
    uv = np.stack((np.stack((0. * long, 0. * long), 1), np.stack((long, 0. * long), 1), np.stack((long, high), 1), np.stack((0. * long, high), 1)), axis=1)
    side = np.concatenate((out, out)) * .0002
    dye = np.tile(np.r_[g.linear(colour), 0.], (4 * many, 1))
    piece = g.Piece(name, 'Linen', np.concatenate((v + side, v - side)), np.concatenate((face, face[:, ::-1] + 2 * many)),
                    np.concatenate((uv, uv[:, ::-1])), dye, np.concatenate((table, table)), kind='trim')
    piece.near = piece.v.copy()
    w.add(piece)
    print(f'HAIR END: a strip along {len(edge)} edges, {1000. * high.min():.0f} to {1000. * high.max():.0f} mm high', flush=True)


def clear_scraps(w, on, rim=.03, arms=.10, deep=.014):
    """After hair_on(): drop what is left of the old jacket under the new one, and sink what has to stay in the sleeves. Beside the foot
    of the braid a strip of it stood over the new shoulder like a flap, and in the sleeves it came through as tears and specks.

    Hair and skin stay. rim: metres that stay along the edges. arms: metres down the arm from which the old sleeve stays, because one looks
    in there, see hang(). deep: metres it then lies below the new cloth at least.
    """
    from costume_robe import _along
    from costume_shell import _arm
    b, made = w.body, w.shells[on]
    co, _, _, off = made['skin'].nearest(b.v)
    sleeve = (b.arm > .28) & (_arm(w, b.v)[0] > arms)
    under = (off < .020) & (off > -.09) & ~w.hair & ~w.bare & ~b.head & ~sleeve
    edge = made['v'][np.concatenate(made['loops'])]
    under[under] = np.array([np.linalg.norm(edge - q, axis=1).min() for q in co[under]]) > rim
    old = under[b.tri].any(axis=1) & ~(w.bare | b.head)[b.tri].any(axis=1) & ~b.gone      # also where it hangs on the hair
    b.gone |= old
    v, moved = b.v.copy(), 0
    for side, sign in (('l', 1.), ('r', -1.)):
        mine = np.flatnonzero((b.arm > .28) & (b.v[:, 0] * sign > 0.) & ~w.bare & ~w.hair & ~b.head & (_arm(w, b.v)[0] > .5 * arms) & (off > -deep) & (off < .03))
        axis = _along(b, side, b.v[mine])[1]
        far = np.linalg.norm(b.v[mine] - axis, axis=1)
        v[mine] = axis + (b.v[mine] - axis) * (np.maximum(far - (off[mine] + deep), .6 * far) / np.maximum(far, 1e-9))[:, None]
        moved += len(mine)
    b.reshape(v)
    print(f'CLEAR SCRAPS {on}: {int(old.sum())} triangles of the old jacket went, {moved} points of its sleeves sunk', flush=True)


def heal(w, on, waist, places=(), radius=.020, least=.15, edge=.03, cuff=None, bent=None, rounds=400, turns=4, pose='stance'):
    """Lay the last small folds of a hung garment out anew, as a tight skin between the smooth cloth round them. unfold() could not free them,
    and its last sewing had turned some over again. The stitches keep their line: each goes on to the new cloth as one stiff piece.

    waist: height in the pose above which this is done on the trunk. places: [x, y, z, radius], bind pose, dents to be laid out as well. radius: metres
    round a turned face. least: as in unfold(). edge: metres from the edges in which cloth stays,
    cuff: the same at the ends of the sleeves, which are then healed at any height. bent: least on the sleeves, where a fold can cross itself without turning over.
    """
    from costume_shell import _arm
    robe = core.hook(22, 'costume')
    b, made = w.body, w.shells[on]
    v, tri = made['v'], made['tri']
    mean, table = robe._means(tri, len(v)), g.dense(made['w'])
    arm = _arm(w, v)[0]
    ends = [abs(np.median(arm[q] - made['ends'](v[q]))) < .04 for q in made['loops']]
    may = np.ones(len(v), bool)
    for q, end in zip(made['loops'], ends):
        may &= np.array([np.linalg.norm(v[q] - p, axis=1).min() for p in v]) > (cuff if end and cuff else edge)
    sleeve = (table @ b.reach)[tri].mean(axis=1) > .6
    limit = np.where(sleeve, bent or least, least)
    way = lambda q: g.unit(np.cross(q[tri[:, 1]] - q[tri[:, 0]], q[tri[:, 2]] - q[tri[:, 0]]))
    threads = [p for p in w.pieces if p.name.startswith(f'{on} seam')]
    lie = [b.move(p.v, g.dense(p.w), pose).reshape(-1, 4, 3) for p in threads]
    x = b.move(v, table, pose)
    y, free = x.copy(), np.zeros(len(v), bool)
    for *p, r in places:
        free |= np.linalg.norm(v - np.array(p), axis=1) < r

    def turned(q):
        s = q.copy()
        for _ in range(60):
            s += .6 * (mean(s) - s)
        return np.flatnonzero((g.dot(way(q), way(s)) < limit) & may[tri].any(axis=1) & (sleeve & (cuff is not None) | (q[tri].mean(axis=1)[:, 2] > waist)))

    first = len(turned(y))
    for turn in range(turns):
        bad = turned(y)
        if turn and not len(bad):
            break
        for p in y[tri[bad]].mean(axis=1):
            free |= np.linalg.norm(y - p, axis=1) < radius + .006 * turn
        free &= may
        for _ in range(rounds):
            y[free] = mean(y)[free]
    robe._follow(w, on, b.unpose(y, table, pose) - v)
    skin = g.Skin(y, tri, table)
    for piece, q in zip(threads, lie):
        middle = q.mean(axis=1)
        at, n, _, _ = skin.nearest(middle)
        ties = np.repeat(g.dense(skin.weigh(at)), 4, axis=0)
        piece.v, piece.w, piece.near = b.unpose((q + (at + n * .0011 - middle)[:, None]).reshape(-1, 3), ties, pose), ties, None
    print(f'HEAL {on}: {first} turned faces, {len(turned(y))} left, {int(free.sum())} points laid out anew, moved by at most {1000. * np.linalg.norm(y - x, axis=1).max():.0f} mm', flush=True)


def lean_leaves(w, group, on, basket, gap=.012, reach=.05, pose='stance'):
    """Lean the leaves of a prop that would stand in a sleeve out of it. Every leaf turns whole about its foot, so it keeps its length and its
    form, and by the smallest turn that brings all of it clear.

    group: the leaves. on: the garment, one that shell() made. basket: pieces they may not run into either. gap: metres of air to the cloth.
    """
    b, gear = w.body, w.ctx.gear
    v, table, tri = core.vertices(gear), g.weights_of(gear, b.names), strip.triangles(gear.data)
    x = b.move(v, table, pose)
    label = strip.islands(len(v), tri)
    cloth = g.Skin(b.move(w.shells[on]['v'], w.shells[on]['w'], pose), w.shells[on]['tri'])
    cane = g.Skin(x, tri[strip.pick(w.ctx, basket)[tri].all(axis=1)])

    def room(p, own):
        """Air round a leaf, between its corners too: to the cloth beyond what is asked, and to the basket above the foot."""
        q = np.concatenate((p, p[own].mean(axis=1), *(.5 * (p[own] + p[np.roll(own, 1, axis=1)])).transpose(1, 0, 2)))
        off = cloth.nearest(q)[3]
        far = np.linalg.norm(q - p[np.argmin(p[:, 2])], axis=1) > .04
        return np.where(off > -reach, off, reach).min() - gap, abs(cane.nearest(q[far])[3]).min()

    turned = []
    for k in np.unique(label[strip.pick(w.ctx, [group])]):
        rows = np.flatnonzero(label == k)
        own = np.searchsorted(rows, tri[label[tri[:, 0]] == k])
        p = x[rows]
        foot = p[np.argmin(p[:, 2])]
        air, cane_air = room(p, own)
        if air >= 0.:
            continue
        for much in np.radians(np.arange(3., 91., 3.)):
            tries = []
            for a in np.radians(np.arange(0., 360., 15.)):
                axis = np.array([np.cos(a), np.sin(a), 0.])
                d = p - foot
                q = foot + d * np.cos(much) + np.cross(axis, d) * np.sin(much) + np.outer(d @ axis, axis) * (1. - np.cos(much))
                one, two = room(q, own)
                tries.append((min(one, two - min(cane_air, .003)), a, q))
            best = max(tries, key=lambda t: t[0])
            if best[0] >= 0.:
                x[rows] = best[2]
                turned.append(np.degrees(much))
                break
        else:
            raise ValueError(f'{w.p.i:02d} leaf {k} of {group} finds no free place')
    gear.data.vertices.foreach_set('co', b.unpose(x, table, pose).astype('f').ravel())
    gear.data.update()
    print(f'LEAN {group}: {len(turned)} leaves turned by {[int(a) for a in turned]} degrees', flush=True)


def lean_flower(w, islands, to, degrees):
    """Lean one flower of a prop as a whole about the foot of its stalk, out of the way of an arm.

    islands: its pieces by their pinned numbers, the stalk first. to: [x, y], where it leans to, in the bind pose.
    """
    import pose_props
    gear = w.ctx.gear
    found, v = pose_props.find(w.ctx, islands), core.vertices(gear)
    stalk = v[found[islands[0]]]
    foot, much = stalk[np.argmin(stalk[:, 2])], np.radians(degrees)
    axis = g.unit(np.array([-to[1], to[0], 0.]))
    rows = np.concatenate([found[k] for k in islands])
    d = v[rows] - foot
    v[rows] = foot + d * np.cos(much) + np.cross(axis, d) * np.sin(much) + np.outer(d @ axis, axis) * (1. - np.cos(much))
    gear.data.vertices.foreach_set('co', v.astype('f').ravel())
    gear.data.update()
    print(f'LEAN FLOWER: {len(rows)} points about {foot.round(3).tolist()}, by at most {1000. * np.linalg.norm(v[rows] - foot - d, axis=1).max():.0f} mm', flush=True)


def bring_back(w, places, radius):
    """Close a cut beside the foot of a braid: hair_on() took away a few faces of the neck too many there, and one looked into it.
    places: [x, y, z] in the bind pose. radius: metres round each of them."""
    b = w.body
    middle = b.v[b.tri].mean(axis=1)
    mine = np.min([np.linalg.norm(middle - np.asarray(q), axis=1) for q in places], axis=0) < radius
    print(f'BRING BACK: {int((mine & b.gone).sum())} triangles', flush=True)
    b.gone[mine] = False


OWN = {'hang': hang, 'soft_seams': soft_seams, 'unfold': unfold, 'fresh_weave': fresh_weave, 'clear_scraps': clear_scraps, 'heal': heal, 'lean_leaves': lean_leaves, 'lean_flower': lean_flower, 'bring_back': bring_back, 'straight_back': straight_back, 'flatten': flatten, 'drop_slivers': drop_slivers, 'raise_hem': raise_hem, 'free_hem': free_hem, 'hug': hug, 'slim_inside': slim_inside, 'hide_rim': hide_rim}
