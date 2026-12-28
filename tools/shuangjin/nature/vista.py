"""Everything beyond the survey terrain, 0.5 to 6.5 km, as real eroded land on one height function.

The mesh is polar about the city so silhouettes keep an even screen density, welded to the survey edge, and split into
four depth layers and compass sectors. Slopes hidden from every review camera and from the highest inspection height are
left out. A slope is hidden only if real land stands before it at each of those eyes.
"""
from __future__ import annotations

import math
import zlib
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from scipy.ndimage import binary_dilation, gaussian_filter1d, map_coordinates

from tools.shuangjin.common.frame import CENTRE, load_city, world_bl
from tools.shuangjin.nature.geo import CACHE, Flora, _hash, cells2, fbm3, noise3, p2, ridged3, smooth, unit
from tools.shuangjin.nature.rocks import cube_sphere

BANDS = (("Near", 1250.0), ("Ridge1", 2400.0), ("Ridge2", 4000.0), ("Ridge3", 6500.0))
COAST = [(-7000, -2900), (-4200, -2300), (-2600, -1350), (-1500, -900), (-900, -640), (-420, -400)]
SOUTH = [(630.156, 895.391), (760, 1180), (720, 1420), (560, 1600), (700, 1850), (1100, 2100), (1500, 2700), (1700, 3500), (2300, 4300), (3200, 5200), (4000, 7000)]
WARD = (-985.0, 330.0)      # Lantern Ward, plan metres
ROAD = [(251, -23), (190, -120), (120, -225), (40, -330), (-70, -470), (-150, -640), (-330, -780), (-520, -960), (-800, -1120), (-1150, -1330), (-1600, -1600), (-2200, -1800)]


# Two islands closing the court's view to the beacon (SJ-03). Crest height is an angle above the horizon at the court eye, by
# compass bearing. Roofs on the headland already reach 4.0 to 4.4 deg, so the land shows by rising on both flanks. It dips
# behind the solid tower base (213.6 deg, frame opens at 4.0 deg) and never reaches the brazier (5.06 deg).
COURT = (291.0, 259.0, 11.6)
BEACON_RIDGES = (
    # distance, half width, seed, ((bearing, crest angle), ...)
    (2300.0, 520.0, 101, ((186, 0), (190, 1.2), (195, 2.9), (200, 4.3), (203.5, 4.85), (206, 4.8), (208.5, 4.35), (210.5, 3.8), (212.3, 3.35), (215, 2.9), (219, 2.2), (228, 0))),
    (1500.0, 360.0, 102, ((210, 0), (212, 1.6), (214, 2.8), (215.6, 3.45), (217.5, 4.1), (220, 4.65), (222.5, 4.8), (225.5, 4.3), (229, 3.0), (235, 1.2), (239, 0))),
)


def beacon_ridges(e, s):
    """Height of the two islands, and 0..1 where they are land."""
    dx, dy = e - COURT[0], s - COURT[1]
    d = np.hypot(dx, dy)
    b = np.degrees(np.arctan2(dx, -dy)) % 360
    out, on = np.full(d.shape, -9.0), np.zeros(d.shape)
    for far, wide, seed, line in BEACON_RIDGES:
        x, y = np.array(line, float).T
        ang = np.interp(b, x, y, left=0, right=0)
        for k in (-1.1, 1.1):  # round the corners of the profile
            ang = ang + np.interp(b + k, x, y, left=0, right=0)
        ang = ang / 3
        crest = far + 170 * noise3(p2(b / 6.5, 0 * b, seed), seed)
        w = wide * (1 + .42 * fbm3(p2(e / 420, s / 420, seed), 3, seed)) * smooth(-.2, 2.2, ang)
        t = (d - crest) / np.maximum(w, 1)
        body = np.clip(1 - np.abs(t), 0, 1)
        top = COURT[2] + crest * np.tan(np.radians(ang))
        h = -7 + (top + 7) * body ** .85 * (1 + .10 * (1 - body) * fbm3(p2(e / 210, s / 210, 2), 3, seed + 3))
        out = np.maximum(out, np.where(ang > .02, h, -9))
        on = np.maximum(on, smooth(0, .06, body) * (ang > .02))
    return out, on


def cells3(p, seed=0, jitter=.85):
    """Worley cells in space: (distance to the nearest centre, its hash 0..1).

    A pattern drawn in plan hangs down a steep face in stripes. One cut out of space keeps its shape at any slope."""
    p = np.asarray(p, float)
    i = np.floor(p).astype(np.int64)
    f1, best = np.full(p.shape[:-1], 9.0), np.zeros(p.shape[:-1], np.int64)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                j = i + (dx, dy, dz)
                h = _hash(j[..., 0], j[..., 1], j[..., 2], seed)
                at = np.stack([h & 0x3FF, (h >> 10) & 0x3FF, (h >> 20) & 0x3FF], -1) / 1024.0
                d = np.linalg.norm(j + .5 + (at - .5) * jitter - p, axis=-1)
                near = d < f1
                f1, best = np.where(near, d, f1), np.where(near, h, best)
    return f1, (_hash(best, best * 0 + 3, best * 0 + 5, seed) & 0xFFFF) / 65536.0


def buttress(u, v, rng, sides=6):
    """Distance from a crest measured by the planes of a broken pyramid, 1 at the unit ellipse. Real rock parts along a few
    joints, so a mountain shows large faces that catch the light one by one and not the round flank of a cone."""
    a = (np.arange(sides) + rng.uniform(-.34, .34, sides)) * 2 * math.pi / sides + rng.random() * 2 * math.pi
    c = rng.uniform(.84, 1.10, sides)
    d = np.max([(u * math.cos(t) + v * math.sin(t)) / k for t, k in zip(a, c)], axis=0)
    return .92 * d + .08 * np.hypot(u, v)


# Joint sets of the high rock: direction (east, south, up), spacing and depth in metres.
JOINTS = (((.86, .31, .16), 390, 104), ((-.35, .88, .14), 450, 112), ((.62, -.60, .15), 235, 46), ((-.86, -.30, .10), 158, 20),
          ((.24, .88, .10), 118, 10))


def folds(q):
    """Relief made of flat pieces. Every joint set folds the rock to and fro like a paper fan and the sum of them breaks it into
    planes that meet along straight creases. Smooth noise of the same size rounds every summit into a dome."""
    q = q + 46 * np.stack([noise3(q / 760, k) for k in (184, 185, 186)], -1)
    out = 0.
    for k, (way, gap, deep) in enumerate(JOINTS):
        t = q @ np.array(way) / gap + .37 * k
        out = out + deep * (.5 - 2 * np.abs(t - np.floor(t) - .5))
    return out


def strata(e, s, h, on):
    """Tilted beds across the high rock: ledges that cut the fall line, broken by faults. on is 0..1."""
    q = np.stack([e, s, h], -1)
    # A row of the grid climbs some 40 m on these faces. Anything smaller would come out as ribs down the fall line.
    fault = 40 * noise3(q / [330, 360, 210], 171)
    t = (h + .17 * e - .24 * s + fault) / 168 * 2 * math.pi
    hold = smooth(-.35, .30, noise3(q / [520, 460, 210], 173))              # a ledge runs out, then another begins
    return on * (20 * hold * np.sin(t) + folds(q))


def _massif(crests, x, y, dx=0., dy=0., foot=.9):
    """Height of one group of crests, each with three lower shoulders that lean on it and have faces of their own."""
    ridge = np.zeros_like(x, dtype=float)
    # Both groups face the city across the line of the crest, so the notches run mostly east and west.
    cut = lambda ew, sn, seed: np.clip(1 - np.abs(noise3(p2(x / ew + .4 * y / sn, y / sn, seed), seed)) / .34, 0, 1)  # noqa: E731
    notch = cut(520, 96, 191) + .4 * cut(260, 45, 192)
    for k, (ce, cs, width, length, rise, skew) in enumerate(crests):
        rng = np.random.default_rng((1660, len(crests), k))
        v = (y + dy - cs) / length
        u = (x + dx - ce + skew * (y + dy - cs)) / width
        parts = [(0., 0., 1., 1.)] + [(.52 * math.cos(a), .52 * math.sin(a), rng.uniform(1.0, 1.35), rng.uniform(.60, .74))
                                      for a in rng.random() * 6.28 + np.arange(3) * 2.1 + rng.uniform(-.5, .5, 3)]
        for pu, pv, steep, tall in parts:
            # A shoulder is little steeper than the crest it leans on. Scaled down whole it stood out as a needle.
            t = np.clip(tall - .74 * steep * buttress(u - pu, v - pv, rng), 0, 1)
            # Steep in the rock and slack in the scree. The foot runs out into the woods farther in some places than others.
            # The crest itself is a short horn, broken by notches that cut right through it. Seen against the sky it is all there is.
            horn = .040 * np.exp((t - tall) / .07) - .058 * smooth(tall - .42, tall - .10, t) * notch
            ridge = np.maximum(ridge, rise * np.maximum(t + horn, 0) ** (1.04 + foot * smooth(.52, .04, t)))
    return ridge


