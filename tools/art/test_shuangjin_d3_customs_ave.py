"""T-TOOL-38. Headless reloaded-FBX verification for Z2_CustomsAvenue (ARCH-006 / ARCH-010 / ARCH-014)."""

from __future__ import annotations

import hashlib
import itertools
import json
import math
from pathlib import Path
import struct
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / folder) for folder in ("art", "dcc", "ue_import")]

import build_shuangjin_interiors as interiors
import build_shuangjin_scenes as scenes
import shuangjin_common as sj
from import_shuangjin_assets import Plan
from regions.shuangjin import d3
from regions.shuangjin.d3 import subzone_customs_ave as zone
from test_shuangjin_d3_a import FROZEN, district, placements
from test_shuangjin_d5_a import _bvh_tris_intersect, _world_tris
from test_shuangjin_sites import (
    closed_shell,
    feet,
    landscape,
    mesh,
    mesh_parts,
    surface,
    triangles,
    world,
)


EXPECTED_Z2_LOTS = frozenset(
    f"BLD_D3_{n:03d}"
    for n in (1, 2, 3, 4, 5, 6, 7, 9, 10, 11, 12, 13, 14, 15, 16, 17, 37, 44, 50)
)
EXPECTED_OPEN_STOREFRONTS = frozenset(
    ("BLD_D3_002", "BLD_D3_003", "BLD_D3_007", "BLD_D3_037", "BLD_D3_044")
)
HUB_D3_01_ODD_STALLS_SHA256 = (
    "ca5e30b06c5910f11ff65c3120607f39a1db71a6283ca54d5a744e8bece80efa"
)
FORBIDDEN_GROUND_TRADE_VARIANTS = frozenset(
    ("SM_Int_Furniture_07", "SM_Int_Furniture_21")
)
FORBIDDEN_ASSAY_HERB_VARIANTS = frozenset(
    ("SM_Trace_Medicine_03", "SM_Trace_Medicine_07", "SM_Trace_Medicine_11", "SM_Trace_Medicine_15")
)
FORBIDDEN_PALE_WALNUT_WEAR_VARIANTS = frozenset(
    ("SM_Trace_Wear_02", "SM_Trace_Wear_16", "SM_Trace_Wear_25")
)
Z2_WEATHERED_SOUTH_HARBOR_LOTS = frozenset(
    ("BLD_D3_001", "BLD_D3_003", "BLD_D3_007", "BLD_D3_013", "BLD_D3_015", "BLD_D3_037")
)
Z2_REFURBISHED_LOTS = frozenset(zone.Z2_REFURBISHED_LOT_IDS)
Z2_ASSAY_LOTS = frozenset(("BLD_D3_001", "BLD_D3_050"))
Z2_STUDY_4_DISTANCES_CM = {
    "BLD007_Study_050cm": 50.0,
    "BLD007_Study_100cm": 100.0,
    "BLD007_Study_200cm": 200.0,
    "BLD007_Study_300cm": 300.0,
}
CLOSED_BACK_CABINET_VARIANTS = frozenset(
    (
        "SM_Int_Furniture_16",
        "SM_Int_Furniture_22",
        "SM_Int_Furniture_28",
        "SM_Int_Furniture_34",
        "SM_Int_Furniture_40",
    )
)
HANGING_SITE_IDS = (
    "CustomsSpan_Approach",
    "CustomsSpan_Return",
    "BrokerCorner_TariffBoard",
    "CourierWest_DispatchSign",
    "BrokerSouth_GuildSign",
    "WestBank_CourierSign",
    "BrokerEast_GuildSign",
) + zone.Z2_EAVE_LANTERN_IDS
GROUND_SITE_IDS = (
    "BrokerCorner_SampleBasket",
    "BrokerCorner_TeaCrate",
    "CourierWest_ParcelCrate",
    "CourierWest_SampleBasket",
    "BrokerSouth_SampleBasket",
    "BrokerSouth_TeaBale",
    "WestBank_ParcelHamper",
    "BrokerEast_TeaHamper",
    "BrokerEast_SampleBasket",
)
EXTERIOR_WEAR_SITE_IDS = zone.Z2_EXTERIOR_WEAR_IDS


def _dist_to_polyline_2d(px: float, py: float, points: list[list[float]]) -> float:
    """Minimum Euclidean 2D distance from (px, py) to a polyline in cm."""
    best = float("inf")
    for a, b in zip(points, points[1:]):
        ax, ay = float(a[0]), float(a[1])
        bx, by = float(b[0]), float(b[1])
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2)) if l2 > 0 else 0.0
        best = min(best, math.hypot(px - (ax + t * dx), py - (ay + t * dy)))
    return best


def _row_visible_tris(row: dict) -> np.ndarray:
    """Return world-space visible triangles (N, 3, 3) in cm for a Plan row."""
    ext = mesh(row["variant"])
    vis = next(faces for _, faces in triangles(ext))
    return world(vis.reshape(-1, 3), row).reshape(-1, 3, 3)


