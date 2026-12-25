"""Regression checks for the two lighting references and the candidate evaluator."""
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

if __package__:
    from . import visual_fidelity as vf
else:
    import visual_fidelity as vf


def _is_lfs_pointer(path: Path) -> bool:
    try:
        if not path.is_file() or path.stat().st_size > 512:
            return False
        return path.read_bytes().startswith(b"version https://git-lfs.github.com/spec/v1")
    except OSError:
        return False


class VisualFidelityTests(unittest.TestCase):
    def test_reference_integrity(self):
        unhydrated = [
            rel for _, rel in vf.SOURCES.values()
            if _is_lfs_pointer(vf.BASE / rel)
        ]
        if unhydrated:
            self.skipTest(f"Unhydrated Git LFS pointer(s): {', '.join(unhydrated)}")
        self.assertEqual(vf.catalogue(), vf.CATALOGUE.read_text(encoding="utf8"))

    def test_missing_reference_blocks_check(self):
        with patch.object(vf, "BASE", Path("missing-reference-directory")):
            with self.assertRaises(FileNotFoundError):
                vf.catalogue()

    def test_wrong_reference_blocks_refresh(self):
        with patch.dict(vf.DIGEST, field="wrong"):
            with self.assertRaisesRegex(ValueError, "field source differs"):
                vf.catalogue()

    def test_lost_edges_and_neutral_light_are_described(self):
        data = vf.reference_record("street")
        samples = data["samples"]
        samples["far"] = samples["sky"]
        samples["mark"] = samples["back"]
        result = vf.diagnostics(data)
        self.assertEqual(result["sky_minus_ridge"], 0)
        self.assertEqual(result["mark_rgb_minus_surround"], [0, 0, 0])

    def test_flat_samples_are_not_art_approval(self):
        # Flat cards, blur and grading can preserve medians while destroying detail.
        data = vf.reference_record("field")
        flat = copy.deepcopy(data)
        for sample in flat["samples"].values():
            sample["y"] = [sample["y"][1]] * 3
        self.assertEqual(vf.diagnostics(flat)["sky_minus_ridge"], vf.diagnostics(data)["sky_minus_ridge"])
        self.assertEqual(vf.diagnostics(flat)["ground_p90_p10"], 0)
        self.assertNotIn("result", vf.diagnostics(flat))

    def test_reject_overlap(self):
        boxes = dict(vf.BOXES["field"])
        boxes["mark"] = boxes["back"]
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            vf.validate_boxes("field", boxes)

    def test_record_mismatch(self):
        with self.assertRaisesRegex(ValueError, "match this Epic PNG"):
            vf.validate_record({"sha256": "unrelated"}, "expected")

    def test_invalid_rectangle(self):
        with self.assertRaisesRegex(ValueError, "Invalid sky rectangle"):
            vf.measure(vf.BASE / vf.SOURCES["field"][1], {"sky": [-1, 0, 5, 5]})

    def test_opaque_engine_png_and_mismatched_sidecar(self):
        image = Path(vf.__file__).resolve().parents[2] / "tests/playtest/baselines/v0.2.0/PT-09-rain.png"
        if _is_lfs_pointer(image):
            self.skipTest(f"Unhydrated Git LFS pointer: {image.name}")
        regions = vf.BOXES["street"]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "samples.json"
            metadata = Path(folder) / "capture.json"
            record = dict(sha256=hashlib.sha256(image.read_bytes()).hexdigest(), build="a"*40,
                          mapRevision="test", view="sample", preset="Epic", camera=[0]*6,
                          fov=80, ev100=1, sunSimDeg=-3, sunRenderedDeg=15, wetness=1, puddle=0)
            metadata.write_text(json.dumps(record), encoding="utf8")
            cmd = [sys.executable, vf.__file__, "--evaluate", "street", str(image), str(path), str(metadata)]
            for valid in (True, False):
                sha = hashlib.sha256(image.read_bytes()).hexdigest() if valid else "wrong"
                path.write_text(json.dumps(dict(mode="street", boxes=regions, sha256=sha)), encoding="utf8")
                run = subprocess.run(cmd, capture_output=True, text=True, check=False)
                if valid:
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertEqual(json.loads(run.stdout)["capture"], record)
                    self.assertNotIn("result", json.loads(run.stdout))
                else:
                    self.assertNotEqual(run.returncode, 0)
                    self.assertIn("different capture", run.stderr)


if __name__ == "__main__":
    unittest.main()
