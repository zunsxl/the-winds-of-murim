"""T-TOOL-26. Exercise D4 A against the staged meshes before city assembly."""
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / name) for name in ("dcc", "art", "ue_import")]

import build_shuangjin_interiors as rooms
import build_shuangjin_scenes as scenes
import shuangjin_common as sj
from import_shuangjin_assets import Plan
from regions.shuangjin.d4 import collect_stall_and_scene_specs, PROTECTED_D4_IDS, subzone_a as zone
from test_shuangjin_d5_a import _bvh_tris_intersect, _resolve_blender_bin
from test_shuangjin_sites import closed_shell, feet, landscape, mesh, surface, triangles, world


def digest(data):
    return hashlib.sha256(data).hexdigest()


def outdoor(layout, catalog, heights, specs):
    """Use the compiler's D4 reservation order, including all protected stock."""
    lots, links, connections = ({r["id"]: r for r in layout[group]}
                                for group in ("Lots", "Links", "Connectives"))
    context = catalog, lots, links, connections, layout["DistrictById"], heights, specs
    space = scenes.reservations(layout, catalog)
    rows = [scenes.resolve(seed, context, space) for group in ("Stalls", "Scenes")
            for seed in layout[group] if layout["DistrictById"][seed["id"]] == 4]
    stock = {key+"_Stock" for key in specs["stalls"]}
    scenes.back_stock(rows, links, space, catalog, heights, specs, specs["ground_bearings"], stock)
    return {r["id"]: r for r in rows}


def resolved_items(row):
    for obj in row["items"]:
        xyz = sj.transform_cm(obj["offsetCm"], row["centerCm"], row["yawDeg"])
        yield dict(obj, locationCm=xyz, yawDeg=row["yawDeg"]+obj["yawDeg"])
    for obj in row.get("backStock", ()):
        yield dict(obj, yawDeg=row["workYawDeg"]+obj["yawDeg"])


def visible(item):
    return world(next(triangles(mesh(item["variant"])))[1], item)


