"""Focused offline coverage tests for tools/shuangjin/surface core modules.

Exercises slots, tex, sets_shared, build_textures, check, look, make_readme,
run, and swatch_meshes using small synthetic arrays inside TemporaryDirectory().
Zero LFS reads and zero writes into the repository checkout.
"""
from __future__ import annotations

import contextlib
import importlib
import io
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.shuangjin.common import frame  # noqa: E402
from tools.shuangjin.common.meshkit import Mesh  # noqa: E402
from tools.shuangjin.surface import (  # noqa: E402
    build_textures,
    check,
    look,
    run as surface_run,
    sets_shared,
    slots,
    tex,
)


def _write_png(path: Path, arr: np.ndarray, mode: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr.astype(np.uint8), mode).save(path)


def _make_seamless_tile_set(out_dir: Path, slot: str, px: int, albedo_val: int = 92, rgba_alpha: int = 200) -> None:
    """Write a smooth periodic D/N/ORM PNG triplet with valid normals and luminance."""
    grid = np.linspace(0, 2 * np.pi, px, endpoint=False, dtype=np.float32)
    wave = (np.sin(grid)[None, :] + np.cos(grid)[:, None]) * 6.0
    rgb_d = np.clip(albedo_val + wave, 0, 255).astype(np.uint8)
    alpha = np.full((px, px), rgba_alpha, dtype=np.uint8)
    _write_png(out_dir / f"T_{slot}_D.png", np.dstack([rgb_d, rgb_d, rgb_d, alpha]), "RGBA")

    nx = np.clip(128 + wave * 2.0, 0, 255).astype(np.uint8)
    ny = np.clip(128 - wave * 2.0, 0, 255).astype(np.uint8)
    nz = np.full((px, px), 250, dtype=np.uint8)
    _write_png(out_dir / f"T_{slot}_N.png", np.dstack([nx, ny, nz]), "RGB")

    ao = np.clip(220 + wave, 0, 255).astype(np.uint8)
    rough = np.clip(160 + wave, 0, 255).astype(np.uint8)
    metal = np.clip(20 + np.abs(wave), 0, 255).astype(np.uint8)
    _write_png(out_dir / f"T_{slot}_ORM.png", np.dstack([ao, rough, metal]), "RGB")


class _FakeProcess:
    def __init__(self, lines: list[str], returncode: int = 0) -> None:
        self.stdout = iter(lines)
        self._returncode = returncode

    def __enter__(self) -> "_FakeProcess":
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        return False

    def wait(self) -> int:
        return self._returncode


class TestSlots(unittest.TestCase):
    def test_slot_builder_and_tables(self) -> None:
        custom = slots.s("Surface", (1.0, 2.0), Porous=0.25, wear=(1.1, 1.0, 0.9), grime=(0.2, 0.2, 0.2))
        self.assertEqual(custom["master"], "Surface")
        self.assertEqual(custom["size"], (1.0, 2.0))
        self.assertEqual(custom["wear"], (1.1, 1.0, 0.9))
        self.assertEqual(custom["grime"], (0.2, 0.2, 0.2))
        self.assertEqual(custom["p"]["Porous"], 0.25)
        self.assertEqual(custom["p"]["Macro"], slots.DEFAULTS["Macro"])

        masters = {entry["master"] for entry in slots.SLOTS.values()}
        self.assertTrue({"Surface", "Plaster", "Ground", "Bark", "Cloth", "Paper", "Lantern", "Ember", "Leaf", "Water"} <= masters)
        self.assertIn("Rubble_Wall", slots.EXTRA)
        self.assertIn("Ground_Blend", slots.EXTRA)
        self.assertEqual(set(slots.NO_TEXTURE), {"Ember", "Water"})
        self.assertEqual(set(slots.EXTRA_SETS), {"Plaster_Core", "Rubble_Wall"})
        self.assertEqual(slots.CORE_SIZE, (1.92, 1.92))
        self.assertIn("Macro", slots.SHARED)


