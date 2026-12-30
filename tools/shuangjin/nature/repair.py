"""Local corrections to placed growth. Each rule touches only the rows that break it, so the reviewed planting stays put.

  ivy        one row for each creeper that grew on the present walls, at the origin it grew from
  clear      plants step out of props, walls and the way, a kitchen bed as a whole, or go
  reseat     plants follow the ground when the survey moves it
  joints     weeds in paving stand in a real joint, or go
  perch      growth on a cliff follows the rock when its lip moves
  stand_off  loose rock steps out of masonry, paving and houses built since, or goes
  bed        a rock on a slope goes down until its open underside is in the soil or under water
  lay        fallen leaves lie on the stones, kerbs and soil really there, tilted with them, never bridging a step
  crowns     hills newly in view of a high camera carry the same woods as the rest
  banks      steep earth beside a lane carries tufts, weeds and ferns (banks.py)
  vary       twin shrubs side by side face different ways
  indoors    a crown turns, then shrinks, until it is clear of the rooms and roofs beside it
  steps      keep the foot of both rear service flights clear of ground cover
"""
from __future__ import annotations

import json
import math
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

import numpy as np

from tools.shuangjin.common.frame import CENTRE, STAGE, load_city
from tools.shuangjin.nature.memo import ground
from tools.shuangjin.survey.geom import lot_local, seg_dist

OPEN, PAD, STREET, STAIR, COURT, BUILT = 1, 2, 3, 4, 5, 6
# How deep each kind is set. Anything not listed here (rock, reeds, shore growth) keeps its own level.
SINK = {"SM_Grass": .03, "SM_Fern": .03, "SM_Weed": .03, "SM_Moss": .015, "SM_Shrub": .06,
        "SM_Tree": .06, "SM_Forest": .15, "SM_Garden": 0.0, "SM_Pot": 0.0}
ROCK = ("SM_Cliff_", "SM_Boulder", "SM_TidalRock", "SM_Riprap", "SM_Scree")
GRIT = .022           # the joint filling lies this far below the finished paving


def plan(r):
    return r["at"][0] / 100 + CENTRE[0], r["at"][1] / 100 + CENTRE[1], r["at"][2] / 100


def size(r):
    k = r.get("scale", 1)
    return k if isinstance(k, list) else [k, k, k]


def sink(mesh):
    return next((v for k, v in SINK.items() if mesh.startswith(k)), None)


def reseat(rows, city, tolerance=.03):
    """Set drifted plants back on the soil. Cliff ledges and planted masonry stand off the survey on purpose."""
    from scipy.spatial import cKDTree
    from tools.shuangjin.nature.planting import LEDGES, RESEATED
    own = [p[:2] for p in LEDGES] + [n[:2] for _, _, n, _ in RESEATED if len(n) == 3]
    crag = cKDTree(np.array([p[:2] for b in city["banks"] if b["kind"] in ("cliff", "quay") for p in b["line"]] + own))
    idx = [i for i, r in enumerate(rows) if sink(r["mesh"]) is not None and "Drift" not in r["mesh"] and r["at"][:2] != [0, 0]]
    p = np.array([plan(rows[i]) for i in idx])
    x0, y0, x1, y1 = ground.EXTENT
    ok = (p[:, 0] > x0) & (p[:, 0] < x1) & (p[:, 1] > y0) & (p[:, 1] < y1)
    h, z = np.full(len(p), np.nan), np.zeros(len(p), int)
    h[ok], z[ok] = ground.load().surface(p[ok, 0], p[ok, 1])
    want = h - np.array([sink(rows[i]["mesh"]) for i in idx])
    off = want - p[:, 2]
    # a kitchen bed lies on the mean of its plot, not on the soil under its middle
    slack = np.array([.10 if rows[i]["mesh"].startswith("SM_Garden") else tolerance for i in idx])
    move = ok & np.isin(z, (OPEN, PAD)) & (np.abs(off) > slack) & (np.abs(off) < 1.5) & (crag.query(p[:, :2])[0] > 14)
    for j in np.flatnonzero(move):
        rows[idx[j]]["at"][2] = round(float(want[j]) * 100, 1)
    return int(move.sum())


def ivy(rows):
    """Creepers are modelled in place, so their rows say nothing the manifest does not. Returns the rows and (now, dropped).

    A regrowth can leave retired creepers staged. With caches at hand only those that grew this time are placed."""
    from tools.shuangjin.nature.geo import CACHE
    meshes = {r["name"]: r for r in json.loads((STAGE / "Manifest/Plants.json").read_text(encoding="utf-8"))["meshes"]
              if r["name"].startswith("SM_Ivy")}
    grown = {p.stem for p in CACHE.glob("SM_Ivy_*.sjc")}
    if grown:
        missing = sorted(grown - set(meshes))
        if missing:
            raise RuntimeError(f"Export the creepers before placing them: {missing[:5]}")
        meshes = {n: r for n, r in meshes.items() if n in grown}
    old = {r["mesh"] for r in rows if r["mesh"].startswith("SM_Ivy")}
    rows = [r for r in rows if not r["mesh"].startswith("SM_Ivy")]
    for n, r in sorted(meshes.items()):
        x, y, z = r["at"]                                             # Blender metres, y north
        rows.append({"mesh": n, "at": [round(x * 100, 1), round(-y * 100, 1), round(z * 100, 1)], "yaw": 0, "cull": 18000, "solid": False})
    return rows, (len(meshes), len(old - set(meshes)))


