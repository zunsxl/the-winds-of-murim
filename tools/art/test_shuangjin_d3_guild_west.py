"""T-TOOL-37. Reloaded-FBX craft, micro-detail, weathering and matched Z1 Guild West plates."""
from __future__ import annotations

import ast
from collections import Counter
import hashlib
import itertools
import json
import math
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import Mock, patch

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
for _folder in ("art", "city", "dcc", "ue_import"):
    _path_str = str(ROOT / "tools" / _folder)
    if _path_str not in sys.path:
        sys.path.insert(0, _path_str)

import build_shuangjin_interiors as interiors
import build_shuangjin_scenes as scenes
import build_shuangjin_materials_vfx as materials
import shuangjin_common as sj
from import_shuangjin_assets import Plan
from lint_art import arrangement_signature
from regions.shuangjin import d3
from regions.shuangjin.d3 import subzone_guild_west as zone
from test_shuangjin_d5_a import _bvh_tris_intersect, _world_tris
from test_shuangjin_sites import feet, landscape, mesh, surface, triangles, world

FROZEN_D3 = {
    "SM_Conn_Paifang_03": "ce5d12e83d4d06fea026d02f78cd5428807f7814086797c4c9d98cb8fc2cd1e4",
    "SM_Conn_MasonryRetain_03": "e1c134464d2acdd675654d55940af390b0394c386cd5b273b811cb851752d898",
    "SM_Landmark_CustomsHouse_Ext": "4e99e112a4835fcf4e0a1cb2da8814cbdbcfbe3be6be50af4ce285b03b1a52f8",
    "SM_Landmark_CustomsHouse_Int": "0576848959241fea7d4b0459ab400697341d10b9d14057d3536ede0eb139cab2",
}
PROTECTED_ODD_STALLS_SHA256 = "ca5e30b06c5910f11ff65c3120607f39a1db71a6283ca54d5a744e8bece80efa"
BEDROOM_FURNITURE = frozenset(
    {
        "SM_Int_Furniture_03",
        "SM_Int_Furniture_15",
        "SM_Int_Furniture_21",
        "SM_Int_Furniture_45",
    }
)
CHANGED_SHOP_IDS = (
    "BLD_D3_039",
    "BLD_D3_040",
    "BLD_D3_041",
    "BLD_D3_051",
    "BLD_D3_052",
    "BLD_D3_053",
    "BLD_D3_054",
    "BLD_D3_055",
)
OPEN_STOREFRONT_IDS = frozenset(
    {
        "BLD_D3_008",
        "BLD_D3_039",
        "BLD_D3_041",
        "BLD_D3_051",
        "BLD_D3_052",
        "BLD_D3_054",
        "BLD_D3_055",
    }
)


def _resolve_d3_outdoor(layout, catalog, heights):
    """Resolve D3 stalls and scenes preserving reservation order (tolerating unowned upstream gaps)."""
    specs = d3.collect_stall_and_scene_specs(layout, heights)
    lots, links, conns = ({v["id"]: v for v in layout[k]} for k in ("Lots", "Links", "Connectives"))
    context = catalog, lots, links, conns, layout["DistrictById"], heights, specs
    space = scenes.reservations(layout, catalog)
    owned = set(zone.OWNED_STALL_IDS) | set(zone.OWNED_SCENE_IDS) | {f"STL_D3_{n:03d}" for n in range(1, 16, 2)}
    rows = []
    for group in ("Stalls", "Scenes"):
        for seed in layout[group]:
            if "_D3_" not in seed["id"]:
                continue
            try:
                rows.append(scenes.resolve(seed, context, space))
            except ValueError:
                if seed["id"] in owned:
                    raise
    scenes.back_stock(rows, links, space, catalog, heights, specs, specs["ground_bearings"])
    return {row["id"]: row for row in rows}


def _row_world_items(row):
    """Yield every primary and back-stock item in world coordinates."""
    for item in row["items"]:
        loc = sj.transform_cm(item["offsetCm"], row["centerCm"], row["yawDeg"])
        yield dict(item, locationCm=loc, yawDeg=(row["yawDeg"] + item["yawDeg"]) % 360)
    for item in row.get("backStock", ()):
        yield dict(item, yawDeg=(row["workYawDeg"] + item["yawDeg"]) % 360)


def _build_z1_plan(layout, catalog):
    """Populate a Plan with Z1 lots, storefronts, kit signs/lanterns, D3 connectives, and Z1 site items."""
    plan = Plan(layout, catalog)
    plan.add(3, "Street_D3", "D3", "SM_Street_D3_Connections", (0, 0, 0), 0)
    z1_lots = set(zone.OWNED_LOT_IDS)
    signs = [k for k, v in catalog.items() if v["category"] == "Sign"]
    for lot in layout["Lots"]:
        lid = lot["id"]
        if lid not in z1_lots:
            continue
        xyz, yaw, design = lot["centerCm"], lot["yawDeg"], lot["design"]
        plan.add(3, lid, lid, design, xyz, yaw)
        if lot["storefrontFrame"]:
            sock = catalog[design]["sockets"]["Storefront"]
            plan.add(
                3,
                lid + "_Front",
                lid,
                lot["storefrontFrame"],
                xyz,
                yaw,
                sock,
                support=lid,
                layer="Storefront",
            )
        half = -lot["footprintCm"][0][1]
        inner = 210 if lot["storefrontFrame"] else 165
        gap = lot["footprintCm"][1][0] - 17 - inner
        bay = inner + gap / 2.0
        num = int(lid[-3:])
        plan.add(
            3,
            lid + "_Lantern",
            lid,
            f"SM_Light_StreetLantern_{1 + num % 6:02d}",
            xyz,
            yaw,
            (bay, -half - 26, 326),
            support=lid,
            layer="Fixture",
        )
        variant = next((s for s in signs if catalog[s]["spanCm"][0] + 32 <= gap), None)
        if variant:
            plan.add(3, lid + "_Sign", lid, variant, xyz, yaw, (-bay, -half - 26, 326), support=lid, layer="Fixture")
            signs.remove(variant)
            signs.append(variant)
    for conn in layout["Connectives"]:
        if conn["id"].startswith("CONN_D3_"):
            plan.add(3, conn["id"], conn["id"], conn["design"], conn["centerCm"], conn["yawDeg"], layer="Connective")
    plan.customs_goods()
    protected = {
        k: repr(v)
        for k, v in plan.rows.items()
        if k in ("CONN_D3_003", "CONN_D3_041", "CONN_D3_057") or k.startswith("CustomsScale_")
    }
    zone.build_site_items(plan)
    return plan, protected


