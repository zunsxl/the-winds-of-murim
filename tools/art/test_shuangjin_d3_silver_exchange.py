"""T-TOOL-39. Z3_SilverExchange Wave 3/4 Craft & Micro-Detail reloaded-FBX contact, BVH, and evidence verification."""

from __future__ import annotations

from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
for folder in ("art", "city", "dcc", "ue_import"):
    path_str = str(ROOT / "tools" / folder)
    if path_str not in sys.path:
        sys.path.insert(0, path_str)

import build_shuangjin_interiors as rooms
import build_shuangjin_scenes as scenes
import shuangjin_common as sj
from import_shuangjin_assets import Plan
from lint_art import inspect_fbx_extended
from regions.shuangjin import d3
from regions.shuangjin.d3 import subzone_silver_exchange as z3
from test_shuangjin_d3_b import hull_bounds, supported_corners
from test_shuangjin_d5_a import _bvh_tris_intersect, _world_tris
from test_shuangjin_d5_foundation import h16_diagonals_cm, ray_top_z

PRESERVED_SHAS = {
    "SM_Landmark_PortGuildhall_Ext": "90eb691f2a595e63c23aec53b024dbfb19ad76b40891a18b600794e03d6dd1e0",
    "SM_Landmark_PortGuildhall_Int": "a645e68d11745d34a03f200bf2d09b0b76c653d8167a1acda89a59e67551ad65",
    "SM_Conn_Paifang_03": "ce5d12e83d4d06fea026d02f78cd5428807f7814086797c4c9d98cb8fc2cd1e4",
    "SM_Conn_MasonryRetain_03": "e1c134464d2acdd675654d55940af390b0394c386cd5b273b811cb851752d898",
    "SM_Landmark_CustomsHouse_Ext": "4e99e112a4835fcf4e0a1cb2da8814cbdbcfbe3be6be50af4ce285b03b1a52f8",
    "SM_Landmark_CustomsHouse_Int": "0576848959241fea7d4b0459ab400697341d10b9d14057d3536ede0eb139cab2",
}

Z3_MODULAR_LOTS = frozenset(
    {f"BLD_D3_{n:03d}" for n in list(range(21, 28)) + list(range(30, 37)) + [38, 42, 43, 45, 46, 56, 57, 58]}
)
Z3_CHANGED_SHOPS = ("BLD_D3_038", "BLD_D3_042", "BLD_D3_046", "BLD_D3_056", "BLD_D3_057", "BLD_D3_058")
Z3_STALLS = frozenset({f"STL_D3_{n:03d}" for n in list(range(2, 17, 2)) + [20, 21, 22, 23, 30, 31]})
Z3_SCENES = frozenset({f"SCN_D3_{n:02d}" for n in list(range(18, 24)) + [33, 34]})
BEDROOM_VARIANTS = frozenset(
    {
        "SM_Int_Furniture_03",
        "SM_Int_Furniture_15",
        "SM_Int_Furniture_21",
        "SM_Int_Furniture_45",
        "SM_Int_Decor_02",
    }
)
SEWING_BOBBIN_VARIANTS = frozenset({f"SM_Trace_Personal_{n:02d}" for n in range(3, 24, 4)})
MEDICINE_DOC_VARIANTS = frozenset({"SM_Trace_Document_06", "SM_Trace_Document_07"})
DRIED_FOOD_RACK_VARIANTS = frozenset({f"SM_Trade_Goods_{n:02d}" for n in range(49, 57)})


def _fit_d3_z3_safe(layout, catalog, heights):
    """Fit D3 stalls and scenes in compiler order while tolerating unmerged sibling Z2 SCN_D3_32."""
    lots = {r["id"]: r for r in layout["Lots"]}
    links = {r["id"]: r for r in layout["Links"]}
    conns = {r["id"]: r for r in layout["Connectives"]}
    hooks = d3.collect_stall_and_scene_specs(layout, heights)
    ctx = catalog, lots, links, conns, layout["DistrictById"], heights, hooks
    space = scenes.reservations(layout, catalog)
    rows = []
    for group in ("Stalls", "Scenes"):
        for seed in layout[group]:
            if layout["DistrictById"][seed["id"]] != 3:
                continue
            try:
                rows.append(scenes.resolve(seed, ctx, space))
            except ValueError:
                if seed["id"] in Z3_STALLS | Z3_SCENES:
                    raise
    scenes.back_stock(
        rows,
        links,
        space,
        catalog,
        heights,
        hooks,
        hooks["ground_bearings"],
        {key + "_Stock" for key in hooks["stalls"]},
    )
    return {r["id"]: r for r in rows}


