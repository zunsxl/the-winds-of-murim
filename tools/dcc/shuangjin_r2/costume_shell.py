"""Dressing steps for fitted garments: vests, jackets and half sleeves cut from the smoothed body.

shell() wraps the body in a closed form without its old relief and cuts it along
clean lines. Its edges are turned under. facing() lays a separate
band of cloth along those edges.
"""
import bpy
import numpy as np

import costume_quilt
import garment as g
import strip


def _coarse(v, tri, ratio):
    """Fewer triangles with the same shape, from Blender's edge collapse."""
    mesh = bpy.data.meshes.new('Shell')
    mesh.from_pydata(v.tolist(), [], tri.tolist())
    obj = bpy.data.objects.new('Shell', mesh)
    bpy.context.scene.collection.objects.link(obj)
    mod = obj.modifiers.new('Decimate', 'DECIMATE')
    mod.ratio = ratio
    mod.use_collapse_triangulate = True
    done = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    out = np.empty(3 * len(done.vertices), 'f')
    done.vertices.foreach_get('co', out)
    done.calc_loop_triangles()
    f = np.empty(3 * len(done.loop_triangles), 'i')
    done.loop_triangles.foreach_get('vertices', f)
    bpy.data.objects.remove(obj)
    bpy.data.meshes.remove(mesh)
    return out.reshape(-1, 3).astype('d'), f.reshape(-1, 3)


def _clip(v, tri, f):
    """Keep the part of a mesh where f is positive, with new points on the line f = 0."""
    v, f = v.copy(), f.copy()
    e = g.edges_of(tri)
    cross = (f[e[:, 0]] > 0.) != (f[e[:, 1]] > 0.)
    moved = np.zeros(len(v), bool)
    for a, b in e[cross]:
        t = f[a] / (f[a] - f[b]) if f[a] != f[b] else 0.
        k, other, t = (a, b, t) if t < .5 else (b, a, 1. - t)
        # Slide a close point onto the line instead of cutting a sliver.
        if t < .3 and not moved[k] and not moved[other]:
            v[k] += (v[other] - v[k]) * t
            f[k], moved[k] = 0., True
    f[np.abs(f) < 1e-7] = 0.
    points, made, out = [*v], {}, []

    def cut(a, b):
        key = min(a, b), max(a, b)
        if key not in made:
            t = f[key[0]] / (f[key[0]] - f[key[1]])
            points.append(v[key[0]] + (v[key[1]] - v[key[0]]) * t)
            made[key] = len(points) - 1
        return made[key]

    sign = np.sign(f)
    whole = (sign[tri] >= 0).all(axis=1) & (sign[tri] > 0).any(axis=1)
    out += tri[whole].tolist()
    for t in tri[~whole & (sign[tri] > 0).any(axis=1)]:
        poly = []
        for k in range(3):
            a, b = t[k], t[(k + 1) % 3]
            if sign[a] >= 0:
                poly.append(int(a))
            if sign[a] * sign[b] < 0:
                poly.append(cut(int(a), int(b)))
        out += [(poly[0], poly[k], poly[k + 1]) for k in range(1, len(poly) - 1)]
    points, out = np.array(points), np.array(out)
    ids, out = np.unique(out, return_inverse=True)
    return points[ids], out.reshape(-1, 3)


def loops_of(tri):
    """Closed border loops, longest first, in the direction of the faces."""
    e = np.concatenate((tri[:, :2], tri[:, 1:], tri[:, [2, 0]]))
    code = np.sort(e, axis=1) @ [1, 1 << 32]
    _, first, count = np.unique(code, return_index=True, return_counts=True)
    after = {}
    for a, b in e[first[count == 1]]:
        after.setdefault(int(a), []).append(int(b))
    out = []
    while after:
        a = start = next(iter(after))
        loop = [a]
        while True:
            b = after[a].pop()
            if not after[a]:
                del after[a]
            if b == start or b not in after:
                break
            loop.append(b)
            a = b
        out.append(np.array(loop))
    return sorted(out, key=len, reverse=True)


def _armholes(w, v, tri, label):
    """The points along both armhole seams, in order round the arm."""
    e = np.concatenate((tri[:, :2], tri[:, 1:], tri[:, ::2]))
    own = np.tile(np.isin(label, (1, 2)), 3)
    code = np.sort(e, axis=1) @ np.array([1, 1 << 32])
    order = np.argsort(code, kind='stable')
    pair = np.flatnonzero(code[order][1:] == code[order][:-1])
    seam = np.unique(e[order][pair][own[order][pair] != own[order][pair + 1]])
    _, turn, _ = _arm(w, v)
    return [side[np.argsort(turn[side])] for side in (seam[v[seam, 0] < 0.], seam[v[seam, 0] > 0.]) if len(side) > 12]


def _creased(w, v, pitch, seed):
    """Folds of a loose sleeve: height from 0 in the valley to 1, and how strong they are at each point.

    They wind round the arm, run into each other and pile up above the elbow. pitch: their distance, or the keys of
    _bent_folds() for a sleeve that also shows where the arm bends.
    """
    if isinstance(pitch, dict):
        return _bent_folds(w, v, seed, **pitch)
    s, turn, _ = _arm(w, v)
    wave = np.abs(np.sin(np.pi * (s / pitch + .60 * np.sin(turn + 1.9) + 1.1 * g.noise(v, .10, seed + 3)))) ** .55
    return wave, g.step(.05, .13, s) * g.lerp(.5, 1.1, g.step(.10, .26, s)) * (.75 + .5 * g.noise(v, .07, seed + 4))


def _bent_folds(w, v, seed, pitch=.060, base=.35, elbow=0, crook=.034, outside=.12, armpit=0, cuff=None, waist=None):
    """_creased() with folds where an arm bends. They need room: over a thick sculpted sleeve they come out flat.

    base: strength of the slanting folds along the whole sleeve. elbow: number of folds round the crook of the elbow.
    crook: their distance there. outside: their strength at the point of the elbow, seen on a bent arm from behind.
    armpit: folds that fan out from under the arm over chest, back and sleeve. On a close-fitting back they read as ribs.
    cuff: [end of the sleeve in metres along the arm, number of gathers above it]. waist: [height of the sash, number of
    upright folds round the body above it, how high they reach].
    """
    b, sign = w.body, np.where(v[:, 0] > 0., 1., -1.)
    s, turn, _ = _arm(w, v)
    wave, much = _creased(w, v, pitch, seed)
    folds = [(wave, much * base)]
    inner = np.sin(turn) * sign                              # 1 in the crook, -1 at the point of the elbow
    bend, pit = np.empty(len(v)), np.empty((len(v), 3))
    for tail, k in (('_l', 1.), ('_r', -1.)):
        a, e, h = (b.joint(n + tail) for n in ('upperarm', 'lowerarm', 'hand'))
        bend[sign == k] = (e - a) @ g.unit(h - a)
        pit[sign == k] = a + (-.025 * k, 0., -.085)
    if elbow:
        # Close together in the crook, apart and flat at the point of the elbow, where the cloth is tight.
        t = (s - bend) / (crook * (1. + .9 * (1. - inner) / 2.)) + .35 * g.noise(v, .09, seed + 11) + .18 * np.sin(2. * turn + seed)
        folds.append((np.abs(np.cos(np.pi * t)) ** .75, g.step(elbow / 2. + .35, elbow / 2. - .35, np.abs(t))
                      * g.lerp(outside, 1.1, g.step(-.55, .45, inner)) * (.8 + .35 * g.noise(v, .06, seed + 12))))
    if armpit:
        d = v - pit
        far, fan = np.hypot(d[:, 0], d[:, 2]), np.arctan2(d[:, 2], d[:, 0] * sign)
        folds.append((np.abs(np.sin(armpit * fan + .8 * g.noise(v, .08, seed + 13) + (d[:, 1] > 0.) * .7)) ** .75,
                      .75 * g.step(.015, .050, far) * g.step(.185, .070, far) * (.8 + .35 * g.noise(v, .07, seed + 14))))
    if cuff:
        end, count = cuff
        folds.append((np.abs(np.cos(count * turn / 2. + 1.1 * g.noise(v, .06, seed + 15))) ** .8,
                      .55 * g.step(.105, .020, end - s) * g.step(.03, .08, s) * (.75 + .4 * g.noise(v, .05, seed + 16))))
    if waist:
        # Cloth tucked into a sash hangs in a few long, soft, upright folds, deepest above it.
        z, count, high = waist
        c = w.spine(v[:, 2])
        way = np.arctan2(v[:, 0] - c[:, 0], -(v[:, 1] - c[:, 1]))
        arm = b.tree(b.sound()).weigh(v) @ b.reach
        folds.append((.5 + .5 * np.cos(count * way + 1.1 * g.noise(v * [1., 1., .35], .10, seed + 17)),
                      .60 * g.step(z + high, z + .35 * high, v[:, 2]) * g.step(.45, .20, arm) * (.8 + .3 * g.noise(v * [1., 1., .3], .09, seed + 18))))
    much = np.maximum(sum(np.maximum(a, 0.) for _, a in folds), 1e-6)
    return sum(h * np.maximum(a, 0.) for h, a in folds) / much, much


