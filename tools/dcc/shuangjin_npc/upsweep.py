"""Hair drawn up off the nape and gathered under a cap, cloth or knot.

The sculpts end in a blunt, cropped edge at the back of the neck. Comb the
strands towards the hidden knot instead, from an uneven growing line with
fine roots, using the same strand paths for relief, colour and cards.
Heights and widths are thousandths of fitted height from the nose.
"""
from math import pi, sin
from random import Random

import numpy as np

from figure import step

# Half of the growing line from the centre outwards, the lower rim of the
# headwear on the character's left, centre and right, then body and glint dye.
NAPE = {
    1: (((0,-9), (12,-10), (23,-9), (34,-5), (43,5)), (24,19,24), '241913', '3A2B23'),
    3: (((0,0), (36,3)), (33,34,33), '756B69', 'A39A97'),
    6: (((0,-16), (12,-16), (24,-14), (32,-9), (40,-2), (48,5)), (12,12,12), '150D0A', '2C1F19'),
    8: (((0,-19), (24,-18), (32,-17), (40,-15), (47,-9), (57,6)), (24,20,24), '211C19', '38302A'),
    9: (((0,-12), (12,-11), (20,-5), (28,2)), (22,22,22), '1C140E', '30241C'),
    11: (((0,-4), (12,-4), (20,-3), (27,-2), (33,2), (40,12)), (18,17,18), '140C09', '2A1D17'),
    19: (((0,-17), (23,-17), (32,-14), (40,-7), (48,3)), (21,14,21), '433C37', '746C65'),
    20: (((0,-13), (16,-12), (24,-10.5), (32,-8), (40,-4), (48,6)), (31,24,22), '322624', '463836'),
    24: (((0,-21), (16,-20), (24,-17.5), (32,-13), (40,-9), (48,4)), (22,16,22), '1F1B17', '352E28'),
}
# Collars start here. Nothing is painted below.
COLLAR = {1: -17, 3: 6, 6: -19, 8: -13, 9: -14.5, 11: -10, 19: -17.5, 20: -30, 24: -22}

# Necks whose own hair or stubble below the line is kept.
KEPT = 1, 3, 8, 9

# Depth of the back edge of each ear or hat ribbon, left then right. The
# strands fade into the untouched hair just behind it.
BEHIND = {1: (93, 93), 3: (89, 90), 6: (97, 96), 8: (111, 101), 9: (96, 96),
          11: (79, 80), 19: (95, 94), 20: (95, 92), 24: (96, 96)}


def _rgb(dye):
    return np.array([int(dye[k:k+2], 16) for k in (0, 2, 4)], float)


def line(i, x):
    """Lower limit of the hair, a little uneven from side to side."""
    along, height = zip(*NAPE[i][0])
    return np.interp(abs(x), along, height) + .9*np.sin(.31*x + i) + .6*np.sin(.83*x + 2.*i)


def rim(i, x):
    left, middle, right = NAPE[i][1]
    return np.interp(x, [-36., -8., 8., 36.], [right, middle, middle, left])


def course(i, x, z):
    """Strands share one value of this from the root up to the knot."""
    knot = NAPE[i][1][1] + 47.
    # A slow drift keeps neighbouring locks from running dead straight.
    x = x + .8*np.sin(.11*z + .13*x + i) + .45*np.sin(.23*z - .19*x)
    return x * (52. / np.maximum(12., knot - z))**1.15


def follow(i, start, z):
    """Sideways position of the strand that grows at `start`, further up."""
    knot = NAPE[i][1][1] + 47.
    x, z0 = start
    return x * (np.maximum(12., knot - z) / np.maximum(12., knot - z0))**1.15


def _wave(rng, u, z, pitch, drift):
    total = 0.
    for _ in range(7):
        k = rng.uniform(.6, 1.6) / pitch
        total = total + np.sin(2.*pi*(k*u + rng.uniform(-1., 1.)*drift*z/pitch) + rng.uniform(0., 2.*pi))
    return total / 1.87


def strands(i, x, z):
    """Fine, middle, lock-sized and single-hair height, each about -1 to 1."""
    rng = np.random.default_rng(4127 + 37*i)
    u = course(i, x, z)
    return (_wave(rng, u, z, 1.3, .03), _wave(rng, u, z, 3.6, .035),
            _wave(rng, u, z, 9., .05), _wave(rng, u, z, .8, .02))


