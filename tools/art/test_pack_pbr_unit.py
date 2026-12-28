#!/usr/bin/env python3
"""Fast, zero-LFS unit tests for tools/art/pack_pbr_maps.py.

Uses synthetic in-memory/TemporaryDirectory() numpy/PIL/fontTools fixtures so
all PBR math, delighting, seamless repair, atlas packing, procedural maps,
Shuangjin city packing, caching, and CLI branches run offline in <=5 seconds.
"""

from __future__ import annotations

import io
import math
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import numpy as np
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from PIL import Image

_ART_DIR = str(Path(__file__).resolve().parent)
if _ART_DIR not in sys.path:
    sys.path.insert(0, _ART_DIR)

import pack_pbr_maps as pbr  # noqa: E402

_ORIG_IMAGE_SAVE = Image.Image.save


def _fast_periodic_field(shape: tuple[int, int], freq: int | tuple[int, int], seed: int) -> np.ndarray:
    """Fast 4-way periodic smooth field in [0, 1] for full-size procedural generator smoke runs."""
    h, w = shape
    phi = (seed % 97) * 0.13
    fy = max(1, (freq if isinstance(freq, int) else freq[0]) % 5 + 1)
    fx = max(1, (freq if isinstance(freq, int) else freq[1]) % 5 + 1)
    y = np.sin(np.linspace(0.0, 2.0 * math.pi * fy, h, endpoint=False, dtype=np.float32) + phi)
    x = np.cos(np.linspace(0.0, 2.0 * math.pi * fx, w, endpoint=False, dtype=np.float32) - phi)
    return (0.5 + 0.25 * (y[:, None] + x[None, :])).astype(np.float32)


def _fast_normalize_01(arr: np.ndarray, _p_lo: float = 0.5, _p_hi: float = 99.5) -> np.ndarray:
    lo = float(arr.min())
    hi = float(arr.max())
    if hi <= lo + 1e-6:
        return np.full_like(arr, 0.5, dtype=np.float32)
    return ((arr - lo) / (hi - lo)).astype(np.float32)


def _fast_png_save(self: Image.Image, fp: object, format: str | None = None, **params: object) -> None:
    if format == "PNG" or (isinstance(fp, (str, Path)) and str(fp).lower().endswith(".png")):
        params["compress_level"] = 0
    _ORIG_IMAGE_SAVE(self, fp, format=format, **params)


def _make_wave_height(h: int, w: int) -> np.ndarray:
    yy = np.linspace(0.0, 2.0 * math.pi, h, endpoint=False, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 2.0 * math.pi, w, endpoint=False, dtype=np.float32)[None, :]
    wave = 0.5 + 0.25 * np.sin(xx) * np.cos(yy) + 0.15 * np.sin(2.0 * xx + 3.0 * yy)
    return np.clip(wave, 0.0, 1.0).astype(np.float32)


def _make_textured_rgb(h: int, w: int, seed: int = 7) -> np.ndarray:
    return np.random.default_rng(seed).integers(85, 165, size=(h, w, 3), dtype=np.uint8)


def _make_spec(
    name: str = "T_Test",
    size: tuple[int, int] = (64, 64),
    albedo_mode: str | None = "RGB",
    **overrides: object,
) -> pbr.PbrMaterialSpec:
    defaults: dict[str, object] = {
        "name": name,
        "src_subdir": "Environment/Ground",
        "dst_subdir": "Ground",
        "size": size,
        "albedo_mode": albedo_mode,
        "emit_albedo": albedo_mode is not None,
        "emit_normal": True,
        "emit_orm": True,
        "seamless": True,
        "normal_strength": 8.0,
        "ao_strength": 0.55,
        "ao_min": 0.35,
        "rough_min": 0.50,
        "rough_max": 0.90,
        "repair_seed": 13001,
    }
    defaults.update(overrides)
    return pbr.PbrMaterialSpec(**defaults)  # type: ignore[arg-type]


def _write_minimal_ttf(path: Path, codepoints: list[int], add_fvar: bool = False) -> None:
    """Build a tiny valid static (or mock-variable) TrueType font file."""
    fb = FontBuilder(1000, isTTF=True)
    glyph_names = [".notdef"] + [f"g{cp:04x}" for cp in codepoints]
    fb.setupGlyphOrder(glyph_names)
    fb.setupCharacterMap({cp: f"g{cp:04x}" for cp in codepoints})

    pen = TTGlyphPen(None)
    pen.moveTo((100, 0))
    pen.lineTo((400, 0))
    pen.lineTo((400, 700))
    pen.lineTo((100, 700))
    pen.closePath()
    rect = pen.glyph()
    empty = TTGlyphPen(None).glyph()

    fb.setupGlyf({name: (empty if name == ".notdef" else rect) for name in glyph_names})
    fb.setupHorizontalMetrics({name: (500, 100) for name in glyph_names})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": "MurimTest", "styleName": "Regular"})
    fb.setupOS2()
    fb.setupPost()
    if add_fvar:
        fb.setupFvar([("wght", 400, 400, 700, "Weight")], [])
    path.parent.mkdir(parents=True, exist_ok=True)
    fb.save(str(path))


def _required_font_codepoints() -> list[int]:
    return list(range(0x0020, 0x007F)) + list(pbr.REQUIRED_EXTRA_CODEPOINTS)