class TestTex(unittest.TestCase):
    def test_math_and_colour_helpers(self) -> None:
        arr = np.array([-0.2, 0.0, 0.002, 0.05, 0.5, 1.2], dtype=np.float32)
        clipped = tex.sat(arr)
        self.assertEqual(float(clipped.min()), 0.0)
        self.assertEqual(float(clipped.max()), 1.0)

        smooth = tex.ss(0.2, 0.8, np.array([0.0, 0.5, 1.0], dtype=np.float32))
        np.testing.assert_allclose(smooth, [0.0, 0.5, 1.0], atol=1e-5)

        self.assertAlmostEqual(float(tex.mix(2.0, 6.0, 0.25)), 3.0)
        t2d = np.full((4, 4), 0.5, dtype=np.float32)
        blended_vec = tex.mix(tex.rgb(0.2, 0.4, 0.6), tex.rgb(0.8, 0.6, 0.4), t2d)
        self.assertEqual(blended_vec.shape, (4, 4, 3))
        np.testing.assert_allclose(blended_vec[0, 0], [0.5, 0.5, 0.5], atol=1e-5)
        blended_scalar_t = tex.mix(blended_vec, tex.rgb(1.0, 1.0, 1.0), 0.5)
        self.assertEqual(blended_scalar_t.shape, (4, 4, 3))

        lin = np.array([0.0, 0.002, 0.1, 0.5, 1.0], dtype=np.float32)
        encoded = tex.srgb(lin)
        decoded = tex.unsrgb(encoded)
        np.testing.assert_allclose(decoded, lin, atol=1e-4)

        grey = np.full((4, 4, 3), 0.25, dtype=np.float32)
        np.testing.assert_allclose(tex.lum(grey), 0.25, atol=1e-5)
        q8 = tex.to8(np.linspace(0, 1, 16, dtype=np.float32), seed=7)
        self.assertEqual(q8.dtype, np.uint8)

    def test_tile_operations_and_save(self) -> None:
        tile = tex.Tile("Test_Tile", 32, (1.0, 2.0))
        n_plain = tile.noise(0.4, fine=0.0, slope=1.0, stretch=2.0, angle=0.3)
        n_band = tile.noise(0.4, fine=0.05, slope=1.2)
        self.assertEqual(n_plain.shape, (32, 32))
        self.assertAlmostEqual(float(n_band.mean()), 0.0, places=3)

        normed = tex.norm01(n_band)
        self.assertGreaterEqual(float(normed.min()), 0.0)
        self.assertLessEqual(float(normed.max()), 1.0)

        ridged = tile.ridged(0.4, 0.05)
        self.assertLessEqual(float(ridged.max()), 1.0)

        b_iso = tile.blur(n_band, 0.05)
        b_aniso = tile.blur(n_band, 0.05, 0.10)
        self.assertEqual(b_iso.shape, (32, 32))
        self.assertEqual(b_aniso.shape, (32, 32))

        w2 = tile.warp(n_band, 0.02 * n_plain, 0.03 * n_band, order=1)
        rgb_img = np.stack([n_plain, n_band, ridged], axis=-1)
        w3 = tile.warp(rgb_img, 0.02 * n_plain, 0.01 * n_band, order=3)
        self.assertEqual(w2.shape, (32, 32))
        self.assertEqual(w3.shape, (32, 32, 3))

        c_stagger = tile.cells(0.35, 0.65, stagger=True, metric=2.0, weight=0.1, edge=True)
        self.assertEqual(c_stagger["d"].shape, (32, 32))
        c_lp = tile.cells(0.4, stagger=False, metric=1.5, edge=False)
        self.assertEqual(c_lp["e"].shape, (32, 32))

        cr_v = tile.cracks(4, (0.2, 0.6), (0.01, 0.02), along=True)
        cr_u = tile.cracks(2, (0.2, 0.4), (0.01, 0.02), along=False, seed_pts=[(0.3, 0.5), (0.7, 1.2)])
        self.assertGreater(float(cr_v.max()), 0.0)
        self.assertGreater(float(cr_u.max()), 0.0)

        nrm = tile.normal(n_band * 0.01, strength=1.2)
        self.assertEqual(nrm.shape, (32, 32, 3))
        ao = tile.ao(n_band * 0.01)
        cav = tile.cavity(n_band * 0.01, 0.05)
        self.assertEqual(ao.shape, (32, 32))
        self.assertEqual(cav.shape, (32, 32))

        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td)
            albedo = np.full((32, 32, 3), 0.25, dtype=np.float32)
            rough = np.full((32, 32), 0.6, dtype=np.float32)
            buf = io.StringIO()
            with mock.patch.object(tex, "OUT", out_dir), contextlib.redirect_stdout(buf):
                tex.save(tile, albedo, n_band * 0.01, rough)
                with Image.open(out_dir / "T_Test_Tile_D.png") as im:
                    d_arr = np.asarray(im)
                self.assertEqual(d_arr.shape, (32, 32, 4))
                self.assertGreaterEqual(int(d_arr[..., 3].min()), 3)
                self.assertTrue((out_dir / "T_Test_Tile_N.png").is_file())
                self.assertTrue((out_dir / "T_Test_Tile_ORM.png").is_file())

                tile2 = tex.Tile("Test_Tile_Custom", 32, (1.0, 1.0))
                tex.save(
                    tile2,
                    albedo,
                    n_band * 0.01,
                    rough,
                    ao=ao,
                    metal=np.full((32, 32), 0.5, dtype=np.float32),
                    alpha=np.full((32, 32), 0.8, dtype=np.float32),
                    normal=nrm,
                )
                self.assertTrue((out_dir / "T_Test_Tile_Custom_ORM.png").is_file())


