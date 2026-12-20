"""T-TOOL-29. Resolve D5 in memory before the shared ARCH-021 export."""

from __future__ import annotations

import hashlib
import itertools
import json
from pathlib import Path
import sys
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / name) for name in ("dcc", "art", "ue_import")]

import build_shuangjin_interiors as interiors
from build_shuangjin_kits import door_mount
import build_shuangjin_scenes as scenes
from import_shuangjin_assets import Plan
import regions.shuangjin as hooks
from regions.shuangjin import d5 as d5_hooks
from regions.shuangjin.d5 import PROTECTED_D5_IDS, subzone_a, subzone_b
import shuangjin_common as sj
from test_shuangjin_d5_a import _bvh_tris_intersect, _world_tris
from test_shuangjin_sites import feet, landscape, mesh, surface, triangles

PITCHES = ("STL_D5_025", "STL_D5_026", "SCN_D5_45", "SCN_D5_46", "SCN_D5_47")
FROZEN = {
    "SM_Conn_CourtyardWall_05": "a97e1748f615b2ed3df69040c8976042e673d80cca60985060fd707d8d558864",
    "SM_Conn_OverheadSpan_05": "29434c998da96a8a6ece6ee8f6d39af3892d3a2a04ac7ef7577a4a76198ba9c7",
}


def digest(rows):
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


def resolve_pitches(layout, catalog, terrain):
    """Use the production reservation order through the north and loom approaches."""
    lots, links, parts = ({r["id"]: r for r in layout[k]} for k in ("Lots", "Links", "Connectives"))
    spec = hooks.collect_stall_and_scene_specs(layout, terrain)
    context = catalog, lots, links, parts, layout["DistrictById"], terrain, spec
    space = scenes.reservations(layout, catalog)
    rows = {}
    for seed in layout["Stalls"] + layout["Scenes"]:
        key = seed["id"]
        if "_D5_" not in key:
            continue
        # Southern crest scenes are outside the two bands, with no shared pitches.
        if key.startswith("SCN_") and seed["centerCm"][1] >= -3200:
            continue
        rows[key] = scenes.resolve(seed, context, space)
    stock = {key + "_Stock" for key in spec["stalls"]}
    scenes.back_stock(list(rows.values()), links, space, catalog, terrain, spec, spec["ground_bearings"], stock)
    return rows


def build_plan(layout, catalog, pitches):
    """Exercise the same support and local-to-world transforms as the import plan."""
    plan = Plan(layout, catalog)
    plan.add(5, "Street_D5", "D5", "SM_Street_D5_Connections", (0, 0, 0), 0)
    for row in layout["Lots"] + layout["Connectives"]:
        key = row["id"]
        if "_D5_" in key:
            plan.add(5, key, key, row["design"], row["centerCm"], row["yawDeg"])
    for key in PITCHES:
        row = pitches[key]
        for item in row["items"] + row.get("backStock", []):
            stock = "locationCm" in item
            plan.add(5, item["id"], key, item["variant"], item.get("locationCm", row["centerCm"]),
                     row["workYawDeg"] if stock else row["yawDeg"], item.get("offsetCm", (0, 0, 0)),
                     item["yawDeg"], item["supportId"], item["layer"])
    rooms = _populate_rooms(plan, layout, catalog)
    for zone in (subzone_a, subzone_b):
        zone.build_site_items(plan)
    return plan, rooms


def _populate_rooms(plan, layout, catalog):
    rooms = {}
    recipes = hooks.collect_room_specs(layout)
    for space in layout["Spaces"]:
        owner = space["buildingId"]
        if not owner.startswith("BLD_D5_") or not (int(owner[-3:]) <= 52 or owner == "BLD_D5_111"):
            continue
        key = space["id"]
        lot = plan.lots[owner]
        items = recipes[key](space, lot, catalog)
        rooms[key] = space, items
        center = sj.transform_cm(space["anchorCm"], lot["centerCm"], lot["yawDeg"])
        for item in items:
            support = item["supportId"]
            plan.add(5, key + "_" + item["id"], owner, item["variant"], center,
                     lot["yawDeg"] + space["yawDeg"], item["offsetCm"], item["yawDeg"],
                     "Ground" if support == "Ground" else key + "_" + support, item["layer"], key, True)
    return rooms


