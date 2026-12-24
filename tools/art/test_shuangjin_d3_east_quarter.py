"""T-TOOL-40. Reload Z4_EastGuildQuarter rooms, stalls, scenes, micro-detail, and Wave 5 weathering in project Python."""
from __future__ import annotations

import hashlib
import itertools
import json
import math
from functools import lru_cache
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

import build_shuangjin_interiors as interiors
import build_shuangjin_scenes as scenes
import shuangjin_common as sj
from import_shuangjin_assets import Plan
from lint_art import arrangement_signature, inspect_fbx_extended
from regions.shuangjin import d3
from regions.shuangjin.d3 import subzone_east_quarter as zone
from test_shuangjin_d3_b import hull_bounds, supported_corners
from test_shuangjin_d5_a import _bvh_tris_intersect, _world_tris
from test_shuangjin_sites import feet, landscape, surface, triangles

FROZEN_D3 = {
    "SM_Conn_Paifang_03": "ce5d12e83d4d06fea026d02f78cd5428807f7814086797c4c9d98cb8fc2cd1e4",
    "SM_Conn_MasonryRetain_03": "e1c134464d2acdd675654d55940af390b0394c386cd5b273b811cb851752d898",
    "SM_Landmark_CustomsHouse_Ext": "4e99e112a4835fcf4e0a1cb2da8814cbdbcfbe3be6be50af4ce285b03b1a52f8",
    "SM_Landmark_CustomsHouse_Int": "0576848959241fea7d4b0459ab400697341d10b9d14057d3536ede0eb139cab2",
}
PROTECTED_ODD_DIGEST = "ca5e30b06c5910f11ff65c3120607f39a1db71a6283ca54d5a744e8bece80efa"

Z4_LOTS = ("BLD_D3_018", "BLD_D3_019", "BLD_D3_020", "BLD_D3_047", "BLD_D3_048", "BLD_D3_049")
Z4_STALLS = ("STL_D3_024", "STL_D3_025", "STL_D3_026", "STL_D3_032")
Z4_SCENES = ("SCN_D3_24", "SCN_D3_25", "SCN_D3_26", "SCN_D3_27", "SCN_D3_35", "SCN_D3_36")
Z4_RETAINING = ("CONN_D3_107", "CONN_D3_108", "CONN_D3_112")
BANNED_TRADE_BEDS = frozenset({
    "SM_Int_Furniture_03",
    "SM_Int_Furniture_07",
    "SM_Int_Furniture_15",
    "SM_Int_Furniture_21",
    "SM_Int_Furniture_45",
    "SM_Int_Decor_13",
})
# Wave 4 Micro-Detail honesty guards (D3-Z4-002):
# - No wrapped herb-packet trays masquerading as carved soapstone seals or touchstones.
# - No lidded porcelain bowls masquerading as open cinnabar wax dishes.
# - No cloth/straw/tea bolts masquerading as terrace drain repair tiles.
BANNED_HERB_TRAYS = frozenset({
    "SM_Trace_Medicine_03",
    "SM_Trace_Medicine_07",
    "SM_Trace_Medicine_11",
    "SM_Trace_Medicine_15",
    "SM_Trace_Medicine_19",
})
BANNED_LIDDED_WAX = frozenset({"SM_Trace_Ceramic_15", "SM_Trace_Ceramic_31"})
BANNED_CLOTH_AS_TILES = frozenset({
    "SM_Trade_Goods_06",
    "SM_Trade_Goods_12",
    "SM_Trade_Goods_18",
    "SM_Trade_Goods_24",
    "SM_Trade_Goods_30",
})
AUTHENTIC_TERRACE_REPAIR_STOCK = frozenset({
    "SM_Trade_Goods_34",
    "SM_Trade_Goods_36",
    "SM_Trade_Goods_40",
    "SM_Trade_Goods_42",
    "SM_Trade_Goods_46",
    "SM_Trade_Goods_48",
})
# Wave 5 Weathering guards (ARCH-016):
# - No pale raw-wood ink chips (tile 1: W02/W16/W25), white-plaster streaks (tile 11: W12/W20),
#   or tea-rings-on-floors (W18) inside dark-timber Z4 rooms.
# - No outdoor damp moss/silt wear (W10/W24) inside dry sheltered interiors or dry storefront bays.
BANNED_INTERIOR_MISMATCH_WEAR = frozenset({
    "SM_Trace_Wear_02",
    "SM_Trace_Wear_12",
    "SM_Trace_Wear_16",
    "SM_Trace_Wear_18",
    "SM_Trace_Wear_20",
    "SM_Trace_Wear_25",
})
OUTDOOR_DAMP_MOSS_WEAR = frozenset({"SM_Trace_Wear_10", "SM_Trace_Wear_24"})
SWEPT_ENTRY_STONE_WEAR = frozenset({"SM_Trace_Wear_09", "SM_Trace_Wear_22"})


