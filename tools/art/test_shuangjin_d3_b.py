"""T-TOOL-25. Silver Exchange geometry and placement contracts, without UE."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / folder) for folder in ("dcc", "art", "ue_import")]

import build_shuangjin_interiors as rooms
import build_shuangjin_scenes as scenes
import shuangjin_common as sj
from import_shuangjin_assets import Plan
from lint_art import check_connective, inspect_fbx_extended, passage_blocked
from regions.shuangjin import d3
from regions.shuangjin.d3 import subzone_b as zone
from test_shuangjin_d5_foundation import h16_diagonals_cm, ray_top_z


def hull_bounds(*meshes):
    points = np.array([pts for mesh in meshes for pts, _ in mesh.collision_hulls.values()])*100
    return points.min(axis=1), points.max(axis=1)


def supported_corners(local, parent, triangles):
    """Transform each child foot into the actual parent top, including turned desks."""
    edges = np.roll(triangles, -1, axis=1)-triangles
    for x in (local[0], local[3]):
        for y in (local[1], local[4]):
            foot = sj.local_cm((x, y, local[2]), parent["offsetCm"], parent["yawDeg"])
            delta = np.asarray(foot[:2])-triangles
            cross = edges[:, :, 0]*delta[:, :, 1]-edges[:, :, 1]*delta[:, :, 0]
            if not (cross >= -.001).all(axis=1).any():
                return False
    return True


def fit_district(layout, catalog, heights):
    """Reserve protected pitches first, in the D3 compiler's actual order."""
    lots, links, conns = ({r["id"]: r for r in layout[key]} for key in ("Lots", "Links", "Connectives"))
    hooks = d3.collect_stall_and_scene_specs(layout, heights)
    context = catalog, lots, links, conns, layout["DistrictById"], heights, hooks
    space = scenes.reservations(layout, catalog)
    rows = [scenes.resolve(seed, context, space) for group in ("Stalls", "Scenes")
            for seed in layout[group] if layout["DistrictById"][seed["id"]] == 3]
    scenes.back_stock(rows, links, space, catalog, heights, hooks,
                      hooks["ground_bearings"], {key+"_Stock" for key in hooks["stalls"]})
    return {r["id"]: r for r in rows}