SMALL = ("SM_Grass", "SM_Fern", "SM_Weed", "SM_Moss", "SM_Shrub", "SM_Garden", "SM_Pot")
BED = {"SM_Garden_Mixed": (1.25, .45)}                                # half length and depth, others 1.55 by .42


@lru_cache(1)
def masonry():
    """Tops of the walls that stand on the ground, from the staged Walls meshes: [(lo, hi, Surface)]."""
    from tools.shuangjin.dressing.footing import Surface, triangles
    out = []
    for r in json.loads((STAGE / "Manifest/Walls.json").read_text(encoding="utf-8"))["meshes"]:
        t = triangles(STAGE / r["file"])
        out.append((t.reshape(-1, 3).min(0), t.reshape(-1, 3).max(0), Surface([t])))
    return out


def in_walls(e, s, h):
    """True where masonry rises through a plant's root: a face, a coping or a rail, not a roof far overhead."""
    p = np.stack([e, s], 1)
    x, y = e - CENTRE[0], CENTRE[1] - s
    hit = np.zeros(len(e), bool)
    for lo, hi, surface in masonry():
        i = np.flatnonzero((x > lo[0]) & (x < hi[0]) & (y > lo[1]) & (y < hi[1]) & (h < hi[2]))
        if len(i):
            top = surface.top(p[i])
            hit[i] |= (top > h[i] + .06) & (top < h[i] + 2.2)
    return hit


def footprint(r):
    """Sample points of a plant about its root, in plan metres before yaw, and how far each keeps from a prop."""
    from tools.shuangjin.nature.placement import small_pad
    if r["mesh"].startswith("SM_Garden"):
        a, b = BED.get(r["mesh"], (1.55, .42))
        return np.array([(x, y) for x in np.linspace(-a, a, 7) for y in (-b, 0, b)]), .06
    if r["mesh"].startswith("SM_Shrub"):
        from tools.shuangjin.nature.placement import spread
        t = np.linspace(0, 2 * math.pi, 12, endpoint=False)
        return np.vstack([[(0, 0)], .82 * spread(r["mesh"]) * size(r)[0] * np.stack([np.cos(t), np.sin(t)], 1)]), .05
    return np.zeros((1, 2)), max(small_pad(r), -1)


def blocked(rows, at, walls=in_walls, props=None):
    """For each row, would it stand in a prop, a wall, a building or on paving with its root at `at`?

    Returns (blocked, ground height). A bed also needs level soil under its whole length."""
    from tools.shuangjin.nature.placement import in_props, small_pad
    props = props or in_props
    P, pad, own = [], [], []
    for i, (r, (e, s)) in enumerate(zip(rows, at)):
        q, m = footprint(r)
        a = math.radians(r.get("yaw", 0))
        P.append(np.stack([e + q[:, 0] * math.cos(a) - q[:, 1] * math.sin(a), s + q[:, 0] * math.sin(a) + q[:, 1] * math.cos(a)], 1))
        pad += [m] * len(q)
        own += [i] * len(q)
    P, pad, own = np.vstack(P), np.array(pad), np.array(own)
    h, z = ground.load().surface(P[:, 0], P[:, 1])
    way = np.zeros(len(P), bool)                                      # the path to each door stays open
    for k in ground.load()._near(1, P[:, 0], P[:, 1]):
        a, b = ground.load().doors[k]
        way |= seg_dist(a, b, P[:, 0], P[:, 1])[0] < 1.15
    bad = way | ~np.isin(z, (OPEN, PAD)) | props(P[:, 0], P[:, 1], h, pad) | walls(P[:, 0], P[:, 1], h)
    out = np.bincount(own, bad, len(rows)) > 0
    first = np.r_[0, np.flatnonzero(np.diff(own)) + 1]
    for i, r in enumerate(rows):
        if r["mesh"].startswith("SM_Garden"):
            q = h[own == i]
            out[i] |= np.ptp(q) > .3
    # the same round margin nature/check.py applies to every plant
    root = np.array([at[i] for i in range(len(rows))], float)
    top = h[first]
    level = np.array([h[own == i].mean() if r["mesh"].startswith("SM_Garden") else top[i] for i, r in enumerate(rows)])
    out |= props(root[:, 0], root[:, 1], level, np.array([small_pad(r) * .5 for r in rows]))
    return out, level


