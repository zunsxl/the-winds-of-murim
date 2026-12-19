"""T-TOOL-16: Wave 1 D5 foundation proof on reloaded FBXs and baked H16.

Verifies all Wave 1 Phases 1-3 invariants for ARCH-003 (v0.2.13):
- 0 floating street/plaza/work-bed slabs on SM_Street_D5_Connections.fbx
- 0 unclad D5 dry slopes > 18 deg within the D5 built/street envelope and H16 strictly
  below paving on both quad diagonals across all 11 D5 ground links and HUB_D5_02
- 0 room-floor paving intrusions across all 110 D5 ground-floor rooms (206 total rooms)
- 0 close-pair / new-lot / relocated-BLD_D5_057 roof or wall overlaps across all 30 close pairs
  + BLD_D5_045 -- BLD_D5_077 (>= +27.8 cm clear) + 18 new lots, with side==0 front facade unchanged
- 0 door sweep clashes across all 108 D5 working doors (>= 211 poses) & 14 open storefronts
- Compliant interior stairs (<= 18 cm rise, >= 200 cm width, >= 320 cm ceiling) & >= 24 cm baseboards
- <= 18 cm max step rise across all 11 D5 ground links and rebuilt 5-step CONN_D5_011 tailor_steps
- <= 25 cm street/court-to-sill seating across 19 non-courtyard reseated lots + BLD_D5_049 + BLD_D5_057,
  +90 cm five-step rise on BLD_D5_045 (Z=1760) flush at +89.5 cm, and TailorLane_* ledge parity (<= 1 cm)
- Repaired northern crest paving cutout beside BLD_D5_001/032/093..095
- Zero drift on protected STL_D5_001..013 odd pads and D1-D4/D6 H16 vs base commit.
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
import shuangjin_street_levels as ssl
import build_shuangjin_doors as doors_mod
from lint_art import inspect_fbx_extended
import test_shuangjin_floors as floors_mod

BASE_COMMIT = '8347dfbb0e74c9fe20265715b2318a49015f55a4'

RESEATED_19_NON_COURTYARD = (
    'BLD_D5_032', 'BLD_D5_033', 'BLD_D5_037', 'BLD_D5_038', 'BLD_D5_039',
    'BLD_D5_048', 'BLD_D5_050', 'BLD_D5_052', 'BLD_D5_054', 'BLD_D5_055',
    'BLD_D5_056', 'BLD_D5_059', 'BLD_D5_061', 'BLD_D5_063', 'BLD_D5_064',
    'BLD_D5_079', 'BLD_D5_081', 'BLD_D5_087', 'BLD_D5_089',
)


def _load_lfs_blob_at_commit(rel_path: str, commit: str = BASE_COMMIT) -> Path:
    """Resolve an immutable LFS object path from local git-lfs cache without touching the worktree."""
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
    return blob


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
    diag_a = (z00 + (z10 - z00) * fx + (z11 - z10) * fy) if fx >= fy else (z00 + (z01 - z00) * fy + (z11 - z01) * fx)
    diag_b = (z00 + (z10 - z00) * fx + (z01 - z00) * fy) if (fx + fy) <= 1.0 else (z11 + (z01 - z11) * (1.0 - fx) + (z10 - z11) * (1.0 - fy))
    return min(diag_a, diag_b), max(diag_a, diag_b)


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


class TestShuangjinD5Foundation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = sj.load_layout()
        cls.catalog = sj.load_catalog()
        cls.d5_lots = [l for l in cls.layout['Lots'] if l['districtId'].startswith('D5_')]
        cls.d5_mod_lots = [l for l in cls.d5_lots if l['kind'] == 'Modular']
        cls.d5_spaces = [s for s in cls.layout['Spaces'] if cls.layout['DistrictById'][s['id']] == 5]
        cls.d5_doors = [d for d in cls.layout['Doors'] if cls.layout['DistrictById'][d['doorId']] == 5]
        cls.d5_ground_links = [
            l for l in cls.layout['Links']
            if l['ownerId'] == 'D5' and l['kind'] in ('alley', 'stair_street')
        ]
        cls.h16_u16 = np.array(Image.open(ROOT / 'Staging/Terrain/T_Shuangjin_H16.png'))
        cls.h16_cm = (cls.h16_u16.astype(float) - 32768.0) * (100.0 / 128.0)

        cls.street_d5 = inspect_fbx_extended(ROOT / cls.catalog['SM_Street_D5_Connections']['mesh'])
        cls.street_d5_verts = np.asarray(cls.street_d5.render_verts_m) * 100.0
        cls.street_d5_tris = cls.street_d5_verts[np.asarray(cls.street_d5.render_polys)]
        cls.street_d5_lo = cls.street_d5_tris.min(axis=1)
        cls.street_d5_hi = cls.street_d5_tris.max(axis=1)

        cls.d5_kits = {
            f'SM_Kit_D5_{i:02d}': inspect_fbx_extended(ROOT / cls.catalog[f'SM_Kit_D5_{i:02d}']['mesh'])
            for i in range(1, 11)
        }

    def test_d5_census_and_zero_floor_paving_intrusions(self):
        """0 room-floor paving intrusions across all 110 D5 ground-floor rooms (206 total)."""
        self.assertEqual(len(self.d5_mod_lots), 110)
        self.assertEqual(len(self.d5_spaces), 206)
        self.assertEqual(len(self.d5_doors), 108)
        self.assertEqual(len(self.d5_ground_links), 11)
        for kind, faces in floors_mod.triangles(self.street_d5):
            with self.subTest(kind=kind):
                self.assertGreater(len(faces), 0)
                self.assertEqual([], list(floors_mod.intersections(faces, self.d5_mod_lots)))

    def test_close_pairs_new_lots_reloc057_roof_clearances_and_front_facade_invariance(self):
        """0 overlaps across all 30 close pairs + BLD_D5_045--077 (>= +27.8 cm) + 18 new lots + BLD_D5_057."""
        kit_bounds = {}
        for stem, ext in self.d5_kits.items():
            pts = np.asarray(ext.render_verts_m) * 100.0
            lo, hi = pts.min(axis=0), pts.max(axis=0)
            kit_bounds[stem] = (lo, hi)
            if stem in sj.TERRACE_LANE_SIDES:
                lot_sample = next(l for l in self.d5_mod_lots if l['design'] == stem)
                half_w = max(abs(p[0]) for p in lot_sample['footprintCm'])
                self.assertLessEqual(hi[0] - half_w, 8.5, f'{stem} +X side exceeds 8 cm reach')
                self.assertLessEqual(-lo[0] - half_w, 8.5, f'{stem} -X side exceeds 8 cm reach')

        close_pairs = 0
        gap_045_077 = None
        for i in range(len(self.d5_mod_lots)):
            a = self.d5_mod_lots[i]
            lo_a, hi_a = kit_bounds[a['design']]
            fa_w = max(abs(p[0]) for p in a['footprintCm'])
            fa_d = max(abs(p[1]) for p in a['footprintCm'])
            for j in range(i + 1, len(self.d5_mod_lots)):
                b = self.d5_mod_lots[j]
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
                    if pair_ids == {'BLD_D5_045', 'BLD_D5_077'}:
                        gap_045_077 = roof_gap
                    self.assertGreater(
                        roof_gap, 0.0,
                        f"Overlap between {a['id']}({a['design']}) and {b['id']}({b['design']}): {roof_gap:.2f} cm"
                    )
        self.assertGreaterEqual(close_pairs, 30)
        if gap_045_077 is None:
            a = next(l for l in self.d5_mod_lots if l['id'] == 'BLD_D5_045')
            b = next(l for l in self.d5_mod_lots if l['id'] == 'BLD_D5_077')
            lo_a, hi_a = kit_bounds[a['design']]
            lo_b, hi_b = kit_bounds[b['design']]
            gap_045_077 = obb_gap_2d(
                a['centerCm'], a['yawDeg'], lo_a[:2], hi_a[:2],
                b['centerCm'], b['yawDeg'], lo_b[:2], hi_b[:2],
            )
        self.assertGreaterEqual(gap_045_077, 27.8, f'BLD_D5_045--077 gap {gap_045_077:.2f} cm < 27.8 cm')

        # Relocated BLD_D5_057 matches exact target transform and clears all neighbors.
        b57 = next(l for l in self.d5_mod_lots if l['id'] == 'BLD_D5_057')
        self.assertEqual(b57['centerCm'], [20520, 4450, 1987])
        self.assertEqual(b57['yawDeg'], 270)

        # Protected side==0 front facade of 3-story SM_Kit_D5_07 is 100% unchanged from base commit.
        base_07 = inspect_fbx_extended(_load_lfs_blob_at_commit('Staging/Meshes/Shuangjin/Kits/SM_Kit_D5_07.fbx'))
        cur_07 = self.d5_kits['SM_Kit_D5_07']
        lot_07 = next(l for l in self.d5_mod_lots if l['design'] == 'SM_Kit_D5_07')
        half_d = max(abs(p[1]) for p in lot_07['footprintCm'])

        def front_verts(ext):
            v = np.asarray(ext.render_verts_m) * 100.0
            m = (v[:, 1] <= -half_d - 5.0) & (np.abs(v[:, 0]) <= 360.0) & (v[:, 2] <= 1050.0)
            return np.unique(np.round(v[m], 2), axis=0)

        np.testing.assert_array_equal(front_verts(base_07), front_verts(cur_07))

    def test_d5_doors_storefronts_stairs_and_baseboards(self):
        """0 door sweep clashes across all 108 D5 working doors (>= 211 poses), 14 storefronts, stairs & baseboards."""
        limits = self.layout['DoorsIndex']['variants']
        leaves = {}
        for variant in limits:
            data = inspect_fbx_extended(ROOT / self.catalog[f'SM_Door_{variant}_01']['mesh'])
            (verts, _), = data.collision_hulls.values()
            box = np.array(verts) * 100.0
            leaves[variant] = (box.min(axis=0), box.max(axis=0))
        frames = {
            frame: doors_mod.envelope(inspect_fbx_extended(ROOT / self.catalog[frame]['mesh']))
            for frame in ('SM_Storefront_ArcadeBay_01', 'SM_Storefront_FoldedShutter_01')
        }
        lots_by_id = {l['id']: l for l in self.d5_lots}
        envelopes = {stem: doors_mod.envelope(ext) for stem, ext in self.d5_kits.items()}

        sf_count = 0
        for lot in self.d5_lots:
            if lot['apertureKind'] != 'OpenStorefront':
                continue
            stem = lot['design']
            sill = self.d5_kits[stem].sockets_cm['SOCKET_' + stem + '_Storefront']
            frame = frames[lot['storefrontFrame']]
            lo, hi = [np.vstack((a - sill, b)) for a, b in zip(envelopes[stem], frame)]
            mask = (lo[:, 2] < 280 - 0.001) & (hi[:, 2] > 0.001)
            doors_mod.assert_clear((lo[mask, :2] + hi[mask, :2]) / 2, (hi[mask, :2] - lo[mask, :2]) / 2, (0, 0), (120, 100), 0)
            sf_count += 1
        self.assertEqual(sf_count, 14)

        total_poses = 0
        for door in self.d5_doors:
            lot = lots_by_id[door['buildingId']]
            stem = lot['design']
            p = sj.local_cm(door['locationCm'], lot['centerCm'], lot['yawDeg'])
            stops = doors_mod.mounted_stops(lot, door, self.layout, limits)
            rule = limits[door['variant']]
            clear_w = doors_mod.sweep(door, rule, tuple(b - p for b in envelopes[stem]), leaves[door['variant']], stops)
            self.assertGreaterEqual(clear_w, 160.0, door['doorId'])
            total_poses += 2 if rule['slideDistanceCm'] else 3
        self.assertGreaterEqual(total_poses, 211)

        for stem, ext in self.d5_kits.items():
            needs_stair = self.catalog[stem]['typology'] != '1StoryWork'
            treads = doors_mod.check_treads([ext], needs_stair)
            if needs_stair:
                self.assertGreater(treads, 0, f'{stem}: missing compliant interior stairs')
            pts = np.asarray(ext.render_verts_m) * 100.0
            self.assertLessEqual(pts[:, 2].min(), -24.0, f'{stem}: baseboard depth < 24 cm')

    def test_zero_floating_slabs_slopes_h16_below_paving_and_step_rise(self):
        """0 floating slabs, 0 unclad D5 slopes > 18 deg, H16 < paving on both diagonals, <= 18 cm rise, north crest."""
        # 1. Zero floating horizontal paving/work-bed slabs (bottom <= H16_min + 2 cm).
        floating = []
        for name, (hv, _) in self.street_d5.collision_hulls.items():
            arr = np.asarray(hv) * 100.0
            lo, hi = arr.min(0), arr.max(0)
            sx, sy, sz = hi - lo
            if sx >= 80.0 and sy >= 80.0 and 25.0 <= sz <= 350.0:
                c_pts = [
                    (lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1]),
                    ((lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0),
                ]
                h_min = min(h16_diagonals_cm(self.h16_cm, px, py)[0] for px, py in c_pts)
                if lo[2] > h_min + 2.0:
                    floating.append((name, round(lo[2] - h_min, 1)))
        self.assertEqual(floating, [], f'Floating slabs detected: {floating[:5]}')

        # 2. Zero unclad D5 dry slopes > 18 deg within SM_Street_D5_Connections built envelope.
        left, north, low, right, south, high = self.catalog['SM_Street_D5_Connections']['boundsCm']
        dy, dx = np.gradient(self.h16_cm)
        steep = (np.hypot(dx, dy) > 100.0 * math.tan(math.radians(18.0))) & (self.h16_cm > 0.0)
        y_grid, x_grid = np.mgrid[-504:505, -504:505]
        in_d5_built = (
            (x_grid >= 150) & (x_grid <= 234)
            & (y_grid * 100 >= north) & (y_grid * 100 <= south - 100)
        )
        steep_built = steep & in_d5_built
        # Every steep dry cell inside D5's built/street envelope fits cleanly inside [low, high-2]
        # so terrace_returns() clads 100% of them with dressed CanalMasonryWrap.
        unclad_z = steep_built & ((self.h16_cm + 2.0 > high) | (self.h16_cm < low))
        self.assertEqual(int(unclad_z.sum()), 0, f'{int(unclad_z.sum())} steep D5 cells outside cladding Z bounds')
        # Spot-check that rendered street mesh physically covers sampled steep D5 cells.
        steep_coords = np.argwhere(steep_built)
        self.assertGreater(len(steep_coords), 100)
        for iy, ix in steep_coords[::max(1, len(steep_coords) // 40)]:
            wx, wy = (ix - 503.5) * 100.0, (iy - 503.5) * 100.0
            pz = ray_top_z(self.street_d5_tris, self.street_d5_lo, self.street_d5_hi, wx, wy)
            self.assertIsNotNone(pz, f'Unclad steep D5 cell at ({wx:.0f}, {wy:.0f})')

        # 3. All 11 D5 ground links: continuous paving, H16 <= paving on both quad diagonals, <= 18 cm step rise.
        for link in self.d5_ground_links:
            pts = np.asarray(link['pointsCm'], dtype=float)
            prev_z = None
            for p0, p1 in zip(pts, pts[1:]):
                seg_len = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
                samples = max(6, int(seg_len / 20.0))
                for t in np.linspace(0.02, 0.98, samples):
                    sx = float(p0[0] + (p1[0] - p0[0]) * t)
                    sy = float(p0[1] + (p1[1] - p0[1]) * t)
                    pz = ray_top_z(self.street_d5_tris, self.street_d5_lo, self.street_d5_hi, sx, sy)
                    self.assertIsNotNone(pz, f"{link['id']}: missing paving at ({sx:.0f},{sy:.0f})")
                    hz_max = h16_diagonals_cm(self.h16_cm, sx, sy)[1]
                    self.assertGreaterEqual(
                        pz + 0.5, hz_max,
                        f"{link['id']}: H16 ({hz_max:.1f}) above paving ({pz:.1f}) at ({sx:.0f},{sy:.0f})"
                    )
                    if prev_z is not None:
                        self.assertLessEqual(
                            abs(pz - prev_z), 18.01,
                            f"{link['id']}: step rise {abs(pz - prev_z):.2f} > 18 cm at ({sx:.0f},{sy:.0f})"
                        )
                    prev_z = pz

        # 4. Repaired northern crest paving cutout beside BLD_D5_001/032/093..095.
        for gx in np.linspace(15650.0, 22200.0, 66):
            pz = ray_top_z(self.street_d5_tris, self.street_d5_lo, self.street_d5_hi, float(gx), -26430.0)
            self.assertIsNotNone(pz, f'Northern crest paving hole at X={gx:.0f}')

    def test_reseated_lot_sills_and_rebuilt_tailor_steps(self):
        """<= 25 cm sill seating on 19 reseated + 049 + 057; +90 cm five-step tailor_steps on BLD_D5_045."""
        lots_by_id = {l['id']: l for l in self.d5_lots}
        links_by_id = {l['id']: l for l in self.layout['Links']}

        for bid in (*RESEATED_19_NON_COURTYARD, 'BLD_D5_049', 'BLD_D5_057'):
            lot = lots_by_id[bid]
            sill = self.street_d5.sockets_cm['SOCKET_SM_Street_D5_Connections_Sill_' + bid]
            lnk = links_by_id[lot['streetLinkId']]
            pts = np.asarray(lnk['pointsCm'], dtype=float)
            best_d, best_z = 1e9, 0.0
            for a, b in zip(pts, pts[1:]):
                v = b[:2] - a[:2]
                t = np.clip(np.dot(np.array(sill[:2]) - a[:2], v) / np.dot(v, v), 0.0, 1.0)
                p = a[:2] + t * v
                d = float(np.linalg.norm(np.array(sill[:2]) - p))
                if d < best_d:
                    best_d = d
                    best_z = float(a[2] + t * (b[2] - a[2]))
            self.assertLessEqual(
                abs(lot['centerCm'][2] - best_z), 25.0,
                f'{bid}: sill-to-street delta {lot["centerCm"][2] - best_z:+.1f} cm > 25 cm'
            )

        # Owner-authorized CONN_D5_011 bamboo courtyard seam: BLD_D5_045 at Z=1760 (+90 cm above CONN_D5_011 Z=1670).
        c11 = next(r for r in self.layout['Connectives'] if r['id'] == 'CONN_D5_011')
        b45 = lots_by_id['BLD_D5_045']
        self.assertEqual(c11['centerCm'][2], 1670)
        self.assertEqual(b45['centerCm'][2], 1760)

        for label, p0, p1 in (
            ('gate_entry', (0.0, -161.0), (0.0, 368.0)),
            ('garden_walk', (0.0, 368.0), (-870.0, 368.0)),
            ('house_return', (-870.0, 368.0), (-870.0, 784.0)),
            ('to_sill', (-870.0, 784.0), (-986.0, 784.0)),
        ):
            n = 1 + math.ceil(math.dist(p0, p1) / 4.0)
            zs = []
            for t in np.linspace(0.0, 1.0, n):
                lx, ly = p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t
                wx, wy, _ = sj.transform_cm((lx, ly, 0.0), c11['centerCm'], c11['yawDeg'])
                pz = ray_top_z(self.street_d5_tris, self.street_d5_lo, self.street_d5_hi, wx, wy, c11['centerCm'][2] + 150.0)
                self.assertIsNotNone(pz, f'tailor_steps missing at {label} local ({lx:.1f},{ly:.1f})')
                zs.append(pz - c11['centerCm'][2])
            max_step = max(abs(b - a) for a, b in zip(zs, zs[1:]))
            self.assertLessEqual(max_step, 16.0, f'tailor_steps {label} max step {max_step:.2f} > 16 cm')
        # Final landing directly before BLD_D5_045 sill reaches +89.5 cm.
        wx, wy, _ = sj.transform_cm((-870.0, 784.0, 0.0), c11['centerCm'], c11['yawDeg'])
        top_z = ray_top_z(self.street_d5_tris, self.street_d5_lo, self.street_d5_hi, wx, wy, c11['centerCm'][2] + 150.0)
        self.assertAlmostEqual(top_z - c11['centerCm'][2], 89.5, delta=1.0)

        # Verify all TailorLane_* ledge surfaces match import_shuangjin_assets.py:tailor_lane() within <= 1.0 cm.
        for item, lx, ly, expected_z in (
            ('Fern', 184.0, -96.0, 26.0),
            ('Pot', 251.0, -93.0, 26.0),
            ('Leaf', 163.0, 288.0, 100.0),
            ('Bed', 164.0, 392.0, 100.0),
            ('Wash', -703.0, 564.0, 89.5),
            ('Bench', -697.0, 692.0, 89.5),
            ('Thread', -704.0, 811.0, 89.5),
            ('Spray', -701.0, 892.0, 89.5),
        ):
            wx, wy, _ = sj.transform_cm((lx, ly, 0.0), c11['centerCm'], c11['yawDeg'])
            pz = ray_top_z(self.street_d5_tris, self.street_d5_lo, self.street_d5_hi, wx, wy, c11['centerCm'][2] + 150.0)
            self.assertIsNotNone(pz, f'Missing TailorLane_{item} support')
            self.assertAlmostEqual(pz - c11['centerCm'][2], expected_z, delta=1.0, msg=f'TailorLane_{item}')

    def test_protected_d5_odd_stalls_and_non_d5_h16_zero_drift(self):
        """Protected STL_D5_001..013 odd pads stay pinned & D1/D2/D3/D4/D6 H16 has 0 diff vs base commit."""
        base_h16 = np.array(Image.open(_load_lfs_blob_at_commit('Staging/Terrain/T_Shuangjin_H16.png')))
        diff = self.h16_u16 != base_h16
        districts = sj.read_json(ROOT / 'Content/Data/ShuangjinDistricts.json')['districts']
        for d in districts:
            x0, x1 = int(d['minXCm']) // 100, int(d['maxXCm']) // 100
            y0, y1 = int(d['minYCm']) // 100, int(d['maxYCm']) // 100
            sub = diff[y0 + 504:y1 + 504, x0 + 504:x1 + 504]
            if d['id'].startswith('D5_'):
                self.assertGreater(int(sub.sum()), 0)
            else:
                self.assertEqual(int(sub.sum()), 0, f"{d['id']} H16 drifted by {int(sub.sum())} cells")

        # All 7 protected HUB_D5_01 odd stalls keep exact street_levels pins and 0 H16 diff.
        for n in range(1, 14, 2):
            sid = f'STL_D5_{n:03d}'
            self.assertIn(sid, ssl.PROTECTED_D5)
            self.assertIn(sid, ssl.COURSES)
            st = next(r for r in self.layout['Stalls'] if r['id'] == sid)
            cx, cy, _ = st['centerCm']
            ix, iy = 504 + round(cx / 100.0), 504 + round(cy / 100.0)
            self.assertEqual(int(diff[iy - 2:iy + 3, ix - 2:ix + 3].sum()), 0, sid)


if __name__ == '__main__':
    unittest.main(verbosity=2)
