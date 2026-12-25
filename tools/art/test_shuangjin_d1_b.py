"""T-TOOL-19. Refit D1 only, from live hooks and reloaded centimeter FBXs."""

from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / folder) for folder in ("dcc", "art", "ue_import")]

import build_shuangjin_interiors as rooms
import build_shuangjin_scenes as scenes
import import_shuangjin_assets as importer
import shuangjin_common as sj
from lint_art import inspect_fbx_extended, touches_surface
from regions.shuangjin import d1
from regions.shuangjin.d1 import subzone_b as zone
from test_shuangjin_d5_foundation import h16_diagonals_cm, ray_top_z
from test_shuangjin_sites import closed_shell, feet, landscape, placements, surface, triangles, world

PAVILION = "SM_Conn_MarketArcade_11"


def digest(rows):
    return sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


def original_pitch(row):
    return row.get("hubId") == "HUB_D1_01" and int(row["id"][-3:]) <= 36


def fit_district(layout, catalog, terrain, specs):
    lots, links, conns = ({r["id"]: r for r in layout[k]} for k in ("Lots", "Links", "Connectives"))
    context = catalog, lots, links, conns, layout["DistrictById"], terrain, specs
    space = scenes.reservations(layout, catalog)
    rows = [scenes.resolve(seed, context, space) for k in ("Stalls", "Scenes")
            for seed in layout[k] if layout["DistrictById"][seed["id"]] == 1]
    scenes.back_stock(rows, links, space, catalog, terrain, specs, specs["ground_bearings"],
                      {key + "_Stock" for key in specs["stalls"]})
    return rows


def ground_bearing_range(terrain, street_mesh, verts_cm, pos, yaw):
    faces = np.array(street_mesh.render_verts_m)[np.array(street_mesh.render_polys)] * 100
    lo, hi = faces.min(1), faces.max(1)
    feet = verts_cm[verts_cm[:, 2] < 0.05]
    world = [sj.transform_cm(v, pos, yaw) for v in feet]
    low, high = np.min(world, axis=0), np.max(world, axis=0)
    near = ((lo[:, :2] <= high[:2]) & (hi[:, :2] >= low[:2])).all(1)
    local = faces[near], lo[near], hi[near]
    base = []
    for x, y, _ in world:
        paving = ray_top_z(*local, x, y, pos[2] + 35)
        base.append(max(h16_diagonals_cm(terrain, x, y)[1],
                        paving if paving is not None else -np.inf))
    return min(base), max(base)


