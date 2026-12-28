#!/usr/bin/env python3
"""Focused unit tests for verify_release_notices.py and visual_fidelity.py edge cases.

All fixtures are synthetic and self-contained inside TemporaryDirectory() with
zero Git LFS reads and sub-second execution.
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from PIL import Image

_ART_DIR = str(Path(__file__).resolve().parent)
if _ART_DIR not in sys.path:
    sys.path.insert(0, _ART_DIR)

import verify_release_notices as vrn  # noqa: E402
import visual_fidelity as vf  # noqa: E402


def _make_valid_notice_entries(prefix: str = "") -> dict[str, bytes | str]:
    return vrn.VerifyReleaseNoticesTests._valid_entries(prefix)


def _write_zip(zip_path: Path, entries: dict[str, bytes | str]) -> None:
    vrn.VerifyReleaseNoticesTests._write_test_zip(zip_path, entries)


def _valid_vf_boxes() -> dict[str, list[int]]:
    return {
        "figure": [0, 0, 16, 16],
        "near": [20, 0, 36, 16],
        "middle": [40, 0, 56, 16],
        "far": [60, 0, 76, 16],
        "sky": [80, 0, 96, 16],
        "path": [100, 0, 116, 16],
        "mark": [120, 0, 136, 16],
        "back": [140, 0, 156, 16],
    }


def _valid_vf_record(sha256: str) -> dict[str, object]:
    return {
        "sha256": sha256,
        "build": "a1b2c3d4" * 5,
        "mapRevision": "rev-1",
        "view": "v-south",
        "preset": "Epic",
        "camera": [10.0, 20.0, 160.0, -5.0, 90.0, 0.0],
        "fov": 75.0,
        "ev100": 1.5,
        "sunSimDeg": 12.0,
        "sunRenderedDeg": 12.0,
        "wetness": 0.5,
        "puddle": 0.25,
    }


class VerifyReleaseNoticesEdgeTests(unittest.TestCase):
    """Cover missing/corrupt ZIPs, prefix ambiguity, empty entries, and CLI exit codes."""

    def test_find_entry_prefix_variants(self) -> None:
        self.assertEqual(vrn._find_entry_prefix(["dir/", "NOTICES.txt"]), "")
        self.assertEqual(vrn._find_entry_prefix(["\\pkg\\NOTICES.txt"]), "pkg/")
        self.assertIsNone(vrn._find_entry_prefix(["a/b/NOTICES.txt"]))
        self.assertIsNone(vrn._find_entry_prefix(["p1/NOTICES.txt", "p2/NOTICES.txt"]))
        self.assertIsNone(vrn._find_entry_prefix(["only_readme.txt"]))

    def test_decode_utf8_entry_missing_and_empty(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            zp = Path(td) / "sample.zip"
            _write_zip(zp, {"empty.txt": b"   \r\n\t "})
            with zipfile.ZipFile(zp, "r") as zf:
                errs: list[str] = []
                self.assertEqual(vrn._decode_utf8_entry(zf, "absent.txt", errs), "")
                self.assertEqual(vrn._decode_utf8_entry(zf, "empty.txt", errs), "")
                self.assertEqual(len(errs), 2)
                self.assertIn("Missing required archive entry", errs[0])
                self.assertIn("Archive entry is empty", errs[1])

    def test_missing_zip_and_corrupt_zip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            missing = Path(td) / "nope.zip"
            res_missing = vrn.verify_release_notices_zip(missing)
            self.assertFalse(res_missing.passed)
            self.assertIn("Release ZIP not found", res_missing.errors[0])

            corrupt = Path(td) / "corrupt.zip"
            corrupt.write_bytes(b"not-a-zip-archive")
            res_corrupt = vrn.verify_release_notices_zip(corrupt)
            self.assertFalse(res_corrupt.passed)
            self.assertIn("Corrupt or unreadable ZIP", res_corrupt.errors[0])

    def test_duplicate_top_level_prefix_and_missing_notices_entry_branch(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            amb = Path(td) / "amb.zip"
            _write_zip(amb, {"a/NOTICES.txt": "x", "b/NOTICES.txt": "y"})
            res_amb = vrn.verify_release_notices_zip(amb)
            self.assertFalse(res_amb.passed)
            self.assertIn("Missing NOTICES.txt", res_amb.errors[0])

            z2 = Path(td) / "ghost.zip"
            _write_zip(z2, {"other.txt": "hello"})
            with mock.patch.object(vrn, "_find_entry_prefix", return_value="ghost/"):
                res_ghost = vrn.verify_release_notices_zip(z2)
            self.assertFalse(res_ghost.passed)
            self.assertTrue(any("ghost/NOTICES.txt" in e for e in res_ghost.errors))

            bad_disp = _make_valid_notice_entries()
            bad_disp["ThirdPartyNotices/MurimDisplay-OFL-1.1.txt"] = bad_disp[
                "ThirdPartyNotices/MurimDisplay-OFL-1.1.txt"
            ].replace("2020 The Kaisei Project Authors", "Removed Author")  # type: ignore[union-attr]
            z3 = Path(td) / "bad_disp.zip"
            _write_zip(z3, bad_disp)
            res_disp = vrn.verify_release_notices_zip(z3)
            self.assertFalse(res_disp.passed)
            self.assertTrue(any("2020 The Kaisei Project Authors" in e for e in res_disp.errors))

    def test_cli_main_pass_and_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            good = Path(td) / "good.zip"
            _write_zip(good, _make_valid_notice_entries("Release/"))
            out_ok = io.StringIO()
            with redirect_stdout(out_ok):
                rc_ok = vrn.main(["--zip", str(good)])
            self.assertEqual(rc_ok, 0)
            self.assertIn("T-TOOL-06 PASS", out_ok.getvalue())

            bad = Path(td) / "bad.zip"
            _write_zip(bad, {"readme.txt": "nothing"})
            err_bad = io.StringIO()
            with redirect_stderr(err_bad):
                rc_bad = vrn.main(["--zip", str(bad)])
            self.assertEqual(rc_bad, 1)
            self.assertIn("T-TOOL-06 FAIL", err_bad.getvalue())


class VisualFidelityEdgeTests(unittest.TestCase):
    """Cover measure/validate/catalogue/CLI branches on synthetic images (zero LFS)."""

    def test_measure_rgb_rgba_and_rejected_modes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            rgb_path = root / "opaque_rgb.png"
            Image.new("RGB", (160, 32), (60, 120, 180)).save(rgb_path)
            stats = vf.measure(rgb_path, {"patch": [0, 0, 16, 16]})
            self.assertEqual(stats["size"], [160, 32])
            self.assertEqual(stats["samples"]["patch"]["rgb"], [60, 120, 180])

            rgba_opaque = root / "opaque_rgba.png"
            Image.new("RGBA", (32, 32), (10, 20, 30, 255)).save(rgba_opaque)
            stats_rgba = vf.measure(rgba_opaque, {})
            self.assertEqual(stats_rgba["size"], [32, 32])

            rgba_trans = root / "trans_rgba.png"
            Image.new("RGBA", (32, 32), (10, 20, 30, 128)).save(rgba_trans)
            with self.assertRaisesRegex(ValueError, "opaque RGB"):
                vf.measure(rgba_trans, {})

            gray_path = root / "gray.png"
            Image.new("L", (32, 32), 100).save(gray_path)
            with self.assertRaisesRegex(ValueError, "opaque RGB"):
                vf.measure(gray_path, {})

            anim_path = root / "anim.gif"
            f1 = Image.new("RGB", (16, 16), (10, 20, 30))
            f2 = Image.new("RGB", (16, 16), (40, 50, 60))
            f1.save(anim_path, save_all=True, append_images=[f2], duration=50, loop=0)
            with self.assertRaisesRegex(ValueError, "opaque RGB"):
                vf.measure(anim_path, {})

            with self.assertRaisesRegex(ValueError, "Invalid bad rectangle"):
                vf.measure(rgb_path, {"bad": [0, 0, True, 16]})

    def test_validate_boxes_errors_and_success(self) -> None:
        boxes = _valid_vf_boxes()
        vf.validate_boxes("field", boxes)

        with self.assertRaisesRegex(ValueError, "Expected field boxes"):
            vf.validate_boxes("field", {"figure": [0, 0, 10, 10]})

        bad_coords = dict(boxes, figure=[0, 0, 10.5, 10])
        with self.assertRaisesRegex(ValueError, "Invalid figure coordinates"):
            vf.validate_boxes("field", bad_coords)

        too_small = dict(boxes, figure=[0, 0, 4, 16])
        with self.assertRaisesRegex(ValueError, "smaller than 8 x 8"):
            vf.validate_boxes("field", too_small)

        out_of_bounds = dict(boxes, figure=[0, 0, 2600, 16])
        with self.assertRaisesRegex(ValueError, "Invalid figure bounds"):
            vf.validate_boxes("field", out_of_bounds)

        overlap = dict(boxes, near=[8, 0, 24, 16])
        with self.assertRaisesRegex(ValueError, "Overlapping samples"):
            vf.validate_boxes("field", overlap)

    def test_validate_record_all_error_branches(self) -> None:
        digest = "f" * 64
        base = _valid_vf_record(digest)
        vf.validate_record(base, digest)

        bad_cases = [
            ({"preset": "Low"}, "match this Epic PNG"),
            ({"build": "short"}, "Expected full build SHA"),
            ({"mapRevision": "   "}, "Missing mapRevision"),
            ({"view": 123}, "Missing view"),
            ({"camera": [0, 1, 2]}, "Expected six camera coordinates"),
            ({"fov": float("nan")}, "finite numbers"),
            ({"ev100": True}, "finite numbers"),
            ({"fov": 180}, "Invalid field of view"),
            ({"sunSimDeg": 95}, "Invalid field of view"),
            ({"wetness": 1.2}, "normalized surface values"),
            ({"puddle": -0.1}, "normalized surface values"),
        ]
        for overrides, pattern in bad_cases:
            rec = dict(base, **overrides)
            with self.assertRaisesRegex(ValueError, pattern):
                vf.validate_record(rec, digest)

    def test_cli_check_and_write_with_synthetic_sources(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            img_field = root / "field.png"
            img_extra = root / "extra.png"
            Image.new("RGB", (160, 32), (80, 110, 140)).save(img_field)
            Image.new("RGB", (64, 32), (50, 70, 90)).save(img_extra)
            digest_field = hashlib.sha256(img_field.read_bytes()).hexdigest()
            cat_file = root / "measurements.js"

            sources = {"field": ("Field", "field.png"), "extra": ("Extra", "extra.png")}
            digests = {"field": digest_field}
            boxes = {"field": _valid_vf_boxes()}

            with (
                mock.patch.object(vf, "BASE", root),
                mock.patch.object(vf, "CATALOGUE", cat_file),
                mock.patch.object(vf, "SOURCES", sources),
                mock.patch.object(vf, "DIGEST", digests),
                mock.patch.object(vf, "BOXES", boxes),
            ):
                out_w = io.StringIO()
                with mock.patch.object(sys, "argv", ["vf", "--write"]), redirect_stdout(out_w):
                    self.assertEqual(vf.main(), 0)
                self.assertTrue(cat_file.is_file())
                self.assertIn("Checked both", out_w.getvalue())

                out_c = io.StringIO()
                with mock.patch.object(sys, "argv", ["vf", "--check"]), redirect_stdout(out_c):
                    self.assertEqual(vf.main(), 0)

                cat_file.write_text("const frames = {};\n", encoding="utf-8")
                err_s = io.StringIO()
                with mock.patch.object(sys, "argv", ["vf", "--check"]), redirect_stderr(err_s):
                    with self.assertRaises(SystemExit) as ctx:
                        vf.main()
                self.assertEqual(ctx.exception.code, 2)
                self.assertIn("Stale measurements", err_s.getvalue())

    def test_cli_evaluate_success_and_error_paths(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            epic_png = root / "epic.png"
            Image.new("RGB", (2560, 1440), (70, 90, 110)).save(epic_png, compress_level=1)
            small_png = root / "small.png"
            Image.new("RGB", (64, 64), (70, 90, 110)).save(small_png)

            sha = hashlib.sha256(epic_png.read_bytes()).hexdigest()
            boxes = _valid_vf_boxes()
            sidecar = root / "boxes.json"
            record_file = root / "record.json"
            record_file.write_text(json.dumps(_valid_vf_record(sha)), encoding="utf-8")

            # 1. Invalid mode
            err = io.StringIO()
            with mock.patch.object(
                sys, "argv", ["vf", "--evaluate", "unknown", str(epic_png), str(sidecar), str(record_file)]
            ), redirect_stderr(err):
                with self.assertRaises(SystemExit) as ctx:
                    vf.main()
            self.assertEqual(ctx.exception.code, 2)

            # 2. Sidecar mode mismatch
            sidecar.write_text(json.dumps({"mode": "street", "boxes": boxes, "sha256": sha}), encoding="utf-8")
            err = io.StringIO()
            with mock.patch.object(
                sys, "argv", ["vf", "--evaluate", "field", str(epic_png), str(sidecar), str(record_file)]
            ), redirect_stderr(err):
                with self.assertRaises(SystemExit) as ctx:
                    vf.main()
            self.assertEqual(ctx.exception.code, 2)
            self.assertIn("Wrong reference", err.getvalue())

            # 3. Wrong resolution PNG
            sidecar.write_text(json.dumps({"mode": "field", "boxes": boxes, "sha256": sha}), encoding="utf-8")
            err = io.StringIO()
            with mock.patch.object(
                sys, "argv", ["vf", "--evaluate", "field", str(small_png), str(sidecar), str(record_file)]
            ), redirect_stderr(err):
                with self.assertRaises(SystemExit) as ctx:
                    vf.main()
            self.assertEqual(ctx.exception.code, 2)
            self.assertIn("2560 x 1440", err.getvalue())

            # 4. Sidecar sha256 mismatch
            sidecar.write_text(json.dumps({"mode": "field", "boxes": boxes, "sha256": "0" * 64}), encoding="utf-8")
            err = io.StringIO()
            with mock.patch.object(
                sys, "argv", ["vf", "--evaluate", "field", str(epic_png), str(sidecar), str(record_file)]
            ), redirect_stderr(err):
                with self.assertRaises(SystemExit) as ctx:
                    vf.main()
            self.assertEqual(ctx.exception.code, 2)
            self.assertIn("different capture", err.getvalue())

            # 5. Full valid evaluate
            sidecar.write_text(json.dumps({"mode": "field", "boxes": boxes, "sha256": sha}), encoding="utf-8")
            out = io.StringIO()
            with mock.patch.object(
                sys, "argv", ["vf", "--evaluate", "field", str(epic_png), str(sidecar), str(record_file)]
            ), redirect_stdout(out):
                self.assertEqual(vf.main(), 0)
            payload = json.loads(out.getvalue())
            self.assertEqual(payload["mode"], "field")
            self.assertEqual(payload["image"]["size"], [2560, 1440])
            self.assertIn("diagnostics", payload)


if __name__ == "__main__":
    unittest.main()
