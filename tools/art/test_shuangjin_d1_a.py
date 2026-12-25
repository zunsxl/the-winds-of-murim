"""T-TOOL-18. Reload the D1 shipyard exports and replay their district reservations."""
from __future__ import annotations

from functools import lru_cache
import hashlib
from pathlib import Path
import subprocess
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / d) for d in ("dcc", "art", "ue_import")]

import build_shuangjin_interiors as bi
import build_shuangjin_scenes as bs
import shuangjin_common as sj
from regions.shuangjin.d1 import subzone_a as zone
from lint_art import inspect_fbx_extended
from test_shuangjin_d5_a import _bvh_tris_intersect, _world_tris, _resolve_blender_bin
from test_shuangjin_sites import closed_shell, component_ids, landscape, mesh_parts, surface, triangles, world

PREVIEW = ROOT / "Saved/Previews/ARCH-005"


@lru_cache(None)
def mesh(name):
    return inspect_fbx_extended(ROOT / catalog()[name]["mesh"])


@lru_cache(None)
def catalog():
    return sj.load_catalog()


def district(layout, heights):
    """Run the real pitch solver with all city obstacles, in D1 reservation order."""
    lots, links, conns = ({r["id"]: r for r in layout[k]} for k in ("Lots", "Links", "Connectives"))
    import regions.shuangjin as registry
    hooks = registry.collect_stall_and_scene_specs(layout, heights)
    ctx = catalog(), lots, links, conns, layout["DistrictById"], heights, hooks
    space = bs.reservations(layout, catalog())
    rows = [bs.resolve(seed, ctx, space) for group in ("Stalls", "Scenes") for seed in layout[group]
            if layout["DistrictById"][seed["id"]] == 1]
    keys = hooks["stalls"] | hooks["scenes"]
    bearings = dict(hooks["ground_bearings"])
    for key, spec in keys.items():
        if isinstance(spec, dict) and "ground_bearings" in spec:
            bearings[key] = spec["ground_bearings"]
    changed = set(keys) | {k + "_Stock" for k in keys}
    bs.back_stock(rows, links, space, catalog(), heights, hooks, bearings, changed)
    return {row["id"]: row for row in rows}


def outdoor(row):
    for item in row["items"]:
        yield item, sj.transform_cm(item["offsetCm"], row["centerCm"], row["yawDeg"]), row["yawDeg"] + item["yawDeg"]
    for item in row.get("backStock", []):
        yield item, item["locationCm"], row["workYawDeg"] + item["yawDeg"]


def feet(variant, loc, yaw):
    points = np.asarray(mesh(variant).render_verts_m) * 100
    base = np.unique(points[points[:, 2] < points[:, 2].min() + .15], axis=0)
    return world(base, dict(locationCm=loc, yawDeg=yaw))


@lru_cache(None)
def streets():
    return dict(triangles(mesh("SM_Street_D1_Connections")))


def ground(h16, points):
    z = landscape(h16, points).max(axis=0)
    for faces in streets().values():
        z = np.maximum(z, surface(faces, points, 200))
    return z


def shipyard(layout, h16):
    """Build D1 in memory without reading stale Wave 1 placement pages."""
    from import_shuangjin_assets import Plan
    plan = Plan(layout, catalog())
    plan.infrastructure()
    plan.buildings(lambda x, y: bs.grade(h16, x, y))
    for row in district(layout, h16).values():
        for item, loc, yaw in outdoor(row):
            plan.add(1, item["id"], row["id"], item["variant"], loc, yaw,
                     support=item["supportId"], layer=item["layer"])
    recipes = zone.build_room_specs(layout)
    for space in layout["Spaces"]:
        key = space["id"]
        if key not in recipes:
            continue
        lot = plan.lots[space["buildingId"]]
        items = recipes[key](space, lot, catalog())
        bi.validate(items, space, catalog(), lot)
        center = sj.transform_cm(space["anchorCm"], lot["centerCm"], lot["yawDeg"])
        for item in items:
            parent = item["supportId"]
            plan.add(1, key+"_"+item["id"], lot["id"], item["variant"], center,
                     lot["yawDeg"]+space["yawDeg"], item["offsetCm"], item["yawDeg"],
                     "Ground" if parent == "Ground" else key+"_"+parent, item["layer"], key, True)
    zone.build_site_items(plan)
    return plan


