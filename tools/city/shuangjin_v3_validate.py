"""Validation suite for Shuangjin Proper schema 3 compiled city data."""

from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import shuangjin_v3_geom as geom
import city_coverage
import shuangjin_v3_specs as sp
from shuangjin_census import EXPECTED, TOTALS, validate_pages
from shuangjin_v3_census import census_errors


def _check_census(counts, errors, *, expected=None):
    """Check the approved lower bounds independently of the active build."""
    if expected is None:
        expected = sp.district_counts(EXPECTED)
    for key, floor in sp.DISTRICT_MINIMUMS.items():
        actual = [counts[d][key] for d in range(1, 7)]
        if sum(actual) < sum(floor):
            errors.append(f"City {key} below minimum {sum(floor)}")
        if sum(actual) != sum(expected[key]):
            errors.append(f"Expected {sum(expected[key])} {key} citywide, got {sum(actual)}")
        for d, value in enumerate(actual, 1):
            if value < floor[d-1]:
                errors.append(f"D{d} {key} below minimum {floor[d-1]}")
            if value != expected[key][d-1]:
                errors.append(f"D{d} expected {expected[key][d-1]} {key}, got {value}")


def _check_modular_access(rows, district, errors):
    """Reconcile each house with its street, occupied floors, entry, roof and air link."""
    streets = {r["id"] for r in rows.get("Links", []) if r["kind"] in city_coverage.GROUND_LINK_KINDS}
    heights = {v["typology"]: v["floors"] for v in sp.TYPOLOGY_BY_DESIGN_INDEX.values()}
    rooms, doors, roofs, exits = (defaultdict(list) for _ in range(4))
    for row in rows.get("Spaces", []):
        rooms[row["buildingId"]].append(row)
    for row in rows.get("Doors", []):
        doors[row["buildingId"]].append(row)
    for row in rows.get("Cover", []):
        roofs[row["ownerId"]].append(row)
    for row in rows.get("Links", []):
        if row["kind"] == "air":
            exits[row["ownerId"]].append(row)

    for lot in rows.get("Lots", []):
        if lot["kind"] != "Modular":
            continue
        key, street = lot["id"], lot["streetLinkId"]
        d = district[key]
        if lot["districtId"] != sp.DISTRICTS[d-1]["id"] or street not in streets or district[street] != d:
            errors.append(f"{key} missing a ground route in D{d}")
        children = rooms[key] + doors[key] + roofs[key] + exits[key]
        if any(district[r.get("doorId", r.get("id"))] != d for r in children):
            errors.append(f"{key} has a record outside D{d}")
        levels = {r["id"]: r["floor"] for r in rooms[key]}
        height = heights.get(lot["typology"], 0)
        if not height or set(levels.values()) != set(range(height)):
            errors.append(f"{key} missing or unexpected occupied floor")
        open_bay = lot["apertureKind"] == "OpenStorefront"
        counters = [r["floor"] for r in rooms[key] if r["hasOpenFrontCounter"]]
        if counters != ([0] if open_bay else []):
            errors.append(f"{key} ground counter disagrees with aperture")
        public = [r for r in doors[key] if r["from"].startswith("PUB_")]
        needs_door = lot["apertureKind"] == "WorkingDoor"
        if bool(public) != needs_door or any(levels.get(r["to"]) != 0 for r in public):
            errors.append(f"{key} ground entry disagrees with aperture")
        if any(r["to"] not in levels or (not r["from"].startswith("PUB_") and r["from"] not in levels)
               for r in doors[key]):
            errors.append(f"{key} door refers to a foreign room")
        if not any(r["kind"] == "Room" for r in roofs[key]):
            errors.append(f"{key} missing roof cover")
        if not any(levels.get(r["from"]) == height-1 and r["to"] == f"AIR_D{d}_Overhead"
                   for r in exits[key]):
            errors.append(f"{key} missing air link from its top floor")


