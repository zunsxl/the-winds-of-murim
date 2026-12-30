"""Retaining walls, the bank wall, screens and court walls."""
from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor

from tools.shuangjin.arch import roofs
from tools.shuangjin.infra import bank_stone, drying, practice
from tools.shuangjin.infra.kit import *  # noqa: F401,F403

CELL = 60.0
MOON = (276.44, 252.90, 12.0, 1.10)  # round opening in the slip screen: centre east, south, height, clear radius


class Run:
    """A plan polyline with top and foot heights. u is arc length. The exposed side is LEFT of travel."""

    def __init__(self, line):
        a = np.array(line, float)
        keep = [0] + [i for i in range(1, len(a)) if np.linalg.norm(a[i, :2] - a[i - 1, :2]) > 1e-3]
        a = a[keep]
        self.a = a
        self.u = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(a[:, :2], axis=0), axis=1))])
        self.len = float(self.u[-1])

    def top(self, u):
        return np.interp(u, self.u, self.a[:, 2])

    def foot(self, u):
        return np.interp(u, self.u, self.a[:, 3])

    def xy(self, u):
        return np.interp(u, self.u, self.a[:, 0]) - 225.0, 275.0 - np.interp(u, self.u, self.a[:, 1])

    def left(self, u):
        k = np.clip(np.searchsorted(self.u, np.asarray(u, float), "right") - 1, 0, len(self.u) - 2)
        d = np.diff(self.a[:, :2], axis=0)[k]
        n = np.stack([d[..., 1], d[..., 0]], -1)  # left of travel, Blender frame
        return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)

    def at(self, u, out, z):
        """Points at arc length u, `out` metres proud of the line toward the exposed side."""
        u, out, z = np.broadcast_arrays(np.asarray(u, float), out, z)
        x, y = self.xy(u)
        n = self.left(u)
        return np.stack([x + n[..., 0] * out, y + n[..., 1] * out, z], -1)

    def straight(self, bend=18.0, longest=60.0):
        """Split at sharp corners so no stone wraps an angle."""
        d = np.diff(self.a[:, :2], axis=0)
        ang = np.degrees(np.arctan2(d[:, 1], d[:, 0]))
        cuts = [0]
        for i in range(1, len(d)):
            t = abs((ang[i] - ang[i - 1] + 180) % 360 - 180)
            if t > bend or self.u[i] - self.u[cuts[-1]] > longest:
                cuts.append(i)
        cuts.append(len(self.a) - 1)
        return [Run(self.a[a:b + 1]) for a, b in zip(cuts, cuts[1:]) if b > a]


def _rubble_outlines(ln, lo, hi, zref, sz, rng, inside, u0, detail):
    """Plan of the rubble in one face: cells about sz across, clipped to its sloping top."""
    zmin = min(lo(u) for u in np.linspace(0, ln, 30))
    polys = []
    for q in st.voronoi_cells(ln, zref - zmin, sz, rng, 1.5, .44, .14):
        q = q + (0, zmin)
        c = q.mean(0)
        a, b = lo(c[0]), hi(c[0])
        if c[1] < a - sz * .4 or c[1] > b + sz * .2:
            continue
        sl = (hi(min(ln, c[0] + .3)) - hi(max(0, c[0] - .3))) / .6 if ln > .6 else 0
        q = st.clip(q, np.array([-sl, 1.0]), b - sl * c[0])
        if len(q) < 3 or (inside is not None and not inside(c[0] + u0, c[1])):
            continue
        q = st.shrink(q, .008)
        if len(q) >= 3 and st.area(q) > .012:
            polys.append(st.resample(q, 9 if not detail else 12))
    return polys


def face(m, r, z0, z1, rng, style="ashlar", out=0.0, batter=.04, color=(.28, .05, .15, 0), size=None, seed=None, u0=0.0, u1=None, inside=None, detail=True,
         thick=None, ext=(0.0, 0.0), lens=(.45, 1.1), finish=None):
    """Stone face between z0(u) and z1(u) (callables of arc length), laid on a closed core.

    thick is how far the core runs behind the line. By default 0.28 m, or 0.04 m for the faces of a two-sided wall, whose cores meet in the middle.
    For ashlar, an optional finish gets each block's original outline, modelled points and colours before weathering."""
    u1 = r.len if u1 is None else u1
    ln = u1 - u0
    if ln < .12:
        return
    seed = int(rng.integers(1e6)) if seed is None else seed
    thick = thick if thick is not None else (.04 if out > .1 else .28 + max(0.0, -out))
    lo, hi = lambda u: float(z0(u + u0)), lambda u: float(z1(u + u0))
    zref = max(hi(u) for u in np.linspace(0, ln, 12))
    lift_ = lambda u, z: out + batter * np.maximum(0, zref - z)  # noqa: E731
    if style == "ashlar":
        cells = st.coursed(ln, lo, hi, rng, size or (.26, .40), lens, split=.08, inside=inside)
        if not len(cells):
            return
        c = np.concatenate([cells, np.zeros((*cells.shape[:2], 1))], 2)
        o = st.chipped(c, rng, (.006, .024), .12, (.03, .08), .008, 1)
        jut = rng.uniform(-.008, .012, (len(o), 1))
        p = r.at(o[..., 0] + u0, lift_(o[..., 0], o[..., 1]) + jut, o[..., 1])
        st.blocks(m, p[:, ::-1], depth=.14, mat="Stone_Ashlar", profile=st.ROUNDED if detail else ((0, .02), (.014, .001)), dome=.012, rough=.009, color=color, vary=.12, joint_moss=.35, seed=seed, core=detail)
        if finish:
            finish(cells, m.v[-1].reshape(len(cells), -1, 3), m.c[-1].reshape(len(cells), -1, 4))
    else:
        polys = _rubble_outlines(ln, lo, hi, zref, size or .40, rng, inside, u0, detail)
        if not polys:
            return
        o = st.soften(np.array(polys), .20)
        jut = rng.uniform(-.02, .03, (len(o), 1))
        p = r.at(o[..., 0] + u0, lift_(o[..., 0], o[..., 1]) + jut, o[..., 1])
        st.blocks(m, p[:, ::-1], depth=.13, mat="Stone_Rubble", profile=((0, .038), (.014, .010), (.045, .001)) if detail else ((0, .028), (.026, .002)), dome=.022, rough=.022, rough_freq=3.5, core=detail,
                  color=color, vary=.14, joint_moss=.45, seed=seed)
    core(m, r, lambda u: lo(u - u0), lambda u: hi(u - u0), u0, u1, lambda z: lift_(0, z) - .05, thick, ext)


def core(m, r, z0, z1, u0, u1, front, thick, ext=(0.0, 0.0), mat="Stone_Rubble"):
    """Closed hearting behind a stone face: front, back, top, bottom and both ends, so no wall is a shell.

    front(z) is the offset of its near side. ext lengthens the ends, to fill the wedge where two runs meet at a corner."""
    us = np.unique(np.concatenate([np.linspace(u0, u1, max(2, int((u1 - u0) / 1.6) + 1)), r.u[(r.u > u0 + .05) & (r.u < u1 - .05)]]))
    lo, hi = np.array([z0(u) for u in us]), np.array([z1(u) for u in us])
    hi = np.maximum(hi, lo + .05)
    n = r.left(np.clip(us, u0 + 1e-4, u1 - 1e-4))
    run = np.stack([n[:, 1], -n[:, 0], np.zeros(len(us))], 1)
    push = np.zeros(len(us))
    push[0], push[-1] = -ext[0], ext[1]
    f0, f1 = np.array([front(z) for z in lo]), np.array([front(z) for z in hi])
    ring = [r.at(us, f0, lo), r.at(us, f1, hi), r.at(us, np.full(len(us), -thick), hi), r.at(us, np.full(len(us), -thick), lo)]
    ring = [p + run * push[:, None] for p in ring]
    k = len(us)
    v = np.concatenate(ring)
    faces = [(i + 1 + k * a, i + k * a, i + k * ((a + 1) % 4), i + 1 + k * ((a + 1) % 4)) for a in range(4) for i in range(k - 1)]
    faces += [(0, 3 * k, 2 * k, k), (k - 1, 2 * k - 1, 3 * k - 1, 4 * k - 1)]
    p = v[list(faces[0])]
    if np.cross(p[1] - p[0], p[2] - p[0])[:2] @ n[0] < 0:
        faces = [q[::-1] for q in faces]
    tone = np.concatenate([np.tile((.75, 0, .35, 0), (2 * k, 1)), np.tile((.42, .08, .3, 0), (2 * k, 1))])
    m.add(v, faces, mat, color=tone)


def end_face(m, r, z0, z1, rng, u, out0, out1, style="ashlar", size=None, color=(.28, .08, .15, 0)):
    """Dressed return closing the end of a wall at arc length u, from out0 (near side) back to out1."""
    far = u > r.len / 2
    k = min(max(u, 1e-3), r.len - 1e-3)
    p, q = r.at(k, out0, 0.0), r.at(k, out1, 0.0)
    tip = r.at(r.len if far else 0.0, 0.0, 0.0) - r.at(k, 0.0, 0.0)
    p, q = p + tip, q + tip
    line = [[p[0] + 225, 275 - p[1], 0, 0], [q[0] + 225, 275 - q[1], 0, 0]]
    away = r.at(r.len, 0.0, 0.0) - r.at(r.len - .01, 0.0, 0.0) if far else r.at(0.0, 0.0, 0.0) - r.at(.01, 0.0, 0.0)
    e = Run(line)
    if e.left(0.0) @ away[:2] < 0:
        e = Run(line[::-1])
    face(m, e, lambda _: z0, lambda _: z1, rng, style, .05, .0, size=size or ((.26, .38) if style == "ashlar" else .34), color=color, thick=.16)


def coping(m, r, z, rng, width=.40, thick=.13, over=.05, mat="Stone_Ashlar", u0=0.0, u1=None, color=(.28, .2, .2, 0), lens=(.6, 1.3),
           fitted=False, big=(.015, .035)):
    """Loose or fitted caps, top at z(u). Return the laid stones so a face can follow their joints."""
    u1 = r.len if u1 is None else u1
    quads, u = [], u0
    while u < u1 - .03:
        n = min(u + rng.uniform(*lens), u1)
        if u1 - n < lens[0] * .5:
            n = u1
        j, g = rng.uniform(-.008, .008, 4), .006
        out = rng.uniform(-.012, .012)
        if fitted:
            j, g, out = j * .15, .0025, out * .15
        zz = [float(z(k)) + e for k, e in ((u, j[0]), (n, j[1]))]
        o1, o0 = over + out, over - width
        quads.append([r.at(u + g, o1, zz[0]), r.at(u + g, o0, zz[0]), r.at(n - g, o0, zz[1]), r.at(n - g, o1, zz[1])])
        u = n
    if quads:
        q = np.array(quads)[:, ::-1]
        nr = np.cross(q[0, 1] - q[0, 0], q[0, 2] - q[0, 0])
        if nr[2] < 0:
            q = q[:, ::-1]
        st.slabs(m, q, thick, mat, (2, 1), arris=(.006 if fitted else .014,), drop=(.005 if fitted else .012, 0), color=color, vary=.12, seed=int(rng.integers(1e6)),
                 rough=.003 if fitted else .007, chip=(0, .003) if fitted else (0, .012), broken=0 if fitted else .22, big=big, closed=True)
        # A corner broken off a narrow cap by more than that reads as a stone that has slipped back.
        return m.v[-1].reshape(len(quads), -1, 3)


def district_of(c):
    centres = np.array([[l["e"], l["s"]] for l in c["lots"]])
    d = [l["district"][:2] for l in c["lots"]]
    return lambda p: d[int(np.argmin(np.linalg.norm(centres - p, axis=1)))]


def nearest_way(c):
    pts = []
    for t in c["streets"]:
        for a, b in zip(t["points"], t["points"][1:]):
            n = max(2, int(math.dist(a[:2], b[:2]) / 3))
            pts += [np.array(a[:2]) + (np.array(b[:2]) - a[:2]) * k / n for k in range(n + 1)]
    pts = np.array(pts)
    return lambda p: float(np.linalg.norm(pts - p, axis=1).min())


def guard_rail(m, r, z, rng, u0, u1, kind="stone"):
    """Low guard at a public drop: stone posts, one slab or two rails."""
    n = max(1, round((u1 - u0) / 2.1))
    us = np.linspace(u0 + .1, u1 - .1, n + 1)
    for u in us:
        b = r.at(u, -.16, float(z(u)))
        t = r.left(u)
        rot = np.stack([np.array([-t[1], t[0], 0]), np.array([-t[0], -t[1], 0]), st.UP], 1)
        h = .98 + rng.uniform(-.03, .03)
        m.box(b + (0, 0, h / 2 - .08), (.22, .22, h + .16), "Stone_Ashlar", rot, .022, (.3, .25, .15, 0), (0, 0, 1))
        m.box(b + (0, 0, h + .035), (.18, .18, .08), "Stone_Ashlar", rot, .03, (.3, .4, .2, 0), (0, 0, 1))
    for a, b in zip(us, us[1:]):
        pa, pb = r.at(a, -.16, float(z(a))), r.at(b, -.16, float(z(b)))
        if kind == "stone":
            m.beam(pa + (0, 0, .40), pb + (0, 0, .40), .11, .52, "Stone_Ashlar", .012, (.28, .12, .18, 0))
            m.beam(pa + (0, 0, .75), pb + (0, 0, .75), .17, .14, "Stone_Ashlar", .03, (.2, .5, .1, 0))
        else:
            for h, w in ((.80, .11), (.42, .09)):
                m.beam(pa + (0, 0, h + rng.uniform(-.02, .02)), pb + (0, 0, h + rng.uniform(-.02, .02)), w, w, "Timber_Worn", .012, (.2, .45 if h > .6 else .15, .1, 0))


def closers(c):
    """The survey traces terrace edges in short runs. Join neighbouring ends wherever the ground really steps between them."""
    from tools.shuangjin.survey import ground
    rows_ = [r for r in c["retaining"] if r.get("kind") != "bund"]
    a = np.array([r["line"][0] for r in rows_], float)
    b = np.array([r["line"][-1] for r in rows_], float)
    out, used = [], set()
    for i, p in enumerate(b):
        d = np.linalg.norm(a[:, :2] - p[:2], axis=1)
        for j in np.argsort(d)[:6]:
            q = a[j]
            if j == i or not .06 < d[j] < 3.2 or j in used or abs(q[2] - p[2]) > .9:
                continue
            u = (q[:2] - p[:2]) / d[j]
            left = np.array([u[1], -u[0]])
            t = np.array([.25, .5, .75])[:, None]
            m = p[:2] + (q[:2] - p[:2]) * t
            hi, lo = m - left * .75, m + left * .75
            step = np.asarray(ground.height(hi[:, 0], hi[:, 1])) - np.asarray(ground.height(lo[:, 0], lo[:, 1]))
            if np.median(step) > .4:
                n = max(1, int(d[j] / .6))
                push = np.append(left * .14, [0, 0])  # just proud of the cut earth face
                line = [list(p + (q - p) * k / n + push) for k in range(n + 1)]
                out.append({**rows_[i], "id": rows_[i]["id"] + "+", "line": line, "guard": False, "kind": "retaining" if np.median(step) > 1.25 else "garden"})
                used.add(j)
                break
    print(f"[infra] retaining: {len(out)} gaps between survey runs closed", flush=True)
    return out


def _seen_from_ways(p, streets):
    """Whether each point lies close enough to a way for people to see it."""
    ok = np.zeros(len(p), bool)
    for t in streets:
        a = np.array(t["points"], float)[:, :2]
        for u, v in zip(a, a[1:]):
            d = v - u
            k = np.clip(((p - u) @ d) / max(d @ d, 1e-9), 0, 1)
            ok |= np.linalg.norm(p - u - k[:, None] * d, axis=1) < 11
    return ok


def _drop_walled(ok, p, lines):
    """Clear ok, in place, for every point that a wall or bank line already covers."""
    for ln in lines:
        lo, hi = ln.min(0) - 1, ln.max(0) + 1
        w = np.flatnonzero(ok & (p[:, 0] > lo[0]) & (p[:, 0] < hi[0]) & (p[:, 1] > lo[1]) & (p[:, 1] < hi[1]))
        for u, v in zip(ln, ln[1:]):
            if not len(w):
                break
            d = v - u
            k = np.clip(((p[w] - u) @ d) / max(d @ d, 1e-9), 0, 1)
            ok[w[np.linalg.norm(p[w] - u - k[:, None] * d, axis=1) < .62]] = False


def _patches(left):
    """Groups of grid cells no more than two cells apart. Empties the set it is given."""
    while left:
        stack, comp = [left.pop()], []
        while stack:
            a, b = stack.pop()
            comp.append((a, b))
            for da in (-2, -1, 0, 1, 2):
                for db in (-2, -1, 0, 1, 2):
                    q = (a + da, b + db)
                    if q in left:
                        left.remove(q)
                        stack.append(q)
        yield comp


