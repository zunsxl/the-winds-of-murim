"""Shared geometry and coverage rules for district planning and verification (centimetres)."""

from __future__ import annotations

import math
from collections import Counter
from typing import Any, Dict, List, Sequence, Tuple

import shuangjin_v3_geom as sj_geom

GAP_CM = 1500
GROUND_LINK_KINDS = frozenset(
    {"street", "alley", "stair_street", "quay", "gallery", "bridge", "landing", "stair"}
)
ROAD_CORRIDOR_KINDS = frozenset({"street", "alley", "stair_street", "quay"})


def for_district(layout, rec):
    """Return one district's rows keyed by kind, with the scenes on its lots and the links it owns."""
    area = rec["id"].split("_")[0]
    data = {
        k: [r for r in layout[k] if r.get("districtId") == rec["id"]]
        for k in ("Lots", "Stalls", "Connectives")
    }
    lots = {r["id"] for r in data["Lots"]}
    data["Scenes"] = [
        r for r in layout["Scenes"] if r.get("lotId") in lots or r["id"].startswith("SCN_" + area + "_")
    ]
    data["Links"] = [r for r in layout["Links"] if r["ownerId"] == area]
    return data


def corridor_gaps(
    lots: Sequence[Dict[str, Any]],
    links: Sequence[Dict[str, Any]],
    threshold_cm: float = GAP_CM,
) -> Tuple[float, List[Dict[str, Any]]]:
    """Measure max unbuilt gap along ground road links and flag gaps >= threshold_cm."""
    road_links = [
        l for l in links if l.get("kind") in ROAD_CORRIDOR_KINDS and len(l.get("pointsCm", [])) >= 2
    ]
    max_gap = 0.0
    flagged: List[Dict[str, Any]] = []
    for link in road_links:
        pts = link["pointsCm"]
        length = sj_geom.polyline_length([p[:2] for p in pts])
        if length < threshold_cm:
            continue
        intervals: List[Tuple[float, float]] = []
        for lot in lots:
            cx, cy = float(lot["centerCm"][0]), float(lot["centerCm"][1])
            dist, along, _, _ = sj_geom.project_to_polyline(cx, cy, [(p[0], p[1]) for p in pts])
            half_span = max(math.hypot(float(pt[0]), float(pt[1])) for pt in lot["footprintCm"])
            if dist <= half_span + float(link.get("widthCm", 500)) * 0.5 + 900.0:
                intervals.append((max(0.0, along - half_span), min(length, along + half_span)))
        intervals.sort()
        merged: List[Tuple[float, float]] = []
        for lo, hi in intervals:
            if merged and lo <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
            else:
                merged.append((lo, hi))
        cursor = 0.0
        gaps: List[Tuple[float, float]] = []
        for lo, hi in merged:
            if lo - cursor > 1.0:
                gaps.append((cursor, lo))
            cursor = max(cursor, hi)
        if length - cursor > 1.0:
            gaps.append((cursor, length))
        for g0, g1 in gaps:
            span = g1 - g0
            if span > max_gap:
                max_gap = span
            if span >= threshold_cm:
                mid_frac = ((g0 + g1) * 0.5) / max(1.0, length)
                mx, my, _, _ = sj_geom.sample_polyline_frac([(p[0], p[1]) for p in pts], mid_frac)
                flagged.append(
                    {
                        "linkId": link["id"],
                        "kind": link.get("kind"),
                        "gapCm": round(span, 1),
                        "midpointCm": [round(mx, 1), round(my, 1)],
                    }
                )
    flagged.sort(key=lambda g: g["gapCm"], reverse=True)
    return round(max_gap, 1), flagged


def street_points(link):
    """Interpolate grade as well as XY. Keep every turn and both endpoints."""
    pts = link["pointsCm"]
    for a, b in zip(pts, pts[1:]):
        count = max(1, math.ceil(math.dist(a[:2], b[:2]) / 500))
        for i in range(count):
            yield [round(x + (y - x) * i / count, 1) for x, y in zip(a, b)]
    yield pts[-1]


def frontage(point, heading, lots, side):
    """Find the nearest building on one side of a street point, and flag an open edge, a setback or a blind side."""
    # Rank by actual facade setback. Local -Y is the public face of modular kits.
    candidates = []
    for lot in lots:
        x, y = (p - q for p, q in zip(lot["centerCm"][:2], point))
        if not (0 < side * (heading[0] * y - heading[1] * x) < 2600):
            continue
        if abs(x * heading[0] + y * heading[1]) > 750:
            continue
        angle = math.radians(lot["yawDeg"])
        forward = (math.sin(angle), -math.cos(angle))
        distance = math.hypot(x, y)
        facing = -(x * forward[0] + y * forward[1]) / max(distance, 1)
        radius = max(math.hypot(*p) for p in lot["footprintCm"])
        candidates.append((round(distance - radius), lot["id"], round(facing, 2), lot["design"]))
    if not candidates:
        return {"flag": "open-edge"}
    setback, key, facing, design = min(candidates)
    reason = "blind-side" if facing < 0.4 else "setback" if setback >= GAP_CM else ""
    return dict(lot=key, design=design, facing=facing, setbackCm=setback, flag=reason)