def _average(v, tri):
    """The middle of the neighbours of every point."""
    e = g.edges_of(tri)
    count = np.maximum(np.bincount(e.ravel(), minlength=len(v)), 1)[:, None]
    return np.stack([np.bincount(e[:, 0], v[e[:, 1], k], len(v)) + np.bincount(e[:, 1], v[e[:, 0], k], len(v))
                     for k in range(3)], axis=1) / count


def _ease(b, v, tri, most=48., passes=16):
    """Relax the few points where the surface turns so sharply that an engine would shade it as shards."""
    e = g.edges_of(tri)
    for _ in range(passes):
        n = b.vertex_normals(v, tri)
        sharp = e[g.dot(n[e[:, 0]], n[e[:, 1]]) < np.cos(np.radians(most))]
        if not len(sharp):
            break
        near = np.zeros(len(v), bool)
        near[sharp] = True
        near[e[near[e].any(axis=1)]] = True
        v = np.where(near[:, None], .5 * v + .5 * _average(v, tri), v)
    return v


def _calm(b, v, x, tri, least=.72, turned=25., steep=.55):
    """Smooth cloth where a pose crowds it. v: bind points, x: the same points in the pose. Returns new posed points.

    An armpit that closes pushes folds and quilting into each other, and a low sun draws the edges as dark shards. After
    that, relief that is steeper than its neighbours allow is lowered, so that no ridge throws a hard shadow on the next.
    """
    e = g.edges_of(tri)
    a, c = e.T
    count = np.maximum(np.bincount(e.ravel(), minlength=len(v)), 1)
    size = lambda p: np.linalg.norm(p[a] - p[c], axis=1)
    bend = lambda p: (lambda n: np.degrees(np.arccos(np.clip(g.dot(n[a], n[c]), -1., 1.))))(b.vertex_normals(p, tri))

    def around(bad, rings):
        k = np.zeros(len(v))
        k[e[bad]] = 1.
        for _ in range(rings):
            k = np.maximum(k, np.maximum(np.bincount(a, k[c], len(k)), np.bincount(c, k[a], len(k))) / count)
        for _ in range(4):
            k = .5 * k + .5 * (np.bincount(a, k[c], len(k)) + np.bincount(c, k[a], len(k))) / count
        return np.clip(k * 1.6, 0., 1.)[:, None]

    k = around((size(x) < least * size(v)) | (bend(x) - bend(v) > turned), 3)
    for _ in range(60):
        x = x + .5 * k * (_average(x, tri) - x)
    for _ in range(6):
        base = x
        for _ in range(14):
            base = .4 * base + .6 * _average(base, tri)
        out = b.vertex_normals(base, tri)
        high = g.dot(x - base, out)
        bad = abs(high[a] - high[c]) > steep * np.maximum(size(base), 1e-4)
        if not bad.any():
            break
        x = x - out * (.45 * high[:, None] * around(bad, 1))
    return x


def _arm(w, p):
    """Metres down the arm from the shoulder joint, and the turn round it with 0 on top."""
    b = w.body
    side = np.where(p[:, 0] > 0., 1, 0)
    s, turn, far = np.empty(len(p)), np.empty(len(p)), np.empty(len(p))
    for k, tail in enumerate(('_r', '_l')):
        a, c = b.joint('upperarm' + tail), b.joint('hand' + tail)
        way = g.unit(c - a)
        up = g.unit(np.array([0., 0., 1.]) - way * way[2])
        d = p - a
        q = side == k
        s[q] = d[q] @ way
        turn[q] = np.arctan2(d[q] @ np.cross(way, up), d[q] @ up)
        far[q] = np.linalg.norm(d[q] - s[q, None] * way, axis=1)
    return s, turn, far


def _outline(w, low, sleeves, neck, opening, start, rise):
    """The cut of a shell as (ends, longest, field). See shell() for the settings.

    ends(p): where the sleeve ends beside each point. longest: its greatest length. field(p, arm): metres inside the nearest edge.
    """
    b = w.body
    c = b.joint('neck_01')
    axis = g.unit(b.joint('head') - c)
    rows = np.array(sorted(opening, key=lambda r: r[0]), 'd') if len(opening) else None

    def ends(p):
        """Where the sleeve ends beside each point. A cap may be cut on a slant: longer behind and under the arm."""
        if np.isscalar(sleeves):
            return np.full(len(p), float(sleeves))
        turn = np.degrees(_arm(w, p)[1]) * np.where(p[:, 0] > 0., 1., -1.)
        return np.interp(turn, *np.array(sorted(sleeves), 'd').T, period=360.)

    longest = sleeves if np.isscalar(sleeves) else max(q[1] for q in sleeves)

    def field(p, arm):
        # Only the arms end at the sleeve line. The flank below the armpit is just as far along.
        s = _arm(w, p)[0]
        out = np.minimum(p[:, 2] - low, ends(p) - s + .4 * g.step(.45, .15, arm))
        if start is not None:
            out = np.minimum(out, np.minimum(s - start, .25 * (arm - .30)))
        q = p - c
        t = q @ axis
        q = q - t[:, None] * axis
        size = np.linalg.norm(q, axis=1)
        behind = g.step(-.3, .8, q[:, 1] / np.maximum(size, 1e-6))
        hole = size - neck[0] - neck[1] * behind
        # The hole narrows towards the chest, so that it runs into the opening without a step.
        out = np.minimum(np.minimum(out, hole + .6 * np.maximum(-t - .01, 0.)), rise[0] + rise[1] * behind - t)
        if rows is not None:
            right, left = (np.interp(p[:, 2], rows[:, 0], rows[:, k]) for k in (1, 2))
            gap = np.maximum(p[:, 0] - left, right - p[:, 0])
            shut = left - right < .002
            front = p[:, 1] < c[1] - .01
            inside = (p[:, 2] > rows[0, 0]) & front & ~shut
            near = np.clip(1. - abs(out - gap) / .03, 0., 1.)
            out = np.where(inside, np.minimum(out, gap) - near * near * .0075, out)
        return out

    return ends, longest, field