class Skull:
    """Tells the scalp from the ears and ribbons that stand off it."""

    def __init__(self, points):
        self.inner = np.full((2, 40, 50), 99.)
        keep = abs(points[:, 0]) > 28.
        points = points[keep]
        np.minimum.at(self.inner, self._cell(points), abs(points[:, 0]))

    def _cell(self, q):
        return ((q[:, 0] > 0.).astype(int), ((q[:, 1]-60.)/2.).clip(0, 39).astype(int),
                ((q[:, 2]+50.)/2.).clip(0, 49).astype(int))

    def __call__(self, x, y, z):
        q = np.column_stack((x, y, z))
        return np.where(abs(x) < 32., 1., step(5.5, 3.5, abs(x)-self.inner[self._cell(q)]))


def _area(i, x, y, z):
    """Back of the neck between the ears and below the headwear."""
    back = np.where(x > 0., *BEHIND[i])
    return step(back+1., back+8., y) * step(rim(i, x)+1.2, rim(i, x)-.6, z)


def relief(i, points):
    """Raise the gathered locks and thin out the blunt lower edge."""
    if i not in NAPE:
        return points
    x, y, z = points.T
    over = z - line(i, x)
    area = _area(i, x, y, z) * Skull(points)(x, y, z)
    _, mid, lock, _ = strands(i, x, z)
    ledge = -.9*step(-3., 2., over)*step(11., 3., over)
    lift = area * (step(3., 12., over)*(.42*lock + .16*mid) + (0. if i in (3, 8) else ledge))
    out = np.column_stack((x*.35, np.maximum(20., y-52.), np.zeros(len(x))))
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    return points + lift[:, None]*out


def emboss(image, height, valid, gain):
    """Add the slope of a painted height to a tangent-space normal map."""
    size = len(image)
    field = np.where(valid, height, 0.)
    dx, dy = np.zeros((size, size)), np.zeros((size, size))
    ok = valid[:, 2:] & valid[:, :-2] & valid[:, 1:-1]
    dx[:, 1:-1] = np.where(ok, field[:, 2:]-field[:, :-2], 0.)
    ok = valid[2:] & valid[:-2] & valid[1:-1]
    dy[1:-1] = np.where(ok, field[2:]-field[:-2], 0.)
    r, c = np.nonzero(valid)
    normal = image[r, c].astype(float)/127.5 - 1.
    normal[:, 0] -= gain*dx[r, c]
    normal[:, 1] += gain*dy[r, c]
    normal /= np.maximum(1.e-8, np.linalg.norm(normal, axis=1, keepdims=True))
    image[r, c] = np.rint(127.5*(normal+1.)).clip(0, 255)


