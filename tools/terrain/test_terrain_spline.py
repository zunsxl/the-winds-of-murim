#!/usr/bin/env python3
"""Pure-stdlib unit tests for tools/terrain_spline.py & ArtSource/Terrain/HomeValley.vars.json (T-TOOL-05).

Contract: docs/specs/v0.1.5-technical-spec.md Overview §2.1, Test Plan T-TOOL-05 & DEC-074.
Verifies:
  1. ArtSource/Terrain/HomeValley.vars.json schemaVersion == 1, <= 64 KiB, 18 meandering waypoints
     from [585.0, 475.0, 141.0, 3.2] to [-1260.0, 535.0, 0.80, 24.0].
  2. Sinuosity index SI >= 1.18 across both full-valley (+585 -> -1260 m) and upper-to-pool (+585 -> -340 m) reaches.
  3. Fritsch-Carlson monotone PCHIP Z(s): strictly dZ/ds <= 0 everywhere, zero overshoot/undershoot,
     and exact coplanar 4.000 m Natural Pool leveling across pool_r <= 1.25.
  4. Wet-waterline multi-octave width perturbation determinism (seed = 20260101), ±18%-28% variation,
     and curvature-driven inner/outer channel asymmetry.
  5. Closed 14.0 m NE springhead grotto pocket upstream of X = +585.0 m.
  6. C1 quadratic poly_smin (k_smin = 22.0 m) value and first-derivative continuity (< 1e-5 jump across |d_p - d_s| == k)
     and smooth flared Natural Pool confluence SDF.
"""

from __future__ import annotations

import json
import math
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from terrain_spline import (  # noqa: E402
    BANK_SAMPLES_PER_SEG,
    classify_bank_curvature_frames,
    DEFAULT_KS_MIN_M,
    catmull_rom_samples,
    compute_sinuosity_index,
    evaluate_perturbed_channel,
    evaluate_pool_confluence_sdf,
    pchip_monotone_z,
    poly_smin,
    poly_smin_with_blend,
    pool_norm_radius,
    shoreline_width_modulation,
    springhead_pocket_norm_radius,
)


