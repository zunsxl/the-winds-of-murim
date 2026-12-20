"""T-TOOL-22. Resolve the canal pitches and rooms without publishing staging files."""

import hashlib
import json
from pathlib import Path
import sys
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / name) for name in ("dcc", "ue_import", "art")]

import build_shuangjin_interiors as bi
import build_shuangjin_scenes as bs
import import_shuangjin_assets as imp
import shuangjin_common as sj
import test_shuangjin_sites as sites
from test_shuangjin_d5_a import _bvh_tris_intersect, _world_tris
from regions.shuangjin import d2
from regions.shuangjin.d2 import subzone_b, subzone_d
from tools.terrain.test_shuangjin_terrain import check_veranda

STALLS = {f"STL_D2_{n}" for n in range(107, 111)}
SCENES = {f"SCN_D2_{n}" for n in (50, 51, 52, 53, 54, 59, 61, 62, 63)}
SHOPS = {65: "F34", 94: "F28", 98: "F10"}


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def resolve_d2(layout, catalog, heights, specs):
    """Use the production reservation order, including protected shade feet."""
    lots, links, conns = ({r["id"]: r for r in layout[key]} for key in ("Lots", "Links", "Connectives"))
    context = catalog, lots, links, conns, layout["DistrictById"], heights, specs
    space = bs.reservations(layout, catalog)
    half = catalog["SM_Conn_OverheadSpan_02"]["spanCm"][1] / 2 - 14
    for key, _, x, _ in bs.BAZAAR_SHADES:
        center = conns[key]["centerCm"][1]
        for y in (center - half, center + half):
            space.add(bs.box((x, y), 48, 46, 0))
    rows = {}
    stock_ids = {key + "_Stock" for key in specs["stalls"]}

    def add_back_stock(pitches):
        bs.back_stock(pitches, links, space, catalog, heights, specs, specs["ground_bearings"], stock_ids)

    for seed in layout["Stalls"] + layout["Scenes"]:
        key = seed["id"]
        if layout["DistrictById"][key] != 2:
            continue
        rows[key] = bs.resolve(seed, context, space)
        if key in bs.BAZAAR_PITCHES:
            add_back_stock([rows[key]])
    add_back_stock([row for key, row in rows.items() if key not in bs.BAZAAR_PITCHES])
    return rows


