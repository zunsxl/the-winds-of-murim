"""The two crossings. Section dimensions come from the Study 02 elevation sheet."""
from __future__ import annotations

from tools.shuangjin.infra import patina
from tools.shuangjin.infra.kit import *  # noqa: F401,F403
from tools.shuangjin.survey.levels import MAX_RISE

SOUTH = Axis(168.634, 344.902, 13.25, 39.74)  # N seat (162.78, 327.35) at x = -18.5, S seat (176.03, 367.09) at +23.5
R, CZ, HALF = 12.148, -5.398, 10.0            # 20 m span, springing +1.5, soffit crown +6.75
S_X0, S_X1 = -18.5, 23.5
RING_H = .62                                  # depth of the voussoirs
CLEAR = 2.5
FACE = 2.92


def _interp(pts):
    xs, zs = zip(*pts)
    return lambda x: np.interp(x, xs, zs)


SOUTH_ENVELOPE = _interp([(-30, 4), (-16.55, 4), (-4, 8), (4, 8), (19.2, 5.6), (40, 5.6)])


def checked_rise(start, end, count, label):
    """Reject a stale survey before constructing a stair from its measured endpoints."""
    if not isinstance(count, int) or count < 1:
        raise ValueError(f"{label}: invalid riser count {count}")
    rise = abs(end - start) / count
    if not 0 < rise <= MAX_RISE + 1e-9:
        raise ValueError(f"{label}: {count} rises of {rise:.5f} m exceed the construction limit")
    return rise


def south_treads(city=None):
    """(x0, x1, height) measured along the bridge. The last rise of each flight meets its landing."""
    survey = frame.load_city() if city is None else city
    bridge = next(b for b in survey["crossings"] if b["id"] == "South")
    out, x, h = [], S_X0 - 1.5, bridge["deck"][0][2]
    for f in bridge["flights"]:
        a, b = (SOUTH.local(P(*f[key])) for key in ("from", "to"))
        n = f["risers"]
        rise = checked_rise(a[2], b[2], n, "South arch")
        if (n < 2 or max(abs(a[1]), abs(b[1])) > .002 or abs(a[2] - h) > .001
                or a[0] <= x or b[0] <= a[0] or abs((b[0] - a[0]) / (n - 1) - f["going"]) > .001
                or abs(rise - f["rise"]) > .001):
            raise ValueError(f"South arch: inconsistent survey flight {f}")
        out.append((x, a[0], h))
        edges = np.linspace(a[0], b[0], n)
        for i, (left, right) in enumerate(zip(edges, edges[1:]), 1):
            out.append((left, right, h + (b[2] - h) * i / n))
        x, h = b[0], b[2]
    if x >= S_X1 or abs(h - bridge["deck"][-1][2]) > .001:
        raise ValueError("South arch: final landing does not join the mainland seat")
    out.append((x, S_X1 + 1.5, h))
    return out


def soft(fn, w=0.9):
    return lambda x: sum(fn(np.asarray(x, float) + d) for d in np.linspace(-w, w, 9)) / 9


def dish(ax, half=1.0, deep=0.022, centre=0.0):
    """Foot wear along the walking line."""
    def fn(v):
        q = ax.local(v)
        k = np.exp(-(((q[:, 1] - centre - .35 * np.sin(q[:, 0] * .13)) / half) ** 2))
        return v - st.UP * (deep * k * (.75 + .25 * st.noise(v, .9, 4)))[:, None]
    return fn


def step_run(m, ax, x0, x1, h, y0, y1, rng, rise, mat="Stone_Step", up=True, widths=(1.1, 2.0)):
    """One tread made of two to four long stones. up=True when height grows with x."""
    # Limit unevenness on the tread faces to the remaining rise allowance, keeping the worn edges.
    variation = min(.002, max(0., MAX_RISE - rise) * .22)
    y, quads = y0, []
    lap = .05
    a, b = (x0, x1 + lap) if up else (x0 - lap, x1)
    while y < y1 - .01:
        w = rng.uniform(*widths)
        if y1 - (y + w) < .6:
            w = y1 - y
        rows = [(a, b)]
        if b - a > 1.35:
            n = max(2, round((b - a) / .8))
            cut = np.linspace(a, b, n + 1)
            cut[1:-1] += rng.uniform(-.1, .1, n - 1)
            rows = list(zip(cut, cut[1:]))
        for p, q in rows:
            j = rng.uniform(-.004, .004, 4)
            t = rng.uniform(-variation, variation, 4)
            g = .005
            quads.append(ax([p + g, q - g, q - g, p + g], [y + g + j[0], y + g + j[1], y + w - g + j[2], y + w - g + j[3]], h + t))
        y += w
    quads = np.array(quads)
    st.slabs(m, quads, rise + .06, mat, (2, 5), arris=(.012, .034), drop=(.018, .003), seed=int(rng.integers(1e6)),
             color=(.14, .14, .05, 0), vary=.1, edge_wear=.32, rough=variation, closed=True)


def pave(m, ax, x0, x1, y0, y1, h, rng, mat="Stone_Paver", rows=(.55, .8), lens=(.7, 1.5), lift=None):
    """Rows of slabs across the walking line, for landings and small platforms."""
    quads, x = [], x0
    zf = h if callable(h) else (lambda a, b: h)
    while x < x1 - .05:
        w = rng.uniform(*rows)
        if x1 - (x + w) < rows[0] * .6:
            w = x1 - x
        y = y0
        while y < y1 - .02:
            ln = rng.uniform(*lens)
            if y == y0:
                ln *= rng.uniform(.5, 1)
            if y1 - (y + ln) < lens[0] * .5:
                ln = y1 - y
            g = rng.uniform(.004, .009)
            t = rng.uniform(-.004, .004, 4)
            c = [(x + g, y + g), (x + w - g, y + g), (x + w - g, y + ln - g), (x + g, y + ln - g)]
            quads.append([ax(a, b, zf(a, b) + k) for (a, b), k in zip(c, t)])
            y += ln
        x += w
    quads = np.array(quads)
    return st.slabs(m, quads, .1, mat, (2, 4), color=(.14, .1, .05, 0), vary=.1, seed=int(rng.integers(1e6)))


