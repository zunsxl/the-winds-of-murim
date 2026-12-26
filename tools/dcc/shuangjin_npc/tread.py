"""Plant raised heels in rest space without changing the calf or the hem."""
import numpy as np

from figure import BOOTS, INSEAM, SEALED, lerp, step


# Start of the rise along each last, toe=0 and heel=1. Straight soles can
# pitch as a unit. The curved lasts bend mostly behind the ball of the foot.
# The pilot, cook and florist only need one shoe reset.
RISE = {
    2: (None, 0.), 8: (0., None), 11: (0., 0.), 12: (.46, .49),
    15: (0., 0.), 20: (.15, .08), 21: (0., None), 22: (.44, .44),
    23: (.21, .21), 24: (.20, .20),
}


# Skirts that sit too close behind the heel for the lining to rise by itself.
CLOSE = (12, 18, 22)
# How much of a hidden shaft to take away, and between which heights.
SHAFT = {10: (.45, .152, .230), 12: (.5, .062, .125), 22: (.5, .062, .125)}


def _foot(v, edges, side, ceiling):
    # Follow the welded shoe. The broker's low skirt overlaps the entire
    # foot in projection and joins the ankle just above the cutoff.
    x, _, z = v.T
    seeds = (side * x > 0.) & (z < .010)
    a, b = edges[(z[edges] < ceiling).all(axis=1)].T
    while True:
        count = seeds.sum()
        seeds[a[seeds[b]]] = True
        seeds[b[seeds[a]]] = True
        if seeds.sum() == count:
            return seeds


def _settle(points, start, ceiling, arch):
    # Estimate heading from the sole, not the flared cuff or the hips.
    xy, z = points[:, :2], points[:, 2]
    low = z < .075
    axis = np.linalg.eigh(np.cov(xy[low].T))[1][:, 1]
    axis *= np.sign(axis[1])
    along = xy @ axis
    length = np.ptp(along[low])
    t = (along - along[low].min()) / length
    arm = length * (t - start)
    if start:
        radius = np.hypot(arm, .12 * length)
        gain = .5 * (1. + arm / radius)
        arm = .5 * (arm + radius)
    else:
        gain = 1.

    # Solve the common supporting line of the two contact patches. The
    # native toe curl and the arch survive the correction.
    fore, heel = t < .50, t > .70
    # Both of the carrier's soft soles sag slightly at the waist.
    base = z + arch * step(.41, .59, t) * step(.81, .64, t)
    a, b = 0., .55
    for _ in range(28):
        slope = (a + b) * .5
        level = base - slope * arm
        if level[fore].min() < level[heel].min():
            a = slope
        else:
            b = slope
    pitch = slope * gain
    cosine = 1. / np.sqrt(1. + pitch**2)
    floor = (level - level.min()) * cosine
    # Leave a little compliance in the last millimetre of the tread.
    floor *= .2 + .8 * step(0., .0015, floor)
    blend = step(ceiling, .050, z)
    shift = (cosine - 1.) * arm + pitch * cosine * (z - .035)
    points[:, :2] += (blend * shift)[:, None] * axis
    points[:, 2] = z + blend * (floor - z)
    return points


def plant(f, vertices, edges):
    """Return normalized vertices in the original survey order."""
    result = vertices.copy()
    i = f.p.i
    if i not in RISE:
        return result
    ceiling = .087 if i == 12 else .145
    v = np.asarray(vertices, dtype=float) * f.p.height
    for side, start in zip((1, -1), RISE[i]):
        if start is not None:
            shoe = _foot(v, edges, side, ceiling)
            arch = .0017 if i == 20 else 0.
            result[shoe] = _settle(v[shoe], start, ceiling, arch) / f.p.height
    return result


def _walk(d, a, b, cost):
    for _ in range(400):
        u, w = d[a] + cost, d[b] + cost
        if not ((u < d[b] - 1e-7).any() or (w < d[a] - 1e-7).any()):
            break
        np.minimum.at(d, b, u)
        np.minimum.at(d, a, w)
    return d


