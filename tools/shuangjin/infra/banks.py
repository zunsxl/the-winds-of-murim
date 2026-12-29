"""Water's edge: quay walls, haul steps, boat slip, finger piers, the inlet guard and the footings of the east bank."""
from __future__ import annotations

import json

from tools.shuangjin.infra.kit import *  # noqa: F401,F403
from tools.shuangjin.infra import bridges, patina
from tools.shuangjin.infra.walls import Run, coping, face, guard_rail, lanefoot

HAUL = dict(at=(52.1, 294.2), width=7.2, top=2., bottom=-.8, run=4.76, risers=17)
TEA_JOIN = .42  # start of timber where the landing's projecting stone coping ends, from the pier origin
SLIP = dict(at=(82.0, 322.2), width=4.4, run=9.5)
DRAINS: list = []


def ring(m, r, u, z, out):
    """Iron mooring ring on a stone boss."""
    c = r.at(u, out + .03, z)
    n = np.append(r.left(u), 0)
    t = np.array([-n[1], n[0], 0])
    rot = np.stack([t, n, st.UP], 1)
    rot[:, 0] *= np.sign(np.linalg.det(rot))
    m.box(c, (.30, .12, .30), "Stone_Ashlar", rot, .03, (.4, .1, .2, 0))
    m.cylinder(c + n * .05, c + n * .13, .032, .028, 8, "Iron", color=(.8, .2, 0, 0))
    a = np.linspace(0, 2 * math.pi, 19)
    pts = c + n * .12 + np.outer(np.sin(a) * .115, t) + np.outer(np.cos(a) * .115 - .10, st.UP) + np.outer((1 - np.cos(a)) * .02, n)
    rope(m, pts, .015, "Iron", color=(.8, .3, 0, 0))


def outlet(m, r, u, z, out):
    n = np.append(r.left(u), 0)
    t = np.array([-n[1], n[0], 0])
    rot = np.stack([t, n, st.UP], 1)
    rot[:, 0] *= np.sign(np.linalg.det(rot))
    c = r.at(u, out, z)
    m.box(c + (0, 0, .27), (.78, .14, .22), "Stone_Ashlar", rot, .025, (.5, .1, .4, 0))
    for s in (-1, 1):
        m.box(c + t * s * .30, (.18, .14, .36), "Stone_Ashlar", rot, .02, (.6, .1, .4, 0))
    m.box(c + n * .02, (.44, .05, .34), "Ink_Black", rot, 0, (1, 0, 0, .8))
    m.box(c + n * .16 - (0, 0, .20), (.56, .46, .08), "Stone_Step", rot, .02, (.8, .1, .7, 0))
    p = c + n * .42 - np.array([0, 0, .16])
    DRAINS.append((p[0] + 225, 275 - p[1], p[2]))


def water_stair_mouth(m, c, r, height, rng):
    """Return the quay into the two cheeks of ST-55b. The last 1.4 m is a level boat landing."""
    stair = next(s for s in c["streets"] if s["id"] == "ST-55b")
    a, b = np.array(stair["points"][-2:])
    ax = Axis(*a[:2], *(b - a)[:2])
    length, half, z = math.dist(a[:2], b[:2]), stair["width"] / 2, b[2]
    # The survey lowered one point on the quay, off centre. Cut the full width instead of interpolating
    # a V through the paving. The new returns overlap the end blocks of the stair cheeks by 7 cm.
    across = ax.local(r.at(r.u, 0, 0))[:, 1]
    ends = []
    for side in (1, -1):
        u = float(np.interp(-side * (half + .17), -across, r.u))
        end = ax.local(r.at(u, 0, 0))[0]
        if not length - .25 < end < length + .25:
            raise ValueError("ST-55b: quay no longer meets the water stair")
        bank = ax(length - .55, side * (half + .62), 0)
        crest = float(height(bank[0] + 225, 275 - bank[1])) + .05
        ends.append((u, crest))
        start = .18
        edge = [ax(x, side * (half + .17), 0) for x in (start, end + .04)]
        line = [[v[0] + 225, 275 - v[1], 0, 0] for v in edge]
        wall = Run(line[::-1] if side > 0 else line)
        face(m, wall, lambda _: -1., lambda _: crest - .12, rng, "ashlar", .15, 0, thick=.22)
        coping(m, wall, lambda _: crest, rng, .40, .14, .17, "Stone_Step")
    # The surveyed paving stops short of open water. A full-width sill laps its last course and carries
    # the landing past the turning point. Continue its masonry footing below the bed.
    nose = length + .25
    front = ax(nose - .06, np.array([half + .10, -half - .10]), 0)
    base = float(height(front[:, 0] + 225, 275 - front[:, 1]).min()) - .35
    support = nose - .14
    m.box(ax(support / 2, 0, (base + z - .07) / 2), (support, 2 * half + .16, z - .07 - base), "Stone_Ashlar",
          ax.r, color=(.45, .05, .3, 0))
    head = Run([[v[0] + 225, 275 - v[1], 0, 0] for v in front])
    face(m, head, lambda _: base, lambda _: z - .17, rng, "ashlar", 0, .03, thick=.24)
    bridges.step_run(m, ax, length - .37, nose, z - .009, -half, half, rng, bridges.MAX_RISE, up=False, widths=(.9, 1.4))
    (left, zl), (right, zr) = ends

    def top(u):
        shoulder = np.interp(u, [left - 2., left, right, right + 2.],
                             [r.top(left - 2.), zl, zr, r.top(right + 2.)], left=-np.inf, right=-np.inf)
        return np.maximum(r.top(u), shoulder)

    return [(0., left), (right, r.len)], top


