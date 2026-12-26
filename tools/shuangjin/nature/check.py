"""Prove the Nature placement and budgets: python tools/shuangjin/nature/check.py"""
from __future__ import annotations

import json
import math
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import numpy as np  # noqa: E402

from tools.shuangjin.common.frame import CENTRE, STAGE, load_city  # noqa: E402
from tools.shuangjin.survey import ground  # noqa: E402


def main() -> int:
    city = load_city()
    rows = json.loads((STAGE / "Placements/nature.json").read_text(encoding="utf-8"))["rows"]
    man = {}
    for g in ("Plants", "Rocks", "Vista"):
        p = STAGE / f"Manifest/{g}.json"
        if p.is_file():
            man.update({r["name"]: r for r in json.loads(p.read_text(encoding="utf-8"))["meshes"]})
    bad = Counter()
    first = {}

    def fail(k, r):
        bad[k] += 1
        first.setdefault(k, r)

    for r in rows:
        if r["mesh"] not in man:
            fail("mesh not in a manifest", r)
    free = [r for r in rows if not (r["at"][0] == 0 and r["at"][1] == 0) and not r["mesh"].startswith("SM_Ivy")]
    e = np.array([r["at"][0] / 100 + CENTRE[0] for r in free])
    s = np.array([r["at"][1] / 100 + CENTRE[1] for r in free])
    h = np.array([r["at"][2] / 100 for r in free])
    x0, y0, x1, y1 = ground.EXTENT
    inside = (e > x0) & (e < x1) & (s > y0) & (s < y1)
    z = np.full(len(free), 1)
    gh = np.full(len(free), np.nan)
    z[inside], gh[inside] = ground.zone(e[inside], s[inside]), ground.height(e[inside], s[inside])
    a, b = np.array(city["sightline"]["from"][:2]), np.array(city["sightline"]["to"][:2])
    d = b - a
    L = math.hypot(*d)
    t = ((e - a[0]) * d[0] + (s - a[1]) * d[1]) / L
    cross = np.abs((e - a[0]) * -d[1] + (s - a[1]) * d[0]) / L
    ray = city["sightline"]["eye"] + (city["sightline"]["to"][2] - city["sightline"]["eye"]) * t / L
    skiff = np.array(city["water"]["skiff"], float)
    p = next(c for c in city["courts"] if c["id"] == "Practice")
    edge_ok = ("SM_Joint_Weed", "SM_Litter")
    streets = [(np.array(q["points"], float), q["width"] / 2) for q in city["streets"] if q["kind"] != "deck"]
    from tools.shuangjin.nature.planting import in_moon_view
    trees = 0
    from tools.shuangjin.nature.planting import LEDGES
    cliffs = [np.array(LEDGES)] + [np.array(q["line"], float) for q in city["banks"] if q["kind"] == "cliff"]
    drawn = {(round(q[0], 1), round(q[1], 1)) for q in city["trees"]}
    for i, r in enumerate(free):
        m = r["mesh"]
        k = r.get("scale", 1)
        sx, sz = (k[0], k[2]) if isinstance(k, list) else (k, k)
        info = man.get(m)
        trees += m.startswith(("SM_Tree", "SM_Forest"))
        if inside[i]:
            if z[i] in (3, 4, 5) and (round(e[i], 1), round(s[i], 1)) not in drawn and not m.startswith(edge_ok):
                fail("stands on paving", r)
            if z[i] == 3 and m.startswith(edge_ok):
                dd = 1e9
                for q, w in streets:
                    for u, v in zip(q, q[1:]):
                        f = v[:2] - u[:2]
                        w0 = np.clip(((e[i] - u[0]) * f[0] + (s[i] - u[1]) * f[1]) / max(float(f @ f), 1e-9), 0, 1)
                        dd = min(dd, w - math.hypot(e[i] - u[0] - w0 * f[0], s[i] - u[1] - w0 * f[1])) if math.hypot(e[i] - u[0] - w0 * f[0], s[i] - u[1] - w0 * f[1]) < w else dd
                if dd > .3 and dd < 1e8:
                    fail("weed inside the lane", r)
            if m.startswith("SM_Shrub"):
                from tools.shuangjin.nature.placement import spread
                a_ = np.linspace(0, 6.283, 16, endpoint=False)
                if np.isin(ground.zone(e[i] + np.cos(a_) * spread(m) * sx * .8, s[i] + np.sin(a_) * spread(m) * sx * .8), (3, 4, 5)).any():
                    fail("shrub leans into a lane", r)
            if z[i] == 6:
                fail("inside a building", r)
            if p["e"] <= e[i] <= p["e"] + p["w"] and p["s"] <= s[i] <= p["s"] + p["d"]:
                fail("on the practice floor", r)
            if m.startswith(("SM_Tree", "SM_Forest", "SM_Grass", "SM_Fern", "SM_Shrub", "SM_Garden", "SM_Pot")) and abs(h[i] - gh[i]) > .45 \
                    and min(np.min(np.hypot(q[:, 0] - e[i], q[:, 1] - s[i])) for q in cliffs) > 14:
                fail("floats or is buried", r)
        if info and in_moon_view(e[i], s[i], h[i] + info["max"][2] * sz, .4 * (info["max"][0] - info["min"][0]) * sx):
            fail("stands in the round window view", r)
        if info and 0 < t[i] < L:
            wide = max(info["max"][0], -info["min"][0], info["max"][1], -info["min"][1]) * sx
            if cross[i] < 4 and h[i] + info["max"][2] * sz > ray[i]:
                fail("rises into the beacon corridor", r)
            if L - 110 < t[i] and m.startswith(("SM_Tree", "SM_Forest", "SM_FarTree")) and cross[i] - (info.get("crown") or 0) * sx < 10 \
                    and h[i] + info["max"][2] * sz > ray[i] - 1.5:
                fail("crowds the beacon outline", r)
            if cross[i] < 4 + wide * .75 and h[i] + info["max"][2] * sz * .9 > ray[i] and m.startswith(("SM_Tree", "SM_Forest", "SM_FarTree")):
                fail("crown reaches the beacon corridor", r)
        if m.startswith(("SM_Tidal", "SM_Riprap", "SM_Cliff_E", "SM_Reed")):
            for u, v in zip(skiff, skiff[1:]):
                f = v - u
                w0 = np.clip(((e[i] - u[0]) * f[0] + (s[i] - u[1]) * f[1]) / max(float(f @ f), 1e-9), 0, 1)
                if math.hypot(e[i] - u[0] - w0 * f[0], s[i] - u[1] - w0 * f[1]) < 6:
                    fail("in the skiff channel", r)
                    break
    from tools.shuangjin.nature.vista import COURT, Land
    land, far = Land(), np.arange(1000, 6400, 12.0)
    from tools.shuangjin.nature.placement import in_props, small_pad
    low = [i for i, r in enumerate(free) if r["mesh"].startswith(("SM_Grass", "SM_Fern", "SM_Weed", "SM_Shrub", "SM_Garden", "SM_Pot"))]
    for i in np.flatnonzero(in_props(e[low], s[low], h[low], np.array([small_pad(free[i]) for i in low]) * .5)):
        fail("plant inside a prop", free[low[i]])
    from tools.shuangjin.nature.window import cover, estuary
    for i in sorted(estuary(free, man)):
        fail("in front of the estuary through both court windows", free[i])
    for i, r in enumerate(free):
        if r["mesh"].startswith(("SM_Tree", "SM_Forest", "SM_Shrub")) and math.hypot(e[i] - 291, s[i] - 259) < 115 and cover(r) > .001:
            fail("in front of the water in the round opening", r)
    from tools.shuangjin.nature.placement import in_channel
    for i in np.flatnonzero(in_channel(free)):
        fail("stands in the rill or the well", free[i])
    from tools.shuangjin.nature import paving, repair
    for r in sorted((r for r in free if r["mesh"].startswith("SM_Joint_Weed")), key=lambda r: (r["at"][0] // 5000, r["at"][1] // 5000)):
        if paving.rooted(r, repair.plan(r)[:2]) < .9:
            fail("joint weed on the face of a stone", r)
    names = {r["mesh"] for r in free if r["mesh"].startswith(("SM_Tree", "SM_Forest")) and "Espalier" not in r["mesh"]}
    for r in free:
        trial = [dict(r)]
        if r["mesh"] in names and repair.indoors(trial, city, repair.silhouettes_of(names), limit=.015)[1] != (0, 0):
            fail("tree reaches into a building", r)
    # leaves lie on something, and no camera looks past the land that was built
    laid = [dict(r) for r in rows if r["mesh"].startswith("SM_Litter")]
    kept, (_, small, gone) = repair.lay(laid)
    if small or gone:
        fail("leaf drift hangs over a kerb or step", laid[0])
    for r, q in zip([r for r in rows if r["mesh"].startswith("SM_Litter")], kept):
        if abs(r["at"][2] - q["at"][2]) > 2.5:
            fail("leaf drift off the surface", r)
    # no rock hangs over the soil or stands in masonry, and no steep earth beside a lane lies bare
    rock = [{**r, "at": list(r["at"])} for r in rows if r["mesh"].startswith(repair.ROCK)]
    rock, (stepped, gone) = repair.stand_off(rock, city)
    if stepped or gone:
        fail(f"{stepped + gone} loose rocks in masonry, paving or a house", {"mesh": "SM_Cliff, SM_Boulder or SM_Scree"})
    hung, most = repair.bed(rock)
    if hung:
        fail(f"{hung} rocks hang over the soil, by {most} m at most", {"mesh": "rock"})
    loose = repair.perch([{**r, "at": list(r["at"])} for r in rows], city)
    if any(loose):
        fail(f"{sum(loose)} plants hang in the air beside a cliff", {"mesh": "SM_Fern or SM_Shrub"})
    from tools.shuangjin.nature import banks
    _, (_, missing) = banks.plant(rows)
    if missing:
        fail(f"{missing} plants missing on the lane banks", {"mesh": "run placement.py --replant"})
    from tools.shuangjin.nature.vista import missed
    for view, count in missed().items():
        fail(f"far land left out in view of {view}", {"mesh": f"{count} cells"})
    placed = {r["mesh"] for r in rows}
    for n in man:
        if n not in placed and not n.startswith(("SM_Tree", "SM_FarTree", "SM_Boulder", "SM_Cliff_", "SM_Moss", "SM_Rush")):
            print("note: in a manifest but not placed:", n)
    for r in rows:
        if r["mesh"].startswith("SM_Ivy"):
            q = man.get(r["mesh"])
            if q and max(abs(a / 100 - b) for a, b in zip(r["at"], (q["at"][0], -q["at"][1], q["at"][2]))) > .002:
                fail("ivy placed away from the wall it grew on", r)
            if not r.get("cull"):
                fail("ivy without cull distance", r)
    sky = {}
    for b in range(200, 227):
        q = math.radians(b)
        z_ = land.height(COURT[0] + far * math.sin(q), COURT[1] - far * math.cos(q))[0]
        sky[b] = math.degrees(float(np.max(np.arctan2(z_ - COURT[2], far))))
    if max(sky.values()) > 5.0:
        fail(f"land behind the beacon stands {max(sky.values()):.2f} deg, brazier 5.06", rows[0])
    if max(sky[b] for b in range(212, 216)) > 3.9:
        fail("land shows through the open tower frame", rows[0])
    if min(sky[204], sky[206], sky[219], sky[221]) < 4.3:
        fail("land on the beacon flanks hides behind the roofs", rows[0])
    from tools.shuangjin.survey.geom import inside as within
    isle = within(np.array(city["water"]["shore"]["island"], float), e, s)
    for i in np.flatnonzero(isle):
        if free[i]["mesh"].startswith(("SM_Grass_Tall", "SM_Grass_Patch", "SM_Grass_Turf")):
            fail("meadow on the trade island", free[i])
    sail = [r for r in free if "Junk" in r["mesh"]]
    z_ = land.height(np.array([r["at"][0] / 100 + CENTRE[0] for r in sail]), np.array([r["at"][1] / 100 + CENTRE[1] for r in sail]))[0]
    for r, v in zip(sail, z_):
        if v > -1.5:
            fail("sail aground", r)
    for n, r in man.items():
        tri = r["triangles"]
        lo, hi = (6000, 62000) if n.startswith("SM_Tree") else (0, 95000)
        if not lo <= tri <= hi:
            fail(f"triangle budget {n} {tri}", r)
        if not (STAGE / r["file"]).is_file():
            fail("missing fbx", r)
    print(f"{len(rows)} rows, {trees} branching trees, {len(man)} meshes, {sum(r['triangles'] for r in man.values()):,} unique triangles")
    print("instanced triangles, no culling: {:,}".format(sum(man[r["mesh"]]["triangles"] for r in rows if r["mesh"] in man)))
    for k, n in bad.most_common():
        q = first[k]
        print(f"FAIL {k}: {n}, e.g. {q.get('mesh', q.get('name'))} at {[round(q['at'][0] / 100 + 225, 1), round(q['at'][1] / 100 + 275, 1)] if 'at' in q else ''}")
    print("ok" if not bad else "failed")
    return bool(bad)


if __name__ == "__main__":
    raise SystemExit(main())