def _even(points, edges, region, passes=10):
    """Relax the inside of a region. Its outermost vertices stay put."""
    a, b = edges[region[edges].any(axis=1)].T
    n = len(points)
    count = np.maximum(np.bincount(np.r_[a, b], minlength=n), 1)
    free = region & (np.bincount(np.r_[a, b], np.r_[~region[b], ~region[a]], n) == 0)
    for _ in range(passes):
        for row in points.T:
            mean = (np.bincount(a, row[b], n) + np.bincount(b, row[a], n)) / count
            row[free] = (.4 * row + .6 * mean)[free]
    return points


def ascent(v, tri):
    """Detour from the soles to each point along the surface. Legs have almost none."""
    a, b = np.concatenate((tri[:, :2], tri[:, 1:], tri[:, ::2])).T
    low = (v[a, 2] < .33) & (v[b, 2] < .33)
    a, b = a[low], b[low]
    return _walk(np.where(v[:, 2] < .018, 0., 9.), a, b, np.linalg.norm(v[a] - v[b], axis=1)) - v[:, 2]


def stubs(f, v, triangles):
    """Find each leg by its climb from the sole. Returns the side, or 0 for cloth."""
    tri = triangles
    climb = ascent(v, tri)
    face = np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]])
    normal = np.stack([np.bincount(tri.ravel(), np.repeat(face[:, k], 3), len(v))
                       for k in range(3)], axis=1)
    side = np.zeros(len(v), dtype=int)
    for s in (1, -1):
        x, y = (v[:, :2] - shank(f, s, v[:, 2])).T
        leg = (climb < .04) & (np.hypot(x, y) < .06) & (v[:, 2] < .3)
        side[leg & (x * normal[:, 0] + y * normal[:, 1] > 0.)] = s
    return side


def shank(f, side, z):
    """Centre of a shin at each height."""
    _, knee, ankle = f.legs[side]
    return ankle[:2] + ((z - ankle[2]) / (knee[2] - ankle[2]))[:, None] * (knee - ankle)[:2]


def rings(f, v, tri, uv, slots):
    """Cut level rings into the part of each leg that a sealed skirt hides.

    The raised cap leaves this wall in slivers from hem to knee, and any change
    along one of those shows as a saw edge. Whole triangles are cut, together
    with their neighbours, so that the surface stays closed.
    """
    if f.p.i not in SEALED:
        return v, tri, uv, slots
    for level in f.p.skirt + np.array((-.003, .010, .024, .040, .058, .080)):
        near = stubs(f, v, tri) != 0
        q = np.roll(tri, -1, axis=1)
        lo, hi = np.minimum(v[tri, 2], v[q, 2]), np.maximum(v[tri, 2], v[q, 2])
        split = near[tri] & near[q] & (lo < level - .002) & (hi > level + .002)
        if not split.any():
            continue
        t = np.where(split, (level - v[tri, 2]) / np.where(split, v[q, 2] - v[tri, 2], 1.), 0.)
        keys = np.minimum(tri, q).astype('int64') * len(v) + np.maximum(tri, q)
        ids, first, remap = np.unique(keys[split], return_index=True, return_inverse=True)
        point = (v[tri] + t[:, :, None] * (v[q] - v[tri]))[split][first]
        middle = np.full(tri.shape, -1)
        middle[split] = remap.ravel() + len(v)
        v = np.concatenate((v, point))
        done = ~split.any(axis=1)
        parts = [(tri[done], uv[done], slots[done])]
        cut = uv + t[:, :, None] * (np.roll(uv, -1, axis=1) - uv)
        for k in range(3):
            # One cut edge, then two that meet at corner k + 1.
            one = split[:, k] & (split.sum(axis=1) == 1)
            two = split[:, k] & split[:, (k + 1) % 3]
            order = [k, (k + 1) % 3, (k + 2) % 3]
            for rows, pattern in ((one, ((0, 3, 2), (3, 1, 2))),
                                  (two, ((3, 1, 4), (0, 3, 4), (0, 4, 2)))):
                corner = np.concatenate((tri[rows][:, order], middle[rows][:, order]), axis=1)
                coord = np.concatenate((uv[rows][:, order], cut[rows][:, order]), axis=1)
                for shape in pattern:
                    parts.append((corner[:, shape], coord[:, shape], slots[rows]))
        tri, uv, slots = (np.concatenate(k) for k in zip(*parts))
    return v, tri, uv, slots


