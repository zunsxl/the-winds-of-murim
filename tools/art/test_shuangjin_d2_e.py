"""T-TOOL-23: Wave 2 D2 SubZone_E permanent verification suite (ARCH-010).

Verifies all Wave 2 vertical craft invariants for SubZone_E on reloaded FBXs and H16:
- Bespoke ART-033 SM_Conn_MarketArcade_09.fbx (CONN_D2_069 Shrine-Foot Rest Pavilion):
  exact catalog bounds, poly/slot budgets, LINT-ART-11 zero render/UBX intrusion in
  |y| < 100 cm & 5 < z < 360 cm, plinth skirt strictly z <= 0 inside |y| < 100 cm,
  and continuous 42 x 192 cm standing body & 28 cm camera walk-through clearance.
- Upgraded SM_Conn_MasonryRetain_08.fbx (CONN_D2_046 & SouthCanal_Pit):
  exact 280 x 280 x 53 cm curbed tree-pit footprint, open unbridged center, and SoilWrap bed.
- Upgraded SM_Conn_CourtyardWall_08.fbx (CONN_D2_014 & CONN_D2_070 West Moon-Gate Garden):
  exact 690 x 136 x 400 cm bounds, circular Song moon-gate walk-through clearance (>= 300 cm crown).
- Dressed ashlar retaining wall and 51 three-layer interiors including South Terrace:
  non-modulo 3-layer recipes, reloaded-FBX top-Z support contact, Counter/Shelves preservation
  on all 7 open storefronts, clear Plan.floor_fixture() bays on all 29 GF rooms, and global coverage.
- Non-modulo stalls/scenes and SubZone_E site items:
  <= 1.0 cm foot/hanging contact against reloaded FBXs & dual-diagonal H16, lifted-0.1 mm BVH
  zero unintended interpenetration on pavilion bench vignette, M12 incense anchor, zero D3/D6
  boundary encroachment, zero drift on protected D2 IDs, byte-identical repeat FBX export,
  and >= 4 Cycles passes in Saved/Previews/ARCH-010/.
"""
from __future__ import annotations

import hashlib
from itertools import combinations
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/dcc"), str(ROOT / "tools/ue_import"), str(ROOT / "tools/art")]

import shuangjin_common as sj  # noqa: E402
import build_shuangjin_interiors as bi  # noqa: E402
import build_shuangjin_scenes as bs  # noqa: E402
import import_shuangjin_assets as imp  # noqa: E402
from lint_art import check_connective, inspect_fbx_extended, passage_blocked  # noqa: E402
from regions.shuangjin.d2 import PROTECTED_D2_IDS, subzone_e as sze  # noqa: E402
import test_shuangjin_sites as ts  # noqa: E402
from test_shuangjin_d2_a import _bvh_tris_intersect, _world_tris  # noqa: E402
import regions.shuangjin as hooks  # noqa: E402

D3_NORTH_LIMIT_Y_CM = -14700.0
D6_SOUTH_LIMIT_Y_CM = 16300.0

SUBZONE_E_BUILDINGS = tuple(
    [f"BLD_D2_{n:03d}" for n in range(46, 58)]
    + [f"BLD_D2_{n:03d}" for n in range(70, 82)]
    + ["BLD_D2_096", "BLD_D2_097"]
    + ["BLD_D2_099", "BLD_D2_100", "BLD_D2_101"]
)


def d2_plans(layout, heights):
    """Resolve the district in production order against all city reservations."""
    catalog = sj.load_catalog()
    lots, links, conns = ({r["id"]: r for r in layout[k]} for k in ("Lots", "Links", "Connectives"))
    specs = hooks.collect_stall_and_scene_specs(layout, heights)
    context = catalog, lots, links, conns, layout["DistrictById"], heights, specs
    space = bs.reservations(layout, catalog)
    half = catalog["SM_Conn_OverheadSpan_02"]["spanCm"][1] / 2 - 14
    for key, _, x, _ in bs.BAZAAR_SHADES:
        for sign in (-1, 1):
            space.add(bs.box((x, conns[key]["centerCm"][1] + sign * half), 48, 46, 0))
    bearings = specs["ground_bearings"]
    keys = set(specs["stalls"]) | set(specs["scenes"])
    overrides = keys | {k + "_Stock" for k in keys}
    rows = []
    for seed in layout["Stalls"] + layout["Scenes"]:
        if layout["DistrictById"][seed["id"]] != 2:
            continue
        row = bs.resolve(seed, context, space)
        if row["id"] in bs.BAZAAR_PITCHES:
            bs.back_stock([row], links, space, catalog, heights, specs, bearings, overrides)
        rows.append(row)
    bs.back_stock([r for r in rows if r["id"] not in bs.BAZAAR_PITCHES],
                  links, space, catalog, heights, specs, bearings, overrides)
    return {r["id"]: r for r in rows}


