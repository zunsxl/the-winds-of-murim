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
from shuangjin_east_rim import EAST_RIM_BUILDINGS, EAST_RIM_TYPES
from shuangjin_lantern_court import COURT_BUILDINGS, COURT_TYPES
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


def _all_street_corridors(
    include_v0212: bool = True, include_v0213: bool = True, include_v0214: bool = True
) -> List[Dict[str, Any]]:
    """Return sp.STREET_CORRIDOR_SPECS with hero fork/stair refinements + additive links."""
    corrs: List[Dict[str, Any]] = []
    for c in sp.STREET_CORRIDOR_SPECS:
        item = dict(c)
        if item["id"] == "LNK_D4_TeahouseCrossSouth":
            # 1B: Real navigable uphill stair-street fork connecting cleanly into LanternStreetWest.
            item["kind"] = "stair_street"
            item["widthCm"] = 480
            item["gradePct"] = 6.5
            item["xy"] = [(8240, -6750), (9150, -6500), (10800, -6200), (12800, -6700)]
        corrs.append(item)
    corrs.append(
        {
            "id": "LNK_D2_BazaarCenterLane",
            "district": 2,
            "kind": "alley",
            "widthCm": 400,
            "headroomMinCm": 280,
            "gradePct": 0.5,
            "xy": [(-5200, 140), (-3800, 140), (-2400, 140)],
            "sides": (-1, 1),
        }
    )
    corrs.append(
        {
            "id": "LNK_D6_ShrineProcession",
            "district": 6,
            "kind": "stair_street",
            "widthCm": 540,
            "headroomMinCm": 340,
            "gradePct": 8.0,
            "xy": [(-4550, 25850), (-4900, 24650), (-5200, 23520)],
            "sides": (-1, 1),
        }
    )
    if include_v0212:
        for add_corr in sp.D2_V0212_CORRIDORS:
            corrs.append(dict(add_corr))
    if include_v0213:
        for add_corr in sp.D5_V0213_CORRIDORS:
            corrs.append(dict(add_corr))
    if include_v0214:
        for add_corr in sp.V0214_CORRIDORS:
            corrs.append(dict(add_corr))
    return corrs


def _all_hub_specs() -> List[Dict[str, Any]]:
    """Return sp.HUB_SPECS with aligned canal/customs/shrine hub extents."""
    overrides: Dict[str, Dict[str, Any]] = {
        "HUB_D2_02": {"center": (-600, -4900), "half": (5200, 1100)},
        "HUB_D2_04": {"center": (-600, 8800), "half": (5200, 1100)},
        "HUB_D3_01": {"center": (-4200, -18200), "half": (1800, 1100)},
        "HUB_D6_02": {"center": (-4950, 24500), "half": (1100, 1000), "link": "LNK_D6_ShrineProcession"},
    }
    out: List[Dict[str, Any]] = []
    for h in sp.HUB_SPECS:
        item = dict(h)
        if item["id"] in overrides:
            item.update(overrides[item["id"]])
        out.append(item)
    return out


def _point_in_box_2d(px: float, py: float, box: Sequence[float]) -> bool:
    return box[0] <= px <= box[2] and box[1] <= py <= box[3]


def _poly_overlaps_box(poly: Sequence[Tuple[float, float]], box: Sequence[float]) -> bool:
    box_poly = [(box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3])]
    return geom.obb_overlap_sat(poly, box_poly)


def _lot_slot_valid(
    geo: geom.TerrainGeography,
    center: Sequence[int],
    yaw_deg: int,
    fp: Sequence[Sequence[int]],
    occupied_polys: Sequence[List[Tuple[float, float]]],
    pad_cm: float = 10.0,
    corridors: Optional[Sequence[Dict[str, Any]]] = None,
    no_build_boxes: Sequence[Sequence[float]] = (),
) -> bool:
    active_corrs = corridors if corridors is not None else _all_street_corridors()
    for sx, sy in geom.world_footprint_sample_points(center, yaw_deg, fp):
        if not geo.is_dry_land(sx, sy, sp.COAST_LAND_MARGIN_CM, sp.CANAL_LAND_MARGIN_CM):
            return False
        for corr in active_corrs:
            d, _, _, _ = geom.project_to_polyline(float(sx), float(sy), corr["xy"])
            if d < corr["widthCm"] * 0.5 - 2.0:
                return False
    cand_poly = geom.world_footprint_corners(center, yaw_deg, fp, pad_cm=pad_cm)
    for nb in no_build_boxes:
        if _poly_overlaps_box(cand_poly, nb):
            return False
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
    all_corridors: Sequence[Dict[str, Any]],
    no_build_boxes: Sequence[Sequence[float]],
) -> Optional[Tuple[int, int, int, int, int, List[List[int]], int]]:
    sides = [preferred_side] + [sd for sd in corr["sides"] if sd != preferred_side]
    setbacks = (195, 235, 280) if (
        corr["id"] in ("LNK_D2_NorthCanalNorthBank", "LNK_D2_SouthCanalNorthBank", "LNK_D2_CrossCanalEast")
        or (corr["id"] == "LNK_D4_LanternStreetWest" and 8000.0 <= s_cm <= 16500.0)
    ) else (38, 75, 120)
    for sd in sides:
        for d_idx in design_candidates:
            hx, hy = sp.TYPOLOGY_BY_DESIGN_INDEX[d_idx]["half"]
            fp = [[-hx, -hy], [hx, -hy], [hx, hy], [-hx, hy]]
            for setback in setbacks:
                cx, cy, cz, yaw = _sample_corridor_slot(corr, s_cm, sd, hx, hy, setback_cm=setback)
                if _lot_slot_valid(
                    geo, (cx, cy, cz), yaw, fp, occupied_polys, pad_cm=10.0,
                    corridors=all_corridors, no_build_boxes=no_build_boxes,
                ):
                    return cx, cy, cz, yaw, d_idx, fp, sd
    return None


def _district_no_build_boxes(d_num: int) -> List[Tuple[int, int, int, int]]:
    """Reserve plazas, bamboo gardens, and look-lock sightlines from modular lot placement."""
    if d_num == 1:
        # 2A: Keep Twin-Ford Arrival Fish & Cargo Market quay apron open for stalls/pallets/nets.
        return [(-16800, -3500, -15850, 400)]
    if d_num == 2:
        # 4B: Keep Grand Canal Bazaar double-sided lane open inside HUB_D2_01.
        return [(-5200, -500, -2400, 780)]
    if d_num == 3:
        # D3: Keep Customs Weighing Yard & Guild Forecourt open in front of landmarks.
        return [(-5400, -19350, -3000, -17100), (600, -24800, 3800, -22500)]
    if d_num == 4:
        # 1B: Keep forked junction throat clear around (8250, -6800) without blocking BLD_D4_036 at (9180, -7450).
        return [(7750, -7800, 8600, -6350)]
    if d_num == 5:
        # 3A: Keep unpaved bamboo courtyard gardens open behind CONN_D5_011 & CONN_D5_017.
        return [(19480, -18350, 20950, -16750), (19550, 3700, 21000, 5200)]
    if d_num == 6:
        # 6A: Keep Harbor Shrine processional stair & paifang axis completely unobstructed.
        return [(-5800, 23500, -4100, 26000)]
    return []