def _draped(w, low, longest, bridge, edge, passes, below, clearance, ease, sleeve_ease, flare, creases, wrinkle, seed):
    """The closed surface that the cloth lies on, in even triangles of `edge` metres. below: the shell under it, cleared by `clearance`."""
    b, c = w.body, w.body.joint('neck_01')
    # Thick cloth bridges the hollows of the sculpt, so the shell starts from a closed form.
    # Hair that falls on the back is tucked away first, or the shell would bulge over it.
    form = b.v.copy()
    head = b.w[:, [k for k, n in enumerate(b.names) if n.startswith(('head', 'neck_02'))]].sum(axis=1)
    hair = (head > .3) & (form[:, 2] < c[2] - .01) & (form[:, 1] > c[1])
    form[hair] = g.lerp(w.spine(form[hair, 2]), form[hair], .35)
    v, tri = g.closing(form, b.tri[b.sound()], bridge, ease)
    under = b.tree(b.sound())
    near = (v[:, 2] > low - .06) & (v[:, 2] < b.joint('head')[2]) & (_arm(w, v)[0] < longest + .06)
    ids, tri = np.unique(tri[near[tri].all(axis=1)], return_inverse=True)
    v, tri = v[ids], tri.reshape(-1, 3)
    e = g.edges_of(tri)
    count = np.maximum(np.bincount(e.ravel(), minlength=len(v)), 1)[:, None]

    def average(a):
        return np.stack([np.bincount(e[:, 0], a[e[:, 1], k], len(a)) + np.bincount(e[:, 1], a[e[:, 0], k], len(a))
                         for k in range(3)], axis=1) / count

    for k in range(passes):
        v += .6 * (average(v) - v)
        if k % 6 == 5:
            v = g.clear(v, under, ease, .05, 1)
            if below:
                v = g.clear(v, below['skin'], clearance, .03, 1)
    s, turn, _ = _arm(w, v)
    out = g.lerp(0., sleeve_ease - ease + flare * np.clip(s, 0., 1.), g.step(-.02, .06, s))
    if creases:
        wave, much = _creased(w, v, creases[1], seed)
        out = out + creases[0] * (wave - .35) * much
    v += b.vertex_normals(v, tri) * (out + wrinkle * g.fbm(v * [1., 1., .55], .085, seed, 2))[:, None]
    v = g.clear(v, under, ease * .6, .05, 2)
    x, y, z = v[tri].transpose(1, 0, 2)
    area = np.linalg.norm(np.cross(y - x, z - x), axis=1).sum() / 2.
    fine = g.Skin(v, tri)
    v, tri = _coarse(v, tri, min(1., area / (.433 * edge * edge) / len(tri)))
    # Long triangles would show as corners in the outline. Slide the points apart evenly on the fine surface.
    for _ in range(6):
        n, d = b.vertex_normals(v, tri), .5 * (_average(v, tri) - v)
        v = fine.nearest(v + d - n * g.dot(d, n)[:, None])[0]
    return v, tri


def _cut_out(w, name, v, tri, field, edge, tidy):
    """Cut the garment out of its surface along the field. Returns points, triangles and the loops of its open edges."""
    b = w.body
    f = field(v, b.tree(b.sound()).weigh(v) @ b.reach)
    e2 = g.edges_of(tri)
    c2 = np.maximum(np.bincount(e2.ravel(), minlength=len(v)), 1)
    for _ in range(2):
        f = .5 * f + .5 * (np.bincount(e2[:, 0], f[e2[:, 1]], len(v)) + np.bincount(e2[:, 1], f[e2[:, 0]], len(v))) / c2
    # Only the neck, the arms and the lower edge are open. A small hole elsewhere is an error of the weights.
    part = strip.islands(len(v), tri[(f[tri] <= 0.).all(axis=1)])
    f[(f <= 0.) & (np.bincount(part)[part] < 40)] = .004
    v, tri = _clip(v, tri, f)
    # A scrap that the neck line cuts off at the chin is no part of the garment.
    part = strip.islands(len(v), tri)[tri[:, 0]]
    size = np.bincount(part)[part]
    if (size < .05 * size.max()).any():
        print(f'SCRAPS {name}: {(size < .05 * size.max()).sum()} triangles taken out', flush=True)
        ids, tri = np.unique(tri[size >= .05 * size.max()], return_inverse=True)
        v, tri = v[ids], tri.reshape(-1, 3)
    label_loops = [q for q in loops_of(tri) if len(q) > 12]
    for q in label_loops:
        for _ in range(int(6 * (.017 / edge) ** 2)):
            v[q] = .5 * v[q] + .25 * (np.roll(v[q], 1, 0) + np.roll(v[q], -1, 0))
    if tidy:
        for q in label_loops:
            for _ in range(80):
                a, c = np.roll(v[q], 1, 0), np.roll(v[q], -1, 0)
                sharp = g.dot(g.unit(v[q] - a), g.unit(c - v[q])) < np.cos(np.radians(35.))
                if not sharp.any():
                    break
                sharp |= np.roll(sharp, 1) | np.roll(sharp, -1)
                v[q] = np.where(sharp[:, None], .5 * v[q] + .25 * (a + c), v[q])
        v = _ease(b, v, tri)
    return v, tri, label_loops


def _rise_over(v, tri, below, clearance, close, loops):
    """Rise over the garment below and even out the dents that this leaves. The cut edges keep their line."""
    inner = np.ones(len(v), bool)
    inner[np.concatenate(loops)] = False
    for _ in range(4):
        v = g.clear(v, below['skin'], clearance, .03, 1)
        v[inner] = (.4 * v + .6 * _average(v, tri))[inner]
    return g.clear(v, below['skin'], close, .03, 1)


def _dyed(w, v, n, tri, label, colour, seed, low, loops, wear, creases, fade, dirt, sewn, seams):
    """Dye and wear of the outer side, and the armhole seams. sewn: (height, left) of a quilted garment, or None."""
    dye = g.paint(v, colour, seed, fade=fade, fade_at=.45 * g.step(.5, .95, n[:, 2]) if fade else 0., dirt=dirt,
                  dirt_at=.5 * g.step(low + .15, low, v[:, 2]) if dirt else 0., mottle=.09)
    if creases:
        wave, much = _creased(w, v, creases[1], seed)
        dye[:, :3] *= g.lerp(1., g.lerp(.62, 1.04, wave), np.clip(much, 0., 1.))[:, None]
    if sewn is not None:
        dye = costume_quilt.shade(dye, *sewn)
    dye[np.concatenate(loops), 3] = wear
    joined = _armholes(w, v, tri, label) if seams and sewn is None else []
    for line in joined:
        near = np.min([np.linalg.norm(v - q, axis=1) for q in v[line]], axis=0)
        rub = seams[1] * g.step(.026, .004, near) * g.step(-.1, .5, n[:, 2]) * (.55 + .6 * g.noise(v, .016, seed + 21))
        dye[:, 3] = np.maximum(dye[:, 3], np.clip(rub, 0., 1.))
    return dye, joined


def _weighed(w, v, tri, below, ends, grip, passes, on_edge):
    """The weights of the cloth. Close to the garment below, and at a sleeve's end with a grip, it follows what lies under it."""
    b = w.body
    weights = b.tree(b.sound()).weigh(v)
    if below:
        # Close to the garment below it follows that one, so that neither comes through the other.
        k = g.step(.030, .012, abs(below['skin'].nearest(v)[3]))[:, None]
        weights = g.lerp(weights, below['skin'].weigh(v), k).astype('f')
    free = np.ones(len(v))
    if grip:
        far = ends(v) - _arm(w, v)[0]
        free = np.where(weights @ b.reach > .25, g.step(grip * .35, grip, far), 1.)
    return _even_weights(weights, tri, passes, on_edge, free)


def _turned_edges(v, tri, uv, normal, skin, dye, under, weights, loops, thick):
    """The sheet with its edges turned: a rounded lip, the thickness, then a facing inside.

    Returns points, faces, uv, dye, weights and, for each point, the row of v it belongs to.
    """
    faces = [np.c_[tri, np.full(len(tri), -1)]]
    uvs = [uv[:, [0, 1, 2, 2]]]
    points, colours, table = [v], [dye], [weights]
    base, owner = len(v), [np.arange(len(v))]
    for q in loops:
        m = len(q)
        along = np.roll(v[q], -1, 0) - np.roll(v[q], 1, 0)
        away = g.unit(np.cross(along, normal[q]))
        lip = v[q] + away * thick * .45 - normal[q] * thick * .5
        back = v[q] - normal[q] * thick
        near, out, _, _ = skin.nearest(v[q] - away * .013)
        inner = near - out * (thick + .003)
        points += [lip, back, inner]
        colours += [dye[q], under[q], under[q]]
        table += [weights[q]] * 3
        owner += [q] * 3
        k = np.arange(m)
        j = (k + 1) % m
        rings = [q, base + k, base + m + k, base + 2 * m + k]
        length = np.r_[0., np.cumsum(np.linalg.norm(np.roll(v[q], -1, 0) - v[q], axis=1))]
        for r, (x, y) in enumerate(zip(rings, rings[1:])):
            faces.append(np.stack((x[j], x[k], y[k], y[j]), axis=1))
            uvs.append(np.stack((np.stack((length[k + 1], length[k], length[k], length[k + 1]), axis=1),
                                 np.tile([.02 * r, .02 * r, .02 * r + .02, .02 * r + .02], (m, 1))), axis=-1))
        base += 3 * m
    return tuple(np.concatenate(q) for q in (points, faces, uvs, colours, table, owner))