def parapet(m, ax, xs, base, side, rng, repair=None, mat="Stone_Ashlar"):
    """Posts with worn bud caps, rolled handrail and recessed panels. base(x) is the top of the string course."""
    y = side * (CLEAR + .20)
    start = m.count
    for i, x in enumerate(xs):
        z = float(base(x))
        tall = 1.2 + rng.uniform(-.02, .02)
        lean = np.eye(3) + np.array([[0, 0, rng.uniform(-.012, .012)], [0, 0, rng.uniform(-.01, .01)], [0, 0, 0]])
        c = ax(x, y, z)
        rot = ax.r @ lean
        m.box(c + rot @ np.array([0, 0, tall / 2 - .1]), (.27, .27, tall + .2), mat, rot, .022, (.15, .22, .06, 0), (0, 0, 1))
        wear = rng.uniform(.7, 1.0)
        if abs(x) < 2.5 or i in (0, len(xs) - 1):  # lotus buds at the crown and the four ends
            # Cut from one block with its neck and tenon. An open base shows the sky to a boat underneath.
            n, prof = 24, [(.0005, -.07), (.118, -.07), (.118, -.05), (.118, -.004), (.125, 0), (.165, .03), (.182, .09), (.172, .16), (.135, .24), (.075, .31), (.02, .35 * wear), (.0005, .352 * wear)]
            r0 = m.count
            m.lathe(prof, c + rot @ np.array([0, 0, tall + .05]), mat, n, (.2, .35, .12, 0))
            o = c + rot @ np.array([0, 0, tall + .05])
            v = m.v[-1]
            a = np.arctan2(v[:, 1] - o[1], v[:, 0] - o[0])
            v[:, :2] += (v[:, :2] - o[:2]) * (.055 * np.abs(np.cos(a * 4)) - .03)[:, None]
            neck = np.repeat(np.array([p[1] < 0 for p in prof]), n)
            m.c[-1][neck] = (.4, .1, .3, 0)
        else:  # square cap, its hipped top rubbed round by hands and weather
            w, hh = .165, .13
            t = .085 * wear
            ring = lambda k, z, cut: [c + rot @ np.array([px * k, py * k, tall + .05 + z]) for px, py in  # noqa: E731
                                      ((1, -1 + cut), (1, 1 - cut), (1 - cut, 1), (-1 + cut, 1), (-1, 1 - cut), (-1, -1 + cut), (-1 + cut, -1), (1 - cut, -1))]
            # The same block carries a neck, 14 mm in from the post, with a tenon 2 cm into its head.
            v = np.array(ring(.121, -.07, .1) + ring(.121, -.004, .1) + ring(w * .86, 0, .1) + ring(w, .025, .1) + ring(w * 1.02, hh * .72, .13) + ring(w * .93, hh, .2) + ring(w * .52, hh + t * .72, .35) + ring(w * .16, hh + t, .5))
            f = [(k * 8 + q, k * 8 + (q + 1) % 8, k * 8 + 8 + (q + 1) % 8, k * 8 + 8 + q) for k in range(7) for q in range(8)] + [tuple(range(56, 64)), tuple(range(7, -1, -1))]
            v = v + st.fbm(v, 9, i)[:, None] * .006
            tone = np.tile((.2 + rng.uniform(-.1, .1), .3, .15, 0), (len(v), 1))
            tone[:16] = (.4, .1, .3, 0)
            m.add(v, f, mat, color=tone)
    for i, (a, b) in enumerate(zip(xs, xs[1:])):
        a, b = a + .135, b - .135
        za, zb = float(base(a)), float(base(b))
        material = "Stone_Pale" if repair == i else mat
        dy = rng.uniform(-.008, .008)
        p0, p1 = ax(a - .03, y + dy, za), ax(b + .03, y + dy, zb)
        rail = [(-.095, -.075), (.095, -.075), (.115, -.02), (.10, .045), (.05, .078), (-.05, .078), (-.10, .045), (-.115, -.02)]
        m.sweep(rail, [p0 + (0, 0, .82), (p0 + p1) / 2 + (0, 0, .815 + rng.uniform(-.006, .004)), p1 + (0, 0, .82)], material, color=(.15, .45, .08, 0))
        # slab with a sunk field on both faces
        n = 9
        t = np.linspace(0, 1, n)
        for face in (1, -1):
            th = .06
            grid = []
            for zf in (0.0, .10, .125, .58, .605, .76):
                line = []
                for k in t:
                    edge = min(k, 1 - k) * (b - a)
                    rec = .022 if (.11 < zf < .6 and edge > .12) else 0.0
                    p = p0 + (p1 - p0) * k + np.array([0, 0, zf]) + ax.l * (face * (th - rec))
                    line.append(p)
                grid.append(line)
            grid = np.array(grid)
            grid = grid[:, ::-1] if face > 0 else grid
            m.grid(grid, material, (.25, .1, .15, 0))
    return start


def ring_u(theta, r):
    return r * np.sin(theta), CZ + r * np.cos(theta)


def _south_yface(env):
    """Distance of the slightly battered face from the bridge axis, at x and height z."""
    def yface(x, z, lift=0.0):
        return FACE + .035 * np.maximum(0, env(x) - z) + lift
    return yface


def _south_extrados(x, ext):
    """Height of the outside of the arch ring, far below ground beyond its ends."""
    x = np.asarray(x, float)
    return np.where(np.abs(x) < ext * .985, CZ + np.sqrt(np.maximum(ext ** 2 - x ** 2, 0)), -9)


def _south_stone(a, b, za, zb, env, ext):
    """Outline of one spandrel stone cut by the arch ring and the string course, or None where nothing is left."""
    # intrados of the ring cuts the bed: outside the circle only
    poly = np.array([[a, za], [b, za], [b, zb], [a, zb]], float)
    if za < CZ + ext:
        lim = math.sqrt(max(ext ** 2 - (max(za, 1.45) - CZ) ** 2, 0)) if za > 1.0 else HALF + .02
        if za <= 1.0:
            if a < 0:
                b = min(b, -lim)
            else:
                a = max(a, lim)
            if a < -lim + 1e-6 < b or b - a < .12:
                if b - a < .12:
                    return None
            poly = np.array([[a, za], [b, za], [b, zb], [a, zb]], float)
        else:
            s = np.linspace(a, b, 5)
            low = np.maximum(_south_extrados(s, ext), za)
            low = np.minimum(low, zb)
            top = np.minimum(env(s) - .28, zb)
            keep = top - low > .03
            if not keep.any():
                return None
            s, low, top = s[keep], low[keep], top[keep]
            # recover the exact point where the ring leaves the bed joint
            if len(s) < 2 or s[-1] - s[0] < .1:
                return None
            poly = np.vstack([np.stack([s, low], 1), np.stack([s, top], 1)[::-1]])
    hi = env(poly[:, 0]) - .28
    poly[:, 1] = np.minimum(poly[:, 1], hi)
    if poly[:, 1].max() - poly[:, 1].min() < .06 or st.area(poly) < .015:
        return None
    poly = st.shrink(poly, .005)
    if len(poly) < 3:
        return None
    return poly