class _ScaledNumpyProxy:
    """Thin numpy proxy for sets_shared tests that scales hardcoded 512/1024 buffers to match capped Tile px."""

    def __init__(self, cap_px: int) -> None:
        self._cap = cap_px

    def _scale_shape(self, shape):
        if shape in ((1024, 1024), (512, 512)):
            return (self._cap, self._cap)
        return shape

    def zeros(self, shape, *args, **kwargs):
        return np.zeros(self._scale_shape(shape), *args, **kwargs)

    def full(self, shape, *args, **kwargs):
        return np.full(self._scale_shape(shape), *args, **kwargs)

    def __getattr__(self, name: str):
        return getattr(np, name)


class _SmallRainTile(tex.Tile):
    """Tile whose rng.uniform caps raindrop radius so sets_shared.rain hits the >46 early break quickly."""

    def __init__(self, name: str, px: int, size: tuple[float, float]) -> None:
        super().__init__(name, px, size)
        orig_rng = self.rng

        class _RngProxy:
            def random(self, *args, **kwargs):
                return orig_rng.random(*args, **kwargs)

            def uniform(self, low, high, *args, **kwargs):
                return min(float(orig_rng.uniform(low, high, *args, **kwargs)), 0.015)

        self.rng = _RngProxy()


class TestSetsShared(unittest.TestCase):
    def test_all_shared_masks_and_grayscale_write(self) -> None:
        orig_tile = sets_shared.Tile
        orig_waves = sets_shared.waves
        cap_px = 64

        def small_tile(name: str, px: int, size: tuple[float, float]) -> tex.Tile:
            if name == "SJ_Rain":
                return _SmallRainTile(name, min(px, cap_px), size)
            return orig_tile(name, min(px, cap_px), size)

        def small_waves(name: str, size: float, parts, seed_px: int = 1024):
            return orig_waves(name, size, parts, seed_px=min(seed_px, cap_px))

        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td)
            buf = io.StringIO()
            with (
                mock.patch.object(sets_shared, "OUT", out_dir),
                mock.patch.object(tex, "OUT", out_dir),  # the lamp map takes its folder from tex
                mock.patch.object(sets_shared, "np", _ScaledNumpyProxy(cap_px)),
                mock.patch.object(sets_shared, "Tile", side_effect=small_tile),
                mock.patch.object(sets_shared, "waves", side_effect=small_waves),
                contextlib.redirect_stdout(buf),
            ):
                for key, fn in sets_shared.ALL.items():
                    fn()
                    short = key.removeprefix("SJ_")
                    self.assertTrue((out_dir / f"T_SJ_{short}.png").is_file(), key)

                gray = np.linspace(0, 1, 32 * 32, dtype=np.float32).reshape(32, 32)
                sets_shared.write("GrayOnly", sets_shared.flat(gray))
                with Image.open(out_dir / "T_SJ_GrayOnly.png") as im:
                    self.assertEqual(im.mode, "L")
                    self.assertEqual(im.size, (32, 32))


