"""Weather the same pieces of public stone where they take a load, a foot or a splash.

Plan units are metres. R = silt, G = polish, B = moss, A = shelter. Geometry is
shared with the city collision and the hand-set plants. Never remesh a flag.
"""
from __future__ import annotations

from typing import NamedTuple

import numpy as np

from tools.shuangjin.common import frame
from tools.shuangjin.infra import stone as st, turn
from tools.shuangjin.survey.geom import door_point

# The market, bank and pilgrimage walks. The heavy cart way uses the spacing of
# the north deck runners. The public lane across the yard remains open.
FOOT = ("ST-06", "ST-02", "ST-10", "ST-55a", "ST-26", "ST-43", "ST-44", "ST-58d",
        "ST-45a", "ST-04b", "ST-05a", "ST-05b", "ST-05c", "ST-38", "ST-49", "ST-47")
STAIRS = ("ST-04b", "ST-05b", "ST-47", "ST-55b")
CART = ("ST-00a", "ST-00b")
STOPS = ("D1-02", "D2-12", "D4-10", "D4-48", "D6-08")


def street_path(city, name):
    """The stone treads of the flights and arch. All these paths are walked."""
    street = next(row for row in city["streets"] if row["id"] == name)
    line = np.array(street["points"])[:, :2]
    if name == "ST-58a":
        line = line[[0, -1]]  # the separate landings and flights lie on a single axis
    return line, .5 * street["width"], False


def walks(city):
    """(plan line, half width, wheel tracks) for the strips in use."""
    street = {s["id"]: s for s in city["streets"]}
    for key in FOOT + CART + ("ST-00d",):
        s = street[key]
        line = np.asarray(s["points"])[:, :2]
        if key == "ST-00d":
            line = line[:3]  # the queue turns in from the freight road at the scale
        elif key == "ST-10":
            line = line[4:7]  # from the tea shop across the market
        elif key == "ST-04b":
            line = line[1:]  # the three orchard flights and their landings
        elif key == "ST-45a":
            line = line[1:].copy()  # emerge from the bend inside the well court
            line[0] += .25 * (line[1] - line[0])
        elif key == "ST-26":
            # Same two-metre radius as the worn stones of the gallery turn.
            theta = np.deg2rad(np.arange(0., 91., 15.))
            arc = turn.CORNER - 2. * np.column_stack([np.cos(theta), np.sin(theta)])
            line = np.vstack([line[:-4], arc, line[-2:]])
        half = .5 * s["width"]
        if key == "ST-49":
            half = .94  # a narrow line between the loose stones of the shore path
        elif key == "ST-38":
            half = 1.38  # keep to the inside of the coping on the climb
        yield line, half, s["cart"]
    for lot in city["lots"]:
        if lot["id"] in STOPS:
            yield np.array([lot["approach"]["to"][:2], door_point(lot)]), .96, False
    # The turn around the weigh pan and back towards the Customs House.
    yield np.array([(169, 101), (166, 97), (165, 89), (165.7, 87.5), (166.6, 86.4)]), 1.5, False
    yield np.array([(143, 91.5), (164, 92.5)]), 1.5, False
    # A porter cuts the corner on the way from Lantern Street to the gallery.
    # The practice walk enters through the other opening, west of the south wall.
    yield np.array([(288, 277.3), (283, 275.6), (281.2, 274.7), (280.3, 273.5), (280, 270)]), 1.6, False
    yield np.array([(280, 275), (285, 273), (285, 266), (291, 259), (302, 259)]), 1.25, False
    yield np.array([(280, 259), (291, 259), (292.5, 247), (291, 243)]), 1.45, False
    # Buckets return to the upper lane on the west side of the well.
    yield np.array([(356, 151.6), (359, 152.9), (360.1, 154.6), (361.1, 156.1)]), 1.6, False


def _reached(paths, lo, hi):
    for path, half, cart in paths:
        for a, b in zip(path, path[1:]):
            if np.all(np.maximum(a, b) + half + .35 > lo) and np.all(np.minimum(a, b) - half - .35 < hi):
                if np.array_equal(a, b):
                    continue
                yield a, b, half, cart


