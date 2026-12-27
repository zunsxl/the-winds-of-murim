"""Original seamless material tiles for the second Shuangjin pass. Python 3.12, no Blender.

    python -B tiles.py [Hemp Silk ...] [--size 2048] [--workers 5]

Every tile is drawn in code from fixed seeds. Colour tiles are near-white
detail that a dye multiplies. Normal maps are OpenGL +Y with their slope taken
from a height in millimetres, so relief stays true at the width in tiles.json.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import zlib

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

import core

TAU = 2. * np.pi


class Field:
    """Periodic helpers on a square tile. x runs right and y runs up, both 0 to 1."""

    def __init__(self, name, size, width):
        self.n, self.width = size, width
        self.rng = np.random.default_rng(zlib.crc32(name.encode()))
        t = (np.arange(size, dtype='f') + .5) / size
        self.x, self.y = np.meshgrid(t, t[::-1])

    def noise(self, nx, ny=None, octaves=1, gain=.5):
        """Smooth periodic noise with nx by ny cells, about -1 to 1."""
        ny = ny or nx
        out = np.zeros((self.n, self.n), 'f')
        total = 0.
        for k in range(octaves):
            a, b = min(nx << k, self.n), min(ny << k, self.n)
            grid = self.rng.standard_normal((b, a)).astype('f')
            zoom = ndi.zoom(np.pad(grid, 3, mode='wrap'), (self.n / b, self.n / a), order=3,
                            mode='grid-wrap', grid_mode=True)
            i, j = round(3 * self.n / b), round(3 * self.n / a)
            out += gain**k * zoom[i:i + self.n, j:j + self.n]
            total += gain**(2 * k)
        return out / np.sqrt(total) * .8

    def white(self):
        return self.rng.standard_normal((self.n, self.n)).astype('f')

    def blur(self, a, mm):
        s = np.broadcast_to(np.asarray(mm, 'f'), 2) * self.n / (self.width * 1000.)
        return ndi.gaussian_filter(a, s, mode='wrap')

    def per(self, count, spread=1.):
        """One random value for each of `count` threads."""
        return self.rng.standard_normal(count).astype('f') * spread

    def spots(self, count, low, high):
        """Periodic distance in millimetres to scattered points, with each point's own size."""
        pts = self.rng.random((count, 2))
        size = self.rng.uniform(low, high, count)
        near = np.full((self.n, self.n), 9., 'f')
        texel = self.width * 1000. / self.n
        for (px, py), s in zip(pts, size):
            # Only distances under two radii matter, so stamp a small wrapped window.
            reach = int(2. * s / texel) + 2
            cx, cy = int(px * self.n), int((1. - py) * self.n)
            k = np.arange(-reach, reach + 1)
            r = np.hypot(*np.meshgrid(k, k)).astype('f') * texel / s
            window = np.ix_((cy + k) % self.n, (cx + k) % self.n)
            near[window] = np.minimum(near[window], r)
        return near


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0., 1.)
    return t * t * (3. - 2. * t)


