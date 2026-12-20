"""T-TOOL-27. Check the D4-B compiler hooks and the actual SJ0214 FBXs."""

import hashlib
import json
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / folder) for folder in ("dcc", "art", "ue_import")]

import build_shuangjin_interiors as rooms
import build_shuangjin_scenes as scenes
import import_shuangjin_assets as assets
import shuangjin_common as sj
from regions.shuangjin import d4
from regions.shuangjin.d4 import subzone_b as zone
from test_shuangjin_d5_a import _bvh_tris_intersect
from test_shuangjin_sites import closed_shell, component_ids, feet, landscape, mesh, mesh_parts, surface, triangles, world

PREVIEWS = ROOT / "Saved" / "Previews" / "ARCH-014"
FROZEN_D4_HASHES = {
    "SM_Landmark_GrandTeahouse_Ext": "3762cfc59965ea5ae91394e10994a2435a73f8a5c605fd3fe1e34108c2bdaefd",
    "SM_Landmark_GrandTeahouse_Int": "4a334e0a9330904a828bbfff74060f9a1070094d078ab2d26a606b0fd0013e64",
}
LIFT_CM = 0.01


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def _world_tris(cache, variant, row, lift_z=0.0):
    if variant not in cache:
        cache[variant] = next(triangles(mesh(variant)))[1]
    tris = world(cache[variant], row)
    if lift_z:
        tris = tris.copy()
        tris[:, :, 2] += lift_z
    return tris


