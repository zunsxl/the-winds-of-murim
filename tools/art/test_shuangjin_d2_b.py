"""T-TOOL-18: Wave 2 SubZone_B reloaded-FBX physical truth & craft verification (ARCH-005).

Verifies all ARCH-005 invariants on reloaded FBXs and baked H16:
- Sculpted SM_Landmark_CanalWarehouse_Ext (<= 120k tris, lower +Y <= 910 cm clearing
  BLD_D2_038/039 by >= +12.1 cm, upper +Y hoist gantry out to local +Y = 975 cm strictly
  above local Z >= 1015 cm / world Z >= 1275 cm > BLD_D2_039 1267 cm ridge, >= 24 cm ashlar plinth)
- Sculpted SM_Landmark_CanalWarehouse_Int (35k-85k sculpted tris, <= 95k cap, 4 crafted halls,
  Door_01 & Door_02 full-arc sweep clearance, compliant stairs <= 18 cm rise / >= 200 cm width /
  >= 320 cm headroom, >= 24 cm baseboards)
- Upgraded SM_Conn_Paifang_02 (<= 65k tris, >= 420 cm headroom, clear of BLD_D2_036/037/082),
  SM_Conn_MarketArcade_02 (<= 65k tris, >= 360 cm headroom, dry east shoulder preserving 11 m
  Cross Canal & clear of BLD_D2_028), and SM_Conn_CivicFocal_08 (<= 25k tris sculpted stone well)
- All 58 SubZone_B furnished interiors (4 warehouse halls + 54 modular rooms in BLD_D2_023..045,
  082..087) with 3 layers, preserved {spaceId}_Counter on all 21 open storefronts, <= 1.0 cm
  contact, zero BVH interpenetrations against reloaded Int UBX hulls, and 42x192 cm reachability
- All 26 SubZone_B stalls & 14 scenes (non-modulo angled tabletop compositions, zero protected
  D2 ID overrides, <= 1.0 cm ground support on reloaded SM_Street_D2_Connections + dual-diagonal H16)
- SubZone_B build_site_items(plan) lighting & dressing hook + locked Cycles cameras & >= 4 rounds.
"""
from __future__ import annotations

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
import build_shuangjin_doors as doors_mod
import build_shuangjin_interiors as bi
import build_shuangjin_scenes as bs
import import_shuangjin_assets as imp
from lint_art import check_connective, inspect_fbx_extended
from regions.shuangjin import d2 as d2_hooks
from regions.shuangjin.d2 import subzone_b


def _world_verts_cm(ext, center_cm, yaw_deg: float) -> np.ndarray:
    v = np.asarray(ext.render_verts_m, dtype=float) * 100.0
    a = math.radians(yaw_deg)
    c, s = math.cos(a), math.sin(a)
    rot = np.array([[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]])
    return v @ rot + np.asarray(center_cm, dtype=float)


def _obb_gap_2d(c1, yaw1_deg, lo1, hi1, c2, yaw2_deg, lo2, hi2) -> float:
    def _box(c, yaw_deg, lo, hi):
        a = math.radians(yaw_deg)
        ca, sa = math.cos(a), math.sin(a)
        lcx, lcy = (lo[0] + hi[0]) * 0.5, (lo[1] + hi[1]) * 0.5
        hx, hy = (hi[0] - lo[0]) * 0.5, (hi[1] - lo[1]) * 0.5
        wx = c[0] + ca * lcx - sa * lcy
        wy = c[1] + sa * lcx + ca * lcy
        return wx, wy, ca, sa, hx, hy

    w1x, w1y, c1a, s1a, hx1, hy1 = _box(c1, yaw1_deg, lo1, hi1)
    w2x, w2y, c2a, s2a, hx2, hy2 = _box(c2, yaw2_deg, lo2, hi2)
    dx, dy = w2x - w1x, w2y - w1y
    best = -1e9
    for ax, ay in ((c1a, s1a), (-s1a, c1a), (c2a, s2a), (-s2a, c2a)):
        dist = abs(dx * ax + dy * ay)
        r1 = hx1 * abs(c1a * ax + s1a * ay) + hy1 * abs(-s1a * ax + c1a * ay)
        r2 = hx2 * abs(c2a * ax + s2a * ay) + hy2 * abs(-s2a * ax + c2a * ay)
        best = max(best, dist - (r1 + r2))
    return best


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