class CanalPromenades(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.heights = bs.terrain()
        cls.spaces = {s["id"]: s for s in cls.layout["Spaces"]}
        cls.rooms = d2.collect_room_specs(cls.layout)
        cls.owned_rooms = sorted(
            set(subzone_b.build_room_specs(cls.layout)) | set(subzone_d.build_room_specs(cls.layout))
        )
        cls.plan = imp.Plan(cls.layout, cls.catalog)
        cls.plan.infrastructure()
        cls.plan.buildings(lambda x, y: bs.grade(cls.heights, x, y))
        cls.plan.veranda()
        before_sites = set(cls.plan.rows)
        subzone_b.build_site_items(cls.plan)
        subzone_d.build_site_items(cls.plan)
        cls.site_rows = [cls.plan.rows[k] for k in cls.plan.rows if k not in before_sites]
        cls.specs = d2.collect_stall_and_scene_specs(cls.layout, cls.heights)
        cls.pitches = resolve_d2(cls.layout, cls.catalog, cls.heights, cls.specs)
        cls.street = [
            sites.world(t, dict(yawDeg=0, locationCm=(0, 0, 0)))
            for _, t in sites.triangles(sites.mesh("SM_Street_D2_Connections"))
        ]
        cls._bearing_cache = {}
        cls._shell_cache = {}
        cls._shell_tris_cache = {}
        cls.authored_specs = [mod.build_stall_and_scene_specs(cls.layout) for mod in (subzone_b, subzone_d)]
        cls.owned_pitch_keys = {k for spec in cls.authored_specs for g in ("stalls", "scenes") for k in spec[g]}

    @classmethod
    def shell_tris(cls, design):
        if design not in cls._shell_tris_cache:
            cls._shell_tris_cache[design] = _world_tris(sites.mesh(design), (0, 0, 0), 0, 0.0)
        return cls._shell_tris_cache[design]

    def _posed_tris(self, row, lift=0.0):
        return _world_tris(sites.mesh(row["variant"]), row["locationCm"], row["yawDeg"], lift)

    def _coarse_aabb(self, row):
        b = self.catalog[row["variant"]]["boundsCm"]
        corners = np.array([[x, y, z] for x in (b[0], b[3]) for y in (b[1], b[4]) for z in (b[2], b[5])])
        pts = sites.world(corners, row)
        return pts.min(0), pts.max(0)

    def _build_outdoor_rows(self):
        rows = [
            r for r in self.plan.districts[2]
            if not r["spaceId"]
            and not r["variant"].startswith(("SM_Street_", "SM_Shuangjin"))
            and r["layer"] != "Vessel"
            and (ROOT / self.catalog[r["variant"]]["mesh"]).exists()
        ]
        for key, pitch in self.pitches.items():
            for obj in pitch["items"]:
                loc = sj.transform_cm(obj["offsetCm"], pitch["centerCm"], pitch["yawDeg"])
                rows.append(dict(
                    id=obj["id"], ownerId=key, variant=obj["variant"], layer=obj["layer"],
                    locationCm=loc, yawDeg=pitch["yawDeg"] + obj["yawDeg"], supportId=obj["supportId"],
                ))
            for obj in pitch.get("backStock", []):
                rows.append(dict(
                    id=obj["id"], ownerId=key, variant=obj["variant"], layer=obj["layer"],
                    locationCm=obj["locationCm"], yawDeg=pitch["workYawDeg"] + obj["yawDeg"], supportId=obj["supportId"],
                ))
        return rows

    @classmethod
    def top_triangles(cls, variant):
        if variant not in cls._bearing_cache:
            ext = sites.mesh(variant)
            verts = np.asarray(ext.render_verts_m) * 100
            tris = verts[np.asarray(ext.render_polys)]
            top = cls.catalog[variant]["spanCm"][2]
            cls._bearing_cache[variant] = tris[np.all(abs(tris[:, :, 2] - top) < .001, axis=1), :, :2]
        return cls._bearing_cache[variant]

    @classmethod
    def shell_hulls(cls, design):
        if design not in cls._shell_cache:
            keys = [design + "_Int", design + "_Ext"] if design.startswith("SM_Landmark_") else [design]
            hulls = [verts for k in keys for verts, _ in sites.mesh(k).collision_hulls.values()]
            arr = np.asarray(hulls) * 100
            cls._shell_cache[design] = (arr.min(axis=1), arr.max(axis=1))
        return cls._shell_cache[design]

    def test_frozen_seams(self):
        hashes = {
            "SM_Conn_MarketArcade_04": "389adb3b220913d2ca2b9be4880fddc2a55b676d8ff8691c866ada7ef6caf582",
            "SM_Landmark_CanalWarehouse_Ext": "095bb95730f3103d1b74051712568e73e1cd4622edcdfa83b1e440346d30333e",
            "SM_Landmark_CanalWarehouse_Int": "6aea94807fd2e6980430b2a7d516cd955955b3ff44ebea42f9eba8b03b695160",
        }
        for name, expected in hashes.items():
            path = ROOT / self.catalog[name]["mesh"]
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), expected, name)
        apron = {k: v for k, v in self.plan.rows.items()
                 if k == "BLD_D2_065_Front" or k.startswith(("SilkBay_", "QuayTea_", "CONN_D2_022"))}
        self.assertEqual(digest(apron), "47169f0919318b736e545f290e9306d12d666ee0d41224ff8aae29687ae476cb")
        self.assertEqual(digest(self.pitches["SCN_D2_26"]),
                         "3d1cbbbfee291a11d97b389dc05f065b2bcf988b8f1043e1c1ec2f0c87169f2f")
        halls = {k: fn(self.spaces[k], self.plan.lots["LM_CanalWarehouse"], self.catalog)
                 for k, fn in self.rooms.items() if k.startswith("LM_CanalWarehouse_")}
        self.assertEqual(digest(halls), "4bd25bf4f179ec39964db831dc3cf9889cac9134a3410f108aa67700601f7173")
        warehouse = {k: v for k, v in self.plan.rows.items()
                     if k.startswith(("WarehouseGantry_", "WarehouseHall_", "SM_Landmark_CanalWarehouse_"))}
        self.assertEqual(digest(warehouse), "aa6f0e8e4c3cd5b65ebe115f9b005d83167212edd1c37b4601909177d3e7314a")
        self.assertEqual([k for k in self.rooms if k.startswith("BLD_D2_065")], ["BLD_D2_065_Sp_01"])

    def test_dry_veranda_and_exposed_towpath(self):
        with Image.open(ROOT / "Staging/Terrain/T_Shuangjin_Mask_InteriorDry.png") as mask:
            check_veranda(self, np.asarray(mask))

    def test_reseated_thresholds(self):
        for number, z, detail in ((85, 350, "SashRail"), (95, 438, "OrderSlip")):
            owner = f"BLD_D2_{number:03}"
            self.assertEqual(self.plan.rows[owner]["locationCm"][2], z)
            door = next(r for r in self.layout["Doors"] if r["doorId"] == owner + "_Door_01")
            cover = next(r for r in self.layout["Cover"] if r["ownerId"] == owner)
            self.assertEqual((door["locationCm"][2], cover["boxCm"][2]), (z, z))
            air = next(r for r in self.layout["Links"] if r["id"] == "LNK_Air_" + owner)
            self.assertEqual(air["pointsCm"][0][2], z + 520)
            self.assertIn(detail, self.check_room(owner))
        linen = self.pitches["SCN_D2_54"]
        self.assertEqual(linen["lotId"], "BLD_D2_095")
        self.assertEqual(linen["linkId"], self.plan.lots["BLD_D2_095"]["streetLinkId"])
        # The linen stand rests on the lower cross-lane course, not the sill.
        self.assertEqual(linen["workAnchorCm"][2], 404)

    def check_space(self, sid):
        space = self.spaces[sid]
        owner = space["buildingId"]
        lot = self.plan.lots[owner]
        recipe = self.rooms[sid]
        items = recipe(space, lot, self.catalog)
        self.assertEqual(items, recipe(space, lot, self.catalog))
        by_id = {o["id"]: o for o in items}
        if sid in subzone_d._BRAZIERS:
            hearth = self.plan.rows[sid + "_Brazier"]
            self.assertTrue(hearth["shelteredInterior"])
            self.assertEqual(hearth["spaceId"], sid)
            self.assertEqual(hearth["sourceId"], hearth["id"])
            self.assertTrue({"M11", "M13"} <= set(hearth["motionIds"]))
            extras = [bi.item("Brazier", hearth["variant"], hearth["offsetCm"], 0, "Fixture")]
            shelf = by_id["Shelves"]
            lamp = f"SM_Light_InteriorLamp_{1 + int(owner[-3:]) % 6:02}"
            extras.append(bi.on_top(shelf, "ShelfLamp", lamp, (37, 0), "Fixture"))
            # Plan.dressing chooses its floor lamp before site hooks run.
            for index in range(1, 7):
                variant = f"SM_Light_InteriorLamp_{index:02}"
                pos = self.plan.floor_fixture(space, variant, None, items)
                self.assertIsNotNone(pos)
                light = bi.item("Light", variant, pos, 0, "Fixture")
                bi.validate(items + extras + [light], space, self.catalog, lot)
            items += extras
        bi.validate(items, space, self.catalog, lot)
        lo, hi = self.shell_hulls(lot["design"])
        for item in items:
            local = bi.envelope(item, self.catalog)
            box = [v + space["anchorCm"][i % 3] for i, v in enumerate(local)]
            hits = ((box[:3] < hi - .001) & (box[3:] > lo + .001)).all(axis=1)
            self.assertFalse(hits.any(), (sid, item["id"]))
            if item["id"] == "TradeLamp":
                self.assertTrue(bi.lamp_bears_on_soffit(sites.mesh(lot["design"]), item["offsetCm"]))
            elif item["supportId"] == "Ground":
                floor = abs(hi[:, 2] - box[2]) < .001
                for x in (box[0], box[3]):
                    for y in (box[1], box[4]):
                        inside = ((lo[:, :2] - .001 <= (x, y)) & ((x, y) <= hi[:, :2] + .001)).all(axis=1)
                        self.assertTrue((floor & inside).any(), (sid, item["id"], x, y))
            else:
                parent = by_id[item["supportId"]]
                tris = self.top_triangles(parent["variant"])
                edges = np.roll(tris, -1, axis=1) - tris
                for x in (local[0], local[3]):
                    for y in (local[1], local[4]):
                        pt = sj.local_cm((x, y, local[2]), parent["offsetCm"], parent["yawDeg"])
                        delta = np.array(pt[:2]) - tris
                        cross = edges[:, :, 0] * delta[:, :, 1] - edges[:, :, 1] * delta[:, :, 0]
                        self.assertTrue((cross >= -.001).all(axis=1).any(), (sid, item["id"], parent["variant"]))
        return by_id

    def check_room(self, owner):
        return self.check_space(owner + "_Sp_01")

    def test_shop_commissions(self):
        for number, stock in SHOPS.items():
            with self.subTest(shop=number):
                items = self.check_room(f"BLD_D2_{number:03}")
                self.assertEqual(items["Shelves"]["variant"], bi.model(stock))
                self.assertIn("TradeLamp", items)
                self.assertTrue({"Seat", "Stool0"} & items.keys())
                self.assertGreaterEqual(sum(o["supportId"] == "Counter" for o in items.values()), 2)
                self.assertGreaterEqual(sum(o["supportId"] == "WorkBench" for o in items.values()), 3)
                self.assertGreater(items["Counter"]["offsetCm"][0], 100)

    def test_owned_rooms_and_site_items(self):
        self.assertEqual(len(self.owned_rooms), 84)
        for sid in self.owned_rooms:
            self.check_space(sid)
        for row in self.site_rows:
            if row["supportId"] == "Ground":
                if row["shelteredInterior"]:
                    continue
                pts = sites.feet(row)
                terrain = sites.landscape(self.heights, pts)
                for faces in self.street[:2]:
                    z = np.maximum(terrain, sites.surface(faces, pts, 150))
                    self.assertLessEqual(abs(z - pts[:, 2]).max(), 1, row["id"])
            else:
                if self.catalog[row["variant"]].get("pivot") == "Suspension":
                    continue
                parent = self.plan.rows[row["supportId"]]
                pts = sites.feet(row)
                _, faces = next(sites.triangles(sites.mesh(parent["variant"])))
                z = sites.surface(sites.world(faces, parent), pts, 2)
                self.assertLessEqual(abs(z - pts[:, 2]).max(), 1, row["id"])

    def test_pitch_ownership_and_seating(self):
        authored = [mod.build_stall_and_scene_specs(self.layout) for mod in (subzone_b, subzone_d)]
        owned_keys = set()
        for group, expected, first in (("stalls", STALLS, 101), ("scenes", SCENES, 45)):
            ids = [k for spec in authored for k in spec[group]]
            self.assertFalse(d2.PROTECTED_D2_IDS.intersection(ids))
            self.assertCountEqual([k for k in ids if int(k.split("_")[-1]) >= first], expected)
            owned_keys.update(ids)
        self.assertGreaterEqual(len(self.street), 2)
        for key in sorted(owned_keys):
            row = self.pitches[key]
            self.assertGreaterEqual(row["walkLaneClearCm"], 200)
            if key in STALLS:
                self.assertTrue(row.get("backStock"), key)
                self.assertEqual(row["items"][0]["variant"], row["design"])
                if key != "STL_D2_107":
                    self.assertGreaterEqual(sum(o["supportId"] != "Ground" for o in row["backStock"]), 3)
            elif key in SCENES:
                self.assertGreaterEqual(sum(o["supportId"] != "Ground" for o in row["items"]), 3)
            poses = {}
            occupied = []
            for obj in row["items"] + row.get("backStock", []):
                if "locationCm" in obj:
                    pose = dict(obj, yawDeg=obj["yawDeg"] + row["workYawDeg"])
                else:
                    xyz = sj.transform_cm(obj["offsetCm"], row["centerCm"], row["yawDeg"])
                    pose = dict(obj, locationCm=xyz, yawDeg=row["yawDeg"] + obj["yawDeg"])
                poses[obj["id"]] = pose
                w, d, h = self.catalog[obj["variant"]]["spanCm"]
                base = pose["locationCm"][2]
                rect = bs.box(pose["locationCm"], w, d, pose["yawDeg"])
                for lo, hi, other, label in occupied:
                    if lo < base + h and base < hi:
                        self.assertFalse(bs.overlaps(rect, other), (obj["id"], label))
                occupied.append((base, base + h, rect, obj["id"]))
                pts = sites.feet(pose)
                if obj["supportId"] == "Ground":
                    terrain = sites.landscape(self.heights, pts)
                    for faces in self.street[:2]:
                        z = np.maximum(terrain, sites.surface(faces, pts, 150))
                        self.assertLessEqual(abs(z - pts[:, 2]).max(), 1, obj["id"])
                else:
                    parent = poses[obj["supportId"]]
                    _, faces = next(sites.triangles(sites.mesh(parent["variant"])))
                    z = sites.surface(sites.world(faces, parent), pts, 1)
                    self.assertLessEqual(abs(z - pts[:, 2]).max(), 1, obj["id"])

    def test_interior_lifted_bvh_and_catalog_traces(self):
        placed_traces = set()
        for sid in self.owned_rooms:
            space = self.spaces[sid]
            lot = self.plan.lots[space["buildingId"]]
            items = list(self.rooms[sid](space, lot, self.catalog))
            if sid in subzone_d._BRAZIERS:
                hearth = self.plan.rows[sid + "_Brazier"]
                items.append(bi.item("Brazier", hearth["variant"], hearth["offsetCm"], 0, "Fixture"))
            placed_traces.update(o["variant"] for o in items)
            entries = []
            for obj in items:
                hang = self.catalog[obj["variant"]].get("pivot") == "Suspension"
                loc = [obj["offsetCm"][i] + space["anchorCm"][i] for i in range(3)]
                tr = _world_tris(sites.mesh(obj["variant"]), loc, obj["yawDeg"], -0.01 if hang else 0.01)
                entries.append((obj, tr, tr.min((0, 1)), tr.max((0, 1))))
            for i, (o1, t1, lo1, hi1) in enumerate(entries):
                for o2, t2, lo2, hi2 in entries[i + 1:]:
                    if o1["id"] == o2["supportId"] or o2["id"] == o1["supportId"]:
                        continue
                    if np.all(hi1 > lo2) and np.all(lo1 < hi2):
                        t1_n = t1[(t1.max(1) >= lo2).all(1) & (t1.min(1) <= hi2).all(1)]
                        t2_n = t2[(t2.max(1) >= lo1).all(1) & (t2.min(1) <= hi1).all(1)]
                        if len(t1_n) and len(t2_n):
                            self.assertFalse(_bvh_tris_intersect(t1_n, t2_n), (sid, o1["id"], o2["id"]))
            if lot["kind"] == "Modular":
                sh = self.shell_tris(lot["design"])
                for o1, t1, lo1, hi1 in entries:
                    sh_n = sh[(sh.max(1) >= lo1).all(1) & (sh.min(1) <= hi1).all(1)]
                    if len(sh_n):
                        self.assertFalse(_bvh_tris_intersect(t1, sh_n), (sid, o1["id"], lot["design"]))
        self.assertTrue({"SM_Trace_Ceramic_13", "SM_Trace_Medicine_19", "SM_Trace_Medicine_20"} <= placed_traces)

    def test_outdoor_lifted_bvh_and_walk_clearance(self):
        rows = self._build_outdoor_rows()
        active = {r["id"] for r in self.site_rows if not r["spaceId"]} | {
            r["id"] for r in rows if r["ownerId"] in self.owned_pitch_keys
        }
        boxes = [(r, *self._coarse_aabb(r)) for r in rows]
        tri_cache = {}
        for i, (row, low, high) in enumerate(boxes):
            key = row["id"]
            for other, a, b_hi in boxes[i + 1:]:
                okey = other["id"]
                if key not in active and okey not in active:
                    continue
                if key == other["supportId"] or row["supportId"] == okey:
                    continue
                if not (np.all(high > a) and np.all(low < b_hi)):
                    continue
                for r in (row, other):
                    if r["id"] not in tri_cache:
                        shell = r["variant"].startswith(("SM_Kit_", "SM_Storefront_", "SM_Landmark_"))
                        hang = self.catalog[r["variant"]].get("pivot") == "Suspension"
                        tri_cache[r["id"]] = self._posed_tris(r, 0.0 if shell else (-0.01 if hang else 0.01))
                t1, t2 = tri_cache[key], tri_cache[okey]
                t1_n = t1[(t1.max(1) >= a).all(1) & (t1.min(1) <= b_hi).all(1)]
                t2_n = t2[(t2.max(1) >= low).all(1) & (t2.min(1) <= high).all(1)]
                if len(t1_n) and len(t2_n):
                    self.assertFalse(_bvh_tris_intersect(t1_n, t2_n), (key, okey))
        self._check_unbuilt_and_walk_sweeps(rows, active)

    def _check_unbuilt_and_walk_sweeps(self, rows, active):
        unbuilt = [
            c for c in self.layout["Connectives"]
            if self.layout["DistrictById"][c["id"]] == 2
            and not (ROOT / self.catalog[c["design"]]["mesh"]).exists()
        ]
        for row in rows:
            if row["id"] not in active:
                continue
            rad = max(self.catalog[row["variant"]]["spanCm"][:2]) / 2
            height = self.catalog[row["variant"]]["spanCm"][2]
            for conn in unbuilt:
                b = self.catalog[conn["design"]]["boundsCm"]
                lx, ly, lz = sj.local_cm(row["locationCm"], conn["centerCm"], conn["yawDeg"])
                hit = (b[0] - rad < lx < b[3] + rad and b[1] - rad < ly < b[4] + rad
                       and b[2] < lz + height and lz < b[5])
                self.assertFalse(hit, (row["id"], conn["id"]))
        props = [r for r in rows if r["layer"] not in ("Structure", "Storefront", "Door", "Connective")]
        for key in sorted(self.owned_pitch_keys):
            pitch = self.pitches[key]
            w, d = pitch["apronCm"]
            y = -d - pitch["walkLaneClearCm"] / 2
            for r in props:
                u, v, z = sj.local_cm(r["locationCm"], pitch["workAnchorCm"], pitch["workYawDeg"])
                if abs(u) > w / 2 + 180 or abs(v + d + 100) > 280:
                    continue
                if z + self.catalog[r["variant"]]["boundsCm"][5] <= 0:
                    continue
                tri = _world_tris(sites.mesh(r["variant"]), (u, v, z), r["yawDeg"] - pitch["workYawDeg"])
                for radius, bottom, top in ((42, 0, 192), (28, 142, 198)):
                    hit = ((tri.max(1) > [-w / 2, y - radius, bottom]) &
                           (tri.min(1) < [w / 2, y + radius, top])).all(1)
                    self.assertFalse(hit.any(), (key, r["id"]))

    def test_cycles_views(self):
        cameras = d2.collect_cycles_cameras()
        expected = {"D2_C4_SubZone_B", "Silk_5B", "Mill_094", "Brinery_098", "ProduceAvenue", "Veranda_8A"}
        self.assertTrue(expected <= cameras.keys())
        self.assertEqual(cameras["D2_C4_SubZone_B"]["locationCm"], (-2000, -5800, 718))
        # Local render evidence never ships. Check the per-view critiques
        # against the actual plates when reviewing this ticket worktree.
        preview = ROOT / "Saved/Previews/ARCH-009"
        if not preview.is_dir():
            return
        critiques = json.loads((preview / "critiques.json").read_text(encoding="utf8"))
        self.assertGreaterEqual(len({entry["round"] for entry in critiques}), 4)
        self.assertTrue(expected <= {entry["camera"] for entry in critiques})
        self.assertTrue({"1830", "2300"} <= {entry["time"] for entry in critiques})
        for entry in critiques:
            self.assertTrue(entry["verdict"].strip())
            name = f"r{entry['round']}-{entry['camera']}-{entry['time']}.png"
            self.assertEqual(Path(name).name, name)
            with Image.open(preview / name) as plate:
                self.assertEqual(plate.size, (1024, 1024))
                plate.verify()


if __name__ == "__main__":
    unittest.main()