def retouch(i, v, tri, uv, base, tone):
    """Repaint the nape. `tone` supplies clean skin colour at a point."""
    if i not in NAPE:
        return
    from finish import raster
    hair, glint = _rgb(NAPE[i][2]), _rgb(NAPE[i][3])
    x, y, z = v[tri].mean(1).T
    skull = Skull(v)
    near = (y > 68.) & (abs(x) < 66.) & (z > -40.) & (z < 40.)
    faces, chart = v[tri[near]], uv[near]
    source = base['D'].copy()
    for size in {len(im) for im in base.values()}:
        active = np.zeros((size, size), bool)
        height = np.zeros((size, size))
        for j, r, c, w in raster(chart*[size, -size] + [-.5, size-.5], size):
            q = np.einsum('ijk,ij->ik', faces[j], w)
            x, y, z = q.T
            fine, mid, lock, hairs = strands(i, x, z)
            over = z - line(i, x)
            scalp = skull(x, y, z)
            area = _area(i, x, y, z) * scalp
            # Each strand emerges at its own height. Between them the scalp
            # shows for a short way before the locks close up.
            grow = step(-.45, .55, over/3.4 - .5 + .9*hairs + .35*fine + .2*mid + .15*lock)
            grow = grow * step(-3.6, -.5, over)
            ratio = max(1, len(source) // size)
            area = area * step(COLLAR[i], COLLAR[i]+1.6, z)
            # What is left of the old cropped edge goes back to skin, round
            # to the hollow behind each ear.
            old = source[r*ratio, c*ratio].astype(float)
            crop = np.maximum(step(88., 66., old.mean(1)), step(34., 20., old[:, 0]-old[:, 2]))
            low = step(rim(i, x)+1., rim(i, x)-1., z) * step(COLLAR[i], COLLAR[i]+1.6, z)
            back = np.where(x > 0., *BEHIND[i])
            low *= scalp * step(back+1., back+6., y) * step(-34., -26., over)
            bare = low * (1.-area*grow) * step(2.5, .5, over) * crop * (0. if i in KEPT else 1.)
            cover = area * grow
            # The backs of the ears stand in the same space as this hair.
            skin = old
            ear = step(22., 40., skin[:, 0]-skin[:, 2])*step(62., 84., skin.mean(1))
            ear = ear * step(30., 36., abs(x)) * step(3., 7., over)
            cover = cover*(1.-ear)
            on = (cover > .004) | (bare > .004)
            r, c, q, over = r[on], c[on], q[on], over[on]
            cover, bare = cover[on], bare[on]
            fine, mid, lock = fine[on], mid[on], lock[on]
            active[r, c] = np.maximum(cover, bare) > .4
            height[r, c] = cover*(.5*fine + .8*mid + .9*lock)
            shade = step(0., 5., rim(i, q[:, 0])-q[:, 2])
            for tag, image in base.items():
                if len(image) != size:
                    continue
                old = image[r, c, :3].astype(float)
                if tag == 'D':
                    skin = tone(q)
                    old += (skin-old)*bare[:, None]
                    level = .30 + .22*fine + .20*mid + .17*lock
                    target = hair + (glint-hair)*level.clip(-.35, 1.)[:, None]
                    target = target * (.62 + .38*shade)[:, None]
                elif tag == 'MSK':
                    old += (np.array([150., 0., 20.])-old)*bare[:, None]
                    target = np.array([0., 0., 240.])
                elif tag == 'ORM':
                    target = old.copy()
                    target[:, 1] = 142. - 14.*mid
                    target[:, 2] = 0.
                else:
                    target = np.array([128., 128., 255.])
                image[r, c, :3] = np.rint(old + (target-old)*cover[:, None]).clip(0, 255)
        if len(base['N']) == size:
            emboss(base['N'], height, active, .13)


def add(g):
    """Cards along the same strands, rooted at the line and tucked at the rim."""
    from mathutils import Vector
    i = g.i
    if i not in NAPE:
        return
    rng = Random(6011 + 17*i)
    wide = NAPE[i][0][-1][0] - 5.
    dyes = NAPE[i][2], NAPE[i][3]
    count = 58 if wide > 30 else 38

    def surface(x, z):
        start = Vector((g.origin[0] + x*g.unit, .5, g.origin[2] + z*g.unit))
        return g.tree.ray_cast(start, (0., -1., 0.), 1.)[0]

    for n in range(count):
        fine = n % 4 == 3
        x = ((n + rng.uniform(.1, .9))*2./count - 1.)*wide
        low = max(float(line(i, x)), COLLAR[i]+1.)
        z0 = low + (rng.uniform(-1.2, 1.5) if fine else rng.uniform(.6, 7.))
        top = float(rim(i, x)) - rng.uniform(1.2, 2.6)
        if fine:
            top = min(top, z0 + rng.uniform(9., 15.))
        if top - z0 < 6.:
            continue
        steps = max(8, int((top-z0)/2.6))
        bow = rng.uniform(-1.1, 1.1)
        path = []
        for k in range(steps):
            t = k/(steps-1)
            z = z0 + (top-z0)*t
            p = surface(float(follow(i, (x, z0), z)) + bow*sin(pi*t), z)
            if p is None or (path and abs(p.y-path[-1].y) > .006):
                break
            path.append(p)
        if len(path) < 7:
            continue
        width = rng.uniform(1.1, 1.7) if fine else rng.uniform(2.1, 3.4)
        rows = []
        for k, p in enumerate(path):
            t = k/(len(path)-1)
            ahead = path[min(len(path)-1, k+1)] - path[max(0, k-1)]
            across = Vector((ahead.z, 0., -ahead.x)).normalized()
            half = width*g.unit*.5*(.5 + .5*sin(pi*t) - .12*t)
            row = []
            for side in (-1, 0, 1):
                q = p + across*side*half
                edge = g.tree.ray_cast((q.x, p.y+.008, q.z), (0., -1., 0.), .016)[0]
                if edge is not None:
                    q.y += max(-.0022, min(.0022, edge.y-p.y))
                # Lift a loose hair at its free end, and lay a lock flat.
                q.y += .00012 + (.00085-.0002*abs(side))*sin(pi*t) + (.0012*t*t if fine else 0.)
                row.append(q)
            rows.append(row)
        start = len(g.verts)
        g.ribbon(rows, dyes[1] if n % 5 == 1 else dyes[0], 0 if fine else 1)
        g.follow.update(range(start, len(g.verts)))