def shell(w, name, colour, tile='Hemp', low=1., sleeves=.05, neck=(.070, .010), opening=(), ease=.006, sleeve_ease=.004,
          flare=0., thick=.003, passes=18, bridge=.025, edge=.017, wrinkle=.0025, seed=61, wear=.4, fade=None, dirt=None,
          lining=None, margin=.032, quilt=None, even=6, start=None, over=None, gap=.0025, creases=None, grip=0., rise=(.025, .050), seams=None, whole=False, press=False, calm=None, tidy=False):
    """A garment round the trunk and the upper arms.

    low: height of the lower edge. sleeves: metres down the arm from the shoulder
    joint, or [degrees, metres] rows for a slanted cap: 0 on top, 90 in front, 180 under the arm, 270 behind. neck: radius of the neck hole round the neck's own axis, and how much
    wider it is at the back. opening: [height, right edge x, left edge x] rows of the
    front. Rows of no width stay shut. bridge: half the width of a hollow that the
    cloth spans. edge: length of its triangles. margin: how far from its own edges
    it hides the body. quilt: settings of costume_quilt for a padded garment. even: passes that blend the weights
    of neighbours, so that the outline stays round when an arm lifts. start: metres down the
    arm where a pair of sleeves without a body begins. over: the fitted garment that this one is worn on, which it
    clears by gap and moves with. creases: [depth, spacing] of the slanting folds in a loose sleeve. In place of the
    spacing the keys of _bent_folds() add folds at elbow, armpit, cuff and waist.
    grip: how much of a sleeve's end, in metres, moves exactly with the clothes under it. Use it for a short cap over a
    sculpted sleeve. rise: how far the neck edge may climb above the neck joint, and how much more at the back.
    seams: [thread, wear] sews the armholes with visible thread and rubs the cloth pale along the shoulder seams.
    whole: the front is cut in one piece. Otherwise two fronts meet in the middle, where silk shows a change of sheen.
    press: a band sewn on it only presses the cloth down. By default the cloth also rises to meet it, which pushes it
    through a first band when a second one lies on top.
    calm: a pose, such as 'stance', in which crowded folds are smoothed, see _calm(). tidy: takes sharp little corners out of
    the cut edges. Their turned rim would cut itself there and show as black nicks.
    """
    b = w.body
    ends, longest, field = _outline(w, low, sleeves, neck, opening, start, rise)
    below = w.shells[over] if over else None
    v, tri = _draped(w, low, longest, bridge, edge, passes, below, thick + gap, ease, sleeve_ease, flare, creases, wrinkle, seed)
    v, tri, label_loops = _cut_out(w, name, v, tri, field, edge, tidy)
    v = _seams(w, v, tri)
    if below:
        v = _rise_over(v, tri, below, thick + gap, thick + gap * .6, label_loops)
    n = b.vertex_normals(v, tri)
    uv, label = _layout(w, v, tri, whole)
    if quilt is not None:
        rules = {**costume_quilt.PLAIN, **quilt}
        mix, tri, uv, height, sewn = costume_quilt.cut(v, tri, uv, label, rules)
        i, j, t = mix[:, 0].astype(int), mix[:, 1].astype(int), mix[:, 2:]
        v, n = g.lerp(v[i], v[j], t), g.unit(g.lerp(n[i], n[j], t))
        label_loops = [q for q in loops_of(tri) if len(q) > 12]
        left = costume_quilt.worn(w, v, rules['flat'])
        left[np.concatenate(label_loops)] = .25
        over, over_n = costume_quilt.cover(v, n, left, rules), n
        v = v + n * costume_quilt.relief(v, height, left, rules)[:, None]
        v = _ease(b, v, tri)
        n = b.vertex_normals(v, tri)
    dye, joined = _dyed(w, v, n, tri, label, colour, seed, low, label_loops, wear, creases, fade, dirt, None if quilt is None else (height, left), seams)
    weights = _weighed(w, v, tri, below, ends, grip, int(even * (.017 / edge) ** 2 * (.35 if below else 1.)), np.concatenate(label_loops))
    if calm:
        eased = b.unpose(_calm(b, v, b.move(v, weights, calm), tri), weights, calm)
        if quilt is not None:
            over = over + eased - v
        v, n = eased, b.vertex_normals(eased, tri)
    under = dye if lining is None else g.paint(v, lining, seed + 9)
    skin = g.Skin(v, tri, weights)
    points, faces, uvs, colours, table, owner = _turned_edges(v, tri, uv, n, skin, dye, under, weights, label_loops, thick)
    piece = g.Piece(name, tile, points, faces, uvs, colours, table, kind='shell')
    w.add(piece)
    if quilt is not None:
        piece.notes['padded'] = len(v)
        a, c, start, end = (np.array(q) for q in zip(*sewn))
        w.add(costume_quilt.stitches(name, v[a], v[c], g.unit(n[a] + n[c]), start, end, weights[a], rules))
        v, n = over, over_n
        skin = g.Skin(v, tri, weights)
    for line in joined:
        line = np.r_[line, line[:1]]
        run = g.lengths(v[line])
        a, c = line[:-1], line[1:]
        w.add(costume_quilt.stitches(f'{name} seam', v[a], v[c], g.unit(n[a] + n[c]), run[:-1], run[1:], weights[a], dict(pitch=.0068, thread=seams[0], seed=seed)))
    b.layers.append((v, tri, weights, margin))
    w.shells = getattr(w, 'shells', {})
    w.shells[name] = dict(piece=piece, owner=owner, v=v, tri=tri, n=n, w=weights, loops=label_loops, low=low,
                          sleeves=longest, ends=ends, skin=skin, press=press, thick=thick)
    return piece


def _even_weights(w, tri, passes, rim, free=1.):
    """Blend the joint weights of neighbours. The cut edges follow the clothes below more closely. free: 0 keeps a point as it is."""
    e = g.edges_of(tri)
    count = np.maximum(np.bincount(e.ravel(), minlength=len(w)), 1)[:, None]
    hold = np.full((len(w), 1), .5)
    hold[rim] = .25
    hold = hold * np.reshape(free, (-1, 1))
    use = np.flatnonzero(w.any(axis=0))
    q = np.asarray(w, 'd')[:, use]
    for _ in range(passes):
        near = np.stack([np.bincount(e[:, 0], a[e[:, 1]], len(a)) + np.bincount(e[:, 1], a[e[:, 0]], len(a)) for a in q.T], axis=1)
        q = q + hold * (near / count - q)
    out = np.zeros_like(w)
    out[:, use] = q / np.maximum(q.sum(axis=1, keepdims=True), 1e-9)
    return out


def _onto(v, tri, f, most=.5):
    """Slide the nearer end of every edge that crosses the line f = 0 onto it, unless that would crush a triangle."""
    start, f, e = v, f.copy(), g.edges_of(tri)
    v = v.copy()
    for a, b in e[(f[e[:, 0]] > 0.) != (f[e[:, 1]] > 0.)]:
        if f[a] == 0. or f[b] == 0.:
            continue
        t = f[a] / (f[a] - f[b])
        k, other, t = (a, b, t) if t < .5 else (b, a, 1. - t)
        if t < most:
            v[k] += (v[other] - v[k]) * t
            f[k] = 0.

    def shape(p):
        a, b, c = p[tri].transpose(1, 0, 2)
        n = np.cross(b - a, c - a)
        return n, np.maximum(np.maximum(g.dot(b - a, b - a), g.dot(c - b, c - b)), g.dot(a - c, a - c))

    was, _ = shape(start)
    for _ in range(12):
        n, long = shape(v)
        bad = (np.linalg.norm(n, axis=1) < .16 * long) & (np.linalg.norm(was, axis=1) > np.linalg.norm(n, axis=1))
        bad |= g.dot(g.unit(n), g.unit(was)) < .5
        ids = np.unique(tri[bad])
        ids = ids[(v[ids] != start[ids]).any(axis=1)]
        if not len(ids):
            break
        v[ids] = start[ids]
    return v