class SilverExchange(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.lots = {lot["id"]: lot for lot in cls.layout["Lots"]}
        cls.meshes = {key: inspect_fbx_extended(ROOT / cls.catalog[key]["mesh"])
                      for key in zone.OWNED_LANDMARKS + zone.OWNED_CONNECTIVES}
        cls.outer, cls.inner, cls.arch, cls.curb = cls.meshes.values()

    def test_catalog_and_budgets(self):
        for (key, mesh), budget in zip(self.meshes.items(), (120000, 120000, 65000, 25000), strict=True):
            with self.subTest(key=key):
                stock = self.catalog[key]
                self.assertLessEqual(len(mesh.render_polys), budget)
                self.assertEqual(mesh.material_names, stock["slots"])
                self.assertLessEqual(len(mesh.material_names), 6)
                self.assertEqual(set(mesh.poly_material_indices), set(range(len(stock["slots"]))))
                self.assertTrue(mesh.collision_hulls)
                vertices = np.asarray(mesh.render_verts_m)*100
                span = np.ptp(vertices, axis=0)
                tolerance = np.maximum(1, np.array(stock["spanCm"])*.01)
                self.assertTrue(np.all(abs(span-stock["spanCm"]) <= tolerance), span)
                for name, point in stock["sockets"].items():
                    np.testing.assert_allclose(mesh.sockets_cm[f"SOCKET_{key}_{name}"], point, atol=.01)

    def test_arch_and_open_tree_pit(self):
        key = zone.OWNED_CONNECTIVES[0]
        sites = {r["id"] for r in self.layout["Connectives"] if r["design"] == key}
        self.assertEqual(sites, {"CONN_D1_090", "CONN_D3_101", "CONN_D3_103", "CONN_D4_115", "CONN_D6_120"})
        self.assertEqual(check_connective(self.arch, self.catalog[key], self.layout), [])
        vertices = np.asarray(self.arch.render_verts_m)*100
        np.testing.assert_allclose(vertices.min(0), (-300, -120, -40), atol=.01)
        np.testing.assert_allclose(vertices.max(0), (300, 120, 580), atol=.01)
        self.assertFalse(passage_blocked(self.arch, (0, 0, 0), 200, 420, along_x=True))
        self.assertGreaterEqual(vertices[abs(vertices[:, 1]) < 100, 2].min(), 419.999)
        lo, hi = hull_bounds(self.curb)
        self.assertEqual(len(lo), 4)
        self.assertFalse(((lo[:, :2] < 119.99) & (hi[:, :2] > -119.99)).all(axis=1).any())
        v = np.asarray(self.curb.render_verts_m)*100
        soil = np.array(self.curb.render_polys)[np.array(self.curb.poly_material_indices) == 2]
        self.assertAlmostEqual(v[soil, 2].max(), 41, places=3)
        plan = Plan(self.layout, self.catalog)
        seed = next(r for r in self.layout["Connectives"] if r["id"] == "CONN_D3_047")
        row = plan.add(3, seed["id"], seed["id"], seed["design"], seed["centerCm"], seed["yawDeg"])
        zone.build_site_items(plan)
        self.assertEqual(seed["centerCm"], [3580, -24100, 622])
        self.assertEqual(sj.transform_cm(row["offsetCm"], seed["centerCm"], 0), row["locationCm"])
        heights = scenes.terrain()
        x, y, z = row["locationCm"]
        for dx in (-140, 0, 140):
            for dy in (-140, 0, 140):
                for h in h16_diagonals_cm(heights, x+dx, y+dy):
                    self.assertLessEqual(abs(z-h), 1)

    def test_guildhall_flight_doors_and_skirts(self):
        for mesh, y in ((self.outer, -1100), (self.inner, -200)):
            self.assertFalse(passage_blocked(mesh, (0, y, 0), 160, 250))
        lo, hi = hull_bounds(self.inner, self.outer)
        treads = ((abs(lo[:, 0]+1210) < .01) & (abs(hi[:, 0]+978) < .01))
        levels = np.sort(hi[treads, 2])
        self.assertEqual(len(levels), 24)
        np.testing.assert_allclose(np.diff(np.r_[0, levels]), 17.5, atol=.01)
        np.testing.assert_allclose(np.sort(lo[treads, 1]), np.arange(40, 808, 32), atol=.01)
        for y, z in zip(range(56, 808, 32), levels, strict=True):
            inside = (lo[:, 1] < y) & (hi[:, 1] > y) & (lo[:, 0] < -994) & (hi[:, 0] > -1194)
            self.assertFalse((inside & (hi[:, 2] > z+.01) & (lo[:, 2] < z+320-.01)).any(), y)
        vertices = np.array(self.inner.render_verts_m)*100
        for axis, edge in ((0, 1290), (0, -1290), (1, 1090), (1, -1090)):
            border = vertices[abs(vertices[:, axis]-edge) < .01]
            self.assertTrue(np.any(border[:, 2] <= -24))
            self.assertTrue(np.any(border[:, 2] >= 24))

    def test_three_layers_hall_bearings_and_counters(self):
        @lru_cache(None)
        def shell(key):
            mesh = inspect_fbx_extended(ROOT / self.catalog[key]["mesh"])
            return mesh, hull_bounds(mesh)

        @lru_cache(None)
        def top(key):
            stock = self.catalog[key]
            mesh = inspect_fbx_extended(ROOT / stock["mesh"])
            tris = np.asarray(mesh.render_verts_m)[np.asarray(mesh.render_polys)]*100
            return tris[(abs(tris[:, :, 2]-stock["spanCm"][2]) < .001).all(axis=1), :, :2]

        recipes = zone.build_room_specs(self.layout)
        east = {r["id"] for r in self.layout["Lots"]
                if r["id"].startswith("BLD_D3_") and r["centerCm"][0] > 0}
        spaces = [s for s in self.layout["Spaces"] if s["buildingId"] in east | {"LM_PortGuildhall"}]
        self.assertEqual(set(recipes), {s["id"] for s in spaces})
        self.assertEqual(len(recipes), 72)
        self.assertEqual(sum(s["buildingId"] not in sj.RIM_FITTINGS for s in spaces), 64)
        occupied = {}
        guild_bounds = hull_bounds(self.outer, self.inner)
        for space in spaces:
            key, owner = space["id"], space["buildingId"]
            lot = self.lots[owner]
            items = recipes[key](space, lot, self.catalog)
            rooms.validate(items, space, self.catalog, lot)
            parents = {obj["id"]: obj for obj in items}
            lo, hi = guild_bounds if owner == zone.GUILD else shell(lot["design"])[1]
            if space["hasOpenFrontCounter"]:
                self.assertTrue({"Counter", "Shelves", "WorkBench", "TradeLamp"} <= {i["id"] for i in items})
            for obj in items:
                bounds = rooms.envelope(obj, self.catalog)
                box = np.add(bounds, space["anchorCm"]*2)
                self.assertFalse(any(rooms.overlaps(box, other) for other in occupied.setdefault(owner, [])), key)
                occupied[owner].append(box)
                hits = ((lo < box[3:]-.001) & (hi > box[:3]+.001)).all(axis=1)
                self.assertFalse(hits.any(), (key, obj["id"], lo[hits]))
                if owner == zone.GUILD:
                    for sweep in ((-224, -1286, 0, 224, -914, 320), (-260, -252, 0, 260, -148, 320)):
                        self.assertFalse(rooms.overlaps(box, sweep), key)
                if obj["supportId"] != "Ground":
                    parent = parents[obj["supportId"]]
                    self.assertTrue(supported_corners(bounds, parent, top(parent["variant"])), (key, obj["id"]))
                elif obj["id"] == "TradeLamp":
                    self.assertTrue(rooms.lamp_bears_on_soffit(shell(lot["design"])[0], obj["offsetCm"]), key)
                else:
                    for x in box[[0, 3]]:
                        for y in box[[1, 4]]:
                            inside = ((lo[:, :2]-.001 <= (x, y)) & (hi[:, :2]+.001 >= (x, y))).all(axis=1)
                            self.assertTrue((inside & (abs(hi[:, 2]-box[2]) < .01)).any(), (key, x, y))

    def test_ring_support_stock_and_protected_routes(self):
        hooks = zone.build_stall_and_scene_specs(self.layout)
        relocated = {f"STL_D3_{n:03}" for n in range(2, 17, 2)}
        self.assertEqual(set(hooks["stalls"]), relocated | {f"STL_D3_{n:03}" for n in range(20, 27)})
        self.assertEqual(set(hooks["scenes"]), {f"SCN_D3_{n}" for n in range(18, 29)})
        self.assertTrue(d3.PROTECTED_D3_IDS.isdisjoint(hooks["stalls"]))
        self.assertTrue(d3.FROZEN_D3_FBXS.isdisjoint(self.meshes))
        heights = scenes.terrain()
        fitted = fit_district(self.layout, self.catalog, heights)
        street = inspect_fbx_extended(ROOT / self.catalog["SM_Street_D3_Connections"]["mesh"])
        tris = np.asarray(street.render_verts_m)[np.asarray(street.render_polys)]*100
        lo, hi = tris.min(axis=1), tris.max(axis=1)
        self.assertEqual({fitted[key]["hubId"] for key in relocated}, {"HUB_D3_02"})
        self.assertEqual(len({fitted[key]["workYawDeg"] for key in relocated}), 8)
        self.assertIn("steamSourceCm", fitted["STL_D3_022"])
        angles = set()
        for key in hooks["stalls"] | hooks["scenes"]:
            row = fitted[key]
            self.assertGreaterEqual(row["walkLaneClearCm"], 200)
            if key in hooks["stalls"]:
                self.assertEqual(row["items"][0]["variant"], row["design"])
                self.assertTrue(row.get("backStock") or len(row["items"]) >= 4, key)
            for group in ("items", "backStock"):
                articles = {}
                for obj in row.get(group, []):
                    x, y, z = obj.get("locationCm") or sj.transform_cm(
                        obj["offsetCm"], row["centerCm"], row["yawDeg"])
                    w, d, h = self.catalog[obj["variant"]]["spanCm"]
                    angle = obj["yawDeg"] + (row["yawDeg"] if group == "items" else row["workYawDeg"])
                    rect = scenes.box((x, y), w, d, angle)
                    for bottom, top, other in articles.values():
                        if bottom < z+h and z < top:
                            self.assertFalse(scenes.overlaps(rect, other), obj["id"])
                    if obj["supportId"] == "Ground":
                        pave = ray_top_z(tris, lo, hi, x, y, z+60)
                        levels = list(h16_diagonals_cm(heights, x, y))
                        if pave is not None:
                            levels.append(pave)
                        self.assertLessEqual(min(abs(z-l) for l in levels), 1, obj["id"])
                    else:
                        self.assertEqual(z, articles[obj["supportId"]][1], obj["id"])
                        if angle != row["workYawDeg"]:
                            angles.add(key)
                    articles[obj["id"]] = z, z+h, rect
        self.assertGreaterEqual(len(angles), 8)

    def test_lantern_soffits_and_motion(self):
        plan = Plan(self.layout, self.catalog)
        for key in zone.OWNED_LANDMARKS:
            plan.add(3, key, zone.GUILD, key, self.lots[zone.GUILD]["centerCm"], 0)
        arch = next(r for r in self.layout["Connectives"] if r["id"] == "CONN_D3_103")
        plan.add(3, arch["id"], arch["id"], arch["design"], arch["centerCm"], arch["yawDeg"])
        zone.build_site_items(plan)
        lamps = [r for r in plan.rows.values() if r["layer"] == "Fixture"]
        self.assertEqual(len(lamps), 12)
        for lamp in lamps:
            frame = plan.rows[lamp["supportId"]]
            self.assertIn("M04", lamp["motionIds"])
            self.assertTrue(rooms.lamp_bears_on_soffit(self.meshes[frame["variant"]], lamp["offsetCm"]),
                            lamp["id"])
            if frame["id"] == arch["id"]:
                self.assertGreaterEqual(lamp["offsetCm"][2]-self.catalog[lamp["variant"]]["spanCm"][2], 420)

        surfaces = {}
        for row in plan.rows.values():
            if row["layer"] not in ("Functional", "Incidental"):
                continue
            key = plan.rows[row["supportId"]]["variant"]
            if key not in surfaces:
                mesh = self.meshes.get(key) or inspect_fbx_extended(ROOT / self.catalog[key]["mesh"])
                tris = np.asarray(mesh.render_verts_m)[np.asarray(mesh.render_polys)]*100
                surfaces[key] = tris, tris.min(axis=1), tris.max(axis=1)
            x, y, z = row["offsetCm"]
            bearing = ray_top_z(*surfaces[key], x, y, z+1)
            self.assertIsNotNone(bearing, row["id"])
            self.assertLessEqual(abs(z-bearing), 1, row["id"])

    def test_review_cameras_and_local_evidence(self):
        cameras = zone.get_cycles_cameras()
        anchor = cameras["D3_C4_SubZone_B"]
        self.assertEqual(anchor["locationCm"], (1200, -25100, 988))
        self.assertEqual(anchor["targetCm"], (2600, -24200, 828))
        self.assertTrue({"EntranceCourt", "ReceptionHall", "AdminOffices", "CouncilChamber"} <= cameras.keys())
        # Evidence is intentionally local. CI worktrees do not ship preview files.
        preview = ROOT / "Saved/Previews/ARCH-012"
        if preview.is_dir():
            for cycle in range(1, 5):
                folder = preview / f"cycle_{cycle}"
                record = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
                self.assertEqual((record["device"], record["threads"]), ("CPU", 2))
                self.assertTrue((folder / "D3_C4_SubZone_B.png").is_file())
                if cycle in (1, 3):
                    for name in cameras:
                        self.assertTrue((folder / (name+".png")).is_file(), name)
                self.assertTrue(record["verdict"].strip())


if __name__ == "__main__":
    unittest.main()