def slim(f, vertices, triangles, thin=.45):
    """Taper the calf hidden by a sealed skirt to a smooth, narrow stem.

    Below the hem nothing changes. The section at the hem gives the shape of
    the rings above it, which keeps the line clean wherever cloth crosses it.
    """
    if f.p.i not in SEALED or f.p.i in BOOTS:
        return vertices
    v = np.asarray(vertices, dtype='d')
    side = stubs(f, v, triangles)
    result = np.asarray(vertices).copy()
    base = f.p.skirt + .004
    for s in (1, -1):
        own = np.flatnonzero((side == s) & (v[:, 2] > base - .012))
        x, y = (v[own, :2] - shank(f, s, v[own, 2])).T
        z, angle, radius = v[own, 2], np.arctan2(y, x), np.hypot(x, y)
        rim = abs(z - base) < .012
        turn = np.linspace(-np.pi, np.pi, 24, endpoint=False)
        nearby = np.exp(-((np.angle(np.exp(1j * (turn[:, None] - angle[rim])))) / .3)**2)
        rows = nearby @ radius[rim] / np.maximum(nearby.sum(axis=1), 1e-9)
        shape = np.interp(angle, np.r_[turn, np.pi], np.r_[rows, rows[0]])
        fit = shape * (1. - (1. - thin) * step(base, base + .05, z))
        radius = lerp(radius, np.minimum(fit, np.maximum(radius, fit * .8)), step(base - .004, base + .012, z))
        result[own, 0] = (shank(f, s, z)[:, 0] + np.cos(angle) * radius)
        result[own, 1] = (shank(f, s, z)[:, 1] + np.sin(angle) * radius)
    return result