def _validate_root_and_pages(
    files: Dict[str, bytes], errors: List[str]
) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], Dict[str, List[Dict[str, Any]]]]:
    for name, raw in files.items():
        if len(raw) > sp.MAX_FILE_BYTES:
            errors.append(f"{name}: exceeds {sp.MAX_FILE_BYTES} bytes ({len(raw)})")

    b_root = json.loads(files["ShuangjinBuildings.json"].decode("utf-8"))
    d_root = json.loads(files["ShuangjinDoors.json"].decode("utf-8"))
    m_root = json.loads(files["ShuangjinMotion.json"].decode("utf-8"))

    if b_root.get("schemaVersion") != 3 or d_root.get("schemaVersion") != 3:
        errors.append("Roots must have schemaVersion == 3")
    if b_root.get("revision") != sp.REVISION or d_root.get("revision") != sp.REVISION:
        errors.append(f"Root revision must be {sp.REVISION}")
    for field, kind in (("standingBuildingCount", "Standing"), ("openStorefrontCount", "Fronts")):
        if b_root.get(field) != TOTALS[kind]:
            errors.append(f"{field} must be {TOTALS[kind]}, got {b_root.get(field)}")

    total_parts = len(b_root.get("parts", [])) + len(d_root.get("parts", []))
    if total_parts > sp.MAX_TOTAL_PAGES:
        errors.append(f"Total parts {total_parts} exceeds {sp.MAX_TOTAL_PAGES}")

    rows_by_kind: Dict[str, List[Dict[str, Any]]] = {}
    counts = {d: Counter() for d in range(1, 7)}
    district: Dict[str, int] = {}
    pages: Set[str] = set()
    for root in (b_root, d_root):
        for desc in root.get("parts", []):
            fname = f"SJ_{desc['kind']}_D{desc['district']}_{desc['page']:02d}.json"
            d = desc["district"]
            if (not 1 <= desc["page"] <= 32 or fname in pages or not 1 <= d <= len(sp.DISTRICTS)
                    or (desc["kind"] == "Doors") != (root is d_root)):
                errors.append(f"Duplicate or invalid page {fname}")
                continue
            pages.add(fname)
            if fname not in files:
                errors.append(f"Missing page {fname}")
                continue
            raw = files[fname]
            if hashlib.sha256(raw).hexdigest() != desc["sha256"]:
                errors.append(f"SHA-256 mismatch for {fname}")
            page = json.loads(raw.decode("utf-8"))
            if page.get("schemaVersion") != 3 or page.get("revision") != root["revision"]:
                errors.append(f"Schema/revision mismatch in {fname}")
            rows = page.get("rows", [])
            if len(rows) != desc["count"] or not (1 <= len(rows) <= sp.MAX_ROWS_PER_PAGE):
                errors.append(f"Row count violation in {fname}")
            kind, d = desc["kind"], desc["district"]
            if (kind, d, desc["page"]) != (page["kind"], page["district"], page["page"]) or d not in counts:
                errors.append(f"Wrong page identity in {fname}")
                continue
            counts[d][kind] += len(rows)
            for row in rows:
                key = row["doorId" if kind == "Doors" else "id"]
                if key in district:
                    errors.append(f"Duplicate city ID {key} in {fname}")
                if "districtId" in row and row["districtId"] != sp.DISTRICTS[d - 1]["id"]:
                    errors.append(f"{key} in wrong district page")
                district[key] = d
                if kind == "Lots":
                    counts[d]["Standing"] += row["kind"] in ("Modular", "Landmark")
                    counts[d]["Fronts"] += row["apertureKind"] == "OpenStorefront"
                elif kind == "Links":
                    counts[d]["Ground"] += row["kind"] in city_coverage.GROUND_LINK_KINDS
            rows_by_kind.setdefault(kind, []).extend(rows)

    _check_census(counts, errors)
    _check_modular_access(rows_by_kind, district, errors)
    if pages != {name for name in files if name.startswith("SJ_")}:
        errors.append("Unindexed SJ or missing layout pages")
    if set(rows_by_kind) != {"Lots", "Spaces", "Links", "Cover", "Doors", "Berths", "Connectives", "Stalls", "Scenes"}:
        errors.append("Missing or unexpected layout table")
    else:
        errors.extend(validate_pages(rows_by_kind, district, b_root, d_root))
        errors.extend(census_errors(rows_by_kind, district, b_root, d_root))
    return b_root, d_root, m_root, rows_by_kind