def _round(w, p):
    c = w.spine(p[:, 2])
    return np.arctan2(p[:, 0] - c[:, 0], -(p[:, 1] - c[:, 1]))


def _sleeve(w, v, tri):
    """Above 0 in the sleeves. The flank below the armpit is just as far along the arm, but it moves with the trunk."""
    b = w.body
    arm = b.tree(b.sound()).weigh(v) @ b.reach
    e = g.edges_of(tri)
    count = np.maximum(np.bincount(e.ravel(), minlength=len(v)), 1)
    f = np.minimum(_arm(w, v)[0], .25 * (arm - .30))
    for _ in range(4):
        f = .5 * f + .5 * (np.bincount(e[:, 0], f[e[:, 1]], len(v)) + np.bincount(e[:, 1], f[e[:, 0]], len(v))) / count
    return f


def _seams(w, v, tri):
    """Straighten the armholes and the side seams, so that panels part along clean lines."""
    v = _onto(v, tri, _sleeve(w, v, tri))
    s = _sleeve(w, v, tri)
    f = np.pi / 2. + .05 - np.abs(_round(w, v))
    f[s > -1e-6] = 1.                                          # the sleeves have their own seam
    return _onto(v, tri, f)


def _layout(w, v, tri, whole=False):
    """Metres along the grain for each corner, and the panel of each triangle: back, two fronts and two sleeves."""
    b = w.body
    _, turn, _ = _arm(w, v)
    middle = v[tri].mean(axis=1)
    sleeve = _sleeve(w, v, tri)[tri].mean(axis=1) > 0.
    left = middle[:, 0] > 0.
    front = np.abs(_round(w, middle)) < np.pi / 2. + .05
    label = np.where(sleeve, 1 + left, np.where(front, 3 + left, 0))
    down = np.tile([0., 0., -1.], (len(tri), 1))
    # Over the shoulders the warp runs on from the back to the chest.
    n = g.unit(np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]]))
    down[:, 1] = np.where(front, -1., 1.) * g.step(.4, .9, n[:, 2])
    for tail, side in (('_r', False), ('_l', True)):
        down[sleeve & (left == side)] = g.unit(b.joint('hand' + tail) - b.joint('upperarm' + tail))
    # A sleeve is closed by one seam along its underside.
    under = np.abs(turn) > np.pi / 2.
    e = np.concatenate((tri[:, :2], tri[:, 1:], tri[:, ::2]))
    own = np.tile(np.arange(len(tri)), 3)
    code = np.sort(e, axis=1) @ np.array([1, 1 << 32])
    order = np.argsort(code, kind='stable')
    pair = np.flatnonzero(code[order][1:] == code[order][:-1])
    p, q = own[order][pair], own[order][pair + 1]
    ahead = np.sign(_arm(w, middle)[1])
    cut = e[order][pair][sleeve[p] & sleeve[q] & (ahead[p] != ahead[q]) & under[e[order][pair]].all(axis=1)]
    return g.unfold(v, tri, np.where(label == 4, 3, label) if whole else label, cut, down), label


def _blend(a, passes, closed=False):
    """Even out rows along a line. A closed line has its first row again at the end."""
    a = np.array(a, 'd')
    for _ in range(passes):
        ends = .25 * a[-2] + .5 * a[0] + .25 * a[1] if closed else None
        a[1:-1] = .25 * a[:-2] + .5 * a[1:-1] + .25 * a[2:]
        if closed:
            a[0] = a[-1] = ends
    return a


def _sew(w, name, made, line, normal, closed, wide, colour, tile, lift, thick, spacing, seed, columns, reach, wear, hem, away):
    """A band of cloth along a line on a shell, on the side away from the opening. lift may change along the line."""
    skin = made['skin']
    length = g.lengths(line)
    m = max(int(length[-1] / spacing), 4) + 1
    at = np.linspace(0., length[-1], m)
    take = lambda a: np.stack([np.interp(at, length, a[:, k]) for k in range(3)], axis=1)
    if np.ndim(lift):
        lift = np.interp(at, length, lift)
    line, normal = _blend(take(line), 4, closed), take(normal)
    normal = g.unit(_blend(normal, 4, closed))
    rise = np.broadcast_to(np.asarray(lift) + thick * .5, m)
    along = g.unit(np.gradient(line, axis=0))
    if closed:
        along[0] = along[-1] = g.unit(along[0] + along[-1])
    into = g.unit(_blend(-g.unit(np.cross(along, normal)), 5, closed))
    x = np.linspace(-reach, wide, columns)
    p = line[:, None] + into[:, None] * x[None, :, None]
    co, normal2, _, _ = skin.nearest(p.reshape(-1, 3))
    inside = np.tile(x > 0., m)
    flat = p.reshape(-1, 3)
    flat[inside] = co[inside]
    flat += np.where(inside[:, None], normal2, np.repeat(normal, columns, axis=0)) * np.repeat(rise, columns)[:, None]
    p = flat.reshape(m, columns, 3)
    p = _blend(g.lie(_blend(p, 2, closed), skin, rise, 2), 1, closed)
    u, vv = np.tile(x - x[0], (m, 1)), np.tile(at[:, None], (1, columns))
    t = g.soften(skin.weigh(p.reshape(-1, 3)).reshape(m, columns, -1), 1)
    piece = g.sheet(name, tile, p, u, vv, g.paint(p, colour, seed, mottle=.06), thick, hem, wear=wear,
                    out=w.spine(p[..., 2].mean()) if away is None else away, kind='trim', lined=False)
    w.add(g.spread(piece, t))
    g.wear_layer(w.body, p, t)
    _bed(made, p, normal, thick)


def _topstitch(w, name, p, piece, table, at, thread, seed, pitch=.0068):
    """Visible running stitches along a band. at: fractional columns of the band that carry a row."""
    m, cols = p.shape[:2]
    face = piece.v[:m * cols].reshape(p.shape)
    n = g.unit(face - p)
    rules = dict(pitch=pitch, thread=thread, seed=seed)
    for k, c in enumerate(at):
        i = min(int(c), cols - 2)
        line, up, t = (g.lerp(a[:, i], a[:, i + 1], c - i) for a in (face, n, np.asarray(table).reshape(m, cols, -1)))
        run = g.lengths(line)
        w.add(costume_quilt.stitches(f'{name} row {k + 1}', line[:-1], line[1:], g.unit(up[:-1] + up[1:]), run[:-1], run[1:], t[:-1], rules))


def _bed(made, band, normal, thick):
    """Fit the shell to the back of the band, so that no fold of it comes through."""
    piece, v = made['piece'], made['v']
    rows, cols = band.shape[:2]
    f = g.grid_faces(rows, cols)
    flat = band.reshape(-1, 3)
    co, _, face, _ = g.Skin(flat, np.concatenate((f[:, :3], f[:, [0, 2, 3]]))).nearest(v)
    n = np.repeat(normal, cols, axis=0)[np.concatenate((f[:, 0], f[:, 0]))[face]]
    d = v - co
    high = g.dot(d, n)
    aside = np.linalg.norm(d - high[:, None] * n, axis=1)
    low = (high + thick * .5 + .0014) * g.step(.014, .005, aside) * (abs(high) < .015)
    if made['press']:
        low = np.maximum(low, 0.)
    piece.v -= (n * low[:, None])[made['owner']]