def _south_cells(rng, env, lines, x0, x1, ext):
    """Stones of one spandrel face, course by course with broken joints."""
    cells, prev = [], []
    for za, zb in zip(lines, lines[1:]):
        x, cuts = x0 - rng.uniform(0, .5), []
        while x < x1:
            w = rng.uniform(.55, 1.3) * (1.25 if za < 1 else 1)
            nx = x + w
            if any(abs(nx - p) < .13 for p in prev):
                nx += .18
            if x1 - nx < .3:
                nx = x1
            cuts.append(nx)
            a, b = max(x, x0), nx
            x = nx
            poly = _south_stone(a, b, za, zb, env, ext)
            if poly is not None:
                cells.append(poly)
        prev = cuts
    return cells


def _south_facing(m, ax, rng, env, cells, side, x0, x1):
    """Dressed spandrel stones and the rubble hearting seen through their joints."""
    yface = _south_yface(env)
    outs = []
    for poly in cells:
        c = st.resample(poly, 16) if len(poly) != 4 else None
        if c is None:
            c = st.chipped(np.c_[poly, np.zeros(4)][None], rng, sides=2)[0][:, :2]
        y = side * (yface(c[:, 0], c[:, 1]) + rng.uniform(-.008, .012))
        p = ax(c[:, 0], y, c[:, 1])
        outs.append(p if side < 0 else p[::-1])
    st.blocks(m, np.array(outs), depth=.16, mat="Stone_Ashlar", dome=.012, rough=.009, rough_freq=4, seed=11 + side,
              color=(.2, .06, .05, 0), vary=.13, joint_moss=.35, along=ax.f)
    # hearting seen through the joints
    xs = np.linspace(x0, x1, 180)
    rows = []
    for t in np.linspace(0, 1, 14):
        lo = np.where(np.abs(xs) < HALF, np.maximum(CZ + np.sqrt(np.maximum((R + .06) ** 2 - xs ** 2, 0)), 1.5), -2.4)
        z = lo + (env(xs) - .32 - lo) * t
        rows.append(ax(xs, side * (yface(xs, z) - .045), z))
    g = np.array(rows)
    m.grid(g if side < 0 else g[:, ::-1], "Stone_Rubble", (.75, 0, .35, 0))


def _south_ring(m, ax, rng, env, th, side):
    """Voussoir ring with its keystone on one face."""
    yface = _south_yface(env)
    n = len(th) - 1
    # voussoir ring and keystone
    quads = []
    for i in range(n):
        a, b = th[i] + .0045 / R, th[i + 1] - .0045 / R
        key = i == n // 2
        lo, hi = (R - .004, R + .80) if key else (R, R + RING_H)
        out = .17 if key else .055 + rng.uniform(-.006, .008)
        q = []
        for t, r in ((a, lo), (b, lo), (b, hi), (a, hi)):
            x, z = ring_u(t, r)
            q.append(ax(x, side * (yface(x, z) + out), z))
        quads.append(q if side < 0 else q[::-1])
    q = np.array(quads)
    st.blocks(m, st.chipped(q, rng, (.008, .024), .1, (.03, .07), .006, 2), depth=.36, mat="Stone_Ashlar", dome=.012, rough=.007, seed=31 + side,
              color=(.10, .10, .03, 0), joint_moss=.3, edge_wear=.25)


def _south_hood(m, ax, env, th, side):
    """Hood mould over the ring, parted at the keystone."""
    yface = _south_yface(env)
    n = len(th) - 1
    hood = []
    k = 0
    while k < n:
        step = 2 if k + 2 <= n else 1
        if k <= n // 2 < k + step:
            step = n // 2 - k
            if step == 0:
                k += 1
                continue
        a, b = th[k] + .004 / R, th[k + step] - .004 / R
        t = np.linspace(a, b, 5)
        lo = np.stack(ring_u(t, R + RING_H + .012), 1)
        hi = np.stack(ring_u(t[::-1], R + RING_H + .17), 1)
        c = np.vstack([lo, hi])
        p = ax(c[:, 0], side * (yface(c[:, 0], c[:, 1]) + .13), c[:, 1])
        hood.append(p if side < 0 else p[::-1])
        k += step
    st.blocks(m, np.array(hood), depth=.24, mat="Stone_Ashlar", dome=.006, rough=.005, seed=41 + side, color=(.25, .12, .12, 0), joint_moss=.45)


def _south_dressings(m, ax, env, side):
    """Skewbacks, through-stones and deck spouts of one face."""
    yface = _south_yface(env)
    # skewbacks: one cut block each side that the ring springs from
    for sx in (-1, 1):
        for shape, proud, depth in ((((HALF + .30, .90), (HALF + 1.36, .90), (HALF + 1.36, 1.505), (HALF + .30, 1.505)), .055, .62),
                                    (((HALF - .01, 1.515), (HALF + 1.36, 1.515), (HALF + 1.36, 2.06), (HALF + .74, 2.06), (HALF + .67, 1.975)), .075, .62)):
            c = np.array(shape) * (sx, 1)
            c = st.resample(c if sx > 0 else c[::-1], 44)
            p = ax(c[:, 0], side * (yface(c[:, 0], c[:, 1]) + proud), c[:, 1])
            st.blocks(m, (p if side < 0 else p[::-1])[None], depth=depth, mat="Stone_Ashlar", dome=.008, rough=.008, seed=71 + sx + side, color=(.22, .10, .10, 0), joint_moss=.35)
    # through-stones tie the two faces, and their ends throw a shadow
    for x, z in ((-10.6, 5.05), (10.6, 5.0), (-14.1, 2.6), (12.7, 2.2), (17.4, 3.5)):
        c = ax(x, side * (yface(x, z) + .10), z)
        m.box(c, (.38, .95, .36), "Stone_Ashlar", ax.r, .03, (.3, .12, .25, 0))
        m.box(ax(x, side * (yface(x, z) + .585), z), (.24, .05, .22), "Stone_Ashlar", ax.r, .012, (.3, .3, .2, 0))
    # deck spouts
    for x in (-8.2, 6.8, 15.0):
        z = float(env(x)) - .52
        y = yface(x, z)
        m.box(ax(x, side * (y + .18), z - .06), (.26, .85, .07), "Stone_Step", ax.r, .012, (.6, .1, .4, 0))
        for q in (-1, 1):
            m.box(ax(x + q * .10, side * (y + .18), z + .03), (.06, .85, .12), "Stone_Step", ax.r, .012, (.5, .1, .4, 0))


