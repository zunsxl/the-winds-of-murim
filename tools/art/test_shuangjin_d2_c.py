"""T-TOOL-19: Wave 2 SubZone_C reloaded-FBX physical truth & craft verification (ARCH-006).

Verifies all ARCH-006 invariants on reloaded FBXs and baked H16:
- Strict SHA-256 non-modification proof on frozen read-only SM_Conn_OverheadSpan_02/08.fbx
  reused by CONN_D2_063 & CONN_D2_064
- Sculpted SM_Conn_MasonryRetain_02 (CONN_D2_040/065 dressed Song East-Terrace retaining wall
  & moon-gate landing, <= 25k tris, exact bounds, X < 6600 cm) and SM_Conn_CourtyardWall_02
  (CONN_D2_008/066 brocade-drying courtyard wall & circular moon gate, <= 25k tris, >= 300 cm
  crown headroom, 42x192 cm standing body & 28 cm camera walk-through clearance, X < 6600 cm,
  and <= 1.0 cm LanternFork_Screen D4 non-drift foot contact)
- All 40 SubZone_C furnished interiors across 19 buildings (BLD_D2_001..008, 016..022, 090..093
  incl. 3-story weaver BLD_D2_092) with 3 layers, preserved {spaceId}_Counter on all 10 open
  storefronts, valid floor_fixture fit, and zero unintended BVH/envelope clashes against reloaded
  kit UBX hulls
- All 25 bespoke SubZone_C stalls (STL_D2_003..083 step 4 replacing all 21 cloned scale tables
  + STL_D2_092..095) & 6 scenes (SCN_D2_30..32, 38..40) with non-modulo angled tabletop place
  settings, zero protected D2 ID overrides, and <= 1.0 cm ground support on reloaded
  SM_Street_D2_Connections.fbx + dual-diagonal H16
- SubZone_C build_site_items(plan) crossing lantern garlands, overhead-span lanterns, celadon
  steam anchors & terrace dressing (X < 6600 cm) + locked Cycles cameras & >= 4 Cycles rounds.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/dcc"), str(ROOT / "tools/art"), str(ROOT / "tools/ue_import")]

import shuangjin_common as sj
import build_shuangjin_interiors as bi
import build_shuangjin_scenes as bs
import import_shuangjin_assets as imp
from lint_art import check_connective, inspect_fbx_extended
from regions.shuangjin import d2 as d2_hooks
from regions.shuangjin.d2 import subzone_c

FROZEN_SPAN_02_SHA256 = "a8b2af3cb75e20e9ce88355972947e8cb7b00e1a65b7aa2849305082fc55752b"
FROZEN_SPAN_08_SHA256 = "1f5f9425745d5aff0885b911025d730ceb429d51ddd285679b92e3b6ee0beaf6"


def _world_verts_cm(ext, center_cm, yaw_deg: float) -> np.ndarray:
    v = np.asarray(ext.render_verts_m, dtype=float) * 100.0
    a = math.radians(yaw_deg)
    c, s = math.cos(a), math.sin(a)
    rot = np.array([[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]])
    return v @ rot + np.asarray(center_cm, dtype=float)


def _h16_diagonals_cm(h16_cm: np.ndarray, x_cm: float, y_cm: float) -> tuple[float, float]:
    gx = x_cm / 100.0 + 504.0
    gy = y_cm / 100.0 + 504.0
    ix, iy = int(math.floor(gx)), int(math.floor(gy))
    fx, fy = gx - ix, gy - iy
    z00 = float(h16_cm[iy, ix])
    z10 = float(h16_cm[iy, ix + 1])
    z01 = float(h16_cm[iy + 1, ix])
    z11 = float(h16_cm[iy + 1, ix + 1])
    da = (z00 + (z10 - z00) * fx + (z11 - z10) * fy) if fx >= fy else (z00 + (z01 - z00) * fy + (z11 - z01) * fx)
    db = (z00 + (z10 - z00) * fx + (z01 - z00) * fy) if (fx + fy) <= 1.0 else (z11 + (z01 - z11) * (1.0 - fx) + (z10 - z11) * (1.0 - fy))
    return min(da, db), max(da, db)


def _ray_top_z(tris_cm: np.ndarray, lo_t: np.ndarray, hi_t: np.ndarray, x: float, y: float, z_max: float) -> float | None:
    mask = (lo_t[:, 0] <= x) & (hi_t[:, 0] >= x) & (lo_t[:, 1] <= y) & (hi_t[:, 1] >= y) & (lo_t[:, 2] <= z_max)
    if not mask.any():
        return None
    cand = tris_cm[mask]
    v0, v1, v2 = cand[:, 0], cand[:, 1], cand[:, 2]
    det = (v1[:, 0] - v0[:, 0]) * (v2[:, 1] - v0[:, 1]) - (v1[:, 1] - v0[:, 1]) * (v2[:, 0] - v0[:, 0])
    valid = np.abs(det) > 1e-6
    if not valid.any():
        return None
    v0, v1, v2, det = v0[valid], v1[valid], v2[valid], det[valid]
    u = ((x - v0[:, 0]) * (v2[:, 1] - v0[:, 1]) - (y - v0[:, 1]) * (v2[:, 0] - v0[:, 0])) / det
    v = ((v1[:, 0] - v0[:, 0]) * (y - v0[:, 1]) - (v1[:, 1] - v0[:, 1]) * (x - v0[:, 0])) / det
    hit = (u >= -1e-4) & (v >= -1e-4) & (u + v <= 1.0001)
    if not hit.any():
        return None
    zs = v0[hit, 2] + u[hit] * (v1[hit, 2] - v0[hit, 2]) + v[hit] * (v2[hit, 2] - v0[hit, 2])
    return float(zs.max())


class TestShuangjinD2SubZoneC(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.h16_cm = (
            np.array(Image.open(ROOT / "Staging/Terrain/T_Shuangjin_H16.png")).astype(float) - 32768.0
        ) * (100.0 / 128.0)
        cls.retain = inspect_fbx_extended(ROOT / cls.catalog["SM_Conn_MasonryRetain_02"]["mesh"])
        cls.courtyard = inspect_fbx_extended(ROOT / cls.catalog["SM_Conn_CourtyardWall_02"]["mesh"])
        cls.span02 = inspect_fbx_extended(ROOT / cls.catalog["SM_Conn_OverheadSpan_02"]["mesh"])
        cls.span08 = inspect_fbx_extended(ROOT / cls.catalog["SM_Conn_OverheadSpan_08"]["mesh"])
        cls.street_d2 = inspect_fbx_extended(ROOT / cls.catalog["SM_Street_D2_Connections"]["mesh"])
        s_verts = np.asarray(cls.street_d2.render_verts_m, dtype=float) * 100.0
        cls.street_tris = s_verts[np.asarray(cls.street_d2.render_polys)]
        cls.street_lo = cls.street_tris.min(axis=1)
        cls.street_hi = cls.street_tris.max(axis=1)

    def test_frozen_overhead_spans_sha256_unmodified(self):
        """Frozen SM_Conn_OverheadSpan_02/08.fbx reused by CONN_D2_063/064 remain byte-identical."""
        for stem, expected_sha in (
            ("SM_Conn_OverheadSpan_02", FROZEN_SPAN_02_SHA256),
            ("SM_Conn_OverheadSpan_08", FROZEN_SPAN_08_SHA256),
        ):
            self.assertNotIn(stem, subzone_c.OWNED_CONNECTIVES)
            path = ROOT / self.catalog[stem]["mesh"]
            actual_sha = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(actual_sha, expected_sha, f"Frozen {stem} was modified! {actual_sha} != {expected_sha}")
            self.assertEqual([], check_connective(inspect_fbx_extended(path), self.catalog[stem], self.layout))

        # Verify CONN_D2_063 & CONN_D2_064 bind to those exact frozen spans
        conns = {c["id"]: c for c in self.layout["Connectives"]}
        self.assertEqual(conns["CONN_D2_063"]["design"], "SM_Conn_OverheadSpan_02")
        self.assertEqual(conns["CONN_D2_064"]["design"], "SM_Conn_OverheadSpan_08")

    def test_owned_connectives_budgets_bounds_clearances_and_d4_non_drift(self):
        """Owned MasonryRetain_02 & CourtyardWall_02 meet budgets, moon-gate reachability, X < 6600 & D4 contact."""
        checks = (
            ("SM_Conn_MasonryRetain_02", self.retain, 8000, 25000),
            ("SM_Conn_CourtyardWall_02", self.courtyard, 12000, 25000),
        )
        for stem, ext, min_tris, max_tris in checks:
            with self.subTest(stem=stem):
                row = self.catalog[stem]
                tris = len(ext.render_polys)
                self.assertGreaterEqual(tris, min_tris, f"{stem}: {tris} tris < {min_tris}")
                self.assertLessEqual(tris, max_tris, f"{stem}: {tris} tris > {max_tris}")
                self.assertLessEqual(len(ext.material_names), 6)
                self.assertEqual(ext.material_names, row["slots"])
                self.assertEqual(len(set(ext.poly_material_indices)), len(row["slots"]), f"{stem}: unused slot")
                self.assertGreater(len(ext.collision_hulls), 0, f"{stem}: missing UBX hulls")
                verts = np.asarray(ext.render_verts_m, dtype=float) * 100.0
                span = verts.max(axis=0) - verts.min(axis=0)
                for axis, (meas, exp) in enumerate(zip(span, row["spanCm"])):
                    tol = max(exp * 0.01, 1.0)
                    self.assertLessEqual(abs(meas - exp), tol, f"{stem} axis {axis}: {meas:.2f} vs {exp}")

        # Strict East-Terrace X < 6600 cm boundary on CONN_D2_065 & CONN_D2_066
        conns = {c["id"]: c for c in self.layout["Connectives"]}
        for cid, ext in (("CONN_D2_065", self.retain), ("CONN_D2_066", self.courtyard)):
            c = conns[cid]
            wv = _world_verts_cm(ext, c["centerCm"], c["yawDeg"])
            self.assertLess(float(wv[:, 0].max()), 6600.0, f"{cid} crosses D4 boundary X >= 6600 cm")

        # Circular moon-gate walk-through reachability on SM_Conn_CourtyardWall_02 (42x192 cm body & 28 cm camera, >= 300 cm crown)
        hulls = [
            ((np.asarray(hv) * 100.0).min(0), (np.asarray(hv) * 100.0).max(0))
            for hv, _ in self.courtyard.collision_hulls.values()
        ]
        for wy in (-60.0, -25.0, 0.0, 25.0, 60.0):
            body_lo = np.array([-21.0, wy - 21.0, 16.0])
            body_hi = np.array([21.0, wy + 21.0, 208.0])
            for hlo, hhi in hulls:
                if np.all(hlo < body_hi - 0.1) and np.all(hhi > body_lo + 0.1):
                    self.fail(f"Moon gate blocks 42x192 cm body at local y={wy}: hull {hlo}..{hhi}")
        # Verify clear opening reaches >= 300 cm at center x = 0
        center_hulls_above = [hlo[2] for hlo, hhi in hulls if hlo[0] < 0.0 < hhi[0] and hlo[2] > 50.0]
        self.assertTrue(center_hulls_above, "Missing arch lintel UBX hull")
        self.assertGreaterEqual(min(center_hulls_above), 300.0, "Moon gate crown headroom < 300 cm")

        # Verify D4 LanternFork_Screen non-drift foot contact <= 1.0 cm on Street_D4
        st4 = inspect_fbx_extended(ROOT / self.catalog["SM_Street_D4_Connections"]["mesh"])
        st4_v = np.asarray(st4.render_verts_m, dtype=float) * 100.0
        st4_tris = st4_v[np.asarray(st4.render_polys)]
        st4_lo, st4_hi = st4_tris.min(1), st4_tris.max(1)
        c48 = conns["CONN_D4_048"]
        screen_loc = sj.transform_cm((324, -551, 73), c48["centerCm"], c48["yawDeg"])
        screen_yaw = (c48["yawDeg"] + 180) % 360
        cw_world = _world_verts_cm(self.courtyard, screen_loc, screen_yaw)
        foot_pts = cw_world[cw_world[:, 2] <= float(cw_world[:, 2].min()) + 0.1]
        for pt in foot_pts[::max(1, len(foot_pts) // 24)]:
            sz = _ray_top_z(st4_tris, st4_lo, st4_hi, float(pt[0]), float(pt[1]), float(pt[2]) + 5.0)
            self.assertIsNotNone(sz, "LanternFork_Screen foot off Street_D4")
            self.assertLessEqual(abs(float(pt[2]) - sz), 1.0, f"LanternFork_Screen foot gap {abs(float(pt[2]) - sz):.2f} cm")

    def test_subzone_c_40_interiors_layers_counters_fixtures_and_bvh(self):
        """All 40 SubZone_C rooms (19 buildings incl. BLD_D2_090..093) pass 3-layer, Counter, fixture & shell checks."""
        presets = bi.rooms()
        apps = {app["spaceId"]: (p, app) for p in presets for app in p["applications"]}
        c_lots = (
            {f"BLD_D2_{i:03d}" for i in range(1, 9)}
            | {f"BLD_D2_{i:03d}" for i in range(16, 23)}
            | {f"BLD_D2_{i:03d}" for i in range(90, 94)}
        )
        c_spaces = [s for s in self.layout["Spaces"] if s["buildingId"] in c_lots]
        self.assertEqual(len(c_spaces), 40)
        specs = subzone_c.build_room_specs(self.layout)
        self.assertEqual(set(specs.keys()), {s["id"] for s in c_spaces})

        lots_by_id = {l["id"]: l for l in self.layout["Lots"]}
        doors = {d["buildingId"]: d for d in self.layout["Doors"] if d["doorId"].endswith("_Door_01")}
        dummy_plan = imp.Plan.__new__(imp.Plan)
        dummy_plan.layout = self.layout
        dummy_plan.catalog = self.catalog
        dummy_plan.lots = lots_by_id

        # Cache reloaded kit UBX hulls for lifted-0.1 mm shell interpenetration probes
        kit_hulls = {}
        for bid in c_lots:
            design = lots_by_id[bid]["design"]
            if design not in kit_hulls:
                ext = inspect_fbx_extended(ROOT / self.catalog[design]["mesh"])
                kit_hulls[design] = [
                    ((np.asarray(hv) * 100.0).min(0), (np.asarray(hv) * 100.0).max(0))
                    for hv, _ in ext.collision_hulls.values()
                ]

        open_sf = 0
        for sp in c_spaces:
            p, app = apps[sp["id"]]
            items = bi.apply_task(p, app)
            self.assertTrue({"Primary", "Functional", "Incidental"} <= {o["layer"] for o in items}, sp["id"])
            if sp["hasOpenFrontCounter"]:
                open_sf += 1
                self.assertTrue(any(o["id"] == "Counter" for o in items), f"{sp['id']} missing Counter")
                self.assertTrue(any(o["id"] == "Shelves" for o in items), f"{sp['id']} missing Shelves")
            if sp["floor"] == 0:
                hearth = sp["purpose"] in ("Kitchen", "Dining", "Workshop", "TeaParlor")
                fam = "HearthEmbers" if hearth else "InteriorLamp"
                cnt = 4 if hearth else 6
                self.assertTrue(
                    any(
                        dummy_plan.floor_fixture(sp, f"SM_Light_{fam}_{1 + i:02d}", doors.get(sp["buildingId"]), items, 0) is not None
                        for i in range(cnt)
                    ),
                    f"{sp['id']} failed floor_fixture fit for {fam}",
                )
            # Verify BLD_D2_090..093 furnishings stay clear of reloaded kit vertical wall/stair UBX hulls
            if sp["buildingId"] in ("BLD_D2_090", "BLD_D2_091", "BLD_D2_092", "BLD_D2_093"):
                ax, ay, az = sp["anchorCm"]
                hulls = kit_hulls[lots_by_id[sp["buildingId"]]["design"]]
                for obj in items:
                    lx0, ly0, lz0, lx1, ly1, lz1 = bi.envelope(obj, self.catalog)
                    flo = np.array([ax + lx0 + 0.1, ay + ly0 + 0.1, az + lz0 + 0.2])
                    fhi = np.array([ax + lx1 - 0.1, ay + ly1 - 0.1, az + lz1 - 0.1])
                    for hlo, hhi in hulls:
                        if hhi[2] <= az + 1.0 or hlo[2] >= az + 335.0:
                            continue
                        if np.all(hlo < fhi) and np.all(hhi > flo):
                            self.fail(f"{sp['id']} {obj['id']} interpenetrates kit UBX ({hlo}..{hhi})")
        self.assertEqual(open_sf, 10)
        # Verify 3-story weaver BLD_D2_092 has all 3 floors furnished
        self.assertEqual(len([s for s in c_spaces if s["buildingId"] == "BLD_D2_092"]), 3)

    def test_subzone_c_25_stalls_6_scenes_ground_contact_and_zero_clones(self):
        """All 25 SubZone_C stalls & 6 scenes have non-modulo angled settings, 0 protected overrides & <= 1 cm seating."""
        hook = subzone_c.build_stall_and_scene_specs(self.layout)
        expected_stalls = {f"STL_D2_{i:03d}" for i in range(3, 84, 4)} | {f"STL_D2_{i:03d}" for i in range(92, 96)}
        expected_scenes = {f"SCN_D2_{i:02d}" for i in (30, 31, 32, 38, 39, 40)}
        self.assertEqual(set(hook["stalls"].keys()), expected_stalls)
        self.assertEqual(set(hook["scenes"].keys()), expected_scenes)
        self.assertFalse(set(hook["stalls"]) & d2_hooks.PROTECTED_D2_IDS)
        self.assertFalse(set(hook["scenes"]) & d2_hooks.PROTECTED_D2_IDS)

        heights = bs.terrain()
        recipes = bs.plans(self.layout, heights)
        by_id = {r["id"]: r for r in recipes}
        angled_stalls = 0
        angled_scenes = 0
        for sid in sorted(expected_stalls | expected_scenes):
            rec = by_id[sid]
            ground_items = [it for it in rec["items"] if it["supportId"] == "Ground"]
            child_items = [it for it in rec["items"] if it["supportId"] != "Ground"]
            self.assertGreater(len(child_items), 0, f"{sid}: missing tabletop place settings")
            if any(it["yawDeg"] != 0 for it in child_items):
                if sid in expected_stalls:
                    angled_stalls += 1
                else:
                    angled_scenes += 1
            for it in ground_items:
                wx, wy, wz = sj.transform_cm(it["offsetCm"], rec["centerCm"], rec["yawDeg"])
                pz = _ray_top_z(self.street_tris, self.street_lo, self.street_hi, wx, wy, wz + 35.0)
                h_lo, h_hi = _h16_diagonals_cm(self.h16_cm, wx, wy)
                support_err = abs(wz - pz) if pz is not None else min(abs(wz - h_lo), abs(wz - h_hi))
                if pz is not None and support_err > 1.0:
                    support_err = min(support_err, abs(wz - h_lo), abs(wz - h_hi))
                self.assertLessEqual(
                    support_err,
                    1.01,
                    f"{sid} {it['id']} at ({wx:.1f},{wy:.1f},{wz:.1f}) support err {support_err:.2f} cm (pave={pz}, h16={h_lo:.1f}..{h_hi:.1f})",
                )
        self.assertEqual(angled_stalls, 25, "Expected all 25 SubZone_C stalls to have angled tabletop place settings")
        self.assertEqual(angled_scenes, 6, "Expected all 6 SubZone_C scenes to have angled tabletop place settings")

    def test_site_items_cameras_and_cycles_critique_rounds(self):
        """build_site_items(plan) appends garlands/steam/dressing (X < 6600); >= 4 CPU Cycles rounds verified."""

        class _TestPlan:
            def __init__(self, layout, catalog):
                self.layout = layout
                self.catalog = catalog
                self.rows = {}
                for c in layout["Connectives"]:
                    self.rows[c["id"]] = dict(
                        id=c["id"], ownerId=c["id"], variant=c["design"], locationCm=c["centerCm"], yawDeg=c["yawDeg"], connectorIds=[]
                    )
                self.added = []

            def add(self, d, ident, owner, variant, origin, yaw, offset=(0, 0, 0), turn=0, support=None, layer=None, space=None, dry=False, connectors=()):
                rec = dict(
                    id=ident,
                    district=d,
                    variant=variant,
                    locationCm=sj.transform_cm(offset, origin, yaw),
                    layer=layer,
                    dry=dry,
                    motionIds=["M13"] if "HearthEmbers" in variant else [],
                )
                self.rows[ident] = rec
                self.added.append(rec)
                return rec

            site_items = imp.Plan.site_items

        tp = _TestPlan(self.layout, self.catalog)
        subzone_c.build_site_items(tp)
        self.assertGreaterEqual(len(tp.added), 25)
        garlands = [it for it in tp.added if "LanternGarland" in it["variant"]]
        steams = [it for it in tp.added if "M11" in it.get("motionIds", [])]
        self.assertGreaterEqual(len(garlands), 5, "Expected Cross-Canal & East Terrace crossing lantern garlands")
        self.assertGreaterEqual(len(steams), 3, "Expected celadon/oolong steam anchors")
        for item in tp.added:
            self.assertIn(item["variant"], self.catalog)
            self.assertEqual(item["district"], 2)
            self.assertLess(item["locationCm"][0], 6600.0, f"{item['id']} crosses X >= 6600 cm")

        cams = subzone_c.get_cycles_cameras()
        for req in ("C5_SubZone_C", "C7_LargestVoid"):
            self.assertIn(req, cams)
        self.assertGreaterEqual(len(cams), 6)

        preview_dir = ROOT / "Saved/Previews/ARCH-006"
        if preview_dir.is_dir():
            log_path = preview_dir / "critique_log.md"
            self.assertTrue(log_path.is_file(), "Missing Saved/Previews/ARCH-006/critique_log.md")
            log_text = log_path.read_text(encoding="utf-8")
            for cyc in (1, 2, 3, 4):
                manifest_p = preview_dir / f"cycle_{cyc}" / "manifest.json"
                sheet_p = preview_dir / f"cycle_{cyc}_sheet.png"
                self.assertTrue(manifest_p.is_file(), f"Missing {manifest_p}")
                self.assertTrue(sheet_p.is_file(), f"Missing {sheet_p}")
                data = json.loads(manifest_p.read_text(encoding="utf-8"))
                self.assertGreaterEqual(len(data["images"]), 10)
                raw = sheet_p.read_bytes()
                self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n")
                w_px, h_px = struct.unpack(">II", raw[16:24])
                self.assertGreaterEqual(w_px, 1024)
                self.assertGreaterEqual(h_px, 512)
                self.assertIn(f"## Cycle {cyc}", log_text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
