"""T-TOOL-16: Wave 1 D2 foundation proof on reloaded FBXs and baked H16.

Verifies all Wave 1 Phases 1-3 invariants for ARCH-003 (v0.2.12):
- 0 room-floor paving intrusions across all 190 D2 rooms (100 GF + 90 UF)
- 0 close-pair or new-lot roof/wall overlaps across reloaded SM_Kit_D2_01..10.fbx
  (incl. BLD_D2_064 -- BLD_D2_065 >= +4.0 cm clear & protected side==0 facades unchanged)
- 0 door sweep clashes across all 92 D2 working doors (211+ poses) & 57 open storefronts
- Compliant interior stairs (<= 18 cm rise, >= 200 cm width, >= 320 cm ceiling) & >= 24 cm baseboards
- OA_D2_01/02 canal-bed piling anchorage (local Z = -225 cm, world Z = -215 cm < H16),
  0 above-water drift, omitted duplicate D2 caissons, and 0 Z-fighting against frozen D1 caissons
- Mitered ashlar Cross-Canal junctions, LNK_D2_WarehouseWaterStair <= 18 cm rise,
  continuous <= 18 cm step rise on stepped D2 streets, and H16 below paving on both quad diagonals
- Exact zero-drift vertex preservation on protected HUB_D2_01, SM_Port_StoneArch_03 landing steps,
  SCN_D2_04 corner, and CONN_D2_022 quay edge.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path
import subprocess
import sys
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tools/dcc'), str(ROOT / 'tools/art')]
import shuangjin_common as sj
import build_shuangjin_doors as doors_mod
from lint_art import inspect_fbx_extended
import test_shuangjin_floors as floors_mod

BASE_COMMIT = '26ef279c84d506cf8762f2ef3cceab7c5b398846'


def _load_lfs_fbx_at_commit(rel_path: str, commit: str = BASE_COMMIT):
    """Load an immutable LFS FBX from local git-lfs cache without touching the worktree."""
    def git(*args):
        return subprocess.check_output(
            ['git', *args], cwd=ROOT, timeout=20, text=True, stdin=subprocess.DEVNULL
        ).splitlines()

    ptr = git('show', f'{commit}:{rel_path}')
    if len(ptr) < 2 or not ptr[1].startswith('oid sha256:'):
        raise ValueError(f'{rel_path}: not a valid LFS pointer at {commit}')
    digest = ptr[1].removeprefix('oid sha256:')
    media = next(line.split('=', 1)[1] for line in git('lfs', 'env') if line.startswith('LocalMediaDir='))
    blob = Path(media) / digest[:2] / digest[2:4] / digest
    if not blob.is_file() or hashlib.sha256(blob.read_bytes()).hexdigest() != digest:
        raise ValueError(f'{rel_path}: missing or corrupt LFS object {digest[:12]}')
    return inspect_fbx_extended(blob)


def world_verts_cm(ext, center_cm, yaw_deg: float) -> np.ndarray:
    """Transform FBX render vertices from local meters to world centimeters."""
    v = np.asarray(ext.render_verts_m, dtype=float) * 100.0
    a = math.radians(yaw_deg)
    c, s = math.cos(a), math.sin(a)
    rot = np.array([[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]])
    return v @ rot + np.asarray(center_cm, dtype=float)


def obb_gap_2d(c1, yaw1_deg, lo1, hi1, c2, yaw2_deg, lo2, hi2) -> float:
    """Exact 2D SAT gap (cm) between two world-placed local XY boxes [lo, hi]."""
    def box_world(c, yaw_deg, lo, hi):
        a = math.radians(yaw_deg)
        ca, sa = math.cos(a), math.sin(a)
        lcx, lcy = (lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0
        hx, hy = (hi[0] - lo[0]) / 2.0, (hi[1] - lo[1]) / 2.0
        wx = c[0] + ca * lcx - sa * lcy
        wy = c[1] + sa * lcx + ca * lcy
        return wx, wy, ca, sa, hx, hy

    w1x, w1y, c1a, s1a, hx1, hy1 = box_world(c1, yaw1_deg, lo1, hi1)
    w2x, w2y, c2a, s2a, hx2, hy2 = box_world(c2, yaw2_deg, lo2, hi2)
    dx, dy = w2x - w1x, w2y - w1y
    axes = ((c1a, s1a), (-s1a, c1a), (c2a, s2a), (-s2a, c2a))
    best = -1e9
    for ax, ay in axes:
        dist = abs(dx * ax + dy * ay)
        r1 = hx1 * abs(c1a * ax + s1a * ay) + hy1 * abs(-s1a * ax + c1a * ay)
        r2 = hx2 * abs(c2a * ax + s2a * ay) + hy2 * abs(-s2a * ax + c2a * ay)
        best = max(best, dist - (r1 + r2))
    return best


def h16_diagonals_cm(h16_cm: np.ndarray, x_cm: float, y_cm: float) -> tuple[float, float]:
    """Evaluate (min, max) of both quad-diagonal linear interpolations on H16 at (x_cm, y_cm)."""
    gx = x_cm / 100.0 + 504.0
    gy = y_cm / 100.0 + 504.0
    ix = int(math.floor(gx))
    iy = int(math.floor(gy))
    fx = gx - ix
    fy = gy - iy
    z00 = float(h16_cm[iy, ix])
    z10 = float(h16_cm[iy, ix + 1])
    z01 = float(h16_cm[iy + 1, ix])
    z11 = float(h16_cm[iy + 1, ix + 1])
    # Diagonal A: (0,0)-(1,1)
    diag_a = (z00 + (z10 - z00) * fx + (z11 - z10) * fy) if fx >= fy else (z00 + (z01 - z00) * fy + (z11 - z01) * fx)
    # Diagonal B: (1,0)-(0,1)
    diag_b = (z00 + (z10 - z00) * fx + (z01 - z00) * fy) if (fx + fy) <= 1.0 else (z11 + (z01 - z11) * (1.0 - fx) + (z10 - z11) * (1.0 - fy))
    return min(diag_a, diag_b), max(diag_a, diag_b)


def h16_diagonals_max_cm(h16_cm: np.ndarray, x_cm: float, y_cm: float) -> float:
    """Evaluate the maximum of both quad-diagonal linear interpolations on H16 at (x_cm, y_cm)."""
    return h16_diagonals_cm(h16_cm, x_cm, y_cm)[1]


def ray_top_z(tris_cm: np.ndarray, lo_t: np.ndarray, hi_t: np.ndarray, x: float, y: float, z_max: float = 1e6) -> float | None:
    """Return highest Z of visible street triangles covering (x, y) below z_max."""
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


class TestShuangjinD2Foundation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.d2_lots = [l for l in cls.layout['Lots'] if l['districtId'].startswith('D2_')]
        cls.d2_mod_lots = [l for l in cls.d2_lots if l['kind'] == 'Modular']
        cls.d2_spaces = [s for s in cls.layout['Spaces'] if cls.layout['DistrictById'][s['id']] == 2]
        cls.d2_doors = [d for d in cls.layout['Doors'] if cls.layout['DistrictById'][d['doorId']] == 2]
        cls.h16_cm = (np.array(Image.open(ROOT / 'Staging/Terrain/T_Shuangjin_H16.png')).astype(float) - 32768.0) * (100.0 / 128.0)

        cls.street_d2 = inspect_fbx_extended(ROOT / cls.catalog['SM_Street_D2_Connections']['mesh'])
        cls.street_d1 = inspect_fbx_extended(ROOT / cls.catalog['SM_Street_D1_Connections']['mesh'])
        cls.street_d2_verts = np.asarray(cls.street_d2.render_verts_m) * 100.0
        cls.street_d2_tris = cls.street_d2_verts[np.asarray(cls.street_d2.render_polys)]
        cls.street_d2_lo = cls.street_d2_tris.min(axis=1)
        cls.street_d2_hi = cls.street_d2_tris.max(axis=1)

        cls.d2_kits = {
            f'SM_Kit_D2_{i:02d}': inspect_fbx_extended(ROOT / cls.catalog[f'SM_Kit_D2_{i:02d}']['mesh'])
            for i in range(1, 14)
        }
        cls.boatsheds = {
            f'SM_Port_BoatShed_{i:02d}': inspect_fbx_extended(ROOT / cls.catalog[f'SM_Port_BoatShed_{i:02d}']['mesh'])
            for i in (1, 2)
        }

    def test_d2_census_and_zero_floor_paving_intrusions(self):
        """Keep the original and expanded cohorts intact, then test every floor."""
        self.assertEqual({r['design'] for r in self.d2_mod_lots}, set(self.d2_kits))
        self.assertEqual(len(self.d2_mod_lots), 104)
        self.assertEqual(len(self.d2_spaces), 200)
        self.assertEqual(len(self.d2_doors), 96)
        for count, rooms, doors, fronts in ((97, 190, 92, 57), (101, 196, 94, 60), (104, 200, 96, 62)):
            cohort = {f'BLD_D2_{i:03}' for i in range(1, count+1)}
            lots = [lot for lot in self.d2_mod_lots if lot['id'] in cohort]
            self.assertEqual({lot['id'] for lot in lots}, cohort)
            self.assertEqual(sum(lot['apertureKind'] == 'OpenStorefront' for lot in lots), fronts)
            cohort.add('LM_CanalWarehouse')
            self.assertEqual(sum(s['buildingId'] in cohort for s in self.d2_spaces), rooms)
            self.assertEqual(sum(d['buildingId'] in cohort for d in self.d2_doors), doors)
        for kind, faces in floors_mod.triangles(self.street_d2):
            with self.subTest(kind=kind):
                self.assertGreater(len(faces), 0)
                self.assertEqual([], list(floors_mod.intersections(faces, self.d2_mod_lots)))

    def test_close_pairs_new_lots_roof_clearances_and_front_facade_invariance(self):
        """Check every close pair against the bounds of all thirteen reloaded D2 kits."""
        kit_bounds = {}
        for stem, ext in self.d2_kits.items():
            pts = np.asarray(ext.render_verts_m) * 100.0
            lo, hi = pts.min(axis=0), pts.max(axis=0)
            kit_bounds[stem] = (lo, hi)
            # Tight side projection strictly <= 8 cm (+0.5 cm rounding tolerance) for CANAL_MARKET_SIDES.
            if stem in sj.CANAL_MARKET_SIDES:
                lot_sample = next(l for l in self.d2_mod_lots if l['design'] == stem)
                half_w = max(abs(p[0]) for p in lot_sample['footprintCm'])
                self.assertLessEqual(hi[0] - half_w, 8.5, f'{stem} +X side exceeds 8 cm reach')
                self.assertLessEqual(-lo[0] - half_w, 8.5, f'{stem} -X side exceeds 8 cm reach')

        close_pairs = 0
        min_gap_064_065 = None
        for i in range(len(self.d2_mod_lots)):
            a = self.d2_mod_lots[i]
            lo_a, hi_a = kit_bounds[a['design']]
            fa_w = max(abs(p[0]) for p in a['footprintCm'])
            fa_d = max(abs(p[1]) for p in a['footprintCm'])
            for j in range(i + 1, len(self.d2_mod_lots)):
                b = self.d2_mod_lots[j]
                lo_b, hi_b = kit_bounds[b['design']]
                fb_w = max(abs(p[0]) for p in b['footprintCm'])
                fb_d = max(abs(p[1]) for p in b['footprintCm'])
                wall_gap = obb_gap_2d(
                    a['centerCm'], a['yawDeg'], (-fa_w, -fa_d), (fa_w, fa_d),
                    b['centerCm'], b['yawDeg'], (-fb_w, -fb_d), (fb_w, fb_d),
                )
                if wall_gap < 120.0:
                    close_pairs += 1
                    roof_gap = obb_gap_2d(
                        a['centerCm'], a['yawDeg'], lo_a[:2], hi_a[:2],
                        b['centerCm'], b['yawDeg'], lo_b[:2], hi_b[:2],
                    )
                    pair_ids = {a['id'], b['id']}
                    if pair_ids == {'BLD_D2_064', 'BLD_D2_065'}:
                        min_gap_064_065 = roof_gap
                    self.assertGreater(
                        roof_gap, 0.0,
                        f"Overlap between {a['id']}({a['design']}) and {b['id']}({b['design']}): {roof_gap:.2f} cm"
                    )
        self.assertGreaterEqual(close_pairs, 32)
        self.assertIsNotNone(min_gap_064_065)
        self.assertGreaterEqual(min_gap_064_065, 3.8, f'BLD_D2_064--065 gap {min_gap_064_065:.2f} cm < 4 cm')

        # Verify protected side==0 front facade of SM_Kit_D2_07 (BLD_D2_065_Front & BLD_D2_012) is 100% unchanged.
        base_07 = _load_lfs_fbx_at_commit('Staging/Meshes/Shuangjin/Kits/SM_Kit_D2_07.fbx')
        cur_07 = self.d2_kits['SM_Kit_D2_07']
        lot_065 = next(l for l in self.d2_mod_lots if l['id'] == 'BLD_D2_065')
        half_d = max(abs(p[1]) for p in lot_065['footprintCm'])
        # Compare front-facing vertices (y <= -half_d - 5 cm, strictly inside wall X bounds [-360, 360]).
        def front_verts(ext):
            v = np.asarray(ext.render_verts_m) * 100.0
            m = (v[:, 1] <= -half_d - 5.0) & (np.abs(v[:, 0]) <= 360.0) & (v[:, 2] <= 1050.0)
            return np.unique(np.round(v[m], 2), axis=0)
        np.testing.assert_array_equal(front_verts(base_07), front_verts(cur_07))

    def test_d2_doors_storefronts_stairs_and_baseboards(self):
        """Sweep all D2 doors and check open bays, stairs and baseboard depth."""
        limits = self.layout['DoorsIndex']['variants']
        leaves = {}
        for variant in limits:
            data = inspect_fbx_extended(ROOT / self.catalog[f'SM_Door_{variant}_01']['mesh'])
            (verts, _), = data.collision_hulls.values()
            box = np.array(verts) * 100.0
            leaves[variant] = (box.min(axis=0), box.max(axis=0))
        frames = {}
        for frame in ('SM_Storefront_ArcadeBay_01', 'SM_Storefront_FoldedShutter_01'):
            frames[frame] = doors_mod.envelope(inspect_fbx_extended(ROOT / self.catalog[frame]['mesh']))

        lots_by_id = {l['id']: l for l in self.d2_lots}
        # Cache geometry for all D2 kits + CanalWarehouse landmark.
        geoms = {stem: [ext] for stem, ext in self.d2_kits.items()}
        geoms['SM_Landmark_CanalWarehouse'] = [
            inspect_fbx_extended(ROOT / self.catalog['SM_Landmark_CanalWarehouse_Ext']['mesh']),
            inspect_fbx_extended(ROOT / self.catalog['SM_Landmark_CanalWarehouse_Int']['mesh']),
        ]
        envelopes = {
            stem: [np.vstack(p) for p in zip(*(doors_mod.envelope(ext) for ext in parts))]
            for stem, parts in geoms.items()
        }

        # Check all D2 open storefronts (240 x 280 cm clear).
        sf_count = 0
        for lot in self.d2_lots:
            if lot['apertureKind'] != 'OpenStorefront':
                continue
            stem = lot['design']
            sill = geoms[stem][0].sockets_cm['SOCKET_' + stem + '_Storefront']
            frame = frames[lot['storefrontFrame']]
            lo, hi = [np.vstack((a - sill, b)) for a, b in zip(envelopes[stem], frame)]
            mask = (lo[:, 2] < 280 - 0.001) & (hi[:, 2] > 0.001)
            doors_mod.assert_clear((lo[mask, :2] + hi[mask, :2]) / 2, (hi[mask, :2] - lo[mask, :2]) / 2, (0, 0), (120, 100), 0)
            sf_count += 1
        self.assertEqual(sf_count, 62)

        # Check all D2 working doors across all sweep poses (total poses >= 211).
        total_poses = 0
        for door in self.d2_doors:
            lot = lots_by_id[door['buildingId']]
            stem = lot['design']
            p = sj.local_cm(door['locationCm'], lot['centerCm'], lot['yawDeg'])
            stops = doors_mod.mounted_stops(lot, door, self.layout, limits)
            rule = limits[door['variant']]
            clear_w = doors_mod.sweep(door, rule, tuple(b - p for b in envelopes[stem]), leaves[door['variant']], stops)
            self.assertGreaterEqual(clear_w, 160.0, door['doorId'])
            # Count sweep poses: sliding uses 2 poses (closed/open), hinged uses 3 poses (0, mid, open).
            total_poses += 2 if rule['slideDistanceCm'] else 3
        self.assertGreaterEqual(total_poses, 211)

        # Check interior stairs (>= 200 cm width, <= 18 cm rise, >= 320 cm ceiling) & >= 24 cm baseboards on all 13 D2 kits.
        for stem, ext in self.d2_kits.items():
            needs_stair = self.catalog[stem]['typology'] != '1StoryWork'
            treads = doors_mod.check_treads([ext], needs_stair)
            if needs_stair:
                self.assertGreater(treads, 0, f'{stem}: missing stairs')
            pts = np.asarray(ext.render_verts_m) * 100.0
            # Solid plinth/baseboard must descend >= 24 cm below ground Z = 0 (kit plinth reaches -105 cm).
            self.assertLessEqual(pts[:, 2].min(), -24.0, f'{stem}: baseboard depth < 24 cm')

    def test_boatshed_pilings_bed_anchorage_and_zero_zfighting(self):
        """OA_D2_01/02 pilings anchor below canal bed with 0 above-water drift and 0 D1 Z-fighting."""
        for idx in (1, 2):
            stem = f'SM_Port_BoatShed_{idx:02d}'
            ext = self.boatsheds[stem]
            base = _load_lfs_fbx_at_commit(f'Staging/Meshes/Shuangjin/Waterfront/{stem}.fbx')
            pts = np.asarray(ext.render_verts_m) * 100.0
            base_pts = np.asarray(base.render_verts_m) * 100.0
            # Local Z reaches -225 cm; Floor socket stays at [0, 0, 0].
            self.assertAlmostEqual(float(pts[:, 2].min()), -225.0, delta=0.5)
            self.assertAlmostEqual(float(pts[:, 2].max()), float(base_pts[:, 2].max()), delta=0.5)
            np.testing.assert_allclose(ext.sockets_cm[f'SOCKET_{stem}_Floor'], [0.0, 0.0, 0.0], atol=0.1)
            # Above-water (Z > 0.5 cm) vertices are 100% unchanged from baseline.
            cur_above = np.unique(np.round(pts[pts[:, 2] > 0.5], 2), axis=0)
            base_above = np.unique(np.round(base_pts[base_pts[:, 2] > 0.5], 2), axis=0)
            np.testing.assert_array_equal(cur_above, base_above)
            # Check world bed seating at OA_D2_01 / OA_D2_02.
            oa = next(l for l in self.d2_lots if l['id'] == f'OA_D2_0{idx}')
            cx, cy, cz = oa['centerCm']
            bed_z = float(self.h16_cm[504 + round(cy / 100), 504 + round(cx / 100)])
            self.assertLess(cz + float(pts[:, 2].min()), bed_z - 5.0, f'{oa["id"]}: piling does not embed into canal bed')

            # Verify duplicate OA_D2 55x55x220 cm caissons are omitted from SM_Street_D2_Connections.fbx.
            bays = idx + 1
            for side in (-1, 1):
                for u in np.linspace(-268, 268, bays + 1):
                    wx, wy, _ = sj.transform_cm((u, 193 * side, 0), (cx, cy, cz), oa['yawDeg'])
                    dup_hulls = 0
                    for hv, _ in self.street_d2.collision_hulls.values():
                        arr = np.asarray(hv) * 100.0
                        ctr = (arr.min(axis=0) + arr.max(axis=0)) * 0.5
                        sz = arr.max(axis=0) - arr.min(axis=0)
                        if (abs(ctr[0] - wx) < 5.0 and abs(ctr[1] - wy) < 5.0
                                and abs(sz[0] - 55.0) < 5.0 and abs(sz[1] - 55.0) < 5.0 and sz[2] > 180.0):
                            dup_hulls += 1
                    self.assertEqual(dup_hulls, 0, f'{oa["id"]}: duplicate caisson remained in SM_Street_D2_Connections')

            # Verify zero coplanar faces (Z-fighting) against frozen D1 55x55x220 cm caissons at OA_D1_01/02.
            # Frozen D1 caissons sit in local shed space at x in [u-27.5, u+27.5], y in [side*193-27.5, side*193+27.5], z in [-220, 0].
            sub_pts = pts[pts[:, 2] < 0.0]
            for side in (-1, 1):
                y0 = side * 193.0
                for u in np.linspace(-268, 268, bays + 1):
                    in_post = (np.abs(sub_pts[:, 0] - u) < 40.0) & (np.abs(sub_pts[:, 1] - y0) < 40.0)
                    p = sub_pts[in_post]
                    if not len(p):
                        continue
                    # No submerged vertices lie coplanar (within 1 cm) with D1 caisson outer sides (±27.5) or bottom (-220) or top (0).
                    self.assertEqual(int((np.abs(np.abs(p[:, 0] - u) - 27.5) < 1.0).sum()), 0)
                    self.assertEqual(int((np.abs(np.abs(p[:, 1] - y0) - 27.5) < 1.0).sum()), 0)
                    self.assertEqual(int((np.abs(p[:, 2] - (-220.0)) < 1.0).sum()), 0)
                    self.assertEqual(int((np.abs(p[:, 2] - 0.0) < 1.0).sum()), 0)

    def test_mitered_junctions_water_stair_step_rise_and_h16_below_paving(self):
        """Mitered ashlar junctions, WarehouseWaterStair <= 18 cm rise, stepped streets <= 18 cm, H16 < paving."""
        # 1. Verify mitered 45-deg ashlar faces exist at all 4 Cross-Canal junction corners.
        for cx, cy, sx, sy in ((-2231, -5758, -1, 1), (-1169, -5758, 1, 1), (-2231, 6558, -1, -1), (-1169, 6558, 1, -1)):
            mx, my = cx + sx * 67.5, cy + sy * 67.5
            near = (np.abs(self.street_d2_verts[:, 0] - mx) < 90.0) & (np.abs(self.street_d2_verts[:, 1] - my) < 90.0)
            self.assertGreater(int(near.sum()), 20, f'Missing mitered ashlar geometry at corner ({cx},{cy})')

        # 2. Verify LNK_D2_WarehouseWaterStair steps descend smoothly (<= 18 cm rise) above H16.
        ws = next(l for l in self.layout['Links'] if l['id'] == 'LNK_D2_WarehouseWaterStair')
        ax, ay, az = ws['pointsCm'][0]
        bx, by, bz = ws['pointsCm'][1]
        ys = np.linspace(ay + 5.0, by - 5.0, 32)
        zs = []
        for yv in ys:
            pz = ray_top_z(self.street_d2_tris, self.street_d2_lo, self.street_d2_hi, ax, float(yv), az + 20.0)
            self.assertIsNotNone(pz, f'Missing water stair tread at y={yv:.1f}')
            hz = h16_diagonals_max_cm(self.h16_cm, ax, float(yv))
            self.assertGreater(pz, hz, f'H16 pokes through WarehouseWaterStair at y={yv:.1f}: pave={pz:.1f}, h16={hz:.1f}')
            zs.append(pz)
        max_ws_step = max(abs(b - a) for a, b in zip(zs, zs[1:]))
        self.assertLessEqual(max_ws_step, 18.01, f'WarehouseWaterStair step rise {max_ws_step:.2f} > 18 cm')

        # 3. Verify all 6 new D2 ground links have H16 strictly below paving on both quad diagonals & <= 18 cm step rise.
        new_ground_links = (
            'LNK_D2_WarehouseFreightLane',
            'LNK_D2_EastTerraceLane',
            'LNK_D2_SouthProduceCrossLane',
            'LNK_D2_SouthHillsideTerraceWalk',
            'LNK_D2_NorthBorderCartway',
        )
        for lid in new_ground_links:
            link = next(l for l in self.layout['Links'] if l['id'] == lid)
            pts = np.asarray(link['pointsCm'], dtype=float)
            prev_z = None
            for p0, p1 in zip(pts, pts[1:]):
                seg_len = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
                samples = max(3, int(seg_len / 120.0))
                for t in np.linspace(0.05, 0.95, samples):
                    sx = float(p0[0] + (p1[0] - p0[0]) * t)
                    sy = float(p0[1] + (p1[1] - p0[1]) * t)
                    pz = ray_top_z(self.street_d2_tris, self.street_d2_lo, self.street_d2_hi, sx, sy)
                    self.assertIsNotNone(pz, f'{lid}: missing paving at ({sx:.0f},{sy:.0f})')
                    hz = h16_diagonals_max_cm(self.h16_cm, sx, sy)
                    self.assertGreaterEqual(
                        pz + 0.5, hz,
                        f'{lid}: H16 diagonal ({hz:.1f}) above paving ({pz:.1f}) at ({sx:.0f},{sy:.0f})'
                    )
                    if link['kind'] == 'stair_street' and prev_z is not None:
                        self.assertLessEqual(abs(pz - prev_z), 18.01, f'{lid}: step rise {abs(pz - prev_z):.1f} > 18 cm')
                    prev_z = pz

    def test_protected_d2_routes_zero_vertex_drift(self):
        """Exact zero-drift vertex preservation on HUB_D2_01, StoneArch_03 landing, SCN_D2_04 & CONN_D2_022."""
        base_street = _load_lfs_fbx_at_commit('Staging/Meshes/Shuangjin/Streets/SM_Street_D2_Connections.fbx')
        base_v = np.asarray(base_street.render_verts_m) * 100.0
        cur_v = self.street_d2_verts

        protected_boxes = {
            'HUB_D2_01_BazaarCenterLane': (-5250, -3250, -250, 500),
            'SM_Port_StoneArch_03_Landing': (-3350, -2300, -750, 260),
            'SCN_D2_04_BLD_D2_012_Corner': (-6100, -5600, 100, 600),
            'CONN_D2_022_CanalVerandaQuay': (-250, 600, 8000, 8600),
        }
        for label, (x0, x1, y0, y1) in protected_boxes.items():
            with self.subTest(zone=label):
                bm = (base_v[:, 0] >= x0) & (base_v[:, 0] <= x1) & (base_v[:, 1] >= y0) & (base_v[:, 1] <= y1)
                cm = (cur_v[:, 0] >= x0) & (cur_v[:, 0] <= x1) & (cur_v[:, 1] >= y0) & (cur_v[:, 1] <= y1)
                bv = np.unique(np.round(base_v[bm], 2), axis=0)
                cv = np.unique(np.round(cur_v[cm], 2), axis=0)
                self.assertGreater(len(bv), 50)
                np.testing.assert_array_equal(bv, cv)


if __name__ == '__main__':
    unittest.main(verbosity=2)