class TestTerrainSpline(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.vars_path = REPO_ROOT / "ArtSource" / "Terrain" / "HomeValley.vars.json"
        cls.vars_bytes = cls.vars_path.read_bytes()
        cls.vars_cfg = json.loads(cls.vars_bytes.decode("utf-8"))
        cls.waypoints = cls.vars_cfg["streamWaypointsMeters"]
        cls.pool_cfg = cls.vars_cfg["naturalPoolMeters"]

    def test_vars_json_schema_size_and_18_waypoints(self) -> None:
        self.assertEqual(self.vars_cfg.get("schemaVersion"), 1)
        self.assertLessEqual(len(self.vars_bytes), 65536)
        self.assertEqual(len(self.waypoints), 18)
        self.assertEqual(self.waypoints[0], [585.0, 475.0, 141.0, 3.2])
        self.assertEqual(self.waypoints[-1], [-1260.0, 535.0, 0.8, 24.0])
        # Strictly descending waypoint X and Z
        for i in range(len(self.waypoints) - 1):
            self.assertGreater(self.waypoints[i][0], self.waypoints[i + 1][0])
            self.assertGreaterEqual(self.waypoints[i][2], self.waypoints[i + 1][2])

    def test_bank_frames_all_stations_and_meander_apices(self) -> None:
        samples = evaluate_perturbed_channel(self.waypoints, BANK_SAMPLES_PER_SEG, self.pool_cfg)
        frames = classify_bank_curvature_frames(samples)
        self.assertEqual(len(frames), len(samples))
        self.assertEqual({f['cut_side'] for f in frames}, {-1, 0, 1})
        for s, f in zip(samples, frames):
            self.assertNotIn('cut_side', s)
            self.assertEqual((s['rx'], s['ry']), (-s['ty'], s['tx']))
            cut = f['cut_side']
            if abs(s['kappa']) < 0.0045:
                self.assertEqual((cut, f['point_bar_side'], f['shelf_profile_m']), (0, 0, ()))
                continue
            # Remove independent shoreline noise before comparing the curvature-only width gains.
            gains = [s['w_' + side] / s['base_half_w'] - 1 - s['delta_w_' + side]
                     for side in ('left', 'right')]
            self.assertEqual(cut, -1 if s['kappa'] > 0 else 1)
            self.assertEqual({cut, f['point_bar_side']}, {-1, 1})
            self.assertAlmostEqual(gains[int(cut > 0)], 0.0)
            self.assertAlmostEqual(gains[int(cut < 0)], 0.16 * abs(s['kappa_norm']))
            width = f['shelf_width_m']
            self.assertTrue(2.5 <= width <= 6.5)
            self.assertEqual(f['shelf_profile_m'], ((0, 0.18), (width, 0.55)))
            self.assertTrue(0 < f['outer_slope_deg'] < 90)

    def test_bank_threshold_inclusive(self) -> None:
        seed = evaluate_perturbed_channel(self.waypoints)[0]
        samples = [dict(seed, kappa=k) for k in (-0.0045, -0.004499, 0, 0.004499, 0.0045)]
        self.assertEqual([f['cut_side'] for f in classify_bank_curvature_frames(samples)], [1, 0, 0, 0, -1])
        self.assertFalse(any(f['cut_side'] for f in classify_bank_curvature_frames(samples, 0.005)))

    def test_sinuosity_index_full_and_upper_to_pool(self) -> None:
        dense = catmull_rom_samples(self.waypoints, samples_per_seg=24, pool_cfg=self.pool_cfg)
        si_full = compute_sinuosity_index(dense)
        si_upper_pool = compute_sinuosity_index(dense, x_min=-340.0, x_max=585.0)
        si_wp_full = compute_sinuosity_index(self.waypoints)
        si_wp_upper = compute_sinuosity_index(self.waypoints, x_min=-340.0, x_max=585.0)

        self.assertGreaterEqual(si_full, 1.18, f"Full-valley Catmull-Rom SI={si_full:.4f} < 1.18")
        self.assertGreaterEqual(si_upper_pool, 1.18, f"Upper-to-pool Catmull-Rom SI={si_upper_pool:.4f} < 1.18")
        self.assertGreaterEqual(si_wp_full, 1.18, f"Full-valley waypoint SI={si_wp_full:.4f} < 1.18")
        self.assertGreaterEqual(si_wp_upper, 1.18, f"Upper-to-pool waypoint SI={si_wp_upper:.4f} < 1.18")

    def test_pchip_monotone_z_strictly_nonincreasing_and_no_overshoot(self) -> None:
        # Synthetic steep drop into flat plateau (where Catmull-Rom overshoots below plateau!)
        s_knots = [0.0, 50.0, 100.0, 160.0, 240.0, 320.0]
        z_knots = [40.0, 15.0, 4.04, 4.00, 4.00, 3.05]
        s_query = [i * 0.5 for i in range(641)]
        z_vals = pchip_monotone_z(s_knots, z_knots, s_query)

        for i in range(len(z_vals) - 1):
            self.assertLessEqual(
                z_vals[i + 1],
                z_vals[i] + 1e-12,
                f"PCHIP uphill reversal at idx={i}: z[{i}]={z_vals[i]} -> z[{i+1}]={z_vals[i+1]}",
            )
        # Exact knot interpolation and exact flat segment on [160, 240]
        for sk, zk in zip(s_knots, z_knots):
            qv = pchip_monotone_z(s_knots, z_knots, [sk])[0]
            self.assertAlmostEqual(qv, zk, places=9)
        for s_flat in (165.0, 190.0, 215.0, 235.0):
            qv = pchip_monotone_z(s_knots, z_knots, [s_flat])[0]
            self.assertAlmostEqual(qv, 4.00, places=9)

    def test_channel_pchip_monotonicity_and_exact_4m_pool_leveling(self) -> None:
        dense = catmull_rom_samples(self.waypoints, samples_per_seg=28, pool_cfg=self.pool_cfg)
        uphill_count = 0
        pool_samples_checked = 0
        for i in range(len(dense) - 1):
            if dense[i + 1][2] > dense[i][2] + 1e-12:
                uphill_count += 1
        self.assertEqual(uphill_count, 0, f"Found {uphill_count} uphill dZ > 0 segments along fluvial spline.")

        for wx, wy, wz, _hw in dense:
            pr = pool_norm_radius(wx, wy, self.pool_cfg)
            if pr <= 1.25:
                pool_samples_checked += 1
                self.assertAlmostEqual(
                    wz,
                    4.000,
                    places=9,
                    msg=f"Natural Pool sample at ({wx:.1f}, {wy:.1f}) r={pr:.3f} not leveled to exact 4.000 m (got {wz}).",
                )
        self.assertGreater(pool_samples_checked, 10)

    def test_wet_waterline_perturbation_determinism_and_asymmetry(self) -> None:
        ch_a = evaluate_perturbed_channel(self.waypoints, samples_per_seg=24, pool_cfg=self.pool_cfg, seed=20260101)
        ch_b = evaluate_perturbed_channel(self.waypoints, samples_per_seg=24, pool_cfg=self.pool_cfg, seed=20260101)
        self.assertEqual(ch_a, ch_b)

        # Verify ±18%-28% wet half-width modulation span at d_norm = 1.0
        dw_vals = [shoreline_width_modulation(sample["s"], seed=20260101) for sample in ch_a]
        min_dw = min(dw_vals)
        max_dw = max(dw_vals)
        self.assertLessEqual(min_dw, -0.18, f"Expected negative modulation <= -0.18, got {min_dw:.4f}")
        self.assertGreaterEqual(max_dw, 0.18, f"Expected positive modulation >= +0.18, got {max_dw:.4f}")
        self.assertGreaterEqual(min_dw, -0.285, f"Modulation below -0.285: {min_dw:.4f}")
        self.assertLessEqual(max_dw, 0.285, f"Modulation above +0.285: {max_dw:.4f}")

        # Verify curvature-driven inner vs outer bank asymmetry exists across S-bends
        kappas = [sample["kappa_norm"] for sample in ch_a]
        self.assertGreater(max(kappas), 0.35, "Expected strong positive S-bend curvature (R-inner)")
        self.assertLess(min(kappas), -0.35, "Expected strong negative S-bend curvature (L-inner)")

        # Check exact spec formula on every sample
        for s in ch_a:
            w_base = s["base_half_w"]
            kn = s["kappa_norm"]
            expected_wl = w_base * (1.0 + s["delta_w_left"] + 0.16 * max(0.0, -kn))
            expected_wr = w_base * (1.0 + s["delta_w_right"] + 0.16 * max(0.0, kn))
            self.assertAlmostEqual(s["w_left"], expected_wl, places=10)
            self.assertAlmostEqual(s["w_right"], expected_wr, places=10)
            self.assertGreater(s["w_left"], 0.5 * w_base)
            self.assertGreater(s["w_right"], 0.5 * w_base)

    def test_poly_smin_c1_value_and_first_derivative_continuity(self) -> None:
        k = DEFAULT_KS_MIN_M
        self.assertAlmostEqual(k, 22.0, places=9)

        # Verify exact value & first-derivative continuity across both boundary seams |d_p - d_s| == k
        eps = 1e-6
        d_s = 10.0
        for seam_u in (-k, +k):
            d_p = d_s + seam_u
            f_minus = poly_smin(d_p - eps, d_s, k)
            f_at = poly_smin(d_p, d_s, k)
            f_plus = poly_smin(d_p + eps, d_s, k)

            # Value continuity
            self.assertLess(abs(f_at - f_minus), 1e-5)
            self.assertLess(abs(f_plus - f_at), 1e-5)

            # First-derivative continuity w.r.t. d_p across seam (< 1e-5 jump)
            deriv_left = (f_at - f_minus) / eps
            deriv_right = (f_plus - f_at) / eps
            self.assertLess(
                abs(deriv_right - deriv_left),
                1e-5,
                f"C1 derivative jump w.r.t. d_p at u={seam_u}: left={deriv_left:.8f}, right={deriv_right:.8f}",
            )

            # First-derivative continuity w.r.t. d_s across seam (< 1e-5 jump)
            fs_minus = poly_smin(d_p, d_s - eps, k)
            fs_plus = poly_smin(d_p, d_s + eps, k)
            ds_left = (f_at - fs_minus) / eps
            ds_right = (fs_plus - f_at) / eps
            self.assertLess(
                abs(ds_right - ds_left),
                1e-5,
                f"C1 derivative jump w.r.t. d_s at u={seam_u}: left={ds_left:.8f}, right={ds_right:.8f}",
            )

        # Verify symmetric smoothing at d_p == d_s == 0: flared by -k/4 = -5.5 m
        val_zero, h_zero = poly_smin_with_blend(0.0, 0.0, k)
        self.assertAlmostEqual(h_zero, 0.5, places=12)
        self.assertAlmostEqual(val_zero, -0.25 * k, places=12)
        # Verify exact reduction to min outside |d_p - d_s| >= k
        self.assertAlmostEqual(poly_smin(-30.0, 5.0, k), -30.0, places=12)
        self.assertAlmostEqual(poly_smin(30.0, 5.0, k), 5.0, places=12)

    def test_springhead_pocket_and_pool_confluence_sdf(self) -> None:
        # Upstream springhead pocket closes cleanly inside X <= 599 m and is dry past X = 602 m
        self.assertAlmostEqual(springhead_pocket_norm_radius(585.0, 475.0, 585.0, 475.0, 3.2), 0.0, places=9)
        self.assertAlmostEqual(springhead_pocket_norm_radius(596.0, 475.0, 585.0, 475.0, 3.2), 1.0, places=9)
        self.assertGreater(springhead_pocket_norm_radius(602.0, 475.0, 585.0, 475.0, 3.2), 1.5)

        ch = evaluate_perturbed_channel(self.waypoints, samples_per_seg=18, pool_cfg=self.pool_cfg, seed=20260101)
        # Inside Natural Pool center: deeply wet, exact 4.000 m water Z
        pool_center = evaluate_pool_confluence_sdf(-340.0, 210.0, ch, self.pool_cfg, k_smin=22.0)
        self.assertLess(pool_center["d_water"], -50.0)
        self.assertAlmostEqual(pool_center["water_z"], 4.000, places=9)

        # Far upstream of NE springhead (X = 615 m): strictly dry
        upstream_dry = evaluate_pool_confluence_sdf(615.0, 475.0, ch, self.pool_cfg, k_smin=22.0)
        self.assertGreater(upstream_dry["d_water"], 10.0)


if __name__ == "__main__":
    unittest.main()
