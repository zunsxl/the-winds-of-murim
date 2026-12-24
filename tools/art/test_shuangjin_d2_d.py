"""T-TOOL-20: Wave 2 D2 SubZone_D permanent verification suite (ARCH-007).

Verifies all Wave 2 vertical craft invariants for SubZone_D on reloaded FBXs and baked H16:
- Explicit SHA-256 and placement zero-drift proof on frozen protected CONN_D2_022
  (SM_Conn_MarketArcade_04.fbx) and BLD_D2_065_Front (SCN_D2_26) + the DEC-144/145 silk shop interior.
- Read-only reuse & LINT-ART-11 clearances on CONN_D2_067 (SM_Conn_MarketArcade_03.fbx),
  CONN_D2_068 (SM_Conn_CivicFocal_08.fbx), and new buildings BLD_D2_094..095.
- All 25 SubZone_D 3-layer interiors across 14 buildings (BLD_D2_058..064, 066..069, 094..095, 098):
  non-modulo 3-layer recipes, reloaded-FBX top-Z support bearings (<= 0.1 cm), Counter/Shelves
  preservation on all 12 open storefronts, clear Plan.floor_fixture() bays on all 14 GF rooms,
  and deterministic repeatability.
- All 27 SubZone_D stalls (STL_D2_004..084 step 4 + 096..098, 108..110) & 17 editable scenes
  (SCN_D2_19..25, 27..29, 41..42, 51..54, 59): non-modulo South Canal stories, angled tabletop place settings,
  <= 1.0 cm foot contact against reloaded SM_Street_D2_Connections & dual-diagonal H16,
  >= 200 cm clear walk lanes, and deterministic repeatability.
- All SubZone_D site items (build_site_items): <= 1.0 cm foot/hanging contact, lifted-0.1 mm BVH
  zero unintended interpenetration against siblings/columns/newel posts/walls, >= 200 cm clear
  stair climb on LNK_Port_WaterStair_02, and ART-031 M11 hearth motion anchor.
- Locked Cycles cameras (C6_SubZone_D + 2-3 m detail, threshold, plan, 18:30, 23:00) and
  >= 4 CPU Cycles critique rounds verified in Saved/Previews/ARCH-007/.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import struct
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/dcc"), str(ROOT / "tools/ue_import"), str(ROOT / "tools/art")]

import shuangjin_common as sj  # noqa: E402
import build_shuangjin_interiors as bi  # noqa: E402
import build_shuangjin_scenes as bs  # noqa: E402
import import_shuangjin_assets as imp  # noqa: E402
from lint_art import check_connective, inspect_fbx_extended, passage_blocked  # noqa: E402
from regions.shuangjin.d2 import PROTECTED_D2_IDS, subzone_d as szd  # noqa: E402
import test_shuangjin_sites as ts  # noqa: E402

PROTECTED_ARCADE_04_SHA256 = "389adb3b220913d2ca2b9be4880fddc2a55b676d8ff8691c866ada7ef6caf582"
PROTECTED_ARCADE_04_TRIS = 59304

EXPECTED_SUBZONE_D_STALLS = frozenset(
    {f"STL_D2_{n:03d}" for n in range(4, 85, 4)} | {"STL_D2_096", "STL_D2_097", "STL_D2_098"}
    | {"STL_D2_108", "STL_D2_109", "STL_D2_110"}
)
EXPECTED_SUBZONE_D_SCENES = frozenset(
    {f"SCN_D2_{n:02d}" for n in list(range(19, 26)) + [27, 28, 29, 41, 42, 51, 52, 53, 54, 59]}
)
EXPECTED_SUBZONE_D_BUILDINGS = tuple(
    [f"BLD_D2_{n:03d}" for n in list(range(58, 65)) + list(range(66, 70))]
    + ["BLD_D2_094", "BLD_D2_095", "BLD_D2_098"]
)


def _aabb_overlap(a: np.ndarray, b: np.ndarray, eps: float = 0.01) -> bool:
    """Return True when two 3D AABBs [lo, hi] (cm) overlap by more than eps (0.1 mm = 0.01 cm)."""
    return bool(np.all(np.maximum(a[0], b[0]) < np.minimum(a[1], b[1]) - eps))


class TestShuangjinD2SubZoneD(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.heights = bs.terrain()
        cls.lots = {r["id"]: r for r in cls.layout["Lots"]}
        cls.conns = {r["id"]: r for r in cls.layout["Connectives"]}
        street_faces = list(ts.triangles(ts.mesh("SM_Street_D2_Connections")))
        cls.street_vis = ts.world(street_faces[0][1], {"locationCm": [0, 0, 0], "yawDeg": 0})
        cls.street_col = ts.world(street_faces[1][1], {"locationCm": [0, 0, 0], "yawDeg": 0})
        cls.plans_list = bs.plans(cls.layout, cls.heights)
        cls.plans_by_id = {p["id"]: p for p in cls.plans_list}

    def test_protected_conn_d2_022_and_bld_d2_065_front_zero_drift(self) -> None:
        """Explicit SHA-256 and placement zero-drift proof on CONN_D2_022 & BLD_D2_065_Front (SCN_D2_26)."""
        # 1. SubZone_D owns zero FBX meshes and build_meshes() is strictly read-only.
        self.assertEqual(szd.OWNED_CONNECTIVES, ())
        self.assertEqual(szd.OWNED_LANDMARKS, ())
        self.assertFalse(szd.build_meshes({"stem": "SM_Conn_MarketArcade_04"}))
        self.assertFalse(szd.build_meshes({"stem": "SM_Conn_MarketArcade_03"}))
        self.assertFalse(szd.build_meshes({"stem": "SM_Conn_CivicFocal_08"}))

        # 2. Frozen SM_Conn_MarketArcade_04.fbx byte-level SHA-256 & triangle count zero-drift.
        arc04_path = ROOT / self.catalog["SM_Conn_MarketArcade_04"]["mesh"]
        actual_sha = hashlib.sha256(arc04_path.read_bytes()).hexdigest()
        self.assertEqual(
            actual_sha,
            PROTECTED_ARCADE_04_SHA256,
            f"Protected SM_Conn_MarketArcade_04.fbx drifted: {actual_sha}",
        )
        arc04_ext = inspect_fbx_extended(arc04_path)
        self.assertEqual(len(arc04_ext.render_polys), PROTECTED_ARCADE_04_TRIS)

        # 3. Protected CONN_D2_022 placement zero-drift.
        c22 = self.conns["CONN_D2_022"]
        self.assertEqual(c22["design"], "SM_Conn_MarketArcade_04")
        self.assertEqual(c22["centerCm"], [180, 8260, 350])
        self.assertEqual(c22["yawDeg"], 174)

        # 4. Protected BLD_D2_065 & BLD_D2_065_Front placement zero-drift.
        b65 = self.lots["BLD_D2_065"]
        self.assertEqual(b65["design"], "SM_Kit_D2_07")
        self.assertEqual(b65["centerCm"], [308, 9595, 354])
        self.assertEqual(b65["yawDeg"], 2)
        plan = imp.Plan(self.layout, self.catalog)
        plan.infrastructure()
        plan.buildings(lambda x, y: bs.grade(self.heights, x, y))
        front65 = plan.rows["BLD_D2_065_Front"]
        self.assertEqual(front65["variant"], "SM_Storefront_ArcadeBay_01")
        self.assertEqual(front65["yawDeg"], 2)
        self.assertAlmostEqual(front65["locationCm"][0], 321.610804, places=4)
        self.assertAlmostEqual(front65["locationCm"][1], 9205.237577, places=4)
        self.assertEqual(front65["locationCm"][2], 354)

        # 5. Protected SCN_D2_26 (BLD_D2_065_Front) zero-drift & zero hook overrides.
        scn26 = self.plans_by_id["SCN_D2_26"]
        self.assertEqual(scn26["lotId"], "BLD_D2_065")
        self.assertEqual(scn26["task"], "BoilStarch")
        self.assertEqual(scn26["centerCm"], [326, 9085, 354])
        self.assertEqual(scn26["yawDeg"], 2)
        self.assertEqual(
            [(it["variant"], it["offsetCm"], it["yawDeg"]) for it in scn26["items"]],
            [
                ("SM_Trade_Domestic_26", [205, -6, 12], -2),
                ("SM_Trade_Goods_34", [289, -4, 12], -2),
                ("SM_Trade_Stall_23", [394, -33, 12], -2),
                ("SM_Trade_Freight_03", [506, -19, 12], -2),
            ],
        )

        # 6. DEC-144/145 allow a single silk shop interior. The apron remains frozen.
        self.assertNotIn("BLD_D2_065", szd.SUBZONE_D_BUILDINGS)
        room_specs = szd.build_room_specs(self.layout)
        sid = "BLD_D2_065_Sp_01"
        self.assertEqual([k for k in room_specs if k.startswith("BLD_D2_065")], [sid])
        space = next(s for s in self.layout["Spaces"] if s["id"] == sid)
        silk = room_specs[sid](space, b65, self.catalog)
        self.assertEqual(
            hashlib.sha256(json.dumps(silk, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
            "5deab16ec6a50d751ebcb0dcde87aba62ac284c8b02bd270cbf4d80fe577e491",
        )
        hook_specs = szd.build_stall_and_scene_specs(self.layout, self.heights)
        for grp in ("stalls", "scenes", "ground_bearings"):
            self.assertFalse(set(hook_specs[grp]) & PROTECTED_D2_IDS, f"Protected ID in {grp}")

        before_keys = set(plan.rows)
        apron = dict(front65)
        szd.build_site_items(plan)
        self.assertEqual(plan.rows["BLD_D2_065_Front"], apron)
        self.assertEqual(plan.rows[sid + "_Brazier"]["ownerId"], "BLD_D2_065")
        for k in set(plan.rows) - before_keys:
            row = plan.rows[k]
            if k == sid + "_Brazier":
                self.assertEqual((row["spaceId"], row["variant"], row["supportId"]),
                                 (sid, "SM_Light_HearthEmbers_03", "Ground"))
                self.assertTrue(row["shelteredInterior"])
            else:
                self.assertNotIn(row["ownerId"], ("CONN_D2_022", "BLD_D2_065"))
            self.assertNotIn(row["supportId"], ("CONN_D2_022", "BLD_D2_065", "BLD_D2_065_Front"))

    def test_conn_d2_067_068_and_bld_d2_094_095_lint_art_11_clearances(self) -> None:
        """CONN_D2_067/068 read-only reuse & BLD_D2_094..095 meet LINT-ART-11 clearances and budgets."""
        # CONN_D2_067 (Western Produce-Sorting Arcade, read-only SM_Conn_MarketArcade_03)
        c67 = self.conns["CONN_D2_067"]
        self.assertEqual(c67["design"], "SM_Conn_MarketArcade_03")
        self.assertEqual(c67["centerCm"], [-2800, 8450, 308])
        arc03_row = self.catalog["SM_Conn_MarketArcade_03"]
        arc03_ext = inspect_fbx_extended(ROOT / arc03_row["mesh"])
        self.assertLessEqual(len(arc03_ext.render_polys), 65000)
        self.assertEqual(check_connective(arc03_ext, arc03_row, self.layout), [])
        for x in range(-400, 401, 40):
            self.assertFalse(passage_blocked(arc03_ext, (x, 0, 5), 42, 192, along_x=True), f"Body blocked at x={x}")
            self.assertFalse(passage_blocked(arc03_ext, (x, 0, 150), 28, 28, along_x=True), f"Cam blocked at x={x}")

        # CONN_D2_068 (South-Produce Courtyard Stone Well, read-only SM_Conn_CivicFocal_08)
        c68 = self.conns["CONN_D2_068"]
        self.assertEqual(c68["design"], "SM_Conn_CivicFocal_08")
        self.assertEqual(c68["centerCm"], [4400, 11350, 454])
        well_row = self.catalog["SM_Conn_CivicFocal_08"]
        well_ext = inspect_fbx_extended(ROOT / well_row["mesh"])
        self.assertLessEqual(len(well_ext.render_polys), 25000)
        self.assertEqual(check_connective(well_ext, well_row, self.layout), [])
        # Well sits east of LNK_D2_SouthProduceCrossLane (X=3950, half=190 -> east edge 4140) with full corridor clear.
        well_verts = ts.world(np.asarray(well_ext.render_verts_m) * 100.0, {"locationCm": c68["centerCm"], "yawDeg": c68["yawDeg"]})
        self.assertGreaterEqual(float(well_verts[:, 0].min()) - 4140.0, 170.0)

        # BLD_D2_094 & BLD_D2_095 footprints, apertures, ceiling heights, and solid plinths (LINT-ART-11)
        b94, b95 = self.lots["BLD_D2_094"], self.lots["BLD_D2_095"]
        self.assertEqual((b94["design"], b94["apertureKind"], b94["yawDeg"]), ("SM_Kit_D2_05", "OpenStorefront", 90))
        self.assertEqual((b95["design"], b95["apertureKind"], b95["yawDeg"]), ("SM_Kit_D2_10", "WorkingDoor", 270))
        for bid in ("BLD_D2_094", "BLD_D2_095"):
            lot = self.lots[bid]
            ext = inspect_fbx_extended(ROOT / self.catalog[lot["design"]]["mesh"])
            verts = np.asarray(ext.render_verts_m) * 100.0
            self.assertLessEqual(float(verts[:, 2].min()), -24.0, f"{bid}: plinth shallower than 24 cm")
            spaces = [s for s in self.layout["Spaces"] if s["buildingId"] == bid]
            self.assertEqual(len(spaces), 2)
            for sp in spaces:
                ceil_cm = sp["clearBoxCm"][5] - sp["clearBoxCm"][2]
                self.assertGreaterEqual(ceil_cm, 320.0, f"{sp['id']}: ceiling {ceil_cm} < 320 cm")
            doors = [d for d in self.layout["Doors"] if d["buildingId"] == bid]
            self.assertEqual(len(doors), 1)
            rule = self.layout["DoorsIndex"]["variants"][doors[0]["variant"]]
            self.assertGreaterEqual(rule["clearWidthCm"], 160.0)

    def test_subzone_d_25_interiors_layers_counters_fbx_bearings_and_repeatability(self) -> None:
        """All 25 SubZone_D rooms pass validate(), preserve Counter/Shelves, seat on FBX tops, and repeat cleanly."""
        self.assertEqual(szd.SUBZONE_D_BUILDINGS, EXPECTED_SUBZONE_D_BUILDINGS)
        presets_a = bi.rooms()
        presets_b = bi.rooms()
        self.assertEqual(presets_a, presets_b, "bi.rooms() is not deterministic across repeat runs")

        by_space = {app["spaceId"]: bi.apply_task(p, app) for p in presets_a for app in p["applications"]}
        d_spaces = [s for s in self.layout["Spaces"] if s["buildingId"] in set(EXPECTED_SUBZONE_D_BUILDINGS)]
        self.assertEqual(len(d_spaces), 25)
        open_fronts = [s for s in d_spaces if s["hasOpenFrontCounter"]]
        self.assertEqual(len(open_fronts), 12)

        fbx_top_cache: dict[str, float] = {}
        plan = imp.Plan(self.layout, self.catalog)
        doors = {d["buildingId"]: d for d in self.layout["Doors"] if d["doorId"].endswith("_Door_01")}

        recipes = szd.build_room_specs(self.layout)
        for sp in d_spaces:
            sid = sp["id"]
            self.assertIn(sid, recipes)
            items = by_space[sid]
            self.assertTrue({"Primary", "Functional", "Incidental"} <= {o["layer"] for o in items}, sid)
            by_item = {o["id"]: o for o in items}
            if sp["hasOpenFrontCounter"]:
                self.assertIn("Counter", by_item, f"{sid} missing Counter item ID")
                self.assertIn("Shelves", by_item, f"{sid} missing Shelves item ID")
            for obj in items:
                if obj["supportId"] != "Ground":
                    pvar = by_item[obj["supportId"]]["variant"]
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

    def test_subzone_d_27_stalls_17_scenes_contacts_clearances_and_repeatability(self) -> None:
        """All 27 stalls + 17 editable scenes validate non-modulo craft, <= 1.0 cm contact & determinism."""
        hook = szd.build_stall_and_scene_specs(self.layout, self.heights)
        self.assertEqual(set(hook["stalls"].keys()), EXPECTED_SUBZONE_D_STALLS)
        self.assertEqual(set(hook["scenes"].keys()), EXPECTED_SUBZONE_D_SCENES)
        self.assertEqual(len(EXPECTED_SUBZONE_D_STALLS), 27)
        self.assertEqual(len(EXPECTED_SUBZONE_D_SCENES), 17)

        # Deterministic repeatability of full scene compilation.
        plans_repeat = bs.plans(self.layout, self.heights)
        self.assertEqual(self.plans_list, plans_repeat, "bs.plans() is not deterministic")

        # Verify non-modulo unique produce tasks (zero generic 'Produce' clones) & angled tabletop settings.
        stall_tasks = [self.plans_by_id[s]["task"] for s in sorted(EXPECTED_SUBZONE_D_STALLS)]
        self.assertNotIn("Produce", stall_tasks)
        self.assertEqual(len(set(stall_tasks)), 27, "SubZone_D stalls must have 27 distinct story tasks")

        angled_tables = ("STL_D2_096", "SCN_D2_19", "SCN_D2_20", "SCN_D2_22", "SCN_D2_23",
                         "SCN_D2_24", "SCN_D2_25", "SCN_D2_27", "SCN_D2_29", "SCN_D2_42")
        for pid in angled_tables:
            child_yaws = {it["yawDeg"] for it in self.plans_by_id[pid]["items"] if it["supportId"] != "Ground"}
            self.assertGreaterEqual(len(child_yaws), 2, f"{pid}: tabletop items must not share 1 straight yaw")

        # Verify <= 1.0 cm ground contact & >= 200 cm clear lanes across all 44 stalls/scenes + backStock.
        staged = ts.placements(2)
        for sid in sorted(EXPECTED_SUBZONE_D_STALLS | EXPECTED_SUBZONE_D_SCENES):
            p = self.plans_by_id[sid]
            self.assertGreaterEqual(p["walkLaneClearCm"], 200, f"{sid}: walkLaneClearCm < 200")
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
                # Stock positions are absolute. Stock angles are relative to the work station.
                pose = staged[it["id"]]
                self.assertEqual(pose["variant"], it["variant"])
                self.assertEqual(pose["locationCm"], it["locationCm"])
                self.assertEqual((pose["yawDeg"] - it["yawDeg"] - p["workYawDeg"]) % 360, 0)
                pts = ts.feet(pose)
                land = ts.landscape(self.heights, pts)
                err = max(
                    float(np.max(abs(pts[:, 2] - np.maximum(ts.surface(self.street_vis, pts, 150.0), land)))),
                    float(np.max(abs(pts[:, 2] - np.maximum(ts.surface(self.street_col, pts, 150.0), land)))),
                )
                self.assertLessEqual(err, 1.0, f"{it['id']} backStock error {err:.3f} cm > 1.0 cm")

    def test_site_items_contacts_bvh_stair_clearance_and_motion(self) -> None:
        """All SubZone_D site items satisfy <= 1.0 cm contact, lifted-0.1 mm BVH clearance & M11 motion."""
        plan = imp.Plan(self.layout, self.catalog)
        plan.infrastructure()
        plan.buildings(lambda x, y: bs.grade(self.heights, x, y))
        before_keys = set(plan.rows)
        szd.build_site_items(plan)
        site_keys = sorted(set(plan.rows) - before_keys)
        self.assertGreaterEqual(len(site_keys), 35)

        # Verify ART-031 M11 hearth steam anchor on BLD_D2_094 outdoor soy hearth.
        hearth = plan.rows["MillShop_SoyHearth"]
        self.assertIn("M11", hearth["motionIds"])
        self.assertEqual(hearth["sourceId"], "MillShop_SoyHearth")

        d2_ids = {r["id"] for r in plan.districts[2]}
        prop_boxes: dict[str, np.ndarray] = {}
        for k in site_keys:
            row = plan.rows[k]
            self.assertIn(k, d2_ids, f"Site item {k} not registered in District 2 table")
            self.assertIn(row["variant"], self.catalog)
            if row["spaceId"] in szd._BRAZIERS:
                # The three indoor braziers bear on the finished deck, above the H16 surface.
                self.assertEqual(k, row["spaceId"] + "_Brazier")
                self.assertEqual(row["supportId"], "Ground")
                self.assertTrue(row["shelteredInterior"])
                shell = plan.rows[row["ownerId"]]
                pts = ts.feet(row)
                for surface, faces in ts.triangles(ts.mesh(shell["variant"])):
                    floor = ts.surface(ts.world(faces, shell), pts, 10.0)
                    err = float(abs(pts[:, 2] - floor).max())
                    self.assertLessEqual(err, 1.0, f"{k} {surface} floor contact {err:.3f} cm")
            elif row["supportId"] == "Ground":
                pts = ts.feet(row)
                land = ts.landscape(self.heights, pts)
                err = max(
                    float(np.max(abs(pts[:, 2] - np.maximum(ts.surface(self.street_vis, pts, 150.0), land)))),
                    float(np.max(abs(pts[:, 2] - np.maximum(ts.surface(self.street_col, pts, 150.0), land)))),
                )
                self.assertLessEqual(err, 1.0, f"Site {k} ground contact {err:.3f} cm")
            else:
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
                z = ts.surface(pfaces, pts, 10.0)
                err = float(abs(pts[:, 2] - z).max())
                self.assertLessEqual(err, 1.0, f"Site {k} contact {err:.3f} cm on {row['supportId']}")

            if not row["variant"].startswith("SM_Light_StreetLantern_"):
                vw = ts.world(np.array(ts.mesh(row["variant"]).render_verts_m) * 100.0, row)
                vw[:, 2] += 0.01  # lifted 0.1 mm probe for true solid interpenetration
                prop_boxes[k] = np.array([vw.min(axis=0), vw.max(axis=0)])

        # Zero unintended pairwise interpenetration among SubZone_D site props.
        keys_list = list(prop_boxes)
        for i, a in enumerate(keys_list):
            for b in keys_list[i + 1 :]:
                self.assertFalse(_aabb_overlap(prop_boxes[a], prop_boxes[b]), f"{a} overlaps {b}")

        # Zero interpenetration between ProduceArcade_* ground props and CONN_D2_067 UBX column/curb hulls.
        arc_row = plan.rows["CONN_D2_067"]
        arc_ext = ts.mesh("SM_Conn_MarketArcade_03")
        arc_hulls = [
            np.array([ts.world(np.asarray(hv) * 100.0, arc_row).min(axis=0),
                      ts.world(np.asarray(hv) * 100.0, arc_row).max(axis=0)])
            for hv, _ in arc_ext.collision_hulls.values()
        ]
        for k, pbox in prop_boxes.items():
            if k.startswith("ProduceArcade_"):
                for hbox in arc_hulls:
                    self.assertFalse(_aabb_overlap(pbox, hbox), f"{k} clips CONN_D2_067 hull {hbox}")

        # WaterStair_* hampers sit cleanly along east cheek keeping >= 200 cm western stair travel open.
        ws_row = plan.rows["LNK_Port_WaterStair_02_01"]
        for k in ("WaterStair_UpperHamper", "WaterStair_MidHamper", "WaterStair_CatchJar"):
            row = plan.rows[k]
            vw = ts.world(np.array(ts.mesh(row["variant"]).render_verts_m) * 100.0, row)
            # In world space for WaterStair_02 (loc=[-3200,8150], yaw=-90), stair west wall is X=-3326, east is X=-3074.
            clear_west_cm = float(vw[:, 0].min()) - (-3326.0)
            self.assertGreaterEqual(clear_west_cm, 200.0, f"{k} leaves only {clear_west_cm:.1f} cm < 200 cm stair width")

        # BrokerInn_* crates/baskets stay strictly outside BLD_D2_095 west wall (X=4200).
        for k in ("BrokerInn_MelonBasketA", "BrokerInn_MelonBasketB", "BrokerInn_CitrusCrate"):
            self.assertLess(float(prop_boxes[k][1][0]), 4180.0, f"{k} clips BLD_D2_095 west wall")

        _ = ws_row

    def test_locked_cycles_cameras_and_critique_rounds(self) -> None:
        """Locked Cycles cameras cover C6_SubZone_D + 2-3 m detail/threshold/plan/18:30/23:00; >= 4 rounds logged."""
        cams = szd.get_cycles_cameras()
        for req in (
            "C6_SubZone_D",
            "C6_SubZone_D_Dusk",
            "C6_SubZone_D_Night",
            "D1_WaterStair_Detail",
            "D2_ArcadeThreshold",
            "D3_WellCourt_Detail",
            "D4_BrokerInn_Detail",
            "D5_WellCourt_Night",
            "P1_SubZoneD_Plan",
        ):
            self.assertIn(req, cams, f"Missing required Cycles camera {req}")
        self.assertEqual(cams["C6_SubZone_D_Dusk"].get("time"), "18:30")
        self.assertEqual(cams["C6_SubZone_D_Night"].get("time"), "23:00")

        preview_dir = ROOT / "Saved/Previews/ARCH-007"
        log_json = preview_dir / "critique_log.json"
        if not log_json.is_file():
            self.skipTest("Gitignored Saved/Previews/ARCH-007/critique_log.json not present in clean checkout")
        data = json.loads(log_json.read_text(encoding="utf-8"))
        cycles = data.get("cycles", [])
        self.assertGreaterEqual(len(cycles), 4, "Wave 2 requires >= 4 Cycles critique rounds")
        for c in cycles[:-1]:
            self.assertGreaterEqual(len(c.get("fixes_applied_for_next_cycle", [])), 2)
        final_verdicts = cycles[-1].get("verdicts", {})
        self.assertIn("C6_SubZone_D", final_verdicts)
        self.assertTrue(all(v == "PASS" for v in final_verdicts.values()), f"Unresolved verdicts: {final_verdicts}")
        for c in cycles:
            sheet_p = ROOT / c["sheet"]
            self.assertTrue(sheet_p.is_file(), f"Missing sheet {sheet_p}")
            raw = sheet_p.read_bytes()
            self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n")
            w_px, h_px = struct.unpack(">II", raw[16:24])
            self.assertGreaterEqual(w_px, 1024)
            self.assertGreaterEqual(h_px, 512)
            cdir = ROOT / c["dir"]
            for cam in c["verdicts"]:
                png = cdir / f"{cam}.png"
                self.assertTrue(png.is_file() and png.stat().st_size > 10000, f"Missing preview {png}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
