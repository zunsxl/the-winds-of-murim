"""Focused offline coverage tests for tools/shuangjin/surface texture generators.

Exercises sets_timber, sets_ground, sets_mineral, sets_craft, and sets_foliage
at reduced tile dimensions inside TemporaryDirectory() so every generator runs
on real numpy/scipy/PIL arrays in milliseconds with zero LFS reads.
"""
from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.shuangjin.surface import (  # noqa: E402
    sets_craft,
    sets_foliage,
    sets_ground,
    sets_mineral,
    sets_timber,
    tex,
)


class _FastTile(tex.Tile):
    """Tile subclass capping crack stamp counts for fast set-generator coverage tests."""

    def cracks(self, count, length, width, along=True, wander=0.004, seed_pts=None):
        limit = count if seed_pts is not None else min(count, 40)
        return super().cracks(limit, length, width, along=along, wander=wander, seed_pts=seed_pts)


def _capped_tile(max_px: int):
    def _factory(name: str, px: int, size: tuple[float, float]) -> tex.Tile:
        return _FastTile(name, min(px, max_px), size)

    return _factory


def _verify_triplet(case: unittest.TestCase, out_dir: Path, slot: str, expected_px: int) -> np.ndarray:
    d_path = out_dir / f"T_{slot}_D.png"
    n_path = out_dir / f"T_{slot}_N.png"
    orm_path = out_dir / f"T_{slot}_ORM.png"
    for fp in (d_path, n_path, orm_path):
        case.assertTrue(fp.is_file(), f"missing {fp.name}")
    with Image.open(d_path) as d_im, Image.open(n_path) as n_im, Image.open(orm_path) as orm_im:
        d_arr = np.asarray(d_im)
        n_arr = np.asarray(n_im)
        orm_arr = np.asarray(orm_im)
    case.assertEqual(d_arr.shape, (expected_px, expected_px, 4))
    case.assertEqual(n_arr.shape, (expected_px, expected_px, 3))
    case.assertEqual(orm_arr.shape, (expected_px, expected_px, 3))
    rgb = d_arr[:, :, :3].astype(np.float32)
    case.assertGreater(float(rgb.mean()), 5.0, f"{slot}: albedo unexpectedly near-black")
    case.assertGreater(float(rgb.std()), 0.5, f"{slot}: albedo lacks spatial variation")
    case.assertGreater(float(n_arr[:, :, 2].mean()), 128.0, f"{slot}: normal map Z not upward-pointing")
    case.assertGreater(float(orm_arr[:, :, 0].mean()), 10.0, f"{slot}: AO channel collapsed")
    case.assertGreater(float(orm_arr[:, :, 1].mean()), 5.0, f"{slot}: roughness channel collapsed")
    return d_arr


class _TiledCloudTile(tex.Tile):
    """Runs real 64x64 noise and tiles to 1024x1024 so Atlas.spots(% 1024) runs fast without FFT bottleneck."""

    def __init__(self, name: str, px: int, size: tuple[float, float]) -> None:
        self._target_px = px
        super().__init__(name, 64 if name.endswith("_cloud") else px, size)

    def noise(self, coarse, fine=0.0, slope=1.0, stretch=1.0, angle=0.0):
        arr = super().noise(coarse, fine, slope, stretch, angle)
        if self.name.endswith("_cloud") and self._target_px != self.px:
            rep = self._target_px // self.px
            return np.tile(arr, (rep, rep))
        return arr


def _fast_png_save(orig_save):
    def _save(im_obj: Image.Image, fp, *args, **kwargs):
        kwargs.setdefault("compress_level", 0)
        return orig_save(im_obj, fp, *args, **kwargs)

    return _save


class TestSetsTimber(unittest.TestCase):
    def test_all_timber_generators_and_checking(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td)
            buf = io.StringIO()
            with (
                mock.patch.object(tex, "OUT", out_dir),
                mock.patch.object(sets_timber, "Tile", side_effect=_capped_tile(32)),
                mock.patch.object(Image.Image, "save", _fast_png_save(Image.Image.save)),
                contextlib.redirect_stdout(buf),
            ):
                for slot, fn in sets_timber.ALL.items():
                    fn()
                    _verify_triplet(self, out_dir, slot, 32)

            tile = tex.Tile("EdgeCheck", 32, (1.0, 1.0))
            lines, shoulders = sets_timber.checking(tile, sets_timber.grain(tile, 6, 1), 3)
            for field in (lines, shoulders):
                self.assertEqual(field.shape, (32, 32))
                self.assertGreaterEqual(float(field.min()), -1e-5)  # the blur runs through an FFT
                self.assertLessEqual(float(field.max()), 1.0 + 1e-5)
            self.assertLessEqual(float(shoulders.max()), float(lines.max()))


