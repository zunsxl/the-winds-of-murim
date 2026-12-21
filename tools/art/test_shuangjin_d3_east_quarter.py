"""T-TOOL-40. Reload Z4_EastGuildQuarter rooms, stalls, scenes, and terrace drainage in project Python."""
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


def _resolve_d3_outdoor(layout, catalog, heights):
    """Compile D3 stalls & scenes in reservation order, tolerating unowned upstream SCN_D3_32."""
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
        self.assertEqual(set(room_specs), {s["id"] for s in z4_spaces})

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

    def test_interiors_authentic_trade_zero_domestic_and_fbx_probes(self):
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

                if space["floor"] == 0:
                    # Zero generic domestic/bedroom/tea-kettle props in Z4 ground-floor trade rooms.
                    self.assertTrue(BANNED_TRADE_BEDS.isdisjoint(variants), f"{sid}: domestic prop in trade room")
                    self.assertFalse(any(v.startswith("SM_Trace_Meal_") for v in variants), f"{sid}: meal in trade room")
                    # Verify authentic per-lot workflow focal props.
                    if bid == "BLD_D3_018":
                        self.assertTrue({"SM_Int_Decor_28", "SM_Trace_Document_07", "SM_Trace_Medicine_03"} <= variants)
                    elif bid == "BLD_D3_019":
                        self.assertTrue({"SM_Trace_Document_02", "SM_Trace_Document_10", "SM_Trace_Medicine_07", "SM_Trace_Ceramic_15", "SM_Int_Furniture_40"} <= variants)
                    elif bid == "BLD_D3_020":
                        self.assertTrue({"SM_Trace_Document_06", "SM_Trace_Document_14", "SM_Trace_Medicine_11", "SM_Trace_Ceramic_07", "SM_Int_Furniture_22"} <= variants)
                    elif bid == "BLD_D3_047":
                        self.assertTrue({"SM_Int_Furniture_37", "SM_Int_Decor_01", "SM_Trace_Medicine_07", "SM_Trace_Ceramic_15", "SM_Trace_Document_13", "SM_Int_Furniture_40"} <= variants)
                    elif bid == "BLD_D3_048":
                        self.assertTrue(space["hasOpenFrontCounter"], f"{sid}: expected open storefront")
                        self.assertTrue({"Counter", "Shelves", "WorkBench", "TradeLamp"} <= parents.keys())
                        self.assertTrue({"SM_Int_Decor_29", "SM_Int_Decor_28", "SM_Int_Decor_23", "SM_Trace_Document_11"} <= variants)
                    elif bid == "BLD_D3_049":
                        self.assertTrue(space["hasOpenFrontCounter"], f"{sid}: expected open storefront")
                        self.assertTrue({"Counter", "Shelves", "WorkBench", "TradeLamp"} <= parents.keys())
                        # Z4_EastGuildQuarter study: twin rolled contracts, carved soapstone seal, cinnabar wax dish, strapped satchel, dispatch chest.
                        self.assertTrue(
                            {"SM_Trace_Document_02", "SM_Trace_Document_10", "SM_Trace_Medicine_07",
                             "SM_Trace_Ceramic_15", "SM_Trace_Textile_08", "SM_Int_Furniture_39",
                             "SM_Int_Furniture_40"} <= variants
                        )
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
                            self.assertTrue(supported_corners(bounds, parent, top_tris(parent["variant"])))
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

    def test_terrace_drainage_repair_tiles_and_apron_site_items(self):
        added = {k: v for k, v in self.plan.rows.items() if k not in self.base_plan_keys}
        self.assertGreaterEqual(len(added), 19)

        # Every retaining wall (CONN_D3_107, 108, 112) must have both catch-basin and stacked repair tiles.
        for suffix in ("107", "108", "112"):
            prefix = f"EastTerrace{suffix}_"
            group = {k: v for k, v in added.items() if k.startswith(prefix)}
            self.assertTrue(any("CatchBasin" in k for k in group), f"Missing CatchBasin for CONN_D3_{suffix}")
            self.assertTrue(any("RepairTiles" in k for k in group), f"Missing RepairTiles for CONN_D3_{suffix}")
            self.assertTrue(any("DrainBucket" in k for k in group), f"Missing DrainBucket for CONN_D3_{suffix}")

        for prefix in ("AnnexApron_", "BrokerEastApron_", "NotaryApron_"):
            self.assertTrue(any(k.startswith(prefix) for k in added), f"Missing {prefix} site items")

        # Ground contact <= 1.0 cm and 0 BVH clashes against walls, buildings, storefronts, outdoor items, and each other.
        site_tris = {}
        for key, row in added.items():
            with self.subTest(site=key):
                self.assertLessEqual(self._ground_error_cm(row), 1.0)
            site_tris[key] = _world_tris(self._mesh(row["variant"]), row["locationCm"], row["yawDeg"])

        for a, b in itertools.combinations(site_tris, 2):
            if math.dist(added[a]["locationCm"][:2], added[b]["locationCm"][:2]) < 400.0:
                with self.subTest(site_bvh=(a, b)):
                    self.assertFalse(_bvh_tris_intersect(site_tris[a], site_tris[b]))

        arch_rows = {k: self.plan.rows[k] for k in self.base_plan_keys if k != "Street_D3"}
        arch_tris = {
            k: _world_tris(self._mesh(r["variant"]), r["locationCm"], r["yawDeg"])
            for k, r in arch_rows.items()
        }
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
            "Terrace_CONN107_SCN36",
            "Terrace_CONN108_NorthRim",
            "BLD047_AnnexExterior_SCN35",
            "STL032_NotaryStall",
            "BLD049_Study_05m",
            "BLD049_Study_1m",
            "BLD049_Study_2m",
            "BLD049_Study_3m",
            *(f"{bid}_Entrance" for bid in Z4_LOTS),
            *(f"{bid}_Inside" for bid in Z4_LOTS),
        }
        self.assertTrue(required <= cams.keys(), sorted(required - cams.keys()))
        d3_lots = [r for r in self.layout["Lots"] if r["districtId"].startswith("D3_")]
        for cname, cam in cams.items():
            if cam["role"] == "inside" or cname.startswith("BLD049_Study_"):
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

        previews = ROOT / "Saved/Previews/ARCH-008"
        if not previews.is_dir():
            self.skipTest("Local Cycles plates are gitignored and absent in fresh checkouts")
        rounds = sorted(p for p in previews.iterdir() if p.is_dir() and p.name.startswith("round_"))
        self.assertLessEqual(len(rounds), 2, f"Exceeded 2-round render budget: {[p.name for p in rounds]}")
        if (previews / "round_2_after/manifest.json").is_file():
            m1 = json.loads((previews / "round_1_before/manifest.json").read_text(encoding="utf-8"))
            m2 = json.loads((previews / "round_2_after/manifest.json").read_text(encoding="utf-8"))
            self.assertEqual((m2["device"], m2["threads"]), ("CPU", 2))
            changed = 0
            for cam in required:
                self.assertIn(cam, m2["views"], cam)
                p2 = previews / "round_2_after" / m2["views"][cam]["file"]
                raw = p2.read_bytes()
                self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n", cam)
                w, h = struct.unpack(">II", raw[16:24])
                self.assertGreaterEqual(min(w, h), 540, cam)
                self.assertEqual(hashlib.sha256(raw).hexdigest(), m2["views"][cam]["sha256"], cam)
                if cam in m1["views"] and m1["views"][cam]["sha256"] != m2["views"][cam]["sha256"]:
                    changed += 1
            self.assertGreaterEqual(changed, 20)
            critique = (previews / "critique_log.md").read_text(encoding="utf-8")
            self.assertIn("Round 1", critique)
            self.assertIn("Round 2", critique)


if __name__ == "__main__":
    unittest.main(verbosity=2)
