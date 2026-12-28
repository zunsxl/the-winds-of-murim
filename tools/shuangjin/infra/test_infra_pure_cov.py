"""Self-contained offline coverage tests for tools/shuangjin/infra & dressing pure modules.

Covers infra/forks.py, infra/stone.py, infra/turn.py, and dressing/night.py
using synthetic geometry and mocked city/survey fixtures. Zero LFS reads and
zero writes into the repository checkout.
"""
from __future__ import annotations

import math
import random
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.shuangjin.common.meshkit import Mesh  # noqa: E402
from tools.shuangjin.dressing import night  # noqa: E402
from tools.shuangjin.infra import forks, stone, turn  # noqa: E402


class TestStoneNoiseAndOutlines(unittest.TestCase):
    def test_noise_fbm_and_smooth(self) -> None:
        pts3 = np.array([[0.1, 0.2, 0.3], [0.11, 0.2, 0.3], [4.7, -2.1, 1.5]], float)
        n3 = stone.noise(pts3, freq=1.5, seed=7)
        self.assertEqual(n3.shape, (3,))
        self.assertTrue(np.all((n3 >= -1.0) & (n3 <= 1.0)))
        self.assertLess(abs(float(n3[0] - n3[1])), 0.1)
        np.testing.assert_array_equal(n3, stone.noise(pts3, freq=1.5, seed=7))

        pts2 = np.array([[0.5, 1.2], [2.4, -0.8]], float)
        n2 = stone.noise(pts2, freq=2.0, seed=3)
        self.assertEqual(n2.shape, (2,))
        # 2D noise must match 3D noise at z=0 and integer lattice points must equal _hash() exactly
        np.testing.assert_allclose(n2, stone.noise(np.column_stack([pts2, np.zeros(2)]), freq=2.0, seed=3), atol=1e-12)
        lat = np.array([[2.0, -3.0, 5.0], [0.0, 1.0, 0.0]], float)
        np.testing.assert_allclose(
            stone.noise(lat, freq=1.0, seed=11),
            [stone._hash(2, -3, 5, 11), stone._hash(0, 1, 0, 11)],
            atol=1e-12,
        )

        # fbm equals exact octave-weighted sum normalized by 1.75
        f2 = stone.fbm(pts2, freq=1.0, seed=3, octaves=3)
        expected_fbm = (
            stone.noise(pts2, 1.0, 3) + 0.5 * stone.noise(pts2, 2.0, 20) + 0.25 * stone.noise(pts2, 4.0, 37)
        ) / 1.75
        np.testing.assert_allclose(f2, expected_fbm, atol=1e-12)

        # smoothstep exact cubic values at quarter points and outside clamps
        np.testing.assert_allclose(
            stone.smooth(2.0, 6.0, [0.0, 2.0, 3.0, 4.0, 5.0, 6.0, 9.0]),
            [0.0, 0.0, 0.15625, 0.5, 0.84375, 1.0, 1.0],
            atol=1e-12,
        )

    def test_chipped_resample_and_soften(self) -> None:
        corners = np.array(
            [
                [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 0.6, 0.0], [0.0, 0.6, 0.0]],
                [[2.0, 0.0, 0.0], [2.2, 0.0, 0.0], [2.2, 0.5, 0.0], [2.0, 0.5, 0.0]],
            ],
            float,
        )
        rng = np.random.default_rng(42)
        out_wobble = stone.chipped(corners, rng, broken=0.5, wobble=0.01, sides=2)
        self.assertEqual(out_wobble.shape, (2, 16, 3))
        # All points remain strictly inside the original stone bounds (inward-only chip/wobble).
        self.assertTrue((out_wobble[0, :, 0] >= -1e-9).all() and (out_wobble[0, :, 0] <= 1.0 + 1e-9).all())
        self.assertTrue((out_wobble[0, :, 1] >= -1e-9).all() and (out_wobble[0, :, 1] <= 0.6 + 1e-9).all())
        # Wobble pulls mid-edge points strictly inward toward the stone centroid on edge 0 (y > 0)
        self.assertGreater(float(out_wobble[0, 1, 1]), 0.0)

        # Deterministic chip distance: exact 0.1 on 1.0 m edge, clamped to 0.3 * 0.2 = 0.06 on 0.2 m edge
        out_plain = stone.chipped(corners, np.random.default_rng(1), chip=(0.1, 0.1), broken=0.0, wobble=0.0, sides=1)
        self.assertEqual(out_plain.shape, (2, 12, 3))
        np.testing.assert_allclose(out_plain[0, 0], [0.1, 0.0, 0.0], atol=1e-9)
        np.testing.assert_allclose(out_plain[0, 2], [0.9, 0.0, 0.0], atol=1e-9)
        np.testing.assert_allclose(out_plain[1, 0], [2.06, 0.0, 0.0], atol=1e-9)
        np.testing.assert_allclose(out_plain[1, 2], [2.14, 0.0, 0.0], atol=1e-9)

        # broken=1.0 applies big chip range instead of small chip range
        out_big = stone.chipped(corners[:1], np.random.default_rng(1), chip=(0.01, 0.01), broken=1.0, big=(0.2, 0.2), wobble=0.0, sides=1)
        np.testing.assert_allclose(out_big[0, 0], [0.2, 0.0, 0.0], atol=1e-9)

        square = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 1.0, 0.0], [0.0, 1.0, 0.0]], float)
        resampled = stone.resample(square, 8)
        expected_res = np.array([
            [0.0, 0.0, 0.0], [0.5, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 0.5, 0.0],
            [1.0, 1.0, 0.0], [0.5, 1.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.5, 0.0],
        ])
        np.testing.assert_allclose(resampled, expected_res, atol=1e-9)

        rect = np.array([[[0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [2.0, 1.0, 0.0], [0.0, 1.0, 0.0]]], float)
        soft = stone.soften(rect, amount=0.4)[0]
        # Vertex 0: 0.6*(0,0) + 0.2*((0,1)+(2,0)) = (0.4, 0.2)
        np.testing.assert_allclose(soft[0], [0.4, 0.2, 0.0], atol=1e-9)
        np.testing.assert_allclose(soft[2], [1.6, 0.8, 0.0], atol=1e-9)


class TestStoneGeometryAndCoursing(unittest.TestCase):
    def test_clip_area_and_shrink(self) -> None:
        sq = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]], float)
        self.assertAlmostEqual(stone.area(sq), 1.0)
        self.assertAlmostEqual(stone.area(sq[::-1]), -1.0)

        # Clip: all inside, all outside, partial 2D cut, partial 3D sloped cut.
        self.assertEqual(len(stone.clip(sq, [1.0, 0.0], 2.0)), 4)
        self.assertEqual(len(stone.clip(sq, [1.0, 0.0], -1.0)), 0)
        half = stone.clip(sq, [1.0, 0.0], 0.4)
        np.testing.assert_allclose(half, [[0.0, 0.0], [0.4, 0.0], [0.4, 1.0], [0.0, 1.0]], atol=1e-9)
        sq3 = np.column_stack([sq, sq[:, 0] * 4.0])  # sloped z = 4*x
        half3 = stone.clip(sq3, [1.0, 0.0], 0.5)
        self.assertEqual(half3.shape, (4, 3))
        np.testing.assert_allclose(half3, [[0.0, 0.0, 0.0], [0.5, 0.0, 2.0], [0.5, 1.0, 2.0], [0.0, 1.0, 0.0]], atol=1e-9)

        # Shrink normal (exact inset coordinates), duplicate zero-length edge, and over-shrunk to empty.
        inset = stone.shrink(sq, 0.1)
        np.testing.assert_allclose(inset, [[0.1, 0.1], [0.9, 0.1], [0.9, 0.9], [0.1, 0.9]], atol=1e-9)
        sq_dup = np.vstack([sq[:1], sq])
        self.assertAlmostEqual(stone.area(stone.shrink(sq_dup, 0.1)), 0.64, places=6)
        self.assertEqual(len(stone.shrink(sq, 0.6)), 0)

        # course_lines respects bounds and step interval [lo, hi]
        cl = stone.course_lines(1.0, 2.5, np.random.default_rng(3), lo=0.3, hi=0.4)
        self.assertEqual(cl[0], 1.0)
        self.assertGreaterEqual(cl[-1], 2.5 - 0.3 * 0.6)
        steps = np.diff(cl)
        self.assertTrue(((steps >= 0.3 - 1e-9) & (steps <= 0.4 + 1e-9)).all())

    def test_coursed_and_voronoi_cells(self) -> None:
        rng = np.random.default_rng(11)
        # Sloping head and foot exercise raking cuts, short tails, split courses, broken joints, and `inside` filter.
        foot = lambda u: 0.25 * u
        top = lambda u: 1.8 - 0.15 * u
        cells = stone.coursed(
            4.0,
            foot,
            top,
            rng,
            height=(0.28, 0.36),
            width=(0.45, 0.90),
            joint=0.012,
            split=0.35,
            z0=0.0,
            inside=lambda u, z: u < 2.0,
        )
        self.assertEqual(cells.ndim, 3)
        self.assertEqual(cells.shape[1:], (4, 2))
        self.assertGreater(len(cells), 5)
        for quad in cells:
            self.assertGreater(stone.area(quad), 0.0)
            self.assertLess(float(quad[:, 0].mean()), 2.01)
            # Joint gap keeps every cell inside [joint/2, length - joint/2] and within [foot, top]
            self.assertGreaterEqual(float(quad[:, 0].min()), 0.006 - 1e-9)
            self.assertLessEqual(float(quad[:, 0].max()), 4.0 - 0.006 + 1e-9)
            for u_v, z_v in quad:
                self.assertGreaterEqual(float(z_v), foot(float(u_v)) - 0.01)
                self.assertLessEqual(float(z_v), top(float(u_v)) + 0.01)

        # Steeply pinched wall exercises empty `ok` and narrow `u1 - u0 < 0.07`; ultra-thin wall exercises height < 0.05 skip.
        pinched = stone.coursed(1.0, lambda u: 0.9 * u, lambda u: 0.95 - 0.8 * u, rng, height=(0.26, 0.32), width=(0.45, 0.6))
        self.assertEqual(pinched.shape[1:], (4, 2))
        thin = stone.coursed(1.5, lambda u: 0.0, lambda u: 0.04, rng, height=(0.26, 0.32), width=(0.45, 0.6))
        self.assertEqual(len(thin), 0)

        polys_nomerge = stone.voronoi_cells(3.0, 2.0, 0.55, np.random.default_rng(5), aspect=1.4, jitter=0.3, merge=0.0)
        polys = stone.voronoi_cells(3.0, 2.0, 0.55, np.random.default_rng(5), aspect=1.4, jitter=0.3, merge=0.25)
        self.assertGreater(len(polys), 10)
        self.assertLess(len(polys), len(polys_nomerge))
        total_area = sum(stone.area(p) for p in polys)
        self.assertAlmostEqual(total_area, 6.0, delta=0.15)
        for poly in polys:
            self.assertGreaterEqual(len(poly), 3)
            self.assertGreater(stone.area(poly), 0.006)
            self.assertTrue((poly[:, 0] >= -1e-6).all() and (poly[:, 0] <= 3.0 + 1e-6).all())
            self.assertTrue((poly[:, 1] >= -1e-6).all() and (poly[:, 1] <= 2.0 + 1e-6).all())


