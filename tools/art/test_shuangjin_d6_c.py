"""T-TOOL-33. Exercise East Ridge hooks against staged FBXs and both H16 diagonals."""

import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / folder) for folder in ("tools/dcc", "tools/art", "tools/ue_import")]

import build_shuangjin_interiors as rooms
import build_shuangjin_scenes as scenes
import import_shuangjin_assets as assets
import regions.shuangjin as hooks
import shuangjin_common as sj
import test_shuangjin_sites as sites
from lint_art import check_connective, passage_blocked
from regions.shuangjin.d6 import FROZEN_D6_FBXS, PROTECTED_D6_IDS, subzone_c as ridge

STALLS = {f"STL_D6_{i:03}" for i in range(17, 21)}
SCENES = {f"SCN_D6_{i}" for i in (10, *range(18, 25))}
PREVIEW = ROOT / "Saved/Previews/ARCH-020"


def resolve_d6(layout, catalog, heights):
    """Replay D6 in compiler order, including all competing reservations."""
    lots, links, conns = ({r["id"]: r for r in layout[group]}
                          for group in ("Lots", "Links", "Connectives"))
    specs = hooks.collect_stall_and_scene_specs(layout, heights)
    context = catalog, lots, links, conns, layout["DistrictById"], heights, specs
    space = scenes.reservations(layout, catalog)
    rows = [scenes.resolve(seed, context, space) for group in ("Stalls", "Scenes")
            for seed in layout[group] if layout["DistrictById"][seed["id"]] == 6]
    stock = {k + "_Stock" for group in ("stalls", "scenes") for k in specs[group]}
    scenes.back_stock(rows, links, space, catalog, heights, specs, specs["ground_bearings"], stock)
    return {r["id"]: r for r in rows if r["id"] in STALLS | SCENES}


def place_outdoors(plan, rows):
    for key, row in rows.items():
        for i in row["items"]:
            plan.add(6, i["id"], key, i["variant"], row["centerCm"], row["yawDeg"],
                     i["offsetCm"], i["yawDeg"], i["supportId"], i["layer"])
        for i in row.get("backStock", []):
            plan.add(6, i["id"], key, i["variant"], i["locationCm"], row["workYawDeg"],
                     local_yaw=i["yawDeg"], support=i["supportId"], layer=i["layer"])


class EastRidgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.h = scenes.terrain()
        cls.rows = resolve_d6(cls.layout, cls.catalog, cls.h)
        cls.plan = assets.Plan(cls.layout, cls.catalog)
        cls.plan.infrastructure()
        cls.plan.buildings(lambda x, y: round(scenes.grade(cls.h, x, y), 3))
        place_outdoors(cls.plan, cls.rows)
        ridge.build_site_items(cls.plan)
        cls.paving = dict(sites.triangles(sites.mesh("SM_Street_D6_Connections")))

    def check_ground(self, points, label):
        for kind, triangles in self.paving.items():
            paving = sites.surface(triangles, points, 150)
            top = np.maximum(sites.landscape(self.h, points), paving)
            self.assertLessEqual(abs(top - points[:, 2]).max(), 1., (label, kind))

    def test_mesh_contract_and_measured_bearings(self):
        self.assertFalse(set(ridge.OWNED_CONNECTIVES) & FROZEN_D6_FBXS)
        for key, span, bearings in (("060", [154, 154, 96], (2.16,)),
                                    ("038", [250, 620, 451], (0,))):
            row = self.plan.rows["CONN_D6_" + key]
            name = row["variant"]
            ext = sites.mesh(name)
            vertices = np.asarray(ext.render_verts_m)*100
            np.testing.assert_allclose(np.ptp(vertices, axis=0), span, atol=.001)
            np.testing.assert_allclose(np.r_[vertices.min(0), vertices.max(0)],
                                       self.catalog[name]["boundsCm"], atol=.001)
            self.assertEqual(ext.material_names, self.catalog[name]["slots"])
            self.assertLessEqual(len(ext.material_names), 6)
            self.assertGreater(len(ext.render_polys), 924)
            self.assertLessEqual(len(ext.render_polys), 25000)
            self.assertTrue(sites.closed_shell(ext.render_polys))
            self.assertIn(f"SOCKET_{name}_Foot", ext.sockets_cm)
            self.assertFalse(check_connective(ext, self.catalog[name], self.layout))
            for z in bearings:
                rim = vertices[abs(vertices[:, 2]-z) < .001]
                self.assertGreaterEqual(len(rim), 8)
                self.check_ground(sites.world(rim, row), name)
        self.assertEqual(list(self.plan.rows["CONN_D6_060"]["locationCm"]), [-4500, 23780, 2400])

    def test_banner_seams_and_swept_lane(self):
        mesh = sites.mesh("SM_Conn_OverheadSpan_12")
        faces = np.asarray(mesh.render_polys)
        red = np.asarray(mesh.color_layers["WindWeights"])[:, 0].reshape(-1, 3)
        timber = np.asarray(mesh.poly_material_indices) == mesh.material_names.index("TimberWrap")
        self.assertEqual(red[timber].max(), 0)
        cloth_faces = np.asarray(mesh.poly_material_indices) == mesh.material_names.index("BazaarClothClamp")
        uv0 = np.asarray(mesh.uv0_per_corner).reshape(-1, 3, 2)[cloth_faces]
        self.assertGreaterEqual(uv0[:, :, 1].min(), 0.50)
        self.assertLessEqual(uv0[:, :, 1].max(), 0.998)
        groups = sites.component_ids(mesh)
        moving = np.unique(groups[red.max(axis=1) > 0])
        self.assertEqual(len(moving), 7)
        for group in moving:
            mask = groups == group
            self.assertTrue(sites.closed_shell(faces[mask]))
            self.assertEqual(red[mask].min(), 0)
            self.assertGreater(red[mask].max(), .9)
        # Re-check the actual clearance above both approaches, including
        # the rising high bank under the short banners.
        vertices = np.asarray(mesh.render_verts_m) * 100
        span = self.plan.rows["CONN_D6_038"]
        house = self.plan.rows["BLD_D6_009"]
        # Parallel faces allow an exact separating plane, including all
        # upper-storey eaves and the full sliding-door approach.
        self.assertEqual(span["yawDeg"], house["yawDeg"])
        house_x = np.asarray(sites.mesh(house["variant"]).render_verts_m)[:, 0] * 100
        dx = sj.local_cm(span["locationCm"], house["locationCm"], house["yawDeg"])[0]
        self.assertGreater(dx + vertices[:, 0].min(), house_x.max())
        canopy = sites.world(vertices[abs(vertices[:, 1]) < 151], self.plan.rows["CONN_D6_038"])
        bed = canopy.copy()
        bed[:, 2] = ridge.SPAN_BED
        for faces in self.paving.values():
            floor = np.maximum(sites.landscape(self.h, bed), sites.surface(faces, bed, 150))
            self.assertGreaterEqual((canopy[:, 2] - floor).min(), 295)
        for x in range(-125, 126, 5):
            for y in (-78, 0, 78):
                self.assertFalse(passage_blocked(mesh, (x, y, 0), 42, 192, along_x=True))
                self.assertFalse(passage_blocked(mesh, (x, y, 158), 28, 28, along_x=True))


    def test_interiors_and_fixture_bays(self):
        specs = ridge.build_room_specs(self.layout)
        spaces = [s for s in self.layout["Spaces"] if s["id"] in specs]
        crest = {f"BLD_D6_{n:03}_Sp_01" for n in range(34, 38)}
        self.assertEqual({s["id"] for s in spaces}, set(ridge.ROOMS) | crest)
        self.assertEqual(len(spaces), 31)
        self.assertEqual(len({(w, c) for w, c, _ in ridge.ROOMS.values()}), 27)
        doors = {d["buildingId"]: d for d in self.layout["Doors"] if d["doorId"].endswith("_Door_01")}
        counters = set()
        for space in spaces:
            sid = space["id"]
            lot = self.plan.lots[space["buildingId"]]
            items = specs[sid](space, lot, self.catalog)
            rooms.validate(items, space, self.catalog, lot)
            by_id = {r["id"]: r for r in items}
            if space["hasOpenFrontCounter"]:
                counters.add(lot["id"])
                # The votive desk uses a flat file, the incense room a packing station.
                station = {"BLD_D6_034": "FlatFile", "BLD_D6_037": "Packing"}.get(lot["id"], "Return")
                self.assertTrue({"Counter", "Shelves", station, "WorkBench", "TradeLamp"} <= by_id.keys())
            for obj in items:
                if obj["supportId"] == "Ground":
                    continue
                parent = by_id[obj["supportId"]]
                top = np.max(np.asarray(sites.mesh(parent["variant"]).render_verts_m)[:, 2])*100
                self.assertAlmostEqual(obj["offsetCm"][2], top, delta=1, msg=(sid, obj["id"]))
            if space["floor"] == 0:
                hot = space["purpose"] in ("Kitchen", "Dining", "Workshop", "TeaParlor")
                family = "HearthEmbers" if hot else "InteriorLamp"
                self.assertTrue(any(self.plan.floor_fixture(
                    space, f"SM_Light_{family}_{n:02}", doors.get(lot["id"]), items)
                    for n in range(1, 5 if hot else 7)), sid)
        self.assertEqual(counters, {f"BLD_D6_{i:03}" for i in (23, 25, 28, 31, 34, 37)})

    def test_east_ridge_and_d5_crest(self):
        lots = self.plan.lots
        links = {r["id"]: r for r in self.layout["Links"]}
        self.assertEqual({s.split("_Sp_")[0] for s in ridge.build_room_specs(self.layout)},
                         {f"BLD_D6_{n:03}" for n in (2, 3, 7, 8, *range(23, 38))})
        for n, z in ((2, 2300), (3, 2300), (7, 2358), (8, 2380)):
            self.assertEqual(lots[f"BLD_D6_{n:03}"]["centerCm"][2], z)

        # Void radius is the distance from a sample to the nearest built
        # footprint. Measure in each rotated lot frame, including edges.
        def void_radius(start, end, *infill):
            points = np.linspace(lots[start]["centerCm"], lots[end]["centerCm"], 501)
            distances = []
            for key in (start, end, *infill):
                lot = lots[key]
                local = [sj.local_cm(p, lot["centerCm"], lot["yawDeg"])[:2] for p in points]
                outside = np.maximum(np.abs(local) - lot["footprintCm"][2], 0)
                distances.append(np.linalg.norm(outside, axis=1))
            return np.min(distances, axis=0).max()

        across = ("BLD_D6_009", "BLD_D6_010")
        self.assertGreater(void_radius(*across), 1400)
        self.assertLess(void_radius(*across, "BLD_D6_023"), 1400)
        for a, b in (("BLD_D5_110", "BLD_D6_025"), ("BLD_D6_025", "BLD_D6_026"),
                     ("BLD_D6_026", "BLD_D6_027"), ("BLD_D6_027", "BLD_D6_028"),
                     ("BLD_D6_028", "BLD_D6_029"), ("BLD_D6_029", "BLD_D6_030")):
            self.assertLess(void_radius(a, b), 1400, (a, b))
        crest = links["LNK_D5_SouthTerraceCrest"]["pointsCm"]
        self.assertIn([22000, 14200, 2550], crest)
        # Both H16 triangulations from the D5 crest to the D6 tea house apron.
        path = np.array([[22000, y, 0] for y in range(14200, 16501, 10)])
        levels = sites.landscape(self.h, path)
        self.assertLessEqual(abs(np.diff(levels, axis=1)).max(), 18)
        self.assertLessEqual(abs(levels[:, 0] - 2550).max(), 25)
        self.assertLessEqual(abs(levels[:, -1] - lots["BLD_D6_025"]["centerCm"][2]).max(), 25)
        east, south, cross = (links["LNK_D6_" + name]["pointsCm"] for name in
                              ("EastHeadlandExtension", "SouthHeadlandCrestWalk", "ShrineEastCross"))
        self.assertEqual(east[-1], south[-1])
        self.assertIn(cross[-1], south)
        for n, stem in ((124, "MarketArcade_11"), (125, "MasonryRetain_12"),
                        (126, "MasonryRetain_12"), (127, "CivicFocal_13")):
            self.assertEqual(self.plan.rows[f"CONN_D6_{n}"]["variant"], "SM_Conn_" + stem)

    def test_outdoor_supports_and_site_items(self):
        self.assertEqual(self.rows.keys(), STALLS | SCENES)
        self.assertEqual(len({r["task"] for r in self.rows.values()}), 12)
        self.assertEqual(self.rows["SCN_D6_10"]["activity"], "TeaService")
        self.assertEqual(sum("steamSourceCm" in r for r in self.rows.values()), 2)
        self.assertEqual(sum("resolvedCanopyBoxCm" in r for r in self.rows.values()), 3)
        for group in ridge.build_stall_and_scene_specs(self.layout).values():
            self.assertFalse(group.keys() & PROTECTED_D6_IDS)
        for row in self.rows.values():
            self.assertGreaterEqual(row["walkLaneClearCm"], 200)
            self.assertGreaterEqual(len(row["items"]), 2)
        ground = []
        for key, obj in self.plan.rows.items():
            if obj["ownerId"] not in self.rows and not key.startswith(("Headland_", "EastRidge_")):
                continue
            if obj["supportId"] in ("Ground", "Street_D6"):
                ground.append(sites.feet(obj))
                continue
            parent = self.plan.rows[obj["supportId"]]
            faces = sites.world(next(sites.triangles(sites.mesh(parent["variant"])))[1], parent)
            if self.catalog[obj["variant"]]["pivot"] == "Suspension":
                points = np.array([obj["locationCm"]]) * (1, 1, -1)
                faces = faces[:, ::-1] * (1, 1, -1)
            else:
                points = sites.feet(obj)
            heights = sites.surface(faces, points, 2)
            self.assertLessEqual(abs(points[:, 2] - heights).max(), 1, key)
        self.check_ground(np.vstack(ground), "stalls and scenes")
        self.assertEqual(sum(k.startswith(("Headland_", "EastRidge_")) for k in self.plan.rows), 8)
        for key in ("SCN_D6_18_Item_6", "SCN_D6_20_Item_2", "SCN_D6_24_Item_6"):
            self.assertIn("M12", self.plan.rows[key]["motionIds"])
            self.assertEqual(self.plan.rows[key]["sourceId"], key)


    def blender(self, args, payload=None):
        binary = os.environ.get("BLENDER_BIN") or shutil.which("blender")
        self.assertTrue(binary, "Set BLENDER_BIN to run the DCC checks")
        result = subprocess.run(
            [binary, "-b", "-t", "2", "--factory-startup", "--python-exit-code", "1", *args],
            cwd=ROOT, input=payload, stdin=subprocess.DEVNULL if payload is None else None,
            capture_output=True, timeout=120, check=False,
        )
        self.assertEqual(result.returncode, 0, (result.stdout + result.stderr)[-1200:])

    def _door_pose_meshes(self, bld_id):
        lot = self.plan.lots[bld_id]
        door = next(d for d in self.layout["Doors"]
                    if d["buildingId"] == bld_id and d["doorId"].endswith("_Door_01"))
        rule = self.layout["DoorsIndex"]["variants"][door["variant"]]
        dm = sites.mesh("SM_Door_" + door["variant"] + "_01")
        dv = np.asarray(dm.render_verts_m) * 100
        dx, dy, dz = sj.local_cm(door["locationCm"], lot["centerCm"], lot["yawDeg"])
        local_poses = []
        if rule["slideDistanceCm"]:
            for shift in (0.0, door["hingeSign"] * rule["slideDistanceCm"]):
                local_poses.append(dv + np.array([dx + shift, dy, dz]))
        else:
            for angle_deg in (0.0, rule["openAngleDeg"]):
                for hand in (1, -1):
                    ang = (0.0 if hand == 1 else math.pi) + hand * door["hingeSign"] * math.radians(angle_deg)
                    c, s = math.cos(ang), math.sin(ang)
                    rot = np.column_stack([dv[:, 0]*c - dv[:, 1]*s, dv[:, 0]*s + dv[:, 1]*c, dv[:, 2]])
                    local_poses.append(rot + np.array([dx - hand * rule["clearWidthCm"] / 2, dy, dz]))
        return [(sites.world(verts, self.plan.rows[bld_id]), dm.render_polys) for verts in local_poses]

    def test_lifted_bvh(self):
        # Test the actual FBX triangles after seed-frame rounding. Shift
        # by 0.1 mm away from the bearing face (up for bottom-supported,
        # down for suspended lanterns) to exclude flush surface contact.
        pairs = []
        world_cache = {}
        owned = []
        for key, obj in self.plan.rows.items():
            is_owned = obj["ownerId"] in self.rows or key.startswith(("Headland_", "EastRidge_"))
            if not is_owned:
                continue
            owned.append((key, obj))
            mesh = sites.mesh(obj["variant"])
            verts = sites.world(np.asarray(mesh.render_verts_m) * 100, obj)
            world_cache[key] = (verts, mesh.render_polys, verts.min(0), verts.max(0))
            if obj["supportId"] in ("Ground", "Street_D6"):
                continue
            lift = -0.01 if self.catalog[obj["variant"]]["pivot"] == "Suspension" else 0.01
            parent = self.plan.rows[obj["supportId"]]
            pmesh = sites.mesh(parent["variant"])
            pverts = sites.world(np.asarray(pmesh.render_verts_m) * 100, parent)
            pairs.append((key, [((verts + (0, 0, lift)).tolist(), mesh.render_polys),
                                (pverts.tolist(), pmesh.render_polys)]))
        # Check sibling-to-sibling outdoor overlaps among owned items.
        for i, (k1, o1) in enumerate(owned):
            v1, f1, mn1, mx1 = world_cache[k1]
            for k2, o2 in owned[i + 1:]:
                if o1["supportId"] == k2 or o2["supportId"] == k1:
                    continue
                v2, f2, mn2, mx2 = world_cache[k2]
                if np.all(mx1 >= mn2 - 0.1) and np.all(mx2 >= mn1 - 0.1):
                    pairs.append((f"{k1} vs {k2}", [(v1.tolist(), f1), (v2.tolist(), f2)]))
        # Check portal-hung lanterns clear closed and open working door leaves.
        for key, bld_id in (("Headland_Watch", "BLD_D6_029"), ("Headland_Stele", "BLD_D6_032")):
            v1, f1, _, _ = world_cache[key]
            for idx, (dv, df) in enumerate(self._door_pose_meshes(bld_id)):
                pairs.append((f"{key} vs {bld_id}_Door_{idx}", [(v1.tolist(), f1), (dv.tolist(), df)]))
        self.assertGreaterEqual(len(pairs), 40)
        self.blender(["--python-expr", """
import json, sys
from mathutils.bvhtree import BVHTree
hits = []
for key, pair in json.load(sys.stdin):
    a, b = [BVHTree.FromPolygons(v, f, all_triangles=True) for v, f in pair]
    if a.overlap(b):
        hits.append(key)
if hits:
    raise ValueError(f'Interpenetration after 0.1 mm lift: {hits}')
"""], json.dumps(pairs).encode())

    def test_repeat_export(self):
        def hashes():
            result = {}
            for stem in ridge.OWNED_CONNECTIVES:
                path = ROOT / self.catalog[stem]["mesh"]
                self.assertFalse(path.is_symlink())
                result[stem] = hashlib.sha256(path.read_bytes()).hexdigest()
            return result

        before = hashes()
        self.blender(["--python", "tools/dcc/build_shuangjin_connectives.py", "--", "--subzone", "d6-c"])
        self.assertEqual(before, hashes())

    def test_critique_views(self):
        cameras = ridge.get_cycles_cameras()
        self.assertTrue({"11:00", "18:30", "23:00"} <= {cam["time"] for cam in cameras.values()})
        self.assertTrue({"D6C_Headland", "D6C_Ridge", "D6C_Reverse",
                         "D6C_Lotus", "D6C_Carving", "D6C_Threshold"} <= cameras.keys())
        self.assertTrue(cameras.keys() <= hooks.get_district("d6").collect_cycles_cameras().keys())
        # Gitignored local evidence is available on the authoring worker.
        evidence = PREVIEW / "critique_log.json"
        if evidence.is_file():
            verdicts = json.loads(evidence.read_text(encoding="utf-8"))["verdicts"]
            self.assertGreaterEqual(len(verdicts), 4)
            self.assertEqual(verdicts.keys(), cameras.keys())
            for name, verdict in verdicts.items():
                self.assertEqual(verdict, "PASS", name)
                self.assertGreater((PREVIEW / f"{name}.png").stat().st_size, 10000)


if __name__ == "__main__":
    unittest.main()