def coastal_spurs(e, s, h, land, r):
    """Branching escarpments above the east road and on the distant shore beyond Lantern Ward."""
    # East, south, radii, crest height in plan metres, and the drift of the spine across its fall line.
    eastern = (
        (3190, 815, 355, 450, 1000, .22), (3030, 532, 350, 480, 874, -.25),
        (3045, 1810, 420, 575, 625, .38), (2850, 2000, 295, 350, 865, .12),
        (2450, 2280, 360, 365, 650, .52), (2080, 2820, 305, 605, 530, .2),
    )
    western = (
        (-5430, 980, 570, 775, 635, -.14), (-5260, 580, 380, 540, 850, -.31),
        (-5680, -350, 495, 755, 660, .41), (-5440, -1090, 530, 520, 1195, .29),
        (-5170, -1460, 360, 470, 780, .17), (-4720, -2800, 590, 615, 935, .39),
        (-4390, -3150, 710, 755, 680, .22),
    )
    # The east folds end inland. The west can only rise out of existing high land on the far shore.
    east = smooth(2460, 2780, r) * smooth(3940, 3660, r) * smooth(125, 640, land)
    west = smooth(4700, 5250, r) * smooth(6390, 6050, r) * smooth(26, 78, h)
    keep = h.copy()
    for weight, crests, use in ((east, eastern, (east > 0) & (e > 1450)),
                                 (west, western, (west > 0) & (e < -3050))):
        if not use.any():
            continue
        x, y = e[use], s[use]
        # First the plain masses, then the same again bent by noise that knows the height. Noise drawn in plan alone changes
        # along the contour but hardly down a steep face, and hangs from the crest like the folds of a curtain.
        bare = _massif(crests, x, y)
        q = lambda a, b, c: np.stack([x / a, y / b, bare / c], -1)  # noqa: E731
        ridge = _massif(crests, x, y, 40 * fbm3(q(340, 390, 230), 3, 163), 42 * fbm3(q(480, 360, 260), 3, 164), .9 + .8 * fbm3(q(210, 230, 170), 2, 166))
        keep[use] = np.maximum(h[use], ridge * weight[use] * (.95 + .07 * ridged3(q(195, 250, 160), 2, 165)))
    return keep


def coast_line():
    main = load_city()["water"]["shore"]["mainland"]
    p = np.array(main, float)
    # the survey ring runs from the south-east point round the city; keep the part that is a shoreline
    a = int(np.argmin(np.hypot(p[:, 0] - 350, p[:, 1] - 598)))
    p = np.roll(p, -a, 0)
    b = int(np.argmin(np.hypot(p[:, 0] + 420, p[:, 1] + 400)))
    shore = p[:b + 1]
    tail = p[b + 1:]
    se = int(np.argmin(np.hypot(tail[:, 0] - 630.156, tail[:, 1] - 895.391))) if len(tail) else 0
    south = tail[se:] if len(tail) else np.zeros((0, 2))
    return np.vstack([np.array(COAST, float), shore[::-1], south[::-1] if len(south) else np.zeros((0, 2)), np.array(SOUTH, float)])


def seg_distance(e, s, line):
    """Distance to a polyline and side (positive on the right of travel in plan axes)."""
    e, s = np.asarray(e, float), np.asarray(s, float)
    best = np.full(e.shape, 1e12)
    side = np.zeros(e.shape)
    for a, b in zip(line, line[1:]):
        d = b - a
        L = float(d @ d)
        if L < 1e-9:
            continue
        t = np.clip(((e - a[0]) * d[0] + (s - a[1]) * d[1]) / L, 0, 1)
        q = (e - a[0] - t * d[0]) ** 2 + (s - a[1] - t * d[1]) ** 2
        cr = d[0] * (s - a[1]) - d[1] * (e - a[0])
        near = q < best - 1e-6
        best, side = np.where(near, q, best), np.where(near, cr, side)
    return np.sqrt(best), side


def gullies(e, s, gx, gy, scale, amp, octaves, seed):
    """Branching drainage: stripes laid along the fall line of the accumulated slope, cell by cell."""
    h = np.zeros_like(e)
    f = 1.0 / scale
    fade0 = smooth(.02, .22, np.hypot(gx, gy))
    for o in range(octaves):
        g = np.hypot(gx, gy) + 1e-6
        tx, ty = -gy / g, gx / g
        x, y = e * f, s * f
        ix, iy = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
        c = si = w = 0.0
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                q = _hash(ix + dx, iy + dy, ix * 0 + o, seed)
                px = x - (ix + dx + (q & 0xFFFF) / 65536.0)
                py = y - (iy + dy + (q >> 16) / 65536.0)
                k = np.exp(-(px * px + py * py) * 2.4)
                ph = (px * tx + py * ty) * 2 * math.pi * .95 + ((q >> 8) & 0xFF) / 255.0 * .8
                c, si, w = c + k * np.cos(ph), si + k * np.sin(ph), w + k
        c, si = c / w, si / w
        a = amp * .4 ** o
        h = h + a * (1 - np.abs(1 - (.5 + .5 * c)) ** 1.4 * 2 + .4) * fade0
        gx = gx - si * tx * a * f * 5.2 * fade0
        gy = gy - si * ty * a * f * 5.2 * fade0
        f *= 2.05
    return h