class TestCoreNormalAoDelight(unittest.TestCase):
    """Cover DirectX normal derivation, horizon AO, lamina transmission, and delighting."""

    def test_height_to_directx_normal_seamless_nonseamless_and_edge_polish(self) -> None:
        yy, xx = np.mgrid[0:32, 0:32]
        h_bump = np.exp(-(((xx - 16.0) ** 2 + (yy - 16.0) ** 2) / 36.0)).astype(np.float32)

        n_clamp = pbr.height_to_directx_normal(h_bump, strength=10.0, seamless=False)
        self.assertEqual(n_clamp.shape, (32, 32, 3))
        self.assertGreater(float(n_clamp[..., 2].mean()), 180.0)
        self.assertLess(int(n_clamp[12, 16, 1]), 128)
        self.assertGreater(int(n_clamp[20, 16, 1]), 128)

        n_wrap = pbr.height_to_directx_normal(_make_wave_height(32, 32), strength=8.0, seamless=True)
        lr, tb = pbr._edge_seam_rmse(n_wrap)
        self.assertLess(max(lr, tb), 9.0)

        h_disc = np.zeros((32, 32), dtype=np.float32)
        h_disc[:, :16] = np.linspace(0.0, 1.0, 16, dtype=np.float32)[None, :]
        n_pol = pbr.height_to_directx_normal(h_disc, strength=40.0, seamless=True, sigmas=(0.5,), weights=(1.0,))
        self.assertGreater(float(n_pol[..., 2].mean()), 150.0)

    def test_horizon_ao_and_lamina_transmission(self) -> None:
        h = np.full((32, 32), 0.8, dtype=np.float32)
        h[12:20, 12:20] = 0.1
        ao_s = pbr.compute_horizon_ao(h, seamless=True, radii=(2, 5))
        ao_c = pbr.compute_horizon_ao(h, seamless=False, radii=(2, 5))
        self.assertLess(float(ao_s[16, 16]), float(ao_s[2, 2]))
        self.assertLess(float(ao_c[16, 16]), float(ao_c[2, 2]))

        rgb = np.zeros((32, 32, 3), dtype=np.float32)
        rgb[:16, :16] = (0.20, 0.65, 0.18)
        rgb[:16, 16:] = (0.90, 0.72, 0.78)
        rgb[16:, :16] = (0.35, 0.22, 0.12)
        rgb[16:, 16:] = (0.08, 0.07, 0.06)
        mask = np.ones((32, 32), dtype=bool)
        mask[:, -4:] = False
        trans = pbr.compute_leaf_lamina_transmission(rgb, opaque_mask=mask, height=h)
        self.assertGreater(float(trans[8, 8]), 0.30)
        self.assertGreater(float(trans[8, 20]), 0.20)
        self.assertEqual(float(trans[24, 8]), 0.0)
        self.assertEqual(pbr.compute_leaf_lamina_transmission(rgb, opaque_mask=None, height=None).shape, (32, 32))

    def test_delight_dielectric_albedo_all_branches(self) -> None:
        img = np.full((64, 64, 3), 130, dtype=np.uint8)
        img[:32, :] = 185
        img[32:, :] = 95
        img[40:56, 8:24] = (3, 4, 2)
        img[4:12, 4:12] = (252, 250, 248)
        out1, ao_t1, stats1 = pbr.delight_dielectric_albedo(img, seamless=True)
        self.assertGreaterEqual(stats1["p05"], 32.0)
        self.assertLessEqual(stats1["p95"], 238.0)
        self.assertLess(float(ao_t1[48, 16]), 0.9)
        self.assertEqual(out1.dtype, np.uint8)

        # Low TB bias (<=4%) & no <12 pixels
        out2, _, _ = pbr.delight_dielectric_albedo(np.full((32, 32, 3), 120, dtype=np.uint8), seamless=True)
        self.assertEqual(out2.shape, (32, 32, 3))

        # High-saturation pure blue clips at 255 -> lum_after ~18.4 < 33.5 -> triggers uniform p05 boost
        sat_blue = np.full((32, 32, 3), (0, 0, 250), dtype=np.uint8)
        out3, _, stats3 = pbr.delight_dielectric_albedo(sat_blue, seamless=False)
        self.assertGreater(stats3["p05"], 18.5)
        self.assertEqual(out3.dtype, np.uint8)

        # Bright white surface above and below 235 threshold
        bright_hi = np.full((32, 32, 3), 248, dtype=np.uint8)
        bright_hi[:16, :] = 230
        _, _, stats_whi = pbr.delight_dielectric_albedo(bright_hi, seamless=True, bright_white_surface=True)
        self.assertLessEqual(stats_whi["p95"], 237.0)

        out_wlo, _, _ = pbr.delight_dielectric_albedo(
            np.full((32, 32, 3), 210, dtype=np.uint8), seamless=False, bright_white_surface=True
        )
        self.assertLessEqual(int(out_wlo.max()), 236)