class MidLanternAlleys(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.heights = scenes.terrain()
        cls.lots, links, cls.connections = (
            {r["id"]: r for r in cls.layout[group]} for group in ("Lots", "Links", "Connectives")
        )
        # Reserve the city but compile only the D4 rows, in publication order.
        hooks = d4.collect_stall_and_scene_specs(cls.layout, cls.heights)
        ctx = (cls.catalog, cls.lots, links, cls.connections, cls.layout["DistrictById"], cls.heights, hooks)
        space = scenes.reservations(cls.layout, cls.catalog)
        cls.rows = {
            r["id"]: scenes.resolve(r, ctx, space) for group in ("Stalls", "Scenes")
            for r in cls.layout[group] if "_D4_" in r["id"]
        }
        scenes.back_stock(list(cls.rows.values()), links, space, cls.catalog, cls.heights, hooks,
                          hooks["ground_bearings"], set(hooks["stalls"]) | set(hooks["scenes"]))
        cls.specs = zone.build_stall_and_scene_specs(cls.layout)
        cls.owned = set(cls.specs["stalls"]) | set(cls.specs["scenes"])

    def test_catalog_bounds_slots_and_budget(self):
        for stem in zone.OWNED_CONNECTIVES:
            with self.subTest(stem=stem):
                f = mesh(stem)
                row = self.catalog[stem]
                verts = np.asarray(f.render_verts_m) * 100
                np.testing.assert_allclose(np.r_[verts.min(0), verts.max(0)], row["boundsCm"], atol=.1)
                self.assertEqual(f.material_names, row["slots"])
                self.assertEqual(set(f.poly_material_indices), set(range(len(row["slots"]))))
                self.assertLessEqual(len(row["slots"]), 6)
                self.assertLessEqual(len(f.render_polys), 25000)
                self.assertGreater(len(f.render_polys), 5000)
                self.assertTrue(f.collision_hulls)
                self.assertIn(f"SOCKET_{stem}_Foot", f.sockets_cm)
                faces = np.asarray(f.render_polys)
                for part in mesh_parts(f):
                    self.assertTrue(closed_shell(faces[part]), f"{stem}: non-manifold shell part")
                # Every sub-part must be outward-oriented and structurally anchored (zero floating islands).
                cids = component_ids(f)
                n_comp = int(cids.max()) + 1
                tri_pts = verts[faces]
                a, b, c_pts = tri_pts.transpose(1, 0, 2)
                vols = np.bincount(cids, weights=(a * np.cross(b, c_pts)).sum(axis=1) / 6.0)
                self.assertGreater(float(vols.min()), 0.0, f"{stem}: inverted solid")
                comp_lo = np.array([tri_pts[cids == ci].reshape(-1, 3).min(axis=0) for ci in range(n_comp)])
                comp_hi = np.array([tri_pts[cids == ci].reshape(-1, 3).max(axis=0) for ci in range(n_comp)])
                tol = 0.25
                visited = {i for i in range(n_comp) if comp_lo[i, 2] <= row["boundsCm"][2] + 5.0}
                stack = list(visited)
                while stack:
                    cur = stack.pop()
                    ov = ((comp_lo[cur] - tol <= comp_hi) & (comp_hi[cur] + tol >= comp_lo)).all(axis=1)
                    for nxt in np.where(ov)[0]:
                        if int(nxt) not in visited:
                            visited.add(int(nxt))
                            stack.append(int(nxt))
                self.assertEqual(len(visited), n_comp, f"{stem}: {n_comp - len(visited)} floating island(s)")
        shrine = "SM_Conn_CivicFocal_13"
        self.assertEqual(self.catalog[shrine]["boundsCm"], [-94, -94, -20, 94, 94, 245])
        self.assertEqual(sum(r["design"] == shrine for r in self.connections.values()), 12)

    def test_lantern_fork_exact_collision_and_dressed_courses(self):
        anchor = self.connections["CONN_D4_048"]
        self.assertEqual((anchor["design"], anchor["centerCm"], anchor["yawDeg"]),
                         ("SM_Conn_MasonryRetain_10", [9650, -6380, 722], 12))
        edges = (-490, -330, -220, -110, -15, 52, 126, 200, 300, 490)
        levels = (-12, 2, 16, 30, 44, 57, 70, 82, 92)
        self.assertEqual((sj.FORK_EDGES, sj.STAIR_LEVELS[10], sj.FORK_CURB), (edges, levels, 4))
        f = mesh(anchor["design"])
        self.assertEqual(len(f.collision_hulls), 27)
        probes = []
        for j, z in enumerate(levels):
            left, right = edges[j:j + 2]
            for k, (a, b, top) in enumerate(((-187, 187, z), (-200, -186, z + 4), (186, 200, z + 4))):
                name = f"UBX_{anchor['design']}_{3*j+k+1:02}"
                verts = np.asarray(f.collision_hulls[name][0]) * 100
                expected = sorted((x, y, t) for x in (left, right) for y in (a, b) for t in (-48, top))
                np.testing.assert_allclose(sorted(map(tuple, verts)), expected, atol=1e-5, rtol=0)
                for x in (left + 3, (left + right)/2, right - 3):
                    for y in ((-160, -90, 0, 73, 150) if k == 0 else ((a + b)/2,)):
                        probes.append((x, y, top))
        points = np.asarray(probes)
        visible = next(triangles(f))[1]
        np.testing.assert_allclose(surface(visible, points, 5), points[:, 2], atol=.5, rtol=0)
        # 42x192 cm standing body & 28 cm camera pass unobstructed across every step.
        verts = np.asarray(f.render_verts_m, dtype=np.float64) * 100.0
        for j, z in enumerate(levels):
            in_band = (verts[:, 0] > edges[j] + 0.5) & (verts[:, 0] < edges[j + 1] - 0.5)
            body = in_band & (np.abs(verts[:, 1]) < 180.0) & (verts[:, 2] > z + 0.5) & (verts[:, 2] < z + 192.0)
            cam = in_band & (np.abs(verts[:, 1]) < 14.0) & (verts[:, 2] > z + 156.0) & (verts[:, 2] < z + 184.0)
            self.assertFalse(np.any(body), f"42x192 cm body obstructed at step {j}")
            self.assertFalse(np.any(cam), f"28 cm camera obstructed at step {j}")
        for hname, (pts, _) in f.collision_hulls.items():
            hpts = np.asarray(pts, dtype=np.float64) * 100.0
            lo, hi = hpts.min(axis=0), hpts.max(axis=0)
            for j, z in enumerate(levels):
                if hi[0] > edges[j] + 0.5 and lo[0] < edges[j + 1] - 0.5 and hi[1] > -21.0 and lo[1] < 21.0:
                    self.assertLessEqual(hi[2], z + 0.01, f"{hname} intrudes above step {j}")

    def test_protected_d4_routes(self):
        # Snapshot the compiled base branch, including 032, without reading
        # previous-release staging pages or depending on local Git history.
        self.assertEqual(set(FROZEN_D4_HASHES), d4.FROZEN_D4_FBXS)
        for stem, expected_sha in FROZEN_D4_HASHES.items():
            actual = hashlib.sha256((ROOT / self.catalog[stem]["mesh"]).read_bytes()).hexdigest()
            self.assertEqual(actual, expected_sha, stem)
        protected = [r for k, r in self.rows.items() if k in d4.PROTECTED_D4_IDS]
        self.assertEqual(len(protected), 14)
        self.assertTrue(self.owned.isdisjoint(d4.PROTECTED_D4_IDS))
        self.assertEqual(digest(protected), "1fbd978b4a1fb7bb6f270897832db9d450b7fe6b64dd7c876d2ccb0c779abef8")
        self.assertEqual(self.rows["SCN_D4_13"]["task"], "ServeSoup")
        self.assertEqual(self.rows["SCN_D4_13"]["workAnchorCm"][2], 729)

    def test_inland_activity_service_and_stock(self):
        themes = {4: "TeaService", 5: "LaundryDrying", 8: "MarketStall", 13: "TeaService",
                  16: "MarketStall", 20: "TeaService", 21: "TimberCarpentry", 24: "TeaService"}
        for number, activity in themes.items():
            self.assertEqual(self.rows[f"SCN_D4_{number:02}"]["activity"], activity)
        self.assertEqual(set(self.specs["stalls"]), {f"STL_D4_{n:03}" for n in range(46, 50)})
        self.assertEqual(set(self.specs["scenes"]),
                         {f"SCN_D4_{n:02}" for n in (themes.keys() - {13}) | set(range(31, 37))})
        for key in self.owned | {"SCN_D4_13"}:
            r = self.rows[key]
            self.assertGreaterEqual(r["walkLaneClearCm"], 200)
            heights = {}
            occupied = []
            for item in r["items"]:
                self.assertFalse(item["variant"].startswith(("SM_Trade_Freight_", "SM_Trade_Fishing_")))
                x, y, z = item["offsetCm"]
                w, d, h = self.catalog[item["variant"]]["spanCm"]
                rect = scenes.box((x, y), w, d, item["yawDeg"])
                if item["supportId"] != "Ground":
                    self.assertEqual(z, heights[item["supportId"]])
                for lo, hi, prev in occupied:
                    self.assertFalse(lo < z + h and z < hi and scenes.overlaps(rect, prev), item["id"])
                occupied.append((z, z + h, rect))
                heights[item["id"]] = z + h
        self.assertIn("steamSourceCm", self.rows["STL_D4_047"])


    def test_ground_rims_on_render_and_collision(self):
        rims = []
        labels = []
        for key in sorted(self.owned):
            r = self.rows[key]
            for item in r["items"] + r.get("backStock", []):
                if item["supportId"] != "Ground":
                    continue
                if "locationCm" not in item:
                    item = dict(item, locationCm=sj.transform_cm(item["offsetCm"], r["centerCm"], r["yawDeg"]),
                                yawDeg=r["yawDeg"] + item["yawDeg"])
                rims.append(feet(item))
                labels.append(item["id"])
        points = np.vstack(rims)
        terrain = landscape(self.heights, points)
        for kind, faces in triangles(mesh("SM_Street_D4_Connections")):
            height = np.maximum(terrain, surface(faces, points, 150))
            error = np.max(abs(height - points[:, 2]), axis=0)
            for name, values in zip(labels, np.split(error, np.cumsum(list(map(len, rims)))[:-1]), strict=True):
                self.assertLessEqual(values.max(), 1, (kind, name))

    def test_ridge_and_cross_alley_interiors(self):
        hooks = zone.build_room_specs(self.layout)
        self.assertEqual(len(hooks), 16)
        buildings = set()
        counters = set()
        for space in self.layout["Spaces"]:
            if space["id"] not in hooks:
                continue
            lot = self.lots[space["buildingId"]]
            buildings.add(lot["id"])
            items = hooks[space["id"]](space, lot, self.catalog)
            rooms.validate(items, space, self.catalog, lot)
            self.assertTrue({"Primary", "Functional", "Incidental"} <= {i["layer"] for i in items})
            if space["hasOpenFrontCounter"]:
                counters.add(lot["id"])
                self.assertTrue({"Counter", "Kettle", "Shelves", "WorkBench", "TradeLamp"}
                                <= {i["id"] for i in items})
        self.assertEqual(buildings, {f"BLD_D4_{n:03}" for n in (40, 46, 48, 50, 57, 58, 59, 60)})
        self.assertEqual(counters, {f"BLD_D4_{n:03}" for n in (40, 57, 58, 60)})

    def test_tea_wayside_foundation(self):
        site = self.connections["CONN_D4_112"]
        x, y, z = site["centerCm"]
        samples = np.array([(x+i, y+j, z) for i in range(-94, 95, 4) for j in range(-94, 95, 4)])
        bottom = self.catalog[site["design"]]["boundsCm"][2]
        for kind, faces in triangles(mesh("SM_Street_D4_Connections")):
            grade = np.maximum(landscape(self.heights, samples), surface(faces, samples, 150))
            self.assertTrue((grade >= z + bottom).all(), kind)
            self.assertLessEqual(grade.max(), z + 1, kind)

    def test_lantern_fork_placements_and_new_fixture_contacts(self):
        plan = assets.Plan(self.layout, self.catalog)
        plan.add(4, "Street_D4", "D4", "SM_Street_D4_Connections", (0, 0, 0), 0)
        for key in ("CONN_D4_048", "CONN_D4_058", "CONN_D4_112", "CONN_D4_113"):
            r = self.connections[key]
            plan.add(4, key, key, r["design"], r["centerCm"], r["yawDeg"])
        plan.lantern_fork()
        for key in ("STL_D4_047", "STL_D4_049"):
            r = self.rows[key]
            i = r["items"][0]
            plan.add(4, i["id"], key, i["variant"], r["centerCm"], r["yawDeg"], i["offsetCm"], i["yawDeg"])
        kettle = plan.add(4, "BLD_D4_060_Sp_01_Kettle", "BLD_D4_060", rooms.model("D13"), (0, 0, 0), 0)
        before = set(plan.rows)
        zone.build_site_items(plan)
        self.assertIn("M11", kettle["motionIds"])
        self.assertEqual(kettle["sourceId"], kettle["id"])
        fields = ("id", "variant", "locationCm", "yawDeg", "supportId")
        fork = [[r[k] for k in fields] for name, r in plan.rows.items() if name.startswith("LanternFork_")]
        self.assertEqual(len(fork), 31)
        self.assertEqual(digest(fork), "9117a1cb7b92e55ed25bc1e79ef47e77fc61f106961803715c6b15bde29d6a17")
        added = plan.rows.keys() - before
        self.assertEqual(len(added), 7)
        for key in added:
            row = plan.rows[key]
            parent = plan.rows[row["supportId"]]
            faces = world(next(triangles(mesh(parent["variant"])))[1], parent)
            if self.catalog[row["variant"]]["pivot"] == "Suspension":
                verts = world(np.array(mesh(row["variant"]).render_verts_m)*100, row)
                points = verts[verts[:, 2] > verts[:, 2].max() - .15] * [1, 1, -1]
                faces = faces[:, ::-1] * [1, 1, -1]
            else:
                points = feet(row)
            self.assertLessEqual(abs(surface(faces, points, 5) - points[:, 2]).max(), 1, key)

    def _assert_bvh_clear(self, cache, items, context, to_row=None):
        for idx, a in enumerate(items):
            ra = to_row(a) if to_row else a
            for b in items[idx + 1:]:
                rb = to_row(b) if to_row else b
                la = LIFT_CM if a["supportId"] == b["id"] else 0.0
                lb = LIFT_CM if b["supportId"] == a["id"] else 0.0
                self.assertFalse(
                    _bvh_tris_intersect(_world_tris(cache, a["variant"], ra, la),
                                        _world_tris(cache, b["variant"], rb, lb)),
                    f"{context}: {a['id']} vs {b['id']}",
                )

    def test_bvh_zero_interpenetration_outdoor_and_site(self):
        cache = {}
        plan = assets.Plan(self.layout, self.catalog)
        plan.add(4, "Street_D4", "D4", "SM_Street_D4_Connections", (0, 0, 0), 0)
        for key in ("CONN_D4_048", "CONN_D4_058", "CONN_D4_112", "CONN_D4_113"):
            r = self.connections[key]
            plan.add(4, key, key, r["design"], r["centerCm"], r["yawDeg"])
        plan.lantern_fork()
        for key in sorted(self.owned):
            r = self.rows[key]
            for i in r["items"] + r.get("backStock", []):
                stock = "locationCm" in i
                plan.add(4, i["id"], key, i["variant"], i.get("locationCm", r["centerCm"]),
                         r["workYawDeg"] if stock else r["yawDeg"], i.get("offsetCm", (0, 0, 0)),
                         i["yawDeg"], i["supportId"], i["layer"])
        before = set(plan.rows)
        zone.build_site_items(plan)
        added = [plan.rows[k] for k in sorted(plan.rows.keys() - before)]

        fork_tris = _world_tris(cache, "SM_Conn_MasonryRetain_10", plan.rows["CONN_D4_048"])
        for name, row in plan.rows.items():
            if name.startswith("LanternFork_"):
                self.assertFalse(_bvh_tris_intersect(_world_tris(cache, row["variant"], row, LIFT_CM), fork_tris), name)
        for child in added:
            parent = plan.rows[child["supportId"]]
            dz = -LIFT_CM if self.catalog[child["variant"]]["pivot"] == "Suspension" else LIFT_CM
            self.assertFalse(
                _bvh_tris_intersect(_world_tris(cache, child["variant"], child, dz),
                                    _world_tris(cache, parent["variant"], parent)),
                f"{child['id']} vs {parent['id']}",
            )
        self._assert_bvh_clear(cache, added, "SiteItems")
        for key in sorted(self.owned):
            items = [r for r in plan.districts[4] if r["ownerId"] == key or r["supportId"].startswith(key)]
            self._assert_bvh_clear(cache, items, key)

    def test_bvh_zero_interpenetration_interiors(self):
        cache = {}
        room_hooks = zone.build_room_specs(self.layout)
        to_row = lambda item: {"locationCm": item["offsetCm"], "yawDeg": item["yawDeg"]}
        for space in self.layout["Spaces"]:
            if space["id"] in room_hooks:
                items = room_hooks[space["id"]](space, self.lots[space["buildingId"]], self.catalog)
                self._assert_bvh_clear(cache, items, space["id"], to_row=to_row)

    def test_review_cameras(self):
        views = zone.get_cycles_cameras()
        self.assertTrue({"TeaWayside", "MartialWayside", "Crossing", "Fork"} <= views.keys())
        for view in views.values():
            self.assertGreater(view["lensMm"], 0)
            self.assertGreater(np.linalg.norm(np.subtract(view["locationCm"], view["targetCm"])), 200)
        # Local preview evidence is gitignored; verify when present in the authoring worktree.
        if PREVIEWS.is_dir():
            verdicts = (PREVIEWS / "verdicts.txt").read_text(encoding="utf-8")
            pass_lines = [line for line in verdicts.splitlines() if " PASS " in line]
            self.assertGreaterEqual(len(pass_lines), 4)
            expected_pngs = (
                "round1/SM_Conn_CivicFocal_10_cycles.png",
                "round1/SM_Conn_CivicFocal_13_cycles.png",
                "round1/SM_Conn_MasonryRetain_10_cycles.png",
                "round2/TeaWayside.png",
                "round2/Crossing.png",
                "round2/Counter.png",
                "round2/Pattern.png",
            )
            for rel in expected_pngs:
                png = PREVIEWS / rel
                self.assertTrue(png.is_file() and png.stat().st_size > 1024, rel)


if __name__ == "__main__":
    unittest.main()
