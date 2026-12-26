"""Runtime pages for the new city in Content/Data/Crossings, in the schema MurimConfigFileLoader reads.

  python -m tools.shuangjin.survey.runtime_data
See RUNTIME_DATA.md for the file list. Doors pages are written only when Placements/doors_*.json exist.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import Counter, defaultdict

import numpy as np

from tools.shuangjin.common.frame import ROOT, STAGE, load_city, ue
from tools.shuangjin.survey import ground
from tools.shuangjin.survey.build_city import DISTRICTS
from tools.shuangjin.survey.geom import door_point, inside, lot_rect, rect

OUT = ROOT / "Content/Data/Crossings"
OLD = ROOT / "Content/Data"
REVISION, SCHEMA, MAX_BYTES, MAX_ROWS = 20261225, 3, 65536, 256
DOMAIN = (-26400.0, -28800.0, 24800.0, 28800.0)
NAMES = {1: "Twin-Ford Wharves & Timber Docks", 2: "Canal Market & Arch Bridges", 3: "Guild & Maritime Customs Quarter",
         4: "Lantern & Grand Teahouse Street", 5: "Terraced Residential Lanes", 6: "Harbor Shrine & Signal Tower"}
# First match wins. Plan metres e0, s0, e1, s1, then the centroid that serves points outside every rectangle.
RECTS = [(1, (-39, 168, 106.5, 373), (75, 255)), (2, (106.5, 168, 228, 373), (155, 262)), (3, (-39, -13, 304.2, 150), (178, 88)),
         (5, (334.6, -13, 448, 217), (372, 92)), (4, (228, 150, 448, 373), (322, 272)), (6, (-39, 373, 448, 563), (205, 440))]
STOREY = 4.0


def cm(e, s, h):
    return [int(round(v)) for v in ue(e, s, h)]


def district_of(e, s):
    for d, r, _ in RECTS:
        if r[0] <= e <= r[2] and r[1] <= s <= r[3]:
            return d
    return min(RECTS, key=lambda x: math.dist((e, s), x[2]))[0]


def boxes(poly, strips):
    """Axis-aligned boxes wholly inside a convex polygon."""
    p = np.asarray(poly, float)
    lo, hi = p.min(0), p.max(0)
    if strips == 1:
        return [(lo[0], lo[1], hi[0], hi[1])]

    def span(x, axis):
        y = []
        for a, b in zip(p, np.roll(p, -1, axis=0)):
            if a[axis] != b[axis] and min(a[axis], b[axis]) - 1e-9 <= x <= max(a[axis], b[axis]) + 1e-9:
                t = (x - a[axis]) / (b[axis] - a[axis])
                y.append(a[1 - axis] + (b[1 - axis] - a[1 - axis]) * t)
        return min(y), max(y)
    best = []
    for axis in (0, 1):
        # cut positions: vertices plus even spacing gives a tight fit with few boxes
        cuts = np.linspace(lo[axis] + 1e-6, hi[axis] - 1e-6, strips + 1)
        out = []
        for a, b in zip(cuts, cuts[1:]):
            (l0, h0), (l1, h1) = span(a, axis), span(b, axis)
            l, h = max(l0, l1), min(h0, h1)
            if h - l > 0.6:
                out.append((a, l, b, h) if axis == 0 else (l, a, h, b))
        if sum((x[2] - x[0]) * (x[3] - x[1]) for x in out) > sum((x[2] - x[0]) * (x[3] - x[1]) for x in best):
            best = out
    return best


def cover_rows(city):
    rows = defaultdict(list)
    kept = total = 0
    for lot in city["lots"]:
        d = int(lot["id"][1])
        q = lot_rect(lot, [min(0.3, lot["eaves"][k]) if lot["eaves"][k] > 0.1 else 0.0 for k in "NSEW"])   # the dry strip behind the drip line
        turn = abs((lot["yaw"] + 45) % 90 - 45)
        got = boxes(q, 1 if turn < 0.01 else 8 if turn < 7 else 14 if turn < 20 else 17)
        top = lot["floor"] + STOREY * lot["storeys"] + (0.6 if lot["id"] != "D6-02" else 1.5)
        for i, (x0, y0, x1, y1) in enumerate(got):
            a, b = cm(x0, y0, lot["floor"] - 0.1), cm(x1, y1, top)
            rows[d].append({"id": f"COV_{lot['id']}_{i + 1}", "ownerId": lot["id"], "boxCm": [*a, *b], "kind": "Room"})
        gx, gy = np.meshgrid(np.linspace(-.49, .49, 40) * lot["w"], np.linspace(-.49, .49, 40) * lot["d"])
        r = math.radians(lot["yaw"])
        x, y = lot["e"] + gx * math.cos(r) - gy * math.sin(r), lot["s"] + gx * math.sin(r) + gy * math.cos(r)
        kept += np.any([(x >= b[0]) & (x <= b[2]) & (y >= b[1]) & (y <= b[3]) for b in got], axis=0).sum()
        total += x.size
    for c in city["covers"]:
        n = 6 if c["d"] > 30 else 3
        for i in range(n):
            s0, s1 = c["s"] + c["d"] * i / n, c["s"] + c["d"] * (i + 1) / n
            lv = c["floor"][0] + (c["floor"][1] - c["floor"][0]) * min(1, max(0, ((s0 + s1) / 2 - 218) / 29)) if c["floor"][0] != c["floor"][1] else c["floor"][0]
            rows[4].append({"id": f"COV_{c['id'].replace(' ', '')}_{i + 1}", "ownerId": c["id"].replace(" ", ""),
                            "boxCm": [*cm(c["e"] + .3, s0, lv - 0.3), *cm(c["e"] + c["w"] - .3, s1, c["top"] - 1.2)], "kind": "Arcade"})
    for cr in city["crossings"]:                                     # dry water and quay under the spans
        u = math.radians(cr["yaw"])
        half = 8.0 if cr["id"] == "North" else 9.0
        for k, off in enumerate((-half / 2, half / 2)):
            e, s = cr["centre"][0] - math.sin(u) * off, cr["centre"][1] + math.cos(u) * off
            for i, (x0, y0, x1, y1) in enumerate(boxes(rect(e, s, cr["width"], half, cr["yaw"]), 1 if abs(cr["yaw"]) < 2 else 3)):
                rows[2 if cr["id"] == "South" else 3].append(
                    {"id": f"COV_{cr['id']}Bridge_{k + 1}_{i + 1}", "ownerId": f"{cr['id']}Bridge",
                     "boxCm": [*cm(x0, y0, -0.5), *cm(x1, y1, 5.4)], "kind": "Overhang"})
    return rows, kept / total


def lot_rows(city):
    rows, spaces = defaultdict(list), defaultdict(list)
    for lot in city["lots"]:
        d = int(lot["id"][1])
        working = lot["family"] == "shed"                          # open bays without doors, D1-02 to D1-09
        shop = lot["family"] == "merchant" and lot["frontage"] in ("CanvasMarket", "TimberArcade") and d in (2, 3, 4)
        hx, hy = lot["w"] * 50, lot["d"] * 50
        rows[d].append({
            "id": lot["id"], "kind": "Landmark" if lot["landmark"] else "OpenAir" if working else "Modular", "districtId": DISTRICTS[d],
            "design": "SM_" + lot["id"].replace("-", "_"), "typology": lot["family"], "centerCm": cm(lot["e"], lot["s"], lot["floor"]),
            "yawDeg": round(lot["yaw"], 2), "footprintCm": [[-hx, -hy], [hx, -hy], [hx, hy], [-hx, hy]],
            "apertureKind": "OpenAir" if working else "OpenStorefront" if shop else "WorkingDoor", "storeys": lot["storeys"],
            "streetLinkId": "", "use": lot["use"], "upkeep": lot["upkeep"], "frontage": lot["frontage"], "windowLitMask": 0})
        for f in range(lot["storeys"]):
            z = int(f * STOREY * 100)
            spaces[d].append({"id": f"{lot['id']}_Sp_{f + 1:02d}", "buildingId": lot["id"], "floor": f, "purpose": lot["use"], "layout": "A",
                              "anchorCm": [0, 0, z], "yawDeg": 0, "clearBoxCm": [-hx + 25, -hy + 25, z, hx - 25, hy - 25, z + 340],
                              "hasOpenFrontCounter": bool(shop and f == 0)})
    return rows, spaces


def link_rows(city):
    rows = defaultdict(list)
    for c in city["courts"]:
        e, s = c["e"] + c["w"] / 2, c["s"] + c["d"] / 2
        z = c["h"]
        rows[district_of(e, s)].append({
            "id": f"HUB_{c['id']}", "kind": "hub", "name": c["id"], "centerCm": cm(e, s, z), "halfCm": [c["w"] * 50, c["d"] * 50],
            "pointsCm": [cm(*p, z) for p in ((c["e"], c["s"]), (c["e"] + c["w"], c["s"]), (c["e"] + c["w"], c["s"] + c["d"]), (c["e"], c["s"] + c["d"]))],
            "widthCm": int(c["w"] * 100), "heightCm": 400, "from": f"HUB_{c['id']}", "to": f"HUB_{c['id']}", "ownerId": "City"})
    kinds = {"paved": "street", "ramp": "street", "path": "alley", "stair": "stair_street", "deck": "bridge"}
    for st in city["streets"]:
        p = st["points"]
        mid = p[len(p) // 2]
        node = lambda q: f"N_{round(q[0] * 10)}_{round(q[1] * 10)}"
        grade = max(abs(b[2] - a[2]) / max(math.dist(a[:2], b[:2]), .01) for a, b in zip(p, p[1:]))
        rows[district_of(mid[0], mid[1])].append({
            "id": f"LNK_{st['id']}", "kind": kinds[st["kind"]], "name": st["name"], "pointsCm": [cm(*q) for q in p][:64],
            "widthCm": int(st["width"] * 100), "heightCm": 340, "headroomMinCm": 340, "gradePct": round(grade * 100, 1), "from": node(p[0]),
            "to": node(p[-1]), "ownerId": "City"})
    sk = city["water"]["skiff"]
    rows[2].append({"id": "LNK_Skiff", "kind": "canal", "pointsCm": [cm(*q, 0) for q in sk], "widthCm": 800, "heightCm": 500,
                    "from": "CANAL_North", "to": "CANAL_South", "ownerId": "City"})
    solid = [(lot_rect(x, (1.6, 1.6, 1.6, 1.6)), x["id"]) for x in city["lots"]]
    under = [rect(c["e"] + c["w"] / 2, c["s"] + c["d"] / 2, c["w"] + 1, c["d"] + 1, 0) for c in city["covers"]]
    for lot in city["lots"]:                                         # open sky in front of each door, clear of every eave
        d = int(lot["id"][1])
        a, b = np.array(door_point(lot)), np.array([lot["te"], lot["ts"]])
        u = (b - a) / np.hypot(*(b - a))
        for t in np.arange(1.7, 14, 0.25):
            q = a + u * t
            if not any(inside(r, q[:1], q[1:])[0] for r, _ in solid) and not any(inside(r, q[:1], q[1:])[0] for r in under):
                break
        z = float(ground.height(*q))
        rows[d].append({"id": f"LNK_Air_{lot['id']}", "kind": "air", "pointsCm": [cm(*q, z + 2.2), cm(*q, 90.0)], "widthCm": 100,
                        "heightCm": 100, "from": f"{lot['id']}_Sp_01", "to": f"AIR_D{d}_Overhead", "ownerId": lot["id"]})
    return rows


def door_rows():
    rows = defaultdict(list)
    variant = {"SingleHinged": "SingleHinged", "DoubleHinged": "DoubleHinged", "Sliding": "SlidingLattice",
               "SlidingLattice": "SlidingLattice", "CourtyardGate": "CourtyardGate"}
    seen = set()
    for path in sorted((STAGE / "Placements").glob("doors_*.json")):
        for r in json.loads(path.read_text(encoding="utf-8"))["rows"]:
            if r["id"] in seen:
                raise RuntimeError(f"Two doors share the id {r['id']}")
            seen.add(r["id"])
            # sliding leaves travel towards `slide`; hinged leaves swing into the building unless the row says otherwise
            sign = int(r.get("slide", 1) if variant[r["variant"]] == "SlidingLattice" else r.get("hinge", -1))
            if sign not in (-1, 1):
                raise RuntimeError(f"Door {r['id']} needs a sign of +1 or -1, not {sign}")
            row = {"doorId": r["id"], "buildingId": r["lot"], "from": "Public", "to": f"{r['lot']}_Sp_01", "variant": variant[r["variant"]],
                   "locationCm": [round(v) for v in r["at"]], "yawDeg": round(r["yaw"] % 360, 2), "hingeSign": sign,
                   "initialState": "Closed", "clearOpeningCm": round(r["width"])}
            rows[int(r["lot"][1])].append(row)
    return rows


def dump(obj) -> bytes:
    return (json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def write(path, data: bytes):
    if len(data) > MAX_BYTES:
        raise RuntimeError(f"{path.name} is {len(data)} bytes")
    path.write_bytes(data)


def pages(kind, by_district):
    parts = []
    for d in sorted(by_district):
        todo, page = list(by_district[d]), 1
        while todo:
            n = min(len(todo), MAX_ROWS)
            while True:
                body = dump({"schemaVersion": SCHEMA, "revision": REVISION, "kind": kind, "district": d, "page": page, "rows": todo[:n]})
                if len(body) <= MAX_BYTES - 2048:
                    break
                n = n * 4 // 5
            write(OUT / f"SJ_{kind}_D{d}_{page:02d}.json", body)
            parts.append({"kind": kind, "district": d, "page": page, "count": n, "sha256": hashlib.sha256(body).hexdigest()})
            todo, page = todo[n:], page + 1
    return parts


def shelter_load(rows):
    cells = Counter()
    for d in rows.values():
        for r in d:
            x0, y0, _, x1, y1, z1 = r["boxCm"]
            assert z1 <= 6000 and x0 < x1 and y0 < y1, r
            for i in range(int((x0 - DOMAIN[0]) // 800), int((x1 - DOMAIN[0]) // 800) + 1):
                for j in range(int((y0 - DOMAIN[1]) // 800), int((y1 - DOMAIN[1]) // 800) + 1):
                    cells[i, j] += 1
    return max(cells.values())


def main():
    city = load_city()
    OUT.mkdir(parents=True, exist_ok=True)
    cover, fill = cover_rows(city)
    lots, spaces = lot_rows(city)
    links = link_rows(city)
    peak = shelter_load(cover)
    if peak > 32:
        raise RuntimeError(f"shelter cell holds {peak} boxes")
    for p in OUT.glob("SJ_*.json"):
        if not p.name.startswith("SJ_Doors_"):
            p.unlink()
    wrong = [x["id"] for x in city["lots"] if district_of(x["e"], x["s"]) != int(x["id"][1])]
    write(OUT / "ShuangjinBounds.json", (json.dumps({
        "schemaVersion": 1, "landscapeResolution": 1009, "vertexSpacingCm": 100.0, "landscapeHalfExtentCm": 50000.0, "landscapeZScale": 100.0,
        "waterSurfaceZCm": 0.0, "playableMinXCm": -26400.0, "playableMaxXCm": 22500.0, "playableMinYCm": -28800.0, "playableMaxYCm": 28000.0,
        "softClampMarginCm": 600.0, "minWaterClearanceCm": 95.0, "skyCeilingZCm": 16000.0, "shelterBoundsMinXCm": DOMAIN[0],
        "shelterBoundsMaxXCm": DOMAIN[2], "shelterBoundsMinYCm": DOMAIN[1], "shelterBoundsMaxYCm": DOMAIN[3],
        "horizonInnerHalfExtentCm": 50000.0, "horizonOuterRadiusCm": 650000.0, "lanternWardCenterCm": [-120000.0, 24000.0, 0.0]}, indent=2) + "\n").encode())
    lv = defaultdict(list)
    for x in city["lots"]:
        lv[int(x["id"][1])] += [x["gradeMin"], x["gradeMax"]]
    ds = []
    for d, r, c in RECTS:
        a, b, m = cm(r[0], r[1], 0), cm(r[2], r[3], 0), cm(c[0], c[1], 0)
        ds.append({"id": DISTRICTS[d], "index": d - 1, "displayName": NAMES[d], "minXCm": float(a[0]), "maxXCm": float(b[0]),
                   "minYCm": float(a[1]), "maxYCm": float(b[1]), "minZCm": round(min(lv[d]) * 100.0, 1), "maxZCm": round(max(lv[d]) * 100.0, 1),
                   "centroidCm": [float(m[0]), float(m[1])]})
    write(OUT / "ShuangjinDistricts.json", (json.dumps({"schemaVersion": 1, "districtHysteresisCm": 150.0, "districts": ds}, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    parts = pages("Lots", lots) + pages("Spaces", spaces) + pages("Cover", cover) + pages("Links", links)
    count = lambda rows: sum(len(v) for v in rows.values())
    open_air = sum(r["kind"] == "OpenAir" for v in lots.values() for r in v)      # standing + open air = all lots
    summary = {"schemaVersion": SCHEMA, "revision": REVISION, "standingBuildingCount": count(lots) - open_air, "modularRoomCount": count(spaces),
               "openStorefrontCount": sum(r["apertureKind"] == "OpenStorefront" for v in lots.values() for r in v),
               "openAirStructureCount": open_air, "hubCount": len(city["courts"]),
               "coverCount": count(cover), "linkCount": count(links), "parts": parts}
    write(OUT / "ShuangjinBuildings.json", dump(summary))
    doors = door_rows()
    if doors:
        for p in OUT.glob("SJ_Doors_*.json"):
            p.unlink()
        old = json.loads((OLD / "ShuangjinDoors.json").read_text(encoding="utf-8"))
        write(OUT / "ShuangjinDoors.json", dump({"schemaVersion": SCHEMA, "revision": REVISION, "variants": old["variants"],
                                                 "doorCount": count(doors), "parts": pages("Doors", doors)}))
    write(OUT / "ShuangjinMotion.json", (OLD / "ShuangjinMotion.json").read_bytes())
    cam = json.loads((OLD / "GhostCameraConfig.json").read_text(encoding="utf-8"))
    look = lambda a, b: round(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])), 1)
    home, aim = (49.0, 243.0), (92.0, 222.0)
    cam.update({"homePosCm": [float(v) for v in cm(*home, 3.75)], "homeYawDeg": look(home, aim), "homePitchDeg": 3.0,
                "titleDriftStartPosCm": [float(v) for v in cm(-30, 322, 6.5)], "titleDriftEndPosCm": [float(v) for v in cm(-8, 356, 9.0)],
                "titleDriftLookTargetCm": [float(v) for v in cm(150, 318, 13.0)]})
    write(OUT / "GhostCameraConfig.json", (json.dumps(cam, indent=2) + "\n").encode())
    print(f"lots {count(lots)}, spaces {count(spaces)}, cover {count(cover)} (over {fill * 100:.0f}% of indoor floor, at most {peak} per 8 m cell), "
          f"links {count(links)}, doors {count(doors)}, open storefronts {summary['openStorefrontCount']}")
    print("lots whose centre falls in another district rectangle:", wrong or "none")
    print("largest page", max(p.stat().st_size for p in OUT.glob("*.json")), "bytes")


if __name__ == "__main__":
    main()