def land_cells(rec, voids, geo):
    """List dry-land cells on a 12 m grid, marking those with a void as empty."""
    empty = {tuple(v["centerCm"][:2]) for v in voids}
    return [
        dict(id=f"land_{x}_{y}", xy=[x, y], candidate="empty" if (x, y) in empty else "occupied")
        for y in range(int(rec["minYCm"]) + 600, int(rec["maxYCm"]) - 600, 1200)
        for x in range(int(rec["minXCm"]) + 600, int(rec["maxXCm"]) - 600, 1200)
        if geo.is_dry_land(x, y, 500, 350)
    ]


def prop_bands(point, props):
    """Count props within 6 m, 15 m and 50 m of a street point, each in its nearest band only."""
    dist = [math.dist(point[:2], p[:2]) for p in props]
    bands = Counter(0 if d <= 600 else 1 if d <= 1500 else 2 for d in dist if d <= 5000)
    return [bands[k] for k in range(3)]


def note_repeat(edge, seen):
    """Add a newly reached building to one side's history, and flag it if the previous one uses the same kit."""
    if not edge.get("lot") or (seen and edge["lot"] == seen[-1]["lot"]):
        return
    if seen and seen[-1]["design"] == edge["design"]:
        edge["repeatOf"] = seen[-1]["lot"]
    seen.append(edge)


def street_samples(link, lots, props):
    """Record heading, nearby props and both frontages at each point along a street."""
    path = list(street_points(link))
    samples = []
    history = {"left": [], "right": []}
    for i, point in enumerate(path):
        a, b = path[max(0, i - 1)], path[min(i + 1, len(path) - 1)]
        length = max(1, math.dist(a[:2], b[:2]))
        direction = [(b[j] - a[j]) / length for j in (0, 1)]
        sample = dict(
            id=f"{link['id']}_{i}",
            xyz=point,
            yaw=round(math.degrees(math.atan2(*direction[::-1])), 2),
            propBands=prop_bands(point, props),
        )
        for sign, name in ((-1, "left"), (1, "right")):
            sample[name] = frontage(point, direction, lots, sign)
            note_repeat(sample[name], history[name])
        samples.append(sample)
    return samples


def same_kit_neighbors(lot, lots):
    """List other buildings of the same kit within 30 m."""
    return [
        other["id"]
        for other in lots
        if other["id"] != lot["id"]
        and other["design"] == lot["design"]
        and math.dist(other["centerCm"][:2], lot["centerCm"][:2]) < 3000
    ]


def analyze(rec, data, voids, gaps, rows, geo):
    """Generate review candidates, never aesthetic acceptance."""
    lots = [r for r in data["Lots"] if r["kind"] in ("Modular", "Landmark")]
    props = [
        r["locationCm"]
        for r in rows
        if not r["shelteredInterior"] and r["layer"] in ("Primary", "Functional", "Incidental")
    ]
    return dict(
        cells=land_cells(rec, voids, geo),
        streets=[
            dict(id=link["id"], kind=link["kind"], samples=street_samples(link, lots, props))
            for link in data["Links"]
            if link["kind"] in GROUND_LINK_KINDS and len(link["pointsCm"]) >= 2
        ],
        gaps=[
            dict(id=gap["linkId"] + "_" + "_".join(map(str, gap["midpointCm"])), **gap) for gap in gaps
        ],
        buildings=[dict(id=lot["id"], nearbySameKit=same_kit_neighbors(lot, lots)) for lot in lots],
        densityAvailable=bool(props),
        samplingCm=500,
    )


def dry_flags(d_rec, d_data, geo, h16_cm=None):
    min_x, max_x = d_rec["minXCm"], d_rec["maxXCm"]
    min_y, max_y = d_rec["minYCm"], d_rec["maxYCm"]
    # Empty dry-land void pockets (sampled on 12 m grid; >= 14 m from any lot/stall/scene/connective)
    occupied: List[Tuple[float, float]] = []
    for grp in ("Lots", "Stalls", "Scenes", "Connectives"):
        for item in d_data[grp]:
            c = item.get("centerCm")
            if c:
                occupied.append((float(c[0]), float(c[1])))
    voids: List[Dict[str, Any]] = []
    step = 1200.0
    y = min_y + 600.0
    while y < max_y - 600.0:
        x = min_x + 600.0
        while x < max_x - 600.0:
            if geo.is_dry_land(x, y, 500.0, 350.0):
                nearest = min((math.hypot(x - ox, y - oy) for ox, oy in occupied), default=99999.0)
                if nearest >= 1400.0:
                    z_est = float(d_rec["minZCm"])
                    if h16_cm is not None:
                        gx = max(0, min(h16_cm.shape[1] - 1, int(round(x / 100.0 + 504))))
                        gy = max(0, min(h16_cm.shape[0] - 1, int(round(y / 100.0 + 504))))
                        z_est = float(h16_cm[gy, gx])
                    voids.append(
                        {
                            "centerCm": [round(x, 1), round(y, 1), round(z_est, 1)],
                            "nearestOccupiedCm": round(nearest, 1),
                        }
                    )
            x += step
        y += step
    # Ranking changes presentation only. Preserve adjacent candidates and the full denominator.
    voids.sort(key=lambda v: v["nearestOccupiedCm"], reverse=True)
    return voids