def collar(w, name, on, to, wide=.038, colour='2E2C2A', tile='Hemp', over='l', tuck=.05, lift=.0028, thick=.0028,
           spacing=.014, seed=73, columns=4, reach=.004, wear=.35, hem=.0004):
    """The crossed collar of a jacket: one long band round the neck whose upper end runs on across the chest.

    to: way points of the closing edge after the bands cross. over: the side whose
    band lies on top. The wearer's left lies over the right, as worn by the living.
    """
    made = w.shells[on]
    v, n = made['v'], made['n']
    s, _, _ = _arm(w, v)
    ring = max((q for q in made['loops'] if v[q][:, 2].min() > made['low'] + .02 and s[q].max() < made['sleeves'] - .03),
               key=lambda q: np.ptp(v[q][:, 2]))
    ring = np.roll(ring, -int(np.argmin(v[ring][:, 2])))
    line, normal = v[np.r_[ring, ring[:1]]], n[np.r_[ring, ring[:1]]]
    first = line[1:len(ring) // 4, 0].mean() > line[0, 0]             # does it set out over the wearer's left?
    if first == (over == 'l'):
        line, normal = line[::-1], normal[::-1]
    # Under the crossing first, then round the neck, then over it and on to the side.
    start = line[0] + np.linspace(tuck, 0., 4)[:-1, None] * g.unit(line[0] - line[4])
    end = g.taut([line[-1], *[w.spot(a) for a in to]], made['skin'], .0005, .015, 40)[1:]
    start, n0 = made['skin'].nearest(start)[:2]
    n1 = made['skin'].nearest(end)[1]
    line, normal = np.concatenate((start, line, end)), np.concatenate((n0, normal, n1))
    turn = g.lengths(line)
    a, b = turn[len(start)], turn[-len(end) - 1]
    _sew(w, name, made, line, normal, False, wide, colour, tile, lift + g.step(g.lerp(a, b, .3), g.lerp(a, b, .7), turn) * (thick + .0008),
         thick, spacing, seed, columns, reach, wear, hem, None)


def _edge(w, made, part, height=None):
    """The points along one edge of a shell, and whether they close: front (opening and neck), arm_l, arm_r or low."""
    v = made['v']
    s, _, _ = _arm(w, v)
    for q in made['loops']:
        p = v[q]
        on_arm = (abs(s[q] - made['ends'](v[q])) < .03).mean() > .6
        if part.startswith('arm'):
            if on_arm and (p[:, 0].mean() > 0.) == part.endswith('l'):
                return q, True
            continue
        if on_arm:
            continue
        is_low = p[:, 2] < made['low'] + .012
        use = is_low if part == 'low' else ~is_low
        if height is not None and part == 'front':
            use &= p[:, 2] > height
        if use.all():
            return q, True
        if use.any():
            # Start behind the gap, so that the run is in one piece.
            start = int(np.flatnonzero(use & ~np.roll(use, 1))[0])
            run, keep = np.roll(q, -start), np.roll(use, -start)
            run = run[:len(run) if keep.all() else int(np.argmin(keep))]
            if len(run) > 5:
                return run, False
    raise ValueError(f'The garment has no edge called {part}')


def facing(w, name, on, part='front', wide=.035, colour='1D2430', tile='Linen', lift=.0025, thick=.0022, spacing=.014,
           seed=71, columns=4, reach=.0025, wear=.35, hem=.0, height=None):
    """A band of cloth sewn flat on a shell along one of its edges, see _edge()."""
    made = w.shells[on]
    run, closed = _edge(w, made, part, height)
    line, normal = made['v'][run], made['n'][run]
    middle = line.mean(axis=0) if part.startswith('arm') else None
    if closed:
        line, normal = np.r_[line, line[:1]], np.r_[normal, normal[:1]]
    _sew(w, name, made, line, normal, closed, wide, colour, tile, lift, thick, spacing, seed, columns, reach, wear, hem, middle)


def _even(line, spacing, passes):
    """The same line with even steps and without small corners. Both ends keep their place."""
    run = g.lengths(line)
    at = np.linspace(0., run[-1], max(int(run[-1] / spacing), 6) + 1)
    out = np.stack([np.interp(at, run, line[:, k]) for k in range(3)], axis=1)
    for _ in range(passes):
        out[1:-1] = .25 * out[:-2] + .5 * out[1:-1] + .25 * out[2:]
    return out


def stand(w, name, on, wide=.040, colour='1D2430', tile='Linen', height=None, lift=.005, thick=.0026, spacing=.012,
          seed=74, columns=6, lap=.009, wear=.3, hem=.0005, lining=None, nape=None, stitch=None):
    """The straight collar of a robe: one flat band sewn to the neck and the front edges of a shell.

    It runs on past the edge, so it stands up round the neck and closes the front by its width.
    height: where both ends stop, under the sash. nape: its width at the back of the neck, if it is narrower there.
    stitch: colour of the thread that sews its two edges down.
    """
    b, made = w.body, w.shells[on]
    run, _ = _edge(w, made, 'front', height)
    line = _even(made['v'][run], spacing, 10)
    m = len(line)
    normal = made['skin'].nearest(line)[1]
    for _ in range(8):
        normal[1:-1] = .25 * normal[:-2] + .5 * normal[1:-1] + .25 * normal[2:]
    normal = g.unit(normal)
    d = g.unit(np.cross(g.unit(np.gradient(line, axis=0)), normal))
    # The band runs away from the shell.
    far = lambda q: np.linalg.norm(made['skin'].nearest(q)[0] - q, axis=1).mean()
    if far(line + d * .02) < far(line - d * .02):
        d = -d
    form = g.Skin(*g.closing(b.v, b.tri[b.sound()], .02, .0015))
    x = np.linspace(-lap, wide, columns)
    away = line - b.joint('neck_01')
    behind = g.step(-.75, .35, away[:, 1] / np.maximum(np.linalg.norm(away[:, :2], axis=1), 1e-6))
    narrow = 1. if nape is None else _blend(g.lerp(1., nape / wide, behind)[:, None], 12)
    # Smoothing drew the line in where the neck curves. The band still has to cover the shell's own edge.
    short = np.clip(g.dot(line - _even(made['v'][run], spacing, 0), d), 0., .012)[:, None]
    p = [line - d * (lap + _blend(short, 3))]
    for step_on in np.diff(x):
        near = form.nearest(p[-1])[1]
        d = d - near * g.dot(d, near)[:, None]
        for _ in range(4):
            d[1:-1] = .25 * d[:-2] + .5 * d[1:-1] + .25 * d[2:]
        d = g.unit(d)
        p.append(g.clear(p[-1] + d * step_on * narrow, form, lift, .05, 2))
    p = np.stack(p, axis=1)
    for _ in range(6):
        p[1:-1] = .25 * p[:-2] + .5 * p[1:-1] + .25 * p[2:]
    # Its lower edge is sewn down flat on the shell.
    over = x < .002
    q = p[:, over].reshape(-1, 3)
    co, near, _, _ = made['skin'].nearest(q)
    p[:, over] = _blend((co + near * (thick * .5 + .0007)).reshape(m, over.sum(), 3), 3)
    u, v = np.tile(x - x[0], (m, 1)), np.tile(g.lengths(line)[:, None], (1, columns))
    # It moves with the shell it is sewn to.
    t = g.soften(made['skin'].weigh(p.reshape(-1, 3)).reshape(m, columns, -1), 3)
    piece = g.sheet(name, tile, p, u, v, g.paint(p, colour, seed, mottle=.06), thick, hem, wear=wear, kind='trim',
                    out=b.joint('neck_01') - (0., 0., .12), lining=None if lining is None else g.paint(p, lining, seed + 1))
    w.add(g.spread(piece, t))
    if stitch:
        _topstitch(w, name, p, piece, t, (1.15, columns - 1.45), stitch, seed)
    g.wear_layer(b, p, t)
    _bed(made, p[:, over] if over.sum() > 1 else p[:, :2], normal, thick)
    # What slip() needs to tuck an inner collar under this one: its outer face and its border.
    _, tri, _, _ = b.layers[-1]
    face = p.reshape(-1, 3)
    if g.dot(b.vertex_normals(face, tri).reshape(m, columns, 3)[:, 1], normal).sum() < 0.:       # out is where the shell looks
        tri = tri[:, ::-1]
    face = face + b.vertex_normals(face, tri) * thick * .5
    ids = np.arange(m * columns).reshape(m, columns)
    w.shells[name] = dict(v=face, tri=tri, skin=g.Skin(face, tri, t.reshape(m * columns, -1)), thick=thick,
                          loops=[np.r_[ids[0], ids[1:, -1], ids[-1, -2::-1], ids[-2:0:-1, 0]]])


def piping(w, name, on, part='arm_l', radius=.0045, colour='1D2430', tile='Linen', spacing=.012, seed=76, wear=.35):
    """A soft rolled hem along a closed edge of a shell."""
    made = w.shells[on]
    run, _ = _edge(w, made, part)
    line = made['v'][run]
    for _ in range(12):
        line = .5 * line + .25 * (np.roll(line, 1, 0) + np.roll(line, -1, 0))
    ring = _even(np.r_[line, line[:1]], spacing, 0)[:-1]
    normal = made['skin'].nearest(ring)[1]
    piece = g.tube(name, tile, ring - normal * radius * .3, radius, colour, 8, closed=True, seed=seed, wear=wear, kind='trim')
    t = made['skin'].weigh(ring)
    t = (t + np.roll(t, 1, 0) + np.roll(t, -1, 0)) / 3.
    piece.w = np.repeat(t, 8, axis=0)
    w.add(piece)


def _cover(w, name):
    """What slip() needs of a garment: a shell or sewn collar as it was stored, or the outer face of a finished panel or belt."""
    if name in getattr(w, 'shells', {}):
        return w.shells[name]
    piece = w.named(name)[0]
    if 'ring' in piece.notes:
        rows, cols, _ = piece.notes['ring']
        face, ids = piece.v[:rows * cols], np.arange(rows * cols).reshape(rows, cols)
        q = g.grid_faces(rows, cols, closed=True)
        tri = np.concatenate((q[:, :3], q[:, [0, 2, 3]]))
        if g.dot(w.body.vertex_normals(face, tri), face - face.mean(axis=0)).sum() < 0.:
            tri = tri[:, ::-1]
        return dict(v=face, tri=tri, skin=g.Skin(face, tri), thick=.003, loops=[ids[0], ids[-1]])
    rows, cols, _ = piece.notes['grid']
    face, ids = piece.v[:rows * cols], np.arange(rows * cols).reshape(rows, cols)
    q = g.grid_faces(rows, cols)
    tri = np.concatenate((q[:, :3], q[:, [0, 2, 3]]))
    # Out is where the face stands above the middle of the cloth.
    if g.dot(w.body.vertex_normals(face, tri), face - piece.near[:rows * cols]).sum() < 0.:
        tri = tri[:, ::-1]
    return dict(v=face, tri=tri, skin=g.Skin(face, tri), thick=2. * np.median(np.linalg.norm(face - piece.near[:rows * cols], axis=1)),
                loops=[np.r_[ids[0], ids[1:, -1], ids[-1, -2::-1], ids[-2:0:-1, 0]]])


def slip(w, name, on, gap=.002, soft=.004, keep=.010, whole=False):
    """Tuck finished pieces under the fitted garments that cover their ends, such as an inner collar under a vest.

    name: the piece, or a list of pieces. on: the garments, sewn collars and panels above, together one cover.
    What lies further than `keep` under it is cut off, for nobody sees it and it would press through. The rest sinks below
    the cover. A large `keep` cuts nothing, as for the hem of a vest under its own skirt. whole: both faces of a band sink
    together, for a thin band that would else be pressed flat and show its back.
    """
    covers = [_cover(w, k) for k in on]
    rims = [np.concatenate([g.lerp(made['v'][q], made['v'][np.roll(q, -1)], t) for q in made['loops'] for t in np.arange(8) / 8.]) for made in covers]

    def over(made, p, near=.002, reach=.02):
        """Nearest place on a cover, its normal, the height above it, and whether the point lies over or under it, not beside it."""
        co, n, _, d = made['skin'].nearest(p)
        return co, n, d, (np.linalg.norm(p - co - n * g.dot(p - co, n)[:, None], axis=1) < near) & (abs(d) < reach)

    # Where a collar is sewn on a vest, neither border shows. Only the borders of the whole cover count.
    for k, rim in enumerate(rims):
        for j, other in enumerate(covers):
            if j != k:
                hidden = over(other, rim, .004, .015)[3]
                rim = rim[~hidden] if (~hidden).any() else rim
        rims[k] = rim
    rims = np.concatenate(rims)
    for piece in w.named(name):
        depth, move = np.zeros(len(piece.v)), np.zeros_like(piece.v)
        for made in covers:
            co, n, d, covered = over(made, piece.v)
            edge = np.array([np.linalg.norm(rims - p, axis=1).min() for p in co]) * covered
            depth = np.maximum(depth, edge)
            sink = np.clip(d + made['thick'] + gap, 0., .020) * g.step(.001, soft, edge)
            deeper = sink > np.linalg.norm(move, axis=1)
            move[deeper] = (-n * sink[:, None])[deeper]
        if whole:
            rows, cols, ring = piece.notes['grid']
            face = np.r_[np.arange(rows * cols), np.arange(rows * cols), ring]
            depth, move = depth[face], move[face]
        piece.v = piece.v + move
        ids = np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)
        gone = (depth > keep)[ids].all(axis=1)
        piece.faces, piece.uv = piece.faces[~gone], piece.uv[~gone]
        print(f'SLIP {piece.name}: {gone.sum()} of {len(gone)} covered faces cut, the rest sinks by at most '
              f'{1000. * np.linalg.norm(move, axis=1).max():.1f} mm', flush=True)