class SilverExchangeCraft(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.heights = scenes.terrain()
        cls.lots = {r["id"]: r for r in cls.layout["Lots"]}
        cls.conns = {r["id"]: r for r in cls.layout["Connectives"]}
        cls.doors_by_bid = {
            d["buildingId"]: d for d in cls.layout["Doors"] if d["doorId"].endswith("_Door_01")
        }

        @lru_cache(None)
        def _fbx(variant: str):
            return inspect_fbx_extended(ROOT / cls.catalog[variant]["mesh"])

        @lru_cache(None)
        def _top_tris(variant: str):
            mesh = _fbx(variant)
            tris = np.asarray(mesh.render_verts_m)[np.asarray(mesh.render_polys)] * 100.0
            span_z = cls.catalog[variant]["spanCm"][2]
            return tris[(abs(tris[:, :, 2] - span_z) < 0.01).all(axis=1), :, :2]

        cls.fbx = staticmethod(_fbx)
        cls.top_tris = staticmethod(_top_tris)

        street = _fbx("SM_Street_D3_Connections")
        cls.street_tris = np.asarray(street.render_verts_m)[np.asarray(street.render_polys)] * 100.0
        cls.street_lo = cls.street_tris.min(axis=1)
        cls.street_hi = cls.street_tris.max(axis=1)

    def test_zone_census_disjointness_and_preserved_shells(self):
        room_specs = z3.build_room_specs(self.layout)
        z3_spaces = [s for s in self.layout["Spaces"] if s["buildingId"] in Z3_MODULAR_LOTS | {z3.GUILD}]
        self.assertEqual(set(room_specs), {s["id"] for s in z3_spaces})
        self.assertEqual(len(Z3_MODULAR_LOTS), 22)
        self.assertEqual(len(room_specs), 46)

        hooks = z3.build_stall_and_scene_specs(self.layout, self.heights)
        self.assertEqual(set(hooks["stalls"]), Z3_STALLS)
        self.assertEqual(set(hooks["scenes"]), Z3_SCENES)
        self.assertTrue(d3.PROTECTED_D3_IDS.isdisjoint(hooks["stalls"]))
        self.assertTrue(d3.FROZEN_D3_FBXS.isdisjoint(z3.OWNED_LANDMARKS + z3.OWNED_CONNECTIVES))

        # Rebuilt v0.2.14 LM_PortGuildhall Ext/Int and frozen HUB_D3_01 shells stay byte-identical.
        for stem, expected_sha in PRESERVED_SHAS.items():
            actual = hashlib.sha256((ROOT / self.catalog[stem]["mesh"]).read_bytes()).hexdigest()
            self.assertEqual(actual, expected_sha, stem)

        # Ground-floor purpose conversions and infill storefronts match v0.2.16 contract.
        by_space = {s["id"]: s for s in z3_spaces}
        expected_gf = {
            "BLD_D3_038_Sp_01": ("DockWorkroom", False),
            "BLD_D3_042_Sp_01": ("AdminOffice", True),
            "BLD_D3_046_Sp_01": ("AdminOffice", True),
            "BLD_D3_056_Sp_01": ("MerchantShop", True),
            "BLD_D3_057_Sp_01": ("Archive", False),
            "BLD_D3_058_Sp_01": ("AdminOffice", True),
        }
        for sid, (purpose, is_open) in expected_gf.items():
            self.assertEqual(by_space[sid]["purpose"], purpose, sid)
            self.assertEqual(by_space[sid]["hasOpenFrontCounter"], is_open, sid)

    def test_rooms_validation_changed_shop_craft_and_bvh(self):
        plan = Plan(self.layout, self.catalog)
        specs = z3.build_room_specs(self.layout)
        z3_spaces = [s for s in self.layout["Spaces"] if s["id"] in specs]
        occupied = {}
        guild_bounds = hull_bounds(self.fbx(z3.OWNED_LANDMARKS[0]), self.fbx(z3.OWNED_LANDMARKS[1]))
        changed_signatures = {}

        for space in z3_spaces:
            sid, bid = space["id"], space["buildingId"]
            lot = self.lots[bid]
            items = specs[sid](space, lot, self.catalog)
            rooms.validate(items, space, self.catalog, lot)

            if space["hasOpenFrontCounter"]:
                self.assertTrue({"Counter", "Shelves", "WorkBench", "TradeLamp"} <= {i["id"] for i in items}, sid)

            if lot["kind"] == "Modular" and space["floor"] == 0:
                hearth = space["purpose"] in ("Kitchen", "Dining", "Workshop", "TeaParlor")
                family = "HearthEmbers" if hearth else "InteriorLamp"
                count = 4 if hearth else 6
                has_fixture = any(
                    plan.floor_fixture(space, f"SM_Light_{family}_{1 + i:02d}", self.doors_by_bid.get(bid), items, 0)
                    is not None
                    for i in range(count)
                )
                self.assertTrue(has_fixture, f"{sid}: no clear floor_fixture bay for {family}")

            parents = {o["id"]: o for o in items}
            lo, hi = guild_bounds if bid == z3.GUILD else hull_bounds(self.fbx(lot["design"]))
            for obj in items:
                bounds = rooms.envelope(obj, self.catalog)
                box = np.add(bounds, space["anchorCm"] * 2)
                self.assertFalse(any(rooms.overlaps(box, prev) for prev in occupied.setdefault(bid, [])), sid)
                occupied[bid].append(box)
                hits = ((lo < box[3:] - 0.001) & (hi > box[:3] + 0.001)).all(axis=1)
                self.assertFalse(hits.any(), (sid, obj["id"]))
                if obj["supportId"] != "Ground":
                    parent = parents[obj["supportId"]]
                    self.assertTrue(
                        supported_corners(bounds, parent, self.top_tris(parent["variant"])),
                        (sid, obj["id"], parent["id"]),
                    )
                elif obj["id"] == "TradeLamp":
                    self.assertTrue(rooms.lamp_bears_on_soffit(self.fbx(lot["design"]), obj["offsetCm"]), sid)
                else:
                    for x in (box[0], box[3]):
                        for y in (box[1], box[4]):
                            inside = ((lo[:, :2] - 0.001 <= (x, y)) & (hi[:, :2] + 0.001 >= (x, y))).all(axis=1)
                            self.assertTrue((inside & (abs(hi[:, 2] - box[2]) < 0.01)).any(), (sid, obj["id"], x, y))

            if bid in Z3_CHANGED_SHOPS and space["floor"] == 0:
                variants = {o["variant"] for o in items}
                self.assertTrue(BEDROOM_VARIANTS.isdisjoint(variants), f"{sid}: residual Bedroom prop {variants & BEDROOM_VARIANTS}")
                self.assertGreaterEqual(len(items), 15, f"{sid}: sparse changed ground-floor shop")
                # Must occupy both front (y < 0) and rear (y > 80) zones so floorboards never read bare.
                ground_ys = [o["offsetCm"][1] for o in items if o["supportId"] == "Ground" and o["id"] != "TradeLamp"]
                self.assertTrue(any(y < 0 for y in ground_ys) and any(y > 80 for y in ground_ys), sid)
                changed_signatures[bid] = frozenset(variants)

                # Zero sewing bobbins, pale-pine W02 wear stickers, or medicine-labeled documents in Z3 trade shops.
                self.assertTrue(SEWING_BOBBIN_VARIANTS.isdisjoint(variants), f"{sid}: sewing bobbin {variants & SEWING_BOBBIN_VARIANTS}")
                self.assertNotIn("SM_Trace_Wear_02", variants, f"{sid}: pale-pine W02 sticker on dark walnut")
                self.assertTrue(MEDICINE_DOC_VARIANTS.isdisjoint(variants), f"{sid}: medicine-labeled doc {variants & MEDICINE_DOC_VARIANTS}")

                # Every cabinet, console, and chest against any perimeter wall (front, rear, east, west) must face inward (D3-C-007 & D3-C-008).
                _, front, _, w_half, back, _ = [v - space["anchorCm"][i % 3] for i, v in enumerate(space["clearBoxCm"])]
                for obj in items:
                    if obj["supportId"] == "Ground" and obj["variant"].startswith("SM_Int_Furniture_"):
                        idx = int(obj["variant"][-2:]) - 1
                        style, form = divmod(idx, 6)
                        if form in (2, 3, 4) and not (form == 4 and style == 4):
                            fx, fy, _ = sj.transform_cm((0, -1, 0), (0, 0, 0), obj["yawDeg"])
                            ox, oy, _ = obj["offsetCm"]
                            if oy < front + 120:
                                self.assertGreaterEqual(fy, -0.01, f"{sid} {obj['id']} faces front wall (yaw={obj['yawDeg']})")
                            if oy > back - 120:
                                self.assertLessEqual(fy, 0.01, f"{sid} {obj['id']} faces rear wall (yaw={obj['yawDeg']})")
                            if ox > w_half - 120:
                                self.assertLessEqual(fx, 0.01, f"{sid} {obj['id']} faces east wall (yaw={obj['yawDeg']})")
                            if ox < -w_half + 120:
                                self.assertGreaterEqual(fx, -0.01, f"{sid} {obj['id']} faces west wall (yaw={obj['yawDeg']})")

                # Full reloaded-FBX BVH check: 0 clashes vs shell & 0 non-parent pairwise clashes (including ShelfLamp).
                center = sj.transform_cm(space["anchorCm"], lot["centerCm"], lot["yawDeg"])
                yaw = (lot["yawDeg"] + space["yawDeg"] + 180) % 360 - 180
                shell_tris = _world_tris(self.fbx(lot["design"]), lot["centerCm"], lot["yawDeg"])
                placed = []
                for obj in items:
                    wloc = sj.transform_cm(obj["offsetCm"], center, yaw)
                    wyaw = yaw + obj["yawDeg"]
                    lift = -0.05 if obj["id"] == "TradeLamp" else 0.05
                    item_tris = _world_tris(self.fbx(obj["variant"]), wloc, wyaw, lift)
                    self.assertFalse(_bvh_tris_intersect(item_tris, shell_tris), (sid, obj["id"], "shell"))
                    for pid, psup, ptris in placed:
                        if obj["supportId"] == pid or psup == obj["id"]:
                            continue
                        self.assertFalse(_bvh_tris_intersect(item_tris, ptris), (sid, obj["id"], pid))
                    placed.append((obj["id"], obj["supportId"], item_tris))
                    if space["hasOpenFrontCounter"] and obj["id"] == "Shelves":
                        lamp_var = f"SM_Light_InteriorLamp_{1 + int(bid[-3:]) % 6:02d}"
                        lamp_loc = sj.transform_cm((37, 0, self.catalog[obj["variant"]]["spanCm"][2]), wloc, wyaw)
                        lamp_tris = _world_tris(self.fbx(lamp_var), lamp_loc, wyaw, 0.05)
                        self.assertFalse(_bvh_tris_intersect(lamp_tris, shell_tris), (sid, "ShelfLamp", "shell"))

        # Every changed Z3 shop has a distinct trade furniture/prop signature and brief-faithful hero props.
        self.assertEqual(len(set(changed_signatures.values())), len(Z3_CHANGED_SHOPS))
        self.assertTrue({"SM_Trace_Textile_04", "SM_Trace_Textile_08", "SM_Int_Furniture_28", "SM_Int_Furniture_33"} <= changed_signatures["BLD_D3_038"])
        self.assertTrue({"SM_Int_Decor_28", "SM_Int_Furniture_30", "SM_Int_Furniture_27"} <= changed_signatures["BLD_D3_056"])
        self.assertTrue({"SM_Int_Decor_23", "SM_Int_Decor_22", "SM_Int_Decor_45", "SM_Int_Furniture_40"} <= changed_signatures["BLD_D3_057"])
        self.assertTrue({"SM_Int_Furniture_34", "SM_Int_Decor_29", "SM_Trace_Textile_04"} <= changed_signatures["BLD_D3_058"])

    def test_conn104_dry_bullion_pavilion_contact_and_bvh(self):
        plan = Plan(self.layout, self.catalog)
        plan.add(3, "Street_D3", "D3", "SM_Street_D3_Connections", (0, 0, 0), 0)
        c104 = self.conns["CONN_D3_104"]
        plan.add(3, c104["id"], c104["id"], c104["design"], c104["centerCm"], c104["yawDeg"],
                 support="Street_D3", layer="Connective")
        z3.build_site_items(plan)

        bullion = {k: r for k, r in plan.rows.items() if k.startswith("BullionArcade_")}
        required = {
            "BullionArcade_Table",
            "BullionArcade_Scale",
            "BullionArcade_Touchstone",
            "BullionArcade_DeedScroll",
            "BullionArcade_WeightTray",
            "BullionArcade_CharterRoll",
            "BullionArcade_CashStringsA",
            "BullionArcade_CashStringsB",
            "BullionArcade_DeskWear",
            "BullionArcade_Stool",
            "BullionArcade_Strongbox",
            "BullionArcade_StrongboxLedger",
            "BullionArcade_StrongboxSeal",
            "BullionArcade_SampleHamper",
            "BullionArcade_LedgerTray",
            "BullionArcade_CashRolls",
            "BullionArcade_CourierWrap",
            "BullionArcade_BenchLedger",
            "BullionArcade_NorthLantern",
            "BullionArcade_SouthLantern",
        }
        self.assertTrue(required <= bullion.keys())
        self.assertEqual(bullion["BullionArcade_Scale"]["variant"], "SM_Int_Decor_28")
        self.assertEqual(bullion["BullionArcade_Touchstone"]["variant"], "SM_Int_Decor_23")
        self.assertEqual(bullion["BullionArcade_DeedScroll"]["variant"], "SM_Trace_Document_19")
        self.assertEqual(bullion["BullionArcade_CharterRoll"]["variant"], "SM_Trace_Document_22")
        self.assertEqual(bullion["BullionArcade_WeightTray"]["variant"], "SM_Trace_Personal_18")
        self.assertEqual(bullion["BullionArcade_CashStringsA"]["variant"], "SM_Trace_Personal_16")
        self.assertEqual(bullion["BullionArcade_CashStringsB"]["variant"], "SM_Trace_Personal_09")
        self.assertEqual(bullion["BullionArcade_DeskWear"]["variant"], "SM_Trace_Wear_04")
        self.assertEqual(bullion["BullionArcade_Strongbox"]["variant"], "SM_Trade_Freight_18")
        self.assertEqual(bullion["BullionArcade_SampleHamper"]["variant"], "SM_Trade_Goods_17")
        bullion_variants = {r["variant"] for r in bullion.values()}
        self.assertTrue(SEWING_BOBBIN_VARIANTS.isdisjoint(bullion_variants))
        self.assertTrue(MEDICINE_DOC_VARIANTS.isdisjoint(bullion_variants))
        self.assertNotIn("SM_Trace_Wear_02", bullion_variants)

        # Tabletop height matches Z3_SilverExchange study target [3400, -23200, 685] within <= 1.0 cm.
        tbl = bullion["BullionArcade_Table"]
        top_z = tbl["locationCm"][2] + self.catalog[tbl["variant"]]["spanCm"][2]
        self.assertLessEqual(abs(tbl["locationCm"][0] - 3400.0), 1.0)
        self.assertLessEqual(abs(tbl["locationCm"][1] - (-23200.0)), 1.0)
        self.assertLessEqual(abs(top_z - 685.0), 1.0)

        # Iron-banded strongbox & wicker hamper sit beside north column shoe (local Y < -150); south bay stays clear.
        self.assertLess(bullion["BullionArcade_Strongbox"]["offsetCm"][1], -150.0)
        self.assertLess(bullion["BullionArcade_SampleHamper"]["offsetCm"][1], -150.0)
        for row in bullion.values():
            if row["supportId"] == "Street_D3":
                self.assertLess(row["offsetCm"][1], 70.0, f"{row['id']} obstructs south walking bay")

        m11 = self.fbx("SM_Conn_MarketArcade_11")
        t_m11 = _world_tris(m11, c104["centerCm"], c104["yawDeg"])
        m11_tris = np.asarray(m11.render_verts_m)[np.asarray(m11.render_polys)] * 100.0
        m11_lo, m11_hi = m11_tris.min(axis=1), m11_tris.max(axis=1)

        placed = []
        for row in bullion.values():
            self.assertTrue(row["shelteredInterior"], row["id"])
            var, sup, loc, yaw = row["variant"], row["supportId"], row["locationCm"], row["yawDeg"]
            if row["layer"] == "Fixture":
                self.assertIn("M04", row["motionIds"], row["id"])
                self.assertTrue(rooms.lamp_bears_on_soffit(m11, row["offsetCm"]), row["id"])
                tris = _world_tris(self.fbx(var), loc, yaw, -0.05)
                self.assertFalse(_bvh_tris_intersect(tris, t_m11), row["id"])
            elif sup == "Street_D3":
                pave = ray_top_z(self.street_tris, self.street_lo, self.street_hi, loc[0], loc[1], loc[2] + 60)
                self.assertIsNotNone(pave, row["id"])
                self.assertLessEqual(abs(loc[2] - pave), 1.0, row["id"])
                tris = _world_tris(self.fbx(var), loc, yaw, 0.05)
                self.assertFalse(_bvh_tris_intersect(tris, t_m11), row["id"])
            elif sup == "CONN_D3_104":
                ox, oy, oz = row["offsetCm"]
                bearing = ray_top_z(m11_tris, m11_lo, m11_hi, ox, oy, oz + 1.0)
                self.assertIsNotNone(bearing, row["id"])
                self.assertLessEqual(abs(oz - bearing), 1.0, row["id"])
                tris = _world_tris(self.fbx(var), loc, yaw, 0.05)
                self.assertFalse(_bvh_tris_intersect(tris, t_m11), row["id"])
            else:
                par = plan.rows[sup]
                pm = self.fbx(par["variant"])
                ptris = np.asarray(pm.render_verts_m)[np.asarray(pm.render_polys)] * 100.0
                ox, oy, oz = row["offsetCm"]
                bearing = ray_top_z(ptris, ptris.min(axis=1), ptris.max(axis=1), ox, oy, oz + 1.0)
                self.assertIsNotNone(bearing, row["id"])
                self.assertLessEqual(abs(oz - bearing), 1.0, row["id"])
                tris = _world_tris(self.fbx(var), loc, yaw, 0.05)
            for pid, psup, ptris in placed:
                if sup == pid or psup == row["id"]:
                    continue
                self.assertFalse(_bvh_tris_intersect(tris, ptris), (row["id"], pid))
            placed.append((row["id"], sup, tris))

    def test_relocated_conn103_balanced_lanterns_and_clearance(self):
        c103 = self.conns["CONN_D3_103"]
        c015 = self.conns["CONN_D3_015"]
        b31 = self.lots["BLD_D3_031"]
        self.assertEqual(c103["centerCm"], [4200, -25100, 630])
        self.assertGreaterEqual(math.dist(c103["centerCm"][:2], c015["centerCm"][:2]), 2070.0)
        self.assertGreaterEqual(math.dist(c103["centerCm"][:2], b31["centerCm"][:2]), 450.0)

        plan = Plan(self.layout, self.catalog)
        plan.add(3, c103["id"], c103["id"], c103["design"], c103["centerCm"], c103["yawDeg"])
        z3.build_site_items(plan)
        gate_lamps = [r for k, r in plan.rows.items() if k.startswith("ExchangeGate_")]
        self.assertEqual(len(gate_lamps), 4)

        p07 = self.fbx("SM_Conn_Paifang_07")
        t_p07 = _world_tris(p07, c103["centerCm"], c103["yawDeg"])
        # Symmetric +/-X and +/-Y mounting on both faces.
        self.assertEqual(
            {(r["offsetCm"][0], r["offsetCm"][1]) for r in gate_lamps},
            {(-149, 91), (149, 91), (149, -91), (-149, -91)},
        )
        lamp_tris = []
        for lamp in gate_lamps:
            self.assertIn("M04", lamp["motionIds"], lamp["id"])
            self.assertTrue(rooms.lamp_bears_on_soffit(p07, lamp["offsetCm"]), lamp["id"])
            bottom_z = lamp["offsetCm"][2] - self.catalog[lamp["variant"]]["spanCm"][2]
            self.assertGreaterEqual(bottom_z, 420.0, lamp["id"])
            lt = _world_tris(self.fbx(lamp["variant"]), lamp["locationCm"], lamp["yawDeg"], -0.05)
            self.assertFalse(_bvh_tris_intersect(lt, t_p07), lamp["id"])
            for prev_id, prev_t in lamp_tris:
                self.assertFalse(_bvh_tris_intersect(lt, prev_t), (lamp["id"], prev_id))
            lamp_tris.append((lamp["id"], lt))

    def test_stalls_scenes_contact_bvh_and_open_plaza_center(self):
        hooks = z3.build_stall_and_scene_specs(self.layout, self.heights)
        fitted = _fit_d3_z3_safe(self.layout, self.catalog, self.heights)

        # Differentiated new Guild East Cross & Promenade stalls/scenes (non-cloned, non-bare work surfaces,
        # zero dried-pepper food racks or sewing bobbins on Silver Exchange counters, de-mirrored SCN_D3_34 vs SCN_D3_21).
        self.assertNotEqual(hooks["stalls"]["STL_D3_031"]["back_stock"], hooks["stalls"]["STL_D3_023"]["back_stock"])
        self.assertNotEqual(hooks["scenes"]["SCN_D3_33"]["recipe"].split()[1:], hooks["scenes"]["SCN_D3_18"]["recipe"].split()[1:])
        self.assertIn("F18", hooks["scenes"]["SCN_D3_34"]["recipe"].split())
        self.assertNotIn("F20", hooks["scenes"]["SCN_D3_34"]["recipe"].split())
        self.assertGreaterEqual(len(fitted["STL_D3_030"]["items"]), 6)
        self.assertGreaterEqual(len(fitted["SCN_D3_33"]["items"]), 7)
        self.assertGreaterEqual(len(fitted["SCN_D3_34"]["items"]), 8)
        for key in sorted(Z3_STALLS | Z3_SCENES):
            row_variants = {o["variant"] for g in ("items", "backStock") for o in fitted[key].get(g, [])}
            self.assertTrue(SEWING_BOBBIN_VARIANTS.isdisjoint(row_variants), f"{key}: sewing bobbin {row_variants & SEWING_BOBBIN_VARIANTS}")
            self.assertTrue(DRIED_FOOD_RACK_VARIANTS.isdisjoint(row_variants), f"{key}: food rack {row_variants & DRIED_FOOD_RACK_VARIANTS}")

        # HUB_D3_02 ceremonial plaza center before LM_PortGuildhall stays open and swept.
        plaza_center = (1650.0, -24150.0, 2250.0, -23650.0)
        for key in sorted(Z3_STALLS | Z3_SCENES):
            row = fitted[key]
            self.assertGreaterEqual(row["walkLaneClearCm"], 200, key)
            if key in Z3_STALLS:
                self.assertEqual(row["items"][0]["variant"], row["design"], key)
                self.assertTrue(row.get("backStock") or len(row["items"]) >= 4, key)
            for grp in ("items", "backStock"):
                articles = {}
                placed = []
                for obj in row.get(grp, []):
                    x, y, z = obj.get("locationCm") or sj.transform_cm(
                        obj["offsetCm"], row["centerCm"], row["yawDeg"]
                    )
                    ang = obj["yawDeg"] + (row["yawDeg"] if grp == "items" else row["workYawDeg"])
                    self.assertFalse(
                        plaza_center[0] <= x <= plaza_center[2] and plaza_center[1] <= y <= plaza_center[3],
                        f"{obj['id']} intrudes into open HUB_D3_02 ceremonial plaza center ({x:.0f}, {y:.0f})",
                    )
                    if obj["supportId"] == "Ground":
                        pave = ray_top_z(self.street_tris, self.street_lo, self.street_hi, x, y, z + 60)
                        levels = list(h16_diagonals_cm(self.heights, x, y))
                        if pave is not None:
                            levels.append(pave)
                        self.assertLessEqual(min(abs(z - lvl) for lvl in levels), 1.0, obj["id"])
                    else:
                        self.assertAlmostEqual(z, articles[obj["supportId"]], places=2, msg=obj["id"])
                    articles[obj["id"]] = z + self.catalog[obj["variant"]]["spanCm"][2]
                    tris = _world_tris(self.fbx(obj["variant"]), (x, y, z), ang, 0.05)
                    for pid, psup, ptris in placed:
                        if obj["supportId"] == pid or psup == obj["id"]:
                            continue
                        self.assertFalse(_bvh_tris_intersect(tris, ptris), (key, obj["id"], pid))
                    placed.append((obj["id"], obj["supportId"], tris))

    def test_guildhall_forecourt_seal_and_tree_court_bearings(self):
        plan = Plan(self.layout, self.catalog)
        plan.add(3, "Street_D3", "D3", "SM_Street_D3_Connections", (0, 0, 0), 0)
        for stem in z3.OWNED_LANDMARKS:
            plan.add(3, stem, z3.GUILD, stem, self.lots[z3.GUILD]["centerCm"], 0)
        for cid in ("CONN_D3_047", "CONN_D3_051", "CONN_D3_103"):
            c = self.conns[cid]
            plan.add(3, c["id"], c["id"], c["design"], c["centerCm"], c["yawDeg"], support="Street_D3")
        for bid in ("BLD_D3_042", "BLD_D3_046", "BLD_D3_056", "BLD_D3_058"):
            lot = self.lots[bid]
            plan.add(3, bid, bid, lot["design"], lot["centerCm"], lot["yawDeg"])
            sf = lot["storefrontFrame"]
            plan.add(3, bid + "_Front", bid, sf, lot["centerCm"], lot["yawDeg"],
                     self.catalog[lot["design"]]["sockets"]["Storefront"], support=bid, layer="Storefront")
        z3.build_site_items(plan)

        # Wave 4 forecourt & seal micro-detail items exist with zero sewing bobbins.
        self.assertEqual(plan.rows["GuildCourt_Seal"]["variant"], "SM_Trace_Personal_09")
        for req in ("GuildCourt_CharterRoll", "GuildCourt_DispatchLedger", "GuildCourt_DispatchWrap", "GuildSeal_SealCase"):
            self.assertIn(req, plan.rows, req)

        # Tree court curb sits within <= 1.0 cm of H16 diagonals.
        pit = plan.rows["CONN_D3_047"]
        px, py, pz = pit["locationCm"]
        for dx in (-140, 0, 140):
            for dy in (-140, 0, 140):
                for h in h16_diagonals_cm(self.heights, px + dx, py + dy):
                    self.assertLessEqual(abs(pz - h), 1.0)

        # GuildCourt, GuildHall, and GuildSeal props bear <= 1.0 cm on their support surfaces with 0 pairwise BVH clashes.
        surfaces = {}
        for group_prefix in ("GuildCourt_", "GuildHall_", "GuildSeal_"):
            placed = []
            for row in plan.rows.values():
                if not row["id"].startswith(group_prefix):
                    continue
                if row["layer"] == "Fixture":
                    frame = plan.rows[row["supportId"]]
                    self.assertIn("M04", row["motionIds"], row["id"])
                    self.assertTrue(rooms.lamp_bears_on_soffit(self.fbx(frame["variant"]), row["offsetCm"]), row["id"])
                    continue
                sup_var = plan.rows[row["supportId"]]["variant"]
                if sup_var not in surfaces:
                    m = self.fbx(sup_var)
                    t = np.asarray(m.render_verts_m)[np.asarray(m.render_polys)] * 100.0
                    surfaces[sup_var] = (t, t.min(axis=1), t.max(axis=1))
                ox, oy, oz = row["offsetCm"]
                bearing = ray_top_z(*surfaces[sup_var], ox, oy, oz + 1.0)
                self.assertIsNotNone(bearing, row["id"])
                self.assertLessEqual(abs(oz - bearing), 1.0, row["id"])
                tris = _world_tris(self.fbx(row["variant"]), row["locationCm"], row["yawDeg"], 0.05)
                for pid, psup, ptris in placed:
                    if row["supportId"] == pid or psup == row["id"]:
                        continue
                    self.assertFalse(_bvh_tris_intersect(tris, ptris), (row["id"], pid))
                placed.append((row["id"], row["supportId"], tris))

        # East Cross & Promenade open-storefront eave plaques and warm lanterns bear cleanly on soffit with 0 BVH clashes.
        for prefix, front_id, bid, exp_sign in (
            ("BrokerEast", "BLD_D3_042_Front", "BLD_D3_042", "SM_Trade_Sign_12"),
            ("BrokerPromenade", "BLD_D3_046_Front", "BLD_D3_046", "SM_Trade_Sign_12"),
            ("AssayHouse", "BLD_D3_056_Front", "BLD_D3_056", "SM_Trade_Sign_17"),
            ("SilkBroker", "BLD_D3_058_Front", "BLD_D3_058", "SM_Trade_Sign_07"),
        ):
            self.assertEqual(plan.rows[prefix + "_Sign"]["variant"], exp_sign)
            fr = plan.rows[front_id]
            sh = plan.rows[bid]
            fm = self.fbx(fr["variant"])
            ft = _world_tris(fm, fr["locationCm"], fr["yawDeg"])
            st = _world_tris(self.fbx(sh["variant"]), sh["locationCm"], sh["yawDeg"])
            pair = []
            for k in (prefix + "_Sign", prefix + "_EaveLamp"):
                row = plan.rows[k]
                self.assertTrue(row["shelteredInterior"], k)
                self.assertTrue(rooms.lamp_bears_on_soffit(fm, row["offsetCm"]), k)
                t = _world_tris(self.fbx(row["variant"]), row["locationCm"], row["yawDeg"], -0.05)
                self.assertFalse(_bvh_tris_intersect(t, ft), (k, front_id))
                self.assertFalse(_bvh_tris_intersect(t, st), (k, bid))
                for pk, pt in pair:
                    self.assertFalse(_bvh_tris_intersect(t, pt), (k, pk))
                pair.append((k, t))

    def test_cameras_and_local_two_round_cycles_evidence(self):
        cams = z3.get_cycles_cameras()
        for key in (
            "D3_C4_SubZone_B",
            "EntranceCourt",
            "ReceptionHall",
            "CouncilChamber",
            "AdminOffices",
            "C07_Probe203_PaifangResolved",
            "C08_SilverExchange_GuildhallForecourt",
            "C09_GuildEastCross_GapClosed",
            "GuildEastCross_Northbound",
            "ENV_SilverExchange_Arcade",
            "Study_CONN104_050cm",
            "Study_CONN104_100cm",
            "Study_CONN104_200cm",
            "Study_CONN104_300cm",
            "Study_CONN104_050cm_Oblique",
            "Study_CONN104_Strongbox_100cm",
        ):
            self.assertIn(key, cams, key)

        previews = ROOT / "Saved/Previews/ARCH-011"
        if not previews.is_dir():
            self.skipTest("Local Cycles preview plates are gitignored and absent in fresh checkouts")
        rounds = sorted(p for p in previews.iterdir() if p.is_dir() and p.name.startswith("round_"))
        self.assertLessEqual(len(rounds), 2, f"Exceeded 2-round offline render cap: {[p.name for p in rounds]}")
        self.assertEqual([p.name for p in rounds], ["round_1_before", "round_2_after"])

        m1 = json.loads((previews / "round_1_before/manifest.json").read_text(encoding="utf-8"))
        m2 = json.loads((previews / "round_2_after/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual((m2["device"], m2["threads"]), ("CPU", 2))

        required_views = [
            "Study_CONN104_050cm",
            "Study_CONN104_100cm",
            "Study_CONN104_200cm",
            "Study_CONN104_300cm",
            "Study_CONN104_050cm_Oblique",
            "Study_CONN104_Strongbox_100cm",
            "ENV_SilverExchange_Arcade",
            "ENV_SilverExchange_Arcade_Night",
            "C08_SilverExchange_GuildhallForecourt",
            "GuildCourt_Bench_150cm",
            "GuildCourt_Dispatch_150cm",
            "GuildSeal_Detail_150cm",
            "C07_Probe203_PaifangResolved",
            "C09_GuildEastCross_GapClosed",
            "GuildEastCross_Northbound",
            "EastCross_AssayNotary_200cm",
            "BLD_D3_042_FrontShelves_150cm",
            "BLD_D3_058_FrontShelves_150cm",
        ]
        for bid in Z3_CHANGED_SHOPS:
            required_views.append(f"{bid}_Inside")

        changed_hashes = 0
        for cam in required_views:
            self.assertIn(cam, m2["views"], cam)
            png_path = previews / "round_2_after" / m2["views"][cam]["file"]
            raw = png_path.read_bytes()
            self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n", cam)
            w, h = struct.unpack(">II", raw[16:24])
            self.assertGreaterEqual(min(w, h), 540, cam)
            self.assertEqual(hashlib.sha256(raw).hexdigest(), m2["views"][cam]["sha256"], cam)
            if cam in m1["views"] and m1["views"][cam]["sha256"] != m2["views"][cam]["sha256"]:
                changed_hashes += 1
        self.assertGreaterEqual(changed_hashes, 18)

        critique = (previews / "critique_log.md").read_text(encoding="utf-8")
        self.assertIn("Round 1", critique)
        self.assertIn("Round 2", critique)


if __name__ == "__main__":
    unittest.main(verbosity=2)
