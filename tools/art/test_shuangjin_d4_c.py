"""T-TOOL-28. Reload the academy and resolve its pitches without writing city pages."""
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
import sys
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / d) for d in ("dcc", "art", "ue_import")]

import build_shuangjin_interiors as rooms
import build_shuangjin_scenes as scenes
import import_shuangjin_assets as assets
import shuangjin_common as sj
from lint_art import check_apertures, check_connective, inspect_fbx_extended
from regions.shuangjin import d4
from regions.shuangjin.d4 import subzone_c as zone
from test_shuangjin_d5_foundation import h16_diagonals_cm, ray_top_z

EXT, INT = zone.OWNED_LANDMARKS
SPAN, = zone.OWNED_CONNECTIVES


@lru_cache(None)
def mesh(stem):
    return inspect_fbx_extended(ROOT / CATALOG[stem]["mesh"])


@lru_cache(None)
def bounds(stem):
    points = np.array([p for p, _ in mesh(stem).collision_hulls.values()])*100
    return points.min(axis=1), points.max(axis=1)


def triangles(stem):
    data = mesh(stem)
    return np.array(data.render_verts_m)[np.array(data.render_polys)]*100


@lru_cache(None)
def tabletop(stem):
    tri = triangles(stem)
    return tri, tri.min(axis=1), tri.max(axis=1)


CATALOG = sj.load_catalog()


