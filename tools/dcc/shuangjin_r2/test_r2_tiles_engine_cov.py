"""Self-contained pure-Python unit tests for tiles and engine pure modules.

Covers 9 pure-Python modules under tools/dcc/shuangjin_r2/ with 100% synthetic
TemporaryDirectory fixtures (zero Git LFS or repo binary reads):
- tiles.py
- tiles_cards.py
- tiles_drape.py
- tiles_sheet.py
- tiles_silk.py
- engine/boards.py
- engine/guest.py
- engine/maps.py
- engine/pairs.py
"""
from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import numpy as np
from PIL import Image

R2_DIR = Path(__file__).resolve().parent
ENGINE_DIR = R2_DIR / 'engine'
for _folder in (str(R2_DIR), str(ENGINE_DIR)):
    if _folder not in sys.path:
        sys.path.insert(0, _folder)

import boards  # noqa: E402
import cameras  # noqa: E402
import core  # noqa: E402
import guest  # noqa: E402
import maps  # noqa: E402
import pairs  # noqa: E402
import tiles  # noqa: E402
import tiles_cards  # noqa: E402
import tiles_drape  # noqa: E402
import tiles_sheet  # noqa: E402
import tiles_silk  # noqa: E402


def _SyncPool(*_args, **_kwargs):
    """In-process ProcessPoolExecutor stand-in for deterministic fast CLI tests."""
    return contextlib.nullcontext(SimpleNamespace(map=lambda fn, iterable: list(map(fn, iterable))))


def _save_rgb(path: Path, color: tuple[int, int, int], size: tuple[int, int] = (48, 48)) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new('RGB', size, color).save(path, compress_level=0)
    return path


def _make_marks(height_cm: float = 170.0, nose_dx: float = 0.0) -> dict:
    return {
        'height_cm': height_cm,
        'nose': [nose_dx, 12.0, height_cm - 12.0],
        'joints': {'head': [0.0, 0.0, height_cm - 14.0]},
    }


def _srgb_to_linear_ref(arr: np.ndarray) -> np.ndarray:
    return np.where(arr > 0.04045, ((np.clip(arr, 0.0, 1.0) + 0.055) / 1.055) ** 2.4, arr / 12.92)