class Land:
    def __init__(self):
        from tools.shuangjin.survey import ground
        self.ground = ground
        self.coast = coast_line()
        self.ext = ground.EXTENT
        self.grid = np.arange(-7400, 7601, 25.0)
        self.sdf = self._sdf()

    def _sdf(self):
        """Signed distance to the shore on a 25 m lattice, positive inland."""
        key = zlib.crc32(self.coast.round(2).tobytes())
        path = CACHE.parent / f"coast_{key}.npy"
        if path.is_file():
            return np.load(path)
        e, s = np.meshgrid(self.grid, self.grid)
        d, side = seg_distance(e, s, self.coast)
        out = np.where(side < 0, d, -d)
        path.parent.mkdir(parents=True, exist_ok=True)
        np.save(path, out)
        return out

    def inland(self, e, s):
        x, y = (np.asarray(e, float) + 7400) / 25, (np.asarray(s, float) + 7400) / 25
        return map_coordinates(self.sdf, [np.clip(y, 0, 600), np.clip(x, 0, 600)], order=1)

    def base(self, e, s):
        """Broad landform. Each range is a chain of crests laid across the view, higher as it recedes."""
        land = self.inland(e, s)
        land = land + 70 * fbm3(p2(e / 420, s / 420), 3, 5)
        r = np.hypot(e - CENTRE[0], s - CENTRE[1])
        az = np.arctan2(s - CENTRE[1], e - CENTRE[0])   # 0 east, + south
        north_flat = smooth(-1.05, -1.6, az) * smooth(-3.2, -2.6, az)   # Goldrice delta opens to the north-west
        w1 = 260 * fbm3(p2(e / 1500, s / 1500), 2, 21)
        w2 = 260 * fbm3(p2(e / 1500, s / 1500), 2, 22)
        x, y = e + w1, s + w2
        n1 = .5 + .7 * fbm3(p2(x / 680, y / 680), 2, 31)
        n2 = .5 + .75 * fbm3(p2(x / 1200, y / 1200), 2, 32)
        n3 = .45 + .8 * fbm3(p2(x / 1800, y / 1800), 3, 33)
        crest = lambda c, width, wob, sd: np.exp(-(((r + wob * noise3(p2(az * 2.6, 0 * az, sd), sd)) - c) / width) ** 2)
        h = 14 + 24 * smooth(0, 900, land)
        h = h + 105 * crest(900, 330, 260, 41) * np.clip(n1, .1, 1.3)
        east = 1 + .55 * smooth(1.35, .5, np.abs(az + .1))  # the survey hill already stands 100 m high there
        h = h + 235 * east * crest(1850, 430, 420, 42) * np.clip(n2, .12, 1.3)
        h = h + 420 * east * crest(3150, 620, 520, 43) * np.clip(n3, .15, 1.3)
        h = h + 720 * (.5 + .5 * east) * crest(5300, 900, 500, 44) * np.clip(.5 + .75 * fbm3(p2(x / 2300, y / 2300), 4, 34), .2, 1.25)
        flat = 3.2 + 2.2 * fbm3(p2(e / 260, s / 260), 2, 51)
        far_rise = 1 - north_flat * (1 - .75 * smooth(2600, 5200, r))
        h = flat + (h - flat) * far_rise
        shore = smooth(-20, 520 + 260 * np.abs(noise3(p2(e / 900, s / 900), 6)), land)
        low = 2.2 + 3.0 * smooth(0, 60, land)
        h = np.where(land > 0, low + (h - low) * shore, 1.2 - 7 * smooth(0, 130, -land))
        # opposite shore of the estuary and its islands, a pale rim rather than a wall
        ox = 4700 + 500 * noise3(p2(s / 2100, 0 * s), 61)
        rim = smooth(-ox + 700, -ox - 900, e - .18 * s)
        h = np.maximum(h, -7 + rim * (26 + 230 * np.clip(.42 + .8 * fbm3(p2(e / 1500, s / 1300), 4, 62), 0, 1.2)))
        for (ie, is_, rx, ry, top, rot) in ((-2350, 1500, 520, 170, 74, .5), (-2900, -180, 700, 210, 58, -.12), (-1650, 2350, 340, 150, 52, .8), (-3500, 2600, 800, 260, 120, .35)):
            c, sn = math.cos(rot), math.sin(rot)
            u, v = ((e - ie) * c + (s - is_) * sn) / rx, (-(e - ie) * sn + (s - is_) * c) / ry
            q = 1 - np.hypot(u, v) + .28 * fbm3(p2(e / 240, s / 240), 3, 63)
            h = np.maximum(h, -7 + (top + 7) * smooth(0, .95, q) ** 1.25 * (.75 + .5 * fbm3(p2(e / 300, s / 300), 3, 64)) + 9 * smooth(-.02, .08, q))
        # Lantern Ward sits on a low spit with one wooded knoll behind it
        u, v = (e - WARD[0]), (s - WARD[1])
        q = 1 - np.hypot(u / 120, v / 330) + .22 * fbm3(p2(e / 110, s / 110), 3, 65)
        h = np.maximum(h, -7 + 9.6 * smooth(0, .22, q) + 3.5 * smooth(.2, .8, q))
        q = 1 - np.hypot((e - WARD[0] + 190) / 170, (s - WARD[1] + 60) / 260) + .25 * fbm3(p2(e / 120, s / 120), 3, 66)
        h = np.maximum(h, -7 + 9 * smooth(0, .2, q) + 31 * smooth(.1, .95, q))
        # delta bars, mostly drowned
        bar = fbm3(p2((e * .9 + s * .3) / 640, (s - .3 * e) / 150), 3, 71)
        near_nw = smooth(900, 200, np.abs(land + 420)) * smooth(-700, -1400, s + .6 * e + 700)
        h = np.maximum(h, np.where(land < 0, -4.5 + 9.5 * smooth(.12, .42, bar) * near_nw, -9))
        h = np.maximum(h, beacon_ridges(e, s)[0])
        return coastal_spurs(e, s, h, land, r), land

    def field_mask(self, e, s, h, land):
        """Paddies on the Goldrice flats."""
        m = smooth(26, 14, h) * smooth(15, 60, land) * smooth(-60, -240, s + .25 * np.maximum(e - 100, 0))
        return m

    def height(self, e, s, detail=True, seam=True):
        e, s = np.asarray(e, float), np.asarray(s, float)
        q = 24.0
        h0, land = self.base(e, s)
        r0 = np.hypot(e - CENTRE[0], s - CENTRE[1])
        hx = (self.base(e + q, s)[0] - h0) / q
        hy = (self.base(e, s + q)[0] - h0) / q
        isles = beacon_ridges(e, s)[1]
        quiet = 1 - .72 * isles                     # broad, calm outlines behind the beacon
        relief = smooth(20, 130, h0) * quiet
        # Past the last planted crowns the slopes are free to change. Gullies wander there and leave the steep faces to the rock.
        free = smooth(1350, 1500, r0) * (1 - isles)
        steep = smooth(.62, 1.15, np.hypot(hx, hy))
        bend = free * 70
        ge = e + bend * noise3(np.stack([e / 260, s / 260, h0 / 140], -1), 86)
        gs = s + bend * noise3(np.stack([e / 260, s / 260, h0 / 140], -1), 87)
        h = h0 + gullies(ge, gs, hx, hy, 340.0, 38.0, 4, 81) * relief * (.35 + .65 * smooth(60, 420, h0)) * (.42 + .58 * smooth(1600, 4600, r0)) \
            * (1 - .92 * free * steep)
        h = h + relief * (1 - .9 * free * steep) * 9 * fbm3(np.stack([e / 90, s / 90, free * h0 / 90], -1), 3, 82)
        h = h + strata(e, s, h, free * steep * smooth(150, 330, h0))
        fields = self.field_mask(e, s, h0, land)
        steps = np.floor(h / .9 + .5 * noise3(p2(e / 130, s / 130), 83)) * .9
        h = h + (steps - h) * fields
        d, _ = seg_distance(e, s, np.array(ROAD, float))
        r = np.hypot(e - CENTRE[0], s - CENTRE[1])
        dx = np.maximum(np.maximum(self.ext[0] - e, e - self.ext[2]), 0)
        dy = np.maximum(np.maximum(self.ext[1] - s, s - self.ext[3]), 0)
        out = np.hypot(dx, dy)
        forest = smooth(14, 40, h) * (1 - fields) * smooth(-.35, .1, fbm3(p2(e / 210, s / 210), 3, 84) + .25)
        face = free * smooth(.95, 1.45, np.hypot(hx, hy) + .22 * noise3(np.stack([e / 190, s / 190, h / 120], -1), 88))
        forest = forest * (1 - smooth(.25, .75, face))                        # no wood hangs on a rock face
        crown_ = np.zeros_like(h)
        if detail:
            size = 9.5 + 14 * smooth(1000, 3800, r)
            f1, _, k, _, _, _ = cells2(e / size, s / size, 85)
            f3, k3 = f1.copy(), k.copy()
            on = free > 0
            f3[on], k3[on] = cells3(np.stack([e, s, h], -1)[on] / size[on][:, None], 85)
            f1, k = f1 + (f3 - f1) * free, np.where(free > .5, k3, k)
            crown = np.sqrt(np.maximum(0, 1 - (f1 / .75) ** 2)) * (.55 + .9 * k)
            crown_ = np.where(forest > .2, 1 + crown + 0 * k, 0) + np.where(forest > .2, np.floor(k * 9) * 10, 0)
            h = h + quiet * forest * smooth(30, 160, out) * crown * (6.5 + 1.5 * smooth(1200, 3500, r))
        road = smooth(9, 4, d) * (r < 3000)
        if seam:
            ce, cs = np.clip(e, self.ext[0], self.ext[2]), np.clip(s, self.ext[1], self.ext[3])
            # Only the broad level of the survey edge reaches out into the hills. Its small bumps end within a few metres,
            # drawn out any farther they comb the slope with ribs.
            broad = self.rim(ce, cs)
            form = self.rim(ce, cs, 12.0) - broad                     # a sea cliff in the border, without its ledges, runs out longer
            h = broad + (h - broad) * smooth(0, 260, out) + form * (1 - smooth(0, 1, out / (30 + 5 * np.abs(form)))) \
                + (self.edge(ce, cs) - broad - form) * (1 - smooth(0, 14, out))
        return h, dict(forest=forest, crown=crown_, fields=fields, land=land, road=road, out=out, r=r, face=face)

    def rim(self, ce, cs, sigma=30.0):
        """Survey edge height smoothed along the border, sigma in metres."""
        e0, s0, e1, s1 = self.ext
        w, d = e1 - e0, s1 - s0
        if not hasattr(self, "_rim"):
            self._rim = {}
        if sigma not in self._rim:
            t = np.arange(0, 2 * (w + d), 2.0)
            e = np.select([t < w, t < w + d, t < 2 * w + d], [e0 + t, e1, e1 - (t - w - d)], e0)
            s = np.select([t < w, t < w + d, t < 2 * w + d], [s0, s0 + t - w, s1], s1 - (t - 2 * w - d))
            h = self.edge(e, s)
            x = np.arange(-45, 46) * 2.0 / sigma
            k = np.exp(-x * x / 2)
            self._rim[sigma] = t, np.convolve(np.concatenate([h[-45:], h, h[:45]]), k / k.sum(), "valid")
        t, h = self._rim[sigma]
        north, east, south = np.abs(cs - s0) < 1e-6, np.abs(ce - e1) < 1e-6, np.abs(cs - s1) < 1e-6
        at = np.select([north, east, south], [ce - e0, w + cs - s0, w + d + e1 - ce], 2 * w + d + s1 - cs)
        return np.interp(at, t, h, period=2 * (w + d))

    def edge(self, ce, cs):
        """Survey edge height exactly as its 8 m mesh interpolates it."""
        ce, cs = np.asarray(ce, float), np.asarray(cs, float)
        e0, s0 = self.ext[0], self.ext[1]
        a, b = np.floor((ce - e0) / 8) * 8 + e0, np.floor((cs - s0) / 8) * 8 + s0
        a, b = np.minimum(a, self.ext[2] - 8), np.minimum(b, self.ext[3] - 8)
        u, v = (ce - a) / 8, (cs - b) / 8
        g = self.ground.height
        return (g(a, b) * (1 - u) + g(a + 8, b) * u) * (1 - v) + (g(a, b + 8) * (1 - u) + g(a + 8, b + 8) * u) * v