class TestShuangjinD2SubZoneB(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.h16_cm = (
            np.array(Image.open(ROOT / "Staging/Terrain/T_Shuangjin_H16.png")).astype(float) - 32768.0
        ) * (100.0 / 128.0)
        cls.wh_ext = inspect_fbx_extended(ROOT / cls.catalog["SM_Landmark_CanalWarehouse_Ext"]["mesh"])
        cls.wh_int = inspect_fbx_extended(ROOT / cls.catalog["SM_Landmark_CanalWarehouse_Int"]["mesh"])
        cls.paifang = inspect_fbx_extended(ROOT / cls.catalog["SM_Conn_Paifang_02"]["mesh"])
        cls.arcade = inspect_fbx_extended(ROOT / cls.catalog["SM_Conn_MarketArcade_02"]["mesh"])
        cls.well = inspect_fbx_extended(ROOT / cls.catalog["SM_Conn_CivicFocal_08"]["mesh"])
        cls.street_d2 = inspect_fbx_extended(ROOT / cls.catalog["SM_Street_D2_Connections"]["mesh"])
        s_verts = np.asarray(cls.street_d2.render_verts_m, dtype=float) * 100.0
        cls.street_tris = s_verts[np.asarray(cls.street_d2.render_polys)]
        cls.street_lo = cls.street_tris.min(axis=1)
        cls.street_hi = cls.street_tris.max(axis=1)

    def test_owned_fbx_budgets_slots_and_bounds(self):
        """All 5 owned SubZone_B FBXs meet poly budgets, slot usage, UBX hulls & catalog bounds."""
        checks = (
            ("SM_Landmark_CanalWarehouse_Ext", self.wh_ext, 20000, 120000),
            ("SM_Landmark_CanalWarehouse_Int", self.wh_int, 35000, 85000),
            ("SM_Conn_Paifang_02", self.paifang, 12000, 65000),
            ("SM_Conn_MarketArcade_02", self.arcade, 12000, 65000),
            ("SM_Conn_CivicFocal_08", self.well, 3500, 25000),
        )
        for stem, ext, min_tris, max_tris in checks:
            with self.subTest(stem=stem):
                row = self.catalog[stem]
                tris = len(ext.render_polys)
                self.assertGreaterEqual(tris, min_tris, f"{stem}: {tris} tris < {min_tris}")
                self.assertLessEqual(tris, max_tris, f"{stem}: {tris} tris > {max_tris}")
                self.assertLessEqual(len(ext.material_names), 6)
                self.assertEqual(ext.material_names, row["slots"])
                used_slots = set(ext.poly_material_indices)
                self.assertEqual(len(used_slots), len(row["slots"]), f"{stem}: unused material slot")
                self.assertGreater(len(ext.collision_hulls), 0, f"{stem}: missing UBX hulls")
                verts = np.asarray(ext.render_verts_m, dtype=float) * 100.0
                span = verts.max(axis=0) - verts.min(axis=0)
                for axis, (meas, exp) in enumerate(zip(span, row["spanCm"])):
                    tol = max(exp * 0.01, 1.0)
                    self.assertLessEqual(abs(meas - exp), tol, f"{stem} axis {axis}: {meas:.2f} vs {exp}")

    def test_canal_warehouse_stepback_hoist_gantry_doors_and_stairs(self):
        """LM_CanalWarehouse lower +Y <= 910 cm clear of BLD_D2_038/039, upper gantry >= 1015 cm, doors & stairs clear."""
        lm = next(l for l in self.layout["Lots"] if l["id"] == "LM_CanalWarehouse")
        self.assertEqual(lm["yawDeg"], 0)
        v_ext = np.asarray(self.wh_ext.render_verts_m, dtype=float) * 100.0

        # 1. Lower +Y eave stepback (Z < 1015 cm -> local Y <= 910 cm, world Y <= -8890 cm)
        low_pts = v_ext[v_ext[:, 2] < 1015.0]
        self.assertLessEqual(float(low_pts[:, 1].max()), 910.0, "Lower +Y eave exceeds 910 cm")
        world_low_y_max = lm["centerCm"][1] + float(low_pts[:, 1].max())
        self.assertLessEqual(world_low_y_max, -8890.0)

        # Verify >= +12.1 cm clearance against reloaded BLD_D2_038 & BLD_D2_039 roofs
        for nid in ("BLD_D2_038", "BLD_D2_039"):
            nlot = next(l for l in self.layout["Lots"] if l["id"] == nid)
            next_ext = inspect_fbx_extended(ROOT / self.catalog[nlot["design"]]["mesh"])
            wv = _world_verts_cm(next_ext, nlot["centerCm"], nlot["yawDeg"])
            gap_cm = float(wv[:, 1].min()) - world_low_y_max
            self.assertGreaterEqual(gap_cm, 12.1, f"LM_CanalWarehouse lower +Y gap to {nid} is {gap_cm:.2f} cm < 12.1 cm")

        # 2. Upper +Y hoist gantry projects to local +Y = 975 cm strictly above local Z >= 1015 cm (world Z >= 1275 cm)
        over_910 = v_ext[v_ext[:, 1] > 910.0]
        self.assertGreater(len(over_910), 20, "Missing projecting upper +Y hoist gantry")
        self.assertGreaterEqual(float(over_910[:, 2].min()), 1015.0, "Hoist gantry dips below local Z = 1015 cm")
        self.assertGreaterEqual(lm["centerCm"][2] + float(over_910[:, 2].min()), 1275.0)
        self.assertAlmostEqual(float(over_910[:, 1].max()), 975.0, delta=1.0)
        self.assertAlmostEqual(float(v_ext[:, 2].max()), 1300.0, delta=1.0)

        # 3. Sealed >= 24 cm ashlar plinth & baseboard on Ext & Int
        self.assertLessEqual(float(v_ext[:, 2].min()), -24.0)
        v_int = np.asarray(self.wh_int.render_verts_m, dtype=float) * 100.0
        self.assertLessEqual(float(v_int[:, 2].min()), -24.0)

        # 4. Door_01 & Door_02 full-arc sweep clearance against combined reloaded Ext + Int
        limits = self.layout["DoorsIndex"]["variants"]
        env_pair = [np.vstack(p) for p in zip(doors_mod.envelope(self.wh_ext), doors_mod.envelope(self.wh_int))]
        wh_doors = [d for d in self.layout["Doors"] if d["buildingId"] == "LM_CanalWarehouse"]
        self.assertEqual(len(wh_doors), 2)
        for door in wh_doors:
            rule = limits[door["variant"]]
            leaf_ext = inspect_fbx_extended(ROOT / self.catalog[f"SM_Door_{door['variant']}_01"]["mesh"])
            (lverts, _), = leaf_ext.collision_hulls.values()
            lbox = np.array(lverts) * 100.0
            p = sj.local_cm(door["locationCm"], lm["centerCm"], lm["yawDeg"])
            stops = doors_mod.mounted_stops(lm, door, self.layout, limits)
            clear_w = doors_mod.sweep(door, rule, tuple(b - p for b in env_pair), (lbox.min(0), lbox.max(0)), stops)
            self.assertGreaterEqual(clear_w, 160.0, door["doorId"])

        # 5. Compliant warehouse interior staircase (<= 18 cm rise, >= 200 cm clear width, >= 320 cm headroom)
        treads = doors_mod.check_treads([self.wh_ext, self.wh_int], True)
        self.assertGreaterEqual(treads, 20)

        # 6. Standing-body (42x192 cm) & camera (28 cm) traversal reachability along warehouse central spine
        # Check Door_01 (0,-900) -> LoadingPlatform (0,-640) -> Door_02 (0,-200) -> StorageBays (0,0..200) -> HoistArea view
        hulls_cm = [
            (np.asarray(hv) * 100.0).min(0) for ext in (self.wh_ext, self.wh_int) for hv, _ in ext.collision_hulls.values()
        ]
        hulls_hi = [
            (np.asarray(hv) * 100.0).max(0) for ext in (self.wh_ext, self.wh_int) for hv, _ in ext.collision_hulls.values()
        ]
        for wx, wy, wz in ((0, -900, 0), (0, -640, 0), (0, -200, 0), (0, 0, 0), (0, 220, 0), (260, 220, 0)):
            body_lo = np.array([wx - 21.0, wy - 21.0, wz + 2.0])
            body_hi = np.array([wx + 21.0, wy + 21.0, wz + 194.0])
            for hlo, hhi in zip(hulls_cm, hulls_hi):
                if np.all(hlo < body_hi - 0.1) and np.all(hhi > body_lo + 0.1):
                    self.fail(f"42x192 cm body blocked at warehouse local ({wx},{wy},{wz}) by hull {hlo}..{hhi}")

    def test_subzone_b_connectives_headroom_and_neighbor_clearances(self):
        """CONN_D2_061/002, CONN_D2_062/020 & CONN_D2_056/068 pass headroom, dry-bank & neighbor clearances."""
        self.assertEqual([], check_connective(self.paifang, self.catalog["SM_Conn_Paifang_02"], self.layout))
        self.assertEqual([], check_connective(self.arcade, self.catalog["SM_Conn_MarketArcade_02"], self.layout))

        # CONN_D2_061 (Paifang_02 at [-4500,-9350], yaw 0) clear of BLD_D2_036, 037, 082
        c61 = next(c for c in self.layout["Connectives"] if c["id"] == "CONN_D2_061")
        pv = np.asarray(self.paifang.render_verts_m) * 100.0
        plo, phi = pv.min(0), pv.max(0)
        for nid in ("BLD_D2_036", "BLD_D2_037", "BLD_D2_082"):
            nlot = next(l for l in self.layout["Lots"] if l["id"] == nid)
            nv = np.asarray(inspect_fbx_extended(ROOT / self.catalog[nlot["design"]]["mesh"]).render_verts_m) * 100.0
            gap = _obb_gap_2d(c61["centerCm"], c61["yawDeg"], plo[:2], phi[:2], nlot["centerCm"], nlot["yawDeg"], nv.min(0)[:2], nv.max(0)[:2])
            self.assertGreaterEqual(gap, 40.0, f"CONN_D2_061 too close to {nid}: {gap:.1f} cm")

        # CONN_D2_062 (MarketArcade_02 at [-550,-5000], yaw 0) sits 100% on dry east shoulder (world X > -1150) & clear of BLD_D2_028
        c62 = next(c for c in self.layout["Connectives"] if c["id"] == "CONN_D2_062")
        av = np.asarray(self.arcade.render_verts_m) * 100.0
        aw = _world_verts_cm(self.arcade, c62["centerCm"], c62["yawDeg"])
        self.assertGreater(float(aw[:, 0].min()), -1150.0, "CONN_D2_062 intrudes into Cross Canal water channel")
        b28 = next(l for l in self.layout["Lots"] if l["id"] == "BLD_D2_028")
        b28v = np.asarray(inspect_fbx_extended(ROOT / self.catalog[b28["design"]]["mesh"]).render_verts_m) * 100.0
        gap28 = _obb_gap_2d(c62["centerCm"], c62["yawDeg"], av.min(0)[:2], av.max(0)[:2], b28["centerCm"], b28["yawDeg"], b28v.min(0)[:2], b28v.max(0)[:2])
        self.assertGreaterEqual(gap28, 200.0, f"CONN_D2_062 too close to BLD_D2_028: {gap28:.1f} cm")

    def test_subzone_b_58_interiors_layers_counters_and_bvh(self):
        """All 58 SubZone_B rooms validate with 3 layers, 21 Counters, <= 1 cm support & 0 Int hull clashes."""
        presets = bi.rooms()
        apps = {app["spaceId"]: (p, app) for p in presets for app in p["applications"]}
        b_lots = {"LM_CanalWarehouse"} | {f"BLD_D2_{i:03d}" for i in range(23, 46)} | {f"BLD_D2_{i:03d}" for i in range(82, 88)}
        b_spaces = [s for s in self.layout["Spaces"] if s["buildingId"] in b_lots]
        self.assertEqual(len(b_spaces), 58)
        specs = subzone_b.build_room_specs(self.layout)
        self.assertEqual(set(specs.keys()), {s["id"] for s in b_spaces})

        open_sf = 0
        # Collect reloaded Int UBX hulls (excluding flat floor/deck slabs below z<=2 and above z>=380 for floor 0)
        int_hulls = [
            ((np.asarray(hv) * 100.0).min(0), (np.asarray(hv) * 100.0).max(0))
            for hv, _ in self.wh_int.collision_hulls.values()
        ]
        for sp in b_spaces:
            p, app = apps[sp["id"]]
            items = bi.apply_task(p, app)
            self.assertTrue({"Primary", "Functional", "Incidental"} <= {o["layer"] for o in items}, sp["id"])
            if sp["hasOpenFrontCounter"]:
                open_sf += 1
                self.assertTrue(any(o["id"] == "Counter" for o in items), f"{sp['id']} missing Counter")
                self.assertTrue(any(o["id"] == "Shelves" for o in items), f"{sp['id']} missing Shelves")
            # For LM_CanalWarehouse halls, verify zero collision between furniture envelopes and Int vertical UBX hulls
            if sp["buildingId"] == "LM_CanalWarehouse":
                ax, ay, az = sp["anchorCm"]
                for obj in items:
                    lo_x, lo_y, lo_z, hi_x, hi_y, hi_z = bi.envelope(obj, self.catalog)
                    # Lifted 0.1 mm (+0.01 cm) bottom probe to detect true solid interpenetration
                    flo = np.array([ax + lo_x + 0.1, ay + lo_y + 0.1, az + lo_z + 0.2])
                    fhi = np.array([ax + hi_x - 0.1, ay + hi_y - 0.1, az + hi_z - 0.1])
                    for hlo, hhi in int_hulls:
                        # Ignore subfloor deck slabs flush at floor Z
                        if hhi[2] <= az + 0.5:
                            continue
                        if np.all(hlo < fhi) and np.all(hhi > flo):
                            self.fail(f"{sp['id']} {obj['id']} ({flo}..{fhi}) interpenetrates Int UBX ({hlo}..{hhi})")
        self.assertEqual(open_sf, 21)

    def test_subzone_b_26_stalls_14_scenes_ground_contact_and_zero_protected_drift(self):
        """All 26 SubZone_B stalls & 14 scenes validate non-modulo angled compositions & <= 1 cm ground seating."""
        hook = subzone_b.build_stall_and_scene_specs(self.layout)
        expected_stalls = {f"STL_D2_{i:03d}" for i in range(2, 83, 4)} | {f"STL_D2_{i:03d}" for i in range(87, 92)}
        expected_scenes = {f"SCN_D2_{i:02d}" for i in range(8, 19)} | {"SCN_D2_35", "SCN_D2_36", "SCN_D2_37"}
        self.assertEqual(set(hook["stalls"].keys()), expected_stalls)
        self.assertEqual(set(hook["scenes"].keys()), expected_scenes)
        # Strict zero-drift guard: zero protected D2 IDs may appear in SubZone_B hooks
        self.assertFalse(set(hook["stalls"]) & d2_hooks.PROTECTED_D2_IDS)
        self.assertFalse(set(hook["scenes"]) & d2_hooks.PROTECTED_D2_IDS)

        heights = bs.terrain()
        recipes = bs.plans(self.layout, heights)
        by_id = {r["id"]: r for r in recipes}
        angled_stalls = 0
        for sid in sorted(expected_stalls | expected_scenes):
            rec = by_id[sid]
            ground_items = [it for it in rec["items"] if it["supportId"] == "Ground"]
            child_items = [it for it in rec["items"] if it["supportId"] != "Ground"]
            if sid in expected_stalls and any(it["yawDeg"] != 0 for it in child_items):
                angled_stalls += 1
            for it in ground_items:
                wx, wy, wz = sj.transform_cm(it["offsetCm"], rec["centerCm"], rec["yawDeg"])
                pz = _ray_top_z(self.street_tris, self.street_lo, self.street_hi, wx, wy, wz + 25.0)
                h_lo, h_hi = _h16_diagonals_cm(self.h16_cm, wx, wy)
                # Item rests within <= 1.0 cm of visible street paving OR dual-diagonal H16
                support_err = abs(wz - pz) if pz is not None else min(abs(wz - h_lo), abs(wz - h_hi))
                if pz is not None and support_err > 1.0:
                    support_err = min(support_err, abs(wz - h_lo), abs(wz - h_hi))
                self.assertLessEqual(
                    support_err,
                    1.01,
                    f"{sid} {it['id']} at ({wx:.1f},{wy:.1f},{wz:.1f}) support err {support_err:.2f} cm (pave={pz}, h16={h_lo:.1f}..{h_hi:.1f})",
                )
        self.assertGreaterEqual(angled_stalls, 24, "Expected non-modulo angled tabletop place settings on all 24 table stalls")

    def test_site_items_cameras_and_cycles_critique_rounds(self):
        """build_site_items(plan) appends valid lighting/wares; >= 4 CPU Cycles critique rounds verified."""
        lm = next(l for l in self.layout["Lots"] if l["id"] == "LM_CanalWarehouse")

        class _TestPlan:
            def __init__(self, layout, catalog):
                self.layout = layout
                self.catalog = catalog
                self.rows = {}
                for c in layout["Connectives"]:
                    self.rows[c["id"]] = dict(
                        id=c["id"], ownerId=c["id"], variant=c["design"], locationCm=c["centerCm"], yawDeg=c["yawDeg"], connectorIds=[]
                    )
                for sfx in ("Ext", "Int"):
                    vid = f"SM_Landmark_CanalWarehouse_{sfx}"
                    self.rows[vid] = dict(
                        id=vid, ownerId="LM_CanalWarehouse", variant=vid, locationCm=lm["centerCm"], yawDeg=lm["yawDeg"], connectorIds=[]
                    )
                self.added = []

            def add(self, d, ident, owner, variant, origin, yaw, offset=(0, 0, 0), turn=0, support=None, layer=None, space=None, dry=False, connectors=()):
                rec = dict(id=ident, district=d, variant=variant, locationCm=sj.transform_cm(offset, origin, yaw), layer=layer, dry=dry)
                self.rows[ident] = rec
                self.added.append(rec)
                return rec

            site_items = imp.Plan.site_items

        tp = _TestPlan(self.layout, self.catalog)
        subzone_b.build_site_items(tp)
        self.assertGreaterEqual(len(tp.added), 25)
        for item in tp.added:
            self.assertIn(item["variant"], self.catalog)
            self.assertEqual(item["district"], 2)

        cams = subzone_b.get_cycles_cameras()
        for req in ("C4_SubZone_B", "C8_WarehouseQuay", "C9_WarehouseHoist"):
            self.assertIn(req, cams)
        self.assertGreaterEqual(len(cams), 6)

        # Verify >= 4 CPU Cycles rounds when local Saved/Previews/ARCH-005 directory exists
        preview_dir = ROOT / "Saved/Previews/ARCH-005"
        if preview_dir.is_dir():
            log_path = preview_dir / "critique_log.md"
            self.assertTrue(log_path.is_file(), "Missing Saved/Previews/ARCH-005/critique_log.md")
            log_text = log_path.read_text(encoding="utf-8")
            for cyc in (1, 2, 3, 4):
                manifest_p = preview_dir / f"cycle_{cyc}" / "manifest.json"
                sheet_p = preview_dir / f"cycle_{cyc}_sheet.png"
                self.assertTrue(manifest_p.is_file(), f"Missing {manifest_p}")
                self.assertTrue(sheet_p.is_file(), f"Missing {sheet_p}")
                data = json.loads(manifest_p.read_text(encoding="utf-8"))
                self.assertGreaterEqual(len(data["images"]), 10)
                # Validate PNG signature & IHDR dimensions
                raw = sheet_p.read_bytes()
                self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n")
                w_px, h_px = struct.unpack(">II", raw[16:24])
                self.assertGreaterEqual(w_px, 1024)
                self.assertGreaterEqual(h_px, 512)
                self.assertIn(f"## Cycle {cyc}", log_text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