class TestSeamlessRepairAndOrm(unittest.TestCase):
    """Cover autocorr/mirror, DP quilting, multipatch anti-repeat, ORM, and foliage atlases."""

    def test_autocorr_quilt_multipatch_and_repair_branches(self) -> None:
        self.assertEqual(pbr.compute_autocorr_and_mirror(np.full((32, 32), 128.0)), (0.0, 0.0))

        # 1. DP border quilt on 192x192 tile with sharp interior + flat 76px border
        rng = np.random.default_rng(101)
        tile_blur = np.full((192, 192, 3), 128, dtype=np.uint8)
        tile_blur[76:116, 76:116] = rng.integers(60, 200, size=(40, 40, 3), dtype=np.uint8)
        h_blur = np.full((192, 192), 0.5, dtype=np.float32)
        h_blur[76:116, 76:116] = rng.random((40, 40), dtype=np.float32)
        rgb_q, h_q, _, note_q = pbr.repair_seamless_tile_pair(
            tile_blur, h_blur, None, _make_spec("T_Ground_Blur", size=(192, 192))
        )
        self.assertIn("dp_quilt", note_q)
        self.assertEqual(rgb_q.shape, (192, 192, 3))
        self.assertIsNotNone(h_q)

        rgb_noh, h_noh = pbr._repair_border_seam_blur_quilt(tile_blur.astype(np.float32), None, crop_px=8, overlap_px=16)
        self.assertEqual(rgb_noh.shape, (192, 192, 3))
        self.assertIsNone(h_noh)

        # 2. Rigid multipatch on 2x2 repeating tile (with height_idx, alpha_idx, and luminance fallback)
        rng2 = np.random.default_rng(202)
        rep = np.tile(rng2.integers(60, 200, size=(32, 32, 3), dtype=np.uint8), (2, 2, 1))
        h_rep = np.tile(rng2.random((32, 32), dtype=np.float32), (2, 2))
        alpha_rep = np.tile(rng2.integers(50, 220, size=(32, 32), dtype=np.uint8), (2, 2))
        _, h_out, _, note_h = pbr.repair_seamless_tile_pair(
            rep, h_rep, None, _make_spec("T_Rep_H", size=(64, 64), is_vertical_bark=False)
        )
        self.assertIn("rigid_multipatch", note_h)
        self.assertIsNotNone(h_out)

        _, _, a_b, note_b = pbr.repair_seamless_tile_pair(
            rep, None, alpha_rep, _make_spec("T_Bark_Rep", size=(64, 64), is_vertical_bark=True)
        )
        self.assertIn("rigid_multipatch", note_b)
        self.assertIsNotNone(a_b)

        mp_lum = pbr._rigid_multipatch_anti_repeat(rep.astype(np.float32), None, None, seed=55, is_vertical_bark=False)
        self.assertEqual(mp_lum.shape, (64, 64, 3))

        # 3. Edge-polish-only branch
        sharp = rng2.integers(70, 190, size=(64, 64, 3), dtype=np.uint8)
        sharp[:, 0] = 20
        sharp[:, -1] = 240
        _, _, _, note_e = pbr.repair_seamless_tile_pair(sharp, None, None, _make_spec("T_Edge", size=(64, 64)))
        self.assertIn("edge_polish", note_e)

    def test_derive_orm_and_cutout_helpers(self) -> None:
        h = _make_wave_height(64, 64)
        rgb = _make_textured_rgb(64, 64).astype(np.float32) / 255.0
        ao_t = np.full((64, 64), 0.85, dtype=np.float32)

        h_edge = h.copy()
        h_edge[:, 0] = 0.0
        h_edge[:, -1] = 1.0
        orm_s = pbr.derive_orm(h_edge, None, _make_spec(seamless=True), shadow_ao_transfer=ao_t)
        self.assertEqual(int(orm_s[..., 2].max()), 0)

        mask = np.zeros((64, 64), dtype=bool)
        mask[8:56, 8:56] = True
        rgb_leaf = rgb.copy()
        rgb_leaf[:32, :32] = (0.15, 0.72, 0.15)
        spec_debris = _make_spec(
            seamless=False, debris_quadrant_roughness=True, encode_lamina_transmission=True, bamboo_culm_gloss=True
        )
        orm_d = pbr.derive_orm(h, rgb_leaf, spec_debris, opaque_mask=mask)
        self.assertGreater(int(orm_d[16, 16, 2]), 0)
        self.assertEqual(int(orm_d[48, 48, 2]), 0)

        orm_l = pbr.derive_orm(h, rgb_leaf, _make_spec(seamless=False, encode_lamina_transmission=True), opaque_mask=mask)
        self.assertGreater(int(orm_l[16, 16, 2]), 0)

        self.assertTrue(np.array_equal(pbr._prepare_cutout_height(h, np.ones((64, 64), dtype=bool)), h))
        self.assertEqual(pbr._prepare_cutout_height(h, mask).shape, (64, 64))
        self.assertTrue(np.array_equal(pbr._dilate_nearest_2d(h, np.ones((64, 64), dtype=bool)), h))

        rgb_only = np.zeros((16, 16, 3), dtype=np.uint8)
        self.assertFalse(pbr._dilate_cutout_transparent_rgb(rgb_only)[1])
        self.assertFalse(pbr._dilate_transparent_rgb_if_blue_bleed(rgb_only)[1])

        opaque_rgba = np.full((16, 16, 4), 255, dtype=np.uint8)
        self.assertFalse(pbr._dilate_cutout_transparent_rgb(opaque_rgba)[1])
        self.assertFalse(pbr._dilate_transparent_rgb_if_blue_bleed(opaque_rgba)[1])

        warm_cut = np.zeros((16, 16, 4), dtype=np.uint8)
        warm_cut[..., :3] = (40, 90, 30)
        warm_cut[4:12, 4:12, 3] = 255
        self.assertFalse(pbr._dilate_transparent_rgb_if_blue_bleed(warm_cut)[1])

        blue_cut = np.zeros((16, 16, 4), dtype=np.uint8)
        blue_cut[..., :3] = (20, 40, 200)
        blue_cut[4:12, 4:12] = (50, 120, 40, 255)
        dilated_b, did_dil = pbr._dilate_transparent_rgb_if_blue_bleed(blue_cut)
        self.assertTrue(did_dil)
        self.assertEqual(tuple(dilated_b[0, 0, :3]), (50, 120, 40))

    def test_pine_and_bamboo_atlas_packing_and_validation(self) -> None:
        h_empty, op_empty = pbr._derive_cutout_foliage_height(
            np.zeros((32, 32, 3), dtype=np.float32), np.zeros((32, 32), dtype=np.float32)
        )
        self.assertFalse(np.any(op_empty))
        self.assertEqual(h_empty.shape, (32, 32))

        pine = np.zeros((64, 64, 4), dtype=np.uint8)
        pine[..., :3] = (50, 95, 45)
        for qy in (0, 32):
            for qx in (0, 32):
                pine[qy + 4 : qy + 28, qx + 4 : qx + 28] = (55, 115, 45, 255)
        pine[10:18, 10:18] = (110, 75, 45, 255)
        self.assertIn("fill TL=", pbr._validate_remediated_foliage_atlas("T_Leaf_Pine", pine))
        n_pine, orm_pine = pbr.pack_pine_atlas_maps(
            pine, _make_spec("T_Leaf_Pine", size=(64, 64), seamless=False), shadow_ao_transfer=np.ones((64, 64), np.float32)
        )
        self.assertEqual((n_pine.shape, orm_pine.shape), ((64, 64, 3), (64, 64, 3)))

        bamboo = np.zeros((64, 64, 4), dtype=np.uint8)
        bamboo[..., :3] = (45, 100, 40)
        bamboo[:, :16] = (65, 125, 55, 255)
        bamboo[10:13, :16] = (180, 165, 120, 255)
        bamboo[4:18, 22:56] = (55, 130, 50, 255)
        bamboo[24:40, 22:56] = (55, 130, 50, 255)
        bamboo[46:60, 22:56] = (55, 130, 50, 255)
        self.assertIn("culm=100.0%", pbr._validate_remediated_foliage_atlas("T_Bamboo_CulmLeaf", bamboo))
        n_bam, orm_bam = pbr.pack_bamboo_atlas_maps(
            bamboo,
            _make_spec("T_Bamboo_CulmLeaf", size=(64, 64), seamless=False),
            shadow_ao_transfer=np.ones((64, 64), np.float32),
        )
        self.assertEqual(n_bam.shape, (64, 64, 3))
        self.assertEqual(int(orm_bam[:, :16, 2].max()), 0)

        self.assertEqual(pbr._validate_remediated_foliage_atlas("T_Other", pine), "ok")
        bad_blue = pine.copy()
        bad_blue[pine[..., 3] == 0, :3] = (10, 10, 200)
        with self.assertRaisesRegex(ValueError, "blue-fringe"):
            pbr._validate_remediated_foliage_atlas("T_Leaf_Pine", bad_blue)

        sparse_pine = pine.copy()
        sparse_pine[:32, :32, 3] = 0
        with self.assertRaisesRegex(ValueError, "quadrant opaque fill"):
            pbr._validate_remediated_foliage_atlas("T_Leaf_Pine", sparse_pine)

        bad_culm = bamboo.copy()
        bad_culm[:8, :16, 3] = 0
        with self.assertRaisesRegex(ValueError, "culm strip fill"):
            pbr._validate_remediated_foliage_atlas("T_Bamboo_CulmLeaf", bad_culm)

        bad_spray = bamboo.copy()
        bad_spray[:20, 16:, 3] = 0
        with self.assertRaisesRegex(ValueError, "spray opaque fill"):
            pbr._validate_remediated_foliage_atlas("T_Bamboo_CulmLeaf", bad_spray)