def normal(height, width):
    """Tangent normals from a periodic height in millimetres."""
    step = width * 1000. / height.shape[1]
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2. * step)
    dy = (np.roll(height, 1, 0) - np.roll(height, -1, 0)) / (2. * step)
    n = np.stack((-dx, -dy, np.ones_like(dx)), -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def reed(f, count, pitch):
    """Thread number across the tile when no two threads are quite the same width.

    An even pitch beats against the pixels of a screen and shows as moire.
    """
    step = np.exp(pitch * f.rng.standard_normal(count) + .4 * pitch * np.repeat(f.rng.standard_normal(count // 4 + 1), 4)[:count])
    edge = np.r_[0., np.cumsum(step)] * count / step.sum()
    return lambda x: np.interp(x * count, edge, np.arange(count + 1.)).astype('f')


def weave(f, warps, wefts, over, crimp, slub=0., wander=.12, gap=.1, ply=0., pitch=0.):
    """Threads that really pass over and under each other.

    `over(i, j)` says whether warp i lies on top of weft j. Returns the height
    in thread radii, a warp mask, the shade between threads, and thread tone.
    """
    # Hand-reeled yarn: each thread drifts sideways and swells along its length.
    bend_u = wander * f.noise(warps // 6, 9) + .6 * wander * f.noise(warps // 2, 26)
    bend_v = wander * f.noise(9, wefts // 6) + .6 * wander * f.noise(26, wefts // 2)
    u, v = reed(f, warps, pitch)(f.x) + bend_u, reed(f, wefts, pitch)(f.y) + bend_v
    i, j = np.floor(u).astype('i') % warps, np.floor(v).astype('i') % wefts
    # One long noise row per thread gives slubs that belong to that thread.
    def along(count, cells):
        table = ndi.gaussian_filter1d(f.rng.standard_normal((count, f.n)).astype('f'),
                                      f.n / cells, axis=1, mode='wrap')
        return table / table.std()
    pos = np.floor(f.x * f.n).astype('i')
    pos_y = np.floor(f.y * f.n).astype('i')
    thick_u = along(warps, 24)[i, pos_y] * .55 + along(warps, 90)[i, pos_y] * .35 + f.per(warps, .5)[i]
    thick_v = along(wefts, 18)[j, pos] * .75 + along(wefts, 70)[j, pos] * .4 + f.per(wefts, .6)[j]
    lump_u = smooth(1.5, 2.7, along(warps, 30)[i, pos_y]) * slub
    lump_v = smooth(1.25, 2.5, along(wefts, 22)[j, pos]) * slub
    half_u = np.clip(.5 - gap + .05 * thick_u + .22 * lump_u, .2, .68)
    half_v = np.clip(.5 - gap + .06 * thick_v + .28 * lump_v, .2, .72)
    du, dv = (u % 1. - .5), (v % 1. - .5)
    round_u = np.sqrt(np.clip(1. - (du / half_u)**2, 0., 1.))
    round_v = np.sqrt(np.clip(1. - (dv / half_v)**2, 0., 1.))
    top = over(i, j)
    # The crossing thread lifts and dips on a cosine between neighbours.
    lift_u = np.where(top, 1., -1.) * np.cos(np.pi * dv)
    lift_v = np.where(top, -1., 1.) * np.cos(np.pi * du)
    h_u = np.where(round_u > 0, round_u * (1. + .5 * lump_u) + crimp * lift_u, -1.6)
    h_v = np.where(round_v > 0, round_v * (1. + .6 * lump_v) + crimp * lift_v, -1.6)
    height = np.maximum(h_u, h_v)
    warp = h_u > h_v
    if ply:
        twist = np.where(warp, np.sin(TAU * (v * 1.6 + du * 1.3)), np.sin(TAU * (u * 1.6 - dv * 1.3)))
        height = height + ply * twist * np.where(warp, round_u, round_v)
    tone = np.where(warp, .55 * thick_u + f.per(warps, .7)[i] + lump_u,
                    .7 * thick_v + f.per(wefts, .9)[j] + lump_v)
    shade = smooth(-1.1, .75, height)
    return height, warp, shade, tone


def quiet(f, a, mm, keep, level=True):
    """Hold back everything wider than a thread, so cloth seen from two metres is one matte colour.

    `keep` is the share of the banding that stays. Colour is scaled and height is shifted.
    """
    wide = f.blur(a, mm)
    mean = wide.mean()
    return a * (mean / wide)**(1. - keep) if level else a - (1. - keep) * (wide - mean)


def slubs(f, count, long, thick):
    """Short thick places in single threads, `long` by `thick` millimetres, 0 to 1. Never two in a line."""
    out = np.zeros((f.n, f.n), 'f')
    mm = f.width * 1000. / f.n
    for k in range(count):
        a, b = long * f.rng.uniform(.5, 1.5), thick * f.rng.uniform(.7, 1.3)
        if k % 3 == 2:
            a, b = b, a * .8
        x, y = f.rng.integers(0, f.n, 2)
        i, j = np.arange(-int(2.2 * b / mm), int(2.2 * b / mm) + 1), np.arange(-int(2.2 * a / mm), int(2.2 * a / mm) + 1)
        blob = np.exp(-(i[:, None] * mm / b)**2 - (j[None] * mm / a)**2) * f.rng.uniform(.4, 1.)
        at = np.ix_((y + i) % f.n, (x + j) % f.n)
        out[at] = np.maximum(out[at], blob)
    return out


def plain(i, j):
    return (i + j) % 2 == 0


def hemp(f):
    # 128 by 120 threads in 160 mm: 1.25 and 1.33 mm each, spun by hand.
    h, warp, shade, tone = weave(f, 128, 120, plain, .5, slub=1., wander=.2, gap=.07, ply=.07, pitch=.2)
    fuzz = f.blur(f.white(), .12)
    fuzz /= fuzz.std()
    hair = f.blur(f.white(), (.1, .9)) + f.blur(f.white(), (.9, .1))
    hair = smooth(1.6, 3.4, hair / hair.std())
    cloud = f.noise(7, 9, 3)
    d = .80 + .10 * (shade - .7) + .062 * tone + .012 * fuzz + .06 * hair + .012 * cloud
    d = d - .16 * (1. - smooth(.0, .5, shade))
    knot = slubs(f, 150, 3.4, .75)
    d = quiet(f, d, .75, .16) * (1. + .055 * knot)
    height = .17 * h + .045 * tone + .02 * fuzz + .05 * hair
    height = quiet(f, height, .9, .25, False) + .05 * knot + .03 * f.noise(20, 26, 2)
    rough = .885 - .035 * (shade - .6) + .012 * fuzz + .02 * cloud
    return d, height, rough, 0., .62 + .38 * shade


def linen(f):
    # 144 by 136 threads in 112 mm: 0.78 and 0.82 mm.
    h, warp, shade, tone = weave(f, 144, 136, plain, .42, slub=.55, wander=.13, gap=.055, ply=.04, pitch=.15)
    fuzz = f.blur(f.white(), .09)
    fuzz /= fuzz.std()
    cloud = f.noise(6, 7, 3)
    d = .85 + .07 * (shade - .75) + .040 * tone + .008 * fuzz + .010 * cloud
    d = d - .10 * (1. - smooth(.0, .5, shade))
    knot = slubs(f, 60, 2.6, .5)
    d = quiet(f, d, .55, .18) * (1. + .035 * knot)
    height = quiet(f, .095 * h + .010 * fuzz, .7, .25, False) + .025 * knot + .02 * f.noise(18, 22, 2)
    rough = .80 - .04 * (shade - .6) + .010 * fuzz + .02 * cloud
    return d, height, rough, 0., .72 + .28 * shade


def twill(i, j):
    return (i - j) % 4 != 0


def quilt(f):
    # Linen face over padding, sewn in 28 mm lozenges with 4 mm running stitches.
    h, warp, shade, tone = weave(f, 184, 176, plain, .42, slub=.4, wander=.12, gap=.055, pitch=.14)
    k = 4.
    wob = .05 * f.noise(6, 6, 2)
    a = (f.x + f.y) * k + wob
    b = (f.x - f.y) * k - .7 * wob
    da, db = abs((a + .5) % 1. - .5), abs((b + .5) % 1. - .5)
    period = f.width * 1000. / k / np.sqrt(2.)
    near = np.minimum(da, db) * period
    puff = (np.sin(np.pi * np.clip(da * 2., 0., 1.) / 2.) * np.sin(np.pi * np.clip(db * 2., 0., 1.) / 2.))**.55
    run = np.where(da < db, b, a) * period / 4.2
    stitch = smooth(.30, .18, abs(run % 1. - .5)) * smooth(.62, .28, near)
    # Small puckers radiate from the pull of each stitch.
    pucker = np.cos(TAU * run) * np.exp(-near / 2.6) * smooth(.0, 1.2, near)
    cloud = f.noise(6, 6, 3)
    d = .865 + .055 * (shade - .75) + .018 * tone - .10 * np.exp(-(near / .9)**2) + .085 * stitch + .012 * cloud
    height = .08 * h + 2.3 * puff + .16 * pucker + .20 * stitch + .22 * f.noise(16, 16, 2) * smooth(.5, 6., near)
    rough = .82 + .03 * np.exp(-(near / 1.2)**2) - .05 * stitch + .02 * cloud
    ao = (.78 + .22 * shade) * (.70 + .30 * smooth(.0, 4.5, near))
    return d, height, rough, 0., ao


def cells(f, across, jitter=.42):
    """Periodic Voronoi: distance to the border between cells, and a value per cell."""
    n = across
    pts = f.rng.uniform(-jitter, jitter, (n, n, 2)).astype('f') + .5
    tone = f.rng.standard_normal((n, n)).astype('f')
    u, v = f.x * n, f.y * n
    i, j = np.floor(u).astype('i'), np.floor(v).astype('i')
    first = np.full(u.shape, 9., 'f')
    second = np.full(u.shape, 9., 'f')
    owner = np.zeros(u.shape, 'f')
    for dj in (-1, 0, 1):
        for di in (-1, 0, 1):
            a, b = (i + di) % n, (j + dj) % n
            q = np.hypot(u - i - di - pts[b, a, 0], v - j - dj - pts[b, a, 1])
            closer = q < first
            second = np.where(closer, first, np.minimum(second, q))
            owner = np.where(closer, tone[b, a], owner)
            first = np.where(closer, q, first)
    return second - first, owner


def leather(f):
    # Ox hide: 1.3 mm pebbles, open pores, soft creases across the stretch.
    edge, tone = cells(f, 176, .46)
    fine, _ = cells(f, 260, .46)
    pebble = smooth(.02, .42, edge)
    # Fine lines in short runs. Large creases come from the wide Hide tile, so none may cross the whole tile here.
    crease = f.noise(14, 40, 2)
    ridge = 1. - np.clip(abs(crease) / .11, 0., 1.)
    ridge *= smooth(.1, .9, f.noise(11, 12, 2))
    pore = smooth(.8, .2, f.spots(520, .35, .75))
    # Rubbed places have no direction. Long ones read as birch bark.
    scuff = smooth(.7, 2.2, .8 * f.noise(20, 19, 4) + .6 * f.noise(6, 6))
    cloud = f.noise(5, 5, 4)
    d = .815 + .05 * (pebble - .6) + .012 * tone - .07 * ridge - .06 * pore + .055 * scuff + .020 * cloud
    height = .034 * pebble + .012 * smooth(.02, .4, fine) - .09 * f.blur(ridge, .25) - .06 * pore \
        + .10 * f.noise(9, 12, 3)
    rough = .555 - .06 * pebble + .10 * ridge + .045 * cloud + .10 * scuff
    return d, height, rough, 0., 1. - .30 * (1. - pebble) - .22 * ridge


def lacquer(f):
    # Brushed coats rubbed back: long shallow waves, dust nibs and hairline scratches.
    brush = f.noise(120, 3, 2)
    wave = f.noise(6, 5, 3)
    nib = smooth(1., .3, f.spots(150, .25, .6))
    scratch = np.zeros_like(f.x)
    for _ in range(46):
        a = f.rng.uniform(-.35, .35) + (np.pi / 2 if f.rng.random() < .25 else 0.)
        half, power = f.rng.uniform(.02, .14), f.rng.uniform(.3, 1.)
        t = np.linspace(-1., 1., int(half * f.n * 3))
        bow = f.rng.uniform(-.06, .06) * half * t * t
        col = ((f.rng.random() + half * t * np.cos(a) - bow * np.sin(a)) * f.n).astype('i') % f.n
        row = ((f.rng.random() + half * t * np.sin(a) + bow * np.cos(a)) * f.n).astype('i') % f.n
        np.maximum.at(scratch, (row, col), (power * (1. - t * t)).astype('f'))
    scratch = np.clip(ndi.gaussian_filter(scratch, .7, mode='wrap') * 2.2, 0., 1.)
    rub = smooth(.2, 1.5, f.noise(6, 7, 3))
    d = .90 + .018 * wave + .008 * brush + .05 * scratch + .035 * rub
    height = .008 * brush + .10 * wave + .03 * nib - .018 * scratch
    rough = .29 + .02 * wave + .015 * brush + .14 * scratch + .10 * rub + .1 * nib
    return d, height, rough, 0., 1. - .15 * nib


def iron(f):
    # Forged plate, blackened by fire and oil, then rubbed bright by use.
    # A plate is only 50 mm wide: relief stays calm, and gloss carries the variation.
    edge, tone = cells(f, 5, .40)
    dish = f.blur(smooth(0., .7, edge), 2.6)
    pit = smooth(1., .15, f.spots(260, .2, .7)) * smooth(0., 1.2, f.noise(7, 7, 2))
    grain = f.blur(f.white(), (1.6, .07))
    grain /= grain.std()
    scratch = f.blur(f.white(), (.05, 2.6)) + .7 * f.blur(f.white(), (2.2, .05))
    scratch = smooth(2.0, 4.0, scratch / scratch.std())
    # Black scale holds in broad islands with soft shores. Between them the metal is bare.
    scale = smooth(-1.3, 1.3, f.noise(5, 5, 2) + .12 * f.noise(40, 40, 2))
    bare = (1. - scale) * smooth(.3, .8, dish)
    d = .80 - .10 * scale + .05 * bare + .022 * grain + .16 * scratch * (.4 + .6 * bare) - .20 * pit
    # Oil and age leave a faint brown bloom. Any more, and lighter plates look like tanned hide.
    colour = np.stack((d * (1.01 + .015 * scale + .10 * pit), d, d * (.990 - .015 * scale - .12 * pit)), -1)
    height = .20 * dish + .007 * grain - .010 * scratch - .08 * pit + .012 * scale
    rough = .37 + .20 * scale - .05 * bare + .16 * pit + .026 * grain - .07 * scratch
    metal = 1. - .35 * pit
    return colour, height, rough, metal, 1. - .3 * pit


def bronze(f):
    # Cast bronze: soft casting skin, dark patina in the hollows, brown-gold rub.
    skin = f.noise(26, 26, 4)
    pit = smooth(1., .2, f.spots(300, .2, .7))
    patina = smooth(-.4, 2.0, f.noise(17, 17, 4) - .3 * skin)
    grain = f.blur(f.white(), (1.4, .1))
    grain /= grain.std()
    d = .86 + .03 * skin + .015 * grain - .20 * patina - .18 * pit
    colour = np.stack((d * (1. - .05 * patina), d, d * (1. + .03 * patina)), -1)
    height = .06 * skin - .08 * pit + .004 * grain
    rough = .38 + .03 * skin + .20 * patina + .15 * pit + .02 * grain
    return colour, height, rough, 1. - .4 * patina * smooth(.4, .9, patina) - .3 * pit, 1. - .25 * pit


def timber(f):
    # Grain runs up V: growth lines, ray flecks, pores and a few drying checks.
    drift = .035 * f.noise(3, 2, 2) + .008 * f.noise(9, 4)
    ring = (f.x + .35 * drift) * 19.
    phase = ring % 1.
    late = smooth(.30, .92, phase) * smooth(1., .955, phase)
    fibre = f.blur(f.white(), (5., .08))
    fibre /= fibre.std()
    pore = f.blur(f.white(), (1.4, .10))
    pore = smooth(1.5, 2.6, pore / pore.std()) * (1. - .6 * late)
    split = f.x + .006 * f.noise(4, 3, 2)
    check = smooth(.0016, .0004, abs((split * 5. + .3) % 1. - .5) / 5.) * smooth(.5, 1.3, f.noise(5, 3, 2))
    polish = f.noise(5, 5, 3)
    d = .85 - .15 * late + .026 * fibre - .13 * pore - .35 * check + .02 * polish
    height = .10 * late + .022 * fibre - .10 * pore - .45 * check + .10 * f.noise(6, 4, 2)
    rough = .60 + .05 * fibre * .4 - .07 * late + .10 * pore + .2 * check + .05 * polish
    return d, height, rough, 0., 1. - .3 * pore - .5 * check


def rope(f):
    """Laid rope that runs up V. One tile is one rope wide in U, so a tube wraps once."""
    # Three strands, right-hand lay at 45 degrees.
    turns, strands = 3, 3
    lay = f.x * strands + f.y * turns
    s = lay % 1. - .5
    which = np.floor(lay).astype('i') % strands
    body = np.sqrt(np.clip(1. - (s / .5)**2, 0., 1.))
    # Yarns lean back against the lay, so on the outside they run along the rope.
    twist = np.sin(TAU * (24. * f.x + 3. * f.y) + .9 * f.noise(12, 5))
    yarn = .5 + .5 * twist
    fibre = f.blur(f.white(), (1.5, .09))
    fibre /= fibre.std()
    hair = f.blur(f.white(), (.5, .5))
    hair = smooth(1.6, 3., hair / hair.std())
    tone = f.per(strands, .5)[which] + f.noise(3, 30, 2)
    d = .80 + .10 * (body - .6) + .055 * (yarn - .5) + .03 * fibre + .02 * tone + .03 * hair
    d = d - .22 * (1. - smooth(.05, .5, body))
    height = 1.55 * body + .16 * yarn * body + .035 * fibre
    rough = .87 + .02 * fibre - .03 * body
    return d, height, rough, 0., .45 + .55 * smooth(.05, .75, body)


def ceramic(f):
    # Celadon glaze: a deep even coat, fine crackle, iron flecks and pinholes.
    edge, _ = cells(f, 13, .45)
    small, _ = cells(f, 31, .45)
    crack = np.maximum(smooth(.022, .004, edge), .55 * smooth(.035, .006, small) * smooth(-.2, .6, f.noise(5, 5, 2)))
    pool = .35 * f.noise(5, 6, 3)
    fleck = smooth(1., .3, f.spots(120, .18, .5))
    hole = smooth(1., .4, f.spots(60, .25, .5))
    d = .90 + .03 * pool - .17 * crack - .25 * fleck - .15 * hole
    height = .035 * f.noise(7, 7, 2) + .008 * f.noise(60, 60) - .012 * crack - .10 * hole
    rough = .19 + .03 * pool + .10 * crack + .2 * hole
    return d, height, rough, 0., 1. - .3 * hole


from tiles_silk import brocade, damask, medallions, silk  # noqa: E402

# Name: painter, real width of the tile in metres, what it is.
TILES = {
    'Hemp': (hemp, .160, 'hand-spun hemp or ramie, plain weave with slubs'),
    'Linen': (linen, .112, 'finer linen, plain weave'),
    'Silk': (silk, .108, 'silk twill with uneven weft'),
    'Brocade': (brocade, .108, 'silk with small woven medallions, for jackets and trims'),
    'Damask': (damask, .240, 'silk with a large woven vine, for robes'),
    'Quilt': (quilt, .150, 'linen quilted in lozenges with running stitches'),
    'Leather': (leather, .150, 'ox hide with pebbles, pores and creases'),
    'Lacquer': (lacquer, .200, 'rubbed lacquer with brush waves and hairline scratches'),
    'Iron': (iron, .160, 'forged iron with hammer facets and fire scale'),
    'Bronze': (bronze, .120, 'cast bronze with patina'),
    'Timber': (timber, .160, 'plain-sawn timber, grain up V'),
    'Rope': (rope, .048, 'three-strand laid rope up V, one wrap in U'),
    'Ceramic': (ceramic, .140, 'crackled celadon glaze'),
}
from tiles_cards import CARDS  # noqa: E402
from tiles_drape import DRAPES, make as drape  # noqa: E402


def write(name, tag, data):
    a = np.rint(np.clip(data, 0., 1.) * 255.).astype('uint8')
    Image.fromarray(a).save(core.MAPS / f'T_SJ2_{name}_{tag}.png', compress_level=4)


def make(job):
    name, size = job
    core.MAPS.mkdir(parents=True, exist_ok=True)
    if name in CARDS:
        return CARDS[name][0](name, size)
    if name in DRAPES:
        return drape(name, size)
    painter, width, _ = TILES[name]
    f = Field(name, size, width)
    colour, height, rough, metal, ao = painter(f)
    if colour.ndim == 2:
        colour = np.repeat(colour[..., None], 3, -1)
    write(name, 'D', colour)
    write(name, 'N', normal(height.astype('f'), width) * .5 + .5)
    write(name, 'ORM', np.stack([np.broadcast_to(np.asarray(c, 'f'), f.x.shape) for c in (ao, rough, metal)], -1))
    linear = np.where(colour > .04045, ((np.clip(colour, 0, 1) + .055) / 1.055)**2.4, colour / 12.92)
    return name, {'width_m': width, 'about': TILES[name][2], 'maps': ['D', 'N', 'ORM'],
                  'mean_linear': [round(float(v), 4) for v in linear.reshape(-1, 3).mean(0)],
                  'mean_rough': round(float(np.mean(rough)), 3)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('names', nargs='*', help='Leave empty for all')
    ap.add_argument('--size', type=int, default=2048)
    ap.add_argument('--workers', type=int, default=5)
    args = ap.parse_args()
    names = args.names or [*TILES, *DRAPES, *CARDS]
    path = core.MAPS / 'tiles.json'
    made = {}
    with ProcessPoolExecutor(min(args.workers, len(names))) as pool:
        # The torn edge is cut from the finished hemp, so cards follow the weaves.
        for group in ([n for n in names if n not in CARDS], [n for n in names if n in CARDS]):
            made.update(pool.map(make, [(n, args.size) for n in group]))
    table = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
    table.update(made)
    path.write_text(json.dumps(dict(sorted(table.items())), indent=1), encoding='utf-8')
    print('TILES', ', '.join(made))


if __name__ == '__main__':
    main()