EYES = ((82, 229, 4), (291, 259, 12), (387, 82, 36), (151, 470, 36), (168, 345, 10), (413, 27, 40), (178, 93, 12))
CEILING = 130.0             # above the highest overview camera, 119.6 m
LAPSE = 1.006               # growth of the ring radius from row to row past the first band
COLUMNS = (2, 1, 2, 2)      # every how many columns each band uses, so its cells stay roughly square


def eyes():
    """Every place the far land is judged from: street level, the high points, all review cameras and the inspection ceiling."""
    from tools.shuangjin.engine.views import EYE, VIEWS
    out = [(e, s, h) for e, s, h in EYES] + [(e, s, CEILING) for e in (0, 225, 450) for s in (0, 275, 550)]
    done = np.array(out, float)
    for e, s, h, *_ in VIEWS.values():                             # cameras standing close together share one test
        q = np.array([e, s, h + EYE])
        if (np.hypot(*(done[:, :2] - q[:2]).T) + 4 * np.abs(done[:, 2] - q[2])).min() > 45:
            done = np.vstack([done, q])
    return done


def row_of(R, rin, r, c, rows=None):
    """Fractional row of the polar grid at distance r in column c. rows gives the full grid's row numbers of a thinned one."""
    if rows is not None:
        first, far = BANDS[0][1], rows >= 83
        near = np.clip(np.log(np.maximum(r, 1) / rin[c]) / np.log(first / rin[c]), 0, 1) ** (1 / 1.15) * 83
        full = np.where(r < first, near, np.interp(r, R[far, 0], rows[far]))
        return np.interp(full, rows, np.arange(len(rows)))
    first = BANDS[0][1]
    with np.errstate(divide="ignore", invalid="ignore"):
        near = np.clip(np.log(r / rin[c]) / np.log(first / rin[c]), 0, 1) ** (1 / 1.15) * 83
    out = np.interp(r, R[83:, 0], np.arange(83, len(R)))
    return np.where(r < first, near, out)


def visible(E, S, H, R, rin, inner, points, margin=.0035, rows=None, grow=True):
    """True for each grid point some eye can see over the land before it. inner(e, s) is the survey ground inside the first ring.

    margin is an angle, about two pixels of a review frame. The mask also grows by two cells, so no edge is ever in view."""
    nr, nc = H.shape
    see = np.zeros(H.shape, bool)
    az = np.linspace(-math.pi, math.pi, 1440, endpoint=False)
    d = np.geomspace(40, 7200, 420)
    for x, y, z in points:
        e, s = x + d[:, None] * np.cos(az), y + d[:, None] * np.sin(az)
        dx, dy = e - CENTRE[0], s - CENTRE[1]
        r = np.hypot(dx, dy)
        col = np.mod((np.arctan2(dy, dx) + math.pi) / (2 * math.pi) * nc, nc)
        c0 = np.floor(col).astype(int) % nc
        row = np.clip(row_of(R, rin, r, c0, rows), 0, nr - 1)
        out = r >= rin[c0]
        h = np.empty(r.shape)
        h[out] = map_coordinates(H, [row[out], col[out]], order=1, mode="nearest")
        h[~out] = inner(e[~out], s[~out])
        tan = (h - z) / d[:, None]
        before = np.vstack([np.full((1, len(az)), -9.0), np.maximum.accumulate(tan, 0)[:-1]])
        ok = tan > before - margin
        ok = binary_dilation(ok, np.ones((3, 3), bool)) if grow else ok
        dx, dy = E - x, S - y
        k = np.hypot(dx, dy)
        j = np.rint((np.arctan2(dy, dx) + math.pi) / (2 * math.pi) * len(az)).astype(int) % len(az)
        i = np.clip(np.rint(np.log(k / d[0]) / math.log(d[-1] / d[0]) * (len(d) - 1)).astype(int), 0, len(d) - 1)
        see |= ok[i, j]
    if not grow:
        return see
    wrap = np.hstack([see[:, -3:], see, see[:, :3]])
    return binary_dilation(wrap, np.ones((5, 5), bool))[:, 3:-3]


def missed():
    """{camera: cells it can see that the built land leaves out}, for every review camera as registered now.

    Reads the grid saved by the last build, so a camera added or raised later shows up here before it shows sky."""
    from tools.shuangjin.engine.views import EYE, VIEWS
    d = np.load(CACHE.parent / "polar.npz")
    R, nc = d["R"], d["R"].shape[1]
    from tools.shuangjin.survey import ground
    x0, y0, x1, y1 = ground.EXTENT
    soil = ground.height(*np.meshgrid(np.arange(x0, x1 + 1, 20.0), np.arange(y0, y1 + 1, 20.0)))
    inner = lambda e, s: map_coordinates(soil, [(s - y0) / 20, (e - x0) / 20], order=1, mode="nearest")
    out = {}
    for name, (e, s, h, *_) in VIEWS.items():
        see = visible(d["E"], d["S"], d["H"], R, R[0], inner, [(e, s, h + EYE)], margin=-.0005, rows=d["rows"], grow=False)
        n = int((see & ~d["see"]).sum())
        if n:
            out[name] = n
    return out


def seen_from_town(H, R):
    """The former rule, two heights over the centre. Crowns were first scattered on this, so later ones only fill what it missed."""
    see = np.zeros(H.shape, bool)
    for z in (6.0, 45.0):
        ang = (H - z) / R
        top = np.maximum.accumulate(ang, 0)
        see |= ang > np.vstack([np.full((1, H.shape[1]), -9.0), top[:-1]]) - .028
    see = binary_dilation(see, np.ones((9, 1), bool))
    return np.stack([see, np.roll(see, 14, 1), np.roll(see, -14, 1), np.roll(see, 28, 1), np.roll(see, -28, 1)]).any(0)


def on_faces(face, R):
    """Weight 0..1 of the rock faces of the polar grid and the crest above them. Planted ground gets none."""
    about = gaussian_filter1d(gaussian_filter1d(face, 9, axis=1, mode="wrap"), 2.5, axis=0) * smooth(1350, 1500, R)
    return smooth(0, .22, about)


def ease_faces(H, on):
    """Even out the steep faces across their slope. A row climbs far more than a column is wide there, so every small bump
    would draw a rib straight down. The crest is taken in too, and a little along the fall line, or a sharp crest that runs
    askew to the rows would come out as a row of needles."""
    even = gaussian_filter1d(gaussian_filter1d(H, .9, axis=1, mode="wrap"), .62, axis=0)
    return H + on * (even - H)


def sample(land, R, th, lift, turn):
    """Heights and masks at the shaken points of the grid: (e, s, h, masks). A rock face is sampled again at even points,
    because there a shaken point stands well above or below its neighbours and the face comes out ribbed."""
    def at(q, t):
        return CENTRE[0] + q * np.cos(t), CENTRE[1] + q * np.sin(t)

    def heights(e, s):
        with ThreadPoolExecutor(10) as ex:
            parts = list(ex.map(lambda k: land.height(e[k:k + step], s[k:k + step]), range(0, len(e), step)))
        return np.concatenate([h for h, _ in parts]), {k: np.concatenate([m[k] for _, m in parts]) for k in parts[0][1]}

    step = 12
    E, S = at(R + lift, th + turn)
    H, M = heights(E, S)
    on = on_faces(M["face"], R)
    rock = on > 0
    if rock.any():
        step = 30000
        e, s = at(R + lift * (1 - on), th + turn * (1 - on))
        E[rock], S[rock] = e[rock], s[rock]
        h, m = heights(E[rock], S[rock])
        H[rock] = h
        for k in M:
            M[k][rock] = m[k]
    return E, S, ease_faces(H, on), M