class TestProceduralValidationAndStaging(unittest.TestCase):
    """Cover periodic noise primitives, validators, previews, fonts, cleanup, and cache I/O."""

    def test_periodic_noise_primitives_and_validators(self) -> None:
        fbm = pbr._periodic_fbm((32, 32), (2, 2), octaves=3, persistence=0.5, seed=42)
        worley = pbr._periodic_worley((32, 32), cells=4, seed=43)
        ux = np.linspace(0.0, 1.0, 32, endpoint=False, dtype=np.float32)[None, :]
        uy = np.linspace(0.0, 1.0, 32, endpoint=False, dtype=np.float32)[:, None]
        self.assertEqual(pbr._warp_sample_periodic(fbm, ux + 0.1 * worley, uy).shape, (32, 32))
        self.assertTrue(np.array_equal(pbr._periodic_gaussian_blur(fbm, 0.0), fbm))
        self.assertEqual(pbr._periodic_gaussian_blur(fbm, 1.5).shape, (32, 32))
        self.assertTrue(np.allclose(pbr._normalize_01(np.full((8, 8), 3.0, np.float32)), 0.5))
        self.assertGreaterEqual(float(pbr._normalize_01(fbm).max()), 0.99)

        with self.assertRaisesRegex(ValueError, "blue mean"):
            pbr._validate_normal_map(np.full((16, 16, 3), (128, 128, 100), dtype=np.uint8), "bad_n.png")

        bad_seam = np.zeros((16, 16, 3), dtype=np.uint8)
        bad_seam[:, -1] = 200
        with self.assertRaisesRegex(ValueError, "seamless edge RMSE"):
            pbr._validate_seamless(bad_seam, "bad.png")
        with self.assertRaisesRegex(ValueError, "seamless LR RGB"):
            pbr._validate_seamless_lr(bad_seam, "bad.png")

        bad_alpha_seam = np.full((16, 16, 4), (100, 100, 100, 0), dtype=np.uint8)
        bad_alpha_seam[:, -1, 3] = 255
        with self.assertRaisesRegex(ValueError, "seamless alpha edge RMSE"):
            pbr._validate_seamless(bad_alpha_seam, "bad_a.png")
        with self.assertRaisesRegex(ValueError, "seamless LR alpha"):
            pbr._validate_seamless_lr(bad_alpha_seam, "bad_a.png")

    def test_loaders_copy_previews_fonts_cleanup_and_cache(self) -> None:
        with tempfile.TemporaryDirectory() as td, mock.patch.object(Image.Image, "save", _fast_png_save):
            root = Path(td)
            with self.assertRaises(FileNotFoundError):
                pbr._load_height_u8(root / "missing_h.png", (16, 16))
            with self.assertRaises(FileNotFoundError):
                pbr._load_albedo_source(root / "missing_d.png", (16, 16), "RGB")

            small_rgb = root / "small_rgb.png"
            Image.new("RGB", (8, 8), (100, 120, 140)).save(small_rgb)
            with self.assertRaisesRegex(ValueError, "size"):
                pbr._load_height_u8(small_rgb, (16, 16))
            with self.assertRaisesRegex(ValueError, "size"):
                pbr._load_albedo_source(small_rgb, (16, 16), "RGB")
            with self.assertRaisesRegex(ValueError, "mode"):
                pbr._load_albedo_source(small_rgb, (8, 8), "RGBA")

            with self.assertRaises(FileNotFoundError):
                pbr._validate_and_copy_png(root / "no.png", root / "out.png", (8, 8), "RGB")
            with self.assertRaisesRegex(ValueError, "size"):
                pbr._validate_and_copy_png(small_rgb, root / "out.png", (16, 16), "RGB")
            with self.assertRaisesRegex(ValueError, "mode"):
                pbr._validate_and_copy_png(small_rgb, root / "out.png", (8, 8), "RGBA")
            pbr._validate_and_copy_png(small_rgb, root / "copied.png", (8, 8), "RGB", seamless=True)

            cut = np.zeros((16, 16, 4), dtype=np.uint8)
            cut[4:12, 4:12] = (50, 120, 40, 255)
            cut_src = root / "cut.png"
            pbr._save_png(cut, cut_src, "RGBA")
            dil = pbr._validate_and_copy_png(cut_src, root / "cut_dst.png", (16, 16), "RGBA", dilate_cutout_rgb=True)
            self.assertEqual(tuple(dil[0, 0, :3]), (50, 120, 40))

            # Preview sheets: seamless with None albedo (_tile_2x2(None)) + cutout RGBA with None normal
            n16 = np.full((16, 16, 3), (128, 128, 255), dtype=np.uint8)
            orm16 = np.full((16, 16, 3), (200, 180, 100), dtype=np.uint8)
            p1 = pbr._write_pbr_preview_sheet(root / "prev", "T_W", None, None, n16, orm16, seamless=True)
            p2 = pbr._write_pbr_preview_sheet(root / "prev", "T_C", cut, cut, None, orm16, seamless=False)
            self.assertTrue(p1.is_file() and p2.is_file())

            # Fonts validation & staging
            f_src = root / "fonts_src"
            f_dst = root / "fonts_dst"
            with mock.patch.object(pbr, "FONT_STEMS", ("MurimBody",)):
                with self.assertRaises(FileNotFoundError):
                    pbr._validate_and_stage_fonts(f_src, f_dst)
                _write_minimal_ttf(f_src / "MurimBody.ttf", [0x0020, 0x0041], add_fvar=True)
                with self.assertRaises(FileNotFoundError):
                    pbr._validate_and_stage_fonts(f_src, f_dst)
                (f_src / "MurimBody-LICENSE.txt").write_text("OFL 1.1\n", encoding="utf-8")

                with self.assertRaisesRegex(ValueError, "variable font"):
                    pbr._validate_and_stage_fonts(f_src, f_dst)

                _write_minimal_ttf(f_src / "MurimBody.ttf", [0x0020, 0x0041])
                with self.assertRaisesRegex(ValueError, "missing ASCII"):
                    pbr._validate_and_stage_fonts(f_src, f_dst)

                _write_minimal_ttf(f_src / "MurimBody.ttf", list(range(0x0020, 0x007F)))
                with self.assertRaisesRegex(ValueError, "missing required codepoints"):
                    pbr._validate_and_stage_fonts(f_src, f_dst)

                _write_minimal_ttf(f_src / "MurimBody.ttf", _required_font_codepoints())
                staged = pbr._validate_and_stage_fonts(f_src, f_dst)
                self.assertEqual(staged, ["MurimBody.ttf", "MurimBody-LICENSE.txt"])

            # Legacy cleanup & cache I/O
            stg_tex = root / "Staging" / "Textures"
            (stg_tex / "Weather").mkdir(parents=True)
            (stg_tex / "Weather" / "T_Weather_SnowBreakup.png").write_bytes(b"old")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(pbr._cleanup_legacy_textures(stg_tex, root), 1)
            self.assertFalse((stg_tex / "Weather").exists())

            cache_p = root / "cache" / "pbr_cache.json"
            self.assertEqual(pbr._load_pbr_cache(cache_p), {})
            cache_p.parent.mkdir(parents=True)
            cache_p.write_text("{bad", encoding="utf-8")
            self.assertEqual(pbr._load_pbr_cache(cache_p), {})
            pbr._save_pbr_cache(cache_p, {"T_A": "123"})
            self.assertEqual(pbr._load_pbr_cache(cache_p), {"T_A": "123"})