class TestStoneBlocksTintAndSlabs(unittest.TestCase):
    def test_blocks_variants_and_tint(self) -> None:
        m = Mesh("SM_StoneTest")
        self.assertEqual(stone.blocks(m, np.zeros((0, 4, 3))), (0, 0))

        sq = np.array([[0.0, 0.0, 0.0], [0.8, 0.0, 0.0], [0.8, 0.5, 0.0], [0.0, 0.5, 0.0]], float)
        span1 = stone.blocks(
            m,
            sq,
            mat="Stone_Ashlar",
            profile=stone.ROUNDED,
            core=True,
            seed=np.int64(7),
            face=lambda pts, w: 0.01 * w,
            deform=lambda pts: pts + np.array([0.0, 0.0, 2.0]),
        )
        # 5 rings (skirt + 3 ROUNDED + core) * 4 + 1 centre = 21 verts
        self.assertEqual(span1, (0, 21))
        self.assertGreater(float(m.v[0][:, 2].mean()), 1.8)

        span2 = stone.blocks(
            m,
            np.stack([sq, sq + [1.0, 0.0, 0.0]]),
            normals=[0.0, 0.0, 1.0],
            along=[1.0, 0.0, 0.0],
            profile=stone.CRISP,
            core=False,
            seed=9,
        )
        # 2 stones * (3 rings * 4 + 1 centre) = 26 verts
        self.assertEqual(span2, (21, 47))
        self.assertEqual(len(m.faces), len(m.fuv))
        self.assertEqual(len(m.faces), len(m.fmat))

        # tint updates only vertices added at or after span2[0] and clamps to [0, 1].
        before_first = m.c[0].copy()
        stone.tint(m, span2[0], lambda pts, cols: np.where(pts[:, 0:1] > 1.0, cols + 2.0, cols - 2.0))
        np.testing.assert_array_equal(m.c[0], before_first)
        self.assertTrue((m.c[1] >= 0.0).all() and (m.c[1] <= 1.0).all())
        self.assertAlmostEqual(float(m.c[1].min()), 0.0, places=6)
        self.assertAlmostEqual(float(m.c[1].max()), 1.0, places=6)

        # Exact vertex, ring-height, inset-sign, normal-direction, face-weight, and colour checks on zero-noise block
        unit_sq = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 1.0, 0.0], [0.0, 1.0, 0.0]], float)
        inset_pts = stone._inset(unit_sq[None], np.array([[0.0, 0.0, 1.0]]), np.array([0.1]))[0]
        np.testing.assert_allclose(inset_pts, [[0.1, 0.1, 0.0], [0.9, 0.1, 0.0], [0.9, 0.9, 0.0], [0.1, 0.9, 0.0]], atol=1e-9)

        seen_w = []
        m_exact = Mesh("SM_BlockExact")
        stone.blocks(
            m_exact,
            unit_sq,
            depth=0.20,
            profile=stone.CRISP,
            dome=0.01,
            rough=0.0,
            color=(0.10, 0.10, 0.10, 0.0),
            vary=0.0,
            edge_wear=0.20,
            joint_grime=0.25,
            joint_moss=0.30,
            inner=0.45,
            core=True,
            face=lambda pts, w: (seen_w.append(w.copy()) or np.zeros(len(pts))),
        )
        v_ex = m_exact.v[0]
        c_ex = m_exact.c[0]
        # 4 rings (skirt, CRISP[0], CRISP[1], core) * 4 + 1 centre = 17 verts
        self.assertEqual(len(v_ex), 17)
        np.testing.assert_allclose(v_ex[0:4, 2], -0.20, atol=1e-9)            # skirt depth
        np.testing.assert_allclose(v_ex[4:8, 2], -0.016, atol=1e-9)           # CRISP[0] drop
        np.testing.assert_allclose(v_ex[8:12, 2], -0.001, atol=1e-9)          # CRISP[1] drop
        np.testing.assert_allclose(v_ex[8:12, :2], [[0.012, 0.012], [0.988, 0.012], [0.988, 0.988], [0.012, 0.988]], atol=1e-9)
        np.testing.assert_allclose(v_ex[12:16, 2], 0.01, atol=1e-9)           # core ring dome lift
        np.testing.assert_allclose(v_ex[12:16, :2], [[0.225, 0.225], [0.775, 0.225], [0.775, 0.775], [0.225, 0.775]], atol=1e-9)
        np.testing.assert_allclose(v_ex[16], [0.5, 0.5, 0.0115], atol=1e-9)   # centre = 1.15 * dome
        # Face weights: skirt=0, ring1=0.25, ring2=0.8, core=1.0, centre=1.0
        np.testing.assert_allclose(seen_w[0], [0, 0, 0, 0, 0.25, 0.25, 0.25, 0.25, 0.8, 0.8, 0.8, 0.8, 1, 1, 1, 1, 1], atol=1e-9)
        # Joint rings 0..1 get +grime (R) and +moss (B); ring 2 gets +edge_wear (G); centre stays base color
        np.testing.assert_allclose(c_ex[0:8, 0], 0.35, atol=1e-9)
        np.testing.assert_allclose(c_ex[0:8, 2], 0.40, atol=1e-9)
        self.assertTrue(((c_ex[8:12, 1] >= 0.22 - 1e-9) & (c_ex[8:12, 1] <= 0.38 + 1e-9)).all())
        np.testing.assert_allclose(c_ex[16], [0.10, 0.10, 0.10, 0.0], atol=1e-9)
        # Top cap triangles face +Z (outward)
        for tri in m_exact.faces[-4:]:
            nz = np.cross(v_ex[tri[1]] - v_ex[tri[0]], v_ex[tri[2]] - v_ex[tri[0]])[2]
            self.assertGreater(float(nz), 0.0)
        # Reversed CW outline flips auto-normal to -Z (centre drops to -0.0115)
        m_cw = Mesh("SM_BlockCW")
        stone.blocks(m_cw, unit_sq[::-1], depth=0.20, profile=stone.CRISP, dome=0.01, rough=0.0, core=True)
        self.assertAlmostEqual(float(m_cw.v[0][16, 2]), -0.0115, places=6)

    def test_slabs_variants(self) -> None:
        m = Mesh("SM_SlabTest")
        self.assertEqual(stone.slabs(m, np.zeros((0, 4, 3))), (0, 0))

        quads = np.array(
            [
                [[0.0, 0.0, 0.0], [1.2, 0.0, 0.0], [1.2, 0.6, 0.0], [0.0, 0.6, 0.0]],  # lu > lv
                [[2.0, 0.0, 0.0], [2.5, 0.0, 0.0], [2.5, 1.1, 0.0], [2.0, 1.1, 0.0]],  # lv > lu
            ],
            float,
        )
        span_closed = stone.slabs(
            m,
            quads,
            mat="Stone_Paver",
            grid=(2, 2),
            arris=(0.008, 0.022),
            drop=(0.011, 0.0015),
            broken=0.5,
            face=lambda pts: np.full(len(pts), 0.005),
            deform=lambda pts: pts + [0.0, 0.0, 1.0],
            closed=True,
        )
        self.assertGreater(span_closed[1], 0)
        self.assertAlmostEqual(float(m.v[0][:, 2].max()), 1.01, delta=0.03)
        faces_with_closed = len(m.faces)

        m_single = Mesh("SM_SlabSingle")
        stone.slabs(m_single, quads[:1], arris=(0.01,), drop=(0.01,), closed=False)
        self.assertGreater(faces_with_closed, len(m_single.faces) * 2)
        self.assertEqual(len(m.faces), len(m.fuv))

        # Exact slab height deltas, skirt depth, closed underside winding (-Z), chip pull-in, and UV long-axis orientation
        m_ex = Mesh("SM_SlabExact")
        slab_q = np.array([[[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 0.6, 0.0], [0.0, 0.6, 0.0]]], float)
        stone.slabs(
            m_ex, slab_q, depth=0.15, grid=(1, 1), arris=(0.01, 0.03), drop=(0.02, 0.002),
            chip=(0.0, 0.0), broken=0.0, wobble=0.0, rough=0.0, dome=0.01, closed=True,
        )
        v_s = m_ex.v[0]
        # nu = 7, nv = 7 -> 49 top + 24 skirt = 73 verts
        self.assertEqual(len(v_s), 73)
        self.assertAlmostEqual(float(v_s[0, 2]), -0.02, places=6)              # outer rim drops by -drop[0]
        self.assertAlmostEqual(float(v_s[1 * 7 + 1, 2]), -0.005 + 0.01 * (0.01 / 0.2), places=6)  # arris[0] drop + linear dome ramp
        self.assertAlmostEqual(float(v_s[3 * 7 + 3, 2]), 0.01, places=6)       # interior dome = +0.01
        self.assertAlmostEqual(float(v_s[49, 2]), -0.17, places=6)             # skirt = rim - depth (0.15)
        # Underside face has negative signed XY area (CW seen from +Z -> normal points -Z)
        under_face = m_ex.faces[-1]
        under_pts = v_s[list(under_face)]
        self.assertLess(stone.area(under_pts[:, :2]), -0.5)

        # Single-arris + broken=1.0 corner chip pulls corner inward by 0.72*cut and drops by min(cut, 0.05)*0.25
        m_chip = Mesh("SM_SlabChip")
        stone.slabs(
            m_chip, slab_q, depth=0.10, grid=(1, 1), arris=(0.01,), drop=(0.02,),
            chip=(0.0, 0.0), broken=1.0, big=(0.10, 0.10), wobble=0.0, rough=0.0, dome=0.0, closed=False,
        )
        vc0 = m_chip.v[0][0]
        self.assertGreater(float(vc0[0]), 0.04)  # pulled inward along +x toward (0.5, 0.3)
        self.assertGreater(float(vc0[1]), 0.02)  # pulled inward along +y toward (0.5, 0.3)
        self.assertAlmostEqual(float(vc0[2]), -0.02 - 0.05 * 0.25, places=6)