def _resolve_d3_outdoor(layout, catalog, heights):
    """Compile D3 stalls & scenes in reservation order, tolerating unowned upstream pitches."""
    lots_d, links_d, conns_d = ({r["id"]: r for r in layout[k]} for k in ("Lots", "Links", "Connectives"))
    hooks = d3.collect_stall_and_scene_specs(layout, heights)
    context = catalog, lots_d, links_d, conns_d, layout["DistrictById"], heights, hooks
    space = scenes.reservations(layout, catalog)
    rows = []
    z4_keys = set(Z4_STALLS) | set(Z4_SCENES)
    for group in ("Stalls", "Scenes"):
        for seed in layout[group]:
            if layout["DistrictById"][seed["id"]] != 3:
                continue
            try:
                rows.append(scenes.resolve(seed, context, space))
            except ValueError:
                if seed["id"] in z4_keys or seed["id"] in d3.PROTECTED_D3_IDS:
                    raise
    bearing_overrides, overridden_ids = scenes.extract_hook_bearing_overrides(hooks)
    scenes.back_stock(rows, links_d, space, catalog, heights, hooks, bearing_overrides, overridden_ids)
    return {r["id"]: r for r in rows}


def _outdoor_placements(row):
    for obj in row["items"]:
        loc = sj.transform_cm(obj["offsetCm"], row["centerCm"], row["yawDeg"])
        yield dict(obj, locationCm=loc, yawDeg=row["yawDeg"] + obj["yawDeg"])
    for obj in row.get("backStock", []):
        yield dict(obj, yawDeg=row["workYawDeg"] + obj["yawDeg"])