def traces(p, runs):
    """Paint the working width and the narrower passage people actually use."""
    wheels = np.zeros(len(p))
    ground = np.zeros(len(p))
    feet = np.zeros(len(p))
    drift = st.noise(p, .23, 621)
    for a, b, half, cart in runs:
        # Select tightly for the long diagonal roads and for separate landings on one tile.
        d = b - a
        v = p - a
        length = np.linalg.norm(d)
        u = (v[:, 0] * d[0] + v[:, 1] * d[1]) / length
        w = (v[:, 0] * d[1] - v[:, 1] * d[0]) / length
        end = u - np.clip(u, 0, length)
        ground = np.maximum(ground, 1 - st.smooth(half - .25, half + .32, np.hypot(w, end)))
        # Let the path drift between worn edges. The iron tyres keep to the
        # narrower line of the grooves carried across the north bridge.
        path = np.exp(-((w + .4 * drift) ** 2 + end ** 2) / min(.87, .51 * half) ** 2)
        if cart:
            track = np.abs(w + .075 * drift) - .78
            wheels = np.maximum(wheels, np.exp(-(track ** 2 + end ** 2) / .20 ** 2))
            path *= .64
        feet = np.maximum(feet, path)
    return ground, feet, wheels


class Stones(NamedTuple):
    ids: np.ndarray
    part: np.ndarray
    centre: np.ndarray
    normal: np.ndarray
    step: np.ndarray
    chip: np.ndarray
    lip: np.ndarray