class MartialQuarter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.lots, cls.links, cls.connections = (
            {r["id"]: r for r in cls.layout[key]} for key in ("Lots", "Links", "Connectives")
        )

    def test_catalog_sockets_collision_and_sills(self):
        for stem in (EXT, INT, SPAN):
            data, row = mesh(stem), CATALOG[stem]
            self.assertGreaterEqual(data.version, 7400)
            self.assertEqual(data.unit_scale_factor, 1)
            self.assertEqual(data.material_names, row["slots"])
            self.assertEqual(set(data.poly_material_indices), set(range(len(row["slots"]))))
            self.assertGreater(len(data.collision_hulls), 0)
            self.assertTrue(all(k.startswith("UBX_"+stem+"_") for k in data.collision_hulls))
            self.assertLessEqual(len(data.render_polys), 25000 if stem == SPAN else 120000)
            verts = np.array(data.render_verts_m)*100
            np.testing.assert_allclose(np.ptp(verts, axis=0), row["spanCm"], atol=1, rtol=.01)
            for name, xyz in row["sockets"].items():
                np.testing.assert_allclose(data.sockets_cm[f"SOCKET_{stem}_{name}"], xyz, atol=.01)
            if stem == SPAN:
                self.assertEqual(check_connective(data, row, self.layout), [])
            else:
                self.assertEqual(check_apertures(data, stem, self.layout), [])
                self.assertEqual(len([s for s in row["sockets"] if s.startswith("LM_")]), 4)

    def test_span_closed_shells_and_wind(self):
        data = mesh(SPAN)
        faces = np.array(data.render_polys)
        cloth = np.array(data.poly_material_indices) == data.material_names.index("BazaarClothClamp")
        red = np.array(data.color_layers["WindWeights"])[:, 0].reshape(-1, 3)
        self.assertFalse(red[~cloth].any())
        self.assertEqual(red[cloth].min(), 0)
        self.assertGreaterEqual(red[cloth].max(), .99)
        edges = Counter()
        for a, b, c in faces[cloth]:
            edges.update((tuple(sorted(edge)) for edge in ((a, b), (b, c), (c, a))))
        self.assertEqual(set(edges.values()), {2})
        # Each panel is a closed genus-zero shell. Euler characteristic = 2.
        self.assertEqual(len(np.unique(faces[cloth])) - len(edges) + cloth.sum(), 2*8)
        self.assertGreaterEqual(np.array(data.uv0_per_corner).reshape(-1, 3, 2)[cloth, :, 1].min(), .5)

    def test_stair_flight_and_continuous_plinths(self):
        lo, hi = bounds(INT)
        steps = (abs(lo[:, 0]-1076)<.01) & (abs(hi[:, 0]-1300)<.01)
        treads = sorted(zip(lo[steps, 1], hi[steps, 1], hi[steps, 2]))
        self.assertEqual(len(treads), 26)
        y, z = 38, 0
        for start, end, top in treads:
            self.assertAlmostEqual(start, y, places=2)
            self.assertGreaterEqual(end-start, 28)
            self.assertTrue(0 < top-z <= 18)
            for stem in (EXT, INT):
                a, b = bounds(stem)
                hits = ((b > (1088, start+.01, top+.01)) & (a < (1288, end-.01, top+320))).all(axis=1)
                self.assertFalse(hits.any(), f"{stem} headroom at tread {start}")
            y, z = end, top
        np.testing.assert_allclose((y, z), (890, 440), atol=.01)
        tri = triangles(INT)
        for x, y in ((-1327, 0), (1327, 0), (0, 1125), (-640, -1126), (640, -1126)):
            top = ray_top_z(tri, tri.min(axis=1), tri.max(axis=1), x, y, 30)
            self.assertGreaterEqual(top, 24)

    def test_room_layers_sweeps_bearings_and_counter(self):
        hooks = zone.build_room_specs(self.layout)
        self.assertEqual(len(hooks), 37)
        occupied = defaultdict(list)
        fronts = set()
        for space in self.layout["Spaces"]:
            key = space["id"]
            if key not in hooks:
                continue
            lot = self.lots[space["buildingId"]]
            items = hooks[key](space, lot, CATALOG)
            self.assertEqual(items, hooks[key](space, lot, CATALOG))
            rooms.validate(items, space, CATALOG, lot)
            if space["hasOpenFrontCounter"]:
                fronts.add(lot["id"])
                self.assertTrue({"Counter", "Shelves", "WorkBench", "TradeLamp"} <= {i["id"] for i in items})
            stems = (EXT, INT) if lot["id"] == zone.HALL else (lot["design"],)
            parents = {o["id"]: o for o in items}
            for obj in items:
                box = np.array(rooms.envelope(obj, CATALOG)) + np.tile(space["anchorCm"], 2)
                for other in occupied[lot["id"]]:
                    self.assertFalse(rooms.overlaps(box, other), key)
                occupied[lot["id"]].append(box)
                if lot["id"] == zone.HALL:
                    for y, width, depth in ((-1150, 199, 166), (-200, 260, 52)):
                        self.assertFalse(rooms.overlaps(box, (-width, y-depth, 0, width, y+depth, 320)))
                for stem in stems:
                    low, high = bounds(stem)
                    hits = ((box[:3] < high-.001) & (box[3:] > low+.001)).all(axis=1)
                    self.assertFalse(hits.any(), f"{key} {obj['id']} intersects {stem}")
                if obj["id"] == "TradeLamp":
                    self.assertTrue(rooms.lamp_bears_on_soffit(mesh(stems[0]), obj["offsetCm"]))
                elif obj["supportId"] == "Ground":
                    low, high = bounds(stems[-1])
                    for x in box[0::3]:
                        for y in box[1::3]:
                            inside = ((low[:, :2]-.001 <= (x, y)) & (high[:, :2]+.001 >= (x, y))).all(axis=1)
                            self.assertTrue((inside & (abs(high[:, 2]-box[2]) < .001)).any(), key)
                else:
                    parent = parents[obj["supportId"]]
                    surface = tabletop(parent["variant"])
                    local = rooms.envelope(obj, CATALOG)
                    for x in local[0::3]:
                        for y in local[1::3]:
                            u, v, z = sj.local_cm((x, y, local[2]), parent["offsetCm"], parent["yawDeg"])
                            top = ray_top_z(*surface, u, v, z+1)
                            self.assertIsNotNone(top, (key, obj["id"]))
                            self.assertAlmostEqual(top, z, delta=1, msg=key)
        self.assertEqual(fronts, {f"BLD_D4_{n:03}" for n in (28, 33, 35, 61, 62)})


    def test_organic_pitches_support_and_steam(self):
        specs = zone.build_stall_and_scene_specs(self.layout)
        self.assertEqual(set(specs["stalls"]), {f"STL_D4_{i:03}" for i in (3, 6, 9, 50, 51, 52)})
        self.assertEqual(set(specs["scenes"]), {f"SCN_D4_{i}" for i in range(37, 42)})
        owned = specs["stalls"].keys() | specs["scenes"].keys()
        self.assertFalse(owned & d4.PROTECTED_D4_IDS)
        heights = scenes.terrain()
        hooks = d4.collect_stall_and_scene_specs(self.layout)
        context = (CATALOG, self.lots, self.links, self.connections,
                   self.layout["DistrictById"], heights, hooks)
        # Resolve in district order so older pitches keep their reserved aisles.
        reservations = scenes.reservations(self.layout, CATALOG)
        rows = [scenes.resolve(r, context, reservations)
                for r in self.layout["Stalls"] + self.layout["Scenes"] if "_D4_" in r["id"]]
        scenes.back_stock(rows, self.links, reservations, CATALOG, heights, hooks,
                          hooks["ground_bearings"], hooks["stalls"].keys() | hooks["scenes"].keys())
        street = triangles("SM_Street_D4_Connections")
        lo, hi = street.min(axis=1), street.max(axis=1)
        angles, found = set(), set()
        for r in rows:
            key = r["id"]
            if key not in owned:
                continue
            found.add(key)
            if key in ("STL_D4_003", "STL_D4_006", "STL_D4_009"):
                angles.add(r["workYawDeg"])
                self.assertEqual(r["hubId"], "HUB_D4_03")
            self.assertGreaterEqual(r["walkLaneClearCm"], 200)
            if key in specs["stalls"]:
                self.assertEqual(r["items"][0]["variant"], r["design"])
                self.assertEqual(r["steamSource"], "steamSourceCm" in r)
            tops = {}
            for o in r["items"] + r.get("backStock", []):
                pos = o.get("locationCm")
                if pos is None:
                    pos = sj.transform_cm(o["offsetCm"], r["centerCm"], r["yawDeg"])
                x, y, z = pos
                if o["supportId"] == "Ground":
                    pavement = ray_top_z(street, lo, hi, x, y, z+60)
                    grade = h16_diagonals_cm(heights, x, y)
                    expected = max(grade) if pavement is None else pavement
                else:
                    expected = tops[o["supportId"]]
                self.assertLessEqual(abs(expected-z), 1, o["id"])
                tops[o["id"]] = z + CATALOG[o["variant"]]["spanCm"][2]
        self.assertEqual(found, owned)
        self.assertEqual(len(angles), 3)
        for side in (-1, 1):
            anchor = self.connections["CONN_D4_036"]
            x, y, z = sj.transform_cm((0, side*376, 0), anchor["centerCm"], anchor["yawDeg"])
            self.assertAlmostEqual(ray_top_z(street, lo, hi, x, y, z+10), z, delta=1)

    def test_lantern_and_steamer_contact(self):
        plan = assets.Plan(self.layout, CATALOG)
        for stem in (EXT, INT, SPAN):
            frame = "CONN_D4_036" if stem == SPAN else stem
            anchor = self.connections[frame] if stem == SPAN else self.lots[zone.HALL]
            plan.add(4, frame, anchor["id"], stem, anchor["centerCm"], anchor["yawDeg"])
        zone.build_site_items(plan)
        self.assertEqual(len(plan.rows)-3, 16)
        self.assertIn("M11", plan.rows["Wude_Tea"]["motionIds"])
        for frame in (EXT, INT, "CONN_D4_036"):
            tri = triangles(plan.rows[frame]["variant"])
            lo, hi = tri.min(axis=1), tri.max(axis=1)
            for r in plan.rows.values():
                if r["supportId"] == frame:
                    x, y, z = r["offsetCm"]
                    self.assertAlmostEqual(ray_top_z(tri, lo, hi, x, y, z+.01), z, delta=1, msg=r["id"])

    def test_camera_coverage_and_local_critique(self):
        cameras = zone.get_cycles_cameras()
        self.assertTrue({"Forecourt", "Span", "Veranda", "Wude", "Gallery", "Study", "Changing"} <= cameras.keys())
        # Preview evidence is local only. The assignment caps self-review at
        # two iterations, each with separate lighting passes and verdicts.
        directory = ROOT / "Saved/Previews/ARCH-015"
        if directory.exists():
            verdicts = (directory / "critique_log.md").read_text(encoding="utf-8")
            for label in ("round1/Morning", "round1/1830", "round2/1830", "round2/2300"):
                self.assertIn(label, verdicts)
                views = {p.stem for p in (directory / label).glob("*.png")}
                self.assertTrue({"Span", "Study", "Wude"} <= views)
                if label == "round2/1830":
                    self.assertEqual(views, cameras.keys())
                for view in views:
                    with Image.open(directory / label / (view+".png")) as image:
                        self.assertEqual(image.size, (1024, 1024))
                        image.verify()


if __name__ == "__main__":
    unittest.main()