def _ray_hits_aabb(p0: np.ndarray, p1: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> bool:
    """Slab test for segment p0->p1 intersecting axis-aligned bounding box [lo, hi]."""
    d = p1 - p0
    tmin, tmax = 0.0, 1.0
    for axis in range(3):
        if abs(d[axis]) < 1e-8:
            if p0[axis] < lo[axis] or p0[axis] > hi[axis]:
                return False
        else:
            t1 = (lo[axis] - p0[axis]) / d[axis]
            t2 = (hi[axis] - p0[axis]) / d[axis]
            if t1 > t2:
                t1, t2 = t2, t1
            tmin = max(tmin, t1)
            tmax = min(tmax, t2)
            if tmin > tmax:
                return False
    return True


class CustomsAvenueZ2Test(unittest.TestCase):
    """Reloaded-FBX geometry, authenticity, clearance, and zero-drift checks for Z2."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.heights = scenes.terrain()
        cls.recipes = district(cls.layout, cls.catalog)
        cls.specs = zone.build_stall_and_scene_specs(cls.layout, cls.heights)
        cls.keys = [*cls.specs["stalls"], *cls.specs["scenes"]]
        cls.lots = {lot["id"]: lot for lot in cls.layout["Lots"]}
        cls.doors = {
            door["buildingId"]: door
            for door in cls.layout.get("DoorsIndex", {}).get("doors", [])
        }

        def grade(x: float, y: float) -> float:
            return float(landscape(cls.heights, np.array([[x, y, 0.0]])).mean())

        cls.plan = Plan(cls.layout, cls.catalog)
        for district_idx in range(1, 7):
            cls.plan.add(
                district_idx,
                f"Street_D{district_idx}",
                f"D{district_idx}",
                f"SM_Street_D{district_idx}_Connections",
                (0, 0, 0),
                0,
            )
        for conn in cls.layout["Connectives"]:
            if conn["id"].startswith("CONN_D3_"):
                cls.plan.add(
                    3,
                    conn["id"],
                    conn["id"],
                    conn["design"],
                    conn["centerCm"],
                    conn["yawDeg"],
                )
        cls.plan.buildings(grade)
        cls.plan.customs_goods()
        cls.plan.customs_yard()
        cls.protected_before = {
            key: repr(row)
            for key, row in cls.plan.rows.items()
            if key in ("CONN_D3_003", "CONN_D3_041", "CONN_D3_057")
            or key.startswith(("CustomsScale_", "CustomsYard_"))
        }
        before_ids = set(cls.plan.rows)
        zone.build_site_items(cls.plan)
        cls.z2_site_ids = [key for key in cls.plan.rows if key not in before_ids]

    def test_ownership_and_frozen_hub_zero_drift(self) -> None:
        """Z2 partition matches spec and protected HUB_D3_01 + CustomsHouse have zero drift."""
        room_specs = zone.build_room_specs(self.layout)
        z2_spaces = [s for s in self.layout["Spaces"] if s["buildingId"] in EXPECTED_Z2_LOTS]
        self.assertEqual(set(room_specs), {s["id"] for s in z2_spaces})
        self.assertEqual(len(EXPECTED_Z2_LOTS), 19)
        self.assertEqual(len(room_specs), 37)

        open_lots = {
            s["buildingId"] for s in z2_spaces if s["hasOpenFrontCounter"]
        }
        self.assertEqual(open_lots, EXPECTED_OPEN_STOREFRONTS)
        self.assertEqual(set(self.specs["stalls"]), {"STL_D3_019", "STL_D3_029"})
        self.assertEqual(
            set(self.specs["scenes"]),
            {"SCN_D3_08", "SCN_D3_17", "SCN_D3_28", "SCN_D3_32"},
        )
        self.assertEqual(zone.OWNED_CONNECTIVES, ("SM_Conn_OverheadSpan_03",))
        self.assertTrue(d3.PROTECTED_D3_IDS.isdisjoint(self.keys))
        self.assertTrue(d3.PROTECTED_D3_IDS.isdisjoint(self.specs["ground_bearings"]))
        self.assertTrue(d3.FROZEN_D3_FBXS.isdisjoint(zone.OWNED_CONNECTIVES))

        # Byte-identical SHA-256 verification on frozen D3 landmark & connective FBXs.
        self.assertEqual(FROZEN.keys(), d3.FROZEN_D3_FBXS)
        for name, expected_sha in FROZEN.items():
            fbx_path = ROOT / self.catalog[name]["mesh"]
            actual_sha = hashlib.sha256(fbx_path.read_bytes()).hexdigest()
            self.assertEqual(actual_sha, expected_sha, name)

        # Byte-identical HUB_D3_01 odd stalls recipe digest and Plan protected rows.
        odd_stalls = [self.recipes[f"STL_D3_{n:03d}"] for n in range(1, 16, 2)]
        odd_sha = hashlib.sha256(
            json.dumps(odd_stalls, sort_keys=True).encode("utf-8")
        ).hexdigest()
        self.assertEqual(odd_sha, HUB_D3_01_ODD_STALLS_SHA256)
        self.assertGreater(len(self.protected_before), 3)
        for key, before in self.protected_before.items():
            self.assertEqual(before, repr(self.plan.rows[key]), key)

    def test_overhead_span_shell_and_wind_pins(self) -> None:
        """SM_Conn_OverheadSpan_03 preserves closed shell, >=375cm headroom, and 7 wind panels."""
        name = "SM_Conn_OverheadSpan_03"
        stock = self.catalog[name]
        ext = mesh(name)
        self.assertEqual(ext.material_names, stock["slots"])
        self.assertLessEqual(len(ext.render_polys), 25000)
        self.assertTrue(closed_shell(ext.render_polys))
        self.assertTrue(ext.collision_hulls)
        for sock_key, pos in stock["sockets"].items():
            np.testing.assert_allclose(ext.sockets_cm[f"SOCKET_{name}_{sock_key}"], pos, atol=0.01)
        verts_cm = np.asarray(ext.render_verts_m) * 100.0
        np.testing.assert_allclose(np.ptp(verts_cm, axis=0), stock["spanCm"], atol=1.0)
        for kind, faces in triangles(ext):
            self.assertGreaterEqual(faces[:, :, 2].min(), -0.01, kind)
            crossing = faces[
                (faces[:, :, 1].min(axis=1) < 100.0) & (faces[:, :, 1].max(axis=1) > -100.0)
            ]
            self.assertGreaterEqual(crossing[:, :, 2].min(), 375.0)
            for radius, height in ((42.0, 192.0), (28.0, 220.0)):
                below = faces[faces[:, :, 2].min(axis=1) <= height]
                self.assertGreaterEqual(np.abs(below[:, :, 1]).min(), radius)

        weights = np.asarray(ext.color_layers["WindWeights"]).reshape(-1, 3, 4)[:, :, 0]
        uv = np.asarray(ext.uv0_per_corner).reshape(-1, 3, 2)
        moving = 0
        for part in mesh_parts(ext):
            red = weights[part]
            if not red.any():
                continue
            moving += 1
            self.assertTrue(np.all(np.asarray(ext.poly_material_indices)[part] == 1))
            self.assertEqual(red.min(), 0)
            self.assertGreater(red.max(), 0.9)
            points = np.asarray(ext.render_verts_m)[np.asarray(ext.render_polys)[part]] * 100.0
            fixed = (
                np.abs(points[:, :, 0]) > 119.9
                if np.ptp(points[:, :, 0]) > 200.0
                else points[:, :, 2] > 466.9
            )
            self.assertTrue(fixed.any())
            self.assertFalse(red[fixed].any())
            self.assertGreater(uv[part, :, 1].min(), 0.5)
        self.assertEqual(moving, 7)

    def test_interiors_5b_craft_and_contacts(self) -> None:
        """All 37 Z2 interiors satisfy clearances, <=1.0cm support, 0 BVH hits, and trade craft."""
        room_specs = zone.build_room_specs(self.layout)
        z2_spaces = [s for s in self.layout["Spaces"] if s["buildingId"] in EXPECTED_Z2_LOTS]
        shells: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        ground_signatures: dict[tuple, list[str]] = {}
        open_count = 0

        for space in z2_spaces:
            sid = space["id"]
            bid = space["buildingId"]
            lot = self.lots[bid]
            items = room_specs[sid](space, lot, self.catalog)
            interiors.validate(items, space, self.catalog, lot)

            if space["floor"] == 0:
                sig = tuple((o["variant"], tuple(o["offsetCm"]), o["yawDeg"]) for o in items)
                ground_signatures.setdefault(sig, []).append(sid)
                per_parent_variants: dict[str, set[str]] = {}
                for obj in items:
                    self.assertNotIn(
                        obj["variant"],
                        FORBIDDEN_GROUND_TRADE_VARIANTS,
                        f"{sid}/{obj['id']} uses forbidden domestic ground prop",
                    )
                    self.assertFalse(
                        obj["variant"].startswith("SM_Trace_Meal_"),
                        f"{sid}/{obj['id']} places domestic meal prop on trade ground floor",
                    )
                    self.assertNotEqual(
                        obj["variant"],
                        "SM_Trace_Document_07",
                        f"{sid}/{obj['id']} uses apothecary 藥 ledger in Customs Avenue trade room",
                    )
                    if bid in Z2_ASSAY_LOTS:
                        self.assertNotIn(
                            obj["variant"],
                            FORBIDDEN_ASSAY_HERB_VARIANTS,
                            f"{sid}/{obj['id']} places wrapped herb packets in silver AssayRoom",
                        )
                    if obj["supportId"] not in ("Ground", "Soffit"):
                        seen_on_parent = per_parent_variants.setdefault(obj["supportId"], set())
                        self.assertNotIn(
                            obj["variant"],
                            seen_on_parent,
                            f"{sid}/{obj['id']} duplicates {obj['variant']} on {obj['supportId']}",
                        )
                        seen_on_parent.add(obj["variant"])
                hearth = space["purpose"] in ("Kitchen", "Dining", "Workshop", "TeaParlor")
                family = "HearthEmbers" if hearth else "InteriorLamp"
                count = 4 if hearth else 6
                found_bay = any(
                    self.plan.floor_fixture(
                        space, f"SM_Light_{family}_{idx:02d}", self.doors.get(bid), items, 0
                    )
                    is not None
                    for idx in range(1, count + 1)
                )
                self.assertTrue(found_bay, f"{sid}: no clear {family} bay for Plan.dressing")

            if space["hasOpenFrontCounter"]:
                open_count += 1
                ids = {obj["id"] for obj in items}
                self.assertGreaterEqual(len(items), 16, sid)
                self.assertTrue(
                    {"Counter", "Shelves", "TradeLamp", "WorkBench", "Kettle"} <= ids,
                    sid,
                )
                if bid == "BLD_D3_007":
                    counter_vars = {
                        obj["variant"] for obj in items if obj["supportId"] == "Counter"
                    }
                    self.assertTrue(
                        {
                            "SM_Int_Decor_28",       # Brass balance + 3 graduated brass cash weights
                            "SM_Trace_Document_03",  # Spread open tea (茶) tariff estimation ledger
                            "SM_Trace_Ceramic_17",   # Terracotta fluted stoneware tea-sample bowl
                            "SM_Trace_Ceramic_24",   # Deep terracotta stoneware tasting bowl
                            "SM_Trace_Ceramic_01",   # Speckled celadon stoneware cup
                            "SM_Trace_Personal_14",  # Tied bamboo tally/brush mat
                            "SM_Trace_Personal_05",  # Brass-clasped cash-weight & seal case
                        }
                        <= counter_vars,
                        f"BLD_D3_007 Counter missing Wave 4 micro-detail props: {sorted(counter_vars)}",
                    )
                    rail_vars = {
                        obj["variant"] for obj in items if obj["supportId"] == "AppraisalRail"
                    }
                    self.assertTrue(
                        {"SM_Int_Decor_46", "SM_Int_Decor_13"} <= rail_vars,
                        f"BLD_D3_007 AppraisalRail missing bamboo TallyBoard (D46) or Kettle (D13): {sorted(rail_vars)}",
                    )
                    all_vars = {obj["variant"] for obj in items}
                    self.assertIn("SM_Int_Decor_29", all_vars)
                    self.assertIn("SM_Int_Decor_10", all_vars)

            design = lot["design"]
            if design not in shells:
                verts = np.array([v for v, _ in mesh(design).collision_hulls.values()]) * 100.0
                shells[design] = verts.min(axis=1), verts.max(axis=1)
            low, high = shells[design]
            parents = {obj["id"]: obj for obj in items}
            placed_tris: dict[str, np.ndarray] = {}
            clear_box = space["clearBoxCm"]

            for obj in items:
                if obj["variant"] in CLOSED_BACK_CABINET_VARIANTS:
                    ox, oy, _ = obj["offsetCm"]
                    rad = math.radians(obj["yawDeg"])
                    fx, fy = math.sin(rad), -math.cos(rad)
                    with self.subTest(space=sid, cabinet=obj["id"]):
                        self.assertFalse(
                            (clear_box[3] - ox < 85.0 and fx > 0.5)
                            or (ox - clear_box[0] < 85.0 and fx < -0.5)
                            or (clear_box[4] - oy < 85.0 and fy > 0.5)
                            or (oy - clear_box[1] < 85.0 and fy < -0.5),
                            f"Closed-back cabinet faces into wall: {sid}/{obj['id']} yaw={obj['yawDeg']}",
                        )
                box = np.array(interiors.envelope(obj, self.catalog)) + space["anchorCm"] * 2
                hits = ((box[:3] < high - 0.001) & (box[3:] > low + 0.001)).all(axis=1)
                with self.subTest(space=sid, obj=obj["id"]):
                    self.assertFalse(hits.any(), f"shell UBX hit: {sid}/{obj['id']}")
                    if obj["id"] == "TradeLamp":
                        self.assertTrue(
                            interiors.lamp_bears_on_soffit(mesh(design), obj["offsetCm"])
                        )
                    elif obj["supportId"] == "Ground":
                        for x, y in itertools.product(box[[0, 3]], box[[1, 4]]):
                            inside = (low[:, :2] - 0.001 <= (x, y)) & (
                                high[:, :2] + 0.001 >= (x, y)
                            )
                            self.assertTrue(
                                (inside.all(axis=1) & (abs(high[:, 2] - box[2]) < 0.001)).any(),
                                f"floor slab gap: {sid}/{obj['id']}",
                            )
                    else:
                        parent = parents[obj["supportId"]]
                        top = _world_tris(
                            mesh(parent["variant"]), parent["offsetCm"], parent["yawDeg"]
                        )
                        local = interiors.envelope(obj, self.catalog)
                        corners = np.array(
                            [
                                (x, y, local[2])
                                for x in (local[0], local[3])
                                for y in (local[1], local[4])
                            ]
                        )
                        self.assertLessEqual(
                            abs(surface(top, corners, 1.0) - local[2]).max(), 1.0
                        )
                lift = 0.01 if obj["supportId"] not in ("Ground", "Soffit") else 0.0
                placed_tris[obj["id"]] = _world_tris(
                    mesh(obj["variant"]), obj["offsetCm"], obj["yawDeg"], lift
                )

            for a_id, b_id in itertools.combinations(placed_tris, 2):
                with self.subTest(space=sid, pair=(a_id, b_id)):
                    self.assertFalse(
                        _bvh_tris_intersect(placed_tris[a_id], placed_tris[b_id])
                    )

        self.assertEqual(open_count, 5)
        duplicates = [ids for ids in ground_signatures.values() if len(ids) > 1]
        self.assertEqual(duplicates, [], f"Duplicate ground-floor layouts: {duplicates}")

    def test_stalls_scenes_and_westbank_sync(self) -> None:
        """All 2 Z2 stalls and 4 scenes resolve cleanly with <=1.0cm support and 0 BVH clashes."""
        # Verify SCN_D3_32 synchronized to ARCH-003 WestBank freight stone bed (D3-F-032).
        self.assertEqual(self.specs["scenes"]["SCN_D3_32"]["pitch"], (-6460, -21400, 90))
        scn32 = self.recipes["SCN_D3_32"]
        scn32_depth = scn32["apronCm"][1]
        self.assertAlmostEqual(scn32["workAnchorCm"][0], -6460.0 - scn32_depth / 2.0, delta=1.5)
        self.assertAlmostEqual(scn32["workAnchorCm"][1], -21400.0, delta=1.0)
        self.assertAlmostEqual(scn32["workAnchorCm"][2], 382.0, delta=1.0)

        # Verify SCN_D3_08 customs seal contract, SCN_D3_32 Wave 4 craft, and STL_D3_029 steam source.
        scn08 = self.recipes["SCN_D3_08"]
        self.assertEqual(scn08["activity"], "MarketStall")
        self.assertIn("Seal", scn08["task"])
        self.assertTrue(
            {"SM_Trace_Document_04", "SM_Trace_Document_11", "SM_Trace_Personal_14", "SM_Trace_Ceramic_17"}
            <= {o["variant"] for o in placements(scn08) if o["supportId"] != "Ground"}
        )
        scn32_top = {o["variant"] for o in placements(scn32) if o["supportId"] != "Ground"}
        self.assertNotIn("SM_Trade_Goods_17", scn32_top)
        self.assertTrue(
            {"SM_Trade_Goods_01", "SM_Trace_Personal_11", "SM_Trace_Ceramic_17"} <= scn32_top
        )
        scn28_top = {o["variant"] for o in placements(self.recipes["SCN_D3_28"]) if o["supportId"] != "Ground"}
        self.assertTrue(FORBIDDEN_ASSAY_HERB_VARIANTS.isdisjoint(scn28_top))
        stl29 = self.recipes["STL_D3_029"]
        self.assertIn("steamSourceCm", stl29)
        self.assertEqual(self.specs["stalls"]["STL_D3_029"]["back_stock"], "A2")

        for key in self.keys:
            row = self.recipes[key]
            self.assertGreaterEqual(row["walkLaneClearCm"], 200.0, key)
            self.assertTrue(any(o["supportId"] != "Ground" for o in placements(row)), key)
            if key.startswith("STL"):
                self.assertEqual(row["design"], row["items"][0]["variant"], key)
            placed: dict[str, np.ndarray] = {}
            for item in placements(row):
                lift = 0.01 if item["supportId"] != "Ground" else 0.0
                faces = _world_tris(
                    mesh(item["variant"]), item["locationCm"], item["yawDeg"], lift
                )
                if lift:
                    rim = feet(item)
                    z_top = surface(placed[item["supportId"]], rim, 1.0)
                    with self.subTest(scene=key, item=item["id"]):
                        self.assertLessEqual(abs(z_top - rim[:, 2]).max(), 1.0)
                placed[item["id"]] = faces
            for a_id, b_id in itertools.combinations(placed, 2):
                with self.subTest(scene=key, pair=(a_id, b_id)):
                    self.assertFalse(_bvh_tris_intersect(placed[a_id], placed[b_id]))

    def test_grade_and_site_supports_and_avenue_clearance(self) -> None:
        """All ground, porch, plinth-wear, soffit contacts <=1.0cm; 0 cross-BVH hits; 660cm avenue clean."""
        self.assertEqual(
            set(self.z2_site_ids),
            set(HANGING_SITE_IDS) | set(GROUND_SITE_IDS) | set(EXTERIOR_WEAR_SITE_IDS),
        )
        rows = self.plan.rows
        self.assertIn("M15", rows["CONN_D3_029"]["motionIds"])

        # Wave 4 anti-repetition: all 9 ground site goods use distinct non-cone variants, and
        # BrokerCorner_TariffBoard is angled toward HUB_D3_01 relative to BLD_D3_007_Front.
        ground_variants = [rows[key]["variant"] for key in GROUND_SITE_IDS]
        self.assertEqual(
            len(set(ground_variants)),
            len(GROUND_SITE_IDS),
            f"Repeated curb/porch goods across Z2 storefronts: {ground_variants}",
        )
        self.assertNotIn("SM_Trade_Goods_17", ground_variants)
        front07_yaw = rows["BLD_D3_007_Front"]["yawDeg"]
        board07_yaw = rows["BrokerCorner_TariffBoard"]["yawDeg"]
        self.assertGreaterEqual(abs(((board07_yaw - front07_yaw + 180) % 360) - 180), 8.0)

        # 1. Ground grade checks (Street_D3 visible + collision + H16) for stalls, scenes, piers, flank/curb goods & street wear.
        rims: dict[str, np.ndarray] = {}
        for key in self.keys:
            for obj in placements(self.recipes[key]):
                if obj["supportId"] == "Ground":
                    rims[obj["id"]] = feet(obj)
        span = rows["CONN_D3_029"]
        span_verts = np.asarray(mesh(span["variant"]).render_verts_m) * 100.0
        for side in (-1, 1):
            post = span_verts[span_verts[:, 1] * side > 380.0]
            rims[f"CONN_D3_029_Pier_{side}"] = world(
                post[post[:, 2] < post[:, 2].min() + 0.15], span
            )
        for key in (*GROUND_SITE_IDS, *EXTERIOR_WEAR_SITE_IDS):
            if rows[key]["supportId"] == "Street_D3":
                rims[key] = feet(rows[key])

        all_pts = np.vstack(list(rims.values()))
        land = landscape(self.heights, all_pts)
        for kind, faces in triangles(mesh("SM_Street_D3_Connections")):
            dz = all_pts[:, 2] - np.maximum(land, surface(faces, all_pts, 150.0))
            offset = 0
            for key, rim in rims.items():
                with self.subTest(surface=kind, item=key):
                    self.assertLessEqual(
                        np.abs(dz[:, offset : offset + len(rim)]).max(), 1.0
                    )
                offset += len(rim)

        # 2. Hanging soffit bearing + BVH for lanterns (incl. Wave 5 open-storefront eave lanterns) and storefront signs.
        hanging_tris: dict[str, np.ndarray] = {}
        for key in HANGING_SITE_IDS:
            item = rows[key]
            parent = rows[item["supportId"]]
            if item["layer"] == "Fixture":
                self.assertIn("M04", item["motionIds"], key)
                self.assertIn("LanternEmissiveClamp", self.catalog[item["variant"]]["slots"], key)
            faces = world(next(triangles(mesh(parent["variant"])))[1], parent)
            faces_inv = faces[:, ::-1] * [1, 1, -1]
            verts = world(np.asarray(mesh(item["variant"]).render_verts_m) * 100.0, item)
            rim = verts[verts[:, 2] > verts[:, 2].max() - 0.15] * [1, 1, -1]
            with self.subTest(hanging=key):
                self.assertLessEqual(np.abs(rim[:, 2] - surface(faces_inv, rim, 5.0)).max(), 1.0)
                sup = _world_tris(mesh(parent["variant"]), parent["locationCm"], parent["yawDeg"])
                cld = _world_tris(mesh(item["variant"]), item["locationCm"], item["yawDeg"], -0.05)
                hanging_tris[key] = cld
                self.assertFalse(_bvh_tris_intersect(sup, cld))
                if item["supportId"].endswith("_Front"):
                    shell_id = item["supportId"][:-6]
                    shell = rows[shell_id]
                    sh_tris = _world_tris(mesh(shell["variant"]), shell["locationCm"], shell["yawDeg"])
                    self.assertFalse(_bvh_tris_intersect(sh_tris, cld))
        for a_id, b_id in itertools.combinations(hanging_tris, 2):
            if math.hypot(
                rows[a_id]["locationCm"][0] - rows[b_id]["locationCm"][0],
                rows[a_id]["locationCm"][1] - rows[b_id]["locationCm"][1],
            ) < 400.0:
                with self.subTest(hanging_pair=(a_id, b_id)):
                    self.assertFalse(_bvh_tris_intersect(hanging_tris[a_id], hanging_tris[b_id]))

        # 3. Porch plinth bearing + cross-entity BVH + 660 cm Customs Avenue cart-lane clearance (goods + plinth wear).
        ave_link = next(
            lnk for lnk in self.layout["Links"] if lnk["id"] == "LNK_D3_CustomsAvenue"
        )
        ave_pts = ave_link["pointsCm"]
        ave_half = float(ave_link["widthCm"]) / 2.0
        self.assertEqual(ave_half, 330.0)

        d3_outdoor = [
            (f"{rid}/{obj['id']}", obj)
            for rid, rec in self.recipes.items()
            for obj in placements(rec)
        ]
        tris_cache: dict[str, np.ndarray] = {}

        def cached(cache_key: str, pose: dict) -> np.ndarray:
            if cache_key not in tris_cache:
                tris_cache[cache_key] = _row_visible_tris(pose)
            return tris_cache[cache_key]

        for key in (*GROUND_SITE_IDS, *EXTERIOR_WEAR_SITE_IDS):
            item = rows[key]
            loc = item["locationCm"]
            span_cm = self.catalog[item["variant"]]["spanCm"]
            rad = math.hypot(span_cm[0], span_cm[1]) / 2.0
            lane_clear = _dist_to_polyline_2d(loc[0], loc[1], ave_pts) - rad
            with self.subTest(ground_site=key):
                self.assertGreaterEqual(
                    lane_clear,
                    ave_half,
                    f"{key} encroaches on 660cm Customs Avenue (clear={lane_clear:.1f}cm)",
                )
                if key in EXTERIOR_WEAR_SITE_IDS and item["supportId"] != "Street_D3":
                    # Swept central doorway threshold stays clear of exterior plinth wear.
                    self.assertGreaterEqual(
                        abs(float(item["offsetCm"][0])),
                        220.0,
                        f"{key} intrudes on swept central doorway threshold",
                    )
                if item["supportId"] != "Street_D3":
                    p_tris = cached(item["supportId"], rows[item["supportId"]])
                    rim = feet(item)
                    self.assertLessEqual(
                        np.abs(rim[:, 2] - surface(p_tris, rim, 60.0)).max(), 1.0
                    )
                lifted = dict(item, locationCm=[loc[0], loc[1], loc[2] + 1.5])
                itris = _row_visible_tris(lifted)
                for other_id, other in rows.items():
                    if other_id in (key, "Street_D3"):
                        continue
                    oloc = other["locationCm"]
                    if math.hypot(loc[0] - oloc[0], loc[1] - oloc[1]) > 1500.0:
                        continue
                    self.assertFalse(
                        _bvh_tris_intersect(itris, cached(other_id, other)),
                        f"{key} intersects Plan row {other_id}",
                    )
                for out_id, out_obj in d3_outdoor:
                    oloc = out_obj["locationCm"]
                    if math.hypot(loc[0] - oloc[0], loc[1] - oloc[1]) > 400.0:
                        continue
                    self.assertFalse(
                        _bvh_tris_intersect(itris, cached("out:" + out_id, out_obj)),
                        f"{key} intersects outdoor item {out_id}",
                    )

    def test_wave5_weathering_contrast_and_time_bound_lanterns(self) -> None:
        """Wave 5 (ARCH-014): 19-lot history weathering contrast, clean counters, 0 pale W02, time-bound lanterns."""
        rows = self.plan.rows
        wear_by_lot: dict[str, list[dict]] = {}
        for key in EXTERIOR_WEAR_SITE_IDS:
            row = rows[key]
            self.assertTrue(row["variant"].startswith("SM_Trace_Wear_"), key)
            self.assertFalse(row["shelteredInterior"], f"{key} exterior plinth wear must stay exposed (dry=False)")
            wear_by_lot.setdefault(row["ownerId"], []).append(row)

        # Every one of the 19 Z2 lots receives history-grounded exterior plinth/curb wear.
        self.assertEqual(set(wear_by_lot), EXPECTED_Z2_LOTS)

        # Building-history contrast: weathered south/harbor-exposed lots carry >=2 traces incl. salt/runoff/curb wear,
        # while refurbished/prosperous lots stay visibly cleaner with exactly 1 restrained outer-corner trace.
        for lid in Z2_WEATHERED_SOUTH_HARBOR_LOTS:
            self.assertGreaterEqual(len(wear_by_lot[lid]), 2, f"{lid}: weathered south/harbor lot needs >=2 traces")
        for lid in Z2_REFURBISHED_LOTS:
            self.assertEqual(len(wear_by_lot[lid]), 1, f"{lid}: refurbished lot must stay restrained (1 corner trace)")

        # South/harbor salt-spall crust (W11) appears strictly on south/harbor-exposed lots (0 blanket grime).
        for lid, wrows in wear_by_lot.items():
            if any(r["variant"] == "SM_Trace_Wear_11" for r in wrows):
                self.assertIn(lid, zone.Z2_SOUTH_EXPOSED_LOT_IDS, f"{lid}: W11 salt spall on non-south lot")

        # All 5 open storefronts carry dry, time-bound threshold eave lanterns bound to LanternEmissiveClamp + M04.
        self.assertEqual(len(zone.Z2_EAVE_LANTERN_IDS), 5)
        eave_owners = set()
        for key in zone.Z2_EAVE_LANTERN_IDS:
            row = rows[key]
            eave_owners.add(row["ownerId"])
            self.assertTrue(row["shelteredInterior"], key)
            self.assertEqual(row["layer"], "Fixture", key)
            self.assertIn("M04", row["motionIds"], key)
            self.assertIn("LanternEmissiveClamp", self.catalog[row["variant"]]["slots"], key)
        self.assertEqual(eave_owners, EXPECTED_OPEN_STOREFRONTS)

        # All 19 ground-floor trade rooms carry dark-walnut-matched contact wear with 0 pale W02/W16/W25,
        # 0 grime on front sample Counters, and tea-ring patina W18 in GuildChamber BLD_D3_011.
        room_specs = zone.build_room_specs(self.layout)
        z2_ground_spaces = [
            s for s in self.layout["Spaces"] if s["buildingId"] in EXPECTED_Z2_LOTS and s["floor"] == 0
        ]
        self.assertEqual(len(z2_ground_spaces), 19)
        for space in z2_ground_spaces:
            sid = space["id"]
            bid = space["buildingId"]
            items = room_specs[sid](space, self.lots[bid], self.catalog)
            wear_items = [o for o in items if o["variant"].startswith("SM_Trace_Wear_")]
            with self.subTest(space=sid):
                self.assertGreaterEqual(len(wear_items), 1, f"{sid}: missing interior contact wear")
                for w in wear_items:
                    self.assertNotIn(
                        w["variant"],
                        FORBIDDEN_PALE_WALNUT_WEAR_VARIANTS,
                        f"{sid}/{w['id']}: pale-pine {w['variant']} forbidden on dark walnut",
                    )
                    self.assertNotEqual(
                        w["supportId"],
                        "Counter",
                        f"{sid}/{w['id']}: sample Counter must stay clean (0 wear on Counter)",
                    )
                if bid == "BLD_D3_011":
                    self.assertIn("SM_Trace_Wear_18", {w["variant"] for w in wear_items})

    def test_four_distance_study_cameras_and_sightlines(self) -> None:
        """BLD_D3_007 0.5/1/2/3 m study cameras hit exact distances onto Counter with 0 UBX occlusion."""
        cameras = zone.get_cycles_cameras()
        lot07 = self.lots["BLD_D3_007"]
        sp07 = next(s for s in self.layout["Spaces"] if s["buildingId"] == "BLD_D3_007" and s["floor"] == 0)
        items07 = zone.build_room_specs(self.layout)[sp07["id"]](sp07, lot07, self.catalog)
        counter = next(obj for obj in items07 if obj["id"] == "Counter")
        counter_top_w = np.asarray(
            sj.transform_cm(
                (counter["offsetCm"][0], counter["offsetCm"][1], self.catalog[counter["variant"]]["spanCm"][2]),
                lot07["centerCm"],
                lot07["yawDeg"],
            ),
            dtype=float,
        )

        # Gather BLD_D3_007 shell + storefront UBX collision hulls in lot-local cm.
        kit_hulls = []
        for v, _ in mesh(lot07["design"]).collision_hulls.values():
            vc = np.asarray(v, dtype=float) * 100.0
            kit_hulls.append((vc.min(axis=0), vc.max(axis=0)))
        sf_sock = np.asarray(self.catalog[lot07["design"]]["sockets"]["Storefront"], dtype=float)
        for v, _ in mesh(lot07["storefrontFrame"]).collision_hulls.values():
            vc = np.asarray(v, dtype=float) * 100.0 + sf_sock
            kit_hulls.append((vc.min(axis=0), vc.max(axis=0)))

        for cam_name, expected_cm in Z2_STUDY_4_DISTANCES_CM.items():
            cam = cameras[cam_name]
            eye_w = np.asarray(cam["locationCm"], dtype=float)
            tgt_w = np.asarray(cam["targetCm"], dtype=float)
            dist_cm = float(np.linalg.norm(eye_w - tgt_w))
            with self.subTest(camera=cam_name):
                self.assertAlmostEqual(dist_cm, expected_cm, delta=1.0)
                self.assertLessEqual(
                    float(np.linalg.norm(tgt_w[:2] - counter_top_w[:2])),
                    25.0,
                    f"{cam_name} target deviates from BLD_D3_007 Counter top",
                )
                self.assertAlmostEqual(float(tgt_w[2]), float(counter_top_w[2]) + 6.0, delta=6.0)
                eye_loc = np.asarray(sj.local_cm(eye_w, lot07["centerCm"], lot07["yawDeg"]), dtype=float)
                tgt_loc = np.asarray(sj.local_cm(tgt_w, lot07["centerCm"], lot07["yawDeg"]), dtype=float)
                hits = [idx for idx, (lo, hi) in enumerate(kit_hulls) if _ray_hits_aabb(eye_loc, tgt_loc, lo, hi)]
                self.assertEqual(hits, [], f"{cam_name} sightline occluded by UBX hulls {hits}")

    def test_cycles_cameras_and_preview_evidence(self) -> None:
        """Camera contract matches 5-distance + Day/Dusk/Night weathering; <=2 CPU Cycles rounds if present."""
        cameras = zone.get_cycles_cameras()
        self.assertIn("Canopy", cameras)
        self.assertIn("Lantern", cameras)
        roles = {cam["role"] for cam in cameras.values()}
        self.assertTrue(
            {
                "approach",
                "reverse",
                "threshold",
                "detail_0_5m",
                "detail_1m",
                "detail_2m",
                "detail_3m",
                "detail_2_3m",
                "dusk_1830",
                "night_2300",
                "weathering_plinth",
                "weathering_weathered",
                "weathering_refurbished",
                "weathering_threshold",
                "protected_zero_drift",
            }
            <= roles
        )

        previews = ROOT / "Saved/Previews/ARCH-014"
        if not (previews / "round_1_before").is_dir():
            self.skipTest("Local Cycles previews are gitignored and not present in this checkout")

        round_dirs = sorted(p.name for p in previews.iterdir() if p.is_dir() and p.name.startswith("round_"))
        self.assertLessEqual(len(round_dirs), 2, f"Exceeded 2-round Cycles cap: {round_dirs}")
        self.assertEqual(round_dirs, ["round_1_before", "round_2_after"])

        manifests = {}
        for rname in round_dirs:
            mpath = previews / rname / "manifest.json"
            self.assertTrue(mpath.is_file(), f"Missing {mpath}")
            data = json.loads(mpath.read_text(encoding="utf-8"))
            self.assertEqual(data["device"], "CPU")
            self.assertEqual(data["threads"], 2)
            manifests[rname] = data
            modes_seen = set()
            for vname, meta in data["views"].items():
                modes_seen.add(meta["mode"])
                self.assertLessEqual(meta["clipped_highlight_ratio"], 0.25, f"{rname}/{vname} highlight blowout")
                png = previews / rname / meta["file"]
                self.assertTrue(png.is_file(), f"Missing {png}")
                raw = png.read_bytes()
                self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n", vname)
                w, h = struct.unpack(">II", raw[16:24])
                self.assertGreaterEqual(min(w, h), 512)
                self.assertEqual(hashlib.sha256(raw).hexdigest(), meta["sha256"], vname)
            self.assertEqual(modes_seen, {"day", "dusk", "night"})

        self.assertEqual(manifests["round_2_after"]["scene_errors"], {})
        r1_views = manifests["round_1_before"]["views"]
        r2_views = manifests["round_2_after"]["views"]
        for key in (
            "CustomsAve_West_Day",
            "CustomsAve_West_Dusk",
            "CustomsAve_West_Night",
            "BLD007_Approach_Day",
            "BLD007_Approach_Dusk",
            "BLD007_Approach_Night",
            "BLD007_PlinthCurb_100cm_Day",
            "BLD003_SouthFacade_Day",
            "BLD044_BrokerEast_Day",
            "BLD044_BrokerEast_Dusk",
            "SCN32_WestBank_Day",
            "SCN32_WestBank_Night",
        ):
            self.assertNotEqual(
                r1_views[key]["sha256"],
                r2_views[key]["sha256"],
                f"Expected matched weathering/lighting delta between Round 1 and Round 2 for {key}",
            )
        self.assertIn("C06_ProtectedCustomsYard_ZeroDrift_Day", r1_views)
        self.assertIn("C06_ProtectedCustomsYard_ZeroDrift_Day", r2_views)

        critique = (previews / "critique_log.md").read_text(encoding="utf-8")
        for token in ("Round 1", "Round 2", "Day", "Dusk", "Night", "D3-CAM-002", "D3-Z2-003", "D3-F-032", "D3-Z2-005"):
            self.assertIn(token, critique)


if __name__ == "__main__":
    unittest.main()
