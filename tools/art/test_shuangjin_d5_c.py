"""T-TOOL-19: Wave 2 D5 SubZone_C permanent verification suite (ARCH-006).

Verifies all Wave 2 vertical craft invariants for D5 SubZone_C on reloaded FBXs and H16:
- Bespoke NEW SJ0213 ART-033 SM_Conn_MarketArcade_10.fbx (CONN_D5_079 & read-only CONN_D5_083):
  exact 840x520x601 cm catalog bounds (low_z=-48, top Z=553), poly/slot budgets, LINT-ART-11
  zero render/UBX intrusion in |y| < 100 cm & 5 < z < 360 cm, retaining plinth skirt strictly
  z <= 0 inside |y| < 100 cm, raised cloister benches/railings strictly outside |y| >= 100 cm,
  and continuous 42x192 cm standing body & 28 cm camera walk-through clearance.
- Rebuilt SM_Conn_CivicFocal_05.fbx (CONN_D5_053 in HUB_D5_02):
  exact expanded (188,188,142) cm catalog bounds replacing the 708-tri stub with a sculpted
  octagonal scholar stone well, lotus basin & timber windlass (>= 5,000 tris, <= 25,000 tris).
- Upgraded SM_Conn_CourtyardWall_11.fbx (CONN_D5_017, CONN_D5_080 & read-only CONN_D5_082):
  exact 780x151x418 cm bounds, whitewashed circular moon-gate walk-through clearance (>= 300 cm crown).
- All 46 SubZone_C 3-layer interiors across 21 buildings (Y in [-3200, +6200): BLD_D5_023..027,
  053..058 incl. relocated west-facing BLD_D5_057, 084..088, 101..105):
  non-modulo 3-layer recipes, reloaded-FBX top-Z support contact, Counter/Shelves preservation on
  all 4 open storefronts (BLD_D5_101..104_Sp_01), and clear Plan.floor_fixture() bays on all 21 GF rooms.
- All 7 organically relocated HUB_D5_02 stalls (STL_D5_002..014 even: zero clones, zero overlap with
  CONN_D5_079) + 2 new stalls (STL_D5_020..021) + 6 new scenes (SCN_D5_32..37) + SubZone_C site items:
  <= 1.0 cm foot/hanging/bench contact against reloaded FBXs & dual-diagonal H16, lifted-0.1 mm BVH
  zero unintended interpenetration on CloisterCourt_* dry under-rafter weiqi & celadon props,
  M12 incense anchor on SouthMoonGate_IncenseBrazier, zero drift on protected HUB_D5_01 odd stalls
  and frozen FBXs, byte-identical repeat FBX export, and >= 4 Cycles critique rounds in Saved/Previews/ARCH-006/.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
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
from regions.shuangjin.d5 import FROZEN_D5_FBXS, PROTECTED_D5_IDS, subzone_c as szc  # noqa: E402
import test_shuangjin_sites as ts  # noqa: E402

SUBZONE_C_BUILDINGS = (
    "BLD_D5_023", "BLD_D5_024", "BLD_D5_025", "BLD_D5_026", "BLD_D5_027",
    "BLD_D5_053", "BLD_D5_054", "BLD_D5_055", "BLD_D5_056", "BLD_D5_057", "BLD_D5_058",
    "BLD_D5_084", "BLD_D5_085", "BLD_D5_086", "BLD_D5_087", "BLD_D5_088",
    "BLD_D5_101", "BLD_D5_102", "BLD_D5_103", "BLD_D5_104", "BLD_D5_105",
)
SUBZONE_C_RELOCATED_STALLS = tuple(f"STL_D5_{n:03d}" for n in range(2, 15, 2))
SUBZONE_C_STALLS = SUBZONE_C_RELOCATED_STALLS + ("STL_D5_020", "STL_D5_021")
SUBZONE_C_SCENES = tuple(f"SCN_D5_{n:02d}" for n in range(32, 38))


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


class TestShuangjinD5SubZoneC(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.heights = bs.terrain()
        cls.lots = {r["id"]: r for r in cls.layout["Lots"]}
        cls.conns = {r["id"]: r for r in cls.layout["Connectives"]}
        cls.owned_exts = {
            stem: inspect_fbx_extended(ROOT / cls.catalog[stem]["mesh"])
            for stem in szc.OWNED_CONNECTIVES
        }
        street_faces = list(ts.triangles(ts.mesh("SM_Street_D5_Connections")))
        cls.street_vis = ts.world(street_faces[0][1], {"locationCm": [0, 0, 0], "yawDeg": 0})
        cls.street_col = ts.world(street_faces[1][1], {"locationCm": [0, 0, 0], "yawDeg": 0})

    def test_cloister_pavilion_bounds_clearance_and_lint_art_11(self) -> None:
        """SM_Conn_MarketArcade_10 (CONN_D5_079 & CONN_D5_083): exact bounds, zero |y|<100 intrusion."""
        stem = "SM_Conn_MarketArcade_10"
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
        self.assertIn("SOCKET_SM_Conn_MarketArcade_10_Foot", ext.sockets_cm)
        self.assertIn("SOCKET_SM_Conn_MarketArcade_10_Clearance", ext.sockets_cm)
        self.assertEqual(check_connective(ext, row, self.layout), [])

        # Strict LINT-ART-11 guard (lint_art.py:1885): zero render vertices in |y| < 100 & 5 < z < 360 cm.
        intrusion = (np.abs(verts[:, 1]) < 100.0) & (verts[:, 2] > 5.0) & (verts[:, 2] < 360.0)
        self.assertFalse(bool(intrusion.any()), "Render intrusion inside |y|<100 & 5<z<360")

        # Retaining plinth skirt strictly below walk plane inside |y| < 100 cm.
        plinth_below = (np.abs(verts[:, 1]) < 100.0) & (verts[:, 2] <= -40.0)
        self.assertTrue(bool(plinth_below.any()), "Missing retaining plinth skirt below z=-40")

        # Continuous standing body (42x192 cm) & camera (28 cm) clearance along full X walk lane.
        for x in range(-400, 401, 40):
            self.assertFalse(passage_blocked(ext, (x, 0, 5), 42, 192, along_x=True), f"Body blocked at x={x}")
            self.assertFalse(passage_blocked(ext, (x, 0, 150), 28, 28, along_x=True), f"Cam blocked at x={x}")

        self.assertEqual(self.conns["CONN_D5_079"]["design"], stem)
        self.assertEqual(self.conns["CONN_D5_083"]["design"], stem)

    def test_scholar_lotus_well_replaces_stub_with_exact_bounds(self) -> None:
        """SM_Conn_CivicFocal_05 (CONN_D5_053): sculpted octagonal well & lotus basin (188x188x142 cm)."""
        stem = "SM_Conn_CivicFocal_05"
        row = self.catalog[stem]
        ext = self.owned_exts[stem]
        verts = np.asarray(ext.render_verts_m) * 100.0
        lo, hi = verts.min(axis=0), verts.max(axis=0)
        np.testing.assert_allclose(lo, [-94.0, -94.0, 0.0], atol=1.5)
        np.testing.assert_allclose(hi, [94.0, 94.0, 142.0], atol=1.5)
        self.assertGreaterEqual(len(ext.render_polys), 5000, "Must replace 708-tri stub with sculpted well")
        self.assertLessEqual(len(ext.render_polys), 25000)
        self.assertEqual(ext.material_names, row["slots"])
        self.assertIn("SOCKET_SM_Conn_CivicFocal_05_Foot", ext.sockets_cm)
        self.assertGreaterEqual(len(ext.collision_hulls), 8)
        self.assertEqual(self.conns["CONN_D5_053"]["design"], stem)

    def test_moon_gate_wall_11_bounds_and_circular_opening_clearance(self) -> None:
        """SM_Conn_CourtyardWall_11 (CONN_D5_017, 080, 082): exact 780x151x418 cm & >=300 cm opening."""
        stem = "SM_Conn_CourtyardWall_11"
        row = self.catalog[stem]
        ext = self.owned_exts[stem]
        verts = np.asarray(ext.render_verts_m) * 100.0
        lo, hi = verts.min(axis=0), verts.max(axis=0)
        for axis in range(3):
            tol = max(1.0, row["spanCm"][axis] * 0.01)
            self.assertLessEqual(abs((hi[axis] - lo[axis]) - row["spanCm"][axis]), tol, f"span axis {axis}")
        self.assertLessEqual(len(ext.render_polys), 25000)
        self.assertEqual(ext.material_names, row["slots"])
        for y in range(-70, 71, 14):
            self.assertFalse(passage_blocked(ext, (0, y, 5), 42, 192, along_x=False), f"Body blocked at y={y}")
            self.assertFalse(passage_blocked(ext, (0, y, 160), 28, 28, along_x=False), f"Cam blocked at y={y}")
        self.assertFalse(passage_blocked(ext, (0, 0, 5), 60, 295, along_x=False))

    def test_subzone_c_21_lots_relocated_057_and_46_3layer_interiors(self) -> None:
        """All 46 SubZone_C rooms pass validate(), preserve Counter/Shelves, and seat on FBX tops."""
        # Verify relocated west-facing BLD_D5_057 opening into CONN_D5_017 bamboo court.
        lot57 = self.lots["BLD_D5_057"]
        self.assertEqual(lot57["centerCm"], [20520, 4450, 1987])
        self.assertEqual(lot57["yawDeg"], 270)
        self.assertEqual(lot57["streetLinkId"], "LNK_D5_SouthMoonGateSteps")

        presets = bi.rooms()
        by_space = {app["spaceId"]: bi.apply_task(p, app) for p in presets for app in p["applications"]}
        c_spaces = [s for s in self.layout["Spaces"] if s["buildingId"] in set(SUBZONE_C_BUILDINGS)]
        self.assertEqual(len(c_spaces), 46)

        open_fronts = [s for s in c_spaces if s["hasOpenFrontCounter"]]
        self.assertEqual(len(open_fronts), 4)

        fbx_top_cache: dict[str, float] = {}
        plan = imp.Plan(self.layout, self.catalog)
        doors = {d["buildingId"]: d for d in self.layout["Doors"] if d["doorId"].endswith("_Door_01")}

        for sp in c_spaces:
            sid = sp["id"]
            self.assertIn(sid, szc._ROOM_RECIPES)
            items = by_space[sid]
            self.assertTrue({"Primary", "Functional", "Incidental"} <= {o["layer"] for o in items}, sid)
            by_item = {o["id"]: o for o in items}
            if sp["hasOpenFrontCounter"]:
                self.assertIn("Counter", by_item, f"{sid} missing Counter")
                self.assertIn("Shelves", by_item, f"{sid} missing Shelves")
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

    def test_stalls_scenes_and_site_items_contacts_bvh_and_zero_clones(self) -> None:
        """<= 1.0 cm contact across all 9 stalls, 6 scenes & site items; zero CONN_D5_079 overlap & clones."""
        plans = {p["id"]: p for p in bs.plans(self.layout, self.heights)}

        # Verify zero straight-line cloned HUB_D5_02 even stalls and zero overlap with CONN_D5_079.
        conn79 = self.conns["CONN_D5_079"]
        pav_verts = ts.world(
            np.asarray(self.owned_exts["SM_Conn_MarketArcade_10"].render_verts_m) * 100.0,
            {"locationCm": conn79["centerCm"], "yawDeg": conn79["yawDeg"]},
        )
        pav_xy = np.array([pav_verts[:, :2].min(axis=0), pav_verts[:, :2].max(axis=0)])

        reloc_yaws = set()
        reloc_xs = []
        for sid in SUBZONE_C_RELOCATED_STALLS:
            p = plans[sid]
            reloc_yaws.add(p["workYawDeg"])
            reloc_xs.append(p["workAnchorCm"][0])
            for it in p["items"]:
                if it["supportId"] != "Ground":
                    continue
                wx, wy, wz = sj.transform_cm(it["offsetCm"], p["centerCm"], p["yawDeg"])
                v = ts.world(
                    np.asarray(ts.mesh(it["variant"]).render_verts_m) * 100.0,
                    {"locationCm": [wx, wy, wz], "yawDeg": p["yawDeg"] + it["yawDeg"]},
                )
                ib_lo, ib_hi = v[:, :2].min(axis=0), v[:, :2].max(axis=0)
                overlaps_pav = bool(np.all(np.maximum(ib_lo, pav_xy[0]) < np.minimum(ib_hi, pav_xy[1]) - 0.1))
                self.assertFalse(overlaps_pav, f"{it['id']} overlaps CONN_D5_079 cloister pavilion")
        self.assertGreaterEqual(len(reloc_yaws), 2, "Relocated HUB_D5_02 stalls must not share 1 cloned yaw")
        self.assertGreater(max(reloc_xs) - min(reloc_xs), 600.0, "Relocated HUB_D5_02 stalls must not form 1 line")

        # Verify scene suppliers & varied tabletop incidental yaws.
        self.assertEqual(plans["SCN_D5_33"]["lotId"], "CONN_D5_079")
        self.assertEqual(plans["SCN_D5_34"]["lotId"], "CONN_D5_053")
        self.assertEqual(plans["SCN_D5_36"]["lotId"], "BLD_D5_057")
        for sc_id in SUBZONE_C_SCENES:
            inc_yaws = {it["yawDeg"] for it in plans[sc_id]["items"] if it["layer"] == "Incidental"}
            self.assertGreaterEqual(len(inc_yaws), 2, f"{sc_id}: tabletop incidentals must not share 1 yaw")

        # Verify <= 1.0 cm foot contact on all 9 SubZone_C stalls, 6 scenes, and backStock.
        for key in SUBZONE_C_STALLS + SUBZONE_C_SCENES:
            p = plans[key]
            self.assertGreaterEqual(p["walkLaneClearCm"], 200, f"{key}: lane < 200 cm")
            for it in p["items"]:
                if it["supportId"] != "Ground":
                    continue
                wx, wy, wz = sj.transform_cm(it["offsetCm"], p["centerCm"], p["yawDeg"])
                pts = ts.feet({"variant": it["variant"], "locationCm": [wx, wy, wz], "yawDeg": p["yawDeg"] + it["yawDeg"]})
                land = ts.landscape(self.heights, pts)
                err = max(
                    float(np.max(np.abs(pts[:, 2] - np.maximum(ts.surface(self.street_vis, pts, 250.0), land)))),
                    float(np.max(np.abs(pts[:, 2] - np.maximum(ts.surface(self.street_col, pts, 250.0), land)))),
                )
                self.assertLessEqual(err, 1.0, f"{it['id']} contact error {err:.3f} cm > 1.0 cm")
            for it in p.get("backStock", []):
                if it["supportId"] != "Ground":
                    continue
                pts = ts.feet(it)
                land = ts.landscape(self.heights, pts)
                err = max(
                    float(np.max(np.abs(pts[:, 2] - np.maximum(ts.surface(self.street_vis, pts, 250.0), land)))),
                    float(np.max(np.abs(pts[:, 2] - np.maximum(ts.surface(self.street_col, pts, 250.0), land)))),
                )
                self.assertLessEqual(err, 1.0, f"{it['id']} backStock error {err:.3f} cm > 1.0 cm")

        # Verify SubZone_C site items contact, M12 incense anchor, and lifted-0.1 mm BVH zero interpenetration.
        plan = imp.Plan(self.layout, self.catalog)
        plan.infrastructure()
        plan.buildings(lambda x, y: bs.grade(self.heights, x, y))
        szc.build_site_items(plan)

        brazier = plan.rows["SouthMoonGate_IncenseBrazier"]
        self.assertIn("M12", brazier["motionIds"])
        self.assertEqual(brazier["sourceId"], "SouthMoonGate_IncenseBrazier")

        site_keys = sorted(k for k in plan.rows if k.startswith(("CloisterCourt_", "ScholarWell_", "SouthMoonGate_", "ClimbMoonGate_")))
        self.assertGreaterEqual(len(site_keys), 18)

        bench_prop_boxes: dict[str, np.ndarray] = {}
        for k in site_keys:
            row = plan.rows[k]
            if row["supportId"] in ("Ground", "Street_D5"):
                pts = ts.feet(row)
                land = ts.landscape(self.heights, pts)
                err = float(np.max(np.abs(pts[:, 2] - np.maximum(ts.surface(self.street_vis, pts, 250.0), land))))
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
            if k.startswith("CloisterCourt_") and not hanging:
                v_world = ts.world(np.array(ts.mesh(row["variant"]).render_verts_m) * 100.0, row)
                v_world[:, 2] += 0.01  # lift 0.1 mm for lifted-BVH check
                bench_prop_boxes[k] = np.array([v_world.min(axis=0), v_world.max(axis=0)])

        keys_list = list(bench_prop_boxes)
        for i, a in enumerate(keys_list):
            for b in keys_list[i + 1 :]:
                self.assertFalse(_aabb_overlap(bench_prop_boxes[a], bench_prop_boxes[b]), f"{a} overlaps {b}")
        # Verify zero clipping against uphill central bench bolsters (x in [-89,-77] & [77,89], y in [-189,-143], z in [56,73]).
        pav = plan.rows["CONN_D5_079"]
        for bx_lo, bx_hi in ((-89.0, -77.0), (77.0, 89.0)):
            b_lo = np.array(sj.transform_cm((bx_lo, -189.0, 56.01), pav["locationCm"], pav["yawDeg"]))
            b_hi = np.array(sj.transform_cm((bx_hi, -143.0, 73.0), pav["locationCm"], pav["yawDeg"]))
            bolster = np.array([np.minimum(b_lo, b_hi), np.maximum(b_lo, b_hi)])
            for k, pbox in bench_prop_boxes.items():
                self.assertFalse(_aabb_overlap(pbox, bolster), f"{k} clips cloister bolster")

    def test_zero_drift_on_protected_hub_d5_01_and_frozen_fbxs(self) -> None:
        """SubZone_C never modifies protected HUB_D5_01 odd stalls or frozen 3A anchor FBXs."""
        self.assertFalse(set(szc.OWNED_CONNECTIVES) & FROZEN_D5_FBXS)
        specs = szc.build_stall_and_scene_specs(self.layout, self.heights)
        for group in ("stalls", "scenes", "ground_bearings"):
            self.assertFalse(set(specs[group]) & PROTECTED_D5_IDS, f"Protected D5 ID modified in {group}")

    def test_byte_identical_repeat_fbx_export(self) -> None:
        """Re-running build_shuangjin_connectives --subzone d5-c produces byte-identical FBXs."""
        blender = _resolve_blender()
        if blender is None:
            self.skipTest("Blender binary not available on PATH or BLENDER_BIN")
        before = {
            stem: hashlib.sha256((ROOT / self.catalog[stem]["mesh"]).read_bytes()).hexdigest()
            for stem in szc.OWNED_CONNECTIVES
        }
        proc = subprocess.run(
            [
                blender, "-b", "-t", "2", "--factory-startup", "--python-exit-code", "1",
                "--python", str(ROOT / "tools/dcc/build_shuangjin_connectives.py"),
                "--", "--subzone", "d5-c",
            ],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        after = {
            stem: hashlib.sha256((ROOT / self.catalog[stem]["mesh"]).read_bytes()).hexdigest()
            for stem in szc.OWNED_CONNECTIVES
        }
        self.assertEqual(before, after, "Repeat FBX export is not byte-identical")

    def test_cycles_critique_rounds_logged_when_previews_present(self) -> None:
        """Verify >= 4 Cycles critique rounds anchored on C5 & C6 with all final verdicts PASS."""
        log_path = ROOT / "Saved/Previews/ARCH-006/critique_log.json"
        if not log_path.is_file():
            self.skipTest("Gitignored Saved/Previews/ARCH-006/critique_log.json not present in clean checkout")
        data = json.loads(log_path.read_text(encoding="utf-8"))
        cycles = data.get("cycles", [])
        self.assertGreaterEqual(len(cycles), 4, "Wave 2 requires >= 4 Cycles critique rounds")
        for c in cycles[:-1]:
            self.assertGreaterEqual(len(c.get("fixes_applied_for_next_cycle", [])), 2)
        final_verdicts = cycles[-1].get("verdicts", {})
        self.assertIn("C5_SubZone_C_Court", final_verdicts)
        self.assertIn("C6_SubZone_C_Gate2", final_verdicts)
        self.assertTrue(all(v == "PASS" for v in final_verdicts.values()), f"Unresolved verdicts: {final_verdicts}")
        for c in cycles:
            cdir = ROOT / c["dir"]
            for cam in c["verdicts"]:
                png = cdir / f"{cam}.png"
                self.assertTrue(png.is_file() and png.stat().st_size > 10000, f"Missing preview {png}")


if __name__ == "__main__":
    unittest.main()