def haul_quay_top(r, u):
    """Bed the quay below the worn head slab, blending back into the coping beyond each cheek."""
    across = abs(haul_axis().local(r.at(u, 0, 0))[..., 1])
    half = HAUL["width"] / 2
    return r.top(u) - .055 * st.smooth(half + 1.8, half + .6, across)


def bedding(m, r, top, start, end, seed):
    """Rammed grit in the joints of the quay stones and banked up behind them, down to the level of the grit between the
    pavers. The paving is cut to its own outline and left a dark wedge there, so the stones looked like thin sheets."""
    back = .07 - .62  # landward edge of the coping laid in quays()
    # (landward offset, depth below the stone): over the face, the joint, then a hand past the landward arris. The pavers lie
    # 17 mm below the stone and their grit 33 mm, so this buries only the pavers' first fingers.
    line = ((.045, .150), (.045, .024), (-.10, .012), (back + .05, .011), (back - .012, .012), (back - .040, .021), (back - .110, .040), (back - .112, .150))
    u = np.linspace(start, end, max(3, int((end - start) / .16)) + 1)
    p, tone, uv = [], [], []
    for k, (o, d) in enumerate(line):
        q = np.stack([u, np.full(len(u), k * .31)], 1)
        n, fine = st.fbm(q, 2.1, seed, 2), st.fbm(q, 11., seed + 1, 2)
        depth = d + (.0018 * n + .0022 * fine) * (0 < k < len(line) - 1)
        p.append(np.stack([r.at(a, o, float(top(a)) - float(e)) for a, e in zip(u, depth)]))
        uv.append(p[-1][:, :2] + [0, .1 if k in (0, len(line) - 1) else 0])  # in plan, as the paved grit is
        tone.append(np.stack([np.clip(.50 + .2 * n, 0, 1), .05 + 0 * u, np.clip(.34 + .40 * n + .2 * fine, 0, 1), 0 * u], 1))
    p, tone, uv = np.array(p), np.array(tone).reshape(-1, 4), np.array(uv).reshape(-1, 2)
    a, b = p.shape[:2]
    idx = np.arange(a * b).reshape(a, b)
    f = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    if np.cross(p[3, 1] - p[3, 0], p[4, 0] - p[3, 0])[2] < 0:
        f = f[:, ::-1]
    m.add(p.reshape(-1, 3), f.tolist(), "Gravel", color=tone, uvs=list(uv[f]))


def _buttresses(m, r, rng, high, hgt):
    """String course and stepped pilaster buttresses of a tall civic quay."""
    zs = 4.3
    coping(m, r, lambda u: zs, rng, .5, .24, .10 + hgt(0, zs), "Stone_Ashlar", lens=(.9, 1.5), color=(.35, .1, .25, 0))
    for u in np.arange(4.5, r.len - 2, 9.4):
        n = np.append(r.left(u), 0)
        t = np.array([-n[1], n[0], 0])
        for z0, z1, w, pr in ((-1, 2.4, 1.5, .62), (2.4, 5.0, 1.3, .44), (5.0, high - 1.1, 1.1, .28)):
            q = [r.at(u, 0, 0) + t * s for s in (-w / 2, w / 2)]
            q = [[p[0] + 225, 275 - p[1], z1, z0] for p in (q if t @ (r.at(u - .1, 0, 0) - r.at(u + .1, 0, 0)) < 0 else q[::-1])]
            fr = Run(q)
            o = pr + hgt(u, (z0 + z1) / 2)
            face(m, fr, lambda k: z0, lambda k: z1 - .14, rng, "ashlar", o, .03, size=(.34, .46))
            rot = np.stack([t, n, st.UP], 1)
            for s in (-1, 1):
                m.box(r.at(u, o / 2 - .12, (z0 + z1) / 2) + t * s * (w / 2 - .02), (.10, o + .28, z1 - z0 - .1), "Stone_Ashlar", rot, .02, (.4, .05, .3, 0), (0, 0, 1))
            m.box(r.at(u, o / 2 - .06, z1 - .07), (w + .12, o + .30, .17), "Stone_Ashlar", rot, .035, (.4, .15, .4, 0))


def _quay_fittings(m, r, rng, spans, mouth, high, hgt):
    """Mooring rings and drain outlets, clear of piers, steps and the slip."""
    # Keep the existing ring and drain stations fixed when the stair splits the stone courses.
    first_ring = 5.15 if mouth else 3.2 + rng.uniform(0, 2)
    first_drain = 8.640323 if mouth else 6.5 + rng.uniform(0, 3)
    for u in np.arange(first_ring, r.len - 1, 8.6 if high < 5 else 15):
        if _clear(r.at(u, 0, 0), 1.0) and any(a <= u <= e for a, e in spans):
            ring(m, r, u, min(float(r.top(u)) - .62, 2.35), hgt(u, 1.6))
    for u in np.arange(first_drain, r.len - 2, 19):
        if _clear(r.at(u, 0, 0), 1.2):
            outlet(m, r, u, max(.75, min(float(r.top(u)) - 1.15, 2.6)), hgt(u, 1.4) + .02)