class TestSetsGround(unittest.TestCase):
    def test_all_ground_generators_and_leaning_blades(self) -> None:
        orig_blades = sets_ground.blades

        def capped_blades(t, count, length, width, palette, lay=1.0, lean=None):
            return orig_blades(t, min(count, 60), length, width, palette, lay=lay, lean=lean)

        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td)
            buf = io.StringIO()
            with (
                mock.patch.object(tex, "OUT", out_dir),
                mock.patch.object(sets_ground, "Tile", side_effect=_capped_tile(32)),
                mock.patch.object(sets_ground, "blades", side_effect=capped_blades),
                mock.patch.object(Image.Image, "save", _fast_png_save(Image.Image.save)),
                contextlib.redirect_stdout(buf),
            ):
                for slot, fn in sets_ground.ALL.items():
                    fn()
                    _verify_triplet(self, out_dir, slot, 32)

            tile = tex.Tile("LeanBlades", 32, (1.0, 1.0))
            palette = np.array([[0.1, 0.2, 0.05], [0.15, 0.22, 0.08]], dtype=np.float32)
            z, col, on, alongs = orig_blades(tile, 20, (0.05, 0.12), (0.01, 0.02), palette, lay=0.9, lean=(0.0, 0.2))
            self.assertEqual(z.shape, (32, 32))
            self.assertEqual(col.shape, (32, 32, 3))
            self.assertTrue(bool(on.any()))
            self.assertEqual(alongs.shape, (32, 32))