def lay_under(w, names, under, top, behind=.005, fade=.022):
    """Lower thin bands as a whole along the collar above them. Both faces go together, so no back shows.

    top: only below this height, metres. At the neck the dark collar lies on the skin and leaves no room. behind: how far
    below the inner side of the collar they lie. fade: how far beside the collar's edge the cloth still gives way, so that
    it comes up softly and does not cross the edge.
    """
    made = _cover(w, under)
    for piece in w.named(names):
        rows, cols, ring = piece.notes['grid']
        size = rows * cols
        middle = (piece.v[:size] + piece.v[size:2 * size]) / 2.
        thick = np.median(np.linalg.norm(piece.v[:size] - piece.v[size:2 * size], axis=1))
        co, n, _, _ = made['skin'].nearest(middle)
        high = g.dot(middle - co, n)
        beside = np.linalg.norm(middle - co - n * high[:, None], axis=1)
        down = np.clip(high + made['thick'] + behind + thick / 2., 0., .020) * g.step(fade, 0., beside) * (abs(high) < .03)
        down *= g.step(top + .03, top, middle[:, 2])
        move = -n * down[:, None]
        piece.v = piece.v + move[np.r_[np.arange(size), np.arange(size), ring]]
        print(f'LAY UNDER {under}: {piece.name}, at most {1000. * down.max():.1f} mm down', flush=True)


def tuck_edge(w, name, under, reach=.010, gap=.001):
    """Draw the open edge of a shell close under the collar sewn on it, where it peeps out beside it or stands behind it by up to `reach`."""
    made, piece, cover = w.shells[name], w.named(name)[0], _cover(w, under)
    ids = np.r_[np.concatenate(made['loops']), np.arange(len(made['v']), len(piece.v))]
    p = piece.v[ids]
    co, n, _, d = cover['skin'].nearest(p)
    beside = np.linalg.norm(p - co - n * g.dot(p - co, n)[:, None], axis=1)
    out = ((beside > .0005) | (d < -cover['thick'] - gap - .002)) & (np.linalg.norm(p - co, axis=1) < reach)
    piece.v[ids[out]] = (co - n * (cover['thick'] + gap))[out]
    print(f'TUCK EDGE {name}: {out.sum()} points drawn under {under}', flush=True)