def polar():
    """Height field on the polar grid: arrays (rows, cols) of e, s, h and masks, with a visibility flag."""
    land = Land()
    nc = 2880
    th = np.linspace(-math.pi, math.pi, nc, endpoint=False)
    c, si = np.cos(th), np.sin(th)
    rin = 500.0 / np.maximum(np.abs(c), np.abs(si))
    near = np.linspace(0, 1, 84) ** 1.15
    rows = [rin * (BANDS[0][1] / rin) ** t for t in near]
    r = BANDS[0][1]
    marks = [len(rows) - 1]
    for _, hi in BANDS[1:]:
        n = int(math.log(hi / r) / math.log(LAPSE))
        rows += [np.full(nc, r * (hi / r) ** (k / n)) for k in range(1, n + 1)]
        marks.append(len(rows) - 1)
        r = hi
    R = np.stack(rows)
    # Crowns are smaller than these cells. On an even grid that gives moire, chevrons marching over every hill. Shaken
    # sample points turn it into the plain unevenness of a canopy. The survey edge and the seams between bands stay put.
    rng = np.random.default_rng(8501)
    gap = np.gradient(R, axis=0)
    lift = rng.uniform(-.42, .42, R.shape) * gap * smooth(700, 1100, R)
    turn = rng.uniform(-.42, .42, R.shape) * (2 * math.pi / nc) * smooth(700, 1100, R)
    lift[[0, *marks]], turn[[0, *marks]] = 0, 0
    E, S, H, M = sample(land, R, th, lift, turn)
    # The way each broad plane falls, for its paint: downhill across the city's bearing and away from the city.
    broad = gaussian_filter1d(gaussian_filter1d(H, 9, axis=1, mode="wrap"), 1.5, axis=0)
    M["across"] = -(np.roll(broad, -1, 1) - np.roll(broad, 1, 1)) * nc / (4 * math.pi * R)
    M["away"] = -np.gradient(broad, axis=0) / np.maximum(np.gradient(R, axis=0), 1e-3)
    for mark, a, b in zip(marks, COLUMNS, COLUMNS[1:]):            # the finer side of a seam follows the straight edge of the coarser
        if a != b:
            for G in (E, S, H):
                G[mark, 1::2] = (G[mark, ::2] + np.roll(G[mark, ::2], -1)) / 2
    lattice = np.arange(land.ext[0], land.ext[2] + 1, 10.0), np.arange(land.ext[1], land.ext[3] + 1, 10.0)
    soil = land.ground.height(*np.meshgrid(*lattice))
    inner = lambda e, s: map_coordinates(soil, [(s - land.ext[1]) / 10, (e - land.ext[0]) / 10], order=1, mode="nearest")
    see = visible(E, S, H, R, rin, inner, eyes())
    M["town"] = seen_from_town(H, R)
    return dict(E=E, S=S, H=H, R=R, th=th, see=see, marks=marks, **M)


ROCK_EDGE = {0: (0, 1, 0, 0), 1: (.4, 0, 0, 0), 2: (1, 0, 1, 0)}  # paint of canopy, turf and rock where they meet


def rock_seams(q, kind, z):
    """Weight 0..1 of every point on a border between rock and growth. A cell is rock as a whole, so without paint its outline
    shows as a pale shard. From 260 m up the ground material blends the two by itself, and from 520 m it needs no help."""
    beside = [np.zeros(len(z), bool) for _ in range(2)]
    for side, cells in zip(beside, (kind == 2, kind < 2)):
        side[q[cells]] = True
    return (beside[0] & beside[1]) * (1 - smooth(260, 520, z))


def meeting(col, seam, kd):
    """Vertex paint of one slot: at a seam rock darkens and greens, growth pales, until both have nearly one tone."""
    return col + seam[:, None] * (np.array(ROCK_EDGE[kd], float) - col) if kd in ROCK_EDGE else col


def crag_weight(v):
    """The high folds over the east road and the two summits beyond Lantern Ward, in city-centred Blender metres."""
    x, y, z = v.T
    east = smooth(2250, 2520, x) * smooth(-15, -125, y) * smooth(3890, 3590, np.hypot(x, y))
    west = smooth(-4500, -5050, x) * smooth(15, 110, abs(y)) * smooth(2600, 2100, abs(y))
    return np.maximum(east, west) * smooth(520, 645, z)


def rock_planes(v, across, away):
    """Vertex paint of the high faces. The town sees them against the light and through haze, where shading hardly tells one
    plane from the next, so the paint does: by the way each plane falls, with damp dark beds and growth on the ledges."""
    fall = np.hypot(across, away)
    side = np.tanh(2.2 * (.88 * across - .30 * away) / np.maximum(fall, 1e-6))
    q = v @ np.array([[1, 0, .17], [0, 1, .24], [0, 0, 1]]).T
    bed = noise3(q / [420, 380, 92], 311)
    ledge = smooth(1.15, .70, fall)
    return np.stack([.42 - .42 * side - .28 * bed, .42 + .31 * side + .24 * bed, .50 + .34 * ledge, 0 * bed], 1)


def weather_crags(v, col, weight, peak):
    """Broad ledges cut across the gullies, along the same tilted beds as the paint."""
    # The far shore is nearly twice as distant. Keep its fractures broad enough to survive the crossing.
    scale = np.where(v[:, 0] < 0, 1.45, 1.)
    p = v / scale[:, None]
    x, y, z = p.T
    warp = noise3(p / [200, 176, 128], 302)
    beds = np.stack([x, y + .22 * z + 26 * warp, z + .16 * x + .28 * y + 18 * warp], 1)
    rough = fbm3(beds / [190, 170, 130], 2, 303)
    face = noise3(beds / [130, 120, 84], 304)
    chip = ridged3(beds / [96, 90, 78], 1, 305)
    relief = 9 * np.tanh(2.7 * rough) + 7 * np.tanh(2.8 * face) + 15 * (chip - .60)
    # Give the pointed eastern summit one broken shoulder. Keep the high point of every tile fixed.
    head = peak[2] - v[:, 2]
    ledge = (x > 0) * np.exp(-((head - 51) / 56) ** 2) * smooth(62, -35, v[:, 1] - peak[1])
    offset = np.clip(relief * scale + 17 * ledge, -25 * scale, 28 * scale) * weight
    # Nothing beside the summit may drop away from it either, or the fixed point is left standing as a needle.
    v[:, 2] += np.clip(offset, -.45 * head, .73 * head) * smooth(0, 16, head)

    return v, col


def split_crags(q, uv, kind, fine):
    """Give the upper rock a half step in each direction. Share edge midpoints even where the material changes."""
    a, b = q, np.roll(q, -1, axis=1)
    cut = fine[a] & fine[b]
    high = cut.any(1)
    a, b, cut = a[high], b[high], cut[high]
    ends = np.stack([a[cut], b[cut]], 1)
    edges, which = np.unique(np.sort(ends, axis=1), axis=0, return_inverse=True)
    mid = b.copy()
    mid[cut] = len(fine) + which
    centre = np.broadcast_to((len(fine) + len(edges) + np.arange(len(a)))[:, None], a.shape)

    def expand(values):
        return np.concatenate([values, values[edges].mean(1), values[a].mean(1)])

    def fan(start, middle, centre, end):
        # An edge at the limit of the cut stays whole. An interior edge has a second triangle from midpoint to end.
        first = np.stack([start, middle, centre], 2).reshape(-1, 3, *start.shape[2:])
        second = np.stack([middle[cut], end[cut], centre[cut]], 1)
        return np.concatenate([first, second])

    triangles = fan(a, mid, centre, b)
    u = uv[high]
    other = np.roll(u, -1, axis=1)
    tex = fan(u, np.where(cut[:, :, None], (u + other) * .5, other), np.broadcast_to(u.mean(1)[:, None], u.shape), other)
    slot = np.concatenate([np.repeat(kind[high], 4), np.repeat(kind[high], cut.sum(1))])
    return expand, [(q[~high], uv[~high], kind[~high]), (triangles, tex, slot)]


def land_normals(v, batches):
    vn = np.zeros_like(v)
    for f, _, _ in batches:
        if f.shape[1] == 4:
            fn = np.cross(v[f[:, 2]] - v[f[:, 0]], v[f[:, 3]] - v[f[:, 1]])
        else:
            fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
        for i in f.T:
            np.add.at(vn, i, fn)
    return unit(vn)