class TestSetsMineral(unittest.TestCase):
    def test_all_mineral_generators(self) -> None:
        orig_trowel = sets_mineral.trowel
        orig_scuffs = sets_mineral.scuffs

        def capped_trowel(t, count, *args, **kwargs):
            return orig_trowel(t, min(count, 25), *args, **kwargs)

        def capped_scuffs(t, count=520):
            return orig_scuffs(t, min(count, 40))

        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td)
            buf = io.StringIO()
            with (
                mock.patch.object(tex, "OUT", out_dir),
                mock.patch.object(sets_mineral, "Tile", side_effect=_capped_tile(32)),
                mock.patch.object(sets_mineral, "trowel", side_effect=capped_trowel),
                mock.patch.object(sets_mineral, "scuffs", side_effect=capped_scuffs),
                mock.patch.object(Image.Image, "save", _fast_png_save(Image.Image.save)),
                contextlib.redirect_stdout(buf),
            ):
                means: dict[str, tuple[float, float, float]] = {}
                for slot, fn in sets_mineral.ALL.items():
                    fn()
                    d_arr = _verify_triplet(self, out_dir, slot, 32)
                    means[slot] = tuple(round(float(d_arr[:, :, c].mean()), 2) for c in range(3))
                # Distinct mineral materials must not collapse to identical palettes.
                self.assertGreater(len(set(means.values())), len(means) // 2)
                # Generators must be deterministic across repeat invocations.
                first_slot = next(iter(sets_mineral.ALL))
                first_d = np.asarray(Image.open(out_dir / f"T_{first_slot}_D.png"))
                sets_mineral.ALL[first_slot]()
                repeat_d = np.asarray(Image.open(out_dir / f"T_{first_slot}_D.png"))
                self.assertTrue(np.array_equal(first_d, repeat_d))


class TestSetsCraft(unittest.TestCase):
    def test_all_craft_generators_and_mended_cloth(self) -> None:
        orig_fibres = sets_craft.fibres

        def capped_fibres(t, count, length, width):
            return orig_fibres(t, min(count, 20), length, width)

        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td)
            buf = io.StringIO()
            with (
                mock.patch.object(tex, "OUT", out_dir),
                mock.patch.object(sets_craft, "Tile", side_effect=_capped_tile(32)),
                mock.patch.object(sets_craft, "fibres", side_effect=capped_fibres),
                mock.patch.object(Image.Image, "save", _fast_png_save(Image.Image.save)),
                contextlib.redirect_stdout(buf),
            ):
                means: dict[str, tuple[float, float, float]] = {}
                for slot, fn in sets_craft.ALL.items():
                    fn()
                    d_arr = _verify_triplet(self, out_dir, slot, 32)
                    means[slot] = tuple(round(float(d_arr[:, :, c].mean()), 2) for c in range(3))
                self.assertGreater(len(set(means.values())), len(means) // 2)
                first_slot = next(iter(sets_craft.ALL))
                first_d = np.asarray(Image.open(out_dir / f"T_{first_slot}_D.png"))
                sets_craft.ALL[first_slot]()
                repeat_d = np.asarray(Image.open(out_dir / f"T_{first_slot}_D.png"))
                self.assertTrue(np.array_equal(first_d, repeat_d))

                sets_craft.cloth(
                    "Cloth_Mended",
                    (0.36, 0.36),
                    32,
                    tex.rgb(0.20, 0.16, 0.12),
                    tex.rgb(0.36, 0.30, 0.22),
                    mend=2,
                )
                _verify_triplet(self, out_dir, "Cloth_Mended", 32)


class TestSetsFoliage(unittest.TestCase):
    def test_all_foliage_atlases_and_out_of_cell_guards(self) -> None:
        orig_spray = sets_foliage.spray
        orig_tuft = sets_foliage.tuft
        orig_plume = sets_foliage.plume
        orig_seedhead = sets_foliage.seedhead
        orig_leaf = sets_foliage.Atlas.leaf
        cell_counts: dict[tuple[str, int, int], int] = {}

        def capped_spray(a, size, nodes, sides, draw, bark, *args, **kwargs):
            return orig_spray(a, size, min(nodes, 2), min(sides, 1), draw, bark, *args, **kwargs)

        def capped_tuft(a, n, height, width, spread, greens, lean=0.5, heads=0, dry=0.12):
            return orig_tuft(a, min(n, 5), height, width, spread, greens, lean=lean, heads=min(heads, 1), dry=dry)

        def capped_plume(a, pts, size):
            return orig_plume(a, pts[::4], size)

        def capped_seedhead(a, pts, size, colour):
            return orig_seedhead(a, pts[::3], size, colour)

        def throttled_leaf(self_atlas, x, y, ang, ln, wd, prof, colour, *args, **kwargs):
            veins = kwargs.get("veins", 9)
            blotch = kwargs.get("blotch")
            serrate = kwargs.get("serrate", 0.0)
            if veins == 0 and blotch is None and not serrate:
                key = (self_atlas.name, self_atlas.x0, self_atlas.y0)
                seen = cell_counts.get(key, 0)
                if seen >= 8:
                    return
                cell_counts[key] = seen + 1
            return orig_leaf(self_atlas, x, y, ang, ln, wd, prof, colour, *args, **kwargs)

        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td)
            buf = io.StringIO()
            with (
                mock.patch.object(tex, "OUT", out_dir),
                mock.patch.object(sets_foliage, "PX", 80),
                mock.patch.object(sets_foliage, "Tile", _TiledCloudTile),
                mock.patch.object(sets_foliage, "spray", side_effect=capped_spray),
                mock.patch.object(sets_foliage, "tuft", side_effect=capped_tuft),
                mock.patch.object(sets_foliage, "plume", side_effect=capped_plume),
                mock.patch.object(sets_foliage, "seedhead", side_effect=capped_seedhead),
                mock.patch.object(sets_foliage.Atlas, "leaf", throttled_leaf),
                mock.patch.object(Image.Image, "save", _fast_png_save(Image.Image.save)),
                contextlib.redirect_stdout(buf),
            ):
                for slot, fn in sets_foliage.ALL.items():
                    fn()
                    d_arr = _verify_triplet(self, out_dir, slot, 80)
                    self.assertGreater(int(d_arr[..., 3].max()), 128, slot)

                atlas = sets_foliage.Atlas("Guard_Check")
                atlas.cell(0, 0)
                self.assertIsNone(atlas.patch(-50.0, -50.0, 2.0))
                atlas.stem([(-50.0, -50.0), (-45.0, -45.0)], 1.0, 1.0, tex.rgb(0.2, 0.2, 0.2))
                atlas.leaf(-50.0, -50.0, 0.0, 2.0, 1.0, sets_foliage.oval, tex.rgb(0.2, 0.4, 0.1))
                sets_foliage.lobed(atlas, -50.0, -50.0, 0.0, 2.0, tex.rgb(0.2, 0.4, 0.1), sets_foliage.MAPLE, 0.0, 0.5)
                self.assertEqual(float(atlas.a.max()), 0.0)


if __name__ == "__main__":
    unittest.main()
