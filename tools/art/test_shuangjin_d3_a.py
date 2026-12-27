"""T-TOOL-24. Compile the D3 recipes in memory against the exported meshes."""

import hashlib
import itertools
import json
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
from assemble_shuangjin import seat_pitch
from regions.shuangjin import d3
from regions.shuangjin.d3 import subzone_a as zone
from test_shuangjin_d5_a import _bvh_tris_intersect, _world_tris
from test_shuangjin_sites import closed_shell, feet, landscape, mesh, mesh_parts, surface, triangles, world


# LFS content digests at ce417359b83952275cdb537db72275084a78febc.
FROZEN = {
    "SM_Conn_Paifang_03": "ce5d12e83d4d06fea026d02f78cd5428807f7814086797c4c9d98cb8fc2cd1e4",
    "SM_Conn_MasonryRetain_03": "e1c134464d2acdd675654d55940af390b0394c386cd5b273b811cb851752d898",
    "SM_Landmark_CustomsHouse_Ext": "4e99e112a4835fcf4e0a1cb2da8814cbdbcfbe3be6be50af4ce285b03b1a52f8",
    "SM_Landmark_CustomsHouse_Int": "0576848959241fea7d4b0459ab400697341d10b9d14057d3536ede0eb139cab2",
}


def district(layout, catalog):
    """Preserve the compiler's D3 reservation order, including protected backing strips."""
    heights = scenes.terrain()
    specs = d3.collect_stall_and_scene_specs(layout, heights)
    lots, links, conns = ({v["id"]: v for v in layout[k]} for k in ("Lots", "Links", "Connectives"))
    context = catalog, lots, links, conns, layout["DistrictById"], heights, specs
    space = scenes.reservations(layout, catalog)
    rows = [scenes.resolve(seed, context, space) for group in ("Stalls", "Scenes")
            for seed in layout[group] if "_D3_" in seed["id"]]
    bearings, overrides = scenes.extract_hook_bearing_overrides(specs)
    scenes.back_stock(rows, links, space, catalog, heights, specs, bearings, overrides)
    for row in rows:
        seat_pitch(row, catalog)
    return {r["id"]: r for r in rows}


def placements(row):
    """Yield a scene's items and its back stock with their world position and yaw."""
    for obj in row["items"]:
        location = sj.transform_cm(obj["offsetCm"], row["centerCm"], row["yawDeg"])
        yield dict(obj, locationCm=location, yawDeg=row["yawDeg"] + obj["yawDeg"])
    for obj in row.get("backStock", []):
        yield dict(obj, yawDeg=row["workYawDeg"] + obj["yawDeg"])