def _door_sweep_hits(door, rules, prop_tris):
    """Test exact 3D triangle intersection between a working door leaf sweep and a stoop prop."""
    mount, dyaw = door_mount(door, rules)
    rule = rules[door["variant"]]
    leaf = mesh("SM_Door_" + door["variant"] + "_01")
    for t in np.linspace(0.0, 1.0, 41):
        travel = t * door["hingeSign"]
        if door["variant"] == "SlidingLattice":
            poses = ((travel * rule["slideDistanceCm"], 0.0),)
        else:
            ang = travel * rule["openAngleDeg"]
            poses = ((0.0, ang),) if door["variant"] == "SingleHinged" else (
                (0.0, ang), (rule["clearWidthCm"], 180.0 - ang)
            )
        for off, turn in poses:
            piv = sj.transform_cm((off, 0.0, 0.0), mount, dyaw)
            if _bvh_tris_intersect(_world_tris(leaf, piv, dyaw + turn, 0.0), prop_tris):
                return True
    return False


def _surface_error(rim, terrain, faces):
    land = landscape(terrain, rim).max(axis=0)
    probes = rim.copy()
    probes[:, 2] = land
    z = np.maximum(land, surface(faces, probes, 200))
    return float(np.max(abs(rim[:, 2] - z)))