def steps(r):
    """Offsets to try, nearest first. A bed slides along itself or keeps its line and moves out, so rows stay rows."""
    a = math.radians(r.get("yaw", 0))
    if r["mesh"].startswith("SM_Garden"):
        way = [(u, v) for v in (0, .5, -.5, 1.0, -1.0, 1.6, -1.6, 2.3, -2.3) for u in (0, .4, -.4, .8, -.8, 1.3, -1.3, 1.9, -1.9, 2.6, -2.6)]
        way.sort(key=lambda q: abs(q[0]) + 1.3 * abs(q[1]))
    elif r["mesh"].startswith("SM_Pot"):
        way = [(u, 0) for u in (.25, -.25, .5, -.5, .8, -.8, 1.1, -1.1)]
    else:
        turn = sum(map(ord, r["mesh"])) + abs(r["at"][0]) % 7         # each plant starts its circle somewhere else
        far = (.35, .7, 1.1, 1.6, 2.2) if r["mesh"].startswith("SM_Shrub") else (.25, .5, .8, 1.2)
        way = [(d * math.cos(turn + k * math.pi / 3), d * math.sin(turn + k * math.pi / 3)) for d in far for k in range(6)]
    return [(u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a)) for u, v in way if u or v]


def clear(rows, city, walls=in_walls, props=None):
    """Plants give way to props and masonry. Returns the rows left and (moved, removed)."""
    from tools.shuangjin.nature.planting import LEDGES
    ledge = np.array([p[:2] for p in LEDGES])
    crag = np.vstack([np.array(b["line"], float)[:, :2] for b in city["banks"] if b["kind"] in ("cliff", "quay", "landing")])
    todo = []
    for i, r in enumerate(rows):
        if r["mesh"].startswith(SMALL) and r["at"][:2] != [0, 0]:
            e, s, _ = plan(r)
            if ground.EXTENT[0] < e < ground.EXTENT[2] and ground.EXTENT[1] < s < ground.EXTENT[3]:
                todo.append(i)
    at = np.array([plan(rows[i]) for i in todo])
    small = np.array([not rows[i]["mesh"].startswith(("SM_Garden", "SM_Shrub")) for i in todo])
    from tools.shuangjin.nature.placement import in_props, small_pad
    test = props or in_props
    pads = np.array([small_pad(rows[i]) for i in todo])
    # growth planted on ledges and rock stands off the ground on purpose and only answers to props
    from scipy.spatial import cKDTree
    held = (cKDTree(ledge).query(at[:, :2])[0] < 5) | (cKDTree(crag).query(at[:, :2])[0] < 3)
    hit = test(at[:, 0], at[:, 1], at[:, 2], np.where(small, pads, pads * .5)) | (walls(at[:, 0], at[:, 1], at[:, 2]) & ~held)
    E, S, H, M, own = [], [], [], [], []                              # a crate on one end of a bed counts too
    for j in (j for j, i in enumerate(todo) if rows[i]["mesh"].startswith("SM_Garden")):
        q, m = footprint(rows[todo[j]])
        a = math.radians(rows[todo[j]].get("yaw", 0))
        E += list(at[j, 0] + q[:, 0] * math.cos(a) - q[:, 1] * math.sin(a))
        S += list(at[j, 1] + q[:, 0] * math.sin(a) + q[:, 1] * math.cos(a))
        H += [at[j, 2]] * len(q)
        M += [m] * len(q)
        own += [j] * len(q)
    if own:
        E, S, H, own = np.array(E), np.array(S), np.array(H), np.array(own)
        hit[own[test(E, S, H, np.array(M)) | walls(E, S, H)]] = True
    left = [todo[j] for j in np.flatnonzero(hit)]
    beds = {i: plan(rows[i])[:2] for i in todo if rows[i]["mesh"].startswith("SM_Garden")}
    ways = {i: steps(rows[i]) for i in left}
    moved, turn = 0, 0
    while left:
        tried = [i for i in left if turn < len(ways[i])]
        if not tried:
            break
        spot = [(plan(rows[i])[0] + ways[i][turn][0], plan(rows[i])[1] + ways[i][turn][1]) for i in tried]
        bad, level = blocked([rows[i] for i in tried], spot, walls, props)
        for i, (e, s), b, h in zip(tried, spot, bad, level):
            if b:
                continue
            if i in beds and any(q != i and _overlap(rows[i], (e, s), rows[q], beds[q]) for q in beds):
                continue
            rows[i]["at"] = [round((e - CENTRE[0]) * 100, 1), round((s - CENTRE[1]) * 100, 1), round((float(h) - (sink(rows[i]["mesh"]) or 0)) * 100, 1)]
            if i in beds:
                beds[i] = (e, s)
            left.remove(i)
            moved += 1
        turn += 1
    gone = set(left)
    return [r for i, r in enumerate(rows) if i not in gone], (moved, len(gone))


