"""T-TOOL-21. Verify the live D2 A/C hooks before the city placement bake."""

import hashlib
import json
import math
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / part) for part in ("art", "dcc", "ue_import")]

import assemble_shuangjin
import build_shuangjin_interiors as interiors
import build_shuangjin_scenes as scenes
import import_shuangjin_assets as assembly
import regions.shuangjin as hooks
import shuangjin_common as sj
import test_shuangjin_sites as sites
from lint_art import check_connective
from regions.shuangjin import d2
from regions.shuangjin.d2 import subzone_a, subzone_c
from test_shuangjin_d2_a import _bvh_tris_intersect, _world_tris

PREVIEW = ROOT / "Saved/Previews/ARCH-008"
SPAN = "SM_Conn_OverheadSpan_13"
SHOPS = {"BLD_D2_088", "BLD_D2_089", "BLD_D2_091", "BLD_D2_092"}
STALLS = {f"STL_D2_{i}" for i in range(101, 107)}
SCENES = {f"SCN_D2_{i}" for i in (45, 46, 47, 48, 49, 57, 58, 60)}

# LFS oids and resolved D2 protected rows at ce417359. Include stock,
# approach, support and serving poses, not just the original layout seeds.
FROZEN = {
    "SM_Conn_OverheadSpan_02": "a8b2af3cb75e20e9ce88355972947e8cb7b00e1a65b7aa2849305082fc55752b",
    "SM_Conn_OverheadSpan_08": "1f5f9425745d5aff0885b911025d730ceb429d51ddd285679b92e3b6ee0beaf6",
    "SM_Port_StoneArch_03": "2e41e9e382bac9dcac3a631448e62f25131eb11511ce6cb092a1109ddb2e401a",
    "SM_Conn_MarketArcade_04": "389adb3b220913d2ca2b9be4880fddc2a55b676d8ff8691c866ada7ef6caf582",
}
ROUTE_SHA256 = "a2c83a9cd29c3fd9766c8efe9c6b6ffca3a42647288faf585fb9c05e420f2476"


def district_rows(layout, catalog, heights):
    """Use the scene compiler's reservation order with only D2 pitches."""
    lots, links, spans = ({r["id"]: r for r in layout[name]} for name in ("Lots", "Links", "Connectives"))
    specs = hooks.collect_stall_and_scene_specs(layout, heights)
    context = catalog, lots, links, spans, layout["DistrictById"], heights, specs
    area = scenes.reservations(layout, catalog)
    half = catalog["SM_Conn_OverheadSpan_02"]["spanCm"][1] / 2 - 14
    for key, _, x, _ in scenes.BAZAAR_SHADES:
        for side in (-1, 1):
            area.add(scenes.box((x, spans[key]["centerCm"][1] + side*half), 48, 46, 0))
    stocks = {k + "_Stock" for group in ("stalls", "scenes") for k in specs[group]}

    def stock(group):
        scenes.back_stock(group, links, area, catalog, heights, specs, specs["ground_bearings"], stocks)

    rows = {}
    for seed in layout["Stalls"] + layout["Scenes"]:
        key = seed["id"]
        if layout["DistrictById"][key] == 2:
            rows[key] = scenes.resolve(seed, context, area)
            if key in scenes.BAZAAR_PITCHES:
                stock([rows[key]])
    stock([r for key, r in rows.items() if key not in scenes.BAZAAR_PITCHES])
    return rows


def poses(row):
    for item in row["items"]:
        yield dict(item, locationCm=sj.transform_cm(item["offsetCm"], row["centerCm"], row["yawDeg"]),
                   yawDeg=row["yawDeg"] + item["yawDeg"])
    for item in row.get("backStock", []):
        yield dict(item, yawDeg=row["workYawDeg"] + item["yawDeg"])


class BazaarTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.heights = scenes.terrain()
        cls.rows = district_rows(cls.layout, cls.catalog, cls.heights)

    def test_protected_routes(self):
        self.assertEqual(set(FROZEN), d2.FROZEN_D2_FBXS)
        for key, digest in FROZEN.items():
            path = ROOT / self.catalog[key]["mesh"]
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest, key)
        protected = [row for key, row in self.rows.items() if key in d2.PROTECTED_D2_IDS]
        self.assertEqual(len(protected), 16)
        self.assertEqual(hashlib.sha256(json.dumps(protected, sort_keys=True).encode()).hexdigest(), ROUTE_SHA256)

    def test_span_geometry(self):
        row = self.catalog[SPAN]
        mesh = sites.mesh(SPAN)
        self.assertIn(SPAN, subzone_a.OWNED_CONNECTIVES)
        self.assertEqual([560, 280, 464], row["spanCm"])
        self.assertEqual(355, row["headroomClearCm"])
        self.assertEqual(mesh.material_names, ["TimberWrap", "BazaarClothClamp", "ConnectiveStoneClamp"])
        self.assertLessEqual(len(mesh.render_polys), 25000)
        points = np.asarray(mesh.render_verts_m)*100
        np.testing.assert_allclose(np.r_[points.min(0), points.max(0)], row["boundsCm"], atol=.01)
        for key, target in row["sockets"].items():
            np.testing.assert_allclose(mesh.sockets_cm[f"SOCKET_{SPAN}_{key}"], target, atol=.01)
        uses = [r for r in self.layout["Connectives"] if r["design"] == SPAN]
        self.assertEqual({r["id"] for r in uses}, {
            "CONN_D1_086", "CONN_D1_089", "CONN_D2_093", "CONN_D2_094", "CONN_D2_096",
            "CONN_D3_102", "CONN_D3_105", "CONN_D4_110", "CONN_D4_111",
        })
        for use in uses:
            self.assertEqual(check_connective(mesh, row, dict(self.layout, Connectives=[use])), [], use["id"])
        self.assertIn("M15", assembly.motion_tags(row))
        self.assertTrue(mesh.collision_hulls)
        for vertices, _ in mesh.collision_hulls.values():
            hull = np.asarray(vertices) * 100
            if hull[:, 2].min() < 355:
                self.assertGreaterEqual(abs(hull[:, 1]).min(), 100)
                self.assertGreaterEqual(abs(hull[:, 0]).min(), 100)

    def test_span_shoes_cross_paving_and_collision(self):
        measured = set()
        for district in range(1, 5):
            street = list(sites.triangles(sites.mesh(f"SM_Street_D{district}_Connections")))
            for item in sites.placements(district).values():
                if item["variant"] != SPAN:
                    continue
                measured.add(item["id"])
                rim = sites.feet(item)
                for x, y in sj.SHADE_POSTS:
                    center = sites.world((x, y, 0), item)
                    self.assertTrue((np.linalg.norm(rim[:, :2] - center[:2], axis=1) < 24).any())
                for kind, faces in street:
                    land = sites.landscape(self.heights, rim)
                    grade = np.maximum(land, sites.surface(faces, rim, 100))
                    self.assertTrue((grade >= rim[:, 2]).all(), (item["id"], kind))
                    self.assertTrue((grade < item["locationCm"][2] + 32).all(), (item["id"], kind))

        self.assertEqual(measured, {r["id"] for r in self.layout["Connectives"] if r["design"] == SPAN})

    def test_closed_wind_panels(self):
        mesh = sites.mesh(SPAN)
        faces = np.asarray(mesh.render_polys)
        verts = np.asarray(mesh.render_verts_m)
        red = np.asarray(mesh.color_layers["WindWeights"]).reshape(-1, 3, 4)[:, :, 0]
        slots = np.asarray(mesh.poly_material_indices)
        self.assertTrue((red[slots == 0] == 0).all())
        sails = drops = 0
        for part in sites.mesh_parts(mesh):
            self.assertTrue(sites.closed_shell(faces[part]))
            a, b, c = verts[faces[part]].transpose(1, 0, 2)
            self.assertGreater(np.einsum("ij,ij->", a, np.cross(b, c)), 0)
            if red[part].max() == 0:
                continue
            self.assertTrue((slots[part] == 1).all())
            xyz = verts[faces[part]]
            if np.ptp(xyz[:, :, 1]) > 1:
                sails += 1
                x = xyz[:, :, 0]
                pinned = (x == x.min()) | (x == x.max())
            else:
                drops += 1
                pinned = xyz[:, :, 2] == xyz[:, :, 2].max()
            self.assertTrue((red[part][pinned] == 0).all())
        self.assertEqual((sails, drops), (3, 5))

    def test_service_and_shelf_depth(self):
        recipes = hooks.collect_room_specs(self.layout)
        plan = assembly.Plan(self.layout, self.catalog)
        doors = {d["buildingId"]: d for d in self.layout["Doors"] if d["doorId"].endswith("_Door_01")}
        for space in self.layout["Spaces"]:
            owner = space["buildingId"]
            if owner not in SHOPS or space["floor"]:
                continue
            lot = plan.lots[owner]
            key = space["id"]
            items = recipes[key](space, lot, self.catalog)
            interiors.validate(items, space, self.catalog, lot)
            by_id = {i["id"]: i for i in items}
            self.assertEqual(by_id["Kettle"]["supportId"], "Counter")
            self.assertIn(by_id["Shelves"]["variant"], {interiors.model("F16"), interiors.model("F40")})
            self.assertIn("Return", by_id)
            self.assertGreaterEqual(sum("Stool" in i for i in by_id), 2)
            shell = sites.mesh(lot["design"])
            hulls = np.asarray([p for p, _ in shell.collision_hulls.values()])*100
            lo, hi = hulls.min(1), hulls.max(1)
            for item in items:
                box = interiors.envelope(item, self.catalog)
                self.assertFalse(((box[:3] < hi-.001) & (box[3:] > lo+.001)).all(1).any(), item["id"])
                if item["supportId"] == "Ground":
                    for x in (box[0], box[3]):
                        for y in (box[1], box[4]):
                            inside = ((lo[:, :2] <= (x, y)) & ((x, y) <= hi[:, :2])).all(1)
                            self.assertTrue((inside & (abs(hi[:, 2]) < .001)).any(), item["id"])
                    continue
                parent = by_id[item["supportId"]]
                triangles = dict(sites.triangles(sites.mesh(parent["variant"])))["visible"]
                corners = [sj.local_cm((x, y, box[2]), parent["offsetCm"], parent["yawDeg"])
                           for x in (box[0], box[3]) for y in (box[1], box[4])]
                points = np.asarray(corners)
                np.testing.assert_allclose(sites.surface(triangles, points, 1), points[:, 2], atol=.01)

            plan.rows[key + "_Counter"] = by_id["Counter"]
            family = "HearthEmbers" if space["purpose"] == "TeaParlor" else "InteriorLamp"
            for i in range(1, 5 if family == "HearthEmbers" else 7):
                variant = f"SM_Light_{family}_{i:02}"
                offset = plan.floor_fixture(space, variant, doors.get(owner), items)
                if offset:
                    plan.add(2, key + "_Light", owner, variant, lot["centerCm"], lot["yawDeg"], offset)
                    break
            self.assertIn(key + "_Light", plan.rows)
        subzone_a.build_site_items(plan)
        subzone_c.build_site_items(plan)
        for owner in SHOPS:
            key = owner + "_Sp_01"
            lamp = plan.rows[key + "_TradeLamp"]
            shell = sites.mesh(plan.lots[owner]["design"])
            self.assertTrue(interiors.lamp_bears_on_soffit(shell, lamp["offsetCm"]))
            hearth = plan.rows[key + ("_DyeHearth" if owner.endswith("088") else "_Light")]
            self.assertEqual(self.catalog[hearth["variant"]]["category"], "HearthEmbers")
            self.assertTrue({"M11", "M13"} <= set(hearth["motionIds"]))
        lot088 = plan.lots["BLD_D2_088"]
        sp088 = next(s for s in self.layout["Spaces"] if s["id"] == "BLD_D2_088_Sp_01")
        dye_hearth = dict(plan.rows["BLD_D2_088_Sp_01_DyeHearth"])
        dye_hearth["yawDeg"] = dye_hearth["yawDeg"] - lot088["yawDeg"]
        dye_box = interiors.envelope(dye_hearth, self.catalog)
        light088 = dict(plan.rows["BLD_D2_088_Sp_01_Light"])
        light088["yawDeg"] = light088["yawDeg"] - lot088["yawDeg"]
        for item in recipes["BLD_D2_088_Sp_01"](sp088, lot088, self.catalog) + [light088]:
            self.assertFalse(interiors.overlaps(dye_box, interiors.envelope(item, self.catalog)), item["id"])

    def test_pitches_and_aisles(self):
        specs = [zone.build_stall_and_scene_specs(self.layout) for zone in (subzone_a, subzone_c)]
        for group, expected, baseline in (("stalls", STALLS, d2.V0214_BASELINE_STALLS),
                                          ("scenes", SCENES, d2.V0214_BASELINE_SCENES)):
            ids = [key for spec in specs for key in spec[group]]
            self.assertFalse(set(ids) & d2.PROTECTED_D2_IDS)
            self.assertEqual(set(ids) & baseline.keys(), expected)
            self.assertEqual(len({self.rows[key]["task"] for key in expected}), len(expected))
        occupied = scenes.Reservations()
        for key, row in self.rows.items():
            w, d = row["apronCm"]
            origin, yaw = row["workAnchorCm"], row["workYawDeg"]
            lane = row["walkLaneClearCm"]
            self.assertGreaterEqual(lane, 200)
            center = sj.transform_cm((0, -d/2, 0), origin, yaw)
            foot = scenes.box(center, w-2, d-2, yaw)
            approach = sj.transform_cm((0, -d-lane/2, 0), origin, yaw)
            walk = scenes.box(approach, w, lane, yaw)
            self.assertFalse(occupied.blocked(foot) or occupied.blocked(walk, aisle=True), key)
            occupied.add(foot)
            occupied.add(walk, aisle=True)
            if key in SCENES:
                self.assertGreaterEqual(sum(i["supportId"] != "Ground" for i in row["items"]), 3)
            if key in STALLS:
                self.assertEqual(row["items"][0]["variant"], row["design"])
                self.assertTrue(row["backStock"])
        self.assertIn("steamSourceCm", self.rows["STL_D2_104"])

    def span_plan(self):
        plan = assembly.Plan(self.layout, self.catalog)
        for seed in self.layout["Connectives"]:
            if seed["id"] in ("CONN_D2_093", "CONN_D2_094"):
                plan.add(2, seed["id"], seed["id"], SPAN, seed["centerCm"], seed["yawDeg"])
        subzone_a.build_site_items(plan)
        subzone_c.build_site_items(plan)
        return {k: r for k, r in plan.rows.items() if k.startswith(("CONN_D2_093", "CONN_D2_094"))}

    def test_garland_suspensions(self):
        rows = self.span_plan()
        # Assembly normally reads the integrated district bake. Supply the
        # same D2 reservations directly while these recipes are still in flight.
        with patch.object(assemble_shuangjin, "outdoor_recipes", return_value=list(self.rows.values())):
            ties = list(assemble_shuangjin.garland_ties(self.layout, rows, self.catalog, self.heights*1.28+32768))
        self.assertEqual(len(ties), 8)
        span = dict(sites.triangles(sites.mesh(SPAN)))["visible"]
        for row in rows.values():
            if row["variant"] == SPAN:
                continue
            owner = rows[row["supportId"]]
            turn = row["yawDeg"] - owner["yawDeg"]
            line = _world_tris(sites.mesh(row["variant"]), row["offsetCm"], turn)
            self.assertTrue(_bvh_tris_intersect(line, span), row["id"])
            # Only the ferrule touches the rail. No lantern enters the span.
            self.assertFalse(_bvh_tris_intersect(line[line[:, :, 2].min(1) < 410], span))
            self.assertGreaterEqual(line[:, :, 2].min(), 320)
        # Lightweight test plans without offsetCm must still seat spans cleanly.
        minimal = assembly.Plan(self.layout, self.catalog)
        seed = next(r for r in self.layout["Connectives"] if r["id"] == "CONN_D2_094")
        minimal.rows["CONN_D2_094"] = dict(
            id="CONN_D2_094", ownerId="CONN_D2_094", variant=SPAN,
            locationCm=list(seed["centerCm"]), yawDeg=seed["yawDeg"], connectorIds=[],
        )
        subzone_a.seat_span(minimal, "CONN_D2_094", 434.29, 16)
        self.assertEqual(minimal.rows["CONN_D2_094"]["locationCm"][2], 434.29)
        self.assertIn("CONN_D2_094_Near", minimal.rows)
        self.assertIn("CONN_D2_094_Far", minimal.rows)

    def test_paving_and_stock(self):
        ground = []  # Buried span shoes are checked against all nine sites above.
        for key in sorted(STALLS | SCENES):
            placed = {}
            for item in poses(self.rows[key]):
                mesh = sites.mesh(item["variant"])
                base = sites.feet(item)
                if item["supportId"] == "Ground":
                    ground.append(base)
                else:
                    support = placed[item["supportId"]]
                    np.testing.assert_allclose(sites.surface(support, base, 1), base[:, 2], atol=1,
                                               err_msg=item["id"])
                tris = _world_tris(mesh, item["locationCm"], item["yawDeg"])
                for other, neighbor in placed.items():
                    self.assertFalse(_bvh_tris_intersect(tris + (0, 0, .01), neighbor), (item["id"], other))
                placed[item["id"]] = tris
        points = np.concatenate(ground)
        heights = sites.landscape(self.heights, points).max(axis=0)
        for _, triangles in sites.triangles(sites.mesh("SM_Street_D2_Connections")):
            heights = np.maximum(heights, sites.surface(triangles, points, 60))
        error = abs(points[:, 2] - heights).max()
        self.assertLessEqual(error, 1)
        print(f"{len(points)} contact samples, max error {error:.4f} cm")

    def test_stepped_displays(self):
        plan = assembly.Plan(self.layout, self.catalog)
        for key in STALLS:
            primary = next(poses(self.rows[key]))
            plan.add(2, primary["id"], key, primary["variant"], primary["locationCm"], primary["yawDeg"])
        subzone_c.dress_trade_ledges(plan)
        goods = [row for row in plan.rows.values() if row["layer"] == "Incidental"]
        self.assertEqual(len(goods), 4)
        for piece in goods:
            parent = plan.rows[piece["supportId"]]
            shelf = dict(sites.triangles(sites.mesh(parent["variant"])))["visible"]
            feet = sites.feet(dict(piece, locationCm=piece["offsetCm"], yawDeg=piece["yawDeg"]-parent["yawDeg"]))
            np.testing.assert_allclose(sites.surface(shelf, feet, 20), feet[:, 2], atol=.01)
            raised = _world_tris(sites.mesh(piece["variant"]), piece["offsetCm"],
                                 piece["yawDeg"]-parent["yawDeg"], .01)
            self.assertFalse(_bvh_tris_intersect(raised, shelf), piece["id"])

    def test_repeat_export(self):
        mesh = Path(self.catalog[SPAN]["mesh"])
        self.assertEqual(hashlib.sha256((ROOT / mesh).read_bytes()).hexdigest(),
                         "efe38c2049e82c93908950c3300cadbd2e5b5622b9b285b3161acc4e599e486e")
        repeat = PREVIEW / "repeat" / mesh
        if repeat.is_file():
            self.assertEqual((ROOT / mesh).read_bytes(), repeat.read_bytes())

    def test_preview_views(self):
        cameras = {**subzone_a.get_cycles_cameras(), **subzone_c.get_cycles_cameras()}
        views = {"D2_C1_OverviewNW", "A_CeladonRim", "C_WontonPlaza", "C_TeaParlor091", "C_Weaver092",
                 "Span", "A088", "A089"}
        self.assertTrue(views <= cameras.keys())
        for view in views:
            self.assertTrue(all(math.isfinite(x) for x in cameras[view]["locationCm"]))
        # The local review images stay out of Git on CI and the integrated branch.
        if (PREVIEW / "round_1").is_dir() or (PREVIEW / "round_2").is_dir():
            log = (PREVIEW / "critique_log.md").read_text(encoding="utf-8")
            for verdict in ("Canopy", "Plazas", "Interiors", "Lighting"):
                self.assertIn(verdict, log)
            for index in (1, 2):
                for view in views:
                    with Image.open(PREVIEW / f"round_{index}" / f"{view}.png") as image:
                        self.assertEqual(image.size, (1024, 1024))
                        image.verify()