class EastGuildQuarter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.heights = scenes.terrain()
        cls.lots = {r["id"]: r for r in cls.layout["Lots"]}
        cls.conns = {r["id"]: r for r in cls.layout["Connectives"]}
        cls.street_ext = inspect_fbx_extended(ROOT / cls.catalog["SM_Street_D3_Connections"]["mesh"])
        cls.street_faces = dict(triangles(cls.street_ext))
        cls.fitted = _resolve_d3_outdoor(cls.layout, cls.catalog, cls.heights)
        cls.specs = zone.build_stall_and_scene_specs(cls.layout, cls.heights)

        cls.plan = Plan(cls.layout, cls.catalog)
        cls.plan.add(3, "Street_D3", "D3", "SM_Street_D3_Connections", (0, 0, 0), 0)
        for lot in cls.layout["Lots"]:
            if not lot["districtId"].startswith("D3_") or lot["kind"] != "Modular":
                continue
            bid = lot["id"]
            cls.plan.add(3, bid, bid, lot["design"], lot["centerCm"], lot["yawDeg"])
            if lot["storefrontFrame"]:
                cls.plan.add(
                    3,
                    bid + "_Front",
                    bid,
                    lot["storefrontFrame"],
                    lot["centerCm"],
                    lot["yawDeg"],
                    cls.catalog[lot["design"]]["sockets"]["Storefront"],
                    support=bid,
                    layer="Storefront",
                )
        for c in cls.layout["Connectives"]:
            if cls.layout["DistrictById"][c["id"]] != 3:
                continue
            cls.plan.add(3, c["id"], c["id"], c["design"], c["centerCm"], c["yawDeg"])
        cls.base_plan_keys = set(cls.plan.rows)
        zone.build_site_items(cls.plan)

    @classmethod
    @lru_cache(maxsize=None)
    def _mesh(cls, variant: str):
        return inspect_fbx_extended(ROOT / cls.catalog[variant]["mesh"])

    def _ground_error_cm(self, item_row) -> float:
        rim = feet(item_row)
        land = landscape(self.heights, rim)
        errs = []
        for faces in self.street_faces.values():
            ground = np.maximum(land, surface(faces, rim, 150))
            errs.append(float(np.abs(rim[:, 2] - ground).max()))
        return max(errs)

    def test_ownership_disjoint_and_frozen_zero_drift(self):
        self.assertEqual(zone.SUBZONE_ID, "east_quarter")
        self.assertEqual(zone.OWNED_CONNECTIVES, ())
        self.assertEqual(zone.OWNED_LANDMARKS, ())
        self.assertEqual(set(self.specs["stalls"]), set(Z4_STALLS))
        self.assertEqual(set(self.specs["scenes"]), set(Z4_SCENES))
        room_specs = zone.build_room_specs(self.layout)
        z4_spaces = [s for s in self.layout["Spaces"] if s["buildingId"] in set(Z4_LOTS)]
        self.assertEqual(len(z4_spaces), 13)
        rim_lots = {f"BLD_D3_{n:03}" for n in range(59, 64)}
        rim_spaces = [s for s in self.layout["Spaces"] if s["buildingId"] in rim_lots]
        self.assertEqual(len(rim_spaces), 8)
        self.assertEqual(set(room_specs), {s["id"] for s in z4_spaces + rim_spaces})

        # Protected HUB_D3_01 odd stalls and frozen CustomsHouse/Paifang FBXs stay byte-identical.
        self.assertTrue(d3.PROTECTED_D3_IDS.isdisjoint(self.specs["stalls"]))
        self.assertTrue(d3.PROTECTED_D3_IDS.isdisjoint(self.specs["ground_bearings"]))
        self.assertEqual(set(FROZEN_D3), set(d3.FROZEN_D3_FBXS))
        for stem, expected_sha in FROZEN_D3.items():
            actual = hashlib.sha256((ROOT / self.catalog[stem]["mesh"]).read_bytes()).hexdigest()
            self.assertEqual(actual, expected_sha, stem)
        odds = [self.fitted[f"STL_D3_{n:03}"] for n in range(1, 16, 2)]
        odd_digest = hashlib.sha256(json.dumps(odds, sort_keys=True).encode()).hexdigest()
        self.assertEqual(odd_digest, PROTECTED_ODD_DIGEST)

    def test_interiors_authentic_trade_microdetail_and_fbx_probes(self):
        @lru_cache(maxsize=None)
        def shell_data(design: str):
            ext = self._mesh(design)
            return ext, hull_bounds(ext)

        @lru_cache(maxsize=None)
        def top_tris(variant: str):
            stock = self.catalog[variant]
            ext = self._mesh(variant)
            tris = np.asarray(ext.render_verts_m)[np.asarray(ext.render_polys)] * 100.0
            return tris[(abs(tris[:, :, 2] - stock["spanCm"][2]) < 0.001).all(axis=1), :, :2]

        doors_by_bld = {}
        for door in self.layout["Doors"]:
            if door["buildingId"] in set(Z4_LOTS):
                doors_by_bld.setdefault(door["buildingId"], []).append(door)

        room_specs = zone.build_room_specs(self.layout)
        fixture_plan = Plan(self.layout, self.catalog)
        signatures = {}
        angled_micro_props = 0

        for bid in Z4_LOTS:
            lot = self.lots[bid]
            shell_ext, (lo, hi) = shell_data(lot["design"])
            door_boxes = []
            for door in doors_by_bld.get(bid, []):
                x, y, z = sj.local_cm(door["locationCm"], lot["centerCm"], lot["yawDeg"])
                rule = self.layout["DoorsIndex"]["variants"][door["variant"]]
                half = rule["clearWidthCm"] / 2.0
                reach = half * 2.0 if door["variant"] == "SingleHinged" else half
                slide = rule["slideDistanceCm"]
                w = half + slide + 7.0 if slide else half + reach * 0.27 + 46.0
                d = 52.0 if slide else reach + 46.0
                door_boxes.append((x - w, y - d, z, x + w, y + d, z + 320.0))
            gf_door = next((d for d in doors_by_bld.get(bid, []) if d["doorId"].endswith("_Door_01")), None)

            occupied = []
            for space in [s for s in self.layout["Spaces"] if s["buildingId"] == bid]:
                sid = space["id"]
                items = room_specs[sid](space, lot, self.catalog)
                interiors.validate(items, space, self.catalog, lot)
                parents = {obj["id"]: obj for obj in items}
                variants = {obj["variant"] for obj in items}
                # Wave 5 Weathering honesty: zero pale/plaster-mismatched or damp outdoor moss wear indoors.
                self.assertTrue(BANNED_INTERIOR_MISMATCH_WEAR.isdisjoint(variants), f"{sid}: mismatched wear tile")
                self.assertTrue(OUTDOOR_DAMP_MOSS_WEAR.isdisjoint(variants), f"{sid}: outdoor damp moss inside dry room")

                if space["floor"] == 0:
                    # Zero generic domestic/bedroom/meal props AND zero herb-packet cubes / lidded wax bowls.
                    self.assertTrue(BANNED_TRADE_BEDS.isdisjoint(variants), f"{sid}: domestic prop in trade room")
                    self.assertTrue(BANNED_HERB_TRAYS.isdisjoint(variants), f"{sid}: herb-packet cubes in trade room")
                    self.assertTrue(BANNED_LIDDED_WAX.isdisjoint(variants), f"{sid}: lidded bowl as wax dish")
                    self.assertFalse(any(v.startswith("SM_Trace_Meal_") for v in variants), f"{sid}: meal in trade room")
                    # Verify Wave 4 micro-detail authentic per-lot focal props.
                    if bid == "BLD_D3_018":
                        self.assertTrue(
                            {"SM_Int_Decor_28", "SM_Int_Decor_23", "SM_Trace_Document_07",
                             "SM_Trace_Personal_09", "SM_Trace_Ceramic_17"} <= variants
                        )
                    elif bid == "BLD_D3_019":
                        self.assertTrue(
                            {"SM_Trace_Document_22", "SM_Trace_Document_18", "SM_Trace_Medicine_01",
                             "SM_Trace_Personal_05", "SM_Trace_Ceramic_17", "SM_Trace_Ceramic_22",
                             "SM_Int_Furniture_40", "SM_Trace_Wear_04"} <= variants
                        )
                    elif bid == "BLD_D3_020":
                        self.assertTrue(
                            {"SM_Trace_Document_14", "SM_Trace_Document_22", "SM_Trace_Medicine_04",
                             "SM_Trace_Personal_21", "SM_Trace_Ceramic_24", "SM_Trace_Ceramic_17",
                             "SM_Int_Furniture_22"} <= variants
                        )
                    elif bid == "BLD_D3_047":
                        self.assertTrue(
                            {"SM_Int_Furniture_37", "SM_Int_Decor_01", "SM_Trace_Medicine_01",
                             "SM_Trace_Ceramic_17", "SM_Trace_Personal_14", "SM_Trace_Document_16",
                             "SM_Trace_Document_04", "SM_Int_Furniture_40", "SM_Trace_Wear_28",
                             "SM_Trace_Wear_21"} <= variants
                        )
                    elif bid == "BLD_D3_048":
                        self.assertTrue(space["hasOpenFrontCounter"], f"{sid}: expected open storefront")
                        self.assertTrue({"Counter", "Shelves", "WorkBench", "TradeLamp"} <= parents.keys())
                        self.assertEqual(parents["SampleJar"]["supportId"], "Ground", "SampleJar must not block CargoScale")
                        self.assertTrue(
                            {"SM_Int_Decor_29", "SM_Int_Decor_28", "SM_Int_Decor_23",
                             "SM_Trace_Document_11", "SM_Trace_Document_04", "SM_Trace_Ceramic_17",
                             "SM_Trace_Wear_08", "SM_Trace_Wear_28", "SM_Trace_Wear_07"} <= variants
                        )
                    elif bid == "BLD_D3_049":
                        self.assertTrue(space["hasOpenFrontCounter"], f"{sid}: expected open storefront")
                        self.assertTrue({"Counter", "Shelves", "WorkBench", "TradeLamp"} <= parents.keys())
                        # Z4_EastGuildQuarter hero 0.5-3 m study + Wave 5 desk-groove weathering:
                        # CounterWaxGroove (W04) on Counter, dark rubbed ChestWear (W28) on DispatchChest,
                        # and dark hardwood FloorWear (W14) keeping the >= 200 cm central aisle swept.
                        self.assertTrue(
                            {"SM_Trace_Document_22", "SM_Trace_Document_18", "SM_Trace_Medicine_01",
                             "SM_Trace_Ceramic_17", "SM_Trace_Ceramic_22", "SM_Trace_Textile_04",
                             "SM_Trace_Personal_11", "SM_Int_Decor_45", "SM_Int_Registry_09",
                             "SM_Int_Furniture_40", "SM_Trace_Wear_04", "SM_Trace_Wear_28",
                             "SM_Trace_Wear_14"} <= variants
                        )
                        # A 95 cm deep F39 cannot leave 2 m beside the finished stair rail.
                        # The replacement keeps both the lock and the packet on a working top.
                        self.assertEqual(parents["DispatchChest"]["variant"], "SM_Int_Registry_09")
                        for name in ("LatchLockbox", "CourierBundle", "ChestWear", "ArchiveSatchel"):
                            self.assertEqual(parents[name]["supportId"], "DispatchChest")
                        self.assertEqual(parents["CounterWaxGroove"]["supportId"], "Counter")
                        self.assertEqual(parents["CounterWaxGroove"]["variant"], "SM_Trace_Wear_04")
                        self.assertNotEqual(parents["ContractA"]["yawDeg"] % 90, 0)
                        self.assertNotEqual(parents["ContractB"]["yawDeg"] % 90, 0)
                        self.assertNotEqual(parents["ContractA"]["yawDeg"], parents["ContractB"]["yawDeg"])
                    # Enforce >= 200 cm clear central pedestrian aisle (X in [-100, +100]) on ground floors.
                    for obj in items:
                        if obj["id"] == "TradeLamp" or obj["variant"].startswith("SM_Trace_Wear_"):
                            continue
                        eb = interiors.envelope(obj, self.catalog)
                        self.assertTrue(
                            eb[0] >= 100.0 or eb[3] <= -100.0,
                            f"{sid} {obj['id']}: encroaches on >=200 cm central aisle ({eb[0]:.1f}..{eb[3]:.1f})",
                        )
                    # Ground-floor room must leave a clear bay for import_shuangjin_assets.Plan.floor_fixture.
                    hearth = space["purpose"] in ("Kitchen", "Dining", "Workshop", "TeaParlor")
                    fam = "HearthEmbers" if hearth else "InteriorLamp"
                    cnt = 4 if hearth else 6
                    self.assertTrue(
                        any(fixture_plan.floor_fixture(space, f"SM_Light_{fam}_{i + 1:02}", gf_door, items, 0) is not None
                            for i in range(cnt)),
                        f"{sid}: no clear floor_fixture bay for {fam}",
                    )

                tris_map = {}
                for obj in items:
                    bounds = interiors.envelope(obj, self.catalog)
                    box = np.add(bounds, space["anchorCm"] * 2)
                    with self.subTest(space=sid, item=obj["id"]):
                        self.assertFalse(any(interiors.overlaps(box, other) for other in occupied))
                        occupied.append(box)
                        self.assertFalse(any(interiors.overlaps(box, db) for db in door_boxes))
                        hits = ((lo < box[3:] - 0.001) & (hi > box[:3] + 0.001)).all(axis=1)
                        self.assertFalse(hits.any())
                        if obj["supportId"] != "Ground":
                            parent = parents[obj["supportId"]]
                            t_top = top_tris(parent["variant"])
                            self.assertTrue(supported_corners(bounds, parent, t_top))
                            # Also validate actual rotated mesh corners bear cleanly on the parent surface.
                            rot_v = _world_tris(self._mesh(obj["variant"]), obj["offsetCm"], obj["yawDeg"], 0.0).reshape(-1, 3)
                            rot_b = (
                                float(rot_v[:, 0].min()), float(rot_v[:, 1].min()), float(rot_v[:, 2].min()),
                                float(rot_v[:, 0].max()), float(rot_v[:, 1].max()), float(rot_v[:, 2].max()),
                            )
                            self.assertTrue(supported_corners(rot_b, parent, t_top), f"{sid} {obj['id']} rotated overhang")
                            if obj["yawDeg"] % 90 != 0:
                                angled_micro_props += 1
                        elif obj["id"] == "TradeLamp":
                            self.assertTrue(interiors.lamp_bears_on_soffit(shell_ext, obj["offsetCm"]))
                        else:
                            for x in box[[0, 3]]:
                                for y in box[[1, 4]]:
                                    inside = ((lo[:, :2] - 0.001 <= (x, y)) & (hi[:, :2] + 0.001 >= (x, y))).all(axis=1)
                                    self.assertTrue((inside & (abs(hi[:, 2] - box[2]) < 0.01)).any())
                    if not obj["variant"].startswith("SM_Trace_Wear_"):
                        lift = 0.05 if obj["supportId"] != "Ground" else 0.0
                        tris_map[obj["id"]] = _world_tris(self._mesh(obj["variant"]), obj["offsetCm"], obj["yawDeg"], lift)

                for a, b in itertools.combinations(tris_map, 2):
                    with self.subTest(space=sid, bvh=(a, b)):
                        self.assertFalse(_bvh_tris_intersect(tris_map[a], tris_map[b]))

                signatures.setdefault(bid, []).append((space["floor"], arrangement_signature(items, self.catalog)))

        # Reject rigid all-0-degree tabletop layouts across Z4 interiors.
        self.assertGreaterEqual(angled_micro_props, 30)
        # Zero duplicate building arrangements across all 6 Z4 lots.
        for a, b in itertools.combinations(Z4_LOTS, 2):
            self.assertNotEqual(sorted(signatures[a]), sorted(signatures[b]), (a, b))

    def test_stalls_scenes_contact_bvh_and_clear_lanes(self):
        # Distinct recipes across all Z4 stalls & scenes (no copy-pasted stock/props).
        tasks = [self.fitted[k]["task"] for k in (*Z4_STALLS, *Z4_SCENES)]
        self.assertEqual(len(tasks), len(set(tasks)))
        self.assertNotEqual(
            self.specs["stalls"]["STL_D3_026"].get("back_stock"),
            self.specs["stalls"]["STL_D3_032"].get("back_stock"),
        )
        # SCN_D3_35 must sit adjacent to BLD_D3_047 CustomsAnnex (within 8 m of center), not displaced down-lane.
        b47_xy = self.lots["BLD_D3_047"]["centerCm"][:2]
        scn35_xy = self.fitted["SCN_D3_35"]["workAnchorCm"][:2]
        self.assertLessEqual(math.dist(b47_xy, scn35_xy), 800.0)

        nearby_world = {}
        for bid in Z4_LOTS:
            lot = self.lots[bid]
            nearby_world[bid] = _world_tris(self._mesh(lot["design"]), lot["centerCm"], lot["yawDeg"])
        for cid in ("CONN_D3_106", *Z4_RETAINING):
            c = self.conns[cid]
            nearby_world[cid] = _world_tris(self._mesh(c["design"]), c["centerCm"], c["yawDeg"])

        angled_count = 0
        for key in (*Z4_STALLS, *Z4_SCENES):
            row = self.fitted[key]
            self.assertGreaterEqual(row["walkLaneClearCm"], 200, key)
            if key in Z4_STALLS:
                self.assertEqual(row["items"][0]["variant"], row["design"], key)
                self.assertTrue(row.get("backStock"), f"{key}: missing backStock")
            placed = {}
            for item in _outdoor_placements(row):
                lift = 0.02 if item["supportId"] != "Ground" else 0.0
                faces = _world_tris(self._mesh(item["variant"]), item["locationCm"], item["yawDeg"], lift)
                with self.subTest(pitch=key, item=item["id"]):
                    if item["supportId"] == "Ground":
                        self.assertLessEqual(self._ground_error_cm(item), 1.0)
                    else:
                        rim = feet(item)
                        top_z = surface(placed[item["supportId"]], rim, 1.5)
                        self.assertLessEqual(float(np.abs(top_z - rim[:, 2]).max()), 1.0)
                        if (item["yawDeg"] - row["workYawDeg"]) % 90 != 0:
                            angled_count += 1
                    for arch_id, arch_tris in nearby_world.items():
                        c_xy = (
                            self.lots[arch_id]["centerCm"][:2]
                            if arch_id in self.lots
                            else self.conns[arch_id]["centerCm"][:2]
                        )
                        if math.dist(item["locationCm"][:2], c_xy) < 1200.0:
                            self.assertFalse(_bvh_tris_intersect(faces, arch_tris), (item["id"], arch_id))
                placed[item["id"]] = faces
            for a, b in itertools.combinations(placed, 2):
                with self.subTest(pitch=key, bvh=(a, b)):
                    self.assertFalse(_bvh_tris_intersect(placed[a], placed[b]))
        self.assertGreaterEqual(angled_count, 16)

    def test_terrace_drainage_repair_tiles_and_storefront_site_items(self):
        added = {k: v for k, v in self.plan.rows.items() if k not in self.base_plan_keys}
        self.assertGreaterEqual(len(added), 28)

        # Every retaining wall (CONN_D3_107, 108, 112) must have catch-basin, bucket, authentic
        # terracotta/bamboo/cedar repair tiles, AND channeled hillside curb-gutter moisture runoff
        # (W10/W24) strictly confined to drainage edges (0 blanket grime).
        for suffix in ("107", "108", "112"):
            prefix = f"EastTerrace{suffix}_"
            group = {k: v for k, v in added.items() if k.startswith(prefix)}
            self.assertTrue(any("CatchBasin" in k for k in group), f"Missing CatchBasin for CONN_D3_{suffix}")
            self.assertTrue(any("RepairTiles" in k for k in group), f"Missing RepairTiles for CONN_D3_{suffix}")
            self.assertTrue(any("DrainBucket" in k for k in group), f"Missing DrainBucket for CONN_D3_{suffix}")
            runoff = [v for v in group.values() if v["variant"] in OUTDOOR_DAMP_MOSS_WEAR]
            self.assertGreaterEqual(len(runoff), 2, f"{prefix}: missing hillside gutter runoff wear")
            self.assertTrue(all(not v["shelteredInterior"] for v in runoff), f"{prefix}: runoff must be exterior")
            group_variants = {v["variant"] for v in group.values()}
            self.assertTrue(BANNED_CLOTH_AS_TILES.isdisjoint(group_variants), f"{prefix}: cloth roll used as repair tile")
            self.assertTrue(
                bool(group_variants & AUTHENTIC_TERRACE_REPAIR_STOCK),
                f"{prefix}: missing terracotta/bamboo/cedar repair tile stock",
            )
            self.assertNotIn("SM_Trade_Freight_06", group_variants, f"{prefix}: generic closed crate")

        # Keep EastTerrace107 central >= 200 cm clear walkway free of gutter props/wear (|local X| >= 100).
        for k, v in added.items():
            if k.startswith("EastTerrace107_"):
                self.assertGreaterEqual(abs(v["offsetCm"][0]), 100.0, f"{k}: encroaches on central walkway")

        # All 6 Z4 thresholds must carry swept entry stone wear (W09/W22); recessed dry storefront
        # bays must stay dry with zero damp moss wear; curb-gutter moss stays localized (0 blanket grime).
        for key_name in (
            "Assay018Apron_SweptEntry",
            "Notary019Apron_SweptEntry",
            "Notary020Apron_SweptEntry",
            "AnnexApron_SweptEntry",
            "BrokerEastApron_SweptEntry",
            "NotaryApron_SweptEntry",
        ):
            self.assertIn(key_name, added, f"Missing swept entry stone wear: {key_name}")
            self.assertIn(added[key_name]["variant"], SWEPT_ENTRY_STONE_WEAR, key_name)
            self.assertFalse(added[key_name]["shelteredInterior"], key_name)
        for key_name in ("AnnexApron_GutterMoss", "BrokerEastApron_GutterMoss", "NotaryApron_GutterMoss"):
            self.assertIn(key_name, added, f"Missing localized curb-gutter moss contrast: {key_name}")
            self.assertIn(added[key_name]["variant"], OUTDOOR_DAMP_MOSS_WEAR, key_name)
        for k, v in added.items():
            if v["shelteredInterior"]:
                self.assertNotIn(v["variant"], OUTDOOR_DAMP_MOSS_WEAR, f"{k}: damp wear inside dry bay")
        total_wear_sites = sum(1 for v in added.values() if v["variant"].startswith("SM_Trace_Wear_"))
        self.assertLessEqual(total_wear_sites, 24, "Blanket exterior wear cap exceeded")

        for prefix in ("AnnexApron_", "BrokerEastApron_", "BrokerFront_", "NotaryApron_", "NotaryFront_"):
            self.assertTrue(any(k.startswith(prefix) for k in added), f"Missing {prefix} site items")
        self.assertEqual(added["NotaryApron_CedarSlats"]["variant"], "SM_Trade_Goods_36")
        self.assertEqual(added["NotaryFront_CharterPlaque"]["variant"], "SM_Trade_Sign_12")
        self.assertLessEqual(added["NotaryFront_CharterPlaque"]["offsetCm"][1], 4.0)
        self.assertEqual(added["NotaryFront_IntakeWax"]["variant"], "SM_Trace_Ceramic_17")
        self.assertEqual(added["NotaryFront_IntakeCharter"]["variant"], "SM_Trace_Document_04")

        # Verify BLD_D3_049 (SM_Kit_D3_03) preserves its Wave 2 darker UV-shifted replacement front roof tiles.
        ext03 = self._mesh("SM_Kit_D3_03")
        v03 = np.asarray(ext03.render_verts_m, dtype=float) * 100.0
        p03 = np.asarray(ext03.render_polys)
        m03 = np.asarray(ext03.poly_material_indices)
        uv03 = np.asarray(ext03.uv0_per_corner, dtype=float).reshape(-1, 3, 2)
        t_idx = ext03.material_names.index("RoofTileWrap")
        t_mask = m03 == t_idx
        t_tris = v03[p03[t_mask]]
        t_uv = uv03[t_mask]
        dark_front_patch = (t_tris[:, :, 1].mean(axis=1) < -100.0) & (t_uv[:, :, 0].mean(axis=1) > 0.5)
        self.assertGreaterEqual(int(dark_front_patch.sum()), 400, "SM_Kit_D3_03 missing darker front roof repair tiles")

        # Balanced night lantern placement across Z4: every site lantern uses time-bound LanternEmissiveClamp
        # and stays >= 250 cm clear of all other Z4 street/storefront lanterns (0 clustering/blowout).
        z4_lanterns = []
        for k, v in added.items():
            if v["variant"].startswith("SM_Light_StreetLantern_"):
                self.assertIn("LanternEmissiveClamp", self.catalog[v["variant"]]["slots"], k)
                z4_lanterns.append((k, v["locationCm"]))
        for bid in Z4_LOTS:
            lot = self.lots[bid]
            half = -lot["footprintCm"][0][1]
            inner = 210 if lot["storefrontFrame"] else 165
            bay = inner + (lot["footprintCm"][1][0] - 17 - inner) / 2.0
            loc = sj.transform_cm((bay, -half - 26, 326), lot["centerCm"], lot["yawDeg"])
            z4_lanterns.append((f"{bid}_Lantern", loc))
        self.assertEqual(len(z4_lanterns), 8)
        for (ka, la), (kb, lb) in itertools.combinations(z4_lanterns, 2):
            self.assertGreaterEqual(math.dist(la[:2], lb[:2]), 250.0, f"Lantern clustering: {ka} vs {kb}")

        arch_rows = {k: self.plan.rows[k] for k in self.base_plan_keys if k != "Street_D3"}
        arch_tris = {
            k: _world_tris(self._mesh(r["variant"]), r["locationCm"], r["yawDeg"])
            for k, r in arch_rows.items()
        }

        # Verify <= 1.0 cm ground contact (for Street_D3 items), <= 0.25 cm soffit bearing (for hanging items),
        # and <= 1.0 cm parent-surface contact (for serving-ledge items), plus 0 BVH clashes.
        # Plan.add requires supports to precede their children. Check the
        # actual surfaces first, then separate each touching pair by 0.5 mm
        # for the intersection test, including items on the sliding tray.
        bearings = dict(arch_tris)
        site_tris = {}
        lifts = {}
        for key, row in added.items():
            pivot = self.catalog[row["variant"]].get("pivot")
            support = row["supportId"]
            lift = 0.0
            with self.subTest(site=key):
                if row["supportId"] == "Street_D3":
                    self.assertLessEqual(self._ground_error_cm(row), 1.0)
                    lift = 0.0
                elif pivot == "Suspension":
                    p_tris = bearings[support]
                    loc = row["locationCm"]
                    plane = p_tris[(np.abs(p_tris[:, :, 2] - loc[2]) < 0.25).all(axis=1), :, :2]
                    edges = np.roll(plane, -1, axis=1) - plane
                    delta = np.array(loc[:2]) - plane
                    cross = edges[:, :, 0] * delta[:, :, 1] - edges[:, :, 1] * delta[:, :, 0]
                    self.assertTrue((cross <= 0.05).all(axis=1).any(), f"{key}: missing soffit bearing at {loc}")
                    lift = -0.05
                else:
                    rim = feet(row)
                    top_z = surface(bearings[support], rim, 1.5)
                    self.assertLessEqual(float(np.abs(top_z - rim[:, 2]).max()), 1.0)
                    lift = 0.05
            bearings[key] = _world_tris(self._mesh(row["variant"]), row["locationCm"], row["yawDeg"])
            lifts[key] = lifts.get(support, 0.0) + lift
            site_tris[key] = bearings[key] + [0, 0, lifts[key]]

        for a, b in itertools.combinations(site_tris, 2):
            if math.dist(added[a]["locationCm"][:2], added[b]["locationCm"][:2]) < 400.0:
                with self.subTest(site_bvh=(a, b)):
                    self.assertFalse(_bvh_tris_intersect(site_tris[a], site_tris[b]))

        outdoor_rows = [
            it for key in (*Z4_STALLS, *Z4_SCENES) for it in _outdoor_placements(self.fitted[key])
        ]
        outdoor_tris = {
            it["id"]: (it["locationCm"], _world_tris(self._mesh(it["variant"]), it["locationCm"], it["yawDeg"]))
            for it in outdoor_rows
        }

        for key, tris in site_tris.items():
            loc = added[key]["locationCm"]
            for ak, atris in arch_tris.items():
                if math.dist(loc[:2], arch_rows[ak]["locationCm"][:2]) < 1200.0:
                    with self.subTest(site=key, arch=ak):
                        self.assertFalse(_bvh_tris_intersect(tris, atris))
            for ok, (oloc, otris) in outdoor_tris.items():
                if math.dist(loc[:2], oloc[:2]) < 400.0:
                    with self.subTest(site=key, outdoor=ok):
                        self.assertFalse(_bvh_tris_intersect(tris, otris))

    def test_review_cameras_and_cycles_render_budget(self):
        cams = zone.get_cycles_cameras()
        required = {
            "C10_EastGuildRetainingTerrace",
            "EastGuildQuarterLane_Eastbound",
            "EastGuildQuarterLane_Westbound",
            "NorthGuildRimWalk_Northbound",
            "EasternCivicLane_Southbound",
            "Terrace_CONN112_Drainage",
            "Terrace_CONN112_Tiles_1m",
            "Terrace_CONN107_SCN36",
            "Terrace_CONN108_NorthRim",
            "BLD047_AnnexExterior_SCN35",
            "BLD047_AnnexDesk_1m",
            "BLD048_BrokerCounter_1m",
            "BLD049_FrontShutter_3m",
            "BLD049_RoofAndUpper_6m",
            "STL032_NotaryStall",
            "BLD049_Study_05m",
            "BLD049_Study_1m",
            "BLD049_Study_2m",
            "BLD049_Study_3m",
            *(f"{bid}_Entrance" for bid in Z4_LOTS),
            *(f"{bid}_Inside" for bid in Z4_LOTS),
        }
        self.assertTrue(required <= cams.keys(), sorted(required - cams.keys()))

        # Verify exact 4-distance spacing (0.5 / 1 / 2 / 3 m) on BLD_D3_049 study target.
        for label, expected_cm in (("05m", 50.0), ("1m", 100.0), ("2m", 200.0), ("3m", 300.0)):
            c = cams[f"BLD049_Study_{label}"]
            dist_cm = math.dist(c["locationCm"], c["targetCm"])
            self.assertAlmostEqual(dist_cm, expected_cm, delta=1.0, msg=label)

        d3_lots = [r for r in self.layout["Lots"] if r["districtId"].startswith("D3_")]
        for cname, cam in cams.items():
            if cam["role"] in ("inside", "detail_1m") or cname.startswith("BLD049_Study_"):
                if cname != "Terrace_CONN112_Tiles_1m":
                    continue
            ex, ey, _ = cam["locationCm"]
            for lot in d3_lots:
                dx, dy = ex - lot["centerCm"][0], ey - lot["centerCm"][1]
                rad = math.radians(-lot["yawDeg"])
                lx = dx * math.cos(rad) - dy * math.sin(rad)
                ly = dx * math.sin(rad) + dy * math.cos(rad)
                (x0, y0), (x1, y1) = lot["footprintCm"][0], lot["footprintCm"][2]
                inside_lot = (x0 - 10.0 <= lx <= x1 + 10.0) and (y0 - 10.0 <= ly <= y1 + 10.0)
                self.assertFalse(inside_lot, f"Camera {cname} sits inside {lot['id']} ({lx:.1f}, {ly:.1f})")

        previews = ROOT / "Saved/Previews/ARCH-016"
        if not previews.is_dir() or not (previews / "round_2_after/manifest.json").is_file():
            self.skipTest("Local ARCH-016 Cycles plates are gitignored and absent in fresh checkouts")
        rounds = sorted(p for p in previews.iterdir() if p.is_dir() and p.name.startswith("round_"))
        self.assertLessEqual(len(rounds), 2, f"Exceeded 2-round render budget: {[p.name for p in rounds]}")
        m1 = json.loads((previews / "round_1_before/manifest.json").read_text(encoding="utf-8"))
        m2 = json.loads((previews / "round_2_after/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual((m2["device"], m2["threads"]), ("CPU", 2))
        multi_mood_cams = (
            "C10_EastGuildRetainingTerrace",
            "EastGuildQuarterLane_Eastbound",
            "EastGuildQuarterLane_Westbound",
            "NorthGuildRimWalk_Northbound",
            "BLD049_FrontShutter_3m",
            "BLD049_RoofAndUpper_6m",
            "BLD049_Study_05m",
            "Terrace_CONN112_Drainage",
        )
        day_only_cams = (
            "BLD049_Study_1m",
            "BLD049_Study_2m",
            "BLD049_Study_3m",
            "Terrace_CONN107_SCN36",
            "Terrace_CONN108_NorthRim",
            "BLD047_AnnexDesk_1m",
            "BLD048_BrokerCounter_1m",
        )
        expected_keys = [f"{c}_{m}" for m in ("day", "dusk", "night") for c in multi_mood_cams] + [
            f"{c}_day" for c in day_only_cams
        ]
        changed = 0
        for key in expected_keys:
            self.assertIn(key, m2["views"], key)
            entry = m2["views"][key]
            p2 = previews / "round_2_after" / entry["file"]
            raw = p2.read_bytes()
            self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n", key)
            w, h = struct.unpack(">II", raw[16:24])
            self.assertGreaterEqual(min(w, h), 540, key)
            self.assertEqual(hashlib.sha256(raw).hexdigest(), entry["sha256"], key)
            self.assertLessEqual(entry["clippedHighlightRatio"], 0.25, f"{key}: highlight blowout")
            if entry["mood"] == "day" and not key.startswith(("BLD049_Study_", "BLD047_", "BLD048_")):
                # Exterior Clear Day views must retain neutral local stone/timber without orange lantern wash.
                self.assertLessEqual(entry["warmMinusBlue"], 0.08, f"{key}: daylight orange wash")
            if key in m1["views"] and m1["views"][key]["sha256"] != entry["sha256"]:
                changed += 1
        self.assertGreaterEqual(changed, 20)
        critique = (previews / "critique_log.md").read_text(encoding="utf-8")
        self.assertIn("Round 1", critique)
        self.assertIn("Round 2", critique)


if __name__ == "__main__":
    unittest.main(verbosity=2)