def _fenders(m, r, rng, top):
    """Fender piles, some with a turn of rope."""
    for u in np.arange(1.5, r.len, 3.6):
        p = r.at(u, .34 + .05 * 2, 0)
        if _clear(p, .9):
            pile(m, p, -1.6, float(top(u)) + rng.uniform(.25, .75), .17, rng, .015, rope_at=1.35 if rng.random() < .25 else None)


def _quay_hulls(m, r, foot, top, batter, start, end):
    """Collision in lengths of six metres."""
    for a in np.arange(start, end, 6.0):
        e = min(a + 6, end)
        pts = [r.at(u, o, z) for u in (a, e) for o, z in ((.05 + batter * 3, float(foot(u))), (.05, float(top(u))), (-.6, float(foot(u))), (-.6, float(top(u))))]
        m.hull_points(pts)


def quays(c, height):
    names = []
    for b in c["banks"]:
        if b["kind"] not in ("quay", "landing"):
            continue
        runs = Run(b["line"]).straight(bend=24, longest=55)
        for i, r in enumerate(runs):
            if r.len < .4:
                continue
            m = Mesh(f"SM_Quay_{b['id'].replace('-', '')}_{i:02d}")
            rng = np.random.default_rng(i * 17 + len(b["line"]))
            top = lambda u, r=r: r.top(u)  # noqa: E731
            foot = lambda u, r=r: np.maximum(r.foot(u) - .2, -1.0)  # noqa: E731
            high = float(r.a[:, 2].max())
            style = "rubble" if b["id"] == "BK-12" else "ashlar"
            batter = .055
            if b["kind"] == "landing":
                continue
            spans = [(0., r.len)]
            mouth = b["id"] == "BK-11" and i == 4
            if mouth:
                spans, top = water_stair_mouth(m, c, r, height, rng)
            elif b["id"] == "BK-11" and i == 9:
                top = lambda u: haul_quay_top(r, u)  # noqa: E731
            for start, end in spans:
                ext = (.25 if start == 0 else 0, .25 if end == r.len else 0)
                face(m, r, foot, lambda u: top(u) - .20, rng, style, 0, batter, size=(.30, .44) if style == "ashlar" else .52,
                     color=(.3, .05, .12, 0), detail=high < 5, thick=.55, ext=ext, u0=start, u1=end)
                coping(m, r, top, rng, .62, .20, .07, "Stone_Step" if high < 5 else "Stone_Ashlar", lens=(.9, 1.7),
                       color=(.28, .42, .12, 0), u0=start, u1=end)
            hgt = lambda u, z: batter * max(0.0, high - z)  # noqa: E731
            if high > 6.5 and style == "ashlar":  # tall civic quay: string course and pilaster buttresses
                _buttresses(m, r, rng, high, hgt)
            _quay_fittings(m, r, rng, spans, mouth, high, hgt)
            if b["id"] == "BK-11" and high < 2.6:  # fender piles where hulls work the west face
                _fenders(m, r, rng, top)
            for start, end in spans:
                if b["id"] == "BK-11" and high < 2.6:  # the working wharf, paved right up to the stones
                    bedding(m, r, top, start, end, 340 + i)
                _quay_hulls(m, r, foot, top, batter, start, end)
            st.tint(m, 0, weather(True, .35, 61 + i))
            save(m.name, "Quays", m, collision="complex")
            names.append(m.name)
    return names


def _clear(p, r):
    """Keep piles off the haul steps, the slip and the piers."""
    e, s = p[0] + 225, 275 - p[1]
    if math.dist((e, s), HAUL["at"]) < HAUL["width"] / 2 + 1.2 or math.dist((e, s), SLIP["at"]) < 4.5:
        return False
    for a, b, w in PIER_LINES:
        d = np.subtract(b, a)
        t = np.clip(np.dot((e - a[0], s - a[1]), d) / (d @ d), 0, 1)
        if math.dist((e, s), np.add(a, t * d)) < w / 2 + r - .3:
            return False
    return True


PIER_LINES: list = []


def haul_axis():
    d = np.array([51.4 - 53.6, 296.6 - 289.4])
    d /= np.linalg.norm(d)
    n = np.array([-d[1], d[0]])  # toward the water, plan axes
    if n[0] > 0:
        n = -n
    return Axis(*(np.array(HAUL["at"]) - n * .5), *n)