def _validate_lots_and_corridors(
    geo: geom.TerrainGeography,
    lots: List[Dict[str, Any]],
    spaces: List[Dict[str, Any]],
    doors: List[Dict[str, Any]],
    errors: List[str],
) -> None:
    standing_lots = [l for l in lots if l["kind"] in ("Modular", "Landmark")]
    for kind, records in (("Standing", standing_lots), ("Lots", lots), ("Spaces", spaces)):
        if len(records) != TOTALS[kind]:
            errors.append(f"Expected {TOTALS[kind]} {kind}, got {len(records)}")

    expected_by_d = {d["id"]: d["modular"] + d.get("additiveModular", 0) + d["landmarks"] for d in sp.DISTRICTS}
    expected_sf_by_d = {d["id"]: d["openStorefronts"] for d in sp.DISTRICTS}
    for d_id, exp_total in expected_by_d.items():
        d_lots = [l for l in standing_lots if l["districtId"] == d_id]
        if len(d_lots) != exp_total:
            errors.append(f"District {d_id} expected {exp_total} standing lots, got {len(d_lots)}")
        sf_lots = [l for l in d_lots if l.get("apertureKind") == "OpenStorefront"]
        if len(sf_lots) != expected_sf_by_d[d_id]:
            errors.append(f"District {d_id} expected {expected_sf_by_d[d_id]} openStorefronts, got {len(sf_lots)}")

    open_sf_ids: Set[str] = set()
    standing_polys: List[Tuple[str, List[Tuple[float, float]]]] = []
    non_axis_yaw = 0
    modular_count = 0

    for lot in standing_lots:
        center, yaw, fp = lot["centerCm"], lot["yawDeg"], lot["footprintCm"]
        if not (isinstance(yaw, int) and 0 <= yaw <= 359):
            errors.append(f"Lot {lot['id']} invalid yawDeg={yaw!r}")
        if lot["kind"] == "Modular":
            modular_count += 1
            if yaw % 90 != 0:
                non_axis_yaw += 1
        if lot.get("apertureKind") == "OpenStorefront":
            open_sf_ids.add(lot["id"])
            if lot.get("storefrontFrame") not in sp.STOREFRONT_FRAMES:
                errors.append(f"OpenStorefront {lot['id']} invalid storefrontFrame={lot.get('storefrontFrame')!r}")
        for sx, sy in geom.world_footprint_sample_points(center, yaw, fp):
            if not geo.is_dry_land(sx, sy, sp.COAST_LAND_MARGIN_CM, sp.CANAL_LAND_MARGIN_CM):
                errors.append(f"Wet standing lot {lot['id']} at ({sx},{sy})")
                break
        standing_polys.append((lot["id"], geom.world_footprint_corners(center, yaw, fp)))

    if modular_count > 0 and non_axis_yaw < int(modular_count * 0.9):
        errors.append(f"Too many cyclic 90-deg modular lots: non_axis={non_axis_yaw}/{modular_count}")

    for i in range(len(standing_polys)):
        id_a, poly_a = standing_polys[i]
        for j in range(i + 1, len(standing_polys)):
            id_b, poly_b = standing_polys[j]
            if geom.obb_overlap_sat(poly_a, poly_b):
                errors.append(f"OBB overlap between standing lots {id_a} and {id_b}")

    # Preserve the legacy per-building assignment invariant separately from public frontage.
    lots_by_corr: Dict[str, List[Tuple[float, float, float]]] = {}
    for lot in standing_lots:
        lid = lot.get("streetLinkId", "")
        if lid:
            hx = max(abs(pt[0]) for pt in lot["footprintCm"])
            lots_by_corr.setdefault(lid, []).append((float(lot["centerCm"][0]), float(lot["centerCm"][1]), float(hx)))
    corridors = [*sp.STREET_CORRIDOR_SPECS, *(
        dict(road, xy=[point[:2] for point in road["pointsCm"]])
        for road in (*sp.D1_SHIPYARD_ROADS, *sp.WHARF_ROADS)
    )]
    for corr in corridors:
        cid = corr["id"]
        total_len = geom.polyline_length(corr["xy"])
        pts = lots_by_corr.get(cid, [])
        if not pts:
            errors.append(f"Corridor {cid} has zero assigned buildings")
            continue
        spans = sorted(
            (max(0.0, geom.project_to_polyline(px, py, corr["xy"])[1] - hx),
             min(total_len, geom.project_to_polyline(px, py, corr["xy"])[1] + hx))
            for px, py, hx in pts
        )
        merged: List[List[float]] = []
        for s0, s1 in spans:
            if not merged or s0 > merged[-1][1]:
                merged.append([s0, s1])
            else:
                merged[-1][1] = max(merged[-1][1], s1)
        max_gap = max(merged[0][0], total_len - merged[-1][1])
        for (_, a1), (b0, _) in zip(merged, merged[1:]):
            max_gap = max(max_gap, b0 - a1)
        if max_gap > sp.MAX_ASSIGNED_LOT_GAP_CM:
            errors.append(f"Corridor {cid} max unbuilt gap {max_gap:.0f}cm exceeds {sp.MAX_ASSIGNED_LOT_GAP_CM}cm")

    # Enforce hard invariant: doorId never targets an OpenStorefront primary bay.
    if len(doors) != TOTALS["Doors"]:
        errors.append(f"Expected {TOTALS['Doors']} working doors, got {len(doors)}")
    for door in doors:
        bid = door.get("buildingId", "")
        if bid in open_sf_ids and (
            str(door.get("from", "")).startswith("PUB_") or str(door.get("to", "")).endswith("_Sp_01")
        ):
            errors.append(f"OpenStorefront primary bay targeted by door {door.get('doorId')}")

    # D1 uses 14-18 in addition to the original ten kits.
    for d in range(1, 7):
        d_id = sp.DISTRICTS[d - 1]["id"]
        designs = {l["design"] for l in lots if l["kind"] == "Modular" and l["districtId"] == d_id}
        kit_count = {2: 13, 3: 13, 4: 16, 6: 10 + len(sp.V0218C_D6_BUILDINGS)}.get(d, 10)
        expected = {f"SM_Kit_D{d}_{n:02d}" for n in range(1, kit_count + 1)}
        if d == 1:
            expected.update(f"SM_Kit_D1_{n}" for n in range(14, 19))
        if designs != expected:
            errors.append(f"District D{d} modular designs missing {sorted(expected - designs)}, "
                          f"unexpected {sorted(designs - expected)}")
    modular_ids = {l["id"] for l in lots if l["kind"] == "Modular"}
    placed_presets = {(s["purpose"], s["layout"]) for s in spaces if s["buildingId"] in modular_ids}
    expected_presets = {(p, l) for p in sp.ROOM_PURPOSES for l in sp.LAYOUT_LETTERS}
    if expected_presets - placed_presets:
        errors.append(f"Missing modular presets: {sorted(expected_presets - placed_presets)[:5]}")

    mod_lots = [l for l in lots if l["kind"] == "Modular"]
    for corr in corridors:
        cid = corr["id"]
        c_lots = [l for l in mod_lots if l.get("streetLinkId") == cid]
        c_lots.sort(key=lambda l: geom.project_to_polyline(l["centerCm"][0], l["centerCm"][1], corr["xy"])[1])
        for a, b in zip(c_lots, c_lots[1:]):
            if a["design"] == b["design"] and abs((a["yawDeg"] - b["yawDeg"] + 180) % 360 - 180) < 20:
                errors.append(f"Adjacent same-side same design {a['design']} on {cid}: {a['id']} & {b['id']}")


