"""Leaf, grass and reed atlases. Layout in ATLASES.md. Alpha is the cutout. ORM blue is light transmission."""
from __future__ import annotations

import zlib

import numpy as np
from scipy import ndimage as ndi

from tools.shuangjin.surface.tex import Tile, mix, rgb, sat, save, ss

PX = 2048


class Atlas:
    """Painter's-order canvas. Drawing happens in pixels of one cell, x right and y UP from the root line."""

    def __init__(self, name):
        self.name = name
        self.rng = np.random.default_rng(zlib.crc32(name.encode()))
        # A second generator keeps changes in wear independent of the stem positions and atlas layout.
        self.wear = np.random.default_rng(zlib.crc32((name + "_age").encode()))
        self.c = np.zeros((PX, PX, 3), np.float32)
        self.a = np.zeros((PX, PX), np.float32)
        self.n = np.zeros((PX, PX, 2), np.float32)
        self.r = np.full((PX, PX), .6, np.float32)
        self.t = np.zeros((PX, PX), np.float32)
        self.o = np.ones((PX, PX), np.float32)
        self.cloud = Tile(name + "_cloud", 1024, (1, 1)).noise(.09, .006, .9)      # blotches for turning leaves

    def cell(self, row, col, w=1, h=1, hang=False):
        s = PX // 4
        self.x0, self.y0, self.w, self.h = col * s, row * s, w * s, h * s
        self.hang = hang                                            # hanging cells keep the root at the top
        return self.w, self.h

    def patch(self, cx, cy, r):
        """Pixel window (clipped to the cell with a small inset) and cell-space offsets from (cx, cy)."""
        m = 7
        x0, x1 = max(m, int(cx - r)), min(self.w - m, int(cx + r) + 2)
        y0, y1 = max(m if not self.hang else 0, int(cy - r)), min(self.h - m, int(cy + r) + 2)
        if not self.hang:
            y0 = max(0, min(y0, y1))
        if x1 <= x0 or y1 <= y0:
            return None
        xs, ys = np.arange(x0, x1), np.arange(y0, y1)
        rows = self.y0 + (ys if self.hang else self.h - 1 - ys)
        dx, dy = np.meshgrid(xs + .5 - cx, ys + .5 - cy)
        return np.ix_(rows, self.x0 + xs), dx.astype(np.float32), dy.astype(np.float32)

    def put(self, ix, inside, colour, nx, ny, rough, trans, shadow=.38, soft=9.0):
        """inside is a signed distance in pixels, positive within the shape. Darkens what lies just below it."""
        sh = np.exp(-np.maximum(-inside, 0) / soft) * shadow
        self.c[ix] *= (1 - sh)[..., None]
        self.o[ix] *= 1 - .6 * sh
        k = sat(inside + .5)
        self.c[ix] = mix(self.c[ix], colour, k)
        if self.hang:
            ny = -ny
        self.n[ix] = mix(self.n[ix], np.stack([nx, ny], -1), k)
        for buf, val in ((self.r, rough), (self.t, trans), (self.o, 1.0)):
            buf[ix] = buf[ix] * (1 - k) + val * k
        self.a[ix] = np.maximum(self.a[ix], k)

    def stem(self, pts, w0, w1, colour):
        pts = np.asarray(pts, float)
        n = len(pts) - 1
        for i in range(n):
            a, b = pts[i], pts[i + 1]
            c, d = (a + b) / 2, b - a
            ln = float(np.hypot(*d)) + 1e-6
            w = w0 + (w1 - w0) * (i + .5) / n
            p = self.patch(*c, ln / 2 + w + 2)
            if p is None:
                continue
            ix, x, y = p
            s = (x * d[0] + y * d[1]) / ln
            q = (-x * d[1] + y * d[0]) / ln
            e = np.hypot(np.maximum(np.abs(s) - ln / 2, 0), q)
            k = np.clip(q / w, -1, 1)
            self.put(ix, w - e, colour * (1 - .25 * k[..., None] * d[0] / ln), -d[1] / ln * k * .7, d[0] / ln * k * .7, .75, .05, .2, 4)

    def leaf(self, x, y, ang, ln, wd, prof, colour, bend=0.0, veins=9, vein_gain=.35, tilt=None, rough=.45, trans=.8,
             blotch=None, serrate=0.0, fold=.35, curl=0.0):
        """One blade from its base point. ang in radians from +x, wd = half width in pixels, prof(k) in 0..1."""
        ca, sa = np.cos(ang), np.sin(ang)
        cx, cy = x + ca * ln / 2, y + sa * ln / 2
        p = self.patch(cx, cy, ln * .5 + abs(bend) * ln * .3 + wd + 4)
        if p is None:
            return
        ix, dx, dy = p
        s = dx * ca + dy * sa + ln / 2
        q = -dx * sa + dy * ca
        k = s / ln
        q = q - bend * ln * k * k                                    # the tip droops in-plane
        kk = np.clip(k, 0, 1)
        half = wd * prof(kk)
        if serrate:
            half = half * (1 - serrate * np.abs(((kk * 17) % 1) - .3))
        weather = wd > 4 and (veins > 0 or prof in (blade, lance, pinna))
        if weather:
            age, mark = self.wear.random(2)
            if age > .62 and wd > 9 and veins:
                flank = q > 0 if mark > .5 else q < 0
                bite = np.exp(-((kk - .27 - .55 * mark) / .045) ** 2)
                half *= 1 - .32 * bite * flank
        end = np.minimum(s, ln - s)
        inside = np.minimum(half - np.abs(q), end + 1.0)
        rel = q / np.maximum(half, 1)
        mid = np.exp(-(q / max(1.1, wd * .035)) ** 2) * (1 - .6 * kk)
        ph = kk * veins - np.abs(rel) * (.9 + .25 * kk)
        side = np.exp(-(np.abs(ph - np.round(ph)) / .10) ** 2) * sat(1.1 - np.abs(rel)) if veins else 0 * kk
        tone = 1 + .10 * self.rng.normal()
        c = colour * tone * (1 - .16 * np.abs(rel) + .08 * np.where(q > 0, 1, -1) * fold)[..., None]
        c = mix(c, np.minimum(colour * rgb(1.9, 1.6, 1.7), 1), vein_gain * np.maximum(mid, .45 * side))
        if blotch is not None:
            f = self.spots(dx, dy)
            c = mix(c, blotch, .85 * ss(.5, 1.0, .55 * f + .9 * np.abs(rel) * kk + .25))
            c = mix(c, blotch * .35, .8 * ss(1.55, 1.9, f))
        if weather:
            grain = self.cloud[(ix[0] + int(age * 631)) % 1024, (ix[1] + int(mark * 439)) % 1024]
            margin = sat(np.abs(rel))
            dry = ss(.73, 1.04, kk * .68 + margin * .23 + grain * .09 + age * .26) * age
            c *= (1 + grain * .055 + .13 * (kk - .4))[..., None]
            c = mix(c, rgb(.175, .112, .043), .63 * dry)
            rough = rough + .19 * dry + .025 * grain
            trans = trans * (1 - .38 * dry)
        tx, ty = self.rng.normal(0, .22, 2) if tilt is None else tilt
        ns = fold * np.sign(q) * (.35 + .65 * np.abs(np.clip(rel, -1, 1))) + .07 * np.cos(ph * 6.283) * (veins > 0) * np.abs(rel)
        nx, ny = tx - sa * ns + ca * curl * (kk - .4), ty + ca * ns + sa * curl * (kk - .4)
        self.put(ix, inside, c, nx, ny, rough, trans * (1 - .6 * np.maximum(mid, .5 * side)), .38 if wd > 9 else .24 if wd > 4 else .09)

    def spots(self, dx, dy):
        o = self.rng.integers(0, 1024, 2)
        return self.cloud[(dy.astype(int) * 2 + o[0]) % 1024, (dx.astype(int) * 2 + o[1]) % 1024]

    def finish(self):
        """Bleed colour outward under the mask, build normals, write."""
        solid = self.a > .35
        idx = ndi.distance_transform_edt(~solid, return_distances=False, return_indices=True)
        for buf in (self.c, self.n, self.r, self.t, self.o):
            buf[...] = buf[idx[0], idx[1]]
        z = np.ones((PX, PX), np.float32)
        n = np.stack([self.n[..., 0], -self.n[..., 1], z], -1)       # image rows run down, DirectX green
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        t = Tile(self.name, PX, (1.0, 1.0))
        save(t, self.c, self.a, sat(self.r), ao=sat(self.o), metal=sat(self.t), alpha=self.a, normal=n)


