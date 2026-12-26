"""Vessels. Origin amidships on the design waterline, bow toward +x."""
from __future__ import annotations

from tools.shuangjin.infra.kit import *  # noqa: F401,F403


class Hull:
    """Flat-floored plank hull with square ends, lofted from a few numbers."""

    def __init__(self, length, beam, draft, free, bow_rise, stern_rise, bow_w=.42, stern_w=.62, floor=.7, rocker=.9, power=2.4):
        self.L, self.B, self.draft, self.free = length, beam, draft, free
        self.br, self.sr, self.bw, self.sw, self.floor, self.rock, self.pw = bow_rise, stern_rise, bow_w, stern_w, floor, rocker, power

    def half(self, t):
        e = np.where(t > 0, self.bw, self.sw)
        return self.B / 2 * (1 - (1 - e) * np.abs(t) ** self.pw)

    def sheer(self, t):
        return self.free + np.where(t > 0, self.br * np.abs(t) ** 2.3, self.sr * np.abs(t) ** 2.1)

    def keel(self, t):
        k = np.where(t > 0, self.rock, self.rock * .75)
        return -self.draft + (self.draft + .12) * k * np.abs(t) ** 3.2

    def x(self, t):
        return t * self.L / 2

    def pt(self, t, q, inset=0.0):
        """q 0 centre of the bottom, .4 the chine, 1 the sheer. Returns (x, half breadth, z)."""
        t, q = np.broadcast_arrays(np.asarray(t, float), np.asarray(q, float))
        h, z0, z1 = self.half(t), self.keel(t), self.sheer(t)
        bot = h * self.floor
        s = np.clip((q - .4) / .6, 0, 1)
        y = np.where(q < .4, bot * q / .4, bot + (h - bot) * (1 - (1 - s) ** 1.8))
        z = np.where(q < .4, z0, z0 + (z1 - z0) * s ** 1.12)
        overhang = np.where(t > .82, (t - .82) * .9 * s * self.L * .06 / .18 * .5, 0)
        return np.stack([self.x(t) + overhang, y - inset * (q >= .4) * 1.0, z + inset * (q < .4) * 1.0], -1)

    def build(self, m, strakes=6, thick=.05, mat="Timber_Dark", inner="Timber_Worn", rail=(.12, .09), rail_mat="Timber_Worn"):
        ts = np.concatenate([np.linspace(-1, 1, 33)])
        qs = [0, .2, .4] + list(np.linspace(.4, 1, strakes + 1)[1:])
        rng = np.random.default_rng(int(self.L * 100))
        for side in (1, -1):
            for k, (a, b) in enumerate(zip(qs, qs[1:])):
                lap = .0 if b <= .4 else .013
                rows = []
                for q, off in ((a, lap), (a + (b - a) * .5, lap * .5), (b, 0.0)):
                    p = self.pt(ts, q)
                    p[:, 1] = (p[:, 1] + off) * side
                    rows.append(p)
                if lap:  # the plank's lower edge
                    p = self.pt(ts, a)
                    p[:, 1] *= side
                    rows.insert(0, p)
                g = np.array(rows).transpose(1, 0, 2)
                tone = .18 + rng.uniform(-.08, .1)
                m.grid(g if side > 0 else g[:, ::-1], mat, (tone, .1, 0, 0))
                p2 = np.array([self.pt(ts, q, thick) * (1, side, 1) for q in (a, b)]).transpose(1, 0, 2)
                m.grid(p2 if side < 0 else p2[:, ::-1], inner, (tone + .15, .12, .05, .15))
            top = self.pt(ts, 1.0) * (1, side, 1)
            w, h = rail
            m.sweep([(-w / 2, -h * .7), (w / 2, -h * .7), (w / 2, h * .2), (w * .3, h * .3), (-w * .3, h * .3), (-w / 2, h * .2)], top, rail_mat, color=(.15, .4, 0, 0))
            m.sweep([(-.025, -.04), (.025, -.04), (.025, .04), (-.025, .04)], self.pt(ts, .8) * (1, side, 1) + (0, side * .03, 0), rail_mat, color=(.2, .3, 0, 0))
        for t in (-1, 1):  # transoms, two or three broad boards
            q = np.array([0, .4, .55, .7, .85, 1.0])
            p = self.pt(np.full(6, t), q)
            for a, b in zip(p[1:], p[2:]):
                for d, inn in ((0, 0), (-t * thick, 1)):
                    v = np.array([[a[0] + d, -a[1], a[2]], [a[0] + d, a[1], a[2]], [b[0] + d, b[1], b[2]], [b[0] + d, -b[1], b[2]]])
                    flip = (t > 0) ^ bool(inn)
                    m.add(v, [(0, 1, 2, 3)] if flip else [(3, 2, 1, 0)], mat, color=(.25 + rng.uniform(-.08, .08), .12, .05, 0), grain=(0, 1, 0))
            c = p[-1]
            m.beam((c[0], -c[1] - .1, c[2]), (c[0], c[1] + .1, c[2]), rail[0] * 1.3, rail[1] * 1.5, rail_mat, .012, (.15, .4, 0, 0))
        st.tint(m, 0, self.stain)

    @staticmethod
    def stain(p, c):
        n = st.fbm(p, 1.6, 4)
        c = c.copy()
        wet = 1 - st.smooth(.02, .22, p[:, 2] + .06 * n)
        c[:, 0] += .5 * wet
        c[:, 2] += .55 * wet * st.smooth(-.3, .4, n)
        c[:, 0] += .15 * st.smooth(.1, .6, n)
        return c

    def deck(self, m, t0, t1, below, rng, mat="Timber_Worn", wear=.35):
        """Cross-planked deck `below` the sheer."""
        x, end = self.x(t0), self.x(t1)
        while x < end - .05:
            w = min(rng.uniform(.16, .26), end - x)
            t = (x + w / 2) / (self.L / 2)
            z = float(self.sheer(np.asarray(t))) - below
            h = float(self.half(np.asarray(t))) - .05
            s = (float(self.sheer(np.asarray(t + .02))) - float(self.sheer(np.asarray(t - .02)))) / (.02 * self.L)
            m.beam((x + w / 2, -h, z - .02), (x + w / 2, h, z - .02), w - .008, .04, mat, .005, (.2 + rng.uniform(-.1, .1), wear, .03, 0), (-s, 0, 1))
            x += w

    def bilge(self, m, z=.05):
        """Watertight floor above the waterline, so the sea never shows inside an open boat."""
        ts = np.linspace(-.99, .99, 24)
        h = self.half(ts) - .015
        g = np.array([[(self.x(t), y * k, z) for k in (-1, 0, 1)] for t, y in zip(ts, h)])
        m.grid(g, "Timber_Dark", (.75, 0, .1, .3))

    def thwart(self, m, t, below, w=.24, thick=.05):
        z, h = float(self.sheer(np.asarray(t))) - below, float(self.half(np.asarray(t))) - .03
        m.beam((self.x(t), -h, z), (self.x(t), h, z), w, thick, "Timber_Worn", .01, (.15, .5, 0, 0))

    def frames(self, m, ts, w=.06):
        for t in ts:
            q = np.linspace(.4, .97, 7)
            for side in (1, -1):
                p = self.pt(np.full(7, t), q, .07) * (1, side, 1)
                m.sweep([(-w / 2, -w / 2), (w / 2, -w / 2), (w / 2, w / 2), (-w / 2, w / 2)], p, "Timber_Dark", color=(.35, .1, 0, .2))
            a = self.pt(np.asarray(t), np.asarray(.4), .07)
            m.beam((a[0], -a[1], a[2] + .02), (a[0], a[1], a[2] + .02), w, w * 1.3, "Timber_Dark", 0, (.4, .1, 0, .2))


