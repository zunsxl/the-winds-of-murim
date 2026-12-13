#!/usr/bin/env python3
"""Deterministic v0.2.1 Shuangjin Proper city layout compiler and validator (ARCH-001).

Generates and validates bounded v2 indexed city data under Content/Data/:
  - ShuangjinBuildings.json (v2 index -> Lots, Spaces, Cover, Links, Berths, Scenes)
  - ShuangjinDoors.json     (v2 index -> Doors)
  - ShuangjinMotion.json    (v1 motion parameters)
  - SJ_<kind>_D<1..6>_<01..32>.json (<= 65536 bytes each, SHA-256 indexed)

Reads actual coastXYm and canals (North, Cross, South) from
ArtSource/Terrain/Shuangjin.vars.json (read-only) to guarantee geographic
water/land parity, zero wet standing buildings, zero dry inland berths,
zero lot-vs-lot overlap, stepped terrace/wharf elevations, and all 25
contracted ART-023 waterfront infrastructure designs.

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
from typing import Any, Dict, List, Optional, Sequence, Tuple

SEED = 108021
REVISION = 20260402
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
COAST_LAND_MARGIN_CM = 600
CANAL_LAND_MARGIN_CM = 350
CLEAR_CHANNEL_HALF_CM = 200  # >= 400 cm clear through-channel
ID_RE = re.compile(r"^[A-Za-z0-9_]{1,64}$")

HOME_POSE_CM = (-17200, -1800, 390)
OVERHEAD_LANE_Z_CM = 6500

ART023_REQUIRED_DESIGNS: Tuple[str, ...] = (
    "SM_Port_StoneArch_01",
    "SM_Port_StoneArch_02",
    "SM_Port_StoneArch_03",
    "SM_Port_StoneArch_04",
    "SM_Port_TimberBridge_01",
    "SM_Port_TimberBridge_02",
    "SM_Port_TimberBridge_03",
    "SM_Port_FreightPier_01",
    "SM_Port_FreightPier_02",
    "SM_Port_FreightPier_03",
    "SM_Port_FreightPier_04",
    "SM_Port_Landing_01",
    "SM_Port_Landing_02",
    "SM_Port_Landing_03",
    "SM_Port_Landing_04",
    "SM_Port_Embankment_01",
    "SM_Port_Embankment_02",
    "SM_Port_Embankment_03",
    "SM_Port_Embankment_04",
    "SM_Port_WaterStair_01",
    "SM_Port_WaterStair_02",
    "SM_Port_WaterStair_03",
    "SM_Port_BoatShed_01",
    "SM_Port_BoatShed_02",
    "SM_Port_BoatShed_03",
)

WATER_SETTINGS: Tuple[str, ...] = (
    "OpenEstuary",
    "ShelteredHarbor",
    "MainCanal",
    "NarrowResidentialCanal",
    "BridgeCrossing",
    "ShallowShore",
)

DISTRICTS: Tuple[Dict[str, Any], ...] = (
    {
        "num": 1,
        "id": "D1_TwinFordWharves",
        "minX": -25000,
        "maxX": -8400,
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
        "maxX": 6100,
        "minY": -14100,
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
        "maxX": 14600,
        "minY": -27400,
        "maxY": -14900,
        "baseZ": 560,
        "modular": 26,
        "scenes": 8,
        "uses": ("BrokerOffice", "ManifestClerk", "AssayRoom", "GuildChamber", "Notary", "BondedVault", "CourierPost", "CustomsAnnex"),
        "waterSetting": "BridgeCrossing",
    },
    {
        "num": 4,
        "id": "D4_LanternTeahouse",
        "minX": 6900,
        "maxX": 14600,
        "minY": -14100,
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
        "maxX": 23100,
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
        "baseZ": 2200,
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

# Landmark centers and elevations aligned with ArtSource/Terrain/Shuangjin.vars.json.
LANDMARK_SPECS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "LM_BlackMarketDen",
        "district": 1,
        "design": "SM_Landmark_BlackMarketDen",
        "center": [-11800, 10500, 180],
        "yaw": 180,
        "half": (900, 750),
        "height": 680,
        "use": "SmugglerTrade",
        "spaces": [
            ("DockApproach", "DockWorkroom", 0, (0, -520, 0), (400, 360, 340)),
            ("TradeChamber", "MerchantShop", 0, (0, 0, 0), (800, 560, 360)),
            ("FreightAlcoves", "Warehouse", 0, (-480, 300, 0), (440, 380, 340)),
            ("PrivateRoom", "PrivateStudy", 1, (320, 180, 340), (440, 380, 340)),
        ],
    },
    {
        "id": "LM_CanalWarehouse",
        "district": 2,
        "design": "SM_Landmark_CanalWarehouse",
        "center": [-2200, -9800, 260],
        "yaw": 0,
        "half": (1100, 900),
        "height": 1050,
        "use": "BulkFreight",
        "spaces": [
            ("LoadingPlatform", "DockWorkroom", 0, (0, -640, 0), (700, 380, 360)),
            ("StorageBays", "Warehouse", 0, (0, 0, 0), (1000, 680, 400)),
            ("HoistArea", "Workshop", 0, (520, 260, 0), (440, 420, 400)),
            ("UpperStore", "StorageLoft", 1, (0, 100, 400), (960, 600, 360)),
        ],
    },
    {
        "id": "LM_PortGuildhall",
        "district": 3,
        "design": "SM_Landmark_PortGuildhall",
        "center": [1800, -21200, 600],
        "yaw": 0,
        "half": (1300, 1100),
        "height": 1200,
        "use": "MerchantGuild",
        "spaces": [
            ("EntranceCourt", "AdminOffice", 0, (0, -760, 0), (760, 440, 360)),
            ("ReceptionHall", "AncestralHall", 0, (0, -80, 0), (920, 620, 420)),
            ("CouncilChamber", "AdminOffice", 1, (0, 180, 420), (820, 540, 380)),
            ("AdminOffices", "Archive", 1, (560, -80, 420), (440, 420, 340)),
        ],
    },
    {
        "id": "LM_CustomsHouse",
        "district": 3,
        "design": "SM_Landmark_CustomsHouse",
        "center": [-4200, -20500, 480],
        "yaw": 180,
        "half": (1100, 950),
        "height": 1100,
        "use": "MaritimeCustoms",
        "spaces": [
            ("InspectionYard", "DockWorkroom", 0, (0, -680, 0), (760, 420, 360)),
            ("DeclarationCounters", "AdminOffice", 0, (0, -80, 0), (840, 500, 380)),
            ("WeighingScales", "Warehouse", 0, (-480, 300, 0), (440, 400, 360)),
            ("RecordsArchive", "Archive", 1, (180, 180, 380), (720, 480, 360)),
        ],
    },
    {
        "id": "LM_GrandTeahouse",
        "district": 4,
        "design": "SM_Landmark_GrandTeahouse",
        "center": [10800, -2800, 800],
        "yaw": -90,
        "half": (1250, 1050),
        "height": 1650,
        "use": "GrandTeahouseInn",
        "spaces": [
            ("Atrium", "TeaParlor", 0, (0, 0, 0), (900, 700, 720)),
            ("ClothStage", "Dining", 0, (0, 420, 0), (500, 340, 420)),
            ("DiningGalleries", "Dining", 1, (0, -160, 380), (840, 520, 340)),
            ("Kitchen", "Kitchen", 0, (-580, -320, 0), (440, 400, 340)),
            ("Guestrooms", "InnGuestroom", 2, (0, 80, 740), (800, 500, 340)),
        ],
    },
    {
        "id": "LM_MartialHall",
        "district": 4,
        "design": "SM_Landmark_MartialHall",
        "center": [11200, 9200, 950],
        "yaw": -90,
        "half": (1350, 1150),
        "height": 1150,
        "use": "MartialAcademy",
        "spaces": [
            ("TrainingCourt", "Workshop", 0, (0, -720, 0), (820, 440, 360)),
            ("MainHall", "AncestralHall", 0, (0, 0, 0), (940, 660, 440)),
            ("ChangingRooms", "Bedroom", 0, (-620, 180, 0), (420, 380, 340)),
            ("AncestralChamber", "ShrineChamber", 1, (0, 260, 440), (600, 460, 360)),
        ],
    },
    {
        "id": "LM_HarborShrine",
        "district": 6,
        "design": "SM_Landmark_HarborShrine",
        "center": [-5200, 22500, 2400],
        "yaw": 180,
        "half": (1200, 1000),
        "height": 1800,
        "use": "HarborShrineBeacon",
        "spaces": [
            ("ProcessionalApproach", "ShrineChamber", 0, (0, -740, 0), (560, 480, 380)),
            ("OfferingCourt", "ShrineChamber", 0, (0, -200, 0), (800, 520, 400)),
            ("Sanctuary", "ShrineChamber", 0, (0, 340, 0), (720, 520, 460)),
            ("TowerStairs", "StorageLoft", 1, (560, 340, 460), (340, 340, 1540)),
            ("BeaconDeck", "ShrineChamber", 2, (560, 340, 2000), (460, 460, 400)),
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


class TerrainGeography:
    """Read-only geographic oracle parsed from ArtSource/Terrain/Shuangjin.vars.json."""

    def __init__(self, vars_path: Path) -> None:
        raw = json.loads(vars_path.read_text(encoding="utf-8"))
        self.coast_cm: List[Tuple[float, float]] = [
            (float(pt[0]) * 100.0, float(pt[1]) * 100.0) for pt in raw["coastXYm"]
        ]
        self.coast_cm.sort(key=lambda p: p[1])
        self.canals: Dict[str, Dict[str, Any]] = {}
        for cname, cdata in raw["canals"].items():
            pts_cm = [(float(pt[0]) * 100.0, float(pt[1]) * 100.0) for pt in cdata["pointsM"]]
            self.canals[cname] = {
                "halfWidthCm": float(cdata["halfWidthM"]) * 100.0,
                "pointsCm": pts_cm,
            }

    def coast_x_cm(self, y_cm: float) -> float:
        pts = self.coast_cm
        if y_cm <= pts[0][1]:
            return pts[0][0]
        if y_cm >= pts[-1][1]:
            return pts[-1][0]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if y0 <= y_cm <= y1:
                if abs(y1 - y0) < 1e-6:
                    return x0
                t = (y_cm - y0) / (y1 - y0)
                return x0 + t * (x1 - x0)
        return pts[-1][0]

    @staticmethod
    def _point_to_segment_dist(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> Tuple[float, float, float, float]:
        dx, dy = bx - ax, by - ay
        len2 = dx * dx + dy * dy
        if len2 < 1e-6:
            return math.hypot(px - ax, py - ay), ax, ay, 0.0
        t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / len2))
        cx, cy = ax + t * dx, ay + t * dy
        return math.hypot(px - cx, py - cy), cx, cy, t

    def nearest_canal_info(self, x_cm: float, y_cm: float) -> Tuple[str, float, float]:
        """Returns (canal_name, dist_to_centerline_cm, half_width_cm)."""
        best_name = ""
        best_dist = 1e12
        best_hw = 0.0
        for cname, cdata in self.canals.items():
            pts = cdata["pointsCm"]
            hw = cdata["halfWidthCm"]
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                d, _, _, _ = self._point_to_segment_dist(x_cm, y_cm, ax, ay, bx, by)
                if d < best_dist:
                    best_dist = d
                    best_name = cname
                    best_hw = hw
        return best_name, best_dist, best_hw

    def is_in_estuary(self, x_cm: float, y_cm: float, margin_cm: float = 0.0) -> bool:
        return x_cm < self.coast_x_cm(y_cm) - margin_cm

    def is_in_canal(self, x_cm: float, y_cm: float, margin_cm: float = 0.0) -> bool:
        _, dist, hw = self.nearest_canal_info(x_cm, y_cm)
        return dist <= hw + margin_cm

    def is_in_water(self, x_cm: float, y_cm: float) -> bool:
        return self.is_in_estuary(x_cm, y_cm, 0.0) or self.is_in_canal(x_cm, y_cm, 0.0)

    def is_dry_land(self, x_cm: float, y_cm: float, coast_margin: float = COAST_LAND_MARGIN_CM, canal_margin: float = CANAL_LAND_MARGIN_CM) -> bool:
        if x_cm < self.coast_x_cm(y_cm) + coast_margin:
            return False
        if self.is_in_canal(x_cm, y_cm, canal_margin):
            return False
        return True

    def sample_canal_point(self, canal_name: str, frac: float) -> Tuple[float, float, float, float]:
        """Sample point (x, y) and unit tangent (tx, ty) along a canal polyline by arc-length fraction [0, 1]."""
        pts = self.canals[canal_name]["pointsCm"]
        segs = []
        total = 0.0
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            seg_len = math.hypot(bx - ax, by - ay)
            segs.append((ax, ay, bx, by, seg_len))
            total += seg_len
        target = max(0.0, min(1.0, frac)) * total
        acc = 0.0
        for ax, ay, bx, by, seg_len in segs:
            if acc + seg_len >= target or seg_len < 1e-6:
                t = 0.0 if seg_len < 1e-6 else max(0.0, min(1.0, (target - acc) / seg_len))
                return (
                    ax + t * (bx - ax),
                    ay + t * (by - ay),
                    (bx - ax) / max(seg_len, 1e-6),
                    (by - ay) / max(seg_len, 1e-6),
                )
            acc += seg_len
        ax, ay, bx, by, seg_len = segs[-1]
        return bx, by, (bx - ax) / max(seg_len, 1e-6), (by - ay) / max(seg_len, 1e-6)


def _smoothstep(v: float, lo: float, hi: float) -> float:
    t = max(0.0, min(1.0, (v - lo) / (hi - lo)))
    return t * t * (3.0 - 2.0 * t)


def _interp1d(x: float, xs: Sequence[float], ys: Sequence[float]) -> float:
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    for i in range(len(xs) - 1):
        if xs[i] <= x <= xs[i + 1]:
            t = (x - xs[i]) / (xs[i + 1] - xs[i])
            return ys[i] + t * (ys[i + 1] - ys[i])
    return ys[-1]


def terrain_elevation_cm(x_cm: float, y_cm: float, district_num: int) -> int:
    """Deterministic stepped terrace/wharf elevation matching Shuangjin.vars.json & inland()."""
    xm = x_cm / 100.0
    ym = y_cm / 100.0
    if district_num == 1:
        z_m = _interp1d(xm, (-168.0, -80.0), (1.84, 2.38))
        return int(round(max(180.0, min(240.0, z_m * 100.0))))
    if district_num == 2:
        z_m = _interp1d(xm, (-80.0, 0.0, 58.0, 65.0), (2.38, 3.46, 4.88, 5.00))
        return int(round(max(240.0, min(500.0, z_m * 100.0))))
    if district_num == 3:
        z_m = _interp1d(xm, (-80.0, -49.0, 20.0, 134.0, 150.0), (4.50, 4.90, 6.00, 7.60, 8.00))
        return int(round(max(450.0, min(800.0, z_m * 100.0))))
    if district_num == 4:
        tea = 7.3 + 1.8 * _smoothstep(xm, 90.0, 115.0) + 1.3 * _smoothstep(xm, 120.0, 134.0) + max(-145.0, min(160.0, ym)) * 0.006
        return int(round(max(650.0, min(1200.0, tea * 100.0))))
    if district_num == 5:
        lower = 13.0 + max(0.0, min(4.5, (ym + 230.0) / 80.0))
        upper = 20.0 + max(0.0, min(5.5, (ym + 190.0) / 60.0))
        z_m = lower + (upper - lower) * (0.46 * _smoothstep(xm, 179.0, 184.0) + 0.54 * _smoothstep(xm, 194.0, 199.0))
        z_m += 1.6 * _smoothstep(xm, 223.0, 230.0)
        return int(round(max(1250.0, min(2600.0, z_m * 100.0))))
    # D6 Harbor Shrine headland
    bench = 24.0 - 2.0 * _smoothstep(xm, -24.0, 40.0) + 4.0 * _smoothstep(xm, 60.0, 110.0)
    return int(round(max(1800.0, min(2800.0, bench * 100.0))))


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


def _world_footprint_aabb(center: Sequence[int], yaw_deg: int, footprint_cm: Sequence[Sequence[int]]) -> Tuple[int, int, int, int]:
    pts = [_local_to_world(center, yaw_deg, (p[0], p[1], 0)) for p in footprint_cm]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _world_footprint_sample_points(center: Sequence[int], yaw_deg: int, footprint_cm: Sequence[Sequence[int]]) -> List[Tuple[int, int]]:
    pts = [_local_to_world(center, yaw_deg, (p[0], p[1], 0)) for p in footprint_cm]
    samples: List[Tuple[int, int]] = [(int(center[0]), int(center[1]))]
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]
        samples.append((p[0], p[1]))
        samples.append(((p[0] + q[0]) // 2, (p[1] + q[1]) // 2))
    return samples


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


def _default_repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def load_geography(repo_root: Optional[Path] = None) -> TerrainGeography:
    root = repo_root.resolve() if repo_root else _default_repo_root()
    vars_path = root / "ArtSource" / "Terrain" / "Shuangjin.vars.json"
    if not vars_path.is_file():
        raise FileNotFoundError(f"Missing terrain geography source: {vars_path}")
    return TerrainGeography(vars_path)


def _lot_is_dry_and_clear(
    geo: TerrainGeography,
    center: Sequence[int],
    yaw_deg: int,
    footprint: Sequence[Sequence[int]],
    occupied: Sequence[Tuple[int, int, int, int]],
    pad_cm: int = 160,
) -> bool:
    for sx, sy in _world_footprint_sample_points(center, yaw_deg, footprint):
        if not geo.is_dry_land(sx, sy, COAST_LAND_MARGIN_CM, CANAL_LAND_MARGIN_CM):
            return False
    x0, y0, x1, y1 = _world_footprint_aabb(center, yaw_deg, footprint)
    for ox0, oy0, ox1, oy1 in occupied:
        if not (x1 + pad_cm <= ox0 or x0 - pad_cm >= ox1 or y1 + pad_cm <= oy0 or y0 - pad_cm >= oy1):
            return False
    return True


def _build_art023_waterfront_links(geo: TerrainGeography, links_by_d: Dict[int, List[Dict[str, Any]]]) -> None:
    """Emit all non-BoatShed ART-023 waterfront infrastructure designs (22 designs across Bridges, Piers, Landings, Embankments, WaterStairs)."""
    # 4 StoneArch bridges across North, Cross, and South canals (D2)
    stone_arch_specs = [
        ("SM_Port_StoneArch_01", 2, "North", 0.62, "BridgeNorthWest"),
        ("SM_Port_StoneArch_02", 2, "North", 0.85, "BridgeNorthEast"),
        ("SM_Port_StoneArch_03", 2, "Cross", 0.45, "BridgeCrossMid"),
        ("SM_Port_StoneArch_04", 2, "South", 0.35, "BridgeSouthEast"),
    ]
    for design, d_num, cname, frac, tag in stone_arch_specs:
        cx, cy, tx, ty = geo.sample_canal_point(cname, frac)
        nx, ny = -ty, tx
        hw = geo.canals[cname]["halfWidthCm"] + 260.0
        z_bank = terrain_elevation_cm(cx, cy, d_num)
        p0 = [int(round(cx - nx * hw)), int(round(cy - ny * hw)), z_bank + 40]
        p1 = [int(round(cx + nx * hw)), int(round(cy + ny * hw)), z_bank + 40]
        links_by_d[d_num].append(
            {
                "id": f"LNK_Port_{tag}",
                "kind": "bridge",
                "pointsCm": [p0, p1],
                "widthCm": 440,
                "heightCm": 380,
                "from": f"PUB_D{d_num}_Junction_01",
                "to": f"PUB_D{d_num}_Junction_02",
                "design": design,
                "ownerId": f"D{d_num}",
            }
        )

    # 3 TimberBridge crossings (D1 North/South canal mouths + D2 Cross canal)
    timber_bridge_specs = [
        ("SM_Port_TimberBridge_01", 1, "North", 0.30, "TimberNorthMouth"),
        ("SM_Port_TimberBridge_02", 1, "South", 0.72, "TimberSouthMouth"),
        ("SM_Port_TimberBridge_03", 2, "Cross", 0.78, "TimberCrossSouth"),
    ]
    for design, d_num, cname, frac, tag in timber_bridge_specs:
        cx, cy, tx, ty = geo.sample_canal_point(cname, frac)
        nx, ny = -ty, tx
        hw = geo.canals[cname]["halfWidthCm"] + 240.0
        z_bank = terrain_elevation_cm(cx, cy, d_num)
        p0 = [int(round(cx - nx * hw)), int(round(cy - ny * hw)), z_bank + 30]
        p1 = [int(round(cx + nx * hw)), int(round(cy + ny * hw)), z_bank + 30]
        links_by_d[d_num].append(
            {
                "id": f"LNK_Port_{tag}",
                "kind": "bridge",
                "pointsCm": [p0, p1],
                "widthCm": 360,
                "heightCm": 360,
                "from": f"PUB_D{d_num}_Junction_01",
                "to": f"PUB_D{d_num}_Junction_02",
                "design": design,
                "ownerId": f"D{d_num}",
            }
        )

    # 4 FreightPier structures extending west from D1 coast into estuary/harbor
    pier_ys = (-22500, -14200, -1600, 11800)
    for idx, py in enumerate(pier_ys, start=1):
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

    # 4 Landing structures along D1, D2, and D6 waterfronts
    landing_specs = [
        ("SM_Port_Landing_01", 1, int(round(geo.coast_x_cm(-18200))) + 100, -18200, int(round(geo.coast_x_cm(-18200))) - 600, -18200, 180),
        ("SM_Port_Landing_02", 1, int(round(geo.coast_x_cm(3200))) + 100, 3200, int(round(geo.coast_x_cm(3200))) - 600, 3200, 180),
        ("SM_Port_Landing_03", 2, -5200, -5450, -5200, -6100, 260),
        ("SM_Port_Landing_04", 6, int(round(geo.coast_x_cm(20400))) + 120, 20400, int(round(geo.coast_x_cm(20400))) - 700, 20400, 200),
    ]
    for idx, (design, d_num, x0, y0, x1, y1, z0) in enumerate(landing_specs, start=1):
        links_by_d[d_num].append(
            {
                "id": f"LNK_Port_Landing_{idx:02d}",
                "kind": "landing",
                "pointsCm": [[x0, y0, z0], [x1, y1, 80]],
                "widthCm": 340,
                "heightCm": 360,
                "from": f"PUB_D{d_num}_Junction_01",
                "to": f"PUB_D{d_num}_Landing_{idx:02d}",
                "design": design,
                "ownerId": f"D{d_num}",
            }
        )

    # 4 Embankment segments along D1 coast and D2 canal banks
    embankment_specs = [
        ("SM_Port_Embankment_01", 1, int(round(geo.coast_x_cm(-24000))) + 150, -24000, int(round(geo.coast_x_cm(-10000))) + 150, -10000, 190),
        ("SM_Port_Embankment_02", 1, int(round(geo.coast_x_cm(-3500))) + 150, -3500, int(round(geo.coast_x_cm(5000))) + 150, 5000, 190),
        ("SM_Port_Embankment_03", 2, -7400, -5500, 2600, -5500, 280),
        ("SM_Port_Embankment_04", 2, -7400, 8100, 1600, 8100, 290),
    ]
    for idx, (design, d_num, x0, y0, x1, y1, z0) in enumerate(embankment_specs, start=1):
        links_by_d[d_num].append(
            {
                "id": f"LNK_Port_Embankment_{idx:02d}",
                "kind": "gallery",
                "pointsCm": [[x0, y0, z0], [x1, y1, z0]],
                "widthCm": 320,
                "heightCm": 360,
                "from": f"PUB_D{d_num}_Junction_01",
                "to": f"PUB_D{d_num}_Junction_02",
                "design": design,
                "ownerId": f"D{d_num}",
            }
        )

    # 3 WaterStair descents along D1, D2, and D6
    water_stair_specs = [
        ("SM_Port_WaterStair_01", 1, int(round(geo.coast_x_cm(-9800))) + 200, -9800, int(round(geo.coast_x_cm(-9800))) - 180, -9800, 195),
        ("SM_Port_WaterStair_02", 2, -3200, 8150, -3200, 7750, 280),
        ("SM_Port_WaterStair_03", 6, int(round(geo.coast_x_cm(18200))) + 240, 18200, int(round(geo.coast_x_cm(18200))) - 200, 18200, 240),
    ]
    for idx, (design, d_num, x0, y0, x1, y1, z0) in enumerate(water_stair_specs, start=1):
        links_by_d[d_num].append(
            {
                "id": f"LNK_Port_WaterStair_{idx:02d}",
                "kind": "stair",
                "pointsCm": [[x0, y0, z0], [x1, y1, 40]],
                "widthCm": 240,
                "heightCm": 340,
                "from": f"PUB_D{d_num}_Junction_01",
                "to": f"PUB_D{d_num}_WaterEdge_{idx:02d}",
                "design": design,
                "ownerId": f"D{d_num}",
            }
        )


def _generate_water_berth_slots(geo: TerrainGeography) -> List[Tuple[int, int, int, int, List[int], List[int], str]]:
    """Build >= 84 geographically valid water berth slots (d_num, bx, by, yaw, shoreA, shoreB, waterSetting).

    All berths sit at Z=0 strictly in real estuary/harbor/canal water, with >= 400 cm clear
    through-channels and shoreACm/shoreBCm on adjacent land or piers.
    """
    slots: List[Tuple[int, int, int, int, List[int], List[int], str]] = []

    # 1. OpenEstuary berths (16 slots) along D1 outer freight piers & D6 western estuary pier (west of coastXYm)
    estuary_ys_d1 = (-25200, -23400, -21400, -19600, -15800, -13000, -10800, -3400, -400, 2400, 10200, 12800)
    for py in estuary_ys_d1:
        cx = int(round(geo.coast_x_cm(py)))
        bx = cx - 2200
        # Moor to adjacent offshore timber pier/dolphin at cx - 1500, Z = 160
        shore_x = cx - 1450
        slots.append((1, bx, py, 90, [shore_x, py - 380, 160], [shore_x, py + 380, 160], "OpenEstuary"))

    estuary_ys_d6 = (17600, 19800, 22200, 24600)
    for py in estuary_ys_d6:
        cx = int(round(geo.coast_x_cm(py)))
        bx = cx - 1900
        shore_x = cx - 1150
        slots.append((6, bx, py, 90, [shore_x, py - 360, 160], [shore_x, py + 360, 160], "OpenEstuary"))

    # 2. ShelteredHarbor berths (24 slots) along D1 western quay face, strictly west of coastXYm
    harbor_ys = (
        -26000, -24200, -22000, -20200, -18400, -16600, -14800, -12400, -10400, -8600,
        -4200, -2600, -1000, 600, 2200, 3800, 5200, 9400, 11000, 12600, 14000,
    )
    for py in harbor_ys:
        cx = int(round(geo.coast_x_cm(py)))
        bx = cx - 560
        shore_x = cx + 180
        slots.append((1, bx, py, 90, [shore_x, py - 340, 185], [shore_x, py + 340, 185], "ShelteredHarbor"))

    # Additional 3 ShelteredHarbor berths in D6 western cove
    for py in (18600, 21000, 23400):
        cx = int(round(geo.coast_x_cm(py)))
        bx = cx - 580
        shore_x = cx + 180
        slots.append((6, bx, py, 90, [shore_x, py - 320, 190], [shore_x, py + 320, 190], "ShelteredHarbor"))

    # 3. ShallowShore berths (12 slots) along D1 & D6 stepped waterfront landings
    shallow_d1_ys = (-23000, -17500, -11500, -1800, 1400, 4600, 10200, 13400)
    for py in shallow_d1_ys:
        cx = int(round(geo.coast_x_cm(py)))
        bx = cx - 1150
        shore_x = cx + 120
        slots.append((1, bx, py, 90, [shore_x, py - 260, 150], [shore_x, py + 260, 150], "ShallowShore"))
    for py in (16800, 19200, 21600, 24000):
        cx = int(round(geo.coast_x_cm(py)))
        bx = cx - 1100
        shore_x = cx + 120
        slots.append((6, bx, py, 90, [shore_x, py - 260, 150], [shore_x, py + 260, 150], "ShallowShore"))

    # 4. MainCanal berths (16 slots) along North & South canals in D1 & D2
    # Canal halfWidth is 700 cm; place berths at +/- 480 cm from centerline (strictly in water,
    # leaving central >= 400 cm through-channel clear) and shore anchors at +/- 820 cm on dry bank.
    north_fracs = (0.18, 0.28, 0.42, 0.54, 0.68, 0.78, 0.88, 0.94)
    for idx, frac in enumerate(north_fracs):
        cx, cy, tx, ty = geo.sample_canal_point("North", frac)
        nx, ny = -ty, tx
        side = 1.0 if idx % 2 == 0 else -1.0
        bx = int(round(cx + nx * side * 480.0))
        by = int(round(cy + ny * side * 480.0))
        d_num = 1 if bx < -8000 else 2
        z_bank = terrain_elevation_cm(cx + nx * side * 820.0, cy + ny * side * 820.0, d_num)
        sa = [int(round(cx + nx * side * 820.0 - tx * 220.0)), int(round(cy + ny * side * 820.0 - ty * 220.0)), z_bank]
        sb = [int(round(cx + nx * side * 820.0 + tx * 220.0)), int(round(cy + ny * side * 820.0 + ty * 220.0)), z_bank]
        yaw = int(round(math.degrees(math.atan2(ty, tx))))
        slots.append((d_num, bx, by, yaw, sa, sb, "MainCanal"))

    south_fracs = (0.12, 0.22, 0.34, 0.48, 0.58, 0.68, 0.78, 0.88)
    for idx, frac in enumerate(south_fracs):
        cx, cy, tx, ty = geo.sample_canal_point("South", frac)
        nx, ny = -ty, tx
        side = 1.0 if idx % 2 == 0 else -1.0
        bx = int(round(cx + nx * side * 480.0))
        by = int(round(cy + ny * side * 480.0))
        d_num = 1 if bx < -8000 else 2
        z_bank = terrain_elevation_cm(cx + nx * side * 820.0, cy + ny * side * 820.0, d_num)
        sa = [int(round(cx + nx * side * 820.0 - tx * 220.0)), int(round(cy + ny * side * 820.0 - ty * 220.0)), z_bank]
        sb = [int(round(cx + nx * side * 820.0 + tx * 220.0)), int(round(cy + ny * side * 820.0 + ty * 220.0)), z_bank]
        yaw = int(round(math.degrees(math.atan2(ty, tx))))
        slots.append((d_num, bx, by, yaw, sa, sb, "MainCanal"))

    # 5. NarrowResidentialCanal berths (8 slots) along Cross canal (halfWidth 550 cm -> berth at +/- 410 cm, bank at +/- 680 cm)
    cross_fracs = (0.14, 0.26, 0.36, 0.52, 0.62, 0.72, 0.84, 0.92)
    for idx, frac in enumerate(cross_fracs):
        cx, cy, tx, ty = geo.sample_canal_point("Cross", frac)
        nx, ny = -ty, tx
        side = 1.0 if idx % 2 == 0 else -1.0
        bx = int(round(cx + nx * side * 410.0))
        by = int(round(cy + ny * side * 410.0))
        z_bank = terrain_elevation_cm(cx + nx * side * 680.0, cy + ny * side * 680.0, 2)
        sa = [int(round(cx + nx * side * 680.0 - tx * 180.0)), int(round(cy + ny * side * 680.0 - ty * 180.0)), z_bank]
        sb = [int(round(cx + nx * side * 680.0 + tx * 180.0)), int(round(cy + ny * side * 680.0 + ty * 180.0)), z_bank]
        yaw = int(round(math.degrees(math.atan2(ty, tx))))
        slots.append((2, bx, by, yaw, sa, sb, "NarrowResidentialCanal"))

    # 6. BridgeCrossing berths (8 slots) adjacent to North, Cross, and South canal bridge approaches
    bridge_berths = [
        ("North", 0.35, -1.0),
        ("North", 0.60, 1.0),
        ("North", 0.83, -1.0),
        ("Cross", 0.42, 1.0),
        ("Cross", 0.76, -1.0),
        ("South", 0.30, 1.0),
        ("South", 0.52, -1.0),
        ("South", 0.74, 1.0),
    ]
    for cname, frac, side in bridge_berths:
        cx, cy, tx, ty = geo.sample_canal_point(cname, frac)
        nx, ny = -ty, tx
        hw = geo.canals[cname]["halfWidthCm"]
        off = 410.0 if hw <= 560.0 else 480.0
        bank_off = hw + 130.0
        bx = int(round(cx + nx * side * off))
        by = int(round(cy + ny * side * off))
        d_num = 1 if bx < -8000 else 2
        z_bank = terrain_elevation_cm(cx + nx * side * bank_off, cy + ny * side * bank_off, d_num)
        sa = [int(round(cx + nx * side * bank_off - tx * 180.0)), int(round(cy + ny * side * bank_off - ty * 180.0)), z_bank]
        sb = [int(round(cx + nx * side * bank_off + tx * 180.0)), int(round(cy + ny * side * bank_off + ty * 180.0)), z_bank]
        yaw = int(round(math.degrees(math.atan2(ty, tx))))
        slots.append((d_num, bx, by, yaw, sa, sb, "BridgeCrossing"))

    assert len(slots) == 84, f"Expected 84 water berth slots, got {len(slots)}"
    return slots


def generate_layout_files(repo_root: Optional[Path] = None) -> Dict[str, bytes]:
    """Deterministically compile all v0.2.1 Shuangjin v2 data files in memory."""
    geo = load_geography(repo_root)

    lots_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}
    spaces_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}
    cover_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}
    links_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}
    berths_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}
    scenes_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}
    doors_by_d: Dict[int, List[Dict[str, Any]]] = {d: [] for d in range(1, 7)}

    # Track placed standing lot world AABBs globally for zero overlap.
    occupied_rects: List[Tuple[int, int, int, int]] = []

    # 1. Place the 7 landmarks first at their Shuangjin.vars.json coordinates.
    for lm in LANDMARK_SPECS:
        d_num = lm["district"]
        d_id = DISTRICTS[d_num - 1]["id"]
        cx, cy, cz = lm["center"]
        hx, hy = lm["half"]
        yaw = lm["yaw"]
        fp = [[-hx, -hy], [hx, -hy], [hx, hy], [-hx, hy]]
        aabb = _world_footprint_aabb((cx, cy, cz), yaw, fp)
        occupied_rects.append(aabb)

        lots_by_d[d_num].append(
            {
                "id": lm["id"],
                "kind": "Landmark",
                "districtId": d_id,
                "design": lm["design"],
                "centerCm": [cx, cy, cz],
                "yawDeg": yaw,
                "footprintCm": fp,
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

        # Baked air return link from landmark aperture to overhead return lane.
        air_start = _local_to_world((cx, cy, cz), yaw, (0, -hy - 120, 220))
        links_by_d[d_num].append(
            {
                "id": f"LNK_Air_{lm['id']}",
                "kind": "air",
                "pointsCm": [air_start, [air_start[0], air_start[1], OVERHEAD_LANE_Z_CM]],
                "widthCm": 120,
                "heightCm": 120,
                "from": f"{lm['id']}_Sp_{lm['spaces'][0][0]}",
                "to": f"AIR_D{d_num}_Overhead",
                "design": "None",
                "ownerId": lm["id"],
            }
        )

    # 2. Place 233 modular standing buildings across D1..D6 strictly on dry land east of coastXYm,
    #    clear of all 3 canals, with zero lot-vs-lot overlap, covering all 48 kits and all 64 room layouts.
    preset_cursor = 0
    modular_room_count = 0
    means_tiers = ("Modest", "Working", "Prosperous", "Merchant")
    upkeep_tiers = ("Weathered", "LivedIn", "Maintained", "Refurbished")

    # Per-district dry-land grid search parameters (cols, rows, hx, hy) chosen to easily fit all lots on dry land.
    district_grid_params: Dict[int, Tuple[int, int, int, int, int]] = {
        1: (-16000, -8600, 4, 24, 340),  # X in dry wharf belt east of coastXYm
        2: (-7400, 5900, 9, 16, 400),
        3: (-7400, 14400, 10, 6, 440),
        4: (7100, 14400, 4, 16, 420),
        5: (15600, 22900, 6, 22, 350),
        6: (-13000, 22400, 12, 4, 460),  # Dry headland east of D6 coastXYm
    }

    for d_info in DISTRICTS:
        d_num = d_info["num"]
        d_id = d_info["id"]
        count = d_info["modular"]
        min_y, max_y = d_info["minY"], d_info["maxY"]
        gx0, gx1, cols, rows, half_sz = district_grid_params[d_num]
        step_x = (gx1 - gx0) // cols
        step_y = (max_y - min_y) // rows
        hx = min(half_sz, max(280, (step_x - 240) // 2))
        hy = min(half_sz, max(280, (step_y - 240) // 2))

        placed = 0
        district_lots: List[Dict[str, Any]] = []

        for r in range(rows):
            for c in range(cols):
                if placed >= count:
                    break
                cx = gx0 + step_x // 2 + c * step_x
                cy = min_y + step_y // 2 + r * step_y
                yaw = (0, 90, 180, -90)[(r + c) % 4]
                fp = [[-hx, -hy], [hx, -hy], [hx, hy], [-hx, hy]]
                cz = terrain_elevation_cm(cx, cy, d_num)

                if not _lot_is_dry_and_clear(geo, (cx, cy, cz), yaw, fp, occupied_rects, pad_cm=160):
                    continue

                b_idx = placed + 1
                bid = f"BLD_D{d_num}_{b_idx:03d}"
                design_idx = ((r * 3 + c) % 8) + 1
                design = f"SM_Kit_D{d_num}_{design_idx:02d}"
                use_name = d_info["uses"][(placed + _digest_int(bid, 3)) % len(d_info["uses"])]

                aabb = _world_footprint_aabb((cx, cy, cz), yaw, fp)
                occupied_rects.append(aabb)

                lot = {
                    "id": bid,
                    "kind": "Modular",
                    "districtId": d_id,
                    "design": design,
                    "centerCm": [cx, cy, cz],
                    "yawDeg": yaw,
                    "footprintCm": fp,
                    "use": use_name,
                    "means": means_tiers[_digest_int(bid + ":m", len(means_tiers))],
                    "upkeep": upkeep_tiers[_digest_int(bid + ":u", len(upkeep_tiers))],
                    "detailId": f"DTL_{bid}",
                }
                lots_by_d[d_num].append(lot)
                district_lots.append(lot)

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

                roof_z = min(740, 5900 - cz)
                cover_by_d[d_num].append(
                    {
                        "id": f"COV_{bid}",
                        "ownerId": bid,
                        "boxCm": _world_box_from_local((cx, cy, cz), yaw, hx, hy, 0, roof_z),
                        "kind": "Room",
                    }
                )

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

                air_exit = _local_to_world((cx, cy, cz), yaw, (0, -hy - 100, 520))
                links_by_d[d_num].append(
                    {
                        "id": f"LNK_Air_{bid}",
                        "kind": "air",
                        "pointsCm": [air_exit, [air_exit[0], air_exit[1], OVERHEAD_LANE_Z_CM]],
                        "widthCm": 100,
                        "heightCm": 100,
                        "from": sp1_id,
                        "to": f"AIR_D{d_num}_Overhead",
                        "design": "None",
                        "ownerId": bid,
                    }
                )

                placed += 1

        if placed != count:
            raise RuntimeError(f"District D{d_num} placed {placed}/{count} modular buildings on dry land")

        # 3. Open-air BoatShed structures (excluded from standingBuildingCount; covers all 3 SM_Port_BoatShed_01..03).
        for oa_i in range(1, 3):
            oa_id = f"OA_D{d_num}_{oa_i:02d}"
            # Place on dry waterfront/district margin
            if d_num == 1:
                oy = -19000 + oa_i * 9000
                ox = int(round(geo.coast_x_cm(oy))) + 220
            elif d_num == 6:
                oy = 17400 + oa_i * 1200
                ox = int(round(geo.coast_x_cm(oy))) + 400
            else:
                ox = gx0 + 500 + oa_i * 1100
                oy = max_y - 500
            oz = terrain_elevation_cm(ox, oy, d_num)
            shed_idx = ((d_num + oa_i - 2) % 3) + 1
            lots_by_d[d_num].append(
                {
                    "id": oa_id,
                    "kind": "OpenAir",
                    "districtId": d_id,
                    "design": f"SM_Port_BoatShed_{shed_idx:02d}",
                    "centerCm": [ox, oy, oz],
                    "yawDeg": 0,
                    "footprintCm": [[-300, -220], [300, -220], [300, 220], [-300, 220]],
                    "use": "CoveredBoatShed",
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

        # 4. District circulation links & overhead air return backbone to Home.
        mid_x = (gx0 + gx1) // 2
        mid_y = (min_y + max_y) // 2
        mid_z = terrain_elevation_cm(mid_x, mid_y, d_num)
        link_defs = [
            ("street", "MainStreet", [[gx0 + 200, mid_y, mid_z], [gx1 - 200, mid_y, mid_z]], 480, 600, "None"),
            ("lane", "BackAlley", [[gx0 + 200, min_y + 500, mid_z], [gx1 - 200, min_y + 500, mid_z]], 220, 400, "None"),
            ("roof", "RoofRun", [[gx0 + 400, mid_y, mid_z + 760], [gx1 - 400, mid_y, mid_z + 760]], 140, 260, "None"),
            ("drainage", "StormDrain", [[gx0 + 200, mid_y - 220, mid_z - 10], [gx1 - 200, mid_y - 220, mid_z - 10]], 40, 40, "None"),
            ("planting_edge", "PlantingStrip", [[gx0 + 300, mid_y + 260, mid_z], [gx1 - 300, mid_y + 260, mid_z]], 120, 200, "None"),
            ("air", "OverheadToHome", [[mid_x, mid_y, OVERHEAD_LANE_Z_CM], [HOME_POSE_CM[0], HOME_POSE_CM[1], OVERHEAD_LANE_Z_CM], list(HOME_POSE_CM)], 240, 240, "None"),
        ]
        for l_kind, l_tag, pts, w_cm, h_cm, l_design in link_defs:
            links_by_d[d_num].append(
                {
                    "id": f"LNK_D{d_num}_{l_tag}",
                    "kind": l_kind,
                    "pointsCm": pts,
                    "widthCm": w_cm,
                    "heightCm": h_cm,
                    "from": f"AIR_D{d_num}_Overhead" if l_kind == "air" else f"PUB_D{d_num}_Junction_01",
                    "to": "AIR_Home_Pose" if l_kind == "air" else f"PUB_D{d_num}_Junction_02",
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
                    "centerCm": [hcx, hcy - 340, hcz],
                    "yawDeg": host_lot["yawDeg"],
                    "activity": act,
                    "items": items,
                }
            )

    # Emit canal polyline links directly from Shuangjin.vars.json canals.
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

    # Emit all 22 non-BoatShed ART-023 waterfront infrastructure designs in Links.
    _build_art023_waterfront_links(geo, links_by_d)

    # 6. Place exactly 84 moored vessel berths strictly in water (Z=0) across all 6 waterSettings and 18 designs.
    water_slots = _generate_water_berth_slots(geo)
    berth_idx = 0
    for cls_name, design_cnt, total_cnt in VESSEL_CLASS_QUOTAS:
        for k in range(total_cnt):
            d_num, bx, by, yaw, shore_a, shore_b, ws = water_slots[berth_idx]
            berth_idx += 1
            d_var = (k % design_cnt) + 1
            design = f"SM_Vessel_{cls_name}_{d_var:02d}"
            berths_by_d[d_num].append(
                {
                    "id": f"BRTH_{berth_idx:03d}",
                    "design": design,
                    "centerCm": [bx, by, 0],
                    "yawDeg": yaw,
                    "loadId": f"LOAD_{cls_name}_{k + 1:02d}",
                    "shoreACm": shore_a,
                    "shoreBCm": shore_b,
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


def validate_layout_files(files: Dict[str, bytes], repo_root: Optional[Path] = None) -> List[str]:
    """Validate all §2.1, §2.2, §2.4, §3 and geographic water/land invariants."""
    errors: List[str] = []
    geo = load_geography(repo_root)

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

    lots = rows_by_kind.get("Lots", [])
    spaces = rows_by_kind.get("Spaces", [])
    covers = rows_by_kind.get("Cover", [])
    links = rows_by_kind.get("Links", [])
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

    # Geographic invariant 1: Zero wet standing buildings (all corners east of coastXYm & clear of canals).
    standing_aabbs: List[Tuple[str, Tuple[int, int, int, int]]] = []
    for lot in standing_lots:
        center = lot["centerCm"]
        yaw = lot["yawDeg"]
        fp = lot["footprintCm"]
        for sx, sy in _world_footprint_sample_points(center, yaw, fp):
            if sx < geo.coast_x_cm(sy):
                errors.append(f"Wet standing building {lot['id']} west of coastXYm at ({sx},{sy}) < {geo.coast_x_cm(sy):.0f}")
                break
            if geo.is_in_canal(sx, sy, 0.0):
                errors.append(f"Wet standing building {lot['id']} inside canal at ({sx},{sy})")
                break
        standing_aabbs.append((lot["id"], _world_footprint_aabb(center, yaw, fp)))

    # Geographic invariant 2: Zero lot-vs-lot footprint overlap among standing buildings.
    for i in range(len(standing_aabbs)):
        id_a, (ax0, ay0, ax1, ay1) = standing_aabbs[i]
        for j in range(i + 1, len(standing_aabbs)):
            id_b, (bx0, by0, bx1, by1) = standing_aabbs[j]
            if not (ax1 <= bx0 or ax0 >= bx1 or ay1 <= by0 or ay0 >= by1):
                errors.append(f"Footprint overlap between standing lots {id_a} and {id_b}")

    # Geographic invariant 3: Zero dry inland berths; all 84 berths at Z=0 strictly in estuary/harbor/canal water,
    # covering all 6 waterSettings and all 18 vessel designs with >= 400 cm clear through-channels.
    seen_ws: set[str] = set()
    seen_vessel_designs: set[str] = set()
    for b in berths:
        bx, by, bz = b["centerCm"]
        seen_ws.add(b["waterSetting"])
        seen_vessel_designs.add(b["design"])
        if bz != 0:
            errors.append(f"Berth {b['id']} Z={bz} != 0")
        if not geo.is_in_water(bx, by):
            errors.append(f"Dry inland berth {b['id']} at ({bx},{by}) outside estuary and canals")
        # For canal berths (east of coastXYm), verify >= 400 cm clear through-channel (|offset| >= 200 cm)
        if bx >= geo.coast_x_cm(by):
            cname, dist, hw = geo.nearest_canal_info(bx, by)
            if dist < CLEAR_CHANNEL_HALF_CM:
                errors.append(f"Berth {b['id']} encroaches on 400cm through-channel of canal {cname} (dist={dist:.1f}cm)")
            if dist > hw:
                errors.append(f"Berth {b['id']} outside canal {cname} water (dist={dist:.1f}cm > {hw:.1f}cm)")

    missing_ws = set(WATER_SETTINGS) - seen_ws
    if missing_ws:
        errors.append(f"Missing waterSettings across berths: {sorted(missing_ws)}")
    if len(seen_vessel_designs) != 18:
        errors.append(f"Expected 18 unique vessel designs across berths, got {len(seen_vessel_designs)}")

    # Geographic invariant 4: All 25 contracted ART-023 waterfront infrastructure designs present.
    emitted_designs = {l.get("design", "") for l in links} | {l.get("design", "") for l in lots if l["kind"] == "OpenAir"}
    missing_art023 = [d for d in ART023_REQUIRED_DESIGNS if d not in emitted_designs]
    if missing_art023:
        errors.append(f"Missing ART-023 waterfront designs ({len(missing_art023)}): {missing_art023[:5]}")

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

    repo_root = args.repo_root.resolve() if args.repo_root else _default_repo_root()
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
        print(f"LAYOUT_WRITTEN files={len(files_a)} revision={REVISION}")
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

    print(f"LAYOUT_CHECK_OK files={len(files_a)} revision={REVISION} standing=240 berths=84 scenes=72 art023=25")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