# -- leaf outlines ----------------------------------------------------------------------------------------------
def ovate(k):                                                        # camphor: egg shape with a drip tip
    return np.maximum(np.sin(np.pi * k ** .78), 0) ** .85 * (1 - .72 * ss(.74, .97, k))


def oval(k):
    return np.maximum(np.sin(np.pi * k ** .86), 0) ** .62


def lance(k):
    return np.maximum(np.sin(np.pi * k ** .62), 0) ** 1.15


def blade(k):
    return np.minimum(1, k * 14 + .35) * np.maximum(1 - k, 0) ** .62


def pinna(k):
    return (.44 + .56 * ss(0, .15, k)) * np.maximum(1 - k, 0) ** .65


def twig(a: Atlas, x, y, ang, ln, curve, n=14, wob=.05):
    pts, h = [(x, y)], ang
    main = y <= 2                                                    # a main stem leans back toward its cell centre
    for _ in range(n):
        h += (curve * (.55 if main else 1)) / n + a.rng.normal(0, wob)
        if main:
            h += np.clip((x - a.w * .5) / a.w * 4.5, -1, 1) * 2.2 / n * np.sin(np.clip(h, .3, 2.8))
        x, y = x + np.cos(h) * ln / n, y + np.sin(h) * ln / n
        pts.append((x, y))
    return pts