def bitt(m, x, y, z, h=.32, r=.055):
    m.cylinder((x, y, z), (x, y, z + h), r, r * .9, 10, "Timber_Worn", color=(.2, .6, 0, 0))
    m.cylinder((x, y, z + h - .02), (x, y, z + h + .035), r * 1.3, r * 1.15, 10, "Timber_Worn", color=(.2, .6, 0, 0))
    coil(m, (x, y, z + h * .35), r, 3, .012)


def weave(m, points, mat="Bamboo", color=(.25, .2, .05, 0), amp=.007):
    """Matting: over-under texture modelled as real relief."""
    p = np.asarray(points, float)
    r, c = p.shape[:2]
    gu, gv = np.gradient(p, axis=1), np.gradient(p, axis=0)
    n = np.cross(gu, gv)
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)
    ii, jj = np.meshgrid(np.arange(r), np.arange(c), indexing="ij")
    p = p + n * (((ii // 2 + jj // 2) % 2) * 2 - 1)[..., None] * amp
    ids = m.grid(p, mat, color, thickness=.014)
    return ids


def canopy(m, x0, x1, half, z, rise, rng, patch=True):
    """Bamboo hoops, split-cane matting and lashings. A tung-oiled patch keeps one corner dry."""
    cols = 40
    a = np.linspace(-1.0, 1.0, cols)
    rows = max(12, int((x1 - x0) / .055))
    xs = np.linspace(x0, x1, rows)
    prof = np.stack([half * np.sin(a * math.pi / 2), z + rise * np.maximum(np.cos(a * math.pi / 2), 0) ** .62], 1)
    wav = lambda x: .018 * np.sin(x * 5.0) + .012 * np.sin(x * 11 + 1)  # noqa: E731
    g = np.array([[(x, y, zz + wav(x) * (1 - abs(q))) for (y, zz), q in zip(prof, a)] for x in xs])
    ids = weave(m, g, "Bamboo", (.3, .25, .05, 0))
    for x in np.linspace(x0 + .04, x1 - .04, max(3, round((x1 - x0) / .45))):
        for off, r in ((-.035, .016), (.03, .013)):
            pts = np.array([(x, y * (1 + off / half), zz + off + wav(x) * (1 - abs(q))) for (y, zz), q in zip(prof[::3], a[::3])])
            m.sweep([(math.cos(k) * r, math.sin(k) * r) for k in np.linspace(0, 2 * math.pi, 6, endpoint=False)], pts, "Bamboo", color=(.15, .35, 0, .3))
    for q in (-.92, -.5, 0, .5, .92):
        k = int((q + 1) / 2 * (cols - 1))
        y, zz = prof[k]
        m.cylinder((x0 - .1, y * 1.02, zz + .035), (x1 + .1, y * 1.02, zz + .035), .014, .013, 6, "Bamboo", color=(.15, .3, 0, 0))
    if patch:
        i0, i1, j0, j1 = int(rows * .55), int(rows * .9), int(cols * .52), int(cols * .8)
        m.grid(g[i0:i1, j0:j1] + (0, 0, .022), "Cloth_Ochre", (.45, .1, .05, 0), thickness=.006)
    return ids


def oar(m, a, b, blade=1.1):
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    m.cylinder(a, b - d * blade, .026, .032, 8, "Timber_Pale", color=(.2, .45, 0, 0))
    m.beam(b - d * (blade + .15), b, .16, .028, "Timber_Pale", .008, (.35, .25, .1, 0))


def skiff():
    m, rng = Mesh("SM_Skiff"), np.random.default_rng(7)
    h = Hull(7.4, 1.72, .30, .50, .52, .40, .34, .5)
    h.build(m, 4, .035)
    h.frames(m, np.linspace(-.8, .8, 9))
    h.deck(m, .60, .97, .10, rng)
    h.deck(m, -.96, -.62, .10, rng)
    h.bilge(m)
    z = .085
    for i, x in enumerate(np.arange(-2.2, 2.2, .24)):  # bottom boards
        t = x / 3.7
        hb = float(h.half(np.asarray(t))) * .80
        m.beam((x, -hb, z), (x, hb, z), .22, .03, "Timber_Worn", .004, (.35 + rng.uniform(-.1, .1), .3, 0, .6 if -1.4 < x < .9 else 0))
    h.thwart(m, .38, .14)
    h.thwart(m, -.5, .14)
    canopy(m, -1.55, .95, .84, .42, 1.02, rng)
    bitt(m, 3.0, 0, .72)
    bitt(m, -3.05, 0, .62)
    oar(m, (-1.75, .12, 1.65), (-5.2, .02, -.45))
    m.cylinder((-3.35, .08, .78), (-3.35, .08, 1.02), .03, .024, 8, "Iron", color=(.6, .4, 0, 0))
    m.cylinder((-2.1, -.70, .62), (3.3, -.60, 1.0), .021, .016, 7, "Bamboo", color=(.2, .4, 0, 0))
    m.sockets = {"LineA": ((3.0, 0, .85), 0), "LineB": ((-3.05, 0, .75), 0)}
    save(m.name, "Boats", m, collision="none", sockets=m.sockets)


def lighter():
    m, rng = Mesh("SM_Lighter"), np.random.default_rng(8)
    h = Hull(12.2, 3.5, .55, .78, .55, .42, .62, .74, .8, .8, 3.0)
    h.build(m, 5, .06, rail=(.17, .12))
    h.frames(m, np.linspace(-.72, .72, 11), .09)
    h.deck(m, .60, .98, .06, rng)
    h.deck(m, -.98, -.60, .06, rng)
    h.bilge(m)
    x = -3.6
    while x < 3.6:  # hold ceiling
        w = rng.uniform(.2, .3)
        m.beam((x + w / 2, -1.52, .10), (x + w / 2, 1.52, .10), w - .01, .05, "Timber_Worn", .006, (.4 + rng.uniform(-.1, .1), .35, 0, 0))
        x += w
    for t in (-.3, .3):
        h.thwart(m, t, .06, .26, .12)
    for side in (1, -1):  # walking boards for the pole men
        ts = np.linspace(-.6, .6, 9)
        for k in (0, 1):
            p = h.pt(ts, np.ones(9)) * (1, side, 1) - np.array([0, side * (.14 + .19 * k), .05])
            m.sweep([(-.09, -.025), (.09, -.025), (.09, .025), (-.09, .025)], p, "Timber_Worn", color=(.2, .5, 0, 0))
    for x, y in ((5.1, .75), (5.1, -.75), (-5.2, .8), (-5.2, -.8)):
        bitt(m, x, y, float(h.sheer(np.asarray(x / 6.1))) - .06, .38, .075)
    m.cylinder((-4.4, 1.42, .72), (4.7, 1.34, .84), .03, .022, 7, "Bamboo", color=(.2, .4, 0, 0))
    m.cylinder((-4.0, 1.34, .74), (5.0, 1.25, .86), .028, .022, 7, "Bamboo", color=(.25, .4, 0, 0))
    oar(m, (-3.6, .1, 1.75), (-8.6, 0, -.4), 1.6)
    # straw rope fenders
    for side in (1, -1):
        for t in (-.45, .05, .5):
            p = h.pt(np.asarray(t), np.asarray(.9)) * (1, side, 1)
            m.lathe([(.001, -.34), (.08, -.3), (.105, -.15), (.105, .1), (.07, .24), (.001, .26)], p + (0, side * .12, -.1), "Rope", 9, (.45, .2, .15, 0))
            rope(m, [p + (0, side * .12, .12), p + (0, side * .03, .36)], .014)
    save(m.name, "Boats", m, collision="none", sockets={"LineA": ((5.1, .75, .95), 0), "LineB": ((-5.2, .8, .85), 0)})


def ferry():
    m, rng = Mesh("SM_Ferry"), np.random.default_rng(9)
    h = Hull(9.8, 2.7, .42, .55, .38, .5, .7, .62, .78, .75, 3.0)
    h.build(m, 5, .05, rail=(.14, .1))
    h.frames(m, np.linspace(-.8, .8, 11), .07)
    h.deck(m, -.97, .97, .34, rng, wear=.5)
    for side in (1, -1):  # benches along the sides
        for k in range(2):
            ts = np.linspace(-.58, .52, 9)
            p = h.pt(ts, np.ones(9)) * (1, side, 1) - np.array([0, side * (.20 + .17 * k), -.02])
            m.sweep([(-.075, -.02), (.075, -.02), (.075, .02), (-.075, .02)], p, "Timber_Worn", color=(.12, .65, 0, .5))
        for t in np.linspace(-.5, .45, 5):
            p = h.pt(np.asarray(t), np.asarray(1.0)) * (1, side, 1)
            m.box(p - np.array([0, side * .3, .16]), (.06, .3, .30), "Timber_Dark", 0, .006, (.3, .1, 0, .6))
    # awning: posts, ridge pole and a sagging flax cover
    z0 = .5
    posts = [(-2.5, 1.18), (0, 1.27), (2.35, 1.2)]
    for x, y in posts:
        for s in (1, -1):
            m.cylinder((x, s * y, z0 - .2), (x, s * y * .94, 2.45), .035, .03, 8, "Bamboo", color=(.2, .4, 0, .3))
        m.cylinder((x, -y, 2.42), (x, y, 2.42), .028, .028, 7, "Bamboo", color=(.2, .2, 0, .8))
        m.cylinder((x, 0, 2.4), (x, 0, 2.86), .03, .025, 7, "Bamboo", color=(.2, .2, 0, .8))
    for s in (1, -1):
        m.cylinder((-2.75, s * 1.14, 2.44), (2.6, s * 1.14, 2.44), .026, .026, 7, "Bamboo", color=(.2, .2, 0, .4))
    m.cylinder((-2.75, 0, 2.86), (2.6, 0, 2.86), .03, .03, 7, "Bamboo", color=(.2, .2, 0, .8))
    xs, ys = np.linspace(-2.85, 2.7, 36), np.linspace(-1.42, 1.42, 25)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    Z = 2.9 - .44 * np.abs(Y) / 1.14 - .05 * np.sin(np.pi * (X + 2.5) / 2.45) ** 2 * (np.abs(Y) / 1.2) - .16 * np.clip(np.abs(Y) - 1.14, 0, 1) * 3 + .012 * st.noise(np.stack([X, Y], 2), 3, 1)
    m.grid(np.stack([X, Y, Z], 2), "Cloth_Flax", (.3, .1, .05, 0), thickness=.012)
    # landing board drawn up in the bow, hand rail, stern sweep
    m.box((3.9, 0, .72), (1.5, 1.05, .05), "Timber_Worn", 0, .01, (.2, .7, 0, 0))
    for k in range(5):
        m.box((3.35 + k * .27, 0, .755), (.04, 1.0, .025), "Timber_Dark", 0, .005, (.2, .4, 0, 0))
    bitt(m, 4.35, .62, .68, .36, .06)
    bitt(m, -4.4, .62, .78, .36, .06)
    oar(m, (-2.9, 0, 1.95), (-7.2, 0, -.35), 1.4)
    save(m.name, "Boats", m, collision="none", sockets={"LineA": ((4.35, .62, .95), 0), "LineB": ((-4.4, .62, 1.05), 0)})


def sail(m, foot, width, height, battens, rake, rng, reef=0.0, yaw=0.0, belly=.35, tan=0):
    """Junk sail: cloth panels between bamboo battens, hung on the port side of the mast. reef 0 full .. 1 stowed."""
    R = rot_z(yaw)
    foot = np.asarray(foot, float)
    n = battens
    lines = []
    keep = max(1, int(round(n * (1 - reef))))
    z = .0
    for k in range(n + 1):
        t = k / n
        fold = k > keep and False
        lead, leech = -.26 * width, (.74 + .10 * math.sin(t * 2.2)) * width * (1 - .20 * t ** 2.5)
        tilt = .06 + .30 * t ** 2
        step = height / n if k <= keep else .10
        lines.append((lead - rake * z, leech - rake * z, z, tilt * (leech - lead)))
        z += step
    cols = 22
    u = np.linspace(0, 1, cols)
    stowed = [l for l in lines]
    cloth_rows = []
    for k in range(len(stowed) - 1):
        a, b = stowed[k], stowed[k + 1]
        loose = 1.0 if (b[2] - a[2]) > .3 else .0
        for s in np.linspace(0, 1, 6)[: 6 if k == len(stowed) - 2 else 5]:
            x = (a[0] + (a[1] - a[0]) * u) * (1 - s) + (b[0] + (b[1] - b[0]) * u) * s
            zz = (a[2] + a[3] * u) * (1 - s) + (b[2] + b[3] * u) * s
            puff = belly * .32 * math.sin(math.pi * s) * (.5 + .5 * np.sin(math.pi * u)) * loose + belly * .5 * np.sin(math.pi * u) ** .8
            if not loose:
                puff = puff * .3 + .16 * math.sin(math.pi * s * 1.0) * np.where(np.arange(cols) % 2, 1, .7)
            zz = zz - .05 * np.sin(math.pi * u) * math.sin(math.pi * s)
            cloth_rows.append(np.stack([-x, -.16 - puff, zz], 1))
    g = np.array(cloth_rows) @ R.T + foot
    m.grid(g, "Cloth_Sail", (.25, .05, .04, 0), thickness=.012)
    # a few replaced panels and mended tears
    for _ in range(2):
        i, j = int(rng.integers(0, len(g) - 5)), int(rng.integers(0, cols - 6))
        m.grid(g[i:i + 3, j:j + 4] + R @ np.array([0, -.016, 0]), "Cloth_Flax", (.6, .05, 0, 0), thickness=.004)
    for k, l in enumerate(stowed):
        puff = belly * .5 * np.sin(math.pi * u) ** .8
        pts = np.stack([-(l[0] + (l[1] - l[0]) * u), -.20 - puff * (1 if k <= keep else .4), l[2] + l[3] * u], 1)[::3] @ R.T + foot
        r = .045 if k in (0, n) else .028
        m.sweep([(math.cos(q) * r, math.sin(q) * r) for q in np.linspace(0, 2 * math.pi, 7, endpoint=False)], pts, "Bamboo", color=(.25, .25, 0, 0))
    return lines, z, R


def junk():
    m, rng = Mesh("SM_Junk"), np.random.default_rng(10)
    h = Hull(21.5, 5.9, 1.55, 1.35, 1.75, 2.15, .50, .66, .62, .82, 2.6)
    h.build(m, 9, .10, rail=(.26, .18))
    h.deck(m, -.98, .97, .62, rng)
    ts = np.linspace(-1, 1, 34)
    for side in (1, -1):
        for q, w in ((.70, .10), (.84, .12)):  # rubbing wales
            m.sweep([(-w * .5, -.09), (w * .5, -.09), (w * .5, .09), (-w * .5, .09)], h.pt(ts, np.full(34, q)) * (1, side, 1) + (0, side * .02, 0), "Timber_Worn", color=(.25, .35, 0, 0))
        # bulwark stanchions and hanging loops for the sweeps
        for t in np.linspace(-.8, .8, 13):
            p = h.pt(np.asarray(t), np.asarray(1.0)) * (1, side, 1)
            m.box(p + (0, -side * .13, -.3), (.11, .09, .62), "Timber_Dark", 0, .01, (.3, .2, 0, 0))
    deck = lambda x: float(h.sheer(np.asarray(x / 10.75))) - .62  # noqa: E731
    # hatch with raised coaming and loose covers, one leaned back for the sling
    z = deck(0.6)
    for x, y, sx, sy in ((-1.3, 0, .10, 2.5), (3.1, 0, .10, 2.5), (.9, 1.2, 4.3, .10), (.9, -1.2, 4.3, .10)):
        m.box((x, y, z + .16), (sx, sy, .42), "Timber_Dark", 0, .015, (.25, .35, 0, 0))
    for i in range(7):
        x = -1.05 + i * .61
        if i in (3, 4):
            continue
        m.box((x, 0, z + .40), (.595, 2.62, .06), "Timber_Worn", rng.uniform(-.8, .8), .01, (.2 + rng.uniform(-.08, .1), .35, 0, 0))
    for i in (3, 4):
        m.box((-1.9 - .09 * i, .1, z + .52), (.07, 2.4, .6), "Timber_Worn", np.eye(3), .01, (.25, .3, 0, 0))
    m.box((1.1, 0, z - .35), (1.25, 2.3, .05), "Ink_Black", 0, 0, (.9, 0, 0, 1))
    # deckhouse and raised poop
    zp = deck(-6.4)
    for side in (1, -1):
        m.box((-6.1, side * 1.95, zp + .82), (3.6, .09, 1.75), "Timber_Dark", 0, .012, (.25, .15, 0, .3))
        for x in (-7.2, -6.1, -5.0):
            m.box((x, side * 2.0, zp + 1.05), (.75, .05, .62), "Paper_Window", 0, 0, (.35, .05, 0, .4))
            for k in np.linspace(-.3, .3, 5):
                m.box((x + k, side * 2.03, zp + 1.05), (.022, .035, .64), "Timber_Dark", 0, 0, (.2, .1, 0, .4))
    m.box((-4.32, 1.25, zp + .82), (.08, 1.4, 1.75), "Timber_Dark", 0, .012, (.25, .15, 0, .4))
    m.box((-4.32, -1.25, zp + .82), (.08, 1.4, 1.75), "Timber_Dark", 0, .012, (.25, .15, 0, .4))
    m.box((-7.88, 0, zp + .82), (.08, 3.9, 1.75), "Timber_Dark", 0, .012, (.25, .15, 0, .4))
    canopy(m, -8.2, -3.9, 2.25, zp + 1.66, .62, rng)
    # masts
    masts = [(1.55 + 2.4, 13.2, .20, .10), (8.3, 8.6, .13, .12), (-8.6, 6.8, .11, -.02)]
    for x, top, r, rake in masts:
        zd = deck(x)
        m.cylinder((x, 0, zd - .5), (x - rake * 2, 0, zd + top), r, r * .62, 14, "Timber_Pale", color=(.25, .25, 0, 0), rings=5)
        for k in range(4):
            c = np.array([x - rake * 2 * (.18 + k * .2), 0, zd + top * (.18 + k * .2)])
            m.lathe([(r * 1.02, -.05), (r * 1.12, -.04), (r * 1.12, .04), (r * 1.02, .05)], c, "Iron", 14, (.6, .1, 0, 0))
        m.box((x, 0, zd + .12), (r * 5, r * 5, .28), "Timber_Dark", 0, .02, (.3, .2, 0, 0))
        m.cylinder((x - rake * 2, 0, zd + top - .1), (x - rake * 2, 0, zd + top + .55), .02, .008, 6, "Timber_Dark")
        m.grid(np.array([[(x - rake * 2 - .02 - .8 * a, .10 * math.sin(a * 5) * a, zd + top + .5 - .16 * b - .18 * a) for b in np.linspace(1, 0, 4)] for a in np.linspace(0, 1, 9)]), "Lacquer_Cinnabar" if x == masts[0][0] else "Cloth_Indigo", (.3, 0, 0, 0), thickness=.004)
    main, fore, mizzen = masts
    lines, zz, R1 = sail(m, (main[0], 0, deck(main[0]) + 1.55), 6.1, 9.4, 9, .0, rng, reef=.44, yaw=14, belly=.45)
    sail(m, (fore[0], 0, deck(fore[0]) + 1.25), 3.7, 5.6, 6, .0, rng, reef=0, yaw=-8, belly=.35)
    sail(m, (mizzen[0], 0, deck(mizzen[0]) + 1.2), 2.6, 4.2, 5, .0, rng, reef=.8, yaw=6, belly=.15)
    # halyards, sheets to the leech, forestay
    for x, top, r, rake in masts:
        zd = deck(x)
        head = np.array([x - rake * 2, 0, zd + top - .15])
        for y in (.12, -.12):
            rope(m, sag(head + (0, y, 0), (x + .35, y * 4, zd + .3), .08, 8), .012)
        for s in (1, -1):
            rope(m, sag(head, (x - .8, s * (float(h.half(np.asarray((x - .8) / 10.75))) - .1), zd + .65), .12, 10), .014)
    main_leech = [np.array([-(l[1]), -.2, l[2] + l[3]]) for l in lines]
    block = np.array([main[0] - 6.4, -1.9, deck(main[0] - 6.4) + 1.1 + .9])
    for p in main_leech[:7]:
        w = R1 @ p + np.array([main[0], 0, deck(main[0]) + 1.55])
        rope(m, sag(w, block, .10, 7), .008)
    # rudder in its trunk, tiller, windlass, wooden anchor
    zt = float(h.sheer(np.asarray(-1.0)))
    m.cylinder((-10.95, 0, zt + .5), (-11.05, 0, -1.7), .13, .11, 10, "Timber_Dark", color=(.35, .1, .1, 0))
    m.box((-11.75, 0, -.55), (1.35, .09, 2.5), "Timber_Dark", 0, .02, (.5, 0, .3, 0))
    m.beam((-10.95, 0, zt + .38), (-8.3, 0, zt + .55), .11, .12, "Timber_Worn", .015, (.1, .7, 0, 0))
    zb = deck(9.0)
    for s in (1, -1):
        m.box((9.0, s * .95, zb + .4), (.5, .16, .9), "Timber_Dark", 0, .02, (.3, .2, 0, 0))
    m.cylinder((9.0, -1.15, zb + .62), (9.0, 1.15, zb + .62), .15, .15, 12, "Timber_Worn", color=(.2, .6, 0, 0))
    pts = [(9.0 + .175 * math.cos(a), -.5 + a * .042, zb + .62 + .175 * math.sin(a)) for a in np.linspace(0, 2 * math.pi * 4, 60)]
    rope(m, pts, .028)
    m.cylinder((10.2, -1.5, zb + .9), (8.0, -2.1, zb + .55), .07, .06, 8, "Timber_Dark", color=(.4, .2, .1, 0))
    for s in (1, -1):
        m.beam((10.2, -1.5, zb + .9), (9.45, -1.72 + s * .5, zb + 1.35), .10, .08, "Timber_Dark", .01, (.4, .1, .1, 0))
    # bow eyes, faded
    for s in (1, -1):
        p = h.pt(np.asarray(.88), np.asarray(.94)) * (1, s, 1)
        out = np.array([.28, s * .96, .05])
        a = np.linspace(0, 2 * math.pi, 20, endpoint=False)
        ax1, ax2 = np.array([.96, -s * .28, .12]), np.array([-.1, 0, 1.0])
        for rr, mat, d in ((.22, "Plaster_Lime", .05), (.11, "Ink_Black", .065)):
            ring = p + out * d + np.outer(np.cos(a) * rr * 1.25, ax1) + np.outer(np.sin(a) * rr, ax2)
            ring = ring if s < 0 else ring[::-1]
            st.blocks(m, ring[None], depth=.05, mat=mat, profile=((0, .012), (.012, .001)), dome=.002, color=(.4, .35, 0, 0), seed=3)
    for x, y in ((9.7, 1.25), (9.7, -1.25), (-9.9, 1.5), (-9.9, -1.5)):
        bitt(m, x, y, deck(x), .75, .10)
    save(m.name, "Boats", m, collision="none", sockets={"LineA": ((9.7, 1.25, deck(9.7) + .5), 0), "LineB": ((-9.9, 1.5, deck(-9.9) + .5), 0)})


SOCKET = {"SM_Skiff": ((3.0, 0, .85), (-3.05, 0, .75)), "SM_Lighter": ((5.1, .75, .95), (-5.2, .8, .85)),
          "SM_Ferry": ((4.35, .62, .95), (-4.4, .62, 1.05)), "SM_Junk": ((9.7, 1.25, 2.6), (-9.9, 1.5, 3.1))}


def _berth(id_, mesh, e, s, yaw, water, shore_a, shore_b, port=True):
    """port=True when the quay lies on the hull's left. Cleats are given in Unreal local cm, so y is flipped."""
    a, b = SOCKET[mesh]
    k = 1 if port else -1
    line = [[round(p[0] * 100, 1), round(-k * p[1] * 100, 1), round(p[2] * 100, 1)] for p in (a, b)]
    return {"id": id_, "mesh": mesh, "at": [round(v, 1) for v in frame.ue(e, s, 0)], "yaw": round(yaw % 360, 2), "water": water,
            "lineA": line[0], "lineB": line[1], "shoreA": [round(v, 1) for v in frame.ue(*shore_a)], "shoreB": [round(v, 1) for v in frame.ue(*shore_b)]}


def berths():
    from tools.shuangjin.infra import banks
    return banks.berth_rows(_berth)


def rows():
    return []


def build():
    skiff()
    lighter()
    ferry()
    junk()