def posed(row, lift=0, frame=None):
    loc, yaw = row["locationCm"], row["yawDeg"]
    if frame is not None:
        loc = sj.local_cm(loc, frame["locationCm"], frame["yawDeg"])
        yaw -= frame["yawDeg"]
    return _world_tris(mesh(row["variant"]), loc, yaw, lift)


class TestShipyard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.h16 = bs.terrain()
        cls.plan = shipyard(cls.layout, cls.h16)
        cls.rows = cls.plan.rows
        cls.owned = [r for r in cls.plan.districts[1] if r["spaceId"]
                     or r["ownerId"] in zone.STALLS or r["ownerId"] in zone.SCENES
                     or r["id"].startswith(("Shipyard", "QuayWork_", "FreightRail_", "Flax_"))]

    def test_connectives(self):
        for name in zone.OWNED_CONNECTIVES:
            model, record = mesh(name), catalog()[name]
            faces = np.array(model.render_polys)
            limit = 110000 if name == "SM_Conn_MarketArcade_12" else 25000
            self.assertLessEqual(len(faces), limit)
            self.assertTrue(closed_shell(faces), name)
            self.assertEqual(model.material_names, record["slots"])
            self.assertIn("SOCKET_"+name+"_Foot", model.sockets_cm)
            self.assertTrue(model.collision_hulls)
            vertices = np.array(model.render_verts_m)*100
            a, b, c = vertices[faces].transpose(1, 0, 2)
            vols = np.bincount(component_ids(model), weights=(a * np.cross(b, c)).sum(axis=1) / 6)
            self.assertGreater(float(vols.min()), 0.0, f"{name}: inward solid {vols.argmin()}")
            np.testing.assert_allclose(np.ptp(vertices, axis=0), record["spanCm"], atol=.01)
            row, = [r for r in self.plan.districts[1] if r["variant"] == name]
            # Check each independent shoe and ashlar heel, including the
            # higher timber foot that a whole-mesh minimum would miss.
            roots = []
            for part in mesh_parts(model):
                points = vertices[np.unique(faces[part])]
                z = points[:, 2].min()
                if z < 2:
                    roots.extend(points[points[:, 2] < z+.01])
            self.assertTrue(roots)
            pts = world(roots, row)
            self.assertLessEqual(abs(pts[:, 2]-ground(self.h16, pts)).max(), 1, name)

    def test_work_flax_seams_and_headroom(self):
        model = mesh("SM_Conn_OverheadSpan_01")
        faces = np.asarray(model.render_polys)
        pts = np.asarray(model.render_verts_m)*100
        red = np.asarray(model.color_layers["WindWeights"]).reshape(-1, 3, 4)[:, :, 0]
        self.assertTrue((red[np.array(model.poly_material_indices) == 0] == 0).all())
        moving = 0
        for part in mesh_parts(model):
            if not red[part].any():
                continue
            moving += 1
            self.assertTrue(closed_shell(faces[part]))
            x = np.abs(pts[faces[part], 0])
            self.assertTrue((red[part][x >= 85.99] == 0).all())
            self.assertTrue((red[part][x < 85.99] > 0).all())
            uv = np.asarray(model.uv0_per_corner).reshape(-1, 3, 2)[part]
            self.assertGreater(uv[:, :, 1].min(), .5)
        self.assertEqual(moving, 4)
        for tr in dict(triangles(model)).values():
            crossing = tr[(tr[:, :, 1].min(1) < 200) & (tr[:, :, 1].max(1) > -200)]
            self.assertGreaterEqual(crossing[:, :, 2].min(), 375)

    def test_outdoor_work_and_clearance(self):
        rows = district(self.layout, self.h16)
        keys = {f"STL_D1_{n:03}" for n in (3, 6, 9, 37, 38, 39, 40)}
        self.assertEqual(set(zone.STALLS), keys)
        self.assertEqual(set(zone.SCENES), {f"SCN_D1_{n}" for n in range(25, 30)})
        self.assertEqual(len({rows[f"STL_D1_{n:03}"]["workYawDeg"] for n in (3, 6, 9)}), 3)
        self.assertFalse((set(zone.STALLS) | set(zone.SCENES)) & {"STL_D1_001", "SCN_D1_01", "SCN_D1_02"})
        for key in zone.STALLS | zone.SCENES:
            row = rows[key]
            self.assertGreaterEqual(row["walkLaneClearCm"], 200)
            tops = {}
            for item in row["items"]:
                pos = item["offsetCm"][2]
                if item["supportId"] != "Ground":
                    self.assertEqual(pos, tops[item["supportId"]])
                tops[item["id"]] = pos + catalog()[item["variant"]]["spanCm"][2]
            if key in zone.SCENES:
                self.assertGreaterEqual(sum(i["supportId"] != "Ground" for i in row["items"]), 3)
            # Sweep the standing body and camera through the pitch in lane
            # coordinates. Include returns, neighbouring pitches and curb stock.
            w, d = row["apronCm"]
            for r in self.owned:
                if r["spaceId"]:
                    continue
                u, v, z = sj.local_cm(r["locationCm"], row["workAnchorCm"], row["workYawDeg"])
                if abs(u) > w/2+180 or abs(v+d+100) > 280:
                    continue
                stock = catalog()[r["variant"]]
                if z+stock["boundsCm"][5] <= 0:
                    continue
                tri = _world_tris(mesh(r["variant"]), (u, v, z), r["yawDeg"]-row["workYawDeg"])
                for radius, bottom, top in ((42, 0, 192), (28, 142, 198)):
                    y = -d-row["walkLaneClearCm"]/2
                    hit = ((tri.max(1) > [-w/2, y-radius, bottom]) &
                           (tri.min(1) < [w/2, y+radius, top])).all(1)
                    self.assertFalse(hit.any(), (key, r["id"]))

    def test_rooms_and_sites(self):
        specs = zone.build_room_specs(self.layout)
        self.assertEqual(len(zone.ROOMS), 36)
        original = {f"BLD_D1_{lot:03}_Sp_{floor:02}" for lot, floors in zone.ROOMS.items()
                    for floor in range(1, len(floors) + 1)}
        self.assertEqual(len(original), 62)
        keel = {f"BLD_D1_{n:03}_Sp_01" for n in range(66, 71)} | {"BLD_D1_068_Sp_02"}
        self.assertEqual(set(specs), original | keel)
        for s in self.layout["Spaces"]:
            if s["id"] in specs and s["hasOpenFrontCounter"]:
                for suffix in ("Counter", "Shelves", "WorkBench", "TradeLamp"):
                    self.assertIn(s["id"]+"_"+suffix, self.rows)
        for key in ("BLD_D1_060_Sp_01_Kettle", "SCN_D1_29_Item_2"):
            self.assertIn("M11", self.rows[key]["motionIds"])
        self.assertEqual(sum(r["id"].startswith("Shipyard_") for r in self.owned), len(zone.CURB))

    def test_contact_and_lifted_bvh(self):
        # Mesh contacts, including the two street courses under backing stock.
        # A suspended object separates downwards, a standing one upwards.
        for row in self.owned:
            key, base = row["id"], row["supportId"]
            variant = row["variant"]
            hang = catalog()[variant]["pivot"] == "Suspension"
            if row["spaceId"] and base == "Ground":
                if hang:
                    lot = self.plan.lots[row["ownerId"]]
                    point = sj.local_cm(row["locationCm"], lot["centerCm"], lot["yawDeg"])
                    self.assertTrue(bi.lamp_bears_on_soffit(mesh(lot["design"]), point), key)
                else:
                    lot = self.plan.lots[row["ownerId"]]
                    point = sj.local_cm(row["locationCm"], lot["centerCm"], lot["yawDeg"])
                    pts = feet(variant, point, row["yawDeg"]-lot["yawDeg"])
                    hulls = np.asarray([v for v, _ in mesh(lot["design"]).collision_hulls.values()])*100
                    lo, hi = hulls.min(1), hulls.max(1)
                    floor = np.abs(hi[:, 2]-point[2]) < .05
                    xy = pts[:, None, :2]
                    inside = ((lo[floor, :2]-.01 <= xy) & (xy <= hi[floor, :2]+.01)).all(2)
                    contact = np.abs(pts[:, None, 2]-hi[floor, 2]) <= 1
                    self.assertTrue((inside & contact).any(1).all(), key)
                continue
            pts = feet(variant, row["locationCm"], row["yawDeg"])
            if base in ("Ground", "Street_D1"):
                height = ground(self.h16, pts)
            else:
                tri = posed(self.rows[base])
                if hang:
                    pts = np.array([row["locationCm"]])
                    tri = tri[:, ::-1]
                height = surface(tri, pts, 2)
                self.assertFalse(_bvh_tris_intersect(tri, posed(row, -.01 if hang else .01)), key)
            self.assertLessEqual(abs(pts[:, 2]-height).max(), 1, key)


    def test_adjacent_meshes(self):
        # Broad phase in world space, then triangle tests for close pairs.
        # Include all local vendors, building shells, storefronts, signs, and
        # connectives so no curb addition or work prop clips an adjacent asset.
        def coarse_aabb(row):
            b = catalog()[row["variant"]]["boundsCm"]
            corners = np.array([[x, y, z] for x in (b[0], b[3]) for y in (b[1], b[4]) for z in (b[2], b[5])])
            pts = world(corners, row)
            return pts.min(0), pts.max(0)

        groups = {}
        for row in self.plan.districts[1]:
            if row["spaceId"]:
                group = row["ownerId"]
            elif (not row["variant"].startswith(("SM_Street_", "SM_Shuangjin"))
                  and row["layer"] != "Vessel"
                  and (ROOT / catalog()[row["variant"]]["mesh"]).exists()):
                group = "outside"
            else:
                continue
            groups.setdefault(group, []).append(row)
        active = {r["id"] for r in self.owned} | {
            r["id"] for r in self.plan.districts[1] if r["variant"] in zone.OWNED_CONNECTIVES
        }
        for group, rows in groups.items():
            if group != "outside":
                rows.append(self.rows[group])
                frame = self.rows[group]
                prior = []
                for row in rows:
                    key = row["id"]
                    hang = catalog()[row["variant"]]["pivot"] == "Suspension"
                    tr = posed(row, 0 if key == group else (-.01 if hang else .01), frame)
                    low, high = tr.min((0, 1)), tr.max((0, 1))
                    for other, other_tr, a, b in prior:
                        if key not in active and other["id"] not in active:
                            continue
                        if key == other["supportId"] or row["supportId"] == other["id"]:
                            continue  # covered by the signed contact test
                        if np.all(high > a) and np.all(low < b):
                            nearby = tr[(tr.max(1) >= a).all(1) & (tr.min(1) <= b).all(1)]
                            self.assertFalse(_bvh_tris_intersect(nearby, other_tr), (key, other["id"]))
                    prior.append((row, tr, low, high))
                continue
            boxes = [(row, *coarse_aabb(row)) for row in rows]
            tri_cache = {}
            for i, (row, low, high) in enumerate(boxes):
                key = row["id"]
                for j in range(i + 1, len(boxes)):
                    other, a, b = boxes[j]
                    okey = other["id"]
                    if key not in active and okey not in active:
                        continue
                    if key == other["supportId"] or row["supportId"] == okey:
                        continue
                    if not (np.all(high > a) and np.all(low < b)):
                        continue
                    for r in (row, other):
                        if r["id"] not in tri_cache:
                            shell = r["variant"].startswith(("SM_Kit_", "SM_Storefront_", "SM_Landmark_"))
                            hang = catalog()[r["variant"]]["pivot"] == "Suspension"
                            tri_cache[r["id"]] = posed(r, 0 if shell else (-.01 if hang else .01))
                    t1, t2 = tri_cache[key], tri_cache[okey]
                    t1_near = t1[(t1.max(1) >= a).all(1) & (t1.min(1) <= b).all(1)]
                    t2_near = t2[(t2.max(1) >= low).all(1) & (t2.min(1) <= high).all(1)]
                    if len(t1_near) and len(t2_near):
                        self.assertFalse(_bvh_tris_intersect(t1_near, t2_near), (key, okey))
        # Guard against catalog-OBB collisions with cross-subzone Wave 2 connectives.
        unbuilt = [c for c in self.layout["Connectives"]
                   if self.layout["DistrictById"][c["id"]] == 1
                   and not (ROOT / catalog()[c["design"]]["mesh"]).exists()]
        for row in self.owned:
            if row["spaceId"]:
                continue
            rad = max(catalog()[row["variant"]]["spanCm"][:2]) / 2
            for conn in unbuilt:
                b = catalog()[conn["design"]]["boundsCm"]
                lx, ly, lz = sj.local_cm(row["locationCm"], conn["centerCm"], conn["yawDeg"])
                hit = (b[0] - rad < lx < b[3] + rad and b[1] - rad < ly < b[4] + rad
                       and b[2] < lz + catalog()[row["variant"]]["spanCm"][2] and lz < b[5])
                self.assertFalse(hit, (row["id"], conn["id"]))

    def test_repeat_export(self):
        blender = _resolve_blender_bin()
        if not blender:
            self.skipTest("Blender required for export")
        paths = [ROOT / catalog()[name]["mesh"] for name in zone.OWNED_CONNECTIVES]
        for path in paths:
            self.assertFalse(path.is_symlink())
            self.assertTrue(path.resolve().is_relative_to(ROOT / "Staging/Meshes/Shuangjin/Connectives"))

        def hashes():
            return [hashlib.sha256(path.read_bytes()).digest() for path in paths]

        before = hashes()
        proc = subprocess.run([str(blender), "-b", "-t", "2", "--factory-startup", "--python-exit-code", "1",
                               "--python", "tools/dcc/build_shuangjin_connectives.py", "--", "--subzone", "d1-a"],
                              cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, timeout=150)
        self.assertEqual(proc.returncode, 0, (proc.stdout+proc.stderr)[-1200:])
        self.assertEqual(before, hashes())


    def test_cycles_cameras_and_local_evidence(self):
        from PIL import Image
        cameras = zone.get_cycles_cameras()
        self.assertEqual(cameras["D1_C1_OverviewNW"]["locationCm"], (-23520, -15751, 6724))
        self.assertTrue({"approach", "reverse", "detail_2_3m", "threshold", "18:30", "23:00"}
                        <= {cam["role"] for cam in cameras.values()})
        # The local review sheets are ignored by git and unavailable on CI.
        if not PREVIEW.exists():
            return
        digests = set()
        verdicts = (PREVIEW / "critique_log.md").read_text(encoding="utf-8")
        for n in range(1, 5):
            path = PREVIEW / f"Pass{n}.png"
            self.assertIn(f"Pass {n}", verdicts)
            with Image.open(path) as sheet:
                self.assertEqual(sheet.size, (1024, 1024))
                self.assertEqual(sheet.format, "PNG")
                sheet.verify()
            digests.add(hashlib.sha256(path.read_bytes()).digest())
        self.assertEqual(len(digests), 4)