def heading(pts, i):
    i = min(max(i, 1), len(pts) - 1)
    return float(np.arctan2(pts[i][1] - pts[i - 1][1], pts[i][0] - pts[i - 1][0]))


def spray(a: Atlas, size, nodes, sides, draw, bark, spread=.95, curve=None, reach=.80, bare=.18):
    """A forked twig rooted at the bottom centre. draw(x, y, angle, scale) places one leaf."""
    w, h = a.w, a.h
    main = twig(a, w * .5, 2, np.pi / 2 + a.rng.normal(0, .10), h * max(.22, reach + .10 - size * .75), a.rng.normal(0, .4) if curve is None else curve)
    jobs = []
    a.stem(main, w * .0085, w * .0035, bark)
    for j in range(sides):
        i = int(len(main) * (bare + .12 + .42 * (j + a.rng.random() * .6) / max(1, sides)))
        sgn = 1 if j % 2 else -1
        side = twig(a, *main[i], heading(main, i) + sgn * a.rng.uniform(.60, .95), h * a.rng.uniform(.26, .36), -sgn * .45, 8)
        a.stem(side, w * .0055, w * .0028, bark)
        for m in range(2, 9, 2):
            s2 = 1 if (m // 2) % 2 else -1
            jobs.append((side[m], heading(side, m) + s2 * spread * a.rng.uniform(.6, 1.1), a.rng.uniform(.70, .95)))
        jobs.append((side[-1], heading(side, 8) + a.rng.normal(0, .2), a.rng.uniform(.8, 1)))
    for i in range(nodes):
        f = bare + .10 + (1 - bare - .10) * i / nodes
        m = min(len(main) - 1, int(f * (len(main) - 1)))
        sgn = 1 if i % 2 else -1
        jobs.append((main[m], heading(main, m) + sgn * spread * a.rng.uniform(.65, 1.15), a.rng.uniform(.8, 1.05)))
    jobs.append((main[-1], heading(main, 99) + a.rng.normal(0, .15), 1.0))
    order = a.rng.permutation(len(jobs))
    for o in order:
        (x, y), an, sc = jobs[o]
        draw(x, y, an, sc)


# -- species ----------------------------------------------------------------------------------------------------
def simple_species(name, size, ratio, prof, greens, turned, bark, turn_rate, veins, rough, spread, full=(5, 3), sparse=(4, 1), small=True):
    a = Atlas(name)

    def draw_scaled(cell, k=1.0, fallen=False):
        def draw(x, y, an, sc):
            ln = cell * size * sc * k
            pick = greens[a.rng.integers(len(greens))]
            bl = None
            if a.rng.random() < turn_rate:
                bl = turned[a.rng.integers(len(turned))]
                if a.rng.random() < .35:
                    pick, bl = bl, pick * .8
            if fallen:
                # Loose leaves in the drift retain a little olive between dry ochre and dark russet.
                pick = mix(pick, turned[a.wear.integers(len(turned))] * rgb(.62, .76, .95), .75)
                if bl is not None:
                    bl = bl * .68
            st = ln * .13                                             # petiole
            a.stem([(x, y), (x + np.cos(an) * st, y + np.sin(an) * st)], cell * .0028, cell * .0022, pick * .9 + bark * .3)
            a.leaf(x + np.cos(an) * st, y + np.sin(an) * st, an, ln, ln * ratio * a.rng.uniform(.82, 1.08), prof, pick,
                   bend=a.rng.normal(0, .10), veins=veins, rough=rough, blotch=bl, curl=a.rng.normal(0, .3))
        return draw

    for i in range(8):
        w, _ = a.cell(i // 4, i % 4)
        spray(a, size, full[0] + i % 2, full[1] - (i % 3 == 2), draw_scaled(w), bark, spread)
    for i in range(4):
        w, _ = a.cell(2, i)
        spray(a, size, sparse[0], sparse[1] if i % 2 else 0, draw_scaled(w, 1.12), bark, spread, bare=.30)
    if small:
        for i in range(4):
            w, _ = a.cell(3, i)
            spray(a, size * 1.7, i, 0, draw_scaled(w, 1.7, fallen=i > 0), bark, spread * .8, bare=.05, reach=.88)
    return a


BARK = rgb(.060, .044, .030)


def leaf_broad():
    greens = np.array([[.032, .062, .018], [.042, .078, .022], [.026, .050, .016], [.060, .092, .028], [.036, .066, .022]], np.float32)
    turned = np.array([[.130, .050, .018], [.150, .105, .030]], np.float32)
    a = simple_species("Leaf_Broad", .235, .225, ovate, greens, turned, BARK, .08, 7, .40, .95, small=False)
    # ivy trail
    w, h = a.cell(3, 0)
    main = twig(a, w * .5, 2, np.pi / 2, h * .82, .5, 16, .09)
    a.stem(main, 3.2, 1.8, BARK)
    for i in range(2, 17):
        x, y = main[i]
        an = heading(main, i) + (1 if i % 2 else -1) * a.rng.uniform(.6, 1.1)
        r = w * a.rng.uniform(.105, .15) * (1 - .35 * i / 17)
        c = greens[i % 5] * rgb(.85, .95, 1.0)
        a.stem([(x, y), (x + np.cos(an) * r * .5, y + np.sin(an) * r * .5)], 1.6, 1.3, c)
        lobed(a, x + np.cos(an) * r * .5, y + np.sin(an) * r * .5, an, r * 1.25, c, ((0, 1.0, .30), (.75, .72, .27), (-.75, .72, .27), (1.7, .42, .28), (-1.7, .42, .28)), 0, .42)
    # cabbage leaf
    w, h = a.cell(3, 1)
    a.leaf(w * .5, 4, np.pi / 2, h * .94, w * .43, lambda k: np.maximum(np.sin(np.pi * k ** 1.35), 0) ** .55 * .92 + .10 * (k < .3),
           rgb(.115, .165, .090), veins=8, vein_gain=.75, rough=.55, trans=.55, fold=.25, curl=.5, serrate=.05)
    a.stem([(w * .5, 2), (w * .5, h * .30)], 9, 5, rgb(.30, .34, .22))
    # bean shoot
    w, h = a.cell(3, 2)
    main = twig(a, w * .5, 2, np.pi / 2, h * .80, -.4, 16, .06)
    a.stem(main, 3.0, 1.6, rgb(.075, .110, .035))
    for i in (4, 8, 12, 16):
        x, y = main[i]
        an = heading(main, i) + (1 if (i // 4) % 2 else -1) * .8
        x2, y2 = x + np.cos(an) * w * .13, y + np.sin(an) * w * .13
        a.stem([(x, y), (x2, y2)], 2, 1.6, rgb(.075, .110, .035))
        for d in (-1.15, 1.15, 0):
            a.leaf(x2, y2, an + d, w * (.21 if d else .24) * (1.1 - i * .02), w * .078, lambda k: np.maximum(np.sin(np.pi * k ** .66), 0) ** .8, rgb(.058, .098, .026), veins=5, rough=.6)
    a.stem(twig(a, *main[-1], np.pi / 2, h * .18, 5.2, 20, .02), 1.6, 1.0, rgb(.085, .120, .040))
    # loose litter
    w, h = a.cell(3, 3)
    dead = np.array([[.105, .058, .028], [.150, .088, .036], [.072, .044, .028], [.175, .110, .045], [.095, .040, .022]], np.float32)
    for i in range(15):
        an, ln = a.rng.uniform(0, 6.28), w * a.rng.uniform(.17, .25)
        x, y = a.rng.uniform(.2, .8) * w - np.cos(an) * ln / 2, a.rng.uniform(.2, .8) * h - np.sin(an) * ln / 2
        a.leaf(x, y, an, ln, ln * a.rng.uniform(.17, .30), ovate if i % 3 else oval, dead[i % 5], bend=a.rng.normal(0, .3), veins=7,
               rough=.75, trans=.25, blotch=dead[(i + 2) % 5] * .6, curl=a.rng.normal(0, .8), fold=.7)
    a.finish()


def leaf_persimmon():
    greens = np.array([[.036, .064, .018], [.046, .076, .022], [.030, .054, .017], [.070, .088, .026]], np.float32)
    turned = np.array([[.210, .070, .018], [.255, .125, .028], [.140, .030, .014]], np.float32)
    a = simple_species("Leaf_Persimmon", .235, .30, oval, greens, turned, BARK * .8, .24, 6, .33, .95, full=(4, 3))
    # fruit skin swatch requested by Nature: u and v 0.004-0.034 (Blender V up) in row 3, col 0
    y1, y0, x0, x1 = PX, PX - int(.038 * PX), 0, int(.038 * PX)
    g = np.linspace(0, 1, y1 - y0)[:, None] * np.ones((1, x1 - x0))
    sp = ndi.gaussian_filter(a.rng.standard_normal(g.shape), 1.1)
    c = mix(rgb(.66, .33, .055), rgb(.58, .145, .012), ss(.0, .55, g).astype(np.float32)) * (1 + .22 * sp[..., None])
    a.c[y0:y1, x0:x1] = c
    a.a[y0:y1, x0:x1], a.n[y0:y1, x0:x1], a.r[y0:y1, x0:x1], a.t[y0:y1, x0:x1], a.o[y0:y1, x0:x1] = 1, 0, .30, .10, 1
    a.finish()


def lobed(a: Atlas, x, y, ang, r, colour, lobes, serrate, rough, blotch=None):
    """Palmate leaf as the union of its lobes. lobes: (angle, length, half width as a share of length)."""
    p = a.patch(x + np.cos(ang) * r * .3, y + np.sin(ang) * r * .3, r * 1.25)
    if p is None:
        return
    ix, dx, dy = p
    dx, dy = dx + np.cos(ang) * r * .3, dy + np.sin(ang) * r * .3
    best = np.full(dx.shape, -1e3, np.float32)
    rib, nx, ny = np.zeros_like(best), np.zeros_like(best), np.zeros_like(best)
    for da, ln, hw in lobes:
        an = ang + da
        s, q = dx * np.cos(an) + dy * np.sin(an), -dx * np.sin(an) + dy * np.cos(an)
        L = r * ln
        k = np.clip(s / L, 0, 1)
        half = L * hw * np.maximum(np.sin(np.pi * (k * .86 + .14) ** .92), 0) ** .9
        if serrate:
            half = half * (1 - serrate * np.abs((k * 9) % 1 - .3))
        inside = np.minimum(half - np.abs(q), np.minimum(s + L * .10, L - s))
        m = inside > best
        best = np.where(m, inside, best)
        rb = np.exp(-(q / max(1.0, L * .012)) ** 2) * (s > 0) * (s < L * .92)
        ph = k * 6 - np.abs(q) / (L * hw) * .9
        rb = np.maximum(rb, .35 * np.exp(-(np.abs(ph - np.round(ph)) / .10) ** 2))
        rib = np.where(m, rb, rib)
        sg = .30 * np.sign(q)
        nx, ny = np.where(m, -np.sin(an) * sg, nx), np.where(m, np.cos(an) * sg, ny)
    d = np.hypot(dx, dy) / r
    best = np.maximum(best, .30 * r - np.hypot(dx - np.cos(ang) * r * .16, dy - np.sin(ang) * r * .16))   # lobes share one palm
    c = colour * (1 + .10 * a.rng.normal()) * (1 + .12 * (1 - d))[..., None]
    c = mix(c, colour * rgb(1.7, 1.5, 1.5), .4 * rib)
    if blotch is not None:
        c = mix(c, blotch, .85 * ss(.2, .8, d - .15 + .22 * a.spots(dx, dy)))
    t = a.rng.normal(0, .2, 2)
    a.put(ix, best, c, nx + t[0], ny + t[1], rough, .85 * (1 - .5 * rib))


MAPLE = ((0, 1.0, .245), (.72, .88, .24), (-.72, .88, .24), (1.50, .56, .27), (-1.50, .56, .27))


def leaf_maple():
    a = Atlas("Leaf_Maple")
    greens = np.array([[.052, .086, .022], [.066, .100, .026], [.044, .070, .020], [.085, .105, .030]], np.float32)
    turned = np.array([[.190, .040, .016], [.230, .090, .022]], np.float32)

    def drawer(cell, k):
        def draw(x, y, an, sc):
            r = cell * k * sc
            c = greens[a.rng.integers(4)]
            bl = turned[a.rng.integers(2)] if a.rng.random() < .18 else None
            st = r * .55
            a.stem([(x, y), (x + np.cos(an) * st, y + np.sin(an) * st)], 1.9, 1.4, rgb(.10, .045, .025))
            lobed(a, x + np.cos(an) * st, y + np.sin(an) * st, an + a.rng.normal(0, .25), r, c, MAPLE, .16, .55, bl)
        return draw

    for i in range(8):
        w, _ = a.cell(i // 4, i % 4)
        spray(a, .17, 5 + i % 2, 3, drawer(w, .125), BARK, 1.05)
    for i in range(4):
        w, _ = a.cell(2, i)
        spray(a, .20, 5, i % 2, drawer(w, .15), BARK, 1.05, bare=.28)
    for i in range(4):
        w, _ = a.cell(3, i)
        spray(a, .5, i, 0, drawer(w, .27 if i else .40), BARK, .85, bare=.02, reach=.66 if i else .50)
    a.finish()


def leaf_willow():
    a = Atlas("Leaf_Willow")
    greens = np.array([[.075, .105, .034], [.090, .122, .042], [.060, .088, .030], [.110, .128, .046]], np.float32)

    def strand(w, h, ln, leaves, x0=.5):
        pts = np.array(twig(a, w * x0, 1, np.pi / 2 + a.rng.normal(0, .04), ln, a.rng.normal(0, .12), 40, .022))
        t = np.linspace(0, 1, len(pts))
        if x0 == .5 and h > w:
            # The centre line must meet itself, or the short end, at all three cuts on the hanging ribbon.
            pts[:, 0] = w * .5 + (pts[:, 0] - w * .5) * np.sin(3 * np.pi * t) ** 2
            pts[:, 1] = 1 + (h - 2) * t
        elif x0 != .5:
            # A short end needs its whole length to part, or its first leaves stand out sideways.
            pts[:, 0] += (.5 - x0) * w * (1 - ss(0, .30 if h > w else 1, t))
        a.stem(pts, 2.5, 1.8, rgb(.095, .080, .036))
        for i in a.rng.permutation(leaves):
            f = .03 + .97 * i / leaves
            m = max(1, int(f * 40))
            an = heading(pts, m) + (1 if i % 2 else -1) * a.rng.uniform(.22, .62)
            size = 512 * a.rng.uniform(.18, .27) * (1 - .35 * f)
            a.leaf(*pts[m], an, size, size * .062, lance, greens[a.rng.integers(4)], bend=a.rng.normal(0, .09), veins=0, rough=.5, fold=.5)

    for i in range(4):
        w, h = a.cell(0, i, h=3, hang=True)
        strand(w, h, h * .93, 58)
        strand(w, h, h * a.rng.uniform(.55, .8), 38, a.rng.uniform(.33, .42))
        if i % 2:
            strand(w, h, h * a.rng.uniform(.4, .6), 26, .64)
    for i in range(4):
        w, h = a.cell(3, i, hang=True)
        strand(w, h, h * .72, 17)
        strand(w, h, h * .5, 11, .38 + .24 * (i % 2))
    a.finish()


def leaf_bamboo():
    a = Atlas("Leaf_Bamboo")
    greens = np.array([[.052, .090, .026], [.066, .106, .032], [.040, .070, .022], [.100, .118, .042]], np.float32)
    straw = rgb(.230, .185, .090)
    stem = rgb(.105, .115, .045)

    def fan(pt, an, n, size):
        for j in a.rng.permutation(n):
            d = (j - (n - 1) / 2) * .42 + a.rng.normal(0, .08)
            ln = size * a.rng.uniform(.75, 1.05) * (1 - .10 * abs(j - (n - 1) / 2))
            a.leaf(*pt, an + d, ln, ln * a.rng.uniform(.058, .078), lambda k: np.minimum(1, k * 9 + .12) ** .8 * np.maximum(1 - k, 0) ** .75,
                   greens[a.rng.integers(4)], bend=-.10 * np.sign(np.cos(an + d)) * a.rng.uniform(.4, 1.6), veins=0, rough=.50, fold=.25, blotch=straw if a.rng.random() < .10 else None)

    for i in range(12):
        w, h = a.cell(i // 4, i % 4)
        tip = i >= 8
        main = twig(a, w * .5, 2, np.pi / 2, h * (.42 if tip else .60), a.rng.normal(0, .6), 14, .04)
        a.stem(main, 2.8, 1.5, stem)
        for j in range(1 if tip else 3):
            m = 4 + 3 * j
            sg = 1 if (i + j) % 2 else -1
            side = twig(a, *main[m], heading(main, m) + sg * .75, h * .20, sg * -.3, 6, .03)
            a.stem(side, 1.8, 1.2, stem)
            fan(side[-1], heading(side, 6), 3, w * .33)
        fan(main[-1], heading(main, 14), 4 if tip else 3, w * (.50 if tip else .36))
    for i in range(4):
        w, h = a.cell(3, i)
        for j in range(1 + i % 3):
            a.leaf(w * (.5 + .16 * j * (-1) ** j), 6 + 12 * j, np.pi / 2 + .25 * j * (-1) ** j, h * .88, w * .062, lambda k: np.minimum(1, k * 9 + .12) ** .8 * np.maximum(1 - k, 0) ** .75,
                   straw if i == 3 else greens[i], bend=.06 * (-1) ** i, veins=0, rough=.55, fold=.25, blotch=straw * .7)
    a.finish()


def leaf_pine():
    a = Atlas("Leaf_Pine")
    greens = np.array([[.024, .046, .018], [.034, .060, .022], [.046, .072, .026], [.020, .038, .016]], np.float32)
    wood = rgb(.075, .048, .028)

    def needles(x, y, an, n, size, spread):
        for _ in range(n):
            d = an + a.rng.uniform(-spread, spread)
            ln = size * a.rng.uniform(.72, 1.05)
            a.leaf(x + a.rng.normal(0, 2), y + a.rng.normal(0, 2), d, ln, 2.3, lambda k: np.maximum(1 - k ** 5, 0), greens[a.rng.integers(4)],
                   bend=a.rng.normal(0, .07), veins=0, rough=.5, trans=.35, fold=.5)

    for i in range(12):
        w, h = a.cell(i // 4, i % 4)
        main = twig(a, w * .5, 2, np.pi / 2, h * .50, a.rng.normal(0, .5), 12, .05)
        a.stem(main, 5.0, 3.0, wood)
        for m in range(4, 13):
            for sg in (-1, 1):
                needles(*main[m], heading(main, m) + sg * .72, 7, w * .34, .42)
        needles(*main[-1], heading(main, 12), 26, w * .38, .75)
        if i % 3 == 0:
            side = twig(a, *main[5], heading(main, 5) + .9, h * .24, -.4, 6, .04)
            a.stem(side, 3.4, 2.4, wood)
            needles(*side[-1], heading(side, 6), 26, w * .27, .95)
    for i in range(4):
        w, h = a.cell(3, i)
        for ring, sz in ((44, .46), (30, .36), (16, .22)):
            needles(w * .5, h * .5, 0, ring, w * sz, np.pi)
        a.stem([(w * .5 - 3, h * .5), (w * .5 + 3, h * .5)], 6, 6, wood)
    a.finish()


def tuft(a, n, height, width, spread, greens, lean=.5, heads=0, dry=.12):
    w, h = a.w, a.h
    # A few shoots share each crown. Older outer blades bend apart, leaving sky between the fans.
    fans = a.wear.uniform(-.62, .62, 4) * spread
    for i in range(n):
        fan = fans[i % len(fans)]
        x = w * (.5 + .09 * fan) + a.rng.normal(0, w * .025)
        side = np.clip(fan + a.rng.normal(0, spread * .66), -1.15, 1.15) * .85
        ln = h * height * a.rng.uniform(.52, 1.0) * (1 - .26 * min(1, abs(side)))
        c = greens[a.rng.integers(len(greens))]
        old = a.rng.random() < dry + .10 * abs(side)
        if old:
            c = rgb(.138, .104, .043)
        arc = -side * lean * a.rng.uniform(.55, 1.25) * (1.4 if old else 1)
        # The longest outer blades otherwise hit the side of the cell halfway along their arc.
        tilt = side * .45
        room = (w - x if side > 0 else x) * a.wear.uniform(.8, .95)
        reach = ln * abs(np.sin(tilt) - arc * np.cos(tilt))
        fit = min(1., room / max(1., reach)) ** .55
        tilt, arc, ln = tilt * fit, arc * fit, ln * fit
        a.leaf(x, 1, np.pi / 2 - tilt, ln, width * a.rng.uniform(.66, 1.12), blade, c, bend=arc,
               veins=0, rough=.68 if old else .54, fold=.46, trans=.55 if old else .72)
    for _ in range(heads):
        side = a.rng.normal(0, spread * .7)
        pts = twig(a, w * .5 + a.rng.normal(0, 8), 1, np.pi / 2 - side * .35, h * a.rng.uniform(.72, .88), -side * .5, 18, .012)
        seedhead(a, pts, w * .11, rgb(.22, .175, .090))


def seedhead(a, pts, size, colour):
    a.stem(pts, 1.8, 1.0, rgb(.125, .125, .052))
    n = len(pts)
    for i in range(int(n * .66), n):
        f = (i - n * .66) / (n * .34)
        for sg in (-1, 1):
            for _ in range(2):
                an = heading(pts, i) + sg * a.rng.uniform(.2, .55)
                a.leaf(*pts[i], an, size * (1 - .55 * f) * a.rng.uniform(.5, 1), 2.2, lambda k: np.maximum(np.sin(np.pi * k), 0) ** .6, colour * a.rng.uniform(.75, 1.25), veins=0, trans=.6, rough=.8)


GRASS = np.array([[.056, .086, .024], [.070, .102, .030], [.044, .068, .020], [.092, .110, .038]], np.float32)


def grass_blade():
    a = Atlas("Grass_Blade")
    for i in range(4):
        a.cell(0, i, h=2)
        tuft(a, 30 + 4 * i, .95, 7.0, .55, GRASS, heads=5 if i % 2 else 0)
    for i in range(4):
        a.cell(2, i)
        tuft(a, 34, .90, 6.0, .85, GRASS, lean=.6)
    w, h = a.cell(3, 0)
    for j in range(4):
        a.leaf(w * (j + .5) / 4, 1, np.pi / 2, h * .965, w * (.092 + .01 * (j % 2)), blade, GRASS[j], bend=0, veins=0, rough=.55, fold=.6)
    w, h = a.cell(3, 1)
    # Stagger the pinnae and leave the lower stalk bare. Uneven tips keep gaps between leaflets at a distance.
    main = twig(a, w * .5, 2, np.pi / 2, h * .94, .11, 22, .009)
    for i in range(21, 2, -1):
        f = i / 22
        ln = w * .455 * np.sin(np.pi * (.04 + .96 * f)) ** .63 * (1.13 - .34 * f)
        for sg in (-1, 1):
            an = heading(main, i) + sg * (1.36 - .46 * f + a.wear.normal(0, .045))
            reach = ln * a.wear.uniform(.82, 1.045)
            if a.wear.random() < .09:
                reach *= .46
            start = np.array(main[i]) * .80 + np.array(main[i + sg]) * .20
            a.leaf(*start, an, reach, max(3.8, reach * .078), pinna, GRASS[i % 3] * rgb(.88, .98, .92),
                   bend=sg * .07, veins=0, rough=.57, serrate=.42, fold=.38)
    a.stem(main, 4.4, 1.8, rgb(.085, .070, .032))
    w, h = a.cell(3, 2)
    for i in range(11):
        an = np.pi / 2 + (i - 5) * .23 + a.rng.normal(0, .08)
        ln = h * a.rng.uniform(.5, .85) * (1 - .035 * abs(i - 5))
        ln = min(ln, w * .46 / (.97 * abs(np.cos(an)) + .13 * abs(np.sin(an))))
        st = ln * .35
        a.stem([(w * .5, 3), (w * .5 + np.cos(an) * st, 3 + np.sin(an) * st)], 2.4, 2, rgb(.10, .085, .035))
        a.leaf(w * .5 + np.cos(an) * st, 3 + np.sin(an) * st, an, ln * .62, ln * .13, oval, GRASS[i % 4] * rgb(.85, 1, .95), veins=6, rough=.55, curl=.4)
    w, h = a.cell(3, 3)
    for j in range(3):
        pts = twig(a, w * .5 + (j - 1) * 9, 1, np.pi / 2 - (j - 1) * .16, h * (.92 - .10 * abs(j - 1)), -(j - 1) * .25, 24, .01)
        seedhead(a, pts, w * .15, rgb(.235, .185, .095))
    a.finish()


def plume(a, pts, size):
    n = len(pts)
    a.stem(pts, 2.6, 1.0, rgb(.165, .140, .070))
    for i in range(int(n * .70), n):
        f = (i - n * .70) / (n * .30)
        for _ in range(9):
            sg = 1 if a.rng.random() < .68 else -1                   # plumes hang to the lee side
            an = heading(pts, i) + sg * a.rng.uniform(.15, .75)
            a.leaf(*pts[i], an, size * (1.05 - .55 * f) * a.rng.uniform(.5, 1), 2.0, lambda k: np.maximum(np.sin(np.pi * k), 0) ** .5,
                   rgb(.235, .190, .135) * a.rng.uniform(.65, 1.35), bend=sg * .2, veins=0, trans=.8, rough=.9)


def reed():
    a = Atlas("Reed")
    g = np.array([[.074, .096, .034], [.090, .108, .042], [.058, .078, .028], [.110, .100, .046]], np.float32)

    def stand(stalks, plumes):
        w, h = a.w, a.h
        for s in range(stalks):
            x = w * (.5 + (s - (stalks - 1) / 2) * .11) + a.rng.normal(0, 6)
            pts = twig(a, x, 1, np.pi / 2 + a.rng.normal(0, .035), h * a.rng.uniform(.80, .94), a.rng.normal(0, .12), 30, .008)
            if s < plumes:
                plume(a, pts, w * .20)
            else:
                a.stem(pts[:26], 3.2, 1.5, rgb(.140, .135, .058))
            for i in range(3, 24, 2):
                sg = 1 if (i // 2 + s) % 2 else -1
                ln = w * a.rng.uniform(.42, .70) * (1.05 - .4 * i / 26)
                a.leaf(*pts[i], heading(pts, i) + sg * a.rng.uniform(.30, .55), ln, w * .016, lance, g[a.rng.integers(4)], bend=sg * a.rng.uniform(.10, .45),
                       veins=0, rough=.55, fold=.5)

    for i in range(4):
        a.cell(0, i, h=3)
        stand(4 if i < 2 else 5, (4, 3, 0, 0)[i])
    w, h = a.cell(3, 0)
    for j in range(4):
        a.leaf(w * (j + .5) / 4, 1, np.pi / 2, h * .965, w * .10, lance, g[j], veins=0, rough=.55, fold=.55)
    w, h = a.cell(3, 1)
    plume(a, twig(a, w * .5, 1, np.pi / 2, h * .93, -.25, 40, .006), w * .30)
    for i in (2, 3):
        a.cell(3, i)
        tuft(a, 30, .95, 9.0, .75, g, lean=.45)
    a.finish()


ALL = dict(Leaf_Broad=leaf_broad, Leaf_Willow=leaf_willow, Leaf_Pine=leaf_pine, Leaf_Bamboo=leaf_bamboo,
           Leaf_Persimmon=leaf_persimmon, Leaf_Maple=leaf_maple, Grass_Blade=grass_blade, Reed=reed)
