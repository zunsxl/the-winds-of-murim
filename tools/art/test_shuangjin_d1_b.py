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
                      {key+"_Stock" for key in specs["stalls"]})
    return rows


class ArrivalQuay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.terrain = scenes.terrain()
        cls.specs = zone.build_stall_and_scene_specs(cls.layout)
        cls.rows = fit_district(cls.layout, cls.catalog, cls.terrain, d1.collect_stall_and_scene_specs(cls.layout))

    @classmethod
    @lru_cache(maxsize=32)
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

    def test_pavilion_and_seven_passages(self):
        mesh = self.mesh(PAVILION)
        v = np.array(mesh.render_verts_m)*100
        np.testing.assert_allclose(np.r_[v.min(0), v.max(0)], [-420, -260, -40, 420, 260, 555], atol=.01)
        self.assertLessEqual(len(mesh.render_polys), 65000)
        self.assertEqual(mesh.material_names, self.catalog[PAVILION]["slots"])
        self.assertLessEqual(len(mesh.material_names), 6)
        for key, height in (("Clearance", 360), ("Foot", 0)):
            self.assertEqual(mesh.sockets_cm[f"SOCKET_{PAVILION}_{key}"], (0, 0, height))
        # Check whole triangle and UBX envelopes, including the 42 x 192
        # capsule and 28 cm camera inside the two-metre free passage.
        self.assertTrue(mesh.collision_hulls)
        bounds = [v[np.array(mesh.render_polys)]]
        for name, (points, _) in mesh.collision_hulls.items():
            self.assertTrue(name.startswith("UBX_"+PAVILION))
            bounds.append(np.array([points])*100)
        for group in bounds:
            _, y, z = group.transpose(2, 0, 1)
            self.assertFalse(((y.min(1)<100) & (y.max(1)>-100) & (z.max(1)>5) & (z.min(1)<360)).any())
        instances = {r["id"] for r in self.layout["Connectives"] if r["design"] == PAVILION}
        self.assertEqual(instances, {"CONN_D1_085", "CONN_D1_088", "CONN_D3_104", "CONN_D4_109",
                                     "CONN_D4_116", "CONN_D6_123", "CONN_D6_124"})
        self.assertTrue({"COV_"+i for i in instances} <= {r["id"] for r in self.layout["Cover"]})


    def test_room_top_contacts_and_open_shop_ids(self):
        recipes = zone.build_room_specs(self.layout)
        self.assertEqual(len(recipes), 17)
        lots = {r["id"]: r for r in self.layout["Lots"]}
        for bid in ("BLD_D1_061", "BLD_D1_062"):
            self.assertTrue({bid+"_Sp_01", bid+"_Sp_02"} <= recipes.keys())
        for s in self.layout["Spaces"]:
            if s["id"] not in recipes:
                continue
            lot = lots[s["buildingId"]]
            items = recipes[s["id"]](s, lot, self.catalog)
            rooms.validate(items, s, self.catalog, lot)
            by_id = {o["id"]: o for o in items}
            if s["hasOpenFrontCounter"]:
                self.assertTrue({"Counter", "Shelves", "Kettle", "TradeLamp"} <= by_id.keys())
                self.assertTrue(rooms.lamp_bears_on_soffit(self.mesh(lot["design"]), by_id["TradeLamp"]["offsetCm"]))
            shell = self.mesh(lot["design"])
            points = np.array([p for p, _ in shell.collision_hulls.values()])*100
            low, high = points.min(1), points.max(1)
            for item in items:
                box = np.asarray(rooms.envelope(item, self.catalog)) + s["anchorCm"]*2
                hits = ((low < box[3:]-.001) & (high > box[:3]+.001)).all(1)
                self.assertFalse(hits.any(), (s["id"], item["id"]))
                if item["supportId"] == "Ground":
                    if item["id"] != "TradeLamp":
                        level = abs(high[:, 2]-box[2]) < .001
                        for x in (box[0], box[3]):
                            for y in (box[1], box[4]):
                                inside = ((low[:, :2] <= (x, y)) & (high[:, :2] >= (x, y))).all(1)
                                self.assertTrue((level & inside).any(), (s["id"], item["id"]))
                    continue
                parent = by_id[item["supportId"]]
                mesh = self.mesh(parent["variant"])
                tris = np.array(mesh.render_verts_m)[np.array(mesh.render_polys)]*100
                left, front, z, right, back, _ = rooms.envelope(item, self.catalog)
                for x in (left, right):
                    for y in (front, back):
                        q = sj.local_cm((x, y, z), parent["offsetCm"], parent["yawDeg"])
                        self.assertTrue(touches_surface(tris, q, .01), (s["id"], item["id"], q))

    def test_fitted_pitches_and_back_stock(self):
        owned = self.specs["stalls"].keys() | self.specs["scenes"].keys()
        self.assertEqual(owned, {"STL_D1_041", "STL_D1_042", "STL_D1_043",
                                 "SCN_D1_30", "SCN_D1_31", "SCN_D1_32"})
        street = self.mesh("SM_Street_D1_Connections")
        faces = np.array(street.render_verts_m)[np.array(street.render_polys)]*100
        lo, hi = faces.min(1), faces.max(1)
        self.assertEqual({r["id"] for r in self.rows} & owned, owned)
        for r in self.rows:
            if r["id"] not in owned:
                continue
            self.assertGreaterEqual(r["walkLaneClearCm"], 200)
            self.assertEqual("steamSourceCm" in r, r["id"] == "STL_D1_041")
            tops = {}
            for item in r["items"] + r.get("backStock", []):
                if "locationCm" in item:
                    pos = item["locationCm"]
                    yaw = r["workYawDeg"] + item["yawDeg"]
                else:
                    pos = sj.transform_cm(item["offsetCm"], r["centerCm"], r["yawDeg"])
                    yaw = r["yawDeg"] + item["yawDeg"]
                vertices = np.asarray(self.mesh(item["variant"]).render_verts_m)*100
                tops[item["id"]] = pos[2]+vertices[:, 2].max()
                if item["supportId"] != "Ground":
                    self.assertAlmostEqual(pos[2], tops[item["supportId"]], delta=1)
                    continue
                feet = vertices[vertices[:, 2] < .05]
                # Sample the real feet on both landscape diagonals and the
                # overlaid street bed. The highest bearing carries the load.
                world = [sj.transform_cm(v, pos, yaw) for v in feet]
                low, high = np.min(world, axis=0), np.max(world, axis=0)
                near = ((lo[:, :2] <= high[:2]) & (hi[:, :2] >= low[:2])).all(1)
                local = faces[near], lo[near], hi[near]
                base = []
                for x, y, _ in world:
                    paving = ray_top_z(*local, x, y, pos[2]+35)
                    base.append(max(h16_diagonals_cm(self.terrain, x, y)[1],
                                    paving if paving is not None else -np.inf))
                self.assertAlmostEqual(pos[2], max(base), delta=1, msg=item["id"])

    def test_site_supports_and_motion(self):
        plan = importer.Plan(self.layout, self.catalog)
        anchor = next(r for r in self.layout["Connectives"] if r["id"] == "CONN_D1_088")
        key = anchor["id"]
        plan.add(1, key, key, PAVILION, anchor["centerCm"], anchor["yawDeg"])
        zone.build_site_items(plan)
        pot = plan.rows["QuayTally_TeaPot"]
        self.assertIn("M11", pot["motionIds"])
        self.assertEqual(pot["steamSourceCm"][2], pot["locationCm"][2]+23)
        mesh = self.mesh(PAVILION)
        tris = np.array(mesh.render_verts_m)[np.array(mesh.render_polys)]*100
        for obj in plan.rows.values():
            if obj["id"] == key:
                continue
            self.assertEqual(obj["supportId"], key)
            self.assertTrue(touches_surface(tris, obj["offsetCm"], .01), obj["id"])

    def test_cycles_views(self):
        self.assertGreaterEqual(len(zone.get_cycles_cameras()), 4)
        # Saved is deliberately local. The ticket's two-round execution
        # cap permits multiple independent camera verdicts in each pass.
        preview = ROOT / "Saved/Previews/ARCH-006"
        if preview.is_dir():
            verdicts = json.loads((preview/"verdicts.json").read_text(encoding="utf-8"))
            self.assertGreaterEqual(len(verdicts), 4)
            for filename, observation in verdicts.items():
                self.assertTrue(observation.strip())
                with Image.open(preview/filename) as plate:
                    self.assertEqual(plate.size, (1024, 1024))
                    plate.verify()


if __name__ == "__main__":
    unittest.main()