def haul_steps(height):
    """Keep both the wharf edge and the submerged toe fixed as carriers descend to the water."""
    m = Mesh("SM_HaulSteps")
    rng = np.random.default_rng(291)
    ax = haul_axis()
    w, z, count = HAUL["width"] / 2, HAUL["top"], HAUL["risers"]
    rise = bridges.checked_rise(z, HAUL["bottom"], count, "Wharf haul steps")
    go = HAUL["run"] / count
    toe = ax(.5 + HAUL["run"], np.linspace(-w, w, 17), 0)
    footing = float(height(toe[:, 0] + 225, 275 - toe[:, 1]).min()) - .35
    for i in range(count):
        z1 = z - rise * (i + 1)
        bridges.step_run(m, ax, .5 + go * i, .5 + go * (i + 1), z1, -w, w, rng, rise, up=False, widths=(1., 2.1))
        m.box(ax(.5 + go * (i + .5), 0, (z1 - .07 + footing) / 2), (go, 2 * w, z1 - .07 - footing),
              "Mud_Tidal", ax.r, color=(.8, 0, .5, 0))
    bridges.step_run(m, ax, -.05, .5, z, -w, w, rng, rise, up=False, widths=(1., 2.1))
    v = np.vstack(m.v)
    m.v, m.c = [bridges.dish(ax, 1.5, .009)(v)], [np.vstack(m.c)]
    for side in (1, -1):  # flank walls and head posts
        a, b = ax(.2, side * (w + .22), 0), ax(5.6, side * (w + .22), 0)
        p = [[a[0] + 225, 275 - a[1]], [b[0] + 225, 275 - b[1]]]
        top = lambda u: 2.02 - np.clip((np.asarray(u) - .9) * .55, 0, 1.75)  # noqa: E731
        for o, q in ((.2, p if side < 0 else p[::-1]), (.2, p[::-1] if side < 0 else p)):
            r = Run([[*q[0], 0, 0], [*q[1], 0, 0]])
            tt = top if q is p or q == p else (lambda u, L=r.len: top(L - u))
            face(m, r, lambda u: -1.6, lambda u: float(tt(u)) - .12, rng, "ashlar", o, .02, size=(.3, .4))
        r = Run([[*p[0], 0, 0], [*p[1], 0, 0]])
        # The heavy wharf caps retain their original deeper breaks and collision.
        coping(m, r, top, rng, .50, .16, .25, "Stone_Step", color=(.4, .3, .4, 0), big=(.02, .06))
        for x, zt in ((.2, 2.0), (5.2, .5)):
            pile(m, ax(x, side * (w + .62), 0), -2.0, zt + .85, .16, rng, rope_at=zt + .45)
    st.tint(m, 0, weather(True, .3, 71))
    path = np.array([ax(x, 0, 0)[:2] for x in (-.3, HAUL["run"] + 1.)]) * [1, -1] + frame.CENTRE
    patina.finish(m, frame.load_city(), (path, w, False))
    save(m.name, "Quays", m, collision="complex")
    return m.name


def slip(height):
    """Repair-yard slip: greased ways, a cobbled hard, winch and a cradle for the boat that sits on it."""
    m = Mesh("SM_BoatSlip")
    rng = np.random.default_rng(322)
    d = np.array([83.2 - 80.7, 323.6 - 320.7])
    d /= np.linalg.norm(d)
    n = np.array([-d[1], d[0]])
    if n[1] < 0:
        n = -n
    ax = Axis(*(np.array(SLIP["at"]) - n * 2.2), *n)  # x runs down to the water
    top = 2.33
    zr = lambda x: top - np.clip(np.asarray(x, float) - .6, 0, 20) * .295  # noqa: E731
    w, L = SLIP["width"] / 2, 11.0
    outs = []
    for q in st.voronoi_cells(L, 2 * w, .34, rng, 1.2, .32):
        q = st.shrink(q, .012)
        if len(q) >= 3:
            q = st.resample(q, 10)
            outs.append(ax(q[:, 0], q[:, 1] - w, zr(q[:, 0]) + rng.uniform(-.012, .012)))
    st.blocks(m, st.soften(np.array(outs), .35), depth=.16, mat="Stone_Rubble", profile=((0, .02), (.022, .001)), dome=.012, rough=.012, color=(.4, .1, .25, 0), seed=5)
    m.add(ax(np.array([0, L, L, 0]), np.array([-w, -w, w, w]), zr(np.array([0, L, L, 0])) - .05), [(0, 1, 2, 3)], "Mud_Tidal", color=(.8, 0, .4, 0))
    for y in (-.85, .85):
        x = .3
        while x < L - .3:
            k = min(rng.uniform(2.4, 3.6), L - .2 - x)
            m.beam(ax(x, y, float(zr(x)) + .11), ax(x + k - .02, y, float(zr(x + k)) + .11), .24, .20, "Timber_Worn", .015, (.45, .5, .05, 0))
            x += k
    for x in np.arange(.8, L, 1.25):
        m.beam(ax(x, -1.35, float(zr(x)) + .03), ax(x, 1.35, float(zr(x)) + .03), .18, .14, "Timber_Dark", .012, (.5, .1, .2, 0))
    for side in (1, -1):
        a, b = ax(-.3, side * (w + .2), 0), ax(L - .6, side * (w + .2), 0)
        p = [[a[0] + 225, 275 - a[1]], [b[0] + 225, 275 - b[1]]]
        t = lambda u: float(zr(np.asarray(u) - .3)) + .28  # noqa: E731
        for q in (p, p[::-1]):
            r = Run([[*q[0], 0, 0], [*q[1], 0, 0]])
            tt = t if q is p else (lambda u, K=r.len: t(K - u))
            face(m, r, lambda u: -1.8, lambda u: tt(u) - .1, rng, "ashlar", .18, .02, size=(.28, .38))
        coping(m, Run([[*p[0], 0, 0], [*p[1], 0, 0]]), t, rng, .46, .14, .23, "Stone_Step", color=(.4, .25, .35, 0))
    # windlass at the head
    for y in (-.9, .9):
        m.box(ax(-1.7, y, top + .55), (.22, .2, 1.3), "Timber_Dark", ax.r, .015, (.25, .3, 0, 0), (0, 0, 1))
        m.beam(ax(-1.7, y, top + .75), ax(-2.55, y, top + .02), .14, .14, "Timber_Dark", .01, (.3, .1, .05, 0))
    m.cylinder(ax(-1.7, -1.25, top + .92), ax(-1.7, 1.25, top + .92), .14, .14, 12, "Timber_Worn", color=(.2, .55, 0, 0))
    for y in (-1.12, 1.12):
        for a in (.35, 1.92):
            q = ax.r @ np.array([math.cos(a), 0, math.sin(a)])
            m.cylinder(ax(-1.7, y, top + .92) - q * .62, ax(-1.7, y, top + .92) + q * .62, .024, .024, 7, "Timber_Worn", color=(.1, .7, 0, 0))
    a = np.linspace(0, 2 * math.pi * 6, 80)
    rope(m, ax(-1.7 + .163 * np.cos(a), -.55 + a * .029, top + .92 + .163 * np.sin(a)), .024)
    rope(m, sag(ax(-1.55, .5, top + 1.0), ax(1.0, .1, float(zr(1.0)) + .75), .12), .024)
    # cradle: two bolsters with chocks under the hull, set for a skiff at x = 4
    for x in (2.6, 5.2):
        z = float(zr(x)) + .30
        m.beam(ax(x, -1.25, z), ax(x, 1.25, z), .20, .22, "Timber_Dark", .015, (.3, .2, .05, 0))
        for s in (-1, 1):
            m.beam(ax(x, s * .95, z + .05), ax(x, s * .72, z + .62), .15, .12, "Timber_Dark", .012, (.3, .25, .05, 0))
            m.box(ax(x, s * .62, z + .40), (.24, .16, .32), "Rope", ax.r, .03, (.4, .2, .05, 0))
    st.tint(m, 0, weather(True, .2, 77))
    save(m.name, "Quays", m, collision="complex")
    x = 3.95
    p = ax(x, 0, float(zr(x)) + .30 + .52)
    pitch = -math.degrees(math.atan(.295))
    return m.name, [p[0] + 225, 275 - p[1], p[2], ax.yaw, pitch]


