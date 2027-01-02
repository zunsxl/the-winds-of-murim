"""Construction elements the landmark buildings share and the house library does not provide.

Lot-local metres, x east, y north, z = 0 on the finished ground floor. Walls run a -> b with the OUTSIDE on the right hand,
so a building outline listed counter-clockwise (seen from above) faces outward.
"""
from __future__ import annotations

import itertools
import math

import numpy as np

def noise(p, scale=1.0, seed=0.0):
    """Cheap repeatable value field in 0..1 for wear and stains. p is (n, 3)."""
    p = np.asarray(p, float) * scale + seed * 3.17
    a = np.sin(p[:, 0] * 1.31 + p[:, 1] * 1.93 + 1.7 * np.sin(p[:, 2] * 1.13 + seed)) + np.sin(p[:, 1] * 2.71 - p[:, 2] * 1.87 + p[:, 0] * .83)
    b = np.sin(p[:, 0] * 4.3 + 2.1 * np.sin(p[:, 2] * 2.9)) * np.sin(p[:, 1] * 3.7 + p[:, 2] * 4.9 + 1.3)
    return np.clip(.5 + a * .19 + b * .14, 0, 1)


def blotch(p, seed=0.0):
    """Irregular islands about a metre across, 0..1, with no visible direction."""
    q = np.asarray(p, float) + np.array([seed * 5.1, seed * 2.3, seed * 7.7])
    a = q[:, 0] + q[:, 1]
    w1, w2 = np.sin(a * 1.9 + 1.3 * np.sin(q[:, 2] * 2.3 + seed)), np.sin(q[:, 2] * 2.2 + 1.6 * np.sin(a * 1.5 + seed * 2))
    w3, w4 = np.sin(a * .73 - q[:, 2] * .51 + 2.0 * w1), np.sin(a * .41 + q[:, 2] * .93 + 1.4 * w2 + seed)
    return np.clip(.5 + .17 * (w1 + w2) * w4 + .24 * w3 * w4 + .1 * w1 * w2, 0, 1)


