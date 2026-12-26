"""Rebuild three melted topknots as wound hair.

Each knot is an open patch of the body skin. Lay it over an ellipsoid with the
hair in relief, then carry colour, normals and cards along it. The weaver's is
a neat roll. The other two are loose, with their coils in coils.py.
Units are thousandths of fitted height from the nose.
"""
from math import cos, pi, sin
from random import Random

import numpy as np

import coils
from figure import step

# Volume that finds the old knot, then centre, direction, half length along it
# and radius, turns of the roll, share of the patch it covers, and dyes.
KNOTS = {
    18: dict(path=[(-7,120,106,30), (10,100,116,17), (-22,98,120,19), (-48,120,106,20), (-66,112,104,22),
                   (20,134,99,12), (45,137,99,10), (49,112,97,8), (14,112,98,10)],
             centre=(-7,116,105.4), apex=(.12,.93,.36), size=(20,26), turns=2.4, share=.97,
             dyes=('222325', '66676A'), chroma=0.),
    20: dict(path=[(-4,165,85,34), (-5,140,84,28)],
             centre=(-4,147,90.2), apex=(-.1,.96,.26), size=(22,26), share=1., neck=.86, slack=1.5,
             dyes=('1A1817', '3B3530'), chroma=0.),
    23: dict(path=[(-4,108,88,24), (-20,112,75,30), (-36,108,70,26), (-4,124,60,40)],
             cut=[(-52.1,98.4,70.9,3.5)],
             centre=(-11,115,76.), apex=(.1,.85,.52), size=(15,19), share=.84, rim=.66, neck=.92, slack=1.4,
             dyes=('1B1918', '403A37'), chroma=11.),
}
# Polar angle where the hair meets the head.
OPEN = {18: 2.62, 20: 2.62, 23: 2.25}


def frame(i):
    knot = KNOTS[i]
    apex = np.array(knot['apex'], float)
    apex /= np.linalg.norm(apex)
    side = np.array([1., 0., 0.])
    return np.array(knot['centre'], float), side, np.cross(apex, side), apex


def _roll(i, turn, polar):
    """Phase across the roll. One whole step reaches the next coil out."""
    k = KNOTS[i]['turns']
    wander = .13*np.sin(turn + i) + .07*np.sin(2.*turn + 2.4*polar + i)
    return k*polar/OPEN[i] - turn/(2.*pi) + wander


def _rise(i, turn, polar):
    phase = _roll(i, turn, polar)
    f = phase - np.floor(phase)
    fat = np.sqrt(np.clip(1. - (2.*f-1.)**2, 0., 1.))
    # Coils flatten into the tip and where they pass onto the head.
    return (3.3*fat - 2.2) * step(.06, .5, polar) * step(OPEN[i], OPEN[i]-.35, polar)


def surface(i, turn, polar, rise=True):
    centre, side, up, apex = frame(i)
    long, wide = KNOTS[i]['size']
    out = (np.sin(polar)*np.cos(turn))[..., None]*side + (np.sin(polar)*np.sin(turn))[..., None]*up
    ray = out*wide + (np.cos(polar)*long)[..., None]*apex
    normal = out/wide + (np.cos(polar)/long)[..., None]*apex
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    lift = np.zeros_like(polar)
    if rise:
        # Pulled tighter on one side than the other, never a true ball.
        slack = .06*np.sin(2.*turn + i) + .05*np.sin(3.*turn - 2.*polar + 2.*i)
        slack = slack * KNOTS[i].get('slack', 1.)
        if i in coils.BANDS:
            lift = coils.rise(i, turn, polar) * step(OPEN[i], OPEN[i]-.3, polar)
        else:
            lift = _rise(i, turn, polar)
        lift = lift + wide*slack*np.sin(polar)**2
    return centre + ray + normal*lift[..., None], normal


def locate(i, points):
    """Turn, polar angle and clearance from the ellipsoid."""
    centre, side, up, apex = frame(i)
    long, wide = KNOTS[i]['size']
    q = points - centre
    a, b, c = q @ side / wide, q @ up / wide, q @ apex / long
    radius = np.sqrt(a*a + b*b + c*c)
    return np.arctan2(b, a), np.arccos(np.clip(c/np.maximum(radius, 1.e-6), -1., 1.)), (radius-1.)*min(long, wide)