def _south_barrel(m, ax, rng, th):
    """Soffit of the arch."""
    n = len(th) - 1
    # barrel: each course of the ring runs through, with broken cross joints
    quads = []
    prev = []
    for i in range(n):
        y, cuts = -FACE - .02, []
        first = True
        while y < FACE + .02 - 1e-6:
            w = rng.uniform(.75, 1.45) * (rng.uniform(.5, 1) if first else 1)
            first = False
            ny = y + w
            if any(abs(ny - p) < .15 for p in prev):
                ny += .2
            if FACE + .02 - ny < .5:
                ny = FACE + .02
            cuts.append(ny)
            jog = rng.uniform(-.006, .006)
            q = []
            for t, yy in ((th[i], y), (th[i], ny), (th[i + 1], ny), (th[i + 1], y)):
                s = 1 if t == th[i] else -1
                x, z = ring_u(t + s * .0045 / R, R + jog)
                q.append(ax(x, yy + (.005 if yy == y else -.005), z))
            quads.append(q)
            y = ny
        prev = cuts
    q = np.array(quads)
    st.blocks(m, st.chipped(q, rng, sides=1), depth=.12, mat="Stone_Ashlar", dome=.006, rough=.007, seed=51, color=(.24, .02, .06, .85),
              joint_moss=.3)


def _south_hearting(m, ax, env, ang):
    """Closed shell of rubble between the barrel and the deck."""
    # solid hearting over the barrel. A closed shell: one-sided sheets vanish from below in the engine
    a = np.linspace(-ang, ang, 60)
    k = len(a)
    outer = np.minimum(CZ + (R + .50) * np.cos(a), env((R + .50) * np.sin(a)) - .32)
    shell = np.vstack([ax(rr, y, zz) for y in (-FACE - .02, FACE + .02) for rr, zz in
                       (((R + .05) * np.sin(a), CZ + (R + .05) * np.cos(a)), ((R + .50) * np.sin(a), outer))])
    i = np.arange(k - 1)
    e = np.array([0, k - 1])
    quads_ = [np.stack([i, i + 1, 2 * k + i + 1, 2 * k + i], 1), np.stack([k + i, k + i + 1, 3 * k + i + 1, 3 * k + i], 1),
              np.stack([i, i + 1, k + i + 1, k + i], 1), np.stack([2 * k + i, 2 * k + i + 1, 3 * k + i + 1, 3 * k + i], 1),
              np.stack([e, k + e, 3 * k + e, 2 * k + e], 1)]
    toward = [lambda c: np.array([-c[0], 0, CZ - c[2]]), lambda c: np.array([c[0], 0, c[2] - CZ]), lambda c: np.array([0, -1.0, 0]),
              lambda c: np.array([0, 1.0, 0]), lambda c: np.array([np.sign(c[0]), 0, -.7])]
    faces = []
    for block, out in zip(quads_, toward):
        for f in block:
            q = SOUTH.local(shell[f])
            n_ = np.cross(q[2] - q[0], q[3] - q[1])
            faces.append(tuple(f if n_ @ out(q.mean(0)) > 0 else f[::-1]))
    m.add(shell, faces, "Stone_Rubble", color=(.8, 0, .3, .8))


def _south_abutments(m, ax, rng):
    """Channel walls below the springing."""
    # channel faces of the abutments, below the springing, with a projecting impost
    for sx in (-1, 1):
        f = Axis(0, 0, 1, 0)
        cells = st.coursed(2 * FACE + .3, lambda u: -2.4, lambda u: 1.32, rng, (.3, .42), (.6, 1.3))
        pts = []
        for c in cells:
            e = st.chipped(np.c_[c, np.zeros(4)][None], rng, sides=1)[0]
            u = e[:, 0] - FACE - .15
            p = ax(sx * (HALF + .02), u, e[:, 1])
            pts.append(p if sx > 0 else p[::-1])
        pts = np.array(pts)
        pts = pts[:, ::-1]
        st.blocks(m, pts, depth=.14, dome=.01, rough=.008, seed=61 + sx, color=(.3, .02, .15, .5))
        m.box(ax(sx * (HALF + .32), 0, -.6), (.5, 2 * FACE + .2, 3.7), "Stone_Rubble", ax.r, 0, (.8, 0, .3, .5))
        w = (2 * FACE + .5) / 4
        for i in range(4):
            m.box(ax(sx * (HALF + .16), -FACE - .25 + w * (i + .5), 1.41), (.52, w - .01, .20), "Stone_Ashlar", ax.r, .025, (.3, .1, .3, .3))


def _south_paving(d, ax, rng, treads):
    """Landings, steps and the lip stones between them, worn along the walking line, over stepped hearting."""
    for i, (a, b, h) in enumerate(treads):
        if b - a > 1.9:
            a += .34 if i and treads[i - 1][2] < h else 0
            b -= .34 if i + 1 < len(treads) and treads[i + 1][2] < h else 0
            pave(d, ax, a, b, -CLEAR, CLEAR, h, rng, "Stone_Paver", (.6, .85), (.8, 1.5))
            # the lip stone at the head of each flight
        else:
            step_run(d, ax, a, b, h, -CLEAR, CLEAR, rng, rise=abs(h - treads[i - 1][2]), up=a < 0)
    # lip stones where a landing meets a flight, so no riser is thin paving
    for i in range(1, len(treads)):
        (a0, b0, h0), (a1, b1, h1) = treads[i - 1], treads[i]
        if h1 > h0 and b1 - a1 > 1.9:
            step_run(d, ax, a1, a1 + .34, h1, -CLEAR, CLEAR, rng, rise=h1 - h0, up=True)
        if h1 < h0 and b0 - a0 > 1.9:
            step_run(d, ax, b0 - .34, b0, h0, -CLEAR, CLEAR, rng, rise=h0 - h1, up=False)
    v = np.vstack(d.v)
    d.v, d.c = [dish(ax, .85, .009)(v)], [np.vstack(d.c)]
    # Step the hearting down to the barrel or the abutment. Keep the soffit and the skiff opening clear.
    for a, b, h in treads:
        near = max(a, -b, 0.)
        bottom = CZ + math.sqrt((R + .12) ** 2 - near ** 2) if near <= HALF else -.2
        top = h - .055
        d.box(ax((a + b) / 2, 0, (top + bottom) / 2), (b - a, 2 * CLEAR + .1, top - bottom),
              "Gravel", ax.r, 0, (.75, 0, .55, 0))