class TestSingleSpecAndRunPacker(unittest.TestCase):
    """Cover _process_single_pbr_spec, full run_packer (all 11 procedurals + UI), and CLI."""

    def test_process_single_pbr_spec_all_variants(self) -> None:
        with (
            tempfile.TemporaryDirectory() as td,
            mock.patch.object(Image.Image, "save", _fast_png_save),
            mock.patch.object(pbr, "_write_pbr_preview_sheet", return_value=Path("preview.png")),
        ):
            root = Path(td)
            art = root / "ArtSource" / "Concepts_2D" / "Environment" / "Ground"
            art.mkdir(parents=True)
            h_u8 = np.clip(np.rint(_make_wave_height(64, 64) * 255.0), 0, 255).astype(np.uint8)
            rgb_u8 = _make_textured_rgb(64, 64)

            # 1. Ground RGBA height-in-A + preview
            pbr._save_png(rgb_u8, art / "T_G_D.png", "RGB")
            pbr._save_png(h_u8, art / "T_G_H.png", "L")
            _, cnt1, _ = pbr._process_single_pbr_spec(
                _make_spec("T_G", pack_height_in_alpha=True), root, write_previews=True
            )
            self.assertEqual(cnt1, {"pbr_albedo": 1, "pbr_normal": 1, "pbr_orm": 1, "previews_written": 1})

            # Flat height raises ValueError (seamless=False bypasses 76px border crop on 64x64)
            pbr._save_png(np.full((64, 64), 128, dtype=np.uint8), art / "T_G_H.png", "L")
            with self.assertRaisesRegex(ValueError, "flat/degenerate"):
                pbr._process_single_pbr_spec(
                    _make_spec("T_G", seamless=False, pack_height_in_alpha=True), root, write_previews=False
                )

            # 2. Albedo-only seamless RGBA + preview (early return)
            rgba_s = np.dstack([rgb_u8, np.full((64, 64), 200, dtype=np.uint8)])
            pbr._save_png(rgba_s, art / "T_Foam_D.png", "RGBA")
            _, cnt2, _ = pbr._process_single_pbr_spec(
                _make_spec("T_Foam", albedo_mode="RGBA", emit_normal=False, emit_orm=False),
                root,
                write_previews=True,
            )
            self.assertEqual((cnt2["pbr_albedo"], cnt2["previews_written"]), (1, 1))

            # 3. Seamless RGB (no height-in-A) + dielectric B!=0 guard
            pbr._save_png(rgb_u8, art / "T_Bark_D.png", "RGB")
            pbr._save_png(h_u8, art / "T_Bark_H.png", "L")
            _, cnt3, _ = pbr._process_single_pbr_spec(_make_spec("T_Bark"), root, write_previews=False)
            self.assertEqual(cnt3["pbr_orm"], 1)
            bad_orm = np.full((64, 64, 3), (200, 180, 5), dtype=np.uint8)
            with mock.patch.object(pbr, "derive_orm", return_value=bad_orm):
                with self.assertRaisesRegex(ValueError, "B=0 metallic"):
                    pbr._process_single_pbr_spec(_make_spec("T_Bark"), root, write_previews=False)

            # 4. Normal-only water spec
            pbr._save_png(h_u8, art / "T_W_H.png", "L")
            _, cnt4, _ = pbr._process_single_pbr_spec(
                _make_spec("T_W", albedo_mode=None, emit_albedo=False, emit_normal=True, emit_orm=False),
                root,
                write_previews=False,
            )
            self.assertEqual(cnt4["pbr_normal"], 1)

            # 5. Cutout RGBA with height file + lamina transmission
            cut = np.zeros((64, 64, 4), dtype=np.uint8)
            cut[8:56, 8:56] = (60, 130, 50, 255)
            pbr._save_png(cut, art / "T_Cut_D.png", "RGBA")
            pbr._save_png(h_u8, art / "T_Cut_H.png", "L")
            _, cnt5, _ = pbr._process_single_pbr_spec(
                _make_spec("T_Cut", albedo_mode="RGBA", seamless=False, dilate_cutout_rgb=True, encode_lamina_transmission=True),
                root,
                write_previews=False,
            )
            self.assertEqual(cnt5["pbr_orm"], 1)

            # 6. albedo_height_mode: pine_atlas, bamboo_atlas, unsupported
            pine = np.zeros((64, 64, 4), dtype=np.uint8)
            pine[..., :3] = (50, 95, 45)
            for qy in (0, 32):
                for qx in (0, 32):
                    pine[qy + 4 : qy + 28, qx + 4 : qx + 28] = (55, 115, 45, 255)
            pbr._save_png(pine, art / "T_Leaf_Pine_D.png", "RGBA")
            _, cnt_p, _ = pbr._process_single_pbr_spec(
                _make_spec("T_Leaf_Pine", albedo_mode="RGBA", seamless=False, albedo_height_mode="pine_atlas"),
                root,
                write_previews=True,
            )
            self.assertEqual(cnt_p["pbr_orm"], 1)

            bam = np.zeros((64, 64, 4), dtype=np.uint8)
            bam[..., :3] = (50, 100, 45)
            bam[:, :16] = (65, 125, 55, 255)
            bam[4:18, 22:56] = (55, 130, 50, 255)
            bam[24:40, 22:56] = (55, 130, 50, 255)
            bam[46:60, 22:56] = (55, 130, 50, 255)
            pbr._save_png(bam, art / "T_Bamboo_CulmLeaf_D.png", "RGBA")
            _, cnt_b, _ = pbr._process_single_pbr_spec(
                _make_spec("T_Bamboo_CulmLeaf", albedo_mode="RGBA", seamless=False, albedo_height_mode="bamboo_atlas"),
                root,
                write_previews=False,
            )
            self.assertEqual(cnt_b["pbr_orm"], 1)

            with self.assertRaisesRegex(ValueError, "Unsupported albedo_height_mode"):
                pbr._process_single_pbr_spec(
                    _make_spec("T_Leaf_Pine", albedo_mode="RGBA", seamless=False, albedo_height_mode="bogus"),
                    root,
                    write_previews=False,
                )

    def test_run_packer_full_incremental_parallel_and_error_paths(self) -> None:
        with tempfile.TemporaryDirectory() as td, mock.patch.object(Image.Image, "save", _fast_png_save):
            root = Path(td)
            art = root / "ArtSource" / "Concepts_2D"
            g_dir = art / "Environment" / "Ground"
            g_dir.mkdir(parents=True)
            h_u8 = np.clip(np.rint(_make_wave_height(64, 64) * 255.0), 0, 255).astype(np.uint8)
            rgb_u8 = _make_textured_rgb(64, 64)
            for name in ("T_A", "T_B"):
                pbr._save_png(rgb_u8, g_dir / f"{name}_D.png", "RGB")
                pbr._save_png(h_u8, g_dir / f"{name}_H.png", "L")

            vfx_dir = art / "VFX"
            vfx_dir.mkdir(parents=True)
            pbr._save_png(np.full((32, 32, 4), (180, 140, 90, 255), dtype=np.uint8), vfx_dir / "T_VFX_One.png", "RGBA")
            v_blue = np.zeros((32, 32, 4), dtype=np.uint8)
            v_blue[..., :3] = (10, 20, 200)
            v_blue[8:24, 8:24] = (60, 120, 50, 255)
            pbr._save_png(v_blue, vfx_dir / "T_VFX_Two.png", "RGBA")

            (art / "UI" / "Panels").mkdir(parents=True)
            (art / "UI" / "Shuangjin").mkdir(parents=True)
            pbr._save_png(np.full((512, 512, 4), (220, 215, 205, 255), dtype=np.uint8), art / "UI" / "Panels" / "T_UI_ModalFrame.png", "RGBA")
            pbr._save_png(np.full((64, 64, 4), (200, 200, 200, 255), dtype=np.uint8), art / "UI" / "Shuangjin" / "T_UI_Reticle_Idle.png", "RGBA")
            _write_minimal_ttf(art / "UI" / "Fonts" / "MurimBody.ttf", _required_font_codepoints())
            (art / "UI" / "Fonts" / "MurimBody-LICENSE.txt").write_text("OFL 1.1\n", encoding="utf-8")

            tiny_specs = (_make_spec("T_A"), _make_spec("T_B"), _make_spec("T_Leaf_Pine"))
            tiny_vfx = (("T_VFX_One.png", (32, 32), "RGBA", False), ("T_VFX_Two.png", (32, 32), "RGBA", False))
            tiny_ui = (("Panels/T_UI_ModalFrame.png", (512, 512)), ("HUD/T_UI_Reticle_Idle.png", (64, 64)))

            orig_dx_normal = pbr.height_to_directx_normal

            def _fast_dx_normal(height: np.ndarray, strength: float, seamless: bool) -> np.ndarray:
                return orig_dx_normal(height, strength, seamless, sigmas=(0.8,), weights=(1.0,))

            def _fast_worley_nearest(
                shape: tuple[int, int], cells: int, _pts_y: np.ndarray, _pts_x: np.ndarray
            ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
                yy = (((np.arange(shape[0], dtype=np.int32) + 4) * cells // shape[0]) % cells)[:, None]
                xx = (((np.arange(shape[1], dtype=np.int32) + 4) * cells // shape[1]) % cells)[None, :]
                by = np.broadcast_to(yy, shape)
                bx = np.broadcast_to(xx, shape)
                return np.zeros(shape, dtype=np.float32), by, bx

            with (
                mock.patch.object(pbr, "PBR_SPECS", tiny_specs),
                mock.patch.object(pbr, "DESIGNER_VFX_SPECS", tiny_vfx),
                mock.patch.object(pbr, "UI_PNG_SPECS", tiny_ui),
                mock.patch.object(pbr, "FONT_STEMS", ("MurimBody",)),
                mock.patch.object(
                    pbr,
                    "_periodic_fbm",
                    side_effect=lambda shape, base_freq, octaves=1, persistence=0.5, seed=0: _fast_periodic_field(
                        shape, base_freq, seed
                    ),
                ),
                mock.patch.object(
                    pbr,
                    "_periodic_worley",
                    side_effect=lambda shape, cells, seed=0: _fast_periodic_field(shape, cells, seed),
                ),
                mock.patch.object(pbr, "_periodic_worley_nearest", side_effect=_fast_worley_nearest),
                mock.patch.object(pbr, "_warp_sample_periodic", side_effect=lambda field, _ux, _uy: field),
                mock.patch.object(pbr, "_periodic_gaussian_blur", side_effect=lambda arr, sigma=0.0: arr),
                mock.patch.object(pbr, "_normalize_01", side_effect=_fast_normalize_01),
                mock.patch.object(pbr, "height_to_directx_normal", side_effect=_fast_dx_normal),
                redirect_stdout(io.StringIO()),
            ):
                counts = pbr.run_packer(
                    root, include_ui=True, skip_baked_atlases=True, workers=2, incremental=True
                )
                self.assertEqual(counts["pbr_albedo"], 2)
                self.assertEqual(counts["vfx_staged"], 2)
                self.assertEqual(counts["vfx_procedural"], 11)
                self.assertEqual(counts["ui_pngs"], 2)
                self.assertEqual(counts["fonts_and_licenses"], 2)

                counts2 = pbr.run_packer(root, include_ui=False, only_names=["T_A"], workers=1, incremental=True)
                self.assertEqual(counts2["pbr_albedo"], 0)

                (root / "Saved" / "Logs" / "pbr_cache.json").unlink()
                counts3 = pbr.run_packer(root, include_ui=False, only_names=["T_A"], workers=1, incremental=True)
                self.assertEqual(counts3["pbr_albedo"], 1)

                noisy_modal = np.zeros((512, 512, 4), dtype=np.uint8)
                noisy_modal[64:256, 64:448, 0] = 255
                noisy_modal[..., 3] = 255
                pbr._save_png(noisy_modal, art / "UI" / "Panels" / "T_UI_ModalFrame.png", "RGBA")
                with self.assertRaisesRegex(ValueError, "9-slice center stretch zone"):
                    pbr.run_packer(root, include_ui=True, only_names=["T_A"], workers=1, incremental=True)

            with (
                mock.patch.object(pbr, "PBR_SPECS", ()),
                mock.patch.object(pbr, "DESIGNER_VFX_SPECS", (("Missing.png", (16, 16), "RGBA", False),)),
                redirect_stdout(io.StringIO()),
            ):
                with self.assertRaises(FileNotFoundError):
                    pbr.run_packer(root, include_ui=False)

            with (
                mock.patch.object(pbr, "PBR_SPECS", ()),
                mock.patch.object(pbr, "DESIGNER_VFX_SPECS", (("T_VFX_One.png", (64, 64), "RGBA", False),)),
                redirect_stdout(io.StringIO()),
            ):
                with self.assertRaisesRegex(ValueError, "expected"):
                    pbr.run_packer(root, include_ui=False)


class TestShuangjinCityPackerAndCli(unittest.TestCase):
    """Cover Shuangjin metals, detail/band maps, city triplets, pack_shuangjin, and CLI main()."""

    def test_city_metals_and_ui_helpers(self) -> None:
        h = np.zeros((2048, 2048), dtype=np.uint8)
        h[200:240, 200:240] = 200
        orm = np.empty((2048, 2048, 3), dtype=np.uint8)
        names = (
            "T_SJ_Joinery",
            "T_Door_HardwareTrim",
            "T_Arch_SongJoineryTrim",
            "T_Landmark_CenterpieceProps",
            "T_Interior_TextilesCeramics",
            "T_Props_StreetDressing",
            "T_Light_LanternFixtures",
            "T_Plain_Stone",
        )
        with mock.patch.object(pbr.ndimage, "binary_fill_holes", side_effect=lambda x: x):
            for name in names:
                orm[..., 0] = 200
                orm[..., 1] = 200
                orm[..., 2] = 0
                pbr._city_metals(name, h, orm)
                if name == "T_Plain_Stone":
                    self.assertEqual(int(orm[..., 2].max()), 0)
                else:
                    self.assertGreater(int(orm[..., 2].max()), 200)
                    self.assertLess(int(orm[orm[..., 2] > 0, 1].max()), 200)

        src = Path("ArtSource/Concepts_2D")
        self.assertEqual(pbr._ui_source(src, "HUD/T_UI_Reticle_Idle.png").parent.name, "Shuangjin")
        self.assertEqual(pbr._ui_source(src, "Title/T_UI_TitlePanel.png").parent.name, "Title")
        with tempfile.TemporaryDirectory() as td:
            ui_dir = Path(td)
            retired = ui_dir / pbr.RETIRED_UI[0]
            retired.parent.mkdir(parents=True, exist_ok=True)
            retired.write_bytes(b"old")
            pbr._remove_retired_ui(ui_dir)
            self.assertFalse(retired.exists())

    def test_detail_band_vista_and_city_color_checks(self) -> None:
        h2k = np.full((2048, 2048), 0.5, dtype=np.float32)
        c2k = np.full((2048, 2048, 3), 0.5, dtype=np.float32)
        n_buf = np.full((2500, 2048, 3), (128, 128, 255), dtype=np.uint8)
        o_buf = np.full((2500, 2048, 3), (200, 200, 0), dtype=np.uint8)

        def _fake_n(arr: np.ndarray, *_args: object) -> np.ndarray:
            return n_buf[: arr.shape[0], : arr.shape[1]].copy()

        def _fake_orm(arr: np.ndarray, *_args: object) -> np.ndarray:
            return o_buf[: arr.shape[0], : arr.shape[1]].copy()

        with (
            mock.patch.object(pbr, "height_to_directx_normal", side_effect=_fake_n),
            mock.patch.object(pbr, "derive_orm", side_effect=_fake_orm),
        ):
            n_det, orm_det = pbr._detail_maps(h2k, c2k, _make_spec("T_SJ_Household", size=(2048, 2048)))
            self.assertEqual(n_det.shape, (2048, 2048, 3))
            self.assertEqual(int(orm_det[256, 256, 1]), 96)
            self.assertEqual(int(orm_det[1024, 256, 1]), 200)

            n_band, orm_band = pbr._band_maps(h2k, c2k, _make_spec("T_SJ_ConnectiveStone", size=(2048, 2048)))
            self.assertEqual((n_band.shape, orm_band.shape), ((2048, 2048, 3), (2048, 2048, 3)))

        with tempfile.TemporaryDirectory() as td:
            vp = Path(td) / "vista.png"
            arr = np.full((16, 16, 3), 120, dtype=np.uint8)
            pbr._save_png(arr, vp, "RGB")
            pbr._verify_vista(vp, arr)
            with self.assertRaisesRegex(ValueError, "protected Vista"):
                pbr._verify_vista(vp, arr + 1)

        with self.assertRaisesRegex(ValueError, "sRGB luminance"):
            pbr._check_city_color("T_Dark", np.full((64, 64, 3), 10, dtype=np.uint8), wrap=False)
        biased = np.full((64, 64, 3), 100, dtype=np.uint8)
        biased[:32, :] = 180
        with self.assertRaisesRegex(ValueError, "bias="):
            pbr._check_city_color("T_Bias", biased, wrap=True)

    def test_city_triplet_and_pack_shuangjin(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            city_src = root / "src"
            city_dst = root / "dst"

            l_small = np.full((64, 64), 128, dtype=np.uint8)
            rgb_small = np.full((64, 64, 3), 120, dtype=np.uint8)
            rgba_small = np.full((64, 64, 4), (120, 120, 120, 128), dtype=np.uint8)
            n_small = np.full((64, 64, 3), (128, 128, 255), dtype=np.uint8)
            o_small = np.full((64, 64, 3), (200, 180, 0), dtype=np.uint8)

            def _fake_load(_path: Path, _size: tuple[int, int], mode: str) -> np.ndarray:
                if mode == "L":
                    return l_small
                if mode == "RGBA":
                    return rgba_small
                return rgb_small

            def _fake_n(arr: np.ndarray, *_args: object) -> np.ndarray:
                return np.full((*arr.shape[:2], 3), (128, 128, 255), dtype=np.uint8)

            def _fake_orm(arr: np.ndarray, *_args: object) -> np.ndarray:
                return np.full((*arr.shape[:2], 3), (200, 180, 0), dtype=np.uint8)

            rels = [
                Path("Lighting/T_Light_LanternFixtures_H.png"),
                Path("Ground/T_Ground_Flagstone_H.png"),
                Path("Connectives/T_SJ_ConnectiveStone_H.png"),
                Path("Detail/T_SJ_Joinery_H.png"),
                Path("Architecture/T_Arch_SongJoineryTrim_H.png"),
                Path("Vista/T_LanternWard_Vista_H.png"),
            ]
            for rel in rels:
                d_file = city_src / rel.with_name(rel.name.replace("_H.png", "_D.png"))
                d_file.parent.mkdir(parents=True, exist_ok=True)
                d_file.write_bytes(b"d")

            with (
                mock.patch.object(pbr, "_load_albedo_source", side_effect=_fake_load),
                mock.patch.object(pbr, "_check_city_color"),
                mock.patch.object(pbr, "_band_maps", return_value=(n_small, o_small)),
                mock.patch.object(pbr, "_detail_maps", return_value=(n_small, o_small)),
                mock.patch.object(pbr, "height_to_directx_normal", side_effect=_fake_n),
                mock.patch.object(pbr, "derive_orm", side_effect=_fake_orm),
                mock.patch.object(pbr, "_city_metals"),
                mock.patch.object(pbr, "_save_png"),
                mock.patch.object(pbr, "_verify_vista"),
            ):
                for rel in rels:
                    res = pbr._city_triplet(city_src, city_dst, rel)
                    if rel.parent.name == "Vista":
                        self.assertIn("(read-only)", res)

                bad_rgba = rgba_small.copy()
                bad_rgba[..., 3] = 200
                with mock.patch.object(
                    pbr, "_load_albedo_source", side_effect=lambda _p, _sz, m: bad_rgba if m == "RGBA" else l_small
                ):
                    with self.assertRaisesRegex(ValueError, "mismatched displacement alpha"):
                        pbr._city_triplet(city_src, city_dst, Path("Ground/T_Ground_Flagstone_H.png"))

            sj_root = root / "sj_repo"
            city_dir = sj_root / "ArtSource" / "Concepts_2D" / "Shuangjin"
            city_dir.mkdir(parents=True)
            with self.assertRaisesRegex(ValueError, "Expected 35 Shuangjin pairs"):
                pbr.pack_shuangjin(sj_root, ui=False, workers=1)

            for fam in ("Joinery", "Trade", "Household", "Textile", "Lettering", "Contact"):
                (city_dir / "Detail").mkdir(exist_ok=True)
                (city_dir / "Detail" / f"T_SJ_{fam}_H.png").write_bytes(b"")
            for cname in (*pbr.CITY_BANDS, "T_SJ_CurvedFlagstone"):
                (city_dir / "Connectives").mkdir(exist_ok=True)
                (city_dir / "Connectives" / f"{cname}_H.png").write_bytes(b"")
            (city_dir / "Vista").mkdir(exist_ok=True)
            (city_dir / "Vista" / "T_LanternWard_Vista_H.png").write_bytes(b"")
            (city_dir / "Architecture").mkdir(exist_ok=True)
            for idx in range(24):
                (city_dir / "Architecture" / f"T_Arch_Mock{idx:02d}_H.png").write_bytes(b"")

            with (
                mock.patch.object(pbr, "_validate_and_copy_png"),
                mock.patch.object(pbr, "_verify_vista"),
                mock.patch.object(pbr, "_load_albedo_source"),
                mock.patch.object(pbr, "_city_triplet", side_effect=lambda _c, _d, rel: rel.stem),
                redirect_stdout(io.StringIO()),
            ):
                pbr.pack_shuangjin(sj_root, ui=True, workers=2)
                pbr.pack_shuangjin(sj_root, ui=False, workers=1)

    def test_cli_main_dispatch_and_shuangjin_guard(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            err = io.StringIO()
            with redirect_stderr(err):
                with self.assertRaises(SystemExit) as ctx:
                    pbr.main(["--shuangjin", "--only-names", "T_Ground_Rock"])
            self.assertEqual(ctx.exception.code, 2)
            self.assertIn("Shuangjin builds", err.getvalue())

            with mock.patch.object(pbr, "pack_shuangjin") as m_sj:
                self.assertEqual(pbr.main(["--repo-root", td, "--shuangjin", "--skip-ui", "--workers", "1"]), 0)
            m_sj.assert_called_once_with(Path(td).resolve(), False, 1)

            with mock.patch.object(pbr, "run_packer") as m_run:
                self.assertEqual(
                    pbr.main(["--repo-root", td, "--skip-ui", "--only-names", "T_A", "--incremental", "--workers", "1"]),
                    0,
                )
            m_run.assert_called_once()


if __name__ == "__main__":
    unittest.main()