class TestTilesAndMaterialPipeline(unittest.TestCase):
    """Covers tiles.py, tiles_silk.py, tiles_drape.py, tiles_cards.py, and tiles_sheet.py."""

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.tmp_dir = Path(cls._tmp.name)
        cls.maps_dir = cls.tmp_dir / 'maps'
        cls.tile_size = 80
        buf = io.StringIO()
        with (
            mock.patch.object(core, 'MAPS', cls.maps_dir),
            mock.patch.object(tiles, 'ProcessPoolExecutor', _SyncPool),
            mock.patch.object(sys, 'argv', ['tiles.py', '--size', str(cls.tile_size), '--workers', '2']),
            contextlib.redirect_stdout(buf),
        ):
            tiles.main()
        cls.cli_output = buf.getvalue()
        cls.table = json.loads((cls.maps_dir / 'tiles.json').read_text(encoding='utf-8'))

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def test_field_axes_periodicity_and_determinism(self) -> None:
        f1 = tiles.Field('Hemp', 32, 0.160)
        f2 = tiles.Field('Hemp', 32, 0.160)
        f3 = tiles.Field('Linen', 32, 0.160)

        # x runs right [0..1] and y runs up [1..0].
        self.assertTrue(np.all(np.diff(f1.x[0]) > 0))
        self.assertTrue(np.all(np.diff(f1.y[:, 0]) < 0))
        self.assertAlmostEqual(float(f1.x[0, 0]), 0.5 / 32, places=6)
        self.assertAlmostEqual(float(f1.y[0, 0]), 1.0 - 0.5 / 32, places=6)

        n1 = f1.noise(4, octaves=2)
        n2 = f2.noise(4, octaves=2)
        n3 = f3.noise(4, octaves=2)
        np.testing.assert_array_equal(n1, n2)
        self.assertGreater(float(np.abs(n1 - n3).mean()), 0.1)
        self.assertEqual(n1.shape, (32, 32))

        # Periodic wrap continuity: opposite borders match much closer than center-to-border.
        seam_x = float(np.abs(n1[:, 0] - n1[:, -1]).mean())
        seam_y = float(np.abs(n1[0, :] - n1[-1, :]).mean())
        spread = float(n1.std())
        self.assertLess(seam_x, spread * 0.75)
        self.assertLess(seam_y, spread * 0.75)

        w = f1.white()
        blurred = f1.blur(w, 2.0)
        self.assertLess(float(blurred.std()), float(w.std()))
        self.assertEqual(f1.per(10, 0.5).shape, (10,))

        spots = f1.spots(12, 1.0, 2.0)
        self.assertEqual(spots.shape, (32, 32))
        self.assertLess(float(spots.min()), 1.0)
        self.assertGreater(float(spots.max()), 1.0)

    def test_smooth_normal_reed_weave_quiet_and_slubs(self) -> None:
        xs = np.array([-1.0, 0.0, 0.25, 0.5, 0.75, 1.0, 2.0])
        rising = tiles.smooth(0.0, 1.0, xs)
        self.assertAlmostEqual(float(rising[0]), 0.0)
        self.assertAlmostEqual(float(rising[3]), 0.5)
        self.assertAlmostEqual(float(rising[-1]), 1.0)
        self.assertTrue(np.all(np.diff(rising[1:-1]) > 0))
        falling = tiles.smooth(1.0, 0.0, xs)
        np.testing.assert_allclose(falling, 1.0 - rising, atol=1e-6)

        # Flat height yields exact (0, 0, +1) normals.
        flat_n = tiles.normal(np.zeros((16, 16), dtype='f'), 0.16)
        np.testing.assert_allclose(flat_n[..., :2], 0.0, atol=1e-6)
        np.testing.assert_allclose(flat_n[..., 2], 1.0, atol=1e-6)

        # Periodic sine in x and y checks OpenGL +Y tangent normal signs & unit length.
        f = tiles.Field('NormCheck', 32, 0.16)
        hx = np.sin(tiles.TAU * f.x).astype('f')
        nx = tiles.normal(hx, f.width)
        norms = np.linalg.norm(nx, axis=-1)
        np.testing.assert_allclose(norms, 1.0, atol=1e-5)
        self.assertTrue(np.all(nx[..., 2] > 0.0))
        # At x ~ 0 (col 0), dh/dx > 0 so normal.x < 0; at x ~ 0.5 (col 16), dh/dx < 0 so normal.x > 0.
        self.assertLess(float(nx[0, 0, 0]), -0.02)
        self.assertGreater(float(nx[0, 16, 0]), 0.02)
        np.testing.assert_allclose(nx[..., 1], 0.0, atol=1e-5)

        hy = np.sin(tiles.TAU * f.y).astype('f')
        ny = tiles.normal(hy, f.width)
        # y runs up: at y ~ 0 (bottom row -1), dh/dy > 0 so normal.y < 0; at y ~ 0.5 (row 16), normal.y > 0.
        self.assertLess(float(ny[-1, 0, 1]), -0.02)
        self.assertGreater(float(ny[16, 0, 1]), 0.02)

        # Reed monotonicity and endpoints.
        rd = tiles.reed(f, 24, 0.15)
        vals = rd(np.linspace(0.0, 1.0, 33))
        self.assertAlmostEqual(float(vals[0]), 0.0, places=4)
        self.assertAlmostEqual(float(vals[-1]), 24.0, places=4)
        self.assertTrue(np.all(np.diff(vals) > 0))

        # Weave with ply=0 vs ply>0 both produce valid relief and masks.
        h0, w0, s0, t0 = tiles.weave(tiles.Field('W', 32, 0.16), 24, 24, tiles.plain, 0.4, ply=0.0)
        h1, w1, _, _ = tiles.weave(tiles.Field('W', 32, 0.16), 24, 24, tiles.plain, 0.4, ply=0.1)
        self.assertEqual(h0.shape, (32, 32))
        self.assertTrue(w0.any() and (~w0).any())
        self.assertGreater(float(np.abs(h1 - h0).mean()), 1e-4)
        self.assertGreaterEqual(float(s0.min()), 0.0)
        self.assertLessEqual(float(s0.max()), 1.0)
        self.assertGreater(float(t0.std()), 0.0)

        # quiet() attenuates broad variation both multiplicatively (level=True) and additively (level=False).
        wave = (0.8 + 0.15 * np.sin(tiles.TAU * f.x)).astype('f')
        q_mul = tiles.quiet(f, wave, 5.0, keep=0.2, level=True)
        q_add = tiles.quiet(f, wave, 5.0, keep=0.2, level=False)
        self.assertLess(float(q_mul.std()), float(wave.std()) * 0.5)
        self.assertLess(float(q_add.std()), float(wave.std()) * 0.5)
        self.assertAlmostEqual(float(q_add.mean()), float(wave.mean()), places=4)

        # slubs() non-negative and contains bright blobs including rotated k%3==2 entries.
        sl = tiles.slubs(f, 9, 4.0, 1.0)
        self.assertGreaterEqual(float(sl.min()), 0.0)
        self.assertGreater(float(sl.max()), 0.2)

    def test_all_standard_tiles_maps_and_metadata(self) -> None:
        self.assertIn('TILES', self.cli_output)
        expected_all = set(tiles.TILES) | set(tiles_drape.DRAPES) | set(tiles_cards.CARDS)
        self.assertEqual(set(self.table.keys()), expected_all)

        metals = {'Iron', 'Bronze'}
        for name, (_, width, about) in tiles.TILES.items():
            entry = self.table[name]
            self.assertEqual(entry['width_m'], width)
            self.assertEqual(entry['about'], about)
            self.assertEqual(entry['maps'], ['D', 'N', 'ORM'])

            d = np.asarray(Image.open(self.maps_dir / f'T_SJ2_{name}_D.png'), dtype=np.float32) / 255.0
            n = np.asarray(Image.open(self.maps_dir / f'T_SJ2_{name}_N.png'), dtype=np.float32) / 255.0
            orm = np.asarray(Image.open(self.maps_dir / f'T_SJ2_{name}_ORM.png'), dtype=np.float32) / 255.0

            self.assertEqual(d.shape, (self.tile_size, self.tile_size, 3))
            self.assertEqual(n.shape, (self.tile_size, self.tile_size, 3))
            self.assertEqual(orm.shape, (self.tile_size, self.tile_size, 3))

            # Non-black albedo with real surface variation.
            self.assertGreater(float(d.mean()), 0.45, f'{name} albedo too dark')
            self.assertGreater(float(d.std()), 0.005, f'{name} albedo lacks variance')

            # Linear mean monotonicity/convexity: linear mean < sRGB mean for midtones.
            lin_ref = _srgb_to_linear_ref(d).reshape(-1, 3).mean(axis=0)
            np.testing.assert_allclose(entry['mean_linear'], lin_ref, atol=0.015)
            self.assertLess(float(np.mean(entry['mean_linear'])), float(d.mean()))

            # Normal map +Z blue channel dominance and unit normal length.
            self.assertGreater(float(n[..., 2].mean()), 0.80, f'{name} normal Z not dominant')
            self.assertGreater(float(n[..., :2].std()), 0.002, f'{name} normal lacks XY slope')
            n_vec = n * 2.0 - 1.0
            n_len = np.linalg.norm(n_vec, axis=-1)
            np.testing.assert_allclose(n_len.mean(), 1.0, atol=0.04)

            # ORM: roughness matches recorded mean_rough; metallic separates metals vs dielectrics.
            self.assertAlmostEqual(float(orm[..., 1].mean()), entry['mean_rough'], delta=0.02)
            self.assertGreater(float(orm[..., 0].mean()), 0.5)
            if name in metals:
                self.assertGreater(float(orm[..., 2].mean()), 0.5)
                # Iron & Bronze produce non-greyscale tinted colour maps.
                self.assertGreater(float(np.abs(d[..., 0] - d[..., 2]).mean()), 0.001)
            else:
                self.assertEqual(float(orm[..., 2].max()), 0.0)
                np.testing.assert_array_equal(d[..., 0], d[..., 1])

        # Exact weave predicate, Voronoi cell, and material physical ordering & deterministic invariants
        # (catches arithmetic/comparison operator mutations inside tiles.py).
        self.assertTrue(tiles.plain(0, 0) and not tiles.plain(1, 0) and tiles.plain(1, 1))
        self.assertFalse(tiles.twill(0, 0))
        self.assertTrue(tiles.twill(1, 0) and tiles.twill(2, 0) and tiles.twill(3, 0))
        self.assertFalse(tiles.twill(4, 0) or tiles.twill(1, 5))

        c_edge, c_owner = tiles.cells(tiles.Field('CellCheck', 32, 0.16), 8)
        self.assertGreaterEqual(float(c_edge.min()), 0.0)
        self.assertLess(float(c_edge.min()), 0.08)
        self.assertGreater(float(c_edge.max()), 0.35)
        self.assertGreater(len(np.unique(c_owner)), 20)

        # Roughness physical ordering: Hemp > Linen > Leather > Lacquer.
        self.assertGreater(self.table['Hemp']['mean_rough'], self.table['Linen']['mean_rough'])
        self.assertGreater(self.table['Linen']['mean_rough'], self.table['Leather']['mean_rough'])
        self.assertGreater(self.table['Leather']['mean_rough'], self.table['Lacquer']['mean_rough'])

        # Timber grain runs vertically along V (smoother vertically than horizontally).
        t_d = np.asarray(Image.open(self.maps_dir / 'T_SJ2_Timber_D.png'), dtype=np.float32) / 255.0
        self.assertLess(float(np.abs(np.diff(t_d, axis=0)).mean()), float(np.abs(np.diff(t_d, axis=1)).mean()))

        # Tight deterministic summary invariants per generator at fixed seed/size (48x48).
        expected_stats = {
            'Hemp': ((0.83839, 0.01551), (0.18923, 0.03389), (0.87063, 0.01759), 0.99039),
            'Linen': ((0.87424, 0.00998), (0.08858, 0.01746), (0.78262, 0.01663), 0.99253),
            'Quilt': ((0.86554, 0.02952), (1.37238, 0.61046), (0.81782, 0.01497), 0.90552),
            'Leather': ((0.79660, 0.03549), (0.00909, 0.07098), (0.51731, 0.03548), 0.86202),
            'Lacquer': ((0.91456, 0.01765), (0.02208, 0.07112), (0.33019, 0.04701), 0.99056),
            'Iron': ((0.74644, 0.04741), (0.08576, 0.05860), (0.48020, 0.07230), 0.99610),
            'Bronze': ((0.80085, 0.08675), (-0.00719, 0.05028), (0.43654, 0.07354), 0.96994),
            'Timber': ((0.79033, 0.06625), (0.04892, 0.07261), (0.57532, 0.04930), 0.99345),
            'Rope': ((0.80581, 0.08489), (1.26053, 0.42633), (0.84764, 0.02165), 0.94038),
        }
        for name, (exp_d, exp_h, exp_r, exp_ao) in expected_stats.items():
            fn, width, _ = tiles.TILES[name]
            d_g, h_g, r_g, _, ao_g = fn(tiles.Field(name, 48, width))
            self.assertAlmostEqual(float(np.mean(d_g)), exp_d[0], places=4, msg=f'{name} d mean')
            self.assertAlmostEqual(float(np.std(d_g)), exp_d[1], places=4, msg=f'{name} d std')
            self.assertAlmostEqual(float(np.mean(h_g)), exp_h[0], places=4, msg=f'{name} h mean')
            self.assertAlmostEqual(float(np.std(h_g)), exp_h[1], places=4, msg=f'{name} h std')
            self.assertAlmostEqual(float(np.mean(r_g)), exp_r[0], places=4, msg=f'{name} r mean')
            self.assertAlmostEqual(float(np.std(r_g)), exp_r[1], places=4, msg=f'{name} r std')
            self.assertAlmostEqual(float(np.mean(ao_g)), exp_ao, places=4, msg=f'{name} ao mean')

    def test_tiles_main_merges_existing_json_and_cli_error(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            m_dir = Path(td)
            json_path = m_dir / 'tiles.json'
            json_path.write_text(json.dumps({'LegacyTile': {'keep': True}}), encoding='utf-8')
            buf = io.StringIO()
            with (
                mock.patch.object(core, 'MAPS', m_dir),
                mock.patch.object(tiles, 'ProcessPoolExecutor', _SyncPool),
                mock.patch.object(sys, 'argv', ['tiles.py', 'Rope', '--size', '32', '--workers', '1']),
                contextlib.redirect_stdout(buf),
            ):
                tiles.main()
            merged = json.loads(json_path.read_text(encoding='utf-8'))
            self.assertEqual(merged['LegacyTile'], {'keep': True})
            self.assertIn('Rope', merged)
            self.assertIn('Rope', buf.getvalue())

            err = io.StringIO()
            with (
                mock.patch.object(sys, 'argv', ['tiles.py', '--size', 'bad']),
                contextlib.redirect_stderr(err),
                self.assertRaises(SystemExit) as cm,
            ):
                tiles.main()
            self.assertEqual(cm.exception.code, 2)

    def test_silk_geometry_stamp_and_woven_figure_contrast(self) -> None:
        pts_pos, half_pos = tiles_silk.curl(50.0, 50.0, 0.0, 20.0, turn=1)
        pts_neg, _ = tiles_silk.curl(50.0, 50.0, 0.0, 20.0, turn=-1)
        self.assertEqual(pts_pos.shape, (90, 2))
        self.assertGreater(float(half_pos[-1]), float(half_pos[0]))
        # Opposite turn directions curl into opposite sides of Y.
        self.assertGreater(float(pts_pos[:, 1].mean()), 50.0)
        self.assertLess(float(pts_neg[:, 1].mean()), 50.0)

        l_pts, l_half = tiles_silk.leaf(10.0, 10.0, 0.2, 15.0, 0.8)
        self.assertEqual(l_pts.shape, (40, 2))
        self.assertGreater(float(l_half.max()), float(l_half[-1]))

        bl = tiles_silk.blossom(20.0, 20.0, 10.0, petals=6, spin=0.1)
        self.assertEqual(len(bl), 8)  # 6 petals + ring + center dot

        # Stamp wraps periodically across x=0 / x=width edge.
        f = tiles.Field('StampCheck', 32, 0.10)
        mask = tiles_silk.stamp(f, [(np.array([[0.0, 50.0], [1.0, 50.0]]), 6.0)])
        self.assertEqual(mask.shape, (32, 32))
        self.assertGreater(float(mask[16, 0]), 0.8)
        self.assertGreater(float(mask[16, -1]), 0.8)  # wrapped onto right edge
        self.assertLess(float(mask[0, 16]), 0.05)  # far from stroke

        # Slubbed weft is smoother horizontally (long) than vertically (thick).
        sl = tiles_silk.slubbed(tiles.Field('SlubCheck', 48, 0.108), 4.2, 0.46)
        dx_diff = float(np.abs(np.diff(sl, axis=1)).mean())
        dy_diff = float(np.abs(np.diff(sl, axis=0)).mean())
        self.assertLess(dx_diff, dy_diff)

        # Brocade & Damask figures introduce broader roughness contrast than plain Silk.
        silk_r = np.asarray(Image.open(self.maps_dir / 'T_SJ2_Silk_ORM.png'), dtype=np.float32)[..., 1] / 255.0
        broc_r = np.asarray(Image.open(self.maps_dir / 'T_SJ2_Brocade_ORM.png'), dtype=np.float32)[..., 1] / 255.0
        dam_r = np.asarray(Image.open(self.maps_dir / 'T_SJ2_Damask_ORM.png'), dtype=np.float32)[..., 1] / 255.0
        self.assertGreater(float(broc_r.std()), float(silk_r.std()) * 1.5)
        self.assertGreater(float(dam_r.std()), float(silk_r.std()) * 1.5)

    def test_drape_primitives_stiff_zone_and_outputs(self) -> None:
        f = tiles.Field('DrapeCheck', 48, tiles_drape.WIDTH)
        # warp() wraps periodically and preserves constant fields.
        grad = np.sin(tiles.TAU * f.x).astype('f')
        shifted = tiles_drape.warp(f, grad, f.x + 0.5, f.y)
        np.testing.assert_allclose(shifted, -grad, atol=0.15)

        pl = tiles_drape.pleats(f, 6, 2, 1, 10.0, 0.1)
        self.assertGreaterEqual(float(pl.min()), -1e-4)
        self.assertGreater(float(pl.max()), 1.0)

        # relief() places ridge high on positive bump and hollow high in trough.
        bump = (np.sin(tiles.TAU * f.x * 2.0) * 10.0).astype('f')
        ridge, hollow = tiles_drape.relief(f, bump, 8.0)
        self.assertGreaterEqual(float(ridge.min()), 0.0)
        self.assertLessEqual(float(ridge.max()), 1.0)
        self.assertGreater(float(ridge[bump > 7.0].mean()), float(ridge[bump < -7.0].mean()))
        self.assertGreater(float(hollow[bump < -7.0].mean()), float(hollow[bump > 7.0].mean()))

        st = tiles_drape.strokes(f, 20, (15.0, 40.0), 0.2, 0.3, 0.05, 1.0)
        self.assertGreaterEqual(float(st.min()), 0.0)
        self.assertLessEqual(float(st.max()), 1.0)
        self.assertGreater(float(st.max()), 0.01)

        # cloth() flattens folds near the stiff book/box origin corner (.05 / WIDTH).
        h_cloth, _, _, _ = tiles_drape.cloth(tiles.Field('Drape', 48, tiles_drape.WIDTH))
        away_x = np.abs((f.x - 0.05 / tiles_drape.WIDTH + 0.5) % 1.0 - 0.5) * tiles_drape.WIDTH
        away_y = np.abs((f.y - 0.05 / tiles_drape.WIDTH + 0.5) % 1.0 - 0.5) * tiles_drape.WIDTH
        stiff_mask = (away_x < 0.10) & (away_y < 0.10)
        loose_mask = (away_x > 0.28) | (away_y > 0.28)
        self.assertLess(float(h_cloth[stiff_mask].std()), float(h_cloth[loose_mask].std()) * 0.4)

        for name in ('Drape', 'Hide'):
            entry = self.table[name]
            self.assertEqual(entry['width_m'], tiles_drape.WIDTH)
            self.assertEqual(entry['maps'], ['N', 'ORM'])
            n = np.asarray(Image.open(self.maps_dir / f'T_SJ2_{name}_N.png'), dtype=np.float32) / 255.0
            orm = np.asarray(Image.open(self.maps_dir / f'T_SJ2_{name}_ORM.png'), dtype=np.float32) / 255.0
            self.assertEqual(n.shape, (self.tile_size, self.tile_size, 3))
            self.assertGreater(float(n[..., 2].mean()), 0.85)
            self.assertGreater(float(n[..., :2].std()), 0.005)
            self.assertGreater(float(orm[..., 0].std()), 0.01)
            self.assertGreater(float(orm[..., 1].std()), 0.01)
            self.assertAlmostEqual(float(orm[..., 2].mean()), entry['mean_ridge'], delta=0.02)

    def test_cards_brush_pack_wander_and_fray_straw_outputs(self) -> None:
        # Brush wrap=True wraps strokes crossing x=0 onto right border; wrap=False does not.
        b_wrap = tiles_cards.Brush(24, 24, wrap=True)
        b_wrap.line([[0.0, 4.0], [0.0, 20.0]], thick=2.0, tone=0.8, lift=0.3)
        _, m_wrap, _ = b_wrap.done()
        self.assertGreater(float(m_wrap[12, 0]), 100.0)
        self.assertGreater(float(m_wrap[12, -1]), 100.0)

        b_nowrap = tiles_cards.Brush(24, 24, wrap=False)
        b_nowrap.line([[0.0, 4.0], [0.0, 20.0]], thick=2.0, tone=0.8, lift=0.3)
        b_nowrap.line([[500.0, 4.0], [500.0, 20.0]], thick=2.0, tone=0.8, lift=0.3)  # out of bounds skip
        _, m_nowrap, _ = b_nowrap.done()
        self.assertGreater(float(m_nowrap[12, 0]), 100.0)
        self.assertEqual(float(m_nowrap[12, -1]), 0.0)

        # wander() descends monotonically with zero curl/sway.
        pts = tiles_cards.wander(np.random.default_rng(7), 10.0, 2.0, 16.0, 8, sway=0.0, curl=0.0)
        self.assertEqual(pts.shape, (8, 2))
        np.testing.assert_allclose(pts[:, 0], 10.0, atol=1e-6)
        self.assertAlmostEqual(float(pts[-1, 1]), 18.0, places=5)

        # pack() bleeds tone under cut-out and flattens non-solid normals to (128, 128, 255).
        with tempfile.TemporaryDirectory() as td:
            m_dir = Path(td)
            tone = np.zeros((24, 24), dtype='f')
            tone[8:16, 8:16] = 0.8
            alpha = np.zeros((24, 24), dtype='f')
            alpha[8:16, 8:16] = 1.0
            height = np.zeros((24, 24), dtype='f')
            height[8:16, 8:16] = np.linspace(0.0, 4.0, 8, dtype='f')[None, :]
            with mock.patch.object(core, 'MAPS', m_dir):
                k, info = tiles_cards.pack('TestCard', tone, alpha, height, 0.24, {'about': 'unit'})
            self.assertEqual(k, 'TestCard')
            self.assertEqual(info['maps'], ['DA', 'N'])
            da = np.asarray(Image.open(m_dir / 'T_SJ2_TestCard_DA.png'))
            n_img = np.asarray(Image.open(m_dir / 'T_SJ2_TestCard_N.png'))
            # Tone bled into transparent corner (0, 0) instead of staying 0.
            self.assertGreater(int(da[0, 0, 0]), 180)
            self.assertEqual(int(da[0, 0, 3]), 0)
            # Transparent corner normal is exact flat +Z; sloped solid interior has tilted R.
            np.testing.assert_array_equal(n_img[0, 0], [128, 128, 255])
            self.assertLess(int(n_img[12, 12, 0]), 125)

        # Verify generated Fray atlas (4 strips, bottom 2 rows transparent per strip).
        fray_info = self.table['Fray']
        self.assertEqual(fray_info['width_m'], tiles_cards.FRAY_WIDTH)
        self.assertEqual(len(fray_info['strips_v_top_to_bottom']), 4)
        fray_da = np.asarray(Image.open(self.maps_dir / 'T_SJ2_Fray_DA.png'))
        fray_n = np.asarray(Image.open(self.maps_dir / 'T_SJ2_Fray_N.png'))
        self.assertEqual(fray_da.shape, (self.tile_size, self.tile_size, 4))
        self.assertEqual(fray_n.shape, (self.tile_size, self.tile_size, 3))
        band = self.tile_size // 4
        for row in range(4):
            self.assertEqual(int(fray_da[row * band + band - 2:(row + 1) * band, :, 3].max()), 0)
            self.assertGreater(float(fray_da[row * band, :, 3].mean()), 200.0)
        self.assertGreater(float(fray_n[..., 2].mean()), 240.0)

        # Verify generated Straw atlas (8 lanes, dense left lane > sparse right lane).
        straw_info = self.table['Straw']
        self.assertEqual(len(straw_info['lanes_u']), 8)
        straw_da = np.asarray(Image.open(self.maps_dir / 'T_SJ2_Straw_DA.png'))
        lane_w = self.tile_size // 8
        dense_alpha = float(straw_da[:, :lane_w, 3].mean())
        sparse_alpha = float(straw_da[:, -lane_w:, 3].mean())
        self.assertGreater(dense_alpha, sparse_alpha)

    def test_tiles_sheet_transfer_shading_and_cli(self) -> None:
        xs = np.array([0.0, 0.001, 0.003, 0.01, 0.04, 0.05, 0.25, 0.5, 0.85, 1.0])
        lin = tiles_sheet.linear(xs)
        back = tiles_sheet.srgb(lin)
        self.assertTrue(np.all(np.diff(lin) > 0))
        self.assertTrue(np.all(np.diff(tiles_sheet.srgb(xs)) > 0))
        np.testing.assert_allclose(back, xs, atol=1e-4)

        # Directional lighting check: azimuth -60 lights -X-facing normal brighter than +60.
        albedo = np.full((4, 4, 3), 0.5, dtype='f')
        rough = np.full((4, 4), 0.5, dtype='f')
        metal = np.zeros((4, 4), dtype='f')
        n_left = np.broadcast_to(np.array([-0.5, 0.0, np.sqrt(0.75)], dtype='f'), (4, 4, 3)).copy()
        n_right = np.broadcast_to(np.array([0.5, 0.0, np.sqrt(0.75)], dtype='f'), (4, 4, 3)).copy()
        self.assertGreater(
            float(tiles_sheet.shade(albedo, n_left, rough, metal, -60).mean()),
            float(tiles_sheet.shade(albedo, n_left, rough, metal, 60).mean()),
        )
        self.assertGreater(
            float(tiles_sheet.shade(albedo, n_right, rough, metal, 60).mean()),
            float(tiles_sheet.shade(albedo, n_right, rough, metal, -60).mean()),
        )

        # Smoother roughness yields brighter specular highlight along half-vector.
        a_rad, e_rad = np.radians(60.0), np.radians(35.0)
        lamp = np.array([np.sin(a_rad) * np.cos(e_rad), np.sin(e_rad) * 0.6, np.cos(a_rad) * np.cos(e_rad) * 0.7])
        lamp /= np.linalg.norm(lamp)
        half = lamp + np.array([0.0, 0.0, 1.0])
        half /= np.linalg.norm(half)
        n_half = np.broadcast_to(half.astype('f'), (4, 4, 3)).copy()
        lit_gloss = tiles_sheet.shade(albedo, n_half, np.full((4, 4), 0.15, dtype='f'), metal, 60)
        lit_matte = tiles_sheet.shade(albedo, n_half, np.full((4, 4), 0.90, dtype='f'), metal, 60)
        self.assertGreater(float(lit_gloss.mean()), float(lit_matte.mean()))

        # Metallic surface suppresses diffuse and retains specular highlight.
        n_up = np.broadcast_to(np.array([0.0, 0.0, 1.0], dtype='f'), (4, 4, 3)).copy()
        lit_diel = tiles_sheet.shade(albedo, n_up, np.full((4, 4), 0.85, dtype='f'), np.zeros((4, 4), 'f'), 60)
        lit_met = tiles_sheet.shade(albedo, n_up, np.full((4, 4), 0.85, dtype='f'), np.ones((4, 4), 'f'), 60)
        self.assertGreater(float(lit_diel.mean()), float(lit_met.mean()))

        # dyed(), panel(), and CLI main() on both standard Hemp and masked Fray tiles.
        with mock.patch.object(core, 'MAPS', self.maps_dir):
            w_hemp, alb_h, n_h, r_h, m_h = tiles_sheet.dyed('Hemp')
            self.assertEqual(w_hemp, 0.160)
            self.assertEqual(alb_h.shape, (self.tile_size, self.tile_size, 3))
            self.assertGreater(float(n_h[..., 2].mean()), 0.5)
            self.assertGreater(float(r_h.mean()), 0.5)
            self.assertEqual(float(m_h.max()), 0.0)

            w_fray, _, _, r_f, m_f = tiles_sheet.dyed('Fray')
            self.assertEqual(w_fray, tiles_cards.FRAY_WIDTH)
            np.testing.assert_allclose(r_f, 0.88)
            np.testing.assert_allclose(m_f, 0.0)

            panels = tiles_sheet.panel('Hemp', size=48)
            self.assertEqual(len(panels), 3)
            for im in panels:
                self.assertEqual(im.size, (48, 48))
                self.assertGreater(float(np.asarray(im).mean()), 5.0)
            fray_panels = tiles_sheet.panel('Fray', size=32)
            self.assertEqual([im.size for im in fray_panels], [(32, 32)] * 3)

            dest = self.tmp_dir / 'sheet_out' / 'contact.jpg'
            with mock.patch.object(sys, 'argv', ['tiles_sheet.py', str(dest), 'Hemp']):
                tiles_sheet.main()
            self.assertTrue(dest.is_file())
            with Image.open(dest) as out_im:
                self.assertEqual(out_im.size, (620 * 3 + 20, 620 + 6))
                self.assertGreater(float(np.asarray(out_im).mean()), 15.0)

        err = io.StringIO()
        with (
            mock.patch.object(sys, 'argv', ['tiles_sheet.py']),
            contextlib.redirect_stderr(err),
            self.assertRaises(SystemExit) as cm,
        ):
            tiles_sheet.main()
        self.assertEqual(cm.exception.code, 2)


class TestEngineGuest(unittest.TestCase):
    """Covers engine/guest.py resident lookup, costume locking, and path resolution."""

    def test_person_and_locked_rules(self) -> None:
        hy = guest.person(25)
        self.assertIs(hy, guest.HUA_YAN)
        self.assertEqual(hy.key, 'HuaYan')
        self.assertEqual(hy.stem, 'SK_HuaYan_Shuangjin')
        self.assertAlmostEqual(hy.height, 1.6801)

        scribe = guest.person(10)
        self.assertEqual(scribe.key, 'Scribe')
        self.assertEqual(scribe.stem, 'SK_SJ_10_Scribe')

        # Only Hua Yan (25) with M_SJ_* slots is locked (DEC-173).
        self.assertTrue(guest.locked(25, 'M_SJ_Robe'))
        self.assertTrue(guest.locked(25, 'M_SJ_Sandals'))
        self.assertFalse(guest.locked(25, 'M_SJ2_Skin'))
        self.assertFalse(guest.locked(25, 'M_HuaYan_Face'))
        self.assertFalse(guest.locked(10, 'M_SJ_Robe'))
        self.assertFalse(guest.locked(24, 'M_SJ_Cloth'))

    def test_stem_scene_delivery_and_textures_paths(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            p_art = root / 'pinned_art'
            p_stage = root / 'pinned_stage'
            r2_stage = root / 'r2_stage'
            work = root / 'work'
            maps_dir = work / 'maps'
            scenes = work / 'scenes'
            with (
                mock.patch.object(core, 'PINNED_ART', p_art),
                mock.patch.object(core, 'PINNED_STAGE', p_stage),
                mock.patch.object(core, 'STAGE', r2_stage),
                mock.patch.object(core, 'WORK', work),
                mock.patch.object(core, 'MAPS', maps_dir),
            ):
                self.assertEqual(guest.stem(25, 'pinned'), 'SK_HuaYan_Shuangjin')
                self.assertEqual(guest.stem(25, 'r2'), 'SK_SJ2_25_HuaYan')
                self.assertEqual(guest.stem(10, 'pinned'), 'SK_SJ_10_Scribe')
                self.assertEqual(guest.stem(10, 'r2'), 'SK_SJ2_10_Scribe')

                self.assertEqual(guest.scene(25, 'pinned', scenes), p_art / 'HuaYan' / 'SK_HuaYan_Shuangjin.blend')
                self.assertEqual(guest.scene(10, 'pinned', scenes), p_art / 'rig' / 'SK_SJ_10_Scribe.blend')
                self.assertEqual(guest.scene(25, 'r2', scenes), scenes / '25.blend')
                self.assertEqual(guest.scene(10, 'r2', scenes), scenes / '10.blend')

                self.assertEqual(guest.delivery(25, 'pinned'), (p_stage / 'HuaYan', p_stage))
                self.assertEqual(guest.delivery(10, 'pinned'), (p_stage / 'FBX', p_stage))
                self.assertEqual(guest.delivery(25, 'r2'), (r2_stage / 'FBX', r2_stage))
                self.assertEqual(guest.delivery(10, 'r2'), (r2_stage / 'FBX', r2_stage))

                self.assertEqual(guest.textures(25, 'pinned'), p_stage / 'HuaYan' / 'Textures')
                self.assertEqual(guest.textures(10, 'pinned'), p_stage / 'Textures' / 'Scribe')
                self.assertEqual(guest.textures(25, 'r2'), work / 'hero' / 'maps')
                self.assertEqual(guest.textures(10, 'r2'), maps_dir / 'Scribe')


class TestEngineMaps(unittest.TestCase):
    """Covers engine/maps.py lab map generation, normal maps, idempotent writes, and skin sampling."""

    def test_linear_and_normal_map_conventions(self) -> None:
        xs = np.array([0.0, 0.02, 0.04045, 0.2, 0.5, 1.0])
        lin = maps.linear(xs)
        self.assertTrue(np.all(np.diff(lin) > 0))
        self.assertAlmostEqual(float(lin[0]), 0.0)
        self.assertAlmostEqual(float(lin[1]), 0.02 / 12.92, places=6)
        self.assertAlmostEqual(float(lin[-1]), 1.0, places=5)

        flat = maps.normal_map(np.zeros((16, 16), dtype=np.float64), strength=2.0)
        self.assertEqual(flat.dtype, np.uint8)
        np.testing.assert_array_equal(flat[8, 8], [128, 128, 255])

        # OpenGL +Y: height rising along +x -> R < 128; height rising downward (+row = -y) -> G > 128.
        t = np.linspace(0.0, 2.0 * np.pi, 32, endpoint=False)
        hx = np.broadcast_to(np.sin(t)[None, :], (32, 32))
        nx_weak = maps.normal_map(hx, strength=1.0)
        nx_strong = maps.normal_map(hx, strength=4.0)
        self.assertLess(int(nx_weak[0, 0, 0]), 128)
        self.assertGreater(int(nx_weak[0, 16, 0]), 128)
        self.assertLess(int(nx_strong[0, 0, 0]), int(nx_weak[0, 0, 0]))
        self.assertTrue(np.all(nx_weak[..., 2] > 128))

        hy = np.broadcast_to(np.sin(t)[:, None], (32, 32))
        ny = maps.normal_map(hy, strength=2.0)
        self.assertGreater(int(ny[0, 0, 1]), 128)
        self.assertLess(int(ny[16, 0, 1]), 128)

    def test_paint_determinism_and_keep_idempotence(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td)
            with mock.patch.object(maps, 'DEST', dest):
                # Paint Pore and Stone at N=64, Plaster at N=256 (large 90-px stain blur).
                for name, n_size in (('Pore', 64), ('Stone', 64), ('Plaster', 256)):
                    with mock.patch.object(maps, 'N', n_size):
                        self.assertEqual(maps.paint(name), name)
                    n_img = np.asarray(Image.open(dest / f'T_SJ2Lab_{name}_N.png'))
                    o_img = np.asarray(Image.open(dest / f'T_SJ2Lab_{name}_ORM.png'))
                    self.assertEqual(n_img.shape, (n_size, n_size, 3))
                    self.assertEqual(o_img.shape, (n_size, n_size, 3))
                    self.assertGreater(float(n_img[..., 2].mean()), 180.0)
                    self.assertGreater(float(n_img[..., :2].std()), 3.0)
                    self.assertGreater(float(o_img[..., 0].std()), 20.0)
                    self.assertGreater(float(o_img[..., 1].std()), 3.0)
                    if name in ('Stone', 'Plaster'):
                        self.assertGreater(float(o_img[..., 2].std()), 10.0)
                    else:
                        # Pore sets uniform value = 0.5 -> ~127.
                        self.assertAlmostEqual(float(o_img[..., 2].mean()), 127.0, delta=1.5)

                # Determinism & keep() idempotence: identical write does not touch mtime.
                pore_path = dest / 'T_SJ2Lab_Pore_N.png'
                first_bytes = pore_path.read_bytes()
                os.utime(pore_path, (1_600_000_000, 1_600_000_000))
                with mock.patch.object(maps, 'N', 64):
                    maps.paint('Pore')
                self.assertEqual(pore_path.read_bytes(), first_bytes)
                self.assertEqual(int(pore_path.stat().st_mtime), 1_600_000_000)

                # Changed image DOES overwrite.
                maps.keep(Image.new('RGB', (8, 8), (10, 20, 30)), 'T_SJ2Lab_Pore_N.png')
                self.assertNotEqual(pore_path.read_bytes(), first_bytes)

    def _write_pinned_face(self, folder: Path, stem: str, skin_rgb: tuple[int, int, int]) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        # Non-skin border is bright cyan (0, 255, 255) to verify MSK masking excludes it.
        d = np.zeros((64, 64, 3), dtype=np.uint8)
        d[:] = (0, 255, 255)
        ramp = np.linspace(-30, 30, 40, dtype=np.float32)[None, :, None]
        patch = np.clip(np.array(skin_rgb, dtype=np.float32)[None, None, :] + ramp, 0, 255).astype(np.uint8)
        d[12:52, 12:52] = np.broadcast_to(patch, (40, 40, 3))
        Image.fromarray(d).save(folder / f'{stem}_D.png')

        msk = np.zeros((64, 64, 3), dtype=np.uint8)
        msk[:, :12] = (0, 255, 0)  # G channel non-skin
        msk[:, 52:] = (0, 0, 255)  # B channel non-skin
        msk[12:52, 12:52] = (255, 0, 0)  # clean red skin region
        Image.fromarray(msk).save(folder / f'{stem}_MSK.png')

    def test_measure_and_main_pipeline(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            p_stage = root / 'pinned_stage'
            dest = root / 'dest'
            (dest / 'people').mkdir(parents=True)
            self._write_pinned_face(p_stage / 'Textures' / 'Scribe', 'T_SJ_Scribe_Face', (195, 145, 115))
            self._write_pinned_face(p_stage / 'HuaYan' / 'Textures', 'T_HuaYan_Body', (210, 165, 140))

            with (
                mock.patch.object(core, 'PINNED_STAGE', p_stage),
                mock.patch.object(maps, 'DEST', dest),
                mock.patch.object(maps, 'N', 64),
                mock.patch.object(maps, 'ProcessPoolExecutor', _SyncPool),
            ):
                res_10 = maps.measure(10)
                self.assertEqual(res_10['id'], 10)
                self.assertEqual(res_10['key'], 'Scribe')
                self.assertEqual(res_10['source'], 'T_SJ_Scribe_Face_D.png')
                # Warm skin: R > G > B and no cyan (0, 255, 255) contamination.
                self.assertGreater(res_10['skin'][0], res_10['skin'][1])
                self.assertGreater(res_10['skin'][1], res_10['skin'][2])

                # Idempotent re-measure via main() leaves 10.json mtime untouched while measuring Hua Yan (25).
                json_10 = dest / 'people' / '10.json'
                os.utime(json_10, (1_600_000_000, 1_600_000_000))

                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    maps.main([10, 25])
                self.assertEqual(int(json_10.stat().st_mtime), 1_600_000_000)
                self.assertIn('Pore', buf.getvalue())
                self.assertIn('Stone', buf.getvalue())
                self.assertIn('Scribe', buf.getvalue())
                self.assertIn('HuaYan', buf.getvalue())

                # Hua Yan (25) uses T_HuaYan_Body stem and lighter skin tone.
                res_25 = json.loads((dest / 'people' / '25.json').read_text(encoding='utf-8'))
                self.assertEqual(res_25['source'], 'T_HuaYan_Body_D.png')
                self.assertGreater(res_25['skin'][0], res_10['skin'][0])

                # Verify all 6 flat stand-ins have exact dimensions, modes, and pixel values.
                for flat_name, color in maps.FLAT.items():
                    im = Image.open(dest / f'T_SJ2Lab_{flat_name}.png')
                    self.assertEqual(im.size, (8, 8))
                    self.assertEqual(im.mode, 'RGBA' if len(color) == 4 else 'RGB')
                    self.assertEqual(im.getpixel((0, 0)), color)


class TestEngineBoards(unittest.TestCase):
    """Covers engine/boards.py projection, color math, skin checks, LOD/approach metrics, and boards."""

    def test_project_between_linear_lab_and_describe(self) -> None:
        cam = {'at': [0.0, 200.0, 100.0], 'pitch': 0.0, 'yaw': -90.0, 'lens': 90.0, 'size': [1000, 800]}
        # Center along -Y maps to exact image center.
        cx, cy = boards.project(cam, (0.0, 0.0, 100.0))
        self.assertAlmostEqual(cx, 500.0, places=5)
        self.assertAlmostEqual(cy, 400.0, places=5)

        # +X is right (larger x), +Z is up (smaller y).
        rx, ry = boards.project(cam, (50.0, 0.0, 100.0))
        self.assertAlmostEqual(rx, 625.0, places=5)
        self.assertAlmostEqual(ry, 400.0, places=5)
        lx, _ = boards.project(cam, (-50.0, 0.0, 100.0))
        self.assertAlmostEqual(lx, 375.0, places=5)
        ux, uy = boards.project(cam, (0.0, 0.0, 150.0))
        self.assertAlmostEqual(ux, 500.0, places=5)
        self.assertAlmostEqual(uy, 275.0, places=5)
        _, dy = boards.project(cam, (0.0, 0.0, 50.0))
        self.assertAlmostEqual(dy, 525.0, places=5)

        # Orbit camera targets exact center of its frame (within orbit's 3-decimal rounding).
        orb = cameras.orbit((5.0, 10.0, 150.0), 2.0, -21.0, 1.6, (1440, 1440), span=0.65)
        ox, oy = boards.project(orb, (5.0, 10.0, 150.0))
        self.assertAlmostEqual(ox, 720.0, delta=0.05)
        self.assertAlmostEqual(oy, 720.0, delta=0.05)

        # between() returns proper 3D rotation matrix mapping unit(a) -> unit(b).
        a = np.array([0.0, 12.0, 2.0])
        b = np.array([3.0, 11.0, 1.0])
        rot = boards.between(a, b)
        np.testing.assert_allclose(rot @ (a / np.linalg.norm(a)), b / np.linalg.norm(b), atol=1e-6)
        np.testing.assert_allclose(rot.T @ rot, np.eye(3), atol=1e-6)
        self.assertAlmostEqual(float(np.linalg.det(rot)), 1.0, places=6)
        np.testing.assert_allclose(boards.between(a, a), np.eye(3), atol=1e-6)

        # linear(), lab_colour(), and describe() values and chromatic signs.
        swatches = np.array([
            [0.0, 0.0, 0.0],
            [0.02, 0.02, 0.02],
            [1.0, 1.0, 1.0],
            [0.9, 0.1, 0.1],
            [0.1, 0.9, 0.1],
            [0.9, 0.9, 0.1],
            [0.1, 0.1, 0.9],
        ])
        lab = boards.lab_colour(swatches)
        self.assertAlmostEqual(float(lab[0, 0]), 0.0, places=3)
        self.assertAlmostEqual(float(lab[2, 0]), 100.0, places=1)
        self.assertGreater(float(lab[3, 1]), 30.0)   # red: +a*
        self.assertLess(float(lab[4, 1]), -30.0)     # green: -a*
        self.assertGreater(float(lab[5, 2]), 30.0)   # yellow: +b*
        self.assertLess(float(lab[6, 2]), -30.0)     # blue: -b*

        desc = boards.describe(np.full((8, 3), [0.75, 0.55, 0.45]))
        self.assertGreater(desc['L'], 50.0)
        self.assertGreater(desc['chroma'], 5.0)
        self.assertGreater(desc['hue'], 0.0)

    def test_grid_grey_moving_and_text(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            p1 = _save_rgb(root / 'a.png', (200, 40, 40), (60, 40))
            p2 = _save_rgb(root / 'b.png', (40, 200, 40), (60, 40))
            p3 = _save_rgb(root / 'c.png', (40, 40, 200), (60, 40))

            # Grid with names and crop.
            g_crop = boards.grid([p1, p2, p3], root / 'out' / 'g_crop.jpg', columns=2, width=40,
                                 names=['one', 'two', 'three'], crop=(0, 0, 40, 40))
            with Image.open(g_crop) as im:
                self.assertEqual(im.size, (80, 80))
                # Text stroke modifies top-left pixels relative to plain red.
                arr = np.asarray(im)
                self.assertGreater(float(arr[:24, :36].std()), 5.0)

            # Grid without names/crop preserves 60:40 aspect ratio.
            g_plain = boards.grid([p1, p2], root / 'g_plain.jpg', columns=2, width=60)
            with Image.open(g_plain) as im:
                self.assertEqual(im.size, (120, 40))

            # Greyscale copy keeps native dimensions and mode 'L'.
            gr = boards.grey(p1)
            self.assertEqual(gr.name, 'a_grey.png')
            with Image.open(gr) as im:
                self.assertEqual(im.mode, 'L')
                self.assertEqual(im.size, (60, 40))

            # Animated WebP has exact frame count, width, frame duration, and per-frame content.
            clip = boards.moving([p1, p2, p3], root / 'clip.webp', fps=10, width=48)
            with Image.open(clip) as im:
                self.assertTrue(getattr(im, 'is_animated', False))
                self.assertEqual(getattr(im, 'n_frames', 0), 3)
                self.assertEqual(im.size, (48, 32))
                im.seek(0)
                im.load()
                self.assertEqual(im.info.get('duration'), 100)
                f0 = np.asarray(im.convert('RGB'))
                im.seek(1)
                im.load()
                f1 = np.asarray(im.convert('RGB'))
                self.assertGreater(float(f0[..., 0].mean()), float(f0[..., 1].mean()))
                self.assertGreater(float(f1[..., 1].mean()), float(f1[..., 0].mean()))

    def test_skin_comparison_with_and_without_grey_card(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work = root / 'work'
            p_art = root / 'pinned_art'
            shots_dir = work / 'engine' / 'shots'
            fbx_dir = work / 'engine' / 'fbx'
            fbx_dir.mkdir(parents=True)
            (p_art / 'previews' / '10').mkdir(parents=True)

            first_marks = _make_marks(170.0, nose_dx=0.0)
            now_marks = _make_marks(170.0, nose_dx=1.5)
            (fbx_dir / 'SK_SJ_10_Scribe.json').write_text(json.dumps(first_marks), encoding='utf-8')
            (fbx_dir / 'SK_SJ2_10_Scribe.json').write_text(json.dumps(now_marks), encoding='utf-8')

            # Approved RGBA portrait (semi-transparent corners exercise alpha_composite).
            appr = Image.new('RGBA', (64, 64), (190, 150, 125, 255))
            appr.putpixel((0, 0), (0, 0, 0, 0))
            appr.save(p_art / 'previews' / '10' / 'portrait.webp')

            # Unreal portrait tinted strongly blue-cool; card records the same blue light tint.
            shot_file = 'r2/10/portrait_noon_new.png'
            _save_rgb(shots_dir / shot_file, (140, 145, 200), (64, 64))
            shot = {
                'file': shot_file,
                'view': 'portrait',
                'state': 'noon',
                'who': [[10, 'Scribe']],
                'assets': ['SK_SJ2_10_Scribe'],
                'camera': cameras.view('portrait', 10, now_marks),
            }

            with (
                mock.patch.object(core, 'WORK', work),
                mock.patch.object(core, 'PINNED_ART', p_art),
                mock.patch.object(boards, 'SHOTS', shots_dir),
            ):
                no_card = boards.skin(shot, card=None)
                self.assertIn('approved', no_card)
                self.assertIn('unreal', no_card)
                self.assertNotIn('neutral', no_card)
                self.assertGreater(no_card['approved']['L'], 55.0)

                with_card = boards.skin(shot, card=(140, 155, 215))
                self.assertIn('neutral', with_card)
                # Dividing out the blue card tint drastically reduces blue-cast chroma.
                self.assertLess(with_card['neutral']['chroma'], with_card['unreal']['chroma'])

    def test_levels_and_jumps_metrics(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work = root / 'work'
            shots_dir = work / 'engine' / 'shots'
            fbx_dir = work / 'engine' / 'fbx'
            fbx_dir.mkdir(parents=True)
            (fbx_dir / 'SK_SJ2_10_Scribe.json').write_text(json.dumps(_make_marks(170.0)), encoding='utf-8')

            lod_dir = shots_dir / 'r2' / '10' / 'lod'
            lod_shots = []
            # 3m: 0!=1 (no switch); 5m: 0==1 & 1==2 (sets both); 7m: 0!=1 (pops '0 to 1'!), 1==2; 9m: 0==1 only.
            specs = [
                (3.0, 0, (120, 120, 120)), (3.0, 1, (220, 40, 40)), (3.0, 2, (40, 220, 40)),
                (5.0, 0, (120, 120, 120)), (5.0, 1, (120, 120, 120)), (5.0, 2, (120, 120, 120)),
                (7.0, 0, (120, 120, 120)), (7.0, 1, (200, 50, 50)), (7.0, 2, (200, 50, 50)),
                (9.0, 0, (120, 120, 120)), (9.0, 1, (120, 120, 120)),
            ]
            for m, lvl, col in specs:
                rel = f'r2/10/lod/m{int(m)}_l{lvl}.png'
                _save_rgb(shots_dir / rel, col, (48, 80))
                cam = cameras.view(f'game_{int(m)}', 10, _make_marks(170.0))
                cam['size'] = [48, 80]
                lod_shots.append({'file': rel, 'level': lvl, 'assets': ['SK_SJ2_10_Scribe'], 'camera': cam})

            app_dir = shots_dir / 'r2' / '10' / 'approach'
            app_shots = []
            app_specs = [
                (9.0, 2, (100, 100, 100)),
                (7.0, 1, (160, 160, 160)),  # level switch jump
                (6.0, 1, (162, 162, 162)),  # small steady step
                (5.0, 0, (210, 210, 210)),  # level switch jump
                (4.0, 0, (213, 213, 213)),  # small steady step
            ]
            for idx, (m, lvl, col) in enumerate(app_specs):
                rel = f'r2/10/approach/f{idx:02d}.png'
                _save_rgb(shots_dir / rel, col, (48, 80))
                cam = cameras.view(f'game_{int(m)}', 10, _make_marks(170.0))
                cam['size'] = [48, 80]
                app_shots.append({'file': rel, 'level': lvl, 'assets': ['SK_SJ2_10_Scribe'], 'camera': cam})

            with mock.patch.object(core, 'WORK', work), mock.patch.object(boards, 'SHOTS', shots_dir):
                lod_json = boards.levels(lod_shots, lod_dir)
                lod_data = json.loads(lod_json.read_text(encoding='utf-8'))
                self.assertEqual(lod_data['switch_metres'], {'0 to 1': 9.0, '1 to 2': 5.0})
                self.assertEqual(len(lod_data['rows']), 7)
                self.assertTrue(all(r['pixels_tall'] > 0 for r in lod_data['rows']))

                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    app_json = boards.jumps(app_shots, app_dir)
                app_data = json.loads(app_json.read_text(encoding='utf-8'))
                self.assertEqual(len(app_data['steps']), 4)
                self.assertEqual(len(app_data['switches']), 2)
                self.assertLess(app_data['most'], min(s['change'] for s in app_data['switches']))
                self.assertIn('approach: usual step', buf.getvalue())

    def test_make_full_record_and_no_skins_branch(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work = root / 'work'
            p_art = root / 'pinned_art'
            shots_dir = work / 'engine' / 'shots'
            fbx_dir = work / 'engine' / 'fbx'
            fbx_dir.mkdir(parents=True)
            (p_art / 'previews' / '10').mkdir(parents=True)

            marks = _make_marks(170.0)
            (fbx_dir / 'SK_SJ_10_Scribe.json').write_text(json.dumps(marks), encoding='utf-8')
            (fbx_dir / 'SK_SJ2_10_Scribe.json').write_text(json.dumps(marks), encoding='utf-8')
            Image.new('RGBA', (64, 64), (190, 150, 125, 255)).save(p_art / 'previews' / '10' / 'portrait.webp')

            p_cam = cameras.view('portrait', 10, marks)
            g_cam = cameras.view('game_6', 10, marks)
            g_cam['size'] = [80, 45]

            shot_specs = [
                # Group singles (creates board + grey board).
                ('group/all_noon_plain.png', 'group', 'noon', (120, 120, 120), {}),
                ('group/all_noon_new.png', 'group', 'noon', (130, 125, 120), {}),
                # Person singles: portrait has 2 kinds (board + skin on 'new'), face has 1 kind (skipped!).
                ('r2/10/portrait_noon_plain.png', 'portrait_plain', 'noon', (185, 148, 122), {}),
                ('r2/10/portrait_noon_new.png', 'portrait', 'noon', (188, 150, 124),
                 {'who': [[10, 'Scribe']], 'assets': ['SK_SJ2_10_Scribe'], 'camera': p_cam}),
                ('r2/10/face_noon_new.png', 'face', 'noon', (180, 145, 120), {}),
                # Meter run (noon auto matches ev=1.0 over ev=2.0).
                ('r2/10/meter/00_auto.png', 'meter', 'noon', (140, 140, 140), {'ev': 'auto'}),
                ('r2/10/meter/01_ev1.png', 'meter', 'noon', (142, 142, 142), {'ev': 1.0}),
                ('r2/10/meter/02_ev2.png', 'meter', 'noon', (210, 210, 210), {'ev': 2.0}),
                # LOD run.
                ('r2/10/lod/00_l0.png', 'lod', 'noon', (120, 120, 120),
                 {'level': 0, 'assets': ['SK_SJ2_10_Scribe'], 'camera': g_cam}),
                ('r2/10/lod/01_l1.png', 'lod', 'noon', (120, 120, 120),
                 {'level': 1, 'assets': ['SK_SJ2_10_Scribe'], 'camera': g_cam}),
                # Turn, bald (9 cols), light_spin (8 fps), and approach (15 fps + approach.json).
                ('r2/10/turn/00.png', 'turn', 'noon', (110, 110, 110), {}),
                ('r2/10/turn/01.png', 'turn', 'noon', (120, 120, 120), {}),
                ('r2/10/bald/00.png', 'bald', 'noon', (130, 130, 130), {}),
                ('r2/10/bald/01.png', 'bald', 'noon', (140, 140, 140), {}),
                ('r2/10/light_spin/00.png', 'light', 'noon', (100, 110, 120), {}),
                ('r2/10/light_spin/01.png', 'light', 'noon', (150, 140, 130), {}),
                ('r2/10/approach/00.png', 'approach', 'noon', (80, 90, 100),
                 {'level': 1, 'assets': ['SK_SJ2_10_Scribe'], 'camera': g_cam}),
                ('r2/10/approach/01.png', 'approach', 'noon', (120, 95, 105),
                 {'level': 1, 'assets': ['SK_SJ2_10_Scribe'], 'camera': g_cam}),
                ('r2/10/approach/02.png', 'approach', 'noon', (190, 175, 160),
                 {'level': 0, 'assets': ['SK_SJ2_10_Scribe'], 'camera': g_cam}),
            ]
            shots_list = []
            for rel, view, state, col, extra in shot_specs:
                _save_rgb(shots_dir / rel, col, (80, 45) if 'lod' in rel or 'approach' in rel else (48, 36))
                shots_list.append({'file': rel, 'view': view, 'state': state, **extra})

            rec_path = work / 'engine' / 'record_demo.json'
            rec_path.write_text(json.dumps({'shots': shots_list, 'spots': {'noon': {'card': [128, 128, 128]}}}),
                                encoding='utf-8')
            empty_rec = work / 'engine' / 'record_noskin.json'
            empty_rec.write_text(json.dumps({'shots': [shots_list[4]]}), encoding='utf-8')

            grid_calls: dict[str, tuple[int, int]] = {}
            moving_calls: dict[str, int] = {}
            real_grid, real_moving = boards.grid, boards.moving

            def _compact_grid(paths, dest, columns, width, names=None, crop=None):
                grid_calls[dest.name] = (columns, width)
                return real_grid(paths, dest, columns, min(width, 48), names=names, crop=crop)

            def _compact_moving(paths, dest, fps, width=640):
                moving_calls[dest.name] = fps
                return real_moving(paths, dest, fps, width=min(width, 48))

            buf = io.StringIO()
            with (
                mock.patch.object(core, 'WORK', work),
                mock.patch.object(core, 'PINNED_ART', p_art),
                mock.patch.object(boards, 'SHOTS', shots_dir),
                mock.patch.object(boards, 'grid', side_effect=_compact_grid),
                mock.patch.object(boards, 'moving', side_effect=_compact_moving),
                contextlib.redirect_stdout(buf),
            ):
                made = boards.make(rec_path)
                made_noskin = boards.make(empty_rec)

            names = {p.name for p in made}
            self.assertIn('board_all.jpg', names)
            self.assertIn('board_all_grey.jpg', names)
            self.assertIn('board_portrait.jpg', names)
            self.assertNotIn('board_face.jpg', names)
            self.assertIn('skin_demo.json', names)
            self.assertIn('lod.json', names)
            self.assertIn('board_turn.jpg', names)
            self.assertIn('board_bald.jpg', names)
            self.assertIn('light_spin.webp', names)
            self.assertIn('approach.webp', names)
            self.assertIn('approach.json', names)
            self.assertIn('noon: the game meters EV 1.0', buf.getvalue())

            self.assertEqual(grid_calls['board_all.jpg'], (2, 1280))
            self.assertEqual(grid_calls['board_portrait.jpg'], (4, 720))
            self.assertEqual(grid_calls['board_turn.jpg'], (2, 480))
            self.assertEqual(grid_calls['board_bald.jpg'], (9, 420))
            self.assertEqual(moving_calls['light_spin.webp'], 8)
            self.assertEqual(moving_calls['approach.webp'], 15)

            with Image.open(shots_dir / 'r2' / '10' / 'light_spin.webp') as im:
                im.seek(0)
                im.load()
                self.assertEqual(im.info.get('duration'), round(1000 / 8))
            with Image.open(shots_dir / 'r2' / '10' / 'approach.webp') as im:
                im.seek(0)
                im.load()
                self.assertEqual(im.info.get('duration'), round(1000 / 15))

            self.assertEqual(made_noskin, [])


class TestEnginePairs(unittest.TestCase):
    """Covers engine/pairs.py comparison sheet cropping, aside offsets, tall mode, and CLI."""

    def test_sheet_crop_aside_tall_and_portrait_source(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            shots_dir = root / 'shots'
            out_dir = root / 'pairs'
            # Wide 90x30 image with 3 vertical bands: left=red, middle=green, right=blue.
            wide = np.zeros((30, 90, 3), dtype=np.uint8)
            wide[:, :30] = (230, 20, 20)
            wide[:, 30:60] = (20, 230, 20)
            wide[:, 60:] = (20, 20, 230)
            shots_dir.mkdir(parents=True)
            Image.fromarray(wide).save(shots_dir / 'wide.png')
            _save_rgb(shots_dir / 'sq.png', (180, 140, 60), (30, 30))

            buf = io.StringIO()
            with (
                mock.patch.object(pairs, 'SHOTS', shots_dir),
                mock.patch.object(pairs, 'OUT', out_dir),
                contextlib.redirect_stdout(buf),
            ):
                pairs.sheet('center', [[('c', 'wide.png')]], size=40, aside=0.0)
                pairs.sheet('left', [[('l', 'wide.png')]], size=40, aside=0.33)
                pairs.sheet('tall', [[('t', 'wide.png'), ('s', 'sq.png')]], size=60, tall=24)

            with Image.open(out_dir / 'center.jpg') as im:
                self.assertEqual(im.size, (40, 40))
                mid = np.asarray(im)[28:, :, :]
                self.assertGreater(float(mid[..., 1].mean()), float(mid[..., 0].mean()))

            with Image.open(out_dir / 'left.jpg') as im:
                self.assertEqual(im.size, (40, 40))
                mid = np.asarray(im)[28:, :, :]
                self.assertGreater(float(mid[..., 0].mean()), float(mid[..., 1].mean()))

            with Image.open(out_dir / 'tall.jpg') as im:
                self.assertEqual(im.size, (120, 24))
                # Left tile keeps full uncropped red/green/blue bands.
                arr = np.asarray(im)
                self.assertGreater(int(arr[20, 5, 0]), 150)
                self.assertGreater(int(arr[20, 55, 2]), 150)

    def _populate_pair_shots(
        self, shots_dir: Path, pid: int, source: str, include_bind: bool, include_beside: bool = True,
    ) -> None:
        kind = 'new' if source == 'r2' else 'plain'
        folder = shots_dir / source / f'{pid:02d}'
        folder.mkdir(parents=True, exist_ok=True)
        sq_buf = io.BytesIO()
        Image.new('RGB', (16, 16), (140, 125, 110)).save(sq_buf, format='PNG', compress_level=0)
        sq_bytes = sq_buf.getvalue()
        wide_buf = io.BytesIO()
        Image.new('RGB', (32, 16), (110, 125, 135)).save(wide_buf, format='PNG', compress_level=0)
        wide_bytes = wide_buf.getvalue()
        for state in pairs.STATES:
            (folder / f'portrait_{state}_{kind}.png').write_bytes(sq_bytes)
            (folder / f'shoulder_2m_{state}.png').write_bytes(wide_bytes)
        if include_bind:
            (folder / 'bind_front.png').write_bytes(sq_bytes)
            (folder / 'bind_portrait.png').write_bytes(sq_bytes)
        if include_beside:
            for state in ('shade', 'noon'):
                (folder / f'face_{state}_{kind}.png').write_bytes(sq_bytes)
                for view in ('hair', 'hair_side', 'hair_back'):
                    (folder / f'{view}_{state}.png').write_bytes(sq_bytes)
            (folder / 'eyes_shade.png').write_bytes(wide_bytes)
            for v in ('face_34_shade', 'face_l_shade', 'face_r_shade'):
                (folder / f'{v}.png').write_bytes(sq_bytes)

    def test_main_standard_beside_and_cli_error(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            shots_dir = root / 'shots'
            out_dir = root / 'pairs'
            self._populate_pair_shots(shots_dir, 10, 'r2', include_bind=True, include_beside=True)
            self._populate_pair_shots(shots_dir, 10, 'pinned', include_bind=True, include_beside=False)
            self._populate_pair_shots(shots_dir, 19, 'r2', include_bind=False, include_beside=False)
            self._populate_pair_shots(shots_dir, 19, 'pinned', include_bind=False, include_beside=False)
            self._populate_pair_shots(shots_dir, 25, 'pinned', include_bind=False, include_beside=True)

            recorded: dict[str, tuple] = {}
            real_sheet = pairs.sheet

            def _scaled_sheet(name, rows, size, aside=0.0, tall=None):
                recorded[name] = (len(rows), max(map(len, rows)), size, aside, tall)
                return real_sheet(name, rows, max(20, size // 40), aside, max(16, tall // 40) if tall else None)

            buf = io.StringIO()
            with (
                mock.patch.object(pairs, 'SHOTS', shots_dir),
                mock.patch.object(pairs, 'OUT', out_dir),
                mock.patch.object(pairs, 'sheet', side_effect=_scaled_sheet),
                contextlib.redirect_stdout(buf),
            ):
                # Standard mode with bind (10) and without bind (19).
                with mock.patch.object(sys, 'argv', ['pairs.py', '10', '19']):
                    pairs.main()
                # Beside mode comparing 10 against Hua Yan (25).
                with mock.patch.object(sys, 'argv', ['pairs.py', '10', '--beside', '25']):
                    pairs.main()

            self.assertEqual(recorded['10_four_lights'], (2, 4, 960, 0.0, None))
            self.assertEqual(recorded['10_in_game_2m'], (2, 4, 960, 0.2, None))
            self.assertEqual(recorded['10_bind'], (1, 4, 1200, 0.0, None))
            self.assertEqual(recorded['19_four_lights'], (2, 4, 960, 0.0, None))
            self.assertEqual(recorded['19_in_game_2m'], (2, 4, 960, 0.2, None))
            self.assertNotIn('19_bind', recorded)
            self.assertFalse((out_dir / '19_bind.jpg').is_file())
            self.assertEqual(recorded['10_beside_25_face'], (2, 2, 960, 0.0, None))
            self.assertEqual(recorded['10_beside_25_eyes'], (2, 1, 1600, 0.0, 800))
            self.assertEqual(recorded['10_beside_25_hair'], (2, 6, 960, 0.0, None))
            self.assertEqual(recorded['10_beside_25_finish'], (2, 3, 960, 0.0, None))
            for sheet_name in recorded:
                self.assertTrue((out_dir / f'{sheet_name}.jpg').is_file())

            err = io.StringIO()
            with (
                mock.patch.object(sys, 'argv', ['pairs.py']),
                contextlib.redirect_stderr(err),
                self.assertRaises(SystemExit) as cm,
            ):
                pairs.main()
            self.assertEqual(cm.exception.code, 2)


if __name__ == '__main__':
    unittest.main()