def _south_string(d, ax, rng, env):
    """String course under both parapets, cramped with iron."""
    # string course carrying the parapet
    for side in (1, -1):
        x = S_X0 - 1.4
        while x < S_X1 + 1.4:
            w = min(rng.uniform(1.2, 1.9), S_X1 + 1.4 - x)
            if S_X1 + 1.4 - x - w < .5:
                w = S_X1 + 1.4 - x
            cut = [x + .006] + [k for k in np.arange(math.ceil(x / .4) * .4, x + w, .4) if x + .1 < k < x + w - .1] + [x + w - .006]
            pts = [ax(c, side * (CLEAR + .245), float(env(c)) - .06) for c in cut]
            d.sweep([(-.21, -.24), (.21, -.24), (.23, .10), (.195, .135), (-.195, .135), (-.23, .10)], pts, "Stone_Ashlar", color=(.2, .12, .15, 0))
            # iron cramps over the joints
            if x > S_X0 and rng.random() < .75:
                slope = float(env(x + .1) - env(x - .1)) / .2
                rot = ax.r @ np.array([[1, 0, -slope], [0, 1, 0], [slope, 0, 1]]) / math.sqrt(1 + slope * slope)
                c = ax(x, side * (CLEAR + .10), float(env(x)) + .079)
                d.box(c, (.20, .035, .012), "Iron", rot, .003, (.5, .2, 0, 0))
                for q in (-1, 1):
                    d.box(c + rot @ np.array([q * .09, 0, 0]), (.035, .07, .014), "Iron", rot, .003, (.6, .2, 0, 0))
            x += w


def _south_drums(d, ax, base):
    """Drum stones at the four parapet ends."""
    # drum stones close the four parapet ends
    for x, s in ((-18.3, -1), (23.3, 1)):
        for side in (1, -1):
            z = float(base(x))
            pts = [(0, 0), (.95, 0), (.95, .16), (.80, .22), (.70, .46), (.45, .60), (.30, .80), (0, .92)]
            c = np.array([ax(x + s * (.12 + a), side * (CLEAR + .20) - .09, z + b) for a, b in pts])
            c2 = c + ax.l * .18
            k = len(pts)
            faces = [tuple(range(k)), tuple(range(2 * k - 1, k - 1, -1))] + [((i + 1) % k, i, k + i, k + (i + 1) % k) for i in range(k)]
            nrm = np.cross(c[1] - c[0], c[2] - c[0])
            if nrm @ (c2[0] - c[0]) > 0:
                faces = [f[::-1] for f in faces]
            d.add(np.vstack([c, c2]), faces, "Stone_Ashlar", color=(.25, .35, .15, 0))


def _south_foot(ax):
    """Colour pass for the trodden lane and the damp edges of the deck."""
    env2 = soft(SOUTH_ENVELOPE)

    def foot(p, c):
        q = ax.local(p)
        c = c.copy()
        near = np.abs(q[:, 2] - env2(q[:, 0])) < .5
        lane = np.exp(-(((q[:, 1] - .35 * np.sin(q[:, 0] * .13)) / .95) ** 2)) * near
        c[:, 1] += .5 * lane
        c[:, 2] *= 1 - .85 * lane
        edge = st.smooth(1.7, 2.5, np.abs(q[:, 1])) * near
        c[:, 0] += .3 * edge
        c[:, 2] += .35 * edge * st.smooth(-.2, .5, st.fbm(p, .9, 6))
        return c
    return foot


def south():
    ax, rng = SOUTH, np.random.default_rng(1650)
    env = soft(SOUTH_ENVELOPE)
    m = Mesh("SM_SouthArch_Body")
    ang = math.asin(HALF / R)
    n = 41
    th = np.linspace(-ang, ang, n + 1)
    ext = R + RING_H + .02
    x0, x1 = S_X0 - 1.6, S_X1 + 1.6
    lines = st.course_lines(-2.4, 7.9, rng, .30, .44)
    for side in (1, -1):
        cells = _south_cells(rng, env, lines, x0, x1, ext)
        _south_facing(m, ax, rng, env, cells, side, x0, x1)
        _south_ring(m, ax, rng, env, th, side)
        _south_hood(m, ax, env, th, side)
        _south_dressings(m, ax, env, side)
    _south_barrel(m, ax, rng, th)
    _south_hearting(m, ax, env, ang)
    _south_abutments(m, ax, rng)

    # flared landing ledges round both solid approaches, awash at spring tide
    for sx, far in ((-1, S_X0 - 1.6), (1, S_X1 + 1.6)):
        for side in (1, -1):
            path = [(sx * (HALF + .5), side * (FACE - .1)), (sx * (HALF + .5), side * 4.6), (sx * (HALF + 1.7), side * 5.8), (far, side * 8.4)]
            top = .92 if side > 0 else .78
            ledge(m, ax, path, top, sx * side, rng)
    st.tint(m, 0, weather(True, .4, 21))
    save(m.name, "Bridges", m, collision="complex")

    # deck
    d = Mesh("SM_SouthArch_Deck")
    _south_paving(d, ax, rng, south_treads())
    _south_string(d, ax, rng, env)
    base = lambda x: env(x) + .07  # noqa: E731
    xs = [-18.3, -16.35, -14.25, -12.15, -10.05, -7.95, -5.9, -3.9, -1.95, 0.0, 1.95, 3.9, 5.95, 8.05, 10.2, 12.4, 14.6, 16.8, 19.0, 21.2, 23.3]
    parapet(d, ax, xs, base, 1, rng, repair=13)
    parapet(d, ax, xs, base, -1, rng, repair=4)
    _south_drums(d, ax, base)
    # the crown stone
    a = np.linspace(0, 2 * math.pi, 28, endpoint=False)
    ring = np.array([ax(.95 * np.cos(a), .95 * np.sin(a), 8.016)])
    st.blocks(d, ring, depth=.05, mat="Stone_Pale", color=(.2, .55, .05, 0), dome=.0, rough=.002, inner=.6,
              face=lambda p, w: .007 * np.sin(np.linalg.norm(p[:, :2] - ax(0, 0, 0)[:2], axis=1) * 30) * (w > .7), seed=9)
    st.tint(d, 0, weather(False, .22, 5, grime=.18))
    st.tint(d, 0, _south_foot(ax))
    city = frame.load_city()
    patina.finish(d, city, patina.street_path(city, "ST-58a"))
    save(d.name, "Bridges", d, collision="complex")