def step(x, lo, hi):
    t = np.clip((np.asarray(x, float) - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def breaks(lo, hi, cell, extra=()):
    """Subdivision values from lo to hi that always include the given ones."""
    marks = sorted({round(float(x), 5) for x in (lo, hi, *extra) if lo - 1e-6 <= x <= hi + 1e-6})
    out = [marks[0]]
    for a, b in zip(marks, marks[1:]):
        n = max(1, int(round((b - a) / cell)))
        out += [a + (b - a) * k / n for k in range(1, n + 1)]
    return out


def sheet(m, origin, eu, ev, us, vs, mat, holes=(), top=None, color=(0, 0, 0, 0), bow=0.0, grain=None, drip=0.0):
    """Subdivided plane with rectangular holes. Faces along eu x ev. top(u) clips the upper edge for gables.

    drip adds grime along sills and, when negative, under the top edge too, which hangs runs in the wall material."""
    o, eu, ev = np.asarray(origin, float), np.asarray(eu, float), np.asarray(ev, float)
    n = np.cross(eu, ev)
    verts, faces, seen, cols = [], [], {}, []
    rng = m.rng

    def vert(i, j):
        if (i, j) not in seen:
            v = vs[j] if top is None else min(vs[j], top(us[i]))
            edge = i in (0, len(us) - 1) or j in (0, len(vs) - 1)
            d = 0.0 if edge or not bow else rng.uniform(-bow, bow)
            for (a, b, c, e) in holes:
                if a - 1e-6 <= us[i] <= b + 1e-6 and c - 1e-6 <= v <= e + 1e-6:
                    d = 0.0
            seen[(i, j)] = len(verts)
            verts.append(o + eu * us[i] + ev * v + n * d)
            r_ = max([abs(drip) for (a, b, c, e) in holes if a - .12 <= us[i] <= b + .12 and abs(v - c) < 1e-4] or [0])
            edge_z = vs[-1] if top is None else top(us[i])
            cols.append(max(r_, -drip if v > edge_z - 1e-3 else 0))
        return seen[(i, j)]

    for i in range(len(us) - 1):
        for j in range(len(vs) - 1):
            cu, cv = (us[i] + us[i + 1]) / 2, (vs[j] + vs[j + 1]) / 2
            if any(a < cu < b and c < cv < e for (a, b, c, e) in holes):
                continue
            if top is not None:
                ta, tb = top(us[i]), top(us[i + 1])
                if vs[j] >= max(ta, tb) - 1e-6:
                    continue
                if vs[j] >= min(ta, tb) - 1e-6:
                    faces.append((vert(i, j), vert(i + 1, j), vert(i + 1, j + 1)) if tb > ta else (vert(i, j), vert(i + 1, j), vert(i, j + 1)))
                    continue
            faces.append((vert(i, j), vert(i + 1, j), vert(i + 1, j + 1), vert(i, j + 1)))
    if faces:
        col = np.tile(np.asarray(color, float), (len(verts), 1))
        col[:, 0] = np.clip(col[:, 0] + cols, 0, 1)
        return m.add(verts, faces, mat, color=col, grain=grain)
    return range(m.count, m.count)


def _reveals(m, at, eu, ez, out, ln, t, z0, z1, zt, us, top, end, holes, mat, color):
    """Everything that shows the thickness of a wall: jambs, sills and heads of its holes, its foot, head and ends."""
    def strip(p, q, facing):
        """Reveal quad band between two exterior-face points, spanning the thickness."""
        p, q = np.asarray(p, float), np.asarray(q, float)
        quad = np.array([p + out * t / 2, q + out * t / 2, q - out * t / 2, p - out * t / 2])
        nn = np.cross(quad[1] - quad[0], quad[2] - quad[0])
        m.add(quad if nn @ facing > 0 else quad[::-1], [(0, 1, 2, 3)], mat, color=color)

    for p, q, c, d in holes:
        if c > z0 + 1e-4:
            strip(at(p, c), at(q, c), ez)
        if top is None or d < zt - 1e-4:
            strip(at(p, d), at(q, d), -ez)
        strip(at(p, c), at(p, d), eu)
        strip(at(q, c), at(q, d), -eu)
    for p, q in _cut(0, ln, 0, 1, [(h[0], h[1], -1, 2) for h in holes if h[2] <= z0 + 1e-4]):
        strip(at(p, z0), at(q, z0), -ez)
    if top is None:
        strip(at(0, z1), at(ln, z1), ez)
    else:
        for u, v in zip(us, us[1:]):
            strip(at(u, top(u)), at(v, top(v)), ez)
    if end(0) > z0:
        strip(at(0, z0), at(0, end(0)), -eu)
    if end(ln) > z0:
        strip(at(ln, z0), at(ln, end(ln)), eu)


def _cover_strips(m, at, eu, out, sg, ln, t, z0, z1, top, holes, mat_, color):
    """Bevelled strips over the board joints of one face. sg: 1 outside, -1 inside."""
    k = max(1, int(round(ln / .27)))
    deg = math.degrees(math.atan2(eu[1], eu[0]))
    for i in range(k + 1):
        u = min(max(ln * i / k, .02), ln - .02)
        hi = z1 if top is None else top(u)
        for p, q in _cut(z0, hi, 0, 1, [(h[2], h[3], -1, 2) for h in holes if h[0] - .02 < u < h[1] + .02]):
            c_ = np.asarray(color, float)
            # bevelled so flat that a lamp behind the wall cannot light its edges
            tone = np.clip(c_ + (m.rng.uniform(-.05, .08), m.rng.uniform(0, .15), 0, 0), 0, 1)
            rib = np.array([[at(u, v) + eu * sg * x + out * sg * (t / 2 + y) for x, y in ((-.052, .001), (-.022, .015), (.022, .015), (.052, .001))] for v in (p, q)])
            m.add(rib.reshape(-1, 3), [(i, i + 1, i + 5, i + 4) for i in range(3)], mat_, color=tone, grain=(0, 0, 1))


def _wall_hulls(m, at, eu, out, ln, t, z0, z1, top, end, holes, peaks):
    """Collision for the solid parts between the holes."""
    yaw = math.degrees(math.atan2(eu[1], eu[0]))
    cuts = sorted({0.0, ln, *[x for h in holes for x in h[:2]]})
    for p, q in zip(cuts, cuts[1:]):
        mid = (p + q) / 2
        spans, lo = [], z0
        for h in sorted((h for h in holes if h[0] < mid < h[1]), key=lambda h: h[2]):
            if h[2] > lo + .02:
                spans.append((lo, h[2]))
            lo = h[3]
        hi = z1 if top is None else max(top(p), top(q))
        if top is not None and not any(h[0] < mid < h[1] for h in holes):
            pts = [at(u, z) + out * s * t / 2 for u in (p, q) for z in (z0, max(z0 + .05, end(u))) for s in (-1, 1)]
            pk = [k for k in peaks if p < k < q]
            pts += [at(k, top(k)) + out * s * t / 2 for k in pk for s in (-1, 1)]
            m.hull_points(pts)
            continue
        if hi > lo + .02:
            spans.append((lo, hi))
        for lo_, hi_ in spans:
            c_ = at(mid, (lo_ + hi_) / 2)
            m.hull_box(c_, (q - p, t, hi_ - lo_), yaw)


def wall(m, a, b, z0, z1, t=.24, ext="Plaster_Lime", inn="Plaster_Lime", holes=(), top=None, cell=.55, reveal=None, hull=True,
         color=(0, 0, 0, 0), in_color=(0, 0, 0, 1), bow=.006, peaks=(), drip=.42):
    """Solid wall with real openings and thickness. holes are (u0, u1, z0, z1) with u measured from a. top(u) shapes a gable."""
    a, b = np.array([*a, 0.0]), np.array([*b, 0.0])
    ln = float(np.linalg.norm(b - a))
    eu, ez = (b - a) / ln, np.array([0, 0, 1.0])
    out = np.array([eu[1], -eu[0], 0])
    holes = [tuple(map(float, h)) for h in holes]
    zt = z1 if top is None else max(top(u) for u in breaks(0, ln, .2, peaks))
    us = breaks(0, ln, cell, [x for h in holes for x in h[:2]] + list(peaks))
    vs = breaks(z0, zt, cell, [x for h in holes for x in h[2:]] + ([z1] if z1 < zt else []))
    sheet(m, a + out * t / 2, eu, ez, us, vs, ext, holes, top, color, bow, drip=drip)
    # the inner face runs the other way so that it faces the room
    sheet(m, a - out * t / 2 + eu * ln, -eu, ez, [ln - u for u in reversed(us)], vs, inn, [(ln - q, ln - p, c, d) for p, q, c, d in holes],
          None if top is None else (lambda u: top(ln - u)), in_color, bow)
    at = lambda u, z: a + eu * u + ez * z
    end = (lambda u: z1) if top is None else top
    _reveals(m, at, eu, ez, out, ln, t, z0, z1, zt, us, top, end, holes, reveal or inn, color)
    for mat_, sg, tone_ in ((ext, 1, color), (inn, -1, in_color)):   # plank walls are boards under cover strips, never a flat sheet
        if mat_.startswith("Timber"):
            _cover_strips(m, at, eu, out, sg, ln, t, z0, z1, top, holes, mat_, tone_)
    if hull:
        _wall_hulls(m, at, eu, out, ln, t, z0, z1, top, end, holes, peaks)


def _cut(u0, u1, v0, v1, holes):
    """Parts of the strip u0..u1 left after removing holes (u0, u1, v0, v1) that touch v0..v1."""
    parts = [(u0, u1)]
    for (a, b, c, d) in holes:
        if d <= v0 + .01 or c >= v1 - .01:
            continue
        parts = [s for (p, q) in parts for s in ((p, min(q, a)), (max(p, b), q)) if s[1] - s[0] > .03]
    return parts


def _plank_bed(m, p, q, ra, rb, joints, z, thick, swap, under, mat):
    """Strips inside one row of boards, so that no joint is an opening."""
    # the bed: strips under the joints only, too narrow to be taken for a floor
    strips = [(p, q, ra, ra + .02), (p, q, rb - .02, rb)] + [(max(p, u - .02), min(q, u + .02), ra, rb) for u in joints]
    for side, off in ((1, -min(.005, thick * .4)), (-1, -thick + min(.005, thick * .4))):       # seen from above and from below
        zb, up_ = (z - off, -side) if under else (z + off, side)
        for c, d, e, f in strips:
            face = np.array([(c, e, zb), (d, e, zb), (d, f, zb), (c, f, zb)], float)
            if swap:
                face = face[:, [1, 0, 2]]
            nn = np.cross(face[1] - face[0], face[2] - face[0])[2]
            m.add(face if nn * up_ > 0 else face[::-1], [(0, 1, 2, 3)], mat, color=(.7, 0, 0, 1))


def planks(m, x0, x1, y0, y1, z, along="x", mat="Timber_Worn", width=.24, thick=.045, holes=(), length=4.2, gap=.003, color=(0, 0, 0, 1),
           under=False, hull=True, lift=.0015, segs=3):
    """Laid boards with staggered butt joints. holes are (x0, x1, y0, y1). Top surface at z. under=True boards face down (ceilings).
    A bed runs inside every row, so that no joint is an opening for light or for the eye."""
    swap = along == "y"
    u0, u1, v0, v1 = (y0, y1, x0, x1) if swap else (x0, x1, y0, y1)
    hs = [(c, d, a, b) if swap else (a, b, c, d) for a, b, c, d in holes]
    r = m.rng
    rows = breaks(v0, v1, width, [e for h in hs for e in h[2:]])
    for ra, rb in zip(rows, rows[1:]):
        va, vb = ra + gap / 2, rb - gap / 2
        for p, q in _cut(u0, u1, ra, rb, hs):
            joints = [p]
            u = p + length * r.uniform(.35, 1)
            while u < q - .7:
                joints.append(u)
                u += length * r.uniform(.8, 1.1)
            joints.append(q)
            _plank_bed(m, p, q, ra, rb, joints, z, thick, swap, under, mat)
            for s, e in zip(joints, joints[1:]):
                dz, tone = r.uniform(-lift, lift), r.uniform(-.04, .06)
                s, e, ch = s + .001, e - .001, min(.003, (vb - va) * .08)
                us = np.linspace(s, e, max(2, int(segs * (e - s) / length) + 2))
                prof = [(va, z - thick), (va, z - ch), (va + ch, z), (vb - ch, z), (vb, z - ch), (vb, z - thick)]
                if under:
                    prof = [(va, z + thick), (va, z + ch), (va + ch, z), (vb - ch, z), (vb, z + ch), (vb, z + thick)]
                verts = [(vv, uu, zz + dz) if swap else (uu, vv, zz + dz) for uu in us for vv, zz in prof]
                k, f = len(prof), []
                for a in range(len(us) - 1):
                    for b in range(k):      # closed all round: decks and ceilings are seen from both sides
                        f.append((a * k + b, (a + 1) * k + b, (a + 1) * k + (b + 1) % k, a * k + (b + 1) % k))
                f += [tuple(range(k)), tuple(range((len(us) - 1) * k + k - 1, (len(us) - 1) * k - 1, -1))]
                if swap != under:
                    f = [tuple(reversed(x)) for x in f]
                col = np.tile(np.asarray(color, float), (len(verts), 1))
                col[:, 0] += tone
                m.add(verts, f, mat, color=np.clip(col, 0, 1), grain=(0, 1, 0) if swap else (1, 0, 0))
    if hull and not under:
        for c, d, e, f in rects(x0, x1, y0, y1, holes):
            m.hull_box(((c + d) / 2, (e + f) / 2, z - .1), (d - c, f - e, .2))


def rects(x0, x1, y0, y1, holes):
    """Rectangle minus holes, as a small set of rectangles."""
    xs = sorted({x0, x1, *[min(max(v, x0), x1) for h in holes for v in h[:2]]})
    out = []
    for a, b in zip(xs, xs[1:]):
        mid = (a + b) / 2
        parts = [(y0, y1)]
        for h in holes:
            if h[0] < mid < h[1]:
                parts = [s for (p, q) in parts for s in ((p, min(q, h[2])), (max(p, h[3]), q)) if s[1] - s[0] > .02]
        for p, q in parts:
            if out and abs(out[-1][1] - a) < 1e-6 and out[-1][2:] == (p, q):
                out[-1] = (out[-1][0], b, p, q)
            else:
                out.append((a, b, p, q))
    return out


def joists(m, x0, x1, y0, y1, ztop, along="x", spacing=.62, w=.11, h=.2, holes=(), mat="Timber_Dark"):
    """Floor joists seen from below. Members run along the given axis, cut round openings."""
    swap = along == "y"
    u0, u1, v0, v1 = (y0, y1, x0, x1) if swap else (x0, x1, y0, y1)
    hs = [(c, d, a, b) if swap else (a, b, c, d) for a, b, c, d in holes]
    n = max(1, int(round((v1 - v0) / spacing)))
    for i in range(n + 1):
        v = v0 + (v1 - v0) * i / n
        for p, q in _cut(u0, u1, v - w / 2, v + w / 2, hs):
            a, b = ((v, p, ztop - h / 2), (v, q, ztop - h / 2)) if swap else ((p, v, ztop - h / 2), (q, v, ztop - h / 2))
            m.beam(a, b, w * m.rng.uniform(.92, 1.06), h, mat, .008, (.12, 0, 0, 1))


def storey_floor(m, x0, x1, y0, y1, z, holes=(), board="y", mat="Timber_Worn", ceiling=True, girder=None, jh=.2, color=(0, 0, 0, 1)):
    """Upper floor as built: boards on top, joists across, soffit boards between them. Everything has thickness."""
    planks(m, x0, x1, y0, y1, z, board, mat, holes=holes, color=color)
    joists(m, x0, x1, y0, y1, z - .045, "x" if board == "y" else "y", holes=holes, h=jh)
    if ceiling:
        planks(m, x0, x1, y0, y1, z - .062, board, "Timber_Dark", .3, .012, holes, under=True, hull=False, segs=1, length=6, color=(.15, 0, 0, 1))


def stone_run(m, a, b, z0, z1, depth=.4, course=.32, mat="Stone_Ashlar", lengths=(.6, 1.15), out=.0, bevel=.018, rough=.008, batter=0.0,
              color=(.1, 0, .1, 0), core=True, hull=True, skip=()):
    """Courses of separate dressed stones along a -> b with the face on the right. skip lists (u0, u1, ztop) gaps for doors."""
    a3, b3 = np.array([*a, 0.0]), np.array([*b, 0.0])
    ln = float(np.linalg.norm(b3 - a3))
    if ln < .05 or z1 - z0 < .04:
        return
    eu = (b3 - a3) / ln
    n = np.array([eu[1], -eu[0], 0])
    yaw = math.degrees(math.atan2(eu[1], eu[0]))
    r = m.rng
    rows = max(1, int(round((z1 - z0) / course)))
    hts = np.array([r.uniform(.85, 1.15) for _ in range(rows)])
    hts *= (z1 - z0) / hts.sum()
    z = z0
    for k, h in enumerate(hts):
        off = batter * (z1 - z - h / 2)
        u = 0.0
        while u < ln - .01:
            w = min(r.uniform(*lengths) * (.6 if k % 2 and u == 0 else 1), ln - u)
            if ln - u - w < lengths[0] * .45:
                w = ln - u
            for p, q in _cut(u, u + w, 0, 1, [(s, e, -1, 2) for s, e, zt in skip if z + h / 2 < zt]):
                d = depth * r.uniform(.94, 1.0)
                c = a3 + eu * (p + q) / 2 + n * (out + off - d / 2 + r.uniform(-rough, rough)) + np.array([0, 0, z + h / 2])
                tone = r.uniform(-.06, .12)
                m.box(c, (q - p - .006, d, h - .006), mat, yaw + r.uniform(-.25, .25), bevel, np.clip(np.asarray(color) + (tone, 0, tone * .4, 0), 0, 1))
            u += w
        z += h
    if core:
        for p, q in _cut(0, ln, 0, 1, [(s, e, -1, 2) for s, e, _ in skip]):
            c = a3 + eu * (p + q) / 2 + n * (out - depth * .55) + np.array([0, 0, (z0 + z1) / 2 - .01])
            m.box(c, (q - p, depth * .8, z1 - z0 - .02), "Stone_Ashlar", yaw, 0, (.6, 0, .3, 0))
    if hull:
        for p, q in _cut(0, ln, 0, 1, [(s, e, -1, 2) for s, e, _ in skip]):
            c = a3 + eu * (p + q) / 2 + n * (out - depth / 2) + np.array([0, 0, (z0 + z1) / 2])
            m.hull_box(c, (q - p, depth + 2 * batter * 0, z1 - z0), yaw)


def flags(m, x0, x1, y0, y1, z, mat="Stone_Paver", size=(.75, 1.25), row=.62, thick=.09, color=(0, .1, 0, 1), holes=(), hull=True, along="x",
          rough=.003, bevel=.012):
    """Flagstones in broken courses. Top at z."""
    swap = along == "y"
    u0, u1, v0, v1 = (y0, y1, x0, x1) if swap else (x0, x1, y0, y1)
    hs = [(c, d, a, b) if swap else (a, b, c, d) for a, b, c, d in holes]
    r = m.rng
    rows = breaks(v0, v1, row, [e for h in hs for e in h[2:]])
    for ra, rb in zip(rows, rows[1:]):
        w = rb - ra
        for p, q in _cut(u0, u1, ra, rb, hs):
            u = p
            while u < q - .01:
                s = min(r.uniform(*size), q - u)
                if q - u - s < size[0] * .5:
                    s = q - u
                cu, cv = u + s / 2, (ra + rb) / 2
                tone = r.uniform(0, .12)
                dims = (w - .008, s - .008, thick) if swap else (s - .008, w - .008, thick)
                m.box((cv, cu, z - thick / 2 + r.uniform(-rough, rough)) if swap else (cu, cv, z - thick / 2 + r.uniform(-rough, rough)),
                      dims, mat, 0, bevel, np.clip(np.asarray(color) + (tone, 0, 0, 0), 0, 1))
                u += s
    if hull:
        for c, d, e, f in rects(x0, x1, y0, y1, holes):
            m.hull_box(((c + d) / 2, (e + f) / 2, z - .12), (d - c, f - e, .24))


def platform_steps(m, edge, outward, width, height, going=.3):
    """Solid side steps up to an existing stage or dais. edge is the upper lip, parallel to local Y."""
    from tools.shuangjin.arch.joinery import MAX_RISE
    x, y, top = edge
    n = math.ceil(height / MAX_RISE)
    if n < 2 or outward not in (-1, 1):
        raise ValueError("Platform steps need at least two rises and an outward sign")
    base, rise = top - height, height / n
    for k in range(1, n):
        cx = x + outward * (n - k - .5) * going
        h = k * rise - .035
        m.box((cx, y, base + h / 2), (going, width - .04, h), "Timber_Dark", 0, .006, (.15, .1, 0, 1))
        m.box((cx + outward * .009, y, base + h + .0175), (going + .018, width, .035),
              "Timber_Worn", 0, .008, (.08, .6, 0, 1), grain=(0, 1, 0))
    foot = x + outward * (n - 1) * going
    m.hull_points([(u, y + s * width / 2, z) for s in (-1, 1)
                   for u, z in ((foot, base), (x, base), (x, top))])


def stone_steps(m, foot, direction, width, n, rise, going, base=0.0, mat="Stone_Step", cheeks=.38, color=(.1, .1, .08, 0), hull=True, landing=0.0, block=None):
    """Solid public steps. foot = centre of the lowest riser at ground level. The nth riser reaches the landing."""
    from tools.shuangjin.arch.joinery import MAX_RISE
    if not 0 < rise <= MAX_RISE + 1e-9:
        raise ValueError(f"{m.name}: invalid stone rise {rise:g} m")
    f, d = np.asarray(foot, float), np.array([*unit(direction), 0.0])
    s = np.array([-d[1], d[0], 0])
    up = np.array([0, 0, 1.0])
    yaw = math.degrees(math.atan2(d[1], d[0]))
    block = block or m.box
    r = m.rng
    run = (n - 1) * going
    for k in range(1, n + (1 if landing else 0)):
        depth = going + .1 if k < n else landing
        z = k * rise
        u, half = -width / 2, width / 2
        while u < half - .01:
            w = min(r.uniform(1.0, 1.9), half - u)
            if half - u - w < .6:
                w = half - u
            centre = abs(u + w / 2) / half
            c = f + d * ((k - 1) * going + depth / 2 - .02) + s * (u + w / 2) + up * (z - rise / 2 - .05 + r.uniform(-.003, .003))
            g = .55 * max(0, 1 - centre) + .1
            bevel = .01 if landing else .02
            block(c, (depth + .02, w - .006, rise + .1), mat, yaw + r.uniform(-.15, .15), bevel, np.clip(np.asarray(color) + (r.uniform(0, .1), g, 0, 0), 0, 1), (0, 1, 0))
            u += w
        if base:
            # The alley landings have no cheeks. Bed the stones to both walls with a continuous course,
            # including the joint between opposing flights. Leave the usual overhang on open stoops.
            setback, bed = (0, width + .06) if landing else (.08, width - .04)
            m.box(f + d * ((k - 1) * going + depth / 2 + setback) + up * ((z - rise + base) / 2 - .05),
                  (depth, bed, max(.05, z - rise - base)), "Stone_Ashlar", yaw, 0, (.5, 0, .3, 0))
    if cheeks:
        for sg in (-1, 1):
            o = s * sg * (width / 2 + cheeks / 2)
            lo, hi = f - d * .28 + o, f + d * run + o + up * (n * rise)
            prof = [lo + up * (base - .1), lo + up * .2, hi + up * .1, hi + up * .1 + d * .25, hi + d * .25 + up * (base - .1 - n * rise)]
            v = [p + s * q * cheeks / 2 for q in (-1, 1) for p in prof]
            k = len(prof)
            fc = [tuple(range(k)), tuple(range(2 * k - 1, k - 1, -1))] + [(i, i + k, (i + 1) % k + k, (i + 1) % k) for i in range(k)]
            ids = m.add(v, fc, "Stone_Ashlar", color=(.15, .1, .15, 0))
            _orient(m, len(fc))
            m.hull_points(v)
            q0, q1 = lo + up * .235, hi + up * .135
            m.beam(q0 - unit(q1 - q0) * .04, q1, cheeks + .07, .09, "Stone_Step", .02, (.1, .25, .05, 0))
    if hull:
        w = s * width / 2
        top = f + d * run + up * (n * rise)
        m.hull_points([f + w - d * going * .5, f - w - d * going * .5, f + w - up * .3, f - w - up * .3, top + w, top - w, top + w + d * max(.05, landing), top - w + d * max(.05, landing),
                       top + w - up * (n * rise + .3), top - w - up * (n * rise + .3)])
    return f + d * run + up * (n * rise)


def _orient(m, count):
    """Flip the last closed solid if it was wound inside out."""
    pos = m.v[-1]
    base = m.count - len(pos)
    vol = 0.0
    for f in m.faces[-count:]:
        p = [pos[i - base] for i in f]
        for i in range(1, len(p) - 1):
            vol += float(np.dot(p[0], np.cross(p[i], p[i + 1])))
    if vol < 0:
        for i in range(len(m.faces) - count, len(m.faces)):
            m.faces[i] = tuple(reversed(m.faces[i]))
            m.fuv[i] = m.fuv[i][::-1]


def solid(m, bottom, top, mat, color=(0, 0, 0, 0), hull=False):
    """Closed prism between two matching point loops."""
    b, t = np.asarray(bottom, float), np.asarray(top, float)
    n = len(b)
    f = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
    m.add(np.vstack([b, t]), f, mat, color=color)
    _orient(m, len(f))
    if hull:
        m.hull_points(np.vstack([b, t]))


def square_post(m, x, y, z0, z1, w=.32, mat="Timber_Dark", shoe=.22, bevel=.025, color=(.1, .1, 0, 1), hull=True, shoe_mat="Stone_Ashlar"):
    """Heavy squared post on a dressed stone shoe, worn at hand height."""
    zs = z0 + shoe
    if shoe:
        s = w * 1.7
        solid(m, [(x - s / 2, y - s / 2, z0 - .02), (x + s / 2, y - s / 2, z0 - .02), (x + s / 2, y + s / 2, z0 - .02), (x - s / 2, y + s / 2, z0 - .02)],
              [(x - w * .62, y - w * .62, zs), (x + w * .62, y - w * .62, zs), (x + w * .62, y + w * .62, zs), (x - w * .62, y + w * .62, zs)], shoe_mat, (.25, .15, .2, color[3]))
    cuts = [zs, zs + .35, zs + .95, zs + 1.6, z1]
    cuts = [c for c in cuts if c < z1 - .1] + [z1]
    h, b = w / 2, bevel
    prof = [(-h + b, -h), (h - b, -h), (h, -h + b), (h, h - b), (h - b, h), (-h + b, h), (-h, h - b), (-h, -h + b)]
    v = [(x + p, y + q, c) for c in cuts for p, q in prof]
    f = [(k * 8 + i, k * 8 + (i + 1) % 8, (k + 1) * 8 + (i + 1) % 8, (k + 1) * 8 + i) for k in range(len(cuts) - 1) for i in range(8)]
    f += [tuple(reversed(range(8))), tuple((len(cuts) - 1) * 8 + i for i in range(8))]
    col = np.tile(np.asarray(color, float), (len(v), 1))
    zz = np.repeat(cuts, 8)
    col[:, 0] += .35 * (1 - step(zz, zs, zs + .6))
    col[:, 1] += .3 * np.exp(-((zz - z0 - 1.15) / .4) ** 2)
    m.add(v, f, mat, color=np.clip(col, 0, 1), grain=(0, 0, 1))
    if hull:
        m.hull_box((x, y, (z0 + z1) / 2), (w, w, z1 - z0))


def brace(m, post, z_low, z_high, reach, direction, w=.13, h=.17, mat="Timber_Dark", color=(.1, 0, 0, 1)):
    """Knee brace from a post up to a beam."""
    d = np.array([*unit(direction), 0])
    p = np.array([*post, 0.0])
    m.beam(p + d * .06 + (0, 0, z_low), p + d * reach + (0, 0, z_high), w, h, mat, .012, color)


def curtain(m, a, b, z0, z1, mat, folds=9, depth=.07, thick=.008, color=(.05, 0, 0, 1), gather=0.0):
    """Hanging cloth with real folds and a loose hem."""
    a, b = np.array([*a, 0.0]), np.array([*b, 0.0])
    d = b - a
    ln = float(np.linalg.norm(d))
    d /= ln
    n = np.array([-d[1], d[0], 0])
    cols, rows, r = folds * 6 + 1, 7, m.rng
    ph = [r.uniform(-.5, .5) for _ in range(folds + 2)]
    pts = np.zeros((rows, cols, 3))
    for i in range(rows):
        t = i / (rows - 1)
        for j in range(cols):
            u = j / (cols - 1)
            w = u * folds * 2 * math.pi + ph[int(u * folds)] * .5
            dd = depth * (.45 + .55 * (1 - t) ** .7) * math.sin(w)
            c = ln * (u + gather * (1 - t) * (.5 - u))
            pts[i, j] = a + d * c + n * dd + np.array([0, 0, z0 + (z1 - z0) * t + (.015 * math.sin(w * .5) if i == 0 else 0)])
    sway = np.repeat(np.linspace(1, 0, rows) ** 1.5, cols) * .45
    ids = m.grid(pts, mat, color, thick)
    m.paint(lambda p, c: np.column_stack([c[:, :2], np.resize(sway, len(c)), c[:, 3]]), ids)


def rope(m, pts, r=.016, mat="Rope", n=6, sag=0.0, color=(.1, .1, 0, 1)):
    pts = [np.asarray(p, float) for p in pts]
    if sag and len(pts) == 2:
        a, b = pts
        pts = [a + (b - a) * t + np.array([0, 0, -sag * 4 * t * (1 - t)]) for t in np.linspace(0, 1, 9)]
    ang = np.linspace(0, 2 * math.pi, n, endpoint=False)
    m.sweep([(r * math.cos(q), r * math.sin(q)) for q in ang], pts, mat, color=color)


def lantern(m, at, r=.21, h=.46, mat="Paper_Lantern_Red", ribs=12, drop=.3):
    """Ribbed oiled-paper lantern hanging from the given point. Returns where to put the light."""
    x, y, z = at
    top = z - drop
    prof = [(r * .52, 0), (r * .78, h * .1), (r * .97, h * .3), (r, h * .5), (r * .97, h * .7), (r * .78, h * .9), (r * .52, h)]
    prof = [(a, top - h + b) for a, b in prof]
    m.lathe(prof, (x, y, 0), mat, ribs * 2, (.1, 0, 0, 1))
    for k in range(ribs):
        q = 2 * math.pi * k / ribs
        path = [(x + (a + .004) * math.cos(q), y + (a + .004) * math.sin(q), b) for a, b in prof]
        m.sweep([(-.004, -.003), (.004, -.003), (.004, .004), (-.004, .004)], path, "Bamboo", up=(math.cos(q), math.sin(q), .01), color=(.2, 0, 0, 1))
    for zz in (top - h, top):
        m.cylinder((x, y, zz - .022), (x, y, zz + .022), r * .56, None, 16, "Timber_Dark", True, (.1, 0, 0, 1))
    m.cylinder((x, y, top), (x, y, z), .008, None, 6, "Rope", False, (.1, 0, 0, 1))
    m.cylinder((x, y, top - h - .24), (x, y, top - h - .02), .035, .012, 8, "Cloth_Ochre", True, (.1, 0, 0, 1))
    return (x, y, top - h - .32)     # below the shade and tassel, where the paper does not block its own light


def slots_of(m):
    """Material index of every vertex (primitives never share vertices between slots)."""
    idx = np.fromiter(itertools.chain.from_iterable(m.faces), dtype=np.int64)
    lens = np.fromiter(map(len, m.faces), dtype=np.int64)
    out = np.zeros(m.count, int)
    out[idx] = np.repeat(np.asarray(m.fmat), lens)
    return out


def finish(m, eaves, tide=None, damp=.5, hearth=(), traffic=(), base=0.0, seed=1.0, moss=.5, age=1.0, foot=None, loss=1.0, indoors=.4):
    """Weather every vertex. eaves: (x0, x1, y0, y1, z) dry volumes under a roof edge. Rain drifts in below the drip line.

    traffic: (points, width) polylines that polish floors. hearth: (x, y, z, radius) soot sources. base: grade level.
    tide: height of a flood or salt mark. age scales plaster staining and loss. foot: where plaster starts above a stone base. loss scales fallen plaster.
    indoors: how much of that ageing reaches indoor plaster, low for fresh lime.
    """
    mats = slots_of(m)
    is_ = lambda *names: np.isin(mats, [m.slots.index(q) for q in names if q in m.slots])
    plaster, roof, timber = is_("Plaster_Lime", "Plaster_Damp"), is_("Tile_Roof", "Tile_Ridge"), is_("Timber_Dark", "Timber_Worn")
    hung = is_("Cloth_Flax", "Cloth_Indigo", "Cloth_Ochre", "Cloth_Sail", "Rope", "Straw", "Paper_Lantern", "Paper_Lantern_Red")   # B means sway or lamp off there

    def paint(p, c):
        c = c.copy()
        dry = np.zeros(len(p))
        for x0, x1, y0, y1, z in eaves:
            inside = np.minimum.reduce([p[:, 0] - x0, x1 - p[:, 0], p[:, 1] - y0, y1 - p[:, 1]])
            reach = .12 + np.maximum(0, z - p[:, 2]) * .26
            dry = np.maximum(dry, np.where(p[:, 2] < z + .25, step(inside, reach * .55, reach * 1.25), 0))
        given = c[:, 3]
        shelter = np.where(given >= .99, dry, np.maximum(given * dry, dry * .98))
        c[:, 3] = np.where(roof, given, shelter)
        n1, n2 = noise(p, .8, seed), noise(p, 2.6, seed + 3)
        low = p[:, 2] - base
        wet = 1 - c[:, 3]
        splash = np.exp(-np.maximum(0, low) / .55)
        w_ = ~roof
        c[w_, 0] += (wet * splash * (.35 + .35 * n2) * (1 + damp) + (1 - wet) * .10 * n1 + wet * .16 * n1)[w_]
        c[w_ & ~hung, 2] += (moss * wet * np.clip(splash * (n1 - .3) * 1.8, 0, .8))[w_ & ~hung]
        if plaster.any():
            q = p[plaster]
            along = q[:, 0] * .93 + q[:, 1] * 1.07
            streak = np.clip(.5 + .3 * np.sin(along * 7.1 + 1.9 * np.sin(q[:, 2] * .9 + along)) + .3 * np.sin(along * 17.3 + 1.1 * np.sin(q[:, 2] * 1.7)), 0, 1)
            lo, w = low[plaster], wet[plaster]
            open_ = np.where(given[plaster] >= .99, indoors, .85 + .15 * w)
            lf = lo if foot is None else np.where(lo > foot - base - .1, p[plaster][:, 2] - foot, lo)
            rise = 1 - step(lf, .05, .4 + 1.2 * n1[plaster])
            c[plaster, 0] += age * open_ * (.5 * step(streak, .4, .95) * (.3 + .7 * n1[plaster]) + .6 * rise + .24 * n2[plaster])
            c[plaster, 1] = c[plaster, 1] * .4 + np.minimum(.75, .5 * loss * open_ ** 2 * step(blotch(q, seed) + .2 * np.exp(-np.maximum(0, lf) / .8), .58, .86))
            c[plaster, 2] += moss * w * .55 * step(rise * n2[plaster], .3, .7)
        c[timber, 1] += .12 * wet[timber] * n2[timber]
        if tide is not None:
            c[w_, 0] += (.45 * (1 - step(p[:, 2], tide - .25, tide + .3 * n1)))[w_]
        for hx, hy, hz, hr in hearth:
            q = np.sqrt((p[:, 0] - hx) ** 2 + (p[:, 1] - hy) ** 2 + (np.maximum(0, hz - p[:, 2]) * 1.5) ** 2 + (np.maximum(0, p[:, 2] - hz) * .55) ** 2)
            c[:, 0] += .8 * (1 - step(q, hr * .3, hr)) * (.7 + .5 * n2)
        for pts, w in traffic:
            pts = np.asarray(pts, float)
            best = np.full(len(p), 9.0)
            for a, b in zip(pts, pts[1:]):
                d = b[:2] - a[:2]
                t = np.clip(((p[:, :2] - a[:2]) @ d) / max(1e-9, d @ d), 0, 1)
                near = np.linalg.norm(p[:, :2] - (a[:2] + t[:, None] * d), axis=1)
                za = a[2] + (b[2] - a[2]) * t
                best = np.minimum(best, np.where(np.abs(p[:, 2] - za) < .09, near, 9))
            c[:, 1] += .55 * (1 - step(best, w * .2, w * .62))
        return c
    m.paint(paint)


def moonbeam(m, a, b, w=.3, h=.44, camber=.09, mat="Timber_Dark", color=(.12, 0, 0, 1), n=8):
    """Cambered tie beam with rounded shoulders, slightly slimmer at the tenons."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    prof = [(-w * .32, -h / 2), (w * .32, -h / 2), (w / 2, -h * .3), (w / 2, h * .28), (w * .3, h / 2), (-w * .3, h / 2), (-w / 2, h * .28), (-w / 2, -h * .3)]
    path = [a + (b - a) * t + np.array([0, 0, camber * math.sin(math.pi * t)]) for t in np.linspace(0, 1, n + 1)]
    m.sweep(prof, path, mat, color=color, scale=lambda t: .84 + .16 * min(1, 6 * min(t, 1 - t)))


def truss(m, roof, at, lo, hi, z_tie, axis="y", w=.28, h=.42, camber=.08, levels=(.64, .32), centre=0.0, half=None, mat="Timber_Dark", tie=True):
    """Raised-beam roof frame in the plane `at`, spanning lo..hi across the ridge. Struts carry the purlin lines up to roof.under."""
    P = (lambda u, z: np.array([u, at, z])) if axis == "y" else (lambda u, z: np.array([at, u, z]))
    under = (lambda u: float(roof.under(u, at))) if axis == "y" else (lambda u: float(roof.under(at, u)))
    if tie:
        moonbeam(m, P(lo, z_tie), P(hi, z_tie), w, h, camber, mat)
    half = half or (hi - lo) / 2
    below = z_tie + h / 2
    c = (.14, 0, 0, 1)
    for lv in levels:
        x0, x1 = max(lo + .2, centre - half * lv), min(hi - .2, centre + half * lv)
        z = min(under(x0), under(x1)) - .16
        hh = h * .8
        for x in (x0, x1):
            zb = z - hh
            m.cylinder(P(x, below - .03), P(x, zb + .04), .125, .105, 12, mat, False, c)
            m.box(P(x, below + .05), (.42, .3, .14) if axis == "y" else (.3, .42, .14), mat, 0, .03, c)
            m.box(P(x, z + .02), (.34, .2, .24) if axis == "y" else (.2, .34, .24), mat, 0, .03, c)
        moonbeam(m, P(x0 - .3, z - hh / 2), P(x1 + .3, z - hh / 2), w * .85, hh, camber * .6, mat, c)
        below = z
    top = under(centre)
    m.cylinder(P(centre, below - .03), P(centre, top - .1), .12, .1, 12, mat, False, c)
    m.box(P(centre, below + .05), (.42, .3, .14) if axis == "y" else (.3, .42, .14), mat, 0, .03, c)
    for sg in (-1, 1):  # inverted-V struts steady the ridge
        x = centre + sg * half * levels[-1] * .72
        m.beam(P(x, below - .02), P(centre + sg * .06, top - .22), .1, .14, mat, .01, c)


def rail_line(m, a, b, z, w=.1, h=.16, mat="Timber_Dark", color=(.1, 0, 0, 0), proud=0.0, bevel=.01):
    """Horizontal timber on a wall face from a to b (2D), offset outward by proud."""
    a, b = np.array([*a, 0.0]), np.array([*b, 0.0])
    d = unit(b - a)
    n = np.array([d[1], -d[0], 0]) * proud
    m.beam(a + n + (0, 0, z), b + n + (0, 0, z), w, h, mat, bevel, color)


def facing(a, b):
    """Length, along vector, outward vector and joinery yaw of a wall line whose outside is on the right."""
    a, b = np.array([*a[:2], 0.0]), np.array([*b[:2], 0.0])
    ln = float(np.linalg.norm(b - a))
    eu = (b - a) / ln
    n = np.array([eu[1], -eu[0], 0])
    return a, ln, eu, n, math.degrees(math.atan2(n[0], -n[1]))


def _bay_dado(m, P, runs, w, z0, sill, t, dado, deg, ex, shelter):
    """Panelled dado and sill under the sashes, one length per run of panels."""
    for i0, i1 in runs:
        c_, l_ = (i0 + i1) * w / 2, (i1 - i0) * w
        m.box(P(c_, z0 + sill / 2), (l_, t * .4, sill), dado, deg, 0, ex)
        for i in range(i0, i1 + 1):
            u = min(max(i * w, i0 * w + .05), i1 * w - .05)
            m.box(P(u, z0 + sill / 2), (.09, t, sill), "Timber_Dark", deg, .008, ex)
        for zz, h in ((.09, .18), (sill * .62, .07)):
            m.box(P(c_, z0 + zz), (l_, t * .92, h), "Timber_Dark", deg, .008, (ex[0] + (.25 if zz < .2 else 0), .1, 0, shelter))
        m.box(P(c_, z0 + sill), (l_, t + .1, .1), "Timber_Dark", deg, .012, (.1, .35, 0, shelter))
        m.hull_box(P(c_, z0 + sill / 2), (l_, t, sill), deg)


def screen_bay(m, a, b, z0, z1, n=3, sill=.9, head=2.6, pattern="grid", paper=True, opened=(), transom=.45, upper="Plaster_Lime", upper_in=None,
               top=None, ajar=38, dado="Timber_Dark", out=0.0, shelter=1.0, t=.12, walk=None):
    """Timber window bay between two posts: panelled dado, sill, sashes, transom light, infill above. opened lists propped or missing sashes.

    opened entries: index -> sash propped open, -index-1 -> sash taken out. walk=(i, j) leaves panels i..j-1 out down to the floor.
    """
    from tools.shuangjin.arch import joinery as jn
    a, ln, eu, o, yaw = facing(a, b)
    a = a + o * out
    deg = math.degrees(math.atan2(eu[1], eu[0]))
    ex, dry = (.12, .05, 0, shelter), (.08, .05, 0, 1)
    P = lambda u, z, q=0.0: a + eu * u + o * q + np.array([0, 0, z])
    w = ln / n
    runs = [(0, n)] if not walk else [r for r in ((0, walk[0]), (walk[1], n)) if r[1] > r[0]]
    if sill > .15:
        _bay_dado(m, P, runs, w, z0, sill, t, dado, deg, ex, shelter)
    if walk:
        for i in walk:
            if 0 < i < n:
                m.box(P(i * w, z0 + head / 2), (.12, t + .06, head), "Timber_Dark", deg, .012, (.1, .35, 0, shelter))
    lo = sill + .05 if sill > .15 else .03
    tone = jn.paper_tone(m)
    for i in range(n):
        u = (i + .5) * w
        if -i - 1 in opened or (walk and walk[0] <= i < walk[1]):
            continue
        if i in opened:
            first = len(m.v)
            jn.awning_sash(m, *P(u, z0 + lo), w - .05, head - lo - .02, yaw, open=ajar, pattern=pattern, sheet_tone=tone)
            sash_hull(m, first, eu)
        else:
            if opened:
                m.hull_box(P(u, z0 + (lo + head) / 2), (w, .08, head - lo), deg)
            jn.lattice(m, *P(u, z0 + lo), w + .002, head - lo - .002, yaw, pattern=pattern, paper=paper, skirt=0 if sill > .15 else .85, sheet_tone=tone)
    if not opened:
        for i0, i1 in runs:
            m.hull_box(P((i0 + i1) * w / 2, z0 + (lo + head) / 2), ((i1 - i0) * w, .08, head - lo), deg)
    m.box(P(ln / 2, z0 + head + .06), (ln, t + .08, .14), "Timber_Dark", deg, .012, ex)
    base = head + .13
    if transom and (z1 - z0) > base + transom + .1:
        k = n
        for i in range(k):
            jn.lattice(m, *P((i + .5) * ln / k, z0 + base), ln / k + .002, transom, yaw, pattern="bars", paper=False)
        m.box(P(ln / 2, z0 + base + transom + .05), (ln, t + .04, .1), "Timber_Dark", deg, .01, ex)
        base += transom + .1
    if top is not None or z1 - z0 > base + .06:
        p, q = P(0, 0), P(ln, 0)
        wall(m, p[:2], q[:2], z0 + base, z1, t * .8, upper, upper_in or upper, top=top, cell=.6, color=ex, in_color=dry, bow=.003)


def sash_hull(m, first, along):
    """Collision for a propped sash, a box round the lattice just drawn. first: length of m.v before it. The prop stick comes last."""
    p = np.concatenate(m.v[first:-1])
    c, x = p.mean(0), np.array([*along[:2], 0.0])
    flat = p - c - np.outer((p - c) @ x, x)
    up = np.linalg.svd(flat, full_matrices=False)[2][0]
    axes = np.stack([x, up, np.cross(x, up)])
    q = (p - c) @ axes.T
    lo, hi = q.min(0), q.max(0)
    m.hull_points([c + np.array([a, b, d]) @ axes for a in (lo[0], hi[0]) for b in (lo[1], hi[1]) for d in (lo[2], hi[2])])


def solid_bay(m, a, b, z0, z1, openings=(), ext="Plaster_Lime", inn="Plaster_Lime", t=.24, top=None, peaks=(), color=(.05, 0, 0, 0), dado=None, cell=.45,
              frame=True, in_color=(.05, 0, 0, 1), hull=True):
    """Plaster or plank wall with framed openings. openings: (u0, u1, z0, z1, fill) with fill bars|grid|steps|paper|shutter|open|door|leaf|leafback.

    leaf takes a pair of swung doors. Its clear width is the opening rounded down to 20 cm. The wall is cut 5 cm wider on each side and
    stops close the gap on the outer side, so leaves hung on the inner face (Landmark.door, wall=t) swing past the jambs. leafback is for a
    pair that opens towards the outer face of the wall as drawn from a to b."""
    from tools.shuangjin.arch import joinery as jn
    fit = lambda o: (o[0] + o[1]) / 2 + np.array([-1, 1]) * (int((o[1] - o[0]) / .2 + 1e-6) * .1 + REBATE)
    back = [o[4] == "leafback" for o in openings]
    openings = [(*map(float, fit(o)), *o[2:4], "leaf") if o[4].startswith("leaf") else o for o in openings]
    wall(m, a, b, z0, z1, t, ext, inn, [o[:4] for o in openings], top, cell, "Timber_Dark", hull, color, in_color, peaks=peaks)
    a, ln, eu, o, yaw = facing(a, b)
    deg = math.degrees(math.atan2(eu[1], eu[0]))
    P = lambda u, z, q=0.0: a + eu * u + o * q + np.array([0, 0, z])
    if dado:
        for p, q in _cut(0, ln, 0, 1, [(x[0], x[1], -1, 2) for x in openings if x[2] < z0 + .3]):
            m.box(P((p + q) / 2, z0 + dado / 2, t / 2 + .015), (q - p, .05, dado), "Timber_Dark", deg, .01, (.3, .1, 0, color[3]))
    for flip, (u0, u1, c, d, fill) in zip(back, openings):
        mid, w, h = (u0 + u1) / 2, u1 - u0, d - c
        if frame:
            th = t + .07
            for u in (u0 - .06, u1 + .06):
                m.box(P(u, (c + d) / 2 - (.06 if fill not in ("door", "open", "leaf") or c > z0 + .3 else 0)), (.13, th, h + (.0 if c <= z0 + .3 else .12)), "Timber_Dark", deg, .012, (.14, .3 if fill in ("door", "leaf") else .08, 0, color[3]))
            m.box(P(mid, d + .08), (w + .5, th + .02, .16), "Timber_Dark", deg, .014, (.14, 0, 0, color[3]))
            if c > z0 + .3:
                m.box(P(mid, c - .06), (w + .4, th + .08, .12), "Timber_Dark", deg, .014, (.18, .25, 0, color[3]))
            else:
                m.box(P(mid, c + (.02 if fill == "open" else -.016)), (w, th, .05), "Timber_Dark", deg, .01, (.15, .8, 0, color[3]))     # flush under doors
        if fill == "leaf":
            stops(m, lambda u, z, q, sg=-1 if flip else 1: P(mid + u, z, sg * q), w - 2 * REBATE, th, c, d, "Timber_Dark", deg, (.14, .3, 0, color[3]))
        if fill in ("bars", "grid", "steps", "diamond", "lantern", "ice"):
            jn.lattice(m, *P(mid, c), w, h, yaw, pattern=fill, paper=fill != "bars")
        elif fill == "paper":
            jn.lattice(m, *P(mid, c), w, h, yaw, pattern="grid", paper=True)
        elif fill == "shutter":
            jn.lattice(m, *P(mid, c), w, h, yaw, pattern="bars", paper=False)
            for sg, hg in ((-1, "L"), (1, "R")):
                jn.shutter(m, *P(mid + sg * w * .25, c, t / 2 + .03), w / 2, h, yaw, open=105 if sg < 0 else 128, hinge=hg)


REBATE = .05


def stops(m, at, wide, depth, floor, head, mat="Timber_Dark", deg=0.0, color=(.14, .3, 0, 1), hang=0.0):
    """Planted stops for a pair of swung leaves hung on the inner face of a frame. at(u, z, q) has u across the opening and q outwards.
    The head stop covers the top 3 cm of a leaf 2.5 m tall hung at floor + hang. Cart gates taller than that stay open above it."""
    q0, q1 = -depth / 2 + .046, depth / 2 - .012      # the leaves are 42 mm deep on either side of their hinge line
    for s in (-1, 1):
        m.box(at(s * (wide / 2 + .03), (floor + head) / 2, (q0 + q1) / 2), (.06, q1 - q0, head - floor), mat, deg, .006, color)
    low = head - .05 if head - floor > 2.8 else min(head - .05, floor + hang + 2.47)
    m.box(at(0, (low + head + .01) / 2, (q0 + q1) / 2), (wide + .1, q1 - q0, head + .01 - low), mat, deg, .006, color)


def moon_gate(m, a, b, z0, z1, u, r=1.35, zc=1.1, t=.16, mat="Plaster_Lime", color=(.05, 0, 0, 1)):
    """Partition with a circular opening cut to the floor, trimmed with a timber ring."""
    half = r + .25
    lo = u - half
    A, ln, eu, o, yaw = facing(a, b)
    P = lambda s, z, q=0.0: A + eu * s + o * q + np.array([0, 0, z])
    zt = z0 + zc + half
    a2, b2 = P(lo, 0)[:2], P(u + half, 0)[:2]
    wall(m, P(0, 0)[:2], a2, z0, z1, t, mat, mat, color=color, in_color=color)
    wall(m, b2, P(ln, 0)[:2], z0, z1, t, mat, mat, color=color, in_color=color)
    wall(m, a2, b2, zt, z1, t, mat, mat, color=color, in_color=color)
    q0 = -math.asin(min(1, (zc - .02) / r))
    ang = np.linspace(q0, math.pi - q0, 41)
    inner = [(u + r * math.cos(q), z0 + zc + r * math.sin(q)) for q in ang]
    outer = []
    for q in ang:
        c, s = math.cos(q), math.sin(q)
        k = min(half / max(abs(c), 1e-6), half / max(s, 1e-6) if s > 0 else 1e9, (zc) / max(-s, 1e-6) if s < 0 else 1e9)
        outer.append((u + k * c, z0 + zc + k * s))
    # square corners so the patch meets its neighbours
    for side in (1, -1):
        pts = np.array([[P(x, z, side * t / 2) for x, z in inner], [P(x, z, side * t / 2) for x, z in outer]])
        nrm = np.cross(pts[0, 1] - pts[0, 0], pts[1, 0] - pts[0, 0])
        m.grid(pts if nrm @ o * side > 0 else pts[:, ::-1], mat, color)
    for cx in (1, -1):
        q = math.radians(45)
        tri = [(u + cx * half, zt), *[(x, z) for x, z in outer if cx * (x - u) > half * .7 and z > z0 + zc + half * .7]]
        tri = sorted(tri[1:], key=lambda p: p[0])
        for (x1, z1_), (x2, z2_) in zip(tri, tri[1:]):
            if abs(x1 - x2) > 1e-6 and abs(z1_ - z2_) > 1e-6:
                for side in (1, -1):
                    v = np.array([P(x1, z1_, side * t / 2), P(x2, z2_, side * t / 2), P(u + cx * half, zt, side * t / 2)])
                    if np.cross(v[1] - v[0], v[2] - v[0]) @ o * side < 0:
                        v = v[::-1]
                    m.add(v, [(0, 1, 2)], mat, color=color)
    ring = [P(x, z) for x, z in inner]
    m.sweep([(-t / 2 - .035, -.055), (t / 2 + .035, -.055), (t / 2 + .035, .055), (-t / 2 - .035, .055)], ring, "Timber_Dark", color=(.1, .35, 0, 1), up=(0, 0, 1))
    for s0, s1 in ((lo, u - r * .82), (u + r * .82, u + half)):
        c = P((s0 + s1) / 2, z0 + 1.3)
        m.hull_box(c, (s1 - s0, t, 2.6), math.degrees(math.atan2(eu[1], eu[0])))


def flue_range(m, x, y, z, w=3.4, d=1.0, h=.86, yaw=0.0, pans=2, back=1.3):
    """Brick cooking range facing -y at yaw 0, fire mouths in front, soot board behind. Returns fire points."""
    from tools.shuangjin.common.meshkit import Mesh, rot_z
    k = Mesh(m.name + "range")
    k.rng = m.rng
    course = h / 8
    for c in range(8):
        u = -w / 2
        while u < w / 2 - .01:
            s = min(.26 if c % 2 or u > -w / 2 + .1 else .13, w / 2 - u)
            mouth = any(abs(u + s / 2 - px) < .19 for px in np.linspace(-w / 2 + w / (2 * pans), w / 2 - w / (2 * pans), pans))
            if not (mouth and 1 <= c <= 4):
                k.box((u + s / 2, -d / 2 + .06, z + (c + .5) * course), (s - .008, .12, course - .008), "Brick_Grey", 0, .006, (.35 + m.rng.uniform(0, .2), .05, 0, 1))
            u += s
    for sg in (-1, 1):
        k.box((sg * (w / 2 - .06), .06, z + h / 2), (.12, d - .12, h), "Brick_Grey", 0, .01, (.4, .05, 0, 1))
    k.box((0, .1, z + h / 2), (w - .3, d - .55, h - .02), "Ink_Black", 0, 0, (.9, 0, 0, 1))
    k.box((0, 0, z + h + .03), (w + .08, d + .08, .07), "Stone_Step", 0, .015, (.35, .4, 0, 1))
    k.box((0, d / 2 - .08, z + h + back / 2), (w, .16, back), "Brick_Grey", 0, .015, (.75, 0, 0, 1), (0, 0, 1))
    fires = []
    for i in range(pans):
        px = -w / 2 + w * (i + .5) / pans
        k.lathe([(.05, z + h - .14), (.2, z + h - .1), (.32, z + h + .02), (.40, z + h + .06), (.40, z + h + .078), (.365, z + h + .078), (.31, z + h + .02), (.19, z + h - .085), (0, z + h - .115)], (px, -.04, 0), "Iron", 20, (.4, .3, 0, 1))
        k.box((px, -d / 2 + .24, z + .12), (.3, .2, .05), "Ember", 0, .01, (0, 0, 0, 1))
        for q in range(3):
            k.cylinder((px - .1 + q * .1, -d / 2 + .0, z + .15), (px - .04 + q * .05, -d / 2 + .3, z + .2), .025, None, 7, "Timber_Pale", True, (.5, 0, 0, 1))
        fires.append((px, -d / 2 + .2, z + .25))
    k.hull_box((0, 0, z + h / 2), (w, d, h))
    m.merge(k, (x, y, 0), yaw)
    R = rot_z(yaw)
    return [tuple((R @ np.asarray(f)) + np.array([x, y, 0])) for f in fires]


def banner(m, x, y, ztop, w, h, yaw=0.0, mat="Cloth_Flax"):
    """Long hanging cloth on a rod, seen from both sides."""
    q = math.radians(yaw)
    dx, dy = math.cos(q) * w / 2, math.sin(q) * w / 2
    rows, cols = 9, 7
    pts = np.zeros((rows, cols, 3))
    ph = m.rng.uniform(0, 6)
    for i in range(rows):
        for j in range(cols):
            s, t = j / (cols - 1) * 2 - 1, i / (rows - 1)
            off = .035 * math.sin(s * 3 + ph + t * 2) * (1 - t)
            pts[i, j] = (x + dx * s - math.sin(q) * off, y + dy * s + math.cos(q) * off, ztop - h * (1 - t))
    m.grid(pts, mat, (.08, 0, 0, 1), .006)
    m.cylinder((x - dx * 1.12, y - dy * 1.12, ztop), (x + dx * 1.12, y + dy * 1.12, ztop), .022, None, 8, "Timber_Dark", True, (.1, 0, 0, 1))
    m.cylinder((x - dx, y - dy, ztop - h), (x + dx, y + dy, ztop - h), .016, None, 8, "Bamboo", True, (.1, 0, 0, 1))


def close_gables(m, roof, out="plaster", inn="planks", outset=-.12, truss_=True):
    """Infill for every gable plane of a roof, set back from the verge."""
    from tools.shuangjin.arch import joinery as jn
    for g in roof.gables:
        jn.gable_infill(m, roof, g, None, out, inn, .14, truss_, outset=outset)
        gable_sill(m, g)


def gable_sill(m, g, back=.27):
    """Beam behind the foot of a gable. It closes the slit where the lower hip slope dies against the infill."""
    c = g["at"] + (-back if g["side"] in "EN" else back)
    P = (lambda a: (c, a, float(g["z0"]) - .15)) if g["side"] in "EW" else (lambda a: (a, c, float(g["z0"]) - .15))
    m.beam(P(g["a0"] + .04), P(g["a1"] - .04), .24, .4, "Timber_Dark", .015, (.15, 0, 0, 1))


def blind(m, a, b, z_top, drop, roll=.055, mat="Bamboo", out=.0):
    """Split-bamboo blind let down part way, the rest rolled at the foot and tied."""
    a, ln, eu, o, yaw = facing(a, b)
    rows = max(3, int(drop / .035))
    pts = np.zeros((rows + 1, 7, 3))
    ph = m.rng.uniform(0, 6)
    for i in range(rows + 1):
        for j in range(7):
            u = ln * j / 6
            pts[i, j] = a + eu * u + o * (out + .006 * (i % 2) + .012 * math.sin(ph + j * 1.1)) + np.array([0, 0, z_top - drop * (1 - i / rows)])
    m.grid(pts, mat, (.12, .1, 0, .6), .006)
    p, q = a + o * out + np.array([0, 0, z_top - drop - roll * .4]), a + eu * ln + o * out + np.array([0, 0, z_top - drop - roll * .4 - .015])
    m.cylinder(p, q, roll, None, 12, mat, True, (.15, .1, 0, .6))
    for t in (.18, .82):
        c = p + (q - p) * t
        rope(m, [c + o * .062 + (0, 0, drop), c + o * .062, c - (0, 0, roll + .004), c - o * .062], .006, n=5)


SIDE_OUT = {"S": (0, -1), "N": (0, 1), "E": (1, 0), "W": (-1, 0)}
SIDE_YAW = {"S": 0.0, "N": 180.0, "E": 90.0, "W": -90.0}


def seat(roof, x, y, side, level=2, scale=1.0):
    """Post-head height at which a bracket set just touches the falling soffit, at the wall and at its outer arm."""
    ox, oy = SIDE_OUT[side]
    if level <= 1:
        return float(min(roof.under(x, y), roof.under(x + ox * .17, y + oy * .17))) - .40 * scale - .015
    out = [float(roof.under(x + ox * q * scale + oy * k, y + oy * q * scale + ox * k)) - h * scale for q, h in ((.75, .9), (.42, .63)) for k in (-.35, .35)]
    return min(float(roof.under(x, y)) - .67 * scale, *out) - .015


def frieze(m, roof, a, b, z0, mat="Timber_Dark", inn="Plaster_Damp", t=.07, color=(.2, .05, 0, .9)):
    """Infill between bracket sets, from the head beam to the rafters. Stops wind, birds and stray light."""
    a_, ln, eu, o, yaw = facing(a, b)
    f = lambda u: max(z0 + .02, float(roof.under(*(a_ + eu * u)[:2])) + .03)
    wall(m, a, b, z0, z0 + 3, t, mat, inn, top=f, cell=.6, hull=False, color=color, in_color=(.2, .05, 0, 1), bow=0)


def vent_gables(m, roof, back=.13, gap=.17):
    """Open slatted gables: deep upright bars in a heavy frame. They light the roof space and let the lamp smoke out."""
    for g in roof.gables:
        side, a0, a1, z0 = g["side"], g["a0"], g["a1"], float(g["z0"])
        c = g["at"] + (-back if side in "EN" else back)
        P = (lambda a, z: np.array([c, a, z])) if side in "EW" else (lambda a, z: np.array([a, c, z]))
        up = (0, 1, 0) if side in "EW" else (1, 0, 0)
        lim = lambda a: float(roof.under(*P(a, 0)[:2])) - .02
        mid, col = (a0 + a1) / 2, (.15, .05, 0, .55)
        lo, hi = a0 + .25, a1 - .25
        m.beam(P(a0 + .05, z0 + .1), P(a1 - .05, z0 + .1), .2, .26, "Timber_Dark", .016, col)
        n = int(round((hi - lo) / gap))
        for i in range(n + 1):
            a = lo + (hi - lo) * i / n
            if lim(a) - z0 > .4:
                m.box(P(a, (z0 + .2 + lim(a)) / 2), (.11, .045, lim(a) - z0 - .2) if side in "EW" else (.045, .11, lim(a) - z0 - .2), "Timber_Worn", 0, .006, (.15, m.rng.uniform(0, .25), 0, .5))
        zc = z0 + (lim(mid) - z0) * .5
        reach = [a for a in np.linspace(a0, a1, 81) if lim(a) > zc + .16]
        m.beam(P(reach[0], zc), P(reach[-1], zc), .17, .15, "Timber_Dark", .012, col)
        gable_sill(m, g, back + .1)
        for a in (mid, mid - (a1 - a0) * .25, mid + (a1 - a0) * .25):
            m.beam(P(a, z0 + .2), P(a, lim(a) - .02), .15, .17, "Timber_Dark", .014, col, up=up)


def brush(m, at, pts, width, dry=.35, mat="Ink_Black", nrm=(-1, 0, 0), n=44):
    """One ink stroke on a flat ground: pressed start, swelling body, a tail that splits into dry bristles.

    at(u, v) maps the writing plane to 3D, pts guide the stroke, width is (start, middle, end) in metres.
    """
    q = np.asarray(pts, float)
    t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    t /= t[-1]
    ts = np.linspace(0, 1, n)
    # Catmull-Rom through the guides
    ext = np.vstack([2 * q[0] - q[1], q, 2 * q[-1] - q[-2]])
    c = []
    for x in ts:
        i = min(int(np.searchsorted(t, x, "right")) - 1, len(q) - 2)
        u = (x - t[i]) / (t[i + 1] - t[i])
        p0, p1, p2, p3 = ext[i:i + 4]
        c.append(.5 * (2 * p1 + (p2 - p0) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u ** 2 + (3 * p1 - p0 - 3 * p2 + p3) * u ** 3))
    c = np.array(c)
    d = np.gradient(c, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    s = np.stack([-d[:, 1], d[:, 0]], 1)
    w = np.interp(ts, [0, .5, 1], width) * np.minimum(1, .55 + ts * 9) * np.clip((1.02 - ts) * 14, .25, 1)
    r = m.rng
    k = 9                                             # bristle bands across the brush
    ends = [1 - dry * r.random() ** 1.6 * (.4 + .6 * abs(j - 4) / 4) for j in range(k)]
    starts = [.03 * r.random() for _ in range(k)]
    edge = np.array([[r.uniform(-.05, .05) for _ in range(n)] for _ in range(2)])
    lines = np.linspace(-.5, .5, k + 1)
    facing_ = np.asarray(nrm, float)
    for j in range(k):
        keep = [i for i in range(n) if starts[j] <= ts[i] <= ends[j]]
        if len(keep) < 3:
            continue
        v = []
        for i in keep:
            left = (ends[j] - ts[i]) / max(ends[j], 1e-6)
            thin = min(1, left * 7 + .12) if ends[j] < .985 else 1
            for a, e in ((lines[j], edge[0][i] if j == 0 else 0), (lines[j + 1], edge[1][i] if j == k - 1 else 0)):
                b = (lines[j] + lines[j + 1]) / 2
                v.append(at(*(c[i] + s[i] * w[i] * (b + (a - b) * thin * 1.02 + e))))
        f = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(keep) - 1)]
        v = np.array(v)
        if np.cross(v[1] - v[0], v[2] - v[0]) @ facing_ < 0:
            f = [x[::-1] for x in f]
        m.add(v, f, mat, color=(.05, .12 * r.random(), 0, 1))


def hooded_lamp(m, wall_at, out, reach=.5, drop=.12):
    """Small oil lamp under a hammered iron hood on a wall arm, made to light the ground and nothing else. Returns the light point."""
    a, d = np.asarray(wall_at, float), np.array([*unit(out), 0.0])
    tip = a + d * reach
    m.beam(a - d * .05, tip + d * .07, .05, .06, "Timber_Dark", .008, (.3, .2, .05, .2))
    m.beam(a - d * .02 + (0, 0, -.34), a + d * reach * .62 + (0, 0, -.02), .035, .045, "Timber_Dark", .006, (.3, .1, .05, .2))
    m.box(a - d * .01 + (0, 0, -.14), (.14, .14, .5) if abs(d[0]) < .5 else (.05, .16, .5), "Timber_Dark", 0, .01, (.3, .1, .05, .2))
    top = tip[2] - drop
    m.cylinder((tip[0], tip[1], top), (tip[0], tip[1], tip[2]), .008, None, 6, "Iron", True, (.4, .2, 0, .2))
    prof = [(.21, top - .17), (.215, top - .155), (.12, top - .05), (.03, top), (0, top + .005)]
    m.lathe(prof, (tip[0], tip[1], 0), "Iron", 20, (.4, .3, .05, .1))
    m.lathe([(0, top - .02), (.1, top - .06), (.2, top - .165), (.21, top - .17)], (tip[0], tip[1], 0), "Iron", 20, (.8, .1, 0, 1))
    m.lathe([(0, top - .34), (.05, top - .335), (.066, top - .27), (.066, top - .17), (.05, top - .1), (0, top - .095)], (tip[0], tip[1], 0), "Paper_Lantern", 14, (.35, 0, 0, 1))
    for q in range(3):
        t = q * 2.094
        m.cylinder((tip[0] + .075 * math.cos(t), tip[1] + .075 * math.sin(t), top - .35), (tip[0] + .075 * math.cos(t), tip[1] + .075 * math.sin(t), top - .1), .005, None, 5, "Iron", True, (.4, .2, 0, .5))
    m.cylinder((tip[0], tip[1], top - .365), (tip[0], tip[1], top - .345), .085, None, 14, "Iron", True, (.4, .3, 0, .5))
    return (float(tip[0]), float(tip[1]), float(top - .5))
