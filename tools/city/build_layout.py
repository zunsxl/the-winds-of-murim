#!/usr/bin/env python3
"""Deterministic v0.2.2 (SJ022 v3) Shuangjin Proper city layout compiler and validator (ARCH-001).

Generates and validates bounded schemaVersion 3 indexed city data under Content/Data/:
  - ShuangjinBuildings.json (v3 index -> Lots, Spaces, Cover, Links, Berths, Scenes, Connectives, Stalls)
  - ShuangjinDoors.json     (v3 index -> working Doors only, excluding OpenStorefront primary bays)
  - ShuangjinMotion.json    (v1 motion parameters)
  - SJ_<kind>_D<1..6>_<NN>.json (<= 65536 bytes each, SHA-256 indexed)

Usage:
  python3 tools/city/build_layout.py --check
  python3 tools/city/build_layout.py --write
  python3 tools/city/build_layout.py --check-sources
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

import shuangjin_v3_geom as geom
import shuangjin_v3_specs as sp
from shuangjin_v3_specs import (  # noqa: F401 - re-exported for callers/tests
    ART023_REQUIRED_DESIGNS,
    ART033_SUBFAMILIES,
    CANAL_LAND_MARGIN_CM,
    CLEAR_CHANNEL_HALF_CM,
    COAST_LAND_MARGIN_CM,
    DISTRICTS,
    DOOR_VARIANT_NAMES,
    DOOR_VARIANTS,
    HUB_SPECS,
    LANDMARK_SPECS,
    LAYOUT_LETTERS,
    MAX_CORRIDOR_GAP_CM,
    MAX_COVER_BOXES,
    MAX_COVER_PER_CELL,
    MAX_FILE_BYTES,
    MAX_ROWS_PER_PAGE,
    MAX_TOTAL_PAGES,
    MOTION_CONFIG,
    REVISION,
    ROOM_PURPOSES,
    SCENE_ACTIVITIES,
    SCENE_VARIANTS,
    SEED,
    SHELTER_CELL_CM,
    SHELTER_COLS,
    SHELTER_MAX_X,
    SHELTER_MAX_Y,
    SHELTER_MIN_X,
    SHELTER_MIN_Y,
    SHELTER_ROWS,
    STOREFRONT_FRAMES,
    STREET_CORRIDOR_SPECS,
    TYPOLOGY_BY_DESIGN_INDEX,
    VESSEL_CLASS_QUOTAS,
    WATER_SETTINGS,
)
from shuangjin_v3_geom import check_source_ledger, load_geography
from shuangjin_v3_validate import validate_layout_files


def _nearest_district_corridor(cx: float, cy: float, d_num: int) -> str:
    best_id, best_d = "", 1e12
    for corr in sp.STREET_CORRIDOR_SPECS:
        if corr["district"] != d_num:
            continue
        dist, _, _, _ = geom.project_to_polyline(cx, cy, corr["xy"])
        if dist < best_d:
            best_d, best_id = dist, corr["id"]
    return best_id


def _lot_slot_valid(
    geo: geom.TerrainGeography,
    center: Sequence[int],
    yaw_deg: int,
    fp: Sequence[Sequence[int]],
    occupied_polys: Sequence[List[Tuple[float, float]]],
    pad_cm: float = 10.0,
) -> bool:
    for sx, sy in geom.world_footprint_sample_points(center, yaw_deg, fp):
        if not geo.is_dry_land(sx, sy, sp.COAST_LAND_MARGIN_CM, sp.CANAL_LAND_MARGIN_CM):
            return False
        for corr in sp.STREET_CORRIDOR_SPECS:
            d, _, _, _ = geom.project_to_polyline(float(sx), float(sy), corr["xy"])
            if d < corr["widthCm"] * 0.5 - 2.0:
                return False
    cand_poly = geom.world_footprint_corners(center, yaw_deg, fp, pad_cm=pad_cm)
    for occ in occupied_polys:
        if geom.obb_overlap_sat(cand_poly, occ):
            return False
    return True


def _emit_landmarks(
    geo: geom.TerrainGeography,
    occupied_polys: List[List[Tuple[float, float]]],
    lots_by_d: Dict[int, List[Dict[str, Any]]],
    spaces_by_d: Dict[int, List[Dict[str, Any]]],
    cover_by_d: Dict[int, List[Dict[str, Any]]],
    links_by_d: Dict[int, List[Dict[str, Any]]],
    doors_by_d: Dict[int, List[Dict[str, Any]]],
) -> None:
    for lm in sp.LANDMARK_SPECS:
        d_num = lm["district"]
        d_id = sp.DISTRICTS[d_num - 1]["id"]
        cx, cy, cz = lm["center"]
        hx, hy = lm["half"]
        yaw = int(lm["yaw"]) % 360
        fp = [[-hx, -hy], [hx, -hy], [hx, hy], [-hx, hy]]
        occupied_polys.append(geom.world_footprint_corners((cx, cy, cz), yaw, fp, pad_cm=10.0))

        lots_by_d[d_num].append(
            {
                "id": lm["id"],
                "kind": "Landmark",
                "districtId": d_id,
                "design": lm["design"],
                "typology": "Landmark",
                "centerCm": [cx, cy, cz],
                "yawDeg": yaw,
                "footprintCm": fp,
                "apertureKind": "WorkingDoor",
                "storefrontFrame": None,
                "streetLinkId": _nearest_district_corridor(cx, cy, d_num),
                "use": lm["use"],
                "means": "Civic",
                "upkeep": "Maintained",
                "windowLitMask": 0x3F,
                "detailId": f"DTL_{lm['id']}",
            }
        )

        prev_space_id = f"PUB_D{d_num}_Junction_01"
        has_stairs = len(lm["spaces"]) > 1
        for s_idx, (sname, purpose, floor, anchor, clear_sz) in enumerate(lm["spaces"]):
            sid = f"{lm['id']}_Sp_{sname}"
            spaces_by_d[d_num].append(
                {
                    "id": sid,
                    "buildingId": lm["id"],
                    "floor": floor,
                    "purpose": purpose,
                    "layout": f"LM_{sname}",
                    "anchorCm": list(anchor),
                    "yawDeg": 0,
                    "clearBoxCm": [
                        anchor[0] - clear_sz[0] // 2,
                        anchor[1] - clear_sz[1] // 2,
                        anchor[2],
                        anchor[0] + clear_sz[0] // 2,
                        anchor[1] + clear_sz[1] // 2,
                        anchor[2] + clear_sz[2],
                    ],
                    "hasOpenFrontCounter": False,
                    "stairLinkId": f"{lm['id']}_Stair_01" if has_stairs else "None",
                    "detailId": f"DTL_{sid}",
                }
            )
            if sname != "BeaconDeck":
                box = geom.world_box_from_local(
                    (cx, cy, cz), yaw, clear_sz[0] // 2 + 80, clear_sz[1] // 2 + 80,
                    anchor[2], min(anchor[2] + clear_sz[2] + 40, 5900 - cz),
                )
                cover_by_d[d_num].append({"id": f"COV_{sid}", "ownerId": lm["id"], "boxCm": box, "kind": "Room"})
            if s_idx == 0:
                door_pos = geom.local_to_world((cx, cy, cz), yaw, (0, -hy, 0))
                doors_by_d[d_num].append(
                    {
                        "doorId": f"{lm['id']}_Door_01",
                        "buildingId": lm["id"],
                        "from": prev_space_id,
                        "to": sid,
                        "variant": "DoubleHinged" if d_num != 3 else "CourtyardGate",
                        "locationCm": door_pos,
                        "yawDeg": yaw,
                        "hingeSign": 1,
                        "initialState": "Closed",
                    }
                )
            elif s_idx == 1:
                door_pos = geom.local_to_world((cx, cy, cz), yaw, (0, -200, anchor[2]))
                doors_by_d[d_num].append(
                    {
                        "doorId": f"{lm['id']}_Door_02",
                        "buildingId": lm["id"],
                        "from": prev_space_id,
                        "to": sid,
                        "variant": "SlidingLattice",
                        "locationCm": door_pos,
                        "yawDeg": yaw,
                        "hingeSign": -1,
                        "initialState": "Closed",
                    }
                )
            prev_space_id = sid

        air_start = geom.local_to_world((cx, cy, cz), yaw, (0, -hy - 120, 220))
        links_by_d[d_num].append(
            {
                "id": f"LNK_Air_{lm['id']}",
                "kind": "air",
                "pointsCm": [air_start, [air_start[0], air_start[1], sp.OVERHEAD_LANE_Z_CM]],
                "widthCm": 120,
                "heightCm": 120,
                "from": f"{lm['id']}_Sp_{lm['spaces'][0][0]}",
                "to": f"AIR_D{d_num}_Overhead",
                "design": "None",
                "ownerId": lm["id"],
            }
        )


def _sample_corridor_slot(
    corr: Dict[str, Any], s_cm: float, side: int, hx: int, hy: int, setback_cm: int = 40
) -> Tuple[int, int, int, int]:
    px, py, tx, ty = geom.sample_polyline_at(corr["xy"], s_cm)
    nx, ny = -ty * side, tx * side
    offset = corr["widthCm"] * 0.5 + hy + setback_cm
    cx = int(round(px + nx * offset))
    cy = int(round(py + ny * offset))
    yaw = int(round(math.degrees(math.atan2(-nx, ny)))) % 360
    if yaw % 90 == 0:
        yaw = (yaw + 2) % 360
    cz = geom.terrain_elevation_cm(cx, cy, corr["district"])
    return cx, cy, cz, yaw


def _try_place_on_corridor(
    geo: geom.TerrainGeography,
    corr: Dict[str, Any],
    s_cm: float,
    preferred_side: int,
    design_candidates: Sequence[int],
    occupied_polys: List[List[Tuple[float, float]]],
) -> Optional[Tuple[int, int, int, int, int, List[List[int]], int]]:
    sides = [preferred_side] + [sd for sd in corr["sides"] if sd != preferred_side]
    for sd in sides:
        for d_idx in design_candidates:
            hx, hy = sp.TYPOLOGY_BY_DESIGN_INDEX[d_idx]["half"]
            fp = [[-hx, -hy], [hx, -hy], [hx, hy], [-hx, hy]]
            for setback in (45, 95, 145):
                cx, cy, cz, yaw = _sample_corridor_slot(corr, s_cm, sd, hx, hy, setback_cm=setback)
                if _lot_slot_valid(geo, (cx, cy, cz), yaw, fp, occupied_polys, pad_cm=10.0):
                    return cx, cy, cz, yaw, d_idx, fp, sd
    return None


def _emit_modular_district(
    geo: geom.TerrainGeography,
    d_info: Dict[str, Any],
    occupied_polys: List[List[Tuple[float, float]]],
    preset_cursor: List[int],
    lots_by_d: Dict[int, List[Dict[str, Any]]],
    spaces_by_d: Dict[int, List[Dict[str, Any]]],
    cover_by_d: Dict[int, List[Dict[str, Any]]],
    links_by_d: Dict[int, List[Dict[str, Any]]],
    doors_by_d: Dict[int, List[Dict[str, Any]]],
) -> Tuple[int, List[Dict[str, Any]]]:
    d_num, d_id, target = d_info["num"], d_info["id"], d_info["modular"]
    corrs = [c for c in sp.STREET_CORRIDOR_SPECS if c["district"] == d_num]
    corr_lens = {c["id"]: geom.polyline_length(c["xy"]) for c in corrs}
    means_tiers = ("Modest", "Working", "Prosperous", "Merchant")
    upkeep_tiers = ("Weathered", "LivedIn", "Maintained", "Refurbished")
    party_gap = 25 if d_num in (1, 2, 4) else 55

    placed_specs: List[Dict[str, Any]] = []
    last_design_side: Dict[Tuple[str, int], int] = {}
    used_designs: set[int] = set()
    slot_seq = 0

    def _next_design_order(corr_id: str, sd: int, s_cm: float, allow_repeat: bool = False) -> List[int]:
        missing = [i for i in range(1, 11) if i not in used_designs]
        neighbors = [
            sp_item for sp_item in placed_specs
            if sp_item["corr"]["id"] == corr_id and sp_item["side"] == sd
        ]
        avoid: set[int] = set()
        left_nb = max((sp_item for sp_item in neighbors if sp_item["s"] < s_cm), key=lambda x: x["s"], default=None)
        right_nb = min((sp_item for sp_item in neighbors if sp_item["s"] > s_cm), key=lambda x: x["s"], default=None)
        if left_nb is not None:
            avoid.add(left_nb["d_idx"])
        if right_nb is not None:
            avoid.add(right_nb["d_idx"])
        base = [(slot_seq + k) % 10 + 1 for k in range(10)]
        ordered = missing + [x for x in base if x not in missing]
        filtered = [x for x in ordered if x not in avoid]
        return filtered + ([x for x in ordered if x in avoid] if allow_repeat else [])

    # Phase 1: Anchor every corridor at <= 2200 cm spacing so max unbuilt gap <= 3500 cm.
    anchors: List[Tuple[Dict[str, Any], float, int, int]] = []
    for corr in corrs:
        clen = corr_lens[corr["id"]]
        n_anchors = max(2, math.ceil(clen / 2200.0))
        step = (clen - 1200.0) / max(1, n_anchors - 1) if n_anchors > 1 else 0.0
        for ai in range(n_anchors):
            if len(placed_specs) >= target:
                break
            s_cm = 600.0 + ai * step
            pref_side = corr["sides"][ai % len(corr["sides"])]
            cands = _next_design_order(corr["id"], pref_side, s_cm)
            hit = _try_place_on_corridor(geo, corr, s_cm, pref_side, cands, occupied_polys)
            if hit is None:
                continue
            cx, cy, cz, yaw, d_idx, fp, used_sd = hit
            slot_seq += 1
            used_designs.add(d_idx)
            occupied_polys.append(geom.world_footprint_corners((cx, cy, cz), yaw, fp, pad_cm=10.0))
            spec = {"corr": corr, "s": s_cm, "side": used_sd, "cx": cx, "cy": cy, "cz": cz, "yaw": yaw, "d_idx": d_idx, "fp": fp}
            placed_specs.append(spec)
            anchors.append((corr, s_cm, used_sd, sp.TYPOLOGY_BY_DESIGN_INDEX[d_idx]["half"][0]))

    # Phase 2: Grow continuous party-wall shophouse clusters adjacent to anchors.
    for corr, s_anchor, sd, hx_a in anchors:
        if len(placed_specs) >= target:
            break
        for direction in (1, -1):
            if len(placed_specs) >= target:
                break
            s_approx = s_anchor + direction * (hx_a + 320)
            cands = _next_design_order(corr["id"], sd, s_approx)
            for d_idx in cands:
                hx_b, hy_b = sp.TYPOLOGY_BY_DESIGN_INDEX[d_idx]["half"]
                s_cand = s_anchor + direction * (hx_a + hx_b + party_gap)
                if not (450.0 <= s_cand <= corr_lens[corr["id"]] - 450.0):
                    continue
                cx, cy, cz, yaw = _sample_corridor_slot(corr, s_cand, sd, hx_b, hy_b)
                fp = [[-hx_b, -hy_b], [hx_b, -hy_b], [hx_b, hy_b], [-hx_b, hy_b]]
                if _lot_slot_valid(geo, (cx, cy, cz), yaw, fp, occupied_polys, pad_cm=10.0):
                    slot_seq += 1
                    used_designs.add(d_idx)
                    occupied_polys.append(geom.world_footprint_corners((cx, cy, cz), yaw, fp, pad_cm=10.0))
                    placed_specs.append({"corr": corr, "s": s_cand, "side": sd, "cx": cx, "cy": cy, "cz": cz, "yaw": yaw, "d_idx": d_idx, "fp": fp})
                    break

    # Phase 3: Fine corridor sweep until exact district modular quota is reached.
    sweep_round = 0
    while len(placed_specs) < target and sweep_round < 6:
        step_cm = 420.0 if sweep_round == 0 else 220.0
        for corr in corrs:
            clen = corr_lens[corr["id"]]
            s_cm = 450.0 + sweep_round * 110.0
            while s_cm <= clen - 450.0 and len(placed_specs) < target:
                for sd in corr["sides"]:
                    if len(placed_specs) >= target:
                        break
                    cands = _next_design_order(corr["id"], sd, s_cm, allow_repeat=(sweep_round >= 4))
                    hit = _try_place_on_corridor(geo, corr, s_cm, sd, cands, occupied_polys)
                    if hit is not None:
                        cx, cy, cz, yaw, d_idx, fp, used_sd = hit
                        slot_seq += 1
                        used_designs.add(d_idx)
                        occupied_polys.append(geom.world_footprint_corners((cx, cy, cz), yaw, fp, pad_cm=10.0))
                        placed_specs.append({"corr": corr, "s": s_cm, "side": used_sd, "cx": cx, "cy": cy, "cz": cz, "yaw": yaw, "d_idx": d_idx, "fp": fp})
                s_cm += step_cm
        sweep_round += 1

    if len(placed_specs) != target:
        raise RuntimeError(f"District D{d_num} placed {len(placed_specs)}/{target} modular buildings")

    # Select exact openStorefronts quota, preferring commercial typologies & street frontage.
    placed_specs.sort(key=lambda sp_item: (sp_item["corr"]["id"], sp_item["s"], sp_item["side"]))
    sf_quota = d_info["openStorefronts"]
    sf_order = sorted(
        range(len(placed_specs)),
        key=lambda idx: (
            0 if placed_specs[idx]["d_idx"] in (3, 4, 5, 6, 7) else 1,
            0 if placed_specs[idx]["corr"]["kind"] in ("quay", "street") else 1,
            idx,
        ),
    )
    sf_indices = set(sf_order[:sf_quota])

    district_lots: List[Dict[str, Any]] = []
    mod_rooms = 0
    last_preset_side: Dict[Tuple[str, int], Tuple[int, int]] = {}
    for idx, ps in enumerate(placed_specs):
        b_idx = idx + 1
        bid = f"BLD_D{d_num}_{b_idx:03d}"
        d_idx = ps["d_idx"]
        t_info = sp.TYPOLOGY_BY_DESIGN_INDEX[d_idx]
        hx, hy = t_info["half"]
        cx, cy, cz, yaw = ps["cx"], ps["cy"], ps["cz"], ps["yaw"]
        is_sf = idx in sf_indices
        use_list = d_info["commercialUses"] if is_sf else d_info["uses"]
        use_name = use_list[(idx + geom.digest_int(bid, 3)) % len(use_list)]
        lot = {
            "id": bid,
            "kind": "Modular",
            "districtId": d_id,
            "design": f"SM_Kit_D{d_num}_{d_idx:02d}",
            "typology": t_info["typology"],
            "centerCm": [cx, cy, cz],
            "yawDeg": yaw,
            "footprintCm": ps["fp"],
            "apertureKind": "OpenStorefront" if is_sf else "WorkingDoor",
            "storefrontFrame": sp.STOREFRONT_FRAMES[idx % 2] if is_sf else None,
            "streetLinkId": ps["corr"]["id"],
            "use": use_name,
            "means": means_tiers[geom.digest_int(bid + ":m", len(means_tiers))],
            "upkeep": upkeep_tiers[geom.digest_int(bid + ":u", len(upkeep_tiers))],
            "windowLitMask": 1 + geom.digest_int(bid + ":lit", 63),
            "detailId": f"DTL_{bid}",
        }
        lots_by_d[d_num].append(lot)
        district_lots.append(lot)

        p0_idx = (preset_cursor[0] // 4) % len(sp.ROOM_PURPOSES)
        l0_idx = preset_cursor[0] % 4
        if last_preset_side.get((ps["corr"]["id"], ps["side"])) == (p0_idx, l0_idx):
            l0_idx = (l0_idx + 1) % 4
        last_preset_side[(ps["corr"]["id"], ps["side"])] = (p0_idx, l0_idx)
        preset_cursor[0] += 1

        clear_w = max(240, hx * 2 - 80)
        clear_d = max(240, hy * 2 - 80)
        floors = t_info["floors"]
        stair_id = f"{bid}_Stair_01" if floors >= 2 else "None"
        for fl in range(floors):
            sp_id = f"{bid}_Sp_{fl + 1:02d}"
            p_i = (p0_idx + fl * (1 + (b_idx % 5))) % len(sp.ROOM_PURPOSES)
            l_i = (l0_idx + fl) % 4
            z0 = fl * 360
            spaces_by_d[d_num].append(
                {
                    "id": sp_id,
                    "buildingId": bid,
                    "floor": fl,
                    "purpose": sp.ROOM_PURPOSES[p_i],
                    "layout": sp.LAYOUT_LETTERS[l_i],
                    "anchorCm": [0, 0, z0],
                    "yawDeg": 0,
                    "clearBoxCm": [-clear_w // 2, -clear_d // 2, z0, clear_w // 2, clear_d // 2, z0 + 340],
                    "hasOpenFrontCounter": bool(is_sf and fl == 0),
                    "stairLinkId": stair_id,
                    "detailId": f"DTL_{sp_id}",
                }
            )
            mod_rooms += 1

        roof_z = min(t_info["height"], 5900 - cz)
        cover_by_d[d_num].append(
            {
                "id": f"COV_{bid}",
                "ownerId": bid,
                "boxCm": geom.world_box_from_local((cx, cy, cz), yaw, hx, hy, 0, roof_z),
                "kind": "Room",
            }
        )

        door_var = sp.DOOR_VARIANT_NAMES[(idx + d_num) % len(sp.DOOR_VARIANT_NAMES)]
        if not is_sf:
            door_pos = geom.local_to_world((cx, cy, cz), yaw, (0, -hy, 0))
            doors_by_d[d_num].append(
                {
                    "doorId": f"{bid}_Door_01",
                    "buildingId": bid,
                    "from": f"PUB_D{d_num}_Junction_01",
                    "to": f"{bid}_Sp_01",
                    "variant": door_var,
                    "locationCm": door_pos,
                    "yawDeg": yaw,
                    "hingeSign": 1 if (b_idx % 2 == 0) else -1,
                    "initialState": "Closed",
                }
            )
        elif floors >= 2:
            # Upper-floor interior working door only; never targets OpenStorefront primary bay.
            door_pos = geom.local_to_world((cx, cy, cz), yaw, (0, 140, 360))
            doors_by_d[d_num].append(
                {
                    "doorId": f"{bid}_UpperDoor_01",
                    "buildingId": bid,
                    "from": f"{bid}_Sp_01",
                    "to": f"{bid}_Sp_02",
                    "variant": "SlidingLattice",
                    "locationCm": door_pos,
                    "yawDeg": yaw,
                    "hingeSign": 1,
                    "initialState": "Closed",
                }
            )

        air_exit = geom.local_to_world((cx, cy, cz), yaw, (0, -hy - 100, min(520, roof_z - 20)))
        links_by_d[d_num].append(
            {
                "id": f"LNK_Air_{bid}",
                "kind": "air",
                "pointsCm": [air_exit, [air_exit[0], air_exit[1], sp.OVERHEAD_LANE_Z_CM]],
                "widthCm": 100,
                "heightCm": 100,
                "from": f"{bid}_Sp_{floors:02d}",
                "to": f"AIR_D{d_num}_Overhead",
                "design": "None",
                "ownerId": bid,
            }
        )

    return mod_rooms, district_lots


def _emit_waterfront_hubs_and_boatsheds(
    geo: geom.TerrainGeography,
    lots_by_d: Dict[int, List[Dict[str, Any]]],
    cover_by_d: Dict[int, List[Dict[str, Any]]],
    links_by_d: Dict[int, List[Dict[str, Any]]],
) -> None:
    for corr in sp.STREET_CORRIDOR_SPECS:
        d_num = corr["district"]
        pts = [[px, py, geom.terrain_elevation_cm(px, py, d_num)] for px, py in corr["xy"]]
        links_by_d[d_num].append(
            {
                "id": corr["id"],
                "kind": corr["kind"],
                "pointsCm": pts,
                "widthCm": corr["widthCm"],
                "heightCm": corr["headroomMinCm"],
                "headroomMinCm": corr["headroomMinCm"],
                "gradePct": corr["gradePct"],
                "from": f"PUB_D{d_num}_Junction_01",
                "to": f"PUB_D{d_num}_Junction_02",
                "design": "None",
                "ownerId": f"D{d_num}",
            }
        )

    for hub in sp.HUB_SPECS:
        d_num = hub["district"]
        cx, cy = hub["center"]
        hx, hy = hub["half"]
        cz = geom.terrain_elevation_cm(cx, cy, d_num)
        links_by_d[d_num].append(
            {
                "id": hub["id"],
                "kind": "hub",
                "name": hub["name"],
                "linkId": hub["link"],
                "centerCm": [cx, cy, cz],
                "halfCm": [hx, hy],
                "pointsCm": [[cx - hx, cy - hy, cz], [cx + hx, cy - hy, cz], [cx + hx, cy + hy, cz], [cx - hx, cy + hy, cz]],
                "widthCm": hx * 2,
                "heightCm": 400,
                "from": hub["link"],
                "to": hub["id"],
                "design": "None",
                "ownerId": f"D{d_num}",
            }
        )

    for d_info in sp.DISTRICTS:
        d_num = d_info["num"]
        mid_x = (d_info["minX"] + d_info["maxX"]) // 2
        mid_y = (d_info["minY"] + d_info["maxY"]) // 2
        links_by_d[d_num].append(
            {
                "id": f"LNK_D{d_num}_OverheadToHome",
                "kind": "air",
                "pointsCm": [[mid_x, mid_y, sp.OVERHEAD_LANE_Z_CM], [sp.HOME_POSE_CM[0], sp.HOME_POSE_CM[1], sp.OVERHEAD_LANE_Z_CM], list(sp.HOME_POSE_CM)],
                "widthCm": 240,
                "heightCm": 240,
                "from": f"AIR_D{d_num}_Overhead",
                "to": "AIR_Home_Pose",
                "design": "None",
                "ownerId": f"D{d_num}",
            }
        )

    for cname, cdata in geo.canals.items():
        pts = [[int(round(px)), int(round(py)), 0] for px, py in cdata["pointsCm"]]
        d_num = 2 if cname == "Cross" else 1
        links_by_d[d_num].append(
            {
                "id": f"LNK_Canal_{cname}",
                "kind": "canal",
                "pointsCm": pts,
                "widthCm": int(round(cdata["halfWidthCm"] * 2.0)),
                "heightCm": 420,
                "from": f"CANAL_{cname}_Start",
                "to": f"CANAL_{cname}_End",
                "design": "None",
                "ownerId": f"D{d_num}",
            }
        )

    # 22 non-BoatShed ART-023 waterfront infrastructure designs.
    bridges = [
        ("SM_Port_StoneArch_01", 2, "North", 0.62, "BridgeNorthWest", "bridge", 440, 380, 40),
        ("SM_Port_StoneArch_02", 2, "North", 0.85, "BridgeNorthEast", "bridge", 440, 380, 40),
        ("SM_Port_StoneArch_03", 2, "Cross", 0.45, "BridgeCrossMid", "bridge", 440, 380, 40),
        ("SM_Port_StoneArch_04", 2, "South", 0.35, "BridgeSouthEast", "bridge", 440, 380, 40),
        ("SM_Port_TimberBridge_01", 1, "North", 0.30, "TimberNorthMouth", "bridge", 360, 360, 30),
        ("SM_Port_TimberBridge_02", 1, "South", 0.72, "TimberSouthMouth", "bridge", 360, 360, 30),
        ("SM_Port_TimberBridge_03", 2, "Cross", 0.78, "TimberCrossSouth", "bridge", 360, 360, 30),
    ]
    for design, d_num, cname, frac, tag, lkind, w_cm, h_cm, z_off in bridges:
        cx, cy, tx, ty = geo.sample_canal_point(cname, frac)
        nx, ny = -ty, tx
        hw = geo.canals[cname]["halfWidthCm"] + 250.0
        zb = geom.terrain_elevation_cm(cx, cy, d_num)
        links_by_d[d_num].append(
            {
                "id": f"LNK_Port_{tag}",
                "kind": lkind,
                "pointsCm": [[int(round(cx - nx * hw)), int(round(cy - ny * hw)), zb + z_off], [int(round(cx + nx * hw)), int(round(cy + ny * hw)), zb + z_off]],
                "widthCm": w_cm,
                "heightCm": h_cm,
                "from": f"PUB_D{d_num}_Junction_01",
                "to": f"PUB_D{d_num}_Junction_02",
                "design": design,
                "ownerId": f"D{d_num}",
            }
        )

    for idx, py in enumerate((-22500, -14200, -1600, 11800), start=1):
        cx = int(round(geo.coast_x_cm(py)))
        links_by_d[1].append(
            {
                "id": f"LNK_Port_FreightPier_{idx:02d}",
                "kind": "landing",
                "pointsCm": [[cx + 120, py, 180], [cx - 2400, py, 160]],
                "widthCm": 520,
                "heightCm": 380,
                "from": "PUB_D1_Junction_01",
                "to": f"PUB_D1_PierTip_{idx:02d}",
                "design": f"SM_Port_FreightPier_{idx:02d}",
                "ownerId": "D1",
            }
        )

    for idx, (d_num, y0, x_off, l_dx, z0) in enumerate(((1, -18200, 100, -600, 180), (1, 3200, 100, -600, 180), (2, -5450, 0, 0, 260), (6, 20400, 120, -700, 200)), start=1):
        x0 = -5200 if d_num == 2 else int(round(geo.coast_x_cm(y0))) + x_off
        x1 = -5200 if d_num == 2 else int(round(geo.coast_x_cm(y0))) + l_dx
        y1 = -6100 if d_num == 2 else y0
        links_by_d[d_num].append(
            {
                "id": f"LNK_Port_Landing_{idx:02d}",
                "kind": "landing",
                "pointsCm": [[x0, y0, z0], [x1, y1, 80]],
                "widthCm": 340,
                "heightCm": 360,
                "from": f"PUB_D{d_num}_Junction_01",
                "to": f"PUB_D{d_num}_Landing_{idx:02d}",
                "design": f"SM_Port_Landing_{idx:02d}",
                "ownerId": f"D{d_num}",
            }
        )

    embankments = [
        (1, int(round(geo.coast_x_cm(-24000))) + 150, -24000, int(round(geo.coast_x_cm(-10000))) + 150, -10000, 190),
        (1, int(round(geo.coast_x_cm(-3500))) + 150, -3500, int(round(geo.coast_x_cm(5000))) + 150, 5000, 190),
        (2, -7400, -5500, 2600, -5500, 280),
        (2, -7400, 8100, 1600, 8100, 290),
    ]
    for idx, (d_num, x0, y0, x1, y1, z0) in enumerate(embankments, start=1):
        links_by_d[d_num].append(
            {
                "id": f"LNK_Port_Embankment_{idx:02d}",
                "kind": "gallery",
                "pointsCm": [[x0, y0, z0], [x1, y1, z0]],
                "widthCm": 320,
                "heightCm": 360,
                "from": f"PUB_D{d_num}_Junction_01",
                "to": f"PUB_D{d_num}_Junction_02",
                "design": f"SM_Port_Embankment_{idx:02d}",
                "ownerId": f"D{d_num}",
            }
        )

    for idx, (d_num, y0, z0) in enumerate(((1, -9800, 195), (2, 8150, 280), (6, 18200, 240)), start=1):
        p0 = [-3200, 8150, 280] if d_num == 2 else [int(round(geo.coast_x_cm(y0))) + 220, y0, z0]
        p1 = [-3200, 7750, 40] if d_num == 2 else [int(round(geo.coast_x_cm(y0))) - 180, y0, 40]
        links_by_d[d_num].append(
            {
                "id": f"LNK_Port_WaterStair_{idx:02d}",
                "kind": "stair",
                "pointsCm": [p0, p1],
                "widthCm": 240,
                "heightCm": 340,
                "from": f"PUB_D{d_num}_Junction_01",
                "to": f"PUB_D{d_num}_WaterEdge_{idx:02d}",
                "design": f"SM_Port_WaterStair_{idx:02d}",
                "ownerId": f"D{d_num}",
            }
        )

    # Strict D1/D2 water-level boat sheds (0 in D3..D6; all 3 designs covered; zCm in [-10, 35]).
    boat_shed_specs = [
        (1, "OA_D1_01", "SM_Port_BoatShed_01", int(round(geo.coast_x_cm(-19500))) - 40, -19500, 10, 90),
        (1, "OA_D1_02", "SM_Port_BoatShed_02", int(round(geo.coast_x_cm(-8000))) - 40, -8000, 10, 90),
        (1, "OA_D1_03", "SM_Port_BoatShed_03", int(round(geo.coast_x_cm(5400))) - 40, 5400, 10, 90),
        (2, "OA_D2_01", "SM_Port_BoatShed_01", -6200, -5800, 10, 0),
        (2, "OA_D2_02", "SM_Port_BoatShed_02", -6200, 7700, 10, 0),
    ]
    for d_num, oa_id, design, ox, oy, oz, yaw in boat_shed_specs:
        d_id = sp.DISTRICTS[d_num - 1]["id"]
        lots_by_d[d_num].append(
            {
                "id": oa_id,
                "kind": "OpenAir",
                "districtId": d_id,
                "design": design,
                "typology": "BoatShed",
                "centerCm": [ox, oy, oz],
                "yawDeg": yaw,
                "footprintCm": [[-300, -220], [300, -220], [300, 220], [-300, 220]],
                "apertureKind": "OpenAir",
                "storefrontFrame": None,
                "streetLinkId": "",
                "use": "CoveredBoatShed",
                "means": "Public",
                "upkeep": "Maintained",
                "windowLitMask": 0,
                "detailId": f"DTL_{oa_id}",
            }
        )
        cover_by_d[d_num].append(
            {
                "id": f"COV_{oa_id}",
                "ownerId": oa_id,
                "boxCm": [ox - 300, oy - 220, oz, ox + 300, oy + 220, oz + 360],
                "kind": "Overhang",
            }
        )


def _emit_berths(geo: geom.TerrainGeography, berths_by_d: Dict[int, List[Dict[str, Any]]]) -> None:
    slots: List[Tuple[int, int, int, int, List[int], List[int], str, str]] = []
    hull_by_cls = {c[0]: (c[3], c[4]) for c in sp.VESSEL_CLASS_QUOTAS}
    placed_polys: List[List[Tuple[float, float]]] = []

    # Keep >= 50 cm clearance from the 4 D1 FreightPiers, 3 D1 BoatSheds, Landings, and WaterStairs.
    for py in (-22500, -14200, -1600, 11800):
        cx = int(round(geo.coast_x_cm(py)))
        placed_polys.append([(cx - 2450.0, py - 310.0), (cx + 150.0, py - 310.0), (cx + 150.0, py + 310.0), (cx - 2450.0, py + 310.0)])
    for py in (-19500, -8000, 5400):
        cx = int(round(geo.coast_x_cm(py)))
        placed_polys.append([(cx - 380.0, py - 260.0), (cx + 300.0, py - 260.0), (cx + 300.0, py + 260.0), (cx - 380.0, py + 260.0)])
    for d_num, y0, x_off, l_dx, _ in ((1, -18200, 100, -600, 180), (1, 3200, 100, -600, 180), (6, 20400, 120, -700, 200)):
        cx = int(round(geo.coast_x_cm(y0)))
        placed_polys.append([(cx + l_dx - 160.0, y0 - 260.0), (cx + x_off + 60.0, y0 - 260.0), (cx + x_off + 60.0, y0 + 260.0), (cx + l_dx - 160.0, y0 + 260.0)])
    for d_num, y0, _ in ((1, -9800, 195), (6, 18200, 240)):
        cx = int(round(geo.coast_x_cm(y0)))
        placed_polys.append([(cx - 240.0, y0 - 200.0), (cx + 280.0, y0 - 200.0), (cx + 280.0, y0 + 200.0), (cx - 240.0, y0 + 200.0)])

    def _can_place(bx: int, by: int, yaw: int, cls_name: str, check_estuary: bool = False) -> Optional[List[Tuple[float, float]]]:
        lh, bh = hull_by_cls[cls_name]
        fp = [[-lh, -bh], [lh, -bh], [lh, bh], [-lh, bh]]
        if check_estuary:
            for sx, sy in geom.world_footprint_sample_points((bx, by, 0), yaw, fp):
                if not geo.is_in_estuary(sx, sy, margin_cm=50.0):
                    return None
        poly = geom.world_footprint_corners((bx, by, 0), yaw, fp, pad_cm=30.0)
        for occ in placed_polys:
            if geom.obb_overlap_sat(poly, occ):
                return None
        return poly

    def _add_slot(d_num: int, bx: int, by: int, yaw: int, sa: List[int], sb: List[int], ws: str, cls_name: str, check_estuary: bool = False) -> bool:
        poly = _can_place(bx, by, yaw, cls_name, check_estuary=check_estuary)
        if poly is None:
            return False
        placed_polys.append(poly)
        slots.append((d_num, bx, by, yaw, sa, sb, ws, cls_name))
        return True

    # 1. 12 Junk along the 4 FreightPiers in D1 OpenEstuary.
    for py in (-22500, -14200, -1600, 11800):
        cx = int(round(geo.coast_x_cm(py)))
        for side_y in (-1, 1):
            bollard_y = py + side_y * 230
            if not _add_slot(1, cx - 1700, py + side_y * 780, 0, [cx - 2150, bollard_y, 165], [cx - 1100, bollard_y, 165], "OpenEstuary", "Junk", True):
                raise RuntimeError(f"Failed side Junk at py={py}")
        if not _add_slot(1, cx - 3650, py, 90, [cx - 2380, py - 210, 165], [cx - 2380, py + 210, 165], "OpenEstuary", "Junk", True):
            raise RuntimeError(f"Failed tip Junk at py={py}")

    # 2. Canal slots: 16 MainCanal Sampan + 8 NarrowResidentialCanal Utility + 8 BridgeCrossing (4 Sampan, 4 Utility).
    canal_specs = [
        ("North", (0.15, 0.23, 0.39, 0.47, 0.665, 0.71, 0.85, 0.94), 450.0, 780.0, "MainCanal", "Sampan"),
        ("South", (0.12, 0.20, 0.36, 0.44, 0.60, 0.68, 0.82, 0.90), 450.0, 780.0, "MainCanal", "Sampan"),
        ("Cross", (0.12, 0.24, 0.36, 0.52, 0.62, 0.72, 0.84, 0.93), 372.0, 660.0, "NarrowResidentialCanal", "Utility"),
    ]
    for cname, fracs, off, bank_off, ws, cls_name in canal_specs:
        for idx, frac in enumerate(fracs):
            cx, cy, tx, ty = geo.sample_canal_point(cname, frac)
            nx, ny = -ty, tx
            side = 1.0 if idx % 2 == 0 else -1.0
            bx, by = int(round(cx + nx * side * off)), int(round(cy + ny * side * off))
            d_num = 1 if bx < -8000 else 2
            zb = geom.terrain_elevation_cm(cx + nx * side * bank_off, cy + ny * side * bank_off, d_num)
            sa = [int(round(cx + nx * side * bank_off - tx * 160.0)), int(round(cy + ny * side * bank_off - ty * 160.0)), zb]
            sb = [int(round(cx + nx * side * bank_off + tx * 160.0)), int(round(cy + ny * side * bank_off + ty * 160.0)), zb]
            if not _add_slot(d_num, bx, by, int(round(math.degrees(math.atan2(ty, tx)))) % 360, sa, sb, ws, cls_name):
                raise RuntimeError(f"Failed canal slot {cname} frac={frac}")

    for cname, frac, side, cls_name in (
        ("North", 0.35, -1.0, "Sampan"), ("North", 0.55, 1.0, "Sampan"),
        ("South", 0.28, 1.0, "Sampan"), ("South", 0.75, 1.0, "Sampan"),
        ("North", 0.79, -1.0, "Utility"), ("North", 0.90, 1.0, "Utility"),
        ("South", 0.52, -1.0, "Utility"), ("South", 0.96, -1.0, "Utility"),
    ):
        cx, cy, tx, ty = geo.sample_canal_point(cname, frac)
        nx, ny = -ty, tx
        bx, by = int(round(cx + nx * side * 450.0)), int(round(cy + ny * side * 450.0))
        d_num = 1 if bx < -8000 else 2
        zb = geom.terrain_elevation_cm(cx + nx * side * 780.0, cy + ny * side * 780.0, d_num)
        sa = [int(round(cx + nx * side * 780.0 - tx * 160.0)), int(round(cy + ny * side * 780.0 - ty * 160.0)), zb]
        sb = [int(round(cx + nx * side * 780.0 + tx * 160.0)), int(round(cy + ny * side * 780.0 + ty * 160.0)), zb]
        if not _add_slot(d_num, bx, by, int(round(math.degrees(math.atan2(ty, tx)))) % 360, sa, sb, "BridgeCrossing", cls_name):
            raise RuntimeError(f"Failed BridgeCrossing {cname} frac={frac}")

    # 3. Remaining estuary/harbor slots placed collision-free along D1 & D6 waterfronts.
    def _fill_estuary_quota(d_num: int, y_range: Tuple[int, int], x_offs: Sequence[int], ws: str, cls_name: str, needed: int) -> None:
        placed = 0
        for x_off in x_offs:
            for py in range(y_range[0], y_range[1] + 1, 500):
                if placed >= needed:
                    return
                cx = int(round(geo.coast_x_cm(py)))
                bx = cx - x_off
                shore_x = cx + 140 if x_off < 1100 else cx - (x_off - 700)
                if x_off < 1100 and (
                    geo.is_in_canal(shore_x, py - 240, 100.0) or geo.is_in_canal(shore_x, py + 240, 100.0)
                ):
                    continue
                z_anchor = 185 if x_off < 1100 else 160
                if _add_slot(d_num, bx, py, 90, [shore_x, py - 240, z_anchor], [shore_x, py + 240, z_anchor], ws, cls_name, True):
                    placed += 1
        if placed != needed:
            raise RuntimeError(f"Placed {placed}/{needed} for D{d_num} {ws} {cls_name}")

    _fill_estuary_quota(6, (17000, 25500), (1800, 2800), "OpenEstuary", "Merchant", 4)
    _fill_estuary_quota(1, (-26000, 14500), (540, 1450, 2400), "ShelteredHarbor", "Merchant", 12)
    _fill_estuary_quota(1, (-26000, 14500), (1450, 2400, 540), "ShelteredHarbor", "Fishing", 9)
    _fill_estuary_quota(6, (17000, 25500), (560, 1500, 2800), "ShelteredHarbor", "Fishing", 3)
    _fill_estuary_quota(1, (-26000, 14500), (1450, 2400, 3200), "ShallowShore", "Fishing", 4)
    _fill_estuary_quota(6, (17000, 25500), (2800, 1500, 3700), "ShallowShore", "Fishing", 4)
    _fill_estuary_quota(1, (-26000, 14500), (540, 1450, 2400), "ShallowShore", "Sampan", 4)

    class_counts = {c[0]: 0 for c in sp.VESSEL_CLASS_QUOTAS}
    design_mod = {c[0]: c[1] for c in sp.VESSEL_CLASS_QUOTAS}
    for idx, (d_num, bx, by, yaw, sa, sb, ws, cls_name) in enumerate(slots, start=1):
        k = class_counts[cls_name]
        class_counts[cls_name] += 1
        d_var = (k % design_mod[cls_name]) + 1
        berths_by_d[d_num].append(
            {
                "id": f"BRTH_{idx:03d}",
                "design": f"SM_Vessel_{cls_name}_{d_var:02d}",
                "centerCm": [bx, by, 0],
                "yawDeg": yaw,
                "loadId": f"LOAD_{cls_name}_{k + 1:02d}",
                "shoreACm": sa,
                "shoreBCm": sb,
                "waterSetting": ws,
            }
        )


def _emit_connectives(
    connectives_by_d: Dict[int, List[Dict[str, Any]]],
    cover_by_d: Dict[int, List[Dict[str, Any]]],
) -> None:
    corrs_by_d = {d: [c for c in sp.STREET_CORRIDOR_SPECS if c["district"] == d] for d in range(1, 7)}
    hubs_by_d = {d: [h for h in sp.HUB_SPECS if h["district"] == d] for d in range(1, 7)}
    arcade_fracs = (0.32, 0.36, 0.28, 0.32, 0.36, 0.28, 0.68, 0.72)
    seq = 0
    for sub, cnt in sp.ART033_SUBFAMILIES:
        for i in range(1, cnt + 1):
            seq += 1
            d_num = ((i - 1) % 6) + 1
            if sub == "MarketArcade":
                d_num = (1, 2, 2, 2, 4, 4, 1, 4)[i - 1]
            corr = corrs_by_d[d_num][(i - 1) % len(corrs_by_d[d_num])]
            hub = hubs_by_d[d_num][(i - 1) % len(hubs_by_d[d_num])]
            if sub == "Paifang":
                frac = 0.12
            elif sub == "MarketArcade":
                frac = arcade_fracs[i - 1]
            elif sub == "OverheadSpan":
                frac = 0.48 if i <= 6 else 0.84
            elif sub == "CourtyardWall":
                frac = 0.22 if i <= 6 else 0.76
            elif sub == "MasonryRetain":
                frac = 0.40 if i <= 6 else 0.60
            else:
                frac = 0.50
            px, py, tx, ty = geom.sample_polyline_frac(corr["xy"], frac)
            cx, cy = int(round(px)), int(round(py))
            yaw = int(round(math.degrees(math.atan2(ty, tx)))) % 360
            if sub == "CourtyardWall":
                nx, ny = -ty, tx
                cx = int(round(px + nx * (corr["widthCm"] * 0.5 + 120.0)))
                cy = int(round(py + ny * (corr["widthCm"] * 0.5 + 120.0)))
            elif sub == "MasonryRetain":
                nx, ny = ty, -tx
                cx = int(round(px + nx * (corr["widthCm"] * 0.5 + 120.0)))
                cy = int(round(py + ny * (corr["widthCm"] * 0.5 + 120.0)))
            elif sub == "CivicFocal":
                sign = -1 if i <= 6 else 1
                cx = hub["center"][0] + sign * (280 + ((i - 1) % 3) * 180)
                cy = hub["center"][1] + sign * (180 + ((i - 1) % 2) * 160)
            cz = geom.terrain_elevation_cm(cx, cy, d_num)

            headroom = 0
            if sub == "Paifang":
                headroom = 420
            elif sub == "MarketArcade":
                headroom = 360
            elif sub == "OverheadSpan":
                headroom = 340 if corr["widthCm"] >= 500 else 285
            elif sub == "CourtyardWall":
                headroom = 300

            tree_bounds = [cx - 120, cy - 120, cx + 120, cy + 120] if (sub == "MasonryRetain" and i in (7, 8, 9)) else None
            cid = f"CONN_D{d_num}_{seq:03d}"
            connectives_by_d[d_num].append(
                {
                    "id": cid,
                    "districtId": sp.DISTRICTS[d_num - 1]["id"],
                    "design": f"SM_Conn_{sub}_{i:02d}",
                    "subfamily": sub,
                    "linkId": corr["id"],
                    "centerCm": [cx, cy, cz],
                    "yawDeg": yaw,
                    "headroomClearCm": headroom,
                    "treePitBoundsCm": tree_bounds,
                }
            )
            if sub == "MarketArcade":
                cover_by_d[d_num].append(
                    {
                        "id": f"COV_{cid}",
                        "ownerId": cid,
                        "boxCm": geom.world_box_from_local((cx, cy, cz), yaw, 420, 260, 0, min(380, 5900 - cz)),
                        "kind": "Arcade",
                    }
                )


def _emit_stalls_and_scenes(
    lots_by_d: Dict[int, List[Dict[str, Any]]],
    stalls_by_d: Dict[int, List[Dict[str, Any]]],
    scenes_by_d: Dict[int, List[Dict[str, Any]]],
) -> None:
    corrs_by_d = {d: [c for c in sp.STREET_CORRIDOR_SPECS if c["district"] == d] for d in range(1, 7)}
    for d_info in sp.DISTRICTS:
        d_num, d_id = d_info["num"], d_info["id"]
        hubs = [h for h in sp.HUB_SPECS if h["district"] == d_num]
        for st_i in range(d_info["stalls"]):
            hub = hubs[st_i % len(hubs)]
            row_i = st_i // len(hubs)
            col_sign = 1 if (row_i % 2 == 0) else -1
            cx = hub["center"][0] + ((row_i // 2) % 5 - 2) * 380
            cy = hub["center"][1] + col_sign * (180 + (row_i % 3) * 260)
            cz = geom.terrain_elevation_cm(cx, cy, d_num)
            is_steam = (d_num in (1, 2, 4)) and (st_i % 4 == 0)
            stalls_by_d[d_num].append(
                {
                    "id": f"STL_D{d_num}_{st_i + 1:03d}",
                    "districtId": d_id,
                    "hubId": hub["id"],
                    "linkId": hub["link"],
                    "design": f"SM_Trade_Stall_{(st_i % 36) + 1:02d}",
                    "centerCm": [cx, cy, cz],
                    "yawDeg": (st_i * 23 + d_num * 17) % 360,
                    "canopyBoxCm": [cx - 140, cy - 120, cz + 210, cx + 140, cy + 120, cz + 290],
                    "steamSource": is_steam,
                    "walkLaneClearCm": 220 + (st_i % 4) * 25,
                }
            )

        mod_lots = [l for l in lots_by_d[d_num] if l["kind"] == "Modular"]
        for sc_i in range(1, d_info["scenes"] + 1):
            host_lot = mod_lots[(sc_i - 1) % len(mod_lots)]
            hcx, hcy, hcz = host_lot["centerCm"]
            corr = corrs_by_d[d_num][(sc_i - 1) % len(corrs_by_d[d_num])]
            sc_id = f"SCN_D{d_num}_{sc_i:02d}"
            items = [
                {
                    "variant": sp.SCENE_VARIANTS[(sc_i * 3 + it_i + d_num) % len(sp.SCENE_VARIANTS)],
                    "offsetCm": [(it_i - 1) * 75, (it_i % 2) * 60, 0],
                    "yawDeg": (it_i * 45) % 180,
                    "supportId": "Ground" if it_i < 2 else f"{sc_id}_Item_0",
                }
                for it_i in range(4)
            ]
            front_pt = geom.local_to_world((hcx, hcy, hcz), host_lot["yawDeg"], (0, -320, 0))
            scenes_by_d[d_num].append(
                {
                    "id": sc_id,
                    "lotId": host_lot["id"],
                    "linkId": host_lot.get("streetLinkId") or corr["id"],
                    "centerCm": front_pt,
                    "yawDeg": host_lot["yawDeg"],
                    "activity": sp.SCENE_ACTIVITIES[(d_num * 3 + sc_i) % len(sp.SCENE_ACTIVITIES)],
                    "items": items,
                }
            )


def generate_layout_files(repo_root: Optional[Path] = None) -> Dict[str, bytes]:
    """Deterministically compile all v0.2.2 Shuangjin v3 data files in memory."""
    geo = load_geography(repo_root)
    lots_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}
    spaces_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}
    cover_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}
    links_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}
    berths_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}
    scenes_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}
    doors_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}
    connectives_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}
    stalls_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}

    occupied_polys: List[List[Tuple[float, float]]] = []
    _emit_landmarks(geo, occupied_polys, lots_by_d, spaces_by_d, cover_by_d, links_by_d, doors_by_d)

    preset_cursor = [0]
    modular_room_count = 0
    for d_info in sp.DISTRICTS:
        rooms_d, _ = _emit_modular_district(
            geo, d_info, occupied_polys, preset_cursor,
            lots_by_d, spaces_by_d, cover_by_d, links_by_d, doors_by_d,
        )
        modular_room_count += rooms_d

    _emit_waterfront_hubs_and_boatsheds(geo, lots_by_d, cover_by_d, links_by_d)
    _emit_berths(geo, berths_by_d)
    _emit_connectives(connectives_by_d, cover_by_d)
    _emit_stalls_and_scenes(lots_by_d, stalls_by_d, scenes_by_d)

    all_files: Dict[str, bytes] = {}
    building_parts: List[Dict[str, Any]] = []
    for kind, data_map in (
        ("Lots", lots_by_d),
        ("Spaces", spaces_by_d),
        ("Cover", cover_by_d),
        ("Links", links_by_d),
        ("Berths", berths_by_d),
        ("Scenes", scenes_by_d),
        ("Connectives", connectives_by_d),
        ("Stalls", stalls_by_d),
    ):
        descs, pfiles = geom.paginate_rows(kind, data_map)
        building_parts.extend(descs)
        all_files.update(pfiles)

    door_parts, door_files = geom.paginate_rows("Doors", doors_by_d)
    all_files.update(door_files)

    standing_lots = [r for d in range(1, 7) for r in lots_by_d[d] if r["kind"] in ("Modular", "Landmark")]
    buildings_root = {
        "schemaVersion": 3,
        "revision": sp.REVISION,
        "standingBuildingCount": len(standing_lots),
        "modularRoomCount": modular_room_count,
        "openStorefrontCount": sum(1 for r in standing_lots if r["apertureKind"] == "OpenStorefront"),
        "openAirStructureCount": sum(1 for d in range(1, 7) for r in lots_by_d[d] if r["kind"] == "OpenAir"),
        "connectiveCount": sum(len(connectives_by_d[d]) for d in range(1, 7)),
        "stallCount": sum(len(stalls_by_d[d]) for d in range(1, 7)),
        "sceneCount": sum(len(scenes_by_d[d]) for d in range(1, 7)),
        "hubCount": len(sp.HUB_SPECS),
        "berthCount": sum(len(berths_by_d[d]) for d in range(1, 7)),
        "motionCategoryCount": 16,
        "parts": building_parts,
    }
    doors_root = {
        "schemaVersion": 3,
        "revision": sp.REVISION,
        "variants": sp.DOOR_VARIANTS,
        "doorCount": sum(len(doors_by_d[d]) for d in range(1, 7)),
        "parts": door_parts,
    }
    all_files["ShuangjinBuildings.json"] = geom.serialize_json(buildings_root)
    all_files["ShuangjinDoors.json"] = geom.serialize_json(doors_root)
    all_files["ShuangjinMotion.json"] = geom.serialize_json(sp.MOTION_CONFIG)
    return all_files


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Shuangjin v0.2.2 deterministic layout compiler & validator.")
    parser.add_argument("--check", action="store_true", help="Regenerate to memory, validate, and diff against Content/Data/")
    parser.add_argument("--write", action="store_true", help="Write compiled layout files to Content/Data/")
    parser.add_argument("--check-sources", action="store_true", help="Validate ArtSource/NanoBanana_Manifest.json ledger")
    parser.add_argument("--repo-root", type=Path, default=None, help="Repository root override")
    args = parser.parse_args(argv)

    repo_root = args.repo_root.resolve() if args.repo_root else _THIS_DIR.parents[1]
    data_dir = repo_root / "Content" / "Data"

    if args.check_sources:
        errs = check_source_ledger(repo_root)
        if errs:
            for e in errs:
                print(f"ERROR: {e}", file=sys.stderr)
            return 1
        print("SOURCES_OK")
        return 0

    files_a = generate_layout_files(repo_root)
    files_b = generate_layout_files(repo_root)
    if files_a != files_b:
        print("ERROR: Layout compiler is non-deterministic across consecutive runs!", file=sys.stderr)
        return 1

    val_errs = validate_layout_files(files_a, repo_root)
    if val_errs:
        for e in val_errs:
            print(f"VALIDATION ERROR: {e}", file=sys.stderr)
        return 1

    if args.write:
        data_dir.mkdir(parents=True, exist_ok=True)
        for existing in data_dir.glob("SJ_*.json"):
            if existing.name not in files_a:
                existing.unlink()
        for fname, raw in sorted(files_a.items()):
            (data_dir / fname).write_bytes(raw)
        print(f"LAYOUT_WRITTEN files={len(files_a)} revision={sp.REVISION}")
        return 0

    diffs: List[str] = []
    for fname, raw in sorted(files_a.items()):
        target = data_dir / fname
        if not target.is_file():
            diffs.append(f"MISSING {fname}")
        elif target.read_bytes() != raw:
            diffs.append(f"DIFF {fname}")
    for existing in sorted(data_dir.glob("SJ_*.json")):
        if existing.name not in files_a:
            diffs.append(f"EXTRA {existing.name}")
    if diffs:
        for d in diffs:
            print(f"CHECK FAIL: {d}", file=sys.stderr)
        return 1

    print(
        f"LAYOUT_CHECK_OK files={len(files_a)} revision={sp.REVISION} "
        "standing=340 openStorefronts=114 connectives=60 stalls=204 scenes=130 berths=84 art023=25"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