class CustomsRim(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout, cls.catalog = sj.load_layout(), sj.load_catalog()
        cls.recipes = district(cls.layout, cls.catalog)
        cls.specs = zone.build_stall_and_scene_specs(cls.layout)
        cls.keys = [*cls.specs["stalls"], *cls.specs["scenes"]]
        cls.plan = Plan(cls.layout, cls.catalog)
        cls.plan.add(3, "Street_D3", "D3", "SM_Street_D3_Connections", (0, 0, 0), 0)
        for part in cls.layout["Connectives"] + cls.layout["Lots"]:
            key = part["id"]
            if key.startswith("CONN_D3_") or key in ("BLD_D3_039", "BLD_D3_041"):
                cls.plan.add(3, key, key, part["design"], part["centerCm"], part["yawDeg"])
        cls.plan.customs_goods()
        cls.protected = {k: repr(v) for k, v in cls.plan.rows.items()
                         if k in ("CONN_D3_003", "CONN_D3_041", "CONN_D3_057") or k.startswith("CustomsScale_")}
        zone.build_site_items(cls.plan)

    def assert_render_meshes(self, names):
        """Load the full batch through the mesh cache before doing geometry math.

        An LFS pointer parses as an empty mesh. Report all affected exports at
        once so the release runner can fetch them together on the next pass.
        """
        empty = [name for name in sorted(set(names)) if not mesh(name).render_polys]
        self.assertFalse(empty, f"Missing render geometry in FBX exports: {empty}")

    def test_frozen_yard_and_halls(self):
        self.assertEqual(FROZEN.keys(), d3.FROZEN_D3_FBXS)
        for name, digest in FROZEN.items():
            path = ROOT / self.catalog[name]["mesh"]
            with self.subTest(mesh=name):
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest, name)
        self.assertTrue(d3.PROTECTED_D3_IDS.isdisjoint(self.keys))
        self.assertTrue(d3.PROTECTED_D3_IDS.isdisjoint(self.specs["ground_bearings"]))
        self.assertFalse(set(FROZEN).intersection(zone.OWNED_CONNECTIVES))
        # Includes centers, stock, approach and all support IDs from the released yard.
        odds = [self.recipes[f"STL_D3_{n:03}"] for n in range(1, 16, 2)]
        digest = hashlib.sha256(json.dumps(odds, sort_keys=True).encode()).hexdigest()
        self.assertEqual(digest, "ca5e30b06c5910f11ff65c3120607f39a1db71a6283ca54d5a744e8bece80efa")
        self.assertGreater(len(self.protected), 3)
        for key, before in self.protected.items():
            self.assertEqual(before, repr(self.plan.rows[key]))

    def test_exported_shells(self):
        self.assert_render_meshes(zone.OWNED_CONNECTIVES)
        for name in zone.OWNED_CONNECTIVES:
            stock, ext = self.catalog[name], mesh(name)
            self.assertEqual(ext.material_names, stock["slots"])
            self.assertLessEqual(len(ext.render_polys), 25000)
            self.assertTrue(closed_shell(ext.render_polys))
            self.assertTrue(ext.collision_hulls)
            for key, pos in stock["sockets"].items():
                np.testing.assert_allclose(ext.sockets_cm[f"SOCKET_{name}_{key}"], pos, atol=.01)
            v = np.asarray(ext.render_verts_m)*100
            np.testing.assert_allclose(np.ptp(v, axis=0), stock["spanCm"], atol=1)
            for kind, faces in triangles(ext):
                self.assertGreaterEqual(faces[:, :, 2].min(), -.01, kind)
                if stock["fabric"]:
                    crossing = faces[(faces[:, :, 1].min(axis=1) < 100) &
                                     (faces[:, :, 1].max(axis=1) > -100)]
                    self.assertGreaterEqual(crossing[:, :, 2].min(), 375)
                    self.assertGreater(crossing[:, :, 2].min(), 192+28)
                    for radius, height in ((42, 192), (28, 220)):
                        below = faces[faces[:, :, 2].min(axis=1) <= height]
                        self.assertGreaterEqual(np.abs(below[:, :, 1]).min(), radius)

    def test_plain_canvas_and_pins(self):
        self.assert_render_meshes(["SM_Conn_OverheadSpan_03"])
        ext = mesh("SM_Conn_OverheadSpan_03")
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
            self.assertGreater(red.max(), .9)
            points = np.asarray(ext.render_verts_m)[np.asarray(ext.render_polys)[part]]*100
            if np.ptp(points[:, :, 0]) > 200:
                fixed = np.abs(points[:, :, 0]) > 119.9
            else:
                fixed = points[:, :, 2] > 466.9
            self.assertTrue(fixed.any())
            self.assertFalse(red[fixed].any())
            self.assertGreater(uv[part, :, 1].min(), .5)
        self.assertEqual(moving, 7)


    def test_interiors(self):
        lots = {r["id"]: r for r in self.layout["Lots"] if r["kind"] == "Modular"
                and r["districtId"].startswith("D3_") and r["centerCm"][0] < 0}
        specs = zone.build_room_specs(self.layout)
        spaces = [s for s in self.layout["Spaces"] if s["buildingId"] in lots]
        self.assertEqual(set(specs), {s["id"] for s in spaces})
        self.assertEqual(len(specs), 54)
        counters = 0
        rooms = []
        models = set()
        for space in spaces:
            key = space["id"]
            lot = lots[space["buildingId"]]
            items = specs[key](space, lot, self.catalog)
            interiors.validate(items, space, self.catalog, lot)
            rooms.append((space, lot["design"], items))
            models.add(lot["design"])
            supports = {obj["supportId"] for obj in items}
            models.update(obj["variant"] for obj in items if obj["id"] in supports)

        self.assert_render_meshes(models)
        shells = {}
        for space, name, items in rooms:
            key = space["id"]
            if space["hasOpenFrontCounter"]:
                counters += 1
                self.assertTrue({"Counter", "Shelves", "TradeLamp", "WorkBench", "Kettle"}
                                <= {obj["id"] for obj in items})
            if name not in shells:
                hulls = mesh(name).collision_hulls
                self.assertTrue(hulls, name)
                verts = np.array([v for v, _ in hulls.values()])*100
                shells[name] = verts.min(axis=1), verts.max(axis=1)
            low, high = shells[name]
            parents = {obj["id"]: obj for obj in items}
            for obj in items:
                box = np.array(interiors.envelope(obj, self.catalog)) + space["anchorCm"]*2
                hits = ((box[:3] < high-.001) & (box[3:] > low+.001)).all(axis=1)
                with self.subTest(space=key, obj=obj["id"]):
                    self.assertFalse(hits.any())
                    if obj["id"] == "TradeLamp":
                        self.assertTrue(interiors.lamp_bears_on_soffit(mesh(name), obj["offsetCm"]))
                    elif obj["supportId"] == "Ground":
                        for x, y in itertools.product(box[[0, 3]], box[[1, 4]]):
                            inside = ((low[:, :2]-.001 <= (x, y)) & (high[:, :2]+.001 >= (x, y)))
                            self.assertTrue((inside.all(axis=1) & (abs(high[:, 2]-box[2]) < .001)).any())
                    else:
                        parent = parents[obj["supportId"]]
                        top = _world_tris(mesh(parent["variant"]), parent["offsetCm"], parent["yawDeg"])
                        local = interiors.envelope(obj, self.catalog)
                        corners = np.array([(x, y, local[2]) for x in (local[0], local[3])
                                            for y in (local[1], local[4])])
                        self.assertLessEqual(abs(surface(top, corners, 1)-local[2]).max(), 1)
        self.assertEqual(counters, 11)

    def test_curbs_and_customs(self):
        self.assertEqual(set(self.specs["stalls"]), {f"STL_D3_0{i}" for i in (17, 18, 19)})
        self.assertEqual(set(self.specs["scenes"]), {f"SCN_D3_{i:02}" for i in (8, 15, 16, 17)})
        desk = self.recipes["SCN_D3_08"]
        self.assertEqual(desk["activity"], "MarketStall")
        self.assertIn("Seal", desk["task"])
        self.assertFalse(any("Fishing" in o["variant"] for o in placements(desk)))
        self.assertTrue({"SM_Trace_Document_04", "SM_Trace_Document_11"} <=
                        {o["variant"] for o in placements(desk) if o["supportId"] != "Ground"})
        self.assert_render_meshes(obj["variant"] for key in self.keys for obj in placements(self.recipes[key]))
        for key in self.keys:
            row = self.recipes[key]
            self.assertGreaterEqual(row["walkLaneClearCm"], 200)
            self.assertTrue(any(o["supportId"] != "Ground" for o in placements(row)), key)
            if key.startswith("STL"):
                self.assertEqual(row["design"], row["items"][0]["variant"])
            placed = {}
            for item in placements(row):
                lift = .01 if item["supportId"] != "Ground" else 0
                faces = _world_tris(mesh(item["variant"]), item["locationCm"], item["yawDeg"], lift)
                if lift:
                    rim = feet(item)
                    z = surface(placed[item["supportId"]], rim, 1)
                    with self.subTest(item=item["id"]):
                        self.assertLessEqual(abs(z-rim[:, 2]).max(), 1)
                placed[item["id"]] = faces
            for a, b in itertools.combinations(placed, 2):
                self.assertFalse(_bvh_tris_intersect(placed[a], placed[b]), (a, b))

    def test_grade(self):
        terrain = scenes.terrain()
        ground = []
        for key in [*self.keys, "STL_D3_028"]:
            for obj in placements(self.recipes[key]):
                if obj["supportId"] == "Ground":
                    ground.append((obj["id"], obj))
        for key, obj in self.plan.rows.items():
            if key.startswith(("BrokerApron_", "CourierApron_")) or key == "CONN_D3_051":
                ground.append((key, obj))
        span = self.plan.rows["CONN_D3_029"]
        street = "SM_Street_D3_Connections"
        self.assert_render_meshes({obj["variant"] for _, obj in ground} | {span["variant"], street})
        rims = {key: feet(obj) for key, obj in ground}
        verts = np.asarray(mesh(span["variant"]).render_verts_m)*100
        for side in (-1, 1):
            post = verts[verts[:, 1]*side > 380]
            rims[f"Pier{side}"] = world(post[post[:, 2] < post[:, 2].min()+.15], span)
        self.assertEqual(len(rims), 34)
        points = np.vstack(list(rims.values()))
        land = landscape(terrain, points)
        for kind, faces in triangles(mesh(street)):
            dz = points[:, 2] - np.maximum(land, surface(faces, points, 150))
            start = 0
            for key, rim in rims.items():
                with self.subTest(surface=kind, item=key):
                    self.assertLessEqual(np.abs(dz[:, start:start+len(rim)]).max(), 1)
                start += len(rim)

    def test_site_supports(self):
        rows = self.plan.rows
        self.assertIn("M15", rows["CONN_D3_029"]["motionIds"])
        keys = ("GuildSeal_Deed", "GuildSeal_Stamp", "GuildSeal_Cup", "GuildSeal_Roll",
                "CustomsSpan_Approach", "CustomsSpan_Return")
        self.assert_render_meshes(rows[k]["variant"] for key in keys for k in (key, rows[key]["supportId"]))
        for key in keys:
            item = rows[key]
            parent = rows[item["supportId"]]
            faces = world(next(triangles(mesh(parent["variant"])))[1], parent)
            if item["layer"] == "Fixture":
                self.assertIn("M04", item["motionIds"])
                faces = faces[:, ::-1]*[1, 1, -1]
                verts = world(np.asarray(mesh(item["variant"]).render_verts_m)*100, item)
                rim = verts[verts[:, 2] > verts[:, 2].max()-.15]*[1, 1, -1]
            else:
                rim = feet(item)
            self.assertLessEqual(np.abs(rim[:, 2]-surface(faces, rim, 5)).max(), 1, key)
            lift = -.01 if item["layer"] == "Fixture" else .01
            support = _world_tris(mesh(parent["variant"]), parent["locationCm"], parent["yawDeg"])
            child = _world_tris(mesh(item["variant"]), item["locationCm"], item["yawDeg"], lift)
            self.assertFalse(_bvh_tris_intersect(support, child), key)

    def test_preview_evidence(self):
        cameras = zone.get_cycles_cameras()
        self.assertEqual(cameras["D3_C1_OverviewNW"]["locationCm"], (-4014.8, -28278.8, 5194.9))
        roles = {v["role"] for v in cameras.values()}
        self.assertTrue({"baseline_overview", "approach", "reverse", "detail_2_3m",
                         "threshold", "dusk_1830", "night_2300"} <= roles)
        previews = ROOT / "Saved/Previews/ARCH-011"
        if not (previews / "cycle_1").is_dir():
            self.skipTest("Local Cycles plates are excluded from version control")
        verdicts = (previews / "critique_log.md").read_text(encoding="utf-8")
        for cycle in range(1, 5):
            self.assertIn(f"Cycle {cycle} ", verdicts)
            for key, camera in cameras.items():
                evening = camera["role"] in ("dusk_1830", "night_2300")
                if evening != (cycle in (2, 4)):
                    continue
                path = previews / f"cycle_{cycle}" / f"{key}.png"
                with path.open("rb") as stream:
                    header = stream.read(24)
                self.assertEqual(header[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual(struct.unpack(">II", header[16:24]), (1024, 1024))


if __name__ == "__main__":
    unittest.main()