def _validate_waterfront_and_berths(
    geo: geom.TerrainGeography,
    lots: List[Dict[str, Any]],
    links: List[Dict[str, Any]],
    berths: List[Dict[str, Any]],
    errors: List[str],
) -> None:
    # Boat sheds strictly in D1/D2 at water level z in [-10, 35].
    boat_sheds = [l for l in lots if "BoatShed" in l.get("design", "")]
    for bs in boat_sheds:
        if bs["districtId"] not in ("D1_TwinFordWharves", "D2_CanalMarket"):
            errors.append(f"Inland boat shed {bs['id']} in {bs['districtId']}")
        bz = bs["centerCm"][2]
        if not (-10 <= bz <= 35):
            errors.append(f"Boat shed {bs['id']} zCm={bz} outside [-10, 35]")

    emitted_designs = {l.get("design", "") for l in links} | {l.get("design", "") for l in lots if l["kind"] == "OpenAir"}
    missing_art023 = [d for d in sp.ART023_REQUIRED_DESIGNS if d not in emitted_designs]
    if missing_art023:
        errors.append(f"Missing ART-023 designs ({len(missing_art023)}): {missing_art023[:5]}")

    ground_links = [l for l in links if l.get("kind") not in ("air", "hub", "canal")]
    if len(ground_links) != TOTALS["GroundLinks"]:
        errors.append(f"Expected {TOTALS['GroundLinks']} ground links, got {len(ground_links)}")

    hub_ids = {l["id"] for l in links if l.get("kind") == "hub"}
    expected_hubs = {h["id"] for h in sp.HUB_SPECS}
    if hub_ids != expected_hubs:
        errors.append(f"Hub set mismatch: missing={sorted(expected_hubs - hub_ids)}")

    if len(berths) < sp.MIN_BERTHS:
        errors.append(f"City Berths below minimum {sp.MIN_BERTHS}")
    if len(berths) != 84:
        errors.append(f"Expected 84 berths, got {len(berths)}")

    seen_ws: Set[str] = set()
    seen_designs: Set[str] = set()
    hull_by_cls = {c[0]: (c[3], c[4]) for c in sp.VESSEL_CLASS_QUOTAS}
    berth_polys: List[Tuple[str, List[Tuple[float, float]]]] = []
    for b in berths:
        bx, by, bz = b["centerCm"]
        seen_ws.add(b["waterSetting"])
        seen_designs.add(b["design"])
        if bz != 0:
            errors.append(f"Berth {b['id']} Z={bz} != 0")
        if not geo.is_in_water(bx, by):
            errors.append(f"Dry inland berth {b['id']} at ({bx},{by})")
        if bx >= geo.coast_x_cm(by):
            cname, dist, hw = geo.nearest_canal_info(bx, by)
            if dist < sp.CLEAR_CHANNEL_HALF_CM:
                errors.append(f"Berth {b['id']} encroaches on 400cm channel of {cname} ({dist:.1f}cm)")
            if dist > hw:
                errors.append(f"Berth {b['id']} outside canal {cname} ({dist:.1f}cm > {hw:.1f}cm)")
        cls_name = b["design"].split("_")[2]
        lh, bh = hull_by_cls[cls_name]
        fp = [[-lh, -bh], [lh, -bh], [lh, bh], [-lh, bh]]
        berth_polys.append((b["id"], geom.world_footprint_corners((bx, by, 0), b["yawDeg"], fp, pad_cm=20.0)))

    for i in range(len(berth_polys)):
        id_a, poly_a = berth_polys[i]
        for j in range(i + 1, len(berth_polys)):
            id_b, poly_b = berth_polys[j]
            if geom.obb_overlap_sat(poly_a, poly_b):
                errors.append(f"Berth hull overlap between {id_a} and {id_b}")

    if set(sp.WATER_SETTINGS) - seen_ws:
        errors.append(f"Missing waterSettings: {sorted(set(sp.WATER_SETTINGS) - seen_ws)}")
    if len(seen_designs) != 18:
        errors.append(f"Expected 18 unique vessel designs, got {len(seen_designs)}")