def strays(c, lines, flights):
    """Any abrupt earth step near a way that no survey run or closer covers gets a wall of its own."""
    from tools.shuangjin.infra.streets import Rect
    from tools.shuangjin.survey import ground
    g = ground.load()
    cs, e0, s0, e1, s1 = .3, 40.0, 16.0, 440.0, 498.0
    es, ss = np.arange(e0, e1, cs), np.arange(s0, s1, cs)
    H = np.vstack([g.surface(*np.meshgrid(es, ss[i:i + 160]))[0] for i in range(0, len(ss), 160)])
    step = np.zeros(H.shape, bool)
    step[:, 1:] |= np.abs(np.diff(H, axis=1)) > .5
    step[1:] |= np.abs(np.diff(H, axis=0)) > .5
    iy, ix = np.nonzero(step)
    p = np.stack([es[ix], ss[iy]], 1)
    ok = _seen_from_ways(p, c["streets"])
    _drop_walled(ok, p, [np.array(row["line"], float)[:, :2] for row in [*lines, *c["banks"], *c["walls"]]])
    d, slope, _ = g.coast_near(p[:, 0], p[:, 1])
    ok &= ~(d < 13)
    berm = np.array(c["berm"]["line"], float)
    for u, v in zip(berm, berm[1:]):
        k = np.clip(((p - u) @ (v - u)) / ((v - u) @ (v - u)), 0, 1)
        ok &= np.linalg.norm(p - u - k[:, None] * (v - u), axis=1) > 4
    for l in c["lots"]:
        ok &= Rect(l["e"], l["s"], l["w"], l["d"], l["yaw"]).sdf(p) > .45
    for f in flights:
        ok &= f.sdf(p) > .15
    left = {(int(a), int(b)) for a, b in zip(iy[ok], ix[ok])}
    out = []
    for comp in _patches(left):
        if len(comp) < 3:
            continue
        q = np.array([[es[b], ss[a]] for a, b in comp])
        m = q.mean(0)
        ax = np.linalg.eigh((q - m).T @ (q - m))[1][:, 1]
        t = (q - m) @ ax
        n = max(1, int(np.ptp(t) / .9))
        cut = np.linspace(t.min() - .25, t.max() + .25, n + 2)
        pts = [m + ax * k for k in cut] if n < 2 else [q[np.abs(t - k) < .75].mean(0) + ax * (k - t[np.abs(t - k) < .75].mean()) for k in cut if (np.abs(t - k) < .75).any()]
        pts = np.array(pts)
        if len(pts) < 2 or np.linalg.norm(pts[-1] - pts[0]) < .5:
            continue
        nr = np.array([ax[1], -ax[0]])
        mid = pts[len(pts) // 2]
        if g.surface(*(mid + nr * .8))[0] > g.surface(*(mid - nr * .8))[0]:  # low side belongs on the left
            pts, nr = pts[::-1], -nr
        hi, lo = g.surface(*(pts - nr * .7).T)[0], g.surface(*(pts + nr * .7).T)[0]
        if np.median(hi - lo) > .4:
            pts = pts + nr * .12
            out.append({"id": f"RWS-{len(out):03d}", "kind": "retaining" if np.median(hi - lo) > 1.25 else "garden", "guard": False, "line": [[*a, h, f] for a, h, f in zip(pts.tolist(), hi.tolist(), np.minimum(lo, hi - .1).tolist())]})
    print(f"[infra] retaining: {len(out)} stray steps walled", flush=True)
    return out


OPENING = .60  # a recorded line that goes further than this into a way crosses it: steps or a gate stand there


def ways_and_cheeks(c, foot=.20, head=.10):
    """The walking strips, and the ground each flight holds between its own cheek walls."""
    from tools.shuangjin.infra.streets import Rect, Strip
    ways = [Strip(t["points"], t["width"] + (-.3 if t["kind"] == "path" else .02)) for t in c["streets"] if t["kind"] != "deck"]
    cheeks = []
    for f in c["stairs"]:
        a, b = sorted((np.array(f["from"], float), np.array(f["to"], float)), key=lambda p: p[2])
        v = (b - a)[:2]
        ln = float(np.linalg.norm(v))
        # The cheeks run from 25 cm before the first riser to 15 cm past the last. A wall butts against their ends.
        m = a[:2] + v / ln * (ln + head - foot) / 2
        cheeks.append(Rect(*m, ln + head + foot, f["width"] + .84, math.degrees(math.atan2(v[1], v[0]))))
    return ways, cheeks


def _pieces(a, keep):
    out, cur = [], []
    for i, k in enumerate(keep):
        if k:
            cur = cur or [i]
            cur.append(i + 1)
        elif cur:
            out.append(a[cur])
            cur = []
    return out + ([a[cur]] if cur else [])


def _set_back(a, why, ways):
    """Move the built points of a recorded line, in place, out to the edge of a way that the survey traced them inside."""
    used = np.zeros(len(a), bool)
    used[:-1] |= why == ""
    used[1:] |= why == ""
    for _ in range(3):  # where two ways meet, the first step can land in the other
        moved = False
        for r in ways:
            d = r.sdf(a[:, :2])
            for i in np.flatnonzero(used & (d < .008) & (d > -OPENING)):
                h = .01
                g = np.array([r.sdf(a[i, :2] + (h, 0)) - r.sdf(a[i, :2] - (h, 0)), r.sdf(a[i, :2] + (0, h)) - r.sdf(a[i, :2] - (0, h))])
                if np.linalg.norm(g) > 1e-6:
                    a[i, :2] += g / np.linalg.norm(g) * (.012 - d[i])
                    moved = True
        if not moved:
            break


def wall_parts(line, ways, cheeks, recorded=True):
    """What is left to build of a wall line, as (parts, reason per 20 cm piece: "", "cheek" or "opening").

    Only a flight holds its own ground. A recorded wall on the edge of a street, a rest or a landing is built, and set
    back to that edge where the survey traced it a hand's width inside. Lines this module adds itself stop at every way."""
    a = np.array(line, float)
    lo, hi = a[:, :2].min(0) - 3, a[:, :2].max(0) + 3
    ways, cheeks = ([r for r in group if r.box[0] < hi[0] and r.box[2] > lo[0] and r.box[1] < hi[1] and r.box[3] > lo[1]] for group in (ways, cheeks))
    if not ways and not cheeks:
        return [a], np.full(len(a) - 1, "", object)
    fine = [a[0]]
    for p, q in zip(a, a[1:]):
        near = min(r.sdf(np.array([p[:2], q[:2], (p[:2] + q[:2]) / 2])).min() for r in ways + cheeks)
        n = max(1, math.ceil(math.dist(p[:2], q[:2]) / .2)) if near < 2.5 + math.dist(p[:2], q[:2]) / 4 else 1
        fine += [p + (q - p) * k / n for k in range(1, n + 1)]
    a = np.array(fine)
    mid = (a[1:, :2] + a[:-1, :2]) / 2
    why = np.full(len(mid), "", object)
    depth = np.min([r.sdf(mid) for r in ways], axis=0) if ways else np.full(len(mid), 9.)
    if recorded:
        inside = np.flatnonzero(depth <= 0)
        for run in np.split(inside, np.flatnonzero(np.diff(inside) > 1) + 1):
            if len(run) and depth[run].min() < -OPENING:
                why[run] = "opening"
    else:
        why[depth <= 0] = "opening"
    if cheeks:
        why[np.min([r.sdf(mid) for r in cheeks], axis=0) <= 0] = "cheek"
    if recorded:
        _set_back(a, why, ways)
    return _pieces(a, why == ""), why


HOLDS = .35  # a step lower than this is a bank, not a wall
RAKE = .14   # a coping may follow a lane this steep. Where the wall runs down faster it goes down in level courses
COURSE, DROP = .80, .30  # the usual length of such a course, and the most one steps down


def steps(r):
    """Level courses [(u0, u1, top)] for every stretch of a wall whose recorded top falls faster than RAKE.

    A raked coping has nothing to stand on at its foot: it reads as a beam that has slid off the wall."""
    u = np.linspace(0, r.len, max(3, int(r.len / .1) + 1))
    t = r.top(u)
    steep = np.abs(np.gradient(t, u)) > RAKE
    out, i = [], 0
    while i < len(u):
        if not steep[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(u) and steep[j + 1:j + 6].any():
            j += 1
        a, b = float(u[i]), float(u[j])
        if r.len - b < .45:
            b = r.len
        if a < .45:
            a = 0.0
        if b - a < .4:
            a, b = max(0.0, min(a, r.len - .4)), min(r.len, max(b, a + .4))
        a = max(a, out[-1][1]) if out else a
        if b - a > .05:
            fall = float(np.ptp(r.top(np.linspace(a, b, 40))))
            n = max(1, min(max(round((b - a) / COURSE), math.ceil(fall / DROP - 1e-6)), int((b - a) / .36)))
            cut = np.linspace(a, b, n + 1)
            out += [(float(p), float(q), float(r.top(np.linspace(p, q, 12)).max())) for p, q in zip(cut, cut[1:])]
        i = j + 1
    return out


CAP, OVER = .46, .05  # width of a wall coping and how far it stands out over the face


def corners(runs):
    """Where the copings of two runs would cross: ({run: [trim at its start, trim at its end]}, [(plan outline, top, foot, run)]).

    Both stop short, and one stone cut to the corner lies over the joint."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import ConvexHull, cKDTree
    ends = [(i, e) for i in range(len(runs)) for e in (0, 1)]
    spot = np.array([runs[i].a[-e, :2] for i, e in ends])
    away = np.array([(lambda a: a / np.linalg.norm(a))((runs[i].a[1] - runs[i].a[0] if e == 0 else runs[i].a[-2] - runs[i].a[-1])[:2]) for i, e in ends])
    pairs = cKDTree(spot).query_pairs(.34, output_type="ndarray")
    if not len(pairs):
        return {}, []
    group = connected_components(coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(ends),) * 2), directed=False)[1]
    trims, stones = {}, []
    for k in np.flatnonzero(np.bincount(group) > 1):
        ids = np.flatnonzero(group == k)
        ids = ids[[runs[ends[j][0]].len > .7 for j in ids]]
        if len(ids) < 2 or len({ends[j][0] for j in ids}) < 2:
            continue
        turn = np.degrees(np.arccos(np.clip(away[ids] @ away[ids].T, -1, 1)))
        turn = turn[(turn > 28) & (turn < 162)]
        if not len(turn):
            continue
        back = float(np.clip(CAP / 2 / math.tan(math.radians(turn.min()) / 2) + .20, .30, .85))
        outline, tops, foot = [], [], []
        for j in ids:
            i, e = ends[j]
            r = runs[i]
            t = min(back, .42 * r.len)
            trims.setdefault(i, [0.0, 0.0])[e] = t
            u = t if e == 0 else r.len - t
            level = next((z for a, b, z in steps(r) if a - 1e-6 <= u <= b + 1e-6), float(r.top(u)))
            outline += [r.at(u, OVER, 0.0)[:2], r.at(u, OVER - CAP, 0.0)[:2], r.at(0.0 if e == 0 else r.len, OVER, 0.0)[:2], r.at(0.0 if e == 0 else r.len, OVER - CAP, 0.0)[:2]]
            tops.append(level)
            foot.append(float(r.top(u)))
        hull = np.array(outline)
        hull = hull[ConvexHull(hull).vertices]
        keep = np.linalg.norm(hull - np.roll(hull, 1, 0), axis=1) > .06
        stones.append((hull[keep] if keep.sum() > 2 else hull, max(tops), min(foot), int(ends[ids[0]][0])))
    return trims, stones


def corner_stone(m, outline, top, low, mat, seed, thick=.14):
    """A cap cut to the corner, on a block that takes up the difference between the runs."""
    n = len(outline)
    inner = outline + (outline.mean(0) - outline) * .10
    st.blocks(m, np.column_stack([outline, np.full(n, top)])[None], depth=thick, mat=mat, profile=((0, .012), (.012, .001)), dome=.004, rough=.006, color=(.28, .2, .2, 0), seed=seed, joint_moss=.3)
    st.blocks(m, np.column_stack([inner, np.full(n, top - thick + .006)])[None], depth=max(.12, top - low + .12), mat=mat, profile=((0, .010), (.010, .001)), rough=.006, color=(.34, .14, .2, 0), seed=seed + 1)


def cap_wall(m, r, rng, width, thick, over, mat, free=(False, False), bed=True, lens=(.6, 1.3), trim=(0.0, 0.0)):
    """Coping of a garden or retaining wall: raked where the wall follows a lane, in level courses where it runs down, and
    at a free end on a dressed stone that stands in the ground. trim leaves room for the stone of a corner."""
    first, last = trim[0], r.len - trim[1]
    low = [(max(a, first), min(b, last), z) for a, b, z in steps(r) if min(b, last) - max(a, first) > .06]

    def block(a, b, z0, z1, wide=0.0, color=(.32, .14, .2, 0)):
        t = r.left((a + b) / 2)
        rot = np.stack([np.array([t[1], -t[0], 0]), np.array([t[0], t[1], 0]), st.UP], 1)
        m.box(r.at((a + b) / 2, over - .035 - width / 2 + .03, (z0 + z1) / 2), (b - a, width - .05 + wide, z1 - z0), mat, rot, .016, color, (1, 0, 0))
    top = lambda u: next((z for a, b, z in low if a - 1e-6 <= u <= b + 1e-6), float(r.top(u)))  # noqa: E731
    at = first
    for a, b, z in [*low, (last, last, 0.0)]:
        if a - at > .05:                                      # raked, on a bed of small stone that closes the joint
            coping(m, r, r.top, rng, width, thick, over, mat, u0=at, u1=a, lens=lens)
            if bed:
                for p, q in zip(np.linspace(at, a, max(2, math.ceil((a - at) / 1.2) + 1)), np.linspace(at, a, max(2, math.ceil((a - at) / 1.2) + 1))[1:]):
                    ends = [r.at(k, over - .06 - (width - .08) / 2, float(r.top(k)) - thick - .035) for k in (p + .004, q - .004)]
                    m.beam(*ends, width - .08, .11, mat, .012, (.38, .1, .22, 0))
        if b > a:
            under = float(r.top(np.linspace(a, b, 12)).min()) - thick - .10
            block(a + .003, b - .003, under, z - thick + .004)
            coping(m, r, lambda _, z=z: z, rng, width, thick, over, mat, u0=a, u1=b, lens=(.9, 1.4))
        at = b
    for end, loose in ((0.0, free[0]), (r.len, free[1])):
        high = top(end) - thick
        if loose and r.len > .8 and high - float(r.foot(end)) > .05:
            a, b = (0.0, .36) if end == 0 else (r.len - .36, r.len)
            block(a - (.02 if end == 0 else 0), b + (.02 if end else 0), min(float(r.foot(k)) for k in (a, b)) - .35, high + .004, .05, (.34, .16, .16, 0))
    return low


def settled(part, height, land=None):
    """Bring the top of a wall down to the ground it really holds, and leave out what no longer holds any.

    The survey records a wall from the grade before the soil beside the ways was banked. In places the slope behind it now
    ends lower, and the wall would stand up like a slab in the grass. The upstand on the edge of a quay has only a ridge of
    earth between it and the water and is left as recorded. part: rows of e, s, top, foot, the low side on the left."""
    a = [part[0]]
    for p, q in zip(part, part[1:]):
        n = max(1, math.ceil(math.dist(p[:2], q[:2]) / .5))
        a += [p + (q - p) * k / n for k in range(1, n + 1)]
    a = np.array(a)
    d = np.gradient(a[:, :2], axis=0)
    left = np.stack([d[:, 1], -d[:, 0]], 1) / np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
    behind = np.max([height(*(a[:, :2] - left * o).T) for o in (.45, .7, 1.)], axis=0)
    front = np.min([height(*(a[:, :2] + left * o).T) for o in (.35, .6)], axis=0)
    over = a[:, 2] - .15 - behind > .4
    if land is not None:
        over &= np.min([land(*(a[:, :2] - left * o).T) for o in (.45, .7, 1.)], axis=0) > 0
    # the cut ends of a wall look past it: judge them by the ground next to them
    over[0], over[-1] = over[min(2, len(a) - 1)], over[max(-3, -len(a))]
    if not over.any():
        return [part]
    top = np.where(over, np.minimum(a[:, 2], behind + .15), a[:, 2])
    at = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(a[:, :2], axis=0), axis=1))])
    a[:, 2] = np.minimum(a[:, 2], np.max(top[None] - .6 * np.abs(at[:, None] - at[None]), axis=1))  # a coping steps down at a slope
    stands = ~over | (behind - front > HOLDS)
    return [q for q in _pieces(a, stands[:-1] & stands[1:]) if len(q) > 1]


def retaining(c):
    from tools.shuangjin.survey import ground
    ways, cheeks = ways_and_cheeks(c)

    chunks: dict = {}
    skipped = 0
    lines = c["retaining"] + closers(c)
    lines += strays(c, lines, ways + ways_and_cheeks(c, 0., 0.)[1])
    recorded = {id(row) for row in c["retaining"]}
    for row in lines:
        if row.get("kind") in ("bund", "kerb"):  # the ground is graded there, nothing to hold
            skipped += 1
            continue
        for r in [q for part in wall_parts(row["line"], ways, cheeks, id(row) in recorded)[0] if len(part) > 1
                  for low in settled(part, ground.height, ground.on_land) for q in Run(low).straight()]:
            if r.len < .25:
                continue
            mid = r.a[:, :2].mean(0)
            chunks.setdefault((int(mid[0] // CELL), int(mid[1] // CELL)), []).append((row, r, mid))
    # an end is joined when another run passes within reach of it
    runs = [r for items in chunks.values() for _, r, _ in items]
    from scipy.spatial import cKDTree
    pts, own = [], []
    for k, r in enumerate(runs):
        u = np.linspace(0, r.len, max(2, int(r.len / .15) + 1))
        pts.append(np.stack([np.interp(u, r.u, r.a[:, 0]), np.interp(u, r.u, r.a[:, 1])], 1))
        own.append(np.full(len(u), k))
    pts, own = np.vstack(pts), np.concatenate(own)
    tree = cKDTree(pts)
    index = {id(r): k for k, r in enumerate(runs)}
    heads = {k: [(r.a[0, :2], np.arctan2(*(r.a[1, :2] - r.a[0, :2])[::-1])), (r.a[-1, :2], np.arctan2(*(r.a[-1, :2] - r.a[-2, :2])[::-1]))] for k, r in enumerate(runs)}
    done = set()

    def joined(r, end):
        """False for a free end, otherwise the turn in degrees to the run that meets it (0 when met mid-length or already built,
        1 at an outside corner whose blocks are laid by the other run)."""
        me, p = index[id(r)], r.a[end, :2]
        other = {int(own[j]) for j in tree.query_ball_point(p, .34)} - {me}
        if not other:
            return False
        mine = heads[me][0 if end == 0 else 1][1]
        outside = 0.0
        for k in sorted(other):
            for q, ang in heads[k]:
                spot = (round(float(p[0]) * 2), round(float(p[1]) * 2))
                if np.linalg.norm(q - p) < .34:
                    turn = math.degrees((ang - mine + math.pi) % (2 * math.pi) - math.pi)
                    if 18 < abs(turn) < 162:
                        if spot not in done:
                            done.add(spot)
                            return turn
                        if (turn if end else -turn) > 0:  # the hill is on the right of travel: a right turn wraps round it
                            outside = 1.0
        return outside
    trims, stones = corners(runs)
    at = {k: (outline, top, low) for outline, top, low, k in stones}
    jobs = [(key, items, [(joined(r, 0), joined(r, -1), tuple(trims.get(index[id(r)], (0.0, 0.0))), at.get(index[id(r)])) for _, r, _ in items]) for key, items in sorted(chunks.items())]
    with ProcessPoolExecutor(5) as pool:
        names = [n for n in pool.map(retaining_chunk, jobs) if n]
    print(f"[infra] retaining: {len(names)} chunks, {skipped} bunds left to the terrain", flush=True)
    return names


def guard_runs(items):
    """{position: run} for the guard rails of one chunk. Runs of one wall that meet at a bend share one rail, set after the last."""
    out, chain = {}, []
    for i, (row, r, _) in enumerate(items):
        if chain and (items[chain[-1]][0] is not row or np.linalg.norm(items[chain[-1]][1].a[-1, :2] - r.a[0, :2]) > .01):
            chain = []
        out.pop(chain[-1], None) if chain else None
        chain.append(i)
        whole = r if len(chain) == 1 else Run(np.vstack([items[k][1].a for k in chain]))
        if row.get("guard") and float((whole.a[:, 2] - whole.a[:, 3]).max()) > .9 and whole.len >= 1.:  # two posts need a metre
            out[i] = whole
    return out


def _laced_corner(m, r, u, tall, rng):
    """Corner blocks laid long and short where two runs turn, at arc length u."""
    h0, h1 = float(r.foot(u)) - .30, float(r.top(u)) - .135
    t = r.left(min(max(u, 1e-3), r.len - 1e-3))
    rot = np.stack([np.array([t[1], -t[0], 0]), np.array([t[0], t[1], 0]), st.UP], 1)
    z, k = h0, 0
    while z < h1 - .06:
        hgt = min(.24 + .10 * rng.random(), h1 - z)
        hgt = h1 - z if h1 - z - hgt < .10 else hgt
        a_, b_ = (.46, .34) if k % 2 else (.34, .46)
        bat = .5 * (.05 if tall > 1.5 else .03) * (h1 - z)
        m.box(r.at(u, -.10 + bat, z + hgt / 2), (a_ + bat, b_ + bat, hgt - .012), "Stone_Ashlar", rot, .025, (.3 + rng.uniform(-.08, .08), .10, .18, 0), (1, 0, 0))
        z += hgt
        k += 1


# Plan east limits, south and grade along the two rear landings. Keep spouts and projecting
# stones off the steps in the 1.2 m gaps between the wall and the building plinth.
SERVICE_STEPS = {
    "RW-200": (167.99, 171.81, 63.30, 8.00),  # Customs House
    "RW-009": (301.47, 304.65, 178.80, 10.80),  # Grand Teahouse
}
APPROACH = 3.0  # clear the approach to the first step at either end, including the turn


def _service_steps(wall, run):
    if wall == "RW-296":  # The diagonal garden wall meets the west approach of RW-009.
        return SERVICE_STEPS["RW-009"]
    steps = SERVICE_STEPS.get(wall)
    # A returning side of the same wall belongs to a different alley.
    if steps and np.allclose(run.a[:, 1], steps[2], atol=.01):
        return steps
    return None


def _dress_back(m, first, steps):
    """Dress the rubble nearly flush at the alley. Blend back to the full batter beyond the treads."""
    west, east, south, grade = steps
    middle, wall, _ = P((west + east) * .5, south, grade)
    for stone in m.v[first:]:
        x, y, z = stone.T
        proud = wall - y
        if np.any((proud > 0) & (proud < .4)):
            weight = np.clip(((east - west) * .5 + APPROACH + .8 - abs(x - middle)) / .8, 0, 1)
            weight *= np.clip((grade + 3.2 - z) / .8, 0, 1)
            y += .85 * weight * np.where((proud > 0) & (proud < .4), proud, 0)


def _weep_holes(m, r, tall, rng, steps=None):
    """Drain mouths along a tall run, each with its own stain."""
    for u in np.arange(rng.uniform(.8, 2.0), r.len - .5, 3.1):
        h = r.top(u) - r.foot(u)
        if h < .9:
            continue
        z = r.foot(u) + min(.55, h * .35)
        b = r.at(u, .06 + .05 * (h if tall < 2 else h * .6), z)
        if steps:
            west, east, south, grade = steps
            middle, wall, _ = P((west + east) * .5, south, grade)
            if abs(b[0] - middle) < (east - west) * .5 + APPROACH and abs(b[1] - wall) < .5:
                continue
        t = r.left(u)
        rot = np.stack([np.array([-t[1], t[0], 0]), np.array([t[0], t[1], 0]), st.UP], 1)
        rot[:, 0] *= np.sign(np.linalg.det(rot))
        m.box(b, (.17, .22, .045), "Stone_Step", rot, .01, (.7, .1, .6, 0))
        m.box(b + (0, 0, .13), (.17, .20, .04), "Stone_Step", rot, .01, (.6, .1, .5, 0))
        m.box(b + (0, 0, .07) - np.append(t, 0) * .03, (.11, .10, .09), "Ink_Black", rot, 0, (.9, 0, 0, 0))


def _masonry(m, r, rng, tall, near, ashlar, ends, trim):
    """Face, corners, free ends, coping and weep holes of a run that is more than a kerb. ends: how each end is joined, see joined()."""
    joints = tuple(zip((0.0, r.len), ends))
    batter = .05 if tall > 1.5 else .03
    detail = near < 8 and tall < 6
    style, stone = ("ashlar", "Stone_Ashlar") if ashlar else ("rubble", "Stone_Rubble")
    face(m, r, lambda u: r.foot(u) - .35, lambda u: r.top(u) - .13, rng, style, 0, batter, size=None if ashlar else (.45 if detail else .78), detail=detail, thick=.36,
         ext=tuple(0 if j is False or j == 1. else .02 if abs(j) > 18 else .12 for j in ends))
    for u, bend in joints:
        if bend is not None and bend is not False and abs(bend) > 18 and near < 25:
            _laced_corner(m, r, u, tall, rng)
    for u, joined in joints:
        if joined is False and near < 25 and float(r.top(u) - r.foot(u)) > .30:  # tapered ends simply run out into the bank
            h0, h1 = float(r.foot(u)) - .35, float(r.top(u)) - .13
            if h1 - h0 > 1.3:                               # a lower end is closed by one dressed stone, in cap_wall
                end_face(m, r, h0, h1, rng, u, .03 + batter * (h1 - h0), -.38, style)
    loose = tuple(j is False and float(r.top(u) - r.foot(u)) < 1.3 for u, j in joints)
    cap_wall(m, r, rng, CAP - .04 if ashlar else CAP, .14, OVER, stone, loose, not ashlar, trim=trim)


def climb_foot(m, r):
    """Close the angle between the end of RW-242 and the ST-38 verge with a small apron of pitched rubble.

    The garden stands 17 cm above the lower bank there and the step runs on past the wall to the kerb. A stone laid along
    it only underlines the notch, so fill the notch: fieldstones pitched from the lip down to the lower ground, widest
    against the wall end and dying out both along the wall and before the kerb. The top row laps over the lip, or its edge
    would still show as a ruled line from the garden side."""
    from tools.shuangjin.survey import ground

    a, tip = r.a[-2:, :2]
    axis = Axis(*tip, *(tip - a))
    along = (tip - a) / np.linalg.norm(tip - a)
    left = np.array([along[1], -along[0]])
    grade = lambda u, out: ground.height(*(tip + np.multiply.outer(u, along) + np.multiply.outer(out, left)).T)  # noqa: E731
    back, tail = -.80, .68
    line = np.linspace(0, tail, 24)
    lip = grade(line, 0 * line - .05)

    def reach(u):
        return np.interp(u, [back, -.45, -.05, .30, tail], [.20, .50, .54, .42, .17])

    def bed(u, out):
        """The pitched surface. It hangs a little between the lip and the lower ground, like settled stone."""
        low = np.array([grade(np.array([i]), np.array([max(o, .06)]))[0] for i, o in zip(u, out)])
        high = np.where(u >= 0, np.interp(u, line, lip) + .012, low + np.minimum(lip[0] + .012 - low, .21) * np.clip(1 - u / back, 0, 1) ** 1.3)
        t = np.clip(out / reach(u), 0, 1)
        lap = np.where(out < 0, grade(line, 0 * line - .12)[np.abs(line[:, None] - u).argmin(0)] + .030, 0)
        return np.maximum(np.maximum(low + .010, high + .018 * (1 - t) + (low + .010 - high) * t ** .82), lap)

    rng = np.random.default_rng(2424)
    stones, beds = [], []
    for q in st.voronoi_cells(tail - back, .80, .150, rng, 1.2, .42, .16):
        q = q + [back, -.20]
        if back < q[:, 0].mean() < tail:
            beds.append(q)
    # The mosaic stops short of the kerb. One small stone, laid across the last of the step, takes its sharp tip.
    beds.append(np.array([[.485, -.045], [.550, -.052], [.587, -.004], [.597, .046], [.550, .068], [.490, .040]]))
    for q in beds:
        u, out = q.mean(0)
        if not (-.13 if u > .07 else -.03 if u > -.15 else .04) < out < reach(u):
            continue
        # Stones of the outer row keep their own shape there. A trimmed edge would draw the same hard line again.
        q = st.resample(st.shrink(q, rng.uniform(.002, .006)), 10)
        near = ground.load().kerb(*(tip + q[:, :1] * along + q[:, 1:2] * left).T)[0]
        if len(q) < 3 or near.min() < .032:
            continue
        # Each lies on its own bed: level it halfway, so the crowns step down and do not make one ramp.
        z = bed(q[:, 0], q[:, 1])
        z = z + (z.mean() - z) * rng.uniform(.05, .30) + rng.uniform(-.007, .007)
        stones.append(axis(q[:, 0], q[:, 1], z))
    st.blocks(m, st.soften(np.array(stones), .22), depth=.27, mat="Stone_Rubble", profile=((0, .022), (.010, .007), (.030, .001)), dome=.007,
              rough=.007, color=(.24, .10, .22, 0), joint_grime=.3, seed=242)


def retaining_chunk(job):
    key, items, joins = job
    c = frame.load_city()
    where, way = district_of(c), nearest_way(c)
    m = Mesh(f"SM_Retaining_{key[0] + 1:02d}_{key[1] + 1:02d}")
    rng = np.random.default_rng((key[0] + 7) * 131 + key[1])
    guards = guard_runs(items)
    for i, ((row, r, mid), (join0, join1, trim, stone)) in enumerate(zip(items, joins)):
        d, near = where(mid), way(mid)
        tall = float((r.a[:, 2] - r.a[:, 3]).max())
        if tall < .35:
            mat = "Stone_Rubble" if d in ("D5", "D6") else "Stone_Ashlar"
            cap_wall(m, r, rng, .30, tall + .3, .06, mat, (join0 is False, join1 is False), False, (.45, 1.0), trim)
            if stone:
                corner_stone(m, *stone, mat, 7000 + i)
            continue
        ashlar = d in ("D3", "D1", "D2") or (d == "D4" and (int(mid[0] // 38) + int(mid[1] // 38)) % 2 == 0)  # one mason per plot, not per run
        steps = _service_steps(row["id"], r)
        first = len(m.v)
        _masonry(m, r, rng, tall, near, ashlar, (join0, join1), trim)
        if stone:
            corner_stone(m, *stone, "Stone_Ashlar" if ashlar else "Stone_Rubble", 7000 + i)
        if steps and not ashlar:
            _dress_back(m, first, steps)
        if tall > 1.0 and r.len > 3 and near < 25:
            _weep_holes(m, r, tall, rng, steps)
        if i in guards:
            guard_rail(m, guards[i], guards[i].top, rng, 0, guards[i].len, "stone" if d in ("D3", "D4") else "timber")
        # collision: one thin hull per five metres
        for a in np.arange(0, r.len, 5.0):
            b = min(a + 5.0, r.len)
            pts = [r.at(u, o, z) for u in (a, b) for o in (.05, -.42) for z in (float(r.foot(u)) - .3, float(r.top(u)))]
            m.hull_points(pts)
    if not m.v:
        return None
    for row, bank, _ in items:
        if row["id"] == "RW-242" and np.linalg.norm(bank.a[-1, :2] - row["line"][-1][:2]) < .01:
            climb_foot(m, bank)
    st.tint(m, 0, weather(True, .35, 17, grime=.25))
    save(m.name, "Walls", m, collision="hulls")
    return m.name


# -- plaster and tile -------------------------------------------------------------------------------------------------
BRICK = (.24, .06, .0095, .96)  # length, height and joint of the bricks drawn on T_Brick_Grey, and the size of its tile


def drawn_brick(along, up, n, size):
    """UV0 in metres that lays one drawn brick, clear of its drawn joints, over modelled brick number n.

    along, up: metres from the middle of the modelled brick, size its full (length, height). The texture is running bond
    with a small drift per course. V grows down the image and the FBX import turns it over about one metre."""
    bw, bh, joint, tile = BRICK
    rows, cols = round(tile / bh), round(tile / bw)
    row = (n * 7) % rows
    col = (n * 5 // rows + n) % cols
    u = (col + .5 - .5 * (row % 2) - .03 * np.sin(row * 2.4)) * bw + along * (bw - 1.6 * joint) / size[0]
    v = 1. - (row + .5) * bh + up * (bh - 1.6 * joint) / size[1]
    return np.stack([u, v], -1)


def broken_coat(f, keep, q):
    """The sound part of a plaster grid, cut along f = 0. f < 0 is sound, keep marks the cells allowed at all.

    Returns grid cells as quads, the cut pieces as point lists of (grid node a, node b, share) and the broken edges in them."""
    full = keep & (f[:-1, :-1] < 0) & (f[1:, :-1] < 0) & (f[:-1, 1:] < 0) & (f[1:, 1:] < 0)
    some = keep & ~full & ((f[:-1, :-1] < 0) | (f[1:, :-1] < 0) | (f[:-1, 1:] < 0) | (f[1:, 1:] < 0))
    n = f.shape[1]
    flat = f.ravel()
    pieces, edges = [], []
    for j, i in zip(*np.nonzero(some)):
        ring = [j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i]
        out = []
        for a, b in zip(ring, ring[1:] + ring[:1]):
            if flat[a] < 0:
                out.append((a, a, 0.))
            if (flat[a] < 0) != (flat[b] < 0):
                a, b = min(a, b), max(a, b)  # both cells beside this edge cut it at the same point
                out.append((a, b, float(np.clip(flat[a] / (flat[a] - flat[b]), .02, .98))))
        pieces.append(out)
        for a, b in zip(out, out[1:] + out[:1]):
            if a[0] != a[1] and b[0] != b[1]:
                edges.append((a, b))
    return full, pieces, edges


def _relaid(U, h, q, seed):
    """Metres inside the stepped joint of the run that the mason relaid behind the gallery seat. Below 0 is old work."""
    # It lies above the stone bed. Its ends are toothed back into the old work.
    start = np.interp(h, (.24, .33, .41, .53), (2.06, 1.80, 1.87, 2.14))
    end = np.interp(h, (.29, .38, .51, .60), (3.54, 3.46, 3.54, 3.41))
    crown = np.interp(U, (2.45, 2.55, 2.82, 2.91), (.52, .68, .67, .72))
    joint = np.minimum(np.minimum(U - start, end - U), crown - h)
    joint += .048 * st.fbm(q, 6., seed + 14, 2) + .035 * st.fbm(q, 14., seed + 15, 2)
    return joint


def _coat_colour(q2, h, T, depth, f, seed, shelter_h, skim=None, scuffs=(), rubs=()):
    """Damp, streaks, moss and wear of a limewashed coat. depth is metres below the wall head, skim the share of new lime."""
    damp = 1 - st.smooth(.1, 1.0, h + .35 * st.fbm(q2, .9, seed + 5))
    streak = st.smooth(.12, .65, st.fbm(q2 * (2.6, .22), 1, seed + 6))
    drip = st.smooth(.55, 1.0, T) * st.smooth(-.1, .5, st.fbm(q2 * (3.5, .5), 1, seed + 7))
    edge = st.smooth(-.16, 0, f)
    c = np.stack([.12 + .50 * damp + .30 * streak + .30 * drip + .25 * edge, .06 + .22 * edge, .55 * damp * st.smooth(-.1, .5, st.fbm(q2, 1.7, seed + 8)) + .2 * drip,
                  st.smooth(shelter_h, shelter_h * .4, depth)], -1)
    if skim is not None:
        # A dry, rubbed edge of new lime overlaps the older base coat.
        c[..., 0] *= 1 - .70 * skim
        c[..., 1] += .32 * skim
        c[..., 2] *= 1 - skim
    for (cu, cz, r0, a0, a1, w) in scuffs:  # arcs worn by staff tips
        du, dz = q2[..., 0] - cu, q2[..., 1] - cz
        rr, aa = np.hypot(du, dz), np.degrees(np.arctan2(dz, du))
        k = np.exp(-((rr - r0) / w) ** 2) * st.smooth(a0 - 6, a0 + 6, aa) * (1 - st.smooth(a1 - 6, a1 + 6, aa))
        c[..., 0] += .62 * k
        c[..., 1] += .12 * k
    for u0, u1, zc, half, strength in rubs:  # long level grazes, heaviest where a load swings widest
        along = st.smooth(u0, u0 + 1.4, q2[..., 0]) * (1 - st.smooth(u1 - 1.4, u1, q2[..., 0]))
        k = strength * along * np.exp(-((q2[..., 1] - zc) / half) ** 2) * st.smooth(-.45, .35, st.fbm(q2 * (.55, 6.5), 1, seed + 9, 2))
        c[..., 0] += .30 * k
        c[..., 1] += .55 * k
        c[..., 2] *= 1 - .8 * k
    return c


def _flake_lime(skin, rings, cuts):
    """Nibble the cut sides of the skim behind the gallery seat. Retain every shared grid vertex.

    The new points lie between the cut and the centre of its own piece. Subdivide only where
    a fan has room and a clean winding. Each entry in profiles also controls the exposed lip.
    """
    samples, faces, profiles = list(skin), [], {}
    for ring in rings:
        pairs = list(zip(ring, ring[1:] + ring[:1]))
        exposed = [pair for pair in pairs if pair in cuts]
        centre = skin[ring].mean(axis=0)
        u, v = (skin[ring, :2] - centre[:2]).T
        twice = u * np.roll(v, -1) - v * np.roll(u, -1)
        if len(exposed) != 1 or twice.min() < 2.e-5:
            faces.append(ring)
            continue
        a, b = exposed[0]
        span = np.linalg.norm(skin[b, :2] - skin[a, :2])
        if span < .040:
            faces.append(ring)
            continue
        hub = len(samples)
        samples.append(centre)
        profile = [(0., a)]
        for t in np.linspace(0, 1, int(span / .017) + 1)[1:-1]:
            point = skin[a] + t * (skin[b] - skin[a])
            grit = .5 + .5 * math.sin(point[:2] @ [387., 239.])
            point += (.03 + .39 * grit ** 2) * (centre - point)
            profile.append((t, len(samples)))
            samples.append(point)
        profile.append((1., b))
        profiles[a, b] = profile
        faces.extend([[hub, i, j] for i, j in pairs if (i, j) != (a, b)])
        faces.extend([[hub, i, j] for (_, i), (_, j) in zip(profile, profile[1:])])
    # Two faces must agree on the back of a break, including its depth. Use
    # the outside bisector and stop short of a quarter of the shorter side.
    outward = np.zeros_like(skin[:, :2])
    limit = np.full(len(skin), .008)
    for a, b in cuts:
        du, dv = skin[b, :2] - skin[a, :2]
        length = max(1.e-9, math.hypot(du, dv))
        outward[[a, b]] += np.array([dv, -du]) / length
        limit[[a, b]] = np.minimum(limit[[a, b]], .22 * length)
    back = skin[:, :2] + outward * (limit / np.maximum(np.linalg.norm(outward, axis=1), 1.))[:, None]
    return np.array(samples), faces, profiles, back


def _bedded_edge(profile, quad, skin, forward, shelter):
    """A pale cut edge, then the damper bedding coat. Split both exactly at the chipped outline."""
    lip, tint = [], []
    for (s, i), (t, j) in zip(profile, profile[1:]):
        base = [quad[3] + k * (quad[2] - quad[3]) for k in (s, t)]
        band = [skin[i, 2:5], skin[j, 2:5], base[1], base[0]]
        lip += band if forward else band[::-1]
        shade = [(.10, .63, .01, shelter)] * 2 + [(.40, .16, .10, shelter)] * 2
        tint += shade if forward else shade[::-1]
    return lip, tint


def _broken_edge(m, pt, ln, z0, top, mat, pieces, edges, grid, want, chips, joint, shelter):
    """The cut pieces along the outline of a fallen patch, and the thickness of the coat there.

    grid: uv, positions and colours of the plaster grid. joint: see _relaid(), None where nothing was relaid."""
    uv, pos, col = grid
    mix = lambda k, a: a[k[0]] + (a[k[1]] - a[k[0]]) * k[2]  # noqa: E731
    points = sorted({k for ring in pieces for k in ring})
    number = {k: i for i, k in enumerate(points)}
    rings = [[number[k] for k in ring] for ring in pieces]
    skin = np.column_stack([[mix(k, a) for k in points] for a in (uv, pos, col)])
    profiles = {}
    if joint is not None:
        skin, rings, profiles, bed = _flake_lime(skin, rings, {(number[a], number[b]) for a, b in edges})
    if not want:
        rings = [ring[::-1] for ring in rings]
    m.add(skin[:, 2:5], rings, mat, color=skin[:, 5:], uvs=[skin[k, :2] for k in rings])
    # The coat is two layers thick and breaks at a slope, so the edge catches light and hides the bricks' ends.
    lip, tint = [], []
    for a, b in edges:
        p, d = mix(a, uv), mix(b, uv)
        into = np.array([-(d - p)[1], (d - p)[0]])
        node = np.array([k[0] if chips.ravel()[k[0]] >= 0 else k[1] for k in (a, b)])
        into *= np.sign(into @ (uv[node].mean(0) - (p + d) / 2)) / max(np.linalg.norm(into), 1e-9)
        # Carry the feathered edge back to the mortar bed between the new courses.
        if joint is not None:
            back = np.clip(bed[[number[b], number[a]]], (0, z0), (ln, top))
            depth = -.035
        else:
            back = [np.clip(k + into * w, (0, z0), (ln, top)) for k, w in ((d, .009 + .006 * math.sin(d @ [91., 47.])), (p, .009 + .006 * math.sin(p @ [91., 47.])))]
            depth = -.027
        quad = [mix(a, pos), mix(b, pos), *(pt(np.array(k[0]), np.array(depth), np.array(k[1])) for k in back)]
        inner = pt(np.array((p + d)[0] / 2 + into[0]), np.array(.4), np.array((p + d)[1] / 2 + into[1])) - (quad[0] + quad[1]) / 2
        forward = np.cross(quad[1] - quad[0], quad[2] - quad[0]) @ inner > 0
        profile = profiles.get((number[a], number[b]))
        if not profile:
            lip += quad if forward else quad[::-1]
            tint.extend([(.22, .55, .04, shelter)] * 4)
            continue
        band, shade = _bedded_edge(profile, quad, skin, forward, shelter)
        lip += band
        tint += shade
    if lip:
        m.add(np.array(lip), np.arange(len(lip)).reshape(-1, 4), "Plaster_Damp", color=np.array(tint))


def _bricks_showing(pt, ln, z0, z1, hmax, bad, joint, rng, seed, sound, size):
    """Modelled bricks behind the holes: ((quads, sizes) of the old work, (quads, sizes) of the relaid run). size: one brick with its joint."""
    bl, bh = size
    nz, nu = bad.shape[0] + 1, bad.shape[1] + 1
    quads, sizes, infill, cuts = [], [], [], []
    if joint is not None:
        # The replacement bricks get their own stream. Leave the old chips and the next span alone.
        fresh = np.random.default_rng(seed + 16)
        bare = (joint[:-1, :-1] >= 0) | (joint[1:, :-1] >= 0) | (joint[:-1, 1:] >= 0) | (joint[1:, 1:] >= 0)
    for r in range(int(hmax / bh) + 1):
        for b in range(int(ln / bl) + 2):
            u0 = b * bl - (r % 2) * bl / 2
            a, d = max(0, u0 + .006), min(ln, u0 + bl - .006)
            if d - a < .04:
                continue
            za, zb = z0 + r * bh + .005, z0 + (r + 1) * bh - .005
            i0, i1 = np.clip([int(a / ln * (nu - 1)), int(d / ln * (nu - 1)) + 1], 0, nu - 2)
            j0, j1 = np.clip([int((za - z0) / hmax * (nz - 1)), int((zb - z0) / hmax * (nz - 1)) + 1], 0, nz - 2)
            old = bad[j0:j1 + 1, i0:i1 + 1].any()
            if not (old or (joint is not None and bare[j0:j1, i0:i1].any())) or zb > min(z1(a), z1(d)):
                continue
            o = -.024 + rng.uniform(-.004, .005) if old else fresh.uniform(-.020, -.014)
            if sound:
                continue
            faces, data = (quads, sizes) if old else (infill, cuts)
            faces.append([pt(np.array(x), np.array(o), np.array(z)) for x, z in ((a, za), (d, za), (d, zb), (a, zb))])
            data.append((a + d, za + zb, d - a, len(faces) + r * 31 + b * 17 + seed))
    return (quads, sizes), (infill, cuts)


def _lay_bricks(m, quads, sizes, tint, grid, moss, want, seed, brick):
    """Lay the brick faces as slabs. brick: visible length and height of one."""
    qd = np.array(quads)
    qd = qd if want else qd[:, ::-1]
    st.slabs(m, qd, .04, "Brick_Grey", grid, arris=(.006,), drop=(.005, 0), chip=(.002, .010), wobble=.003,
             color=tint, vary=.12, seed=seed, rough=.002, joint_moss=moss)
    # one drawn brick to each modelled one, instead of the texture's own joints running across its face
    each = len(m.v[-1]) // len(qd)
    along = qd[:, 1] - qd[:, 0] if want else qd[:, 2] - qd[:, 3]
    along /= np.linalg.norm(along, axis=1)[:, None]
    rel = m.v[-1].reshape(len(qd), each, 3) - qd.mean(1)[:, None]
    size = np.array(sizes)
    cut = np.stack([np.einsum("kvi,ki->kv", rel, along), rel[..., 2]], -1)
    uvs = np.stack([drawn_brick(cut[k, :, 0], cut[k, :, 1], int(size[k, 3]), brick) for k in range(len(qd))]).reshape(-1, 2)
    first = m.count - len(m.v[-1])
    for k in range(len(m.faces) - 1, -1, -1):
        if m.faces[k][0] < first:
            break
        m.fuv[k] = uvs[np.array(m.faces[k]) - first]


def _fallen(q, h, t, seed, decay):
    """Where limewash falls: above 0 it is gone. h metres over the bed, t the share of the full height."""
    return st.fbm(q, .55, seed, 2) + .16 * st.fbm(q, 2.4, seed + 1) + .34 * np.exp(-h / .7) - .10 * t - (.93 - decay)


def plaster(m, pt, ln, z0, z1, rng, seed, decay=.35, shelter_h=.35, scuffs=(), mat="Plaster_Lime", cell=.075, hole=None, sound=False, rubs=(), mend=False,
            crumble=None):
    """Limewash over brick. pt(u, out, z) -> points. Fallen patches are real holes that show modelled brick.

    sound keeps the coat whole. The bricks behind it still draw their random numbers, so the rest of the wall is
    cut exactly as before. rubs are bands (u0, u1, z, half height, strength) grazed by passing loads.
    crumble lays the edge and the brickwork of every fallen patch itself, on a level head: see practice.Crumble.
    Returns the face indices of complete cells on the coat, excluding the chipped boundary."""
    nu = max(2, int(ln / cell) + 1)
    us = np.linspace(0, ln, nu)
    hmax = max(z1(u) for u in (0, ln * .5, ln)) - z0
    nz = max(2, int(hmax / cell) + 1)
    U, T = np.meshgrid(us, np.linspace(0, 1, nz))
    tops = np.interp(us, np.linspace(0, ln, 9), [z1(u) for u in np.linspace(0, ln, 9)])
    Z = z0 + T * (tops[None, :] - z0)
    q = np.stack([U, Z], -1)
    h = Z - z0
    f = _fallen(q, h, T, seed, decay)
    if hole:  # sound plaster round an opening
        f = f - 1.5 * (1 - st.smooth(hole[2] + .3, hole[2] + .9, np.hypot(U - hole[0], Z - hole[1])))
    # snap vertices near the edge of a fallen patch onto its outline
    gu, gz = np.gradient(f, axis=1) / cell, np.gradient(f, axis=0) / cell
    g2 = gu ** 2 + gz ** 2 + 1e-6
    step = np.clip(-f / g2, -.2, .2)
    move = (np.abs(f) / np.sqrt(g2) < cell * .55)[..., None] * np.stack([gu * step, gz * step], -1)
    move[:, 0], move[:, -1], move[0], move[-1] = 0, 0, 0, 0
    q2 = q + np.clip(move, -cell * .6, cell * .6)
    f2 = np.where(np.abs(move).sum(-1) > 0, -1e-3, f)
    q2 = q  # the coat itself is cut along the outline below. The bricks still use the snapped grid to find the patch.
    out = .006 * st.fbm(q2, 1.3, seed + 3) + .0025 * st.fbm(q2, 9, seed + 4)
    P_ = pt(q2[..., 0], out, q2[..., 1])
    ok = (f2 < 0)
    ok = ok[:-1, :-1] & ok[1:, :-1] & ok[:-1, 1:] & ok[1:, 1:]
    bad = ~ok
    keep = np.ones(bad.shape, bool)
    if sound:
        f = np.minimum(f, -1.0)
    if hole:
        away = np.hypot(q2[..., 0] - hole[0], q2[..., 1] - hole[1]) > hole[2] + .10
        keep = away[:-1, :-1] & away[1:, :-1] & away[:-1, 1:] & away[1:, 1:]
    chips = f + .16 * st.fbm(q, 9., seed + 11, 2) * (1 - st.smooth(.0, .35, np.abs(f)))  # lime breaks in small bites
    joint = skim = None
    if mend and not sound:
        joint = _relaid(U, h, q, seed)
        chips = np.maximum(chips, joint)
        skim = st.smooth(-.16, -.02, joint)
        P_ = pt(U, out + .007 * skim, Z)
    ok, pieces, edges = broken_coat(chips, keep, q)
    work = crumble and crumble(us, Z[:, 0], lambda p: _fallen(p, p[..., 1] - z0, (p[..., 1] - z0) / (tops.min() - z0), seed, decay), seed)
    if work:
        work.patch |= ~ok
        ok, pieces = ok & ~work.patch, []
    idx = np.arange(nu * nz).reshape(nz, nu)
    fa = np.stack([idx[:-1, :-1][ok], idx[:-1, 1:][ok], idx[1:, 1:][ok], idx[1:, :-1][ok]], 1)
    c = _coat_colour(q2, h, T, tops[None, :] - Z, f, seed, shelter_h, skim, scuffs, rubs)
    flip = pt(np.array(0.0), np.array(0.1), np.array(z0)) - pt(np.array(0.0), np.array(0.0), np.array(z0))
    e = pt(np.array(1.0), np.array(0.0), np.array(z0)) - pt(np.array(0.0), np.array(0.0), np.array(z0))
    want = np.cross(e, st.UP) @ flip > 0
    fa = fa if want else fa[:, ::-1]
    uv = q2.reshape(-1, 2)
    used, inv = np.unique(fa, return_inverse=True)
    full_cells = range(len(m.faces), len(m.faces) + len(fa))
    laid = m.add(P_.reshape(-1, 3)[used], inv.reshape(-1, 4), mat, color=np.clip(c.reshape(-1, 4)[used], 0, 1), uvs=[uv[k] for k in fa])
    if work:
        node = np.full(nu * nz, -1)
        node[used] = laid
        work.lay(m, pt, want, node.reshape(nz, nu), out, np.clip(c, 0, 1), mat)
    if pieces:
        grid = uv, P_.reshape(-1, 3), np.clip(c.reshape(-1, 4), 0, 1)
        _broken_edge(m, pt, ln, z0, tops.min(), mat, pieces, edges, grid, want, chips, joint, float(np.mean(c[..., 3])))
    # brickwork, only where it shows
    if bad.any() or joint is not None:
        bh, bl = .066, .27
        old, relaid = _bricks_showing(pt, ln, z0, z1, hmax, bad, joint, rng, seed, sound or work, (bl, bh))
        for (quads, sizes), tint, grid, moss in ((old, (.35, .1, .12, 0), (1, 1), .35), (relaid, (.16, .23, .02, .72), (0, 0), .04)):
            if quads:
                _lay_bricks(m, quads, sizes, tint, grid, moss, want, seed, (bl - .012, bh - .010))
    return full_cells


def pierced(m, ax, ln, half, z0, z1, hole=None, mat="Plaster_Damp", color=(.6, 0, .1, 0)):
    """Closed wall core from local x 0 to ln, optionally with a round opening (x, z, radius) right through it."""
    if not hole:
        m.box(ax(ln / 2, 0, (z0 + z1) / 2), (ln, 2 * half, z1 - z0), mat, ax.r, 0, color)
        return
    cx, cz, r = hole
    corner = np.arctan2([z0 - cz, z0 - cz, z1 - cz, z1 - cz], [-cx, ln - cx, ln - cx, -cx]) % (2 * math.pi)
    a = np.unique(np.concatenate([np.linspace(0, 2 * math.pi, 48, endpoint=False), corner]))
    c, s = np.cos(a), np.sin(a)
    with np.errstate(divide="ignore"):
        t = np.minimum(np.where(c > 0, (ln - cx) / c, np.where(c < 0, -cx / c, 1e9)), np.where(s > 0, (z1 - cz) / s, np.where(s < 0, (z0 - cz) / s, 1e9)))
    k = len(a)
    v = np.concatenate([ax(cx + c * q, y, cz + s * q) for y in (half, -half) for q in (r, t)])
    f = []
    for i in range(k):
        j = (i + 1) % k
        f += [(i, j, k + j, k + i), (2 * k + j, 2 * k + i, 3 * k + i, 3 * k + j), (j, i, 2 * k + i, 2 * k + j), (k + i, k + j, 3 * k + j, 3 * k + i)]
    p = v[list(f[0])]
    if np.cross(p[1] - p[0], p[2] - p[0]) @ ax.l < 0:
        f = [q[::-1] for q in f]
    m.add(v, f, mat, color=color)


def moon_ring(m, ax, half, hole, rng, stones=18, wide=.24):
    """Cut stone ring lining a round opening, each block running through the wall, with a small tiled hood on both sides."""
    cx, cz, r = hole
    mid = r + wide / 2
    for i in range(stones):
        th = 2 * math.pi * (i + .5) / stones
        deep = 2 * half + (.13 if i % 2 else .10) + rng.uniform(-.008, .008)
        start = m.count
        m.box((0, 0, 0), (2 * mid * math.tan(math.pi / stones) - .007, deep, wide), "Stone_Ashlar", np.eye(3), .016, (.22 + rng.uniform(-.07, .07), .28, .12, 0), (1, 0, 0))
        v = m.v[-1]
        v[:, 0] *= (mid + v[:, 2]) / mid
        # x is tangential, z radial
        tang, rad = np.array([-math.sin(th), math.cos(th)]), np.array([math.cos(th), math.sin(th)])
        x, z = cx + v[:, 0] * -tang[0] + (mid + v[:, 2]) * rad[0], cz + v[:, 0] * -tang[1] + (mid + v[:, 2]) * rad[1]
        m.v[-1] = ax(x, v[:, 1], z)

        def polish(p, c, th=th):  # hands and elbows rest on the lower half
            c = c.copy()
            c[:, 1] += .35 * max(0.0, -math.sin(th))
            return c
        st.tint(m, start, polish)
    hood = Mesh("moonhood")
    w = r + wide + .28
    roofs.Skirt(-w, w, -half, half, 0, sides="NS", depth=.46, pitch=25, curve=.2, lift=.05, row=.22, course=.24, age=.5, moss=.5, carry=False, ridge_h=.10, seed="moon").build(hood, hulls=False)
    zt = cz + r + wide + .34
    m.merge(hood, ax(cx, 0, zt), ax.r)
    for x in (-w + .16, w - .16):
        for y in (-1, 1):  # corbels carry the hood
            m.beam(ax(cx + x, y * (half - .02), zt - .42), ax(cx + x, y * (half + .30), zt - .22), .09, .12, "Timber_Dark", .012, (.2, .08, .03, .8))


def tile_cap(m, a, b, z, thick, seed, *, abut=False):
    """Tiled coping along a straight wall. a, b plan points; z the wall head."""
    a, b = np.array(a, float), np.array(b, float)
    ln = float(np.linalg.norm(b - a))
    r = Mesh(f"cap{seed}")
    # Recess a joined end to seat the ridge tile against the next verge board.
    over = {"N": .26, "S": .26, "E": -.022 if abut else .05, "W": .05}
    roof = roofs.Roof(-ln / 2, ln / 2, -thick / 2, thick / 2, 0, form="gable", axis="x", over=over, pitch=26,
                      curve=.20, lift=.075, sag=.03, ridge_h=.18, row=.24, course=.26, age=.7, moss=.6, exposed=False, seed=seed)
    roof.build(r, hulls=False)
    mid = (a + b) / 2
    ang = math.degrees(math.atan2(-(b[1] - a[1]), b[0] - a[0]))
    m.merge(r, P(mid[0], mid[1], z), ang)
    return roof.ridge_z


def water_window(m, ax, ln, lo, bed, head, top, thick, window, rng, seed, decay, rubs=((), ()), end_rebate=0., bench=False):
    """A through opening lined on all four sides. Neither the brick core nor collision spans the view."""
    x0, x1, sill, lintel = window
    frame_w = .14
    if not (.32 < x0 < x1 < ln - .32 and bed < sill < lintel < head - frame_w):
        raise ValueError(f"Window crosses a pier or coping at {ax.o}: {window}")
    # The sill overlaps the stone base. Step the plaster and backing round the other three sides.
    spans = ((0, x0, bed - .08, head), (x1, ln, bed - .08, head), (x0, x1, lintel, head))
    for k, (a, b, z0, z1) in enumerate(spans):
        back = b - end_rebate if b == ln else b
        m.box(ax((a + back) / 2, 0, (z0 + z1) / 2), (back - a, thick - .064, z1 - z0),
              "Plaster_Damp", ax.r, color=(.5, .05, .1, 0))
        for side in (-1, 1):
            def pt(u, out, z, a=a, side=side):
                return ax(a + u, side * (thick / 2 + out), z)
            plaster(m, pt, b - a, max(z0, bed), lambda _: head, rng, seed * 10 + 2 * k + side, decay,
                    rubs=[(p - a, q - a, *rest) for p, q, *rest in rubs[side < 0]], mend=bench and k == 1 and side < 0)
    for a, b, z0, z1 in ((x0 - frame_w, x1 + frame_w, bed - .04, sill),
                         (x0 - frame_w, x1 + frame_w, lintel, lintel + .16),
                         (x0 - frame_w, x0, sill, lintel), (x1, x1 + frame_w, sill, lintel)):
        m.box(ax((a + b) / 2, 0, (z0 + z1) / 2), (b - a, thick + .06, z1 - z0), "Stone_Ashlar",
              ax.r, .009, (.20, .38 if z1 == sill else .14, .12, 0))
    for a, b, z0, z1 in ((0, x0, lo - .3, top), (x1, ln, lo - .3, top),
                         (x0, x1, lo - .3, sill), (x0, x1, lintel, top)):
        m.hull_box(ax((a + b) / 2, 0, (z0 + z1) / 2), (b - a, thick + .1, z1 - z0), ax.r)


def reveal(m, wall):
    """Narrow plastered return on stone, capped in fired clay. Stay inside the survey thickness at both ends."""
    a, b = np.array(wall["line"], float)[[0, -1]]
    ln, thick = np.linalg.norm(b[:2] - a[:2]), wall["thickness"]
    ax = Axis(*a[:2], *(b - a)[:2])
    lo, top = min(a[3], b[3]) - .30, wall["top"]
    bed = max(a[3], b[3]) + .26
    m.box(ax(ln / 2, 0, (bed + lo) / 2), (ln, thick, bed - lo), "Stone_Ashlar", ax.r, .009, (.4, .1, .3, 0))
    m.box(ax(ln / 2, 0, (top - .08 + bed) / 2), (ln, thick - .018, top - .08 - bed),
          "Plaster_Lime", ax.r, .006, (.24, .06, .08, 0))
    n = math.ceil(ln / .33)
    for i in range(n):
        m.box(ax((i + .5) * ln / n, 0, top - .043), (ln / n - .004, thick, .086),
              "Brick_Grey", ax.r, .009, (.28, .14, .21, 0))
    m.hull_box(ax(ln / 2, 0, (lo + top) / 2), (ln, thick, top - lo), ax.r)


def _screen_ends(m, ax, ln, thick, lo, bed, head, gate_end):
    """Close both ends of a screen in lime over a stone shoe."""
    # Wrap the lime 8 mm proud of the core's end plane. Let it into the shoe below and the bedding above.
    # The paired bevels form a small joint between lengths, even at a change in wall height.
    for x, s in ((0, -1), (ln, 1)):
        # At the gate the sightline runs along the end. Return flush over a recessed core
        # and keep the full 40 mm toe of the stone shoe under the jamb.
        jamb = gate_end and s > 0
        m.box(ax(x - s * (.060 if jamb else .052), 0, (bed + head) / 2 + .006), (.12, thick + .014, head - bed + .032),
              "Plaster_Lime", ax.r, .012, (.35, .15, .1, 0), (0, 0, 1))
        m.box(ax(x - s * (.040 if jamb else .068), 0, (lo + bed) / 2 - .142), (.16, thick + .10, bed - lo + .316),
              "Stone_Ashlar", ax.r, .02, (.35, .15, .2, 0), (0, 0, 1))


def _screen_hulls(m, ax, ln, thick, lo, top, hole):
    """Collision of a screen. A round opening stays walkable."""
    if hole:
        x, z, r = hole
        for x0, x1, h0, h1 in ((0, x - r * .8, lo - .3, top), (x + r * .8, ln, lo - .3, top), (x - r * .8, x + r * .8, lo - .3, z - r * .86), (x - r * .8, x + r * .8, z + r * .86, top)):
            m.hull_box(ax((x0 + x1) / 2, 0, (h0 + h1) / 2), (x1 - x0, thick + .1, h1 - h0), ax.r)
        return
    m.hull_box(ax(ln / 2, 0, (lo - .3 + top) / 2), (ln, thick + .1, top - lo + .3), ax.r)


def screen(m, a, b, foot, top, rng, thick=.34, base=.65, decay=.3, seed=1, scuffs=((), ()), cap=tile_cap, faces=(1, -1), base_style="ashlar",
           ends=True, hole=None, window=None, sound=(), rubs=((), ()), limit=15., parapet=False, inset=0., gate_end=False, crumble=None):
    """Free-standing plastered wall on a stone base with a tiled coping. Return the full cells of each coat by side.

    foot is a callable or number. top sets one level per call.
    """
    a, b = np.array(a, float), np.array(b, float)
    ln = float(np.linalg.norm(b - a))
    fz = foot if callable(foot) else (lambda u: foot)
    lo = min(fz(u) for u in np.linspace(0, ln, 6))
    bed = max(fz(u) for u in np.linspace(0, ln, 6)) + base
    if window:
        bed = window[2] - .12
    # The survey height includes the curled ridge ends. A fitted stone coping sits lower on the solid parapet.
    head = top - .105 if parapet else min(top - .34, limit - .62) if cap else top
    coats = {}
    for i, f in enumerate(faces):
        p, q = (a, b) if f > 0 else (b, a)
        r = Run([[*p, bed, lo], [*q, bed, lo]])
        g = (lambda u: fz(u)) if f > 0 else (lambda u: fz(ln - u))
        face(m, r, lambda u: g(u) - .3, lambda u: bed - .10, rng, base_style, thick / 2 + .05 - inset, .02, size=(.24, .34) if base_style == "ashlar" else .34)
        coping(m, r, lambda u: bed + .012, rng, .18, .12, thick / 2 + .06 - inset, "Stone_Ashlar", lens=(.7, 1.3), fitted=True)
        if window:
            continue
        coats[f] = plaster(m, lambda u, o, z, r=r: r.at(u, thick / 2 + o, z), ln, bed, lambda u: head, rng, seed * 10 + i,
                            decay, scuffs=scuffs[i] if len(scuffs) > i else (),
                            hole=hole and ((hole[0] if f > 0 else ln - hole[0]), *hole[1:]), sound=f in sound, rubs=rubs[f < 0], crumble=crumble if f < 0 else None)
    ax = Axis(*a, *(b - a))
    if window:
        water_window(m, ax, ln, lo, bed, head, top, thick, window, rng, seed, decay, rubs, end_rebate=.012 if gate_end else 0., bench=gate_end)
    else:
        pierced(m, ax, ln, thick / 2 - .032, bed - .12, head + .02, hole and (hole[0], hole[1], hole[2] + .10))
    if hole:
        moon_ring(m, ax, thick / 2, hole, rng)
    if ends:
        _screen_ends(m, ax, ln, thick, lo, bed, head, gate_end)
    if parapet:
        # Keep a continuous bed behind the joints. The highest ray from the bridge just grazes these stones.
        m.box(ax(ln / 2, 0, top - .075), (ln, thick, .11), "Stone_Ashlar", ax.r, color=(.37, .13, .14, .2))
        coping(m, Run([[*a, 0, 0], [*b, 0, 0]]), lambda _: top, rng, .40, .135, .19, fitted=True, lens=(.85, 1.3),
               color=(.19, .54, .13, 0))
    elif cap:
        cap(m, a, b, head, thick, seed)
    if not window:  # water_window() brings its own
        _screen_hulls(m, ax, ln, thick, lo, top, hole)
    return coats


def stepped_screen(m, line, rng, tops, thick, seed, ground_, piece=6.5, holes=None, window=None, special=None, **kw):
    """A long wall broken into short levels so its skyline steps. holes: {piece number: (x, z, radius)}.
    special: {piece number: extra arguments for that length}."""
    k = 0
    for joint, (p, q) in enumerate(zip(line, line[1:]), 1):
        p, q = np.array(p[:2], float), np.array(q[:2], float)
        ln = float(np.linalg.norm(q - p))
        n = max(1, round(ln / piece))
        for i in range(n):
            a, b = p + (q - p) * i / n, p + (q - p) * (i + 1) / n
            f = lambda u, a=a, b=b, L=ln / n: ground_(a + (b - a) * np.clip(u / L, .02, .98))  # noqa: E731
            slot = None
            if window:
                ax = Axis(*a, *(b - a))
                ends = [ax.local(P(*window.get("mesh_" + key, window[key]))) for key in ("from", "to")]
                x0, x1 = sorted(p[0] for p in ends)
                if max(abs(p[1]) for p in ends) < .001 and 0 < x0 < x1 < ln / n:
                    slot = x0, x1, window["sill"], window["head"]
                    window = None
            screen(m, a, b, f, tops[k % len(tops)], rng, thick, seed=seed + k, ends=True, hole=(holes or {}).get(k), window=slot, **{**kw, **(special or {}).get(k, {})})
            k += 1
        # Only an actual bend needs a pier. On a straight joint its broad shoe would intrude on the walk.
        if joint + 1 < len(line) and abs((np.array(line[joint + 1][:2]) - q) @ [p[1] - q[1], q[0] - p[0]]) > 1e-5:
            g0 = ground_(q)
            bed, head = g0 + kw.get("base", .65), min(tops[(k - 1) % len(tops)], tops[k % len(tops)]) - .36
            m.cylinder(P(*q, bed - .1), P(*q, head), thick / 2 - .002, thick / 2 - .002, 12, "Plaster_Lime", color=(.35, .15, .1, 0))
            # Carry the cut-back plinth through a bend. A projecting shoe clips the inside of the four-metre turn.
            inset = max((special or {}).get(j, {}).get("inset", 0.) for j in (k - 1, k))
            shoe = thick / 2 + .062 - min(inset, .015)
            m.cylinder(P(*q, g0 - .3), P(*q, bed + .01), shoe, shoe - .006, 12, "Stone_Ashlar", color=(.35, .15, .2, 0))
    if window:
        raise ValueError(f"No complete wall panel encloses {window['id']}")


def buttress(m, main, d, out, u0, w, t1, lane, rng):
    """Three-stage buttress at a bay line, projecting 0.6 m at the foot."""
    rot = np.stack([np.append(d * (1, -1), 0), np.append(out * (1, -1), 0), st.UP], 1)
    rot[:, 0] *= np.sign(np.linalg.det(rot))
    base = lane(u0) - .35
    tb = max(t1, lane(u0) + 2.6) - .3
    for lo, hi, wd, pr in ((0, .46, 1.05, .42), (.46, .78, .92, .28), (.78, 1.0, .80, .15)):
        za, zb = base + (tb - base) * lo, base + (tb - base) * hi
        q = Run([[*(main[0, :2] + d * (u0 - wd / 2)), 0, 0], [*(main[0, :2] + d * (u0 + wd / 2)), 0, 0]])
        off = .045 * 3.2
        face(m, q, lambda u: za, lambda u: zb - .10, rng, "ashlar", pr + off, .03, size=(.28, .38), ext=(-.07, -.07))
        for s in (-1, 1):
            c0 = main[0, :2] + d * (u0 + s * wd / 2)
            line2 = [[*(c0 + out * (pr + off)), 0, 0], [*(c0 - out * .1), 0, 0]] if s > 0 else [[*(c0 - out * .1), 0, 0], [*(c0 + out * (pr + off)), 0, 0]]
            face(m, Run(line2), lambda u: za, lambda u: zb - .10, rng, "ashlar", 0, .0, size=(.28, .38))
        m.box(q.at(wd / 2, pr / 2 + off * .5, zb - .05), (wd + .10, pr + off + .12, .13), "Stone_Ashlar", rot, .03, (.35, .2, .35, 0))
    m.hull_box(q.at(.4, .2, (base + tb) / 2), (1.05, .8, tb - base), rot)


def rain_hood(m, ax, half, depth, z, seed, *, rear=.12, lift=.14):
    """Tiled pent over a working bay. Local -Y faces the lane. Carry the verges back into the masonry."""
    r = Mesh("pent")
    roof = roofs.Skirt(-half, half, -rear, rear, z, sides="S", depth=depth, pitch=19, curve=.28, lift=lift,
                       row=.24, course=.31, age=.64, moss=.45, carry=False, ridge_h=.12, seed=seed).build(r)
    slope = roof.faces[0]
    for u in (slope.u0 + .05, slope.u1 - .05):
        roof._ridge(r, slope.p(np.full(9, u), np.linspace(-.015, depth - .025, 9), .045), .105, .17)
    m.merge(r, ax.o, ax.r)

    # Seat the ledger and eave purlin against the curve, including the lift at the ends.
    front = rear + depth * .68
    for d in (rear + .05, front):
        x = np.linspace(-half + .09, half - .09, 13)
        path = [ax(u, -d, roof.under(u, -d) - .06) for u in x]
        m.sweep([(-.065, -.07), (.065, -.07), (.065, .07), (-.065, .07)], path, "Timber_Dark", color=(.18, .1, .015, .90))
    return front, roof


def porter_rest(m, corner, end, gr):
    """A ledge built into the inlet return, outside ST-26. Two poles hang at the bench, one cradle is empty."""
    along = (end - corner) / np.linalg.norm(end - corner)
    centre = corner + 2.19 * along
    ax = Axis(*centre, *along)
    front, roof = rain_hood(m, ax, 1.68, 1.10, 13.16, "carriers", lift=.175)
    dark, worn = (.22, .12, .02, .91), (.10, .72, 0, .93)
    for x in (-1.38, 1.38):
        z = roof.under(x, -front) - .125
        floor = gr(corner + (2.19 + x) * along + front * np.array([-along[1], along[0]]))
        m.box(ax(x, -front, floor + .10), (.26, .26, .26), "Stone_Ashlar", ax.r, .02, (.3, .15, .12, .8))
        m.box(ax(x, -front, (floor + .22 + z) / 2), (.17, .17, z - floor - .22), "Timber_Dark", ax.r, .012, dark)
        m.hull_box(ax(x, -front, (floor + z) / 2), (.19, .19, z - floor), ax.r)
        m.beam(ax(x, -.10, z - .05), ax(x, -front - .19, z - .05), .14, .14, "Timber_Dark", .012, dark)
        m.beam(ax(x, -front, z - .66), ax(x - np.sign(x) * .54, -front, z + .01), .09, .13, "Timber_Dark", .012, dark)
        m.beam(ax(x, -front, z - .56), ax(x, -.22, z - .08), .09, .11, "Timber_Dark", .012, dark)
        m.box(ax(x, -front, z - .17), (.32, .24, .12), "Timber_Dark", ax.r, .012, dark)
        m.box(ax(x, -.425, 10.21), (.24, .54, .48), "Stone_Ashlar", ax.r, .025, (.32, .09, .12, .82))
    for d in (.32, .56):
        m.beam(ax(-1.54, -d, 10.49), ax(1.54, -d, 10.49), .232, .09, "Timber_Dark", .012, worn)
    m.hull_box(ax(0, -.44, 10.265), (3.08, .48, .54), ax.r)

    for x in (-.79, .72):
        m.box(ax(x, -.189, 11.55), (.11, .11, 1.04), "Timber_Dark", ax.r, .009, dark)
        for z in (11.23, 11.48, 11.74):
            m.beam(ax(x, -.21, z), ax(x, -.49, z), .053, .052, "Timber_Dark", .007, worn)
            m.box(ax(x, -.46, z + .053), (.048, .047, .126), "Timber_Dark", ax.r, .006, worn)
    for bed, r, a, b in ((11.23, .043, -1.26, 1.08), (11.74, .036, -1.02, 1.21)):
        z = bed + .026 + r
        m.cylinder(ax(a, -.36, z), ax(b, -.36, z), r, r, 12, "Timber_Dark", color=worn)
        # Raised ferrules where the slings have polished the ends.
        for x in (a + .06, a + .10, b - .06, b - .10):
            m.cylinder(ax(x, -.36, z), ax(x + .024, -.36, z), r + .007, r + .007, 12, "Timber_Dark", color=dark)


def bench_hood(m, run, span, top, depth, seed):
    """Shelter over a recess. Corbels carried in the jambs leave the bank walk free of posts."""
    a, b = run.a[:, :2]
    ax = Axis(*((a + b) / 2), *(a - b))
    front, roof = rain_hood(m, ax, span / 2 + .52, depth, top + .13, seed, rear=.22)
    tone = (.20, .12, .04, .82)
    for x in (-span / 2, span / 2):
        z = roof.under(x, -front) - .14
        m.box(ax(x, -.32, z - .43), (.32, .28, .28), "Stone_Ashlar", ax.r, .023, (.31, .2, .18, .58))
        m.beam(ax(x, -.18, z - .065), ax(x, -front - .23, z - .065), .16, .16, "Timber_Dark", .012, tone)
        m.beam(ax(x, -.35, z - .39), ax(x, -.80 * front, z - .065), .12, .14, "Timber_Dark", .012, tone)
        m.box(ax(x, -front, z - .16), (.22, .25, .08), "Timber_Dark", ax.r, .01, tone)


def bank_line(m, run, bed):
    """A hauling line dries over two polished horns, entirely behind the dressed jambs."""
    a, b = run.a[:, :2]
    ax = Axis(*((a + b) * .5), *(a - b), bed + 1.67)
    # The through-pegs tie the backplate into the rubble. End buttons retain the outermost turn.
    worn, dark = (.26, .56, .04, .43), (.31, .15, .07, .34)
    m.beam(ax(-1.33, -.02, 0.), ax(1.22, -.02, 0.), .14, .23, "Timber_Dark", .014, dark)
    for x in (-.72, .72):
        m.cylinder(ax(x, .09, 0), ax(x, -.334, 0), .066, .066, 16, color=worn)
        m.cylinder(ax(x, -.308, 0), ax(x, -.337, 0), .098, .090, 16, color=dark)
        m.cylinder(ax(x, -.337, 0), ax(x, -.348, 0), .079, .062, 16, color=worn)
    for x in (-1.16, 1.07):
        m.cylinder(ax(x, -.079, 0), ax(x, -.106, 0), .029, .024, 10, color=worn)
    # Build in the wall plane to keep the lay continuous around the pegs. Four passes along
    # the top, three successively slacker bights below, two free ends. Keep the turns separate in depth.
    path = [(-.808, -.87, .126)]
    def arc(x, out, start, stop):
        for t in np.linspace(start, stop, 13):
            path.append((x + .088 * math.cos(t), .088 * math.sin(t), out))
    def span(x, h, depth, drop):
        for u in np.linspace(0., 1., 24)[1:-1]:
            path.append((x * (2*u - 1), h - 4*drop*u*(1-u), depth + (u*.048 if x < 0 else 0.)))
    tilt = .33
    bottom = 0.
    for turn in range(4):
        depth = .126 + .048*turn
        arc(-.72, depth, math.pi + bottom, math.pi / 2 - tilt)
        span(.72 - .088*math.sin(tilt), .088*math.cos(tilt), depth, .114)
        bottom = (.62, .54, .46, 0.)[turn]
        arc(.72, depth, math.pi / 2 + tilt, -bottom)
        if bottom:
            x = .72 + .088*math.cos(bottom)
            span(-x, -.088*math.sin(bottom), depth, .5*x/math.tan(bottom))
    path.append((.808, -.59, .270))
    fall = Mesh("Line")
    rope(fall, path, .022, strands=3, lay=.166, color=(.22, .23, 0., .1))
    m.merge(fall, ax.o, ax.r[:, (0, 2, 1)] * (1, 1, -1))
    # Bound ends, with a little unbound hemp visible beyond the seizings.
    for x, depth, end in ((-.808, .126, -.87), (.808, .270, -.59)):
        coil(m, ax(x, -depth, end + .036), .021, 4, .004)


def bank_raingear(m, run, bed):
    """A porter's rain cape and one hat dry at the downhill end of the last covered bench."""
    from tools.shuangjin.dressing.props.street import hat

    a, b = run.a[:, :2]
    ax = Axis(*((a + b) * .5), *(a - b), bed)
    q = Mesh("BankRaingear")
    dark, worn = (.23, .16, .02, .91), (.12, .57, 0., .90)
    q.beam((-.08, -.1035, 1.805), (1.75, -.1035, 1.805), .063, .130, "Timber_Dark", .009, dark)
    # Unequal shoulders on the through-pegs pick up the two actual stone faces behind the board.
    for x, d in ((.07, .049), (1.60, .002)):
        q.cylinder((x, -d, 1.805), (x, -.145, 1.805), .024, .027, 12, color=worn)
    coat, brim = 1.274, .361
    for x in (coat, brim):
        q.cylinder((x, -.111, 1.78), (x, -.241, 1.822), .022, .019, 12, color=worn)
        q.cylinder((x, -.237, 1.821), (x, -.254, 1.826), .028, .026, 12, color=dark)

    # The same conical hat as the relay houses, tipping forward from the top of its brim.
    q.tone = (.14, .23, 0., .88)
    angle = math.radians(99.)
    cs, sn = math.cos(angle), math.sin(angle)
    tilt = rot_z(4.) @ np.array([[1., 0., 0.], [0., cs, -sn], [0., sn, cs]])
    centre = np.array([brim, -.162, 1.31])
    hat(q, centre, tilt)
    # Bind the split rim and gather the ends of the ribs beneath a small bamboo cap.
    ring = Mesh("Rim")
    ring.lathe([(.297, .000), (.305, -.002), (.309, .004), (.307, .012), (.299, .014), (.296, .010), (.297, .000)],
               (0, 0, 0), "Bamboo", 24, (.52, .18, 0., .9))
    ring.lathe([(.027, .138), (.023, .159), (.016, .163), (.001, .163)], (0, 0, 0), "Bamboo", 24, (.34, .18, 0., .9))
    q.merge(ring, centre, tilt)

    # One closely woven backing below overlapping courses of straw. The shoulder sheds water
    # across the arm, the waist draws in, the longer skirt opens again towards its uneven hem.
    def fold(t, drop, flare=0.):
        width = np.interp(drop, (0., .17, .39, .65, 1.), (.115, .31, .247, .261, .292))
        width += .052 * math.sin(math.pi * min(1., drop / .17))
        wave = math.cos(15. * t + drop) + .45 * math.sin(26. * t - 2. * drop)
        edge = t * t
        x = coat + .034 * drop + (width + .45 * flare) * math.sin(t * 1.42)
        depth = .124 + (1. - .86 * edge) * (.071 + .034 * drop + .018 * wave) + flare
        z = 1.719 - drop - .081 * edge + .032 * t - drop * .022 * wave
        return np.array([x, -depth, z])

    leaves = np.linspace(-1., 1., 33)
    q.grid([[fold(t, d) for t in leaves] for d in (.846, .74, .65, .49, .39, .28, .205, .17, .1, .05, .0)],
           "Straw", (.46, .12, 0., .9), .013)

    def course(start, length, flare, n):
        for j in range(n):
            t = (2 * j + 1) / n - 1.
            fall = length + q.rng.uniform(-.036, .04)
            lean = q.rng.uniform(-.022, .022)
            tip = q.rng.uniform(.72, 1.12)
            row = []
            for v in (1., .76, .48, .26, .12, .0):
                height = start + fall * v
                turn = t + lean * v
                width = (1.19 - .72 * v ** 6) / n
                row.append([fold(turn + u * width, height, flare * v * tip + .005 * (1 - u * u)) for u in (-1, 0, 1)])
            colour = (q.rng.uniform(.10, .35) + .32 * start, q.rng.uniform(.1, .36), 0., .85)
            q.grid(row, "Straw", colour, .005)

    course(.49, .456, .045, 41)
    course(.205, .395, .057, 39)
    course(.0, .31, .076, 41)
    # Folded edge at the collar, two rows of binding below.
    for drop, depth, width in ((.015, .015, .025), (.092, .033, .016), (.117, .041, .010)):
        q.grid([[fold(t, d, depth) for t in leaves] for d in (drop + width, drop)], "Rope", (.54, .24, 0, .8), .017)
    # The two short hanging loops bear on the rising pegs.
    for x, d, ends in ((coat, .194, [fold(s * .40, .016, .004) for s in (-1, 1)]),
                       (brim, .205, [centre + tilt @ [s * .078, .29, .003] for s in (-1, 1)])):
        z = 1.78 + (d - .111) * .042 / .130
        crown = [(x + .026 * math.cos(t), -d, z + .027 * math.sin(t)) for t in np.linspace(math.pi - .22, .22, 9)]
        q.sweep([(-.012, -.007), (.012, -.007), (.012, .007), (-.012, .007)],
                [ends[0], *crown, ends[1]], "Rope", color=(.27, .28, 0., .91), up=(0, 1, 0))
    m.merge(q, ax.o, ax.r)


LEDGE = 1.05  # depth of the planted ledge between the two steps of the bank wall, in metres
SHELTERED = {1: 1.04, 9: .94, 13: 1.10}  # bench bays with a hood from south to north, and its projection in metres


class Length:
    """One length of the bank wall: its place along the lane, its run and the top of its lower step."""

    def __init__(self, i, w, main, d, out, lane, rise):
        self.i, self.w, self.u0, self.u1 = i, w, i * w, (i + 1) * w
        self.start, self.d, self.out, self.lane = main[0, :2], d, out, lane
        self.r = self.run()
        self.top = max(lane(self.u0), lane(self.u1)) + rise
        self.close = main[0, 1] + d[1] * self.u0 < 302  # beside the beacon strip everything stays within 0.8 m of the drawn line
        self.rot = np.stack([np.append(d * (1, -1), 0), np.append(out * (1, -1), 0), st.UP], 1)  # a stone set square to the wall
        self.rot[:, 0] *= np.sign(np.linalg.det(self.rot))

    def plan(self, u, back=0.0):
        """Plan point u metres along the whole wall and `back` metres behind its line."""
        return self.start + self.d * u - self.out * back

    def run(self, back=0.0):
        return Run([[*self.plan(self.u0, back), 0, 0], [*self.plan(self.u1, back), 0, 0]])

    def foot(self, u):
        """Lane height, u metres from the start of this length."""
        return self.lane(self.u0 + u)

    def hull(self, m, near, far, top):
        m.hull_points([P(*self.plan(u, back), z) for u in (self.u0, self.u1) for back in (near, far) for z in (self.lane(self.u0) - .4, top)])


def _step_side(m, r, last, top, w, rng, out, back, cap, **look):
    """Where two lengths meet at different heights, the taller one shows its side. last: (run, top) of the one before."""
    if last and abs(top - last[1]) > .25:
        tall_, u_, h0_, h1_ = (r, 0, last[1], top) if top > last[1] else (last[0], w, top, last[1])
        end_face(m, tall_, h0_ - .12, h1_ - cap, rng, u_, out, back, **look)


def _blind_bay(m, b, style, deep, rng, bench):
    """A shallow blind bay: the face steps back 0.28 m between two reveals. bench: a stone where walkers rest."""
    r, w, t1, f0 = b.r, b.w, b.top, b.foot
    b0, b1 = w * .22, w * .78
    head = t1 - .75
    face(m, r, lambda u: f0(u) - .4, lambda u: t1 - .15, rng, style, .26, .045, u0=0, u1=b0, thick=deep)
    face(m, r, lambda u: f0(u) - .4, lambda u: t1 - .15, rng, style, .26, .045, u0=b1, u1=w, thick=deep)
    face(m, r, lambda u: head, lambda u: t1 - .15, rng, "ashlar", .26, .045, u0=b0, u1=b1, size=(.3, .36), thick=deep)
    face(m, r, lambda u: f0(u) - .4, lambda u: head + .02, rng, "rubble", .0, .02, u0=b0, u1=b1, size=.3, thick=deep)
    for u in (b0, b1):  # jambs
        for k in range(5):
            zz = f0(u) + (head - f0(u)) * (k + .5) / 5
            m.box(r.at(u, .17, zz), (.30 if k % 2 else .22, .42, (head - f0(u)) / 5 - .012), "Stone_Ashlar", b.rot, .02, (.3 + rng.uniform(-.08, .08), .15, .15, .3))
    p0, p1 = r.at(b0 - .2, .20, head + .02), r.at(b1 + .2, .20, head + .02)
    m.beam(p0, p1, .42, .26, "Stone_Ashlar", .025, (.3, .1, .2, .2))
    if bench:
        hood = SHELTERED.get(b.i)
        seat = f0(w / 2) + .40
        m.beam(r.at(b0 + .15, .21, seat), r.at(b1 - .15, .21, seat), .42, .12, "Stone_Step", .025, (.15, .7, .05, .62 if hood else .2))
        for u in (b0 + .5, b1 - .5):
            lo, hi = f0(u) - .10, seat - .055
            m.box(r.at(u, .18, (lo + hi) / 2), (.3, .32, hi - lo), "Stone_Rubble", b.rot, .03, (.4, .1, .2, .45))
        # The exposed rest between pinches stays open to the water. The last bay catches the eye on the return.
        if hood:
            bench_hood(m, r, b1 - b0, t1, hood, 1910 + b.i)


def _bank_drain(m, b):
    """Drainage mouth with a spout and a stain below."""
    r, rot, u = b.r, b.rot, b.w * .5
    z = b.foot(u) + 1.0
    o = .045 * (b.top - z)
    # Four stones around a dry throat 8 cm deep. A flush panel catches the wet sky and reads as a grey tile.
    for s in (-1, 1):
        m.box(r.at(u + s * .23, o + .02, z + .20), (.16, .21, .50), "Stone_Ashlar", rot, .02, (.45, .1, .3, 0))
    m.box(r.at(u, o + .02, z + .395), (.30, .21, .11), "Stone_Ashlar", rot, .02, (.45, .1, .3, 0))
    m.box(r.at(u, o + .02, z + .01), (.30, .21, .12), "Stone_Ashlar", rot, .02, (.45, .1, .3, 0))
    m.box(r.at(u, o + .005, z + .20), (.32, .07, .30), "Ink_Black", rot, 0, (0, 0, 0, 1))
    m.box(r.at(u, o + .20, z + .02), (.30, .46, .07), "Stone_Step", rot, .012, (.6, .15, .5, 0))
    for s in (-1, 1):
        m.box(r.at(u + s * .13, o + .20, z + .09), (.05, .46, .10), "Stone_Step", rot, .012, (.6, .15, .5, 0))
    DRAINS.append((*b.plan(b.u0 + u, -(o + .45)), z))


def _landward(b, line, height, off):
    """The run of the garden side behind the plan line (a, b), and its ground `off` metres further back."""
    a, e = line
    return Run([[*e, 0, 0], [*a, 0, 0]]), lambda u: float(height(*(e + (a - e) * np.clip(u / b.w, 0, 1) - b.out * off)))


def _beacon_length(m, b, height, rng, caps):
    """Beside the beacon strip the garden wall stands on the lower step itself, with no ledge."""
    t1 = b.top
    top = (14.3, 13.6, 13.9)[b.i % 3]
    # Reduce the highest bench's footing instead of turning its thin band of plaster inside out.
    base = min(.28, top - t1 - .35)
    line = b.plan(b.u0, .30), b.plan(b.u1, .30)
    screen(m, *line, t1 - .1, top, rng, .32, base, .28, seed=700 + b.i, base_style="rubble")
    r3, g = _landward(b, line, height, 1.0)
    # SJ-03 looks along this side at some 16 degrees, which squeezes a field stone to a quarter of its width.
    # Long level courses keep their shape and run the eye on to the tower. The rubble it replaces is still
    # drawn, unused, so the buttresses and the planted walls after it keep their stones.
    own = np.random.default_rng(7000 + b.i)
    face(Mesh("unused"), r3, lambda u: g(u) - .4, lambda u: t1 - .1, rng, "rubble", .2, .02, size=.5)

    def finish(cells, points, colours):
        bank_stone.facing(points, colours, cells, caps, r3, t1, height)

    face(m, r3, lambda u: g(u) - .4, lambda u: t1 - .1, own, "ashlar", .2, .02, size=(.30, .44), lens=(1.3, 2.6), finish=finish)


def _planted_length(m, b, height, rng, last):
    """Ledge soil, the second step set back behind it and the garden wall on top. Returns (run, top) of the second step."""
    i, w, t1 = b.i, b.w, b.top
    soil = b.r.at(np.linspace(0, w, 12)[:, None], np.linspace(-.35, -LEDGE - .1, 5)[None, :], t1 - .06 + .06 * st.noise(np.stack(np.meshgrid(np.linspace(0, w, 12) + b.u0, np.arange(5) * .3, indexing="ij"), -1), 1.4, 3))
    m.grid(soil[:, ::-1], "Earth", (.4, 0, .55, 0))
    t2 = min(t1 + 2.0 + .35 * (i % 3), 12.4)
    t2 = max(t2, t1 + 1.2)
    r2 = b.run(LEDGE)
    face(m, r2, lambda u: t1 - .45, lambda u: t2 - .14, rng, "rubble", 0, .05, size=.46, thick=.68)
    _step_side(m, r2, last, t2, w, rng, .08, -.66, .13, style="rubble")
    if i == 0:
        end_face(m, r2, t1 - .4, t2 - .13, rng, 0, .12, -.72, "rubble")
    coping(m, r2, lambda u: t2, rng, .8, .15, .07, "Stone_Rubble")
    # upper garden wall, plaster and tile, its head stepping between +13.7 and +15
    top = [15.0, 14.3, 14.75, 13.9, 14.55][i % 5]
    line = b.plan(b.u0, LEDGE + .55), b.plan(b.u1, LEDGE + .55)
    screen(m, *line, t2 - .1, top, rng, .32, .30, .30, seed=700 + i, faces=(1, -1), base_style="rubble")
    # the landward side of the mass, seen from the gardens
    r3, g = _landward(b, line, height, .9)
    if min(g(0), g(w)) < t2 - .4:
        face(m, r3, lambda u: g(u) - .4, lambda u: t2 - .1, rng, "rubble", .2, .04, size=.55, detail=False)
    return r2, t2


def _lane_length(m, b, bays, rng, last):
    """The lower step along the lane: a plain face with a drain, or a blind bay, under one coping. last: (run, top) of the length before."""
    i, r, w, t1, close = b.i, b.r, b.w, b.top, b.close
    bay = i % 2 == 1
    style = "ashlar" if i % 3 else "rubble"
    deep = .45 if close else LEDGE + .1
    _step_side(m, r, last, t1, w, rng, .10, -.44 if close else -LEDGE, .14, size=(.2, .3))
    if i in (0, bays - 1):  # both ends of the mass are dressed
        u = 0 if i == 0 else w
        end_face(m, r, b.foot(u) - .4, t1 - .14, rng, u, (.44 if bay else .20), -.52 if close else -LEDGE)
    if bay:
        _blind_bay(m, b, style, deep, rng, bench=i % 4 == 1)
    else:
        face(m, r, lambda u: b.foot(u) - .4, lambda u: t1 - .15, rng, style, 0, .045, thick=deep)
    caps = coping(m, r, lambda u: t1, rng, (.95 if close else .52) + (.26 if bay else 0), .16, .10 + (.26 if bay else 0), lens=(.7, 1.4))
    if not bay:
        _bank_drain(m, b)
    return caps


def bank_wall(c, height):
    """Three receding steps instead of one tall face: a lane wall with buttresses and bays, a planted ledge, an upper garden wall."""
    parts = [Mesh("SM_BankWall_A")]
    m = parts[0]
    rng = np.random.default_rng(277)
    row = next(w for w in c["walls"] if w["id"] == "Bank wall")
    line = np.array(row["line"], float)
    main = line[line[:, 1] >= 270.9]
    d = main[-1, :2] - main[0, :2]
    total = float(np.linalg.norm(d))
    d /= total
    out = np.array([d[1], -d[0]])  # toward the lane (left of travel, plan axes)
    lane = lambda u: float(height(*(main[0, :2] + d * u + out * .9)))  # noqa: E731
    step1 = [2.55, 3.15, 2.75, 3.45, 2.9, 3.3]
    bays = max(1, round(total / 8.2))
    w = total / bays
    plants, last, last2 = [], None, None
    load_bay = rest_bay = None
    for i in range(bays):
        if i and i % 5 == 0:
            parts.append(Mesh(f"SM_BankWall_{'ABCDE'[len(parts)]}"))
            m = parts[-1]
        b = Length(i, w, main, d, out, lane, step1[i % 6])
        caps = _lane_length(m, b, bays, rng, last)
        last = (b.r, b.top)
        if i == bays - 1 and i in SHELTERED:
            rest_bay = m, b.r, b.foot(w / 2)
        elif i == 11:  # the blind bay facing the end of the tile racks
            load_bay = m, b.r, b.foot(w / 2)
        if b.close:
            _beacon_length(m, b, height, rng, caps)
        else:
            plants.append([*b.plan(b.u0 + w / 2, LEDGE * .62), b.top - .06, w - .8])
            last2 = _planted_length(m, b, height, rng, last2)
        if i:
            buttress(m, main, d, out, b.u0, w, b.top, lane, rng)
        b.hull(m, -.12, .5 if b.close else LEDGE, b.top)
        if not b.close:
            b.hull(m, LEDGE, LEDGE + .8, last2[1])
    if load_bay is not None:
        bank_line(*load_bay)
    if rest_bay is not None:
        bank_raingear(*rest_bay)
    for m in parts:
        st.tint(m, 0, weather(False, .4, 31, grime=.2))
        lanefoot(m, height)
        save(m.name, "Walls", m, collision="hulls")
    frame.write_json(CACHE / "ledges.json", [[round(v, 3) for v in p] for p in plants])
    return [q.name for q in parts] + [court_approach(c, height)]


def court_window(c, name):
    return next(o for wall in c["walls"] for o in wall.get("openings", ()) if o["id"] == name)


def window_bay(m, window, cheek, gr):
    """A small tiled hood over the low window on the lane side. The splayed cheek that shuts off the view from the bridge
    carries its south end, so it reads as the side of a bay and not as a slab left standing beside the walk."""
    e = window["mesh_from"][0]
    s0, s1 = window["mesh_from"][1], window["mesh_to"][1]
    tip = np.array(cheek["line"][-1][:2], float)
    south = tip[1] + .16  # carry the purlin past the outside edge of the post on the splayed cheek
    north = s0 - .30
    mid, w = (north + south) / 2, (south - north) / 2
    ax = Axis(e, mid, 0, -1)  # x north along the wall, y to the lane
    half = .17
    depth = e - half - tip[0] + .02
    zt = window["head"] + .84  # clear of the lintel, under the coping of the wall
    hood = Mesh("bayhood")
    skirt = roofs.Skirt(-w, w, -half, half, 0, sides="N", depth=depth, pitch=17, curve=.15, lift=.03, row=.22, course=.24, age=.55, moss=.5, carry=False,
                        ridge_h=.10, seed="bay").build(hood, hulls=False)
    slope = skirt.faces[0]
    for u in (slope.u0 + .05, slope.u1 - .05):  # both ends are seen from the walk: a roll of verge tiles from the eave into the wall
        d = np.linspace(-.02, depth - .02, 9)
        skirt._ridge(hood, slope.p(np.full(9, u), d, .045), .095, .17)
    m.merge(hood, ax(0, 0, zt), ax.r)
    eave = zt - depth * math.tan(math.radians(17)) - .16
    foot = gr(tip)
    p = ax.local(P(*(tip + (.02, -.01)), 0.))
    # A square shoe continues the cheek plinth, 50 mm outside the walk. Let the post 12 mm into both seats.
    shoe = foot + .27
    seat = eave - .045
    m.box(ax(p[0], p[1], (shoe + seat) / 2), (.19, .19, seat - shoe + .024),
          "Timber_Dark", ax.r, .014, (.12, .10, 0, .4), (0, 0, 1))
    # Carry all six rafter tails on the wide plate. Pack up below the drip board, clear of the tile points.
    tone = (.2, .08, .03, .8)
    m.beam(ax(-w + .04, p[1] - .04, seat + .0525), ax(w - .04, p[1] - .04, seat + .0525), .19, .105, "Timber_Dark", .012, tone)
    bearing = Mesh("bay_bearing")  # keep the UV offsets of the brace and everything downstream
    bearing.beam(ax(-w + .055, p[1], eave + .08), ax(w - .055, p[1], eave + .08), .10, .06, "Timber_Dark", .006, tone)
    bearing.box(ax(p[0], p[1], shoe - .335), (.24, .24, .67), "Stone_Ashlar", ax.r, .018, (.30, .15, .10, .45))
    m.merge(bearing)
    m.beam(ax(w - .12, half - .02, eave - .62), ax(w - .12, p[1] - .05, eave + .01), .08, .11, "Timber_Dark", .012, (.2, .08, .03, .8))
    m.box(ax(w - .12, half + .01, eave - .64), (.16, .10, .20), "Stone_Ashlar", ax.r, .012, (.3, .1, .2, .6))
    # a stone ledge under the sill, polished where people lean to watch the boats
    m.box(ax(mid - (s0 + s1) / 2, half + .15, window["sill"] - .10), (s1 - s0 + .30, .34, .09), "Stone_Step", ax.r, .014, (.15, .62, .02, .7))


def gallery_window(m, window):
    """On the gallery side of the water view the storm shutters are pinned back against the wall."""
    e, north = window["mesh_from"]
    south, bed, head = window["mesh_to"][1], window["sill"], window["head"]
    ax = Axis(e, (north + south) / 2, 0, -1)
    dark, worn = (.22, .13, .02, .8), (.16, .48, .04, .62)
    half = (south - north) / 2
    # Keep the hinge more than a jamb's width off the clear opening. The oblique ray grazes the north end.
    for side in (-1, 1):
        hinge = side * (half + .16)
        middle = hinge + side * half / 2
        for i in range(4):
            x = hinge + side * (i + .5) * half / 4
            m.box(ax(x, -.207, (bed + head) / 2), (half / 4 - .004, .045, head - bed - .035),
                  "Timber_Dark", ax.r, .006, (.21 + i * .04, .22, .03, .71))
        for z in (bed + .16, head - .16):
            m.box(ax(middle, -.25, z), (half + .02, .055, .085), "Timber_Dark", ax.r, .008, worn)
            m.cylinder(ax(hinge, -.221, z - .09), ax(hinge, -.221, z + .09), .035, .035, 9, "Timber_Dark", color=dark)
            m.box(ax(hinge - side * .055, -.19, z), (.17, .092, .064), "Timber_Dark", ax.r, .007, dark)
    front, roof = rain_hood(m, ax, 1.48, .41, head + .64, "slip-lintel", rear=.15, lift=.085)
    for x in (-1.29, 1.29):
        z = roof.under(x, -front) - .12
        m.beam(ax(x, -.14, z - .39), ax(x, -front, z), .09, .115, "Timber_Dark", .01, dark)
    m.box(ax(0, -.221, bed - .098), (2 * half + .46, .205, .117), "Stone_Step", ax.r, .018, (.21, .6, .07, .61))


def court_approach(c, height):
    # Move the joint and supporting pier south of the opening, retaining the two roof levels.
    n = Mesh("SM_CourtApproachWall")
    rng = np.random.default_rng(261)
    gr = lambda p: float(height(*p))  # noqa: E731
    stepped_screen(n, [[277.35, 271.25], [277.35, 267.2], [277.35, 261.3]], rng, [14.6, 13.9], .34, 820, gr,
                   base=.7, decay=.26, window=court_window(c, "SJ-03-court"), special={1: dict(gate_end=True)})
    cheek = next(w for w in c["walls"] if w["id"] == "Court reveal")
    reveal(n, cheek)
    window_bay(n, court_window(c, "SJ-03-court"), cheek, gr)
    gallery_window(n, court_window(c, "SJ-03-court"))
    turn_gate(n, gr)
    save(n.name, "Walls", n, collision="hulls")
    return n.name


GATE = (272.0, 277.05, 261.78)  # west face of the walk, east post and south coordinate of the beam
GATE_CLEAR = 2.70
SLIP_COPING = 11.71  # the highest bridge ray to a standing pupil crosses the slip at +11.65


def turn_gate(m, gr):
    """One tiled lintel. The western end stands on the parapet, the east end on a shoe clear of the turn."""
    e0, e1, s = GATE
    z = gr((274.0, s)) + GATE_CLEAR  # the small lantern hangs directly from this face
    ax = Axis(e0, s, 1, 0)
    west, east = -.20, e1 - e0
    dark = (.20, .08, .03, .88)
    m.box(ax(west, 0, SLIP_COPING + .04), (.37, .43, .12), "Stone_Ashlar", ax.r, .018, (.30, .22, .08, .65))
    foot = SLIP_COPING + .095
    m.box(ax(west, 0, (z + foot) / 2), (.28, .28, z - foot + .02), "Timber_Dark", ax.r, .014, dark)
    m.hull_box(ax(west, 0, (z + SLIP_COPING) / 2), (.28, .28, z - SLIP_COPING), ax.r)
    post(m, ax(east, 0, z - GATE_CLEAR), GATE_CLEAR + .02, .21, "Timber_Dark", True, ax.r, wear=.55, shelter=.5)
    m.hull_box(ax(east, 0, z - GATE_CLEAR / 2), (.21, .21, GATE_CLEAR), ax.r)
    m.beam(ax(west - .18, 0, z + .19), ax(east + .14, 0, z + .19), .32, .38, "Timber_Dark", .016, dark)
    m.hull_box(ax((west + east) / 2, 0, z + .19), (east - west + .28, .32, .38), ax.r)

    # A transverse arm takes each eave purlin. Brace along the parapet, leaving the whole way below the beam.
    for x in (west, east):
        m.box(ax(x, 0, z - .06), (.32, .56, .16), "Timber_Dark", ax.r, .014, dark)
        m.box(ax(x, 0, z + .15), (.22, 1.40, .17), "Timber_Dark", ax.r, .012, dark)
        for q in (-1, 1):
            m.beam(ax(x, q * .10, z - .55), ax(x, q * .61, z + .10), .105, .13, "Timber_Dark", .012, dark)
            m.cylinder(ax(x, q * .15, z + .10), ax(x, q * .19, z + .10), .025, .023, 9, "Timber_Dark", color=(.1, .5, 0, .9))
    m.beam(ax(east, 0, z - .72), ax(east - .82, 0, z + .045), .15, .18, "Timber_Dark", .015, dark)
    for x in np.linspace(west, east - .22, 10):
        m.beam(ax(x, -.70, z + .395), ax(x, .70, z + .395), .11, .115, "Timber_Dark", .01, dark)
    for y in (-.51, .51):
        m.beam(ax(west - .09, y, z + .29), ax(east + .04, y, z + .29), .14, .14, "Timber_Dark", .012, dark)
    hood = Mesh("gate")
    roofs.Roof(west - .07, east + .02, -.46, .46, 0, over={"N": .33, "S": .33, "E": .04, "W": .10},
               pitch=21, curve=.28, lift=.145, sag=.035, row=.235, course=.26, age=.7, moss=.55,
               exposed=True, seed=829, ridge_h=.14).build(hood, hulls=False)
    m.merge(hood, ax(0, 0, z + .415), ax.r)


DRAINS: list = []


def lanefoot(m, height):
    """Splash-back: grime and moss where any wall meets the surveyed ground."""
    def fn(p, c):
        lo = p[:, 2] < 16
        z = np.asarray(height(p[:, 0] + 225.0, 275.0 - p[:, 1]))
        k = np.exp(-np.maximum(p[:, 2] - z, 0) / .35) * lo
        n = st.fbm(p, 1.1, 91)
        c = c.copy()
        c[:, 0] += .45 * k
        c[:, 2] += .40 * k * st.smooth(-.3, .5, n)
        return c
    st.tint(m, 0, fn)


def slip_screen(c, height):
    gr = lambda p: float(height(*p))  # noqa: E731
    m = Mesh("SM_SlipScreen")
    rng = np.random.default_rng(251)
    line = [[277.6, 250.0], [277.6, 252.0], [271.8, 256.5], [271.8, 270.0], [270.8, 271.0], [260.8, 286.0]]
    # Follow the line of the slip. The parapet drops to the left on the return and carries the gate.
    # Leave the next length tall for the low estuary window and its angled reveal.
    corner, end = np.array(line[2]), np.array(line[1])
    north, south = 258.86, 265.44
    stepped = line[:3] + [[271.8, north], [271.8, south]] + line[3:]
    heads = [15., 14.5, 13.65, SLIP_COPING, 14., 14.6, 13.7, 15., 14.5]

    def grazes(start):
        # Marks where a load swings wide of the elbow, continuing along the bank side of the gate.
        return ([(258.1 - start, 267.4 - start, z, h, k) for z, h, k in ((10.98, .10, 1.), (11.22, .06, .7))], ())

    panels = {2: dict(sound=(1,), rubs=grazes(256.5), inset=.04),
              3: dict(sound=(1,), rubs=grazes(north), inset=.04, parapet=True),
              4: dict(rubs=grazes(south), inset=.04)}
    stepped_screen(m, stepped, rng, heads, .30, 900, gr, 6.4, base=.75, decay=.33, special=panels,
                   holes={1: (math.dist(line[1], MOON[:2]), MOON[2], MOON[3])}, window=court_window(c, "SJ-03-slip"))
    # Dressed jambs close the exposed ends of the high sections. Set the profile just inside the walk.
    for s, direction, head in ((north, -1, heads[2]), (south, 1, heads[4])):
        bed = SLIP_COPING - .12
        courses = np.linspace(bed, head - .34, 6)
        for i, (z0, z1) in enumerate(zip(courses, courses[1:])):
            length = .32 if i % 2 else .23
            m.box(P(271.8, s + direction * (length / 2 - .045), (z0 + z1) / 2), (.365, length, z1 - z0 - .006),
                  "Stone_Ashlar", 0, .014, (.24, .17, .11, 0))
    # A replaceable rubbing strip protects the lime where carrying poles turn the corner. The last length is new.
    for a, b, wear in ((north + .12, 262.20, .66), (262.21, south - .12, .24)):
        m.beam(P(271.967, a, 11.085), P(271.967, b, 11.085), .054, .144, "Timber_Dark", .011, (.22, wear, .06, 0))
        for s in np.linspace(a + .12, b - .12, 4):
            m.cylinder(P(271.982, s, 11.085), P(271.999, s, 11.085), .019, .016, 9, "Timber_Dark", color=(.18, .58, .03, 0))
    porter_rest(m, corner, end, gr)
    reveal(m, next(w for w in c["walls"] if w["id"] == "Slip reveal"))
    # The wind props on the water side stop below the nearest coping.
    for e, s in ((271.8, 261.0), (271.8, 266.0), (268.0, 275.2), (264.4, 280.6)):
        a, b = (np.array(p) for p in (line[2:4] if s < 270 else line[4:6]))
        d = (b - a) / np.linalg.norm(b - a)
        ax = Axis(e, s, -d[1], d[0])
        z = gr((e, s))
        scale = .48 if north < s < south else 1.
        for k, (length, h) in enumerate(((.85, 1.5), (.55, 2.7), (.32, 3.5))):
            m.box(ax(.18 + length / 2, 0, z + scale * h / 2 - .2), (length, .62 - .06 * k, scale * h + .4),
                  "Stone_Ashlar", ax.r, .03, (.4, .1, .3, 0), (0, 0, 1))
        m.hull_box(ax(.5, 0, z + 1.3 * scale - .30), (.9, .65, 2.6 * scale), ax.r)
    st.tint(m, 0, weather(False, .2, 41, grime=.12))
    lanefoot(m, height)
    save(m.name, "Walls", m, collision="hulls")
    return m.name


def court_cap(m, a, b, head, thick, seed):
    """Widen the street side of the coping over a short drying rail at the open end of the yard."""
    half = 2.13
    ax = Axis(b[0] + half, b[1], 1, 0)
    tile_cap(m, a, b + [2 * half, 0], head, thick, seed, abut=True)
    # Keep the exposed jar east of the drip and the whole corner open under the lifted west verge.
    r = Mesh("rail_hood")
    roof = roofs.Roof(-half, half, -thick / 2, thick / 2, 0, over={"N": .24, "S": 1., "W": .065, "E": .018},
                      pitch=16.5, curve=.22, lift=.12, sag=.032, ridge_h=.111, row=.235, course=.30, age=.60, moss=.46,
                      seed="yard-return", exposed=True, verge={"W": "board", "E": "board"}).build(r, hulls=False)
    m.merge(r, ax(0, 0, head), ax.r)
    dark, worn = (.22, .15, .02, .80), (.15, .63, .015, .72)
    rail = head - .92
    # Seat each arm under the curved outer purlin. House the knees in the same wall plates as the pegs.
    y = roof.cy - roof.R / 2
    toe, heel = y - .28, -.12
    for x in (-1.76, 0., 1.76):
        z = head + roof.under(x, y) - .169
        m.box(ax(x, -.216, (head + rail) / 2 - .04), (.185, .155, head - rail + .14), "Timber_Dark", ax.r, .012, dark)
        m.box(ax(x, (toe + heel) / 2, z - .08), (.175, heel - toe, .16), "Timber_Dark", ax.r, .012, dark)
        m.box(ax(x, -.31, rail + .16), (.20, .20, .11), "Timber_Dark", ax.r, .012, dark)
        m.beam(ax(x, -.282, rail + .18), ax(x, y - .08, z - .11), .11, .14, "Timber_Dark", .012, dark)
        for h in (rail + .04, head - .48):
            m.cylinder(ax(x, -.29, h), ax(x, -.325, h), .024, .024, 9, "Timber_Dark", color=worn)
    m.beam(ax(-1.96, -.262, rail), ax(1.96, -.262, rail), .10, .145, "Timber_Dark", .011, dark)
    for x in (-1.50, -1.13, -.78, -.41, .46, .83, 1.41):
        m.cylinder(ax(x, -.29, rail), ax(x, -.50, rail + .066), .026, .038, 10, "Timber_Dark", color=worn)


def court_walls():
    """Three tile-coped walls. The south wall faces the practice yard."""
    m = Mesh("SM_CourtWalls")
    rng = np.random.default_rng(271)
    arcs = [(3.2, 10.2, r, 28, 118 + 8 * k, .012) for k, r in enumerate((1.55, 1.68, 1.80, 1.93))] + \
           [(4.1, 10.0, r, 40, 105, .010) for r in (1.35, 1.46, 1.62)] + [(7.6, 10.1, r, 60, 150, .012) for r in (1.2, 1.31, 1.5, 1.74)]
    # The wall runs west. Its return coat faces north into the yard.
    coats = screen(m, (300, 271), (289, 271), 10.0, 13.0, rng, .34, .62, .42, seed=960, scuffs=((), arcs), limit=13., cap=court_cap,
                   crumble=practice.Crumble)
    screen(m, (282.1, 247), (289.4, 247), 10.0, 13.0, rng, .34, .62, .30, seed=962, limit=13.)
    screen(m, (295.6, 247), (300, 247), 10.0, 12.7, rng, .34, .62, .22, seed=963, limit=13.)
    practice.score(m, coats[-1], practice.strikes(rng))
    st.tint(m, 0, weather(False, .12, 47, grime=.1))
    return m


def screens(c, height):
    names = [slip_screen(c, height)]
    gr = lambda p: float(height(*p))  # noqa: E731
    W = {w["id"]: np.array(w["line"], float) for w in c["walls"]}

    m = court_walls()
    save(m.name, "Walls", m, collision="hulls")
    names.append(m.name)

    # sling lane: packing wall, working height stone, then posts, slats and a sailcloth return
    m = Mesh("SM_SlingLane")
    rng = np.random.default_rng(362)
    ln = W["Sling lane"]
    a, b = ln[0, :2], ln[-1, :2]
    L = float(np.linalg.norm(b - a))
    d = (b - a) / L
    ax = Axis(*a, *d)
    base = lambda x: gr(a + d * np.clip(x, 0, L))  # noqa: E731
    n = 8
    gap = L / n
    for i in range(n):
        x0, x1 = i * gap, (i + 1) * gap
        zb = max(base(x0), base(x1))
        t = zb + 1.35
        for s in (1, -1):
            p, q = (a + d * x0, a + d * x1) if s > 0 else (a + d * x1, a + d * x0)
            r = Run([[*p, 0, 0], [*q, 0, 0]])
            face(m, r, lambda u: min(base(x0), base(x1)) - .4, lambda u: t - .12, rng, "rubble", .17, .02, size=.36)
        r = Run([[*(a + d * x0), 0, 0], [*(a + d * x1), 0, 0]])
        if i in (0, n - 1):
            end_face(m, r, min(base(x0), base(x1)) - .4, t - .12, rng, 0 if i == 0 else gap, .20, -.20, "rubble")
        coping(m, r, lambda u: t, rng, .50, .13, .25, "Stone_Step", color=(.2, .55, .08, 0))
        m.hull_box(ax((x0 + x1) / 2, 0, t - 1.2), (gap, .42, 2.4), ax.r)
    top = lambda x: 10.55 if int(x / gap + .01) % 3 else 10.95  # noqa: E731
    for i in range(n + 1):
        x = min(max(i * gap, .16), L - .16)
        z = max(base(max(0, i - 1) * gap), base(min(L, (i + 1) * gap))) + 1.35
        post(m, ax(x, 0, z - .02), top(x) - z, .17, "Timber_Dark", False, ax.r)
        near = i if i < n else n - 1  # the brace dies into the head beam of its own bay
        soffit = min(top(near * gap), top(min((near + 1) * gap, L - .1))) - .16 - .085
        way = 1 if i < n else -1
        m.beam(ax(x + way * .06, 0, soffit - .78), ax(x + way * .72, 0, soffit + .03), .09, .11, "Timber_Dark", .01, (.25, .05, .05, 0))
    for i in range(n):
        x0, x1 = i * gap, min((i + 1) * gap, L - .1)
        zb = max(base(x0), base(x1)) + 1.35
        zt = min(top(x0), top(x1)) - .16
        m.beam(ax(x0, 0, zt), ax(x1, 0, zt), .13, .17, "Timber_Dark", .012, (.2, .1, .05, 0))
        m.beam(ax(x0, 0, zb + .75), ax(x1, 0, zb + .75), .09, .11, "Timber_Dark", .01, (.2, .4, .05, 0))
        if i in (1, 2, 5):  # slatted packing screen
            for k in np.arange(x0 + .16, x1 - .1, .155):
                if rng.random() < .07:
                    continue
                m.beam(ax(k, .07, zb + .04 + rng.uniform(0, .05)), ax(k + rng.uniform(-.01, .01), .07, zt + .05 - rng.uniform(0, .1)), .105, .022, "Timber_Worn", .004, (.3 + rng.uniform(-.12, .12), .1, .06, 0), ax.l)
        elif i in (3, 4, 7):  # sailcloth, laced and bellied by the wind
            sailcloth(m, ax, x0 + .10, x1 - .10, zb + .12, zt - .06, rng, .20 if i == 3 else .13)
    # the return at the south end, turned across the wind
    axr = Axis(*(a - d * .1), -d[1], d[0])
    for y in (0.35, 2.3):
        post(m, axr(-y, 0, base(0) - .02), 3.5, .16, "Timber_Dark", True, axr.r)
    m.beam(axr(-.1, 0, base(0) + 3.4), axr(-2.45, 0, base(0) + 3.4), .12, .15, "Timber_Dark", .01, (.2, .1, 0, 0))
    sailcloth(m, axr, -2.2, -.45, base(0) + .7, base(0) + 3.3, rng, .16)
    # The first gap stays open to the tree and the arch. Loose cloth turns over the packing slats
    # in two places, with a short furled edge at the exposed end of the lane.
    packing_shade(m, ax, gap, 1, ((1.12, .36), (1.54, .55), (1.28, .42)))
    packing_shade(m, ax, gap, 5, ((.85, .25), (1.29, .36)))
    st.tint(m, 0, weather(False, .15, 53, grime=.12))
    lanefoot(m, height)
    save(m.name, "Walls", m, collision="hulls")
    names.append(m.name)

    # tile lane: a low bank wall under one long pent of drying tiles
    names.append(tile_lane(c, height))
    return names


def packing_shade(m, ax, gap, first, arms):
    """Working sailcloth on the lane side of the slats. Tied hems, uneven fall and a dry underside."""
    rail = 10.39  # common head rail of the slatted bays
    edges = []
    t = np.linspace(0, 1, 18)[:, None]
    for k, (reach, fall) in enumerate(arms):
        x = (first + k) * gap
        slope = fall / (reach + .045)
        norm = math.hypot(1, slope)
        axis = lambda y: rail + .065 + (y - .045) * slope  # noqa: E731
        m.beam(ax(x, .045, axis(.045)), ax(x, -reach, axis(-reach)), .085, .096, "Timber_Dark", .01, (.23, .16, .05, .74))
        m.beam(ax(x, -.045, rail - .80), ax(x, -.63 * reach, axis(-.63 * reach) - .032),
               .068, .082, "Timber_Worn", .008, (.26, .19, .03, .68))
        # Cut each hem to the sloping arm. The 9 mm cloth sits 2 mm into its upper face.
        y = (-reach + .085) * (1 - t) - .06 * t
        edges.append((y, axis(y) + (.048 + .007) * norm))
        # Three turns over the bolt rope and round the spar, just inboard of the end.
        tip = -reach + .085
        up = (st.UP - slope * ax.l) / norm
        along = (ax.l + slope * st.UP) / norm
        for dx in (-.021, 0., .021):
            a = ax(x + dx, tip, axis(tip)) + along * (.055 * slope)
            rope(m, [a + along * d + up * z for d, z in ((0, .078), (.034, .063), (.034, -.054),
                                                         (-.034, -.054), (-.034, .063), (0, .078))], .009)
    u = np.linspace(0, 1, 33)[None, :]
    slack = np.sin(math.pi * u)
    for k, ((y0, z0), (y1, z1)) in enumerate(zip(edges, edges[1:])):
        x = (first + k) * gap + .015 + u * (gap - .03)
        y, z = y0 + (y1 - y0) * u, z0 + (z1 - z0) * u
        z += slack * (1 - t) * (-.15 - .19 * np.sin(math.pi * t) + .022 * np.sin(32 * u + t * 5))
        points = ax(x, y, z)
        ids = m.grid(points, "Cloth_Sail", (.27 + .11 * k, .08, 0, 0), thickness=.009)
        m.c[-1][points.shape[0] * points.shape[1]:, 3] = 1.
        hang(m, ids, .28 * slack * np.sin(math.pi * t))
        rope(m, points[0], .018, color=(.22, .20, 0., .3))
        m.beam(points[-1, 0], points[-1, -1], .035, .032, "Timber_Worn", .005, (.22, .45, .03, .75))


def drying_shelf(m, ax, bay, xa, xb, z, rng):
    """Two shelf boards under the tile pent. Finished stacks leave room for the next firing."""
    hands = np.random.default_rng(6571 + bay)  # keep every draw for the stock and the lane
    # Each letter is one place on the shelf, from the south end. The upper board in bay 3 is cleared.
    # R = standing row, F = flat stack, A = turned towards the lane.
    layout = (("RRR.AFF", "FF.RRRR"), ("FF.AARR", "RAR.FFR"), ("RRAFF.R", "......."),
              ("AR.RRFR", "RFF.RAA"), (".FFFRRR", "ARRR.FF"), ("RAAF.RR", "FRR..RR"), ("RFFRR.A", ".RRRFRR"))
    for level, pattern in enumerate(layout[bay]):
        h = z + level * .62
        pitch = (xb - xa - .36) / len(pattern)
        place = pattern.index("F") if "F" in pattern else 3
        drying.board(m, ax, xa, xb, h, xa + .18 + (place + .5) * pitch)
        bed = h + .0175
        for j, kind in enumerate(pattern):
            x = xa + .18 + (j + .5) * pitch
            if kind == ".":
                continue
            if kind == "F":
                for k in range(rng.integers(3, 10)):
                    drying.stacked(m, ax(x + rng.uniform(-.007, .007), .28, bed + .009 + k * .018),
                                   ax.r @ rot_z(rng.uniform(-6, 6)), (rng.uniform(.06, .3), .42, .02, .6), hands)
                continue
            # Stand on a full edge in a comb of low wood spacers. Turn about the vertical so no corner floats.
            angle = rng.uniform(46, 62) if kind == "A" else 0
            orient = ax.r @ rot_z(angle)
            offsets = (-.106, .106) if kind == "A" else np.linspace(-.155, .155, rng.integers(5, 8))
            # One mould per batch. Adjacent rows need not face the same way.
            hollow = hands.choice((-1, 1)) * hands.uniform(.016, .025)
            for offset in offsets:
                centre = ax(x + offset, .28, bed)
                drying.standing(m, centre, orient, (rng.uniform(.05, .28), .35, 0, .65), hands, hollow,
                                kind == "A" or (bay, level, j) in drying.DRIPS)
                for side in (-1, 1):
                    m.box(centre + side * .015 * orient[:, 0] + .012 * st.UP, (.012, .15, .024),
                          "Timber_Worn", orient, color=(.2, .15, .05, .6))
    # Twin standards bedded in the coping, with short bearers under the upper board.
    for x in (xa + .077, xb - .077):
        m.box(ax(x, .16, z + .26), (.09, .10, .72), "Timber_Dark", ax.r, .006, (.21, .05, .03, .7))
        drying.bearer(m, ax, x, z, bay == 1 and x > xa + .1, hands)
        m.beam(ax(x, .17, z + .33), ax(x, .405, z + .55), .055, .055, "Timber_Dark", .005, (.22, .12, 0, .7))
    if bay == 1:
        # The front of this repaired bearer is lashed up to the board. Four turns, crossed on the lane side.
        for off in (-.030, -.010, .010, .030):
            turns = ((.081, .62), (.081, .644), (.465, .644), (.465, .52), (.081, .52), (.081, .62))
            rope(m, [ax(xb - .077 + off, y, z + h) for y, h in turns], .008, color=(.12, .28, .0, .48))
        for side in (-1, 1):
            rope(m, [ax(xb - .077 + side * dx, y, z + h) for dx, y, h in
                     ((-.04, .14, .646), (-.04, .078, .646), (.04, .078, .517), (.04, .14, .517))], .007)


def tile_lane(c, height):
    m = Mesh("SM_TileLane")
    rng = np.random.default_rng(309)
    gr = lambda p: float(height(*p))  # noqa: E731
    ln = np.array(next(w["line"] for w in c["walls"] if w["id"] == "Tile lane"), float)
    a, b = ln[0, :2], ln[-1, :2]
    L = float(np.linalg.norm(b - a))
    d = (b - a) / L
    ax = Axis(*a, *d)
    left = np.array([d[1], -d[0]])  # river side in plan
    n = 7
    gap = L / n
    lanez = lambda x: gr(a + d * np.clip(x, .1, L - .1) - left * .9)  # noqa: E731
    for i in range(n):
        x0, x1 = i * gap, (i + 1) * gap
        zb = max(lanez(x0), lanez(x1))
        t = zb + 1.05
        for s in (1, -1):
            p, q = (a + d * x0, a + d * x1) if s > 0 else (a + d * x1, a + d * x0)
            r = Run([[*p, 0, 0], [*q, 0, 0]])
            ft = (lambda u: min(gr(p + (q - p) * np.clip(u / gap, .05, .95) + left * 1.0), zb) - .6) if s > 0 else (lambda u: zb - .5)
            face(m, r, ft, lambda u: t - .12, rng, "ashlar", .17, .03)
        if i in (0, n - 1):
            end_face(m, Run([[*(a + d * x0), 0, 0], [*(a + d * x1), 0, 0]]), zb - 1.6, t - .12, rng, 0 if i == 0 else gap, .22, -.20)
        coping(m, Run([[*(a + d * x0), 0, 0], [*(a + d * x1), 0, 0]]), lambda u: t, rng, .52, .13, .26, "Stone_Step", color=(.2, .5, .08, .4))
        m.hull_box(ax((x0 + x1) / 2, 0, t - 1.2), (gap, .42, 2.4), ax.r)
    # three short roofs, falling with the lane
    for k, (i0, i1) in enumerate(((0, 2), (2, 5), (5, 7))):
        x0, x1 = i0 * gap, i1 * gap
        zf = max(lanez(x0), lanez(x1))
        # The +13 limit includes the upturned ends. Keep the last lip high enough for a carried load.
        plate = min(zf + 3.05, 12.10)
        for i in range(i0, i1 + 1):
            x = i * gap + (.14 if i == i0 else -.14 if i == i1 else 0)
            z = max(lanez(x - 1), lanez(x + 1)) + 1.05
            post(m, ax(x, 0, z - .02), plate - z, .19, "Timber_Dark", False, ax.r, shelter=.8)
            for s in (1, -1):
                m.beam(ax(x, 0, plate - .75), ax(x, s * .62, plate - .05), .09, .11, "Timber_Dark", .01, (.2, .05, 0, .9))
            m.beam(ax(x, -.65, plate), ax(x, .74, plate), .12, .16, "Timber_Dark", .012, (.2, .05, 0, .9))
            m.box(ax(x, 0, plate - .13), (.28, .31, .12), "Timber_Dark", ax.r, .012, (.26, .12, .03, .83))
            # The through key locks the arms to the post. It catches light even in the open bays.
            m.beam(ax(x - .175, 0, plate - .13), ax(x + .175, 0, plate - .13), .07, .067, "Timber_Dark", .007, (.12, .53, 0, .84))
        for s in (-.62, 0, .62):
            m.beam(ax(x0 + .05, s, plate + (.10 if s else .16)), ax(x1 - .05, s, plate + (.10 if s else .16)), .12, .14, "Timber_Dark", .012, (.2, .05, 0, .9))
        r = Mesh(f"tl{k}")
        roofs.Roof(-(x1 - x0) / 2, (x1 - x0) / 2, -.66, .66, 0, form="gable", axis="x", over={"N": .34, "S": .34, "E": .28, "W": .28}, pitch=19, curve=.2,
                   lift=.095, ridge_h=.145, sag=.04, row=.27, course=.32, age=.8, moss=.55, exposed=True, seed=f"tile{k}").build(r)
        mid = a + d * (x0 + x1) / 2
        m.merge(r, P(*mid, plate + .17), math.degrees(math.atan2(-d[1], d[0])))
        for i in range(i0, i1):
            z = max(lanez(i * gap), lanez((i + 1) * gap)) + 1.13
            drying_shelf(m, ax, i, i * gap + .2, (i + 1) * gap - .2, z, rng)
    st.tint(m, 0, weather(False, .18, 57, grime=.12))
    lanefoot(m, height)
    save(m.name, "Walls", m, collision="hulls")
    return m.name


def sailcloth(m, ax, x0, x1, z0, z1, rng, belly):
    nu, nz = 22, 18
    U, V = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nz))
    s = int(rng.integers(999))
    puff = belly * np.sin(np.pi * U) ** .8 * np.sin(np.pi * np.clip(V * 1.05, 0, 1)) ** .7 + .025 * st.noise(np.stack([U * 5, V * 3], -1), 1, s) + .012 * np.sin(U * 40) * (V > .8)
    p = ax(x0 + (x1 - x0) * U + .05 * np.sin(V * 5) * (U - .5), .06 + puff, z0 + (z1 - z0) * V - .05 * np.sin(np.pi * U * 4) ** 2 * (V > .95) - .07 * np.sin(np.pi * U) * V)
    ids = m.grid(p, "Cloth_Sail", (.35, .05, .06, 0), thickness=.008)
    hang(m, ids, np.sin(np.pi * U) * np.sin(np.pi * V) * .5)
    for q in np.linspace(.03, .97, 9):
        a = ax(x0 + (x1 - x0) * q, .06, z1 - .02 - .07 * math.sin(math.pi * q))
        rope(m, [a, ax(x0 + (x1 - x0) * q + .05, .01, z1 + .16)], .007)


def build():
    from tools.shuangjin.survey import ground
    c = frame.load_city()
    names = retaining(c)
    from tools.shuangjin.infra import paved_edges
    names += paved_edges.build(c, ground.load())
    names += bank_wall(c, ground.height)
    names += screens(c, ground.height)
    sweep("Walls", names)
    frame.write_json(CACHE / "walls.json", {"names": names, "drains": [[round(float(v), 3) for v in d] for d in DRAINS]})


def rows():
    f = CACHE / "walls.json"
    return [city_row(n) for n in json.loads(f.read_text(encoding="utf-8"))["names"]] if f.is_file() else []


def effects():
    f = CACHE / "walls.json"
    if not f.is_file():
        return []
    return [{"kind": "Drain", "at": [round(v, 1) for v in frame.ue(*d)], "owner": "Bank wall"} for d in json.loads(f.read_text(encoding="utf-8"))["drains"]]