def _driven_to(p):
    """Depth to which a pile of this pier is driven."""
    from tools.shuangjin.survey import ground

    def driven_to(at, depth):
        # The water stairs project past the bank. Their outer piles must reach the sloping channel bed.
        if p["id"] in ("East quay pier", "Teahouse landing"):
            return min(depth, ground.subgrade(at[0] + 225, 275 - at[1]) - .5)
        return depth
    return driven_to


def _pier_stair(m, p, pts, risers, rng, driven_to):
    """The flight from the bank to the level stage, on sloping stringers between hand rails."""
    a, b, e = pts
    ax = Axis(a[0], a[1], *(b[:2] - a[:2]))
    w = 1.6
    go = float(np.linalg.norm(b[:2] - a[:2])) / risers
    rise = bridges.checked_rise(a[2], b[2], risers, p["id"])
    if a[2] <= b[2] or abs(go - p["going"]) > .001:
        raise ValueError(f"{p['id']}: pier stair does not meet the level stage")
    # Carry the public way across the curved coping before descending beyond the masonry.
    for k in range(6):
        x = -.25 * (k + .5)
        top = a[2] + min(.06, .025 * k)
        m.beam(ax(x, -w, top - .05), ax(x, w, top - .05), .246, .10, "Timber_Worn", .006, (.25, .5, .05, 0))
    for s in (-1, 0, 1):
        m.beam(ax(-1.5, s * (w - .1), a[2] - .16), ax(-.01, s * (w - .1), a[2] - .23),
               .14, .29, "Timber_Dark", .012, (.35, .05, .1, 0))
    m.beam(ax(.1, -w - .16, a[2] - .51), ax(.1, w + .16, a[2] - .51), .24, .29,
           "Timber_Dark", .012, (.35, .05, .1, 0))
    for k in range(risers):
        z = a[2] - rise * (k + 1)
        for s in (-1, 0, 1):  # level timber saddles bear both boards on each sloping stringer
            m.box(ax(go * (k + .5), s * (w - .1), z - .157), (go - .022, .14, .18),
                  "Timber_Dark", ax.r, .005, (.35, .05, .1, 0))
        for q in (0, 1):
            m.beam(ax(go * (k + .25 + .5 * q), -w, z - .035), ax(go * (k + .25 + .5 * q), w, z - .035), go * .5 - .008, .07, "Timber_Worn", .008, (.25 + rng.uniform(-.1, .1), .5, .05, 0))
    for s in (-1, 0, 1):
        m.beam(ax(0, s * (w - .1), a[2] - .44), ax(go * risers, s * (w - .1), b[2] - .44), .14, .32, "Timber_Dark", .012, (.35, .05, .1, 0))
    for s in (-1, 1):
        for x in (0.1, go * risers):
            z = a[2] + (b[2] - a[2]) * x / (go * risers)
            at = ax(x, s * (w + .16), 0)
            pile(m, at, driven_to(at, -1.8), z + 1.02, .12, rng, 0)
        m.beam(ax(0.1, s * (w + .16), a[2] + .86), ax(go * risers, s * (w + .16), b[2] + .86), .09, .11, "Timber_Worn", .02, (.15, .6, 0, 0))


def _pier_guard(m, ax, L, w, z):
    """Rails round a high stage, strutted back to the masonry."""
    for s in ((-w - .02, 0, L), (w + .02, 0, L)):
        for h in (.55, 1.0):
            m.beam(ax(0, s[0], z + h), ax(L, s[0], z + h), .09, .10, "Timber_Worn", .015, (.15, .5, 0, 0))
    for y in np.linspace(-w, w, 4):
        m.box(ax(L - .06, y, z + .5), (.13, .13, 1.1), "Timber_Dark", ax.r, .012, (.2, .3, 0, 0), (0, 0, 1))
    for h in (.55, 1.0):
        m.beam(ax(L - .06, -w, z + h), ax(L - .06, w, z + h), .09, .10, "Timber_Worn", .015, (.15, .55, 0, 0))
    for s in (-1, 1):  # corbelled struts back to the masonry
        m.beam(ax(.0, s * (w - .3), z - 1.9), ax(L - .4, s * (w - .3), z - .45), .20, .22, "Timber_Dark", .015, (.4, 0, .1, .3))