def land_tile(m, v, q, uv, kind, col, seam):
    batches = [(q, uv, kind)]
    vn = land_normals(v, batches)
    if (vn[:, 2] < 0).mean() > .5:
        raise RuntimeError("vista faces point down")
    w = crag_weight(v)
    w[np.bincount(q.ravel(), minlength=len(v)) < 4] = 0         # freeze both sector seams and the rims of hidden slopes
    if w.any():
        peak = v[v[:, 2].argmax()].copy()
        fine = w > .55
        fine[q[(v[q, 2] < 520).any(1)]] = False                 # do not divide a cell that meets the wooded foothills
        expand, batches = split_crags(q, uv, kind, fine)
        v, col, seam, vn, w = (expand(a) for a in (v, col, seam, vn, w))
        on = w > 0
        v[on], col[on] = weather_crags(v[on], col[on], w[on], peak)
        # The broad slope carries the light. Only a fraction of the small fractures reaches the shading normal.
        t = .27 * w[on, None]
        vn[on] = unit(unit(vn[on]) * (1 - t) + land_normals(v, batches)[on] * t)

    for kd, slot in ((0, "Moss"), (1, "Turf"), (2, "Rock_Cliff"), (3, "Mud_Tidal")):
        for faces, tex, material in batches:
            use = material == kd
            if use.any():
                ids, index = np.unique(faces[use], return_inverse=True)
                m.raw(v[ids], index.reshape(-1, faces.shape[1]), slot, tex[use], meeting(col, seam, kd)[ids], vn[ids])


def terrain():
    P = polar()
    E, S, H = P["E"], P["S"], P["H"]
    nc = E.shape[1]
    out = []
    start = 0
    X, Y = E - CENTRE[0], CENTRE[1] - S
    gx = np.gradient(H, axis=0) / np.maximum(np.gradient(P["R"], axis=0), 1e-3)
    for bi, ((band, _), stop) in enumerate(zip(BANDS, P["marks"])):
        colstep = COLUMNS[bi]
        secs = 12 if bi < 2 else 8
        per = nc // secs
        for k in range(secs):
            cols = np.arange(k * per, (k + 1) * per + 1, colstep) % nc
            ri = np.arange(start, stop + 1)
            sub = np.ix_(ri, cols)
            x, y, h, see = X[sub], Y[sub], H[sub], P["see"][sub]
            i = np.arange(x.size).reshape(x.shape)
            # rows go outward and columns run clockwise in plan (counter to Blender y), so this winding faces up
            q = np.stack([i[:-1, 1:], i[1:, 1:], i[1:, :-1], i[:-1, :-1]], -1).reshape(-1, 4)
            fh = h.reshape(-1)
            keep = see.reshape(-1)[q].any(1) & (fh[q].max(1) > -4.0)
            q = q[keep]
            if len(q) < 40:
                continue
            used, inv = np.unique(q, return_inverse=True)
            q = inv.reshape(-1, 4)
            v = np.stack([x.ravel()[used], y.ravel()[used], fh[used]], 1)
            m = Flora(f"SM_Vista_{band}_{k + 1:02d}")
            m.smooth_deg = 180
            pick = {n: P[n][sub].ravel()[used] for n in ("forest", "crown", "fields", "land", "road", "face", "across", "away")}
            slope = np.abs(gx[sub]).ravel()[used]
            nse = fbm3(np.stack([v[:, 0] / 170, v[:, 1] / 170, v[:, 2] / 120 * (bi > 0)], 1), 3, 91)
            valley = np.clip(.45 + .8 * nse, 0, 1)
            col = np.stack([np.clip(.25 + .35 * valley * pick["forest"], 0, 1), np.clip(.15 + .5 * pick["fields"] + .3 * nse, 0, 1), np.clip(.35 + .5 * pick["forest"], 0, 1), 0 * nse], 1)
            has = pick["crown"] > .5                                  # dark gaps between crowns, a shift of tint from tree to tree
            tint, body = np.floor(pick["crown"] / 10) / 9, np.mod(pick["crown"], 10) - 1
            col[:, 0] = np.where(has, .62 - .5 * np.clip(body, 0, 1) + .15 * valley, col[:, 0])
            col[:, 1] = np.where(has, .06 + .42 * tint + .15 * nse, col[:, 1])
            wall = smooth(.25, .75, pick["face"])                      # the rock is painted plane by plane, not cell by cell
            col += wall[:, None] * (rock_planes(v, pick["across"], pick["away"]) - col)
            col = np.clip(col, 0, 1)
            fo, ro = pick["forest"][q].mean(1), slope[q].mean(1)
            z = v[q][:, :, 2].mean(1)
            crag = noise3(np.stack([v[q][:, 0, 0] / 60, v[q][:, 0, 1] / 60, z / 40], 1), 92)
            kind = np.where(z < .9, 3, np.where((ro > 1.05) & (crag > .1) & (z > 40) & (wall[q].max(1) <= 0) | (wall[q].mean(1) > .5), 2, np.where(fo > .3, 0, 1)))
            seam = rock_seams(q, kind, v[:, 2])
            # The slots repeat every few metres, far below a pixel here, and beat against the grid when laid flat. Each cell
            # takes its own piece of the sheet, measured along the slope so nothing stretches down a steep face.
            p = v[q]
            across, down = np.linalg.norm(p[:, 0] - p[:, 3], axis=1), np.linalg.norm(p[:, 1] - p[:, 0], axis=1)
            u, w = np.zeros((len(q), 4)), np.zeros((len(q), 4))
            u[:, 0] = u[:, 1] = across
            w[:, 1] = w[:, 2] = down
            pick_ = _hash(q[:, 0], q[:, 2], q[:, 0] * 0 + bi, 93)
            spin = (pick_ >> 20) / 4096.0 * 2 * math.pi
            cu, su = np.cos(spin)[:, None], np.sin(spin)[:, None]
            uv = np.stack([u * cu - w * su, u * su + w * cu], -1) * .05 + np.stack([pick_ & 0x3FF, (pick_ >> 10) & 0x3FF], -1)[:, None] / 1024.0
            land_tile(m, v, q, uv, kind, col, seam)
            m.meta = {"group": "Vista", "collision": "none", "inPlace": True, "vista": True}
            out.append(m)
        start = stop
    np.savez_compressed(CACHE.parent / "polar.npz", rows=np.arange(len(P["R"]))[::3], E=(CENTRE[0] + P["R"] * np.cos(P["th"]))[::3, ::3], S=(CENTRE[1] + P["R"] * np.sin(P["th"]))[::3, ::3], H=H[::3, ::3], see=P["see"][::3, ::3], forest=P["forest"][::3, ::3], town=P["town"][::3, ::3], fields=P["fields"][::3, ::3], land=P["land"][::3, ::3], R=P["R"][::3, ::3])
    return out