class NorthLantern(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.height = scenes.terrain()
        cls.specs = zone.build_stall_and_scene_specs(cls.layout, cls.height)
        registry = collect_stall_and_scene_specs(cls.layout, cls.height)
        cls.rows = outdoor(cls.layout, cls.catalog, cls.height, registry)

    def test_zero_drift(self):
        for suffix, expected in (
            ("Ext", "3762cfc59965ea5ae91394e10994a2435a73f8a5c605fd3fe1e34108c2bdaefd"),
            ("Int", "4a334e0a9330904a828bbfff74060f9a1070094d078ab2d26a606b0fd0013e64"),
        ):
            path = ROOT / self.catalog["SM_Landmark_GrandTeahouse_"+suffix]["mesh"]
            self.assertEqual(digest(path.read_bytes()), expected)
        protected = [r for k, r in self.rows.items() if k in PROTECTED_D4_IDS]
        self.assertEqual(14, len(protected))
        self.assertFalse(PROTECTED_D4_IDS.intersection(
            self.specs["stalls"] | self.specs["scenes"] | self.specs["ground_bearings"]))
        # ce417359: includes resolved apron, view, stock and every placement.
        self.assertEqual(digest(json.dumps(protected, sort_keys=True).encode()),
                         "1fbd978b4a1fb7bb6f270897832db9d450b7fe6b64dd7c876d2ccb0c779abef8")

    def test_joinery_collision_and_lane(self):
        for name, span, count in zip(zone.OWNED_CONNECTIVES, ((680, 268, 305), (320, 780, 471)),
                                     (4, 7), strict=True):
            ext = mesh(name)
            self.assertLessEqual(len(ext.render_polys), 25000)
            self.assertTrue(closed_shell(ext.render_polys), name)
            self.assertEqual(len(ext.material_names), 2)
            self.assertEqual(len(ext.collision_hulls), count)
            self.assertTrue(all(k.startswith("UBX_"+name) for k in ext.collision_hulls))
            verts = np.asarray(ext.render_verts_m)*100
            np.testing.assert_allclose(np.ptp(verts, axis=0), span, atol=.01)
            self.assertAlmostEqual(verts[:, 2].min(), 0, places=3)
        # SM_Conn_MasonryRetain_04 (CONN_D4_042, yaw 95) faces +Y toward LNK_D4_TeahouseRidgeLane.
        wall = mesh("SM_Conn_MasonryRetain_04")
        wall_verts = np.asarray(wall.render_verts_m) * 100
        finials = wall_verts[wall_verts[:, 2] > 290]
        self.assertGreater(finials[:, 1].mean(), 30.0)
        # Exact mast centres, 29 x 27 shoes, ties and overhead envelope.
        span = mesh("SM_Conn_OverheadSpan_04")
        self.assertEqual(digest(repr(span.collision_hulls).encode()),
                         "04280d7d37a53cdfaad3c32eb28aae6488dbc4bf4af3ea6d56356171a134c36c")
        self.assertEqual(self.catalog[zone.OWNED_CONNECTIVES[1]]["headroomClearCm"], 355)
        for kind, faces in triangles(span):
            lane = (faces[:, :, 1].min(axis=1) < 200) & (faces[:, :, 1].max(axis=1) > -200)
            self.assertGreaterEqual(faces[lane, :, 2].min(), 355, kind)
            # Sweep a 42 x 192 cm body and a 28 cm camera along the through route.
            for radius, top in ((42, 192), (28, 203)):
                self.assertFalse(((faces[:, :, 2].min(axis=1) < top) &
                                  (faces[:, :, 1].max(axis=1) > -radius) &
                                  (faces[:, :, 1].min(axis=1) < radius)).any())
        cloth = np.asarray(span.poly_material_indices) == span.material_names.index("BazaarClothClamp")
        self.assertTrue(closed_shell(np.asarray(span.render_polys)[cloth]))
        red = np.asarray(span.color_layers["WindWeights"])[:, 0].reshape(-1, 3)
        x = np.asarray(span.render_verts_m)[span.render_polys][:, :, 0]*100
        pins = np.isclose(abs(x[cloth]), 137.6, atol=.01)
        self.assertTrue(pins.any())
        self.assertTrue((red[cloth][pins] == 0).all())
        self.assertGreater(red[cloth].max(), .9)
        self.assertTrue((red[~cloth] == 0).all())

    def test_pitches_and_loaded_bearings(self):
        self.assertEqual(set(self.specs["stalls"]), {f"STL_D4_{n:03d}" for n in (35, 38, 41, 43, 44, 45)})
        self.assertEqual(set(self.specs["scenes"]), {f"SCN_D4_{n}" for n in range(25, 31)})
        for n, seed, turn in ((35, [8950, -3250, 718], 18), (38, [9350, -3600, 720], 344),
                              (41, [8900, -2450, 724], 162)):
            row = self.rows[f"STL_D4_{n:03d}"]
            self.assertEqual((row["hubId"], row["centerCm"], row["yawDeg"]), ("HUB_D4_02", seed, turn))
            x, y, _ = row["workAnchorCm"]
            self.assertLessEqual(abs(x-9200), 1000)
            self.assertLessEqual(abs(y+2800), 1600)
        keys = self.specs["stalls"] | self.specs["scenes"]
        pitches = [self.rows[k] for k in keys]
        variants = {o["variant"] for r in pitches for o in r["items"]}
        scenes.validate(pitches, {v: self.catalog[v] for v in variants},
                        self.specs["ground_bearings"], set(keys))
        ground = []
        for key in keys:
            row = self.rows[key]
            self.assertGreaterEqual(row["walkLaneClearCm"], 200)
            objects = list(resolved_items(row))
            models = {o["id"]: visible(o) for o in objects}
            for o in objects:
                if o["supportId"] == "Ground":
                    ground.append(o)
                else:
                    pts = feet(o)
                    z = surface(models[o["supportId"]], pts, 5)
                    self.assertLessEqual(abs(z-pts[:, 2]).max(), 1, o["id"])
            for a, b in itertools.combinations(models, 2):
                self.assertFalse(_bvh_tris_intersect(models[a], models[b]+[0, 0, .01]), (a, b))
        pts = np.vstack([feet(o) for o in ground])
        for kind, road in triangles(mesh("SM_Street_D4_Connections")):
            z = np.maximum(surface(road, pts, 150), landscape(self.height, pts))
            error = abs(z-pts[:, 2]).max(axis=0)
            self.assertLessEqual(error.max(), 1, (kind, pts[error.argmax()]))

    def test_rooms_and_shells(self):
        specs = zone.build_room_specs(self.layout)
        lots = {r["id"]: r for r in self.layout["Lots"]}
        expected = {f"BLD_D4_{n:03d}" for n in (*range(1, 13), 36, 39, *range(41, 45), 53, 54, 55, 56)}
        excluded = {
            "LM_GrandTeahouse", "BLD_D4_013", "BLD_D4_014", "BLD_D4_015", "BLD_D4_016",
            "BLD_D4_037", "BLD_D4_038", "BLD_D4_040", "BLD_D4_046", "BLD_D4_048", "BLD_D4_050",
        }
        self.assertFalse({s["id"] for s in self.layout["Spaces"] if s["buildingId"] in excluded} & specs.keys())
        earlier = [s for s in self.layout["Spaces"] if s["buildingId"] in expected]
        self.assertEqual(len(earlier), 44)
        court = {f"BLD_D4_{n:03d}" for n in range(65, 71)}
        new = [s for s in self.layout["Spaces"] if s["buildingId"] in court]
        self.assertEqual(len(new), 11)
        spaces = earlier + new
        self.assertEqual({s["id"] for s in spaces}, specs.keys())
        for space in spaces:
            key = space["id"]
            lot = lots[space["buildingId"]]
            items = specs[key](space, lot, self.catalog)
            rooms.validate(items, space, self.catalog, lot)
            if space["purpose"] in ("AncestralHall", "ShrineChamber"):
                self.assertIn("Tools", {o["id"] for o in items})
            if space["hasOpenFrontCounter"]:
                self.assertTrue({"Counter", "Shelves", "WorkBench", "TradeLamp"} <= {o["id"] for o in items})
            shell = mesh(lot["design"])
            boxes = np.asarray([v for v, _ in shell.collision_hulls.values()])*100
            lo, hi = boxes.min(axis=1), boxes.max(axis=1)
            parents = {}
            for o in items:
                local = rooms.envelope(o, self.catalog)
                bounds = np.asarray(local) + space["anchorCm"]*2
                hits = ((bounds[:3] < hi-.001) & (bounds[3:] > lo+.001)).all(axis=1)
                self.assertFalse(hits.any(), (key, o["id"]))
                if o["id"] == "TradeLamp":
                    self.assertTrue(rooms.lamp_bears_on_soffit(shell, o["offsetCm"]), key)
                elif o["supportId"] == "Ground":
                    for xy in itertools.product(bounds[::3], bounds[1::3]):
                        inside = ((lo[:, :2]-.001 <= xy) & (hi[:, :2]+.001 >= xy)).all(axis=1)
                        self.assertTrue((inside & (abs(hi[:, 2]-bounds[2]) < .001)).any(), (key, o["id"]))
                else:
                    points = feet(dict(o, locationCm=o["offsetCm"]))
                    corners = [(x, y, local[2]) for x, y in itertools.product(local[::3], local[1::3])]
                    points = np.vstack((points, corners))
                    z = surface(parents[o["supportId"]], points, 5)
                    self.assertLessEqual(abs(points[:, 2]-z).max(), 1, (key, o["id"]))
                if o["supportId"] == "Ground" and o["layer"] == "Primary":
                    parents[o["id"]] = visible(dict(o, locationCm=o["offsetCm"]))

    def test_lamp_bearings_and_motion(self):
        plan = Plan(self.layout, self.catalog)
        plan.infrastructure()
        plan.night_tables()
        plan.lantern_fork()
        table = list(resolved_items(self.rows["SCN_D4_30"]))[1]
        plan.add(4, table["id"], "SCN_D4_30", table["variant"], table["locationCm"], table["yawDeg"])
        prior = json.dumps(plan.rows, sort_keys=True)
        keys = set(plan.rows)
        zone.build_site_items(plan)
        self.assertEqual(prior, json.dumps({k: plan.rows[k] for k in keys}, sort_keys=True))
        additions = plan.rows.keys()-keys
        self.assertEqual(len(additions), 6)
        for key in additions:
            o = plan.rows[key]
            if key.startswith("NorthCross_"):
                self.assertIn("M04", o["motionIds"])
                self.assertEqual(o["connectorIds"], ["Left", "Right", "LNK_D4_NorthLanternCross"])
                self.assertGreaterEqual(o["locationCm"][2]-self.catalog[o["variant"]]["spanCm"][2]
                                        -scenes.grade(self.height, *o["locationCm"][:2]), 355)
                continue
            pts = feet(o)
            parent = visible(plan.rows[o["supportId"]])
            self.assertLessEqual(abs(surface(parent, pts, 5)-pts[:, 2]).max(), 1, key)
            self.assertFalse(_bvh_tris_intersect(parent, visible(o)+[0, 0, .01]), key)
        lamps = [o for o in plan.rows.values() if o["supportId"] == "CONN_D4_030"]
        self.assertEqual(len(lamps), 4)
        underside = visible(plan.rows["CONN_D4_030"])[:, ::-1]*[1, 1, -1]
        for lamp in lamps:
            pts = visible(lamp).reshape(-1, 3)*[1, 1, -1]
            rim = pts[pts[:, 2] < pts[:, 2].min()+.15]
            self.assertLessEqual(abs(surface(underside, rim, 5)-rim[:, 2]).max(), 1)

    def test_repeat_export(self):
        blender = _resolve_blender_bin()
        if not blender:
            self.skipTest("Blender is unavailable")
        paths = [ROOT / self.catalog[k]["mesh"] for k in zone.OWNED_CONNECTIVES]
        for path in paths:
            self.assertFalse(path.is_symlink())
        before = [digest(p.read_bytes()) for p in paths]
        subprocess.run([str(blender), "-b", "-t", "2", "--factory-startup", "--python-exit-code", "1",
                        "--python", "tools/dcc/build_shuangjin_connectives.py", "--", "--subzone", "d4-a"],
                       cwd=ROOT, check=True, timeout=120, stdin=subprocess.DEVNULL, capture_output=True)
        self.assertEqual(before, [digest(p.read_bytes()) for p in paths])

    def test_cycles_views(self):
        cameras = zone.get_cycles_cameras()
        self.assertEqual(cameras["D4_C1_OverviewNW"]["locationCm"], (540.8, -9363.2, 7047.4))
        self.assertEqual(cameras["D4_C4_SubZone_B"]["targetCm"], (9200, -2800, 936))
        folder = ROOT / "Saved/Previews/ARCH-013"
        if not folder.exists():
            return  # Local look-dev evidence is excluded from source control.
        verdicts = json.loads((folder / "verdicts.json").read_text(encoding="utf-8-sig"))
        self.assertGreaterEqual(len(verdicts), 4)
        for camera in cameras:
            views = [v for v in verdicts if v["camera"] == camera]
            self.assertTrue(views, camera)
            for view in views:
                self.assertTrue(view["observation"])
                self.assertIn(view["round"], (1, 2))
                with Image.open(folder / f"{view['round']}_{camera}.png") as image:
                    self.assertEqual(image.size, (1024, 1024))
                    image.verify()


if __name__ == "__main__":
    unittest.main()