def wound(i, points):
    """Vertices on the knot itself."""
    _, polar, clear = locate(i, points)
    return (polar < OPEN[i]-.2) & (abs(clear) < 15.)


def shape(points, tri, graph, i, patches, buried):
    """Move the old knot's own vertices. Its triangles and UVs stay."""
    if i not in KNOTS:
        return points
    import mend
    ids = mend.pick(points, tri, graph, KNOTS[i]['path'])
    ids, faces, loops, euler = mend.tidy(tri, ids, len(points))
    cut = KNOTS[i].get('cut', ())
    if len(loops) != 1 or euler + 2*len(cut) != 1:
        raise ValueError(f'Topknot {i}: {len(loops)} openings, euler {euler}')
    loop = np.array(loops[0])
    own = np.zeros(len(points), bool)
    own[ids] = own[loop] = True
    faces, sections = mend.sever(points, faces, graph, own, loop, cut)
    patch, inner, rho, theta, angle = mend._disk(faces, loop, points)
    rim = points[loop]
    coef = mend._spectrum(angle, rim, max(4, min(14, len(loop)//3)))
    centre, side, up, apex = frame(i)
    ring = rim - rim.mean(0)
    seen = np.unwrap(np.arctan2(ring @ up, ring @ side))
    sign = 1. if seen[-1] > seen[0] else -1.
    offset = np.angle(np.exp(1j*(seen - sign*angle)).mean())
    share = KNOTS[i]['share']
    r, a = rho[inner], theta[inner]
    # Where the knot leaves the cloth, if it takes more of the patch than that.
    rim_at = KNOTS[i].get('rim', share)
    base = mend._evaluate(coef, 1.-(1.-r)*(1.-rim_at)/max(1.e-6, 1.-share) if share < 1. else r, a)
    s = np.clip(r/share, 0., 1.)
    # A loose knot keeps part of the patch for a neck of its own.
    neck = KNOTS[i].get('neck', 1.)
    polar = np.arccos(1. - (1.-np.cos(OPEN[i]))*np.minimum(1., s/neck)**2)
    knot, _ = surface(i, sign*a + offset, polar)
    foot = mend._evaluate(coef, np.full_like(r, rim_at), a)
    join = (step(1., .86, s) if neck == 1. else 1.-((s-neck)/(1.-neck)).clip(0., 1.))[:, None]
    result = points.copy()
    result[patch[inner]] = np.where((r > share)[:, None], base, foot + (knot-foot)*join)
    # The knot is the highest point of the model. Keep the old stature exactly.
    top, now = points[own, 2].max(), result[patch, 2].max()
    if abs(top-now) > 2.:
        raise ValueError(f'Topknot {i}: {top-now:+.1f} from the old height')
    high = np.maximum(0., result[patch, 2]-centre[2])
    result[patch, 2] += (top-now) * (high/high.max())**2
    for near, ends in sections:
        # Straight in towards the middle of the skull.
        inward = [np.array([0., 60., 45.]) - result[e].mean(0) for e in ends]
        mend._tuck(result, graph, near, ends, [n/np.linalg.norm(n) for n in inward])
        patch = np.union1d(patch, near)
        buried[near] = True
    if patches is not None:
        patches.append((patch, KNOTS[i]['path'], {'fill': 'near', 'face': 0., 'chroma': KNOTS[i]['chroma'], 'reach': 24.}))
    return result


def _strand(i, turn, polar):
    """Fibre height that closes on itself around the roll."""
    rng = np.random.default_rng(823*i)
    c = 2.*pi*_roll(i, turn, polar)
    total = [0., 0.]
    for band, (low, high, n) in enumerate(((3, 9, 5), (11, 30, 9))):
        for _ in range(n):
            k = rng.integers(low, high)
            bend = rng.uniform(-1.3, 1.3)*np.sin(turn + rng.uniform(0., 6.3)) + rng.uniform(-1.6, 1.6)*polar
            total[band] = total[band] + np.sin(k*c + bend + rng.uniform(0., 6.3))
        total[band] = total[band] / (.62*n**.5*1.4)
    return total


def retouch(i, v, tri, uv, base, cover):
    """Dye the wound hair and emboss its fibres. `cover` marks the patch."""
    if i not in KNOTS:
        return
    from finish import raster
    from upsweep import _rgb, emboss
    dark, glint = (_rgb(d) for d in KNOTS[i]['dyes'])
    near = (cover[tri] > 0.).any(1)
    faces, chart, weight = v[tri[near]], uv[near], cover[tri[near]]
    for size in {len(im) for im in base.values()}:
        active = np.zeros((size, size), bool)
        height = np.zeros((size, size))
        for j, r, c, w in raster(chart*[size, -size] + [-.5, size-.5], size):
            q = np.einsum('ijk,ij->ik', faces[j], w)
            turn, polar, clear = locate(i, q)
            loose = i in coils.BANDS
            # The lifted ends stand well clear, but only away from the cloth.
            far = 5. + 9.*step(OPEN[i]-.2, OPEN[i]-.7, polar) if loose else np.full(len(q), 10.)
            on = (weight[j]*w).sum(1) * step(-6.5, -4., clear) * step(0., 3., far-clear)
            on *= step(OPEN[i]+.12, OPEN[i]-.05, polar)
            if loose:
                lock, fine, shade, groove = coils.strands(i, turn, polar)
            else:
                lock, fine = _strand(i, turn, polar)
                phase = _roll(i, turn, polar)
                f = phase - np.floor(phase)
                shade, groove = 0., np.sqrt(np.clip(1. - (2.*f-1.)**2, 0., 1.))
            active[r, c] = on > .4
            height[r, c] = on*(.55*lock + .5*fine)
            for tag, image in base.items():
                if len(image) != size:
                    continue
                old = image[r, c, :3].astype(float)
                if tag == 'D':
                    level = .30 + .22*lock + .2*fine + .16*shade
                    target = dark + (glint-dark)*level.clip(-.3, 1.)[:, None]
                    target = target * (.42 + .58*step(.05, .7, groove))[:, None]
                elif tag == 'MSK':
                    target = np.array([0., 0., 240.])
                elif tag == 'ORM':
                    target = np.column_stack((150. + 95.*step(0., .6, groove), 140.-10.*lock, 0.*lock))
                else:
                    target = np.array([128., 128., 255.])
                image[r, c, :3] = np.rint(old + (target-old)*on[:, None]).clip(0, 255)
        if len(base['N']) == size:
            emboss(base['N'], height, active, .12)


def add(g):
    """Wound cards that follow the roll, and a few ends that slip out of it."""
    from mathutils import Vector
    i = g.i
    if i not in KNOTS:
        return
    rng = Random(977*i)
    if i in coils.BANDS:
        _loose(g, rng)
        return
    turns = KNOTS[i]['turns']
    centre = Vector(g.origin + g.unit*frame(i)[0])

    def ground(turn, polar):
        p, n = surface(i, np.array(turn), np.array(polar))
        n = Vector(n)
        p = Vector(g.origin + g.unit*p)
        hit = g.tree.ray_cast(p + n*6.*g.unit, -n, 12.*g.unit)[0]
        return hit, n

    count = 64
    for k in range(count):
        loose = k % 5 == 4
        polar = .35 + (OPEN[i]-.8)*((k*.618) % 1.)
        turn = rng.uniform(0., 2.*pi)
        arc = rng.uniform(.5, .8) if loose else rng.uniform(1.1, 1.9)
        drift = OPEN[i]/turns/(2.*pi)
        steps = 11
        spots = []
        for j in range(steps):
            t = j/(steps-1)
            hit, n = ground(turn + arc*t, min(OPEN[i]-.3, polar + arc*t*drift))
            if hit is None or (spots and (hit-spots[-1][0]).length > .011):
                break
            spots.append((hit, n))
        if len(spots) < steps:
            continue
        for _ in range(2):
            spots[1:-1] = [(b[0].lerp((a[0]+c[0])*.5, .5), b[1])
                           for a, b, c in zip(spots, spots[1:], spots[2:])]
        width = rng.uniform(.9, 1.4) if loose else rng.uniform(2., 3.1)
        rise = rng.uniform(2.2, 4.6) if loose else 0.
        rows = []
        for j, (p, n) in enumerate(spots):
            t = j/(steps-1)
            ahead = spots[min(steps-1, j+1)][0] - spots[max(0, j-1)][0]
            across = n.cross(ahead).normalized()
            half = width*g.unit*.5*(.45 + .55*sin(pi*t) - .15*t)
            lift = .00016 + .0010*sin(pi*t) + rise*g.unit*t**2.4
            rows.append([p + across*side*half + n*(lift - .0002*abs(side)*sin(pi*t)) for side in (-1, 0, 1)])
        g.ribbon(rows, KNOTS[i]['dyes'][1 if k % 4 == 1 else 0], 0 if loose else 1)


def _loose(g, rng):
    """Cards along the coils, then tufts that carry on each lifted end."""
    from mathutils import Matrix, Vector
    i, unit = g.i, g.unit
    dyes = KNOTS[i]['dyes']
    _, side, up, apex = frame(i)
    basis = np.stack((side, up, apex), 1)

    def ground(turn, polar):
        p, n = surface(i, np.array(turn), np.array(polar))
        p, n = Vector(g.origin + unit*p), Vector(n)
        return g.tree.ray_cast(p + n*5.*unit, -n, 10.*unit)[0], n

    def lay(spots, width, lift, lane, k):
        rows, last = [], len(spots)-1
        for j, (p, n) in enumerate(spots):
            t = j/last
            ahead = spots[min(last, j+1)][0] - spots[max(0, j-1)][0]
            across = n.cross(ahead).normalized()
            half = width*unit*.5*(.45 + .55*sin(pi*t) - .15*t)
            rows.append([p + across*s*half + n*(.00016 + .0008*sin(pi*t) + lift*unit*t**2.2) for s in (-1, 0, 1)])
        g.ribbon(rows, dyes[1 if k % 4 == 1 else 0], lane)

    for k, (turns, polars, fine) in enumerate(coils.paths(i, rng)):
        spots = []
        for turn, polar in zip(turns, polars):
            hit, n = ground(turn, min(OPEN[i]-.35, polar))
            if hit is None or (spots and (hit-spots[-1][0]).length > .011):
                break
            spots.append((hit, n))
        if len(spots) < 7:
            continue
        for _ in range(3):
            spots[1:-1] = [(b[0].lerp((a[0]+c[0])*.5, .5), b[1]) for a, b, c in zip(spots, spots[1:], spots[2:])]
        lay(spots, rng.uniform(.9, 1.5) if fine else rng.uniform(2.2, 3.6), rng.uniform(1.5, 4.5) if fine else 0., 0 if fine else 1, k)

    for out, way, span, lift, reach in coils.ends(i):
        # Start on the lock itself, then leave along its slope.
        d = out*np.cos(.55*span) + way*np.sin(.55*span)
        turn, polar = np.arctan2(d[1], d[0]), np.arccos(np.clip(d[2], -1., 1.))
        root, n = ground(turn, polar)
        if root is None:
            continue
        ahead = Vector(basis @ (way*np.cos(.55*span) - out*np.sin(.55*span)))
        ahead = (ahead - n*ahead.dot(n)).normalized()
        cross = n.cross(ahead)
        for k in range(12):
            far = reach*rng.uniform(.66, 1.06)*unit
            aside, wave = rng.uniform(-2., 2.), rng.uniform(-.05, .05)
            p = g.tree.find_nearest(root + cross*aside*unit)[0]
            way = (ahead + n*rng.uniform(.25, .5) - cross*(.8*aside*unit/far) + cross*rng.uniform(-.13, .13)).normalized()
            spine = []
            for j in range(14):
                spine.append(p)
                near, away, _, _ = g.tree.find_nearest(p)
                over = (p-near).dot(away)/unit
                # Bend short of whatever lies in the way, and stay close enough
                # to the knot or the cloth to read as part of it.
                bend = .16*max(0., .6 + .35*j - over) - .12*max(0., over-3.6)
                way = (way + away*bend + cross*wave).normalized()
                p = p + way*far/13.
                if g.tree.find_nearest(p)[3] > 6.2*unit:
                    break
            if len(spine) < 6:
                continue
            last = len(spine)-1
            tilt = rng.uniform(-1., 1.)
            width = rng.uniform(2., 3.4)*unit
            rows = []
            for j, p in enumerate(spine):
                t = j/last
                along = (spine[min(last, j+1)] - spine[max(0, j-1)]).normalized()
                flat = (cross - along*cross.dot(along)).normalized()
                flat = Matrix.Rotation(tilt, 3, along) @ flat
                rows.append([p + flat*side*width*.5*(1. - .74*t) + n*.0002 for side in (-1, 0, 1)])
            g.ribbon(rows, dyes[k % 2], 0 if k % 6 == 5 else 1)