def far_trees():
    """Hillside crowns past the branching trees: a dark ragged core of many small lobes under a skin of large leaf sprays,
    so the outline breaks up like foliage. The four differ in height by half and two carry a younger neighbour, or a wooded
    crest runs level like a hedge. About 1100 triangles, no visible stem."""
    from tools.shuangjin.nature import atlas as A
    out = []
    # name, lobes, width, middle and half height of the crown, leaf, pine tiers, lobes of the neighbour, and the spacing the
    # hills were planted with, which stays as it was
    spec = (("A", 9, 2.6, 6.2, 2.5, "Leaf_Broad", 0, 3, 3.3), ("B", 8, 2.1, 9.4, 4.0, "Leaf_Broad", 0, 0, 2.5),
            ("C", 10, 3.3, 4.2, 1.7, "Leaf_Maple", 0, 4, 3.9), ("D", 7, 2.4, 8.8, 3.9, "Leaf_Pine", 1, 0, 2.9))
    for n, lobes, wide, mid, half, leaf, tiers, young, spacing in spec:
        m = Flora(f"SM_FarTree_{n}")
        rng = m.np
        d, q = cube_sphere(3)
        P, N = [], []
        m.tube([(0, 0, -.8), (.15, 0, mid * .5), (.1, .1, mid + half * .5)], [.3, .2, .08], 4, "Bark", (0, .2, .2, 0), cap=False)
        way = rng.random() * 6.28
        for k in range(lobes):
            t = (k + .5) / (lobes - young)
            z = mid + half * (1.7 * t - .85)
            a = k * 2.4 + rng.random()
            r = wide * (.62 if tiers else .58) * math.sqrt(max(.08, 1 - ((z - mid) / (half * 1.15)) ** 2)) * (1.1 - .75 * t if tiers else 1) * rng.uniform(.6, 1.15)
            c = np.array([math.cos(a) * r, math.sin(a) * r, z])
            if k >= lobes - young:                                # a lower crown at its side
                j = k - lobes + young
                c = np.array([math.cos(way + .5 * j) * (wide * .95 + .5 * j), math.sin(way + .5 * j) * (wide * .95 + .5 * j), mid * (.46 + .20 * (j % 2))])
            else:                                                 # and the tall one leans a little off its stem
                c[:2] += np.array([math.cos(way), math.sin(way)]) * .22 * wide * t
            sz = np.array([1, 1, .42 if tiers else .72]) * rng.uniform(.85, 1.35) * wide * .42
            w = d * (1 + .7 * noise3(d * 1.9 + k * 7.1, 11) + .25 * noise3(d * 4.7 + k, 12))[:, None] * sz
            v = w + c
            up = np.clip(.5 + .5 * d[:, 2], 0, 1)
            g = rng.random() * .3
            m.raw(v, q, "Moss", v[q][:, :, :2] * .3, np.stack([.85 - .35 * up, g + .1 * up, .3 + .2 * up, 0 * up], 1), unit(d + [0, 0, .25]))
            i = rng.permutation(len(v))[:9]
            P.append(v[i] * .94 + c * .06)
            N.append(unit(d[i] + [0, 0, .3]))
        P, N = np.vstack(P), np.vstack(N)
        k = len(P)
        cells = A.PINE["full"] if leaf == "Leaf_Pine" else A.BROAD["full"]
        size = 1.35 if leaf == "Leaf_Pine" else 1.75
        ax = unit(N * .7 + rng.normal(size=(k, 3)) * .55 + [0, 0, .15])
        g = np.clip(.2 + .5 * rng.random(k), 0, 1)
        dep = np.clip(.5 - .6 * N[:, 2], 0, .8)
        c0 = np.stack([.15 + 0 * g, g, dep, 0 * g], 1)
        m.cards(P - ax * size * .3, ax, np.cross(ax, rng.normal(size=(k, 3))), np.full((k, 2), size) * rng.uniform(.75, 1.25, (k, 1)), np.array(cells)[rng.integers(0, len(cells), k)],
                leaf, c0, c0 + [.2, 0, 0, 0], rows=1, normals=N, nblend=.85)
        m.meta = {"group": "Vista", "collision": "none", "crown": spacing}
        out.append(m)
    return out


def _roof_house(m, x, y, z, w, d, h, yaw, rng, lit):
    from tools.shuangjin.common.meshkit import rot_z
    R = rot_z(yaw)
    o = np.array([x, y, z])
    wall = "Plaster_Lime" if rng.random() < .45 else "Timber_Dark"
    m.box(o + [0, 0, h / 2 - .4], (w, d, h + .8), wall, yaw, 0, (.4, .2, .2, 0))
    rh, ov = d * rng.uniform(.3, .38), .8
    t = np.linspace(-1, 1, 7)
    zz = h + rh * (1 - np.abs(t)) ** 1.25
    top = np.array([[sx * (w / 2 + ov * .7), ty * (d / 2 + ov), q] for ty, q in zip(t, zz) for sx in (-1, 1)])
    bot = top - [0, 0, .35]
    v = np.vstack([top, bot]) @ R.T + o
    f = [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(6)] + [(14 + 2 * k + 2, 14 + 2 * k + 3, 14 + 2 * k + 1, 14 + 2 * k) for k in range(6)]
    f += [(0, 14, 15, 1), (12, 13, 27, 26)] + [(2 * k, 2 * k + 2, 16 + 2 * k, 14 + 2 * k) for k in range(6)] + [(2 * k + 1, 15 + 2 * k, 17 + 2 * k, 2 * k + 3) for k in range(6)]
    m.add(v, f, "Tile_Roof", color=(.3, .2, .2, 0))
    g = np.array([[sx * w / 2, ty * d / 2, q - .2] for sx in (-1, 1) for ty, q in ((-1, h), (0, h + rh), (1, h))]) @ R.T + o
    m.add(g, [(0, 2, 1), (3, 4, 5)], wall, color=(.4, .2, .2, 0))
    if rng.random() < .5:
        m.box(o + R @ np.array([0, 0, h + rh]), (w + ov * 1.4, .4, .45), "Tile_Ridge", yaw, 0, (.3, .2, .2, 0))
    if rng.random() < .34:  # a window toward Shuangjin (+x)
        side = R @ np.array([1.0, 0, 0])
        q = o + np.array([side[0] * (w / 2 + .1), side[1] * (w / 2 + .1), h * .55])
        lit.append((q, yaw))


def lantern_ward():
    """Low harbour town on its spit, 1.2 km west. Silhouette only, with a separate sparse night-light mesh."""
    land = Land()
    m = Flora("SM_Vista_LanternWard")
    rng = m.np
    cx, cy, _ = world_bl(*WARD)
    lit = []
    done = []
    tries = 0
    while len(done) < 118 and tries < 6000:
        tries += 1
        y = rng.normal() * 135
        x = 78 - abs(rng.normal()) * 62
        w, d = rng.uniform(8, 17), rng.uniform(7, 10)
        if any(abs(x - a) < (w + c) / 2 * .92 and abs(y - b) < (d + e) / 2 * 1.04 for a, b, c, e in done):
            continue
        z = float(land.height(np.array([CENTRE[0] + cx + x]), np.array([CENTRE[1] - cy - y]), detail=False, seam=False)[0][0])
        if z < 1.0 or abs(y) > 265:
            continue
        done.append((x, y, w, d))
        two = rng.random() < .42
        _roof_house(m, x, y, z, w, d, (3.4, 6.6)[two] * rng.uniform(.9, 1.1), rng.choice([0, 90]) + rng.normal() * 9, rng, lit)
    # the one tall mark: a five-tier lantern pavilion
    z, r, tx, ty = 3.0, 5.4, 34.0, -58.0
    for k in range(5):
        m.box((tx, ty, z + 2.0), (r * 2 * .78, r * 2 * .78, 4.0), "Timber_Dark", 12, 0, (.4, .2, .2, 0))
        n = 24
        a = np.linspace(0, 2 * math.pi, n, endpoint=False) + .2
        sq = lambda rad, zz: np.stack([tx + rad * np.cos(a) / np.maximum(np.abs(np.cos(a - .2)), np.abs(np.sin(a - .2))) * .82, ty + rad * np.sin(a) / np.maximum(np.abs(np.cos(a - .2)), np.abs(np.sin(a - .2))) * .82, np.full(n, zz)], 1)
        v = np.vstack([sq(r * 1.42, z + 4.15), sq(r * 1.1, z + 4.5), sq(r * .62, z + 5.6)])
        m.add(v, [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(2) for i in range(n)] + [tuple(range(n))[::-1]], "Tile_Roof", color=(.3, .2, .2, 0))
        lit.append((np.array([tx + r * .8, ty, z + 2.4]), 12))
        z += 4.9
        r *= .84
    m.cylinder((tx, ty, z), (tx, ty, z + 4.5), .35, .05, 6, "Bronze", color=(.2, .2, 0, 0))
    # quay edge, jetties, masts
    ys = np.linspace(-230, 235, 32)
    for a, b in zip(ys, ys[1:]):
        x = 92 + 9 * math.sin(a * .02) + 4 * math.sin(a * .07)
        m.box((x, (a + b) / 2, .6), (6, b - a + .8, 3.4), "Stone_Rubble", 0, 0, (.8, .1, .5, 0))
    for _ in range(9):
        y = rng.uniform(-200, 200)
        L = rng.uniform(16, 38)
        m.box((96 + L / 2, y, 1.7), (L, 3.2, .35), "Timber_Worn", rng.normal() * 5, 0, (.5, .3, .2, 0))
        for k in range(int(L / 5)):
            for s in (-1.3, 1.3):
                m.cylinder((99 + k * 5, y + s, -2), (99 + k * 5, y + s, 2.6), .2, None, 5, "Timber_Dark", color=(.8, .2, .4, 0))
    for _ in range(26):
        x, y = 104 + abs(rng.normal()) * 26, rng.normal() * 130
        h = rng.uniform(8, 15)
        m.box((x, y, .5), (rng.uniform(8, 13), 2.8, 1.6), "Timber_Dark", rng.normal() * 25, 0, (.5, .2, .2, 0))
        m.cylinder((x, y, .5), (x + rng.normal() * .4, y, h), .16, .07, 5, "Timber_Dark", color=(.3, .2, .1, 0))
        if rng.random() < .4:
            m.box((x, y, h * .5), (.35, .5, h * .55), "Cloth_Sail", rng.normal() * 25, 0, (.3, .3, 0, 0))
    for b in (m,):
        b.v = [v * [1, 1, 1] + [cx, cy, 0] for v in b.v]
    m.meta = {"group": "Vista", "collision": "none", "inPlace": True, "vista": True}
    n = Flora("SM_Vista_LanternWard_Lights")
    for q, yaw in lit:
        n.box(q + np.array([cx, cy, 0]), (.5, 1.1, 1.0), "Paper_Lantern", yaw, 0, (0, 0, 0, 0))
    for k in range(9):  # quay lamps
        n.box((cx + 99, cy - 190 + k * 47 + 6 * math.sin(k * 5), 3.9), (.6, .6, .8), "Paper_Lantern", 0, 0, (0, 0, 0, 0))
    n.meta = {"group": "Vista", "collision": "none", "inPlace": True, "vista": True, "night": True}
    return [m, n]


