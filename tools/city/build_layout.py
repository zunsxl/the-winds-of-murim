#!/usr/bin/env python3
"""Deterministic v0.2.1 Shuangjin Proper city layout compiler and validator (ARCH-001).

Generates and validates bounded v2 indexed city data under Content/Data/:
  - ShuangjinBuildings.json (v2 index -> Lots, Spaces, Cover, Links, Berths, Scenes)
  - ShuangjinDoors.json     (v2 index -> Doors)
  - ShuangjinMotion.json    (v1 motion parameters)
  - SJ_<kind>_D<1..6>_<01..32>.json (<= 65536 bytes each, SHA-256 indexed)

Usage:
  python3 tools/city/build_layout.py --check
  python3 tools/city/build_layout.py --write
  python3 tools/city/build_layout.py --check-sources
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

SEED = 108021
REVISION = 20260401
MAX_FILE_BYTES = 65536
TARGET_PAGE_BYTES = 54000
MAX_ROWS_PER_PAGE = 256
MAX_TOTAL_PAGES = 256
MAX_COVER_BOXES = 4096
MAX_COVER_PER_CELL = 32
SHELTER_MIN_X = -26400
SHELTER_MAX_X = 24800
SHELTER_MIN_Y = -28800
SHELTER_MAX_Y = 28800
SHELTER_CELL_CM = 800
SHELTER_COLS = 64
SHELTER_ROWS = 72
ID_RE = re.compile(r"^[A-Za-z0-9_]{1,64}$")

DISTRICTS: Tuple[Dict[str, Any], ...] = (
    {
        "num": 1,
        "id": "D1_TwinFordWharves",
        "minX": -25000,
        "maxX": -8600,
        "minY": -27400,
        "maxY": 15400,
        "baseZ": 200,
        "modular": 31,
        "scenes": 12,
        "uses": ("FreightDepot", "NetMending", "Shipwright", "CargoClerk", "WharfStore", "RopeMaker", "FishCuring", "SailLoft"),
        "waterSetting": "ShelteredHarbor",
    },
    {
        "num": 2,
        "id": "D2_CanalMarket",
        "minX": -7600,
        "maxX": 6000,
        "minY": -14000,
        "maxY": 15400,
        "baseZ": 320,
        "modular": 51,
        "scenes": 16,
        "uses": ("SilkShop", "SpiceMerchant", "GrainDealer", "CeramicShop", "TeaMerchant", "Tailor", "Bookbinder", "Apothecary"),
        "waterSetting": "MainCanal",
    },
    {
        "num": 3,
        "id": "D3_GuildCustoms",
        "minX": -7600,
        "maxX": 14400,
        "minY": -27400,
        "maxY": -15000,
        "baseZ": 560,
        "modular": 26,
        "scenes": 8,
        "uses": ("BrokerOffice", "ManifestClerk", "AssayRoom", "GuildChamber", "Notary", "BondedVault", "CourierPost", "CustomsAnnex"),
        "waterSetting": "BridgeCrossing",
    },
    {
        "num": 4,
        "id": "D4_LanternTeahouse",
        "minX": 7000,
        "maxX": 14400,
        "minY": -14000,
        "maxY": 15400,
        "baseZ": 860,
        "modular": 34,
        "scenes": 12,
        "uses": ("TeaParlor", "NoodleHouse", "WineTavern", "LanternCraft", "GuestInn", "MusicSalon", "SweetShop", "CalligraphyShop"),
        "waterSetting": "MainCanal",
    },
    {
        "num": 5,
        "id": "D5_TerracedResidential",
        "minX": 15400,
        "maxX": 23000,
        "minY": -27400,
        "maxY": 15400,
        "baseZ": 1600,
        "modular": 76,
        "scenes": 16,
        "uses": ("FamilyHouse", "WeaverHome", "ScholarStudy", "ElderCourt", "TailorHome", "GardenHouse", "ArtisanHome", "CourtyardDwelling"),
        "waterSetting": "NarrowResidentialCanal",
    },
    {
        "num": 6,
        "id": "D6_HarborShrine",
        "minX": -24800,
        "maxX": 22800,
        "minY": 16600,
        "maxY": 27200,
        "baseZ": 1900,
        "modular": 15,
        "scenes": 8,
        "uses": ("IncenseShop", "PilgrimRest", "VotiveWorkshop", "ShrineKitchen", "BellKeeper", "ScriptureRoom", "FlowerStallHouse", "WatchQuarters"),
        "waterSetting": "OpenEstuary",
    },
)

ROOM_PURPOSES: Tuple[str, ...] = (
    "Bedroom",
    "Kitchen",
    "FamilyLiving",
    "PrivateStudy",
    "MerchantShop",
    "TeaParlor",
    "InnGuestroom",
    "Dining",
    "Warehouse",
    "Workshop",
    "StorageLoft",
    "DockWorkroom",
    "AdminOffice",
    "Archive",
    "AncestralHall",
    "ShrineChamber",
)
LAYOUT_LETTERS: Tuple[str, ...] = ("A", "B", "C", "D")

DOOR_VARIANTS: Dict[str, Dict[str, float]] = {
    "SingleHinged": {
        "durationSec": 0.55,
        "openAngleDeg": 105.0,
        "slideDistanceCm": 0.0,
        "clearWidthCm": 170.0,
        "clearHeightCm": 255.0,
    },
    "DoubleHinged": {
        "durationSec": 0.55,
        "openAngleDeg": 105.0,
        "slideDistanceCm": 0.0,
        "clearWidthCm": 240.0,
        "clearHeightCm": 290.0,
    },
    "SlidingLattice": {
        "durationSec": 0.45,
        "openAngleDeg": 0.0,
        "slideDistanceCm": 165.0,
        "clearWidthCm": 175.0,
        "clearHeightCm": 250.0,
    },
    "CourtyardGate": {
        "durationSec": 0.75,
        "openAngleDeg": 100.0,
        "slideDistanceCm": 0.0,
        "clearWidthCm": 280.0,
        "clearHeightCm": 310.0,
    },
}
DOOR_VARIANT_NAMES: Tuple[str, ...] = ("SingleHinged", "DoubleHinged", "SlidingLattice", "CourtyardGate")

LANDMARK_SPECS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "LM_BlackMarketDen",
        "district": 1,
        "design": "SM_Landmark_BlackMarketDen",
        "center": [-12400, 11200, 200],
        "yaw": 180,
        "half": (1400, 1100),
        "height": 760,
        "use": "SmugglerTrade",
        "spaces": [
            ("DockApproach", "DockWorkroom", 0, (0, -800, 0), (400, 360, 340)),
            ("TradeChamber", "MerchantShop", 0, (0, 0, 0), (800, 600, 380)),
            ("FreightAlcoves", "Warehouse", 0, (-600, 400, 0), (480, 420, 340)),
            ("PrivateRoom", "PrivateStudy", 1, (400, 200, 380), (460, 400, 340)),
        ],
    },
    {
        "id": "LM_CanalWarehouse",
        "district": 2,
        "design": "SM_Landmark_CanalWarehouse",
        "center": [-4800, -10800, 320],
        "yaw": 0,
        "half": (1600, 1200),
        "height": 840,
        "use": "BulkFreight",
        "spaces": [
            ("LoadingPlatform", "DockWorkroom", 0, (0, -900, 0), (700, 380, 360)),
            ("StorageBays", "Warehouse", 0, (0, 0, 0), (1100, 720, 400)),
            ("HoistArea", "Workshop", 0, (600, 300, 0), (440, 440, 400)),
            ("UpperStore", "StorageLoft", 1, (0, 100, 400), (1000, 620, 360)),
        ],
    },
    {
        "id": "LM_PortGuildhall",
        "district": 3,
        "design": "SM_Landmark_PortGuildhall",
        "center": [-3200, -21400, 560],
        "yaw": 0,
        "half": (1700, 1300),
        "height": 900,
        "use": "MerchantGuild",
        "spaces": [
            ("EntranceCourt", "AdminOffice", 0, (0, -900, 0), (760, 460, 360)),
            ("ReceptionHall", "AncestralHall", 0, (0, -100, 0), (960, 640, 420)),
            ("CouncilChamber", "AdminOffice", 1, (0, 200, 420), (840, 560, 380)),
            ("AdminOffices", "Archive", 1, (640, -100, 420), (460, 440, 340)),
        ],
    },
    {
        "id": "LM_CustomsHouse",
        "district": 3,
        "design": "SM_Landmark_CustomsHouse",
        "center": [7800, -21400, 560],
        "yaw": 180,
        "half": (1600, 1200),
        "height": 860,
        "use": "MaritimeCustoms",
        "spaces": [
            ("InspectionYard", "DockWorkroom", 0, (0, -860, 0), (800, 440, 360)),
            ("DeclarationCounters", "AdminOffice", 0, (0, -120, 0), (880, 520, 380)),
            ("WeighingScales", "Warehouse", 0, (-560, 360, 0), (460, 420, 360)),
            ("RecordsArchive", "Archive", 1, (200, 200, 380), (760, 520, 360)),
        ],
    },
    {
        "id": "LM_GrandTeahouse",
        "district": 4,
        "design": "SM_Landmark_GrandTeahouse",
        "center": [10400, -7600, 860],
        "yaw": -90,
        "half": (1600, 1400),
        "height": 1120,
        "use": "GrandTeahouseInn",
        "spaces": [
            ("Atrium", "TeaParlor", 0, (0, 0, 0), (960, 760, 720)),
            ("ClothStage", "Dining", 0, (0, 520, 0), (540, 360, 420)),
            ("DiningGalleries", "Dining", 1, (0, -200, 380), (880, 540, 340)),
            ("Kitchen", "Kitchen", 0, (-720, -400, 0), (460, 420, 340)),
            ("Guestrooms", "InnGuestroom", 2, (0, 100, 740), (840, 520, 340)),
        ],
    },
    {
        "id": "LM_MartialHall",
        "district": 4,
        "design": "SM_Landmark_MartialHall",
        "center": [10400, 9200, 860],
        "yaw": -90,
        "half": (1500, 1300),
        "height": 900,
        "use": "MartialAcademy",
        "spaces": [
            ("TrainingCourt", "Workshop", 0, (0, -820, 0), (840, 460, 360)),
            ("MainHall", "AncestralHall", 0, (0, 0, 0), (960, 680, 440)),
            ("ChangingRooms", "Bedroom", 0, (-680, 200, 0), (420, 380, 340)),
            ("AncestralChamber", "ShrineChamber", 1, (0, 300, 440), (620, 480, 360)),
        ],
    },
    {
        "id": "LM_HarborShrine",
        "district": 6,
        "design": "SM_Landmark_HarborShrine",
        "center": [-1200, 22400, 1900],
        "yaw": 180,
        "half": (1800, 1600),
        "height": 2500,
        "use": "HarborShrineBeacon",
        "spaces": [
            ("ProcessionalApproach", "ShrineChamber", 0, (0, -1100, 0), (600, 520, 380)),
            ("OfferingCourt", "ShrineChamber", 0, (0, -300, 0), (860, 560, 400)),
            ("Sanctuary", "ShrineChamber", 0, (0, 420, 0), (760, 560, 460)),
            ("TowerStairs", "StorageLoft", 1, (760, 420, 460), (360, 360, 1800)),
            ("BeaconDeck", "ShrineChamber", 2, (760, 420, 2500), (480, 480, 400)),
        ],
    },
)

VESSEL_CLASS_QUOTAS: Tuple[Tuple[str, int, int], ...] = (
    ("Junk", 4, 12),
    ("Merchant", 4, 16),
    ("Fishing", 4, 20),
    ("Sampan", 4, 24),
    ("Utility", 2, 12),
)

MOTION_CONFIG: Dict[str, Any] = {
    "schemaVersion": 1,
    "cycleSec": 120.0,
    "wavePeriodsSec": [4.0, 2.5],
    "waveWeights": [0.7, 0.3],
    "speedCmSec": [65.0, 28.0, 45.0, 18.0, 35.0, 12.0],
    "amplitudeCm": [12.0, 4.0, 3.0, 1.5, 3.0, 2.0],
    "gustLagSec": [0.0, 0.15, 0.30],
    "ropeSagCm": 18.0,
    "runoffDecaySec": 30.0,
}

SCENE_ACTIVITIES: Tuple[str, ...] = (
    "FreightUnloading",
    "NetRepair",
    "MarketStall",
    "TeaService",
    "CustomsInspection",
    "LaundryDrying",
    "ShrineOffering",
    "TimberCarpentry",
)

SCENE_VARIANTS: Tuple[str, ...] = (
    "SM_Trade_Freight_01",
    "SM_Trade_Goods_01",
    "SM_Trade_Stall_01",
    "SM_Trade_Fishing_01",
    "SM_Trade_Amenity_01",
    "SM_Trade_Domestic_01",
    "SM_Trade_Garden_01",
    "SM_Trade_Ritual_01",
    "SM_Trace_Ceramic_01",
    "SM_Trace_Document_01",
    "SM_Trace_Textile_01",
    "SM_Trace_Meal_01",
)


def _digest_int(key: str, mod: int) -> int:
    h = hashlib.sha256(f"{SEED}:{key}".encode("utf-8")).digest()
    return int.from_bytes(h[:8], "big") % mod


def _rotate_local_xy(lx: int, ly: int, yaw_deg: int) -> Tuple[int, int]:
    rad = math.radians(yaw_deg)
    c = math.cos(rad)
    s = math.sin(rad)
    return int(round(lx * c - ly * s)), int(round(lx * s + ly * c))


def _local_to_world(center: Sequence[int], yaw_deg: int, local: Sequence[int]) -> List[int]:
    rx, ry = _rotate_local_xy(int(local[0]), int(local[1]), yaw_deg)
    return [int(center[0]) + rx, int(center[1]) + ry, int(center[2]) + int(local[2])]


def _world_box_from_local(
    center: Sequence[int],
    yaw_deg: int,
    half_x: int,
    half_y: int,
    z0: int,
    z1: int,
) -> List[int]:
    corners = [
        _local_to_world(center, yaw_deg, (-half_x, -half_y, 0)),
        _local_to_world(center, yaw_deg, (half_x, -half_y, 0)),
        _local_to_world(center, yaw_deg, (half_x, half_y, 0)),
        _local_to_world(center, yaw_deg, (-half_x, half_y, 0)),
    ]
    xs = [p[0] for p in corners]
    ys = [p[1] for p in corners]
    return [min(xs), min(ys), int(center[2]) + z0, max(xs), max(ys), int(center[2]) + z1]


def _serialize_json(obj: Any) -> bytes:
    return (json.dumps(obj, separators=(",", ":"), ensure_ascii=True) + "\n").encode("utf-8")


def _paginate_rows(
    kind: str,
    rows_by_district: Dict[int, List[Dict[str, Any]]],
) -> Tuple[List[Dict[str, Any]], Dict[str, bytes]]:
    descriptors: List[Dict[str, Any]] = []
    files: Dict[str, bytes] = {}
    for d_num in range(1, 7):
        rows = sorted(rows_by_district.get(d_num, []), key=lambda r: r.get("id", r.get("doorId", "")))
        if not rows:
            continue
        page_idx = 1
        cur_rows: List[Dict[str, Any]] = []
        cur_est = 128

        def _flush() -> None:
            nonlocal page_idx, cur_rows, cur_est
            if not cur_rows:
                return
            payload = {
                "schemaVersion": 2,
                "revision": REVISION,
                "kind": kind,
                "district": d_num,
                "page": page_idx,
                "rows": cur_rows,
            }
            raw = _serialize_json(payload)
            if len(raw) > MAX_FILE_BYTES:
                raise ValueError(f"Page SJ_{kind}_D{d_num}_{page_idx:02d}.json exceeds {MAX_FILE_BYTES} bytes ({len(raw)})")
            fname = f"SJ_{kind}_D{d_num}_{page_idx:02d}.json"
            files[fname] = raw
            descriptors.append(
                {
                    "kind": kind,
                    "district": d_num,
                    "page": page_idx,
                    "count": len(cur_rows),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                }
            )
            page_idx += 1
            cur_rows = []
            cur_est = 128

        for row in rows:
            row_len = len(json.dumps(row, separators=(",", ":"), ensure_ascii=True).encode("utf-8")) + 2
            if cur_rows and (len(cur_rows) >= MAX_ROWS_PER_PAGE or cur_est + row_len > TARGET_PAGE_BYTES):
                _flush()
            cur_rows.append(row)
            cur_est += row_len
        _flush()
    return descriptors, files


def generate_layout_files() -> Dict[str, bytes]:
    """Deterministically compile all v0.2.1 Shuangjin v2 data files in memory."""
    lots_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}
    spaces_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}
    cover_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}
    links_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}
    berths_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}
    scenes_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}
    doors_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}

    # Track placed lot rectangles per district for overlap avoidance with landmarks.
    occupied_rects: Dict[int, List[Tuple[int, int, int, int]]] = {d: [] for d in range(1, 7)}

    # 1. Place the 7 landmarks first so modular lots cleanly avoid them.
    for lm in LANDMARK_SPECS:
        d_num = lm["district"]
        d_id = DISTRICTS[d_num - 1]["id"]
        cx, cy, cz = lm["center"]
        hx, hy = lm["half"]
        yaw = lm["yaw"]
        occupied_rects[d_num].append((cx - hx - 300, cy - hy - 300, cx + hx + 300, cy + hy + 300))

        lots_by_d[d_num].append(
            {
                "id": lm["id"],
                "kind": "Landmark",
                "districtId": d_id,
                "design": lm["design"],
                "centerCm": [cx, cy, cz],
                "yawDeg": yaw,
                "footprintCm": [[-hx, -hy], [hx, -hy], [hx, hy], [-hx, hy]],
                "use": lm["use"],
                "means": "Civic",
                "upkeep": "Maintained",
                "detailId": f"DTL_{lm['id']}",
            }
        )

        prev_space_id = f"PUB_D{d_num}_Junction_01"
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
                    "detailId": f"DTL_{sid}",
                }
            )
            # BeaconDeck on HarborShrine is exposed open-air (no Cover box).
            if sname != "BeaconDeck":
                box = _world_box_from_local(
                    (cx, cy, cz),
                    yaw,
                    clear_sz[0] // 2 + 80,
                    clear_sz[1] // 2 + 80,
                    anchor[2],
                    min(anchor[2] + clear_sz[2] + 40, 5900 - cz),
                )
                cover_by_d[d_num].append(
                    {
                        "id": f"COV_{sid}",
                        "ownerId": lm["id"],
                        "boxCm": box,
                        "kind": "Room",
                    }
                )
            # Exterior entrance door on first space + interior door between spaces 0->1.
            if s_idx == 0:
                door_pos = _local_to_world((cx, cy, cz), yaw, (0, -hy, 0))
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
                door_pos = _local_to_world((cx, cy, cz), yaw, (0, -200, anchor[2]))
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

        # Air return link from landmark interior to overhead return lane.
        air_start = _local_to_world((cx, cy, cz), yaw, (0, -hy - 120, 220))
        links_by_d[d_num].append(
            {
                "id": f"LNK_Air_{lm['id']}",
                "kind": "air",
                "pointsCm": [air_start, [air_start[0], air_start[1], 6500]],
                "widthCm": 120,
                "heightCm": 120,
                "from": f"{lm['id']}_Sp_{lm['spaces'][0][0]}",
                "to": f"AIR_D{d_num}_Overhead",
                "design": "None",
                "ownerId": lm["id"],
            }
        )

    # 2. Place 233 modular standing buildings across D1..D6, covering all 48 kits and all 64 room layouts.
    preset_cursor = 0
    modular_room_count = 0
    means_tiers = ("Modest", "Working", "Prosperous", "Merchant")
    upkeep_tiers = ("Weathered", "LivedIn", "Maintained", "Refurbished")

    for d_info in DISTRICTS:
        d_num = d_info["num"]
        d_id = d_info["id"]
        count = d_info["modular"]
        min_x, max_x = d_info["minX"], d_info["maxX"]
        min_y, max_y = d_info["minY"], d_info["maxY"]
        base_z = d_info["baseZ"]
        span_x = max_x - min_x
        span_y = max_y - min_y

        # Grid dimensions sufficient to place `count` lots with clear streets (>= 400 cm) & alleys (>= 160 cm).
        aspect = span_x / max(span_y, 1)
        cols = max(3, int(round(math.sqrt((count + 8) * aspect))))
        rows = max(3, int(math.ceil((count + 8) / cols)))
        step_x = span_x // cols
        step_y = span_y // rows

        placed = 0
        slot_idx = 0
        district_lots: List[Dict[str, Any]] = []

        for r in range(rows):
            for c in range(cols):
                if placed >= count:
                    break
                cx = min_x + step_x // 2 + c * step_x
                cy = min_y + step_y // 2 + r * step_y
                # Deterministic gentle variation in lot size while keeping >= 400 cm street/alley clearance.
                hx = min(560, max(360, (step_x - 460) // 2))
                hy = min(520, max(340, (step_y - 460) // 2))
                if hx < 300:
                    hx = 300
                if hy < 300:
                    hy = 300
                # Avoid landmarks.
                overlaps_lm = False
                for ox0, oy0, ox1, oy1 in occupied_rects[d_num]:
                    if not (cx + hx < ox0 or cx - hx > ox1 or cy + hy < oy0 or cy - hy > oy1):
                        overlaps_lm = True
                        break
                if overlaps_lm:
                    continue

                b_idx = placed + 1
                bid = f"BLD_D{d_num}_{b_idx:03d}"
                # Cycle 8 designs using checkerboard offset so adjacent row/col neighbors never match.
                design_idx = ((r * 3 + c) % 8) + 1
                design = f"SM_Kit_D{d_num}_{design_idx:02d}"
                yaw = (0, 90, 180, -90)[(r + c) % 4]
                cz = base_z + (r * 40 if d_num == 5 else (r % 3) * 20)
                use_name = d_info["uses"][(placed + _digest_int(bid, 3)) % len(d_info["uses"])]

                lot = {
                    "id": bid,
                    "kind": "Modular",
                    "districtId": d_id,
                    "design": design,
                    "centerCm": [cx, cy, cz],
                    "yawDeg": yaw,
                    "footprintCm": [[-hx, -hy], [hx, -hy], [hx, hy], [-hx, hy]],
                    "use": use_name,
                    "means": means_tiers[_digest_int(bid + ":m", len(means_tiers))],
                    "upkeep": upkeep_tiers[_digest_int(bid + ":u", len(upkeep_tiers))],
                    "detailId": f"DTL_{bid}",
                }
                lots_by_d[d_num].append(lot)
                district_lots.append(lot)

                # Assign 2 rooms per modular building (ground + upper) ensuring all 64 presets appear
                # and neighboring lots get distinct layout signatures.
                p0_idx = (preset_cursor // 4) % len(ROOM_PURPOSES)
                l0_idx = (preset_cursor + r + c) % 4
                preset_cursor += 1
                p1_idx = (p0_idx + 1 + (b_idx % 5)) % len(ROOM_PURPOSES)
                l1_idx = (l0_idx + 1) % 4

                sp0_id = f"{bid}_Sp_01"
                sp1_id = f"{bid}_Sp_02"
                clear_w = max(240, hx * 2 - 80)
                clear_d = max(240, hy * 2 - 80)
                spaces_by_d[d_num].append(
                    {
                        "id": sp0_id,
                        "buildingId": bid,
                        "floor": 0,
                        "purpose": ROOM_PURPOSES[p0_idx],
                        "layout": LAYOUT_LETTERS[l0_idx],
                        "anchorCm": [0, 0, 0],
                        "yawDeg": 0,
                        "clearBoxCm": [-clear_w // 2, -clear_d // 2, 0, clear_w // 2, clear_d // 2, 340],
                        "detailId": f"DTL_{sp0_id}",
                    }
                )
                spaces_by_d[d_num].append(
                    {
                        "id": sp1_id,
                        "buildingId": bid,
                        "floor": 1,
                        "purpose": ROOM_PURPOSES[p1_idx],
                        "layout": LAYOUT_LETTERS[l1_idx],
                        "anchorCm": [0, 0, 360],
                        "yawDeg": 0,
                        "clearBoxCm": [-clear_w // 2, -clear_d // 2, 360, clear_w // 2, clear_d // 2, 700],
                        "detailId": f"DTL_{sp1_id}",
                    }
                )
                modular_room_count += 2

                # Dry cover volume for the building shell.
                roof_z = min(740, 5900 - cz)
                cover_by_d[d_num].append(
                    {
                        "id": f"COV_{bid}",
                        "ownerId": bid,
                        "boxCm": _world_box_from_local((cx, cy, cz), yaw, hx, hy, 0, roof_z),
                        "kind": "Room",
                    }
                )

                # Operable entrance door on front sill.
                door_var = DOOR_VARIANT_NAMES[(placed + d_num) % len(DOOR_VARIANT_NAMES)]
                door_pos = _local_to_world((cx, cy, cz), yaw, (0, -hy, 0))
                doors_by_d[d_num].append(
                    {
                        "doorId": f"{bid}_Door_01",
                        "buildingId": bid,
                        "from": f"PUB_D{d_num}_Junction_01",
                        "to": sp0_id,
                        "variant": door_var,
                        "locationCm": door_pos,
                        "yawDeg": yaw,
                        "hingeSign": 1 if (b_idx % 2 == 0) else -1,
                        "initialState": "Closed",
                    }
                )

                # Baked air return link from open shutter/gallery aperture to overhead return lane.
                air_exit = _local_to_world((cx, cy, cz), yaw, (0, -hy - 100, 520))
                links_by_d[d_num].append(
                    {
                        "id": f"LNK_Air_{bid}",
                        "kind": "air",
                        "pointsCm": [air_exit, [air_exit[0], air_exit[1], 6500]],
                        "widthCm": 100,
                        "heightCm": 100,
                        "from": sp1_id,
                        "to": f"AIR_D{d_num}_Overhead",
                        "design": "None",
                        "ownerId": bid,
                    }
                )

                placed += 1
                slot_idx += 1

        if placed != count:
            raise RuntimeError(f"District D{d_num} placed {placed}/{count} modular buildings")

        # 3. Two open-air covered structures per district (12 total; excluded from standingBuildingCount).
        for oa_i in range(1, 3):
            oa_id = f"OA_D{d_num}_{oa_i:02d}"
            ox = min_x + 600 + oa_i * 1200
            oy = max_y - 600
            oz = base_z
            lots_by_d[d_num].append(
                {
                    "id": oa_id,
                    "kind": "OpenAir",
                    "districtId": d_id,
                    "design": f"SM_Port_BoatShed_0{((d_num + oa_i) % 3) + 1}",
                    "centerCm": [ox, oy, oz],
                    "yawDeg": 0,
                    "footprintCm": [[-300, -220], [300, -220], [300, 220], [-300, 220]],
                    "use": "CoveredMarketShed",
                    "means": "Public",
                    "upkeep": "Maintained",
                    "detailId": f"DTL_{oa_id}",
                }
            )
            cover_by_d[d_num].append(
                {
                    "id": f"COV_{oa_id}",
                    "ownerId": oa_id,
                    "boxCm": [ox - 300, oy - 220, oz, ox + 300, oy + 220, min(oz + 380, 5900)],
                    "kind": "Overhang",
                }
            )

        # 4. District circulation links (street, lane, stair, gallery, roof, canal, landing, bridge, drainage, planting-edge).
        mid_x = (min_x + max_x) // 2
        mid_y = (min_y + max_y) // 2
        link_defs = [
            ("street", "MainStreet", [[min_x + 300, mid_y, base_z], [max_x - 300, mid_y, base_z]], 480, 600, "None"),
            ("lane", "BackAlley", [[min_x + 300, min_y + 500, base_z], [max_x - 300, min_y + 500, base_z]], 220, 400, "None"),
            ("stair", "TerraceStair", [[mid_x, mid_y, base_z], [mid_x + 400, mid_y + 400, base_z + 180]], 240, 360, "SM_Port_WaterStair_01"),
            ("gallery", "CoveredWalk", [[min_x + 500, max_y - 500, base_z], [max_x - 500, max_y - 500, base_z]], 240, 340, "None"),
            ("roof", "RoofRun", [[min_x + 400, mid_y, base_z + 760], [max_x - 400, mid_y, base_z + 760]], 140, 260, "None"),
            ("canal", "CanalChannel", [[mid_x, min_y + 200, 0], [mid_x, max_y - 200, 0]], 600, 420, "None"),
            ("landing", "WaterLanding", [[min_x + 200, mid_y - 300, 80], [min_x + 600, mid_y - 300, base_z]], 300, 360, "SM_Port_Landing_01"),
            ("bridge", "ArchBridge", [[mid_x - 500, mid_y, base_z + 60], [mid_x + 500, mid_y, base_z + 60]], 420, 400, "SM_Port_StoneArch_01"),
            ("drainage", "StormDrain", [[min_x + 300, mid_y - 220, base_z - 10], [max_x - 300, mid_y - 220, base_z - 10]], 40, 40, "None"),
            ("planting_edge", "PlantingStrip", [[min_x + 400, mid_y + 260, base_z], [max_x - 400, mid_y + 260, base_z]], 120, 200, "None"),
        ]
        for l_kind, l_tag, pts, w_cm, h_cm, l_design in link_defs:
            links_by_d[d_num].append(
                {
                    "id": f"LNK_D{d_num}_{l_tag}",
                    "kind": l_kind,
                    "pointsCm": pts,
                    "widthCm": w_cm,
                    "heightCm": h_cm,
                    "from": f"PUB_D{d_num}_Junction_01",
                    "to": f"PUB_D{d_num}_Junction_02",
                    "design": l_design,
                    "ownerId": f"D{d_num}",
                }
            )

        # 5. Outdoor activity scenes (exact district totals: 12+16+8+12+16+8 = 72).
        for sc_i in range(1, d_info["scenes"] + 1):
            host_lot = district_lots[(sc_i - 1) % len(district_lots)]
            hcx, hcy, hcz = host_lot["centerCm"]
            sc_id = f"SCN_D{d_num}_{sc_i:02d}"
            act = SCENE_ACTIVITIES[(d_num * 3 + sc_i) % len(SCENE_ACTIVITIES)]
            items = []
            for it_i in range(4):
                var_name = SCENE_VARIANTS[(sc_i * 3 + it_i + d_num) % len(SCENE_VARIANTS)]
                items.append(
                    {
                        "variant": var_name,
                        "offsetCm": [(it_i - 1) * 75, (it_i % 2) * 60, 0],
                        "yawDeg": (it_i * 45) % 180,
                        "supportId": "Ground" if it_i < 2 else f"{sc_id}_Item_0",
                    }
                )
            scenes_by_d[d_num].append(
                {
                    "id": sc_id,
                    "lotId": host_lot["id"],
                    "linkId": f"LNK_D{d_num}_MainStreet",
                    "centerCm": [hcx, hcy - 420, hcz],
                    "yawDeg": host_lot["yawDeg"],
                    "activity": act,
                    "items": items,
                }
            )

    # 6. Place exactly 84 moored vessel berths across the 5 classes (12+16+20+24+12 = 84).
    # Keep them along the western estuary/harbor (D1), canal edges (D2, D3), and southern headland (D6),
    # outside the 400 cm clear central channel.
    water_settings = (
        "OpenEstuary",
        "ShelteredHarbor",
        "MainCanal",
        "NarrowResidentialCanal",
        "BridgeCrossing",
        "ShallowShore",
    )
    berth_idx = 0
    for cls_name, design_cnt, total_cnt in VESSEL_CLASS_QUOTAS:
        for k in range(total_cnt):
            berth_idx += 1
            d_var = (k % design_cnt) + 1
            design = f"SM_Vessel_{cls_name}_{d_var:02d}"
            # Distribute across waterfront districts D1 (36), D2 (20), D3 (12), D6 (16).
            if berth_idx <= 36:
                d_num = 1
                bx = -24600 + (berth_idx % 3) * 1400
                by = -25000 + (berth_idx // 3) * 3200
                yaw = 90
                ws = "ShelteredHarbor" if berth_idx % 2 == 0 else "OpenEstuary"
            elif berth_idx <= 56:
                d_num = 2
                j = berth_idx - 36
                bx = -7200 + (j % 2) * 12400
                by = -12500 + (j // 2) * 2600
                yaw = 0
                ws = "MainCanal" if j % 2 == 0 else "ShallowShore"
            elif berth_idx <= 68:
                d_num = 3
                j = berth_idx - 56
                bx = -6800 + j * 1650
                by = -26800
                yaw = 180
                ws = "BridgeCrossing" if j % 2 == 0 else "MainCanal"
            else:
                d_num = 6
                j = berth_idx - 68
                bx = -22000 + j * 2700
                by = 17200
                yaw = 0
                ws = water_settings[j % len(water_settings)]

            berths_by_d[d_num].append(
                {
                    "id": f"BRTH_{berth_idx:03d}",
                    "design": design,
                    "centerCm": [bx, by, 0],
                    "yawDeg": yaw,
                    "loadId": f"LOAD_{cls_name}_{k + 1:02d}",
                    "shoreACm": [bx - 420, by - 360, 140],
                    "shoreBCm": [bx + 420, by - 360, 140],
                    "waterSetting": ws,
                }
            )

    # Paginate all kinds and build root indices.
    all_files: Dict[str, bytes] = {}
    building_parts: List[Dict[str, Any]] = []
    for kind, data_map in (
        ("Lots", lots_by_d),
        ("Spaces", spaces_by_d),
        ("Cover", cover_by_d),
        ("Links", links_by_d),
        ("Berths", berths_by_d),
        ("Scenes", scenes_by_d),
    ):
        descs, pfiles = _paginate_rows(kind, data_map)
        building_parts.extend(descs)
        all_files.update(pfiles)

    door_parts, door_files = _paginate_rows("Doors", doors_by_d)
    all_files.update(door_files)

    standing_count = sum(1 for d in range(1, 7) for r in lots_by_d[d] if r["kind"] in ("Modular", "Landmark"))
    open_air_count = sum(1 for d in range(1, 7) for r in lots_by_d[d] if r["kind"] == "OpenAir")
    door_count = sum(len(doors_by_d[d]) for d in range(1, 7))

    buildings_root = {
        "schemaVersion": 2,
        "revision": REVISION,
        "standingBuildingCount": standing_count,
        "modularRoomCount": modular_room_count,
        "openAirStructureCount": open_air_count,
        "parts": building_parts,
    }
    doors_root = {
        "schemaVersion": 2,
        "revision": REVISION,
        "variants": DOOR_VARIANTS,
        "doorCount": door_count,
        "parts": door_parts,
    }

    all_files["ShuangjinBuildings.json"] = _serialize_json(buildings_root)
    all_files["ShuangjinDoors.json"] = _serialize_json(doors_root)
    all_files["ShuangjinMotion.json"] = _serialize_json(MOTION_CONFIG)
    return all_files


def validate_layout_files(files: Dict[str, bytes]) -> List[str]:
    """Validate all §2.1, §2.2, §2.4, §3 invariants on the compiled layout file map."""
    errors: List[str] = []
    for name, raw in files.items():
        if len(raw) > MAX_FILE_BYTES:
            errors.append(f"{name}: exceeds 65536 bytes ({len(raw)})")

    b_root = json.loads(files["ShuangjinBuildings.json"].decode("utf-8"))
    d_root = json.loads(files["ShuangjinDoors.json"].decode("utf-8"))
    m_root = json.loads(files["ShuangjinMotion.json"].decode("utf-8"))

    if b_root.get("schemaVersion") != 2 or d_root.get("schemaVersion") != 2:
        errors.append("Roots must have schemaVersion == 2")
    if b_root.get("revision") != d_root.get("revision"):
        errors.append("Root revision mismatch")
    if b_root.get("standingBuildingCount") != 240:
        errors.append(f"standingBuildingCount must be 240, got {b_root.get('standingBuildingCount')}")

    total_parts = len(b_root.get("parts", [])) + len(d_root.get("parts", []))
    if total_parts > MAX_TOTAL_PAGES:
        errors.append(f"Total parts {total_parts} exceeds {MAX_TOTAL_PAGES}")

    rows_by_kind: Dict[str, List[Dict[str, Any]]] = {}
    for root in (b_root, d_root):
        for desc in root.get("parts", []):
            fname = f"SJ_{desc['kind']}_D{desc['district']}_{desc['page']:02d}.json"
            if fname not in files:
                errors.append(f"Missing page {fname}")
                continue
            raw = files[fname]
            if hashlib.sha256(raw).hexdigest() != desc["sha256"]:
                errors.append(f"SHA-256 mismatch for {fname}")
            page = json.loads(raw.decode("utf-8"))
            if page.get("revision") != root["revision"]:
                errors.append(f"Revision mismatch in {fname}")
            rows = page.get("rows", [])
            if len(rows) != desc["count"] or not (1 <= len(rows) <= MAX_ROWS_PER_PAGE):
                errors.append(f"Row count violation in {fname}")
            rows_by_kind.setdefault(desc["kind"], []).extend(rows)

    # Check IDs, counts, presets, berths, scenes, doors, cover grid.
    lots = rows_by_kind.get("Lots", [])
    spaces = rows_by_kind.get("Spaces", [])
    covers = rows_by_kind.get("Cover", [])
    berths = rows_by_kind.get("Berths", [])
    scenes = rows_by_kind.get("Scenes", [])
    doors = rows_by_kind.get("Doors", [])

    standing_lots = [l for l in lots if l["kind"] in ("Modular", "Landmark")]
    if len(standing_lots) != 240:
        errors.append(f"Expected 240 standing lots, got {len(standing_lots)}")
    if len(berths) != 84:
        errors.append(f"Expected 84 berths, got {len(berths)}")
    if len(scenes) != 72:
        errors.append(f"Expected 72 scenes, got {len(scenes)}")
    if not (240 <= len(doors) <= 1024):
        errors.append(f"Door count {len(doors)} out of [240, 1024]")
    if not (1 <= len(covers) <= MAX_COVER_BOXES):
        errors.append(f"Cover count {len(covers)} out of [1, {MAX_COVER_BOXES}]")

    # Verify all 64 modular presets appear.
    modular_ids = {l["id"] for l in lots if l["kind"] == "Modular"}
    placed_presets = {(s["purpose"], s["layout"]) for s in spaces if s["buildingId"] in modular_ids}
    expected_presets = {(p, l) for p in ROOM_PURPOSES for l in LAYOUT_LETTERS}
    missing_presets = expected_presets - placed_presets
    if missing_presets:
        errors.append(f"Missing modular presets: {sorted(missing_presets)[:5]}")

    # Verify all 8 designs per district appear.
    for d in range(1, 7):
        d_id = DISTRICTS[d - 1]["id"]
        designs = {l["design"] for l in lots if l["kind"] == "Modular" and l["districtId"] == d_id}
        if len(designs) != 8:
            errors.append(f"District D{d} expected 8 modular designs, got {len(designs)}")

    # Verify 8 m shelter grid cell occupancy <= 32 and roofZ <= 6000.
    cell_counts = [0] * (SHELTER_COLS * SHELTER_ROWS)
    for cov in covers:
        b = cov["boxCm"]
        if b[5] > 6000:
            errors.append(f"Cover {cov['id']} roofZ {b[5]} > 6000")
        c0 = max(0, min(SHELTER_COLS - 1, (b[0] - SHELTER_MIN_X) // SHELTER_CELL_CM))
        c1 = max(0, min(SHELTER_COLS - 1, (b[3] - SHELTER_MIN_X) // SHELTER_CELL_CM))
        r0 = max(0, min(SHELTER_ROWS - 1, (b[1] - SHELTER_MIN_Y) // SHELTER_CELL_CM))
        r1 = max(0, min(SHELTER_ROWS - 1, (b[4] - SHELTER_MIN_Y) // SHELTER_CELL_CM))
        for rr in range(r0, r1 + 1):
            for cc in range(c0, c1 + 1):
                idx = rr * SHELTER_COLS + cc
                cell_counts[idx] += 1
                if cell_counts[idx] > MAX_COVER_PER_CELL:
                    errors.append(f"Shelter cell ({cc},{rr}) exceeds {MAX_COVER_PER_CELL} candidates")

    # Verify motion config ranges.
    if m_root.get("schemaVersion") != 1:
        errors.append("ShuangjinMotion.json schemaVersion must be 1")
    if abs(sum(m_root.get("waveWeights", [])) - 1.0) > 1e-6:
        errors.append("ShuangjinMotion.json waveWeights must sum to 1.0")

    return errors


def check_source_ledger(repo_root: Path) -> List[str]:
    """Validate ArtSource/NanoBanana_Manifest.json provenance ledger (ARCH-003 --check-sources)."""
    errors: List[str] = []
    manifest_path = repo_root / "ArtSource" / "NanoBanana_Manifest.json"
    if not manifest_path.is_file():
        return [f"Missing {manifest_path}"]
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    outputs = data.get("outputs", [])
    if not isinstance(outputs, list) or len(outputs) not in (140, 152):
        errors.append(f"Expected 140 (pre-ARCH-003) or 152 (post-ARCH-003) manifest entries, got {len(outputs) if isinstance(outputs, list) else type(outputs).__name__}")
        return errors
    seen: set[str] = set()
    for entry in outputs:
        rel = entry.get("path") or entry.get("output") or ""
        if not rel or rel in seen:
            errors.append(f"Invalid or duplicate manifest path: {rel!r}")
            continue
        seen.add(rel)
        full = repo_root / rel
        if not full.is_file():
            errors.append(f"Missing source file: {rel}")
            continue
        raw = full.read_bytes()
        if raw.startswith(b"version https://git-lfs.github.com/spec/v1"):
            errors.append(f"LFS pointer not hydrated: {rel}")
            continue
        sha = entry.get("sha256", "")
        if sha and hashlib.sha256(raw).hexdigest() != sha:
            errors.append(f"SHA-256 mismatch for {rel}")
    return errors


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Shuangjin v0.2.1 deterministic layout compiler & validator.")
    parser.add_argument("--check", action="store_true", help="Regenerate to memory, validate, and diff against Content/Data/")
    parser.add_argument("--write", action="store_true", help="Write compiled layout files to Content/Data/")
    parser.add_argument("--check-sources", action="store_true", help="Validate ArtSource/NanoBanana_Manifest.json ledger")
    parser.add_argument("--repo-root", type=Path, default=None, help="Repository root override")
    args = parser.parse_args(argv)

    repo_root = args.repo_root.resolve() if args.repo_root else Path(__file__).resolve().parents[2]
    data_dir = repo_root / "Content" / "Data"

    if args.check_sources:
        errs = check_source_ledger(repo_root)
        if errs:
            for e in errs:
                print(f"ERROR: {e}", file=sys.stderr)
            return 1
        print("SOURCES_OK")
        return 0

    files_a = generate_layout_files()
    files_b = generate_layout_files()
    if files_a != files_b:
        print("ERROR: Layout compiler is non-deterministic across consecutive runs!", file=sys.stderr)
        return 1

    val_errs = validate_layout_files(files_a)
    if val_errs:
        for e in val_errs:
            print(f"VALIDATION ERROR: {e}", file=sys.stderr)
        return 1

    if args.write:
        data_dir.mkdir(parents=True, exist_ok=True)
        # Remove obsolete SJ_*.json pages not in the new set.
        for existing in data_dir.glob("SJ_*.json"):
            if existing.name not in files_a:
                existing.unlink()
        for fname, raw in sorted(files_a.items()):
            (data_dir / fname).write_bytes(raw)
        print(f"LAYOUT_WRITTEN files={len(files_a)} revision={REVISION}")
        return 0

    # Default / --check mode.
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

    print(f"LAYOUT_CHECK_OK files={len(files_a)} revision={REVISION} standing=240 berths=84 scenes=72")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