class TestBuildTextures(unittest.TestCase):
    def test_registry_and_run_dispatch(self) -> None:
        reg = build_textures.registry()
        self.assertIn("Timber_Dark", reg)
        self.assertEqual(reg["Timber_Dark"], "sets_timber")
        self.assertEqual(reg["Leaf_Broad"], "sets_foliage")
        self.assertEqual(reg["SJ_Macro"], "sets_shared")

        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td)
            called: list[str] = []

            def fake_gen(tag: str, create_orm: bool):
                def _run() -> None:
                    called.append(tag)
                    if create_orm:
                        (out_dir / f"T_{tag}_ORM.png").write_bytes(b"placeholder")
                return _run

            fake_craft = types.SimpleNamespace(ALL={"Iron": fake_gen("Iron", True)})
            fake_foliage = types.SimpleNamespace(ALL={"Leaf_Broad": fake_gen("Leaf_Broad", True)})
            fake_shared = types.SimpleNamespace(ALL={"SJ_Macro": fake_gen("SJ_Macro", False)})
            modules_map = {
                "tools.shuangjin.surface.sets_craft": fake_craft,
                "tools.shuangjin.surface.sets_foliage": fake_foliage,
                "tools.shuangjin.surface.sets_shared": fake_shared,
            }

            with (
                mock.patch.object(look, "OUT", out_dir),
                mock.patch.object(look, "sheet") as m_sheet,
                mock.patch.object(look, "atlas") as m_atlas,
                mock.patch.object(build_textures.importlib, "import_module", side_effect=modules_map.__getitem__),
            ):
                slot_a, dt_a = build_textures.run("Iron", "sets_craft")
                self.assertEqual(slot_a, "Iron")
                self.assertGreaterEqual(dt_a, 0.0)
                m_sheet.assert_called_once_with("Iron", True)

                slot_b, _ = build_textures.run("Leaf_Broad", "sets_foliage")
                self.assertEqual(slot_b, "Leaf_Broad")
                m_atlas.assert_called_once_with("Leaf_Broad")

                slot_c, _ = build_textures.run("SJ_Macro", "sets_shared")
                self.assertEqual(slot_c, "SJ_Macro")
                self.assertEqual(m_sheet.call_count, 1)
                self.assertEqual(m_atlas.call_count, 1)
                self.assertEqual(called, ["Iron", "Leaf_Broad", "SJ_Macro"])