def _pier_ladder(m, ax, L, w, z):
    """Ladder down to the water and a coil someone left."""
    lx = L * .72
    for s in (-.2, .2):
        m.beam(ax(lx + s, w + .20, z + .55), ax(lx + s, w + .26, -1.0), .06, .08, "Timber_Worn", .008, (.3, .3, .1, 0))
    for h in np.arange(-.7, z + .4, .29):
        m.cylinder(ax(lx - .2, w + .23, h), ax(lx + .2, w + .23, h), .022, .022, 7, "Timber_Worn", color=(.3, .6, .05, 0))
    c = ax(L * .55, -w * .5, z)
    for k in range(3):
        t = np.linspace(0, 2 * math.pi, 26)
        rr = .30 - .02 * k + .02 * np.sin(t * 3 + k)
        rope(m, np.stack([c[0] + rr * np.cos(t), c[1] + rr * np.sin(t), np.full(26, c[2] + .022 + .038 * k)], 1), .02)


def pier(p, i):
    """Timber finger pier: paired piles, cap beams, stringers, loose worn planking, fender rail, ladder."""
    driven_to = _driven_to(p)
    m = Mesh(f"SM_Pier_{p['id'].replace(' ', '')}")
    rng = np.random.default_rng(100 + i)
    pts = np.array(p["line"], float)
    risers = p.get("risers", 0)
    if risers:  # a stair run first, then the level stage
        _pier_stair(m, p, pts, risers, rng, driven_to)
        pts = pts[1:]
    a, b = pts[0], pts[-1]
    ax = Axis(a[0], a[1], *(b[:2] - a[:2]))
    L = float(np.linalg.norm(b[:2] - a[:2]))
    z, w = a[2], p["width"] / 2
    x0 = TEA_JOIN if p["id"] == "Teahouse landing" else (0.0 if risers else -.9)
    guard = p.get("guard")
    planks(m, ax, x0, L, -w, w, z, rng, (.19, .30), .075, "Timber_Worn", wear=lambda x, y: .45 * np.exp(-(y / (w * .45)) ** 2), overhang=.10, color=(.24, .12, .06, 0))
    for y in (-w + .25, 0, w - .25):
        m.beam(ax(x0, y, z - .19), ax(L + .1, y, z - .19), .18, .22, "Timber_Dark", .015, (.35, .05, .15, .3))
    n = max(1, round(L / 3.4))
    for k in range(n + 1):
        x = min(L - .25, max(x0 + .20, .35 if not risers else .2, k * L / n))
        m.beam(ax(x, -w - .22, z - .42), ax(x, w + .22, z - .42), .24, .26, "Timber_Dark", .018, (.4, .08, .2, .3))
        for s in (-1, 1):
            tall = rng.uniform(.55, 1.0) if k and (k % 2 == 0 or k == n) else -.08
            hi = z + tall
            at = ax(x, s * (w + .10), 0)
            pile(m, at, driven_to(at, -3.4 if z < 5 else z - 2.6), hi, .165, rng, .012, rope_at=z + .38 if tall > 0 and rng.random() < .45 else None)
        if n > 1 and z < 5:  # cross ties under the deck
            m.beam(ax(x, -w - .1, z - .65), ax(x, w + .1, .15), .09, .14, "Timber_Dark", .01, (.5, 0, .3, 0))
    for s in (-1, 1):
        m.beam(ax(x0 + .3, s * (w + .02), z + .055), ax(L - .1, s * (w + .02), z + .055), .13, .13, "Timber_Worn", .02, (.2, .5, .06, 0))
    if guard:
        _pier_guard(m, ax, L, w, z)
    elif z < 5:
        _pier_ladder(m, ax, L, w, z)
    st.tint(m, 0, weather(True, .15, 81 + i, grime=.15))
    m.hull_points([ax(x, y, h) for x in (x0, L) for y in (-w - .05, w + .05) for h in (z - .5, z)])
    save(m.name, "Quays", m, collision="complex")
    return m.name