def _overlap(r, at, other, there):
    """Two kitchen beds need a foot's width between them."""
    if math.dist(at, there) > 4:
        return False
    a = math.radians(other.get("yaw", 0))
    de, ds = at[0] - there[0], at[1] - there[1]
    return abs(de * math.cos(a) + ds * math.sin(a)) < 3.1 and abs(-de * math.sin(a) + ds * math.cos(a)) < .98


def edge(e, s, city):
    """Unit vectors along the nearest paved edge and into the paving, and whether it is a lane rather than a court."""
    best = (1e9, (1, 0), (0, 1), True)
    for st in city["streets"]:
        if st["kind"] == "deck":
            continue
        for a, b in zip(st["points"], st["points"][1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            ln = math.hypot(dx, dy)
            if ln < 1e-6:
                continue
            t = min(1, max(0, ((e - a[0]) * dx + (s - a[1]) * dy) / ln ** 2))
            ox, oy = a[0] + dx * t - e, a[1] + dy * t - s
            d = math.hypot(ox, oy)
            if abs(d - st["width"] / 2) < best[0]:
                best = (abs(d - st["width"] / 2), (dx / ln, dy / ln), (ox / max(d, 1e-6), oy / max(d, 1e-6)), True)
    for c in city["courts"]:
        for d, along, into in ((e - c["e"], (0, 1), (1, 0)), (c["e"] + c["w"] - e, (0, 1), (-1, 0)),
                               (s - c["s"], (1, 0), (0, 1)), (c["s"] + c["d"] - s, (1, 0), (0, -1))):
            if -.3 < d < best[0] and c["e"] - .3 < e < c["e"] + c["w"] + .3 and c["s"] - .3 < s < c["s"] + c["d"] + .3:
                best = (d, along, into, False)
    return best[1:]


def trodden(e, s, city, edge_=.3):
    """True further than `edge_` inside a lane, where feet keep the joints clean."""
    best = 1e9
    for st in city["streets"]:
        if st["kind"] != "deck":
            for a, b in zip(st["points"], st["points"][1:]):
                d = float(seg_dist(np.array(a[:2], float), np.array(b[:2], float), np.array([e]), np.array([s]))[0][0])
                if d < st["width"] / 2:
                    best = min(best, st["width"] / 2 - d)
    return edge_ < best < 1e8


def _joint(job):
    """New pose for each weed of one 50 m square: None to remove it, False to leave it."""
    from tools.shuangjin.nature import paving
    batch, city = job
    out = []
    for r in batch:
        e, s, _ = plan(r)
        if paving.rooted(r, (e, s)) >= .93:
            out.append(False)
            continue
        along, into, lane = edge(e, s, city)
        got = paving.seat(r["mesh"], e, s, math.degrees(math.atan2(along[1], along[0])), size(r)[0], into, .16 if lane else .40)
        if got is None:
            out.append(None)
            continue
        e, s, yaw, k, wide = map(float, got)
        h = float(ground.height(e, s))
        for less in (1, .6, .3):                                      # rounding can carry a snug plant back onto a stone
            pose = {"at": [round((e - CENTRE[0]) * 100, 1), round((s - CENTRE[1]) * 100, 1), round((h - GRIT) * 100, 1)],
                    "yaw": round(yaw % 360, 1), "scale": [round(k, 3), round(wide * less, 3), round(k, 3)]}
            if paving.rooted({**r, **pose}, plan(pose)[:2]) >= .93 and not (lane and trodden(*plan(pose)[:2], city)):
                break
        else:
            pose = None
        out.append(pose)
    return out


def joints(rows, city, workers=4):
    """Move every joint weed into the nearest real joint. Returns the rows left and (moved, removed)."""
    groups = {}
    for i, r in enumerate(rows):
        if r["mesh"].startswith("SM_Joint_Weed"):
            groups.setdefault((r["at"][0] // 5000, r["at"][1] // 5000), []).append(i)
    ways = {"streets": city["streets"], "courts": city["courts"]}
    jobs = [([rows[i] for i in ids], ways) for ids in groups.values()]
    if workers > 1:
        with ProcessPoolExecutor(workers) as pool:
            found = list(pool.map(_joint, jobs))
    else:
        found = list(map(_joint, jobs))
    gone, moved = set(), 0
    for ids, poses in zip(groups.values(), found):
        for i, pose in zip(ids, poses):
            if pose is None:
                gone.add(i)
            elif pose:
                rows[i].update(pose)
                moved += 1
    return [r for i, r in enumerate(rows) if i not in gone], (moved, len(gone))


def vary(rows, reach=6.0, close=25.0):
    """Two shrubs of one mesh side by side must not show the same face. Turns the later one."""
    from scipy.spatial import cKDTree
    idx = [i for i, r in enumerate(rows) if r["mesh"].startswith("SM_Shrub")]
    p = np.array([plan(rows[i])[:2] for i in idx]).reshape(-1, 2)
    tree, n = cKDTree(p), 0
    for j, i in enumerate(idx):
        near = [rows[idx[k]]["yaw"] for k in sorted(tree.query_ball_point(p[j], reach)) if k < j and rows[idx[k]]["mesh"] == rows[i]["mesh"]]
        apart = lambda yaw: min((abs((yaw - q + 180) % 360 - 180) for q in near), default=180)
        if apart(rows[i]["yaw"]) < close:
            rows[i]["yaw"] = max((round((rows[i]["yaw"] + t) % 360, 1) for t in range(40, 330, 40)), key=apart)
            n += 1
    return n


# half length and half depth that hold nearly every leaf of a drift
LITTER = {"SM_Litter_A": (.70, .49), "SM_Litter_B": (.40, .32), "SM_Litter_Drift_A": (1.20, .27), "SM_Litter_Maple_A": (.55, .50)}
REST = .025           # farthest a leaf of a rigid drift may hang over, or press into, what it lies on


@lru_cache(1)
def crags():
    """Tops of the modelled cliff faces with the soil and masonry around them: [(lo, hi, Surface)]."""
    out = []
    for g, start in (("Rocks", "SM_CliffFace"), ("Terrain", "SM_Terrain"), ("Quays", "SM_"), ("Works", "SM_")):
        path = STAGE / f"Manifest/{g}.json"
        if not path.is_file():
            continue
        for r in json.loads(path.read_text(encoding="utf-8"))["meshes"]:
            lo, hi = np.array(r["min"], float), np.array(r["max"], float)
            if r["name"].startswith(start) and (r.get("inPlace") or g == "Terrain" or np.abs(lo[:2]).max() > 20) and lo[0] < 60 and hi[0] > -230 and hi[1] > -290:
                out.append((lo, hi, lambda f=STAGE / r["file"]: _surface(f)))
    return out


@lru_cache(None)
def _surface(path):
    from tools.shuangjin.dressing.footing import Surface, triangles
    return Surface([triangles(path)])


def below(p):
    """Highest built or natural surface under each point (plan e, s, height), up to 30 cm above it."""
    x, y = p[:, 0] - CENTRE[0], CENTRE[1] - p[:, 1]
    best = np.full(len(p), -np.inf)
    for lo, hi, surface in [(a, b, lambda s=s: s) for a, b, s in masonry()] + crags():
        i = np.flatnonzero((x > lo[0]) & (x < hi[0]) & (y > lo[1]) & (y < hi[1]))
        if len(i):
            z = surface().top(p[i, :2])
            best[i] = np.maximum(best[i], np.where(np.isfinite(z) & (z <= p[i, 2] + .3), z, -np.inf))
    return best


@lru_cache(1)
def rock_points():
    """Corners of the cliff faces in plan axes, about 17 cm apart."""
    from scipy.spatial import cKDTree
    from tools.shuangjin.dressing.footing import geometry
    rows = json.loads((STAGE / "Manifest/Rocks.json").read_text(encoding="utf-8"))["meshes"]
    v = np.vstack([geometry(STAGE / r["file"])[0] for r in rows if r["name"].startswith("SM_CliffFace")])
    return cKDTree(np.column_stack([v[:, 0] + CENTRE[0], CENTRE[1] - v[:, 1], v[:, 2]]))


def perch(rows, city, slack=.12, hold=.3, under=below, rock=rock_points):
    """Growth beside a cliff that touches nothing goes to what is closest: down a little, or across to the rock.

    A plant on an upright face has air under it and still holds, so rock within `hold` in any direction counts.
    Returns (lowered, moved to the rock)."""
    from scipy.spatial import cKDTree
    line = np.vstack([p + (q - p) * t for b in city["banks"] if b["kind"] == "cliff" for l in [np.array(b["line"], float)[:, :2]]
                      for p, q in zip(l, l[1:]) for t in np.linspace(0, 1, int(math.dist(p, q)) + 2)[:, None]])
    idx = [i for i, r in enumerate(rows) if r["mesh"].startswith(("SM_Grass", "SM_Fern", "SM_Weed", "SM_Shrub")) and r["at"][:2] != [0, 0]]
    if not idx:
        return 0, 0
    p = np.array([plan(rows[i]) for i in idx])
    near = np.flatnonzero(cKDTree(line).query(p[:, :2])[0] < 13)
    if not len(near):
        return 0, 0
    gap = p[near, 2] - under(p[near])
    tree = rock()
    d, at = tree.query(p[near])
    loose = np.flatnonzero((gap > slack) & np.isfinite(gap) & (d > hold))                    # no surface below: rooted inside the rock
    down = 0
    for k in loose:
        r = rows[idx[near[k]]]
        if gap[k] <= d[k] + .1:
            r["at"][2] = round(r["at"][2] - (gap[k] + sink(r["mesh"])) * 100, 1)
            down += 1
        else:
            e, s, h = tree.data[at[k]]
            r["at"] = [round((e - CENTRE[0]) * 100, 1), round((s - CENTRE[1]) * 100, 1), round((h - sink(r["mesh"])) * 100, 1)]
    return down, len(loose) - down


@lru_cache(None)
def body(mesh):
    """About 300 points of a rock in plan axes, metres."""
    from tools.shuangjin.nature.geo import load
    v = np.vstack(load(mesh).v)
    return v[::max(1, len(v) // 300)] * [1, -1, 1]


def crossed(rows, at, walls=in_walls):
    """For each rock, does the part above the soil stand in masonry, on paving or in a house with its origin at `at`?"""
    P, own = [], []
    for i, (r, (e, s, h)) in enumerate(zip(rows, at)):
        q = body(r["mesh"]) * size(r)
        a = math.radians(r.get("yaw", 0))
        P.append(np.stack([e + q[:, 0] * math.cos(a) - q[:, 1] * math.sin(a), s + q[:, 0] * math.sin(a) + q[:, 1] * math.cos(a), h + q[:, 2]], 1))
        own.append(np.full(len(q), i))
    P, own = np.vstack(P), np.concatenate(own)
    h, z = ground.load().surface(P[:, 0], P[:, 1])
    bad = (P[:, 2] > h + .03) & (~np.isin(z, (0, OPEN, PAD)) | walls(P[:, 0], P[:, 1], P[:, 2]))
    return np.bincount(own, bad, len(rows)) > 0


def stand_off(rows, city, walls=in_walls, reach=(.5, 1, 1.6, 2.3, 3.2, 4.2)):
    """Move loose rock inland out of whatever was built through it. Shore rock lies against quays on purpose.

    Returns the rows left and (moved, removed)."""
    from scipy.spatial import cKDTree
    pts = [np.array(b["line"], float)[:, :2] for b in city["banks"]]
    pts = np.vstack([a + (b - a) * t for l in pts for a, b in zip(l, l[1:]) for t in np.linspace(0, 1, max(2, int(math.dist(a, b)) + 1))[:, None]])
    x0, y0, x1, y1 = ground.EXTENT
    idx = [i for i, r in enumerate(rows) if r["mesh"].startswith(("SM_Cliff_", "SM_Boulder", "SM_Scree")) and r["at"][:2] != [0, 0]]
    idx = [i for i in idx if x0 < plan(rows[i])[0] < x1 and y0 < plan(rows[i])[1] < y1]
    if not idx:
        return rows, (0, 0)
    far = cKDTree(pts).query(np.array([plan(rows[i])[:2] for i in idx]))[0] > 6
    idx = [i for i, f in zip(idx, far) if f]
    left = [i for i, bad in zip(idx, crossed([rows[i] for i in idx], [plan(rows[i]) for i in idx], walls)) if bad] if idx else []
    height = lambda e, s: float(ground.height(e, s))
    moved = 0
    for d in reach:
        for k in range(8):
            if not left:
                break
            spot = []
            for i in left:
                e, s, h = plan(rows[i])
                x, y = e + d * math.cos(k * math.pi / 4), s + d * math.sin(k * math.pi / 4)
                spot.append((x, y, h - height(e, s) + height(x, y)))
            bad = crossed([rows[i] for i in left], spot, walls)
            for i, (e, s, h), b in zip(list(left), spot, bad):
                if not b:
                    rows[i]["at"] = [round((e - CENTRE[0]) * 100, 1), round((s - CENTRE[1]) * 100, 1), round(h * 100, 1)]
                    left.remove(i)
                    moved += 1
    gone = set(left)
    return [r for i, r in enumerate(rows) if i not in gone], (moved, len(gone))


@lru_cache(None)
def underside(mesh):
    """Points that have to be hidden: the open rim of an outcrop, or the lowest points of a closed stone. Plan axes, metres."""
    from tools.shuangjin.nature.geo import load
    m = load(mesh)
    v = np.vstack(m.v)
    _, weld = np.unique(np.round(v, 3), axis=0, return_inverse=True)
    weld = weld.ravel()
    e = np.concatenate([np.stack([np.array(f), np.roll(f, -1)], 1) for f in m.faces])
    k = np.sort(weld[e], 1)
    _, at, n = np.unique(k, axis=0, return_index=True, return_counts=True)
    rim = np.unique(e[at[(n == 1) & (k[at, 0] != k[at, 1])]])
    if len(rim):
        return v[rim] * [1, -1, 1], True
    return v[np.argsort(v[:, 2])[:max(12, len(v) // 50)]] * [1, -1, 1], False


def bed(rows, height=None, sea=-.6, tolerance=.03):
    """Lower every rock whose open rim, or whole underside, hangs over the soil. The sea hides what is `sea` deep.

    Returns the number lowered and the largest step in metres."""
    height = height or (lambda e, s: ground.load().surface(e, s)[0])
    x0, y0, x1, y1 = ground.EXTENT
    count, most = 0, 0.0
    for r in rows:
        if not r["mesh"].startswith(ROCK) or r["at"][:2] == [0, 0]:
            continue
        v, rim = underside(r["mesh"])
        e, s, h = plan(r)
        if not (x0 < e < x1 and y0 < s < y1):
            continue
        q = v * size(r)
        a = math.radians(r.get("yaw", 0))
        x, y = e + q[:, 0] * math.cos(a) - q[:, 1] * math.sin(a), s + q[:, 0] * math.sin(a) + q[:, 1] * math.cos(a)
        gap = h + q[:, 2] - np.maximum(height(x, y), sea)
        gap = float(gap.max() if rim else gap.min())              # a rim is hidden all round, a stone only has to touch
        if gap > tolerance:
            r["at"][2] = round(r["at"][2] - (gap + .05) * 100, 1)
            count, most = count + 1, max(most, gap)
    return count, round(most, 2)


def lay(rows, top=None):
    """Rest every leaf drift on the finished surface. One that spans a kerb or step shrinks until it lies on one side.

    Returns the rows left and (laid, shrunk, removed). top(points) gives the highest paving or soil at plan points."""
    if top is None:
        from tools.shuangjin.dressing.footing import load
        top = load().top
    idx = [i for i, r in enumerate(rows) if r["mesh"].startswith("SM_Litter")]
    u, v = (a.ravel() for a in np.meshgrid(np.linspace(-1, 1, 7), (-1, -.5, 0, .5, 1)))
    in_ = u ** 2 + v ** 2 <= 1.02
    u, v = u[in_], v[in_]
    near = np.array([(0, 0), (.035, 0), (-.035, 0), (0, .035), (0, -.035)])     # leaves bridge a joint
    left, laid, small = list(idx), 0, 0
    for share in (1, .72, .52, .36):
        if not left:
            break
        A = np.array([LITTER[rows[i]["mesh"]] for i in left]) * np.array([size(rows[i])[:2] for i in left]) * share
        yaw = np.radians([rows[i]["yaw"] for i in left])
        at = np.array([plan(rows[i])[:2] for i in left])
        x, y = A[:, :1] * u, A[:, 1:] * v
        c, n = np.cos(yaw)[:, None], np.sin(yaw)[:, None]
        q = np.stack([at[:, :1] + x * c - y * n, at[:, 1:] + x * n + y * c], -1)
        z = top((q[:, :, None] + near).reshape(-1, 2)).reshape(len(left), len(u), len(near)).max(2)
        rest = []
        for k, i in enumerate(left):
            if not np.isfinite(z[k]).all():
                rest.append(i)
                continue
            M = np.stack([np.ones(len(u)), q[k, :, 0] - at[k, 0], q[k, :, 1] - at[k, 1]], 1)
            f, *_ = np.linalg.lstsq(M, z[k], rcond=None)
            off = z[k] - M @ f
            if np.ptp(off) > 2 * REST or math.hypot(f[1], f[2]) > .7:
                rest.append(i)
                continue
            r = rows[i]
            r["at"][2] = round(float(f[0] + (off.max() + off.min()) / 2 + .002) * 100, 1)
            tilt(r, (-f[1], -f[2], 1.0))
            if share < 1:
                r["scale"] = [round(float(a) * share, 3) for a in size(r)]
                small += 1
            laid += 1
        left = rest
    gone = set(left)
    return [r for i, r in enumerate(rows) if i not in gone], (laid, small, len(gone))


def tilt(r, normal):
    """Lay a row into a slope, keeping its heading. normal is in plan axes, z up."""
    nx, ny, nz = np.array(normal, float) / np.linalg.norm(normal)
    for k in ("pitch", "roll"):
        r.pop(k, None)
    if nz > .9998:
        return
    c, s = math.cos(math.radians(r["yaw"])), math.sin(math.radians(r["yaw"]))
    fz = -(c * nx + s * ny) / nz
    ln = math.sqrt(1 + fz * fz)
    side = nx * s / ln - ny * c / ln                                  # z of normal x forward, Unreal's left-handed Y axis
    r["pitch"] = round(math.degrees(math.asin(fz / ln)), 1)
    r["roll"] = round(math.degrees(math.atan2(-side, nz)), 1)


def crowns(rows):
    """Add the far crowns that are missing. Those already placed keep their row."""
    from tools.shuangjin.nature.placement import far_crowns
    key = lambda r: (r["mesh"], round(r["at"][0]), round(r["at"][1]))
    have = {key(r) for r in rows if r["mesh"].startswith("SM_FarTree")}
    new = [r for r in far_crowns(high=True) if key(r) not in have]
    return rows + new, len(new)


def rooms(lot, e, s, h):
    """True for points inside the walls and under the roof of a building."""
    u, v = lot_local(lot, e, s)
    across, half = (np.abs(v), lot["d"] / 2) if lot["roof"]["ridge"] == "w" else (np.abs(u), lot["w"] / 2)
    top = lot["floor"] + 4 * lot["storeys"] - .5 + math.tan(math.radians(lot["roof"]["pitch"])) * (half - across)
    return (np.abs(u) < lot["w"] / 2) & (np.abs(v) < lot["d"] / 2) & (h > lot["floor"] - .3) & (h < top)


def silhouettes(names):
    """About 1,500 points over each tree, x east and y south, from the exported meshes."""
    from tools.shuangjin.dressing.footing import geometry
    files = {r["name"]: r["file"] for r in json.loads((STAGE / "Manifest/Plants.json").read_text(encoding="utf-8"))["meshes"]}
    out = {}
    for n in names:
        v = geometry(STAGE / files[n])[0] * (1, -1, 1)
        out[n] = v[np.random.default_rng(5).permutation(len(v))[:1500]]
    return out


@lru_cache(2)
def _silhouettes(names):
    return silhouettes(names)


def silhouettes_of(names):
    return _silhouettes(tuple(sorted(names)))


def posed(points, r, yaw, k):
    c, n = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    e, s, h = plan(r)
    x, y, z = (points * np.array(size(r)) * k).T
    return e + x * c - y * n, s + x * n + y * c, h + z


def indoors(rows, city, shapes, limit=.01, least=.55):
    """Turn or shrink trees that reach into a building. Returns the rows left and (changed, dropped)."""
    changed, gone = 0, set()
    for i, r in enumerate(rows):
        if r["mesh"] not in shapes:
            continue
        points = shapes[r["mesh"]]
        e, s, _ = plan(r)
        wide = float(np.hypot(*points[:, :2].T).max()) * max(size(r)[:2])
        near = [x for x in city["lots"] if math.hypot(x["e"] - e, x["s"] - s) < wide + math.hypot(x["w"], x["d"]) / 2]
        if not near:
            continue

        def inside(yaw, k):
            p = posed(points, r, yaw, k)
            return max(float(rooms(x, *p).mean()) for x in near)
        if inside(r["yaw"], 1) <= limit:
            continue
        for k in np.arange(1, least - .01, -.05):
            turns = sorted(((inside(r["yaw"] + t, k), abs(t), t) for t in range(-180, 180, 30)), key=lambda q: (q[0] > limit, q[1]))
            if turns[0][0] <= limit:
                r["yaw"] = round((r["yaw"] + turns[0][2]) % 360, 1)
                if k < .999:
                    q = [round(float(a * k), 3) for a in size(r)]
                    r["scale"] = q if isinstance(r.get("scale"), list) else q[0]
                changed += 1
                break
        else:
            gone.add(i)
    return [r for i, r in enumerate(rows) if i not in gone], (changed, len(gone))


def under_steps(row):
    """Ground cover under the raised landings, including a leaf's reach beyond either bottom riser."""
    if not row["mesh"].startswith(("SM_Grass", "SM_Fern", "SM_Weed")):
        return False
    from tools.shuangjin.infra.walls import SERVICE_STEPS
    e, s, h = plan(row)
    return any(west - .3 < e < east + .3 and wall <= s <= wall + 1.2 and abs(h - grade) < .15
               for west, east, wall, grade in SERVICE_STEPS.values())


def repair(rows):
    city = load_city()
    rows, n = ivy(rows)
    print("creepers placed as they grew, retired:", n, flush=True)
    names = {r["mesh"] for r in rows if r["mesh"].startswith(("SM_Tree", "SM_Forest")) and "Espalier" not in r["mesh"]}
    print("reseated on the ground:", reseat(rows, city), flush=True)
    rows, n = stand_off(rows, city)
    print("rocks moved out of masonry, removed:", n, flush=True)
    print("rocks lowered into the ground, deepest step in metres:", bed(rows), flush=True)
    rows, n = clear(rows, city)
    print("plants moved out of props and walls, removed:", n, flush=True)
    rows, n = joints(rows, city)
    print("joint weeds moved into a joint, removed:", n, flush=True)
    rows, n = indoors(rows, city, silhouettes(names))
    print("trees cleared from buildings, removed:", n, flush=True)
    from tools.shuangjin.nature import banks
    rows, n = banks.plant(rows)
    print("lane banks, trial points and plants added:", n, flush=True)
    print("cliff growth lowered, moved to the rock:", perch(rows, city), flush=True)
    print("shrubs turned from a twin:", vary(rows), flush=True)
    rows, n = lay(rows)
    print("leaf drifts laid, shrunk to fit, removed:", n, flush=True)
    rows, n = crowns(rows)
    print("far crowns added on slopes a high camera sees:", n, flush=True)
    return [r for r in rows if not under_steps(r)]