class TestCheck(unittest.TestCase):
    def test_seam_and_main_pass_and_fail(self) -> None:
        grid = np.linspace(0, 2 * np.pi, 32, endpoint=False, dtype=np.float32)
        periodic = np.dstack([np.sin(grid)[None, :] + np.cos(grid)[:, None]] * 3) * 40 + 128
        self.assertLess(check.seam(periodic), 1.25)

        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td)
            _make_seamless_tile_set(out_dir, "Stone_Paver", 32, albedo_val=92)
            _write_png(out_dir / "T_SJ_Macro.png", np.full((16, 16, 3), 120, dtype=np.uint8), "RGB")

            buf_ok = io.StringIO()
            with (
                mock.patch.object(check, "OUT", out_dir),
                mock.patch.object(check, "SLOTS", {"Stone_Paver": {"master": "Ground"}}),
                mock.patch.object(check, "MATERIALS", ("Stone_Paver",)),
                mock.patch.object(check, "EXTRA_SETS", ()),
                mock.patch.object(check, "NO_TEXTURE", ()),
                mock.patch.object(check, "LARGE", set()),
                mock.patch.object(check, "RANGE", {"Stone_Paver": (0.07, 0.13)}),
                mock.patch.object(check, "SHARED", {"Macro": "BC7"}),
                contextlib.redirect_stdout(buf_ok),
            ):
                self.assertEqual(check.main(), 0)
                self.assertIn("textures OK:", buf_ok.getvalue())

        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td)
            # Non-seamless near-white ramp along both X and Y for Plaster_Lime
            ramp = np.linspace(220, 255, 32, dtype=np.float32)
            stepped = np.clip(ramp[None, :] * 0.6 + ramp[:, None] * 0.4 + 10.0, 0, 255)
            _write_png(out_dir / "T_Plaster_Lime_D.png", np.dstack([stepped, stepped, stepped, np.full((32, 32), 255)]), "RGBA")
            _write_png(out_dir / "T_Plaster_Lime_N.png", np.dstack([stepped, stepped, np.full((32, 32), 250)]), "RGB")
            _write_png(out_dir / "T_Plaster_Lime_ORM.png", np.dstack([stepped, stepped, stepped]), "RGB")
            # Leaf slot with only D present (wrong size + missing N/ORM + leaf branch)
            _write_png(out_dir / "T_Leaf_Broad_D.png", np.full((32, 32, 4), 100, dtype=np.uint8), "RGBA")

            buf_bad = io.StringIO()
            with (
                mock.patch.object(check, "OUT", out_dir),
                mock.patch.object(check, "SLOTS", {"Plaster_Lime": {"master": "Plaster"}, "Leaf_Broad": {"master": "Leaf"}}),
                mock.patch.object(check, "MATERIALS", ("Plaster_Lime",)),
                mock.patch.object(check, "EXTRA_SETS", ()),
                mock.patch.object(check, "NO_TEXTURE", ()),
                mock.patch.object(check, "LARGE", {"Plaster_Lime"}),
                mock.patch.object(check, "RANGE", {"Plaster_Lime": (0.05, 0.20)}),
                mock.patch.object(check, "SHARED", {"Macro": "BC7"}),
                contextlib.redirect_stdout(buf_bad),
            ):
                self.assertEqual(check.main(), 1)
                report = buf_bad.getvalue()
                self.assertIn("slot table differs from meshkit", report)
                self.assertIn("is 32 px", report)
                self.assertIn("mean albedo", report)
                self.assertIn("near-white albedo", report)
                self.assertIn("seam ratio", report)
                self.assertIn("missing T_Leaf_Broad_N.png", report)
                self.assertIn("missing T_SJ_Macro", report)