class TestForks(unittest.TestCase):
    def test_worth_part_rows_and_fill(self) -> None:
        big = np.array([[0.0, 0.0], [0.5, 0.0], [0.5, 0.5], [0.0, 0.5]])
        tiny = np.array([[0.0, 0.0], [0.1, 0.0], [0.1, 0.1], [0.0, 0.1]])
        sliver = np.array([[0.0, 0.0], [2.0, 0.0], [2.0, 0.05], [0.0, 0.05]])
        collapsed = np.array([[0.0, 0.0], [0.005, 0.0], [0.005, 0.005]])
        self.assertTrue(forks.worth(big))
        self.assertFalse(forks.worth(tiny))
        self.assertFalse(forks.worth(sliver))
        self.assertFalse(forks.worth(collapsed))

        wall_open = {
            "name": "W-Open",
            "line": np.array([[10.0, 10.0], [14.0, 10.0]], float),
            "top": np.array([10.5, 10.2]),
            "foot": np.array([9.5, 9.8]),
            "bed": np.empty((0, 2)),
        }
        wall_bed = {
            "name": "W-Bed",
            "line": np.array([[30.0, 10.0], [32.0, 10.0], [34.0, 10.5]], float),
            "top": np.array([11.0, 10.8, 10.6]),
            "foot": np.array([10.0, 10.1, 10.2]),
            "bed": np.array([[29.0, 10.0], [31.0, 10.2], [29.0, 11.2]], float),
        }

        def make_cell(x0, x1, y0, y1):
            q = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], float)
            return (q, "lantern", "slab", 0.0, np.array([1.0, 0.0]), None, False)

        # Cells: far away (bbox skip), near bbox but outside segment, straddling middle, straddling start end-cap, narrow sliver inside strip.
        far = make_cell(80.0, 81.0, 80.0, 81.0)
        beside = make_cell(11.0, 12.0, 10.5, 11.2)
        across = make_cell(11.5, 12.5, 9.3, 10.7)
        end_cap = make_cell(9.4, 10.6, 9.5, 10.5)
        swallowed = make_cell(11.0, 12.0, 9.95, 10.05)

        def fake_zone(e, s):
            e_arr, s_arr = np.asarray(e, float), np.asarray(s, float)
            return np.where(e_arr < 11.5, 3, np.where(e_arr < 13.0, 1, np.where(s_arr > 10.0, 6, 4)))

        with (
            mock.patch.object(forks, "walls", return_value=[wall_open, wall_bed]),
            mock.patch.object(forks.ground, "load", return_value=object()),
            mock.patch.object(forks.ground, "zone", side_effect=fake_zone),
            mock.patch.object(forks.ground, "height", side_effect=lambda e, s: np.full(np.shape(e), 10.0)),
            mock.patch.object(forks, "cobbled", side_effect=lambda g, e, s, h: np.asarray(h, float) + 0.1),
        ):
            parted = forks.part([far, beside, across, end_cap, swallowed])
            self.assertIs(parted[0], far)
            self.assertIs(parted[1], beside)
            # `across` splits into 2 pieces, `end_cap` splits into 2 sides + 1 end-cap behind x=10, `swallowed` -> 0.
            cut_pieces = [c for c in parted[2:] if c[6] is True]
            self.assertEqual(len(cut_pieces), 5)

            built_rows = forks.rows()
            self.assertEqual([name for name, _ in built_rows], ["W-Open", "W-Bed"])
            # For east-running W-Open, normal is (0, -1), so s shifts by -0.10.
            self.assertEqual(built_rows[0][1][0], [10.0, 9.9, 10.5, 9.5])

            mesh = Mesh("SM_ForkGravel")
            forks.fill(mesh)
            self.assertEqual(mesh.slots, ["Gravel"])
            self.assertGreater(len(mesh.faces), 40)
            self.assertEqual(len(mesh.faces), len(mesh.fuv))