def ledge(m, ax, path, top, handed, rng):
    """Low masonry platform edge along local points, with slab top back to the bridge face."""
    p = np.array(path, float)
    for i in range(len(p) - 1):
        a, b = p[i], p[i + 1]
        ln = float(np.linalg.norm(b - a))
        d = (b - a) / ln
        cells = st.coursed(ln, lambda u: -2.4, lambda u: top - .2, rng, (.32, .46), (.6, 1.4))
        out = []
        for c in cells:
            e = st.chipped(np.c_[c, np.zeros(4)][None], rng, sides=1)[0]
            q = a + d * e[:, :1]
            pt = ax(q[:, 0], q[:, 1], e[:, 1])
            out.append(pt if handed > 0 else pt[::-1])
        out = np.array(out)[:, ::-1]
        st.blocks(m, out, depth=.16, dome=.018, rough=.012, seed=int(rng.integers(1e6)), color=(.35, 0, .3, 0))
    # coping slabs fan back to the wall
    outline = np.array([p[0], p[1], p[2], p[3], (p[3][0], 2.7 * np.sign(p[1][1]))])
    if st.area(outline) < 0:
        outline = outline[::-1]
    lo, hi = outline.min(0), outline.max(0)
    for poly in st.voronoi_cells(hi[0] - lo[0], hi[1] - lo[1], .95, rng, 1.3, .3):
        q = poly + lo
        for i in range(len(outline)):
            e = outline[(i + 1) % len(outline)] - outline[i]
            nr = np.array([e[1], -e[0]]) / np.linalg.norm(e)
            q = st.clip(q, nr, float(nr @ outline[i]) + .05)
            if len(q) < 3:
                break
        if len(q) < 3:
            continue
        q = st.shrink(q, .012)
        if len(q) < 3 or st.area(q) < .03:
            continue
        q = st.resample(q, 12)
        st.blocks(m, ax(q[:, 0], q[:, 1], top + rng.uniform(-.015, .015))[None], depth=.24, mat="Stone_Step", dome=.008, rough=.01,
                  seed=int(rng.integers(1e6)), color=(.3, .1, .3, 0))
    c = outline.mean(0)
    k = len(outline)
    v = np.vstack([ax(outline[:, 0] * .998 + c[0] * .002, outline[:, 1] * .99 + c[1] * .01, top - .06), ax(c[0], c[1], top - .06)[None]])
    m.add(v, [(i, (i + 1) % k, k) for i in range(k)], "Mud_Tidal", color=(.8, 0, .6, 0))


# -- north crossing -------------------------------------------------------------------------------------------------
NORTH = Axis(140.434, 158.827, 1.0, -58.0)  # x = -23.5 at the island abutment, +23.5 at the customs abutment


def north_deck(x):
    pts = [(-60, 3.83), (-25.2, 6.2), (0, 7.9), (32.8, 8.0), (60, 8.0)]
    xs, zs = zip(*pts)
    x = np.asarray(x, float)
    return sum(np.interp(x + d, xs, zs) for d in np.linspace(-2.4, 2.4, 13)) / 13


def north_thresholds(m, deck_end, half_width):
    """Fit the last row of timbers to the skew of each quay across the full cart way."""
    banks = {b["id"]: b["line"] for b in frame.load_city()["banks"]}
    for side, bank in ((-1, "BK-11"), (1, "BK-06")):
        line = NORTH.local([P(*p[:3]) for p in banks[bank]])
        line = line[(abs(line[:, 0] - side * deck_end) < 2) & (abs(line[:, 1]) < 7)]
        line = line[line[:, 1].argsort()]
        if not len(line) or line[0, 1] > -half_width or line[-1, 1] < half_width:
            raise ValueError(f"{bank} does not span the north crossing")
        # The cap stones project 7 cm beyond the survey line. House the ends
        # 10 cm behind that line, leaving enough bearing even at a chipped joint.
        def end(y):
            return side * np.interp(y, line[:, 1], line[:, 0]) + .10

        edge = float(north_deck(side * deck_end))
        # One transverse sleeper on the seven girders carries the inner ends.
        # The girders finish 28 cm below grade, the boards 12 cm below.
        m.box(NORTH(side * (deck_end + .085), 0, edge - .205),
              (.26, 2 * half_width + .2, .205), "Timber_Dark", NORTH.r, .01, (.3, .05, .1, .8))
        edges = np.linspace(-half_width, half_width, 22)
        for a, b in zip(edges, edges[1:]):
            y = (a + b) / 2
            run = end(y) - deck_end
            if run < .08:
                raise ValueError(f"{bank} needs a shorter north deck at y={y:.2f}")
            # Scribe each plank to the bank and ease the grade into the coping.
            m.box(NORTH(side * (deck_end + run / 2), y, edge - .06),
                  (run, b - a - .006, .12), "Timber_Worn", NORTH.r, .006, (.23, .4, .05, 0), (1, 0, 0))
            q = NORTH.local(m.v[-1])
            u = (side * q[:, 0] - deck_end) / run
            length = end(q[:, 1]) - deck_end
            q[:, 0] = side * (deck_end + u * length)
            grade = (np.interp(q[:, 1], line[:, 1], line[:, 2]) - edge) / length
            q[:, 2] += u * length * np.clip(grade, -.078, .078)
            m.v[-1] = NORTH(*q.T)