def trim_edge(w, name, under, reach=.020):
    """Cut what of a shell stands beside the collar sewn on it, close to the shell's own open edge, where it would hang out as shreds.

    reach: how far from that edge. The cloth beyond the outer border of the collar has to lie farther off. What the collar
    covers stays.
    """
    made, piece = w.shells[name], w.named(name)[0]
    edge = np.unique(np.concatenate(made['loops']))
    co, n, _, _ = _cover(w, under)['skin'].nearest(piece.v)
    aside = np.linalg.norm(piece.v - co - n * g.dot(piece.v - co, n)[:, None], axis=1)
    near = np.array([np.linalg.norm(made['v'][edge] - q, axis=1).min() for q in piece.v])
    beyond = (aside > .0005) & (near < reach) & (np.linalg.norm(piece.v - co, axis=1) < 1.5 * reach)
    ids = np.where(piece.faces < 0, piece.faces[:, :1], piece.faces)
    gone = beyond[ids].any(axis=1)
    piece.faces, piece.uv = piece.faces[~gone], piece.uv[~gone]
    print(f'TRIM EDGE {name}: {gone.sum()} faces inside {under} cut', flush=True)


def even_out(w, name, most=.0015, pose='stance', rounds=6, only=None):
    """Take single dents and thorns out of a shell, in the pose in which it is seen. Broad folds stay.

    most: how far a point may stand off the middle of its neighbours, in metres. only: [x, y, z, reach] in the bind pose, the
    one place where it works. Points move, nothing else: their number, the faces and the UVs stay as they are.
    """
    b, made, piece = w.body, w.shells[name], w.named(name)[0]
    v, tri, count = made['v'], made['tri'], len(made['v'])
    inner = np.ones(count, bool)
    inner[np.concatenate(made['loops'])] = False
    if only:
        inner &= np.linalg.norm(v - only[:3], axis=1) < only[3]
    x = start = b.move(v, made['w'], pose)
    for _ in range(rounds):
        n = b.vertex_normals(x, tri)
        high = g.dot(x - _average(x, tri), n)
        x = x - n * (inner * .7 * (high - np.clip(high, -most, most)))[:, None]
    far = np.linalg.norm(x - start, axis=1)
    piece.v[:count] += b.unpose(x, made['w'], pose) - v
    made['v'], made['n'] = piece.v[:count].copy(), b.vertex_normals(piece.v[:count], tri)
    made['skin'] = g.Skin(made['v'], tri, made['w'])
    print(f'EVEN OUT {name}: {(far > .0005).sum()} points, at most {1000. * far.max():.1f} mm', flush=True)


def clear_behind(w, name, rim=.012, deep=.05, proud=.03):
    """Take away the sculpt that a finished panel hides, such as an old knot under a flap, so that nothing of it can come through.

    rim: what stays along the edges of the panel, metres. deep and proud: how far behind and before the panel it counts.
    """
    b, made = w.body, _cover(w, name)
    line = np.concatenate([g.lerp(made['v'][q], made['v'][np.roll(q, -1)], t) for q in made['loops'] for t in np.arange(8) / 8.])
    c = b.v[b.tri].mean(axis=1)
    look = np.flatnonzero((c > made['v'].min(axis=0) - deep).all(axis=1) & (c < made['v'].max(axis=0) + deep).all(axis=1)
                          & ~b.gone & ~b.head[b.tri].any(axis=1) & (b.neck[b.tri] < .6).all(axis=1))
    co, n, _, d = made['skin'].nearest(c[look])
    beside = np.linalg.norm(c[look] - co - n * g.dot(c[look] - co, n)[:, None], axis=1)
    edge = np.array([np.linalg.norm(line - q, axis=1).min() for q in co])
    out = look[(beside < .002) & (edge > rim) & (d > -deep) & (d < proud)]
    b.gone[out] = True
    print(f'CLEAR BEHIND {name}: {len(out)} faces of the sculpt', flush=True)


def settle(w, on, pieces=(), gap=.003, reach=.03, pose='stance', soft=.004, passes=8, arms=False, body=True):
    """Sink the body, and finished pieces such as trouser legs, below hanging panels where these rest on them in a pose.

    on: the panels. Cloth is draped over straight legs. In the stance a thigh turns, and the sculpted trousers come through
    the hem. reach: how far in front of a panel a point may stand and still belong under it. The points around give way too,
    so that no step shows below the hem. arms: also under a shell with sleeves, where a raised or crossed arm lifts the old
    jacket through it. A forearm that merely passes in front of the chest stays as it is: a point has to lie at that place
    of the shell in the bind pose, too. body=False: only the pieces give way.
    """
    b = w.body
    covers = []
    for name in on:
        made, piece = _cover(w, name), w.named(name)[0]
        count = len(made['v'])
        v = b.move(made['v'], g.dense(piece.w)[:count], pose)
        rim = np.concatenate([g.lerp(v[q], v[np.roll(q, -1)], t) for q in made['loops'] for t in np.arange(8) / 8.])
        covers.append((g.Skin(v, made['tri']), rim, made['thick'], made['v'][made['tri']].mean(axis=1)))

    def sunk(p, tri, free, rest=None):
        move = np.zeros_like(p)
        for skin, rim, thick, home in covers:
            look = np.flatnonzero(free & (p > skin.v.min(axis=0) - reach).all(axis=1) & (p < skin.v.max(axis=0) + reach).all(axis=1))
            if not len(look):
                continue
            co, n, face, d = skin.nearest(p[look])
            beside = np.linalg.norm(p[look] - co - n * g.dot(p[look] - co, n)[:, None], axis=1)
            near = (beside < .002) & (abs(d) < reach) & (d > -thick - gap)
            if rest is not None:
                near &= np.linalg.norm(home[face] - rest[look], axis=1) < .05
            near = np.flatnonzero(near)
            if not len(near):
                continue
            edge = np.array([np.linalg.norm(rim - q, axis=1).min() for q in co[near]])
            size = (d[near] + thick + gap) * g.step(0., soft, edge)
            deeper = size > np.linalg.norm(move[look[near]], axis=1)
            move[look[near][deeper]] = (-n[near] * size[:, None])[deeper]
        own = np.linalg.norm(move, axis=1)
        if not own.any():
            return move, own
        held, e = move.copy(), g.edges_of(tri)
        count = np.maximum(np.bincount(e.ravel(), minlength=len(p)), 1)[:, None]
        for _ in range(passes):
            mean = np.stack([np.bincount(e[:, 0], move[e[:, 1], k], len(p)) + np.bincount(e[:, 1], move[e[:, 0], k], len(p)) for k in range(3)], axis=1) / count
            move = np.where((np.linalg.norm(mean, axis=1) < own)[:, None], held, .5 * move + .5 * mean) * free[:, None]
        return move, own

    free = ~b.head & (b.neck < .6) & (arms | (b.arm < .1))      # head and bare neck never move, see same_head()
    for turn in range(5 if arms else 1):          # in a folded armpit a point that leaves the sleeve may come out of the flank
        move, own = sunk(b.move(b.v, b.w, pose), b.tri[~b.gone], free & body, b.v if arms else None)
        if turn and own.max() < .0005:
            break
        print(f'SETTLE body: {(own > 0).sum()} points under {len(covers)} panels, at most {1000. * own.max():.1f} mm', flush=True)
        if own.any():
            b.reshape(b.unpose(b.move(b.v, b.w, pose) + move, b.w, pose))
    for piece in w.named(list(pieces)) if pieces else ():
        t = g.dense(piece.w)
        p, q = b.move(piece.v, t, pose), piece.faces
        tri = np.concatenate((q[:, :3], q[q[:, 3] >= 0][:, [0, 2, 3]]))
        move, own = sunk(p, tri, np.ones(len(p), bool))
        piece.v = b.unpose(p + move, t, pose)
        print(f'SETTLE {piece.name}: {(own > 0).sum()} points, at most {1000. * own.max():.1f} mm', flush=True)