class HutongCraft(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.terrain = scenes.terrain()
        cls.pitches = resolve_pitches(cls.layout, cls.catalog, cls.terrain)
        cls.plan, cls.rooms = build_plan(cls.layout, cls.catalog, cls.pitches)
        cls.rows = cls.plan.rows
        cls.outdoor = [r for key, r in cls.rows.items()
                       if key.startswith(("Hutong_", "LoomSteps_")) or r["ownerId"] in PITCHES]

    def test_frozen_3a_and_odd_stall_sha256(self):
        for name, expected in FROZEN.items():
            path = ROOT / "Staging/Meshes/Shuangjin/Connectives" / (name + ".fbx")
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), expected, name)
        for zone in (subzone_a, subzone_b):
            spec = zone.build_stall_and_scene_specs(self.layout)
            for group in spec.values():
                self.assertTrue(PROTECTED_D5_IDS.isdisjoint(group))
        odd = [self.pitches[f"STL_D5_{i:03}"] for i in range(1, 14, 2)]
        self.assertTrue(all(row["hubId"] == "HUB_D5_01" for row in odd))
        # Includes actual work transforms, stock and supported children at ce417359.
        self.assertEqual(digest(odd), "c760fd3d887ba0ba49b57a2b5b669b814a6f38c3a889c3f539396f461419d75a")
        self.assertFalse(any(r["ownerId"] == "CONN_D5_011" and r["id"] != "CONN_D5_011"
                             for r in self.rows.values()))
        self.assertEqual(self.rows["BLD_D5_045"]["locationCm"], [20250, -16150, 1760])

    def test_cottage_and_legacy_rooms(self):
        owners = {s["buildingId"] for s, _ in self.rooms.values()}
        self.assertEqual(owners, {f"BLD_D5_{n:03}" for n in range(1, 53)} | {"BLD_D5_111"})
        self.assertEqual(self.rows["BLD_D5_111"]["locationCm"], [22800, -27100, 2006])
        for key, (space, items) in self.rooms.items():
            with self.subTest(room=key):
                lot = self.plan.lots[space["buildingId"]]
                full = list(items)
                if lot["id"] == "BLD_D5_111":
                    self.assertTrue({"CuttingBench", "Tools", "Cot", "Supper"} <= {r["id"] for r in items})
                else:
                    task = self.rows[key + "_LastTask"]
                    self.assertTrue(task["shelteredInterior"])
                    if not any(i["id"] == "LastTask" for i in items):
                        parent = task["supportId"].removeprefix(key + "_")
                        table = next(i for i in items if i["id"] == parent)
                        full.append(interiors.on_top(dict(table, topCm=task["offsetCm"][2]),
                                                     "LastTask", task["variant"], task["offsetCm"][:2]))
                if space["hasOpenFrontCounter"]:
                    self.assertIn(key + "_Counter", self.rows)
                interiors.validate(full, space, self.catalog, lot)

    def test_room_contact_and_cottage_fixture(self):
        cottage = "BLD_D5_111"
        space, items = self.rooms[cottage + "_Sp_01"]
        door = next(r for r in self.layout["Doors"] if r["buildingId"] == cottage)
        for n in range(1, 7):
            lamp = f"SM_Light_InteriorLamp_{n:02}"
            self.assertIsNotNone(self.plan.floor_fixture(space, lamp, door, items))
        by_support = {}
        for key, row in self.rows.items():
            if row["spaceId"] and row["supportId"] != "Ground":
                by_support.setdefault(row["supportId"], []).append((key, row))
        for key, row in self.rows.items():
            if not row["spaceId"] or row["supportId"] == "Ground":
                continue
            if row["ownerId"] != cottage and not key.endswith(("_LastTask", "_Keepsake")):
                continue
            parent = self.rows[row["supportId"]]
            top = _world_tris(mesh(parent["variant"]), parent["locationCm"], parent["yawDeg"])
            rim = feet(row)
            self.assertLessEqual(float(np.max(abs(rim[:, 2] - surface(top, rim, 2)))), 1.0, key)
            lifted = _world_tris(mesh(row["variant"]), row["locationCm"], row["yawDeg"], 0.01)
            self.assertFalse(_bvh_tris_intersect(lifted, top), key)
            for sib_key, sib in by_support[row["supportId"]]:
                if sib_key == key:
                    continue
                sib_tris = _world_tris(mesh(sib["variant"]), sib["locationCm"], sib["yawDeg"], 0.01)
                self.assertFalse(_bvh_tris_intersect(lifted, sib_tris), (key, sib_key))

    def test_pitch_stock_shrine_and_curb_clearance(self):
        for key in PITCHES:
            row = self.pitches[key]
            self.assertGreaterEqual(row["walkLaneClearCm"], 200)
            self.assertGreaterEqual(sum(i["supportId"] != "Ground" for i in
                                        row["items"] + row.get("backStock", [])), 3, key)
        self.assertTrue(self.pitches["STL_D5_025"]["steamSource"])
        self.assertEqual(self.rows["LoomSteps_Censer"]["motionIds"].count("M12"), 1)
        self.assertEqual(self.rows["Hutong_021_SplitCane"]["supportId"], "Hutong_021_Bench")
        self.assertEqual(self.rows["LoomSteps_Lamp"]["supportId"], "Street_D5")
        shrine = self.rows["CONN_D5_117"]
        sw, sd, _ = self.catalog[shrine["variant"]]["spanCm"]
        loom = next(t for t in self.layout["Links"] if t["id"] == "LNK_D5_CentralLoomSteps")
        for row in self.outdoor:
            if row["ownerId"] == shrine["id"]:
                w, d, _ = self.catalog[row["variant"]]["spanCm"]
                self.assertFalse(scenes.overlaps(scenes.box((0, 0), sw, sd, 0),
                                                 scenes.box(row["offsetCm"], w, d, row["yawDeg"])))
                self._assert_clears_link(row, loom)
        self._check_stoop_clearances()

    def _assert_clears_link(self, row, link):
        w, d, _ = self.catalog[row["variant"]]["spanCm"]
        for start, end in itertools.pairwise(p[:2] for p in link["pointsCm"]):
            delta = np.subtract(end, start)
            lane = scenes.box(np.add(start, end) / 2, np.linalg.norm(delta), 200,
                              np.degrees(np.arctan2(delta[1], delta[0])))
            self.assertFalse(scenes.overlaps(scenes.box(row["locationCm"], w, d, row["yawDeg"]), lane), row["id"])

    def _check_stoop_clearances(self):
        links = {t["id"]: t for t in self.layout["Links"]}
        doors_by_bld = {}
        for door in self.layout["Doors"]:
            doors_by_bld.setdefault(door["buildingId"], []).append(door)
        rules = self.layout["DoorsIndex"]["variants"]
        for settings in (subzone_a.NORTH_STOOPS, subzone_b.MID_STOOPS):
            self.assertEqual({label for _, label, *_ in settings}, {"Pickles", "Bamboo", "Blind", "Bench"})
            for n, label, _, offset, turn in settings:
                key = f"Hutong_{n:03}_{label}"
                row = self.rows[key]
                w, d, _ = self.catalog[row["variant"]]["spanCm"]
                self.assertFalse(scenes.overlaps(scenes.box(offset, w, d, turn),
                                                 scenes.box((0, 0), 200, 1500, 0)), key)
                lot = self.plan.lots[row["ownerId"]]
                self._assert_clears_link(row, links[lot["streetLinkId"]])
                prop_tris = _world_tris(mesh(row["variant"]), row["locationCm"], row["yawDeg"], 0.0)
                for door in doors_by_bld.get(row["ownerId"], ()):
                    self.assertFalse(_door_sweep_hits(door, rules, prop_tris), (door["doorId"], key))

    def test_reloaded_support_rims_and_lifted_bvh(self):
        street = dict(triangles(mesh("SM_Street_D5_Connections")))
        placed = {}
        for row in self.outdoor:
            key = row["id"]
            rim = feet(row)
            base = row["supportId"]
            grounded = base in ("Street_D5", "Ground")
            with self.subTest(contact=key):
                if grounded:
                    self.assertLessEqual(_surface_error(rim, self.terrain, street["visible"]), 1.0, "visible")
                    if not key.startswith("LoomSteps_"):
                        self.assertLessEqual(_surface_error(rim, self.terrain, street["collision"]), 1.0, "collision")
                else:
                    z = surface(placed[base], rim, 2)
                    self.assertLessEqual(float(np.max(abs(rim[:, 2] - z))), 1.0)
            placed[key] = _world_tris(mesh(row["variant"]), row["locationCm"],
                                      row["yawDeg"], 0 if grounded else 0.01)
            if key.startswith("Hutong_"):
                shell = self.rows[row["ownerId"]]
                facade = _world_tris(mesh(shell["variant"]), shell["locationCm"], shell["yawDeg"])
                self.assertFalse(_bvh_tris_intersect(placed[key] + (0, 0, 0.01), facade), key)
        for first, second in itertools.combinations(placed, 2):
            if np.linalg.norm(np.subtract(self.rows[first]["locationCm"], self.rows[second]["locationCm"])) < 350:
                self.assertFalse(_bvh_tris_intersect(placed[first], placed[second]), (first, second))

    def test_repeat_placement_export(self):
        again = resolve_pitches(self.layout, self.catalog, self.terrain)
        plan, _ = build_plan(self.layout, self.catalog, again)
        self.assertEqual(digest(self.rows), digest(plan.rows))

    def test_cycles_coverage(self):
        d5_cams = d5_hooks.collect_cycles_cameras()
        self.assertIn("D5_C1_OverviewNW", d5_cams)
        cams_a = subzone_a.get_cycles_cameras()
        cams_b = subzone_b.get_cycles_cameras()
        self.assertTrue(set(cams_a).isdisjoint(cams_b))
        cameras = {**cams_a, **cams_b}
        for d_key, mod in hooks.iter_districts():
            if d_key != "d5":
                self.assertTrue(set(cameras).isdisjoint(mod.collect_cycles_cameras()), d_key)
        self.assertEqual(cameras["D5_C1_OverviewNW"]["locationCm"], (8778.5, -16590.0, 8342.4))
        self.assertEqual(cameras["D5_C1_OverviewNW"]["targetCm"], (19218.5, -6150.0, 2017.4))
        self.assertIn("A_CaretakerThreshold", cameras)
        self.assertIn("B_LoomShuttles", cameras)
        folder = ROOT / "Saved/Previews/ARCH-016"
        if not folder.is_dir():
            self.skipTest("Local CPU Cycles evidence is gitignored")
        batches = ("round1/day", "round1/dusk", "round2/day", "round2/night")
        for batch in batches:
            for name in ("D5_C1_OverviewNW", "A_CaretakerThreshold", "B_Shrine"):
                with Image.open(folder / batch / (name + ".png")) as image:
                    self.assertEqual(image.size, (1024, 1024))
                    image.verify()
        verdicts = (folder / "critique_log.md").read_text(encoding="utf-8")
        for batch in batches:
            self.assertIn(batch, verdicts)


if __name__ == "__main__":
    unittest.main()