def _north_piers(m, ax, rng):
    """Two cutwater piers: 2 m thick, 12 m long, pointed to both tides."""
    zd = north_deck
    for cx in (-9.0, 9.0):
        top = float(zd(cx)) - 1.62
        plan = [(-1.0, -4.4), (0.0, -6.0), (1.0, -4.4), (1.0, 4.4), (0.0, 6.0), (-1.0, 4.4)]
        for i in range(6):
            a, b = np.array(plan[i]), np.array(plan[(i + 1) % 6])
            ln = float(np.linalg.norm(b - a))
            d = (b - a) / ln
            nose = abs(a[1]) != abs(b[1])
            cells = st.coursed(ln, lambda u: -3.2, lambda u: top, rng, (.34, .46), (.6, 1.25), z0=-3.2, split=.03)
            out = []
            for c in cells:
                e = st.chipped(np.c_[c, np.zeros(4)][None], rng, (.01, .03), .1, sides=1)[0]
                grow = 1 + .035 * np.maximum(0, top - e[:, 1]) / 2
                q = (a + d * e[:, :1]) * grow[:, None]
                out.append(ax(cx + q[:, 0], q[:, 1], e[:, 1]))
            st.blocks(m, np.array(out), depth=.18, dome=.014, rough=.01, seed=int(rng.integers(1e6)), color=(.18, .04, .08, .25), joint_moss=.35)
        body = np.array(plan) * .96
        k = 6
        v = np.vstack([[ax(cx + x * 1.05, y * 1.03, -3.2) for x, y in body], [ax(cx + x, y, top - .02) for x, y in body]])
        m.add(v, [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)] + [tuple(range(k, 2 * k))], "Stone_Rubble", color=(.7, 0, .3, .3))
        # cap course with a drip lip, weathered points
        capped = np.array(plan) * np.array([1.16, 1.03])
        for y0, y1 in ((-4.5, -2.7), (-2.7, -.9), (-.9, .9), (.9, 2.7), (2.7, 4.5)):
            m.box(ax(cx, (y0 + y1) / 2, top + .11), (2.3, y1 - y0 - .012, .26), "Stone_Ashlar", ax.r, .03, (.25, .1, .2, .6))
        for s in (-1, 1):
            p = [(cx - 1.15, s * 4.5), (cx, s * 6.2), (cx + 1.15, s * 4.5)]
            lo = [ax(x, y, top - .02) for x, y in p]
            hi = [ax(x, y, top + .22) for x, y in p]
            crest = ax(cx, s * 4.55, top + .75)
            v = np.array(lo + hi + [crest])
            f = [(0, 1, 4, 3), (1, 2, 5, 4), (3, 4, 6), (4, 5, 6), (5, 3, 6)]
            if s > 0:
                f = [q[::-1] for q in f]
            m.add(v, f, "Stone_Ashlar", color=(.3, .1, .5, 0))
        # iron nose bands
        for s in (-1, 1):
            for z in (1.2, 2.1):
                m.beam(ax(cx - .55, s * 5.23, z), ax(cx, s * 6.09, z), .02, .09, "Iron", .004, (.8, 0, 0, 0))
                m.beam(ax(cx + .55, s * 5.23, z), ax(cx, s * 6.09, z), .02, .09, "Iron", .004, (.8, 0, 0, 0))
        m.hull_points([ax(cx + x * 1.1, y * 1.05, z) for x, y in plan for z in (-3, top + .24)])


def _north_seats(m, ax, rng):
    """Bank seats with wing walls that follow the street down."""
    from tools.shuangjin.survey import ground
    zd = north_deck
    for sx in (-1, 1):
        edge = sx * 23.5
        half = 4.1
        top = float(zd(edge)) - 1.45
        full = float(zd(edge)) - .25
        for part, (a, b) in enumerate((((edge, -half), (edge, half)), ((edge, half), (edge + sx * 3.2, half + 1.3)), ((edge, -half), (edge + sx * 3.2, -half - 1.3)))):
            a, b = np.array(a), np.array(b)
            ln = float(np.linalg.norm(b - a))
            d = (b - a) / ln
            ztop = top if part == 0 else full
            if part:  # wing walls follow the street down
                low = [float(ground.height(*(ax(*(a + d * k), 0)[:2] * (1, -1) + (225, 275)))) for k in (0, ln)]
                head = lambda u, low=low, ln=ln: min(full, low[0] + (low[1] - low[0]) * u / ln) - .02  # noqa: E731,B023
            else:
                head = lambda u: ztop  # noqa: E731,B023
            cells = st.coursed(ln, lambda u: -2.8, head, rng, (.32, .46), (.6, 1.3))
            out = []
            for c in cells:
                e = st.chipped(np.c_[c, np.zeros(4)][None], rng, sides=1)[0]
                q = a + d * e[:, :1]
                out.append(ax(q[:, 0], q[:, 1], e[:, 1]))
            out = np.array(out)
            want = np.array([-sx, 0]) if part == 0 else np.array([-sx * .3, 1 if part == 1 else -1])
            q = out[0]
            nr = np.cross(q[4] - q[0], q[8] - q[0])
            if nr @ (ax.f * want[0] + ax.l * want[1]) < 0:
                out = out[:, ::-1]
            st.blocks(m, out, depth=.18, dome=.014, rough=.01, seed=int(rng.integers(1e6)), color=(.2, .04, .1, .2 if part == 0 else 0))
        m.box(ax(edge + sx * 1.9, 0, (top - 2.8) / 2 - .04), (3.6, 2 * half + .4, top + 2.8), "Stone_Rubble", ax.r, 0, (.7, 0, .3, .3))
        m.box(ax(edge + sx * 1.35, 0, (top + full) / 2 - .1), (.6, 2 * half + .4, full - top - .1), "Stone_Rubble", ax.r, 0, (.7, 0, .3, .3))
        for i in range(5):
            m.box(ax(edge + sx * .45, -3.6 + 1.8 * i, top + .1), (1.1, 1.78, .24), "Stone_Ashlar", ax.r, .025, (.3, .1, .2, .6))
        m.hull_points([ax(edge + sx * x, y, z) for x in (0, 3.6) for y in (-half - .8, half + .8) for z in (-2.8, top)])


def _north_girders(t, ax, rng):
    """Long squared beams, bearing on corbel tiers that shorten the middle span, and struts."""
    zd = north_deck
    ys = np.linspace(-2.95, 2.95, 7)
    seats = [(-24.4, -8.9), (-9.1, 9.1), (8.9, 24.4)]
    for a, b in seats:
        for i, y in enumerate(ys):
            w = .40 + rng.uniform(-.03, .03)
            n = 7
            xs = np.linspace(a + rng.uniform(-.1, .1), b + rng.uniform(-.1, .1), n)
            pts = [ax(x, y, float(zd(x)) - .52 - .012 * math.sin(math.pi * (x - a) / (b - a))) for x in xs]
            t.sweep([(-w / 2, -.26), (w / 2, -.26), (w / 2, .24), (-w / 2, .24)], pts, "Timber_Dark", color=(.3, .05, .08, .75))
    for cx in (-9.0, 9.0):
        base = float(zd(cx)) - 1.40
        for tier, (reach, zt) in enumerate(((1.7, .0), (2.9, .30))):
            for y in ys:
                slope = (zd(cx + reach) - zd(cx - reach)) / (2 * reach) * (tier * .5 + .4)
                a, b = ax(cx - reach, y, base + zt + .15 - slope * reach), ax(cx + reach, y, base + zt + .15 + slope * reach)
                t.beam(a, b, .34, .28, "Timber_Dark", .018, (.3, .08, .06, .85))
            for x in (-reach + .3, reach - .3) if tier == 0 else ():
                t.beam(ax(cx + x, -3.4, base + zt + .30), ax(cx + x, 3.4, base + zt + .30), .26, .10, "Timber_Dark", .012, (.3, .05, .1, .8))
        # raking struts from the pier shoulders
        for s in (-1, 1):
            for y in (ys[0], ys[3], ys[6]):
                x = cx + s * 1.0
                if s * cx < 0:  # keep the navigation box clear: struts die at 5.3 m or above
                    end = cx + s * 3.6
                else:
                    end = cx + s * 4.3
                t.beam(ax(x, y, base - .75), ax(end, y, float(zd(end)) - .80), .24, .26, "Timber_Dark", .015, (.35, .05, .15, .8))
    for sx in (-1, 1):
        edge = sx * 23.5
        for y in ys:
            t.beam(ax(edge - sx * 1.7, y, float(zd(edge - sx * 1.7)) - .92), ax(edge + sx * .9, y, float(zd(edge + sx * .3)) - .92), .34, .26, "Timber_Dark", .015, (.3, .05, .1, .8))


