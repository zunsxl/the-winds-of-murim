"""Read-only comparison of Shuangjin data at two release tags. Run with Python 3.11+."""
import json
import math
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/city"))
import city_coverage as sr
import shuangjin_v3_specs as specs


def git(*args, data=None):
    return subprocess.check_output(["git", *args], cwd=ROOT, input=data)


def snapshot(tag):
    paths = git("ls-tree", "-r", "--name-only", tag, "Content/Data", "Staging/City").decode().splitlines()
    paths = [p for p in paths if p.endswith(".json") and (
        p.startswith("Content/Data/SJ_") or p.startswith("Staging/City/Placement_D"))]
    blobs = git("cat-file", "--batch", data="".join(f"{tag}:{p}\n" for p in paths).encode())
    start = 0
    layout = defaultdict(list)
    placements = []
    for p in paths:
        end = blobs.index(b"\n", start)
        size = int(blobs[start:end].split()[-1])
        doc = json.loads(blobs[end + 1:end + 1 + size])
        start = end + size + 2
        if "rows" not in doc:
            continue
        if p.startswith("Content/"):
            layout[doc["kind"]].extend(doc["rows"])
        else:
            placements.extend(dict(zip(doc["columns"], row, strict=True)) for row in doc["rows"])
    return layout, placements


def centers(layout):
    return [(r["centerCm"][:2], r["id"]) for k in ("Lots", "Stalls", "Scenes", "Connectives")
            for r in layout[k] if r.get("centerCm")]


def nearest(point, sites):
    return min((math.dist(point[:2], xy), key) for xy, key in sites)


def grid(rec, geo, sites):
    # Same survey lattice and dry mask, before ranking, spatial suppression and the cap.
    for y in range(int(rec["minYCm"]) + 600, int(rec["maxYCm"]) - 600, 1200):
        for x in range(int(rec["minXCm"]) + 600, int(rec["maxXCm"]) - 600, 1200):
            if geo.is_dry_land(x, y, 500, 350):
                yield nearest((x, y), sites)[0] >= 1400


def street_samples(road, props):
    # Equal-length intervals of about 1 m. Deliberately optimistic 2D proximity.
    xy = [p[:2] for p in road["pointsCm"]]
    length = sr.sj_geom.polyline_length(xy)
    n = math.ceil(length / 100)
    distances = []
    for i in range(n):
        x, y, *_ = sr.sj_geom.sample_polyline_frac(xy, (i + 0.5) / n)
        distances.append(min((math.hypot(x - px, y - py)
                              for px, py in props if abs(x - px) <= 800), default=1e6))
    return distances


def analyze(tag):
    layout, placements = snapshot(tag)
    geo = sr.sj_geom.TerrainGeography(ROOT / "ArtSource/Terrain/Shuangjin.vars.json")
    sites = centers(layout)
    legacy = {r["id"] for r in specs.STREET_CORRIDOR_SPECS}
    additions = {r["id"] for r in specs.V0214_CORRIDORS}
    detail = [r for r in placements if not r["shelteredInterior"]
              and r["layer"] in ("Primary", "Functional", "Incidental")]
    props = [r["locationCm"][:2] for r in detail]
    owners = Counter(r["ownerId"].split("_")[0] for r in detail)
    variants = defaultdict(list)
    for r in detail:
        variants[r["ownerId"]].append(r["variant"])
    mixes = {k: len({tuple(sorted(v)) for owner, v in variants.items() if owner.startswith(k + "_")})
             for k in ("STL", "SCN")}
    districts = {}
    pockets = []
    for rec in json.loads(git("show", f"{tag}:Content/Data/ShuangjinDistricts.json"))["districts"]:
        key = rec["id"][:2]
        local = sr.for_district(layout, rec)
        points = [p["centerCm"][:2] for p in sr.dry_flags(rec, local, geo)]
        # Reproduce the original ranking policy even after the survey cap was removed.
        shortlist = []
        for point in points:
            if all(math.dist(point, previous) >= 2000 for previous in shortlist):
                shortlist.append(point)
            if len(shortlist) == 12:
                break
        points = shortlist
        pockets.extend(points)
        cells = list(grid(rec, geo, centers(local)))
        gaps = sr.corridor_gaps(local["Lots"], local["Links"])[1]
        districts[key] = dict(dry=len(cells), flagged=sum(cells), shortlist=len(points), gaps=gaps)
    roads = {}
    groups = defaultdict(list)
    for road in layout["Links"]:
        if road["kind"] not in sr.ROAD_CORRIDOR_KINDS:
            continue
        name = road["id"]
        distances = street_samples(road, props)
        for group in ("city", name[4:6], "new" if name in additions else "existing"):
            groups[group].extend(distances)
        roads[name] = dict(legacy=name in legacy, new=name in additions,
                           samples=len(distances), beyond6m=sum(d > 600 for d in distances))
    mix = {}
    for group, ds in sorted(groups.items()):
        mix[group] = dict(samples=len(ds), **{f"beyond{m}m": sum(d > 100*m for d in ds) for m in (4,6,8)})
    counts = {k: len(v) for k,v in layout.items()}
    counts["storefronts"] = sum(r.get("apertureKind") == "OpenStorefront" for r in layout["Lots"])
    counts["standing"] = sum(not r["id"].startswith("OA_") for r in layout["Lots"])
    counts["groundLinks"] = sum(r["kind"] in sr.GROUND_LINK_KINDS for r in layout["Links"])
    counts["exteriorProps"] = len(props)
    counts["placements"] = len(placements)
    counts["kits"] = len({r["design"] for r in layout["Lots"] if r["kind"] == "Modular"})
    return dict(counts=counts, districts=districts, mix=mix, roads=roads, pockets=pockets,
                ownerTypes=owners, distinctPropLists=mixes), sites, layout


def poses(layout):
    return {r["id"]: (r["centerCm"][:2], r["yawDeg"]) for r in layout["Lots"]
            if not r["id"].startswith("OA_")}


def main():
    before, _, old = analyze("v0.2.13")
    after, sites, new = analyze("v0.2.14")
    retest = [dict(xy=p, distanceCm=round(d, 3), nearest=k) for p in before["pockets"]
              for d,k in [nearest(p, sites)]]
    current = poses(new)
    unchanged = sum(current.get(k) == pose for k, pose in poses(old).items())
    scripts = {}
    for n in (17, 23, 27, 28, 29, 30):
        steps = json.loads(git("show", f"v0.2.14:tests/playtest/scripts/PT-{n}.json"))["steps"]
        scripts[n] = dict(ops=Counter(s["op"] for s in steps),
                          subjects=len({s["subjectId"] for s in steps if s["op"] == "probe_subject"}))
        if n == 30:
            cameras = [([s["x"], s["y"]], s.get("subjectId", ""))
                       for s in steps if s["op"] == "set_camera_pose"]
    for district in after["districts"].values():
        for gap in district["gaps"]:
            gap["nearestPT30CameraM"] = round(nearest(gap["midpointCm"], cameras)[0] / 100, 2)
    print(json.dumps(dict(before=before, after=after, retest=retest, preservedXYAndYaw=unchanged,
                          scripts=scripts), indent=2))


if __name__ == "__main__":
    main()