def _validate_connectives_stalls_scenes_cover(
    connectives: List[Dict[str, Any]],
    stalls: List[Dict[str, Any]],
    scenes: List[Dict[str, Any]],
    covers: List[Dict[str, Any]],
    m_root: Dict[str, Any],
    errors: List[str],
) -> None:
    expected_conn: Set[str] = set()
    for sub, cnt in sp.ART033_SUBFAMILIES:
        for i in range(1, cnt + 1):
            expected_conn.add(f"SM_Conn_{sub}_{i:02d}")
    placed_conn = {c["design"] for c in connectives}
    if not expected_conn <= placed_conn:
        errors.append(f"Missing ART-033 connective designs: {sorted(expected_conn - placed_conn)[:5]}")
    if placed_conn - expected_conn:
        errors.append(f"Unexpected ART-033 connective designs: {sorted(placed_conn - expected_conn)[:5]}")
    if len(connectives) != TOTALS["Connectives"]:
        errors.append(f"Expected {TOTALS['Connectives']} connectives, got {len(connectives)}")
    seen_centers: Dict[Tuple[int, int, int], str] = {}
    for c in connectives:
        if c["subfamily"] in ("Paifang", "MarketArcade", "OverheadSpan") and c.get("headroomClearCm", 0) < 260:
            errors.append(f"Connective {c['id']} headroomClearCm={c.get('headroomClearCm')} < 260")
        center_key = (int(c["centerCm"][0]), int(c["centerCm"][1]), int(c["centerCm"][2]))
        if center_key in seen_centers:
            errors.append(
                f"Duplicate connective centerCm {list(center_key)} shared by {seen_centers[center_key]} and {c['design']}"
            )
        else:
            seen_centers[center_key] = c["design"]

    if len(stalls) != 290:
        errors.append(f"Expected 290 stalls, got {len(stalls)}")
    stall_by_d = {d["id"]: d["stalls"] for d in sp.DISTRICTS}
    for d_id, exp in stall_by_d.items():
        got = sum(1 for s in stalls if s["districtId"] == d_id)
        if got != exp:
            errors.append(f"District {d_id} expected {exp} stalls, got {got}")
    for s in stalls:
        if s.get("walkLaneClearCm", 0) < 200:
            errors.append(f"Stall {s['id']} walkLaneClearCm={s.get('walkLaneClearCm')} < 200")
    if sum(1 for s in stalls if s.get("steamSource")) < 24:
        errors.append("Expected >= 24 hawker steamSource stalls")

    if len(scenes) != 250:
        errors.append(f"Expected 250 scenes, got {len(scenes)}")

    if len(covers) != TOTALS["Cover"] or not (1 <= len(covers) <= sp.MAX_COVER_BOXES):
        errors.append(f"Expected {TOTALS['Cover']} cover boxes (<= {sp.MAX_COVER_BOXES}), got {len(covers)}")
    cell_counts = [0] * (sp.SHELTER_COLS * sp.SHELTER_ROWS)
    for cov in covers:
        if cov.get("ownerId") == "LM_HarborShrine_Sp_BeaconDeck" or "BeaconDeck" in cov.get("id", ""):
            errors.append(f"BeaconDeck must not be sheltered: {cov.get('id')}")
        b = cov["boxCm"]
        if b[5] > 6000:
            errors.append(f"Cover {cov['id']} roofZ {b[5]} > 6000")
        c0 = max(0, min(sp.SHELTER_COLS - 1, (b[0] - sp.SHELTER_MIN_X) // sp.SHELTER_CELL_CM))
        c1 = max(0, min(sp.SHELTER_COLS - 1, (b[3] - sp.SHELTER_MIN_X) // sp.SHELTER_CELL_CM))
        r0 = max(0, min(sp.SHELTER_ROWS - 1, (b[1] - sp.SHELTER_MIN_Y) // sp.SHELTER_CELL_CM))
        r1 = max(0, min(sp.SHELTER_ROWS - 1, (b[4] - sp.SHELTER_MIN_Y) // sp.SHELTER_CELL_CM))
        for rr in range(r0, r1 + 1):
            for cc in range(c0, c1 + 1):
                idx = rr * sp.SHELTER_COLS + cc
                cell_counts[idx] += 1
                if cell_counts[idx] > sp.MAX_COVER_PER_CELL:
                    errors.append(f"Shelter cell ({cc},{rr}) exceeds {sp.MAX_COVER_PER_CELL} candidates")

    if m_root.get("schemaVersion") != 1:
        errors.append("ShuangjinMotion.json schemaVersion must be 1")
    if abs(sum(m_root.get("waveWeights", [])) - 1.0) > 1e-6:
        errors.append("ShuangjinMotion.json waveWeights must sum to 1.0")


def validate_layout_files(files: Dict[str, bytes], repo_root: Optional[Path] = None) -> List[str]:
    """Validate all v0.2.2 SJ022 v3 schema, organic layout, and geographic invariants."""
    errors: List[str] = []
    geo = geom.load_geography(repo_root)
    _, _, m_root, rows_by_kind = _validate_root_and_pages(files, errors)

    lots = rows_by_kind.get("Lots", [])
    spaces = rows_by_kind.get("Spaces", [])
    covers = rows_by_kind.get("Cover", [])
    links = rows_by_kind.get("Links", [])
    berths = rows_by_kind.get("Berths", [])
    scenes = rows_by_kind.get("Scenes", [])
    doors = rows_by_kind.get("Doors", [])
    connectives = rows_by_kind.get("Connectives", [])
    stalls = rows_by_kind.get("Stalls", [])

    _validate_lots_and_corridors(geo, lots, spaces, doors, errors)
    # Engineering clearance and visual acceptance are separate. Always expose the latter.
    for d in sp.DISTRICTS:
        district = d["id"]
        district_links = [r for r in links if r["ownerId"] == district.split("_")[0]]
        for road in district_links:
            if road["kind"] in city_coverage.GROUND_LINK_KINDS and len(road.get("pointsCm", [])) < 2:
                errors.append(f"Missing coverage path for {road['id']}")
        _, findings = city_coverage.corridor_gaps([r for r in lots if r["districtId"] == district], district_links)
        for g in findings:
            print(f"VISUAL_REVIEW_REQUIRED {g['linkId']} {g['gapCm']} cm at {g['midpointCm']}")
        if district == "D3_GuildCustoms" and findings:
            for g in findings:
                errors.append(f"D3 corridor gap >= 15 m on {g['linkId']}: {g['gapCm']} cm at {g['midpointCm']}")
    _validate_waterfront_and_berths(geo, lots, links, berths, errors)
    _validate_connectives_stalls_scenes_cover(connectives, stalls, scenes, covers, m_root, errors)
    return errors