def junks():
    """Working sail for open water. Hull about 15 m, sail curved and battened. z 0 is the waterline."""
    out = []
    for n, L, masts, reef in (("A", 15.0, ((.12, 11.5, 6.2), (-.28, 7.5, 3.8)), 1.0), ("B", 10.0, ((.05, 8.2, 4.6),), 1.0), ("C", 15.0, ((.1, 11.0, 6.0), (-.3, 7.0, 3.6)), .42)):
        m = Flora(f"SM_Vista_Junk_{n}")
        t = np.linspace(-1, 1, 13)
        w = L * .125 * (1 - np.abs(t) ** 3.2 * .72)
        sheer = .9 + .85 * np.abs(t) ** 2.4 + .35 * np.maximum(-t, 0)
        ring = []
        for k in range(13):
            x = t[k] * L / 2
            ring.append([(x, 0, -.5 + .35 * abs(t[k]) ** 3), (x, w[k] * .8, -.2), (x * 1.02, w[k], sheer[k]), (x * 1.02, w[k] * .86, sheer[k]), (x, w[k] * .8, sheer[k] - .5),
                         (x, -w[k] * .8, sheer[k] - .5), (x * 1.02, -w[k] * .86, sheer[k]), (x * 1.02, -w[k], sheer[k]), (x, -w[k] * .8, -.2)])
        v = np.array(ring).reshape(-1, 3)
        f = [(k * 9 + (j + 1) % 9, k * 9 + j, (k + 1) * 9 + j, (k + 1) * 9 + (j + 1) % 9) for k in range(12) for j in range(9)]
        f += [tuple(range(9)), tuple(12 * 9 + j for j in range(9))[::-1]]
        m.add(v, f, "Timber_Dark", color=(.45, .2, .2, 0), grain=(1, 0, 0))
        m.box((-L * .3, 0, 1.6), (L * .2, L * .17, 1.2), "Timber_Worn", 0, .04, (.3, .3, .1, 0))
        m.grid([[(-L * .41 + L * .22 * a, L * .1 * math.cos(b), 2.0 + .55 * math.sin(b)) for a in np.linspace(0, 1, 4)] for b in np.linspace(math.pi, 0, 8)], "Wicker", (.3, .3, .1, 0), .05)
        for px, h, wd in masts:
            x = px * L
            m.cylinder((x, 0, 0), (x - .25, 0, h + 1.0), .15, .07, 8, "Timber_Dark", color=(.3, .2, .1, 0))
            rows, cols = 9, 6
            g = np.zeros((rows, cols, 3))
            for a in range(rows):
                for b in range(cols):
                    u, vv = b / (cols - 1), a / (rows - 1)
                    zz = 2.2 + (h - 2.0) * vv * reef
                    belly = .55 * math.sin(math.pi * u) * (1 - .4 * vv)
                    g[a, b] = (x + .5 - (u * wd * (1 - .28 * vv ** 1.6)) + .4 * vv, .12 + belly, zz + (.5 + .7 * vv) * (1 - u) * .8)
            m.grid(g, "Cloth_Sail", (.35, .35, .1, 0), .03)
            for a in range(rows):
                m.sweep([(-.03, -.03), (.03, -.03), (.03, .03), (-.03, .03)], g[a] + [0, -.05, 0], "Bamboo", color=(.3, .2, 0, 0))
        m.meta = {"group": "Vista", "collision": "none"}
        out.append(m)
    return out


def goldrice():
    """The road north-west, bunds and flooded cells laid on the flats beyond the survey edge."""
    land = Land()
    road = np.array(ROAD, float)
    run = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(road, axis=0).T))])
    s = np.arange(0, 2600, 7.0)
    c = np.stack([np.interp(s, run, road[:, k]) for k in range(2)], 1)
    ker = np.hanning(21) / np.hanning(21).sum()
    c = np.stack([np.convolve(np.pad(c[:, k], 10, mode="edge"), ker, "valid") for k in range(2)], 1)
    c = c[(c[:, 1] < land.ext[1]) | (c[:, 0] < land.ext[0])]
    t = unit(np.gradient(c, axis=0))
    n = np.stack([-t[:, 1], t[:, 0]], 1)
    prof = [(-6.5, -1.6), (-3.2, .35), (-2.4, .62), (0, .72), (2.4, .62), (3.2, .35), (6.5, -1.6)]
    zc = land.height(c[:, 0], c[:, 1], detail=False)[0]
    zc = np.maximum(np.convolve(np.pad(zc, 6, mode="edge"), np.ones(13) / 13, "valid"), 1.6)
    G = np.stack([np.stack([c[:, 0] + n[:, 0] * a - CENTRE[0], CENTRE[1] - c[:, 1] - n[:, 1] * a, zc + b], 1) for a, b in prof], 0)
    m = Flora("SM_Vista_GoldriceRoad")
    m.grid(G, "Earth", (.3, .55, .15, 0))
    # field cells either side: a jittered lattice cut by bunds, each held level
    w = Flora("SM_Vista_GoldricePaddies")
    rng = w.np
    ax = unit(np.array([-.62, -.78]))
    ay = np.array([-ax[1], ax[0]])
    o = np.array([40.0, -330.0])
    U, V = np.arange(-6, 46), np.arange(-14, 16)
    jit = lambda i, j: np.array([((int(_hash(np.int64(i), np.int64(j), np.int64(1), 3)) & 0xFFFF) / 65536 - .5) * 11, ((int(_hash(np.int64(i), np.int64(j), np.int64(2), 3)) & 0xFFFF) / 65536 - .5) * 9])
    pt = {(i, j): o + ax * (i * 38 + 16 * math.sin(j * .7)) + ay * (j * 27 + 9 * math.sin(i * .5)) + jit(i, j) for i in U for j in V}
    cells = [(i, j) for i in U[:-1] for j in V[:-1]]
    mid = np.array([sum(pt[(i + a, j + b)] for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))) / 4 for i, j in cells])
    h, info = land.height(mid[:, 0], mid[:, 1], detail=False)
    out_ = info["out"] > 6
    dr, _ = seg_distance(mid[:, 0], mid[:, 1], c)
    for (i, j), hh, fd, ok, d, ld in zip(cells, h, info["fields"], out_, dr, info["land"]):
        if not ok or fd < .55 or d < 16 or ld < 40:
            continue
        q = np.array([pt[(i, j)], pt[(i + 1, j)], pt[(i + 1, j + 1)], pt[(i, j + 1)]])
        ctr = q.mean(0)
        inner = ctr + (q - ctr) * .93
        z = hh + .45
        v = lambda p, zz: [[a - CENTRE[0], CENTRE[1] - b, zz] for a, b in p]
        kind = rng.random()
        ring = v(inner, z) + v(ctr + (q - ctr) * .955, z + .45) + v(ctr + (q - ctr) * .99, z + .45) + v(ctr + (q - ctr) * 1.03, z - 1.1)
        w.add(ring, [(a * 4 + k, a * 4 + (k + 1) % 4, a * 4 + 4 + (k + 1) % 4, a * 4 + 4 + k) for a in range(3) for k in range(4)], "Turf", color=(.35, .3, .5, 0))
        w.add(v(inner, z + (.05 if kind < .3 else .32)), [(3, 2, 1, 0)], "Water" if kind < .3 else "Straw" if kind < .72 else "Turf",
              color=(.1, .3 + .5 * rng.random(), 0 if kind < .72 else .4, 0))
    for b in (m, w):
        b.meta = {"group": "Vista", "collision": "none", "inPlace": True, "vista": True}
    return [m, w]