class TestLook(unittest.TestCase):
    def test_load_shade_sheet_atlas_and_contact(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out_dir = root / "out"
            dest_dir = root / "dest"
            orig_save = Image.Image.save
            orig_shade = look.shade

            def fast_png_save(im_obj: Image.Image, fp, *args, **kwargs):
                kwargs.setdefault("compress_level", 0)
                return orig_save(im_obj, fp, *args, **kwargs)

            def strided_shade(alb, n, orm, *args, **kwargs):
                h, w = alb.shape[:2]
                if h >= 256 and w >= 256 and h % 8 == 0 and w % 8 == 0:
                    sub = orig_shade(alb[::8, ::8], n[::8, ::8], orm[::8, ::8], *args, **kwargs)
                    return sub.repeat(8, 0).repeat(8, 1)
                return orig_shade(alb, n, orm, *args, **kwargs)

            with (
                mock.patch.object(look, "OUT", out_dir),
                mock.patch.object(look, "DEST", dest_dir),
                mock.patch.object(Image.Image, "save", fast_png_save),
            ):
                _make_seamless_tile_set(out_dir, "Stone_Paver", 512, albedo_val=100)
                _make_seamless_tile_set(out_dir, "Iron", 64, albedo_val=140)
                _make_seamless_tile_set(out_dir, "Leaf_Broad", 32, albedo_val=90, rgba_alpha=180)
                d_full, n_full, orm_full = look.load("Iron")
                self.assertEqual(d_full.shape, (64, 64, 3))
                d_same, _, _ = look.load("Iron", 64)
                self.assertEqual(d_same.shape, (64, 64, 3))
                d_small, n_small, orm_small = look.load("Iron", 32)
                self.assertEqual(d_small.shape, (32, 32, 3))

                lit_dry = look.shade(d_small, n_small, orm_small, wet=0.0, metal=False)
                lit_wet_metal = look.shade(d_small, n_small, orm_small, wet=1.0, metal=True)
                self.assertEqual(lit_dry.shape, (32, 32, 3))
                self.assertFalse(np.allclose(lit_dry, lit_wet_metal))

                with mock.patch.object(look, "shade", side_effect=strided_shade):
                    look.sheet("Stone_Paver", metal=False)
                    with Image.open(dest_dir / "Stone_Paver.png") as sheet_im:
                        self.assertEqual(sheet_im.size, (2048, 1024))

                    look.atlas("Leaf_Broad")
                    with Image.open(dest_dir / "Leaf_Broad.png") as atlas_im:
                        self.assertEqual(atlas_im.size, (1024, 1024))

                    look.contact(["Stone_Paver", "Iron"], out="grid")
                    with Image.open(dest_dir / "grid.png") as grid_im:
                        self.assertEqual(grid_im.size, (320 * 7, 320))


class TestMakeReadme(unittest.TestCase):
    def test_generates_markdown_without_mutating_repo(self) -> None:
        readme_target = (Path(__file__).resolve().parent / "README.md").resolve()
        orig_write_text = Path.write_text

        with tempfile.TemporaryDirectory() as td:
            captured_path = Path(td) / "README.md"

            def redirected_write(self: Path, data: str, *args, **kwargs):
                if self.resolve() == readme_target:
                    return orig_write_text(captured_path, data, *args, **kwargs)
                return orig_write_text(self, data, *args, **kwargs)

            buf = io.StringIO()
            sys.modules.pop("tools.shuangjin.surface.make_readme", None)
            with mock.patch.object(Path, "write_text", redirected_write), contextlib.redirect_stdout(buf):
                mod = importlib.import_module("tools.shuangjin.surface.make_readme")

            text = captured_path.read_text(encoding="utf-8")
            self.assertIn("# Shuangjin surfaces", text)
            self.assertIn("`Water` | world | Water", text)
            self.assertIn("glow 5", text)
            self.assertIn("tread wear", text)
            self.assertIn("runoff", text)
            self.assertIn("drain", text)
            self.assertNotIn("`Leaf_Broad`", text)
            self.assertIn("README.md written,", buf.getvalue())
            self.assertEqual(len(mod.rows), sum(1 for v in slots.SLOTS.values() if v["master"] != "Leaf"))


class TestSurfaceRun(unittest.TestCase):
    def test_invalid_step_raises_argparse_error(self) -> None:
        buf = io.StringIO()
        with mock.patch.object(sys, "argv", ["run.py", "bogus"]), contextlib.redirect_stderr(buf):
            with self.assertRaises(SystemExit) as ctx:
                surface_run.main()
        self.assertEqual(ctx.exception.code, 2)

    def test_success_clears_transient_shader_error_and_writes_log(self) -> None:
        lines = [
            "[dcc] starting ue\n",
            "ordinary line\n",
            "[SM6] M_SJ_Surface.hlsl half-built warning\n",
            "[SJS] M_SJ_Surface: PS 120 instructions\n",
            "[SJS] SESSION COMPLETE\n",
        ]
        with tempfile.TemporaryDirectory() as td:
            tmp_root = Path(td)
            buf = io.StringIO()
            with (
                mock.patch.object(surface_run, "ROOT", tmp_root),
                mock.patch.object(surface_run, "strip_editor_litter") as m_strip,
                mock.patch.object(surface_run.subprocess, "Popen", return_value=_FakeProcess(lines, 0)),
                mock.patch.object(sys, "argv", ["run.py", "import,materials", "--only", "Surface", "--quality", "low"]),
                contextlib.redirect_stdout(buf),
            ):
                rc = surface_run.main()
            self.assertEqual(rc, 0)
            m_strip.assert_called_once()
            log_file = tmp_root / "Saved/Crossings/logs/surface-import-materials.log"
            self.assertTrue(log_file.is_file())
            self.assertIn("[SJS] OK", buf.getvalue())

    def test_failure_on_error_line_or_missing_completion(self) -> None:
        for lines, expected_sub in (
            (["LogPython: Error: bad node\n", "[SJS] SESSION COMPLETE\n"], "LogPython: Error: bad node"),
            (["[SJS] starting\n"], "[SJS] FAILED"),
        ):
            with self.subTest(expected_sub=expected_sub), tempfile.TemporaryDirectory() as td:
                buf = io.StringIO()
                with (
                    mock.patch.object(surface_run, "ROOT", Path(td)),
                    mock.patch.object(surface_run, "strip_editor_litter"),
                    mock.patch.object(surface_run.subprocess, "Popen", return_value=_FakeProcess(lines, 1)),
                    mock.patch.object(sys, "argv", ["run.py", "swatches", "--states", "rain", "--views", "wall"]),
                    contextlib.redirect_stdout(buf),
                ):
                    rc = surface_run.main()
                self.assertEqual(rc, 1)
                self.assertIn(expected_sub, buf.getvalue())


class TestSwatchMeshes(unittest.TestCase):
    def test_builds_all_five_swatch_meshes_without_blender(self) -> None:
        exported: list[dict] = []

        def fake_export(self: Mesh, group: str, nanite: bool = True, collision=None, **extra) -> dict:
            pos = np.vstack(self.v)
            col = np.vstack(self.c)
            row = {
                "name": self.name,
                "group": group,
                "nanite": nanite,
                "verts": len(pos),
                "triangles": self.triangles,
                "slots": list(self.slots),
                "col_min": float(col.min()),
                "col_max": float(col.max()),
            }
            exported.append(row)
            return row

        orig_stage = frame.STAGE
        buf = io.StringIO()
        sys.modules.pop("tools.shuangjin.surface.swatch_meshes", None)
        try:
            with mock.patch.object(Mesh, "export", fake_export), contextlib.redirect_stdout(buf):
                sm_mod = importlib.import_module("tools.shuangjin.surface.swatch_meshes")
        finally:
            frame.STAGE = orig_stage

        names = [r["name"] for r in exported]
        self.assertEqual(names, ["SM_SwKit", "SM_SwCards", "SM_SwGround", "SM_SwBlend", "SM_SwCorner"])
        by_name = {r["name"]: r for r in exported}
        self.assertFalse(by_name["SM_SwCards"]["nanite"])
        self.assertTrue(by_name["SM_SwCorner"]["nanite"])
        self.assertGreater(by_name["SM_SwCorner"]["triangles"], 1000)
        self.assertIn("Plaster_Lime", by_name["SM_SwCorner"]["slots"])
        for row in exported:
            self.assertEqual(row["group"], "Swatch")
            self.assertGreater(row["verts"], 0)
            self.assertGreaterEqual(row["col_min"], 0.0)
            self.assertLessEqual(row["col_max"], 1.0)
        np.testing.assert_allclose(sm_mod.sm(0.0, 1.0, np.array([-0.5, 0.5, 1.5])), [0.0, 0.5, 1.0], atol=1e-6)
        self.assertIn("SWATCH MESHES OK", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
