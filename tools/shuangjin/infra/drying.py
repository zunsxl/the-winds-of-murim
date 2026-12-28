"""Hand-pressed tile stock and the lane side of its drying boards."""
import numpy as np

from tools.shuangjin.infra import stone as st


# Alongside the turned pairs, three standing runs are drip ends for the eaves.
# Bay, level and place are zero-based in drying_shelf.
DRIPS = {(1, 1, 2), (5, 1, 2), (6, 1, 2)}


def _divide(m, origin, axes, cuts):
    """Cut right through the last bevelled blank, sharing the edge vertices.

    Keep the metre UVs of both sides of each cut, including the grain on the timber.
    Return points in the workpiece frame and the corresponding paint.
    """
    start = m.count - len(m.v[-1])
    first = len(m.faces)
    while first and min(m.faces[first - 1]) >= start:
        first -= 1
    points = list((m.v[-1] - origin) @ axes)
    faces = [tuple(j - start for j in f) for f in m.faces[first:]]
    charts = m.fuv[first:]
    for axis, position in cuts:
        dist = [p[axis] - position for p in points]
        shared, parts, uv = {}, [], []
        for face, chart in zip(faces, charts):
            sides = [dist[j] for j in face]
            if min(sides) >= -1e-8 or max(sides) <= 1e-8:
                parts.append(face)
                uv.append(chart)
                continue
            rings, maps = ([], []), ([], [])
            for k, a in enumerate(face):
                b = face[k - 1]
                if min(dist[a], dist[b]) < -1e-8 and max(dist[a], dist[b]) > 1e-8:
                    key = min(a, b), max(a, b)
                    t = dist[b] / (dist[b] - dist[a])
                    if key not in shared:
                        shared[key] = len(points)
                        points.append(points[b] + t * (points[a] - points[b]))
                    edge = chart[k - 1] + t * (chart[k] - chart[k - 1])
                    for ring, u in zip(rings, maps):
                        ring.append(shared[key])
                        u.append(edge)
                if dist[a] < 1e-8:
                    rings[0].append(a)
                    maps[0].append(chart[k])
                if dist[a] > -1e-8:
                    rings[1].append(a)
                    maps[1].append(chart[k])
            parts.extend(map(tuple, rings))
            uv.extend(map(np.asarray, maps))
        faces, charts = parts, uv
    m.faces[first:] = [tuple(j + start for j in f) for f in faces]
    m.fuv[first:] = charts
    m.fmat[first:] = [m.fmat[first]] * len(faces)
    m.count = start + len(points)
    m.c[-1] = np.tile(m.c[-1][0], (len(points), 1))
    return np.array(points), m.c[-1]


def standing(m, base, axes, colour, rng, hollow, drip):
    """Form the clay above the 24 mm stops. The entire bottom edge stays seated."""
    m.box(base + .115 * st.UP, (.018, .22, .23), "Tile_Roof", axes, .004, colour)
    cuts = [(2, .024), (2, .093), (2, .162)]
    if drip:
        cuts += [(1, -.057), (1, 0.), (1, .057)]
    p, c = _divide(m, base, axes, cuts)
    x, y, z = p.T
    t = np.clip((z - .024) / .206, 0., 1.)
    edge = y / .110
    # A shallow pan follows the same profile as the pan under the roof covers.
    # Turn the scalloped ends up while they dry on their straight back edges.
    hollow += rng.uniform(-.002, .002)
    x += t * rng.uniform(-.006, .006) + 4 * t * (1 - t) * hollow
    shoulder = rng.uniform(.054, .078) if drip else 0.
    height = rng.uniform(.001, .016)
    slant = rng.uniform(-.008, .008)
    z -= t * (height + abs(slant) + slant * edge + shoulder * np.abs(edge) ** 1.6)
    y -= t * edge * rng.uniform(.001, .008)

    # Darker clay in the comb. The cut at the head dries before the belly.
    lip = st.smooth(.93, .997, t) + .40 * st.smooth(.93, 1., np.abs(edge))
    c[:, 0] += .13 * (1 - st.smooth(.02, .30, t)) - .12 * lip
    c[:, 1] = .12 + rng.uniform(.0, .13) + .28 * lip
    m.c[-1] = np.clip(c, 0., 1.)
    m.v[-1] = p @ axes.T + base


def stacked(m, centre, axes, colour, rng):
    """A flat ridge tile, dressed at one corner. Both stacking faces stay level."""
    m.box(centre, (.23, .22, .018), "Tile_Roof", axes, .003, colour)
    p = (m.v[-1] - centre) @ axes
    x, y, z = p.T
    end = rng.choice((-1, 1))
    shoulder = ((end * x > 0) & (y < 0)).astype(float)
    x -= end * shoulder * rng.uniform(.001, .012)
    y += shoulder * rng.uniform(.002, .009)
    c = m.c[-1]
    c[:, 0] = np.clip(c[:, 0] + .08 * (z < 0) - .065 * shoulder, 0., 1.)
    c[:, 1] = .22 + .20 * shoulder
    m.v[-1] = p @ axes.T + centre


def board(m, ax, a, b, z, place):
    """Worn edge where the tile maker sets down the next stack. No dip in the bed."""
    m.beam(ax(a, .28, z), ax(b, .28, z), .42, .035, "Timber_Worn", .006, (.3, .2, 0, .9))
    origin = ax(0, 0, z)
    p, c = _divide(m, origin, ax.r, [(0, place + k) for k in (-.25, -.09, -.015, .115, .26)])
    x, y, h = p.T
    front = 1. - st.smooth(.076, .10, y)
    touch = front * np.exp(-((x - place) / .16) ** 2)
    y += .007 * touch + .006 * front * np.exp(-((x - place + .015) / .025) ** 2)
    c[:, 0] += .10 * (h < 0.) - .19 * touch
    c[:, 1] += .46 * touch * st.smooth(-.016, .014, h)
    m.v[-1] = p @ ax.r.T + origin


def bearer(m, ax, x, z, lashed, rng):
    """The adzed end below the board. Leave the tied repair square."""
    origin = ax(x, .28, z + .565)
    m.box(origin, (.085, .40, .075), "Timber_Worn", ax.r, .004, (.23, .12, .04, .6))
    p, c = _divide(m, origin, ax.r, [] if lashed else [(1, -.147)])
    front = 1. - st.smooth(-.195, -.15, p[:, 1])
    if not lashed:
        p[:, 2] += front * (p[:, 2] < 0) * rng.uniform(.008, .018)
    c[:, 0] -= .07 * front
    c[:, 1] += .28 * front
    m.v[-1] = p @ ax.r.T + origin