def stage_export(root):
    """Build the complete plugin in isolation so legacy meshes stay read-only."""
    for pattern in ("tools/dcc/**/*.py", "quality-gates/**/*.py", "Content/Data/SJ_*.json",
                    "Content/Data/Shuangjin*.json", "Staging/City/Catalog*.json"):
        for src in ROOT.glob(pattern):
            if src.is_symlink():
                raise ValueError(f"Linked export input {src.name}")
            dest = root / src.relative_to(ROOT)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)


def _aabb_overlap(a: np.ndarray, b: np.ndarray, eps: float = 0.01) -> bool:
    """Return True when two 3D AABBs [lo, hi] (cm) overlap by more than eps (0.1 mm = 0.01 cm)."""
    return bool(np.all(np.maximum(a[0], b[0]) < np.minimum(a[1], b[1]) - eps))


def _resolve_blender() -> str | None:
    env_bin = os.environ.get("BLENDER_BIN")
    if env_bin and Path(env_bin).is_file():
        return env_bin
    for name in ("blender.exe", "blender"):
        found = shutil.which(name)
        if found:
            return found
    return None


class TestShuangjinD2SubZoneE(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.heights = bs.terrain()
        cls.lots = {r["id"]: r for r in cls.layout["Lots"]}
        cls.conns = {r["id"]: r for r in cls.layout["Connectives"]}
        cls.owned_exts = {
            stem: inspect_fbx_extended(ROOT / cls.catalog[stem]["mesh"])
            for stem in sze.OWNED_CONNECTIVES
        }
        street_faces = list(ts.triangles(ts.mesh("SM_Street_D2_Connections")))
        cls.street_vis = ts.world(street_faces[0][1], {"locationCm": [0, 0, 0], "yawDeg": 0})
        cls.street_col = ts.world(street_faces[1][1], {"locationCm": [0, 0, 0], "yawDeg": 0})

    def test_ashlar_wall_and_pavilion_preservation(self):
        stem = "SM_Conn_MasonryRetain_12"
        wall = self.owned_exts[stem]
        vertices = np.asarray(wall.render_verts_m) * 100
        np.testing.assert_allclose(vertices.min(axis=0), [-480, -70, -240], atol=.001)
        np.testing.assert_allclose(vertices.max(axis=0), [480, 70, 145], atol=.001)
        self.assertLessEqual(len(wall.render_polys), 25000)
        self.assertEqual(wall.material_names, self.catalog[stem]["slots"])
        self.assertEqual(set(wall.poly_material_indices), {0, 1, 2})
        self.assertIn("SOCKET_" + stem + "_Foot", wall.sockets_cm)
        self.assertTrue(wall.collision_hulls)
        self.assertTrue(all(k.startswith("UBX_" + stem) for k in wall.collision_hulls))
        # Probe down onto the cap, then through the open diamond along Y.
        faces = vertices[np.asarray(wall.render_polys)]
        xs = np.arange(-385, 386, 154)
        rail = vertices[np.isclose(vertices[:, 2], 105)]
        y = rail[:, 1].mean()
        probes = np.array([(x, y, 105) for x in xs])
        np.testing.assert_allclose(ts.surface(faces, probes, 4), 105, atol=.01)
        through = faces[:, ::-1, :][:, :, [0, 2, 1]]
        eyes = np.array([(x, 63, y) for x in xs])
        self.assertTrue(np.isneginf(ts.surface(through, eyes, 141)).all())
        self.assertTrue(np.isfinite(ts.surface(through, eyes + [31, 0, 0], 141)).all())
        placements = {k for k, v in self.conns.items() if v["design"] == stem}
        self.assertEqual(placements, {
            "CONN_D1_091", "CONN_D2_098", "CONN_D2_099", "CONN_D2_100",
            "CONN_D3_107", "CONN_D3_108", "CONN_D4_114", "CONN_D6_122", "CONN_D6_125", "CONN_D6_126",
        })
        for key in placements:
            row = self.conns[key]
            toe = np.array([sj.transform_cm((x, 0, -240), row["centerCm"], row["yawDeg"])
                            for x in range(-480, 481, 40)])
            self.assertTrue((ts.landscape(self.heights, toe) >= toe[:, 2] - 1).all(), key)
            if key.startswith("CONN_D2_"):
                openings = np.array([sj.transform_cm((x, y, 63), row["centerCm"], row["yawDeg"])
                                     for x in xs])
                self.assertTrue((ts.landscape(self.heights, openings) < openings[:, 2]).all(), key)
        pavilion = ROOT / self.catalog["SM_Conn_MarketArcade_09"]["mesh"]
        self.assertEqual(hashlib.sha256(pavilion.read_bytes()).hexdigest(),
                         "68214041cf405150c22b318bd37f9a702ad5ab226daf4770b32665e4423bc221")

    def test_shrine_foot_pavilion_bounds_clearance_and_lint_art_11(self) -> None:
        """SM_Conn_MarketArcade_09 (CONN_D2_069): exact contract, zero |y|<100 intrusion, walkable."""
        stem = "SM_Conn_MarketArcade_09"
        row = self.catalog[stem]
        ext = self.owned_exts[stem]
        verts = np.asarray(ext.render_verts_m) * 100.0
        lo, hi = verts.min(axis=0), verts.max(axis=0)
        for axis in range(3):
            tol = max(1.0, row["spanCm"][axis] * 0.01)
            self.assertLessEqual(abs((hi[axis] - lo[axis]) - row["spanCm"][axis]), tol, f"span axis {axis}")
            self.assertLessEqual(abs(lo[axis] - row["boundsCm"][axis]), tol, f"min axis {axis}")
            self.assertLessEqual(abs(hi[axis] - row["boundsCm"][axis + 3]), tol, f"max axis {axis}")
        self.assertLessEqual(len(ext.render_polys), 65000)
        self.assertEqual(ext.material_names, row["slots"])
        self.assertIn("SOCKET_SM_Conn_MarketArcade_09_Foot", ext.sockets_cm)
        self.assertIn("SOCKET_SM_Conn_MarketArcade_09_Clearance", ext.sockets_cm)
        self.assertEqual(check_connective(ext, row, self.layout), [])

        # Strict LINT-ART-11 guard: zero render vertices in |y| < 100 & 5 < z < 360 cm.
        intrusion = (np.abs(verts[:, 1]) < 100.0) & (verts[:, 2] > 5.0) & (verts[:, 2] < 360.0)
        self.assertFalse(bool(intrusion.any()), "Render intrusion inside |y|<100 & 5<z<360")

        # Retaining plinth skirt strictly below walk plane inside |y| < 100.
        plinth_below = (np.abs(verts[:, 1]) < 100.0) & (verts[:, 2] <= -40.0)
        self.assertTrue(bool(plinth_below.any()), "Missing retaining plinth skirt below z=-40")

        # Continuous standing body (42 x 192 cm) & camera (28 cm) clearance along full X walk lane.
        for x in range(-400, 401, 40):
            self.assertFalse(passage_blocked(ext, (x, 0, 5), 42, 192, along_x=True), f"Body blocked at x={x}")
            self.assertFalse(passage_blocked(ext, (x, 0, 150), 28, 28, along_x=True), f"Cam blocked at x={x}")

    def test_tree_pit_curb_footprint_open_center_and_dual_placements(self) -> None:
        """SM_Conn_MasonryRetain_08 preserves exact 280x280x53 cm curbed open tree pit."""
        stem = "SM_Conn_MasonryRetain_08"
        row = self.catalog[stem]
        ext = self.owned_exts[stem]
        verts = np.asarray(ext.render_verts_m) * 100.0
        lo, hi = verts.min(axis=0), verts.max(axis=0)
        np.testing.assert_allclose(lo, [-140.0, -140.0, 0.0], atol=1.0)
        np.testing.assert_allclose(hi, [140.0, 140.0, 53.0], atol=1.0)
        self.assertLessEqual(len(ext.render_polys), 25000)
        self.assertEqual(ext.material_names, row["slots"])

        # Open center (|x| < 110, |y| < 110) must never be bridged by UBX collision or stone coping.
        for hull_verts, _ in ext.collision_hulls.values():
            hv = np.asarray(hull_verts) * 100.0
            hlo, hhi = hv.min(axis=0), hv.max(axis=0)
            overlaps_center = (hlo[0] < 110.0 and hhi[0] > -110.0 and hlo[1] < 110.0 and hhi[1] > -110.0)
            self.assertFalse(overlaps_center, f"Tree-pit UBX hull bridges open center: {hlo}..{hhi}")

        # SoilWrap must cover center below 53 cm coping rim.
        soil_idx = ext.material_names.index("SoilWrap")
        soil_polys = np.asarray(ext.render_polys)[np.asarray(ext.poly_material_indices) == soil_idx]
        self.assertGreater(len(soil_polys), 0)
        soil_z_max = float(verts[soil_polys, 2].max())
        self.assertGreater(soil_z_max, 35.0)
        self.assertLess(soil_z_max, 45.0)

        # Verify both CONN_D2_046 and SouthCanal_Pit bind to SM_Conn_MasonryRetain_08.
        self.assertEqual(self.conns["CONN_D2_046"]["design"], stem)
        plan = imp.Plan(self.layout, self.catalog)
        plan.infrastructure()
        self.assertEqual(plan.rows["SouthCanal_Pit"]["variant"], stem)

    def test_moon_gate_wall_bounds_and_round_opening_clearance(self) -> None:
        """SM_Conn_CourtyardWall_08 (CONN_D2_014 & CONN_D2_070): exact bounds & circular opening."""
        stem = "SM_Conn_CourtyardWall_08"
        row = self.catalog[stem]
        ext = self.owned_exts[stem]
        verts = np.asarray(ext.render_verts_m) * 100.0
        lo, hi = verts.min(axis=0), verts.max(axis=0)
        for axis in range(3):
            tol = max(1.0, row["spanCm"][axis] * 0.01)
            self.assertLessEqual(abs((hi[axis] - lo[axis]) - row["spanCm"][axis]), tol)
        self.assertLessEqual(len(ext.render_polys), 25000)
        self.assertEqual(ext.material_names, row["slots"])

        # Standing body (42 x 192 cm) & camera (28 cm) pass cleanly through circular moon gate along Y.
        for y in range(-65, 66, 15):
            self.assertFalse(passage_blocked(ext, (0, y, 5), 42, 192, along_x=False), f"Body blocked at y={y}")
            self.assertFalse(passage_blocked(ext, (0, y, 160), 28, 28, along_x=False), f"Cam blocked at y={y}")
        # Crown headroom >= 300 cm at center x = 0.
        self.assertFalse(passage_blocked(ext, (0, 0, 5), 60, 295, along_x=False))

    def test_subzone_e_3layer_interiors_counter_preservation_and_fbx_bearings(self) -> None:
        """All 51 SubZone_E rooms pass validate(), preserve Counter/Shelves, and seat on FBX tops."""
        presets = bi.rooms()
        by_space = {app["spaceId"]: bi.apply_task(p, app) for p in presets for app in p["applications"]}
        e_spaces = [s for s in self.layout["Spaces"] if s["buildingId"] in set(SUBZONE_E_BUILDINGS)]
        self.assertEqual(len(e_spaces), 51)

        open_fronts = [s for s in e_spaces if s["hasOpenFrontCounter"]]
        self.assertEqual(len(open_fronts), 7)

        # Reload actual furniture FBX top Z for every parent variant used in SubZone_E rooms.
        fbx_top_cache = {}
        plan = imp.Plan(self.layout, self.catalog)
        doors = {d["buildingId"]: d for d in self.layout["Doors"] if d["doorId"].endswith("_Door_01")}

        for sp in e_spaces:
            sid = sp["id"]
            self.assertIn(sid, sze.build_room_specs(self.layout))
            items = by_space[sid]
            self.assertTrue({"Primary", "Functional", "Incidental"} <= {o["layer"] for o in items}, sid)
            by_item = {o["id"]: o for o in items}
            if sid in sze._SHOPS:
                lot = self.lots[sp["buildingId"]]
                shell = ts.mesh(lot["design"])
                hulls = np.array([points for points, _ in shell.collision_hulls.values()]) * 100
                low, high = hulls.min(axis=1), hulls.max(axis=1)
                for obj in items:
                    box = np.array(bi.envelope(obj, self.catalog)) + sp["anchorCm"] * 2
                    hits = ((box[:3] < high - .001) & (box[3:] > low + .001)).all(axis=1)
                    self.assertFalse(hits.any(), f"{sid}/{obj['id']} intersects kit collision")
                if sp["floor"] == 0:
                    self.assertTrue({"Counter", "Shelves", "Seat", "WorkBench", "TradeLamp"} <= by_item.keys())
                    self.assertEqual(by_item["Shelves"]["variant"], "SM_Int_Furniture_16")
                    # F16 stock faces local -Y. Keep the backboard against the side wall.
                    shelf = by_item["Shelves"]
                    self.assertEqual(shelf["yawDeg"], -90 if shelf["offsetCm"][0] > 0 else 90)
                    self.assertTrue(bi.lamp_bears_on_soffit(ts.mesh(lot["design"]), by_item["TradeLamp"]["offsetCm"]))
                    self.assertGreaterEqual(sum(o["supportId"] == "Counter" for o in items), 2)
                self._assert_clear(items)
            if sp["hasOpenFrontCounter"]:
                self.assertIn("Counter", by_item, f"{sid} missing required Counter item ID")
                self.assertIn("Shelves", by_item, f"{sid} missing required Shelves item ID")
            for obj in items:
                if obj["supportId"] != "Ground":
                    parent = by_item[obj["supportId"]]
                    pvar = parent["variant"]
                    if pvar not in fbx_top_cache:
                        pext = inspect_fbx_extended(ROOT / self.catalog[pvar]["mesh"])
                        fbx_top_cache[pvar] = float((np.asarray(pext.render_verts_m)[:, 2] * 100.0).max())
                    self.assertLessEqual(abs(obj["offsetCm"][2] - fbx_top_cache[pvar]), 0.1, f"{sid}/{obj['id']}")
            if sp["floor"] == 0:
                hearth = sp["purpose"] in ("Kitchen", "Dining", "Workshop", "TeaParlor")
                fam = "HearthEmbers" if hearth else "InteriorLamp"
                cnt = 4 if hearth else 6
                has_bay = any(
                    plan.floor_fixture(sp, f"SM_Light_{fam}_{i:02d}", doors.get(sp["buildingId"]), items, 0)
                    for i in range(1, cnt + 1)
                )
                self.assertTrue(has_bay, f"{sid}: no clear floor_fixture bay for {fam}")

    def _assert_clear(self, items):
        """Lift children by 0.1 mm relative to the parent before triangle checks."""
        placed = []
        for item in items:
            lift = .01 if item["supportId"] != "Ground" else 0
            if lift:
                parent = next(p for p in items if p["id"] == item["supportId"])
                face = _world_tris(ts.mesh(parent["variant"]), parent["offsetCm"], parent["yawDeg"])
                feet = ts.feet(dict(item, locationCm=item["offsetCm"]))
                err = np.abs(feet[:, 2] - ts.surface(face, feet, 4))
                self.assertLessEqual(err.max(), 1, item["id"])
            tris = _world_tris(ts.mesh(item["variant"]), item["offsetCm"], item["yawDeg"], lift)
            placed.append((item["id"], tris, np.array([tris.min((0, 1)), tris.max((0, 1))])))
        for (a, ta, ba), (b, tb, bb) in combinations(placed, 2):
            if _aabb_overlap(ba, bb, eps=0):
                self.assertFalse(_bvh_tris_intersect(ta, tb), f"{a} intersects {b}")

    def test_stalls_scenes_and_site_items_contacts_bvh_and_motion(self) -> None:
        """<= 1.0 cm foot/hanging contact, spoked-wheel cart, M12 anchor, zero bolster/prop BVH clash."""
        plans = d2_plans(self.layout, self.heights)
        self.assertEqual(len(plans), 112 + 63)
        self.assertEqual(plans["SCN_D2_55"]["lotId"], "BLD_D2_100")
        self.assertEqual(plans["SCN_D2_56"]["lotId"], "BLD_D2_099")
        for key in ("STL_D2_111", "STL_D2_112", "SCN_D2_55", "SCN_D2_56"):
            row = plans[key]
            self.assertLess(row["workAnchorCm"][1], self.conns["CONN_D2_069"]["centerCm"][1])
            self.assertGreaterEqual(row["walkLaneClearCm"], 200)
            self.assertGreaterEqual(len(row["items"]) + len(row.get("backStock", [])), 3)
            items = list(row["items"])
            for stock in row.get("backStock", []):
                offset = sj.local_cm(stock["locationCm"], row["centerCm"], row["yawDeg"])
                items.append(dict(stock, offsetCm=offset, yawDeg=stock["yawDeg"] + row["workYawDeg"] - row["yawDeg"]))
            self._assert_clear(items)

        # Verify non-modulo storytelling & spoked-wheel mule-cart on SCN_D2_43.
        scn43_vars = [it["variant"] for it in plans["SCN_D2_43"]["items"]]
        self.assertIn("SM_Trade_Freight_32", scn43_vars, "SCN_D2_43 must include spoked-wheel mule-cart F32")
        self.assertEqual(plans["SCN_D2_44"]["lotId"], "CONN_D2_069")
        for sc_id in ("SCN_D2_43", "SCN_D2_44", "SCN_D2_55", "SCN_D2_56"):
            inc_yaws = {it["yawDeg"] for it in plans[sc_id]["items"] if it["layer"] == "Incidental"}
            self.assertGreaterEqual(len(inc_yaws), 2, f"{sc_id}: tabletop incidentals must not share 1 straight yaw")

        # Verify <= 1.0 cm foot contact on all SubZone_E stalls, scenes, and back stock.
        for key in (*sze.SUBZONE_E_STALLS, *sze.SUBZONE_E_SCENES):
            p = plans[key]
            for it in p["items"]:
                if it["supportId"] != "Ground":
                    continue
                wx, wy, wz = sj.transform_cm(it["offsetCm"], p["centerCm"], p["yawDeg"])
                pts = ts.feet({"variant": it["variant"], "locationCm": [wx, wy, wz], "yawDeg": p["yawDeg"] + it["yawDeg"]})
                land = ts.landscape(self.heights, pts)
                err = max(
                    float(np.max(abs(pts[:, 2] - np.maximum(ts.surface(self.street_vis, pts, 150.0), land)))),
                    float(np.max(abs(pts[:, 2] - np.maximum(ts.surface(self.street_col, pts, 150.0), land)))),
                )
                self.assertLessEqual(err, 1.0, f"{it['id']} contact error {err:.3f} cm > 1.0 cm")
            for it in p.get("backStock", []):
                if it["supportId"] != "Ground":
                    continue
                pts = ts.feet(dict(it, yawDeg=p["workYawDeg"] + it["yawDeg"]))
                land = ts.landscape(self.heights, pts)
                err = max(
                    float(np.max(abs(pts[:, 2] - np.maximum(ts.surface(self.street_vis, pts, 150.0), land)))),
                    float(np.max(abs(pts[:, 2] - np.maximum(ts.surface(self.street_col, pts, 150.0), land)))),
                )
                self.assertLessEqual(err, 1.0, f"{it['id']} backStock error {err:.3f} cm > 1.0 cm")

        # Verify SubZone_E site items contact, M12 incense anchor, and zero bench-prop interpenetration.
        plan = imp.Plan(self.layout, self.catalog)
        plan.infrastructure()
        plan.buildings(lambda x, y: bs.grade(self.heights, x, y))
        for key in ("BLD_D2_096", "BLD_D2_100"):
            lot = self.lots[key]
            room = next(s for s in self.layout["Spaces"] if s["id"] == key + "_Sp_01")
            items = sze._shop(room, lot, self.catalog)
            for item in items:
                parent = item["supportId"]
                plan.add(2, room["id"] + "_" + item["id"], key, item["variant"],
                         lot["centerCm"], lot["yawDeg"], item["offsetCm"], item["yawDeg"],
                         support=room["id"] + "_" + parent if parent != "Ground" else parent,
                         layer=item["layer"], space=room["id"], dry=True)
        sze.build_site_items(plan)
        self.assertIn("M13", plan.rows["Bookbinder_Brazier"]["motionIds"])
        for key in ("BLD_D2_096", "BLD_D2_100"):
            kettle = plan.rows[key + "_Sp_01_Kettle"]
            self.assertIn("M11", kettle["motionIds"])
            self.assertEqual(kettle["sourceId"], kettle["id"])

        brazier = plan.rows["ShrineFoot_IncenseBrazier"]
        self.assertIn("M12", brazier["motionIds"])
        self.assertEqual(brazier["sourceId"], "ShrineFoot_IncenseBrazier")

        prefixes = ("ShrineFoot_", "WestGarden_", "NorthGate_", "Basketry_", "Bookbinder_")
        site_keys = sorted(k for k in plan.rows if k.startswith(prefixes))
        self.assertGreaterEqual(len(site_keys), 19)

        bench_prop_boxes = {}
        for k in site_keys:
            row = plan.rows[k]
            if row["supportId"] == "Ground":
                pts = ts.feet(row)
                land = ts.landscape(self.heights, pts)
                err = float(np.max(abs(pts[:, 2] - np.maximum(ts.surface(self.street_vis, pts, 150.0), land))))
                self.assertLessEqual(err, 1.0, f"Site {k} ground contact {err:.3f} cm")
                continue
            parent = plan.rows[row["supportId"]]
            hanging = row["variant"].startswith("SM_Light_StreetLantern_")
            _, pfaces = next(ts.triangles(ts.mesh(parent["variant"])))
            pfaces = ts.world(pfaces, parent)
            if hanging:
                pfaces = pfaces[:, ::-1] * [1, 1, -1]
                v = ts.world(np.array(ts.mesh(row["variant"]).render_verts_m) * 100.0, row)
                pts = v[v[:, 2] > v[:, 2].max() - 0.15] * [1, 1, -1]
            else:
                pts = ts.feet(row)
            z = ts.surface(pfaces, pts, 5.0)
            err = float(abs(pts[:, 2] - z).max())
            self.assertLessEqual(err, 1.0, f"Site {k} contact {err:.3f} cm on {row['supportId']}")
            if k.startswith("ShrineFoot_") and not hanging:
                v_world = ts.world(np.array(ts.mesh(row["variant"]).render_verts_m) * 100.0, row)
                # Lift 0.01 cm (0.1 mm) for lifted-BVH interpenetration check against siblings & bolsters.
                v_world[:, 2] += 0.01
                bench_prop_boxes[k] = np.array([v_world.min(axis=0), v_world.max(axis=0)])

        # Zero unintended interpenetration among bench props and against pavilion end bolsters.
        keys_list = list(bench_prop_boxes)
        for i, a in enumerate(keys_list):
            for b in keys_list[i + 1:]:
                self.assertFalse(_aabb_overlap(bench_prop_boxes[a], bench_prop_boxes[b]), f"{a} overlaps {b}")
        # Check rear central bench bolsters (local x in [-89,-77] & [77,89], y in [143,189], z in [56,73]).
        pav = plan.rows["CONN_D2_069"]
        for bx_lo, bx_hi in ((-89.0, -77.0), (77.0, 89.0)):
            b_lo = np.array(sj.transform_cm((bx_lo, 143.0, 56.01), pav["locationCm"], pav["yawDeg"]))
            b_hi = np.array(sj.transform_cm((bx_hi, 189.0, 73.0), pav["locationCm"], pav["yawDeg"]))
            bolster = np.array([np.minimum(b_lo, b_hi), np.maximum(b_lo, b_hi)])
            for k, pbox in bench_prop_boxes.items():
                self.assertFalse(_aabb_overlap(pbox, bolster), f"{k} clips pavilion bolster!")

    def test_zero_d3_d6_boundary_encroachment_and_zero_drift_protection(self) -> None:
        """No SubZone_E building, connective, stall, scene, or site item crosses D3 or D6 borders."""
        for bid in SUBZONE_E_BUILDINGS:
            lot = self.lots[bid]
            _, y0, _, y1 = sj.footprint_bounds(lot)
            self.assertGreater(y0, D3_NORTH_LIMIT_Y_CM, f"{bid} crosses D3 north limit")
            self.assertLess(y1, D6_SOUTH_LIMIT_Y_CM, f"{bid} crosses D6 south limit")

        for cid in ("CONN_D2_014", "CONN_D2_046", "CONN_D2_069", "CONN_D2_070",
                    "CONN_D2_098", "CONN_D2_099", "CONN_D2_100"):
            conn = self.conns[cid]
            ext = self.owned_exts[conn["design"]]
            verts = ts.world(np.asarray(ext.render_verts_m) * 100.0, {"locationCm": conn["centerCm"], "yawDeg": conn["yawDeg"]})
            self.assertGreater(float(verts[:, 1].min()), D3_NORTH_LIMIT_Y_CM, f"{cid} crosses D3 north limit")
            self.assertLess(float(verts[:, 1].max()), D6_SOUTH_LIMIT_Y_CM, f"{cid} crosses D6 south limit")

        # SubZone_E hooks must never touch any protected D2 ID.
        specs = sze.build_stall_and_scene_specs(self.layout, self.heights)
        for group in ("stalls", "scenes", "ground_bearings"):
            self.assertFalse(set(specs[group]) & PROTECTED_D2_IDS, f"Protected D2 ID modified in {group}")

    def test_byte_identical_repeat_fbx_export(self) -> None:
        """Re-running build_shuangjin_connectives --subzone e produces byte-identical FBXs."""
        blender = _resolve_blender()
        if blender is None:
            self.skipTest("Blender binary not available on PATH or BLENDER_BIN")
        before = {
            stem: hashlib.sha256((ROOT / self.catalog[stem]["mesh"]).read_bytes()).hexdigest()
            for stem in sze.OWNED_CONNECTIVES
        }
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        stage_export(root)
        proc = subprocess.run(
            [
                blender, "-b", "-t", "2", "--factory-startup", "--python-exit-code", "1",
                "--python", str(root / "tools/dcc/build_shuangjin_connectives.py"),
                "--", "--subzone", "e",
            ],
            cwd=root,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        after = {
            stem: hashlib.sha256((root / self.catalog[stem]["mesh"]).read_bytes()).hexdigest()
            for stem in sze.OWNED_CONNECTIVES
        }
        self.assertEqual(before, after, "Repeat FBX export is not byte-identical")

    def test_cycles_critique_rounds_logged_when_previews_present(self) -> None:
        """Check the four CPU passes from two rounds of offline review."""
        cameras = sze.get_cycles_cameras()
        self.assertTrue({"Terrace_Rail", "Binder_Threshold", "Celadon_Threshold",
                         "Tea_Threshold", "Tailor_Return", "C10_ShrineFoot"} <= cameras.keys())
        self.assertTrue({"11:00", "18:30", "23:00"} <= {cam["time"] for cam in cameras.values()})
        log_path = ROOT / "Saved/Previews/ARCH-010/critique_log.json"
        if not log_path.is_file():
            self.skipTest("Gitignored Saved/Previews/ARCH-010/critique_log.json not present in clean checkout")
        data = json.loads(log_path.read_text(encoding="utf-8"))
        cycles = data.get("cycles", [])
        self.assertGreaterEqual(len(cycles), 4, "Wave 2 requires >= 4 Cycles critique rounds")
        self.assertEqual(len({c["dir"] for c in cycles}), len(cycles))
        seen = {name for cycle in cycles for name in cycle["verdicts"]}
        self.assertTrue({"Binder_Threshold", "Celadon_Threshold", "Tea_Threshold",
                         "Tailor_Return", "Terrace_Rail"} <= seen)
        for c in cycles[:-1]:
            self.assertGreaterEqual(len(c.get("fixes_applied_for_next_cycle", [])), 2)
        final_verdicts = cycles[-1].get("verdicts", {})
        self.assertIn("C10_ShrineFoot", final_verdicts)
        self.assertTrue(all(v == "PASS" for v in final_verdicts.values()), f"Unresolved verdicts: {final_verdicts}")
        for c in cycles:
            cdir = ROOT / c["dir"]
            cdir.resolve().relative_to(log_path.parent.resolve())
            for cam in c["verdicts"]:
                png = cdir / f"{cam}.png"
                png.resolve().relative_to(cdir.resolve())
                self.assertTrue(png.is_file() and png.stat().st_size > 10000, f"Missing preview {png}")


if __name__ == "__main__":
    unittest.main()