class GuildWestCraft(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.heights = scenes.terrain()
        cls.lots = {r["id"]: r for r in cls.layout["Lots"] if r["id"] in zone.OWNED_LOT_IDS}
        cls.spaces = [s for s in cls.layout["Spaces"] if s["buildingId"] in cls.lots]
        cls.doors_by_bld = {}
        for door in cls.layout["Doors"]:
            if door["buildingId"] in cls.lots:
                cls.doors_by_bld.setdefault(door["buildingId"], []).append(door)
        cls.outdoor_specs = zone.build_stall_and_scene_specs(cls.layout, cls.heights)
        cls.outdoor_rows = _resolve_d3_outdoor(cls.layout, cls.catalog, cls.heights)
        cls.street_tris = list(triangles(mesh("SM_Street_D3_Connections")))
        cls.plan, cls.protected_snapshot = _build_z1_plan(cls.layout, cls.catalog)

    def test_zero_modulo_and_disjoint_ownership(self):
        src_path = ROOT / "tools/dcc/regions/shuangjin/d3/subzone_guild_west.py"
        tree = ast.parse(src_path.read_text(encoding="utf-8"))
        mod_lines = [node.lineno for node in ast.walk(tree) if isinstance(node, ast.Mod)]
        self.assertEqual(mod_lines, [], f"Modulo dressing forbidden in subzone_guild_west.py: lines {mod_lines}")

        self.assertEqual(zone.SUBZONE_ID, "guild_west")
        self.assertEqual(len(self.lots), 11)
        self.assertEqual(len(self.spaces), 22)
        self.assertEqual(set(self.outdoor_specs["stalls"]), set(zone.OWNED_STALL_IDS))
        self.assertEqual(set(self.outdoor_specs["scenes"]), set(zone.OWNED_SCENE_IDS))
        self.assertTrue(d3.PROTECTED_D3_IDS.isdisjoint(self.outdoor_specs["stalls"]))
        self.assertTrue(d3.PROTECTED_D3_IDS.isdisjoint(self.outdoor_specs["scenes"]))
        self.assertTrue(d3.PROTECTED_D3_IDS.isdisjoint(self.outdoor_specs["ground_bearings"]))

        # Frozen HUB_D3_01 & LM_CustomsHouse FBXs and protected placements remain byte-identical.
        self.assertEqual(set(FROZEN_D3), set(d3.FROZEN_D3_FBXS))
        for stem, digest in FROZEN_D3.items():
            actual = hashlib.sha256((ROOT / self.catalog[stem]["mesh"]).read_bytes()).hexdigest()
            self.assertEqual(actual, digest, stem)
        for key, before in self.protected_snapshot.items():
            self.assertEqual(before, repr(self.plan.rows[key]), key)

    def test_interiors_contact_bvh_and_audited_shops(self):
        room_specs = zone.build_room_specs(self.layout)
        self.assertEqual(set(room_specs), {s["id"] for s in self.spaces})
        shells = {}
        top_cache = {}
        signatures = {}
        open_fronts = set()
        fixture_plan = Plan(self.layout, self.catalog)

        def top_faces(variant):
            if variant not in top_cache:
                ext = mesh(variant)
                verts = np.asarray(ext.render_verts_m, dtype=float) * 100.0
                tris = verts[np.asarray(ext.render_polys)]
                top = self.catalog[variant]["spanCm"][2]
                top_cache[variant] = tris[np.all(np.abs(tris[:, :, 2] - top) < 0.01, axis=1), :, :2]
            return top_cache[variant]

        for space in self.spaces:
            sid = space["id"]
            lot = self.lots[space["buildingId"]]
            items = room_specs[sid](space, lot, self.catalog)
            with self.subTest(space=sid):
                interiors.validate(items, space, self.catalog, lot)
                ids = {obj["id"] for obj in items}
                variants = {obj["variant"] for obj in items}

                if space["hasOpenFrontCounter"]:
                    open_fronts.add(lot["id"])
                    self.assertTrue({"Counter", "Shelves", "TradeLamp", "WorkBench", "Kettle"} <= ids, sid)
                    shelf = next(o for o in items if o["id"] == "Shelves")
                    tlamp = next(o for o in items if o["id"] == "TradeLamp")
                    lamp_var = f"SM_Light_InteriorLamp_{1 + int(lot['id'][-3:]) % 6:02d}"
                    lamp_pos = sj.transform_cm(
                        (37, 0, self.catalog[shelf["variant"]]["spanCm"][2]),
                        shelf["offsetCm"],
                        shelf["yawDeg"],
                    )
                    sl_env = interiors.envelope(
                        {"variant": lamp_var, "offsetCm": lamp_pos, "yawDeg": shelf["yawDeg"]}, self.catalog
                    )
                    self.assertFalse(interiors.overlaps(sl_env, interiors.envelope(tlamp, self.catalog)), sid)

                if space["floor"] == 0:
                    # Zero Bedroom/bed/daybed props in ANY Z1 ground-floor trade shop (039/040/041/051..055).
                    self.assertTrue(BEDROOM_FURNITURE.isdisjoint(variants), f"{sid}: bedroom prop found")
                    # Plan.floor_fixture() bay must remain available on every ground-floor room.
                    hearth = space["purpose"] in ("Kitchen", "Dining", "Workshop", "TeaParlor")
                    family = "HearthEmbers" if hearth else "InteriorLamp"
                    count = 4 if hearth else 6
                    door01 = next(
                        (d for d in self.doors_by_bld.get(lot["id"], ()) if d["doorId"].endswith("_Door_01")),
                        None,
                    )
                    self.assertTrue(
                        any(
                            fixture_plan.floor_fixture(space, f"SM_Light_{family}_{i:02d}", door01, items, 0)
                            is not None
                            for i in range(1, count + 1)
                        ),
                        f"{sid}: no clear floor_fixture bay for {family}",
                    )

                if sid == "BLD_D3_040_Sp_01":
                    # Audited mundane shipping brokerage: ledger counter, abacus, inkstone, shelving, 0 Bedroom.
                    self.assertIn("SM_Int_Decor_29", variants)
                    self.assertIn("SM_Int_Decor_23", variants)
                    self.assertTrue({"SM_Int_Furniture_22", "SM_Int_Furniture_40"} <= variants)
                    counter = next(o for o in items if o["id"] == "LedgerCounter")
                    self.assertLessEqual(counter["offsetCm"][1], -80, "LedgerCounter must read through Door_01")
                    self.assertLessEqual(abs(counter["offsetCm"][0]), 160)
                elif sid == "BLD_D3_054_Sp_01":
                    # Crate-making workshop: zero generic dining/tea table F13.
                    self.assertNotIn("SM_Int_Furniture_13", variants)
                    self.assertIn("SM_Int_Furniture_31", variants)
                    self.assertIn("SM_Int_Decor_34", variants)
                elif sid == "BLD_D3_039_Sp_01":
                    # Former rice shop -> courier post: stocked pigeonholes + twine + tea packets.
                    self.assertTrue({"SM_Int_Furniture_34", "SM_Int_Furniture_40"} <= variants)
                    self.assertIn("SM_Int_Decor_32", variants)

                # Door-sweep clearance across all working doors in the building.
                for door in self.doors_by_bld.get(lot["id"], ()):
                    dx, dy, dz = sj.local_cm(door["locationCm"], lot["centerCm"], lot["yawDeg"])
                    rule = self.layout["DoorsIndex"]["variants"][door["variant"]]
                    half = rule["clearWidthCm"] / 2.0
                    reach = half * 2.0 if door["variant"] == "SingleHinged" else half
                    slide = rule["slideDistanceCm"]
                    dw = half + slide + 7 if slide else half + reach * 0.27 + 46
                    dd = 52 if slide else reach + 46
                    dbox = (dx - dw, dy - dd, dz, dx + dw, dy + dd, dz + 320)
                    for obj in items:
                        box = [v + space["anchorCm"][i % 3] for i, v in enumerate(interiors.envelope(obj, self.catalog))]
                        self.assertFalse(interiors.overlaps(box, dbox), (sid, door["doorId"], obj["id"]))

                # Reloaded-FBX shell UBX clearance, floor/soffit/tabletop support <= 1.0 cm, and 0 BVH clashes.
                design = lot["design"]
                if design not in shells:
                    hv = np.array([v for v, _ in mesh(design).collision_hulls.values()]) * 100.0
                    shells[design] = hv.min(axis=1), hv.max(axis=1)
                low, high = shells[design]
                parents = {o["id"]: o for o in items}
                placed_tris = {}

                for obj in items:
                    local = interiors.envelope(obj, self.catalog)
                    box = np.array(local) + space["anchorCm"] * 2
                    hits = ((box[:3] < high - 0.001) & (box[3:] > low + 0.001)).all(axis=1)
                    self.assertFalse(hits.any(), (sid, obj["id"]))
                    if obj["id"] == "TradeLamp":
                        self.assertTrue(interiors.lamp_bears_on_soffit(mesh(design), obj["offsetCm"]), sid)
                    elif obj["supportId"] == "Ground":
                        for x, y in itertools.product(box[[0, 3]], box[[1, 4]]):
                            inside = (low[:, :2] - 0.001 <= (x, y)) & (high[:, :2] + 0.001 >= (x, y))
                            self.assertTrue(
                                (inside.all(axis=1) & (np.abs(high[:, 2] - box[2]) < 0.001)).any(),
                                (sid, obj["id"], x, y),
                            )
                    else:
                        parent = parents[obj["supportId"]]
                        tris2d = top_faces(parent["variant"])
                        edges = np.roll(tris2d, -1, axis=1) - tris2d
                        for x, y in itertools.product((local[0], local[3]), (local[1], local[4])):
                            pt = sj.local_cm((x, y, local[2]), parent["offsetCm"], parent["yawDeg"])
                            delta = np.array(pt[:2]) - tris2d
                            cross = edges[:, :, 0] * delta[:, :, 1] - edges[:, :, 1] * delta[:, :, 0]
                            self.assertTrue((cross >= -0.001).all(axis=1).any(), (sid, obj["id"], pt))
                        ptris = _world_tris(mesh(parent["variant"]), parent["offsetCm"], parent["yawDeg"])
                        corners = np.array(
                            [(x, y, local[2]) for x in (local[0], local[3]) for y in (local[1], local[4])]
                        )
                        self.assertLessEqual(float(np.abs(surface(ptris, corners, 1.0) - local[2]).max()), 1.0)
                    lift = -0.02 if obj["id"] == "TradeLamp" else (0.02 if obj["supportId"] != "Ground" else 0.0)
                    placed_tris[obj["id"]] = _world_tris(mesh(obj["variant"]), obj["offsetCm"], obj["yawDeg"], lift)

                for a, b in itertools.combinations(placed_tris, 2):
                    self.assertFalse(_bvh_tris_intersect(placed_tris[a], placed_tris[b]), (sid, a, b))

                signatures.setdefault(lot["id"], []).append((space["floor"], arrangement_signature(items, self.catalog)))

        self.assertEqual(open_fronts, OPEN_STOREFRONT_IDS)
        seen_sigs = {}
        for bid, sig in signatures.items():
            key = tuple(sorted(sig))
            self.assertNotIn(key, seen_sigs, f"Duplicate arrangement signature: {bid} == {seen_sigs.get(key)}")
            seen_sigs[key] = bid

    def test_outdoor_stalls_scenes_contact_lanes_and_zero_drift(self):
        # Protected HUB_D3_01 odd stalls stay byte-identical.
        odds = [self.outdoor_rows[f"STL_D3_{n:03d}"] for n in range(1, 16, 2)]
        odd_sha = hashlib.sha256(json.dumps(odds, sort_keys=True).encode()).hexdigest()
        self.assertEqual(odd_sha, PROTECTED_ODD_STALLS_SHA256)

        tasks_seen = set()
        recipes_seen = set()
        for key in (*zone.OWNED_STALL_IDS, *zone.OWNED_SCENE_IDS):
            row = self.outdoor_rows[key]
            with self.subTest(pitch=key):
                self.assertNotIn(row["task"], tasks_seen)
                tasks_seen.add(row["task"])
                spec = self.outdoor_specs["stalls"].get(key) or self.outdoor_specs["scenes"].get(key)
                prop_tokens = " ".join(spec["recipe"].split()[1:])
                self.assertNotIn(prop_tokens, recipes_seen, f"Duplicate recipe props on {key}")
                recipes_seen.add(prop_tokens)

                min_lane = 220 if key.startswith("STL_") else 200
                self.assertGreaterEqual(row["walkLaneClearCm"], min_lane)
                if key.startswith("STL_"):
                    self.assertEqual(row["design"], row["items"][0]["variant"])

                items_world = list(_row_world_items(row))
                supported_by = {it["supportId"] for it in items_world if it["supportId"] != "Ground"}
                placed = {}
                for it in items_world:
                    var = it["variant"]
                    if it["supportId"] == "Ground":
                        is_surf = (
                            (var.startswith("SM_Trade_Stall_") and int(var[-2:]) % 4 == 2)
                            or (var.startswith("SM_Trade_Amenity_") and int(var[-2:]) % 4 in (1, 2))
                        )
                        if is_surf:
                            self.assertIn(it["id"], supported_by, f"Bare work surface {it['id']} ({var})")

                    lift = 0.01 if it["supportId"] != "Ground" else 0.0
                    faces = _world_tris(mesh(var), it["locationCm"], it["yawDeg"], lift)
                    rim = feet(it)
                    if it["supportId"] == "Ground":
                        land_z = landscape(self.heights, rim)
                        for kind, st_faces in self.street_tris:
                            sup_z = np.maximum(land_z, surface(st_faces, rim, 150.0))
                            self.assertLessEqual(float(np.abs(rim[:, 2] - sup_z).max()), 1.0, (it["id"], kind))
                        # Preserve clean 440 cm Guild West central cart lane (X in [-1570, -1130]).
                        xs, ys = faces[:, :, 0], faces[:, :, 1]
                        if ys.min() < -16800.0 and ys.max() > -25100.0:
                            self.assertFalse(xs.min() < -1130.0 and xs.max() > -1570.0, it["id"])
                    else:
                        sup_z = surface(placed[it["supportId"]], rim, 1.0)
                        self.assertLessEqual(float(np.abs(sup_z - rim[:, 2]).max()), 1.0, it["id"])
                    placed[it["id"]] = faces

                for a, b in itertools.combinations(placed, 2):
                    self.assertFalse(_bvh_tris_intersect(placed[a], placed[b]), (key, a, b))

    def test_site_items_conn109_dry_bay_and_zero_bvh(self):
        required_site = (
            "ReceivingArcade_TeaSled",
            "ReceivingArcade_TallySlate",
            "ReceivingArcade_PassSlips",
            "ReceivingArcade_TeaPackets",
            "ReceivingArcade_TwineSpool",
            "ReceivingArcade_CounterWear",
            "ReceivingArcade_TeaSamples",
            "ReceivingArcade_SpareTwine",
            "ReceivingArcade_EastLantern",
            "ReceivingArcade_WestLantern",
            "CourierPost_RiceBanner",
            "CourierPost_CourierSlip",
            "CourierPost_EaveLamp",
            "BrokerNorth_PentReturn",
            "BrokerNorth_SideLantern",
            "BrokerNorth_GuildPlaque",
            "TeaHouse_TeaPlaque",
            "NorthTerminus_GuildPlaque",
            "NorthTerminus_Lamp",
        )
        for key in required_site:
            self.assertIn(key, self.plan.rows, f"Missing Z1 site item {key}")
        self.assertEqual(self.plan.rows["ReceivingArcade_TeaSled"]["variant"], "SM_Trade_Freight_24")
        self.assertEqual(self.plan.rows["ReceivingArcade_TeaSamples"]["variant"], "SM_Trade_Goods_07")
        self.assertEqual(self.plan.rows["CourierPost_RiceBanner"]["variant"], "SM_Trade_Sign_11")
        self.assertEqual(self.plan.rows["CourierPost_CourierSlip"]["variant"], "SM_Trade_Sign_03")
        self.assertNotEqual(
            self.plan.rows["CourierPost_CourierSlip"]["yawDeg"] % 90,
            self.plan.rows["CourierPost_RiceBanner"]["yawDeg"] % 90,
            "CourierPost_CourierSlip must hang crooked relative to RiceBanner",
        )
        self.assertEqual(self.plan.rows["BrokerNorth_GuildPlaque"]["variant"], "SM_Trade_Sign_12")
        self.assertEqual(self.plan.rows["TeaHouse_TeaPlaque"]["variant"], "SM_Trade_Sign_15")
        self.assertEqual(self.plan.rows["NorthTerminus_GuildPlaque"]["variant"], "SM_Trade_Sign_17")

        cov109 = next(c for c in self.layout["Cover"] if c["id"] == "COV_CONN_D3_109")["boxCm"]
        c109 = next(c for c in self.layout["Connectives"] if c["id"] == "CONN_D3_109")
        site_keys = [k for k in self.plan.rows if not k.startswith(("BLD_", "CONN_", "Street_", "CustomsScale_"))]
        env_keys = [
            k
            for k in self.plan.rows
            if k.startswith("BLD_") or k in ("CONN_D3_101", "CONN_D3_102", "CONN_D3_109", "CONN_D3_110", "CONN_D3_111")
        ]
        env_tris = {
            k: _world_tris(mesh(self.plan.rows[k]["variant"]), self.plan.rows[k]["locationCm"], self.plan.rows[k]["yawDeg"])
            for k in env_keys
        }
        site_tris = {}

        for key in site_keys:
            row = self.plan.rows[key]
            sup_id = row["supportId"]
            is_hanging = self.catalog[row["variant"]].get("pivot") == "Suspension"
            lift = -0.05 if is_hanging else (0.05 if sup_id not in ("Street_D3", "Ground") else 0.0)
            tris = _world_tris(mesh(row["variant"]), row["locationCm"], row["yawDeg"], lift)
            site_tris[key] = tris

            with self.subTest(site=key):
                if sup_id in ("Street_D3", "Ground"):
                    rim = feet(row)
                    land_z = landscape(self.heights, rim)
                    for kind, st_faces in self.street_tris:
                        sup_z = np.maximum(land_z, surface(st_faces, rim, 150.0))
                        self.assertLessEqual(float(np.abs(rim[:, 2] - sup_z).max()), 1.0, (key, kind))
                else:
                    parent = self.plan.rows[sup_id]
                    pfaces = world(next(triangles(mesh(parent["variant"])))[1], parent)
                    if is_hanging:
                        pfaces = pfaces[:, ::-1] * np.array([1.0, 1.0, -1.0])
                        vw = world(np.asarray(mesh(row["variant"]).render_verts_m, dtype=float) * 100.0, row)
                        rim = vw[vw[:, 2] > vw[:, 2].max() - 0.15] * np.array([1.0, 1.0, -1.0])
                    else:
                        rim = feet(row)
                    self.assertLessEqual(float(np.abs(rim[:, 2] - surface(pfaces, rim, 5.0)).max()), 1.0, key)

                if key.startswith("ReceivingArcade_"):
                    self.assertTrue(row["shelteredInterior"], f"{key} must be dry=True")
                    lo, hi = tris.min(axis=(0, 1)), tris.max(axis=(0, 1))
                    self.assertGreaterEqual(lo[0], cov109[0] - 1.0)
                    self.assertLessEqual(hi[0], cov109[3] + 1.0)
                    self.assertGreaterEqual(lo[1], cov109[1] - 1.0)
                    self.assertLessEqual(hi[1], cov109[4] + 1.0)
                    if not is_hanging:
                        loc = sj.local_cm(row["locationCm"], c109["centerCm"], c109["yawDeg"])
                        w, d, _ = self.catalog[row["variant"]]["spanCm"]
                        rel_yaw = (row["yawDeg"] - c109["yawDeg"]) % 180
                        ey = (w / 2.0) if abs(rel_yaw - 90) < 15 else (d / 2.0)
                        self.assertGreaterEqual(abs(loc[1]) - ey, 100.0, f"{key} blocks CONN_D3_109 walk aisle")

                s_lo, s_hi = tris.min(axis=(0, 1)), tris.max(axis=(0, 1))
                for ek, et in env_tris.items():
                    e_lo, e_hi = et.min(axis=(0, 1)), et.max(axis=(0, 1))
                    if (s_lo <= e_hi).all() and (s_hi >= e_lo).all():
                        self.assertFalse(_bvh_tris_intersect(tris, et), (key, ek))

        for a, b in itertools.combinations(site_tris, 2):
            self.assertFalse(_bvh_tris_intersect(site_tris[a], site_tris[b]), (a, b))

    def test_wave4_microdetail_hero_tableaux_inward_cabinets_and_no_box_clones(self):
        """Wave 4 (ARCH-009): verify 0.5-3 m hero tableaux, organic angles, zero box clones, and D3-C-009 fix."""
        room_specs = zone.build_room_specs(self.layout)
        rigid_boxes = frozenset(
            {"SM_Int_Decor_01", "SM_Int_Decor_24", "SM_Int_Decor_30", "SM_Int_Decor_36", "SM_Int_Decor_42"}
        )

        for space in self.spaces:
            sid = space["id"]
            lot = self.lots[space["buildingId"]]
            items = room_specs[sid](space, lot, self.catalog)
            by_id = {obj["id"]: obj for obj in items}
            cx0, cy0, _, cx1, cy1, _ = space["clearBoxCm"]

            # 1. D3-C-009 guard: every wall-backed cabinet (form 3) across all 22 Z1 rooms must face inward.
            for obj in items:
                var = obj["variant"]
                if not var.startswith("SM_Int_Furniture_"):
                    continue
                if (int(var[-2:]) - 1) % 6 != 3:
                    continue
                x, y, _ = obj["offsetCm"]
                w, d, _ = self.catalog[var]["spanCm"]
                yaw = obj["yawDeg"] % 360
                ex, ey = (d / 2.0, w / 2.0) if yaw % 180 else (w / 2.0, d / 2.0)
                fx, fy = sj.transform_cm((0.0, -1.0, 0.0), (0.0, 0.0, 0.0), yaw)[:2]
                if fx > 0.5:
                    self.assertGreaterEqual(cx1 - (x + ex), 85.0, f"{sid} {obj['id']} faces east wall")
                elif fx < -0.5:
                    self.assertGreaterEqual((x - ex) - cx0, 85.0, f"{sid} {obj['id']} faces west wall")
                elif fy > 0.5:
                    self.assertGreaterEqual(cy1 - (y + ey), 85.0, f"{sid} {obj['id']} faces rear wall")
                elif fy < -0.5:
                    self.assertGreaterEqual((y - ey) - cy0, 85.0, f"{sid} {obj['id']} faces front wall")

            if sid == "BLD_D3_039_Sp_02":
                self.assertEqual(by_id["F3"]["yawDeg"] % 360, 180, "D3-C-009: BLD_D3_039_Sp_02 F3 must face inward")
            elif sid == "BLD_D3_040_Sp_02":
                self.assertEqual(by_id["F3"]["yawDeg"] % 360, 0)
                self.assertEqual(by_id["F4"]["yawDeg"] % 360, 0)

            if space["floor"] != 0:
                continue

            # 2. Zero identical rigid box/lamp stacks across multiple tabletop surfaces in a room.
            surface_boxes = Counter(
                obj["variant"] for obj in items if obj["supportId"] != "Ground" and obj["variant"] in rigid_boxes
            )
            dupes = {k: v for k, v in surface_boxes.items() if v > 1}
            self.assertEqual(dupes, {}, f"{sid}: duplicated rigid box/lamp on tabletops: {dupes}")

            # 3. Every ground-floor shop carries organic non-90 hand-placed micro-angles and trade contact wear.
            angled = [obj["id"] for obj in items if obj["supportId"] != "Ground" and obj["yawDeg"] % 90 != 0]
            self.assertGreaterEqual(len(angled), 2, f"{sid}: needs organic non-90 hand-placed micro-angles")
            wear_items = [obj["id"] for obj in items if obj["variant"].startswith("SM_Trace_Wear_")]
            self.assertGreaterEqual(len(wear_items), 2, f"{sid}: needs both floor and work-surface contact wear")
            # Zero medicine-labeled register B07 inside maritime brokerage/courier/bonded trade ground floors.
            self.assertNotIn("SM_Trace_Document_07", {obj["variant"] for obj in items}, f"{sid}: stray medicine glyph")

            if sid == "BLD_D3_039_Sp_01":
                counter_kids = {obj["id"]: obj["variant"] for obj in items if obj["supportId"] == "Counter"}
                self.assertEqual(counter_kids["TeaPackets"], "SM_Trace_Medicine_07")
                self.assertEqual(counter_kids["BrassShears"], "SM_Trace_Personal_14")
                self.assertEqual(counter_kids["InkManifest"], "SM_Trace_Document_03")
                self.assertEqual(counter_kids["TwineSpool"], "SM_Trace_Personal_11")
                self.assertEqual(counter_kids["CourierPacket"], "SM_Trace_Document_04")
                self.assertEqual(by_id["TwineDish"]["variant"], "SM_Trace_Personal_04")
                self.assertEqual(by_id["ParcelBundle"]["variant"], "SM_Trace_Textile_08")
                self.assertEqual(by_id["DeskWear"]["variant"], "SM_Trace_Wear_04")
            elif sid == "BLD_D3_040_Sp_01":
                self.assertEqual(by_id["Abacus"]["variant"], "SM_Int_Decor_29")
                self.assertEqual(by_id["LadingPacket"]["variant"], "SM_Trace_Document_04")
                self.assertEqual(by_id["CinnabarWax"]["variant"], "SM_Trace_Medicine_05")
                self.assertEqual(by_id["WetBrushRest"]["variant"], "SM_Trace_Ceramic_22")
                self.assertEqual(by_id["MaritimeChart"]["variant"], "SM_Trace_Document_19")
                self.assertEqual(by_id["GuildPacket"]["variant"], "SM_Trace_Document_16")
                self.assertEqual(by_id["DeskWear"]["variant"], "SM_Trace_Wear_02")

    def test_windward_deposits_outside_shelter_and_cart_track(self):
        curb = [row for key, row in self.plan.rows.items() if key.startswith("WestCurb_")]
        self.assertEqual(
            {row["ownerId"] for row in curb},
            set(self.lots) | {"CONN_D3_109", "CONN_D3_110", "CONN_D3_111"},
        )
        cover = next(c["boxCm"] for c in self.layout["Cover"] if c["id"] == "COV_CONN_D3_109")
        freight = [obj for row in self.outdoor_rows.values() for obj in _row_world_items(row)]
        for row in curb:
            with self.subTest(trace=row["id"]):
                self.assertEqual(row["supportId"], "Street_D3")
                self.assertEqual(row["materialClass"], "Exterior")
                self.assertEqual(self.catalog[row["variant"]]["category"], "Wear")
                # Only abraded stone and damp-joint atlas cells on paving.
                uv = np.asarray(mesh(row["variant"]).uv0_per_corner)
                cells = np.floor(4 * np.column_stack((uv[:, 0], 1 - uv[:, 1]))).astype(int)
                self.assertTrue(set(cells[:, 0] + 4 * cells[:, 1]) <= {8, 9})
                faces = _world_tris(mesh(row["variant"]), row["locationCm"], row["yawDeg"])
                lo, hi = faces.min(axis=(0, 1)), faces.max(axis=(0, 1))
                if lo[1] < -16800 and hi[1] > -25100:
                    self.assertTrue(hi[0] <= -1570 or lo[0] >= -1130)
                self.assertTrue(any(hi[i] < cover[i] or lo[i] > cover[i + 3] for i in (0, 1)))
                for obj in freight:
                    # Cull using the enclosing sphere, including off-centre pivots.
                    bounds = np.asarray(self.catalog[obj["variant"]]["boundsCm"]).reshape(2, 3)
                    radius = np.linalg.norm(np.abs(bounds).max(axis=0))
                    center = obj["locationCm"]
                    if np.linalg.norm(np.clip(center, lo, hi) - center) <= radius:
                        other = _world_tris(mesh(obj["variant"]), center, obj["yawDeg"])
                        self.assertFalse(_bvh_tris_intersect(faces, other), obj["id"])

    def test_handling_marks_and_swept_courier_counter(self):
        specs = zone.build_room_specs(self.layout)
        for space in self.spaces:
            if space["floor"]:
                continue
            lot = self.lots[space["buildingId"]]
            app = interiors.issue({}, space, lot, (Counter(), set()), self.catalog, specs)
            self.assertTrue(app["shelteredInterior"])
            items = {item["id"]: item for item in app["furniture"]}
            wear = {key: obj for key, obj in items.items() if self.catalog[obj["variant"]]["category"] == "Wear"}
            supports = {obj["supportId"] for obj in wear.values()}
            self.assertIn("Ground", supports)
            self.assertTrue(supports - {"Ground"}, space["id"])
            if lot["id"] == "BLD_D3_039":
                counter = items["Counter"]
                self.assertEqual(wear["CordClippings"]["supportId"], "Ground")
                self.assertGreater(wear["CordClippings"]["offsetCm"][1], 200)
                self.assertEqual(items["Kettle"]["supportId"], "CargoChest")
                for key, model in (("WristRub", "SM_Trace_Wear_03"), ("SealWax", "SM_Trace_Wear_04")):
                    self.assertEqual(wear[key]["supportId"], "Counter")
                    self.assertEqual(wear[key]["variant"], model)
                    self.assertLess(wear[key]["offsetCm"][1], counter["offsetCm"][1])
                self.assertGreater(wear["SealWax"]["offsetCm"][0] - counter["offsetCm"][0], 40)

    def test_lantern_material_path_and_task_bearings(self):
        light_ids = {lid + "_Lantern" for lid in self.lots} | {
            "ReceivingArcade_EastLantern", "ReceivingArcade_WestLantern", "CourierPost_EaveLamp",
            "BrokerNorth_SideLantern", "TeaHouse_EaveLamp", "NorthTerminus_Lamp",
        }
        fixtures = [self.plan.rows[key] for key in sorted(light_ids)]
        specs = zone.build_room_specs(self.layout)
        for space in self.spaces:
            if space["floor"] or not (space["hasOpenFrontCounter"] or space["buildingId"] == "BLD_D3_040"):
                continue
            lot = self.lots[space["buildingId"]]
            items = specs[space["id"]](space, lot, self.catalog)
            by_id = {obj["id"]: obj for obj in items}
            lamp = by_id["TradeLamp"]
            fixtures.append(lamp)
            work = by_id["Counter" if space["hasOpenFrontCounter"] else "LedgerCounter"]
            x, y, z = lamp["offsetCm"]
            self.assertTrue(interiors.lamp_bears_on_soffit(mesh(lot["design"]), (x, y, z)))
            self.assertGreaterEqual(z - self.catalog[lamp["variant"]]["spanCm"][2], 260)
            self.assertLess(math.dist((x, y), work["offsetCm"][:2]), 100, space["id"])
        for lamp in fixtures:
            self.assertEqual(lamp["layer"], "Fixture")
            stock = self.catalog[lamp["variant"]]
            self.assertEqual(stock["category"], "StreetLantern")
            self.assertEqual(stock["artId"], "ART-028")
            fbx = mesh(lamp["variant"])
            for slot, family in (("LanternFixturesClamp", "Fixture"), ("LanternEmissiveClamp", "LanternEmissive")):
                self.assertIn(fbx.material_names.index(slot), fbx.poly_material_indices)
                self.assertEqual(materials.binding(stock, slot)[1], family)

    def test_lantern_emission_uses_world_clock(self):
        import build_materials_vfx as core

        # Run the real paper emission recipe with a recording graph. This
        # checks the shader's weight input without booting the editor.
        graph = Mock()
        graph._mpc_param.side_effect = lambda material, collection, key: (collection, key)
        with patch.multiple(materials, create=True, graph=graph, ue=Mock(), st=Mock(), variation=Mock(), load=Mock()):
            materials.emission("fixture", core.MPC_PATH, "motion", "LanternEmissive", "paper")
        inputs, expression = graph._shader_math.call_args.args[3:5]
        self.assertEqual(inputs["Weight"], ("/Game/Core/MPC_MurimWorldState", "UrbanLightWeight"))
        self.assertIn("*Weight", expression.replace(" ", ""))

    def test_courier_replacement_ridge_saddles(self):
        # ART-022 already supplies the three 38 x 28 cm caps. A second
        # coplanar set over the shared roof would flicker on the approach.
        kit = mesh(self.lots["BLD_D3_039"]["design"])
        tile = kit.material_names.index("RoofTileWrap")
        indices = np.asarray(kit.render_polys)[np.asarray(kit.poly_material_indices) == tile]
        faces = np.asarray(kit.render_verts_m)[indices] * 100
        caps = faces[np.isclose(np.ptp(faces, axis=1), (38, 28, 0), atol=0.001).all(axis=1)]
        normals = np.cross(caps[:, 1] - caps[:, 0], caps[:, 2] - caps[:, 0])
        tops = caps[normals[:, 2] > 0]
        self.assertEqual(len(tops), 6)
        centers = (tops.min(axis=1) + tops.max(axis=1)) / 2
        self.assertTrue(np.allclose(centers[:, 1], 0, atol=0.001))
        self.assertEqual(sorted(Counter(np.round(centers[:, 0], 2)).values()), [2, 2, 2])

    def test_matched_ageing_plates(self):
        from PIL import Image

        root = ROOT / "Saved/Previews/ARCH-013"
        if not root.is_dir():
            self.skipTest("Local Wave 5 Cycles evidence is gitignored")
        rounds = sorted(p for p in root.glob("round_*") if p.is_dir())
        self.assertLessEqual(len(rounds), 2)
        # The first diagnostic pass exposed a dark world node. Compare
        # both states under the same calibrated sky in the second pass.
        pair = root / "round_2_matched"
        manifests = {}
        for state, stage in (("before", "functional_microdetail"), ("after", "aged_surfaces")):
            manifest = json.loads((pair / state / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual((manifest["device"], manifest["threads"], manifest["stage"]), ("CPU", 2, stage))
            manifests[state] = manifest["views"]

        cameras = zone.get_cycles_cameras()
        subjects = (
            "C01_GuildWest_Northbound", "C02_GuildWest_Southbound", "C03_BLD040_MundaneDoorway",
            "C04_BLD039_CourierCounter", "C05_CustomsTransferTransition", "Study_050cm",
            "Study_100cm", "Study_200cm", "Study_300cm", "CONN109_Micro_100cm", "BLD040_Desk_075cm",
        )
        for name in subjects:
            camera = cameras[name]
            for clock, weight in (("1100", 0), ("1830", 0.5), ("2300", 1)):
                key = f"{name}_{clock}"
                with self.subTest(plate=key):
                    frames = []
                    for state, views in manifests.items():
                        entry = views[key]
                        pose = entry["camera"]
                        self.assertEqual(tuple(pose["locationCm"]), camera["locationCm"])
                        self.assertEqual(tuple(pose["targetCm"]), camera["targetCm"])
                        self.assertEqual(pose["lensMm"], camera["lensMm"])
                        self.assertEqual(entry["weight"], weight)
                        self.assertEqual(entry["file"], key + ".png")
                        path = pair / state / (key + ".png")
                        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), entry["sha256"])
                        with Image.open(path) as image:
                            self.assertEqual(image.format, "PNG")
                            self.assertGreaterEqual(min(image.size), 540)
                            frames.append(np.asarray(image.convert("RGB")))
                    self.assertEqual(frames[0].shape, frames[1].shape)
                    if name.startswith("Study_"):
                        self.assertFalse(np.array_equal(*frames), key)
                    if clock == "2300":
                        self.assertLessEqual(float(np.mean(frames[1].max(axis=2) == 255)), 0.25)

    def test_cameras_study_distances_and_cycles_budget(self):
        cams = zone.get_cycles_cameras()
        roles = {v["role"] for v in cams.values()}
        self.assertTrue(
            {"baseline_overview", "approach", "reverse", "threshold", "detail_0_5m", "detail_1m", "detail_2_3m", "dusk_1830", "night_2300"}
            <= roles
        )
        # Verify 4-distance Z1_GuildWest study views aimed at BLD_D3_039 Counter top [-2048.3, -21240.9, 624.0].
        study_target = (-2048.3, -21240.9, 624.0)
        for cam_id, expected_cm in (
            ("Study_050cm", 50.0),
            ("Study_100cm", 100.0),
            ("Study_200cm", 200.0),
            ("Study_300cm", 300.0),
        ):
            self.assertIn(cam_id, cams)
            self.assertEqual(tuple(cams[cam_id]["targetCm"]), study_target)
            dist_xy = math.dist(cams[cam_id]["locationCm"][:2], study_target[:2])
            self.assertAlmostEqual(dist_xy, expected_cm, delta=5.0)
        for close_cam in ("BLD039_Banner_Close", "BLD040_Study_050cm", "BLD040_Desk_075cm", "CONN109_Micro_100cm"):
            self.assertIn(close_cam, cams)

        previews = ROOT / "Saved/Previews/ARCH-009"
        if not previews.is_dir():
            self.skipTest("Local Cycles plates are gitignored and absent in fresh checkouts")
        rounds = sorted(p for p in previews.iterdir() if p.is_dir() and p.name.startswith("round_"))
        self.assertLessEqual(len(rounds), 2, f"Exceeded 2-round offline render budget: {[p.name for p in rounds]}")
        self.assertEqual([p.name for p in rounds], ["round_1_before", "round_2_after"])

        m1 = json.loads((previews / "round_1_before/manifest.json").read_text(encoding="utf-8"))
        m2 = json.loads((previews / "round_2_after/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual((m2["device"], m2["threads"]), ("CPU", 2))
        self.assertEqual(m2.get("stage"), "functional_microdetail")

        required_views = (
            "Study_050cm",
            "Study_100cm",
            "Study_200cm",
            "Study_300cm",
            "BLD039_Banner_Close",
            "BLD039_Upper_Cabinet",
            "BLD040_Study_050cm",
            "BLD040_Desk_075cm",
            "BLD040_Inside",
            "CONN109_Micro_100cm",
            "BLD051_TeaWeigh_100cm",
            "BLD054_Workshop_100cm",
            "BLD055_Counting_100cm",
            "BLD041_Kiosk_100cm",
            "C01_GuildWest_Northbound",
            "C02_GuildWest_Southbound",
            "C03_BLD040_MundaneDoorway",
            "C04_BLD039_CourierCounter",
            "C05_CustomsTransferTransition",
        )
        changed_required = {
            "Study_050cm",
            "Study_100cm",
            "Study_200cm",
            "Study_300cm",
            "BLD039_Banner_Close",
            "BLD039_Upper_Cabinet",
            "BLD040_Study_050cm",
            "BLD040_Desk_075cm",
            "CONN109_Micro_100cm",
            "BLD054_Workshop_100cm",
            "BLD055_Counting_100cm",
            "BLD041_Kiosk_100cm",
        }
        for view_id in required_views:
            self.assertIn(view_id, m2["views"], view_id)
            path = previews / "round_2_after" / m2["views"][view_id]["file"]
            raw = path.read_bytes()
            self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n", view_id)
            w, h = struct.unpack(">II", raw[16:24])
            self.assertGreaterEqual(min(w, h), 540, view_id)
            self.assertEqual(hashlib.sha256(raw).hexdigest(), m2["views"][view_id]["sha256"], view_id)
            if view_id in changed_required and view_id in m1["views"]:
                self.assertNotEqual(m1["views"][view_id]["sha256"], m2["views"][view_id]["sha256"], view_id)

        critique = (previews / "critique_log.md").read_text(encoding="utf-8")
        self.assertIn("Round 1", critique)
        self.assertIn("Round 2", critique)


if __name__ == "__main__":
    unittest.main(verbosity=2)
