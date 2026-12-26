"""Measures the real floor and the room for a body at every spot where a hero test may begin, and keeps the good ones.

  python -m tools.hero.measure            choose the spots that tools/hero/spots.json lacks and add them
  python -m tools.hero.measure --again    choose all of them again (about two minutes)
  python -m tools.hero.measure --check    measure every start in the committed scripts and fail on a bad one

It reads the collision that the engine gets, as tools/shuangjin/engine/solids.py does: hulls, or triangles where the
manifest says so. Door leaves and moored boats are actors of their own and are not in it. Scripts only read spots.json.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from tools.shuangjin.common.frame import STAGE
from tools.shuangjin.engine import solids, tables

SPOTS = Path(__file__).with_name("spots.json")
UP_CM, DOWN_CM = 80.0, 80.0      # how far from the wanted height a floor is looked for
NEAR_CM = 35.0                   # PlaceAt finds a floor within one step of 45 cm
BODY_CM = 36.0                   # the 34 cm capsule and a little air
SPHERES = (60.0, 100.0, 144.0)   # up the capsule. The lowest leaves room for the next tread of a stair
WORKERS = 3


def _heights(job):
    """Every level surface of one mesh above and below each point: [(point index, z)]."""
    name, info, copies = job
    faces, _ = solids.collision(name, info)
    out = []
    for row, points in copies:
        world = faces @ solids.axes(row) + np.asarray(row["at"], float)
        low, high = world.min(1), world.max(1)
        for index, (x, y, z) in points:
            near = ((low[:, 0] <= x) & (high[:, 0] >= x) & (low[:, 1] <= y) & (high[:, 1] >= y)
                    & (high[:, 2] >= z - DOWN_CM) & (low[:, 2] <= z + UP_CM))
            for a, b, c in world[near]:
                area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
                if abs(area) < 1e-6:
                    continue
                u = ((b[0] - x) * (c[1] - y) - (b[1] - y) * (c[0] - x)) / area
                v = ((c[0] - x) * (a[1] - y) - (c[1] - y) * (a[0] - x)) / area
                w = 1 - u - v
                if min(u, v, w) >= -1e-6:
                    out.append((index, float(u * a[2] + v * b[2] + w * c[2])))
    return out


def floors(points):
    """The floor under each point, or None. The highest surface that the wanted height is on or a step away from."""
    known = tables.manifest_rows()
    rows = [r for r in tables.read()[0]["mesh"] if r.get("solid", True) and known[r["mesh"]]["collision"] != "none"]
    where = np.asarray(points, float)
    size = np.array([[known[r["mesh"]][k] for k in ("min", "max")] for r in rows]) * 100
    turn = np.array([solids.axes(r) for r in rows])
    middle, half = size.mean(1) * (1, -1, 1), np.ptp(size, axis=1) / 2
    middle = np.einsum("ni,nij->nj", middle, turn) + np.array([r["at"] for r in rows], float)
    half = np.einsum("ni,nij->nj", half, abs(turn)) + (1, 1, UP_CM)
    jobs = defaultdict(list)
    for row, centre, extent in zip(rows, middle, half):
        close = np.flatnonzero((abs(where - centre) < extent).all(1))
        if len(close):
            jobs[row["mesh"]].append((row, [(int(i), tuple(where[i])) for i in close]))
    work = sorted(((name, known[name], copies) for name, copies in jobs.items()),
                  key=lambda job: -(STAGE / job[1]["file"]).stat().st_size)
    found = defaultdict(list)
    with ProcessPoolExecutor(WORKERS) as pool:
        for heights in pool.map(_heights, work):
            for index, z in heights:
                found[index].append(z)
    return [max((z for z in found[i] if z <= points[i][2] + UP_CM), default=None) for i in range(len(points))]


def measure(points):
    """[(floor or None, what stands in the body or '')] for each (x, y, wanted z)."""
    ground = floors(points)
    body = [((i, up), (p[0], p[1], z + up), BODY_CM, ()) for i, (p, z) in enumerate(zip(points, ground)) if z is not None
            for up in SPHERES]
    met = {}
    for (index, _), mesh, _ in solids.hits(body, workers=WORKERS):
        met.setdefault(index, mesh)
    return [(z, met.get(i, "")) for i, z in enumerate(ground)]


def good(wanted, result, within=NEAR_CM):
    return result[0] is not None and not result[1] and abs(result[0] - wanted) <= within


def off_props(ground, point):
    """By the outlines, from the floor itself. The spheres start 24 cm up and cannot see a pallet, and she is never put
    down on or against a prop."""
    return ground.nearest(point)[0] >= BODY_CM


def pick(option, results, ground):
    """The points to use, one of each group of alternatives, with None where no alternative is good."""
    size, within = option.get("choices", 1), option.get("within", NEAR_CM)
    usable = [[round(p[0], 1), round(p[1], 1), round(m[0], 1)]
              if good(p[2], m, within) and off_props(ground, (p[0], p[1], m[0])) else None
              for p, m in zip(option["points"], results)]
    return [next(filter(None, usable[k:k + size]), None) for k in range(0, len(usable), size)]


def choose(again):
    """Asks scripts.py for its candidates, best first, measures them all at once and keeps the first good one of each."""
    from tools.hero import scripts
    city = scripts.City(spots={})
    candidates = scripts.candidates(city)
    known = {} if again or not SPOTS.is_file() else json.loads(SPOTS.read_text(encoding="utf-8"))
    spots = {name: spot for name, spot in known.items()
             if name in candidates and all(off_props(city.ground, point) for point in spot["points"])}
    wanted = {name: options for name, options in candidates.items() if name not in spots}
    flat = [point for options in wanted.values() for option in options for point in option["points"]]
    print(f"{len(wanted)} spots, {len(flat)} points", flush=True)
    results, missing = iter(measure(flat) if flat else ()), []
    for name, options in wanted.items():
        picks = [pick(option, [next(results) for _ in option["points"]], city.ground) for option in options]
        best = next((k for k, points in enumerate(picks) if all(points)), None)
        if best is None:
            share = max((sum(map(bool, points)) / len(points) for points in picks), default=0)
            missing.append(f"{name} (best {share:.0%} of its points)")
        else:
            spots[name] = {**options[best]["keep"], "points": picks[best]}
    SPOTS.write_text(json.dumps(dict(sorted(spots.items())), indent=0, separators=(",", ":")) + "\n", encoding="utf-8",
                     newline="\n")
    print(f"{len(spots)} spots in {SPOTS.name}")
    if missing:
        raise SystemExit(f"no good spot for {', '.join(missing)}")


def check():
    from tools.hero import scripts
    places = {}
    for name, data in scripts.make().items():
        for step in data["steps"]:
            if step["op"] == "hero_place" and step.get("state") != "airborne":
                places.setdefault((step["x"], step["y"], step["z"]), name)
    bad = [(name, at, result) for (at, name), result in zip(places.items(), measure(list(places))) if not good(at[2], result)]
    for name, at, (floor, mesh) in bad:
        print(f"{name} at {at}: floor {floor if floor is None else round(floor, 1)}, body in {mesh or 'nothing'}")
    print(f"{len(places)} starts measured, {len(bad)} bad")
    return 1 if bad else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--again", action="store_true")
    args = parser.parse_args()
    if args.check:
        return check()
    choose(args.again)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