class TestTurn(unittest.TestCase):
    def test_region_courses_lay_and_relay(self) -> None:
        # Inside walk arms, inside apron, and outside inner corner / outer bounds.
        e = np.array([274.0, 276.5, 272.2, 277.0, 270.0, 274.0])
        s = np.array([265.0, 259.0, 256.8, 265.0, 260.0, 271.5])
        self.assertEqual(turn.region(e, s).tolist(), [True, True, True, False, False, False])

        layout = turn.courses()
        self.assertEqual(set(layout), {"floor", "border", "tread"})
        self.assertTrue(all(len(v) > 5 for v in layout.values()))
        for quads in layout.values():
            for q in quads:
                self.assertEqual(q.shape, (4, 2))
                self.assertGreater(stone.area(q), 0.0)

        # Unrelated tile is ignored by relay.
        other = Mesh("SM_Paving_01_01")
        other.box((0, 0, 0), (1, 1, 0.1), "Stone_Paver")
        before_count = other.count
        turn.relay(other)
        self.assertEqual(other.count, before_count)

        # Valid target tile: keep gravel & outside stone, replace inside stone with new turn courses.
        tile = Mesh(turn.TILE)
        tile.box((275.0 - 225.0, 275.0 - 265.0, 9.9), (10.0, 20.0, 0.05), "Gravel")
        tile.box((279.0 - 225.0, 275.0 - 265.0, 9.95), (0.8, 0.8, 0.1), "Stone_Paver")
        tile.box((274.0 - 225.0, 275.0 - 265.0, 9.95), (0.8, 0.8, 0.1), "Stone_Paver")
        turn.relay(tile)
        self.assertIn("Stone_Step", tile.slots)
        self.assertIn("Stone_Paver", tile.slots)
        self.assertIn("Gravel", tile.slots)
        verts = np.vstack(tile.v)
        # Outside stone around x=54 (E=279) survived; new turn stones sit around z=10.
        self.assertTrue((verts[:, 0] > 53.5).any())
        self.assertAlmostEqual(float(verts[:, 2].max()), turn.LEVEL, delta=0.03)

        # Stray stone crossing the gallery edge (E=277.72) raises ValueError.
        bad = Mesh(turn.TILE)
        bad.box((275.0 - 225.0, 275.0 - 260.0, 9.9), (10.0, 10.0, 0.05), "Gravel")
        bad.box((277.72 - 225.0, 275.0 - 259.0, 10.0), (1.2, 0.8, 0.1), "Stone_Paver")
        with self.assertRaisesRegex(ValueError, "Paving joints moved at the gallery turn"):
            turn.relay(bad)