def _north_wheel_runs(t, ax, rng):
    """Iron-shod wheel runs, renewed in lengths."""
    zd = north_deck
    for y in (-.78, .78):
        x = -23.8
        while x < 23.7:
            w = min(rng.uniform(2.6, 4.2), 23.8 - x)
            new = rng.random() < .22
            n = 5
            pts = [ax(x + .01 + (w - .02) * i / (n - 1), y + .02 * math.sin(x), float(zd(x + w * i / (n - 1))) + .012) for i in range(n)]
            t.sweep([(-.19, -.025), (.19, -.025), (.18, .018), (.07, .006), (-.07, .006), (-.18, .018)], pts, "Timber_Pale" if new else "Timber_Worn",
                    color=(.25, .55, 0, 0))
            for k in (.12, w - .12):
                for q in (-.13, .13):
                    c = ax(x + k, y + q, float(zd(x + k)) + .031)
                    t.cylinder(c - (0, 0, .02), c + (0, 0, .004), .016, .010, 7, "Iron", color=(.5, .5, 0, 0))
            x += w


def _north_edge(t, ax, rng, side):
    """Stone kerb with chamfered outside corners, then posts and rails along one side."""
    zd = north_deck
    x = -24.4
    while x < 24.4 - .05:
        w = min(rng.uniform(.95, 1.5), 24.4 - x)
        if 24.4 - x - w < .4:
            w = 24.4 - x
        n = 4
        pts = [ax(x + .006 + (w - .012) * i / (n - 1), side * 3.18, float(zd(x + w * i / (n - 1)))) for i in range(n)]
        s = side
        prof = [(-.17, -.12), (.17, -.12), (.17, .20), (.14, .235), (-.14, .235), (-.17, .20)]
        t.sweep(prof, pts, "Stone_Step", color=(.25 + rng.uniform(-.06, .06), .25, .12, 0))
        x += w
    # rail: heavy posts mortised through the kerb line, two rails, a rubbing face
    posts = np.arange(-24.0, 24.1, 2.4)
    for x in posts:
        z = float(zd(x))
        post(t, ax(x, side * 3.46, z - .6), 1.78 + rng.uniform(-.02, .02), .19, "Timber_Dark", False, ax.r, wear=.3)
        # The posts vary by 2 cm. House every head in its cap.
        t.box(ax(x, side * 3.46, z + 1.1925), (.25, .25, .085), "Timber_Dark", ax.r, .012, (.2, .3, .15, 0))
        t.beam(ax(x, side * 3.52, z - .15), ax(x, side * 4.05, z - .22), .13, .15, "Timber_Dark", .01, (.3, .05, .1, 0))
        t.beam(ax(x, side * 4.0, z - .2), ax(x, side * 3.56, z + .55), .10, .10, "Timber_Dark", .01, (.3, .05, .1, 0))
    for a, b in zip(posts, posts[1:]):
        for zz, w, h in ((1.05, .13, .13), (.62, .07, .14)):
            t.beam(ax(a, side * 3.46, float(zd(a)) + zz + rng.uniform(-.01, .01)), ax(b, side * 3.46, float(zd(b)) + zz + rng.uniform(-.01, .01)), w, h, "Timber_Worn", .012, (.15, .3 if zz > 1 else .1, .05, 0))
        for k in (.33, .67):
            x = a + (b - a) * k
            t.beam(ax(x, side * 3.46, float(zd(x)) + .30), ax(x, side * 3.46, float(zd(x)) + .60), .06, .06, "Timber_Dark", .006, (.2, .05, .05, 0))
        t.beam(ax(a, side * 3.46, float(zd(a)) + .29), ax(b, side * 3.46, float(zd(b)) + .29), .09, .08, "Timber_Dark", .008, (.3, .05, .1, 0))


def north():
    ax, rng = NORTH, np.random.default_rng(1588)
    zd = north_deck
    m = Mesh("SM_NorthCrossing_Piers")
    _north_piers(m, ax, rng)
    _north_seats(m, ax, rng)
    st.tint(m, 0, weather(True, .35, 33))
    save(m.name, "Bridges", m, collision="complex")

    t = Mesh("SM_NorthCrossing_Deck")
    _north_girders(t, ax, rng)
    # joists
    for x in np.arange(-23.6, 23.7, .82):
        t.beam(ax(x, -3.42 - rng.uniform(0, .12), float(zd(x)) - .20), ax(x, 3.42 + rng.uniform(0, .12), float(zd(x)) - .20), .16, .15, "Timber_Dark", .01, (.25, .05, .1, .7))

    track = lambda x, y: .75 * np.exp(-((np.abs(np.abs(y) - .78)) / .17) ** 2) + .25 * np.exp(-(y / .4) ** 2)  # noqa: E731
    deck_end, half_width = 23.9, 3.02
    planks(t, ax, -deck_end, deck_end, -half_width, half_width, lambda x: float(zd(x)), rng, (.20, .33), .11, "Timber_Worn", wear=track, overhang=.0, color=(.2, .12, .05, 0))
    _north_wheel_runs(t, ax, rng)
    for side in (1, -1):
        _north_edge(t, ax, rng, side)
    north_thresholds(t, deck_end, half_width)
    st.tint(t, 0, weather(False, .15, 14, grime=.2))
    save(t.name, "Bridges", t, collision="complex")


def rows():
    return [city_row(n) for n in ("SM_SouthArch_Body", "SM_SouthArch_Deck", "SM_NorthCrossing_Piers", "SM_NorthCrossing_Deck")]


def build():
    south()
    north()