class ArrivalQuay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.terrain = scenes.terrain()
        cls.specs = zone.build_stall_and_scene_specs(cls.layout)
        cls.rows = fit_district(cls.layout, cls.catalog, cls.terrain,
                                d1.collect_stall_and_scene_specs(cls.layout))

    @classmethod
    @lru_cache(maxsize=64)
    def mesh(cls, name):
        return inspect_fbx_extended(ROOT / cls.catalog[name]["mesh"])

    def test_frozen_arrival_strip_and_pier(self):
        # LFS object and canonical v3 records at ce417359. Include actual
        # fitted locations and backing stock, not just the protected IDs.
        frozen = ROOT / self.catalog["SM_Conn_MarketArcade_01"]["mesh"]
        self.assertEqual(sha256(frozen.read_bytes()).hexdigest(),
                         "9490e9d29c42d1b6cc226d069a748cf917ccd085cfe7655ca023d26dd7aaebdc")
        self.assertFalse(zone.build_meshes({"stem": frozen.stem}))
        protected = {"HUB_D1_01", "BLD_D1_027", "BLD_D1_029", "SCN_D1_01",
                     "SCN_D1_02", "CONN_D1_019", "LNK_Port_FreightPier_03"}
        records = [r for k in ("Links", "Lots", "Scenes", "Connectives", "Stalls")
                   for r in self.layout[k] if r["id"] in protected or original_pitch(r)]
        self.assertEqual(digest(records), "1c18364830aade185d6f990be8c272aa55382bb874cc79feaa10a68de69a07e9")
        actual = [r for r in self.rows if original_pitch(r) or r["id"] in protected]
        self.assertEqual(digest(actual), "a677a605f79f4b1fdb4d3ff371fe8cd1d63f8f744ae1ae0087207b690033af75")

    def test_pavilion_and_seven_passages_plus_infill(self):
        mesh = self.mesh(PAVILION)
        v = np.array(mesh.render_verts_m) * 100
        polys = np.array(mesh.render_polys)
        np.testing.assert_allclose(np.r_[v.min(0), v.max(0)], [-420, -260, -40, 420, 260, 555], atol=0.01)
        self.assertTrue(closed_shell(polys))
        self.assertLessEqual(len(polys), 65000)
        self.assertEqual(mesh.material_names, self.catalog[PAVILION]["slots"])
        self.assertLessEqual(len(mesh.material_names), 6)
        for key, height in (("Clearance", 360), ("Foot", 0)):
            self.assertEqual(mesh.sockets_cm[f"SOCKET_{PAVILION}_{key}"], (0, 0, height))
        self.assertTrue(mesh.collision_hulls)
        bounds = [v[polys]]
        for name, (points, _) in mesh.collision_hulls.items():
            self.assertTrue(name.startswith("UBX_" + PAVILION))
            bounds.append(np.array([points]) * 100)
        for group in bounds:
            _, y, z = group.transpose(2, 0, 1)
            self.assertFalse(((y.min(1) < 100) & (y.max(1) > -100) & (z.max(1) > 5) & (z.min(1) < 360)).any())
        instances = {r["id"] for r in self.layout["Connectives"] if r["design"] == PAVILION}
        original = {"CONN_D1_085", "CONN_D1_088", "CONN_D3_104", "CONN_D4_109",
                    "CONN_D4_116", "CONN_D6_123", "CONN_D6_124"}
        receiving = {"CONN_D1_132", "CONN_D1_133"}
        self.assertEqual(instances, original | {"CONN_D3_109"} | receiving)
        self.assertTrue({"COV_" + i for i in instances} <= {r["id"] for r in self.layout["Cover"]})
        self._assert_pavilion_plinth_burial()

    def _assert_pavilion_plinth_burial(self):
        # Verify stone plinths (-40 cm) bury cleanly into H16 or grounded street masonry at every site.
        street_cache = {}
        plinths = ((-344, -199), (-344, 199), (344, -199), (344, 199), (-169, -200), (-169, 200))
        for rec in self.layout["Connectives"]:
            if rec["design"] != PAVILION:
                continue
            district = self.layout["DistrictById"][rec["id"]]
            for lx, ly in plinths:
                self._check_single_plinth(rec, district, lx, ly, street_cache)

    def _check_single_plinth(self, rec, district, lx, ly, street_cache):
        wx, wy, _ = sj.transform_cm((lx, ly, 0), rec["centerCm"], rec["yawDeg"])
        h16_low = h16_diagonals_cm(self.terrain, wx, wy)[0]
        if h16_low - rec["centerCm"][2] >= -40.0:
            return
        if district not in street_cache:
            st_mesh = self.mesh(f"SM_Street_D{district}_Connections")
            street_cache[district] = (
                [(k, f, f.min(1), f.max(1)) for k, f in triangles(st_mesh)],
                np.array([pts for pts, _ in st_mesh.collision_hulls.values()]) * 100.0,
            )
        st_surfaces, st_hulls = street_cache[district]
        for kind, faces, lo, hi in st_surfaces:
            top_z = ray_top_z(faces, lo, hi, wx, wy, rec["centerCm"][2] + 80.0)
            self.assertIsNotNone(top_z, (rec["id"], kind, wx, wy))
            self.assertGreaterEqual(top_z - rec["centerCm"][2], -40.0, (rec["id"], kind))
        hlo, hhi = st_hulls.min(1), st_hulls.max(1)
        under = (hlo[:, 0] <= wx) & (wx <= hhi[:, 0]) & (hlo[:, 1] <= wy) & (wy <= hhi[:, 1])
        self.assertTrue(np.any(under & (hlo[:, 2] <= h16_low)), (rec["id"], wx, wy, h16_low))

    def _assert_room_contacts(self, space, lot, items):
        by_id = {o["id"]: o for o in items}
        shell = self.mesh(lot["design"])
        if space["hasOpenFrontCounter"]:
            self.assertTrue({"Counter", "Shelves", "Kettle", "TradeLamp"} <= by_id.keys())
            self.assertTrue(rooms.lamp_bears_on_soffit(shell, by_id["TradeLamp"]["offsetCm"]))
        points = np.array([p for p, _ in shell.collision_hulls.values()]) * 100
        low, high = points.min(1), points.max(1)
        for item in items:
            box = np.asarray(rooms.envelope(item, self.catalog)) + space["anchorCm"] * 2
            hits = ((low < box[3:] - 0.001) & (high > box[:3] + 0.001)).all(1)
            self.assertFalse(hits.any(), (space["id"], item["id"]))
            if item["supportId"] == "Ground":
                if item["id"] != "TradeLamp":
                    level = abs(high[:, 2] - box[2]) < 0.001
                    for x in (box[0], box[3]):
                        for y in (box[1], box[4]):
                            inside = ((low[:, :2] <= (x, y)) & (high[:, :2] >= (x, y))).all(1)
                            self.assertTrue((level & inside).any(), (space["id"], item["id"]))
                continue
            parent = by_id[item["supportId"]]
            mesh = self.mesh(parent["variant"])
            tris = np.array(mesh.render_verts_m)[np.array(mesh.render_polys)] * 100
            left, front, z, right, back, _ = rooms.envelope(item, self.catalog)
            for x in (left, right):
                for y in (front, back):
                    q = sj.local_cm((x, y, z), parent["offsetCm"], parent["yawDeg"])
                    self.assertTrue(touches_surface(tris, q, 0.01), (space["id"], item["id"], q))

    def test_room_top_contacts_and_open_shop_ids(self):
        recipes = zone.build_room_specs(self.layout)
        self.assertEqual(len(recipes), 17)
        lots = {r["id"]: r for r in self.layout["Lots"]}
        for bid in ("BLD_D1_061", "BLD_D1_062"):
            self.assertTrue({bid + "_Sp_01", bid + "_Sp_02"} <= recipes.keys())
        for space in self.layout["Spaces"]:
            if space["id"] not in recipes:
                continue
            lot = lots[space["buildingId"]]
            items = recipes[space["id"]](space, lot, self.catalog)
            rooms.validate(items, space, self.catalog, lot)
            self._assert_room_contacts(space, lot, items)

    def test_fitted_pitches_and_back_stock(self):
        owned = self.specs["stalls"].keys() | self.specs["scenes"].keys()
        self.assertEqual(owned, {"STL_D1_041", "STL_D1_042", "STL_D1_043",
                                 "SCN_D1_30", "SCN_D1_31", "SCN_D1_32"})
        street = self.mesh("SM_Street_D1_Connections")
        self.assertEqual({r["id"] for r in self.rows} & owned, owned)
        for r in self.rows:
            if r["id"] not in owned:
                continue
            self.assertGreaterEqual(r["walkLaneClearCm"], 200)
            self.assertEqual("steamSourceCm" in r, r["id"] == "STL_D1_041")
            if r["id"] == "STL_D1_043":
                self.assertEqual([o["variant"] for o in r.get("backStock", [])], ["SM_Trade_Freight_03"])
            tops = {}
            for item in r["items"] + r.get("backStock", []):
                if "locationCm" in item:
                    pos, yaw = item["locationCm"], r["workYawDeg"] + item["yawDeg"]
                else:
                    pos = sj.transform_cm(item["offsetCm"], r["centerCm"], r["yawDeg"])
                    yaw = r["yawDeg"] + item["yawDeg"]
                verts = np.asarray(self.mesh(item["variant"]).render_verts_m) * 100
                tops[item["id"]] = pos[2] + verts[:, 2].max()
                if item["supportId"] != "Ground":
                    self.assertAlmostEqual(pos[2], tops[item["supportId"]], delta=1)
                    continue
                _, high_base = ground_bearing_range(self.terrain, street, verts, pos, yaw)
                self.assertAlmostEqual(pos[2], high_base, delta=1, msg=item["id"])

    def test_site_supports_curb_skirts_and_motion(self):
        plan = importer.Plan(self.layout, self.catalog)
        anchor = next(r for r in self.layout["Connectives"] if r["id"] == "CONN_D1_088")
        plan.add(1, "CONN_D1_088", "CONN_D1_088", PAVILION, anchor["centerCm"], anchor["yawDeg"])
        lots = {r["id"]: r for r in self.layout["Lots"]}
        for bid in ("BLD_D1_061", "BLD_D1_062"):
            lot = lots[bid]
            plan.add(1, bid, bid, lot["design"], lot["centerCm"], lot["yawDeg"])
            plan.add(1, bid + "_Front", bid, lot["storefrontFrame"], lot["centerCm"], lot["yawDeg"],
                     self.catalog[lot["design"]]["sockets"]["Storefront"], support=bid, layer="Storefront")
        zone.build_site_items(plan)
        pot = plan.rows["QuayTally_TeaPot"]
        self.assertIn("M11", pot["motionIds"])
        self.assertEqual(pot["steamSourceCm"][2], pot["locationCm"][2] + 23)
        street = self.mesh("SM_Street_D1_Connections")
        skirt_count = 0
        front_lamps = 0
        for key, obj in plan.rows.items():
            if key in ("CONN_D1_088", "BLD_D1_061", "BLD_D1_061_Front", "BLD_D1_062", "BLD_D1_062_Front"):
                continue
            if obj["supportId"] == "Ground":
                verts = np.asarray(self.mesh(obj["variant"]).render_verts_m) * 100
                lo_b, hi_b = ground_bearing_range(self.terrain, street, verts, obj["locationCm"], obj["yawDeg"])
                self.assertLessEqual(max(abs(obj["locationCm"][2] - lo_b), abs(obj["locationCm"][2] - hi_b)), 1.0, key)
                skirt_count += 1
                continue
            parent = plan.rows[obj["supportId"]]
            mesh = self.mesh(parent["variant"])
            tris = np.array(mesh.render_verts_m)[np.array(mesh.render_polys)] * 100
            self.assertTrue(touches_surface(tris, obj["offsetCm"], 0.01), key)
            if obj["supportId"].endswith("_Front"):
                self.assertTrue(obj["shelteredInterior"], key)
                front_lamps += 1
        self.assertEqual(front_lamps, 4)
        self.assertEqual(skirt_count, 8)

    def test_freight_registration_rejects_substitution(self):
        rows = {key: row for d in range(1, 7) for key, row in placements(d).items()}
        live = set(self.catalog)
        importer.check_site_trades(rows)
        for key in ("QuayLift_Derrick", "QuayLift_Cart", "QuayLift_Case"):
            with self.subTest(key=key):
                # The inventory and placement totals still match in both
                # cases. The missing design or the misplaced load must fail.
                substituted = live - {rows[key]["variant"]} | {"SM_Trade_Freight_99"}
                self.assertEqual(len(substituted), len(live))
                with self.assertRaisesRegex(ValueError, "complete placement"):
                    importer.check_placements(dict.fromkeys(substituted))
                wrong = dict(rows)
                wrong[key] = dict(rows[key], variant="SM_Trade_Freight_01")
                with self.assertRaisesRegex(ValueError, key):
                    importer.check_site_trades(wrong)

    def test_berth_053_load_path(self):
        """Check the actual capstones, cart bed, lane and water-side gap."""
        rows = placements(1)
        bank = rows["LNK_Port_Embankment_02_02"]
        ship = rows["BRTH_053"]
        lift, cart, case = (rows["QuayLift_" + name] for name in ("Derrick", "Cart", "Case"))
        self.assertEqual([r["variant"] for r in (lift, cart, case)],
                         [f"SM_Trade_Freight_{n}" for n in (41, 42, 43)])
        self.assertEqual([r["supportId"] for r in (lift, cart, case)], [bank["id"], "Ground", cart["id"]])
        self.assertEqual(case["offsetCm"], self.catalog[cart["variant"]]["sockets"]["Top"])
        self.assertEqual(case["yawDeg"], cart["yawDeg"])
        lamp = rows["QuayLift_Lamp"]
        self.assertEqual(lamp["supportId"], lift["id"])
        self.assertEqual(lamp["offsetCm"], self.catalog[lift["variant"]]["sockets"]["Lantern"])
        for load, base in ((lift, bank), (case, cart)):
            points = feet(load)
            for kind, faces in triangles(self.mesh(base["variant"])):
                z = surface(world(faces, base), points, 5)
                self.assertLessEqual(abs(z - points[:, 2]).max(), 1, (load["id"], kind))
        points = feet(cart)
        self.assertLessEqual(abs(landscape(self.terrain, points) - points[:, 2]).max(), 1)

        def in_bank_frame(face, row):
            return world(world(face, row) - bank["locationCm"],
                         dict(locationCm=[0, 0, 0], yawDeg=-bank["yawDeg"]))

        link = next(r for r in self.layout["Links"] if r["id"] == bank["ownerId"])
        half_lane = link["widthCm"] / 2
        clear_z = link["pointsCm"][0][2] + link["heightCm"]
        for kind, faces in triangles(self.mesh(lamp["variant"])):
            self.assertLess(in_bank_frame(faces, lamp)[:, :, 1].max(), -half_lane, kind)
        vessel = np.asarray(self.mesh(ship["variant"]).render_verts_m) * 100
        near_side = in_bank_frame(vessel, ship)[:, 1].min()
        for kind, faces in triangles(self.mesh(lift["variant"])):
            local = in_bank_frame(faces, lift)
            lo, hi = local.min(axis=1), local.max(axis=1)
            lane = (lo[:, 1] < half_lane) & (hi[:, 1] > -half_lane)
            self.assertTrue(lane.any(), kind)
            self.assertGreaterEqual(lo[lane, 2].min(), clear_z, kind)
            self.assertGreaterEqual(near_side - hi[:, 1].max(), 160, kind)
            # The bale is clear of the channel even at its lower lashings.
            self.assertGreaterEqual(lo[hi[:, 1] > 300, 2].min(), 320, kind)

    def test_cycles_views(self):
        self.assertGreaterEqual(len(zone.get_cycles_cameras()), 8)
        preview = ROOT / "Saved/Previews/ARCH-006"
        if preview.is_dir():
            verdicts = json.loads((preview / "verdicts.json").read_text(encoding="utf-8"))
            rounds = {name.split("-", 1)[0] for name in verdicts}
            self.assertGreaterEqual(len(rounds), 4)
            for filename, observation in verdicts.items():
                self.assertTrue(observation.strip())
                with Image.open(preview / filename) as plate:
                    self.assertEqual(plate.size, (1024, 1024))
                    plate.verify()


if __name__ == "__main__":
    unittest.main()
