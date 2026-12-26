"""Read-only Two Crossings survey for district review.

python -m tools.shuangjin.survey.district_coverage [LNK_ST-02]

The runtime page assigns the street to a district. A surveyed approach must
meet that street in plan and height. The wider 22 m review selection only
identifies neighbours to inspect. Neither test proves physical passage.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict

import numpy as np

from tools.shuangjin.common.frame import STAGE, load_city
from tools.shuangjin.survey import runtime_data as runtime
from tools.shuangjin.survey.geom import resample, seg_dist

PLACEMENTS = STAGE / "Placements"
GROUND_KINDS = {"street", "alley", "stair_street", "bridge"}
SAMPLE_CM, NEIGHBOUR_CM = 500, 2200  # city_coverage.street_points and district_review.STREET_BUFFER_CM


def _pages():
    """Keep page ownership when flattening the two runtime indexes."""
    tables = defaultdict(dict)
    for name, kinds in (("Buildings", {"Lots", "Spaces", "Links", "Cover"}), ("Doors", {"Doors"})):
        index = json.loads((runtime.OUT / f"Shuangjin{name}.json").read_bytes())
        if (index["schemaVersion"], index["revision"]) != (runtime.SCHEMA, runtime.REVISION):
            raise ValueError(f"{name}: wrong Crossings revision or schema")
        for part in index["parts"]:
            kind, district, number = (part[k] for k in ("kind", "district", "page"))
            if kind not in kinds or district not in range(1, 7) or not 1 <= number <= 32:
                raise ValueError(f"{name}: invalid page descriptor")
            path = runtime.OUT / f"SJ_{kind}_D{district}_{number:02}.json"
            raw = path.read_bytes()
            if len(raw) > runtime.MAX_BYTES or hashlib.sha256(raw).hexdigest() != part["sha256"]:
                raise ValueError(f"{path.name}: size or hash mismatch")
            page = json.loads(raw)
            if (not 1 <= len(page["rows"]) == part["count"] <= runtime.MAX_ROWS
                    or any(page[k] != part[k] for k in ("kind", "district", "page"))
                    or any(page[k] != index[k] for k in ("schemaVersion", "revision"))):
                raise ValueError(f"{path.name}: descriptor mismatch")
            for row in page["rows"]:
                key = row["doorId" if kind == "Doors" else "id"]
                if key in tables[kind]:
                    raise ValueError(f"{path.name}: duplicate {key}")
                tables[kind][key] = (district, row)
    return tables


def _lot_records(city, pages):
    """Reconcile lots, storeys and doors before attaching individual rooms."""
    lots, spaces = runtime.lot_rows(city)
    for kind, rows in (("Lots", lots), ("Spaces", spaces), ("Doors", runtime.door_rows())):
        key = "doorId" if kind == "Doors" else "id"
        if pages[kind] != {r[key]: (d, r) for d, group in rows.items() for r in group}:
            raise ValueError(f"{kind}: runtime pages disagree with survey or placements")

    records = {key: {"district": f"D{d}", "aperture": lot["apertureKind"], "doors": [], "storeys": {},
                     "approachLinks": []} for key, (d, lot) in sorted(pages["Lots"].items())}
    for key, (_, door) in sorted(pages["Doors"].items()):
        records[door["buildingId"]]["doors"].append(key)
    for key, (_, floor) in sorted(pages["Spaces"].items()):
        records[floor["buildingId"]]["storeys"][key] = []
    seen = set()
    for group in ("houses", "landmarks"):
        for shell in json.loads((PLACEMENTS / f"rooms_{group}.json").read_bytes())["lots"]:
            lot = shell["lot"]
            for room in shell["rooms"]:
                key = room["id"]
                level = f"{lot}_Sp_{room['storey'] + 1:02d}"
                if (key in seen or not key.startswith(lot + "_") or lot not in records
                        or level not in records[lot]["storeys"]):
                    raise ValueError(f"{key}: duplicate room or wrong lot/storey {level}")
                seen.add(key)
                records[lot]["storeys"][level].append(key)
    for lot, record in records.items():
        if not all(record["storeys"].values()) or bool(record["doors"]) == (record["aperture"] == "OpenAir"):
            raise ValueError(f"{lot}: missing rooms or inconsistent entrance")
    return records


def _approaches(street, targets):
    """Use the full corridor and interpolated grade, preserving shared junctions."""
    e, s, h = targets.T
    matches = np.zeros(len(targets), dtype=bool)
    for a, b in zip(street["points"], street["points"][1:]):
        distance, t = seg_dist(a, b, e, s)
        matches |= (distance <= street["width"] / 2) & (np.abs(h - (a[2] + t * (b[2] - a[2]))) <= .01)
    return matches


def coverage(city, pages):
    """Return a route/lot crosswalk without writing a plan or granting a verdict."""
    if city["revision"] != runtime.REVISION:
        raise ValueError("Crossings survey revision mismatch")
    links = {k: v for k, v in pages["Links"].items() if v[1]["kind"] in GROUND_KINDS}
    streets = {"LNK_" + st["id"]: st for st in city["streets"]}
    if links.keys() != streets.keys() or len(streets) != len(city["streets"]):
        raise ValueError("Ground links do not match the surveyed streets")
    lots = _lot_records(city, pages)
    ids = [lot["id"] for lot in city["lots"]]
    if len(ids) != len(lots):
        raise ValueError("Duplicate surveyed lot")
    targets = np.array([lot["approach"]["to"] for lot in city["lots"]])
    centres = np.array([pages["Lots"][key][1]["centerCm"][:2] for key in ids])
    routes, junctions = {}, defaultdict(set)
    for key, (district, link) in sorted(links.items()):
        street = streets[key]
        points = street["points"]
        mid = points[len(points) // 2]
        if (len(points) < 2 or district != runtime.district_of(*mid[:2])
                or link["pointsCm"] != [runtime.cm(*p) for p in points]
                or link["widthCm"] != round(street["width"] * 100) or link["widthCm"] <= 0):
            raise ValueError(f"{key}: district, route or public width differs from survey")
        for point in link["pointsCm"]:
            junctions[tuple(point)].add(key)
        samples = np.round(resample(link["pointsCm"], SAMPLE_CM), 1)
        delta = centres[:, None, :] - samples[None, :, :2]
        nearby = np.any(np.sum(delta * delta, axis=2) <= NEIGHBOUR_CM ** 2, axis=1)
        neighbours = defaultdict(list)
        for i in np.flatnonzero(nearby):
            neighbours[lots[ids[i]]["district"]].append(ids[i])
        entrances = sorted(ids[i] for i in np.flatnonzero(_approaches(street, targets)))
        for lot in entrances:
            lots[lot]["approachLinks"].append(key)
        routes[key] = {"district": f"D{district}", "widthCm": link["widthCm"], "samplesCm": samples.tolist(),
                       "approachLots": entrances, "nearbyLots": {d: sorted(v) for d, v in neighbours.items()}}
    for key, (_, link) in links.items():
        joined = set().union(*(junctions[tuple(p)] for p in link["pointsCm"])) - {key}
        routes[key]["crossDistrictJunctions"] = sorted(other for other in joined if links[other][0] != links[key][0])
    for lot, endpoint in zip(ids, targets):
        lots[lot]["approachCm"] = runtime.cm(*endpoint)
        if not lots[lot]["approachLinks"]:
            raise ValueError(f"{lot}: no surveyed street at approach height")
    return {"revision": city["revision"], "routes": routes, "lots": lots}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("route", nargs="?", help="Ground link ID, for example LNK_ST-02")
    args = parser.parse_args()
    result = coverage(load_city(), _pages())
    if args.route:
        if args.route not in result["routes"]:
            parser.error(f"Unknown Crossings ground link {args.route}")
        route = result["routes"][args.route]
        result["routes"] = {args.route: route}
        keep = set(route["approachLots"]).union(*route["nearbyLots"].values())
        result["lots"] = {k: v for k, v in result["lots"].items() if k in keep}
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