def hem(f, v, triangles, table):
    """Let neighbouring points of a low hem and its lining move together.

    The heel sits right behind this cloth. Any scatter in how much of the leg
    each fold borrows shows as rags along the edge.
    """
    z = v[:, 2]
    top = f.p.skirt
    ring = np.flatnonzero((z < top + .03) & (abs(v[:, 0]) < .2) & (ascent(v, triangles) > .02))
    mean = np.empty((len(table), len(ring)))
    for part in np.array_split(np.arange(len(ring)), 1 + len(ring) // 500):
        away = v[ring[part], None] - v[ring]
        near = np.exp(-((away[:, :, :2] ** 2).sum(axis=2) / .014**2 + (away[:, :, 2] / .03)**2))
        mean[:, part] = table[:, ring] @ (near / near.sum(axis=1)[:, None]).T
    # The average must not lend a leg any more of the opposite one.
    side = v[ring, 0] > (f.legs[1][2][0] + f.legs[-1][2][0]) * .5
    for name, row in f.ids.items():
        if name.startswith(('thigh', 'calf', 'foot', 'ball')):
            other = side == name.endswith('_r')
            spare = np.where(other, np.maximum(mean[row] - table[row, ring], 0.), 0.)
            mean[row] -= spare
            mean[f.ids['pelvis']] += spare
    table[:, ring] = lerp(table[:, ring], mean, step(top + .03, top - .005, z[ring]))
    return table


def part(f, vertices, edges):
    """Give the instructor two trouser legs.

    The sculpt fuses them along the groove at the front and back. Lift that
    strip under the tunic, which leaves two inseams a finger apart.
    """
    if f.p.i != 15:
        return vertices
    result = np.asarray(vertices).copy()
    x, y, z = result.T
    strip = step(.0135, .004, abs(x - INSEAM))
    strip *= (z > .15) & (z < .312) & (y > -.066) & (y < .081)
    # Keep the lifted cuffs inside the front and back of the groove.
    result[:, 1] = lerp(y, np.clip(y, -.018, .044), step(0., .3, strip))
    result[:, 2] = z + (.312 - z) * strip
    return _even(result, edges, strip > .01)


def hollow(f, vertices, triangles, edges, top=.33):
    """Raise the hidden cap of a solid skirt so the legs can part inside it.

    A few centimetres of cap cannot span two feet a pace apart. Lifted to the
    knees, the same surface becomes the legs and the lining of the garment.
    The height depends on the plan position alone, so the lining cannot fold
    over itself, and it is bounded by the narrowest cloth around it. The hem,
    the shoes, the UVs and everything seen from outside stay put.
    """
    if f.p.i not in SEALED:
        return vertices
    v = np.asarray(vertices, dtype='d')
    x, y, z = v.T
    tri = triangles
    face = np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]])
    normal = np.stack([np.bincount(tri.ravel(), np.repeat(face[:, k], 3), len(v))
                       for k in range(3)], axis=1)
    normal /= np.maximum(np.linalg.norm(normal, axis=1), 1e-20)[:, None]
    middle = (f.legs[1][2] + f.legs[-1][2]) * .5
    dx, dy = x - middle[0], y - middle[1]
    radius, angle = np.hypot(dx, dy), np.arctan2(dy, dx)
    outward = (dx * normal[:, 0] + dy * normal[:, 1]) / np.maximum(radius, 1e-6)

    # The legs climb straight up from the soles. Anything else is cloth.
    low = (z < .25) & (abs(x) < .2)
    a, b = edges[low[edges].all(axis=1)].T
    climb = _walk(np.where(z < .018, 0., 9.), a, b, np.linalg.norm(v[a] - v[b], axis=1)) - z
    leg = low & (climb < .012) & ((normal[:, 2] > -.3) | (z < .04))
    under = low & ~leg & (z > .03) & (outward < .3)
    a, b = edges[under[edges].all(axis=1)].T
    lining = np.zeros(len(v), dtype=bool)
    lining[np.argmin(np.where(under & (z > .043) & (normal[:, 2] < -.5), radius, 9.))] = True
    while True:
        count = lining.sum()
        lining[a[lining[b]]] = True
        lining[b[lining[a]]] = True
        if lining.sum() == count:
            break
    if count < 600:
        raise ValueError('Could not find the underside of the skirt on ' + f.p.stem)

    # Narrowest radius of the outer cloth per direction, up to each level.
    levels = np.arange(.03, top + .031, .015)
    sectors = 48
    shell = (outward > .3) & (climb > .014) & ~lining & (z < top + .04) & (radius > .04) & (radius < .2)
    wall = np.full((sectors, len(levels)), 9.)
    row = np.floor((angle[shell] + np.pi) / (2. * np.pi) * sectors).astype(int) % sectors
    np.minimum.at(wall, (row, np.clip(np.rint((z[shell] - .03) / .015).astype(int), 0,
                                      len(levels) - 1)), radius[shell])
    wall = np.minimum.reduce([np.roll(wall, k, axis=0) for k in (-1, 0, 1)])
    wall = np.minimum(np.minimum.accumulate(wall, axis=1), .2)
    ids = np.flatnonzero(lining)
    t = (angle[ids] + np.pi) / (2. * np.pi) * sectors - .5
    row = np.floor(t).astype(int)
    t = (t - row)[:, None]
    around = lerp(wall[row % sectors], wall[(row + 1) % sectors], t)
    # Lean the lining away from the cloth as it rises.
    boots = f.p.i in BOOTS
    clearance = (.004, .007) if boots else (.010, .014)
    room = around - (clearance[0] + clearance[1] * ((levels - .03) / top)) - radius[ids, None]
    inside = np.logical_and.accumulate(room > 0., axis=1)
    last = inside.sum(axis=1) - 1
    n = np.arange(len(ids))
    height = np.where(last < 0, 0., levels[np.maximum(last, 0)])
    after = np.minimum(last + 1, len(levels) - 1)
    span = room[n, np.maximum(last, 0)] - room[n, after]
    height += np.where((last >= 0) & (after > last),
                       .015 * np.clip(room[n, np.maximum(last, 0)] / np.maximum(span, 1e-6), 0., 1.), 0.)
    height = np.minimum(height, top)

    # Leave each leg vertically before arching over to the lining.
    def distance(other):
        ring = np.unique(edges[other[edges].any(axis=1) & lining[edges].any(axis=1)])
        ring = v[ring[other[ring]], :2]
        return np.concatenate([np.sqrt(((part[:, None] - ring) ** 2).sum(axis=2)).min(axis=1)
                               for part in np.array_split(v[ids, :2], 1 + len(ids) // 500)])

    gap = distance(leg)
    rise = 1. - np.clip(1. - gap / .016, 0., 1.) ** 3
    result = np.asarray(vertices).copy()
    result[ids, 2] = z[ids] + np.maximum(height - z[ids], 0.) * rise

    # Behind a heel the hem leaves no room for that. Build the passage there:
    # up along the shin to the knee, over, and down the inside of the cloth.
    # A shorter one would be dragged through the cloth by the trailing leg.
    across = gap + distance(~leg & ~lining)
    narrow = step(.060, .042, across) * (f.p.i in CLOSE)
    t = gap / np.maximum(across, 1e-6)
    lift = np.maximum(.25 * (1. - abs(2. * t - 1.) ** 3), z[ids])
    for side in (1, -1):
        own = np.flatnonzero((narrow > 0.) & (x[ids] * side > middle[0] * side))
        k = ids[own]
        out = v[k, :2] - shank(f, side, z[k])
        turn = np.arctan2(out[:, 1], out[:, 0])
        sx, sy = (v[shell, :2] - shank(f, side, z[shell])).T
        cloth = np.full((sectors, len(levels)), 9.)
        np.minimum.at(cloth, (((np.arctan2(sy, sx) + np.pi) / (2. * np.pi) * sectors).astype(int) % sectors,
                              np.clip(np.rint((z[shell] - .03) / .015).astype(int), 0, len(levels) - 1)),
                      np.hypot(sx, sy))
        cloth = np.minimum.reduce([np.roll(cloth, n, axis=0) for n in (-1, 0, 1)])
        cloth = np.minimum.reduce([cloth, np.roll(cloth, 1, axis=1), np.roll(cloth, -1, axis=1)])
        spot = (turn + np.pi) / (2. * np.pi) * sectors - .5
        row = np.floor(spot).astype(int)
        level = np.clip((lift[own] - .03) / .015, 0., len(levels) - 1.001)
        column = level.astype(int)
        wide = lerp(*[lerp(cloth[(row + n) % sectors, column], cloth[(row + n) % sectors, column + 1],
                           level - column) for n in (0, 1)], spot - row)
        base = np.hypot(*out.T)
        rim = base - gap[own]
        hidden = step(z[k], z[k] + .05, lift[own])
        tube = rim * (1. - .5 * step(.062, .125, lift[own]))
        hang = np.maximum(np.minimum(wide - .012, base + across[own] - gap[own]), tube + .004)
        reach = lerp(base, lerp(tube, hang, step(.3, .95, t[own])), hidden)
        spread = (reach / np.maximum(base, 1e-6))[:, None]
        target = shank(f, side, lift[own]) + out * spread
        result[k, :2] = lerp(result[k, :2], target, narrow[own, None])
        result[k, 2] = lerp(result[k, 2], lift[own], narrow[own])
    if f.p.i in SHAFT:
        # Slim the leg hidden above the hem, or its shaft would cut through
        # the back of the robe at every step.
        thin, start, end = SHAFT[f.p.i]
        near = leg.astype('d')
        near[ids] = step(.026, 0., gap) * (1. - narrow)
        for side in (1, -1):
            own = np.flatnonzero((near > 0.) & (x * side > middle[0] * side))
            level = result[own, 2]
            axis = shank(f, side, level)
            scale = 1. - thin * near[own] * step(start, end, level)
            result[own, :2] = axis + (result[own, :2] - axis) * scale[:, None]

    # Even out the steep walls. The boundary with the shoes and the hem is held.
    if boots:
        return _even(result, edges, lining | leg & (result[:, 2] > .085), 24)
    return _even(result, edges, lining)