def boat_stair_head(c, height):
    """The teahouse landing: a stone platform at +0.8 under the last flight, with a masonry plinth and a hand chain."""
    m = Mesh("SM_TeahouseLanding")
    rng = np.random.default_rng(208)
    start, end = next(p["line"] for p in c["piers"] if p["id"] == "Teahouse landing")
    foot = [f for f in c["stairs"] if f["street"] == "ST-47"][-1]["to"]
    ax = Axis(*start[:2], *np.subtract(end[:2], start[:2]))
    if np.linalg.norm(ax.local(P(*foot)) - [.2, 0., .8]) > .001:
        raise ValueError("Teahouse landing: stone platform no longer meets the water stair")
    m.box(ax(-.62, 0, -1.62), (1.94, 4.65, 4.70), "Stone_Ashlar", ax.r, color=(.65, .05, .2, 0))
    pts = [[(-1.6, 2.4), (.35, 2.4)], [(.35, 2.4), (.35, -2.4)], [(.35, -2.4), (-1.6, -2.4)]]
    for a, b in pts:
        p, q = ax(*a, 0), ax(*b, 0)
        r = Run([[p[0] + 225, 275 - p[1], 0, 0], [q[0] + 225, 275 - q[1], 0, 0]])
        mid = (p + q) / 2
        if np.append(r.left(0), 0) @ (mid - ax(-.8, 0, 0)) < 0:
            r = Run([[q[0] + 225, 275 - q[1], 0, 0], [p[0] + 225, 275 - p[1], 0, 0]])
        face(m, r, lambda u: -1.6, lambda u: .62, rng, "ashlar", 0, .05, size=(.3, .42))
        coping(m, r, lambda u: .8, rng, .6, .18, .06, "Stone_Step", color=(.35, .35, .25, 0))
    bridges.pave(m, ax, -1.6, -.2, -1.85, 1.85, .8, rng, "Stone_Step")
    for s in (-1, 1):
        for x in (-1.3, .1):
            m.box(ax(x, s * 2.05, 1.25), (.24, .24, 1.15), "Stone_Ashlar", ax.r, .025, (.45, .25, .3, 0), (0, 0, 1))
            m.box(ax(x, s * 2.05, 1.87), (.29, .29, .13), "Stone_Ashlar", ax.r, .04, (.35, .35, .3, 0))
        rope(m, sag(ax(-1.3, s * 2.05, 1.6), ax(.1, s * 2.05, 1.6), .16, 12), .022, strands=3)
    st.tint(m, 0, weather(True, .35, 88))
    m.hull_points([ax(x, y, z) for x in (-1.6, .4) for y in (-2.4, 2.4) for z in (-1.5, .8)])
    save(m.name, "Quays", m, collision="complex")
    return m.name


def footings(c, g):
    """Rock-and-masonry toe of the east bank: battered rubble bastions between natural rock, each with a ledge."""
    names = []
    rows_ = {b["id"]: b for b in c["banks"]}
    spans = [("BK-02", 366, 352, 4.6), ("BK-02", 340, 326, 5.2), ("BK-02", 314, 300, 5.6), ("BK-02", 288, 276, 6.0), ("BK-03", 236, 218, 5.0), ("BK-05", 200, 188, 4.8), ("BK-05", 178, 170, 4.4)]
    for k, (bid, s0, s1, top) in enumerate(spans):
        line = [p for p in rows_[bid]["line"] if min(s0, s1) <= p[1] <= max(s0, s1) and p[0] > 160]
        if len(line) < 2:
            continue
        m = Mesh(f"SM_BankFooting_{k + 1:02d}")
        rng = np.random.default_rng(900 + k)
        r = Run([[p[0], p[1], top, -1.4] for p in line])
        L = r.len
        # top falls away at both ends so the wall dies into rock
        t = lambda u: top - 2.6 * (1 - st.smooth(0, 2.4, u)) - 2.2 * (1 - st.smooth(0, 2.8, L - np.asarray(u))) + .35 * np.floor(np.asarray(u) / 3.1 % 2)  # noqa: E731,B023
        for q in r.straight(bend=35, longest=30):
            off = float(np.linalg.norm(q.a[0, :2] - r.a[0, :2]))
            uo = float(r.u[int(np.argmin(np.linalg.norm(r.a[:, :2] - q.a[0, :2], axis=1)))])
            tt = lambda u, uo=uo: float(t(u + uo))  # noqa: E731
            face(m, q, lambda u: -1.4, lambda u: tt(u) - .12, rng, "rubble", -.6, .16, size=.62, color=(.32, .04, .25, 0))
            coping(m, q, tt, rng, 1.0, .2, -.52, "Stone_Rubble", color=(.3, .15, .4, 0))
            us = np.linspace(0, q.len, max(2, int(q.len / .7)))
            rows3 = np.array([[q.at(u, -1.4 - o, tt(u) - .08 + .25 * o * .3 + .05 * float(st.noise(np.array([u, o]), 1.2, k))) for u in us] for o in (0, .9, 1.9, 3.0)])
            m.grid(rows3[::-1], "Earth", (.5, 0, .7, 0))
        st.tint(m, 0, weather(True, .55, 93 + k))
        save(m.name, "Quays", m, collision="complex")
        names.append(m.name)
    return names


def guards(c, height):
    """Stone guard round the tidal inlet and along the open pinch of the bank walk."""
    m = Mesh("SM_InletGuard")
    rng = np.random.default_rng(245)
    inlet = [p for p in next(b for b in c["banks"] if b["id"] == "BK-12")["line"]]
    pts = [p for p in inlet]
    gap = lambda e, s: math.dist((e, s), (261.0, 243)) < 1.9 or (abs(e - 277.6) < .9 and 249.6 < s < 252.4) or (e > 270.5 and s > 252.0 and e < 277.2)  # noqa: E731
    seg = []
    for p, q in zip(pts, pts[1:]):
        r = Run([[p[0], p[1], p[2], 0], [q[0], q[1], q[2], 0]])
        if r.len < .8 or gap((p[0] + q[0]) / 2, (p[1] + q[1]) / 2):
            continue
        guard_rail(m, r, r.top, rng, 0, r.len, "stone")
        seg.append(r)
    a, b = np.array([226.9, 336.6]), np.array([245.3, 309.2])  # open sky between the two pinches
    r = Run([[*a, height(*(a + (.6, .4))), 0], [*b, height(*(b + (.6, .4))), 0]])
    n = 11
    for k in range(n):
        u0, u1 = r.len * k / n, r.len * (k + 1) / n
        if k in (3, 8):  # an open slot for hauling, closed with rope
            z = float(r.top(u0))
            rope(m, sag(r.at(u0, -.16, z + .75), r.at(u1, -.16, z + .75), .15, 12), .024, strands=3)
            continue
        guard_rail(m, r, r.top, rng, u0, u1, "stone")
    # base course under the walk's edge guard
    coping(m, r, lambda u: float(r.top(u)) + .05, rng, .5, .35, .10, "Stone_Ashlar", lens=(.8, 1.5))
    for q in seg + [r]:
        m.hull_points([q.at(u, o, float(q.top(u)) + z) for u in (0, q.len) for o in (-.05, -.28) for z in (0, .85)])
    st.tint(m, 0, weather(False, .25, 97, grime=.15))
    save(m.name, "Quays", m, collision="hulls")
    return [m.name]


