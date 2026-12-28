"""Clearance checks on the generated geometry, against the drawing. Plain Python, reads the local mesh cache.

  python tools/shuangjin/infra/check.py        exits 1 when a governing dimension fails
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

import numpy as np  # noqa: E402

from tools.shuangjin.common import frame  # noqa: E402
from tools.shuangjin.infra import bridges, kit, stair_check, stone  # noqa: E402
from tools.shuangjin.infra.streets import Rect, Strip, off_masonry  # noqa: E402
from tools.shuangjin.survey import forks, ground, levels  # noqa: E402

FAILED: list = []


def say(ok, text):
    print(("ok    " if ok else "FAIL  ") + text)
    if not ok:
        FAILED.append(text)


def dense(name):
    """Vertices plus edge midpoints and face centres, so long beams are not missed."""
    path = next(kit.CACHE.glob(f"*__{name}.sjc"))
    m = kit.load(*path.stem.split("__", 1))[1]
    v = np.vstack(m.v)
    extra = []
    for n in (3, 4):
        f = np.array([q for q in m.faces if len(q) == n])
        if len(f):
            p = v[f]
            extra += [p.mean(1)] + [p[:, i] * (1 - t) + p[:, (i + 1) % n] * t for i in range(n) for t in (.25, .5, .75)]
    return np.vstack([v] + extra)


CLEAR_ROOF = 3.2  # least height under a public roof, art-direction.md section 6. Door heads and open eaves have their own rules.
# Every cover keeps the clear height written for it in the survey. A cover named here may be lower, for the reason given.
LOWER = {"West walk": (CLEAR_ROOF, "3.4 m drawn under the +14 m roof limit, owner decision O-3 open")}
COVERS = {"West walk": "SM_WestWalkGallery", "Tea gallery": "SM_TeaGallery"}


def cover_faces(mesh):
    """Fan the cached faces in plan metres, as in the staged triangle reader."""
    v = np.vstack(mesh.v) * [1, -1, 1] + [*frame.CENTRE, 0]
    return v[np.array([(f[0], a, b) for f in mesh.faces for a, b in zip(f[1:], f[2:])])]


def walk_points(cover, faces):
    """Clip triangles at the full width, ends and changes of grade. On each floor plane the
    clearance is affine, so its extreme is at a clipped vertex, even for a face spanning the walk.
    """
    cx = cover["e"] + cover["w"] / 2
    start, end = cover["s"], cover["s"] + cover["d"]
    # The tea gallery's floor stays level until the start of the sloping survey patch.
    cuts = [start, *(s for s in levels.GALLERY[1::2] if start < s < end), end]
    low, high = faces[:, :, :2].min(1), faces[:, :, :2].max(1)
    points = []
    for a, b in zip(cuts, cuts[1:]):
        lo, hi = [cx - 1.5, a], [cx + 1.5, b]
        inside = ((low >= lo) & (high <= hi)).all(1)
        crosses = ((low < hi) & (high > lo)).all(1) & ~inside
        points.append(faces[inside].reshape(-1, 3))
        points.append(faces[inside].mean(1))  # also catch uprights running from the ground to the roof
        for face in faces[crosses]:
            for n, d in (((-1, 0), -lo[0]), ((1, 0), hi[0]), ((0, -1), -a), ((0, 1), b)):
                face = stone.clip(face, n, d)
                if not len(face):
                    break
            if len(face):
                points.extend((face, face.mean(0, keepdims=True)))
    return np.vstack(points)


def cover_section(cover, p, floor):
    """Least surveyed clearance and overall ridge. Pass complete faces for mesh checks."""
    if p.ndim == 3:
        q = walk_points(cover, p)
    else:
        cx = cover["e"] + cover["w"] / 2
        q = p[(np.abs(p[:, 0] - cx) <= 1.5) & (p[:, 1] >= cover["s"]) & (p[:, 1] <= cover["s"] + cover["d"])]
    h = q[:, 2] - floor(q[:, 0], q[:, 1])
    return h[h > .25].min(), p[..., 2].max()


def say_cover(cover, p, floor):
    """A gallery needs its own surveyed clear height, or the lower limit of its named exception."""
    low, ridge = cover_section(cover, p, floor)
    needs, reason = LOWER.get(cover["id"], (cover["clear"], ""))
    say(low >= needs, f"{cover['id']}: headroom {low:.4f} m over the central 3 m (needs {needs}{', exception: ' + reason if reason else ''})")
    say(ridge <= cover["top"], f"{cover['id']}: ridge +{ridge:.4f} m (limit +{cover['top']:.0f})")


def grit_on_soil(names=None, least=.004, most=.35):
    """Places where the grit bed of the paving comes out of the soil beside it: [(mesh, east, south, height above the terrain)].

    Measured on the exported terrain. Its triangles can lie a few centimetres under the ground they are cut from. More than
    `most` above it is the rim of a retained edge, where the bed ends over a wall."""
    from tools.shuangjin.dressing.footing import Surface, triangles
    from tools.shuangjin.survey.terrain import tiles
    land, out = {}, []
    for path in sorted(kit.CACHE.glob("Streets__SM_Paving_*.sjc")):
        name = path.stem.split("__", 1)[1]
        if names and name not in names:
            continue
        m = kit.load("Streets", name)[1]
        if "Gravel" not in m.slots:
            continue
        v, slot = np.vstack(m.v), m.slots.index("Gravel")
        faces = [f for f, k in zip(m.faces, m.fmat) if k == slot]
        p = np.array([v[list(f)].mean(0) for f in faces] + [(v[f[0]] + v[f[1]]) / 2 for f in faces] + [(v[f[1]] + v[f[2]]) / 2 for f in faces])
        e, s = p[:, 0] + frame.CENTRE[0], frame.CENTRE[1] - p[:, 1]
        soil = np.isin(ground.zone(e, s), (1, 2))
        soil[soil] = off_masonry(frame.load_city(), e[soil], s[soil])
        turn = np.arange(8) * np.pi / 4                          # a slit between two pavings is filled with grit, as any joint is
        around = np.isin(ground.zone(e[soil][:, None] + .3 * np.cos(turn), s[soil][:, None] + .3 * np.sin(turn)), (3, 4, 5))
        soil[soil] = ~(around & np.roll(around, 4, axis=1)).any(1)
        e, s, z = e[soil], s[soil], p[soil, 2]
        if not len(e):
            continue
        near = [n for n, a, b, w in tiles() if a < e.max() + 1 and a + w > e.min() - 1 and b < s.max() + 1 and b + w > s.min() - 1]
        for n in near:
            if n not in land:
                land[n] = triangles(frame.STAGE / f"Meshes/Terrain/{n}.fbx").astype(float)
        over = z - Surface([land[n] for n in near]).top(np.stack([e, s], 1))
        out += [(name, float(e[i]), float(s[i]), float(over[i])) for i in np.flatnonzero((over > least) & (over < most))]
    return out


def placed():
    """Every infrastructure vertex in plan metres, by placement."""
    rows = json.loads((frame.STAGE / "Placements/infra.json").read_text(encoding="utf-8"))["rows"]
    rows += [{**r, "berth": True} for r in json.loads((frame.STAGE / "Placements/berths.json").read_text(encoding="utf-8"))["rows"]]
    cache = {}
    for r in rows:
        if r["mesh"].startswith(("SM_Paving", "SM_Stair_", "SM_Retaining")):
            continue
        if r["mesh"] not in cache:
            cache[r["mesh"]] = dense(r["mesh"])
        v = cache[r["mesh"]] @ kit.rot_z(-r["yaw"]).T
        x, y, z = r["at"]
        yield r, np.stack([v[:, 0] + x / 100 + 225, 275 - (v[:, 1] - y / 100), v[:, 2] + z / 100], 1)


def check_south_arch(c):
    S = bridges.SOUTH
    body = S.local(dense("SM_SouthArch_Body"))
    k = (np.abs(body[:, 0]) < 4) & (body[:, 2] > -3)
    say(body[k, 2].min() >= 5.0, f"south arch: lowest stone over the 8 m channel +{body[k, 2].min():.2f} m (needs +5.00)")
    span = body[(body[:, 2] > 0) & (body[:, 2] < 1.2)]
    say(np.abs(span[:, 0]).min() > 9.9, f"south arch: clear span at the water {2 * np.abs(span[:, 0]).min():.2f} m")
    m = kit.load("Bridges", "SM_SouthArch_Body")[1]
    v = S.local(np.vstack(m.v))
    q = v[np.array([f for f in m.faces if len(f) == 4])]
    r = np.hypot(q[..., 0], q[..., 2] - bridges.CZ)
    b = q[(np.abs(r - bridges.R - .05) < .01).all(1)]
    n = np.cross(b[:, 2] - b[:, 0], b[:, 3] - b[:, 1])
    c0 = b.mean(1)
    down = (n[:, 0] * -c0[:, 0] + n[:, 2] * (bridges.CZ - c0[:, 2])) > 0
    reach = np.abs(b[down][..., 0]).max() if down.any() else 0
    say(down.sum() >= 59 and reach > 9.9, f"south arch: joints backed by {down.sum()} faces that show from below, out to {reach:.1f} m each side")
    deck = S.local(dense("SM_SouthArch_Deck"))
    t = bridges.south_treads(c)
    level = np.max([np.where((deck[:, 0] > a - .45) & (deck[:, 0] < b + .45), h, 0) for a, b, h in t], axis=0)
    k = (deck[:, 2] > level + .08) & (deck[:, 0] > -18) & (deck[:, 0] < 23)
    say(np.abs(deck[k, 1]).min() >= 2.49, f"south deck: clear between parapets {2 * np.abs(deck[k, 1]).min():.2f} m")
    say(deck[np.abs(deck[:, 0]) < 4, 2].min() >= 5., "south deck bedding clears the 8 m skiff channel")
    stair_check.verify(c)
    crown = next(q for q in t if q[2] == 8.0)
    crown_end = [q for q in t if q[2] == 8.0][-1]
    say(crown[0] <= -3.99 and crown_end[1] >= 3.99, f"south crown: level from {crown[0]:+.1f} to {crown_end[1]:+.1f} m")


def check_north_crossing():
    N = bridges.NORTH
    nd = np.vstack([N.local(dense("SM_NorthCrossing_Deck")), N.local(dense("SM_NorthCrossing_Piers"))])
    k = (np.abs(nd[:, 0]) < 4) & (nd[:, 2] > -3)
    say(nd[k, 2].min() >= 5.0, f"north crossing: lowest member over the channel +{nd[k, 2].min():.2f} m (needs +5.00)")
    d = N.local(dense("SM_NorthCrossing_Deck"))
    k = d[:, 2] > bridges.north_deck(d[:, 0]) + .06
    say(np.abs(d[k, 1]).min() >= 2.98, f"north deck: clear between kerbs {2 * np.abs(d[k, 1]).min():.2f} m")
    x = np.linspace(-24, 24, 200)
    z = bridges.north_deck(x)
    say(np.abs(np.gradient(z, x)).max() < .08, f"north deck: steepest grade {100 * np.abs(np.gradient(z, x)).max():.1f} %, crest +{z.max():.2f} m")


def check_west_walk():
    v = dense("SM_WestWalkGallery")
    p = np.stack([v[:, 0] + 225, 275 - v[:, 1], v[:, 2] - 10.0], 1)
    p = p[(p[:, 2] > .12) & (p[:, 2] < CLEAR_ROOF - .3) & (p[:, 1] > 247) & (p[:, 1] < 265)]
    clear = p[p[:, 0] > 280, 0].min() - p[p[:, 0] < 280, 0].max()
    say(clear >= 3.0, f"west walk: {clear:.2f} m clear between posts, benches and rails (needs 3)")
    west = p[(p[:, 0] < 278.8) & (p[:, 2] > 1.) & (p[:, 2] < 2.1), 1]  # posts only: above the rail, below the braces
    posts = np.unique(np.round(west, 1))
    groups = np.split(posts, np.flatnonzero(np.diff(posts) > .5) + 1)
    bays = [round(float(b.min() - a.max()), 2) for a, b in zip(groups, groups[1:])]
    say(max(bays) - min(bays) < .12, f"west walk: open bays {bays} m, the gate falls at S259")


def near_box(p, reg):
    """The points inside the box round a region."""
    return (p[:, 0] > reg.box[0]) & (p[:, 0] < reg.box[2]) & (p[:, 1] > reg.box[1]) & (p[:, 1] < reg.box[3])


def in_the_ways(name, q, ways):
    """{"mesh in way": depth} for points at walking height that stand in a way."""
    out = {}
    if not len(q):
        return out
    for sid, reg in ways:
        w = near_box(q, reg)
        if w.any():
            m = reg.sdf(q[w, :2]).min()
            if m < -.02 and "Gallery" not in name:
                out[f"{name} in {sid}"] = round(float(m), 2)
    return out


def in_the_lots(name, p, lots):
    """{"mesh in lot": depth} for points that stand inside a building."""
    out = {}
    for lid, reg in lots:
        w = near_box(p, reg) & (p[:, 2] < 40)
        if w.any() and reg.sdf(p[w, :2]).min() < -.15 and "Footing" not in name:
            out[f"{name} in {lid}"] = round(float(reg.sdf(p[w, :2]).min()), 2)
    return out


def check_placed(c):
    """Nothing placed stands in the beacon strip, the skiff channel, a way or a building."""
    ways = [(t["id"], Strip(t["points"], t["width"] - (.30 if t["id"] not in ("ST-26",) else .06))) for t in c["streets"] if t["kind"] not in ("deck",)]
    channel = [Strip(np.array(json.loads(json.dumps(frame.load_plan()["water"]))), 8.0)]
    lots = [(l["id"], Rect(l["e"], l["s"], l["w"], l["d"], l["yaw"])) for l in c["lots"]]
    a, b = np.array([291, 259, 11.6]), np.array([151, 470, 34.0])
    u = (b - a)[:2] / np.linalg.norm((b - a)[:2])
    L = float(np.linalg.norm((b - a)[:2]))
    blocked, boats, inside, sight = {}, {}, {}, {}
    parting = [Strip(w["line"], .60) for w in forks.walls(ground.load())]  # these stand between two ways, test_forks.py keeps 2 m on each side
    for r, p in placed():
        name = r["mesh"]
        d = (p[:, :2] - a[:2]) @ u
        side = np.abs((p[:, :2] - a[:2]) @ np.array([-u[1], u[0]]))
        k = (d > .5) & (d < L) & (side < 4) & (p[:, 2] > a[2] + (b[2] - a[2]) * d / L)
        if k.any():
            sight[name] = float(d[k].min())
        k = (p[:, 2] > -.3) & (p[:, 2] < 5)
        if "Arch" not in name and "NorthCrossing" not in name and k.any():
            dist = channel[0].sdf(p[k, :2]).min()
            if dist < 0:
                boats[f"{name}@{r['at'][0] / 100 + 225:.0f},{r['at'][1] / 100 + 275:.0f}"] = round(float(dist), 2)
        if "berth" in r or name.startswith(("SM_Quay", "SM_TeahouseLanding", "SM_Pier_Teahouse")):
            continue
        h = p[:, 2] - ground.height(p[:, 0], p[:, 1])
        k = (h > .35) & (h < 2.05)
        k[k] = ground.on_land(p[k, 0], p[k, 1])
        q = p[k]
        if name == "SM_PavedEdges" and len(q):
            q = q[np.min([reg.sdf(q[:, :2]) for reg in parting], axis=0) > 0]
        blocked.update(in_the_ways(name, q, ways))
        inside.update(in_the_lots(name, p, lots))
    say(not sight, f"beacon strip clear by 4 m each side {sight or ''}")
    say(not boats, f"skiff channel 8 m clear {boats or ''}")
    say(not blocked, f"streets clear of walls and works {blocked or ''}")
    say(not inside, f"nothing stands inside a building {inside or ''}")


def main():
    c = frame.load_city()
    check_south_arch(c)
    check_north_crossing()
    for cover in c["covers"]:
        mesh = kit.load("Works", COVERS[cover["id"]])[1]
        say_cover(cover, cover_faces(mesh), ground.height)
    check_west_walk()
    check_placed(c)
    over = grit_on_soil()
    say(not over, f"no grit bed comes out of the soil {[(n, round(e, 1), round(s, 1), round(h, 3)) for n, e, s, h in over[:6]] if over else ''}")
    say(len(json.loads((frame.STAGE / 'Placements/infra.json').read_text(encoding='utf-8'))["rows"]) > 200, "placement table written")
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