class TestNight(unittest.TestCase):
    def tearDown(self) -> None:
        night.plan.cache_clear()

    def test_tables_and_plan_rules_determinism(self) -> None:
        self.assertEqual(set(night.HOME), {"D1", "D2", "D3", "D4", "D5", "D6"})
        self.assertTrue(set(night.OPEN).isdisjoint(set(night.SHUT)))
        self.assertGreater(len(night.HUNG), 100)
        self.assertEqual(len(night.OUT), 4)

        # Find a deterministic D4 lot id with 0.45 <= r < 0.70 so it is home (p=0.70) and gets a Small lantern (score >= 2.4).
        small_id = next(f"D4-{i:02d}" for i in range(60, 200) if 0.45 <= random.Random(f"D4-{i:02d}:night").random() < 0.70)
        # Find an EARLY lot id with high r (> 0.60) so it stays dark (p = 0.45 - 0.35 = 0.10).
        dark_id = next(f"D1-{i:02d}" for i in range(60, 200) if random.Random(f"D1-{i:02d}:night").random() > 0.60)
        # Find an OPEN shop lot id with high r (> 0.80) so it is occupied via OPEN union only, without a street lamp.
        open_id = next(f"D3-{i:02d}" for i in range(60, 200) if random.Random(f"D3-{i:02d}:night").random() > 0.80)

        synthetic_city = {
            "lots": [
                {"id": "D4-01", "family": "landmark", "use": "Teahouse", "te": 0.0, "ts": 0.0},
                {"id": "D1-03", "family": "house", "use": "Customs", "te": 40.0, "ts": 0.0},          # DUTY -> Medium
                {"id": "D6-18", "family": "house", "use": "House", "te": 80.0, "ts": 0.0},            # RED -> Red_Pair
                {"id": "D4-10", "family": "house", "use": "Guest house", "te": 120.0, "ts": 0.0},     # SHADOW + LATE -> Large
                {"id": "D2-06", "family": "house", "use": "House", "te": 125.0, "ts": 0.0},           # within GAP of D4-10 -> unlit
                {"id": small_id, "family": "house", "use": "House", "te": 160.0, "ts": 0.0},          # score >= 2.4 -> Small
                {"id": dark_id, "family": "house", "use": "Registry", "te": 200.0, "ts": 0.0},        # EARLY -> dark
                {"id": open_id, "family": "house", "use": "Tea shop", "te": 240.0, "ts": 0.0},        # OPEN -> occupied, no street lamp
                {"id": "D4-07", "family": "house", "use": "House", "te": 5.0, "ts": 0.0},             # within GAP of landmark D4-01 -> unlit
            ]
        }

        night.plan.cache_clear()
        with mock.patch.object(night.frame, "load_city", return_value=synthetic_city) as loader:
            home, lit = night.plan()
            home_cached, lit_cached = night.plan()
            self.assertEqual(loader.call_count, 1)
        self.assertEqual((home, lit), (home_cached, lit_cached))

        self.assertIn("D4-01", home)
        self.assertNotIn("D4-01", lit)
        self.assertIn(open_id, home)
        self.assertNotIn(open_id, lit)
        self.assertNotIn(dark_id, home)
        self.assertNotIn(dark_id, lit)

        self.assertEqual(lit["D1-03"], "Medium")
        self.assertEqual(lit["D6-18"], "Red_Pair")
        self.assertEqual(lit["D4-10"], "Large")
        self.assertEqual(lit[small_id], "Small")
        self.assertNotIn("D2-06", lit)
        self.assertNotIn("D4-07", lit)

        # Pairwise distance across all lit thresholds and landmark anchors exceeds GAP.
        coords = {q["id"]: (q["te"], q["ts"]) for q in synthetic_city["lots"]}
        anchors = [coords["D4-01"]] + [coords[lid] for lid in lit]
        for i, a in enumerate(anchors):
            for b in anchors[i + 1:]:
                self.assertGreater(math.dist(a, b), night.GAP)


if __name__ == "__main__":
    unittest.main()