def berth_rows(make):
    """Moorings beside the piers. The skiff channel stays clear of every hull and line."""
    out = []

    def side(id_, mesh, a, b, t, off, water, flip=False, h=1.55):
        """Hull parallel to a pier a->b at fraction t, `off` metres to the south (positive) or north."""
        a, b = np.array(a, float), np.array(b, float)
        d = (b - a) / np.linalg.norm(b - a)
        n = np.array([-d[1], d[0]])
        if n[1] < 0:
            n = -n
        c = a + (b - a) * t + n * off
        edge = np.sign(off) * 2.15
        half = {"SM_Skiff": 3.4, "SM_Lighter": 5.6, "SM_Ferry": 4.8, "SM_Junk": 10.5}[mesh]
        fwd = d if not flip else -d
        yaw = math.degrees(math.atan2(fwd[1], fwd[0]))
        base = a + (b - a) * t + n * edge
        sa, sb = base + fwd * half, base - fwd * half
        L = np.linalg.norm(b - a)
        clampd = lambda p: a + d * np.clip((p - a) @ d, .4, L - .3) + n * edge  # noqa: E731
        left = np.array([fwd[1], -fwd[0]])
        out.append(make(id_, mesh, c[0], c[1], yaw, water, (*clampd(sa), h), (*clampd(sb), h), port=(base - c) @ left > 0))

    side("BERTH-01", "SM_Junk", (63, 279), (25, 285), .74, 5.55, 2, h=2.2)
    side("BERTH-02", "SM_Lighter", (42, 237), (8, 231), .30, 4.25, 1, h=2.2)
    side("BERTH-03", "SM_Ferry", (49, 220), (15, 209), .52, -3.85, 1, h=2.2)
    side("BERTH-04", "SM_Skiff", (55, 300), (26, 310), .42, 3.35, 1, h=2.2)
    lines = {p["id"]: np.array(p["line"], float)[-2:, :2] for p in frame.load_city()["piers"]}
    side("BERTH-05", "SM_Skiff", *lines["Teahouse landing"], .52, 3.25, 0, flip=True, h=1.2)
    side("BERTH-06", "SM_Skiff", *lines["East quay pier"], .45, -3.25, 0, h=2.0)
    side("BERTH-07", "SM_Lighter", (49, 220), (15, 209), .74, 4.3, 1, flip=True, h=2.2)
    # one at the foot of the arch, tied to the mainland ledge
    p = bridges.SOUTH(np.array(13.2), np.array(7.25), np.array(0.0))
    q0, q1 = bridges.SOUTH(np.array(17.0), np.array(6.4), np.array(.9)), bridges.SOUTH(np.array(11.6), np.array(5.0), np.array(.9))
    out.append(make("BERTH-08", "SM_Skiff", p[0] + 225, 275 - p[1], bridges.SOUTH.yaw - 9, 0, (q0[0] + 225, 275 - q0[1], .9), (q1[0] + 225, 275 - q1[1], .9), port=False))
    return out


def build():
    from tools.shuangjin.survey import ground
    c = frame.load_city()
    for p in c["piers"]:
        PIER_LINES.append((p["line"][0][:2], p["line"][-1][:2], p["width"]))
    names = quays(c, ground.height)
    names.append(haul_steps(ground.height))
    s, cradle = slip(ground.height)
    names.append(s)
    names += [pier(p, i) for i, p in enumerate(c["piers"])]
    names.append(boat_stair_head(c, ground.height))
    names += footings(c, ground)
    names += guards(c, ground.height)
    frame.write_json(CACHE / "banks.json", {"names": names, "cradle": [round(float(v), 3) for v in cradle], "drains": [[round(float(v), 3) for v in d] for d in DRAINS]})


def _state():
    f = CACHE / "banks.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {"names": [], "drains": [], "cradle": None}


def rows():
    s = _state()
    out = [city_row(n) for n in s["names"]]
    if s["cradle"]:
        e, so, h, yaw, pitch = s["cradle"]
        out.append(row("SM_Skiff", e, so, h, yaw, pitch=round(pitch, 2), owner="Repair yard"))
    return out


def effects():
    s = _state()
    return [{"kind": "Drain", "at": [round(v, 1) for v in frame.ue(*d)], "owner": "Quay"} for d in s["drains"]] + \
           [{"kind": "Splash", "at": [round(v, 1) for v in frame.ue(d[0], d[1], .05)], "extent": 60, "owner": "Quay"} for d in s["drains"][::2]]