def _emit_modular_cover_door_air(
    d_num: int,
    bid: str,
    b_idx: int,
    center: Tuple[int, int, int],
    yaw: int,
    hx: int,
    hy: int,
    t_info: Dict[str, Any],
    is_sf: bool,
    cover_by_d: Dict[int, List[Dict[str, Any]]],
    doors_by_d: Dict[int, List[Dict[str, Any]]],
    links_by_d: Dict[int, List[Dict[str, Any]]],
    *,
    entry_hinge_sign: Optional[int] = None,
    entry_variant: Optional[str] = None,
) -> None:
    """Emit weather cover box, working/upper door, and overhead air link for a modular lot."""
    cx, cy, cz = center
    floors = t_info["floors"]
    roof_z = min(t_info["height"], 5900 - cz)
    cover_by_d[d_num].append(
        {
            "id": f"COV_{bid}",
            "ownerId": bid,
            "boxCm": geom.world_box_from_local((cx, cy, cz), yaw, hx, hy, 0, roof_z),
            "kind": "Room",
        }
    )

    door_var = entry_variant or sp.DOOR_VARIANT_NAMES[(b_idx - 1 + d_num) % len(sp.DOOR_VARIANT_NAMES)]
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
                "hingeSign": entry_hinge_sign if entry_hinge_sign is not None else (1 if b_idx % 2 == 0 else -1),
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
    all_corridors = _all_street_corridors(include_v0212=False, include_v0213=False, include_v0214=False)
    corrs = [c for c in sp.STREET_CORRIDOR_SPECS if c["district"] == d_num]
    corr_by_id = {c["id"]: c for c in all_corridors if c["district"] == d_num}
    corr_lens = {c["id"]: geom.polyline_length(c["xy"]) for c in corrs}
    no_build = _district_no_build_boxes(d_num)
    means_tiers = ("Modest", "Working", "Prosperous", "Merchant")
    upkeep_tiers = ("Weathered", "LivedIn", "Maintained", "Refurbished")
    party_gap = 22 if d_num in (1, 2, 4) else 45

    placed_specs: List[Dict[str, Any]] = []
    used_designs: set[int] = set()
    slot_seq = 0

    def _record_lot(
        corr: Dict[str, Any], s_cm: float, sd: int, cx: int, cy: int, cz: int, yaw: int,
        d_idx: int, fp: List[List[int]], *, force_sf: Optional[bool] = None,
        force_frame: Optional[str] = None, force_purpose: Optional[str] = None,
    ) -> None:
        nonlocal slot_seq
        slot_seq += 1
        used_designs.add(d_idx)
        occupied_polys.append(geom.world_footprint_corners((cx, cy, cz), yaw, fp, pad_cm=10.0))
        placed_specs.append(
            {
                "corr": corr, "s": s_cm, "side": sd, "cx": cx, "cy": cy, "cz": cz,
                "yaw": yaw, "d_idx": d_idx, "fp": fp,
                "force_sf": force_sf, "force_frame": force_frame, "force_purpose": force_purpose,
            }
        )

    def _try_hero(
        corr_id: str, cx: int, cy: int, yaw: int, d_idx: int, sd: int, **kwargs: Any
    ) -> None:
        corr = corr_by_id[corr_id]
        hx, hy = sp.TYPOLOGY_BY_DESIGN_INDEX[d_idx]["half"]
        fp = [[-hx, -hy], [hx, -hy], [hx, hy], [-hx, hy]]
        cz = geom.terrain_elevation_cm(cx, cy, d_num)
        if _lot_slot_valid(geo, (cx, cy, cz), yaw, fp, occupied_polys, pad_cm=10.0, corridors=all_corridors, no_build_boxes=no_build):
            _, s_cm, _, _ = geom.project_to_polyline(float(cx), float(cy), corr["xy"])
            _record_lot(corr, s_cm, sd, cx, cy, cz, yaw, d_idx, fp, **kwargs)

    # Pre-seed hero look-lock anchors.
    if d_num == 2:
        # 5B: Keep open-front FoldedShutter shop at BLD_D2_018 pose.
        _try_hero("LNK_D2_BazaarWestLoop", -6307, 3861, 102, 4, 1, force_sf=True, force_frame="SM_Storefront_FoldedShutter_01", force_purpose="TeaParlor")
    elif d_num == 4:
        # 1B: Corner 3-story inn right in the navigable fork between LanternStreetWest and uphill stair TeahouseCrossSouth.
        _try_hero("LNK_D4_TeahouseCrossSouth", 9180, -7450, 155, 7, -1, force_sf=True, force_frame="SM_Storefront_FoldedShutter_01", force_purpose="Dining")
    elif d_num == 5:
        # 3A: CourtyardLU houses framing the two bamboo garden courts behind CONN_D5_011 & CONN_D5_017.
        _try_hero("LNK_D5_MidTerraceHutong", 21450, -17550, 88, 8, -1)
        _try_hero("LNK_D5_MidTerraceHutong", 20250, -16150, 358, 9, -1)
        _try_hero("LNK_D5_MidTerraceHutong", 21480, 4450, 88, 8, -1)

    def _next_design_order(corr_id: str, sd: int, s_cm: float, allow_repeat: bool = False) -> List[int]:
        missing = [i for i in range(1, 11) if i not in used_designs]
        same_corr = [sp_item for sp_item in placed_specs if sp_item["corr"]["id"] == corr_id]
        avoid: set[int] = set()
        for subset in (
            [sp_item for sp_item in same_corr if sp_item["side"] == sd],
            same_corr,
        ):
            left_nb = max((sp_item for sp_item in subset if sp_item["s"] < s_cm), key=lambda x: x["s"], default=None)
            right_nb = min((sp_item for sp_item in subset if sp_item["s"] > s_cm), key=lambda x: x["s"], default=None)
            if left_nb is not None:
                avoid.add(left_nb["d_idx"])
            if right_nb is not None:
                avoid.add(right_nb["d_idx"])
        base = [(slot_seq + k) % 10 + 1 for k in range(10)]
        ordered = missing + [x for x in base if x not in missing]
        filtered = [x for x in ordered if x not in avoid]
        return filtered + ([x for x in ordered if x in avoid] if allow_repeat else [])

    # Per-corridor caps ensure balanced growth across all corridors (and keeps BLD_D4_036 exact ID in D4).
    corr_caps: Dict[str, int] = {}
    if d_num == 4:
        corr_caps = {"LNK_D4_LanternStreetWest": 35, "LNK_D4_TeahouseCrossSouth": 3, "LNK_D4_TeahouseRidgeLane": 14}
    else:
        total_len = sum(corr_lens.values())
        for c in corrs:
            share = max(2, round(target * corr_lens[c["id"]] / total_len))
            corr_caps[c["id"]] = share

    def _corr_count(cid: str) -> int:
        return sum(1 for ps in placed_specs if ps["corr"]["id"] == cid)

    # Phase 1: Anchor every corridor at <= 2100 cm spacing so max unbuilt gap <= 3500 cm.
    anchors: List[Tuple[Dict[str, Any], float, int, int]] = []
    for corr in corrs:
        clen = corr_lens[corr["id"]]
        n_anchors = max(2, math.ceil(clen / 2100.0))
        step = (clen - 1100.0) / max(1, n_anchors - 1) if n_anchors > 1 else 0.0
        for ai in range(n_anchors):
            if len(placed_specs) >= target:
                break
            s_cm = 550.0 + ai * step
            if corr["id"] == "LNK_D4_TeahouseCrossSouth" and s_cm < 1800.0:
                continue
            pref_side = corr["sides"][ai % len(corr["sides"])]
            cands = _next_design_order(corr["id"], pref_side, s_cm)
            hit = _try_place_on_corridor(geo, corr, s_cm, pref_side, cands, occupied_polys, all_corridors, no_build)
            if hit is None:
                continue
            cx, cy, cz, yaw, d_idx, fp, used_sd = hit
            _record_lot(corr, s_cm, used_sd, cx, cy, cz, yaw, d_idx, fp)
            anchors.append((corr, s_cm, used_sd, sp.TYPOLOGY_BY_DESIGN_INDEX[d_idx]["half"][0]))

    # Phase 2: Round-robin party-wall shophouse cluster growth across all district corridors.
    anchors_by_corr: Dict[str, List[Tuple[Dict[str, Any], float, int, int]]] = {c["id"]: [] for c in corrs}
    for anc in anchors:
        anchors_by_corr[anc[0]["id"]].append(anc)
    max_anc_len = max((len(v) for v in anchors_by_corr.values()), default=0)
    for round_pass in range(2):
        for ai in range(max_anc_len):
            for corr in corrs:
                cid = corr["id"]
                if ai >= len(anchors_by_corr[cid]) or len(placed_specs) >= target:
                    continue
                if _corr_count(cid) >= corr_caps[cid]:
                    continue
                _, s_anchor, sd, hx_a = anchors_by_corr[cid][ai]
                for direction in (1, -1):
                    if len(placed_specs) >= target or _corr_count(cid) >= corr_caps[cid]:
                        break
                    s_approx = s_anchor + direction * (hx_a + 320)
                    cands = _next_design_order(cid, sd, s_approx, allow_repeat=(round_pass == 1))
                    for d_idx in cands:
                        hx_b, hy_b = sp.TYPOLOGY_BY_DESIGN_INDEX[d_idx]["half"]
                        s_cand = s_anchor + direction * (hx_a + hx_b + party_gap)
                        if not (400.0 <= s_cand <= corr_lens[cid] - 400.0):
                            continue
                        if cid == "LNK_D4_TeahouseCrossSouth" and s_cand < 1800.0:
                            continue
                        if corr["id"] in ("LNK_D2_NorthCanalNorthBank", "LNK_D2_SouthCanalNorthBank", "LNK_D2_CrossCanalEast") or (
                            corr["id"] == "LNK_D4_LanternStreetWest" and 8000.0 <= s_cand <= 16500.0
                        ):
                            sb_cm = 195
                        else:
                            sb_cm = 38
                        cx, cy, cz, yaw = _sample_corridor_slot(corr, s_cand, sd, hx_b, hy_b, setback_cm=sb_cm)
                        fp = [[-hx_b, -hy_b], [hx_b, -hy_b], [hx_b, hy_b], [-hx_b, hy_b]]
                        if _lot_slot_valid(geo, (cx, cy, cz), yaw, fp, occupied_polys, pad_cm=10.0, corridors=all_corridors, no_build_boxes=no_build):
                            _record_lot(corr, s_cand, sd, cx, cy, cz, yaw, d_idx, fp)
                            break

    # Phase 3: Interleaved fine corridor sweep until exact district modular quota is reached.
    sweep_round = 0
    while len(placed_specs) < target and sweep_round < 10:
        step_cm = 420.0 if sweep_round == 0 else 220.0
        ignore_caps = sweep_round >= 4
        max_steps = max(int(corr_lens[c["id"]] / step_cm) + 1 for c in corrs)
        for step_i in range(max_steps):
            if len(placed_specs) >= target:
                break
            for corr in corrs:
                cid = corr["id"]
                if not ignore_caps and _corr_count(cid) >= corr_caps[cid]:
                    continue
                s_cm = 420.0 + sweep_round * 95.0 + step_i * step_cm
                if s_cm > corr_lens[cid] - 420.0:
                    continue
                if cid == "LNK_D4_TeahouseCrossSouth" and s_cm < 1800.0:
                    continue
                for sd in corr["sides"]:
                    if len(placed_specs) >= target:
                        break
                    if not ignore_caps and _corr_count(cid) >= corr_caps[cid]:
                        break
                    cands = _next_design_order(cid, sd, s_cm, allow_repeat=(sweep_round >= 3))
                    hit = _try_place_on_corridor(geo, corr, s_cm, sd, cands, occupied_polys, all_corridors, no_build)
                    if hit is not None:
                        cx, cy, cz, yaw, d_idx, fp, used_sd = hit
                        _record_lot(corr, s_cm, used_sd, cx, cy, cz, yaw, d_idx, fp)
        sweep_round += 1

    if len(placed_specs) != target:
        raise RuntimeError(f"District D{d_num} placed {len(placed_specs)}/{target} modular buildings")

    # Select exact openStorefronts quota while preserving exact 1-floor OpenStorefront counts (339 baseline working doors).
    placed_specs.sort(key=lambda sp_item: (sp_item["corr"]["id"], sp_item["s"], sp_item["side"]))
    sf_quota = d_info["openStorefronts"] - d_info.get("additiveOpenStorefronts", 0)
    one_floor_sf_target = {1: 0, 2: 5, 3: 0, 4: 3, 5: 0, 6: 0}[d_num]

    def _sf_priority(idx: int) -> Tuple[int, int, int, int]:
        ps = placed_specs[idx]
        corr_id = ps["corr"]["id"]
        hero_prio = 0
        if ps.get("force_sf"):
            hero_prio = -2
        elif d_num == 1 and corr_id == "LNK_D1_WharfQuayCenter":
            hero_prio = -1
        elif d_num == 4 and corr_id == "LNK_D4_LanternStreetWest" and -5800 <= ps["cy"] <= 3800:
            hero_prio = -1
        elif d_num == 2 and corr_id in ("LNK_D2_BazaarWestLoop", "LNK_D2_NorthCanalNorthBank", "LNK_D2_SouthCanalNorthBank"):
            hero_prio = -1
        elif d_num == 6 and corr_id == "LNK_D6_PilgrimStairway":
            hero_prio = -1
        type_prio = 0 if ps["d_idx"] in (3, 4, 5, 6, 7) else 1
        kind_prio = 0 if ps["corr"]["kind"] in ("quay", "street") else 1
        return (hero_prio, type_prio, kind_prio, idx)

    forced_sf = [i for i, ps in enumerate(placed_specs) if ps.get("force_sf")]
    one_floor_cands = [i for i, ps in enumerate(placed_specs) if ps["d_idx"] in (1, 2) and i not in forced_sf]
    multi_floor_cands = [i for i, ps in enumerate(placed_specs) if ps["d_idx"] >= 3 and i not in forced_sf]
    one_floor_cands.sort(key=_sf_priority)
    multi_floor_cands.sort(key=_sf_priority)

    sf_indices: set[int] = set(forced_sf)
    for i in one_floor_cands[:one_floor_sf_target]:
        sf_indices.add(i)
    for i in multi_floor_cands:
        if len(sf_indices) >= sf_quota:
            break
        sf_indices.add(i)
    if len(sf_indices) < sf_quota:
        for i in one_floor_cands[one_floor_sf_target:]:
            if len(sf_indices) >= sf_quota:
                break
            sf_indices.add(i)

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
        frame_name = ps.get("force_frame") or (sp.STOREFRONT_FRAMES[idx % 2] if is_sf else None)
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
            "storefrontFrame": frame_name if is_sf else None,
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
            purpose_name = sp.ROOM_PURPOSES[p_i]
            if fl == 0 and ps.get("force_purpose"):
                purpose_name = ps["force_purpose"]
            elif fl == 0 and is_sf and d_num == 4 and ps["corr"]["id"] == "LNK_D4_LanternStreetWest":
                purpose_name = ("Kitchen", "Dining", "TeaParlor")[b_idx % 3]
            l_i = (l0_idx + fl) % 4
            z0 = fl * 360
            spaces_by_d[d_num].append(
                {
                    "id": sp_id,
                    "buildingId": bid,
                    "floor": fl,
                    "purpose": purpose_name,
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

        _emit_modular_cover_door_air(
            d_num, bid, b_idx, (cx, cy, cz), yaw, hx, hy, t_info, is_sf,
            cover_by_d, doors_by_d, links_by_d,
        )

    return mod_rooms, district_lots


def _emit_waterfront_hubs_and_boatsheds(
    geo: geom.TerrainGeography,
    lots_by_d: Dict[int, List[Dict[str, Any]]],
    cover_by_d: Dict[int, List[Dict[str, Any]]],
    links_by_d: Dict[int, List[Dict[str, Any]]],
) -> None:
    # The new lanes fit the existing quays. Keep them out of the historical
    # lot, stall and connective slot searches.
    for corr in (*_all_street_corridors(), *sp.D1_SHIPYARD_ROADS, *sp.WHARF_ROADS):
        d_num = corr["district"]
        if "pointsCm" in corr:
            pts = [list(pt) for pt in corr["pointsCm"]]
        else:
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

    for hub in _all_hub_specs():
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
    # v0.2.12 additive D2 warehouse water stair baked into SM_Street_D2_Connections.fbx (DEC-135).
    links_by_d[2].append(
        {
            **sp.D2_V0212_WATER_STAIR,
            "pointsCm": [list(pt) for pt in sp.D2_V0212_WATER_STAIR["pointsCm"]],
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


def _connective_specs() -> List[Tuple[str, int, int, str, float, Optional[Tuple[int, int, int]], float, int]]:
    """Explicit 60-entry ART-033 placement table: (subfamily, var_idx, d_num, link_id, frac, abs_xy_yaw, side_offset_cm, headroom_cm)."""
    return [
        # Paifang (6) — straddling primary hero avenues & shrine processional axis
        ("Paifang", 1, 1, "LNK_D1_WharfQuayCenter", 0.44, None, 0.0, 420),           # CONN_D1_001 (2A arrival wharf axis)
        ("Paifang", 2, 2, "LNK_D2_NorthCanalNorthBank", 0.14, None, 0.0, 420),       # CONN_D2_002
        ("Paifang", 3, 3, "LNK_D3_CustomsAvenue", 0.14, None, 0.0, 420),             # CONN_D3_003 (Customs approach)
        # Face into the break between the staggered walls at 002 and 003.
        # The former gate seat put the foot drums inside both 005 and 006.
        ("Paifang", 4, 4, "LNK_D4_LanternStreetWest", 0.0567, (7939, -11634, 93), 0.0, 420),
        ("Paifang", 5, 5, "LNK_D5_LowerHutong", 0.30, None, 0.0, 420),               # CONN_D5_005
        ("Paifang", 6, 6, "LNK_D6_ShrineProcession", 0.58, (-4930, 24480, 256), 0.0, 420),  # CONN_D6_006 (6A pale shrine paifang)
        # CourtyardWall (12) — moon gates & walled compounds; clear of 1B fork
        ("CourtyardWall", 1, 1, "LNK_D1_InlandMarketLane", 0.35, None, 130.0, 300),
        ("CourtyardWall", 2, 2, "LNK_D2_NorthMarketAlley", 0.25, None, 130.0, 300),
        ("CourtyardWall", 3, 3, "LNK_D3_CustomsAvenue", 0.24, None, 150.0, 300),
        ("CourtyardWall", 4, 4, "LNK_D4_TeahouseRidgeLane", 0.72, None, 140.0, 300),  # Moved out of 1B left fork
        ("CourtyardWall", 5, 5, "LNK_D5_MidTerraceHutong", 0.22, (19280, -17550, 267), 0.0, 300),  # CONN_D5_011 (3A moon gate -> bamboo court)
        ("CourtyardWall", 6, 6, "LNK_D6_WestHeadlandTerrace", 0.30, None, 130.0, 300),
        ("CourtyardWall", 7, 1, "LNK_D1_WharfQuaySouth", 0.65, None, 130.0, 300),
        ("CourtyardWall", 8, 2, "LNK_D2_SouthMarketAlley", 0.75, None, 130.0, 300),
        ("CourtyardWall", 9, 3, "LNK_D3_GuildhallPromenade", 0.44, None, 150.0, 300),
        ("CourtyardWall", 10, 4, "LNK_D4_TeahouseRidgeLane", 0.34, None, 140.0, 300),
        ("CourtyardWall", 11, 5, "LNK_D5_MidTerraceHutong", 0.68, (19420, 4450, 267), 0.0, 300),    # Second D5 moon gate -> bamboo court
        ("CourtyardWall", 12, 6, "LNK_D6_EastRidgeVillage", 0.74, None, 130.0, 300),
        # MarketArcade (8) — sheltered wharf/canal/teahouse bazaar arcades (incl. 8A rain quay)
        ("MarketArcade", 1, 1, "LNK_D1_WharfQuayCenter", 0.22, (-16050, -2800, 82), 0.0, 360),
        ("MarketArcade", 2, 2, "LNK_D2_NorthCanalNorthBank", 0.38, (-2400, -5420, 1), 0.0, 360),
        ("MarketArcade", 3, 2, "LNK_D2_BazaarWestLoop", 0.28, (-5820, -1180, 99), 0.0, 360),
        ("MarketArcade", 4, 2, "LNK_D2_SouthCanalNorthBank", 0.56, (180, 8260, 174), 0.0, 360),   # 8A covered quay arcade beside wet canal
        ("MarketArcade", 5, 4, "LNK_D4_TeahouseRidgeLane", 0.36, None, 0.0, 360),
        ("MarketArcade", 6, 4, "LNK_D4_TeahouseRidgeLane", 0.62, None, 0.0, 360),   # Moved off 1B stair throat
        ("MarketArcade", 7, 1, "LNK_D1_WharfQuaySouth", 0.54, None, 0.0, 360),
        ("MarketArcade", 8, 4, "LNK_D4_LanternStreetWest", 0.78, None, 0.0, 360),
        # OverheadSpan (12) — staggered bazaar awnings (4B), alley laundry (3A), bunting (7A)
        ("OverheadSpan", 1, 1, "LNK_D1_WharfQuayCenter", 0.62, None, 0.0, 350),
        ("OverheadSpan", 2, 2, "LNK_D2_BazaarCenterLane", 0.34, (-4250, 140, 0), 0.0, 295),       # 4B staggered overhead canvas
        ("OverheadSpan", 3, 3, "LNK_D3_CustomsAvenue", 0.64, None, 0.0, 350),
        ("OverheadSpan", 4, 4, "LNK_D4_LanternStreetWest", 0.42, None, 0.0, 350),                 # 7A lantern street bunting
        ("OverheadSpan", 5, 5, "LNK_D5_MidTerraceHutong", 0.21, (18945, -17980, 94), 0.0, 285),  # 3A hanging alley laundry
        ("OverheadSpan", 6, 6, "LNK_D6_WestHeadlandTerrace", 0.48, None, 0.0, 350),
        ("OverheadSpan", 7, 1, "LNK_D1_WharfQuaySouth", 0.68, None, 0.0, 350),
        ("OverheadSpan", 8, 2, "LNK_D2_BazaarCenterLane", 0.68, (-3250, 140, 0), 0.0, 295),       # 4B staggered overhead canvas/bunting
        ("OverheadSpan", 9, 3, "LNK_D3_EasternCivicLane", 0.50, None, 0.0, 295),
        # Seat the west upright between the returns of 029 and 030.
        ("OverheadSpan", 10, 4, "LNK_D4_LanternStreetWest", 0.8211, None, 0.0, 350),
        ("OverheadSpan", 11, 5, "LNK_D5_LowerHutong", 0.42, None, 0.0, 285),
        ("OverheadSpan", 12, 6, "LNK_D6_EastRidgeVillage", 0.62, None, 0.0, 285),
        # MasonryRetain (10) — stair flights (3,5,6,10), tree pits (7,8,9), retaining walls (1,2,4)
        ("MasonryRetain", 1, 1, "LNK_D1_InlandMarketLane", 0.45, None, -120.0, 0),
        ("MasonryRetain", 2, 2, "LNK_D2_BazaarEastAvenue", 0.45, None, -120.0, 0),
        ("MasonryRetain", 3, 3, "LNK_D3_CustomsAvenue", 0.14, (-4200, -19180, 90), 0.0, 0),      # D3 formal raised Customs stair approach
        ("MasonryRetain", 4, 4, "LNK_D4_TeahouseRidgeLane", 0.45, None, -120.0, 0),
        ("MasonryRetain", 5, 5, "LNK_D5_MidTerraceHutong", 0.25, (18620, -16900, 94), 0.0, 0),   # 3A stepped laundry lane masonry stair
        ("MasonryRetain", 6, 6, "LNK_D6_PilgrimStairway", 0.46, None, -110.0, 0),
        ("MasonryRetain", 7, 1, "LNK_D1_WharfQuaySouth", 0.58, (-13650, -14800, 83), 0.0, 0),    # Tree pit 07
        ("MasonryRetain", 8, 2, "LNK_D2_NorthMarketAlley", 0.56, (545, 12355, 351), 0.0, 0),     # Tree pit 08
        ("MasonryRetain", 9, 3, "LNK_D3_GuildhallPromenade", 0.52, (3580, -24100, 0), 0.0, 0),   # Tree pit 09
        ("MasonryRetain", 10, 4, "LNK_D4_TeahouseCrossSouth", 0.34, (9650, -6380, 12), 0.0, 0),  # 1B uphill fork stair flight
        # CivicFocal (12) — wells (1,8), notice boards (2,9), shrines (3,10), lions (4,11), drums/braziers (5,6,7,12)
        ("CivicFocal", 1, 1, "LNK_D1_WharfQuayCenter", 0.30, (-14350, -2100, 82), 0.0, 0),
        ("CivicFocal", 2, 2, "LNK_D2_BazaarWestLoop", 0.46, (-5380, -680, 99), 0.0, 0),
        ("CivicFocal", 3, 3, "LNK_D3_GuildhallPromenade", 0.42, (1050, -23650, 0), 0.0, 0),
        ("CivicFocal", 4, 4, "LNK_D4_LanternStreetWest", 0.80, (9750, 8850, 180), 0.0, 0),       # CONN_D4_052 stone lion moved to MartialHall forecourt (off 7A!)
        ("CivicFocal", 5, 5, "LNK_D5_MidTerraceHutong", 0.68, (18950, 1200, 94), 0.0, 0),
        ("CivicFocal", 6, 6, "LNK_D6_ShrineProcession", 0.80, (-5550, 23780, 180), 0.0, 0),
        ("CivicFocal", 7, 1, "LNK_D1_WharfQuayNorth", 0.55, (-13250, 11850, 83), 0.0, 0),
        ("CivicFocal", 8, 2, "LNK_D2_NorthCanalNorthBank", 0.60, (740, -5240, 1), 0.0, 0),
        ("CivicFocal", 9, 3, "LNK_D3_CustomsAvenue", 0.14, (-4860, -18700, 90), 0.0, 0),          # Jianghu notice board in Customs Weighing Yard
        ("CivicFocal", 10, 4, "LNK_D4_TeahouseCrossSouth", 0.60, (9400, -3900, 270), 0.0, 0),    # CONN_D4_058 moved off 7A lane to Teahouse plaza edge
        ("CivicFocal", 11, 5, "LNK_D5_LowerHutong", 0.39, (17020, -10680, 94), 0.0, 0),
        ("CivicFocal", 12, 6, "LNK_D6_ShrineProcession", 0.80, (-4500, 23780, 180), 0.0, 0),
    ]


def _arcade_shelter(cid: str, variant: int, center: Tuple[int, int, int], yaw: int) -> Dict:
    """The net loft covers five bays. Its paving falls one cm at the west piers."""
    half_x, half_y, floor, top = (880, 480, -1, 436) if variant == 12 else (420, 260, 0, 380)
    return {
        "id": f"COV_{cid}",
        "ownerId": cid,
        "boxCm": geom.world_box_from_local(center, yaw, half_x, half_y, floor, min(top, 5900 - center[2])),
        "kind": "Arcade",
    }


def _emit_connectives(
    connectives_by_d: Dict[int, List[Dict[str, Any]]],
    cover_by_d: Dict[int, List[Dict[str, Any]]],
    occupied_polys: List[List[Tuple[float, float]]],
) -> None:
    corr_by_id = {c["id"]: c for c in _all_street_corridors()}
    specs = _connective_specs()
    used_centers: set[Tuple[int, int, int]] = set()
    for seq, (sub, var_i, d_num, link_id, frac, abs_xy_yaw, side_off, headroom) in enumerate(specs, start=1):
        corr = corr_by_id[link_id]
        if abs_xy_yaw is not None:
            cx, cy, yaw = abs_xy_yaw
        else:
            px, py, tx, ty = geom.sample_polyline_frac(corr["xy"], frac)
            yaw = int(round(math.degrees(math.atan2(ty, tx)))) % 360
            if side_off != 0.0:
                nx, ny = -ty, tx
                sign = 1.0 if side_off > 0 else -1.0
                off = corr["widthCm"] * 0.5 + abs(side_off)
                cx = int(round(px + nx * sign * off))
                cy = int(round(py + ny * sign * off))
            else:
                cx, cy = int(round(px)), int(round(py))
        cz = geom.terrain_elevation_cm(cx, cy, d_num)
        while (cx, cy, cz) in used_centers:
            cx += 30
            cz = geom.terrain_elevation_cm(cx, cy, d_num)
        used_centers.add((cx, cy, cz))

        if sub == "OverheadSpan":
            headroom = max(headroom, corr["headroomMinCm"] + 15)
        tree_bounds = [cx - 120, cy - 120, cx + 120, cy + 120] if (sub == "MasonryRetain" and var_i in (7, 8, 9)) else None
        cid = f"CONN_D{d_num}_{seq:03d}"
        connectives_by_d[d_num].append(
            {
                "id": cid,
                "districtId": sp.DISTRICTS[d_num - 1]["id"],
                "design": f"SM_Conn_{sub}_{var_i:02d}",
                "subfamily": sub,
                "linkId": corr["id"],
                "centerCm": [cx, cy, cz],
                "yawDeg": yaw % 360,
                "headroomClearCm": headroom,
                "treePitBoundsCm": tree_bounds,
            }
        )
        # Reserve solid non-straddling connectives so modular lots & stalls never intersect them.
        if sub in ("CourtyardWall", "CivicFocal", "MasonryRetain", "MarketArcade"):
            if sub == "CivicFocal":
                half_x, half_y = 140, 140
            elif sub == "MarketArcade":
                half_x, half_y = 430, 270
            elif sub == "MasonryRetain":
                half_x, half_y = (140, 140) if tree_bounds else (240, 100)
            else:
                half_x, half_y = 240, 90
            fp = [[-half_x, -half_y], [half_x, -half_y], [half_x, half_y], [-half_x, half_y]]
            occupied_polys.append(geom.world_footprint_corners((cx, cy, cz), yaw, fp, pad_cm=20.0))
        if sub == "MarketArcade":
            cover_by_d[d_num].append(_arcade_shelter(cid, var_i, (cx, cy, cz), yaw))


def _stall_slot_valid(
    geo: geom.TerrainGeography,
    d_num: int,
    cx: int,
    cy: int,
    yaw: int,
    corridors: Sequence[Dict[str, Any]],
    occupied_polys: Sequence[List[Tuple[float, float]]],
) -> bool:
    fp = [[-135, -95], [135, -95], [135, 95], [-135, 95]]
    zs: List[int] = []
    for sx, sy in geom.world_footprint_sample_points((cx, cy, 0), yaw, fp):
        if not geo.is_dry_land(sx, sy, 650.0, 550.0):
            return False
        cname, cdist, chw = geo.nearest_canal_info(sx, sy)
        min_canal = chw + (250.0 if cname == "Cross" else 250.0)
        if cdist < min_canal:
            return False
        for corr in corridors:
            d, _, _, _ = geom.project_to_polyline(float(sx), float(sy), corr["xy"])
            if d < corr["widthCm"] * 0.5 + 15.0:
                return False
        zs.append(geom.terrain_elevation_cm(sx, sy, d_num))
    if max(zs) - min(zs) > 22:
        return False
    cand_poly = geom.world_footprint_corners((cx, cy, 0), yaw, fp, pad_cm=20.0)
    for occ in occupied_polys:
        if geom.obb_overlap_sat(cand_poly, occ):
            return False
    return True


def _build_hub_stall_candidates(
    geo: geom.TerrainGeography,
    hub: Dict[str, Any],
    corr_by_id: Dict[str, Dict[str, Any]],
    all_corridors: Sequence[Dict[str, Any]],
) -> List[Tuple[int, int, int]]:
    hid = hub["id"]
    d_num = hub["district"]
    hcx, hcy = hub["center"]
    hhx, hhy = hub["half"]
    cands: List[Tuple[int, int, int]] = []

    if hid == "HUB_D1_01":
        # 2A: Curving fish-market & cargo stalls hugging the Twin-Ford arrival quay edge (facing East into quay).
        for py in range(-3400, 350, 310):
            coast = int(round(geo.coast_x_cm(py)))
            cands.append((coast + 880, py, 90))
        corr = corr_by_id[hub["link"]]
        clen = geom.polyline_length(corr["xy"])
        for s_cm in range(500, int(clen) - 400, 320):
            px, py, tx, ty = geom.sample_polyline_at(corr["xy"], float(s_cm))
            nx, ny = -ty, tx
            k = int(round(math.degrees(math.atan2(ty, tx)))) % 360
            for sd in (-1, 1):
                off = corr["widthCm"] * 0.5 + 135.0
                cands.append((int(round(px + nx * sd * off)), int(round(py + ny * sd * off)), (k if sd == 1 else k + 180) % 360))
    elif hid == "HUB_D2_01":
        # 4B: Continuous double-sided bazaar stalls flanking BOTH sides of LNK_D2_BazaarCenterLane + plaza rows.
        for x in range(-5000, -2450, 310):
            cands.append((x, -210, 180))
            cands.append((x, 490, 0))
        for x in range(-4900, -2450, 320):
            cands.append((x, 1180, 180))
            cands.append((x, 1880, 0))
        for x in range(-4900, -2450, 320):
            cands.append((x, -1100, 180))
            cands.append((x, -1650, 0))
    elif hid in ("HUB_D2_02", "HUB_D2_04"):
        # Continuous canal-bank market edge along BOTH curbs of NorthCanalNorthBank & SouthCanalNorthBank.
        corr = corr_by_id[hub["link"]]
        clen = geom.polyline_length(corr["xy"])
        for s_cm in range(450, int(clen) - 350, 290):
            px, py, tx, ty = geom.sample_polyline_at(corr["xy"], float(s_cm))
            nx, ny = -ty, tx
            k = int(round(math.degrees(math.atan2(ty, tx)))) % 360
            for sd in (-1, 1):
                for gap in (100.0, 130.0):
                    off = corr["widthCm"] * 0.5 + gap
                    cands.append((int(round(px + nx * sd * off)), int(round(py + ny * sd * off)), (k if sd == 1 else k + 180) % 360))
    elif hid == "HUB_D3_01":
        # D3 Customs Weighing Yard: flanking both sides of the central Customs approach.
        for py in range(-19050, -17150, 320):
            cands.append((-4980, py, 90))
            cands.append((-3420, py, 270))
            cands.append((-5420, py, 90))
            cands.append((-2980, py, 270))
    elif hid == "HUB_D3_02":
        # D3 Guildhall Forecourt: flanking both sides of the Guildhall promenade plaza.
        for px in range(1100, 4100, 340):
            cands.append((px, -23400, 180))
            cands.append((px, -24250, 0))
    elif hid == "HUB_D4_01":
        # 7A: Double-sided Lantern Dining & Night-Market Strip strictly in y in [-4200, +2000], clear of 1B junction.
        corr = corr_by_id[hub["link"]]
        for s_cm in range(9200, 15800, 310):
            px, py, tx, ty = geom.sample_polyline_at(corr["xy"], float(s_cm))
            nx, ny = -ty, tx
            k = int(round(math.degrees(math.atan2(ty, tx)))) % 360
            for sd in (-1, 1):
                off = corr["widthCm"] * 0.5 + 115.0
                cands.append((int(round(px + nx * sd * off)), int(round(py + ny * sd * off)), (k if sd == 1 else k + 180) % 360))
    elif hid == "HUB_D6_02":
        # 6A: Votive & incense stalls flanking BOTH sides of the Harbor Shrine processional stair & paifang.
        corr = corr_by_id[hub["link"]]
        clen = geom.polyline_length(corr["xy"])
        for s_cm in range(250, int(clen) - 180, 310):
            px, py, tx, ty = geom.sample_polyline_at(corr["xy"], float(s_cm))
            nx, ny = -ty, tx
            k = int(round(math.degrees(math.atan2(ty, tx)))) % 360
            for sd in (-1, 1):
                off = corr["widthCm"] * 0.5 + 135.0
                cands.append((int(round(px + nx * sd * off)), int(round(py + ny * sd * off)), (k if sd == 1 else k + 180) % 360))
    else:
        # Curb-aligned double-sided stalls along the hub's serving street + clean hub rows.
        corr = corr_by_id[hub["link"]]
        _, s_hub, _, _ = geom.project_to_polyline(float(hcx), float(hcy), corr["xy"])
        clen = geom.polyline_length(corr["xy"])
        s_lo = max(350.0, s_hub - max(hhx, hhy) - 1800.0)
        s_hi = min(clen - 350.0, s_hub + max(hhx, hhy) + 1800.0)
        s_cur = s_lo
        while s_cur <= s_hi:
            px, py, tx, ty = geom.sample_polyline_at(corr["xy"], s_cur)
            nx, ny = -ty, tx
            k = int(round(math.degrees(math.atan2(ty, tx)))) % 360
            for sd in (-1, 1):
                off = corr["widthCm"] * 0.5 + 135.0
                cands.append((int(round(px + nx * sd * off)), int(round(py + ny * sd * off)), (k if sd == 1 else k + 180) % 360))
            s_cur += 320.0
        for row_y in range(hcy - hhy + 220, hcy + hhy - 200, 340):
            for row_x in range(hcx - hhx + 220, hcx + hhx - 200, 340):
                cands.append((row_x, row_y, 90 if ((row_y // 340) % 2 == 0) else 270))

    # Fallback curb sweep along the hub's link if extra slots are needed.
    corr = corr_by_id[hub["link"]]
    clen = geom.polyline_length(corr["xy"])
    for s_cm in range(350, int(clen) - 300, 300):
        px, py, tx, ty = geom.sample_polyline_at(corr["xy"], float(s_cm))
        nx, ny = -ty, tx
        k = int(round(math.degrees(math.atan2(ty, tx)))) % 360
        for sd in (-1, 1):
            for gap in (135.0, 360.0):
                off = corr["widthCm"] * 0.5 + gap
                cands.append((int(round(px + nx * sd * off)), int(round(py + ny * sd * off)), (k if sd == 1 else k + 180) % 360))
    return cands


def _emit_stalls_and_scenes(
    geo: geom.TerrainGeography,
    occupied_polys: List[List[Tuple[float, float]]],
    lots_by_d: Dict[int, List[Dict[str, Any]]],
    stalls_by_d: Dict[int, List[Dict[str, Any]]],
    scenes_by_d: Dict[int, List[Dict[str, Any]]],
) -> None:
    all_corridors = _all_street_corridors(include_v0212=False, include_v0213=False, include_v0214=False)
    corr_by_id = {c["id"]: c for c in all_corridors}
    hubs_all = _all_hub_specs()
    stall_occ = list(occupied_polys)

    for d_info in sp.DISTRICTS:
        d_num, d_id = d_info["num"], d_info["id"]
        hubs = [h for h in hubs_all if h["district"] == d_num]
        cand_pools = {h["id"]: _build_hub_stall_candidates(geo, h, corr_by_id, all_corridors) for h in hubs}
        cand_idx = {h["id"]: 0 for h in hubs}
        base_stalls = d_info["stalls"] - d_info.get("additiveStalls", 0)

        for st_i in range(base_stalls):
            hub = hubs[st_i % len(hubs)]
            hid = hub["id"]
            pool = cand_pools[hid]
            chosen: Optional[Tuple[int, int, int]] = None
            while cand_idx[hid] < len(pool):
                cx, cy, yaw = pool[cand_idx[hid]]
                cand_idx[hid] += 1
                if _stall_slot_valid(geo, d_num, cx, cy, yaw, all_corridors, stall_occ):
                    chosen = (cx, cy, yaw)
                    break
            if chosen is None:
                # Search remaining district corridors for a guaranteed dry flat curb slot.
                for d_corr in (c for c in all_corridors if c["district"] == d_num):
                    clen = geom.polyline_length(d_corr["xy"])
                    for s_cm in range(350, int(clen) - 300, 280):
                        px, py, tx, ty = geom.sample_polyline_at(d_corr["xy"], float(s_cm))
                        nx, ny = -ty, tx
                        k = int(round(math.degrees(math.atan2(ty, tx)))) % 360
                        for sd in (-1, 1):
                            off = d_corr["widthCm"] * 0.5 + 115.0
                            fx, fy = int(round(px + nx * sd * off)), int(round(py + ny * sd * off))
                            fyaw = (k if sd == 1 else k + 180) % 360
                            if _stall_slot_valid(geo, d_num, fx, fy, fyaw, all_corridors, stall_occ):
                                chosen = (fx, fy, fyaw)
                                break
                        if chosen is not None:
                            break
                    if chosen is not None:
                        break
            if chosen is None:
                raise RuntimeError(f"Failed to place dry flat stall STL_D{d_num}_{st_i + 1:03d}")
            cx, cy, yaw = chosen
            stall_occ.append(geom.world_footprint_corners((cx, cy, 0), yaw, [[-135, -95], [135, -95], [135, 95], [-135, 95]], pad_cm=20.0))
            cz = geom.terrain_elevation_cm(cx, cy, d_num)
            is_steam = (d_num in (1, 2, 4)) and (st_i % 4 == 0)
            stalls_by_d[d_num].append(
                {
                    "id": f"STL_D{d_num}_{st_i + 1:03d}",
                    "districtId": d_id,
                    "hubId": hid,
                    "linkId": hub["link"],
                    "design": f"SM_Trade_Stall_{(st_i % 36) + 1:02d}",
                    "centerCm": [cx, cy, cz],
                    "yawDeg": yaw % 360,
                    "canopyBoxCm": [cx - 140, cy - 120, cz + 210, cx + 140, cy + 120, cz + 290],
                    "steamSource": is_steam,
                    "walkLaneClearCm": 220 + (st_i % 4) * 25,
                }
            )

        # Prioritize hero corridor & OpenStorefront lots for outdoor activity scenes.
        mod_lots = [l for l in lots_by_d[d_num] if l["kind"] == "Modular"]
        mod_lots.sort(
            key=lambda l: (
                0 if l["apertureKind"] == "OpenStorefront" else 1,
                0 if l["streetLinkId"] in (
                    "LNK_D1_WharfQuayCenter", "LNK_D2_BazaarWestLoop", "LNK_D2_NorthCanalNorthBank",
                    "LNK_D2_SouthCanalNorthBank", "LNK_D3_CustomsAvenue", "LNK_D4_LanternStreetWest",
                    "LNK_D5_MidTerraceHutong", "LNK_D6_PilgrimStairway",
                ) else 1,
                l["id"],
            )
        )
        base_scenes = d_info["scenes"] - d_info.get("additiveScenes", 0)
        for sc_i in range(1, base_scenes + 1):
            host_lot = mod_lots[(sc_i - 1) % len(mod_lots)]
            hcx, hcy, hcz = host_lot["centerCm"]
            hy = max(abs(pt[1]) for pt in host_lot["footprintCm"])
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
            front_pt = geom.local_to_world((hcx, hcy, hcz), host_lot["yawDeg"], (0, -(hy + 120), 0))
            scenes_by_d[d_num].append(
                {
                    "id": sc_id,
                    "lotId": host_lot["id"],
                    "linkId": host_lot["streetLinkId"],
                    "centerCm": front_pt,
                    "yawDeg": host_lot["yawDeg"],
                    "activity": sp.SCENE_ACTIVITIES[(d_num * 3 + sc_i) % len(sp.SCENE_ACTIVITIES)],
                    "items": items,
                }
            )


def _emit_additive_district_entities(
    d_num: int,
    d_id: str,
    buildings: Sequence[Dict[str, Any]],
    connectives: Sequence[Tuple[str, str, int, str, Tuple[int, ...], int, int]],
    stalls: Sequence[Tuple[str, str, str, int, Tuple[int, int, int], int, bool, int]],
    scenes: Sequence[Tuple[str, str, str, Tuple[int, int, int], int, str]],
    scene_start_offset: int,
    preset_cursor: List[int],
    tables: Dict[str, Dict[int, List[Dict[str, Any]]]],
) -> int:
    """Append additive district buildings, connectives, stalls, and scenes without perturbing baseline IDs."""
    lots_by_d = tables["lots"]
    spaces_by_d = tables["spaces"]
    cover_by_d = tables["cover"]
    links_by_d = tables["links"]
    doors_by_d = tables["doors"]
    connectives_by_d = tables["connectives"]
    stalls_by_d = tables["stalls"]
    scenes_by_d = tables["scenes"]
    means_tiers = ("Modest", "Working", "Prosperous", "Merchant")
    upkeep_tiers = ("Weathered", "LivedIn", "Maintained", "Refurbished")
    added_rooms = 0

    for spec in buildings:
        bid = spec["id"]
        b_idx = int(bid.rsplit("_", 1)[1])
        d_idx = spec["d_idx"]
        if d_num == 3 and d_idx in EAST_RIM_TYPES:
            t_info = EAST_RIM_TYPES[d_idx]
        elif d_num == 4 and d_idx in COURT_TYPES:
            t_info = COURT_TYPES[d_idx]
        else:
            t_info = spec.get("type") or sp.TYPOLOGY_BY_DESIGN_INDEX[d_idx]
        hx, hy = t_info["half"]
        fp = [[-hx, -hy], [hx, -hy], [hx, hy], [-hx, hy]]
        cx, cy, cz = spec["centerCm"]
        yaw = int(spec["yawDeg"]) % 360
        is_sf = spec["apertureKind"] == "OpenStorefront"

        lots_by_d[d_num].append(
            {
                "id": bid,
                "kind": "Modular",
                "districtId": d_id,
                "design": f"SM_Kit_D{d_num}_{d_idx:02d}",
                "typology": t_info["typology"],
                "centerCm": [cx, cy, cz],
                "yawDeg": yaw,
                "footprintCm": fp,
                "apertureKind": spec["apertureKind"],
                "storefrontFrame": spec["storefrontFrame"] if is_sf else None,
                "streetLinkId": spec["streetLinkId"],
                "use": spec["use"],
                "means": means_tiers[geom.digest_int(bid + ":m", len(means_tiers))],
                "upkeep": upkeep_tiers[geom.digest_int(bid + ":u", len(upkeep_tiers))],
                "windowLitMask": 1 + geom.digest_int(bid + ":lit", 63),
                "detailId": f"DTL_{bid}",
            }
        )

        p0_idx = (preset_cursor[0] // 4) % len(sp.ROOM_PURPOSES)
        # Each fitted shop names its ground layout. Removing a premise
        # must not move the next household into another room template.
        if "groundLayout" in spec:
            l0_idx = sp.LAYOUT_LETTERS.index(spec["groundLayout"])
        else:
            l0_idx = preset_cursor[0] % 4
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
            purpose = sp.ROOM_PURPOSES[p_i]
            if fl == 0 and spec.get("groundPurpose"):
                purpose = spec["groundPurpose"]
            elif fl == 1 and spec.get("upperPurpose"):
                purpose = spec["upperPurpose"]
            elif fl == 2 and spec.get("thirdPurpose"):
                purpose = spec["thirdPurpose"]
            spaces_by_d[d_num].append(
                {
                    "id": sp_id,
                    "buildingId": bid,
                    "floor": fl,
                    "purpose": purpose,
                    "layout": sp.LAYOUT_LETTERS[l_i],
                    "anchorCm": [0, 0, z0],
                    "yawDeg": 0,
                    "clearBoxCm": [-clear_w // 2, -clear_d // 2, z0, clear_w // 2, clear_d // 2, z0 + 340],
                    "hasOpenFrontCounter": bool(is_sf and fl == 0),
                    "stairLinkId": stair_id,
                    "detailId": f"DTL_{sp_id}",
                }
            )
            added_rooms += 1

        _emit_modular_cover_door_air(
            d_num, bid, b_idx, (cx, cy, cz), yaw, hx, hy, t_info, is_sf,
            cover_by_d, doors_by_d, links_by_d,
            entry_hinge_sign=spec.get("entryHingeSign"),
            entry_variant=spec.get("entryVariant"),
        )
        if "upperScreen" in spec:
            screen = doors_by_d[d_num][-1]
            if screen["doorId"] != f"{bid}_UpperDoor_01":
                raise ValueError(f"{bid}: fitted screen requires an upper sliding door")
            screen["locationCm"] = geom.local_to_world((cx, cy, cz), yaw, spec["upperScreen"])
            screen["hingeSign"] = -1

    for cid, sub, var_i, link_id, center_t, yaw_deg, headroom in connectives:
        cx, cy = int(center_t[0]), int(center_t[1])
        cz = int(center_t[2]) if len(center_t) == 3 else geom.terrain_elevation_cm(cx, cy, d_num)
        yaw = yaw_deg % 360
        connectives_by_d[d_num].append(
            {
                "id": cid,
                "districtId": d_id,
                "design": f"SM_Conn_{sub}_{var_i:02d}",
                "subfamily": sub,
                "linkId": link_id,
                "centerCm": [cx, cy, cz],
                "yawDeg": yaw,
                "headroomClearCm": headroom,
                "treePitBoundsCm": None,
            }
        )
        if sub == "MarketArcade":
            cover_by_d[d_num].append(_arcade_shelter(cid, var_i, (cx, cy, cz), yaw))

    for st_id, hub_id, link_id, design_num, center_xyz, yaw_deg, is_steam, lane_cm in stalls:
        cx, cy, cz = center_xyz
        stalls_by_d[d_num].append(
            {
                "id": st_id,
                "districtId": d_id,
                "hubId": hub_id,
                "linkId": link_id,
                "design": f"SM_Trade_Stall_{design_num:02d}",
                "centerCm": [cx, cy, cz],
                "yawDeg": yaw_deg % 360,
                "canopyBoxCm": [cx - 140, cy - 120, cz + 210, cx + 140, cy + 120, cz + 290],
                "steamSource": is_steam,
                "walkLaneClearCm": lane_cm,
            }
        )

    for sc_offset, (sc_id, lot_id, link_id, center_xyz, yaw_deg, activity) in enumerate(scenes, start=scene_start_offset):
        items = [
            {
                "variant": sp.SCENE_VARIANTS[(sc_offset * 3 + it_i + d_num) % len(sp.SCENE_VARIANTS)],
                "offsetCm": [(it_i - 1) * 75, (it_i % 2) * 60, 0],
                "yawDeg": (it_i * 45) % 180,
                "supportId": "Ground" if it_i < 2 else f"{sc_id}_Item_0",
            }
            for it_i in range(4)
        ]
        scenes_by_d[d_num].append(
            {
                "id": sc_id,
                "lotId": lot_id,
                "linkId": link_id,
                "centerCm": list(center_xyz),
                "yawDeg": yaw_deg % 360,
                "activity": activity,
                "items": items,
            }
        )

    return added_rooms


def _emit_d2_v0212_additions(
    preset_cursor: List[int],
    tables: Dict[str, Dict[int, List[Dict[str, Any]]]],
) -> int:
    """Append v0.2.12 additive D2 rows after baseline compilation so BLD_D2_001..081 and D1/D3-D6 stay bit-identical."""
    return _emit_additive_district_entities(
        2, sp.DISTRICTS[1]["id"],
        sp.D2_V0212_BUILDINGS, sp.D2_V0212_CONNECTIVES, sp.D2_V0212_STALLS, sp.D2_V0212_SCENES, 33,
        preset_cursor, tables,
    )


def _reseat_lots_z(
    d_num: int,
    reseat_map: Dict[str, int],
    tables: Dict[str, Dict[int, List[Dict[str, Any]]]],
    *,
    update_hosted_scenes: bool = False,
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]], Dict[str, List[Dict[str, Any]]]]:
    """Atomically reseat lot Z along with its doors, cover box, overhead air link, and optional hosted scenes."""
    lot_by_id = {lot["id"]: lot for lot in tables["lots"][d_num]}
    cov_by_id = {cov["id"]: cov for cov in tables["cover"][d_num]}
    lnk_by_id = {lnk["id"]: lnk for lnk in tables["links"][d_num]}
    doors_by_bld: Dict[str, List[Dict[str, Any]]] = {}
    for door in tables["doors"][d_num]:
        doors_by_bld.setdefault(door["buildingId"], []).append(door)
    scenes_by_bld: Dict[str, List[Dict[str, Any]]] = {}
    if update_hosted_scenes:
        for scene in tables["scenes"][d_num]:
            scenes_by_bld.setdefault(scene["lotId"], []).append(scene)

    for bid, new_z in reseat_map.items():
        if bid not in lot_by_id:
            continue
        lot = lot_by_id[bid]
        dz = new_z - lot["centerCm"][2]
        d_idx = int(lot["design"].rsplit("_", 1)[1])
        t_info = sp.TYPOLOGY_BY_DESIGN_INDEX[d_idx]
        hx, hy = t_info["half"]
        cx, cy = lot["centerCm"][0], lot["centerCm"][1]
        yaw = lot["yawDeg"]
        lot["centerCm"][2] = new_z
        for door in doors_by_bld.get(bid, ()):
            door["locationCm"][2] += dz
        for scene in scenes_by_bld.get(bid, ()):
            scene["centerCm"][2] += dz
        roof_z = min(t_info["height"], 5900 - new_z)
        cov_by_id[f"COV_{bid}"]["boxCm"] = geom.world_box_from_local((cx, cy, new_z), yaw, hx, hy, 0, roof_z)
        air_exit = geom.local_to_world((cx, cy, new_z), yaw, (0, -hy - 100, min(520, roof_z - 20)))
        lnk_by_id[f"LNK_Air_{bid}"]["pointsCm"] = [air_exit, [air_exit[0], air_exit[1], sp.OVERHEAD_LANE_Z_CM]]
    return lot_by_id, cov_by_id, lnk_by_id, doors_by_bld


def _apply_d5_v0213_repairs_and_additions(
    preset_cursor: List[int],
    tables: Dict[str, Dict[int, List[Dict[str, Any]]]],
) -> int:
    """Apply v0.2.13 D5 spatial repairs and append additive D5 rows after D2 additions (DEC-139..141)."""
    d_num = 5
    d_id = sp.DISTRICTS[4]["id"]
    links_by_d = tables["links"]
    stalls_by_d = tables["stalls"]
    scenes_by_d = tables["scenes"]

    # 1. Level LNK_D5_MidTerraceHutong control nodes and HUB_D5_02 datum.
    for lnk in links_by_d[d_num]:
        if lnk["id"] == "LNK_D5_MidTerraceHutong":
            for node_idx, new_z in sp.D5_V0213_MID_TERRACE_NODE_Z.items():
                lnk["pointsCm"][node_idx][2] = new_z
        elif lnk["id"] == "HUB_D5_02":
            lnk["centerCm"][2] = sp.D5_V0213_HUB_02_Z
            for pt in lnk["pointsCm"]:
                pt[2] = sp.D5_V0213_HUB_02_Z

    # 2. Reseat 20 cliff-perched lots (19 non-courtyard + owner-authorized BLD_D5_045 +90 cm bench).
    lot_by_id, cov_by_id, lnk_by_id, doors_by_bld = _reseat_lots_z(d_num, sp.D5_V0213_RESEAT_Z, tables)

    # 3. Relocate & re-orient BLD_D5_057 into CONN_D5_017's southern bamboo courtyard.
    reloc = sp.D5_V0213_BLD_057_RELOC
    b57_id = reloc["id"]
    b57 = lot_by_id[b57_id]
    b57_d_idx = int(b57["design"].rsplit("_", 1)[1])
    b57_t = sp.TYPOLOGY_BY_DESIGN_INDEX[b57_d_idx]
    b57_hx, b57_hy = b57_t["half"]
    b57_cx, b57_cy, b57_cz = reloc["centerCm"]
    b57_yaw = int(reloc["yawDeg"]) % 360
    b57["centerCm"] = [b57_cx, b57_cy, b57_cz]
    b57["yawDeg"] = b57_yaw
    b57["streetLinkId"] = reloc["streetLinkId"]
    b57_roof_z = min(b57_t["height"], 5900 - b57_cz)
    cov_by_id[f"COV_{b57_id}"]["boxCm"] = geom.world_box_from_local(
        (b57_cx, b57_cy, b57_cz), b57_yaw, b57_hx, b57_hy, 0, b57_roof_z
    )
    for door in doors_by_bld.get(b57_id, ()):
        door["locationCm"] = geom.local_to_world((b57_cx, b57_cy, b57_cz), b57_yaw, (0, -b57_hy, 0))
        door["yawDeg"] = b57_yaw
    b57_air = geom.local_to_world((b57_cx, b57_cy, b57_cz), b57_yaw, (0, -b57_hy - 100, min(520, b57_roof_z - 20)))
    lnk_by_id[f"LNK_Air_{b57_id}"]["pointsCm"] = [b57_air, [b57_air[0], b57_air[1], sp.OVERHEAD_LANE_Z_CM]]

    # 4. Relocate 7 HUB_D5_02 even stalls organically into the leveled central court.
    for stall in stalls_by_d[d_num]:
        if stall["id"] in sp.D5_V0213_RELOCATED_STALLS:
            (sx, sy, sz), syaw = sp.D5_V0213_RELOCATED_STALLS[stall["id"]]
            stall["centerCm"] = [sx, sy, sz]
            stall["yawDeg"] = syaw % 360
            stall["canopyBoxCm"] = [sx - 140, sy - 120, sz + 210, sx + 140, sy + 120, sz + 290]

    # 5. Re-theme 9 misplaced inland dock/customs scenes and reseat Z on all 8 cliff-hosted scenes.
    for scene in scenes_by_d[d_num]:
        sid = scene["id"]
        if sid in sp.D5_V0213_RETHEMED_SCENES:
            scene["activity"] = sp.D5_V0213_RETHEMED_SCENES[sid]
        if sid in sp.D5_V0213_SCENE_RESEAT_Z:
            scene["centerCm"][2] = sp.D5_V0213_SCENE_RESEAT_Z[sid]

    # 6. Append +18 buildings, +14 connectives, +10 stalls, and +20 scenes.
    return _emit_additive_district_entities(
        d_num, d_id,
        sp.D5_V0213_BUILDINGS, sp.D5_V0213_CONNECTIVES, sp.D5_V0213_STALLS, sp.D5_V0213_SCENES, 25,
        preset_cursor, tables,
    )


def _apply_v0214_repairs_and_additions(
    preset_cursor: List[int],
    tables: Dict[str, Dict[int, List[Dict[str, Any]]]],
) -> int:
    """Apply v0.2.14 city-wide spatial repairs and append additive D1-D6 rows strictly after v0.2.13 (DEC-144..146)."""
    connectives_by_d = tables["connectives"]
    stalls_by_d = tables["stalls"]
    scenes_by_d = tables["scenes"]

    # 1. Relocate overhanging D5 scholar stone well CONN_D5_053 onto flat HUB_D5_02 flagstones.
    for d_num in range(1, 7):
        for conn in connectives_by_d[d_num]:
            if conn["id"] in sp.V0214_CONN_RELOC:
                conn["centerCm"] = list(sp.V0214_CONN_RELOC[conn["id"]])

    # 2. Reseat 10 stepped lots within <= 25 cm of street grade (atomic lot/door/cover/air/hosted-scene Z).
    for d_num in range(1, 7):
        _reseat_lots_z(d_num, sp.V0214_RESEAT_Z, tables, update_hosted_scenes=True)

    # 3. Relocate 20 unprotected robotic hub stalls organically (updating canopyBoxCm from new centerCm).
    for d_num in range(1, 7):
        for stall in stalls_by_d[d_num]:
            if stall["id"] in sp.V0214_RELOCATED_STALLS:
                (sx, sy, sz), syaw = sp.V0214_RELOCATED_STALLS[stall["id"]]
                stall["centerCm"] = [sx, sy, sz]
                stall["yawDeg"] = syaw % 360
                stall["canopyBoxCm"] = [sx - 140, sy - 120, sz + 210, sx + 140, sy + 120, sz + 290]

    # 4. Re-theme 13 misplaced inland dock/customs scenes across D3, D4, D6.
    for d_num in range(1, 7):
        for scene in scenes_by_d[d_num]:
            if scene["id"] in sp.V0214_RETHEMED_SCENES:
                scene["activity"] = sp.V0214_RETHEMED_SCENES[scene["id"]]

    # 5. Append +58 buildings, +43 connectives (+7 MarketArcade_11 cover boxes), +54 stalls, and +80 scenes.
    added_rooms = 0
    for d_info in sp.DISTRICTS:
        d_num = d_info["num"]
        added_rooms += _emit_additive_district_entities(
            d_num,
            d_info["id"],
            sp.V0214_BUILDINGS_BY_DISTRICT[d_num],
            sp.V0214_CONNECTIVES_BY_DISTRICT[d_num],
            sp.V0214_STALLS_BY_DISTRICT[d_num],
            sp.V0214_SCENES_BY_DISTRICT[d_num],
            len(scenes_by_d[d_num]) + 1,
            preset_cursor,
            tables,
        )
    return added_rooms


def _apply_v0216_d3_repairs_and_additions(
    preset_cursor: List[int],
    tables: Dict[str, Dict[int, List[Dict[str, Any]]]],
) -> int:
    """Apply v0.2.16 D3 spatial/purpose repairs and additive rows strictly after v0.2.14 (DEC-152, DEC-153)."""
    d_num = 3
    d_id = sp.DISTRICTS[2]["id"]

    # 1. Overhaul 13 existing D3 trade ground-floor room purposes (zero residual Bedroom/domestic trade shops).
    for space in tables["spaces"][d_num]:
        if space["floor"] == 0 and space["buildingId"] in sp.V0216_D3_GROUND_PURPOSE_OVERRIDES:
            space["purpose"] = sp.V0216_D3_GROUND_PURPOSE_OVERRIDES[space["buildingId"]]

    # 2. Relocate CONN_D3_103 (SM_Conn_Paifang_07) 16 m east resolving PROBE2-03 wall clip.
    for conn in tables["connectives"][d_num]:
        if conn["id"] in sp.V0216_D3_CONN_RELOC:
            conn["centerCm"] = list(sp.V0216_D3_CONN_RELOC[conn["id"]])

    # 3. Append +8 infill lots (BLD_D3_051-058), +4 connectives (incl. COV_CONN_D3_109), +6 stalls, and +8 scenes.
    return _emit_additive_district_entities(
        d_num,
        d_id,
        sp.V0216_D3_BUILDINGS,
        sp.V0216_D3_CONNECTIVES,
        sp.V0216_D3_STALLS,
        sp.V0216_D3_SCENES,
        len(tables["scenes"][d_num]) + 1,
        preset_cursor,
        tables,
    )


def _fit_lantern_screens(tables: Dict[str, Dict[int, List[Dict[str, Any]]]]) -> None:
    """Keep the upper doorway clear of the west stair guard in the deep shops."""
    # Run after all additions so both the original party row and its infill
    # use the same kit socket. Rotate before rounding to whole world cm.
    shops = {lot["id"]: lot for lot in tables["lots"][4] if lot["design"] in ("SM_Kit_D4_03", "SM_Kit_D4_16")}
    for door in tables["doors"][4]:
        lot = shops.get(door["buildingId"])
        if lot is not None and door["doorId"].endswith("_UpperDoor_01"):
            door["locationCm"] = geom.local_to_world(lot["centerCm"], lot["yawDeg"], (40, 140, 360))
            door["hingeSign"] = -1  # the longer pocket is now on the west


def generate_layout_files(repo_root: Optional[Path] = None) -> Dict[str, bytes]:
    """Deterministically compile all Shuangjin v3 data files in memory."""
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
    _emit_connectives(connectives_by_d, cover_by_d, occupied_polys)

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
    _emit_stalls_and_scenes(geo, occupied_polys, lots_by_d, stalls_by_d, scenes_by_d)
    city_tables = {
        "lots": lots_by_d, "spaces": spaces_by_d, "cover": cover_by_d, "links": links_by_d,
        "doors": doors_by_d, "connectives": connectives_by_d, "stalls": stalls_by_d, "scenes": scenes_by_d,
    }
    modular_room_count += _emit_d2_v0212_additions(preset_cursor, city_tables)
    modular_room_count += _apply_d5_v0213_repairs_and_additions(preset_cursor, city_tables)
    modular_room_count += _apply_v0214_repairs_and_additions(preset_cursor, city_tables)
    modular_room_count += _apply_v0216_d3_repairs_and_additions(preset_cursor, city_tables)
    # Only the four houses at Shrine East Cross. Leave the preset cursor
    # and district assignments of every earlier phase undisturbed.
    modular_room_count += _emit_additive_district_entities(
        6, sp.DISTRICTS[5]["id"], sp.V0218C_D6_BUILDINGS, (), (), (),
        len(scenes_by_d[6]) + 1, preset_cursor.copy(), city_tables,
    )
    # Both expansions started at the same preset position after SJ0216.
    # Keep the two rotations independent to preserve each issued room.
    court_cursor = preset_cursor.copy()
    modular_room_count += _emit_additive_district_entities(
        3, sp.DISTRICTS[2]["id"], EAST_RIM_BUILDINGS, (), (), (),
        len(scenes_by_d[3]) + 1, court_cursor, city_tables,
    )
    modular_room_count += _emit_additive_district_entities(
        4, sp.DISTRICTS[3]["id"], COURT_BUILDINGS, (), (), (),
        len(scenes_by_d[4]) + 1, court_cursor, city_tables,
    )
    # Append after all earlier districts have consumed their preset rotations.
    modular_room_count += _emit_additive_district_entities(
        2, "D2_CanalMarket", sp.D2_CARTWAY_LOTS, (), (), (), 0, preset_cursor, city_tables
    )
    modular_room_count += _emit_additive_district_entities(
        1, "D1_TwinFordWharves", sp.D1_SHIPYARD_LOTS, (), (), (), 0, preset_cursor, city_tables
    )
    modular_room_count += _emit_additive_district_entities(
        1, "D1_TwinFordWharves", sp.WHARF_LOTS, sp.RECEIVING_BAYS, (), (), 0, preset_cursor, city_tables
    )
    _fit_lantern_screens(city_tables)
    # Keep the original reservations while drawing lots. Fit the laundry stair
    # on the straight between 047 and 048, clear of the elder's room at 043.
    stair = next(c for c in connectives_by_d[5] if c["id"] == "CONN_D5_043")
    stair.update(centerCm=[19297, -13978, 1733], yawDeg=85)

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
        f"standing={sp.CITY_CENSUS['Standing']} openStorefronts={sp.CITY_CENSUS['Fronts']} "
        f"rooms={sp.CITY_CENSUS['Spaces']} doors={sp.CITY_CENSUS['Doors']} "
        "connectives=134 stalls=290 scenes=250 berths=84 art023=25"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