def _stones(m, v):
    """Number connected pieces and find each crown, bevel and vertical return."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    size = np.fromiter(map(len, m.faces), int)
    start = np.r_[0, np.cumsum(size[:-1])]
    ids = np.fromiter((i for f in m.faces for i in f), int)
    after = np.roll(ids, -1)
    after[start + size - 1] = ids[start]
    part = connected_components(coo_matrix((np.ones(len(ids), np.int8), (ids, after)), shape=(len(v),) * 2), directed=False)[1]
    # A stone facing and its gravel backing can share a vertex. Keep all
    # those shared corners on the original, darker bed paint.
    material = np.array(m.slots)[m.fmat]
    stone = np.ones(len(v), bool)
    step = np.zeros(len(v), bool)
    np.logical_and.at(stone, ids, np.repeat(np.isin(material, ["Stone_Paver", "Stone_Pale", "Stone_Step"]), size))
    np.logical_or.at(step, ids, np.repeat(material == "Stone_Step", size))
    a, b, c = (v[ids[start + k]] for k in range(3))
    d = v[ids[start + size - 1]]
    normal = np.cross(b - a, c - a) + np.cross(c - a, d - a)
    up = normal[:, 2] / np.maximum(np.linalg.norm(normal, axis=1), 1e-12)
    lo = np.ones(len(v))
    np.minimum.at(lo, ids, np.repeat(up, size))
    # Recover each tilted top from the area-weighted planes of its flat faces.
    use = up > .98
    label = part[ids[start[use]]]
    n = normal[use]
    count = part.max() + 1

    def total(x):
        return np.bincount(label, x, minlength=count)

    support = total(np.sum(n * (a[use] + b[use] + c[use]) / 3, axis=1))
    plane = np.column_stack([total(x) for x in n.T])
    area = plane[:, 2]
    depth = (support[part] - np.sum(plane[part] * v, axis=1)) / np.maximum(1e-8, area[part])
    crown = stone & (area[part] > .0001) & (np.abs(depth) < .045)
    # The drop at the rim of a flag averages 12 mm. On stairs it can be
    # 18 mm. Pick deeper bites relative to each stone's own bevel.
    rim = crown & (lo < .2)
    drop = np.bincount(part, depth * rim) / np.maximum(1, np.bincount(part, rim))
    chip = crown * st.smooth(.001, .009, depth - np.clip(drop[part], .011, .018))
    # Follow one short edge back from the hollow to the lip of a chip.
    close = np.sum((v[ids] - v[after]) ** 2, axis=1) < .041 ** 2
    lip = np.zeros(len(v))
    np.maximum.at(lip, ids[close], chip[after[close]])
    np.maximum.at(lip, after[close], chip[ids[close]])
    use = np.flatnonzero(crown)
    centre = np.column_stack([np.bincount(part, w) for w in v[:, :2].T]) / np.bincount(part)[:, None]
    return Stones(use, part[use], centre * [1, -1] + frame.CENTRE, lo[use], step[use], chip[use], lip[use])


def _patches(centre):
    # Short lengths relaid together beside the sling, tea shop, queue, bank
    # drain, gate and pilgrim landing. Pick whole stones, never a brush stroke.
    flag = np.zeros(len(centre))
    for e, s, length, span in ((88.5, 224.3, 1.45, .78), (131, 250.2, .98, 1.4),
                               (165, 91.7, .87, 1.1), (259.4, 295.6, 1.1, .92),
                               (282, 275.15, 1.45, .81), (289, 259, 1.2, .74),
                               (294.8, 279.2, .68, .73), (164.4, 316.6, .68, 1.04),
                               (174.2, 284.8, .89, 1.4), (187, 386.2, 1.1, .77)):
        radius = np.hypot((centre[:, 0] - e) / length, (centre[:, 1] - s) / span)
        flag = np.maximum(flag, 1 - st.smooth(.65, 1.15, radius))
    return flag


def _worn(p, z, old, stones, traffic, radius):
    """Keep fine seams. A newly bedded flag is cleaner, rougher and less polished."""
    _, part, centre, normal, step, chip, lip = stones
    ground, feet, wheels = traffic
    age = (.091 * st.noise(centre, 2.08, 563) + .040 * st.noise(centre, .64, 518))[part]
    polish = st.smooth(-.6, .34, st.noise(centre, 1.48, 857))[part]
    patch = _patches(centre)[part]
    grit = st.noise(p, 3.9, 822)
    splash = st.noise(p, .94, 215)
    high = st.smooth(.18, .74, normal)
    edge = 1 - high
    wet = np.maximum(1 - st.smooth(.6, 1.65, z), 1 - st.smooth(1.05, 1.88, radius))
    r, g, b = old[:, :3].T
    path = np.maximum(feet, wheels)
    trod = np.maximum(path * (.87 + .29 * splash), .55 * st.smooth(.23, .45, g))
    trod = np.clip(trod, 0, 1)
    joint = 1 - st.smooth(.78, .99, normal)
    quiet = (1 - trod) * (1 - patch)
    wash = np.clip(.36 + .55 * splash + .42 * grit, 0, 1) * quiet

    # One value per stone. The grade doesn't give every slab the same dark end.
    weight = np.maximum(1., np.bincount(part, high))

    def mean(a):
        return (np.bincount(part, high * a) / weight)[part]

    track = mean(np.maximum(trod, .8 * st.smooth(.18, .38, g)))
    value = .258 + age + .25 * (r - .26) - .134 * track - .076 * patch
    value += .13 * wet * quiet + .055 * mean(wash)
    clean = np.clip(value, .062, .57)
    # Deposits lie in chipped corners, with a bright rubbed lip on the loaded side.
    rub = high * (1 - chip) * np.maximum(lip, joint * st.smooth(.13, .57, splash + .4 * grit))
    rub *= .25 + .72 * trod
    silt = r + high * .89 * (clean - r) + edge * (.17 * wash + .055 * grit)
    silt += .34 * chip - .073 * rub
    shine = g + ((.026 + .24 * polish) * feet + .23 * wheels + .052 * grit) * high
    shine *= (1 - .57 * patch) * (1 - .42 * wash * joint)
    shine = shine * (1 - .70 * chip) + .24 * rub
    growth = b * (1 - .6 * trod - .25 * patch) + (.25 * wash + .19 * wet * quiet) * joint
    growth = growth * (1 - .53 * rub) + .14 * chip * quiet
    # Do not turn a step into a drain, scour its riser or recolour the gravel bed.
    ground *= st.smooth(.035, .14, r) * st.smooth(.05, .48, z)
    ground *= 1 - step * st.smooth(.32, .42, r)
    silt = np.where(step, np.minimum(silt, .416), silt)
    rgb = np.column_stack((silt, shine, growth))
    return np.clip(old[:, :3] + ground[:, None] * (rgb - old[:, :3]), 0, 1)


def finish(m, city, path=None):
    """A colour-only pass after the original street grades and court wear."""
    if not m.faces:
        return
    v = np.vstack(m.v)
    q = v[:, :2] * [1, -1] + frame.CENTRE
    runs = list(_reached(walks(city) if path is None else [path], q.min(0), q.max(0)))
    if not runs:
        return
    stones = _stones(m, v)
    ids = stones.ids
    p = q[ids]
    ground, feet, wheels = traces(p, runs)
    well = next(row for row in city["shafts"] if row["id"] == "Village well")
    shaft = np.array([well["e"], well["s"]])
    radius = np.linalg.norm(p - shaft, axis=1)
    ground = np.maximum(ground, 1 - st.smooth(1.5, 2.3, radius))
    if not ground.any():
        return
    c = np.vstack(m.c)
    c[ids, :3] = _worn(p, v[ids, 2], c[ids], stones, (ground, feet, wheels), radius)
    m.c = np.split(c, np.cumsum(list(map(len, m.c)))[:-1])
